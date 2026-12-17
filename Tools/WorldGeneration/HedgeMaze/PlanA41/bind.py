"""Prepare only the T3 surface catalog entries, keeping the live catalog byte-identical elsewhere."""
from pathlib import Path
import json,hashlib,shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
stage=project/'Work/HedgeMazeCamp/A41Stage'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA41')
catalog='Content/ColdSteelData/hedgemaze_catalog.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
doc=(batch/'Before'/catalog).read_bytes()
if (project/catalog).read_bytes()!=doc:raise RuntimeError('Live catalog changed before bind')
extra={k:v['mesh'] for k,v in json.loads((batch/'slots.json').read_text()).items()}
steps=extra.pop('spring_steps')
if len(extra)!=4 or any(k in json.loads(doc)['meshes'] for k in extra):raise RuntimeError('Check new keys')
previous=b'"/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Steps"'
if doc.count(previous)!=1:raise RuntimeError('V40 step binding changed')
doc=doc.replace(previous,json.dumps(steps).encode())
prefix=b'    "sundial_arch_header": '
if doc.count(prefix)!=1:raise RuntimeError('Expected the V37 entry exactly once')
newline=b'\r\n' if b'\r\n' in doc else b'\n'
insertion=b''.join(('    "'+k+'": "'+v+'",').encode()+newline for k,v in extra.items())
new=doc.replace(prefix,insertion+prefix)
materials=json.loads((batch/'materials.json').read_text())
mprefix=b'    "lantern_lit": '
if new.count(mprefix)!=1 or len(materials)!=5 or any(k in json.loads(doc)['materials'] for k in materials):raise RuntimeError('Conflicting overrides')
new=new.replace(mprefix,b''.join(('    "'+k+'": "'+v+'",').encode()+newline for k,v in materials.items())+mprefix)
if not all(json.loads(new)['materials'][k]==v for k,v in materials.items()):raise RuntimeError('Material paths')
if not all(json.loads(new)['meshes'][k]==v for k,v in extra.items()):raise RuntimeError('Missing bindings')
extra['spring_steps']=steps
(stage/catalog).write_bytes(new)
module={}
for file in ['UnrealEditor.modules','UnrealEditor-FPSGAME.dll','UnrealEditor-ResidentHairStencil.dll']:
    rel='Binaries/Win64/'+file
    module[file]=sha(project/rel)
    shutil.copy2(project/rel,stage/rel)
    if sha(stage/rel)!=module[file]:raise RuntimeError('Concurrent rebuild '+file)
(batch/'bindings.json').write_text(json.dumps(dict(sha256=sha(stage/catalog),meshes=extra,materials=materials,module=module),indent=2))
print('HM41 bindings',len(extra),module['UnrealEditor-FPSGAME.dll'])
