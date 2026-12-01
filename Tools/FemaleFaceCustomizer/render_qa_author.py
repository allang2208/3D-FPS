"""Live D3D12 (r.Substrate=True) portrait & morph-tracking visual QA renderer for Female (Kaitlin).
Renders 6 curated female presets (after PSO warmup) + 6 extreme morph-tracking stress shots
using exact calibrated MI_Hair / MI_FFC_EyeL+R / MI_Face_Skin_Baked_LOD1 parameters from FPSFaceCustomizationApply.cpp.
Outputs PNGs to F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130/frames_v1/.
"""

import pathlib
import time
import unreal

OUT_DIR = pathlib.Path("F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130/frames_v2")
OUT_DIR.mkdir(parents=True, exist_ok=True)
UI_SRC_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130/UI_Presets")
UI_SRC_DIR.mkdir(parents=True, exist_ok=True)

OUT_ROOT = "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130"
HEAD_PATH = f"{OUT_ROOT}/SKM_Kaitlin_head_Customizable"
BODY_PATH = "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base"
EYEL_MAT_PATH = f"{OUT_ROOT}/Materials/MI_FFC_EyeL"
EYER_MAT_PATH = f"{OUT_ROOT}/Materials/MI_FFC_EyeR"
HAIR_MAT_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Common/Materials/MI_Hair"
ENV_CUBE_PATH = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

# Kaitlin landmarks: eyes Z=156.38, mouth Z=149.55, scalp top Z=168.05
CAM_34 = (unreal.Vector(12.0, 61.0, 156.6), unreal.Vector(0.0, 5.0, 155.2), 28.0)
CAM_CLOSE_34 = (unreal.Vector(10.0, 39.0, 155.8), unreal.Vector(0.0, 6.0, 154.8), 28.0)
CAM_SIDE = (unreal.Vector(36.0, 14.0, 155.4), unreal.Vector(0.0, 5.5, 154.4), 28.0)
CAM_EYES = (unreal.Vector(0.0, 27.5, 156.4), unreal.Vector(0.0, 8.0, 156.2), 26.0)

# Color palettes matching FPSFaceCustomizationTypes.h exactly (v2 calibrated)
HAIR_BLACK = (0.99, 0.00, (0.90, 0.92, 0.97))
HAIR_DARK_BROWN = (0.82, 0.24, (1.00, 0.94, 0.86))
HAIR_CHESTNUT = (0.68, 0.44, (1.00, 0.86, 0.72))
HAIR_SILVER = (0.32, 0.02, (0.76, 0.82, 0.92))
HAIR_WINE_RED = (0.66, 0.88, (0.95, 0.36, 0.32))

# Empirically calibrated FemaleEyeColors[8] for Kaitlin's M_eye_eyeball_unified:
# (PrimaryHue, PrimaryValue, SecondaryHue, SecondaryValue, GlobalSaturation, IrisMultiply, ShadowDetailsAmount, ShadowDetailsColor)
EYE_DARK_BROWN   = (0.86, 0.44, 0.88, 0.30, 0.58, (0.88, 0.72, 0.56), 0.58, (0.10, 0.05, 0.015))
EYE_AMBER        = (0.74, 0.90, 0.80, 0.64, 0.85, (1.32, 0.90, 0.46), 0.42, (0.20, 0.10, 0.020))
EYE_LIGHT_HAZEL  = (0.72, 0.84, 0.78, 0.64, 0.58, (1.14, 1.00, 0.72), 0.48, (0.16, 0.10, 0.030))
EYE_COOL_BLUE    = (0.16, 0.92, 0.14, 0.72, 0.34, (0.94, 1.06, 1.20), 0.38, (0.05, 0.08, 0.130))
EYE_DEEP_BLUE    = (0.08, 0.72, 0.10, 0.50, 0.72, (0.68, 0.92, 1.24), 0.44, (0.02, 0.06, 0.140))
EYE_FOREST_GREEN = (0.45, 0.80, 0.52, 0.58, 0.68, (0.82, 1.14, 0.86), 0.44, (0.03, 0.11, 0.050))
EYE_ICE_SILVER   = (0.18, 1.00, 0.18, 0.88, 0.00, (1.12, 1.15, 1.22), 0.22, (0.12, 0.14, 0.170))
EYE_GOLD         = (0.66, 0.96, 0.72, 0.72, 0.95, (1.38, 1.08, 0.42), 0.36, (0.22, 0.14, 0.020))


