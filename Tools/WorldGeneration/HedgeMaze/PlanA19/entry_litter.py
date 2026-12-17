"""Author a collision-free leaf layer on the static entry's actual stone triangles."""
from pathlib import Path
import bpy, os, json, random, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
source=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=source/"PlanA19"
islands=json.loads((out/"scan.json").read_text())["Litter"]["boxes"]
rng=random.Random(1912154)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source/"MeshesV6/SM_HM_V6_FlagstonePaving.fbx"))
paving,=[o for o in bpy.context.scene.objects if o.type=="MESH"]
surface=BVHTree.FromPolygons([paving.matrix_world@v.co for v in paving.data.vertices],[p.vertices[:] for p in paving.data.polygons])
bpy.ops.object.select_all(action="DESELECT")
verts,faces,st,tags=[],[],[],[]
def litter(x,y,tag):
    a=rng.uniform(0,math.tau)
    x0,y0,x1,y1=rng.choice(islands)
    length=rng.uniform(5.,13.)
    ax=Vector((math.cos(a),math.sin(a),0))*length
    ay=Vector((-math.sin(a),math.cos(a),0))*length*((x1-x0)/(y1-y0))
    fold=rng.uniform(.003,.009)
    grid=[]
    for j in range(3):
        for i in range(3):
            s,t=i/2.,j/2.
            p=Vector((x,-y,0.))+(s-.5)*ay+(t-.5)*ax
            pt=surface.ray_cast((p.x*.01,p.y*.01,1.),(0,0,-1),1.4)[0]
            if pt is None: return
            pt.z+=.0016+fold*(abs(s-.5)+t*t*.5)
            grid.append((pt,(x0+(x1-x0)*s,1.-y0-(y1-y0)*t)))
    k=len(verts)
    for point,uv in grid:
        verts.append(point)
        st.append(uv)
        tags.append((tag+.25,.5))
    for d in (0,1,3,4):
        t=k+d
        faces.extend([(t,t+3,t+4),(t,t+4,t+1)])
for sign in (-1,1):
    for a,b in [(1170,1920),(2440,2770),(3370,3710),(4130,4450)]:
        for j in range(6):
            cx=rng.uniform(a,b)
            for _ in range(rng.randint(6,13)):
                litter(cx+rng.uniform(-30,30),sign*(235-min(54,rng.expovariate(.07))),rng.randint(1,12))
    for x,s in [(2858,1),(3302,-1)]:
        for j in range(42):
            litter(x+s*(27+min(59,rng.expovariate(.08))),sign*rng.uniform(285,606),rng.randint(1,12))
name="SM_HM_A19_EntryDrift"
mesh=bpy.data.meshes.new(name)
mesh.from_pydata(verts,[],faces)
for channel,values in [("UVMap",st),("Variant",tags)]:
    uv=mesh.uv_layers.new(name=channel)
    for loop in mesh.loops: uv.data[loop.index].uv=values[loop.vertex_index]
mesh.materials.append(bpy.data.materials.new("HM19_Litter"))
obj=bpy.data.objects.new(name,mesh)
bpy.context.collection.objects.link(obj)
obj.select_set(True)
bpy.context.view_layer.objects.active=obj
bpy.ops.export_scene.fbx(filepath=str(out/"Meshes"/(name+".fbx")),use_selection=True,object_types={"MESH"},
     mesh_smooth_type="FACE",use_tspace=True,add_leaf_bones=False,bake_anim=False,axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_ALL")
print("Entry leaves",len(verts)//9)
