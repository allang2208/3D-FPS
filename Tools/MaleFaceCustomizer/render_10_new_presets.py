"""D3D12 (r.Substrate=True) renderer for 10 new curated Male face presets (07..16).
Uses exact runtime parameters from FPSFaceCustomizationTypes.h & FPSFaceCustomizationApply.cpp (v2 hair/brow polish).
Outputs 3/4 portrait frames + 65deg side profile frames to F:/FPSGAMEData/ArtReviews/MaleFaceCustomizer20261129/presets_10_v1/.
"""

import json
import pathlib
import time
import unreal

OUT_DIR = pathlib.Path("F:/FPSGAMEData/ArtReviews/MaleFaceCustomizer20261129/presets_10_v2")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_ROOT = "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"
HEAD_PATH = f"{OUT_ROOT}/SKM_Jason_head_Customizable"
BODY_PATH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base"
FACE_MAT_PATH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/MI_Jason_FullFace"
EYE_MAT_PATH = f"{OUT_ROOT}/Materials/MI_MFC_Eye"
HAIR_MAT_PATH = "/Game/AsianMale_Jason/Demo/MetaHumans/Common/Materials/MI_Hair"
ENV_CUBE_PATH = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"
LASH_GA = "/Game/AsianMale_Jason/Character/Grooms/GA_Eyelashes_S_Sparse_Jason"
LASH_GB = f"{OUT_ROOT}/Bindings/GB_MFC_Eyelashes_default"

CAM_34 = (unreal.Vector(12.0, 58.0, 163.0), unreal.Vector(0.0, 5.0, 161.6), 28.0)
CAM_SIDE = (unreal.Vector(46.0, 26.0, 162.8), unreal.Vector(0.0, 5.0, 161.4), 28.0)

# Exact HairColors[8] from FPSFaceCustomizationTypes.h (with v2 jet-black)
HAIR_COLORS = {
    0: (0.99, 0.00, (0.90, 0.92, 0.97)),  # 墨黑
    1: (0.82, 0.24, (1.00, 0.94, 0.86)),  # 深褐
    2: (0.68, 0.44, (1.00, 0.86, 0.72)),  # 栗棕
    3: (0.48, 0.24, (0.96, 0.88, 0.70)),  # 亚麻金
    4: (0.60, 0.04, (0.84, 0.88, 0.95)),  # 冷灰棕
    5: (0.32, 0.02, (0.76, 0.82, 0.92)),  # 冷银灰
    6: (0.66, 0.88, (0.95, 0.36, 0.32)),  # 暗酒红
    7: (0.80, 0.02, (0.55, 0.72, 0.98)),  # 炭蓝黑
}

# Exact EyeColors[8] from FPSFaceCustomizationTypes.h
EYE_COLORS = {
    0: (0.06, 0.14, 0.08, 0.10, 0.65, (1.00, 1.00, 1.00)),  # 深黑棕
    1: (0.08, 0.56, 0.11, 0.40, 1.35, (1.05, 0.92, 0.72)),  # 暖琥珀
    2: (0.12, 0.44, 0.17, 0.34, 0.95, (1.00, 0.96, 0.84)),  # 浅榛棕
    3: (0.57, 0.48, 0.54, 0.35, 0.85, (0.86, 0.96, 1.08)),  # 冷灰蓝
    4: (0.61, 0.45, 0.58, 0.30, 1.45, (0.75, 0.90, 1.15)),  # 深海蓝
    5: (0.38, 0.42, 0.28, 0.32, 1.25, (0.85, 1.08, 0.88)),  # 森林绿
    6: (0.56, 0.64, 0.55, 0.50, 0.28, (1.02, 1.05, 1.10)),  # 冰银灰
    7: (0.11, 0.74, 0.08, 0.55, 1.50, (1.15, 0.98, 0.68)),  # 暗金瞳
}


def hair_pair(key):
    if not key or key == "bald":
        return None
    return (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_{key}", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_{key}")