def gpair(cat, key):
    return (f"{OUT_ROOT}/Grooms/{cat}/GA_FFC_{cat}_{key}", f"{OUT_ROOT}/Bindings/GB_FFC_{cat}_{key}")


SHOTS = [
    # Warmup shot (discarded, warms up FHairStrandsVertexFactory + GPUSkinCache PSOs)
    {
        "id": "_warmup",
        "cam": CAM_34,
        "morphs": {},
        "hair": gpair("Hair", "long_straight"),
        "brow": gpair("Eyebrows", "default"),
        "lash": gpair("Eyelashes", "thick_curl"),
        "hair_color": HAIR_BLACK,
        "eye_color": EYE_DARK_BROWN,
        "skin": (0.0, 0.0),
    },
    # --- 6 Curated Female Presets (exact FPSFaceCatalog::GetPresetFor(true, i) values) ---
    {
        "id": "p01_kaitlin_default",
        "cam": CAM_34,
        "morphs": {},
        "hair": gpair("Hair", "long_straight"),
        "brow": gpair("Eyebrows", "default"),
        "lash": gpair("Eyelashes", "thick_curl"),
        "hair_color": HAIR_BLACK,
        "eye_color": EYE_DARK_BROWN,
        "skin": (0.0, 0.0),
    },
    {
        "id": "p02_sweet_firstlove",
        "cam": CAM_34,
        "morphs": {
            "MFC_Face_5": 1.0, "MFC_Nose_2": 1.0, "MFC_Mouth_1": 1.0,
            "MFC_Sculpt_JawWidth": -0.28, "MFC_Sculpt_ChinShape": -0.18,
        },
        "hair": gpair("Hair", "long_bangs"),
        "brow": gpair("Eyebrows", "flat_thin"),
        "lash": gpair("Eyelashes", "curl"),
        "hair_color": HAIR_DARK_BROWN,
        "eye_color": EYE_AMBER,
        "skin": (0.24, -0.04),
    },
    {
        "id": "p03_cool_queen",
        "cam": CAM_34,
        "morphs": {
            "MFC_Face_3": 1.0, "MFC_Eye_3": 1.0, "MFC_Nose_4": 1.0, "MFC_Mouth_4": 1.0,
            "MFC_Sculpt_EyeTilt": 0.24, "MFC_Sculpt_JawWidth": -0.12, "MFC_Sculpt_CheekFullness": -0.18,
        },
        "hair": gpair("Hair", "bob_straight"),
        "brow": gpair("Eyebrows", "slight_arch"),
        "lash": gpair("Eyelashes", "thick_curl"),
        "hair_color": HAIR_BLACK,
        "eye_color": EYE_COOL_BLUE,
        "skin": (0.18, -0.06),
    },
    {
        "id": "p04_silver_valkyrie",
        "cam": CAM_34,
        "morphs": {
            "MFC_Face_2": 1.0, "MFC_Eye_4": 1.0, "MFC_Nose_3": 1.0, "MFC_Mouth_1": 1.0,
            "MFC_Sculpt_JawWidth": -0.14, "MFC_Sculpt_EyeTilt": 0.18, "MFC_Sculpt_BrowDepth": 0.16,
        },
        "hair": gpair("Hair", "updo_braids"),
        "brow": gpair("Eyebrows", "fine"),
        "lash": gpair("Eyelashes", "curl"),
        "hair_color": HAIR_SILVER,
        "eye_color": EYE_ICE_SILVER,
        "skin": (0.22, -0.10),
    },
    {
        "id": "p05_french_elegance",
        "cam": CAM_34,
        "morphs": {
            "MFC_Face_2": 1.0, "MFC_Eye_4": 1.0, "MFC_Nose_3": 1.0, "MFC_Mouth_3": 1.0,
            "MFC_Sculpt_JawWidth": -0.16, "MFC_Sculpt_LipThickness": 0.14,
        },
        "hair": gpair("Hair", "bob_curly"),
        "brow": gpair("Eyebrows", "slight_arch"),
        "lash": gpair("Eyelashes", "slight_curl"),
        "hair_color": HAIR_CHESTNUT,
        "eye_color": EYE_FOREST_GREEN,
        "skin": (0.12, 0.04),
    },
    {
        "id": "p06_tactical_agent",
        "cam": CAM_34,
        "morphs": {
            "MFC_Face_3": 1.0, "MFC_Eye_3": 1.0, "MFC_Nose_4": 1.0, "MFC_Mouth_6": 1.0,
            "MFC_Sculpt_EyeTilt": 0.20, "MFC_Sculpt_BrowDepth": 0.20, "MFC_Sculpt_JawWidth": -0.08,
        },
        "hair": gpair("Hair", "low_ponytail"),
        "brow": gpair("Eyebrows", "slight_arch"),
        "lash": gpair("Eyelashes", "fine"),
        "hair_color": HAIR_WINE_RED,
        "eye_color": EYE_GOLD,
        "skin": (0.04, 0.04),
    },
    # --- 6 Extreme Morph-Tracking Stress Shots (Legacy01 + Legacy02 + Native across 3/4 & 75deg side) ---
    {
        "id": "s01_legacy01_brow_lash_34",
        "cam": CAM_CLOSE_34,
        "morphs": {},
        "hair": gpair("Hair", "bob_bangs"),
        "brow": gpair("Eyebrows", "slight_arch"),
        "lash": gpair("Eyelashes", "curl"),
        "hair_color": HAIR_DARK_BROWN,
        "eye_color": EYE_DARK_BROWN,
        "skin": (0.0, 0.0),
    },
    {
        "id": "s02_legacy01_brow_lash_side",
        "cam": CAM_SIDE,
        "morphs": {},
        "hair": gpair("Hair", "bob_bangs"),
        "brow": gpair("Eyebrows", "slight_arch"),
        "lash": gpair("Eyelashes", "curl"),
        "hair_color": HAIR_DARK_BROWN,
        "eye_color": EYE_DARK_BROWN,
        "skin": (0.0, 0.0),
    },
    {
        "id": "s03_extreme_vface_legacy02_34",
        "cam": CAM_CLOSE_34,
        "morphs": {
            "MFC_Face_4": 1.0, "MFC_Sculpt_JawWidth": -1.0, "MFC_Sculpt_ChinLength": 1.0,
            "MFC_Sculpt_EyeHeight": 1.0, "MFC_Sculpt_BrowDepth": 1.0, "MFC_Sculpt_CheekFullness": -0.8,
        },
        "hair": gpair("Hair", "updo_buns"),
        "brow": gpair("Eyebrows", "flat_thin"),
        "lash": gpair("Eyelashes", "thin"),
        "hair_color": HAIR_BLACK,
        "eye_color": EYE_AMBER,
        "skin": (0.12, 0.0),
    },
    {
        "id": "s04_extreme_vface_legacy02_side",
        "cam": CAM_SIDE,
        "morphs": {
            "MFC_Face_4": 1.0, "MFC_Sculpt_JawWidth": -1.0, "MFC_Sculpt_ChinLength": 1.0,
            "MFC_Sculpt_EyeHeight": 1.0, "MFC_Sculpt_BrowDepth": 1.0, "MFC_Sculpt_CheekFullness": -0.8,
        },
        "hair": gpair("Hair", "updo_buns"),
        "brow": gpair("Eyebrows", "flat_thin"),
        "lash": gpair("Eyelashes", "thin"),
        "hair_color": HAIR_BLACK,
        "eye_color": EYE_AMBER,
        "skin": (0.12, 0.0),
    },
    {
        "id": "s05_extreme_wide_pixie_34",
        "cam": CAM_CLOSE_34,
        "morphs": {
            "MFC_Face_3": 1.0, "MFC_Sculpt_JawWidth": 1.0, "MFC_Sculpt_CheekWidth": 1.0,
            "MFC_Sculpt_EyeHeight": -1.0, "MFC_Sculpt_BrowDepth": -1.0, "MFC_Sculpt_NoseHeight": 1.0,
        },
        "hair": gpair("Hair", "pixie"),
        "brow": gpair("Eyebrows", "natural"),
        "lash": gpair("Eyelashes", "thick_curl"),
        "hair_color": HAIR_CHESTNUT,
        "eye_color": EYE_COOL_BLUE,
        "skin": (-0.08, 0.08),
    },
    {
        "id": "s06_extreme_wide_pixie_side",
        "cam": CAM_SIDE,
        "morphs": {
            "MFC_Face_3": 1.0, "MFC_Sculpt_JawWidth": 1.0, "MFC_Sculpt_CheekWidth": 1.0,
            "MFC_Sculpt_EyeHeight": -1.0, "MFC_Sculpt_BrowDepth": -1.0, "MFC_Sculpt_NoseHeight": 1.0,
        },
        "hair": gpair("Hair", "pixie"),
        "brow": gpair("Eyebrows", "natural"),
        "lash": gpair("Eyelashes", "thick_curl"),
        "hair_color": HAIR_CHESTNUT,
        "eye_color": EYE_COOL_BLUE,
        "skin": (-0.08, 0.08),
    },
    {
        "id": "s07_updobuns_brown_34",
        "cam": CAM_34,
        "morphs": {},
        "hair": gpair("Hair", "updo_buns"),
        "brow": gpair("Eyebrows", "default"),
        "lash": gpair("Eyelashes", "thick_curl"),
        "hair_color": HAIR_DARK_BROWN,
        "eye_color": EYE_LIGHT_HAZEL,
        "skin": (0.20, -0.04),
    },
    # --- 8 Calibrated Female Eye Colors Macro Verification ---
    *[{
        "id": f"e{idx}_{ename}",
        "cam": CAM_EYES,
        "morphs": {},
        "hair": gpair("Hair", "long_straight"),
        "brow": gpair("Eyebrows", "default"),
        "lash": gpair("Eyelashes", "thick_curl"),
        "hair_color": HAIR_BLACK,
        "eye_color": epar,
        "skin": (0.12, 0.0),
    } for idx, (ename, epar) in enumerate([
        ("dark_brown", EYE_DARK_BROWN),
        ("warm_amber", EYE_AMBER),
        ("light_hazel", EYE_LIGHT_HAZEL),
        ("cool_blue", EYE_COOL_BLUE),
        ("deep_blue", EYE_DEEP_BLUE),
        ("forest_green", EYE_FOREST_GREEN),
        ("ice_silver", EYE_ICE_SILVER),
        ("dark_gold", EYE_GOLD),
    ])],
]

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


