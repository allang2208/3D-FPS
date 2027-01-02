# Only produces an independent R1 candidate. Shared book scripts and current artwork are read-only.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateNotNullOrEmpty()][string]$OutputRoot,
    [string]$Blender = 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
    [string]$Python = "$env:USERPROFILE/AppData/Local/Programs/Python/Python311/python.exe"
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$kit = Join-Path $project 'Tools/Items/EquipmentBlueprint'
$destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
$prepare = @'
from pathlib import Path
from hashlib import sha256
import os, sys

project = Path(sys.argv[1]).resolve(strict=True)
requested = Path(sys.argv[2])
out = requested.resolve()
if requested != out or os.path.lexists(requested):
    raise FileExistsError("A new path without links is required: " + str(requested))
for folder in ("Content", "SourceAssets", "Tools", "Config"):
    if out.is_relative_to((project/folder).resolve()):
        raise ValueError("Choose a work directory outside production: " + str(out))
# The R1 kit is shared with BK-FOLIO-R01. Never change it from this wrapper.
required = {
    "Tools/Items/EquipmentBlueprint/folio.py": "f13294c241a5ea4237e6011afb5017c86db5eb5bff48e4e712f636702ff398b0",
    "Tools/Items/EquipmentBlueprint/stocks.py": "061b22facaba8039bed59d833f21796d184d3631e1fd0a1b38201f4839108bfd",
    "Tools/Items/EquipmentBlueprint/icon.py": "01a76d81c5060744a3cc36987987e437a1dc907e786cb10e544925249ff974d2",
    "Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf": "d7a98ff8898087f019e5617d026c3f83158926ec9e657184920dc4bc7d7d97c8",
}
for relative, digest in required.items():
    if sha256((project/relative).read_bytes()).hexdigest() != digest:
        raise RuntimeError("Shared R1 input changed: " + relative)
cover = (project/"SourceAssets/AfternoonNotebook/20261226-R1/Artwork/Cover.png").read_bytes()
if sha256(cover).hexdigest() != "1f4cf8fb376be607a627e2c280f4bdb758e878daf96b308607e680850eafb98f":
    raise RuntimeError("Cover differs from R1")
out.mkdir(parents=True, exist_ok=False)
(out/"Artwork").mkdir()
with (out/"Artwork/Cover.png").open("xb") as stream:
    stream.write(cover)
'@
$prepare | & $Python -I -B -X utf8 - $project $destination
if ($LASTEXITCODE) { throw 'Cannot create R1 candidate' }
& $Python -I -B -X utf8 (Join-Path $kit 'stocks.py') $destination --afternoon
if ($LASTEXITCODE) { throw 'Binding material creation failed' }
foreach ($step in 'folio.py','icon.py') {
    & $Blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python (Join-Path $kit $step) -- $destination --afternoon
    if ($LASTEXITCODE) { throw "Book production failed at $step" }
}
Write-Output "AfternoonNotebook candidate saved in $destination"
