# Deployment runbook

Deploy from the repository root (the contents of `project/`). Runtime startup is
PostgreSQL → schema migrations → API → web. Neither Compose file imports products.
The public port binds to loopback; production PostgreSQL and API ports are private.

## GitHub and server setup

Publish the contents of `project/` as the repository root, including `.github/`,
lockfiles, backend/frontend source, database migrations and `docs/sources.json`.
Do not publish `.env.production`, `.env`, backups or generated dependencies.
Existing ignore rules exclude them; review staged files before committing.

Install Docker Engine with Compose v2 on the server, configure DNS and outbound
HTTPS/DNS, then clone your own repository:

```bash
git clone YOUR-GITHUB-REPOSITORY /opt/dealpal
cd /opt/dealpal
python3 scripts/configure_deployment.py --origin https://YOUR-DOMAIN
docker compose --env-file .env.production -f compose.production.yml config --quiet
docker compose --env-file .env.production -f compose.production.yml up --build -d --wait --wait-timeout 180
python3 scripts/smoke_deployment.py --require-empty
python3 scripts/vapt_check.py
```

The configuration generator creates random database/admin credentials with private
permissions and never overwrites an existing file. If it already exists, update
`FRONTEND_ORIGIN=https://YOUR-DOMAIN` yourself. Keep `BIND_ADDRESS=127.0.0.1`.
Set `HTTP_PORT` if 8080 is occupied, and pass that origin to the smoke tools.

Configure your host's HTTPS reverse proxy to forward to `127.0.0.1:8080`, preserving
the request's Origin header. Set its read timeout to at least 60 seconds. Install a
valid certificate and redirect HTTP to HTTPS. On the HTTPS virtual host, add
`Strict-Transport-Security: max-age=31536000` once HTTPS is correctly configured.
Firewall off database/internal API ports. This repository does not provision DNS,
a server or certificates.

The inner Nginx applies 5 lookup requests/minute with a burst of 3, a 16 KB body
limit, CSP, frame denial and a separate general API rate limit. Behind a host proxy,
visitors share its IP bucket by default. Configure real-client IP handling only for
your specifically trusted proxy network, or accept that conservative shared limit.
Do not trust arbitrary X-Forwarded-For values from the internet.

## Docker naming and existing installations

Docker uses lowercase project/image identifiers: `dealpal` locally and
`dealpal-production` in production, with `dealpal-backend` and `dealpal-web` images.
New database/user defaults also use `dealpal`. `POSTGRES_USER` and `POSTGRES_DB`
can preserve the identities in an existing volume; keep the original password.
This checkout records those compatibility values in its private environment files.
Service containers are named `dealpal-backend-1`, `dealpal-web-1`,
`dealpal-postgres-1` and `dealpal-migrate-1` (the migration task exits normally).

When upgrading an existing `sastodeals` stack, preserve its database by adding
`POSTGRES_VOLUME=sastodeals_postgres_data` and `POSTGRES_VOLUME_EXTERNAL=true` to
its private `.env` before the transition. For the old production stack, use
`sastodeals-production_postgres_data` in `.env.production` instead, after confirming
that is its actual mounted volume. Stop the old project with
`docker compose -p sastodeals down` (use the production file/env and
`-p sastodeals-production` for production), then start the new project normally.
Never add `-v` to this transition. Fresh installations automatically create volumes
with DealPal names. Existing database/user names remain compatible with old data.

The local checkout already preserves its original volume through those private
settings. For rollback, stop the new stack, use the previous Compose file/project
name and reconnect the same volume; do not run both databases against that volume.

## Empty an existing catalog

A **new database is already empty**. Updating the code preserves an old database;
this intentional one-time transition is required to remove previously imported
products. It removes products, listings, specifications, observations, retailers
and scraping-job records, preserving schema and `docs/sources.json`.

For production, take a private backup and stop API writes before clearing:

```bash
cd /opt/dealpal
umask 077
mkdir -p backups
docker compose --env-file .env.production -f compose.production.yml stop backend
docker compose --env-file .env.production -f compose.production.yml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > backups/before-empty.dump
docker compose --env-file .env.production -f compose.production.yml build backend
docker compose --env-file .env.production -f compose.production.yml run --rm --no-deps backend python -m app.reset_catalog --confirm-empty-catalog
docker compose --env-file .env.production -f compose.production.yml up -d --wait
docker compose --env-file .env.production -f compose.production.yml restart web
python3 scripts/smoke_deployment.py --require-empty
```

For the local default stack, use the same procedure with `docker compose` alone,
omitting `--env-file .env.production -f compose.production.yml`. Stop after a failed
backup; do not clear the catalog until the backup succeeds. Never use `down -v`
just to clear product rows. Restarting the API also clears its in-memory query cache.
The reset has now been executed against the existing local PostgreSQL catalog
after a private backup. The earlier Docker permission restriction was resolved.

