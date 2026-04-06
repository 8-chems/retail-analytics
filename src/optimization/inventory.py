"""Inventory optimisation — reorder point, safety stock, EOQ."""

import math
from typing import Dict, List

import numpy as np
import pandas as pd


def compute_reorder_point(avg_daily_demand: float, lead_time_days: int,
                           std_daily_demand: float, service_level: float = 0.95) -> Dict:
    """
    ROP = avg_demand * lead_time + safety_stock
    Safety stock = z * σ_d * √(lead_time)
    """
    from scipy.stats import norm
    z = norm.ppf(service_level)

    safety_stock  = z * std_daily_demand * math.sqrt(lead_time_days)
    reorder_point = avg_daily_demand * lead_time_days + safety_stock

    return {
        "reorder_point":     round(reorder_point),
        "safety_stock":      round(safety_stock),
        "z_score":           round(z, 3),
        "service_level_pct": round(service_level * 100, 1),
    }


def compute_eoq(annual_demand: float, order_cost: float, holding_cost_per_unit: float) -> Dict:
    """
    Economic Order Quantity: EOQ = √(2 * D * S / H)
    """
    if holding_cost_per_unit <= 0 or annual_demand <= 0:
        return {"eoq": 0, "error": "invalid inputs"}

    eoq = math.sqrt(2 * annual_demand * order_cost / holding_cost_per_unit)
    orders_per_year = annual_demand / eoq
    avg_inventory   = eoq / 2
    total_cost      = orders_per_year * order_cost + avg_inventory * holding_cost_per_unit

    return {
        "eoq":              round(eoq),
        "orders_per_year":  round(orders_per_year, 1),
        "avg_inventory":    round(avg_inventory),
        "annual_total_cost": round(total_cost, 2),
    }


def analyse_inventory(products_df: pd.DataFrame, sales_df: pd.DataFrame,
                       lead_time_days: int = 7, order_cost: float = 25.0,
                       holding_rate: float = 0.25) -> pd.DataFrame:
    """
    Full inventory analysis for all products.
    products_df: stock_code, unit_price, cost_price, current_stock
    sales_df:    StockCode, InvoiceDate, Quantity (positive only)
    Returns DataFrame with ROP, safety stock, EOQ, status per product.
    """
    results = []
    for _, prod in products_df.iterrows():
        sc = prod["stock_code"]
        prod_sales = sales_df[sales_df["StockCode"] == sc]

        if len(prod_sales) < 7:
            daily_demand = 1.0
            daily_std    = 0.5
        else:
            daily = prod_sales.groupby(prod_sales["InvoiceDate"].dt.date)["Quantity"].sum()
            daily_demand = daily.mean()
            daily_std    = daily.std() if len(daily) > 1 else daily_demand * 0.3

        rop = compute_reorder_point(daily_demand, lead_time_days, daily_std)
        cost = prod.get("cost_price", prod["unit_price"] * 0.6)
        annual_demand = daily_demand * 365
        eoq = compute_eoq(annual_demand, order_cost, cost * holding_rate)

        current = int(prod.get("current_stock", 0))
        rp      = rop["reorder_point"]
        ss      = rop["safety_stock"]

        if current == 0:
            status = "OUT_OF_STOCK"
        elif current <= ss:
            status = "CRITICAL"
        elif current <= rp:
            status = "REORDER"
        else:
            status = "OK"

        results.append({
            "stock_code":      sc,
            "description":     prod.get("description", ""),
            "current_stock":   current,
            "reorder_point":   rp,
            "safety_stock":    ss,
            "eoq":             eoq["eoq"],
            "avg_daily_demand": round(daily_demand, 2),
            "status":          status,
            "units_to_order":  max(0, eoq["eoq"] if current <= rp else 0),
        })

    return pd.DataFrame(results)
