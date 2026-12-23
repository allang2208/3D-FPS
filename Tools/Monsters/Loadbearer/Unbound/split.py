import json,sys,numpy as np
from pathlib import Path
from scipy.ndimage import distance_transform_edt
from PIL import Image,ImageDraw
import shapely as sh
from collections import defaultdict
root=Path(sys.argv[1]);base=root/'Master'
skin=np.load(base/'skin.npz')
V,W,T,UV,N=[skin[k] for k in ('V','W','T','uv','norm')]
bind=json.loads((base/'bind.json').read_text())
names=list(bind)
x,y,z=V.T
def unit(v):return v/np.linalg.norm(v)
D=unit(np.array([39.,103.,195.]))
S=unit(np.cross([0.,1.,0.],D))
B=np.cross(D,S)
basis=np.stack((S,B,D),axis=1)
anchor=np.array(bind['stele'][1])
P=(V-anchor)@basis
s,t,h=P.T

# Place the seam in a single cross section of the narrow limestone foot above the harness.
cut=28.30
hem=np.load(base/'panels.npz')['sections']
def donor(mask):
    atlas=Image.new('1',(2048,2048))
    pen=ImageDraw.Draw(atlas)
    for v in (UV[mask]*2047):pen.polygon(list(map(tuple,v)),fill=1)
    d=distance_transform_edt(np.array(atlas))
    j,i=np.unravel_index(d.argmax(),d.shape)
    return [float(i/2048),float(j/2048),float((d[j,i]-2.)/2048)]
swatch={'calcite':donor((h[T].min(1)>72)&(h[T].max(1)<192)),
        'iron':donor((W[:,[names.index('chain_0'+str(i)) for i in range(1,6)]].sum(1)[T].min(1)>.70)),
        'dark':donor((h[T].min(1)>-25)&(h[T].max(1)<7)&(np.abs(s[T]).max(1)<55))}
print('UV donors',swatch,flush=True)
# The source retopology omitted collinear zero-area faces. Split the long
# sides of the five resulting T-junctions and discard the isolated fin at the tip.
edge_fix={(16801,17858):17362,(25309,26233):25767,(32602,33510):33063,
          (33191,34554):33885,(40568,40666):40616}
positive=h>cut
verts=list(V);weights=list(W)
onedge={}
rim=defaultdict(set)
def crossing(i,j):
    a,b=sorted((i,j))
    f=(cut-h[a])/(h[b]-h[a])
    if (a,b) not in onedge:
        onedge[a,b]=len(verts)
        verts.append(V[a]+(V[b]-V[a])*f)
        weights.append(W[a]+(W[b]-W[a])*f)
    return onedge[a,b], f if i==a else 1.-f
both=[]
for top in [False,True]:
    allin=(positive[T]==top).all(1)
    side=(positive[T]==top).any(1)&~allin
    if top:allin&=~(np.sort(T,axis=1)==[33572,33589,33937]).all(1)
    faces=T[allin].tolist()
    uv=UV[allin].tolist();nr=N[allin].tolist()
    loose=hem[allin].tolist()
    if top:
        for idx in range(len(faces)):
            row=faces[idx]
            for i in range(3):
                j=(i+1)%3;k=(i+2)%3
                mid=edge_fix.get(tuple(sorted((row[i],row[j]))))
                if mid is None:continue
                faces[idx]=[row[i],mid,row[k]];faces.append([mid,row[j],row[k]])
                for buff in (uv,nr):
                    rec=buff[idx];p=(np.array(rec[i])+rec[j])*.5
                    if buff is nr:p=unit(p)
                    buff[idx]=[rec[i],p,rec[k]];buff.append([p,rec[j],rec[k]])
                loose.append(False)
                break
    for idx in np.flatnonzero(side):
        tri=T[idx];poly=[];joins=[]
        for i in range(3):
            j=(i+1)%3
            a,b=tri[i],tri[j]
            if positive[a]==top:poly.append((a,UV[idx,i],N[idx,i]))
            if positive[a]!=positive[b]:
                mid,w=crossing(a,b)
                joins.append(mid)
                poly.append((mid,UV[idx,i]*(1-w)+UV[idx,j]*w,unit(N[idx,i]*(1-w)+N[idx,j]*w)))
        l,r=joins;rim[l].add(r);rim[r].add(l)
        for j in range(1,len(poly)-1):
            face,tex,nrml=zip(poly[0],poly[j],poly[j+1])
            faces.append(face);uv.append(tex);nr.append(nrml);loose.append(False)
    both.append((faces,uv,nr,loose))
