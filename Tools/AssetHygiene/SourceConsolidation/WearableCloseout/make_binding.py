"""Isolated wearable recipe compiler. Generate lookup tables, exact item pixels and editable tailor outlines."""
from pathlib import Path
import sys,json,os,struct,hashlib,math,io
from PIL import Image
Image.init()
base=Path(sys.argv[-1]).resolve(strict=True)
seen=set();denied=[]
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect','os.startfile'):raise RuntimeError(event)
    if event not in ('open','os.listdir','os.scandir')or not args or not isinstance(args[0],(str,bytes)):return
    f=Path(os.path.abspath(os.fsdecode(args[0])))
    if f.is_relative_to(base):
        seen.add(f.relative_to(base).as_posix());return
    if f.drive.upper() in ('D:','F:','Y:') or f.drive.startswith('\\\\'):
        denied.append(str(f));raise RuntimeError(f)
sys.addaudithook(guard)
def read(n):return json.loads((base/n).read_bytes())
def hashbytes(v):return hashlib.sha256(v).hexdigest()
def need(b,e):
    if not b:raise ValueError(str(e))
def out(n,v):
    with (base/n).open('x',encoding='utf8')as f:json.dump(v,f,ensure_ascii=False,sort_keys=True,separators=(',',':'))
s=read('source.json')
counts={}
paths={}
def visit(v,tag):
    if isinstance(v,dict):
        for name,value in v.items():
            if name.startswith('/Game/'):visit(name,tag+['@key',name])
            visit(value,tag+[name])
    elif isinstance(v,list):
        for index,value in enumerate(v):visit(value,tag+[index])
    elif isinstance(v,str)and v.startswith('/Game/'):
        paths.setdefault(v.split('.')[0],[]).append([tag,v])
need(set(s['bodies'])=={'jason','kaitlin'},'body selection')
recipes={}
if s['id']=='Shared':
    for who,config in s['bodies'].items():
        byrig={}
        for path,fields in sorted(config['profiles'].items()):
            need(path.startswith('/Game/')and fields.get('rig_profile'),path)
            byrig.setdefault(fields['rig_profile'],{})[path]=fields
        recipes[who]=dict(sources=byrig,native_default=config.get('native_bare_hands_default',False),body=config['body_mesh'],lower=config['first_person_lower_body_mesh'])
        counts[who]=sum(map(len,byrig.values()))
    out('RigSources.json',recipes)
else:
    ident=s['id'];item=s['item'];pattern=s['recipe']
    need(ident==pattern['output']==item['id']and item['equipSlot']==pattern['slot'],ident)
    for who,fields in s['bodies'].items():
        roles={}
        if item['equipSlot']=='helmet':
            roles['head']=dict(attachment='body'if fields.get('follow_body_pose')else fields.get('attach_bone','head'),
                             mesh=fields.get('skeletal_mesh')or fields.get('static_mesh'),transform=fields['fits'][who],
                             hair=fields.get('hat_hair_mode'),visor=fields.get('first_person_overlay'))
        elif item['equipSlot']=='backpack':
            roles['carry']={shirt:dict(harness=fields.get('world_mesh_by_shirt',{}).get(shirt,fields['world_mesh']),
                        cargo=fields.get('rigid_pack',{}).get('mesh_by_shirt',{}).get(shirt,fields.get('rigid_pack',{}).get('mesh')),
                        hanging=fields.get('hanging_pack_by_shirt',{}).get(shirt,fields.get('hanging_pack')))for shirt in ['']+s['tops']}
            roles['display']=fields.get('inventory_static_mesh')or fields['world_static_mesh']
        else:
            rigs=fields['rig_meshes'];body=who.title()
            roles['world']=rigs[body]
            roles['owner']=fields.get('owner_body_meshes',{}).get(body,roles['world'])
            roles['sources']={k:v for k,v in rigs.items()if k!=body}
            roles['fits']={k:v for k,v in fields.items() if 'fit' in k or 'underlayer' in k or 'wrist' in k}
        recipes[who]=dict(routes=roles,settings=fields)
    out('Equipped.json',recipes)
    out('Inventory.json',dict(definition=item,recipe=pattern,active=s['active'],design=s['design'],pickup=item.get('world_mesh')or s['bodies']['jason'].get('world_static_mesh')))
    pts=pattern['outline']
    need(len(pts)>=3 and all(len(p)==2 and all(0<=x<=1 for x in p)for p in pts),ident)
    path=' '.join(str(x*1024)+','+str(y*1024) for x,y in pts)
    (base/'Pattern.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><polygon fill="none" stroke="#33465d" stroke-width="3" points="'+path+'"/></svg>',encoding='utf8')
    counts['outline']=len(pts)
    counts['variants']=len(recipes)
    visit([item,s['design']],['inventory'])
visit(recipes,['worn'])
visit(s['extras'],['extra'])
need(set(paths)<=set(s['packages']),sorted(set(paths)-set(s['packages']))[:4])
out('PackageUse.json',paths)
out('MaterialSlots.json',{rec['package']:dict(lods=rec.get('triangles',rec.get('vertices')),slots=rec['slots'],skeleton=rec.get('skeleton'),morphs=rec.get('morphs',[]),owner=rec['input'].split('/')[0])for rec in s['geometry'].values()})
counts['packages']=len(paths);counts['geometry']=len(s['geometry'])
for key,expected in sorted(s['icons'].items()):
    length=struct.unpack('<Q',sys.stdin.buffer.read(8))[0]
    raw=sys.stdin.buffer.read(length)
    need(hashbytes(raw)==expected,key)
    img=Image.open(io.BytesIO(raw)).convert('RGBA')
    new=base/('Built_'+Path(key).name)
    img.save(new,format='PNG')
    need(Image.open(new).convert('RGBA').tobytes()==img.tobytes(),key)
    counts[key]=list(img.size)
out('result.json',dict(id=s['id'],counts=counts,generated={p.name:hashbytes(p.read_bytes())for p in base.iterdir()if p.suffix in ('.json','.png','.svg')and p.name!='source.json'}))
out('io.json',dict(inputs=sorted(seen),blocked=denied))
need(not denied,denied)
