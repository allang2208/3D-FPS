"""R12: single wrist anchor, directional FK, one continuous V9 rest surface."""
from base12 import *
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Slerp
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import coo_matrix,diags
from scipy.sparse.linalg import factorized
from scipy.linalg import orthogonal_procrustes
BASE=np.load(root11/'empty.npz')
M=BASE['m'];B=BASE['bones'];P=BASE['p']
h=inv(M[:,0]);WRI=index['hand_r'];local=h[:,None]@B
lev=np.load(root11/'lever.npz')
J1,J2,J3=THUMB
TH=wts[:,THUMB].sum(1)
MID=unit(ORIG[J3]-ORIG[J2]);MFRAME=swing(END_FRAME[:,1],MID)@END_FRAME
V1=unit(ORIG[J2]-ORIG[J1]);M1=swing(MID,V1)@MFRAME
U=(RAW-ORIG[J2])@MFRAME
station=U[:,1]
TIP=END_LOCAL*[.878,.942,.94]
L1,L2=4.61,3.035
# An invariant point in the attached V9 palm, slightly proximal to the R11 pressure pose.
socket=xform(np.array([[-.90,29.075,-13.415]]),inv(local[125,WRI]))[0]
ang0=np.array([[-.602,.496,.615],[.048,.997,-.041],[.175,.934,-.31]])
pre=np.array([[-.54,.531,.662],[.01,.566,.84],[.088,.910,.39]])
press=np.array([[-.54,.593,.623],[.01,.64,.755],[.063,.962,.275]])
def direction(i):
    # Tiny outward sweep to pass the outer rim without stretching the knuckles.
    raise_t=smooth(134.,185.,i);settle=smooth(209.,263.,i);a=raise_t*(1.-settle)
    amt=1.-lev['track'][i]
    r=ang0*(1.-a)+a*(pre*(1.-amt)+press*amt)
    side=4.*a*(1.-a)
    r[:,0]-=side*np.array([.064,.14,.074])
    return unit(r)
def chain(i,dirs,origin=None):
    cmc=(local[i,WRI]@np.r_[socket,1])[:3] if origin is None else origin
    a,b,c=dirs
    base=cmc+a*L1
    ip=base+b*L2
    # No spin about the distal axis. Transport the nail orientation from the same palm plane in every pose.
    e=axes(c,[-.86,-.08,.50])
    t=swing(c,b)@e
    g=swing(b,a)@t
    return np.array([cmc,base,ip]),np.stack([g,t,e])
def rigid(i):
    dirs=direction(i)
    return chain(i,dirs)
def goal(i):
    centre,r=rigid(i)
    tip=TIP@r[2].T+centre[2]
    shaft=(U*[.895,L2/norm(ORIG[J3]-ORIG[J2]),.946])@r[1].T+centre[1]
    fac=smooth(-.68,.32,END_LOCAL[:,1])[:,None]
    return shaft+(tip-shaft)*fac,centre,r
if __name__=='__main__':
    print('anchor',socket)
    for i in [100,120,145,156,164,171,177,182,190,197,201,208,215,224,233,242,265,283]:
        q,cp,rot=goal(i)
        v=q[wts[:,J3]>.70];x,y,z=v.T
        hit=(x>-2.64)&(y>35.52)
        print(i,'ip',cp[2].round(2),'tip',v.mean(0).round(2),'extreme',v[:,1].max().round(2),'z',v[hit,2].min().round(3) if hit.any() else '--','dist',np.round([sdf(v,0).min(),sdf(xform(v,inv(h[i]@M[i,1])),1).min()],2))
