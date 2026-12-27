"""Replay production AP19 reflection camera convention against AP22 source only."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import base,r
legacy=r.parent/'CyberpunkApartmentRebuild20261022'/'RefinementV19'
folder=base/'Bay'
code=(legacy/'bake_reflection.py').read_text(encoding='utf8')
code=code.replace("R=Path(__file__).resolve().parent","R=folder").replace("R.parent/'RefinementV16/HarborStreets_Source.blend'","legacy.parent/'RefinementV16/HarborStreets_Source.blend'").replace("LuminousSkyline_Source.blend","Harbor.blend")
if "R=folder" not in code or "Harbor.blend" not in code:raise ValueError("Bake convention changed")
exec(compile(code,'AP22_Cube','exec'))
