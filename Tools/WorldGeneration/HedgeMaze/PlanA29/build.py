"""UE cm. Each cluster has a buried base, connected stems and a single opaque material slot."""
import bpy,json,math,random,os
from math import sin,cos,pi,tau
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=base/"PlanA29"
fbx=src/"Meshes";fbx.mkdir(exist_ok=True,parents=True)
source=json.loads((base/"PlanA22/contours.json").read_text())
scans=source['leaves']
W,H=source['size']
names=['tuft','sedge','sorrel','dock','bracken','swordfern','oat','bloom']
profile=[]
for leaf in scans:
    x,y=leaf['center']
    radius=min(math.hypot(p[0]-x,p[1]-y) for p in leaf["edge"])
    profile.append((x,y,.89*radius))
V=Vector
Z=V((0,0,1))
def d(a):return V((cos(a),sin(a),0.))
def basis(p):return V((p.x*.01,-p.y*.01,p.z*.01))
def start():
    global pos,faces,attrs
    pos=[];faces=[];attrs=[]
def vert(p,u,v,kind,light,tone,idx):
    x,y,r=profile[idx%len(scans)]
    attrs.append((((x+r*u*.62)/W,1.-(y-r*v*.97)/H),(kind+.15,1.-tone),(light,1.-max(0.,min(1.,p.z/68.)))))
    pos.append(basis(p))
    return len(pos)-1
def stitch(p,q):
    for k in range(len(p)-1):faces.extend(((p[k],p[k+1],q[k]),(p[k+1],q[k+1],q[k])))
def blade(root,heading,length,width,rise,droop,bow,kind,tone,idx,segments,mode="grass",tilt=0.,base_light=.29):
    # Heading in the bed plane. Rise/droop set the arch independently of the leaf's width.
    U=d(heading);A=d(heading+pi*.5)
    prev=None
    broad=mode in ("dock","round","petal")
    for k in range(segments+1):
        t=k/segments
        center=root+U*(length*t*(.55+.45*t))+A*(bow*t*t)+Z*(rise*t-droop*t*t)
        if mode=='stem':hw=width*(1.-.32*t)
        elif mode=='fern':hw=width*(.035+.98*max(0.,sin(pi*t))**.76)*(1.22-.45*t)
        elif mode=='round':hw=width*(.06+.94*sin(pi*t)**.79)*(.59+.94*t)
        elif mode=='dock':hw=width*(.04+.96*sin(pi*t)**.81)*(1.+.11*cos(14.*t+idx))
        elif mode=='petal':hw=width*(.085+.92*sin(pi*t)**.6)
        else:hw=width*(1.-t**1.6)*(.84+.23*t)+.015
        row=[]
        for side in ((-1,0,1) if broad and lod==0 else (-1,1)):
            fold=hw*(.23*abs(side)+side*(tilt+.27*sin(3.7*t+idx)))
            loc=center+A*(side*hw)+Z*fold
            light=base_light+(.98-base_light)*min(1.,t*1.4)+.038*side
            row.append(vert(loc,side*min(1.,hw/max(.01,width)),2*t-1,kind,light,tone,idx))
        if prev is not None:stitch(prev,row)
        prev=row
def stem(p,q,w,tone,idx):
    v=q-p
    h=math.atan2(v.y,v.x)
    # Two crossed strips so even a dry seedhead has a continuous stalk.
    for a in ([h,h+pi/2] if lod==0 else [h]):
        side=d(a)*w
        stitch([vert(p-side,-.04,-.6,6,.56,tone,idx),vert(p+side,.04,-.6,6,.56,tone,idx)],
               [vert(q-side*.63,-.04,.6,6,.81,tone,idx),vert(q+side*.63,.04,.6,6,.81,tone,idx)])
