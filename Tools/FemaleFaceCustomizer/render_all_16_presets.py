"""D3D12 (r.Substrate=True) renderer for ALL 16 Female face presets (01..16) — v4 Contour & Eye-Ratio Overhaul.
Applies calibrated EyeSpacing (-46..-56), balanced EyeTilt (-16..-46), refined feminine jaw/cheek/chin contours,
and exact runtime shader parity with FPSFaceCustomizationApply.cpp.
Outputs 3/4 portrait frames + 65deg side profile frames to F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130/presets_16_v4/.
"""

import json
import pathlib
import time
import unreal

OUT_DIR = pathlib.Path("F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130/presets_16_v6")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_ROOT = "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130"
HEAD_PATH = f"{OUT_ROOT}/SKM_Kaitlin_head_Customizable"
BODY_PATH = "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base"
EYEL_MAT_PATH = f"{OUT_ROOT}/Materials/MI_FFC_EyeL"
EYER_MAT_PATH = f"{OUT_ROOT}/Materials/MI_FFC_EyeR"
HAIR_MAT_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Common/Materials/MI_Hair"
ENV_CUBE_PATH = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

# Clean flattering studio portrait framing (slight 3/4 turn with clean top headroom for updo_bun/updo_buns)
CAM_34 = (unreal.Vector(13.0, 68.0, 158.6), unreal.Vector(0.0, 5.0, 157.1), 28.0)
CAM_SIDE = (unreal.Vector(54.0, 30.0, 158.4), unreal.Vector(0.0, 5.0, 157.0), 28.0)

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

FEMALE_EYE_COLORS = {
    0: (0.86, 0.44, 0.88, 0.30, 0.58, (0.88, 0.72, 0.56), 0.58, (0.10, 0.05, 0.015)),  # 深黑棕
    1: (0.74, 0.90, 0.80, 0.64, 0.85, (1.32, 0.90, 0.46), 0.42, (0.20, 0.10, 0.020)),  # 暖琥珀
    2: (0.72, 0.84, 0.78, 0.64, 0.58, (1.14, 1.00, 0.72), 0.48, (0.16, 0.10, 0.030)),  # 浅榛棕
    3: (0.16, 0.92, 0.14, 0.72, 0.34, (0.94, 1.06, 1.20), 0.38, (0.05, 0.08, 0.130)),  # 冷灰蓝
    4: (0.08, 0.72, 0.10, 0.50, 0.72, (0.68, 0.92, 1.24), 0.44, (0.02, 0.06, 0.140)),  # 深海蓝
    5: (0.45, 0.80, 0.52, 0.58, 0.68, (0.82, 1.14, 0.86), 0.44, (0.03, 0.11, 0.050)),  # 森林绿
    6: (0.18, 1.00, 0.18, 0.88, 0.00, (1.12, 1.15, 1.22), 0.22, (0.12, 0.14, 0.170)),  # 冰银灰
    7: (0.66, 0.96, 0.72, 0.72, 0.95, (1.38, 1.08, 0.42), 0.36, (0.22, 0.14, 0.020)),  # 暗金瞳
}

BROW_KEYS = ["default", "slight_arch", "fine", "flat_thin", "natural"]
LASH_KEYS = ["thick_curl", "curl", "slight_curl", "fine", "thin", "sparse"]


def gpair(cat, key):
    return (f"{OUT_ROOT}/Grooms/{cat}/GA_FFC_{cat}_{key}", f"{OUT_ROOT}/Bindings/GB_FFC_{cat}_{key}")


