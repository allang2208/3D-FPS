"""Independent export via the approved editable LOD0 and its collision helpers."""
from pathlib import Path
import sys
import os
import json
import bpy

area=Path.cwd().resolve()
root=area.parent.parent
if root.name!='ReadMaster' or root.parent.name!='BENCH' or Path(__file__).resolve().parent!=area:
    raise RuntimeError('Use the isolated BENCH production entry')
runtime=Path(bpy.app.binary_path).resolve().parent
reads=set()
def audit(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):
        raise PermissionError(event)
    if event=='open' and not isinstance(args[0],int):
        path=Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(root):
            reads.add(path.relative_to(root).as_posix())
        elif not path.is_relative_to(runtime):
            raise PermissionError(path)
sys.addaudithook(audit)

path=area/'CookingWorkbench_V2.blend'
bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
if bpy.data.libraries:
    raise RuntimeError('External library in the production master')
active=bpy.data.objects['SM_CookingWorkbench_V2_LOD0']
collision={}
for ob in bpy.data.objects:
    if ob==active:
        continue
    if not ob.name.startswith('UCX_'):
        raise RuntimeError(ob.name)
    pts=[ob.matrix_world@v.co for v in ob.data.vertices]
    coords=[(p[0]*100,-p[1]*100,p[2]*100) for p in pts]
    axes=list(zip(*coords))
    collision[ob.name]=dict(center=[(max(a)+min(a))/2 for a in axes],size=[max(a)-min(a)for a in axes])
bpy.ops.object.select_all(action='DESELECT')
active.select_set(True)
bpy.context.view_layer.objects.active=active
out=area/'SM_CookingWorkbench_V2_LOD0.fbx'
status=bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},
    axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,
    bake_anim=False,add_leaf_bones=False,colors_type='LINEAR')
if 'FINISHED' not in status or not out.exists():
    raise RuntimeError('Master export failed')
with (area/'master.json').open('x',encoding='utf8')as f:
    json.dump(dict(collision=collision,vertices=len(active.data.vertices),faces=len(active.data.polygons),
                   blender=bpy.app.version_string,reads=sorted(reads),connected=sorted(m.name for m in active.data.materials),
                   externalImages=[i.name for i in bpy.data.images if i.users and i.source=='FILE' and not i.packed_file]),f,indent=2)
