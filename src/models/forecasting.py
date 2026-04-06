"""Demand forecasting — Prophet per-product 30-day forecast with MLflow."""

import logging
from typing import Optional

import mlflow
import pandas as pd

from src.config.settings import settings

log = logging.getLogger(__name__)


def run_forecast(daily_sales: pd.DataFrame, stock_code: str, horizon_days: int = 30) -> Optional[pd.DataFrame]:
    """
    Fit a Prophet model for one product.
    daily_sales: DataFrame with columns [ds, y] (date, units sold)
    Returns forecast DataFrame with [ds, yhat, yhat_lower, yhat_upper]
    """
    try:
        from prophet import Prophet
    except ImportError:
        log.warning("Prophet not installed — skipping forecast")
        return None

    if len(daily_sales) < 30:
        log.warning(f"Not enough data for {stock_code} ({len(daily_sales)} rows)")
        return None

    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    mlflow.set_experiment("demand_forecasting")

    with mlflow.start_run(run_name=f"prophet_{stock_code}"):
        mlflow.log_param("stock_code", stock_code)
        mlflow.log_param("horizon_days", horizon_days)
        mlflow.log_param("n_training_rows", len(daily_sales))

        model = Prophet(
            yearly_seasonality=True,
            weekly_seasonality=True,
            daily_seasonality=False,
            changepoint_prior_scale=0.05,
        )
        model.fit(daily_sales)

        future = model.make_future_dataframe(periods=horizon_days)
        forecast = model.predict(future)
        forecast[["yhat", "yhat_lower", "yhat_upper"]] = forecast[["yhat", "yhat_lower", "yhat_upper"]].clip(lower=0)

        # MAE on training set
        merged = daily_sales.merge(forecast[["ds", "yhat"]], on="ds")
        mae = (merged["y"] - merged["yhat"]).abs().mean()
        mlflow.log_metric("train_mae", round(mae, 4))

        log.info(f"Forecast for {stock_code}: horizon={horizon_days}d, MAE={mae:.2f}")

    tail = forecast.tail(horizon_days)[["ds", "yhat", "yhat_lower", "yhat_upper"]].copy()
    tail["stock_code"] = stock_code
    return tail


def run_all_forecasts(df: pd.DataFrame, top_n: int = 10, horizon_days: int = 30) -> pd.DataFrame:
    """
    Run Prophet forecasts for the top_n products by revenue.
    df: raw transactions with StockCode, InvoiceDate, Quantity, TotalPrice
    Returns combined DataFrame of all forecasts.
    """
    top_products = (
        df[df["Quantity"] > 0]
        .groupby("StockCode")["TotalPrice"]
        .sum()
        .nlargest(top_n)
        .index.tolist()
    )

    all_forecasts = []
    for sc in top_products:
        daily = (
            df[df["StockCode"] == sc]
            .groupby(df["InvoiceDate"].dt.date)["Quantity"]
            .sum()
            .reset_index()
            .rename(columns={"InvoiceDate": "ds", "Quantity": "y"})
        )
        daily["ds"] = pd.to_datetime(daily["ds"])
        result = run_forecast(daily, sc, horizon_days)
        if result is not None:
            all_forecasts.append(result)

    return pd.concat(all_forecasts, ignore_index=True) if all_forecasts else pd.DataFrame()
