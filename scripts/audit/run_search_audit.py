"""Read-only, paced HTTP audit of 400 real product queries and their alternatives.

Does not seed data, use mocks, call retailer collectors, or equate HTTP 200 with
product coverage. Outputs full responses plus CSV and Markdown summaries.
"""

import argparse
import csv
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen


def chip(value):
    value = re.sub(r"\(\s*\d+(?:\.\d+)?\s*nm\s*\)", "", str(value), flags=re.I)
    value = re.sub(
        r"\b(?:qualcomm|for galaxy|mobile platform)\b", "", value, flags=re.I
    )
    return re.sub(r"[^a-z0-9]", "", value.lower())


def price(product):
    prices = [
        o["price"]
        for o in product["offers"]
        if o["currency"] == "NPR"
        and o["price"] is not None
        and o["availability"] != "out_of_stock"
    ]
    return min(prices) if prices else None


def product_issues(product, case):
    issues = []
    if product["is_demo"]:
        issues.append("demo_product_in_real_results")
    if product["category"] != case["expected_category"]:
        issues.append("wrong_product_category")
    if case.get("expected_connection"):
        connection = str(product["specs"].get("connection") or "").lower()
        if connection and (
            (
                case["expected_connection"] == "wired"
                and re.search(r"wireless|bluetooth|tws", connection)
            )
            or (
                case["expected_connection"] == "wireless"
                and connection in ("wired", "3.5mm", "usb-c")
            )
        ):
            issues.append("wrong_audio_connection")
    if "conflict" in str(product["specs"].get("compatible_with") or "").lower():
        issues.append("retailer_compatibility_conflict")
    if any("WARNING:" in (o.get("source_note") or "") for o in product["offers"]):
        issues.append("retailer_specification_conflict_flagged")
    urls = [o["source_url"] for o in product["offers"]]
    if len(set(urls)) != len(urls):
        issues.append("duplicate_offer_url")
    if any(urlsplit(url).scheme not in ("https", "http") for url in urls):
        issues.append("invalid_offer_url")
    if any(o["price"] is not None and o["price"] <= 0 for o in product["offers"]):
        issues.append("nonpositive_price")
    return issues


def identity_issues(product, case):
    # Independent of the app's substring matcher. Model numbers must occur as
    # complete title tokens: query 12 must not match a storage value of 512GB.
    ignored = set(
        "smartphone smartphones phone phones tablet tablets laptop laptops notebook earphone earphones earbud earbuds headphone headphones wired wireless power bank powerbank fan fans accessory accessories".split()
    )
    requested = set(re.findall(r"[a-z0-9]+", case["query"].lower())) - ignored
    actual = set(re.findall(r"[a-z0-9]+", product["title"].lower()))
    missing = sorted(requested - actual)
    return ["model_title_needs_review: " + ", ".join(missing)] if missing else []


