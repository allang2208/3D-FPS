"""Build the four ammunition definitions against each bow's four distinct rest settings."""
from pathlib import Path
import sys,os,json,hashlib,math
from PIL import Image
Image.init()
root=Path.cwd();seen=set()
def guard(event,args):
    if event in ('subprocess.Popen','socket.connect','os.system'):raise PermissionError(event)
    if event!='open' or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(root):seen.add(p.relative_to(root).as_posix())
    elif not p.is_relative_to(Path(sys.base_prefix).resolve()):raise PermissionError(p)
sys.addaudithook(guard)
def read(p):return json.loads(Path(p).read_bytes())
def check(v,n):
    if not v:raise ValueError(n)
def hashdata(b):return hashlib.sha256(b).hexdigest()
def put(n,v):
    with Path(n).open('x',encoding='utf8')as f:json.dump(v,f,sort_keys=True,ensure_ascii=False,indent=1)
plan=read('job.json')
for p,h in plan['sources'].items():check(hashdata(Path(p).read_bytes())==h,p)
items=read(plan['data']['items']);shots={};icons={}
for uid,path in plan['icons'].items():
    target=Path(uid+'.png')
    with Image.open(path)as im:
        rgba=im.convert('RGBA');rgba.save(target)
    with Image.open(target)as f:check(f.tobytes()==rgba.tobytes(),uid)
    icons[uid]=dict(pixels=hashdata(rgba.tobytes()),size=rgba.size)
for owner,ref in plan['hosts'].items():
    doc=read(ref)
    for k,t in doc['arrow_seats'].items():
        ammo,slot=k.split('/')
        check(ammo in icons and items[ammo]['world_mesh'].split('.')[0]==t['arrow'],k)
        check(plan['owners'][t['arrow']]=='ARROWS',k)
        forward=t['local_axis']
        check(abs(sum(a*a for a in forward)-1)<1e-8,(owner,k))
        tail=[x-38*y for x,y in zip(t['nock_cm'],forward)]
        center=[x+38*y for x,y in zip(t['nock_cm'],forward)]
        shots.setdefault(ammo,[]).append(dict(host=owner,rest_option=slot,center_cm=center,tip_cm=[x+76*y for x,y in zip(t['nock_cm'],forward)],**t))
check(len(shots)==4 and all(len(v)==12 and len({(s['host'],s['rest_option'])for s in v})==12 for v in shots.values()),'coverage')
put('result.json',dict(group='ARROWS',arrows=shots,icons=icons,local_shaft_length_cm=76,space='bow local, prior to presentation scale and draw'))
put('sources.json',dict(group='ARROWS',reads=sorted(seen),result=hashdata(Path('result.json').read_bytes())))
