[CmdletBinding()]
param([string]$InstallRoot=(Join-Path $env:LOCALAPPDATA 'RattleStudioVN'))
$ErrorActionPreference='Stop'
& (Join-Path $PSScriptRoot 'Verify-Package.ps1') -PackageRoot $PSScriptRoot
$manifest=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'manifest.json') -Raw | ConvertFrom-Json
if(-not [IO.Path]::IsPathRooted($InstallRoot)){throw 'Use an absolute install directory'}
$root=[IO.Path]::GetFullPath($InstallRoot).TrimEnd([char[]]@('\','/'))
if($root -eq [IO.Path]::GetPathRoot($root).TrimEnd([char[]]@('\','/'))){throw 'Choose a dedicated directory, not a drive root'}
if(-not (Test-Path -LiteralPath $root)){New-Item -ItemType Directory -Path $root -ErrorAction Stop|Out-Null}
if((Get-Item -LiteralPath $root -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Linked install root'}
$versions=Join-Path $root 'versions'
if(-not (Test-Path -LiteralPath $versions)){New-Item -ItemType Directory -Path $versions|Out-Null}
$workspace=Join-Path $root 'workspaces'
if(-not (Test-Path -LiteralPath $workspace)){New-Item -ItemType Directory -Path $workspace|Out-Null}
foreach($folder in @($versions,$workspace)){
    $item=Get-Item -LiteralPath $folder -Force
    if(-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Expected ordinary local directory'}
}
$destination=Join-Path $versions $manifest.version
if(Test-Path -LiteralPath $destination){throw "Version already installed: $destination (not overwritten)"}
$stage=Join-Path $versions ('.install-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage -ErrorAction Stop|Out-Null
foreach($item in Get-ChildItem -LiteralPath $PSScriptRoot -Force){
    Copy-Item -LiteralPath $item.FullName -Destination $stage -Recurse -ErrorAction Stop
}
& (Join-Path $stage 'Verify-Package.ps1') -PackageRoot $stage
$resolvedStage=(Resolve-Path -LiteralPath $stage).Path
$resolvedVersions=(Resolve-Path -LiteralPath $versions).Path.TrimEnd([char[]]@('\','/'))
if(-not $resolvedStage.StartsWith($resolvedVersions+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or -not $destination.StartsWith($resolvedVersions+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Installation path escapes version directory'}
[IO.Directory]::Move($resolvedStage,$destination)
Write-Output "Installed version $($manifest.version) at $destination"
Write-Output "Workspace preserved at $workspace"
Write-Output "Start: powershell -File `"$destination\Start-Studio.ps1`""
