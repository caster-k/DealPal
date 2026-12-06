"""Read-only cross-category search/filter checks; no retailer lookup calls."""
import importlib.util
import json
from pathlib import Path
import re
import time
from datetime import datetime, timezone

import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("shopper", ROOT / "scripts/audit/run_shopper_checks.py")
shopper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shopper)
report = {"started_at": datetime.now(timezone.utc).isoformat(), "method": "Read-only HTTP against localhost:8088; no retailer crawl; current saved catalog, not fixture coverage.", "searches": [], "filters": [], "errors": []}

def save():
    (HERE / "read-only-categories.json").write_text(json.dumps(report, indent=2) + "\n")

with httpx.Client(base_url="http://127.0.0.1:8088", timeout=30, trust_env=False) as client:
    def search(params):
        time.sleep(0.25)
        response = client.get("/api/v1/products/search", params=params)
        response.raise_for_status()
        return response.json()

    for query, pattern, category in shopper.CASES:
        try:
            started = time.monotonic()
            data = search({"q": query})
            issues = []
            for product in data["results"]:
                if pattern and not re.search(pattern, product["title"], re.I):
                    issues.append("Wrong model: " + product["title"])
                if category and product["category"] != category:
                    issues.append("Wrong category: " + product["category"])
                if product["is_demo"]:
                    issues.append("Synthetic product returned")
            row = {"query": query, "total": data["total"], "alternatives": len(data["alternatives"]), "issues": issues, "elapsed_seconds": round(time.monotonic()-started, 3), "response": data}
            report["searches"].append(row)
            print(query, data["total"], issues, flush=True)
        except Exception as exc:
            report["errors"].append({"query": query, "error": repr(exc)})
        save()

    checks = [
        ("price_asc", {"category": "smartphone", "sort": "price_asc"}),
        ("price_desc", {"category": "smartphone", "sort": "price_desc"}),
        ("phone_budget_50000", {"category": "smartphone", "max_price": 50000}),
        ("phone_budget_80000", {"category": "smartphone", "max_price": 80000}),
        ("storage_512", {"q": "s25 ultra", "storage_gb": 512}),
    ]
    for label, params in checks:
        try:
            data = search(params)
            prices = [shopper.saved_price(p) for p in data["results"]]
            known = [p for p in prices if p is not None]
            passed = (known == sorted(known, reverse=label == "price_desc")) if label.startswith("price_") else (all(p is not None and p <= params["max_price"] for p in prices) if "max_price" in params else all(p["specs"]["storage_gb"] == 512 for p in data["results"]))
            report["filters"].append({"check": label, "passed": passed, "total": data["total"], "empty_result": not bool(data["results"]), "prices": prices, "response": data})
        except Exception as exc:
            report["errors"].append({"check": label, "error": repr(exc)})
        save()

report["completed_at"] = datetime.now(timezone.utc).isoformat()
report["summary"] = {"queries": len(report["searches"]), "with_matches": sum(r["total"] > 0 for r in report["searches"]), "issues": sum(len(r["issues"]) for r in report["searches"]), "filters_passed": sum(c["passed"] for c in report["filters"]), "filters_with_nonempty_results": sum(not c["empty_result"] for c in report["filters"]), "errors": len(report["errors"])}
save()
print(json.dumps(report["summary"]), flush=True)
raise SystemExit(bool(report["errors"] or report["summary"]["issues"] or report["summary"]["filters_passed"] != 5))
