# DealPal Laptop-Only Live Search Output Report & Suggestions

**Date tested:** 30 November – 1 December 2026  
**Command executed:** `/home/zoroo/Desktop/pbs_class/capstone/project/run.sh --detach`  
**Active endpoint:** `http://localhost:8088` (`data_mode: "live"`, healthy PostgreSQL + FastAPI + Nginx containers; application code untouched)  
**Configured retailers (10):** Hukut, Maxell Computer, ITTI, Oliz Store, Bigbyte IT World, Mudita Store, Nagmani, NeoStore, Megatech, InfoTechs Nepal  
**Total live laptop searches executed:** **74** (`12` initial full-spec/category queries + `12` concise `<brand> <model> <cpu> <gpu>` queries + `50` additional laptop models across 25 concise and 25 full-spec queries)

**Implementation and verification update — 1 December 2026:** The matching changes are deployed and the 74-query live rerun is complete. Sections 1–5 retain the original baseline; Section 6 records implementation; Section 7 records the full 74-query verification before the later performance changes; Section 8 contains the latest five-product concurrency test. The earlier Docker restriction is resolved.

---

## Executive Summary Across All 74 Live Searches

| Search Style | Queries Run | Returned Direct Matches (`total > 0`) | Returned Empty Direct Matches (`total = 0`) | Completely Blank (`0` Matches & `0` Alternatives) | Key Takeaway |
|---|---:|---:|---:|---:|---|
| **Broad category** (`laptop`) | 1 | **1 (100%)** — `197` matches | 0 | 0 | Catalog has 250+ real Nepali laptop listings across 8 working stores. |
| **Concise `<brand> <model> <cpu> [gpu]`** *(e.g. `asus tuf a15 ryzen 7 rtx 4060`)* | 37 *(12 + 25)* | **20 (54.1%)** | **17 (45.9%)** | 8 | Works well for mainstream i5/i7/Ryzen models, **but fails on RTX 4060/4070 link ranking (`MAX_PAGES = 8`), `Core Ultra 5/7` & `Ryzen AI 9` tier parsing, and missing `Dell G15` category patterns**. |
| **Full-Spec `<brand> <model> <exact cpu> [gpu] <ram> <ssd> <display> [hz]`** *(e.g. `Lenovo LOQ 15 i5-13450HX RTX 4050 16GB RAM 512GB SSD 15.6 inch 144Hz`)* | 36 *(11 + 25)* | **4 (11.1%)** *(only `1/25 = 4%` in the 50-model batch!)* | **32 (88.9%)** | 1 | **Almost every full-spec search returns `0` direct matches**—even when 4–6 retailers import 10–30 pages of that exact laptop family—because any single unextracted title field (`120Hz`, `15.6"`, `M.2 SSD`, `Unified Memory`, hyphenated CPU) disqualifies the product in `catalog.py:155-157`. |

---

## 1. Initial 12 Concise `<Brand> <Model> <CPU> <GPU>` Searches

Searching in the concise natural shopper format (`<brand> <model> <cpu tier> <gpu>`) yielded **10/12 direct matches**, failing **only** on the two `RTX 4060` queries (`asus tuf a15 ryzen 7 rtx 4060` and `lenovo loq i7 rtx 4060`).

| # | Query Submitted | Brand & Model | Specs Searched | Retailers Importing Listings | Direct Matches (`total`) | Alternatives | Top Returned Offers (Retailer, NPR Price, Stock) |
|---:|---|---|---|---|---:|---:|---|
| 1 | `asus tuf a15 ryzen 7 rtx 4060` | **ASUS TUF A15** | CPU: `Ryzen 7`, GPU: `RTX 4060` | Bigbyte (6), InfoTechs (6), Maxell (5), Nagmani (4), Mudita (3) | **0 (Empty)** | 8 | *None* — all 24 imported TUF A15 pages were RTX 2050 / 3050 / 4050 variants |
| 2 | `asus tuf a15 ryzen 7 rtx 4050` | **ASUS TUF A15** | CPU: `Ryzen 7`, GPU: `RTX 4050` | Bigbyte (6), InfoTechs (6), Maxell (5), Nagmani (4), Mudita (3) | **4** | 8 | InfoTechs **NPR 139,999** (OOS); Maxell **NPR 140,000** & **143,000** (OOS); Bigbyte **NPR 142,800** (OOS) |
| 3 | `asus tuf a15 ryzen 7 rtx 3050` | **ASUS TUF A15** | CPU: `Ryzen 7`, GPU: `RTX 3050` | Bigbyte (6), InfoTechs (6), Maxell (5), Nagmani (5), Mudita (3) | **9** | 8 | Maxell **NPR 149,000** (`in_stock`); InfoTechs **NPR 155,499** (`in_stock`); Mudita **NPR 155,999** & **171,999** (`in_stock`) |
| 4 | `lenovo loq i5 rtx 4050` | **Lenovo LOQ** | CPU: `Core i5`, GPU: `RTX 4050` | Maxell (6), Nagmani (6), ITTI (5), Bigbyte (5), InfoTechs (5), Mudita (2) | **3** | 8 | Bigbyte **NPR 182,800** (`i5-12450HX`, OOS); Nagmani **NPR 235,900** & **245,900** (`i5-12450HX`, stock unknown) |
| 5 | `lenovo loq ryzen 7 rtx 4050` | **Lenovo LOQ** | CPU: `Ryzen 7`, GPU: `RTX 4050` | Maxell (6), Nagmani (6), ITTI (5), Bigbyte (5), InfoTechs (5), Mudita (2) | **2** | 8 | InfoTechs **NPR 189,999** (`in_stock`); Mudita **NPR 193,999** (`in_stock`) |
| 6 | `lenovo loq i7 rtx 4060` | **Lenovo LOQ** | CPU: `Core i7`, GPU: `RTX 4060` | Maxell (6), Nagmani (6), ITTI (5), InfoTechs (5), Bigbyte (4), Mudita (2) | **0 (Empty)** | 8 | *None* — crawled LOQ pages were RTX 3050 / RTX 4050 (`i7-13650HX` & `i7-12650HX` had RTX 4050) |
| 7 | `acer nitro v 15 i5 rtx 4050` | **Acer Nitro V 15** | CPU: `Core i5`, GPU: `RTX 4050` | Bigbyte (6), InfoTechs (6), Mudita (3), Maxell (2) | **1** | 8 | Bigbyte **NPR 116,800** (`13th Gen i5 RTX 4050`, OOS) |
| 8 | `acer nitro v 15 ryzen 7 rtx 3050` | **Acer Nitro V 15** | CPU: `Ryzen 7`, GPU: `RTX 3050` | Bigbyte (6), InfoTechs (6), Mudita (3), Maxell (2) | **2** | 8 | Mudita **NPR 162,999** (`Ryzen 7 7445HS`, `in_stock`); Maxell **NPR 145,000** (`Ryzen 7 7735HS`, OOS) |
| 9 | `hp victus 15 i5 rtx 4050` | **HP Victus 15** | CPU: `Core i5`, GPU: `RTX 4050` | InfoTechs (6), Maxell (5), Bigbyte (4), Mudita (3) | **2** | 8 | InfoTechs **NPR 164,999** (`i5-13420H`, `in_stock`); Mudita **NPR 167,999** (`i5-13420H`, `in_stock`) |
| 10 | `hp victus 15 ryzen 5 rtx 2050` | **HP Victus 15** | CPU: `Ryzen 5`, GPU: `RTX 2050` | InfoTechs (6), Maxell (5), Bigbyte (4), Mudita (3) | **2** | 8 | Maxell **NPR 90,000** (`8GB/512GB`, OOS); Bigbyte **NPR 99,800** (`8GB/512GB`, OOS) |
| 11 | `msi cyborg 15 i5 rtx 2050` | **MSI Cyborg 15** | CPU: `Core i5`, GPU: `RTX 2050` | InfoTechs (6), Mudita (2), Maxell | **2** | 8 | Maxell **NPR 100,000** & **109,000** (`i5-12450H`, `16GB/512GB`, OOS) |
| 12 | `apple macbook air m3` | **Apple MacBook Air** | Chip: `Apple M3` | Oliz (12), Bigbyte (6), InfoTechs (6), Maxell (4), Mudita (2) | **1** | 8 | InfoTechs **NPR 269,900** (`15.3"`, `16GB/512GB`, OOS) |

### Why `asus tuf a15 ryzen 7 rtx 4060` Returned `0` Direct Matches
1. **`query_links()` strips `ryzen 7` and `rtx 4060` before ranking product links (`backend/app/scrapers.py:398`):** Line 398 overwrites `query = discovery_query(query)`, turning `"asus tuf a15 ryzen 7 rtx 4060"` into `"ASUS TUF A15"` before scoring `<a>` links on each retailer's search page.
2. **`MAX_PAGES = 8` burns all page slots on lower-tier GPUs:** Every `ASUS TUF A15` link gets identical priority (`130`), so the collector fetches the first 5–6 `ASUS TUF A15` links in DOM order (`RTX 2050` / `RTX 3050` / `RTX 4050`) and stops at `MAX_PAGES = 8` without ever visiting `RTX 4060` product links lower on the page.

