# Broader retailer discovery and parsing

Date: 20 November 2026. Status: proposed implementation plan; application code is unchanged by this document.

Implementation follow-up, 22 November: shared discovery, graph/DOM parsing,
ten-worker lookup, per-source cache expiry and measured source budgets are now
implemented. Three uncached browser searches returned fresh prices across seven
retailers. See [implementation and evidence](../docs/retailer-coverage-20261122/README.md)
for the exact scope, tests and remaining limitations. The optional rendering,
sitemap/feed and incremental-job proposals below remain future work.

## Goal and realistic scope

Make DealPal work across many accessible electronics storefronts without writing an entirely new scraper for each domain. Use a shared collector, reusable storefront parsers and small, verified retailer profiles. Start by making the existing ten sources measurable and reliable before adding more domains.

“Almost every website” is an aspiration, not an acceptance claim. Retailers differ in access rules, page formats, JavaScript requirements, variants and availability. Some will need a dedicated adapter or an agreed product feed; some will remain unsupported. A configured homepage is not proof of a working integration. Keep configured, attempted, verified and unsupported coverage separate.

This plan extends the [existing search recommendations](suggestion.md). Preserve correct matching, observed prices, history and query-triggered collection. Do not hardcode ASUS TUF A15 product URLs or prices as the solution.

## What the fresh live test established

The uncached `asus tuf a15` browser search checked all ten sources in about 33 seconds. It returned one direct product result, from Maxell at NPR 149,000. Maxell's job imported five observations; that is not five distinct direct matches or five retailers.

Evidence: [browser report](../docs/asus-tuf-a15-live-20261120-fresh/browser-live.json), [retailer diagnostics](../docs/asus-tuf-a15-live-20261120-fresh/retailer-diagnostics.json), [screenshot](../docs/asus-tuf-a15-live-20261120-fresh/search-1.png).

| Retailer | Observed outcome | Next investigation or change |
| --- | --- | --- |
| Maxell | Matching price returned; no recorded collection errors | Preserve this as a regression baseline. Check deduplication separately from imported-observation counts. |
| Hukut | `no_supported_matches` | Capture permitted homepage/category content and trace candidate discovery. Earlier evidence records unavailable homepage product links; do not assume today's cause without a fresh trace. |
| ITTI | `no_supported_matches` | Inspect the public page data against the existing Flight-data adapter. Distinguish absent candidates from extracted products rejected by matching. |
| Oliz | `no_supported_matches` | Inspect query-relevant collections and existing embedded-data discovery. Do not assume this retailer carries the requested laptop. |
| Bigbyte | Unsupported format on a TUF A14 page, then time budget exhausted on another product URL | Improve candidate ranking and inspect the existing WooCommerce parser against captured markup. The A14 page shows budget spent on a different model. |
| Mudita | Search URL denied by robots; permitted category attempt reached the time limit | Continue only through permitted navigation. Measure category costs and inspect product markup; extending time cannot make the blocked search route usable. |
| Nagmani | `no_supported_matches` | Inspect search/category links, product-page detection and structured data. The current reason does not identify which step lost the listing. |
| NeoStore | Time budget exhausted at a discovered AJAX search URL | Check response type and discovery strategy. If it returns supported public JSON, use an explicit discovery decoder; an HTML-only parser may be inappropriate. This is a hypothesis pending capture. |
| Megatech | `no_supported_matches` | Trace candidate selection and page detection before selecting a platform adapter. |
| InfoTechs Nepal | Time budget exhausted at the search URL | Measure HTTP, retries and rate-limit waits; then inspect search results and product markup. |

The existing browser runner marks this search as passed because it finds at least one recent price and the UI works. That is an application-flow pass, not a ten-retailer coverage pass. Empty results alone do not establish absence of stock.

## 1. Make failures explain exactly what happened

Extend diagnostics before increasing crawl volume. Give each submitted lookup an ID and associate every retailer job, candidate and rejection with it. Record source start/end times around actual collection: current job timestamps are assigned after `future.result()`, so they do not measure the retailer's collection duration.

Record bounded counters and timings for robots checks, fetches, redirects, discovered candidates, visited pages, detected product pages, parser attempts, validated offers, matching rejections and duplicates. Separate HTTP time, retry sleep, retailer-required spacing and parsing time. Record the strategy and adapter version used.

