# Everyday shopper search check

Actual FastAPI routes/search/ingestion with isolated in-memory SQLite and saved retailer observations. No response mocks or synthetic seed data. Not a running-site, browser, PostgreSQL, or fresh-retailer test.

Run: 2026-11-16T14:32:19.709806+00:00

These checks do not establish current retailer prices or browser usability.

Strict search regression gate: PASS

Summary: `{"queries_completed": 30, "queries_with_matches": 18, "queries_without_matches": 12, "queries_with_alternatives": 2, "queries_with_issues": 3, "offer_freshness_occurrences": {"unverified_snapshot": 31}}`

| Search | Matches | Alternatives | Returned product / issue |
| --- | ---: | ---: | --- |
| s25 | 1 | 0 | Samsung Galaxy S25 12GB RAM 256GB Storage; **All saved offers are marked out of stock: Samsung Galaxy S25 12GB RAM 256GB Storage** |
| s25 ultra | 1 | 1 | Samsung Galaxy S25 Ultra 12GB RAM 256GB Storage |
| samsung s25 ultra 12gb ram 256gb | 1 | 1 | Samsung Galaxy S25 Ultra 12GB RAM 256GB Storage |
| samsung s25 ultra 512gb | 0 | 0 | No matches |
| Samsung Galaxy A56 | 1 | 0 | Samsung Galaxy A56 5G 8GB RAM 256GB Storage |
| a56 | 1 | 0 | Samsung Galaxy A56 5G 8GB RAM 256GB Storage |
| samsung a56 8/256 | 1 | 0 | Samsung Galaxy A56 5G 8GB RAM 256GB Storage |
| samsung galaxy a56 price in nepal | 1 | 0 | Samsung Galaxy A56 5G 8GB RAM 256GB Storage |
| samung a56 | 1 | 0 | Samsung Galaxy A56 5G 8GB RAM 256GB Storage |
| best samsung phone under 80000 | 1 | 0 | Samsung Galaxy A56 5G 8GB RAM 256GB Storage |
| phones under 50000 | 0 | 0 | No matches |
| OnePlus 13 | 1 | 0 | OnePlus 13 16GB RAM 512GB Storage |
| OnePlus 12 | 0 | 0 | No matches |
| iPhone 16 Pro Max | 0 | 0 | No matches |
| Redmi Note 14 | 0 | 0 | No matches |
| Lenovo LOQ | 1 | 0 | Lenovo LOQ 15IRX9 i5-13450HX 16GB RAM 512GB SSD RTX 4050 |
| lenovo loq 16gb ram 512gb ssd | 1 | 0 | Lenovo LOQ 15IRX9 i5-13450HX 16GB RAM 512GB SSD RTX 4050 |
| gaming laptop under 150000 | 0 | 0 | No matches |
| laptop 16gb ram | 1 | 0 | Lenovo LOQ 15IRX9 i5-13450HX 16GB RAM 512GB SSD RTX 4050 |
| cheap laptop | 1 | 0 | Lenovo LOQ 15IRX9 i5-13450HX 16GB RAM 512GB SSD RTX 4050 |
| ASUS TUF A15 | 0 | 0 | No matches |
| MacBook Air M3 | 0 | 0 | No matches |
| iPad | 1 | 0 | Apple iPad A16 11-inch; **No resolved NPR price: Apple iPad A16 11-inch** |
| iPad A16 | 1 | 0 | Apple iPad A16 11-inch; **No resolved NPR price: Apple iPad A16 11-inch** |
| ipad cover | 1 | 0 | ESR iPad A16 Case iPad 11th/10th Generation Cover with Pencil Holder |
| Samsung A56 screen protector | 1 | 0 | 3Pcs protective film for Samsung Galaxy A34 A54 A16 A15 A36 A55 A56 A25 A35 screen protector tempered glass |
| wireless earbuds | 0 | 0 | No matches |
| AirPods Pro 2 | 0 | 0 | No matches |
| power bank 20000mah | 0 | 0 | No matches |
| bluetooth speaker | 0 | 0 | No matches |

## Filter checks

- price_asc: PASS; {"check": "price_asc", "passed": true, "prices": [71999.0, 141999.0, 182800.0]}
- price_desc: PASS; {"check": "price_desc", "passed": true, "prices": [182800.0, 141999.0, 71999.0]}
- Phone budget NPR 50000: PASS; {"check": "Phone budget NPR 50000", "passed": true, "count": 0, "prices": []}
- Phone budget NPR 80000: PASS; {"check": "Phone budget NPR 80000", "passed": true, "count": 1, "prices": [71999.0]}
- 512GB filter excludes 256GB offers: PASS; {"check": "512GB filter excludes 256GB offers", "passed": true, "count": 0}

Full responses, source timestamps and detail/offer/history results: [results.json](results.json).
