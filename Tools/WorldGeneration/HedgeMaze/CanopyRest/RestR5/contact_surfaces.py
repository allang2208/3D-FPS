"""Make a 1 cm sampling grid in T8 furniture-space from the actual UE render exports, not the collision shapes."""
from pathlib import Path
import os, bpy, numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector as V
target=Path(os.environ['RF_SRC'])
for label,fbx,obname,scale,offset,cap in [('bed','CanopyGameR2','SM_CR2_Rest',1.12,-1.70,133.),('seat','CanopyBenchR3','SM_CR3_OakSeat',1.14,0.,75.)]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='METRIC';bpy.context.scene.unit_settings.scale_length=.01
    bpy.ops.import_scene.fbx(filepath=str(target.parent/fbx/(obname+'.fbx')))
    o=next(o for o in bpy.context.selected_objects if o.type=='MESH' and o.name.startswith(obname))
    pos=[o.matrix_world @ v.co for v in o.data.vertices]
    verts=[V((p.x*scale,-p.y*scale,p.z*scale+offset)) for p in pos]
    polys=[f.vertices[:] for f in o.data.polygons]
    print('Surface',label,np.array(verts).min(0),np.array(verts).max(0))
    tree=BVHTree.FromPolygons(verts,polys)
    height=np.zeros((401,401),dtype='f')
    for x in range(-200,201):
        for y in range(-200,201):
            hit=tree.ray_cast((x,y,cap),(0,0,-1),cap+4.)[0]
            if hit:height[x+200,y+200]=hit.z
    np.save(target/(label+'_surface.npy'),height)
    print('Centimetres',label,'long profile',np.round(height[90:301:20,200],1),'short profile',np.round(height[200,90:301:20],1))
