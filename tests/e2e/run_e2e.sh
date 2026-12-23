#!/bin/bash
# LOGOS E2E test runner script with convenience commands

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
COMMAND="${1:-test}"

run_pytest() {
    cd "${REPO_ROOT}"
    poetry run pytest -v "$@"
}

# An attached trial owns its own endpoints and service lifecycle. Bypass the
# standalone stack's environment, seeding and startup entirely.
if [ "$COMMAND" = run ]; then
    shift
    if [ "$#" -eq 0 ]; then
        set -- tests/e2e/
    fi
    run_pytest "$@"
    exit $?
fi

STACK_DIR="${SCRIPT_DIR}/stack/logos"
DEFAULT_COMPOSE_FILE="${STACK_DIR}/docker-compose.test.yml"
DEFAULT_COMPOSE_ENV_FILE="${STACK_DIR}/.env.test"

COMPOSE_FILE="${DOCKER_COMPOSE_FILE:-${DEFAULT_COMPOSE_FILE}}"
COMPOSE_ENV_FILE="${DOCKER_COMPOSE_ENV_FILE:-${DEFAULT_COMPOSE_ENV_FILE}}"

# Load stack environment variables to allow port overrides
if [ -f "${COMPOSE_ENV_FILE}" ]; then
    set -a
    # shellcheck source=/dev/null
    source "${COMPOSE_ENV_FILE}"
    set +a
fi

# Application endpoints for the standalone test stack.
SOPHIA_PORT="${SOPHIA_PORT:-47000}"
HERMES_PORT="${HERMES_PORT:-17000}"
APOLLO_PORT="${APOLLO_PORT:-27000}"

SOPHIA_URL="${SOPHIA_URL:-http://localhost:${SOPHIA_PORT}}"
HERMES_URL="${HERMES_URL:-http://localhost:${HERMES_PORT}}"
APOLLO_URL="${APOLLO_URL:-http://localhost:${APOLLO_PORT}}"

export SOPHIA_PORT HERMES_PORT APOLLO_PORT
export SOPHIA_URL HERMES_URL APOLLO_URL

START_SERVICES_SCRIPT="${REPO_ROOT}/scripts/start_services.sh"
SHOULD_START_APP_SERVICES=0
if [[ "${RUN_M4_E2E:-0}" == "1" || "${RUN_P2_E2E:-0}" == "1" ]]; then
    SHOULD_START_APP_SERVICES=1
fi
APP_SERVICES_STARTED=0
APP_SERVICE_TRAP_SET=0

compose() {
    docker compose \
        --env-file "${COMPOSE_ENV_FILE}" \
        -f "${COMPOSE_FILE}" \
        "$@"
}

# Host-side seeding and application startup require local published ports.
require_local_docker() {
    local endpoint context
    if [ -n "${DOCKER_CONTEXT:-}" ]; then
        endpoint=$(docker context inspect "${DOCKER_CONTEXT}" --format '{{.Endpoints.docker.Host}}')
    elif [ -n "${DOCKER_HOST:-}" ]; then
        endpoint="${DOCKER_HOST}"
    else
        context=$(docker context show)
        endpoint=$(docker context inspect "$context" --format '{{.Endpoints.docker.Host}}')
    fi
    case "$endpoint" in
        unix://*|npipe://*) return 0 ;;
        *)
            echo "Standalone tests require a local Docker daemon; use run with explicit remote endpoints." >&2
            return 1
            ;;
    esac
}

# Use the actual host binding. IPv4 wildcard bindings include loopback.
# IPv6-only bindings are unsupported by the standalone Milvus seed script.
published_endpoint() {
    local binding host port
    binding=$(compose port "$1" "$2")
    binding="${binding%%$'\n'*}"
    host="${binding%:*}"
    port="${binding##*:}"
    if [[ -z "$host" || "$host" == *:* || ! "$port" =~ ^[0-9]+$ ]]; then
        echo "No supported IPv4 published endpoint for $1:$2; use the attached run command." >&2
        return 1
    fi
    if [ "$host" = 0.0.0.0 ]; then
        host=127.0.0.1
    fi
    printf '%s:%s\n' "$host" "$port"
}

