"""Train an XGBoost shipment delay-risk classifier on the DataCo Smart Supply Chain dataset."""

import re
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from xgboost import XGBClassifier

ARTIFACT_PATH = Path(__file__).resolve().parent / "risk_model.joblib"
DATASET_PATH = Path(__file__).resolve().parent / "data" / "archive" / "DataCoSupplyChainDataset.csv"

FEATURE_NAMES = [
    "scheduled_days",
    "order_hour",
    "after_noon_cutoff",
    "region_delay_rate",
    "department_delay_rate",
    "market_code",
    "segment_code",
    "order_dow",
    "order_month",
    "order_item_qty",
    "order_value_usd",
    "discount_rate",
]

FEATURE_LABELS = {
    "scheduled_days": "Scheduled Delivery Window",
    "order_hour": "Order Dispatch Hour",
    "after_noon_cutoff": "Post-Noon Cutoff Miss",
    "region_delay_rate": "Region Historical Late Rate",
    "department_delay_rate": "Category Historical Late Rate",
    "market_code": "Fulfillment Market",
    "segment_code": "Customer Segment",
    "order_dow": "Order Day of Week",
    "order_month": "Order Month Seasonality",
    "order_item_qty": "Order Item Quantity",
    "order_value_usd": "Order Value (USD)",
    "discount_rate": "Order Discount Rate",
}

MARKET_CODE_MAP = {
    "Africa": 0,
    "Europe": 1,
    "LATAM": 2,
    "Pacific Asia": 3,
    "USCA": 4,
}

SEGMENT_CODE_MAP = {
    "Consumer": 0,
    "Corporate": 1,
    "Home Office": 2,
}


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _compute_smoothed_rates(
    df: pd.DataFrame,
    group_col: str,
    target_col: str,
    global_mean: float,
    smoothing: float = 50.0,
) -> dict[str, float]:
    grouped = df.groupby(group_col)[target_col].agg(["count", "sum"])
    smoothed = (grouped["sum"] + smoothing * global_mean) / (grouped["count"] + smoothing)
    return {str(k): round(float(v), 5) for k, v in smoothed.items()}


def load_dataco_orders(csv_path: Path = DATASET_PATH) -> pd.DataFrame:
    """Load DataCo CSV, remove canceled/fraud orders & leakage columns, and deduplicate by Order Id."""
    if not csv_path.exists():
        raise FileNotFoundError(f"DataCo dataset not found at {csv_path}")

    df = pd.read_csv(csv_path, encoding="latin1")

    # Remove canceled/suspected-fraud orders that never actually shipped (all labeled 0)
    df = df[df["Delivery Status"] != "Shipping canceled"].copy()

    # Normalize inconsistent whitespace in categorical names (e.g. 'South of  USA ')
    for col in ("Order Region", "Department Name", "Market", "Shipping Mode", "Customer Segment"):
        df[col] = df[col].map(_normalize_text)

    df["order_dt"] = pd.to_datetime(df["order date (DateOrders)"])

    # Deduplicate to one row per Order Id (all items in the same order share shipping outcome)
    # Leakage columns ('Days for shipping (real)', 'Delivery Status', 'shipping date (DateOrders)') are excluded.
    orders = (
        df.sort_values("order_dt")
        .groupby("Order Id", as_index=False)
        .agg(
            order_dt=("order_dt", "first"),
            late_delivery_risk=("Late_delivery_risk", "first"),
            shipping_mode=("Shipping Mode", "first"),
            scheduled_days=("Days for shipment (scheduled)", "first"),
            market=("Market", "first"),
            region=("Order Region", "first"),
            department=("Department Name", "first"),
            segment=("Customer Segment", "first"),
            order_item_qty=("Order Item Quantity", "sum"),
            order_value_usd=("Sales", "sum"),
            discount_rate=("Order Item Discount Rate", "mean"),
        )
        .sort_values("order_dt")
        .reset_index(drop=True)
    )

    orders["order_hour"] = orders["order_dt"].dt.hour.astype(float)
    orders["after_noon_cutoff"] = (orders["order_hour"] >= 12.0).astype(float)
    orders["order_dow"] = orders["order_dt"].dt.dayofweek.astype(float)
    orders["order_month"] = orders["order_dt"].dt.month.astype(float)
    orders["market_code"] = orders["market"].map(MARKET_CODE_MAP).fillna(4).astype(float)
    orders["segment_code"] = orders["segment"].map(SEGMENT_CODE_MAP).fillna(0).astype(float)
    orders["scheduled_days"] = orders["scheduled_days"].astype(float)
    orders["order_item_qty"] = orders["order_item_qty"].clip(1, 50).astype(float)
    orders["order_value_usd"] = orders["order_value_usd"].clip(1.0, 5000.0).astype(float)
    orders["discount_rate"] = orders["discount_rate"].clip(0.0, 0.5).astype(float)
    orders["late_delivery_risk"] = orders["late_delivery_risk"].astype(int)
    return orders


