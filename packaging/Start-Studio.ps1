[CmdletBinding()]
param([string]$WorkspaceRoot,[ValidateRange(1024,65535)][int]$Port=7215)
$ErrorActionPreference='Stop'
& (Join-Path $PSScriptRoot 'Verify-Package.ps1') -PackageRoot $PSScriptRoot
if([string]::IsNullOrWhiteSpace($WorkspaceRoot)){
    $parent=Split-Path -Parent $PSScriptRoot
    $base=if((Split-Path -Leaf $parent) -eq 'versions'){Split-Path -Parent $parent}else{Join-Path $env:LOCALAPPDATA 'RattleStudioVN'}
    $WorkspaceRoot=Join-Path $base 'workspaces'
}
if(-not [IO.Path]::IsPathRooted($WorkspaceRoot)){throw 'WorkspaceRoot must be absolute'}
$workspace=[IO.Path]::GetFullPath($WorkspaceRoot)
if(-not (Test-Path -LiteralPath $workspace)){New-Item -ItemType Directory -Path $workspace -ErrorAction Stop|Out-Null}
$item=Get-Item -LiteralPath $workspace -Force
if(-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Workspace must be an ordinary directory'}
$env:RATTLE_STUDIO_WORKSPACE_ROOT=$workspace
$env:RATTLE_STUDIO_PORT=[string]$Port
Write-Output "Studio local: http://127.0.0.1:$Port"
Write-Output "Workspace: $workspace"
Write-Output "Press Ctrl+C to stop. Use a different -Port if the port is occupied."
Push-Location (Join-Path $PSScriptRoot 'app')
try { & (Join-Path (Get-Location) 'RattleStudio.Api.exe'); if($LASTEXITCODE -ne 0){throw "Studio exited with code $LASTEXITCODE"} }
finally { Pop-Location }
