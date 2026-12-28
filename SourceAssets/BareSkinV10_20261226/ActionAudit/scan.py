"""Data-model key audit on saved LOD0s. The grouping selects a default native carrier even
for archived sequences. Runtime aliases and linked followers are reported separately."""
import os,sys,struct,ctypes,re,collections,time,json
from pathlib import Path
S=Path(__file__).resolve().parent
sys.path.insert(0,str(S.parent))
from meshio10 import *
from scipy.spatial.transform import Rotation
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
D=W/'ActionAudit'
registry=load(D/'registry.json')
layout=load(W/'layout.json')
mesh_paths=group('main')
settings=load(W/'settings.json')['meshes']
seqs=registry['sequences']
rigs=collections.defaultdict(list)
for k,v in settings.items():rigs[v['bones'].split('.')[0]].append(k)
def carrier(path,sk):
    candidates=rigs[sk]
    if len(candidates)==1:return candidates[0]
    low=path.lower();label=low.split('/')[-1]
    side='l'if '/l/' in low or '_l_'in label else 'r'if '/r/'in low or '_r_'in label else ''
    if sk.endswith('/SK_M4_HK416_Skeleton'):
        for w,k in [('a762','e0cb48da41c7'),('akm','f0dd0b4a286f'),('svch','dcc972ea4a4c'),('svd','a0cd930b648e'),('saiga','1c1b1bdd7528'),('traversal','03b22bee09ce'),('powerfist','01e184ddd1b7'),('lmg201','76c36e674403')]:
            if w in label or w in low and w!='akm':return k if k in candidates else '56a5bcfd1c23'
        return '56a5bcfd1c23'
    if sk.endswith('/SK_AzureRunesword_Manny_Skeleton'):
        if any(w in low for w in ['kukri','hatchet','shield','throwable','torch','frostcrystal']):return '69b456860b97'
        return 'bd9cd6c23b32'
    if sk.endswith('/SK_DW715_Manny_Skeleton'):
        rsh='rsh' in low
        return ({'l':'cead43e5670c','r':'097a7414d973','':'766bd190a35b'} if rsh else {'l':'6015933acea4','r':'7227cfd1311f','':'9dffa645b311'})[side]
    if sk.endswith('/SK_M1911_Manny_Skeleton'):
        return {'l':'030e728d6dae','r':'ec2977fc7575','':'8f309afe12dd'}[side]
    if sk.endswith('/SK_RusticPickaxe_Skeleton'):
        if 'productiontools' in low:return 'ea2b1a46dd38'
        return 'df8a9cada268' if 'sprint'in low else 'e265bf95206c'
    if sk.endswith('/SK_M16_Manny_Skeleton'):
        if '_ao_'in label or 'astral'in low:return '7f36affa4166'
        if '_dv_'in label or 'dawn'in low:return '4da0ec690366'
        return 'de90d9096119'
    if sk.endswith('/SK_ASH12_Manny_Skeleton'):
        if 'eclipse'in low:return '8c17f38f1f81'
        if 'roseline'in low:return 'cd8346fdfcf1'
        return '4ebf03215f85'
    if sk.endswith('/SK_QBZ191_Manny_Skeleton'):return 'c7c7bd93ebfa'
    if sk.endswith('/SK_HK416_Manny_Skeleton'):return '3384fcb82a9e'
    if 'PitViper2011/Integrated' in sk and 'Dual' in sk:
        return next(k for k in candidates if ('Integrated'in mesh_paths[k])==('Mixed'not in path and 'PairSprint'not in path))
    if 'Super90/Cransh' in sk:return '0907af413e66'
    return next((k for k in candidates if '/Characters/'not in mesh_paths[k]),candidates[0])

