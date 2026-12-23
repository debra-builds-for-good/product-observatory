"""Relational schema (SQLAlchemy 2.0 ORM).

Three areas:
  Catalogue and calendar   categories, products, weeks, promotions
  Loyalty transactions     customers, baskets, basket_items
  Ask the data             questions, question_tool_calls (audit log)

Plus two tables that hold the *ground truth* the synthetic data was generated
from. The app never reads them; they exist so the tests and the
/api/evaluation endpoint can measure whether the statistics and the
clustering recover what was planted:
  synthetic_events                 stock-outs and viral spikes injected per product-week
  synthetic_customer_archetypes    the shopper type each customer was generated as

Changes to this file need a migration: `alembic revision --autogenerate -m "..."`.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (JSON, Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index,
                        Integer, MetaData, Numeric, String, Text, UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


TS = DateTime(timezone=True)
MONEY = Numeric(10, 2)


# ---------------------------------------------------------------- catalogue and calendar
class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    products: Mapped[list["Product"]] = relationship(back_populates="category", order_by="Product.name")


class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)          # short slug, e.g. "oat"
    sku: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), index=True)
    base_price: Mapped[Decimal] = mapped_column(MONEY)
    category: Mapped[Category] = relationship(back_populates="products")
    __table_args__ = (CheckConstraint("base_price > 0", name="base_price_positive"),)


class Week(Base):
    """The reporting calendar: weeks commencing Monday."""
    __tablename__ = "weeks"
    week_start: Mapped[date] = mapped_column(Date, primary_key=True)
    week_index: Mapped[int] = mapped_column(Integer, unique=True)          # 0 = oldest week in the data
    __table_args__ = (CheckConstraint("week_index >= 0", name="week_index_non_negative"),)


