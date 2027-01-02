"""Small working views used while authoring textures, not game renders."""
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'Sources/WorkingViews';OUT.mkdir(parents=True,exist_ok=True)
import runpy
_,scans=runpy.run_path(str(ROOT.parent/'ProductionMasters_20261228/DungeonSources/DS-WALL-R01/scan.py'))['sources'](ROOT)
paths={'plaster':ROOT/'Sources/PolyHaven/plastered_wall_diff_4k.jpg',
       'fab_atlas':scans['BaseColor','1001'][0]}
for name,p in paths.items():
    with Image.open(p) as im:
        im.thumbnail((1600,1600));im.convert('RGB').save(OUT/(name+'.jpg'),quality=94)
