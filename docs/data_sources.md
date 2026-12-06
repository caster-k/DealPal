# Data sources

The operational configuration contains only these enabled, shopper-triggered seeds:

| ID | Homepage |
| --- | --- |
| hukut | https://hukut.com/ |
| maxell | https://www.maxell.com.np/ |
| itti | https://itti.com.np/ |
| oliz | https://www.olizstore.com/ |
| bigbyte | https://bigbyte.com.np/ |
| mudita | https://mudita.com.np/ |
| nagmani | https://nagmani.com.np/ |
| neostore | https://www.neostore.com.np/ |
| megatech | https://www.megatech.com.np/ |
| infotechs | https://infotechsnepal.com.np/ |

Each `urls` list is empty. No product URL, catalog snapshot or synthetic price is
loaded at startup. `docs/sources.json` is copied into the backend image, so rebuild
when changing it. Seeds express configured discovery scope, not a partnership or
proof that a live parser works.

The six additional seeds use the generic JSON-LD adapter. Their homepages were
identified on 2026-11-20; product retrieval has not been verified. Mudita returned
HTTP 403 during the homepage check. Each source still reports its actual lookup
result, including blocked access or unsupported markup.

## After a shopper submits a query

1. Fetch robots.txt using `DealPalBot/0.1`. Missing, blocked, redirected, invalid or
   challenge responses stop the source. Apply user-agent rules, longest match,
   Allow ties, wildcards, end anchors, Crawl-delay and Request-rate.
2. Fetch only permitted same-host HTTPS pages. Discover actual GET search forms
   and query-related links. Remove known tracking parameters. Preserve functional
   search parameters. Do not crawl sitemaps or unrelated category inventories.
3. Extract supported Product JSON-LD, or the reviewed Oliz product-page data embedded
   in `__NEXT_DATA__`. Collection data supplies links only; prices come from product pages. Match the shopper's category, model and
   requested specifications before storing observations. Homepages never become
   product listings. Incomplete configurations remain possible matches.
4. Show price, available specifications/short description, retailer, source link,
   stock status and checked time. A blocked or unsupported source reports its
   status; it does not prove the retailer lacks the product.

Limits: ten configured sources, four concurrent source checks, one active lookup
process-wide, sequential per-store requests,
minimum two-second spacing (or longer retailer rules), eight content pages per
source, two link hops, 200 candidates, two-megabyte responses, bounded retries,
five-second HTTP timeouts and a twenty-second source budget checked before waits
and while reading. OS DNS and an in-flight operation can exceed that budget.
Long Retry-After values suppress subsequent queries for that store in the worker.

Prices are persisted only following a requested lookup. The short query cache is
bounded to 128 entries; successful checks last five minutes and empty checks thirty
seconds. There is a minimum ten-second source cooldown. Keep one worker/replica;
these locks and cooldowns are process-local. Do not restart to bypass a retailer's
requested delay.

## Access and coverage limits

Robots compliance does not grant a license or imply compliance with all site terms.
The source manifest records the requested scope; the operator remains responsible
for retailer access terms. An earlier review recorded restrictive public-display
terms for Hukut; no new terms review or permission grant is claimed here. Disable a
source when its terms do not allow the intended use, or arrange permitted access.

The generic adapter requires accessible server-rendered links and Product JSON-LD.
Oliz also uses a scoped public HTML-data adapter: it reads only matching collection
product identities, follows `/product/<slug>` under the same robots/page budget,
checks page identity/currency and rejects unresolved variants. It does not call
private APIs or execute retailer JavaScript. Comma-separated capacities are parsed
correctly, and `powerbank` finds `Power Banks` navigation.

Authorized real browser tests returned Maxell Lenovo LOQ prices and Oliz power-bank
prices. Hukut and ITTI returned no accessible matching products for those tests.
The observed Hukut/Maxell robots files disallow `/search`; ITTI disallows `/api/` and
`/_next/`. Those restrictions were not bypassed. Successful Maxell discovery used
public product links; Oliz used permitted collection and product pages. See
[live test evidence](live-check/README.md). This is limited coverage, not proof that
all products or all configured stores work. Unsupported JavaScript-only paths remain
unavailable, and retailer markup may change.

Old reports and test fixtures contain historical observations solely for regression
coverage. They are not the runtime catalog and are not imported by either Compose
stack. Never present those historical reports as present-day price verification.
