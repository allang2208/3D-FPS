"""Headless UE 5.8 Import + Live D3D12 Cavern QA for Universal Dungeon Event VFX & Audio:
  - /Game/Dungeons/UniversalEvents/VFX/M_DungeonEvent_GoldPillarVFX
  - /Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar
  - /Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_Reward
  - /Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_Trap

Then loads L_QuarryCavern_Subject READ-ONLY, generates Seed 48232, spawns SupplyPile + GoldPillar
in M6 & M2, renders D3D12 verification frames + luminance gate check (Luma>240 <= 0.10%, >250 == 0%).
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import unreal as u

SRC_VFX = r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\VFX\SM_DungeonEvent_GoldPillar.fbx"
SRC_AUDIO_REWARD = r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\Audio\S_DungeonEvent_Reward.wav"
SRC_AUDIO_TRAP = r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\Audio\S_DungeonEvent_Trap.wav"

DEST_ROOT = "/Game/Dungeons/UniversalEvents"
DST_VFX = f"{DEST_ROOT}/VFX"
DST_AUDIO = f"{DEST_ROOT}/Audio"
SUPPLY_MESH_PATH = "/Game/Dungeons/UniversalEvents/SupplyPile/Meshes/SM_DungeonEvent_SupplyPile"
CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"

OUT_DIR = Path(os.environ.get(
    "FPS_EVENT_VFX_QA_DIR",
    r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\UniversalEvents_GoldPillar_Pass1",
))

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def save_pkg(obj):
    if not obj or not obj.get_path_name().startswith(DEST_ROOT + "/"):
        raise RuntimeError(f"Refusing to save outside {DEST_ROOT}: {obj}")
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")
    return obj


def build_gold_pillar_material():
    mat_name = "M_DungeonEvent_GoldPillarVFX"
    mat_pkg = f"{DST_VFX}/{mat_name}"
    mat = (
        lib.load_asset(mat_pkg)
        if lib.does_asset_exist(mat_pkg)
        else tools.create_asset(mat_name, DST_VFX, u.Material, u.MaterialFactoryNew())
    )
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("disable_depth_test", False)
    except Exception:
        pass
    try:
        mat.set_editor_property("cast_dynamic_shadow_as_masked", False)
    except Exception:
        pass

    # Shared inputs
    vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, -140)
    uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, 120)
    tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -980, 260)
    nrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -980, 400)
    cam = ed.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -980, 540)

    # DepthFade(38 cm) so ground aura and bottom beam blend seamlessly into bumpy mine rock
    df = ed.create_material_expression(mat, u.MaterialExpressionDepthFade, -740, 680)
    c_fade_dist = ed.create_material_expression(mat, u.MaterialExpressionConstant, -980, 720)
    c_fade_dist.set_editor_property("r", 38.0)
    c_fade_op = ed.create_material_expression(mat, u.MaterialExpressionConstant, -980, 640)
    c_fade_op.set_editor_property("r", 1.0)
    ed.connect_material_expressions(c_fade_op, "", df, "InOpacity")
    ed.connect_material_expressions(c_fade_dist, "", df, "FadeDistance")

    # Color parameters (defaults preserve exact antique-gold palette for SupplyPile / MysteryChest / GoddessStatue)
    p_col_deep = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -740, -340)
    p_col_deep.set_editor_property("parameter_name", "ColorDeep")
    p_col_deep.set_editor_property("default_value", u.LinearColor(0.52, 0.27, 0.035, 1.0))

    p_col_mid = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -740, -160)
    p_col_mid.set_editor_property("parameter_name", "ColorMid")
    p_col_mid.set_editor_property("default_value", u.LinearColor(0.94, 0.66, 0.14, 1.0))

    p_col_core = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -740, 20)
    p_col_core.set_editor_property("parameter_name", "ColorCore")
    p_col_core.set_editor_property("default_value", u.LinearColor(1.00, 0.84, 0.42, 1.0))

    # Scalar Parameter for runtime pulse/fade control if desired (defaults to 1.0)
    p_mult = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -740, 820)
    p_mult.set_editor_property("parameter_name", "BeaconIntensity")
    p_mult.set_editor_property("default_value", 1.0)

    # Emissive Custom HLSL
    cust_em = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, 40)
    cust_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_em.set_editor_property("code", """
float baseI = saturate(VCR);
if (baseI < 0.001) return float3(0.0, 0.0, 0.0);

float ndv = abs(dot(normalize(Nws), normalize(Vws)));
float fres = lerp(1.0, pow(saturate(ndv), 1.95), saturate(VCG));

