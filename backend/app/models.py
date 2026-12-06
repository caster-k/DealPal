from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    identity_key: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(400))
    brand: Mapped[str] = mapped_column(String(80), index=True)
    family: Mapped[str | None] = mapped_column(String(120))
    model_number: Mapped[str | None] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40), index=True)
    condition: Mapped[str] = mapped_column(String(30), default="unknown")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    specification: Mapped["ProductSpecification"] = relationship(
        cascade="all, delete-orphan", uselist=False
    )
    listings: Mapped[list["Listing"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class ProductSpecification(Base):
    __tablename__ = "product_specifications"
    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), primary_key=True
    )
    values: Mapped[dict] = mapped_column(JSON)


class Retailer(Base):
    __tablename__ = "retailers"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    domain: Mapped[str] = mapped_column(String(200))
    is_demo: Mapped[bool] = mapped_column(Boolean)


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        UniqueConstraint("retailer_id", "source_url", "product_id"),
        CheckConstraint("price IS NULL OR price > 0"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    retailer_id: Mapped[str] = mapped_column(ForeignKey("retailers.id"))
    source_url: Mapped[str] = mapped_column(String(1000))
    source_variant: Mapped[str | None] = mapped_column(String(160))
    title: Mapped[str] = mapped_column(String(400))
    image_url: Mapped[str | None] = mapped_column(String(1000))
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3))
    availability: Mapped[str] = mapped_column(String(30))
    warranty: Mapped[str | None] = mapped_column(String(200))
    quality: Mapped[str] = mapped_column(String(30))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    product: Mapped[Product] = relationship(back_populates="listings")
    retailer: Mapped[Retailer] = relationship()
    observations: Mapped[list["PriceObservation"]] = relationship(
        cascade="all, delete-orphan"
    )


class PriceObservation(Base):
    __tablename__ = "price_observations"
    __table_args__ = (
        UniqueConstraint("listing_id", "observed_at"),
        Index("ix_history_listing_time", "listing_id", "observed_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[str] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE")
    )
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ScrapingJob(Base):
    __tablename__ = "scraping_jobs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    source: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    imported: Mapped[int] = mapped_column(default=0)
    errors: Mapped[list] = mapped_column(JSON, default=list)
