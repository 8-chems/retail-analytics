"""Price elasticity analysis and revenue optimization."""

import numpy as np
import pandas as pd
from typing import Dict, List


def estimate_elasticity(df: pd.DataFrame, stock_code: str) -> Dict:
    """
    Estimate price elasticity for one product using log-log OLS regression.
    df: transactions with StockCode, UnitPrice, Quantity
    Returns dict with elasticity, r2, recommendation.
    """
    from scipy.stats import linregress

    prod = df[df["StockCode"] == stock_code].copy()
    if len(prod) < 20:
        return {"stock_code": stock_code, "elasticity": None, "error": "insufficient data"}

    # Aggregate by invoice: avg price, total qty
    agg = prod.groupby("InvoiceNo").agg(
        avg_price=("UnitPrice", "mean"),
        total_qty=("Quantity", "sum"),
    ).reset_index()
    agg = agg[(agg["avg_price"] > 0) & (agg["total_qty"] > 0)]

    if len(agg) < 10:
        return {"stock_code": stock_code, "elasticity": None, "error": "not enough variation"}

    log_p = np.log(agg["avg_price"])
    log_q = np.log(agg["total_qty"])

    slope, intercept, r_value, p_value, std_err = linregress(log_p, log_q)

    recommendation = "hold"
    if slope < -1.5:
        recommendation = "reduce_price"   # highly elastic
    elif slope > -0.5:
        recommendation = "increase_price"  # inelastic

    return {
        "stock_code":    stock_code,
        "elasticity":    round(slope, 4),
        "r_squared":     round(r_value ** 2, 4),
        "p_value":       round(p_value, 4),
        "recommendation": recommendation,
        "current_avg_price": round(agg["avg_price"].mean(), 2),
    }


def simulate_price_impact(elasticity: float, current_price: float, current_revenue: float,
                           price_changes: List[float] = None) -> List[Dict]:
    """
    Simulate revenue impact for different price change percentages.
    Returns list of scenarios.
    """
    if price_changes is None:
        price_changes = [-0.20, -0.10, -0.05, 0.0, 0.05, 0.10, 0.20]

    scenarios = []
    for pct in price_changes:
        new_price   = current_price * (1 + pct)
        qty_change  = elasticity * pct          # % change in quantity
        new_qty_idx = 1 + qty_change            # multiplier
        new_revenue = current_revenue * (1 + pct) * new_qty_idx

        scenarios.append({
            "price_change_pct": round(pct * 100, 1),
            "new_price":        round(new_price, 2),
            "qty_multiplier":   round(new_qty_idx, 4),
            "projected_revenue": round(new_revenue, 2),
            "revenue_change_pct": round((new_revenue / current_revenue - 1) * 100, 2),
        })

    return scenarios


def optimal_price(elasticity: float, current_price: float, cost_price: float) -> Dict:
    """
    Find margin-maximising price using elasticity.
    Lerner condition: (P - MC) / P = -1 / elasticity
    """
    if elasticity is None or elasticity >= 0:
        return {"optimal_price": current_price, "note": "invalid elasticity"}

    # Solve: P* = MC * elasticity / (1 + elasticity)
    optimal = cost_price * abs(elasticity) / (abs(elasticity) - 1)
    optimal = max(optimal, cost_price * 1.05)  # floor: 5% above cost

    return {
        "optimal_price":     round(optimal, 2),
        "current_price":     round(current_price, 2),
        "change_pct":        round((optimal / current_price - 1) * 100, 1),
        "cost_price":        round(cost_price, 2),
        "implied_margin_pct": round((optimal - cost_price) / optimal * 100, 1),
    }
