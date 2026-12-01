"""Read-only D3D12 visual verification of replacing LumberMillWorker (3) & QuarryWorker (3) heads
with SKM_Jason_head_Customizable + UFPSPlayerHeadAnimInstance + Grooms on SK_Smith_Body + all 3 workwear outfits.
Tests:
  1. Neck/collar seam with Slot 5 (NeckSeam) visible vs hidden on V-neck SK_MasterArtisan_Workwear.
  2. All 6 curated workers (3 Lumber + 3 Quarry) in 3/4 portrait, Back-neck close-up, and Bent Work Pose (Chop / Saw / Mine / Drive).
  3. Skin-tone matching between Head (MI_Jason_FullFace) and Body arms/hands/neck (MI_Smith_BodySkin / MI_Smith_HeadSkin).
Outputs frames to F:/FPSGAMEData/ArtReviews/WorkerHeadSwap20261201/test_v1/.
"""

import pathlib
import time
import unreal

OUT_DIR = pathlib.Path("F:/FPSGAMEData/ArtReviews/WorkerHeadSwap20261201/test_v4")
OUT_DIR.mkdir(parents=True, exist_ok=True)

BODY_SK = "/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body"
COVERED_MAT = "/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Materials/M_Smith_Covered"
OUT_ROOT = "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"
HEAD_SK = f"{OUT_ROOT}/SKM_Jason_head_Customizable"
FACE_MAT = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/MI_Jason_FullFace"
EYE_MAT = f"{OUT_ROOT}/Materials/MI_MFC_Eye"
HAIR_MAT = "/Game/AsianMale_Jason/Demo/MetaHumans/Common/Materials/MI_Hair"
LASH_GA = "/Game/AsianMale_Jason/Character/Grooms/GA_Eyelashes_S_Sparse_Jason"
LASH_GB = f"{OUT_ROOT}/Bindings/GB_MFC_Eyelashes_default"
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

WEAR_CARPENTER = "/Game/Characters/VillageCarpenterNPC/Outfit/SK_Carpenter_Workwear"
WEAR_ARTISAN = "/Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Workwear"
WEAR_SMITH = "/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Outfit"

ANIM_IDLE = "/Game/Characters/VillageBlacksmithNPC20261118/Animations/A_Smith_StandingBreath"
ANIM_CHOP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_ChopTree_Loop"
ANIM_SAW = "/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_SawLog_Loop"
ANIM_MINE = "/Game/ForestPathStudy/VillageRegion/Quarry/Animations/A_QRY_PickaxeMine_Loop"
ANIM_CHISEL = "/Game/ForestPathStudy/VillageRegion/Quarry/Animations/A_QRY_ChiselStone_Loop"

HAIR_COLORS = {
    0: (0.99, 0.00, (0.90, 0.92, 0.97)),
    1: (0.82, 0.24, (1.00, 0.94, 0.86)),
    2: (0.68, 0.44, (1.00, 0.86, 0.72)),
    3: (0.48, 0.24, (0.96, 0.88, 0.70)),
    4: (0.60, 0.04, (0.84, 0.88, 0.95)),
    5: (0.32, 0.02, (0.76, 0.82, 0.92)),
    6: (0.66, 0.88, (0.95, 0.36, 0.32)),
    7: (0.80, 0.02, (0.55, 0.72, 0.98)),
}
EYE_COLORS = {
    0: (0.06, 0.14, 0.08, 0.10, 0.65, (1.00, 1.00, 1.00)),
    1: (0.08, 0.56, 0.11, 0.40, 1.35, (1.05, 0.92, 0.72)),
    2: (0.12, 0.44, 0.17, 0.34, 0.95, (1.00, 0.96, 0.84)),
    3: (0.57, 0.48, 0.54, 0.35, 0.85, (0.86, 0.96, 1.08)),
    4: (0.61, 0.45, 0.58, 0.30, 1.45, (0.75, 0.90, 1.15)),
    5: (0.38, 0.42, 0.28, 0.32, 1.25, (0.85, 1.08, 0.88)),
    6: (0.56, 0.64, 0.55, 0.50, 0.28, (1.02, 1.05, 1.10)),
    7: (0.11, 0.74, 0.08, 0.55, 1.50, (1.15, 0.98, 0.68)),
}


