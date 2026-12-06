"""Explicit, reversible duplicate-listing repair; never runs during startup.

Dry-run: python -m app.repair_catalog
Apply:   python -m app.repair_catalog --apply --manifest /safe/path/repair.json
Restore: python -m app.repair_catalog --restore /safe/path/repair.json

All products, source URLs and price observations remain intact. Only duplicate
listing quality changes to 'superseded', which the catalog already excludes.
"""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re

from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models import Listing
from app.product_types import effective_category
from app.urls import canonical_listing_url


def normalized(value):
    return " ".join(re.findall(r"[a-z0-9]+", str(value).casefold()))


def timestamp(value):
    return value.replace(tzinfo=value.tzinfo or timezone.utc).astimezone(timezone.utc).isoformat()


def compatible(first, second):
    if first.source_variant != second.source_variant:
        return False
    a, b = first.product, second.product
    if normalized(first.title) != normalized(second.title) or a.is_demo != b.is_demo:
        return False
    if effective_category({"title": a.title, "category": a.category}) != effective_category({"title": b.title, "category": b.category}):
        return False
    for field in ("brand", "model_number", "family", "condition"):
        left, right = getattr(a, field), getattr(b, field)
        if left not in (None, "", "unknown") and right not in (None, "", "unknown") and normalized(left) != normalized(right):
            return False
    specs_a = a.specification.values if a.specification else {}
    specs_b = b.specification.values if b.specification else {}
    for key in (specs_a.keys() & specs_b.keys()) - {"summary", "evidence"}:
        if specs_a[key] is not None and specs_b[key] is not None and normalized(specs_a[key]) != normalized(specs_b[key]):
            return False
    return first.currency == second.currency


def fingerprint(listing):
    """Detect later observations/edits before restoring an old quality value."""
    snapshot = {
        key: getattr(listing, key)
        for key in ("id", "product_id", "retailer_id", "source_url", "source_variant", "title", "image_url", "price", "currency", "availability", "warranty")
    }
    snapshot["checked_at"] = timestamp(listing.checked_at)
    product = listing.product
    snapshot["product"] = {key: getattr(product, key) for key in ("title", "brand", "family", "model_number", "category", "condition", "is_demo")}
    snapshot["specs"] = product.specification.values if product.specification else {}
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, default=str).encode()).hexdigest()


def plan_repair(db, *, lock=False):
    query = select(Listing).where(Listing.quality != "superseded").order_by(Listing.id)
    if lock:
        query = query.with_for_update()
    groups = defaultdict(list)
    for listing in db.scalars(query):
        groups[(listing.retailer_id, canonical_listing_url(listing.source_url))].append(listing)
    changes = []
    for (_, canonical_url), rows in groups.items():
        # Newest observation wins. Prefer the canonical URL only for equal times.
        rows.sort(key=lambda row: (timestamp(row.checked_at), row.source_url == canonical_url, row.id), reverse=True)
        retained = []
        for row in rows:
            winner = next((candidate for candidate in retained if compatible(row, candidate)), None)
            if winner is None:
                retained.append(row)
                continue
            changes.append({
                "listing_id": row.id, "product_id": row.product_id,
                "retailer_id": row.retailer_id, "source_url": row.source_url,
                "canonical_url": canonical_url, "checked_at": timestamp(row.checked_at),
                "old_quality": row.quality, "new_quality": "superseded",
                "fingerprint": fingerprint(row), "winner_id": winner.id,
                "winner_fingerprint": fingerprint(winner), "winner_quality": winner.quality,
            })
    return {"version": 1, "created_at": datetime.now(timezone.utc).isoformat(), "changes": changes}


def apply_repair(db, manifest_path):
    manifest = plan_repair(db, lock=True)
    path = Path(manifest_path)
    # Exclusive creation prevents overwriting the only rollback record. Persist
    # it before committing any database change; a failed commit leaves it safe.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as handle:
        json.dump(manifest, handle, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    try:
        for change in manifest["changes"]:
            db.get(Listing, change["listing_id"]).quality = change["new_quality"]
        db.commit()
    except Exception:
        db.rollback()
        raise
    return manifest


def restore_repair(db, manifest_path):
    manifest = json.loads(Path(manifest_path).read_text())
    if manifest.get("version") != 1 or not isinstance(manifest.get("changes"), list):
        raise ValueError("Unsupported repair manifest")
    changes = manifest["changes"]
    ids = [change["listing_id"] for change in changes]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate listing IDs in repair manifest")
    affected = set(ids) | {change["winner_id"] for change in changes}
    rows = {row.id: row for row in db.scalars(select(Listing).where(Listing.id.in_(affected)).with_for_update())}
    # Validate the entire manifest before changing any row. An observation or
    # configuration refreshed after repair must never be overwritten by rollback.
    for change in changes:
        row, winner = rows.get(change["listing_id"]), rows.get(change["winner_id"])
        if change["new_quality"] != "superseded" or change["old_quality"] == "superseded":
            raise ValueError("Invalid quality transition in repair manifest")
        if row is None or winner is None or fingerprint(row) != change["fingerprint"] or fingerprint(winner) != change["winner_fingerprint"]:
            raise ValueError("Listing changed since repair; restore refused")
        if row.quality not in (change["old_quality"], change["new_quality"]) or winner.quality != change["winner_quality"]:
            raise ValueError("Listing quality changed since repair; restore refused")
    try:
        for change in changes:
            rows[change["listing_id"]].quality = change["old_quality"]
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"restored": len(changes)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--restore", type=Path)
    parser.add_argument("--manifest", type=Path, help="New durable rollback file, required with --apply")
    args = parser.parse_args()
    if settings().app_env != "development":
        parser.error("This repair command is restricted to the local development deployment")
    if args.apply != bool(args.manifest):
        parser.error("Use --apply and --manifest together")
    with SessionLocal() as db:
        if args.restore:
            result = restore_repair(db, args.restore)
        elif args.apply:
            result = apply_repair(db, args.manifest)
        else:
            result = plan_repair(db)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
