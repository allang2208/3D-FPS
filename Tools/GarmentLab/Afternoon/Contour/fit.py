"""Sleeve and leg reductions on the native Kaitlin guide. GarmentCode + FC + VBD use this support."""
import numpy as np,runpy,os
from pathlib import Path
from scipy.ndimage import gaussian_filter1d

def ease(t):
    v=np.clip(t,0.,1.)
    return v*v*(3.-2.*v)

def contour_cut(ref,body):
    for side in 'lr':
        p=ref['Sleeve_'+side]
        # Remove the gathering under the elbow and roll the wrist over the glove.
        c=p.mean(1,keepdims=True)
        t=np.linspace(0,1,len(p))
        reduction=np.interp(t,[0,.32,.42,.53,.63,.75,.82,.91,.98,1],[0,.018,.029,.017,.084,.051,.035,.044,.022,0])
        p-=(p-c)*reduction[:,None,None]
        # Shape the trouser seam under the turned boot mouth from the calf itself.
        q=ref['Leg_'+side]
        for row in q:
            z=row[:,2].mean()
            if z>43:continue
            v=body[(abs(body[:,2]-z)<1.1)&(body[:,0]*(1 if side=='l' else -1)>0)]
            if not len(v):continue
            xy=row[:,:2]
            center=(xy.min(0)+xy.max(0))*.5
            target=(v[:,:2].min(0)+v[:,:2].max(0))*.5
            half=.5*np.ptp(v[:,:2],axis=0)+.397
            fit=(xy-center)*np.minimum(1.,half/(.5*np.ptp(xy,axis=0)))+target
            xy+=(fit-xy)*ease((42-z)/5.3)
    # Taper the fold back toward the arm and reduce the volume of the hem.
    q=ref['Mantle']
    t=np.linspace(0,1,len(q))[:,None]
    extra=ease((np.abs(q[:,:,0])-18.)/8.6)*ease((t-.27)/.67)
    q[:,:,0]+=np.sign(q[:,:,0])*extra*np.where(q[:,:,0]>0,1.34,.33)
    q[:,:,1]+=np.tanh((q[:,:,1]+1.8)*.5)*extra*.49
    q[:,:,2]+=.44*ease((t-.71)/.29)
    q=ref['Coat']
    q[:,:,0]*=1.-.053*ease((80-q[:,:,2])/23)
    q[:,:,2]+=ease((75-q[:,:,2])/19)*(1.42+1.48*ease((q[:,:,1]+4)/14))

def finish_fit(name,p,h,angle):
    if name.startswith('Turn_'):
        mid=p.mean(1,keepdims=True)
        p-=.032*(p-mid)
    elif name.startswith('Sleeve_'):
        # Keep the glove overlap radius but flatten the large elbow pleat.
        p+=(gaussian_filter1d(p,.94,axis=0)-p)*(.59*np.exp(-((h-.676)/.151)**2))[...,None]
    elif name=='Shawl':
        p+=(gaussian_filter1d(p,.66,axis=0)-p)*(.21*np.sin(h*np.pi))[...,None]
    return p

runpy.run_path(str(Path(__file__).parents[1]/'Nacre/fit.py'),init_globals=dict(contour_cut=contour_cut,finish_fit=finish_fit))
