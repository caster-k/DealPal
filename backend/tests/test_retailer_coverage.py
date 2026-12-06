"""Captured format evidence plus adversarial offline discovery contracts."""
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app import scrapers
from app.scrapers import ApprovedJsonLdAdapter, Source, parse_jsonld
from app.retailer_parsers import parse_magento
from app.itti import parse_product as parse_itti
from app.understanding import interpret, classify

FIXTURES = Path(__file__).parent / "fixtures" / "coverage"
REFERENCES = json.loads((FIXTURES / "manifest.json").read_text())
NOW = datetime.now(timezone.utc)


@pytest.mark.parametrize("reference", REFERENCES, ids=lambda r: r["source"])
def test_captured_product_identity_price_and_stock(reference):
    parser = {"nagmani": parse_magento, "itti": parse_itti}.get(reference["source"], parse_jsonld)
    listing = parser((FIXTURES / reference["file"]).read_text(), reference["url"], NOW)[0]
    assert listing.title == reference["title"]
    assert listing.price == reference["price"]
    assert listing.currency == reference["currency"]
    assert listing.availability == reference["availability"]
    assert listing.family == reference["family"]
    assert classify(interpret("ASUS TUF A16"), listing.model_dump())[0] == "incompatible"


@pytest.mark.parametrize("reference", REFERENCES, ids=lambda r: r["source"])
def test_search_discovers_captured_product_before_weaker_homepage_links(reference, monkeypatch):
    domain = urlparse(reference["url"]).hostname
    source = Source("test", "Test", domain, [], "Offline capture replay", True,
                    seed_urls=[f"https://{domain}/"], adapter="itti" if reference["source"] == "itti" else "jsonld")
    requests = []
    def handle(request):
        requests.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        if request.url.path == "/":
            return httpx.Response(200, text='<form action="/search"><input name="q"></form>'
                                  '<a href="/category/asus">ASUS</a><a href="/product/asus-tuf-a14">ASUS TUF A14</a>')
        if request.url.path == "/search":
            return httpx.Response(200, text=f'<a href="{reference["url"]}">{reference["query"]}</a>')
        if str(request.url) == reference["url"]:
            return httpx.Response(200, text=(FIXTURES / reference["file"]).read_text())
        return httpx.Response(200, text="No product")
    monkeypatch.setattr(scrapers, "RetailerTransport", lambda domain: httpx.MockTransport(handle))
    monkeypatch.setattr(ApprovedJsonLdAdapter, "validate_url", lambda *args: None)
    monkeypatch.setattr(ApprovedJsonLdAdapter, "pause", lambda *args: None)
    adapter = ApprovedJsonLdAdapter(source)
    products, _ = adapter.retrieve(query=reference["query"])
    assert requests[3] == reference["url"]
    assert len(products) == 1 and products[0].price == reference["price"]


def test_search_form_replaces_action_parameters_without_losing_repeated_controls():
    adapter = ApprovedJsonLdAdapter(Source("x", "X", "example.com", [], "test", True))
    html = '''<form action="/?post_type=product&amp;s=old&amp;category=old">
      <input name="s" type="search"><input type="hidden" name="s" value="stale">
      <input type="hidden" name="post_type" value="product">
      <input type="hidden" name="category" value="laptops">
      <input type="hidden" name="category" value="sale"></form>'''
    first = adapter.query_links(html, "https://example.com/", "ASUS TUF A15")[0]
    assert parse_qs(urlparse(first).query) == {
        "s": ["ASUS TUF A15"], "post_type": ["product"], "category": ["laptops", "sale"]}
    assert adapter.query_links(html, first, "ASUS TUF A15")[0] == first


def test_graph_references_select_page_product_and_exclude_related_price():
    payload = {"@graph": [
        {"@type": "Product", "@id": "#product", "name": "Lenovo LOQ", "brand": {"@id": "#brand"}, "offers": {"@id": "#offer"}},
        {"@type": "Brand", "@id": "#brand", "name": "Lenovo"},
        {"@type": "Offer", "@id": "#offer", "price": 120000, "priceCurrency": "NPR"},
        {"@type": "Product", "url": "/related", "name": "Cheap unrelated item", "offers": {"price": 1, "priceCurrency": "NPR"}},
    ]}
    html = '<script type="application/ld+json">' + json.dumps(payload) + '</script>'
    listings = parse_jsonld(html, "https://example.com/product/loq", NOW)
    assert len(listings) == 1 and listings[0].price == 120000
    payload["@graph"][-1]["url"] = "/product/loq"
    with pytest.raises(ValueError, match="Multiple product"):
        parse_jsonld('<script type="application/ld+json">' + json.dumps(payload) + '</script>', "https://example.com/product/loq", NOW)


def test_magento_never_uses_related_old_or_unselected_variant_prices():
    reference = next(r for r in REFERENCES if r["source"] == "nagmani")
    html = (FIXTURES / reference["file"]).read_text()
    unrelated = '<div data-price-type="finalPrice" data-price-amount="1"></div>'
    assert parse_magento(html + unrelated, reference["url"], NOW)[0].price == reference["price"]
    with pytest.raises(ValueError, match="currency"):
        parse_magento(html.replace('content="NPR"', 'content="INR"'), reference["url"], NOW)
    with pytest.raises(ValueError, match="Variant"):
        parse_magento(html.replace('<h1', '<select name="super_attribute[1]"></select><h1'), reference["url"], NOW)


def test_tuf_gaming_alias_preserves_model_numbers():
    assert interpret("ASUS TUF Gaming A15")["family"] == "TUF A15"
    assert interpret("ASUS TUF Gaming A16")["family"] == "TUF A16"
    assert interpret("ASUS TUF Gaming T500")["family"] is None


def test_loq_monitor_cannot_become_a_laptop_match():
    from app.product_types import product_category
    assert product_category('Lenovo LOQ 27Q-10 Monitor | 27" Display') == "electronics"


def test_ambiguous_rupees_do_not_imply_nepali_currency():
    from app.retailer_parsers import parse_woocommerce
    html = '''<h1 class="product_title">Lenovo LOQ</h1><div class="summary entry-summary">
      <p class="price"><span class="woocommerce-Price-amount">Rs. 100000</span></p></div>'''
    with pytest.raises(ValueError, match="currency"):
        parse_woocommerce(html, "https://example.com/product", NOW)
