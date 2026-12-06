# DealPal parallel retailer search — 1 December 2026

DealPal already used ten retailer workers. This change reduces the work before useful results become visible: known compatible product URLs are fetched first, each validated page is committed immediately, and the two 45-second source budgets are reduced to 20 seconds. All ten workers remain independent; database writes stay on one thread.

## Measured before and after

| Product | First fresh price before (s) | After (s) | Lookup before (s) | After (s) |
|---|---:|---:|---:|---:|
| ASUS TUF A15 | 27.87 | 9.34 | 44.46 | 20.65 |
| Lenovo LOQ | 17.89 | 9.61 | 46.19 | 18.90 |
| HP Victus 15 | 23.62 | 8.21 | 48.64 | 18.52 |
| Acer Swift Go 14 | 25.75 | 13.60 | 43.31 | 20.03 |
| MacBook Air M3 | 13.54 | 9.08 | 45.26 | 15.92 |

Median first-fresh-price response: **23.62s → 9.34s** (60.5% lower). Median completed lookup: **45.26s → 18.90s** (58.2% lower).

All five updated searches launched all ten retailer checks, with a measured peak of ten overlapping workers in each search. All 50 checks have new database job records. No query used a previous lookup job as evidence. All five Chromium submissions and final catalog responses returned HTTP 200, with no browser runtime errors.

![Ten concurrent retailer checks for each product](retailer-timeline.svg)

## Coverage and freshness

| Product | Matching configurations before / after | Retailers with fresh matching prices before / after | Start spread after (ms) |
|---|---:|---:|---:|
| ASUS TUF A15 | 1 / 1 | 1 / 1 | 132.29 |
| Lenovo LOQ | 9 / 9 | 4 / 5 | 37.24 |
| HP Victus 15 | 2 / 2 | 2 / 2 | 359.48 |
| Acer Swift Go 14 | 3 / 3 | 2 / 2 | 18.85 |
| MacBook Air M3 | 3 / 3 | 1 / 1 | 18.06 |

All direct results remain subject to their identity/stock labels. Matching counts include previously observed catalog data; the fresh-retailer count requires a positive price timestamp at or after that query started. Out-of-stock listed prices can qualify as fresh observations.

## All ten websites

| Retailer | TUF A15 | LOQ | Victus 15 | Swift Go 14 | MacBook Air M3 |
|---|---|---|---|---|---|
| Hukut | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported |
| Maxell Computer | completed; 3 imported | completed; 3 imported | completed; 5 imported | unavailable; 0 imported | completed; 4 imported |
| ITTI | unavailable; 0 imported | partial; 5 imported | completed; 1 imported | unavailable; 0 imported | unavailable; 0 imported |
| Oliz Store | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported | completed; 12 imported |
| Bigbyte IT World | completed; 6 imported | partial; 4 imported | completed; 4 imported | partial; 1 imported | partial; 5 imported |
| Mudita Store | unavailable; 0 imported | partial; 1 imported | partial; 2 imported | partial; 1 imported | unavailable; 0 imported |
| Nagmani | completed; 4 imported | partial; 5 imported | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported |
| NeoStore | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported |
| Megatech | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported | unavailable; 0 imported |
| InfoTechs Nepal | partial; 5 imported | partial; 5 imported | completed; 6 imported | completed; 5 imported | completed; 3 imported |

Imports include related configurations; they are not a count of exact query matches. Unavailable and partial stores remain visible.

## Validation and limits

- The complete 395-test PostgreSQL regression suite passed; see `postgresql-tests.log`. New cases cover publication before a retailer finishes, no duplicate ingestion, fresh retrieval of known links, changed configurations, remaining-time HTTP limits, and failures after publication.
- Deployed backend and source-configuration hashes match the tested files.
- The same five queries ran before and after on the retained catalog. The baseline process could have warm navigation/robots caches; the updated process started with empty in-memory caches. Store response times can change. These are observed results, not a controlled load benchmark or a guarantee for new products.
- A shorter source budget and three prioritized known URLs can reduce discovery breadth within the existing eight-page cap. The table above reports fresh matching coverage alongside speed.
- Source budgets bound collection work; DNS, parsing and database handling can add completion overhead. Robots rules, request spacing, Retry-After, hostname restrictions and existing matching rules remain active.
- First-fresh-price timing uses browser API responses, not DOM paint. The UI retains its existing 1.5-second polling interval.
- Five products were tested sequentially, with all ten retailers checked concurrently for each product.

Raw evidence: `before/browser-live.json`, `after/browser-live.json`, their screenshots, `jobs.json`, `summary.json`, and `retailer-timeline.svg`.
