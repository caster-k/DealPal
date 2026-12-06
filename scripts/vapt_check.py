"""Focused, non-destructive HTTP checks against your own DealPal deployment.

Never submits a valid live-search request and never contacts a retailer.
This supplements regression tests; it is not a full penetration-test certification.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080", help="Your own deployed application origin")
    parser.add_argument("--output", default="/tmp/dealpal-vapt.json")
    args = parser.parse_args()
    parsed = urlsplit(args.url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        parser.error("--url must be an HTTP(S) application origin")
    base = args.url.rstrip("/")
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "target": base,
              "scope": "Owned application HTTP checks; no valid product lookup or retailer scanning", "checks": []}

    def request(path, payload=None, headers=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request(base + path, data=data, headers={"Content-Type": "application/json", **(headers or {})})
        try:
            response = urlopen(req, timeout=10)
        except HTTPError as exc:
            response = exc
        with response:
            return response.status, response.headers, response.read(1_000_000).decode("utf-8", errors="replace")

    def check(name, passed):
        report["checks"].append({"name": name, "passed": bool(passed)})

    try:
        status, headers, body = request("/")
        check("frontend served", status == 200 and '<div id="root">' in body)
        check("MIME sniffing prevented", headers.get("X-Content-Type-Options") == "nosniff")
        check("framing denied", headers.get("X-Frame-Options") == "DENY")
        csp = headers.get("Content-Security-Policy", "")
        check("restrictive CSP", all(s in csp for s in ("script-src 'self'", "object-src 'none'", "frame-ancestors 'none'")) and "unsafe-inline" not in csp)
        check("referrer policy", headers.get("Referrer-Policy") == "strict-origin-when-cross-origin")
        if parsed.scheme == "https":
            check("HTTPS HSTS", "max-age=" in headers.get("Strict-Transport-Security", ""))
        for path in ("/.env", "/.env.production", "/.git/HEAD"):
            status, _, body = request(path)
            check("no secret exposure at " + path, status in (200, 403, 404) and not any(marker in body for marker in ("POSTGRES_PASSWORD=", "ADMIN_TOKEN=", "DATABASE_URL=", "ref: refs/")))
        status, _, _ = request("/api/v1/admin/scraping-jobs", {"source": "hukut"})
        check("public admin route blocked", status == 404)
        status, _, _ = request("/api/v1/search/live", {"query": ""})
        check("empty lookup rejected", status == 422)
        status, _, _ = request("/api/v1/search/live", {"query": "test", "url": "http://169.254.169.254/"})
        check("arbitrary fetch URL rejected", status == 422)
        # Origin validation runs before lookup, so this cannot initiate collection.
        status, headers, _ = request("/api/v1/search/live", {"query": "test"}, {"Origin": "https://untrusted.invalid"})
        check("cross-origin crawl denied", status == 403)
        check("cross-origin response not readable", headers.get("Access-Control-Allow-Origin") != "https://untrusted.invalid")
        status, _, body = request("/api/v1/products/search?" + urlencode({"q": "'; DROP TABLE products; --"}))
        check("SQL input handled as data", status == 200 and isinstance(json.loads(body).get("results"), list))
        status, _, _ = request("/api/v1/health")
        check("database healthy after hostile input", status == 200)
    except (URLError, OSError, ValueError) as exc:
        report["error"] = f"Runtime checks unavailable: {type(exc).__name__}: {exc}"
    report["passed"] = bool(report["checks"]) and not report.get("error") and all(c["passed"] for c in report["checks"])
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
