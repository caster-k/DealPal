"""Synthetic public-page contracts; no retailer calls."""
import json
from datetime import datetime, timezone
import pytest
from app.oliz import collection_links, parse_product
from app.understanding import interpret


def page(data, currency="NPR"):
    return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {
        "res": data, "store": {"customization": {"currency_indicator": currency}},
    }}}).replace("<", "\\u003c") + '</script>'


def product():
    return {"name": "Example Power Bank 20,000 mAh", "slug": "example-bank", "status": "Active",
            "brand": {"name": "Example"}, "price": 3500, "variants": [], "quantity": 0,
            "description": "Portable charger with 100W USB-C output."}


def test_public_product_price_capacity_and_output():
    listing = parse_product(page(product()), "https://example.com/product/example-bank", datetime.now(timezone.utc))[0]
    assert listing.price == 3500 and listing.currency == "NPR"
    assert listing.specs.capacity_mah == 20000 and listing.specs.output_watts == 100
    assert listing.availability == "unknown"
    assert interpret("powerbank 20,000mah")["capacity_mah"] == 20000


def test_collection_discovers_only_matching_product_links_not_collection_prices():
    other = {**product(), "slug": "other-bank", "name": "Example Power Bank 5000mAh"}
    html = page([other, product(), {**product(), "slug": "https://evil.invalid/p"}])
    links = collection_links(html, "https://example.com/collections/power-banks", "powerbank 20000mah")
    assert '/product/example-bank' in links
    assert "other-bank" not in links and "evil" not in links
    assert parse_product(html, "https://example.com/collections/power-banks", datetime.now(timezone.utc)) == []
    assert collection_links(html, "https://example.com/", "powerbank") == ""


@pytest.mark.parametrize("changes", [{"slug": "different-product"}, {"variants": [{"price": 1000}]}, {"has_variants": True}, {"status": "Draft"}])
def test_ambiguous_or_wrong_product_price_is_rejected(changes):
    with pytest.raises(ValueError):
        parse_product(page({**product(), **changes}), "https://example.com/product/example-bank", datetime.now(timezone.utc))


@pytest.mark.parametrize("currency", [None, "INR", "USD"])
def test_currency_is_not_guessed(currency):
    with pytest.raises(ValueError):
        parse_product(page(product(), currency), "https://example.com/product/example-bank", datetime.now(timezone.utc))
