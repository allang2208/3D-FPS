"""Read saved UE 5.8 registry records for this wardrobe only, without editor access."""
import csv
import hashlib
import json
import os
import re
from pathlib import Path
import struct
import argparse

project=Path(__file__).resolve().parents[4]
content=project/'Content'
out=project/'Work/SoftClothCloseout'
args=argparse.ArgumentParser()
args.add_argument('--take',help='Write beside this inventory, leaving past runs intact')
take=args.parse_args().take
if take:
    if not re.fullmatch(r'[A-Za-z0-9_-]+',take):raise ValueError(take)
    out=out/take
out.mkdir(exist_ok=True,parents=True)
assets=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/'Wardrobe20261226'
ward='/Game/Characters/ModularOutfit20260924/Wardrobe20261226/'
cfg=json.loads((content/'ColdSteelData/modular_outfits.json').read_bytes())
def disk(path):
    assert path.startswith('/Game/')
    return content/(path.split('.')[0][6:]+'.uasset')
def tags(file,kind):
    with file.open('rb') as f:d=f.read(2**20)
    def string(s):
        b=s.encode()+b'\0'
        return struct.pack('<i',len(b))+b
    at=d.index(string(file.stem)+string('/Script/Engine.'+kind))+len(string(file.stem)+string('/Script/Engine.'+kind))
    def integer():
        nonlocal at
        n=struct.unpack_from('<i',d,at)[0]
        at+=4
        return n
    def read():
        nonlocal at
        n=integer()
        end=at+(n if n>=0 else -2*n)
        assert at<=end<=len(d)
        s=d[at:end].decode('utf8' if n>=0 else 'utf-16-le').rstrip('\0')
        at=end
        return s
    count=integer()
    assert 0<count<10000
    return dict((read(),read()) for _ in range(count))
