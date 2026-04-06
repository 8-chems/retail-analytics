"""Feature engineering — RFM, date, price, and behavioural features."""

import numpy as np
import pandas as pd


def compute_rfm(df: pd.DataFrame, snapshot_date=None) -> pd.DataFrame:
    """
    Compute Recency, Frequency, Monetary from raw transactions.
    df must have: CustomerID, InvoiceNo, InvoiceDate, TotalPrice
    """
    if snapshot_date is None:
        snapshot_date = df["InvoiceDate"].max()

    rfm = df.groupby("CustomerID").agg(
        recency   = ("InvoiceDate", lambda x: (snapshot_date - x.max()).days),
        frequency = ("InvoiceNo",   "nunique"),
        monetary  = ("TotalPrice",  "sum"),
    ).reset_index()

    # Quintile scoring
    rfm["R"] = pd.qcut(rfm["recency"], 5, labels=[5,4,3,2,1], duplicates="drop").astype(int)
    rfm["F"] = pd.qcut(rfm["frequency"].rank(method="first"), 5, labels=[1,2,3,4,5]).astype(int)
    rfm["M"] = pd.qcut(rfm["monetary"], 5, labels=[1,2,3,4,5], duplicates="drop").astype(int)
    rfm["rfm_score"] = rfm["R"]*100 + rfm["F"]*10 + rfm["M"]

    return rfm


def add_date_features(df: pd.DataFrame, date_col: str = "InvoiceDate") -> pd.DataFrame:
    dt = pd.to_datetime(df[date_col])
    df = df.copy()
    df["day_of_week"]  = dt.dt.dayofweek
    df["month"]        = dt.dt.month
    df["quarter"]      = dt.dt.quarter
    df["year"]         = dt.dt.year
    df["week"]         = dt.dt.isocalendar().week.astype(int)
    df["is_weekend"]   = dt.dt.dayofweek >= 5
    df["day_of_year"]  = dt.dt.dayofyear
    df["sin_month"]    = np.sin(2 * np.pi * df["month"] / 12)
    df["cos_month"]    = np.cos(2 * np.pi * df["month"] / 12)
    return df


def add_price_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["log_unit_price"]  = np.log1p(df["UnitPrice"])
    df["log_total_price"] = np.log1p(df["TotalPrice"])
    df["price_percentile"] = df["UnitPrice"].rank(pct=True)
    return df


def build_customer_features(rfm: pd.DataFrame) -> pd.DataFrame:
    df = rfm.copy()
    df["log_monetary"]    = np.log1p(df["monetary"])
    df["log_frequency"]   = np.log1p(df["frequency"])
    df["avg_order_value"] = df["monetary"] / (df["frequency"] + 1e-9)
    df["purchase_rate"]   = df["frequency"] / (df["recency"] + 1)
    return df


def compute_reorder_point(avg_demand: float, lead_time_days: int, std_demand: float, service_level_z: float = 1.65) -> dict:
    """
    EOQ-based reorder point with safety stock.
    service_level_z: 1.28=90%, 1.65=95%, 2.05=98%
    """
    safety_stock = service_level_z * std_demand * (lead_time_days ** 0.5)
    reorder_point = avg_demand * lead_time_days + safety_stock
    return {
        "reorder_point": round(reorder_point),
        "safety_stock":  round(safety_stock),
    }
