$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(5))}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'Editor bridge busy'}
    $usingProject=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {!$_.CommandLine -or $_.CommandLine -match 'FPSGAME\.uproject|D:[\\/]FPS3D[\\/]FPSGAME[\\/]'}
    if($usingProject){throw "Project in use: $($usingProject.ProcessId -join ',')"}
    & 'python.exe' -B -X utf8 "$PSScriptRoot/publish.py"
    exit $LASTEXITCODE
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