class Anim:
    def __init__(self,path,head=False):
        b=(D/'raw'/(key(path)+'.bin')).read_bytes();at=0
        def string():
            nonlocal at
            n=struct.unpack_from('<i',b,at)[0];at+=4
            val=b[at:at+abs(n)*(2 if n<0 else 1)]
            at+=len(val)
            return val.decode('utf-16-le' if n<0 else 'ascii')[:-1]
        self.path=string().split('.')[0];self.sk=string().split('.')[0]
        assert self.path==path
        self.n,num,den,self.length,self.add,self.count=struct.unpack_from('<3if2i',b,at);at+=24
        self.fps=num/den
        self.track={}
        for _ in range(self.count):
            name=string().lower()
            n=struct.unpack_from('<i',b,at)[0];at+=4
            assert n in (1,self.n)
            self.track[name]=np.frombuffer(b,dtype='<f4',count=n*10,offset=at).reshape(n,10)
            at+=40*n
        assert at==len(b)
def meta(n):
    s=n.split('_')
    if n.startswith('JC_Grip_') and len(s)==7:return [int(s[2]=='R'),5]+[0]*4+list(map(float,s[3:]))
    if n.startswith('JC_Pose_') and len(s)==11:return [int(s[2]=='R'),6]+[float(t.replace('m','-'))for t in s[3:]]
    m=re.match('JC_(WristFlexA|WristFlexB|WristRadial|WristUlnar|ElbowFlex[0-9]+)_([LR])$',n)
    if m:return [int(m[2]=='R'),int(m[1][9:]) if m[1].startswith('Elbow')else ['','WristFlexA','WristFlexB','WristRadial','WristUlnar'].index(m[1])]+[0]*8
metrics=np.dtype([(n,'i4')for n in 'l r wl wr front wfront'.split()]+[(n,'f4') for n in 'fl dl fr dr el er'.split()])
dll=ctypes.CDLL(str(D/'skin_scan.dll'))
dll.scan.argtypes=[ctypes.c_int]*5+[ctypes.c_void_p]*15
class Rig:
    def __init__(self,k,m=None):
        if m is None:m=Mesh(k,'check')
        self.m=m;self.k=k
        self.names=[n.lower()for n in m.bones];self.nb=len(m.bones)
        self.refs=np.array([[*b['t'],*b['q'],*b['s']] for b in m.bones.values()],dtype='d')
        self.parents=np.array([b['parent']for b in m.bones.values()],dtype='i4')
        tr=self.refs[:,:3];qr=Rotation.from_quat(self.refs[:,3:7]);sc=self.refs[:,7:10]
        pr=self.parents[1:]
        self.loc=self.refs.copy()
        self.loc[1:,:3]=qr[pr].inv().apply(tr[1:]-tr[pr])/sc[pr]
        self.loc[1:,3:7]=(qr[pr].inv()*qr[1:]).as_quat()
        self.loc[1:,7:10]=sc[1:]/sc[pr]
        self.ix=[];left=np.full(len(m.p),1.e6);right=left.copy()
        for s in 'lr':
            names=['upperarm','lowerarm','hand','lowerarm_twist_01','middle_01']+[f+'_'+j for f in ('index','middle','ring','pinky')for j in ('metacarpal','01','02')]
            ids=[self.names.index(n+'_'+s)if n+'_'+s in self.names else -1 for n in names]
            if min(ids)<0:ids=[-1]*17
            self.ix.extend(ids)
            if ids[0]>=0 and s in layout[k]['sides']:
                dist=np.linalg.norm(m.p-tr[ids[2]],axis=1)
                if s=='l':left=dist
                else:right=dist
        self.ix=np.array(self.ix,dtype='i4')
        side=np.where(left<right,-1,1).astype('i4')
        dist=np.minimum(left,right)
        tok=dist[m.t].max(1)
        self.faceid=np.flatnonzero(tok<22.)
        ids,t=np.unique(m.t[self.faceid],return_inverse=True)
        self.ids=ids;t=t.reshape(-1,3)
        assert len(t)>0,(k,self.names)
        mask=np.where(tok<5.5,2,np.where(tok<20,1,0))*side[m.t[:,0]]
        self.face=np.ascontiguousarray(np.c_[t,mask[self.faceid]],'i4')
        self.p=m.p[ids].copy()
        _,weld=np.unique(self.p.round(4),axis=0,return_inverse=True)
        self.weld=np.ascontiguousarray(weld,'i4')
        self.skin=np.empty((len(ids),12),[('i','i4'),('w','f4')])
        self.skin['i']=m.v['bone'][ids];self.skin['w']=m.v['w'][ids]
        remap=np.full(len(m.p),-1);remap[ids]=np.arange(len(ids))
        spec=[];idx=[0];delta=[]
        for name,d in m.morph.items():
            info=meta(name)
            if not info or self.ix[17*info[0]]<0:continue
            i=remap[m.lookup[d['v']]];ok=i>=0
            if not ok.any():continue
            dd=d[ok].copy();dd['v']=i[ok]
            delta.append(dd);idx.append(idx[-1]+len(dd));spec.append(info)
        self.spec=np.ascontiguousarray(spec,dtype='d');self.index=np.array(idx,'i4')
        self.delta=np.concatenate(delta)
    def inputs(self,a):
        frames=np.broadcast_to(self.loc,(a.n,*self.loc.shape)).copy()
        for i,n in enumerate(self.names):
            if n in a.track:frames[:,i]=a.track[n]
        return frames
    def run(self,frames,detail=False):
        count=len(frames);met=np.zeros(count,metrics);totals=np.zeros(len(self.face),'i4')
        mask=np.zeros((count,len(self.face)),np.uint8) if detail else None
        pose=np.empty(frames.shape,dtype='d') if detail else None
        args=(self.parents,self.ix,self.refs,frames,self.p,self.skin,self.face,self.weld,self.spec,self.index,self.delta,met,totals,mask,pose)
        rc=dll.scan(count,self.nb,len(self.p),len(self.face),len(self.spec),*[x.ctypes.data if x is not None else None for x in args])
        assert rc==0,(rc,self.k)
        return met,totals,mask,pose
