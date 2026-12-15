"""Step 9: Dual-mode UE 5.8 D3D12 Real-GPU Visual QA for M16A2 Dawn Verdict:
  Mode 1 (Inside UnrealEditor-Cmd.exe -AllowCommandletRendering -d3d12):
    - Audits all 7 Non-Nanite VFX meshes & 2 streaming VFX textures -> wave_qa_d3d12_receipt.json
    - Captures 6 hero Purification Wave shots + 16 animated GIF frames + 6 Weapon Vent State shots
      to F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/D3D12_WaveQA_Raw/
  Mode 2 (System Python --compose):
    - Composes Sheet8_PurificationWave_AAA_D3D12_QA.png (3x2),
      Sheet9_WeaponVentStates_D3D12_QA.png (3x2), and
      M16Dawn_PurificationWave_D3D12_Preview.gif (16 frames)!
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M16DawnVerdict_20261214")
SHOT_DIR = REV_DIR / "D3D12_WaveQA_Raw"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")

WAVE_PANELS = [
    ("wave_panel_0.png", "1. t=0.07s Ignition Starburst + Core Flash"),
    ("wave_panel_1.png", "2. t=0.22s Razor Shockwave Blade + Expanding Dome"),
    ("wave_panel_2.png", "3. t=0.48s Peak 3.5m Wave + Gold-Emerald Ally Heal Halo"),
    ("wave_panel_3.png", "4. t=0.92s Ember-Burn Dissolve Tail + Cathedral Shafts"),
    ("wave_panel_4.png", "5. t=0.46s Overhead 3.5m Covenant Mandala (Exact Radius)"),
    ("wave_panel_5.png", "6. t=0.44s Combat Eye-Height View (5.8m Back)"),
]

VENT_PANELS = [
    ("vent_panel_0.png", "1. 0-Stack Neutral (Baseline Honey-Amber)"),
    ("vent_panel_1.png", "2. 3-Stack Charging (Brightening Molten Gold)"),
    ("vent_panel_2.png", "3. 5-Stack READY (Dazzling Gold Vents + 3D Plumes!)"),
    ("vent_panel_3.png", "4. 10s COOLDOWN (Visibly Dimmed Dormant Vents)"),
    ("vent_panel_4.png", "5. 1P Hip-Fire READY (Radiant Vents Clear In-Hand)"),
    ("vent_panel_5.png", "6. 1P ADS READY (Anti-Glare Sightline Protection)"),
]


def compose_sheets():
    from PIL import Image, ImageDraw, ImageFont

    def get_font(sz: int):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    f_title = get_font(24)
    f_label = get_font(17)

    def build_grid(panels, title: str, out_path: Path):
        pw, ph, hdr, pad, top = 800, 500, 34, 12, 48
        sheet = Image.new("RGB", (pw * 3 + pad * 4, top + (ph + hdr) * 2 + pad * 3), (12, 14, 19))
        dr = ImageDraw.Draw(sheet)
        dr.text((pad, 10), title, fill=(255, 214, 96), font=f_title)
        for i, (fname, lbl) in enumerate(panels):
            col, row = i % 3, i // 3
            x = pad + col * (pw + pad)
            y = top + pad + row * (ph + hdr + pad)
            dr.rectangle([x, y, x + pw, y + hdr], fill=(24, 27, 35))
            dr.text((x + 10, y + 7), lbl, fill=(242, 232, 198), font=f_label)
            p = SHOT_DIR / fname
            if p.exists():
                im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
                sheet.paste(im, (x, y + hdr))
            else:
                dr.rectangle([x, y + hdr, x + pw, y + hdr + ph], fill=(70, 20, 20))
        sheet.save(out_path)
        print(f"SAVED_SHEET: {out_path}")

    build_grid(
        WAVE_PANELS,
        "M16A2 Dawn Verdict — AAA 3.5m Radiant Purification Wave (UE 5.8 D3D12 Real-GPU Multi-Phase QA)",
        REV_DIR / "Sheet8_PurificationWave_AAA_D3D12_QA.png",
    )
    build_grid(
        VENT_PANELS,
        "M16A2 Dawn Verdict — Weapon Cooling Vent Visual States (Ready Blaze vs Cooldown Dim + 1P ADS Anti-Glare)",
        REV_DIR / "Sheet9_WeaponVentStates_D3D12_QA.png",
    )

    # Compose 16-frame animated D3D12 GIF
    gif_frames = []
    for f_i in range(16):
        p = SHOT_DIR / f"wave_gif_{f_i:02d}.png"
        if not p.exists():
            continue
        age = 0.04 + f_i * (1.28 / 15.0)
        im = Image.open(p).convert("RGB").resize((640, 400), Image.Resampling.LANCZOS)
        dr = ImageDraw.Draw(im)
        dr.rectangle([8, 8, 330, 34], fill=(10, 12, 16))
        dr.text((14, 12), f"Radiant Purification Wave  t={age:.2f}s / 1.42s", fill=(255, 218, 108), font=get_font(14))
        gif_frames.append(im)
    if gif_frames:
        gif_path = REV_DIR / "M16Dawn_PurificationWave_D3D12_Preview.gif"
        gif_frames[0].save(gif_path, save_all=True, append_images=gif_frames[1:], duration=85, loop=0, optimize=True)
        print(f"SAVED_WAVE_GIF: {gif_path} ({len(gif_frames)} frames)")


def run_ue_d3d12():
    import unreal as u

    DV_GAME = "/Game/Weapons/M16A2/DawnVerdict_20261214"
    VFX_MESH = f"{DV_GAME}/VFX/Meshes"
    VFX_MAT = f"{DV_GAME}/VFX/Materials"

    REV_DIR.mkdir(parents=True, exist_ok=True)
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)

    ES = u.get_editor_subsystem(u.EditorActorSubsystem)
    LS = u.get_editor_subsystem(u.LevelEditorSubsystem)
    R = u.RenderingLibrary
    M = u.MathLibrary

    def ease_out_cubic(x: float) -> float:
        t = 1.0 - max(0.0, min(1.0, x))
        return 1.0 - t * t * t

    def smoothstep(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-6)))
        return t * t * (3.0 - 2.0 * t)

    LS.new_level("/Temp/M16DawnWaveQA")
    world = u.UnrealEditorSubsystem().get_editor_world()
    u.SystemLibrary.execute_console_command(world, "r.ForceAllMeshLods 0")

    # 1. Asset Audit
    report = {"meshes": {}, "textures": {}, "all_ok": True}
    for nm in ("SM_M16Dawn_WaveDome", "SM_M16Dawn_WaveSigil", "SM_M16Dawn_WaveShockRing",
               "SM_M16Dawn_WaveCurtain", "SM_M16Dawn_WaveCore", "SM_M16Dawn_HealHalo", "SM_M16Dawn_VentRadiance"):
        sm = u.load_asset(f"{VFX_MESH}/{nm}")
        nanite_on = False
        try:
            nanite_on = bool(sm.get_editor_property("nanite_settings").enabled)
        except Exception:
            pass
        report["meshes"][nm] = {"loaded": sm is not None, "nanite_enabled": nanite_on}
        if sm is None or nanite_on:
            report["all_ok"] = False
    for nm in ("T_M16Dawn_SacredSigil_2K", "T_M16Dawn_WaveNoise_1K"):
        tx = u.load_asset(f"{DV_GAME}/VFX/Textures/{nm}")
        ns = bool(tx.get_editor_property("never_stream")) if tx else True
        report["textures"][nm] = {"loaded": tx is not None, "never_stream": ns}
        if tx is None or ns:
            report["all_ok"] = False
    (PROD_DIR / "wave_qa_d3d12_receipt.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"WAVE_ASSET_AUDIT: {json.dumps(report)}")

    # Shared SceneCapture2D rig (exact proven step7 settings!)
    rt_hero = R.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    rt_gif  = R.create_render_target2d(world, 640, 400, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = ES.spawn_actor_from_class(u.SceneCapture2D, u.Vector(500, 400, 300), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt_hero)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    pps = cap.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", 0.25)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.58)
    cap.set_editor_property("post_process_settings", pps)
    cap.set_editor_property("post_process_blend_weight", 1.0)

    def snap(fname: str, eye: u.Vector, tgt: u.Vector, up: u.Vector, fov: float, use_gif_rt: bool = False):
        cur_rt = rt_gif if use_gif_rt else rt_hero
        cap.set_editor_property("texture_target", cur_rt)
        fwd = (tgt - eye).normal()
        rot = M.make_rot_from_xz(fwd, up.normal())
        cap_actor.set_actor_location_and_rotation(eye, rot, False, True)
        cap.set_editor_property("fov_angle", float(fov))
        u.AutomationLibrary.finish_loading_before_screenshot()
        cap.capture_scene()
        cap.capture_scene()
        R.export_render_target(world, cur_rt, str(SHOT_DIR), fname)
        u.log(f"SNAP_OK: {fname}")

    def spawn_sm(mesh_path: str, loc: u.Vector, scale: u.Vector, mat_path: str | None = None):
        act = ES.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        smc = act.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(u.load_asset(mesh_path))
        smc.set_cast_shadow(False)
        smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        act.set_actor_scale3d(scale)
        mid = smc.create_dynamic_material_instance(0, u.load_asset(mat_path)) if mat_path else None
        return act, smc, mid

    # ─── PART A: AAA 3.5m Radiant Purification Wave Multi-Phase QA ───
    cube_sm = u.load_asset("/Engine/BasicShapes/Cube.Cube")
    cyl_sm = u.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")

    wave_actors = []
    def add_matte(sm, loc, scale, col):
        a = ES.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        smc.set_cast_shadow(False)
        mid = smc.create_dynamic_material_instance(0, base_mat)
        mid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))
        a.set_actor_scale3d(scale)
        wave_actors.append(a)
        return a

    # Atmospheric dark slate battleground (floor + backdrop walls)
    add_matte(cube_sm, u.Vector(0, 0, -50), u.Vector(22.0, 22.0, 1.0), (0.045, 0.050, 0.062))
    add_matte(cube_sm, u.Vector(-950, 0, 420), u.Vector(0.5, 26.0, 14.0), (0.014, 0.017, 0.026))
    add_matte(cube_sm, u.Vector(0, -950, 420), u.Vector(26.0, 0.5, 14.0), (0.014, 0.017, 0.026))
    # 4 exact 3.5m (350cm) radius reference markers!
    for px, py in ((350, 0), (-350, 0), (0, 350), (0, -350)):
        add_matte(cyl_sm, u.Vector(px, py, 18), u.Vector(0.11, 0.11, 0.36), (0.32, 0.28, 0.22))
    # Friendly unit silhouette standing at (150, -165) (~2.23m from center, inside 3.5m wave) to showcase Gold-Emerald Ally Heal Halo!
    add_matte(cyl_sm, u.Vector(150, -165, 78), u.Vector(0.36, 0.36, 1.56), (0.17, 0.20, 0.25))

    dir_l = ES.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(-42, 35, 0))
    dir_l.light_component.set_intensity(1.4)
    dir_l.light_component.set_light_color(u.LinearColor(0.62, 0.72, 0.92, 1.0))
    dir_l.light_component.set_cast_shadows(False)
    wave_actors.append(dir_l)

    impact = u.Vector(0, 0, 110)
    ground = u.Vector(0, 0, 3)
    ally_ground = u.Vector(150, -165, 3)

    core_a, core_c, core_m = spawn_sm(f"{VFX_MESH}/SM_M16Dawn_WaveCore", impact, u.Vector(0.32), f"{VFX_MAT}/M_M16Dawn_WaveCore")
    ring_a, ring_c, ring_m = spawn_sm(f"{VFX_MESH}/SM_M16Dawn_WaveShockRing", ground + u.Vector(0, 0, 18), u.Vector(0.28), f"{VFX_MAT}/M_M16Dawn_WaveShockRing")
    dome_a, dome_c, dome_m = spawn_sm(f"{VFX_MESH}/SM_M16Dawn_WaveDome", ground, u.Vector(0.35), f"{VFX_MAT}/M_M16Dawn_WaveDome")
    sig_a,  sig_c,  sig_m  = spawn_sm(f"{VFX_MESH}/SM_M16Dawn_WaveSigil", ground + u.Vector(0, 0, 2), u.Vector(3.5, 3.5, 1.0), f"{VFX_MAT}/M_M16Dawn_WaveSigil")
    curt_a, curt_c, curt_m = spawn_sm(f"{VFX_MESH}/SM_M16Dawn_WaveCurtain", ground, u.Vector(3.5, 3.5, 0.35), f"{VFX_MAT}/M_M16Dawn_WaveCurtain")
    heal_a, heal_c, heal_m = spawn_sm(f"{VFX_MESH}/SM_M16Dawn_HealHalo", ally_ground, u.Vector(1.0, 1.0, 1.0), f"{VFX_MAT}/M_M16Dawn_HealHalo")

    pl_a = ES.spawn_actor_from_class(u.PointLight, impact + u.Vector(0, 0, 45), u.Rotator(0, 0, 0))
    plc = pl_a.point_light_component
    plc.set_intensity_units(u.LightUnits.UNITLESS)
    plc.set_editor_property("use_inverse_squared_falloff", False)
    plc.set_light_falloff_exponent(6.8)
    plc.set_cast_shadows(False)
    plc.set_light_color(u.LinearColor(1.0, 0.74, 0.24, 1.0))
    plc.set_attenuation_radius(560.0)
    plc.set_intensity(320.0)
    wave_actors.extend([core_a, ring_a, dome_a, sig_a, curt_a, heal_a, pl_a])

    def apply_wave_age(age: float):
        core_t = max(0.0, min(1.0, age / 0.36))
        core_c.set_visibility(core_t < 1.0)
        if core_t < 1.0:
            sc = 0.32 + (2.05 - 0.32) * ease_out_cubic(core_t)
            core_a.set_actor_scale3d(u.Vector(sc, sc, sc))
            core_a.set_actor_rotation(u.Rotator(0, 0, age * 145.0), False)
            core_m.set_scalar_parameter_value("Fade", smoothstep(0.0, 0.04, age) * (1.0 - smoothstep(0.14, 0.36, age)))

        ring_t = max(0.0, min(1.0, (age - 0.02) / 0.42))
        ring_c.set_visibility(age >= 0.02 and ring_t < 1.0)
        if age >= 0.02 and ring_t < 1.0:
            r = 0.28 + (3.62 - 0.28) * ease_out_cubic(ring_t)
            zs = 1.60 + (0.95 - 1.60) * ring_t
            ring_a.set_actor_scale3d(u.Vector(r, r, zs))
            ring_a.set_actor_rotation(u.Rotator(0, 0, age * 65.0), False)
            ring_m.set_scalar_parameter_value("Fade", smoothstep(0.02, 0.06, age) * (1.0 - smoothstep(0.26, 0.44, age)))

        exp_t = max(0.0, min(1.0, (age - 0.03) / 0.49))
        dsc = 0.35 + (3.50 - 0.35) * ease_out_cubic(exp_t)
        dome_a.set_actor_scale3d(u.Vector(dsc, dsc, dsc))
        dome_a.set_actor_rotation(u.Rotator(0, 0, age * 18.0), False)
        dome_m.set_scalar_parameter_value("WaveProgress", exp_t)
        dome_m.set_scalar_parameter_value("Fade", smoothstep(0.03, 0.12, age) * (1.0 - smoothstep(1.04, 1.38, age)))
        dome_m.set_scalar_parameter_value("Dissolve", max(0.0, min(1.0, (age - 0.86) / 0.52)))

        shock_t = ease_out_cubic(max(0.0, min(1.0, (age - 0.02) / 0.46)))
        sig_m.set_scalar_parameter_value("ShockProgress", shock_t)
        sig_m.set_scalar_parameter_value("Fade", smoothstep(0.02, 0.09, age) * (1.0 - smoothstep(1.06, 1.40, age)))
        sig_m.set_scalar_parameter_value("Dissolve", max(0.0, min(1.0, (age - 0.90) / 0.50)))

        curt_in = ease_out_cubic(max(0.0, min(1.0, (age - 0.12) / 0.34)))
        cz = 0.35 + (2.55 - 0.35) * curt_in
        curt_a.set_actor_scale3d(u.Vector(3.50, 3.50, cz))
        curt_m.set_scalar_parameter_value("Fade", smoothstep(0.12, 0.28, age) * (1.0 - smoothstep(0.92, 1.28, age)))
        curt_m.set_scalar_parameter_value("Dissolve", max(0.0, min(1.0, (age - 0.82) / 0.46)))

        ht = max(0.0, min(1.0, (age - 0.04) / 0.92))
        heal_c.set_visibility(ht < 1.0)
        if ht < 1.0:
            heal_a.set_actor_rotation(u.Rotator(0, 0, age * 95.0), False)
            heal_m.set_scalar_parameter_value("HealProgress", ease_out_cubic(ht))
            heal_m.set_scalar_parameter_value("Fade", smoothstep(0.04, 0.14, age) * (1.0 - smoothstep(0.62, 0.96, age)))

        lt = max(0.0, min(1.0, age / 0.68))
        peak = smoothstep(0.0, 0.04, age) * ((1.0 - lt) ** 1.85)
        plc.set_intensity(320.0 * peak)

    cam_hero = u.Vector(740, 550, 410)
    tgt_hero = u.Vector(0, 0, 105)
    z_up = u.Vector(0, 0, 1)

    wave_shots = [
        ("wave_panel_0.png", 0.07, cam_hero, tgt_hero, z_up, 48.0),
        ("wave_panel_1.png", 0.22, cam_hero, tgt_hero, z_up, 48.0),
        ("wave_panel_2.png", 0.48, cam_hero, tgt_hero, z_up, 48.0),
        ("wave_panel_3.png", 0.92, cam_hero, tgt_hero, z_up, 48.0),
        ("wave_panel_4.png", 0.46, u.Vector(0, 0, 920), u.Vector(0, 0, 0), u.Vector(1, 0, 0), 46.0),
        ("wave_panel_5.png", 0.44, u.Vector(560, 160, 165), u.Vector(0, 20, 120), z_up, 54.0),
    ]
    for fn, age, eye, tgt, up, fov in wave_shots:
        apply_wave_age(age)
        snap(fn, eye, tgt, up, fov, False)

    for f_i in range(16):
        age = 0.04 + f_i * (1.28 / 15.0)
        apply_wave_age(age)
        snap(f"wave_gif_{f_i:02d}.png", cam_hero, tgt_hero, z_up, 48.0, True)

    for a in wave_actors:
        ES.destroy_actor(a)

    # ─── PART B: Weapon Cooling Vent Visual States QA (Sheet 9) ───
    vent_actors = []
    sk_mesh = u.load_asset(f"{DV_GAME}/SK_M16_DawnVerdict_Manny.SK_M16_DawnVerdict_Manny")
    vent_sm = u.load_asset(f"{VFX_MESH}/SM_M16Dawn_VentRadiance")
    vent_mat = u.load_asset(f"{VFX_MAT}/M_M16Dawn_VentRadiance")

    def add_studio(loc, scale, col):
        a = ES.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(cube_sm)
        smc.set_cast_shadow(False)
        mid = smc.create_dynamic_material_instance(0, base_mat)
        mid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))
        a.set_actor_scale3d(scale)
        vent_actors.append(a)

    # Subtle dark slate backdrop sphere/box around rifle so glowing vents read crisply from all angles!
    add_studio(u.Vector(0, 0, -140), u.Vector(16, 16, 0.5), (0.020, 0.024, 0.032))
    add_studio(u.Vector(0, 260, 40), u.Vector(16, 0.5, 10), (0.016, 0.020, 0.028))
    add_studio(u.Vector(0, -260, 40), u.Vector(16, 0.5, 10), (0.016, 0.020, 0.028))
    add_studio(u.Vector(-260, 0, 40), u.Vector(0.5, 16, 10), (0.016, 0.020, 0.028))
    add_studio(u.Vector(260, 0, 40), u.Vector(0.5, 16, 10), (0.016, 0.020, 0.028))

    k1 = ES.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 300), u.Rotator(-32, -135, 0))
    k1.light_component.set_intensity(1.85)
    k1.light_component.set_light_color(u.LinearColor(0.95, 0.94, 0.92, 1.0))
    k1.light_component.set_cast_shadows(False)
    vent_actors.append(k1)

    gun = ES.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    skc = gun.skeletal_mesh_component
    skc.set_skeletal_mesh_asset(sk_mesh)
    skc.set_forced_lod(1)
    idle_anim = u.load_asset("/Game/Weapons/M16A2/Gameplay20260919/Animations/A_M16_idle")
    if idle_anim:
        skc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        skc.override_animation_data(idle_anim, False, False, 0.0, 0.0)
        skc.set_position(0.0, False)
        skc.set_update_animation_in_editor(True)
    u.AutomationLibrary.finish_loading_before_screenshot()

    slot_names = [str(m.material_slot_name) for m in sk_mesh.materials]
    for i, sn in enumerate(slot_names):
        if "Manny" in sn or "Skin" in sn:
            skc.show_material_section(i, 0, False, 0)
    vent_actors.append(gun)

    idx_crys = skc.get_material_index("M_M16Dawn_Crystal")
    idx_emit = skc.get_material_index("M_M16Dawn_Emissive")
    mid_crys = skc.create_dynamic_material_instance(idx_crys, skc.get_material(idx_crys))
    mid_emit = skc.create_dynamic_material_instance(idx_emit, skc.get_material(idx_emit))

    # Attach SM_M16Dawn_VentRadiance to WPN_root with exact automatic socket-scale compensation!
    vent_a = ES.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    vent_c = vent_a.static_mesh_component
    vent_c.set_mobility(u.ComponentMobility.MOVABLE)
    vent_c.set_static_mesh(vent_sm)
    vent_c.set_cast_shadow(False)
    vent_c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    vent_mid = vent_c.create_dynamic_material_instance(0, vent_mat)
    vent_a.attach_to_component(skc, "WPN_root", u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_RELATIVE, False)
    wpn_s = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT).scale3d
    max_s = max(abs(wpn_s.x), abs(wpn_s.y), abs(wpn_s.z))
    inv_s = (1.0 / max_s) if max_s > 10.0 else 1.0
    u.log(f"WPN_ROOT_SCALE: {wpn_s} -> VentRadiance InvS={inv_s}")
    vent_a.set_actor_relative_location(u.Vector(0, 0, 0), False, False)
    vent_a.set_actor_relative_rotation(u.Rotator(0, 0, 0), False, False)
    vent_a.set_actor_relative_scale3d(u.Vector(inv_s, inv_s, inv_s))
    vent_actors.append(vent_a)

    # Exact rifle basis from posed bones (proven in step7!)
    p_muzzle = skc.get_socket_location("WPN_M16Muzzle")
    p_stock  = skc.get_socket_location("WPN_M16Stock")
    p_rear   = skc.get_socket_location("WPN_RearSight")
    p_root   = skc.get_socket_location("WPN_root")
    v_fwd   = (p_muzzle - p_stock).normal()
    v_right = (p_rear - p_root).normal().cross(v_fwd).normal()
    v_left  = v_right * -1.0
    v_up    = v_fwd.cross(v_right).normal()

    p_macro = p_root + v_fwd * 29.0 + v_up * 7.5
    left_eye = p_macro + v_left * 76.0 + v_fwd * 10.0 + v_up * 8.0
    hip_eye  = p_root - v_fwd * 40.0 + v_right * 14.0 + v_up * 19.0
    hip_tgt  = p_root + v_fwd * 32.0 + v_up * 7.0
    ads_eye  = p_rear - v_fwd * 22.0 + v_up * 0.4
    ads_tgt  = p_muzzle + v_up * 9.5

    # Soft fill light near left side of rifle so ivory ceramic & gold filigree look crisp alongside vent glow
    k2 = ES.spawn_actor_from_class(u.PointLight, p_macro + v_left * 65.0 + v_up * 35.0, u.Rotator(0, 0, 0))
    k2.point_light_component.set_intensity(65.0)
    k2.point_light_component.set_attenuation_radius(280.0)
    k2.point_light_component.set_cast_shadows(False)
    vent_actors.append(k2)

    vent_cfgs = [
        ("vent_panel_0.png", 0.18, 0.0, 0.0, 1.0,  0.0,  left_eye, p_macro, v_up, 28.0),
        ("vent_panel_1.png", 0.61, 0.0, 0.1, 1.0,  0.0,  left_eye, p_macro, v_up, 28.0),
        ("vent_panel_2.png", 1.00, 0.0, 0.2, 1.0,  1.0,  left_eye, p_macro, v_up, 28.0),
        ("vent_panel_3.png", 0.18, 1.0, 0.0, 1.0,  0.0,  left_eye, p_macro, v_up, 28.0),
        ("vent_panel_4.png", 1.00, 0.0, 0.1, 1.0,  1.0,  hip_eye,  hip_tgt, v_up, 42.0),
        ("vent_panel_5.png", 1.00, 0.0, 0.0, 0.42, 0.28, ads_eye,  ads_tgt, v_up, 34.0),
    ]
    for fn, rdy, cd, sg, ads_m, v_int, eye, tgt, up, fov in vent_cfgs:
        for mm in (mid_crys, mid_emit):
            mm.set_scalar_parameter_value("DawnReadyGlow", rdy)
            mm.set_scalar_parameter_value("DawnCooldownDim", cd)
            mm.set_scalar_parameter_value("DawnSurge", sg)
            mm.set_scalar_parameter_value("AdsDim", ads_m)
        vent_c.set_visibility(v_int > 0.01)
        vent_mid.set_scalar_parameter_value("ReadyIntensity", v_int)
        vent_mid.set_scalar_parameter_value("AdsDim", ads_m)
        snap(fn, eye, tgt, up, fov, False)

    for a in vent_actors + [cap_actor]:
        ES.destroy_actor(a)
    u.log("STEP9_D3D12_QA_ALL_COMPLETE")


if __name__ == "__main__":
    try:
        if "--compose" in sys.argv:
            compose_sheets()
        else:
            run_ue_d3d12()
    except Exception:
        print(traceback.format_exc())
        raise
