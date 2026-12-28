# Fresh battle edition. Run once for a new output, or continue from a named stage.
param([ValidateSet('draft','cut','board','arrange','sew','overlay','sculpt','weave')][string]$From='draft',[switch]$Contour)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
if ($Contour){$lab=(Resolve-Path "$PSScriptRoot/../Contour").Path}
$kit=Split-Path $lab -Parent
$root=$env:DN_WORK
$log="$root/Logs"
$py="$env:GARMENTLAB/env/drape/Scripts/python.exe"
$pg="$env:GARMENTLAB/env/patterns/Scripts/python.exe"
$fc="$kit/../DrownedNunR3/fc_api.py"
$d="$root/Overlays/Pattern"
$prior=$env:AFTERNOON_SHELL
$steps=@('draft','cut','board','arrange','sew','overlay','sculpt','weave')
function Invoke-Needlework([string]$Stage,[string]$Program,[string[]]$Flags){
    if ($steps.IndexOf($Stage) -lt $steps.IndexOf($From)) {return}
    Write-Output $Stage
    & $Program @Flags *> "$log/$Stage.log"
    $code=$LASTEXITCODE
    Get-Content "$log/$Stage.log" -Tail 3
    if($code){throw "Stopped during $Stage"}
}
if(!$root -or !$env:GARMENTLAB){throw 'Set DN_WORK and GARMENTLAB to this edition and the installed tool directory'}
New-Item -ItemType Directory -Path $log -Force | Out-Null
Invoke-Needlework draft $py @("$lab/fit.py",'draft')
try{
    $env:DN_WORK=Join-Path $root Overlays
    Invoke-Needlework cut $pg @("$kit/cut.py")
    Invoke-Needlework board $py @($fc,"$d/Paper.json",'Board',"$d/MeshOps.json")
    Invoke-Needlework arrange $py @("$kit/arrange.py")
    Invoke-Needlework sew $py @($fc,"$d/Placed.json",'Sew',"$d/SewOps.json")
}finally{$env:DN_WORK=$root}
Invoke-Needlework overlay $py @('-u',"$lab/fit.py",'overlay')
Invoke-Needlework sculpt $py @('-u',"$lab/fit.py",'sculpt')
try{
    $env:AFTERNOON_SHELL='1'
    Invoke-Needlework weave $py @("$kit/yarn.py")
}finally{$env:AFTERNOON_SHELL=$prior}
