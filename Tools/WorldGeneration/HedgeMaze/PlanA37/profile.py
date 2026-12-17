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
src=lib/'PlanA37'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA37')
rev=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA37')
for folder in (src,batch,rev):folder.mkdir(parents=True,exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
out={}
for rel in ['PlanA22/Meshes/SM_HM_A22_GatePillar','MeshesV8/SM_HM_V8_GothicLanternBracket','MeshesV11/SM_HM_V11_BotanicalVineArch','MeshesV11/SM_HM_V11_BotanicalVineArch_Ivy',
'MeshesV7/SM_HM_V7_HedgePanel_320x320_A','MeshesV7/SM_HM_V7_HedgeEnd_160x320','MeshesV7/SM_HM_V7_HedgeTop_320','MeshesV18/SM_HM_V18_RisingGate_Grille','MeshesV18/SM_HM_V18_RisingGate_FloorSlot']:
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(lib/(rel+'.fbx')),use_image_search=False)
    obj=max(bpy.context.selected_objects,key=lambda x:len(x.data.vertices))
    points=np.array([tuple(obj.matrix_world@p.co) for p in obj.data.vertices])
    x,y,z=points.T
    info={'lo':list(points.min(0).round(4)),'hi':list(points.max(0).round(4)),'slots':[m.name for m in obj.data.materials],'tri':len(obj.data.polygons)}
    out[rel]=info
    print(rel.split('/')[-1],info['lo'],info['hi'],info['slots'],info['tri'])
    if rel.endswith('VineArch'):
        for ay in np.arange(0,2.71,.15):
            sub=points[(abs(abs(y)-ay)<.081)&(z>2.9)]
            if len(sub):print('arch',round(ay,2),np.percentile(sub[:,2],[1,10,50,90,99]).round(2),sub[:,0].min().round(2),sub[:,0].max().round(2))
    if rel.endswith("GatePillar"):
        for h in [2.7,3.4,3.75,4.,4.2,4.4,4.6,4.9,5.2]:
            sub=points[abs(z-h)<.13]
            if len(sub):print('pier',h,sub.min(0).round(2),sub.max(0).round(2))
(batch/'kit.json').write_text(json.dumps(out,indent=1))
