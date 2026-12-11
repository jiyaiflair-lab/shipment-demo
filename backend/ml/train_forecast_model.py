"""Train scikit-learn GradientBoosting quantile models for European SKU demand forecasting."""

from pathlib import Path
import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

FORECAST_ARTIFACT_PATH = Path(__file__).resolve().parent / "forecast_model.joblib"

FEATURE_NAMES = [
    "lag_1",
    "lag_2",
    "rolling_mean_4",
    "trend_slope",
    "horizon_step",
    "seasonality_idx",
]


def generate_european_demand_dataset(n_series: int = 450, seed: int = 42):
    """Synthesize realistic European DC weekly SKU demand windows for quantile training."""
    rng = np.random.default_rng(seed)
    X_rows = []
    y_rows = []

    for _ in range(n_series):
        base = rng.uniform(110, 700)
        slope = rng.uniform(-0.025, 0.045)
        season_amp = rng.uniform(0.03, 0.12)
        phase = rng.uniform(0, 2 * np.pi)

        weeks = np.arange(12)
        seasonal = 1.0 + season_amp * np.sin(2 * np.pi * weeks / 8.0 + phase)
        noise = rng.normal(1.0, 0.035, size=12)
        series = base * (1.0 + slope * weeks) * seasonal * noise

        # Create multi-step training samples from weeks 4..7 predicting 1..4 steps ahead
        for t in range(4, 8):
            lag_1 = series[t - 1]
            lag_2 = series[t - 2]
            rolling_mean_4 = float(np.mean(series[t - 4 : t]))
            trend_slope = (lag_1 - series[t - 4]) / max(1.0, series[t - 4])
            for h in range(1, 5):
                target_idx = t + h - 1
                seasonality_idx = float(seasonal[target_idx])
                X_rows.append(
                    [lag_1, lag_2, rolling_mean_4, trend_slope, float(h), seasonality_idx]
                )
                y_rows.append(float(series[target_idx]))

    return np.array(X_rows, dtype=float), np.array(y_rows, dtype=float)


def train_and_save_forecast(output_path: Path = FORECAST_ARTIFACT_PATH) -> dict:
    """Train median (0.5), lower (0.05), and upper (0.95) GBR quantile models."""
    X, y = generate_european_demand_dataset()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    common = dict(
        n_estimators=130,
        max_depth=3,
        learning_rate=0.06,
        subsample=0.85,
        random_state=42,
    )

    median_model = GradientBoostingRegressor(loss="quantile", alpha=0.50, **common)
    lower_model = GradientBoostingRegressor(loss="quantile", alpha=0.05, **common)
    upper_model = GradientBoostingRegressor(loss="quantile", alpha=0.95, **common)

    median_model.fit(X_train, y_train)
    lower_model.fit(X_train, y_train)
    upper_model.fit(X_train, y_train)

    y_pred = median_model.predict(X_test)
    metrics = {
        "mae": round(float(mean_absolute_error(y_test, y_pred)), 2),
        "r2": round(float(r2_score(y_test, y_pred)), 4),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "model_version": "Sklearn-GBR-Quantile-v1.2",
    }

    bundle = {
        "median": median_model,
        "lower": lower_model,
        "upper": upper_model,
        "feature_names": FEATURE_NAMES,
        "metrics": metrics,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, output_path)
    return bundle


if __name__ == "__main__":
    res = train_and_save_forecast()
    print("Saved forecast model:", FORECAST_ARTIFACT_PATH, res["metrics"])
