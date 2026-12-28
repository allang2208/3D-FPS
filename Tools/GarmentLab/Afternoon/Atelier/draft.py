"""Draft a second hand-gathered bias cloak and two rolled storm cuffs on the R4 undergarments."""
import os,sys,shutil,json
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
root=Path(os.environ['DN_WORK']);fitted=root.parent/'R4'
for path in ['Author','Game','Pattern','Maps','Logs','Overlays/Pattern','Overlays/Logs','Hood/Game']:
    (root/path).mkdir(exist_ok=True,parents=True)
for file in ['rig.json','form.npz','measure.json']:
    shutil.copy2(fitted/'Author'/file,root/'Author'/file)
for file in ['Hood.json','Hood_BaseColor.png','Hood_NormalDX.png','Hood_ORM.png']:
    shutil.copy2(fitted/'Hood/Game'/file,root/'Hood/Game'/file)
shutil.copy2(fitted/'Pattern/forms.json',root/'Pattern/forms.json')
template=np.load(globals().get('support_cut',fitted/'Author/tailored.npz'))
forms={};blocks={}
def layer(key,base,nr,nc,panels,textile,ease):
    p=template[base]
    h,s=np.meshgrid(np.linspace(0,1,nr),np.arange(nc)/nc,indexing='ij')
    phi=s*np.pi*2
    if key=='Shawl':
        # Pin just to the wearer's right of centre, broad sweep over the opposite shoulder.
        bias=np.sin(phi)*.14-.085*np.cos(2*phi)
        lower=.68+bias+.09*np.sin(3*phi+.47)+.2*np.maximum(-np.cos(phi),0.)**5
        lower=np.clip(lower,.46,.955)
        if 'overhang' in globals():lower=overhang(phi)
        top=.048+.053*np.sin(phi-1)**2
        t=top+(lower-top)*h
    else:
        t=.806+.187*h
    coords=[t*(len(p)-1),3+s*p.shape[1]]
    ref=np.stack([map_coordinates(q,coords,order=3,mode='nearest')for q in np.pad(p,((0,0),(3,3),(0,0)),mode='wrap').transpose(2,0,1)],-1)
    tangent=np.roll(ref,-1,1)-np.roll(ref,1,1)
    N=np.cross(tangent,np.gradient(ref,axis=0));N/=np.maximum(1.e-9,np.linalg.norm(N,axis=-1,keepdims=True))
    ref+=N*(.61 if key=='Shawl' else .32)
    blocks[key]=ref
    inds=np.linspace(0,nr-1,7 if key=='Shawl' else 5).round().astype(int)
    stations=ref[inds]
    radius=np.linalg.norm(stations-np.roll(stations,1,axis=1),axis=2).sum(1)/(2*np.pi)
    tape=np.linalg.norm(np.diff(stations,axis=0),axis=2).mean(1)
    radius=np.convolve(np.pad(radius,(1,1),mode='edge'),[.2,.6,.2],mode='valid')
    # Unroll the average tapered meridian on a support whose axis is the projected length.
    vertical=np.r_[0,np.cumsum(np.sqrt(np.maximum(.86**2,tape**2-np.diff(radius)**2)))]
    drop=np.r_[0,np.cumsum(np.hypot(np.diff(vertical),np.diff(radius)))]
    forms[key]=dict(stations=np.stack([vertical,radius,radius,vertical*0],axis=1).tolist(),
                    drop=drop.tolist(),outer=radius.tolist(),panels=panels,mat=textile,ease=ease,gap=0.,base=base)
layer('Shawl','Mantle',28,112,8,'Wool',1.045)
for s in 'lr':layer('Turn_'+s,'Sleeve_'+s,13,40,4,'Linen',1.024)
np.savez_compressed(root/'Author/drape_blocks.npz',**blocks)
(root/'Overlays/Pattern/forms.json').write_text(json.dumps(forms,indent=2))
print('Added layers',[(k,p['panels']) for k,p in forms.items()])
