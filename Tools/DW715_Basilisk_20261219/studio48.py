"""Read the selected local SWhiskey v48 inputs in memory. No mounts and no Lua execution."""
from pathlib import Path
from math import sqrt
import binascii, struct, hashlib, re, json
import numpy as np
from scipy.spatial.transform import Rotation
import argparse
args=argparse.ArgumentParser(description='GMA v3 / SWhiskey MDL v48 local animation study (statistics only).')
args.add_argument('--gma',type=Path,required=True)
args.add_argument('--class-id')
args.add_argument('--mdl',help='Internal path when no VModel literal is available')
args.add_argument('--lua',help='Optional internal animation metadata path')
args.add_argument('--out',type=Path,required=True)
args.add_argument('--roles',type=Path,help='Optional JSON map from roles to local bone names')
args.add_argument('--sequence',action='append',help='Limit statistical evaluation to the given sequence(s)')
opt=args.parse_args()
archive=opt.gma
folder=opt.out
if not (opt.class_id or opt.mdl):args.error('Specify --class-id or --mdl')
model=opt.mdl
config=opt.lua or (f'lua/weapons/{opt.class_id}/animations.lua' if opt.class_id else None)
shared=f'lua/weapons/{opt.class_id}/shared.lua' if opt.class_id else None
roles=dict(left='j_wrist_le',right='j_wrist_ri',middle='j_mid_le_1',elbow='j_elbow_le',camera='tag_camera',upper='j_slide',prop_a='j_mag1',prop_b='j_mag2')
if opt.roles:roles.update(json.loads(opt.roles.read_text(encoding='utf-8-sig')))
def local_inputs():
    with archive.open('rb') as f:
        def scalar(fmt):
            return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))[0]
        def string():
            s=bytearray()
            while len(s)<1048576:
                a=f.read(1)
                if not a:raise ValueError('Unexpected EOF')
                if a==b'\0':return s.decode('utf8','replace')
                s.extend(a)
            raise ValueError('Bad string')
        if f.read(5)!=b'GMAD\x03':raise ValueError('Expected GMA v3')
        f.seek(21)
        while string():pass
        title=string()
        string();string();scalar('I')
        n=0;offset=0;entries={}
        while scalar('I'):
            name=string();length=scalar('Q');crc=scalar('I')
            if name.endswith(('.lua','.mdl')):entries[name.lower()]=(offset,length,crc)
            offset+=length;n+=1
        base=f.tell()
        def member(k):
            start,length,crc=entries[k.lower()]
            if start+length>archive.stat().st_size-base:raise ValueError('Bad member size')
            f.seek(base+start)
            val=f.read(length)
            if len(val)!=length or (crc and crc!=binascii.crc32(val)):raise ValueError('Archive entry mismatch')
            return val
        mdl=model
        if not mdl:
            text=member(shared).decode('utf8','replace')
            ref=re.search(r"""(?m)^\s*SWEP\.(?:VModel|ViewModel)\s*=\s*(?:Model\s*\(\s*)?["']([^"']+\.mdl)["']""",text,re.I)
            if ref is None:raise ValueError('Dynamic model reference. Provide --mdl explicitly.')
            mdl=ref[1]
        lua=member(config) if config and config.lower() in entries else b''
        return title,n,mdl,member(mdl),lua
title,entry_count,model,b,lua=local_inputs()
if b[:4]!=b'IDST':raise ValueError('Unsupported model')
def read(fmt,p):return struct.unpack_from('<'+fmt,b,p)
def I(p):return read('i',p)[0]
def H(p):return read('H',p)[0]
def name(p,k):
    q=p+I(p+k)
    return b[q:b.index(b'\0',q)].decode('ascii','replace')
if I(4)!=48 or (I(156),I(180),I(188))!=(164,121,50) or hashlib.sha256(b).hexdigest()!='752cbaa760fadd4179b40000734f46372c9d9e77b41b91db5217b22cd484d36d':
    raise ValueError('Use the original 3529260905 v_swhiskey.mdl for this v48 layout')
