# DealPal: 50-laptop live search audit

Started: 2026-11-16T16:34:03.725Z. Completed: 2026-11-16T16:57:45.742Z.

Local deployment started with `./run.sh`; browser target `http://127.0.0.1:8088`. Production deployment was not started, restarted or queried for this audit.

Sequential real Chromium shopper form submissions through local run.sh deployment; no mocks. 12-second pauses between searches. Retailer robots/cooldowns enforced by unchanged app.

50 model-name searches. User-provided specification ranges are not asserted as facts or submitted as exact filters. First result page and visible cards captured; empty results do not prove market unavailability.

Initial catalog: 0 products. Homepage API requests: 0. Browser JavaScript errors: 0.

## Observed coverage

- Attempted: 50/50.
- Searches with results: 6.
- Searches with real NPR prices in returned results: 6.
- Searches with at least one listed in-stock NPR offer: 2.
- Empty results: 44.
- HTTP/test errors: 0.
- Median search time: 17.8 seconds (excludes the deliberate 12-second pause).

An HTTP 200 or completed lookup is not proof of product coverage. Returned products require model/configuration review; missing results do not establish that retailers lack stock. Live searches may persist observed products in the local catalog; this audit does not reset any data.

See [reviewed findings](findings.md) for wrong-model matches, duplicate listings, classification bugs and differences from the requested specifications. Visible-card counts include separately labelled alternatives, when present.

## Retailer collector outcomes

| Retailer | Completed | Partial | Unavailable | Cooldown | Imported observations |
|---|---:|---:|---:|---:|---:|
| Hukut | 0 | 0 | 50 | 0 | 0 |
| Maxell Computer | 0 | 6 | 44 | 0 | 8 |
| ITTI | 0 | 0 | 50 | 0 | 0 |
| Oliz Store | 0 | 0 | 50 | 0 | 0 |

## All searches

Prices cover the first result page only; stock and exact configuration need review. Full responses include specifications and retailer URLs in [browser-live.json](browser-live.json).

