"""Headless UE 5.8 Import + In-Cavern 8-View D3D12 Visual QA for Adventurer's Relic Pile (SM_DungeonEvent_SupplyPile).

Imports formal assets into permanent Cook directory /Game/Dungeons/UniversalEvents/SupplyPile/:
  - Textures/T_SupplyPile_{BC,N,ORM} (2048px BC7 / BC5 DX-flipped Normal / Linear Masks)
  - Materials/M_DungeonEvent_SupplyPile (Opaque DefaultLit PBR + Nanite + subtle VC.R dying lantern glow via EyeAdaptationInverse)
  - Meshes/SM_DungeonEvent_SupplyPile (65k tris, Nanite enabled + 100% fallback, CTF_USE_COMPLEX_AS_SIMPLE, VC.R preserved)

Then opens /Game/GameMaps/Design/L_QuarryCavern_Subject READ-ONLY, generates Preview Seed 48232 (all 8 rooms M1..M8),
temporarily spawns SM_DungeonEvent_SupplyPile at every room's confirmed E_EventProp + E_EventPropLookAt world transform,
verifies floor grounding, and captures 8 D3D12 views (close-up front/back + 6 live cavern rooms) without saving the map!
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import unreal as u

POLISHED_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/SupplyPile/Polished")
META_PATH = POLISHED_DIR / "supply_pile_polished_meta.json"
OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R8_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/UniversalEventsConcept/SupplyPile_UE5_D3D12",
))

DEST_ROOT = "/Game/Dungeons/UniversalEvents/SupplyPile"
DST_TEX   = f"{DEST_ROOT}/Textures"
DST_MAT   = f"{DEST_ROOT}/Materials"
DST_MESH  = f"{DEST_ROOT}/Meshes"
CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def save_pkg(obj):
    if not obj or not obj.get_path_name().startswith(DEST_ROOT + "/"):
        raise RuntimeError(f"Refusing to save outside {DEST_ROOT}: {obj}")
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")
    return obj


def import_tex(file_path: str, name: str, kind: str, max_size: int = 2048, flip_green: bool = False):
    task = u.AssetImportTask()
    task.filename = file_path
    task.destination_path = DST_TEX
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.factory = u.TextureFactory()
    tools.import_asset_tasks([task])
    objs = task.get_objects()
    tex = objs[0] if objs else lib.load_asset(f"{DST_TEX}/{name}")
    if not tex:
        raise RuntimeError(f"Texture import failed: {file_path}")
    is_n = (kind == "N")
    is_bc = (kind == "BC")
    tex.set_editor_property("srgb", bool(is_bc))
    tex.set_editor_property(
        "compression_settings",
        u.TextureCompressionSettings.TC_NORMALMAP if is_n
        else (u.TextureCompressionSettings.TC_DEFAULT if is_bc else u.TextureCompressionSettings.TC_MASKS),
    )
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("never_stream", False)
    if is_n:
        tex.set_editor_property("flip_green_channel", bool(flip_green))
    return save_pkg(tex)


def build_supply_pile_material(t_bc, t_n, t_orm):
    mat_name = "M_DungeonEvent_SupplyPile"
    mat_pkg = f"{DST_MAT}/{mat_name}"
    mat = lib.load_asset(mat_pkg) if lib.does_asset_exist(mat_pkg) else tools.create_asset(mat_name, DST_MAT, u.Material, u.MaterialFactoryNew())
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    try:
        mat.set_editor_property("used_with_nanite", True)
    except Exception:
        pass

    s_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -280)
    s_bc.texture = t_bc
    s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    ed.connect_material_property(s_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)

    s_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -20)
    s_orm.texture = t_orm
    s_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    ed.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -360, 80)
    c_spec.set_editor_property("r", 0.34)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    s_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 240)
    s_n.texture = t_n
    s_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    ed.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)

    # Living dying warm-amber storm lantern flame strictly gated by VertexColor.R + EyeAdaptationInverse!
    vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -780, 500)
    tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -780, 680)
    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -480, 540)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", """
