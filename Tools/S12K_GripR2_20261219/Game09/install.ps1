param([switch]$RestoreV7)
$ErrorActionPreference='Stop'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
 try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
 $root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
 $main=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {
   !$_.CommandLine -or $_.CommandLine.Replace('/','\').Contains("$root\FPSGAME.uproject",[StringComparison]::OrdinalIgnoreCase)
 }
 if ($main) {throw 'Active FPSGAME main editor requires in-editor publish'}
 $args9=@('-B',"$PSScriptRoot/install.py")
 if ($RestoreV7) {$args9+='--restore-v7'}
 & "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" @args9
 if($LASTEXITCODE){throw 'S12K install incomplete'}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
