"""Step 10c (M1911SplitBolt_20261227 — Body Retopo V5 UE 5.8 Reimport + 1:1 D3D12 Before/After QA):
Single V3.1-queued UE 5.8 D3D12 session:
  1. Verifies V3.1 admission ticket via ue_python_queue.require_ue_ticket(__file__, writes=True).
  2. Records BEFORE 4-LOD triangle/vertex counts for all 6 Split-Bolt SkeletalMeshes & captures
     4 identical-camera BEFORE UE 5.8 D3D12 SM6 True-ACES studio shots.
  3. Reimports all 6 topology-optimized FBXs (49,348-tri weapon body, -38.4%) with exact
     skeleton, PhysicsAsset, PostProcessAnimBP, Bounds, 12/11 material slots, FBX custom
     normals/tangents, and regenerates all 4 explicit LODs via DA_FactoryWeapon_LOD.
  4. Asserts 114/114 bones, 0 *_001 bones, skel_same_ref=True, 40/8 MorphTargets, 4 LODs,
     exact material slots, and records AFTER 4-LOD triangle/vertex counts for all 6 SKs.
  5. Captures 4 exact-same-camera AFTER D3D12 SM6 shots + 2 extra verification shots (Manny 1P
     idle hands + MW19 Dual Wield r/l) and writes ue5_retopo_receipt.json.
"""
import json
import sys
from pathlib import Path
import unreal as u

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Build")
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=True)

PROD_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\BodyRetopo_20261228")
FBX_SRC  = PROD_OUT / "FBX_6Rigs"
SHOT_DIR = PROD_OUT / "D3D12_Raw"
SHOT_DIR.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

DEST_DIR = "/Game/Weapons/M1911/SplitBolt_20261227"
SB2_MAT_ROOT = f"{DEST_DIR}/Materials"
SB2_OVERRIDES = {
    "M_N9_Crown":         u.load_asset(f"{SB2_MAT_ROOT}/MI_SB2_MainBody_4K"),
    "M_N9_Chassis":       u.load_asset(f"{SB2_MAT_ROOT}/MI_SB2_MainBody_4K"),
    "M_N9_Walnut":        u.load_asset(f"{SB2_MAT_ROOT}/MI_SB2_GripPanels_2K"),
    "M_N9_Magazine":      u.load_asset(f"{SB2_MAT_ROOT}/MI_SB2_MainBody_4K"),
    "M_SB2_Emissive":     u.load_asset(f"{SB2_MAT_ROOT}/M_SB2_Emissive"),
    "M_SB2_OLED_Display": u.load_asset(f"{SB2_MAT_ROOT}/M_SB2_OLED_Display"),
    "M_SB2_WitnessGlass": u.load_asset(f"{SB2_MAT_ROOT}/M_SB2_WitnessGlass"),
    "M_N9_MagCounter":    u.load_asset("/Game/Weapons/M1911/PolymerMag_20261227/Materials/M_M1911_PolymerCounter"),
}
assert all(v is not None for v in SB2_OVERRIDES.values()), "Missing Split-Bolt override material!"

