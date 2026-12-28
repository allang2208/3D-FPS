# The lease covers UE startup, importing, saving and shutdown. No attempt to queue from inside UE.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ScriptPath,
    [string[]]$Options=@(),
    [string]$EngineRoot='E:/Program Files (x86)/UE_5.8',
    [string]$ProjectFile,
    [string]$OutputPath,
    [ValidateRange(1,1440)][int]$WaitMinutes=120,
    [switch]$FromPython
)
$ErrorActionPreference='Stop'
$source=Get-Item -LiteralPath $ScriptPath
if ($source.PSIsContainer -or $source.Extension -ne '.py') {throw 'Expected a readable .py file.'}
if ($FromPython) {
    $Options=@($env:FPSGAME_UEPY_OPTIONS | ConvertFrom-Json)
    $env:FPSGAME_UEPY_OPTIONS=$null
}
if ($Options -match '^(-script=|-run=|-project=|.+\.uproject$)') {throw 'Only one project and Python entry are allowed.'}
$ueArgs=@('-run=pythonscript',("-script="+$source.FullName),'-NoLiveCoding','-NoAssetRegistryCacheWrite','-NoSound','-NoTurnkey','-NoAutoSDK','-Multiprocess')+$Options
& "$PSScriptRoot/Invoke-UEHeavy.ps1" -ProjectFile $ProjectFile -EngineRoot $EngineRoot -OutputPath $OutputPath -CommandletArguments $ueArgs -AssetMutex -WaitMinutes $WaitMinutes -AllEditors
exit $LASTEXITCODE