# ALL 16 Female Presets (01 unchanged default, 02..16 fully overhauled for golden-ratio eye spacing, gentle angles & refined contours)
PRESETS_16 = [
    {
        "id": "p01_kaitlin_default",
        "num": 1,
        "name": "原版 Kaitlin",
        "tagline": "经典清丽自然颜 · 直长发",
        "hair_key": "long_straight", "brow_id": 0, "lash_id": 0,
        "hair_color_id": 0, "eye_color_id": 0, "hair_bright": 0,
        "face_id": 0, "eye_id": 0, "nose_id": 0, "mouth_id": 0,
        "sculpt": {},
        "skin": (0, 0),
    },
    {
        "id": "p02_sweet_firstlove",
        "num": 2,
        "name": "清纯初恋",
        "tagline": "柔美心形 · 清澈明眸 · 齐刘海长发",
        "hair_key": "long_bangs", "brow_id": 3, "lash_id": 1,
        "hair_color_id": 1, "eye_color_id": 1, "hair_bright": 8,
        "face_id": 5, "eye_id": 4, "nose_id": 2, "mouth_id": 1,
        "sculpt": {
            "EyeSpacing": -48, "EyeTilt": -36,
            "JawWidth": -44, "CheekWidth": -34, "ChinLength": -24, "ChinShape": -18,
            "CheekFullness": 8, "NoseWidth": -12,
            "MouthWidth": -32, "LipThickness": -30,
        },
        "skin": (22, -2),
    },
    {
        "id": "p03_cool_queen",
        "num": 3,
        "name": "清冷御姐",
        "tagline": "立体精致 · 冷灰杏眸 · 俐落波波",
        "hair_key": "bob_straight", "brow_id": 1, "lash_id": 0,
        "hair_color_id": 0, "eye_color_id": 3, "hair_bright": 6,
        "face_id": 3, "eye_id": 3, "nose_id": 3, "mouth_id": 4,
        "sculpt": {
            "EyeSpacing": -44, "EyeTilt": -18,
            "JawWidth": -48, "CheekWidth": -34, "ChinLength": -30, "ChinShape": -16,
            "CheekFullness": -8, "NoseHeight": 10, "NoseWidth": -12,
            "MouthWidth": -36, "LipThickness": -38,
        },
        "skin": (20, -6),
    },
    {
        "id": "p04_silver_valkyrie",
        "num": 4,
        "name": "银发女武神",
        "tagline": "冷银编发盘髻 · 深邃冰瞳",
        "hair_key": "updo_braids", "brow_id": 1, "lash_id": 1,
        "hair_color_id": 5, "eye_color_id": 6, "hair_bright": 4,
        "face_id": 2, "eye_id": 4, "nose_id": 3, "mouth_id": 1,
        "sculpt": {
            "EyeSpacing": -46, "EyeTilt": -24,
            "JawWidth": -38, "CheekWidth": -28, "ChinLength": -32, "ChinShape": -12,
            "BrowDepth": 10, "NoseHeight": 12,
            "MouthWidth": -32, "LipThickness": -32,
        },
        "skin": (22, -10),
    },
    {
        "id": "p05_french_elegance",
        "num": 5,
        "name": "法式优雅",
        "tagline": "柔润鹅蛋 · 法式微卷 · 翠绿深眸",
        "hair_key": "bob_curly", "brow_id": 1, "lash_id": 2,
        "hair_color_id": 2, "eye_color_id": 5, "hair_bright": 8,
        "face_id": 0, "eye_id": 3, "nose_id": 2, "mouth_id": 3,
        "sculpt": {
            "EyeSpacing": -44, "EyeTilt": -28,
            "JawWidth": -28, "CheekWidth": -24, "ChinLength": -24, "ChinShape": 10,
            "CheekFullness": 12,
            "MouthWidth": -44, "LipThickness": -44,
        },
        "skin": (14, 2),
    },
    {
        "id": "p06_tactical_agent",
        "num": 6,
        "name": "飒爽特工",
        "tagline": "英气明眸 · 气质低马尾 · 酒红暗金",
        "hair_key": "low_ponytail", "brow_id": 1, "lash_id": 1,
        "hair_color_id": 6, "eye_color_id": 7, "hair_bright": -8,
        "face_id": 3, "eye_id": 3, "nose_id": 3, "mouth_id": 6,
        "sculpt": {
            "EyeSpacing": -44, "EyeTilt": -16,
            "JawWidth": -48, "CheekWidth": -34, "ChinLength": -28, "ChinShape": -14,
            "BrowDepth": 12, "NoseHeight": 12, "NoseWidth": -12,
            "MouthWidth": -38, "LipThickness": -38,
        },
        "skin": (10, 2),
    },
    {
        "id": "p07_elegant_heiress",
        "num": 7,
        "name": "典雅名媛",
        "tagline": "柔润鹅蛋 · 温润榛眸 · 深褐高雅盘发",
        "hair_key": "updo_bun", "brow_id": 1, "lash_id": 1,
        "hair_color_id": 1, "eye_color_id": 2, "hair_bright": 12,
        "face_id": 0, "eye_id": 4, "nose_id": 2, "mouth_id": 1,
        "sculpt": {
            "EyeSpacing": -48, "EyeTilt": -34,
            "JawWidth": -26, "CheekWidth": -22, "ChinLength": -26, "ChinShape": 12,
            "CheekFullness": 14, "NoseHeight": 8,
            "MouthWidth": -32, "LipThickness": -30,
        },
        "skin": (20, -2),
    },
    {
        "id": "p08_lively_buns",
        "num": 8,
        "name": "元气双丸",
        "tagline": "甜美心形 · 清澈鹿眼 · 深褐元气双丸子",
        "hair_key": "updo_buns", "brow_id": 3, "lash_id": 0,
        "hair_color_id": 1, "eye_color_id": 1, "hair_bright": -6,
        "face_id": 5, "eye_id": 4, "nose_id": 2, "mouth_id": 2,
        "sculpt": {
            "EyeSpacing": -46, "EyeTilt": -30,
            "JawWidth": -52, "CheekWidth": -40, "ChinLength": -28, "ChinShape": -14,
            "CheekFullness": 4, "ForeheadWidth": -22, "NoseLength": -14, "NoseWidth": -12,
            "MouthWidth": -34, "LipThickness": -30,
        },
        "skin": (24, -2),
    },
    {
        "id": "p09_chic_bob",
        "num": 9,
        "name": "甜酷波波",
        "tagline": "甜美心形 · 冷灰蓝瞳 · 炭蓝刘海波波头",
        "hair_key": "bob_bangs", "brow_id": 4, "lash_id": 1,
        "hair_color_id": 7, "eye_color_id": 3, "hair_bright": -14,
        "face_id": 5, "eye_id": 3, "nose_id": 2, "mouth_id": 1,
        "sculpt": {
            "EyeSpacing": -46, "EyeTilt": -30,
            "JawWidth": -48, "CheekWidth": -36, "ChinLength": -24, "ChinShape": -18,
            "CheekFullness": 6, "NoseLength": -10,
            "MouthWidth": -34, "LipThickness": -30,
        },
        "skin": (22, -6),
    },
    {
        "id": "p10_sharp_pixie",
        "num": 10,
        "name": "飒爽短发",
        "tagline": "清冷瓜子 · 灵动魅眸 · 墨黑利落短发",
        "hair_key": "pixie", "brow_id": 4, "lash_id": 1,
        "hair_color_id": 0, "eye_color_id": 2, "hair_bright": 12,
        "face_id": 2, "eye_id": 3, "nose_id": 3, "mouth_id": 4,
        "sculpt": {
            "EyeSpacing": -44, "EyeTilt": -20,
            "JawWidth": -40, "CheekWidth": -30, "ChinLength": -32, "ChinShape": -10,
            "CheekFullness": -6, "NoseHeight": 10, "NoseWidth": -10,
            "MouthWidth": -36, "LipThickness": -36,
        },
        "skin": (14, 0),
    },
    {
        "id": "p11_golden_elf",
        "num": 11,
        "name": "金发精灵",
        "tagline": "精致鹅蛋 · 翡翠明眸 · 浅金流光直长发",
        "hair_key": "long_straight", "brow_id": 1, "lash_id": 1,
        "hair_color_id": 3, "eye_color_id": 5, "hair_bright": 28,
        "face_id": 0, "eye_id": 4, "nose_id": 3, "mouth_id": 1,
        "sculpt": {
            "EyeSpacing": -48, "EyeTilt": -32,
            "JawWidth": -28, "CheekWidth": -24, "ChinLength": -28, "ChinShape": 6,
            "CheekFullness": 10, "NoseHeight": 8, "NoseWidth": -14,
            "MouthWidth": -34, "LipThickness": -32,
        },
        "skin": (24, -4),
    },
    {
        "id": "p12_gentle_mist",
        "num": 12,
        "name": "柔雾温婉",
        "tagline": "柔美杏眼 · 樱桃小口 · 冷灰棕低马尾",
        "hair_key": "low_ponytail", "brow_id": 0, "lash_id": 2,
        "hair_color_id": 4, "eye_color_id": 0, "hair_bright": 14,
        "face_id": 0, "eye_id": 4, "nose_id": 2, "mouth_id": 2,
        "sculpt": {
            "EyeSpacing": -48, "EyeTilt": -38,
            "JawWidth": -26, "CheekWidth": -24, "ChinLength": -24, "ChinShape": 10,
            "CheekFullness": 14, "NoseLength": -10,
            "MouthWidth": -34, "LipThickness": -30,
        },
        "skin": (18, 0),
    },
    {
        "id": "p13_crimson_allure",
        "num": 13,
        "name": "魅影红颜",
        "tagline": "清冷瓜子 · 暗金明眸 · 酒红齐刘海长发",
        "hair_key": "long_bangs", "brow_id": 1, "lash_id": 0,
        "hair_color_id": 6, "eye_color_id": 7, "hair_bright": -10,
        "face_id": 2, "eye_id": 3, "nose_id": 3, "mouth_id": 3,
        "sculpt": {
            "EyeSpacing": -44, "EyeTilt": -22,
            "JawWidth": -42, "CheekWidth": -32, "ChinLength": -32, "ChinShape": -10,
            "CheekFullness": -6,
            "MouthWidth": -44, "LipThickness": -44,
        },
        "skin": (20, -2),
    },
    {
        "id": "p14_sunlit_traveler",
        "num": 14,
        "name": "阳光旅者",
        "tagline": "健康小麦 · 暖琥珀瞳 · 暖栗法式微卷",
        "hair_key": "bob_curly", "brow_id": 4, "lash_id": 2,
        "hair_color_id": 2, "eye_color_id": 1, "hair_bright": 16,
        "face_id": 5, "eye_id": 4, "nose_id": 1, "mouth_id": 6,
        "sculpt": {
            "EyeSpacing": -46, "EyeTilt": -32,
            "JawWidth": -46, "CheekWidth": -34, "ChinLength": -24, "ChinShape": -14,
            "CheekFullness": 8, "NoseWidth": -22, "NoseHeight": 8,
            "MouthWidth": -38, "LipThickness": -38,
        },
        "skin": (-28, 12),
    },
    {
        "id": "p15_frost_duchess",
        "num": 15,
        "name": "冰霜女爵",
        "tagline": "冷瓷瓜子 · 冷灰蓝瞳 · 银灰高雅盘发",
        "hair_key": "updo_bun", "brow_id": 1, "lash_id": 1,
        "hair_color_id": 5, "eye_color_id": 3, "hair_bright": 6,
        "face_id": 2, "eye_id": 3, "nose_id": 3, "mouth_id": 1,
        "sculpt": {
            "EyeSpacing": -44, "EyeTilt": -24,
            "JawWidth": -40, "CheekWidth": -30, "ChinLength": -32, "ChinShape": -10,
            "CheekFullness": -4, "BrowDepth": 8, "NoseHeight": 10,
            "MouthWidth": -34, "LipThickness": -32,
        },
        "skin": (24, -10),
    },
    {
        "id": "p16_exotic_rose",
        "num": 16,
        "name": "异域玫瑰",
        "tagline": "暖铜深邃 · 翡翠明眸 · 墨黑俐落直波波",
        "hair_key": "bob_straight", "brow_id": 1, "lash_id": 0,
        "hair_color_id": 0, "eye_color_id": 5, "hair_bright": 10,
        "face_id": 3, "eye_id": 4, "nose_id": 3, "mouth_id": 3,
        "sculpt": {
            "EyeSpacing": -44, "EyeTilt": -24,
            "JawWidth": -48, "CheekWidth": -34, "ChinLength": -28, "ChinShape": -14,
            "BrowDepth": 8,
            "MouthWidth": -44, "LipThickness": -44,
        },
        "skin": (-36, 16),
    },
]

