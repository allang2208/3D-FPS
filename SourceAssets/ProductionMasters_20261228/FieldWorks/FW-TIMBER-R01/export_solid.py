"""Rebake the closed logs, then retain the author's exact cap tessellation."""
import json,runpy
from pathlib import Path
import bpy,bmesh
ROOT=Path(__file__).resolve().parent
runpy.run_path(str(ROOT/'repair_solid_logs.py'),run_name='__main__')
OUT=ROOT/'SolidRepair/Delivery'
report=json.loads((OUT/'authoring.json').read_bytes())
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'Approved/SolidTimber_Editable.blend'),load_ui=False,use_scripts=False)
for material in ('TimberSolidBark','TimberSolidEndGrain'):
    for node in bpy.data.materials[material].node_tree.nodes:
        if node.type!='TEX_IMAGE' or not node.image:continue
        image=node.image
        name=image.name.removesuffix('.png')+'.png'
        local=(ROOT if name=='cut_surface_reference.png' else OUT)/name
        if not local.is_file():raise FileNotFoundError(local)
        color=image.colorspace_settings.name
        node.image=bpy.data.images.load(str(local),check_existing=False)
        node.image.colorspace_settings.name=color
for name,expected in report['meshes'].items():
    obj=bpy.data.objects[name]
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    volume=bm.calc_volume(signed=True)
    n=sum(len(face.verts)-2 for face in bm.faces)
    edges=sum(e.is_boundary for e in bm.edges)
    bm.free()
    if (abs(volume-expected['signed_volume_m3'])>1e-7 or n!=expected['triangles'] or edges or
            any(abs(v-w)>1e-6 for v,w in zip(obj.dimensions,expected['dimensions_m']))):
        raise ValueError('Mother and approved cut disagree: '+name)
    bpy.ops.object.select_all(action='DESELECT')
    obj.hide_set(False);obj.select_set(True);bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(OUT/(name+'.fbx')),use_selection=True,object_types={'MESH'},
        apply_unit_scale=True,axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE')
