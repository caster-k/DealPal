# DealPal Laptop Search Investigation: Why Flexible Searches Fail

**Date investigated:** 6 December 2026  
**Active environment tested:** `http://localhost:8088` (`dealpal-web-1` / `dealpal-backend-1` / `dealpal-postgres-1`, `data_mode: "live"`, 10 parallel retailer workers, **no application code modified**)  
**Scope:** Laptop-only flexible shopper queries (how real users naturally search: partial model names, brand + series, model + older/newer CPU, informal CPU generations like `i5 13th gen`, single capacities like `16gb` or `512gb`, slash shorthand `8/256`, and budget + spec queries like `under 150k rtx 4050`).

---

## 1. Executive Summary

We inspected your live session logs (`asus tuf a15 ryzen 7 6800h`, `vivobook`, `dell inspiron`), executed **30 live end-to-end laptop flexible searches** across all 10 configured Nepali retailers, and ran **28 offline parser/matcher probes** against the codebase.

| Metric Across 30 Live Flexible Laptop Searches | Count | Share | What Happens |
|---|---:|---:|---|
| Displayed **`"No new matching listings were collected. Retailer access and supported pages vary."`** | **12 / 30** | **40.0%** | `0` of 10 retailers imported any listing during the live check. |
| Imported `0` or `1` listing across all 10 stores combined | **15 / 30** | **50.0%** | Half of flexible laptop queries collect almost nothing live. |
| Returned **`0` matching configurations** (`total = 0`) | **7 / 30** | **23.3%** | Shopper sees *"No matching products yet"* despite stores carrying the laptop. |
| Returned matches where **every match is `out_of_stock` (`Price unavailable`)** | **5 / 30** | **16.7%** | Older/specific SKUs (e.g. `Ryzen 7 6800H`, `HP Pavilion 15`, `MacBook Air M2 8/256`) show no active price. |
| Retailers consistently importing `0` listings (`Hukut`, `NeoStore`) | **2 / 10 stores** | **0 / 30 queries** | Only 4–5 of the 10 stores regularly supply laptop listings on flexible queries. |

**Core finding:** In most failing laptop searches, **retailers are not blocking DealPal and do carry the laptops**. Instead, DealPal's own query parser, strict `family_matches()` rules, `model_identity()` title stripper, `known_product_urls()` priority hints, and homepage-only store discovery reject valid laptop pages before they can be imported or displayed.

---

## 2. Exact Diagnosis of Your Three Recent Searches

From Nginx access logs (`dealpal-web-1`) and PostgreSQL `scraping_jobs` (`dealpal-postgres-1`) on 6 December 2026:

1. **`asus tuf a15 ryzen 7 6800h`**
   - **First search (`18:03:47 NPT`, `lookup_id: 174664a79...`):** Right after container startup, all 10 retailer workers failed DNS resolution (`gaierror` on `/robots.txt`), importing `0` listings and showing `"No new matching listings were collected. Retailer access and supported pages vary."`
   - **Immediate refresh 22s later (`18:04:25 NPT`):** `backend/app/live_search.py:227` caches `unavailable` retailer statuses for **30 seconds**, so your retry reused the failed result instead of re-checking retailers.
   - **Subsequent live check (`18:07:36 NPT` & our re-test):** Once DNS resolved, 5 of 10 stores imported **21 ASUS TUF A15 listings**. However, because `Ryzen 7 6800H` is a 2022 laptop CPU, all 3 matching listings in Nepal (Bigbyte & Maxell) are `out_of_stock` (`lowest_price = null`), while in-stock 2023–2025 Ryzen 7 TUF A15s (`7435HS`, `7445HS`, `7735HS`) were excluded from direct matches because `6800H` was explicitly requested.
2. **`vivobook` (`18:11:21 NPT`, `lookup_id: a8871faac...`)**
   - Maxell, InfoTechs, and Nagmani all returned real VivoBook product URLs (`asus-vivobook-15-x1504va...`, `asus-vivobook-14-x1404v...`, `asus-vivobook-go-e1504...`), **but DealPal rejected 15+ VivoBook pages as `specification_mismatch`** because `interpret("vivobook")` sets `family = "VIVOBOOK"`, which conflicts with `family = "VIVOBOOK 15"` / `"VIVOBOOK 14"` / `"VIVOBOOK GO E1504"`. Only 1 Bigbyte page (whose title omitted a size number after `VivoBook`) survived.
