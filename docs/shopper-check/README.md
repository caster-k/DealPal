# Everyday shopper verification — 2026-11-16

This report preserves the **before-fix baseline**. See
[after-hardening results](after-hardening/README.md) and the
[release status](../production-readiness.md) for the subsequent fixes.

The API returns some catalog data, but everyday search is not reliable yet.
This check exposed matching and query-understanding defects as well as limited
catalog coverage. It does **not** establish that the deployed website works or
that current retailer prices can be fetched.

## What was actually executed

- Tried `docker compose ps`: access to the Docker socket was denied.
- Tried the deployed website smoke check: localhost HTTP was blocked with
  `Operation not permitted`.
- Ran the shopper audit against localhost: the connection failed before any query.
  [Saved live-attempt report](live-attempt/results.json).
- Ran 30 realistic queries through the actual FastAPI routes, ingestion, parser,
  catalog, matching and serialization code. Used an explicitly isolated SQLite
  test database containing the existing 14 saved retailer-page observations.
  No synthetic fixtures or mocked API responses were used. The real PostgreSQL
  database was not accessed or modified.
- Requested detail, offers, alternatives and price history for every unique
  matched product. Search/detail offer consistency held.
- Exercised ascending/descending phone prices, two budget filters and a storage
  variant filter. All five checks passed; empty-result checks demonstrate
  exclusion behavior, not catalog coverage.

The observations are dated **2026-10-29**. Every offer returned in search retained
`web_snapshot` / `unverified_snapshot` provenance. No browser interaction, direct
retailer refresh, or current price/stock validation was possible.

## Results

- **30 searches completed; 14 returned matches, 16 returned no matches.**
- Three searches returned alternatives; one of these had no direct match.
- Four queries had a flagged result limitation: wrong OnePlus model, out-of-stock
  S25 offers, or missing iPad prices (two query forms).
- Empty results include both reasonable catalog/budget exclusions and search
  defects. The counts are not a precision or product-availability metric.

| Shopper input | Observed response |
| --- | --- |
| `a56` / `Samsung Galaxy A56` | A56 8/256, two saved offers at NPR 71,999 |
| `s25 ultra` | S25 Ultra 12/256, four saved offers from NPR 182,800; OnePlus 13 alternative |
| `s25` | Correct S25 12/256; both saved offers marked out of stock |
| `Lenovo LOQ` | LOQ 15IRX9, saved NPR 187,999 offer, stock unknown |
| `samsung galaxy a56 price in nepal` | No results despite A56 being in the catalog |
| `samung a56` | No results; typo is not tolerated |
| `best samsung phone under 80000` | No results, while the explicit NPR 80,000 phone filter returns A56 |
| `OnePlus 12` | **Incorrectly returns OnePlus 13 16/512** |
| `lenovo loq 16gb ram 512gb ssd` | No direct match; existing LOQ appears only as an alternative |
| `iPad A16` | Correct tablet, but no resolved price |
| `iPhone 16 Pro Max`, `MacBook Air M3`, `ASUS TUF A15` | No matches in the saved catalog |
| `wireless earbuds`, `AirPods Pro 2`, `power bank 20000mah` | No matches in the saved catalog |
| `samsung s25 ultra 512gb` | No matches; existing S25 Ultra offers are 256GB |

All prices and stock labels above are historical snapshot values, not today's
prices or availability. [All 30 queries](snapshot-replay/README.md) and
[full responses](snapshot-replay/results.json) preserve the source URLs, timestamps,
interpretations, recommendation explanations and detail responses.

## Confirmed causes

1. **Wrong model matching:** `OnePlus 12` leaves `12` as a required title term.
   The substring check in `backend/app/catalog.py` accepts `12` inside `512GB`,
   allowing OnePlus 13 through. Exact model tokens must not match storage digits.
2. **Normal shopping language becomes a hard filter:** `price`, `in`, `nepal`,
   `best`, `cheap` and misspelled `samung` remain literal title terms. The
   interpretation in each saved response and the title-term filter explain these
   empty searches. Existing A56 and LOQ controls demonstrate that data is present.
3. **RAM is misread as a model suffix:** `lenovo loq 16gb ram 512gb ssd` is
   interpreted as family `LOQ 16`, although `16` specifies RAM. The family regex
   in `backend/app/understanding.py` consumes the number before RAM extraction;
   the existing product belongs to the LOQ 15 family.
4. **Coverage/freshness:** the test catalog contains only the 14 saved observations.
   The new Hukut, Maxell, ITTI and Oliz seeds remain disabled candidates in the
   configuration. Adding seeds does not itself import products. Oliz's existing
   tablet/accessory snapshots are separate from a validated live collector.

Application code was not changed during this verification request.

## Repeat

From the project root, against a running application:

```bash
backend/.venv/bin/python scripts/audit/run_shopper_checks.py \
  --base-url http://127.0.0.1:8080 \
  --output docs/shopper-check/live-attempt
```

For the explicitly isolated snapshot replay:

```bash
backend/.venv/bin/python scripts/audit/run_shopper_checks.py \
  --snapshot-replay \
  --output docs/shopper-check/snapshot-replay
```

Exit code 0 means the audit completed, **not** that search quality passed. Exit
code 2 indicates the audit could not complete. Inspect the summary, query issues
and filter checks. A proper live acceptance run still requires access to the
running app/PostgreSQL, permitted retailer collection and browser interaction.
