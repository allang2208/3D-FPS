"""Generate only game geometry: no icon re-render, no UE writes."""
from pathlib import Path
import bpy,sys,json,runpy
here=Path(__file__).resolve().parent
args=sys.argv[sys.argv.index('--')+1:]
out=Path(args[0])
out.mkdir(parents=True,exist_ok=True)
profiles=json.loads((here/'profiles.json').read_text(encoding='utf8'))
if not args[2:] or 'resin' in args[2:]:
    runpy.run_path(str(here/'resin.py'))['make'](out,profiles)
if not args[2:] or 'cartons' in args[2:]:
    runpy.run_path(str(here/'cartons.py'))['make'](out,profiles)
if not args[2:] or 'pulse' in args[2:]:
    runpy.run_path(str(here/'pulse.py'),init_globals={'EXPORT':out})
if not args[2:] or 'arrows' in args[2:]:
    for level in range(3):
        runpy.run_path(str(here/'arrows.py'),init_globals={'EXPORT':out,'SOURCE':Path(args[1]),'LOD':level})
print('GAME_EXPORT_COMPLETE',out,flush=True)
