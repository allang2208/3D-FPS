"""Project paths and durable, item-scoped receipts. No operation replaces an entire source directory."""
from pathlib import Path
import sys,os,json,hashlib,datetime
here=Path(__file__).resolve().parent
P=here.parents[2]
DATA=P/'Content/ColdSteelData'
prod=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
lab=P.parent/'_tools/GarmentLab'
name='Wardrobe20261226'
batch=prod/name
source=prod/'SourceAssets/Characters'/name
work=P/'Work/GarmentLab'/name
review=prod.parent/'ArtReviews'/name
folio=prod/'SourceAssets/Items/EquipmentBlueprint/20261226-Complete'
native=prod/'PriestessGuardSet20261222/PlayerR1/Review/NativeHost'
families=['Heavy','Tactical','Magic','Marksman','Work']
def read(file):return json.loads(file.read_bytes())
def table(k):return read(DATA/(k+'.json'))
def save(file,data):
    file.parent.mkdir(parents=True,exist_ok=True)
    tmp=file.with_suffix('.'+str(os.getpid())+'.tmp')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    tmp.replace(file)
def sha(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest')else hashlib.sha256(f.read()).hexdigest()
def disk(ref):
    if not ref.startswith('/Game/'):raise ValueError(ref)
    return P/'Content'/(ref[6:].split('.')[0]+'.uasset')
def snapshot(file,folder):
    target=batch/'Before'/folder/file.name
    if not target.exists():
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write(file.read_bytes())
    return target
def commit_json(file,raw,doc):
    if json.loads(raw)==doc:return
    b=(json.dumps(doc,indent=2,ensure_ascii=False)+'\n').encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
    if b'\r\n' in raw:b=b.replace(b'\n',b'\r\n')
    tmp=file.with_suffix('.'+name+'.tmp')
    tmp.write_bytes(b)
    if file.read_bytes()!=raw:raise RuntimeError('Concurrent edit '+file.name)
    tmp.replace(file)
def roster():
    return [dict(g,family=f) for f in families for g in table(f.lower()+'-designs')['sets']]
