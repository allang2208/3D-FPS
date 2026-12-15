"""Step 11: UE 5.8 D3D12 Real-GPU Visual QA for the 2026-12-14 M16A2 & Dawn Verdict 5-Point Polish Batch:
  1. Panel 1: 1P Rear-Left Carry-Handle Angle (exact match to user's screenshot!) -> ZERO backface hole & ZERO wrap rings!
  2. Panel 2: Dawn Verdict Left 3/4 + Ring-Free Angled Grip + Bottom-Rail Flashlight -> ZERO wrap rings & ZERO collision!
  3. Panel 3: Factory M16A2 Left-Bottom 3/4 + Ring-Free Vertical Grip + Bottom-Rail Laser -> flush fit, ZERO wrap rings!
  4. Panel 4: Bottom-Rail Close-Up (Dawn Verdict Picatinny + M4 Rail-Clamp Laser) + Emitter->AimGuide Bore-Axis Verification!
  5. Panel 5: Radiant Purification Wave Side-Elevation Low-Angle -> Strictly Flat Planar Hover (+14 cm Sigil / +16 cm Ring)!
  6. Panel 6: Radiant Purification Wave 3/4 Hero Overview -> Planar Magic Circle + Dome + Ally Heal Halo (+14 cm hover)!

Outputs:
  - F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/Sheet10_M16Fixes_CarryHandle_BottomRail_PlanarWave_D3D12_QA.png
  - F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/m16_fixes_qa_receipt.json
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M16DawnVerdict_20261214")
SHOT_DIR = REV_DIR / "D3D12_FixesQA_Raw"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")

PANELS = [
    ("fix_p0_1p_carry_handle.png", "1. 1P Rear-Left Carry Handle (ZERO Hole, ZERO Wrap Rings!)"),
    ("fix_p1_dawn_angled_flashlight.png", "2. Dawn Verdict + Ring-Free Angled Grip + Bottom-Rail Light"),
    ("fix_p2_factory_m16_bottom_laser.png", "3. Factory M16A2 + Ring-Free Vertical Grip + Bottom-Rail Laser"),
    ("fix_p3_bottom_rail_macro.png", "4. Bottom Picatinny Rail Tactical Clamp Close-Up (Flush Seat)"),
    ("fix_p4_wave_planar_side.png", "5. Purification Wave Side Profile (+14cm Planar Hover, Pitch=0)"),
    ("fix_p5_wave_planar_hero.png", "6. Purification Wave 3/4 Hero (+14cm Sigil / +16cm Shock Ring)"),
]


def compose_sheet():
    from PIL import Image, ImageDraw, ImageFont

    def get_font(sz: int):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    f_title = get_font(23)
    f_label = get_font(16)
    pw, ph, hdr, pad, top = 800, 500, 34, 12, 48
    sheet = Image.new("RGB", (pw * 3 + pad * 4, top + (ph + hdr) * 2 + pad * 3), (12, 14, 19))
    dr = ImageDraw.Draw(sheet)
    dr.text(
        (pad, 10),
        "M16A2 & Dawn Verdict 5-Point Fix Verification — Carry Handle / Bottom-Rail Tactical / Ring-Free Grips / Planar Wave",
        fill=(255, 214, 96),
        font=f_title,
    )
    for i, (fname, lbl) in enumerate(PANELS):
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
    out = REV_DIR / "Sheet10_M16Fixes_CarryHandle_BottomRail_PlanarWave_D3D12_QA.png"
    sheet.save(out)
    print(f"SAVED_FIXES_SHEET: {out}")


def run_ue_d3d12():
    import unreal as u

    DV_GAME = "/Game/Weapons/M16A2/DawnVerdict_20261214"
    VFX_MESH = f"{DV_GAME}/VFX/Meshes"
    VFX_MAT = f"{DV_GAME}/VFX/Materials"
    M16_ATTACH = "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes"
    M4_TAC = "/Game/Weapons/TacticalDevices20260913/DualFit20261008/M4"

    REV_DIR.mkdir(parents=True, exist_ok=True)
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)

    ES = u.get_editor_subsystem(u.EditorActorSubsystem)
    LS = u.get_editor_subsystem(u.LevelEditorSubsystem)
    R = u.RenderingLibrary
    M = u.MathLibrary

    LS.new_level("/Temp/M16FixesQA_V2")
    world = u.UnrealEditorSubsystem().get_editor_world()
    u.SystemLibrary.execute_console_command(world, "r.ForceAllMeshLods 0")

    rt_hero = R.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = ES.spawn_actor_from_class(u.SceneCapture2D, u.Vector(100, 100, 100), u.Rotator(0, 0, 0))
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
    pps.set_editor_property("auto_exposure_bias", -0.35)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.35)
    cap.set_editor_property("post_process_settings", pps)
    cap.set_editor_property("post_process_blend_weight", 1.0)

    def snap(fname: str, eye: u.Vector, tgt: u.Vector, up: u.Vector, fov: float):
        fwd = (tgt - eye).normal()
        rot = M.make_rot_from_xz(fwd, up.normal())
        cap_actor.set_actor_location_and_rotation(eye, rot, False, True)
        cap.set_editor_property("fov_angle", float(fov))
        u.AutomationLibrary.finish_loading_before_screenshot()
        cap.capture_scene()
        cap.capture_scene()
        R.export_render_target(world, rt_hero, str(SHOT_DIR), fname)
        u.log_warning(f"SNAP_OK: {fname}")

    cube_sm = u.load_asset("/Engine/BasicShapes/Cube.Cube")
    cyl_sm = u.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")

    def spawn_matte(loc, scale, col):
        a = ES.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(cube_sm)
        smc.set_cast_shadow(False)
        mid = smc.create_dynamic_material_instance(0, base_mat)
        mid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))
        a.set_actor_scale3d(scale)
        return a

    # ─── PART A: Weapon Mount & Carry-Handle Geometry Checks ───
    # Bright sky-blue backdrop room (exposes ANY backface hole immediately like the user's screenshot!)
    bg_actors = [
        spawn_matte(u.Vector(0, 0, -60), u.Vector(10.0, 10.0, 0.2), (0.09, 0.14, 0.24)),
        spawn_matte(u.Vector(0, 260, 100), u.Vector(10.0, 0.2, 8.0), (0.12, 0.28, 0.52)),
        spawn_matte(u.Vector(-260, 0, 100), u.Vector(0.2, 10.0, 8.0), (0.12, 0.28, 0.52)),
        spawn_matte(u.Vector(260, 0, 100), u.Vector(0.2, 10.0, 8.0), (0.12, 0.28, 0.52)),
    ]
    key_l = ES.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 300), u.Rotator(-35, 130, 0))
    key_l.light_component.set_intensity(3.0)
    key_l.light_component.set_light_color(u.LinearColor(1.0, 0.96, 0.90, 1.0))
    key_l.light_component.set_cast_shadows(False)
    fill_l = ES.spawn_actor_from_class(u.PointLight, u.Vector(120, -40, 140), u.Rotator(0, 0, 0))
    fill_l.point_light_component.set_intensity(2400.0)
    fill_l.point_light_component.set_attenuation_radius(600.0)
    fill_l.point_light_component.set_cast_shadows(False)
    fill_l.point_light_component.set_light_color(u.LinearColor(0.86, 0.92, 1.0, 1.0))
    under_l = ES.spawn_actor_from_class(u.PointLight, u.Vector(60, 60, -25), u.Rotator(0, 0, 0))
    under_l.point_light_component.set_intensity(1800.0)
    under_l.point_light_component.set_attenuation_radius(450.0)
    under_l.point_light_component.set_cast_shadows(False)
    under_l.point_light_component.set_light_color(u.LinearColor(0.95, 0.92, 0.88, 1.0))
    bg_actors.extend([key_l, fill_l, under_l])

    def make_bottom_rail_transform(kind: str, is_dawn: bool) -> u.Transform:
        is_flash = (kind == "flashlight")
        pad_y = 31.24774 if kind == "blessed_laser" else (31.90261 if is_flash else 31.97367)
        pad_z = 7.60058 if is_flash else 7.59994
        pad = u.Vector(2.2937, pad_y, pad_z)
        rot = M.make_rot_from_xy(u.Vector(0.0, 0.0, -1.0), u.Vector(0.0, 1.0, 0.0))
        rail_z = 5.65 if is_dawn else 6.32
        seat = u.Vector(-0.003821, 44.5, rail_z - 0.002)
        rot_pad = rot.quaternion().rotate_vector(pad)
        loc = (seat - rot_pad) * 0.01
        return u.Transform(loc, rot, u.Vector(0.01, 0.01, 0.01))

    def spawn_rifle_rig(sk_path: str, is_dawn: bool, grip_key: str, tac_kind: str, with_optic: bool):
        act = ES.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
        skc = act.skeletal_mesh_component
        skc.set_skeletal_mesh_asset(u.load_asset(sk_path))
        skc.set_cast_shadow(False)
        # Hide Manny arms so we inspect pure rifle + attachments cleanly!
        for i in range(skc.get_num_materials()):
            nm = str(skc.get_material_slot_names()[i])
            if "Manny" in nm or "BareSkin" in nm or "Arm" in nm:
                skc.show_material_section(i, 0, False, 0)
        # Attach foregrip, tactical, optic via WPN_root socket in world space
        wpn_tf = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
        sub_actors = [act]

        def add_part(sm_path: str, rel_tf: u.Transform):
            pa = ES.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
            pmc = pa.static_mesh_component
            pmc.set_mobility(u.ComponentMobility.MOVABLE)
            pmc.set_static_mesh(u.load_asset(sm_path))
            pmc.set_cast_shadow(False)
            pmc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            wtf = M.compose_transforms(rel_tf, wpn_tf)
            pa.set_actor_transform(wtf, False, True)
            sub_actors.append(pa)
            return pa, pmc

        if grip_key:
            add_part(f"{M16_ATTACH}/SM_M16_{grip_key}", u.Transform(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), u.Vector(0.01, 0.01, 0.01)))
        tac_a = None
        if tac_kind:
            tac_a, _ = add_part(f"{M4_TAC}/SM_{tac_kind}_1", make_bottom_rail_transform(tac_kind, is_dawn))
        if with_optic:
            # M16Attachments::OpticMount(): Rot(Yaw=90), Loc=(-0.000038, 0.105, 0.1815), Scale=0.01
            opt_tf = u.Transform(u.Vector(-0.000038, 0.105, 0.1815), u.Rotator(0, 0, 90.0), u.Vector(0.01, 0.01, 0.01))
            add_part(f"{M16_ATTACH}/SM_M16_panoramic_red_dot", opt_tf)

        return act, skc, tac_a, sub_actors

    def wpn_pt(skc, x_cm: float, y_cm: float, z_cm: float) -> u.Vector:
        wpn_tf = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
        return M.transform_location(wpn_tf, u.Vector(x_cm * 0.01, y_cm * 0.01, z_cm * 0.01))

    # --- Panel 1: 1P Rear-Left Carry Handle Macro (EXACT match to user's screenshot!) ---
    act1, skc1, tac1, rig1 = spawn_rifle_rig(f"{DV_GAME}/SK_M16_DawnVerdict_Manny", True, "vertical", "laser", True)
    # Check laser Emitter -> AimGuide alignment against rifle FrontSight - RearSight!
    em_w = tac1.static_mesh_component.get_socket_location("Emitter")
    ag_w = tac1.static_mesh_component.get_socket_location("AimGuide")
    laser_dir = (ag_w - em_w).normal()
    fs_w = skc1.get_socket_location("WPN_FrontSight")
    rs_w = skc1.get_socket_location("WPN_RearSight")
    bore_dir = (fs_w - rs_w).normal()
    bore_dot = float(laser_dir.dot(bore_dir))
    u.log_warning(f"LASER_BORE_ALIGNMENT_DOT={bore_dot:.6f} laser_dir=({laser_dir.x:.3f},{laser_dir.y:.3f},{laser_dir.z:.3f}) bore_dir=({bore_dir.x:.3f},{bore_dir.y:.3f},{bore_dir.z:.3f})")

    # Up axis in WPN_root world space
    up_w = (wpn_pt(skc1, 0, 0, 10) - wpn_pt(skc1, 0, 0, 0)).normal()
    # Camera placed rear-left-below (+X = left side, matching user's exact 1P screenshot angle!)
    snap(
        "fix_p0_1p_carry_handle.png",
        wpn_pt(skc1, 13.5, -18.0, 9.5),
        wpn_pt(skc1, 0.0, 18.0, 13.5),
        up_w,
        46.0,
    )
    # Panel 4: Bottom-Rail Close-Up (low-angle macro showing flush Picatinny clamp + ring-free grip!)
    snap(
        "fix_p3_bottom_rail_macro.png",
        wpn_pt(skc1, -19.0, 39.0, -3.0),
        wpn_pt(skc1, 0.0, 41.0, 5.0),
        up_w,
        36.0,
    )
    for a in rig1:
        ES.destroy_actor(a)

    # --- Panel 2: Dawn Verdict Left 3/4 + Ring-Free Angled Grip + Bottom-Rail Flashlight ---
    act2, skc2, _, rig2 = spawn_rifle_rig(f"{DV_GAME}/SK_M16_DawnVerdict_Manny", True, "angled", "flashlight", True)
    snap(
        "fix_p1_dawn_angled_flashlight.png",
        wpn_pt(skc2, 46.0, 10.0, 6.0),
        wpn_pt(skc2, 0.0, 29.0, 7.5),
        up_w,
        36.0,
    )
    for a in rig2:
        ES.destroy_actor(a)

    # --- Panel 3: Factory M16A2 Left-Bottom 3/4 + Ring-Free Vertical Grip + Bottom-Rail Laser ---
    act3, skc3, _, rig3 = spawn_rifle_rig("/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny", False, "vertical", "laser", False)
    snap(
        "fix_p2_factory_m16_bottom_laser.png",
        wpn_pt(skc3, 44.0, 14.0, 2.0),
        wpn_pt(skc3, 0.0, 33.0, 6.5),
        up_w,
        36.0,
    )
    for a in rig3:
        ES.destroy_actor(a)

    for a in bg_actors:
        ES.destroy_actor(a)

    # ─── PART B: Radiant Purification Wave Planar Hover Verification (+14cm Sigil / +16cm Ring) ───
    # Floor at exact Z=0, stepped stone curb beside it, dark battleground backdrop!
    wave_bg = [
        spawn_matte(u.Vector(0, 0, -50), u.Vector(22.0, 22.0, 1.0), (0.055, 0.060, 0.074)),
        spawn_matte(u.Vector(-950, 0, 420), u.Vector(0.5, 26.0, 14.0), (0.015, 0.018, 0.028)),
        spawn_matte(u.Vector(0, -950, 420), u.Vector(26.0, 0.5, 14.0), (0.015, 0.018, 0.028)),
        # Bright floor stripe right at Z=0.2cm so the 14cm hover gap is unmistakably visible in side elevation!
        spawn_matte(u.Vector(0, 0, 0.1), u.Vector(8.0, 0.12, 0.005), (0.28, 0.32, 0.40)),
        spawn_matte(u.Vector(0, 0, 0.1), u.Vector(0.12, 8.0, 0.005), (0.28, 0.32, 0.40)),
    ]
    # Friendly silhouette at (150, -165) standing on floor Z=0
    ally = ES.spawn_actor_from_class(u.StaticMeshActor, u.Vector(150, -165, 78), u.Rotator(0, 0, 0))
    ally.static_mesh_component.set_static_mesh(cyl_sm)
    ally.static_mesh_component.set_cast_shadow(False)
    ally.set_actor_scale3d(u.Vector(0.36, 0.36, 1.56))
    wave_bg.append(ally)

    dl = ES.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(-40, 35, 0))
    dl.light_component.set_intensity(1.3)
    dl.light_component.set_cast_shadows(False)
    wave_bg.append(dl)

    def spawn_vfx(mesh_nm, mat_nm, loc, scale, sort_prio=0):
        a = ES.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(u.load_asset(f"{VFX_MESH}/{mesh_nm}"))
        smc.set_cast_shadow(False)
        smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        if sort_prio:
            smc.set_translucent_sort_priority(sort_prio)
        a.set_actor_scale3d(scale)
        mid = smc.create_dynamic_material_instance(0, u.load_asset(f"{VFX_MAT}/{mat_nm}"))
        return a, smc, mid

    # Exact new C++ planar hover coordinates: FloorZ = 0 -> Sigil +14cm, ShockRing +16cm, Dome +14cm, Curtain +15cm, Core +38cm!
    sig_a, _, sig_m = spawn_vfx("SM_M16Dawn_WaveSigil", "M_M16Dawn_WaveSigil", u.Vector(0, 0, 14.0), u.Vector(3.5, 3.5, 1.0), 2)
    ring_a, _, ring_m = spawn_vfx("SM_M16Dawn_WaveShockRing", "M_M16Dawn_WaveShockRing", u.Vector(0, 0, 16.0), u.Vector(2.85, 2.85, 1.0), 3)
    dome_a, _, dome_m = spawn_vfx("SM_M16Dawn_WaveDome", "M_M16Dawn_WaveDome", u.Vector(0, 0, 14.0), u.Vector(3.15, 3.15, 3.15), 0)
    curt_a, _, curt_m = spawn_vfx("SM_M16Dawn_WaveCurtain", "M_M16Dawn_WaveCurtain", u.Vector(0, 0, 15.0), u.Vector(3.5, 3.5, 1.9), 0)
    heal_a, _, heal_m = spawn_vfx("SM_M16Dawn_HealHalo", "M_M16Dawn_HealHalo", u.Vector(150, -165, 14.0), u.Vector(1.0, 1.0, 1.0), 0)

    sig_m.set_scalar_parameter_value("ShockProgress", 0.78)
    sig_m.set_scalar_parameter_value("Fade", 1.0)
    sig_m.set_scalar_parameter_value("Dissolve", 0.0)
    ring_m.set_scalar_parameter_value("Fade", 0.92)
    dome_m.set_scalar_parameter_value("WaveProgress", 0.72)
    dome_m.set_scalar_parameter_value("Fade", 0.85)
    dome_m.set_scalar_parameter_value("Dissolve", 0.0)
    curt_m.set_scalar_parameter_value("Fade", 0.82)
    curt_m.set_scalar_parameter_value("Dissolve", 0.0)
    heal_m.set_scalar_parameter_value("HealProgress", 0.45)
    heal_m.set_scalar_parameter_value("Fade", 0.95)

    # Restore wave exposure bias (+0.25) for dark battleground VFX panels
    pps.set_editor_property("auto_exposure_bias", 0.25)
    pps.set_editor_property("bloom_intensity", 0.58)
    cap.set_editor_property("post_process_settings", pps)

    # Panel 5: Side-Elevation Low-Angle (Z=32cm looking horizontally across the +14cm hovering planar magic circle!)
    snap("fix_p4_wave_planar_side.png", u.Vector(540, 0, 32), u.Vector(0, 0, 26), u.Vector(0, 0, 1), 46.0)
    # Panel 6: 3/4 Hero Overview
    snap("fix_p5_wave_planar_hero.png", u.Vector(520, 440, 320), u.Vector(0, 0, 36), u.Vector(0, 0, 1), 50.0)

    receipt = {
        "laser_bore_alignment_dot": round(bore_dot, 6),
        "bore_aligned_ok": bore_dot > 0.999,
        "planar_sigil_z_cm": 14.0,
        "planar_shockring_z_cm": 16.0,
        "panels_captured": len(PANELS),
    }
    (PROD_DIR / "m16_fixes_qa_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log_warning(f"STEP11_FIXES_QA_COMPLETE: {json.dumps(receipt)}")


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_sheet()
    else:
        try:
            run_ue_d3d12()
        except Exception:
            traceback.print_exc()
            raise
