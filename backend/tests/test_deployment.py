from copy import deepcopy
from datetime import datetime, timezone

import pytest

from app.config import Settings
from app.retailer_parsers import parse_woocommerce
from app.verify_live import check_search

NOW = datetime.now(timezone.utc)

# Constructed DOM contract fixture, NOT a captured retailer response.
HTML = """<meta property="product:price:currency" content="NPR">
<h1 class="product_title">Lenovo LOQ 15 i5-13450HX 16GB RAM 512GB SSD</h1>
<div class="summary entry-summary"><p class="price">
<del><span class="woocommerce-Price-amount">Rs. 220,000</span></del>
<ins><span class="woocommerce-Price-amount">Rs. 187,999</span></ins></p>
<button>Buy now</button></div>
<section class="related"><p class="price"><span class="woocommerce-Price-amount">Rs. 671</span></p></section>
<table class="woocommerce-product-attributes"><tr><th>Graphics</th><td>NVIDIA RTX 4050</td></tr></table>"""


def parse(html):
    return parse_woocommerce(html, "https://example.com/product/loq", NOW)[0]


def test_price_scope_current_price_and_unknown_stock():
    result = parse(HTML)
    assert result.price == 187999
    assert result.availability == "unknown"
    assert result.specs.gpu == "RTX 4050"
    assert result.specs.memory_layout is None


def test_unselected_variants_have_no_price():
    result = parse(
        HTML.replace("<button>", '<form class="variations_form"></form><button>')
    )
    assert result.price is None


def test_retailer_nepali_currency_marker():
    assert parse(HTML.replace("Rs.", "रु")).price == 187999


def test_title_table_conflict_is_rejected():
    with pytest.raises(ValueError, match="Conflicting"):
        parse(HTML.replace("Graphics</th><td>NVIDIA RTX 4050", "RAM</th><td>8GB"))


@pytest.mark.parametrize(
    "stock,expected", [("in-stock", "in_stock"), ("out-of-stock", "out_of_stock")]
)
def test_only_explicit_stock_counts(stock, expected):
    assert (
        parse(
            HTML.replace("<button>", f'<p class="stock {stock}">Stock</p><button>')
        ).availability
        == expected
    )


def test_production_rejects_development_defaults():
    with pytest.raises(ValueError):
        Settings(_env_file=None, app_env="production")


def test_production_configuration():
    configured = Settings(
        _env_file=None,
        app_env="production",
        data_mode="live",
        database_url="postgresql+psycopg://user:" + "a" * 64 + "@postgres/db",
        admin_token="b" * 64,
        frontend_origin="https://deals.example.com",
    )
    assert configured.data_mode == "live"


@pytest.mark.parametrize("origin", [
    "http://deals.example.com", "https://", "https://example.com/path",
    "https://example.com?key=value", "https://user:pass@example.com",
    "https://*.example.com", "https://example.com:99999", "https://example.com/#part",
])
def test_production_rejects_invalid_or_unencrypted_public_origins(origin):
    with pytest.raises(ValueError):
        Settings(
            _env_file=None, app_env="production", data_mode="live",
            database_url="postgresql+psycopg://user:" + "a" * 64 + "@postgres/db",
            frontend_origin=origin,
        )


def test_production_rejects_non_postgresql_database():
    with pytest.raises(ValueError, match="PostgreSQL"):
        Settings(
            _env_file=None, app_env="production", data_mode="live",
            database_url="mysql://user:" + "a" * 64 + "@db/catalog",
            frontend_origin="https://deals.example.com",
        )


def test_live_gate_cannot_pass_cached_or_wrong_category_data():
    product = {
        "title": "Samsung Galaxy A56",
        "category": "smartphone",
        "is_demo": False,
        "offers": [
            {
                "is_demo": False,
                "quality": "web_snapshot",
                "freshness": "unverified_snapshot",
                "price": 71999,
                "currency": "NPR",
            }
        ],
    }
    data = {"data_mode": "live", "results": [product], "alternatives": []}
    assert check_search(data, "smartphone", True)
    live = deepcopy(data)
    live["results"][0]["offers"][0].update(quality="incomplete", freshness="recent")
    assert check_search(live, "smartphone", True) == []
    live["results"][0]["title"] += " screen protector"
    assert check_search(live, "smartphone", True)
