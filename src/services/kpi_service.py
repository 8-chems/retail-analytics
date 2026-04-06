"""KPI calculations — all business metrics in one place."""

from datetime import date, timedelta
from typing import Any, Dict, List

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_revenue_summary(db: AsyncSession, days: int = 90) -> Dict[str, Any]:
    result = await db.execute(text("""
        SELECT
            SUM(f.total_price)                                   AS total_revenue,
            COUNT(DISTINCT f.invoice_no)                         AS total_orders,
            COUNT(DISTINCT f.customer_key)                       AS unique_customers,
            AVG(f.total_price)                                   AS avg_order_value,
            SUM(f.quantity)                                      AS units_sold,
            SUM(f.total_price) / NULLIF(COUNT(DISTINCT t.date), 0) AS revenue_per_day
        FROM fact_sales f
        JOIN dim_time t ON f.time_key = t.time_key
        WHERE t.date >= CURRENT_DATE - :days * INTERVAL '1 day'
          AND f.is_return = false
    """), {"days": days})
    row = result.mappings().first()
    return dict(row) if row else {}


async def get_revenue_by_country(db: AsyncSession, days: int = 90) -> List[Dict]:
    result = await db.execute(text("""
        SELECT
            c.country,
            c.region,
            SUM(f.total_price)             AS revenue,
            COUNT(DISTINCT f.invoice_no)   AS orders,
            COUNT(DISTINCT f.customer_key) AS customers
        FROM fact_sales f
        JOIN dim_time    t ON f.time_key    = t.time_key
        JOIN dim_country c ON f.country_key = c.country_key
        WHERE t.date >= CURRENT_DATE - :days * INTERVAL '1 day'
          AND f.is_return = false
        GROUP BY c.country, c.region
        ORDER BY revenue DESC
    """), {"days": days})
    return [dict(r) for r in result.mappings()]


async def get_revenue_trend(db: AsyncSession, days: int = 90) -> List[Dict]:
    result = await db.execute(text("""
        SELECT
            t.date,
            t.month,
            t.year,
            t.quarter,
            SUM(f.total_price)           AS revenue,
            COUNT(DISTINCT f.invoice_no) AS orders,
            SUM(f.quantity)              AS units_sold
        FROM fact_sales f
        JOIN dim_time t ON f.time_key = t.time_key
        WHERE t.date >= CURRENT_DATE - :days * INTERVAL '1 day'
          AND f.is_return = false
        GROUP BY t.date, t.month, t.year, t.quarter
        ORDER BY t.date
    """), {"days": days})
    return [dict(r) for r in result.mappings()]


async def get_top_products(db: AsyncSession, limit: int = 20, days: int = 90) -> List[Dict]:
    result = await db.execute(text("""
        SELECT
            p.stock_code,
            p.description,
            SUM(f.total_price)           AS revenue,
            SUM(f.quantity)              AS units_sold,
            COUNT(DISTINCT f.invoice_no) AS orders,
            AVG(f.unit_price)            AS avg_price,
            p.current_stock,
            p.reorder_point
        FROM fact_sales f
        JOIN dim_product p ON f.product_key = p.product_key
        JOIN dim_time    t ON f.time_key    = t.time_key
        WHERE t.date >= CURRENT_DATE - :days * INTERVAL '1 day'
          AND f.is_return = false
        GROUP BY p.stock_code, p.description, p.current_stock, p.reorder_point
        ORDER BY revenue DESC
        LIMIT :limit
    """), {"limit": limit, "days": days})
    return [dict(r) for r in result.mappings()]


async def get_customer_segments(db: AsyncSession) -> List[Dict]:
    result = await db.execute(text("""
        SELECT
            segment,
            COUNT(*)           AS customer_count,
            AVG(clv)           AS avg_clv,
            AVG(recency_days)  AS avg_recency,
            AVG(frequency)     AS avg_frequency,
            AVG(monetary)      AS avg_monetary,
            AVG(churn_probability) AS avg_churn_prob
        FROM dim_customer
        GROUP BY segment
        ORDER BY avg_clv DESC
    """))
    return [dict(r) for r in result.mappings()]


async def get_churn_risk(db: AsyncSession, threshold: float = 0.7) -> List[Dict]:
    result = await db.execute(text("""
        SELECT
            customer_id,
            country,
            segment,
            clv,
            recency_days,
            frequency,
            monetary,
            churn_probability
        FROM dim_customer
        WHERE churn_probability >= :threshold
        ORDER BY clv DESC
        LIMIT 100
    """), {"threshold": threshold})
    return [dict(r) for r in result.mappings()]


async def get_inventory_alerts(db: AsyncSession) -> List[Dict]:
    result = await db.execute(text("""
        SELECT
            p.stock_code,
            p.description,
            p.current_stock,
            p.reorder_point,
            p.safety_stock,
            CASE
                WHEN p.current_stock = 0           THEN 'OUT_OF_STOCK'
                WHEN p.current_stock <= p.safety_stock THEN 'CRITICAL'
                WHEN p.current_stock <= p.reorder_point THEN 'REORDER'
                ELSE 'OK'
            END AS stock_status,
            p.reorder_point - p.current_stock AS units_to_reorder
        FROM dim_product p
        WHERE p.current_stock <= p.reorder_point
        ORDER BY stock_status, units_to_reorder DESC
    """))
    return [dict(r) for r in result.mappings()]


async def get_return_rate(db: AsyncSession, days: int = 90) -> Dict[str, Any]:
    result = await db.execute(text("""
        SELECT
            COUNT(*) FILTER (WHERE is_return = false) AS sales_count,
            COUNT(*) FILTER (WHERE is_return = true)  AS return_count,
            SUM(total_price) FILTER (WHERE is_return = false) AS sales_revenue,
            ABS(SUM(total_price) FILTER (WHERE is_return = true)) AS return_value
        FROM fact_sales f
        JOIN dim_time t ON f.time_key = t.time_key
        WHERE t.date >= CURRENT_DATE - :days * INTERVAL '1 day'
    """), {"days": days})
    row = result.mappings().first()
    if row:
        d = dict(row)
        d["return_rate_pct"] = round(
            100 * (d["return_count"] or 0) / max(d["sales_count"] or 1, 1), 2
        )
        return d
    return {}
