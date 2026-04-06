from fastapi import APIRouter, Depends, Query
from typing import List

from src.api.auth import verify_api_key
from src.api.schemas.responses import (
    RevenueSummary, RevenueTrendItem, CountryRevenue, ReturnRate
)
from src.database.session import get_db
from src.services import kpi_service

router = APIRouter(prefix="/kpis", tags=["KPIs"])


@router.get("/revenue", response_model=RevenueSummary, dependencies=[Depends(verify_api_key)])
async def revenue_summary(
    days: int = Query(90, ge=1, le=730, description="Lookback window in days"),
    db=Depends(get_db),
):
    """Overall revenue KPIs for the selected period."""
    return await kpi_service.get_revenue_summary(db, days)


@router.get("/revenue/trend", response_model=List[RevenueTrendItem], dependencies=[Depends(verify_api_key)])
async def revenue_trend(
    days: int = Query(90, ge=7, le=730),
    db=Depends(get_db),
):
    """Daily revenue trend — one row per day."""
    return await kpi_service.get_revenue_trend(db, days)


@router.get("/revenue/by-country", response_model=List[CountryRevenue], dependencies=[Depends(verify_api_key)])
async def revenue_by_country(
    days: int = Query(90, ge=1, le=730),
    db=Depends(get_db),
):
    """Revenue broken down by country."""
    return await kpi_service.get_revenue_by_country(db, days)


@router.get("/returns", response_model=ReturnRate, dependencies=[Depends(verify_api_key)])
async def return_rate(
    days: int = Query(90, ge=1, le=730),
    db=Depends(get_db),
):
    """Return rate and value for the selected period."""
    return await kpi_service.get_return_rate(db, days)
