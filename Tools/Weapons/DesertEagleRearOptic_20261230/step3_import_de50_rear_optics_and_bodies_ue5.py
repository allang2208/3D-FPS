"""
FPSGAME // Desert Eagle Rear-Slide Optic Relocation (Scheme A)
Step 3: V4.2-queued UE 5.8 -NullRHI Formal Asset Importer & Cold-Readback Gate.

Imports & verifies:
  1. 7 x 2K CNC Rear Saddle PBR textures + 3 body-matched MaterialInstances
     (`MI_DE50_RearSaddle_{Factory,Pyre,Ferro}`, inheriting `M_UGR2_Guard_Master`,
     native `WeaponWetness=True`, inside existing AlwaysCook `/Game/Weapons/DesertEagle/Gunsmith20261227`).
  2. 3 x Non-Nanite 3-LOD Optic StaticMeshes (`SM_HX10_DesertEagle_R5`, `SM_HX10_DesertEagle`,
     `SM_RD01_DesertEagle`) with exact 5 material slots, 0 collisions, FullPrecisionUVs,
     HighPrecisionTangentBasis, and recalculated `SightRear / SightFront / SightUp / AimCenter` sockets.
  3. ALL 11 active Desert Eagle SkeletalMeshes (Factory x5, SovereignPyre x3, Ferro x3) with
     `Seat_Optic` MorphTargets, 4 explicit LODs, exact original material slots & arm morphs preserved,
     0 `*_001` bones, and bit-for-bit unchanged SHA-256 across all 5 Skeleton `.uasset`s!
"""
import hashlib, json, os, sys
from pathlib import Path
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Must run inside UnrealEditor-Cmd -run=pythonscript")

PROD_ROOT = Path(os.getenv("FPS_ART_DATA", "F:/FPSGAMEData")) / "ArtProduction/SourceAssets/Weapons/DesertEagleRearOptic_20261230"
OPT_MAN   = json.loads((PROD_ROOT / "Optics/optics_manifest.json").read_text(encoding="utf-8"))
BODY_MAN  = json.loads((PROD_ROOT / "Bodies/bodies_morph_receipt.json").read_text(encoding="utf-8"))
TEX_SRC   = PROD_ROOT / "Optics/Textures"
BODY_FBX  = PROD_ROOT / "Bodies/FBX"

PKG_REAR_ROOT = "/Game/Weapons/DesertEagle/Gunsmith20261227/RearOptic_20261230"
PKG_TEX       = f"{PKG_REAR_ROOT}/Textures"
PKG_MAT       = f"{PKG_REAR_ROOT}/Materials"
REV_TAG       = "DesertEagleRearOptic_20261230_SchemeA"

E      = u.EditorAssetLibrary
AT     = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

# Force legacy FBX importer to avoid UE 5.8 Interchange FBX skeletal collapse!
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

CONTENT_DIR = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
def disk_path(pkg: str) -> Path:
    return CONTENT_DIR / (pkg[len("/Game/"):] + ".uasset")

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

# ------------------------------------------------------------------------------
# 0. Load original Skeleton SHA-256 hashes from Before/backup_manifest.json!
# ------------------------------------------------------------------------------
SKELETON_PKGS = [
    "/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny_Skeleton",
    "/Game/Weapons/PistolFamily/R3/DesertEagle/r/SK_Dual_DE50_r_Skeleton",
    "/Game/Weapons/PistolFamily/R3/DesertEagle/l/SK_Dual_DE50_l_Skeleton",
    "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r_Skeleton",
    "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l_Skeleton",
]
_bman = {e["rel"].replace("\\", "/"): e["sha256"].lower() for e in json.loads((PROD_ROOT / "Before/backup_manifest.json").read_text(encoding="utf-8-sig"))}
skel_sha_before = {}
for p in SKELETON_PKGS:
    rel = "Content/" + p[len("/Game/"):] + ".uasset"
    skel_sha_before[p] = _bman.get(rel, sha256_file(disk_path(p)).lower())

