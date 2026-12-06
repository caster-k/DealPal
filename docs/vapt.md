# Focused VAPT assessment — 2026-11-16

## Latest authorized follow-up: local runtime checks now pass

Docker/network escalation became available after the session permissions changed.
The rebuilt application ran on port 8088, and **all 15 local HTTP security probes
passed**; [runtime evidence](vapt-runtime-success.json). **219 tests passed on real
isolated PostgreSQL**, all **8 desktop/mobile browser journeys passed**, and **3
unmocked browser searches returned recent prices**; [live report](live-check/README.md).

The now-available Python audit found vulnerable certifi, soupsieve and base-image
packaging tools. Updated pins: certifi 2026.10.18, soupsieve 4.0.0, pip 26.2,
setuptools 84.1.0. The rebuilt image's `pip_audit --strict` reports **no known
vulnerabilities**; `npm audit --json` reports **zero vulnerabilities**. CI installs
the same constraints/tool versions. These audit results do not prove absence of
unknown vulnerabilities.

The old 14-product catalog was backed up and cleared; test-populated observations
were cleared after evidence capture. Runtime data is empty again. Public TLS,
external penetration testing and broad retailer compatibility remain unverified.
The assessment below preserves the earlier review and blocked-attempt evidence;
those environment restrictions are historical, superseded by this follow-up.

---

**Scope:** owned DealPal source code, isolated FastAPI/React tests and deployment
configuration. This is a focused application security assessment, not a completed
external penetration test or a security certification. Retailers were neither
scanned nor queried. No valid live product lookup was submitted in this change.

## Findings and fixes

| Finding | Impact | Change and evidence |
| --- | --- | --- |
| DNS validation followed by a fresh transport resolution | High: DNS rebinding could make an approved hostname connect to private/metadata addresses | `retailer_transport.py` validates all resolved addresses and connects to a selected public IP, retaining hostname TLS verification. Tests cover private IPv4, loopback, metadata, IPv6 and the actual numeric TCP destination. |
| Backtracking in wildcard robots expressions | Medium: hostile remote rules could consume excessive CPU | Atomic glob translation with literal robots punctuation and bounded rule sizes/counts. A pathological 100-star regression returns promptly. |
| Numeric query overflow | Medium: an oversized numeric budget caused a server exception | Reject nonfinite parsed values with HTTP 422; regression test exercises a 400-digit budget through the API. |
| New public lookup endpoint could amplify outbound work | Medium: resource exhaustion and repeated retailer requests | One active lookup, four source workers, per-source/page/depth/response/time limits, bounded query cache, cooldowns and Nginx lookup limits. Busy-request test proves no second crawl starts. Longer Retry-After also suppresses different subsequent queries. |
| Cross-site browser initiation of retailer requests | Medium: unwanted crawl requests | Origin and Sec-Fetch-Site validation before lookup; malformed, null and foreign Origin tests prove no outbound requests. |
| Arbitrary URL injection through lookup inputs | High potential SSRF impact | Query-only schema rejects extra URL fields. Exact HTTPS host, public IP and port checks apply to discovery and transport. Redirects remain disabled. |
| Bulk collection conflicts with query-only operation | Operational/access risk | Production admin collection returns 409 even for a valid admin token; the public proxy returns 404. Bulk CLI is retired and timer templates removed. |

Severity describes potential impact, not a claim that an exploit was demonstrated
against a deployed server. The transport uses HTTPX 0.28.1's pool interface with
HTTP Core 1.0.9; both are pinned and must be retested when upgrading.

## Additional controls reviewed

- SQLAlchemy parameter binding; a SQL injection-shaped search leaves the isolated
  catalog intact. Query bounds and invalid input are covered by API tests.
- React text rendering; an injection-shaped product title is rendered as text in
  UI regression tests. No unsafe HTML rendering or disabled TLS verification was
  found in the inspected application source.
- robots.txt checked before every seed/discovered content URL; fail closed on
  unavailable/invalid policy. Mocked deny-all policy prevents homepage/product fetches.
- JSON-only lookup schema, request size limits, HTTP timeouts, response size caps,
  no automatic cross-host redirects, no environment proxy inheritance.
- CSP, frame denial, nosniff, referrer policy, hidden-file denial and administrative
  route isolation in Nginx. Runtime verification remains pending.
