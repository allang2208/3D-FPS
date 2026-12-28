"""Collect the active Kaitlin bind surface and make centimetre stations and sewing forms."""
import os,sys,json,numpy as np,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Wardrobe20261226'))
from metrics import unpack,key,meta,table,sha,disk,save
out=Path(os.environ['DN_WORK'])
for sub in ['Pattern','Logs','Author','Game','Maps']:
    (out/sub).mkdir(parents=True,exist_ok=True)
ref=table('player_body')['body_variants']['kaitlin']['body_mesh']
driver=table('modular_outfits')['body_variants']['kaitlin']['profiles'][ref]
body=driver['native_bare_skin']
k=key(body); receipt=meta(k)
if sha(disk(body))!=receipt['sha256']:raise RuntimeError('Re-export revised Kaitlin bind surface')
bones,a=unpack(k,True)
v=a['v'].copy();t=a['t'].copy();w=a['w'].copy()
save(out/'Author/rig.json',dict(source=receipt,driver=ref,bones=bones))
np.savez_compressed(out/'Author/form.npz',v=v,t=t,w=w,n=a['normal'],uv=a['tex'],sec=a['sec'])
J={b['name']:np.array(b['tf'][:3]) for b in bones}
sections={}
for z,cut in [(76,22),(84,22),(92,19),(98,19),(105,17),(110,17),(115,16),(120,16),(125,15),(131,16),(135,17)]:
    q=v[(abs(v[:,2]-z)<1.4)&(abs(v[:,0])<cut)]
    lo,hi=q.min(0),q.max(0);rx,ry=(hi-lo)[:2]/2
    sections[str(z)]=[float(x) for x in (rx,ry,(hi[1]+lo[1])/2,np.pi*(3*(rx+ry)-np.sqrt((3*rx+ry)*(rx+3*ry))))]
def length(A,B):return np.linalg.norm(J[A]-J[B])
u=length('upperarm_l','lowerarm_l');l=length('lowerarm_l','hand_l')
save(out/'Author/measure.json',dict(frame='UE bind cm; +Y front, +X left, Z up',sections_rx_ry_cy_circ_cm=sections,shoulder_span=float(length('upperarm_l','upperarm_r')),arm=[float(u),float(l)],wrist=J['hand_l'].tolist(),neck=J['neck_01'].tolist(),femur=float(length('thigh_l','calf_l')),ankle=J['foot_l'].tolist()))
def body_at(z):
    axis=list(map(float,sections))
    return np.array([np.interp(z,axis,[f[i] for f in sections.values()]) for i in range(3)])
def torso(z,ex,ey):
    x,y,c=body_at(z)
    return [z,x+ex,y+ey,c]
pieces={}
def cloth(name,stations,panels,mat,ease=1.025,gap=0.):
    z,x,y,c=np.array(stations).T
    # Meridional length of the fitted shell including the shoulder slope.
    h=np.r_[0,np.cumsum(np.sqrt(np.diff(z)**2+np.diff((x+y)*.5)**2))]
    arc=np.pi*(3*(x+y)-np.sqrt((3*x+y)*(x+3*y)))
    pieces[name]=dict(stations=stations,drop=h.tolist(),outer=(arc/np.pi*.5).tolist(),panels=panels,mat=mat,ease=ease,gap=gap)
cloth('Tunic',[[138,7.5,7,-1],[135,16,9,-1],[131,18.7,11.6,0]]+[torso(z,1.9,2.35) for z in [125,120,115,110,105,98,92,84,76]]+[[69,22.8,15,2]],6,'Twill')
cloth('Coat',[[138,8,7.7,-1],[135,17,10.3,-1],[131,19.6,13.,0]]+[torso(z,3.25,3.7) for z in [125,120,115,110,105,98,92,84,76]]+[[67,24.8,17,2],[53,27.,18.8,1],[40,29,21,.5],[29,30.5,22,-.8]],8,'Linen',1.045,.105)
cloth('Mantle',[[141,8.5,8.3,-1],[138,14,11.6,-1],[134,21,13.6,-.6],[129,26,15.7,0],[124,30,17.6,.65],[118,34,19.6,1.25],[115,35.5,20.5,1.3]],8,'Wool',1.07)
cloth('Scarf',[[144,8,7.9,-.3],[141,9.2,9.4,-.4],[138,11.3,10.7,-.6],[135,12.4,12.6,0]],4,'Scarf',1.065)
for side in ['l','r']:
    cloth('Sleeve_'+side,[[d,r,r,0]for d,r in [(-5,4),(-2,6.2),(2,7.9),(8,7.55),(15,6.8),(u-4,6.1),(u,5.9),(u+6,6.1),(u+12,5.6),(u+l-6,4.75),(u+l-.2,4.6)]],4,'Linen',1.05)
    cloth('Leg_'+side,[[z,x,y,0] for z,x,y in [(91,9.3,12.6),(82,10.65,12.8),(75,10.6,11.25),(64,9.35,9.45),(55,7.55,8.7),(46,6.2,7.4),(38,6.85,7.45),(31,6.4,6.65),(20,5.,5.3),(12,4.4,4.7)]],4,'Breeches',1.02)
save(out/'Pattern/forms.json',pieces)
print(body,len(v),'vertices',len(bones),'bones','arms',u,l)