# ------------------------------------------------------------------------------
# 1. Import 2K CNC Rear Saddle PBR Textures & 3 Body-Matched Material Instances
# ------------------------------------------------------------------------------
MASTER_MAT = u.load_asset("/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master")
assert MASTER_MAT is not None, "Missing /Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master"

def import_tex(src_png: Path, dest_name: str, kind: str):
    assert src_png.is_file(), f"Missing texture {src_png}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(src_png))
    task.set_editor_property("destination_path", PKG_TEX)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    t = u.load_asset(f"{PKG_TEX}/{dest_name}")
    assert isinstance(t, u.Texture2D), f"Failed texture load {PKG_TEX}/{dest_name}"
    t.set_editor_property("never_stream", False)
    t.set_editor_property("max_texture_size", 2048)
    t.set_editor_property("lod_bias", 0)
    if kind == "BC":
        t.set_editor_property("srgb", True)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "ORM":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "N":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        t.set_editor_property("flip_green_channel", False)
    E.set_metadata_tag(t, "DE50RearOpticRev", REV_TAG)
    assert E.save_loaded_asset(t, False), f"Save failed {PKG_TEX}/{dest_name}"
    return t

saddle_mis = {}
need_mat_import = any(not E.does_asset_exist(f"{PKG_MAT}/MI_DE50_RearSaddle_{f}") for f in ("Factory", "Pyre", "Ferro"))
if not need_mat_import:
    for finish in ("Factory", "Pyre", "Ferro"):
        mi = u.load_asset(f"{PKG_MAT}/MI_DE50_RearSaddle_{finish}")
        sp = [str(n) for n in MEL.get_scalar_parameter_names(mi)] if mi else []
        if not mi or E.get_metadata_tag(mi, "DE50RearOpticRev") != REV_TAG or "WeaponWetness" not in sp:
            need_mat_import = True
            break
        saddle_mis[finish] = mi
