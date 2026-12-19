from calibrate import *
from contacts6 import W,spread,project
from collision import envelope
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
import time
def mesh(b):
    A=b@inv(bind)
    mix=(wts@A[:,:3].reshape(-1,12)).reshape(-1,3,4)
    return mix[:,:,:3],mix[:,:,3]
def rest_data():
    b,m,_,g=get_clip(Clip('idle'),[0.])
    before=deform(b)[0]
    b=contract(b,m,g,ALPHA)
    J,t=mesh(b[0])
    revised=mv(J,ref)+t
    result=xform(refLocal,m[0,0])+(revised-before)
    # Constrain compression underneath the glove contact. Keep the visible heel tucked.
    bare=refLocal
    tpos=xform(result,inv(m[0,0]))
    x,y,z=bare.T
    inside=smooth(-7.55,-3.75,x)*smooth(28,32.,y)*smooth(43.,36.,y)*(~right)
    exposed=smooth(-5.,-6.8,x)
    tpos-=(tpos-bare)*inside[:,None]*.78
    result=xform(tpos,m[0,0])
    baseline=np.linalg.solve(J,(result-revised)[...,None])[:,:,0]
    return baseline,result
def main(name):
    now=time.time()
    clip=Clip(name)
    moments=np.arange((clip.count-1)*6+1)/180.
    base_delta,anchor_pose=rest_data()
    bs=[];ms=[];gs=[]
    for start in range(0,len(moments),240):
        b,m,desc,g=matrices(clip,moments[start:start+240],ALPHA)
        bs.append(b);ms.append(m);gs.append(g)
    b=np.vstack(bs);m=np.vstack(ms);g=np.vstack(gs)
    print('sampled',name,b.shape,round(time.time()-now,1),flush=True)
    label=work/name
    np.savez(label/'motion.npz',bones=b,m=m,g=g,t=moments,names=clip.names)
    np.save(label/'bind_delta.npy',base_delta)
    if name=='idle':
        p=np.lib.format.open_memmap(label/'surface.npy',mode='w+',shape=(len(b),len(ref),3),dtype='f')
        for j,frame in enumerate(b):
            A,t=mesh(frame);p[j]=mv(A,ref+base_delta)+t
        p.flush()
        np.savez(work/'idleSamples.npz',p=p[::30],m=m[::30])
    else:
        # FK inputs and contacts use the same rig registration on both sides of each junction.
        c=np.empty_like(b)
        for start in range(0,len(b),216):
            win=slice(max(0,start-8),min(len(b),start+224))
            f=prep(b[win].copy(),m[win])
            c[start:start+216]=f[start-win.start:min(len(b),start+216)-win.start]
        gg=smooth(.32,.93,g)
        # The wrist can remain planted during substantial articulated finger motion.
        # Anchor the rest residual only while the digits are close to the supporting pose.
        neutral=R6['bones'][0]
        for side,letter in enumerate('lr'):
            tip=[index[d+'_03_'+letter] for d in ['index','middle','ring','pinky','thumb']]
            local=inv(m[:,None,0])@b[:,tip]
            base=inv(actor)@neutral[tip]
            err=norm(local[:,:,:3,3]-base[:,:3,3]).max(1)
            gg[:,side]*=1-smooth(.26,1.9,err)
        for j,n in enumerate(bones):
            alpha=gg[:,int(n.endswith('_r'))]
            c[:,j,:3,3]+=alpha[:,None]*(b[:,j,:3,3]-c[:,j,:3,3])
        b=c;p=deform(b)
        for start in range(0,len(b),225):
            win=slice(start,start+225)
            filter_surface(p[win],m[win]);solve(p[win],m[win])
        for j,frame in enumerate(b):
            A,t=mesh(frame)
            normal=mv(A,ref+base_delta)+t
            alpha=np.where(right,gg[j,1],gg[j,0])
            p[j]+=(normal-p[j])*alpha[:,None]
        np.savez(work/(name+'1.npz'),p=p,m=m,bones=b,contact=g)
    print('baked',name,len(b),round(time.time()-now,1),flush=True)
if __name__=='__main__':
    for n in sys.argv[1:]:main(n)
