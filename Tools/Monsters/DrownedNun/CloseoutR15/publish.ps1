param([string]$Data='F:/FPSGAMEData')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../..").Path
$batch="$Data/ArtProduction/DrownedNun/20261222-CloseoutR15"
$copy="$batch/Peers/FPSGAME"
$receipt=Get-Content -LiteralPath "$batch/Previous/manifest.json" -Raw|ConvertFrom-Json
$checks=Get-Content -LiteralPath "$batch/Final.json" -Raw|ConvertFrom-Json
$pre=Get-Content -LiteralPath "$batch/Read.json" -Raw|ConvertFrom-Json
foreach($id in 'DrownedNun','BriarHood'){
    $sk="SK_$id"
    $test=$checks.$id.mesh.$sk
    $original=$pre.$id.mesh.$sk
    if($test.nanite -or $test.rt -or $test.lod -ne 3 -or $test.bones -ne $original.bones -or $test.verts[0] -ne $original.verts[0] -or $test.physics -ne $original.physics -or $test.skeleton -ne $original.skeleton -or
        ($test.slots|ConvertTo-Json -Compress) -ne ($original.slots|ConvertTo-Json -Compress)){throw "Base mismatch $id"}
    if(($checks.$id.anim|ConvertTo-Json -Compress) -ne ($pre.$id.anim|ConvertTo-Json -Compress)){throw "Clip mismatch $id"}
}
if($checks.DrownedNun.mesh.SK_DrownedNun.actual -notlike '19 18 6|198076 118890 11 6 0|*' -or
   $checks.BriarHood.mesh.SK_BriarHood.actual -notlike '20 18 0|197705 151524 2 0 0|*'){throw 'Physical asset or cloth mismatch'}
$bolt=$checks.DrownedNun.mesh.SM_DN_Lance
if($bolt.tris[0] -ne 8102 -or $bolt.nanite -or $bolt.lod -ne 3 -or $bolt.collision){throw 'Check lance'}
$paths=@('BriarHood/LOD_BriarHood_DistanceR15','DrownedNun/LOD_DrownedNun_DistanceR15','DrownedNun/Water/SM_DN_Lance','BriarHood/SK_BriarHood','DrownedNun/SK_DrownedNun')
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
    if(Get-CimInstance Win32_Process|Where-Object {$_.Name -like 'UnrealEditor*' -and $_.CommandLine -match 'D:[/\\]FPS3D[/\\]FPSGAME[/\\]FPSGAME.uproject'}){throw 'Live formal project. Keep disk state.'}
    $items=foreach($p in $paths){
        $path="Content/Monsters/$p.uasset"
        $source="$copy/$path";$target="$root/$path"
        $expected=($receipt|Where-Object {$_.file -eq $path}).sha256
        if($expected){
            if((Get-FileHash -LiteralPath $target).Hash -ne $expected){throw "Parallel edit: $path"}
        }elseif(Test-Path -LiteralPath $target){throw "Protect new file: $path"}
        [ordered]@{file=$path;from=$source;old=$expected;sha256=(Get-FileHash -LiteralPath $source).Hash;bytes=(Get-Item -LiteralPath $source).Length}
    }
    foreach($item in $items){
        $target="$root/$($item.file)"
        [IO.File]::Copy($item.from,$target,[bool]$item.old)
        if((Get-FileHash -LiteralPath $target).Hash -ne $item.sha256){throw "Transfer error $target"}
    }
    $items|ConvertTo-Json -Depth 3|Set-Content -LiteralPath "$batch/installed.json" -Encoding utf8
    Write-Host "Published $($items.Count) scoped packages"
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