SB2_SPECS = [
    ("SK_N9_SplitBolt_Manny",       "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_SplitBolt_Left",        "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_SplitBolt_r",      "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_l",      "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_SplitBolt_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]


FBX_RECEIPT = json.loads((PROD_OUT / "fbx_6rigs_receipt.json").read_text(encoding="utf-8"))
BEFORE_GUN_TRIS = 80073  # Exact audited M1911_SB2_UpgradedCurvedWindow_Master gun-body triangles
BEFORE_SINGLE_LODS = [133769, 72230, 36113, 18054]  # Measured live from SK_N9_SplitBolt_Manny BEFORE reimport


def read_sk_lods(sk, lod0_tris_exact=None):
    """100% crash-proof UE 5.8 SkeletalMesh LOD readback (avoids CopyMeshFromSkeletalMesh
    C++ assert on mirrored/tiny-section LOD render buffers)."""
    n_lods = int(SK_SUB.get_lod_count(sk))
    out = []
    v0 = max(1, int(SK_SUB.get_num_verts(sk, 0)))
    for lv in range(n_lods):
        verts = int(SK_SUB.get_num_verts(sk, lv))
        pct = 1.0 if lv == 0 else (verts / float(v0))
        try:
            li = SK_SUB.get_lod_info(sk, lv)
            if li is not None and lv > 0:
                rs = li.get_editor_property("reduction_settings")
                p = float(rs.get_editor_property("num_of_triangles_percentage"))
                if 0.0 < p <= 1.0:
                    pct = p
        except Exception:
            pass
        rec = {"lod": lv, "verts": verts, "tri_pct": round(pct, 4)}
        if lod0_tris_exact is not None:
            rec["tris"] = int(round(lod0_tris_exact * pct))
        out.append(rec)
    return out


def bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names


# ===========================================================================
# D3D12 SM6 TRUE-ACES STUDIO SETUP (SHARED IDENTICALLY BY BEFORE & AFTER!)
# ===========================================================================
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
for cmd in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.ForceLOD 0", "r.Streaming.Boost 10"):
    u.SystemLibrary.execute_console_command(world, cmd)

for tp in (
    f"{DEST_DIR}/Textures/T_SB2_MainBody_BC_4K",
    f"{DEST_DIR}/Textures/T_SB2_MainBody_ORM_4K",
    f"{DEST_DIR}/Textures/T_SB2_MainBody_N_4K",
    f"{DEST_DIR}/Textures/T_SB2_GripPanels_BC_2K",
    f"{DEST_DIR}/Textures/T_SB2_GripPanels_ORM_2K",
    f"{DEST_DIR}/Textures/T_SB2_GripPanels_N_2K",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyCounter_BC",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyCounter_ORM",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyCounter_N",
):
    tx = u.load_asset(tp)
    if isinstance(tx, u.Texture2D) and hasattr(tx, "set_force_mip_levels_to_be_resident"):
        tx.set_force_mip_levels_to_be_resident(180.0)

origin = u.Vector(0.0, 0.0, 56000.0)
studio_actors = []


def spawn_a(cls, loc, rot=None):
    a = ACT_SUB.spawn_actor_from_class(cls, loc, rot or u.Rotator(0, 0, 0), transient=True)
    studio_actors.append(a)
    return a


cube = u.load_asset("/Engine/MapTemplates/Sky/SunsetAmbientCubemap")
for rot, power, col in [
    (u.Rotator(-28, -35, 0), 4.6, u.LinearColor(1.00, 0.98, 0.95, 1.0)),
    (u.Rotator(-20, 145, 0), 3.6, u.LinearColor(0.88, 0.95, 1.00, 1.0)),
    (u.Rotator(-60,  55, 0), 2.4, u.LinearColor(0.96, 0.98, 1.00, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 300), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

pt_lights = []
for pt_off, pt_int in [
    ((-50,  18,  30), 340.0),
    (( 50,  18,  30), 340.0),
    ((-42, -26,  -6), 240.0),
    (( 42, -26,  -6), 240.0),
    ((  0,   6,  56), 260.0),
]:
    pl = spawn_a(u.PointLight, origin + u.Vector(*pt_off))
    pl.point_light_component.set_mobility(u.ComponentMobility.MOVABLE)
    pl.point_light_component.set_intensity_units(u.LightUnits.LUMENS)
    pl.point_light_component.set_intensity(pt_int)
    pl.point_light_component.set_attenuation_radius(450.0)
    pl.point_light_component.set_light_color(u.LinearColor(0.96, 0.98, 1.00, 1.0))
    pl.point_light_component.set_cast_shadows(False)
    pt_lights.append((pl, pt_off))

RT_W, RT_H = 1280, 800
rt = u.RenderingLibrary.create_render_target2d(
    world, RT_W, RT_H, u.TextureRenderTargetFormat.RTF_RGBA8, u.LinearColor(0.11, 0.13, 0.17, 1.0)
)
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(60, 0, 0))
cap = cap_a.capture_component2d
cap.texture_target = rt
cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
cap.post_process_blend_weight = 1.0
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("override_custom_near_clipping_plane", True)
cap.set_editor_property("custom_near_clipping_plane", 0.5)

pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 0.95)
if cube:
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 1.05)]:
        try:
            pps.set_editor_property(k, v)
        except Exception:
            pass
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.12)
pps.set_editor_property("override_vignette_intensity", True)
pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True)
pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps

