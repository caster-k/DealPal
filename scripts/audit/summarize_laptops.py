"""Summarize the explicit 50-laptop browser audit without making network requests."""
import csv
import json
import statistics
from collections import Counter
from pathlib import Path

directory = Path(__file__).resolve().parents[2] / "docs/laptop-audit-2026"
report = json.loads((directory / "browser-live.json").read_text())
rows = report["queries"]
source_counts = {}
for row in rows:
    for source in row.get("lookup", {}).get("sources", []):
        counts = source_counts.setdefault(source["name"], Counter())
        counts[source["status"]] += 1
        counts["imported"] += source["imported"]

def prices(row):
    values = [offer["price"] for product in row.get("search", {}).get("results", [])
              for offer in product.get("offers", [])
              if offer.get("currency") == "NPR" and offer.get("price") is not None]
    return f"NPR {min(values):,.0f}–{max(values):,.0f}" if values else "—"

with (directory / "results.csv").open("w", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(["number", "query", "lookup_http", "search_http", "total", "visible_cards", "priced_results", "price_range_first_page", "seconds", "outcome", "screenshot"])
    for row in rows:
        writer.writerow([row["number"], row["query"], row.get("lookup_http"), row.get("search_http"),
                         row.get("search", {}).get("total"), row.get("visible_cards"), row.get("priced_results"),
                         prices(row), round(row["elapsed_ms"] / 1000, 1), row["outcome"], row.get("screenshot")])

lines = ["# DealPal: 50-laptop live search audit", "",
         f"Started: {report['started_at']}. Completed: {report.get('completed_at', 'still running')}.", "",
         "Local deployment started with `./run.sh`; browser target `http://127.0.0.1:8088`. Production deployment was not started, restarted or queried for this audit.", "",
         report["method"], "", report["scope"], "",
         f"Initial catalog: {report.get('initial_catalog_total')} products. Homepage API requests: {len(report['homepage_api_requests'])}. Browser JavaScript errors: {len(report['browser_errors'])}.", "",
         "## Observed coverage", "",
         f"- Attempted: {len(rows)}/50.",
         f"- Searches with results: {sum(r.get('search', {}).get('total', 0) > 0 for r in rows)}.",
         f"- Searches with real NPR prices in returned results: {sum(r.get('priced_results', 0) > 0 for r in rows)}.",
         f"- Searches with at least one listed in-stock NPR offer: {sum(any(o.get('availability') == 'in_stock' and o.get('currency') == 'NPR' and (o.get('price') or 0) > 0 for p in r.get('search', {}).get('results', []) for o in p.get('offers', [])) for r in rows)}.",
         f"- Empty results: {sum(r['outcome'] == 'no_results' for r in rows)}.",
         f"- HTTP/test errors: {sum(r['outcome'] in ('http_error', 'test_error') for r in rows)}."]
if rows:
    lines += [f"- Median search time: {statistics.median(r['elapsed_ms'] for r in rows)/1000:.1f} seconds (excludes the deliberate 12-second pause)."]
lines += ["", "An HTTP 200 or completed lookup is not proof of product coverage. Returned products require model/configuration review; missing results do not establish that retailers lack stock. Live searches may persist observed products in the local catalog; this audit does not reset any data.", "",
          "See [reviewed findings](findings.md) for wrong-model matches, duplicate listings, classification bugs and differences from the requested specifications. Visible-card counts include separately labelled alternatives, when present.", "",
          "## Retailer collector outcomes", "", "| Retailer | Completed | Partial | Unavailable | Cooldown | Imported observations |", "|---|---:|---:|---:|---:|---:|"]
for name, counts in source_counts.items():
    lines.append(f"| {name} | {counts['completed']} | {counts['partial']} | {counts['unavailable']} | {counts['cooldown']} | {counts['imported']} |")
lines += ["", "## All searches", "", "Prices cover the first result page only; stock and exact configuration need review. Full responses include specifications and retailer URLs in [browser-live.json](browser-live.json).", "",
          "| # | Query | Results | Visible cards | Price range | Seconds | Evidence |", "|---:|---|---:|---:|---|---:|---|"]
for row in rows:
    evidence = f"[Screenshot]({row['screenshot']})" if row.get("screenshot") else row.get("error", "Unavailable").replace("\n", " ")
    lines.append(f"| {row['number']} | {row['query']} | {row.get('search', {}).get('total', 'error')} | {row.get('visible_cards', '—')} | {prices(row)} | {row['elapsed_ms']/1000:.1f} | {evidence} |")
lines += ["", "## Returned prices and specifications", ""]
for row in rows:
    products = row.get("search", {}).get("results", [])
    if not products:
        continue
    lines += [f"### {row['number']}. {row['query']}", ""]
    for product in products:
        lines += [product["title"], ""]
        specs = product.get("specs", {})
        lines += ["Structured specs: " + "; ".join(f"{k}: {specs[k]}" for k in ("processor", "gpu", "ram_gb", "storage_gb", "display_inches", "refresh_hz") if specs.get(k) is not None) + ".", ""]
        for offer in product.get("offers", []):
            lines += [f"- [{offer['retailer']}]({offer['source_url']}): {offer.get('currency')} {offer.get('price')}; {offer.get('availability')}; quality: {offer.get('quality')}."]
        lines += [""]
lines += ["", "## Reproduce", "", "From the project folder:", "", "```sh", "./run.sh", "cd frontend", "DEALPAL_BASE_URL=http://127.0.0.1:8088 node scripts/laptop-audit.mjs", "cd ..", "python3 scripts/audit/summarize_laptops.py", "```", "",
          "This performs real, paced retailer lookups only when explicitly invoked. Existing robots rules, access restrictions and lookup limits remain enforced. No product code was changed for this test.", ""]
(directory / "README.md").write_text("\n".join(lines))
print(json.dumps({"attempted": len(rows), "source_counts": source_counts, "report": str(directory / 'README.md')}))