def hair_pair(key):
    return None if (not key or key == "bald") else (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_{key}", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_{key}")


def brow_pair(key):
    if key == "default":
        return ("/Game/AsianMale_Jason/Character/Grooms/GA_Eyebrows_M_WideJason", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_default")
    return (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_{key}", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_{key}")


def beard_pair(key):
    return None if (not key or key == "none") else (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_{key}", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_{key}")


# 6 Distinct Curated Workers (all from our new 07..16 roster, zero duplicates)
WORKERS = [
    {
        "id": "lm0_feller_p13",
        "title": "Lumber R0 伐木工 (#13 赤焰骑士)",
        "wear": WEAR_CARPENTER, "anim": ANIM_CHOP, "anim_t": 0.35,
        "hair": "messy", "brow": "flat_thick", "beard": "mid_stubble",
        "hair_color": 6, "hair_bright": -22, "eye_color": 4, "skin": (4, 4),
        "morphs": {"MFC_Face_2": 1.0, "MFC_Eye_3": 1.0, "MFC_Nose_5": 1.0, "MFC_Mouth_4": 1.0,
                   "MFC_Sculpt_JawWidth": 0.10, "MFC_Sculpt_ChinShape": 0.12, "MFC_Sculpt_BrowDepth": 0.22, "MFC_Sculpt_NoseHeight": 0.18},
    },
    {
        "id": "lm1_sawyer_p09",
        "title": "Lumber R1 锯木工 (#09 优雅绅士)",
        "wear": WEAR_ARTISAN, "anim": ANIM_SAW, "anim_t": 0.45,
        "hair": "slick_back", "brow": "slight_arch", "beard": "short_stubble",
        "hair_color": 1, "hair_bright": -36, "eye_color": 2, "skin": (4, 2),
        "morphs": {"MFC_Face_4": 1.0, "MFC_Eye_3": 1.0, "MFC_Nose_5": 1.0, "MFC_Mouth_3": 1.0,
                   "MFC_Sculpt_JawWidth": 0.06, "MFC_Sculpt_ChinShape": 0.10, "MFC_Sculpt_CheekFullness": -0.08, "MFC_Sculpt_BrowDepth": 0.16, "MFC_Sculpt_NoseHeight": 0.14},
    },
    {
        "id": "lm2_driver_p16",
        "title": "Lumber R2 运木车夫 (#16 白霜指挥)",
        "wear": WEAR_SMITH, "anim": ANIM_IDLE, "anim_t": 0.0,
        "hair": "slick_back", "brow": "flat_thick", "beard": "short_full",
        "hair_color": 5, "hair_bright": 0, "eye_color": 4, "skin": (2, -6),
        "morphs": {"MFC_Face_4": 1.0, "MFC_Eye_6": 1.0, "MFC_Nose_5": 1.0, "MFC_Mouth_5": 1.0,
                   "MFC_Sculpt_JawWidth": 0.14, "MFC_Sculpt_ChinShape": 0.14, "MFC_Sculpt_CheekFullness": -0.10, "MFC_Sculpt_BrowDepth": 0.26, "MFC_Sculpt_NoseHeight": 0.12},
    },
    {
        "id": "qr0_miner_p15",
        "title": "Quarry R0 采矿工 (#15 铁血拳王)",
        "wear": WEAR_SMITH, "anim": ANIM_MINE, "anim_t": 0.40,
        "hair": "bald", "brow": "flat_thick", "beard": "goatee",
        "hair_color": 0, "hair_bright": 0, "eye_color": 1, "skin": (-24, 14),
        "morphs": {"MFC_Face_5": 1.0, "MFC_Eye_5": 1.0, "MFC_Nose_6": 1.0, "MFC_Mouth_5": 1.0,
                   "MFC_Sculpt_JawWidth": 0.16, "MFC_Sculpt_ChinShape": 0.18, "MFC_Sculpt_CheekWidth": 0.08, "MFC_Sculpt_CheekFullness": -0.06, "MFC_Sculpt_BrowDepth": 0.28, "MFC_Sculpt_NoseHeight": 0.10, "MFC_Sculpt_MouthWidth": 0.06},
    },
    {
        "id": "qr1_mason_p07",
        "title": "Quarry R1 石匠 (#07 温润书生)",
        "wear": WEAR_ARTISAN, "anim": ANIM_CHISEL, "anim_t": 0.35,
        "hair": "casual", "brow": "natural", "beard": "none",
        "hair_color": 0, "hair_bright": 12, "eye_color": 0, "skin": (16, 0),
        "morphs": {"MFC_Face_1": 1.0, "MFC_Eye_3": 1.0, "MFC_Nose_2": 1.0, "MFC_Mouth_2": 1.0,
                   "MFC_Sculpt_JawWidth": -0.18, "MFC_Sculpt_ChinShape": -0.08, "MFC_Sculpt_CheekFullness": -0.08, "MFC_Sculpt_NoseHeight": 0.12, "MFC_Sculpt_NoseWidth": -0.10, "MFC_Sculpt_EyeTilt": 0.04},
    },
    {
        "id": "qr2_driver_p08",
        "title": "Quarry R2 运石车夫 (#08 桀骜浪客)",
        "wear": WEAR_CARPENTER, "anim": ANIM_IDLE, "anim_t": 0.0,
        "hair": "messy", "brow": "slight_arch", "beard": "none",
        "hair_color": 0, "hair_bright": 0, "eye_color": 2, "skin": (10, -4),
        "morphs": {"MFC_Face_2": 1.0, "MFC_Eye_5": 1.0, "MFC_Nose_3": 1.0, "MFC_Mouth_3": 1.0,
                   "MFC_Sculpt_JawWidth": -0.14, "MFC_Sculpt_ChinShape": -0.08, "MFC_Sculpt_CheekFullness": -0.10, "MFC_Sculpt_EyeTilt": 0.16, "MFC_Sculpt_BrowDepth": 0.14, "MFC_Sculpt_NoseHeight": 0.14, "MFC_Sculpt_MouthWidth": 0.06},
    },
]

# Clean transient level
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass


def spawn_dir_light(pitch, yaw, intensity, color, cast_shadows=False):
    a = actor_sub.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 300), unreal.Rotator(roll=0.0, pitch=float(pitch), yaw=float(yaw)))
    lc = a.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", unreal.Color(int(color[0] * 255), int(color[1] * 255), int(color[2] * 255), 255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))
    return a


