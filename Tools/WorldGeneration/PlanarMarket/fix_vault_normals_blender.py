"""Fixes inverted upward-pointing (+Z) vault/dome ceiling shell normals in all 7 PlanarMarket
Dome & Vault FBX modules so UE 5.8 single-sided meshes render 100% visible downward-facing
cathedral stone ceilings and bounce full Lumen GI!

Root cause caught by UE 5.8 D3D12 visual audit:
  Blender Cycles renders two-sided by default, masking that `bmesh.ops.recalc_face_normals`
  flipped open single-sided `MI_PM_V32_Vault_Ashlar` shell webs upward (+Z) instead of
  downward (-Z into the hall), causing 100% backface culling in UE5!
"""
from __future__ import annotations

from pathlib import Path
import bpy
import bmesh

FBX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32/04_Architecture/FBX_UE5")

TARGETS = [
    "SM_PM_Dome_Std16x16.fbx",
    "SM_PM_Dome_Star16x16.fbx",
    "SM_PM_Vault_End16x8.fbx",
    "SM_PM_Vault_Side1F_8x8.fbx",
    "SM_PM_Vault_Side2FIn_8x8.fbx",
    "SM_PM_Vault_Side2FOut_8x8.fbx",
    "SM_PM_Vault_Transept2F_8x16.fbx",
]


def fix_one(fbx_path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh in {fbx_path}")

    flipped_vault = 0
    flipped_oculus = 0
    for obj in meshes:
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bm.normal_update()

        mat_names = [m.name if m else "" for m in me.materials]
        for f in bm.faces:
            mname = mat_names[f.material_index] if f.material_index < len(mat_names) else ""
            if "Vault_Ashlar" in mname:
                # Vault & dome ceiling webs MUST face downward (-Z) into the cathedral interior!
                if f.normal.z > 0.0:
                    f.normal_flip()
                    flipped_vault += 1
            elif "StarOculusGlow" in mname:
                # Central star skylight cap/drum MUST face inward/downward into the cathedral!
                ctr = f.calc_center_median()
                inward_dot = f.normal.x * (-ctr.x) + f.normal.y * (-ctr.y) + f.normal.z * (-1.0)
                if f.normal.z > 0.15 or (abs(f.normal.z) <= 0.15 and inward_dot < 0.0):
                    f.normal_flip()
                    flipped_oculus += 1

        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        me.update()

    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
    )

    # Re-import verification!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    up_after = 0
    dn_after = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        me = obj.data
        for p in me.polygons:
            mname = me.materials[p.material_index].name if p.material_index < len(me.materials) and me.materials[p.material_index] else ""
            if "Vault_Ashlar" in mname:
                if p.normal.z > 0.05:
                    up_after += 1
                elif p.normal.z < -0.05:
                    dn_after += 1
    print(f"[FIXED] {fbx_path.name:36s} flipped_vault={flipped_vault:4d} flipped_oculus={flipped_oculus:3d} verify_up={up_after} verify_dn={dn_after}", flush=True)
    if up_after != 0 or dn_after == 0:
        raise RuntimeError(f"Normal verification failed on {fbx_path.name}: up={up_after} dn={dn_after}")


def main():
    for name in TARGETS:
        fix_one(FBX_DIR / name)
    print("ALL_7_VAULT_NORMALS_FIXED_OK", flush=True)


if __name__ == "__main__":
    main()
