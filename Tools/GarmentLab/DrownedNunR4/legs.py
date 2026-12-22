"""Make a dressed, non-destructive body derivative. Preserve R3 head, hands and foot details.
Use exact plane intersections and a stitched ankle transition to a measured, low-ring lower leg.
Texture coordinates here use glTF (upper-left) convention until Blender import."""
from common import *
from scipy.interpolate import CubicSpline,PchipInterpolator
from scipy.ndimage import gaussian_filter1d,distance_transform_edt
from PIL import Image
import io,moderngl as gl
pos=blender_xyz(body['POSITION']);norm=blender_xyz(body['NORMAL']);tangent=blender_xyz(body['TANGENT'])
handed=body['TANGENT'][:,3]
uv=body['TEXCOORD_0']
F=body['tri'];xy=pos[F].mean(1)
leg=(xy[:,2]<.762)&(abs(xy[:,0])<.254)
baseweight=np.zeros((len(pos),len(bones)),float)
np.put_along_axis(baseweight,body['JOINTS_0'].astype('i'),body['WEIGHTS_0'].astype(float),axis=1)
# Some empty weight slots refer to joint zero.
baseweight.fill(0.)
for c in range(4):np.add.at(baseweight,(np.arange(len(pos)),body['JOINTS_0'][:,c]),body['WEIGHTS_0'][:,c])
V=[];W=[];T=[];U=[];N=[];idx={}
def vertex(p,b,n):
    key=tuple(np.rint(p*1.e7).astype(int))
    if key in idx:return idx[key]
    idx[key]=len(V);V.append(p);W.append(b);N.append(n)
    return len(V)-1
def face(ids,coords):
    if len(set(ids))!=len(ids):return
    T.append(ids);U.extend(coords)
def retain(faces):
    for ff in faces:
        face([vertex(pos[k],baseweight[k],norm[k]) for k in ff],uv[ff])
retain(F[~leg])
# Place the cut away from existing mesh vertices.
zs=np.unique(pos[(pos[:,2]>.14)&(pos[:,2]<.154),2])
j=np.argmax(np.diff(zs));z0=(zs[j]+zs[j+1])*.5
z1=.745
levels=np.array([z0,.159,.179,.203,.231,.266,.302,.344,.38,.412,.442,.47,.492,.511,.529,.545,.56,.576,.593,.614,.641,.674,.709,z1])
Ncol=39
skin=w/'Maps/00_Body';skin.mkdir(exist_ok=True)
ctx=gl.create_standalone_context(require=330)
vs="""#version 330
in vec2 dest;in vec2 st;in vec3 n;in vec3 tx;in float sign0;in vec3 nx;in vec3 nt;
out vec2 coord;out vec3 normal;out vec3 tanx;out vec3 tany;out vec3 nn;out vec3 tt;
void main(){coord=st;normal=n;tanx=tx;tany=cross(n,tx)*sign0;nn=nx;tt=nt;gl_Position=vec4(dest*2.-1.,0.,1.);}
"""
fs="""#version 330
uniform sampler2D albedo,normalmap,orm;
in vec2 coord;in vec3 normal;in vec3 tanx;in vec3 tany;in vec3 nn;in vec3 tt;
layout(location=0) out vec4 bc;layout(location=1) out vec4 ng;layout(location=2) out vec4 packedMap;
void main(){bc=vec4(texture(albedo,coord).rgb,1.);
vec3 d=texture(normalmap,coord).rgb*2.-1.;
vec3 v=normalize(mat3(normalize(tanx),normalize(tany),normalize(normal))*d);
vec3 un=normalize(nn);vec3 ut=normalize(tt-un*dot(un,tt));
vec3 outN=vec3(dot(v,ut),dot(v,cross(un,ut)),max(.3,dot(v,un)));
ng=vec4(normalize(outN)*.5+.5,1.);packedMap=vec4(texture(orm,coord).rgb,1.);}
"""
pg=ctx.program(vertex_shader=vs,fragment_shader=fs)
raw=[];textures=[]
for ii,(name,glind) in enumerate([('albedo',10),('normalmap',9),('orm',11)]):
    im=Image.open(io.BytesIO(src.view(g['images'][glind]['bufferView']))).convert('RGB')
    raw.append(np.array(im));tex=ctx.texture(im.size,3,im.tobytes());tex.use(ii);textures.append(tex);pg[name].value=ii
def coordinates(uv_,side):
    return (np.array(uv_)*[952,1032]+[824,724 if side>0 else 1890])/4096.
