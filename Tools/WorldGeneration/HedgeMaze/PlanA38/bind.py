from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA38")
src=base/"PlanA38"

stage=project/"Work/HedgeMazeCamp/A38Stage"
catalog="Content/ColdSteelData/hedgemaze_catalog.json"
packages=list(json.loads((batch/"meshes.json").read_text()).values())
expected=16
old=(batch/'Before'/catalog).read_bytes()
cfg=json.loads(old.decode('utf-8-sig'))
mesh=json.loads((batch/'meshes.json').read_text())
patch={'sparse_chance':.54,'edge_spill_chance':.83,'spill_cm':51,'bank_wave_cm':683,'bank_gap_floor':.236}
def replace(k,orig,val):
    global old
    prefix=b'"'+k.encode()+b'": '
    start=prefix+json.dumps(orig).encode()
    if old.count(start)!=1:raise RuntimeError("Concurrent recipe "+k)
    old=old.replace(start,prefix+json.dumps(val).encode())
for k,path in mesh.items():replace(k,cfg['meshes'][k],path)
for k,val in patch.items():replace(k,cfg['leaf_litter'][k],val)
(staged:=stage/catalog).write_bytes(old)
(batch/'bindings.json').write_text(json.dumps(dict(sha256=hashlib.sha256(old).hexdigest(),parameters=patch,assets=mesh),indent=2))
print("HM38 active recipes",len(mesh),patch)
