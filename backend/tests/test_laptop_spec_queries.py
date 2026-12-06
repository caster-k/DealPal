"""Regressions for the ten full laptop searches reported by the shopper."""
from copy import deepcopy
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from app.catalog import search
from app.schemas import Specs
from app.scrapers import ApprovedJsonLdAdapter, Source
from app.understanding import discovery_query, interpret, processor_matches

QUERIES = json.loads((Path(__file__).resolve().parents[2] / "docs/exact-laptop-search-20261123/queries.json").read_text())


@pytest.mark.parametrize("query", QUERIES)
def test_full_configuration_queries_find_matching_cpu_models_only(query):
    expected = interpret(query)
    cpu = {"CORE I5": "i5-13450HX", "CORE I7": "i7-13700HX", "CORE I9": "i9-13900HX", "RYZEN 7": "Ryzen 7 7735HS"}[expected["processor"]]
    title = query.replace("Core i5", cpu).replace("Core i7", cpu).replace("Core i9", cpu).replace("Ryzen 7", cpu)
    parsed = interpret(title)
    base = {"id": "matching", "title": title, "brand": parsed["brand"],
            "family": parsed["family"], "model_number": None, "category": parsed["category"],
            "condition": "unknown", "specs": {k: parsed.get(k) for k in Specs.model_fields},
            "lowest_price": None}
    assert expected["category"] == parsed["category"] == "laptop"
    assert not set(expected["title_terms"]) & {"core", "i5", "i7", "i9", "ryzen"}
    rows = [base]
    for field, value in [("processor", "i3-1315U"), ("processor", None),
                         ("ram_gb", 8), ("storage_gb", 256), ("gpu", "RTX 3050"),
                         ("gpu", None)]:
        row = deepcopy(base)
        row["id"] = f"wrong-{field}-{value}"
        row["specs"][field] = value
        rows.append(row)
    assert [row["id"] for row in search(rows, query, {})["results"]] == ["matching"]


@pytest.mark.parametrize("query", QUERIES)
def test_retailer_forms_use_model_identity_without_dropping_final_filters(query):
    adapter = ApprovedJsonLdAdapter(Source("test", "Test", "example.com", [], "test", True))
    links = adapter.query_links('<form action="/search"><input name="q"></form>', "https://example.com/", query)
    sent = parse_qs(urlparse(links[0]).query)["q"][0]
    assert sent == discovery_query(query)
    assert not any(word in sent.upper() for word in ["RAM", "SSD", "CORE", "RYZEN", "RTX"])
    assert interpret(query)["gpu"] is not None
    assert interpret(query)["ram_gb"] in (16, 32)


@pytest.mark.parametrize("requested,observed,expected", [
    ("Core i7", "Intel Core i7-13700HX", True),
    ("Core i7", "i5-13450HX", False),
    ("Core i7", "Core Ultra 7 155H", False),
    ("Ryzen 7", "AMD Ryzen 7 7735HS", True),
    ("Ryzen 7", "Ryzen AI 7 350", False),
    ("i7-13700HX", "i7-14700HX", False),
    ("i7-13700HX", "Core i7", False),
])
def test_cpu_tier_does_not_conflate_generations_or_other_processor_brands(requested, observed, expected):
    assert processor_matches(requested, observed) is expected


def test_loq_size_can_be_verified_from_explicit_display_but_not_guessed():
    from app.understanding import classify
    expected = interpret(QUERIES[2])
    title = 'Lenovo LOQ - AX9E Gaming Laptop - Intel Core i5 12450HX | RTX 4050 | 16GB RAM | 512 SSD | 15.6" FHD'
    parsed = interpret(title)
    product = {**parsed, "title": title, "specs": {key: parsed.get(key) for key in Specs.model_fields}}
    assert classify(expected, product)[0] != "incompatible"
    for size in (None, 16.0, 17.3):
        product["specs"]["display_inches"] = size
        assert classify(expected, product)[0] == "incompatible"
    assert interpret('Lenovo LOQ 2025 i7-13700HX')["family"] == "LOQ"
