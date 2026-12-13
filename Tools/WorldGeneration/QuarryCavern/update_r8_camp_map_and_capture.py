"""Update /Game/GameMaps/Design/L_QuarryCavern_Subject R8 Camp & capture 6 D3D12 AFTER-shots."""
import json
import math
from pathlib import Path
import unreal as u

MAP_PATH = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\MineCampUpgrade20261213")
RECEIPT_PATH = Path(r"D:\FPS3D\FPSGAME\Work\MineCampUpgrade20261213\r8_camp_update_receipt.json")

TARGET_SHRINE_X = 1695.0
TARGET_SHRINE_Y = 155.0
TARGET_PED_YAW = 22.0
TARGET_STATUE_YAW = 112.0   # 22 + 90 -> statue front (+Y local) faces 202 deg (WNW toward plaza & FrontStairs)
PED_SCALE = 1.02
STATUE_SCALE = 1.12

STATIC_CAMPFIRE_LABELS = {
    "CAV_R8_Camp_CampfireHearth",
    "CAV_R8_Camp_RoastSupports",
    "CAV_R8_Camp_RoastSpit",
    "CAV_R8_Camp_StewCauldron",
    "CAV_R8_FlameVol_CampfireHearth",
    "CAV_R8_FireFX_CampfireHearth",
    "CAV_R8_Light_CampfireHearth",
}


