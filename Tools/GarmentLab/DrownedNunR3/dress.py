"""Build editable fitted garment, trim and isolated simulation surfaces. Blender 5.1 headless."""
from pathlib import Path
import bpy,sys,math,random,json,os
import numpy as np
from mathutils import Vector,Matrix
from mathutils.kdtree import KDTree
work=Path(sys.argv[sys.argv.index('--')+1]); A=work/'Author';P=work/'Maps';E=work/'Export'
read=json.loads((A/'tailoring.json').read_text());D=np.load(A/'Tailoring.npz')
S=read['scale'];groupnames=list(read['bones']);rng=random.Random(2305)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
prefs=bpy.context.preferences.filepaths
if hasattr(prefs,'file_preview_type'):prefs.file_preview_type='NONE'
sc.name='Drowned Nun | Garment study 03'
def collection(name):
    c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
main=collection('01 | R3 body and fitting armature')
cloth=collection('02 | Habit - double hems')
deco=collection('03 | Iris, cord, bronze and frayed edges')
proxies=collection('04 | Physics cages - exclude from GLB')
def link(ob,c):c.objects.link(ob);return ob
def move(ob,c):
    for x in list(ob.users_collection):x.objects.unlink(ob)
    link(ob,c)
def active(ob):
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
def material(n,base,rough=.72,metal=0.):
    mat=bpy.data.materials.new(n)
    mat.use_nodes=True;mat.diffuse_color=(*base,1.)
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*base,1.);bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
    return mat

sys.path.insert(0,str(Path(__file__).parent))
from layout import tiles,groups,clip,R1,table,RES
from mathutils.bvhtree import BVHTree
from math import pi,sin,cos,exp
mats={}
aoGroup=bpy.data.node_groups.new("glTF Material Output","ShaderNodeTree")
aoGroup.interface.new_socket(name="Occlusion",in_out="INPUT",socket_type="NodeSocketFloat")
aoGroup.nodes.new("NodeGroupInput")
aoGroup.nodes.new("NodeGroupOutput")
def loadmap(nt,k,tag,x,y):
    tx=nt.nodes.new('ShaderNodeTexImage');tx.location=(x,y);tx.label=tag
    tx.image=bpy.data.images.load(str(P/k/(tag+'.png')),check_existing=True)
    if tag not in ('BaseColor','DryBaseColor'):tx.image.colorspace_settings.name='Non-Color'
    return tx
for k in groups:
    mat=material('DN3_'+k,(.70,.64,.55));mats[k]=mat
    mat.use_backface_culling=False
    nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
    nt.links.new(loadmap(nt,k,'BaseColor',-960,360).outputs[0],bs.inputs['Base Color'])
    norm=nt.nodes.new('ShaderNodeNormalMap');norm.location=(-490,0)
    nt.links.new(loadmap(nt,k,'NormalGL',-960,0).outputs[0],norm.inputs['Color'])
    nt.links.new(norm.outputs[0],bs.inputs['Normal'])
    sep=nt.nodes.new('ShaderNodeSeparateColor');sep.location=(-490,-340)
    nt.links.new(loadmap(nt,k,'ORM',-960,-340).outputs[0],sep.inputs[0])
    nt.links.new(sep.outputs[1],bs.inputs['Roughness']);nt.links.new(sep.outputs[2],bs.inputs['Metallic'])
    ao=nt.nodes.new('ShaderNodeGroup');ao.node_tree=aoGroup;ao.location=(-210,-690)
    nt.links.new(sep.outputs[0],ao.inputs['Occlusion'])
# Use the original material and vertex order wherever possible, retaining the source GLB separately.
bpy.ops.import_scene.gltf(filepath=str(R1/'Input/Body.glb'),merge_vertices=False)
body=next(o for o in sc.objects if o.type=='MESH')
body.name='PaleVein | complete fitting body';move(body,main)
active(body);bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
base=min(i.co.z for i in body.data.vertices)
body.data.transform(Matrix.Translation((0,0,-base)))
armdata=bpy.data.armatures.new('DN_FittingRig')
arm=link(bpy.data.objects.new('DN_FittingRig',armdata),main);arm.display_type='WIRE';armdata.display_type='STICK'
arm['purpose']='A-pose fitting only. Remap to approved battle skeleton before animation.'
active(arm);bpy.ops.object.mode_set(mode='EDIT')
for name,(a,b,parent) in read['bones'].items():
    bn=armdata.edit_bones.new(name);bn.head=Vector(a)*S;bn.tail=Vector(b)*S
    if parent:bn.parent=armdata.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
def bind(ob,w):
    groups=[ob.vertex_groups.new(name=k) for k in groupnames]
    for i,row in enumerate(w):
        for k in np.flatnonzero(row>.00005):groups[k].add([i],float(row[k]),'REPLACE')
    ob.parent=arm
    ad=ob.modifiers.new('Fitting armature','ARMATURE');ad.object=arm
