# Suggestions to improve DealPal search

Based on the local live tests performed on 16 November 2026. The recommendations below are retained as the original rationale; implementation status and validation are recorded here.

## Multi-retailer implementation — 22 November 2026

The shared discovery/parser and concurrency follow-up is implemented locally.
Fresh browser searches returned prices from four retailers for ASUS TUF A15,
six for Lenovo LOQ and four for Apple MacBook Pro (seven distinct stores across
the sample). See [implementation, evidence and limitations](../docs/retailer-coverage-20261122/README.md).
The historical proposals and results below retain their original dates and scope.

## Retailer coverage follow-up — 20 November 2026

The latest uncached ASUS TUF A15 check attempted all ten configured retailers but returned a direct matching price only from Maxell. Adding seed URLs did not establish working integrations for the other stores.

See the [broader retailer discovery and parsing plan](retailer-coverage-plan.md) for the per-store evidence, shared discovery and parser changes, time-budget fixes, optional rendering/sitemap/feed extensions, implementation order and coverage acceptance criteria. This follow-up is a proposal; it does not mark those changes as implemented. The historical results below retain their original scope.

## Implementation status

The search changes are implemented in the local project. See the [implementation and rollback notes](../docs/search-improvements/README.md) and [before/after live results](../docs/search-improvements/results.md). Original baseline reports remain unchanged.

| Recommendation | Implemented behavior |
|---|---|
| Model identity and categories | Processor words no longer satisfy laptop model terms; laptop features, replacement accessories and desktops are distinguished. |
| Duplicate offers | Shared URL normalization removes known tracking/search noise while preserving variants. Three existing duplicate offers were archived locally with a guarded rollback manifest; history was retained. |
| Specifications | Additional CPU formats and compact/DDR memory forms are extracted conservatively, with field evidence and strict handling of unknown requested specifications. |
| Source diagnostics | Failures retain safe stage/reason codes; discovery pages are separate from product parsing. |
| Retailer support | ITTI public page data and Oliz encoded URLs/named variants are supported. Hukut remains unsupported within permitted access. |
| Broad searches | Model-name queries, harmless aliases, explicit typo suggestions and refinements using observed specifications are supported. |
| Ranking and cards | Identity, stock and freshness precede price; compact cards expose source links, timestamps and expandable details. |
| Waiting and request behavior | An explicit submission reads cached observations immediately and then refreshes after the bounded retailer lookup. Typing and homepage load do not fetch products. |
| Local lifecycle | `./run.sh` stays attached; Ctrl+C stops the local stack and preserves volumes. `--detach` explicitly keeps it running in the background. |

Coverage is still bounded. Unsupported markup, missing specifications and inaccessible pages can produce empty or incomplete results. A broad model-name match does not certify a particular configuration. No production deployment was performed.

## What the original baseline tests established

| Test | Observed result |
|---|---|
| 50 laptop model-name searches | 6 returned prices; 44 were empty; only 2 searches had listed in-stock offers. |
| 5 randomly selected brand-and-model searches | HP Victus, Lenovo LOQ and Acer Nitro V 15 returned prices; MSI Modern 14 and Apple MacBook Pro were empty. Only Lenovo LOQ had listed in-stock offers. |
| Retailer coverage | All returned prices in these runs came from Maxell. Hukut, ITTI and Oliz supplied no usable matching products. |
| Application stability | No browser JavaScript errors; all recorded search-result HTTP responses were 200. |
| Search correctness | Wrong HP model matches, duplicate listings, incorrect product categories and missing structured specifications were observed. |
| Response time | The 50-query audit had a median search time of approximately 17.8 seconds, excluding deliberate pauses between test queries. |

HTTP 200 is not evidence that search found the right product. Empty results do not prove that a retailer lacks the model. These were model-name searches: the representative CPU/RAM/storage ranges supplied alongside the 50 names were not submitted as exact filters.

Evidence:

- [50-query report and screenshots](../docs/laptop-audit-2026/README.md)
- [Reviewed matching and extraction failures](../docs/laptop-audit-2026/findings.md)
- [Retailer diagnostics](../docs/laptop-audit-2026/retailer-diagnostics.json)
- [Five random searches](../docs/random-laptop-check/README.md)

## Requirements to preserve

