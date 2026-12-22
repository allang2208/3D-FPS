"""Build drape and rig sources for the Drowned Nun on the supplied A-pose.
Stock fit guides are normalized to 1.90075 m and are character-specific.
"""
import json,os,sys,math
from pathlib import Path
import numpy as np, trimesh
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import map_coordinates
from layout import OUT as out, R1, A as dest
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0,str(Path(os.environ['GARMENTLAB'])/'apps/RobustWeightTransfer-1.2.0/robust_weight_transfer'))
import weighttransfer as rwt
data=np.load(R1/'Author/body.npz')
fit=json.loads((R1/'Author/fit.json').read_text())
S=fit['scale']
v=data['v']/S; f=data['f'].astype('i')
source=trimesh.Trimesh(vertices=v,faces=f,process=False)
nv=np.asarray(source.vertex_normals)
bones={}
def joint(name,a,b,parent):bones[name]=[a,b,parent]
joint('pelvis',[0,.035,.91],[0,.032,1.085],'')
joint('spine_01',[0,.032,1.085],[0,.01,1.255],'pelvis')
joint('spine_02',[0,.01,1.255],[0,.04,1.49],'spine_01')
joint('chest',[0,.04,1.49],[0,.045,1.59],'spine_02')
joint('neck',[0,.045,1.59],[0,.04,1.693],'chest')
joint('head',[0,.04,1.693],[0,.012,1.889],'neck')
for side,s in [(1,'_l'),(-1,'_r')]:
    def p(x,y,z):return [side*x,y,z]
    hip=p(.097,.045,.963);knee=p(.092,.007,.545);ankle=p(.108,.046,.095)
    joint('thigh'+s,hip,knee,'pelvis');joint('calf'+s,knee,ankle,'thigh'+s)
    joint('foot'+s,ankle,p(.118,-.121,.037),'calf'+s)
    shoulder=p(.164,.056,1.523);elbow=p(.257,.068,1.253);wrist=p(.362,.014,.963)
    joint('clavicle'+s,p(.035,.044,1.52),shoulder,'chest')
    joint('upperarm'+s,shoulder,elbow,'clavicle'+s)
    joint('forearm'+s,elbow,wrist,'upperarm'+s)
    joint('hand'+s,wrist,p(.386,-.013,.796),'forearm'+s)
names=list(bones)
def smooth(a,b,u):
    t=np.clip((u-a)/(b-a),0,1);return t*t*(3-2*t)
def skin(pts,region='body'):
    x,y,z=pts.T
    ax=np.abs(x)
    W=np.zeros((len(x),len(names)))
    def add(k,w):W[:,names.index(k)]+=w
    legs=1-smooth(.84,1.06,z)
    split=np.interp(z,[.74,.97,1.2,1.3,1.36,1.5,1.6],[.241,.25,.185,.16,.145,.135,.144])
    arm=smooth(split-.022,split+.022,ax)*smooth(.72,.78,z)*(1-smooth(1.52,1.61,z))
    if region=='torso':arm*=0;legs*=0
    if region=='sleeve':arm[:]=1;legs*=0
    trunk=(1-legs)*(1-arm)
    a=smooth(1.0,1.169,z);b=smooth(1.175,1.335,z);c=smooth(1.39,1.565,z);d=smooth(1.57,1.65,z);e=smooth(1.645,1.727,z)
    for k,alpha in zip(names[:6],[1-a,a-b,b-c,c-d,d-e,e]):add(k,trunk*alpha)
    add('pelvis',legs*(1-arm)*.10*smooth(.81,.96,z))
    for side,s in [(1,'_l'),(-1,'_r')]:
        weight=(x*side>=0).astype(float)
        limb=weight*legs*(1-arm)*(1-.1*smooth(.81,.96,z))
        a=smooth(.055,.147,z);b=smooth(.47,.62,z)
        add('thigh'+s,limb*b);add('calf'+s,limb*(a-b));add('foot'+s,limb*(1-a))
        a=smooth(.918,1.007,z);b=smooth(1.16,1.34,z);c=smooth(1.46,1.57,z)
        for k,alpha in zip(['hand','forearm','upperarm','clavicle'],[1-a,a-b,b-c,c]):add(k+s,weight*arm*alpha)
    return W
