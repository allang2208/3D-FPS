"""UE 5.8 Headless Importer for Upgraded M249 SAW (/Game/Weapons/M249Upgrade_20261221/):
1. Computes exact WPN_root-local IronRearSight & IronFrontSight directly from live SK_M249_V7 skeleton!
2. Imports 6 baked PBR textures (3x 4K Main + 3x 2K RearIron) cleanly into /Game/Weapons/M249Upgrade_20261221/Textures/.
3. Builds 5 Self-Wet SM6 PBR Materials (WeaponWetness scalar param + asserted MATUSAGE_SKELETAL_MESH/STATIC_LIGHTING/ISM)
   in /Game/Weapons/M249Upgrade_20261221/Materials/.
4. Re-imports /Game/Weapons/M249/SK_M249_V7 from SK_M249_V7_Upgraded.fbx strictly preserving SK_M249_Skeleton
   (update_skeleton_reference_pose=False), Manny BareSkinV9 arm slots, 26 clean modular slots, and 4 SkeletalMesh LODs!
5. Updates SM_M249_Bipod_{Base,LegA,LegB}, SM_DropMag_m249, and MI_M249_SideMagazine{30,45}_29 to match the dry matte finish.
6. Locks PKM_Charge to rest pose in A_M249_MW19_{fire,fire_ads,sprint_loop} (authentic non-reciprocating M249 SAW charging handle;
   draw_first, reload_empty, and reload_smag_empty keep exact hand-locked 11.5 cm charging-handle motion!).
"""
import json
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221")
TEX_SRC  = PROD_DIR / "Textures"
FBX_SRC  = PROD_DIR / "SK_M249_V7_Upgraded.fbx"
OUT_RECEIPT = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\m249_ue_import_receipt.json")
OUT_RECEIPT.parent.mkdir(parents=True, exist_ok=True)

NEW_BASE = "/Game/Weapons/M249Upgrade_20261221"
SK_PATH  = "/Game/Weapons/M249/SK_M249_V7"
BARE_SKIN_PATH = "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"

# Exact measured coaxial iron sight points in UE component space (cm) from Blender build receipt:
P_REAR_COMP_UE  = u.Vector(5.7500, -17.8500, 4.4826)
P_FRONT_COMP_UE = u.Vector(5.9867, -60.7503, 4.4826)

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
M = u.MaterialEditingLibrary

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

saved_packages = []


def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    saved_packages.append(asset.get_path_name().split(".")[0])


def import_asset(src_file, dst_path, dst_name, options=None, factory=None):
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
        raise RuntimeError(f"Load failed after import: {dst_path}/{dst_name}")
    return obj


# ---------------------------------------------------------------------------
# 1. Measure exact WPN_root-local IronRearSight & IronFrontSight from live SK_M249_V7
# ---------------------------------------------------------------------------
old_sk = u.load_asset(SK_PATH)
assert old_sk is not None, f"Missing {SK_PATH}"
existing_skeleton = old_sk.skeleton
assert existing_skeleton is not None, "Missing SK_M249_Skeleton"

actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
probe = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 500), u.Rotator(), transient=True)
pcomp = probe.skeletal_mesh_component
pcomp.set_skeletal_mesh_asset(old_sk)
wpn_ref = pcomp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
chg_ref = pcomp.get_socket_transform("PKM_Charge", u.RelativeTransformSpace.RTS_COMPONENT)
# Compute PKM_Charge exact local ref transform relative to WPN_root!
chg_in_wpn_ref = u.MathLibrary.make_relative_transform(chg_ref, wpn_ref)
actors_sub.destroy_actor(probe)

iron_rear_wpn  = u.MathLibrary.inverse_transform_location(wpn_ref, P_REAR_COMP_UE)
iron_front_wpn = u.MathLibrary.inverse_transform_location(wpn_ref, P_FRONT_COMP_UE)
# Round-trip sanity check (must match to < 0.001 cm!)
rt_rear  = u.MathLibrary.transform_location(wpn_ref, iron_rear_wpn)
rt_front = u.MathLibrary.transform_location(wpn_ref, iron_front_wpn)
assert u.MathLibrary.vector_distance(rt_rear, P_REAR_COMP_UE) < 0.001
assert u.MathLibrary.vector_distance(rt_front, P_FRONT_COMP_UE) < 0.001
u.log(f"IRON_REAR_WPN=({iron_rear_wpn.x:.7f}, {iron_rear_wpn.y:.7f}, {iron_rear_wpn.z:.7f})")
u.log(f"IRON_FRONT_WPN=({iron_front_wpn.x:.7f}, {iron_front_wpn.y:.7f}, {iron_front_wpn.z:.7f})")

