"""Capture the active V7 model into the dedicated authoring host, never link write targets."""
from pathlib import Path
import json,os,shutil,hashlib
T=Path(__file__).resolve().parent;P=T.parents[2]
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART']);B=Path(os.environ['S12K_BATCH'])
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
rel='Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.uasset'
baseline=json.loads((B.parent/'Game07/published.json').read_text('utf8'))['packages']
old=P/'Content'/rel
if sha(old)!=baseline[rel]['after']:raise RuntimeError('The incoming receiver differs from the V7 authoring basis.')
if (P/'Content/Weapons/Saiga12K/Photo09').exists():raise RuntimeError('Photo09 material target already exists')
for directory in (B/'Before',B/'Native/Content'):
 dst=directory/rel;dst.parent.mkdir(exist_ok=True,parents=True)
 if not dst.is_file():shutil.copy2(old,dst)
 if sha(dst)!=sha(old) or not dst.resolve().is_relative_to(B.resolve()):raise RuntimeError('Staging conflict')
G=O.parent/'Game07'
for n in ['final_native.json','final_skin.json']:
 shutil.copy2(G/n,O/n)
shutil.copy2(A.parent/'Game07/v9.json',A/'v9.json')
host=B/'Native'
(host/'Config').mkdir(exist_ok=True)
shutil.copy2(B.parent/'Game07/ReceiverSM6/Native/Config/DefaultEngine.ini',host/'Config/DefaultEngine.ini')
inputs={rel:sha(old)}
for p in (P/'Content/Weapons/Saiga12K/Photo07').glob('*.uasset'):
 inputs[p.relative_to(P/'Content').as_posix()]=sha(p)
(B/'baseline.json').write_text(json.dumps(inputs,indent=2),'utf8')
print('Captured',old,'into',B,'with',len(inputs),'source package fingerprints')
