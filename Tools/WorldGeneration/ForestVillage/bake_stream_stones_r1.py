"""Isolated Stage builder, UE 5.8 headless baker + D3D12 visual QA, and SHA-256 atomic publisher for StreamStones-R1.

Modes:
  python bake_stream_stones_r1.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -AllowCommandletRendering -d3d12 -unattended -nop4 -nosplash -run=pythonscript -script=bake_stream_stones_r1.py
  python bake_stream_stones_r1.py --publish
"""
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/StreamStones-R1")
STAGE = BATCH / "Stage"
BEFORE_CONTENT = BATCH / "Before/Content"
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/StreamStones-R1")
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/StreamStones-R1")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"


def make_junction(link: Path, target: Path):
    if os.path.lexists(str(link)) or link.exists() or link.is_symlink():
        return
    if not target.exists():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"mklink /J failed: {link} -> {target}: {res.stdout} {res.stderr}")


def setup_stage():
    if STAGE.exists():
        # Remove only non-junction scratch dirs; re-use safely if clean
        pass
    STAGE.mkdir(parents=True, exist_ok=True)
    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    sc.mkdir(exist_ok=True)

    # Junction all top-level Content dirs except GameMaps, ForestPathStudy, ForestEntryPayloads
    for entry in pc.iterdir():
        if entry.name in ("GameMaps", "ForestPathStudy", "ForestEntryPayloads"):
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # GameMaps: copy L_ForestPathVillage.umap writable, junction subdirs
    gm_s, gm_p = sc / "GameMaps", pc / "GameMaps"
    gm_s.mkdir(exist_ok=True)
    for entry in gm_p.iterdir():
        dst = gm_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif entry.name == "L_ForestPathVillage.umap" or not dst.exists():
            shutil.copy2(entry, dst)

    # ForestEntryPayloads: junction existing archives, create writable Rebakes/ copying existing rebake subdirs as junctions
    fep_s, fep_p = sc / "ForestEntryPayloads", pc / "ForestEntryPayloads"
    fep_s.mkdir(exist_ok=True)
    for entry in fep_p.iterdir():
        if entry.name == "Rebakes":
            reb_s, reb_p = fep_s / "Rebakes", entry
            reb_s.mkdir(exist_ok=True)
            # Clean any stale non-junction rebake subdirs created by previous Stage runs
            for old in list(reb_s.iterdir()):
                if old.is_dir() and not (reb_p / old.name).exists():
                    shutil.rmtree(old)
            for sub in reb_p.iterdir():
                dst = reb_s / sub.name
                if sub.is_dir():
                    make_junction(dst, sub)
                elif not dst.exists():
                    shutil.copy2(sub, dst)
        else:
            dst = fep_s / entry.name
            if entry.is_dir():
                make_junction(dst, entry)
            elif not dst.exists():
                shutil.copy2(entry, dst)

    # ForestPathStudy: junction everything except VillageRegion
    fps_s, fps_p = sc / "ForestPathStudy", pc / "ForestPathStudy"
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name == "VillageRegion":
            continue
        dst = fps_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # VillageRegion: copy ONLY Themes writable, junction everything else!
    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    vr_s.mkdir(exist_ok=True)
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.is_dir():
            if entry.name == "Themes":
                if dst.exists():
                    shutil.rmtree(dst)
                shutil.copytree(entry, dst)
            else:
                make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    print(f"STREAM_STONES_STAGE_READY: {STAGE}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id) -join ','"],
        capture_output=True, text=True, check=False,
    )
    if res.stdout.strip():
        raise RuntimeError(f"UnrealEditor is running (PID={res.stdout.strip()}); refusing to publish.")


def publish_stage():
    check_no_editor()
    audit_path = BATCH / "stream-stones-r1-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing audit report: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        raise RuntimeError(f"Refusing to publish: audit failed: {audit}")

    sc = STAGE / "Content"
    rel_set = {
        "GameMaps/L_ForestPathVillage.umap",
        "ForestPathStudy/VillageRegion/Themes/PCG_RiverLakeLandscape.uasset",
    }
    for f in (sc / "ForestPathStudy/VillageRegion/Themes/RiverLake").rglob("*.uasset"):
        rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    # Include any newly created non-junction rebake archive under ForestEntryPayloads/Rebakes/
    reb_s = sc / "ForestEntryPayloads/Rebakes"
    if reb_s.is_dir():
        for sub in reb_s.iterdir():
            if sub.is_dir() and not (FORMAL_CONTENT / "ForestEntryPayloads/Rebakes" / sub.name).exists():
                for f in sub.rglob("*.uasset"):
                    rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    records = []
    for rel in sorted(rel_set):
        src = sc / rel
        if not src.is_file():
            continue
        dst = FORMAL_CONTENT / rel
        bak = BEFORE_CONTENT / rel
        before_sha = sha256(dst) if dst.is_file() else None
        src_sha = sha256(src)
        if before_sha == src_sha:
            continue
        if dst.is_file() and not bak.is_file():
            bak.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bak)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        after_sha = sha256(dst)
        records.append({
            "rel_path": rel,
            "package": "/Game/" + str(Path(rel).with_suffix("")).replace("\\", "/"),
            "size_bytes": dst.stat().st_size,
            "before_sha256": before_sha,
            "after_sha256": after_sha,
            "backup_path": str(bak) if bak.is_file() else None,
        })

    receipt = {
        "batch": "StreamStones-R1",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "audit_all_clear": True,
        "published_count": len(records),
        "published_files": records,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"STREAM_STONES_PUBLISHED: {len(records)} assets -> {out_receipt}")