| # | Query | Results | Visible cards | Price range | Seconds | Evidence |
|---:|---|---:|---:|---|---:|---|
| 1 | MacBook Air 13 M5 | 0 | 0 | — | 17.4 | [Screenshot](search-01.png) |
| 2 | MacBook Air 15 M5 | 0 | 0 | — | 16.8 | [Screenshot](search-02.png) |
| 3 | MacBook Pro 14 M5 | 0 | 0 | — | 17.8 | [Screenshot](search-03.png) |
| 4 | MacBook Pro 14 M5 Pro | 0 | 0 | — | 17.8 | [Screenshot](search-04.png) |
| 5 | MacBook Pro 16 M5 Max | 0 | 0 | — | 17.8 | [Screenshot](search-05.png) |
| 6 | ASUS Zenbook 14 OLED | 1 | 1 | NPR 164,000–164,000 | 17.7 | [Screenshot](search-06.png) |
| 7 | ASUS Zenbook S 14 | 0 | 0 | — | 17.9 | [Screenshot](search-07.png) |
| 8 | ASUS Vivobook S 14 OLED | 0 | 0 | — | 17.9 | [Screenshot](search-08.png) |
| 9 | ASUS ProArt P16 | 0 | 0 | — | 17.6 | [Screenshot](search-09.png) |
| 10 | ASUS ROG Zephyrus G14 | 0 | 0 | — | 17.8 | [Screenshot](search-10.png) |
| 11 | Dell XPS 13 | 1 | 2 | NPR 147,000–147,000 | 17.6 | [Screenshot](search-11.png) |
| 12 | Dell XPS 14 | 0 | 0 | — | 17.9 | [Screenshot](search-12.png) |
| 13 | Dell XPS 16 | 0 | 0 | — | 17.9 | [Screenshot](search-13.png) |
| 14 | Dell Inspiron 14 Plus | 0 | 0 | — | 17.5 | [Screenshot](search-14.png) |
| 15 | Dell Alienware 16 | 1 | 2 | NPR 178,000–178,000 | 17.6 | [Screenshot](search-15.png) |
| 16 | HP OmniBook Ultra Flip 14 | 1 | 1 | NPR 142,000–142,000 | 17.9 | [Screenshot](search-16.png) |
| 17 | HP OmniBook X 14 | 2 | 2 | NPR 142,000–142,000 | 15.7 | [Screenshot](search-17.png) |
| 18 | HP Spectre x360 14 | 0 | 0 | — | 5.8 | [Screenshot](search-18.png) |
| 19 | HP Envy 16 | 0 | 0 | — | 6.0 | [Screenshot](search-19.png) |
| 20 | HP Omen 16 | 0 | 0 | — | 5.8 | [Screenshot](search-20.png) |
| 21 | Lenovo Yoga Slim 7i | 0 | 0 | — | 18.0 | [Screenshot](search-21.png) |
| 22 | Lenovo Yoga Pro 9i | 0 | 0 | — | 17.8 | [Screenshot](search-22.png) |
| 23 | Lenovo ThinkPad X1 Carbon | 0 | 0 | — | 17.8 | [Screenshot](search-23.png) |
| 24 | Lenovo ThinkPad T14 | 0 | 0 | — | 17.8 | [Screenshot](search-24.png) |
| 25 | Lenovo Legion Pro 7i | 0 | 0 | — | 17.7 | [Screenshot](search-25.png) |
| 26 | Acer Swift Go 14 | 0 | 0 | — | 17.6 | [Screenshot](search-26.png) |
| 27 | Acer Swift 16 AI | 0 | 0 | — | 18.0 | [Screenshot](search-27.png) |
| 28 | Acer Aspire 16 AI | 0 | 0 | — | 17.6 | [Screenshot](search-28.png) |
| 29 | Acer Nitro V 16 | 0 | 0 | — | 17.6 | [Screenshot](search-29.png) |
| 30 | Acer Predator Helios Neo 16 | 0 | 0 | — | 18.0 | [Screenshot](search-30.png) |
| 31 | MSI Prestige 14 AI Evo | 0 | 0 | — | 17.9 | [Screenshot](search-31.png) |
| 32 | MSI Stealth 16 AI Studio | 0 | 0 | — | 17.9 | [Screenshot](search-32.png) |
| 33 | MSI Raider 18 HX | 0 | 0 | — | 17.9 | [Screenshot](search-33.png) |
| 34 | MSI Cyborg 15 | 2 | 2 | NPR 100,000–109,000 | 17.5 | [Screenshot](search-34.png) |
| 35 | MSI Vector 16 HX | 0 | 0 | — | 18.0 | [Screenshot](search-35.png) |
| 36 | Samsung Galaxy Book6 Ultra | 0 | 0 | — | 18.0 | [Screenshot](search-36.png) |
| 37 | Samsung Galaxy Book6 Pro | 0 | 0 | — | 17.8 | [Screenshot](search-37.png) |
| 38 | Microsoft Surface Laptop | 0 | 0 | — | 17.7 | [Screenshot](search-38.png) |
| 39 | Microsoft Surface Pro | 0 | 0 | — | 17.9 | [Screenshot](search-39.png) |
| 40 | Framework Laptop 13 | 0 | 0 | — | 17.9 | [Screenshot](search-40.png) |
| 41 | Framework Laptop 16 | 0 | 0 | — | 17.9 | [Screenshot](search-41.png) |
| 42 | Razer Blade 14 | 0 | 0 | — | 5.8 | [Screenshot](search-42.png) |
| 43 | Razer Blade 16 | 0 | 0 | — | 10.7 | [Screenshot](search-43.png) |
| 44 | LG Gram Pro 16 | 0 | 0 | — | 17.8 | [Screenshot](search-44.png) |
| 45 | Huawei MateBook X Pro | 0 | 0 | — | 17.9 | [Screenshot](search-45.png) |
| 46 | Microsoft Surface Laptop Studio 2 | 0 | 0 | — | 18.1 | [Screenshot](search-46.png) |
| 47 | Gigabyte Aero 16 OLED | 0 | 0 | — | 18.0 | [Screenshot](search-47.png) |
| 48 | Gigabyte Aorus Master 16 | 0 | 0 | — | 17.9 | [Screenshot](search-48.png) |
| 49 | Microsoft Surface Laptop Go | 0 | 0 | — | 17.9 | [Screenshot](search-49.png) |
| 50 | Apple MacBook Neo | 0 | 0 | — | 18.1 | [Screenshot](search-50.png) |

## Returned prices and specifications

### 6. ASUS Zenbook 14 OLED

ASUS ZenBook 14 OLED UM3406H [AI-Integrated] (AMD Ryzen 7 8840HS Processor | AMD Radeon Graphics | 16GB RAM | 512GB SSD | 14-inch (2880 x 1800) OLED Display | 2 Years ASUS Authorized Warranty)

Structured specs: processor: RYZEN 7 8840HS; ram_gb: 16; storage_gb: 512.

