$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    dotnet restore tests/fixtures/vstest-positive --locked-mode
    if ($LASTEXITCODE -ne 0) { throw "Positive fixture restore failed" }
    dotnet restore tests/fixtures/vstest-negative --locked-mode
    if ($LASTEXITCODE -ne 0) { throw "Negative fixture restore failed" }
    dotnet run --project tests/RattleStudio.VSTest.Integration -c Release -- tests/fixtures
    if ($LASTEXITCODE -ne 0) { throw "VSTest integration failed" }
} finally { Pop-Location }
