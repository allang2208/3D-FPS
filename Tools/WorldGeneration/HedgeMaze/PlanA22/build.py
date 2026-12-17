"""V22. Full-silhouette leaf blades with an attached petiole, continuous woody axes, and explicit botanical LODs.
The very same sampled stem axis drives the tube, all forks and the base of each blade.
"""
from pathlib import Path
from mathutils import Vector,Quaternion
from math import sin,cos,pi
import math,json,os,random,bpy
root=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=root/"PlanA22"; folder=out/"Meshes"
folder.mkdir(exist_ok=True,parents=True)
traces=json.loads((out/"contours.json").read_text())
w,h=traces["size"]
ue_up=Vector((0,0,1))
bpy.ops.wm.read_factory_settings(use_empty=True)
catalog={}
def point(q,uv,kind,age,tip=0.,local=0.):
    pos.append((q.x*.01,-q.y*.01,q.z*.01))
    uv0.append((uv[0],1.-uv[1]))
    tag.append((kind,1.-age))
    motion.append((tip,1.-local))
    return len(pos)-1
def tube(axis,r0,r1,age,twig=False):
    # Parallel transport prevents flips as the axis changes direction.
    sides=(4 if lod==0 else 3) if twig else (8,6,5,4)[lod] if r0>1.35 else (5,4,3,3)[lod]
    side=Vector((0,1,0)); start=None;run=0.
    for i,p in enumerate(axis):
        t=i/(len(axis)-1)
        d=(axis[min(i+1,len(axis)-1)]-axis[max(i-1,0)]).normalized()
        if abs(side.dot(d))>.985: side=d.orthogonal()
        side=(side-d*side.dot(d)).normalized()
        other=d.cross(side)
        radius=r1+(r0-r1)*(1.-t)**.82
        if i: run+=(p-axis[i-1]).length
        ring=[]
        for j in range(sides):
            u=j/sides; a=u*2*pi
            width=radius*(1.+.065*sin(3*a+2*run/25.))
            ring.append(point(p+(side*cos(a)+other*sin(a))*width,(u,run/46.),1.2,age))
        if start is None:
            start=ring
        else:
            for j in range(sides):
                k=(j+1)%sides
                faces.extend([(prev[j],ring[j],ring[k]),(prev[j],ring[k],prev[k])])
        prev=ring
    for k in range(1,sides-1):
        faces.extend([(start[0],start[k],start[k+1]),(prev[0],prev[k+1],prev[k])])
def branch(fn,n,radius,tip=.13,age=.45):
    axis=[fn(i/n) for i in range(n+1)]
    tube(axis,radius,tip,age)
    return axis
def joint(axis,t):
    v=min(len(axis)-1.,max(0,t)*(len(axis)-1))
    i=min(len(axis)-2,int(v))
    return axis[i].lerp(axis[i+1],v-i)
def blade(base,direction,length,age,roll=0.,fall=False):
    global leaf_n
    item=rng.choice(traces['leaves'])
    width=rng.uniform(.78,1.00); curl=rng.uniform(.075,.225)
    lift=rng.uniform(-.17,.11)
    petiole=length*rng.uniform(.12,.20)
    leaf_n+=1
    if not fall and (lod==1 and leaf_n%6==0 or lod==2 and leaf_n%3==0 or lod==3 and leaf_n%3!=1): return
    n=(16,12,8,6)[lod]
    size=length*(1.,1.04,1.12,1.29)[lod]
    axis=direction.normalized()
    facing=Vector((-1.,.13,.51)) if not fall else ue_up
    cross=facing.cross(axis)
    if cross.length<.15:cross=axis.orthogonal()
    v=Quaternion(axis,roll)@cross.normalized()
    normal=axis.cross(v)
    uv_base=item['edge'][0]
    tip=item['edge'][16]
    scale=size/max(1,uv_base[1]-tip[1])
    hub=base+axis*petiole
    if not fall:
        # Shallow bent petiole overlaps the first part of the midrib.
        if lod<2:
            tube([base,base+axis*(petiole*.53)+normal*.27,hub+axis*.24],.21,.10,age,True)
        else:
            tube([base,hub+axis*.24],.23,.13,age,True)
    def vert(q,center=False):
        x=(q[0]-uv_base[0])*scale*width
        y=(uv_base[1]-q[1])*scale
        f=max(0.,min(1.,y/size))
        p=hub+axis*y+v*x+normal*(size*(curl*sin(f*pi)+lift*f*f)-.28*abs(x))
        p.z-=.105*size*f*f
        # A folded ridge across the central vein. Sampling stays inside the traced scan.
        if center:p+=normal*(size*.032)
        if fall:p-=hub+axis*(size*.45)
        return point(p,(q[0]/w,q[1]/h),.2,age,f,x/max(size,.1))
    c=vert(item["center"],True)
    ring=[vert(item["edge"][round(i*32/n)]) for i in range(n)]
    for j in range(n): faces.append((c,ring[j],ring[(j+1)%n]))
