"""Live scikit-learn quantile demand forecasting and reorder optimization service."""

from functools import lru_cache
from typing import Any
import joblib
import numpy as np

from ml.train_forecast_model import (
    FORECAST_ARTIFACT_PATH,
    FEATURE_NAMES,
    train_and_save_forecast,
)

# Subtle European Q4 seasonality profile for W+1..W+4
HORIZON_SEASONALITY = {1: 1.06, 2: 1.11, 3: 1.07, 4: 1.02}


@lru_cache(maxsize=1)
def _load_forecast_bundle():
    if not FORECAST_ARTIFACT_PATH.exists():
        return train_and_save_forecast(FORECAST_ARTIFACT_PATH)
    return joblib.load(FORECAST_ARTIFACT_PATH)


def get_forecast_model_metadata() -> dict[str, Any]:
    bundle = _load_forecast_bundle()
    return {
        "modelVersion": bundle["metrics"]["model_version"],
        "features": FEATURE_NAMES,
        "metrics": bundle["metrics"],
    }


def _find_inbound_risk_note(item, shipments) -> str | None:
    """Detect if any delayed/at-risk European shipment affects this warehouse/category."""
    wh_lower = item.warehouse.lower()
    for shp in shipments or []:
        if shp.status in ("At Risk", "Delayed"):
            dest_city = shp.destination.lower().split()[0]
            if dest_city in wh_lower or (
                shp.category == item.category and shp.delay_hours >= 12
            ):
                return f"{shp.id} ({shp.origin} → {shp.destination}, +{shp.delay_hours:.0f}h risk)"
    return None


def compute_sku_forecast(
    item,
    shipments=None,
    demand_multiplier: float = 1.0,
) -> dict[str, Any]:
    """Run quantile GBR forecast for W+1..W+4 and optimize safety/reorder levels."""
    bundle = _load_forecast_bundle()
    median_model = bundle["median"]
    lower_model = bundle["lower"]
    upper_model = bundle["upper"]

    historical = [pt for pt in (item.series or []) if pt.get("actual") is not None]
    actuals = [float(pt["actual"]) for pt in historical]
    if len(actuals) < 4:
        weekly_base = float(item.daily_burn * 7)
        actuals = [weekly_base * 0.92, weekly_base * 0.96, weekly_base, weekly_base * 1.02]

    lag_1 = actuals[-1]
    lag_2 = actuals[-2]
    rolling_mean_4 = float(np.mean(actuals[-4:]))
    trend_slope = (lag_1 - actuals[-4]) / max(1.0, actuals[-4])

    # Rebuild series keeping historical points intact and anchoring W-1
    new_series = []
    for idx, pt in enumerate(historical):
        is_last = idx == len(historical) - 1
        new_series.append(
            {
                "week": pt["week"],
                "actual": int(round(pt["actual"])),
                "forecast": int(round(pt["actual"])) if is_last else None,
                "low": int(round(pt["actual"])) if is_last else None,
                "high": int(round(pt["actual"])) if is_last else None,
            }
        )

    forecast_means = []
    for h in range(1, 5):
        season_idx = HORIZON_SEASONALITY[h]
        vec = np.array(
            [[lag_1, lag_2, rolling_mean_4, trend_slope, float(h), season_idx]],
            dtype=float,
        )
        med = max(20.0, float(median_model.predict(vec)[0]) * demand_multiplier)
        low = max(10.0, min(med * 0.94, float(lower_model.predict(vec)[0]) * demand_multiplier))
        high = max(med * 1.06, float(upper_model.predict(vec)[0]) * demand_multiplier)

        # Ensure uncertainty widens smoothly across weeks 1..4
        spread = max(med * (0.06 + 0.025 * h), (high - low) / 2.0)
        low_val = int(round(max(10.0, med - spread)))
        high_val = int(round(med + spread))
        med_val = int(round(med))

        forecast_means.append(med)
        new_series.append(
            {
                "week": f"W+{h}",
                "actual": None,
                "forecast": med_val,
                "low": low_val,
                "high": high_val,
            }
        )

    avg_weekly_forecast = float(np.mean(forecast_means))
    daily_burn = max(1.0, avg_weekly_forecast / 7.0)
    stockout_in_days = round(item.current_stock / daily_burn, 1)

    if item.current_stock < item.safety_stock or stockout_in_days <= item.lead_time_days + 1:
        status = "Stockout Risk"
    elif item.current_stock <= item.reorder_point or stockout_in_days <= item.lead_time_days * 2.2:
        status = "Watch"
    else:
        status = "Healthy"

    # Target 14 days of forecasted burn + safety stock buffer
    target_stock = item.safety_stock + int(round(daily_burn * (item.lead_time_days + 7)))
    raw_reorder = max(0, target_stock - item.current_stock)
    recommended_reorder = (
        int(round(raw_reorder / 50.0) * 50)
        if status in ("Stockout Risk", "Watch") and raw_reorder > 0
        else 0
    )

    inbound_note = _find_inbound_risk_note(item, shipments)
    if status == "Stockout Risk":
        delay_clause = f" Inbound exposure from {inbound_note} tightens buffer;" if inbound_note else ""
        forecast_note = (
            f"GBR quantile forecast projects {int(round(avg_weekly_forecast))} units/wk "
            f"({stockout_in_days}d cover vs {item.lead_time_days}d lead time).{delay_clause} "
            f"Recommend ordering {recommended_reorder} units immediately."
        )
    elif status == "Watch":
        forecast_note = (
            f"Demand rising to ~{int(round(avg_weekly_forecast))} units/wk "
            f"({stockout_in_days}d cover). Plan replenishment of {recommended_reorder} units "
            f"within 48h to stay above safety floor."
        )
    else:
        forecast_note = (
            f"Stock healthy at {stockout_in_days}d cover against "
            f"~{int(round(avg_weekly_forecast))} units/wk forecasted demand."
        )

    # Confidence slightly higher when relative 95% interval is tighter
    rel_width = (new_series[-1]["high"] - new_series[-1]["low"]) / max(1.0, new_series[-1]["forecast"])
    ai_confidence = int(round(max(80.0, min(97.0, 96.0 - rel_width * 18.0))))

    return {
        "sku": item.sku,
        "dailyBurn": int(round(daily_burn)),
        "stockoutInDays": stockout_in_days,
        "status": status,
        "recommendedReorder": recommended_reorder,
        "aiConfidence": ai_confidence,
        "forecastNote": forecast_note,
        "series": new_series,
        "modelVersion": bundle["metrics"]["model_version"],
    }
