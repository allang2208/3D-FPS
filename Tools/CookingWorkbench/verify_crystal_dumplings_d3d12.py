"""UE 5.8 Headless D3D12 Visual QA — Crystal Steamed Dumplings (SM_Dish_CrystalDumplings + M_Cook_CrystalDumpling).

Captures a 4-panel real UE 5.8 SM6/D3D12 verification sheet:
  1. Front 3/4 Hero (reused stoneware plate + 8 pleated translucent dumplings + foreground cut cross-section)
  2. Macro Crystal Skin & Cut Cross-Section (subsurface jade flange, warm meat translucency, exposed pork & scallions)
  3. Elevated Top-Down Dim-Sum Composition (all 8 dumplings nested inside plate, zero rim/floor clipping)
  4. Backlit Rim Side Profile (verifies MSM_Subsurface backlit glow through thin crimped flanges & Z=0 seating)

Usage:
  1. Capture D3D12 PNGs in UE 5.8:
       UnrealEditor-Cmd.exe FPSGAME.uproject -run=pythonscript -script=.../verify_crystal_dumplings_d3d12.py
           -AllowCommandletRendering -D3D12 -Multiprocess -NoAssetRegistryCacheWrite -unattended -nop4 -nosplash
  2. Compose 4-panel sheet:
       python Tools/CookingWorkbench/verify_crystal_dumplings_d3d12.py --compose-sheet
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench/CrystalDumplings20261209")
TMP_DIR = REVIEW_DIR / "_tmp_ue5_d3d12"
REVIEW_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)


def compose_sheet():
    from PIL import Image, ImageDraw, ImageFont

    def load_font(sz: int):
        for p in (
            r"D:/FPS3D/FPSGAME/Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf",
            r"C:/Windows/Fonts/msyhbd.ttc",
            r"C:/Windows/Fonts/simhei.ttf",
        ):
            if Path(p).exists():
                try:
                    return ImageFont.truetype(p, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    panels = [
        (TMP_DIR / "ue5_dump_hero.png",   "UE 5.8 D3D12 · 正面 3/4 主视角（素陶盘 + 水晶粉饺）"),
        (TMP_DIR / "ue5_dump_macro.png",  "UE 5.8 D3D12 · 微距（半透褶皱皮透肉馅 + 切口断面）"),
        (TMP_DIR / "ue5_dump_top.png",    "UE 5.8 D3D12 · 俯视构图（8只月牙粉饺 / 零穿盘）"),
        (TMP_DIR / "ue5_dump_rim.png",    "UE 5.8 D3D12 · 侧逆光（薄裙边 Subsurface 透玉感与接地）"),
    ]
    cols, rows = 2, 2
    cell, bar, pad = 540, 44, 18
    W = cols * cell + (cols + 1) * pad
    H = rows * (cell + bar) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (18, 21, 26))
    draw = ImageDraw.Draw(sheet)
    font = load_font(18)

    for idx, (img_path, title) in enumerate(panels):
        c, r = idx % cols, idx // cols
        x = pad + c * (cell + pad)
        y = pad + r * (cell + bar + pad)
        draw.rectangle([x, y, x + cell, y + cell + bar], fill=(28, 32, 39), outline=(112, 102, 86), width=2)
        if not img_path.exists():
            raise FileNotFoundError(f"Missing UE5 D3D12 shot: {img_path}")
        im = Image.open(img_path).convert("RGB").resize((cell - 12, cell - 12), Image.Resampling.LANCZOS)
        sheet.paste(im, (x + 6, y + 6))
        bb = draw.textbbox((0, 0), title, font=font)
        draw.text((x + (cell - (bb[2] - bb[0])) // 2, y + cell + 10), title, font=font, fill=(232, 215, 174))

    out_path = REVIEW_DIR / "CrystalDumplings_UE5_D3D12_QA.png"
    sheet.save(out_path)
    print("CRYSTAL_DUMPLINGS_UE5_QA_SHEET_OK:", out_path)


def run_ue_d3d12():
    import unreal as u

    DISH_PATH = "/Game/Building/CookingWorkbench20261207/Props/SM_Dish_CrystalDumplings"
    PIECE_PATH = "/Game/Building/CookingWorkbench20261207/Props/SM_CookingPiece_Dumpling"
    MAT_PATH = "/Game/Building/CookingWorkbench20261207/Materials/M_Cook_CrystalDumpling"
    TEX_PATHS = [
        "/Game/Building/CookingWorkbench20261207/Textures/T_Cook_CrystalDumpling_BC",
        "/Game/Building/CookingWorkbench20261207/Textures/T_Cook_CrystalDumpling_N",
        "/Game/Building/CookingWorkbench20261207/Textures/T_Cook_CrystalDumpling_ORM",
    ]

    E = u.EditorAssetLibrary
    mesh = E.load_asset(DISH_PATH)
    piece = E.load_asset(PIECE_PATH)
    mat = E.load_asset(MAT_PATH)
    if not isinstance(mesh, u.StaticMesh) or not isinstance(piece, u.StaticMesh):
        raise RuntimeError(f"Missing StaticMesh: {DISH_PATH} or {PIECE_PATH}")
    if not isinstance(mat, u.MaterialInterface):
        raise RuntimeError(f"Missing Material: {MAT_PATH}")

    tex_audit = {}
    for tp in TEX_PATHS:
        tx = E.load_asset(tp)
        ns = bool(tx.get_editor_property("never_stream"))
        assert not ns, f"NeverStream must be False on {tp}"
        tex_audit[tp.rsplit("/", 1)[-1]] = {
            "never_stream": ns,
            "compression": str(tx.get_editor_property("compression_settings")),
            "mip_gen": str(tx.get_editor_property("mip_gen_settings")),
        }

    bounds = mesh.get_bounding_box()
    size_cm = [
        round(bounds.max.x - bounds.min.x, 2),
        round(bounds.max.y - bounds.min.y, 2),
        round(bounds.max.z - bounds.min.z, 2),
    ]
    center = u.Vector(
        (bounds.min.x + bounds.max.x) * 0.5,
        (bounds.min.y + bounds.max.y) * 0.5,
        (bounds.min.z + bounds.max.z) * 0.5,
    )
    audit = {
        "mesh": DISH_PATH,
        "piece_mesh": PIECE_PATH,
        "lods": mesh.get_num_lods(),
        "piece_lods": piece.get_num_lods(),
        "size_cm": size_cm,
        "min_z_cm": round(bounds.min.z, 3),
        "textures": tex_audit,
        "material": MAT_PATH,
    }
    u.log("CRYSTAL_DUMPLINGS_AUDIT: " + json.dumps(audit, ensure_ascii=False))
    assert mesh.get_num_lods() >= 3 and piece.get_num_lods() >= 3

    ues = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    world = ues.get_editor_world()
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

    for cmd in (
        "r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1",
        "r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    spawned = []

    def add_dir(pitch, yaw, intensity, color, shadows=False):
        a = actors_sub.spawn_actor_from_class(
            u.DirectionalLight, u.Vector(0, 0, 200), u.Rotator(pitch=pitch, yaw=yaw, roll=0.0)
        )
        spawned.append(a)
        a.light_component.set_editor_property("intensity", intensity)
        a.light_component.set_editor_property("light_color", color)
        a.light_component.set_editor_property("cast_shadows", shadows)
        return a

    floor_mesh = u.load_asset("/Engine/BasicShapes/Plane.Plane")
    floor = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -0.05), u.Rotator(0, 0, 0))
    spawned.append(floor)
    floor.static_mesh_component.set_static_mesh(floor_mesh)
    floor.set_actor_scale3d(u.Vector(6.0, 6.0, 1.0))

    dish = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    spawned.append(dish)
    dish.static_mesh_component.set_static_mesh(mesh)
    dish.static_mesh_component.set_forced_lod_model(1)

    # Warm tavern key + balanced cool-neutral fill + strong warm backlight for crystal SSS transmission!
    add_dir(-42.0,   58.0, 3.6, u.Color(255, 244, 224, 255), shadows=True)
    add_dir(-28.0,  148.0, 1.7, u.Color(226, 234, 248, 255), shadows=False)
    add_dir(-30.0, -112.0, 2.8, u.Color(255, 232, 198, 255), shadows=False)
    add_dir(-20.0,  -38.0, 1.1, u.Color(242, 238, 230, 255), shadows=False)

    rt = u.RenderingLibrary.create_render_target2d(world, 640, 640, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -45, 32), u.Rotator(0, 0, 0))
    spawned.append(cap_actor)
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.fov_angle = 32.0
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)
    pp_cap = cap.get_editor_property("post_process_settings")
    pp_cap.set_editor_property("override_auto_exposure_method", True)
    pp_cap.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    pp_cap.set_editor_property("override_auto_exposure_min_brightness", True)
    pp_cap.set_editor_property("auto_exposure_min_brightness", 0.08)
    pp_cap.set_editor_property("override_auto_exposure_max_brightness", True)
    pp_cap.set_editor_property("auto_exposure_max_brightness", 2.00)
    pp_cap.set_editor_property("override_auto_exposure_speed_up", True)
    pp_cap.set_editor_property("auto_exposure_speed_up", 20.0)
    pp_cap.set_editor_property("override_auto_exposure_speed_down", True)
    pp_cap.set_editor_property("auto_exposure_speed_down", 20.0)
    pp_cap.set_editor_property("override_auto_exposure_bias", True)
    pp_cap.set_editor_property("auto_exposure_bias", 0.16)
    cap.set_editor_property("post_process_settings", pp_cap)
    cap.set_editor_property("post_process_blend_weight", 1.0)

    shots = [
        ("ue5_dump_hero",  u.Vector(-10, -46, 30),  center + u.Vector(0, 0, 0.4)),
        ("ue5_dump_macro", u.Vector(9, -24, 15),    center + u.Vector(1.5, -3.5, 0.8)),
        ("ue5_dump_top",   u.Vector(0, -14, 52),    center + u.Vector(0, 0, 0.2)),
        ("ue5_dump_rim",   u.Vector(-38, -22, 16),  center + u.Vector(0, 0, 0.8)),
    ]
    try:
        for name, cam_loc, target in shots:
            rot = u.MathLibrary.find_look_at_rotation(cam_loc, target)
            cap_actor.set_actor_location_and_rotation(cam_loc, rot, False, True)
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 16)
            u.RenderingLibrary.export_render_target(world, rt, str(TMP_DIR), f"{name}.png")
            u.log(f"CRYSTAL_DUMPLING_SHOT_OK: {name}.png")
    finally:
        for a in spawned:
            if a and u.SystemLibrary.is_valid(a):
                a.destroy_actor()

    (REVIEW_DIR / "ue5_crystal_dumplings_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("CRYSTAL_DUMPLINGS_UE5_D3D12_DONE")


if __name__ == "__main__":
    if "--compose-sheet" in sys.argv:
        compose_sheet()
    else:
        run_ue_d3d12()