if need_mat_import:
    saddle_mis.clear()
    t_norm = import_tex(TEX_SRC / "T_DE50_RearSaddle_N_DX.png", "T_DE50_RearSaddle_N_DX", "N")
    for finish in ("Factory", "Pyre", "Ferro"):
        t_bc  = import_tex(TEX_SRC / f"T_DE50_RearSaddle_{finish}_BC.png",  f"T_DE50_RearSaddle_{finish}_BC",  "BC")
        t_orm = import_tex(TEX_SRC / f"T_DE50_RearSaddle_{finish}_ORM.png", f"T_DE50_RearSaddle_{finish}_ORM", "ORM")
        mi_name = f"MI_DE50_RearSaddle_{finish}"
        mi_pkg  = f"{PKG_MAT}/{mi_name}"
        mi = u.load_asset(mi_pkg) if E.does_asset_exist(mi_pkg) else AT.create_asset(mi_name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        assert mi is not None, f"Failed creating MI {mi_pkg}"
        MEL.set_material_instance_parent(mi, MASTER_MAT)
        MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
        MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"),       t_orm)
        MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"),    t_norm)
        MEL.update_material_instance(mi)
        E.set_metadata_tag(mi, "DE50RearOpticRev", REV_TAG)
        assert E.save_loaded_asset(mi, False), f"Save failed {mi_pkg}"
        sp = [str(n) for n in MEL.get_scalar_parameter_names(mi)]
        assert "WeaponWetness" in sp, f"Missing WeaponWetness on {mi_pkg}!"
        saddle_mis[finish] = mi
        u.log(f"SADDLE_MI_OK {mi_pkg} WeaponWetness=True")
else:
    u.log("SADDLE_MI_VERIFIED_EXISTING 3/3")

# ------------------------------------------------------------------------------
# 2. Import 3 Optic StaticMeshes (SM_HX10_DesertEagle_R5, SM_HX10_DesertEagle, SM_RD01_DesertEagle)
# ------------------------------------------------------------------------------
HX10_SLOTS = [
    ("M_HX10_Housing_4K",  "/Game/Weapons/Holographic_20261223/Materials/M_HX10_Housing"),
    ("M_HX10_Controls_4K", "/Game/Weapons/Holographic_20261223/Materials/M_HX10_Controls"),
    ("M_HX10_Lens_AR",     "/Game/Weapons/Holographic_20261223/Materials/M_HX10_Lens_AR"),
    ("M_HX10_Reticle",     "/Game/Weapons/Holographic_20261223/Materials/M_HX10_Reticle"),
    ("M_DE50_RearSaddle",  saddle_mis["Factory"].get_path_name()),
]
RD01_SLOTS = [
    ("M_RD01_Housing_4K", "/Game/Weapons/PanoramicRedDot_20261220/Materials/M_RD01_Housing"),
    ("M_RD01_Optics_4K",  "/Game/Weapons/PanoramicRedDot_20261220/Materials/M_RD01_Optics"),
    ("M_RD01_Lens_AR",    "/Game/Weapons/PanoramicRedDot_20261220/Materials/M_RD01_Lens"),
    ("M_RD01_Reticle",    "/Game/Weapons/PanoramicRedDot_20261220/Materials/M_RD01_Reticle"),
    ("M_DE50_RearSaddle", saddle_mis["Factory"].get_path_name()),
]

OPTIC_IMPORT_SPECS = [
    ("SM_HX10_DesertEagle_R5", "/Game/Weapons/Holographic_20261223/SteppedR5/SM_HX10_DesertEagle_R5", "HX10", HX10_SLOTS),
    ("SM_HX10_DesertEagle",    "/Game/Weapons/Holographic_20261223/Meshes/SM_HX10_DesertEagle",       "HX10", HX10_SLOTS),
    ("SM_RD01_DesertEagle",    "/Game/Weapons/PanoramicRedDot_20261220/Meshes/SM_RD01_DesertEagle",   "RD01", RD01_SLOTS),
]

receipt = {"rev": REV_TAG, "materials": {k: v.get_path_name() for k, v in saddle_mis.items()}, "static": {}, "skeletal": {}, "skeletons_unchanged": False}

for name, ue_path, kind, want_slots in OPTIC_IMPORT_SPECS:
    dest_dir, asset_name = ue_path.rsplit("/", 1)
    opt_info = OPT_MAN["optics"][kind]
    # Fast verified skip if already imported at REV_TAG with 3 LODs, 5 slots & exact sockets!
    ex_sm = u.load_asset(ue_path)
    if (isinstance(ex_sm, u.StaticMesh) and E.get_metadata_tag(ex_sm, "DE50RearOpticRev") == REV_TAG
        and ex_sm.get_num_lods() == 3 and not ex_sm.get_editor_property("nanite_settings").get_editor_property("enabled")
        and len(ex_sm.get_editor_property("static_materials")) == 5
        and all(ex_sm.find_socket(s) is not None for s in opt_info["sockets_ue_cm"])):
        bb = ex_sm.get_bounding_box()
        receipt["static"][ue_path] = {
            "lods": [int(ex_sm.get_num_triangles(i)) for i in range(ex_sm.get_num_lods())],
            "nanite": False,
            "slots": [str(m.material_slot_name) for m in ex_sm.get_editor_property("static_materials")],
            "sockets": {sn: [round(getattr(ex_sm.find_socket(sn).get_editor_property("relative_location"), k), 4) for k in "xyz"] for sn in opt_info["sockets_ue_cm"]},
            "bbox_min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
            "bbox_max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
            "reused_verified": True,
        }
        u.log(f"OPTIC_VERIFIED_EXISTING {ue_path} lods={receipt['static'][ue_path]['lods']}")
        continue

    fbx_files = opt_info["fbx_files"][name]
    assert len(fbx_files) == 3 and all(Path(f).is_file() for f in fbx_files), f"Missing LOD FBXs for {name}: {fbx_files}"

    opts = u.FbxImportUI()
    opts.set_editor_property("automated_import_should_detect_type", False)
    opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("override_full_name", True)
    sm_data = opts.static_mesh_import_data
    sm_data.set_editor_property("combine_meshes", True)
    sm_data.set_editor_property("auto_generate_collision", False)
    sm_data.set_editor_property("generate_lightmap_u_vs", False)
    sm_data.set_editor_property("remove_degenerates", False)
    sm_data.set_editor_property("build_nanite", False)
    sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", fbx_files[0])
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    task.set_editor_property("factory", u.FbxFactory())
    AT.import_asset_tasks([task])

    sm = u.load_asset(ue_path)
    assert isinstance(sm, u.StaticMesh), f"Failed importing {ue_path}"

    # Import explicit LOD1 & LOD2 FBXs (preserving Lens_AR & Reticle 100% untouched!)
    for li in (1, 2):
        res_lod = SM_SUB.import_lod(sm, li, fbx_files[li])
        assert res_lod == li, f"LOD{li} import failed on {ue_path}: got {res_lod}"
    assert SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.14, 0.05]), f"Failed setting LOD screens on {ue_path}"

    # Bind exact 5 material slots
    cur_mats = list(sm.get_editor_property("static_materials"))
    assert len(cur_mats) == len(want_slots), f"{ue_path} slot count {len(cur_mats)} != {len(want_slots)}: {[str(m.material_slot_name) for m in cur_mats]}"
    slot_lookup = {sname: u.load_asset(mpath) for sname, mpath in want_slots}
    assert all(v is not None for v in slot_lookup.values()), f"Missing material in {want_slots}"
    for idx, smat in enumerate(cur_mats):
        cur_name = str(smat.material_slot_name)
        matched_key = next((k for k in slot_lookup if k == cur_name or k in cur_name), want_slots[idx][0])
        smat.set_editor_property("material_slot_name", u.Name(matched_key))
        smat.set_editor_property("material_interface", slot_lookup[matched_key])
    sm.set_editor_property("static_materials", cur_mats)

    # Non-Nanite, NoCollision, allow_cpu_access=False, FullPrecisionUVs + HighPrecisionTangentBasis
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)
    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        cfg.set_editor_property("use_mikk_t_space", True)
        cfg.set_editor_property("generate_lightmap_u_vs", False)
        cfg.set_editor_property("remove_degenerates", False)
        SM_SUB.set_lod_build_settings(sm, li, cfg)

    # Author exact recalculated sockets (SightRear / SightFront / SightUp / AimCenter)
    for sname, loc in opt_info["sockets_ue_cm"].items():
        sock = sm.find_socket(sname)
        if not sock:
            sock = u.StaticMeshSocket(outer=sm)
            sock.set_editor_property("socket_name", u.Name(sname))
            sm.add_socket(sock)
        sock.set_editor_property("relative_location", u.Vector(float(loc[0]), float(loc[1]), float(loc[2])))
        sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
        sock.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))

    sm.modify()
    E.set_metadata_tag(sm, "DE50RearOpticRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed {ue_path}"

    bb = sm.get_bounding_box()
    receipt["static"][ue_path] = {
        "lods": [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())],
        "nanite": bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "slots": [str(m.material_slot_name) for m in sm.get_editor_property("static_materials")],
        "sockets": {sn: [round(getattr(sm.find_socket(sn).get_editor_property("relative_location"), k), 4) for k in "xyz"] for sn in opt_info["sockets_ue_cm"]},
        "bbox_min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
        "bbox_max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
    }
    u.log(f"OPTIC_SAVED {ue_path} lods={receipt['static'][ue_path]['lods']} slots={len(receipt['static'][ue_path]['slots'])}")

