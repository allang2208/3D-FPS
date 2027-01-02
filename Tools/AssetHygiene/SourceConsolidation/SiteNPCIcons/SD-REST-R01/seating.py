"""Furniture exchange in local site coordinates with the profile's nominal scale.
Reads the four production libraries in runtime order; no actor placement or collision query.
"""
import math,json,sys,os,hashlib,shutil,subprocess,gzip
from pathlib import Path
H=Path(__file__).resolve().parent
def load(p):return json.loads(p.read_bytes())
def save(p,data):p.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
files=['furniture_rest.json','apartment_furniture_rest.json','village_furniture_rest.json','hedgemaze_furniture_rest.json']
if sys.argv[1]=='generate':
    sets={};kinds={};roles={}
    for name in files:
        d=load(H/name);kinds.update(d['types']);roles.update(d['clips'])
        for profile in d['furniture']:sets[profile['mesh']]={**profile,'source':name}
    bodies=load(H/'player_body.json')
    clips={}
    for role,clip in roles.items():
        tracks={name:b['clips'][role]for name,b in [('default',bodies),*bodies['body_variants'].items()]if name=='default' or b.get('ready')}
        keys=clip['camera']
        clips[role]=dict(clips=tracks,duration=clip['duration'],eyes=[row[:3] for row in keys],pitch=[row[3]for row in keys],yaw=[row[4]if len(row)>4 else 0 for row in keys])
    rows=[]
    for mesh,profile in sets.items():
        scale=profile.get('scale',[1,1,1])
        for i,s in enumerate(profile['slots']):
            kind=s['kind'];p=kinds[kind]
            anchor=[a*b for a,b in zip(scale,s['seat'])]
            anchor[2]-=p['surface_height']
            angle=math.radians(s['yaw']);c=math.cos(angle);sn=math.sin(angle)
            paths=[]
            for mirror in ([False,True] if profile.get('either_bed_side')or profile.get('sit_from_either_edge')else [bool(s.get('mirror'))]):
                a,b,z=p['entry_offset'];dx=b;dy=a if mirror else -a
                xyz=[anchor[0]+dx*c-dy*sn,anchor[1]+dx*sn+dy*c,anchor[2]+z]
                paths.append(dict(yaw=s['yaw']+(-1 if mirror else 1)*p['entry_yaw'],mirror=mirror,approach=xyz))
            bindings=['Rest.'+kind+'.'+phase for phase in ('Enter','Idle','Exit')]
            assert all(r in clips for r in bindings)
            rows.append(dict(mesh=mesh,slot=i,kind=kind,scale=scale,anchor=anchor,seatYaw=s['yaw'],focus=s.get('focus',s['seat']),routes=paths,roles=bindings,source=profile['source']))
    save(H/'slots.json',dict(entries=rows,clips=clips,profiles=len(sets),types=len(kinds)))
else:
    R=H.parents[4];E=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons/SD-REST-R01'
    mode=sys.argv[1];assert mode in ('isolated','official')
    dst=Path(sys.argv[2]).resolve();dst.mkdir(exist_ok=False,parents=True)
    if mode=='isolated':
        src=[R/'Content/ColdSteelData'/name for name in files+['player_body.json']]+[Path(__file__).resolve(),R/'Source/FPSGAME/Movement/FPSFurnitureRestComponent.cpp']
        save(E/'seating.json',{p.relative_to(R).as_posix():sha(p) for p in src})
    for n,h in load(E/'seating.json').items():
        p=R/n;q=dst/p.name;shutil.copyfile(p,q);assert sha(p)==sha(q)==h
    subprocess.run([sys.executable,'-I','-B',str(dst/'seating.py'),'generate'],cwd=dst,check=True)
    raw=dst/'slots.json'
    data=load(raw)
    pkgs={r['mesh']for r in data['entries']}|{p for r in data['clips'].values()for p in r['clips'].values()}
    metrics=dict(slotCount=len(data['entries']),profiles=data['profiles'],types=data['types'],roles=len(data['clips']),boundClips=sum(len(r['clips'])for r in data['clips'].values()),sha256=sha(raw),packages={p:sha(R/'Content'/(p[6:].split('.')[0]+'.uasset'))for p in pkgs})
    if mode=='official':
        assert load(H/'seating-isolated.json')==metrics
        (E/'slots.json.gz').write_bytes(gzip.compress(raw.read_bytes(),mtime=0))
    print(mode,{k:v for k,v in metrics.items() if not isinstance(v,dict)})
    save(H/('seating-'+mode+'.json'),metrics)
