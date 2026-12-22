param([string]$Data='F:/FPSGAMEData')
$ErrorActionPreference='Stop'
$prod="$Data/ArtProduction/DrownedNun/20261222-Integration"
$content=(Resolve-Path "$PSScriptRoot/../../../Content").Path
$src="$prod/Author/Content/Monsters/DrownedNun"
$dst="$content/Monsters/DrownedNun"
$receipt=Get-Content "$prod/import.json" -Raw|ConvertFrom-Json
if ($receipt.root -ne '/Game/Monsters/DrownedNun' -or $receipt.clips.psobject.Properties.Name.Count -ne 10){throw 'Missing import receipt'}
if (Test-Path -LiteralPath $dst){throw 'Existing release is protected'}
$files=Get-ChildItem $src -File -Recurse|Where-Object {$_.Extension -in '.uasset','.ubulk','.uexp','.uptnl'}
$records=foreach($f in $files){
    $name=[System.IO.Path]::GetRelativePath($src,$f.FullName)
    $dest=Join-Path $dst $name
    [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($dest)) | Out-Null
    [System.IO.File]::Copy($f.FullName,$dest,$false)
    [ordered]@{path=$name;bytes=$f.Length;source_sha256=(Get-FileHash -LiteralPath $f.FullName).Hash}
}
[ordered]@{path='/Game/Monsters/DrownedNun';batch='Game_R11';staged=$src;files=$records} | ConvertTo-Json -Depth 5 | Set-Content "$prod/installed.json" -Encoding utf8
Write-Output "$($records.Count) files installed at $dst"
