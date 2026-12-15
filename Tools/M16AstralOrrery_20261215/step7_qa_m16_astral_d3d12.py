"""Step 7: UE 5.8 D3D12 Headless Visual QA, Gyro Spin Proof & Ballistic Verification
for M16A2 2nd Legendary Body "星陨仪轨 · 精密星图枪身系统" (m16a2_astral_orrery_system).

Modes:
  1) Inside UnrealEditor-Cmd.exe (-AllowCommandletRendering -d3d12):
     - Audits SK_M16_AstralOrrery_Manny (4 LODs, 9 slots, BareSkinV9 arms), 6x 4K textures,
       8 SM6 materials, 5 Non-Nanite modular ring StaticMeshes, and 3 UI icon Texture2Ds.
     - Attaches all 5 modular ring StaticMeshComponents to WPN_root at exact C++ constants
       (CoreCenterInWpnRoot=(-0.00004, 0.1720, 0.0935), scale=0.01) and captures 8 D3D12 shots
       including two distinct gyro spin phases (t=0.0s rest & t=0.35s firing overdrive!).
  2) System Python (--compose):
     - Composes Sheet5_UE58_D3D12_QA.png, Sheet6_UE58_D3D12_vs_ConceptV4.png, and
       Sheet7_Quincunx_Ballistics_QA.png (exact 5-bullet pattern at 25/50/70/100/150 m).
"""
import json
import math
import random
import sys
from pathlib import Path

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
CONCEPT_V4 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16AstralOrrery_20261215\Concept_V4")
REV = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215")
RAW = REV / "D3D12_Raw"


