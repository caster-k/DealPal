from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.scrapers import ApprovedJsonLdAdapter, Source, parse_jsonld
from app.seed import FIXTURES


def test_saved_html_parsing():
    listing = parse_jsonld(
        (FIXTURES / "product-01.html").read_text(),
        "https://demo.invalid/a",
        datetime.now(timezone.utc),
    )[0]
    assert listing.price == 142000
    assert listing.specs.gpu == "RTX 3060"
    assert listing.model_number == "FA507RM"
    assert listing.currency == "NPR"
    assert listing.image_url is None


@pytest.mark.parametrize(
    "html",
    [
        "<html>No product</html>",
        '<script type="application/ld+json">broken</script>',
        '<script type="application/ld+json">{"@type":"Product","offers":{"@type":"AggregateOffer","lowPrice":100}}</script>',
    ],
)
def test_malformed_or_aggregate_data_is_rejected(html):
    with pytest.raises(ValueError):
        parse_jsonld(html, "https://demo.invalid/a", datetime.now(timezone.utc))


def test_invalid_price_is_not_silently_imported():
    html = (FIXTURES / "product-01.html").read_text().replace("142000", "-100")
    with pytest.raises(ValidationError):
        parse_jsonld(html, "https://demo.invalid/a", datetime.now(timezone.utc))


@pytest.mark.parametrize(
    "validity",
    [
        {"validFrom": "2099-01-01"},
        {"priceValidUntil": "2020-01-01"},
        {"priceValidUntil": "2026-10-29T08:00:00Z"},
    ],
)
def test_future_and_expired_promotions_are_not_current_prices(validity):
    import json

    payload = {
        "@type": "Product",
        "name": "Samsung Galaxy A56",
        "brand": "Samsung",
        "offers": {
            "@type": "Offer",
            "price": 71999,
            "priceCurrency": "NPR",
            **validity,
        },
    }
    result = parse_jsonld(
        '<script type="application/ld+json">' + json.dumps(payload) + "</script>",
        "https://demo.invalid/a",
        datetime(2026, 10, 29, 12, tzinfo=timezone.utc),
    )[0]
    assert result.price is None


def test_conflicting_title_and_specs_are_rejected():
    html = (FIXTURES / "product-01.html").read_text().replace("16GB RAM", "8GB RAM")
    with pytest.raises(ValueError, match="Conflicting"):
        parse_jsonld(html, "https://demo.invalid/a", datetime.now(timezone.utc))


def test_multiple_offers_cannot_overwrite_each_other():
    import json

    payload = {
        "@type": "Product",
        "name": "ASUS laptop",
        "brand": "ASUS",
        "category": "laptop",
        "offers": [
            {"@type": "Offer", "price": 100, "priceCurrency": "NPR"},
            {"@type": "Offer", "price": 200, "priceCurrency": "NPR"},
        ],
    }
    html = '<script type="application/ld+json">' + json.dumps(payload) + "</script>"
    with pytest.raises(ValueError, match="Multiple offers"):
        parse_jsonld(html, "https://demo.invalid/a", datetime.now(timezone.utc))


def test_disabled_source_refuses_network():
    source = Source("test", "Test", "example.com", ["https://example.com/p"], "", False)
    with pytest.raises(ValueError, match="disabled"):
        ApprovedJsonLdAdapter(source).retrieve()


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/a",
        "https://127.0.0.1/a",
        "https://another.example/a",
        "https://u:p@example.com/a",
        "https://example.com:8443/a",
    ],
)
def test_adapter_rejects_unapproved_urls_before_fetch(url):
    source = Source("test", "Test", "example.com", [], "approved for test", True)
    with pytest.raises(ValueError):
        ApprovedJsonLdAdapter(source).validate_url(url)
