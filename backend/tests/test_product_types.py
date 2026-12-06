import pytest

from app.product_types import product_category
from app.schemas import ParsedListing
from app.understanding import classify, interpret, recommendation


@pytest.mark.parametrize(
    "title,category",
    [
        ("Samsung Galaxy A56 screen protector", "accessory"),
        ("Tempered glass for iPad 11", "accessory"),
        ("ESR iPad A16 Case with Pencil Holder", "accessory"),
        ("iPhone 16 Pro Max back cover", "accessory"),
        ("Logitech Combo Touch for iPad 11", "accessory"),
        ("Samsung Galaxy Tab A9", "tablet"),
        ("Wireless headphones", "headphones"),
        ("Bluetooth earphones", "headphones"),
        ("Apple iPad A16 128GB", "tablet"),
        ("iPhone 16 Pro Max 256GB", "smartphone"),
        ("Samsung Galaxy A56 8GB RAM 256GB with free cover", "smartphone"),
        ("ASUS TUF laptop + free mouse", "laptop"),
    ],
)
def test_sold_item_type_precedes_compatible_device(title, category):
    assert product_category(title) == category
    assert interpret(title)["category"] == category


def test_accessory_target_brand_is_not_its_manufacturer():
    query = interpret("Samsung Galaxy A56 screen protector")
    assert query["brand"] is None and query["family"] is None
    assert query["accessory_type"] == "screen_protector"
    assert "a56" in query["title_terms"]


def test_phone_capacity_and_pro_max_variant():
    query = interpret("iPhone 16 Pro Max 256GB")
    assert query["brand"] == "Apple"
    assert query["family"] == "IPHONE 16 PRO MAX"
    assert query["storage_gb"] == 256
    assert query["ram_gb"] is None
    assert not query["title_terms"]


def test_bad_legacy_category_cannot_leak_accessory_into_device_matches():
    bad = {
        "title": "Samsung Galaxy A56 tempered glass",
        "brand": "Samsung",
        "family": "GALAXY A56",
        "category": "smartphone",
        "condition": "new",
        "specs": {},
        "lowest_price": 671,
    }
    reference = interpret("Samsung Galaxy A56")
    assert classify(reference, bad)[0] == "incompatible"
    assert recommendation(reference, bad) is None


def test_ingestion_corrects_misleading_source_category():
    listing = ParsedListing(
        title="ESR iPad A16 cover",
        brand="ESR",
        family="iPad A16",
        category="tablet",
        specs={},
        source_url="https://example.com/p",
        price=4499,
        currency="NPR",
        checked_at="2026-10-29T00:00:00Z",
    )
    assert listing.category == "accessory" and listing.family is None
    assert listing.specs.accessory_type == "case"


def test_accessory_recommendation_requires_explicit_compatibility():
    candidate = {
        "title": "iPhone 15 case",
        "brand": "No Brand",
        "category": "accessory",
        "condition": "new",
        "specs": {"accessory_type": "case", "compatible_with": "iPhone 15"},
        "lowest_price": 500,
    }
    assert (
        recommendation(
            {
                "category": "accessory",
                "accessory_type": "case",
                "compatible_with": "iPhone 16",
            },
            candidate,
        )
        is None
    )


@pytest.mark.parametrize(
    "title,ram,storage",
    [
        ("Lenovo LOQ 16GB DDR5 | 512GB SSD | RTX 3050 6GB GDDR6", 16, 512),
        ("ASUS Zenbook 16GBLPDDR5x | 1TB SSD", 16, 1024),
        ("RTX 3050 6GB GDDR6", None, None),
        ("RTX 3050 6GB DDR5", None, None),
        ("Lenovo LOQ 16GB DDR5 | RTX 3050 6GB GDDR6 | 512GB SSD", 16, 512),
    ],
)
def test_system_ddr_memory_does_not_include_gpu_vram(title, ram, storage):
    result = interpret(title)
    assert result["ram_gb"] == ram
    assert result["storage_gb"] == storage