# Same calibrated 3-point portrait studio lighting as MaleFaceCustomizer
spawn_dir_light(-16.0, -122.0, 2.5, (1.0, 0.97, 0.93), True, 12.0)
spawn_dir_light(-6.0, -58.0, 1.55, (0.90, 0.95, 1.0), False, 18.0)
spawn_dir_light(-20.0, 58.0, 2.0, (0.88, 0.94, 1.0), False, 12.0)

sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
sc = sky.get_component_by_class(unreal.SkyLightComponent)
sc.set_mobility(unreal.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 1.20)
env_cube = unreal.load_asset(ENV_CUBE_PATH)
if env_cube:
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

# Matte dark cold-steel studio backdrop walls
cube_mesh = unreal.load_asset("/Engine/BasicShapes/Cube")
base_mat = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl in (
    (unreal.Vector(0.0, -95.0, 148.0), unreal.Vector(6.0, 0.1, 6.0)),
    (unreal.Vector(-95.0, 0.0, 148.0), unreal.Vector(0.1, 6.0, 6.0)),
):
    bd = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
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
    a.attach_to_component(
        head_comp, unreal.Name(""),
        unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, False,
    )
    gc = a.groom_component
    gc.set_editor_property("use_attach_parent_bound", True)
    gc.set_groom_asset(unreal.load_asset(ga_path))
    gc.set_binding_asset(unreal.load_asset(gb_path))
    is_lash = (role == "lash")
    is_brow = (role == "brow")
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
    desat_v = 0.10 if is_brow else (0.88 if (not is_lash and eff_red <= 0.04 and eff_mel <= 0.45) else 0.18)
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


