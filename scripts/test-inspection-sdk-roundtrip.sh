#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT="$(mktemp -d)"
trap 'rm -rf -- "$OUTPUT"' EXIT

for service in sophia hermes; do
  if [[ -n "${TSC:-}" ]]; then
    "$TSC" -p "$ROOT/sdk-web/$service/tsconfig.json" --outDir "$OUTPUT/$service"
  else
    npx --yes --package typescript@5.9.3 tsc \
      -p "$ROOT/sdk-web/$service/tsconfig.json" --outDir "$OUTPUT/$service"
  fi
done

node "$ROOT/scripts/test-inspection-sdk-roundtrip.mjs" "$OUTPUT"
