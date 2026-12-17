"""Blender 5.1, headless. Each derivative keeps its authored pivot and original section UVs.
All additions are in UE cm. Whole botanical groups share a tag in UV1.x.
"""
import bpy, os, random, json, math
from pathlib import Path
from mathutils import Vector
from math import sin,cos,pi
src=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=src/"PlanA19"
meshdir=out/"Meshes"
meshdir.mkdir(exist_ok=True)
scan=json.loads((out/"scan.json").read_text())
def coord(p): return (p[0]*.01,-p[1]*.01,p[2]*.01)
def begin(name,path,slots):
    global base,verts,faces,st,channels,materials,indices,rng
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src/path),use_custom_normals=True)
    base,=[ob for ob in bpy.context.scene.objects if ob.type=="MESH"]
    base.name=base.data.name="SM_HM_A19_"+name
    bpy.ops.object.select_all(action="DESELECT")
    base.select_set(True)
    bpy.context.view_layer.objects.active=base
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    if len(base.data.materials)!=len(slots):
        raise ValueError((base.name,list(base.data.materials)))
    for m,slot in zip(base.data.materials,slots): m.name="HM19_"+slot
    base.data.uv_layers[0].name="UVMap"
    verts,faces,st,channels,materials,indices=[],[],[],[],[],[]
    rng=random.Random(191215+sum(map(ord,name)))
def grid(rows,cols,surface,uv,slot,tag=0):
    off=len(verts)
    if slot not in materials: materials.append(slot)
    for i in range(rows+1):
        for j in range(cols+1):
            u,v=j/cols,i/rows
            verts.append(coord(surface(u,v)))
            st.append(uv(u,v))
            channels.append((tag+.25,.5))
            if i and j:
                k=off+i*(cols+1)+j
                faces.extend([(k-cols-2,k-1,k),(k-cols-2,k,k-cols-1)])
                indices.extend([materials.index(slot)]*2)
def leaf(rect,slot,tag,origin,right,along,fold,rows=3,cols=2,up=False):
    x0,y0,x1,y1=rect
    def pos(u,v):
        # Fold along the petiole. Ends slope differently to break planar glints.
        return origin+right*(u-.5)+along*v+fold*(sin(v*pi)*.63+.37*abs(2*u-1))
    grid(rows,cols,pos,lambda u,v:(x0+(x1-x0)*u,1-(y0+(y1-y0)*(1-v if up else v))),slot,tag)
def shoot(anchor,height,normal,tag):
    # Quixel boxwood branch scans, with their base buried in the trimmed canopy.
    az=rng.uniform(0,2*pi)
    width=Vector((cos(az),sin(az),rng.uniform(-.17,.17))).normalized()
    direction=(Vector((rng.uniform(-.36,.36),rng.uniform(-.4,.4),1))+normal).normalized()
    width=(width-direction*width.dot(direction)).normalized()
    rect=rng.choice(scan["Tips"]["boxes"][:2])
    leaf(rect,"Tips",tag,Vector(anchor),width*(height*(rect[2]-rect[0])/(rect[3]-rect[1])),
         direction*height,direction.cross(width)*height*.18,4,2,True)
def drape(origin,w,h,skew,tag):
    x,y,z=origin
    phase=rng.random()*6
    # The upper branch grows into the host plane, the loose tendrils curl back towards it.
    def surface(u,v):
        return (x-8*sin(v*pi)-3.8*sin(u*pi)+4.1*cos(phase+v*7+u*3)+10*(1-v)**6,
                y+(u-.5)*w+skew*v+4*sin(v*pi*2+phase),z-v*h+(u-.5)*skew*.3)
    x0,y0,x1,y1=scan["Vine"]["boxes"][0]
    grid(9,7,surface,lambda u,v:(x0+(x1-x0)*u,1-y0-(y1-y0)*v),"Vine",tag)
def branch(points,radius,mark):
    pts=list(map(Vector,points))
    chain=[]
    for i in range(len(pts)-1):
        a,b,c,d=pts[max(0,i-1)],pts[i],pts[i+1],pts[min(i+2,len(pts)-1)]
        for j in range(5):
            t=j/5
            chain.append((2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)*.5)
    chain.append(pts[-1])
    basis=Vector((1,0,0))
    rings=[]
    for i,p in enumerate(chain):
        tan=(chain[min(i+1,len(chain)-1)]-chain[max(0,i-1)]).normalized()
        basis=(basis-tan*basis.dot(tan)).normalized()
        rings.append((p,basis,tan.cross(basis)))
    def seg(u,v):
        p,x,y=rings[round(v*(len(rings)-1))]
        theta=2*pi*u
        r=radius*(.035+.965*(1-v)**.68)*(1+.10*sin(theta*3+v*16))
        return p+(x*cos(theta)+y*sin(theta))*r
    grid(len(rings)-1,8,seg,lambda u,v:(u,v*3),"Branch",mark)