def write(name,rows):
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
entries={}
def record(item,role,rig,path,table=entries):
    file=disk(path)
    if file in table:return
    tag=tags(file,'SkeletalMesh')
    with file.open('rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
    table[file]=dict(item=item,role=role,rig=rig,path=path,size=file.stat().st_size,sha256=sha,
        **{k:tag[k] for k in ['LODs','Triangles','Vertices','NaniteEnabled','NaniteTriangles','NaniteVertices','Bones','Skeleton']})
for item,batch,src in [('ue_blue_mage_robe','BlueMageCuffR2','sewn'),('ue_archmage_robe','SoftRobeViewR1','AM_sewn'),
                        ('ue_observatory_scholar_robe','SoftRobeViewR1','OS_sewn')]:
    fitted=json.loads((assets/batch/(src+'.json')).read_bytes())
    for body,b in [(cfg,'Jason'),(cfg['body_variants']['kaitlin'],'Kaitlin')]:
        active=body['items'][item]['rig_meshes']
        assert set(active)-{b,'Body'}==set(fitted),(item,b,set(active)-set(fitted))
        for rig,q in fitted.items():
            assert active[rig]==q['parent'],(item,rig,b)
            record(item,'sleeve',rig,q['saved'])
            record(item,'legacy',rig,q['parent'])
for body,b in [(cfg,'Jason'),(cfg['body_variants']['kaitlin'],'Kaitlin')]:
    for item,v in body['items'].items():
        if v.get('cloth_simulation')!='blue_mage_robe_v1':continue
        record(item,'world',b,v['rig_meshes'][b])
        record(item,'owner',b,v['owner_body_meshes'][b])
record('ue_blue_mage_robe','legacy_hem','Kaitlin',ward+'Contact27/Hip02/SK_Blue_Kaitlin_owner.SK_Blue_Kaitlin_owner')
write('registry.csv',list(entries.values()))
# The four pre-R01 meshes are independent rollback inputs. After a partial
# rollback a selected mesh belongs to the live inventory, never both tables.
recovery={}
recipe=assets/'PanelRetopo01'/'Selection'/'selection.json'
if recipe.is_file():
    for change in json.loads(recipe.read_bytes())['fields']:
        for attr in ('old','current'):
            path=change[attr]
            if disk(path) not in entries:
                record(change['field'].split('.')[3],'rollback_'+change['key'],'Kaitlin',path,recovery)
    if recovery:write('rollback_registry.csv',list(recovery.values()))
    print('additional rollback meshes',len(recovery))
current=[]
textures=set()
material_paths=set()
for family in ('BlueMageCuffR1','BlueMageCuffR2','BlueMageCuffR3','SoftRobeViewR1','KaitlinHem01','PanelRetopo/R01'):
    directory=content/(ward[6:]+family)
    for file in sorted(directory.rglob('*.uasset')):
        if file.name.startswith('SK_'):
            assert file in entries or file in recovery,file
            continue
        tag=tags(file,'Material')
        material_paths.add('/Game/'+file.relative_to(content).with_suffix('').as_posix())
        current.append(dict(asset=file.stem,role='fallback' if family in ('BlueMageCuffR1','BlueMageCuffR2') else 'active',
                           blend=tag.get('BlendMode'),usage=tag.get('MaterialDomain'),bytes=file.stat().st_size,
                           sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
write('material_tags.csv',current)
# Include original body and sleeve materials as well as dynamic overrides.
# Some real textures use AT_ names instead of the T_ convention.
if (out/'sections.csv').exists():
    with (out/'sections.csv').open(encoding='utf-8-sig') as f:
        for section in csv.DictReader(f):
            path=section['material'].split('.')[0]
            if path.startswith('/Game/'):material_paths.add(path)
bindings=[]
for material in sorted(material_paths):
    file=disk(material)
    info=tags(file,'Material')
    direct=[]
    for link in sorted(set(x.decode() for x in re.findall(rb'/Game/[\w/]+',file.read_bytes()))-{material}):
        target=disk(link)
        with target.open('rb') as f:
            if b'/Script/Engine.Texture2D' not in f.read(2**20):continue
        textures.add(link)
        direct.append(link)
    bindings.append(dict(path=material,blend=info.get('BlendMode'),texture_count=len(direct),textures='|'.join(direct)))
write('material_dependencies.csv',bindings)
texture_rows=[]
for path in sorted(textures):
    file=disk(path)
    data=tags(file,'Texture2D')
    texture_rows.append(dict(path=path,bytes=file.stat().st_size,**{k:data.get(k) for k in
        ('Dimensions','MaxTextureSize','Format','CompressionSettings','SRGB','NeverStream','VirtualTextureStreaming','MipGenSettings','LODBias')}))
write('texture_tags.csv',texture_rows)
ini=(project/'Config/DefaultGame.ini').read_text(encoding='utf-8-sig')
always=re.findall(r'^\+DirectoriesToAlwaysCook=\(Path="([^"]+)"\)',ini,re.M)
never=re.findall(r'^\+DirectoriesToNeverCook=\(Path="([^"]+)"\)',ini,re.M)
def contains(p,folders):return any(p.startswith(folder.rstrip('/')+'/') for folder in folders)
packages=[r['path'].split('.')[0] for r in entries.values()]
packages+=sorted(material_paths)
policy=dict(packages=len(packages),not_listed=[p for p in packages if not contains(p,always)],
            excluded=[p for p in packages+list(textures) if contains(p,never)])
(out/'cook_paths.json').write_text(json.dumps(policy,indent=2),encoding='utf-8')
print('textures',len(texture_rows),'packaging',policy)
print('skeletal',len(entries),'materials',len(current))
for cat in ('sleeve','legacy','owner','world','legacy_hem'):
    rows=[r for r in entries.values() if r['role']==cat]
    print(cat,len(rows),'settings',set((r['LODs'],r['NaniteEnabled'],r['NaniteTriangles']) for r in rows),
          'tris',sorted(set(int(r['Triangles']) for r in rows)))
