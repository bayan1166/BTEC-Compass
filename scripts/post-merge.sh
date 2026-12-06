#!/bin/bash
set -e
uv sync --frozen
pnpm install --frozen-lockfile
if [ "${REPLIT_DEPLOYMENT:-}" = "1" ]; then
  echo "Development setup must not run in a deployment." >&2
  exit 1
fi
pnpm --filter @workspace/db run push
