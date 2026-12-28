# Sew the closed inner skirt and an open coat on fresh per-edition boards.
param([ValidateSet('draft','cut','board','arrange','sew','solve','yarn')][string]$From='draft')
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$kit=Split-Path $lab -Parent
$root=$env:DN_WORK
$log="$root/Logs"
$py="$env:GARMENTLAB/env/drape/Scripts/python.exe"
$pg="$env:GARMENTLAB/env/patterns/Scripts/python.exe"
$fc="$kit/../DrownedNunR3/fc_api.py"
$d="$root/Overlays/Pattern"
$prior=$env:AFTERNOON_SHELL
$steps=@('draft','cut','board','arrange','sew','solve','yarn')
function Invoke-TidePanel([string]$Stage,[string]$Program,[string[]]$Flags){
    if ($steps.IndexOf($Stage) -lt $steps.IndexOf($From)) {return}
    Write-Output $Stage
    & $Program @Flags *> "$log/$Stage.log"
    $code=$LASTEXITCODE
    Get-Content "$log/$Stage.log" -Tail 4
    if($code){throw "Stopped during $Stage"}
}
if(!$root -or !$env:GARMENTLAB){throw 'Set DN_WORK and GARMENTLAB'}
New-Item -ItemType Directory -Path $log -Force | Out-Null
Invoke-TidePanel draft $py @("$lab/panels.py",'draft')
try{
    $env:DN_WORK=Join-Path $root Overlays
    Invoke-TidePanel cut $pg @("$kit/cut.py")
    Invoke-TidePanel board $py @($fc,"$d/Paper.json",'Board',"$d/MeshOps.json")
    Invoke-TidePanel arrange $py @("$kit/arrange.py")
    Invoke-TidePanel sew $py @($fc,"$d/Placed.json",'Sew',"$d/SewOps.json")
}finally{$env:DN_WORK=$root}
Invoke-TidePanel solve $py @('-u',"$lab/panels.py",'solve')
try{
    $env:AFTERNOON_SHELL='1'
    Invoke-TidePanel yarn $py @("$kit/yarn.py")
}finally{$env:AFTERNOON_SHELL=$prior}