- [Maxell Computer](https://www.maxell.com.np/product/asus-zenbook-14-oled-um3406h-ai-integrated-amd-ryzen-7-8840hs-processor-amd-radeon-graphics-16gb-ram-512gb-ssd-14-inch-2880-x-1800-oled-display-2-years-asus-authorized-warranty): NPR 164000; in_stock; quality: incomplete.

### 11. Dell XPS 13

Dell XPS 13 DX13260 Core Ultra 7 355 – 8GB RAM, 512GB SSD

Structured specs: ram_gb: 8; storage_gb: 512.

- [Maxell Computer](https://www.maxell.com.np/product/dell-xps-13-dx13260-core-ultra-7-355-8gb-ram-512gb-ssd): NPR 147000; in_stock; quality: incomplete.

### 15. Dell Alienware 16

Dell Alienware 16 Aurora (Intel Core 7 240H Processor | RTX 5050 8GB Graphics | 32GB RAM | 1TB SSD | 16″ WQXGA, 120Hz Display)

Structured specs: gpu: RTX 5050; ram_gb: 32; storage_gb: 1024; refresh_hz: 120.

- [Maxell Computer](https://www.maxell.com.np/product/dell-alienware-16-aurora-intel-core-7-240h-processor-rtx-5050-8gb-graphics-32gb-ram-1tb-ssd-16-wqxga-120hz-display): NPR 178000; out_of_stock; quality: incomplete.

### 16. HP OmniBook Ultra Flip 14

2025's HP OmniBook X Flip 14-fm0023dx (15th Gen Intel Core Ultra 7 256V Series 2 Processor | Intel Arc Graphics | 16GB RAM | 1TB SSD | 14" 2K (1920 x 1200) Multi-Touch IPS Display | Backlit Keyboard | Wi-Fi 6E & BT5.3 | 1 Year Warranty)

Structured specs: ram_gb: 16; storage_gb: 1024; display_inches: 14.

- [Maxell Computer](https://www.maxell.com.np/product/2025s-hp-omnibook-x-flip-14-fm0023dx-15th-gen-intel-core-ultra-7-256v-series-2-processor-intel-arc-graphics-16gb-ram-1tb-ssd-14-2k-1920-x-1200-multi-touch-ips-display-backlit-keyboard-wi-fi-6e-bt53-1-year-warranty): NPR 142000; out_of_stock; quality: incomplete.

### 17. HP OmniBook X 14

2025's HP OmniBook X Flip 14-fm0023dx (15th Gen Intel Core Ultra 7 256V Series 2 Processor | Intel Arc Graphics | 16GB RAM | 1TB SSD | 14" 2K (1920 x 1200) Multi-Touch IPS Display | Backlit Keyboard | Wi-Fi 6E & BT5.3 | 1 Year Warranty)

Structured specs: ram_gb: 16; storage_gb: 1024; display_inches: 14.

- [Maxell Computer](https://www.maxell.com.np/product/2025s-hp-omnibook-x-flip-14-fm0023dx-15th-gen-intel-core-ultra-7-256v-series-2-processor-intel-arc-graphics-16gb-ram-1tb-ssd-14-2k-1920-x-1200-multi-touch-ips-display-backlit-keyboard-wi-fi-6e-bt53-1-year-warranty): NPR 142000; out_of_stock; quality: incomplete.

2025's HP OmniBook X Flip 14-fm0023dx (15th Gen Intel Core Ultra 7 256V Series 2 Processor | Intel Arc Graphics | 16GB RAM | 1TB SSD | 14" 2K (1920 x 1200) Multi-Touch IPS Display | Backlit Keyboard | Wi-Fi 6E & BT5.3 | 1 Year Warranty)

Structured specs: ram_gb: 16; storage_gb: 1024; display_inches: 14.

- [Maxell Computer](https://www.maxell.com.np/product/2025s-hp-omnibook-x-flip-14-fm0023dx-15th-gen-intel-core-ultra-7-256v-series-2-processor-intel-arc-graphics-16gb-ram-1tb-ssd-14-2k-1920-x-1200-multi-touch-ips-display-backlit-keyboard-wi-fi-6e-bt53-1-year-warranty?q=HP+OmniBook+X+14): NPR 142000; out_of_stock; quality: incomplete.

### 34. MSI Cyborg 15

MSI Cyborg 15 A12UCX (12th Gen i5-12450H Processor | 16GB DDR5 RAM | 512GB SSD | NVIDIA GeForce RTX 2050 4GB Graphics Card | 15.6-inch FHD IPS 144Hz Display | 2 Year Warranty)

Structured specs: processor: I5-12450H; gpu: RTX 2050; ram_gb: 16; storage_gb: 512; refresh_hz: 144.

- [Maxell Computer](https://www.maxell.com.np/product/msi-cyborg-15-a12ucx-12th-gen-i5-12450h-processor-16gb-ddr5-ram-512gb-ssd-nvidia-geforce-rtx-2050-4gb-graphics-card-156-inch-fhd-ips-144hz-display-2-year-warranty): NPR 100000; out_of_stock; quality: incomplete.

MSI Cyborg 15 i5 12450H 12Gen 16GB 512SSD 15.6″ FHD 144Hz RTX 2050

Structured specs: gpu: RTX 2050; refresh_hz: 144.

- [Maxell Computer](https://www.maxell.com.np/product/msi-cyborg-15-i5-12450h-12gen-16gb-512ssd-156-fhd-144hz-rtx-2050): NPR 109000; out_of_stock; quality: incomplete.


## Reproduce

From the project folder:

```sh
./run.sh
cd frontend
DEALPAL_BASE_URL=http://127.0.0.1:8088 node scripts/laptop-audit.mjs
cd ..
python3 scripts/audit/summarize_laptops.py
```

This performs real, paced retailer lookups only when explicitly invoked. Existing robots rules, access restrictions and lookup limits remain enforced. No product code was changed for this test.
