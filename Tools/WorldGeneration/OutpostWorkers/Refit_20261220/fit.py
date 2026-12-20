import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np, json,pickle,math
from pathlib import Path
from scipy.spatial.transform import Rotation as R
from scipy.sparse import csr_matrix
from functools import lru_cache
old=Path("D:/FPS3D/FPSGAME/Work/OutpostWorkers/WorkFit_20261220")
source=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/OutpostWorkers/Refit_20261220")
def read(name):
    p=Path(name+".json")
    if not p.exists():p=old/p.name
    return json.loads(p.read_text(encoding='utf-8-sig'))
def save(name,data):Path(name+'.json').write_text(json.dumps(data,indent=1,ensure_ascii=False,default=lambda x:x.tolist()),encoding='utf-8')
def mat(tf):
    tf=np.array(tf); s=tf.shape[:-1];v=tf.reshape(-1,10)
    x=np.tile(np.eye(4),(len(v),1,1));x[:,:3,:3]=R.from_quat(v[:,3:7]).as_matrix()*v[:,None,7:]
    x[:,:3,3]=v[:,:3];return x.reshape(s+(4,4))
def edges(t):
    e=np.vstack((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]))
    e=np.sort(e,axis=1).astype('int32')
    return e[np.unique(np.ascontiguousarray(e).view(np.int64),return_index=True)[1]]
def lens(v,e):return np.linalg.norm(v[e[:,1]]-v[e[:,0]],axis=1)
class Mesh:
    def __init__(self,key):
        d=read(key);self.key=key;self.v=np.array(d['v']);self.tri=np.array(d['tri'],np.int32)
        self.slots=d['slots'];self.mt=np.array(d['mat']);self.edges=edges(self.tri)
        if 'bones' not in d:return
        self.skel=d['skel'];self.lods=d['lods']
        self.names=[b[0] for b in d['bones'].values()]
        self.parents=np.array([b[1] for b in d['bones'].values()])
        self.rest=mat([b[2] for b in d['bones'].values()])
        self.inv=np.linalg.inv(self.rest);self.idx={n:i for i,n in enumerate(self.names)}
        self.uv=np.array(d.get('uv',[]))
        v4=np.c_[self.v,np.ones(len(self.v))]
        ind=[];vals=[];ids=[0];ws=[]
        for i,lst in enumerate(d['weights']):
            ws.append(sum(g[1] for g in lst))
            for k,j in lst:
                ind.extend([4*k+n for n in range(4)])
                vals.extend(v4[i]*j/ws[-1])
            ids.append(len(ind))
        self.ws=np.array(ws);self.S=csr_matrix((vals,ind,ids),shape=(len(self.v),len(self.names)*4))
    def skin(self,m):
        return self.S@(m@self.inv)[:,:3,:].transpose(0,2,1).reshape(-1,3)
    def verts(self,slots):return np.unique(self.tri[np.isin(self.mt,slots)])
@lru_cache(None)
def mesh(key):
    p=Path(key+'.pkl')
    if not p.exists() and (old/p).exists():p=old/p
    if not p.exists():p.write_bytes(pickle.dumps(Mesh(key),protocol=5))
    return pickle.loads(p.read_bytes())
wear=['SK_Carpenter_Workwear','SK_MasterArtisan_Workwear','SK_Smith_Outfit']
jobs={'ChopTree':(0,0),'SplitLog':(0,0),'SawLog':(1,1),'CarryLog':(2,2),'PickaxeMine':(3,2),'ChiselStone':(4,1),'CarryStone':(5,0)}
@lru_cache(4)
def clip(key):
    d=read(key+'Anim');b=mesh('BodySK');assert d['keys']==b.names
    return mat(d['frames'])
def vec(v):return np.array(v,dtype=float)
def unit(v):return v/max(np.linalg.norm(v),1e-10)
def palm(m,r):
    def pt(s):return m[mesh('BodySK').idx[s+('_r' if r else '_l')],:3,3]
    h=pt('hand');f=pt('middle_01');u=unit(f-h)
    n=np.cross(pt('index_01')-h,pt('pinky_01')-h)*(-1 if r else 1)
    a=h+u*6.5+unit(n-n.dot(u)*u)*3
    return (a+(f*.55+h*.45)*.30+pt('middle_02')*.25+pt('middle_03')*.25+pt('thumb_02')*.20)*.5
