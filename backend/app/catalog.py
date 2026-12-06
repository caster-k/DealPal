from datetime import datetime, timezone
from functools import lru_cache
import json
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Listing, Product
from app.understanding import classify, interpret, norm, recommendation, title_matches, discovery_query, same_laptop_family
from app.product_types import effective_category
from app.offer_groups import group_products, listed_price


@lru_cache(maxsize=1)
def snapshot_notes():
    path = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "retailer_snapshots.json"
    return (
        {
            r["listing"]["source_url"]: r["evidence"]
            for r in json.loads(path.read_text())["records"]
        }
        if path.exists()
        else {}
    )


def serialize(product: Product) -> dict:
    offers = []
    for listing in product.listings:
        checked = (
            listing.checked_at.replace(tzinfo=timezone.utc)
            if listing.checked_at.tzinfo is None
            else listing.checked_at
        )
        offers.append(
            {
                "id": listing.id,
                "retailer": listing.retailer.name,
                "source_url": listing.source_url,
                "image_url": listing.image_url,
                "price": float(listing.price) if listing.price is not None else None,
                "currency": listing.currency,
                "availability": listing.availability,
                "warranty": listing.warranty,
                "quality": listing.quality,
                "checked_at": checked,
                "freshness": (
                    "sample"
                    if product.is_demo
                    else (
                        "superseded"
                        if listing.quality == "superseded"
                        else (
                            "unverified_snapshot"
                            if listing.quality == "web_snapshot"
                            else (
                                "stale"
                                if (
                                    datetime.now(timezone.utc) - checked
                                ).total_seconds()
                                > 86400
                                else "recent"
                            )
                        )
                    )
                ),
                "is_demo": product.is_demo,
                "source_note": (
                    snapshot_notes().get(listing.source_url)
                    if listing.quality == "web_snapshot"
                    else None
                ),
            }
        )
    offers.sort(
        key=lambda x: (
            not eligible_offer(x),
            x["price"] if x["price"] is not None else float("inf"),
        )
    )
    prices = [o["price"] for o in offers if eligible_offer(o)]
    return {
        "id": product.id,
        "title": product.title,
        "brand": product.brand,
        "family": product.family,
        "model_number": product.model_number,
        "category": effective_category(
            {"title": product.title, "category": product.category}
        ),
        "condition": product.condition,
        "is_demo": product.is_demo,
        "specs": product.specification.values,
        "offers": offers,
        "lowest_price": min(prices) if prices else None,
    }


def eligible_offer(offer: dict) -> bool:
    return (
        offer.get("quality") != "superseded"
        and
        offer["price"] is not None
        and offer["currency"] == "NPR"
        and offer["availability"] == "in_stock"
    )


def catalog(db: Session, demo: bool, category: str | None = None) -> list[dict]:
    query = (
        select(Product)
        .where(
            Product.is_demo == demo,
            Product.listings.any(Listing.quality != "superseded"),
        )
        .options(
            selectinload(Product.specification),
            selectinload(Product.listings).selectinload(Listing.retailer),
        )
    )
    if category:
        query = query.where(Product.category == category)
    # This first milestone ranks a bounded local catalog; no network calls in search.
    return group_products(
        [serialize(p) for p in db.scalars(query.order_by(Product.id).limit(2001))]
    )


def comparison_product(db: Session, product: Product) -> dict:
    return next(
        (
            p
            for p in catalog(db, product.is_demo, product.category)
            if product.id in p["source_product_ids"]
        ),
        serialize(product),
    )


