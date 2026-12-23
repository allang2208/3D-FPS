"""Headless UE 5.8 Importer for AKM Fire Lance R25 (V4 Meshy Ember Railgun x CNC x Spinning Crimson Rotor).

1. Preserves pristine R23 SHA-256 backup at F:\...\Backup_BeforeR25\ (idempotent, never overwrites!)
2. Imports 12 streaming PBR+Emissive runtime textures (8x4K + 4x2K) into /Game/Weapons/AKMIronSturgeon/R25/Textures/
3. Builds 3 Self-Wet UE 5.8 SM6 PBR Materials in /Game/Weapons/AKMIronSturgeon/R25/Materials/:
     - M_FL_R25_EmberBody   (WeaponWetness + CoreHeat barrel slit glow)
     - M_FL_R25_CNCHardware (WeaponWetness + amber tritium iron dots)
     - M_FL_R25_CoreRotor   (WeaponWetness + CoreHeat crimson plasma idle -> blazing scarlet overdrive!)
4. Imports updated trimmed SK_AKM_FireLance_Base (exact SK_M4_HK416_Skeleton + exact 6 MaterialSlotNames,
   zero legacy AKM steel receiver/bolt inside hollow stator window!).
5. Replaces /Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior &
   /Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear in-place (2 slots, 4 explicit Non-Nanite LODs,
   0 collisions, exact 4 sockets: RR_VisualMuzzleSeat, RR_VisualOpticSeat, RR_VisualLowerRail, RR_VisualCoreRotor).
6. Imports NEW independent spinning rotor /Game/Weapons/AKMIronSturgeon/R25/SM_AKM_FireLance_Rotor
   (1 slot M_FL_R25_CoreRotor, 4 Non-Nanite LODs, 0 collisions, local pivot (0,0,0) around Y axis).
7. Re-imports both updated V4 Gunsmith Medallion UI Texture2D assets.
"""
import hashlib
import json
import shutil
from pathlib import Path
import unreal as u

PROJ_DIR = Path(r"D:\FPS3D\FPSGAME")
V4_DIR   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master")
TEX_DIR  = V4_DIR / "Textures_UE"
FBX_DIR  = V4_DIR / "FBX"
BKP_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\AKMIronSturgeon\R25_VamplateLance\Backup_BeforeR25")
OUT_REC  = PROJ_DIR / r"Work\AKMFireLanceR25_20261223\ue_import_receipt.json"
OUT_REC.parent.mkdir(parents=True, exist_ok=True)

R25_BASE = "/Game/Weapons/AKMIronSturgeon/R25"
TEX_DST  = R25_BASE + "/Textures"
MAT_DST  = R25_BASE + "/Materials"

# ---------------------------------------------------------------------------
# 0. Pre-Upgrade SHA-256 Backup (idempotent: never overwrites pristine R23 backup!)
# ---------------------------------------------------------------------------
BACKUP_FILES = [
    r"Content\Weapons\AKMIronSturgeon\R6\SM_AKM_RedRidge_Exterior.uasset",
    r"Content\Weapons\AKMIronSturgeon\R19\SM_AKM_RedRidge_OpticClear.uasset",
    r"Content\ColdSteelData\Icons\ue_akm_iron_sturgeon_red_ridge.png",
    r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\ue_akm_receiver_iron_sturgeon_red_ridge.png",
    r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\ue_akm_receiver_iron_sturgeon_red_ridge.uasset",
    r"Content\ColdSteelData\AttachmentIcons20260913\ue_akm_receiver_iron_sturgeon_red_ridge.png",
    r"Content\ColdSteelData\AttachmentIcons20260913\ue_akm_receiver_iron_sturgeon_red_ridge.uasset",
]