3. **`dell inspiron` (`18:12:44 NPT`, `lookup_id: c3cc56d07...`)**
   - Maxell, Bigbyte, ITTI, and InfoTechs returned 9 real Dell Inspiron product pages (`dell-inspiron-15-3530...`, `dell-inspiron-14-plus-7440...`, `dell-inspiron-15-3535...`), **and DealPal rejected every single one (`0/10` stores imported)** with `specification_mismatch` (`family = "INSPIRON"` vs `"INSPIRON 15"` / `"INSPIRON 14"` / `"INSPIRON 7440"`), producing `"No new matching listings were collected. Retailer access and supported pages vary."`

---

## 3. All 30 Live Laptop Flexible Search Results

| # | Search Pattern | Query Submitted | Stores Importing | New Listings Imported | Matching Configs (`total`) | Alternatives | UI Banner Shown |
|---:|---|---|---:|---:|---:|---:|---|
| **A** | **Broad Family-Only** | | | | | | |
| 1 | Single family | `vivobook` | 1/10 | 1 | 3 *(2 stale)* | 0 | `1 of 10 retailers supplied listings...` |
| 2 | Brand + family | `dell inspiron` | **0/10** | **0** | 3 *(stale)* | 8 | **`No new matching listings were collected...`** |
| 3 | Brand + family | `asus zenbook` | 1/10 | 1 | 14 *(13 pre-saved)* | 8 | `1 of 10 retailers supplied listings...` |
| 4 | Single family | `thinkpad` | **0/10** | **0** | 26 *(pre-saved)* | 0 | **`No new matching listings were collected...`** |
| 5 | Single family | `ideapad` | **0/10** | **0** | 17 *(pre-saved)* | 8 | **`No new matching listings were collected...`** |
| 6 | Brand + family | `dell xps` | **0/10** | **0** | 3 *(pre-saved)* | 8 | **`No new matching listings were collected...`** |
| 7 | Brand + family | `msi katana` | **0/10** | **0** | **0** | **0** | **`No new matching listings were collected...`** |
| 8 | Brand + family | `hp omen` | **0/10** | **0** | 5 *(pre-saved)* | 8 | **`No new matching listings were collected...`** |
| 9 | Brand + family | `lenovo yoga` | **0/10** | **0** | **0** | **0** | **`No new matching listings were collected...`** |
| 10 | Brand + family | `asus zephyrus` | 1/10 | 1 | 11 *(10 pre-saved)* | 8 | `1 of 10 retailers supplied listings...` |
| 11 | Brand + family *(not in `family` regex)* | `lenovo legion` | **6/10** | **25** | **43** | 8 | `6 of 10 retailers supplied listings...` |
| 12 | Brand + family *(not in `family` regex)* | `acer nitro` | **5/10** | **19** | **57** | 8 | `5 of 10 retailers supplied listings...` |
| 13 | Brand + family *(not in `family` regex)* | `acer swift` | **5/10** | **18** | **22** | 8 | `5 of 10 retailers supplied listings...` |
| 14 | Brand + series *(not in `family` regex)* | `asus rog strix` | **5/10** | **17** | **20** | 0 | `5 of 10 retailers supplied listings...` |
| **B** | **Sub-Series / Size** | | | | | | |
| 15 | Brand + sub-series | `lenovo ideapad slim 3` | 5/10 | 13 | 24 | 8 | `5 of 10 retailers supplied listings...` |
| 16 | Family + model code | `thinkpad e14` | 5/10 | 13 | 19 | 8 | `5 of 10 retailers supplied listings...` |
| 17 | Brand + series + size *(missing from `LAPTOP_PATTERN`)* | `hp pavilion 15` | 2/10 | 8 | 8 *(0 in stock)* | **0** | `2 of 10 retailers supplied listings...` |
| 18 | Brand + series + size | `acer aspire 5` | 3/10 | 5 | 5 | 8 | `3 of 10 retailers supplied listings...` |
| 19 | Brand + series + size | `msi modern 14` | 2/10 | 4 | 4 | 8 | `2 of 10 retailers supplied listings...` |
| 20 | Brand + 2-in-1 series | `hp envy x360` | 2/10 | 7 | 7 *(0 in stock)* | 8 | `2 of 10 retailers supplied listings...` |
| **C** | **Flexible Capacity & Shorthand** | | | | | | |
| 21 | Slash RAM/SSD shorthand | `macbook air m2 8/256` | 4/10 | 25 | 6 *(0 in stock)* | 8 | `4 of 10 retailers supplied listings...` |
| 22 | Lone RAM (`16gb` without `ram`) | `asus tuf a15 16gb` | **0/10** | **0** | **0** | **0** | **`No new matching listings were collected...`** |
| 23 | GPU + lone RAM (`16gb` without `ram`) | `lenovo loq rtx 4050 16gb` | **0/10** | **0** | **0** | 8 | **`No new matching listings were collected...`** |
| 24 | GPU + lone SSD (`512gb` without `ssd`) | `hp victus rtx 3050 512gb` | **0/10** | **0** | **0** | 7 | **`No new matching listings were collected...`** |
| 25 | Lone SSD on Apple variant format | `macbook air 512gb` | 2/10 | 5 | 13 | 8 | `2 of 10 retailers supplied listings...` |
| **D** | **CPU Model & Generation Phrasing** | | | | | | |
| 26 | Model + older exact CPU | `asus tuf a15 ryzen 7 6800h` | 5/10 | 21 | 3 *(0 in stock)* | 8 | `5 of 10 retailers supplied listings...` |
| 27 | Model + current exact CPU | `asus tuf a15 ryzen 7 7435hs` | 4/10 | 16 | 5 *(0 in stock)* | 2 | `4 of 10 retailers supplied listings...` |
| 28 | Informal Intel generation (`i5 13th gen`) | `lenovo ideapad slim 3 i5 13th gen` | **0/10** | **0** | **0** | 6 | **`No new matching listings were collected...`** |
| **E** | **Budget & Spec Discovery** | | | | | | |
| 29 | Category + budget + GPU | `gaming laptop under 150k rtx 4050` | 3/10 | 7 | **0** | **0** | `3 of 10 retailers supplied listings...` *(0 shown!)* |
| 30 | Natural budget phrase | `best laptop under 100k` | **0/10** | **0** | 11 *(pre-saved)* | **0** | **`No new matching listings were collected...`** |

