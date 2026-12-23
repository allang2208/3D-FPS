"""Resolve cross-drive input roots, attach reprojected PBR normals, and emit R9."""
import sys,bpy
from mathutils import Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_pg import *
bpy.ops.wm.open_mainfile(filepath=str(WORK/'Registered.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
rig=bpy.data.objects['SK_Jason_Base']
root=bpy.context.scene.collection
levels=[bpy.data.collections['Jason_LOD'+str(i)] for i in range(3)]
for mat in levels[0].objects:
    for slot in mat.data.materials:
        key=slot.name.removeprefix('PG_')
        if key not in ('Plate','Mail','HelmPlate','HelmMail'):continue
        for node in slot.node_tree.nodes:
            if node.type!='TEX_IMAGE' or not node.image:continue
            if not Path(node.image.filepath).name.endswith('_NormalGL.png'):continue
            src=OUT/'Maps'/(key+'_NormalGL.png')
            node.image=bpy.data.images.load(str(src),check_existing=True)
            node.image.colorspace_settings.name='Non-Color'
for im in bpy.data.images:
    if im.source=='FILE' and im.filepath and not im.packed_file:
        im.filepath=bpy.path.relpath(bpy.path.abspath(im.filepath),start=str(OUT))
bpy.ops.wm.save_as_mainfile(filepath=str(LP),relative_remap=False,compress=True)
bpy.ops.object.select_all(action='DESELECT')
deps=bpy.context.evaluated_depsgraph_get()
posed=[]
for ob in list(levels[0].objects):
    source=ob.evaluated_get(deps)
    mesh=bpy.data.meshes.new_from_object(source,preserve_all_data_layers=True,depsgraph=deps)
    obj=bpy.data.objects.new(ob.name.replace('SK_PG','PG_Design'),mesh)
    root.objects.link(obj)
    obj.matrix_world=ob.matrix_world
    if ob.name=='SK_PG_Helmet_Jason':detail=obj
    posed.append(obj)
    obj.select_set(True)
bpy.context.view_layer.objects.active=posed[0]
bpy.ops.export_scene.gltf(filepath=str(OUT/'PriestessGuard_Jason_R9_DesignPose.glb'),export_format='GLB',
    use_selection=True,export_animations=False,export_skins=False,export_tangents=True)
for ob in posed:ob.select_set(False)
detail.select_set(True)
bpy.context.view_layer.objects.active=detail
# The inspection model is intentionally centered. Do not rebake this offset into the native socket.
center=sum((Vector(q) for q in detail.bound_box),Vector((0,0,0)))/8.
detail.location=-center
bpy.ops.export_scene.gltf(filepath=str(OUT/'PriestessGuard_R9_Helmet.glb'),export_format='GLB',
    use_selection=True,export_animations=False,export_skins=False,export_tangents=True)
detail.select_set(False)
rig.data.pose_position='REST'
rig.hide_set(False)
bpy.context.view_layer.update()
for ob in [rig,*levels[0].objects]:ob.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.export_scene.gltf(filepath=str(OUT/'PriestessGuard_Jason_R9_LOD0.glb'),export_format='GLB',
    use_selection=True,export_animations=False,export_skins=True,export_all_influences=True,export_tangents=True)
print('Packed LOD0',flush=True)