---

## 2. Why `Lenovo LOQ 15 i5-13450HX RTX 4050 16GB RAM 512GB SSD 15.6 inch 144Hz` Returned Nothing — Plus Initial 12 Full-Spec Queries

### Direct Diagnosis of `Lenovo LOQ 15 i5-13450HX RTX 4050 16GB RAM 512GB SSD 15.6 inch 144Hz`
DealPal parsed: `brand: "Lenovo"`, `family: "LOQ 15"`, `processor: "I5-13450HX"`, `gpu: "RTX 4050"`, `ram_gb: 16`, `storage_gb: 512`, `storage_type: "SSD"`, `display_inches: 15.6`, `refresh_hz: 144`. Despite **6 retailers importing 25 Lenovo LOQ pages**, `total` was **`0`**:
1. **Exact CPU + GPU SKU mismatch in crawled Nepali stock:** All crawled `Lenovo LOQ 15` pages with **`i5-13450HX`** carry **`RTX 3050 6GB`** (Maxell NPR 160,000 & 162,000; ITTI NPR 165,000), while all crawled `Lenovo LOQ + Core i5 + RTX 4050` pages carry **`i5-12450HX`** (Bigbyte NPR 182,800; Nagmani NPR 235,900 & 245,900) or **`i7-13650HX` / `Ryzen 7 7445HS` / `Ryzen 5 7235HS`**.
2. **`query_links()` ignored `13450hx` and `4050` when picking which 5 LOQ links to open per store (`scrapers.py:398`).**
3. **Strict 7-attribute conjunctive filter (`catalog.py:155-157`):** Any listing whose title omits even one of the 7 attributes (`processor`, `gpu`, `ram_gb`, `storage_gb`, `display_inches`, `refresh_hz`) is unconditionally discarded (`return False`).

| # | Query Submitted | Model & All Specs Searched | Direct Matches | Alternatives | Why Empty / Result Note |
|---:|---|---|---:|---:|---|
| 1 | `laptop` | Category `laptop` only | **197** | 0 | Broad category query returns all observed laptops |
| 2 | `Lenovo LOQ 15 i5-13450HX RTX 4050 16GB RAM 512GB SSD 15.6 inch 144Hz` | **Lenovo LOQ 15** (`i5-13450HX`, `RTX 4050`, `16GB`, `512GB SSD`, `15.6"`, `144Hz`) | **0 (Empty)** | 8 | Crawled `i5-13450HX` units have `RTX 3050`; crawled `i5 + RTX 4050` units have `i5-12450HX` |
| 3 | `Lenovo LOQ RTX 4050 16GB RAM 512GB SSD` | **Lenovo LOQ** (`RTX 4050`, `16GB`, `512GB SSD`) | **6** | 8 | Removing exact CPU + display/Hz matches 6 LOQ configs (NPR 165k–261.9k) |
| 4 | `ASUS TUF A15 FA507NU Ryzen 7 7735HS RTX 4050 16GB RAM 512GB SSD` | **ASUS TUF A15 FA507NU** (`Ryzen 7 7735HS`, `RTX 4050`, `16GB`, `512GB SSD`) | **1** | 8 | Matched Maxell NPR 143,000 (OOS) |
| 5 | `Acer Nitro V 15 ANV15-51 i5-13420H RTX 4050 16GB RAM 512GB SSD 144Hz` | **Acer Nitro V 15 ANV15-51** (`i5-13420H`, `RTX 4050`, `16GB`, `512GB SSD`, `144Hz`) | **0 (Empty)** | 8 | Bigbyte SEO title lacked RAM/SSD/Hz; Mudita `512GB M.2 SSD` failed `storage_gb` parser |
| 6 | `Apple MacBook Air M3 16GB RAM 512GB SSD 13.6 inch` | **Apple MacBook Air M3** (`M3`, `16GB`, `512GB SSD`, `13.6"`) | **0 (Empty)** | 8 | Only M3 16/512 imported was 15.3"; Oliz uses `13"` (`13.0`); Mudita `13.6&quot;` & `16GB Unified Memory` failed parser |
| 7 | `Apple MacBook Air M3 16GB RAM 512GB SSD` | **Apple MacBook Air M3** (`M3`, `16GB`, `512GB SSD`) | **1** | 8 | Matched InfoTechs 15.3" M3 at NPR 269,900 (OOS) |
| 8 | `HP Victus 15 Ryzen 5 7535HS RTX 2050 16GB RAM 512GB SSD` | **HP Victus 15** (`Ryzen 5 7535HS`, `RTX 2050`, `16GB`, `512GB SSD`) | **0 (Empty)** | 8 | Maxell & Bigbyte only have the **8GB RAM** variant (matched #10 in Section 1 when RAM omitted) |
| 9 | `Dell Inspiron 15 3520 i5-1235U 16GB RAM 512GB SSD 15.6 inch` | **Dell Inspiron 15 3520** (`i5-1235U`, `16GB`, `512GB SSD`, `15.6"`) | **0 (Empty)** | 8 | InfoTechs only had `i7-1255U / 8GB RAM` variant |
| 10 | `MSI Cyborg 15 A13VF i7-13620H RTX 4060 16GB RAM 512GB SSD 144Hz` | **MSI Cyborg 15 A13VF** (`i7-13620H`, `RTX 4060`, `16GB`, `512GB SSD`, `144Hz`) | **0 (Empty)** | 8 | Unrecognized SKU `A13VF` polluted store search query `"MSI cyborg 15 a13vf"` → 0 imports |
| 11 | `ASUS Zenbook 14 OLED Core Ultra 7 155H 16GB RAM 1TB SSD under NPR 200000` | **ASUS Zenbook 14 OLED** (`Core Ultra 7 155H`, `16GB`, `1TB SSD`, `< NPR 200k`) | **0 (Empty)** | 2 | **False negative:** Nagmani has it at NPR 186,900, but hyphenated `Core Ultra 7 - 155H` missed CPU regex & `unknown` stock hid price |
| 12 | `Razer Blade 16 i9-14900HX RTX 4080 32GB RAM 2TB SSD 240Hz` | **Razer Blade 16** (`i9-14900HX`, `RTX 4080`, `32GB`, `2TB SSD`, `240Hz`) | **0 (Empty)** | **0 (Empty)** | Not carried by stores, and hard `32GB / 2TB / 240Hz` floors eliminated all alternatives |

---

## 3. Complete 50-Model Live Search Audit (`50/50` Completed)

We ran **50 additional distinct laptop models** against the live stack:
- **Group A (`#01`–`#25`, Concise `<brand> <model> <cpu> [gpu]`):** **`10 / 25` (`40%`)** returned direct matches; **`15 / 25` (`60%`)** returned `0` direct matches (`8` returned `0` matches AND `0` alternatives).
- **Group B (`#26`–`#50`, Full-Spec `<brand> <model> <exact cpu> [gpu] <ram> <ssd> <display> [hz]`):** **`1 / 25` (`4%`)** returned direct matches; **`24 / 25` (`96%`)** returned **`0` direct matches**!

### Group A: 25 Concise `<Brand> <Model> <CPU> [GPU]` Models (`#01`–`#25`)

