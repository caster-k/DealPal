import logging
import secrets
import threading
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.catalog import catalog, search, comparison_product
from app.offer_groups import listed_price
from app.config import settings
from app.db import get_db
from app.ingestion import ingest
from app.models import PriceObservation, Listing, Product, Retailer, ScrapingJob
from app.schemas import (
    Category,
    InterpretRequest,
    JobOut,
    JobRequest,
    ProductOut,
    OfferOut,
    RecommendationOut,
    SearchOut,
    LiveSearchRequest,
)
from app.scrapers import ApprovedJsonLdAdapter, load_sources
from app.understanding import interpret, recommendation, QueryInputError
from app.live_search import lookup, configured_sources

app = FastAPI(title="DealPal API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings().frontend_origin],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
log = logging.getLogger("dealpal")
Db = Annotated[Session, Depends(get_db)]
job_lock = threading.Lock()


@app.exception_handler(QueryInputError)
async def query_input_error(request: Request, exc: QueryInputError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    log.error("Database request failed: %s", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Catalog unavailable. Check PostgreSQL and run the database migrations."
        },
    )


@app.exception_handler(ModuleNotFoundError)
async def dependency_error(request: Request, exc: ModuleNotFoundError):
    log.error("Missing server dependency: %s", exc.name)
    return JSONResponse(
        status_code=503,
        content={
            "detail": "A backend dependency is missing. Install backend/requirements.txt."
        },
    )


@app.get("/api/v1/health")
def health(db: Db):
    db.execute(text("SELECT 1"))
    db.execute(select(Product.id).limit(1))
    return {"status": "ok", "data_mode": settings().data_mode}


@app.post("/api/v1/search/interpret")
def interpret_query(body: InterpretRequest):
    return interpret(body.query)


@app.post("/api/v1/search/live")
def search_live(body: LiveSearchRequest, request: Request, db: Db):
    origin = request.headers.get("origin")
    if origin and origin != settings().frontend_origin:
        try:
            submitted, expected = urlparse(origin), urlparse(settings().frontend_origin)
        except ValueError:
            raise HTTPException(403, "Invalid request origin")
        dev_loopback = (
            settings().app_env == "development"
            and submitted.scheme == expected.scheme == "http"
            and submitted.hostname in ("localhost", "127.0.0.1", "::1")
            and expected.hostname in ("localhost", "127.0.0.1", "::1")
            and submitted.netloc in {f"localhost:{expected.port}", f"127.0.0.1:{expected.port}", f"[::1]:{expected.port}"}
            and not submitted.path and not submitted.query and not submitted.fragment
        )
        if not dev_loopback:
            raise HTTPException(403, "Cross-origin retailer checks are not allowed")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site retailer checks are not allowed")
    if settings().data_mode != "live":
        raise HTTPException(409, "Live search requires live data mode")
    return lookup(body.query, db)


@app.get("/api/v1/products/search", response_model=SearchOut)
def search_products(
    db: Db,
    q: str = Query("", max_length=500),
    category: Category | None = None,
    brand: str | None = Query(None, max_length=80),
    processor: str | None = Query(None, max_length=100),
    gpu: str | None = Query(None, max_length=100),
    ram_gb: int | None = Query(None, ge=1, le=2048),
    storage_gb: int | None = Query(None, ge=1, le=65536),
    display_inches: float | None = Query(None, gt=0, le=100),
    refresh_hz: int | None = Query(None, gt=0, le=1000),
    min_price: float | None = Query(None, ge=0, allow_inf_nan=False),
    max_price: float | None = Query(None, ge=0, allow_inf_nan=False),
    condition: Literal["new", "used", "refurbished"] | None = None,
    sort: Literal["price_asc", "price_desc"] = "price_asc",
    mode: Literal["all", "exact", "similar"] = "all",
    priority: Literal["specs", "price"] = "specs",
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=48),
):
    overrides = {k: v for k, v in locals().items() if k in interpret("").keys()}
    filters = {**interpret(q), **{k: v for k, v in overrides.items() if v is not None}}
    if (
        filters.get("min_price") is not None
        and filters.get("max_price") is not None
        and filters["min_price"] > filters["max_price"]
    ):
        raise HTTPException(422, "Minimum price cannot exceed maximum price")
    result = search(
        catalog(db, settings().data_mode == "demo", filters.get("category")),
        q,
        overrides,
        sort,
        page,
        page_size,
        priority,
        mode,
    )
    return {**result, "data_mode": settings().data_mode}


def get_product(product_id: str, db: Session) -> Product:
    product = db.get(Product, product_id)
    if not product or product.is_demo != (settings().data_mode == "demo"):
        raise HTTPException(404, "Product not found")
    return product


@app.get("/api/v1/products/{product_id}", response_model=ProductOut)
def product_detail(product_id: str, db: Db):
    return comparison_product(db, get_product(product_id, db))


@app.get("/api/v1/products/{product_id}/offers", response_model=list[OfferOut])
def offers(product_id: str, db: Db):
    return comparison_product(db, get_product(product_id, db))["offers"]


@app.get(
    "/api/v1/products/{product_id}/alternatives", response_model=list[RecommendationOut]
)
def alternatives(product_id: str, db: Db):
    product = comparison_product(db, get_product(product_id, db))
    reference = {
        **product["specs"],
        **{k: product[k] for k in ("category", "brand", "family", "condition")},
    }
    items = [
        item
        for p in catalog(db, product["is_demo"], product["category"])
        if p["id"] != product["id"] and listed_price(p) is not None
        if (item := recommendation(reference, p, listed_price(product)))
    ]
    return sorted(items, key=lambda x: (-x["score"], listed_price(x["product"])))[:8]


