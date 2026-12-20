"""Stage dependencies of the two existing materials; publish only the new T5 meshes."""
from pathlib import Path
import re,os,shutil
stage=Path(os.environ['WG_STAGE'])/'Content'
names=['Dungeons/HedgeMaze/PlanA53/Materials/M_HM_A53_Spray','Dungeons/HedgeMaze/WhisperGardenR3/M_WG3_Flora']
deps=set(names)
for name in names:
 deps.update(x.decode() for x in re.findall(rb'/Game/([A-Za-z0-9_/]+)',Path('Content/'+name+'.uasset').read_bytes()))
for name in deps:
 rel=Path(name+'.uasset')
 (stage/rel).parent.mkdir(parents=True,exist_ok=True)
 shutil.copy2(Path('Content')/rel,stage/rel)