| # | Model Name | Exact Query Searched | Live Retailer Imports | Direct Matches | Alts | Output / Exact Reason If Empty |
|---:|---|---|---|---:|---:|---|
| 01 | **ASUS TUF F15** | `asus tuf f15 i7 rtx 4060` | Maxell (4), Bigbyte (3), InfoTechs (2), Nagmani (1) | **1** | 8 | Bigbyte **NPR 178,800** (OOS) |
| 02 | **ASUS ROG Strix G16** | `asus rog strix g16 i7 rtx 4060` | Mudita (3), InfoTechs (3), Maxell (1), Nagmani (1) | **1** | 8 | InfoTechs **NPR 202,999** (OOS) |
| 03 | **ASUS ROG Zephyrus G14** | `asus zephyrus g14 ryzen 9 rtx 4060` | Bigbyte (6), InfoTechs (1) | **2** | 8 | Bigbyte **NPR 222,800** (OOS); InfoTechs **NPR 233,999** (OOS) |
| 04 | **ASUS Vivobook 16X** | `asus vivobook 16x i5 rtx 3050` | InfoTechs (1) | **0** | 8 | **Empty:** Imported InfoTechs Vivobook 16X had different CPU/GPU SKU |
| 05 | **ASUS ProArt P16** | `asus proart p16 ryzen ai 9 rtx 4060` | *None* | **0** | **0** | **Empty (Parser bug):** `ryzen ai 9` without model number is not in tier regex (`understanding.py:225`), so `ryzen, ai, 9` leaked into `title_terms` & discovery query |
| 06 | **Lenovo Legion 5** | `lenovo legion 5 i7 rtx 4060` | InfoTechs (5), Maxell (4), Bigbyte (3), Nagmani (3), ITTI (2), Mudita (2) | **0** | 8 | **Empty:** 19 Legion pages imported! Store titles use `Legion 5i` / `Legion Pro 5` (`"5"` != `"5i"` in `title_terms`) or different GPU within `MAX_PAGES = 8` |
| 07 | **Lenovo Legion Pro 5** | `lenovo legion pro 5 i9 rtx 4070` | InfoTechs (4), Nagmani (3), Maxell (2), Mudita (2), Bigbyte (1) | **0** | 6 | **Empty:** 12 pages imported, but crawled Legion Pro 5 units had `i7` / `RTX 4060` (`query_links` did not prioritize `i9` / `4070`) |
| 08 | **Lenovo IdeaPad Slim 3** | `lenovo ideapad slim 3 ryzen 5` | InfoTechs (6), Maxell (4), Bigbyte (4), Mudita (2), ITTI (1), Megatech (1) | **4** | 8 | Mudita **NPR 89,999** (`in_stock`); ITTI **NPR 112,000** (`in_stock`); InfoTechs **NPR 137,999** (`in_stock`) |
| 09 | **Lenovo IdeaPad Slim 5** | `lenovo ideapad slim 5 core ultra 5` | *None* | **0** | **0** | **Empty (Parser bug):** `core ultra 5` tier not recognized (`understanding.py:225`) → `core, ultra, 5` leaked into `title_terms` & `shared < 2` killed alts |
| 10 | **Lenovo Yoga 7** | `lenovo yoga 7 core ultra 7` | *None* | **0** | **0** | **Empty (Parser bug):** `core ultra 7` tier not recognized → `core, ultra, 7` leaked into `title_terms` & discovery query |
| 11 | **Lenovo ThinkPad E14** | `lenovo thinkpad e14 core i5` | InfoTechs (6), Nagmani (4), Megatech (4), Bigbyte (2), ITTI (1) | **0** | **0** | **Empty:** 17 ThinkPad E14s imported, but newer units use `Core Ultra 5` / `Core 5 210H` / `Ryzen` (not `Core i5`), and single-spec query (`shared = 1 < 2`) forced `alts = 0`! |
| 12 | **Acer Predator Helios Neo 16** | `acer predator helios neo 16 i7 rtx 4060` | Bigbyte (4), Maxell (2), InfoTechs (2), Mudita (1) | **1** | 8 | Maxell **NPR 170,000** (OOS) |
| 13 | **Acer Nitro V 16** | `acer nitro v 16 i7 rtx 4050` | Maxell (4), Bigbyte (3), InfoTechs (3), ITTI (1), Mudita (1) | **2** | 8 | Maxell **NPR 194,000** (`in_stock`); Mudita **NPR 204,999** (`in_stock`) |
| 14 | **Acer Swift Go 14** | `acer swift go 14 core ultra 5` | *Cached ITTI* | **1** | 8 | ITTI **NPR 163,000** (`in_stock`) — matched only because ITTI's title happened to contain literal words `core`, `ultra`, `5`! |
| 15 | **Acer Aspire 5** | `acer aspire 5 i5 rtx 2050` | InfoTechs (2), Bigbyte (1) | **0** | 8 | **Empty:** Imported Aspire 5 units had integrated Intel graphics (no `RTX 2050`) |
| 16 | **HP Omen 16** | `hp omen 16 i7 rtx 4060` | InfoTechs (5), Bigbyte (2), Mudita (1) | **0** | 8 | **Empty:** Imported Omen 16 units had Ryzen / RTX 4050 / RTX 4070 or `Core i7 14th Gen 14650HX` (which failed CPU extraction due to `"14th Gen"`!) |
| 17 | **HP Victus 16** | `hp victus 16 ryzen 7 rtx 4060` | Bigbyte (1), InfoTechs (1) | **1** | 7 | Bigbyte **NPR 174,800** (OOS) |
| 18 | **HP OmniBook X 14** | `hp omnibook x 14 core ultra 7` | *None* | **0** | **0** | **Empty (Parser bug):** Catalog *has* `HP OmniBook X Flip 14 Core Ultra 7 256V`, but `core ultra 7` tier wasn't parsed as `processor` and `shared < 2` killed alts |
| 19 | **HP Envy x360 14** | `hp envy x360 14 core ultra 7` | *None* | **0** | **0** | **Empty (Parser bug):** Same `core ultra 7` tier regex omission in `understanding.py:225` |
| 20 | **Dell G15** | `dell g15 i7 rtx 4060` | *None* | **0** | **0** | **Empty (Category bug):** `Dell G15` is missing from `LAPTOP_PATTERN` (`product_types.py:34-41`)! `category` became `None`, sending raw spec query to stores & returning `0` alts |
| 21 | **Dell XPS 13** | `dell xps 13 core ultra 7` | *None* | **0** | **0** | **Empty (Parser bug):** Catalog *has* `Dell XPS 13 Core Ultra 7 355` (Maxell NPR 147,000 `in_stock`), but `core ultra 7` wasn't parsed as `processor` (`model_identity` strips CPU block so `title_matches` fails on `core, ultra, 7`!) |
| 22 | **Dell Alienware 16** | `dell alienware 16 core i7 rtx 4060` | InfoTechs (5), Maxell (1), Mudita (1) | **0** | 8 | **Empty:** Crawled Alienware 16 units used `Core 7 240H + RTX 5050` or `Core Ultra 9`, not `Core i7 + RTX 4060` |
| 23 | **MSI Katana 15** | `msi katana 15 i7 rtx 4060` | InfoTechs (2) | **1** | 8 | InfoTechs **NPR 213,999** (OOS) |
| 24 | **MSI Thin 15** | `msi thin 15 i5 rtx 3050` | *None* | **0** | 8 | **Empty:** Store listings use `MSI Thin GF63` / `Thin A15` or RTX 2050 |
| 25 | **Apple MacBook Pro 14** | `apple macbook pro 14 m4` | Oliz (6), Bigbyte (4), InfoTechs (3), Mudita (2) | **1** | 8 | InfoTechs **NPR 387,999** (OOS) *(Oliz writes `14"` which stripped `"14"` or listed M4 Pro/M5)* |

### Group B: 25 Full-Spec `<Brand> <Model> <Exact CPU> [GPU] <RAM> <SSD> <Display> [Hz]` Models (`#26`–`#50`)

Notice the stark contrast: even on models that **succeeded** in Group A (`ASUS TUF F15` `#01`, `ASUS ROG Strix G16` `#02`, `Acer Nitro V 16` `#13`, `HP Victus 16` `#17`), adding full RAM + SSD + Display + Refresh-rate specs dropped direct matches to **`0` (`24 of 25` empty!)**.

