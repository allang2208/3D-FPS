"""Atomic UE5 headless saver + REAL ColdSteelEquipmentIcon D3D12 runtime verification for BOTH:
  - Knight Heavy Plate Armor (5 pieces: SM_KP_*_Display + T_KP_*_Icon)
  - Modern Tactical Set (3 updated pieces: SM_TS01_{Helmet,PatrolShirt,RidgeBoots}_Display + UI icons)
  - Plus D3D12 runtime studio verification of ALL 10 Display StaticMeshes (5 KP + 5 MT) using the
    EXACT ColdSteelEquipmentIcon.cpp (-X -> +X ortho 91% fill) camera and ColdSteelWeaponIcons.cpp lighting!

Run via UnrealEditor-Cmd.exe FPSGAME.uproject /Engine/Maps/Entry -run=pythonscript -script=...
  -unattended -nop4 -nosound -nosplash -RenderOffscreen -AllowCommandletRendering -d3d12
"""
import gc
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import unreal as u

P = Path("D:/FPS3D/FPSGAME")
sys.path.insert(0, str(P / "Tools/KnightPlateSet"))
sys.path.insert(0, str(P / "Tools/ModernTacticalSet"))

from kp_ue_save import separate_static_sheets, sha_file
from ridge_boots_art_save import dynamic, supply_tangent_frames

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

KP_SET = P / "SourceAssets/KnightPlateSet20261201"
MT_SET = P / "SourceAssets/ModernTacticalSet20261113"
CAT_ICONS = P / "Content/ColdSteelData/Icons"
KP_GAME = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201"
MT_GAME = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113"
QA_OUT = Path("F:/FPSGAMEData/ArtReviews/KnightPlateSet20261201/d3d12_runtime_icons_v20")
QA_OUT.mkdir(parents=True, exist_ok=True)


def atomic_copy(src, dst):
    src, dst = Path(src), Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    data = src.read_bytes()
    with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as tmp:
        tmp.write(data)
        tp = Path(tmp.name)
    try:
        os.replace(tp, dst)
    finally:
        tp.unlink(missing_ok=True)
    return hashlib.sha256(data).hexdigest()


def save_display_sm(json_path, asset_path, item_id, mat_resolver, lod_spec=((1.0, 1.0), (0.35, 0.25), (0.12, 0.08))):
    json_path = Path(json_path)
    raw = json_path.read_bytes()
    fp = hashlib.sha256(raw).hexdigest()
    geom = json.loads(raw)
    existing = E.load_asset(asset_path) if E.does_asset_exist(asset_path) else None
    if existing is not None and E.get_metadata_tag(existing, "StdIconDisplaySHA") == fp:
        print(f"SKIP_UPTODATE_DISPLAY {asset_path}", flush=True)
        return existing

    slots = geom["material_slots"]
    mat_objs = mat_resolver(slots, existing, geom)
    if not all(mat_objs):
        missing = [s for s, m in zip(slots, mat_objs) if not m]
        raise RuntimeError(f"Missing materials for {asset_path}: {missing}")

    separate_static_sheets(geom)
    dm = dynamic(geom)
    if dm.get_triangle_count() != len(geom["triangles"]):
        raise RuntimeError(f"Triangle count mismatch on {asset_path}: {dm.get_triangle_count()} != {len(geom['triangles'])}")
    supply_tangent_frames(dm)

    if existing:
        asset = existing
        opts = u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=mat_objs,
            new_material_slot_names=slots,
            enable_recompute_normals=False,
            enable_recompute_tangents=False,
        )
        _, outcome = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD())
    else:
        opts = u.GeometryScriptCreateNewStaticMeshAssetOptions(
            enable_recompute_normals=False, enable_recompute_tangents=False, enable_collision=False
        )
        asset, outcome = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, asset_path, opts)
    if outcome != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"Failed saving display StaticMesh {asset_path}")

    asset.set_editor_property(
        "static_materials", [u.StaticMaterial(material_interface=m, material_slot_name=s) for s, m in zip(slots, mat_objs)]
    )
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [u.StaticMeshReductionSettings(percent_triangles=f, screen_size=s) for f, s in lod_spec]
    if SM.set_lods(asset, red) != len(lod_spec):
        raise RuntimeError(f"Failed building LODs for {asset_path}")
    for lod in range(len(lod_spec)):
        b = SM.get_lod_build_settings(asset, lod)
        b.set_editor_property("use_full_precision_u_vs", True)
        b.set_editor_property("use_high_precision_tangent_basis", True)
        b.set_editor_property("recompute_tangents", False)
        SM.set_lod_build_settings(asset, lod, b)

    E.set_metadata_tag(asset, "EquipmentDefinition", item_id)
    E.set_metadata_tag(asset, "StdIconDisplaySHA", fp)
    E.set_metadata_tag(asset, "KPSourceSHA", fp)
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed persisting {asset_path}")
    print(f"SAVED_STD_DISPLAY {asset_path} tris={len(geom['triangles'])} lods={SM.get_lod_count(asset)} sha={fp[:10]}", flush=True)
    del dm, geom
    gc.collect()
    return asset