def unit(q):return q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1e-12)
summ={}
for side in (1,-1):
    f0=F[leg&(xy[:,0]*side>0)]
    zl=pos[f0,2]
    retain(f0[zl.max(1)<z0])
    boundary=set()
    for ff in f0[(zl.min(1)<z0)&(zl.max(1)>z0)]:
        ii=[];cols=[]
        for k,l in zip(ff,np.roll(ff,-1)):
            if pos[k,2]<z0:
                ii.append(vertex(pos[k],baseweight[k],norm[k]));cols.append(uv[k])
            if (pos[k,2]<z0)!=(pos[l,2]<z0):
                s=(z0-pos[k,2])/(pos[l,2]-pos[k,2])
                mix=lambda arr:arr[k]*(1.-s)+arr[l]*s
                q=vertex(mix(pos),mix(baseweight),mix(norm));boundary.add(q)
                ii.append(q);cols.append(mix(uv))
        for j in range(1,len(ii)-1):face([ii[0],ii[j],ii[j+1]],[cols[0],cols[j],cols[j+1]])
    def section(z):
        f=f0[(zl.min(1)<=z)&(zl.max(1)>=z)]
        x=f.ravel();y=np.roll(f,-1,axis=1).ravel()
        keep=(pos[x,2]<=z)&(pos[y,2]>z)
        x=x[keep];y=y[keep]
        a=(z-pos[x,2])/(pos[y,2]-pos[x,2])
        return pos[x]*(1.-a[:,None])+pos[y]*a[:,None],baseweight[x]*(1.-a[:,None])+baseweight[y]*a[:,None]
    secs=[section(z) for z in levels]
    centers=np.array([(s[:,:2].max(0)+s[:,:2].min(0))*.5 for s,_ in secs])
    centers=gaussian_filter1d(centers,.62,axis=0,mode='nearest')
    def angle(x,c):
        d=x[:,:2]-c
        return np.mod(np.arctan2(d[:,0],-d[:,1])+np.pi,2*np.pi)/(2*np.pi)
    rows=[];weights=[]
    for (vs0,bw),c in zip(secs,centers):
        aa=angle(vs0,c)
        k=np.argsort(aa)
        aa,ii=np.unique(aa[k].round(6),return_index=True);k=k[ii]
        ts=np.arange(Ncol)/Ncol
        def lerp(data):return np.stack([np.interp(ts,aa,col[k],period=1.) for col in data.T],1)
        rows.append(lerp(vs0));weights.append(lerp(bw))
    g0=np.array(rows)
    dx=unit(np.roll(g0,-1,1)-np.roll(g0,1,1))
    dz=np.gradient(g0,levels,axis=0)
    normals=unit(np.cross(dx,dz))
    def cs(i,k):
        return coordinates((i/Ncol,1.-(levels[k]-z0)/(z1-z0)),side)
    # The first regular ring is sewn onto the exact ankle contour by a zipper strip.
    prev=None
    for k in range(1,len(levels)):
        nxt=[vertex(q,b,n) for q,b,n in zip(rows[k],weights[k],normals[k])]
        if k==1:
            ids=list(boundary);u=angle(np.array([V[i] for i in ids]),centers[0])
            start=np.argmin(np.minimum(u,1-u))
            u=np.mod(u-u[start],1.);ix=np.argsort(u);u=np.r_[u[ix],1.];ids=[ids[i] for i in ix]
            m=len(ids);i=j=0
            while i<m or j<Ncol:
                lo=ids[i%m];up=nxt[j%Ncol];c0=coordinates([u[i],1],side)
                if i<m and (j==Ncol or u[i+1]<(j+1)/Ncol):
                    face([lo,ids[(i+1)%m],up],[c0,coordinates([u[i+1],1],side),cs(j,k)]);i+=1
                else:
                    face([lo,nxt[(j+1)%Ncol],up],[c0,cs(j+1,k),cs(j,k)]);j+=1
        else:
            for i in range(Ncol):
                j=(i+1)%Ncol
                face([prev[i],prev[j],nxt[j],nxt[i]],[cs(i,k-1),cs(i+1,k-1),cs(i+1,k),cs(i,k)])
        prev=nxt
    # Project the original detailed leg skin into the two unoccupied strips in the worn body atlas.
    f=f0[(zl.max(1)>z0-.01)&(zl.min(1)<z1+.009)]
    ids=f.ravel();select=pos[ids];h=select[:,2]
    cen=PchipInterpolator(levels,centers)(np.clip(h,z0,z1))
    theta=angle(select,cen).reshape(-1,3)
    split=np.ptp(theta,axis=1)>.5
    theta[(theta<.5)&split[:,None]]+=1.
    t=theta.ravel();y=1.-(h-z0)/(z1-z0)
    def sample(q):
        i=np.clip(np.searchsorted(levels,h)-1,0,len(levels)-2)
        b=np.clip((h-levels[i])/(levels[i+1]-levels[i]),0,1)[:,None]
        l=np.floor(t*Ncol).astype(int);c=(t*Ncol-l)[:,None]
        return (1-b)*((1-c)*q[i,l%Ncol]+c*q[i,(l+1)%Ncol])+b*((1-c)*q[i+1,l%Ncol]+c*q[i+1,(l+1)%Ncol])
    data=np.c_[t,y,uv[ids],norm[ids],tangent[ids],handed[ids],sample(normals),sample(dx)].astype('f')
    seam=data.reshape(-1,3,17)[split].reshape(-1,17).copy();seam[:,0]-=1
    vbo=ctx.buffer(np.vstack([data,seam]).tobytes());draw=ctx.vertex_array(pg,[(vbo,'2f 2f 3f 3f 1f 3f 3f','dest','st','n','tx','sign0','nx','nt')])
    targets=[ctx.texture((952,1032),4) for _ in range(3)]
    fb=ctx.framebuffer(targets);fb.use();fb.clear();ctx.viewport=(0,0,952,1032);draw.render(mode=gl.TRIANGLES)
    for i in range(3):
        field=np.frombuffer(fb.read(components=4,attachment=i,alignment=1),np.uint8).reshape(1032,952,4)
        if i==0:lookup=distance_transform_edt(field[:,:,3]==0,return_distances=False,return_indices=True)
        pixels=np.pad(field[tuple(lookup)][:,:,:3],((10,10),(10,10),(0,0)),mode='edge')
        y0=(724 if side>0 else 1890)-10
        raw[i][y0:y0+1052,814:1786]=pixels
    summ[str(side)]=dict(ankle=len(boundary),loops=len(levels)-1,columns=Ncol)