def constraints(product: dict, filters: dict, alternatives=False, near_miss=False) -> bool:
    if filters.get("category") and effective_category(product) != filters["category"]:
        return False
    if filters.get("condition") and product["condition"] != filters["condition"]:
        return False
    if not alternatives:
        # An unknown stored family is not evidence for a requested model.
        # Require the family in the identity portion of the title as a fallback.
        if filters.get("family") and not product.get("family"):
            terms = re.findall(r"[a-z0-9]+", filters["family"].casefold())
            if not title_matches(terms, product["title"]):
                return False
        # Missing facts cannot satisfy explicit specification requirements.
        for field in ("processor", "gpu", "ram_gb", "storage_gb", "display_inches", "refresh_hz", "capacity_mah", "output_watts"):
            if effective_category(product) == 'laptop' and field in ('display_inches', 'refresh_hz'):
                continue  # Unknown secondary facts reach classify() as possible, never exact.
            if filters.get(field) is not None and product["specs"].get(field) is None:
                return False
    price = listed_price(product)
    for field in ("min_price", "max_price"):
        value = filters.get(field)
        if value is not None and (
            price is None or (price < value if field == "min_price" else price > value)
        ):
            return False
    if alternatives:
        # Minimum capacities and explicit performance constraints are hard constraints.
        for field in ("ram_gb", "storage_gb", "refresh_hz"):
            if near_miss and field in ('ram_gb', 'storage_gb') and same_laptop_family(filters, product):
                continue
            value = filters.get(field)
            if value is not None and (
                product["specs"].get(field) is None or product["specs"][field] < value
            ):
                return False
        if filters.get("gpu_or_better") and norm(product["specs"].get("gpu")) != norm(
            filters["gpu"]
        ):
            return False
        if price is None:
            return False
    return True


def search(
    products: list[dict],
    query: str,
    overrides: dict,
    sort: str = "price_asc",
    page: int = 1,
    page_size: int = 12,
    priority: str = "specs",
    mode: str = "all",
) -> dict:
    filters = interpret(query)
    filters.update({k: v for k, v in overrides.items() if v is not None})
    results = []
    for product in products[:2000]:
        if not constraints(product, filters):
            continue
        if not title_matches(filters["title_terms"], product["title"]):
            continue
        match, notes = classify(filters, product)
        if (
            match == "verified_exact"
            and product.get("comparison_basis") == "named_configuration"
        ):
            match = "likely"
            notes = [
                "Named model, RAM and storage agree; verify each retailer’s full configuration."
            ]
        if match != "incompatible":
            results.append({**product, "match": match, "match_notes": notes})
    reverse = sort == "price_desc"
    def sort_price(product):
        amount = listed_price(product)
        if amount is not None:
            return amount
        observed = [o["price"] for o in product.get("offers", []) if o.get("price") is not None and o.get("currency") == "NPR" and o.get("quality") != "superseded"]
        return min(observed) if observed else None

    results.sort(
        key=lambda p: (
            p.get("match") == "possible",
            not any(eligible_offer(o) for o in p.get("offers", [])),
            not any(o.get("freshness") == "recent" for o in p.get("offers", [])),
            sort_price(p) is None,
            (
                (-sort_price(p) if reverse else sort_price(p))
                if sort_price(p) is not None
                else 0
            ),
            p["title"],
        )
    )
    reference = dict(filters)
    base = None
    if results:
        base = min(
            results,
            key=lambda p: (
                p["match"] == "possible",
                listed_price(p) is None,
                listed_price(p) if listed_price(p) is not None else float("inf"),
                p["id"],
            ),
        )
        reference = {
            **base["specs"],
            "brand": base["brand"],
            "family": base["family"],
            "condition": base["condition"],
            **{k: v for k, v in filters.items() if v is not None},
        }
        reference["category"] = base["category"]
    alternatives = []
    result_ids = {p["id"] for p in results}
    for product in products[:2000]:
        if product["id"] in result_ids or not constraints(
            product, filters, alternatives=True, near_miss=not results
        ):
            continue
        item = recommendation(
            reference,
            product,
            listed_price(base) if base else None,
            priority,
        )
        if item:
            alternatives.append(item)
    alternatives.sort(
        key=lambda a: (-a["score"], listed_price(a["product"]) or float("inf"))
    )
    warnings = list(filters["warnings"])
    if len(products) > 2000:
        warnings.append(
            "Partial results: catalog ranking is limited to 2,000 records. Narrow your category."
        )
    total = len(results)
    return {
        "query": query,
        "model_query": discovery_query(query) if filters.get("category") == "laptop" and any(
            filters.get(key) is not None for key in ("processor", "gpu", "ram_gb", "storage_gb")
        ) else None,
        "interpreted": filters,
        "results": (
            []
            if mode == "similar"
            else results[(page - 1) * page_size : page * page_size]
        ),
        "alternatives": [] if mode == "exact" else alternatives[:8],
        "total": total,
        "page": page,
        "page_size": page_size,
        "warnings": warnings,
        "recommendation_reference": (
            {"id": base["id"], "title": base["title"]} if base else None
        ),
    }
