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


class Promotion(Base):
    __tablename__ = "promotions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    week_start: Mapped[date] = mapped_column(ForeignKey("weeks.week_start", ondelete="CASCADE"))
    discount_pct: Mapped[int] = mapped_column(Integer)
    mechanic: Mapped[str] = mapped_column(String(64), default="Price cut")
    __table_args__ = (
        UniqueConstraint("product_id", "week_start", name="uq_promotions_product_week"),
        CheckConstraint("discount_pct > 0 AND discount_pct < 100", name="discount_range"),
    )


# ---------------------------------------------------------------- loyalty transactions
class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    joined_on: Mapped[date] = mapped_column(Date)
    region: Mapped[str] = mapped_column(String(32))
    age_band: Mapped[str] = mapped_column(String(16))


class Basket(Base):
    """One shopping trip by a loyalty-card customer."""
    __tablename__ = "baskets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    week_start: Mapped[date] = mapped_column(ForeignKey("weeks.week_start", ondelete="RESTRICT"), index=True)
    purchased_on: Mapped[date] = mapped_column(Date)
    items: Mapped[list["BasketItem"]] = relationship(back_populates="basket", cascade="all, delete-orphan")


class BasketItem(Base):
    __tablename__ = "basket_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    basket_id: Mapped[int] = mapped_column(ForeignKey("baskets.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(MONEY)
    on_promotion: Mapped[bool] = mapped_column(Boolean, default=False)
    basket: Mapped[Basket] = relationship(back_populates="items")
    __table_args__ = (
        UniqueConstraint("basket_id", "product_id", name="uq_basket_items_basket_product"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price > 0", name="unit_price_positive"),
        Index("ix_basket_items_product_basket", "product_id", "basket_id"),
    )


# ---------------------------------------------------------------- ask the data
class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asked_at: Mapped[datetime] = mapped_column(TS, default=utcnow, index=True)
    question: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(16))
    model: Mapped[str | None] = mapped_column(String(64))
    answer: Mapped[str] = mapped_column(Text)
    tool_calls: Mapped[list["QuestionToolCall"]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="QuestionToolCall.step")
    __table_args__ = (CheckConstraint("mode IN ('claude','offline')", name="mode"),)


class QuestionToolCall(Base):
    """Audit log: every analytics lookup made while answering a question."""
    __tablename__ = "question_tool_calls"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), index=True)
    step: Mapped[int] = mapped_column(Integer)
    tool: Mapped[str] = mapped_column(String(64))
    input: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict | list | str | None] = mapped_column(JSON)
    question: Mapped[Question] = relationship(back_populates="tool_calls")


# ---------------------------------------------------------------- ground truth (evaluation only)
class SyntheticEvent(Base):
    __tablename__ = "synthetic_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    week_start: Mapped[date] = mapped_column(ForeignKey("weeks.week_start", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))
    effect: Mapped[float] = mapped_column(Float)          # multiplier on demand, e.g. 0.45 or 1.62
    note: Mapped[str] = mapped_column(Text, default="")
    __table_args__ = (CheckConstraint("kind IN ('stock_out','viral_spike')", name="kind"),)


class SyntheticCustomerArchetype(Base):
    __tablename__ = "synthetic_customer_archetypes"
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True)
    archetype: Mapped[str] = mapped_column(String(32))
