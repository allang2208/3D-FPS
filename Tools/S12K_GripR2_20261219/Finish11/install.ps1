param([switch]$RestoreFinish10)
$ErrorActionPreference='Stop'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
 try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
 $root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
 $main=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {
   # An unattended multiprocess world-asset commandlet has no resident editor
   # session. Keep the mutex and exact package fingerprints for the transfer.
   $unrelatedWorldImport=$_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match '-Multiprocess' -and $_.CommandLine -match '-run=pythonscript' -and $_.CommandLine.Replace('\','/').Contains('/Tools/WorldGeneration/',[StringComparison]::OrdinalIgnoreCase) -and $_.CommandLine -notmatch 'Saiga12K|S12K'
   !$_.CommandLine -or (!$unrelatedWorldImport -and $_.CommandLine.Replace('/','\').Contains("$root\FPSGAME.uproject",[StringComparison]::OrdinalIgnoreCase))
 }
 if ($main) {throw 'Active FPSGAME main editor requires in-editor publish'}
 $args9=@('-B',"$PSScriptRoot/install.py")
 if ($RestoreFinish10) {$args9+='--restore-finish10'}
 & "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" @args9
 if($LASTEXITCODE){throw 'S12K install incomplete'}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
