"""Blender 5.1, background only. Produce new V8-derived assets under Work."""
from pathlib import Path
import runpy
import uuid

here = Path(__file__).resolve().parent
project = here.parents[1]
master = project / 'SourceAssets/ProductionMasters_20261228/WorldRoutes/WRT-CRATES-R01'
dest = project / 'Work/WRT-CRATES-R01' / uuid.uuid4().hex
source = here.parent / 'ChestRitual20260909/warehouse_chest_ritual_v8.glb'
dest.mkdir(exist_ok=False, parents=True)
runpy.run_path(str(master / 'author_tiers.py'), init_globals={'OUTPUT_FOLDER':dest, 'SOURCE_GLB':source}, run_name='__main__')
print('V8 crate work directory:', dest)
