[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^\d+\.\d+\.\d+-[A-Za-z0-9.-]+$')][string]$Version,
    [Parameter(Mandatory=$true)][string]$EngineArchive,
    [Parameter(Mandatory=$true)][string]$PreviousArchive
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$engine=(Resolve-Path -LiteralPath $EngineArchive).Path
$previous=(Resolve-Path -LiteralPath $PreviousArchive).Path
$run='acceptance-'+$Version+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8)
$out=Join-Path $root "artifacts/$run"
$utf8=[Text.UTF8Encoding]::new($false)
$envNames=@('RATTLE_STUDIO_PACKAGE_ENGINE_SMOKE','RATTLE_STUDIO_EXPECTED_COMMIT','RATTLE_STUDIO_EXPECTED_EVIDENCE_FILE','RATTLE_STUDIO_EXPECTED_EUCLIDEAN_FILE','RATTLE_STUDIO_EXPECTED_INTERVAL_FILE','RATTLE_STUDIO_EXPECTED_ALLOCATION_FILE','PYTHONIOENCODING')
$saved=@{}
foreach($name in $envNames){$saved[$name]=[Environment]::GetEnvironmentVariable($name,'Process')}
Push-Location $root
try {
    if(git status --porcelain){throw 'Acceptance requires a clean committed checkout'}
    $commit=(git rev-parse HEAD).Trim();if($LASTEXITCODE -ne 0){throw 'Git failed'}
    & .\scripts\Test-FullRegression.ps1 -RunName $run
    $regression=Get-Content -LiteralPath (Join-Path $out 'summary.json') -Raw -Encoding UTF8|ConvertFrom-Json
    if(!$regression.complete -or $regression.dirty -or $regression.commit -ne $commit -or $regression.passed -ne 508 -or $regression.total -ne 508){throw 'Full committed regression required'}
    if((git rev-parse HEAD) -ne $commit -or (git status --porcelain)){throw 'Checkout changed after regression'}
    & .\scripts\New-ReleaseCandidate.ps1 -Version $Version -EngineArchive $engine
    if((git rev-parse HEAD) -ne $commit -or (git status --porcelain)){throw 'Checkout changed after build'}
    $archive=Join-Path $root "artifacts/packages/RattleStudioVN-$Version-win-x64.zip"
    $env:RATTLE_STUDIO_PACKAGE_ENGINE_SMOKE='1'
    $env:RATTLE_STUDIO_EXPECTED_COMMIT=$commit
    $env:RATTLE_STUDIO_EXPECTED_EVIDENCE_FILE=Join-Path $out 'contract-evidence-results.json'
    $env:RATTLE_STUDIO_EXPECTED_EUCLIDEAN_FILE=Join-Path $out 'euclidean-results.json'
    $env:RATTLE_STUDIO_EXPECTED_INTERVAL_FILE=Join-Path $out 'interval-results.json'
    $env:RATTLE_STUDIO_EXPECTED_ALLOCATION_FILE=Join-Path $out 'allocation-results.json'
    $env:PYTHONIOENCODING='utf-8'
    $package=@(& python tests/release_smoke.py $archive $engine 2>&1 | ForEach-Object {"$_"})
    $code=$LASTEXITCODE;[IO.File]::WriteAllLines((Join-Path $out 'package.log'),[string[]]$package,$utf8);$package|Write-Output
    if($code -ne 0 -or @($package|Where-Object {$_ -match '^PACKAGE SMOKE TOTAL 75 PASS 75 FAIL 0\s*$'}).Count -ne 1){throw 'Package acceptance incomplete'}
    $upgrade=@(& python tests/upgrade_smoke.py $previous $archive 2>&1|ForEach-Object {"$_"})
    $code=$LASTEXITCODE;[IO.File]::WriteAllLines((Join-Path $out 'upgrade.log'),[string[]]$upgrade,$utf8);$upgrade|Write-Output
    if($code -ne 0 -or @($upgrade|Where-Object {$_ -match '^UPGRADE SMOKE TOTAL 16 PASS 16 FAIL 0\s*$'}).Count -ne 1){throw 'Upgrade acceptance incomplete'}
    $evidence=@((Get-Content -LiteralPath $env:RATTLE_STUDIO_EXPECTED_EVIDENCE_FILE -Raw -Encoding UTF8|ConvertFrom-Json))|Where-Object { $_.status -eq 'ReferenceProofAndRuntimeMatch' -and $_.replayStatus -eq 'NotRequested'}|Select-Object -First 1
    if(!$evidence.evidenceId){throw 'Evidence missing'}
    $division=@((Get-Content -LiteralPath $env:RATTLE_STUDIO_EXPECTED_EUCLIDEAN_FILE -Raw -Encoding UTF8|ConvertFrom-Json))|Where-Object { $_.status -eq 'ReferenceProofAndRuntimeMatch' -and $_.language -eq 'javascript' -and $_.replayStatus -eq 'NotRequested'}|Select-Object -First 1
    if(!$division.evidenceId){throw 'Euclidean evidence missing'}
    $interval=@((Get-Content -LiteralPath $env:RATTLE_STUDIO_EXPECTED_INTERVAL_FILE -Raw -Encoding UTF8|ConvertFrom-Json))|Where-Object { $_.status -eq 'ReferenceProofAndRuntimeMatch' -and $_.language -eq 'javascript' -and $_.replayStatus -eq 'NotRequested'}|Select-Object -First 1
    if(!$interval.evidenceId){throw 'Interval evidence missing'}
    $allocation=@((Get-Content -LiteralPath $env:RATTLE_STUDIO_EXPECTED_ALLOCATION_FILE -Raw -Encoding UTF8|ConvertFrom-Json))|Where-Object { $_.status -eq 'ReferenceProofAndRuntimeMatch' -and $_.language -eq 'javascript' -and $_.replayStatus -eq 'NotRequested'}|Select-Object -First 1
    if(!$allocation.evidenceId){throw 'Allocation evidence missing'}
    if((git rev-parse HEAD) -ne $commit -or (git status --porcelain)){throw 'Checkout changed after package and upgrade tests'}
    $summary=[ordered]@{schemaVersion=1;commit=$commit;version=$Version;regressionPassed=508;packagePassed=75;upgradePassed=16;archiveSha256=(Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant();engineSha256=(Get-FileHash -LiteralPath $engine -Algorithm SHA256).Hash.ToLowerInvariant();evidenceId=$evidence.evidenceId;euclideanEvidenceId=$division.evidenceId;intervalEvidenceId=$interval.evidenceId;allocationEvidenceId=$allocation.evidenceId;complete=$true}
    [IO.File]::WriteAllText((Join-Path $out 'acceptance.json'),($summary|ConvertTo-Json),$utf8)
    try {
        & python scripts/prepare-release-handoff.py --acceptance-dir $out --windows-zip $archive --engine-archive $engine --out (Join-Path $out 'release-handoff')
        if($LASTEXITCODE -ne 0){throw 'Release handoff incomplete'}
    } catch {
        $summary.complete=$false
        [IO.File]::WriteAllText((Join-Path $out 'acceptance.json'),($summary|ConvertTo-Json),$utf8)
        throw
    }
    Write-Output "ACCEPTANCE COMPLETE: 508 regression, 75 package, 16 upgrade; local handoff. $out"
} finally {
    foreach($name in $envNames){[Environment]::SetEnvironmentVariable($name,$saved[$name],'Process')}
    Pop-Location
}
