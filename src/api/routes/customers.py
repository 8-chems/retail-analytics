from fastapi import APIRouter, Depends, Query
from typing import List

from src.api.auth import verify_api_key
from src.api.schemas.responses import CustomerSegment, ChurnRiskCustomer
from src.database.session import get_db
from src.services import kpi_service

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("/segments", response_model=List[CustomerSegment], dependencies=[Depends(verify_api_key)])
async def customer_segments(db=Depends(get_db)):
    """RFM customer segments with aggregate stats."""
    return await kpi_service.get_customer_segments(db)


@router.get("/churn-risk", response_model=List[ChurnRiskCustomer], dependencies=[Depends(verify_api_key)])
async def churn_risk(
    threshold: float = Query(0.7, ge=0.0, le=1.0, description="Churn probability threshold"),
    db=Depends(get_db),
):
    """Customers at high churn risk above the given probability threshold."""
    return await kpi_service.get_churn_risk(db, threshold)