@app.get("/api/v1/products/{product_id}/price-history")
def price_history(product_id: str, db: Db):
    product = comparison_product(db, get_product(product_id, db))
    rows = db.execute(
        select(PriceObservation, Listing.retailer_id)
        .join(Listing)
        .where(
            Listing.product_id.in_(product.get("source_product_ids") or [product_id])
        )
        .order_by(PriceObservation.observed_at)
        .limit(1000)
    ).all()
    observations = [
        {
            "listing_id": row.listing_id,
            "retailer_id": retailer,
            "price": float(row.price),
            "currency": row.currency,
            "observed_at": row.observed_at,
        }
        for row, retailer in rows
    ]
    # Different stores observed at different times are not a price trend.
    sufficient = any(
        len({r["observed_at"] for r in observations if r["listing_id"] == listing_id})
        >= 2
        for listing_id in {r["listing_id"] for r in observations}
    )
    return {
        "observations": observations,
        "sufficient_history": sufficient,
        "message": (
            None
            if sufficient
            else "Price history needs observations from at least two different times."
        ),
    }


@app.get("/api/v1/sources")
def sources(db: Db):
    retailers = db.scalars(
        select(Retailer).where(Retailer.is_demo == (settings().data_mode == "demo"))
    ).all()
    jobs = db.scalars(
        select(ScrapingJob).order_by(ScrapingJob.started_at.desc()).limit(10)
    ).all()
    return {
        "data_mode": settings().data_mode,
        "sources": (
            [{"id": r.id, "name": r.name, "domain": r.domain, "is_demo": r.is_demo} for r in retailers]
            if settings().data_mode == "demo" else
            [{"id": s.id, "name": s.name, "domain": s.domain, "is_demo": False} for s in configured_sources()]
        ),
        "jobs": [
            {
                "source": j.source,
                "status": j.status,
                "finished_at": j.finished_at,
                "imported": j.imported,
            }
            for j in jobs
        ],
        "notice": (
            "Development fixtures are not live retailer integrations."
            if settings().data_mode == "demo"
            else "We check supported retailers after you submit a search."
        ),
    }


def admin(authorization: str | None = Header(None)):
    token = settings().admin_token
    if not token:
        raise HTTPException(503, "Administrative collection is disabled")
    if not secrets.compare_digest(
        (authorization or "").encode("utf-8"), f"Bearer {token}".encode("utf-8")
    ):
        raise HTTPException(401, "Invalid administrator token")


@app.post(
    "/api/v1/admin/scraping-jobs", response_model=JobOut, dependencies=[Depends(admin)]
)
def create_job(body: JobRequest, db: Db):
    if settings().app_env == "production":
        raise HTTPException(409, "Ahead-of-search collection is disabled; use shopper-triggered search")
    if settings().data_mode != "live":
        raise HTTPException(
            409, "Switch to live mode before collecting approved sources"
        )
    path = Path(settings().source_config)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[1] / path
    source = next(
        (s for s in load_sources(str(path)) if s.id == body.source and s.enabled), None
    )
    if source is None:
        raise HTTPException(404, "No enabled source with that identifier")
    if not job_lock.acquire(blocking=False):
        raise HTTPException(409, "Another collection job is running")
    try:
        return run_collection_job(source, db)
    finally:
        job_lock.release()


def run_collection_job(source, db: Session):
    previous = db.scalar(
        select(ScrapingJob)
        .where(ScrapingJob.source == source.id)
        .order_by(ScrapingJob.started_at.desc())
    )
    if previous:
        cooldown = timedelta(minutes=15) if previous.status == "failed" else timedelta(hours=6)
        remaining = (
            previous.started_at.replace(tzinfo=timezone.utc)
            + cooldown - datetime.now(timezone.utc)
        ).total_seconds()
        if remaining > 0:
            raise HTTPException(
                429, "Source collection cooldown is active",
                headers={"Retry-After": str(int(remaining) + 1)},
            )
    job = ScrapingJob(
        id=uuid.uuid4().hex,
        source=source.id,
        status="running",
        started_at=datetime.now(timezone.utc),
        errors=[],
    )
    db.add(job)
    db.commit()  # Persist the job before network access; DB failure releases the lock.
    try:
        listings, errors = ApprovedJsonLdAdapter(source).retrieve()
        retailer = db.get(Retailer, source.id)
        if retailer is None and listings:
            retailer = Retailer(
                id=source.id, name=source.name, domain=source.domain, is_demo=False
            )
            db.add(retailer)
            db.flush()
        for listing in listings:
            ingest(db, retailer, listing)
        job.imported = len(listings)
        job.errors = errors or ([] if listings else ["No product listings imported"])
        job.status = ("partial" if errors else "completed") if listings else "failed"
        db.commit()
    except Exception as exc:
        db.rollback()
        job = db.get(ScrapingJob, job.id)
        job.status = "failed"
        job.errors = [
            f"Collection failed ({type(exc).__name__}); check source configuration and server logs."
        ]
        log.error("Collection failed: %s", type(exc).__name__)
    job.finished_at = datetime.now(timezone.utc)
    db.commit()
    return job


@app.get(
    "/api/v1/admin/scraping-jobs/{job_id}",
    response_model=JobOut,
    dependencies=[Depends(admin)],
)
def job_status(job_id: str, db: Db):
    job = db.get(ScrapingJob, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job