@lru_cache(maxsize=6)
def rig(k):return Rig(k)
def inspect(args):
    k,path=args
    a=Anim(path)
    assert settings[k]['bones'].split('.')[0]==a.sk
    v=rig(k)
    x=v.inputs(a);res,totals,_,_=v.run(x)
    tag=key(path)+'_'+k
    np.savez_compressed(D/'counts'/(tag+'.npz'),metrics=res,faces=v.faceid[totals>0],hits=totals[totals>0])
    bad=res['l']+res['r'];wr=res['wl']+res['wr']
    return dict(path=path,mesh=k,keys=a.n,fps=a.fps,additive=a.add,tracks=a.count,arm_tracks=sum(n.startswith(('upperarm_','lowerarm_','hand_','index_','thumb_'))for n in a.track),frames_bad=int((bad>0).sum()),total=int(bad.sum()),max=int(bad.max()),wr=int(wr.sum()),worst=int(bad.argmax()),front=int(res['front'].sum()),wfront=int(res['wfront'].sum()),swing_max=float(np.max([np.abs(res[f]).max()for f in ['fl','fr','dl','dr']])))
def plan():
    return sorted([(carrier(n,v['skeleton']),n) for n,v in seqs.items()])
if __name__=='__main__':
    jobs=plan()
    if len(sys.argv)>1:
        if sys.argv[1]=='smoke':jobs=[(key(c['mesh']),c['sequence'])for c in load(R/'Results.json')['animations']]
        else:jobs=[tuple(row)for row in load(D/(sys.argv[1]+'.json'))]
    (D/'counts').mkdir(exist_ok=True)
    start=time.time();count=0
    report=sys.argv[1] if len(sys.argv)>1 else 'main'
    with (D/(report+'.jsonl')).open('w',encoding='utf-8')as f, ThreadPoolExecutor(max_workers=10) as pool:
        for i,rec in enumerate(pool.map(inspect,jobs)):
            f.write(json.dumps(rec)+'\n');count+=rec['keys']
            if (i+1)%30==0:
                f.flush();print(i+1,len(jobs),count,int(time.time()-start),flush=True)
    print('DONE',len(jobs),count,time.time()-start)
