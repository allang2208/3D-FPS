"""Prepare only the seven new catalog entries, keeping the live catalog byte-identical elsewhere."""
from pathlib import Path
import json,hashlib,shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
stage=project/'Work/HedgeMazeCamp/A40Stage'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA40')
catalog='Content/ColdSteelData/hedgemaze_catalog.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
doc=(batch/'Before'/catalog).read_bytes()
if (project/catalog).read_bytes()!=doc:raise RuntimeError('Live catalog changed before bind')
extra={k:v['mesh'] for k,v in json.loads((batch/'slots.json').read_text()).items()}
if len(extra)!=7 or any(k in json.loads(doc)['meshes'] for k in extra):raise RuntimeError('Check new keys')
prefix=b'    "sundial_arch_header": '
if doc.count(prefix)!=1:raise RuntimeError('Expected the V37 entry exactly once')
newline=b'\r\n' if b'\r\n' in doc else b'\n'
insertion=b''.join(('    "'+k+'": "'+v+'",').encode()+newline for k,v in extra.items())
new=doc.replace(prefix,insertion+prefix)
if not all(json.loads(new)['meshes'][k]==v for k,v in extra.items()):raise RuntimeError('Missing bindings')
(stage/catalog).write_bytes(new)
module={}
for file in ['UnrealEditor.modules','UnrealEditor-FPSGAME.dll','UnrealEditor-ResidentHairStencil.dll']:
    rel='Binaries/Win64/'+file
    module[file]=sha(project/rel)
    shutil.copy2(project/rel,stage/rel)
    if sha(stage/rel)!=module[file]:raise RuntimeError('Concurrent rebuild '+file)
(batch/'bindings.json').write_text(json.dumps(dict(sha256=sha(stage/catalog),meshes=extra,module=module),indent=2))
print('HM40 bindings',len(extra),module['UnrealEditor-FPSGAME.dll'])
