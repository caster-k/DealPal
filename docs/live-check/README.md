# Authorized live shopper verification — 2026-11-16

The session permission policy was changed to permit elevated Docker/network work. The complete local stack ran on **http://localhost:8088**; port 8080 was already occupied by another service.

All three queries below were submitted through the actual Chromium search form. Responses passed through Nginx, FastAPI and PostgreSQL. Retailer responses were not mocked. Homepage loading made zero API requests.

| Shopper query | Visible results | Observed listed prices | Retailer |
| --- | ---: | --- | --- |
| powerbank 20000mah | 1 | NPR 13,000 | Oliz Store |
| Lenovo LOQ | 3 | NPR 165,000, NPR 198,000, NPR 218,000 | Maxell Computer |
| powerbank 5000mah | 2 | NPR 2,500, NPR 7,100 | Oliz Store |

These are observations at the recorded check times, not guaranteed future prices or market-wide cheapest offers. The 20,000mAh power bank exposes 100W USB-C output; its stock is unconfirmed and the UI says so. Laptop configurations have distinct CPUs/GPUs and are not treated as identical products.

**Evidence:** [full API/browser results](browser-live.json), [collection outcomes](collection-jobs.json), [20,000mAh screenshot](search-1.png), [laptop screenshot](search-2.png), [5,000mAh screenshot](search-3.png).

## Source outcomes and fixes

- Maxell: three Lenovo LOQ product-page observations; partial status remains because other candidate pages could not be parsed.
- Oliz: public collection HTML embeds product identities in `__NEXT_DATA__`; the scoped adapter discovers matching links and verifies prices on each product page. It rejects unknown currencies, URL/identity conflicts and unresolved variants.
- Hukut and ITTI: no accessible matching product data for these queries. Their integrations are not claimed complete.
- Observed Hukut/Maxell robots policies disallow `/search`; ITTI disallows `/api/` and `/_next/`. These paths were not bypassed. Robots checks precede all fetched content pages.
- Fixed `powerbank` versus `Power Banks` discovery, irrelevant adapter/blog matches consuming the page budget, and comma-separated capacities such as `20,000 mAh`.

## Executed verification

- 219 backend tests passed against an isolated real PostgreSQL database with the rebuilt production dependencies.
- Eight Chromium desktop/mobile regression journeys passed. Those regression journeys use fixture responses; the three live searches above use actual responses.
- Fifteen local HTTP security probes passed: headers, secret-file isolation, admin routing, invalid input, cross-origin requests and SQL-shaped input.
- npm audit: zero reported vulnerabilities. Python image audit: no known vulnerabilities after upgrading certifi, soupsieve, pip and setuptools. This does not certify absence of all security flaws.
- Default Docker build/start, migrations, frontend assets, API health and empty startup passed.

## Final data state

The original 14 cached snapshot products were backed up privately to `backups/before-live-check-20261116.dump`, then cleared before testing. After capturing this report, test products/jobs were cleared again; the final catalog is empty and only the four seed configurations remain. The isolated PostgreSQL test database was also removed. Reports and screenshots are evidence files only; application startup never imports them.

The website remains available on port 8088. The private `.env` records this local port; server deployment still uses its own `.env.production`. Public HTTPS, external penetration testing, broader source coverage and backup restoration remain deployment work.

## Explicit rerun

From `frontend/`, with the local stack running:

```bash
DEALPAL_BASE_URL=http://127.0.0.1:8088 node scripts/live-check.mjs 'powerbank 20000mah' 'Lenovo LOQ' 'powerbank 5000mah'
```

This command makes real shopper requests and populates requested observations. It requires explicit queries, uses no default product list and is never run on startup or a timer.
