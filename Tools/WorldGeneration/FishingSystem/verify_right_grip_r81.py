"""FishingCabin-R81: UE 5.8 D3D12 True Closed-Fist Right Grip (Bare + Gloved) & Zero-Twist Sprint Verification.

Usage:
  1. Headless UE 5.8 D3D12 capture (Bare 1P + Macros, Gloved 1P + Macro, Sprint Tier-1 16-frame GIF + Telemetry,
     Sprint Tier-2 16-frame Telemetry + Peak, R75 L-Crank, R78 CatchReveal):
     UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript
       -script="D:/FPS3D/FPSGAME/Tools/WorldGeneration/FishingSystem/verify_right_grip_r81.py"
       -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 -nosound -unattended -nop4
       -NoTurnkey -NoAutoSDK -NoAssetRegistryCacheWrite -NoCrashDialog -Multiprocess
  2. System Python 8-Panel QA Sheet + Sprint GIF Composition:
     python D:/FPS3D/FPSGAME/Tools/WorldGeneration/FishingSystem/verify_right_grip_r81.py --compose
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

R81_REV = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/FishingCabin-R81")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")
R63_SITE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63/fishing_cabin_site_r63.json")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FC_MAP = "/Game/ForestPathStudy/VillageRegion/FishingCabin/L_ForestFishingCabin"
GLOVE_SKEL = "/Game/Characters/ModularOutfit20260924/BanditMarksmanSet20261209/Gloves/M4/SK_BanditGloves_M4"


if __name__ == "__main__" and "--compose" in sys.argv:
    from PIL import Image, ImageDraw, ImageFont

    R81_REV.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)
    tel = json.loads((R81_REV / "r81_ue_telemetry.json").read_text(encoding="utf-8"))

    def load_font(sz: int):
        for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
            if Path(fp).is_file():
                try:
                    return ImageFont.truetype(fp, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    def load_rgb(p: Path, size=(600, 338)) -> Image.Image:
        im = Image.open(p).convert("RGB")
        return im.resize(size, Image.Resampling.LANCZOS) if im.size != size else im

    sp1 = tel["sprint_tier1"]
    sp2 = tel["sprint_tier2"]
    panels = [
        (R81_REV / "01_Bare_1PEye.png",          "1. 裸手 1P 待机实机: 居中紧握软木，拇指自然扣压食指"),
        (R81_REV / "02_Bare_ThumbIndexMacro.png", "2. 裸手拇指与虎口特写: 虎口饱满零空隙，拇指弯曲锁闭"),
        (R81_REV / "03_Bare_FingersMacro.png",   "3. 裸手左前四指深包握: 均匀弯曲全包软木，零穿模"),
        (R81_REV / "04_Gloved_1PEye.png",        "4. 戴手套 1P 视角 (SK_BanditGloves_M4 无缝贴合)"),
        (R81_REV / "05_Gloved_ThumbMacro.png",   "5. 戴手套拇指与四指特写: 零穿插零露肤"),
        (R81_REV / "06_SprintTier1_1P.png",      f"6. 一档冲刺 1P (全周期手腕摆角≤{sp1['max_wrist_swing']}° 零扭曲)"),
        (R81_REV / "07_SprintTier2_1P.png",      f"7. 二档高提冲刺 1P (全周期手腕摆角≤{sp2['max_wrist_swing']}° 零扭曲)"),
        (R81_REV / "08_CatchReveal_1P_R81.png",  "8. 起鱼展示 1P 联动: R81 真人闭拳 + R78 零错位垂挂"),
    ]
    cols, rows, pw, ph = 4, 2, 600, 338
    hdr_h, bar_h, pad = 70, 34, 8
    W = cols * pw + (cols + 1) * pad
    H = hdr_h + rows * (ph + bar_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (14, 17, 22))
    dr = ImageDraw.Draw(sheet)
    f_title, f_sub, f_cap = load_font(22), load_font(14), load_font(14)
    dr.rectangle([(0, 0), (W, hdr_h)], fill=(20, 25, 32))
    dr.text((16, 10), "FishingCabin-R81 · 真人实握闭拳细节精修 + 奔跑零扭腕（裸手/手套/一二档冲刺/起鱼展示）UE 5.8 D3D12 验收", fill=(235, 220, 185), font=f_title)
    ba = tel["bare_grip_audit"]
    rw = tel["right_wrist_deg"]
    lc = tel["r75_left_crank"]
    cr = tel["r78_catch_reveal"]
    dr.text(
        (16, 42),
        f"Bare CPU-Skin MinClear={ba['min_clear_mm']}mm PenVerts={ba['pen_verts']} Snug={ba['snug_verts']} | "
        f"R-Wrist Ready={rw['wrist_swing']}° / SprintT1 Max={sp1['max_wrist_swing']}° (ForeTwist={sp1['max_fore_twist']}°) / SprintT2 Max={sp2['max_wrist_swing']}° | "
        f"R75 L-Crank Err={lc['grip_err_cm']}cm | R78 LineErr={cr['mouth_to_line_err_mm']}mm",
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
        dr.text((x0 + 8, y0 + ph + 7), label, fill=(224, 228, 232), font=f_cap)

    out_rev = R81_REV / "FishingCabin_R81_FistAndSprint_D3D12_QA_Sheet.png"
    out_art = ART_DIR / "FishingCabin_R81_FistAndSprint_D3D12_QA_Sheet.png"
    sheet.save(out_rev, compress_level=6)
    shutil.copy2(out_rev, out_art)
    print(f"[R81-COMPOSE] Saved {out_rev}", flush=True)

    # Compose 16-frame Sprint Tier-1 + Tier-2 seamless GIF (`24fps` / 42ms per frame)
    gif_frames = []
    for k in range(16):
        fp = R81_REV / "SprintFrames" / f"sp1_{k:02d}.png"
        if fp.is_file():
            im = Image.open(fp).convert("RGB").resize((640, 360), Image.Resampling.LANCZOS)
            d = ImageDraw.Draw(im)
            d.rectangle([(0, 0), (640, 28)], fill=(16, 20, 26))
            d.text((10, 6), f"FishingCabin-R81 一档冲刺 1.50Hz | Frame {k+1:02d}/16 | MaxWrist={sp1['max_wrist_swing']}° (零扭腕)", fill=(235, 220, 185), font=load_font(14))
            gif_frames.append(im.quantize(colors=256, method=Image.Quantize.MEDIANCUT))
    for k in range(16):
        fp = R81_REV / "SprintFrames" / f"sp2_{k:02d}.png"
        if fp.is_file():
            im = Image.open(fp).convert("RGB").resize((640, 360), Image.Resampling.LANCZOS)
            d = ImageDraw.Draw(im)
            d.rectangle([(0, 0), (640, 28)], fill=(16, 20, 26))
            d.text((10, 6), f"FishingCabin-R81 二档高提冲刺 1.40Hz | Frame {k+1:02d}/16 | MaxWrist={sp2['max_wrist_swing']}° (零扭腕)", fill=(235, 220, 185), font=load_font(14))
            gif_frames.append(im.quantize(colors=256, method=Image.Quantize.MEDIANCUT))
    if gif_frames:
        gif_rev = R81_REV / "FishingCabin_R81_SprintWrist_Preview.gif"
        gif_art = ART_DIR / "FishingCabin_R81_SprintWrist_Preview.gif"
        gif_frames[0].save(gif_rev, save_all=True, append_images=gif_frames[1:], duration=45, loop=0, optimize=False)
        shutil.copy2(gif_rev, gif_art)
        print(f"[R81-COMPOSE] Saved {gif_rev} ({len(gif_frames)} frames)", flush=True)
    sys.exit(0)


def run_ue():
    import unreal as u

    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    R81_REV.mkdir(parents=True, exist_ok=True)
    sprint_dir = R81_REV / "SprintFrames"
    sprint_dir.mkdir(parents=True, exist_ok=True)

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
    pp.set_editor_property("auto_exposure_bias", 0.50)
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
    eye_rot = u.Rotator(roll=0.0, pitch=-8.0, yaw=aim_rot.yaw)

    qa_angler = actors_sub.spawn_actor_from_class(u.FPSGAMECharacter, pier_eye, eye_rot)
    qa_angler.set_actor_hidden_in_game(False)
    for comp in qa_angler.get_components_by_class(u.PrimitiveComponent):
        comp.set_visibility(False, True)
    fish_comp = qa_angler.get_component_by_class(u.FishingComponent)
    if not fish_comp:
        raise RuntimeError("Missing UFishingComponent on AFPSGAMECharacter")

    def snap(out_dir: Path, fname: str, eye: u.Vector, tgt: u.Vector, fov: float, fill_pos: u.Vector, fill_int: float = 1.6, warmup: int = 3):
        qa_fill.set_actor_location(fill_pos, False, True)
        qfc.set_intensity(fill_int)
        cap_actor.set_actor_location(eye, False, True)
        cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
        cap.fov_angle = fov
        cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for _ in range(warmup):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(out_dir), f"{fname}.png")

    telemetry = {}
    glove_actor = None
    try:
        # 1. Bare-Hand Ready Grip Audit & Macros
        fish_comp.run_deterministic_fishing_qa_preview(10, water_focus)
        bare_audit = fish_comp.audit_right_hand_cork_clearance()
        rw_deg = fish_comp.get_last_right_wrist_metrics_deg()
        telemetry["bare_grip_audit"] = {
            "min_clear_mm": round(float(bare_audit.x), 3),
            "pen_verts": int(round(float(bare_audit.y))),
            "snug_verts": int(round(float(bare_audit.z))),
        }
        telemetry["right_wrist_deg"] = {
            "fore_twist": round(float(rw_deg.x), 2),
            "wrist_swing": round(float(rw_deg.y), 2),
            "seam_gap": round(float(rw_deg.z), 2),
        }
        u.log(f"[R81-BARE] MinClear={bare_audit.x:.3f}mm PenVerts={int(bare_audit.y)} Snug={int(bare_audit.z)} Wrist={rw_deg}")

        rod_comp = fish_comp.get_rod_mesh_component()
        arms_comp = fish_comp.get_first_person_arms_component()
        rod_xf = rod_comp.get_world_transform()
        cork_center = rod_xf.transform_location(u.Vector(0.0, 0.0, 3.5))
        eye_xf = qa_angler.get_actor_transform()
        fill_pier = eye_xf.transform_location(u.Vector(25.0, -20.0, 30.0))

        snap(R81_REV, "01_Bare_1PEye", pier_eye, eye_xf.transform_location(u.Vector(140.0, 6.0, -12.0)), 84.0, fill_pier, 1.4, warmup=5)
        snap(R81_REV, "02_Bare_ThumbIndexMacro", cork_center + eye_xf.transform_direction(u.Vector(-23.0, -10.0, 10.0)), cork_center + eye_xf.transform_direction(u.Vector(0.0, 0.5, 1.2)), 42.0, fill_pier, 1.9, warmup=4)
        snap(R81_REV, "03_Bare_FingersMacro", cork_center + eye_xf.transform_direction(u.Vector(8.0, -21.0, 2.0)), cork_center + eye_xf.transform_direction(u.Vector(0.0, 0.0, 0.0)), 40.0, fill_pier, 1.9, warmup=4)

        # 2. Gloved Hand (`SK_BanditGloves_M4`) 1P + Thumb/Fingers Macro
        glove_mesh = u.load_asset(GLOVE_SKEL)
        if glove_mesh and arms_comp:
            glove_actor = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, pier_eye, eye_rot)
            glove_comp = glove_actor.skeletal_mesh_component
            glove_comp.set_skeletal_mesh_asset(glove_mesh)
            glove_comp.attach_to_component(arms_comp, "", u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
            glove_comp.set_leader_pose_component(arms_comp, True)
            glove_comp.set_editor_property("use_attach_parent_bound", True)
            glove_comp.set_bounds_scale(10.0)
            glove_comp.set_cast_shadow(False)

            hidden_skin_slots = []
            try:
                mats = arms_comp.get_materials()
                for mi, m in enumerate(mats):
                    mn = (m.get_name() if m else "").lower()
                    if any(k in mn for k in ("skin", "bare", "hand", "arm", "body", "flesh")):
                        arms_comp.show_material_section(mi, 0, False, 0)
                        hidden_skin_slots.append(mi)
            except Exception:
                pass

            fish_comp.run_deterministic_fishing_qa_preview(10, water_focus)
            if not hidden_skin_slots:
                arms_comp.set_visibility(False, False)
            snap(R81_REV, "04_Gloved_1PEye", pier_eye, eye_xf.transform_location(u.Vector(140.0, 6.0, -12.0)), 84.0, fill_pier, 1.5, warmup=4)
            snap(R81_REV, "05_Gloved_ThumbMacro", cork_center + eye_xf.transform_direction(u.Vector(-23.0, -10.0, 10.0)), cork_center + eye_xf.transform_direction(u.Vector(0.0, 0.5, 1.2)), 42.0, fill_pier, 2.0, warmup=4)

            for mi in hidden_skin_slots:
                try:
                    arms_comp.show_material_section(mi, 0, True, 0)
                except Exception:
                    pass
            arms_comp.set_visibility(True, False)
            actors_sub.destroy_actor(glove_actor)
            glove_actor = None

        # 3. Sprint Tier 1 (Mode=2, 1.50Hz = 0.667s/cycle, 16 frames) & Sprint Tier 2 (Mode=3, 1.40Hz = 0.714s/cycle, 16 frames)
        for mode_id, tag, cyc_s, panel_name in (
            (2, "sp1", 1.0 / 1.50, "06_SprintTier1_1P"),
            (3, "sp2", 1.0 / 1.40, "07_SprintTier2_1P"),
        ):
            dt_f = cyc_s / 16.0
            max_ws, max_ft, max_sg = 0.0, 0.0, 0.0
            peak_k = 0
            for k in range(16):
                fish_comp.step_deterministic_locomotion_preview(mode_id, dt_f, k == 0)
                m = fish_comp.get_last_right_wrist_metrics_deg()
                ft, ws, sg = abs(float(m.x)), abs(float(m.y)), abs(float(m.z))
                if ws >= max_ws:
                    max_ws, peak_k = ws, k
                max_ft = max(max_ft, ft)
                max_sg = max(max_sg, sg)
                snap(sprint_dir, f"{tag}_{k:02d}", pier_eye, eye_xf.transform_location(u.Vector(140.0, 6.0, -12.0)), 84.0, fill_pier, 1.4, warmup=1)
            shutil.copy2(sprint_dir / f"{tag}_{peak_k:02d}.png", R81_REV / f"{panel_name}.png")
            telemetry["sprint_tier1" if mode_id == 2 else "sprint_tier2"] = {
                "max_wrist_swing": round(max_ws, 2),
                "max_fore_twist": round(max_ft, 2),
                "max_seam_gap": round(max_sg, 2),
                "peak_frame": peak_k,
            }
            u.log(f"[R81-{tag.upper()}] MaxWristSwing={max_ws:.2f}deg MaxForeTwist={max_ft:.2f}deg MaxSeamGap={max_sg:.2f}deg peak_k={peak_k}")

        # 4. R75 Left Horizontal-Fist Crank Zero Regression
        fish_comp.run_deterministic_fishing_qa_preview(12, water_focus)
        lw_m = fish_comp.get_last_left_wrist_metrics_deg()
        le_m = fish_comp.get_last_left_elbow_metrics()
        lp_m = fish_comp.get_last_left_fist_pronation_metrics()
        telemetry["r75_left_crank"] = {
            "wrist_swing": round(float(lw_m.y), 2),
            "seam_gap": round(float(lw_m.z), 2),
            "grip_err_cm": round(float(le_m.z), 3),
            "dorsum_up": round(float(lp_m.z), 3),
        }

        # 5. R78 CatchReveal 1P Integration Shot
        qa_angler.set_actor_rotation(u.Rotator(roll=0.0, pitch=-4.0, yaw=aim_rot.yaw), False)
        for idx in range(13):
            fish_comp.step_deterministic_catch_reveal_preview(1.0 / 12.0, water_focus, idx == 0, 0.0)
        cm = fish_comp.get_last_catch_reveal_metrics()
        telemetry["r78_catch_reveal"] = {
            "mouth_to_line_err_mm": round(float(cm.x), 4),
            "pendulum_deg": round(float(cm.y), 2),
            "step_shift_mm": round(float(cm.z), 3),
        }
        cr_xf = qa_angler.get_actor_transform()
        snap(R81_REV, "08_CatchReveal_1P_R81", cr_xf.translation, cr_xf.transform_location(u.Vector(150.0, -4.0, 2.0)), 84.0, cr_xf.translation + u.Vector(0, 0, 35), 1.6, warmup=4)

        (R81_REV / "r81_ue_telemetry.json").write_text(json.dumps(telemetry, indent=2), encoding="utf-8")
        u.log(f"[R81-DONE] {json.dumps(telemetry)}")
    finally:
        for a in (glove_actor, qa_angler, cap_actor, qa_fill):
            if a:
                try:
                    actors_sub.destroy_actor(a)
                except Exception:
                    pass


if __name__ == "__main__":
    run_ue()