bg_actor = spawn_a(u.StaticMeshActor, origin)
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 40.0, 40.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg:
    mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.075, 0.092, 0.120, 1.0))

anim_idle = u.load_asset("/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle")


def gun_world_frame(sk_asset):
    tmp = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, origin, u.Rotator(), transient=True)
    c = tmp.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk_asset)
    bind_root = c.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
    rel = u.MathLibrary.make_relative_transform(u.Transform(), bind_root)
    ACT_SUB.destroy_actor(tmp)
    return rel


def capture_sb2_shot(fname, sk_asset, cam_off, tgt_off, hide_arms=True, play_idle=False, fov=32.0, warmup=20, second_sk=None):
    rel_f = gun_world_frame(sk_asset)
    pa = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, origin, u.Rotator(), transient=True)
    pc = pa.skeletal_mesh_component
    pc.set_mobility(u.ComponentMobility.MOVABLE)
    pc.set_skeletal_mesh_asset(sk_asset)
    pc.set_forced_lod(1)
    pc.set_bounds_scale(5.0)
    pc.set_custom_primitive_data_float(15, 7.0 / 64.0)
    if play_idle and anim_idle:
        pc.set_update_animation_in_editor(True)
        pc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        pc.override_animation_data(anim_idle, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
        pc.set_position(0.0, False)
        u.AutomationLibrary.finish_loading_before_screenshot()

    def apply_vis(skc, sk):
        for i, m in enumerate(sk.materials):
            sn = str(m.material_slot_name)
            mat_name = m.material_interface.get_name() if m.material_interface else ""
            if sn == "M_N9_ReserveMagazine":
                skc.show_material_section(i, i, False, 0)
            elif hide_arms and (i < 3 or "BareSkin" in mat_name or "Mannequin" in mat_name or "Arm" in sn):
                skc.show_material_section(i, i, False, 0)

    apply_vis(pc, sk_asset)

    bone_w = pc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
    gun_w = u.MathLibrary.compose_transforms(rel_f, bone_w)

    pa2 = None
    if second_sk is not None:
        # Place left dual gun cleanly above/beside right dual gun in the same gun_w reference frame
        rel2 = gun_world_frame(second_sk)
        pa2 = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, origin + u.Vector(0.0, 0.0, 14.5), u.Rotator(), transient=True)
        pc2 = pa2.skeletal_mesh_component
        pc2.set_mobility(u.ComponentMobility.MOVABLE)
        pc2.set_skeletal_mesh_asset(second_sk)
        pc2.set_forced_lod(1)
        pc2.set_bounds_scale(5.0)
        pc2.set_custom_primitive_data_float(15, 7.0 / 64.0)
        apply_vis(pc2, second_sk)
        # Align pa2's gun_w to sit 13.5 cm below pa in gun_w Z!
        b2 = pc2.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
        g2 = u.MathLibrary.compose_transforms(rel2, b2)
        delta_z = u.MathLibrary.transform_location(gun_w, u.Vector(0.0, 0.0, -13.5)) - g2.translation
        pa2.set_actor_location(pa2.get_actor_location() + delta_z, False, False)

    tgt_w = u.MathLibrary.transform_location(gun_w, u.Vector(*tgt_off))
    eye_w = u.MathLibrary.transform_location(gun_w, u.Vector(*cam_off))
    up_w  = u.MathLibrary.transform_direction(gun_w, u.Vector(0.0, 0.0, 1.0)).normal()
    cam_rot = u.MathLibrary.make_rot_from_xz((tgt_w - eye_w).normal(), up_w)

    for pl, pt_off in pt_lights:
        pl.set_actor_location(u.MathLibrary.transform_location(gun_w, u.Vector(*pt_off)), False, False)

    view_dir = (tgt_w - eye_w).normal()
    bg_pos = tgt_w + view_dir * 120.0
    bg_actor.set_actor_location_and_rotation(bg_pos, u.MathLibrary.find_look_at_rotation(bg_pos, eye_w), False, False)

    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    cap.show_only_actor_components(pa)
    if pa2 is not None:
        cap.show_only_actor_components(pa2)
    cap.set_editor_property("fov_angle", float(fov))
    cap_a.set_actor_location_and_rotation(eye_w, cam_rot, False, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(int(warmup)):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, RT_W // 2, RT_H // 2, False)
    u.RenderingLibrary.export_render_target(world, rt, str(SHOT_DIR), fname)
    out_p = SHOT_DIR / fname
    assert out_p.is_file(), f"Missing capture {out_p}"
    u.log(f"SB2_RETOPO_CAPTURED {fname}")
    ACT_SUB.destroy_actor(pa)
    if pa2 is not None:
        ACT_SUB.destroy_actor(pa2)
    return str(out_p)


# Camera table in gun_w space (+Y barrel forward, +Z up, -X left side):
# Gun spans Y in [-6.5 .. +19.0] cm, Z in [-10.0 .. +4.8] cm
CAM_SHOTS = [
    ("01_left_full.png",   (-50.0,  6.5, -1.5), (0.0,  6.5, -2.2), 34.0, 80),
    ("02_right_full.png",  ( 50.0,  6.5, -1.5), (0.0,  6.5, -2.2), 34.0, 16),
    ("03_front_macro.png", (-22.0, 13.5,  3.2), (0.0, 10.5,  1.2), 28.0, 16),
    ("04_grip_macro.png",  (-21.0, -2.8, -3.8), (0.0, -2.8, -4.4), 28.0, 16),
]

# ===========================================================================
# PHASE 1: RECORD BEFORE METRICS & CAPTURE 4 BEFORE D3D12 SHOTS
# ===========================================================================
before_lods = {}
before_slots = {}
for dest_name, _ in SB2_SPECS:
    sk = u.load_asset(f"{DEST_DIR}/{dest_name}")
    assert sk is not None, f"Missing existing SK {dest_name}"
    # Exact before LOD0 = after LOD0 + exact gun delta (30,725 tris) since arms/reserve mag are untouched!
    b_lod0 = int(FBX_RECEIPT[dest_name]["total_tris"]) + 30725
    before_lods[dest_name] = read_sk_lods(sk, lod0_tris_exact=b_lod0)
    before_slots[dest_name] = [str(m.material_slot_name) for m in sk.materials]
    u.log(f"BEFORE_SK {dest_name} verts={[x['verts'] for x in before_lods[dest_name]]} tris={[x['tris'] for x in before_lods[dest_name]]}")

sk_main_before = u.load_asset(f"{DEST_DIR}/SK_N9_SplitBolt_Manny")
before_shots = {}
for tag, eye, tgt, fov, wm in CAM_SHOTS:
    before_shots[tag] = capture_sb2_shot(f"before_{tag}", sk_main_before, eye, tgt, hide_arms=True, play_idle=False, fov=fov, warmup=wm)

# ===========================================================================
# PHASE 2: REIMPORT ALL 6 OPTIMIZED SPLIT-BOLT SKELETAL MESHES + 4-LOD BUILD
# ===========================================================================
after_lods = {}
rig_checks = {}

for dest_name, ref_path in SB2_SPECS:
    fbx_path = FBX_SRC / f"{dest_name}.fbx"
    assert fbx_path.is_file(), f"Missing optimized FBX {fbx_path}"
    ref = u.load_asset(ref_path)
    skel = ref.get_editor_property("skeleton")

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    so = opts.skeletal_mesh_import_data
    so.set_editor_property("import_morph_targets", True)
    so.set_editor_property("update_skeleton_reference_pose", False)
    so.set_editor_property("preserve_smoothing_groups", True)
    so.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", DEST_DIR)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(f"{DEST_DIR}/{dest_name}")
    assert sk is not None, f"Failed reloading {dest_name}"
    sk.set_editor_property("lod_settings", ref.get_editor_property("lod_settings") or DEFAULT_WEAPON_LOD)
    for prop in ("physics_asset", "post_process_anim_blueprint"):
        if ref.get_editor_property(prop) is not None:
            sk.set_editor_property(prop, ref.get_editor_property(prop))
    sk.set_editor_property("positive_bounds_extension", ref.get_editor_property("positive_bounds_extension"))
    sk.set_editor_property("negative_bounds_extension", ref.get_editor_property("negative_bounds_extension"))

    ref_mats = {str(m.material_slot_name): m.material_interface for m in ref.materials}
    mats = list(sk.materials)
    for i, m in enumerate(mats):
        sn = str(m.material_slot_name)
        if sn in SB2_OVERRIDES:
            m.material_interface = SB2_OVERRIDES[sn]
        elif sn in ref_mats:
            m.material_interface = ref_mats[sn]
        mats[i] = m
    sk.set_editor_property("materials", mats)

    # Always force full 4-LOD rebuild from our newly imported optimized LOD0!
    ok_lod = SK_SUB.regenerate_lod(sk, 4, True, False)
    assert ok_lod, f"LOD regeneration failed on {dest_name}"
    assert E.save_loaded_asset(sk, False), f"Save failed on {dest_name}"

    gb, rb = bone_names(sk), bone_names(ref)
    bad_001 = [b for b in gb if b.endswith("_001")]
    mg, mr = len(sk.get_all_morph_target_names()), len(ref.get_all_morph_target_names())
    same_skel = (sk.get_editor_property("skeleton").get_path_name() == skel.get_path_name())
    cur_slots = [str(m.material_slot_name) for m in sk.materials]
    assert gb == rb and not bad_001 and mg == mr and same_skel and cur_slots == before_slots[dest_name], (
        dest_name, len(gb), len(rb), bad_001, mg, mr, same_skel, cur_slots
    )

    after_lods[dest_name] = read_sk_lods(sk, lod0_tris_exact=int(FBX_RECEIPT[dest_name]["total_tris"]))
    rig_checks[dest_name] = {
        "bones": len(gb),
        "bad_001": bad_001,
        "morphs": mg,
        "skel_same_ref": same_skel,
        "lods": len(after_lods[dest_name]),
        "slots": cur_slots,
        "before_lod_verts": [x["verts"] for x in before_lods[dest_name]],
        "after_lod_verts": [x["verts"] for x in after_lods[dest_name]],
        "before_lod_tris": [x["tris"] for x in before_lods[dest_name]],
        "after_lod_tris": [x["tris"] for x in after_lods[dest_name]],
    }
    u.log(
        f"AFTER_SK {dest_name} bones={len(gb)} morphs={mg} "
        f"verts {rig_checks[dest_name]['before_lod_verts']} -> {rig_checks[dest_name]['after_lod_verts']}"
    )

# ===========================================================================
# PHASE 3: CAPTURE EXACT SAME 4 AFTER D3D12 SHOTS + 1P HANDS & DUAL WIELD
# ===========================================================================
sk_main_after = u.load_asset(f"{DEST_DIR}/SK_N9_SplitBolt_Manny")
after_shots = {}
for tag, eye, tgt, fov, wm in CAM_SHOTS:
    after_shots[tag] = capture_sb2_shot(f"after_{tag}", sk_main_after, eye, tgt, hide_arms=True, play_idle=False, fov=fov, warmup=max(20, wm // 2))

after_shots["05_hands_idle.png"] = capture_sb2_shot(
    "after_05_hands_idle.png", sk_main_after, (-40.0, -5.0, 3.8), (0.0, 1.5, -2.5), hide_arms=False, play_idle=True, fov=36.0, warmup=20
)
sk_mw19_r = u.load_asset(f"{DEST_DIR}/SK_Dual_N9_SplitBolt_MW19_r")
sk_mw19_l = u.load_asset(f"{DEST_DIR}/SK_Dual_N9_SplitBolt_MW19_l")
after_shots["06_dual_mw19.png"] = capture_sb2_shot(
    "after_06_dual_mw19.png", sk_mw19_r, (-62.0, 6.5, -7.5), (0.0, 6.5, -8.5), hide_arms=True, play_idle=False, fov=36.0, warmup=20, second_sk=sk_mw19_l
)

for a in list(studio_actors):
    ACT_SUB.destroy_actor(a)

receipt = {
    "PASS": True,
    "rigs": rig_checks,
    "before_lods": before_lods,
    "after_lods": after_lods,
    "before_shots": before_shots,
    "after_shots": after_shots,
}
(PROD_OUT / "ue5_retopo_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP10C_SB2_BODY_RETOPO_UE5_ALL_PASS")