| # | Model Name | Exact Full-Spec Query Searched | Live Retailer Imports | Direct Matches | Alts | Exact Reason Why Empty (or Match) |
|---:|---|---|---|---:|---:|---|
| 26 | **Lenovo LOQ 15IRX9** | `Lenovo LOQ 15IRX9 i7-13650HX RTX 4060 16GB RAM 512GB SSD 15.6 inch 144Hz` | Maxell (6), ITTI (5), Nagmani (6), InfoTechs (6), Mudita (3) | **0** | 8 | Crawled `LOQ 15IRX9 i7-13650HX` at Maxell has `RTX 4050`, not `RTX 4060`; `model_number` (`15IRX9`) also null on DB rows |
| 27 | **Lenovo LOQ 15AHP9** | `Lenovo LOQ 15 Ryzen 7 8845HS RTX 4060 16GB RAM 512GB SSD 15.6 inch 144Hz` | Maxell (7), Nagmani (6), InfoTechs (6), ITTI (5), Bigbyte (3), Mudita (3) | **0** | 8 | 30 pages imported, all `Ryzen 7 7445HS + RTX 4050/3050`; `8845HS + RTX 4060` not in top 5 links per store |
| 28 | **Lenovo Legion 5i 16** | `Lenovo Legion 5i 16 i7-14650HX RTX 4060 16GB RAM 1TB SSD 16 inch 165Hz` | Bigbyte (1) | **0** | 8 | `"14th Gen"` interleaved CPU strings (`Core i7 14th Gen 14650HX`) lose `processor` (`None`) + Bigbyte title omits `165Hz` |
| 29 | **Lenovo IdeaPad Gaming 3** | `Lenovo IdeaPad Gaming 3 15 Ryzen 5 6600H RTX 3050 16GB RAM 512GB SSD 15.6 inch 120Hz` | InfoTechs (2), Maxell (1) | **0** | 8 | Older `Ryzen 5 6600H / 120Hz` SKU replaced by LOQ / Slim 3 in store listings |
| 30 | **Lenovo ThinkPad T14** | `Lenovo ThinkPad T14 Core Ultra 7 155U 16GB RAM 512GB SSD 14 inch` | Nagmani (4), InfoTechs (2) | **0** | 8 | Nagmani writes `Core Ultra 7 - 155U` (hyphen breaks CPU regex) or carries `Core Ultra 5` |
| 31 | **ASUS TUF Gaming A16** | `ASUS TUF A16 Ryzen 7 7735HS RTX 4050 16GB RAM 512GB SSD 16 inch 165Hz` | InfoTechs (6), ITTI (1), Mudita (1) | **0** | 8 | ASUS TUF A16 Advantage/Gaming SKUs in Nepal carry Radeon RX 7600S or different CPU/GPU |
| 32 | **ASUS TUF F15** *(matched `#01`!)* | `ASUS TUF F15 i7-13620H RTX 4060 16GB RAM 512GB SSD 15.6 inch 144Hz` | Maxell (4), Bigbyte (3), InfoTechs (2), Nagmani (1) | **0** | 8 | **Direct A/B proof:** Matched Bigbyte in `#01`, but Bigbyte's title omits `13620H` / `15.6"` / `144Hz`, so full-spec query rejected it! |
| 33 | **ASUS ROG Strix G16** *(matched `#02`!)* | `ASUS ROG Strix G16 i7-13650HX RTX 4060 16GB RAM 1TB SSD 16 inch 165Hz` | Mudita (3), InfoTechs (3), Maxell (1), Nagmani (1) | **0** | 8 | **Direct A/B proof:** Matched InfoTechs in `#02`, but differed on exact CPU (`13650HX` vs `14650HX`) or `512GB` vs `1TB` SSD |
| 34 | **ASUS ROG Zephyrus G16** | `ASUS Zephyrus G16 Core Ultra 9 185H RTX 4070 32GB RAM 1TB SSD 16 inch 240Hz` | InfoTechs (3), Mudita (2), Maxell (1), ITTI (1), Bigbyte (1), Nagmani (1) | **0** | 2 | Imported Zephyrus G16 units had `RTX 4060` or `16GB RAM`; `32GB + 240Hz` floor also cut alternatives to 2 |
| 35 | **ASUS Vivobook S 14 OLED** | `ASUS Vivobook S 14 OLED Core Ultra 5 125H 16GB RAM 512GB SSD 14 inch 120Hz` | *None* | **0** | 8 | Required all 4 `title_terms: ['vivobook', 's', '14', 'oled']` + `120Hz` in title |
| 36 | **Acer Nitro 5** | `Acer Nitro 5 i5-12500H RTX 3050 16GB RAM 512GB SSD 15.6 inch 144Hz` | Bigbyte (6), InfoTechs (1) | **0** | 8 | Bigbyte titles omit `15.6"` / `144Hz` / `16GB` or carry `8GB RAM` |
| 37 | **Acer Nitro V 16** *(matched `#13`!)* | `Acer Nitro V 16 Ryzen 7 8845HS RTX 4060 16GB RAM 512GB SSD 16 inch 165Hz` | Maxell (4), Bigbyte (3), InfoTechs (3), ITTI (1), Mudita (1) | **0** | 8 | Crawled Nitro V 16 units had `i7-14650HX + RTX 4050 (180Hz)` or `Ryzen 5 240 + RTX 5050 (180Hz)` |
| 38 | **Acer Predator Helios 16** | `Acer Predator Helios 16 i9-14900HX RTX 4080 32GB RAM 1TB SSD 16 inch 240Hz` | Bigbyte (5), Maxell (2), InfoTechs (2), Mudita (1) | **0** | 2 | Crawled Predator units were `Helios Neo 16` (`i7 + RTX 4060 / 16GB`); `32GB + 240Hz` floor cut alts to 2 |
| 39 | **Acer Swift Go 14 OLED** | `Acer Swift Go 14 Core Ultra 7 155H 16GB RAM 1TB SSD 14 inch 90Hz` | InfoTechs (4), Bigbyte (1), Mudita (1) | **0** | 8 | Store titles omit `"90Hz"` (`specs["refresh_hz"] = None`) or carry `512GB SSD` |
| 40 | **HP Victus 16** *(matched `#17`!)* | `HP Victus 16 Ryzen 7 7840HS RTX 4050 16GB RAM 512GB SSD 16.1 inch 144Hz` | Bigbyte (1), InfoTechs (1) | **0** | 8 | Bigbyte's Victus 16 title lacked `16.1 inch` / `144Hz` and carried `RTX 4060` |
| 41 | **HP Omen Transcend 14** | `HP Omen Transcend 14 Core Ultra 7 155H RTX 4060 16GB RAM 1TB SSD 14 inch 120Hz` | *None* | **0** | 8 | `transcend` in `discovery_query` returned 0 candidate pages across stores |
| 42 | **HP Spectre x360 14** | `HP Spectre x360 14 Core Ultra 7 155H 16GB RAM 1TB SSD 14 inch 120Hz` | Mudita (1) | **0** | 8 | Mudita's Spectre x360 title uses `&quot;` for `14"` (`display_inches = None`) and omits `"120Hz"` (`refresh_hz = None`) |
| 43 | **Dell Inspiron 14 Plus 7440** | `Dell Inspiron 14 Plus 7440 Core Ultra 7 155H 16GB RAM 1TB SSD 14 inch` | ITTI (1), InfoTechs (1) | **2** | 8 | **ONLY full-spec match in all 25!** ITTI **NPR 155,000** (`in_stock`) & InfoTechs **NPR 179,999** (OOS) — worked because we did *not* include `Hz` and ITTI's title included every single requested field! |
| 44 | **Dell XPS 14 9440** | `Dell XPS 14 Core Ultra 7 155H RTX 4050 16GB RAM 1TB SSD 14.5 inch 120Hz` | Mudita (1) | **0** | 8 | Mudita's XPS 14 lacked `14.5"` / `120Hz` or integrated Arc GPU variant |
| 45 | **Dell Latitude 5440** | `Dell Latitude 5440 i5-1335U 16GB RAM 512GB SSD 14 inch` | InfoTechs (1) | **0** | 8 | InfoTechs Latitude 5440 differed on `8GB RAM` / exact CPU (`i5-1345U` vs `i5-1335U`) |
| 46 | **MSI Stealth 16 AI Studio** | `MSI Stealth 16 Core Ultra 9 185H RTX 4070 32GB RAM 1TB SSD 16 inch 240Hz` | *None* | **0** | 2 | 0 store candidates; `32GB + 240Hz` floor left only 2 alternatives |
| 47 | **MSI Modern 14 C13M** | `MSI Modern 14 i5-1335U 16GB RAM 512GB SSD 14 inch` | Bigbyte (3), InfoTechs (1) | **0** | 8 | Imported MSI Modern 14 units carry `8GB RAM` or `i5-1235U` / `i3` |
| 48 | **Apple MacBook Air 15 M4** | `Apple MacBook Air 15 M4 16GB RAM 512GB SSD 15.3 inch` | InfoTechs (3), Bigbyte (2), Mudita (2) | **0** | 8 | **Token collision bug:** `"15"` became a mandatory `title_term`, while retailers write `"Apple MacBook Air M4 (15.3-inch ...)"` (no standalone `"15"` in `model_identity`) + Mudita `16GB Unified Memory` lost `ram_gb` |
| 49 | **Apple MacBook Pro 16 M4 Pro** | `Apple MacBook Pro 16 M4 Pro 24GB RAM 512GB SSD 16.2 inch 120Hz` | InfoTechs (6), Oliz (4), Bigbyte (4) | **0** | 8 | **14 MacBook Pro pages imported, 0 matched:** No Nepali retailer writes `"120Hz"` in MacBook Pro titles (`refresh_hz = None`), Oliz writes `16"` (`16.0` != `16.2`), and `"16"` in `title_terms` collides with `16.2-inch`! |
| 50 | **Gigabyte Aorus 16X** | `Gigabyte Aorus 16X i7-14650HX RTX 4060 16GB RAM 1TB SSD 16 inch 165Hz` | *None* | **0** | 8 | Not stocked across the 10 configured retailers |

---

## 4. Simultaneous 10-Website Scraping & Latency Reduction (Cutting ~45s Down to ~3–8s)

### Can All 10 Websites Be Scraped Simultaneously and Quickly?
**Yes.** DealPal *already* launches 10 concurrent worker threads (`LIVE_SEARCH_WORKERS=10` via `ThreadPoolExecutor` in `backend/app/live_search.py:100`—one thread per retailer domain). **However, every live search still takes ~44–46 seconds** because of **five architectural bottlenecks** that hold fast websites hostage to the slowest website and burn unnecessary sequential sleeps:

