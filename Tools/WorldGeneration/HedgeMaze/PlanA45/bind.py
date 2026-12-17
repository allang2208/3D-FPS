"""Prepare only the T3 wall relief catalog entries, keeping the live catalog byte-identical elsewhere."""
from pathlib import Path
import json,hashlib,shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
stage=project/'Work/HedgeMazeCamp/A45Stage'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA45')
catalog='Content/ColdSteelData/hedgemaze_catalog.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
doc=(batch/'Before'/catalog).read_bytes()
if (project/catalog).read_bytes()!=doc:raise RuntimeError('Live catalog changed before bind')
meshes=json.loads((batch/'meshes.json').read_text())
settings=json.loads((batch/'settings.json').read_text())
if set(meshes)!=set(('spring_run44','spring_turn44','spring_portal44')):raise RuntimeError('Unexpected kit')
for key,path in meshes.items():
    old=settings[key]['original']
    prefix=('    "'+key+'": ').encode()
    original=prefix+json.dumps(old).encode()
    if doc.count(original)!=1:raise RuntimeError('Previous load path changed for '+key)
    doc=doc.replace(original,prefix+json.dumps(path).encode())
(stage/catalog).write_bytes(doc)
(batch/'bindings.json').write_text(json.dumps(dict(sha256=sha(stage/catalog),meshes=meshes),indent=2))
print("HM45 updated",len(meshes),"wall modules")
