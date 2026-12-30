#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
(cd frontend && npm ci && npm run typecheck && npm run build)
dotnet publish src/RattleStudio.Api -c Release -o artifacts/studio
