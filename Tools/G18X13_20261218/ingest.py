"""Decode the user's local GMA for this project. No evaluation of Lua or installation."""
from pathlib import Path
import os,sys,struct,re,runpy,json,numpy as np
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent;job=here.parents[1]/'Work'/here.name
arc=Path(os.environ.get('FPS_GMOD_PISTOLS','E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma'))
job.mkdir(exist_ok=True,parents=True)
branch=sys.argv[1] if len(sys.argv)>1 else 'base'
if branch!='base':
    job=job/branch
    job.mkdir(exist_ok=True)
arg=['--gma',str(arc),'--class-id','mg_iw9_golf18']
if branch!='base':arg+=['--mdl','models/easy/mw/weapons/vm_iw9_golf18_'+branch+'.mdl']
base=here.parent/'GModMotion'
(sys.path.insert(0,str(base)))
from inventory import index,script
def reader():
    with arc.open('rb') as f:meta,entries,begin=index(f)
    def get(name):
        offset,size,_=entries[name.lower()]
        with arc.open('rb') as f:
            f.seek(begin+offset);return f.read(size)
    return get,entries
def decode():
    p=base/'study.py'
    sys.argv=[str(p)]+arg+['--out',str(job/'study')]
    runpy.run_path(str(p))
    catalog=json.loads((job/'study/study.json').read_text(encoding='utf8'))
    sys.argv=[str(p)]+arg+['--sequence','idle','--out',str(job/'neutral')]
    m=runpy.run_path(str(p))
    if m['meta']['model_sha256']!=catalog['model_sha256']:raise ValueError('MDL changed')
    I,H,R=m['I'],m['H'],m['read'];raw=m['b']
    names=[s.lower() for s in m['names']];nb=len(names)
    folder=job/'native';folder.mkdir(exist_ok=True)
    get,entries=reader();lua=script(get(catalog['config']))
    cues={};js=dict(names=names,parents=m['parents'],sequences={},actions=catalog['actions'],source=catalog['model'],sha256=catalog['model_sha256'])
    for k,block in re.findall(r'(?ms)^\s*\["([^"]+)"\]\s*=\s*\{(.*?)(?=^\s*\["|\Z)',lua):
        cues[k]=[list(t) for t in re.findall(r'Time\s*=\s*([\d./ ]+),.{0,150}?DoSound\(Sound\("([^"]+)"',block,re.S)]
    for row in catalog['sequences']:
        k=row['name'];q=m['seq'][k]
        weights=np.frombuffer(raw,'<f4',nb,q+I(q+156)).copy()
        L=[]
        for j,layer in enumerate(row['layers']):
            o=q+I(q+152)+24*j
            L.append(dict(**layer,window=list(R('4f',o+8))))
        records=[]
        for r in row['records']:
            ix=r['record'];frames=[];rot=[]
            def collect(x,y):frames.append(x);rot.append(y)
            m['aggregate'](I(184)+100*ix,observe_local=collect)
            Q=Rotation.from_matrix(np.array(rot).reshape(-1,3,3)).as_quat().reshape(len(rot),nb,4)
            Q[1:]*=np.cumprod(np.where((Q[1:]*Q[:-1]).sum(-1)<0,-1.,1.),axis=0)[:,:,None]
            np.savez(folder/(str(ix)+'.npz'),p=np.array(frames,'f'),q=Q.astype('f'),weight=weights)
            records.append({v:r[v] for v in ('record','active','samples','fps','span','additive')})
        events=[]
        for j in range(I(q+24)):
            off=q+I(q+28)+80*j
            ev=raw[off+12:off+76].split(b'\0')[0].decode('utf8','replace')
            events.append([R('f',off)[0],I(off+4),ev])
        js['sequences'][k]=dict(parameters=row['parameters'],flags=I(q+12),layers=L,records=records,events=events,aliases=row['aliases'],cues={n:cues.get(n,[]) for n in row['aliases']})
        print(k,I(q+12),row['parameters'],len(events),flush=True)
    (job/'source.json').write_text(json.dumps(js,indent=2))
if __name__=='__main__':decode()
