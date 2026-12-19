from pads9 import *
from depth import depth,triR,idsL,crosscheck
import shutil
def run(n):
    src=work/(n+'.npz')
    prev=work/(n+'NoPressure.npz')
    if not prev.exists():shutil.copyfile(src,prev)
    a=np.load(prev);p=a['p'];m=a['m'];b=a['bones'];t=np.arange(len(p))
    if n=='empty':att=smooth(0.,4.,t)*smooth(11.,6.,t)
    elif n=='reload':att=smooth(90.,99.,t)*smooth(113.,104.,t)
    else:
        v=np.load(work/n/'trigger.npz')['track']
        att=gaussian_filter1d(maximum_filter1d(v,4),1.05)
        att*=smooth(0.,2.,t)*smooth(len(t)-1,len(t)-6,t)
    support=dict(thumb_01_l=.09,thumb_02_l=.47,thumb_03_l=1.)
    if n in ('empty','reload'):
        jf=np.array([1. if k.endswith('_l') and not k.startswith(('lowerarm','upperarm','clavicle')) else
                     .74 if k=='lowerarm_twist_01_l' else .33 if k=='lowerarm_twist_02_l' else .1 if k=='lowerarm_l' else 0. for k in bones])
        axis=[-.97,.0,.0] if n=='empty' else [1.25,0.,-.72]
    else:
        jf=np.array([support.get(k,0.) for k in bones])
        axis=[-.88,.12,0.]
    skin=spread(wts@jf,3)
    for i in np.where(att>.0001)[0]:
        shift=m[i,0,:3,:3]@axis*att[i]
        p[i]+=np.outer(skin,shift);b[i,:,:3,3]+=np.outer(jf,shift)
        if n=='reload':m[i,4,:3,3]+=shift
    frames=np.where(att>0)[0]
    mask=crosscheck(p[frames],triR,idsL)
    z=depth(p,triR,idsL,frames,mask)
    print(n,len(frames),z[:,0].max()*10,frames[z[:,0].argmax()],flush=True)
    np.savez(src,p=p,m=m,bones=b,contact=a['contact'])
if __name__=='__main__':
    for n in sys.argv[1:]:run(n)
