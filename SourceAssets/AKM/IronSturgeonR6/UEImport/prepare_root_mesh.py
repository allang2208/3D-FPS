"""Write the art mesh in the existing SovietFab AKM's WPN_root frame."""
import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


def prepare(source, destination, smoothing_groups=False):
    destination.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source), use_custom_normals=True)
    obj, = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    # The WPN_root-weighted art in AKMSoviet20260911/build.py simplifies to rest @ xf.
    donor_to_root = Matrix.Translation((.0008, -.066, .014)) @ Matrix.Scale(.985, 4)
    obj.data.transform(donor_to_root @ obj.matrix_world)
    # Use native UE centimetres for the GPU mesh, as for the other AKM attachments.
    # The component cancels the FBX bone scale; the asset retains its authored detail.
    coordinates = [(100*p.co.x, -100*p.co.y, 100*p.co.z) for p in obj.data.vertices]
    obj.matrix_world = Matrix.Identity(4)
    obj.name = obj.data.name = "SM_AKM_RedRidge_Exterior"
    # Only geometry and slot names are consumed by the UE FBX importer.
    for mat in obj.data.materials:
        if mat.node_tree:
            mat.node_tree.nodes.clear()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    result = destination / (obj.name + ".fbx")
    bpy.ops.export_scene.fbx(filepath=str(result), use_selection=True, object_types={"MESH"},
                             axis_forward="-Y", axis_up="Z", bake_anim=False, use_tspace=True,
                             mesh_smooth_type="FACE" if smoothing_groups else "OFF")
    bounds = [[op(p[axis] for p in coordinates) for axis in range(3)] for op in (min,max)]
    receipt = {
        "asset": "/Game/Weapons/AKMIronSturgeon/R6/" + obj.name,
        "source": source.name, "root_local_fbx": result.name,
        "authored_donor": "SourceAssets/AKMSoviet20260911/SourceInspect.blend",
        "runtime_rifle": "/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative",
        "socket": "WPN_root", "component_relative_transform": "identity pose; reciprocal of component-space root scale",
        "donor_to_blender_root": [list(v) for v in donor_to_root],
        "donor_to_ue_axes": ["+X","-Y","+Z"],
        "root_units": "Native UE centimetres; the component cancels the SovietFab bone scale",
        "fbx_vertex_unit_compensation": 1., "ue_fbx_uniform_scale": 1.,
        "expected_ue_mesh_bounds_local": bounds,
        "source_slots": [m.name for m in obj.data.materials],
    }
    (destination / "root_transform.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--smoothing-groups",action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    prepare(args.source,args.destination,args.smoothing_groups)
