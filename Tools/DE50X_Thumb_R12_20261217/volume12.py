"""Restore section widths after web relaxation, with the thumb tip excluded from the correction."""
from sculpt12 import *
amount=PchipInterpolator([-3.2,-2,-1,-.35,.38,1.,1.7,2.4,2.95,3.33,3.92,4.6],[.0,.055,.34,.60,.74,.615,.46,.38,.35,.215,.04,.0])
def add_mass(i,q,ctr):
    long=unit((ctr[2]-ctr[1])*[0.,1.,1.])
    lat=np.cross([-1.,0.,0.],long)
    u=(q-ctr[1])@long
    width=(q-ctr[1])@lat
    x=q[:,0]
    ext=smooth(.12,.66,long[2])
    center=np.interp(u,[-3.2,-.5,0.,.5,1.,1.9,2.45,3.4,4.], [.57,.25,.21,.24,.20,.04,.025,.36,.5])
    center+=np.interp(u,[-3.,0.,1,1.6,3.],[.9,.56,.32,.09,0])*(1-ext)
    h0=amount(np.clip(u,-3.2,4.6))
    weight0=smooth(-1.58,-2.38,x)*smooth(.12,.64,w)*smooth(4.52,3.08,t)*smooth(2.42,1.33,abs(width-center))
    # Restore mass on the outside of the thumb, including a rounded pad at the MCP.
    offset=(.96*np.tanh((width-center)*1.99)+.12)*h0
    offset+=(.19*np.exp(-((u-1.92)/1.16)**2)-.10*np.exp(-((u+.4)/.97)**2))*ext
    delta=np.outer(offset,lat)
    delta[:,0]+=h0*(-.40+.29*(x-ctr[1,0]))
    delta*=weight0[:,None]
    for _ in range(5):delta+=.39*(G@delta-delta*weights1[:,None])
    return q+delta*smooth(.24,.90,active[i])
def generate():
    data=np.load(root12/'next.npz')
    p,b=data['p'],data['bones']
    for i in np.where(active>0)[0]:
        q=xform(p[i,idx],h[i]);ctr=(h[i]@b[i,THUMB])[:,:3,3]
        p[i,idx]=xform(add_mass(i,q,ctr),M[i,0])
    np.savez(root12/'full.npz',p=p,bones=b,m=M,contact=BASE['contact'])
if __name__=='__main__':generate()