manifest_path = BKP_DIR / "backup_manifest_sha256.json"
if not manifest_path.exists():
    BKP_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {}
    restore_lines = [
        "# Restore AKM Fire Lance R23 assets prior to R25 upgrade",
        '$ProjRoot = "D:\\FPS3D\\FPSGAME"',
        f'$BkpRoot = "{BKP_DIR}"',
    ]
    for rel in BACKUP_FILES:
        src = PROJ_DIR / rel
        if src.exists():
            dst = BKP_DIR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            sha = hashlib.sha256(src.read_bytes()).hexdigest()
            manifest[rel] = {"sha256": sha, "bytes": src.stat().st_size}
            restore_lines.append(f'Copy-Item -Force "$BkpRoot\\{rel}" "$ProjRoot\\{rel}"')
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    restore_lines.append('Write-Host "Restored R23 Fire Lance assets cleanly."')
    (BKP_DIR / "restore_r23_firelance.ps1").write_text("\n".join(restore_lines) + "\n", encoding="utf-8")
    u.log(f"BACKUP_CREATED: {len(manifest)} files -> {BKP_DIR}")
else:
    u.log(f"BACKUP_PRESERVED: existing pristine R23 backup kept at {BKP_DIR}")

# ---------------------------------------------------------------------------
# UE Subsystems & Legacy FBX/Texture Import Pipeline
# ---------------------------------------------------------------------------
A  = u.AssetToolsHelpers.get_asset_tools()
E  = u.EditorAssetLibrary
M  = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

saved_packages = []

def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    saved_packages.append(asset.get_path_name().split(".")[0])
    return asset

def import_one(src_file, dst_path, dst_name, options=None, factory=None):
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dst_path
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options is not None:
        task.options = options
    if factory is not None:
        task.factory = factory
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Import failed: {src_file}")
    obj = u.load_asset(dst_path + "/" + dst_name)
    if not obj:
        raise RuntimeError(f"Load failed: {dst_path}/{dst_name}")
    return obj

# ---------------------------------------------------------------------------
# 1. Import 12 Streaming PBR+Emissive Runtime Textures (8x4K + 4x2K)
# ---------------------------------------------------------------------------
SETS = [
    # (set_tag, material_name, max_tex_size, heat_driven, emi_lo, emi_hi, normal_flatten)
    ("EmberBody",   "M_FL_R25_EmberBody",   4096, True,  1.40,  4.80, 0.16),
    ("CNCHardware", "M_FL_R25_CNCHardware", 4096, False, 2.50,  2.50, 0.18),
    ("CoreRotor",   "M_FL_R25_CoreRotor",   2048, True,  3.20, 22.00, 0.14),
]