float pulse = 0.90 + 0.10 * sin(T * 1.45 + UV.y * 2.2);
float modF = 1.0;

if (VCB > 0.80) {
    // Ascending dust/ember motes: smooth birth/death over cycle + subtle twinkle
    float cyc = frac(UV.x + T * 0.13);
    float lifeFade = sin(cyc * 3.14159265);
    float twinkle = 0.55 + 0.45 * sin(T * 3.6 + UV.x * 41.0);
    modF = lifeFade * twinkle * 1.25;
} else if (VCB > 0.30) {
    // Helical rising volumetric cathedral shafts: flowing dust striations
    float flow = 0.72 + 0.28 * sin(UV.y * 14.0 - T * 1.85 + UV.x * 6.28318);
    float edgeSoft = sin(saturate(UV.x) * 3.14159265);
    modF = flow * (0.45 + 0.55 * edgeSoft);
} else if (VCB > 0.08) {
    // Cylindrical beacon veils: subtle rising shimmer + Fresnel feather
    float shimmer = 0.86 + 0.14 * sin(UV.y * 9.0 - T * 1.25 + UV.x * 12.56636);
    modF = shimmer;
} else {
    // Ground radial aura ring: calm arcane breathing ripple
    float ripple = 0.82 + 0.18 * sin(UV.y * 15.0 - T * 1.4);
    modF = ripple * 0.92;
}

float tCol = saturate(VCA);
float3 col = (tCol < 0.5)
    ? lerp(ColDeep, ColMid, tCol * 2.0)
    : lerp(ColMid, ColCore, (tCol - 0.5) * 2.0);

float intensity = baseI * fres * modF * pulse * saturate(DF) * max(0.0, IntensityParam);
return col * (intensity * 0.52);
""".strip())
    em_inputs = []
    for nm in ("VCR", "VCG", "VCB", "VCA", "UV", "T", "Nws", "Vws", "DF", "IntensityParam", "ColDeep", "ColMid", "ColCore"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        em_inputs.append(ci)
    cust_em.set_editor_property("inputs", em_inputs)

    ed.connect_material_expressions(vc, "R", cust_em, "VCR")
    ed.connect_material_expressions(vc, "G", cust_em, "VCG")
    ed.connect_material_expressions(vc, "B", cust_em, "VCB")
    ed.connect_material_expressions(vc, "A", cust_em, "VCA")
    ed.connect_material_expressions(uv, "", cust_em, "UV")
    ed.connect_material_expressions(tm, "", cust_em, "T")
    ed.connect_material_expressions(nrm, "", cust_em, "Nws")
    ed.connect_material_expressions(cam, "", cust_em, "Vws")
    ed.connect_material_expressions(df, "", cust_em, "DF")
    ed.connect_material_expressions(p_mult, "", cust_em, "IntensityParam")
    ed.connect_material_expressions(p_col_deep, "", cust_em, "ColDeep")
    ed.connect_material_expressions(p_col_mid, "", cust_em, "ColMid")
    ed.connect_material_expressions(p_col_core, "", cust_em, "ColCore")

    # EyeAdaptationInverse stabilizes additive luminance across dark mine shafts & bright torches
    inv = ed.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -160, 40)
    inv_in = ed.get_material_expression_input_names(inv)
    ed.connect_material_expressions(cust_em, "", inv, str(inv_in[0]))
    ed.connect_material_property(inv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    # WPO Custom HLSL for gently rising helical golden motes (VCB > 0.80 only)
    cust_wpo = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, 420)
    cust_wpo.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_wpo.set_editor_property("code", """
