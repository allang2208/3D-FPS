"""Headless UE 5.8 V2 import for 「诡异的幽光枯树 (`eerieGlowDeadTree`)」 chain fix + hanging-part physics.

  - Re-imports Meshes/SM_HM_EGT_HollowTree from Export_V2 (floating chain/cloth scraps removed, chains & bells split out),
    keeping Nanite ON, fallback_relative_error 1.5, the same 2 analytical KBoxElems and M_HM_EGT_HollowTree.
  - Imports the swaying parts (pivot = hanging point) as Non-Nanite static meshes with 3 auto LODs, no collision,
    sharing M_HM_EGT_HollowTree (+0 new textures):
      SM_HM_EGT_ChainL / ChainR / BellBig / BellSmallL / BellSmallR
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261218-EerieGlowDeadTree")
MAN = json.loads((PROD / "ue_export_manifest_v2.json").read_text(encoding="utf-8"))
RECEIPT = PROD / "ue5_import_receipt_v2.json"
DST_MESH = "/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes"
MAT = "/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Materials/M_HM_EGT_HollowTree"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
EAL = u.EditorAssetLibrary
ATS = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def fbx_options(nanite):
    o = u.FbxImportUI()
    o.import_mesh = True
    o.import_textures = False
    o.import_materials = False
    o.import_as_skeletal = False
    o.automated_import_should_detect_type = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    d = o.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = False
    d.build_nanite = nanite
    d.generate_lightmap_u_vs = nanite
    d.convert_scene = True
    d.convert_scene_unit = False
    d.import_uniform_scale = 100.0
    d.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    d.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    return o


def import_mesh(fbx, name, nanite):
    pkg = f"{DST_MESH}/{name}"
    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)
    t = u.AssetImportTask()
    t.filename = fbx
    t.destination_path = DST_MESH
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    t.save = False
    t.options = fbx_options(nanite)
    ATS.import_asset_tasks([t])
    sm = u.load_asset(pkg)
    if not sm:
        raise RuntimeError(f"import failed {pkg}")
    return sm, pkg


def bounds(sm):
    b = sm.get_bounds()
    return ([round(float(b.origin.x - b.box_extent.x), 2), round(float(b.origin.y - b.box_extent.y), 2), round(float(b.origin.z - b.box_extent.z), 2)],
            [round(float(b.box_extent.x * 2), 2), round(float(b.box_extent.y * 2), 2), round(float(b.box_extent.z * 2), 2)])


def main():
    t0 = time.time()
    mat = u.load_asset(MAT)
    assert mat, "tree material missing"
    # ---- tree ----
    sm, pkg = import_mesh(MAN["tree_fbx"], "SM_HM_EGT_HollowTree", True)
    sm.modify()
    for i in range(len(sm.get_editor_property("static_materials"))):
        sm.set_material(i, mat)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    try:
        ns.set_editor_property("explicit_tangents", True)
    except Exception:
        pass
    ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.RELATIVE_ERROR)
    ns.set_editor_property("fallback_relative_error", 1.5)
    SM_SUB.set_nanite_settings(sm, ns, apply_changes=True)
    SM_SUB.remove_collisions(sm)
    body = sm.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    agg = body.get_editor_property("agg_geom")
    boxes = []
    for cx, cy, cz, hx, hy, hz in MAN["collision_boxes_cm"]:
        b = u.KBoxElem()
        b.set_editor_property("center", u.Vector(cx, cy, cz))
        b.set_editor_property("x", hx * 2.0)
        b.set_editor_property("y", hy * 2.0)
        b.set_editor_property("z", hz * 2.0)
        boxes.append(b)
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    sm.set_editor_property("body_setup", body)
    sm.modify()
    try:
        sm.post_edit_change()  # in a live editor the BodySetup must be rebuilt before the count is visible
    except Exception:
        pass
    EAL.save_loaded_asset(sm, False)
    mn, sz = bounds(sm)
    assert 290 <= sz[2] <= 310 and -2 <= mn[2] <= 2, f"tree bounds {mn} {sz}"
    cols = int(SM_SUB.get_simple_collision_count(sm))
    if cols != 2:
        cols = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))
    assert cols == 2, f"tree simple collision boxes = {cols}"
    tree_info = {"asset": pkg, "nanite": True, "fallback_tris": int(sm.get_num_triangles(0)), "size_cm": sz, "min_cm": mn}
    print(f"[MESH] {pkg} {tree_info}", flush=True)

    # ---- swaying parts ----
    parts = []
    for p in MAN["parts"]:
        sm, pkg = import_mesh(p["fbx"], p["name"], False)
        sm.modify()
        for i in range(len(sm.get_editor_property("static_materials"))):
            sm.set_material(i, mat)
        SM_SUB.remove_collisions(sm)
        opts = u.EditorScriptingMeshReductionOptions()
        opts.auto_compute_lod_screen_size = True
        settings = []
        for pct in (1.0, 0.5, 0.25):
            s = u.EditorScriptingMeshReductionSettings()
            s.percent_triangles = pct
            settings.append(s)
        opts.reduction_settings = settings
        nl = SM_SUB.set_lods(sm, opts)
        sm.modify()
        EAL.save_loaded_asset(sm, False)
        mn, sz = bounds(sm)
        lod_tris = [int(sm.get_num_triangles(l)) for l in range(int(sm.get_num_lods()))]
        info = {"asset": pkg, "nanite": False, "lods": nl, "lod_tris": lod_tris, "size_cm": sz, "min_cm": mn,
                "pivot_cm": p["pivot_cm"], "length_cm": p["length_cm"]}
        assert mn[2] < -5.0 and mn[2] + sz[2] < 8.0, f"{p['name']} pivot not at hanging point: min={mn} size={sz}"
        parts.append(info)
        print(f"[PART] {pkg} {info}", flush=True)

    RECEIPT.write_text(json.dumps({"status": "PASS", "elapsed_sec": round(time.time() - t0, 1), "tree": tree_info, "parts": parts},
                                  indent=2, ensure_ascii=False), encoding="utf-8")
    print("EGT_V2_UE5_IMPORT_PASS", flush=True)


if __name__ == "__main__":
    main()
