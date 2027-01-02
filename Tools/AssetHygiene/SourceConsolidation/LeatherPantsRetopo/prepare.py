"""Resolve the actual 12 body meshes and 2 rigid companions before authoring."""
from pathlib import Path
import hashlib, os, json, sys, zipfile, re
from datetime import datetime

ROOT = Path(__file__).resolve().parents[4]
TOOLS = Path(__file__).resolve().parent
DATA = (ROOT / 'Content').resolve()
ASSETS = DATA.parent / 'ArtProduction'
BATCH = 'LeatherPantsRetopo-20270102'
PROOF = ASSETS / 'StorageLayout' / BATCH
WORK = ROOT / 'Work' / BATCH
MOTHER = ASSETS/'SourceAssets'/BATCH
NAS = Path(os.environ.get('FPS_PANTS_ARCHIVE','Y:/备份/FPSGAME_LeatherPantsRetopo-20270102'))
ITEM = 'ue_leather_pants'
MANDATORY = ('player_body', 'modular_outfits', 'items')

def load(path):
    return json.loads(path.read_bytes())

def save(path, payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf8') as f:json.dump(payload,f,ensure_ascii=False,indent=2)

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def physical(key):
    if not key.startswith('/Game/Characters/ModularOutfit20260924/'):raise ValueError(key)
    path=DATA/(key[6:]+'.uasset')
    if not path.is_file() or path.resolve()!=path or path.stat().st_nlink!=1:raise ValueError(key)
    if any(path.with_suffix(s).exists() for s in ('.ubulk','.uexp','.uptnl')):raise ValueError(key)
    return path

def values(obj):
    if isinstance(obj,str):
        if obj.startswith('/Game/'):yield obj.split('.')[0]
    elif isinstance(obj,dict):
        for a in obj.values():yield from values(a)
    elif isinstance(obj,list):
        for a in obj:yield from values(a)

def inventory():
    outfits=load(DATA/'ColdSteelData/modular_outfits.json')
    items=load(DATA/'ColdSteelData/items.json')
    targets={}
    for person,branch in [('Jason',outfits),('Kaitlin',outfits['body_variants']['kaitlin'])]:
        source=branch['items'][ITEM]
        selected=source['rig_meshes'][person]
        for name,outer in [('regular',selected),('tall',source['shoe_fit_meshes']['ue_armored_boots'][person]),('short',source['shoe_fit_meshes']['ue_boots'][person])]:
            match=[k for k,d in source['shoe_fit_meshes'].items()if d[person]==outer]
            inner=branch['items']['ue_blue_mage_robe']['underlayer_meshes'][outer]
            p=outer.split('.')[0]
            candidates=list(set(values(inner)))
            if len(candidates)!=1:raise ValueError((name,inner))
            targets[p]=dict(person=person,style=name,boots=match)
            targets[candidates[0]]=dict(person=person,style=name+'-robe',boots=match)
        if not set(values(source)).issubset(targets):raise ValueError('Unknown active silhouette')
    for field in ('world_mesh','ue_equipment_icon_mesh'):
        targets[items[ITEM][field].split('.')[0]]=dict(style=field)
    if len(targets)!=14:raise ValueError(len(targets))
    return dict(sorted(targets.items()))

def volume(tag, files):
    out=NAS/tag
    out.mkdir(parents=True,exist_ok=False)
    dest=out/'source.zip'
    rows=[]
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
        for p in sorted(set(files)):
            if not p.is_file() or p.lstat().st_file_attributes&1024:raise ValueError(p)
            p=p.resolve()
            member=p.drive[:1]+p.as_posix()[2:]
            record=dict(source=p.as_posix(),member=member,bytes=p.stat().st_size,sha256=sha(p))
            z.write(p,member)
            rows.append(record)
    with zipfile.ZipFile(dest)as z:
        if sorted(z.namelist())!=sorted(r['member']for r in rows):raise ValueError('member set')
        for rec in rows:
            name=rec['member']
            if z.getinfo(name).file_size!=rec['bytes']:raise ValueError(name)
            with z.open(name)as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=rec['sha256']:raise ValueError(name)
    save(out/'manifest.json',rows)
    s=dict(file=dest.as_posix(),zipSHA=sha(dest),count=len(rows),bytes=sum(x['bytes']for x in rows),manifestSHA=sha(out/'manifest.json'),verified=datetime.now().isoformat())
    save(out/'verified.json',s)
    save(PROOF/(tag+'.json'),s)
    print(s,flush=True)

def start():
    targets=inventory()
    work=WORK
    work.mkdir(parents=True,exist_ok=False)
    PROOF.mkdir(parents=True,exist_ok=False)
    orig=ROOT/'SourceAssets/ProductionMasters_20261228/WearableEditions'
    prior=load(orig/'Shared/index.json')
    extras=[q for q,v in prior['loadedMaterialSections'].items() if q not in targets and v['kind']=='SkeletalMesh' and sum(a['triangles'] for a in v['levels'][0]['renderEvidence'])>500000]
    materials=set()
    oldfiles=[]
    for i,(q,d) in enumerate(targets.items()):
        p=physical(q)
        h=sha(p)
        record=prior['loadedMaterialSections'][q]
        if h!=record['sha256']:raise ValueError('concurrent drift '+q)
        d.update(number=i,old=h,original=p.as_posix(),prior=record,owner=prior['modelOwners'].get(q))
        oldfiles.append(p)
        mats=[v['material'].split('.')[0]for v in record['slots']if v['material']]
        materials.update(mats)
        if len(record['slots'])!=6:raise ValueError(q)
    print(len(targets),len(extras),flush=True)
    save(PROOF/'Selection.json',dict(active=targets,preserved=extras))
    save(work/'Selection.json',targets)
    with (work/'Pants.txt').open('x',encoding='utf8') as f:f.write('\n'.join(targets)+'\n')
    # Record clothing host references without modifying player or garment data.
    inputs=[DATA/'ColdSteelData'/f'{n}.json'for n in MANDATORY]
    inputs.extend(DATA/(q[6:]+'.uasset')for q in materials)
    inputs.extend(p for p in (ROOT/'Tools/RangerLeatherPants').glob('*.py'))
    inputs.extend(p for p in (ROOT/'SourceAssets/RangerLeatherPants20261021/RealisticCutV3').rglob('*')if p.is_file() and p.suffix not in ('.log','.png.bak'))
    inputs.extend([orig/'Shared/index.json',orig/ITEM/'index.json'])
    for q in targets:inputs.append(orig/prior['modelOwners'][q])
    volume('Baseline',oldfiles)
    volume('Inputs',inputs)

if __name__=='__main__':start()
