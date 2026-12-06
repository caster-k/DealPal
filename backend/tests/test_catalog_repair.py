from datetime import datetime, timedelta, timezone
import json
import uuid

import pytest
from sqlalchemy import func, select

from app.models import Listing, PriceObservation, Product, ProductSpecification, Retailer
from app.repair_catalog import apply_repair, plan_repair, restore_repair


def make_listing(db, url, *, ram=16, minute=0, retailer_id="repair-maxell", title="HP Victus 15 16GB RAM 512GB SSD"):
    retailer = db.get(Retailer, retailer_id)
    if retailer is None:
        retailer = Retailer(id=retailer_id, name=retailer_id, domain="www.maxell.com.np", is_demo=False)
        db.add(retailer)
    product = Product(id=uuid.uuid4().hex, identity_key=uuid.uuid4().hex, title=title, brand="HP", category="laptop", condition="new", is_demo=False,
                      specification=ProductSpecification(values={"ram_gb": ram, "storage_gb": 512, "summary": "Test listing"}))
    row = Listing(id=uuid.uuid4().hex, product=product, retailer=retailer, source_url=url, title=title, price=155000, currency="NPR", availability="in_stock", quality="incomplete", checked_at=datetime(2026, 11, 16, tzinfo=timezone.utc)+timedelta(minutes=minute))
    row.observations.append(PriceObservation(price=155000, currency="NPR", observed_at=row.checked_at))
    db.add(row)
    db.commit()
    return row


def counts(db):
    return {model.__tablename__: db.scalar(select(func.count()).select_from(model)) for model in (Product, ProductSpecification, Listing, PriceObservation)}


BASE = "https://www.maxell.com.np/product/hp-victus"


def test_dry_run_apply_preserve_history_and_restore_are_idempotent(db, tmp_path):
    old = make_listing(db, BASE + "?q=HP+Victus")
    newest = make_listing(db, BASE, minute=1)
    before = counts(db)
    plan = plan_repair(db)
    assert len(plan["changes"]) == 1
    assert old.quality == newest.quality == "incomplete"
    manifest = tmp_path / "rollback.json"
    apply_repair(db, manifest)
    assert old.quality == "superseded" and newest.quality == "incomplete"
    assert old.source_url == BASE + "?q=HP+Victus"
    assert counts(db) == before
    assert len(old.observations) == 1 and old.observations[0].price == 155000
    assert plan_repair(db)["changes"] == []
    assert apply_repair(db, tmp_path / "second.json")["changes"] == []
    restore_repair(db, manifest)
    restore_repair(db, manifest)
    assert old.quality == newest.quality == "incomplete"
    assert counts(db) == before


def test_variant_parameters_conflicting_specs_and_other_retailers_stay_separate(db):
    make_listing(db, BASE)
    make_listing(db, BASE + "?variant=32gb", ram=32)
    make_listing(db, BASE + "?q=search", ram=32)
    make_listing(db, BASE, retailer_id="other-shop")
    assert plan_repair(db)["changes"] == []


def test_newest_observation_wins_even_if_its_url_contains_search_parameter(db, tmp_path):
    old = make_listing(db, BASE)
    newest = make_listing(db, BASE + "?q=HP", minute=1)
    apply_repair(db, tmp_path / "rollback.json")
    assert old.quality == "superseded" and newest.quality == "incomplete"


def test_same_time_prefers_canonical_url(db, tmp_path):
    duplicate = make_listing(db, BASE + "?q=HP")
    canonical = make_listing(db, BASE)
    plan = apply_repair(db, tmp_path / "rollback.json")
    assert plan["changes"][0]["winner_id"] == canonical.id
    assert duplicate.quality == "superseded"


@pytest.mark.parametrize("field,value", [("checked_at", datetime(2026, 11, 17, tzinfo=timezone.utc)), ("price", 160000), ("quality", "verified_configuration")])
def test_restore_refuses_subsequent_writes_atomically(db, tmp_path, field, value):
    duplicate = make_listing(db, BASE + "?q=HP")
    make_listing(db, BASE, minute=1)
    manifest = tmp_path / "rollback.json"
    apply_repair(db, manifest)
    setattr(duplicate, field, value)
    db.commit()
    with pytest.raises(ValueError, match="changed since repair"):
        restore_repair(db, manifest)
    assert duplicate.quality == (value if field == "quality" else "superseded")


def test_restore_refuses_updated_winner(db, tmp_path):
    duplicate = make_listing(db, BASE + "?q=HP")
    newest = make_listing(db, BASE, minute=1)
    manifest = tmp_path / "rollback.json"
    apply_repair(db, manifest)
    newest.checked_at += timedelta(days=1)
    db.commit()
    with pytest.raises(ValueError, match="changed since repair"):
        restore_repair(db, manifest)
    assert duplicate.quality == "superseded"


def test_manifest_cannot_be_overwritten_before_database_change(db, tmp_path):
    first = make_listing(db, BASE + "?q=HP")
    second = make_listing(db, BASE, minute=1)
    manifest = tmp_path / "rollback.json"
    manifest.write_text("preserve this backup")
    with pytest.raises(FileExistsError):
        apply_repair(db, manifest)
    assert first.quality == second.quality == "incomplete"
    assert manifest.read_text() == "preserve this backup"


def test_manifest_has_concurrency_guard_and_private_permissions(db, tmp_path):
    make_listing(db, BASE + "?q=HP")
    make_listing(db, BASE, minute=1)
    manifest = tmp_path / "rollback.json"
    apply_repair(db, manifest)
    change = json.loads(manifest.read_text())["changes"][0]
    assert change["checked_at"] and len(change["fingerprint"]) == 64
    assert manifest.stat().st_mode & 0o777 == 0o600
