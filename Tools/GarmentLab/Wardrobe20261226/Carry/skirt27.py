"""Repair local inverted arcs on the UV station grid, preserving the embroidered hem and waistband."""
from contact27 import *
from trace import refs
from surface import *
from scipy.ndimage import gaussian_filter,maximum_filter,minimum_filter, map_coordinates
from scipy.interpolate import RegularGridInterpolator
def patch_grid(a,slot,diffusion=1.):
    _,start,nt,_,_,_=a['sec'][a['sec'][:,0]==slot][0]
    tris=a['t'][start//3:start//3+nt]
    ids=np.unique(tris)
    uv=a['tex'][ids]
    x=np.unique(uv[:,0]);y=np.unique(uv[:,1])
    order=np.lexsort((uv[:,0],uv[:,1]))
    keys,select=np.unique(uv[order],axis=0,return_index=True)
    pos=ids[order[np.sort(select)]]
    assert len(pos)==len(x)*len(y)
    p=a['v'][pos].reshape(len(y),len(x),3)[:,:-1].astype(float)
    scale=p.shape[1]/128.
    def blur(field,height,width):
        return gaussian_filter(field,(height*scale,width*scale,0),mode=('nearest','wrap','nearest'))
    # Pre-existing local ripples reverse the sweep of the profile. Detect compression in both parametric directions.
    def evaluate(p):
        du=(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1))*.5
        dv=np.gradient(p,axis=0)
        n=norm(np.cross(du,dv))
        return np.sum(norm(p[:,:,:2])*n[:,:,:2],axis=2)
    sign=evaluate(p)
    def derive_grid(p):
        du=(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1))*.5
        dv=np.gradient(p,axis=0)
        return norm(np.cross(du,dv))
    z=p[:,:,2];region=smooth((z-49.)/10.)*smooth((96.2-z)/7.)
    # Fade the correction around a faulty station, leaving healthy arcs and garment boundaries unchanged.
    nlow=sign>-.38
    q=norm(p[:,:,:2])
    edge=np.roll(p,-1,axis=1)-p
    speed=(q[:,:,0]*edge[:,:,1]-q[:,:,1]*edge[:,:,0])*scale
    bad=(nlow|(speed<.27))&(z>53.)&(z<91.)
    tri_pos=a['v'][tris].astype(float);c=tri_pos.mean(1)
    normals=norm(np.cross(tri_pos[:,1]-tri_pos[:,0],tri_pos[:,2]-tri_pos[:,0]))
    corners=tris[(np.sum(norm(c[:,:2])*normals[:,:2],axis=1)>-.25)&(c[:,2]>50.)&(c[:,2]<90.)]
    uv_flipped=a['tex'][corners].reshape(-1,2)
    bad[np.searchsorted(y,uv_flipped[:,1]),np.searchsorted(x,uv_flipped[:,0])%len(p[0])]=True
    rad=max(1,int(round(5.*scale)))
    base=maximum_filter(bad.astype(float),size=(rad*2+1,rad*2+1),mode=('nearest','wrap'))
    w=gaussian_filter(base,(scale*2.4,scale*2.6),mode=('nearest','wrap'))
    w=region*smooth(w*1.65)
    # Secondary radial compression around the front of the hip is a hard-light catch in the posed skirt.
    if diffusion>=1.04:
        w=np.maximum(w,smooth((z-62.)/9.)*smooth((96.-z)/6.)*.94)
    target=blur(p,1.95*diffusion,3.35*diffusion)
    target[:,:,:2]+=norm(target[:,:,:2])*np.maximum(0.,np.sum((p[:,:,:2]-target[:,:,:2])*norm(target[:,:,:2]),2))[:,:,None]*.20
    new=p+w[:,:,None]*(target-p)
    n=-derive_grid(new)
    def lookup(field):
        return RegularGridInterpolator((y,x),np.concatenate([field,field[:,:1]],axis=1),bounds_error=False,fill_value=None)
    return lookup(new),lookup(n),lookup(w),lookup(new-p),tris
def folds(a,v,tri):
    p=v[tri].astype(float);c=p.mean(1)
    n=norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    infacing=(n[:,:2]*norm(c[:,:2])).sum(1)
    inside=(c[:,2]>45)&(c[:,2]<97.)
    return [int((infacing[inside]>0).sum()),round(float(infacing[inside].max()),4)]
def trial():
    root=refs('Kaitlin',sets[7]);a=shape(root['shirt'])[1]
    for slot in [4,9]:
        for scale in [.8,1.,1.2,1.45]:
            pos,normal,w,delta,t=patch_grid(a,slot,scale);ids=np.unique(t);uv=a['tex'][ids][:,::-1]
            new=a['v'].copy();new[ids]=pos(uv)
            print(slot,scale,folds(a,a['v'],t),folds(a,new,t),np.round(np.percentile(np.linalg.norm(new[ids]-a['v'][ids],axis=1),[95,100]),3))
if __name__=='__main__':trial()
