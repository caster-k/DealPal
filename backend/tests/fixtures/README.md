# Test fixtures only

The HTML files and `manifest.json` are synthetic products/offers used for deterministic
regression tests. Familiar model names exercise parsing; these are not verified
manufacturer configurations. `demo-a.invalid` and `demo-b.invalid` are deliberately
non-purchasable domains. Fixed observation times must not be refreshed by replay.

`retailer_snapshots.json` is a separate historical research fixture moved from
`backend/data/`. Its records contain source links, recorded times and evidence notes;
they are cached observations, not fresh collector results. Historical audit scripts
may explicitly replay it into isolated test databases.

None of these fixtures is copied into the Docker application image or imported by
startup. New deployments have zero products. Do not import them into production.
