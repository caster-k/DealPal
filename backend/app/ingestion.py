import hashlib
import uuid
from datetime import timezone

from sqlalchemy import select
from sqlalchemy.orm import Session
from pydantic import HttpUrl

from app.models import (
    Listing,
    PriceObservation,
    Product,
    ProductSpecification,
    Retailer,
)
from app.schemas import ParsedListing
from app.understanding import identity_complete, identity_key
from app.urls import canonical_listing_url


def ingest(db: Session, retailer: Retailer, parsed: ParsedListing) -> Product:
    parsed = parsed.model_copy(update={"source_url": HttpUrl(canonical_listing_url(str(parsed.source_url)))})
    raw = parsed.model_dump(mode="json")
    key = identity_key(raw, str(parsed.source_url))
    key = hashlib.sha256(f"{retailer.is_demo}:{key}".encode()).hexdigest()
    predecessors = [listing for listing in db.scalars(
        select(Listing).where(Listing.retailer_id == retailer.id,
                              Listing.source_variant == parsed.source_variant)
        .order_by(Listing.checked_at.desc())
    ) if canonical_listing_url(listing.source_url) == str(parsed.source_url)]
    previous = predecessors[0] if predecessors else None
    if previous:
        previous_time = (
            previous.checked_at.replace(tzinfo=timezone.utc)
            if previous.checked_at.tzinfo is None
            else previous.checked_at
        )
        if parsed.checked_at < previous_time:
            return previous.product
    product = db.scalar(select(Product).where(Product.identity_key == key))
    if product is None:
        product = Product(
            id=uuid.uuid4().hex,
            identity_key=key,
            title=parsed.title,
            brand=parsed.brand,
            family=parsed.family,
            model_number=parsed.model_number,
            category=parsed.category,
            condition=parsed.condition,
            is_demo=retailer.is_demo,
            specification=ProductSpecification(
                values=parsed.specs.model_dump(exclude_none=True)
            ),
        )
        db.add(product)
        db.flush()
    listing = db.scalar(
        select(Listing).where(
            Listing.retailer_id == retailer.id,
            Listing.source_url == str(parsed.source_url),
            Listing.product_id == product.id,
        )
    )
    for previous in predecessors:
        if previous.product_id != product.id or previous.source_url != str(parsed.source_url):
            # Preserve every observation and original URL; only current offers change.
            previous.quality = "superseded"
            previous.availability = "unknown"
    if listing is None:
        listing = Listing(
            id=uuid.uuid4().hex, retailer_id=retailer.id, product_id=product.id
        )
        db.add(listing)
    listing.product_id = product.id
    for name in (
        "title",
        "price",
        "currency",
        "availability",
        "warranty",
        "checked_at",
    ):
        setattr(listing, name, getattr(parsed, name))
    listing.source_url = str(parsed.source_url)
    listing.source_variant = parsed.source_variant
    listing.image_url = str(parsed.image_url) if parsed.image_url else None
    listing.quality = (
        "fixture"
        if retailer.is_demo
        else (
            "web_snapshot"
            if parsed.provenance == "web_snapshot"
            else ("verified_configuration" if identity_complete(raw) else "incomplete")
        )
    )
    db.flush()
    if parsed.price is not None and not db.scalar(
        select(PriceObservation).where(
            PriceObservation.listing_id == listing.id,
            PriceObservation.observed_at == parsed.checked_at,
        )
    ):
        db.add(
            PriceObservation(
                listing_id=listing.id,
                price=parsed.price,
                currency=parsed.currency,
                observed_at=parsed.checked_at,
            )
        )
    return product
