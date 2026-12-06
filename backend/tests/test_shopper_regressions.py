"""Release regressions from the actual shopper audit, using labeled observations."""

import pytest

from app.config import settings
from app.import_snapshots import import_snapshots
from app.understanding import interpret


@pytest.mark.parametrize("query,family", [
    ("samsung galaxy a56 price in nepal", "GALAXY A56"),
    ("best samsung phone under 80000", "GALAXY A56"),
    ("samung a56", "GALAXY A56"),
    ("cheap laptop", "LOQ 15"),
    ("lenovo loq 16gb ram 512gb ssd", "LOQ 15"),
])
def test_everyday_queries_find_existing_products(client, db, monkeypatch, query, family):
    import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    response = client.get("/api/v1/products/search", params={"q": query})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1, data
    assert data["results"][0]["family"] == family
    assert all(o["quality"] == "web_snapshot" for o in data["results"][0]["offers"])


@pytest.mark.parametrize("query", ["OnePlus 12", "OnePlus 3", "OnePlus 13R", "OnePlus 13 Pro"])
def test_other_oneplus_models_do_not_match_storage_or_model_substrings(client, db, monkeypatch, query):
    import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    data = client.get("/api/v1/products/search", params={"q": query}).json()
    assert data["results"] == [], data


@pytest.mark.parametrize("query,expected", [
    ("LOQ 16GB RAM 512GB SSD", "LOQ"),
    ("LOQ 16 GB RAM", "LOQ"),
    ("LOQ 15IRX9 16GB RAM", "LOQ 15"),
    ("LOQ 16 16GB RAM", "LOQ 16"),
    ("Victus 16GB RAM", "VICTUS"),
    ("Victus 16 16GB RAM", "VICTUS 16"),
])
def test_laptop_model_size_is_not_ram(query, expected):
    parsed = interpret(query)
    assert parsed["family"] == expected
    assert parsed["ram_gb"] == 16
    assert parsed["title_terms"] == []


def test_supported_spelling_correction_is_disclosed():
    parsed = interpret("samung a56")
    assert parsed["brand"] == "Samsung"
    assert any("samung" in warning and "samsung" in warning for warning in parsed["warnings"])


def test_shopping_words_do_not_erase_unknown_models():
    assert interpret("best Samsung Galaxy A99 price in Nepal")["family"] == "GALAXY A99"
    assert "mystery" in interpret("cheap mystery laptop")["title_terms"]
