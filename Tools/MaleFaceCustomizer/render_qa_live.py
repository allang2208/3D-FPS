"""Live D3D12 (r.Substrate=True) portrait & morph-tracking visual QA renderer.
Renders 6 curated presets (after PSO warmup) + 6 extreme morph-tracking stress shots,
using the exact calibrated MI_Hair / MI_MFC_Eye / MI_Jason_FullFace parameters from FPSFaceCustomizationApply.cpp.
Read-only against the UE project; outputs only PNGs to F:/FPSGAMEData/ArtReviews & ArtProduction.
"""

import pathlib
import time
import unreal

OUT_DIR = pathlib.Path("F:/FPSGAMEData/ArtReviews/MaleFaceCustomizer20261129/frames_v3")
OUT_DIR.mkdir(parents=True, exist_ok=True)
UI_SRC_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/UI_Presets")
UI_SRC_DIR.mkdir(parents=True, exist_ok=True)

OUT_ROOT = "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"
HEAD_PATH = f"{OUT_ROOT}/SKM_Jason_head_Customizable"
BODY_PATH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base"
FACE_MAT_PATH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/MI_Jason_FullFace"
EYE_MAT_PATH = f"{OUT_ROOT}/Materials/MI_MFC_Eye"
HAIR_MAT_PATH = "/Game/AsianMale_Jason/Demo/MetaHumans/Common/Materials/MI_Hair"
ENV_CUBE_PATH = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"
LASH_GA = "/Game/AsianMale_Jason/Character/Grooms/GA_Eyelashes_S_Sparse_Jason"
LASH_GB = f"{OUT_ROOT}/Bindings/GB_MFC_Eyelashes_default"

CAM_34 = (unreal.Vector(11.5, 55.0, 162.8), unreal.Vector(0.0, 5.0, 161.6), 28.0)
CAM_CLOSE_34 = (unreal.Vector(10.0, 38.0, 162.5), unreal.Vector(0.0, 6.0, 161.5), 28.0)
CAM_SIDE = (unreal.Vector(36.0, 14.0, 162.2), unreal.Vector(0.0, 5.5, 161.0), 28.0)