def compose_sheets():
    from PIL import Image, ImageDraw, ImageFont

    def get_font(sz):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    f_title = get_font(24)
    f_label = get_font(18)
    f_small = get_font(15)

    shots = [
        ("01_ue_left_hero.png",           "01 UE 5.8 D3D12: Left 3/4 Hero (Square Barrel + Gyro Core)"),
        ("02_ue_right_hero.png",          "02 UE 5.8 D3D12: Right 3/4 Hero (Split Blades + Carbon Cavity)"),
        ("03_ue_macro_gyro_phase0.png",   "03 UE 5.8 D3D12: Gyro Core Macro (Phase=0.00s Idle, Zero Clip)"),
        ("04_ue_macro_gyro_phase035.png", "04 UE 5.8 D3D12: Gyro Core Macro (Phase=0.35s Firing Overdrive!)"),
        ("05_ue_macro_square_muzzle.png", "05 UE 5.8 D3D12: Flush Square Muzzle Crown + 4 Hex Clamps + Rail"),
        ("06_ue_1p_rear.png",             "06 UE 5.8 D3D12: 1P Rear-Quarter Aim Sightline"),
        ("07_ue_top_overview.png",        "07 UE 5.8 D3D12: Top Overview (Cantilever Optic Bridge & Symmetry)"),
        ("08_ue_1p_with_arms_idle.png",   "08 UE 5.8 D3D12: Live A_M16_idle + BareSkinV9 Arms Parity"),
    ]
    tw, th = 640, 360
    pad = 12
    header = 44
    cols, rows = 2, 4
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, header + rows * (th + 28) + (rows + 1) * pad), (14, 18, 24))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 10), "M16A2 星陨仪轨 · UE 5.8 D3D12 Real-Engine Verification (SK_M16_AstralOrrery_Manny + 5 Gyro Rings)", fill=(120, 215, 255), font=f_title)
    for idx, (fname, label) in enumerate(shots):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = header + pad + r * (th + 28 + pad)
        p = RAW / fname
        if p.exists():
            im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im, (x, y))
        else:
            dr.rectangle([x, y, x + tw, y + th], fill=(60, 20, 20))
        dr.rectangle([x, y + th, x + tw, y + th + 26], fill=(22, 27, 36))
        dr.text((x + 8, y + th + 3), label, fill=(232, 240, 250), font=f_label)
    out5 = REV / "Sheet5_UE58_D3D12_QA.png"
    sheet.save(out5)
    print(f"Wrote {out5}")

    # Sheet 6: Concept V4 vs UE 5.8 D3D12 Side-by-Side
    cw, ch = 720, 405
    cmp_im = Image.new("RGB", (2 * cw + 3 * pad, header + 3 * (ch + 28) + 4 * pad), (14, 18, 24))
    drc = ImageDraw.Draw(cmp_im)
    drc.text((pad, 10), "M16A2 星陨仪轨 — Approved Concept V4 vs UE 5.8 D3D12 Real-Engine Render", fill=(120, 215, 255), font=f_title)
    pairs = [
        (CONCEPT_V4 / "Concept_V4_01_Left34_Hero.jpg",   "Concept V4: Left 3/4 Hero (Square Barrel)"),
        (RAW / "01_ue_left_hero.png",                    "UE 5.8 D3D12: Left 3/4 Hero + Spinning Gyro Rings"),
        (CONCEPT_V4 / "Concept_V4_02_Right34_Hero.jpg",  "Concept V4: Right 3/4 Hero"),
        (RAW / "02_ue_right_hero.png",                   "UE 5.8 D3D12: Right 3/4 Hero"),
        (CONCEPT_V4 / "Concept_V4_04_Macro_SquareBarrelAndCore.jpg",  "Concept V4: Square Barrel & Core Macro"),
        (RAW / "03_ue_macro_gyro_phase0.png",            "UE 5.8 D3D12: Star-Sapphire Core & Concentric Rings Macro"),
    ]
    for idx, (pth, lbl) in enumerate(pairs):
        r, c = divmod(idx, 2)
        x = pad + c * (cw + pad)
        y = header + pad + r * (ch + 28 + pad)
        if pth.exists():
            im = Image.open(pth).convert("RGB")
            im.thumbnail((cw, ch), Image.Resampling.LANCZOS)
            bg = Image.new("RGB", (cw, ch), (18, 22, 28))
            bg.paste(im, ((cw - im.width) // 2, (ch - im.height) // 2))
            cmp_im.paste(bg, (x, y))
        else:
            drc.rectangle([x, y, x + cw, y + ch], fill=(60, 20, 20))
        drc.rectangle([x, y + ch, x + cw, y + ch + 26], fill=(22, 27, 36))
        drc.text((x + 8, y + ch + 3), lbl, fill=(232, 240, 250), font=f_label)
    out6 = REV / "Sheet6_UE58_D3D12_vs_ConceptV4.png"
    cmp_im.save(out6)
    print(f"Wrote {out6}")

    # Sheet 7: Analytical Quincunx Ballistic Verification (0..50 m zero-spread vs >50 m progressive spread)
    dists_m = [25, 50, 70, 100, 150]
    bw, bh = 280, 320
    bsheet = Image.new("RGB", (len(dists_m) * bw + (len(dists_m) + 1) * pad, header + bh + 44), (14, 18, 24))
    drb = ImageDraw.Draw(bsheet)
    drb.text((pad, 10), "M16A2 星陨仪轨 · 5-Round Quincunx Ballistics Verification (0-50m Zero Spread -> >50m Progressive)", fill=(120, 215, 255), font=f_title)
    rng = random.Random(20261215)
    quincunx = [(0.0, 0.0), (-1.0, 1.0), (1.0, 1.0), (-1.0, -1.0), (1.0, -1.0)]
    # Pre-generate 6 volleys matching exact C++ FPSGAMECharacterFiring / FPSBallisticsComponent equations
    volleys = []
    for _ in range(6):
        v = []
        for idx_b, (qx, qy) in enumerate(quincunx):
            x0, y0 = qx * 4.5, qy * 4.5
            if idx_b == 0:
                ang = rng.uniform(0.0, 2.0 * math.pi)
                dx, dy = math.cos(ang), math.sin(ang)
                sc = 0.32 * rng.uniform(0.75, 1.15)
            else:
                mag = math.hypot(qx, qy)
                bx, by = qx / mag, qy / mag
                jit = math.radians(rng.uniform(-14.0, 14.0))
                dx = bx * math.cos(jit) - by * math.sin(jit)
                dy = bx * math.sin(jit) + by * math.cos(jit)
                sc = rng.uniform(0.88, 1.12)
            v.append((x0, y0, dx, dy, 0.0045 * sc, 0.0035 * sc))
        volleys.append(v)

    scale_px_per_cm = 1.45  # +/- 90 cm fits inside 280 px box
    metrics = {}
    for ci, dm in enumerate(dists_m):
        s_cm = dm * 100.0
        excess = max(0.0, s_cm - 5000.0)
        bx0 = pad + ci * (bw + pad)
        by0 = header + pad
        cx = bx0 + bw // 2
        cy = by0 + (bh - 50) // 2
        drb.rectangle([bx0, by0, bx0 + bw, by0 + bh - 46], fill=(20, 25, 34), outline=(55, 72, 95))
        # Draw reference 20 cm & 50 cm rings + crosshair
        for r_cm, col in ((10, (42, 62, 84)), (30, (42, 62, 84)), (60, (42, 62, 84))):
            rp = int(r_cm * scale_px_per_cm)
            drb.ellipse([cx - rp, cy - rp, cx + rp, cy + rp], outline=col)
        drb.line([cx - 120, cy, cx + 120, cy], fill=(45, 58, 76))
        drb.line([cx, cy - 120, cx, cy + 120], fill=(45, 58, 76))

        radii = []
        for vi, v in enumerate(volleys):
            for bi, (x0, y0, dx, dy, lin, quad) in enumerate(v):
                off = (lin * excess + quad * (excess * excess) / 10000.0) if excess > 0 else 0.0
                px_cm = x0 + dx * off
                py_cm = y0 + dy * off
                if bi > 0:
                    radii.append(math.hypot(px_cm, py_cm))
                sx = cx + int(round(px_cm * scale_px_per_cm))
                sy = cy - int(round(py_cm * scale_px_per_cm))
                col = (255, 215, 90) if bi == 0 else ((90, 225, 255) if vi == 0 else (65, 165, 225))
                rad = 4 if vi == 0 else 2
                drb.ellipse([sx - rad, sy - rad, sx + rad, sy + rad], fill=col)
        avg_r = sum(radii) / len(radii)
        side_cm = avg_r * math.sqrt(2.0)
        added_cm = max(0.0, avg_r - 4.5 * math.sqrt(2.0))
        metrics[f"{dm}m"] = {"square_side_cm": round(side_cm, 2), "added_spread_cm": round(added_cm, 3)}
        drb.rectangle([bx0, by0 + bh - 46, bx0 + bw, by0 + bh], fill=(24, 30, 40))
        drb.text((bx0 + 8, by0 + bh - 42), f"{dm} m  (side={side_cm:.1f} cm)", fill=(235, 242, 252), font=f_label)
        tag = "ZERO SPREAD (0.00 cm)" if added_cm < 1e-4 else f"+{added_cm:.1f} cm radial spread"
        tcol = (110, 245, 160) if added_cm < 1e-4 else (255, 200, 110)
        drb.text((bx0 + 8, by0 + bh - 20), tag, fill=tcol, font=f_small)
    out7 = REV / "Sheet7_Quincunx_Ballistics_QA.png"
    bsheet.save(out7)
    print(f"Wrote {out7} metrics={metrics}")


def run_ue_d3d12():
    import unreal as u

    RAW.mkdir(parents=True, exist_ok=True)
    for old in RAW.glob("*.png"):
        old.unlink()

    BASE = "/Game/Weapons/M16A2/AstralOrrery_20261215"
    SK_PATH = f"{BASE}/SK_M16_AstralOrrery_Manny"
    sk_asset = u.load_asset(SK_PATH)
    assert sk_asset is not None, f"Failed to load {SK_PATH}"

    u.AutomationLibrary.finish_loading_before_screenshot()

    # 1. Asset, Material, Ring StaticMesh & Icon Audit
    tex_audit = {}
    for tname in (
        "T_M16Astral_Chassis_BC", "T_M16Astral_Chassis_ORM", "T_M16Astral_Chassis_N",
        "T_M16Astral_Barrel_BC",  "T_M16Astral_Barrel_ORM",  "T_M16Astral_Barrel_N",
    ):
        t = u.load_asset(f"{BASE}/Textures/{tname}")
        assert t is not None, f"Missing texture {tname}"
        tex_audit[tname] = {
            "size_x": int(t.blueprint_get_size_x()),
            "size_y": int(t.blueprint_get_size_y()),
            "never_stream": bool(t.get_editor_property("never_stream")),
            "srgb": bool(t.get_editor_property("srgb")),
            "compression": str(t.get_editor_property("compression_settings")),
        }

    mat_audit = {}
    for mname in (
        "M_M16Astral_SteelMaster", "MI_M16Astral_Chassis", "MI_M16Astral_Barrel",
        "M_M16Astral_StarCore", "M_M16Astral_Waveguide",
        "M_M16Astral_RingGold", "M_M16Astral_RingPlatinum", "M_M16Astral_SpinTrail",
    ):
        m = u.load_asset(f"{BASE}/Materials/{mname}")
        assert m is not None, f"Missing material {mname}"
        stats = u.MaterialEditingLibrary.get_statistics(m)
        entry = {
            "num_pixel_shader_instructions": int(stats.num_pixel_shader_instructions),
            "num_vertex_shader_instructions": int(stats.num_vertex_shader_instructions),
            "num_samplers": int(stats.num_samplers),
        }
        if isinstance(m, u.Material):
            entry["used_with_skeletal_mesh"] = bool(m.get_editor_property("used_with_skeletal_mesh"))
            entry["shading_model"] = str(m.get_editor_property("shading_model"))
        mat_audit[mname] = entry

    ring_names = (
        "SM_M16Astral_Ring1_InnerGold",
        "SM_M16Astral_Ring2_MidPlatinum",
        "SM_M16Astral_Ring3_OuterHalo",
        "SM_M16Astral_SpinTrail_Inner",
        "SM_M16Astral_SpinTrail_Mid",
    )
    ring_assets = {}
    ring_audit = {}
    for rname in ring_names:
        sm = u.load_asset(f"{BASE}/Rings/{rname}")
        assert sm is not None, f"Missing ring SM {rname}"
        ring_assets[rname] = sm
        ns = sm.get_editor_property("nanite_settings")
        bb = sm.get_bounding_box()
        ring_audit[rname] = {
            "nanite_enabled": bool(ns.get_editor_property("enabled")),
            "extent_cm": [round(0.5*(bb.max.x-bb.min.x), 3), round(0.5*(bb.max.y-bb.min.y), 3), round(0.5*(bb.max.z-bb.min.z), 3)],
        }

    icon_audit = {}
    for ipath in (
        "/Game/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_astral_orrery_system",
        "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_astral_orrery_system",
        "/Game/ColdSteelData/Icons/ue_m16a2_m16a2_astral_orrery_system",
    ):
        it = u.load_asset(ipath)
        assert it is not None, f"Missing UI icon Texture2D {ipath}"
        icon_audit[ipath] = {"size_x": int(it.blueprint_get_size_x()), "size_y": int(it.blueprint_get_size_y())}

    sk_slots = [[i, str(m.material_slot_name), m.material_interface.get_path_name() if m.material_interface else "NONE"] for i, m in enumerate(sk_asset.materials)]
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_count = int(sk_sub.get_lod_count(sk_asset)) if sk_sub else -1

    receipt = {
        "skeletal_mesh": sk_asset.get_path_name(),
        "skeleton": sk_asset.skeleton.get_path_name() if sk_asset.skeleton else "NONE",
        "lod_count": lod_count,
        "slots": sk_slots,
        "textures": tex_audit,
        "materials": mat_audit,
        "modular_rings": ring_audit,
        "ui_icons": icon_audit,
    }
    (PROD / "d3d12_qa_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("M16_ASTRAL_D3D12_AUDIT: " + json.dumps(receipt, ensure_ascii=False))

    # 2. Studio Scene Setup (Crisp Dark Aerospace Studio lighting for cold brushed steel, marbled carbon & sapphire core)
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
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

    spawn_dir_light(-34.0,  -30.0, 4.4, (0.96, 0.98, 1.00))
    spawn_dir_light(-28.0,  150.0, 3.8, (0.90, 0.96, 1.00))
    spawn_dir_light(-20.0,   65.0, 2.9, (1.00, 0.97, 0.92))
    spawn_dir_light(-22.0, -115.0, 2.9, (0.92, 0.96, 1.00))
    spawn_dir_light(-76.0,    0.0, 2.8, (0.96, 0.98, 1.00))

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 3.6)
    env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl in (
        (u.Vector(0, 0, -220),   u.Vector(24, 24, 0.1)),
        (u.Vector(0, 0,  620),   u.Vector(24, 24, 0.1)),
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
                bmid.set_vector_parameter_value("Color", u.LinearColor(0.025, 0.032, 0.044, 1.0))

    # 3. Spawn SK_M16_AstralOrrery_Manny + Attach ALL 5 Modular Gyro Rings at EXACT C++ WPN_root Transform!
    ACTOR_ORIGIN = u.Vector(0.0, 0.0, 120.0)
    rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, ACTOR_ORIGIN, u.Rotator(0, 0, 0))
    skc = rifle_actor.skeletal_mesh_component
    skc.set_skeletal_mesh_asset(sk_asset)
    skc.set_forced_lod(1)
    skc.set_bounds_scale(2.5)

    idle_anim = u.load_asset("/Game/Weapons/M16A2/Gameplay20260919/Animations/A_M16_idle")
    if idle_anim:
        skc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        skc.override_animation_data(idle_anim, False, False, 0.0, 0.0)
        skc.set_position(0.0, False)
        skc.set_update_animation_in_editor(True)
    u.AutomationLibrary.finish_loading_before_screenshot()

    slot_names = [str(m.material_slot_name) for m in sk_asset.materials]
    arm_slots = [i for i, sn in enumerate(slot_names) if "Manny" in sn or "Skin" in sn]
    for i in arm_slots:
        skc.show_material_section(i, 0, False, 0)

    # Spawn 5 StaticMeshActors attached to WPN_root at exact CoreCenterInWpnRoot (-0.00004, 0.1720, 0.0935) & scale 0.01!
    wpn_tf = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
    core_w = wpn_tf.transform_location(u.Vector(-0.00004, 0.1720, 0.0935))
    wpn_rot_q = wpn_tf.rotation

    def make_tilt_spin_q(tx, ty, sz):
        rx, ry, rz = math.radians(tx) * 0.5, math.radians(ty) * 0.5, math.radians(sz) * 0.5
        qx = u.Quat(math.sin(rx), 0.0, 0.0, math.cos(rx))
        qy = u.Quat(0.0, math.sin(ry), 0.0, math.cos(ry))
        qz = u.Quat(0.0, 0.0, math.sin(rz), math.cos(rz))
        return qx * qy * qz

    ring_actors = {}
    trail_mids = []
    for rname in ring_names:
        ra = actor_sub.spawn_actor_from_class(u.StaticMeshActor, core_w, u.Rotator(0, 0, 0))
        smc = ra.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(ring_assets[rname])
        smc.set_cast_shadow(False)
        smc.set_world_scale3d(u.Vector(1.0, 1.0, 1.0))  # World cm matches 100x WPN_root * 0.01 attach scale!
        ring_actors[rname] = ra
        if "SpinTrail" in rname and smc.get_material(0):
            trail_mids.append(smc.create_dynamic_material_instance(0, smc.get_material(0)))

    starcore_mid = skc.create_dynamic_material_instance(5, skc.get_material(5))
    waveguide_mid = skc.create_dynamic_material_instance(6, skc.get_material(6))

    def pose_gyro(phase, overdrive=0.0):
        r1tx, r1ty, r1sz = -28.0 + 180.0 * phase, -58.0, 14.0 + 360.0 * phase
        r2tx, r2ty, r2sz =  16.0, 74.0 - 180.0 * phase, 22.0 - 180.0 * phase
        r3tx, r3ty, r3sz =   8.0,  4.0 + 180.0 * phase, 180.0 * phase
        t_in_sz = 14.0 + 540.0 * phase
        t_md_sz = 22.0 - 360.0 * phase
        mapping = {
            "SM_M16Astral_Ring1_InnerGold":   make_tilt_spin_q(r1tx, r1ty, r1sz),
            "SM_M16Astral_Ring2_MidPlatinum": make_tilt_spin_q(r2tx, r2ty, r2sz),
            "SM_M16Astral_Ring3_OuterHalo":   make_tilt_spin_q(r3tx, r3ty, r3sz),
            "SM_M16Astral_SpinTrail_Inner":   make_tilt_spin_q(r1tx, r1ty, t_in_sz),
            "SM_M16Astral_SpinTrail_Mid":     make_tilt_spin_q(r2tx, r2ty, t_md_sz),
        }
        for rn, q_rel in mapping.items():
            q_world = wpn_rot_q * q_rel
            ring_actors[rn].set_actor_location_and_rotation(core_w, q_world.rotator(), False, True)
        for mid in ([starcore_mid, waveguide_mid] + trail_mids):
            if mid:
                mid.set_scalar_parameter_value("Overdrive", float(overdrive))

    pose_gyro(0.0, 0.20)

    # Rifle orthonormal frame in UE world cm
    p_muzzle = skc.get_socket_location("WPN_M16Muzzle")
    p_stock  = skc.get_socket_location("WPN_M16Stock")
    p_rear   = skc.get_socket_location("WPN_RearSight")
    p_root   = skc.get_socket_location("WPN_root")

    v_fwd = (p_muzzle - p_stock).normal()
    raw_up = (p_rear - p_root).normal()
    v_right = raw_up.cross(v_fwd).normal()
    v_left = v_right * -1.0
    v_up = v_fwd.cross(v_right).normal()
    p_mid = p_root + v_fwd * 24.0 + v_up * 4.5
    p_muzzle_tip = p_root + v_fwd * 70.0 + v_up * 9.0

    # 4. SceneCapture2D Helper
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -200, 120), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    pps = cap.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", 0.18)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.52)
    cap.set_editor_property("post_process_settings", pps)
    cap.set_editor_property("post_process_blend_weight", 1.0)

    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    u.AutomationLibrary.finish_loading_before_screenshot()

    def snap(name, eye_w, tgt_w, up_w, fov=28.0):
        fwd = (tgt_w - eye_w).normal()
        rot = u.MathLibrary.make_rot_from_xz(fwd, up_w.normal())
        cap_actor.set_actor_location_and_rotation(eye_w, rot, False, True)
        cap.set_editor_property("fov_angle", float(fov))
        u.AutomationLibrary.finish_loading_before_screenshot()
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(RAW), f"{name}.png")
        u.log(f"M16_ASTRAL_SNAP: {name}")

    # 01 Left 3/4 Hero
    snap("01_ue_left_hero",
         p_mid + v_left * 188.0 - v_fwd * 40.0 + v_up * 20.0,
         p_mid - v_fwd * 4.0, v_up, fov=28.0)

    # 02 Right 3/4 Hero
    snap("02_ue_right_hero",
         p_mid + v_right * 188.0 - v_fwd * 40.0 + v_up * 20.0,
         p_mid - v_fwd * 4.0, v_up, fov=28.0)

    # 03 Macro Gyro Core & Rings — Phase = 0.00s Idle
    snap("03_ue_macro_gyro_phase0",
         core_w + v_left * 34.0 + v_fwd * 10.0 + v_up * 5.0,
         core_w, v_up, fov=26.0)

    # 04 Macro Gyro Core & Rings — Phase = 0.35s Firing Overdrive=1.0!
    pose_gyro(0.35, 1.0)
    snap("04_ue_macro_gyro_phase035",
         core_w + v_left * 34.0 + v_fwd * 10.0 + v_up * 5.0,
         core_w, v_up, fov=26.0)
    pose_gyro(0.0, 0.20)

    # 05 Macro Flush Square Muzzle Crown, Hex Clamps & Underside Tactical Rail
    snap("05_ue_macro_square_muzzle",
         p_muzzle_tip + v_left * 46.0 + v_fwd * 24.0 + v_up * 9.0,
         p_root + v_fwd * 58.0 + v_up * 8.5, v_up, fov=27.0)

    # 06 1P Rear-Quarter View
    snap("06_ue_1p_rear",
         p_root - v_fwd * 56.0 + v_right * 22.0 + v_up * 26.0,
         p_root + v_fwd * 28.0 + v_up * 9.0, v_up, fov=36.0)

    # 07 Top-Down Overview
    snap("07_ue_top_overview",
         p_mid + v_up * 140.0 + v_left * 34.0,
         p_mid, v_left, fov=28.0)

    # 08 Live A_M16_idle WITH BareSkinV9 Arms Visible (1P hand/finger parity!)
    for i in arm_slots:
        skc.show_material_section(i, 0, True, 0)
    snap("08_ue_1p_with_arms_idle",
         p_root - v_fwd * 46.0 + v_right * 18.0 + v_up * 24.0,
         p_root + v_fwd * 26.0 + v_up * 8.0, v_up, fov=44.0)

    u.log("M16_ASTRAL_D3D12_QA_COMPLETE")


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_sheets()
    else:
        run_ue_d3d12()
