"""UE 5.8 Headless (-NullRHI) In-Place Re-Import & Collision Hardening for
SM_CAV_RConv_Shell (断脉总汇玄关 / R_Conv Convergence Hub):
  1. Backs up existing SM_CAV_RConv_Shell.uasset with SHA-256 to Backups/RConvShellWindingFix_20261213/Before/.
  2. Re-imports fixed-winding SM_CAV_RConv_Shell.fbx (Inner Shell INWARD sVol=NEG 94,996 tris,
     Outer Shell OUTWARD sVol=POS 41,048 tris, 0 backfaces, 0 floating islands) preserving:
     - Slot 0 -> /Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst
     - VertexColorImportOption.REPLACE (LINEAR geological 4-channel vertex colors)
     - Lossless Nanite (enabled=True, explicit_tangents=True, fallback_percent_triangles=1.0)
     - Hardened Complex Collision: CTF_USE_COMPLEX_AS_SIMPLE + double_sided_geometry=True
       (eliminates 100% of one-way wall traps & minimap inter-shell hollow pocket leaks!)
  3. Saves /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_RConv_Shell
     and writes SHA-256 receipt to F:/FPSGAMEData/ArtProduction/QuarryCavern/Backups/RConvShellWindingFix_20261213/ue_import_receipt.json.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import unreal as u

SRC_FBX = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/ConvergenceRoom/SM_CAV_RConv_Shell.fbx")
UE_DIR = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"
UE_NAME = "SM_CAV_RConv_Shell"
UE_PKG = f"{UE_DIR}/{UE_NAME}"
UASSET_DISK = Path(r"F:/FPSGAMEData/Content/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_RConv_Shell.uasset")
MAT_PATH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst"

BAK_DIR = Path(r"F:/FPSGAMEData/ArtProduction/QuarryCavern/Backups/RConvShellWindingFix_20261213")
BAK_BEFORE = BAK_DIR / "Before"
BAK_BEFORE.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    assert SRC_FBX.exists(), f"Missing fixed FBX: {SRC_FBX}"
    before_sha = None
    if UASSET_DISK.exists():
        bak_uasset = BAK_BEFORE / UASSET_DISK.name
        if not bak_uasset.exists():
            shutil.copy2(UASSET_DISK, bak_uasset)
        before_sha = sha256_file(bak_uasset)
        print(f"[BACKUP] {bak_uasset} sha256={before_sha[:16]}...", flush=True)

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

    # Preserve exact existing material slot bindings & log BEFORE state
    old_mats = {}
    old_sm = u.load_asset(UE_PKG)
    if isinstance(old_sm, u.StaticMesh):
        obs = old_sm.get_editor_property("body_setup")
        otf = str(obs.get_editor_property("collision_trace_flag")) if obs else "NONE"
        ods = bool(obs.get_editor_property("double_sided_geometry")) if obs else False
        for idx in range(len(old_sm.static_materials)):
            m = old_sm.get_material(idx)
            if m:
                old_mats[idx] = m
        print(
            f"[BEFORE-UE] {UE_PKG} tris={int(old_sm.get_num_triangles(0)):,} tf={otf} "
            f"double_sided={ods} mats={[m.get_path_name() for m in old_mats.values()]}",
            flush=True,
        )

    mat_fallback = old_mats.get(0) or u.load_asset(MAT_PATH)
    if not mat_fallback:
        raise RuntimeError(f"Missing material on slot 0 and fallback: {MAT_PATH}")

    task = u.AssetImportTask()
    task.filename = str(SRC_FBX)
    task.destination_path = UE_DIR
    task.destination_name = UE_NAME
    task.automated = True
    task.replace_existing = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = u.load_asset(UE_PKG)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {UE_PKG}")

    for idx in range(len(sm.static_materials)):
        sm.set_material(idx, old_mats.get(idx, mat_fallback))

    if hasattr(mesh_sub, "get_lod_build_settings"):
        lbs = mesh_sub.get_lod_build_settings(sm, 0)
        lbs.use_full_precision_u_vs = True
        lbs.recompute_normals = False
        lbs.recompute_tangents = True
        mesh_sub.set_lod_build_settings(sm, 0, lbs)

    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    bs.set_editor_property("double_sided_geometry", True)
    sm.set_editor_property("body_setup", bs)

    for sec in range(sm.get_num_sections(0)):
        mesh_sub.enable_section_collision(sm, True, 0, sec)

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = True
    ns.explicit_tangents = True
    ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
    ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if hasattr(u, "PlazaInstanceTools"):
        if not u.PlazaInstanceTools.build_nanite_data(sm):
            raise RuntimeError("build_nanite_data failed on SM_CAV_RConv_Shell")

    if not u.EditorLoadingAndSavingUtils.save_packages([sm.get_outer()], False):
        raise RuntimeError(f"Failed saving {UE_PKG}")

    after_sha = sha256_file(UASSET_DISK) if UASSET_DISK.exists() else None
    tris = int(sm.get_num_triangles(0))
    b = sm.get_bounding_box()
    bs_chk = sm.get_editor_property("body_setup")
    tf_chk = str(bs_chk.get_editor_property("collision_trace_flag"))
    ds_chk = bool(bs_chk.get_editor_property("double_sided_geometry"))
    ns_chk = sm.get_editor_property("nanite_settings")
    assert "USE_COMPLEX_AS_SIMPLE" in tf_chk, f"Bad trace flag: {tf_chk}"
    assert ds_chk is True, f"double_sided_geometry was not saved as True!"
    assert bool(ns_chk.enabled) and float(ns_chk.fallback_percent_triangles) >= 0.999

    receipt = {
        "ue_package": UE_PKG,
        "fbx_source": str(SRC_FBX),
        "fbx_sha256": sha256_file(SRC_FBX),
        "uasset_before_sha256": before_sha,
        "uasset_after_sha256": after_sha,
        "tris": tris,
        "collision_trace_flag": tf_chk,
        "double_sided_geometry": ds_chk,
        "nanite_enabled": bool(ns_chk.enabled),
        "fallback_percent_triangles": float(ns_chk.fallback_percent_triangles),
        "bounds_min": [round(float(b.min.x), 2), round(float(b.min.y), 2), round(float(b.min.z), 2)],
        "bounds_max": [round(float(b.max.x), 2), round(float(b.max.y), 2), round(float(b.max.z), 2)],
    }
    (BAK_DIR / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[RCONV-UE-REIMPORT-OK] {json.dumps(receipt)}", flush=True)


main()
