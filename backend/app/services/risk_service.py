"""Live DataCo XGBoost inference + TreeSHAP risk attribution service."""

from datetime import datetime
from functools import lru_cache
from typing import Any
import joblib
import numpy as np
import shap
import xgboost as xgb

from ml.train_risk_model import (
    ARTIFACT_PATH,
    FEATURE_LABELS,
    FEATURE_NAMES,
    MARKET_CODE_MAP,
    SEGMENT_CODE_MAP,
    train_and_save,
)

# Map US hub IDs to normalized DataCo Order Region names
HUB_TO_DATACO_REGION = {
    "US-NYC": "East of USA",
    "US-ATL": "South of USA",
    "US-MIA": "South of USA",
    "US-DAL": "South of USA",
    "US-CHI": "US Center",
    "US-DEN": "US Center",
    "US-LAX": "West of USA",
    "US-SEA": "West of USA",
}

# Map app product categories to DataCo Department names (unknown falls back to global mean)
CATEGORY_TO_DATACO_DEPT = {
    "Apparel": "Apparel",
    "Footwear": "Footwear",
    "Home & Kitchen": "Outdoors",
    "Sporting Goods": "Fitness",
    "Outdoor": "Outdoors",
    "Outdoor Gear": "Outdoors",
}

# Representative pre-shipment DataCo profiles for seeded demo shipments
SHIPMENT_DATACO_PROFILES = {
    "SHP-4092": {
        "scheduled_days": 2.0,  # Second Class (~80% late risk)
        "order_hour": 15.0,
        "after_noon_cutoff": 1.0,
        "segment_code": 0.0,
        "order_dow": 2.0,
        "order_month": 11.0,
        "order_item_qty": 4.0,
        "order_value_usd": 380.0,
        "discount_rate": 0.12,
    },
    "SHP-4108": {
        "scheduled_days": 1.0,  # First Class (~99% late risk)
        "order_hour": 16.0,
        "after_noon_cutoff": 1.0,
        "segment_code": 1.0,
        "order_dow": 4.0,
        "order_month": 12.0,
        "order_item_qty": 5.0,
        "order_value_usd": 620.0,
        "discount_rate": 0.10,
    },
    "SHP-4115": {
        "scheduled_days": 4.0,  # Standard Class (~40% late risk)
        "order_hour": 9.0,
        "after_noon_cutoff": 0.0,
        "segment_code": 0.0,
        "order_dow": 1.0,
        "order_month": 10.0,
        "order_item_qty": 2.0,
        "order_value_usd": 210.0,
        "discount_rate": 0.05,
    },
    "SHP-4121": {
        "scheduled_days": 0.0,  # Same Day AM dispatch (beats noon cutoff -> low risk)
        "order_hour": 8.0,
        "after_noon_cutoff": 0.0,
        "segment_code": 0.0,
        "order_dow": 2.0,
        "order_month": 11.0,
        "order_item_qty": 1.0,
        "order_value_usd": 145.0,
        "discount_rate": 0.06,
    },
    "SHP-4129": {
        "scheduled_days": 0.0,  # Same Day PM dispatch (missed noon cutoff -> high risk)
        "order_hour": 14.0,
        "after_noon_cutoff": 1.0,
        "segment_code": 2.0,
        "order_dow": 3.0,
        "order_month": 12.0,
        "order_item_qty": 3.0,
        "order_value_usd": 295.0,
        "discount_rate": 0.15,
    },
    "SHP-4084": {
        "scheduled_days": 4.0,  # Standard Class
        "order_hour": 10.0,
        "after_noon_cutoff": 0.0,
        "segment_code": 0.0,
        "order_dow": 0.0,
        "order_month": 9.0,
        "order_item_qty": 2.0,
        "order_value_usd": 175.0,
        "discount_rate": 0.05,
    },
}