def brow_pair(key):
    if key == "default":
        return ("/Game/AsianMale_Jason/Character/Grooms/GA_Eyebrows_M_WideJason", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_default")
    return (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_{key}", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_{key}")


def beard_pair(key):
    if not key or key == "none":
        return None
    return (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_{key}", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_{key}")


# 10 New Harmonious Curated Male Presets (07..16) — v2 Art-Directed Polish
PRESETS_10 = [
    {
        "id": "p07_gentle_scholar",
        "num": 7,
        "name": "温润书生",
        "tagline": "清秀瓜子 · 星眸温润 · 自然蓬松黑发",
        "hair_key": "casual", "brow_key": "natural", "beard_key": "none",
        "hair_color_id": 0, "eye_color_id": 0, "hair_bright": 12,
        "face_id": 1, "eye_id": 3, "nose_id": 2, "mouth_id": 2,
        "sculpt": {"JawWidth": -18, "ChinShape": -8, "CheekFullness": -8, "NoseHeight": 12, "NoseWidth": -10, "EyeTilt": 4},
        "skin": (16, 0),
    },
    {
        "id": "p08_wild_rogue",
        "num": 8,
        "name": "桀骜浪客",
        "tagline": "俊朗窄颌 · 锐利丹凤 · 墨黑凌乱微卷",
        "hair_key": "messy", "brow_key": "slight_arch", "beard_key": "none",
        "hair_color_id": 0, "eye_color_id": 2, "hair_bright": 0,
        "face_id": 2, "eye_id": 5, "nose_id": 3, "mouth_id": 3,
        "sculpt": {"JawWidth": -14, "ChinShape": -8, "CheekFullness": -10, "EyeTilt": 16, "BrowDepth": 14, "NoseHeight": 14, "MouthWidth": 6},
        "skin": (10, -4),
    },
    {
        "id": "p09_suave_gentleman",
        "num": 9,
        "name": "优雅绅士",
        "tagline": "棱角方颌 · 星眸剑眼 · 深褐背头浅胡茬",
        "hair_key": "slick_back", "brow_key": "slight_arch", "beard_key": "short_stubble",
        "hair_color_id": 1, "eye_color_id": 2, "hair_bright": -36,
        "face_id": 4, "eye_id": 3, "nose_id": 5, "mouth_id": 3,
        "sculpt": {"JawWidth": 6, "ChinShape": 10, "CheekFullness": -8, "BrowDepth": 16, "NoseHeight": 14},
        "skin": (4, 2),
    },
    {
        "id": "p10_golden_ranger",
        "num": 10,
        "name": "金发游侠",
        "tagline": "俊朗剑目 · 森林绿眸 · 亚麻金自然蓬松",
        "hair_key": "casual", "brow_key": "slight_arch", "beard_key": "none",
        "hair_color_id": 3, "eye_color_id": 5, "hair_bright": -10,
        "face_id": 2, "eye_id": 3, "nose_id": 3, "mouth_id": 3,
        "sculpt": {"JawWidth": -16, "ChinShape": -6, "CheekFullness": -18, "BrowDepth": 20, "NoseHeight": 18, "NoseWidth": -10, "EyeTilt": 10},
        "skin": (16, -2),
    },
    {
        "id": "p11_ink_swordsman",
        "num": 11,
        "name": "黑发剑客",
        "tagline": "窄颌薄唇 · 暗金丹凤 · 墨黑中长层次",
        "hair_key": "layered", "brow_key": "slight_arch", "beard_key": "none",
        "hair_color_id": 0, "eye_color_id": 7, "hair_bright": 6,
        "face_id": 2, "eye_id": 5, "nose_id": 2, "mouth_id": 1,
        "sculpt": {"JawWidth": -18, "ChinShape": -14, "ChinLength": 4, "CheekFullness": -14, "EyeTilt": 20, "EyeHeight": 6, "NoseHeight": 16, "LipThickness": -8},
        "skin": (18, -6),
    },
    {
        "id": "p12_sly_bounty",
        "num": 12,
        "name": "诡谲赏金",
        "tagline": "墨黑背头 · 断眉冷瞳 · 雅痞山羊胡",
        "hair_key": "slick_back", "brow_key": "slit", "beard_key": "goatee",
        "hair_color_id": 0, "eye_color_id": 3, "hair_bright": 4,
        "face_id": 4, "eye_id": 4, "nose_id": 4, "mouth_id": 1,
        "sculpt": {"JawWidth": -6, "CheekHeight": 12, "CheekFullness": -10, "BrowDepth": 22, "EyeTilt": 12},
        "skin": (-4, 4),
    },
    {
        "id": "p13_crimson_knight",
        "num": 13,
        "name": "赤焰骑士",
        "tagline": "英挺轮廓 · 深海蓝瞳 · 酒红微卷浓胡茬",
        "hair_key": "messy", "brow_key": "flat_thick", "beard_key": "mid_stubble",
        "hair_color_id": 6, "eye_color_id": 4, "hair_bright": -22,
        "face_id": 2, "eye_id": 3, "nose_id": 5, "mouth_id": 4,
        "sculpt": {"JawWidth": 10, "ChinShape": 12, "BrowDepth": 22, "NoseHeight": 18},
        "skin": (4, 4),
    },
    {
        "id": "p14_nordic_berserker",
        "num": 14,
        "name": "北境战斧",
        "tagline": "硬朗宽颌 · 冷峻鹰眼 · 深栗长发大胡子",
        "hair_key": "layered", "brow_key": "flat_thick", "beard_key": "long_full",
        "hair_color_id": 2, "eye_color_id": 3, "hair_bright": -28,
        "face_id": 5, "eye_id": 6, "nose_id": 5, "mouth_id": 5,
        "sculpt": {"JawWidth": 18, "CheekWidth": 12, "BrowDepth": 32, "ForeheadWidth": 10},
        "skin": (-14, 10),
    },
    {
        "id": "p15_iron_brawler",
        "num": 15,
        "name": "铁血拳王",
        "tagline": "硬派光头 · 暖琥珀瞳 · 古铜方颌山羊胡",
        "hair_key": "bald", "brow_key": "flat_thick", "beard_key": "goatee",
        "hair_color_id": 0, "eye_color_id": 1, "hair_bright": 0,
        "face_id": 5, "eye_id": 5, "nose_id": 6, "mouth_id": 5,
        "sculpt": {"JawWidth": 16, "ChinShape": 18, "CheekWidth": 8, "CheekFullness": -6, "BrowDepth": 28, "NoseHeight": 10, "MouthWidth": 6},
        "skin": (-24, 14),
    },
    {
        "id": "p16_frost_commander",
        "num": 16,
        "name": "白霜指挥",
        "tagline": "威严方颌 · 深海蓝瞳 · 银灰背头络腮胡",
        "hair_key": "slick_back", "brow_key": "flat_thick", "beard_key": "short_full",
        "hair_color_id": 5, "eye_color_id": 4, "hair_bright": 0,
        "face_id": 4, "eye_id": 6, "nose_id": 5, "mouth_id": 5,
        "sculpt": {"JawWidth": 14, "ChinShape": 14, "CheekFullness": -10, "BrowDepth": 26, "NoseHeight": 12},
        "skin": (2, -6),
    },
]

(OUT_DIR / "presets_spec.json").write_text(json.dumps(PRESETS_10, indent=2, ensure_ascii=False), encoding="utf-8")

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass


def spawn_dir_light(pitch, yaw, intensity, color, cast_shadows=False, source_angle=8.0):
    a = actor_sub.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0, 0, 300),
        unreal.Rotator(roll=0.0, pitch=float(pitch), yaw=float(yaw)),
    )
    lc = a.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", unreal.Color(int(color[0] * 255), int(color[1] * 255), int(color[2] * 255), 255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))
    lc.set_editor_property("light_source_angle", float(source_angle))
    return a


