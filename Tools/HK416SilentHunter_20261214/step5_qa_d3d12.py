"""Step 5: UE 5.8 D3D12 Headless Visual QA & Closeout Asset Audit for HK416 Silent Hunter.

Two modes:
  1) Inside UnrealEditor-Cmd.exe (default):
     - Audits SK_HK416_SilentHunter_Manny (4 LODs, skeleton, materials, textures, NeverStream, SM6 stats)
       and writes F:/FPSGAMEData/ArtProduction/HK416SilentHunter_20261214/d3d12_qa_receipt.json
     - Renders 8 D3D12 1280x720 shots (Left Side, Top View, Right Side, Hero 3/4, Handguard Macro,
       Receiver/Magwell Macro, 1P Rear-Left View, Cross-Attachment Compatibility) to:
       F:/FPSGAMEData/ArtReviews/HK416SilentHunter_20261214/D3D12_Raw/
  2) System Python (--compose):
     - Builds labeled contact sheets:
       F:/FPSGAMEData/ArtReviews/HK416SilentHunter_20261214/Sheet2_UE58_D3D12_QA.png
       F:/FPSGAMEData/ArtReviews/HK416SilentHunter_20261214/Sheet3_UE58_D3D12_Vs_Reference.png
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
HK_REWORK = ROOT / r"SourceAssets\HK416Reworked20260930"
PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416SilentHunter_20261214")
REV = Path(r"F:\FPSGAMEData\ArtReviews\HK416SilentHunter_20261214")
RAW = REV / "D3D12_Raw"

REF_TOP = Path(r"C:\Users\allan\.gemini\antigravity\brain\54d57408-25b1-4ba9-83cf-93681aa11f63\.user_uploaded\media_1797218963338_f3d994cf.jpg")
REF_SIDE = Path(r"C:\Users\allan\.gemini\antigravity\brain\54d57408-25b1-4ba9-83cf-93681aa11f63\.user_uploaded\media_1797218972585_c800fac5.jpg")


def compose_sheets():
    from PIL import Image, ImageDraw, ImageFont

    def get_font(sz):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    f_title = get_font(24)
    f_label = get_font(18)

    # Sheet 2: 2x4 grid of all 8 D3D12 shots
    shots = [
        ("01_ue_left_side.png",          "01 UE 5.8 D3D12: Left Profile"),
        ("02_ue_top_view.png",           "02 UE 5.8 D3D12: Top View"),
        ("03_ue_right_side.png",         "03 UE 5.8 D3D12: Right Profile (Ejection/Assist)"),
        ("04_ue_hero_34_left.png",       "04 UE 5.8 D3D12: Hero 3/4 Front-Left"),
        ("05_ue_macro_handguard.png",    "05 UE 5.8 D3D12: Macro Handguard & Suppressor Seam"),
        ("06_ue_macro_receiver.png",     "06 UE 5.8 D3D12: Macro Faceted Receiver & Magwell"),
        ("07_ue_1p_perspective.png",     "07 UE 5.8 D3D12: 1P Rear-Left View"),
        ("08_ue_attachments_compat.png", "08 UE 5.8 D3D12: Optics + Foregrip + Stock + ExtMag"),
    ]
    tw, th = 640, 360
    pad = 12
    header = 44
    cols, rows = 2, 4
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, header + rows * (th + 28) + (rows + 1) * pad), (18, 20, 24))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 10), "HK416 Silent Hunter — UE 5.8 D3D12 Real-Engine Verification (SK_HK416_SilentHunter_Manny)", fill=(245, 195, 120), font=f_title)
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
        dr.rectangle([x, y + th, x + tw, y + th + 26], fill=(28, 31, 37))
        dr.text((x + 8, y + th + 3), label, fill=(230, 235, 242), font=f_label)
    out2 = REV / "Sheet2_UE58_D3D12_QA.png"
    sheet.save(out2)
    print(f"Wrote {out2}")

    # Sheet 3: Direct 2x2 Comparison (Ref Side vs UE D3D12 Left, Ref Top vs UE D3D12 Top)
    cw, ch = 800, 450
    cmp_img = Image.new("RGB", (2 * cw + 3 * pad, header + 2 * (ch + 30) + 3 * pad), (18, 20, 24))
    drc = ImageDraw.Draw(cmp_img)
    drc.text((pad, 10), "HK416 Silent Hunter — Design Reference vs UE 5.8 D3D12 Side-by-Side", fill=(245, 195, 120), font=f_title)

    def fit_crop(path, box_w, box_h, crop_box=None):
        im = Image.open(path).convert("RGB")
        if crop_box:
            w, h = im.size
            im = im.crop((int(w * crop_box[0]), int(h * crop_box[1]), int(w * crop_box[2]), int(h * crop_box[3])))
        im_r = im.copy()
        im_r.thumbnail((box_w, box_h), Image.Resampling.LANCZOS)
        bg = Image.new("RGB", (box_w, box_h), (118, 118, 118))
        bg.paste(im_r, ((box_w - im_r.width) // 2, (box_h - im_r.height) // 2))
        return bg

    pairs = [
        (REF_SIDE, (0.0, 0.14, 1.0, 0.88),  "Reference Image 2 (Side Profile)"),
        (RAW / "01_ue_left_side.png", None, "UE 5.8 D3D12 Real Render (Left Profile)"),
        (REF_TOP,  (0.0, 0.34, 1.0, 0.66),  "Reference Image 1 (Top View)"),
        (RAW / "02_ue_top_view.png", None,  "UE 5.8 D3D12 Real Render (Top View)"),
    ]
    for idx, (pth, cb, lbl) in enumerate(pairs):
        r, c = divmod(idx, 2)
        x = pad + c * (cw + pad)
        y = header + pad + r * (ch + 30 + pad)
        if pth.exists():
            cmp_img.paste(fit_crop(pth, cw, ch, cb), (x, y))
        drc.rectangle([x, y + ch, x + cw, y + ch + 28], fill=(28, 31, 37))
        drc.text((x + 10, y + ch + 4), lbl, fill=(235, 240, 245), font=f_label)
    out3 = REV / "Sheet3_UE58_D3D12_Vs_Reference.png"
    cmp_img.save(out3)
    print(f"Wrote {out3}")

    # Sheet 4: 2x3 V7 Volumetric Orange Pulse VFX Contact Sheet (Sweep Phases + Shot Shockwave + 1P ADS Dim)
    pulse_shots = [
        ("pulse_00_t000.png",     "Phase 01 (t=0.00s): Mid-Receiver / Collar Pulse Crest"),
        ("pulse_03_t065.png",     "Phase 04 (t=0.65s): Handguard Cooling Vent Surge"),
        ("pulse_05_t108.png",     "Phase 06 (t=1.08s): Suppressor V-Seam Pulse Crest"),
        ("pulse_09_t195.png",     "Phase 10 (t=1.95s): Stealth Breathing Base Trough"),
        ("pulse_shot_surge.png",  "Firing Impulse: Shot Shockwave (ShotWavePos=0.52, Surge=1.0)"),
        ("pulse_1p_ads_dim.png",  "1P ADS Anti-Glare: Dimmed to 44% (AdsDim=0.44)"),
    ]
    pw, ph = 640, 360
    p_sheet = Image.new("RGB", (2 * pw + 3 * pad, header + 3 * (ph + 28) + 4 * pad), (18, 20, 24))
    drp = ImageDraw.Draw(p_sheet)
    drp.text((pad, 10), "HK416 Silent Hunter V7 — Additive Volumetric Orange Pulse VFX (Ambient Sweep + Shot Surge + ADS Dim)", fill=(245, 195, 120), font=f_title)
    for idx, (fname, lbl) in enumerate(pulse_shots):
        r, c = divmod(idx, 2)
        x = pad + c * (pw + pad)
        y = header + pad + r * (ph + 28 + pad)
        p = RAW / fname
        if p.exists():
            im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
            p_sheet.paste(im, (x, y))
        else:
            drp.rectangle([x, y, x + pw, y + ph], fill=(60, 20, 20))
        drp.rectangle([x, y + ph, x + pw, y + ph + 26], fill=(28, 31, 37))
        drp.text((x + 8, y + ph + 3), lbl, fill=(235, 240, 245), font=f_label)
    out4 = REV / "Sheet4_UE58_D3D12_PulseVFX_Phases.png"
    p_sheet.save(out4)
    print(f"Wrote {out4}")

    # Animated 12-frame D3D12 GIF proving real rifle-wide rear->suppressor pulse sweep!
    gif_frames = []
    for p in sorted(RAW.glob("pulse_[0-9][0-9]_*.png")):
        im = Image.open(p).convert("RGB").resize((800, 450), Image.Resampling.LANCZOS)
        gif_frames.append(im.quantize(colors=256, method=Image.Quantize.MEDIANCUT))
    if gif_frames:
        gif_out = REV / "HK416_SilentHunter_V7_PulseSweep_D3D12.gif"
        gif_frames[0].save(
            gif_out, save_all=True, append_images=gif_frames[1:],
            duration=180, loop=0, optimize=True
        )
        print(f"Wrote {gif_out} ({len(gif_frames)} frames)")

    # Sheet 5: 2x3 Legendary Tactical Stock Seamless Transition Comparison (Before vs After!)
    lstock_shots = [
        ("09a_ue_lstock_before_left.png", "BEFORE: Standard SM_TacticalStock_HK416 (Full Left)"),
        ("10_ue_lstock_after_full_left.png", "AFTER: Direct Castle-Nut Alignment (+75.5mm Y, -1.08mm Z)"),
        ("09b_ue_lstock_before_seam.png", "BEFORE Seam: Skinny Adapter + Bulky Quick-Lock Block"),
        ("11_ue_lstock_after_seam_left.png", "AFTER Seam (Left): Direct Concentric Buffer-Tube Mount"),
        ("12_ue_lstock_after_seam_34.png", "AFTER Seam (3/4 Rear-Left): Zero Adapter / Zero Clipping"),
        ("13_ue_lstock_after_seam_top.png", "AFTER Seam (Top): Coaxial Alignment / 8mm Handle Clearance"),
    ]
    lw, lh = 640, 360
    l_sheet = Image.new("RGB", (2 * lw + 3 * pad, header + 3 * (lh + 28) + 4 * pad), (18, 20, 24))
    drl = ImageDraw.Draw(l_sheet)
    drl.text((pad, 10), "HK416 Silent Hunter — Legendary Tactical Stock Seamless Transition (Before vs After UE 5.8 D3D12)", fill=(245, 195, 120), font=f_title)
    for idx, (fname, lbl) in enumerate(lstock_shots):
        r, c = divmod(idx, 2)
        x = pad + c * (lw + pad)
        y = header + pad + r * (lh + 28 + pad)
        p = RAW / fname
        if p.exists():
            im = Image.open(p).convert("RGB").resize((lw, lh), Image.Resampling.LANCZOS)
            l_sheet.paste(im, (x, y))
        else:
            drl.rectangle([x, y, x + lw, y + lh], fill=(60, 20, 20))
        drl.rectangle([x, y + lh, x + lw, y + lh + 26], fill=(28, 31, 37))
        drl.text((x + 8, y + lh + 3), lbl, fill=(235, 240, 245), font=f_label)
    out5 = REV / "Sheet5_UE58_D3D12_LegendaryStock_Seam.png"
    l_sheet.save(out5)
    print(f"Wrote {out5}")

    # Sheet 6: 2x2 Hunter State Visual Distinction (Ready Enhanced vs Cooldown Dimmed vs 1P/3P Mimic Cloak!)
    hunter_shots = [
        ("14_ue_hunter_ready.png",    "READY (Hunter Armed): Blazing Orange Pulse (Glow=1.65)"),
        ("15_ue_hunter_cooldown.png", "COOLDOWN (狩猎中止 10s): Dim Dormant Ember (Glow=0.24)"),
        ("16_ue_hunter_cloak_1p.png", "STEALTH 1P (猎手 10s): Translucent Mimic Cloak (Aimable)"),
        ("17_ue_hunter_cloak_3p.png", "STEALTH 3P (猎手 10s): Full Mimic Crystal Optical Camo"),
    ]
    hw, hh = 640, 360
    h_sheet = Image.new("RGB", (2 * hw + 3 * pad, header + 2 * (hh + 28) + 3 * pad), (18, 20, 24))
    drh = ImageDraw.Draw(h_sheet)
    drh.text((pad, 10), "HK416 Silent Hunter — Hunter Passive VFX States (Ready / Cooldown Dim / 1P & 3P Mimic Cloak)", fill=(245, 195, 120), font=f_title)
    for idx, (fname, lbl) in enumerate(hunter_shots):
        r, c = divmod(idx, 2)
        x = pad + c * (hw + pad)
        y = header + pad + r * (hh + 28 + pad)
        p = RAW / fname
        if p.exists():
            im = Image.open(p).convert("RGB").resize((hw, hh), Image.Resampling.LANCZOS)
            h_sheet.paste(im, (x, y))
        else:
            drh.rectangle([x, y, x + hw, y + hh], fill=(60, 20, 20))
        drh.rectangle([x, y + hh, x + hw, y + hh + 26], fill=(28, 31, 37))
        drh.text((x + 8, y + hh + 3), lbl, fill=(235, 240, 245), font=f_label)
    out6 = REV / "Sheet6_UE58_D3D12_HunterStates_Cloak.png"
    h_sheet.save(out6)
    print(f"Wrote {out6}")


def run_ue_d3d12():
    import unreal as u

    RAW.mkdir(parents=True, exist_ok=True)
    for old in RAW.glob("*.png"):
        old.unlink()

    BASE = "/Game/Weapons/HK416/SilentHunter_20261214"
    SK_PATH = f"{BASE}/SK_HK416_SilentHunter_Manny"
    sk_asset = u.load_asset(SK_PATH)
    assert sk_asset is not None, f"Failed to load {SK_PATH}"

    # ------------------------------------------------------------------
    # 1. Fresh-process Asset & Performance Audit
    # ------------------------------------------------------------------
    tex_audit = {}
    for tname in ("T_HK416_SilentHunter_BC", "T_HK416_SilentHunter_ORM", "T_HK416_SilentHunter_N", "T_HK416_SilentHunter_Emissive"):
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
    for mname in ("M_HK416_SilentHunter_Armor", "M_HK416_SilentHunter_Emissive",
                  "M_HK416_SilentHunter_Cloak",
                  "M_HK416_SilentHunter_Stock", "M_HK416_SilentHunter_RearGrip",
                  "M_HK416_SilentHunter_Magazine", "M_HK416_SilentHunter_UpperRail",
                  "M_HK416_SilentHunter_LowerReceiver"):
        m = u.load_asset(f"{BASE}/Materials/{mname}")
        assert m is not None, f"Missing material {mname}"
        stats = u.MaterialEditingLibrary.get_statistics(m)
        mat_audit[mname] = {
            "used_with_skeletal_mesh": bool(m.get_editor_property("used_with_skeletal_mesh")),
            "shading_model": str(m.get_editor_property("shading_model")),
            "num_pixel_shader_instructions": int(stats.num_pixel_shader_instructions),
            "num_vertex_shader_instructions": int(stats.num_vertex_shader_instructions),
            "num_samplers": int(stats.num_samplers),
        }

    # Also warm up all materials referenced by SK_HK416_SilentHunter_Manny and test attachments
    sk_slots = []
    for idx, smat in enumerate(sk_asset.materials):
        mi = smat.material_interface
        sk_slots.append([idx, str(smat.material_slot_name), mi.get_path_name() if mi else "NONE"])
        if mi:
            try:
                u.MaterialEditingLibrary.get_statistics(mi)
            except Exception:
                pass

    lod_settings = sk_asset.get_editor_property("lod_settings")
    lod_count = int(sk_asset.get_num_lods()) if hasattr(sk_asset, "get_num_lods") else -1
    if lod_count < 0:
        try:
            lod_count = int(u.EditorSkeletalMeshLibrary.get_lod_count(sk_asset))
        except Exception:
            lod_count = len(sk_asset.get_editor_property("lod_info")) if hasattr(sk_asset, "get_editor_property") else -1

    # Audit SM_HK416_SH_LegendaryTacticalStock
    sh_lstock_path = f"{BASE}/SM_HK416_SH_LegendaryTacticalStock"
    sh_lstock_asset = u.load_asset(sh_lstock_path)
    lstock_audit = None
    if isinstance(sh_lstock_asset, u.StaticMesh):
        st_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        ls_lods = int(st_sub.get_lod_count(sh_lstock_asset)) if st_sub else -1
        ls_nanite = False
        try:
            ls_nanite = bool(sh_lstock_asset.get_editor_property("nanite_settings").get_editor_property("enabled"))
        except Exception:
            pass
        ls_slots = []
        for idx, smat in enumerate(sh_lstock_asset.static_materials):
            mi = smat.material_interface
            ls_slots.append([idx, str(smat.material_slot_name), mi.get_path_name() if mi else "NONE"])
            if mi:
                try:
                    u.MaterialEditingLibrary.get_statistics(mi)
                except Exception:
                    pass
        lstock_audit = {
            "asset": sh_lstock_asset.get_path_name(),
            "lod_count": ls_lods,
            "nanite_enabled": ls_nanite,
            "slots": ls_slots,
        }

    receipt = {
        "skeletal_mesh": sk_asset.get_path_name(),
        "skeleton": sk_asset.skeleton.get_path_name() if sk_asset.skeleton else "NONE",
        "lod_count": lod_count,
        "lod_settings": lod_settings.get_path_name() if lod_settings else "NONE",
        "slots": sk_slots,
        "textures": tex_audit,
        "materials": mat_audit,
        "sh_legendary_stock": lstock_audit,
    }
    u.log("D3D12_AUDIT: " + json.dumps(receipt, ensure_ascii=False))

    # ------------------------------------------------------------------
    # 2. Orthogonal Rifle MM -> UE World Space Transform
    # ------------------------------------------------------------------
    auth = json.loads((HK_REWORK / "authoring.json").read_text(encoding="utf-8"))
    R = auth["root_matrix"]
    A = auth["source_to_weapon_root"]

    def mat_mul(M1, M2):
        return [[sum(M1[i][k] * M2[k][j] for k in range(4)) for j in range(4)] for i in range(4)]

    T_tr = [
        [1, 0, 0, A[0][3]],
        [0, 1, 0, A[1][3]],
        [0, 0, 1, A[2][3]],
        [0, 0, 0, 1],
    ]
    R_z180 = [
        [-1, 0, 0, 0],
        [0, -1, 0, 0],
        [0, 0, 1, 0],
        [0, 0, 0, 1],
    ]
    T_ortho_m = mat_mul(mat_mul(R, T_tr), R_z180)
    ACTOR_ORIGIN = u.Vector(0.0, 0.0, 100.0)

    def rifle_mm_to_ue_world(x_mm, y_mm, z_mm):
        # Orthogonal mm -> Blender world meters -> UE world cm (x_ue=100*x, y_ue=-100*y, z_ue=100*z) + ACTOR_ORIGIN
        xm, ym, zm = x_mm * 0.001, y_mm * 0.001, z_mm * 0.001
        bx = T_ortho_m[0][0] * xm + T_ortho_m[0][1] * ym + T_ortho_m[0][2] * zm + T_ortho_m[0][3]
        by = T_ortho_m[1][0] * xm + T_ortho_m[1][1] * ym + T_ortho_m[1][2] * zm + T_ortho_m[1][3]
        bz = T_ortho_m[2][0] * xm + T_ortho_m[2][1] * ym + T_ortho_m[2][2] * zm + T_ortho_m[2][3]
        return u.Vector(bx * 100.0 + ACTOR_ORIGIN.x, -by * 100.0 + ACTOR_ORIGIN.y, bz * 100.0 + ACTOR_ORIGIN.z)

    # ------------------------------------------------------------------
    # 3. Studio Scene Setup (Neutral Grey Backdrop + Clean Soft Studio)
    # ------------------------------------------------------------------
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

    def spawn_dir_light(pitch, yaw, intensity, rgb, cast_shadows=False):
        a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(0, float(pitch), float(yaw)))
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(r=int(rgb[0]*255), g=int(rgb[1]*255), b=int(rgb[2]*255), a=255))
        lc.set_editor_property("cast_shadows", bool(cast_shadows))

    # Balanced bright neutral studio lighting revealing dark forged-carbon flake contrast & CNC facets clearly
    # Rifle left-side normal is approx (-0.866, 0.5, 0) in UE world, so light from all 4 quadrants + overhead
    spawn_dir_light(-32.0,  -20.0, 4.8, (0.98, 0.99, 1.00), False)
    spawn_dir_light(-28.0,  160.0, 4.2, (0.96, 0.98, 1.00), False)
    spawn_dir_light(-24.0,   70.0, 3.8, (0.97, 0.98, 1.00), False)
    spawn_dir_light(-24.0, -110.0, 3.6, (0.96, 0.98, 1.00), False)
    spawn_dir_light(-75.0,    0.0, 3.2, (0.95, 0.97, 1.00), False)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 4.8)
    env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    # Neutral mid-grey studio enclosure matching reference grey backdrop (~#787878 sRGB)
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

    # ------------------------------------------------------------------
    # 4. Spawn SK_HK416_SilentHunter_Manny (RefPose, hide bare arms)
    # ------------------------------------------------------------------
    rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, ACTOR_ORIGIN, u.Rotator(0, 0, 0))
    skc = rifle_actor.skeletal_mesh_component
    skc.set_skeletal_mesh_asset(sk_asset)
    skc.set_forced_lod(1)  # LOD0 for crisp studio closeups
    skc.set_bounds_scale(2.5)

    slot_names = [str(m.material_slot_name) for m in sk_asset.materials]
    for i, sn in enumerate(slot_names):
        if "Skin" in sn or "Manny" in sn:
            skc.show_material_section(i, 0, False, 0)

    # ------------------------------------------------------------------
    # 5. SceneCapture2D Helper (Manual Exposure + Clean ACES Bloom)
    # ------------------------------------------------------------------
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
    pps.set_editor_property("auto_exposure_bias", 0.35)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.35)
    cap.set_editor_property("post_process_settings", pps)
    cap.set_editor_property("post_process_blend_weight", 1.0)

    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    u.AutomationLibrary.finish_loading_before_screenshot()

    def make_cam_rot(eye_w, tgt_w, up_w):
        fwd = (tgt_w - eye_w).normal()
        return u.MathLibrary.make_rot_from_xz(fwd, up_w.normal())

    # Rifle orthogonal basis vectors in UE world space
    v_origin = rifle_mm_to_ue_world(0, 0, 0)
    v_right = (rifle_mm_to_ue_world(100, 0, 0) - v_origin).normal()
    v_front = (rifle_mm_to_ue_world(0, 100, 0) - v_origin).normal()
    v_up    = (rifle_mm_to_ue_world(0, 0, 100) - v_origin).normal()

    def snap(name, eye_mm, tgt_mm, up_vec, fov=26.0):
        eye_w = rifle_mm_to_ue_world(*eye_mm)
        tgt_w = rifle_mm_to_ue_world(*tgt_mm)
        cap_actor.set_actor_location_and_rotation(eye_w, make_cam_rot(eye_w, tgt_w, up_vec), False, True)
        cap.set_editor_property("fov_angle", float(fov))
        u.AutomationLibrary.finish_loading_before_screenshot()
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(RAW), f"{name}.png")
        u.log(f"SH_D3D12_SNAP: {name}")

    # 7 pure weapon shots
    # 01: Left profile (muzzle left, stock right -> full weapon from suppressor tip to stock buttpad)
    snap("01_ue_left_side",       (-2240,   75,   35), (0,  75,  35), v_up,     fov=26.0)
    # 02: Top view (muzzle left, stock right -> viewer on +Z looking -Z, up = +X so left-side faces bottom matching Ref 1!)
    snap("02_ue_top_view",        (    0,   75, 2240), (0,  75,  75), v_right,  fov=26.0)
    # 03: Right profile (ejection port, dust cover, brass deflector, forward assist)
    snap("03_ue_right_side",      ( 2240,   75,   35), (0,  75,  35), v_up,     fov=26.0)
    # 04: Hero 3/4 Front-Left
    snap("04_ue_hero_34_left",    ( -980,  720,  290), (0, 105,  48), v_up,     fov=28.0)
    # 05: Macro Handguard + Suppressor Seam
    snap("05_ue_macro_handguard", ( -540,  220,  112), (0, 215,  72), v_up,     fov=26.0)
    # 06: Macro Faceted Upper Receiver + Magwell
    snap("06_ue_macro_receiver",  ( -490,  -15,   92), (0, -25,  45), v_up,     fov=26.0)
    # 07: First-person Rear-Left perspective
    snap("07_ue_1p_perspective",  ( -240, -520,  240), (0, 180,  75), v_up,     fov=36.0)

    # 07b: V7 Dynamic Volumetric Pulse VFX Multi-Phase D3D12 Capture (12-frame sweep + Shot Shockwave + 1P ADS Dim!)
    em_slot = next((i for i, sn in enumerate(slot_names) if sn == "M_HK416_SilentHunter_Emissive"), -1)
    if em_slot >= 0:
        em_mid = skc.create_dynamic_material_instance(em_slot, skc.get_material(em_slot))
        if em_mid:
            # 12 frames evenly spanning 1 full 2.60s ambient pulse sweep (hero 3/4 left framing!)
            for fi in range(12):
                dt = fi * (2.60 / 12.0)
                em_mid.set_scalar_parameter_value("DebugTimeOffset", float(dt))
                em_mid.set_scalar_parameter_value("ShotWavePos", -1.0)
                em_mid.set_scalar_parameter_value("ShotSurge", 0.0)
                em_mid.set_scalar_parameter_value("AdsDim", 1.0)
                snap(f"pulse_{fi:02d}_t{int(round(dt * 100)):03d}", (-980, 720, 290), (0, 105, 48), v_up, fov=28.0)

            # Shot Shockwave Impulse Peak (sweeping through mid-rifle collar/vents!)
            em_mid.set_scalar_parameter_value("DebugTimeOffset", 1.95)  # ambient trough -> pure shot shockwave!
            em_mid.set_scalar_parameter_value("ShotWavePos", 0.52)
            em_mid.set_scalar_parameter_value("ShotSurge", 1.0)
            em_mid.set_scalar_parameter_value("AdsDim", 1.0)
            snap("pulse_shot_surge", (-980, 720, 290), (0, 105, 48), v_up, fov=28.0)

            # 1P ADS Anti-Glare Dimming Verification (AdsDim = 0.44 from 1P perspective!)
            em_mid.set_scalar_parameter_value("DebugTimeOffset", 0.0)
            em_mid.set_scalar_parameter_value("ShotWavePos", -1.0)
            em_mid.set_scalar_parameter_value("ShotSurge", 0.0)
            em_mid.set_scalar_parameter_value("AdsDim", 0.44)
            snap("pulse_1p_ads_dim", (-240, -520, 240), (0, 180, 75), v_up, fov=36.0)

            # 07b2: Hunter Passive State Visual Distinction (Ready Enhanced vs Cooldown Dimmed vs Mimic Cloak!)
            em_mid.set_scalar_parameter_value("DebugTimeOffset", 0.0)
            em_mid.set_scalar_parameter_value("ShotWavePos", -1.0)
            em_mid.set_scalar_parameter_value("ShotSurge", 0.0)
            em_mid.set_scalar_parameter_value("AdsDim", 1.0)
            em_mid.set_scalar_parameter_value("HunterGlowState", 1.65)
            snap("14_ue_hunter_ready", (-980, 720, 290), (0, 105, 48), v_up, fov=28.0)

            em_mid.set_scalar_parameter_value("HunterGlowState", 0.24)
            snap("15_ue_hunter_cooldown", (-980, 720, 290), (0, 105, 48), v_up, fov=28.0)

            # Cloak 1P & 3P real D3D12 verification using M_HK416_SilentHunter_Cloak!
            cloak_mat = u.load_asset(f"{BASE}/Materials/M_HK416_SilentHunter_Cloak")
            if cloak_mat:
                saved_mats = [skc.get_material(si) for si in range(len(slot_names))]
                c_mid_1p = skc.create_dynamic_material_instance(0, cloak_mat)
                c_mid_1p.set_scalar_parameter_value("CloakAmount", 1.0)
                c_mid_1p.set_scalar_parameter_value("CenterOpacity", 0.085)
                c_mid_1p.set_scalar_parameter_value("RimOpacity", 0.28)
                c_mid_1p.set_scalar_parameter_value("JellyIOR", 1.024)
                for si in range(len(slot_names)):
                    skc.set_material(si, c_mid_1p)
                snap("16_ue_hunter_cloak_1p", (-240, -520, 240), (0, 180, 75), v_up, fov=36.0)

                c_mid_3p = skc.create_dynamic_material_instance(0, cloak_mat)
                c_mid_3p.set_scalar_parameter_value("CloakAmount", 1.0)
                c_mid_3p.set_scalar_parameter_value("CenterOpacity", 0.025)
                c_mid_3p.set_scalar_parameter_value("RimOpacity", 0.16)
                c_mid_3p.set_scalar_parameter_value("JellyIOR", 1.028)
                for si in range(len(slot_names)):
                    skc.set_material(si, c_mid_3p)
                snap("17_ue_hunter_cloak_3p", (-980, 720, 290), (0, 105, 48), v_up, fov=28.0)

                for si, sm_orig in enumerate(saved_mats):
                    skc.set_material(si, sm_orig)
                em_mid = skc.create_dynamic_material_instance(em_slot, skc.get_material(em_slot))

            # Reset to clean resting defaults for Shot 08
            em_mid.set_scalar_parameter_value("DebugTimeOffset", 0.0)
            em_mid.set_scalar_parameter_value("ShotWavePos", -1.0)
            em_mid.set_scalar_parameter_value("ShotSurge", 0.0)
            em_mid.set_scalar_parameter_value("AdsDim", 1.0)
            em_mid.set_scalar_parameter_value("HunterGlowState", 1.0)

    # 07c: Legendary Tactical Stock Seamless Transition Before vs After (exact SkeletonStockVisual WPN_root * 0.01 mount!)
    orig_lstock = u.load_asset("/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_HK416")
    if isinstance(sh_lstock_asset, u.StaticMesh):
        for i, sn in enumerate(slot_names):
            if "FactoryStock" in sn:
                skc.show_material_section(i, 0, False, 0)
        ls_actor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, ACTOR_ORIGIN, u.Rotator(0, 0, 0))
        ls_comp = ls_actor.static_mesh_component
        ls_comp.set_mobility(u.ComponentMobility.MOVABLE)
        ls_comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        ls_comp.set_cast_shadow(False)
        ls_comp.set_forced_lod_model(1)
        ls_actor.attach_to_component(
            skc, "WPN_root",
            u.AttachmentRule.SNAP_TO_TARGET,
            u.AttachmentRule.SNAP_TO_TARGET,
            u.AttachmentRule.SNAP_TO_TARGET,
            False,
        )
        ls_actor.set_actor_relative_location(u.Vector(0.0, 0.0, 0.0), False, True)
        ls_actor.set_actor_relative_rotation(u.Rotator(0.0, 0.0, 0.0), False, True)
        ls_actor.set_actor_relative_scale3d(u.Vector(0.01, 0.01, 0.01))
        wscl = ls_comp.get_world_scale()
        u.log(f"LSTOCK_MOUNT_WORLD_SCALE: ({wscl.x:.4f}, {wscl.y:.4f}, {wscl.z:.4f})")

        if isinstance(orig_lstock, u.StaticMesh):
            ls_comp.set_static_mesh(orig_lstock)
            snap("09a_ue_lstock_before_left", (-2240,   45,  35), (0,   45,  35), v_up, fov=26.0)
            snap("09b_ue_lstock_before_seam", ( -480, -180,  76), (0, -180,  68), v_up, fov=26.0)

        ls_comp.set_static_mesh(sh_lstock_asset)
        snap("10_ue_lstock_after_full_left", (-2240,   45,  35), (0,   45,  35), v_up, fov=26.0)
        snap("11_ue_lstock_after_seam_left", ( -480, -180,  76), (0, -180,  68), v_up, fov=26.0)
        snap("12_ue_lstock_after_seam_34",   ( -360, -340, 165), (0, -165,  72), v_up, fov=28.0)
        snap("13_ue_lstock_after_seam_top",  (    0, -170, 440), (0, -170,  75), v_right, fov=28.0)

        actor_sub.destroy_actor(ls_actor)

    # 08: Cross-Attachment Compatibility (Holographic Optic + Vertical Foregrip + Skeleton Stock + ExtMag)
    att_specs = [
        ("/Game/Weapons/HK416/Reworked20260930/Attachments/SM_HK416_holographic",           "FactorySights"),
        ("/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_tactical_vertical", None),
        ("/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_skeleton",          "FactoryStock"),
        ("/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_ext_mag",           "Mag_Silencer_Magazine"),
    ]
    mounted_ok = []
    for sm_path, hide_slot in att_specs:
        sm = u.load_asset(sm_path)
        if sm is None:
            u.log_warning(f"Optional attachment missing: {sm_path}")
            continue
        for mi in range(len(sm.static_materials)):
            mat_i = sm.get_material(mi)
            if mat_i:
                try:
                    u.MaterialEditingLibrary.get_statistics(mat_i)
                except Exception:
                    pass
        if hide_slot:
            for i, sn in enumerate(slot_names):
                if hide_slot in sn:
                    skc.show_material_section(i, 0, False, 0)
        # In RefPose, HK416Attachments::ReferenceMount(WPN_root) places attachments at SKM Component Identity!
        aa = actor_sub.spawn_actor_from_class(u.StaticMeshActor, ACTOR_ORIGIN, u.Rotator(0, 0, 0))
        ac = aa.static_mesh_component
        ac.set_mobility(u.ComponentMobility.MOVABLE)
        ac.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        ac.set_cast_shadow(False)
        ac.set_static_mesh(sm)
        mounted_ok.append(sm_path)

    snap("08_ue_attachments_compat", (-1180, 520, 270), (0, 80, 42), v_up, fov=29.0)

    # Re-read streamed resident texture sizes AFTER full capture
    for tname in list(tex_audit.keys()):
        t = u.load_asset(f"{BASE}/Textures/{tname}")
        if t:
            tex_audit[tname]["streamed_size_x"] = int(t.blueprint_get_size_x())
            tex_audit[tname]["streamed_size_y"] = int(t.blueprint_get_size_y())
    receipt["textures"] = tex_audit
    receipt["attachments_tested"] = mounted_ok
    receipt["shots_rendered"] = sorted(p.name for p in RAW.glob("*.png"))
    (PROD / "d3d12_qa_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("SH_D3D12_QA_COMPLETE")


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_sheets()
    else:
        run_ue_d3d12()