# Redis is optional in the legacy infrastructure-only stack. Applications
# must use project-owned Redis or a separately marked disposable instance.
set_stack_redis() {
    local services endpoint require_marker=0
    services=$(compose config --services)
    if grep -qx redis <<< "$services"; then
        endpoint=$(published_endpoint redis 6379)
        export REDIS_HOST="${endpoint%:*}"
        export REDIS_PORT="${endpoint##*:}"
    else
        require_marker=1
        if [[ -z "${REDIS_HOST:-}" || -z "${REDIS_PORT:-}" || -z "${LOGOS_E2E_STORE_MARKER:-}" ]]; then
            echo "Application tests require Compose Redis or explicit REDIS_HOST, REDIS_PORT and LOGOS_E2E_STORE_MARKER for a disposable Redis." >&2
            return 1
        fi
    fi
    export REDIS_DB="${REDIS_DB:-0}"
    # Check the same host/port/database/password fields the applications use,
    # and supply a consistent URL for clients that consume REDIS_URL directly.
    REDIS_URL=$(cd "${REPO_ROOT}" && poetry run python -c '
import os
import sys
from logos_config import RedisConfig
from redis import Redis

url = RedisConfig().url
with Redis.from_url(url, socket_connect_timeout=2, socket_timeout=5) as client:
    client.ping()
    if sys.argv[1] == "1" and client.get("logos:e2e-test-marker") != os.environ["LOGOS_E2E_STORE_MARKER"].encode():
        raise SystemExit("Redis does not have the expected disposable test marker.")
print(url)
' "$require_marker")
    export REDIS_URL
}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

start_application_services() {
    if [ "$SHOULD_START_APP_SERVICES" -eq 0 ]; then
        return 0
    fi

    if [ ! -x "$START_SERVICES_SCRIPT" ]; then
        echo -e "${RED}Application service script missing: ${START_SERVICES_SCRIPT}${NC}"
        exit 1
    fi

    # The launcher reuses existing PIDs and stops them on request. Only claim
    # the lifecycle when this trial is starting the application services.
    local service pid_file
    for service in sophia hermes apollo; do
        pid_file="${REPO_ROOT}/scripts/.pids/${service}.pid"
        if [ -f "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
            echo "Application service $service already running; use the attached run command." >&2
            return 1
        fi
    done

    echo -e "${BLUE}Starting Sophia/Hermes/Apollo for E2E coverage...${NC}"
    APP_SERVICES_STARTED=1

    if [ "$APP_SERVICE_TRAP_SET" -eq 0 ]; then
        trap stop_application_services EXIT
        APP_SERVICE_TRAP_SET=1
    fi
    OTEL_SDK_DISABLED="${OTEL_SDK_DISABLED:-true}" LOGOS_START_SERVICES_MANAGE_OTEL=0 \
        "$START_SERVICES_SCRIPT" start
}

stop_application_services() {
    if [ "$APP_SERVICES_STARTED" -eq 0 ]; then
        return 0
    fi

    echo -e "${BLUE}Stopping Sophia/Hermes/Apollo started by this run...${NC}"
    if [ -x "$START_SERVICES_SCRIPT" ]; then
        LOGOS_START_SERVICES_MANAGE_OTEL=0 "$START_SERVICES_SCRIPT" stop || true
    fi
    APP_SERVICES_STARTED=0
}

function print_usage() {
    echo "Usage: $0 [command] [pytest arguments]"
    echo ""
    echo "Commands:"
    echo "  test       Run the full test suite (default)"
    echo "  run        Run E2E tests against an already running stack (use exported endpoints)"
    echo "  up         Start services only"
    echo "  down       Stop and remove services"
    echo "  logs       Show service logs"
    echo "  seed       Seed test data (load ontology)"
    echo "  status     Check service status"
    echo "  clean      Clean up everything including volumes"
    echo "  help       Show this help message"
    echo ""
    echo "Standalone application tests require a Compose Redis service or an explicitly marked disposable Redis endpoint."
    echo "For external Redis export REDIS_HOST, REDIS_PORT, LOGOS_E2E_STORE_MARKER and any needed REDIS_DB/REDIS_PASSWORD."
    echo ""
    echo "Examples:"
    echo "  $0                  # Run full test"
    echo "  $0 run tests/e2e/test_cognitive_loop_smoke.py  # Test an existing stack"
    echo "  $0 up              # Start services for manual testing"
    echo "  $0 logs            # View logs"
    echo "  $0 down            # Stop services"
}

function start_services() {
    echo -e "${BLUE}Starting E2E test services...${NC}"
    # Compose reports port/name collisions without stopping unrelated services.
    compose up -d --wait --wait-timeout "${HEALTH_TIMEOUT:-180}"
}

# Resolve the running Compose project's published ports before any standalone
# seeding or tests. Its .env.test may describe container-internal addresses.
# The attached command accepts arbitrary external endpoints instead.
function set_stack_endpoints() {
    local neo4j_binding milvus_binding metrics_binding
    neo4j_binding=$(published_endpoint neo4j 7687)
    milvus_binding=$(published_endpoint milvus 19530)
    metrics_binding=$(published_endpoint milvus 9091)
    export NEO4J_HOST="${neo4j_binding%:*}" NEO4J_PUBLIC_HOST="${neo4j_binding%:*}"
    export NEO4J_BOLT_PORT="${neo4j_binding##*:}"
    export NEO4J_URI="bolt://${neo4j_binding}"
    export MILVUS_HOST="${milvus_binding%:*}" MILVUS_PUBLIC_HOST="${milvus_binding%:*}"
    export MILVUS_PORT="${milvus_binding##*:}"
    export MILVUS_METRICS_PORT="${metrics_binding##*:}"
    export MILVUS_HEALTHCHECK="http://${metrics_binding}/healthz"
    export MILVUS_METRICS_URL="${MILVUS_HEALTHCHECK}"
    NEO4J_CONTAINER=$(compose ps -q neo4j)
    MILVUS_CONTAINER=$(compose ps -q milvus)
    if [[ -z "$NEO4J_CONTAINER" || -z "$MILVUS_CONTAINER" ]]; then
        echo "The Compose test stack is missing Neo4j or Milvus containers." >&2
        return 1
    fi
    export NEO4J_CONTAINER MILVUS_CONTAINER
}

function stop_services() {
    echo -e "${BLUE}Stopping E2E test services...${NC}"
    compose down
    echo -e "${GREEN}Services stopped${NC}"
}

function show_logs() {
    compose logs "$@"
}

function seed_data() {
    set_stack_endpoints
    echo -e "${BLUE}Seeding test data...${NC}"
    
    # Seed ontology (HCG type skeleton) via the seeder CLI (logos#515)
    echo -e "${YELLOW}Seeding ontology (type skeleton)...${NC}"
    poetry run logos-seed-hcg --ontology-only \
        --uri "${NEO4J_URI}" \
        --user "${NEO4J_USER:-neo4j}" \
        --password "${NEO4J_PASSWORD:-neo4jtest}"
    
    # Initialize Milvus collections
    echo -e "${YELLOW}Initializing Milvus collections...${NC}"
    MILVUS_HOST="${MILVUS_PUBLIC_HOST}" \
    MILVUS_PORT="${MILVUS_PORT}" \
    "${REPO_ROOT}/infra/init_milvus.sh"
    
    echo -e "${GREEN}✓ Test data seeded${NC}"
}

function check_status() {
    echo -e "${BLUE}Service Status:${NC}"
    compose ps
    set_stack_endpoints
    
    echo ""
    echo -e "${BLUE}Health Checks:${NC}"
    
    echo -n "Neo4j (${NEO4J_URI}): "
    if compose exec -T neo4j cypher-shell -u "${NEO4J_USER:-neo4j}" -p "${NEO4J_PASSWORD:-neo4jtest}" "RETURN 1" > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Healthy${NC}"
    else
        echo -e "${RED}✗ Unhealthy${NC}"
    fi
    
    echo -n "Milvus (${MILVUS_PUBLIC_HOST}:${MILVUS_PORT}): "
    if curl -s -f "${MILVUS_METRICS_URL}" > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Healthy${NC}"
    else
        echo -e "${RED}✗ Unhealthy${NC}"
    fi
}

function run_test() {
    echo -e "${BLUE}Running test suite...${NC}"
    cd "${REPO_ROOT}"
    export SOPHIA_URL HERMES_URL APOLLO_URL
    export SOPHIA_PORT HERMES_PORT APOLLO_PORT
    start_application_services

    set +e
    if [ "$#" -eq 0 ]; then
        set -- tests/
    fi
    run_pytest "$@"
    local test_status=$?
    set -e

    stop_application_services
    return $test_status
}

function clean_all() {
    echo -e "${YELLOW}Cleaning up all E2E test resources...${NC}"
    compose down -v
    echo -e "${GREEN}Cleanup complete${NC}"
}

case "$COMMAND" in
    test)
        if [ "$#" -gt 0 ]; then shift; fi
        require_local_docker
        start_services
        if [ "$SHOULD_START_APP_SERVICES" -eq 1 ]; then
            set_stack_redis
        fi
        seed_data
        run_test "$@"
        ;;
    up)
        require_local_docker
        start_services
        ;;
    down)
        stop_services
        ;;
    logs)
        shift
        show_logs "$@"
        ;;
    seed)
        require_local_docker
        seed_data
        ;;
    status)
        require_local_docker
        check_status
        ;;
    clean)
        clean_all
        ;;
    help|--help|-h)
        print_usage
        ;;
    *)
        echo -e "${RED}Unknown command: $COMMAND${NC}"
        echo ""
        print_usage
        exit 1
        ;;
esac
