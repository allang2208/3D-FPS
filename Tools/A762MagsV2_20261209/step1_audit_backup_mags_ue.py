"""Step 1: Immutable backup, exact millimeter geometry extraction (in WPN_SOCKET_Magazine & WPN_root frames),
referencer check, and Before D3D12 multi-angle close-ups of all A762 magazines.
"""
import hashlib
import json
import math
import shutil
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762MagsV2_20261209")
BEFORE_DIR = PROD / "Before"
CONTRACTS_DIR = PROD / "Contracts"
WORK = ROOT / "Work/A762MagsV2_20261209"
RAW = WORK / "Before_D3D12"
for d in (BEFORE_DIR, CONTRACTS_DIR, RAW):
    d.mkdir(parents=True, exist_ok=True)

MAG_ASSETS = [
    "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_ext_mag",
    "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum",
    "/Game/Weapons/A762/DrumJoint20260926/SM_A762_drum",
    "/Game/Weapons/A762/ExtendedMagazine20261001/SM_A762_ext_mag_Continuous07",
    "/Game/Building/GunAssemblyCatalog20260928/a762/SM_GA_a762_magazine",
]

E = u.EditorAssetLibrary
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


# 1) Immutable backup + exact vertex/bbox/slice extraction
manifest = {"assets": []}
specs = {"assets": {}, "socket_transform": {}}

for pkg in MAG_ASSETS:
    rel = pkg.replace("/Game/", "") + ".uasset"
    src = ROOT / "Content" / rel
    if src.exists():
        dst = BEFORE_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(src, dst)
        manifest["assets"].append({"pkg": pkg, "src": str(src), "backup": str(dst), "sha256": sha256(dst)})

    sm = u.load_asset(pkg)
    if not sm:
        continue
    dm = u.DynamicMesh()
    AU.copy_mesh_from_static_mesh(
        sm, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    vlist_ret = Q.get_all_vertex_positions(dm, True)
    vlist = next(x for x in vlist_ret if isinstance(x, u.GeometryScriptVectorList)) if isinstance(vlist_ret, tuple) else vlist_ret
    pts = [(float(v.x), float(v.y), float(v.z)) for v in LU.convert_vector_list_to_array(vlist)]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]

    # Sample horizontal slices across Z for exact profile matching (in UE StaticMesh local cm!)
    slices = []
    if zs:
        zmin, zmax = min(zs), max(zs)
        for i in range(13):
            zv = zmin + (zmax - zmin) * (i / 12.0)
            sub = [p for p in pts if abs(p[2] - zv) < 0.75]
            if sub:
                slices.append({
                    "z": round(zv, 3),
                    "x": [round(min(p[0] for p in sub), 3), round(max(p[0] for p in sub), 3)],
                    "y": [round(min(p[1] for p in sub), 3), round(max(p[1] for p in sub), 3)],
                    "n": len(sub),
                })

    mats = []
    for m in sm.static_materials:
        mi = m.material_interface
        mats.append({"slot": str(m.material_slot_name), "mat": mi.get_path_name() if mi else None})
    refs = [str(r) for r in E.find_package_referencers_for_asset(pkg, False)]
    specs["assets"][pkg] = {
        "tris_lod0": int(sm.get_num_triangles(0)),
        "lods": int(ST.get_lod_count(sm)),
        "verts_src": len(pts),
        "bbox_min_cm": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)] if pts else [],
        "bbox_max_cm": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)] if pts else [],
        "materials": mats,
        "referencers": refs,
        "z_slices_cm": slices,
    }
    u.log(f"AUDIT_MAG: {pkg} tris={specs['assets'][pkg]['tris_lod0']} lods={specs['assets'][pkg]['lods']} slots={len(mats)} bb={specs['assets'][pkg]['bbox_min_cm']}..{specs['assets'][pkg]['bbox_max_cm']}")