spawn_dir_light(-16.0, -122.0, 2.5, (1.0, 0.97, 0.93), True, 12.0)
spawn_dir_light(-6.0, -58.0, 1.55, (0.90, 0.95, 1.0), False, 18.0)
spawn_dir_light(-20.0, 58.0, 2.0, (0.88, 0.94, 1.0), False, 12.0)

sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300), unreal.Rotator(0, 0, 0))
sc = sky.get_component_by_class(unreal.SkyLightComponent)
sc.set_mobility(unreal.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 1.20)
env_cube = unreal.load_asset(ENV_CUBE_PATH)
if env_cube:
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

cube_mesh = unreal.load_asset("/Engine/BasicShapes/Cube")
base_mat = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl in (
    (unreal.Vector(0.0, -95.0, 155.0), unreal.Vector(6.0, 0.1, 6.0)),
    (unreal.Vector(-95.0, 0.0, 155.0), unreal.Vector(0.1, 6.0, 6.0)),
):
    bd = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, unreal.Rotator(0, 0, 0))
    bm = bd.static_mesh_component
    if cube_mesh:
        bm.set_static_mesh(cube_mesh)
        bm.set_world_scale3d(scl)
        bm.set_cast_shadow(False)
        if base_mat:
            bmid = bm.create_dynamic_material_instance(0, base_mat)
            if bmid:
                bmid.set_vector_parameter_value("Color", unreal.LinearColor(0.015, 0.019, 0.028, 1.0))

head_mesh_asset = unreal.load_asset(HEAD_PATH)
body_mesh_asset = unreal.load_asset(BODY_PATH)
face_mat = unreal.load_asset(FACE_MAT_PATH)
eye_mat = unreal.load_asset(EYE_MAT_PATH)
hair_mat = unreal.load_asset(HAIR_MAT_PATH)