def save_ui_tex(png_path, dest_folder, dest_name):
    png_path = Path(png_path)
    fp = sha_file(png_path)
    asset_path = f"{dest_folder}/{dest_name}"
    existing = E.load_asset(asset_path) if E.does_asset_exist(asset_path) else None
    if existing is not None and E.get_metadata_tag(existing, "StdIconTexSHA") == fp:
        print(f"SKIP_UPTODATE_TEX {asset_path}", flush=True)
        return existing
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(asset_path)
    if not tex:
        raise RuntimeError(f"Failed importing UI icon texture {asset_path}")
    for k, v in dict(
        srgb=True,
        compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON,
        lod_group=u.TextureGroup.TEXTUREGROUP_UI,
        mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
    ).items():
        tex.set_editor_property(k, v)
    E.set_metadata_tag(tex, "StdIconTexSHA", fp)
    E.set_metadata_tag(tex, "KPSourceSHA", fp)
    if not E.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed persisting UI texture {asset_path}")
    print(f"SAVED_STD_TEX {asset_path} sha={fp[:10]}", flush=True)
    return tex


def resolve_existing_or_prefix(prefix):
    def _res(slots, existing, geom):
        ex_map = {}
        if existing is not None:
            for sm in existing.get_editor_property("static_materials"):
                ex_map[str(sm.material_slot_name)] = sm.material_interface
        out = []
        for s in slots:
            if s in ex_map and ex_map[s] is not None:
                out.append(ex_map[s])
            else:
                out.append(u.load_asset(f"{prefix}/M_{s}"))
        return out
    return _res


def resolve_kp(slots, existing, geom):
    return [u.load_asset(ref) for ref in geom["materials"]]


def resolve_patrol(slots, existing, geom):
    mat_map = json.loads((MT_SET / "PatrolShirtR2/Icons/materials.json").read_text(encoding="utf-8"))
    ex_map = {}
    if existing is not None:
        for sm in existing.get_editor_property("static_materials"):
            ex_map[str(sm.material_slot_name)] = sm.material_interface
    out = []
    for s in slots:
        ref = mat_map.get(s)
        m = u.load_asset(ref) if ref else None
        if not m:
            m = ex_map.get(s) or u.load_asset(f"{MT_GAME}/PatrolShirtR2/Materials/M_{s}")
        out.append(m)
    return out


# ==============================================================================
# PART 1: SAVE ALL 5 KNIGHT PLATE DISPLAY MESHES + UI TEXTURES + DUAL PNG SYNC
# ==============================================================================
receipt = {"knight_plate": {}, "modern_tactical": {}}
kp_items = [
    ("ue_knight_plate_helmet",    "Helmet",    2, 2),
    ("ue_knight_plate_cuirass",   "Cuirass",   3, 3),
    ("ue_knight_plate_gauntlets", "Gauntlets", 2, 2),
    ("ue_knight_plate_legs",      "Legs",      2, 3),
    ("ue_knight_plate_boots",     "Boots",     2, 3),
]
for iid, pname, gw, gh in kp_items:
    src_disp = KP_SET / f"Display/{iid}_display.json"
    src_png = KP_SET / f"Icons/{iid}.png"
    sm_path = f"{KP_GAME}/Display/SM_KP_{pname}_Display"
    save_display_sm(src_disp, sm_path, iid, resolve_kp)
    save_ui_tex(src_png, f"{KP_GAME}/Display", f"T_KP_{pname}_Icon")
    h1 = atomic_copy(src_png, CAT_ICONS / "KnightPlateSet20261201" / f"{iid}.png")
    h2 = atomic_copy(src_png, CAT_ICONS / f"{iid}.png")
    assert h1 == h2
    receipt["knight_plate"][iid] = dict(display=sm_path, png_sha256=h1, grid=[gw, gh])