(BEFORE_DIR / "backup_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

# 2) Measure exact WPN_SOCKET_Magazine relative transform to WPN_root in idle + drum_reload hand positions!
sk_a762 = u.load_asset("/Game/Weapons/A762/Integrated20260920/SK_A762_Manny")
idle_anim = u.load_asset("/Game/Weapons/A762/Integrated20260920/Animations/A_A762_idle")
drum_reload = u.load_asset("/Game/Weapons/A762/Accessories05/Animations/base/A_A762_base_drum_reload")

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
    lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))


spawn_dir_light(-32.0, -135.0, 4.8, (1.00, 0.98, 0.94), True)
spawn_dir_light(-18.0,  -40.0, 3.6, (0.88, 0.94, 1.00), False)
spawn_dir_light(-22.0,   45.0, 4.0, (0.94, 0.97, 1.00), False)
spawn_dir_light(-20.0,  140.0, 3.6, (0.99, 0.96, 0.92), False)
spawn_dir_light(-70.0,  -90.0, 2.6, (0.98, 0.99, 1.00), False)
spawn_dir_light( 25.0,  -90.0, 1.8, (0.92, 0.94, 0.98), False)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 3.2)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl in (
    (u.Vector(0, 0, -60), u.Vector(16, 16, 0.04)),
    (u.Vector(0, -650, 180), u.Vector(16, 0.1, 12)),
    (u.Vector(0, 650, 180), u.Vector(16, 0.1, 12)),
    (u.Vector(-650, 0, 180), u.Vector(0.1, 16, 12)),
    (u.Vector(650, 0, 180), u.Vector(0.1, 16, 12)),
):
    bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
    bm = bd.static_mesh_component
    bm.set_static_mesh(cube_mesh)
    bm.set_world_scale3d(scl)
    bm.set_cast_shadow(False)
    if base_mat:
        bmid = bm.create_dynamic_material_instance(0, base_mat)
        if bmid:
            bmid.set_vector_parameter_value("Color", u.LinearColor(0.50, 0.53, 0.58, 1.0))

for p_loc, p_int, p_col in [
    (u.Vector(110, -20, 145), 120.0, (1.0, 0.98, 0.95)),
    (u.Vector(-100, -20, 145), 120.0, (0.93, 0.96, 1.0)),
]:
    pa = actor_sub.spawn_actor_from_class(u.PointLight, p_loc, u.Rotator(0, 0, 0))
    plc = pa.get_component_by_class(u.PointLightComponent)
    plc.set_mobility(u.ComponentMobility.MOVABLE)
    plc.set_editor_property("intensity", float(p_int))
    plc.set_editor_property("attenuation_radius", 500.0)
    plc.set_editor_property("source_radius", 40.0)
    plc.set_editor_property("source_length", 80.0)
    plc.set_editor_property("cast_shadows", False)
    plc.set_editor_property("light_color", u.Color(int(p_col[0] * 255), int(p_col[1] * 255), int(p_col[2] * 255), 255))

rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
skc = rifle_actor.skeletal_mesh_component
skc.set_skeletal_mesh_asset(sk_a762)
skc.set_forced_lod(1)
skc.set_bounds_scale(2.5)
try:
    skc.set_update_animation_in_editor(True)
    skc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
except Exception:
    pass
skc.override_animation_data(idle_anim, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
skc.set_position(0.0, False)

slot_names = [str(m.material_slot_name) for m in sk_a762.materials]
for i, sn in enumerate(slot_names):
    if "MI_Manny" in sn or "Magazine" in sn:
        skc.show_material_section(i, 0, False, 0)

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
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 12.65)
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.0)
cap.set_editor_property("post_process_settings", pps)

u.AutomationLibrary.finish_loading_before_screenshot()
cap.capture_scene()
u.AutomationLibrary.finish_loading_before_screenshot()