| Bottleneck in Current Code | Observed Impact | Recommended Fix (No Access-Rule Bypass Required) | Expected Time Saved |
|---|---|---|---|
| **1. All-or-nothing blocking response (`live_search.py:98-150`, `sources.json`)** | Fast stores (`ITTI` ~7–17s, `Oliz` ~17s, `Bigbyte` ~17s, `Maxell` ~18s, `Nagmani` ~18s) finish in <20s, **but `POST /api/v1/search/live` blocks until the slowest 45s thread finishes** (`Mudita` 45s, `InfoTechs` 25–45s, and `NeoStore` 45s which yielded `0` imports across all 74 searches!). | **Stream progressive per-retailer updates (SSE / incremental polling):** Commit each retailer's offers to PostgreSQL as soon as its worker finishes (`as_completed`) and stream partial completion events to `SearchPage.tsx` so shoppers see fast-store prices in **3–8s** while slower stores finish in the background. Lower/disable `45s` budgets on `0`-yield sources (`NeoStore`, `Hukut`) until adapters are ready. | **~25–35s faster time-to-first-prices** |
| **2. Re-fetching `/robots.txt` + homepage `/` on *every* search (`scrapers.py:487-526`)** | Every single search downloads `/robots.txt`, sleeps `2s+`, downloads `/` just to re-discover the static `<form>` search URL, sleeps another `2s+`, and only *then* requests `/?s=...`. | **Cache parsed `RobotsPolicy` per domain in memory (e.g., 30–60 min TTL)** and store verified direct search-URL templates in `docs/sources.json` (falling back to homepage discovery only if a template fails). Still enforces `robots.txt` on every URL with zero extra round-trips. | **~4–16s saved per search** (eliminates 2 HTTP round-trips + 2 crawl-delay sleeps per store) |
| **3. Hardcoded `2.0s` minimum sleep between pages even when `robots.txt` has no `Crawl-delay` (`robots.py:71`, `scrapers.py:227`)** | Fetching 5 product pages sequentially adds `5 × 2.0s = 10.0s` of pure `time.sleep()` even on fast stores with no `Crawl-delay` directive. | Keep explicit `robots.txt` `Crawl-delay` / `Request-rate` / `Retry-After` mandatory, **but lower the default fallback spacing when unspecified (e.g., `0.5s–0.75s`)** or use `asyncio` (`httpx.AsyncClient`) with bounded per-domain concurrency (`2` concurrent product-page fetches when no `Crawl-delay` is set). | **~6–8s saved per store** |
| **4. Extracting prices only after visiting 5–6 full product pages (`scrapers.py:527-536`)** | Even when search-result cards or embedded JSON (`Oliz`, `ITTI`, WooCommerce/Magento search cards) already expose title, URL, price, and stock, the collector skips search pages (`discovery_page`) and fetches up to 6 individual product HTML pages sequentially. | Where a retailer's search response or embedded JSON already provides verified product identity + NPR price + availability (such as `ITTI` Flight JSON and `Oliz` collection JSON), validate and ingest directly or fetch only the top 2–3 exact-spec product URLs. | **~5–10s saved per store** |
| **5. Global `lookup_lock` (`live_search.py:22, 75`) & raw-query cache key (`live_search.py:74`)** | `lookup_lock` blocks *all* other concurrent searches server-wide (`status: "busy"`), and caching by raw query string forces a full 45s re-scrape when a user refines `"lenovo loq rtx 4050"` → `"lenovo loq i5 rtx 4050"` even though both send `?s=Lenovo+LOQ` to retailers. | **Replace global `lookup_lock` with per-domain async rate limiters** (`dict[domain, asyncio.Lock]` + next-allowed timestamp) so multiple shoppers run concurrently, and key the discovery page cache on `(source.id, discovery_query(query))`. | Eliminates `15s–60s` `"busy"` queueing & redundant `45s` re-scrapes |

---

## 5. Prioritized Code Fixes for Empty & Incomplete Laptop Outputs

*(Original recommendations from the audit. Implementation and verification status are recorded in Section 6 below.)*

1. **Stop discarding missing secondary specs on full-spec searches (`backend/app/catalog.py:155-157`):**
   - Today, `constraints()` rejects any product where `product["specs"].get(field) is None` for `display_inches` or `refresh_hz` (and even when a retailer has an SEO-shortened title). Because retailers rarely put `"120Hz"` on MacBook Pros (`#49`) or `"90Hz"` on OLED ultrabooks (`#39`), **96% (`24/25`) of full-spec searches failed**.
   - **Fix:** Keep explicit **conflicts** (`144Hz` vs `60Hz`, `8GB` vs `16GB`) out of exact matches, **but allow `None` (unverified) secondary display/refresh attributes to remain as `"possible"` matches** with a clear `"Confirm 144Hz / 15.6\" on retailer page"` note (which `classify()` in `understanding.py:403-404` *already* implements—`catalog.py:155-157` simply blocks `classify()` from ever seeing them!).
2. **Preserve CPU/GPU/RAM/SSD tokens when ranking candidate links in `query_links()` (`backend/app/scrapers.py:398-435`):**
   - Keep `discovery_query(query)` for submitting `<form>` searches (`/?s=ASUS+TUF+A15`), **but add bonus priority (`+15` per matching GPU/CPU/capacity token such as `4060`, `4070`, `13450hx`, `8845hs`, `1tb`) when ranking discovered product URLs** so `asus tuf a15 ryzen 7 rtx 4060` and `lenovo loq i7 rtx 4060` open the `RTX 4060` pages *first* within `MAX_PAGES = 8`.
3. **Add `Core Ultra 5/7/9`, `Core 5/7`, and `Ryzen AI 5/7/9` to CPU tier recognition (`backend/app/understanding.py:121-133, 224-228`):**
   - Fixes the **6 completely empty `0`-match / `0`-alt failures** (`#05`, `#09`, `#10`, `#18`, `#19`, `#21` — including `dell xps 13 core ultra 7` and `hp omnibook x 14 core ultra 7` which are already in the catalog!).
4. **Fix title specification extraction blind spots (`backend/app/understanding.py`, `backend/app/capacities.py`, `backend/app/product_types.py`):**
   - Add `dell\s+g1[56]` (`Dell G15` / `G16`, `#20`) to `LAPTOP_PATTERN` in `product_types.py:34-41`.
   - Decode HTML entities (`&quot;`, `&amp;`) and curly quotes (`”`) before regex parsing (`Mudita`, `InfoTechs`).
   - Support hyphenated `Core Ultra 7 - 155H` (`Nagmani`, Query `#11` & `#30`) and generation-interleaved `Intel Core i5 13th Gen 13420H` / `Core i7 14th Gen 14650HX` (`InfoTechs`, `Maxell`).
   - Support Apple `16GB Unified Memory` and SSD qualifiers (`512GB M.2 SSD`, `512GB Gen4 SSD`, `512GB PCIe NVMe Storage`).
5. **Expand recognized laptop `family` names & handle nominal screen sizes (`13"` ↔ `13.6"`, `15"` ↔ `15.3"`, `16"` ↔ `16.2"`) (`backend/app/understanding.py:190-204, 384-395`):**
   - Recognize `MacBook Air 13/15`, `MacBook Pro 14/16`, `Legion 5/5i/Pro 5`, `ZenBook 14`, `Vivobook`, `IdeaPad`, `ThinkPad`, `XPS`, `Inspiron`, `Omen`, `Spectre`, `Predator`, `Katana`, and `Cyborg` so `"15"` in `MacBook Air 15` (`#48`) or `"16"` in `MacBook Pro 16` (`#49`) maps to the 15.3"/16.2" family rather than failing literal token matching.
6. **Allow single-attribute queries & near-miss RAM/SSD variants in `Alternatives` (`backend/app/understanding.py:468-475`, `backend/app/catalog.py:165-179`):**
   - Lower `shared >= 2` to `shared >= 1` when the query itself only specifies 1 critical spec (`lenovo thinkpad e14 core i5`, `#11`), and include same-family lower-RAM configurations (`8GB` vs `16GB`) as badged near-matches when `total == 0`.


---

## 6. Implementation and Verification — 1 December 2026

### Completed output fixes

