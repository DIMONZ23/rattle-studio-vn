$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    dotnet run --project tests/RattleStudio.Core.Tests/RattleStudio.Core.Tests.csproj -c Release
    if ($LASTEXITCODE -ne 0) { throw "Core tests failed: $LASTEXITCODE" }
} finally { Pop-Location }