body_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
body_comp = body_actor.skeletal_mesh_component
body_comp.set_skeletal_mesh_asset(body_mesh_asset)

head_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
head_comp = head_actor.skeletal_mesh_component
head_comp.set_skeletal_mesh_asset(head_mesh_asset)
head_comp.set_editor_property("skin_cache_usage", [unreal.SkinCacheUsage.ENABLED])
head_comp.set_update_animation_in_editor(True)
head_comp.set_editor_property("disable_post_process_blueprint", True)
head_comp.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
head_comp.set_forced_lod(1)
head_comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
head_comp.set_material_by_name("lambert1", face_mat)
head_comp.set_material_by_name("mat_eye", eye_mat)

rt = unreal.RenderingLibrary.create_render_target2d(world, 640, 760, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_actor = actor_sub.spawn_actor_from_class(unreal.SceneCapture2D, CAM_34[0], unreal.Rotator(0, 0, 0))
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
    "vignette_intensity": 0.12,
}.items():
    pp.set_editor_property("override_" + prop, True)
    pp.set_editor_property(prop, val)
cap.set_editor_property("post_process_settings", pp)

unreal.SystemLibrary.execute_console_command(world, "r.HairStrands.ForceLOD 0")
all_mfc_morphs = [str(m) for m in head_mesh_asset.get_all_morph_target_names() if str(m).startswith("MFC_")]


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
    hair_rough = 0.68 if is_lash else (0.58 if is_brow else (0.56 if is_beard else 0.48))
    overall_rough = 0.70 if is_lash else (0.60 if is_brow else (0.58 if is_beard else 0.54))
    spec0 = 0.05 if is_lash else (0.06 if is_brow else (0.16 if is_beard else 0.18))
    spec1 = 0.08 if is_lash else (0.09 if is_brow else (0.24 if is_beard else 0.24))
    spec_front = 0.04 if is_lash else (0.05 if is_brow else (0.14 if is_beard else 0.14))
    spec_edge = 0.05 if is_lash else (0.06 if is_brow else (0.18 if is_beard else 0.18))
    r_int = 0.02 if is_lash else (0.02 if is_brow else (0.06 if is_beard else 0.05))
    trt_int = 0.01 if (is_lash or is_brow) else (0.03 if is_beard else 0.035)
    var_fine = 0.10 if (is_lash or is_brow) else 0.14
    var_rough = 0.08 if (is_lash or is_brow) else 0.09
    desat_v = (0.85 if is_cool_silver else 0.10) if is_brow else (0.88 if is_cool_silver else 0.18)
    for i in range(gc.get_num_materials()):
        mid = gc.create_dynamic_material_instance(i, hair_mat)
        if mid:
            mid.set_scalar_parameter_value("hairMelanin", eff_mel)
            mid.set_scalar_parameter_value("hairRedness", eff_red)
            mid.set_scalar_parameter_value("MelaninVariationFine", var_fine)
            mid.set_scalar_parameter_value("MelaninVariationRough", var_rough)
            mid.set_scalar_parameter_value("Desat", desat_v)
            mid.set_scalar_parameter_value("HairRoughness", hair_rough)
            mid.set_scalar_parameter_value("RoughnessOverall", overall_rough)
            mid.set_scalar_parameter_value("Spec0", spec0)
            mid.set_scalar_parameter_value("Spec1", spec1)
            mid.set_scalar_parameter_value("SpecFront", spec_front)
            mid.set_scalar_parameter_value("SpecEdge", spec_edge)
            mid.set_scalar_parameter_value("RIntensity", r_int)
            mid.set_scalar_parameter_value("TRTIntensity", trt_int)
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


def apply_skin(lightness_i, warmth_i):
    lightness = lightness_i / 100.0
    warmth = warmth_i / 100.0
    val = max(0.72, min(1.28, 1.0 + lightness * 0.24))
    sat = max(-0.35, min(0.35, warmth * 0.14 - lightness * 0.08))
    tint = unreal.LinearColor(1.0 + warmth * 0.08, 1.0 + warmth * 0.015, 1.0 - warmth * 0.08, 1.0)
    skin_slot = head_comp.get_material_index(unreal.Name("lambert1"))
    if skin_slot >= 0:
        hmid = head_comp.create_dynamic_material_instance(skin_slot, face_mat)
        if hmid:
            hmid.set_scalar_parameter_value("Basecolor Global Value Post-Bake", val)
            hmid.set_scalar_parameter_value("Basecolor Global Saturation Post-Bake", sat)
            hmid.set_vector_parameter_value("Basecolor Global Multiply Post-Bake", tint)
    for i in range(body_comp.get_num_materials()):
        mat = body_comp.get_material(i)
        if not mat:
            continue
        mid = mat if isinstance(mat, unreal.MaterialInstanceDynamic) else body_comp.create_dynamic_material_instance(i, mat)
        if mid:
            mid.set_scalar_parameter_value("Basecolor Global Value Post-Bake", val)
            mid.set_scalar_parameter_value("Basecolor Global Saturation Post-Bake", sat)
            mid.set_vector_parameter_value("Basecolor Global Multiply Post-Bake", tint)


