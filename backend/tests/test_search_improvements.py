"""Regressions from the 55 real shopper queries; no retailer requests."""
import json
from datetime import datetime, timezone, timedelta

import pytest
from sqlalchemy import select, func

from app.catalog import search
from app.ingestion import ingest
from app.models import Listing, PriceObservation, Retailer
from app.oliz import parse_product
from app.product_types import product_category
from app.schemas import ParsedListing, Specs
from app.scrapers import parse_jsonld, ApprovedJsonLdAdapter, Source
from app.understanding import interpret, title_matches
from app.urls import canonical_listing_url

NOW = datetime.now(timezone.utc)


def test_hp_processor_word_cannot_match_model():
    title = "HP OmniBook X Flip 14 (Intel Core Ultra 7 256V | 16GB RAM | Backlit Keyboard)"
    assert not title_matches(interpret("HP OmniBook Ultra Flip 14")["title_terms"], title)
    assert product_category(title) == "laptop"
    assert product_category("replacement keyboard for HP OmniBook") == "accessory"
    assert product_category("MacBook Pro case") == "accessory"
    assert product_category("Lenovo LOQ Gaming Desktop Ryzen 7 8745HX") == "electronics"


@pytest.mark.parametrize("query,processor", [
    ("Dell XPS 13 Intel Core Ultra 7 355", "CORE ULTRA 7 355"),
    ("Dell Alienware 16 Intel Core 7 240H", "CORE 7 240H"),
    ("MSI Cyborg 15 i5 12450H 16GB 512SSD", "I5-12450H"),
    ("ASUS ProArt P16 AMD Ryzen AI 9 HX 370", "RYZEN AI 9 HX 370"),
    ("Apple Mac Book Pro M5 Pro", "M5 PRO"),
])
def test_explicit_processor_variants(query, processor):
    assert interpret(query)["processor"] == processor


def test_url_identity_preserves_variant_and_repeated_parameter_order():
    url = "https://www.maxell.com.np/product/hp-victus"
    assert canonical_listing_url(url + "?q=HP+Victus&utm_source=ad#details") == url
    assert canonical_listing_url(url + "?variant=16") != canonical_listing_url(url + "?variant=32")
    assert canonical_listing_url(url + "?variant=red&variant=blue") != canonical_listing_url(url + "?variant=blue&variant=red")


def listing(url, **updates):
    return ParsedListing(title="HP Victus 15 i5-12450H 16GB RAM 512GB SSD", brand="HP",
        category="laptop", source_url=url, specs=Specs(ram_gb=16, storage_gb=512),
        price=155000, currency="NPR", checked_at=NOW, **updates)


def test_repeat_search_and_spec_upgrade_preserve_history(db):
    retailer = Retailer(id="regression", name="Maxell", domain="www.maxell.com.np", is_demo=False)
    db.add(retailer)
    url = "https://www.maxell.com.np/product/hp-victus"
    a = listing(url + "?q=HP+Victus")
    first = ingest(db, retailer, a)
    second = ingest(db, retailer, a.model_copy(update={"source_url": url, "checked_at": NOW + timedelta(seconds=1)}))
    assert first.id == second.id
    variant_a = listing(url, source_variant="a")
    variant_b = listing(url, source_variant="b")
    ingest(db, retailer, variant_a)
    ingest(db, retailer, variant_b)
    upgraded = variant_a.model_copy(update={"specs": Specs(ram_gb=16, storage_gb=512, gpu="RTX 4050"), "checked_at": NOW + timedelta(seconds=2)})
    ingest(db, retailer, upgraded)
    db.flush()
    current = list(db.scalars(select(Listing).where(Listing.retailer_id == retailer.id, Listing.quality != "superseded")))
    assert sum(x.source_variant == "a" for x in current) == 1
    assert sum(x.source_variant == "b" for x in current) == 1
    assert db.scalar(select(func.count()).select_from(PriceObservation).join(Listing).where(Listing.retailer_id == retailer.id)) == 5


def oliz_page(variants):
    return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {
        "res": {"name": 'Apple MacBook Air M5 13"', "slug": 'macbook-13"', "status": "Active", "brand": {"name": "Apple"}, "variants": variants},
        "store": {"customization": {"currency_indicator": "NPR"}},
    }}}) + '</script>'


def test_encoded_oliz_url_named_variants_never_use_parent_minimum():
    rows = [{"_id": "a", "option_name": "Silver/10-core CPU | 8-core GPU | 16GB | 512GB", "price": 234900, "quantity": 4},
            {"_id": "b", "option_name": "Midnight/10-core CPU | 10-core GPU | 24GB | 1TB", "price": 342500, "quantity": 0}]
    products = parse_product(oliz_page(rows), "https://www.olizstore.com/product/macbook-13%22", NOW)
    assert [(p.price, p.specs.ram_gb, p.specs.storage_gb) for p in products] == [(234900, 16, 512), (342500, 24, 1024)]
    assert products[0].availability == "in_stock"
    assert products[1].availability == "unknown"
    assert products[0].source_variant != products[1].source_variant
    assert products[0].source_url == products[1].source_url
    rows[0]["option_name"] = "Silver/10-core CPU | 8-core GPU | 99999GB | 512GB"
    with pytest.raises(ValueError):
        parse_product(oliz_page(rows), "https://www.olizstore.com/product/macbook-13%22", NOW)


def test_zero_out_of_stock_price_is_unknown_not_free():
    payload = {"@type": "Product", "name": "Acer Nitro V 16", "offers": {"@type": "Offer", "price": 0, "priceCurrency": "NPR", "availability": "https://schema.org/OutOfStock"}}
    html = '<script type="application/ld+json">' + json.dumps(payload) + '</script>'
    assert parse_jsonld(html, "https://example.com/product/a", NOW)[0].price is None


def test_unknown_specs_cannot_satisfy_explicit_filter():
    product = {"id": "x", "title": "MSI Cyborg 15", "brand": "MSI", "category": "laptop", "family": None,
               "condition": "unknown", "model_number": None, "specs": {}, "offers": [], "lowest_price": None}
    assert search([product], "MSI Cyborg 15 32GB RAM", {})["total"] == 0


def test_unknown_family_cannot_satisfy_a_different_named_laptop():
    def product(title):
        return {"id": title, "title": title, "brand": "Acer", "category": "laptop",
                "family": None, "condition": "unknown", "model_number": None,
                "specs": {}, "offers": [], "lowest_price": None}
    products = [product("Acer Swift Go 14 16GB RAM"),
                product("Acer Nitro Lite 16 Gaming Laptop"),
                product("Acer Nitro V16 Intel Core i7-14650HX")]
    result = search(products, "Acer Nitro V 16", {}, mode="exact")
    assert [p["title"] for p in result["results"]] == [products[2]["title"]]


def test_safe_diagnostics_do_not_include_field_input():
    adapter = ApprovedJsonLdAdapter(Source("x", "X", "example.com", [], "test", True))
    try:
        Specs(ram_gb="private-untrusted-payload")
    except ValueError as exc:
        adapter.record_failure("parse", exc, "https://example.com/product/x")
    diagnostic = adapter.diagnostics[0]
    assert diagnostic["code"] == "field_validation"
    assert diagnostic["fields"][0]["field"] == "ram_gb"
    assert "private-untrusted" not in json.dumps(diagnostic)
