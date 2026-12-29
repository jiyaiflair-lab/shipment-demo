"""Live XGBoost inference + SHAP TreeExplainer risk attribution service."""

import math
from functools import lru_cache
from typing import Any
import joblib
import numpy as np
import shap
import xgboost as xgb

from ml.train_risk_model import ARTIFACT_PATH, FEATURE_LABELS, FEATURE_NAMES, train_and_save
from .weather_service import HUB_COORDS


def _fallback_distance_km(origin_id: str, dest_id: str) -> float:
    c1 = HUB_COORDS.get(origin_id)
    c2 = HUB_COORDS.get(dest_id)
    if not c1 or not c2:
        return 1100.0
    lat1, lon1, _ = c1
    lat2, lon2, _ = c2
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return round(max(120.0, 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))), 0)

# Baseline corridor telemetry per US retail shipment (mirrors live feeds / port telemetry)
SHIPMENT_TELEMETRY = {
    "SHP-4092": {
        "hub_dwell_hrs": 11.2,
        "weather_severity": 8.4,
        "carrier_delay_rate": 0.18,
        "customs_hold": 0,
        "mode_risk": 1,
        "cold_chain_flag": 0,
        "distance_km": 1610,
        "border_crossings": 2,
    },
    "SHP-4108": {
        "hub_dwell_hrs": 18.4,
        "weather_severity": 6.8,
        "carrier_delay_rate": 0.16,
        "customs_hold": 1,
        "mode_risk": 2,
        "cold_chain_flag": 0,
        "distance_km": 1830,
        "border_crossings": 1,
    },
    "SHP-4115": {
        "hub_dwell_hrs": 4.6,
        "weather_severity": 1.2,
        "carrier_delay_rate": 0.04,
        "customs_hold": 0,
        "mode_risk": 1,
        "cold_chain_flag": 0,
        "distance_km": 1260,
        "border_crossings": 1,
    },
    "SHP-4121": {
        "hub_dwell_hrs": 3.0,
        "weather_severity": 0.8,
        "carrier_delay_rate": 0.05,
        "customs_hold": 0,
        "mode_risk": 0,
        "cold_chain_flag": 0,
        "distance_km": 1760,
        "border_crossings": 0,
    },
    "SHP-4129": {
        "hub_dwell_hrs": 5.5,
        "weather_severity": 7.1,
        "carrier_delay_rate": 0.14,
        "customs_hold": 0,
        "mode_risk": 1,
        "cold_chain_flag": 0,
        "distance_km": 1390,
        "border_crossings": 2,
    },
    "SHP-4084": {
        "hub_dwell_hrs": 2.4,
        "weather_severity": 0.5,
        "carrier_delay_rate": 0.04,
        "customs_hold": 0,
        "mode_risk": 1,
        "cold_chain_flag": 0,
        "distance_km": 1490,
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
    "SHP-4092": "Heavy snow + overnight truck slowdown on I-80",
    "SHP-4108": "Pacific coastal swell + LA port yard backlog",
    "SHP-4115": "Clear highway along I-20 East",
    "SHP-4121": "Clear skies NYC → MIA",
    "SHP-4129": "Heavy rain & I-95 traffic slowdown near Richmond",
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
                or "rain" in shipment.weather_signal.lower()
                or "fog" in shipment.weather_signal.lower()
                or "swell" in shipment.weather_signal.lower()
                or "wind" in shipment.weather_signal.lower()
                or "gale" in shipment.weather_signal.lower()
            )
            else 1.5
        )
    )
    return {
        "hub_dwell_hrs": dwell,
        "weather_severity": weather,
        "carrier_delay_rate": 0.12 if shipment.delay_hours > 0 else 0.05,
        "customs_hold": 1.0 if ("customs" in shipment.ai_summary.lower() or "paperwork" in shipment.ai_summary.lower()) else 0.0,
        "mode_risk": mode_map.get(shipment.mode, 1.0),
        "cold_chain_flag": 1.0 if shipment.category == "Cold-Chain" else 0.0,
        "distance_km": _fallback_distance_km(shipment.origin_id, shipment.dest_id),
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
    """Adjust corridor telemetry features using explicit featureOverrides (or legacy keyword fallback)."""
    sim = dict(features)
    overrides = mitigation.get("featureOverrides")
    if isinstance(overrides, dict) and overrides:
        for key, val in overrides.items():
            if key in sim:
                sim[key] = float(val)
        return sim

    label = mitigation.get("label", "").lower()

    if "air" in label or "fly" in label:
        sim["mode_risk"] = 0.0
        sim["weather_severity"] = min(sim["weather_severity"], 2.0)
        sim["hub_dwell_hrs"] = min(sim["hub_dwell_hrs"], 3.0)
        sim["border_crossings"] = 0.0
    elif "rail" in label or "train" in label or "bnsf" in label or "i-70" in label or "i-40" in label:
        sim["weather_severity"] = min(sim["weather_severity"], 2.5)
        sim["hub_dwell_hrs"] = max(2.5, sim["hub_dwell_hrs"] * 0.35)
        sim["customs_hold"] = 0.0
        sim["mode_risk"] = 1.0
        sim["border_crossings"] = max(0.0, sim["border_crossings"] - 1.0)
    elif "relay" in label or "swap" in label or "driver" in label:
        sim["hub_dwell_hrs"] = max(2.0, sim["hub_dwell_hrs"] * 0.45)
        sim["weather_severity"] = max(1.5, sim["weather_severity"] * 0.55)
        sim["carrier_delay_rate"] = max(0.04, sim["carrier_delay_rate"] * 0.6)
    else:
        # Buffer / safety draw mitigation
        sim["hub_dwell_hrs"] = 2.5
        sim["customs_hold"] = 0.0
        sim["weather_severity"] = 2.0

    return sim
