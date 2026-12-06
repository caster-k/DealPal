"""Exercise the deployed proxy, React deep links, assets, API and admin isolation."""

import argparse
import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from urllib.parse import urlencode

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--url", default="http://127.0.0.1:8080")
parser.add_argument(
    "--query", action="append", help="Search to verify; repeat for multiple queries"
)
parser.add_argument(
    "--require-catalog",
    action="store_true",
    help="Require matches in an existing catalog; never fetches retailer data",
)
parser.add_argument(
    "--verify-comparisons",
    action="store_true",
    help="Verify multi-retailer comparisons and alternative eligibility",
)
parser.add_argument("--require-empty", action="store_true", help="Assert a fresh deployment has no preloaded products")
args = parser.parse_args()
base = args.url.rstrip("/")
checks = []


def read(path):
    time.sleep(0.15)  # Stay below the public proxy's 10 requests/second limit.
    with urlopen(base + path, timeout=20) as response:
        body = response.read().decode()
        checks.append({"path": path, "status": response.status})
        return body, response.headers


try:
    for path in ("/", "/search", "/compare", "/methodology"):
        html, headers = read(path)
        assert '<div id="root">' in html, f"{path}: React app missing"
        assert headers.get("X-Content-Type-Options") == "nosniff"
        assert headers.get("Content-Security-Policy"), "CSP missing"
    assets = re.findall(r'(?:src|href)="(/assets/[^\"]+)"', html)
    assert assets, "Built frontend assets missing"
    for asset in assets:
        read(asset)
    body, _ = read("/api/v1/health")
    assert json.loads(body) == {"status": "ok", "data_mode": "live"}
    body, _ = read("/api/v1/sources")
    expected_sources = {s["id"] for s in json.loads(
        (Path(__file__).resolve().parents[1] / "docs/sources.json").read_text()
    )}
    actual_sources = {s["id"] for s in json.loads(body)["sources"]}
    assert actual_sources == expected_sources, f"Configured retailer IDs differ: {actual_sources ^ expected_sources}"
    for query in args.query or [""]:
        body, _ = read("/api/v1/products/search?" + urlencode({"q": query}))
        result = json.loads(body)
        assert result["data_mode"] == "live"
        if args.require_empty:
            assert result["total"] == 0, "Fresh deployment contains unexpected product data"
        if args.require_catalog:
            assert result["total"] > 0, f"No catalog matches for {query}"
            for product in result["results"]:
                assert not product["is_demo"], "Demo data in real catalog"
                for field in ("category", "brand", "family"):
                    if result["interpreted"].get(field):
                        if field == "family" and result["interpreted"][field] in ("LOQ", "VICTUS"):
                            assert re.fullmatch(result["interpreted"][field] + r"(?: \d{1,2})?", product[field])
                            continue
                        assert (
                            product[field] == result["interpreted"][field]
                        ), f"Wrong {field}"
                for field in ("ram_gb", "storage_gb"):
                    if result["interpreted"].get(field):
                        assert (
                            product["specs"].get(field) == result["interpreted"][field]
                        ), f"Wrong {field}"
        checks[-1].update(
            query=query,
            count=result["total"],
            interpreted=result["interpreted"],
            products=[
                {
                    "title": p["title"],
                    "category": p["category"],
                    "ram_gb": p["specs"].get("ram_gb"),
                    "storage_gb": p["specs"].get("storage_gb"),
                    "offers": p["offers"],
                }
                for p in result["results"]
            ],
        )

    if args.verify_comparisons:
        for query, family, count in [
            ("s25 ultra 12gb ram 256gb", "GALAXY S25 ULTRA", 4),
            ("s25", "GALAXY S25", 2),
            ("a56", "GALAXY A56", 2),
        ]:
            body, _ = read("/api/v1/products/search?" + urlencode({"q": query}))
            result = json.loads(body)
            assert result["total"] == 1, (query, result["total"])
            product = result["results"][0]
            assert product["family"] == family
            assert len(product["offers"]) >= count
            assert len({o["source_url"] for o in product["offers"]}) == len(
                product["offers"]
            )
            assert all(
                o["source_url"].startswith("https://") for o in product["offers"]
            )
            checks[-1].update(
                query=query, product=product, alternatives=result["alternatives"]
            )
            for source_id in product["source_product_ids"]:
                detail, _ = read("/api/v1/products/" + source_id)
                offers, _ = read("/api/v1/products/" + source_id + "/offers")
                assert json.loads(detail)["offers"] == product["offers"]
                assert json.loads(offers) == product["offers"]
            history, _ = read("/api/v1/products/" + product["id"] + "/price-history")
            assert len(json.loads(history)["observations"]) >= count
            alternatives, _ = read(
                "/api/v1/products/" + product["id"] + "/alternatives"
            )
            if family.startswith("GALAXY S25"):
                assert all(
                    a["product"]["family"] != "GALAXY A56"
                    for a in result["alternatives"] + json.loads(alternatives)
                )
            if family == "GALAXY S25 ULTRA":
                assert any(
                    a["product"]["family"] == "ONEPLUS 13"
                    for a in result["alternatives"]
                )
        for query in ("s25 ultra 8gb ram 256gb", "s25 ultra 12gb ram 512gb"):
            body, _ = read("/api/v1/products/search?" + urlencode({"q": query}))
            assert json.loads(body)["total"] == 0, "Wrong memory variant returned"
    try:
        read("/api/v1/admin/scraping-jobs/test")
        raise AssertionError("Public admin route is exposed")
    except HTTPError as exc:
        assert exc.code == 404
    print(
        json.dumps(
            {
                "passed": True,
                "checks": checks,
                "note": "Infrastructure smoke test only; run app.verify_live for real product collection.",
            },
            indent=2,
        )
    )
except (AssertionError, HTTPError, URLError, ValueError) as exc:
    print(
        json.dumps({"passed": False, "checks": checks, "failure": str(exc)}, indent=2)
    )
    raise SystemExit(1)
