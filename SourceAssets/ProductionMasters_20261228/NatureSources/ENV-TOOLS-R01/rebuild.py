"""Build the eight scoped compatibility entries into a new folder only."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
HEAD = """$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
"""
BUILD = """param([string[]]$Targets=@('FPSGAMEEditor'))
""" + HEAD + """if ($Targets.Count -ne 1 -or $Targets[0] -ne 'FPSGAMEEditor') {
    throw 'This entry builds FPSGAMEEditor only. Use the packaging queue for Game builds.'
}
& (Join-Path $project 'Tools/Build/Build-Editor.ps1')
"""
CAPTURE = """param([string]$Batch)
""" + HEAD + """# Compatibility argument only. Do not overwrite the original capture receipts.
& (Join-Path $project 'Tools/Build/Build-Editor.ps1')
"""
ECOLOGY = r"""param([Parameter(Mandatory)][string]$ScriptName)
""" + HEAD + r"""$requested = $ScriptName.Replace('\','/')
if ($requested -notmatch '^Tools/WorldGeneration/[A-Za-z0-9_]+\.py$') {
    throw 'Use an existing project-relative Tools/WorldGeneration/<script>.py entry.'
}
$entry = Get-Item -LiteralPath (Join-Path $project $requested) -ErrorAction Stop
if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'A physical authoring script is required.'
}
& (Join-Path $project 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath $entry.FullName -Options @('-nullrhi')
"""
POCKET = """param([string]$ScriptName='read_palette.py')
""" + HEAD + """if ($ScriptName -notin @('capture_inputs.py','read_palette.py')) {
    throw 'This historical entry only reads the current palette.'
}
& (Join-Path $project 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath (Join-Path $PSScriptRoot 'read_palette.py') -Options @('-nullrhi')
"""
PALETTE = '''"""Capture palette paths without editing the palette or reusing the historical receipt."""
from datetime import datetime
import json
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
project = here.parents[1]
sys.path.insert(0, str(project / 'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=False)
import unreal as u

palette = u.load_asset('/Game/WorldGeneration/TemperateHills/DA_TemperateHillsStreaming')
fields = ('trees', 'forest_saplings', 'forest_shrubs', 'forest_ferns', 'shrubs', 'grass',
          'grass_accents', 'meadow_flowers', 'river_ground_cover', 'river_reeds',
          'river_bank_grasses', 'river_understory', 'backdrop_trees')
now = datetime.now().astimezone()
report = dict(asset=palette.get_path_name(), game_run=False, assets_saved=False,
              finished_at=now.isoformat(),
              fields={name: [obj.get_path_name() for obj in palette.get_editor_property(name)]
                      for name in fields})
output = project / 'Work' / 'HillsRainforestPocket' / now.strftime('%Y%m%d-%H%M%S-%f')
output.mkdir(parents=True, exist_ok=False)
target = output / 'available-palette.json'
with target.open('x', encoding='utf-8') as stream:
    json.dump(report, stream, indent=2)
u.log('HILLS_PALETTE_READ ' + str(target))
'''
TEMPLATES = dict(build=BUILD, capture=CAPTURE, ecology=ECOLOGY, pocket=POCKET, palette=PALETTE)


def export(dest):
    dest = Path(dest).absolute()
    if dest.resolve() != dest or '..' in dest.parts:
        raise ValueError(dest)
    dest.mkdir(exist_ok=False)
    for name, kind in json.loads((ROOT / 'index.json').read_bytes())['entries'].items():
        target = dest / name
        if not target.is_relative_to(dest) or '..' in target.parts:
            raise ValueError(name)
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open('xb') as stream:
            stream.write(TEMPLATES[kind].encode('utf-8'))
        print(name, hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    export(sys.argv[1])