---

## 4. Eight Discovered Root Causes in the Codebase

### Problem 1 (Critical): `family_matches()` Rejects Sized & Sub-Series Variants for Almost Every Laptop Line
- **Where:** `backend/app/understanding.py:139-150`, `understanding.py:215-233`, and `backend/app/scrapers.py:652-665`
- **Mechanism:** `understanding.py:222` extracts compound family names including screen sizes, modifiers, or model suffixes from product titles:
  - Query `"dell inspiron"` -> `family: "INSPIRON"`, while product title `"Dell Inspiron 15 3530..."` -> `family: "INSPIRON 15"` and `"Dell Inspiron 14 Plus 7440..."` -> `family: "INSPIRON 14"`.
  - Query `"lenovo yoga"` -> `family: "YOGA"`, while product title `"Lenovo Yoga Slim 7i..."` -> `family: "YOGA SLIM 7I"`.
  - Query `"thinkpad"` -> `family: "THINKPAD"`, while product title `"Lenovo ThinkPad E14 Gen 7..."` -> `family: "THINKPAD E14"`.
  - However, `family_matches(expected, actual)` (`understanding.py:143`) **only** allows family-prefix matching for four hardcoded stems: `('macbookair', 'macbookpro', 'loq', 'victus')`.
  - For every other family (`zenbook`, `vivobook`, `ideapad`, `thinkpad`, `xps`, `inspiron`, `omen`, `spectre`, `predator`, `katana`, `cyborg`, `yoga`, `omnibook`, `proart`, `zephyrus`), `norm("INSPIRON") != norm("INSPIRON 15")` triggers `conflicts = ["family"]` -> `"incompatible"`.
  - Even `scrapers.py:656-665` (`include_related=True`, meant to import sibling laptop configs for the alternatives section) checks `classify(identity, candidate)` **with `family` included**, so every sized Inspiron, ThinkPad, IdeaPad, XPS, Katana, Omen, and Yoga page is discarded during scraping (`imported = 0`).
  - Intel `i`-suffix variants also conflict on sub-series queries: `"lenovo ideapad slim 3"` (`family = "IDEAPAD SLIM 3"`) rejects `"Lenovo IdeaPad Slim 3i"` (`family = "IDEAPAD SLIM 3I"`), and `"lenovo legion 5"` (`family = "LEGION 5"`) rejects `"Lenovo Legion 5i"` and `"Lenovo Legion Pro 5"`.