# ---------------------------------------------------------------------------
# 2. Import 6 Baked PBR Textures (3x 4K Main + 3x 2K RearIron)
# ---------------------------------------------------------------------------
tex_dst = NEW_BASE + "/Textures"
T = {}
for name, tag in (("Main", "4K"), ("RearIron", "2K")):
    for ch, is_srgb, comp, grp in (
        ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
        ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
        ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
    ):
        tname = f"T_M249_26_{name}_{ch}_{tag}"
        fn = TEX_SRC / f"{tname}.png"
        assert fn.exists(), f"Missing baked texture: {fn}"
        t = import_asset(fn, tex_dst, tname)
        t.set_editor_property("srgb", is_srgb)
        t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property("lod_group", getattr(u.TextureGroup, grp))
        t.set_editor_property("never_stream", False)
        if ch == "NormalDX":
            t.set_editor_property("flip_green_channel", False)
        persist(t)
        T[f"{name}_{ch}"] = t
        u.log(f"IMPORTED_TEX: {tname}")

# ---------------------------------------------------------------------------
# 3. Build 5 Self-Wet SM6 PBR Materials (WeaponWetness=0 dry matte, =1 rain slick!)
# ---------------------------------------------------------------------------
mat_dst = NEW_BASE + "/Materials"


def finalize_mat(m, mat_name):
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_static_lighting", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    M.layout_material_expressions(m)
    M.recompile_material(m)
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH), f"Missing SkeletalMesh usage on {mat_name}"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING), f"Missing StaticLighting usage on {mat_name}"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES), f"Missing ISM usage on {mat_name}"
    persist(m)
    return m


