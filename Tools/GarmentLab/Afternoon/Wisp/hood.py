"""R14: fitted display depth, independent folded paper and tapered wool fibres. Unit cm."""
import json,math
from pathlib import Path
import numpy as np
from leather import old,root,edge_report,unit
here=Path(__file__).resolve().parent
source=json.loads((old/'Game/Hood.json').read_bytes())
design=json.loads((old/'Author/design.json').read_bytes())
design['screen'].update(sag_cm=1.69,seat_cm=-.207)
design['boat'].update(x_cm=2.38,z_cm=-6.16,span_cm=2.53)
design['boat'].pop('scale',None)
cx=design['boat']['x_cm'];cz=design['boat']['z_cm']
zc=design['centre_z_cm'];w=design['width_cm']*.5;h=design['height_cm']*.5
def depth(kind,x,z):
    spec=design[kind];q=spec['conic'];s=(x/w)**2+(z/h)**2
    return design['rim_y_cm']+spec['seat_cm']+spec['sag_cm']*(np.sqrt(1-q*s)-np.sqrt(1-q))/(1-np.sqrt(1-q))
d={'bones':source['bones'],**{k:[] for k in ('positions','normals','uv','weights','sections','slots','triangles')}}
def add(label,p,n,uv,f,slot,links=None):
    p=np.asarray(p).reshape(-1,3);n=unit(np.asarray(n).reshape(-1,3));f=np.array(f).reshape(-1,3)
    if links is None:
        links=[[[d['bones'].index('head'),1.]]]*len(p)
    if label in ('Indigo_nap','Brim_fleece','Folded_paper_boat'):
        tri=p[f];g=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        reversed_face=(g*n[f].mean(axis=1)).sum(1)>0
        f[reversed_face]=f[reversed_face,::-1]
    d['sections'].append([label,len(f)]);d['triangles']+=(f+len(d['positions'])).tolist()
    d['positions']+=p.round(6).tolist();d['normals']+=n.round(7).tolist()
    d['uv']+=np.array(uv).reshape(-1,2).round(7).tolist()
    d['slots']+=[slot]*len(f);d['weights']+=links
