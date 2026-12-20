"""Exact shot transients on the M16 cadence, plus the already approved R8 action stems."""
from core import *
from pose import keys,events
import soundfile as sf
from scipy.signal import resample_poly
import math
def audio(p):
    y,sr=sf.read(p,always_2d=True)
    if sr!=48000:
        d=math.gcd(sr,48000);y=resample_poly(y,48000//d,sr//d,axis=0)
    if y.shape[1]==1:y=np.repeat(y,2,axis=1)
    return y
fire=audio(S/'M16Refinement20260920/Audio/S_M16_OriginalFire.wav')
fire=fire[max(0,int(np.argmax(np.abs(fire).max(1)>.01))-12):]
def mix(v,k,L):
    n=round(L*48000)
    q=np.zeros((n,2))
    times=events(v,k)
    if times:
        for time in times:
            i=round(time*48000)
            if i<n:
                a=fire[:n-i];q[i:i+len(a)]+=.55*a
    else:
        p=M/'Animation/Audio'/(k.removesuffix('_ext')+'.wav')
        a=audio(p)
        if k.endswith('_ext'):
            # Shift each discrete handling transient on the lengthened track.
            a=resample_poly(a,5,4,axis=0)
        a=a[:n];q[:len(a)]=a*.86
    a=min(360,len(q))
    q[-a:]*=np.linspace(1.,0.,a)[:,None]
    q*=min(1.,.9/max(.001,np.abs(q).max()))
    return q
if __name__=='__main__':
    for v in variants:
        o=W/'Audio'/v;o.mkdir(exist_ok=True,parents=True)
        for k in keys:
            z=np.load(W/'Clips'/v/'base'/(k+'.npz'))
            sf.write(o/(k+'.wav'),mix(v,k,len(z['t'])/60),48000,subtype='PCM_24')