def rot_z_xy(x, y, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (x * c - y * s, x * s + y * c)


def sample_terrain_z_bvh(terrain_actor, x, y, fallback_z=185.8):
    """Exact height probe directly on SM_CAV_R8_CampTerrain via GeometryScript BVH (physics-free)."""
    try:
        sm = terrain_actor.static_mesh_component.static_mesh if terrain_actor else None
        if sm and hasattr(u, "GeometryScriptLibrary_StaticMeshFunctions"):
            dyn = u.DynamicMesh()
            opts = u.GeometryScriptCopyMeshFromAssetOptions()
            lod = u.GeometryScriptMeshReadLOD()
            u.GeometryScriptLibrary_StaticMeshFunctions.copy_mesh_from_static_mesh(sm, dyn, opts, lod)
            bvh = u.GeometryScriptLibrary_MeshSpatial.build_bvh_for_mesh(dyn)
            res = u.GeometryScriptLibrary_MeshSpatial.find_nearest_ray_intersection_with_mesh(
                dyn, bvh, u.Vector(x, y, 500.0), u.Vector(0.0, 0.0, -1.0)
            )
            hit = res[0] if isinstance(res, tuple) else res
            if hasattr(hit, "hit_position") and hit.hit_position.z > 50.0:
                return float(hit.hit_position.z), "geometry_script_bvh"
    except Exception as exc:
        print(f"[WARN] GeometryScript terrain sample fallback: {exc}", flush=True)
    return fallback_z, "plateau_interpolated"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    world = save_utils.load_map(MAP_PATH)
    if not world:
        raise RuntimeError(f"Failed loading {MAP_PATH}")

    for cvar in (
        "r.Nanite 1",
        "r.Shadow.Virtual.Enable 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    actors = actors_sub.get_all_level_actors()
    by_label = {a.get_actor_label(): a for a in actors}
    receipt = {"map": MAP_PATH, "changes": {}}

    # 1) Sample exact terrain Z at target shrine center + 4 corners
    terrain = by_label.get("CAV_R8_CampTerrain")
    sample_pts = [
        (TARGET_SHRINE_X, TARGET_SHRINE_Y),
        (TARGET_SHRINE_X - 95.0, TARGET_SHRINE_Y - 75.0),
        (TARGET_SHRINE_X + 95.0, TARGET_SHRINE_Y - 75.0),
        (TARGET_SHRINE_X - 95.0, TARGET_SHRINE_Y + 75.0),
        (TARGET_SHRINE_X + 95.0, TARGET_SHRINE_Y + 75.0),
    ]
    z_samples = []
    sample_mode = "unknown"
    for px, py in sample_pts:
        z, mode = sample_terrain_z_bvh(terrain, px, py, fallback_z=185.8)
        z_samples.append(z)
        sample_mode = mode
    ground_z_min = min(z_samples)
    ground_z_center = z_samples[0]
    receipt["changes"]["terrain_probe"] = {
        "mode": sample_mode,
        "center_z": round(ground_z_center, 2),
        "min_corner_z": round(ground_z_min, 2),
        "samples": [round(v, 2) for v in z_samples],
    }
    print(f"[TERRAIN] mode={sample_mode} center_z={ground_z_center:.2f} min_z={ground_z_min:.2f}", flush=True)

    # 2) Relocate Goddess Pedestal + Goddess Statue + 2 Shrine Lights
    ped = by_label.get("CAV_R8_Camp_GoddessPedestal")
    statue = by_label.get("CAV_R8_Camp_GoddessStatue_Diana")
    light_glow = by_label.get("CAV_R8_Light_GoddessSanctuaryGlow")
    light_rim = by_label.get("CAV_R8_Light_GoddessAlcoveRim")

    if not ped or not statue:
        raise RuntimeError("Missing CAV_R8_Camp_GoddessPedestal or CAV_R8_Camp_GoddessStatue_Diana")

    old_statue_loc = statue.get_actor_location()
    ped_sm = ped.static_mesh_component.static_mesh
    ped_box = ped_sm.get_bounding_box()
    lcx = 0.5 * (ped_box.min.x + ped_box.max.x)
    lcy = 0.5 * (ped_box.min.y + ped_box.max.y)
    ped_min_z = ped_box.min.z
    ped_max_z = ped_box.max.z

    rcx, rcy = rot_z_xy(lcx * PED_SCALE, lcy * PED_SCALE, TARGET_PED_YAW)
    # Embed pedestal base 2.5 cm below lowest footprint corner so zero edge hovers
    ped_actor_z = ground_z_min - ped_min_z * PED_SCALE - 2.5
    new_ped_loc = u.Vector(TARGET_SHRINE_X - rcx, TARGET_SHRINE_Y - rcy, ped_actor_z)
    ped.set_actor_location_and_rotation(new_ped_loc, u.Rotator(0.0, 0.0, TARGET_PED_YAW), False, True)
    ped.set_actor_scale3d(u.Vector(PED_SCALE, PED_SCALE, PED_SCALE))

    ped_top_z = ped_actor_z + ped_max_z * PED_SCALE
    statue_sm = statue.static_mesh_component.static_mesh
    st_box = statue_sm.get_bounding_box()
    st_cx = 0.5 * (st_box.min.x + st_box.max.x)
    st_cy = 0.5 * (st_box.min.y + st_box.max.y)
    srcx, srcy = rot_z_xy(st_cx * STATUE_SCALE, st_cy * STATUE_SCALE, TARGET_STATUE_YAW)
    new_statue_loc = u.Vector(
        TARGET_SHRINE_X - srcx,
        TARGET_SHRINE_Y - srcy,
        ped_top_z - st_box.min.z * STATUE_SCALE - 1.5,
    )
    statue.set_actor_location_and_rotation(new_statue_loc, u.Rotator(0.0, 0.0, TARGET_STATUE_YAW), False, True)
    statue.set_actor_scale3d(u.Vector(STATUE_SCALE, STATUE_SCALE, STATUE_SCALE))

    front_rad = math.radians(TARGET_PED_YAW + 180.0)
    fx, fy = math.cos(front_rad), math.sin(front_rad)
    if light_glow:
        light_glow.set_actor_location(
            u.Vector(TARGET_SHRINE_X + fx * 125.0, TARGET_SHRINE_Y + fy * 125.0, ped_top_z + 150.0), False, True
        )
    if light_rim:
        light_rim.set_actor_location(
            u.Vector(TARGET_SHRINE_X - fx * 135.0, TARGET_SHRINE_Y - fy * 135.0, ped_top_z + 195.0), False, True
        )

    ped_origin, ped_ext = ped.get_actor_bounds(False)
    receipt["changes"]["shrine_relocation"] = {
        "target_center_xy": [TARGET_SHRINE_X, TARGET_SHRINE_Y],
        "pedestal_loc": [round(new_ped_loc.x, 2), round(new_ped_loc.y, 2), round(new_ped_loc.z, 2)],
        "pedestal_bounds_min": [round(ped_origin.x - ped_ext.x, 1), round(ped_origin.y - ped_ext.y, 1), round(ped_origin.z - ped_ext.z, 1)],
        "pedestal_bounds_max": [round(ped_origin.x + ped_ext.x, 1), round(ped_origin.y + ped_ext.y, 1), round(ped_origin.z + ped_ext.z, 1)],
        "pedestal_yaw": TARGET_PED_YAW,
        "pedestal_top_z": round(ped_top_z, 2),
        "statue_loc": [round(new_statue_loc.x, 2), round(new_statue_loc.y, 2), round(new_statue_loc.z, 2)],
        "statue_yaw": TARGET_STATUE_YAW,
        "delta_xy": [round(TARGET_SHRINE_X - old_statue_loc.x, 2), round(TARGET_SHRINE_Y - old_statue_loc.y, 2)],
    }

    # 3) Remove any HISM dressing instances (mossy boulder / rubble) overlapping new pedestal footprint (r=165 cm)
    removed_hism = []
    hism_actor = by_label.get("CAV_R8_HISM_Dressing")
    if hism_actor:
        comps = hism_actor.get_components_by_class(u.InstancedStaticMeshComponent)
        for comp in comps:
            mesh_name = comp.static_mesh.get_name() if comp.static_mesh else "None"
            to_remove = []
            cnt = comp.get_instance_count()
            for idx in range(cnt):
                tf = comp.get_instance_transform(idx, world_space=True)
                loc = tf.translation
                if math.hypot(loc.x - TARGET_SHRINE_X, loc.y - TARGET_SHRINE_Y) <= 165.0 and loc.z < 360.0:
                    to_remove.append((idx, [round(loc.x, 1), round(loc.y, 1), round(loc.z, 1)]))
            for idx, llist in reversed(to_remove):
                comp.remove_instance(idx)
                removed_hism.append({"mesh": mesh_name, "index": idx, "loc": llist})
    receipt["changes"]["removed_hism_in_pedestal_footprint"] = removed_hism
    print(f"[HISM] removed {len(removed_hism)} overlapping dressing instances", flush=True)

    # 4) Upgrade CAV_R8_ReturnPortal_Entry to Purple Vortex Portal + nudge CAV_R8_PlayerStart
    portal = by_label.get("CAV_R8_ReturnPortal_Entry")
    if not portal:
        raise RuntimeError("Missing CAV_R8_ReturnPortal_Entry")
    portal.set_use_purple_vortex_visual(True)
    receipt["changes"]["entry_portal"] = {
        "label": portal.get_actor_label(),
        "loc": [round(portal.get_actor_location().x, 1), round(portal.get_actor_location().y, 1), round(portal.get_actor_location().z, 1)],
        "purple_vortex_enabled": True,
    }

    pstart = by_label.get("CAV_R8_PlayerStart")
    if pstart:
        new_ps_loc = u.Vector(-910.0, 115.0, 174.4)
        pstart.set_actor_location(new_ps_loc, False, True)
        dist_portal = math.hypot(new_ps_loc.x - (-1145.0), new_ps_loc.y - 100.0)
        receipt["changes"]["player_start"] = {
            "loc": [-910.0, 115.0, 174.4],
            "dist_to_portal_cm": round(dist_portal, 1),
        }

    # 5) Tag the 7 static campfire props cleanly for shipping-safe runtime swap
    tagged_campfire = []
    tag_name = u.Name("QuarryCavern.CampStaticCampfire")
    for lbl in sorted(STATIC_CAMPFIRE_LABELS):
        act = by_label.get(lbl)
        if act:
            tags = list(act.tags)
            if tag_name not in tags:
                tags.append(tag_name)
                act.tags = tags
            tagged_campfire.append(lbl)
    receipt["changes"]["tagged_static_campfire_props"] = tagged_campfire

    # 6) Save updated map cleanly
    saved = save_utils.save_map(world, MAP_PATH)
    receipt["saved"] = bool(saved)
    print(f"[SAVE] {MAP_PATH} saved={saved}", flush=True)
    if not saved:
        raise RuntimeError(f"Failed to save {MAP_PATH}")

    # 7) Capture 6 real-GPU D3D12 AFTER-shots using exact BEFORE camera rig
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_act = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(1580.0, 40.0, 900.0), u.Rotator(), transient=True)
    cap_act.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_act.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("post_process_blend_weight", 1.0)
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)
    try:
        cap.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", True),
            u.EngineShowFlagsSetting("Translucency", True),
        ])
    except Exception:
        pass
    pp = cap.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.55),
        ("override_film_slope", True), ("film_slope", 0.88),
        ("override_film_toe", True), ("film_toe", 0.56),
        ("override_film_shoulder", True), ("film_shoulder", 0.28),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

    def snap(fname: str, eye_xyz, tgt_xyz, fov: float = 82.0, warmup: int = 20):
        eye = u.Vector(*eye_xyz)
        tgt = u.Vector(*tgt_xyz)
        cap.fov_angle = fov
        cap_act.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, tgt), False, True)
        if warmup > 0:
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, warmup)
        ok = bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 18))
        if not ok:
            raise RuntimeError(f"render_commandlet_camera failed for {fname}")
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        print(f"[SHOT] {fname}", flush=True)

    shots = [
        ("01_After_R8Camp_HighOverview.png", (1120.0, 40.0, 820.0), (1780.0, -40.0, 190.0), 92.0, 30),
        ("02_After_R8Camp_FromFrontStairs.png", (1090.0, -35.0, 345.0), (1780.0, -90.0, 240.0), 84.0, 18),
        ("03_After_R8Camp_ExpeditionCorridor.png", (1420.0, -10.0, 345.0), (2250.0, -300.0, 190.0), 82.0, 18),
        ("04_After_R8Shrine_CloseupGrounding.png", (1340.0, 20.0, 300.0), (TARGET_SHRINE_X, TARGET_SHRINE_Y, 265.0), 68.0, 18),
        ("05_After_R8Entry_PurpleVortexPortal.png", (-780.0, 110.0, 265.0), (-1145.0, 100.0, 235.0), 78.0, 18),
        ("06_After_R8Camp_WorkbenchAndCampfire.png", (1160.0, 120.0, 420.0), (1620.0, -150.0, 230.0), 86.0, 18),
    ]
    for fname, eye, tgt, fov, warm in shots:
        snap(fname, eye, tgt, fov=fov, warmup=warm)

    actors_sub.destroy_actor(cap_act)
    receipt["after_shots"] = [str(OUT_DIR / s[0]) for s in shots]
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"AFTER_UPDATE_AND_SHOTS_OK | saved={saved} | removed_hism={len(removed_hism)}", flush=True)


if __name__ == "__main__":
    main()
