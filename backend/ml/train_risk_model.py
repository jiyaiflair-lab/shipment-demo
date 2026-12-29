"""Train an XGBoost delay-risk classifier on US retail freight corridor data."""

from pathlib import Path
import joblib
import numpy as np
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

ARTIFACT_PATH = Path(__file__).resolve().parent / "risk_model.joblib"

FEATURE_NAMES = [
    "hub_dwell_hrs",
    "weather_severity",
    "carrier_delay_rate",
    "customs_hold",
    "mode_risk",
    "cold_chain_flag",
    "distance_km",
    "border_crossings",
]

FEATURE_LABELS = {
    "hub_dwell_hrs": "Origin Hub Wait Time",
    "weather_severity": "Weather & Highway Severity",
    "carrier_delay_rate": "Carrier 30d Late Rate",
    "customs_hold": "Port / Paperwork Hold",
    "mode_risk": "Shipping Mode Delay Sensitivity",
    "cold_chain_flag": "Chilled Cargo Sensitivity",
    "distance_km": "Route Distance Exposure",
    "border_crossings": "Major Transfer / Checkpoint Stops",
}


def generate_us_corridor_dataset(n_samples: int = 2000, seed: int = 42):
    """Synthesize realistic US retail freight corridor records for delay-risk training."""
    rng = np.random.default_rng(seed)

    hub_dwell_hrs = rng.gamma(shape=2.2, scale=4.5, size=n_samples).clip(1.0, 32.0)
    weather_severity = rng.uniform(0.0, 10.0, size=n_samples)
    carrier_delay_rate = rng.uniform(0.03, 0.25, size=n_samples)
    customs_hold = rng.binomial(1, 0.22, size=n_samples)
    mode_risk = rng.choice([0, 1, 2], size=n_samples, p=[0.20, 0.60, 0.20])  # 0=Air, 1=Road, 2=Ocean
    cold_chain_flag = rng.binomial(1, 0.28, size=n_samples)
    distance_km = rng.uniform(450, 3800, size=n_samples)
    border_crossings = rng.integers(0, 4, size=n_samples)

    # Structural log-odds reflecting US freight delays (~35% delayed base rate)
    logit = (
        -5.8
        + 0.175 * hub_dwell_hrs
        + 0.34 * weather_severity
        + 8.5 * carrier_delay_rate
        + 1.85 * customs_hold
        + 0.72 * mode_risk
        + 0.45 * cold_chain_flag
        + 0.00045 * distance_km
        + 0.45 * border_crossings
        + 0.14 * (cold_chain_flag * weather_severity)
        + rng.normal(0.0, 0.4, size=n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-logit))
    y = rng.binomial(1, prob)

    X = np.column_stack(
        [
            hub_dwell_hrs,
            weather_severity,
            carrier_delay_rate,
            customs_hold,
            mode_risk,
            cold_chain_flag,
            distance_km,
            border_crossings,
        ]
    )
    return X, y


def train_and_save(output_path: Path = ARTIFACT_PATH) -> dict:
    """Train XGBoost classifier, compute validation metrics, and persist artifact."""
    X, y = generate_us_corridor_dataset()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    model = XGBClassifier(
        n_estimators=140,
        max_depth=4,
        learning_rate=0.07,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="logloss",
        random_state=42,
    )
    model.fit(X_train, y_train)

    y_prob = model.predict_proba(X_test)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)

    metrics = {
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "model_version": "XGBoost-US-v3.0",
    }

    bundle = {
        "model": model,
        "feature_names": FEATURE_NAMES,
        "feature_labels": FEATURE_LABELS,
        "metrics": metrics,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, output_path)
    return bundle


if __name__ == "__main__":
    result = train_and_save()
    print("Saved risk model:", ARTIFACT_PATH, result["metrics"])