def prune(w):
    w=np.maximum(w,0)
    np.put_along_axis(w,np.argsort(w,axis=1)[:,:-4],0.,axis=1)
    return (w/np.maximum(np.sum(w,axis=1,keepdims=True),1.e-9)).astype('f')
body=prune(skin(v))
arrays=dict(body=body);parts=[];counts={}
def grid(n,r,closed=True):
    t=np.linspace(0,1,r)[:,None];a=np.linspace(0,2*np.pi,n,endpoint=not closed)[None,:]
    return np.broadcast_arrays(t,a)
def keys(t,ls):
    return PchipInterpolator([a[0] for a in ls],np.array([a[1:] for a in ls]),axis=0)(t).transpose(2,0,1)
def shell(t,a,ls,fold,cycles=14):
    z,rx,ry,cy=keys(t,ls)
    pat=.67*np.sin(cycles*a+t*2+np.sin(a*4))+.33*np.cos((cycles-3)*a-3*t)+.23*np.sin(2*cycles*a+1.8*t)
    return np.stack(((rx+fold*pat)*np.sin(a),cy-(ry+fold*pat)*np.cos(a),z),-1)
def add(name,g,material='Habit',closed=True,region='torso',drive=None,solid=.0022,side=0):
    r,n,_=g.shape;verts=g.reshape(-1,3)
    faces=[]
    for j in range(r-1):
        for i in range(n if closed else n-1):
            a=j*n+i;b=j*n+(i+1)%n
            faces.extend([[a,a+n,b+n],[a,b+n,b]])
    F=np.asarray(faces,dtype='i')
    if side<0:F=F[:,::-1].copy()
    if name in ('Veil','Cape'):F=F[:,::-1].copy()
    w=skin(verts,region)
    if region in ['sleeve','torso']:
        sv=v[f].mean(axis=1);sx=np.abs(sv[:,0])
        valid=((sx<.18)&(sv[:,2]>1.05)&(sv[:,2]<1.669)) if not side else ((sv[:,0]*side>np.interp(sv[:,2],[.75,1,1.2,1.36,1.53],[.25,.25,.19,.15,.14]))&(sv[:,2]>.9))
        sel=f[valid]
        indices,idx=np.unique(sel,return_inverse=True)
        ns=np.asarray(trimesh.Trimesh(vertices=verts,faces=F,process=False).vertex_normals)
        ok,w0=rwt.find_matches_closest_surface(v[indices],idx.reshape(-1,3),nv[indices],verts,ns,skin(v[indices],region),.052**2,72.,False)
        if not ok.any():raise ValueError('No matching skin for '+name)
        transfer=rwt.inpaint(verts,F,w0,ok,False)
        w=.73*transfer+.27*w
        # Hanging fabric below the wrist must not be pulled along by closed hands.
        if region=='sleeve':
            s='_l' if side>0 else '_r'
            hand,fore=names.index('hand'+s),names.index('forearm'+s)
            w[:,fore]+=w[:,hand];w[:,hand]=0
        counts[name]={'surface':int(ok.sum()),'inpaint':int((~ok).sum())}
    if region in ('skirt','apron'):
        w[:]=0;blend=(1-smooth(.80,1.2,verts[:,2]))*.57
        w[:,names.index('pelvis')]=1-blend
        for s,z in [('_l',1),('_r',-1)]:
            w[:,names.index('thigh'+s)]=blend*smooth(-.12,.12,z*verts[:,0])
        rise=smooth(1.135,1.26,verts[:,2])[:,None]
        w=w*(1-rise)+skin(verts,'torso')*rise
    if region=='veil':
        w=skin(verts,'torso')
        top=smooth(1.52,1.75,verts[:,2])
        w*=1-top[:,None];w[:,names.index('head')]+=top
    if region=='head':
        w[:]=0;w[:,names.index('head')]=1.
    if drive is None:drive=np.zeros((r,n))
    arrays[name]=g*S;arrays[name+'_weights']=prune(w)
    arrays[name+'_free']=np.broadcast_to(drive,(r,n)).copy().astype('f')
    parts.append(dict(name=name,material=material,closed=closed,thickness=solid,reverse=side<0 or name in ('Veil','Cape')))
    return g

