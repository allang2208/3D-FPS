from registration import *
import sys
sys.path.insert(0,str(here.parent/'FourFinger_R2'))
from compact import extend
from relief import contour
from hollow import ease
from scipy.interpolate import PchipInterpolator
def turn_section(p):
    # Opposite castings on the compact family. Retain their handedness and material zones.
    # Reflect the cross section in both axes, exchanging the two ribs inside the existing shell.
    x,y,z=p.T;h=-z
    u=[5,10,15,20,25,30,40,50,60,70,80,85,90,94,100,110,120,127]
    def ip(v):return PchipInterpolator(u,v)(np.clip(h,5.,127.))
    l=ip([132,132,132,137,141,142,142,145,149,154,157.6,159,161.5,164,166,172,183,186])
    a=ip([176,173,166,162.7,161.5,162.7,166,169.4,173.3,177.2,181.7,184.5,187.9,191,193,195,197,198])
    b=ip([227,227,230.4,230.4,231,230,227,226.5,226,225.4,223.7,223,221,218,215,213,209,206])
    r=ip([250,250,250,250,250,250.6,250,244,241.6,239,235.5,234,232,230,226.5,221.5,212,211])
    R=ease((h-3.)/11.)*ease((105-h)/13.)
    # Cross sections interpolate monotonically. Gradients on the return leg are bounded.
    width=(a-l)/(r-b)
    xr=2*(10.18-.08749*z)-x
    yr=a+b-y+np.maximum(0.,y-b)*(1-width)+np.maximum(0.,a-y)*(1/width-1.)
    yr=yr*R+(1-R)*(2*np.interp(h,[0,25,65,90,110,124],[173,191,195,197,198,198])-y)
    return np.c_[xr,yr,z]
def apply(n,pts,job):
    reg=np.array(job['reg']);loc=np.array(job['loc']);turn=np.array(job['turn']);anchor=np.array(job['anchor'])
    p=(pts-loc)@np.linalg.inv(reg).T
    unique,rev=np.unique(np.round(p,5),axis=0,return_inverse=True)
    # Use the two approved masters as the exact deformation, evaluated on each donor vertex.
    v=contour(unique,.83)
    v=unique+(v-unique)*ease((-unique[:,2]-4.3)/6.)[:,None]
    v=extend(v,'ash12_0',.74)
    if n in small:
        v=turn_section(v)
        # Keep the old cap and blend its forward shoulder into the larger lower aperture.
        h=-unique[:,2]
        original=project(unique,reg,loc)
        authored=(original-anchor)@turn
        rel=ease((h-6.)/23.)
        # Follow the opening of the original at the crown. Keep the outside tab rigid.
        rel*=ease((unique[:,1]-118.)/33.)
        v[:,1]=authored[:,1]+rel*(v[:,1]-authored[:,1])
        dst=project(v,turn,anchor)
        keep=original
        blend=ease((h-4.3)/15.)
        dst=keep+(dst-keep)*blend[:,None]
    else:dst=project(v,turn,anchor)
    delta=dst-project(unique,reg,loc)
    delta[unique[:,2]>=-4.3]=0.
    return pts+delta[rev.ravel()]
def main():
    jobs=json.loads((batch/'registration.json').read_text())
    report={}
    for key,j in jobs.items():
        if 'preview' in sys.argv and key not in small:continue
        if 'akmonly' in sys.argv and key!='akm_0':continue
        local,ti,_=shape(batch/'Input'/(key+'.bin'))
        v,f=raw(work/key/'grip.bin')
        M,t=fit_affine(local[ti[::10]].reshape(-1,3),v[f[::10]].reshape(-1,3))
        mapped=project(local,M,t)
        if (np.abs(mapped[ti]-v[f])).max()>.005:raise ValueError('Topology changed '+key)
        final=apply(key,mapped,j)
        if key in ('m4a1_0','ash12_0'):
            z=np.load(wp/f'grip_{key}_2.npz')
            ref=z['p']
            if len(ref)==len(final):final=ref.copy()
        native=(final-t)@np.linalg.inv(M).T
        native[np.linalg.norm(final-mapped,axis=1)<.0005]=local[np.linalg.norm(final-mapped,axis=1)<.0005]
        (native*.1).astype('<f4').tofile(batch/'Source'/(key+'.xyz'))
        report[key]=dict(M=M.tolist(),t=t.tolist(),tri=len(f),points=len(local),mesh=info()['grips'][key],package='/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_'+key+'_angled')
        np.savez(tmp/(key+'_shape.npz'),v=final,t=ti)
        print(key,np.round(final.min(0),1),np.round(final.max(0),1),flush=True)
        if 'preview' not in sys.argv:save(batch/'mesh_jobs.json',report)
if __name__=='__main__':main()