def shoot(foot,delta,spread,scale,age,droop=False):
    length=delta.length
    arc=rng.uniform(2,8)
    axis=branch(lambda t:foot+delta*t+Vector((-arc*sin(t*pi),spread*sin(t*pi),math.sin(pi*t)*length*.18)),
                max(4,round(length/11)),.48*scale,.097,age)
    count=max(6,round(length/(4.9*scale)))
    phase=rng.uniform(-pi,pi)
    for j in range(count):
        t=(j+.33+rng.uniform(-.20,.20))/count
        a=phase+j*2.39996
        direction=Vector((-.65+.39*cos(a),sin(a)*1.05,(-.78 if droop else .34)+.54*cos(a)))+delta.normalized()*.47
        blade(joint(axis,t),direction,scale*rng.uniform(8.4,14.5)*(1.-.38*t**3),min(.98,age+.37*t),sin(a)*.77)
    blade(axis[-1],delta.normalized()+Vector((-.38,.04,-.14)),8.35*scale,min(.95,age+.35),phase*.16)
def cascade(style):
    # Draping sprays cluster around a low branch that lies within the trimmed canopy.
    s=1 if style else -1
    root=branch(lambda t:Vector((18.-14*sin(pi*t),s*(-98.+206*t),-11.+8*sin(7*t))),15,2.36)
    for i,length in enumerate(([118,226,151,305,187,87] if not style else [91,228,345,213,107])):
        foot=joint(root,(i+.5)/(5 if style else 6))
        lean=s*rng.uniform(-40,35)
        phase=rng.random()*5.
        def path(t):
            return foot+Vector((-23*(1-math.exp(-t*15))-8*sin(t*5),lean*t+11*(sin(t*7+phase)-sin(phase)),-length*t))
        stem=branch(path,round(length/11),rng.uniform(.92,1.43))
        for j in range(int(length/8)):
            t=.06+.92*(j+.15)/int(length/8)
            a=j*2.39996+phase
            blade(joint(stem,t),Vector((-.62+.36*cos(a),sin(a),-.52-.42*t)),rng.uniform(13.,21.)*(1.-.38*t*t),.28+.47*t,.88*sin(a))
        for j in range(4):
            t=.11+j*.205
            sign=(-1 if j%2 else 1)*s
            shoot(joint(stem,t),Vector((-rng.uniform(7,17),sign*rng.uniform(14,48),-rng.uniform(22,75))),sign*5,1.01,.36,True)
def climber(style):
    # Ramify continuously from two roots, turning back into the hedge at the last node.
    s=(-1 if style else 1);H=(386. if style else 458.)
    def back(t):
        return Vector((-5-10*sin(pi*t)+15*t**6,s*(-45+76*t+47*sin(7*t)+10*sin(16*t)),-26+H*t))
    trunk=branch(back,43,3.65,.46,.22)
    for i in range(3):
        p=joint(trunk,.135)
        branch(lambda t:p+Vector((-31*t,(i-1)*73*t,-(H*.135-4.)*t)),8,2.08)
    for i in range(8):
        t=.08+.11*i
        side=s*(-1 if i%2 else 1)
        p=joint(trunk,t)
        reach=side*rng.uniform(50.,98.)
        rise=rng.uniform(52.,127.)
        axis=branch(lambda u:p+Vector((-8*sin(u*pi)+12*u**3,reach*u+13*sin(5*u),rise*u+8*sin(6*u))),14,1.85,.19,.30)
        for j in range(5):
            at=joint(axis,.09+j*.20)
            shoot(at,Vector((-rng.uniform(10,31),side*rng.uniform(-20,32),rng.uniform(-22,46))),rng.uniform(-8.,8.),rng.uniform(.75,1.15),.26+j*.07)
        for j in range(6):
            blade(joint(trunk,t+.018*j),Vector((-.9,.97*(-1 if j%2 else 1),.83)),rng.uniform(8.,14.),.29,.48*sin(i+j))
