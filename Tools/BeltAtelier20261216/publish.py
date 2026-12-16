"""Publish only the bound belt fields and original UI cache filenames."""
import codecs, hashlib, json, os, sys, uuid
from pathlib import Path
from datetime import datetime
P=Path(__file__).resolve().parents[2]
R=Path('F:/FPSGAMEData/ArtProduction/BeltAtelier20261216')
D=P/'Content/ColdSteelData'
sys.path.insert(0,str(P/'Tools/BrownLeatherSet'))
from json_entries import span
def read(name):return json.loads((R/(name+'.json')).read_bytes())
def package(path):return P/'Content'/(path.split('.')[0].removeprefix('/Game/')+'.uasset')
sources,mounted,prints=read('sources'),read('mounted'),read('prints')
if len(sources)!=76 or mounted.keys()!=sources.keys():raise RuntimeError('Waiting for all native meshes')
keys={row['item'] for row in sources.values()}
leaf='T_Workshop_ue_tactical_magazine_belt'
if set(prints)!=keys|{leaf}:raise RuntimeError('Waiting for the four icons and the printed plate')
for path in [row['path'] for row in [*mounted.values(),*prints.values()]]+list(read('finishes').values()):
    if not package(path).exists():raise RuntimeError('Missing saved asset '+path)
routes={sources[k]['path']:v['path'] for k,v in mounted.items()}
items=D/'items.json';mo=D/'modular_outfits.json'
old={p:p.read_bytes() for p in (items,mo)}
data={p:json.loads(v) for p,v in old.items()}
changes={items:[],mo:[]}
used=set()
def route(p,field,src):
    if src in routes:
        changes[p].append((field,src,routes[src]));used.add(src)
    elif src in routes.values():
        used.add(next(k for k,v in routes.items() if v==src))
    else:raise RuntimeError('Newer belt source detected: '+src)
def update(root,field):
    for k in field:root=root[k]
    return root
for key in sorted(keys):
    route(items,[key,'world_mesh'],data[items][key]['world_mesh'])
    for base in [['items',key],['body_variants','kaitlin','items',key]]:
        belt=update(data[mo],base)
        if belt['slot']!=10:raise RuntimeError('Belt slot changed')
        for f in [[]]+[[kind,name] for kind in ('shirt_fit_meshes','pants_fit_meshes') for name in belt.get(kind,{})]:
            fit=update(belt,f)
            for role in ('rig_meshes','owner_body_meshes'):
                for body,src in fit.get(role,{}).items():route(mo,base+f+[role,body],src)
        version=belt['source_revision']
        if version!='BeltAtelier20261216':changes[mo].append((base+['source_revision'],version,'BeltAtelier20261216'))
if used!=set(routes):raise RuntimeError('Fit selection has changed since modelling')
pending={}
for p in [items,mo]:
    text=old[p].decode('utf-8-sig')
    # Resolve each affected object once; replace the value tokens, including repeated owner routes.
    groups={}
    for field,was,now in changes[p]:
        root=tuple(field[:next(i+1 for i,k in enumerate(field) if k in keys)])
        groups.setdefault(root,[]).append((field[len(root):],was,now))
    edits=[]
    for root,fields in groups.items():
        start,end=span(text,root)
        for sub,was,now in fields:
            i,j=span(text[start:end],sub)
            if json.loads(text[start+i:start+j])!=was:raise RuntimeError('Concurrent field change')
            edits.append((start+i,start+j,json.dumps(now)))
    for i,j,value in sorted(edits,reverse=True):text=text[:i]+value+text[j:]
    pending[p]=(codecs.BOM_UTF8 if old[p].startswith(codecs.BOM_UTF8) else b'')+text.encode()
for key,printdata in prints.items():
    src=Path(printdata['png']);png=src.read_bytes()
    if hashlib.sha256(png).hexdigest()!=printdata['sha']:raise RuntimeError('New icon awaiting import '+key)
    if key==leaf:
        targets=[R.parent/'SourceAssets/Items/EquipmentBlueprint/20261216-Tactical/Spreads'/src.name]
    else:
        targets=[D/data[items][key]['ue_icon'],D/'Icons'/src.name]
    for path in targets:
        if path.suffix!='.png' or path.stem!=key:raise RuntimeError('Concurrent icon change '+str(path))
        old[path]=path.read_bytes()
        pending[path]=png
stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
backup=R/'Before'/stamp;backup.mkdir(parents=True)
receipt=dict(revision='BeltAtelier20261216-R1',time=stamp,saved_meshes=len(mounted),old_to_new=routes,
             fields={p.name:rows for p,rows in changes.items()},files=[],runtime_tested=False)
def commit(path,expected,payload):
    tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    tmp.write_bytes(payload)
    if path.read_bytes()!=expected:raise RuntimeError('Concurrent change to '+str(path))
    os.replace(tmp,path)
written=[]
try:
    for path,payload in pending.items():
        if old[path]==payload:continue
        before=backup/(str(len(written))+'_'+path.name)
        before.write_bytes(old[path])
        commit(path,old[path],payload);written.append(path)
        receipt['files'].append(dict(file=str(path),before=str(before),sha256=hashlib.sha256(payload).hexdigest()))
except Exception:
    for path in reversed(written):
        if path.read_bytes()==pending[path]:commit(path,pending[path],old[path])
    raise
record=json.dumps(receipt,ensure_ascii=False,indent=2)
(backup/'publication.json').write_text(record,encoding='utf8')
(R/'published.json').write_text(record,encoding='utf8')
print('ATELIER PUBLISHED',stamp,len(keys),'belts',len(mounted),'meshes',len(written),'files')