- Production validation rejects weak database configuration and public HTTP origins.
  API/web run without root, with read-only filesystems and dropped capabilities;
  production database/API have no published ports. Private `.env.production` is
  mode 0600 and excluded from Git/Docker contexts. Git history was unavailable in
  this checkout, so no history-level secret scan is claimed.

## Executed evidence

| Check | Result |
| --- | --- |
| Backend full suite, isolated SQLite | **209 passed**; [output](vapt/backend-tests.txt) |
| Frontend interaction/security tests | **13 passed**; [output](vapt/frontend-tests-build.txt) |
| TypeScript/Vite production build | **Passed**, same output |
| Installed Python dependency consistency | **Passed** (`pip check`) |
| Default and production Compose `config --quiet` | **Passed** |
| CI and Compose YAML parsing | **Passed** |
| Playwright discovery | **8 cases**, desktop and mobile |
| Playwright actual execution | **Unavailable**: first case could not launch missing Chromium; remaining cases not executed. [Attempt](vapt/browser-attempt.txt) |
| Deployed HTTP probes | **Unavailable**: localhost network operation denied; [machine-readable attempt](vapt-runtime-attempt.json) |
| Current Docker/PostgreSQL runtime/reset | **Unavailable**: Docker socket permission denied |
| npm advisory audit | **Unavailable**: registry DNS EAI_AGAIN; [attempt](vapt/npm-audit-attempt.txt) |
| Python advisory audit | **Unavailable**: pip-audit not installed in the available environment |
| Live retailer compatibility | **Not run**, per the no-advance-search requirement |

Fixture-backed tests prove application behavior, including an initially empty
catalog → explicit power-bank query → parsed price/capacity/output → stored search
result, and a generic speaker with a brief specification description. They do not
prove real-store availability or deployed proxy/browser behavior.

## Run against your own server

After deployment and TLS setup:

```bash
python3 scripts/vapt_check.py --url https://YOUR-DOMAIN --output /tmp/dealpal-vapt.json
cd backend
python -m pip install pip-audit
python -m pip_audit --strict --progress-spinner off
cd ../frontend
npm audit --audit-level=moderate
npm run test:e2e
```

Run Python auditing inside the deployed backend environment or a clean environment
installed from `requirements-production.txt` with `requirements-tested.txt` constraints.
The HTTP probe checks CSP/security headers, secret-file exposure, public admin
blocking, rejected invalid/extra-URL/cross-origin lookup requests and safe SQL input.
It never submits a valid lookup. Its report requires all checks to pass; an unavailable
network is not success. Browser fixtures never enter the runtime database.

CI includes PostgreSQL tests, advisory audits, fresh-empty deployment smoke checks,
Playwright journeys and the non-destructive HTTP probes. These gates are configured,
not claimed to have run on GitHub yet. Address any advisory or deployment failure
before public release.

## Remaining limits

- Validate TLS/HSTS, host firewall, proxy client-IP handling, database backup/restore
  and actual public responses on the server. Container base-image scanning and a
  broader externally executed penetration test have not been performed.
- One worker/replica is required. Lookup locks, caches and retailer cooldowns are
  process-local and reset on restart; never restart to bypass a retailer delay.
  A busy lookup asks other shoppers to retry; this is not a high-throughput design.
- HTTP timeouts and source budgets do not strictly bound OS DNS resolution or every
  in-flight operation. Read-only catalog searches still need practical database
  monitoring as stored requested observations grow.
- Generic JSON-LD/search-form discovery may not support current retailer pages.
  Blocked, redirected or JavaScript-only sources may have no results. robots.txt
  compliance is mandatory and is not a retailer license. See [source scope](data_sources.md).
- An existing local Docker catalog could not be emptied here. New deployments start
  empty; the [backup/reset procedure](deployment.md#empty-an-existing-catalog) is
  required for old volumes. No old volume was deleted or falsely reported cleared.

## Authorized live-check follow-up

The user subsequently authorized live shopper testing. A direct adapter attempt
for `powerbank 20000mah` used all four configured seeds with robots enforcement.
All four failed DNS resolution (`gaierror`) before retrieving robots.txt or product
content; no products were collected or inserted. This is an environment failure,
not evidence that retailers block this bot or have no matching stock.
[Attempt report](vapt-live-attempt.json).

Docker access remained denied. An explicit request for elevated `docker compose ps`
was rejected by the executor because the session has `sandbox_approval=false`; no
interactive approval dialog could be issued. The local HTTP API was unreachable.
The session's permissions must permit Docker and network access before end-to-end
live verification can continue.
