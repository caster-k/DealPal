from copy import deepcopy

import pytest

from app.catalog import search
from app.config import settings
from app.import_snapshots import import_snapshots
from app.understanding import interpret


QUERIES = [
    "samsung s25 ultra 12gb ram 256gb",
    "Samsung Galaxy S25 Ultra 12GB RAM 256GB Storage",
    "s25 ultra 12/256",
    "S25 Ultra 12GB/256GB",
    "Samsung S 25 Ultra 12 GB RAM 256 GB",
    "galaxy s25 ultra 256gb 12gb ram",
    "Samsung S25 Ultra RAM 12GB storage 256GB",
    "s25ultra 12+256gb",
]


@pytest.mark.parametrize("query", QUERIES)
def test_phone_shorthand_understanding(query):
    parsed = interpret(query)
    assert parsed["category"] == "smartphone"
    assert parsed["brand"] == "Samsung"
    assert parsed["family"] == "GALAXY S25 ULTRA"
    assert parsed["ram_gb"] == 12
    assert parsed["storage_gb"] == 256
    assert not parsed["title_terms"], parsed


@pytest.mark.parametrize("query", QUERIES)
def test_real_s25_record_is_searchable(client, db, monkeypatch, query):
    import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    response = client.get("/api/v1/products/search", params={"q": query})
    assert response.status_code == 200
    results = response.json()["results"]
    assert len(results) == 1, response.json()
    product = results[0]
    assert product["family"] == "GALAXY S25 ULTRA"
    assert product["specs"]["ram_gb"] == 12 and product["specs"]["storage_gb"] == 256
    assert product["category"] == "smartphone"
    assert product["offers"][0]["quality"] == "web_snapshot"


def test_shorthand_cannot_match_wrong_variant_capacity_or_accessory():
    # Adversarial test-only rows: their prices are not imported into the catalog.
    base = {
        "id": "correct",
        "title": "Samsung Galaxy S25 Ultra 12GB RAM 256GB Storage",
        "brand": "Samsung",
        "family": "GALAXY S25 ULTRA",
        "category": "smartphone",
        "condition": "unknown",
        "model_number": None,
        "specs": {"ram_gb": 12, "storage_gb": 256},
        "lowest_price": None,
    }
    rows = [base]
    for field, value in [
        ("family", "GALAXY S25"),
        ("family", "GALAXY S25 FE"),
        ("family", "GALAXY S24 ULTRA"),
        ("storage_gb", 512),
        ("ram_gb", 8),
        ("title", "Samsung S25 Ultra screen protector"),
    ]:
        row = deepcopy(base)
        row["id"] = str(len(rows))
        (row["specs"] if field.endswith("_gb") else row)[field] = value
        rows.append(row)
    for query in QUERIES:
        result = search(rows, query, {})
        assert [p["id"] for p in result["results"]] == ["correct"]


def test_prefix_memory_labels_and_laptop_suffixes_do_not_swap_ram_and_storage():
    for query in ["laptop 16GB RAM 1TB SSD", "laptop RAM 16GB SSD 1TB"]:
        parsed = interpret(query)
        assert parsed["ram_gb"] == 16 and parsed["storage_gb"] == 1024
        assert parsed["storage_type"] == "SSD"
    assert interpret("s25 ultra 12GB RAM 256GB 512GB")["storage_gb"] is None


def test_plus_and_ultra_remain_different_and_accessories_remain_accessories():
    assert interpret("Samsung S25+ 12/256")["family"] == "GALAXY S25 PLUS"
    assert interpret("Samsung S25 FE 8/256")["family"] == "GALAXY S25 FE"
    parsed = interpret("s25 ultra screen protector")
    assert parsed["category"] == "accessory"
    assert parsed["family"] is None and parsed["brand"] is None
