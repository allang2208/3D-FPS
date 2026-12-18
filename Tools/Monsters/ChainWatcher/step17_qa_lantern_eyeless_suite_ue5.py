"""Step 17: UE 5.8 Headless D3D12 Visual & Programmatic QA Suite.
Executes AChainWatcherMonster.run_headless_lantern_eyeless_suite_qa() +
composites the 4 D3D12 frames into a crisp labeled 2x2 review sheet.
"""
from __future__ import annotations

import shutil
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/EyelessWatcher/V1_UE5_D3D12_Suite")
OUT_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACT_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/08ea1c60-5e59-4daf-b726-50a3411bca87")


def build_contact_sheet():
    from PIL import Image, ImageDraw, ImageFont

    panels = [
        ("suite_01_side_by_side.png",         "1. Side-by-Side: Lantern Watcher (Lord) vs Eyeless Watcher (Unified PBR)"),
        ("suite_02_eyeless_neck_closeup.png", "2. Eyeless Watcher: Sculpted Shoulders & Concave Neck-Pit (UE5 D3D12)"),
        ("suite_03_death_corpsefollow_clean.png", "3. Death Ragdoll (4.6s Frozen): SK_ChainWatcher_CorpseFollow (0 Cloth / 0 Giant Sheet)"),
        ("suite_04_wandering_watcher_event.png",  "4. Crimson Event [Wandering Watcher]: Live Preview + Crimson Beacon"),
    ]
    w, h = 960, 540
    header_h = 34
    canvas = Image.new("RGB", (w * 2 + 12, (h + header_h) * 2 + 12), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 16)
    except Exception:
        font = ImageFont.load_default()

    for idx, (fname, title) in enumerate(panels):
        p = OUT_DIR / fname
        if not p.exists():
            raise FileNotFoundError(f"Missing D3D12 shot: {p}")
        img = Image.open(p).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        gx = (idx % 2) * (w + 12)
        gy = (idx // 2) * (h + header_h + 12)
        draw.rectangle([gx, gy, gx + w, gy + header_h], fill=(28, 32, 40))
        draw.text((gx + 12, gy + 7), title, fill=(235, 240, 246), font=font)
        canvas.paste(img, (gx, gy + header_h))

    sheet_path = OUT_DIR / "Sheet_LanternEyeless_Suite_D3D12.png"
    canvas.save(sheet_path)
    if ARTIFACT_DIR.exists():
        shutil.copy2(sheet_path, ARTIFACT_DIR / sheet_path.name)
    print(f"[QA-SHEET] Saved -> {sheet_path}", flush=True)


def capture_eyeball_v2_d3d12():
    """Spawn SM_HM_HP_SocketedEyeball V2.2 in a calibrated UE 5.8 D3D12 studio and capture 3 angles."""
    import time

    eye_out = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-HorrificEyeballV2")
    eye_out.mkdir(parents=True, exist_ok=True)
    sm = u.load_asset("/Game/Dungeons/HedgeMaze/HiddenPassage/Meshes/SM_HM_HP_SocketedEyeball")
    if not sm:
        raise RuntimeError("Missing SM_HM_HP_SocketedEyeball for D3D12 QA")

    world = u.EditorLevelLibrary.get_editor_world()
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    origin = u.Vector(14000.0, 14000.0, 4200.0)
    spawned = []
    try:
        sm_actor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, origin, u.Rotator(0, 0, 0))
        smc = sm_actor.static_mesh_component
        smc.set_static_mesh(sm)
        smc.set_world_scale3d(u.Vector(1.0, 1.0, 1.0))
        spawned.append(sm_actor)

        # Dark studio enclosure box around origin (radius ~140 cm) so silhouette & specular highlights read clearly
        cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
        base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
        for off, scl in (
            (u.Vector(0, 0, -140), u.Vector(4.0, 4.0, 0.08)),
            (u.Vector(0, 0,  140), u.Vector(4.0, 4.0, 0.08)),
            (u.Vector(-140, 0, 0), u.Vector(0.08, 4.0, 4.0)),
            (u.Vector( 140, 0, 0), u.Vector(0.08, 4.0, 4.0)),
            (u.Vector(0, -140, 0), u.Vector(4.0, 0.08, 4.0)),
            (u.Vector(0,  140, 0), u.Vector(4.0, 0.08, 4.0)),
        ):
            bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, origin + off, u.Rotator(0, 0, 0))
            bm = bd.static_mesh_component
            bm.set_static_mesh(cube_mesh)
            bm.set_world_scale3d(scl)
            bm.set_cast_shadow(False)
            if base_mat:
                bmid = bm.create_dynamic_material_instance(0, base_mat)
                if bmid:
                    bmid.set_vector_parameter_value("Color", u.LinearColor(0.04, 0.045, 0.055, 1.0))
            spawned.append(bd)

        # Calibrated Studio SkyLight + 3 PointLights (Candela units, non-shadowing fill + sharp key)
        sky = actor_sub.spawn_actor_from_class(u.SkyLight, origin + u.Vector(0, 0, 90), u.Rotator(0, 0, 0))
        sc = sky.get_component_by_class(u.SkyLightComponent)
        sc.set_mobility(u.ComponentMobility.MOVABLE)
        sc.set_editor_property("intensity", 1.15)
        env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
        if env_cube:
            sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
            sc.set_editor_property("cubemap", env_cube)
        sc.recapture_sky()
        spawned.append(sky)

        for off, col, inten, rad in [
            (u.Vector(-55.0, -45.0,  42.0), u.LinearColor(1.0, 0.95, 0.88, 1.0), 18.0, 260.0),
            (u.Vector(-38.0,  55.0, -16.0), u.LinearColor(0.76, 0.86, 1.0, 1.0),  7.0, 260.0),
            (u.Vector( 62.0,  20.0,  45.0), u.LinearColor(1.0, 0.84, 0.70, 1.0), 14.0, 260.0),
        ]:
            la = actor_sub.spawn_actor_from_class(u.PointLight, origin + off, u.Rotator(0, 0, 0))
            plc = la.point_light_component
            plc.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
            plc.set_light_color(col)
            plc.set_intensity(inten)
            plc.set_attenuation_radius(rad)
            plc.set_cast_shadows(False)
            spawned.append(la)

        rt = u.RenderingLibrary.create_render_target2d(world, 640, 640, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, origin + u.Vector(-54.0, 0.0, 0.0), u.Rotator(0, 0, 0))
        cap = cap_actor.capture_component2d
        cap.texture_target = rt
        cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cap.set_editor_property("capture_every_frame", False)
        cap.set_editor_property("capture_on_movement", False)
        cap.set_editor_property("always_persist_rendering_state", True)
        cap.fov_angle = 38.0
        pp = cap.get_editor_property("post_process_settings")
        for prop, val in {
            "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
            "auto_exposure_apply_physical_camera_exposure": False,
            "auto_exposure_bias": -1.45,
            "bloom_intensity": 0.14,
            "vignette_intensity": 0.06,
        }.items():
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, val)
        cap.set_editor_property("post_process_settings", pp)
        spawned.append(cap_actor)

        # Warm up shader compilation + full texture mip streaming BEFORE shot 1 so Panel 1 has zero checkerboard!
        u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
        u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(12):
            cap.capture_scene()
            time.sleep(0.08)

        shots = [
            ("d3d12_eye_01_front",    origin + u.Vector(-56.0,   0.0,  2.0), "1. UE5.8 D3D12 Front (-X): SM6 Iris + Briar Tendrils"),
            ("d3d12_eye_02_front34",  origin + u.Vector(-44.0, -38.0, 12.0), "2. UE5.8 D3D12 Front-3/4: Veined Sclera + Branching Rootlets"),
            ("d3d12_eye_03_rear",     origin + u.Vector( 50.0,  24.0, 14.0), "3. UE5.8 D3D12 Rear (+X): Braided Optic Nerve + BVH-AO Shader"),
        ]
        for stem, cam_pos, _label in shots:
            rot = u.MathLibrary.find_look_at_rotation(cam_pos, origin)
            cap_actor.set_actor_location_and_rotation(cam_pos, rot, False, True)
            u.AutomationLibrary.finish_loading_before_screenshot()
            for _ in range(4):
                cap.capture_scene()
                time.sleep(0.015)
            u.RenderingLibrary.export_render_target(world, rt, str(eye_out), f"{stem}.png")
        print(f"[EYE-D3D12] Exported 3 UE 5.8 D3D12 Eyeball V2.2 shots -> {eye_out}", flush=True)
    finally:
        for a in spawned:
            try:
                actor_sub.destroy_actor(a)
            except Exception:
                pass


def main():
    import sys
    if "--eyeball-only" not in sys.argv:
        ok = bool(u.ChainWatcherMonster.run_headless_lantern_eyeless_suite_qa(str(OUT_DIR)))
        print(f"[DONE] STEP17_LANTERN_EYELESS_SUITE_D3D12_QA={'PASS' if ok else 'FAIL'}", flush=True)
        if not ok:
            raise RuntimeError("RunHeadlessLanternEyelessSuiteQA returned FAIL!")
    capture_eyeball_v2_d3d12()
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
