"""Prepare only the T3 sample kit catalog entries, keeping the live catalog byte-identical elsewhere."""
from pathlib import Path
import json,hashlib,shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
stage=project/'Work/HedgeMazeCamp/A44Stage'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA44')
catalog='Content/ColdSteelData/hedgemaze_catalog.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
doc=(batch/'Before'/catalog).read_bytes()
if (project/catalog).read_bytes()!=doc:raise RuntimeError('Live catalog changed before bind')
meshes=json.loads((batch/'meshes.json').read_text())
# The ordinary open portal is an authoring part, deliberately not selected by
# the production PCG until the separate rollout phase.
active={k:v for k,v in meshes.items() if k!='spring_open44'}
if len(active)!=8 or any(k in json.loads(doc)['meshes'] for k in active):
    raise RuntimeError("Kit changed or catalog already edited")
token=b'    "spring_arch": '
if doc.count(token)!=1:raise RuntimeError("Expected the V41 arch binding")
nl=b'\r\n' if b'\r\n' in doc else b'\n'
extra=b''.join(('    "'+key+'": "'+value+'",').encode()+nl for key,value in active.items())
(stage/catalog).write_bytes(doc.replace(token,extra+token))
(batch/'bindings.json').write_text(json.dumps(dict(sha256=sha(stage/catalog),meshes=active,
    prototype=meshes['spring_open44'],source='HM39_T3_SunkenSpring.blend'),indent=2))
print('HM44 installed T3 bindings in stage',len(active))