T = {}
tex_report = {}
for set_tag, _, max_sz, _, _, _, _ in SETS:
    channels = [
        ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
        ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
        ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
        ("Emissive",  True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
    ]
    for ch, is_srgb, comp, lod_grp in channels:
        tname = f"T_FL_R25_{set_tag}_{ch}"
        fn = TEX_DIR / f"{tname}.png"
        assert fn.exists(), f"Missing V4 texture: {fn}"
        t = import_one(fn, TEX_DST, tname)
        t.set_editor_property("srgb", is_srgb)
        t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property("lod_group", getattr(u.TextureGroup, lod_grp))
        t.set_editor_property("max_texture_size", max_sz)
        t.set_editor_property("never_stream", False)
        t.set_editor_property("virtual_texture_streaming", False)
        if ch == "NormalDX":
            t.set_editor_property("flip_green_channel", False)
        persist(t)
        T[(set_tag, ch)] = t
        tex_report[tname] = {
            "w": int(t.blueprint_get_size_x()),
            "h": int(t.blueprint_get_size_y()),
            "srgb": bool(t.get_editor_property("srgb")),
            "never_stream": bool(t.get_editor_property("never_stream")),
        }
        u.log(f"IMPORTED_V4_TEX: {tname} ({tex_report[tname]['w']}x{tex_report[tname]['h']})")

# ---------------------------------------------------------------------------
# 2. Build 3 Self-Wet UE 5.8 SM6 PBR Materials (WeaponWetness + CoreHeat!)
# ---------------------------------------------------------------------------
def build_firelance_mat(mat_name, set_tag, heat_driven, emi_lo, emi_hi, normal_flatten, wet_rgh=0.14, wet_dark=0.64):
    full = MAT_DST + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, MAT_DST, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)

    def nd(cls, x, y, **props):
        e = M.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def wire(a, ap, b, bp):
        if not M.connect_material_expressions(a, ap, b, bp):
            raise RuntimeError(f"Wire failed in {mat_name}: {ap}->{bp}")

    def plug(expr, prop, pin=""):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(f"Plug failed: {mat_name}.{prop}")

    w_param = nd(u.MaterialExpressionScalarParameter, -960, -600, parameter_name="WeaponWetness", default_value=0.0)
    s_bc  = nd(u.MaterialExpressionTextureSample, -960, -320, texture=T[(set_tag, "BaseColor")], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = nd(u.MaterialExpressionTextureSample, -960,    0, texture=T[(set_tag, "ORM")],       sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_nrm = nd(u.MaterialExpressionTextureSample, -960,  320, texture=T[(set_tag, "NormalDX")],  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    s_emi = nd(u.MaterialExpressionTextureSample, -960,  660, texture=T[(set_tag, "Emissive")],  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    # Rain wetting on BaseColor
    c_dark = nd(u.MaterialExpressionMultiply, -580, -360)
    wire(s_bc, "", c_dark, "A")
    wire(nd(u.MaterialExpressionConstant, -760, -420, r=wet_dark), "", c_dark, "B")
    bc_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -320)
    wire(s_bc, "", bc_lerp, "A")
    wire(c_dark, "", bc_lerp, "B")
    wire(w_param, "", bc_lerp, "Alpha")
    plug(bc_lerp, "BASE_COLOR")

    # Rain wetting on Roughness
    r_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -20)
    wire(s_orm, "G", r_lerp, "A")
    wire(nd(u.MaterialExpressionConstant, -580, 40, r=wet_rgh), "", r_lerp, "B")
    wire(w_param, "", r_lerp, "Alpha")
    plug(r_lerp, "ROUGHNESS")

    # AO & Metallic directly from ORM (R=AO, B=Metallic)
    plug(s_orm, "AMBIENT_OCCLUSION", "R")
    plug(s_orm, "METALLIC", "B")

    # DirectX Normal blended cleanly toward flat (0,0,1)
    n_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, 320)
    wire(s_nrm, "", n_lerp, "A")
    wire(nd(u.MaterialExpressionConstant3Vector, -620, 420, constant=u.LinearColor(0.0, 0.0, 1.0, 1.0)), "", n_lerp, "B")
    wire(nd(u.MaterialExpressionConstant, -620, 520, r=normal_flatten), "", n_lerp, "Alpha")
    plug(n_lerp, "NORMAL")

    # Emissive: CoreHeat-driven Lerp(emi_lo, emi_hi, CoreHeat) on EmberBody & CoreRotor; static on CNCHardware
    e_mul = nd(u.MaterialExpressionMultiply, -300, 680)
    wire(s_emi, "", e_mul, "A")
    if heat_driven:
        h_param = nd(u.MaterialExpressionScalarParameter, -920, 880, parameter_name="CoreHeat", default_value=0.30)
        h_lerp  = nd(u.MaterialExpressionLinearInterpolate, -580, 800)
        wire(nd(u.MaterialExpressionConstant, -800, 760, r=emi_lo), "", h_lerp, "A")
        wire(nd(u.MaterialExpressionConstant, -800, 820, r=emi_hi), "", h_lerp, "B")
        wire(h_param, "", h_lerp, "Alpha")
        wire(h_lerp, "", e_mul, "B")
    else:
        wire(nd(u.MaterialExpressionConstant, -580, 760, r=emi_lo), "", e_mul, "B")
    plug(e_mul, "EMISSIVE_COLOR")

    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.set_editor_property("used_with_static_lighting", True)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    M.layout_material_expressions(m)
    errs = M.recompile_material(m)
    if errs:
        raise RuntimeError(f"Material compile error in {mat_name}: {errs}")
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING), f"Missing StaticLighting on {mat_name}"
    persist(m)
    u.log(f"BUILT_V4_MAT: {full}")
    return m

