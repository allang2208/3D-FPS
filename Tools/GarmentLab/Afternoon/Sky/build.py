"""An optical stack on the existing R6 cloth. Coordinates in Kaitlin bind-space cm, +Y toward viewer."""
import json, os, shutil
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
root=Path(os.environ['DN_WORK'])
out=root/'Game'
params=json.loads((here/'design.json').read_bytes())
shutil.copyfile(here/'design.json',root/'Author/design.json')
d=json.loads((Path(os.environ['AF_SIX'])/'Hood/Game/Hood.json').read_bytes())
w=params['width_cm']/2
h=params['height_cm']/2
seat=params['rim_y_cm']
zc=params['centre_z_cm']
head=d['bones'].index('head')
def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1.e-12)
def push(name,v,n,uv,t,slot):
    v=np.asarray(v).reshape(-1,3);n=unit(np.asarray(n).reshape(-1,3))
    t=np.asarray(t,dtype=np.int32).reshape(-1,3)
    f=v[t]
    # UE source winding. The Blender exporter flips the Y axis.
    flip=(np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0])*n[t].mean(1)).sum(1)>0
    t[flip]=t[flip,::-1]
    index=len(d['positions'])
    d['positions']+=v.round(6).tolist()
    d['normals']+=n.round(7).tolist()
    d['uv']+=np.asarray(uv).reshape(-1,2).round(7).tolist()
    d['weights']+=[[[head,1.0]] for _ in v]
    d['triangles']+=(t+index).tolist()
    d['slots']+=[slot]*len(t)
    d['sections'].append([name,len(t)])
# The seam around the original draped neck stays with its native skin weights.
cut=d['slots'].index(2)
limit=1+int(np.max(d['triangles'][:cut]))
d['triangles']=d['triangles'][:cut];d['slots']=d['slots'][:cut]
d['sections']=d['sections'][:next(i for i,p in enumerate(d['sections']) if p[0]=='Seascape')]
for k in ('uv','positions','normals','weights'):d[k]=d[k][:limit]
v=np.asarray(d['positions']);n=np.asarray(d['normals'])
start=0
for key,count in d['sections']:
    ids=np.unique(d['triangles'][start:start+count]);start+=count
    if key=='Spun_brass_bezel':
        # Preserve the two turned beads and narrow the brass frontage.
        p=v[ids].reshape(25,145,3)
        s,c=np.sin(np.linspace(0,2*np.pi,145)),np.cos(np.linspace(0,2*np.pi,145))
        dr=(p[:,36,0]-8.65)[:,None]*.85
        p[:,:,0]=(w+dr)*s
        p[:,:,2]=zc+(h+dr)*c
        v[ids]=p.reshape(-1,3)
        # Update shading normals of the elliptical lathe, sharing both meridian seams.
        N=n[ids];N[:,0]*=8.65/w;N[:,2]*=11.05/h;n[ids]=unit(N)
    if key=='Turned_indigo_facing':
        q=v[ids].reshape(8,105,3)
        angle=np.linspace(0,2*np.pi,105)
        # Taper into the new inner rim without widening the hood silhouette.
        amount=np.array([0.,0.,0.,0.,.08,.56,1.,1.])[:,None]
        q[:,:,0]+=amount*(w-8.65)*np.sin(angle)
        q[:,:,2]+=amount*(h-11.05)*np.cos(angle)
        v[ids]=q.reshape(-1,3)
d['positions']=v.round(6).tolist();d['normals']=n.round(7).tolist()
def depth(s,layer):
    spec=params[layer];k=spec['conic']
    b=np.sqrt(np.maximum(1.-k*s,1.e-8))
    gain=spec['sag_cm']/(1.-np.sqrt(1.-k))
    return seat+spec['seat_cm']+gain*(b-np.sqrt(1.-k)),k*gain/b
def curved(name,layer,rings,sides,slot):
    # A single centre vertex, extra samples near the rim, and analytical normals.
    angle=np.arange(sides)*2.*np.pi/sides
    r=np.linspace(0,1,rings+1)[1:];r=r*(1.12-.12*r)
    x=np.r_[0,np.outer(r,np.sin(angle)).ravel()]
    z=np.r_[0,np.outer(r,np.cos(angle)).ravel()]
    y,slope=depth(x*x+z*z,layer)
    p=np.stack([w*x,y,zc+h*z],1)
    normal=unit(np.stack([slope*x/w,np.ones_like(x),slope*z/h],1))
    # Orthographic face mapping keeps the sea horizon straight on a double curve.
    uv=np.stack([.5+.5*x,.5-.5*z],1)
    i=np.arange(sides)+1
    a=np.arange((rings-1)*sides)+1
    b=np.where(a%sides==0,a+1-sides,a+1)
    tri=np.vstack([np.stack([0*i,i,np.roll(i,-1)],1),
                   np.stack([a,a+sides,b+sides],1),np.stack([a,b+sides,b],1)])
    push(name,p,normal,uv,tri,slot)
def fold():
    # Hull, valley folds and the two faces of the sail with real relief.
    p=np.array([[-1.05,.03,.26],[-.54,.058,-.25],[.52,.058,-.25],[1.05,.026,.255],
        [0,.224,-.026],[0,.206,-.26],[-.49,.12,.131],[-.06,.176,.59],[.48,.125,.121],
        [-.51,.017,-.115],[.51,.017,-.115],[-.035,.03,.07],[-.06,.102,.555]])
    info=params['boat'];p*=info['scale'];p[:,0]+=info['x_cm'];p[:,2]+=info['z_cm']
    p[:,1]+=depth((p[:,0]/w)**2+(p[:,2]/h)**2,'screen')[0]+.085
    p[:,2]+=zc
    t=np.array([[0,5,1],[0,4,5],[5,4,2],[2,4,3],[6,7,4],[4,7,8],[6,9,7],
                [8,7,10],[0,9,6],[3,8,10],[0,1,9],[10,2,3],[9,11,12],[12,11,10],
                [6,12,7],[7,12,8],[1,5,11],[11,5,2],[9,1,11],[11,2,10]])
    F=p[t];N=unit(np.cross(F[:,1]-F[:,0],F[:,2]-F[:,0]))
    N[:10]*=np.where(N[:10,1:2]<0,-1,1)
    N[10:]*=np.where(N[10:,1:2]>0,-1,1)
    push('Folded_paper_boat',F,np.repeat(N[:,None],3,axis=1),
         np.tile([[0.,0.],[1.,0.],[.5,1.]],(len(F),1)),np.arange(F.size//3).reshape(-1,3),3)
curved('Weather_sea','screen',27,120,2)
fold()
curved('Polished_glass','glass',34,144,4)
(out/'Hood.json').write_text(json.dumps(d,separators=(',',':')),'utf8')
(root/'Author/Hood_binding.json').write_text(json.dumps(dict(
    source='Garments/R6/Hood/Game/Hood.json',parts=d['sections'],rigid_bone='head',
    garment='SK_Afternoon_Traveler_Shell_Kaitlin',weather_slot='Weather',weather_index=2,
    vertices=len(d['positions']),triangles=len(d['triangles'])),indent=2))
print('R12',len(d['positions']),len(d['triangles']),d['sections'][-4:])
