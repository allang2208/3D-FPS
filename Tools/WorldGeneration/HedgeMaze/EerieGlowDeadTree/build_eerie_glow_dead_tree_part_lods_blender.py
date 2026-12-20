"""Blender LOD1/LOD2 (50 % / 25 % collapse decimate) for the eerieGlowDeadTree swaying chain & bell parts.
Input: EerieGlowDeadTree_Master_V2.blend (parts are objects located at their pivots; mesh data relative to pivot)."""
import bpy
from pathlib import Path

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\EerieGlowDeadTree")
EXP = SRC / "Export_V2"
PARTS = ["SM_HM_EGT_ChainL", "SM_HM_EGT_ChainR", "SM_HM_EGT_BellBig", "SM_HM_EGT_BellSmallL", "SM_HM_EGT_BellSmallR"]

bpy.ops.wm.open_mainfile(filepath=str(SRC / "EerieGlowDeadTree_Master_V2.blend"))
for name in PARTS:
    src = bpy.data.objects[name]
    for lod, ratio in ((1, 0.5), (2, 0.25)):
        ob = src.copy()
        ob.data = src.data.copy()
        ob.name = f"{name}_LOD{lod}"
        bpy.context.scene.collection.objects.link(ob)
        ob.location = (0, 0, 0)
        mod = ob.modifiers.new("Dec", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier="Dec")
        path = EXP / f"{name}_LOD{lod}.fbx"
        bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, global_scale=1.0, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE",
                                 use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, path_mode="STRIP", colors_type="LINEAR")
        print(f"[LOD] {path.name} tris={sum(len(p.vertices) - 2 for p in ob.data.polygons)}", flush=True)
print("EGT_PART_LOD_FBX_OK")
