"""Live XGBoost inference + SHAP TreeExplainer risk attribution service."""

from functools import lru_cache
from typing import Any
import joblib
import numpy as np
import shap
import xgboost as xgb

from ml.train_risk_model import ARTIFACT_PATH, FEATURE_LABELS, FEATURE_NAMES, train_and_save

# Baseline corridor telemetry per European shipment (mirrors live feeds / port telemetry)
SHIPMENT_TELEMETRY = {
    "SHP-4092": {
        "hub_dwell_hrs": 8.5,
        "weather_severity": 8.4,
        "carrier_delay_rate": 0.18,
        "customs_hold": 0,
        "mode_risk": 1,
        "cold_chain_flag": 1,
        "distance_km": 670,
        "border_crossings": 2,
    },
    "SHP-4108": {
        "hub_dwell_hrs": 19.2,
        "weather_severity": 6.8,
        "carrier_delay_rate": 0.16,
        "customs_hold": 1,
        "mode_risk": 2,
        "cold_chain_flag": 0,
        "distance_km": 460,
        "border_crossings": 1,
    },
    "SHP-4115": {
        "hub_dwell_hrs": 3.4,
        "weather_severity": 1.2,
        "carrier_delay_rate": 0.04,
        "customs_hold": 0,
        "mode_risk": 1,
        "cold_chain_flag": 0,
        "distance_km": 940,
        "border_crossings": 1,
    },
    "SHP-4121": {
        "hub_dwell_hrs": 2.2,
        "weather_severity": 0.8,
        "carrier_delay_rate": 0.05,
        "customs_hold": 0,
        "mode_risk": 0,
        "cold_chain_flag": 1,
        "distance_km": 1450,
        "border_crossings": 0,
    },
    "SHP-4129": {
        "hub_dwell_hrs": 6.0,
        "weather_severity": 7.1,
        "carrier_delay_rate": 0.14,
        "customs_hold": 0,
        "mode_risk": 1,
        "cold_chain_flag": 0,
        "distance_km": 610,
        "border_crossings": 2,
    },
    "SHP-4084": {
        "hub_dwell_hrs": 2.0,
        "weather_severity": 0.5,
        "carrier_delay_rate": 0.04,
        "customs_hold": 0,
        "mode_risk": 1,
        "cold_chain_flag": 0,
        "distance_km": 730,
        "border_crossings": 1,
    },
}


@lru_cache(maxsize=1)
def _load_bundle():
    if not ARTIFACT_PATH.exists():
        return train_and_save(ARTIFACT_PATH)
    return joblib.load(ARTIFACT_PATH)


@lru_cache(maxsize=1)
def _get_explainer():
    bundle = _load_bundle()
    try:
        return shap.TreeExplainer(bundle["model"])
    except Exception:
        # xgboost 3.x wraps base_score in brackets which shap 0.49 fails to parse;
        # fall back to XGBoost's native C++ exact TreeSHAP (pred_contribs=True).
        return None


def get_model_metadata() -> dict[str, Any]:
    bundle = _load_bundle()
    return {
        "modelVersion": bundle["metrics"]["model_version"],
        "features": bundle["feature_names"],
        "metrics": bundle["metrics"],
    }


STRESS_WEATHER_SIGNALS = {
    "SHP-4092": "Heavy snow + HGV night ban at Brenner Pass",
    "SHP-4108": "North Sea gale advisory + Maasvlakte berth backlog",
    "SHP-4115": "Clear A2 / A4 Autobahn corridor",
    "SHP-4121": "Clear visibility FRA → MAD",
    "SHP-4129": "Dense river-valley fog along A31 / E19",
    "SHP-4084": "Clear",
}


def extract_features(
    shipment,
    origin_hub=None,
    weather_override: float | None = None,
) -> dict[str, float]:
    """Build feature dictionary for a Shipment ORM object."""
    if shipment.id in SHIPMENT_TELEMETRY:
        feats = dict(SHIPMENT_TELEMETRY[shipment.id])
        if origin_hub is not None and shipment.id not in ("SHP-4092", "SHP-4129"):
            feats["hub_dwell_hrs"] = float(origin_hub.dwell_hrs)
        if weather_override is not None:
            feats["weather_severity"] = float(weather_override)
        return feats

    mode_map = {"Air": 0.0, "Road": 1.0, "Ocean": 2.0}
    dwell = float(origin_hub.dwell_hrs) if origin_hub else 5.0
    weather = (
        float(weather_override)
        if weather_override is not None
        else (
            6.5
            if (
                "snow" in shipment.weather_signal.lower()
                or "fog" in shipment.weather_signal.lower()
                or "gale" in shipment.weather_signal.lower()
            )
            else 1.5
        )
    )
    return {
        "hub_dwell_hrs": dwell,
        "weather_severity": weather,
        "carrier_delay_rate": 0.12 if shipment.delay_hours > 0 else 0.05,
        "customs_hold": 1.0 if "ics2" in shipment.ai_summary.lower() else 0.0,
        "mode_risk": mode_map.get(shipment.mode, 1.0),
        "cold_chain_flag": 1.0 if shipment.category == "Cold-Chain" else 0.0,
        "distance_km": 750.0,
        "border_crossings": 1.0,
    }


