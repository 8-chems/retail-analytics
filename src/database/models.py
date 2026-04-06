from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Date, DateTime, Text,
    ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import DeclarativeBase, relationship
from sqlalchemy.sql import func


class Base(DeclarativeBase):
    pass


class DimCustomer(Base):
    __tablename__ = "dim_customer"

    customer_key = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(50), unique=True, nullable=False)
    country = Column(String(100))
    first_purchase_date = Column(Date)
    segment = Column(String(50))
    clv = Column(Float, default=0.0)
    churn_probability = Column(Float, default=0.0)
    recency_days = Column(Integer, default=0)
    frequency = Column(Integer, default=0)
    monetary = Column(Float, default=0.0)
    rfm_score = Column(String(10))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    sales = relationship("FactSales", back_populates="customer")


class DimProduct(Base):
    __tablename__ = "dim_product"

    product_key = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(50), unique=True, nullable=False)
    description = Column(Text)
    category = Column(String(100))
    unit_price = Column(Float)
    cost_price = Column(Float)
    reorder_point = Column(Integer, default=0)
    safety_stock = Column(Integer, default=0)
    current_stock = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    sales = relationship("FactSales", back_populates="product")


class DimTime(Base):
    __tablename__ = "dim_time"

    time_key = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date, unique=True, nullable=False)
    day_of_week = Column(Integer)
    day_name = Column(String(20))
    week = Column(Integer)
    month = Column(Integer)
    month_name = Column(String(20))
    quarter = Column(Integer)
    year = Column(Integer)
    is_weekend = Column(Boolean, default=False)

    sales = relationship("FactSales", back_populates="time")


class DimCountry(Base):
    __tablename__ = "dim_country"

    country_key = Column(Integer, primary_key=True, autoincrement=True)
    country = Column(String(100), unique=True, nullable=False)
    region = Column(String(100))

    sales = relationship("FactSales", back_populates="country_dim")


class FactSales(Base):
    __tablename__ = "fact_sales"

    sale_id = Column(String(100), primary_key=True)
    customer_key = Column(Integer, ForeignKey("dim_customer.customer_key"))
    product_key = Column(Integer, ForeignKey("dim_product.product_key"))
    time_key = Column(Integer, ForeignKey("dim_time.time_key"))
    country_key = Column(Integer, ForeignKey("dim_country.country_key"))
    invoice_no = Column(String(50))
    quantity = Column(Integer)
    unit_price = Column(Float)
    total_price = Column(Float)
    is_return = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    customer = relationship("DimCustomer", back_populates="sales")
    product = relationship("DimProduct", back_populates="sales")
    time = relationship("DimTime", back_populates="sales")
    country_dim = relationship("DimCountry", back_populates="sales")


class BasketRule(Base):
    __tablename__ = "basket_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    antecedent = Column(Text, nullable=False)
    consequent = Column(Text, nullable=False)
    support = Column(Float)
    confidence = Column(Float)
    lift = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("antecedent", "consequent"),)


class Forecast(Base):
    __tablename__ = "forecasts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(50), nullable=False)
    forecast_date = Column(Date, nullable=False)
    predicted_demand = Column(Float)
    lower_bound = Column(Float)
    upper_bound = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("stock_code", "forecast_date"),)
