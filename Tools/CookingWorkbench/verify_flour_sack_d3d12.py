"""UE 5.8 Headless D3D12 Visual QA — Milled Flour Sack (SM_Ingredient_Flour, V2 Fine Linen Cloth).

Captures a 4-panel real UE 5.8 SM6/D3D12 verification sheet using ApartmentExteriorAuthoringTools.render_commandlet_camera:
  1. Front 3/4 Hero (fine woven linen, aspect-true circular mill seal, yarn-dyed ticking stripes, double knot)
  2. Macro Weave & Craft Close-Up (sub-mm RNM flax fibers, woodcut ink, braided 3-ply hemp cord & frayed tails)
  3. Elevated Top-Down Collar (rolled stitched hem, seamlessly tucked concave fine white flour bed, 0 gap/0 poke)
  4. Side/Back Ground Contact (balanced fill light showing natural drape, twin stitched side-seam welt, Z=0 seating)

Usage:
  1. Capture D3D12 PNGs in UE 5.8:
       UnrealEditor-Cmd.exe FPSGAME.uproject -run=pythonscript -script=.../verify_flour_sack_d3d12.py
           -AllowCommandletRendering -D3D12 -Multiprocess -NoAssetRegistryCacheWrite -unattended -nop4 -nosplash
  2. Compose 4-panel sheet in host Python:
       python Tools/CookingWorkbench/verify_flour_sack_d3d12.py --compose-sheet
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench/FlourSack20261209")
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
        (TMP_DIR / "ue5_front_34.png",   "UE 5.8 D3D12 · 正面 3/4 主视角（细密亚麻/织染条纹/正圆印章）"),
        (TMP_DIR / "ue5_macro_seal.png", "UE 5.8 D3D12 · 亚麻纤维微距（RNM细节法线/三股麻绳散尾/印章）"),
        (TMP_DIR / "ue5_top_collar.png", "UE 5.8 D3D12 · 卷边缝线扎口与贴壁沉降白面粉（零缝/零穿模）"),
        (TMP_DIR / "ue5_side_back.png",  "UE 5.8 D3D12 · 侧背垂坠褶皱与针孔明线侧缝（柔和漫射光）"),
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

    out_path = REVIEW_DIR / "FlourSack_UE5_D3D12_QA.png"
    sheet.save(out_path)
    print("FLOUR_SACK_UE5_QA_SHEET_OK:", out_path)


def run_ue_d3d12():
    import unreal as u

    MESH_PATH = "/Game/Building/CookingWorkbench20261207/Props/SM_Ingredient_Flour"
    MAT_PATH = "/Game/Building/CookingWorkbench20261207/Materials/M_Cook_FlourSack"
    TEX_PATHS = [
        "/Game/Building/CookingWorkbench20261207/Textures/T_Cook_FlourSack_BC",
        "/Game/Building/CookingWorkbench20261207/Textures/T_Cook_FlourSack_N",
        "/Game/Building/CookingWorkbench20261207/Textures/T_Cook_FlourSack_ORM",
        "/Game/Building/CookingWorkbench20261207/Textures/T_Cook_FlourWeaveDetail_N",
    ]

    E = u.EditorAssetLibrary
    if E.does_asset_exist("/Game/Tmp_FlourQA_Transient"):
        E.delete_asset("/Game/Tmp_FlourQA_Transient")

    mesh = E.load_asset(MESH_PATH)
    mat = E.load_asset(MAT_PATH)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Missing StaticMesh: {MESH_PATH}")
    if not isinstance(mat, u.MaterialInterface):
        raise RuntimeError(f"Missing Material: {MAT_PATH}")

    tex_audit = {}
    for tp in TEX_PATHS:
        tx = E.load_asset(tp)
        if not isinstance(tx, u.Texture2D):
            raise RuntimeError(f"Missing Texture2D: {tp}")
        ns = bool(tx.get_editor_property("never_stream"))
        tex_audit[tp.rsplit("/", 1)[-1]] = {
            "size": [tx.blueprint_get_size_x(), tx.blueprint_get_size_y()],
            "never_stream": ns,
            "compression": str(tx.get_editor_property("compression_settings")),
            "mip_gen": str(tx.get_editor_property("mip_gen_settings")),
        }
        assert not ns, f"NeverStream must be False on {tp}"

    n_lods = mesh.get_num_lods()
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
    nanite = mesh.get_editor_property("nanite_settings")
    b_nanite = bool(nanite.get_editor_property("enabled")) if nanite else False
    body_setup = mesh.get_editor_property("body_setup")
    box_count = len(body_setup.get_editor_property("agg_geom").get_editor_property("box_elems")) if body_setup else 0

    audit = {
        "version": "V2_FineLinenCloth",
        "mesh": MESH_PATH,
        "lods": n_lods,
        "nanite": b_nanite,
        "size_cm": size_cm,
        "min_z_cm": round(bounds.min.z, 3),
        "kbox_elems": box_count,
        "textures": tex_audit,
        "material": MAT_PATH,
    }
    u.log("FLOUR_SACK_ASSET_AUDIT: " + json.dumps(audit, ensure_ascii=False))
    assert n_lods >= 3 and box_count >= 1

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

    # Neutral matte studio floor
    floor_mesh = u.load_asset("/Engine/BasicShapes/Plane.Plane")
    floor = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -0.05), u.Rotator(pitch=0, yaw=0, roll=0))
    spawned.append(floor)
    floor.static_mesh_component.set_static_mesh(floor_mesh)
    floor.set_actor_scale3d(u.Vector(6.0, 6.0, 1.0))

    # Hero flour sack seated at Z=0
    sack = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(pitch=0, yaw=0, roll=0))
    spawned.append(sack)
    sack.static_mesh_component.set_static_mesh(mesh)
    sack.static_mesh_component.set_forced_lod_model(1)

    # Balanced warm-mill studio lighting (clean diffuse lift on shadow side so every cloth fiber & stitch reads!)
    add_dir(-36.0,   62.0, 3.8, u.Color(255, 245, 228, 255), shadows=True)   # warm key from front-right-top
    add_dir(-22.0,  148.0, 1.8, u.Color(232, 238, 248, 255), shadows=False)  # neutral-cool front-left fill
    add_dir(-28.0, -125.0, 2.0, u.Color(255, 236, 212, 255), shadows=False)  # warm back-right fill for Panel 4
    add_dir(-18.0,  -42.0, 1.1, u.Color(240, 238, 234, 255), shadows=False)  # soft warm wrap bounce (no crushed blacks)

    rt = u.RenderingLibrary.create_render_target2d(world, 640, 640, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -80, 35), u.Rotator(pitch=0, yaw=0, roll=0))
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
    pp_cap.set_editor_property("auto_exposure_bias", 0.18)
    cap.set_editor_property("post_process_settings", pp_cap)
    cap.set_editor_property("post_process_blend_weight", 1.0)

    shots = [
        ("ue5_front_34",   u.Vector(-26, -78, 36),  center + u.Vector(0, 0, 0.5)),
        ("ue5_macro_seal", u.Vector(-8, -42, 22),   center + u.Vector(-1.5, -4, 0.0)),
        ("ue5_top_collar", u.Vector(-12, -34, 72),  center + u.Vector(0, 0, 11.2)),
        ("ue5_side_back",  u.Vector(66, 52, 32),    center + u.Vector(0, 0, 0.5)),
    ]
    try:
        for name, cam_loc, target in shots:
            rot = u.MathLibrary.find_look_at_rotation(cam_loc, target)
            cap_actor.set_actor_location_and_rotation(cam_loc, rot, False, True)
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 16)
            u.RenderingLibrary.export_render_target(world, rt, str(TMP_DIR), f"{name}.png")
            u.log(f"FLOUR_D3D12_SHOT_OK: {name}.png")
    finally:
        for a in spawned:
            if a and u.SystemLibrary.is_valid(a):
                a.destroy_actor()

    (REVIEW_DIR / "ue5_flour_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("FLOUR_SACK_UE5_D3D12_DONE")


if __name__ == "__main__":
    if "--compose-sheet" in sys.argv:
        compose_sheet()
    else:
        run_ue_d3d12()