def plant(typ,tier,rng):
    global lod
    lod=tier
    r=random.Random(rng)
    def toss(m):return r.uniform(-m,m)
    def basepoint(m):
        return d(r.random()*tau)*(m*math.sqrt(r.random()))+V((0,0,-4.7))
    # Stable plant positions: random choices are independent of mesh resolution.
    if typ in ("tuft","sedge","oat","bloom","sorrel"):
        tall=typ=="sedge"
        clusters=8 if typ in ("tuft","sedge") else 5
        for k in range(clusters):
            rr=random.Random(rng+k*937)
            root=basepoint(22 if tall else 20)
            form=r.uniform(.74,1.20)
            lean=r.uniform(-2.,2.)
            for j in range([24,15,9][tier] if typ in ("tuft","sedge") else [12,8,5][tier]):
                a=j*2.4+rr.uniform(-.46,.46)
                b=rr.random()
                h=(40. if tall else 25. if typ=="tuft" else 18.)*form*(1.-b*.5)+6.
                w=(.62 if tall else .57)*rr.uniform(.63,1.38)*[1.,1.26,1.61][tier]
                blade(root+d(a)*rr.uniform(0,4),a,(7.+b*20)*form,w,h*1.29,h*(.20+.74*b),
                      lean+rr.uniform(-3.,3.),0 if rr.random()>.082 else 4,rr.random(),j+k,[4,3,2][tier])
    # Low runners break up the ring of bare earth between tall clumps. Each
    # leaf is attached to an actual stem and sits below the main tuft.
    if typ in ("tuft","sorrel","dock","sedge","swordfern"):
        for trail in range(2 if typ=="sorrel" else 3):
            rr=random.Random(rng+221*trail+924)
            a=rr.random()*tau
            last=d(a)*rr.uniform(3.,7.)-Z*4.
            for j in range(4):
                a+=rr.uniform(-.44,.44)
                p=last+d(a)*rr.uniform(4.,6.5)
                p.z=rr.uniform(1.,2.6)
                stem(last,p,.18,.17,j)
                last=p
                for sgn in (-1,1):
                    ang=a+sgn*rr.uniform(.75,1.56)
                    size=rr.uniform(.78,1.16)
                    if tier==2 and sgn<0:continue
                    blade(p,ang,9.3*size,3.4*size,12*size,7.4*size,.9*sgn,1,.36,j+trail,[4,3,2][tier],"round",sgn*.21,.44)
    if typ in ("sorrel","dock"):
        for k in range([16,12,8][tier] if typ=="sorrel" else [6,5,4][tier]):
            root=basepoint(26 if typ=="sorrel" else 19)
            if typ=="sorrel":
                a=r.random()*tau
                p=root+Z*r.uniform(13.,24.)+d(a)*r.uniform(2.,6.)
                stem(root,p,.096,.3,k)
                scale=r.uniform(.78,1.25)
                for j in range(3):
                    h=a+j*tau/3+toss(.21)
                    blade(p,h,6.1*scale,2.7*scale,3.8,2.8,toss(.6),1,r.uniform(.15,.73),j+3*k,[5,4,3][tier],"round",toss(.26),.59)
            else:
                for j in range([10,8,6][tier]):
                    rr=random.Random(rng+k*97+j*503)
                    a=j*2.4+rr.uniform(-.7,.7);h=rr.uniform(21,53)
                    blade(root,a,rr.uniform(10,24),rr.uniform(3.,5.),h*1.38,h*.60,rr.uniform(-4,4),2,rr.uniform(.17,.93),k+j,[8,5,4][tier],"dock",rr.uniform(-.27,.27))
    if typ in ("bracken","swordfern"):
        fine=typ=="bracken"
        root=V((0,0,-5.))
        for j in range([9,8,6][tier]):
            rr=random.Random(rng+117*j)
            a=j*2.39996+rr.uniform(-.42,.42)
            span=rr.uniform(29.,43.) if fine else rr.uniform(21.,37.)
            h=rr.uniform(32.,55.) if fine else rr.uniform(30.,48.)
            reach=rr.uniform(1.1,2.5)
            def rachis(t):
                return root+d(a)*(reach+span*t*(.29+.71*t))+Z*(h*t*(2.17-1.29*t))
            steps=[15,11,8][tier]
            for i in range(steps):
                stem(rachis(i/steps),rachis((i+1)/steps),.20-.12*i/steps,.24,j)
                if i<steps*.12:continue
                for side in (-1,1):
                    t=(i+(.17 if side<0 else .48))/steps
                    L=(15. if fine else 10.7)*(.1+.97*sin(pi*t)**.73)*(1.27-.76*t)*rr.uniform(.83,1.12)
                    ang=a+side*(1.13-.33*t+rr.uniform(-.07,.07))
                    blade(rachis(t),ang,L,(1.06 if fine else 1.32)*[1.,1.2,1.53][tier],L*.72,L*.62,.44*side,3,.13+.66*t,j+i,[4,3,2][tier],"fern",side*.21,.55)
            blade(rachis(.94),a,span*.175,.91,1.,3.,.18,3,.62,j,3,"fern",0.,.72)
    if typ in ("bloom","oat"):
        for k in range([8,6,4][tier]):
            r=random.Random(rng+733*k)
            p=basepoint(18.)
            a=r.random()*tau
            h=r.uniform(34.,56.) if typ=="bloom" else r.uniform(42.,71.)
            tip=p+Z*h+d(a)*r.uniform(6.,14.)
            mid=p.lerp(tip,.56)-d(a)*3.
            stem(p,mid,.155,.38,k);stem(mid,tip,.126,.53,k)
            for j in range(3):
                blade(p.lerp(mid,j*.3),a+j*2.1,11.,.87,h*.48,h*.31,toss(2.),0,.54,k,3)
            if typ=="oat":
                for j in range(8):
                    q=tip+d(a)*j*.32+Z*(j*.88)
                    if j:stem(q-d(a)*.32-Z*.88,q,.098,.46,j)
                    blade(q,a+j*2.4,1.55,.35,3.7,1.3,.05,4,.67,j,[3,2,2][tier],"fern",0.,.71)
            else:
                for j in range(4):
                    q=tip+d(j*2.4)*r.uniform(.8,2.7)+Z*r.uniform(.3,2.5)
                    stem(tip,q,.075,.57,j)
                    for b in range(5 if tier==0 else 3):
                        blade(q,a+b*tau/(5 if tier==0 else 3),1.15,.54,.94,.38,0.,5,.35,j,2,"petal",0.,.82)