- **Controlled proof from live tests:** Queries whose series word happened **not** to match the bare family regex—`lenovo legion` (`family=None`), `acer nitro` (`family=None`), `acer swift` (`family=None`), and `asus rog strix` (`family=None`)—imported **17 to 25 listings from 5–6 stores** and returned **20 to 57 matches**. Queries that *did* match the family regex (`dell inspiron`, `thinkpad`, `ideapad`, `dell xps`, `msi katana`, `hp omen`, `lenovo yoga`) imported **0 listings (`0/10` stores)**.

---

### Problem 2 (Critical): Single Unlabeled Capacity (`16gb`, `512gb`, `1tb`) Guarantees `0` Matches on Windows Laptops
- **Where:** `backend/app/capacities.py:76-90`, `backend/app/understanding.py:104-107`, `understanding.py:336-338`, and `backend/app/product_types.py:62-82`
- **Mechanism:** Shoppers routinely type `"asus tuf a15 16gb"`, `"lenovo loq rtx 4050 16gb"`, or `"hp victus rtx 3050 512gb"` without writing the word `ram` or `ssd`.
  1. `extract_capacities()` (`capacities.py:76`) only infers unlabeled laptop capacities when **exactly two** adjacent unlabeled numbers appear (`16gb 512gb` or `16/512`). A single `16gb` or `512gb` is left unconsumed.
  2. `interpret()` puts `'16gb'` or `'512gb'` into `title_terms` and appends it to `discovery_query()` (`'ASUS TUF A15 16gb'`, `'HP VICTUS 512gb'`).
  3. `title_matches()` (`understanding.py:104-107`) checks `model_identity(title)` (`product_types.py:62-82`), which **truncates every laptop title right before the CPU / `16GB RAM` / `512GB SSD` / `NVIDIA RTX` spec block**.
  4. Because `16GB RAM` and `512GB SSD` always live inside that stripped specification suffix on Windows laptops, `'16gb'` and `'512gb'` can **never** appear in `model_identity(title)`.
