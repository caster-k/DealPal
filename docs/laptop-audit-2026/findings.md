# Review of real search results

These findings come from the captured app responses and screenshots, not assumptions about worldwide availability. This was a model-name search audit; specification ranges in the supplied list were not sent as exact filters.

## Confirmed issues

1. **Wrong model matched from words in specification text.** Search 16, `HP OmniBook Ultra Flip 14`, returns an **HP OmniBook X Flip 14-fm0023dx**. The requested word `Ultra` occurs in `Intel Core Ultra 7`, rather than the laptop's model name. This is not an exact model match.
2. **Laptop classified as an accessory.** The HP laptop in searches 16 and 17 has `category: accessory` and `accessory_type: keyboard`. Its title contains “Backlit Keyboard.” The app needs to distinguish a laptop's features from the product being sold.
3. **Duplicate results from query parameters.** Search 17, `HP OmniBook X 14`, returns two cards for the same title, retailer and NPR 142,000 price. One source URL is the product URL; the other adds `?q=HP+OmniBook+X+14`. They have separate product IDs. Canonicalization needs to remove search parameters without discarding meaningful variant identity.
4. **Missing structured processor data.** The Dell XPS 13, Dell Alienware 16 and HP OmniBook titles name Intel processors, but their structured `processor` fields are null. RAM/storage extraction works for these listings. Exact processor filtering and comparisons cannot be trusted until this gap is addressed.
5. **Limited retailer coverage.** Empty results and collector errors must not be interpreted as absence of stock. Across all 50 queries, Hukut, ITTI and Oliz imported no products; Maxell supplied the six priced responses. [The 200 retailer job records](retailer-diagnostics.json) show repeated `ValueError` import failures, including every discovered Maxell `?q=` search page and Oliz MacBook product URLs. An Acer Nitro V16 page was discovered but rejected with `ValidationError`. The logs do not retain the specific validation reason, so it needs a separate diagnosis. No access restrictions or robots rules were bypassed.
6. **Abbreviated specifications are lost.** Search 34 returns a Cyborg title containing `i5 12450H`, `16GB` and `512SSD`, but its structured processor, RAM and storage fields are null. Another more explicit Cyborg listing is parsed correctly. Parsing depends too heavily on title formatting.

## Configuration differences from the supplied list

| Search | Observed listing | Difference / limitation |
|---|---|---|
| 6: ASUS Zenbook 14 OLED | Maxell, NPR 164,000, Ryzen 7 8840HS, 16GB RAM, 512GB SSD, listed in stock | Model-name match, but AMD rather than the supplied Intel Core Ultra range. |
| 11: Dell XPS 13 | Maxell, NPR 147,000, Core Ultra 7 355 in title, 8GB RAM, 512GB SSD, listed in stock | Model-name match, but RAM below the supplied 16–32GB range. |
| 15: Dell Alienware 16 | Maxell, NPR 178,000, Core 7 240H in title, RTX 5050, 32GB RAM, 1TB SSD | Listed out of stock; Core 7 is not the supplied Core Ultra processor range. |
| 16: HP OmniBook Ultra Flip 14 | Maxell, NPR 142,000, **X Flip** 14, Core Ultra 7, 16GB RAM, 1TB SSD | Wrong model; out of stock; incorrectly classified as accessory. |
| 17: HP OmniBook X 14 | Same X Flip listing, displayed twice | Intel convertible rather than the supplied Snapdragon configuration; out of stock. |
| 34: MSI Cyborg 15 | Maxell, NPR 100,000 and 109,000; Core i5-12450H / RTX 2050 in titles | Model-name matches, but older i5 rather than the supplied i7/Ryzen range. Both out of stock; abbreviated listing loses key structured specs. |

Prices are retailer observations at test time, not purchase recommendations. A priced result alone is not a passed exact-configuration test.

## Final assessment

All 50 shopper submissions completed with HTTP 200 for both lookup and result requests. There were no browser JavaScript errors and no homepage API requests. Nevertheless, only six queries returned prices, only two had listed in-stock offers, and the HP results include incorrect model/configuration matches. These results do not establish production-ready laptop coverage.

The initial local catalog was empty. Products collected by these explicitly requested test searches are retained locally; no production data was queried or changed. Application code was not modified during this verification.
