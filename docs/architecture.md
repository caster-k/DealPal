# Architecture

Fresh deployment: PostgreSQL schema plus ten configured retailer seeds; no catalog rows.
Home visits and startup do not contact retailers.

```mermaid
flowchart LR
  Submit[Shopper submits query] --> Lookup[POST search/live]
  Lookup --> Guard[Validation / per-domain reservations / cooldowns]
  Guard --> Robots[Robots policy per seed]
  Robots --> Discover[Permitted search forms and related links]
  Discover --> Extract[Product extraction and query matching]
  Extract --> DB[(PostgreSQL observations)]
  Lookup --> Status[Per-source status]
  Browser[Results / filters / sort] --> Read[GET products/search]
  Read --> DB
  Read --> Cards[Prices / brief specs / source links]
```

`live_search.py` coordinates up to the configured number of network workers (ten by default). Each receives one seed and
the query; database ingestion stays on the request thread. Domains are reserved
independently, so a busy retailer does not prevent another retailer from running.
A short ingestion lock protects shared product identities across requests; it
never covers HTTP work. Retailer workers send each validated listing through an
in-process event queue to the request's database thread. Each page is committed
while its retailer continues fetching; the final job does not ingest it twice.
Verified pages remain recorded if a later page fails. `scrapers.py` discovers
bounded query-relevant pages and extracts data. `robots.py` gates every content URL. `oliz.py` handles the verified public
HTML-embedded collection/product contract without executing JavaScript or calling
private endpoints.
`retailer_transport.py` connects to a validated public IP while preserving hostname
TLS verification, closing the DNS validation/re-resolution gap.

`understanding.py` interprets queries and classifies configurations; `catalog.py`
handles read-only filtering, ranking and presentation; `ingestion.py` persists
products, listings and observations. Unknown specifications stay unknown.
Generic electronics can use a short description without claiming exact identity.

The frontend reads observed results immediately and polls the catalog every 1.5
seconds while its submitted lookup remains pending. Verified prices become visible
after each page commit, before that retailer or slower retailers finish. Polling stops on completion,
failure or navigation; obsolete responses cannot replace the current search.
Filter/sort changes only repeat the read request. Pending identical POSTs are
shared to prevent duplicate requests during React StrictMode effects. Obsolete
responses are ignored; an already submitted server lookup may finish after navigation.

The collector caches validated robots policies for 30 minutes (64 entries) and
navigation HTML for five minutes (16 responses, each capped at 2 MB). Search URL
keys include the normalized discovery query and source profile; full requirements
still rank product links and filter results. Cached pages are discovery inputs,
never newly timestamped offers. Expired robots policies must be fetched again;
failed policies never authorize access. Default request spacing is 0.75 seconds,
with larger Crawl-delay, Request-rate and Retry-After values preserved. Product
pages remain fresh HTTP reads. Specific laptop lookups can stop after three
priced, compatible configurations with known requested primary attributes; broad
queries retain the normal page limit. Hukut and NeoStore have ten-second budgets.
Other interactive sources have twenty-second collection budgets. Each HTTP timeout
is also limited by the remaining budget, although DNS, parsing and response handling
can add overhead to the measured completion time.

For a named product, a bounded scan of up to 1,000 real listing records selects at
most three compatible product URLs per retailer before navigation. These URLs are
hints: current pages must pass HTTPS/host validation, robots checks, parsing and
query matching again. Stored prices are never copied into a fresh observation.
Normal discovery still follows when the existing completion threshold is not met.
This makes repeat product searches quicker, with a tradeoff of fewer discovery
pages within the unchanged eight-page limit and shorter interactive time budget.

The database retains requested observations, with freshness timestamps. There is
no background queue, prewarming or scheduled collection. Query cache and retailer
cooldowns are bounded/process-local: run one API worker and replica. Database data
survives restarts; caches do not. The explicit reset CLI clears observations and
catalog rows while preserving schema and source configuration.

PostgreSQL is the production database. SQLite is used only in isolated tests.
Migrations are a separate startup service and contain no sample imports. Test
fixtures are excluded from Docker runtime images. Historical offline importer
modules remain for regression tools; deployment does not invoke them.
