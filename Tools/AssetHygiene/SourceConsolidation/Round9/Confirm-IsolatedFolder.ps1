# Read-only. Checks one manually selected, exclusive Round 9 folder.
[CmdletBinding()]
param(
 [Parameter(Mandatory)][ValidateSet('Core','Motion','Furniture','Lance')][string]$Group,
 [Parameter(Mandatory)][ValidateSet('quarantine','scratch')][string]$Kind,
 [Parameter(Mandatory)][string]$Folder
)
$ErrorActionPreference='Stop'
$batch='Consolidation-20261231-1316'
$records=Join-Path "F:\FPSGAMEData\ArtProduction\StorageLayout\$batch" $Group
$nas=Join-Path 'Y:\备份\FPSGAME_Consolidation-20261231_1316' $Group
$eligible=Get-Content -LiteralPath (Join-Path $records 'eligible.json') -Raw | ConvertFrom-Json
$base=if($Kind -eq 'scratch'){'D:\FPS3D\FPSGAME\Work'}elseif($Group -eq 'Lance'){'F:\FPSGAMEData\trash'}else{'D:\FPS3D\FPSGAME\trash'}
$expected=Join-Path (Join-Path $base $batch) $Group
if($Folder -cne $expected -or (Resolve-Path -LiteralPath $Folder).Path -cne $expected -or $eligible.group -cne $Group){throw 'Outside approved directory'}
if($Kind -eq 'quarantine' -and $eligible.quarantine -cne $expected){throw 'Wrong quarantine'}
$walk=Get-Item -LiteralPath $Folder -Force
while($walk){if($walk.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Linked parent'};$walk=$walk.Parent}
foreach($prefix in @('','master-','inputs-')){
 $proofPath=Join-Path $records ($prefix+'verified.json')
 $proof=Get-Content -LiteralPath $proofPath -Raw|ConvertFrom-Json
 if($proof.batch -ne $batch -or (Split-Path $proof.archive -Parent) -ne $nas -or
   (Get-Item -LiteralPath $proof.archive).Length -ne $proof.stored -or
   (Get-FileHash -LiteralPath $proofPath).Hash -ne (Get-FileHash -LiteralPath (Join-Path $nas ($prefix+'verified.json'))).Hash -or
   (Get-FileHash -LiteralPath (Join-Path $nas ($prefix+'manifest.json'))).Hash -ne $proof.manifestSHA256){throw 'NAS receipt mismatch'}
}
if((Get-FileHash -LiteralPath $eligible.index).Hash -ne (Get-FileHash -LiteralPath (Join-Path $records 'index.json')).Hash){throw 'Changed edition'}
if($Kind -eq 'quarantine'){
 $batchRecord=Split-Path -Path $records -Parent
 if((Get-FileHash -LiteralPath (Join-Path $batchRecord 'routes-before.json')).Hash -ne (Get-FileHash -LiteralPath (Join-Path $batchRecord 'routes-after.json')).Hash){throw 'Cross-weapon dependency drift'}
 foreach($supplement in @('Donors','Optics')){
  $extra=Join-Path $batchRecord $supplement
  $copy=Join-Path (Split-Path -Path $nas -Parent) $supplement
  $seal=Get-Content -LiteralPath (Join-Path $extra 'inputs-verified.json') -Raw|ConvertFrom-Json
  if($seal.batch -ne $batch -or (Get-Item -LiteralPath (Join-Path $copy 'Inputs.zip')).Length -ne $seal.stored -or
     (Get-FileHash -LiteralPath (Join-Path $copy 'inputs-verified.json')).Hash -ne (Get-FileHash -LiteralPath (Join-Path $extra 'inputs-verified.json')).Hash -or
     (Get-FileHash -LiteralPath (Join-Path $copy 'inputs-manifest.json')).Hash -ne $seal.manifestSHA256){throw 'Changed donor receipt'}
 }
 $plan=Get-Content -LiteralPath (Join-Path $records 'index.json') -Raw |ConvertFrom-Json -AsHashtable
 $support=@{}
 foreach($row in $plan.sources.Values){$support[$row.recipe]=$row.recipe_sha256}
 foreach($entry in $plan.images.GetEnumerator()){$support[$entry.Key]=$entry.Value.sha256}
 foreach($entry in $plan.shared.Values){$support[$entry.source]=$entry.sha256}
 foreach($key in $support.Keys){
  if((Get-FileHash -LiteralPath (Join-Path $eligible.source_anchor $key)).Hash -ne $support[$key]){throw "Changed dependency $key"}
 }
}
$manifest=Get-Content -LiteralPath (Join-Path $records ($Kind+'.json')) -Raw |ConvertFrom-Json -AsHashtable
if($manifest.Count -lt 1){throw 'No manifest'}
$dirs=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
function Register-CaseParent([string]$Relative){
 $parent=Split-Path -Path $Relative -Parent
 while($parent){[void]$dirs.Add($parent);$parent=Split-Path -Path $parent -Parent}
}
foreach($path in $manifest.Keys){Register-CaseParent ($path.Replace('/','\'))}
if($Kind -eq 'scratch' -and $Group -eq 'Furniture'){
 Register-CaseParent 'Trial\SourceAssets\M4Infima\Original\Blender_Source_Files_FreeFpsTemplate\Rigs\AssaultRifle\RIG_AssaultRifle.blend'
}
if($Kind -eq 'scratch' -and $Group -ne 'Lance'){
 $proposed=Get-Content -LiteralPath (Join-Path $records 'ready.json') -Raw|ConvertFrom-Json -AsHashtable
 foreach($path in $proposed.files.Keys){Register-CaseParent ('Stage\'+$path.Replace('/','\'))}
}
$pending=[Collections.Generic.Stack[string]]::new()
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
  if($Kind -eq 'quarantine' -and ((Get-FileHash -LiteralPath $row.live).Hash -ne $row.replacement)){throw "Changed live source $rel"}
  $fd=[IO.File]::Open($item.FullName,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::None)
  try{$h=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($fd))}finally{$fd.Dispose()}
  if($h -ne $row.sha256){throw "Changed evidence $rel"}
  $count++;$allocated+=$row.allocated
 }
}
if($count -ne $manifest.Count -or ($Kind -eq 'quarantine' -and $allocated -ne $eligible.prior)){throw 'Incomplete directory'}
[pscustomobject]@{Path=$expected;Files=$count;Allocated=$allocated;Proof=(Get-FileHash -LiteralPath (Join-Path $records ($Kind+'.json'))).Hash}
