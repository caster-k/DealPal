> Historical verification record. The latest empty-start, shopper-triggered
> behavior and test results are in [production-readiness.md](production-readiness.md)
> and [vapt.md](vapt.md). Populated-startup claims below describe older revisions.

# Current hardening verification — 2026-11-16

See [production-readiness.md](production-readiness.md) for the latest executed
checks: 184 backend tests, 10 frontend tests, production build, strict shopper
replay, dependency-audit results and current host/browser limitations. The reports
below are historical and do not prove the latest source has been deployed.

# Executed verification — 29 October 2026

## Latest: shorthand phone search verified

The reported `samsung s25 ultra 12gb ram 256gb` search originally returned no matches
because the catalog had no S25 Ultra entry. The parser also mishandled related forms,
including `S25 Ultra 12/256` and prefix labels such as `RAM 12GB storage 256GB`.

Added a sourced, explicitly cached InfoTechs S25 Ultra 12/256 record; the startup
catalog now has eight records. Samsung aliases normalize the model while retaining
Ultra/Plus/FE distinctions. Capacity parsing supports prefix/suffix labels, spacing,
reordered specifications and handset RAM/storage pairs. Unsupported products still
require actual catalog records; search does not query every retailer on demand.

All **100 backend tests** and **9 frontend tests** passed, as did the frontend build.
The Docker stack was rebuilt successfully. Eight spellings of the S25 Ultra search
each returned exactly one correct 12/256 smartphone through running Nginx → FastAPI
→ PostgreSQL; A56 still returned two records. Negative tests reject other models,
capacities and screen protectors. Actual responses are saved in
[s25-search-verification.json](s25-search-verification.json). Source prices remain
web snapshots, not collector-verified live prices.

## Latest: default Docker startup verified

`docker compose up --build` built both application images and started the complete
stack. Migrations and catalog import exited 0; PostgreSQL, FastAPI and Nginx reached
healthy status. A subsequent `docker compose down` (without removing volumes) and
`docker compose up --build -d --wait --wait-timeout 180` also passed. PostgreSQL
retained exactly 7 products, 7 listings, 6 observations and 1 schema version.

The container-executed HTTP smoke check passed for the homepage, React deep links,
JS/CSS assets, API readiness, populated A56 search, response security headers and
public admin-route isolation. This used running PostgreSQL, not SQLite. The saved
result is [default-compose-smoke.json](default-compose-smoke.json). Thirteen focused
catalog/API regression tests also passed after the Compose change. The stack was
left running at http://localhost:8080. These results supersede the earlier Docker
and networked-PostgreSQL restrictions below; browser visual QA and live retailer
transport are not established by this startup check.

## Earlier application and restricted-environment checks

| Check | Actual result |
|---|---|
| Required `npm create vite@latest my-react-app -- --template react-ts` | Succeeded with cached create-vite 9.3.3; output moved to `frontend/` |
| Backend `python -m pytest -q` | **81 passed**, final run 3.26 s |
| Frontend `npm test` | **9 passed**, Vitest 5.0.2 |
| Frontend `npm run build` | **Passed**, TypeScript compilation and Vite 8.3.4 production build |
| Python bytecode compilation | Passed |
| Initial PostgreSQL DDL | Executed successfully against PostgreSQL 18.6 in standalone mode; all six application tables confirmed |
| Synthetic matching evaluation | 10/10 authored cases agreed with expected classifications; actual output in `evaluation.json` |
| FastAPI startup through Uvicorn | Application startup completed; localhost port binding denied by environment |
| Vite development server | Localhost binding denied (`EPERM`) |
| Docker Compose runtime | Docker daemon access denied |
| Networked PostgreSQL / psycopg | Not run: socket access blocked and psycopg unavailable in the offline package cache |
| Browser visual/responsive QA | Not run: no local preview server could bind |
| Real retailer-page observations | Seven observations from four retailers; eleven API search scenarios passed, explicitly labeled cached snapshots |
| Configured retailer transport | Attempted; DNS resolution failed before HTML retrieval; see retailer-transport-attempt.json |
| Networked live acceptance | Attempted; failed with ConnectError; see live-verification-attempt.json |
| Production Compose syntax | Passed config --quiet with generated local credentials |
| Container image build/start | Not executed: Docker daemon access denied |
| PostgreSQL/container CI | Workflow implemented, not executed in this session |

Backend tests exercise parsing, ambiguous and unknown model terms, all laptop
critical-attribute vetoes, incomplete identity, canonical grouping, multiple offers,
category-specific alternatives, budget/GPU constraints, price sorting, pagination,
API validation, detail/history endpoints, mode isolation, disabled administration,
saved HTML parsing, invalid/conflicting prices/specifications, URL restrictions,
idempotent imports, configuration-change history, and stable recommendation references.

API tests execute the real FastAPI application through HTTPX ASGITransport. Only
database dependency injection changes: isolated SQLite storage is an explicit test
double. A periodic event-loop timer allows real worker-thread completions in this
sandbox, which denies internal socketpair sends. Application handlers, validation,
serialization and matching logic are not mocked. These checks do not establish
networked PostgreSQL behavior or real-world scraper correctness.

Frontend tests mock HTTP responses and verify query submission, result display,
sort/filter requests, explained alternatives, comparison selection/removal, loading,
empty results and error handling. They do not claim visual screenshot coverage.

Installed frontend dependencies are locked in `frontend/package-lock.json`.
Python versions used for tests are recorded in `backend/requirements-tested.txt`.
Python 3.11.15 and Node.js 26.12.1 were used. Full requirements include psycopg,
which still needs installation before a normal database-backed run.

The original template remains unchanged. The completed PNG was visually inspected
in the built-in image-generation output: all nine boxes and metadata fields are
filled, and speculative business assumptions are labeled. The original generation
prompt and editable text are retained in `deliverables/`.

To finish environment-dependent verification, use the README startup commands in
a terminal with network/Docker/localhost access, then run the demo search and verify
the browser → Vite proxy → FastAPI → PostgreSQL flow. Live source verification is a separate required gate. Follow [deployment.md](deployment.md); cached snapshots cannot pass the live check.

Current deployment and real-data details: [deployment.md](deployment.md), [real-world-testing.md](real-world-testing.md). New regression coverage includes device/accessory separation, short model queries, Pro Max identity, unknown stock/variants, future/expired promotions, authenticated job persistence/cooldowns/retries and rejection of snapshot-only live verification.
