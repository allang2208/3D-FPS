"""Reconcile adjacent shoulder layers and distribute the back pleat over the pelvis, in bind space."""
import os,sys,json
from pathlib import Path
import numpy as np
a=Path(os.environ['DN_WORK'])/'Author'
old=Path(os.environ['AF_TEN'])/'Author'
src=dict(np.load(old/'tailored.npz'))
rig=json.loads((a/'rig.json').read_bytes())
bones=[b['name']for b in rig['bones']]
def bell(t):return np.exp(-t*t)
def ease(t):
    t=np.clip(t,0.,1.);return t*t*(3-2*t)
def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-9)
def normal(p,wrap):
    u=np.roll(p,-1,1)-np.roll(p,1,1) if wrap else np.gradient(p,axis=1)
    return unit(np.cross(u,np.gradient(p,axis=0)))
def bind(current,controlled,target):
    # The zero-influence region is byte-identical to the approved drape.
    ids=np.flatnonzero(controlled.ravel()>.00001)
    if not len(ids):return current
    w=current.reshape(-1,6,2)[ids]
    names=np.unique(np.r_[w[:,:,0].ravel(),[bones.index(n)for n in target]]).astype(int)
    dense=np.zeros((len(ids),len(names)))
    np.add.at(dense,(np.arange(len(ids))[:,None],np.searchsorted(names,w[:,:,0].astype(int))),w[:,:,1])
    f=controlled.ravel()[ids]
    dense*=1-f[:,None]
    for n,v in target.items():
        dense[:,np.searchsorted(names,bones.index(n))]+=f*v.ravel()[ids]
    idx=np.argsort(-dense,axis=1)[:,:6]
    strength=np.maximum(0,np.take_along_axis(dense,idx,axis=1))
    strength/=strength.sum(1,keepdims=True)
    result=current.copy()
    result.reshape(-1,6,2)[ids]=np.stack([names[idx],strength],axis=2)
    return result
def yoke(key,p,w,c):
    x,y,z=p.transpose(2,0,1)
    lateral=abs(x);h=np.linspace(0,1,len(p))[:,None]
    outer=key in ('Mantle','Shawl')
    sleeve=key.startswith('Sleeve_')
    q=p.copy()
    gate=ease((lateral-8.)/7.6)*ease((z-117.)/9.2)
    if outer:
        edge=bell((y+2.1)/8.2)*ease((lateral-16.4)/9.1)
        blend=gate*ease((lateral-8.)/6.5)
        # The ridge runs around the shoulder, not across the throat.
        spread=c.get('spread',.46)*edge*(.7+.3*ease((h-.43)/.57))
        q[:,:,0]+=np.sign(x)*spread
        q[:,:,1]+=spread*.54*np.tanh((y+2.1)*.33)
        q[:,:,2]+=gate*.165*bell((z-135.)/4.5)
    elif sleeve:
        blend=gate*ease((z-115.)/10.)
        # Shape the sleeve head under the second shoulder layer.
        cap=c.get('cap',0.)*ease((z-128.)/8.)*ease((lateral-9.)/5.)
        q[:,:,2]-=cap
        q[:,:,0]-=.24*cap*np.sign(x)
    else:
        # Skive the top of both concealed facings under the armhole. Keep the seam
        # closed and taper into the existing dart below the shoulder blade.
        hem=gate*ease((z-128.65)/8.8)
        q[:,:,0]-=np.sign(x)*hem*.49
        q[:,:,1]-=np.tanh((y+2.)*.4)*.25*hem
        q[:,:,2]-=c.get('tuck',1.81)*hem
        if key=='Tunic':
            # Keep a few mm of facing beneath the scapular seam on a twist.
            q[:,:,2]+=c.get('facing',0.)*hem*bell((lateral-14.)/3.6)*bell((y+6.)/3.1)
        blend=gate*ease((z-123.)/8.6)
    # A common continuous weight field around each deltoid. Measure across its
    # surface rather than interpolating dissimilar indices in the two patterns.
    x,y,z=q.transpose(2,0,1)
    lateral=abs(x)
    arm=ease((lateral-c.get('arm',14.4)+.18*(132.-z))/c.get('width',11.5))
    if c.get('deltoid'):
        # Keep the underarm on its original, more local sleeve arc. Only the
        # crown needs the wide transition when both arms rise above the head.
        arc=ease((lateral-14.5+.18*(132.-z))/11.5)
        ridge=ease((z-129.8)/4.3)*ease((23.4-lateral)/4.3)*ease((lateral-10.)/4.5)
        # The rear shoulder blade stays anchored while the front opens.
        ridge*=ease((y+3.5)/4.8)
        arm=arc+(arm-arc)*ridge
    if outer or sleeve:
        arm*=1.-c.get('crown',0.)*ease((z-129.)/7.8)
    clav=(1.-arm)*ease((lateral-7.)/9.)*c.get('clav',.79)
    trunk=1.-arm-clav
    spine=ease((z-123.)/15.)
    target={'spine_04':trunk*(1.-spine),'spine_05':trunk*spine}
    for sign,b in ((1,'l'),(-1,'r')):
        active=(x*sign>0.)
        target['clavicle_'+b]=clav*active
        target['upperarm_'+b]=arm*active*.63
        target['upperarm_twistCor_01_'+b]=arm*active*.37
    k=c.get('drive',.85) if outer else c.get('under',.81)
    return q,bind(w,blend*k,target)
