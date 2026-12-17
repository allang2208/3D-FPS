"""Hedge maze, garden pass 21. Bent scanned leaves, tapered branches and exposed crowns.
Coordinates in cm. +X grows into the hedge, +Y along its face, +Z toward the canopy.
"""
import bpy,json,os,math,random
from mathutils import Vector
from math import sin,cos,pi
from pathlib import Path
root=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=root/"PlanA21"
fbx=out/"Meshes"
fbx.mkdir(parents=True,exist_ok=True)
atlas=json.loads((root/"PlanA20"/"leaf_islands.json").read_text())["boxes"]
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
        w=r*(.031+.969*(1.-v)**.82)
        return p+(cos(u*2*pi)*b+sin(u*2*pi)*n)*w,(u,v*3.),(1.25,age)
    grid(steps,7 if r>3 else 4,tube)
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
    grid(3 if length>18 else 2,2,shape)
def export(key,label,slot):
    name='SM_HM_A21_'+label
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
    print("A21",key,count,len(tris))

def team(curve,length,scale,age,droop=False):
    # Whorls use a phyllotactic turn with shorter leaves along new shoots.
    stem(curve,max(5,int(length/12)),1.44*scale,age)
    phase=rng.random()*2*pi
    n=max(6,round(length/(5.1*scale)))
    for i in range(n):
        t=(i+.6)/n
        rad=phase+2.4*i
        d=Vector((-.62+.69*sin(rad),cos(rad)*1.08,(-.63 if droop else .54)+.63*sin(rad+.6)))
        a=max(.08,min(.96,age+rng.uniform(-.19,.19)+.23*t))
        blade(curve(t),d,scale*rng.uniform(11,19)*(1.-.29*t*t),a,cos(rad))
def climber(direction):
    # The trunk enters the soil. Two tendrils die into the wall and the other arms hold leaf masses.
    s=direction
    h=580 if s>0 else 464
    def spine(t):
        return Vector((-7-13*sin(t*pi)+5*cos(t*16)+10*t**4,
                        s*(-61+142*t+31*sin(t*6.35+1.1)+7*cos(15*t)), -28+h*t))
    stem(spine,38,4.9,.16)
    def rope(t):
        q=spine(.92*t)
        return q+Vector((7*sin(t*19.2),7*cos(t*19.2),0))*(1.-.5*t)
    stem(rope,46,2.55,.34)
    def braid(t):
        p=spine(t*.82)
        return p+Vector((-8.*sin(16.*t),9.*cos(16.*t),3.3*sin(8.*t)))*(1.-.47*t)
    stem(braid,40,1.94,.44)
    for side in (-1,1):
        back=spine(.16)
        stem(lambda t:back+Vector((-24*sin(t*2.2),side*79*t,-(h*.16-5.)*t)),10,4.1,.23)
    for i in range(9):
        t0=rng.uniform(.17,.84)
        foot=spine(t0)
        side=(-1 if i%2 else 1)*s
        sweep=side*rng.uniform(34,109)
        rise=rng.uniform(41,134)
        def rib(t):
            return foot+Vector((-12*sin(t*pi)+16*t*t,sweep*t+13*sin(t*pi*2),rise*t+12*sin(4*t)))
        stem(rib,13,rng.uniform(1.6,3.05),.34)
        for k in range(3 if i%3 else 5):
            pos=rib(rng.uniform(.31,.98))
            a=rng.uniform(-31,43)
            bend=rng.uniform(15,44)
            drop=rng.uniform(-53,57)
            team(lambda t:pos+Vector((-bend*t,a*t+5*sin(5*t),drop*t+21*sin(2.76*t))),68,rng.uniform(.86,1.23),rng.uniform(.28,.7),drop<0)
    for i in range(4):
        pos=spine(rng.uniform(.34,.87))
        lean=rng.uniform(-55,60)
        length=rng.uniform(63,146)
        team(lambda t:pos+Vector((-14*sin(3*t),lean*t+9*sin(7*t),-length*t)),length,1.,.48,True)
def crown(s):
    # Three lobes merge into an irregular silhouette across a bent horizontal branch.
    def rail(t):
        return Vector((8-6*sin(pi*t),s*(281*t-141),-16+8*sin(t*2.7)+6*sin(t*9)))
    stem(rail,20,2.46,.16)
    for i in range(19):
        t0=rng.uniform(.04,.96)
        foot=rail(t0)
        rise=31.+62.*(1.-abs(t0-.36))*rng.uniform(.35,1.18)
        spread=rng.uniform(-48,48)
        lean=rng.uniform(-61,9)
        team(lambda t:foot+Vector((lean*t+6*sin(6*t),spread*t,rise*t+11*sin(3*t))),
             rise+16,rng.uniform(.70,1.12),rng.uniform(.36,.70))
    for i in range(4):
        foot=rail(rng.uniform(.08,.94))
        drop=rng.uniform(56,134)
        drift=rng.uniform(-66,62)
        team(lambda t:foot+Vector((-37*sin(t*1.95),t*drift+10*sin(t*6),17*sin(pi*t)-drop*t)),
             drop,.97,.50,True)
def skirt():
    # Low leafy scallops cover the first 45 cm of the soil bed without encroaching onto the inlaid path.
    for i in range(19):
        y=rng.uniform(-93,95)
        foot=Vector((rng.uniform(-24,20),y,-14))
        rise=rng.uniform(39,87)-abs(y)*.13
        sweep=rng.uniform(-58,59)
        out=rng.uniform(18,52)
        team(lambda t:foot+Vector((-out*t,sweep*t,rise*t+27*sin(2.56*t))),78,rng.uniform(.54,.92),.30)
for i,s in enumerate((-1,1)):
    start(27103+i)
    climber(s)
    export("garden_climber"+str(i),"Climber"+"AB"[i],"HM21_Hedera")
    start(27400+i)
    crown(s)
    export("garden_crest"+str(i),"Crest"+"AB"[i],"HM21_Hedera")
start(27458)
skirt()
export("garden_skirt","Skirt","HM21_Hedera")
(out/"kit.json").write_text(json.dumps(catalog,indent=2),encoding="utf8")
bpy.ops.wm.save_as_mainfile(filepath=str(out/"HM21_WildGrowth.blend"),compress=True)