If an older deployment installed `dealpal-collect.timer`, disable it with
`sudo systemctl disable --now dealpal-collect.timer` and stop its service. The timer
files are removed from this repository; do not schedule collection or catalog imports.

## Verify without advance product searches

```bash
python3 scripts/smoke_deployment.py --require-empty
python3 scripts/vapt_check.py --url https://YOUR-DOMAIN --output /tmp/dealpal-vapt.json
cd frontend
npm ci
npx playwright install --with-deps chromium
DEALPAL_BASE_URL=http://127.0.0.1:8080 npm run test:e2e
```

Smoke and VAPT probes never submit a valid live search. Browser product responses
are intercepted fixtures and do not populate the server database or contact stores.
`--require-empty` applies only before any real shopper searches; omit it afterward.
The CI workflow also exercises real PostgreSQL migrations/tests and dependency audits.

Then submit your own product query in the browser. Check visible price, short
specifications, source link and source statuses. A robots refusal or unsupported
retailer page should produce an honest status, never a fictional price. There is no
claim of live compatibility with all four stores yet.

An optional CLI exercises **only a query you explicitly supply**:

```bash
docker compose --env-file .env.production -f compose.production.yml exec -T backend python -m app.verify_live --query 'YOUR PRODUCT QUERY'
```

This command initiates a real lookup and requires a recent retailer-fetched NPR
offer. It has no default product list, and snapshots cannot pass it. Do not run it
as a scheduler or as part of startup. An explicitly authorized live test was subsequently completed; see
[live test evidence](live-check/README.md).

## Updates, monitoring and recovery

Keep exactly one API worker and replica: lookup concurrency, cache and retailer
cooldowns live in that process. Do not restart to bypass a retailer Retry-After.
Set `RELEASE_TAG` in the private environment file to preserve prior image versions.
Before an update, back up the database, then:

```bash
git pull --ff-only
docker compose --env-file .env.production -f compose.production.yml up --build -d --wait --wait-timeout 180
docker compose --env-file .env.production -f compose.production.yml restart web
python3 scripts/smoke_deployment.py
python3 scripts/vapt_check.py
```

The web restart refreshes Nginx's backend DNS after a backend container replacement.
Watch health checks, source statuses, disk space, 429/5xx responses and backup jobs:

```bash
docker compose --env-file .env.production -f compose.production.yml ps
docker compose --env-file .env.production -f compose.production.yml logs --tail 100 backend
```

Backups should be dated, protected and copied off-host. Practice restoring into a
separate database before launch:

```bash
docker compose --env-file .env.production -f compose.production.yml exec -T postgres sh -c 'createdb -U "$POSTGRES_USER" dealpal_restore_test'
docker compose --env-file .env.production -f compose.production.yml exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" --exit-on-error --no-owner -d dealpal_restore_test' < backups/before-empty.dump
```

Inspect the restored schema and row counts, then remove the test database when done.
Restore exercises and public TLS remain host checks. Local proxy/browser execution
and dependency audits have now passed; see [VAPT evidence](vapt.md). Schema rollback
requires a verified backup; do not assume an old image can read every newer schema.

## Recover a web container with missing network membership

If Nginx reports `host not found in upstream "backend"` while the API is healthy,
inspect the web container's network membership:

```bash
docker inspect dealpal-production-web-1 --format '{{json .NetworkSettings.Networks}}'
```

An empty `{}` means the container is not attached to the production network. This
was observed locally and fixed by recreating only the web container:

```bash
docker compose --env-file .env.production -f compose.production.yml up -d --no-deps --force-recreate --wait --wait-timeout 90 web
./run.sh --production
```

This preserves the database and backend. Confirm the web container is healthy and
can reach `http://backend:8000/api/v1/health` before treating recovery as complete.
The initial event that removed the network attachment was not established; do not
change database credentials or remove volumes to repair this web-container state.

### Terminal startup and shutdown

The launcher exports `LIVE_SEARCH_WORKERS=10` in both local and production modes,
overriding shell and env-file worker settings. After building and waiting for
healthy containers, it reloads Nginx and verifies the running backend has ten
enabled, distinct retailers with collection budgets of at most 20 seconds. It
also checks the live API/database through the web proxy before printing the ready
URL. These startup checks do not contact retailers or import products. A failed
verification exits with an error; inspect the configuration and container logs.

`./run.sh` stays attached and streams container logs. Press **Ctrl+C** to stop the selected stack while keeping database volumes. `./run.sh --detach` explicitly starts it in the background. The same behavior applies with `--production`, which selects the production stack only when requested.
