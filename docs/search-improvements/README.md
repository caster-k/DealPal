# Search improvements and verification

Implementation based on [suggestion.md](../../suggestion.md). Baseline reports remain unchanged.

## Implemented

- Laptop model identity separated from processor/specification wording; accessory and desktop boundaries retained. An unknown stored family must be supported by the listing title before satisfying a requested family.
- Core Ultra/Core 7/Ryzen AI/Apple M-series and compact RAM/storage extraction, with field evidence.
- Shared conservative URL normalization preserving variant parameters and repeated-key order.
- Explicit source variant identity and an additive PostgreSQL migration, preserving older readers.
- Reversible local duplicate repair; no product, listing or price-observation deletion.
- Stage/reason diagnostics, product-page separation from discovery pages, zero out-of-stock placeholders handled as unknown prices.
- ITTI public server-rendered product adapter and Oliz encoded URLs/named variants. No private APIs, JavaScript evaluation or robots bypass.
- Cached catalog observations shown immediately after search, followed by bounded live refresh; stale-response and retry guards.
- Observed RAM/storage refinements, explicit typo suggestions, compact cards and expandable retailer details.
- Match/stock/freshness-aware ordering with price sorting inside those groups.
- `run.sh` stays attached by default. Ctrl+C stops its stack and retains database volumes. `--detach` explicitly opts into background operation.

## Verification

- 259 backend tests passed, including the unknown-family regression found in the full live pass.
- 17 frontend tests and production asset build passed.
- All 8 desktop/mobile browser checks passed after the final rebuild. Those checks use browser fixtures for UI behavior; the separate live audits use real retailer data.
- Real terminal Ctrl+C test stopped web, backend and PostgreSQL, exited 130, and the subsequent local startup reused the data successfully.
- Local duplicate repair archived three redundant offers. Backup and guarded rollback manifest are in ignored `backups/`.
- A read-only comparison with the pre-change backup found all 16 original price-observation IDs in the updated database (69 observations at the time of comparison); [preservation evidence](history-preservation.json).
- First fixed-five live pass: four queries returned prices versus three in the baseline. That pass exposed a LOQ desktop result; a regression fix now excludes desktop products from laptop queries.
- Final recheck of all 50 names: 11 searches returned NPR prices (baseline: 6); 7 had at least one listed in-stock price (baseline: 2). All 34 returned direct-result records were laptops with current, non-superseded offers. This measures observed coverage, not exact-configuration precision or market recall.
- Final real browser checks: 4/5 original queries and 2/3 unseen queries returned prices; Nitro V 16 returned four correctly named configurations. All nine lookup/catalog responses were HTTP 200 with no browser errors or homepage API requests. MSI Modern 14 and HP Pavilion 15 were empty, so the runner's stricter “every query has a recent price” gate exited 1. That coverage failure is retained in the report.
- Median initial catalog response was 88 ms; the final response after retailer checking was approximately 17 seconds. The first response can be empty or contain previously observed prices.

See the [before/after results](results.md), [50-query live pass](fifty/browser-live.json), [final read-only recheck of all 50 names](fifty/catalog-recheck.json), and [final five, unseen queries and Nitro regression](final-five-and-unseen/browser-live.json). The full live pass exposed an unknown-family matching bug; after fixing it, all 50 names were checked again against the actual local catalog API and the Nitro browser search was repeated. The original live-pass screenshots remain unchanged and can show the pre-fix Nitro results.

Existing observations remain in the local catalog, so first-response timings reflect a warm catalog where relevant. Production was not started, restarted, queried or migrated.

## Reproducing the checks

Run `./run.sh` from the project directory; leave it running while testing in a second terminal. Press Ctrl+C when finished. The validation used the local port 8088 configured in `.env`. `./run.sh --detach` is available when background operation is intentional.

From `backend/`, run `.venv/bin/python -m pytest -q`. From `frontend/`, run `npm test`, `npm run build`, and `DEALPAL_BASE_URL=http://127.0.0.1:8088 npm run test:e2e`.

The opt-in live runners are `frontend/scripts/laptop-audit.mjs` and `frontend/scripts/live-check.mjs`. Provide explicit queries to the latter, set `DEALPAL_BASE_URL=http://127.0.0.1:8088`, and choose a new `DEALPAL_LIVE_OUTPUT` directory to preserve prior evidence. Live tests intentionally collect observed products; they do not represent a fresh, empty catalog. No test data or audit observations are seeded into new installations.

## Boundaries and rollback

Hukut currently exposes no usable product links in its captured public homepage and disallows `/search` in robots.txt. Its lookup remains honestly unavailable; no bypass or guessed endpoint was added. Other retailers can still have unsupported variants or pages outside the bounded discovery budget. No claim of complete market coverage is made.

The live audit also shows remaining extraction gaps: trademark-interrupted CPU names (for example `Ryzen™ AI`) and storage text such as `1TB PCIe 4.0 SSD` can remain unknown. Those values are not invented or used to satisfy an explicit filter. Broad `HP OmniBook X 14` currently includes the X Flip family as a possible match; it does not certify the Snapdragon configuration in the user's representative list. The stricter `HP OmniBook Ultra Flip 14` regression excludes that listing.

`002_source_variant.sql` only adds a nullable listing column. Old binaries can read the expanded schema. Keep the column when rolling application code back. Existing price observations remain tied to their original configuration. The explicit repair changes duplicate listing quality only; its manifest can restore those values only if the affected data has not changed since repair.

The local PostgreSQL backup is `backups/before-search-improvements-20261116.dump`; the repair manifest is `backups/search-repair-20261116.json`. Neither contains material intended for GitHub. Do not restore an old snapshot over later shopper data without review.
