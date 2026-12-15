"""Step 7: UE 5.8 D3D12 Headless Visual QA & Closeout Asset Audit for M16A2 Dawn Verdict.

Two modes:
  1) Inside UnrealEditor-Cmd.exe (-AllowCommandletRendering -d3d12):
     - Audits SK_M16_DawnVerdict_Manny (4 LODs, skeleton, 10 slots, BareSkinV9 arms, 9 streaming textures,
       5 SM6 materials & instruction counts, 3 UI icon Texture2Ds) -> d3d12_qa_receipt.json
     - Renders 8 D3D12 1280x720 shots to F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/D3D12_Raw/
  2) System Python (--compose):
     - Composes Sheet6_UE58_D3D12_QA.png (2x4 full engine QA grid) and
       Sheet7_UE58_D3D12_vs_ConceptV2.png (side-by-side Concept V2 vs UE 5.8 D3D12 real render!)
"""
import json
import sys
from pathlib import Path

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")
CONCEPT_V2 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16DawnVerdict_20261214\Concept\V2")
REV = Path(r"F:\FPSGAMEData\ArtReviews\M16DawnVerdict_20261214")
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

    shots = [
        ("01_ue_left_hero.png",              "01 UE 5.8 D3D12: Left 3/4 Hero (Crystal Core + Ivory/Gold)"),
        ("02_ue_right_hero.png",             "02 UE 5.8 D3D12: Right 3/4 Hero (Bolt Carrier + Dust Cover)"),
        ("03_ue_1p_rear.png",                "03 UE 5.8 D3D12: 1P Rear-Quarter Aim Sightline"),
        ("04_ue_macro_handguard_crystal.png","04 UE 5.8 D3D12: Macro Handguard Conduit + Crystal Core"),
        ("05_ue_macro_crystal_ultra.png",    "05 UE 5.8 D3D12: Ultra-Macro Golden Crystal & Carry Handle"),
        ("06_ue_macro_right_ejection.png",   "06 UE 5.8 D3D12: Ultra-Macro Ejection Port & Magwell Gills"),
        ("07_ue_top_overview.png",           "07 UE 5.8 D3D12: Top Overview (Symmetry & Lancet Windows)"),
        ("08_ue_1p_with_arms_idle.png",      "08 UE 5.8 D3D12: Live A_M16_idle + BareSkinV9 Arms Parity"),
    ]
    tw, th = 640, 360
    pad = 12
    header = 44
    cols, rows = 2, 4
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, header + rows * (th + 28) + (rows + 1) * pad), (18, 20, 24))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 10), "M16A2 Dawn Verdict — UE 5.8 D3D12 Real-Engine Verification (SK_M16_DawnVerdict_Manny)", fill=(248, 208, 128), font=f_title)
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
        dr.text((x + 8, y + th + 3), label, fill=(235, 238, 244), font=f_label)
    out6 = REV / "Sheet6_UE58_D3D12_QA.png"
    sheet.save(out6)
    print(f"Wrote {out6}")

    # Sheet 7: Side-by-side Concept V2 vs UE 5.8 D3D12 Real Render (2x4 -> 4 pairs)
    cw, ch = 720, 405
    cmp_im = Image.new("RGB", (2 * cw + 3 * pad, header + 3 * (ch + 28) + 4 * pad), (18, 20, 24))
    drc = ImageDraw.Draw(cmp_im)
    drc.text((pad, 10), "M16A2 Dawn Verdict — Approved Concept V2 vs UE 5.8 D3D12 Real Render", fill=(248, 208, 128), font=f_title)
    pairs = [
        (CONCEPT_V2 / "Concept_V2_01_Left34_Hero.jpg",      "Concept V2: Left 3/4 Hero"),
        (RAW / "01_ue_left_hero.png",                       "UE 5.8 D3D12: Left 3/4 Hero"),
        (CONCEPT_V2 / "Concept_V2_02_Right34_Hero.jpg",     "Concept V2: Right 3/4 Hero"),
        (RAW / "02_ue_right_hero.png",                      "UE 5.8 D3D12: Right 3/4 Hero"),
        (CONCEPT_V2 / "Concept_V2_04_Handguard_Macro.jpg",  "Concept V2: Handguard & Crystal Core Macro"),
        (RAW / "04_ue_macro_handguard_crystal.png",         "UE 5.8 D3D12: Handguard & Crystal Core Macro"),
    ]
    for idx, (pth, lbl) in enumerate(pairs):
        r, c = divmod(idx, 2)
        x = pad + c * (cw + pad)
        y = header + pad + r * (ch + 28 + pad)
        if pth.exists():
            im = Image.open(pth).convert("RGB")
            im.thumbnail((cw, ch), Image.Resampling.LANCZOS)
            bg = Image.new("RGB", (cw, ch), (20, 22, 26))
            bg.paste(im, ((cw - im.width) // 2, (ch - im.height) // 2))
            cmp_im.paste(bg, (x, y))
        else:
            drc.rectangle([x, y, x + cw, y + ch], fill=(60, 20, 20))
        drc.rectangle([x, y + ch, x + cw, y + ch + 26], fill=(28, 31, 37))
        drc.text((x + 8, y + ch + 3), lbl, fill=(235, 238, 244), font=f_label)
    out7 = REV / "Sheet7_UE58_D3D12_vs_ConceptV2.png"
    cmp_im.save(out7)
    print(f"Wrote {out7}")


def run_ue_d3d12():
    import unreal as u

    RAW.mkdir(parents=True, exist_ok=True)
    for old in RAW.glob("*.png"):
        old.unlink()

    BASE = "/Game/Weapons/M16A2/DawnVerdict_20261214"
    SK_PATH = f"{BASE}/SK_M16_DawnVerdict_Manny"
    sk_asset = u.load_asset(SK_PATH)
    assert sk_asset is not None, f"Failed to load {SK_PATH}"

    # Finish async DDC texture/shader compilation BEFORE reading texture dimensions
    u.AutomationLibrary.finish_loading_before_screenshot()

    # 1. Asset & Material Audit
    tex_audit = {}
    for tname in (
        "T_M16Dawn_Body_BC", "T_M16Dawn_Body_ORM", "T_M16Dawn_Body_N", "T_M16Dawn_Body_H",
        "T_M16Dawn_Handguard_BC", "T_M16Dawn_Handguard_ORM", "T_M16Dawn_Handguard_N", "T_M16Dawn_Handguard_H",
        "T_M16Dawn_Crystal_Fracture",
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
    for mname in ("M_M16Dawn_ArmorMaster", "MI_M16Dawn_Body", "MI_M16Dawn_Handguard", "M_M16Dawn_Crystal", "M_M16Dawn_Emissive"):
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

    icon_audit = {}
    for ipath in (
        "/Game/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_dawn_verdict_system",
        "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_dawn_verdict_system",
        "/Game/ColdSteelData/Icons/ue_m16a2_m16a2_dawn_verdict_system",
    ):
        it = u.load_asset(ipath)
        assert it is not None, f"Missing UI icon Texture2D {ipath}"
        icon_audit[ipath] = {"size_x": int(it.blueprint_get_size_x()), "size_y": int(it.blueprint_get_size_y())}

    sk_slots = []
    for idx, smat in enumerate(sk_asset.materials):
        mi = smat.material_interface
        sk_slots.append([idx, str(smat.material_slot_name), mi.get_path_name() if mi else "NONE"])
        if mi:
            try:
                u.MaterialEditingLibrary.get_statistics(mi)
            except Exception:
                pass

    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_count = int(sk_sub.get_lod_count(sk_asset)) if sk_sub else -1
    lod_settings = sk_asset.get_editor_property("lod_settings")

    receipt = {
        "skeletal_mesh": sk_asset.get_path_name(),
        "skeleton": sk_asset.skeleton.get_path_name() if sk_asset.skeleton else "NONE",
        "lod_count": lod_count,
        "lod_settings": lod_settings.get_path_name() if lod_settings else "NONE",
        "slots": sk_slots,
        "textures": tex_audit,
        "materials": mat_audit,
        "ui_icons": icon_audit,
    }
    (PROD / "d3d12_qa_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("M16_DAWN_D3D12_AUDIT: " + json.dumps(receipt, ensure_ascii=False))

    # 2. Studio Scene Setup (Dark Slate-Obsidian Studio matching Concept V2 & Gunsmith mood)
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

    # Crisp museum-grade studio lighting showcasing warm ivory ceramic, antique gold sheen, dark steel & glowing golden crystal!
    spawn_dir_light(-34.0,  -30.0, 4.2, (1.00, 0.97, 0.93), False)
    spawn_dir_light(-30.0,  150.0, 3.6, (0.95, 0.97, 1.00), False)
    spawn_dir_light(-22.0,   65.0, 2.8, (1.00, 0.96, 0.90), False)
    spawn_dir_light(-22.0, -115.0, 2.8, (0.94, 0.97, 1.00), False)
    spawn_dir_light(-76.0,    0.0, 2.6, (1.00, 0.98, 0.94), False)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 3.4)
    env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    # Dark charcoal-obsidian backdrop enclosure so bone-ivory ceramic & gold read with luxury contrast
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
                bmid.set_vector_parameter_value("Color", u.LinearColor(0.032, 0.036, 0.044, 1.0))

    # 3. Spawn SK_M16_DawnVerdict_Manny at ACTOR_ORIGIN, pose at A_M16_idle frame 0, hide arms for shots 1-7
    ACTOR_ORIGIN = u.Vector(0.0, 0.0, 120.0)
    rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, ACTOR_ORIGIN, u.Rotator(0, 0, 0))
    skc = rifle_actor.skeletal_mesh_component
    skc.set_skeletal_mesh_asset(sk_asset)
    skc.set_forced_lod(1)  # LOD0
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

    # Measure exact orthonormal rifle frame directly from posed bones in UE world cm!
    p_muzzle = skc.get_socket_location("WPN_M16Muzzle")
    p_stock  = skc.get_socket_location("WPN_M16Stock")
    p_rear   = skc.get_socket_location("WPN_RearSight")
    p_root   = skc.get_socket_location("WPN_root")
    p_eject  = skc.get_socket_location("WPN_EjectionPortCover")
    p_hg     = skc.get_socket_location("WPN_M16Handguard")

    v_fwd = (p_muzzle - p_stock).normal()
    raw_up = (p_rear - p_root).normal()
    v_right = raw_up.cross(v_fwd).normal()  # UE LH: Up x Fwd = Right
    v_left = v_right * -1.0
    v_up = v_fwd.cross(v_right).normal()
    # Center of entire 111.6cm rifle (muzzle is ~4cm behind flash hider tip; stock buttpad is ~27cm behind stock mount)
    p_mid = p_root + v_fwd * 23.0 + v_up * 4.5

    u.log(f"M16_FRAME: root={p_root} muzzle={p_muzzle} stock={p_stock} fwd={v_fwd} left={v_left} up={v_up}")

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
    pps.set_editor_property("auto_exposure_bias", 0.20)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.42)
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
        u.log(f"M16_DAWN_SNAP: {name}")

    # 01 Left 3/4 Hero (frame full 111.6cm rifle from muzzle tip to stock buttpad!)
    snap("01_ue_left_hero",
         p_mid + v_left * 188.0 - v_fwd * 40.0 + v_up * 20.0,
         p_mid - v_fwd * 6.0, v_up, fov=28.0)

    # 02 Right 3/4 Hero
    snap("02_ue_right_hero",
         p_mid + v_right * 188.0 - v_fwd * 40.0 + v_up * 20.0,
         p_mid - v_fwd * 6.0, v_up, fov=28.0)

    # 03 1P Rear-Quarter View
    snap("03_ue_1p_rear",
         p_root - v_fwd * 56.0 + v_right * 22.0 + v_up * 26.0,
         p_root + v_fwd * 28.0 + v_up * 9.0, v_up, fov=36.0)

    # 04 Macro Left Handguard + Golden Crystal Core + Magwell
    p_macro = p_root + v_fwd * 35.0 + v_up * 9.0
    snap("04_ue_macro_handguard_crystal",
         p_macro + v_left * 76.0 + v_fwd * 12.0 + v_up * 7.0,
         p_macro, v_up, fov=28.0)

    # 05 Ultra-Macro Golden Crystal Core & Carry Handle Arch
    p_crys = p_root + v_fwd * 14.2 + v_up * 10.5
    snap("05_ue_macro_crystal_ultra",
         p_crys + v_left * 34.0 + v_fwd * 5.0 + v_up * 3.0,
         p_crys, v_up, fov=26.0)

    # 06 Ultra-Macro Right Ejection Port + Gold Bolt Carrier + Recessed Gills
    p_ej_tgt = p_root + v_fwd * 14.8 + v_up * 7.5
    snap("06_ue_macro_right_ejection",
         p_ej_tgt + v_right * 32.0 - v_fwd * 12.0 + v_up * 9.0,
         p_ej_tgt, v_up, fov=26.0)

    # 07 Top-Down Overview
    snap("07_ue_top_overview",
         p_mid + v_up * 140.0 + v_left * 34.0,
         p_mid, v_left, fov=28.0)

    # 08 Live A_M16_idle WITH BareSkinV9 Arms Visible (1P hand/wrist/finger verification!)
    for i in arm_slots:
        skc.show_material_section(i, 0, True, 0)
    snap("08_ue_1p_with_arms_idle",
         p_root - v_fwd * 46.0 + v_right * 18.0 + v_up * 24.0,
         p_root + v_fwd * 26.0 + v_up * 8.0, v_up, fov=44.0)

    u.log("M16_DAWN_D3D12_QA_COMPLETE")


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_sheets()
    else:
        run_ue_d3d12()
