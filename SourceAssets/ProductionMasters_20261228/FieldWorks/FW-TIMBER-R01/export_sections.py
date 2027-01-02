"""Re-export the approved poplar cuts without changing their weld or diagonal choices."""
from pathlib import Path
import bpy,json
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'Delivery';OUT.mkdir(exist_ok=False)
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'MatchedTreeSections.blend'),load_ui=False,use_scripts=False)
report={}
for variant in 'ABCD':
    for upper in (False,True):
        name=('SM_CutUpper_'if upper else 'SM_CutStump_')+variant
        obj=bpy.data.objects[name]
        bpy.ops.object.select_all(action='DESELECT')
        obj.hide_set(False);obj.select_set(True);bpy.context.view_layer.objects.active=obj
        bpy.ops.export_scene.fbx(filepath=str(OUT/(name+'.fbx')),use_selection=True,object_types={'MESH'},
            apply_unit_scale=True,axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE')
        caps=[v.co.z for f in obj.data.polygons if obj.data.materials[f.material_index].name=='CutEndGrain' for v in (obj.data.vertices[i] for i in f.vertices)]
        if not caps or max(abs(z-.42)for z in caps)>1e-5:raise RuntimeError(name+' invalid cap plane')
        report[name]=dict(triangles=sum(len(f.vertices)-2 for f in obj.data.polygons),
            materials=[m.name for m in obj.data.materials],cut_height_cm=42,upper=upper,dimensions_m=list(obj.dimensions))
(OUT/'authoring.json').write_text(json.dumps(report,indent=2),'utf-8')