MATS = {}
for set_tag, mname, _, heat_driven, emi_lo, emi_hi, n_flat in SETS:
    MATS[mname] = build_firelance_mat(mname, set_tag, heat_driven, emi_lo, emi_hi, n_flat)

# ---------------------------------------------------------------------------
# 2B. Import Updated Trimmed AKM Host Base SkeletalMesh (SK_AKM_FireLance_Base)
# ---------------------------------------------------------------------------
def import_trimmed_akm_base():
    fbx_base = FBX_DIR / "SK_AKM_FireLance_Base.fbx"
    assert fbx_base.exists(), f"Missing trimmed base FBX: {fbx_base}"
    ref_sk = u.load_asset("/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative")
    skel = u.load_asset("/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton")
    assert ref_sk and skel, "Missing reference SK_AKM_MannyNative or SK_M4_HK416_Skeleton"

    ref_mat_map = {}
    ref_slot_order = []
    for smat in ref_sk.get_editor_property("materials"):
        sname = str(smat.material_slot_name)
        ref_mat_map[sname] = smat.material_interface
        ref_slot_order.append(sname)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    opts.reset_to_fbx_on_material_conflict = True
    opts.skeleton = skel
    sdata = opts.skeletal_mesh_import_data
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sdata.set_editor_property("update_skeleton_reference_pose", False)
    sdata.set_editor_property("use_t0_as_ref_pose", False)
    sdata.set_editor_property("import_morph_targets", False)
    sdata.set_editor_property("preserve_smoothing_groups", True)
    sdata.set_editor_property("reorder_material_to_fbx_order", True)

    sk = import_one(fbx_base, R25_BASE, "SK_AKM_FireLance_Base", options=opts, factory=u.FbxFactory())
    assert sk.get_editor_property("skeleton") == skel, "SK_AKM_FireLance_Base skeleton drifted!"

    sk_mats = list(sk.get_editor_property("materials"))
    bound_slots = []
    for i, slot in enumerate(sk_mats):
        sname = str(slot.material_slot_name)
        assert sname in ref_mat_map, f"Unexpected slot name on SK_AKM_FireLance_Base: {sname}"
        slot.material_interface = ref_mat_map[sname]
        sk_mats[i] = slot
        bound_slots.append((sname, ref_mat_map[sname].get_name() if ref_mat_map[sname] else None))
    sk.set_editor_property("materials", sk_mats)
    assert set(s for s, _ in bound_slots) == set(ref_slot_order), f"Slot set mismatch: {bound_slots} vs {ref_slot_order}"
    sk.modify()
    persist(sk)
    info = {
        "asset": R25_BASE + "/SK_AKM_FireLance_Base",
        "skeleton": skel.get_path_name(),
        "slots": bound_slots,
    }
    u.log(f"IMPORTED_TRIMMED_BASE_OK: {json.dumps(info)}")
    return info

base_info = import_trimmed_akm_base()

# ---------------------------------------------------------------------------
# 3. Import Exterior, OpticClear & Independent Rotor StaticMeshes (4-LOD Non-Nanite, 0 Collisions)
# ---------------------------------------------------------------------------
EXT_SOCKETS = [
    ("RR_VisualMuzzleSeat", u.Vector(0.08, 59.4000, 4.2600)),
    ("RR_VisualOpticSeat",  u.Vector(0.08,  9.2500, 9.6500)),
    ("RR_VisualLowerRail",  u.Vector(0.08, 28.5000, 0.7600)),
    ("RR_VisualCoreRotor",  u.Vector(0.08,  2.3500, 4.9500)),
]

LOD_SPEC = [
    (1.00, 1.00),
    (0.45, 0.35),
    (0.18, 0.14),
    (0.08, 0.05),
]