bones=[I(160)+j*216 for j in range(I(156))]
names=[name(p,0) for p in bones]
seq={name(q,4):q for q in [I(192)+i*212 for i in range(I(188))]}
parents=[I(q+4) for q in bones]
params=[name(I(304)+j*20,0) for j in range(I(300))]
ids={role:names.index(key) if key in names else None for role,key in roles.items()}
valid_hands=all(ids.get(k)!=None for k in ('left','right','middle','elbow'))
def number(text,key):
    hit=re.search(r'(?m)^\s*'+key+r'\s*=\s*([0-9.]+)(?:\s*/\s*([0-9.]+))?\s*[,}]?',text)
    if not hit:return None
    return round(float(hit[1])/float(hit[2] or 1),6)
actions=[]
script=lua.decode('utf8','replace').replace('\r','')
for label,block in re.findall(r'(?ms)^\s*\["([^"]+)"\]\s*=\s*\{(.*?)(?=^\s*\["|\Z)',script):
    m=re.search(r'Sequences\s*=\s*\{([^}]+)\}',block)
    if not m:continue
    links=[x.lower() for x in re.findall(r'"([^"]+)"',m[1])]
    actions.append(dict(key=label,targets=links,length=number(block,'Length'),rate=number(block,'Fps')))
def rle_at(vec,c,i):
    relative=H(vec+c*2)
    if not relative:return 0
    p=vec+relative
    while True:
        items,span=read('BB',p)
        if not 0<items<=span:raise ValueError('invalid encoded run')
        if i<span:return read('h',p+2*min(i+1,items))[0]
        i-=span;p+=2*(items+1)
def wrist_angle(joints):
    a,b,c=(joints[ids[n]][0] for n in ('elbow','left','middle'))
    u=b-a;v=c-b
    return np.degrees(np.arccos(np.clip(u@v/max(1.e-8,np.linalg.norm(u))/max(1.e-8,np.linalg.norm(v)),-1,1)))
def aggregate(desc,observe=None,observe_local=None):
    count=I(desc+16);stride=I(desc+84)
    additive=bool(I(desc+12)&4)
    if count<=0 or count>200000:raise ValueError('Invalid sample count')
    if I(desc+52):raise ValueError('external blocks outside study')
    seen={}
    wrist=[];dist=[];camera=[];active=set()
    prior=None
    for sample in range(count):
        block,k=divmod(sample,stride) if stride else (0,sample)
        if stride and count>stride and sample==count-1:block,k=count//stride+1,0
        if block not in seen:
            p=desc+I(desc+I(desc+80)+block*8+4) if stride else desc+I(desc+56)
            track={}
            while True:
                bone,flags,nextpos=read('BBH',p)
                if flags not in (0,1,32,33,8,12,24,28,48,49,17):raise ValueError('Unsupported pose representation')
                if bone!=255:track[bone]=(flags,p+4)
                if nextpos==0:break
                p+=nextpos
            seen[block]=track
        track=seen[block]
        frame_rotation=[];frame_position=[]
        for j,p in enumerate(bones):
            f,q=track.get(j,(0,0))
            xyz=(0.,0.,0.) if additive else read('3f',p+32)
            quat=(0.,0.,0.,1.) if additive else read('4f',p+44)
            if f&32:
                bits=read('Q',q)[0];q+=8
                v=[(((bits>>d)&2097151)-1048576)/1048576.5 for d in (0,21,42)]
                quat=(*v,(1-2*(bits>>63))*sqrt(max(0,1-np.dot(v,v))))
            if f&8:
                e=[base+mul*rle_at(q,m,k) for m,(base,mul) in enumerate(zip((0.,0.,0.) if additive else read('3f',p+60),read('3f',p+84)))]
                quat=Rotation.from_euler('xyz',e).as_quat();q+=6
            if f&1:xyz=read('3e',q)
            if f&4:xyz=[base+mul*rle_at(q,m,k) for m,(base,mul) in enumerate(zip(xyz,read('3f',p+72)))]
            frame_rotation.append(quat);frame_position.append(xyz)
        mats=Rotation.from_quat(frame_rotation).as_matrix();loc=np.array(frame_position)
        if observe_local is not None:
            observe_local(loc,mats)
        if prior is not None:
            delta=np.linalg.norm(loc-prior[0],axis=1)
            theta=np.degrees(np.arccos(np.clip((np.einsum('ijk,ijk->i',prior[1],mats)-1)*.5,-1,1)))
            # Suppress quantization noise from constant keys at section boundaries.
            live=np.where((delta>.002)|(theta>.05))[0]
            active.update(live)
            if ids['camera'] is not None:camera.append(float(theta[ids['camera']]))
        prior=loc,mats
        if additive or not valid_hands:continue
        joints=[]
        for j,par in enumerate(parents):
            pt,r=loc[j],mats[j]
            if par>=0:
                t,rot=joints[par]
                pt=t+rot@pt;r=rot@r
            joints.append((pt,r))
        if observe is not None:
            observe(joints)
        wrist.append(wrist_angle(joints))
        # A dimensionless shape statistic. Do not retain individual bone transforms.
        left=joints[ids['left']][0]
        right=joints[ids['right']][0]
        middle=joints[ids['middle']][0]
        dist.append(float(np.linalg.norm(left-right)/max(1e-6,np.linalg.norm(left-middle))))
    deg=np.abs(np.diff(wrist));cam=np.array(camera)
    fps=read('f',desc+8)[0]
    def bins(arr):
        return [round(float(x.sum()),2) for x in np.array_split(arr,10)] if len(arr)>=10 else []
    return dict(samples=count,fps=round(fps,6),span=round((count-1)/fps,5) if fps>0 else None,
                sections=len(seen),active=len(active),additive=additive,empty=not any(seen.values()),
                wrist_median=round(float(np.median(wrist)),1) if wrist else None,
                median_span=round(float(np.median(dist)),2) if dist else None,
                cam_turn=round(float(cam.sum()),2) if len(cam) else None,
                upper=bool(ids['upper'] in active) if ids['upper']!=None else None,
                props=sum(ids[n] in active for n in ('prop_a','prop_b')) if None not in (ids['prop_a'],ids['prop_b']) else None,
                wrist_activity=bins(deg),camera_activity=bins(cam))
