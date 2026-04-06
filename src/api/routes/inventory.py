from fastapi import APIRouter, Depends
from typing import List

from src.api.auth import verify_api_key
from src.api.schemas.responses import InventoryAlert
from src.database.session import get_db
from src.services import kpi_service

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("/alerts", response_model=List[InventoryAlert], dependencies=[Depends(verify_api_key)])
async def inventory_alerts(db=Depends(get_db)):
    """Products at or below their reorder point."""
    return await kpi_service.get_inventory_alerts(db)
