"""Replay everyday shopper queries through the real API and save full evidence.

Default: read-only HTTP against the deployed application.
--snapshot-replay: real API code with saved retailer observations in an isolated
SQLite test database; no synthetic records, HTTP response mocks, or live-price claim.
"""

import argparse
import asyncio
from collections import Counter
from contextlib import ExitStack
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

# Patterns check requested model identities independently of the app's matcher.
CASES = [
    ("s25", r"Galaxy S25(?! Ultra)", "smartphone"),
    ("s25 ultra", r"Galaxy S25 Ultra", "smartphone"),
    ("samsung s25 ultra 12gb ram 256gb", r"Galaxy S25 Ultra", "smartphone"),
    ("samsung s25 ultra 512gb", r"Galaxy S25 Ultra", "smartphone"),
    ("Samsung Galaxy A56", r"Galaxy A56", "smartphone"),
    ("a56", r"Galaxy A56", "smartphone"),
    ("samsung a56 8/256", r"Galaxy A56", "smartphone"),
    ("samsung galaxy a56 price in nepal", r"Galaxy A56", "smartphone"),
    ("samung a56", r"Galaxy A56", "smartphone"),
    ("best samsung phone under 80000", None, "smartphone"),
    ("phones under 50000", None, "smartphone"),
    ("OnePlus 13", r"OnePlus 13\b", "smartphone"),
    ("OnePlus 12", r"OnePlus 12\b", "smartphone"),
    ("iPhone 16 Pro Max", r"iPhone 16 Pro Max", "smartphone"),
    ("Redmi Note 14", r"Redmi Note 14", "smartphone"),
    ("Lenovo LOQ", r"Lenovo LOQ", "laptop"),
    ("lenovo loq 16gb ram 512gb ssd", r"Lenovo LOQ", "laptop"),
    ("gaming laptop under 150000", None, "laptop"),
    ("laptop 16gb ram", None, "laptop"),
    ("cheap laptop", None, "laptop"),
    ("ASUS TUF A15", r"ASUS TUF A15", "laptop"),
    ("MacBook Air M3", r"MacBook Air M3", "laptop"),
    ("iPad", r"iPad", "tablet"),
    ("iPad A16", r"iPad A16", "tablet"),
    ("ipad cover", None, "accessory"),
    ("Samsung A56 screen protector", r"A56", "accessory"),
    ("wireless earbuds", None, "headphones"),
    ("AirPods Pro 2", r"AirPods Pro 2", "headphones"),
    ("power bank 20000mah", None, "power_bank"),
    ("bluetooth speaker", None, None),
]


def saved_price(product):
    values = [o["price"] for o in product["offers"]
              if o["price"] is not None and o["currency"] == "NPR"
              and o["availability"] != "out_of_stock"]
    return min(values) if values else None


async def audit(client, report):
    async def get(path, params=None):
        if not report["snapshot_replay"]:
            await asyncio.sleep(0.2)
        response = await client.get(path, params=params)
        response.raise_for_status()
        return response.json()

    report["health"] = await get("/api/v1/health")
    report["sources"] = await get("/api/v1/sources")
    details = {}
    for query, pattern, category in CASES:
        data = await get("/api/v1/products/search", {"q": query})
        issues = []
        for product in data["results"]:
            if pattern and not re.search(pattern, product["title"], re.I):
                issues.append("Wrong model: " + product["title"])
            if category and product["category"] != category:
                issues.append("Wrong category: " + product["category"])
            if saved_price(product) is None:
                if product["offers"] and all(o["availability"] == "out_of_stock" for o in product["offers"]):
                    issues.append("All saved offers are marked out of stock: " + product["title"])
                else:
                    issues.append("No resolved NPR price: " + product["title"])
            if product["is_demo"]:
                issues.append("Synthetic product returned")
            if product["id"] not in details:
                details[product["id"]] = {
                    suffix or "detail": await get("/api/v1/products/" + product["id"] + suffix)
                    for suffix in ("", "/offers", "/alternatives", "/price-history")
                }
            if details[product["id"]]["/offers"] != product["offers"]:
                issues.append("Search/detail offer mismatch")
        row = {"query": query, "result_count": data["total"],
               "alternative_count": len(data["alternatives"]), "issues": issues,
               "response": data}
        report["searches"].append(row)
        print(f"{query}: {data['total']} matches, {len(data['alternatives'])} alternatives"
              + ("; " + "; ".join(issues) if issues else ""), flush=True)
    report["product_details"] = details
    checks = []
    for direction in ("price_asc", "price_desc"):
        data = await get("/api/v1/products/search", {"category": "smartphone", "sort": direction})
        prices = [saved_price(p) for p in data["results"] if saved_price(p) is not None]
        checks.append({"check": direction, "passed": prices == sorted(prices, reverse=direction == "price_desc"), "prices": prices})
    for budget in (50000, 80000):
        data = await get("/api/v1/products/search", {"category": "smartphone", "max_price": budget})
        prices = [saved_price(p) for p in data["results"]]
        checks.append({"check": f"Phone budget NPR {budget}", "passed": all(p is not None and p <= budget for p in prices), "count": data["total"], "prices": prices})
    data = await get("/api/v1/products/search", {"q": "s25 ultra", "storage_gb": 512})
    checks.append({"check": "512GB filter excludes 256GB offers", "passed": all(p["specs"]["storage_gb"] == 512 for p in data["results"]), "count": data["total"]})
    report["filter_checks"] = checks