Replace the single catch-all `no_supported_matches` diagnostic with specific internal outcomes such as no candidates, candidate limit reached, unsupported page type, unsupported product markup, no usable offer, ambiguous variant and model/specification mismatch. The current code can skip a page at product detection or reject a parsed listing during matching and still end with the same generic discovery message.

Keep shopper messages brief, but accurate. For example, Mudita had both a blocked search route and a timed-out category attempt; do not describe the entire retailer as inaccessible merely because one route was denied. Preserve the complete reasons in the audit. Capture small, sanitized, permitted page fixtures for developer investigation; do not expose credentials, private addresses or full response bodies in the shopper API.

Primary files: [scrapers.py](../backend/app/scrapers.py), [live_search.py](../backend/app/live_search.py), [models.py](../backend/app/models.py), [SearchPage.tsx](../frontend/src/SearchPage.tsx).

## 2. Give discovery a strategy separate from product parsing

Extend the source profile beyond the current single `adapter` setting. A retailer may need one strategy for search results and a different parser for product pages. Introduce fields only as their behavior is implemented and tested; do not add unused configuration options.

| Profile capability | Purpose |
| --- | --- |
| Discovery strategy and reviewed category entry points | Use the site's actual navigation or documented public search behavior. |
| Product detection and parser selection | Support JSON-LD, embedded data or scoped DOM without assuming one format fits every source. |
| Canonical host and explicitly reviewed host aliases | Handle verified redirects without unrestricted cross-host crawling. |
| Page, candidate, response-size, deadline and retry budgets | Adapt to measured source behavior within a hard overall limit. |
| Optional rendering or feed capability | Enable only where the implementation and access path have been verified. |
| Verification date and coverage status | Distinguish a configured source from one with passing live evidence. |

Use this discovery order where supported: previously observed relevant product URLs, real retailer search forms, relevant category navigation, and public embedded product identities. Previously observed URLs are candidates only: fetch them again for fresh prices, preserve stale labels when refresh fails, and never insert fixture URLs at startup.

Fix candidate ordering across the entire queue. Currently each page ranks its links, then appends them to a FIFO queue. A strong product discovered on a search page can remain behind weaker homepage links. Prefer candidates with the requested model/family and product identity; retain a small category-navigation allowance so a link labeled only “ASUS” can still lead to TUF A15. Never reject all broad category links just because their text lacks the full query.

Use model-aware evidence to lower the priority of A14/A16 products during an A15 search. A generic shared token such as ASUS or TUF is not enough to treat a product as the requested model. Avoid fetching irrelevant products solely to discover afterward that they do not match.

Normalize search submissions using actual form semantics. The earlier Bigbyte diagnostic includes repeated `post_type`, `dgwt_wcas` and `s` parameters. Investigate the action query, hidden fields and selected search field; emit the search field once and avoid proven duplicate control parameters. Preserve repeated parameters when the form legitimately uses them. Stop rediscovering equivalent search URLs as new work.

Keep query pages separate from product pages. A discovered AJAX response needs content-type-aware handling and a verified response contract; it must not be treated as arbitrary JSON containing trusted prices. Use its product identities as discovery evidence, then validate a matching product offer.

Primary files: [sources.json](../docs/sources.json), [scrapers.py](../backend/app/scrapers.py), [urls.py](../backend/app/urls.py), [itti.py](../backend/app/itti.py), [oliz.py](../backend/app/oliz.py).

## 3. Reuse parsers while keeping product and variant identity strict

Implement a deterministic parser registry with capability checks and explicit failure reasons. A parser that cannot handle a format may fall back to another verified parser. A parser that detects conflicting prices, identity or variants must not be overridden by a weaker fallback just to obtain a number.