def set_cam(cam):
    cam_loc, cam_aim, fov = cam
    cap_actor.set_actor_location_and_rotation(cam_loc, unreal.MathLibrary.find_look_at_rotation(cam_loc, cam_aim), False, True)
    cap.set_editor_property("fov_angle", fov)


def build_morph_dict(p):
    m = {}
    if p["face_id"] > 0:
        m[f"MFC_Face_{p['face_id']}"] = 1.0
    if p["eye_id"] > 0:
        m[f"MFC_Eye_{p['eye_id']}"] = 1.0
    if p["nose_id"] > 0:
        m[f"MFC_Nose_{p['nose_id']}"] = 1.0
    if p["mouth_id"] > 0:
        m[f"MFC_Mouth_{p['mouth_id']}"] = 1.0
    for k, v in p["sculpt"].items():
        m[f"MFC_Sculpt_{k}"] = v / 100.0
    return m


# Warmup PSO pass
set_cam(CAM_34)
w_actors = [
    spawn_groom(LASH_GA, LASH_GB, 0.97, 0.03, (0.92, 0.92, 0.92), role="lash"),
    spawn_groom(*hair_pair("casual"), 0.99, 0.00, (0.90, 0.92, 0.97), role="scalp"),
    spawn_groom(*brow_pair("natural"), 0.99, 0.00, (0.90, 0.92, 0.97), role="brow"),
]
head_comp.override_animation_data(None, False, False, 0.0, 1.0)
unreal.AutomationLibrary.finish_loading_before_screenshot()
for _ in range(10):
    cap.capture_scene()
    time.sleep(0.03)
for a in w_actors:
    actor_sub.destroy_actor(a)

t0 = time.time()
for p in PRESETS_10:
    md = build_morph_dict(p)
    for mn in all_mfc_morphs:
        head_comp.set_morph_target(unreal.Name(mn), float(md.get(mn, 0.0)))

    ph, pv, sh, sv, sat, mult = EYE_COLORS[p["eye_color_id"]]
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

    apply_skin(p["skin"][0], p["skin"][1])

    base_mel, red_v, base_dye = HAIR_COLORS[p["hair_color_id"]]
    bright = p.get("hair_bright", 0) / 100.0
    mel_v = max(0.01, min(0.99, base_mel - bright * 0.25))
    dye_scale = 1.0 + bright * 0.22
    dye = (
        max(0.05, min(1.35, base_dye[0] * dye_scale)),
        max(0.05, min(1.35, base_dye[1] * dye_scale)),
        max(0.05, min(1.35, base_dye[2] * dye_scale)),
    )
    actors = [
        spawn_groom(LASH_GA, LASH_GB, 0.97, 0.03, (0.92, 0.92, 0.92), role="lash"),
        spawn_groom(*brow_pair(p["brow_key"]), mel_v, red_v, dye, role="brow"),
    ]
    hp = hair_pair(p["hair_key"])
    if hp:
        actors.append(spawn_groom(hp[0], hp[1], mel_v, red_v, dye, role="scalp"))
    bp = beard_pair(p["beard_key"])
    if bp:
        actors.append(spawn_groom(bp[0], bp[1], mel_v, red_v, dye, role="beard"))

    # 3/4 portrait
    set_cam(CAM_34)
    head_comp.override_animation_data(None, False, False, 0.0, 1.0)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        cap.capture_scene()
        time.sleep(0.03)
    unreal.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{p['id']}_34.png")

    # 65deg side profile check
    set_cam(CAM_SIDE)
    for _ in range(5):
        cap.capture_scene()
        time.sleep(0.02)
    unreal.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{p['id']}_side.png")
    unreal.log(f"MFC_10_RENDERED: {p['id']}")

    for a in actors:
        actor_sub.destroy_actor(a)

unreal.log(f"MFC_10_DONE in {time.time() - t0:.2f}s")