(OUT_DIR / "presets_spec.json").write_text(json.dumps(PRESETS_16, indent=2, ensure_ascii=False), encoding="utf-8")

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
    (unreal.Vector(0.0, -95.0, 150.0), unreal.Vector(6.0, 0.1, 6.0)),
    (unreal.Vector(-95.0, 0.0, 150.0), unreal.Vector(0.1, 6.0, 6.0)),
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
eyeL_mat = unreal.load_asset(EYEL_MAT_PATH)
eyeR_mat = unreal.load_asset(EYER_MAT_PATH)
hair_mat = unreal.load_asset(HAIR_MAT_PATH)

body_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
body_comp = body_actor.skeletal_mesh_component
body_comp.set_skeletal_mesh_asset(body_mesh_asset)

head_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
head_comp = head_actor.skeletal_mesh_component
head_comp.set_skeletal_mesh_asset(head_mesh_asset)
head_comp.set_editor_property("skin_cache_usage", [unreal.SkinCacheUsage.ENABLED] * 4)
head_comp.set_update_animation_in_editor(True)
head_comp.set_editor_property("disable_post_process_blueprint", True)
head_comp.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
head_comp.set_forced_lod(1)
head_comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
head_comp.set_material_by_name("eyeLeft_shader_shader", eyeL_mat)
head_comp.set_material_by_name("eyeRight_shader_shader", eyeR_mat)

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
    is_cool_silver = (not is_lash and red_v <= 0.04 and mel_v <= 0.45)
    brow_mel = min(0.98, max(0.85, mel_v + 0.06)) if mel_v >= 0.65 else max(0.72, mel_v + 0.30)
    eff_mel = 0.97 if is_lash else (brow_mel if is_brow else mel_v)
    eff_red = 0.03 if is_lash else (min(red_v, 0.14) if is_brow else red_v)
    eff_dye = unreal.LinearColor(0.92, 0.92, 0.92, 0.0) if is_lash else unreal.LinearColor(dye_rgb[0], dye_rgb[1], dye_rgb[2], 0.0)
    hair_rough = 0.68 if is_lash else (0.58 if is_brow else 0.48)
    overall_rough = 0.70 if is_lash else (0.60 if is_brow else 0.54)
    spec0 = 0.05 if is_lash else (0.06 if is_brow else 0.18)
    spec1 = 0.08 if is_lash else (0.09 if is_brow else 0.24)
    spec_front = 0.04 if is_lash else (0.05 if is_brow else 0.14)
    spec_edge = 0.05 if is_lash else (0.06 if is_brow else 0.18)
    r_int = 0.02 if is_lash else (0.02 if is_brow else 0.05)
    trt_int = 0.01 if (is_lash or is_brow) else 0.035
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