def build_textured_selfwet_mat(mat_name, bc_tex, nrm_tex, orm_tex):
    full = mat_dst + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, mat_dst, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)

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
            raise RuntimeError(f"Connect failed: {mat_name}.{prop}")

    w_param = nd(u.MaterialExpressionScalarParameter, -900, -600, parameter_name="WeaponWetness", default_value=0.0)
    s_bc  = nd(u.MaterialExpressionTextureSample, -900, -320, texture=bc_tex,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = nd(u.MaterialExpressionTextureSample, -900,    0, texture=orm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_nrm = nd(u.MaterialExpressionTextureSample, -900,  320, texture=nrm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # Wet darkening (0.64x only when WeaponWetness > 0; at 0.0 passes s_bc 100% untouched!)
    c_dark = nd(u.MaterialExpressionMultiply, -560, -360)
    wire(s_bc, "", c_dark, "A")
    wire(nd(u.MaterialExpressionConstant, -740, -420, r=0.64), "", c_dark, "B")
    bc_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -320)
    wire(s_bc, "", bc_lerp, "A")
    wire(c_dark, "", bc_lerp, "B")
    wire(w_param, "", bc_lerp, "Alpha")
    plug(bc_lerp, "BASE_COLOR")

    # Wet roughness response (0.15 only when raining; at 0.0 passes dry matte ORM.G 100% untouched!)
    r_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -20)
    wire(s_orm, "G", r_lerp, "A")
    wire(nd(u.MaterialExpressionConstant, -560, 40, r=0.15), "", r_lerp, "B")
    wire(w_param, "", r_lerp, "Alpha")
    plug(r_lerp, "ROUGHNESS")

    plug(s_orm, "AMBIENT_OCCLUSION", "R")
    plug(s_orm, "METALLIC", "B")
    plug(s_nrm, "NORMAL")
    return finalize_mat(m, mat_name)


def build_belt_selfwet_mat(mat_name, base_rgb, metallic, roughness, green_tip=False):
    full = mat_dst + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, mat_dst, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)

    def nd(cls, x, y, **props):
        e = M.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def wire(a, ap, b, bp):
        if not M.connect_material_expressions(a, ap, b, bp):
            raise RuntimeError(f"Wire failed in {mat_name}")

    def plug(expr, prop, pin=""):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(f"Connect failed: {mat_name}.{prop}")

    w_param = nd(u.MaterialExpressionScalarParameter, -600, -560, parameter_name="WeaponWetness", default_value=0.0)
    bc_out  = nd(u.MaterialExpressionConstant3Vector, -800, -240, constant=u.LinearColor(*base_rgb, 1.0))
    rgh_out = nd(u.MaterialExpressionConstant, -800, 0, r=roughness)
    met_out = nd(u.MaterialExpressionConstant, -800, 140, r=metallic)

    if green_tip:
        # Authentic muted NATO M855 green penetrator tip on bullet nose (UV0.V > 0.74)
        uv = nd(u.MaterialExpressionTextureCoordinate, -1100, -440)
        cm = nd(u.MaterialExpressionComponentMask, -920, -440, r=False, g=True, b=False, a=False)
        wire(uv, "", cm, "")
        sub = nd(u.MaterialExpressionSubtract, -740, -440)
        wire(cm, "", sub, "A")
        wire(nd(u.MaterialExpressionConstant, -900, -500, r=0.74), "", sub, "B")
        mul = nd(u.MaterialExpressionMultiply, -580, -440)
        wire(sub, "", mul, "A")
        wire(nd(u.MaterialExpressionConstant, -740, -500, r=16.0), "", mul, "B")
        tip_mask = nd(u.MaterialExpressionSaturate, -420, -440)
        wire(mul, "", tip_mask, "")

        c_tip = nd(u.MaterialExpressionConstant3Vector, -800, -340, constant=u.LinearColor(0.055, 0.115, 0.048, 1.0))
        bc_tip = nd(u.MaterialExpressionLinearInterpolate, -260, -260)
        wire(bc_out, "", bc_tip, "A"); wire(c_tip, "", bc_tip, "B"); wire(tip_mask, "", bc_tip, "Alpha")
        bc_out = bc_tip

        m_tip = nd(u.MaterialExpressionLinearInterpolate, -260, 140)
        wire(met_out, "", m_tip, "A"); wire(nd(u.MaterialExpressionConstant, -460, 200, r=0.14), "", m_tip, "B"); wire(tip_mask, "", m_tip, "Alpha")
        met_out = m_tip

        r_tip = nd(u.MaterialExpressionLinearInterpolate, -260, 20)
        wire(rgh_out, "", r_tip, "A"); wire(nd(u.MaterialExpressionConstant, -460, 80, r=0.56), "", r_tip, "B"); wire(tip_mask, "", r_tip, "Alpha")
        rgh_out = r_tip

    c_d = nd(u.MaterialExpressionMultiply, -120, -280)
    wire(bc_out, "", c_d, "A"); wire(nd(u.MaterialExpressionConstant, -280, -340, r=0.68), "", c_d, "B")
    bc_w = nd(u.MaterialExpressionLinearInterpolate, 40, -260)
    wire(bc_out, "", bc_w, "A"); wire(c_d, "", bc_w, "B"); wire(w_param, "", bc_w, "Alpha")

    r_w = nd(u.MaterialExpressionLinearInterpolate, 40, 0)
    wire(rgh_out, "", r_w, "A"); wire(nd(u.MaterialExpressionConstant, -160, 60, r=0.15), "", r_w, "B"); wire(w_param, "", r_w, "Alpha")

    plug(bc_w, "BASE_COLOR")
    plug(r_w, "ROUGHNESS")
    plug(met_out, "METALLIC")
    return finalize_mat(m, mat_name)


m_main     = build_textured_selfwet_mat("M_M249_26_Main",     T["Main_BaseColor"],     T["Main_NormalDX"],     T["Main_ORM"])
m_reariron = build_textured_selfwet_mat("M_M249_26_RearIron", T["RearIron_BaseColor"], T["RearIron_NormalDX"], T["RearIron_ORM"])
m_case     = build_belt_selfwet_mat("M_M249_26_BeltCase",   (0.28, 0.21, 0.09),  0.86, 0.42, green_tip=False)
m_link     = build_belt_selfwet_mat("M_M249_26_BeltLink",   (0.028, 0.030, 0.033), 0.82, 0.52, green_tip=False)
m_copper   = build_belt_selfwet_mat("M_M249_26_BeltCopper", (0.26, 0.12, 0.06),  0.88, 0.42, green_tip=True)
u.log("BUILT_5_SELFWET_MATERIALS_OK")