def apply_skin(comp, lightness, warmth, only_skin_slots=False):
    val = max(0.72, min(1.28, 1.0 + lightness * 0.24))
    sat = max(-0.35, min(0.35, warmth * 0.14 - lightness * 0.08))
    tint = unreal.LinearColor(1.0 + warmth * 0.08, 1.0 + warmth * 0.015, 1.0 - warmth * 0.08, 1.0)
    for i in range(comp.get_num_materials()):
        sname = str(comp.get_material_slot_name(i)) if hasattr(comp, "get_material_slot_name") else ""
        if only_skin_slots and not sname.startswith("head_LOD"):
            continue
        mat = comp.get_material(i)
        if not mat:
            continue
        mid = comp.create_dynamic_material_instance(i, mat)
        if mid:
            mid.set_scalar_parameter_value("Basecolor Global Value Post-Bake", val)
            mid.set_scalar_parameter_value("Basecolor Global Saturation Post-Bake", sat)
            mid.set_vector_parameter_value("Basecolor Global Multiply Post-Bake", tint)


for p in SHOTS:
    cam_loc, cam_aim, fov = p["cam"]
    cap_actor.set_actor_location_and_rotation(cam_loc, unreal.MathLibrary.find_look_at_rotation(cam_loc, cam_aim), False, True)
    cap.set_editor_property("fov_angle", fov)

    for mn in all_mfc_morphs:
        head_comp.set_morph_target(unreal.Name(mn), float(p["morphs"].get(mn, 0.0)))

    ph, pv, sh, sv, sat, mult, sh_amt, sh_col = p["eye_color"]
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

    sl, sw = p["skin"]
    apply_skin(head_comp, sl, sw, only_skin_slots=True)
    apply_skin(body_comp, sl, sw, only_skin_slots=False)

    mel_v, red_v, dye = p["hair_color"]
    actors = [
        spawn_groom(p["lash"][0], p["lash"][1], 0.96, 0.08, (0.92, 0.92, 0.92), role="lash"),
        spawn_groom(p["hair"][0], p["hair"][1], mel_v, red_v, dye, role="scalp"),
        spawn_groom(p["brow"][0], p["brow"][1], mel_v, red_v, dye, role="brow"),
    ]

    head_comp.override_animation_data(None, False, False, 0.0, 1.0)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        cap.capture_scene()
        time.sleep(0.04)

    if p["id"] != "_warmup":
        unreal.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{p['id']}.png")
        unreal.log(f"FFC_LIVE_QA_RENDERED: {p['id']}.png")

    for a in actors:
        actor_sub.destroy_actor(a)

unreal.log("FFC_LIVE_QA_DONE")
