from sqlalchemy import func, select

from app.catalog import catalog, eligible_offer, search
from app.models import PriceObservation, Product, Listing
from app.seed import seed_demo


def test_listing_configuration_change_keeps_old_history(db):
    from datetime import datetime, timezone
    from app.ingestion import ingest
    from app.models import Retailer
    from app.scrapers import parse_jsonld
    from app.seed import FIXTURES

    original = db.scalar(select(Product).where(Product.model_number == "FA507RM"))
    original_id = original.id
    listing = parse_jsonld(
        (FIXTURES / "product-01.html").read_text().replace("RTX 3060", "RTX 4060"),
        "https://demo-a.invalid/products/1",
        datetime(2026, 10, 2, tzinfo=timezone.utc),
    )[0]
    updated = ingest(db, db.get(Retailer, "demo-a"), listing)
    db.commit()
    assert updated.id != original_id
    previous = db.scalar(
        select(Listing).where(
            Listing.product_id == original_id, Listing.retailer_id == "demo-a"
        )
    )
    assert previous.quality == "superseded" and previous.availability == "unknown"
    assert len(previous.observations) == 1
    assert previous.observations[0].observed_at.day == 1


def test_seed_groups_multiple_retailer_offers(db):
    products = catalog(db, True)
    target = next(p for p in products if p["model_number"] == "FA507RM")
    assert len(products) == 12
    assert len(target["offers"]) == 2
    assert [o["price"] for o in target["offers"]] == [142000, 146000]
    assert target["lowest_price"] == 142000


def test_reimport_does_not_create_duplicate_history(db):
    counts = [
        db.scalar(select(func.count()).select_from(model))
        for model in (Product, Listing, PriceObservation)
    ]
    seed_demo(db)
    assert [
        db.scalar(select(func.count()).select_from(model))
        for model in (Product, Listing, PriceObservation)
    ] == counts


def test_unknown_price_currency_stock_do_not_enter_lowest_price():
    assert not eligible_offer(
        {"price": 100, "currency": "USD", "availability": "in_stock"}
    )
    assert not eligible_offer(
        {"price": None, "currency": "NPR", "availability": "in_stock"}
    )
    assert not eligible_offer(
        {"price": 100, "currency": "NPR", "availability": "out_of_stock"}
    )


def test_price_sort_and_pagination(db):
    products = catalog(db, True)
    asc = search(products, "", {}, page_size=48)
    values = [
        p["lowest_price"] for p in asc["results"] if p["lowest_price"] is not None
    ]
    assert values == sorted(values)
    desc = search(products, "", {}, sort="price_desc", page_size=48)
    values = [
        p["lowest_price"] for p in desc["results"] if p["lowest_price"] is not None
    ]
    assert values == sorted(values, reverse=True)
    assert desc["results"][-1]["lowest_price"] is None
    assert (
        search(products, "", {}, page=2, page_size=2)["results"] == asc["results"][2:4]
    )


def test_end_to_end_search_details_history_and_recommendations(client):
    result = client.get(
        "/api/v1/products/search",
        params={"q": "ASUS TUF A15 RTX 3060 16GB RAM 1TB SSD"},
    ).json()
    assert result["data_mode"] == "demo"
    assert result["interpreted"]["processor"] is None
    product = result["results"][0]
    assert product["match"] == "likely" and len(product["offers"]) == 2
    assert result["alternatives"]
    assert client.get(f"/api/v1/products/{product['id']}").json()["id"] == product["id"]
    assert len(client.get(f"/api/v1/products/{product['id']}/offers").json()) == 2
    history = client.get(f"/api/v1/products/{product['id']}/price-history").json()
    assert not history["sufficient_history"]
    assert len(history["observations"]) == 2
    assert client.get(f"/api/v1/products/{product['id']}/alternatives").json()


def test_filters_and_validation(client):
    result = client.get(
        "/api/v1/products/search",
        params={"category": "laptop", "ram_gb": 16, "max_price": 145000},
    ).json()
    assert result["total"] == 2
    for params in (
        {"page": 0},
        {"page_size": 100},
        {"max_price": -1},
        {"ram_gb": 0},
        {"sort": "banana"},
        {"max_price": 5, "min_price": 10},
        {"max_price": "nan"},
    ):
        assert client.get("/api/v1/products/search", params=params).status_code == 422
    assert (
        client.post("/api/v1/search/interpret", json={"query": ""}).status_code == 422
    )
    assert client.get("/api/v1/products/missing").status_code == 404


def test_admin_disabled_and_health_sources_available(client):
    assert (
        client.post(
            "/api/v1/admin/scraping-jobs", json={"source": "demo-a"}
        ).status_code
        == 503
    )
    assert client.get("/api/v1/health").json()["status"] == "ok"
    sources = client.get("/api/v1/sources").json()
    assert len(sources["sources"]) == 2 and all(
        s["is_demo"] for s in sources["sources"]
    )


def test_live_mode_hides_fixtures(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings(), "data_mode", "live")
    assert client.get("/api/v1/products/search").json()["total"] == 0
