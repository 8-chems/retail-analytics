"""Customer segmentation — K-Means on RFM features with MLflow tracking."""

import logging
import os

import mlflow
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from src.config.settings import settings

log = logging.getLogger(__name__)


def run_segmentation(df_rfm: pd.DataFrame, n_clusters: int = 6) -> pd.DataFrame:
    """
    Fit K-Means on RFM features. Logs params + metrics to MLflow.
    Returns df_rfm with added 'km_segment' column.
    """
    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    mlflow.set_experiment("customer_segmentation")

    features = ["recency", "frequency", "monetary"]
    X = df_rfm[features].copy()
    X["recency"] = np.log1p(X["recency"])
    X["monetary"] = np.log1p(X["monetary"])

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    with mlflow.start_run(run_name="kmeans_rfm"):
        mlflow.log_param("n_clusters", n_clusters)
        mlflow.log_param("features", features)

        km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = km.fit_predict(X_scaled)

        inertia = km.inertia_
        mlflow.log_metric("inertia", round(inertia, 2))

        # Silhouette score
        try:
            from sklearn.metrics import silhouette_score
            sil = silhouette_score(X_scaled, labels, sample_size=min(1000, len(X_scaled)))
            mlflow.log_metric("silhouette_score", round(sil, 4))
        except Exception:
            pass

        df_rfm = df_rfm.copy()
        df_rfm["km_cluster"] = labels

        # Label clusters by monetary mean
        cluster_means = df_rfm.groupby("km_cluster")["monetary"].mean().sort_values(ascending=False)
        label_map = {c: f"Cluster_{i+1}" for i, c in enumerate(cluster_means.index)}
        df_rfm["km_segment"] = df_rfm["km_cluster"].map(label_map)

        mlflow.sklearn.log_model(km, "kmeans_model")
        log.info(f"Segmentation complete — inertia={inertia:.0f}, clusters={n_clusters}")

    return df_rfm