def frame(p,x,scale=(1,1,1)):
    a=np.eye(4);a[:3,3]=p;a[:3,0]=unit(x);a[:3,1]=unit(np.cross([0.,0.,1.],a[:3,0]));a[:3,2]=np.cross(a[:3,0],a[:3,1]);a[:3,:3]*=vec(scale)
    return a
def fixtures(k):
    # Place each station in the local mesh basis (+Y forward).
    d={'SplitLog':('stump',(820,420),(724.9,389.1),18,72,1.05,-.5),
    'SawLog':('rack',(152,-155),(161.3,-20.4),-82,8,1.,6.5),
    'PickaxeMine':('rock',(-1260,-280),(-1116.2,-310.6),168,-12,1.,0.),
    'ChiselStone':('station',(-420,-1080),(-343.7,-1096.2),168,78,1.,0.)}
    if k not in d:return {}
    n,c,p,y,r,s,h=d[k]
    loc=R.from_euler('z',90-y,degrees=True).apply(np.r_[vec(c)-vec(p),h-2.8])
    v=R.from_euler('z',90+r-y,degrees=True).apply([1.,0.,0.])
    return {n:frame(loc,v,[s]*3)}
def tools(k,m):
    f=mesh('BodySK').idx;L=m[f['hand_l']];H=m[f['hand_r']];p=L[:3,3];q=H[:3,3]
    if k in ['ChopTree','SplitLog']:
        return {'BattleAxeSM':H@mat([-13.4449,2.2296,4.4388,-.294757,.138579,.892663,-.311555,1,1,1])}
    if k=='PickaxeMine':
        return {'PickaxeSM':H@mat([-9.1242,2.5224,1.0574,-.338,.118653,.877201,-.319682,1,1,1])}
    if k=='ChiselStone':
        return {'HammerSM':H@mat([-6.456,3.1618,.0763,-.612194,.101275,.777669,-.100956,1,1,1]),'ChiselSM':L@mat([6.4774,-2.713,-.0517,-.942685,-.239617,-.228104,-.043553,1,1,1])}
    if k=='CarryStone':
        return {'CarriedStoneSM':frame((p+q)*.5+[0,2,5.5],[0,1,0])}
    if k=='CarryLog':
        a=m[f['upperarm_r'],:3,3]+[-9,5,11.5]
        return {'CarriedLogSM':frame(a,[0,40,5.5+np.clip(.25*(q[2]-a[2]),-4,6)],[1.2,.56,.56])}
    if k=='SawLog':
        a=(palm(m,True)+palm(m,False))*.5
        x=unit((vec([-.03,131.99,0])-a)*[1,1,0])
        return {'CrosscutSawSM':frame(a+74.7*x-[0,0,24.75],x,[.9]*3)}
    return {}
def xf(v,t):return v@t[:3,:3].T+t[:3,3]
def unpack(t):
    rot=t[:3,:3];s=np.linalg.norm(rot,axis=0)
    return [*t[:3,3],*R.from_matrix(rot/s).as_quat(),*s]
def setup():
    for key in ['BodySK',*wear,'Head']:
        b=mesh(key);print(key,len(b.v),b.ws.min(),b.ws.max(),b.uv.shape,flush=True)
    d={}
    for k in jobs:
        frames=clip(k)
        d[k]=[dict(tools={n:unpack(t) for n,t in tools(k,m).items()},head=unpack(m[mesh('BodySK').idx['head']]@mesh('Head').inv[mesh('Head').idx['head']]),fixtures={n:unpack(t) for n,t in fixtures(k).items()},hands=[m[mesh('BodySK').idx['hand_'+s],:3,3].tolist() for s in ['l','r']]) for m in frames]
    save('placement',d)
