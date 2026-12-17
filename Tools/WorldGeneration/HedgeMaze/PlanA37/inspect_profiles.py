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
for f in [lib/'MeshesV7/SM_HM_V7_HedgePanel_320x320_A.fbx',src/'Meshes/SM_HM_A37_SundialArchHeader.fbx',src/'SM_Props_Lantern_02A.fbx']:
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(f),use_image_search=False)
    obj=max(bpy.context.selected_objects,key=lambda x:len(x.data.vertices))
    mesh=obj.data
    mat=np.empty(len(mesh.polygons),dtype='i');mesh.polygons.foreach_get("material_index",mat)
    print('HM37',obj.name, [m.name for m in mesh.materials],np.bincount(mat),[a.name for a in mesh.color_attributes],list(obj.dimensions))
