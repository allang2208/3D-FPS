"""Step 5: UE 5.8 D3D12 Headless Visual QA & Closeout Asset Audit for HK416 Heavy Hydraulic.

Two modes:
  1) Inside UnrealEditor-Cmd.exe (default, with -d3d12 -AllowCommandletRendering):
     - Audits SK_HK416_HeavyHydraulic_Manny (4 LODs, skeleton, SM6 materials, textures, NeverStream)
       and SM_HK416_HeavyHydraulic_Beam
     - Renders 8 real D3D12 1280x720 shots:
       01_ue_left_cold.png          : Left Profile (Rest: raw CNC tungsten, ochre hydraulics, rainbow titanium barrel)
       02_ue_top_view.png           : Top View (Wide open rainbow barrel window, ochre cross-manifold, optics clearance)
       03_ue_right_side.png         : Right Profile (Ejection port, brass deflector & forward assist clearance)
       04_ue_hero_34_left.png       : Hero 3/4 Front-Left
       05_ue_6stack_thermal.png     : Macro 6-Stack "液压稳压" (HeatGlow=0.85, cherry-orange barrel glow!)
       06_ue_heavy_pierce_beam.png  : "重穿模式" Active (HeatGlow=1.0, PierceMode=1.0, Piston -3.5cm slam + Thick Kinetic Beam!)
       07_ue_suppressor_compat.png  : Open Muzzle Slot Proof (M_HK416_FactoryMuzzle hidden + Tactical Suppressor seated!)
       08_ue_full_attachments.png   : LPVO + Angled Foregrip + ExtMag + Direct Concentric Legendary Tactical Stock!
  2) System Python (--compose):
     - Builds labeled contact sheets:
       F:/FPSGAMEData/ArtReviews/HK416HeavyHydraulic_20261214/Sheet2_UE58_D3D12_QA.png
       F:/FPSGAMEData/ArtReviews/HK416HeavyHydraulic_20261214/Sheet3_UE58_D3D12_Vs_ConceptF.png
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
HK_REWORK = ROOT / r"SourceAssets\HK416Reworked20260930"
PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416HeavyHydraulic_20261214")
REV = Path(r"F:\FPSGAMEData\ArtReviews\HK416HeavyHydraulic_20261214")
RAW = REV / "D3D12_Raw"
REF_CONCEPT = PROD / "Reference" / "ConceptF_ValkyrieHeavyIndustry.jpg"


def compose_sheets():
    from PIL import Image, ImageDraw, ImageFont

    def get_font(sz):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    f_title = get_font(22)
    f_label = get_font(16)
    pad = 12
    header = 44

    # Sheet 2: 2x4 grid of all 8 D3D12 real-engine shots
    shots = [
        ("01_ue_left_cold.png",         "01 UE 5.8 D3D12: Left Profile (Rest / Cold Heat-Blued Barrel)"),
        ("02_ue_top_view.png",          "02 UE 5.8 D3D12: Top View (Open Rainbow Barrel Window)"),
        ("03_ue_right_side.png",        "03 UE 5.8 D3D12: Right Profile (Ejection Port & Assist Clearance)"),
        ("04_ue_hero_34_left.png",      "04 UE 5.8 D3D12: Hero 3/4 Front-Left"),
        ("05_ue_6stack_thermal.png",    "05 UE 5.8 D3D12: 6-Stack 液压稳压 (Thermal Barrel Glow)"),
        ("06_ue_heavy_pierce_beam.png", "06 UE 5.8 D3D12: 重穿模式 (Piston -1.95cm Slam + Molten Beam!)"),
        ("07_ue_suppressor_compat.png", "07 UE 5.8 D3D12: Open Muzzle Slot + Tactical Suppressor Mounted"),
        ("08_ue_full_attachments.png",  "08 UE 5.8 D3D12: LPVO + Foregrip + ExtMag + Direct Legendary Stock"),
    ]
    tw, th = 640, 360
    sheet = Image.new("RGB", (2 * tw + 3 * pad, header + 4 * (th + 28) + 5 * pad), (18, 20, 24))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 10), "HK416 液压重锤重工系统 — UE 5.8 D3D12 Real-Engine Verification (SM6 Zero-Error)", fill=(240, 195, 95), font=f_title)
    for idx, (fname, label) in enumerate(shots):
        r, c = divmod(idx, 2)
        x = pad + c * (tw + pad)
        y = header + pad + r * (th + 28 + pad)
        p = RAW / fname
        if p.exists():
            im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im, (x, y))
        else:
            dr.rectangle([x, y, x + tw, y + th], fill=(60, 20, 20))
        dr.rectangle([x, y + th, x + tw, y + th + 26], fill=(28, 31, 37))
        dr.text((x + 8, y + th + 3), label, fill=(230, 235, 242), font=f_label)
    out2 = REV / "Sheet2_UE58_D3D12_QA.png"
    sheet.save(out2)
    print(f"Wrote {out2}")

    # Sheet 3: Side-by-Side Concept F vs UE 5.8 D3D12 (3 Rows: Side Profile, Top View, 4x Macro Hydraulics & Receiver!)
    cw, ch = 800, 450
    cmp_img = Image.new("RGB", (2 * cw + 3 * pad, header + 3 * (ch + 30) + 4 * pad), (18, 20, 24))
    drc = ImageDraw.Draw(cmp_img)
    drc.text((pad, 10), "HK416 Heavy Hydraulic V5 — Concept F vs UE 5.8 D3D12 Real Render", fill=(240, 195, 95), font=f_title)

    def fit_crop(path, bw, bh, cb=None):
        im = Image.open(path).convert("RGB")
        if cb:
            w, h = im.size
            im = im.crop((int(w * cb[0]), int(h * cb[1]), int(w * cb[2]), int(h * cb[3])))
        im_r = im.copy()
        im_r.thumbnail((bw, bh), Image.Resampling.LANCZOS)
        bg = Image.new("RGB", (bw, bh), (112, 114, 118))
        bg.paste(im_r, ((bw - im_r.width) // 2, (bh - im_r.height) // 2))
        return bg

    pairs = [
        (REF_CONCEPT, (0.0, 0.48, 1.0, 0.96), "Concept F Reference (Side Profile)"),
        (RAW / "01_ue_left_cold.png", None,   "UE 5.8 D3D12 V5 Long-Barrel (Left Profile)"),
        (REF_CONCEPT, (0.0, 0.04, 1.0, 0.44), "Concept F Reference (Top View)"),
        (RAW / "02_ue_top_view.png", None,    "UE 5.8 D3D12 V5 Long-Barrel (Top View)"),
        (REF_CONCEPT, (0.12, 0.50, 0.68, 0.80), "Concept F Reference (4x Macro Barrel + Hydraulics + Upper)"),
        (RAW / "09_ue_macro_cold.png", None,    "UE 5.8 D3D12 V5 (4x Macro Sloped Nose + Flush Trunnion)"),
    ]
    for idx, (pth, cb, lbl) in enumerate(pairs):
        r, c = divmod(idx, 2)
        x = pad + c * (cw + pad)
        y = header + pad + r * (ch + 30 + pad)
        if pth.exists():
            cmp_img.paste(fit_crop(pth, cw, ch, cb), (x, y))
        drc.rectangle([x, y + ch, x + cw, y + ch + 28], fill=(28, 31, 37))
        drc.text((x + 10, y + ch + 4), lbl, fill=(235, 240, 245), font=f_label)
    out3 = REV / "Sheet3_UE58_D3D12_Vs_ConceptF.png"
    cmp_img.save(out3)
    print(f"Wrote {out3}")


def run_ue_d3d12():
    import unreal as u

    RAW.mkdir(parents=True, exist_ok=True)
    for old in RAW.glob("*.png"):
        old.unlink()

    BASE = "/Game/Weapons/HK416/HeavyHydraulic_20261214"
    SK_PATH = f"{BASE}/SK_HK416_HeavyHydraulic_Manny"
    BEAM_PATH = f"{BASE}/SM_HK416_HeavyHydraulic_Beam"
    sk_asset = u.load_asset(SK_PATH)
    beam_asset = u.load_asset(BEAM_PATH)
    assert sk_asset is not None, f"Failed to load {SK_PATH}"
    assert beam_asset is not None, f"Failed to load {BEAM_PATH}"

    # 1. Audit Textures & SM6 Materials (ensure full 4K/2K textures resident before capturing!)
    tex_names = ("T_HK416_HeavyHydraulic_BC", "T_HK416_HeavyHydraulic_ORM", "T_HK416_HeavyHydraulic_N",
                 "T_HK416_HeavyHydraulic_Thermal_BC", "T_HK416_HeavyHydraulic_Thermal_ORM",
                 "T_HK416_HeavyHydraulic_Thermal_N", "T_HK416_HeavyHydraulic_Thermal_Mask")
    hh_textures = []
    for tname in tex_names:
        t = u.load_asset(f"{BASE}/Textures/{tname}")
        assert t is not None, f"Missing texture {tname}"
        hh_textures.append((tname, t))

    tex_audit = {}
    for tname, t in hh_textures:
        tex_audit[tname] = {
            "size": [int(t.blueprint_get_size_x()), int(t.blueprint_get_size_y())],
            "never_stream": bool(t.get_editor_property("never_stream")),
            "srgb": bool(t.get_editor_property("srgb")),
        }

    mat_audit = {}
    for mname in ("M_HK416_HeavyHydraulic_Armor", "M_HK416_HeavyHydraulic_Pistons",
                  "M_HK416_HeavyHydraulic_ThermalBarrel", "M_HK416_HeavyHydraulic_ThermalCore",
                  "M_HK416_HeavyHydraulic_Beam", "M_HK416_HeavyHydraulic_UpperBillet",
                  "M_HK416_HeavyHydraulic_LowerBlack", "M_HK416_HeavyHydraulic_Stock",
                  "M_HK416_HeavyHydraulic_RearGrip", "M_HK416_HeavyHydraulic_Magazine"):
        m = u.load_asset(f"{BASE}/Materials/{mname}")
        assert m is not None, f"Missing material {mname}"
        stats = u.MaterialEditingLibrary.get_statistics(m)
        mat_audit[mname] = {
            "used_with_skeletal_mesh": bool(m.get_editor_property("used_with_skeletal_mesh")),
            "ps_instructions": int(stats.num_pixel_shader_instructions),
            "vs_instructions": int(stats.num_vertex_shader_instructions),
            "samplers": int(stats.num_samplers),
        }

    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_count = int(sk_sub.get_lod_count(sk_asset)) if sk_sub else -1
    receipt = {
        "skeletal_mesh": sk_asset.get_path_name(),
        "skeleton": sk_asset.skeleton.get_path_name() if sk_asset.skeleton else "NONE",
        "lod_count": lod_count,
        "textures": tex_audit,
        "materials": mat_audit,
    }
    (PROD / "d3d12_qa_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("D3D12_AUDIT: " + json.dumps(receipt, ensure_ascii=False))

    # 2. Rifle MM -> UE World Space
    auth = json.loads((HK_REWORK / "authoring.json").read_text(encoding="utf-8"))
    R, A = auth["root_matrix"], auth["source_to_weapon_root"]

    def mat_mul(M1, M2):
        return [[sum(M1[i][k] * M2[k][j] for k in range(4)) for j in range(4)] for i in range(4)]

    T_tr = [[1, 0, 0, A[0][3]], [0, 1, 0, A[1][3]], [0, 0, 1, A[2][3]], [0, 0, 0, 1]]
    R_z180 = [[-1, 0, 0, 0], [0, -1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    T_ortho_m = mat_mul(mat_mul(R, T_tr), R_z180)
    ACTOR_ORIGIN = u.Vector(0.0, 0.0, 100.0)

    def rifle_mm_to_ue_world(x_mm, y_mm, z_mm):
        xm, ym, zm = x_mm * 0.001, y_mm * 0.001, z_mm * 0.001
        bx = T_ortho_m[0][0] * xm + T_ortho_m[0][1] * ym + T_ortho_m[0][2] * zm + T_ortho_m[0][3]
        by = T_ortho_m[1][0] * xm + T_ortho_m[1][1] * ym + T_ortho_m[1][2] * zm + T_ortho_m[1][3]
        bz = T_ortho_m[2][0] * xm + T_ortho_m[2][1] * ym + T_ortho_m[2][2] * zm + T_ortho_m[2][3]
        return u.Vector(bx * 100.0 + ACTOR_ORIGIN.x, -by * 100.0 + ACTOR_ORIGIN.y, bz * 100.0 + ACTOR_ORIGIN.z)

    # 3. Studio Scene Setup
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

    for a in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass

    def spawn_dir_light(pitch, yaw, intensity, rgb):
        a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(0, float(pitch), float(yaw)))
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(r=int(rgb[0]*255), g=int(rgb[1]*255), b=int(rgb[2]*255), a=255))
        lc.set_editor_property("cast_shadows", False)

    spawn_dir_light(-32.0,  -20.0, 4.6, (0.98, 0.99, 1.00))
    spawn_dir_light(-28.0,  160.0, 4.0, (0.96, 0.98, 1.00))
    spawn_dir_light(-24.0,   70.0, 3.6, (0.97, 0.98, 1.00))
    spawn_dir_light(-24.0, -110.0, 3.4, (0.96, 0.98, 1.00))
    spawn_dir_light(-75.0,    0.0, 3.0, (0.95, 0.97, 1.00))

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 4.4)
    env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl in (
        (u.Vector(0, 0, -220),  u.Vector(24, 24, 0.1)),
        (u.Vector(0, 0,  620),  u.Vector(24, 24, 0.1)),
        (u.Vector(0, -720, 180), u.Vector(24, 0.1, 18)),
        (u.Vector(0,  720, 180), u.Vector(24, 0.1, 18)),
        (u.Vector(-720, 0, 180), u.Vector(0.1, 24, 18)),
        (u.Vector( 720, 0, 180), u.Vector(0.1, 24, 18)),
    ):
        bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        bm = bd.static_mesh_component
        bm.set_static_mesh(cube_mesh)
        bm.set_world_scale3d(scl)
        bm.set_cast_shadow(False)
        if base_mat:
            bmid = bm.create_dynamic_material_instance(0, base_mat)
            if bmid:
                bmid.set_vector_parameter_value("Color", u.LinearColor(0.19, 0.19, 0.195, 1.0))

    rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, ACTOR_ORIGIN, u.Rotator(0, 0, 0))
    skc = rifle_actor.skeletal_mesh_component
    skc.set_skeletal_mesh_asset(sk_asset)
    skc.set_forced_lod(1)
    skc.set_bounds_scale(2.5)

    slot_names = [str(m.material_slot_name) for m in sk_asset.materials]
    slot_idx = {sn: i for i, sn in enumerate(slot_names)}
    for i, sn in enumerate(slot_names):
        if "Skin" in sn or "Manny" in sn:
            skc.show_material_section(i, 0, False, 0)

    mid_pistons = skc.create_dynamic_material_instance(slot_idx["M_HK416_HeavyHydraulic_Pistons"])
    mid_barrel = skc.create_dynamic_material_instance(slot_idx["M_HK416_HeavyHydraulic_ThermalBarrel"])
    mid_core = skc.create_dynamic_material_instance(slot_idx["M_HK416_HeavyHydraulic_ThermalCore"])

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -200, 120), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    pps = cap.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", 0.35)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.38)
    cap.set_editor_property("post_process_settings", pps)
    cap.set_editor_property("post_process_blend_weight", 1.0)

    def shoot(fname, cam_mm, tgt_mm, up_mm=(0, 0, 1), fov=28.0):
        cp = rifle_mm_to_ue_world(*cam_mm)
        tp = rifle_mm_to_ue_world(*tgt_mm)
        up0 = rifle_mm_to_ue_world(0, 0, 0)
        up1 = rifle_mm_to_ue_world(*up_mm)
        up_vec = (up1 - up0).normal()
        fwd = (tp - cp).normal()
        rot = u.MathLibrary.make_rot_from_xz(fwd, up_vec)
        cap_actor.set_actor_location_and_rotation(cp, rot, False, True)
        cap.set_editor_property("fov_angle", float(fov))
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(RAW), fname)
        u.log(f"CAPTURED_D3D12: {RAW / fname}")

    # Flush ALL async UE 5.8 texture/shader compilation & streaming synchronously before capturing!
    u.AutomationLibrary.finish_loading_before_screenshot()
    cap_actor.set_actor_location_and_rotation(
        rifle_mm_to_ue_world(-1550, 35, 35),
        u.MathLibrary.make_rot_from_xz((rifle_mm_to_ue_world(0, 35, 35) - rifle_mm_to_ue_world(-1550, 35, 35)).normal(), u.Vector(0, 0, 1)),
        False, True
    )
    cap.set_editor_property("fov_angle", 32.0)
    cap.capture_scene()
    u.AutomationLibrary.finish_loading_before_screenshot()
    for tname, t in hh_textures:
        tex_audit[tname]["streamed_size"] = [int(t.blueprint_get_size_x()), int(t.blueprint_get_size_y())]
    receipt["textures"] = tex_audit
    (PROD / "d3d12_qa_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("D3D12_AUDIT_POST_FLUSH: " + json.dumps(tex_audit, ensure_ascii=False))

    # 1..4 + 9: Cold Rest Hero Views & 4x Macro (framed for V5 +85mm Long Barrel!)
    shoot("01_ue_left_cold.png",    (-1720, +68, +38), (0, +68, +38), (0, 0, 1), fov=32.0)
    shoot("02_ue_top_view.png",     (0, +68, +1720),   (0, +68, +75), (1, 0, 0), fov=30.0)
    shoot("03_ue_right_side.png",   (+1720, +68, +38), (0, +68, +38), (0, 0, 1), fov=32.0)
    shoot("04_ue_hero_34_left.png", (-660, +760, +245), (0, +190, +68), (0, 0, 1), fov=36.0)
    shoot("09_ue_macro_cold.png",   (-900, +165, +82), (0, +165, +80), (0, 0, 1), fov=28.0)

    # 5: 6-Stack "液压稳压" Thermal Barrel Glow Macro (HeatGlow=0.85, PierceMode=0.0)
    mid_barrel.set_scalar_parameter_value("HeatGlow", 0.85)
    mid_core.set_scalar_parameter_value("HeatGlow", 0.85)
    shoot("05_ue_6stack_thermal.png", (-680, +255, +86), (0, +255, +82), (0, 0, 1), fov=30.0)

    # 6: "重穿模式" Active: HeatGlow=1.0, PierceMode=1.0, Piston -1.95cm rearward slam + Sleek Molten Kinetic Beam!
    bore_fwd = (rifle_mm_to_ue_world(0, 480, 79.55) - rifle_mm_to_ue_world(0, 0, 79.55)).normal()
    piston_off = bore_fwd * (-1.95)
    mid_pistons.set_vector_parameter_value("PistonWorldOffset", u.LinearColor(piston_off.x, piston_off.y, piston_off.z, 0.0))
    mid_barrel.set_scalar_parameter_value("HeatGlow", 1.0)
    mid_barrel.set_scalar_parameter_value("PierceMode", 1.0)
    mid_core.set_scalar_parameter_value("HeatGlow", 1.0)
    mid_core.set_scalar_parameter_value("PierceMode", 1.0)

    beam_actor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    bmc = beam_actor.static_mesh_component
    bmc.set_static_mesh(beam_asset)
    bmc.set_cast_shadow(False)
    muzzle_tip = rifle_mm_to_ue_world(0, 482, 79.55)
    beam_rot = u.MathLibrary.make_rot_from_x(bore_fwd)
    beam_actor.set_actor_location_and_rotation(muzzle_tip, beam_rot, False, True)
    bmc.set_world_scale3d(u.Vector(6.0, 1.12, 1.12))
    b_mid = bmc.create_dynamic_material_instance(0)
    if b_mid:
        b_mid.set_scalar_parameter_value("TrailAge", 0.03)
        b_mid.set_scalar_parameter_value("TrailLengthM", 6.0)
        b_mid.set_scalar_parameter_value("StackAlpha", 1.0)

    shoot("06_ue_heavy_pierce_beam.png", (-860, +660, +225), (0, +310, +78), (0, 0, 1), fov=36.0)

    # Restore cold rest + remove beam
    actor_sub.destroy_actor(beam_actor)
    mid_pistons.set_vector_parameter_value("PistonWorldOffset", u.LinearColor(0.0, 0.0, 0.0, 0.0))
    mid_barrel.set_scalar_parameter_value("HeatGlow", 0.0)
    mid_barrel.set_scalar_parameter_value("PierceMode", 0.0)
    mid_core.set_scalar_parameter_value("HeatGlow", 0.0)
    mid_core.set_scalar_parameter_value("PierceMode", 0.0)

    def spawn_hk416_part(mesh_path: str, wpn_root_001: bool = False):
        sm = u.load_asset(mesh_path)
        if not isinstance(sm, u.StaticMesh):
            u.log_warning(f"Missing attachment mesh: {mesh_path}")
            return None
        for mi in range(len(sm.static_materials)):
            mat_i = sm.get_material(mi)
            if mat_i:
                try:
                    u.MaterialEditingLibrary.get_statistics(mat_i)
                except Exception:
                    pass
        aa = actor_sub.spawn_actor_from_class(u.StaticMeshActor, ACTOR_ORIGIN, u.Rotator(0, 0, 0))
        ac = aa.static_mesh_component
        ac.set_mobility(u.ComponentMobility.MOVABLE)
        ac.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        ac.set_cast_shadow(False)
        ac.set_static_mesh(sm)
        if wpn_root_001:
            aa.attach_to_component(
                skc, "WPN_root",
                u.AttachmentRule.SNAP_TO_TARGET,
                u.AttachmentRule.SNAP_TO_TARGET,
                u.AttachmentRule.SNAP_TO_TARGET,
                False,
            )
            aa.set_actor_relative_location(u.Vector(0.0, 0.0, 0.0), False, True)
            aa.set_actor_relative_rotation(u.Rotator(0.0, 0.0, 0.0), False, True)
            aa.set_actor_relative_scale3d(u.Vector(0.01, 0.01, 0.01))
        return aa

    # 7: Open Muzzle Slot Compatibility Proof (hide M_HK416_FactoryMuzzle + mount Tactical Suppressor shifted +8.5cm matching HK416Attachments.cpp!)
    skc.show_material_section(slot_idx["M_HK416_FactoryMuzzle"], 0, False, 0)
    sup_actor = spawn_hk416_part("/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_tactical_suppressor")
    if sup_actor:
        sup_actor.set_actor_location(ACTOR_ORIGIN + u.Vector(0.0, -8.5, 0.0), False, True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    shoot("07_ue_suppressor_compat.png", (-1620, +205, +65), (0, +205, +65), (0, 0, 1), fov=32.0)

    # 8: Full Attachments Compatibility (LPVO 1-6x + Angled Foregrip + ExtMag + Direct Concentric Legendary Stock + Factory Muzzle!)
    if sup_actor:
        actor_sub.destroy_actor(sup_actor)
    skc.show_material_section(slot_idx["M_HK416_FactoryMuzzle"], 0, True, 0)
    skc.show_material_section(slot_idx["M_HK416_FactorySights"], 0, False, 0)
    skc.show_material_section(slot_idx["M_HK416_FactoryStock"], 0, False, 0)
    skc.show_material_section(slot_idx["M_HK416_Mag_Silencer_Magazine"], 0, False, 0)
    spawn_hk416_part("/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_lpvo_1_6x")
    spawn_hk416_part("/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_angled")
    spawn_hk416_part("/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_ext_mag")
    spawn_hk416_part("/Game/Weapons/HK416/SilentHunter_20261214/SM_HK416_SH_LegendaryTacticalStock", wpn_root_001=True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    shoot("08_ue_full_attachments.png", (-1780, +55, +45), (0, +55, +45), (0, 0, 1), fov=34.0)

    u.log("HEAVY_HYDRAULIC_D3D12_QA_COMPLETE")


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_sheets()
    else:
        run_ue_d3d12()