def follow(bone):
    w=np.zeros(len(groupnames));w[groupnames.index(bone)]=1.;return w
verts=np.load(R1/'Author/body.npz')['v']
kd=KDTree(len(verts))
for ix,pt in enumerate(verts):kd.insert(pt,ix)
kd.balance()
bind(body,D['body'][[kd.find(x.co)[1] for x in body.data.vertices]])
# Keep all original anatomy. Only the character's permanent underlayers receive a reversible viewport mask.
vg=body.vertex_groups.new(name='DN_Exposed')
vg.add([v.index for v in body.data.vertices if v.co.z/S<.753 or v.co.z/S>1.598 or (abs(v.co.x)/S>.284 and v.co.z/S<1.032)],1,'REPLACE')
mask=body.modifiers.new('Covered base layer | reversible','MASK');mask.vertex_group=vg.name
def make(name,vertices,faces,mat,col):
    me=bpy.data.meshes.new(name);me.from_pydata(vertices,[],faces);me.update()
    ob=link(bpy.data.objects.new(name,me),col);me.materials.append(mat)
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),dtype=bool))
    return ob

def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-10)
def span(entries,axis,periodic=False):
    q=np.diff(entries,axis=axis,append=np.take(entries,[0],axis=axis)) if periodic else np.diff(entries,axis=axis)
    d=np.sqrt(np.sum(q*q,axis=2)).mean(axis=1-axis)
    s=np.r_[0,np.cumsum(np.maximum(d,1.e-5))]
    return s/s[-1]
projection_uv={}
parts={item['name']:item for item in read['parts']}
def panel(key,proxy=False):
    par=parts[key];G=D[key].copy();r,n,_=G.shape;loop=par['closed']
    W=D[key+'_weights'].reshape(r,n,-1);free=D[key+'_free']
    mat=tiles[key][0]
    if proxy:
        stride=2
        if key=='Gown':
            G=np.load(A/'Skirt.npz')['cage']
            gs=np.rint(np.linspace(0,r-1,len(G))).astype(int)
            ix=np.rint(np.arange(G.shape[1])*n/G.shape[1]).astype(int)
            W=W[gs][:,ix];free=free[gs][:,ix]
        else:
            ii=np.unique(np.r_[np.arange(0,r,stride),r-1])
            jj=np.arange(0,n,stride) if loop else np.unique(np.r_[np.arange(0,n,stride),n-1])
            G=G[ii][:,jj];W=W[ii][:,jj];free=free[ii][:,jj]
    else:
        # A true turned edge at the open end. The two turn-back strips reserve
        # their own UV rows. Closed cloth is single-layer through the interior.
        du=np.roll(G,-1,1)-np.roll(G,1,1) if loop else np.gradient(G,axis=1)
        dt=np.gradient(G,axis=0)
        N=unit(np.cross(dt,du))*(-1 if par['reverse'] else 1)
        if key in ('Gown','Surcoat','SleeveL','SleeveR','CuffL','CuffR','Veil','Cape','Yoke','Sash','Neck','Brow'):
            th=par['thickness']*S
            T=unit(dt[-1]);end=G[-1]
            G=np.concatenate([G,(end+T*th*.45-N[-1]*th*.60)[None],(end-N[-1]*th*1.24)[None],(end-.004*T-N[-1]*th*1.36)[None]])
            W=np.concatenate([W,np.repeat(W[-1:],3,axis=0)]);free=np.concatenate([free,np.repeat(free[-1:],3,axis=0)])
            if not loop:
                N=np.concatenate([N,np.repeat(N[-1:],3,axis=0)])
                G=np.concatenate([G[:,:1]-N[:,:1]*th,G,G[:,-1:]-N[:,-1:]*th],axis=1)
                W=np.concatenate([W[:,:1],W,W[:,-1:]],axis=1)
                free=np.concatenate([free[:,:1],free,free[:,-1:]],axis=1)
    r,n,_=G.shape
    u=span(G,1,loop);v=span(G,0);u0,v0,du,dv=clip(key)
    k=np.arange(r-1)[:,None]*n+np.arange(n if loop else n-1)[None,:]
    j=k+1
    if loop:j[:,-1]-=n
    faces=np.stack([k,k+n,j+n,j],axis=2).reshape(-1,4)
    xx,yy=np.meshgrid(u,v)
    U=np.stack([xx,yy],-1)
    tex=np.stack([U[:-1,:-1],U[1:,:-1],U[1:,1:],U[:-1,1:]],-2).reshape(-1,4,2)
    if par['reverse']:faces=faces[:,::-1];tex=tex[:,::-1]
    name=key
    if proxy:
        name={'Gown':'RobeSimulationProxy','Surcoat':'OverdressSimulationProxy','Veil':'VeilSimulationProxy','Cape':'CapeSimulationProxy','SleeveL':'SleeveSimulationProxy_L','SleeveR':'SleeveSimulationProxy_R'}[key]
        mt=material(name,(.07,.37,.39))
    else:mt=mats[mat]
    ob=make(name,G.reshape(-1,3).tolist(),faces.tolist(),mt,proxies if proxy else cloth)
    ob['piece']=key
    ob['mapping']=key
    if not proxy:
        g0=D[key];start=1 if not loop else 0
        projection_uv[key]=np.array([u0,v0])+U[:len(g0),start:start+g0.shape[1]+int(loop)]*np.array([du,-dv])
    uv=np.array([u0,v0])+tex*np.array([du,-dv])
    layer=ob.data.uv_layers.new(name='Atlas')
    layer.data.foreach_set('uv',np.ascontiguousarray(uv,dtype=np.float32).ravel())
    bind(ob,W.reshape(-1,len(groupnames)))
    if free.max()>0:
        for name,field in [('ClothPin',1.-free),('MaxDistanceNormalized',free)]:
            g=ob.vertex_groups.new(name=name)
            for q,amt in enumerate(field.ravel()):
                if amt>0:g.add([q],float(amt),'REPLACE')
    if proxy:ob.display_type='WIRE';ob.hide_render=True
    return ob
