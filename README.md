# DealPal

Electronic price comparison for Nepal, built with React/TypeScript, FastAPI and PostgreSQL.

**The application starts empty, with ten retailer seeds configured.** It does
not import sample prices, preload products, run scheduled crawls or contact retailers
when the homepage opens. After a shopper submits a query, it checks accessible,
robots-permitted pages and displays matching prices, brief specifications, retailer
links and observation times. Failed or unsupported sources have visible statuses.

Seeds: [Hukut](https://hukut.com/), [Maxell Computer](https://www.maxell.com.np/),
[ITTI](https://itti.com.np/), [Oliz Store](https://www.olizstore.com/),
[Bigbyte IT World](https://bigbyte.com.np/), [Mudita Store](https://mudita.com.np/),
[Nagmani](https://nagmani.com.np/), [NeoStore](https://www.neostore.com.np/),
[Megatech](https://www.megatech.com.np/), [InfoTechs Nepal](https://infotechsnepal.com.np/).
Maxell's advertising parameters are removed. Configuration: `docs/sources.json`.

## Start locally

```bash
./run.sh
```

The script builds the images, starts the containers and prints the local URL after
health checks pass. It works when called from another directory too. The default
port is 8080; this checkout's private `.env` selects 8088. Use `./run.sh --help`
for usage, or `./run.sh --production` with an existing `.env.production` for the
production Compose stack. The launcher sets `LIVE_SEARCH_WORKERS=10` for both
modes, overriding older shell/env-file worker settings. Before reporting ready,
it verifies ten enabled, distinct retailers, collection budgets of at most 20
seconds, and the live API/database through Nginx. Startup creates the schema;
it inserts no products and does not run retailer searches.
The homepage contains product search and category navigation. Retailer seeds stay in backend configuration. A submitted search such as
`powerbank 20000mah` starts the lookup. No example search runs automatically.
An existing database volume keeps its old records: use the [empty-catalog procedure](docs/deployment.md#empty-an-existing-catalog)
when upgrading an older checkout.

## Publish through GitHub and deploy

Use **this `project/` directory as the repository root**, so `.github/workflows/verify.yml`
runs correctly. Commit source and lockfiles; never upload `.env`, `.env.production`,
backups, virtual environments or node_modules. Ignore rules are included.

On your server, clone the repository and run from its root:

```bash
python3 scripts/configure_deployment.py --origin https://YOUR-DOMAIN
docker compose --env-file .env.production -f compose.production.yml up --build -d --wait --wait-timeout 180
python3 scripts/smoke_deployment.py --require-empty
python3 scripts/vapt_check.py
```

Configure DNS and an HTTPS host proxy pointing to `127.0.0.1:8080`. The generated
credentials file is private; if it already exists, edit `FRONTEND_ORIGIN` manually
because the generator preserves existing credentials. Keep one backend worker.
See [deployment and reset instructions](docs/deployment.md).

## Query behavior

- Laptop searches accept shorthand such as `asus tufa15 ryzen7 rtx4060`,
  `macbookair m5 16/512`, and `tuf a 15 r7-6800h 16/1tb`. Clear RAM/storage
  pairs become specification filters; ambiguous values are not guessed.
- Broad laptop families such as `vivobook`, `dell inspiron`, and `thinkpad`
  include their sized models. Explicit sizes and named Pro/Slim variants stay distinct.
  Shopper shorthand such as `16gb`, `512gb`, `i5 13th gen`, and `15.6` becomes
  a specification filter; inferred single capacities are explained in the results.
  Retailer specifications still require evidence, and graphics-memory notation is
  not treated as system RAM. Budget-only searches navigate using laptop categories
  and specifications while enforcing the requested price limit on results.
- Searches for a named laptop retain other observed configurations of that model
  for the separate alternatives section. Exact results still enforce the requested
  specifications. Alternatives show their differences and respect price and minimum
  memory filters; select “Matching products only” to hide them.
- Only `POST /api/v1/search/live` initiates a shopper lookup. Read-only search,
  sorting, filtering, health checks and home visits do not crawl.
- Each seed's robots.txt is checked first. Discovery uses actual GET search forms
  and query-related links. There is no external search engine, sitemap crawl,
  guessed retailer endpoint, CAPTCHA bypass or JavaScript rendering.
  Product/search redirects are limited to three hops, with approved HTTPS host,
  public-address, and robots checks on each target. Robots redirects fail closed.
- Up to four stores run concurrently, with sequential requests per store, at most
  eight content pages and two link hops. Prices must come from supported product
  markup; missing data is never invented.
- Successful checks are cached for five minutes; empty checks for thirty seconds.
  Matching observations remain in PostgreSQL for later display and price history.
  Stale observations are labeled. No independent refresh timer runs.
- Power banks support capacity/output specifications. Other electronics can display
  available structured attributes and a short description. Coverage depends on
  each retailer's accessible markup; support for every item is not guaranteed.

## Verification

```bash
cd backend
.venv/bin/python -m pytest -q
cd ../frontend
npm ci
npm test
npm run build
# Requires the local stack and installed Chromium:
npx playwright install --with-deps chromium
npm run test:e2e
```

Backend tests intercept retailer transport and use isolated fixture databases.
Browser journeys use labeled HTTP fixtures, without adding products to the deployed
catalog. Historical snapshot records now live under `backend/tests/fixtures/` and
are excluded from the application image. CI checks PostgreSQL, migrations, empty
startup, browser journeys, security probes and dependency audits.

The [security assessment](docs/vapt.md) records the checks and remaining limits.
The local Docker stack, empty startup, PostgreSQL regression suite, desktop/mobile
browser journeys and live shopper searches have now been exercised. Fresh Maxell
laptop and Oliz power-bank prices were returned; Hukut and ITTI did not return
products for the tested queries. See [live test evidence](docs/live-check/README.md).
Public HTTPS hosting, broad retailer coverage and a full external penetration test
still require verification. The local checkout uses port 8088 because 8080 was busy;
that setting is private in `.env` and is not included in a GitHub deployment.

[Requirements](prompt.md) · [Architecture](docs/architecture.md) ·
[Data sources](docs/data_sources.md) · [Release status](docs/production-readiness.md)

### Terminal startup and shutdown

`./run.sh` stays attached and streams container logs. Press **Ctrl+C** to stop the selected stack while keeping database volumes. `./run.sh --detach` explicitly starts it in the background. The same behavior applies with `--production`, which selects the production stack only when requested.