| Recommendation | Implemented behavior | Responsible files |
|---|---|---|
| Missing secondary specifications | Laptop listings with unknown screen size or refresh rate can reach classification as **possible** matches, with the requested value and a retailer-confirmation note. Explicit conflicts remain excluded. Missing requested CPU, GPU, RAM or storage still cannot satisfy a direct match. | `backend/app/catalog.py`, `backend/app/understanding.py` |
| Link prioritization | Store forms still receive the model discovery query. Product-link ranking additionally rewards requested CPU, GPU and capacity tokens, including GB/TB forms, within the existing page budget. | `backend/app/scrapers.py` |
| New CPU tiers | Core Ultra 5/7/9, Core 5/7/9 and Ryzen AI 5/7/9 are recognized as CPU filters. Tier queries match models within that tier; Core i7, Core 7 and Core Ultra 7 remain distinct. | `backend/app/understanding.py` |
| Extraction gaps | Decode HTML entities and curly quotes; normalize hyphenated Core Ultra and generation-interleaved Intel names; recognize unified memory and M.2, Gen4 and PCIe/NVMe storage labels; classify Dell G15/G16 as laptops while retaining accessory exclusions. | `backend/app/product_types.py`, `backend/app/capacities.py` |
| Laptop family names | Recognize the requested additional laptop families. MacBook nominal family sizes use explicit screen evidence, avoiding stray size tokens. A retailer's nominal 13/15/16-inch measurement stays **possible**, with a confirmation note, when the query requests its corresponding precise MacBook measurement. Legion 5, 5i and Pro 5 remain distinct models. | `backend/app/understanding.py` |
| Useful alternatives | A same-brand, same-family laptop can be suggested for a one-attribute query with a clearly stated difference. Lower-RAM/storage configurations are allowed only as same-family alternatives when no direct matches exist. Budget, condition, GPU “or better” restrictions and refresh-rate floors remain enforced. | `backend/app/catalog.py`, `backend/app/understanding.py` |

### Completed latency improvements

| Recommendation | Implementation and limits |
|---|---|
| Progressive results | Keep the existing POST endpoint and per-retailer commits. While a submitted lookup is pending, the frontend polls the read-only catalog every 1.5 seconds. A fast retailer's committed offers appear before slow retailers finish. Reads do not overlap; polling stops on completion, error or navigation. Per-retailer status summaries remain part of the final lookup response. |
| Robots and navigation caching | Validated robots policies have a 30-minute TTL and 64-entry bound. Navigation HTML has a five-minute TTL and 16-entry bound; responses are already limited to 2 MB each. Cache keys include the source profile and canonical URL, so refinements sharing a model discovery URL reuse navigation. The implementation caches forms discovered from actual pages rather than inventing or hard-coding unverified search templates. Failed lookups invalidate their navigation entries for the next explicit lookup. |
| Request spacing | Use a 0.75-second fallback. Explicit Crawl-delay, Request-rate and Retry-After restrictions continue to take precedence. Cached robots rules still gate every content URL, and an expired policy must be fetched again. |
| Reduce product-page work | Rank relevant configuration links first and stop a specific laptop lookup after three priced, compatible configurations with known requested primary attributes. Broad queries retain the usual page limit. This uses the report's bounded-product-fetch option: collection/search cards remain discovery inputs, not fresh price evidence. Product prices and timestamps come from fresh product-page reads. |
| Concurrent shoppers | Replace the whole-lookup lock with per-domain reservations and cooldowns. A busy domain cannot block another domain. Busy domains are returned as cooldown statuses and retried by the existing submitted-query flow. A short ingestion lock protects shared database identities across requests; no HTTP operation holds that lock. |
| Low-yield sources | Hukut and NeoStore remain enabled with ten-second query budgets. This bounds their impact without claiming that their adapters or stock coverage are complete. |

The implementation reuses synchronous HTTP workers and the existing API contract. It does not add an async job service, new endpoints, scheduled collection, database migrations or a new dependency. The production requirement remains **one API worker and one replica**, because domain reservations, caches and cooldowns are process-local. See `docs/architecture.md` for the updated request flow.

### Verification

- Targeted regressions cover CPU tiers, extraction formats, nominal MacBook sizes, strict conflicts, unknown secondary fields, same-family alternatives and GPU/capacity link ordering.
- Transport tests verify robots-cache expiration and denial, navigation reuse across laptop refinements, fresh product-price reads, cache bounds, progress before a slow source completes, independent domains, and lock cleanup with Retry-After retained after a database failure.
- Frontend tests verify progressive display before lookup completion, polling cleanup, obsolete-response handling, and continued protection against duplicate retailer requests.
- `backend/.venv/bin/python -m pytest backend/tests -q`: **390 passed** in 22.33 seconds, using isolated SQLite test databases and intercepted retailer transport.
- `cd frontend && npm test -- --reporter=dot`: **25 passed**.
- `cd frontend && npm run build`: **passed** (TypeScript and Vite production build).
- `python3 -m compileall -q backend/app`: **passed**.
- These checks prove application behavior under controlled inputs; they do not establish live retailer availability or a 3–8-second response time.

### Deployment and remaining live acceptance

**Historical deployment limitation, resolved by Section 7:** At the time of the initial implementation, the source changes were complete, but that session could not access the Docker daemon (`permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`). At that point the containers had **not** been rebuilt, and no new live retailer searches were claimed. The subsequent rebuild, PostgreSQL tests and corrected 74-query browser audit are recorded in Section 7. Existing saved observations are preserved; corrected extraction is applied when a listing is fetched again.

After rebuilding with `./run.sh --detach`, repeat a representative subset and then the full audit if needed. Record time to first newly fetched offer separately from total lookup time, compare cold and warm navigation-cache runs, inspect confirmation badges and alternatives, and retain retailer errors/cooldowns. An unavailable requested SKU should still return no exact match. The original **3–8-second** estimate is an unverified target, not a measured outcome of these changes.

---

## 7. Full Verification — 1 December 2026

The updated code was rebuilt and deployed locally on port 8088. Backend module hashes and served frontend asset hashes match the tested source/build. The earlier Docker restriction is resolved. Product behavior was not modified during this verification run.

### Gates and results

| Check | Result |
|---|---|
| PostgreSQL backend suite | 390 passed against an isolated PostgreSQL database |
| Migrations | Applied to a fresh test database and repeated successfully |
| Frontend unit/component suite | 25 passed; one ComparePage act(...) test warning |
| TypeScript and production build | Passed |
| Existing desktop/mobile browser suite | 8 passed; retailer responses are explicitly mocked in this suite |
| Real saved-data detail/history/comparison | Passed on desktop and mobile, including removal and no horizontal overflow; no additional retailer lookups |
| Local deployment and production-mode configuration | Passed with a ten-source verification copy of the smoke script; fresh production catalog was empty |
| HTTP security probes | 15 passed on each of the local and isolated production-mode stacks |
| API boundary/rate-limit checks | 13 passed on the isolated production-mode stack |
| Runtime Python dependency consistency | Passed |
| Runtime Python advisory audit | No known vulnerabilities reported |
| Frontend dependency advisory audit | Failed: two high-severity package entries affecting react-router/react-router-dom |
| Backup recovery | Restored into a separate database: 480 products, 480 listings, 1,466 observations and 2 migration records |
| Live browser audit | 74/74 original queries attempted; 0 browser/HTTP errors; 0 browser runtime errors |
| Captured result checks | 555 result appearances and 555 offers checked; 0 constraint/label issues |

The production-mode test used a separate port, credentials and volume. Its containers were stopped after testing. The main application remains running on port 8088. The live database was not replaced or cleared. The private backup is `backups/before-full-verification-20261201.dump`; restore evidence is in `docs/full-verification-20261201/recovery.json`.

### Read-only cross-category checks

Checked 30 existing-catalog queries across phones, tablets, accessories and laptops: 13 returned matches; 6 raw name-rule alerts and 0 request errors. All 5/5 filter assertions passed, but only 3 had nonempty results. Empty-result filter passes are limited evidence; the isolated regression tests cover populated fixtures. These requests did not trigger retailer collection; identity assertions cover the default first page.

All six name alerts came from the historical checker requiring contiguous “ASUS TUF A15” and rejecting the legitimate “ASUS TUF Gaming A15” name. Offline review of the captured titles confirmed this test-rule error, with zero confirmed wrong-model/category/demo-label results. The raw failed output and the review are retained in `read-only-categories.json` and `read-only-categories-review.json`.

The original broader shopper script was terminated with exit 143 before saving its report. Its partial console output is not counted as a completed gate. The focused rerun saves every response; detail/history/comparison behavior was covered separately on desktop and mobile.

### Live output comparison

“Matches” below means direct matching configurations, including explicitly labeled **possible** matches. It does not mean fully verified exact identities or guaranteed in-stock products. The original baseline came from the earlier report; retailer content and retained observations can also change between runs.

| Query style | Queries | Baseline with matches | Current with matches | Current empty |
|---|---:|---:|---:|---:|
| broad | 1 | 1 | 1 | 0 |
| concise | 37 | 20 | 25 | 12 |
| full spec | 36 | 4 | 7 | 29 |

Of the captured result appearances, 555 were labeled possible and 0 were labeled fully verified exact. Checks cover stated constraints, badges, price validity, source URLs, pagination and alternative explanations. They are consistency checks on captured application data, not an independent verification of every retailer’s inventory.

### Timing

