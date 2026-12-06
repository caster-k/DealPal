# 400-product search and alternatives audit

The broad product-coverage acceptance test **failed**. HTTP success is not product coverage.

Run: 2026-10-29T16:53:16.315380+00:00. Paced real HTTP through Nginx / FastAPI / PostgreSQL; no mocks or seeding; existing imported catalog only.

| Category | Queries | HTTP OK | Returned matches | Identity matches | Priced matches | Multiple price URLs | Searches with alternatives | Alternative violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| smartphones | 50 | 50 | 5 | 4 | 5 | 3 | 1 | 0 |
| powerbanks | 50 | 50 | 0 | 0 | 0 | 0 | 0 | 0 |
| earphones | 50 | 50 | 0 | 0 | 0 | 0 | 0 | 0 |
| earbuds_wired_wireless | 50 | 50 | 0 | 0 | 0 | 0 | 0 | 0 |
| tablets | 50 | 50 | 1 | 1 | 0 | 0 | 0 | 0 |
| laptops | 50 | 50 | 1 | 1 | 1 | 0 | 0 | 0 |
| fans | 50 | 50 | 0 | 0 | 0 | 0 | 0 | 0 |
| other_accessories | 50 | 50 | 3 | 3 | 3 | 0 | 0 | 0 |

Alternative occurrences checked across search and detail endpoints: 2. Searches without alternatives: 399. Missing alternatives are coverage gaps, not successful relevance tests.

Fan is not a supported API category. Recognition gaps and all empty searches are recorded individually in the CSV/JSON.

[Read the reviewed findings and the specific alternative comparison](findings.md).

## Evidence and limits

- [All 400 queries and outcomes (CSV)](results.csv)
- [Full API responses, alternatives and request timings (JSON)](results.json)

## Findings requiring attention

- **samsung s25 ultra 12gb ram 256gb** returned Samsung Galaxy S25 Ultra 12GB RAM 256GB Storage. Flags: retailer_specification_conflict_flagged.
- **OnePlus 12** returned OnePlus 13 16GB RAM 512GB Storage. Flags: model_title_needs_review: 12.
- **iPad A16** returned Apple iPad A16 11-inch. Flags: matched_product_has_no_price.
- **iPad A16 cover** returned ESR iPad A16 Case iPad 11th/10th Generation Cover with Pencil Holder. Flags: retailer_compatibility_conflict.

The OnePlus 12 result was manually confirmed as the wrong model: OnePlus 13. In backend/app/catalog.py, the title-term comparison uses substring membership, allowing 12 to match the storage value 512GB.

There are no priced power-bank, audio or fan matches in this run. Fan has no API category. The existing iPad A16 listing has no resolved price; the matching iPad case carries a conflicting selected-compatibility note. These findings remain unresolved by this validation-only task.

## Limitations

- Retailer websites are not refreshed by this audit.
- No browser visual or interactive end-to-end check is claimed.
- An empty alternatives list does not prove recommendation quality.
- Worldwide/historical model names are test inputs, not claims of current Nepal availability.
- Earphones and earbuds overlap commercially; they are separate query sets and both map to the API headphones category.
- Alternative checks are specification consistency checks, not human-rated relevance or benchmark equivalence.

## Repeat

```sh
docker run --rm --network dealpal_default --read-only --tmpfs /tmp --user 1000:1000 -v "$PWD/scripts/audit:/audit:ro" -v "$PWD/docs/search-audit:/results" --entrypoint python dealpal-backend:local /audit/run_search_audit.py --base-url http://web:8080 --cases /audit/cases.json --output /results
```

Exit code 2 means the audit finished but product coverage failed; code 0 means coverage passed.
