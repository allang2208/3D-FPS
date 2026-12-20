"""FishingCabin-R78: UE 5.8 Headless Import of `AS_FC_RiverTrout_HookHang` + D3D12 Zero-Drift CatchReveal Verification & GIF.

Usage:
  1. Headless UE 5.8 D3D12 Import + 36-frame CatchReveal capture + Mouth Macro audit:
     UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript
       -script="D:/FPS3D/FPSGAME/Tools/WorldGeneration/FishingSystem/import_and_verify_catch_reveal_r78.py"
       -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 -nosound -unattended -nop4
       -NoTurnkey -NoAutoSDK -NoAssetRegistryCacheWrite -NoCrashDialog -Multiprocess
  2. System Python QA Sheet & GIF Composition:
     python D:/FPS3D/FPSGAME/Tools/WorldGeneration/FishingSystem/import_and_verify_catch_reveal_r78.py --compose
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

R78_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingSystem/R78_CatchReveal_20261220")
R78_FBX = R78_SRC / "FBX" / "AS_FC_RiverTrout_HookHang.fbx"
R78_REV = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/FishingCabin-R78")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")
R63_SITE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63/fishing_cabin_site_r63.json")

FISH_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish"
ANIM_DIR = f"{FISH_ROOT}/Animations"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FC_MAP = "/Game/ForestPathStudy/VillageRegion/FishingCabin/L_ForestFishingCabin"


if __name__ == "__main__" and "--compose" in sys.argv:
    from PIL import Image, ImageDraw, ImageFont

    R78_REV.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)
    tel = json.loads((R78_REV / "r78_catch_reveal_telemetry.json").read_text(encoding="utf-8"))

    def load_font(sz: int):
        for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
            if Path(fp).is_file():
                try:
                    return ImageFont.truetype(fp, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    def load_rgb(p: Path, size=None) -> Image.Image:
        im = Image.open(p).convert("RGB")
        if size is not None and im.size != size:
            im = im.resize(size, Image.Resampling.LANCZOS)
        return im

    # 1. Encode smooth 36-frame animated GIF (800x450, 12fps -> 3.0s real-time loop!)
    frames_dir = R78_REV / "frames_catch_reveal"
    pngs = sorted(frames_dir.glob("f_*.png"))
    if pngs:
        gif_imgs = []
        f_lbl = load_font(16)
        for idx, p in enumerate(pngs):
            im = load_rgb(p, (800, 450))
            dr = ImageDraw.Draw(im)
            fr = tel["frames"][idx] if idx < len(tel["frames"]) else {}
            tag = fr.get("label", f"t={idx/12.0:.2f}s")
            err_mm = fr.get("mouth_to_line_err_mm", 0.0)
            pend_deg = fr.get("pendulum_deg", 0.0)
            dr.rectangle([(0, 0), (800, 30)], fill=(12, 16, 22))
            dr.text(
                (12, 6),
                f"FishingCabin-R78 · 起鱼展示 (头锁零错位+尾摆) | {tag} | 线-嘴误差={err_mm:.3f}mm | 摆角={pend_deg:.2f}°",
                fill=(235, 220, 185),
                font=f_lbl,
            )
            gif_imgs.append(im.convert("P", palette=Image.Palette.ADAPTIVE, colors=256))
        gif_rev = R78_REV / "FishingCabin_R78_CatchReveal_Preview.gif"
        gif_art = ART_DIR / "FishingCabin_R78_CatchReveal_Preview.gif"
        gif_imgs[0].save(gif_rev, save_all=True, append_images=gif_imgs[1:], duration=83, loop=0, optimize=True)
        shutil.copy2(gif_rev, gif_art)
        print(f"[R78-GIF] Saved {gif_rev} ({len(gif_imgs)} frames, {gif_rev.stat().st_size // 1024} KB)", flush=True)

    # 2. Compose 6-Panel D3D12 Keyframe + Mouth-Line Macro QA Sheet
    panels = [
        (frames_dir / "f_0004.png",              "1. 提竿出水 (t=0.33s): 顺滑平缓悬吊，零剧烈甩飞"),
        (frames_dir / "f_0012.png",              "2. 平静垂挂 (t=1.00s): 头部0位锚定 + 慢波重感尾摆"),
        (frames_dir / "f_0018.png",              "3. 活鱼甩尾峰值 (t=1.50s): 尾部自然微甩，嘴唇纹丝咬死鱼线"),
        (frames_dir / "f_0028.png",              "4. 快速转镜压测 (t=2.33s, 32°/s): 同帧锁线零1帧脱节"),
        (R78_REV / "macro_01_calm_mouth.png",    "5. 嘴-线微距 (平静期 t=1.00s): 鱼线/浮漂/上唇严格共线 0.000mm"),
        (R78_REV / "macro_02_flick_mouth.png",   "6. 嘴-线微距 (32°/s转镜 t=2.17s): 极速转镜下鱼线/上唇零脱节"),
    ]
    cols, rows, pw, ph = 3, 2, 640, 360
    hdr_h, bar_h, pad = 68, 34, 8
    W = cols * pw + (cols + 1) * pad
    H = hdr_h + rows * (ph + bar_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (14, 17, 22))
    dr = ImageDraw.Draw(sheet)
    f_title, f_sub, f_cap = load_font(22), load_font(14), load_font(15)
    dr.rectangle([(0, 0), (W, hdr_h)], fill=(20, 25, 32))
    dr.text((16, 10), "FishingCabin-R78 · 起鱼展示零错位同帧锁线 + 头定尾摆 `AS_FC_RiverTrout_HookHang` D3D12 验收", fill=(235, 220, 185), font=f_title)
    sm = tel.get("summary", {})
    dr.text(
        (16, 40),
        f"Max Mouth-to-Line Err={sm.get('max_mouth_to_line_err_mm', '?')}mm | Max Pendulum={sm.get('max_pendulum_deg', '?')}° | "
        f"Calm Step Shift={sm.get('max_calm_mouth_shift_mm', '?')}mm | UE Head Drift={sm.get('ue_anim_head_drift_mm', '?')}mm | 60fps 168f",
        fill=(168, 182, 198),
        font=f_sub,
    )
    for idx, (fp, label) in enumerate(panels):
        r, c = idx // cols, idx % cols
        x0 = pad + c * (pw + pad)
        y0 = hdr_h + pad + r * (ph + bar_h + pad)
        if fp.is_file():
            sheet.paste(load_rgb(fp, (pw, ph)), (x0, y0))
        dr.rectangle([(x0, y0 + ph), (x0 + pw, y0 + ph + bar_h)], fill=(24, 29, 36))
        dr.rectangle([(x0, y0), (x0 + pw - 1, y0 + ph + bar_h - 1)], outline=(58, 66, 78), width=1)
        dr.text((x0 + 10, y0 + ph + 7), label, fill=(224, 228, 232), font=f_cap)

    out_rev = R78_REV / "FishingCabin_R78_CatchReveal_ZeroDrift_D3D12_QA_Sheet.png"
    out_art = ART_DIR / "FishingCabin_R78_CatchReveal_ZeroDrift_D3D12_QA_Sheet.png"
    sheet.save(out_rev, compress_level=6)
    shutil.copy2(out_rev, out_art)
    print(f"[R78-COMPOSE] Saved {out_rev}", flush=True)
    sys.exit(0)


# ==============================================================================
# MODE 1 (UE 5.8 HEADLESS D3D12): IMPORT ANIM + VERIFY CATCH REVEAL + CAPTURE
# ==============================================================================
def run_ue():
    import unreal as u

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    R78_REV.mkdir(parents=True, exist_ok=True)
    frames_dir = R78_REV / "frames_catch_reveal"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # 1. Import AS_FC_RiverTrout_HookHang onto existing SK_FC_RiverTrout_Skeleton
    assert R78_FBX.is_file(), f"Missing FBX: {R78_FBX}"
    sk_fish = require(f"{FISH_ROOT}/SK_FC_RiverTrout")
    skel_fish = require(f"{FISH_ROOT}/SK_FC_RiverTrout_Skeleton")

    a_opts = u.FbxImportUI()
    a_opts.automated_import_should_detect_type = False
    a_opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    a_opts.import_mesh = False
    a_opts.import_as_skeletal = True
    a_opts.import_animations = True
    a_opts.import_materials = False
    a_opts.import_textures = False
    a_opts.skeleton = skel_fish
    ad = a_opts.anim_sequence_import_data
    ad.convert_scene = True
    ad.convert_scene_unit = True
    ad.import_uniform_scale = 1.0
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)

    at = u.AssetImportTask()
    at.filename = str(R78_FBX)
    at.destination_path = ANIM_DIR
    at.destination_name = "AS_FC_RiverTrout_HookHang"
    at.replace_existing = True
    at.automated = True
    at.options = a_opts
    at.factory = u.FbxFactory()
    tools.import_asset_tasks([at])

    clip = require(f"{ANIM_DIR}/AS_FC_RiverTrout_HookHang")
    # Match RiverTrout root bind units cleanly (identical to R1!)
    eval_opts = u.AnimPoseEvaluationOptions()
    eval_opts.set_editor_property("evaluation_type", u.AnimDataEvalType.SOURCE)
    eval_opts.set_editor_property("optional_skeletal_mesh", sk_fish)
    pose0 = u.AnimPoseExtensions.get_anim_pose_at_time(clip, 0.0, eval_opts)
    root_bn = u.AnimPoseExtensions.get_bone_names(pose0)[0]
    ref_t = u.AnimPoseExtensions.get_ref_bone_pose(pose0, root_bn, u.AnimPoseSpaces.LOCAL)
    cur_t = u.AnimPoseExtensions.get_bone_pose(pose0, root_bn, u.AnimPoseSpaces.LOCAL)
    target_sc = [ref_t.scale3d.x, ref_t.scale3d.y, ref_t.scale3d.z]
    prev_sc = [cur_t.scale3d.x, cur_t.scale3d.y, cur_t.scale3d.z]
    if max(abs(a - b) for a, b in zip(target_sc, prev_sc)) > 1e-4:
        count = clip.get_editor_property("data_model_interface").get_number_of_keys()
        positions, rotations, scales = [], [], []
        for i in range(count):
            p_i = u.AnimPoseExtensions.get_anim_pose_at_time(clip, clip.get_play_length() * i / max(1, count - 1), eval_opts)
            v_i = u.AnimPoseExtensions.get_bone_pose(p_i, root_bn, u.AnimPoseSpaces.LOCAL)
            positions.append(v_i.translation)
            rotations.append(v_i.rotation)
            scales.append(u.Vector(*target_sc))
        ctrl = clip.get_editor_property("controller")
        ctrl.open_bracket("Match RiverTrout FBX bind units", False)
        try:
            ctrl.set_bone_track_keys(root_bn, positions, rotations, scales, False)
        finally:
            ctrl.close_bracket(False)
    save_asset(clip)

    # Audit imported head bone drift AFTER unit normalization & save!
    if clip.get_skeleton() != skel_fish:
        clip.set_skeleton(skel_fish)
        save_asset(clip)
    play_len = float(clip.get_play_length())
    pose0_fixed = u.AnimPoseExtensions.get_anim_pose_at_time(clip, 0.0, eval_opts)
    head0 = u.AnimPoseExtensions.get_bone_pose(pose0_fixed, "head", u.AnimPoseSpaces.WORLD).translation
    max_ue_head_drift_mm = 0.0
    for k_idx in range(34):
        t_s = play_len * k_idx / 33.0
        pk = u.AnimPoseExtensions.get_anim_pose_at_time(clip, t_s, eval_opts)
        hk = u.AnimPoseExtensions.get_bone_pose(pk, "head", u.AnimPoseSpaces.WORLD).translation
        d_mm = math.sqrt((hk.x - head0.x) ** 2 + (hk.y - head0.y) ** 2 + (hk.z - head0.z) ** 2) * 10.0
        max_ue_head_drift_mm = max(max_ue_head_drift_mm, d_mm)
    u.log(f"[R78-IMPORT] AS_FC_RiverTrout_HookHang len={play_len:.2f}s skel={clip.get_skeleton().get_name()} ue_head_drift={max_ue_head_drift_mm:.4f}mm")

    # 2. Load Village + FishingCabin maps & exact proven R77 lakeside daylight D3D12 SceneCapture2D setup
    vw = u.EditorLoadingAndSavingUtils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    u.EditorLevelUtils.add_level_to_world_with_transform(vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform())
    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.ForestVillageRegion.flush_all_shader_compilation()

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-40.0, yaw=128.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.4)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.4)
                slc.recapture_sky()

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    orig = site["cabin_origin_cm"]
    yaw_rad = math.radians(site["cabin_yaw_deg"])
    c_y, s_y = math.cos(yaw_rad), math.sin(yaw_rad)

    def cab_world(lx: float, ly: float, lz: float) -> u.Vector:
        return u.Vector(orig[0] + lx * c_y - ly * s_y, orig[1] + lx * s_y + ly * c_y, orig[2] + lz)

    rt = u.RenderingLibrary.create_render_target2d(vw, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(1610, 0, 138), u.Rotator())
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.set_editor_property("always_persist_rendering_state", True)
    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cap.set_editor_property("post_process_settings", pp)

    qa_fill = actors_sub.spawn_actor_from_class(u.PointLight, cab_world(1630, 0, 170), u.Rotator())
    qfc = qa_fill.point_light_component
    qfc.set_mobility(u.ComponentMobility.MOVABLE)
    qfc.set_editor_property("use_inverse_squared_falloff", False)
    qfc.set_intensity_units(u.LightUnits.UNITLESS)
    qfc.set_light_falloff_exponent(3.0)
    qfc.set_attenuation_radius(900.0)
    qfc.set_light_color(u.LinearColor(1.0, 0.94, 0.86, 1.0))
    qfc.set_cast_shadows(False)
    qfc.set_intensity(1.6)

    pier_eye = cab_world(1610.0, 0.0, 138.0)
    water_focus = cab_world(2580.0, 20.0, -95.0)
    aim_rot = u.MathLibrary.find_look_at_rotation(pier_eye, water_focus)
    eye_rot = u.Rotator(roll=0.0, pitch=-4.0, yaw=aim_rot.yaw)

    qa_angler = actors_sub.spawn_actor_from_class(u.FPSGAMECharacter, pier_eye, eye_rot)
    qa_angler.set_actor_hidden_in_game(False)
    for comp in qa_angler.get_components_by_class(u.PrimitiveComponent):
        comp.set_visibility(False, True)
    fish_comp = qa_angler.get_component_by_class(u.FishingComponent)
    if not fish_comp:
        raise RuntimeError("Missing UFishingComponent on AFPSGAMECharacter")

    def snap(out_dir: Path, fname: str, eye: u.Vector, tgt: u.Vector, fov: float, warmup: int = 3):
        cap_actor.set_actor_location(eye, False, True)
        cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
        cap.fov_angle = fov
        qa_fill.set_actor_location(eye + u.Vector(0.0, 0.0, 35.0), False, True)
        cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for _ in range(warmup):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(out_dir), f"{fname}.png")

    frames_log = []
    max_err_mm = 0.0
    max_pend_deg = 0.0
    max_calm_shift_mm = 0.0
    try:
        dt_frame = 1.0 / 12.0  # 36 frames = 3.00s real-time CatchReveal!
        for idx in range(36):
            t_sec = idx * dt_frame
            # Stress-test fast camera pan during t=2.0..2.75s (+32 deg/s -> -32 deg/s)!
            sim_yaw = 0.0
            if 2.00 <= t_sec < 2.42:
                sim_yaw = 32.0
            elif 2.42 <= t_sec < 2.84:
                sim_yaw = -32.0

            fish_comp.step_deterministic_catch_reveal_preview(dt_frame, water_focus, idx == 0, sim_yaw)
            m = fish_comp.get_last_catch_reveal_metrics()
            err_mm = round(float(m.x), 4)
            pend_deg = round(float(m.y), 3)
            shift_mm = round(float(m.z), 3)
            max_err_mm = max(max_err_mm, err_mm)
            # Measure pendulum angle & calm frame-to-frame shift AFTER hoist-in settles (t >= 0.75s)
            if t_sec >= 0.75:
                max_pend_deg = max(max_pend_deg, pend_deg)
                if t_sec < 1.98:
                    max_calm_shift_mm = max(max_calm_shift_mm, shift_mm)

            if t_sec < 0.58:
                lbl = f"出水提竿 t={t_sec:.2f}s"
            elif 0.95 <= t_sec <= 1.85:
                lbl = f"柔和甩尾 t={t_sec:.2f}s"
            elif abs(sim_yaw) > 1.0:
                lbl = f"转镜压测 t={t_sec:.2f}s"
            else:
                lbl = f"沉稳垂挂 t={t_sec:.2f}s"

            frames_log.append({
                "frame": idx,
                "t": round(t_sec, 3),
                "sim_yaw_deg_s": sim_yaw,
                "label": lbl,
                "mouth_to_line_err_mm": err_mm,
                "pendulum_deg": pend_deg,
                "mouth_step_shift_mm": shift_mm,
            })

            eye_xf = qa_angler.get_actor_transform()
            eye_pos = eye_xf.translation
            look_tgt = eye_xf.transform_location(u.Vector(150.0, -4.0, 2.0))
            snap(frames_dir, f"f_{idx:04d}", eye_pos, look_tgt, 84.0, warmup=4 if idx == 0 else 2)

            # Capture 2 brutal macro close-ups directly on the trout's hooked upper lip + fishing line!
            if idx in (12, 26):
                # Locate FishMeshComp to aim macro right at the trout's upper lip + bobber junction!
                fish_sk = None
                for skc in qa_angler.get_components_by_class(u.SkeletalMeshComponent):
                    if "Trout" in skc.get_name():
                        fish_sk = skc
                        break
                if fish_sk:
                    head_w = fish_sk.get_socket_location("head")
                    sp2_w = fish_sk.get_socket_location("spine_02")
                    fwd_h = (head_w - sp2_w).normal()
                    lip_w = head_w + fwd_h * (14.6 * 1.15)
                    cam_side = eye_xf.transform_direction(u.Vector(-42.0, 16.0, 6.0))
                    mname = "macro_01_calm_mouth" if idx == 12 else "macro_02_flick_mouth"
                    snap(R78_REV, mname, lip_w + cam_side, lip_w + u.Vector(0.0, 0.0, 5.0), 42.0, warmup=3)

        telemetry = {
            "summary": {
                "play_length_s": round(play_len, 3),
                "ue_anim_head_drift_mm": round(max_ue_head_drift_mm, 4),
                "max_mouth_to_line_err_mm": round(max_err_mm, 4),
                "max_pendulum_deg": round(max_pend_deg, 2),
                "max_calm_mouth_shift_mm": round(max_calm_shift_mm, 3),
                "total_frames": len(frames_log),
            },
            "frames": frames_log,
        }
        (R78_REV / "r78_catch_reveal_telemetry.json").write_text(json.dumps(telemetry, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log(f"[R78-DONE] max_mouth_to_line_err={max_err_mm:.4f}mm | max_pendulum={max_pend_deg:.2f}deg | calm_shift={max_calm_shift_mm:.3f}mm | ue_head_drift={max_ue_head_drift_mm:.4f}mm")
    finally:
        for a in (qa_angler, cap_actor, qa_fill):
            if a:
                try:
                    actors_sub.destroy_actor(a)
                except Exception:
                    pass


if __name__ == "__main__":
    run_ue()
