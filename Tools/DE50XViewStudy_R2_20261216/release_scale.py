"""Generate the enlarged, self-contained art source while preserving the original V2 unit grid for baking."""
import bpy
from pathlib import Path
from mathutils import Matrix
batch=Path(__file__).resolve().parent.name
out=Path(__file__).resolve().parents[2]/'Work'/batch
bpy.ops.wm.open_mainfile(filepath=str(out/'Art/DE50X_V2_1.blend'))
s=bpy.context.scene
factor=1.2
for ob in s.objects:
    ob.location*=factor
    if ob.type=='MESH':
        ob.data.transform(Matrix.Scale(factor,4))
        ob.data.update()
    if ob.type=='LIGHT':
        ob.data.energy*=factor*factor
        ob.data.size*=factor
        if ob.data.shape=='RECTANGLE':ob.data.size_y*=factor
    if ob.type=='CAMERA':
        ob.data.ortho_scale*=factor
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        rv=a.spaces.active.region_3d
        rv.view_distance*=factor
        rv.view_location*=factor
s['Scale vs V2']=factor
s['Version']='V2.1  /  R2 viewmodel scale'
bpy.context.preferences.filepaths.save_version=0
folder=out/'Release'
folder.mkdir(exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(folder/'DE50X_V2_1.blend'),relative_remap=False)
