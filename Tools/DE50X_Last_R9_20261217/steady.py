"""Constrain planted fingers in the V9 grip frame. Leave the source wrist, index gesture and handoff independent."""
from pads9 import *
from relax6 import band,spread_mask
def rebuild(n):
    a=np.load(work/(n+'B.npz'));b=a['bones'];m=a['m'];p=a['p']
    data=np.load(w8/'inspect.npz')
    m0=inv(data['m'][0,0]);r0=xform(data['p'][0],m0);bones0=m0@data['bones'][0]
    # Direct use of the source knuckle opening over-extends the thinner, bare V9 fingers.
    # Keep the small grip flexion, restrict the largest excursions, then reproject the pads.
    keep=[i for i,k in enumerate(bones) if k.endswith('_r') and k.startswith(('middle','ring','pinky','thumb'))]
    w=wts[:,keep].sum(1)
    v=spread(w,6)
    mask=np.maximum(smooth(.005,.56,w),smooth(.04,.87,v))
    mask[~right]=0.
    fingers=np.array([index[k+'_03_r'] for k in ['middle','ring','pinky']])
    curr=inv(m[:,0])[:,None]@b[:,fingers]
    error=norm(curr[:,:,:3,3]-bones0[fingers,:3,3]).max(1)
    alpha=smooth(.06,.76,maximum_filter1d(error,size=9))
    alpha=gaussian_filter1d(alpha,1.85)
    alpha=np.maximum(alpha,smooth(.35,1.3,error))
    alpha*=smooth(0,4,np.arange(len(p)))
    for j in keep:
        anchor=m[:,0]@bones0[j]
        amount=alpha*.969
        b[:,j,:3,3]+=amount[:,None]*(anchor[:,:3,3]-b[:,j,:3,3])
        b[:,j,:3,:3]=turn(b[:,j,:3,:3],anchor[:,:3,:3],amount)
    for i in np.flatnonzero(alpha>.0001):
        q=xform(r0,m[i,0])
        p[i]+=mask[:,None]*(q-p[i])*alpha[i]*.977
    if n=='reload':
        # The old magazine passes the right knuckles just after the replacement seats.
        # Carry the left hand and the old magazine together outboard during this pass.
        joints=np.array([1. if k.endswith('_l') and not k.startswith(('lowerarm','upperarm','clavicle')) else
                         .68 if k in ['lowerarm_twist_01_l','lowerarm_twist_02_l'] else .14 if k=='lowerarm_l' else 0. for k in bones])
        w=spread(wts@joints,4)
        for i in range(207,260):
            s=smooth(207,222,i)*smooth(260,245,i)
            d=m[i,0,:3,:3]@np.array([-1.53,.02,-.26])*s
            p[i]+=np.outer(w,d)
            b[i,:,:3,3]+=np.outer(joints,d)
            m[i,3,:3,3]+=d
    ids=np.flatnonzero(alpha>.0001)
    for k in range(0,len(ids),140):
        sel=ids[k:k+140];x=p[sel].copy()
        project(x,m[sel],.05,(0,3,4,0),6)
        envelope(x,m[sel],(0,3,4),.071)
        p[sel]=x
    np.savez(work/(n+'S.npz'),p=p,m=m,bones=b,contact=a['contact'])
if __name__=='__main__':
    for n in sys.argv[1:]:rebuild(n)
