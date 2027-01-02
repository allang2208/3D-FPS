"""UE 5.8 Idempotent Level Upgrade & D3D12 Multi-Angle QA for HM_Warmup Left/Right Bent Vista Corridors.

Replaces the cramped ~2.2 m recessed alcoves behind HM_Warmup's Left (-Y) and Right (+Y)
locked wrought-iron grilles in /Game/GameMaps/Design/L_HedgeMaze_Subject with:
  - Symmetrical 19.2 m deep straight flagstone hedge corridors extending outward along -Y / +Y;
  - A clean 90-degree bend turning deeper into the maze (+X, 9.6 m turned leg) and watertight end-seal
    mathematically hidden from every reachable sightline inside HM_Warmup;
  - 100% reused HedgeMaze PlanA49/A53/V13/V11/V8 meshes & materials (+0 MB texture VRAM);
  - Preserved locked wrought-iron grilles, stone parapets, and HM_T1_Collider_{West,East} (100% impassable);
  - Compliant ue5-lighting-workflow shadowless Unitless lighting (k=6.8-7.4, InvExp=0.76, Volumetric=0).

Pipeline (single V4.2 D3D12 commandlet ticket):
  0. Back up L_HedgeMaze_Subject.umap & SM_HM_CampTerrain.uasset to F:/.../Before/ (never overwrites).
  1. Capture matched BEFORE D3D12 shots (wide room + left grille + right grille) if not yet captured.
  2. Re-import trimmed SM_HM_CampTerrain (depressed strictly in X>2200 & |Y|>720 exterior pockets,
     preserving M_HM_Camp_MudGround_V2, Non-Nanite, 3 LODs, and CTF_UseComplexAsSimple).
  3. Cleanly retire cramped vista alcove walls/caps + remove their overlapping HM46_FixedHedges &
     HM42_Canopy HISM instances (preserving all HM_Warmup walls, lintels, pilasters, grilles & colliders).
  4. Spawn idempotent HM_WarmupSide_Corridors (HISM batches) + 4 shadowless warm corridor lights +
     reposition/retune HM_T1_Light_VistaMist_{W,E}, then save L_HedgeMaze_Subject.umap.
  5. Transiently run GenerateWithSeed(73109) (never saved!) + 50-seed layout audit + map silhouette
     audit, and capture 8 AFTER D3D12 views (user wide, left/right grilles, left/right interior bend,
     left/right corner close-up, and high bird's-eye overview with procedural maze active).

Usage via V4.2 queue:
  & ./Tools/Build/Invoke-UEPython.ps1 `
      -ScriptPath D:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/WarmupSideCorridors/upgrade_warmup_side_corridors_ue5.py `
      -Options @("-AllowCommandletRendering", "-d3d12")
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

BUILD_DIR = Path(__file__).resolve().parents[3] / "Build"
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as u

ROOT = Path(r"D:/FPS3D/FPSGAME")
MAP_PKG = "/Game/GameMaps/Design/L_HedgeMaze_Subject"
MAP_DISK = ROOT / "Content/GameMaps/Design/L_HedgeMaze_Subject.umap"
TERRAIN_PKG = "/Game/Dungeons/HedgeMaze/MeshesV6/SM_HM_CampTerrain"
TERRAIN_DISK = ROOT / "Content/Dungeons/HedgeMaze/MeshesV6/SM_HM_CampTerrain.uasset"
TERRAIN_FBX = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/"
    r"WarmupSideCorridors_20261230/SM_HM_CampTerrain_SideCorridorsTrimmed.fbx"
)
CATALOG_PATH = ROOT / "Content/ColdSteelData/hedgemaze_catalog.json"

PROD_DIR = Path(r"F:/FPSGAMEData/ArtProduction/HedgeMaze/20261230-WarmupSideCorridors")
BACKUP_DIR = PROD_DIR / "Before"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261230-WarmupSideCorridors")
BEFORE_IMG_DIR = REVIEW_DIR / "Before"
AFTER_IMG_DIR = REVIEW_DIR / "After"
RECEIPT_PATH = PROD_DIR / "upgrade_and_qa_receipt.json"

for _d in (PROD_DIR, BACKUP_DIR, REVIEW_DIR, BEFORE_IMG_DIR, AFTER_IMG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

TAG_CORRIDOR = "HM.WarmupSideCorridor"
FOLDER_CORRIDOR = "HedgeMaze/WarmupSideCorridors"

# Exact geometric constants (all cm, aligned flush with HM_Warmup walls & floor!)
FLOOR_Z = 4.0          # matches HM_V6_FlagstonePaving top surface & HM_T1_VistaParapet Z=3.9
CORE_Z = -12.1         # matches HM_T1_Wall_* core Z=-12.1
CAP_Z = 947.9          # matches HM_V7_Clad_* SM_HM_A46_Cap Z=947.9
WALL_TOP_Z = 948.0     # continuous roofline flush with HM_Warmup!
BODY_BOT_Z = -42.0     # matches HM46_FixedHedges Body bottom Z=-42.0
BODY_SCALE_Z = (WALL_TOP_Z - BODY_BOT_Z) / 960.0

X_SOUTH_FACE = 2850.0  # South inner wall plane (foliage face at 2865.7, flush with pilaster 2865)
X_NORTH_FACE = 3310.0  # North inner wall plane (foliage face at 3294.3, flush with pilaster 3295)
Y_GRILLE = 650.0       # Grille plane (parapet at +-654)
Y_MAIN_OUTER = 800.0   # Outer structural plane of HM_T1_Wall_* (core stops at +-797)
Y_BEND_IN = 2110.0     # Inner wall plane of 90-deg bend (+X turn opens here)
Y_BEND_OUT = 2570.0    # Far outer wall plane (19.2 m from grille = 6 x 320 cm!)
X_END_FACE = 4270.0    # Sealed end-wall of turned +X leg (9.6 m = 3 x 320 cm past corner!)

# Ivy dimensions from HedgeMazeGardenArt.h (FVineRuns::Hang)
IVY_WIDTHS = [164, 132, 181, 149, 336, 357, 304, 371, 208, 255, 236, 204, 72, 80, 84, 70]
IVY_DROPS = [493, 382, 538, 429, 179, 213, 159, 232, 315, 362, 294, 334, 136, 169, 192, 125]

RETIRE_ACTORS = {
    "HM_T1_VistaBack_W",
    "HM_T1_VistaBack_E",
    "HM_T1_VistaCheek_WS",
    "HM_T1_VistaCheek_WN",
    "HM_T1_VistaCheek_ES",
    "HM_T1_VistaCheek_EN",
    "HM_V7_Clad_499",
    "HM_V7_Clad_500",
    "HM_V7_Clad_517",
    "HM_V7_Clad_534",
    "HM_V7_Clad_625",
    "HM_V7_Clad_626",
    "HM_V7_Clad_643",
    "HM_V7_Clad_660",
}

PRESERVE_REQUIRED = (
    "HM_T1_ArchedGrille_W",
    "HM_T1_ArchedGrille_E",
    "HM_T1_VistaParapet_W",
    "HM_T1_VistaParapet_E",
    "HM_T1_Collider_West",
    "HM_T1_Collider_East",
    "HM_T1_VistaLintel_W",
    "HM_T1_VistaLintel_E",
)

lib = u.EditorAssetLibrary
sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
subobj = u.get_engine_subsystem(u.SubobjectDataSubsystem)
subobj_lib = u.SubobjectDataBlueprintFunctionLibrary


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Failed to load UE asset: {path}")
    return obj


def finish_compiling(world=None):
    try:
        if hasattr(u, "AssetCompilingManager"):
            acm = u.AssetCompilingManager
            mgr = acm.get() if hasattr(acm, "get") else acm.get_asset_compiling_manager()
            mgr.finish_all_compilation()
    except Exception:
        pass
    if world is not None:
        try:
            u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        except Exception:
            pass


def add_subobject_comp(owner: u.Actor, cls):
    parent = subobj.k2_gather_subobject_data_for_instance(owner)[0]
    handle, msg = subobj.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = subobj_lib.get_associated_object(subobj_lib.get_data(handle))
    if not obj:
        raise RuntimeError(f"Failed adding subobject {cls}: {msg}")
    return obj


def backup_once() -> dict:
    info = {}
    for key, src in (("map", MAP_DISK), ("terrain", TERRAIN_DISK)):
        dst = BACKUP_DIR / src.name
        existed = dst.exists()
        if not existed:
            shutil.copy2(src, dst)
        info[key] = {
            "src": str(src),
            "backup": str(dst),
            "reused_existing_backup": existed,
            "backup_sha256": sha256_file(dst),
            "pre_edit_sha256": sha256_file(src),
        }
    return info


def setup_d3d12_render_env(world):
    for cmd in (
        "r.Nanite 1",
        "r.Shadow.Virtual.Enable 0",
        "r.AntiAliasingMethod 1",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ForceLOD 0",
        "r.Fog 1",
        "r.VolumetricFog 1",
        "r.VolumetricFog.GridPixelSize 8",
        "r.VolumetricFog.GridSizeZ 128",
        "Editor.AsyncAssetCompilationFinishAll",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)


def sync_fog_transient(world) -> dict:
    """Temporarily match runtime HedgeMaze ExponentialHeightFog for D3D12 shots and return backup values."""
    saved = {}
    for a in actors_sub.get_all_level_actors():
        if a.get_class().get_name() == "ExponentialHeightFog":
            fc = a.get_component_by_class(u.ExponentialHeightFogComponent)
            if fc:
                def _get(prop, default=None):
                    try:
                        return fc.get_editor_property(prop)
                    except Exception:
                        return default
                saved = {
                    "comp": fc,
                    "density": float(_get("fog_density", 0.02)),
                    "falloff": float(_get("fog_height_falloff", 0.2)),
                    "start_dist": float(_get("start_distance", 0.0)),
                    "max_op": float(_get("fog_max_opacity", 1.0)),
                    "inscatter": _get("fog_inscattering_luminance", u.LinearColor(0.032, 0.049, 0.068, 1.0)),
                    "vol": bool(_get("enable_volumetric_fog", True)),
                    "vol_dist": float(_get("volumetric_fog_distance", 6000.0)),
                    "vol_ext": float(_get("volumetric_fog_extinction_scale", 1.0)),
                    "vol_scat": float(_get("volumetric_fog_scattering_distribution", 0.2)),
                }
                fc.set_fog_density(0.026)
                fc.set_fog_height_falloff(0.30)
                fc.set_start_distance(120.0)
                fc.set_fog_max_opacity(0.80)
                fc.set_fog_inscattering_color(u.LinearColor(0.032, 0.049, 0.068, 1.0))
                fc.set_volumetric_fog(True)
                fc.set_volumetric_fog_distance(7500.0)
                fc.set_volumetric_fog_extinction_scale(1.48)
                fc.set_volumetric_fog_scattering_distribution(0.49)
                try:
                    fc.set_editor_property("volumetric_fog_start_distance", 100.0)
                except Exception:
                    pass
                break
    return saved


def restore_fog(saved: dict):
    fc = saved.get("comp")
    if fc and u.SystemLibrary.is_valid(fc):
        fc.set_fog_density(saved["density"])
        fc.set_fog_height_falloff(saved["falloff"])
        fc.set_start_distance(saved["start_dist"])
        fc.set_fog_max_opacity(saved["max_op"])
        fc.set_fog_inscattering_color(saved["inscatter"])
        fc.set_volumetric_fog(saved["vol"])
        fc.set_volumetric_fog_distance(saved["vol_dist"])
        fc.set_volumetric_fog_extinction_scale(saved["vol_ext"])
        fc.set_volumetric_fog_scattering_distribution(saved["vol_scat"])


def capture_views(world, gen, out_dir: Path, cameras: list[tuple[str, tuple, tuple, float]]) -> list[dict]:
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actors_sub.spawn_actor_from_class(
        u.SceneCapture2D, u.Vector(2500.0, 0.0, 170.0), u.Rotator(), transient=True
    )
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.texture_target = rt
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)
    cap.set_editor_property("post_process_blend_weight", 0.0)

    sfs = []
    for fn in (
        "Fog",
        "VolumetricFog",
        "EyeAdaptation",
        "PostProcessing",
        "Bloom",
        "Tonemapper",
        "Lighting",
        "DynamicShadows",
        "GlobalIllumination",
    ):
        try:
            sfs.append(u.EngineShowFlagsSetting(show_flag_name=fn, enabled=True))
        except Exception:
            pass
    if sfs:
        cap.set_editor_property("show_flag_settings", sfs)

    out = []
    try:
        finish_compiling(world)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for cname, eye, tgt, fov in cameras:
            e = u.Vector(*eye)
            t = u.Vector(*tgt)
            if gen is not None and hasattr(gen, "debug_sync_client_atmosphere_for_view"):
                try:
                    gen.debug_sync_client_atmosphere_for_view(e)
                except Exception:
                    pass
            rot = u.MathLibrary.find_look_at_rotation(e, t)
            cap_actor.set_actor_location_and_rotation(e, rot, False, True)
            cap.fov_angle = float(fov)
            u.AutomationLibrary.finish_loading_before_screenshot()
            for _ in range(18):
                cap.capture_scene()
                time.sleep(0.025)
            fname = f"{cname}.png"
            u.RenderingLibrary.export_render_target(world, rt, str(out_dir), fname)
            fp = out_dir / fname
            out.append({
                "name": cname,
                "eye": list(eye),
                "target": list(tgt),
                "fov": fov,
                "file": str(fp),
                "exists": fp.exists(),
                "bytes": fp.stat().st_size if fp.exists() else 0,
            })
            print(f"[QA-SHOT] {cname:28s} ok={fp.exists()} bytes={out[-1]['bytes']}", flush=True)
    finally:
        if cap_actor and u.SystemLibrary.is_valid(cap_actor):
            actors_sub.destroy_actor(cap_actor)
    return out


def reimport_trimmed_terrain() -> dict:
    if not TERRAIN_FBX.exists():
        raise FileNotFoundError(f"Missing trimmed terrain FBX: {TERRAIN_FBX}")

    old_sm = must_load(TERRAIN_PKG)
    old_mat = old_sm.get_material(0)
    old_mat_path = old_mat.get_path_name() if old_mat else ""

    task = u.AssetImportTask()
    task.filename = str(TERRAIN_FBX)
    task.destination_path = "/Game/Dungeons/HedgeMaze/MeshesV6"
    task.destination_name = "SM_HM_CampTerrain"
    task.replace_existing = True
    task.automated = True
    task.save = False
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    task.options = opts
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    sm = must_load(TERRAIN_PKG)
    if old_mat is not None:
        sm.set_material(0, old_mat)

    # Preserve Category C (Non-Nanite + 3 LODs 100/45/18 + CTF_UseComplexAsSimple)
    ns = sm.get_editor_property("nanite_settings")
    if ns is not None and bool(ns.enabled):
        ns.enabled = False
        if hasattr(sm_sub, "set_nanite_settings"):
            sm_sub.set_nanite_settings(sm, ns, apply_changes=True)
        else:
            sm.set_editor_property("nanite_settings", ns)

    body = sm.get_editor_property("body_setup")
    if body is not None:
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    red_opts = u.StaticMeshReductionOptions()
    red_opts.auto_compute_lod_screen_size = False
    rsettings = []
    for pct, ss in ((1.00, 1.00), (0.45, 0.38), (0.18, 0.14)):
        rs = u.StaticMeshReductionSettings()
        rs.percent_triangles = float(pct)
        rs.screen_size = float(ss)
        rsettings.append(rs)
    red_opts.reduction_settings = rsettings
    sm_sub.set_lods(sm, red_opts)

    sm.modify()
    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {TERRAIN_PKG}")

    lods = []
    for i in range(int(sm_sub.get_lod_count(sm))):
        try:
            lods.append(int(sm.get_num_triangles(i)))
        except Exception:
            lods.append(int(sm_sub.get_number_tris(sm, i)))
    info = {
        "asset": TERRAIN_PKG,
        "fbx": str(TERRAIN_FBX),
        "material": old_mat_path,
        "nanite": bool(sm.get_editor_property("nanite_settings").enabled),
        "lods": lods,
        "sha256": sha256_file(TERRAIN_DISK),
    }
    print(f"[TERRAIN-REIMPORT] {info}", flush=True)
    return info


def retire_cramped_alcoves_and_clean_hisims(by_label: dict) -> dict:
    retired_actors = []
    for lbl in sorted(RETIRE_ACTORS):
        a = by_label.get(lbl)
        if not a:
            continue
        a.modify()
        for c in a.get_components_by_class(u.StaticMeshComponent):
            c.modify()
            c.set_visibility(False, False)
            c.set_hidden_in_game(True, False)
            c.set_cast_shadow(False)
            c.set_collision_profile_name("NoCollision")
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.set_editor_property("can_ever_affect_navigation", False)
            c.set_editor_property("generate_overlap_events", False)
        retired_actors.append(lbl)

    # Remove overlapping foliage/cladding/climber/ivy HISM instances across ALL fixed level actors
    # (HM46_FixedHedges, HM42_Canopy, HM22_* wall layers, etc.) belonging strictly to the retired
    # VistaBack (|Y| > 830) and VistaCheek (|Y| > 655 & normal along +-X) inside X in [2720..3440],
    # PLUS any floor/wall climbers/banks/skirts seated on the old VistaBack plane (660 < |Y| < 1120).
    # Preserves 100% of HM_T1_Wall_* and HM_T1_VistaLintel_*!
    foliage_prefixes = ("SM_HM_A49_", "SM_HM_A53_", "SM_HM_A46_", "SM_HM_A51_", "SM_HM_A22_", "SM_HM_A20_")
    climber_tokens = ("Climber", "Crest", "Cascade", "Shelf", "Bank", "Skirt", "Windfall", "Drift")
    removed_hism = defaultdict(int)
    for host_lbl, host in by_label.items():
        if not host or isinstance(host, u.HedgeMazeDungeonGenerator):
            continue
        if host_lbl.startswith("HM_WarmupSide_") or TAG_CORRIDOR in [str(t) for t in host.tags]:
            continue
        host_modified = False
        for c in host.get_components_by_class(u.InstancedStaticMeshComponent):
            if not c.static_mesh:
                continue
            mname = c.static_mesh.get_name()
            if not mname.startswith(foliage_prefixes):
                continue
            is_climber_family = any(tok in mname for tok in climber_tokens)
            to_remove = []
            cnt = c.get_instance_count()
            for i in range(cnt):
                t = c.get_instance_transform(i, True)
                p = t.translation
                if not (2720.0 <= p.x <= 3440.0):
                    continue
                ay = abs(p.y)
                yaw_rad = math.radians(t.rotation.rotator().yaw)
                is_back = ay > 830.0
                is_cheek = (ay > 655.0) and (abs(math.cos(yaw_rad)) > 0.85)
                is_alcove_climber = is_climber_family and (660.0 < ay < 1120.0) and (2760.0 <= p.x <= 3400.0)
                if is_back or is_cheek or is_alcove_climber:
                    to_remove.append(i)
            if to_remove:
                if not host_modified:
                    host.modify()
                    host_modified = True
                c.modify()
                for idx in reversed(to_remove):
                    if not c.remove_instance(idx):
                        raise RuntimeError(f"Failed removing instance {idx} from {host_lbl}/{mname}")
                removed_hism[f"{host_lbl}:{mname}"] += len(to_remove)
        # Also hide any standalone StaticMeshComponent climber/ivy actors stranded on old VistaBack
        if not host.get_components_by_class(u.InstancedStaticMeshComponent):
            loc = host.get_actor_location()
            if (2760.0 <= loc.x <= 3400.0) and (665.0 < abs(loc.y) < 1120.0):
                for c in host.get_components_by_class(u.StaticMeshComponent):
                    if c.static_mesh and any(tok in c.static_mesh.get_name() for tok in climber_tokens + ("Ivy", "Root", "Vine")):
                        host.modify()
                        c.modify()
                        c.set_visibility(False, False)
                        c.set_hidden_in_game(True, False)
                        c.set_cast_shadow(False)
                        removed_hism[f"Standalone:{host_lbl}"] += 1

    return {
        "retired_actors": retired_actors,
        "removed_hism_instances": dict(removed_hism),
        "removed_hism_total": sum(removed_hism.values()),
    }


def destroy_previous_side_corridors() -> int:
    destroyed = 0
    for a in list(actors_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        tags = [str(t) for t in a.tags]
        if TAG_CORRIDOR in tags or lbl.startswith("HM_WarmupSide_"):
            actors_sub.destroy_actor(a)
            destroyed += 1
    return destroyed


def add_wall_strip(
    pools: dict[str, list],
    vines_records: list[dict],
    rng_seed: str,
    p0: tuple[float, float],
    p1: tuple[float, float],
    nx: float,
    ny: float,
    *,
    is_visible_inner: bool,
    add_core: bool = True,
    add_cap: bool = True,
    core_skip_start: float = 0.0,
    pilaster_stations: list[float] | None = None,
    add_curb: bool = False,
):
    """Build a continuous monolithic 9.6 m wall strip along segment p0 -> p1 with inward wall normal (nx, ny).

    Local +X points along (nx, ny) INTO the solid wall; foliage faces (-nx, -ny) INTO the corridor.
    """
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 1.0:
        return
    ux, uy = dx / length, dy / length
    yaw = math.degrees(math.atan2(ny, nx))
    rng = random.Random(rng_seed)

    # Split into clean ~230..320 cm bays so Body/Spray proportions stay crisp (never stretched > 1.03x!)
    n_bays = max(1, int(math.ceil(length / 320.0)))
    bay_w = length / n_bays
    pil_set = pilaster_stations or []

    # 1) Structural wall cores & roof caps
    if add_core or add_cap:
        c_start = core_skip_start
        c_len = length - c_start
        if c_len > 1.0:
            nc = max(1, int(math.ceil(c_len / 320.0)))
            cw = c_len / nc
            for k in range(nc):
                s_mid = c_start + (k + 0.5) * cw
                fx = p0[0] + ux * s_mid
                fy = p0[1] + uy * s_mid
                cx = fx + nx * 80.0
                cy = fy + ny * 80.0
                sy = cw / 320.0
                if add_core:
                    pools["wall_core_320x960"].append(
                        u.Transform(
                            location=u.Vector(cx, cy, CORE_Z),
                            rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                            scale=u.Vector(1.0, sy, 1.0),
                        )
                    )
                if add_cap:
                    pools["wall_top_320"].append(
                        u.Transform(
                            location=u.Vector(cx, cy, CAP_Z),
                            rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                            scale=u.Vector(1.0, sy, 1.0),
                        )
                    )

    # 2) Living PlanA49/A53 hedge faces (Body + Spray + Crown)
    last_style = -1
    for k in range(n_bays):
        s_lo = k * bay_w
        s_hi = (k + 1) * bay_w
        s_mid = 0.5 * (s_lo + s_hi)
        fx = p0[0] + ux * s_mid
        fy = p0[1] + uy * s_mid

        # Alternate styles cleanly just like HM46_FixedHedges / FWallCover
        styles = [6, 7] if bay_w < 185.0 else list(range(6))
        style = rng.choice([s for s in styles if s != last_style])
        last_style = style
        nom_w = 112.0 if style >= 6 else 320.0
        sy_body = bay_w / nom_w

        pools[f"wall49_body_{style}"].append(
            u.Transform(
                location=u.Vector(fx, fy, BODY_BOT_Z),
                rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                scale=u.Vector(1.0, sy_body, BODY_SCALE_Z),
            )
        )

        if is_visible_inner:
            # Check if a pilaster occupies part of this bay
            near_pil = [ps for ps in pil_set if (s_lo - 40.0) <= ps <= (s_hi + 40.0)]
            if not near_pil:
                pools[f"wall49_leaf_{style}"].append(
                    u.Transform(
                        location=u.Vector(fx, fy, 0.0),
                        rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                        scale=u.Vector(1.0, sy_body, WALL_TOP_Z / 960.0),
                    )
                )
            else:
                # Split sprays cleanly outside pilaster +-62 cm keepout
                ps = near_pil[0]
                for sub_lo, sub_hi in ((s_lo, ps - 62.0), (ps + 62.0, s_hi)):
                    sw = sub_hi - sub_lo
                    if sw > 45.0:
                        smid = 0.5 * (sub_lo + sub_hi)
                        st_sub = 6 + (k & 1)
                        pools[f"wall49_leaf_{st_sub}"].append(
                            u.Transform(
                                location=u.Vector(p0[0] + ux * smid, p0[1] + uy * smid, 0.0),
                                rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                                scale=u.Vector(1.0, sw / 112.0, WALL_TOP_Z / 960.0),
                            )
                        )

            # Top crown twigs
            cr_idx = rng.randrange(2)
            pools[f"wall_crown46_{cr_idx}"].append(
                u.Transform(
                    location=u.Vector(fx, fy, WALL_TOP_Z),
                    rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                    scale=u.Vector(1.0, bay_w / 320.0, rng.uniform(0.85, 1.08)),
                )
            )

    # 3) Continuous granite curbs along corridor base (cleanly split around pilasters)
    if is_visible_inner and add_curb:
        cuts = sorted([ps for ps in pil_set if 0.0 <= ps <= length])
        spans = []
        cur = 0.0
        for ps in cuts:
            if ps - 52.0 > cur + 15.0:
                spans.append((cur, ps - 52.0))
            cur = max(cur, ps + 52.0)
        if length > cur + 15.0:
            spans.append((cur, length))
        for a, b in spans:
            sl = b - a
            nc = max(1, int(math.ceil(sl / 320.0)))
            cw = sl / nc
            for j in range(nc):
                sm = a + (j + 0.5) * cw
                kx = p0[0] + ux * sm - nx * 15.7
                ky = p0[1] + uy * sm - ny * 15.7
                pools["curb_320"].append(
                    u.Transform(
                        location=u.Vector(kx, ky, FLOOR_Z),
                        rotation=u.Rotator(pitch=0.0, yaw=(yaw + 180.0) % 360.0, roll=0.0),
                        scale=u.Vector(1.0, cw / 320.0, 1.0),
                    )
                )

    # 4) Hanging PlanA53 Ivy drapes (strictly avoiding pilasters & upper grille reveal)
    if is_visible_inner and length >= 260.0:
        # Along-wall tangent of local +Y when yaw = atan2(ny, nx) is (-ny, nx)
        ty_x, ty_y = -ny, nx
        dot_u_t = ux * ty_x + uy * ty_y
        cursor = rng.uniform(180.0, 290.0)
        prev_st = -1
        while cursor < length - 140.0:
            # Skip near pilasters
            if any(abs(cursor - ps) < 115.0 for ps in pil_set):
                cursor += 170.0
                continue
            fam = rng.choice([0, 1, 2, 2, 3])
            st = 4 * fam + rng.randrange(4)
            if st == prev_st:
                st = 4 * fam + ((st + 1) % 4)
            prev_st = st
            w = min(length - 80.0, IVY_WIDTHS[st] * rng.uniform(0.86, 1.08))
            h = min(560.0, IVY_DROPS[st] * rng.uniform(0.78, 1.10))
            sink = rng.uniform(6.0, 88.0)
            px = p0[0] + ux * cursor + nx * rng.uniform(-2.2, 1.0)
            py = p0[1] + uy * cursor + ny * rng.uniform(-2.2, 1.0)
            pz = WALL_TOP_Z - sink
            tr = u.Transform(
                location=u.Vector(px, py, pz),
                rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                scale=u.Vector(1.0, w / IVY_WIDTHS[st], h / IVY_DROPS[st]),
            )
            pools[f"ivy50_{st}"].append(tr)
            vines_records.append({
                "nx": nx,
                "ny": ny,
                "plane_d": px * nx + py * ny,
                "along": px * ty_x + py * ty_y,
                "top": pz,
                "width": w,
                "drop": h,
                "style": st,
            })
            cursor += rng.uniform(240.0, 390.0)


def build_side_corridors(catalog: dict, by_label: dict) -> dict:
    meshes_cfg = catalog["meshes"]
    mats_cfg = catalog["materials"]

    pools: dict[str, list[u.Transform]] = defaultdict(list)
    vines_records: list[dict] = []
    spawned_lights = []

    for side_name, sgn in (("W", -1.0), ("E", +1.0)):
        # ------------------------------------------------------------------
        # 1) CONTINUOUS NON-OVERLAPPING 320x320 v3.2 FLAGSTONE PAVING
        # ------------------------------------------------------------------
        # Straight leg: 2 cols (X=2920, 3240 covering [2760..3400]) x 6 rows (|Y|=810..2410 covering [650..2570])
        for x_col in (2920.0, 3240.0):
            for i_row in range(6):
                y_row = sgn * (Y_GRILLE + 160.0 + i_row * 320.0)
                pools["floor_flagstone_320"].append(
                    u.Transform(
                        location=u.Vector(x_col, y_row, FLOOR_Z),
                        rotation=u.Rotator(pitch=0.0, yaw=0.0, roll=0.0),
                        scale=u.Vector(1.0, 1.0, 1.0),
                    )
                )
        # Turned +X leg: 3 cols (X=3560, 3880, 4200 covering [3400..4360]) x 2 rows (|Y|=2090, 2410 covering [1930..2570])
        for x_col in (3560.0, 3880.0, 4200.0):
            for y_row_abs in (2090.0, 2410.0):
                pools["floor_flagstone_320"].append(
                    u.Transform(
                        location=u.Vector(x_col, sgn * y_row_abs, FLOOR_Z),
                        rotation=u.Rotator(pitch=0.0, yaw=0.0, roll=0.0),
                        scale=u.Vector(1.0, 1.0, 1.0),
                    )
                )

        # ------------------------------------------------------------------
        # 2) MONOLITHIC 9.6 m HEDGE WALLS + LIVING CLADDING + TOP CAPS
        # ------------------------------------------------------------------
        # Pilaster stations along straight walls measured from |Y|=650:
        #   |Y|=1290 -> s = 640 cm (6.4 m behind grille)
        #   |Y|=1930 -> s = 1280 cm (12.8 m behind grille, framing bend mouth)
        straight_pils = [640.0, 1280.0]

        # Wall 1: South wall of straight leg (Face X=2850, N=(-1,0), |Y| in [650..2570])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W1_In",
            (X_SOUTH_FACE, sgn * Y_GRILLE), (X_SOUTH_FACE, sgn * Y_BEND_OUT),
            -1.0, 0.0,
            is_visible_inner=True, add_core=True, add_cap=True,
            core_skip_start=(Y_MAIN_OUTER - Y_GRILLE),
            pilaster_stations=straight_pils, add_curb=True,
        )
        # Exterior back face of Wall 1 (X=2690, N=(+1,0), |Y| in [800..2570])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W1_Out",
            (X_SOUTH_FACE - 160.0, sgn * Y_MAIN_OUTER), (X_SOUTH_FACE - 160.0, sgn * Y_BEND_OUT),
            +1.0, 0.0,
            is_visible_inner=False, add_core=False, add_cap=False,
        )

        # Wall 2: North wall of straight leg (Face X=3310, N=(+1,0), |Y| in [650..2110])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W2_In",
            (X_NORTH_FACE, sgn * Y_GRILLE), (X_NORTH_FACE, sgn * Y_BEND_IN),
            +1.0, 0.0,
            is_visible_inner=True, add_core=True, add_cap=True,
            core_skip_start=(Y_MAIN_OUTER - Y_GRILLE),
            pilaster_stations=straight_pils, add_curb=True,
        )
        # Exterior back face of Wall 2 (X=3470, N=(-1,0), |Y| in [800..1950])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W2_Out",
            (X_NORTH_FACE + 160.0, sgn * Y_MAIN_OUTER), (X_NORTH_FACE + 160.0, sgn * (Y_BEND_IN - 160.0)),
            -1.0, 0.0,
            is_visible_inner=False, add_core=False, add_cap=False,
        )

        # Wall 3: Continuous far outer wall across straight end & +X bend (Face |Y|=2570, N=(0,sgn), X in [2850..4270])
        # Pilasters at X=3310 (s=460, opposite inner bend corner) and X=3850 (s=1000, mid turned leg)
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W3_In",
            (X_SOUTH_FACE, sgn * Y_BEND_OUT), (X_END_FACE, sgn * Y_BEND_OUT),
            0.0, sgn,
            is_visible_inner=True, add_core=True, add_cap=True,
            pilaster_stations=[460.0, 1000.0], add_curb=True,
        )
        # Exterior back face of Wall 3 (|Y|=2730, N=(0,-sgn), X in [2690..4430])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W3_Out",
            (X_SOUTH_FACE - 160.0, sgn * (Y_BEND_OUT + 160.0)), (X_END_FACE + 160.0, sgn * (Y_BEND_OUT + 160.0)),
            0.0, -sgn,
            is_visible_inner=False, add_core=False, add_cap=False,
        )

        # Wall 4: Inner wall of turned +X leg (Face |Y|=2110, N=(0,-sgn), X in [3310..4270])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W4_In",
            (X_NORTH_FACE, sgn * Y_BEND_IN), (X_END_FACE, sgn * Y_BEND_IN),
            0.0, -sgn,
            is_visible_inner=True, add_core=True, add_cap=True,
            pilaster_stations=[540.0], add_curb=True,
        )
        # Exterior back face of Wall 4 (|Y|=1950, N=(0,+sgn), X in [3470..4430])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W4_Out",
            (X_NORTH_FACE + 160.0, sgn * (Y_BEND_IN - 160.0)), (X_END_FACE + 160.0, sgn * (Y_BEND_IN - 160.0)),
            0.0, +sgn,
            is_visible_inner=False, add_core=False, add_cap=False,
        )

        # Wall 5: Sealed end wall of turned +X leg (Face X=4270, N=(+1,0), |Y| in [2110..2570])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W5_In",
            (X_END_FACE, sgn * Y_BEND_IN), (X_END_FACE, sgn * Y_BEND_OUT),
            +1.0, 0.0,
            is_visible_inner=True, add_core=True, add_cap=True,
            add_curb=True,
        )
        # Exterior back face of Wall 5 (X=4430, N=(-1,0), |Y| in [1950..2730])
        add_wall_strip(
            pools, vines_records, f"HM_SC_{side_name}_W5_Out",
            (X_END_FACE + 160.0, sgn * (Y_BEND_IN - 160.0)), (X_END_FACE + 160.0, sgn * (Y_BEND_OUT + 160.0)),
            -1.0, 0.0,
            is_visible_inner=False, add_core=False, add_cap=False,
        )

        # ------------------------------------------------------------------
        # 3) WATERTIGHT 90-DEGREE CORNERS + ROUNDED CONVEX BEND WRAP
        # ------------------------------------------------------------------
        corners = [
            # (cx, cy, is_convex_bend)
            (X_SOUTH_FACE - 80.0, sgn * (Y_BEND_OUT + 80.0), False),  # Far-South outer corner
            (X_NORTH_FACE + 80.0, sgn * (Y_BEND_IN - 80.0),  True),   # Inner convex 90-deg bend corner!
            (X_END_FACE + 80.0,   sgn * (Y_BEND_OUT + 80.0), False),  # End-Outer corner
            (X_END_FACE + 80.0,   sgn * (Y_BEND_IN - 80.0),  False),  # End-Inner corner
        ]
        for cx, cy, is_convex in corners:
            c_scl = u.Vector(0.90, 0.90, 1.0) if is_convex else u.Vector(1.0, 1.0, 1.0)
            pools["corner_core_160x960"].append(
                u.Transform(location=u.Vector(cx, cy, CORE_Z), rotation=u.Rotator(), scale=c_scl)
            )
            pools["wall_top_320"].append(
                u.Transform(location=u.Vector(cx, cy, CAP_Z), rotation=u.Rotator(), scale=u.Vector(1.0, 0.50, 1.0))
            )

        # Rounded convex foliage wrap right on the 90-deg bend corner vertex (3310, sgn*2110)
        # Verified vector math: Right (sgn=+1) -> Yaw=0; Left (sgn=-1) -> Yaw=+90
        outside_yaw = 0.0 if sgn > 0 else 90.0
        pools["wall_outside46"].append(
            u.Transform(
                location=u.Vector(X_NORTH_FACE, sgn * Y_BEND_IN, CORE_Z),
                rotation=u.Rotator(pitch=0.0, yaw=outside_yaw, roll=0.0),
                scale=u.Vector(1.0, 1.0, (WALL_TOP_Z - CORE_Z) / 960.0),
            )
        )

        # ------------------------------------------------------------------
        # 4) ARCHITECTURAL RHYTHM: PILASTERS, VINE ARCHWAY, SCONCES & LEAVES
        # ------------------------------------------------------------------
        pilaster_specs = [
            # (x, y, nx, ny, has_sconce_lit, has_sconce_dead)
            (X_SOUTH_FACE, sgn * 1290.0, -1.0, 0.0, False, True),
            (X_NORTH_FACE, sgn * 1290.0, +1.0, 0.0, True,  False),  # Warm sconce #1 (North, 6.4m)
            (X_SOUTH_FACE, sgn * 1930.0, -1.0, 0.0, True,  False),  # Warm sconce #2 (South, 12.8m, alternating)
            (X_NORTH_FACE, sgn * 1930.0, +1.0, 0.0, False, False),  # Clean frame into bend!
            (3310.0,       sgn * Y_BEND_OUT, 0.0, sgn, True,  False),  # Warm sconce #3 (Far bend wall!)
            (3850.0,       sgn * Y_BEND_OUT, 0.0, sgn, True,  False),  # Warm sconce #4 (Turned +X leg!)
            (3850.0,       sgn * Y_BEND_IN,  0.0, -sgn, False, True),
        ]
        for px, py, nx, ny, lit_sconce, dead_sconce in pilaster_specs:
            pyaw = math.degrees(math.atan2(ny, nx))
            p_loc = u.Vector(px + nx * 2.0, py + ny * 2.0, FLOOR_Z - 1.5)
            pools["pilaster_960"].append(
                u.Transform(location=p_loc, rotation=u.Rotator(pitch=0.0, yaw=pyaw, roll=0.0), scale=u.Vector(1.0, 1.0, 0.99))
            )
            if lit_sconce or dead_sconce:
                b_loc = u.Vector(p_loc.x - nx * 40.0, p_loc.y - ny * 40.0, p_loc.z + 275.0)
                l_loc = u.Vector(b_loc.x - nx * 40.0, b_loc.y - ny * 40.0, b_loc.z - 27.5)
                pools["lantern_bracket"].append(
                    u.Transform(location=b_loc, rotation=u.Rotator(pitch=0.0, yaw=pyaw, roll=0.0), scale=u.Vector(1.0, 1.0, 1.0))
                )
                l_key = "lantern_lit" if lit_sconce else "lantern_dead"
                pools[l_key].append(
                    u.Transform(location=l_loc, rotation=u.Rotator(pitch=0.0, yaw=pyaw, roll=0.0), scale=u.Vector(0.80, 0.80, 0.80))
                )

        # Mid-corridor Botanical Woven Vine Archway at |Y|=1610 framing the receding vista!
        arch_yaw = sgn * 90.0
        arch_tf = u.Transform(
            location=u.Vector(3080.0, sgn * 1610.0, FLOOR_Z),
            rotation=u.Rotator(pitch=0.0, yaw=arch_yaw, roll=0.0),
            scale=u.Vector(0.90, 0.90, 0.96),
        )
        pools["vine_arch"].append(arch_tf)
        pools["vine_arch_ivy"].append(arch_tf)

        # Restrained autumn leaf drift along curbs + mossy rubble accents in far corner
        lrng = random.Random(f"HM_SC_Litter_{side_name}")
        for ly_abs in (860.0, 1140.0, 1490.0, 1810.0, 2260.0, 2490.0):
            # Alternate South / North curb edges
            for lx, lyaw in ((X_SOUTH_FACE + 42.0, 0.0), (X_NORTH_FACE - 42.0, 180.0)):
                if ly_abs > 2060.0 and lx > 3100.0:
                    continue
                if lrng.random() < 0.72:
                    ek = f"leaf_edge{lrng.randrange(4)}"
                    pools[ek].append(
                        u.Transform(
                            location=u.Vector(lx, sgn * ly_abs, FLOOR_Z + 0.6),
                            rotation=u.Rotator(pitch=0.0, yaw=lyaw + lrng.uniform(-10.0, 10.0), roll=0.0),
                            scale=u.Vector(lrng.uniform(0.88, 1.08), lrng.uniform(0.88, 1.12), 1.0),
                        )
                    )
        # Leaf drift inside the bend along the far outer curb (|Y|=2525)
        for lx in (3020.0, 3440.0, 3720.0, 4080.0):
            ek = f"leaf_edge{lrng.randrange(4)}"
            pools[ek].append(
                u.Transform(
                    location=u.Vector(lx, sgn * (Y_BEND_OUT - 42.0), FLOOR_Z + 0.6),
                    rotation=u.Rotator(pitch=0.0, yaw=(-sgn * 90.0) + lrng.uniform(-10.0, 10.0), roll=0.0),
                    scale=u.Vector(lrng.uniform(0.90, 1.10), lrng.uniform(0.90, 1.12), 1.0),
                )
            )
        # Subtle mossy rubble tucked into far-south corner & bend edge
        for rx, ry, rs in (
            (2925.0, sgn * 2495.0, 0.58),
            (3255.0, sgn * 1020.0, 0.42),
            (3660.0, sgn * 2175.0, 0.52),
        ):
            pools["cav_rubble_a"].append(
                u.Transform(
                    location=u.Vector(rx, ry, FLOOR_Z - 2.0),
                    rotation=u.Rotator(pitch=0.0, yaw=lrng.uniform(0.0, 360.0), roll=0.0),
                    scale=u.Vector(rs, rs, rs * 0.85),
                )
            )

        # ------------------------------------------------------------------
        # 5) UNIFIED HEDGEMAZE DIM WARM-AMBER SCONCE LIGHTING (100% MATCH TO HM_T1_Light_VistaSconce_WS)
        # ------------------------------------------------------------------
        # Sample exact live properties directly from HM_T1_Light_VistaSconce_WS so color (sRGB FColor,
        # avoiding LinearColor->sRGB washout!), intensity, falloff, radius, IES_SconceWash & mobility match 1:1!
        ref_actor = by_label.get("HM_T1_Light_VistaSconce_WS")
        ref_lc = ref_actor.get_component_by_class(u.PointLightComponent) if ref_actor else None
        ies_sconce = lib.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash")
        if ref_lc:
            ref_color = ref_lc.get_editor_property("light_color")
            ref_intensity = float(ref_lc.get_editor_property("intensity"))
            ref_radius = float(ref_lc.get_editor_property("attenuation_radius"))
            ref_falloff = float(ref_lc.get_editor_property("light_falloff_exponent"))
            ref_src_r = float(ref_lc.get_editor_property("source_radius"))
            ref_soft_r = float(ref_lc.get_editor_property("soft_source_radius"))
            ref_spec = float(ref_lc.get_editor_property("specular_scale"))
            ref_inv_exp = float(ref_lc.get_editor_property("inverse_exposure_blend"))
            ref_ies = ref_lc.get_editor_property("ies_texture") or ies_sconce
            ref_use_temp = bool(ref_lc.get_editor_property("use_temperature"))
            ref_temp = float(ref_lc.get_editor_property("temperature"))
        else:
            ref_color = u.Color(r=255, g=148, b=61, a=255)
            ref_intensity = 4.6
            ref_radius = 760.0
            ref_falloff = 7.0
            ref_src_r = 22.0
            ref_soft_r = 38.0
            ref_spec = 0.24
            ref_inv_exp = 0.76
            ref_ies = ies_sconce
            ref_use_temp = False
            ref_temp = 6500.0

        def apply_unified_sconce_profile(actor_obj, loc_vec: u.Vector, max_draw_cm: float = 4800.0):
            actor_obj.modify()
            # IES_SconceWash requires -90 deg pitch per ue5-lighting-workflow §3.5
            actor_obj.set_actor_location_and_rotation(
                loc_vec, u.Rotator(pitch=-90.0, yaw=0.0, roll=0.0), False, True
            )
            lc = actor_obj.get_component_by_class(u.PointLightComponent)
            lc.modify()
            lc.set_mobility(u.ComponentMobility.MOVABLE)
            lc.set_editor_property("use_inverse_squared_falloff", False)
            lc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            lc.set_editor_property("light_color", ref_color)
            lc.set_editor_property("use_temperature", ref_use_temp)
            lc.set_editor_property("temperature", ref_temp)
            lc.set_editor_property("intensity", ref_intensity)
            lc.set_editor_property("attenuation_radius", ref_radius)
            lc.set_editor_property("light_falloff_exponent", ref_falloff)
            lc.set_editor_property("source_radius", ref_src_r)
            lc.set_editor_property("soft_source_radius", ref_soft_r)
            lc.set_editor_property("specular_scale", ref_spec)
            lc.set_editor_property("inverse_exposure_blend", ref_inv_exp)
            lc.set_cast_shadows(False)
            lc.set_editor_property("cast_volumetric_shadow", False)
            lc.set_editor_property("volumetric_scattering_intensity", 0.0)
            lc.set_editor_property("max_draw_distance", max_draw_cm)
            lc.set_editor_property("max_distance_fade_range", 800.0)
            if ref_ies:
                lc.set_editor_property("ies_texture", ref_ies)
                lc.set_editor_property("use_ies_brightness", False)

        # Convert HM_T1_Light_VistaMist_{W,E} from legacy cyan into unified warm amber sconce #3 (at Far Bend lantern!)
        mist_lbl = f"HM_T1_Light_VistaMist_{side_name}"
        mist_a = by_label.get(mist_lbl)
        bend_wall_pos = u.Vector(3310.0, sgn * (Y_BEND_OUT - 96.0), 260.0)
        if mist_a:
            apply_unified_sconce_profile(mist_a, bend_wall_pos, 4800.0)
            spawned_lights.append({
                "label": mist_lbl,
                "action": "unified_to_maze_sconce",
                "loc": [round(bend_wall_pos.x, 1), round(bend_wall_pos.y, 1), round(bend_wall_pos.z, 1)],
                "color_srgb": [int(ref_color.r), int(ref_color.g), int(ref_color.b)],
                "intensity": ref_intensity,
                "radius": ref_radius,
                "k": ref_falloff,
                "ies": ref_ies.get_name() if ref_ies else "",
                "cast_shadows": False,
            })

        # Spawn 3 unified warm-amber sconces per corridor matching the remaining 3 physical lit lanterns:
        #   #1 Mid-North (|Y|=1290, X=3310-96=3214)
        #   #2 Far-South (|Y|=1930, X=2850+96=2946, alternating side!)
        #   #4 Turned-Leg (X=3850, |Y|=2570-96=2474, spilling warm glow around the 90-deg corner!)
        sconce_positions = [
            (f"HM_WarmupSide_Light_{side_name}_Mid",  u.Vector(X_NORTH_FACE - 96.0, sgn * 1290.0, 260.0)),
            (f"HM_WarmupSide_Light_{side_name}_Far",  u.Vector(X_SOUTH_FACE + 96.0, sgn * 1930.0, 260.0)),
            (f"HM_WarmupSide_Light_{side_name}_Bend", u.Vector(3850.0, sgn * (Y_BEND_OUT - 96.0), 260.0)),
        ]
        for l_lbl, l_pos in sconce_positions:
            la = actors_sub.spawn_actor_from_class(u.PointLight, l_pos, u.Rotator(pitch=-90.0, yaw=0.0, roll=0.0))
            la.set_actor_label(l_lbl)
            la.set_folder_path(FOLDER_CORRIDOR)
            la.tags = [TAG_CORRIDOR]
            apply_unified_sconce_profile(la, l_pos, 4800.0)
            spawned_lights.append({
                "label": l_lbl,
                "action": "spawned_unified_maze_sconce",
                "loc": [round(l_pos.x, 1), round(l_pos.y, 1), round(l_pos.z, 1)],
                "color_srgb": [int(ref_color.r), int(ref_color.g), int(ref_color.b)],
                "intensity": ref_intensity,
                "radius": ref_radius,
                "k": ref_falloff,
                "ies": ref_ies.get_name() if ref_ies else "",
                "inv_exp": ref_inv_exp,
                "cast_shadows": False,
            })

    # ------------------------------------------------------------------
    # 6) MATERIALIZE ALL HISM POOLS ON SINGLE CLEAN ACTOR HM_WarmupSide_Corridors
    # ------------------------------------------------------------------
    owner = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0))
    owner.set_actor_label("HM_WarmupSide_Corridors")
    owner.set_folder_path(FOLDER_CORRIDOR)
    owner.tags = [TAG_CORRIDOR]
    if not owner.root_component:
        add_subobject_comp(owner, u.SceneComponent)
    owner.root_component.set_mobility(u.ComponentMobility.STATIC)
    owner.modify()

    def pool_spec(key: str):
        """Return (mesh_path, mat_override_key_or_none, solid_collision, cast_shadow, cull_end)."""
        if key == "floor_flagstone_320":
            return meshes_cfg[key], None, True, False, 18000
        if key == "wall_core_320x960":
            return meshes_cfg[key], None, True, True, 22000
        if key == "corner_core_160x960":
            return meshes_cfg[key], None, True, True, 22000
        if key == "wall_top_320":
            return meshes_cfg[key], "wall_plane46", False, False, 16500
        if key == "wall_outside46":
            return meshes_cfg[key], "wall_plane46", False, False, 20700
        if key == "curb_320":
            return meshes_cfg[key], None, False, False, 11000
        if key == "pilaster_960":
            return meshes_cfg[key], None, False, True, 14000
        if key == "vine_arch":
            return meshes_cfg[key], None, False, True, 12000
        if key == "vine_arch_ivy":
            return meshes_cfg[key], None, False, False, 10500
        if key == "lantern_bracket":
            return meshes_cfg[key], None, False, False, 8500
        if key == "lantern_lit":
            return meshes_cfg["lantern_studio"], "lantern_lit", False, False, 8500
        if key == "lantern_dead":
            return meshes_cfg["lantern_studio"], "lantern_dead", False, False, 8500
        if key.startswith("wall49_body_"):
            return meshes_cfg[key], "wall51_receiver", False, False, 20700
        if key.startswith("wall49_leaf_"):
            return meshes_cfg[key], "wall_sprigs49", False, False, 8000
        if key.startswith("wall_crown46_"):
            return meshes_cfg[key], "wall_sprigs46", False, False, 11200
        if key.startswith("ivy50_"):
            idx = int(key.split("_")[1])
            return meshes_cfg[key], "ivy50_finish", False, False, (7800 if idx >= 12 else 9200)
        if key.startswith("leaf_edge"):
            return meshes_cfg[key], None, False, False, 3200
        if key == "cav_rubble_a":
            return meshes_cfg[key], "mossy_boulder", False, False, 7600
        raise KeyError(f"Unknown pool key: {key}")

    hism_counts = {}
    shaded_bodies = 0
    for key, xforms in sorted(pools.items()):
        if not xforms:
            continue
        mesh_path, mat_key, is_solid, cast_sh, cull_end = pool_spec(key)
        c = add_subobject_comp(owner, u.HierarchicalInstancedStaticMeshComponent)
        c.modify()
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(must_load(mesh_path))
        if mat_key is not None:
            c.set_material(0, must_load(mats_cfg[mat_key]))
        if is_solid:
            c.set_collision_profile_name("BlockAll")
            c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        else:
            c.set_collision_profile_name("NoCollision")
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_cast_shadow(cast_sh)
        c.set_editor_property("can_ever_affect_navigation", False)
        c.set_editor_property("generate_overlap_events", False)
        c.set_editor_property("visible_in_ray_tracing", False)
        c.set_editor_property("affect_distance_field_lighting", False)
        c.set_editor_property("receives_decals", False)
        c.set_cull_distances(0, int(cull_end))

        is_body = key.startswith("wall49_body_")
        if is_body:
            c.set_num_custom_data_floats(15)
        c.add_instances(xforms, False, True, False)

        # Project PlanA51 ivy contact shading onto Body instances (exact match to PlanA51/level.py!)
        if is_body and vines_records:
            col_idx = int(key.split("_")[-1])
            nom_w = 112.0 if col_idx >= 6 else 320.0
            for i in range(c.get_instance_count()):
                tr = c.get_instance_transform(i, True)
                yr = math.radians(tr.rotation.rotator().yaw)
                nx, ny = math.cos(yr), math.sin(yr)
                tx, ty = -ny, nx
                plane_d = tr.translation.x * nx + tr.translation.y * ny
                along = tr.translation.x * tx + tr.translation.y * ty
                w = tr.scale3d.y * nom_w
                h = tr.scale3d.z * 960.0
                top = tr.translation.z + h
                opts = []
                for v in vines_records:
                    if abs(nx - v["nx"]) > 0.01 or abs(ny - v["ny"]) > 0.01:
                        continue
                    if abs(v["plane_d"] - plane_d) > 4.0:
                        continue
                    ov_w = min(along + 0.5 * w, v["along"] + 0.5 * v["width"]) - max(along - 0.5 * w, v["along"] - 0.5 * v["width"])
                    ov_h = min(top, v["top"]) - max(top - h, v["top"] - v["drop"])
                    if ov_w <= 0.0 or ov_h <= 0.0:
                        continue
                    params = [
                        8.0 * w / v["width"],
                        0.5 + (along - v["along"] - (col_idx + 0.5) * w) / v["width"],
                        h / v["drop"],
                        (v["top"] - top) / v["drop"],
                        float(v["style"] + 1),
                    ]
                    opts.append((ov_w * ov_h, params))
                if opts:
                    shaded_bodies += 1
                    for slot, (_, params) in enumerate(sorted(opts, key=lambda x: -x[0])[:3]):
                        for pidx, val in enumerate(params):
                            c.set_custom_data_value(i, slot * 5 + pidx, float(val), False)

        hism_counts[key] = c.get_instance_count()

    return {
        "owner_label": "HM_WarmupSide_Corridors",
        "hism_counts": hism_counts,
        "total_instances": sum(hism_counts.values()),
        "shaded_body_instances": shaded_bodies,
        "lights": spawned_lights,
    }


def main():
    backup_info = backup_once()
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))

    world = u.EditorLoadingAndSavingUtils.load_map(MAP_PKG)
    if not world:
        raise RuntimeError(f"Failed to load {MAP_PKG}")

    setup_d3d12_render_env(world)
    finish_compiling(world)

    gen = None
    for a in actors_sub.get_all_level_actors():
        if a.get_class().get_name() == "HedgeMazeDungeonGenerator":
            gen = a
            break
    if not gen:
        raise RuntimeError("HedgeMazeDungeonGenerator not found")

    # 1) Capture matched BEFORE shots once (only if Before/ PNGs don't already exist)
    before_cams = [
        ("before_01_user_wide",    (2460.0,    0.0, 168.0), (3900.0,     0.0, 195.0), 98.0),
        ("before_02_left_grille",  (3080.0, -340.0, 168.0), (3080.0, -1450.0, 168.0), 78.0),
        ("before_03_right_grille", (3080.0,  340.0, 168.0), (3080.0,  1450.0, 168.0), 78.0),
    ]
    before_shots = []
    need_before = not all((BEFORE_IMG_DIR / f"{c[0]}.png").exists() for c in before_cams)
    if need_before:
        fog_saved = sync_fog_transient(world)
        try:
            gen.generate_with_seed(73109)
            before_shots = capture_views(world, gen, BEFORE_IMG_DIR, before_cams)
        finally:
            gen.clear_generated()
            restore_fog(fog_saved)
    else:
        for c in before_cams:
            fp = BEFORE_IMG_DIR / f"{c[0]}.png"
            before_shots.append({"name": c[0], "file": str(fp), "reused": True, "exists": fp.exists()})

    # 2) Re-import trimmed SM_HM_CampTerrain only if not already updated from Before backup
    if backup_info["terrain"]["pre_edit_sha256"] == backup_info["terrain"]["backup_sha256"]:
        terrain_info = reimport_trimmed_terrain()
    else:
        sm_cur = must_load(TERRAIN_PKG)
        terrain_info = {
            "asset": TERRAIN_PKG,
            "skipped_already_trimmed": True,
            "sha256": backup_info["terrain"]["pre_edit_sha256"],
            "nanite": bool(sm_cur.get_editor_property("nanite_settings").enabled),
        }

    # 3) Clean previous runs + retire cramped alcove walls/caps + prune overlapping HM46/HM42 instances
    prev_destroyed = destroy_previous_side_corridors()
    by_label = {a.get_actor_label(): a for a in actors_sub.get_all_level_actors()}
    retire_info = retire_cramped_alcoves_and_clean_hisims(by_label)

    # Verify locked grilles, parapets, lintels & colliders are 100% preserved!
    preserved_check = {}
    for req in PRESERVE_REQUIRED:
        a = by_label.get(req)
        if not a:
            raise RuntimeError(f"Required impassable/frame actor missing: {req}")
        c = a.get_component_by_class(u.StaticMeshComponent)
        preserved_check[req] = {
            "visible": bool(c.is_visible()) if c else None,
            "collision": str(c.get_collision_enabled()) if c else None,
        }

    # 4) Spawn new symmetrical bent side corridors & lighting
    build_info = build_side_corridors(catalog, by_label)

    # Ensure zero transient procedural actors exist before saving!
    gen.clear_generated()
    finish_compiling(world)

    if not u.EditorLoadingAndSavingUtils.save_map(world, MAP_PKG):
        raise RuntimeError(f"Failed to save map {MAP_PKG}")
    post_map_sha = sha256_file(MAP_DISK)
    print(f"[SAVED-MAP] {MAP_PKG} sha256={post_map_sha}", flush=True)

    # 5) Transient D3D12 AFTER multi-angle verification + 50-seed + map silhouette audit (NEVER saved!)
    fog_saved = sync_fog_transient(world)
    after_shots = []
    batch_audit = {}
    map_audit = {}
    try:
        if not gen.generate_with_seed(73109):
            raise RuntimeError("GenerateWithSeed(73109) failed post-upgrade")

        after_cams = [
            # 1. Exact user matched wide shot inside HM_Warmup looking +X (both grilles visible)
            ("after_01_user_wide",         (2460.0,     0.0, 168.0), (3900.0,     0.0, 195.0), 98.0),
            # 2. Player looking straight through Left (-Y) locked iron grille down long corridor into bend
            ("after_02_left_grille",       (3080.0,  -340.0, 168.0), (3080.0, -2550.0, 168.0), 78.0),
            # 3. Player looking straight through Right (+Y) locked iron grille down long corridor into bend
            ("after_03_right_grille",      (3080.0,   340.0, 168.0), (3080.0,  2550.0, 168.0), 78.0),
            # 4. Closer up to Left (-Y) iron bars looking diagonally into the +X 90-degree bend!
            ("after_04_left_grille_close", (2960.0,  -555.0, 168.0), (3260.0, -2380.0, 162.0), 76.0),
            # 5. Closer up to Right (+Y) iron bars looking diagonally into the +X 90-degree bend!
            ("after_05_right_grille_close",(2960.0,   555.0, 168.0), (3260.0,  2380.0, 162.0), 76.0),
            # 6. Inside Left (-Y) corridor looking down into the 90-deg corner & turned +X leg
            ("after_06_left_inside_bend",  (3080.0, -1420.0, 175.0), (3420.0, -2380.0, 165.0), 82.0),
            # 7. Inside Right (+Y) turned +X leg looking at bend & sealed end wall (watertight check)
            ("after_07_right_inside_turn", (3120.0,  2340.0, 175.0), (4250.0,  2340.0, 170.0), 82.0),
            # 8. High bird's-eye overview with procedural maze active (zero-gap & clearance proof!)
            ("after_08_birdseye_overview", (1350.0,     0.0, 3250.0),(3650.0,     0.0, 250.0), 86.0),
        ]
        after_shots = capture_views(world, gen, AFTER_IMG_DIR, after_cams)

        # Multi-seed layout verification (50 seeds) & map silhouette audit
        try:
            batch_raw = gen.verify_seeds_batch_json(73109, 50)
            batch_audit = json.loads(batch_raw) if batch_raw else {}
        except Exception as e:
            batch_audit = {"error": str(e)}

        try:
            map_raw = gen.debug_bake_map_silhouette_audit_json(73109)
            map_audit = json.loads(map_raw) if map_raw else {}
        except Exception as e:
            map_audit = {"error": str(e)}
    finally:
        gen.clear_generated()
        restore_fog(fog_saved)

    receipt = {
        "feature": "HedgeMaze_WarmupSideCorridors_20261230",
        "map_package": MAP_PKG,
        "post_map_sha256": post_map_sha,
        "backup": backup_info,
        "terrain": terrain_info,
        "previous_destroyed": prev_destroyed,
        "retire": retire_info,
        "preserved_impassable_gate": preserved_check,
        "corridors_built": build_info,
        "before_shots": before_shots,
        "after_shots": after_shots,
        "batch_50_seeds": {
            k: v for k, v in batch_audit.items() if not isinstance(v, (list, dict))
        } if isinstance(batch_audit, dict) else batch_audit,
        "map_silhouette_audit": {
            k: v for k, v in map_audit.items() if not isinstance(v, (list, dict))
        } if isinstance(map_audit, dict) else map_audit,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[WARMUP-SIDE-CORRIDORS] DONE -> {RECEIPT_PATH}", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
