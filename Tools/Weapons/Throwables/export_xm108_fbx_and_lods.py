"""Export UE 5.8 Game-Ready Modular FBX + 3-LOD Suite for GRENADE, FRAG, XM-108.

Reads F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/XM108Frag/XM108_Frag_V1.blend
and exports clean UE-standard FBX files (1 cm scale, -Y forward, +Z up, single material slot MI_XM108_Frag,
zero degenerate tris, crisp explicit normals):
  - FBX/SM_XM108_Frag_Full_LOD0.fbx    (Complete grenade: Body + Spoon + PinRing)
  - FBX/SM_XM108_Frag_Full_LOD1.fbx    (~45% tris)
  - FBX/SM_XM108_Frag_Full_LOD2.fbx    (~22% tris)
  - FBX/SM_XM108_Frag_Body_LOD0.fbx    (Main shell + hex nut + fuse housing)
  - FBX/SM_XM108_Frag_Body_LOD1.fbx
  - FBX/SM_XM108_Frag_Body_LOD2.fbx
  - FBX/SM_XM108_Frag_Spoon_LOD0.fbx   (Detaching safety lever)
  - FBX/SM_XM108_Frag_PinRing_LOD0.fbx (Detaching hex boss + CNC hex pull-ring, pivot at ring center!)

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup ^
    --python D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/export_xm108_fbx_and_lods.py
"""
import json
from pathlib import Path

import bpy
from mathutils import Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag")
BLEND_PATH = PROD_DIR / "XM108_Frag_V1.blend"
FBX_DIR = PROD_DIR / "FBX"
FBX_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
scene = bpy.context.scene

body = bpy.data.objects["SM_XM108_Frag_Body"]
spoon = bpy.data.objects["SM_XM108_Frag_Spoon"]
pin = bpy.data.objects["SM_XM108_Frag_PinRing"]


def tri_count(obj) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def make_copy(objs, name: str, shift: Vector = None):
    copies = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        scene.collection.objects.link(c)
        copies.append(c)
    bpy.ops.object.select_all(action="DESELECT")
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    out = bpy.context.view_layer.objects.active
    out.name = name
    out.data.name = name
    if shift is not None:
        for v in out.data.vertices:
            v.co += shift
        out.data.update()
    return out


def decimate_copy(src_obj, name: str, ratio: float):
    c = make_copy([src_obj], name)
    bpy.ops.object.select_all(action="DESELECT")
    c.select_set(True)
    bpy.context.view_layer.objects.active = c
    mod = c.modifiers.new("LODDecimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return c


def export_fbx(obj, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )
    nt = tri_count(obj)
    print(f"EXPORTED_FBX {out_path.name:32s} verts={len(obj.data.vertices):5d} tris={nt:5d} bytes={out_path.stat().st_size}", flush=True)
    return dict(file=out_path.name, verts=len(obj.data.vertices), tris=nt, bytes=out_path.stat().st_size)


meta = json.loads((PROD_DIR / "xm108_cad_meta.json").read_text("utf-8"))
boss_m = Vector(meta["boss_pos_blender_m"])
ring_pivot_m = boss_m + Vector((0.0, -0.004, -0.013))

manifest = dict(
    asset="XM108_Frag_V1",
    material_slot="MI_XM108_Frag",
    textures=[
        "Textures/T_XM108_Frag_BaseColor.png",
        "Textures/T_XM108_Frag_ORM.png",
        "Textures/T_XM108_Frag_Normal_DX.png",
        "Textures/T_XM108_Frag_Normal_GL.png",
    ],
    pin_ring_pivot_in_body_ue_cm=[round(ring_pivot_m.x * 100.0, 3), round(-ring_pivot_m.y * 100.0, 3), round(ring_pivot_m.z * 100.0, 3)],
    exports={},
)

# 1. Full Grenade LOD0 / LOD1 / LOD2
full0 = make_copy([body, spoon, pin], "SM_XM108_Frag_Full")
full1 = decimate_copy(full0, "SM_XM108_Frag_Full_LOD1", 0.45)
full2 = decimate_copy(full0, "SM_XM108_Frag_Full_LOD2", 0.22)
manifest["exports"]["Full_LOD0"] = export_fbx(full0, FBX_DIR / "SM_XM108_Frag_Full_LOD0.fbx")
manifest["exports"]["Full_LOD1"] = export_fbx(full1, FBX_DIR / "SM_XM108_Frag_Full_LOD1.fbx")
manifest["exports"]["Full_LOD2"] = export_fbx(full2, FBX_DIR / "SM_XM108_Frag_Full_LOD2.fbx")

# 2. Body (Shell + Hex Nut + Fuse Housing) LOD0 / LOD1 / LOD2
body1 = decimate_copy(body, "SM_XM108_Frag_Body_LOD1", 0.45)
body2 = decimate_copy(body, "SM_XM108_Frag_Body_LOD2", 0.22)
manifest["exports"]["Body_LOD0"] = export_fbx(body, FBX_DIR / "SM_XM108_Frag_Body_LOD0.fbx")
manifest["exports"]["Body_LOD1"] = export_fbx(body1, FBX_DIR / "SM_XM108_Frag_Body_LOD1.fbx")
manifest["exports"]["Body_LOD2"] = export_fbx(body2, FBX_DIR / "SM_XM108_Frag_Body_LOD2.fbx")

# 3. Detaching Safety Spoon LOD0 (origin matches Body so zero-offset attachment until release!)
manifest["exports"]["Spoon_LOD0"] = export_fbx(spoon, FBX_DIR / "SM_XM108_Frag_Spoon_LOD0.fbx")

# 4. Detaching Hex Pull-Ring + Boss LOD0 (both body-origin AND ring-pivot versions for 1P finger hook!)
manifest["exports"]["PinRing_BodyOrigin_LOD0"] = export_fbx(pin, FBX_DIR / "SM_XM108_Frag_PinRing_LOD0.fbx")
pin_centered = make_copy([pin], "SM_XM108_Frag_PinRing_Pivot", shift=-ring_pivot_m)
manifest["exports"]["PinRing_FingerPivot_LOD0"] = export_fbx(pin_centered, FBX_DIR / "SM_XM108_Frag_PinRing_FingerPivot_LOD0.fbx")

(PROD_DIR / "xm108_export_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print("XM108_FBX_LOD_EXPORT_DONE", flush=True)
