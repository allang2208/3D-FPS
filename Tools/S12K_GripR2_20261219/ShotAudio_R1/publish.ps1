$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(25))}catch [Threading.AbandonedMutexException]{$held=$true;throw 'Previous bridge batch interrupted'}
    if(!$held){throw 'Editor gate busy'}
    # Only new packages, never replace existing audio or overwrite a loaded asset.
    $editor=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'"|Where-Object {
        !$_.CommandLine -or $_.CommandLine.Replace('/','\').Contains("$root\FPSGAME.uproject",[StringComparison]::OrdinalIgnoreCase)
    }
    if($editor){throw 'Existing FPSGAME editor. Use the editor bridge.'}
    & py -3.11 -B "$PSScriptRoot/publish.py"
    if($LASTEXITCODE){throw 'R1 package transfer incomplete'}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
