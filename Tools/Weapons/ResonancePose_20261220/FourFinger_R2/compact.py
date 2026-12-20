from core import *
from scipy.interpolate import PchipInterpolator
from restore import field
from hollow import ease,body
def delta(n):
    return body(n)[2]
def extend(p,n,amt):
    # Keep the crown, outer breaklines, top screw and rig datum fixed.
    Y=p-delta(n)
    x,y,z=Y.T;h=-z
    v=p.copy()
    # Move the lower corner with the recessed screws, gently extending the web.
    down=PchipInterpolator([-20,0,5,12,22,31,48,65,80,100,115],[0.,0.,0.,-.95,-.5,1.,5.4,10.8,15.9,16.8,16.8])(h)
    shift=PchipInterpolator([-20,0,5,20,34,52,70,83,115],[0.,0.,0.,-.4,-.2,1.2,2.5,3.7,4.])(h)
    taper=ease((y-165)/38.)*ease((h-18)/44)*ease((95-h)/26.)*4.6
    relief=ease((y-147)/31.)*ease((201-y)/17.)*ease((h-11)/22.)*ease((100-h)/28.)*1.6
    v[:,1]+=amt*(shift+taper-relief)*ease((y-130)/18)
    v[:,2]-=amt*down*ease((y-130)/18)
    # Widen the inside return at the knuckles without pushing the rail or the front rim out.
    bank=ease((h-30.)/22.)*ease((92.-h)/16.)
    v[:,1]+=bank*(ease((y-189.)/20.)*ease((238.-.29*(h-42)-y)/19.)*3.8-ease((y-144.-.4*(h-45.))/17.)*ease((197.-y)/14.)*2.4)
    v[:,2]-=3.2*ease((h-46.)/30.)*ease((104.-h)/24.)*ease((y-155.)/30.)*ease((231.-y)/21.)
    return v
def create(n,s):
    q=np.load(before/f'grip_{n}_1.npz')
    orig=q['original'];t=q['f'];p=extend(q['p'],n,(s-200)/100.)
    d,lo,step=field(p,t,.56)
    np.savez(w/f'grip_{n}_{s}.npz',p=p,f=t,d=d,lo=lo,step=step)
    print(n,s,np.max(np.linalg.norm(p-q['p'],axis=1)),flush=True)
if __name__=='__main__':
    for n in NAMES:
        for s in (259,274,288):create(n,s)
