"""Explicit one-time empty-catalog transition; never run on ordinary startup."""

import argparse
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Listing, PriceObservation, Product, ProductSpecification, Retailer, ScrapingJob


def reset_catalog(db: Session):
    for model in (PriceObservation, Listing, ProductSpecification, Product, Retailer, ScrapingJob):
        db.execute(delete(model))
    db.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-empty-catalog", action="store_true", required=True)
    parser.parse_args()
    with SessionLocal() as db:
        reset_catalog(db)
    print("Catalog emptied. Configured retailer seed URLs are unchanged. Restart the API to clear lookup caches.")