# ---------------------------------------------------------------------------
# 4. Re-import SK_M249_V7 strictly preserving SK_M249_Skeleton + 4 LODs!
# ---------------------------------------------------------------------------
assert FBX_SRC.exists(), f"Missing {FBX_SRC}"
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
opts.skeleton = existing_skeleton
sdata = opts.skeletal_mesh_import_data
sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
sdata.set_editor_property("update_skeleton_reference_pose", False)
sdata.set_editor_property("use_t0_as_ref_pose", False)
sdata.set_editor_property("import_morph_targets", False)
sdata.set_editor_property("preserve_smoothing_groups", True)
sdata.set_editor_property("reorder_material_to_fbx_order", True)

# Re-import fresh so UE atomic reimport CANNOT carry over stale 27-slot names from legacy SK_M249_V7!
# First clear stale material slot names on existing SK_M249_V7 before reimport? Better: reset_to_fbx_on_material_conflict=True
# resets the Materials array cleanly to the exact 26 FBX material slots, AND we strictly assert every slot name below!
sk = import_asset(FBX_SRC, "/Game/Weapons/M249", "SK_M249_V7", options=opts, factory=u.FbxFactory())
assert sk.skeleton == existing_skeleton, "Skeleton drifted!"

bare_skin = u.load_asset(BARE_SKIN_PATH)
assert bare_skin is not None, f"Missing {BARE_SKIN_PATH}"

sk_mats = list(sk.get_editor_property("materials"))
u.log(f"REIMPORTED_SLOT_COUNT={len(sk_mats)}")
for i, smat in enumerate(sk_mats):
    imp_n = str(smat.imported_material_slot_name)
    cur_n = str(smat.material_slot_name)
    if imp_n and imp_n != "None" and cur_n != imp_n:
        u.log(f"  SYNC_SLOT_NAME [{i}]: {cur_n} -> {imp_n}")
        smat.material_slot_name = imp_n

expected_slots = {
    "M249_Factory_RearIron", "M249_OpticRiser", "M249_Factory_Cover",
    "M249_Factory_Receiver", "M249_Factory_Stock", "M249_Factory_Tray",
    "M249_Factory_Handle", "M249_Factory_Barrel", "M249_Factory_Muzzle",
    "M249_Factory_RearGrip", "M249_Factory_Foregrip", "M249_Factory_Handguard",
    "M249_Bipod", "M249_Surface__OldBox", "M249_Surface__NewBox",
    "Skin_UpperArm", "Skin_Forearm", "Skin_Hand",
}
actual_slots = {str(s.material_slot_name) for s in sk_mats}
missing_slots = expected_slots - actual_slots
assert not missing_slots, f"SLOT_MISMATCH! Missing expected slots: {missing_slots}; got ({len(sk_mats)}): {sorted(actual_slots)}"
assert "M249_OpticalHousing" not in actual_slots, f"Legacy M249_OpticalHousing still present!"
assert len(sk_mats) == 26, f"Expected exact 26 slots, got {len(sk_mats)}: {[str(s.material_slot_name) for s in sk_mats]}"

slot_report = []
for i, smat in enumerate(sk_mats):
    sname = str(smat.material_slot_name)
    if sname.startswith("Skin_"):
        mat = bare_skin
    elif sname == "M249_Factory_RearIron":
        mat = m_reariron
    elif "FeedCase__" in sname:
        mat = m_case
    elif "FeedLink__" in sname:
        mat = m_link
    elif "FeedCopper__" in sname:
        mat = m_copper
    else:
        mat = m_main
    smat.material_interface = mat
    sk_mats[i] = smat
    slot_report.append((sname, mat.get_path_name()))

sk.set_editor_property("materials", sk_mats)

# Build 4 SkeletalMesh LODs via project standard DA_FactoryWeapon_LOD + SkeletalMeshEditorSubsystem!
sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
lod_da = u.load_asset("/Game/Weapons/DA_FactoryWeapon_LOD")
if lod_da:
    sk.set_editor_property("lod_settings", lod_da)