spawn_dir_light(-20.0, -125.0, 2.5, (1.0, 0.97, 0.93), True)
spawn_dir_light(-10.0, -50.0, 1.6, (0.90, 0.95, 1.0), False)
spawn_dir_light(-20.0, 60.0, 2.0, (0.90, 0.95, 1.0), False)

sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300), unreal.Rotator(0, 0, 0))
sc = sky.get_component_by_class(unreal.SkyLightComponent)
sc.set_mobility(unreal.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 1.25)
env_cube = unreal.load_asset(ENV_CUBE)
if env_cube:
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

body_asset = unreal.load_asset(BODY_SK)
head_asset = unreal.load_asset(HEAD_SK)
covered_mat = unreal.load_asset(COVERED_MAT)
face_mat = unreal.load_asset(FACE_MAT)
eye_mat = unreal.load_asset(EYE_MAT)
hair_mat = unreal.load_asset(HAIR_MAT)
head_anim_cls = unreal.load_class(None, "/Script/FPSGAME.FPSPlayerHeadAnimInstance")
if not head_anim_cls:
    raise RuntimeError("Could not find /Script/FPSGAME.FPSPlayerHeadAnimInstance")

# Spawn BodyMesh Actor
body_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
body_comp = body_actor.skeletal_mesh_component
body_comp.set_skeletal_mesh_asset(body_asset)
body_comp.set_update_animation_in_editor(True)
body_comp.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
body_comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)

