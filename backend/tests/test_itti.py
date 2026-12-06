"""Contracts from ITTI public Flight page shapes; no network or retailer mocks."""
import json
from datetime import datetime, timezone

import pytest

from app.itti import _payloads, collection_links, parse_product

URL = "https://itti.com.np/product/lenovo-loq-example"
NOW = datetime(2026, 11, 16, tzinfo=timezone.utc)


def product():
    return {"name": "Lenovo LOQ 15 Gaming Laptop | Ryzen 7 8745HS | 16GB RAM | 512GB SSD | RTX 4050",
            "slug": "lenovo-loq-example", "sku": "LOQ-EXAMPLE", "canonical_url": URL,
            "attributes": [], "price": {"sku": "LOQ-EXAMPLE", "selling_price": 165000, "in_stock": True}}


def page(rows, currency=True, text_prefix=False):
    data = json.dumps(["$", "$L1", None, {"state": {"queries": [{"state": {"data": rows}}]}}])
    stream = "27:" + data + "\n"
    if text_prefix:
        text = '<p>रु\n28:{"name":"fake","slug":"fake","price":{}}</p>'
        stream = f"26:T{len(text.encode()):x}," + text + stream
    # Split inside a JSON escape/string to exercise concatenated public chunks.
    at = len(stream) // 2
    scripts = "".join('<script>self.__next_f.push(' + json.dumps([1, s]) + ')</script>' for s in (stream[:at], stream[at:]))
    return scripts + ('<span>रु</span><script type="application/ld+json">{"@type":"ComputerStore","address":{"addressCountry":"NP"}}</script>' if currency else "")


def test_discovery_emits_only_relevant_safe_identities_not_prices():
    other = {**product(), "name": "HP Victus 15", "slug": "hp-victus"}
    malicious = {**product(), "slug": "https://evil.invalid/escape"}
    same_brand_other_family = {**product(), "name": "Lenovo ThinkPad E14", "slug": "thinkpad-e14"}
    html = page([other, product(), malicious, product(), same_brand_other_family])
    links = collection_links(html, "https://itti.com.np/", "Lenovo LOQ")
    assert links.count('href="/product/lenovo-loq-example"') == 1
    assert "evil" not in links and "hp-victus" not in links and "165000" not in links
    assert "thinkpad-e14" not in links
    assert parse_product(html, "https://itti.com.np/", NOW) == []


def test_product_price_stock_identity_and_specs():
    item = parse_product(page(product(), text_prefix=True), URL, NOW)[0]
    assert item.title.startswith("Lenovo LOQ") and item.category == "laptop"
    assert item.price == 165000 and item.currency == "NPR" and item.availability == "in_stock"
    assert item.specs.ram_gb == 16 and item.specs.storage_gb == 512
    assert str(item.source_url) == URL


@pytest.mark.parametrize("change", [
    {"slug": "wrong"}, {"canonical_url": "https://evil.invalid/product/lenovo-loq-example"},
    {"attributes": [{"name": "RAM", "options": [16, 32]}]}, {"variants": [{"price": 10}]},
    {"sku": "DIFFERENT"}, {"currency": "USD"},
])
def test_unsafe_or_ambiguous_identity_is_rejected(change):
    with pytest.raises(ValueError):
        parse_product(page({**product(), **change}), URL, NOW)


def test_currency_requires_observed_evidence():
    with pytest.raises(ValueError, match="currency"):
        parse_product(page(product(), currency=False), URL, NOW)


def test_duplicate_observations_must_agree():
    altered = {**product(), "price": {**product()["price"], "selling_price": 100}}
    with pytest.raises(ValueError, match="Conflicting"):
        parse_product(page([product(), altered]), URL, NOW)


def test_zero_price_is_unknown_not_free():
    row = product()
    row["price"].update(selling_price=0, in_stock=False)
    item = parse_product(page(row), URL, NOW)[0]
    assert item.price is None and item.availability == "out_of_stock"


def test_truncated_flight_fails_closed():
    with pytest.raises(ValueError, match="Truncated"):
        _payloads('<script>self.__next_f.push([1,"1:Tffff,short"])</script>')
