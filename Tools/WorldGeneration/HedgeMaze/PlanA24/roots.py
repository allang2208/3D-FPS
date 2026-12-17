"""Blender 5.1, centimetres in UE frame. World-up leaves, a low scan bed, and stable hand-grouped LODs."""
import bpy,json,math,os,random
from math import sin,cos,tau
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/"PlanA24"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24")
fbx=out/"Meshes"
fbx.mkdir(exist_ok=True)
atlas=json.loads((base/"PlanA23/palette.json").read_text())
width,height=atlas["size"]
leaves=atlas["leaves"]
spec=json.loads((Path(__file__).parent/"recipe.json").read_text())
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

# The fixed approach has a continuous terrain mesh. Resolve the root, not the canopy center.
plants=[a for a in json.loads((batch/"static_input.json").read_text()) if "V12_GardenShrub_" in a["name"]]
planted={}
for a in plants:
    r=random.Random(a["label"]+"24")
    x,y,z=a["p"];size=a["name"].split('_')[-1]
    floor=support(x,y)
    w,h=dict(Low=(78,47),Mid=(109,72),Wild=(138,95))[size]
    scale=a["scale"]
    planted[a["label"]]=dict(x=x,y=y,z=(z if floor is None else floor)-2.2,angle=a["angles"][1]+r.uniform(-28.,28.),
        variant=r.choice(("shrub_low","shrub_mid","shrub_wild","shrub_arching")),
        width=w*scale[0]*r.uniform(.89,1.16),depth=r.uniform(.8,1.),height=h*scale[2]*r.uniform(.83,1.14))
(out/"roots.json").write_text(json.dumps(planted,indent=2))
print("HM24 approach shrubs",len(planted))
