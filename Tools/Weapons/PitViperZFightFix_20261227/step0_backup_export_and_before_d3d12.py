r"""Step 0 — Backup (SHA-256) + Live FBX Export (with MorphTargets) + BEFORE UE 5.8 D3D12 QA Capture
for ALL 7 Pit Viper 2011 SkeletalMeshes (`PitViperZFightFix_20261227`).

Run via UE 5.8 D3D12 (-d3d12) so we both export live FBXs and capture exact BEFORE D3D12 close-ups in one pass.
"""
import hashlib, json, shutil
from pathlib import Path
import unreal as u

PROJ_ROOT   = Path(r"D:\FPS3D\FPSGAME")
WORK_DIR    = PROJ_ROOT / r"Work\PitViperZFightFix_20261227"
EXP_DIR     = WORK_DIR / "LiveExport"
BEFORE_IMG  = WORK_DIR / "BeforeD3D12"
ART_PROD    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PitViperZFightFix_20261227")
BACKUP_DIR  = ART_PROD / "Before"

for d in (WORK_DIR, EXP_DIR, BEFORE_IMG, ART_PROD, BACKUP_DIR):
    d.mkdir(parents=True, exist_ok=True)

TARGETS = {
    "single":        "/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny",
    "dual_l":        "/Game/Weapons/PitViper2011/Integrated20261002/Dual/l/SK_Dual_PitViper2011_l",
    "dual_r":        "/Game/Weapons/PitViper2011/Integrated20261002/Dual/r/SK_Dual_PitViper2011_r",
    "mixed_l":       "/Game/Weapons/PitViper2011/Mixed20261218/SK_Dual_PitViper2011_l",
    "pairsprint_r":  "/Game/Weapons/PitViper2011/PairSprintV5_20261218/SK_Dual_PitViper2011_r",
    "akimbo_l":      "/Game/Weapons/DualAkimboMW19_20261220/PitViper2011/l/SK_Dual_PitViper2011_l",
    "akimbo_r":      "/Game/Weapons/DualAkimboMW19_20261220/PitViper2011/r/SK_Dual_PitViper2011_r",
}

EXTRA_BACKUP_FILES = [
    PROJ_ROOT / r"Content\ColdSteelData\gunsmith.json",
    PROJ_ROOT / r"Content\ColdSteelData\items.json",
]

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

# 1. Immutable SHA-256 backup (only write if not already backed up!)
manifest_path = BACKUP_DIR / "backup_manifest.json"
if not manifest_path.exists():
    b_rows = []
    for key, ue_path in TARGETS.items():
        rel = ue_path.removeprefix("/Game/")
        for ext in (".uasset", ".uexp", ".ubulk", ".uptnl"):
            src = PROJ_ROOT / "Content" / (rel + ext)
            if not src.exists():
                continue
            dst = BACKUP_DIR / "Content" / (rel + ext)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            b_rows.append({
                "key": key,
                "src": str(src),
                "backup": str(dst),
                "bytes": src.stat().st_size,
                "sha256": sha256_file(src),
            })
    for src in EXTRA_BACKUP_FILES:
        rel = src.relative_to(PROJ_ROOT)
        dst = BACKUP_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        b_rows.append({
            "key": src.name,
            "src": str(src),
            "backup": str(dst),
            "bytes": src.stat().st_size,
            "sha256": sha256_file(src),
        })
    manifest_path.write_text(json.dumps({"rev": "PitViperZFightFix_20261227", "files": b_rows}, indent=2), encoding="utf-8")

    # Write one-click restore_before.ps1
    ps_lines = [
        '$ErrorActionPreference = "Stop"',
        '$m = Get-Content -Raw -Path "$PSScriptRoot\\backup_manifest.json" | ConvertFrom-Json',
        'foreach ($f in $m.files) {',
        '    Copy-Item -LiteralPath $f.backup -Destination $f.src -Force',
        '    $h = (Get-FileHash -Algorithm SHA256 -LiteralPath $f.src).Hash.ToLower()',
        '    if ($h -ne $f.sha256) { throw "SHA mismatch restoring $($f.src)" }',
        '    Write-Host "RESTORED OK: $($f.key) -> $($f.src)"',
        '}',
    ]
    (BACKUP_DIR / "restore_before.ps1").write_text("\n".join(ps_lines) + "\n", encoding="utf-8")
    u.log(f"BACKUP_DONE files={len(b_rows)} dir={BACKUP_DIR}")