def apply_skin(comp, lightness_i, warmth_i, only_skin_slots=False):
    lightness = lightness_i / 100.0
    warmth = warmth_i / 100.0
    val = max(0.72, min(1.28, 1.0 + lightness * 0.24))
    sat = max(-0.35, min(0.35, warmth * 0.14 - lightness * 0.08))
    tint = unreal.LinearColor(
        max(0.85, min(1.15, 1.0 + warmth * 0.08)),
        max(0.90, min(1.10, 1.0 + warmth * 0.015)),
        max(0.85, min(1.15, 1.0 - warmth * 0.08)),
        1.0,
    )
    for i in range(comp.get_num_materials()):
        sname = str(comp.get_material_slot_name(i)) if hasattr(comp, "get_material_slot_name") else ""
        if only_skin_slots and not sname.startswith("head_LOD"):
            continue
        mat = comp.get_material(i)
        if not mat:
            continue
        mid = mat if isinstance(mat, unreal.MaterialInstanceDynamic) else comp.create_dynamic_material_instance(i, mat)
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
    spawn_groom(*gpair("Eyelashes", "thick_curl"), 0.97, 0.03, (0.92, 0.92, 0.92), role="lash"),
    spawn_groom(*gpair("Hair", "bob_bangs"), 0.99, 0.00, (0.90, 0.92, 0.97), role="scalp"),
    spawn_groom(*gpair("Eyebrows", "default"), 0.99, 0.00, (0.90, 0.92, 0.97), role="brow"),
]
head_comp.override_animation_data(None, False, False, 0.0, 1.0)
unreal.AutomationLibrary.finish_loading_before_screenshot()
for _ in range(12):
    cap.capture_scene()
    time.sleep(0.04)
