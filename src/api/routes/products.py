from fastapi import APIRouter, Depends, Query
from typing import List

from src.api.auth import verify_api_key
from src.api.schemas.responses import TopProduct
from src.database.session import get_db
from src.services import kpi_service

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("/top", response_model=List[TopProduct], dependencies=[Depends(verify_api_key)])
async def top_products(
    days: int = Query(90, ge=1, le=730),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(get_db),
):
    """Top products by revenue for the selected period."""
    return await kpi_service.get_top_products(db, limit, days)