def finish(key):
    me=bpy.data.meshes.new("Growth")
    me.from_pydata(verts,[],faces)
    for slot in materials: me.materials.append(bpy.data.materials.new("HM19_"+slot))
    for f,idx in zip(me.polygons,indices):
        f.material_index=idx
        f.use_smooth=True
    for nm,coords in [("UVMap",st),("Variant",channels)]:
        uv=me.uv_layers.new(name=nm)
        for loop in me.loops: uv.data[loop.index].uv=coords[loop.vertex_index]
    ob=bpy.data.objects.new("Growth",me)
    bpy.context.collection.objects.link(ob)
    ob.select_set(True)
    base.select_set(True)
    bpy.context.view_layer.objects.active=base
    bpy.ops.object.join()
    base.data.uv_layers.active_index=0
    base.data.uv_layers[0].active_render=True
    path=meshdir/(base.name+".fbx")
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={"MESH"},mesh_smooth_type="FACE",
        use_tspace=True,add_leaf_bones=False,bake_anim=False,axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_ALL")
    manifest[key]=dict(name=base.name,slots=[m.name for m in base.data.materials],added_triangles=len(faces),
                       total_triangles=len(base.data.polygons))
    print("Authored",key,manifest[key],flush=True)
manifest={}
begin("LeafCurb","MeshesV13/SM_HM_V13_Curb_320.fbx",["Ashlar"])
# Preserve the original curbstone box during UE import. +X points into the walkway for both curb cases.
for n,yc in enumerate([-123,-81,-38,8,63,126]):
    for j in range(rng.randint(4,9)):
        rect=rng.choice(scan["Litter"]["boxes"])
        angle=rng.random()*2*pi
        length=rng.uniform(5.5,14.5)
        axis=Vector((cos(angle),sin(angle),0))*length
        across=Vector((-sin(angle),cos(angle),0))*length*(rect[2]-rect[0])/(rect[3]-rect[1])
        x=14+abs(axis.x)*.5+abs(across.x)*.5+min(rng.expovariate(.085),47)
        p=Vector((x,yc+rng.uniform(-18,18),.14+.066*j))
        leaf(rect,"Litter",n+1,p-axis*.5,across,axis,Vector((0,0,rng.uniform(.38,1.34))),2,2)
finish("curb_320")
begin("YewCrown","MeshesV7/SM_HM_V7_HedgeTop_320.fbx",["Yew"])
for i in range(15):
    cy=-143+i*20+rng.uniform(-7,7)
    for k in range(4):
        shoot((rng.uniform(-77,-54),cy+rng.uniform(-12,12),-5),rng.uniform(16,39),
              Vector((-.3,.1,0)),i+1)
for n,cy in enumerate([-100,32,113]):
    length=[142,97,184][n]
    drape((-81,cy,7),rng.uniform(82,114),length,rng.uniform(-18,18),n+1)
    drape((-82,cy-12,12),rng.uniform(58,79),length*.70,rng.uniform(-28,28),n+1)
finish("wall_top_320")
for variant in ["A","B"]:
    begin("YewPanel"+variant,"MeshesV18/SM_HM_V7_HedgePanel_320x320_"+variant+".fbx",["Yew","Twigs"])
    for i in range(18):
        cy=rng.uniform(-139,139)
        z=rng.uniform(8,273)
        for j in range(rng.randint(3,6)):
            shoot((rng.uniform(.3,3.4),cy+rng.uniform(-9,9),z+rng.uniform(-4,5)),rng.uniform(19,34),
                  Vector((-.74,0,0)),i+1)
    finish("wall_clad_"+variant.lower())
begin("PortalGrowth","MeshesV11/SM_HM_V11_BotanicalVineArch_Ivy.fbx",["Ivy"])
for side in (-1,1):
    drape((-43,side*254,413),61,126,-side*4,4 if side<0 else 5)
    drape((-46,side*270,360),54,89,side*9,4 if side<0 else 5)
    drape((-17,side*181,463),62,62,side*13,6)
# Only the three split-court portals display these woody silhouettes. All curves grow above the moving grille.
branch([(1,-189,396),(-12,-150,496),(-19,-42,568),(-24,65,572),(-29,101,537),(-27,80,510),(-26,57,525)],10,1)
for s in (-1,1):
    branch([(0,192*s,413),(-18,136*s,500),(-20,36*s,545),(-26,-15*s,587),(-20,25*s,637)],8.7,2)
    branch([(-10,174*s,456),(-25,118*s,521),(-28,50*s,564),(-19,72*s,597)],5.2,2)
    for i in range(3):
        branch([(6,210*s,375),(-15,197*s,440),(-23,(218+13*i)*s,478),
                (-24,(254+22*i)*s,494+20*i),(-20,(275+26*i)*s,489+25*i)],7-i,3)
finish("vine_arch_ivy")
(out/"kit.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