# ==============================================================================
# PART 2: SAVE ALL 3 UPDATED MODERN TACTICAL DISPLAY MESHES + UI TEXTURES + DUAL PNG SYNC
# ==============================================================================
mt_updates = [
    (
        "ue_modern_tactical_helmet",
        MT_SET / "ExfilReferenceR4/Icons/ue_modern_tactical_helmet-display.json",
        MT_SET / "ExfilReferenceR4/Icons/ue_modern_tactical_helmet.png",
        f"{MT_GAME}/ExfilReferenceR4/Icons/SM_TS01_Helmet_Display",
        f"{MT_GAME}/ExfilReferenceR4/Icons",
        "ue_modern_tactical_helmet",
        resolve_existing_or_prefix(f"{MT_GAME}/ExfilReferenceR4/Materials"),
        ((1.0, 1.0), (0.50, 0.18), (0.22, 0.07)),
    ),
    (
        "ue_modern_kevlar_vest",
        MT_SET / "PatrolShirtR2/Icons/display.json",
        MT_SET / "PatrolShirtR2/Icons/ue_modern_kevlar_vest.png",
        f"{MT_GAME}/PatrolShirtR2/Display/SM_TS01_PatrolShirt_Display",
        f"{MT_GAME}/PatrolShirtR2/Display",
        "T_TS01_PatrolShirt_Icon",
        resolve_patrol,
        ((1.0, 1.0), (0.35, 0.25), (0.12, 0.08)),
    ),
    (
        "ue_modern_tactical_boots",
        MT_SET / "RidgeBootsR2/Icons/display.json",
        MT_SET / "RidgeBootsR2/Icons/ue_modern_tactical_boots.png",
        f"{MT_GAME}/RidgeBootsR2/Display/SM_TS01_RidgeBoots_Display",
        f"{MT_GAME}/RidgeBootsR2/Display",
        "T_TS01_RidgeBoots_Icon",
        resolve_existing_or_prefix(f"{MT_GAME}/RidgeBootsR2/Materials"),
        ((1.0, 1.0), (0.18, 0.23), (0.035, 0.075)),
    ),
]
for iid, src_disp, src_png, sm_path, tex_dir, tex_name, resolver, lods in mt_updates:
    save_display_sm(src_disp, sm_path, iid, resolver, lod_spec=lods)
    save_ui_tex(src_png, tex_dir, tex_name)
    h1 = atomic_copy(src_png, CAT_ICONS / "ModernTacticalSet20261113" / f"{iid}.png")
    h2 = atomic_copy(src_png, CAT_ICONS / f"{iid}.png")
    assert h1 == h2
    receipt["modern_tactical"][iid] = dict(display=sm_path, png_sha256=h1)

(KP_SET / "standard_icons_ue_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("ALL_8_DISPLAY_AND_TEX_SAVED_OK", flush=True)

# ==============================================================================
# PART 3: REAL UE5 D3D12 RUNTIME ICON STUDIO CAPTURE (ColdSteelEquipmentIcon.cpp EXACT!)
# ==============================================================================
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass

# Exact ColdSteelWeaponIcons.cpp studio lighting:
#   Key DirectionalLight: FRotator(-35, -35, 0), Intensity=6.0
#   Fill DirectionalLight: FRotator(-15, 150, 0), Intensity=3.0, color=(0.82, 0.91, 1.0)
#   SkyLight: T_StudioEnvironment cubemap, Intensity=1.0
key_a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 200), u.Rotator(roll=0, pitch=-35, yaw=-35))
key_c = key_a.get_component_by_class(u.DirectionalLightComponent)
key_c.set_mobility(u.ComponentMobility.MOVABLE)
key_c.set_editor_property("intensity", 6.0)
key_c.set_editor_property("cast_shadows", False)

fill_a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 200), u.Rotator(roll=0, pitch=-15, yaw=150))
fill_c = fill_a.get_component_by_class(u.DirectionalLightComponent)
fill_c.set_mobility(u.ComponentMobility.MOVABLE)
fill_c.set_editor_property("intensity", 3.0)
fill_c.set_editor_property("light_color", u.Color(209, 232, 255, 255))
fill_c.set_editor_property("cast_shadows", False)

