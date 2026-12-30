$ErrorActionPreference='Stop'
if(-not $env:RATTLE_STUDIO_ANTT_EXECUTABLE){throw "Configure trusted AnTT executable before running real integration"}
Push-Location (Join-Path $PSScriptRoot '..')
try {
  dotnet run --project tests/RattleStudio.AnTT.Integration -c Release -- tests/fixtures
  if($LASTEXITCODE -ne 0){throw "AnTT integration failed"}
  dotnet build src/RattleStudio.Api -c Release
  if($LASTEXITCODE -ne 0){throw "API build failed"}
  python tests/antt_api_smoke.py
  if($LASTEXITCODE -ne 0){throw "AnTT HTTP failed"}
} finally { Pop-Location }
