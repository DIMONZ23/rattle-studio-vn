[CmdletBinding()]
param([string]$RunName=('full-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8)))
$ErrorActionPreference='Stop'
if($RunName -notmatch '^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$' -or $RunName.Contains('..')){throw 'Invalid run name'}
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$out=Join-Path $root "artifacts/$RunName"
if(Test-Path -LiteralPath $out){throw 'Run directory already exists; use a new name'}
$engineKeys=@('RATTLE_STUDIO_ANTT_EXECUTABLE','RATTLE_STUDIO_ANTT_WSL_DISTRO','RATTLE_STUDIO_ANTT_WSL_USER','RATTLE_STUDIO_RATTLE_ROOT','RATTLE_STUDIO_BAZEL_EXECUTABLE','RATTLE_STUDIO_RATTLE_SHA256','RATTLE_STUDIO_RATTLE_STAGE','RATTLE_STUDIO_RATTLE_BAZEL_CACHE')
$required=@('RATTLE_STUDIO_ANTT_EXECUTABLE','RATTLE_STUDIO_RATTLE_ROOT','RATTLE_STUDIO_BAZEL_EXECUTABLE','RATTLE_STUDIO_RATTLE_SHA256','RATTLE_STUDIO_RATTLE_STAGE','RATTLE_STUDIO_MAVEN_HOME','RATTLE_STUDIO_MAVEN_REPOSITORY')
foreach($name in $required){if(-not [Environment]::GetEnvironmentVariable($name,'Process')){throw "Configure $name before full regression"}}
if($env:RATTLE_STUDIO_RATTLE_STAGE -ne 'final' -or $env:RATTLE_STUDIO_RATTLE_SHA256 -notmatch '^[0-9a-fA-F]{64}$'){throw 'A pinned final compiler is required'}
New-Item -ItemType Directory -Path $out -Force | Out-Null
$saved=@{};$envKeys=$engineKeys+@('DOTNET_CLI_TELEMETRY_OPTOUT','DOTNET_GENERATE_ASPNET_CERTIFICATE','PYTHONIOENCODING','CYPRESS_INSTALL_BINARY','RATTLE_STUDIO_TEST_WORKSPACE','RATTLE_STUDIO_PUBLISH_DIR','RATTLE_STUDIO_UI_TEST_PORT')
foreach($name in $envKeys){$saved[$name]=[Environment]::GetEnvironmentVariable($name,'Process')}
$results=[Collections.Generic.List[object]]::new()
$utf8=[Text.UTF8Encoding]::new($false)
function Run-Step([string]$label,[scriptblock]$action,[hashtable]$expected=@{}){
    Write-Host "STEP $label"
    $log=Join-Path $out "$label.log"
    $lines=@(& $action 2>&1 | ForEach-Object {"$_"})
    $exit=$LASTEXITCODE
    [IO.File]::WriteAllLines($log,[string[]]$lines,$utf8)
    $lines | Write-Output
    if($exit -ne 0){throw "$label failed ($exit)"}
    foreach($name in $expected.Keys){
        $n=[int]$expected[$name]
        $pattern='^'+[regex]::Escape($name)+" $n PASS $n FAIL 0\s*$"
        if(@($lines | Where-Object {$_ -match $pattern}).Count -ne 1){throw "$label did not report the expected $name $n/$n"}
        $results.Add([ordered]@{suite=$name;passed=$n;total=$n})
    }
}
$complete=$false
Push-Location $root
try {
    $commit=(git rev-parse HEAD).Trim(); if($LASTEXITCODE -ne 0 -or $commit -notmatch '^[0-9a-f]{40}$'){throw 'Git commit unavailable'}
    $dirty=[bool](git status --porcelain);if($LASTEXITCODE -ne 0){throw 'git status failed'}
    $env:DOTNET_CLI_TELEMETRY_OPTOUT='1';$env:DOTNET_GENERATE_ASPNET_CERTIFICATE='false';$env:PYTHONIOENCODING='utf-8';$env:CYPRESS_INSTALL_BINARY='0'
    foreach($name in $engineKeys){[Environment]::SetEnvironmentVariable($name,$null,'Process')}
    Run-Step 'source-identity' {python tests/source_identity_smoke.py} @{'SOURCE IDENTITY TOTAL'=57}
    Run-Step 'build-api' {dotnet build src/RattleStudio.Api -c Release}
    Run-Step 'core' {dotnet run --project tests/RattleStudio.Core.Tests -c Release} @{'TOTAL'=57}
    Run-Step 'vstest' {& .\scripts\test-vstest.ps1} @{'VSTEST INTEGRATION TOTAL'=2}
    Run-Step 'http' {python tests/api_smoke.py} @{'API INTEGRATION TOTAL'=17}
    Run-Step 'workspace' {python tests/workspace_smoke.py} @{'WORKSPACE HTTP TOTAL'=24}
    Push-Location tests/fixtures/framework-js
    try {Run-Step 'fixture-dependencies' {npm ci --no-audit --no-fund}} finally {Pop-Location}
    Run-Step 'framework' {python tests/framework_smoke.py} @{'FRAMEWORK HTTP TOTAL'=11}
    Run-Step 'adapter-readiness' {python tests/adapter_readiness_smoke.py} @{'ADAPTER READINESS TOTAL'=2}
    Run-Step 'maven' {python tests/maven_smoke.py} @{'MAVEN HTTP TOTAL'=5}
    foreach($name in $engineKeys[0..2]){[Environment]::SetEnvironmentVariable($name,$saved[$name],'Process')}
    Run-Step 'antt' {& .\scripts\test-antt.ps1} @{'ANTT INTEGRATION TOTAL'=8;'ANTT HTTP TOTAL'=10}
    foreach($name in $engineKeys[3..7]){[Environment]::SetEnvironmentVariable($name,$saved[$name],'Process')}
    Run-Step 'rattle' {python tests/rattle_api_smoke.py} @{'RATTLE HTTP TOTAL'=9}
    Run-Step 'formal' {python tests/formal_correctness_smoke.py} @{'FORMAL CORRECTNESS TOTAL'=27}
    Run-Step 'loop' {python tests/loop_proof_smoke.py} @{'LOOP PROOF TOTAL'=36}
    Run-Step 'conformance' {python tests/framework_conformance_smoke.py} @{'FRAMEWORK CONFORMANCE TOTAL'=35}
    $evidence=Join-Path $root 'artifacts/contract-evidence-results.json'
    # The smoke overwrites this file in its finally block; bind the result to this run.
    $start=[DateTimeOffset]::UtcNow
    Run-Step 'contract-evidence' {python tests/contract_evidence_smoke.py} @{'CONTRACT EVIDENCE TOTAL'=17}
    if(!(Test-Path -LiteralPath $evidence) -or (Get-Item -LiteralPath $evidence).LastWriteTimeUtc -lt $start.UtcDateTime){throw 'No fresh contract evidence'}
    Copy-Item -LiteralPath $evidence -Destination (Join-Path $out 'contract-evidence-results.json')
    $divisionEvidence=Join-Path $root 'artifacts/euclidean-results.json'
    $start=[DateTimeOffset]::UtcNow
    Run-Step 'euclidean-contract' {python tests/euclidean_contract_smoke.py} @{'EUCLIDEAN CONTRACT TOTAL'=23}
    if(!(Test-Path -LiteralPath $divisionEvidence) -or (Get-Item -LiteralPath $divisionEvidence).LastWriteTimeUtc -lt $start.UtcDateTime){throw 'No fresh division evidence'}
    Copy-Item -LiteralPath $divisionEvidence -Destination (Join-Path $out 'euclidean-results.json')
    $intervalEvidence=Join-Path $root 'artifacts/interval-results.json'
    $start=[DateTimeOffset]::UtcNow
    Run-Step 'interval-contract' {python tests/interval_contract_smoke.py} @{'INTERVAL CONTRACT TOTAL'=24}
    if(!(Test-Path -LiteralPath $intervalEvidence) -or (Get-Item -LiteralPath $intervalEvidence).LastWriteTimeUtc -lt $start.UtcDateTime){throw 'No fresh interval evidence'}
    Copy-Item -LiteralPath $intervalEvidence -Destination (Join-Path $out 'interval-results.json')
    $allocationEvidence=Join-Path $root 'artifacts/allocation-results.json'
    $start=[DateTimeOffset]::UtcNow
    Run-Step 'allocation-contract' {python tests/allocation_contract_smoke.py} @{'ALLOCATION CONTRACT TOTAL'=25}
    if(!(Test-Path -LiteralPath $allocationEvidence) -or (Get-Item -LiteralPath $allocationEvidence).LastWriteTimeUtc -lt $start.UtcDateTime){throw 'No fresh allocation evidence'}
    Copy-Item -LiteralPath $allocationEvidence -Destination (Join-Path $out 'allocation-results.json')
    Run-Step 'cli-evidence' {python tests/cli_evidence_smoke.py} @{'CLI EVIDENCE TOTAL'=71}
    Run-Step 'multiruntime' {python tests/multiruntime_smoke.py} @{'MULTIRUNTIME TOTAL'=14}
    Run-Step 'release-handoff' {python tests/release_handoff_smoke.py} @{'RELEASE HANDOFF TOTAL'=15}
    Push-Location frontend
    try {
        Run-Step 'ui-dependencies' {npm ci --no-audit --no-fund}
        Run-Step 'typecheck' {npm run typecheck}
        Run-Step 'build-ui' {npm run build}
    } finally {Pop-Location}
    $publish=Join-Path $out 'publish'
    Run-Step 'publish' {dotnet publish src/RattleStudio.Api -c Release -o $publish}
    $env:RATTLE_STUDIO_PUBLISH_DIR=$publish
    [Environment]::SetEnvironmentVariable('RATTLE_STUDIO_TEST_WORKSPACE',$null,'Process')
    $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0);$listener.Start()
    try {$env:RATTLE_STUDIO_UI_TEST_PORT=[string]$listener.LocalEndpoint.Port} finally {$listener.Stop()}
    Push-Location frontend
    try {
        Write-Host 'STEP Chrome actual'
        $chromeLog=Join-Path $out 'chrome.json'
        $chromeErr=Join-Path $out 'chrome.stderr.log'
        $output=@(& node node_modules/@playwright/test/cli.js test --reporter=json 2> $chromeErr)
        $exit=$LASTEXITCODE
        [IO.File]::WriteAllLines($chromeLog,[string[]]$output,$utf8)
        if($exit -ne 0){throw 'Chrome tests failed; see chrome.json'}
        $report=Get-Content -LiteralPath $chromeLog -Raw -Encoding UTF8|ConvertFrom-Json
        if($report.stats.expected -ne 19 -or $report.stats.unexpected -ne 0 -or $report.stats.skipped -ne 0 -or $report.stats.flaky -ne 0){throw 'Chrome count differs or tests skipped/flaky'}
        $results.Add([ordered]@{suite='Chrome E2E';passed=19;total=19})
        Write-Output 'Chrome E2E TOTAL 19 PASS 19 FAIL 0'
    } finally {Pop-Location}
    $total=0; foreach($group in $results){$total+=[int]$group.total}
    if($total -ne 508){throw "Unexpected full regression total $total"}
    $complete=$true
    Write-Output "FULL REGRESSION TOTAL $total PASS $total FAIL 0"
} finally {
    $passCount=0;$totalCount=0;foreach($group in $results){$passCount+=[int]$group.passed;$totalCount+=[int]$group.total}; $summary=[ordered]@{schemaVersion=1;commit=$commit;dirty=$dirty;complete=$complete;groups=$results.ToArray();passed=$passCount;total=$totalCount}
    [IO.File]::WriteAllText((Join-Path $out 'summary.json'),($summary|ConvertTo-Json -Depth 5),$utf8)
    foreach($name in $envKeys){[Environment]::SetEnvironmentVariable($name,$saved[$name],'Process')}
    Pop-Location
}
