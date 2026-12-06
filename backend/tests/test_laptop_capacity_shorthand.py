"""Shopper-query regressions using synthetic listings, not market availability."""
from copy import deepcopy

import pytest

from app.catalog import search
from app.understanding import discovery_query, interpret


CASES = [
    ("ASUS TUF A15 ryzen 7 rtx 5060", "ASUS TUF A15", "RYZEN 7", "RTX 5060", None, None),
    ("ASUS TUF A15 ryzen 7 rtx 4060", "ASUS TUF A15", "RYZEN 7", "RTX 4060", None, None),
    ("macbook air m5 16gb 512gb", "Apple MACBOOK AIR", "M5", None, 16, 512),
    ("asus tuf a15 ryzen 7 6800h 16gb 1tb", "ASUS TUF A15", "RYZEN 7 6800H", None, 16, 1024),
    ("asus tufa15 ryzen7 rtx4060", "ASUS TUF A15", "RYZEN 7", "RTX 4060", None, None),
    ("asus tuf a 15 r7-6800h 16/1tb", "ASUS TUF A15", "RYZEN 7 6800H", None, 16, 1024),
    ("macbookair m5 16/512", "Apple MACBOOK AIR", "M5", None, 16, 512),
    ("mac book air m 5 16gb ram 512gb", "Apple MACBOOK AIR", "M5", None, 16, 512),
    ("asus tuf-a15 ryzen-7 6800h 16gb 1tb ssd", "ASUS TUF A15", "RYZEN 7 6800H", None, 16, 1024),
    ("ASUS TUF A15 R7 RTX-5060", "ASUS TUF A15", "RYZEN 7", "RTX 5060", None, None),
]


@pytest.mark.parametrize("query,discovery,cpu,gpu,ram,storage", CASES)
def test_reported_queries_keep_capacities_out_of_model_words(query, discovery, cpu, gpu, ram, storage):
    parsed = interpret(query)
    assert parsed["processor"] == cpu
    assert parsed["gpu"] == gpu
    assert parsed["ram_gb"] == ram
    assert parsed["storage_gb"] == storage
    assert discovery_query(query) == discovery
    assert not set(parsed["title_terms"]) & {"16gb", "512gb", "1tb"}


@pytest.mark.parametrize("query,discovery,cpu,gpu,ram,storage", CASES)
def test_reported_queries_find_explicit_specs_and_reject_wrong_or_missing_specs(query, discovery, cpu, gpu, ram, storage):
    parsed = interpret(query)
    actual_cpu = "RYZEN 7 7435HS" if cpu == "RYZEN 7" else cpu
    base = {"id": "matching", "title": discovery, "brand": parsed["brand"],
            "category": "laptop", "family": parsed["family"], "model_number": None,
            "condition": "new", "lowest_price": None,
            "specs": {"processor": actual_cpu, "gpu": gpu, "ram_gb": ram, "storage_gb": storage}}
    rows = [base]
    wrong_values = {"processor": "M4" if cpu == "M5" else "RYZEN 5 7535HS",
                    "gpu": "RTX 3050", "ram_gb": 8, "storage_gb": 256}
    for field, wrong in wrong_values.items():
        if parsed[field] is None:
            continue
        for value in (wrong, None):
            row = deepcopy(base)
            row["id"] = f"wrong-{field}-{value}"
            row["specs"][field] = value
            rows.append(row)
    assert [row["id"] for row in search(rows, query, {})["results"]] == ["matching"]


@pytest.mark.parametrize("capacities", ["16gb 512gb", "16 GB / 512 GB", "16GB | 512GB", "16GB, 512GB", "16gb + 512gb"])
def test_adjacent_laptop_pair_formats(capacities):
    parsed = interpret("MacBook Air M5 " + capacities)
    assert (parsed["ram_gb"], parsed["storage_gb"]) == (16, 512)
    assert parsed["storage_type"] is None
    assert parsed["family"] == "MACBOOK AIR"
    assert parsed["title_terms"] == []


@pytest.mark.parametrize("query", [
    "laptop 16GB", "laptop 512GB", "laptop RTX 4060 8GB 512GB",
    "laptop 8GB GDDR6 512GB", "laptop 16GB 512GB GDDR6",
    "laptop 16GB or 512GB", "laptop 16GB 512GB 1TB", "laptop 512GB 16GB",
    "USB flash drive 16GB 512GB", "MacBook Air case 16GB 512GB",
])
def test_ambiguous_capacities_and_vram_do_not_become_laptop_memory(query):
    parsed = interpret(query)
    assert parsed["ram_gb"] is None
    assert parsed["storage_gb"] is None


def test_shorthand_does_not_override_conflicting_explicit_capacities():
    parsed = interpret("laptop 8GB RAM 256GB SSD | 16GB 512GB")
    assert parsed["ram_gb"] is None and parsed["storage_gb"] is None
    assert "Conflicting ram_gb values; no value was assumed." in parsed["warnings"]
    assert "Conflicting storage_gb values; no value was assumed." in parsed["warnings"]


@pytest.mark.parametrize("query", ["Canon R7 camera", "Samsung M5 monitor", "laptop RTX 4060 8/512GB", "laptop 2025/2026"])
def test_shorthand_context_does_not_reinterpret_other_products_or_vram(query):
    parsed = interpret(query)
    assert parsed["processor"] != "RYZEN 7"
    assert parsed["ram_gb"] is None and parsed["storage_gb"] is None
