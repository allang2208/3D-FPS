"""Cut the battle stole on a sloped yoke, then use the shared sewing and binding tools."""
from pathlib import Path
import numpy as np, os, sys, runpy
from scipy.interpolate import PchipInterpolator
root=Path(os.environ['DN_WORK'])
kit=Path(__file__).resolve().parents[1]
base=root.parent/'R4'/'Author'
a=root/'Author'
def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def bell(x):return np.exp(-x*x)
def overhang(angle):
    delta=np.arctan2(np.sin(angle+.32),np.cos(angle+.32))
    return .614+.128*np.sin(angle+.04)+.085*np.sin(2*angle-.11)+.164*bell(delta/.26)+.074*np.sin(3*angle+1.25)
def cut():
    a.mkdir(exist_ok=True,parents=True)
    ref=dict(np.load(base/'tailored.npz'))
    body=np.load(base/'form.npz')['v']
    # Height and length of the shoulder seam come from the upper arm and neck pivots.
    import json
    bones={b['name']:np.array(b['tf'][:3]) for b in json.loads((base/'rig.json').read_bytes())['bones']}
    joint=bones['upperarm_l'];neck=bones['neck_01']
    def chart(k):
        r,c=ref[k].shape[:2]
        return np.meshgrid(np.linspace(0,1,r),np.linspace(0,np.pi*2,c,endpoint=k=='Coat'),indexing='ij')
    t,u=chart('Mantle')
    s=np.sin(u);c=np.cos(u);front=np.maximum(c,0.);back=np.maximum(-c,0.)
    def curve(v):return PchipInterpolator(np.linspace(0,1,len(v)),v)(t)
    # Move directly from the scarf seat to the deltoid. No flat shelf above the clavicle.
    rx=curve([9.85,13.14,16.37,19.36,21.73,24.18,26.38,28.27])*joint[0]/14.32
    side=curve([neck[2]+1.8,140.48,138.82,136.42,133.72,130.47,127.36,124.62])
    centre=curve([140.67,138.69,136.08,133.68,131.12,128.49,125.78,123.4])
    f=curve([8.3,9.58,11.35,13.32,15.73,17.92,19.94,21.05])
    b=curve([11.44,12.18,13.29,13.84,14.36,15.03,15.89,16.55])
    cy=joint[1]+t*.98
    x=rx*s
    y=cy+(f-cy)*front-(b+cy)*back
    y-=3.95*s*s*front*t
    z=side*(s*s)+centre*(c*c)
    z+=smooth(t)*(-3.82*back**2-1.75*s+1.99*np.sin(2*u-.25)*front+1.7*s*s*front)
    # Shallow tension folds fan away from the off-centre clasp.
    phase=t*17.1+1.97*np.sin(u+.36)+1.32*np.sin(3*u-.1)
    ridge=(.5+.5*np.cos(phase))**3
    drape=(ridge*.79+.22*np.cos(7*u+3.7*t))*(.33+.67*np.sin(t*np.pi))
    ref['Mantle']=np.stack([x+.48*drape*s,y+drape*c,z+.52*drape],-1)
    h,u=chart('Scarf')
    p=ref['Scarf']
    p[:,:,2]+=1.46*np.cos(u-.23)*h**1.4+.52*np.sin(2*u+.31)*h+.86*np.sin(u)*h
    p[:,:,1]+=.7*np.cos(u)*smooth(h/.52)
    # Side panels follow the native lower rib cage and release below the waist.
    for name in ('Tunic','Coat'):
        p=ref[name];h,u=chart(name);x,y,z=p.transpose(2,0,1)
        waist=bell((z-107.)/7.15)
        profile=np.stack([np.percentile(abs(body[(abs(body[:,2]-v)<1.0)&(abs(body[:,0])<16),0]),98.8) for v in range(101,116)])
        w=np.interp(z[:,0],np.arange(101,116),profile)+(.69 if name=='Tunic' else 1.49)
        side=np.max(abs(x),axis=1)
        x*=1-np.clip(1.-w/side,0,.078)[:,None]*waist
        if name=='Coat':
            face=np.maximum(0,np.cos(u))
            flare=smooth((98.-z)/39)
            x+=np.sign(x)*face**3*(6.18*flare+1.18*smooth((104-z)/20))
            z+=flare*(5.1+6.9*face**3+1.79*np.sin(u*3+.6))
            y+=flare*(1.17*np.cos(12*u+3.5*h)+.6*np.sin(17*u+2*h))*np.cos(u)
            x+=np.sin(u)*flare*(.6+.76*np.cos(u*12+3*h))
    # Moderate compression folds near the elbow, full cloth above the forearm binding.
    for side in 'lr':
        k='Sleeve_'+side
        h,u=chart(k);p=ref[k]
        d=p-p.mean(axis=1,keepdims=True)
        p+=d*(.036*bell((h-.29)/.095)+(.065+.044*np.sin(50*h+2*np.cos(u)))*bell((h-.66)/.083))[...,None]
    if 'contour_cut' in globals():contour_cut(ref,body)
    np.savez_compressed(a/'support.npz',**ref)
