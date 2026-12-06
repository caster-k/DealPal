"""Compare saved local browser audits; performs no network or database writes."""
import json
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/search-improvements"


def load(path):
    return json.loads((ROOT / path).read_text())


def products(row):
    return row.get("search", {}).get("results", row.get("results", []))


def summary(rows):
    return {
        "queries": len(rows),
        "with_results": sum(bool(products(r)) for r in rows),
        "with_prices": sum(any(o.get("price") is not None and o["currency"] == "NPR" for p in products(r) for o in p["offers"]) for r in rows),
        "with_in_stock_prices": sum(any(o.get("price") is not None and o["currency"] == "NPR" and o["availability"] == "in_stock" for p in products(r) for o in p["offers"]) for r in rows),
        "errors": sum(bool(r.get("error")) or r.get("lookup_http", 200) != 200 or r.get("search_http", r.get("http_status", 200)) != 200 for r in rows),
    }


def main():
    baseline = load("docs/laptop-audit-2026/browser-live.json")
    current = load("docs/search-improvements/fifty/browser-live.json")
    rechecked = load("docs/search-improvements/fifty/catalog-recheck.json")
    final = load("docs/search-improvements/final-five-and-unseen/browser-live.json")
    before_five = load("docs/random-laptop-check/browser-live.json")
    assert current.get("completed_at"), "50-query audit is still running"
    assert "passed" in final, "Final browser audit is still running"
    assert len(current["queries"]) == 50 and len(final["queries"]) == 9
    assert [r["query"] for r in baseline["queries"]] == [r["query"] for r in current["queries"]]
    assert [r["query"] for r in current["queries"]] == [r["query"] for r in rechecked["queries"]]
    assert [r["query"] for r in before_five["queries"]] == [r["query"] for r in final["queries"][:5]]
    metrics = {
        "baseline_fifty": summary(baseline["queries"]), "current_fifty": summary(rechecked["queries"]),
        "initial_live_pass": summary(current["queries"]),
        "baseline_five": summary(before_five["queries"]), "current_five": summary(final["queries"][:5]),
        "unseen": summary(final["queries"][5:8]),
        "nitro_regression": summary(final["queries"][8:]),
        "browser_errors": current["browser_errors"] + final["browser_errors"],
        "homepage_api_requests": current["homepage_api_requests"] + final["homepage_api_requests"],
        "initial_catalog_total": current["initial_catalog_total"],
    }
    for key in ("first_catalog_response_ms", "final_catalog_response_ms"):
        values = [r[key] for r in current["queries"] if key in r]
        metrics[key] = {"median": statistics.median(values), "p95": sorted(values)[int((len(values)-1)*0.95)]}
    source_counts = {}
    for row in current["queries"]:
        for source in row.get("lookup", {}).get("sources", []):
            counter = source_counts.setdefault(source["name"], Counter())
            counter[source["status"]] += 1
            counter["imported"] += source["imported"]
    metrics["sources"] = source_counts
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    lines = ["# Before/after search validation", "", "All searches ran on the local `./run.sh` stack at port 8088. Production was untouched. No mocks were used for these live audits. Results reflect bounded accessible-source coverage, not worldwide availability.", "",
             "The model names were submitted without their representative specification ranges as filters. A model-name result is not an exact-configuration certification. Original baseline artifacts remain unchanged.", "",
             "The live pass exposed an unknown-family matching bug in Acer Nitro V 16. After fixing it, all 50 names were checked again with read-only catalog GETs. Current counts below use that final recheck; latency and screenshots describe the original live pass. The targeted browser regression was also repeated after the fix. See [final catalog JSON](fifty/catalog-recheck.json).", "",
             "| Set | Queries | Returned results | Returned NPR prices | At least one in-stock price | HTTP/test errors |", "|---|---:|---:|---:|---:|---:|"]
    for name in ("baseline_fifty", "current_fifty", "baseline_five", "current_five", "unseen"):
        m = metrics[name]
        lines.append(f"| {name.replace('_', ' ')} | {m['queries']} | {m['with_results']} | {m['with_prices']} | {m['with_in_stock_prices']} | {m['errors']} |")
    first, last = metrics["first_catalog_response_ms"], metrics["final_catalog_response_ms"]
    lines += ["", f"Median initial catalog response: **{first['median']:.0f} ms** (p95 {first['p95']:.0f} ms). Median final response after retailer check: **{last['median']/1000:.1f} s** (p95 {last['p95']/1000:.1f} s).", "",
              f"This run started with {metrics['initial_catalog_total']} locally observed products. Initial responses can be empty and are not a measurement of time to a fresh verified price. Cached observations remain labelled while the live check runs. Browser errors: {len(metrics['browser_errors'])}; homepage API requests: {len(metrics['homepage_api_requests'])}.", "",
              "## Original 50 queries", "", "Counts exclude separately labelled alternatives; screenshots and JSON record the first result page.", "",
              "| # | Query | Before | After | After with NPR prices on page | Evidence |", "|---:|---|---:|---:|---:|---|"]
    for old, live, new in zip(baseline["queries"], current["queries"], rechecked["queries"]):
        number = new["number"]
        priced = sum(any(o.get('price') is not None and o['currency'] == 'NPR' for o in p['offers']) for p in products(new))
        lines.append(f"| {number} | {new['query']} | {old.get('search', {}).get('total', 'error')} | {new.get('search', {}).get('total', 'error')} | {priced} | [Live-pass screenshot](fifty/{live.get('screenshot', '')}) |")
    lines += ["", "## Final fixed-five, unseen queries and Nitro regression", "", "| Query | Direct matches | Listed NPR prices | Evidence |", "|---|---:|---|---|"]
    for i, row in enumerate(final["queries"], 1):
        values = sorted({o["price"] for p in products(row) for o in p["offers"] if o.get("price") is not None and o["currency"] == "NPR"})
        prices = ", ".join(f"{value:,.0f}" for value in values) or "—"
        lines.append(f"| {row['query']} | {row.get('total', 'error')} | {prices} | [Screenshot](final-five-and-unseen/search-{i}.png) |")
    lines += ["", "Full source URLs, specifications, stock states and observation times are in [50-query JSON](fifty/browser-live.json) and [final validation JSON](final-five-and-unseen/browser-live.json). The live-check runner's all-queries-have-prices gate may be false when an honest empty result remains; this is separate from application failures.", ""]
    (OUT / "results.md").write_text("\n".join(lines))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