loop=[min(rim)]
while len(loop)<len(rim):
    nxt=sorted(rim[loop[-1]].difference(loop))
    if not nxt:raise ValueError('Broken socket boundary')
    loop.append(nxt[0])
section=(np.array(verts)[loop]-anchor)@basis
polygon=sh.Polygon(section[:,:2])
if not polygon.is_valid:raise RuntimeError('Overlapping cut')
pivot=anchor+basis@np.array([polygon.centroid.x,polygon.centroid.y,cut])
def new_weight():
    res=np.zeros(W.shape[1]);res[names.index('chest')]=1.
    return res
# A shared, irregular break surface. Constrain the boundary and insert a
# staggered interior lattice, so no repair polygon crosses a concave edge.
ring=sh.LineString(polygon.exterior.coords)
rng=np.random.default_rng(19027)
pts=[]
for j in range(-6,6):
    for i in range(-7,9):
        p=np.array([7.8*i+(j%2)*3.9,7.2*j])+rng.uniform(-1.9,1.9,2)
        if polygon.contains(sh.Point(p)) and ring.distance(sh.Point(p))>4.5:pts.append(p)
# Tiny triangular constraints give each interior point three chipped facets.
holes=[];coords={tuple(p[:2]):l for p,l in zip(section,loop)}
for p in pts:
    theta=rng.uniform(0,np.pi)+np.arange(3)*2*np.pi/3.
    corners=p+np.c_[np.cos(theta),np.sin(theta)]*rng.uniform(.85,1.55)
    holes.append(corners)
    depth=rng.uniform(-2.2,1.4)
    for uv in corners:
        coords[tuple(uv)]=len(verts)
        verts.append(anchor+basis@np.r_[uv,cut+depth+rng.uniform(-.55,.55)])
        weights.append(new_weight())
surface=sh.Polygon(section[:,:2],holes)
caps=[np.asarray(t.exterior.coords)[:3] for t in sh.get_parts(sh.constrained_delaunay_triangles(surface))]+holes
for top,(faces,uv,nr,loose) in enumerate(both):
    for tri in caps:
        ids=[coords[tuple(x)] for x in tri]
        p,q,r=[verts[i] for i in ids]
        normal=unit(np.cross(q-p,r-p))
        if (normal@D>0)==bool(top):ids.reverse();normal=-normal
        faces.append(ids)
        # Both surfaces sample the original UV atlas, using the weathered dark
        # mounting recess on the back and limestone on the detached weapon.
        u,v,scale=swatch['calcite' if top else 'dark']
        uv.append([np.array([u,v])+((verts[i]-pivot)@basis)[:2]*(scale/70.) for i in ids])
        nr.append([normal]*3);loose.append(False)
    ids,idx=np.unique(faces,return_inverse=True)
    triangles=idx.reshape(-1,3)
    xyz=np.asarray(verts)[ids];normal=np.array(nr)
    if top:
        xyz=(xyz-pivot)@basis
        normal=normal@basis
        np.savez_compressed(base/'stele.npz',V=xyz,T=triangles,uv=uv,norm=normal)
    else:
        w=np.asarray(weights)[ids].copy()
        w[:,names.index('chest')]+=w[:,names.index('stele')]+w[:,names.index('crown')]
        w[:,[names.index('stele'),names.index('crown')]]=0.
        w[ids>=len(V)]=new_weight()
        np.put_along_axis(w,np.argsort(-w)[:,4:],0.,axis=1)
        w/=w.sum(1)[:,None]
        np.savez_compressed(base/'unbound.npz',V=xyz,T=triangles,uv=uv,norm=normal,W=w,sections=loose)
    print(('body','stele')[top],len(xyz),len(triangles),xyz.min(0),xyz.max(0))
# Convert the pivot and mesh frame together, reflecting Blender Y for UE.
flip=np.diag([1.,-1.,1.])
report=dict(pivot_cm=pivot.tolist(),axes=basis.tolist(),surface_cm2=polygon.area,
    seam_vertices=len(loop),cap_triangles=len(caps),stone_bounds_cm=[xyz.min(0).tolist(),xyz.max(0).tolist()],
    ue_ref_cm=(flip@pivot).tolist(),ue_ref_basis=(flip@basis@flip).tolist(),uv=swatch)
(root/'Receipts/cut.json').write_text(json.dumps(report,indent=2))