def import_v4_static_mesh(fbx_name, dst_folder, dst_name, fallback_mat_names, sockets_to_author, bounds_check):
    fbx_path = FBX_DIR / fbx_name
    assert fbx_path.exists(), f"Missing FBX: {fbx_path}"

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.reset_to_fbx_on_material_conflict = True
    sdata = opts.static_mesh_import_data
    sdata.set_editor_property("combine_meshes", True)
    sdata.set_editor_property("convert_scene", True)
    sdata.set_editor_property("convert_scene_unit", True)
    sdata.set_editor_property("import_uniform_scale", 1.0)
    sdata.set_editor_property("auto_generate_collision", False)
    sdata.generate_lightmap_u_vs = False
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sdata.set_editor_property("reorder_material_to_fbx_order", True)
    sdata.set_editor_property("remove_degenerates", True)

    sm = import_one(fbx_path, dst_folder, dst_name, options=opts, factory=u.FbxFactory())

    # Bind exact V4 PBR materials by slot name (with ordered fallback)
    sm_mats = list(sm.get_editor_property("static_materials"))
    assert len(sm_mats) == len(fallback_mat_names), f"{dst_name}: expected {len(fallback_mat_names)} slots, got {len(sm_mats)}"
    bound = []
    for i, slot in enumerate(sm_mats):
        sname = str(slot.material_slot_name)
        matched = None
        for mname, mobj in MATS.items():
            if mname in sname:
                matched = mobj
                break
        if matched is None:
            matched = MATS[fallback_mat_names[i]]
        slot.material_interface = matched
        sm_mats[i] = slot
        bound.append((sname, matched.get_name()))
    sm.set_editor_property("static_materials", sm_mats)

    # Non-Nanite, no CPU access, 0 collisions
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM.remove_collisions(sm)

    # Preserve exported vertex normals & high-precision UVs/tangents on LOD0
    bset0 = SM.get_lod_build_settings(sm, 0)
    bset0.recompute_normals = False
    bset0.recompute_tangents = False
    bset0.use_mikk_t_space = True
    bset0.use_full_precision_u_vs = True
    bset0.use_high_precision_tangent_basis = True
    bset0.generate_lightmap_u_vs = False
    SM.set_lod_build_settings(sm, 0, bset0)

    # Build 4 explicit Non-Nanite LODs
    red_opts = u.StaticMeshReductionOptions()
    red_opts.auto_compute_lod_screen_size = False
    lod_arr = []
    for pct, ss in LOD_SPEC:
        s = u.StaticMeshReductionSettings()
        s.percent_triangles = pct
        s.screen_size = ss
        lod_arr.append(s)
    red_opts.reduction_settings = lod_arr
    SM.set_lods(sm, red_opts)

    # Clean stale sockets and author exact V4 sockets
    for legacy_name in ("RR_VisualStockRoof", "RR_VisualMuzzleSeat", "RR_VisualOpticSeat", "RR_VisualLowerRail", "RR_VisualCoreRotor"):
        old_sock = sm.find_socket(legacy_name)
        if old_sock is not None:
            sm.remove_socket(old_sock)
    for sname, sloc in sockets_to_author:
        sock = u.StaticMeshSocket(outer=sm)
        sock.set_editor_property("socket_name", sname)
        sock.set_editor_property("relative_location", sloc)
        sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
        sock.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))
        sm.add_socket(sock)

    sm.modify()
    persist(sm)

    bb = sm.get_bounding_box()
    mn, mx = bb.min, bb.max
    lod_n = int(SM.get_lod_count(sm))
    tris_by_lod = [int(sm.get_num_triangles(l)) for l in range(lod_n)]
    sock_names = [sname for sname, _ in sockets_to_author if sm.find_socket(sname) is not None]

    bounds_check(mn, mx)
    assert lod_n == 4, f"Expected 4 LODs on {dst_name}, got {lod_n}"
    assert sm.find_socket("RR_VisualStockRoof") is None
    assert len(sock_names) == len(sockets_to_author)

    info = {
        "asset": dst_folder + "/" + dst_name,
        "bounds_min_cm": [round(mn.x, 3), round(mn.y, 3), round(mn.z, 3)],
        "bounds_max_cm": [round(mx.x, 3), round(mx.y, 3), round(mx.z, 3)],
        "lods": lod_n,
        "tris_by_lod": tris_by_lod,
        "nanite": bool(sm.get_editor_property("nanite_settings").enabled),
        "sockets": sock_names,
        "materials": bound,
    }
    u.log(f"IMPORTED_V4_SM_OK: {json.dumps(info)}")
    return info