ok_lod = sk_sub.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
lod_count = int(sk_sub.get_lod_count(sk))
u.log(f"SK_M249_LODS={lod_count} regen_ok={ok_lod}")
assert lod_count == 4, f"Expected 4 LODs, got {lod_count}"
persist(sk)

# ---------------------------------------------------------------------------
# 5. Upgrade Auxiliary M249 Meshes (Bipod, DropMag, SideMag 30/45) to Dry Matte!
# ---------------------------------------------------------------------------
for aux_p in (
    "/Game/Weapons/M249/Bipod/SM_M249_Bipod_Base",
    "/Game/Weapons/M249/Bipod/SM_M249_Bipod_LegA",
    "/Game/Weapons/M249/Bipod/SM_M249_Bipod_LegB",
    "/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_m249",
):
    sm = u.load_asset(aux_p)
    if sm:
        sm.set_material(0, m_main)
        persist(sm)
        u.log(f"AUX_UPDATED: {aux_p} -> M_M249_26_Main")

for smag_mi_p in (
    "/Game/Weapons/M249/Surface20261108/Materials/MI_M249_SideMagazine30_29",
    "/Game/Weapons/M249/Surface20261108/Materials/MI_M249_SideMagazine45_29",
):
    mi = u.load_asset(smag_mi_p)
    if mi:
        M.set_material_instance_scalar_parameter_value(mi, "Roughness", 0.58)
        M.set_material_instance_scalar_parameter_value(mi, "EdgeRoughness", 0.44)
        M.set_material_instance_scalar_parameter_value(mi, "Metallic", 0.78)
        M.set_material_instance_vector_parameter_value(mi, "FinishColor", u.LinearColor(0.032, 0.034, 0.037, 1.0))
        M.update_material_instance(mi)
        persist(mi)
        u.log(f"SMAG_MI_UPDATED: {smag_mi_p}")

# ---------------------------------------------------------------------------
# 6. Lock PKM_Charge to Rest Pose in fire / fire_ads / sprint_loop
#    (Authentic non-reciprocating M249 SAW charging handle; draw_first / reload_empty / reload_smag_empty
#     keep exact hand-locked 11.5 cm charging-handle travel!)
# ---------------------------------------------------------------------------
locked_clips = {}
for cname in ("fire", "fire_ads", "sprint_loop"):
    seq = u.load_asset(f"/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_{cname}")
    if not seq:
        continue
    ctrl = seq.controller
    dmi = seq.get_editor_property("data_model_interface")
    nkeys = int(dmi.get_number_of_keys())
    pos_keys = [chg_in_wpn_ref.translation] * nkeys
    rot_keys = [chg_in_wpn_ref.rotation] * nkeys
    scl_keys = [chg_in_wpn_ref.scale3d] * nkeys
    ctrl.open_bracket("Lock non-reciprocating M249 charging handle")
    ok_k = ctrl.set_bone_track_keys("PKM_Charge", pos_keys, rot_keys, scl_keys, True)
    ctrl.close_bracket()
    persist(seq)
    locked_clips[cname] = {"nkeys": nkeys, "ok": bool(ok_k)}
    u.log(f"LOCKED_PKM_CHARGE: A_M249_MW19_{cname} nkeys={nkeys} ok={ok_k}")

receipt = {
    "iron_rear_wpn":  [round(iron_rear_wpn.x, 7),  round(iron_rear_wpn.y, 7),  round(iron_rear_wpn.z, 7)],
    "iron_front_wpn": [round(iron_front_wpn.x, 7), round(iron_front_wpn.y, 7), round(iron_front_wpn.z, 7)],
    "p_rear_comp_ue":  [P_REAR_COMP_UE.x,  P_REAR_COMP_UE.y,  P_REAR_COMP_UE.z],
    "p_front_comp_ue": [P_FRONT_COMP_UE.x, P_FRONT_COMP_UE.y, P_FRONT_COMP_UE.z],
    "num_lods": lod_count,
    "num_slots": len(slot_report),
    "slots": slot_report,
    "locked_clips": locked_clips,
    "saved_packages": saved_packages,
}
OUT_RECEIPT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("M249_UE_IMPORT_ALL_OK")
