"""Real retailer observations replayed through the real API; transport is not live."""

import json
from pathlib import Path

from app.config import settings
from app.import_snapshots import import_snapshots


def test_multiple_real_product_searches_exclude_accessories(client, db, monkeypatch):
    import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    cases = [
        ("Samsung Galaxy A56", "smartphone", 1),
        ("A56", "smartphone", 1),
        ("Samsung A56", "smartphone", 1),
        ("Samsung Galaxy A56 8GB RAM 256GB", "smartphone", 1),
        ("iPad A16", "tablet", 1),
        ("Lenovo LOQ", "laptop", 1),
        ("Samsung Galaxy A56 screen protector", "accessory", 1),
        ("iPad A16 cover", "accessory", 1),
        ("Logitech Combo Touch iPad", "accessory", 1),
        ("iPhone 16 Pro Max 256GB", "smartphone", 0),
        ("Wireless headphones", "headphones", 0),
    ]
    report = []
    for query, category, count in cases:
        response = client.get("/api/v1/products/search", params={"q": query})
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["total"] == count, (query, data)
        assert all(p["category"] == category for p in data["results"])
        assert all(a["product"]["category"] == category for a in data["alternatives"])
        for product in data["results"]:
            assert not product["is_demo"]
            assert all(
                o["freshness"] == "unverified_snapshot" for o in product["offers"]
            )
            assert client.get("/api/v1/products/" + product["id"]).status_code == 200
            assert (
                client.get(
                    "/api/v1/products/" + product["id"] + "/price-history"
                ).status_code
                == 200
            )
        report.append(
            {
                "query": query,
                "interpreted": data["interpreted"],
                "count": data["total"],
                "results": [
                    {
                        "title": p["title"],
                        "category": p["category"],
                        "match": p["match"],
                        "lowest_in_stock_npr": p["lowest_price"],
                        "offers": [
                            {
                                k: o[k]
                                for k in (
                                    "retailer",
                                    "price",
                                    "currency",
                                    "availability",
                                    "freshness",
                                    "source_url",
                                )
                            }
                            for o in p["offers"]
                        ],
                    }
                    for p in data["results"]
                ],
                "alternative_count": len(data["alternatives"]),
            }
        )
    # A separate opt-in report path allows the verification command to persist
    # actual responses without mutating tracked artifacts during every test run.
    import os

    if path := os.environ.get("DEALPAL_REAL_REPORT"):
        Path(path).write_text(
            json.dumps(
                {
                    "method": "Real retailer page observations replayed through FastAPI using isolated SQLite; no live HTTP scraper or PostgreSQL transport",
                    "searches": report,
                },
                indent=2,
            )
            + "\n"
        )


def test_real_unknown_variant_does_not_get_fabricated_price(client, db, monkeypatch):
    ids = import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    product = client.get("/api/v1/products/" + ids["ipad-a16-oliz"]).json()
    assert product["offers"][0]["price"] is None
    assert product["specs"]["storage_gb"] is None
    assert product["lowest_price"] is None


def test_screen_guard_cannot_be_cheapest_phone_under_budget(client, db, monkeypatch):
    import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    data = client.get(
        "/api/v1/products/search", params={"q": "Samsung Galaxy A56", "max_price": 1000}
    ).json()
    assert data["total"] == 0 and data["alternatives"] == []


def test_storage_alone_cannot_recommend_another_phone(client, db, monkeypatch):
    import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    result = client.get(
        "/api/v1/products/search", params={"q": "iPhone 16 Pro Max 256GB"}
    ).json()
    assert result["total"] == 0 and result["alternatives"] == []