else:
    u.log(f"BACKUP_EXISTS skipping overwrite: {manifest_path}")

# 2. Export ALL 7 live SkeletalMeshes with MorphTargets preserved
fbx_opts = u.FbxExportOption()
fbx_opts.set_editor_property("ascii", False)
fbx_opts.set_editor_property("level_of_detail", False)
fbx_opts.set_editor_property("collision", False)
fbx_opts.set_editor_property("vertex_color", False)
fbx_opts.set_editor_property("export_morph_targets", True)

sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

live_manifest = {"skeletal": {}}
for key, up in TARGETS.items():
    sk = u.load_asset(up)
    assert sk is not None, f"Failed loading {up}"
    out_fbx = EXP_DIR / f"{key}_live.fbx"
    et = u.AssetExportTask()
    et.set_editor_property("object", sk)
    et.set_editor_property("filename", str(out_fbx))
    et.set_editor_property("automated", True)
    et.set_editor_property("replace_identical", True)
    et.set_editor_property("prompt", False)
    et.set_editor_property("options", fbx_opts)
    ok = bool(u.Exporter.run_asset_export_task(et))
    assert ok and out_fbx.exists(), f"FBX export failed for {key}"

    skel   = sk.get_editor_property("skeleton")
    lod_s  = sk.get_editor_property("lod_settings")
    phys   = sk.get_editor_property("physics_asset")
    pp_abp = sk.get_editor_property("post_process_anim_blueprint")
    morph_names = [str(n) for n in sk.get_all_morph_target_names()]

    act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    num_bones = int(comp.get_num_bones())
    actors_sub.destroy_actor(act)

    live_manifest["skeletal"][key] = {
        "ue_path": up,
        "fbx_path": str(out_fbx),
        "skeleton": skel.get_path_name() if skel else None,
        "lod_settings": lod_s.get_path_name() if lod_s else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "post_process_abp": pp_abp.get_path_name() if pp_abp else None,
        "num_bones": num_bones,
        "num_lods": int(sk_sub.get_lod_count(sk)),
        "num_morphs": len(morph_names),
        "morph_names": morph_names,
        "materials": [
            {"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else None}
            for i, m in enumerate(sk.materials)
        ],
    }
    u.log(f"LIVE_SK {key:14s} bones={num_bones:3d} morphs={len(morph_names):2d} lods={live_manifest['skeletal'][key]['num_lods']} mats={len(sk.materials)}")

(WORK_DIR / "live_pre_edit_manifest.json").write_text(json.dumps(live_manifest, indent=2), encoding="utf-8")

# 3. Capture BEFORE UE 5.8 D3D12 SM6 close-ups (exact Gunsmith workbench lighting + camera angles!)
u.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")
u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(None, "r.Streaming.PoolSize 4096")
u.SystemLibrary.execute_console_command(None, "r.ForceLOD 0")
u.AutomationLibrary.finish_loading_before_screenshot()

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
origin = u.Vector(0.0, 0.0, 5400.0)
spawned = []

for ex in actors_sub.get_all_level_actors():
    for lc in ex.get_components_by_class(u.LightComponent):
        if lc.is_visible(): lc.set_visibility(False)
    for ppc in ex.get_components_by_class(u.PostProcessComponent):
        if ppc.get_editor_property("enabled"): ppc.set_editor_property("enabled", False)
    if isinstance(ex, u.PostProcessVolume) and ex.get_editor_property("enabled"):
        ex.set_editor_property("enabled", False)
    if isinstance(ex, (u.ExponentialHeightFog, u.SkyAtmosphere)):
        if ex.root_component and ex.root_component.is_visible(): ex.root_component.set_visibility(False)

def spawn_a(cls, loc, rot=u.Rotator()):
    a = actors_sub.spawn_actor_from_class(cls, loc, rot, transient=True)
    spawned.append(a)
    return a

sl = spawn_a(u.SkyLight, origin + u.Vector(0, 0, 350))
sl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
for pn in ("lower_hemisphere_is_black", "lower_hemisphere_is_solid_color"):
    try: sl.light_component.set_editor_property(pn, False)
    except Exception: pass
cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment") or u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
if cube: sl.light_component.set_cubemap(cube)
sl.light_component.set_intensity(2.2)
sl.light_component.set_cast_shadows(False)
sl.light_component.recapture_sky()

for rot, power, col in [
    (u.Rotator(-32.0, -142.0, 0.0), 3.6, u.LinearColor(1.00, 0.98, 0.95, 1.0)),
    (u.Rotator(-18.0, +148.0, 0.0), 2.4, u.LinearColor(0.86, 0.93, 1.00, 1.0)),
    (u.Rotator(-38.0,  -35.0, 0.0), 2.0, u.LinearColor(0.96, 0.98, 1.00, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

softboxes = []
for lumens, w_cm, h_cm, col in [
    (75.0, 110.0, 120.0, u.LinearColor(1.00, 0.99, 0.97, 1.0)),
    (45.0, 120.0, 110.0, u.LinearColor(0.88, 0.94, 1.00, 1.0)),
    (90.0,  50.0, 110.0, u.LinearColor(1.00, 0.98, 0.95, 1.0)),
]:
    rl = spawn_a(u.RectLight, origin + u.Vector(0, 0, 100), u.Rotator())
    rc_l = rl.rect_light_component
    rc_l.set_mobility(u.ComponentMobility.MOVABLE)
    rc_l.set_editor_property("intensity_units", u.LightUnits.LUMENS)
    rc_l.set_intensity(lumens)
    rc_l.set_editor_property("source_width", w_cm)
    rc_l.set_editor_property("source_height", h_cm)
    rc_l.set_editor_property("attenuation_radius", 600.0)
    rc_l.set_light_color(col)
    rc_l.set_cast_shadows(False)
    softboxes.append(rl)

bg_actor = spawn_a(u.StaticMeshActor, origin + u.Vector(-180.0, 0.0, 0.0), u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 14.0, 10.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg: mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.085, 0.098, 0.120, 1.0))

sk_pv  = u.load_asset(TARGETS["single"])
sm_vip = u.load_asset("/Game/Weapons/PitViper2011/VipGrip20261002/SM_PitViper2011_VipViperGrip")
mi_vip = u.load_asset("/Game/Weapons/PitViper2011/GripSurfaceV2_20261226/Materials/MI_PV2011_Grip_VipScales_V2")

pv_actor = spawn_a(u.SkeletalMeshActor, origin, u.Rotator())
skc = pv_actor.skeletal_mesh_component
skc.set_skeletal_mesh_asset(sk_pv)
skc.set_forced_lod(1)
for i, ms in enumerate(sk_pv.materials):
    if "Skin" in str(ms.material_slot_name):
        skc.show_material_section(i, i, False, 0)

vip_actor = spawn_a(u.StaticMeshActor, origin, u.Rotator())
vip_c = vip_actor.static_mesh_component
vip_c.set_mobility(u.ComponentMobility.MOVABLE)
vip_c.set_static_mesh(sm_vip)
vip_c.set_material(0, mi_vip)
vip_c.set_cast_shadow(False)

rt = u.RenderingLibrary.create_render_target2d(
    world, 1280, 960, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB, u.LinearColor(0.085, 0.098, 0.120, 1.0)
)
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(100, 0, 0), u.Rotator())
cap = cap_a.capture_component2d
cap.texture_target = rt
cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
cap.post_process_blend_weight = 1.0
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("override_custom_near_clipping_plane", True)
cap.set_editor_property("custom_near_clipping_plane", 0.5)

pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 0.45)
if cube:
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 1.8)]:
        try: pps.set_editor_property(k, v)
        except Exception: pass
