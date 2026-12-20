"""Game_R6c M4A1 local tracks, R8 camera and two magazine actors. Units are centimetres."""
from pathlib import Path
import json,sys,os
from functools import lru_cache
T=Path(__file__).resolve().parent
P=T.parents[1]; W=P/'Work'/T.name
MT=P/'Tools/M4A1_MW19_GMod_20261217'; M=P/'Work'/MT.name
G=P/'Work/M4A1_MW19_Game_20261218'
A=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
S=P/'SourceAssets'
sys.path[:0]=[str(MT),str(P/'Tools'/G.name)]
import convert_tracks as c
import motion as m
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from motion import mat,inv,norm,unit,mv,turn,quat,smooth,between
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=1),'utf8')
variants=['OT','DV','AO']
families=['base','angled','vertical','tactical_vertical','canted','prism']
labels=['原厂','晨曦裁决','星陨仪轨']
names=['无握把','共振二代','垂直握把','战术垂直','侧倾握把','棱镜阻手器']
pieces=read(W/'pieces.json')
surf=np.load(W/'surfaces.npz')
piv={n:np.array(x) for n,x in read(W/'pivots.json').items()}
sk,ix,par,rest,ref=c.load_skel_ref('M4')
idx=[ix[n] for n in m.bones]
targets=[ix[n] for n in ['WPN_root','WPN_bolt','WPN_ChargingHandle','WPN_BoltCatch','WPN_Trigger','WPN_SOCKET_Magazine']]
fingers=['thumb','index','middle','ring','pinky']
FI=[i for i,n in enumerate(m.bones) if n.endswith('_l') and n.split('_')[0] in fingers]
H=m.bidx['hand_l'];HR=m.bidx['hand_r']
LEFT=[i for i,n in enumerate(m.bones) if n.endswith('_l')]
RIGHT=[i for i,n in enumerate(m.bones) if n.endswith('_r')]
RCONV=c.R_CONV_T.swapaxes(-1,-2)
F=c.F_FLIP
@lru_cache(maxsize=3)
def source(k):
    r=np.load(G/'Tracks/M4A1'/(k+'.npz'))
    b=mat(m.mats(r['rot'].astype('d')),r['pos'].astype('d'));b[...,:3,:3]*=r['scl'][:,:,None,:]
    for i,j in enumerate(par):
        if j>=0:b[:,i]=b[:,j]@b[:,i]
    g=F@b@F
    g[:,:,:3,:3]/=np.linalg.norm(g[:,:,:3,:3],axis=-2,keepdims=True).clip(min=.00001)
    h=g[:,idx].copy();h[...,:3,:3]=h[...,:3,:3]@RCONV
    body=g[:,ix['WPN_root']]@c.R180Z
    return h,body,g
def seed(f):
    k='idle' if f=='base' else 'Grips/grip_'+f.replace('tactical_','')
    h,body,_=source(k)
    y=inv(body[0])@h[0]
    y[LEFT,:3,3]+=np.array([-.22,1.9,1.08] if f=='base' else [0.,0.,.24])
    if f=='angled':
        common=np.load(W/'mount_seeds.npz')[f]
        y[[H]+FI]=common[[H]+FI]
        y[[H]+FI,:3,3]+=[.05,-1.477,20.14]
    return y
def tris(v,f):
    return np.concatenate([surf[str(i)][:,:3] for i,(g,n,b,ma) in enumerate(pieces)
        if (g==v and b in ['WPN_root','WPN_M16Handguard']) or g==f]).reshape(-1,3,3)
def change(base,x):
    out=base.copy()
    mid=.52*base[m.bidx['middle_01_l'],:3,3]+.48*base[H,:3,3]
    r=Rot.from_rotvec(np.deg2rad(x[3:6])).as_matrix()
    out[[H]+FI]=mat(r,mid+x[:3]-r@mid)@base[[H]+FI]
    for j,d in enumerate(fingers):
        ids=m.chain_ids(d,'l');a=x[6+j*4:10+j*4]
        for i,b in enumerate(ids):
            loc=out[b,:3,3]
            q=out[b,:3,:3]
            r=q@Rot.from_rotvec(np.deg2rad([a[3] if i==0 else 0.,0.,a[i]])).as_matrix()@q.T
            out[ids[i:]]=mat(r,loc-r@loc)@out[ids[i:]]
    return out
def fitpose(v,f):return change(seed(f),np.array(read(W/'Fits'/f'{v}_{f}.json')['x']))
if __name__=='__main__':
    for k in ['idle','aim_idle','ads_in','reload','reload_empty','inspect','super_sprint_out','draw_first','melee_hit_01','fire','reload_drum']:
        h,body,_=source(k);r=inv(body)[:,None]@h
        z=np.load(M/'Animation/Poses'/(k+'.npz'))
        print(k,len(h),'R8 diff',round(norm(body[:,:3,3]-z['actors'][:,0,:3,3]).max(),3),'hL dist',norm(r[:,H,:3,3]-c._HL_IDLE_REL)[::max(1,len(h)//14)].round(1),'hRdist',round(norm(r[:,HR,:3,3]-c._HR_IDLE_REL).max(),2))
        if k=='aim_idle': print(body[0],z['actors'][0,7])
