# Before/after search validation

All searches ran on the local `./run.sh` stack at port 8088. Production was untouched. No mocks were used for these live audits. Results reflect bounded accessible-source coverage, not worldwide availability.

The model names were submitted without their representative specification ranges as filters. A model-name result is not an exact-configuration certification. Original baseline artifacts remain unchanged.

The live pass exposed an unknown-family matching bug in Acer Nitro V 16. After fixing it, all 50 names were checked again with read-only catalog GETs. Current counts below use that final recheck; latency and screenshots describe the original live pass. The targeted browser regression was also repeated after the fix. See [final catalog JSON](fifty/catalog-recheck.json).

| Set | Queries | Returned results | Returned NPR prices | At least one in-stock price | HTTP/test errors |
|---|---:|---:|---:|---:|---:|
| baseline fifty | 50 | 6 | 6 | 2 | 0 |
| current fifty | 50 | 11 | 11 | 7 | 0 |
| baseline five | 5 | 3 | 3 | 1 | 0 |
| current five | 5 | 4 | 4 | 2 | 0 |
| unseen | 3 | 2 | 2 | 2 | 0 |

Median initial catalog response: **88 ms** (p95 97 ms). Median final response after retailer check: **17.0 s** (p95 17.5 s).

This run started with 33 locally observed products. Initial responses can be empty and are not a measurement of time to a fresh verified price. Cached observations remain labelled while the live check runs. Browser errors: 0; homepage API requests: 0.

## Original 50 queries

Counts exclude separately labelled alternatives; screenshots and JSON record the first result page.

| # | Query | Before | After | After with NPR prices on page | Evidence |
|---:|---|---:|---:|---:|---|
| 1 | MacBook Air 13 M5 | 0 | 12 | 12 | [Live-pass screenshot](fifty/search-01.png) |
| 2 | MacBook Air 15 M5 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-02.png) |
| 3 | MacBook Pro 14 M5 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-03.png) |
| 4 | MacBook Pro 14 M5 Pro | 0 | 6 | 6 | [Live-pass screenshot](fifty/search-04.png) |
| 5 | MacBook Pro 16 M5 Max | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-05.png) |
| 6 | ASUS Zenbook 14 OLED | 1 | 2 | 2 | [Live-pass screenshot](fifty/search-06.png) |
| 7 | ASUS Zenbook S 14 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-07.png) |
| 8 | ASUS Vivobook S 14 OLED | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-08.png) |
| 9 | ASUS ProArt P16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-09.png) |
| 10 | ASUS ROG Zephyrus G14 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-10.png) |
| 11 | Dell XPS 13 | 1 | 2 | 2 | [Live-pass screenshot](fifty/search-11.png) |
| 12 | Dell XPS 14 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-12.png) |
| 13 | Dell XPS 16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-13.png) |
| 14 | Dell Inspiron 14 Plus | 0 | 1 | 1 | [Live-pass screenshot](fifty/search-14.png) |
| 15 | Dell Alienware 16 | 1 | 1 | 1 | [Live-pass screenshot](fifty/search-15.png) |
| 16 | HP OmniBook Ultra Flip 14 | 1 | 0 | 0 | [Live-pass screenshot](fifty/search-16.png) |
| 17 | HP OmniBook X 14 | 2 | 1 | 1 | [Live-pass screenshot](fifty/search-17.png) |
| 18 | HP Spectre x360 14 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-18.png) |
| 19 | HP Envy 16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-19.png) |
| 20 | HP Omen 16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-20.png) |
| 21 | Lenovo Yoga Slim 7i | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-21.png) |
| 22 | Lenovo Yoga Pro 9i | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-22.png) |
| 23 | Lenovo ThinkPad X1 Carbon | 0 | 1 | 1 | [Live-pass screenshot](fifty/search-23.png) |
| 24 | Lenovo ThinkPad T14 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-24.png) |
| 25 | Lenovo Legion Pro 7i | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-25.png) |
| 26 | Acer Swift Go 14 | 0 | 2 | 2 | [Live-pass screenshot](fifty/search-26.png) |
| 27 | Acer Swift 16 AI | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-27.png) |
| 28 | Acer Aspire 16 AI | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-28.png) |
| 29 | Acer Nitro V 16 | 0 | 4 | 3 | [Live-pass screenshot](fifty/search-29.png) |
| 30 | Acer Predator Helios Neo 16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-30.png) |
| 31 | MSI Prestige 14 AI Evo | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-31.png) |
| 32 | MSI Stealth 16 AI Studio | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-32.png) |
| 33 | MSI Raider 18 HX | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-33.png) |
| 34 | MSI Cyborg 15 | 2 | 2 | 2 | [Live-pass screenshot](fifty/search-34.png) |
| 35 | MSI Vector 16 HX | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-35.png) |
| 36 | Samsung Galaxy Book6 Ultra | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-36.png) |
| 37 | Samsung Galaxy Book6 Pro | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-37.png) |
| 38 | Microsoft Surface Laptop | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-38.png) |
| 39 | Microsoft Surface Pro | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-39.png) |
| 40 | Framework Laptop 13 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-40.png) |
| 41 | Framework Laptop 16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-41.png) |
| 42 | Razer Blade 14 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-42.png) |
| 43 | Razer Blade 16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-43.png) |
| 44 | LG Gram Pro 16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-44.png) |
| 45 | Huawei MateBook X Pro | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-45.png) |
| 46 | Microsoft Surface Laptop Studio 2 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-46.png) |
| 47 | Gigabyte Aero 16 OLED | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-47.png) |
| 48 | Gigabyte Aorus Master 16 | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-48.png) |
| 49 | Microsoft Surface Laptop Go | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-49.png) |
| 50 | Apple MacBook Neo | 0 | 0 | 0 | [Live-pass screenshot](fifty/search-50.png) |

## Final fixed-five, unseen queries and Nitro regression

| Query | Direct matches | Listed NPR prices | Evidence |
|---|---:|---|---|
| HP Victus | 6 | 90,000, 118,000, 136,000, 155,000, 156,000, 172,000 | [Screenshot](final-five-and-unseen/search-1.png) |
| Lenovo LOQ | 10 | 145,000, 165,000, 198,000, 218,000, 220,000, 225,000, 245,000, 343,100 | [Screenshot](final-five-and-unseen/search-2.png) |
| MSI Modern 14 | 0 | — | [Screenshot](final-five-and-unseen/search-3.png) |
| Apple MacBook Pro | 7 | 194,000, 474,500, 569,000, 606,500 | [Screenshot](final-five-and-unseen/search-4.png) |
| Acer Nitro V 15 | 1 | 145,000 | [Screenshot](final-five-and-unseen/search-5.png) |
| ASUS TUF A15 | 1 | 149,000 | [Screenshot](final-five-and-unseen/search-6.png) |
| HP Pavilion 15 | 0 | — | [Screenshot](final-five-and-unseen/search-7.png) |
| Lenovo IdeaPad Slim 3 | 4 | 63,500, 83,000, 100,999, 108,000 | [Screenshot](final-five-and-unseen/search-8.png) |
| Acer Nitro V 16 | 4 | 194,000, 198,000, 265,000 | [Screenshot](final-five-and-unseen/search-9.png) |

Full source URLs, specifications, stock states and observation times are in [50-query JSON](fifty/browser-live.json) and [final validation JSON](final-five-and-unseen/browser-live.json). The live-check runner's all-queries-have-prices gate may be false when an honest empty result remains; this is separate from application failures.
