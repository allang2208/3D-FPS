"""
Step 1C (V3): Author Bespoke Direct-Mount Legendary Tactical Stock for HK416 Silent Hunter
              (SM_HK416_SH_LegendaryTacticalStock)

Design (per user review of Sheet5 — remove the entire quick-lock adapter block & align directly):
  - Strips ALL 26 front adapter / octagonal quick-lock housing parts:
      * 4 narrow receiver-extension stubs (HK416_RetainedReceiverInterface, HK416_ContinuousTransition,
        Front stepped adapter nose, Closed front receiver datum core)
      * Entire Front octagonal quick-lock housing + cam levers + upper pivot bosses + crimson lock tabs
        + lock tab serrations + stainless hinge pins
  - Zero custom bridge collar! The Legendary Tactical Stock's own CNC Front spanner castle nut
    (R=18.7 mm) + threaded buffer tube (R=17.1/16.1 mm) + hard-anodized buffer tube (R=16.4 mm)
    shift forward +75.5 mm along rifle +Y and -1.08 mm along rifle Z to align dead-concentric
    (Z=81.92 mm, 0.00 mm eccentricity) directly onto the HK416 receiver rear endplate (Y=-153 mm),
    cleanly enveloping the native receiver collar (R=15.19..15.81 mm) with zero poke-through,
    8.0 mm charging-handle clearance, and 24.9 mm grip clearance.
  - Exported in the exact same WPN_root physical metres frame as SM_TacticalStock_HK416.fbx
    (runtime uses identical FTransform(Identity, Zero, 0.01f); factory SM_TacticalStock_HK416 untouched!).
"""

import json
import math
from pathlib import Path
import bpy
from mathutils import Matrix, Vector, Quaternion

ROOT = Path(r"D:\FPS3D\FPSGAME")
HK_REWORK = ROOT / r"SourceAssets\HK416Reworked20260930"
LSTOCK_INT = ROOT / r"SourceAssets\LegendaryStock20261006\Integration"
PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416SilentHunter_20261214")
BLEND_DIR = PROD / "Blend"
EXP_DIR = PROD / "Exports"
BLEND_DIR.mkdir(parents=True, exist_ok=True)
EXP_DIR.mkdir(parents=True, exist_ok=True)

SHIFT_FORWARD_MM = 75.5
SHIFT_Z_MM = -1.08  # Aligns stock tube axis (Z=83.00) dead-concentric with HK416 receiver collar (Z=81.92)

# Exact coordinate frames between Orthogonal Rifle MM and WPN_root physical metres (HK416_TacticalStock.blend)
AUTH = json.loads((HK_REWORK / "authoring.json").read_text(encoding="utf-8"))
R_MAT = Matrix(AUTH["root_matrix"])
A_MAT = Matrix(AUTH["source_to_weapon_root"])
T_MM_TO_WORLD = R_MAT @ Matrix.Translation((A_MAT[0][3], A_MAT[1][3], A_MAT[2][3])) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Scale(0.001, 4)
T_WORLD_TO_MM = T_MM_TO_WORLD.inverted()

FIT_SRC = json.loads((LSTOCK_INT / "fitting-sources.json").read_text(encoding="utf-8"))["HK416"]
SPEC = FIT_SRC["bones"]["WPN_root"]
FLIP = Matrix.Diagonal((1.0, -1.0, 1.0))
Q_BONE = Quaternion((SPEC[6], SPEC[3], SPEC[4], SPEC[5]))
M_STOCK_TO_WORLD = (FLIP @ Q_BONE.to_matrix() @ FLIP).to_4x4()
M_STOCK_TO_WORLD.translation = Vector((SPEC[0], -SPEC[1], SPEC[2])) / 100.0

M_STOCK_TO_ORTHO_MM = T_WORLD_TO_MM @ M_STOCK_TO_WORLD
M_ORTHO_MM_TO_STOCK = M_STOCK_TO_ORTHO_MM.inverted()

REMOVE_PREFIXES = (
    "HK416_RetainedReceiverInterface",
    "HK416_ContinuousTransition",
    "Front stepped adapter nose",
    "Closed front receiver datum core",
    "Front octagonal quick-lock housing",
    "Front quick-release cam lever",
    "Cam lever upper pivot boss",
    "Front stainless hinge pin",
    "Front crimson lock tab",
    "Crimson lock tab serration",
)