outfit={key:panel(key) for key in parts}
np.savez(A/'BakingUV.npz',**projection_uv)
for key in ('Gown','Surcoat','SleeveL','SleeveR','Cape','Veil'):panel(key,True)
# The collar, guimpe and dress form the bearing surface of the rosary.
def support(names):
    pos=[];faces=[];weights=[]
    for key in names:
        ob=outfit[key];offset=len(pos)
        faces.extend([[offset+j for j in poly.vertices] for poly in ob.data.polygons])
        for vertex in ob.data.vertices:
            pos.append(vertex.co.copy());w=np.zeros(len(groupnames))
            for vg in vertex.groups:
                if vg.group<len(groupnames):w[vg.group]=vg.weight
            weights.append(w)
    return BVHTree.FromPolygons(pos,faces,all_triangles=False),faces,weights
contact,fs,weights=support(['Neck','Yoke','Bodice'])
def probe(a,z):
    d=Vector((sin(a),-cos(a),0))
    c=Vector((0,.04*S,z))
    hit,_,k,_=contact.ray_cast(c+.5*d,-d,.495)
    if hit is None:raise RuntimeError(('Rosary support point unavailable',a,z))
    return (hit-c).dot(d),np.mean([weights[ix] for ix in fs[k]],axis=0)
def attach(key,t,u):
    g=D[key];m,n,_=g.shape
    ww=D[key+'_weights'].reshape(m,n,-1)
    closed=parts[key]['closed']
    x=min(m-1.00001,max(0,t*(m-1)))
    y=u*n%n if closed else min(n-1.00001,max(0,u*(n-1)))
    i,j=int(x),int(y);k=(j+1)%n
    def sample(B):
        return ((i+1-x)*((1-y+j)*B[i,j]+(y-j)*B[i,k])+
                (x-i)*((1-y+j)*B[i+1,j]+(y-j)*B[i+1,k]))
    return sample(g),sample(ww)

