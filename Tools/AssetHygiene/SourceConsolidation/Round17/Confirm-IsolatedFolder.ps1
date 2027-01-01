# Read-only manual gate. Does not alter a directory.
[CmdletBinding()]
param(
 [Parameter(Mandatory)][ValidateSet('AKM','A762')][string]$Group,
 [Parameter(Mandatory)][ValidateSet('DiskD','DiskF','scratch')][string]$Kind,
 [Parameter(Mandatory)][string]$Folder
)
$ErrorActionPreference='Stop'
$batch='RifleCloseout-20261231-2105'
$records="F:\FPSGAMEData\ArtProduction\StorageLayout\$batch\$Group"
$eligible=Get-Content -LiteralPath (Join-Path $records 'eligible.json') -Raw|ConvertFrom-Json -AsHashtable
$base=if($Kind -eq 'DiskF'){'F:\FPSGAMEData\trash'}elseif($Kind -eq 'DiskD'){'D:\FPS3D\FPSGAME\trash'}else{'D:\FPS3D\FPSGAME\Work'}
$expected=Join-Path (Join-Path $base $batch) $Group
if($Folder -cne $expected -or (Resolve-Path -LiteralPath $Folder).Path -cne $expected -or $eligible.group -cne $Group -or $eligible[$Kind] -cne $expected -or $eligible.batch -cne $batch){throw 'Unexpected directory'}
$walk=Get-Item -LiteralPath $Folder -Force
while($walk){if($walk.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Linked parent'};$walk=$walk.Parent}
& 'python.exe' -B -X utf8 (Join-Path $PSScriptRoot 'proof17.py') $Group $Kind
if($LASTEXITCODE -ne 0){throw 'Evidence or identity mismatch'}
$manifest=Get-Content -LiteralPath (Join-Path $records ($Kind+'.json')) -Raw |ConvertFrom-Json -AsHashtable
if($manifest.Count -lt 1){throw 'No manifest'}
$dirs=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
function Register-CaseParent([string]$Relative){
 $parent=Split-Path -Path $Relative -Parent
 while($parent){[void]$dirs.Add($parent);$parent=Split-Path -Path $parent -Parent}
}
foreach($path in $manifest.Keys){Register-CaseParent ($path.Replace('/','\'))}

$pending=[Collections.Generic.Stack[string]]::new()
if($Group -eq 'AKM' -and $Kind -eq 'scratch'){[void]$dirs.Add('DraftImport\Models')}
$pending.Push($Folder)
$count=0
$allocated=[long]0
while($pending.Count){
 $p=$pending.Pop()
 foreach($item in Get-ChildItem -LiteralPath $p -Force){
  $rel=[IO.Path]::GetRelativePath($Folder,$item.FullName)
  if($rel.StartsWith('..') -or $item.LinkType -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw "Unexpected link $rel"}
  if($item.PSIsContainer){if(!$dirs.Contains($rel)){throw "Unknown subfolder $rel"};$pending.Push($item.FullName);continue}
  $row=$manifest[$rel.Replace('\','/')]
  if(!$row -or $item.Length -ne $row.bytes -or $item.IsReadOnly -or $row.links -ne 1){throw "Changed or extra file $rel"}
  if((Get-Item -LiteralPath $item.FullName -Stream *|Where-Object {$_.Stream -ne ':$DATA'})){throw "Unexpected stream $rel"}
  if($Kind -ne 'scratch' -and $row.kind -ne 'prior' -and (Test-Path -LiteralPath $row.original)){throw "Original path was repopulated $rel"}
  $fd=[IO.File]::Open($item.FullName,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::None)
  try{$h=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($fd))}finally{$fd.Dispose()}
  if($h -ne $row.sha256){throw "Changed evidence $rel"}
  $count++;$allocated+=$row.allocated
 }
}
if($count -ne $manifest.Count -or $allocated -ne $eligible.allocations[$Kind]){throw 'Incomplete directory'}
[pscustomobject]@{Path=$expected;Files=$count;Allocated=$allocated;Proof=(Get-FileHash -LiteralPath (Join-Path $records ($Kind+'.json'))).Hash}
