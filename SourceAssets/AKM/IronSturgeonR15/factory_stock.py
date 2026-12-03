"""Extract the AKM's original wooden stock section in its native WPN_root frame."""
from pathlib import Path
import sys

import bmesh
import bpy


def export_stock(destination):
    sources = Path(__file__).resolve().parents[2]
    bpy.ops.wm.open_mainfile(filepath=str(sources / "SkeletonStock20260912/AKM_StockSections_Editable.blend"))
    rig = bpy.data.objects["SK_M4_Infima"]
    gun = bpy.data.objects["AKM_Soviet_Native"]
    evaluated = gun.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True,
                                           depsgraph=bpy.context.evaluated_depsgraph_get())
    root = rig.matrix_world @ rig.pose.bones["WPN_root"].matrix
    mesh.transform(root.inverted() @ evaluated.matrix_world)
    slot = next(i for i, mat in enumerate(mesh.materials) if mat.name.startswith("M_AKM_FactoryStock"))
    edit = bmesh.new()
    edit.from_mesh(mesh)
    bmesh.ops.delete(edit, geom=[f for f in edit.faces if f.material_index != slot], context="FACES")
    edit.to_mesh(mesh)
    edit.free()
    mesh.materials.clear()
    mesh.materials.append(bpy.data.materials.new("RedRidgeFactoryWood"))
    for poly in mesh.polygons:
        poly.material_index = 0
    mesh.update()
    obj = bpy.data.objects.new("SM_AKM_RedRidge_FactoryWoodStock", mesh)
    mesh.name = obj.name
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(destination), use_selection=True, object_types={"MESH"},
                             axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True,
                             bake_anim=False, path_mode="RELATIVE")


if __name__ == "__main__":
    export_stock(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