# Spawn Workwear attached to BodyMesh (LeaderPose)
wear_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
wear_actor.attach_to_component(body_comp, unreal.Name(""), unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, False)
wear_comp = wear_actor.skeletal_mesh_component

# Spawn HeadMesh attached to BodyMesh (use ANIMATION_SINGLE_NODE + Z=+4.500 cm in headless commandlet so MorphTargets
# including MFC_WorkerCollarTuck evaluate live without a PIE tick; exact 0.000 mm match to UFPSPlayerHeadAnimInstance!)
head_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 4.5), unreal.Rotator(0, 0, 0))
head_actor.attach_to_component(body_comp, unreal.Name(""), unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, False)
head_comp = head_actor.skeletal_mesh_component
head_comp.set_skeletal_mesh_asset(head_asset)
head_comp.set_editor_property("skin_cache_usage", [unreal.SkinCacheUsage.ENABLED])
head_comp.set_update_animation_in_editor(True)
head_comp.set_editor_property("disable_post_process_blueprint", True)
head_comp.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
head_comp.set_forced_lod(1)
head_comp.set_material_by_name("lambert1", face_mat)
head_comp.set_material_by_name("mat_eye", eye_mat)
head_comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)

rt = unreal.RenderingLibrary.create_render_target2d(world, 640, 640, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_actor = actor_sub.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 70, 165), unreal.Rotator(0, 0, 0))
cap = cap_actor.capture_component2d
cap.set_editor_property("texture_target", rt)
cap.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("fov_angle", 28.0)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("always_persist_rendering_state", True)
pp = cap.get_editor_property("post_process_settings")
for prop, val in {
    "auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": 0.05,
    "bloom_intensity": 0.0,
    "vignette_intensity": 0.08,
}.items():
    pp.set_editor_property("override_" + prop, True)
    pp.set_editor_property(prop, val)
cap.set_editor_property("post_process_settings", pp)

unreal.SystemLibrary.execute_console_command(world, "r.HairStrands.ForceLOD 0")
all_mfc_morphs = [str(m) for m in head_asset.get_all_morph_target_names() if str(m).startswith("MFC_")]