# Surface details use dedicated trim-sheet islands in the mantle atlas.
class Detail:
    def __init__(self,name):
        self.name=name;self.v=[];self.w=[];self.faces=[];self.uv=[]
    def more(self,pos,weights):
        base=len(self.v);self.v.extend(pos);self.w.extend(weights);return base
    def face(self,key,indices,xy):
        u,v,w,h=clip(key)
        self.faces.append(tuple(indices))
        self.uv.extend((u+w*x,v-h*y) for x,y in xy)
    def strip(self,key,g,w,ring=True,endless=False,closed=False):
        r,n,_=g.shape
        st=self.more(g.reshape(-1,3),np.asarray(w).reshape(-1,len(groupnames)))
        for j in range(r if endless else r-1):
            a=st+j*n;b=st+((j+1)%r)*n
            for i in range(n if ring else n-1):
                h=(i+1)%n
                v0=i/(n if ring else n-1);v1=(i+1)/(n if ring else n-1)
                u0=j/(r if endless else r-1);u1=(j+1)/(r if endless else r-1)
                self.face(key,[a+i,a+h,b+h,b+i],[(u0,v0),(u0,v1),(u1,v1),(u1,v0)])
        if closed and not endless:
            coords=[(.5+.47*cos(k*2*pi/n),.5+.47*sin(k*2*pi/n)) for k in range(n)]
            self.face(key,range(st+n-1,st-1,-1),coords[::-1])
            self.face(key,range(st+(r-1)*n,st+r*n),coords)
    def tube(self,key,path,rad,w,seg=6,cycle=False,seal=True):
        p=np.asarray(path,float)
        tan=(np.roll(p,-1,0)-np.roll(p,1,0)) if cycle else np.gradient(p,axis=0)
        normals=[];prev=None
        for direction in tan:
            d=Vector(direction).normalized()
            if d.length<.1:d=Vector((0,0,1))
            b=d.orthogonal().normalized() if prev is None else (prev-d*d.dot(prev)).normalized()
            if b.length<.1:b=d.orthogonal().normalized()
            normals.append(tuple(b));prev=b
        normals=np.array(normals)
        ortho=np.cross(unit(tan),normals)
        angles=np.arange(seg)*2*pi/seg
        offsets=normals[:,None]*np.cos(angles)[None,:,None]+ortho[:,None]*np.sin(angles)[None,:,None]
        q=p[:,None]+offsets*np.broadcast_to(rad,(len(p),))[:,None,None]
        W=np.broadcast_to(w,(len(p),len(groupnames)))
        self.strip(key,q,np.repeat(W[:,None],seg,axis=1),True,cycle,seal)
    def bead(self,key,p,rad,w,n=10,r=7):
        a=np.arange(n)*2*pi/n
        z=np.linspace(-1.486,1.486,r)
        yz=np.cos(z[:,None]);g=np.stack([yz*np.cos(a),yz*np.sin(a),np.broadcast_to(np.sin(z[:,None]),(r,n))],-1)
        self.strip(key,p+g*np.asarray(rad),np.broadcast_to(w,(r,n,len(groupnames))),closed=True)
    def ring(self,key,p,r,small,w,axis='XZ',segments=18):
        a=np.arange(segments)*2*pi/segments
        path=np.stack([np.cos(a)*r,np.zeros_like(a),np.sin(a)*r],-1)
        if axis=='YZ':path=path[:,[1,0,2]]
        if axis=='XY':path=path[:,[0,2,1]]
        self.tube(key,p+path,small,w,7,True)
    def finish(self):
        obj=make(self.name,np.array(self.v).tolist(),self.faces,mats[groups[2]],deco)
        obj.data.uv_layers.new(name='Atlas').data.foreach_set('uv',np.asarray(self.uv,np.float32).ravel())
        W=np.maximum(0.,np.array(self.w))
        np.put_along_axis(W,np.argsort(W,axis=1)[:,:-4],0,axis=1)
        bind(obj,W/np.maximum(.0001,W.sum(axis=1,keepdims=True)))
        return obj
# Uniform arc-length sampling on a closed support path all the way around the neck.
rosary=Detail('Devotional | closed jet rosary and reliquary')
N=384
angles=np.arange(N)*2*pi/N
phi=np.minimum(angles,2*pi-angles)
z=(1.485+.1465*(1.-np.exp(-1.75*phi))+.002*np.sin(angles*2.))*S
R=[];W=[]
for a,h in zip(angles,z):
    radius,ww=probe(a,h)
    # A finite-radius rolling bead must also clear neighbouring folds above and below the centre contact.
    rr=max(probe(a,h+dz)[0]+math.sqrt(max(0,.0058**2-dz**2)) for dz in [-.0055,-.003,0,.003,.0055])
    R.append(rr+.0007);W.append(ww)
R=np.asarray(R);W=np.asarray(W)
for _ in range(6):
    R=np.maximum(R,.30*np.roll(R,1)+.40*R+.30*np.roll(R,-1))
    W=(np.roll(W,-1,0)+2*W+np.roll(W,1,0))*.25
path=np.stack([R*np.sin(angles),.04*S-R*np.cos(angles),z],axis=1)
path=np.vstack([path,path[:1]]);W=np.vstack([W,W[:1]])
length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
rosaryLength=float(length[-1])
def arc(x,arr):return np.array([np.interp(x,length,y) for y in arr.T]).T
num=int(round(length[-1]/.0102))
d=np.arange(num)*length[-1]/num
pts=arc(d,path);weights0=arc(d,W)
# The full cord visits every bead centre, and the closing segment shares the first ring of vertices.
rosary.tube('Bark',pts,.0017,weights0,7,True)
for i,(pt,w) in enumerate(zip(pts,weights0)):
    r=.00515 if i%6!=0 else .00535
    rosary.bead('Jet' if i%6 else 'Filigree',pt,r,w,10,7)
    if i%6==0:
        for k in (-1,1):
            j=(i+k)%num
            rosary.bead('Filigree',pt*.5+pts[j]*.5,.00195,(w+weights0[j])*.5,7,5)
# Interlocking bail through front bead and the flared cross crown.
ball=pts[0];w=weights0[0]
bail=Vector((0,-.54,-1.)).normalized()
perp=Vector((0,-bail.z,bail.y))
for i,axis in enumerate([Vector((1,0,0)),perp,Vector((1,0,0))]):
    c=Vector(ball)+bail*(.0070+i*.0075)
    hoop=[tuple(c+bail*(.00515*cos(q))+axis*(.00515*sin(q))) for q in np.arange(24)*2*pi/24]
    rosary.tube('Filigree',hoop,.00119,w,7,True)
