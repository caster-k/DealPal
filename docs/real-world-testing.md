> Historical snapshot research, not current live-store verification. These
> records are test fixtures only and are no longer imported at startup. See
> [the current data model](data_sources.md).

Latest broad audit: [400 product queries and alternatives](search-audit/README.md). **Coverage failed**: 390 empty searches and one wrong-model result. [Reviewed findings](search-audit/findings.md). Earlier focused checks below remain historical evidence.

# Multi-retailer comparison fix — 2026-10-29

The current catalog contains 14 source observations. S25 Ultra 12/256 appears as one configuration with four retailer price rows; base S25 12/256 and A56 8/256 each have two. Rows include the source URL, stock status, snapshot timestamp, warranty and source-specific specifications. These are cached retailer-page observations, not a verified live refresh.

Phone/tablet alternatives require a matching processor family, at least the reference RAM/storage, a display within 0.6 inches, and a listed price between 65% and 150% of the reference. This is a conservative eligibility rule, not a benchmark model. The A56 is rejected for S25 searches. OnePlus 13 16/512 qualifies against the S25 Ultra, with differences shown. Base S25 has no supported alternatives in this catalog.

Comparison groups preserve individual source product IDs and histories. Known conflicts in model number, capacities, color, region or condition keep groups separate. Missing attributes stay missing. Matching processor-family branding is permitted for a named configuration, with the original source wording preserved. Different stores observed at different times do not count as a price trend.