- **Live proof:** Maxell returned exact product pages such as `asus-tuf-gaming-a15-fa507-ryzen-7-7435hs-16gb-ram-512gb-ssd-rtx-4050...`, `lenovo-loq-15arp9-ryzen-5-7235hs-16gb-ram-512gb-ssd-6gb-rtx-4050...`, and `hp-victus-15-2023-intel-core-i5-13420h-processor-16gb-ram-512gb-storage-nvidia-rtx-3050...`, and DealPal rejected **100% of them** with `matching:model_mismatch` (`0/10` stores imported, `0` matches). *(Only Apple listings on Oliz like `Apple MacBook Air M5 13" — Midnight/... | 16GB | 512GB` survived query #25 because they lacked the words `RAM`/`SSD`/`Intel`/`Ryzen`, so `model_identity()` never truncated them.)*

---

### Problem 3 (Critical): Informal CPU Generation, Bare Screen Size & Spec Words (`i5 13th gen`, `15.6`, `oled`, `rog`) Break `model_identity()` Title Matching
- **Where:** `backend/app/product_types.py:48`, `product_types.py:62-82`, and `backend/app/understanding.py:258`
- **Mechanism:** Any word not consumed by a structured regex becomes a mandatory token in `title_terms` (`understanding.py:336-338`) and is checked **only** against the pre-spec prefix returned by `model_identity(title)`:
  - **Informal Intel generations (`i5 13th gen`, `i7 14th gen`):** `normalize_model_text()` (`product_types.py:48`) only normalizes `i5 13th gen` when followed by a 4–5 digit chip number (`i5 13th gen 13420H`). When a shopper searches `"lenovo ideapad slim 3 i5 13th gen"`, `processor` becomes `'I5'`, `'13th'` and `'gen'` fall into `title_terms: ['13th', 'gen']`, and `model_identity()` (`product_types.py:74`) **truncates product titles right before `\d+th gen`**!
    - *Live proof:* `"lenovo ideapad slim 3"` returned **24 matches across 5 stores**, whereas `"lenovo ideapad slim 3 i5 13th gen"` dropped to **0 matches and 0 imports**, rejecting `lenovo-ideapad-slim-3-15irh8-i5-13420h-13th-gen-16gb-ram-512gb-ssd...` as `model_mismatch`. (Titles written `Core i5-13420H` without the words `13th gen` also fail even though `13xxx` is 13th Gen.)
  - **Bare screen sizes without `"inch"` (`asus tuf a15 15.6`):** `display_inches` (`understanding.py:258`) requires `inch`, `inches`, or `"`. Typing `15.6` splits into `title_terms: ['15', '6']`, and `'6'` never appears in `model_identity("ASUS TUF Gaming A15...")`.
  - **Display/feature keywords placed after CPU (`asus vivobook 15 oled`):** Many stores place `15.6" OLED Display` at the end of the title after CPU/RAM/SSD. `model_identity()` strips everything after the CPU, so `title_terms: ['oled']` rejects genuine OLED laptops whose `OLED` label sits in the display section.
  - **Optional sub-brand prefixes (`asus rog zephyrus g14`):** `family` consumes `ZEPHYRUS G14` while leaving `rog` in `title_terms: ['rog']`, rejecting listings titled `ASUS Zephyrus G14...` without `ROG`.

---

### Problem 4 (High): Missing Popular Laptop Lines in `LAPTOP_PATTERN` Disable Laptop Parsing & Alternatives
- **Where:** `backend/app/product_types.py:35-42` and `backend/app/understanding.py:215-227`
- **Mechanism:** Several popular laptop series sold in Nepal are absent from `LAPTOP_PATTERN`:
  - **HP Pavilion, HP ProBook, HP EliteBook** (`pavilion`, `probook`, `elitebook`)
  - **Lenovo ThinkBook, Lenovo V14 / V15** (`thinkbook`, `v14`, `v15`)
  - **Dell Vostro** (`vostro`; also `latitude`, `envy`, `swift`, `aspire`, `modern`, `thin` are in `LAPTOP_PATTERN` but missing from the `family` regex in `understanding.py:215-227`)
  - **ASUS ExpertBook** (`expertbook`), **Acer TravelMate** (`travelmate`), **MSI Pulse / Sword / Crosshair**
- **Impact when `category` stays `None` (e.g. `hp pavilion 15`, `lenovo thinkbook 14`):**
  1. `discovery_query()` (`understanding.py:352`) sees `category != "laptop"` and sends the **entire raw query including RAM/SSD/CPU words** to literal retailer search instead of just the model identity.
  2. `extract_capacities(..., laptop=False)` disables `16/512` and `16gb 512gb` shorthand.
  3. `normalize_model_text()` skips laptop-context CPU/GPU normalization (`r7` -> `Ryzen 7`, `rtx4050` -> `RTX 4050`).
  4. `recommendation()` (`understanding.py:463`) returns **0 alternatives** (`alt = 0` on `"hp pavilion 15"`).
  5. Separately, `"dell g15 rtx 3050"` sets `brand: "Dell"` and `family: "DELL G15"`, causing `discovery_query()` to emit duplicate brand `"Dell DELL G15"`.

---

### Problem 5 (High): `known_product_urls()` Burns 3 of 8 Page Slots per Store on Unrelated Laptops
- **Where:** `backend/app/live_search.py:44-70` and `backend/app/understanding.py:434-435`
- **Mechanism:** Before crawling a store, `known_product_urls()` selects up to 3 previously observed URLs per retailer and assigns them **`priority = 1000`** (`scrapers.py:551-554`, ahead of search forms at `priority = 80`).
  - Unlike `catalog.py:150-153` (which rejects products with `family = None` when `filters["family"]` is set unless the family words appear in the title), `known_product_urls()` calls `classify(requirements, candidate)` directly.
  - In `classify()` (`understanding.py:434`), a database row with `product.family = None` (such as an `ASUS ROG Strix G16` or `Lenovo Legion 5` whose family wasn't in the family regex) is classified as **`"possible"`** (`missing = ["family"]`), **not** `"incompatible"`!
- **Live proof from DB diagnostics:**
  - When searching **`"thinkpad"`** and **`"vivobook"`** (`brand=None, family="THINKPAD"/"VIVOBOOK"`), `known_product_urls()` fed `asus-rog-strix-scar-16...`, `asus-rog-strix-g16...`, and `apple-macbook-air-m5-13%22` as top-priority URLs to Maxell, Bigbyte, Mudita, Nagmani, and Oliz—burning **3 of the 8 `MAX_PAGES` budget and 5–10 seconds** per store fetching ROG Strix and MacBook pages!
  - When searching **`"lenovo yoga"`** (`brand="Lenovo", family="YOGA"`), `known_product_urls()` fed 3 `Lenovo Legion 5 / Pro 5` URLs to Maxell, ITTI, Bigbyte, Mudita, Nagmani, and InfoTechs ahead of Yoga search results.

---

### Problem 6 (High): Budget & Spec-Only Discovery (`gaming laptop under 150k rtx 4050`, `best laptop under 100k`) Sends Raw Sentences to Store Search & Hides Near-Budget Matches
- **Where:** `backend/app/understanding.py:349-359`, `backend/app/scrapers.py:452-466`, and `backend/app/catalog.py:160-182`
- **Mechanism:**
  1. **Literal sentence sent to store `?s=`:** When a shopper searches by budget/specs without naming a brand or model (`"best laptop under 100k"`, `"gaming laptop under 150k rtx 4050"`), `brand`, `family`, `model_number`, and `title_terms` are all empty, so `discovery_query()` falls back to returning the **entire raw string** (`?s=best+laptop+under+100k`). No retailer product title contains `"under 100k"`, yielding `0/10` store imports on `"best laptop under 100k"`.
  2. **Homepage category links skipped:** `query_links()` (`scrapers.py:453`) strips `"gaming"` and `"laptop"` from `distinctive`, leaving `distinctive = {'under', '150k', 'rtx', '4050'}`—which has zero overlap with homepage navigation links like `"Gaming Laptops"`, so the crawler cannot even enter the gaming laptop category on stores without a matching search form.
  3. **Strict `in_stock` price filter wipes out both matches and alternatives:** On `"gaming laptop under 150k rtx 4050"`, 3 retailers imported **7 real RTX 4050 gaming laptops**—including a Lenovo LOQ 15 at **NPR 130,000** (`out_of_stock`), an HP Victus 15 at **NPR 155,000** (`out_of_stock`), and in-stock Lenovo LOQ 15s at **NPR 165,000** and **NPR 171,999**. Because `listed_price()` (`catalog.py:160`) ignores out-of-stock prices (`None`) and `constraints(..., alternatives=True)` strictly enforces `price <= 150000` even for **alternatives**, the UI announced `"3 of 10 retailers supplied listings"` right above **"0 matching configurations"** and **0 alternatives**.

---

### Problem 7 (High): Per-Retailer Discovery, Redirect, `robots.txt` & Time-Budget Bottlenecks Across the 10 Stores

Across all **30 live laptop searches**, retailer contribution was heavily skewed:

| Retailer | Queries With Imports (of 30) | Total Listings Imported | Primary Failure Modes Observed in `scraping_jobs` |
|---|---:|---:|---|
| **Bigbyte IT World** | **16 / 30** | **57** | `parse:unsupported_format` (15 pages missing explicit `NPR` currency or single-offer WooCommerce summary); `HTTP 302` search redirects aborted. |
| **InfoTechs Nepal** | **15 / 30** | **51** | Hits 20s `time_budget` (13/30); attempts to parse category URLs (`/laptops/dell/inspiron-series/`, `/laptops/under-80000-in-nepal/`) as products (`unsupported_format`). |
| **Maxell Computer** | **10 / 30** | **35** | Works reliably when query discovery & family matching succeed; most rejections were DealPal's own `model_mismatch` / `specification_mismatch`. |
| **Nagmani** | **6 / 30** | **22** | `unsupported_page_type` when Magento search returns no direct product cards; `robots_denied` on some URLs. |
| **Mudita Store** | **6 / 30** | **8** | `/catalogsearch/result/?q=...` is disallowed by `robots.txt` (`robots_denied`), forcing homepage-only link discovery; hits 20s `time_budget` on **28 / 30** queries. |
| **ITTI** | **5 / 30** | **13** | Next.js Flight homepage has no GET `<form>` (only featured items + `view_all_link`); frequent `parse:identity_mismatch` and `variant_selection` rejections. |
| **Oliz Store** | **2 / 30** | **16** | Next.js store with no GET `<form>` on homepage (`no_candidates` 23/30 — only finds Apple laptops linked from homepage); `HTTP 301` on `%22` slugs fails because `follow_redirects=False` (`scrapers.py:532`). |
| **Megatech** | **1 / 30** | **4** | Homepage exposes no matching GET search `<form>` (`no_candidates` 16/30); only imported when ThinkPad E14 was linked directly. |
| **Hukut** | **0 / 30** | **0** | SPA homepage has no server-rendered GET search form or product links (`discovery:no_candidates` **30 / 30**). |
| **NeoStore** | **0 / 30** | **0** | GET form submits to `/ajax/get_products?post_type=product&s=...&type_aws=true`, exhausting its 10s `time_budget` **30 / 30** times. |

Additional scraper-level bottlenecks affecting working stores:
- **`follow_redirects=False` (`scrapers.py:348-349, 532`):** WooCommerce regularly issues `HTTP 302` directly to a product page when a search query matches a single SKU, and stores issue `HTTP 301` for canonical trailing slashes or URL-encoded quotes (`%22`). DealPal aborts every redirect as an error instead of validating the same-domain HTTPS target.
- **`MAX_PAGES = 8` (`scrapers.py:29`):** With 1 homepage fetch + 1 search results fetch + up to 3 `known_product_urls` fetches, only **3–6 product pages** are inspected per retailer per search.

---

### Problem 8 (Medium): Misleading Status Banner & Unexplained Out-of-Stock Older Laptop Searches
- **Where:** `frontend/src/SearchPage.tsx:207, 230-233` and `backend/app/live_search.py:227`
- **Mechanism:**
  1. **Banner contradicts visible results:** `SearchPage.tsx:233` renders `"No new matching listings were collected. Retailer access and supported pages vary."` whenever `availableSources === 0` (`imported === 0` in the current lookup), **even when DealPal is simultaneously displaying 11 to 26 matching configurations on the page** from earlier observations (observed on `thinkpad` [26 matches], `ideapad` [17 matches], `hp omen` [5 matches], and `best laptop under 100k` [11 matches]).
  2. **Older laptop CPUs (`asus tuf a15 ryzen 7 6800h`):** When all exact CPU matches in Nepal are `out_of_stock` (`lowest_price: null` -> *"Price unavailable"*), shoppers see unpriced cards at the top while in-stock newer generations of the exact same laptop family (`ASUS TUF A15 Ryzen 7 7445HS / 7735HS`) sit further down under alternatives without a clear note that `6800H` listings are out of stock.
  3. **Transient DNS/network errors cached:** If a search runs while Wi-Fi/DNS is still coming up (`gaierror`), `live_search.py:227` caches the failed status for 30s, and an immediate retry displays `"Recent retailer observations reused; check their timestamps."` over empty results.