def roll_collar(p,h,u):
    # Ease over the full back of the R2 hair, turn under at the bottom, gather on the bias.
    s=np.sin(u);c=np.cos(u)
    front=np.maximum(c,0.);back=np.maximum(-c,0.)
    def curve(*v):return PchipInterpolator(np.linspace(0,1,len(v)),v)(h)
    radius=curve(11.76,12.69,13.16,13.93,14.87,15.04,15.23)
    radius+=.78*back+.32*s
    radius-=2.84*front*(1-h)**2
    fore=curve(7.15,11.16,13.07,13.83,15.82,17.43,16.88)
    rear=curve(15.32,15.96,16.23,16.35,16.05,16.23,15.67)
    roll=(.5+.5*np.cos(18.2*h+3.54*s+.73*np.sin(2*u+.41)))**1.66
    ease=.24+.69*np.sin(np.pi*h)**.76
    ripple=(1.12*roll+.26*np.sin(h*14+3.41*u+.76*np.sin(2*u)))*ease
    x=s*(radius+3.92*back**2+.72*ripple)
    y=-1.72+(fore+1.72)*front-(rear-1.72)*back+c*ripple
    z=curve(144.31,144.,143.32,142.39,141.22,140.41,139.46)
    z-=front**1.65*curve(.88,2.13,3.35,4.26,4.84,5.51,6.06)
    z+=.63*s+.52*np.cos(2*u-.53)-1.39*front*np.sin(2*u+.34)*h
    z-=back**2*h*4.57
    z+=ripple*.31
    return np.stack([x,y,z],-1)
def seat_neck(panels):
    # Both wool layers rise on the pinned side. Let the whole cowl ride up there,
    # rather than cutting into its lower lip. Sample the yoke at each radial station.
    from scipy.ndimage import gaussian_filter1d,maximum_filter1d
    from scipy.interpolate import LinearNDInterpolator
    cowl=panels['Scarf']
    xy=cowl[:,:,:2]
    contact=np.full(cowl.shape[:2],-np.inf)
    for key in ('Mantle','Shawl'):
        q=panels[key].reshape(-1,3)
        top=LinearNDInterpolator(q[:,:2],q[:,2],fill_value=0)(xy)
        contact=np.maximum(contact,top)
    h=np.linspace(0,1,len(cowl))[:,None]
    gather=.37+.63*h
    # Continuous correction across the join, including the width of the rolled wool seam.
    d=np.maximum(0.,(contact+.29-cowl[:,:,2])/gather)
    shift=np.max(d,axis=0)
    shift=gaussian_filter1d(maximum_filter1d(shift,3,mode='wrap'),1.32,mode='wrap')
    cowl[:,:,2]+=gather*shift
    print('Shoulder rise, cm',float(shift.max()))
stage=sys.argv[1]
if stage=='draft':cut()
runpy.run_path(str(kit/'Atelier'/(stage+'.py')),init_globals=dict(support_cut=a/'support.npz',overhang=overhang,roll_collar=roll_collar,seat_neck=seat_neck,finish_fit=globals().get('finish_fit')))