def train_and_save(
    output_path: Path = ARTIFACT_PATH,
    csv_path: Path = DATASET_PATH,
) -> dict:
    """Train XGBoost on chronologically split DataCo orders and persist the model bundle."""
    orders = load_dataco_orders(csv_path)

    split_idx = int(len(orders) * 0.8)
    train_df = orders.iloc[:split_idx].copy()
    test_df = orders.iloc[split_idx:].copy()

    # Compute smoothed historical delay rates strictly on the training split (no leakage)
    global_rate = float(train_df["late_delivery_risk"].mean())
    region_rates = _compute_smoothed_rates(
        train_df, "region", "late_delivery_risk", global_rate, smoothing=50.0
    )
    dept_rates = _compute_smoothed_rates(
        train_df, "department", "late_delivery_risk", global_rate, smoothing=50.0
    )

    for frame in (train_df, test_df):
        frame["region_delay_rate"] = frame["region"].map(region_rates).fillna(global_rate)
        frame["department_delay_rate"] = frame["department"].map(dept_rates).fillna(global_rate)

    X_train = train_df[FEATURE_NAMES].to_numpy(dtype=float)
    y_train = train_df["late_delivery_risk"].to_numpy(dtype=int)
    X_test = test_df[FEATURE_NAMES].to_numpy(dtype=float)
    y_test = test_df["late_delivery_risk"].to_numpy(dtype=int)

    model = XGBClassifier(
        n_estimators=220,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_lambda=1.5,
        eval_metric="logloss",
        random_state=42,
    )
    model.fit(X_train, y_train)

    y_prob = model.predict_proba(X_test)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)

    # Per-shipping-mode test diagnostics
    test_df = test_df.assign(pred_prob=y_prob, pred_label=y_pred)
    per_mode = {}
    for mode, grp in test_df.groupby("shipping_mode"):
        per_mode[str(mode)] = {
            "count": int(len(grp)),
            "actual_late_rate": round(float(grp["late_delivery_risk"].mean()), 4),
            "predicted_mean_prob": round(float(grp["pred_prob"].mean()), 4),
            "accuracy": round(float(accuracy_score(grp["late_delivery_risk"], grp["pred_label"])), 4),
        }

    metrics = {
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred)), 4),
        "recall": round(float(recall_score(y_test, y_pred)), 4),
        "f1": round(float(f1_score(y_test, y_pred)), 4),
        "log_loss": round(float(log_loss(y_test, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_test, y_prob)), 4),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "late_base_rate": round(float(orders["late_delivery_risk"].mean()), 4),
        "split_strategy": "chronological_80_20_order_level",
        "train_date_range": f"{train_df['order_dt'].min().date()} to {train_df['order_dt'].max().date()}",
        "test_date_range": f"{test_df['order_dt'].min().date()} to {test_df['order_dt'].max().date()}",
        "dataset": "DataCo Smart Supply Chain",
        "per_mode": per_mode,
        "model_version": "XGBoost-DataCo-v1.0",
    }

    bundle = {
        "model": model,
        "feature_names": FEATURE_NAMES,
        "feature_labels": FEATURE_LABELS,
        "region_delay_rates": region_rates,
        "department_delay_rates": dept_rates,
        "global_delay_rate": round(global_rate, 5),
        "market_code_map": MARKET_CODE_MAP,
        "segment_code_map": SEGMENT_CODE_MAP,
        "metrics": metrics,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, output_path)
    return bundle


if __name__ == "__main__":
    result = train_and_save()
    print("Saved risk model:", ARTIFACT_PATH)
    for k, v in result["metrics"].items():
        if k != "per_mode":
            print(f"  {k}: {v}")
    print("  per_mode:")
    for mode, stats in result["metrics"]["per_mode"].items():
        print(f"    {mode}: {stats}")

    # Quick TreeSHAP sanity check via native XGBoost pred_contribs
    import xgboost as xgb

    sample_orders = load_dataco_orders().tail(500).copy()
    sample_orders["region_delay_rate"] = sample_orders["region"].map(result["region_delay_rates"]).fillna(result["global_delay_rate"])
    sample_orders["department_delay_rate"] = sample_orders["department"].map(result["department_delay_rates"]).fillna(result["global_delay_rate"])
    X_sample = sample_orders[FEATURE_NAMES].to_numpy(dtype=float)
    contribs = result["model"].get_booster().predict(xgb.DMatrix(X_sample), pred_contribs=True)[:, : len(FEATURE_NAMES)]
    mean_abs_shap = np.abs(contribs).mean(axis=0)
    print("  top mean |SHAP| drivers:")
    for feat, val in sorted(zip(FEATURE_NAMES, mean_abs_shap), key=lambda x: x[1], reverse=True)[:6]:
        print(f"    {feat}: {val:.4f}")
