$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  Push-Location frontend
  try {
    npm ci
    if($LASTEXITCODE -ne 0){throw "npm ci failed"}
    npm run typecheck
    if($LASTEXITCODE -ne 0){throw "typecheck failed"}
    npm run build
    if($LASTEXITCODE -ne 0){throw "frontend build failed"}
  } finally { Pop-Location }
  dotnet publish src/RattleStudio.Api -c Release -o artifacts/studio
  if($LASTEXITCODE -ne 0){throw "publish failed"}
} finally { Pop-Location }
