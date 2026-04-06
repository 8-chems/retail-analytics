"""Churn prediction — XGBoost binary classifier with MLflow tracking."""

import logging

import mlflow
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, classification_report
from sklearn.preprocessing import StandardScaler

from src.config.settings import settings

log = logging.getLogger(__name__)


def build_churn_features(df_rfm: pd.DataFrame, days_threshold: int = 180) -> pd.DataFrame:
    """
    Label customers as churned if recency > threshold.
    Build feature matrix from RFM + derived features.
    """
    df = df_rfm.copy()
    df["churned"] = (df["recency"] > days_threshold).astype(int)
    df["log_recency"]   = np.log1p(df["recency"])
    df["log_frequency"] = np.log1p(df["frequency"])
    df["log_monetary"]  = np.log1p(df["monetary"])
    df["avg_order"]     = df["monetary"] / (df["frequency"] + 1e-9)
    df["purchase_rate"] = df["frequency"] / (df["recency"] + 1)
    return df


def train_churn_model(df_rfm: pd.DataFrame, days_threshold: int = 180):
    """
    Train XGBoost churn classifier. Logs to MLflow.
    Returns (model, scaler, feature_names).
    """
    try:
        import xgboost as xgb
    except ImportError:
        log.warning("XGBoost not installed — skipping churn model")
        return None, None, None

    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    mlflow.set_experiment("churn_prediction")

    df = build_churn_features(df_rfm, days_threshold)

    features = ["log_recency", "log_frequency", "log_monetary", "avg_order", "purchase_rate"]
    X = df[features].values
    y = df["churned"].values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s  = scaler.transform(X_test)

    params = {
        "n_estimators":   200,
        "max_depth":      4,
        "learning_rate":  0.05,
        "subsample":      0.8,
        "colsample_bytree": 0.8,
        "scale_pos_weight": (y == 0).sum() / max((y == 1).sum(), 1),
        "random_state":   42,
        "eval_metric":    "logloss",
    }

    with mlflow.start_run(run_name="xgboost_churn"):
        mlflow.log_params(params)
        mlflow.log_param("days_threshold", days_threshold)
        mlflow.log_param("n_train", len(X_train))
        mlflow.log_param("churn_rate", round(y.mean(), 4))

        model = xgb.XGBClassifier(**params)
        model.fit(X_train_s, y_train, eval_set=[(X_test_s, y_test)], verbose=False)

        y_prob = model.predict_proba(X_test_s)[:, 1]
        auc = roc_auc_score(y_test, y_prob)
        mlflow.log_metric("roc_auc", round(auc, 4))

        report = classification_report(y_test, (y_prob > 0.5).astype(int), output_dict=True)
        mlflow.log_metric("precision_churn", round(report.get("1", {}).get("precision", 0), 4))
        mlflow.log_metric("recall_churn",    round(report.get("1", {}).get("recall",    0), 4))

        mlflow.xgboost.log_model(model, "xgb_churn_model")
        log.info(f"Churn model trained — AUC={auc:.4f}, churn_rate={y.mean():.2%}")

    return model, scaler, features
