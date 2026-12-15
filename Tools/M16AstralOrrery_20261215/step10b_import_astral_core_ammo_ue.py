"""Step 10B: Import SM_M16Astral_CoreAmmo.fbx into UE 5.8 with 3 Non-Nanite LODs,
bind existing SM6+HWRT weapon materials (+0 MB extra textures), verify LOD/shader stats,
and render a real UE 5.8 D3D12 verification contact sheet.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
FBX_PATH = PROD / "Exports" / "SM_M16Astral_CoreAmmo.fbx"
REV = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215")
RAW = REV / "D3D12_CoreAmmo_Raw"
RECEIPT_PATH = PROD / "astral_core_ammo_ue_receipt.json"

AO_GAME = "/Game/Weapons/M16A2/AstralOrrery_20261215"
DEST_PATH = f"{AO_GAME}/Rings"
ASSET_NAME = "SM_M16Astral_CoreAmmo"
ASSET_PKG = f"{DEST_PATH}/{ASSET_NAME}"


def compose_sheet():
    from PIL import Image, ImageDraw, ImageFont

    def get_font(sz: int):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    ft, fl = get_font(22), get_font(16)
    tw, th, pad, hdr = 560, 420, 12, 42
    sheet = Image.new("RGB", (2 * tw + 3 * pad, hdr + th + 26 + 2 * pad), (12, 16, 22))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 9), "M16A2 星陨核心弹药 · UE 5.8 D3D12 实机地面掉落模型验收 (SM_M16Astral_CoreAmmo, 3-LOD)", fill=(115, 215, 255), font=ft)
    for idx, (fn, label) in enumerate([
        ("ue_coreammo_hero.png", "UE 5.8 D3D12 Hero 3/4 (M_M16Astral_StarCore + RingGold + RingPlatinum)"),
        ("ue_coreammo_ground.png", "UE 5.8 D3D12 Ground Pickup Scale & Readability (9.4cm Outer Halo)"),
    ]):
        x = pad + idx * (tw + pad)
        y = hdr + pad
        im = Image.open(RAW / fn).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))
        dr.rectangle([x, y + th, x + tw, y + th + 24], fill=(20, 26, 36))
        dr.text((x + 8, y + th + 3), label, fill=(234, 242, 252), font=fl)
    out = REV / "Sheet_AstralCoreAmmo_UE5_D3D12.png"
    sheet.save(out)
    print(f"Wrote {out}")


def run_ue(qa_only: bool = False):
    import unreal as u

    E = u.EditorAssetLibrary
    SMSub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

    if not qa_only:
        assert FBX_PATH.exists(), f"Missing FBX: {FBX_PATH}"
        A = u.AssetToolsHelpers.get_asset_tools()
        # 1. Clean FBX StaticMesh import (Non-Nanite, zero auto-material spam, keep custom normals)
        flag = "Interchange.FeatureFlags.Import.FBX"
        prev_flag = int(u.SystemLibrary.get_console_variable_int_value(flag))
        u.SystemLibrary.execute_console_command(None, f"{flag} 0")
        try:
            opts = u.FbxImportUI()
            opts.import_mesh = True
            opts.import_as_skeletal = False
            opts.import_materials = False
            opts.import_textures = False
            opts.import_animations = False
            opts.automated_import_should_detect_type = False
            opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
            sm_data = opts.static_mesh_import_data
            sm_data.combine_meshes = True
            sm_data.auto_generate_collision = False
            sm_data.build_nanite = False
            sm_data.generate_lightmap_u_vs = False
            sm_data.remove_degenerates = False
            sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

            task = u.AssetImportTask()
            task.filename = str(FBX_PATH)
            task.destination_path = DEST_PATH
            task.destination_name = ASSET_NAME
            task.automated = True
            task.replace_existing = True
            task.replace_existing_settings = True
            task.save = False
            task.options = opts
            task.factory = u.FbxFactory()
            A.import_asset_tasks([task])
        finally:
            u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")

    sm = u.load_asset(ASSET_PKG)
    assert isinstance(sm, u.StaticMesh), f"Failed loading StaticMesh {ASSET_PKG}"

    if not qa_only:
        # Enforce Non-Nanite explicitly
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)

        # Bind existing SM6+HWRT materials by slot name (+0 MB extra textures!)
        mat_map = {
            "M_M16Astral_StarCore": u.load_asset(f"{AO_GAME}/Materials/M_M16Astral_StarCore"),
            "M_M16Astral_RingGold": u.load_asset(f"{AO_GAME}/Materials/M_M16Astral_RingGold"),
            "M_M16Astral_RingPlatinum": u.load_asset(f"{AO_GAME}/Materials/M_M16Astral_RingPlatinum"),
        }
        for i, slot in enumerate(sm.static_materials):
            sname = str(slot.material_slot_name)
            mat = mat_map.get(sname)
            if not mat:
                if i == 0:
                    mat = mat_map["M_M16Astral_StarCore"]
                elif i == 1:
                    mat = mat_map["M_M16Astral_RingGold"]
                else:
                    mat = mat_map["M_M16Astral_RingPlatinum"]
            assert mat is not None, f"Missing material for slot {i}:{sname}"
            sm.set_material(i, mat)

        # Generate clean 3-level LODs (LOD0 100%, LOD1 45% @ 0.25, LOD2 18% @ 0.08) + simple sphere collision
        lod_opts = u.StaticMeshReductionOptions()
        lod_opts.auto_compute_lod_screen_size = False
        l0 = u.StaticMeshReductionSettings(); l0.percent_triangles = 1.00; l0.screen_size = 1.00
        l1 = u.StaticMeshReductionSettings(); l1.percent_triangles = 0.45; l1.screen_size = 0.25
        l2 = u.StaticMeshReductionSettings(); l2.percent_triangles = 0.18; l2.screen_size = 0.08
        lod_opts.reduction_settings = [l0, l1, l2]
        SMSub.set_lods(sm, lod_opts)
        SMSub.remove_collisions(sm)
        SMSub.add_simple_collisions(sm, u.ScriptCollisionShapeType.SPHERE)

        saved = E.save_loaded_asset(sm, False)
        assert saved, f"Failed saving {ASSET_PKG}"
    else:
        saved = True

    bound_slots = [
        {"slot": i, "name": str(slot.material_slot_name), "material": slot.material_interface.get_path_name() if slot.material_interface else None}
        for i, slot in enumerate(sm.static_materials)
    ]

    lod_count = SMSub.get_lod_count(sm)
    lod_tris = [
        int(sm.get_num_triangles(li)) if hasattr(sm, "get_num_triangles") else int(SMSub.get_number_verts(sm, li))
        for li in range(lod_count)
    ]
    bounds = sm.get_bounds()
    nanite_on = bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
    assert not nanite_on and lod_count == 3, f"Bad LOD/Nanite state: nanite={nanite_on}, lods={lod_count}"
    assert float(bounds.box_extent.x) >= 2.0 and float(bounds.box_extent.z) >= 2.0, (
        f"Unexpected tiny/scaled bounds: {bounds.box_extent}"
    )

    # 2. Quick real UE 5.8 D3D12 visual capture
    RAW.mkdir(parents=True, exist_ok=True)
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for a in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass

    def spawn_dir(pitch, yaw, inten, rgb):
        a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 400), u.Rotator(0, float(pitch), float(yaw)))
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(inten))
        lc.set_editor_property("light_color", u.Color(r=int(rgb[0]*255), g=int(rgb[1]*255), b=int(rgb[2]*255), a=255))
        lc.set_editor_property("cast_shadows", False)

    spawn_dir(-35, -35, 3.8, (0.96, 0.98, 1.0))
    spawn_dir(-25, 145, 2.6, (0.80, 0.90, 1.0))
    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 2.2)
    env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube = u.load_asset("/Engine/BasicShapes/Cube")
    bmat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    fl = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -10.0), u.Rotator(0, 0, 0))
    fl.static_mesh_component.set_static_mesh(cube)
    fl.static_mesh_component.set_world_scale3d(u.Vector(6.0, 6.0, 0.2))
    fmid = fl.static_mesh_component.create_dynamic_material_instance(0, bmat)
    if fmid:
        fmid.set_vector_parameter_value("Color", u.LinearColor(0.06, 0.075, 0.10, 1.0))

    item_z = float(bounds.box_extent.z)
    obj = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, item_z), u.Rotator(0, 0, 0))
    obj.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    obj.static_mesh_component.set_static_mesh(sm)

    rt = u.RenderingLibrary.create_render_target2d(world, 1120, 840, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_a = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -30, 15), u.Rotator(0, 0, 0))
    cap = cap_a.capture_component2d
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
    pps.set_editor_property("auto_exposure_bias", 0.15)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.55)
    cap.set_editor_property("post_process_settings", pps)
    cap.set_editor_property("post_process_blend_weight", 1.0)

    def snap(name, eye, tgt, fov):
        rot = u.MathLibrary.make_rot_from_xz((tgt - eye).normal(), u.Vector(0, 0, 1))
        cap_a.set_actor_location_and_rotation(eye, rot, False, True)
        cap.set_editor_property("fov_angle", float(fov))
        for _ in range(3):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(RAW), f"{name}.png")

    snap("ue_coreammo_hero",   u.Vector(13.5, -18.5, item_z + 7.5),  u.Vector(0, 0, item_z), 32.0)
    snap("ue_coreammo_ground", u.Vector(22.0, -32.0, item_z + 20.0), u.Vector(0, 0, item_z - 0.5), 38.0)

    receipt = {
        "asset_path": sm.get_path_name(),
        "nanite_enabled": nanite_on,
        "lod_count": lod_count,
        "lod_tris": lod_tris,
        "bounds_extent_cm": [round(float(bounds.box_extent.x), 2), round(float(bounds.box_extent.y), 2), round(float(bounds.box_extent.z), 2)],
        "materials": bound_slots,
        "saved": bool(saved),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("STEP10B_ASTRAL_CORE_AMMO_UE_COMPLETE: " + json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_sheet()
    else:
        run_ue(qa_only=("--qa-only" in sys.argv))
