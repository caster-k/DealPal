# Multi-retailer search implementation — 22 November 2026

Implemented and exercised through local `./run.sh --detach`, Nginx, PostgreSQL,
the API and Chromium. No production deployment or catalog reset.

## Observed browser results

All three explicit submissions were uncached and attempted all ten configured
sources. Both the UI smoke gate and the separate minimum-three-retailers gate
passed. Homepage navigation made zero API requests; no browser errors occurred.

| Submitted query | Direct results in catalog | Fresh price retailers | Initial catalog response | Completed lookup and refresh |
| --- | ---: | ---: | ---: | ---: |
| ASUS TUF A15 | 18 | 4 | 162 ms | 44.0 s |
| Lenovo LOQ (final paginated check) | 27 | 6 | 380 ms | 46.1 s |
| Apple MacBook Pro | 20 | 4 | 136 ms | 43.1 s |

Direct result counts are API totals, including separate configurations and any
previous observations. Fresh retailer counts require an actual priced direct
offer observed during the submitted search, not a card count, cache hit, imported
row count or alternative. Stock can be unavailable/unknown; a listed price is
not a guarantee that the item can currently be purchased.

| Source | Fresh matching-price evidence in this run | Remaining limitation |
| --- | --- | --- |
| Maxell | All three queries | Preserve its observed apex-host metadata alias without allowing extra crawl hosts. |
| Bigbyte | All three queries | Some inquiry-only/custom layouts still fail extraction. |
| ITTI | Lenovo LOQ | One canonical identity conflict rejected; bounded navigation found no A15/MacBook Pro candidate. |
| Oliz | Apple MacBook Pro | No matching candidates for the other two queries; selected variants remain separate. |
| Mudita | All three queries | Search route remains robots-denied; permitted navigation works within the longer spacing budget. |
| Nagmani | ASUS TUF A15, Lenovo LOQ | Magento main-product parsing; no matching MacBook Pro offer. |
| InfoTechs Nepal | Lenovo LOQ | Other search routes returned HTTP 503; no access bypass. |
| Hukut | None | Permitted homepage exposes no supported candidates; search is robots-denied. |
| NeoStore | None | Discovered public search response is HTML; product prices lack explicit supported currency evidence. Budget also limits navigation. |
| Megatech | None for these queries | A LOQ **monitor** was correctly excluded from laptop results. Other catalog formats/queries remain unverified. |

Seven distinct retailers returned fresh matching prices across the sample. This
is query-specific evidence, not a claim that all products or all websites work.

The first browser report inspected one catalog page (five visible fresh LOQ
retailers, while the collector extracted prices from six). The runner now audits up
to ten result pages using read-only catalog requests, so retailers beyond the
first 20 results are included. A separate [final browser report](final-browser/browser-live.json)
records the paginated LOQ check after the final build: both gates passed, all ten
sources were attempted without cache hits, and all six price retailers were
confirmed across two catalog pages. The table uses that final LOQ measurement;
the other two rows use the original three-query browser run.

Evidence: [browser report](browser/browser-live.json),
[retailer job diagnostics](retailer-diagnostics.json), and screenshots
[A15](browser/search-1.png), [LOQ](browser/search-2.png),
[MacBook Pro](browser/search-3.png). Historical reports were preserved.

## What changed

- Queue-wide candidate ranking puts newly discovered model matches ahead of
  weaker homepage links. GET forms replace duplicate action parameters while
  retaining legitimate repeated controls. Search responses remain discovery inputs.
- ITTI navigation uses its published embedded `view_all_link` destinations.
- Generic structured parsing resolves local graph references, selects a unique
  page product and accepts an agreeing relationship-only Product block (observed
  on InfoTechs). Conflicting identities, prices and variants still fail closed.
- Shared format detection reaches the existing WooCommerce parser and a new
  scoped Magento parser. Main product title, final price, currency and stock are
  read together; related products and old prices cannot supply the offer.
