# Five random brand-and-model searches

Tested against the existing local `./run.sh` deployment at `http://127.0.0.1:8088`. Production was untouched. Five names were sampled without replacement using `SystemRandom` from the pool saved in [queries.json](queries.json). No processor, RAM, storage or price constraints were submitted.

The real Chromium shopper form was used, with 12-second pauses between searches. The app's normal robots rules and retailer limits remained enforced. No mock responses or product-code changes were used.

| Exact query | Displayed matches | Listed NPR price | Retailer stock status | Screenshot |
|---|---:|---|---|---|
| HP Victus | 2, representing one duplicated listing | 155,000 | Out of stock | [View](search-1.png) |
| Lenovo LOQ | 3 | 165,000 / 198,000 / 218,000 | All listed in stock | [View](search-2.png) |
| MSI Modern 14 | 0 | — | No result | [View](search-3.png) |
| Apple MacBook Pro | 0 | — | No result | [View](search-4.png) |
| Acer Nitro V 15 | 1 | 145,000 | Out of stock | [View](search-5.png) |

All returned offers were from Maxell Computer. Three of five searches returned prices; only Lenovo LOQ returned in-stock listings. All five result requests returned HTTP 200, there were no browser JavaScript errors, and the homepage made no API requests. Empty results do not prove that the models are unavailable from retailers.

HP Victus appears twice with the same title and price because one URL includes `?q=HP+Victus` and the other does not. This is the same URL-normalization defect observed in the earlier laptop audit. Separately labelled alternatives are excluded from the match counts above.

The runner's `passed: false` means its requirement that every query return a recent price was not met; the five searches completed. Full responses, specifications, observation times and source URLs are in [browser-live.json](browser-live.json). Explicitly collected test data remains in the local catalog.