- Start a fresh deployment with no product or price data; keep only the ten retailer seeds configured.
- Fetch products only after an explicit user search. No startup crawl, scheduled catalog preloading, speculative search or fetching while the user types.
- Keep the seed-configuration list out of the homepage.
- Continue enforcing robots.txt, crawl delays, Retry-After, source allowlists and bounded request budgets. An inaccessible source must remain unavailable; do not bypass its restrictions.
- Show observed prices, a few useful specifications, stock status, the observation time and the retailer link. Never fill missing facts with guesses.
- Validate changes through local `./run.sh` first. Production deployment is a separate action.

## Priority 1: Make returned results trustworthy

### 1. Separate model identity from specification words

**Observed problem:** `HP OmniBook Ultra Flip 14` returned an **OmniBook X Flip 14**, because `Ultra` appeared inside `Intel Core Ultra 7` in its long title.

Extract brand, model family, model code, generation and screen-size suffix separately from CPU/GPU and other specifications. Match model words against the product identity, rather than accepting those words anywhere in a long specification title. Prefer structured retailer identity fields where reliable; use conservative title parsing when they are absent.

For a broad query such as `Lenovo LOQ`, allow multiple LOQ configurations. For `HP OmniBook Ultra Flip 14`, require the requested family. If identity is uncertain, label a result as a possible match or a separate alternative; do not present it as an exact model match. Do not silently substitute a newer or older generation.

**Likely code:** [understanding.py](../backend/app/understanding.py), [catalog.py](../backend/app/catalog.py), [scrapers.py](../backend/app/scrapers.py).

**Acceptance:** X Flip does not appear as a direct Ultra Flip match merely because its processor contains “Ultra”; distinct Lenovo LOQ configurations remain discoverable with the broad query.

### 2. Classify the product being sold, not its features

**Observed problem:** An HP laptop containing “Backlit Keyboard” in its title was classified as an accessory.

Use the primary product identity and reliable retailer category together. Expand recognition of laptop families such as OmniBook, XPS, Yoga, Surface and Cyborg. Distinguish a laptop with a keyboard from a replacement keyboard for that laptop. Do not fix this by making every title containing a laptop family a laptop: cases, chargers and replacement parts also mention those names.

**Likely code:** [product_types.py](../backend/app/product_types.py), [scrapers.py](../backend/app/scrapers.py).

**Acceptance:** The observed OmniBook listing is a laptop, while “replacement keyboard for HP OmniBook” and “MacBook Pro case” remain accessories. Existing phone, tablet and power-bank classification still works.

### 3. Deduplicate URLs without merging different variants

**Observed problem:** HP Victus and HP OmniBook appeared twice when the same product URL was imported with and without a `?q=...` search parameter.

Create one shared, retailer-aware URL normalization function. Remove fragments and parameters proven to be search/tracking noise, including the observed `q` parameter on Maxell product pages. Preserve parameters that identify an actual SKU, color, storage or other selected variant. Treat canonical links as evidence only after validating the destination and checking that variant identity is preserved.

Use normalized listing identity consistently during discovery, ingestion and lookup. Deduplicate within the same retailer first. Across retailers, group offers only when enough configuration evidence establishes that they describe the same product. Similar titles alone are insufficient.

Existing duplicates need a reviewed data migration that preserves retailer links, price observations and foreign-key relationships. Back up data and make the migration repeatable; do not clear the catalog as a substitute for fixing identity.

**Likely code:** [scrapers.py](../backend/app/scrapers.py), [ingestion.py](../backend/app/ingestion.py), [understanding.py](../backend/app/understanding.py), [offer_groups.py](../backend/app/offer_groups.py).

**Acceptance:** HP Victus produces one listing after repeated searches, and its price history remains available. Different RAM/storage variants are not merged.

### 4. Improve specification extraction and retain evidence

**Observed problems:** Core Ultra and Core 7 processors appeared in titles but not in structured fields. An MSI title containing `i5 12450H`, `16GB` and `512SSD` lost processor, RAM and storage values.

Prefer product-specific structured attributes and specification tables, then parse supported title formats. Support Core Ultra, Core 7, Ryzen AI, Apple chip names, spaced processor codes and common storage abbreviations. Keep Core 7 distinct from Core Ultra 7. Interpret ambiguous memory amounts only when surrounding context establishes RAM, storage or GPU VRAM; otherwise leave them unknown.

Record where each extracted value came from. Generic category descriptions must not override product-specific information. Conflicting values should be flagged rather than silently resolved. A missing specification must not satisfy an explicit exact-specification filter.

