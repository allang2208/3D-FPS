"""Headless UE 5.8 D3D12 6-Panel Visual QA — 3P Bowl + Spoon Eating (Jason & Kaitlin).

Spawns SK_Jason_Base playing J_Food_BowlSpoon_TwoHands and SKM_MHC_Kaitlin_BodyMesh
playing K_*_J_Food_BowlSpoon_TwoHands, with SM_Dish_VegetableMeatSoup (0.72x on hand_l)
and SM_EatingSpoon (1.0x on hand_r) mounted using the exact shared bowl_mount_hand_l /
spoon_mount_hand_r transforms. Never saves any map or asset.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

IS_SHEET_ONLY = ("--compose-sheet" in sys.argv)
OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207/BowlSpoon_D3D12")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def compose_sheet():
    from PIL import Image, ImageDraw
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import author_aaa_seasonings_and_dish as base_art

    panels = [
        (OUT_DIR / "01_jason_scoop1.png",     "1. Jason · Scoop 1 Dip (t=0.56s)"),
        (OUT_DIR / "02_jason_bite1.png",      "2. Jason · Spoon Bite 1 (t=1.02s)"),
        (OUT_DIR / "03_jason_bowldrink.png",  "3. Jason · Direct Bowl Drink (t=2.76s)"),
        (OUT_DIR / "04_jason_drink_side.png", "4. Jason · Bowl Drink Side Profile (t=2.84s)"),
        (OUT_DIR / "05_jason_rhand_macro.png","5. MACRO · Jason Right Hand Tripod Grip"),
        (OUT_DIR / "06_jason_lhand_plate.png","6. MACRO · Jason Left Hand Under Shallow Plate"),
        (OUT_DIR / "07_kaitlin_scoop1.png",   "7. Kaitlin · Scoop 1 Retarget (t=0.56s)"),
        (OUT_DIR / "08_kaitlin_bowldrink.png","8. Kaitlin · Direct Bowl Drink (t=2.76s)"),
    ]
    W, H = 640, 480
    pad, hdr = 14, 44
    sheet = Image.new("RGB", (W * 4 + pad * 5, H * 2 + pad * 3 + hdr), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    fh = base_art._load_cjk_font(24)
    fl = base_art._load_cjk_font(17)
    draw.text((pad, 9), "3P Bowl & Plate Eating V7.0 — Zero-Clip Left Hand + Direct Bowl Drink Finale (UE 5.8 D3D12)", fill=(235, 224, 200), font=fh)
    for i, (p, lbl) in enumerate(panels):
        c, r = i % 4, i // 4
        x0 = pad + c * (W + pad)
        y0 = hdr + pad + r * (H + pad)
        if p.exists():
            im = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)
            sheet.paste(im, (x0, y0))
        draw.rectangle((x0, y0, x0 + W, y0 + 28), fill=(12, 14, 18))
        draw.text((x0 + 8, y0 + 4), lbl, fill=(228, 214, 186), font=fl)
    out = REVIEW_DIR / "BowlSpoon_3P_D3D12_QA.png"
    sheet.save(out)
    print(f"BOWL_SPOON_3P_SHEET_SAVED: {out}")


def run_ue_d3d12():
    import unreal as u

    ROOT = Path("D:/FPS3D/FPSGAME")
    authored = json.loads((ROOT / "SourceAssets/ThirdPersonBowlSpoon20261209/authored.json").read_text(encoding="utf-8"))
    saved = json.loads((ROOT / "SourceAssets/ThirdPersonBowlSpoon20261209/assets-saved.json").read_text(encoding="utf-8"))
    kaitlin_native = json.loads((ROOT / "SourceAssets/KaitlinPlayer20261023/native_install_receipt.json").read_text(encoding="utf-8"))
    kaitlin_mesh_path = next(p for p in kaitlin_native["skeletal_meshes"] if "/Body/SKM_MHC_Kaitlin_BodyMesh." in p)

    c_info = authored["clips"]["Consume.EatBowlSpoon"]
    bm = c_info["bowl_mount_hand_l"]   # [tx,ty,tz, qx,qy,qz,qw, sx,sy,sz]
    sm = c_info["spoon_mount_hand_r"]

    def arr_to_tf(a):
        return u.Transform(
            u.Vector(a[0], a[1], a[2]),
            u.Quat(a[3], a[4], a[5], a[6]).rotator(),
            u.Vector(a[7], a[8], a[9]),
        )

    bowl_rel = arr_to_tf(bm)
    spoon_rel = arr_to_tf(sm)

    # Use the loaded /Engine/Maps/Entry commandlet world cleanly (never modifies any project map!)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for cmd in (
        "r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1",
        "r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    helpers = []

    # Studio backdrop floor + soft 3-point warm tavern lighting
    floor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -25.0), u.Rotator(), transient=True)
    floor.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
    floor.set_actor_scale3d(u.Vector(8.0, 8.0, 0.5))
    helpers.append(floor)

    sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500), u.Rotator(), transient=True)
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky.light_component.set_intensity(1.1)
    helpers.append(sky)

    sun = actors.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 300), u.Rotator(pitch=-32.0, yaw=135.0, roll=0.0), transient=True)
    sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun.light_component.set_intensity(2.4)
    sun.light_component.set_light_color(u.LinearColor(1.0, 0.94, 0.86, 1.0))
    helpers.append(sun)

    def add_pt(loc, intensity, radius, col):
        pl = actors.spawn_actor_from_class(u.PointLight, u.Vector(*loc), u.Rotator(), transient=True)
        plc = pl.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_editor_property("use_inverse_squared_falloff", False)
        plc.set_intensity_units(u.LightUnits.UNITLESS)
        plc.set_light_falloff_exponent(6.0)
        plc.set_attenuation_radius(radius)
        plc.set_intensity(intensity)
        plc.set_light_color(u.LinearColor(*col, 1.0))
        plc.set_cast_shadows(False)
        helpers.append(pl)

    add_pt((-90, 140, 175), 3.6, 550.0, (1.0, 0.92, 0.82))
    add_pt((110, 120, 160), 1.8, 500.0, (0.82, 0.90, 1.0))
    add_pt((0, -100, 185), 2.2, 480.0, (1.0, 0.86, 0.70))

    bowl_mesh = u.load_asset("/Game/Building/CookingWorkbench20261207/Props/SM_Dish_VegetableMeatSoup")
    plate_mesh = u.load_asset("/Game/Building/CookingWorkbench20261207/Props/SM_Dish_TomatoScrambledEggs")
    spoon_mesh = u.load_asset("/Game/Building/CookingWorkbench20261207/Props/SM_EatingSpoon")
    jason_skm = u.load_asset(authored["mesh"])
    jason_head_skm = u.load_asset("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/SKM_Jason_head_Customizable")
    jason_anim = u.load_asset(saved["jason"])
    kaitlin_skm = u.load_asset(kaitlin_mesh_path)
    kaitlin_head_skm = u.load_asset("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/SKM_Kaitlin_head_Customizable")
    kaitlin_anim = u.load_asset(saved["kaitlin"])

    def make_char_pair(body_skm, head_skm, anim, t_sec):
        spawned = []
        ba = actors.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
        spawned.append(ba)
        bc = ba.skeletal_mesh_component
        bc.set_mobility(u.ComponentMobility.MOVABLE)
        bc.set_skeletal_mesh_asset(body_skm)
        bc.set_update_animation_in_editor(True)
        bc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        bc.override_animation_data(anim, True, True, float(t_sec), 0.0)
        bc.set_position(float(t_sec), False)

        if head_skm:
            ha = actors.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
            spawned.append(ha)
            hc = ha.skeletal_mesh_component
            hc.set_mobility(u.ComponentMobility.MOVABLE)
            hc.set_skeletal_mesh_asset(head_skm)
            hc.set_update_animation_in_editor(True)
            hc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            hc.set_leader_pose_component(bc, True, False)
        return spawned, bc

    bowl_a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
    bowl_a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    bowl_a.static_mesh_component.set_static_mesh(bowl_mesh)
    helpers.append(bowl_a)

    spoon_a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
    spoon_a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    spoon_a.static_mesh_component.set_static_mesh(spoon_mesh)
    helpers.append(spoon_a)

    # Setup SceneCapture2D
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(), transient=True)
    helpers.append(cam)
    cam.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cam.capture_component2d
    cc.texture_target = rt
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.set_editor_property("always_persist_rendering_state", True)
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    pp.set_editor_property("override_auto_exposure_min_brightness", True)
    pp.set_editor_property("auto_exposure_min_brightness", 0.08)
    pp.set_editor_property("override_auto_exposure_max_brightness", True)
    pp.set_editor_property("auto_exposure_max_brightness", 1.80)
    pp.set_editor_property("override_auto_exposure_speed_up", True)
    pp.set_editor_property("auto_exposure_speed_up", 20.0)
    pp.set_editor_property("override_auto_exposure_speed_down", True)
    pp.set_editor_property("auto_exposure_speed_down", 20.0)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.65)
    cc.set_editor_property("post_process_settings", pp)

    def pose_and_snap(body_skm, head_skm, anim, t_sec, eye, aim, fov, fname, macro_target=None, macro_offset=None, use_plate=False):
        bowl_a.static_mesh_component.set_static_mesh(plate_mesh if (use_plate and plate_mesh) else bowl_mesh)
        # Spawn a fresh transient character initialized directly to t_sec -> 0-frame lag & zero background photobomb!
        spawned, skc = make_char_pair(body_skm, head_skm, anim, t_sec)
        try:
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 4)
            hl_tf = skc.get_socket_transform("hand_l", u.RelativeTransformSpace.RTS_WORLD)
            hr_tf = skc.get_socket_transform("hand_r", u.RelativeTransformSpace.RTS_WORLD)
            hl_rigid = u.Transform(hl_tf.translation, hl_tf.rotation.rotator(), u.Vector(1, 1, 1))
            hr_rigid = u.Transform(hr_tf.translation, hr_tf.rotation.rotator(), u.Vector(1, 1, 1))
            bowl_w = u.MathLibrary.compose_transforms(bowl_rel, hl_rigid)
            spoon_w = u.MathLibrary.compose_transforms(spoon_rel, hr_rigid)
            bowl_a.set_actor_transform(bowl_w, False, True)
            spoon_a.set_actor_transform(spoon_w, False, True)

            if macro_target == "rhand":
                mid = (hr_tf.translation + spoon_w.translation) * 0.5
                pa = u.Vector(mid.x + 2.0, mid.y, mid.z + 0.5)
                pe = u.Vector(pa.x + macro_offset[0], pa.y + macro_offset[1], pa.z + macro_offset[2])
            elif macro_target == "lhand":
                mid = (hl_tf.translation + bowl_w.translation) * 0.5
                pa = u.Vector(mid.x - 1.5, mid.y, mid.z + 1.5)
                pe = u.Vector(pa.x + macro_offset[0], pa.y + macro_offset[1], pa.z + macro_offset[2])
            else:
                pe = u.Vector(eye[0], eye[1], eye[2])
                pa = u.Vector(aim[0], aim[1], aim[2])
            cam.set_actor_location_and_rotation(pe, u.MathLibrary.find_look_at_rotation(pe, pa), False, True)
            cc.fov_angle = float(fov)

            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 16)
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
            u.log(f"BOWL_SPOON_QA_SHOT: {fname} req_t={t_sec:.2f} act_t={skc.get_position():.2f} hl={hl_tf.translation} hr={hr_tf.translation}")
        finally:
            for a in spawned:
                if a and u.SystemLibrary.is_valid(a):
                    a.destroy_actor()

    try:
        # Character faces +Y; +X is character's LEFT, -X is character's RIGHT, head ~Z=153, raised bowl ~Z=127.5!
        pose_and_snap(jason_skm, jason_head_skm, jason_anim, 0.56, (-58, 116, 155), (2, 24, 136), 42.0, "01_jason_scoop1.png")
        pose_and_snap(jason_skm, jason_head_skm, jason_anim, 1.02, (-54, 108, 158), (0, 20, 144), 40.0, "02_jason_bite1.png")
        pose_and_snap(jason_skm, jason_head_skm, jason_anim, 2.76, (-54, 112, 160), (0, 22, 146), 40.0, "03_jason_bowldrink.png")
        pose_and_snap(jason_skm, jason_head_skm, jason_anim, 2.84, (-116, 26, 152), (0, 22, 144), 40.0, "04_jason_drink_side.png")
        # Dedicated close-up hand & wrist macros on Jason (Right Tripod + Left Under Shallow Plate!)
        pose_and_snap(jason_skm, jason_head_skm, jason_anim, 0.84, (0, 0, 0), (0, 0, 0), 32.0, "05_jason_rhand_macro.png",
                      macro_target="rhand", macro_offset=(-18.0, 28.0, 16.0))
        pose_and_snap(jason_skm, jason_head_skm, jason_anim, 0.84, (0, 0, 0), (0, 0, 0), 34.0, "06_jason_lhand_plate.png",
                      macro_target="lhand", macro_offset=(28.0, 32.0, 2.0), use_plate=True)
        pose_and_snap(kaitlin_skm, kaitlin_head_skm, kaitlin_anim, 0.56, (-58, 114, 148), (2, 22, 131), 42.0, "07_kaitlin_scoop1.png")
        pose_and_snap(kaitlin_skm, kaitlin_head_skm, kaitlin_anim, 2.76, (-54, 108, 152), (0, 20, 140), 40.0, "08_kaitlin_bowldrink.png")
    finally:
        for h in helpers:
            if h and u.SystemLibrary.is_valid(h):
                h.destroy_actor()

    u.log("BOWL_SPOON_3P_D3D12_QA_DONE")


if __name__ == "__main__":
    if IS_SHEET_ONLY:
        compose_sheet()
    else:
        run_ue_d3d12()