1. Improve structured-data parsing. Support verified Product/Offer structures, graph references and product attributes. When several Product nodes exist, select the one tied to the canonical page and requested variant instead of rejecting the page solely because related products appear in its graph. If identity remains ambiguous, reject it. Schema.org documents the relevant [Product](https://schema.org/Product) and [Offer](https://schema.org/Offer) fields; support still needs fixture evidence for each layout.
2. Reuse storefront parsers. The repository already has `parse_woocommerce`; none of the six new sources selects it. Inspect actual markup before switching a source. Add shared platform support only when multiple captured sites justify it; do not infer WooCommerce, Magento or Shopify from a URL alone.
3. Extend public embedded-data parsers. Build on ITTI and Oliz rather than executing arbitrary script text. Validate framing, canonical identity, SKU, currency and selected variant. Reject incomplete or conflicting data.
4. Add scoped DOM extraction for remaining reviewed layouts. Read the main product title, offer area and specification table. Exclude related products, navigation, monthly installment amounts, crossed-out prices and unrelated discounts. Do not search an entire page for the first currency-like number.

Align product-page detection with the parser registry. Currently the generic gate recognizes Product JSON-LD or `h1.product_title`, with special cases for ITTI/Oliz. Adding a new DOM parser alone will not help if this earlier gate discards its pages.

Normalize every accepted observation through the existing `ParsedListing` validation and matching pipeline. Keep missing specifications unknown. Require currency evidence; do not assume every “Rs” amount is NPR merely because the source was configured for Nepal. Keep distinct RAM/storage/GPU variants separate. A price range or AggregateOffer minimum is not a verified selected configuration. Preserve out-of-stock and unknown-stock labels.

Primary files: [scrapers.py](../backend/app/scrapers.py), [retailer_parsers.py](../backend/app/retailer_parsers.py), [schemas.py](../backend/app/schemas.py), [understanding.py](../backend/app/understanding.py), [ingestion.py](../backend/app/ingestion.py).

## 4. Fix latency without making shoppers wait for every retailer

Measure first, then tune each source. The shopper path has a 20-second source budget; the 240-second `COLLECTION_BUDGET_SECONDS` constant applies to non-query collection. Changing that constant alone will not fix these searches. Avoid repeated search pages and irrelevant candidates before raising limits.

Ten stores run through four worker threads. Three near-20-second batches already approach the proxy's 60-second lookup timeout, even before overhead. Simply raising source budgets can turn partial collection failures into failed HTTP requests. Preserve retailer delays and Retry-After; reducing required waits is not a performance fix.

For longer checks, propose a submitted-query job with an immediate ID and incremental per-retailer results. Poll that job or stream updates; finish each store independently and show pending, partial and completed states accurately. Process completed futures as they finish instead of waiting in source order, while keeping database writes out of shared worker-thread sessions.

Keep the initial version small: bounded query jobs and a single worker are sufficient for the current local deployment. Do not introduce a distributed queue merely to add six sources. If multiple workers are later needed, move cooldowns, job ownership and deduplication into shared storage first. Define job expiry, cancellation, shutdown and abandoned-query behavior so hidden work cannot continue indefinitely.

Cache results per query/source with bounded TTLs and clear freshness. The current whole-query cache uses five minutes if any retailer imports a listing, so Maxell's success also caches other stores' failures for five minutes. Consider shorter failure TTLs without bypassing source cooldowns or Retry-After. Include relevant profile/parser version changes in cache invalidation.

Primary files: [live_search.py](../backend/app/live_search.py), [main.py](../backend/app/main.py), [api.ts](../frontend/src/api.ts), [SearchPage.tsx](../frontend/src/SearchPage.tsx), [nginx.conf](../frontend/nginx.conf).

## 5. Add broader discovery options only where needed

These are proposed extensions, not capabilities of the current collector. The current requirements explicitly exclude sitemap crawling and retailer JavaScript execution. Update [prompt.md](../prompt.md) and [data_sources.md](../docs/data_sources.md) as part of any implementation that adopts these extensions; do not silently change those boundaries.

**Bounded sitemap discovery:** optionally use retailer-advertised or reviewed sitemap URLs after an explicit query when ordinary navigation fails. Sitemaps enumerate URLs and may use sitemap indexes; they do not establish a current product price. See the [Sitemaps protocol](https://www.sitemaps.org/protocol.html). Limit index depth, documents, decompressed bytes and candidate count, filter URLs for the query, disable external XML entities, and check each destination before fetching. Do not scan entire catalogs or preload them on startup. Reuse bounded URL metadata only after requested discovery.

**Browser rendering:** consider Playwright only for sources whose permitted public pages require rendering after static extraction has been proven insufficient. Playwright supports network inspection and routing through its [network APIs](https://playwright.dev/python/docs/network). Run rendering in a bounded, isolated worker. Enforce destination and robots policies for navigation and subrequests, block unnecessary resources and service-worker bypass paths, and preserve DNS/private-address protections at the network layer. Browser URL interception alone does not replace the current pinned transport's protections. Review required asset hosts explicitly; a browser must not silently gain unrestricted API/CDN access. Do not use rendering to bypass login, CAPTCHAs or blocked routes.

**Retailer feeds and documented APIs:** prefer an agreed structured feed when a retailer offers one. Public storefront requests are not automatically a stable API contract. Record allowed endpoints, schemas, identifiers, freshness and access limits; keep feed observations subject to the same validation and variant rules.

**External search:** consider it only as an optional, separately specified link-discovery service if on-site discovery cannot meet the goal. Search snippets must never supply prices. This changes the current no-external-search requirement and introduces additional availability, freshness and service-cost dependencies; it is not the first fix.

Retain robots enforcement, public-IP validation, bounded retries and source allowlists throughout. Review redirects one hop at a time, validating destination identity and access before fetching. Do not allow shoppers to supply arbitrary crawl URLs.

## 6. Deliver in small, verifiable stages

| Stage | Deliverable | Stop condition |
| --- | --- | --- |
| 1: Explain failures | Query-linked traces, counters and permitted fixtures from failed sources | Each failure has a specific stage and reason; timing measures actual work. |
| 2: Improve shared discovery | Queue-wide ranking, correct search forms, product detection shared with parsers | Known accessible reference URLs are found without hardcoded product seeds or wrong-model substitutions. |
| 3: Add verified extraction | Reuse WooCommerce where proven; extend JSON-LD and existing public-data adapters; add small DOM profiles as needed | Each newly supported source passes captured positive/negative cases and a fresh live product check. |
| 4: Improve completion behavior | Per-source cache behavior and, if measured latency requires it, incremental query jobs | Slow sources do not hide successful results or cause proxy timeouts; limits and cancellation still work. |
| 5: Expand beyond static pages | Optional bounded sitemap/rendering/feed paths and updated requirements | Each enabled path has source-specific evidence, resource limits and access-policy tests. |

Start with Bigbyte, InfoTechs and NeoStore's measurable failures, plus discovery traces for ITTI and Nagmani. Treat this as an investigation order, not a prediction that all five will yield TUF A15 offers. Keep Maxell passing throughout. For Hukut/Mudita, distinguish permitted navigation opportunities from routes that must remain blocked. Do not add more seeds as a substitute for completing these stages.

## Acceptance and proof

Create a per-retailer reference set before claiming coverage: at least one independently checked accessible product, a model query, an exact-configuration query, a different model and a negative/unsupported case. Choose a real product carried by that store; ASUS TUF A15 cannot be the sole benchmark for every retailer. Record source URL, selected variant, observed price/currency/stock and capture time. Reference fixtures remain tests, never startup catalog data.

Keep parser tests offline and deterministic. Cover related-product contamination, multiple Product/Offer nodes, unavailable prices, sale versus installment amounts, currency ambiguity, variant conflicts, duplicate form fields, redirects and newly supported markup. Verify zero retailer requests on startup/homepage/typing and continued robots, DNS and rate-limit enforcement.

Run paced live checks separately. Require `cache_hit: false` for fresh-collection claims, record all ten statuses, and preserve raw diagnostics with the browser report. Verify displayed offers against the product pages observed in that run. A blocked source is a documented limitation, not a coverage success. Out-of-stock or absent products must not be forced into a successful-price result.

Report distinct measures: configured sources, sources attempted, sources with verified supported formats, discovered accessible reference listings, correctly extracted offers, false matches, duplicates, first-result latency, completion latency and requests per source. Calculate discovery coverage against the independently verified accessible reference set, not against all products on the internet. Distinguish parser failures from access-denied exclusions.

Extend [live-check.mjs](../frontend/scripts/live-check.mjs) with a separate coverage assertion/report; preserve its existing UI smoke-test meaning. The current “at least one recent price” gate must not be presented as broad retailer success. Avoid using `.product-card` count as the direct-match count: the saved test had nine visible cards but one direct result, because other displayed groups are included.

Completion for the first implementation slice: the targeted failed sources have evidenced outcomes; supported reference listings are discovered and extracted correctly; existing matching and access regressions pass; fresh browser results and limitations are saved. Broader support should then grow through additional verified profiles, not a promise that every website works.