**Likely code:** [understanding.py](../backend/app/understanding.py), [capacities.py](../backend/app/capacities.py), [retailer_parsers.py](../backend/app/retailer_parsers.py), [oliz.py](../backend/app/oliz.py).

**Acceptance:** The observed explicit titles yield the correct CPU/RAM/storage fields; ambiguous titles retain unknown values; GPU VRAM is never mistaken for system RAM.

## Priority 2: Improve retailer coverage with useful diagnostics

### 5. Diagnose collection failures before increasing crawl volume

The recorded jobs show import failures on Maxell search pages, Oliz product pages and an Acer Nitro V16 product page. These errors need diagnosis; they are not proof that all affected retailers blocked the crawler.

Log a structured stage and reason for each failure: robots retrieval, robots denial, discovery, HTTP response, unsupported page format, identity mismatch, parsing or field validation. Retain safe field names and validation codes rather than only `ValueError`. Keep internal diagnostics out of the shopper UI and avoid logging credentials or unnecessary page contents.

Separate search/category pages used to discover links from actual product pages used to extract offers. Check whether redirects, encoded URL paths, variant selectors or page-format differences explain the observed failures before changing behavior. If redirects are supported, validate every hop against allowed public destinations and robots rules; do not enable unrestricted redirects.

**Acceptance:** Each rejected test fixture has a specific, actionable reason. A source with working access but unsupported markup is not reported internally as robots-blocked.

### 6. Add narrowly scoped retailer adapters

Improve each adapter against public product and search-page formats verified for that retailer. The existing generic JSON-LD adapter can remain a fallback. Source-specific support should handle product identity, selected variant, price/currency and availability together.

For an explicit search, discover relevant product pages using permitted retailer search forms or category links within the current request budget. Avoid spending that budget on unrelated products that share generic terms such as “Pro” or “14.” Validate extracted data before ingestion.

Use captured permitted examples for parser regression tests. Run a small, paced live check separately to verify that the current site still matches those examples. Do not loosen robots enforcement to increase the number of results. If a site cannot be supported within allowed access, report that limitation honestly.

**Likely code:** [scrapers.py](../backend/app/scrapers.py), [retailer_parsers.py](../backend/app/retailer_parsers.py), [oliz.py](../backend/app/oliz.py), [live_search.py](../backend/app/live_search.py).

**Acceptance:** Each supported retailer has at least one independently checked accessible product whose extracted identity, price and currency match its source. Unsupported retailers remain clearly identified. Higher coverage alone must not increase wrong-model results.

## Priority 3: Make broad searches and the results page more useful

### 7. Support brand-and-model queries naturally

Treat `HP Victus`, `Lenovo LOQ` and `Apple MacBook Pro` as valid broad searches. Do not require users to know RAM, storage or CPU specifications first. Normalize capitalization, harmless spacing and common aliases such as `Mac Book`/`MacBook` and `Nitro V15`/`Nitro V 15` without collapsing distinct generations or model codes.

For a typo, offer an explicit correction. Do not silently change an exact model query into a different family. Offer optional refinement chips based on actual returned specifications, rather than guessed configurations. Do not trigger retailer lookups for suggestions while the user types.

### 8. Rank by identity and availability before price

Apply explicit user requirements first. Then prioritize the requested model, reliable configuration evidence, listed in-stock offers and observation freshness. Apply the user's price sort within the eligible results. Keep out-of-stock and stock-unknown offers visible with clear labels, but do not use them to imply an available “lowest price.”

Keep alternatives visually separate and exclude them from the exact/direct match count. Same-model variants and alternative models should not be presented as the same concept. A lower price must not outweigh a known model or specification mismatch.

### 9. Simplify cards and explain empty results

Lead each card with a short product name, price, stock status and three or four useful facts, such as CPU, RAM, storage and GPU. Keep the original retailer title and extraction details in an expandable area. Show the seller link and when the price was checked.

Use a compact source-status summary with optional details. Distinguish “no matching listing found in accessible pages” from “retailer could not be checked,” cooldown, timeout and parse failure. Never say a model does not exist just because this bounded search returned zero results.

**Likely code:** [SearchPage.tsx](../frontend/src/SearchPage.tsx), [components.tsx](../frontend/src/components.tsx), [RetailerOffers.tsx](../frontend/src/RetailerOffers.tsx), [api.ts](../frontend/src/api.ts).