def assert_range(label, val, lo, hi):
    assert lo <= val <= hi, f"Bounds drift {label}={val:.3f} not in [{lo}, {hi}]"

ext_info = import_v4_static_mesh(
    "SM_AKM_RedRidge_Exterior_V4.fbx",
    "/Game/Weapons/AKMIronSturgeon/R6",
    "SM_AKM_RedRidge_Exterior",
    ["M_FL_R25_EmberBody", "M_FL_R25_CNCHardware"],
    EXT_SOCKETS,
    lambda mn, mx: (assert_range("Ext.Ymax", mx.y, 58.8, 60.0), assert_range("Ext.Zmax", mx.z, 11.2, 12.0)),
)
opt_info = import_v4_static_mesh(
    "SM_AKM_RedRidge_OpticClear_V4.fbx",
    "/Game/Weapons/AKMIronSturgeon/R19",
    "SM_AKM_RedRidge_OpticClear",
    ["M_FL_R25_EmberBody", "M_FL_R25_CNCHardware"],
    EXT_SOCKETS,
    lambda mn, mx: (assert_range("Opt.Ymax", mx.y, 58.8, 60.0), assert_range("Opt.Zmax", mx.z, 9.7, 10.4)),
)
rot_info = import_v4_static_mesh(
    "SM_AKM_FireLance_Rotor_V4.fbx",
    R25_BASE,
    "SM_AKM_FireLance_Rotor",
    ["M_FL_R25_CoreRotor"],
    [],
    lambda mn, mx: (
        assert_range("Rot.Xmin", mn.x, -2.0, -1.5),
        assert_range("Rot.Xmax", mx.x,  1.5,  2.0),
        assert_range("Rot.Ymin", mn.y, -5.1, -4.6),
        assert_range("Rot.Ymax", mx.y,  4.6,  5.1),
        assert_range("Rot.Zmin", mn.z, -2.0, -1.5),
        assert_range("Rot.Zmax", mx.z,  1.5,  2.0),
    ),
)

# ---------------------------------------------------------------------------
# 4. Re-Import Updated V4 Gunsmith Medallion Icon (.uasset for FramedFirearms & Base)
# ---------------------------------------------------------------------------
icon_assets = []
for rel_png, dst_pkg in (
    (r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\ue_akm_receiver_iron_sturgeon_red_ridge.png",
     "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms"),
    (r"Content\ColdSteelData\AttachmentIcons20260913\ue_akm_receiver_iron_sturgeon_red_ridge.png",
     "/Game/ColdSteelData/AttachmentIcons20260913"),
):
    fp = PROJ_DIR / rel_png
    if fp.exists():
        itex = import_one(fp, dst_pkg, "ue_akm_receiver_iron_sturgeon_red_ridge")
        itex.set_editor_property("srgb", True)
        itex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        itex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        itex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        itex.set_editor_property("never_stream", True)
        persist(itex)
        icon_assets.append(dst_pkg + "/ue_akm_receiver_iron_sturgeon_red_ridge")
        u.log(f"IMPORTED_V4_ICON_UASSET: {icon_assets[-1]}")

receipt = {
    "ok": True,
    "variant": "V4_MeshyEmberRailgun_CNC_SpinningRotor",
    "backup_dir": str(BKP_DIR),
    "trimmed_base": base_info,
    "textures": tex_report,
    "exterior": ext_info,
    "optic_clear": opt_info,
    "rotor": rot_info,
    "icon_assets": icon_assets,
    "saved_packages": saved_packages,
}
OUT_REC.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("FIRELANCE_V4_UE_IMPORT_OK:", json.dumps({
    "saved": len(saved_packages),
    "ext_tris": ext_info["tris_by_lod"],
    "opt_tris": opt_info["tris_by_lod"],
    "rot_tris": rot_info["tris_by_lod"],
}))