The browser received a catalog response containing a fresh listed price before the final lookup response in **29** searches. The first-fresh-price measurement requires an offer timestamp at or after the form submission; previously observed prices are excluded. Out-of-stock listed prices can still qualify as freshly observed. Timing is measured at browser API responses, not DOM paint.

| Measurement | Samples | Median | 95th percentile | Range |
|---|---:|---:|---:|---:|
| First fresh listed price | 30 | 23.97s | 31.00s | 7.93–48.88s |
| Final lookup response | 74 | 45.30s | 49.12s | 3.43–64.13s |

The proposed 3–8-second target is not established by these results. The 74 searches use 12-second pauses between submissions, respecting the public rate limit and retailer cooldowns. Long source budgets and unavailable retailer responses still affect completion time.

### Findings requiring follow-up

1. **Dependency audit:** npm flags React Router 7.18.4. The upstream [route-discovery advisory](https://github.com/advisories/GHSA-2rq8-3rm6-2w8f) concerns SSR/RSC modes; the [deserialization advisory](https://github.com/advisories/GHSA-qhgm-jj2j-75wj) concerns Framework mode. This application uses client-side BrowserRouter and static Nginx hosting, so these affected paths were not demonstrated here. The dependency gate nevertheless fails; upgrade to a compatible patched release and rerun frontend checks. npm reports 7.18.7 as available.
2. **Smoke-script maintenance:** `scripts/smoke_deployment.py` expects exactly four source IDs. The current config has ten, so the original smoke gate fails before completing. Its `--verify-comparisons` option also assumes a specific phone fixture catalog. The verification copy adjusts only the source assertion and passes ordinary deployment/empty-catalog checks. The original script was left unchanged.
3. **UI wording:** `frontend/src/SearchPage.tsx` says capacities are minimums for alternatives, but the new same-family fallback permits lower RAM/storage when there are no direct matches. The wording should explain this exception.
4. **Live coverage and speed:** 41/74 queries returned no direct matches; only 7/36 full-spec queries returned possible matches. Hukut and NeoStore imported no observations. Median first-fresh-price response was 23.97 seconds and median lookup completion was 45.30 seconds, missing the proposed 3–8-second target. Inspect remaining retailer coverage and source budgets while preserving the explicit CPU/GPU constraints.

### Retailer collection outcomes

Import counts are observations across searches, not unique products or direct query matches. Statuses describe the collector response; some responses can include partial imports.

| Retailer | Searches checked | Searches with imports | Imported observations | Status counts |
|---|---:|---:|---:|---|
| Hukut | 74 | 0 | 0 | unavailable: 74 |
| Maxell Computer | 74 | 36 | 124 | completed: 35, unavailable: 38, partial: 1 |
| ITTI | 74 | 24 | 59 | unavailable: 50, partial: 9, completed: 15 |
| Oliz Store | 74 | 4 | 42 | unavailable: 70, completed: 4 |
| Bigbyte IT World | 74 | 45 | 143 | completed: 15, partial: 30, unavailable: 29 |
| Mudita Store | 74 | 37 | 86 | partial: 36, completed: 1, unavailable: 37 |
| Nagmani | 74 | 23 | 81 | completed: 21, partial: 2, unavailable: 51 |
| NeoStore | 74 | 0 | 0 | unavailable: 74 |
| Megatech | 74 | 4 | 11 | unavailable: 70, partial: 1, completed: 3 |
| InfoTechs Nepal | 74 | 61 | 220 | completed: 50, partial: 11, unavailable: 13 |

### Per-query evidence

| # | Query | Baseline matches | Current matches | Alternatives | First fresh price (s) | Lookup (s) | Error |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 | asus tuf a15 ryzen 7 rtx 4060 | 0 | 1 | 8 | — | 64.13 | — |
| 2 | asus tuf a15 ryzen 7 rtx 4050 | 4 | 4 | 8 | — | 50.10 | — |
| 3 | asus tuf a15 ryzen 7 rtx 3050 | 9 | 10 | 8 | — | 3.43 | — |
| 4 | lenovo loq i5 rtx 4050 | 3 | 7 | 8 | 24.17 | 48.64 | — |
| 5 | lenovo loq ryzen 7 rtx 4050 | 2 | 6 | 8 | 25.29 | 42.16 | — |
| 6 | lenovo loq i7 rtx 4060 | 0 | 0 | 8 | — | 49.32 | — |
| 7 | acer nitro v 15 i5 rtx 4050 | 1 | 1 | 8 | 24.74 | 46.13 | — |
| 8 | acer nitro v 15 ryzen 7 rtx 3050 | 2 | 3 | 8 | 20.60 | 44.73 | — |
| 9 | hp victus 15 i5 rtx 4050 | 2 | 2 | 8 | 30.98 | 46.39 | — |
| 10 | hp victus 15 ryzen 5 rtx 2050 | 2 | 2 | 8 | 21.61 | 46.13 | — |
| 11 | msi cyborg 15 i5 rtx 2050 | 2 | 3 | 8 | 26.98 | 43.25 | — |
| 12 | apple macbook air m3 | 1 | 3 | 8 | 18.70 | 45.25 | — |
| 13 | laptop | 197 | 462 | 0 | 25.63 | 43.98 | — |
| 14 | Lenovo LOQ 15 i5-13450HX RTX 4050 16GB RAM 512GB SSD 15.6 inch 144Hz | 0 | 0 | 8 | — | 46.54 | — |
| 15 | Lenovo LOQ RTX 4050 16GB RAM 512GB SSD | 6 | 14 | 8 | 22.18 | 44.29 | — |
| 16 | ASUS TUF A15 FA507NU Ryzen 7 7735HS RTX 4050 16GB RAM 512GB SSD | 1 | 1 | 8 | 22.16 | 44.30 | — |
| 17 | Acer Nitro V 15 ANV15-51 i5-13420H RTX 4050 16GB RAM 512GB SSD 144Hz | 0 | 0 | 8 | — | 42.05 | — |
| 18 | Apple MacBook Air M3 16GB RAM 512GB SSD 13.6 inch | 0 | 0 | 8 | — | 45.06 | — |
| 19 | Apple MacBook Air M3 16GB RAM 512GB SSD | 1 | 1 | 8 | 28.15 | 41.71 | — |
| 20 | HP Victus 15 Ryzen 5 7535HS RTX 2050 16GB RAM 512GB SSD | 0 | 0 | 8 | — | 45.62 | — |
| 21 | Dell Inspiron 15 3520 i5-1235U 16GB RAM 512GB SSD 15.6 inch | 0 | 0 | 8 | — | 41.92 | — |
| 22 | MSI Cyborg 15 A13VF i7-13620H RTX 4060 16GB RAM 512GB SSD 144Hz | 0 | 0 | 8 | — | 47.71 | — |
| 23 | ASUS Zenbook 14 OLED Core Ultra 7 155H 16GB RAM 1TB SSD under NPR 200000 | 0 | 1 | 2 | 22.92 | 49.12 | — |
| 24 | Razer Blade 16 i9-14900HX RTX 4080 32GB RAM 2TB SSD 240Hz | 0 | 0 | 1 | — | 44.26 | — |
| 25 | asus tuf f15 i7 rtx 4060 | 1 | 1 | 8 | 24.80 | 47.41 | — |
| 26 | asus rog strix g16 i7 rtx 4060 | 1 | 1 | 8 | 48.88 | 48.88 | — |
| 27 | asus zephyrus g14 ryzen 9 rtx 4060 | 2 | 2 | 0 | 19.75 | 42.00 | — |
| 28 | asus vivobook 16x i5 rtx 3050 | 0 | 0 | 8 | — | 45.65 | — |
| 29 | asus proart p16 ryzen ai 9 rtx 4060 | 0 | 0 | 2 | — | 47.79 | — |
| 30 | lenovo legion 5 i7 rtx 4060 | 0 | 0 | 8 | — | 43.55 | — |
| 31 | lenovo legion pro 5 i9 rtx 4070 | 0 | 0 | 7 | — | 45.49 | — |
| 32 | lenovo ideapad slim 3 ryzen 5 | 4 | 5 | 8 | 20.16 | 44.04 | — |
| 33 | lenovo ideapad slim 5 core ultra 5 | 0 | 3 | 8 | 23.76 | 43.30 | — |
| 34 | lenovo yoga 7 core ultra 7 | 0 | 0 | 1 | — | 47.70 | — |
| 35 | lenovo thinkpad e14 core i5 | 0 | 0 | 6 | — | 44.47 | — |
| 36 | acer predator helios neo 16 i7 rtx 4060 | 1 | 2 | 8 | 27.29 | 47.10 | — |
| 37 | acer nitro v 16 i7 rtx 4050 | 2 | 2 | 8 | 23.16 | 47.17 | — |
| 38 | acer swift go 14 core ultra 5 | 1 | 3 | 8 | 31.00 | 43.26 | — |
| 39 | acer aspire 5 i5 rtx 2050 | 0 | 1 | 8 | 27.76 | 41.62 | — |
| 40 | hp omen 16 i7 rtx 4060 | 0 | 0 | 8 | — | 46.07 | — |
| 41 | hp victus 16 ryzen 7 rtx 4060 | 1 | 1 | 8 | 28.22 | 47.07 | — |
| 42 | hp omnibook x 14 core ultra 7 | 0 | 1 | 8 | 19.15 | 46.90 | — |
| 43 | hp envy x360 14 core ultra 7 | 0 | 0 | 0 | — | 45.50 | — |
| 44 | dell g15 i7 rtx 4060 | 0 | 0 | 8 | — | 45.42 | — |
| 45 | dell xps 13 core ultra 7 | 0 | 3 | 8 | 16.27 | 46.95 | — |
| 46 | dell alienware 16 core i7 rtx 4060 | 0 | 0 | 8 | — | 42.99 | — |
| 47 | msi katana 15 i7 rtx 4060 | 1 | 1 | 8 | 29.43 | 46.42 | — |
| 48 | msi thin 15 i5 rtx 3050 | 0 | 0 | 8 | — | 46.50 | — |
| 49 | apple macbook pro 14 m4 | 1 | 4 | 8 | 23.63 | 45.14 | — |
| 50 | Lenovo LOQ 15IRX9 i7-13650HX RTX 4060 16GB RAM 512GB SSD 15.6 inch 144Hz | 0 | 0 | 8 | — | 43.29 | — |
| 51 | Lenovo LOQ 15 Ryzen 7 8845HS RTX 4060 16GB RAM 512GB SSD 15.6 inch 144Hz | 0 | 0 | 8 | — | 46.16 | — |
| 52 | Lenovo Legion 5i 16 i7-14650HX RTX 4060 16GB RAM 1TB SSD 16 inch 165Hz | 0 | 0 | 8 | — | 42.12 | — |
| 53 | Lenovo IdeaPad Gaming 3 15 Ryzen 5 6600H RTX 3050 16GB RAM 512GB SSD 15.6 inch 120Hz | 0 | 0 | 8 | — | 46.80 | — |
| 54 | Lenovo ThinkPad T14 Core Ultra 7 155U 16GB RAM 512GB SSD 14 inch | 0 | 0 | 8 | — | 45.28 | — |
| 55 | ASUS TUF A16 Ryzen 7 7735HS RTX 4050 16GB RAM 512GB SSD 16 inch 165Hz | 0 | 0 | 8 | — | 45.96 | — |
| 56 | ASUS TUF F15 i7-13620H RTX 4060 16GB RAM 512GB SSD 15.6 inch 144Hz | 0 | 0 | 8 | — | 43.70 | — |
| 57 | ASUS ROG Strix G16 i7-13650HX RTX 4060 16GB RAM 1TB SSD 16 inch 165Hz | 0 | 0 | 8 | — | 44.26 | — |
| 58 | ASUS Zephyrus G16 Core Ultra 9 185H RTX 4070 32GB RAM 1TB SSD 16 inch 240Hz | 0 | 0 | 3 | — | 46.61 | — |
| 59 | ASUS Vivobook S 14 OLED Core Ultra 5 125H 16GB RAM 512GB SSD 14 inch 120Hz | 0 | 0 | 8 | — | 47.14 | — |
| 60 | Acer Nitro 5 i5-12500H RTX 3050 16GB RAM 512GB SSD 15.6 inch 144Hz | 0 | 0 | 8 | — | 45.88 | — |
| 61 | Acer Nitro V 16 Ryzen 7 8845HS RTX 4060 16GB RAM 512GB SSD 16 inch 165Hz | 0 | 1 | 8 | 21.59 | 45.87 | — |
| 62 | Acer Predator Helios 16 i9-14900HX RTX 4080 32GB RAM 1TB SSD 16 inch 240Hz | 0 | 0 | 2 | — | 42.79 | — |
| 63 | Acer Swift Go 14 Core Ultra 7 155H 16GB RAM 1TB SSD 14 inch 90Hz | 0 | 1 | 8 | 30.35 | 46.11 | — |
| 64 | HP Victus 16 Ryzen 7 7840HS RTX 4050 16GB RAM 512GB SSD 16.1 inch 144Hz | 0 | 0 | 8 | — | 45.31 | — |
| 65 | HP Omen Transcend 14 Core Ultra 7 155H RTX 4060 16GB RAM 1TB SSD 14 inch 120Hz | 0 | 0 | 8 | — | 45.02 | — |
| 66 | HP Spectre x360 14 Core Ultra 7 155H 16GB RAM 1TB SSD 14 inch 120Hz | 0 | 0 | 8 | — | 43.33 | — |
| 67 | Dell Inspiron 14 Plus 7440 Core Ultra 7 155H 16GB RAM 1TB SSD 14 inch | 2 | 2 | 8 | 7.93 | 45.35 | — |
| 68 | Dell XPS 14 Core Ultra 7 155H RTX 4050 16GB RAM 1TB SSD 14.5 inch 120Hz | 0 | 0 | 8 | — | 43.68 | — |
| 69 | Dell Latitude 5440 i5-1335U 16GB RAM 512GB SSD 14 inch | 0 | 0 | 8 | — | 44.09 | — |
| 70 | MSI Stealth 16 Core Ultra 9 185H RTX 4070 32GB RAM 1TB SSD 16 inch 240Hz | 0 | 0 | 2 | — | 43.72 | — |
| 71 | MSI Modern 14 i5-1335U 16GB RAM 512GB SSD 14 inch | 0 | 0 | 8 | — | 44.07 | — |
| 72 | Apple MacBook Air 15 M4 16GB RAM 512GB SSD 15.3 inch | 0 | 0 | 8 | — | 43.92 | — |
| 73 | Apple MacBook Pro 16 M4 Pro 24GB RAM 512GB SSD 16.2 inch 120Hz | 0 | 0 | 8 | — | 43.07 | — |
| 74 | Gigabyte Aorus 16X i7-14650HX RTX 4060 16GB RAM 1TB SSD 16 inch 165Hz | 0 | 0 | 8 | — | 43.43 | — |

### Evidence files

- `docs/full-verification-20261201/summary.json`: aggregate results and findings.
- `docs/full-verification-20261201/live-74/browser-live.json`: raw per-query responses, progressive timing and all paginated matches.
- Browser captures are identified by each row’s `screenshot` field. Four corrected-query captures are in `live-corrections`; their original invalid-query captures remain in `live-74`.
- `docs/full-verification-20261201/live-integrity.json`: automated result/offer consistency checks.
- Logs, dependency audits, security responses, container isolation, source hashes and restoration counts are stored in the same verification folder.

Four Markdown cross-reference labels (#01, #02, #13 and #17) were initially extracted instead of their full queries. The four actual specification queries were rerun in Chromium after the initial pass. The consolidated 74-query results exclude the invalid attempts and preserve both raw passes plus correction provenance. This is a sequential warm-catalog audit, not 74 isolated cold starts.

The first harness attempt used page_size=100 and received HTTP 422 because the API limit is 48. That attempt is preserved separately under `harness-pagination-attempt`; the complete corrected audit uses 48. A missing PostgreSQL driver in the local test environment was installed at the deployed version before the successful PostgreSQL run. These harness/environment issues are separated from application failures.

No public TLS deployment, external penetration test, sustained production load test or independent inventory verification is claimed.

---

## 8. Parallel Retailer Search Follow-up — 1 December 2026

DealPal already checked ten retailers concurrently. The new change prioritizes up to three known compatible product URLs per retailer, fetches their current pages, and publishes each validated listing immediately while the remaining checks continue. Slow interactive source budgets are now 20 seconds; Hukut and NeoStore retain their 10-second limits. The database session remains on one consumer thread, and streamed listings are not ingested twice.

Five product queries were tested before and after, with all ten retailers checked concurrently for each product. All **50 updated retailer checks** have fresh job records, with **ten overlapping workers in every query**. The complete **395-test PostgreSQL suite passed**; the five real Chromium searches had no browser or HTTP errors.

Median first-fresh-price response improved from **23.62s to 9.34s**. Median full lookup improved from **45.26s to 18.90s**. Matching configuration counts were unchanged for all five queries. Fresh matching-retailer coverage was unchanged for four and increased from four to five retailers for Lenovo LOQ.

Shorter budgets and prioritized URLs can reduce discovery breadth, particularly for new or unavailable products. These measurements use the retained catalog and changing live retailers; they do not establish a general 3–8-second guarantee. Hukut, NeoStore and Megatech supplied no listings for these five queries.

See the [complete five-product report and ten-retailer matrix](../docs/parallel-search-20261201/README.md), [concurrency timeline](../docs/parallel-search-20261201/retailer-timeline.svg), and [raw measurements](../docs/parallel-search-20261201/summary.json).
