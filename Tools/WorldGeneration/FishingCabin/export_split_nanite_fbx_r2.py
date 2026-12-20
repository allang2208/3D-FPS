"""Split Mat_FC_AntiqueGlass out of the 4 verified R2 Pure-4K-PBR .blend files into separate
companion non-Nanite glass FBXs so ALL 4 hero meshes (FishingCabin, FishingCabin_Wild,
LakePier, LakePier_Wild) are 100% Opaque for full UE 5.8 Nanite!

Also exports m1m2_r2_ue_import_manifest.json with:
  - Exact UE-space KBoxElem simple colliders (Blender (x, y, z) -> UE (x, -y, z) matching
    axis_forward='-Y', axis_up='Z'!)
  - Exact opaque & glass FBX paths and ordered material slot names
  - Exact verified local bounding boxes (UE cm) for automated post-import QA!
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bmesh
import bpy

ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R2_4KPBR_20261217")
BLEND_DIR = ROOT / "Blender"
FBX_DIR = ROOT / "ArchFBX_NaniteSplit"
FBX_DIR.mkdir(parents=True, exist_ok=True)

# Exact Blender-authored KBoxElem colliders from build_fishing_cabin_m1m2_r2_hero.py
# (center_cm_blender, size_cm) — converted below to UE cm via (cx, -cy, cz)!
FL_Z = 50.0
PIER_Z = -60.0
X0, X1 = -268.0, 268.0
Y0, Y1 = -356.0, 356.0
VX1 = 490.0

CABIN_COLLIDERS_BLENDER = [
    ((0.0, 0.0, 5.0), (550.0, 730.0, 90.0)),             # Main cabin plinth & floor (top Z=50 cm)
    ((380.0, 0.0, 25.0), (222.0, 738.0, 50.0)),          # Lakeside veranda deck (top Z=50 cm)
    ((-300.0, 0.0, 18.0), (34.0, 210.0, 36.0)),          # Landward step 1 (top Z=36 cm)
    ((-333.0, 0.0, 10.0), (34.0, 210.0, 20.0)),          # Landward step 2 (top Z=20 cm)
    ((-366.0, 0.0, 2.0), (34.0, 210.0, 14.0)),           # Landward step 3 (top Z=9 cm)
    ((-330.0, -112.0, 20.0), (110.0, 26.0, 72.0)),       # Landward porch stone cheek wall -Y
    ((-330.0, 112.0, 20.0), (110.0, 26.0, 72.0)),        # Landward porch stone cheek wall +Y
    ((X0, -218.4, 180.0), (28.0, 283.2, 260.0)),         # Landward wall -Y wing (door Y in [-76.8..+76.8] OPEN!)
    ((X0, 218.4, 180.0), (28.0, 283.2, 260.0)),          # Landward wall +Y wing
    ((X1, -218.4, 180.0), (28.0, 283.2, 260.0)),         # Lakeside wall -Y wing (door Y in [-76.8..+76.8] OPEN!)
    ((X1, 218.4, 180.0), (28.0, 283.2, 260.0)),          # Lakeside wall +Y wing
    ((0.0, Y1, 180.0), (544.0, 28.0, 260.0)),            # South wall (+Y Blender -> -Y UE)
    ((0.0, Y0, 180.0), (544.0, 28.0, 260.0)),            # North wall (-Y Blender -> +Y UE)
    ((0.0, -320.0, 140.0), (200.0, 62.0, 180.0)),        # Interior hearth cheeks
    ((0.0, -412.0, 220.0), (196.0, 76.0, 640.0)),        # Exterior stone chimney stack
    ((VX1 - 14.0, -234.0, 101.0), (22.0, 236.0, 102.0)), # Veranda front rail -Y (top Z=152 cm; stair gap OPEN!)
    ((VX1 - 14.0, 234.0, 101.0), (22.0, 236.0, 102.0)),  # Veranda front rail +Y
    ((380.0, -352.0, 101.0), (206.0, 22.0, 102.0)),      # Veranda side rail -Y
    ((380.0, 352.0, 101.0), (206.0, 22.0, 102.0)),       # Veranda side rail +Y
]


def build_pier_colliders_blender():
    cols = []
    n_steps = 6
    stair_x1 = 168.0
    step_dx = stair_x1 / n_steps
    step_dz = (FL_Z - PIER_Z) / n_steps
    for si in range(n_steps):
        sx = (si + 0.5) * step_dx
        z_top = FL_Z - (si + 0.55) * step_dz + 2.4
        z_bot = PIER_Z - 20.0
        cols.append(((sx, 0.0, 0.5 * (z_top + z_bot)), (step_dx + 2.0, 200.0, z_top - z_bot)))
    cols.extend([
        ((578.0, 0.0, PIER_Z - 16.0), (824.0, 220.0, 32.0)),         # Main walkway deck (top Z=-60 cm)
        ((1118.0, 0.0, PIER_Z - 16.0), (264.0, 440.0, 32.0)),        # T-head fishing deck (top Z=-60 cm)
        ((660.0, 118.0, -96.0), (132.0, 22.0, 24.0)),                # Boat-boarding intermediate step
        ((660.0, 139.0, -124.0), (242.0, 48.0, 32.0)),               # Boat-boarding lower platform (Z=-108 cm)
        ((44.0, -104.0, 84.0), (84.0, 20.0, 102.0)),                 # Stair handrail -Y upper
        ((128.0, -104.0, 30.0), (88.0, 20.0, 102.0)),                # Stair handrail -Y lower
        ((44.0, 104.0, 84.0), (84.0, 20.0, 102.0)),                  # Stair handrail +Y upper
        ((128.0, 104.0, 30.0), (88.0, 20.0, 102.0)),                 # Stair handrail +Y lower
        ((575.0, -104.0, PIER_Z + 52.0), (814.0, 22.0, 104.0)),      # Main North rope rail (-Y Blender -> +Y UE)
        ((344.0, 104.0, PIER_Z + 52.0), (352.0, 22.0, 104.0)),       # Main South rope rail west of boat slip
        ((890.0, 104.0, PIER_Z + 52.0), (180.0, 22.0, 104.0)),       # Main South rope rail east of boat slip
        ((994.0, -122.0, PIER_Z + 52.0), (46.0, 34.0, 104.0)),       # T-head North flare rail seg 1
        ((1036.0, -156.0, PIER_Z + 52.0), (46.0, 34.0, 104.0)),      # T-head North flare rail seg 2
        ((1078.0, -190.0, PIER_Z + 52.0), (46.0, 34.0, 104.0)),      # T-head North flare rail seg 3
        ((994.0, 122.0, PIER_Z + 52.0), (46.0, 34.0, 104.0)),        # T-head South flare rail seg 1
        ((1036.0, 156.0, PIER_Z + 52.0), (46.0, 34.0, 104.0)),       # T-head South flare rail seg 2
        ((1078.0, 190.0, PIER_Z + 52.0), (46.0, 34.0, 104.0)),       # T-head South flare rail seg 3
        ((1164.0, -204.0, PIER_Z + 52.0), (156.0, 22.0, 104.0)),     # T-head North outer rail
        ((1164.0, 204.0, PIER_Z + 52.0), (156.0, 22.0, 104.0)),      # T-head South outer rail (front casting edge X=1248 OPEN!)
    ])
    return cols


PIER_COLLIDERS_BLENDER = build_pier_colliders_blender()

SPECS = [
    ("SM_FC_FishingCabin",      "SM_FC_FishingCabin_R2_Pure4KPBR.blend",      CABIN_COLLIDERS_BLENDER),
    ("SM_FC_FishingCabin_Wild", "SM_FC_FishingCabin_Wild_R2_Pure4KPBR.blend", CABIN_COLLIDERS_BLENDER),
    ("SM_FC_LakePier",          "SM_FC_LakePier_R2_Pure4KPBR.blend",          PIER_COLLIDERS_BLENDER),
    ("SM_FC_LakePier_Wild",     "SM_FC_LakePier_Wild_R2_Pure4KPBR.blend",     PIER_COLLIDERS_BLENDER),
]


def export_obj_fbx(obj, fbx_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        bake_anim=False,
        add_leaf_bones=False,
    )


def ue_bounds_cm(me) -> dict:
    if not me.vertices:
        return {"min_cm": [0, 0, 0], "max_cm": [0, 0, 0]}
    xs = [v.co.x * 100.0 for v in me.vertices]
    ys = [-v.co.y * 100.0 for v in me.vertices]  # Blender +Y -> UE -Y!
    zs = [v.co.z * 100.0 for v in me.vertices]
    return {
        "min_cm": [round(min(xs), 2), round(min(ys), 2), round(min(zs), 2)],
        "max_cm": [round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)],
    }


def split_and_export(name: str, blend_name: str, colliders_blender: list) -> dict:
    blend_path = BLEND_DIR / blend_name
    if not blend_path.is_file():
        raise FileNotFoundError(f"Missing blend file: {blend_path}")
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))

    # Locate the hero mesh object
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    obj = next((o for o in mesh_objs if o.name == name), mesh_objs[0])
    me = obj.data

    glass_slot_indices = {i for i, m in enumerate(me.materials) if m and "AntiqueGlass" in m.name}
    bm_full = bmesh.new()
    bm_full.from_mesh(me)
    bm_full.faces.ensure_lookup_table()

    has_glass = any(f.material_index in glass_slot_indices for f in bm_full.faces)

    # 1. Build 100% Opaque mesh (delete glass faces & compact material slots!)
    opaque_mats = [m for i, m in enumerate(me.materials) if i not in glass_slot_indices]
    old_to_new_opaque = {}
    new_idx = 0
    for i, m in enumerate(me.materials):
        if i not in glass_slot_indices:
            old_to_new_opaque[i] = new_idx
            new_idx += 1

    bm_op = bm_full.copy()
    del_glass = [f for f in bm_op.faces if f.material_index in glass_slot_indices]
    if del_glass:
        bmesh.ops.delete(bm_op, geom=del_glass, context="FACES")
    for f in bm_op.faces:
        f.material_index = old_to_new_opaque[f.material_index]
    # Remove isolated vertices left after face deletion
    loose_v = [v for v in bm_op.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm_op, geom=loose_v, context="VERTS")

    me_op = bpy.data.meshes.new(f"{name}_Opaque_Mesh")
    for m in opaque_mats:
        me_op.materials.append(m)
    bm_op.to_mesh(me_op)
    bm_op.free()
    me_op.update()

    obj_op = bpy.data.objects.new(name, me_op)
    bpy.context.collection.objects.link(obj_op)
    op_fbx = FBX_DIR / f"{name}_Opaque.fbx"
    export_obj_fbx(obj_op, op_fbx)
    op_tris = sum(len(p.vertices) - 2 for p in me_op.polygons)
    op_bounds = ue_bounds_cm(me_op)

    # 2. Build companion Glass mesh (if any glass faces exist)
    glass_info = None
    if has_glass:
        bm_gl = bm_full.copy()
        del_op = [f for f in bm_gl.faces if f.material_index not in glass_slot_indices]
        if del_op:
            bmesh.ops.delete(bm_gl, geom=del_op, context="FACES")
        for f in bm_gl.faces:
            f.material_index = 0
        loose_v = [v for v in bm_gl.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm_gl, geom=loose_v, context="VERTS")
        glass_mat = next(m for i, m in enumerate(me.materials) if i in glass_slot_indices)
        me_gl = bpy.data.meshes.new(f"{name}_Glass_Mesh")
        me_gl.materials.append(glass_mat)
        bm_gl.to_mesh(me_gl)
        bm_gl.free()
        me_gl.update()

        obj_gl = bpy.data.objects.new(f"{name}_Glass", me_gl)
        bpy.context.collection.objects.link(obj_gl)
        gl_fbx = FBX_DIR / f"{name}_Glass.fbx"
        export_obj_fbx(obj_gl, gl_fbx)
        gl_tris = sum(len(p.vertices) - 2 for p in me_gl.polygons)
        glass_info = {
            "mesh_name": f"{name}_Glass",
            "fbx": str(gl_fbx),
            "triangles": gl_tris,
            "materials": [glass_mat.name],
            "ue_bounds_cm": ue_bounds_cm(me_gl),
        }

    bm_full.free()

    # Convert colliders to UE cm (X -> X, Y -> -Y, Z -> Z matching axis_forward='-Y', axis_up='Z'!)
    ue_colliders = [
        {
            "center": [round(float(c[0]), 2), round(float(-c[1]), 2), round(float(c[2]), 2)],
            "size": [round(float(s[0]), 2), round(float(s[1]), 2), round(float(s[2]), 2)],
        }
        for c, s in colliders_blender
    ]

    info = {
        "mesh_name": name,
        "opaque_fbx": str(op_fbx),
        "opaque_triangles": op_tris,
        "opaque_materials": [m.name for m in opaque_mats],
        "ue_bounds_cm": op_bounds,
        "colliders_ue": ue_colliders,
        "glass": glass_info,
    }
    print(
        f"[SPLIT] {name:24s} | opaque_tris={op_tris:6d} slots={len(opaque_mats):2d} "
        f"| glass_tris={glass_info['triangles'] if glass_info else 0:3d} "
        f"| colliders={len(ue_colliders):2d} | bounds_Z={op_bounds['min_cm'][2]}..{op_bounds['max_cm'][2]} cm",
        flush=True,
    )
    return info


def main():
    out = {"root": str(ROOT), "textures_4k": str(ROOT / "Textures4K"), "meshes": {}}
    for name, bname, cols in SPECS:
        out["meshes"][name] = split_and_export(name, bname, cols)
    manifest_p = ROOT / "m1m2_r2_ue_import_manifest.json"
    manifest_p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] Wrote {manifest_p}", flush=True)


if __name__ == "__main__":
    main()
