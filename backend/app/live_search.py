"""Bounded, shopper-triggered lookup. Importing this module never starts a crawl."""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from queue import SimpleQueue
import threading
import time
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.ingestion import ingest
from app.models import Listing, Product, ProductSpecification, Retailer, ScrapingJob
from app.scrapers import ApprovedJsonLdAdapter, load_sources
from app.understanding import classify, interpret, title_matches
from app.urls import canonical_listing_url

state_lock = threading.Lock()
# Cross-source complete identities can share one Product row. Serialize only
# the short ingestion transaction, while retailer HTTP remains concurrent.
ingestion_lock = threading.Lock()
domain_locks: dict[str, threading.Lock] = {}
cache: OrderedDict[str, tuple[float, dict]] = OrderedDict()
last_attempt: dict[str, float] = {}
next_allowed: dict[str, float] = {}
MAX_CACHE = 128


def configured_sources():
    path = Path(settings().source_config)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[1] / path
    return load_sources(str(path))


def known_product_urls(query, db, sources):
    """Bounded URL hints from real observations; never reuse their prices."""
    requirements = interpret(query)
    if not (requirements.get("brand") or requirements.get("family")
            or requirements.get("model_number") or requirements["title_terms"]):
        return {}
    statement = (select(Listing, Product, ProductSpecification.values)
                 .join(Product, Product.id == Listing.product_id)
                 .join(ProductSpecification, ProductSpecification.product_id == Product.id)
                 .where(Product.is_demo.is_(False), Listing.retailer_id.in_([s.id for s in sources]),
                        Listing.quality.notin_(["superseded", "web_snapshot"]))
                 .order_by(Listing.checked_at.desc(), Listing.id).limit(1000))
    if requirements.get("category"):
        statement = statement.where(Product.category == requirements["category"])
    hints = {}
    for listing, product, specs in db.execute(statement):
        urls = hints.setdefault(listing.retailer_id, [])
        if len(urls) >= 3 or listing.source_url in urls:
            continue
        candidate = {"title": listing.title, "category": product.category, "brand": product.brand,
                     "family": product.family, "model_number": product.model_number,
                     "condition": product.condition, "specs": specs}
        if requirements.get("family") and not product.family:
            inferred_family = interpret(listing.title, shopper=False).get("family")
            if not inferred_family:
                continue
            candidate["family"] = inferred_family
        if (title_matches(requirements["title_terms"], listing.title)
                and classify(requirements, candidate)[0] != "incompatible"
                and all(requirements.get(k) is None or specs.get(k) is not None
                        for k in ("processor", "gpu", "ram_gb", "storage_gb"))):
            urls.append(listing.source_url)
    return hints


def fetch_source(source, query, *, known_urls=(), on_listing=None):
    adapter = ApprovedJsonLdAdapter(source)
    published = []

    def publish(listing):
        published.append(listing)
        if on_listing is not None:
            on_listing(listing)

    try:
        listings, errors = adapter.retrieve(query=query, include_related=True,
                                           known_urls=known_urls, on_listing=publish)
        return listings, [json.dumps(d) for d in adapter.diagnostics if d["code"] != "discovery_page"] if errors else [], adapter.next_allowed_at
    except Exception as exc:
        # Never expose resolver addresses, internal paths or credentials to shoppers.
        return published, [json.dumps(d) for d in adapter.diagnostics] + [json.dumps({"stage": "lookup", "code": type(exc).__name__})], adapter.next_allowed_at


def timed_fetch_source(source, query, **options):
    started = datetime.now(timezone.utc)
    result = fetch_source(source, query, **options)
    with state_lock:
        next_allowed[source.domain] = max(result[2], next_allowed.get(source.domain, 0))
        last_attempt[source.domain] = time.monotonic()
    return result, started, datetime.now(timezone.utc)


def failure_message(errors):
    codes = set()
    for error in errors:
        try:
            detail = json.loads(error)
            codes.add(detail.get("code"))
            if detail.get("http_status") in (401, 403, 429, 500, 502, 503, 504):
                codes.add("access_unavailable")
        except (ValueError, TypeError):
            pass
    if codes and codes <= {"robots_denied", "invalid_robots"}:
        return "This retailer could not be checked under its robots rules."
    if codes & {"gaierror", "ConnectError", "ConnectTimeout", "ReadTimeout"}:
        return "A network connection failed. Check your connection and retry the retailer check."
    if codes & {"timeout", "time_budget", "retry_after", "access_unavailable"}:
        return "Retailer access or response time prevented a complete check. Try again later."
    if codes - {"no_supported_matches", "no_candidates", "model_mismatch", "specification_mismatch", "discovery_page", "unsupported_page_type"}:
        return "Some retailer page formats or configurations could not be read reliably. No matching price was verified."
    return "No matching listing found in the accessible pages checked. Coverage is limited."