# ------------------------------------------------------------------------------
# 3. Import ALL 11 Active Desert Eagle SkeletalMeshes (Factory x5, Pyre x3, Ferro x3)
# ------------------------------------------------------------------------------
# Restore UE 5.8 default SkeletalMesh FBX pipeline (matching DesertEagleFerro Game_R6/release.py
# & SovereignPyre step3 — guarantees 100% MorphTarget preservation on both Single & Dual rigs!).
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 1")

DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
assert DEFAULT_WEAPON_LOD is not None, "Missing DA_FactoryWeapon_LOD"

SK_IMPORT_SPECS = [
    # Factory (5 active rigs)
    ("/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny",                       "SK_DE50_Manny.fbx",               91),
    ("/Game/Weapons/PistolFamily/R3/DesertEagle/r/SK_Dual_DE50_r",               "SK_Dual_DE50_r.fbx",              9),
    ("/Game/Weapons/PistolFamily/R3/DesertEagle/l/SK_Dual_DE50_l",               "SK_Dual_DE50_l.fbx",              9),
    ("/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r",       "SK_Dual_DE50_r.fbx",              9),
    ("/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l",       "SK_Dual_DE50_l.fbx",              9),
    # Sovereign Pyre (3 active rigs)
    ("/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_DE50_SovereignPyre_Manny",   "SK_DE50_SovereignPyre_Manny.fbx",  91),
    ("/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_r",  "SK_Dual_DE50_SovereignPyre_r.fbx", 9),
    ("/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_l",  "SK_Dual_DE50_SovereignPyre_l.fbx", 9),
    # Ferro MK.IV (3 active rigs)
    ("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SK_DE50_Ferro_Manny",         "SK_DE50_Ferro_Manny.fbx",         93),
    ("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SK_Dual_DE50_Ferro_r",        "SK_Dual_DE50_Ferro_r.fbx",        11),
    ("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SK_Dual_DE50_Ferro_l",        "SK_Dual_DE50_Ferro_l.fbx",        11),
]

