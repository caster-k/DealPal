"""Regressions for flagship recommendations and multiple retailer prices."""

from copy import deepcopy

import pytest
from sqlalchemy import select

from app.config import settings
from app.import_snapshots import import_snapshots
from app.models import Product
from app.offer_groups import group_products
from app.understanding import recommendation


def phone(id="a", **specs):
    return dict(
        id=id,
        title="Samsung Galaxy S25 Ultra",
        brand="Samsung",
        family="GALAXY S25 ULTRA",
        category="smartphone",
        condition="unknown",
        is_demo=False,
        model_number=None,
        specs=dict(
            processor="Qualcomm Snapdragon 8 Elite for Galaxy",
            ram_gb=12,
            storage_gb=256,
            display_inches=6.9,
            **specs,
        ),
        offers=[
            dict(
                id=id,
                price=180000,
                currency="NPR",
                availability="unknown",
                retailer=id,
                source_url=f"https://{id}.example/phone",
                quality="web_snapshot",
            )
        ],
        lowest_price=None,
        lowest_listed_price=180000,
    )


def test_real_multi_store_prices_across_search_detail_offers_and_history(
    client, db, monkeypatch
):
    ids = import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    for query, family, expected_count in [
        ("s25 ultra 12gb ram 256gb", "GALAXY S25 ULTRA", 4),
        ("s25", "GALAXY S25", 2),
        ("samsung a56", "GALAXY A56", 2),
    ]:
        result = client.get("/api/v1/products/search", params={"q": query}).json()
        assert result["total"] == 1
        product = result["results"][0]
        assert product["family"] == family
        assert len(product["offers"]) == expected_count
        assert len({o["source_url"] for o in product["offers"]}) == expected_count
        assert all(o["source_note"] for o in product["offers"])
        assert product["comparison_basis"] == "named_configuration"
        assert product["match"] != "verified_exact"
        # Every source ID is still independently stored; aliases return the same comparison.
        for source_id in product["source_product_ids"]:
            detail = client.get("/api/v1/products/" + source_id).json()
            assert detail["id"] == product["id"]
            assert detail["offers"] == product["offers"]
            assert (
                client.get("/api/v1/products/" + source_id + "/offers").json()
                == product["offers"]
            )
        history = client.get(
            "/api/v1/products/" + product["id"] + "/price-history"
        ).json()
        assert len(history["observations"]) == expected_count
        assert not history[
            "sufficient_history"
        ]  # Store differences are not price trends.
        assert all(
            a["product"]["family"] != "GALAXY A56" for a in result["alternatives"]
        )
    assert ids["galaxy-s25-ultra-infotech"] != ids["galaxy-s25-ultra-absolute"]
    assert db.scalar(
        select(Product).where(Product.id == ids["galaxy-s25-ultra-infotech"])
    )
    detail = client.get("/api/v1/products/" + ids["galaxy-s25-ultra-infotech"]).json()
    assert [o["price"] for o in detail["offers"]] == [182800, 184999, 184999, 184999]
    assert detail["lowest_listed_price"] == 182800
    # Missing processor remains missing on the conflicting Mission listing.
    mission = next(
        o for o in detail["offers"] if o["retailer"] == "Mission Technologies"
    )
    assert not mission["source_specs"].get("processor")
    assert "conflicting processors" in mission["source_note"]
    alternatives = client.get(
        "/api/v1/products/" + detail["id"] + "/alternatives"
    ).json()
    assert any(a["product"]["family"] == "ONEPLUS 13" for a in alternatives)
    assert all(a["product"]["family"] != "GALAXY A56" for a in alternatives)


@pytest.mark.parametrize(
    "key,value",
    [
        ("ram_gb", 8),
        ("storage_gb", 512),
        ("color", "Blue"),
        ("region", "US"),
        ("processor", "Snapdragon 8 Gen 3"),
    ],
)
def test_known_variant_conflicts_never_share_prices(key, value):
    a = phone(color="Black", region="Nepal")
    b = deepcopy(a)
    b["id"] = "b"
    b["specs"][key] = value
    assert len(group_products([a, b])) == 2


@pytest.mark.parametrize(
    "key,value",
    [("family", "GALAXY S25"), ("condition", "used"), ("model_number", "SM-S938U")],
)
def test_different_model_or_condition_stays_separate(key, value):
    a = phone()
    a["model_number"] = "SM-S938B"
    b = deepcopy(a)
    b["id"] = "b"
    b[key] = value
    assert len(group_products([a, b])) == 2


def test_unknown_spec_cannot_bridge_two_conflicting_variants():
    unknown = phone("a")
    black = phone("b", color="Black")
    blue = phone("c", color="Blue")
    groups = group_products([unknown, black, blue])
    assert len(groups) == 2
    assert all(not {"b", "c"} <= set(g["source_product_ids"]) for g in groups)


@pytest.mark.parametrize("cpu", ["Exynos 1580", "Snapdragon 8 Gen 3", None])
def test_shared_capacities_do_not_make_another_chip_a_flagship_peer(cpu):
    base = phone()
    candidate = deepcopy(base)
    candidate.update(brand="Other", family="Other phone")
    candidate["specs"]["processor"] = cpu
    reference = {
        **base["specs"],
        "category": "smartphone",
        "brand": "Samsung",
        "family": base["family"],
    }
    assert recommendation(reference, candidate, 180000) is None


def test_credible_peer_passes_but_missing_price_or_large_price_gap_fails():
    base = phone()
    peer = deepcopy(base)
    peer.update(brand="OnePlus", family="ONEPLUS 13", lowest_listed_price=142000)
    peer["specs"].update(
        processor="Snapdragon 8 Elite (3nm)",
        ram_gb=16,
        storage_gb=512,
        display_inches=6.82,
    )
    reference = {
        **base["specs"],
        "category": "smartphone",
        "brand": "Samsung",
        "family": base["family"],
    }
    item = recommendation(reference, peer, 180000)
    assert item and any("processor family" in r for r in item["reasons"])
    peer["lowest_listed_price"] = None
    assert recommendation(reference, peer, 180000) is None
    peer["lowest_listed_price"] = 50000
    assert recommendation(reference, peer, 180000) is None


def test_out_of_stock_prices_are_visible_but_not_buyable_minimum(
    client, db, monkeypatch
):
    import_snapshots(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    data = client.get("/api/v1/products/search", params={"q": "s25 12/256"}).json()
    product = data["results"][0]
    assert product["lowest_price"] is None and product["lowest_listed_price"] is None
    assert len(product["offers"]) == 2
    assert all(
        o["price"] == 114999 and o["availability"] == "out_of_stock"
        for o in product["offers"]
    )
    assert data["alternatives"] == []