def alternative_issues(item, base, case, filters=None):
    product = item["product"]
    issues = product_issues(product, case)
    if not item.get("reasons"):
        issues.append("missing_recommendation_explanation")
    if not base:
        issues.append("no_reference_product_to_verify_alternative")
        return issues
    if product["id"] == base["id"]:
        issues.append("reference_returned_as_its_own_alternative")
    specs, reference = product["specs"], base["specs"]
    if filters:
        reference = {**reference, **{k: v for k, v in filters.items() if v is not None}}
    if case["expected_category"] in ("smartphone", "tablet"):
        required = ("processor", "ram_gb", "storage_gb", "display_inches")
        if any(specs.get(k) is None or reference.get(k) is None for k in required):
            issues.append("insufficient_handset_evidence")
        else:
            if chip(specs["processor"]) != chip(reference["processor"]):
                issues.append("different_processor_family")
            if any(specs[k] < reference[k] for k in ("ram_gb", "storage_gb")):
                issues.append("lower_memory_than_reference")
            if abs(specs["display_inches"] - reference["display_inches"]) > 0.6:
                issues.append("screen_size_outside_comparison_range")
        if price(base) is None or price(product) is None:
            issues.append("missing_comparable_price")
        elif not 0.65 <= price(product) / price(base) <= 1.5:
            issues.append("price_outside_comparison_range")
    if case["expected_category"] == "accessory":
        for key in ("accessory_type", "compatible_with"):
            if not reference.get(key) or specs.get(key) != reference[key]:
                issues.append("unproven_accessory_" + key)
    if filters:
        for key in ("ram_gb", "storage_gb", "refresh_hz"):
            if filters.get(key) is not None and (
                specs.get(key) is None or specs[key] < filters[key]
            ):
                issues.append("violates_requested_" + key)
        p = price(product)
        if filters.get("max_price") is not None and (
            p is None or p > filters["max_price"]
        ):
            issues.append("violates_budget")
    return sorted(set(issues))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument(
        "--cases", type=Path, default=Path(__file__).with_name("cases.json")
    )
    parser.add_argument("--output", type=Path, default=Path("docs/search-audit"))
    args = parser.parse_args()
    corpus = json.loads(args.cases.read_text())
    cases = corpus["cases"]
    assert len(cases) == 400 and len({c["query"].casefold() for c in cases}) == 400
    assert set(Counter(c["group"] for c in cases).values()) == {50}
    args.output.mkdir(parents=True, exist_ok=True)
    requests = []

    def get(path):
        time.sleep(0.18)  # Below Nginx's 10r/s policy; no concurrent bursts.
        start = time.monotonic()
        try:
            with urlopen(args.base_url.rstrip("/") + path, timeout=20) as response:
                payload = json.loads(response.read())
                requests.append(
                    {
                        "path": path,
                        "status": response.status,
                        "ms": round((time.monotonic() - start) * 1000, 2),
                    }
                )
                return payload
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            requests.append(
                {
                    "path": path,
                    "status": getattr(exc, "code", None),
                    "error": str(exc),
                    "ms": round((time.monotonic() - start) * 1000, 2),
                }
            )
            raise

    health = get("/api/v1/health")
    assert health == {"status": "ok", "data_mode": "live"}, health
    catalog = get("/api/v1/products/search?page_size=48")
    supported = {
        "smartphone",
        "tablet",
        "laptop",
        "headphones",
        "power_bank",
        "accessory",
    }
    rows = []
    for i, case in enumerate(cases, 1):
        row = {
            **case,
            "findings": [],
            "alternative_findings": [],
            "detail_checks": [],
            "http_ok": False,
        }
        try:
            data = get(
                "/api/v1/products/search?"
                + urlencode({"q": case["query"], "page_size": 48})
            )
            row["http_ok"] = True
            row["response"] = data
            assert data["data_mode"] == "live"
            if case["expected_category"] not in supported:
                row["findings"].append("unsupported_category")
            elif data["interpreted"].get("category") != case["expected_category"]:
                row["findings"].append("query_category_not_recognized")
            if not data["results"]:
                row["findings"].append("no_matching_products")
            for product in data["results"]:
                row["findings"].extend(product_issues(product, case))
                row["findings"].extend(identity_issues(product, case))
                if not any(o["price"] is not None for o in product["offers"]):
                    row["findings"].append("matched_product_has_no_price")
                # Check the model words as an independent, conservative relevance flag.
                if case["query"] == "s25" and product.get("family") != "GALAXY S25":
                    row["findings"].append("wrong_s25_model_variant")
                if case["query"].startswith("samsung s25 ultra") and (
                    product.get("family") != "GALAXY S25 ULTRA"
                    or product["specs"].get("ram_gb") != 12
                    or product["specs"].get("storage_gb") != 256
                ):
                    row["findings"].append("wrong_s25_ultra_configuration")
                prefix = "/api/v1/products/" + product["id"]
                detail, offers, alts = (
                    get(prefix),
                    get(prefix + "/offers"),
                    get(prefix + "/alternatives"),
                )
                row["detail_checks"].append(
                    {
                        "product_id": product["id"],
                        "detail_offers_equal": detail["offers"] == product["offers"],
                        "offers_endpoint_equal": offers == product["offers"],
                        "alternatives": alts,
                    }
                )
                if detail["offers"] != product["offers"] or offers != product["offers"]:
                    row["findings"].append("inconsistent_offer_endpoints")
                for alt in alts:
                    row["alternative_findings"].append(
                        {
                            "endpoint": "product",
                            "product_id": alt["product"]["id"],
                            "issues": alternative_issues(alt, detail, case),
                        }
                    )
            reference_id = (data.get("recommendation_reference") or {}).get("id")
            base = next((p for p in data["results"] if p["id"] == reference_id), None)
            for alt in data["alternatives"]:
                row["alternative_findings"].append(
                    {
                        "endpoint": "search",
                        "product_id": alt["product"]["id"],
                        "issues": alternative_issues(
                            alt, base, case, data["interpreted"]
                        ),
                    }
                )
            row["findings"] = sorted(set(row["findings"]))
        except (
            HTTPError,
            URLError,
            TimeoutError,
            ValueError,
            KeyError,
            AssertionError,
        ) as exc:
            row["findings"].append("request_or_schema_failure: " + str(exc))
        rows.append(row)
        if i % 50 == 0:
            print(
                json.dumps(
                    {
                        "completed": i,
                        "group": case["group"],
                        "with_matches": sum(
                            bool(r.get("response", {}).get("results"))
                            for r in rows[-50:]
                        ),
                        "with_alternatives": sum(
                            bool(r.get("response", {}).get("alternatives"))
                            for r in rows[-50:]
                        ),
                    }
                ),
                flush=True,
            )

    summary = []
    for group in dict.fromkeys(c["group"] for c in cases):
        group_rows = [r for r in rows if r["group"] == group]
        summary.append(
            {
                "category": group,
                "queries": len(group_rows),
                "http_ok": sum(r["http_ok"] for r in group_rows),
                "with_matches": sum(
                    bool(r.get("response", {}).get("results")) for r in group_rows
                ),
                "with_identity_match": sum(
                    any(
                        p["category"] == r["expected_category"]
                        and not identity_issues(p, r)
                        for p in r.get("response", {}).get("results", [])
                    )
                    for r in group_rows
                ),
                "model_identity_review": sum(
                    any(
                        f.startswith("model_title_needs_review:") for f in r["findings"]
                    )
                    for r in group_rows
                ),
                "with_priced_match": sum(
                    any(
                        any(o["price"] is not None for o in p["offers"])
                        for p in r.get("response", {}).get("results", [])
                    )
                    for r in group_rows
                ),
                "with_multiple_price_urls": sum(
                    any(
                        len(
                            {
                                o["source_url"]
                                for o in p["offers"]
                                if o["price"] is not None and o["currency"] == "NPR"
                            }
                        )
                        >= 2
                        for p in r.get("response", {}).get("results", [])
                    )
                    for r in group_rows
                ),
                "with_alternatives": sum(
                    bool(r.get("response", {}).get("alternatives")) for r in group_rows
                ),
                "alternative_violations": sum(
                    bool(a["issues"])
                    for r in group_rows
                    for a in r["alternative_findings"]
                ),
                "category_not_recognized": sum(
                    "query_category_not_recognized" in r["findings"] for r in group_rows
                ),
                "unsupported_category": sum(
                    "unsupported_category" in r["findings"] for r in group_rows
                ),
                "recent_retailer_price": sum(
                    any(
                        any(
                            o["quality"] in ("incomplete", "verified_configuration")
                            and o["freshness"] == "recent"
                            and o["price"] is not None
                            for o in p["offers"]
                        )
                        for p in r.get("response", {}).get("results", [])
                    )
                    for r in group_rows
                ),
            }
        )
    alt_checks = [a for r in rows for a in r["alternative_findings"]]
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "base_url": args.base_url,
        "method": "Paced real HTTP through Nginx / FastAPI / PostgreSQL; no mocks or seeding; existing imported catalog only.",
        "limitations": [
            "Retailer websites are not refreshed by this audit.",
            "No browser visual or interactive end-to-end check is claimed.",
            "An empty alternatives list does not prove recommendation quality.",
            "Worldwide/historical model names are test inputs, not claims of current Nepal availability.",
            "Earphones and earbuds overlap commercially; they are separate query sets and both map to the API headphones category.",
            "Alternative checks are specification consistency checks, not human-rated relevance or benchmark equivalence.",
        ],
        "catalog_at_start": catalog,
        "corpus": {k: v for k, v in corpus.items() if k != "cases"},
        "summary": summary,
        "totals": {
            "queries": len(rows),
            "http_ok": sum(r["http_ok"] for r in rows),
            "with_matches": sum(s["with_matches"] for s in summary),
            "with_alternatives": sum(s["with_alternatives"] for s in summary),
            "with_identity_match": sum(s["with_identity_match"] for s in summary),
            "model_identity_review": sum(s["model_identity_review"] for s in summary),
            "alternative_occurrences_checked": len(alt_checks),
            "alternative_violations": sum(bool(a["issues"]) for a in alt_checks),
            "http_requests": len(requests),
            "http_p95_ms": round(
                sorted(r["ms"] for r in requests)[int(0.95 * (len(requests) - 1))], 2
            ),
        },
        "coverage_passed": all(
            s["with_identity_match"] == 50
            and s["with_priced_match"] == 50
            and s["with_multiple_price_urls"] == 50
            and s["alternative_violations"] == 0
            for s in summary
        ),
        "queries": rows,
        "requests": requests,
    }
    (args.output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    with (args.output / "results.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "group",
                "query",
                "http_ok",
                "interpreted_category",
                "matches",
                "alternatives",
                "returned_titles",
                "alternative_titles",
                "findings",
                "alternative_issues",
                "retailer_urls",
            ]
        )
        for row in rows:
            data = row.get("response", {})
            writer.writerow(
                [
                    row["group"],
                    row["query"],
                    row["http_ok"],
                    data.get("interpreted", {}).get("category"),
                    len(data.get("results", [])),
                    len(data.get("alternatives", [])),
                    " | ".join(p["title"] for p in data.get("results", [])),
                    " | ".join(
                        a["product"]["title"] for a in data.get("alternatives", [])
                    ),
                    " | ".join(row["findings"]),
                    " | ".join(
                        issue
                        for a in row["alternative_findings"]
                        for issue in a["issues"]
                    ),
                    " | ".join(
                        o["source_url"]
                        for p in data.get("results", [])
                        for o in p["offers"]
                    ),
                ]
            )
    lines = [
        "# 400-product search and alternatives audit",
        "",
        "The broad product-coverage acceptance test **"
        + ("passed" if report["coverage_passed"] else "failed")
        + "**. HTTP success is not product coverage.",
        "",
        f"Run: {report['checked_at']}. {report['method']}",
        "",
        "| Category | Queries | HTTP OK | Returned matches | Identity matches | Priced matches | Multiple price URLs | Searches with alternatives | Alternative violations |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summary:
        lines.append(
            "| "
            + " | ".join(
                str(s[k])
                for k in (
                    "category",
                    "queries",
                    "http_ok",
                    "with_matches",
                    "with_identity_match",
                    "with_priced_match",
                    "with_multiple_price_urls",
                    "with_alternatives",
                    "alternative_violations",
                )
            )
            + " |"
        )
    lines += [
        "",
        f"Alternative occurrences checked across search and detail endpoints: {len(alt_checks)}. Searches without alternatives: {len(rows)-report['totals']['with_alternatives']}. Missing alternatives are coverage gaps, not successful relevance tests.",
        "",
        "Fan is not a supported API category. Recognition gaps and all empty searches are recorded individually in the CSV/JSON.",
        "",
        "## Evidence and limits",
        "",
        "- [All 400 queries and outcomes (CSV)](results.csv)",
        "- [Full API responses, alternatives and request timings (JSON)](results.json)",
        "",
    ]
    lines += ["## Findings requiring attention", ""]
    for row in rows:
        if row.get("response", {}).get("results") and row["findings"]:
            titles = "; ".join(p["title"] for p in row["response"]["results"])
            lines.append(f"- **{row['query']}** returned {titles}. Flags: {', '.join(row['findings'])}.")
    lines += ["", "The OnePlus 12 result was manually confirmed as the wrong model: OnePlus 13. In backend/app/catalog.py, the title-term comparison uses substring membership, allowing 12 to match the storage value 512GB.", "", "There are no priced power-bank, audio or fan matches in this run. Fan has no API category. The existing iPad A16 listing has no resolved price; the matching iPad case carries a conflicting selected-compatibility note. These findings remain unresolved by this validation-only task.", "", "## Limitations", ""]
    lines += ["- " + note for note in report["limitations"]]
    lines += [
        "",
        "## Repeat",
        "",
        "```sh",
        'docker run --rm --network dealpal_default --read-only --tmpfs /tmp --user 1000:1000 -v "$PWD/scripts/audit:/audit:ro" -v "$PWD/docs/search-audit:/results" --entrypoint python dealpal-backend:local /audit/run_search_audit.py --base-url http://web:8080 --cases /audit/cases.json --output /results',
        "```",
        "",
        "Exit code 2 means the audit finished but product coverage failed; code 0 means coverage passed.",
    ]
    (args.output / "README.md").write_text("\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                "totals": report["totals"],
                "coverage_passed": report["coverage_passed"],
                "output": str(args.output),
            }
        ),
        flush=True,
    )
    return 0 if report["coverage_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
