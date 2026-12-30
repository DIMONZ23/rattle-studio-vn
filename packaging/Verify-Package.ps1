[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$PackageRoot)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath($PackageRoot).TrimEnd([char[]]@('\','/'))
if(-not (Test-Path -LiteralPath $root -PathType Container)){throw 'Package directory not found'}
if((Get-Item -LiteralPath $root -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Linked package directory'}
$manifestPath=Join-Path $root 'manifest.json'
if(-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)){throw 'Manifest missing'}
if((Get-Item -LiteralPath $manifestPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Linked manifest'}
$manifest=Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
if($manifest.product -ne 'Rattle Studio VN' -or $manifest.version -notmatch '^\d+\.\d+\.\d+(-[A-Za-z0-9.-]+)?$' -or $manifest.rid -ne 'win-x64' -or $manifest.commit -notmatch '^[0-9a-f]{40}$'){throw 'Invalid package metadata'}
$seen=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
foreach($file in $manifest.files){
    $relative=[string]$file.path
    if([IO.Path]::IsPathRooted($relative) -or $relative.Contains(':') -or $relative -eq 'manifest.json' -or $file.sha256 -notmatch '^[0-9a-fA-F]{64}$'){throw 'Invalid manifest path/hash'}
    $segments=$relative -split '[/\\]'
    if($segments | Where-Object { $_ -eq '.' -or $_ -eq '..' -or -not $_ -or $_.Trim() -ne $_ }){throw 'Invalid manifest path segment'}
    $target=[IO.Path]::GetFullPath((Join-Path $root $relative))
    if(-not $target.StartsWith($root+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Package path escapes root'}
    $cursor=$root
    foreach($segment in $segments){
        $cursor=Join-Path $cursor $segment
        $item=Get-Item -LiteralPath $cursor -Force
        if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Linked package item'}
    }
    if(-not $seen.Add($target)){throw 'Duplicate manifest path'}
    if(-not (Test-Path -LiteralPath $target -PathType Leaf)){throw "Missing package file: $relative"}
    if((Get-Item -LiteralPath $target).Length -ne [long]$file.bytes){throw "Length mismatch: $relative"}
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $file.sha256){throw "SHA256 mismatch: $relative"}
}
if(-not $seen.Contains((Join-Path $root 'app\RattleStudio.Api.exe'))){throw 'Application missing from manifest'}
foreach($item in Get-ChildItem -LiteralPath $root -Recurse -Force){
    if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Linked package item'}
    if(-not $item.PSIsContainer -and $item.FullName -ne $manifestPath -and -not $seen.Contains($item.FullName)){throw 'Unexpected package file'}
}
Write-Output "Verified $($seen.Count) package files: $($manifest.version)"