from scipy.ndimage import gaussian_filter
from scipy.spatial import ConvexHull
pi=np.pi
def rings(n,r):
    t,a=grid(n,r);return t,a-pi
def read_surface(g,ii,jj,closed=True):
    h,n,c=g.shape
    i=np.clip(ii,0,h-1.00001)
    j=jj%n if closed else np.clip(jj,0,n-1.00001)
    l=np.floor(i).astype(int);k=np.floor(j).astype(int)
    a=(i-l)[...,None];b=(j-k)[...,None];k2=(k+1)%n
    return ((1-b)*g[l,k]+b*g[l,k2])*(1-a)+a*((1-b)*g[l+1,k]+b*g[l+1,k2])
# Convex cloth support at each horizontal cut. Work on the real R2 avatar, rejecting limbs
# that pass beside the torso. Z spacings include the changing shape of the chin and scalp.
def outline():
    rows=np.arange(.81,1.902,.003)
    angles=np.linspace(-pi,pi,160,endpoint=False)
    rays=np.stack((np.sin(angles),-np.cos(angles)),1)
    order=np.argsort(v[:,2]);pos=v[order]
    loops=[]
    for z in rows:
        r=np.interp(z,[.81,1.08,1.19,1.29,1.355,1.405,1.46,1.509,1.56,1.60,1.62,1.91],
                         [.245,.241,.19,.164,.147,.147,.154,.165,.186,.174,.102,.12])
        l,h=np.searchsorted(pos[:,2],[z-.006,z+.006])
        pts=pos[l:h,:2];pts=pts[np.abs(pts[:,0])<r]
        center=(pts.min(0)+pts.max(0))*.5;center[0]*=.25
        eq=ConvexHull(pts).equations
        radius=(-(eq[:,:2]@center+eq[:,2])[:,None]/np.maximum(eq[:,:2]@rays.T,.00001)).min(0)
        loops.append(center+rays*radius[:,None])
    return rows,gaussian_filter(np.array(loops),sigma=(1.35,1.35,0),mode=('nearest','wrap','nearest'))
heights,forms=outline()
def surface(z,a,margin=0.):
    z,a=np.broadcast_arrays(z,a)
    xy=read_surface(forms,(z-heights[0])/.003,(a+pi)/2/pi*160.)
    return np.stack([xy[...,0]+margin*np.sin(a),xy[...,1]-margin*np.cos(a),z],axis=-1)
def flute(a,t):
    f=16*a+.61*np.sin(5*a+.23)+.29*np.sin(9*a+7*t)+.63*np.sin(3*a+5*t)
    return (.55*np.sin(f)+.25*np.cos(f*2+.45)+.17*np.sin(11*a-4*t)+.13*np.sin(23*a+t*4))
def ridge(x):
    return np.exp(-np.square(x))
def crest(x):
    return (.5+.5*np.cos(x))**2.6
def bottom(t,a):
    # Tight belt seat, controlled release below it, full hem and a longer rear train.
    c=np.cos(a);rear=((1-c)*.5)**2
    front=((1+c)*.5)**6
    h=.031+.087*front+.009*np.sin(7*a+.55)+.013*np.cos(11*a)+.026*np.sin(3*a+.27)-rear*.041
    h+=.014*np.sin(31*a+np.sin(6*a))+.012*np.cos(47*a)
    h=np.maximum(.009,h)
    z=1.251*(1.-t)+t*h
    n=flute(a,t)
    close=surface(np.maximum(.844,z),a,.008+.012*smooth(0,.205,t)+(.004+.009*smooth(0,.3,t))*n)
    m=smooth(.14,.35,t)[...,None]
    rx=.193+.084*t+.055*t**3+.039*t**12
    ry=.144+.069*t+.072*t**4+.023*t**9
    long=rear*t**6*(.12+.27*crest(a+2.34))
    r=n*(.018+.023*t)+.012*np.sin(5*a+3*t)*t+.004*np.cos(38*a-t*7)*t
    g=np.stack([(rx+r)*np.sin(a)-.079*long,.032-(ry+r)*c+long,z],-1)
    close[...,2]=z
    return close*(1-m)+g*m
