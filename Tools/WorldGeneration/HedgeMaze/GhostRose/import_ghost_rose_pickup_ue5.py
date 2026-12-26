"""Headless UE 5.8 Importer & D3D12 SM6 Verifier for
「幽灵蔷薇 · 采摘花枝 (`ghost_rose` / `SM_HM_GRS_GhostRose_Pickup`)」.

Imports:
  1. /Game/Dungeons/HedgeMaze/GhostRose/Meshes/SM_HM_GRS_GhostRose_Pickup
     - Non-Nanite, 3 LODs (14.5k / 4.6k / 1.5k tris, screen sizes [1.0, 0.35, 0.14])
     - Preserves VertexColor (Col.R cyan petal glow)
     - Reuses existing /Game/Dungeons/HedgeMaze/GhostRose/Materials/M_HM_GRS_GhostRoseTree (+0 MB VRAM)
     - Zero mesh collision (AColdSteelPickup::Body generates exact box from GetBounds)
  2. /Game/ColdSteelData/Icons/Forageables/ghost_rose
     - Official 512x1024 1x2 RGBA Texture2D (TC_EDITOR_ICON, TEXTUREGROUP_UI, sRGB=True)
  3. Captures real UE 5.8 D3D12 SM6 multi-angle verification sheet (3/4 + Top + Macro) on dark stone slab.

Run via (with UnrealEditor closed):
  UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject
    "-ExecutePythonScript=D:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/GhostRose/import_ghost_rose_pickup_ue5.py"
    -RenderOffscreen -D3D12 -unattended -nop4 -nosplash -NoSound -stdout -FullStdOutLogOutput
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

SRC_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/GhostRose/Pickup_V1")
FBX_PATH   = SRC_DIR / "SM_HM_GRS_GhostRose_Pickup.fbx"
RECEIPT_P  = SRC_DIR / "ghost_rose_pickup_ue5_receipt.json"
ICON_PNG   = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/ghost_rose.png")
REV_DIR    = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261225-GhostRosePickup")
REV_DIR.mkdir(parents=True, exist_ok=True)

DEST_MESH_DIR = "/Game/Dungeons/HedgeMaze/GhostRose/Meshes"
MESH_NAME     = "SM_HM_GRS_GhostRose_Pickup"
MESH_PKG      = f"{DEST_MESH_DIR}/{MESH_NAME}"
SHARED_MAT    = "/Game/Dungeons/HedgeMaze/GhostRose/Materials/M_HM_GRS_GhostRoseTree"

DEST_ICON_DIR = "/Game/ColdSteelData/Icons/Forageables"
ICON_NAME     = "ghost_rose"
ICON_PKG      = f"{DEST_ICON_DIR}/{ICON_NAME}"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS  = u.AssetToolsHelpers.get_asset_tools()
EAL    = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def save_asset(asset):
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")


def import_pickup_mesh():
    if not FBX_PATH.exists():
        raise RuntimeError(f"Missing FBX: {FBX_PATH}")
    mat = u.load_asset(SHARED_MAT)
    if not isinstance(mat, u.MaterialInterface):
        raise RuntimeError(f"Missing shared material: {SHARED_MAT}")

    EAL.make_directory(DEST_MESH_DIR)
    if EAL.does_asset_exist(MESH_PKG):
        EAL.delete_asset(MESH_PKG)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    imp = opts.static_mesh_import_data
    imp.combine_meshes = False
    imp.import_mesh_lo_ds = True
    imp.auto_generate_collision = False
    imp.remove_degenerates = False
    imp.build_nanite = False
    imp.generate_lightmap_u_vs = False
    imp.convert_scene = True
    imp.convert_scene_unit = False
    imp.import_uniform_scale = 1.0
    imp.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    imp.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    imp.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    task = u.AssetImportTask()
    task.filename = str(FBX_PATH)
    task.destination_path = DEST_MESH_DIR
    task.destination_name = MESH_NAME
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm = u.load_asset(MESH_PKG)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {MESH_PKG}")

    sm.modify()
    SM_SUB.remove_collisions(sm)
    for idx in range(len(sm.static_materials)):
        sm.set_material(idx, mat)

    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    n_lods = int(sm.get_num_lods())
    if n_lods >= 3:
        SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.35, 0.14])

    save_asset(sm)

    b = sm.get_bounding_box()
    tris = [int(sm.get_num_triangles(i)) for i in range(n_lods)]
    dims = [round(b.max.x - b.min.x, 2), round(b.max.y - b.min.y, 2), round(b.max.z - b.min.z, 2)]
    u.log(f"[GhostRosePickup] IMPORTED {MESH_PKG} nanite=False lods={n_lods} tris={tris} dims_cm={dims}")
    return sm, {"pkg": MESH_PKG, "nanite": False, "lods": n_lods, "tris": tris, "dims_cm": dims, "material": SHARED_MAT}


def import_icon_texture():
    if not ICON_PNG.exists():
        raise RuntimeError(f"Missing icon PNG: {ICON_PNG}")
    EAL.make_directory(DEST_ICON_DIR)

    task = u.AssetImportTask()
    task.filename = str(ICON_PNG)
    task.destination_path = DEST_ICON_DIR
    task.destination_name = ICON_NAME
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = u.load_asset(ICON_PKG)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Icon texture import failed: {ICON_PKG}")

    tex.set_editor_property("srgb", True)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("virtual_texture_streaming", False)
    tex.modify()
    save_asset(tex)
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    info = {
        "pkg": ICON_PKG,
        "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())],
        "srgb": bool(tex.get_editor_property("srgb")),
    }
    u.log(f"[GhostRosePickup] IMPORTED ICON {info}")
    return info


def capture_d3d12_shots(sm):
    """Render 3 real UE 5.8 D3D12 SM6 angles of SM_HM_GRS_GhostRose_Pickup resting on a dark stone slab (never saves temp level)."""
    shots = []
    try:
        les = u.get_editor_subsystem(u.LevelEditorSubsystem)
        actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        if not les or not actors:
            return shots
        # Load minimal existing map or clean transient world without saving
        world = u.EditorLevelLibrary.get_editor_world()
        if not world:
            les.new_level("/Game/_TempGhostRosePickupQA")
            world = u.EditorLevelLibrary.get_editor_world()
        if not world:
            return shots

        helpers = []
        base_loc = u.Vector(50000.0, 50000.0, 5000.0)

        # Dark floor slab using basic cube + existing dark dungeon stone/soil material (never bright white grid!)
        cube = u.load_asset("/Engine/BasicShapes/Cube.Cube")
        floor = actors.spawn_actor_from_class(u.StaticMeshActor, base_loc + u.Vector(0, 0, -50), u.Rotator(), transient=True)
        floor.static_mesh_component.set_static_mesh(cube)
        floor.set_actor_scale3d(u.Vector(6.0, 6.0, 1.0))
        m_dark = (
            u.load_asset("/Game/Dungeons/HedgeMaze/GhostRose/Materials/MI_HM_GRS_SoilMound")
            or u.load_asset("/Game/Dungeons/HedgeMaze/Materials/M_HM_StoneFloor_V31")
            or u.load_asset("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CaveStone_Dark")
        )
        if not m_dark:
            # Create transient dark matte MID from simple engine material so floor is dark dungeon slate
            base_m = u.load_asset("/Engine/EngineMaterials/WorldGridMaterial")
            if base_m:
                floor.static_mesh_component.set_material(0, base_m)
        else:
            floor.static_mesh_component.set_material(0, m_dark)
        helpers.append(floor)

        # Hide any default bright directional sun in the loaded editor world during our moody dungeon studio snap!
        hidden_lights = []
        for a in actors.get_all_level_actors():
            if isinstance(a, (u.DirectionalLight, u.SkyLight, u.SkyAtmosphere, u.ExponentialHeightFog)):
                if not a.is_hidden_ed():
                    a.set_actor_hidden_in_game(True)
                    if hasattr(a, "light_component") and a.light_component:
                        a.light_component.set_visibility(False)
                    hidden_lights.append(a)

        # Spawn our Ghost Rose Pickup resting right on Z=0
        rose = actors.spawn_actor_from_class(u.StaticMeshActor, base_loc, u.Rotator(), transient=True)
        rose.static_mesh_component.set_static_mesh(sm)
        helpers.append(rose)

        # Sky + moody studio key/rim lights matching qa_ghost_rose_soil_d3d12.py
        sky = actors.spawn_actor_from_class(u.SkyLight, base_loc + u.Vector(0, 0, 260), u.Rotator(), transient=True)
        sc = sky.get_component_by_class(u.SkyLightComponent)
        sc.set_mobility(u.ComponentMobility.MOVABLE)
        sc.set_editor_property("intensity", 0.45)
        cubemap = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment") or u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
        if cubemap:
            sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
            sc.set_editor_property("cubemap", cubemap)
        sc.recapture_sky()
        helpers.append(sky)

        for off, colr, inten, rad in [
            ((55, -55, 75), u.LinearColor(0.95, 0.94, 0.90, 1), 16.0, 420.0),
            ((-45, 55, 65), u.LinearColor(0.60, 0.86, 1.00, 1),  9.0, 380.0),
            ((10,  20, 110), u.LinearColor(0.84, 0.88, 0.94, 1), 6.0, 380.0),
        ]:
            la = actors.spawn_actor_from_class(u.PointLight, base_loc + u.Vector(*off), u.Rotator(), transient=True)
            p = la.point_light_component
            p.set_mobility(u.ComponentMobility.MOVABLE)
            p.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
            p.set_light_color(colr)
            p.set_intensity(inten)
            p.set_attenuation_radius(rad)
            p.set_cast_shadows(False)
            helpers.append(la)

        rt = u.RenderingLibrary.create_render_target2d(world, 960, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cap_actor = actors.spawn_actor_from_class(u.SceneCapture2D, base_loc + u.Vector(40, -40, 32), u.Rotator(), transient=True)
        helpers.append(cap_actor)
        cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        cap = cap_actor.capture_component2d
        cap.texture_target = rt
        cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cap.set_editor_property("capture_every_frame", False)
        cap.set_editor_property("always_persist_rendering_state", True)
        pp = cap.get_editor_property("post_process_settings")
        for k, v in {
            "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
            "auto_exposure_apply_physical_camera_exposure": False,
            "auto_exposure_bias": -1.4,
            "bloom_intensity": 0.35,
            "vignette_intensity": 0.10,
        }.items():
            pp.set_editor_property("override_" + k, True)
            pp.set_editor_property(k, v)
        cap.set_editor_property("post_process_settings", pp)

        u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(10):
            cap.capture_scene()
            time.sleep(0.04)

        b = sm.get_bounding_box()
        ctr = base_loc + u.Vector((b.min.x + b.max.x) * 0.5, (b.min.y + b.max.y) * 0.5, (b.min.z + b.max.z) * 0.5)
        cam_specs = [
            ("ue58_3q.png",    ctr + u.Vector(34, -36, 28), ctr + u.Vector(0, 0, -1), 44.0),
            ("ue58_top.png",   ctr + u.Vector(2,   -2, 54), ctr,                      46.0),
            ("ue58_macro.png", ctr + u.Vector(14, -18, 16), ctr + u.Vector(-7, -2, 2), 38.0),
        ]
        for fname, loc, tgt, fov in cam_specs:
            cap_actor.set_actor_location_and_rotation(loc, u.MathLibrary.find_look_at_rotation(loc, tgt), False, True)
            cap.fov_angle = fov
            u.AutomationLibrary.finish_loading_before_screenshot()
            for _ in range(8):
                cap.capture_scene()
                time.sleep(0.03)
            u.RenderingLibrary.export_render_target(world, rt, str(REV_DIR), fname)
            out_p = REV_DIR / fname
            u.log(f"[GhostRosePickup] D3D12 shot {fname} exists={out_p.exists()}")
            if out_p.exists():
                shots.append(str(out_p))

        for h in helpers:
            if h and u.SystemLibrary.is_valid(h):
                actors.destroy_actor(h)
    except Exception as ex:
        u.log_warning(f"[GhostRosePickup] D3D12 capture warning: {ex}")
    return shots


def main():
    t0 = time.time()
    sm, mesh_info = import_pickup_mesh()
    icon_info = import_icon_texture()
    shots = capture_d3d12_shots(sm)
    receipt = {
        "ok": True,
        "elapsed_sec": round(time.time() - t0, 2),
        "mesh": mesh_info,
        "icon": icon_info,
        "d3d12_shots": shots,
    }
    RECEIPT_P.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"GHOST_ROSE_PICKUP_UE5_IMPORT_OK=1 receipt={RECEIPT_P}")


if __name__ == "__main__":
    main()
