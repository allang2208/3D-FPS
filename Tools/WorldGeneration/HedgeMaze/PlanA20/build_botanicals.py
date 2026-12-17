"""Headless Blender 5.1. Local +X grows into the existing wall. Y is along it, Z up, in cm.
UV0 samples the Quixel leaf atlas. UV1 stores bark, light exposure and age, independent of mesh sections.
"""
import bpy,json,os,math,random
from mathutils import Vector
from math import sin,cos,pi
from pathlib import Path
root=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=root/"PlanA20"
fbx=out/"Meshes"
fbx.mkdir(parents=True,exist_ok=True)
atlas=json.loads((out/"leaf_islands.json").read_text())["boxes"]
dry=json.loads((root/"PlanA19/scan.json").read_text())["Litter"]["boxes"]
bpy.ops.wm.read_factory_settings(use_empty=True)
catalog={}
def start(seed):
    global rng,xyz,st,extra,tris,count
    rng=random.Random(seed)
    xyz,st,extra,tris=[],[],[],[]
    count=0
def grid(rows,cols,fn):
    for j in range(rows+1):
        for i in range(cols+1):
            p,uv,tag=fn(i/cols,j/rows)
            k=len(xyz)
            xyz.append((.01*p.x,-.01*p.y,.01*p.z))
            st.append((uv[0],1.-uv[1]))
            extra.append((tag[0],1.-tag[1]))
            if i*j:
                a=k-cols-2
                tris.extend([(a,k-1,k),(a,k,a+1)])
def stem(curve,steps,r,age):
    frames=[]
    B=Vector((0,1,0))
    for i in range(steps+1):
        t=i/steps
        p=curve(t)
        axis=(curve(t+.002)-curve(t-.002)).normalized()
        B=(B-axis*axis.dot(B)).normalized()
        frames.append((p,B,axis.cross(B)))
    def tube(u,v):
        p,b,n=frames[round(v*steps)]
        w=r*(.09+.91*(1.-v)**.72)
        return p+(cos(u*2*pi)*b+sin(u*2*pi)*n)*w,(u,v*3.),(1.25,age)
    grid(steps,5,tube)
def blade(base,axis,length,tint,twist=0.):
    global count
    count+=1
    x0,y0,x1,y1=rng.choice(atlas)
    front=Vector((-1,twist,rng.uniform(.18,.74)))
    d=axis.normalized()
    across=front.cross(d).normalized()
    normal=d.cross(across)
    w=length*(x1-x0)/(y1-y0)*rng.uniform(.86,1.03)
    bend=rng.uniform(.105,.205)
    def shape(u,v):
        q=u-.5
        p=base+d*(v*length)+across*(q*w)
        p+=normal*length*(bend*sin(v*pi)-.195*abs(q)+.085*q*(2*v-1))
        p.z-=length*.14*v*v
        return p,(x0+u*(x1-x0),y1-v*(y1-y0)),(.15,tint)
    grid(2,2,shape)
def strand(curve,length,scale,radius):
    # Alternating phyllotaxy along a tapered woody axis, with smaller leaves at the tip.
    stem(curve,max(6,int(length/12)),radius,rng.random())
    n=max(5,int(length/(5.2*scale)))
    phase=rng.random()*6.28
    for j in range(n):
        t=(j+.45+rng.uniform(-.22,.22))/n
        p=curve(t)
        a=j*2.39996+phase
        s=(-1 if j%2 else 1)
        d=Vector((-rng.uniform(.08,.76),s*rng.uniform(.43,1.24),rng.uniform(-1.17,-.14)+cos(a)*.16))
        size=scale*rng.uniform(12.,21.)*(1.-.51*t**3)
        blade(p,d,size,.14+.50*t+rng.random()*.36,sin(a)*.93)
        if j%5==1:
            blade(p,Vector((-.65,.38*sin(a),-.95)),size*.73,rng.uniform(.25,.86),-.42*s)
def cascade(variant):
    # Spill a crown over the edge. Attached forks share a parent point instead of floating cards.
    r=rng
    for i in range(4 if variant else 6):
        y=(-116+i*38 if not variant else -49+i*31)+r.uniform(-11,11)
        length=([158,396,233,94] if variant else [104,193,132,287,156,68])[i]*r.uniform(.88,1.16)
        phi=r.uniform(0,6.28)
        wind=r.uniform(-58,-18) if variant else r.uniform(14,63)
        def vine(t):
            return Vector((7-27*(1.-math.exp(-12*t))+7*sin(t*9+phi),y+wind*t+19*sin(7*t+phi),
                           -length*t+6+6*sin(t*5+phi)))
        strand(vine,length,1.10 if variant else 1.01,1.5)
        for j in range(1+(i%2)):
            start_at=vine(r.uniform(.13,.69))
            span=r.uniform(32,70)*(-1 if j==0 else 1)
            drop=r.uniform(46,131)
            strand(lambda t:start_at+Vector((-9*sin(pi*t),span*(1-(1-t)**2),-drop*t*t-9*t)),drop+abs(span)*.5,.81,.84)
    # Groups lifted into silhouette on the top step.
    for _ in range(8):
        tuft(Vector((r.uniform(2,19),r.uniform(-125,125),-10)),r.uniform(35,63),r.uniform(-30,28),r.uniform(14,36))