def shelf(style):
    s=1 if style else -1
    root=branch(lambda t:Vector((13.-16.*sin(t*pi),s*(-63+132*t),20*sin(t*6.)+46*t)),15,1.04)
    for i in range(14):
        foot=joint(root,(i+.3)/14.)
        down=(i%4==1)
        shoot(foot,Vector((-rng.uniform(18,33),rng.uniform(-29,36),-rng.uniform(26,72) if down else rng.uniform(17,55))),rng.uniform(-9,9),rng.uniform(.73,.99),.25+.22*rng.random(),down)
    for j in range(12):
        t=.08+.07*j
        blade(joint(root,t),Vector((-1.,.72*cos(2.4*j),sin(2.4*j)-.38)),rng.uniform(9.,14.5),.35+.32*t,.52*sin(2.4*j))
def crest(style):
    s=1 if style else -1
    leader=branch(lambda t:Vector((6+8*sin(5*t),s*(-125+251*t),-13.+6*sin(9*t))),15,1.8)
    for i in range(17):
        t=(i+.37)/17
        h=23+rng.uniform(17,54)*(1-abs(.39-t))
        shoot(joint(leader,t),Vector((rng.uniform(-38.,6.),rng.uniform(-37.,39.),h)),rng.uniform(-11,13),rng.uniform(.67,.98),.37)
def ground(style):
    for j in range(3 if style!=2 else 2):
        p=Vector((rng.uniform(-12,17),-68+j*63+rng.uniform(-16,16),-22.))
        for i in range(7):
            a=i*2.3999+j
            r=rng.uniform(23.,47.)
            shoot(p,Vector((r*sin(a)-10,r*cos(a),rng.uniform(50,108) if style!=2 else rng.uniform(43,68))),rng.uniform(-10.,10.),.78 if style==1 else .69,.29)
def windfall(style):
    blade(Vector((0,0,0)),Vector((.18,.89,-.18)),10.9,.35,.19,True)
def assemble(name,lod):
    objname=name if lod==0 else name+"_L"+str(lod)
    me=bpy.data.meshes.new(objname)
    me.from_pydata(pos,[],faces)
    for layer,data in [("UVMap",uv0),("Tissue",tag),("Flex",motion)]:
        uv=me.uv_layers.new(name=layer)
        for loop in me.loops:uv.data[loop.index].uv=data[loop.vertex_index]
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    for poly in me.polygons:poly.use_smooth=True
    me.materials.append(bpy.data.materials.get("HM22_Organic") or bpy.data.materials.new("HM22_Organic"))
    ob=bpy.data.objects.new(objname,me);bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT");ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(folder/(objname+".fbx")),use_selection=True,object_types={"MESH"},mesh_smooth_type="FACE",use_tspace=True,add_leaf_bones=False,bake_anim=False,axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_ALL")
    if lod:
        bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.meshes.remove(me)
    return objname+".fbx"
for role,fn,styles in [("Cascade",cascade,2),("Climber",climber,2),("Crest",crest,2),("Shelf",shelf,2),("Bank",ground,2),("Skirt",ground,1),("Windfall",windfall,1)]:
    for style in range(styles):
        name="SM_HM_A22_"+role+("AB"[style] if styles>1 else "")
        key="garden_"+role.lower()+(str(style) if styles>1 else "")
        item=catalog[key]=dict(name=name,lods=[],tris=[])
        for lod in range(4 if fn!=windfall else 1):
            pos=[];faces=[];uv0=[];tag=[];motion=[];leaf_n=0
            rng=random.Random(22091+sum(map(ord,name)))
            fn(2 if role=="Skirt" else style)
            item["lods"].append(assemble(name,lod))
            item["tris"].append(len(faces))
        print(name,item["tris"],flush=True)
(out/"sweeps.json").write_text(json.dumps(catalog,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"HM22_BotanicalLofts.blend"),compress=True)
