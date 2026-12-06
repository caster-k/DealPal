# Findings from the 400-query audit

The app is running, but broad product search and comparison coverage **failed**. The audit called the actual Docker Nginx → FastAPI → PostgreSQL stack. It did not add fixtures or manufacture prices to satisfy the searches.

## What was tested

50 distinct queries each for smartphones, power banks, earphones, earbuds (25 wired / 25 wireless), tablets, laptops, fans and other accessories. The corpus includes historical and international models; it is not a claim that all 400 products currently have Nepal retailer stock. Queries, full responses, recommendations, source URLs and failures are retained in [results.json](results.json) and [results.csv](results.csv).

Every returned search alternative was checked. Each matched product's detail, offers and alternatives endpoints was also requested. These checks cover category consistency, duplicate URLs, demo leakage, explanation presence, memory requirements, handset processor family, screen-size and price range, and accessory compatibility. They are not benchmark tests or an independent human-rated relevance dataset.

## Confirmed problems

1. **Wrong model returned:** `OnePlus 12` returns `OnePlus 13 16GB RAM 512GB Storage`. The title matcher in `backend/app/catalog.py` uses substring membership, so `12` matches `512GB`. The independent audit token check flags it; it is not counted as a correct model match.
2. **Missing coverage:** 390 of 400 searches return no products. No power-bank, earphone, earbud or fan query returns a match. The catalog contains 14 source observations grouped into nine products/configurations, not a broad retailer index.
3. **Fans unsupported:** the backend category schema does not include fans. All 50 fan searches are recorded as unsupported-category coverage failures.
4. **Recommendation coverage:** only the S25 Ultra query returns an alternative. The other 399 searches provide no alternative to assess; empty lists do not pass recommendation-quality testing.
5. **Unresolved retailer data:** iPad A16 has no selected-variant price. The matching iPad case has conflicting selected compatibility. Mission's S25 Ultra description has conflicting CPU details, already flagged in the UI.
6. **No fresh retailer verification:** matched offers are cached page observations. None of the 400 queries yields a recent retailer-fetched price. This audit tests the running application; it does not refresh retailer websites.

## Alternative actually assessed

S25 Ultra 12/256 → OnePlus 13 16/512 is the only distinct recommendation returned, observed through both the search and detail endpoints.

| Listed attribute | S25 Ultra reference | OnePlus 13 alternative |
|---|---|---|
| Processor | Snapdragon 8 Elite for Galaxy | Snapdragon 8 Elite |
| RAM / storage | 12GB / 256GB | 16GB / 512GB |
| Display | 6.9 inches | 6.82 inches |
| Listed battery | 5000mAh | 6000mAh |
| Main camera specification | 200MP | 50MP |
| Lowest eligible cached listed price | NPR 182,800 | NPR 141,999 |

This passes the app's conservative eligibility rules. Clock speeds, camera quality, software support and measured performance were not independently compared; identical performance is not established. No A56 recommendation appeared. Two endpoint checks of the same recommendation are not two different alternative products.

## Placeholder change

`frontend/src/components.tsx` now uses exactly `enter product`. Docker was rebuilt successfully. An HTTP check of the served JavaScript bundle `/assets/index-BZUSlqvl.js` confirmed the new text and the absence of `Try ASUS TUF A15`. All 10 existing frontend interaction tests passed. Browser visual validation is not claimed.

This task changed the placeholder and added audit tooling/results. The defects and coverage gaps above remain open.