SHOTS = [
    # Warmup shot (discarded, warms up FHairStrandsVertexFactory + GPUSkinCache PSOs)
    {
        "id": "_warmup",
        "cam": CAM_34,
        "morphs": {},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_curly_fade", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_curly_fade"),
        "brow": ("/Game/AsianMale_Jason/Character/Grooms/GA_Eyebrows_M_WideJason", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_default"),
        "beard": None,
        "hair_color": (0.94, 0.10, (1.0, 1.0, 1.0)),
        "eye_color": (0.06, 0.14, 0.08, 0.10, 0.65, (1.0, 1.0, 1.0)),
        "skin": (0.0, 0.0),
    },
    # --- 6 Curated Presets (exact FPSFaceCatalog::GetPreset values) ---
    {
        "id": "p01_jason_default",
        "cam": CAM_34,
        "morphs": {},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_curly_fade", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_curly_fade"),
        "brow": ("/Game/AsianMale_Jason/Character/Grooms/GA_Eyebrows_M_WideJason", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_default"),
        "beard": None,
        "hair_color": (0.94, 0.10, (1.0, 1.0, 1.0)),
        "eye_color": (0.06, 0.14, 0.08, 0.10, 0.65, (1.0, 1.0, 1.0)),
        "skin": (0.0, 0.0),
    },
    {
        "id": "p02_youth_slender",
        "cam": CAM_34,
        "morphs": {"MFC_Face_1": 1.0, "MFC_Eye_2": 1.0, "MFC_Nose_2": 1.0, "MFC_Mouth_2": 1.0, "MFC_Sculpt_JawWidth": -0.20, "MFC_Sculpt_CheekFullness": -0.15},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_side_swept", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_side_swept"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_natural", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_natural"),
        "beard": None,
        "hair_color": (0.94, 0.10, (1.0, 1.0, 1.0)),
        "eye_color": (0.06, 0.14, 0.08, 0.10, 0.65, (1.0, 1.0, 1.0)),
        "skin": (0.22, 0.0),
    },
    {
        "id": "p03_handsome_hero",
        "cam": CAM_34,
        "morphs": {"MFC_Face_2": 1.0, "MFC_Eye_3": 1.0, "MFC_Nose_3": 1.0, "MFC_Mouth_3": 1.0, "MFC_Sculpt_BrowDepth": 0.20},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_swept_up", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_swept_up"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_slight_arch", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_slight_arch"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_short_stubble", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_short_stubble"),
        "hair_color": (0.82, 0.24, (1.0, 0.94, 0.86)),
        "eye_color": (0.08, 0.56, 0.11, 0.40, 1.35, (1.05, 0.92, 0.72)),
        "skin": (0.10, 0.0),
    },
    {
        "id": "p04_silver_wolf",
        "cam": CAM_34,
        "morphs": {"MFC_Face_2": 1.0, "MFC_Eye_5": 1.0, "MFC_Nose_3": 1.0, "MFC_Mouth_3": 1.0, "MFC_Sculpt_JawWidth": -0.18, "MFC_Sculpt_CheekFullness": -0.24, "MFC_Sculpt_EyeTilt": 0.28, "MFC_Sculpt_BrowDepth": 0.28},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_layered", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_layered"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_slit", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_slit"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_short_stubble", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_short_stubble"),
        "hair_color": (0.32, 0.02, (0.76, 0.82, 0.92)),
        "eye_color": (0.56, 0.64, 0.55, 0.50, 0.28, (1.02, 1.05, 1.10)),
        "skin": (0.14, -0.08),
    },
    {
        "id": "p05_tactical_elite",
        "cam": CAM_34,
        "morphs": {"MFC_Face_4": 1.0, "MFC_Eye_5": 1.0, "MFC_Nose_5": 1.0, "MFC_Mouth_5": 1.0, "MFC_Sculpt_JawWidth": 0.15, "MFC_Sculpt_BrowDepth": 0.18},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_clean", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_clean"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_flat_thick", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_flat_thick"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_mid_stubble", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_mid_stubble"),
        "hair_color": (0.82, 0.24, (1.0, 0.94, 0.86)),
        "eye_color": (0.57, 0.48, 0.54, 0.35, 0.85, (0.86, 0.96, 1.08)),
        "skin": (0.0, 0.0),
    },
    {
        "id": "p06_rugged_veteran",
        "cam": CAM_34,
        "morphs": {"MFC_Face_5": 1.0, "MFC_Eye_6": 1.0, "MFC_Nose_6": 1.0, "MFC_Mouth_5": 1.0, "MFC_Sculpt_JawWidth": 0.22, "MFC_Sculpt_BrowDepth": 0.38},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_buzz_cut", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_buzz_cut"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_flat_thick", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_flat_thick"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_short_full", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_short_full"),
        "hair_color": (0.94, 0.10, (1.0, 1.0, 1.0)),
        "eye_color": (0.12, 0.44, 0.17, 0.34, 0.95, (1.0, 0.96, 0.84)),
        "skin": (-0.20, 0.16),
    },
    # --- 6 Extreme Morph-Tracking Stress Tests ---
    {
        "id": "s01_base_legacy01_brow_34",
        "cam": CAM_CLOSE_34,
        "morphs": {},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_side_swept", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_side_swept"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_natural", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_natural"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_short_full", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_short_full"),
        "hair_color": (0.94, 0.10, (1.0, 1.0, 1.0)),
        "eye_color": (0.06, 0.14, 0.08, 0.10, 0.65, (1.0, 1.0, 1.0)),
        "skin": (0.0, 0.0),
    },
    {
        "id": "s02_base_legacy01_brow_side",
        "cam": CAM_SIDE,
        "morphs": {},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_side_swept", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_side_swept"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_natural", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_natural"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_short_full", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_short_full"),
        "hair_color": (0.94, 0.10, (1.0, 1.0, 1.0)),
        "eye_color": (0.06, 0.14, 0.08, 0.10, 0.65, (1.0, 1.0, 1.0)),
        "skin": (0.0, 0.0),
    },
    {
        "id": "s03_extreme_narrow_v_34",
        "cam": CAM_CLOSE_34,
        "morphs": {"MFC_Face_1": 1.0, "MFC_Sculpt_JawWidth": -1.0, "MFC_Sculpt_ChinLength": 1.0, "MFC_Sculpt_CheekFullness": -1.0, "MFC_Sculpt_BrowDepth": 1.0, "MFC_Sculpt_EyeHeight": 1.0},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_layered", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_layered"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_natural", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_natural"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_long_full", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_long_full"),
        "hair_color": (0.82, 0.24, (1.0, 0.94, 0.86)),
        "eye_color": (0.08, 0.56, 0.11, 0.40, 1.35, (1.05, 0.92, 0.72)),
        "skin": (0.05, 0.0),
    },
    {
        "id": "s04_extreme_narrow_v_side",
        "cam": CAM_SIDE,
        "morphs": {"MFC_Face_1": 1.0, "MFC_Sculpt_JawWidth": -1.0, "MFC_Sculpt_ChinLength": 1.0, "MFC_Sculpt_CheekFullness": -1.0, "MFC_Sculpt_BrowDepth": 1.0, "MFC_Sculpt_EyeHeight": 1.0},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_layered", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_layered"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_natural", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_natural"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_long_full", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_long_full"),
        "hair_color": (0.82, 0.24, (1.0, 0.94, 0.86)),
        "eye_color": (0.08, 0.56, 0.11, 0.40, 1.35, (1.05, 0.92, 0.72)),
        "skin": (0.05, 0.0),
    },
    {
        "id": "s05_extreme_wide_sq_34",
        "cam": CAM_CLOSE_34,
        "morphs": {"MFC_Face_5": 1.0, "MFC_Sculpt_JawWidth": 1.0, "MFC_Sculpt_ChinShape": 1.0, "MFC_Sculpt_CheekWidth": 1.0, "MFC_Sculpt_BrowDepth": -1.0, "MFC_Sculpt_EyeHeight": -1.0},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_buzz_cut", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_buzz_cut"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_slit", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_slit"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_goatee", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_goatee"),
        "hair_color": (0.94, 0.10, (1.0, 1.0, 1.0)),
        "eye_color": (0.57, 0.48, 0.54, 0.35, 0.85, (0.86, 0.96, 1.08)),
        "skin": (-0.10, 0.08),
    },
    {
        "id": "s06_extreme_wide_sq_side",
        "cam": CAM_SIDE,
        "morphs": {"MFC_Face_5": 1.0, "MFC_Sculpt_JawWidth": 1.0, "MFC_Sculpt_ChinShape": 1.0, "MFC_Sculpt_CheekWidth": 1.0, "MFC_Sculpt_BrowDepth": -1.0, "MFC_Sculpt_EyeHeight": -1.0},
        "hair": (f"{OUT_ROOT}/Grooms/Hair/GA_MFC_Hair_buzz_cut", f"{OUT_ROOT}/Bindings/GB_MFC_Hair_buzz_cut"),
        "brow": (f"{OUT_ROOT}/Grooms/Eyebrows/GA_MFC_Eyebrows_slit", f"{OUT_ROOT}/Bindings/GB_MFC_Eyebrows_slit"),
        "beard": (f"{OUT_ROOT}/Grooms/Beards/GA_MFC_Beards_goatee", f"{OUT_ROOT}/Bindings/GB_MFC_Beards_goatee"),
        "hair_color": (0.94, 0.10, (1.0, 1.0, 1.0)),
        "eye_color": (0.57, 0.48, 0.54, 0.35, 0.85, (0.86, 0.96, 1.08)),
        "skin": (-0.10, 0.08),
    },
]

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass

def spawn_dir_light(pitch, yaw, intensity, color, cast_shadows=False, source_angle=8.0):
    # Note: unreal.Rotator positional args are (roll, pitch, yaw)! Always use keyword args.
    a = actor_sub.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0, 0, 300),
        unreal.Rotator(roll=0.0, pitch=float(pitch), yaw=float(yaw)),
    )
    lc = a.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", unreal.Color(int(color[0]*255), int(color[1]*255), int(color[2]*255), 255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))
    lc.set_editor_property("light_source_angle", float(source_angle))
    return a

# Studio 3-point portrait lighting (face looks toward +Y, so front lights shine along -Y => negative Yaw):
# Key front-right (-125), Soft Fill front-left (-55) illuminating eye sockets & iris, Rim back-left (+55) separating hair!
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

# Matte dark cold-steel studio backdrop walls (Cube slabs avoid backface culling on both front and 75deg side cameras)
cube_mesh = unreal.load_asset("/Engine/BasicShapes/Cube")
base_mat = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl in (
    (unreal.Vector(0.0, -95.0, 155.0), unreal.Vector(6.0, 0.1, 6.0)),
    (unreal.Vector(-95.0, 0.0, 155.0), unreal.Vector(0.1, 6.0, 6.0)),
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
    eff_mel = 0.96 if is_lash else (max(mel_v, 0.76) if is_brow else (max(mel_v, 0.68) if is_beard else mel_v))
    eff_red = 0.08 if is_lash else red_v
    eff_dye = unreal.LinearColor(0.92, 0.92, 0.92, 0.0) if is_lash else unreal.LinearColor(dye_rgb[0], dye_rgb[1], dye_rgb[2], 0.0)
    hair_rough = 0.68 if is_lash else (0.62 if is_brow else (0.56 if is_beard else 0.44))
    overall_rough = 0.70 if is_lash else (0.64 if is_brow else (0.58 if is_beard else 0.50))
    spec0 = 0.05 if is_lash else (0.08 if is_brow else (0.16 if is_beard else 0.26))
    spec1 = 0.08 if is_lash else (0.12 if is_brow else (0.24 if is_beard else 0.34))
    spec_front = 0.04 if is_lash else (0.06 if is_brow else (0.14 if is_beard else 0.24))
    spec_edge = 0.05 if is_lash else (0.08 if is_brow else (0.18 if is_beard else 0.26))
    r_int = 0.02 if is_lash else (0.03 if is_brow else (0.06 if is_beard else 0.09))
    for i in range(gc.get_num_materials()):
        mid = gc.create_dynamic_material_instance(i, hair_mat)
        if mid:
            mid.set_scalar_parameter_value("hairMelanin", eff_mel)
            mid.set_scalar_parameter_value("hairRedness", eff_red)
            mid.set_scalar_parameter_value("MelaninVariationFine", 0.22)
            mid.set_scalar_parameter_value("MelaninVariationRough", 0.14)
            desat_v = 0.88 if (not is_lash and eff_red <= 0.04 and eff_mel <= 0.45) else 0.22
            mid.set_scalar_parameter_value("Desat", desat_v)
            mid.set_scalar_parameter_value("HairRoughness", hair_rough)
            mid.set_scalar_parameter_value("RoughnessOverall", overall_rough)
            mid.set_scalar_parameter_value("Spec0", spec0)
            mid.set_scalar_parameter_value("Spec1", spec1)
            mid.set_scalar_parameter_value("SpecFront", spec_front)
            mid.set_scalar_parameter_value("SpecEdge", spec_edge)
            mid.set_scalar_parameter_value("RIntensity", r_int)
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

def apply_skin(comp, lightness, warmth):
    val = max(0.72, min(1.28, 1.0 + lightness * 0.24))
    sat = max(-0.35, min(0.35, warmth * 0.14 - lightness * 0.08))
    tint = unreal.LinearColor(1.0 + warmth * 0.08, 1.0 + warmth * 0.015, 1.0 - warmth * 0.08, 1.0)
    for i in range(comp.get_num_materials()):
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

    ph, pv, sh, sv, sat, mult = p["eye_color"]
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

    sl, sw = p["skin"]
    head_comp.set_material_by_name("lambert1", face_mat)
    apply_skin(head_comp, sl, sw)
    apply_skin(body_comp, sl, sw)

    mel_v, red_v, dye = p["hair_color"]
    actors = [
        spawn_groom(LASH_GA, LASH_GB, 0.95, 0.08, (0.92, 0.92, 0.92), role="lash"),
        spawn_groom(p["hair"][0], p["hair"][1], mel_v, red_v, dye, role="scalp"),
        spawn_groom(p["brow"][0], p["brow"][1], mel_v, red_v, dye, role="brow"),
    ]
    if p["beard"]:
        actors.append(spawn_groom(p["beard"][0], p["beard"][1], mel_v, red_v, dye, role="beard"))

    head_comp.override_animation_data(None, False, False, 0.0, 1.0)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        cap.capture_scene()
        time.sleep(0.04)

    if p["id"] != "_warmup":
        unreal.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{p['id']}.png")
        unreal.log(f"MFC_LIVE_QA_RENDERED: {p['id']}.png")

    for a in actors:
        actor_sub.destroy_actor(a)

unreal.log("MFC_LIVE_QA_DONE")
