"""Explicitly opt-in, idempotent sample catalog. Never used automatically at startup."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.ingestion import ingest
from app.models import Retailer
from app.scrapers import parse_jsonld

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def seed_demo(db: Session):
    for source in ("demo-a", "demo-b"):
        if db.get(Retailer, source) is None:
            db.add(
                Retailer(
                    id=source,
                    name=f"Sample Store {source[-1].upper()} (fictional)",
                    domain=f"{source}.invalid",
                    is_demo=True,
                )
            )
    db.flush()
    for item in json.loads((FIXTURES / "manifest.json").read_text()):
        for listing in parse_jsonld(
            (FIXTURES / item["file"]).read_text(),
            item["url"],
            datetime.fromisoformat(item["checked_at"]),
        ):
            ingest(db, db.get(Retailer, item["retailer"]), listing)
    db.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", required=True)
    parser.parse_args()
    if settings().data_mode != "demo":
        raise SystemExit("Refusing to seed fixtures in live mode")
    with SessionLocal() as db:
        seed_demo(db)
    print("Imported development fixtures. No live market data was collected.")