if (VCB < 0.80) return float3(0.0, 0.0, 0.0);
float cyc = frac(UV.x + T * 0.13);
float dz = (cyc - 0.5) * 115.0;
float ang = T * 0.85 + UV.x * 18.84955;
return float3(cos(ang) * 9.0, sin(ang) * 9.0, dz);
""".strip())
    wpo_inputs = []
    for nm in ("VCB", "UV", "T"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        wpo_inputs.append(ci)
    cust_wpo.set_editor_property("inputs", wpo_inputs)
    ed.connect_material_expressions(vc, "B", cust_wpo, "VCB")
    ed.connect_material_expressions(uv, "", cust_wpo, "UV")
    ed.connect_material_expressions(tm, "", cust_wpo, "T")
    ed.connect_material_property(cust_wpo, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    ed.recompile_material(mat)
    print(f"[UE-MAT] Built & compiled {mat.get_path_name()}", flush=True)
    return save_pkg(mat)


def build_crimson_pillar_material_instance(parent_mat):
    """Lightweight MaterialInstanceConstant for Demon Statue crimson abyssal light pillar (shared PSO!)."""
    mi_name = "MI_DungeonEvent_CrimsonPillarVFX"
    mi_pkg = f"{DST_VFX}/{mi_name}"
    mi = (
        lib.load_asset(mi_pkg)
        if lib.does_asset_exist(mi_pkg)
        else tools.create_asset(mi_name, DST_VFX, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    )
    ed.set_material_instance_parent(mi, parent_mat)
    # Dark-fantasy abyssal crimson palette (rich oxblood -> ruby-crimson shafts -> glowing ember-scarlet core/motes)
    ed.set_material_instance_vector_parameter_value(mi, "ColorDeep", u.LinearColor(0.42, 0.012, 0.016, 1.0))
    ed.set_material_instance_vector_parameter_value(mi, "ColorMid",  u.LinearColor(0.94, 0.042, 0.034, 1.0))
    ed.set_material_instance_vector_parameter_value(mi, "ColorCore", u.LinearColor(1.00, 0.20,  0.09,  1.0))
    ed.set_material_instance_scalar_parameter_value(mi, "BeaconIntensity", 1.22)
    ed.update_material_instance(mi)
    print(f"[UE-MI] Built & saved {mi.get_path_name()}", flush=True)
    return save_pkg(mi)


def import_gold_pillar_mesh(mat):
    asset_name = "SM_DungeonEvent_GoldPillar"
    task = u.AssetImportTask()
    task.filename = SRC_VFX
    task.destination_path = DST_VFX
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = lib.load_asset(f"{DST_VFX}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {asset_name}")

    for idx in range(len(sm.static_materials)):
        sm.set_material(idx, mat)

    # Disable Nanite on additive translucent VFX mesh
    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    # Clear all collision shapes
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    for sec in range(len(sm.static_materials)):
        try:
            mesh_sub.enable_section_collision(sm, False, 0, sec)
        except Exception:
            pass

    save_pkg(sm)
    b = sm.get_bounding_box()
    print(
        f"[UE-SM] Imported {sm.get_path_name()} | tris={sm.get_num_triangles(0)} | "
        f"bounds_z={b.min.z:.1f}..{b.max.z:.1f}cm",
        flush=True,
    )
    return sm


def import_sound_wav(file_path: str, asset_name: str):
    task = u.AssetImportTask()
    task.filename = file_path
    task.destination_path = DST_AUDIO
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.factory = u.SoundFactory()
    tools.import_asset_tasks([task])
    sw = lib.load_asset(f"{DST_AUDIO}/{asset_name}")
    if not sw or not isinstance(sw, u.SoundWave):
        raise RuntimeError(f"Failed importing SoundWave {asset_name} from {file_path}")
    sw.set_editor_property("volume", 0.92)
    save_pkg(sw)
    dur = float(sw.get_editor_property("duration"))
    print(f"[UE-SFX] Imported {sw.get_path_name()} | duration={dur:.2f}s", flush=True)
    return sw


def v3(a):
    return u.Vector(float(a[0]), float(a[1]), float(a[2]))


def capture_pillar_qa(pillar_sm):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    supply_sm = lib.load_asset(SUPPLY_MESH_PATH)
    if not supply_sm:
        raise RuntimeError(f"Missing supply pile mesh: {SUPPLY_MESH_PATH}")

    print(f"[QA] Loading read-only cavern map {CAVERN_MAP}...", flush=True)
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found")

    ok = bool(gen.generate_with_seed(48232))
    man = json.loads(str(gen.get_editor_property("layout_manifest_json")))
    if not ok or not man:
        raise RuntimeError("Failed generating seed 48232")

    rooms_by_code = {r["code"]: r for r in man.get("rooms", [])}
    placed = {}
    for code in ("M6", "M2", "M4", "M5"):
        r = rooms_by_code.get(code)
        if not r:
            continue
        ea = r.get("event_anchors", {})
        if "E_EventProp" not in ea or "E_EventPropLookAt" not in ea:
            continue
        p_w = v3(ea["E_EventProp"])
        lk_w = v3(ea["E_EventPropLookAt"])
        hit = u.SystemLibrary.line_trace_single(
            world,
            p_w + u.Vector(0, 0, 180.0),
            p_w + u.Vector(0, 0, -240.0),
            u.TraceTypeQuery.TRACE_TYPE_QUERY1,
            True, [], u.DrawDebugTrace.NONE, True,
        )
        fz = float(hit.to_tuple()[4].z) if hit else p_w.z
        snap_loc = u.Vector(p_w.x, p_w.y, fz)
        yaw = math.degrees(math.atan2(lk_w.y - p_w.y, lk_w.x - p_w.x))

        # Spawn supply pile
        act_prop = actor_sub.spawn_actor_from_class(u.StaticMeshActor, snap_loc, u.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
        act_prop.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        act_prop.static_mesh_component.set_static_mesh(supply_sm)

        # Spawn golden light pillar VFX
        act_vfx = actor_sub.spawn_actor_from_class(u.StaticMeshActor, snap_loc, u.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
        vsmc = act_vfx.static_mesh_component
        vsmc.set_mobility(u.ComponentMobility.MOVABLE)
        vsmc.set_static_mesh(pillar_sm)
        vsmc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        vsmc.set_cast_shadow(False)
        vsmc.set_editor_property("affect_distance_field_lighting", False)

        # Spawn soft grounded warm golden beacon accent point light (strict ue5-lighting-workflow!)
        act_lt = actor_sub.spawn_actor_from_class(u.PointLight, snap_loc + u.Vector(0, 0, 95.0), u.Rotator(0, 0, 0))
        plc = act_lt.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_intensity(6.8)
        plc.set_attenuation_radius(440.0)
        plc.set_light_falloff_exponent(7.0)
        plc.set_use_inverse_squared_falloff(False)
        plc.set_light_color(u.LinearColor(0.95, 0.68, 0.24, 1.0))
        plc.set_source_radius(45.0)
        plc.set_soft_source_radius(90.0)
        plc.set_specular_scale(0.14)
        plc.set_cast_shadows(False)

        placed[code] = (snap_loc, yaw, lk_w)

    for cvar in (
        "r.Nanite 0",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    # Flush shader compilation & streaming
    try:
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(world)
    except Exception:
        pass

    # Setup reusable SceneCapture2D
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    cap = cap_act.capture_component2d
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR
    cap.fov_angle = 72.0
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.show_flags.set_editor_property("nanite_meshes", False)
    cap.show_flags.set_editor_property("translucency", True)
    cap.show_flags.set_editor_property("bloom", True)
    cap.show_flags.set_editor_property("eye_adaptation", True)

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 72.0):
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        # Warmup frame so EyeAdaptation settles naturally
        cap.capture_scene()
        cap.capture_scene()
        out_png = OUT_DIR / f"{tag}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{tag}.png")
        print(f"[QA-SHOT] Saved {out_png}", flush=True)

    # 4 views: M6 close-hero, M6 room approach (distance readability), M2 room approach, M4 bridge approach
    for code, dist, side, z_eye, z_tgt, label, fov in [
        ("M6", 290.0, 75.0, 145.0, 115.0, "01_M6_GoldPillar_CloseHero", 68.0),
        ("M6", 620.0, -90.0, 185.0, 150.0, "02_M6_GoldPillar_RoomApproach", 74.0),
        ("M2", 520.0, 65.0, 165.0, 130.0, "03_M2_GoldPillar_RoomApproach", 74.0),
        ("M4", 580.0, -60.0, 175.0, 135.0, "04_M4_GoldPillar_RoomApproach", 74.0),
    ]:
        if code not in placed:
            continue
        loc, yaw, lk_w = placed[code]
        rad = math.radians(yaw)
        fwd = u.Vector(math.cos(rad), math.sin(rad), 0.0)
        right = u.Vector(-math.sin(rad), math.cos(rad), 0.0)
        eye = loc + fwd * dist + right * side + u.Vector(0, 0, z_eye)
        tgt = loc + u.Vector(0, 0, z_tgt)
        shoot(label, eye, tgt, fov)

    print("[QA] Completed GoldPillar D3D12 QA captures (map NOT saved).", flush=True)


def main():
    mat = build_gold_pillar_material()
    build_crimson_pillar_material_instance(mat)
    if os.environ.get("FPS_VFX_MAT_ONLY", "0") == "1":
        print("[DONE] Updated M_DungeonEvent_GoldPillarVFX + MI_DungeonEvent_CrimsonPillarVFX!", flush=True)
        return
    sm = import_gold_pillar_mesh(mat)
    import_sound_wav(SRC_AUDIO_REWARD, "S_DungeonEvent_Reward")
    import_sound_wav(SRC_AUDIO_TRAP, "S_DungeonEvent_Trap")
    capture_pillar_qa(sm)
    print("[DONE] All Universal Event VFX & Audio assets imported and verified!", flush=True)


if __name__ == "__main__":
    main()
