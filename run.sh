#!/usr/bin/env bash
set -euo pipefail

# Run from the project directory even when invoked from elsewhere.
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$project_dir"

usage() {
    printf 'Usage: %s [--production] [--detach]\n\n' "$0"
    printf 'Build and start DealPal, then wait for healthy containers.\n'
    printf 'Local mode reads .env; production mode requires .env.production.\n'
    printf 'Uses 10 parallel retailer workers and verifies the 10-store search configuration.\n'
    printf 'Foreground by default: Ctrl+C stops containers and preserves data.\n'
    printf 'Use --detach to leave containers running after this script exits.\n'
    printf 'No product searches or imports run.\n'
}

compose=(docker compose -f docker-compose.yml)
detached=false
for argument in "$@"; do
    case "$argument" in
        --production)
            if [[ ! -f .env.production ]]; then
                printf 'Missing .env.production. Run scripts/configure_deployment.py first.\n' >&2
                exit 1
            fi
            compose=(docker compose --env-file .env.production -f compose.production.yml)
            ;;
        --detach) detached=true ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
done

# Use the tested all-retailer profile, including when an env file has an older
# worker setting. Compose gives this exported value precedence in both modes.
export LIVE_SEARCH_WORKERS=10

if ! command -v docker >/dev/null 2>&1; then
    printf 'Docker is required. Install Docker Engine and the Compose v2 plugin.\n' >&2
    exit 1
fi
docker compose version >/dev/null
if ! docker info >/dev/null; then
    printf 'Cannot access Docker. Start the Docker daemon and check your Docker permissions.\n' >&2
    exit 1
fi

"${compose[@]}" config --quiet
child_pid=""
shutdown() {
    local status="$1"
    trap '' INT TERM
    if [[ -n "$child_pid" ]]; then
        kill -TERM "$child_pid" 2>/dev/null || true
        wait "$child_pid" 2>/dev/null || true
        child_pid=""
    fi
    printf '\nStopping DealPal containers; database data is preserved...\n'
    "${compose[@]}" stop --timeout 20 || status=1
    exit "$status"
}
if [[ "$detached" == false ]]; then
    trap 'shutdown 130' INT
    trap 'shutdown 143' TERM
fi
printf 'Building and starting DealPal with 10 parallel retailer workers...\n'
"${compose[@]}" up --build -d --wait --wait-timeout 180 &
child_pid=$!
if ! wait "$child_pid"; then
    child_pid=""
    printf '\nDealPal startup failed. Inspect containers with:\n  %s ps -a\n  %s logs --tail 100\n' "${compose[*]}" "${compose[*]}" >&2
    exit 1
fi

child_pid=""

# Refresh the upstream address if only the backend container was replaced.
"${compose[@]}" exec -T web nginx -s reload
printf 'Checking parallel search settings and the public API...\n'
if ! "${compose[@]}" exec -T backend python - <<'PY'
import json
from urllib.request import urlopen

from app.config import settings
from app.live_search import configured_sources

sources = [source for source in configured_sources() if source.enabled]
if settings().live_search_workers != 10:
    raise SystemExit("Startup check failed: LIVE_SEARCH_WORKERS must be 10.")
if len(sources) != 10 or len({source.id for source in sources}) != 10 or len({source.domain for source in sources}) != 10:
    raise SystemExit("Startup check failed: docs/sources.json must enable 10 distinct retailers.")
if any(source.query_budget_seconds > 20 for source in sources):
    raise SystemExit("Startup check failed: interactive retailer budgets must not exceed 20 seconds.")
with urlopen("http://web:8080/api/v1/health", timeout=10) as response:
    health = json.load(response)
if health.get("status") != "ok" or health.get("data_mode") != "live":
    raise SystemExit("Startup check failed: the public API must be healthy and use live data.")
budgets = [source.query_budget_seconds for source in sources]
print(f"Verified: 10 parallel workers, 10 retailers, {min(budgets)}–{max(budgets)}s collection budgets.")
print("Public API and PostgreSQL are healthy. Retailers are contacted only after a search.")
PY
then
    printf '\nDealPal startup verification failed. Inspect the configuration and container logs before retrying.\n' >&2
    exit 1
fi
"${compose[@]}" ps
binding="$("${compose[@]}" port web 8080)"
printf '\nDealPal is ready. Local URL: http://localhost:%s\n' "${binding##*:}"
printf 'Stop containers while keeping data: %s down\n' "${compose[*]}"

if [[ "$detached" == false ]]; then
    printf 'Press Ctrl+C to stop DealPal (data is kept).\n'
    "${compose[@]}" logs --follow --tail 30 &
    child_pid=$!
    status=0
    wait "$child_pid" || status=$?
    child_pid=""
    shutdown "$status"
fi