def origami():
    # Geometry rather than a billboard. The aft valley sits beyond the most convex
    # part of the sea at this elevation so it remains visible as the camera turns.
    #               across    draft    height
    q=np.array([[-1.27,.425,.265],[-.682,.685,-.272],[.642,.66,-.272],[1.26,.335,.276],
                [.014,.857,-.043],[0.,.842,-.302],[-.648,.159,-.255],[.641,.155,-.255],
                [.011,.066,-.031],[.02,.070,-.285],[-.647,.449,.127],
                [-.024,.484,.723],[.59,.398,.12],[-.06,.685,.047],[-.052,.204,.055],
                [-.052,.408,.022],[-.064,.434,-.33]])
    x=q[:,0]+cx;z=q[:,2]+cz
    aft=depth('screen',np.zeros_like(z),z)+.068
    front=np.minimum(depth('glass',x,z)-.080,aft+1.39)
    y=aft+q[:,1]*(front-aft)
    boat=np.stack([x,y,z+zc],1)
    # Per-fold UV value also drives the folded-paper material in Unreal.
    faces=[
        (0,5,1,.24),(0,4,5,.945),(4,2,5,.36),(4,3,2,.72),
        (0,6,9,.45),(0,9,8,.87),(9,7,8,.52),(7,3,8,.78),
        (0,1,6,.36),(1,5,16,.41),(1,16,6,.47),(6,16,9,.48),
        (5,2,16,.34),(16,2,7,.37),(16,7,9,.42),(2,3,7,.47),
        (0,10,4,.38),(10,13,4,.52),(4,13,12,.48),(4,12,3,.31),
        (0,8,10,.54),(10,8,14,.47),(8,12,14,.52),(8,3,12,.49),
        (10,11,13,1.),(11,12,13,.24),(10,14,11,.85),(14,12,11,.35)]
    f=np.array([i[:3] for i in faces]);P=boat[f]
    N=unit(np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]))
    # The two large faces of the hull have distinct lighting, even edge-on.
    for i,direction in enumerate(([0,1,0],)*4+([0,-1,0],)*4+([0,0,-1],)*8+([0,0,1],)*8+([0,1,0],)*2+([0,-1,0],)*2):
        if N[i]@direction<0:N[i]*=-1
    uv=np.stack([np.tile([0.,1.,.5],len(f)),np.repeat([r[-1] for r in faces],3)],axis=1)
    add('Folded_paper_boat',P,np.repeat(N[:,None,:],3,axis=1),uv,np.arange(P.size//3).reshape(-1,3),3)
def fuzz(mesh,normal,uv,bind,label,amount,maxrow,seed):
    # Sample actual cloth triangles so roots stay attached. Short curled tufts are
    # grouped into a single section per panel and sample the existing wool atlas.
    rng=np.random.default_rng(seed)
    count=amount
    i=rng.integers(0,6 if label=='Brim_fleece' else maxrow,count)
    j=rng.integers(0,mesh.shape[1]-1,count)
    A=rng.random(count);B=rng.random(count)
    v=np.minimum(A,B);wgt=np.maximum(A,B)
    b=i+(A>B);k=j+(A<=B)
    def bary(data):
        return data[i,j]*(1.-wgt)[:,None]+data[i+1,j+1]*v[:,None]+data[b,k]*(wgt-v)[:,None]
    p=bary(mesh);n=unit(bary(normal))
    u=unit(mesh[i,j+1]-mesh[i,j]);r=unit(np.cross(n,u))
    phi=rng.normal(.0,1.21,(count,1))+rng.integers(0,2,(count,1))*np.pi
    along=unit(np.cos(phi)*u+np.sin(phi)*r)
    across=unit(np.cross(along,n))
    tangent=unit(np.cos(phi*.63)*across+np.sin(phi*.63)*n)
    height=rng.uniform(.035,.103,(count,1))
    length=rng.uniform(.052,.179,(count,1))
    outer=rng.random(count)<.094
    length[outer]*=1.59;height[outer]*=1.4
    if label=='Indigo_nap':height*=.82
    half=rng.uniform(.0058,.0118,(count,1))
    if label=='Brim_fleece':
        height*=1.46
        length*=1.33
    # Turn part of the fibres back on themselves to break up the perfectly round edge.
    foot=p-.012*n
    mid=p+n*height*.64+along*length*.45
    tip=p+n*height*rng.uniform(.30,1.10,(count,1))+along*length+across*rng.uniform(-.063,.063,(count,1))
    hair=np.stack([foot-half*tangent,foot+half*tangent,mid-half*tangent*.64,mid+half*tangent*.64,tip],1)
    normals=np.repeat(unit(n+.62*across)[:,None,:],5,axis=1)
    coords=bary(uv)
    # Occasional pale thread at the cut edge. Sample the R13 waxed-thread swatch.
    if label=='Brim_fleece':coords[rng.random(count)<.081]=[.056,.634]
    tex=np.repeat(coords[:,None,:],5,axis=1);tex[:,1,0]+=.00048;tex[:,2:,1]+=.00066;tex[:,3,0]+=.00035;tex[:,4,1]+=.00051
    faces=np.arange(count)[:,None,None]*5+np.array([[0,1,2],[2,1,3],[2,3,4]])[None,:,:]
    weights=[]
    for row in bary(bind):
        keep=np.flatnonzero(row>.0001);total=row[keep].sum()
        weights.extend([[[int(id),float(row[id]/total)] for id in keep]]*5)
    add(label,hair,normals,tex,faces,0,weights)
V,N,UV,T=(np.asarray(source[k])for k in ['positions','normals','uv','triangles'])
cursor=0;fibre=[]
for label,count in source['sections']:
    slot=source['slots'][cursor]
    ids,f=np.unique(T[cursor:cursor+count],return_inverse=True)
    cursor+=count
    if label=='Folded_paper_boat':
        origami();continue
    p,n,uv=V[ids],N[ids],UV[ids]
    if label=='Weather_sea':
        x=p[:,0];z=p[:,2]-zc;spec=design['screen'];k=spec['conic']
        p[:,1]=depth('screen',x,z)
        dy=k*spec['sag_cm']/((1.-np.sqrt(1.-k))*np.sqrt(1.-k*((x/w)**2+(z/h)**2)))
        n=unit(np.stack([dy*x/w**2,np.ones_like(x),dy*z/h**2],1))
    if label in ('Turned_wool_piping','Crown'):
        shape=('Brim_fleece',2050,12,999) if label=='Turned_wool_piping' else ('Indigo_nap',1570,18,488)
        bind=np.zeros((len(ids),len(d['bones'])),dtype='f')
        for j,ix in enumerate(ids):
            for bone,weight in source['weights'][ix]:bind[j,bone]=weight
        fibre.append((p.reshape(-1,105,3),n.reshape(-1,105,3),uv.reshape(-1,105,2),bind.reshape(-1,105,len(d['bones'])),*shape))
    add(label,p,n,uv,f.reshape(-1,3),slot,[source['weights'][k] for k in ids])
    if label=='Polished_glass':
        # Inward-only return: an oblique ray that passes the edge of the
        # primary plate should continue to see the ocean, never the rear hood.
        back=p.copy();back[:,1]-=.043
        backUV=uv.copy()
        backUV[:,0]=.5+.30*(uv[:,0]-.5)
        add('Weather_return',back,-n,backUV,f.reshape(-1,3)[:,::-1],2,[source['weights'][k] for k in ids])
for group in fibre:fuzz(*group)
(root/'Game/Hood.json').write_text(json.dumps(d,separators=(',',':')))
(root/'Author/design.json').write_text(json.dumps(design,indent=2,ensure_ascii=False),'utf8')
(root/'Author/Hood_binding.json').write_text(json.dumps(dict(parts=d['sections'],vertices=len(d['positions']),
    triangles=len(d['triangles']),surface={'R13':edge_report(source),'R14':edge_report(d)}),indent=2))
print('Hood',len(d['positions']),len(d['triangles']),edge_report(d))
# Keep the shadow and the reflection registered to the keel of the new boat.
wake=(old/'Author/Weather.ush').read_text('utf8')
wake=wake.replace('(3.18, -6.57)','(2.38, -6.46)').replace('.67925,.7993','.63416,.79444')
(root/'Author/Weather.ush').write_text(wake,'utf8')