def run_ue_bake_and_qa():
    import unreal as u

    manifest = json.loads((SRC_ROOT / "stream_stones_manifest.json").read_text(encoding="utf-8"))
    expected_added = int(manifest["added_stream_stones"])
    rl_bin = SRC_ROOT / "Themes/RiverLakeLandscape/planting.bin"
    if not rl_bin.is_file():
        raise FileNotFoundError(f"Missing planting.bin: {rl_bin}")

    world = u.EditorLoadingAndSavingUtils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot set current level L_ForestPathVillage")

    all_actors = list(actors_sub.get_all_level_actors())
    region = next(
        a for a in all_actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    templates = [
        c for a in all_actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing reference PCG templates in L_ForestPathForest")

    # Count pre-bake non-RiverLake total & RiverLake count
    if not region.bake_vegetation(str(rl_bin), templates, "RiverLakeLandscape"):
        raise RuntimeError("bake_vegetation failed for RiverLakeLandscape")

    # Audit newly baked stone HISM components on ForestVillageRegion
    stone_comps = []
    stone_instances = []
    perf_violations = 0
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        sm = ic.get_editor_property("static_mesh")
        if not sm:
            continue
        mname = sm.get_name()
        if not mname.startswith("SM_LS_Rock_0") or not mname.endswith("_Stone"):
            continue
        cnt = ic.get_instance_count()
        b_df = bool(ic.get_editor_property("affect_distance_field_lighting"))
        b_rt = bool(ic.get_editor_property("visible_in_ray_tracing"))
        b_nav = bool(ic.get_editor_property("can_ever_affect_navigation"))
        if b_df or b_rt or b_nav:
            perf_violations += 1
        stone_comps.append({
            "component": ic.get_name(),
            "mesh": mname,
            "instances": cnt,
            "affect_df": b_df,
            "visible_rt": b_rt,
            "affect_nav": b_nav,
        })
        for idx in range(cnt):
            tf = ic.get_instance_transform(idx, True)
            loc = tf.translation
            sc = tf.scale3d
            gz = float(region.fit_floor_decal(float(loc.x), float(loc.y), 0.0, 1.0).translation.z)
            stone_instances.append({
                "mesh": mname,
                "x_cm": round(float(loc.x), 1),
                "y_cm": round(float(loc.y), 1),
                "z_cm": round(float(loc.z), 1),
                "ground_z_cm": round(gz, 1),
                "burial_cm": round(gz - float(loc.z), 1),
                "scale_xy": round(float(sc.x), 4),
                "scale_z": round(float(sc.z), 4),
            })

    if not u.EditorLoadingAndSavingUtils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after RiverLakeLandscape bake")

    # Check grounding & count gates
    total_baked_stones = len(stone_instances)
    min_burial = min((s["burial_cm"] for s in stone_instances), default=-999.0)
    max_burial = max((s["burial_cm"] for s in stone_instances), default=-999.0)
    floating_count = sum(1 for s in stone_instances if s["burial_cm"] < 5.0)
    all_clear = (total_baked_stones == expected_added) and (perf_violations == 0) and (floating_count == 0)

    shots = capture_shaded_qa_views(world, region, stone_instances)

    audit = {
        "batch": "StreamStones-R1",
        "expected_added": expected_added,
        "baked_stones": total_baked_stones,
        "perf_violations": perf_violations,
        "floating_count": floating_count,
        "min_burial_cm": min_burial,
        "max_burial_cm": max_burial,
        "all_gates_clear": all_clear,
        "stone_components": stone_comps,
        "shots": shots,
    }
    BATCH.mkdir(parents=True, exist_ok=True)
    (BATCH / "stream-stones-r1-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"STREAM_STONES_BAKE_DONE: all_gates_clear={all_clear} baked={total_baked_stones}/{expected_added} perf_v={perf_violations} float_v={floating_count} burial=[{min_burial}..{max_burial}]cm")


def capture_shaded_qa_views(world, region, stone_instances):
    import unreal as u

    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    lib = u.EditorAssetLibrary
    scratch_pkg = "/Game/ForestPathStudy/VillageRegion/RiverLake/StreamStonesQA_TmpWarm"

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "foliage.LODDistanceScale 2.5")

    # Transient daylight + cubemap skylight + WaterMID AFTER save_map (never saved into map!)
    sun_dir = u.Vector(0.3, 0.3, 0.9)
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-54.0, yaw=52.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.8)
                fwd = a.get_actor_forward_vector()
                sun_dir = u.Vector(-fwd.x, -fwd.y, -fwd.z)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.1)
                slc.recapture_sky()

    m_rp = u.load_asset("/Game/Fluids/RiverPilot20260923/M_RiverPilot")
    if region and m_rp:
        for c in region.get_components_by_class(u.StaticMeshComponent):
            if c.get_name() == "ForestRiverLakeWater":
                mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_rp)
                mid.set_scalar_parameter_value("NativeCausticDaylight", 1.0)
                mid.set_vector_parameter_value("NativeSunDirection", u.LinearColor(sun_dir.x, sun_dir.y, sun_dir.z, 0.0))
                c.set_material(0, mid)
                break

    REVIEWS.mkdir(parents=True, exist_ok=True)
    for old_png in REVIEWS.glob("*.png"):
        old_png.unlink()
    stone_instances.sort(key=lambda s: abs(s["x_cm"] - 5850.0))
    shots = []

    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.fov_angle = 62.0

    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.65)
    cap.set_editor_property("post_process_settings", pp)

    def take_shot(fname: str, cam_loc: u.Vector, look_at: u.Vector):
        cap_actor.set_actor_location(cam_loc, False, True)
        rot = u.MathLibrary.find_look_at_rotation(cam_loc, look_at)
        cap_actor.set_actor_rotation(rot, False)
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], scratch_pkg, cam_loc, 64)
        for _ in range(6):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(REVIEWS), fname)
        shots.append(str(REVIEWS / fname))

    try:
        # Warm shader compilation & reflection once before shooting
        gz_eb = float(region.fit_floor_decal(5850.0, 57500.0, 0.0, 1.0).translation.z)
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], scratch_pkg, u.Vector(5850.0, 57500.0, gz_eb + 800.0), 128)

        # Shot 1: Elevated stream overview near East Bridge showing natural sparse density
        take_shot(
            "01_Stream_Overview_EastBridge.png",
            u.Vector(10500.0, 53600.0, gz_eb + 1500.0),
            u.Vector(3200.0, 57600.0, gz_eb + 80.0),
        )

        # Shots 2..4: Close-up grounding shots (ensure at least 1 large and 1 small near East Bridge)
        picked = []
        small_near = [s for s in stone_instances if s["scale_xy"] < 0.72]
        large_near = [s for s in stone_instances if s["scale_xy"] >= 0.72]
        for pool in (large_near, small_near, stone_instances):
            for s in pool:
                if len(picked) < 3 and all(abs(s["x_cm"] - p["x_cm"]) > 1200.0 for p in picked):
                    picked.append(s)
                    break
        for k, s in enumerate(picked, start=2):
            sx, sy, sz = s["x_cm"], s["y_cm"], s["ground_z_cm"]
            side_y = -360.0 if sy < 57600.0 else 360.0
            cam = u.Vector(sx - 280.0, sy + side_y, sz + 210.0)
            take_shot(
                f"0{k}_Stone_Closeup_{s['mesh']}_sc{s['scale_xy']:.2f}.png",
                cam,
                u.Vector(sx, sy, sz + 42.0),
            )
    finally:
        actors_sub.destroy_actor(cap_actor)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    return shots