def acceptance_failures(report):
    failures = []
    required = {
        "a56", "s25 ultra", "Lenovo LOQ", "samsung galaxy a56 price in nepal",
        "samung a56", "best samsung phone under 80000", "cheap laptop",
        "lenovo loq 16gb ram 512gb ssd",
    }
    found = {row["query"]: row for row in report["searches"]}
    for query in sorted(required):
        if query not in found or not found[query]["result_count"]:
            failures.append(f"Required catalog query has no match: {query}")
    for row in report["searches"]:
        failures.extend(f"{row['query']}: {issue}" for issue in row["issues"]
                        if issue.startswith(("Wrong", "Synthetic", "Search/detail")))
    failures.extend(check["check"] for check in report.get("filter_checks", []) if not check["passed"])
    if len(report.get("filter_checks", [])) != 5:
        failures.append("Filter checks did not complete")
    return failures


def write_report(output, report):
    output.mkdir(parents=True, exist_ok=True)
    rows = report["searches"]
    report["summary"] = {
        "queries_completed": len(rows),
        "queries_with_matches": sum(r["result_count"] > 0 for r in rows),
        "queries_without_matches": sum(r["result_count"] == 0 for r in rows),
        "queries_with_alternatives": sum(r["alternative_count"] > 0 for r in rows),
        "queries_with_issues": sum(bool(r["issues"]) for r in rows),
        "offer_freshness_occurrences": dict(Counter(
            o["freshness"] for r in rows for p in r["response"]["results"] for o in p["offers"]
        )),
    }
    (output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    lines = ["# Everyday shopper search check", "", report["method"], "",
             "Run: " + report["checked_at"], "",
             "These checks do not establish current retailer prices or browser usability.", ""]
    if report.get("error"):
        lines += ["Blocked: " + report["error"], ""]
    if "acceptance_failures" in report:
        lines += ["Strict search regression gate: " + (
            "FAIL — " + "; ".join(report["acceptance_failures"])
            if report["acceptance_failures"] else "PASS"
        ), ""]
    lines += ["Summary: `" + json.dumps(report["summary"]) + "`", "",
              "| Search | Matches | Alternatives | Returned product / issue |",
              "| --- | ---: | ---: | --- |"]
    for row in rows:
        titles = "; ".join(p["title"] for p in row["response"]["results"]) or "No matches"
        if row["issues"]:
            titles += "; **" + "; ".join(row["issues"]) + "**"
        lines.append(f"| {row['query']} | {row['result_count']} | {row['alternative_count']} | {titles.replace('|', '/')} |")
    lines += ["", "## Filter checks", ""]
    for check in report.get("filter_checks", []):
        lines.append(f"- {check['check']}: {'PASS' if check['passed'] else 'FAIL'}; {json.dumps(check)}")
    lines += ["", "Full responses, source timestamps and detail/offer/history results: [results.json](results.json).", ""]
    (output / "README.md").write_text("\n".join(lines))
    print(json.dumps(report["summary"], indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--snapshot-replay", action="store_true")
    parser.add_argument("--strict", action="store_true",
                        help="Fail on known shopper regressions; requires the A56/S25 Ultra/LOQ catalog controls")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = {"checked_at": datetime.now(timezone.utc).isoformat(),
              "snapshot_replay": args.snapshot_replay, "searches": [],
              "method": "Network HTTP against the running application; no writes or collector calls."}
    loop = asyncio.new_event_loop()
    # Keep worker-thread completions progressing in restricted environments.
    def tick():
        loop.call_later(0.01, tick)
    tick()
    try:
        with ExitStack() as stack:
            transport = None
            if args.snapshot_replay:
                from sqlalchemy import create_engine
                from sqlalchemy.orm import Session
                from sqlalchemy.pool import StaticPool
                from app.config import settings
                from app.db import Base, get_db
                from app.import_snapshots import import_snapshots, SNAPSHOTS
                from app.main import app

                report["method"] = "Actual FastAPI routes/search/ingestion with isolated in-memory SQLite and saved retailer observations. No response mocks or synthetic seed data. Not a running-site, browser, PostgreSQL, or fresh-retailer test."
                engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
                stack.callback(engine.dispose)
                Base.metadata.create_all(engine)
                db = stack.enter_context(Session(engine, expire_on_commit=False))
                report["imported_snapshot_records"] = len(import_snapshots(db))
                report["snapshot_observation_times"] = sorted({r["listing"]["checked_at"] for r in json.loads(SNAPSHOTS.read_text())["records"]})
                original_mode = settings().data_mode
                stack.callback(setattr, settings(), "data_mode", original_mode)
                settings().data_mode = "live"
                app.dependency_overrides[get_db] = lambda: db
                stack.callback(app.dependency_overrides.pop, get_db)
                transport = httpx.ASGITransport(app=app)

            async def run():
                async with httpx.AsyncClient(base_url=args.base_url, transport=transport, timeout=20, trust_env=False) as client:
                    await audit(client, report)
            loop.run_until_complete(run())
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        print(report["error"], flush=True)
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.run_until_complete(loop.shutdown_default_executor())
        loop.close()
    if args.strict:
        report["acceptance_failures"] = acceptance_failures(report)
    write_report(args.output, report)
    return 2 if report.get("error") else int(bool(report.get("acceptance_failures")))


if __name__ == "__main__":
    raise SystemExit(main())
