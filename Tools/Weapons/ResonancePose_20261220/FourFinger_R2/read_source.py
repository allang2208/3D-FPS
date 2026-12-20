from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from core import *
fbxpaths=[root/'SourceAssets/ASH12UniversalAttachments20260919/Meshes/SM_ASH12_angled.fbx',root/'SourceAssets/ResonanceGrip20260913/MeshyIntegration/M4/SM_ResonanceGrip.fbx']
def read(p):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(p),use_anim=False)
    objs=[a for a in bpy.context.selected_objects if a.type=='MESH']
    for ob in objs:
        v=np.array([(ob.matrix_world@x.co)[:] for x in ob.data.vertices])*1000
        print(ob.name,len(v),len(ob.data.polygons),v.min(0).round(2),v.max(0).round(2),len(ob.data.uv_layers),[s.name for s in ob.data.materials])
    return objs
if __name__=='__main__':
    for k,p in zip(NAMES,fbxpaths):
        objs=read(p)
        v=np.vstack([np.array([(ob.matrix_world@x.co)[:] for x in ob.data.vertices])*1000 for ob in objs])
        np.save(w/(k+'_fbx.npy'),v)
