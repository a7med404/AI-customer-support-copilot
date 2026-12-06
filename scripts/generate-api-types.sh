#!/usr/bin/env bash
# Generate the workspace's TypeScript API types from the backend's OpenAPI schema (decision D12).
#
#   scripts/generate-api-types.sh          write apps/web/types/api.d.ts
#   scripts/generate-api-types.sh --check  fail if the committed file is out of date
#
# Needs uv (backend) and pnpm (workspace). The backend doesn't have to be running.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
target="$root/apps/web/types/api.d.ts"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

(cd "$root/apps/api" && uv run --quiet python -c \
  'import json; from supportpilot.main import app; print(json.dumps(app.openapi(), indent=2))') \
  > "$work/openapi.json"

(cd "$root/apps/web" && pnpm exec openapi-typescript "$work/openapi.json" --output "$work/api.d.ts" >/dev/null)

if [[ "${1:-}" == "--check" ]]; then
  if ! diff -q "$work/api.d.ts" "$target" >/dev/null 2>&1; then
    echo "apps/web/types/api.d.ts is out of date. Run: pnpm api:types (in apps/web)" >&2
    exit 1
  fi
  echo "API types are up to date."
else
  mkdir -p "$(dirname "$target")"
  cp "$work/api.d.ts" "$target"
  echo "Wrote $target"
fi