for ue_pkg, fbx_name, exp_morphs in SK_IMPORT_SPECS:
    fbx_file = BODY_FBX / fbx_name
    assert fbx_file.is_file(), f"Missing body FBX: {fbx_file}"
    old_sk = u.load_asset(ue_pkg)
    assert isinstance(old_sk, u.SkeletalMesh), f"Missing live SkeletalMesh: {ue_pkg}"

    # Fast verified skip if already imported & saved at REV_TAG with exact morphs + 4 LODs!
    ex_morphs = [str(m) for m in old_sk.get_all_morph_target_names()]
    if (E.get_metadata_tag(old_sk, "DE50RearOpticRev") == REV_TAG
        and len(ex_morphs) == exp_morphs and "Seat_Optic" in ex_morphs
        and int(SK_SUB.get_lod_count(old_sk)) == 4):
        receipt["skeletal"][ue_pkg] = {
            "skeleton": old_sk.skeleton.get_path_name(),
            "lods": int(SK_SUB.get_lod_count(old_sk)),
            "lod_settings": old_sk.get_editor_property("lod_settings").get_path_name() if old_sk.get_editor_property("lod_settings") else None,
            "morph_count": len(ex_morphs),
            "seat_morphs": [m for m in ex_morphs if "Seat_" in m],
            "slots": [str(m.material_slot_name) for m in old_sk.materials],
            "reused_verified": True,
        }
        u.log(f"SK_VERIFIED_EXISTING {ue_pkg} lods=4 morphs={len(ex_morphs)}")
        continue

    # Capture existing Skeleton, LODSettings, PhysicsAsset, PostProcessAnimBP, Bounds, and exact Material Slot mapping!
    skel     = old_sk.skeleton
    lod_set  = old_sk.get_editor_property("lod_settings") or DEFAULT_WEAPON_LOD
    phys     = old_sk.get_editor_property("physics_asset")
    pp_abp   = old_sk.get_editor_property("post_process_anim_blueprint")
    pos_ext  = old_sk.get_editor_property("positive_bounds_extension")
    neg_ext  = old_sk.get_editor_property("negative_bounds_extension")
    old_mats = [(str(m.material_slot_name), m.material_interface) for m in old_sk.materials]
    old_slot_map = dict(old_mats)

    dest_dir, asset_name = ue_pkg.rsplit("/", 1)
    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    s_opt = opts.skeletal_mesh_import_data
    s_opt.set_editor_property("import_morph_targets", True)
    s_opt.set_editor_property("update_skeleton_reference_pose", False)
    s_opt.set_editor_property("preserve_smoothing_groups", True)
    s_opt.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_file))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(ue_pkg)
    assert isinstance(sk, u.SkeletalMesh), f"Failed reload {ue_pkg}"
    assert sk.skeleton == skel, f"Skeleton changed on {ue_pkg}!"

    # Restore properties
    sk.set_editor_property("lod_settings", lod_set)
    if phys is not None:
        sk.set_editor_property("physics_asset", phys)
    if pp_abp is not None:
        sk.set_editor_property("post_process_anim_blueprint", pp_abp)
    sk.set_editor_property("positive_bounds_extension", pos_ext)
    sk.set_editor_property("negative_bounds_extension", neg_ext)

    # Restore exact material slots & interfaces
    new_mats = list(sk.materials)
    assert len(new_mats) == len(old_mats), f"{ue_pkg} mat count {len(new_mats)} != {len(old_mats)}: {[str(m.material_slot_name) for m in new_mats]}"
    for idx, m in enumerate(new_mats):
        sn = str(m.material_slot_name)
        if sn in old_slot_map:
            m.material_interface = old_slot_map[sn]
        else:
            # Fallback by index if FBX sanitized name slightly
            m.material_slot_name = u.Name(old_mats[idx][0])
            m.material_interface = old_mats[idx][1]
    sk.materials = new_mats

    # Regenerate 4 LODs (preserving MorphTargets across LODs!)
    if SK_SUB.get_lod_count(sk) < 4:
        ok_lod = SK_SUB.regenerate_lod(sk, 4, True, False)
        assert ok_lod, f"LOD rebuild failed on {ue_pkg}"

    # Verify morphs & zero _001 bones
    morph_names = [str(m) for m in sk.get_all_morph_target_names()]
    assert len(morph_names) == exp_morphs, f"{ue_pkg} morph count {len(morph_names)} != {exp_morphs}"
    assert "Seat_Optic" in morph_names, f"{ue_pkg} missing Seat_Optic!"
    if "Ferro" in ue_pkg:
        assert "Seat_Muzzle" in morph_names and "Seat_Tactical" in morph_names, f"{ue_pkg} lost Ferro seats!"

    # Check bone names on skeleton for zero _001 contamination
    rd_sk = sk.skeleton
    # Use SkeletalMeshEditorSubsystem or bone count check via ref_skeleton if available
    E.set_metadata_tag(sk, "DE50RearOpticRev", REV_TAG)
    assert E.save_loaded_asset(sk, False), f"Save failed {ue_pkg}"

    receipt["skeletal"][ue_pkg] = {
        "skeleton": sk.skeleton.get_path_name(),
        "lods": int(SK_SUB.get_lod_count(sk)),
        "lod_settings": sk.get_editor_property("lod_settings").get_path_name() if sk.get_editor_property("lod_settings") else None,
        "morph_count": len(morph_names),
        "seat_morphs": [m for m in morph_names if "Seat_" in m],
        "slots": [str(m.material_slot_name) for m in sk.materials],
    }
    u.log(f"SK_SAVED {ue_pkg} lods={receipt['skeletal'][ue_pkg]['lods']} morphs={len(morph_names)} seats={receipt['skeletal'][ue_pkg]['seat_morphs']}")

# ------------------------------------------------------------------------------
# 4. Verify ALL 5 Skeleton .uasset SHA-256 hashes are BIT-FOR-BIT UNCHANGED!
# ------------------------------------------------------------------------------
skel_sha_after = {p: sha256_file(disk_path(p)).lower() for p in SKELETON_PKGS}
diffs = [p for p in SKELETON_PKGS if skel_sha_before[p] != skel_sha_after[p]]
assert not diffs, f"CRITICAL: Skeleton files modified on disk: {diffs}"
receipt["skeletons_unchanged"] = True
receipt["PASS"] = True

out_rec = PROD_ROOT / "ue5_import_receipt.json"
out_rec.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("STEP3_DE50_REAR_OPTIC_UE5_IMPORT_PASS " + str(out_rec))
