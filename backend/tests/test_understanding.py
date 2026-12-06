from copy import deepcopy

import pytest

from app.catalog import catalog, search
from app.understanding import classify, identity_key, interpret, recommendation


def target(db):
    return next(p for p in catalog(db, True) if p["model_number"] == "FA507RM")


def test_query_extracts_only_supported_facts():
    parsed = interpret("ASUS TUF A15 RTX 3060 16GB RAM 1TB SSD")
    assert {
        k: parsed[k]
        for k in [
            "category",
            "brand",
            "family",
            "gpu",
            "ram_gb",
            "storage_gb",
            "processor",
        ]
    } == {
        "category": "laptop",
        "brand": "ASUS",
        "family": "TUF A15",
        "gpu": "RTX 3060",
        "ram_gb": 16,
        "storage_gb": 1024,
        "processor": None,
    }


def test_budget_and_gpu_performance_not_guessed():
    parsed = interpret(
        "Gaming laptop 16GB RAM RTX 3060 or better 1TB SSD budget under NPR 150,000"
    )
    assert parsed["max_price"] == 150000
    assert parsed["gpu_or_better"]
    assert "benchmark" in parsed["warnings"][0]


def test_ambiguous_specifications_not_invented():
    parsed = interpret("ASUS or Acer laptop RTX 3050 or RTX 4060 8GB RAM or 16GB RAM")
    assert (
        parsed["brand"] is None and parsed["gpu"] is None and parsed["ram_gb"] is None
    )
    assert len(parsed["warnings"]) >= 3


def test_unknown_query_warns_and_keeps_unknown():
    parsed = interpret("something great for school")
    assert parsed["processor"] is None and parsed["warnings"]


def test_matching_identical_complete_configuration(db):
    p = target(db)
    reference = {**p, **p["specs"]}
    assert classify(reference, p)[0] == "verified_exact"


@pytest.mark.parametrize(
    "field,value",
    [
        ("gpu", "RTX 3050"),
        ("processor", "RYZEN 5 4600H"),
        ("ram_gb", 8),
        ("memory_layout", "1x16GB"),
        ("storage_gb", 512),
        ("display_inches", 17.3),
        ("refresh_hz", 165),
        ("resolution", "2560x1440"),
    ],
)
def test_critical_conflicts_always_veto_exact(db, field, value):
    p = target(db)
    reference = {**p, **p["specs"], field: value}
    assert classify(reference, p)[0] == "incompatible"


def test_missing_gpu_is_possible_not_exact(db):
    p = target(db)
    candidate = deepcopy(p)
    del candidate["specs"]["gpu"]
    assert classify({**p, **p["specs"]}, candidate)[0] == "possible"
    assert identity_key(candidate, "https://a.invalid/1") != identity_key(
        candidate, "https://b.invalid/1"
    )


def test_variant_condition_cannot_match(db):
    p = target(db)
    assert classify({"condition": "refurbished"}, p)[0] == "incompatible"


def test_normalized_titles_group_by_specs_not_title(db):
    p = target(db)
    p2 = {**p, "title": "Different store title", "brand": "asus"}
    assert identity_key(p, "https://a.invalid/1") == identity_key(
        p2, "https://b.invalid/1"
    )


def test_cross_brand_alternatives_explain_actual_gpu(db):
    products = catalog(db, True)
    result = search(
        products, "ASUS TUF A15 RTX 3060 16GB RAM 1TB SSD under NPR 150000", {}
    )
    assert result["results"][0]["model_number"] == "FA507RM"
    assert all(p["specs"].get("gpu") != "RTX 3050" for p in result["results"])
    alternative = result["alternatives"][0]
    assert alternative["product"]["brand"] == "Acer"
    assert any("RTX 4050" in difference for difference in alternative["differences"])
    assert any("ram gb" in reason for reason in alternative["reasons"])


def test_budget_stays_hard_and_lower_ram_is_badged_only_for_same_family(db):
    result = search(
        catalog(db, True), "ASUS TUF A15 RTX 3060 16GB RAM 1TB SSD under NPR 140000", {}
    )
    assert all(
        a["product"]["lowest_price"] <= 140000 and (
            a["product"]["specs"]["ram_gb"] >= 16 or (
                not result["results"] and a["product"]["family"] == "TUF A15"
                and any("ram gb:" in note for note in a["differences"])))
        for a in result["alternatives"]
    )


def test_or_better_does_not_infer_gpu_benchmark(db):
    result = search(catalog(db, True), "ASUS laptop RTX 3060 or better", {})
    assert all(
        a["product"]["specs"]["gpu"] == "RTX 3060" for a in result["alternatives"]
    )


def test_headphone_recommendations_use_audio_attributes(db):
    products = [p for p in catalog(db, True) if p["category"] == "headphones"]
    ref = {**products[0]["specs"], "category": "headphones", "condition": "new"}
    result = recommendation(ref, products[1])
    assert result and any("anc" in reason for reason in result["reasons"])
    assert all("gpu" not in reason for reason in result["reasons"])


def test_incompatible_category_never_recommended(db):
    p = target(db)
    assert recommendation({"category": "smartphone"}, p) is None


def test_unknown_text_does_not_return_every_product(db):
    assert search(catalog(db, True), "madeupnotaproduct", {})["total"] == 0


def test_unknown_model_with_known_brand_cannot_match_every_brand_product(db):
    assert search(catalog(db, True), "ASUS nonexistent-model laptop", {})["total"] == 0


def test_price_sort_does_not_change_recommendation_reference(db):
    products = catalog(db, True)
    low = search(products, "ASUS laptop", {}, sort="price_asc")
    high = search(products, "ASUS laptop", {}, sort="price_desc")
    assert low["recommendation_reference"] == high["recommendation_reference"]
    assert low["alternatives"] == high["alternatives"]
