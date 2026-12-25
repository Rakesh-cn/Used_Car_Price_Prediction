"""Train the price-prediction pipeline and save model + metrics.

Usage:
    python src/train_model.py                 # train, evaluate, compare models
    python src/train_model.py --no-compare    # Linear Regression only
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

from src.config import (CATEGORICAL_FEATURES, CLEAN_DATA_PATH, FEATURES,
                        METRICS_PATH, MODEL_PATH, RANDOM_STATE, TARGET, TEST_SIZE)
from src.data_preprocessing import remove_price_outliers


def load_training_data(path=CLEAN_DATA_PATH) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Cleaned dataset not found at {path}. Run: python src/data_preprocessing.py")
    return remove_price_outliers(pd.read_csv(path))


def build_pipeline(estimator, X: pd.DataFrame):
    """OneHotEncoder (name, company, fuel_type) + passthrough (year, kms_driven) -> estimator.

    Categories are taken from the full dataset exactly like the notebook does;
    handle_unknown='ignore' makes unseen categories safe at prediction time.
    """
    ohe = OneHotEncoder().fit(X[CATEGORICAL_FEATURES])
    transformer = make_column_transformer(
        (OneHotEncoder(categories=ohe.categories_, handle_unknown="ignore"), CATEGORICAL_FEATURES),
        remainder="passthrough")
    return make_pipeline(transformer, estimator)


def evaluate(pipe, X_test, y_test) -> dict:
    pred = pipe.predict(X_test)
    return {
        "r2": float(r2_score(y_test, pred)),
        "mae": float(mean_absolute_error(y_test, pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_test, pred))),
    }


def train(compare: bool = True, data_path=CLEAN_DATA_PATH, model_path=MODEL_PATH,
          metrics_path=METRICS_PATH, test_size=TEST_SIZE, random_state=RANDOM_STATE) -> dict:
    car = load_training_data(data_path)
    X, y = car[FEATURES], car[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state)

    lr_pipe = build_pipeline(LinearRegression(), X)
    lr_pipe.fit(X_train, y_train)
    lr_metrics = evaluate(lr_pipe, X_test, y_test)

    Path(model_path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(lr_pipe, model_path)

    # 5-fold cross-validation: a less split-dependent estimate than a single hold-out score
    cv_scores = cross_val_score(build_pipeline(LinearRegression(), X), X, y,
                                cv=KFold(5, shuffle=True, random_state=random_state), scoring="r2")

    comparison = [{"model": "Linear Regression", **lr_metrics}]
    if compare:
        candidates = {
            "Random Forest": RandomForestRegressor(n_estimators=200, random_state=random_state, n_jobs=1),
            "Gradient Boosting": GradientBoostingRegressor(random_state=random_state),
        }
        for name, est in candidates.items():
            pipe = build_pipeline(est, X)
            pipe.fit(X_train, y_train)
            comparison.append({"model": name, **evaluate(pipe, X_test, y_test)})

    best = max(comparison, key=lambda m: m["r2"])["model"]
    metrics = {
        "model_name": "Linear Regression",
        "features": FEATURES,
        "target": TARGET,
        "training_records": int(len(X_train)),
        "testing_records": int(len(X_test)),
        "total_records": int(len(car)),
        "test_size": test_size,
        "random_state": random_state,
        "r2": lr_metrics["r2"],
        "mae": lr_metrics["mae"],
        "rmse": lr_metrics["rmse"],
        "cv_r2_mean": float(cv_scores.mean()),
        "cv_r2_std": float(cv_scores.std()),
        "cv_folds": 5,
        "comparison": comparison,
        "best_model_by_r2": best,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    Path(metrics_path).write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def main():
    parser = argparse.ArgumentParser(description="Train the used-car price model.")
    parser.add_argument("--no-compare", action="store_true",
                        help="skip Random Forest / Gradient Boosting comparison")
    args = parser.parse_args()
    try:
        m = train(compare=not args.no_compare)
    except FileNotFoundError as err:
        print(f"ERROR: {err}")
        sys.exit(1)
    print(f"Train / test records : {m['training_records']} / {m['testing_records']}")
    print(f"{'Model':<20}{'R2':>10}{'MAE':>14}{'RMSE':>14}")
    for row in m["comparison"]:
        print(f"{row['model']:<20}{row['r2']:>10.4f}{row['mae']:>14,.0f}{row['rmse']:>14,.0f}")
    print(f"5-fold CV R2 (LR)    : {m['cv_r2_mean']:.4f} +/- {m['cv_r2_std']:.4f}")
    print(f"Deployed model       : Linear Regression -> {MODEL_PATH}")
    print(f"Metrics saved to     : {METRICS_PATH}")


if __name__ == "__main__":
    main()