pps.set_editor_property("override_bloom_intensity", True); pps.set_editor_property("bloom_intensity", 0.01)
pps.set_editor_property("override_vignette_intensity", True); pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True); pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps

# Measure weapon axes directly from bones!
b_mag  = skc.get_socket_location("WPN_MagRelease")
b_trig = skc.get_socket_location("WPN_Trigger")
b_safe = skc.get_socket_location("WPN_Safety")
b_slid = skc.get_socket_location("WPN_Slide")
u.log(f"BONES_W: MagRel={b_mag} Trig={b_trig} Safety={b_safe} Slide={b_slid}")

# Pistol forward = Safety -> Trigger (projected horizontal), up = +Z, side = up x fwd (perpendicular to pistol plane)
fwd = b_trig - b_safe
fwd = u.Vector(fwd.x, fwd.y, 0.0); fwd.normalize()
up = u.Vector(0.0, 0.0, 1.0)
side = up.cross(fwd); side.normalize()
# Exact red-circle center: between MagRelease and Safety, slightly above MagRelease
rc_center = b_mag * 0.55 + b_safe * 0.45 + u.Vector(0.0, 0.0, -0.3)
full_center = b_trig * 0.5 + b_safe * 0.5 + u.Vector(0.0, 0.0, -1.5)

