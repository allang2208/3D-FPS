# Restore the exact original F11 instance when the project has been closed.
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$base=if($env:FPS_ART_PRODUCTION){$env:FPS_ART_PRODUCTION}else{'F:/FPSGAMEData/ArtProduction'}
$dir=Join-Path $base 'S12K_GripR2_20261219/Finish12'
$package='Weapons/Saiga12K/Finish11/MI_Saiga12K_ReceiverCover.uasset'
$out=Join-Path $root "Content/$package"
$src=Join-Path $dir "Before/$package"
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
    $running=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"|Where-Object{
        !$_.CommandLine -or $_.CommandLine.Replace('/','\').Contains("$root\FPSGAME.uproject",[StringComparison]::OrdinalIgnoreCase)
    }
    if($running){throw 'Active editor. Use the bridge and restore.py or wait for the editor to close.'}
    $row=(Get-Content -Raw (Join-Path $dir 'published.json') | ConvertFrom-Json).packages.$package
    if((Get-FileHash -LiteralPath $src).Hash -ne $row.before){throw 'Original backup changed'}
    $active=(Get-FileHash -LiteralPath $out).Hash
    if($active -eq $row.before){return}
    $known=@($row.after)
    if(Test-Path (Join-Path $dir 'restored.json')){
        $known+= (Get-Content -Raw (Join-Path $dir 'restored.json')|ConvertFrom-Json).packages.$package.after
    }
    if($active -notin $known){throw 'Unknown revision, preserving current instance'}
    $temp="$out.cover12-$([Guid]::NewGuid())"
    [IO.File]::Copy($src,$temp,$false)
    if((Get-FileHash -LiteralPath $temp).Hash -ne $row.before -or (Get-FileHash -LiteralPath $out).Hash -ne $active){throw 'Instance or source changed'}
    [IO.File]::Replace($temp,$out,$null)
    [ordered]@{ package=$package;sha256=$row.before;restored=(Get-Date -Format o) }|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $dir 'restored-exact.json') -Encoding utf8
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