top=ball+np.array(bail)*.026
# Fit the pendant along the local chest slope, not a floating world-space line.
lean=max([0.]+[(top[1]-(.04*S-probe(0.,top[2]-dz)[0]-.0046))/dz for dz in np.linspace(.009,.071,28)])
def pend(x,y,drop):
    return top+np.array([x,y-lean*drop,-drop])
outline=[(-3,0),(3,0),(4,5),(2.5,8),(2.5,18),(5,21),(14,21),(18,18),(22,21),(22,27),(18,30),(14,27),(5,27),(2.6,30),(2.6,59),(5,64),(4,69),(0,72),(-4,69),(-5,64),(-2.6,59),(-2.6,30),(-5,27),(-14,27),(-18,30),(-22,27),(-22,21),(-18,18),(-14,21),(-5,21),(-2.5,18),(-2.5,8),(-4,5)]
def cross():
    index=len(rosary.v);loop=len(outline)
    # Side walls and two bevel bands. World X and negative Z are clockwise from the front.
    for dep,s in [(.0025,.963),(.0016,1.),(-.0015,1.),(-.0026,.957)]:
        pp=[pend(x*s*.001,dep,(24+(z-24)*s)*.001) for x,z in outline]
        rosary.more(pp,[w]*loop)
    u=[(.5+x/48,z/74+.005) for x,z in outline]
    rosary.face('Gilt',range(index,index+loop),u)
    rosary.face('Gilt',range(index+4*loop-1,index+3*loop-1,-1),u[::-1])
    for j in range(3):
        for i in range(loop):
            a=index+j*loop+i;b=index+j*loop+(i+1)%loop
            rosary.face('Gilt',(a,a+loop,b+loop,b),[(i/loop,j/3),(i/loop,(j+1)/3),((i+1)/loop,(j+1)/3),((i+1)/loop,j/3)])
    for x,d in [(0,.006),(.017,.024),(-.017,.024),(0,.064),(0,.024)]:
        rosary.bead('Filigree',pend(x,-.00255,d),.00315 if d==.024 and not x else .00195,w)
    for line in [[(0,.005),(0,.066)],[(-.019,.024),(.019,.024)]]:
        rosary.tube('Filigree',[pend(x,-.0025,y) for x,y in line],.00091,w,7)
    rosary.bead('Jet',pend(0,-.00455,.024),.00247,w)
    rosary.ring('Filigree',pend(0,-.0039,.024),.0048,.00068,w)
cross()
rosary.finish()

# The rear embroidery follows the V-shaped veil. Stems, stitch bundles and petal contours
# are sampled on the working surface, with matching interpolation of the skin channels.
def path_on(detail,surface,samples,slot,width,delta=(0,0,0),n=5,cycle=False):
    x,w=zip(*(attach(surface,t,u) for t,u in samples))
    p=np.array(x)+np.array(delta)*S
    detail.tube(slot,p,width*S,w,n,cycle)
hem=Detail('Turned edge | gilt welts and woven ties')
for key in ['Neck','Brow','Sash','Yoke','CuffL','CuffR']:
    count=D[key].shape[1]
    for t,rad in [(1.,.00163),(.925,.00072)]:
        path_on(hem,key,[(t,i/count) for i in range(count)],'Braid' if key not in ('Neck','Brow') else 'Iris',rad,n=5,cycle=True)
for key in ['Veil','Cape']:
    r,n=D[key].shape[:2]
    for u in [0.,1.]:
        path_on(hem,key,[(t,u) for t in np.linspace(.066 if key=='Veil' else .42,1.,r)],'Braid',.0022)
        path_on(hem,key,[(t,.012+u*.976) for t in np.linspace(.093 if key=='Veil' else .43,1.,r)],'Braid',.00084)
    path_on(hem,key,[(1,i/(n-1)) for i in range(n)],'Braid',.0023)
for j in [0,1,2]:
    pairs=[(.54+.09*math.sin(2*pi*i/176*23+j*2*pi/3)+.045*math.sin(2*pi*i/176*2),i/176) for i in range(176)]
    p,w=zip(*(attach('Sash',t,u) for t,u in pairs));g=np.array(p)
    ang=np.arange(176)*2*pi/176-pi
    off=.004+.0019*np.cos(ang*23+j*2*pi/3)
    g[:,0]+=np.sin(ang)*off;g[:,1]-=np.cos(ang)*off
    hem.tube('Bark' if j!=1 else 'Braid',g,.00328,w,7,True)