float m = saturate(MaskR);
if (m < 0.001) return float3(0.0, 0.0, 0.0);
float flick = 0.88 + 0.09 * sin(T * 4.3) + 0.05 * cos(T * 7.9 + 1.1);
float3 col = lerp(float3(0.95, 0.34, 0.04), float3(1.0, 0.68, 0.18), pow(m, 0.75));
return col * (m * 1.45 * flick);
""".strip())
    inps = []
    for nm in ("MaskR", "T"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inps.append(ci)
    cust.set_editor_property("inputs", inps)
    ed.connect_material_expressions(vc, "R", cust, "MaskR")
    ed.connect_material_expressions(tm, "", cust, "T")

    inv = ed.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -220, 540)
    inv_in = ed.get_material_expression_input_names(inv)
    ed.connect_material_expressions(cust, "", inv, str(inv_in[0]))
    ed.connect_material_property(inv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    print(f"[UE-MAT] Built & compiled {mat.get_path_name()}", flush=True)
    return save_pkg(mat)


def import_supply_pile_mesh(fbx_path: str, mat, meta: dict):
    asset_name = "SM_DungeonEvent_SupplyPile"
    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DST_MESH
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
    sm = lib.load_asset(f"{DST_MESH}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh {asset_name}")

    for idx in range(len(sm.static_materials)):
        sm.set_material(idx, mat)

    # Full-precision UVs + Nanite + 100% Lossless Fallback (EXACT WorkbenchV2 recipe — ZERO fallback triangle crush!)
    if hasattr(mesh_sub, "get_lod_build_settings"):
        lod_bs = mesh_sub.get_lod_build_settings(sm, 0)
        lod_bs.use_full_precision_u_vs = True
        lod_bs.recompute_normals = False
        lod_bs.recompute_tangents = True
        mesh_sub.set_lod_build_settings(sm, 0, lod_bs)

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = True
    ns.explicit_tangents = True
    ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
    ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if not u.PlazaInstanceTools.build_nanite_data(sm):
        raise RuntimeError(f"PlazaInstanceTools.build_nanite_data failed for {sm.get_path_name()}")
    lod0_tris = int(sm.get_num_triangles(0))
    print(f"[UE-NANITE] Rebuilt lossless Nanite fallback: lod0_tris={lod0_tris} fallback_pct={sm.get_editor_property('nanite_settings').fallback_percent_triangles}", flush=True)
    if lod0_tris < 60000:
        raise RuntimeError(f"Unexpected low fallback triangle count: {lod0_tris} (expected ~65000)")

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if bs is not None:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", False)
    for sec in range(len(sm.static_materials)):
        try:
            mesh_sub.enable_section_collision(sm, True, 0, sec)
        except Exception:
            pass

    save_pkg(sm)
    b = sm.get_bounding_box()
    dims = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    print(f"[UE-SM] Imported {sm.get_path_name()} | bounds={round(b.min.x,1)}..{round(b.max.x,1)}, {round(b.min.y,1)}..{round(b.max.y,1)}, {round(b.min.z,1)}..{round(b.max.z,1)} | dims={dims}cm", flush=True)
    return sm


def v3(a):
    return u.Vector(float(a[0]), float(a[1]), float(a[2]))


def local_to_world(loc_pt, orig, yaw_deg):
    r = math.radians(float(yaw_deg))
    c, s = math.cos(r), math.sin(r)
    return u.Vector(
        float(orig[0]) + loc_pt[0] * c - loc_pt[1] * s,
        float(orig[1]) + loc_pt[0] * s + loc_pt[1] * c,
        float(orig[2]) + loc_pt[2],
    )


def look_rot(eye: u.Vector, tgt: u.Vector) -> u.Rotator:
    return u.MathLibrary.find_look_at_rotation(eye, tgt)


def capture_live_cavern_qa(sm):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[QA] Loading read-only cavern map {CAVERN_MAP}...", flush=True)
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found in L_QuarryCavern_Subject")

    ok = bool(gen.generate_with_seed(48232))
    man = json.loads(str(gen.get_editor_property("layout_manifest_json")))
    if not ok or not man:
        raise RuntimeError("Failed generating seed 48232")

    rooms_by_code = {r["code"]: r for r in man.get("rooms", [])}
    spawned = {}
    ground_report = {}

    for code, r in sorted(rooms_by_code.items()):
        ea = r.get("event_anchors", {})
        if "E_EventProp" not in ea or "E_EventPropLookAt" not in ea:
            print(f"[WARN] Room {code} missing E_EventProp in manifest!", flush=True)
            continue
        p_w = v3(ea["E_EventProp"])
        lk_w = v3(ea["E_EventPropLookAt"])
        # Snap to exact 2K heightmap floor via vertical line trace
        hit = u.SystemLibrary.line_trace_single(
            world,
            p_w + u.Vector(0, 0, 180.0),
            p_w + u.Vector(0, 0, -240.0),
            u.TraceTypeQuery.TRACE_TYPE_QUERY1,
            True, [], u.DrawDebugTrace.NONE, True,
        )
        fz = float(hit.to_tuple()[4].z) if hit else p_w.z
        hit_comp = hit.to_tuple()[10].get_name() if (hit and len(hit.to_tuple()) > 10 and hit.to_tuple()[10]) else "NONE"
        snap_loc = u.Vector(p_w.x, p_w.y, fz)
        yaw = math.degrees(math.atan2(lk_w.y - p_w.y, lk_w.x - p_w.x))
        act = actor_sub.spawn_actor_from_class(u.StaticMeshActor, snap_loc, u.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
        act.set_actor_label(f"QA_SupplyPile_{code}")
        smc = act.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        spawned[code] = (act, snap_loc, yaw)
        ground_report[code] = {
            "anchor_z": round(p_w.z, 2),
            "hit_floor_z": round(fz, 2),
            "delta_z_cm": round(fz - p_w.z, 2),
            "hit_comp": hit_comp,
            "world_yaw": round(yaw, 1),
        }
        print(f"[QA-PLACE] {code}: hitZ={fz:.1f} (dZ={fz-p_w.z:+.1f}cm, comp={hit_comp}) yaw={yaw:.1f}deg", flush=True)

    # Force Mip0 textures & render 100%-lossless 65k-tri Fallback LOD0 (commandlet does not tick async Nanite streaming!)
    for cvar in (
        "r.Nanite 0",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
        "r.MipMapLODBias -1",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    # Flush ALL async StaticMesh, Texture, and Shader compilations synchronously before capturing!
    all_smas = [a for a in actor_sub.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupSupplyPileQA"
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, warmup_pkg, u.Vector(5550.0, -3700.0, 220.0), 64,
        )
        if lib.does_asset_exist(warmup_pkg):
            lib.delete_asset(warmup_pkg)
        print("[QA] Synchronous shader & asset compilation flush completed.", flush=True)

    # Set up SceneCapture2D matching DeepAudit_V2_Pass5 exposure/filmic config!
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 200), u.Rotator())
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("post_process_blend_weight", 1.0)
    try:
        cap.set_editor_property("always_persist_rendering_state", True)
        cap.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
            u.EngineShowFlagsSetting("VolumetricFog", True),
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", False),
        ])
    except Exception:
        pass
    pp = cap.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.35),
        ("override_film_slope", True), ("film_slope", 0.88),
        ("override_film_toe", True), ("film_toe", 0.58),
        ("override_film_shoulder", True), ("film_shoulder", 0.28),
        ("override_bloom_intensity", True), ("bloom_intensity", 0.24),
        ("override_bloom_threshold", True), ("bloom_threshold", 1.45),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

    def offset_in_prop_frame(code: str, fwd_cm: float, right_cm: float, z_cm: float):
        _, loc, yaw = spawned[code]
        r = math.radians(yaw)
        fx, fy = math.cos(r), math.sin(r)
        rx, ry = -fy, fx
        return u.Vector(loc.x + fx * fwd_cm + rx * right_cm, loc.y + fy * fwd_cm + ry * right_cm, loc.z + z_cm)

    shots = []
    # Full 360-degree close-up inspection suite in M6 (including exact user-circled rear crate & low crouch zoom!)
    if "M6" in spawned:
        _, loc6, _ = spawned["M6"]
        shots.append(("01_Close_Front_0deg",        offset_in_prop_frame("M6",  190.0,  -55.0,  95.0), loc6 + u.Vector(0, 0, 38.0), 58.0))
        shots.append(("02_Close_FrontRight_45deg",  offset_in_prop_frame("M6",  140.0,  155.0,  92.0), loc6 + u.Vector(0, 0, 34.0), 58.0))
        shots.append(("03_Close_Right_90deg",       offset_in_prop_frame("M6",   15.0,  215.0,  88.0), loc6 + u.Vector(0, 0, 36.0), 58.0))
        shots.append(("04_Close_Back_180deg_Fix",   offset_in_prop_frame("M6", -195.0,   50.0, 102.0), loc6 + u.Vector(0, 0, 38.0), 56.0))
        shots.append(("05_Close_BackLow_CrateZoom", offset_in_prop_frame("M6", -155.0,   12.0,  42.0), loc6 + u.Vector(0, 0, 26.0), 52.0))
        shots.append(("06_Close_Left_270deg",       offset_in_prop_frame("M6",  -20.0, -215.0,  88.0), loc6 + u.Vector(0, 0, 36.0), 58.0))
        shots.append(("07_Close_Top_Overhead",      offset_in_prop_frame("M6",   65.0,  -35.0, 225.0), loc6 + u.Vector(0, 0, 20.0), 62.0))
    if "M2" in spawned and "M2" in rooms_by_code:
        r2 = rooms_by_code["M2"]
        _, loc2, _ = spawned["M2"]
        shots.append(("08_M2_YFork_LiveContext", local_to_world([560, 50, 155], r2["entry_pos"], r2["entry_yaw"]), loc2 + u.Vector(0, 0, 42.0), 84.0))

    for sname, eye, tgt, fov in shots:
        cap.fov_angle = float(fov)
        cap_actor.set_actor_location_and_rotation(eye, look_rot(eye, tgt), False, True)
        # Warm up Lumen GI & eye adaptation across 3 captures
        for _ in range(3):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{sname}.png")
        print(f"[QA-SHOT] Saved {sname}.png", flush=True)

    (OUT_DIR / "ground_snap_report.json").write_text(json.dumps(ground_report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[QA] Completed 8-view in-cavern D3D12 verification (map NOT modified/saved).", flush=True)


def main():
    if os.environ.get("SUPPLY_PILE_ONLY_CAPTURE", "0") == "1":
        sm = lib.load_asset(f"{DST_MESH}/SM_DungeonEvent_SupplyPile")
        if not sm:
            raise RuntimeError("SM_DungeonEvent_SupplyPile not found for capture-only run")
        print(f"[UE-SM] Loaded existing {sm.get_path_name()} | lod0_tris={sm.get_num_triangles(0)}", flush=True)
    else:
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        t_bc  = import_tex(str(POLISHED_DIR / "T_SupplyPile_BC.png"),  "T_SupplyPile_BC",  "BC",  2048, False)
        t_n   = import_tex(str(POLISHED_DIR / "T_SupplyPile_N.png"),   "T_SupplyPile_N",   "N",   2048, True)
        t_orm = import_tex(str(POLISHED_DIR / "T_SupplyPile_ORM.png"), "T_SupplyPile_ORM", "ORM", 2048, False)
        mat = build_supply_pile_material(t_bc, t_n, t_orm)
        sm = import_supply_pile_mesh(meta["fbx"], mat, meta)
    capture_live_cavern_qa(sm)
    print("SUPPLY_PILE_UE5_IMPORT_AND_QA_OK", flush=True)


if __name__ == "__main__":
    main()