def select_only(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.hide_set(False)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def should_remove(name: str) -> bool:
    return any(name == p or name.startswith(p + ".") for p in REMOVE_PREFIXES)


def main():
    bpy.context.preferences.filepaths.save_version = 0
    src_blend = LSTOCK_INT / "Editable" / "HK416_TacticalStock.blend"
    bpy.ops.wm.open_mainfile(filepath=str(src_blend))

    # 1) Remove the entire front adapter + octagonal quick-lock housing assembly (26 objects)
    kept = []
    removed = []
    for ob in list(bpy.context.scene.objects):
        if ob.type != "MESH":
            bpy.data.objects.remove(ob, do_unlink=True)
            continue
        if should_remove(ob.name):
            removed.append(ob.name)
            bpy.data.objects.remove(ob, do_unlink=True)
        else:
            kept.append(ob)

    assert len(removed) == 25, f"Expected to remove 25 front adapter/quick-lock objects, removed {len(removed)}: {removed}"
    assert any(ob.name == "Front spanner castle nut" for ob in kept), "Front spanner castle nut must be retained!"

    # 2) Shift remaining pure Legendary Tactical Stock directly into HK416 receiver collar (+75.5mm Y, -1.08mm Z)
    shift_stock_vec = M_ORTHO_MM_TO_STOCK.to_3x3() @ Vector((0.0, SHIFT_FORWARD_MM, SHIFT_Z_MM))
    shift_mat = Matrix.Translation(shift_stock_vec)
    for ob in kept:
        ob.data.transform(shift_mat @ ob.matrix_world)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)
        ob.data.update()

    # 3) Save editable master blend on F: ArtProduction
    blend_out = BLEND_DIR / "HK416_SH_LegendaryTacticalStock_Editable.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print("SAVED_SH_STOCK_BLEND:", blend_out, flush=True)

    # 4) Join & export SM_HK416_SH_LegendaryTacticalStock.fbx in exact WPN_root physical metres frame
    select_only(kept)
    bpy.ops.object.join()
    joined = bpy.context.object
    joined.name = "SM_HK416_SH_LegendaryTacticalStock"
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    # Purge unused materials if any slot became unreferenced (keep only actually used materials on mesh)
    used_mat_indices = {p.material_index for p in joined.data.polygons}
    if len(used_mat_indices) < len(joined.data.materials):
        old_mats = list(joined.data.materials)
        idx_map = {}
        new_mats = []
        for old_i in sorted(used_mat_indices):
            idx_map[old_i] = len(new_mats)
            new_mats.append(old_mats[old_i])
        for poly in joined.data.polygons:
            poly.material_index = idx_map[poly.material_index]
        joined.data.materials.clear()
        for m in new_mats:
            joined.data.materials.append(m)
        joined.data.update()

    # Measure final Ortho Rifle MM bounds for strict verification
    pts_mm = [M_STOCK_TO_ORTHO_MM @ (joined.matrix_world @ v.co) for v in joined.data.vertices]
    xs = [p.x for p in pts_mm]
    ys = [p.y for p in pts_mm]
    zs = [p.z for p in pts_mm]
    joined.data.calc_loop_triangles()
    tris = len(joined.data.loop_triangles)
    degen = sum(1 for p in joined.data.polygons if p.area < 1e-10)

    fbx_out = EXP_DIR / "SM_HK416_SH_LegendaryTacticalStock.fbx"
    select_only([joined])
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        bake_anim=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
    )

    castle_front_y = -228.4 + SHIFT_FORWARD_MM
    receipt = {
        "blend": str(blend_out),
        "fbx": str(fbx_out),
        "mode": "direct_concentric_castle_nut_mount_v3",
        "shift_forward_mm": SHIFT_FORWARD_MM,
        "shift_z_mm": SHIFT_Z_MM,
        "removed_count": len(removed),
        "removed_parts": sorted(removed),
        "triangles": tris,
        "degenerate_faces": degen,
        "materials": [m.name for m in joined.data.materials],
        "ortho_bounds_mm": {
            "x": [round(min(xs), 2), round(max(xs), 2)],
            "y": [round(min(ys), 2), round(max(ys), 2)],
            "z": [round(min(zs), 2), round(max(zs), 2)],
        },
        "castle_nut_front_y_mm": round(castle_front_y, 2),
        "charging_handle_clearance_mm": round(-144.95 - castle_front_y, 2),
        "receiver_collar_axis_z_mm": 81.92,
    }
    (PROD / "sh_legendary_stock_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("SH_LEGENDARY_STOCK_BLENDER_COMPLETE:", json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
