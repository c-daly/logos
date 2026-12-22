#!/usr/bin/env bash
#
# Run E2E tests (requires full test stack)
#
# Usage:
#   ./scripts/test_e2e.sh [pytest-args...]
#
# Examples:
#   ./scripts/test_e2e.sh                    # Run all E2E tests
#   ./scripts/test_e2e.sh -v                 # Verbose output
#   ./scripts/test_e2e.sh -k "test_phase1"   # Run specific tests
#   ./scripts/test_e2e.sh --run-slow         # Include slow tests
#   ./scripts/test_e2e.sh run tests/e2e/     # Use already-running services
#
# This script:
#   1. Starts test infrastructure (Neo4j, Milvus)
#   2. Seeds test data (ontology, collections)
#   3. Runs the full test suite
#   4. Leaves services running for inspection
#
# To stop services after:
#   ./tests/e2e/run_e2e.sh down
#

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$REPO_ROOT"

# Preserve direct stack commands and forward pytest arguments to the test command.
case "${1:-}" in
    test|run|up|down|logs|seed|status|clean|help|--help|-h)
        exec "$REPO_ROOT/tests/e2e/run_e2e.sh" "$@"
        ;;
    *)
        exec "$REPO_ROOT/tests/e2e/run_e2e.sh" test "$@"
        ;;
esac