| Search | Retailer | Observed NPR | Source stock statement |
|---|---|---:|---|
| S25 Ultra 12/256 | [Mission Technologies](https://missiontechnologies.com.np/products/samsung-galaxy-s25-ultra-12gb-ram-256gb-storage) | 182,800 | In stock; conflicting processor description is flagged |
| S25 Ultra 12/256 | [Absolute Computer](https://absolutecomputer.com.np/catalogue/samsung-galaxy-s25-ultra_722/) | 184,999 | In stock |
| S25 Ultra 12/256 | [DealAyo](https://dealayo.com/featured/s25-series.html) | 184,999 | Unconfirmed; collection-page evidence |
| S25 Ultra 12/256 | [InfoTechs Nepal](https://infotechsnepal.com.np/product/samsung-galaxy-s25-ultra-12gb-ram-256gb-storage-octa-core-processor-adreno-830-6-9-dynamic-ltpo-amoled-2x-display/) | 184,999 | Unconfirmed |
| S25 12/256 | [DealAyo](https://dealayo.com/featured/s25-series.html) | 114,999 | Out of stock |
| S25 12/256 | [Fatafat Sewa](https://fatafatsewa.com/product-detail/samsung-galaxy-s25-5g-price-in-nepal) | 114,999 | Out of stock |

Each source and the facts transcribed are recorded in `backend/tests/fixtures/retailer_snapshots.json`. Individual DealAyo product links were present on its collection page but their detail pages could not be fetched. Mission's conflicting CPU description is not used for recommendation scoring. Stock must be reconfirmed with each retailer.

Verification: 115 backend regression tests and 10 frontend interaction tests; production frontend build. The comparison smoke command exercises actual HTTP through Nginx → FastAPI → PostgreSQL, including search, each source's detail/offers endpoint, history, alternatives, and wrong RAM/storage rejection:

```sh
docker compose up --build -d --wait
docker compose exec -T backend python /app/scripts/smoke_deployment.py --url http://web:8080 --require-catalog --verify-comparisons --query 's25 ultra 12gb ram 256gb' --query 's25' --query 'Samsung A56' --query 'iPad A16' --query 'Lenovo LOQ' --query 'Samsung Galaxy A56 screen protector' --query 'iPad A16 cover'
```

See [comparison-runtime-report.json](comparison-runtime-report.json) for recorded responses. Headless Chrome was attempted but blocked by the environment's socket restrictions, so browser visual validation is not claimed. The React interaction tests verify the visible price rows and retailer URLs.

---

The earlier reports below are historical records and retain their original catalog counts.

# Real product testing — 29 October 2026

The catalog now also includes a cached [InfoTechs S25 Ultra 12/256 GB listing](https://infotechsnepal.com.np/product/samsung-galaxy-s25-ultra-12gb-ram-256gb-storage-octa-core-processor-adreno-830-6-9-dynamic-ltpo-amoled-2x-display/).
Its observed price was NPR 184,999; stock and selected color are unconfirmed. Eight
common query spellings passed against the running PostgreSQL-backed application:
[s25-search-verification.json](s25-search-verification.json). This brings the startup
snapshot catalog to eight records. The original seven-record replay below is retained
as historical evidence.

Later startup verification: the default Docker stack now passes actual HTTP checks
through Nginx → FastAPI → PostgreSQL with these seven snapshot records. See
[default-compose-smoke.json](default-compose-smoke.json). The historical replay
and failed direct retailer-transport evidence below remain separate from that result.

**Result:** eleven search scenarios passed through the real FastAPI handlers using
seven observations from real retailer pages. This is real-data replay with isolated
SQLite test storage, **not** a completed live scraper → PostgreSQL → browser run.

Retailer pages were opened with the web browsing tool; some were cached. Only factual
titles, specifications, prices, stock statements and source URLs were transcribed into
`backend/tests/fixtures/retailer_snapshots.json`. Each record has an evidence note and cache
limitations. These are not raw HTML captures. The manifest timestamp is the snapshot
recording time, not a retailer refresh time. No purchase was made.

## Observed results

| Search | API result | Observed price (NPR) | Relevant behavior |
|---|---|---:|---|
| Samsung Galaxy A56 | 2 possible smartphone matches | 71,999 each | YetiDeal and InfoTechs records remain separate because full identity is incomplete; no screen guards |
| A56 | Same 2 smartphone matches | 71,999 each | Short model query still excludes accessories |
| Samsung A56 | Same 2 smartphone matches | 71,999 each | Brand/model shorthand works |
| Samsung Galaxy A56 8GB RAM 256GB | Same 2 smartphone matches | 71,999 each | RAM and bare storage capacity interpreted separately |
| iPad A16 | 1 tablet | Unavailable | 128/256/512 GB options do not resolve to a selected price; cases excluded |
| Lenovo LOQ | 1 laptop | 187,999 | Family-only query includes LOQ 15; stock remains unknown |
| Samsung Galaxy A56 screen protector | 1 accessory | 671 | Explicit protector query returns the protector, never a phone |
| iPad A16 cover | 1 possible accessory match | 4,499 | Current displayed price retained; selected iPad 10.2 option conflicts with title, and compatibility is flagged in specs |
| Logitech Combo Touch iPad | 1 keyboard-case accessory | 34,000 | Not classified as an iPad tablet |
| iPhone 16 Pro Max 256GB | 0 matches, 0 alternatives | — | No fabricated listing; storage alone cannot justify another phone recommendation |
| Wireless headphones | 0 matches | — | Not misclassified as a smartphone because of the word “phone” |

All offers above have `freshness=unverified_snapshot`, never `recent`. Unknown stock
does not enter the in-stock minimum price. A separate test confirms a phone query
with a maximum NPR 1,000 returns neither the NPR 671 screen guard nor an accessory
alternative. Detail and history routes also passed for each returned real product.
Original source links remain available in the UI and machine-readable report.

Actual API response excerpts: [real-product-search-results.json](real-product-search-results.json).
The test writes this file from responses; it is not a hand-written expected-results file.

## Source evidence

- A56: [YetiDeal product](https://yetideal.com/products/samsung-galaxy-a56-5g-8gb-ram-256gb-storage-120hz-super-amoled-50mp-camera)
  and [InfoTechs product](https://infotechsnepal.com.np/product/samsung-galaxy-a56-5g-256gb-octa-core-high-performance-8gb-ram-256gb-storage-6-7-inch/).
  YetiDeal explicitly said in stock; InfoTechs' Buy Now button alone did not establish stock.
- [Oliz iPad A16](https://www.olizstore.com/product/apple-ipad-a16-11%22): multiple capacity
  options, no resolved positive price for a chosen option. No price was invented.
- [InfoTechs Lenovo LOQ](https://infotechsnepal.com.np/product/lenovo-loq-15-i5-13450hx-16gb-ram-512gb-ssd-rtx-4050-15-6-inch/):
  opened product-page price used instead of a conflicting older search snippet or crossed-out price.
- [Daraz screen protector](https://www.daraz.com.np/products/3pcs-protective-film-for-a34-a54-a16-a15-a36-a55-a56-a25-a35-screen-protector-tempered-glass-i512933797.html):
  selected Galaxy A56 option, no confirmed stock.
- [Daraz ESR case](https://www.daraz.com.np/products/esr-ipad-a16-case-ipad-11th10th-generation-case-20252022-vertical-stand-cover-multi-stand-angles-ultra-stable-cover-with-pencil-holder-i389150118.html):
  current 4,499 differs from future promotion 4,454 and old 5,499. Selected-size/title conflict retained.
- [Oliz keyboard case](https://www.olizstore.com/product/logitech-combo-touch-for-ipad-11-%28a16%29-and-ipad-10.9-%2810th-gen%29):
  product identity checked on its page; 34,000 price observed in the retailer's
  [accessory collection](https://www.olizstore.com/collections/ipad-accessories-price-in-nepal).

## What could not run

The configured adapter's direct attempt stopped at DNS resolution before any retailer
HTML was downloaded. See [retailer-transport-attempt.json](retailer-transport-attempt.json).
The networked API acceptance command exited 1 with a connection error:
[live-verification-attempt.json](live-verification-attempt.json). Docker daemon access
was denied. These failures are retained, not converted into successful fixture tests.

The WooCommerce parser's regression HTML is **constructed DOM contract data**, not a
saved response from InfoTechs. It tests current-versus-old price, related-product price
isolation, Nepali currency markers, explicit stock, variant ambiguity and conflicting
specs. Actual selector correctness remains a deployment acceptance requirement.

## Repeat the checks

```bash
cd backend
DEALPAL_REAL_REPORT=../docs/real-product-search-results.json .venv/bin/python -m pytest -q
```

For true live verification, follow [deployment.md](deployment.md). The live checker
requires recent fetched prices for the A56 and LOQ; the snapshot importer cannot
satisfy it. Inspect the resulting browser pages and exact retailer options before
claiming live coverage or publishing the service.