wpn_tm = skc.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
mag_tm = skc.get_socket_transform(u.Name("WPN_SOCKET_Magazine"), u.RelativeTransformSpace.RTS_WORLD)
# Relative transform of WPN_SOCKET_Magazine inside WPN_root (in cm, accounting for WPN_root scale=100 -> divide by 100!)
rel_tm = u.MathLibrary.make_relative_transform(mag_tm, wpn_tm)
specs["socket_transform"]["wpn_root_scale"] = [round(wpn_tm.scale3d.x, 4), round(wpn_tm.scale3d.y, 4), round(wpn_tm.scale3d.z, 4)]
specs["socket_transform"]["mag_scale"] = [round(mag_tm.scale3d.x, 4), round(mag_tm.scale3d.y, 4), round(mag_tm.scale3d.z, 4)]
specs["socket_transform"]["mag_in_wpn_root_t"] = [round(rel_tm.translation.x, 6), round(rel_tm.translation.y, 6), round(rel_tm.translation.z, 6)]
rq = rel_tm.rotation
specs["socket_transform"]["mag_in_wpn_root_q"] = [round(rq.x, 6), round(rq.y, 6), round(rq.z, 6), round(rq.w, 6)]
specs["socket_transform"]["mag_in_wpn_root_s"] = [round(rel_tm.scale3d.x, 6), round(rel_tm.scale3d.y, 6), round(rel_tm.scale3d.z, 6)]

# Also record exact world-to-WPN_root transform of each mesh's corners!
wpn_origin = wpn_tm.translation
wpn_rot = wpn_tm.rotation
ax_x, ax_y, ax_z = wpn_rot.get_axis_x(), wpn_rot.get_axis_y(), wpn_rot.get_axis_z()


def gun_pt(lx_cm, ly_cm, lz_cm):
    return u.Vector(
        wpn_origin.x + ax_x.x * lx_cm + ax_y.x * ly_cm + ax_z.x * lz_cm,
        wpn_origin.y + ax_x.y * lx_cm + ax_y.y * ly_cm + ax_z.y * lz_cm,
        wpn_origin.z + ax_x.z * lx_cm + ax_y.z * ly_cm + ax_z.z * lz_cm,
    )


def look_at(eye, tgt):
    dx, dy, dz = tgt.x - eye.x, tgt.y - eye.y, tgt.z - eye.z
    return u.Rotator(0.0, math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx)))


def snap(name, eye_local, tgt_local, fov=32.0):
    eye = gun_pt(*eye_local)
    tgt = gun_pt(*tgt_local)
    cap_actor.set_actor_location_and_rotation(eye, look_at(eye, tgt), False, True)
    cap.set_editor_property("fov_angle", float(fov))
    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    cap.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(RAW), f"{name}.png")
    u.log(f"BEFORE_MAG_SNAP: {name}")


# Mount & capture Before SM_A762_ext_mag
mag_actor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
mc = mag_actor.static_mesh_component
mc.set_mobility(u.ComponentMobility.MOVABLE)
mc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
mc.attach_to_component(skc, u.Name("WPN_SOCKET_Magazine"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_RELATIVE, False)
mc.set_relative_location(u.Vector(0, 0, 0), False, False)
mc.set_relative_rotation(u.Rotator(0, 0, 0), False, False)
mc.set_relative_scale3d(u.Vector(0.01, 0.01, 0.01))

mc.set_static_mesh(u.load_asset("/Game/Weapons/A762/Accessories05/Meshes/SM_A762_ext_mag"))
snap("01_before_extmag_right", (-56.0, 12.0, -7.5), (0.0, 12.5, -7.5), fov=36.0)
snap("02_before_extmag_34",    (-44.0, -24.0, -4.0), (0.0, 12.0, -7.0), fov=36.0)

mc.set_static_mesh(u.load_asset("/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum"))
snap("03_before_drum_right",   (-56.0, 11.0, -6.5), (0.0, 11.0, -6.5), fov=36.0)
snap("04_before_drum_front34", (-34.0, 44.0, -2.0), (0.0, 11.0, -6.5), fov=36.0)
snap("05_before_drum_rear34",  (-34.0, -26.0, -2.0), (0.0, 11.0, -6.5), fov=36.0)

(CONTRACTS_DIR / "a762_mags_exact_specs.json").write_text(json.dumps(specs, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("MAG_AUDIT_COMPLETE")