def back(key,p,w,c):
    x,y,z=p.transpose(2,0,1)
    s=np.linspace(0.,1.,p.shape[1],endpoint=key=='Coat')[None,:]
    # Use the longitudinal cutting line. The offsets of individual sculpted
    # folds must not alternate which thigh controls the back seam.
    u=abs(s-.5)
    cut=c.get('arc',.221)
    panel=ease((cut-u)/c.get('fade',.157))
    support=panel*ease((c.get('top',101.)-z)/14.)*ease((z-c.get('bottom',40.))/18.)
    strength=c.get('hold',.91) if key=='Coat' else c.get('inside',.77)
    amount=support*strength
    if key=='Tunic':
        amount*=1.-c.get('inner_edge',0.)*ease((84.-z)/13.)
    hip=ease((z-69.)/22.)
    base=c.get('pelvis',.84) if key=='Coat' else c.get('inner_hip',c.get('pelvis',.84))
    pelvis=base+(.987-base)*hip
    left=.5+.5*np.tanh(x/9.4)
    new=bind(w,amount,{'pelvis':pelvis,'thigh_l':left*(1-pelvis),'thigh_r':(1-left)*(1-pelvis)})
    return p,new
def fit(c):
    out=dict(src)
    for key in ['Mantle','Shawl','Tunic','Coat','Sleeve_l','Sleeve_r']:
        p,w=src[key],src[key+'_w']
        p,w=yoke(key,p,w,c)
        if key in ('Tunic','Coat'):p,w=back(key,p,w,c)
        out[key]=p;out[key+'_w']=w
    return out
def write(c):
    from scipy.ndimage import map_coordinates
    low=fit(c);high=dict(np.load(old/'high.npz'))
    for key,hp in high.items():
        diff=low[key]-src[key]
        if not np.any(diff):continue
        closed=key!='Coat'
        H,S=np.meshgrid(np.linspace(0,len(diff)-1,len(hp)),np.linspace(0,diff.shape[1] if closed else diff.shape[1]-1,hp.shape[1],endpoint=not closed),indexing='ij')
        if closed:
            S+=3;diff=np.pad(diff,((0,0),(3,3),(0,0)),mode='wrap')
        delta=np.stack([map_coordinates(v,[H,S],order=3,mode='nearest')for v in diff.transpose(2,0,1)],axis=2)
        high[key]=(hp+delta).astype('f')
    np.savez_compressed(a/'high.npz',**high)
    np.savez_compressed(a/'tailored.npz',**low)
    (a/'fit.json').write_text(json.dumps(c,indent=2))
if __name__=='__main__':
    write(json.loads(Path(sys.argv[1]).read_bytes()) if len(sys.argv)>1 else {})