STRESS_WEATHER_SIGNALS = {
    "SHP-4092": "Heavy snow + overnight truck slowdown on I-80",
    "SHP-4108": "Pacific coastal swell + LA port yard backlog",
    "SHP-4115": "Clear highway along I-20 East",
    "SHP-4121": "Clear skies NYC → MIA",
    "SHP-4129": "Heavy rain & I-95 traffic slowdown near Richmond",
    "SHP-4084": "Clear",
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


def _parse_shipment_dt(raw_eta: str) -> datetime:
    val = (raw_eta or "").strip()
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(val[:16], fmt)
        except ValueError:
            continue
    try:
        parsed = datetime.strptime(val, "%b %d, %H:%M")
        return parsed.replace(year=datetime.now().year)
    except ValueError:
        return datetime.now()


def _infer_scheduled_days(shipment) -> float:
    sla = int(getattr(shipment, "sla_remaining_hrs", 36) or 36)
    mode = (getattr(shipment, "mode", None) or "Road").title()
    if mode == "Air" and sla <= 12:
        return 0.0  # Same Day
    if sla <= 24:
        return 1.0  # First Class
    if sla <= 48:
        return 2.0  # Second Class
    return 4.0  # Standard Class


def extract_features(
    shipment,
    origin_hub=None,
    weather_override: float | None = None,
) -> dict[str, float]:
    """Build DataCo-aligned pre-shipment feature dict for a Shipment ORM object.

    Note: weather_override is accepted for API compatibility; live weather is displayed
    separately in shipment telemetry since DataCo was trained without weather columns.
    """
    bundle = _load_bundle()
    global_rate = float(bundle.get("global_delay_rate", 0.5728))
    region_rates = bundle.get("region_delay_rates", {})
    dept_rates = bundle.get("department_delay_rates", {})

    region_key = HUB_TO_DATACO_REGION.get(getattr(shipment, "dest_id", ""), "")
    if not region_key and origin_hub is not None:
        region_key = HUB_TO_DATACO_REGION.get(origin_hub.id, "")
    dept_key = CATEGORY_TO_DATACO_DEPT.get(getattr(shipment, "category", ""), "")

    region_rate = float(region_rates.get(region_key, global_rate))
    dept_rate = float(dept_rates.get(dept_key, global_rate))
    market_code = float(MARKET_CODE_MAP["USCA"])

    if getattr(shipment, "id", None) in SHIPMENT_DATACO_PROFILES:
        profile = SHIPMENT_DATACO_PROFILES[shipment.id]
        return {
            "scheduled_days": profile["scheduled_days"],
            "order_hour": profile["order_hour"],
            "after_noon_cutoff": profile["after_noon_cutoff"],
            "region_delay_rate": region_rate,
            "department_delay_rate": dept_rate,
            "market_code": market_code,
            "segment_code": profile["segment_code"],
            "order_dow": profile["order_dow"],
            "order_month": profile["order_month"],
            "order_item_qty": profile["order_item_qty"],
            "order_value_usd": profile["order_value_usd"],
            "discount_rate": profile["discount_rate"],
        }

    dt = _parse_shipment_dt(getattr(shipment, "planned_eta", ""))
    order_hour = float(dt.hour)
    raw_qty = float(getattr(shipment, "quantity", None) or 3)
    raw_val = float(getattr(shipment, "value_eur", None) or 300)

    # Scale freight-level values into DataCo's training distribution to avoid OOD artifacts
    order_item_qty = float(np.clip(round(raw_qty / 25.0) if raw_qty > 25 else raw_qty, 1.0, 25.0))
    order_value_usd = float(np.clip(raw_val / 100.0 if raw_val > 2500 else raw_val, 25.0, 2500.0))

    return {
        "scheduled_days": _infer_scheduled_days(shipment),
        "order_hour": order_hour,
        "after_noon_cutoff": 1.0 if order_hour >= 12.0 else 0.0,
        "region_delay_rate": region_rate,
        "department_delay_rate": dept_rate,
        "market_code": market_code,
        "segment_code": float(SEGMENT_CODE_MAP["Consumer"]),
        "order_dow": float(dt.weekday()),
        "order_month": float(dt.month),
        "order_item_qty": order_item_qty,
        "order_value_usd": order_value_usd,
        "discount_rate": 0.10,
    }


def _format_feature_label(name: str, val: float) -> str:
    base = FEATURE_LABELS.get(name, name)
    if name == "scheduled_days":
        if val <= 0.5:
            return f"{base} (Same Day)"
        if val <= 1.5:
            return f"{base} (First Class · 1d)"
        if val <= 2.5:
            return f"{base} (Second Class · 2d)"
        return f"{base} (Standard · {int(round(val))}d)"
    if name == "order_hour":
        return f"{base} ({int(round(val)):02d}:00)"
    if name == "after_noon_cutoff":
        return f"{base} ({'Yes' if val >= 0.5 else 'No'})"
    if name in ("region_delay_rate", "department_delay_rate", "discount_rate"):
        return f"{base} ({val * 100:.1f}%)"
    if name == "order_item_qty":
        return f"{base} ({int(round(val))})"
    if name == "order_value_usd":
        return f"{base} (${int(round(val))})"
    if name == "order_dow":
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        return f"{base} ({days[int(round(val)) % 7]})"
    if name == "order_month":
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        return f"{base} ({months[(int(round(val)) - 1) % 12]})"
    return base


def score_features(features: dict[str, float]) -> dict[str, Any]:
    """Run DataCo XGBoost probability prediction and exact TreeSHAP attribution."""
    bundle = _load_bundle()
    model = bundle["model"]
    feature_names = bundle.get("feature_names", FEATURE_NAMES)
    explainer = _get_explainer()

    vector = np.array([[float(features[k]) for k in feature_names]], dtype=float)
    prob = float(model.predict_proba(vector)[0][1])
    risk_score = int(round(max(2.0, min(98.0, prob * 100.0))))
    confidence = int(round(max(70.0, min(99.0, 70.0 + abs(prob - 0.5) * 58.0))))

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
        shap_row = np.array(contribs[0, : len(feature_names)], dtype=float)

    positives = [
        (feature_names[i], float(shap_row[i]))
        for i in range(len(feature_names))
        if shap_row[i] > 0.015
    ]
    if not positives:
        positives = sorted(
            [(feature_names[i], abs(float(shap_row[i]))) for i in range(len(feature_names))],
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
        "confidence": confidence,
        "riskDrivers": drivers,
    }


def apply_mitigation_to_features(features: dict[str, float], mitigation: dict[str, Any]) -> dict[str, float]:
    """Adjust DataCo features using explicit featureOverrides (or keyword fallback)."""
    sim = dict(features)
    overrides = mitigation.get("featureOverrides")
    if isinstance(overrides, dict) and overrides:
        for key, val in overrides.items():
            if key in sim:
                sim[key] = float(val)
        return sim

    label = mitigation.get("label", "").lower()

    if "morning" in label or "cutoff" in label or "early" in label or "am" in label:
        sim["order_hour"] = 8.0
        sim["after_noon_cutoff"] = 0.0
    elif "standard" in label or "buffer" in label or "window" in label:
        sim["scheduled_days"] = 4.0
        sim["order_hour"] = 9.0
        sim["after_noon_cutoff"] = 0.0
    else:
        sim["scheduled_days"] = 4.0
        sim["order_hour"] = 9.0
        sim["after_noon_cutoff"] = 0.0

    return sim