- `TUF Gaming A15` and `TUF A15` are recognized as the same family. Other TUF
  models and LOQ monitors do not become laptop matches. Generic `Rs` alone is
  insufficient evidence of NPR.
- `LIVE_SEARCH_WORKERS` defaults to 10, validated from 1 to 10. HTTP work runs in
  separate retailer workers; completion-order ingestion keeps database writes in
  the coordinator. Job timestamps wrap actual fetching and job IDs link to the
  submitted lookup. Requests within each retailer remain sequential.
- Cache expiry is per query/source: successful completion 300 seconds,
  partial/unavailable 30 seconds, always subject to source cooldown/Retry-After.
  Profile changes invalidate cache keys. One successful store no longer caches
  failures from all others for five minutes.
- Mudita, NeoStore and InfoTechs have 45-second query budgets because their
  observed spacing consumes the previous 20-second budget. Other sources retain
  20 seconds; page, candidate, depth and response-size bounds are preserved.

## Validation and repeatable checks

Final offline backend suite: **281 passed**. Frontend suite: **17 passed**
(an existing React `act(...)` warning remains); TypeScript/Vite build passed.

One paced collector comparison used identical query/source budgets and no
application cache. Both settings found prices at Maxell, Bigbyte, Mudita and
Nagmani:

| Workers | Completion | Process CPU | Peak process RSS |
| ---: | ---: | ---: | ---: |
| 4 | 62.908 s | 7.512 s | 314,768 KiB |
| 10 | 42.723 s | 7.229 s | 314,768 KiB |

See [four-worker summary](workers4-summary.json),
[ten-worker summary](workers10-summary.json) and their detailed
[four-worker](workers4-collector.json)/[ten-worker](workers10-collector.json)
reports. These are single runs with page-capture overhead, not a statistical
benchmark. Source content varied slightly between runs. The four-worker result
exceeds the proxy's 60-second budget with the new source settings; ten is the
local default. The [pre-change collector report](baseline-collector.json) is
retained separately.

Captured, reduced reference fixtures for six retailers live in
[`backend/tests/fixtures/coverage`](../../backend/tests/fixtures/coverage/manifest.json).
They record URLs, timestamps, exact titles, prices, currencies and stock. They
are test inputs only. Offline cases cover discovery ordering, forms, graph
ambiguity, related-price contamination, currency, variants, matching,
per-source caching, concurrency and real fetch timestamps. Existing access,
DNS, startup, matching and price-history regressions are retained.

```sh
cd backend
.venv/bin/python -m pytest -q
cd ../frontend
npm test
npm run build
DEALPAL_BASE_URL=http://127.0.0.1:8088 DEALPAL_MIN_RETAILERS=3 \
  DEALPAL_LIVE_OUTPUT=../docs/coverage-new-run \
  node scripts/live-check.mjs 'ASUS TUF A15' 'Lenovo LOQ' 'Apple MacBook Pro'
```

Use a new output directory for each audit. Allow normal cache expiry and retailer
cooldowns before asserting a fresh search. The existing UI smoke gate remains
separate; `DEALPAL_MIN_RETAILERS` enables the stricter coverage assertion.

`scripts/audit/probe_retailers.py QUERY --output /tmp/new-capture --workers 10`
performs bounded, read-only collector checks without database writes. It saves
public response captures locally, safe diagnostics, counters, HTTP/wait time,
total duration and process CPU/peak-memory observations. Captures contain no
request headers or cookies and should stay local; only reduced product fixtures
are retained in the project.

Lower worker settings may require smaller source budgets to remain within the
60-second proxy timeout. No extra queue/service, sitemap crawl, browser-based
retailer rendering or external search provider was introduced. Incremental
publishing of newly fetched prices remains deferred: cached observations appear
immediately and new prices appear when the submitted lookup finishes.

To roll back operational tuning, restore the source budgets and set the worker
limit together; lowering workers alone can make the longer checks exceed the
proxy timeout. No schema migration or destructive data operation is involved.