def capture_view(filename, cam_world, target_world, show_actors, fov=26.0, warmup=6):
    rot = u.MathLibrary.find_look_at_rotation(cam_world, target_world)
    cfwd = u.MathLibrary.get_forward_vector(rot)
    crgt = u.MathLibrary.get_right_vector(rot)
    cup  = u.MathLibrary.get_up_vector(rot)
    for sb, off in zip(softboxes, [
        (cfwd * -95.0 - crgt * 50.0 + cup * 65.0),
        (cfwd * -85.0 + crgt * 70.0 - cup * 15.0),
        (cfwd *  55.0 + crgt * 30.0 + cup * 75.0),
    ]):
        sb_pos = target_world + off
        sb.set_actor_location_and_rotation(sb_pos, u.MathLibrary.find_look_at_rotation(sb_pos, target_world), False, False)
    bg_comp.set_world_location(target_world + cfwd * 180.0, False, False)
    bg_comp.set_world_rotation(rot, False, False)
    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    for act in show_actors:
        cap.show_only_actor_components(act)
    cap_a.set_actor_location_and_rotation(cam_world, rot, False, False)
    cap.fov_angle = fov
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(warmup):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 640, 480, False)
    u.RenderingLibrary.export_render_target(world, rt, str(BEFORE_IMG), filename)
    u.log(f"CAPTURED {filename}")

# Capture from BOTH +side and -side, oblique, frontstrap, backstrap, and LOD1!
capture_view("B01_SideA_Full.png",      full_center + side * 42.0 + u.Vector(0, 0, 1.0), full_center, [pv_actor, vip_actor], fov=30.0)
capture_view("B02_SideA_Macro.png",     rc_center + side * 14.5 + u.Vector(0, 0, 0.3), rc_center, [pv_actor, vip_actor], fov=26.0)
capture_view("B03_SideA_Oblique.png",   rc_center + side * 12.5 + fwd * 7.0 + u.Vector(0, 0, 2.0), rc_center, [pv_actor, vip_actor], fov=26.0)
capture_view("B04_SideB_Macro.png",     rc_center - side * 14.5 + u.Vector(0, 0, 0.3), rc_center, [pv_actor, vip_actor], fov=26.0)
capture_view("B05_Frontstrap.png",      (b_mag + u.Vector(0, 0, -2.5)) + fwd * 14.0 + side * 8.0 + u.Vector(0, 0, -1.5), b_mag + u.Vector(0, 0, -2.8), [pv_actor, vip_actor], fov=28.0)
capture_view("B06_Backstrap.png",       (b_safe + u.Vector(0, 0, -3.5)) - fwd * 14.0 + side * 8.0 + u.Vector(0, 0, 0.0), b_safe + u.Vector(0, 0, -3.5), [pv_actor, vip_actor], fov=28.0)
# LOD1 test!
skc.set_forced_lod(2)
capture_view("B07_SideA_LOD1_Macro.png", rc_center + side * 14.5 + u.Vector(0, 0, 0.3), rc_center, [pv_actor, vip_actor], fov=26.0)

for a in spawned:
    try: a.destroy_actor()
    except Exception: pass
u.log("STEP0_ALL_DONE")