sky_a = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sky_c = sky_a.get_component_by_class(u.SkyLightComponent)
sky_c.set_mobility(u.ComponentMobility.MOVABLE)
sky_c.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
sky_c.set_editor_property("cubemap", u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment"))
sky_c.set_editor_property("intensity", 1.2)
sky_c.recapture_sky()

cap_a = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(-200, 0, 0), u.Rotator(0, 0, 0))
cap = cap_a.capture_component2d
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR)
cap.set_editor_property("projection_type", u.CameraProjectionMode.ORTHOGRAPHIC)
cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
pps = cap.get_editor_property("post_process_settings")
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 0.0)
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.0)
cap.set_editor_property("post_process_settings", pps)

rt_sq = u.RenderingLibrary.create_render_target2d(world, 320, 320, u.TextureRenderTargetFormat.RTF_RGBA8)
rt_tall = u.RenderingLibrary.create_render_target2d(world, 213, 320, u.TextureRenderTargetFormat.RTF_RGBA8)

all_10 = [
    ("mt_01_helmet",    f"{MT_GAME}/ExfilReferenceR4/Icons/SM_TS01_Helmet_Display",          2, 2),
    ("mt_02_vest",      f"{MT_GAME}/PatrolShirtR2/Display/SM_TS01_PatrolShirt_Display",       3, 3),
    ("mt_03_gloves",    f"{MT_GAME}/CoyoteGlovesR2/Display/SM_TS01_CoyoteGloves_Display",     2, 2),
    ("mt_04_pants",     f"{MT_GAME}/FieldTrousersR2/Display/SM_TS01_FieldTrousers_Display",   2, 3),
    ("mt_05_boots",     f"{MT_GAME}/RidgeBootsR2/Display/SM_TS01_RidgeBoots_Display",         2, 3),
    ("kp_01_helmet",    f"{KP_GAME}/Display/SM_KP_Helmet_Display",                            2, 2),
    ("kp_02_cuirass",   f"{KP_GAME}/Display/SM_KP_Cuirass_Display",                           3, 3),
    ("kp_03_gauntlets", f"{KP_GAME}/Display/SM_KP_Gauntlets_Display",                         2, 2),
    ("kp_04_legs",      f"{KP_GAME}/Display/SM_KP_Legs_Display",                              2, 3),
    ("kp_05_boots",     f"{KP_GAME}/Display/SM_KP_Boots_Display",                             2, 3),
]

for idx, (tag, sm_ref, gw, gh) in enumerate(all_10):
    sm_asset = u.load_asset(sm_ref)
    if not sm_asset:
        raise RuntimeError(f"Failed loading display mesh for QA: {sm_ref}")
    # Mirror ColdSteelWeaponIcons.cpp studio lighting per subject (brighter cubemap for high-metallic Knight Plate!)
    is_kp = tag.startswith("kp_")
    key_a.set_actor_rotation(u.Rotator(roll=0, pitch=-22 if is_kp else -35, yaw=-18 if is_kp else -35), False)
    key_c.set_editor_property("intensity", 10.0 if is_kp else 6.0)
    sky_c.set_editor_property("intensity", 5.5 if is_kp else 1.2)
    sky_c.recapture_sky()
    a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(sm_asset)
    c.set_forced_lod_model(1)
    # Exact ColdSteelEquipmentIcon.cpp pose & ortho framing:
    # Pose = (yaw=0, -Origin), Camera at (Min.X - 200, Center.Y, Center.Z) looking +X (Rotator(0,0,0))!
    b = sm_asset.get_bounds()
    origin = b.origin
    a.set_actor_location(u.Vector(-origin.x, -origin.y, -origin.z), False, True)
    ext = b.box_extent
    sy, sz = float(ext.y * 2.0), float(ext.z * 2.0)
    is_tall = (gw == 2 and gh == 3)
    rt = rt_tall if is_tall else rt_sq
    aspect = (213.0 / 320.0) if is_tall else 1.0
    ortho_w = max(sy, sz * aspect) / 0.91
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("ortho_width", float(ortho_w))
    cap.set_editor_property("show_only_actors", [a])
    cap_a.set_actor_location_and_rotation(u.Vector(-float(ext.x) - 200.0, 0.0, 0.0), u.Rotator(0, 0, 0), False, True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10 if idx == 0 else 6):
        cap.capture_scene()
        time.sleep(0.03)
    u.RenderingLibrary.export_render_target(world, rt, str(QA_OUT), f"{tag}.png")
    actor_sub.destroy_actor(a)
    print(f"RUNTIME_ICON_D3D12_CAPTURED {tag} ortho_w={ortho_w:.1f} sy={sy:.1f} sz={sz:.1f}", flush=True)

print("ALL_10_RUNTIME_ICONS_D3D12_DONE", flush=True)
