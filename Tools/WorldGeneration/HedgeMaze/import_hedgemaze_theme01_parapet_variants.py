"""UE 5.8 Headless Importer — HedgeMaze Theme Room #1 Parapet Cover Variants (V1-V4):
Imports the 4 secondary-developed chest-high skull-niche parapet cover variants into
/Game/Dungeons/HedgeMaze/MeshesTheme01/ with:
  - Category A Nanite ON (PERCENT_TRIANGLES=0.30, explicit_tangents=True)
  - CTF_USE_COMPLEX_AS_SIMPLE exact ADS combat coping collision
  - Zero new textures / 0 MB extra VRAM (reuses MI_HM_T1_OssuaryGateWall, M_HM_V8_ForgedGothicIron, M_HM_V11_NaturalVineBark)
  - Guaranteed Nanite + ISM usage flags on every bound material
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_DIR     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshyTheme01/Repaired")
PKG_MAT     = "/Game/Dungeons/HedgeMaze/Materials"
PKG_MESH    = "/Game/Dungeons/HedgeMaze/MeshesTheme01"
RECEIPT_OUT = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-Theme01_Ossuary/theme01_parapet_variants_import_receipt.json")
RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed       = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def get_base_material(mat_iface: u.MaterialInterface) -> u.Material | None:
    cur = mat_iface
    for _ in range(8):
        if isinstance(cur, u.Material):
            return cur
        if isinstance(cur, u.MaterialInstance):
            cur = cur.get_editor_property("parent")
        else:
            break
    return None


def ensure_nanite_ism_ready(mat_iface: u.MaterialInterface) -> dict:
    base = get_base_material(mat_iface)
    changed = False
    if base is not None:
        for flag in ("used_with_nanite", "used_with_instanced_static_meshes"):
            try:
                cur_val = bool(base.get_editor_property(flag))
            except Exception:
                cur_val = False
            if not cur_val:
                if set_prop_safe(base, flag, True):
                    changed = True
        if changed:
            ed.recompile_material(base)
            base.modify()
            lib.save_loaded_asset(base, False)
            print(f"[MAT-FLAG] Enabled Nanite+ISM & recompiled: {base.get_path_name()}")
    return {
        "material": mat_iface.get_path_name(),
        "base_material": base.get_path_name() if base else None,
        "flags_updated": changed,
    }


def import_variant_mesh(fbx_name: str, asset_name: str, mat_stone, mat_iron, mat_vine) -> dict:
    lib.make_directory(PKG_MESH)
    src = SRC_DIR / fbx_name
    if not src.exists():
        raise FileNotFoundError(str(src))

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.one_convex_hull_per_ucx = True
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = PKG_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{PKG_MESH}/{asset_name}")
    slot_bindings = []
    num_slots = len(sm.static_materials)
    for si in range(max(1, num_slots)):
        slot_name = str(sm.static_materials[si].material_slot_name) if si < num_slots else ""
        low = slot_name.lower()
        if "iron" in low:
            chosen = mat_iron
        elif "vine" in low or "bark" in low:
            chosen = mat_vine
        else:
            chosen = mat_stone
        sm.set_material(si, chosen)
        slot_bindings.append({"slot": si, "slot_name": slot_name, "material": chosen.get_path_name()})

    # Strict Category A Nanite (opaque sculpted stonework >=19K verts, no POM)
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = True
    set_prop_safe(ns, "fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
    set_prop_safe(ns, "fallback_percent_triangles", 0.30)
    set_prop_safe(ns, "explicit_tangents", True)
    sm.set_editor_property("nanite_settings", ns)

    # Exact ADS combat cover collision (zero invisible air-wall above coping or notched breaches!)
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    sm.modify()
    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    info = {
        "asset_path": f"{PKG_MESH}/{asset_name}",
        "source_fbx": str(src),
        "size_cm": [round(float(b.max.x - b.min.x), 1), round(float(b.max.y - b.min.y), 1), round(float(b.max.z - b.min.z), 1)],
        "min_z_cm": round(float(b.min.z), 2),
        "nanite_enabled": bool(sm.get_editor_property("nanite_settings").enabled),
        "collision_trace_flag": str(sm.get_editor_property("body_setup").get_editor_property("collision_trace_flag")),
        "material_slots": num_slots,
        "slot_bindings": slot_bindings,
    }
    print(f"[PARAPET-UE] {asset_name:52s} | size={info['size_cm']} minZ={info['min_z_cm']} nanite={info['nanite_enabled']} slots={num_slots}")
    return info


def main():
    mat_stone = must_load(f"{PKG_MAT}/MI_HM_T1_OssuaryGateWall")
    mat_iron  = must_load(f"{PKG_MAT}/M_HM_V8_ForgedGothicIron")
    mat_vine  = must_load(f"{PKG_MAT}/M_HM_V11_NaturalVineBark")

    mat_audit = [
        ensure_nanite_ism_ready(mat_stone),
        ensure_nanite_ism_ready(mat_iron),
        ensure_nanite_ism_ready(mat_vine),
    ]

    variants = [
        ("ossuary_parapet_v1", "SM_HM_T1_OssuaryParapetCover_V1_MirrorRuined.fbx",      "SM_HM_T1_OssuaryParapetCover_V1_MirrorRuined"),
        ("ossuary_parapet_v2", "SM_HM_T1_OssuaryParapetCover_V2_DualPierIntact.fbx",    "SM_HM_T1_OssuaryParapetCover_V2_DualPierIntact"),
        ("ossuary_parapet_v3", "SM_HM_T1_OssuaryParapetCover_V3_DoubleBreachRuin.fbx",  "SM_HM_T1_OssuaryParapetCover_V3_DoubleBreachRuin"),
        ("ossuary_parapet_v4", "SM_HM_T1_OssuaryParapetCover_V4_VineCrestIronFence.fbx","SM_HM_T1_OssuaryParapetCover_V4_VineCrestIronFence"),
    ]

    meshes = {}
    for key, fbx_name, asset_name in variants:
        meshes[key] = import_variant_mesh(fbx_name, asset_name, mat_stone, mat_iron, mat_vine)

    receipt = {
        "theme": "HM_Theme_Ossuary",
        "feature": "ParapetCover_5Variant_System_V1_to_V4",
        "material_audit": mat_audit,
        "meshes": meshes,
    }
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-PARAPET-UE] Wrote receipt -> {RECEIPT_OUT}")


if __name__ == "__main__":
    main()