### 10. Reduce perceived waiting without searching ahead

After an explicit submission, show already collected matching observations promptly with their timestamps and refresh status. Keep any new retailer work bounded and tied to that submitted query. If introducing incremental updates, make clear which sources have finished; do not present partial results as a completed check.

Preserve per-source rate limits and deduplicate identical in-flight queries. Cache only actual submitted-query results and source-access decisions for appropriate bounded periods. Respect failure backoff and Retry-After. A retry must not launch concurrent work against a retailer that is still being checked.

Measure time to first usable result and time to completed lookup before choosing an implementation. Avoid adding a separate search cluster or queue until measurements justify it. PostgreSQL and the current bounded lookup flow should be improved first.

### 11. Check all ten retailers concurrently for one submitted product query

The current lookup already uses `ThreadPoolExecutor(max_workers=4)`. Make the worker limit configurable and evaluate raising it to ten, capped by the number of eligible sources. This allows all ten retailer websites to begin checking one submitted query, such as `asus tuf a15`, concurrently instead of waiting for a free slot in the four-worker pool. It does not mean submitting ten different product queries simultaneously.

Keep requests within each retailer sequential, including retries, and preserve robots rules, crawl delays, Retry-After, cooldowns and per-source budgets. Retain the existing process-wide lookup guard and query deduplication so repeated submissions cannot multiply retailer traffic. Keep database writes in the coordinating thread; do not share its SQLAlchemy session among workers. Process completed futures as they finish; publishing those results progressively also requires the incremental API/UI changes described in the [retailer coverage plan](retailer-coverage-plan.md).

More threads can reduce queueing time for network-bound checks, but do not guarantee a proportional speedup. Compare four versus ten workers using the same query set and source configuration, after normal cache expiry and cooldowns. Measure total lookup time, per-source failures, CPU/memory use and connection pressure. Use the lower setting if extra concurrency increases failures or resource contention.

**Limit:** Concurrency does not repair unsupported markup, weak discovery, blocked routes or missing listings. Implement the retailer discovery and parsing fixes separately.

**Likely code:** [live_search.py](../backend/app/live_search.py), [config.py](../backend/app/config.py).

**Acceptance:** All ten eligible retailers can run concurrently for one submitted query; per-retailer requests remain sequential and rate compliant; existing matching and database behavior is preserved; a paced live comparison demonstrates the latency and resource impact. This is a recommendation, not an implemented worker-count change.

## Implementation order and verification

1. Preserve the current reports as the baseline; add safe diagnostic reasons for the observed collection failures.
2. Fix URL duplication, model matching and category classification, with regressions reproducing the specific HP failures.
3. Improve structured specification extraction using the observed Dell, HP and MSI examples.
4. Repair retailer discovery/parsing one source at a time with permitted fixtures and small live checks.
5. Improve ranking, empty states and response timing after correctness is established.
6. Rerun the fixed five-query set, the 50-query audit and a separate unseen sample through local `./run.sh`. Record results even when there are no matches. Do not redeploy production as part of the audit.

Track these measures separately:

| Measure | What it establishes |
|---|---|
| Correct-model precision | How many returned direct matches actually belong to the requested model/family. |
| Accessible-source coverage | How many independently verified, accessible reference listings the app can discover. Empty responses alone cannot measure true market recall. |
| Duplicate rate | Whether one retailer listing is displayed more than once. |
| Specification accuracy/completeness | Whether extracted values are correct, and which fields remain unknown. |
| Price and stock fidelity | Whether the displayed offer matches the selected retailer variant and observed availability. |
| Per-source outcomes | Discovery success, parsing failure, robots denial, cooldown and network failure separately. |
| Search latency | Median and slow-case time to first result and completed check. |
| Request behavior | Zero product collection on startup/homepage load, and continued robots/rate-limit compliance. |

The first release gate should be zero known false direct matches and duplicate cards in the regression cases, correct extraction of the captured explicit specifications, and no regression in access-policy enforcement. Do not promise 100% coverage across all 50 models: some may genuinely lack accessible matching listings. Report that uncertainty instead of inventing data.

## AI is optional, not the first fix

Fix deterministic extraction, identity and collection problems before adding AI. If AI is introduced later, limit it to proposing query interpretations or explaining differences between already verified results. Validate its output against a schema and source evidence. It must not invent specifications, prices or availability, silently relax explicit requirements, or choose unapproved crawl destinations.
