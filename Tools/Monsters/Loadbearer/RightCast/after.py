"""After the cast keep the hand closed around the chain, including during movement.
A single short chain strike bridges the previous melee contract without reusing an invisible axe.
"""
from pathlib import Path
import json,numpy as np,sys
from scipy.spatial.transform import Rotation as R,RotationSpline
from scipy.interpolate import PchipInterpolator
root=Path(sys.argv[1]);b=root/'Master'
bind=json.loads((b/'bind.json').read_text());names=list(bind)
a={k:np.array(bind[k][1]) for k in names}
raw=np.load(b/'Change.npz')
M=dict(zip(names,raw['poses'].transpose(1,0,2,3)))
H=np.load(b/'hands.npz')
per=np.load(b/'layout.npz')
def unit(x):return x/np.maximum(.00001,np.linalg.norm(x,axis=-1,keepdims=True))
def pose(f):return {s:v[f] for s,v in M.items()}
def tr(x):return x.swapaxes(-1,-2)
def apply(seq,t,side):
    for s in names:
        if s.endswith('_'+side) and not s.startswith(('foot','thigh','ball','calf')):
            p=bind[s][0]
            seq[s]=seq[p]@np.linalg.inv(M[p][t])@M[s][t]
def put(s,T,seq):
    d=seq[s];o=d[:,:3,:3]@a[s]+d[:,:3,3];d[:,:3,:3]=T;d[:,:3,3]=o-T@a[s]
def carry(seq,s,Q):
    p=bind[s][0];seq[s]=seq[p]@np.linalg.inv(Q[p])@Q[s]
def save(key,seq):
    for j in range(1,6):
        s='chain_0'+str(j);p=bind[s][0]
        seq[s]=seq[p]@np.linalg.inv(M[p][-1])@M[s][-1]
    np.save(b/(key+'.npy'),np.stack([seq[s] for s in names],1))
for name,source in [('Hold','Idle'),('Stride','Move')]:
    src=np.load(b/(source+'.npy'));n=len(src)
    seq=dict(zip(names,src.transpose(1,0,2,3)))
    apply(seq,-1,'r');apply(seq,-1,'l')
    save(name,seq)
# Use the already fitted arm postures to lift, accelerate and follow through.
t=np.arange(111)
keys=[0,12,26,40,47,52,56,62,77,94,110]
samples=[306,279,253,243,149,152,155,161,178,214,306]
seq={}
def build(s):
    if s in seq:return
    p=bind[s][0]
    if not p:seq[s]=np.tile(M[s][-1],(len(t),1,1));return
    build(p)
    if s.startswith(('thigh','calf','foot','ball','pelvis','pinky','index','middle','ring','thumb')):
        T=np.tile(np.linalg.inv(M[p][-1])@M[s][-1],(len(t),1,1))
    else:
        x=np.linalg.inv(M[p][samples])@M[s][samples]
        Q=RotationSpline(keys,R.from_matrix(x[:,:3,:3]))(t).as_matrix()
        T=np.tile(np.eye(4),(len(t),1,1));T[:,:3,:3]=Q;T[:,:3,3]=a[s]-Q@a[s]
    seq[s]=seq[p]@T
for s in names:build(s)
save('Sling',seq)
hand=seq['hand_r']
point=hand[:,:3,:3]@(H['right_center']+40*per['handBasis'][:,2])+hand[:,:3,3]
# Swing arc in character space. Simulate no additional damage from the decorative links.
p0=raw['stoneP'][-1];R0=raw['stoneR'][-1]
ref=np.array([-69.,0.,14.])
eye0=p0+R0@ref
def frame(x,z):
    x=unit(x);y=unit(np.cross(z,x));return np.stack([x,y,np.cross(x,y)],-1)
S=np.array([[-1.,0.,0.],[0.,-1.,0.],[0.,0.,1.]])
# Near the strike the tapered head sweeps across the centre line in front.
controls=[(0,eye0,R0),(14,[-288,-125,123],frame([1,.15,0],[0,.78,.62])),
    (32,[-294,16,302],frame([.4,.5,.5],[0,1,.3])),
    (45,[-149,-32,413],frame([.95,.15,.05],[0.,.22,1.])),
    (50,[-89,-189,372],frame([1,0,0],[0,-.97,.25])),
    (56,[-62,-223,169],frame([1,0,0],[0,-.35,-.91])),
    (60,[-53,-184,160],frame([1,0,0],[0,-.28,-.96])),
    (66,[-42,-165,148],frame([1,0,0],[0,-.2,-1.])),
    (85,[-226,-212,129],frame([.6,-.3,-.35],[-.68,.11,-.9])),
    (101,eye0,R0),(110,eye0,R0)]
f=[k[0] for k in controls]
e=PchipInterpolator(f,np.array([k[1] for k in controls]))(t)
rot=RotationSpline(f,R.from_matrix(np.array([k[2] for k in controls])))(t).as_matrix()
stone=np.load(b/'SM_LB_OathStone.npz')['V']
low=-(rot[:,2,:]@stone.T).min(1)+(rot@ref)[:,2]+.3
e[:,2]=np.maximum(low,e[:,2])
dp=e-point
e[:,:2]=point[:,:2]+unit(dp[:,:2])*np.minimum(np.linalg.norm(dp[:,:2],axis=1),np.sqrt(np.maximum(0.,168.5**2-dp[:,2]**2)))[:,None]
o=e-rot@ref
C=np.array([[0.,-1.,0.],[-1.,0.,0.],[0.,0.,1.]])
flip=np.diag([1.,-1.,1.])
q=R.from_matrix(C@rot@flip).as_quat()
v=o@C.T-[0.,0.,124.15]
s=(b/'tether.inl').read_text().split('static const FTransform StrikeTrack')[0]
s+='static const FTransform StrikeTrack[]={\n'
for j in t:s+='    FTransform(FQuat(%.8f,%.8f,%.8f,%.8f),FVector(%.5f,%.5f,%.5f)),\n'%tuple(np.r_[q[j],v[j]])
(b/'tether.inl').write_text(s+'};\n')
print('attack point cm',np.round((o+rot@np.array([-15.,10.,201.]))[54:62],1))