def lookup(query: str, db: Session) -> dict:
    sources = configured_sources()
    profile = json.dumps([asdict(source) for source in sources], sort_keys=True)
    key = hashlib.sha256(("coverage-v6-progressive-pages:" + profile + " ".join(query.casefold().split())).encode()).hexdigest()
    reserved = {}
    try:
        now = time.monotonic()
        lookup_id = uuid.uuid4().hex
        statuses, selected = [], []
        # Reserve domains atomically, but never hold the state lock across HTTP or SQL.
        with state_lock:
            for source in sources:
                source_key = key + ":" + source.id
                lock = domain_locks.setdefault(source.domain, threading.Lock())
                allowed_at = max(last_attempt.get(source.domain, -1000) + 1, next_allowed.get(source.domain, 0))
                if not source.enabled:
                    statuses.append({"id": source.id, "name": source.name, "status": "disabled", "imported": 0,
                                     "message": "This retailer is not enabled for collection."})
                elif source_key in cache and cache[source_key][0] > now:
                    cache.move_to_end(source_key)
                    statuses.append({**cache[source_key][1], "cache_hit": True})
                elif now < allowed_at or not lock.acquire(blocking=False):
                    statuses.append({"id": source.id, "name": source.name, "status": "cooldown", "imported": 0,
                                     "retry_after_seconds": max(1, math.ceil(allowed_at - now)),
                                     "message": "Retailer check in progress or cooldown; please try again later."})
                else:
                    reserved[source.domain] = lock
                    selected.append(source)
                    last_attempt[source.domain] = now
        if selected:
            hints = known_product_urls(query, db, selected)
            events = SimpleQueue()
            published = {source.id: set() for source in selected}

            def import_listings(source, listings):
                retailer = None
                for listing in listings:
                    identity = (canonical_listing_url(str(listing.source_url)), listing.source_variant)
                    if identity in published[source.id]:
                        continue
                    if retailer is None:
                        retailer = db.get(Retailer, source.id)
                        if retailer is None:
                            retailer = Retailer(id=source.id, name=source.name, domain=source.domain, is_demo=False)
                            db.add(retailer)
                            db.flush()
                    ingest(db, retailer, listing)
                    published[source.id].add(identity)

            # Each retailer owns one HTTP worker, like independent browser tabs.
            # Workers publish validated pages to one DB consumer immediately;
            # the request's SQLAlchemy session never crosses thread boundaries.
            with ThreadPoolExecutor(max_workers=min(settings().live_search_workers, len(selected))) as pool:
                for source in selected:
                    future = pool.submit(timed_fetch_source, source, query,
                                         known_urls=hints.get(source.id, ()),
                                         on_listing=lambda listing, s=source: events.put(("listing", s, listing)))
                    future.add_done_callback(lambda done, s=source: events.put(("done", s, done)))
                remaining = len(selected)
                while remaining:
                    event, source, payload = events.get()
                    if event == "listing":
                        with ingestion_lock:
                            try:
                                import_listings(source, [payload])
                                db.commit()
                            except Exception:
                                db.rollback()
                                raise
                        continue
                    remaining -= 1
                    future = payload
                    (listings, errors, allowed_at), started, finished = future.result()
                    with state_lock:
                        next_allowed[source.domain] = max(allowed_at, next_allowed.get(source.domain, 0))
                    errors = [json.dumps({**json.loads(error), "lookup_id": lookup_id}) for error in errors]
                    with ingestion_lock:
                        try:
                            job_id = uuid.uuid5(uuid.UUID(lookup_id), source.id).hex
                            import_listings(source, listings)
                            status = ("partial" if errors else "completed") if listings else "unavailable"
                            db.add(ScrapingJob(
                                id=job_id, source=source.id, status=status,
                                started_at=started, finished_at=finished,
                                imported=len(listings), errors=errors,
                            ))
                            db.commit()
                        except Exception:
                            db.rollback()
                            raise
                    source_status = {"id": source.id, "name": source.name, "status": status,
                                     "cache_hit": False,
                                     "job_id": job_id,
                                     "started_at": started.isoformat(),
                                     "finished_at": finished.isoformat(),
                                     "duration_ms": round((finished - started).total_seconds() * 1000),
                                     "verified_prices": sum(listing.price is not None for listing in listings),
                                     "imported": len(listings), "message": (
                                         "Some pages could not be checked." if listings and errors else
                                         "Prices checked; review matching and alternative configurations." if any(listing.price is not None for listing in listings) else
                                         "Listings checked, but no current price could be verified." if listings else
                                         failure_message(errors)
                                     )}
                    statuses.append(source_status)
                    source_key = key + ":" + source.id
                    # A successful store no longer caches other stores' failures.
                    with state_lock:
                        transient = any(json.loads(error).get("code") in {
                            "gaierror", "ConnectError", "ConnectTimeout", "ReadTimeout", "timeout",
                        } for error in errors)
                        if transient and not listings:
                            cache.pop(source_key, None)
                        else:
                            cache[source_key] = (time.monotonic() + (300 if status == "completed" else 30), source_status)
                            cache.move_to_end(source_key)
                        while len(cache) > MAX_CACHE:
                            cache.popitem(last=False)
                        last_attempt[source.domain] = time.monotonic()
                        next_allowed[source.domain] = max(allowed_at, next_allowed.get(source.domain, 0))
                        reserved.pop(source.domain).release()
        order = {source.id: index for index, source in enumerate(sources)}
        statuses.sort(key=lambda status: order[status["id"]])
        result = {"status": "completed", "cache_hit": bool(statuses) and all(s.get("cache_hit") for s in statuses),
                  "lookup_id": lookup_id, "sources": statuses,
                  "message": "Retailer checks finished. Availability and coverage vary by source."}
        return result
    finally:
        with state_lock:
            for domain, lock in reserved.items():
                last_attempt[domain] = time.monotonic()
                lock.release()
