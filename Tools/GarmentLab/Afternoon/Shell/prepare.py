"""Carry the fitted blocks and solved garment state into a new surface revision, without changing R5."""
from pathlib import Path
import os,json,shutil,sys
import numpy as np
from scipy.ndimage import gaussian_filter,map_coordinates
kit=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(kit))
from loom import root,a,g,unit
ref=Path(os.environ['AF_BASE'])/'Garments/R5'
for k in ['Author','Game','Logs','Maps','Pattern','Overlays/Pattern','Hood/Game','Hood/Author','Hood/Maps']:
    (root/k).mkdir(exist_ok=True,parents=True)
for name in ['Author/rig.json','Author/form.npz','Author/measure.json','Author/overlays.json','Author/layers.npz',
             'Pattern/forms.json','Overlays/Pattern/forms.json','Hood/Game/Hood.json','Hood/Author/tailored.npz','Hood/Author/high.npz']:
    donor=ref.parent/'R4' if name.startswith('Hood/Author/') else ref
    shutil.copy2(donor/name,root/name)
# Restore the lower-frequency deformations from the solved, skinned R5 surfaces.
# Keep all base seam pairs, wrist/neck contacts and weight arrays intact.
old=np.load(ref/'Author/tailored.npz');old_high=np.load(ref/'Author/high.npz')
new={};hi={}
def normal(q,closed):
    du=np.roll(q,-1,1)-np.roll(q,1,1) if closed else np.gradient(q,axis=1)
    return unit(np.cross(du,np.gradient(q,axis=0)))
def fields(p,closed):
    return np.meshgrid(np.linspace(0.,1.,len(p)),np.linspace(0.,1.,p.shape[1],endpoint=not closed),indexing='ij')
def ridge(phase):
    x=.5+.5*np.cos(phase)
    return x**3.45-.24*x
def resample(p,shape,closed):
    h,u=fields(np.empty(shape[:2]),closed)
    coords=[h*(len(p)-1),u*(p.shape[1] if closed else p.shape[1]-1)]
    if closed:
        p=np.pad(p,((0,0),(3,3),(0,0)),mode='wrap');coords[1]+=3
    return np.stack([map_coordinates(k,coords,order=3,mode='nearest') for k in p.transpose(2,0,1)],-1)
def bell(q):return np.exp(-q*q)
def ease(x):
    x=np.clip(x,0.,1.);return x*x*(3.-2*x)
for key in old_high.files:
    p=old[key].copy();closed=key!='Coat';H,S=fields(p,closed);phi=S*2.*np.pi
    N=normal(p,closed);x,y,z=p.transpose(2,0,1)
    if key=='Coat':
        # Broad bias folds grow outward from each dart. Keep the central walking split intact.
        r=ease((H-.51)/.48)*(.34+.78*ridge(10.9*phi+.62*np.sin(6*H)+.22*np.sin(5*phi)))
        r*=ease(np.minimum(S,1-S)*25.)
        r+=.25*bell((z-101.3)/4.6)*ridge(z*1.7+np.sin(phi)*3.5)
    elif key in ('Shawl','Mantle'):
        angle=np.arctan2(np.sin(phi+.315),np.cos(phi+.315))
        phase=H*14.+3.2*np.sin(angle)+.75*np.cos(3*phi)+.6*np.sin(5*phi+3*H)
        r=(.08+.34*ridge(phase))*np.sin(H*np.pi)**1.5*(1-.86*bell(angle/.25))
        if key=='Mantle':r*=.58
    elif key=='Scarf':
        r=.135*ridge(H*18+np.sin(phi)*3.6)*np.sin(H*np.pi)**2
    elif key.startswith('Sleeve'):
        r=(.14+.28*ridge(64*H+np.sin(2*phi)*2.96+.45*np.sin(5*phi)))*bell((H-.57)/.14)
    elif key.startswith('Leg'):
        r=(.16+.246*ridge(H*63+2.7*np.sin(phi)))*bell((H-.72)/.065)
    else:r=np.zeros_like(H)
    displace=N*r[...,None]
    new[key]=p+displace;new[key+'_w']=old[key+'_w']
    hp=old_high[key];high=hp+resample(displace,hp.shape,closed)
    h,u=fields(high,closed)
    slub=.012*np.sin(167*u+4*np.cos(h*27))+.016*ridge(241*h+6.0*np.sin(40*u))
    if key in ('Mantle','Shawl'):
        slub+=.042*ridge(65*h+3.6*np.sin(21*u))*ease((h-.27)/.63)
    hi[key]=(high+normal(high,closed)*slub[...,None]).astype('f')
np.savez_compressed(a/'tailored.npz',**new)
np.savez_compressed(a/'high.npz',**hi)
print('Re-cut relief',len(hi),'panels; preserved R5 fit weights')
