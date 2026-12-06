# Full laptop configuration searches — 23 November 2026

The previous retailer coverage checks used model names, not the ten full
configuration queries reported here. Those full queries exposed a shared
interpretation failure.

## Cause and fix

All ten inputs left CPU terms such as `core`, `i7`, `ryzen`, and `7` in the
required **model-title** tokens, with `processor: null`. Model-title matching
intentionally excludes CPU specifications, so valid products failed that gate.
The before-state is preserved in [interpretation-before.json](interpretation-before.json).
ROG Strix and MSI Katana also lacked laptop classification.

The interpreter now recognizes CPU tiers (`Core i5/i7/i9`, `Ryzen 7`) as processor
requirements. A tier accepts its explicitly identified CPU models; an exact CPU
model still requires that model. Unknown CPUs, different tiers and Core Ultra/
Ryzen AI substitutions do not satisfy these requests. RAM, storage and GPU
requirements remain in force.

Retailer discovery now submits the laptop model identity to the site's own
search form. Full configuration constraints are applied to the collected
product and the catalog results. This avoids asking literal retailer search
forms to match a whole comma-separated sentence, and prevents RAM/CPU words
from ranking unrelated products above the requested laptop.

The LOQ check revealed a second case: a listing named `Lenovo LOQ - AX9E` gives
the requested CPU/RAM/storage/GPU and a 15.6-inch screen, but omits `15` from
its family name. LOQ/Victus size labels can now be satisfied by explicit display
evidence in the same family. Unknown or different screen sizes still fail.
`LOQ 2025` no longer becomes the fictitious family `LOQ 20`.

When no full configuration is verified, the UI offers an explicit button to
search the same model without specifications. It never automatically submits
that broader query or presents another configuration as a direct match.

## Verification

**310 backend tests and 18 frontend tests passed.** The local container build
passed, including TypeScript/Vite, and the rebuilt services were healthy.
All ten browser submissions returned HTTP 200 for lookup and catalog refresh,
with zero browser JavaScript errors. This is application verification, not a
claim that every requested configuration was found.

| Full configuration from the user's list | Direct listings verified in the audit |
| --- | --- |
| ASUS ROG Strix G16 | 0 |
| Acer Predator Helios Neo 16 | 0 |
| Lenovo LOQ 15 | 1 — Nagmani, NPR 245,900; stock unknown |
| HP Victus 16 | 0 |
| Dell Alienware m16 | 0 |
| MSI Katana 15 | 0 |
| ASUS TUF Gaming A15 | 2 — Maxell, NPR 140,000 / 143,000; both out of stock |
| Acer Nitro V 15 | 0 |
| Lenovo Legion 5 | 0 |
| MSI Cyborg 15 | 0 |

The ten-query run used the CPU/discovery fix. LOQ initially remained empty and
was then rerun after the display-evidence fix; its final uncached check found
the matching listing at Nagmani. The other rows retain their original audit
observations. Neither unknown stock nor an out-of-stock price means the item is
available to buy. Zero rows mean no verified exact offer in the accessible,
supported pages checked; they are not claims of market-wide unavailability.

See the [combined results and offer facts](results.json),
[final LOQ browser check](loq-recheck/browser-live.json),
[LOQ screenshot](loq-recheck/search-1.png),
[original ten-query job diagnostics](retailer-diagnostics.json), and
[before/after interpretation](interpretation-after.json).

- Ten reported query regressions exercise correct CPU models, wrong CPUs,
  missing CPU/GPU facts, RAM/storage mismatches, category and discovery forms.
- An API/collector regression submits the full LOQ query, verifies the shortened
  retailer request, imports a matching offer and rejects the wrong CPU tier.
- CPU generation distinctions and display-size evidence have negative cases.
- A frontend regression verifies that only a shopper click starts the broader
  model lookup.
- [Queries](queries.json) and [browser evidence](browser/browser-live.json)
  retain all ten exact inputs and real retailer outcomes, including empty ones.

The live-check script's existing `passed` field requires a recent direct price
for **every** submitted query. Empty configurations legitimately fail that
coverage gate; HTTP success or passing offline tests do not establish retailer
inventory. The bounded collector can also miss listings due to access rules,
unsupported formats and timing budgets. No unavailable configuration is filled
with guessed specifications or prices.

The changes were built and run locally through `./run.sh --detach`. No catalog
reset, fixture import, scheduled collection or production deployment occurred.