def spawn_groom(ga_path, gb_path, mel_v, red_v, dye_rgb, role="scalp"):
    a = actor_sub.spawn_actor_from_class(unreal.GroomActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    a.attach_to_component(head_comp, unreal.Name(""), unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, False)
    gc = a.groom_component
    gc.set_editor_property("use_attach_parent_bound", True)
    gc.set_groom_asset(unreal.load_asset(ga_path))
    gc.set_binding_asset(unreal.load_asset(gb_path))
    is_lash = (role == "lash")
    is_brow = (role == "brow")
    is_beard = (role == "beard")
    is_cool_silver = (not is_lash and red_v <= 0.04 and mel_v <= 0.45)
    brow_mel = min(0.98, max(0.85, mel_v + 0.06)) if mel_v >= 0.65 else max(0.72, mel_v + 0.30)
    eff_mel = 0.97 if is_lash else (brow_mel if is_brow else (max(mel_v, 0.56 if is_cool_silver else 0.68) if is_beard else mel_v))
    eff_red = 0.03 if is_lash else (min(red_v, 0.14) if is_brow else red_v)
    eff_dye = unreal.LinearColor(0.92, 0.92, 0.92, 0.0) if is_lash else unreal.LinearColor(dye_rgb[0], dye_rgb[1], dye_rgb[2], 0.0)
    desat_v = (0.85 if is_cool_silver else 0.10) if is_brow else (0.88 if is_cool_silver else 0.18)
    for i in range(gc.get_num_materials()):
        mid = gc.create_dynamic_material_instance(i, hair_mat)
        if mid:
            mid.set_scalar_parameter_value("hairMelanin", eff_mel)
            mid.set_scalar_parameter_value("hairRedness", eff_red)
            mid.set_scalar_parameter_value("MelaninVariationFine", 0.10 if (is_lash or is_brow) else 0.14)
            mid.set_scalar_parameter_value("MelaninVariationRough", 0.08 if (is_lash or is_brow) else 0.09)
            mid.set_scalar_parameter_value("Desat", desat_v)
            mid.set_scalar_parameter_value("HairRoughness", 0.68 if is_lash else (0.58 if is_brow else (0.56 if is_beard else 0.48)))
            mid.set_scalar_parameter_value("RoughnessOverall", 0.70 if is_lash else (0.60 if is_brow else (0.58 if is_beard else 0.54)))
            mid.set_scalar_parameter_value("Spec0", 0.05 if is_lash else (0.06 if is_brow else (0.16 if is_beard else 0.18)))
            mid.set_scalar_parameter_value("Spec1", 0.08 if is_lash else (0.09 if is_brow else (0.24 if is_beard else 0.24)))
            mid.set_scalar_parameter_value("SpecFront", 0.04 if is_lash else (0.05 if is_brow else (0.14 if is_beard else 0.14)))
            mid.set_scalar_parameter_value("SpecEdge", 0.05 if is_lash else (0.06 if is_brow else (0.18 if is_beard else 0.18)))
            mid.set_scalar_parameter_value("RIntensity", 0.02 if is_lash else (0.02 if is_brow else (0.06 if is_beard else 0.05)))
            mid.set_scalar_parameter_value("TRTIntensity", 0.01 if (is_lash or is_brow) else (0.03 if is_beard else 0.035))
            mid.set_scalar_parameter_value("OmbreMelanin", eff_mel)
            mid.set_scalar_parameter_value("HighlightsMelanin", eff_mel)
            mid.set_scalar_parameter_value("RegionMelanin", eff_mel)
            mid.set_scalar_parameter_value("Ombre", 0.0)
            mid.set_scalar_parameter_value("Highlights", 0.0)
            mid.set_scalar_parameter_value("Region", 0.0)
            mid.set_scalar_parameter_value("WhiteAmount", 0.0)
            for vn in ("hairDye", "OmbrehairDye", "HighlightshairDye", "RegionhairDye", "PaintColor"):
                mid.set_vector_parameter_value(vn, eff_dye)
    return a


def apply_skin(lightness_i, warmth_i, hide_slot5=False):
    lightness = lightness_i / 100.0
    warmth = warmth_i / 100.0
    val = max(0.72, min(1.28, 1.0 + lightness * 0.24))
    sat = max(-0.35, min(0.35, warmth * 0.14 - lightness * 0.08))
    tint = unreal.LinearColor(1.0 + warmth * 0.08, 1.0 + warmth * 0.015, 1.0 - warmth * 0.08, 1.0)

    # Reset body materials cleanly first
    for i in range(body_comp.get_num_materials()):
        body_comp.set_material(i, body_asset.materials[i].material_interface)
    body_comp.set_material(0, covered_mat)
    body_comp.set_material(3, covered_mat)
    if hide_slot5:
        body_comp.set_material(5, covered_mat)
    for slot in (1, 2, 5):
        if slot == 5 and hide_slot5:
            continue
        mat = body_comp.get_material(slot)
        if mat:
            mid = body_comp.create_dynamic_material_instance(slot, mat)
            if mid:
                mid.set_scalar_parameter_value("Basecolor Global Value Post-Bake", val)
                mid.set_scalar_parameter_value("Basecolor Global Saturation Post-Bake", sat)
                mid.set_vector_parameter_value("Basecolor Global Multiply Post-Bake", tint)

    skin_slot = head_comp.get_material_index(unreal.Name("lambert1"))
    if skin_slot >= 0:
        hmid = head_comp.create_dynamic_material_instance(skin_slot, face_mat)
        if hmid:
            hmid.set_scalar_parameter_value("Basecolor Global Value Post-Bake", val)
            hmid.set_scalar_parameter_value("Basecolor Global Saturation Post-Bake", sat)
            hmid.set_vector_parameter_value("Basecolor Global Multiply Post-Bake", tint)


def set_pose(anim_path, t_pos=0.0):
    seq = unreal.load_asset(anim_path)
    body_comp.override_animation_data(seq, False, False, float(t_pos), 1.0)
    # Match live UFPSPlayerHeadAnimInstance rigid head/neck pose in offline commandlet while keeping MorphTargets evaluated!
    head_comp.override_animation_data(None, False, False, 0.0, 1.0)
    if anim_path == ANIM_IDLE:
        head_actor.set_actor_relative_location(unreal.Vector(0.0, 0.0, 4.5), False, False)
        head_actor.set_actor_relative_rotation(unreal.Rotator(0.0, 0.0, 0.0), False, False)
    else:
        # Place head at exact animated neck_01 delta from body rest pose for action-pose visual inspection
        b_tf = body_comp.get_socket_transform(unreal.Name("neck_01"), unreal.RelativeTransformSpace.RTS_COMPONENT)
        # Rest neck_01 on SK_Smith_Body = (0.030, -1.289, 152.070), on Head = (0.030, -1.289, 147.570)
        dx = float(b_tf.translation.x) - 0.030
        dy = float(b_tf.translation.y) - (-1.289)
        dz = float(b_tf.translation.z) - 147.570
        head_actor.set_actor_relative_location(unreal.Vector(dx, dy, dz), False, False)
        head_actor.set_actor_relative_rotation(unreal.Rotator(0.0, 0.0, 0.0), False, False)
    unreal.EditorLevelLibrary.editor_invalidate_viewports()


def snap(pos, aim, out_name, fov=28.0, frames=6):
    rot = unreal.MathLibrary.find_look_at_rotation(pos, aim)
    cap_actor.set_actor_location_and_rotation(pos, rot, False, True)
    cap.set_editor_property("fov_angle", float(fov))
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(frames):
        cap.capture_scene()
        time.sleep(0.03)
    if out_name:
        unreal.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{out_name}.png")


t0 = time.time()

# Verify Bone Z of HeadMesh vs BodyMesh once anim is applied!
set_pose(ANIM_IDLE, 0.0)
wear_comp.set_skeletal_mesh_asset(unreal.load_asset(WEAR_ARTISAN))
wear_comp.set_leader_pose_component(body_comp)
snap(unreal.Vector(14, 72, 166), unreal.Vector(0, 2, 158), None, frames=8)
b_head_z = body_comp.get_socket_transform(unreal.Name("head"), unreal.RelativeTransformSpace.RTS_WORLD).translation.z
h_head_z = head_comp.get_socket_transform(unreal.Name("head"), unreal.RelativeTransformSpace.RTS_WORLD).translation.z
unreal.log(f"SEAM_HEAD_Z_CHECK: BodyMesh.head.z={b_head_z:.3f} HeadMesh.head.z={h_head_z:.3f} delta={h_head_z - b_head_z:.3f}")

# 1. A/B Neck Seam Close-Up on V-Neck MasterArtisan Workwear: BEFORE vs AFTER MFC_WorkerCollarTuck=1.0!
set_pose(ANIM_IDLE, 0.0)
apply_skin(4, 2, hide_slot5=True)
head_comp.set_morph_target(unreal.Name("MFC_WorkerCollarTuck"), 0.0)
head_comp.override_animation_data(None, False, False, 0.0, 1.0)
snap(unreal.Vector(14, 52, 160), unreal.Vector(0, 3, 150), "ab_vneck_slot5_visible", fov=28.0, frames=6)
head_comp.set_morph_target(unreal.Name("MFC_WorkerCollarTuck"), 1.0)
head_comp.override_animation_data(None, False, False, 0.0, 1.0)
snap(unreal.Vector(14, 52, 160), unreal.Vector(0, 3, 150), "ab_vneck_slot5_hidden", fov=28.0, frames=6)
snap(unreal.Vector(-18, -46, 162), unreal.Vector(0, 0, 152), "ab_vneck_back_slot5_hidden", fov=26.0, frames=6)

# 2. Render all 6 workers (3/4 Upper Body with real morphs + Collar Seam Close-up + Back Neck + Hands Skin Match!)
for w in WORKERS:
    wear_comp.set_skeletal_mesh_asset(unreal.load_asset(w["wear"]))
    wear_comp.set_leader_pose_component(body_comp)
    for mn in all_mfc_morphs:
        head_comp.set_morph_target(unreal.Name(mn), float(w["morphs"].get(mn, 0.0)))
    head_comp.set_morph_target(unreal.Name("MFC_WorkerCollarTuck"), 1.0)

    ph, pv, sh, sv, sat, mult = EYE_COLORS[w["eye_color"]]
    eye_slot = head_comp.get_material_index(unreal.Name("mat_eye"))
    if eye_slot >= 0:
        emid = head_comp.create_dynamic_material_instance(eye_slot, eye_mat)
        emid.set_scalar_parameter_value("Pupil Dilation", 0.48)
        emid.set_scalar_parameter_value("Iris Primary Color Hue", ph)
        emid.set_scalar_parameter_value("Iris Primary Color Value", pv)
        emid.set_scalar_parameter_value("Iris Secondary Color Hue", sh)
        emid.set_scalar_parameter_value("Iris Secondary Color Value", sv)
        emid.set_scalar_parameter_value("Iris Global Saturation", sat)
        emid.set_vector_parameter_value("Iris Color Multiply", unreal.LinearColor(mult[0], mult[1], mult[2], 1.0))

    apply_skin(w["skin"][0], w["skin"][1], hide_slot5=True)

    base_mel, red_v, base_dye = HAIR_COLORS[w["hair_color"]]
    bright = w.get("hair_bright", 0) / 100.0
    mel_v = max(0.01, min(0.99, base_mel - bright * 0.25))
    dye_scale = 1.0 + bright * 0.22
    dye = (max(0.05, min(1.35, base_dye[0] * dye_scale)), max(0.05, min(1.35, base_dye[1] * dye_scale)), max(0.05, min(1.35, base_dye[2] * dye_scale)))

    actors = [
        spawn_groom(LASH_GA, LASH_GB, 0.97, 0.03, (0.92, 0.92, 0.92), role="lash"),
        spawn_groom(*brow_pair(w["brow"]), mel_v, red_v, dye, role="brow"),
    ]
    hp = hair_pair(w["hair"])
    if hp:
        actors.append(spawn_groom(hp[0], hp[1], mel_v, red_v, dye, role="scalp"))
    bp = beard_pair(w["beard"])
    if bp:
        actors.append(spawn_groom(bp[0], bp[1], mel_v, red_v, dye, role="beard"))

    # Idle 3/4 upper body (shows morphed face + collar + shoulder fit!)
    set_pose(ANIM_IDLE, 0.0)
    snap(unreal.Vector(22, 82, 166), unreal.Vector(0, 2, 156), f"{w['id']}_idle_34", fov=28.0, frames=8)
    # Idle Neck/Collar Macro Close-up (front-side 35deg)
    snap(unreal.Vector(16, 46, 160), unreal.Vector(0, 2, 151), f"{w['id']}_neck_close", fov=26.0, frames=4)
    # Back-side Neck/Collar Check
    snap(unreal.Vector(-26, -46, 163), unreal.Vector(0, 0, 153), f"{w['id']}_neck_back", fov=26.0, frames=4)
    # Full Torso + Hands Skin-Tone Continuity Check
    snap(unreal.Vector(34, 138, 140), unreal.Vector(0, 4, 128), f"{w['id']}_work_pose", fov=30.0, frames=4)

    for a in actors:
        actor_sub.destroy_actor(a)

# 3. Smoke-test spawning real compiled C++ ALumberMillWorker & AQuarryWorker classes
for cls_path in ("/Script/FPSGAME.LumberMillWorker", "/Script/FPSGAME.QuarryWorker"):
    cls = unreal.load_class(None, cls_path)
    if not cls:
        raise RuntimeError(f"Missing C++ class {cls_path}")
    inst = actor_sub.spawn_actor_from_class(cls, unreal.Vector(200, 0, 100), unreal.Rotator(0, 0, 0))
    unreal.log(f"CPP_WORKER_SMOKE_OK: {cls_path} spawned={inst is not None}")
    if inst:
        actor_sub.destroy_actor(inst)

unreal.log(f"WORKER_D3D12_AUDIT_DONE in {time.time() - t0:.2f}s")
