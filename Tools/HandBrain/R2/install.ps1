param([string]$Engine = 'E:/Program Files (x86)/UE_5.8',[int[]]$IndependentCommandlets=@())
$ErrorActionPreference='Stop'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$project=Join-Path $projectRoot 'FPSGAME.uproject'
$batch='F:/FPSGAMEData/ArtProduction/HandBrain/CombatR2_20261226'
$deadline=(Get-Date).AddMinutes(12)
do {
    $waiting=$false
    $editors=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"
    foreach($proc in $editors) {
        # Scope exceptions are single-run PIDs for disjoint, non-interactive asset batches.
        if($IndependentCommandlets -contains $proc.ProcessId -and $proc.Name -eq 'UnrealEditor-Cmd.exe' -and
            $proc.CommandLine -match '-run=pythonscript' -and $proc.CommandLine -notmatch 'HandBrain|SoftCorpse') {continue}
        if(!$proc.CommandLine -or $proc.CommandLine.Replace('/','\') -like "*$project*" -or
            $proc.CommandLine -notmatch '(?i)[a-z]:[\\/].+\.uproject' -or $proc.CommandLine -match 'HandBrain') {
            if($proc.Name -ne 'UnrealEditor-Cmd.exe' -or (Get-Date) -gt $deadline) {throw 'Main project or HandBrain is in use.'}
            $waiting=$true
        }
    }
    if($waiting){Start-Sleep -Seconds 6}
} while($waiting)
$pre=Join-Path $batch 'Before'
New-Item -ItemType Directory -Force -Path $pre | Out-Null
$files=@('Monsters/HandBrain/BP_HandBrain.uasset','Monsters/SoftCorpseV1/HandBrain/SK_HandBrain_SoftCorpse.uasset')
foreach($relative in $files){
    $original=Join-Path $projectRoot "Content/$relative"
    $backup=Join-Path $pre $relative
    if(!(Test-Path -LiteralPath $backup)){
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $backup) | Out-Null
        Copy-Item -LiteralPath $original -Destination $backup
    }
}
$log=Join-Path $batch ("Import-"+(Get-Date -Format 'yyyyMMdd-HHmmss')+".log")
$scriptFile=Join-Path $PSScriptRoot 'install.py'
$cmd=Join-Path $Engine 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
& $cmd $project -run=pythonscript "-script=$scriptFile" -unattended -nullrhi -nosound -nop4 -nosplash -NoLiveCoding -NoAssetRegistryCacheWrite -NoPythonPipInstall -NoAutoCompile -NoCompile -NoShaderCompile "-abslog=$log" -stdout -FullStdOutLogOutput |
    Where-Object { $_ -match 'HB_R2_|LogPython: Error|Fatal error|Error: .*HandBrain|LogWindows: Error|LogInit: Display: (Success|Failure)' }
exit $LASTEXITCODE
