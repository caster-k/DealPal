"""Networked acceptance check. Cached snapshots can NEVER satisfy this gate."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import httpx

from app.product_types import product_category



def check_search(data: dict, category: str | None, require_live: bool) -> list[str]:
    failures = []
    if data.get("data_mode") != "live":
        failures.append("API is not in live mode")
    products = data["results"] + [a["product"] for a in data["alternatives"]]
    if any(
        p["is_demo"] or (category is not None and (product_category(p["title"]) or p["category"]) != category)
        for p in products
    ):
        failures.append("Demo data or wrong product category in results")
    live_offers = [
        o
        for p in data["results"]
        for o in p["offers"]
        if not o["is_demo"]
        and o["quality"] in ("incomplete", "verified_configuration")
        and o["freshness"] == "recent"
        and o["price"] is not None
        and o["currency"] == "NPR"
    ]
    if require_live and not live_offers:
        failures.append(
            "No recent retailer-fetched NPR price; snapshots do not qualify"
        )
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--query", action="append", required=True, help="Only explicitly supplied shopper queries are checked")
    parser.add_argument("--output", default="/tmp/dealpal-live-verification.json")
    args = parser.parse_args()
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "base_url": args.base_url,
        "method": "Network HTTP to running API; retailer provenance required",
        "failures": [],
        "searches": [],
    }
    try:
        with httpx.Client(
            base_url=args.base_url, timeout=60, trust_env=False
        ) as client:
            response = client.get("/api/v1/health")
            response.raise_for_status()
            report["health"] = response.json()
            report["lookups"] = []
            for query in args.query:
                lookup = client.post("/api/v1/search/live", json={"query": query})
                lookup.raise_for_status()
                report["lookups"].append(lookup.json())
                response = client.get("/api/v1/products/search", params={"q": query})
                response.raise_for_status()
                data = response.json()
                failures = check_search(data, data["interpreted"].get("category"), True)
                report["failures"].extend(f"{query}: {f}" for f in failures)
                report["searches"].append(
                    {
                        "query": query,
                        "total": data["total"],
                        "results": data["results"],
                        "alternative_count": len(data["alternatives"]),
                        "failures": failures,
                    }
                )
                for product in data["results"][:2]:
                    for suffix in ("", "/offers", "/alternatives", "/price-history"):
                        client.get(
                            "/api/v1/products/" + product["id"] + suffix
                        ).raise_for_status()
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        report["failures"].append(
            f"Live verification could not finish: {type(exc).__name__}"
        )
    report["passed"] = not report["failures"]
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "failures": report["failures"],
                "report": args.output,
            },
            indent=2,
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