manifest={}
def surface(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    vs=[];polys=[]
    for obj in bpy.context.scene.objects:
        if obj.type!="MESH":continue
        start=len(vs)
        vs.extend(obj.matrix_world@v.co for v in obj.data.vertices)
        polys.extend([start+j for j in p.vertices] for p in obj.data.polygons)
    return BVHTree.FromPolygons(vs,polys)
ground=surface(base/"MeshesV18/SM_HM_CampTerrain_Trimmed.fbx")
road=surface(base/"MeshesV6/SM_HM_V6_FlagstonePaving.fbx")
bpy.ops.wm.read_factory_settings(use_empty=True)
def support(x,y):
    z=[]
    for s in (road,ground):
        p=s.ray_cast(Vector((x*.01,-y*.01,3)),Vector((0,0,-1)),8.)[0]
        if p is not None:z.append(p.z*100)
    return max(z) if z else None
def export(stem,tier):
    name=stem+('_L'+str(tier) if tier else '')
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(pos,[],faces)
    mesh.polygons.foreach_set("use_smooth",[True]*len(faces))
    for k,label in enumerate(('LeafUV','Species','Tip')):
        chan=mesh.uv_layers.new(name=label)
        for l in mesh.loops:chan.data[l.index].uv=attrs[l.vertex_index][k]
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.materials.append(bpy.data.materials.get("Undergrowth") or bpy.data.materials.new("Undergrowth"))
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(fbx/(name+'.fbx')),use_selection=True,object_types={"MESH"},mesh_smooth_type="FACE",
        use_tspace=True,add_leaf_bones=False,bake_anim=False,axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_ALL")
    if tier:
        bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(mesh)
    print("HM29",name,len(faces),flush=True)
    return name+'.fbx'
def make(k,label,scatter):
    item=dict(name="SM_HM_A29_"+label,lods=[],tris=[])
    for tier in range(3):
        start()
        scatter(tier)
        item["lods"].append(export(item["name"],tier))
        item["tris"].append(len(faces))
    manifest[k]=item
manifest={}
for j,t in enumerate(names):
    make("herb_"+t,t.capitalize(),lambda level:plant(t,level,291011+j*1931))
groups={}
for xx in (2620,3540):
    for sign in (-1,1):
        label="Plot"+str(xx)+("L" if sign<0 else "R")
        r=random.Random(label+"HM29")
        spots=[]
        for layer in (0,1):
            step=43 if layer==0 else 82
            for i in range(round(436/step)):
                for j in range(round(340/step)):
                    x=xx-218+(i+r.uniform(.16,.84))*step
                    y=sign*(279+(j+r.uniform(.16,.84))*step)
                    margin=min(228-abs(x-xx),abs(y)-265,630-abs(y))
                    if margin<21 or (layer and margin<40):continue
                    if math.hypot(x-xx,abs(y)-455)<(76 if layer else 57) and ((xx==2620)==(sign>0)):continue
                    if ((xx==2620)==(sign<0)) and abs(x-xx)<113 and abs(abs(y)-565)<(67 if layer else 42):continue
                    if r.random()>(.85 if not layer else .63):continue
                    z=support(x,y)
                    if z is None:continue
                    kind=r.choice(names[:3]) if not layer else r.choice(names[3:])
                    spots.append((kind,x,y,z-1.45,min(r.uniform(.77,1.08),margin/(50 if layer else 36)),r.random()*tau,r.randrange(1000000)))
        groups[label]=spots
        def fixed(level):
            for typ,x,y,z,s,a,seed in spots:
                k0=len(pos)
                plant(typ,level,seed)
                for ii in range(k0,len(pos)):
                    v=pos[ii]
                    pos[ii]=V((.01*x+s*(cos(a)*v.x+sin(a)*v.y),-.01*y+s*(-sin(a)*v.x+cos(a)*v.y),.01*z+s*v.z))
        make(label,label,fixed)
(src/"kit.json").write_text(json.dumps(manifest,indent=1))
(src/"beds.json").write_text(json.dumps(groups,indent=1))
bpy.ops.wm.save_as_mainfile(filepath=str(src/"Understory.blend"))
print("HM29 generated",sum(len(items) for items in groups.values()),"static clumps")