catalog=list(seq);cache={};out=[]
for key,q in seq.items():
    if opt.sequence and key not in opt.sequence:continue
    if I(q+56)>4096:raise ValueError('Unexpected blend table')
    refs=[H(q+I(q+60)+2*m) for m in range(I(q+56))]
    for n in refs:
        if n not in cache:
            if n>=I(180):raise ValueError('Invalid animation index')
            cache[n]=aggregate(I(184)+100*n)
    inputs=[dict(record=n,**cache[n]) for n in refs]
    layers=[]
    for ix in range(I(q+148)):
        at=q+I(q+152)+ix*24
        link=H(at)
        layers.append(dict(sequence=catalog[link] if link<len(catalog) else None,flags=I(at+4)))
    parameters=[params[I(q+base)] for base in (76,80) if 0<=I(q+base)<len(params)]
    calls=[act['key'] for act in actions if key.lower() in act['targets']]
    out.append(dict(name=key,parameters=parameters,aliases=calls,additive=bool(I(q+12)&4),
                    events=I(q+24),layers=layers,records=inputs))
if opt.sequence and len(out)!=len(set(opt.sequence)):raise ValueError('Sequence missing from this archive')
meta=dict(package=str(archive),title=title,archive_entries=entry_count,model=model,config=config if lua else None,
          model_sha256=hashlib.sha256(b).hexdigest(),lua_sha256=hashlib.sha256(lua).hexdigest() if lua else None,
          version=I(4),bone_count=len(bones),sequence_count=len(seq),descriptor_count=I(180),
          input_records=sum(len(x['records']) for x in out),unique_records=len(cache),parameters=params,
          samples=sum(y['samples'] for x in out for y in x['records']),unique_samples=sum(y['samples'] for y in cache.values()),
          bound_roles=[k for k,v in ids.items() if v is not None],actions=actions,sequences=out)
if opt.sequence:meta['evaluated_sequences']=[r['name'] for r in out]
folder.mkdir(parents=True,exist_ok=True)
(folder/'study.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
print(title,model,'sequences',len(seq),'inputs',meta['input_records'],'unique',len(cache),'samples',meta['samples'],'aliases',len(actions))