# Ends of the waist braid are tied through a pair of brass eyelets, not cut off in mid-air.
anchor,aw=attach('Sash',.54,.587)
anchor=anchor+np.array([.002,-.004,0])
hem.ring('Filigree',anchor,.0095,.00182,aw)
for start in [-1,1]:
    q=np.linspace(0,1,29)
    phi=2*pi*q
    loop=anchor+np.stack([start*.0143*(1.-np.cos(phi)),.003*np.cos(2*phi)-.011,.011*np.sin(phi)-.004*q],1)
    hem.tube('Bark',loop,.0031,aw)
    hem.tube('Braid',loop+np.array([0,-.0024,.0005]),.00105,aw,5)
    end=[];ws=[]
    for q in np.linspace(0.,1.,38):
        t=q*(.235+.04*start)
        pt,ww=attach('Surcoat',t,.587+start*.019*np.sin(q*2.55)+.004*q)
        pos=pt+[.013,-.028,.001]
        f0=min(1,q/.27)
        end.append((1.-f0)*(anchor+[0,-.009,-.061*q])+f0*pos);ws.append(aw*(1.-f0)+ww*f0)
    hem.tube('Bark',end,.0024,ws,6)
    hem.bead('Gilt',end[-1],[.0042,.0042,.008],ws[-1],8,6)
hem.finish()
floral=Detail('Orphrey | goldwork iris and pendants')
def bezier(points,n=17):
    a,b,c,d=map(np.array,points)
    u=np.linspace(0.,1.,n)[:,None]
    return (1-u)**3*a+3*(1-u)**2*u*b+3*(1-u)*u**2*c+u**3*d
def yarn(pts,slot='Braid',gauge=.0016,relief=.002):
    path_on(floral,'Veil',[(v,.5+u) for u,v in pts],slot,gauge,(0,relief,0),n=5)
# A spade-shaped leaf or iris petal with satin-stitch veins and a darker selvedge.
def leaf(left,right,petal):
    a=bezier(left,25);b=bezier(right,25)
    # A filled appliqué lies under the gold couching; the stitch bundles no longer
    # bridge an empty outline when viewed at grazing angles.
    fill=[];skin=[]
    for row in range(1,24):
        pts=[];ws=[]
        for q in np.linspace(.025,.975,5):
            xx,yy=(1-q)*a[row]+q*b[row]
            at,pw=attach('Veil',yy,.50+xx)
            pts.append(at+[0,.00155+.0003*sin(q*pi),0]);ws.append(pw)
        fill.append(pts);skin.append(ws)
    floral.strip('Braid' if petal else 'Stem',np.array(fill),np.array(skin),False)
    for amount in np.linspace(0.,1.,6):
        c=(1-amount)*a+amount*b
        outer=amount<.01 or amount>.99
        yarn(c,'Filigree' if outer else ('Braid' if petal else 'Stem'),.00107 if outer else .00156,.0020+(.001 if not outer else 0))
    for j in range(3,23,3):
        yarn(np.linspace(a[j],b[j-1],5),'Braid' if petal else 'Stem',.0006,.004)
yarn(bezier([(0,.765),(-.003,.697),(.004,.601),(0,.524)]),'Stem',.0032)
yarn(bezier([(.003,.765),(0,.697),(.007,.601),(.003,.524)]),'Braid',.00091,.004)
for s in [-1,1]:
    leaf([(0,.733),(s*.021,.67),(s*.054,.693),(s*.069,.599)],[(0,.733),(s*.02,.633),(s*.043,.66),(s*.069,.599)],False)
    leaf([(0,.674),(s*.008,.62),(s*.012,.596),(s*.026,.572)],[(0,.674),(s*.022,.635),(s*.021,.608),(s*.026,.572)],False)
    leaf([(0,.558),(s*.01,.509),(s*.044,.535),(s*.057,.589)],[(0,.558),(s*.041,.483),(s*.071,.545),(s*.057,.589)],True)
    leaf([(0,.538),(s*.009,.5),(s*.003,.484),(s*.027,.461)],[(0,.538),(s*.039,.499),(s*.02,.472),(s*.027,.461)],True)
leaf([(0,.535),(-.018,.501),(-.014,.47),(0,.43)],[(0,.535),(.018,.501),(.014,.47),(0,.43)],True)
for u in np.linspace(.066,.934,11):
    p,w=attach('Veil',1,u)
    floral.ring('Gilt',p+[0,0,-.003],.004,.00098,w)
    h=p+[0,.001,-.011]
    floral.tube('Bark',[p,h],.00095,w,6)
    psi=np.arange(12)*2*pi/12
    shape=[(0,.0019),(.0021,.0034),(.008,.004),(.013,.0063),(.0148,.0074),(.016,.0072),(.0162,.0058)]
    g=np.array([[h+[rr*sin(q),rr*cos(q),-drop] for q in psi] for drop,rr in shape])
    floral.strip('Gilt',g,np.broadcast_to(w,(len(shape),12,len(w))))
    floral.ring('Filigree',h+[0,0,-.014],.007,.00079,w,'XY',12)
    floral.bead('Gilt',h+[0,0,-.017],.0022,w,7,4)
