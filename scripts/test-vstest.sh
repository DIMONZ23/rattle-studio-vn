#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
dotnet restore tests/fixtures/vstest-positive --locked-mode
dotnet restore tests/fixtures/vstest-negative --locked-mode
dotnet run --project tests/RattleStudio.VSTest.Integration -c Release -- tests/fixtures
