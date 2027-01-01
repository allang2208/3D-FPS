# Offline preflight or verification of the actual Cook + Stage receipts.
function Confirm-FpsRuntimeMaps {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$EngineRoot,
        [Parameter(Mandatory)][string]$OutFile,
        [string]$Requested='',
        [string]$Referenced='',
        [string]$Manifest='',
        [string]$Native='',
        [string]$Scope=''
    )
    $python=Join-Path $EngineRoot 'Engine/Binaries/ThirdParty/Python3/Win64/python.exe'
    $options=@('-B','-X','utf8',"$PSScriptRoot/Audit/runtime_maps.py",'--out',$OutFile)
    if ($Requested) { $options += @('--maps',$Requested) }
    if ($Referenced) { $options += @('--referenced',$Referenced) }
    if ($Manifest) { $options += @('--manifest',$Manifest) }
    if ($Native -or $Scope) {
        if (!$Native -or !$Scope -or !$Manifest -or !$Referenced) { throw 'Incomplete map verification inputs.' }
        $options += @('--native',$Native,'--ticket',$Scope)
    }
    & $python @options | Out-Host
    if ($LASTEXITCODE -ne 0 -or ![IO.File]::Exists($OutFile)) { throw "Runtime world coverage failed. See $OutFile" }
}
