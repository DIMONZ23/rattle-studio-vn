[CmdletBinding()]
param([Parameter(Mandatory=$true)][ValidatePattern('^\d+\.\d+\.\d+(-[A-Za-z0-9.-]+)?$')][string]$Version,[string]$EngineArchive)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    $env:DOTNET_CLI_TELEMETRY_OPTOUT='1'
    $env:DOTNET_GENERATE_ASPNET_CERTIFICATE='false'
    $commit=(git rev-parse HEAD).Trim()
    if($LASTEXITCODE -ne 0 -or $commit -notmatch '^[0-9a-f]{40}$'){throw 'Invalid git commit'}
    if(git status --porcelain){throw 'Commit all intended source changes before packaging'}
    if((dotnet --version).Trim() -notlike '10.0.4*'){throw 'Use the pinned .NET 10 SDK from global.json'}
    $engineReference=$null
    if($EngineArchive){
        $resolved=(Resolve-Path -LiteralPath $EngineArchive).Path
        $engineJson=python scripts/verify-engine-bundle.py $resolved
        if($LASTEXITCODE -ne 0){throw 'Engine archive verification failed'}
        $engineReference=$engineJson|ConvertFrom-Json
    }
    $packages=Join-Path $root 'artifacts\packages'
    if(-not (Test-Path -LiteralPath $packages)){New-Item -ItemType Directory -Path $packages|Out-Null}
    $name="RattleStudioVN-$Version-win-x64"
    $package=Join-Path $packages $name
    $archive="$package.zip"
    if((Test-Path -LiteralPath $package) -or (Test-Path -LiteralPath $archive)){throw 'Package already exists; use a new candidate version'}
    New-Item -ItemType Directory -Path $package|Out-Null
    Push-Location frontend
    try {
        npm ci --no-audit --no-fund
        if($LASTEXITCODE -ne 0){throw 'npm ci failed'}
        npm run typecheck
        if($LASTEXITCODE -ne 0){throw 'Typecheck failed'}
        npm run build
        if($LASTEXITCODE -ne 0){throw 'Frontend build failed'}
    } finally {Pop-Location}
    dotnet publish src/RattleStudio.Api -c Release -r win-x64 --self-contained true -p:RuntimeFrameworkVersion=10.0.16 -o "$package\app"
    if($LASTEXITCODE -ne 0){throw 'Self-contained publish failed'}
    if(-not (Test-Path -LiteralPath "$package\app\RattleStudio.Api.exe")){throw 'Apphost missing'}
    foreach($name in @('Install.ps1','Start-Studio.ps1','Verify-Package.ps1','README.md')){
        Copy-Item -LiteralPath (Join-Path $root "packaging\$name") -Destination $package -ErrorAction Stop
    }
    if($engineReference){
        Copy-Item -LiteralPath (Join-Path $root 'packaging\ENGINE-README.md') -Destination $package -ErrorAction Stop
    }
    $files=@(Get-ChildItem -LiteralPath $package -Recurse -File -Force | Sort-Object FullName | ForEach-Object {
        [ordered]@{path=$_.FullName.Substring($package.Length+1).Replace('\','/');bytes=$_.Length;sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower()}
    })
    $manifest=[ordered]@{product='Rattle Studio VN';version=$Version;commit=$commit;rid='win-x64';runtime='10.0.16';selfContained=$true;engineBundled=$false;kind='candidate';files=$files}
    if($engineReference){$manifest["engineArtifact"]=$engineReference}
    [IO.File]::WriteAllText((Join-Path $package 'manifest.json'),($manifest|ConvertTo-Json -Depth 6),[Text.UTF8Encoding]::new($false))
    & (Join-Path $package 'Verify-Package.ps1') -PackageRoot $package
    Compress-Archive -Path "$package\*" -DestinationPath $archive -CompressionLevel Optimal -ErrorAction Stop
    $hash=(Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLower()
    [IO.File]::WriteAllText("$archive.sha256","$hash  $([IO.Path]::GetFileName($archive))`n",[Text.UTF8Encoding]::new($false))
    Write-Output "Candidate ZIP: $archive"
    Write-Output "SHA256: $hash"
} finally {Pop-Location}