def _format_feature_label(name: str, val: float) -> str:
    base = FEATURE_LABELS.get(name, name)
    if name == "hub_dwell_hrs":
        return f"{base} ({val:.1f}h)"
    if name == "weather_severity":
        return f"{base} ({val:.1f}/10)"
    if name == "carrier_delay_rate":
        return f"{base} ({int(round(val * 100))}%)"
    if name == "customs_hold":
        return f"{base} ({'Active' if val >= 0.5 else 'Cleared'})"
    return base


def score_features(features: dict[str, float]) -> dict[str, Any]:
    """Run XGBoost probability prediction and SHAP attribution on a feature dict."""
    bundle = _load_bundle()
    model = bundle["model"]
    explainer = _get_explainer()

    vector = np.array([[float(features[k]) for k in FEATURE_NAMES]], dtype=float)
    prob = float(model.predict_proba(vector)[0][1])
    risk_score = int(round(max(3.0, min(98.0, prob * 100.0))))
    confidence = int(round(78.0 + abs(prob - 0.5) * 40.0))

    explainer = _get_explainer()
    if explainer is not None:
        shap_vals = explainer.shap_values(vector)
        if isinstance(shap_vals, list):
            shap_row = np.array(shap_vals[1][0], dtype=float)
        else:
            shap_row = np.array(shap_vals[0], dtype=float)
    else:
        dmat = xgb.DMatrix(vector)
        contribs = model.get_booster().predict(dmat, pred_contribs=True)
        # Last column is bias/expected value; first N columns are exact TreeSHAP feature contribs
        shap_row = np.array(contribs[0, : len(FEATURE_NAMES)], dtype=float)

    # Focus on positive risk-increasing contributions; fall back to magnitude if low risk
    positives = [(FEATURE_NAMES[i], float(shap_row[i])) for i in range(len(FEATURE_NAMES)) if shap_row[i] > 0.02]
    if not positives:
        positives = sorted(
            [(FEATURE_NAMES[i], abs(float(shap_row[i]))) for i in range(len(FEATURE_NAMES))],
            key=lambda x: x[1],
            reverse=True,
        )[:2]

    positives.sort(key=lambda x: x[1], reverse=True)
    top = positives[:4]
    total = sum(v for _, v in top) or 1.0

    drivers = [
        {
            "factor": _format_feature_label(name, float(features[name])),
            "impact": max(5, int(round((val / total) * 100))),
        }
        for name, val in top
    ]

    return {
        "riskScore": risk_score,
        "confidence": min(99, confidence),
        "riskDrivers": drivers,
    }


def apply_mitigation_to_features(features: dict[str, float], mitigation: dict[str, Any]) -> dict[str, float]:
    """Adjust corridor telemetry features to simulate a What-If mitigation option."""
    sim = dict(features)
    label = mitigation.get("label", "").lower()

    if "air" in label:
        sim["mode_risk"] = 0.0
        sim["weather_severity"] = min(sim["weather_severity"], 2.0)
        sim["hub_dwell_hrs"] = min(sim["hub_dwell_hrs"], 3.0)
        sim["border_crossings"] = 0.0
    elif "gotthard" in label or "rail" in label or "db cargo" in label:
        sim["weather_severity"] = min(sim["weather_severity"], 2.5)
        sim["hub_dwell_hrs"] = max(2.5, sim["hub_dwell_hrs"] * 0.35)
        sim["customs_hold"] = 0.0
        sim["mode_risk"] = 1.0
        sim["border_crossings"] = max(0.0, sim["border_crossings"] - 1.0)
    elif "relay" in label or "swap" in label:
        sim["hub_dwell_hrs"] = max(2.0, sim["hub_dwell_hrs"] * 0.45)
        sim["weather_severity"] = max(1.5, sim["weather_severity"] * 0.55)
        sim["carrier_delay_rate"] = max(0.04, sim["carrier_delay_rate"] * 0.6)
    else:
        # Buffer / safety draw mitigation
        sim["hub_dwell_hrs"] = 2.5
        sim["customs_hold"] = 0.0
        sim["weather_severity"] = 2.0

    return sim
