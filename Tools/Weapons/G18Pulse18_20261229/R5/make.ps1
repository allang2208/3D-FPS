[CmdletBinding()]
param(
    [string]$Python = "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe",
    [string]$Blender = 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'
)
$ErrorActionPreference='Stop'
foreach ($file in @('design.py','plate.py','b_shell.py','bake.py','b_finish.py','b_rigs.py','b_alignment.py')) {
    $p=Join-Path $PSScriptRoot $file
    if ($file.StartsWith('b_')) {
        & $Blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python $p
    } else {
        & $Python -u $p
    }
    if ($LASTEXITCODE -ne 0) { throw "Stopped at $file" }
}
