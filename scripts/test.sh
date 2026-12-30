#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
dotnet run --project tests/RattleStudio.Core.Tests/RattleStudio.Core.Tests.csproj -c Release