def run_capture_only():
    import unreal as u

    world = u.EditorLoadingAndSavingUtils.load_map(VILLAGE_MAP)
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    region = next((a for a in actors_sub.get_all_level_actors() if isinstance(a, u.ForestVillageRegion)), None)
    if not region:
        raise RuntimeError("AForestVillageRegion not found")
    stone_instances = []
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        sm = ic.static_mesh
        if not sm:
            continue
        mname = sm.get_name()
        if not (mname.startswith("SM_LS_Rock_0") and mname.endswith("_Stone")):
            continue
        for idx in range(ic.get_instance_count()):
            tf = ic.get_instance_transform(idx, True)
            loc = tf.translation
            sc = tf.scale3d
            gz = float(region.fit_floor_decal(float(loc.x), float(loc.y), 0.0, 1.0).translation.z)
            stone_instances.append({
                "mesh": mname,
                "x_cm": round(float(loc.x), 1),
                "y_cm": round(float(loc.y), 1),
                "z_cm": round(float(loc.z), 1),
                "ground_z_cm": round(gz, 1),
                "burial_cm": round(gz - float(loc.z), 1),
                "scale_xy": round(float(sc.x), 4),
                "scale_z": round(float(sc.z), 4),
            })
    shots = capture_shaded_qa_views(world, region, stone_instances)
    print(f"STREAM_STONES_CAPTURE_DONE: shots={len(shots)} stones={len(stone_instances)}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--publish" in sys.argv:
        publish_stage()
    elif "--capture-only" in sys.argv:
        run_capture_only()
    else:
        run_ue_bake_and_qa()
