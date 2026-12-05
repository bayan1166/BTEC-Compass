#!/bin/bash
set -e
uv sync --frozen
pnpm install --frozen-lockfile
pnpm --filter db push
