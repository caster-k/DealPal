"""Explicit, bounded retailer check; no database writes or default queries.

Uses the application's transport, robots rules and budgets. Captures are public
response bodies for local diagnosis only, never startup product data.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import resource
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.scrapers import ApprovedJsonLdAdapter, load_sources  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--sources", nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 11), default=10)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    sources = [s for s in load_sources(str(ROOT / "docs/sources.json"))
               if s.enabled and (not args.sources or s.id in args.sources)]

    def check(source):
        directory = args.output / source.id
        directory.mkdir()
        pages = []

        class Capture(ApprovedJsonLdAdapter):
            def fetch(self, client, url):
                body = super().fetch(client, url)
                filename = f"page-{len(pages)}.html"
                (directory / filename).write_text(body)
                pages.append({"url": url, "file": filename})
                return body

        adapter = Capture(source)
        started = time.monotonic()
        try:
            listings, errors = adapter.retrieve(query=args.query)
        except Exception as exc:
            listings, errors = [], [type(exc).__name__]
        row = {"source": source.id, "query": args.query,
               "checked_at": datetime.now(timezone.utc).isoformat(),
               "duration_seconds": round(time.monotonic() - started, 3),
               "pages": pages, "diagnostics": adapter.diagnostics,
               "metrics": adapter.metrics,
               "errors": errors,
               "listings": [p.model_dump(mode="json") for p in listings]}
        (directory / "report.json").write_text(json.dumps(row, indent=2) + "\n")
        print(json.dumps({"source": source.id, "pages": len(pages),
                          "listings": len(listings), "seconds": row["duration_seconds"],
                          "diagnostics": adapter.diagnostics}), flush=True)
        return row

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(check, sources))
    (args.output / "report.json").write_text(json.dumps(rows, indent=2) + "\n")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    summary = {"query": args.query, "workers": args.workers,
               "duration_seconds": round(time.monotonic() - started, 3),
               "cpu_seconds": round(usage.ru_utime + usage.ru_stime, 3),
               "peak_rss_kib": usage.ru_maxrss, "sources": len(rows),
               "sources_with_prices": [r["source"] for r in rows if any(p["price"] is not None for p in r["listings"])]}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
