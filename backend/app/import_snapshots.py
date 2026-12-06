"""Import explicitly labeled observations of real retailer pages, never synthetic offers."""

import argparse
import json
from pathlib import Path

from sqlalchemy.orm import Session
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.ingestion import ingest
from app.models import Retailer, Listing
from app.schemas import ParsedListing

SNAPSHOTS = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "retailer_snapshots.json"


def import_snapshots(db: Session, path: Path = SNAPSHOTS) -> dict[str, str]:
    products = {}
    for row in json.loads(path.read_text())["records"]:
        parsed = ParsedListing.model_validate(
            {**row["listing"], "provenance": "web_snapshot"}
        )
        existing = db.scalar(
            select(Listing).where(
                Listing.retailer_id == row["retailer"]["id"],
                Listing.source_url == str(parsed.source_url),
                Listing.quality.in_(["incomplete", "verified_configuration"]),
            )
        )
        if existing:
            products[row["id"]] = existing.product_id
            continue  # A research import must never downgrade a real collector result.
        retailer = db.get(Retailer, row["retailer"]["id"])
        if retailer is None:
            retailer = Retailer(**row["retailer"], is_demo=False)
            db.add(retailer)
            db.flush()
        elif retailer.is_demo:
            raise ValueError("Cannot relabel a fictional retailer as real")
        products[row["id"]] = ingest(db, retailer, parsed).id
    db.commit()
    return products


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acknowledge-cached", action="store_true", required=True)
    parser.parse_args()
    if settings().data_mode != "live":
        raise SystemExit("Set DATA_MODE=live to view real retailer observations")
    with SessionLocal() as db:
        ids = import_snapshots(db)
    print(
        f"Imported {len(ids)} real-page snapshots. Prices remain unverified snapshots, not live-fetched offers."
    )
