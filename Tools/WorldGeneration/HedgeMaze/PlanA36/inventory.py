import bpy,os,sys,math,random,json,time,shutil
from pathlib import Path
from math import sin,cos,tau,pi,sqrt,radians,atan2
import mathutils, bmesh
from mathutils import Vector as V,Matrix as M
from mathutils.geometry import tessellate_polygon
import numpy as np
here=Path(__file__).resolve().parent
project=here.parents[3]
lib=Path(os.environ.get("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=lib/'PlanA36'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA36')
rev=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36')
for folder in (src,batch,rev):folder.mkdir(parents=True,exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
cp=bpy.context.preferences.addons['cycles'].preferences
cp.compute_device_type='OPTIX'
cp.get_devices()
print([(d.name,d.type) for d in cp.devices])
out={}
for file in ('MeshesV11/SM_HM_V11_BotanicalVineArch','MeshesV11/SM_HM_V11_BotanicalVineArch_Ivy','MeshesV7/SM_HM_V7_Core_wall_courtyard',
             'PlanA35/Closeup/Meshes/SM_HM_A35_CryptBrazier',*['PlanA22/Meshes/SM_HM_A22_'+n for n in ['CrestA','CascadeA','BankA','ShelfA','ClimberA']],
             *['PlanA29/Meshes/SM_HM_A29_'+n for n in ['Swordfern','Bracken','Tuft','Oat']],*['PlanA28/Meshes/SM_HM_A28_'+n for n in ['EdgeA','FanA','PocketA']]):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(lib/(file+'.fbx')),use_image_search=False)
    for o in bpy.context.selected_objects:
        if o.type!='MESH':continue
        p=np.array([tuple(o.matrix_world@V(c)) for c in o.bound_box])
        rec=dict(min=p.min(0).round(3).tolist(),max=p.max(0).round(3).tolist(),materials=[m.name for m in o.data.materials],uv=[l.name for l in o.data.uv_layers],faces=len(o.data.polygons))
        out[file]=rec
        print(file.split('/')[-1],rec['min'],rec['max'],rec['materials'],rec['uv'],rec['faces'])
(batch/'inventory.json').write_text(json.dumps(out,indent=2))
print("Tessellation",tessellate_polygon([[V((0,0,0)),V((1,0,0)),V((1,1,0))]]))