for name,tex in zip(['BaseColor','NormalGL','ORM'],raw):Image.fromarray(tex).save(skin/(name+'.png'),compress_level=2)
# Meshy left three zero-thickness opposing fins anchored on already closed edges.
# Excise only such redundant pairs, never a real two-sided hem or a boundary.
from collections import defaultdict
edges=defaultdict(set);duplicates=defaultdict(list);coords=[]
b=0
for k,face0 in enumerate(T):
    coords.append(U[b:b+len(face0)]);b+=len(face0)
    if len(face0)!=3:continue
    duplicates[tuple(sorted(face0))].append(k)
    for i,j in zip(face0,face0[1:]+face0[:1]):edges[tuple(sorted((i,j)))].add(k)
unused=set()
for ids,incident in duplicates.items():
    if len(incident)!=2:continue
    q=[len(edges[tuple(sorted((i,j)))]) for i,j in zip(ids,ids[1:]+ids[:1])]
    if sorted(q)==[2,2,4]:unused.update(incident)
# Where a T-junction was covered by a collinear triangle, split its sound neighbour
# at the actual middle vertex and interpolate both loop UVs along the shared edge.
for k,verts in enumerate(T.copy()):
    if k in unused or len(verts)!=3:continue
    x,y,z=[V[i] for i in verts]
    if np.linalg.norm(np.cross(y-x,z-x))>1.e-11:continue
    i,j=max([(verts[l],verts[(l+1)%3]) for l in range(3)],key=lambda pair:np.linalg.norm(V[pair[0]]-V[pair[1]]))
    mid=next(z for z in verts if z!=i and z!=j)
    neigh=edges[tuple(sorted((i,j)))]-{k}
    if len(neigh)!=1:continue
    h=next(iter(neigh));last=next(z for z in T[h] if z not in (i,j))
    u0,u1,ul=[coords[h][T[h].index(z)] for z in (j,i,last)]
    ratio=np.linalg.norm(V[mid]-V[j])/np.linalg.norm(V[i]-V[j]);um=u0+ratio*(u1-u0)
    T[h]=[j,mid,last];coords[h]=[u0,um,ul]
    T[k]=[mid,i,last];coords[k]=[um,u1,ul]
U=[uv0 for k,chart in enumerate(coords) if k not in unused for uv0 in chart]
T=[face0 for k,face0 in enumerate(T) if k not in unused]
used,back=np.unique(np.array([i for face0 in T for i in face0]),return_inverse=True)
V=np.array(V)[used];W=np.array(W)[used];N=np.array(N)[used]
flat0=back.flatten().tolist();o=np.r_[0,np.cumsum([len(face0) for face0 in T])]
T=[flat0[b:e0] for b,e0 in zip(o,o[1:])]
tri=[f for f in T if len(f)==3];quad=[f for f in T if len(f)==4]
np.savez_compressed(a/'Body.npz',pos=V,weights=W,faces=np.array([i for ff in T for i in ff],dtype='i'),degree=[len(ff) for ff in T],uv=np.array(U)*[1.,-1.]+[0.,1.],normals=unit(np.asarray(N)),bones=bones)
summ['body_triangles']=len(tri)+2*len(quad)
print(summ)
(a/'Body.json').write_text(json.dumps(summ,indent=2))