def tuft(p,height,side,reach):
    phi=rng.uniform(0,2*pi)
    def branch(t):
        return p+Vector((-reach*t,side*t+4*sin(t*4+phi)-4*sin(phi),height*(t+.17*sin(pi*t))))
    stem(branch,6,1.04,.34)
    for j in range(13):
        a=phi+2.39996*j
        t=.16+.83*j/13.
        d=Vector((-.71+.38*cos(a),sin(a),.08+.7*cos(a)+.98*t))
        blade(branch(t),d,rng.uniform(11,21)*(.91+.15*t),.22+.54*t+rng.random()*.22,.6*sin(a))
def shelf(variant):
    for i in range(7 if variant else 5):
        p=Vector((6,rng.uniform(-66,64),rng.uniform(-23,18)))
        tuft(p,rng.uniform(28,74),rng.uniform(-36,40),rng.uniform(22,49))
    for i in range(3 if variant else 2):
        y=rng.uniform(-70,54)
        lean=rng.uniform(-46,57)
        drop=rng.uniform(44,135)
        strand(lambda t:Vector((5-31*t**.99 if t>=0 else 5,y+lean*t+6*sin(5*t),14-drop*t**2)),drop*1.15,.88,1.2)
def bank(variant):
    for i in range(14 if variant else 11):
        y=rng.uniform(-90,90)
        h=(1.-abs(y)/178)*rng.uniform(51,118)
        tuft(Vector((rng.uniform(-25,20),y,-16)),h,rng.uniform(-37,37),rng.uniform(19,48))
def litter():
    global count
    for yc in [-81,-15,24,96]:
        for j in range(rng.randint(6,15)):
            x0,y0,x1,y1=rng.choice(dry)
            angle=rng.uniform(-pi,pi)
            length=rng.uniform(4,13)
            along=Vector((cos(angle),sin(angle),0))*length
            across=Vector((sin(angle),-cos(angle),0))*length*(x1-x0)/(y1-y0)
            p=Vector((rng.uniform(-20,26),yc+rng.uniform(-30,30),.25+j*.06))
            bend=rng.uniform(.42,1.41)
            def dryleaf(u,v):
                return p+along*(v-.5)+across*(u-.5)+Vector((0,0,bend*(.36*abs(2*u-1)+.50*v*v))), (x0+(x1-x0)*u,y0+(y1-y0)*v),(j%6+1.25,.5)
            grid(2,2,dryleaf)
            count+=1
def export(key,label,slot):
    name='SM_HM_A20_'+label
    me=bpy.data.meshes.new(name)
    me.from_pydata(xyz,[],tris)
    for layer,data in [('UVMap',st),('Growth',extra)]:
        uv=me.uv_layers.new(name=layer)
        for loop in me.loops: uv.data[loop.index].uv=data[loop.vertex_index]
    me.uv_layers.active_index=0
    me.uv_layers[0].active_render=True
    for f in me.polygons: f.use_smooth=True
    me.materials.append(bpy.data.materials.get(slot) or bpy.data.materials.new(slot))
    obj=bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(fbx/(name+".fbx")),use_selection=True,object_types={"MESH"},mesh_smooth_type="FACE",
        use_tspace=True,add_leaf_bones=False,bake_anim=False,axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_ALL")
    catalog[key]=dict(name=name,material=slot,leaves=count,triangles=len(tris))
    print("A20",key,count,len(tris))
for n,(role,fn) in enumerate([("Cascade",cascade),("Shelf",shelf),("Bank",bank)]):
    for i in [0,1]:
        start(18904+n*101+i)
        fn(i)
        export('garden_'+role.lower()+str(i),role+'AB'[i],"HM20_Hedera")
start(2358)
litter()
export("garden_drift","Drift","HM19_Litter")
(out/"kit.json").write_text(json.dumps(catalog,indent=2),encoding="utf8")
bpy.ops.wm.save_as_mainfile(filepath=str(out/"HedgeMaze_V20_GardenModules.blend"),compress=True)
