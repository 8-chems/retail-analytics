"""
Power BI — flat table endpoints.
Each endpoint returns a JSON array that Power Query parses directly into a
table with zero transformation. One row per logical grain.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from typing import List, Dict, Any

from src.api.auth import verify_api_key
from src.database.session import get_db

router = APIRouter(prefix="/powerbi", tags=["Power BI"])


@router.get("/sales", dependencies=[Depends(verify_api_key)])
async def powerbi_sales(
    period_days: int = Query(365, ge=7, le=730),
    db=Depends(get_db),
) -> List[Dict[str, Any]]:
    """Flat sales table — one row per day per country. Zero Power Query transformation needed."""
    result = await db.execute(text("""
        SELECT
            t.date,
            t.month,
            t.quarter,
            t.year,
            t.week,
            t.day_name,
            t.is_weekend,
            c.country,
            c.region,
            SUM(f.total_price)             AS revenue,
            COUNT(DISTINCT f.invoice_no)   AS transactions,
            COUNT(DISTINCT f.customer_key) AS unique_customers,
            AVG(f.unit_price)              AS avg_price,
            SUM(f.quantity)                AS units_sold
        FROM fact_sales f
        JOIN dim_time    t ON f.time_key    = t.time_key
        JOIN dim_country c ON f.country_key = c.country_key
        WHERE t.date >= CURRENT_DATE - :days * INTERVAL '1 day'
          AND f.is_return = false
        GROUP BY t.date, t.month, t.quarter, t.year, t.week, t.day_name, t.is_weekend,
                 c.country, c.region
        ORDER BY t.date
    """), {"days": period_days})
    rows = result.mappings().all()
    return [dict(r) for r in rows]


@router.get("/customers", dependencies=[Depends(verify_api_key)])
async def powerbi_customers(db=Depends(get_db)) -> List[Dict[str, Any]]:
    """One row per customer — RFM scores, segment, CLV, churn probability."""
    result = await db.execute(text("""
        SELECT
            customer_id,
            country,
            segment,
            clv,
            recency_days,
            frequency,
            monetary,
            rfm_score,
            churn_probability,
            first_purchase_date
        FROM dim_customer
        ORDER BY clv DESC
    """))
    return [dict(r) for r in result.mappings()]


@router.get("/products", dependencies=[Depends(verify_api_key)])
async def powerbi_products(
    period_days: int = Query(365, ge=7, le=730),
    db=Depends(get_db),
) -> List[Dict[str, Any]]:
    """One row per product — sales metrics, margin, stock status."""
    result = await db.execute(text("""
        SELECT
            p.stock_code,
            p.description,
            p.unit_price,
            p.cost_price,
            p.current_stock,
            p.reorder_point,
            p.safety_stock,
            COALESCE(s.revenue, 0)       AS revenue,
            COALESCE(s.units_sold, 0)    AS units_sold,
            COALESCE(s.orders, 0)        AS orders,
            COALESCE(s.avg_price, p.unit_price) AS avg_selling_price,
            ROUND(COALESCE(
                (s.avg_price - p.cost_price) / NULLIF(s.avg_price, 0) * 100, 0
            )::numeric, 2)               AS gross_margin_pct,
            CASE
                WHEN p.current_stock = 0              THEN 'OUT_OF_STOCK'
                WHEN p.current_stock <= p.safety_stock THEN 'CRITICAL'
                WHEN p.current_stock <= p.reorder_point THEN 'REORDER'
                ELSE 'OK'
            END AS stock_status
        FROM dim_product p
        LEFT JOIN (
            SELECT
                f.product_key,
                SUM(f.total_price)           AS revenue,
                SUM(f.quantity)              AS units_sold,
                COUNT(DISTINCT f.invoice_no) AS orders,
                AVG(f.unit_price)            AS avg_price
            FROM fact_sales f
            JOIN dim_time t ON f.time_key = t.time_key
            WHERE t.date >= CURRENT_DATE - :days * INTERVAL '1 day'
              AND f.is_return = false
            GROUP BY f.product_key
        ) s ON p.product_key = s.product_key
        ORDER BY revenue DESC NULLS LAST
    """), {"days": period_days})
    return [dict(r) for r in result.mappings()]


@router.get("/inventory", dependencies=[Depends(verify_api_key)])
async def powerbi_inventory(db=Depends(get_db)) -> List[Dict[str, Any]]:
    """Stock alert table — reorder status for every product."""
    result = await db.execute(text("""
        SELECT
            p.stock_code,
            p.description,
            p.current_stock,
            p.reorder_point,
            p.safety_stock,
            p.unit_price,
            p.cost_price,
            CASE
                WHEN p.current_stock = 0               THEN 'OUT_OF_STOCK'
                WHEN p.current_stock <= p.safety_stock  THEN 'CRITICAL'
                WHEN p.current_stock <= p.reorder_point THEN 'REORDER'
                ELSE 'OK'
            END AS stock_status,
            GREATEST(0, p.reorder_point - p.current_stock) AS units_to_reorder
        FROM dim_product p
        ORDER BY
            CASE
                WHEN p.current_stock = 0               THEN 1
                WHEN p.current_stock <= p.safety_stock  THEN 2
                WHEN p.current_stock <= p.reorder_point THEN 3
                ELSE 4
            END,
            units_to_reorder DESC
    """))
    return [dict(r) for r in result.mappings()]


@router.get("/basket_rules", dependencies=[Depends(verify_api_key)])
async def powerbi_basket(
    min_lift: float = Query(1.2, ge=1.0),
    db=Depends(get_db),
) -> List[Dict[str, Any]]:
    """Association rules — antecedent, consequent, lift, confidence."""
    result = await db.execute(text("""
        SELECT antecedent, consequent, support, confidence, lift
        FROM basket_rules
        WHERE lift >= :min_lift
        ORDER BY lift DESC
    """), {"min_lift": min_lift})
    return [dict(r) for r in result.mappings()]


@router.get("/segments", dependencies=[Depends(verify_api_key)])
async def powerbi_segments(db=Depends(get_db)) -> List[Dict[str, Any]]:
    """Customer segment summary — counts and averages per segment."""
    result = await db.execute(text("""
        SELECT
            segment,
            COUNT(*)               AS customer_count,
            ROUND(AVG(clv)::numeric, 2)           AS avg_clv,
            ROUND(SUM(clv)::numeric, 2)            AS total_clv,
            ROUND(AVG(recency_days)::numeric, 1)   AS avg_recency_days,
            ROUND(AVG(frequency)::numeric, 1)      AS avg_frequency,
            ROUND(AVG(monetary)::numeric, 2)       AS avg_monetary,
            ROUND(AVG(churn_probability)::numeric, 4) AS avg_churn_prob
        FROM dim_customer
        GROUP BY segment
        ORDER BY avg_clv DESC
    """))
    return [dict(r) for r in result.mappings()]
