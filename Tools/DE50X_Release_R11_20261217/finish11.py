from common11 import *
from scipy.ndimage import gaussian_filter1d
def finish():
    a=np.load(root11/'volume.npz');p=a['p'];b=a['bones'];m=a['m']
    th=wts[:,THUMB].sum(1)
    # Follow the pad centre while preserving phalanx lengths. The metacarpal base rolls in the thenar mass.
    for f in range(136,251):
        q=xform(p[f],inv(m[f,0]))
        x,y,z=q.T
        active=smooth(140.,179.,f)*smooth(249.,221.,f)
        lift=smooth(136.,183.,f)*smooth(251.,222.,f)
        base=np.exp(-.5*((z+10.23)/1.15)**2-.5*((y-32.15)/1.85)**2)
        joint=np.exp(-.5*((z+7.44)/.9)**2-.5*((y-33.6)/.97)**2)
        w=smooth(.08,.67,th)*smooth(-1.37,-2.02,x)*smooth(35.4,34.4,y)
        q[:,1]+=(-.42*base+.30*joint)*w*active
        q[:,2]+=(.17*base-.13*joint)*w*active
        # Slight pressure relief and a rounder profile as it sweeps toward and away from the pad.
        h=inv(m[f,0])@b[f,THUMB]
        part=xform(q,inv(h[2]))
        k=4.*lift*(1.-lift)*smooth(.085,.91,wts[:,THUMB[2]])*smooth(.2,1.15,part[:,1])
        part[:,0]+=(part[:,0]-.12)*k*.162
        part[:,2]+=(part[:,2]-.06)*k*.29
        q0=xform(part,h[2])
        idx=th>.005
        q[idx]=q0[idx]
        # Smooth profile, preserving nail and fingertip contact.
        w=active*smooth(35.64,34.75,y)*smooth(28.,30.5,y)*smooth(-1.55,-2.28,x)*smooth(.12,.86,th)
        for _ in range(5):q+=.27*w[:,None]*(W@q-q)
        original=xform(p[f,idx],inv(m[f,0]))
        blend=smooth(-2.14,-2.84,original[:,0])+smooth(33.15,34.12,original[:,1])
        p[f,idx]=xform(original+(q[idx]-original)*np.minimum(1.,blend[:,None]),m[f,0])
        for j,length in [(1,3.035),(0,4.61)]:
            a0=b[f,THUMB[j],:3,3];a1=b[f,THUMB[j+1],:3,3]
            new=a1+unit(a0-a1)*length
            a0+=smooth(136.,150.,f)*smooth(251.,239.,f)*(new-a0)
    np.savez(root11/'empty.npz',p=p,m=m,bones=b,contact=a['contact'])
if __name__=='__main__':finish()
