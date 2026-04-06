from fastapi import APIRouter, Depends, Query
from typing import List

from sqlalchemy import text

from src.api.auth import verify_api_key
from src.api.schemas.responses import BasketRuleItem, ForecastItem
from src.database.session import get_db

router = APIRouter(prefix="/ml", tags=["ML"])


@router.get("/basket-rules", response_model=List[BasketRuleItem], dependencies=[Depends(verify_api_key)])
async def basket_rules(
    min_lift: float = Query(1.2, ge=1.0, description="Minimum lift threshold"),
    limit: int = Query(50, ge=1, le=200),
    db=Depends(get_db),
):
    """Association rules from market basket analysis."""
    result = await db.execute(text("""
        SELECT antecedent, consequent, support, confidence, lift
        FROM basket_rules
        WHERE lift >= :min_lift
        ORDER BY lift DESC
        LIMIT :limit
    """), {"min_lift": min_lift, "limit": limit})
    return [dict(r) for r in result.mappings()]


@router.get("/forecasts", response_model=List[ForecastItem], dependencies=[Depends(verify_api_key)])
async def forecasts(
    stock_code: str = Query(None, description="Filter by stock code"),
    db=Depends(get_db),
):
    """30-day demand forecasts per product."""
    if stock_code:
        result = await db.execute(text("""
            SELECT stock_code, forecast_date, predicted_demand, lower_bound, upper_bound
            FROM forecasts
            WHERE stock_code = :sc
            ORDER BY forecast_date
        """), {"sc": stock_code})
    else:
        result = await db.execute(text("""
            SELECT stock_code, forecast_date, predicted_demand, lower_bound, upper_bound
            FROM forecasts
            ORDER BY stock_code, forecast_date
        """))
    return [dict(r) for r in result.mappings()]