floral.finish()
# Brass clasp mounted on the right front welt; form two whorls of uneven curled petals.
pin=Detail('Temple iris | brass clasp')
center,hw=attach('Veil',.165,.0)
center+=np.array([-.002,-.004,.0])
pin.bead('Gilt',center,[.023,.008,.022],hw,14,8)
for off in [.015,.02]:
    pin.ring('Filigree',center+[0,-.004,0],off,.00112,hw,segments=28)
for j in range(5):
    v=j*2*pi/5
    pin.ring('Gilt',center+[.017*sin(v),-.005,.017*cos(v)],.0076,.00115,hw)
flower=center+np.array([-.023,-.009,.002])
pin.tube('Gilt',[center,flower],.004,hw,8)
for i in range(8):
    phi=.34+i*2.39996323
    outer=i<4
    axis=np.array([sin(phi),0,cos(phi)])
    lat=np.array([cos(phi),0,-sin(phi)])
    g=[]
    for j,t0 in enumerate(np.linspace(0,1,13)):
        row=[]
        for k,h in enumerate(np.linspace(-1,1,7)):
            q=flower+(1.-.15*abs(h)**2)*axis*t0*(.052 if outer else .036)
            q+=lat*h*(.001+.015*sin(t0*2.88)**.86)*(.9+.12*sin(12*t0+i))
            q+=np.array([0.,-.006-.011*sin(pi*t0)+.006*h*h+.003*sin(9*h+i)*t0**3-(0 if outer else .009),-.016*t0**3 if outer else 0])
            row.append(q)
        g.append(row)
    pin.strip('Iris',np.array(g),np.broadcast_to(hw,(13,7,len(hw))),False)
    pin.tube('Braid',np.array(g)[:8,3]-[0,.0009,0],np.linspace(.002,.00039,8),hw,5)
for i in [-1,0,1]:
    stem=bezier([center,center+[0,0,.034],center+[-.011,-.002,.043],center+[.037*i,-.005,.056+.017*i]],12)
    pin.tube('Stem',stem,np.linspace(.0047,.00035,12),hw,6)
pin.bead('Filigree',flower+[0,-.019,0],.0085,hw,11,7)
pin.finish()
# Tattered hem: branching roots, stray warp ends and sparse moss hang from existing edge vertices.
rag=Detail('Edge | broken warp and trailing waterweed')
for key,count in [('Gown',158),('Surcoat',174),('SleeveL',64),('SleeveR',64),('Cape',49)]:
    for item in range(count):
        u=rng.random();p,w=attach(key,1.,u)
        if key.startswith('Sleeve') and p[2]>.939:continue
        deep=key in ['Gown','Surcoat']
        length=min(max(0,p[2]-.004),rng.uniform(.012,.066)+rng.random()**3*(.238 if deep else .155))
        if length<.006:continue
        theta,offset=rng.uniform(0,pi*2),rng.uniform(.006,.031)
        long=length>.066
        ray=[]
        for k in np.linspace(0,1,10 if long else 5):
            dx=(.004*sin(theta+11*k)+offset*sin(k*2))*k
            dy=.005*sin(9*k+theta)*k
            ray.append(p+[dx,dy,-length*k])
        rag.tube('Hemp' if deep or long else 'Braid',ray,np.linspace(.00155 if long else .00086,.00021,len(ray)),w,4)
        if item%4==0 and long:
            strip=np.asarray(ray);width=np.linspace(rng.uniform(.002,.009),.00034,len(ray));total=len(ray)
            crossv=np.stack([np.sin(np.linspace(.3,3,total)+theta),np.cos(np.linspace(.3,3,total)+theta),np.zeros(total)],axis=1)*width[:,None]
            rag.strip('Hemp',np.stack([strip-crossv,strip,strip+crossv],1),np.broadcast_to(w,(total,3,len(w))),False)
        if not long:continue
        for idx in [3,6]:
            sg=rng.choice((-1,1))
            end=ray[idx]+[.018*sg,.006,-.034]
            rag.tube('Hemp',bezier([ray[idx],ray[idx]+[.012*sg,0,-.01],end+[0,0,.015],end],6),np.linspace(.0008,.0002,6),w,4)
            if deep and rng.random()<.46:
                rag.bead('Stem',ray[idx],[.0036,.0013,.0055],w,6,4)
rag.finish()

# Non-render proxies stay isolated and carry explicit per-vertex maps for the next stage.
active(arm)
for obj in proxies.objects:obj.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(E/'DN_PhysicsCages_R3.fbx'),use_selection=True,object_types={'MESH','ARMATURE'},add_leaf_bones=False,bake_anim=False,use_mesh_modifiers=False,apply_unit_scale=True,mesh_smooth_type='FACE')
series={}
for ob in proxies.objects:
    pins=ob.vertex_groups['ClothPin'];free=ob.vertex_groups['MaxDistanceNormalized']
    series[ob.name]=dict(render=ob['piece'],vertices=[list(v.co) for v in ob.data.vertices],
      pin=[sum(w.weight for w in v.groups if w.group==pins.index) for v in ob.data.vertices],
      free=[sum(w.weight for w in v.groups if w.group==free.index) for v in ob.data.vertices],
      faces=[list(face.vertices) for face in ob.data.polygons])
