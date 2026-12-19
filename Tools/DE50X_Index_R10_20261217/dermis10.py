"""Generate an independent detail layer in the existing skin atlas using the R9 register.
R is a centered height relief, G is the crease mask and B is joint warmth.
No source pixels are modified.
"""
from profile10 import *
from scipy.ndimage import gaussian_filter
SIZE=4096
def sample_skin():
    b,p,_=source()
    q=stations(p[ref_frame],b[ref_frame])
    uv=F['uv'][F['tri']]*SIZE-.5
    # Sample barycentric points from the right index only.
    cells=[]
    for k in np.where(weight[faces].max(1)>.02)[0]:
        t=uv[k].astype(float)
        if abs(np.linalg.det(t[1:]-t[0]))<.0001:continue
        xy0=np.maximum(0,np.floor(t.min(0)).astype(int));xy1=np.minimum(SIZE,np.ceil(t.max(0)).astype(int)+1)
        y,x=np.mgrid[xy0[1]:xy1[1],xy0[0]:xy1[0]]
        co=np.column_stack([x.ravel(),y.ravel()])
        a=(co-t[0])@np.linalg.inv(t[1:]-t[0])
        bary=np.column_stack([1.-a.sum(1),a])
        use=bary.min(1)>=-1.e-6
        if not np.any(use):continue
        values=np.column_stack([q[faces[k]],weight[faces[k]]])
        cells.append(np.column_stack([co[use],bary[use]@values]))
    return np.vstack(cells).T
def relief():
    px,py,x,t,z,w=sample_skin()
    x=x-np.interp(t,[0.,1.7,3.65,4.9,6.74,7.8,9.2,10.48],[.13,.175,.01,-.03,.05,-.01,-.18,-.244])
    z=z-np.interp(t,[0.,2.,4.,5.6,6.7,7.76,8.9,10.48],[0.,.025,.01,-.03,-.11,-.08,-.17,-.376])
    dorsal=smooth(-.32,.47,x)
    envelope=smooth(.23,.88,w)*smooth(.29,1.52,t)*smooth(8.66,7.97,t)
    grooved=t+(.020*np.sin(5*z+t)+.009*np.cos(15*z+3*t)+.008*np.sin(29*z-11*t))
    grooves=np.zeros_like(w)
    ridge=grooves.copy()
    for center,k,width,curl,span,shift in [(3.84,.46,.032,.14,.60,-.1),(4.105,1.,.038,.125,.83,.025),(4.31,.68,.033,.052,.72,.09),(4.52,.27,.023,-.045,.52,.21),(6.93,.64,.030,.135,.7,-.04),(7.11,.81,.036,.08,.68,0.),(7.32,.34,.028,-.008,.56,.08)]:
        zc=z-shift
        u=grooved+curl*zc**2+.024*zc
        arc=k*np.exp(-.6*(zc/span)**4)*(1.+.15*np.cos(z*11+t*17))
        grooves+=arc*gauss(u,center,width)
        ridge+=arc*(.46*gauss(u,center+.074,.046)+.20*gauss(u,center-.063,.04))
    f=(gauss(t,4.14,.46)+gauss(t,7.11,.362))
    secondary=(.5+.5*np.cos(53*t+1.7*np.sin(2.1*z+t)+1.54*np.cos(7.5*z-t)))**4
    grooves+=f*secondary*.102
    # Fine-scale irregularity across joint transitions, without painting seams on the nail.
    grain=np.random.default_rng(410).normal(0,.036,len(t))
    h=envelope*((ridge-grooves)*dorsal+grain*(.52+.5*f))
    tint=envelope*gauss(x,.71,.86)*(gauss(t,4.1,.76)*.93+gauss(t,7.07,.64)*.8)
    atlas=np.zeros((SIZE,SIZE,3),'u1');atlas[:,:,0]=128
    vals=np.stack([128+105*h,202*grooves*dorsal*envelope,212*tint],axis=1)
    atlas[py.astype(int),px.astype(int)]=np.clip(vals,0,255).astype('u1')
    for i,sigma in enumerate([.55,.64,1.2]):
        atlas[:,:,i]=np.rint(gaussian_filter(atlas[:,:,i].astype('f'),sigma)).astype('u1')
    np.savez_compressed(out/'Project'/'T_R10_IndexDetail.npz',data=atlas)
    print('right index detail',atlas.shape,len(t))
if __name__=='__main__':relief()
