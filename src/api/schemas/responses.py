from datetime import date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class RevenueSummary(BaseModel):
    total_revenue: Optional[float] = None
    total_orders: Optional[int] = None
    unique_customers: Optional[int] = None
    avg_order_value: Optional[float] = None
    units_sold: Optional[int] = None
    revenue_per_day: Optional[float] = None


class RevenueTrendItem(BaseModel):
    date: date
    month: int
    year: int
    quarter: int
    revenue: float
    orders: int
    units_sold: int


class CountryRevenue(BaseModel):
    country: str
    region: Optional[str] = None
    revenue: float
    orders: int
    customers: int


class TopProduct(BaseModel):
    stock_code: str
    description: Optional[str] = None
    revenue: float
    units_sold: int
    orders: int
    avg_price: float
    current_stock: Optional[int] = None
    reorder_point: Optional[int] = None


class CustomerSegment(BaseModel):
    segment: str
    customer_count: int
    avg_clv: float
    avg_recency: float
    avg_frequency: float
    avg_monetary: float
    avg_churn_prob: float


class ChurnRiskCustomer(BaseModel):
    customer_id: str
    country: Optional[str] = None
    segment: Optional[str] = None
    clv: float
    recency_days: int
    frequency: int
    monetary: float
    churn_probability: float


class InventoryAlert(BaseModel):
    stock_code: str
    description: Optional[str] = None
    current_stock: int
    reorder_point: int
    safety_stock: int
    stock_status: str
    units_to_reorder: int


class BasketRuleItem(BaseModel):
    antecedent: str
    consequent: str
    support: float
    confidence: float
    lift: float


class ForecastItem(BaseModel):
    stock_code: str
    forecast_date: date
    predicted_demand: float
    lower_bound: float
    upper_bound: float


class ReturnRate(BaseModel):
    sales_count: Optional[int] = None
    return_count: Optional[int] = None
    sales_revenue: Optional[float] = None
    return_value: Optional[float] = None
    return_rate_pct: Optional[float] = None


class HealthCheck(BaseModel):
    status: str
    environment: str
    database: str
    version: str = "1.0.0"