for a in w_actors:
    actor_sub.destroy_actor(a)

t0 = time.time()
for p in PRESETS_16:
    md = build_morph_dict(p)
    for mn in all_mfc_morphs:
        head_comp.set_morph_target(unreal.Name(mn), float(md.get(mn, 0.0)))

    ph, pv, sh, sv, sat, mult, sh_amt, sh_col = FEMALE_EYE_COLORS[p["eye_color_id"]]
    for slot_name, base_eye_mat in (("eyeLeft_shader_shader", eyeL_mat), ("eyeRight_shader_shader", eyeR_mat)):
        eye_slot = head_comp.get_material_index(unreal.Name(slot_name))
        if eye_slot >= 0:
            emid = head_comp.create_dynamic_material_instance(eye_slot, base_eye_mat)
            emid.set_scalar_parameter_value("Pupil Dilation", 1.08)
            emid.set_scalar_parameter_value("Iris Shadow Details Amount", sh_amt)
            emid.set_vector_parameter_value("Iris Shadow Details Color", unreal.LinearColor(sh_col[0], sh_col[1], sh_col[2], 1.0))
            emid.set_scalar_parameter_value("Iris Primary Color Hue", ph)
            emid.set_scalar_parameter_value("Iris Primary Color Value", pv)
            emid.set_scalar_parameter_value("Iris Secondary Color Hue", sh)
            emid.set_scalar_parameter_value("Iris Secondary Color Value", sv)
            emid.set_scalar_parameter_value("Iris Global Saturation", sat)
            emid.set_vector_parameter_value("Iris Color Multiply", unreal.LinearColor(mult[0], mult[1], mult[2], 1.0))

    apply_skin(head_comp, p["skin"][0], p["skin"][1], only_skin_slots=True)
    apply_skin(body_comp, p["skin"][0], p["skin"][1], only_skin_slots=False)

    base_mel, red_v, base_dye = HAIR_COLORS[p["hair_color_id"]]
    bright = p.get("hair_bright", 0) / 100.0
    mel_v = max(0.01, min(0.99, base_mel - bright * 0.25))
    dye_scale = 1.0 + bright * 0.22
    dye = (
        max(0.05, min(1.35, base_dye[0] * dye_scale)),
        max(0.05, min(1.35, base_dye[1] * dye_scale)),
        max(0.05, min(1.35, base_dye[2] * dye_scale)),
    )
    brow_key = BROW_KEYS[p["brow_id"]]
    lash_key = LASH_KEYS[p["lash_id"]]
    actors = [
        spawn_groom(*gpair("Eyelashes", lash_key), 0.97, 0.03, (0.92, 0.92, 0.92), role="lash"),
        spawn_groom(*gpair("Hair", p["hair_key"]), mel_v, red_v, dye, role="scalp"),
        spawn_groom(*gpair("Eyebrows", brow_key), mel_v, red_v, dye, role="brow"),
    ]

    set_cam(CAM_34)
    head_comp.override_animation_data(None, False, False, 0.0, 1.0)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        cap.capture_scene()
        time.sleep(0.03)
    unreal.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{p['id']}_34.png")

    set_cam(CAM_SIDE)
    for _ in range(4):
        cap.capture_scene()
        time.sleep(0.02)
    unreal.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{p['id']}_side.png")
    unreal.log(f"FFC_16_RENDERED: {p['id']}")

    for a in actors:
        actor_sub.destroy_actor(a)

unreal.log(f"FFC_16_DONE in {time.time() - t0:.2f}s")