(E/'DN_CageMaps_R3.json').write_text(json.dumps(dict(units='m',frame='Blender Z up; match by part and position after FBX import',
     masks='normalized weights, no MaxDistance in cm yet',cages=series),separators=(',',':')))

proxies.hide_render=True;proxies.hide_viewport=True
active(arm)
arm['Wetness']=1.0
arm.id_properties_ui('Wetness').update(min=0.,max=1.,soft_min=0.,soft_max=1.,description='Dry to water-stained fabric')
sc['description']='R3 | Original Meshy body with reversible underlayer; armature Wetness (0-1) for paired textures. Fitting rig only.'
sc.unit_settings.system='METRIC'
for win in bpy.context.window_manager.windows:
    for area in win.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.shading.type='SOLID';view.shading.color_type='TEXTURE'
            view.region_3d.view_location=(0,0,.96);view.region_3d.view_distance=3.15
            view.region_3d.view_rotation=Vector((0,1,0)).to_track_quat('-Z','Y')
            view.region_3d.view_perspective='ORTHO'
def wet_driver(socket):
    curve=socket.driver_add('default_value');driver=curve.driver;driver.type='AVERAGE'
    prop=driver.variables.new();prop.name='wet';prop.type='SINGLE_PROP';prop.targets[0].id=arm
    prop.targets[0].data_path='["Wetness"]'
glbSockets=[]
for k,mat in mats.items():
    nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
    existing={node.label:node for node in nt.nodes if node.type=='TEX_IMAGE'}
    fabric=loadmap(nt,k,'Fabric',-1310,-740)
    fabric.image.alpha_mode='CHANNEL_PACKED'
    sep=nt.nodes.new('ShaderNodeSeparateColor');sep.location=(-785,-740)
    nt.links.new(fabric.outputs[0],sep.inputs[0])
    nt.links.new(sep.outputs[2],bs.inputs['Sheen Weight'])
    for item,drytag,y in [('Base Color','DryBaseColor',400),('Roughness','DryRoughness',-320)]:
        socket=bs.inputs[item]
        wet=socket.links[0].from_socket;glbSockets.append((nt,socket,wet))
        dry=loadmap(nt,k,drytag,-1320,y)
        mx=nt.nodes.new('ShaderNodeMixRGB');mx.location=(-270,y);mx.label='Dry / damp | '+item
        nt.links.new(dry.outputs[0],mx.inputs[1]);nt.links.new(wet,mx.inputs[2]);nt.links.new(mx.outputs[0],socket)
        wet_driver(mx.inputs[0])
    nt.nodes.active=existing['BaseColor']
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(A/'DrownedNun_Dress_R3.blend'),compress=True)
# Bake the GLB subset to three cloth primitives. All individual components stay editable in .blend.
for nt,socket,src in glbSockets:nt.links.new(src,socket)
for mat in mats.values():
    nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
    for li in list(bs.inputs['Sheen Weight'].links):nt.links.remove(li)
    bs.inputs['Sheen Weight'].default_value=0.
objects=[]
for k,mat in mats.items():
    obs=[ob for ob in [*cloth.objects,*deco.objects] if ob.data.materials[0]==mat]
    active(obs[0])
    for ob in obs:ob.select_set(True)
    if len(obs)>1:bpy.ops.object.join()
    obj=obs[0];obj.name='DN3_'+k
    # Export a deterministic tangent basis even on the inlaid pendant caps.
    import bmesh
    bm=bmesh.new();bm.from_mesh(obj.data)
    flat=[f for f in bm.faces if len(f.verts)>4]
    for ngon in flat:ngon.smooth=False
    if flat:bmesh.ops.triangulate(bm,faces=flat,ngon_method='BEAUTY')
    bm.to_mesh(obj.data);bm.free();obj.data.update()
    objects.append(obj)
for full in (True,False):
    active(arm)
    for ob in objects:ob.select_set(True)
    if full:body.select_set(True)
    name='DrownedNun_Fitted_R3' if full else 'DrownedNun_DressOnly_R3'
    bpy.ops.export_scene.gltf(filepath=str(E/(name+'.glb')),export_format='GLB',use_selection=True,export_apply=True,export_skins=True,export_animations=False,export_tangents=True,export_yup=True)
facts=dict(units='metres',beads=num,cord_m=round(rosaryLength,5),bail='3 interlocking rings; shared centre bead anchor',
           mesh_triangles={ob.name:sum(len(x.vertices)-2 for x in ob.data.polygons) for ob in objects},
           layers=[x['name'] for x in read['parts']],groups=groups)
(A/'construction.json').write_text(json.dumps(facts,indent=2))
print('Packaged',facts,flush=True)
