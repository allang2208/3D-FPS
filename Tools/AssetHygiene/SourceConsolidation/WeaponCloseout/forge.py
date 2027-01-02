"""Create the production graph in an empty work directory from current weapon bindings only."""
import json,hashlib,os,sys,io
from pathlib import Path
from PIL import Image
root=Path.cwd();Image.init();seen=set()
def need(x,r):
    if not x:raise ValueError(r)
def guard(event,args):
    if event in ('socket.connect','subprocess.Popen','os.system'):raise PermissionError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(root):seen.add(p.relative_to(root).as_posix())
    elif not p.is_relative_to(Path(sys.base_prefix).resolve()):raise PermissionError(p)
sys.addaudithook(guard)
def read(p):return json.loads(Path(p).read_bytes())
def write(p,v):
    with Path(p).open('x',encoding='utf8')as f:json.dump(v,f,ensure_ascii=False,sort_keys=True,indent=1)
def hashdata(b):return hashlib.sha256(b).hexdigest()
plan=read('job.json')
g=plan['group'];table=plan['sources']
for n,h in table.items():need(hashdata(Path(n).read_bytes())==h,n)
m=read(plan['motion']);images={}
for name,path in plan['icons'].items():
    with Image.open(path) as im:
        target=Path(name+'.png');v=im.convert('RGBA')
        v.save(target,compress_level=6)
    with Image.open(target)as rec:need(rec.tobytes()==v.tobytes(),target)
    images[name]=dict(path=path,pixels=hashdata(v.tobytes()),size=v.size)
if g=='CORE':
    items=read(plan['data']['items']);items.update(read(plan['data']['bows']));items.update(read(plan['data']['staffs']));items.update(read(plan['data']['production_tools']))
    ids={k for k,x in items.items()if x.get('weaponType') and x.get('category')!='weapon'}
    need(set(plan['equipment'].values())==ids,ids-set(plan['equipment'].values()))
    avatars=read(plan['data']['player_body'])
    actors={};uses={}
    for sex,v in [('jason',avatars),('kaitlin',avatars['body_variants']['kaitlin'])]:
        actors[sex]={name:path.split('.')[0]for name,path in v['clips'].items()if name.split('.')[0] in plan['families']}
        for role,n in actors[sex].items():
            need(n in plan['owners'],n)
            uses.setdefault(n,[]).append([sex,role,plan['families'][role.split('.')[0]]])
    need(actors==m['actors'],'body actor mapping')
    groups={}
    for code,doc in plan['hosts'].items():
        data=read(doc)
        need(data['weapon']==plan['equipment'][code],code)
        for slot,v in data['options'].items():
            for choice,x in v.items():
                for n in x['meshes']:groups.setdefault(n,[]).append([code,slot,choice])
    report=dict(group=g,hosts=plan['equipment'],actors=actors,role_consumers=uses,slot_consumers=groups,source_packages=plan['owners'],definitions=sorted(ids))
elif g=='ARROWS':
    items=read(plan['data']['items']);uses={}
    for code,doc in plan['hosts'].items():
        data=read(doc)
        for claim,x in data['arrow_seats'].items():
            k,slot=claim.split('/')
            need(x['arrow']==items[k]['world_mesh'].split('.')[0],k)
            need(x['arrow']in plan['owners'],k)
            uses.setdefault(k,[]).append(dict(host=code,rest=slot,**x))
    need(set(uses)==set(plan['icons'])and all(len(x)==12 for x in uses.values()),uses.keys())
    report=dict(group=g,arrows=uses,images=images,author=plan['author'])
else:
    host=read(plan['host'])
    auth=read(plan['author'])
    views={}
    for n,items in host['options'].items():
        for code,x in items.items():
            meshes=x['meshes']
            views[n+'/'+code]=dict(geometry=[(p,plan['owners'].get(p,'native_companion'),host['files'][p])for p in meshes],name=x['name'],option=x['selection'])
    moves={tag:{name:dict(owner=plan['owners'][n],package=n,sha=host['files'][n])for name,n in v.items()} for tag,v in host['body_roles'].items()}
    hand=host['modules'].get('bone_mount',host['modules'].get('hand_fit',{}))
    shots=host['arrow_seats'];components=host['modules'].get('slots',{})
    report=dict(group=g,weapon=host['weapon'],hands=host['slots'],assembly=views,actions=moves,mount=hand,modules=components,arrows=shots,authors=plan['author'],images=images,
         exclusions=host['exclusions'],native_forms={k:v for k,v in host['inventory'].items()if any(t in k for t in ('mesh','animation','scale','weaponType','weaponCategory','nock','arrow_rest'))})
    need(len(views)==host['count'],g)
    if g in ('SW07','TL01','TL02','TL03'):report['motion_profile']=host['usage']
    if g in ('SW07',):need('grip/pojun_longhaft'in views,g)
    if g.startswith('BW'):
        need(len(shots)==16,g)
        report['visual_interfaces']=host['visible_mounts']
    if g.startswith('SW'):
        report['contact_cases']=auth['anchor_cases']
        report['grips']=auth['grips']
        report['guards']=auth['guards']
    if 'fit'in auth:report['pose_controls']=auth['fit']
    if 'assembly'in auth:report['mesh_controls']=auth['assembly']
write('result.json',report)
write('sources.json',dict(reads=sorted(seen),result=hashdata(Path('result.json').read_bytes()),group=g))
