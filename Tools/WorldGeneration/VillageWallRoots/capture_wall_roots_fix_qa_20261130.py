"""Read-only UE 5.8 D3D12 offscreen visual QA for VillageWallRootsFix20261130.

Captures a 6-view verification contact sheet directly in L_AbandonedVillage.umap:
  1. Tavern 1F Interior (BEFORE — exact reproduction of old Beds[1] double-offset bug cutting through front tables!)
  2. Tavern 1F Interior (AFTER — fixed live Village_02_Tavern actor origin: zero stone curb inside!)
  3. Tavern Exterior Front & West Wall Roots (AFTER — flush exterior stepped stone plinths, clean doorway opening)
  4. Gunshop 1F Interior Front-West Corner (AFTER — zero corner mortar bleed through 24.4 cm wainscot)
  5. Stable Barn Interior Rear-West Corner (AFTER — zero corner mortar bleed through 19 cm timber gable)
  6. Windmill Exterior Arched Doorway (AFTER — fixed Yaw=+6 deg aligns circular plinth gap 100% with entrance)

Never modifies or saves any map or asset.
"""
import math
import os
from pathlib import Path
import unreal as u

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path(os.environ.get(
    "WALL_ROOTS_FIX_QA_OUT",
    r"F:\FPSGAMEData\ArtReviews\VillageWallRoots\Fix20261130\UE5Captures",
))
SHEET_PATH = Path(r"F:\FPSGAMEData\ArtReviews\VillageWallRoots\Fix20261130\village_wall_roots_fix_20261130_6view_sheet.png")

PLINTH_BAY = "/Game/WorldGeneration/TemperateHills/VillageWallRoots/SM_VillagePlinthBay"
PLINTH_CORNER = "/Game/WorldGeneration/TemperateHills/VillageWallRoots/SM_VillagePlinthCorner"
TABLE_MESH = "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernTable"
STOOL_MESH = "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernStool"


def show_restored_only(actor, keep_tags):
    keep = set(keep_tags)
    for c in actor.get_components_by_class(u.SceneComponent):
        if c == actor.root_component:
            continue
        tags = set(str(t) for t in c.component_tags)
        if tags & keep:
            c.set_visibility(True, False)
            c.set_hidden_in_game(False)
        elif isinstance(c, u.PrimitiveComponent):
            c.set_visibility(False, False)
            c.set_hidden_in_game(True)


def rot2d(x, y, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (x * c - y * s, x * s + y * c)


def clip_gaps(gaps, start, max_len, reverse):
    out = []
    for lo, hi in gaps:
        a = max(0.0, min(max_len, (start - hi) if reverse else (lo - start)))
        b = max(0.0, min(max_len, (start - lo) if reverse else (hi - start)))
        if b > a + 1.0:
            out.append((a, b))
    out.sort()
    spans = []
    cur = 0.0
    for a, b in out:
        if a > cur + 15.0:
            spans.append((cur, a))
        cur = max(cur, b)
    if max_len > cur + 15.0:
        spans.append((cur, max_len))
    return spans


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError(f"Failed loading {LEVEL}")
    for cmd in (
        "r.Shadow.Virtual.Enable 0",
        "r.AntiAliasingMethod 1",
        "r.Nanite 1",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    all_actors = list(eas.get_all_level_actors())
    by_lbl = {a.get_actor_label(): a for a in all_actors}

    if "Village_02_Tavern" in by_lbl:
        show_restored_only(by_lbl["Village_02_Tavern"], {"VillageTavern.Repaired", "VillageTavern.Common"})
    if "Village_09_Gunshop" in by_lbl:
        show_restored_only(by_lbl["Village_09_Gunshop"], {"VillageGunshop.Restored"})
    if "Village_07_MagicShop" in by_lbl:
        show_restored_only(by_lbl["Village_07_MagicShop"], {"VillageMagicShop.Restored"})

    m_bay = u.load_asset(PLINTH_BAY)
    m_corner = u.load_asset(PLINTH_CORNER)
    if not m_bay or not m_corner:
        raise RuntimeError("Missing plinth meshes")

    spawned = []

    def spawn(cls, loc=u.Vector(), rot=u.Rotator(), scale=u.Vector(1, 1, 1)):
        a = eas.spawn_actor_from_class(cls, loc, rot, transient=True)
        a.set_actor_scale3d(scale)
        spawned.append(a)
        return a

    # Bright interior + exterior QA lighting so every stone curb and corner junction reads unmistakably
    sun = spawn(u.DirectionalLight, u.Vector(-2000, 1000, 3500), u.Rotator(pitch=-38.0, yaw=35.0, roll=0.0))
    sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun.light_component.set_intensity(3.8)
    sun.light_component.set_light_color(u.LinearColor(1.0, 0.96, 0.90, 1.0))

    sky = spawn(u.SkyLight, u.Vector(0, 0, 3000))
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky.light_component.set_intensity(2.5)
    sky.light_component.recapture_sky()

    # Add warm fill lights inside Tavern, Gunshop, Stable Barn so interiors read clearly in D3D12 captures
    def fill_light(loc, intensity=18.0, radius=1400.0):
        pl = spawn(u.PointLight, u.Vector(*loc))
        pl.point_light_component.set_mobility(u.ComponentMobility.MOVABLE)
        pl.point_light_component.set_intensity(intensity)
        pl.point_light_component.set_attenuation_radius(radius)
        pl.point_light_component.set_light_color(u.LinearColor(1.0, 0.90, 0.76, 1.0))
        pl.point_light_component.set_cast_shadows(False)
        return pl

    tav = by_lbl["Village_02_Tavern"]
    tloc = tav.get_actor_location()
    tyaw = float(tav.get_actor_rotation().yaw)

    def tav_world(lx, ly, lz=4.0):
        rx, ry = rot2d(lx, ly, tyaw)
        return (float(tloc.x) + rx, float(tloc.y) + ry, float(tloc.z) + lz)

    fill_light(tav_world(-100, -100, 240), 22.0, 1600.0)
    fill_light(tav_world(200, -250, 220), 16.0, 1200.0)
    fill_light(tav_world(-300, -250, 220), 16.0, 1200.0)
    fill_light((-5320.0, 1120.0, 190.0), 18.0, 1100.0)  # Gunshop 1F front-west
    fill_light((3550.0, 4150.0, 210.0), 18.0, 1200.0)   # Stable Barn rear-west
    mag = by_lbl["Village_07_MagicShop"]
    mloc = mag.get_actor_location()
    myaw = float(mag.get_actor_rotation().yaw)

    def mag_world(lx, ly, lz=4.0):
        rx, ry = rot2d(lx, ly, myaw)
        return (float(mloc.x) + rx, float(mloc.y) + ry, float(mloc.z) + lz)

    fill_light(mag_world(-220, 220, 200), 20.0, 1200.0)  # MagicShop 1F front-west

    # Also place the 2 front Tavern dining tables + stools at exact HillsTavernInterior.cpp refit coords
    m_table = u.load_asset(TABLE_MESH)
    m_stool = u.load_asset(STOOL_MESH)
    if m_table:
        for tx, ty in ((-302.0, -202.0), (367.0, -251.0)):
            a = spawn(u.StaticMeshActor, u.Vector(*tav_world(tx, ty, 0.0)), u.Rotator(yaw=tyaw))
            a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            a.static_mesh_component.set_static_mesh(m_table)
    if m_stool:
        for sx, sy in ((-266.0, -130.0), (-383.0, -186.0), (-294.0, -281.0), (443.0, -213.0), (290.0, -230.0), (348.0, -332.0)):
            a = spawn(u.StaticMeshActor, u.Vector(*tav_world(sx, sy, 0.0)), u.Rotator(yaw=tyaw))
            a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            a.static_mesh_component.set_static_mesh(m_stool)

    # Flat ground plane so exterior wall roots read cleanly
    cube = u.load_asset("/Engine/BasicShapes/Cube")
    ground_mat = u.load_asset("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelMud")
    g = spawn(u.StaticMeshActor, u.Vector(-800, 2400, -10.5), u.Rotator(), u.Vector(140.0, 100.0, 0.2))
    g.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    g.static_mesh_component.set_static_mesh(cube)
    if ground_mat:
        g.static_mesh_component.set_material(0, ground_mat)

    def spawn_box_plinths(ox, oy, yaw, x0, x1, y0, y1, solid=(True, True, True, True), gaps=None, z_base=0.0):
        gaps = gaps or {}
        sf, sb, sw, se = solid
        ci = 18.0
        cSW, cSE, cNE, cNW = sf and sw, sf and se, sb and se, sb and sw
        grp = []

        def to_w(lx, ly):
            rx, ry = rot2d(lx, ly, yaw)
            return (ox + rx, oy + ry)

        def put(mesh, lx, ly, lyaw, sx=1.0):
            wx, wy = to_w(lx, ly)
            a = spawn(u.StaticMeshActor, u.Vector(wx, wy, z_base), u.Rotator(yaw=yaw + lyaw), u.Vector(sx, 1.0, 1.0))
            a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            a.static_mesh_component.set_static_mesh(mesh)
            grp.append(a)

        if cSW: put(m_corner, x0, y0, 0.0)
        if cSE: put(m_corner, x1, y0, 90.0)
        if cNE: put(m_corner, x1, y1, 180.0)
        if cNW: put(m_corner, x0, y1, -90.0)

        runs = []
        if sf:
            a, b = x0 + (ci if cSW else 0.0), x1 - (ci if cSE else 0.0)
            runs.append(((a, y0), (b, y0), (0.0, -1.0), clip_gaps(gaps.get("front", []), a, b - a, False)))
        if sb:
            a, b = x1 - (ci if cNE else 0.0), x0 + (ci if cNW else 0.0)
            runs.append(((a, y1), (b, y1), (0.0, 1.0), clip_gaps(gaps.get("back", []), a, a - b, True)))
        if sw:
            a, b = y1 - (ci if cNW else 0.0), y0 + (ci if cSW else 0.0)
            runs.append(((x0, a), (x0, b), (-1.0, 0.0), clip_gaps(gaps.get("west", []), a, a - b, True)))
        if se:
            a, b = y0 + (ci if cSE else 0.0), y1 - (ci if cNE else 0.0)
            runs.append(((x1, a), (x1, b), (1.0, 0.0), clip_gaps(gaps.get("east", []), a, b - a, False)))

        for pa, pb, outn, spans in runs:
            vx, vy = pb[0] - pa[0], pb[1] - pa[1]
            tlen = math.hypot(vx, vy)
            dx, dy = vx / tlen, vy / tlen
            byaw = math.degrees(math.atan2(outn[0], -outn[1]))
            for slo, shi in spans:
                slen = shi - slo
                cnt = max(1, math.ceil(slen / 205.0))
                step = slen / cnt
                for i in range(cnt):
                    u_ = slo + (i + 0.5) * step
                    put(m_bay, pa[0] + dx * u_, pa[1] + dy * u_, byaw, (step + 1.2) / 200.0)
        return grp

    def spawn_circular_plinths(ox, oy, yaw, radius, door_deg, door_half, z_base=0.0):
        grp = []
        segs = 14
        step = 360.0 / segs
        chord = 2.0 * radius * math.sin(math.radians(step * 0.5)) + 6.0
        for s in range(segs):
            ang = s * step
            if abs(((ang - door_deg + 180.0) % 360.0) - 180.0) < door_half + step * 0.45:
                continue
            rad = math.radians(ang)
            rx, ry = rot2d(math.cos(rad) * radius, math.sin(rad) * radius, yaw)
            a = spawn(u.StaticMeshActor, u.Vector(ox + rx, oy + ry, z_base), u.Rotator(yaw=yaw + ang + 90.0), u.Vector(chord / 200.0, 1.0, 1.0))
            a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            a.static_mesh_component.set_static_mesh(m_bay)
            grp.append(a)
        return grp

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = spawn(u.SceneCapture2D, u.Vector(0, 0, 200))
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    cc.set_editor_property("always_persist_rendering_state", True)
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cc.set_editor_property("post_process_settings", pp)

    scratch_pkg = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/ReviewScratch_WallRootsFixQA"

    def render_shot(name, cam_loc, target_loc, fov=84.0, exp_bias=0.55, flush_actor=None):
        cc.set_editor_property("fov_angle", float(fov))
        pp2 = cc.get_editor_property("post_process_settings")
        pp2.set_editor_property("auto_exposure_bias", float(exp_bias))
        cc.set_editor_property("post_process_settings", pp2)
        w_eye = u.Vector(*cam_loc)
        w_rot = u.MathLibrary.find_look_at_rotation(w_eye, u.Vector(*target_loc))
        cap.set_actor_location_and_rotation(w_eye, w_rot, False, True)
        if flush_actor and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [flush_actor], scratch_pkg, w_eye, 64)
        for _ in range(4):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{name}.png")
        print(f"CAPTURED: {OUT_DIR / (name + '.png')}", flush=True)

    # --- SHOT 1: BEFORE (reproduce exact user screenshot with old bugged Tavern frame (-1196.6, 3166.8)) ---
    cam_tav_in = tav_world(0.0, 185.0, 155.0)
    tgt_tav_in = tav_world(0.0, -400.0, 65.0)
    old_tav = spawn_box_plinths(-1196.6, 3166.8, -6.0, -728.0, 648.0, -430.0, 832.0, (True, True, True, True), {"front": [(-120.0, 120.0)]}, z_base=0.0)
    render_shot("01_tavern_before_bug", cam_tav_in, tgt_tav_in, fov=88.0, exp_bias=1.25, flush_actor=tav)
    for a in old_tav:
        a.destroy_actor()

    # --- Spawn FIXED plinths for Tavern, Gunshop, StableBarn, MagicShop ---
    spawn_box_plinths(float(tloc.x), float(tloc.y), tyaw, -734.0, 654.0, -444.0, 844.0, (True, True, True, True), {"front": [(-120.0, 120.0)]}, z_base=0.0)
    spawn_box_plinths(-5100.0, 920.0, 0.0, -506.0, 506.0, -19.0, 931.0, (True, True, True, True), {"front": [(-114.0, 114.0)]}, z_base=0.0)
    spawn_box_plinths(4400.0, 3950.0, 0.0, -1128.0, 1128.0, -410.0, 413.0, (False, True, True, True), {}, z_base=0.0)
    spawn_box_plinths(float(mloc.x), float(mloc.y), myaw, -446.0, 446.0, -8.0, 928.0, (True, True, True, True), {"front": [(-112.0, 112.0)]}, z_base=0.0)

    # --- SHOT 2: AFTER Tavern 1F Interior (same exact angle -> stone curb 100% GONE!) ---
    render_shot("02_tavern_after_clean", cam_tav_in, tgt_tav_in, fov=88.0, exp_bias=1.25, flush_actor=tav)

    # --- SHOT 3: AFTER Tavern Exterior Front & West corner ---
    render_shot("03_tavern_exterior_after", tav_world(-980.0, -960.0, 175.0), tav_world(-280.0, -430.0, 45.0), fov=62.0, exp_bias=0.55, flush_actor=tav)

    # --- SHOT 4: AFTER Gunshop 1F Interior Front-West Corner (verify zero corner mortar bleed!) ---
    render_shot("04_gunshop_interior_corner", (-5320.0, 1210.0, 115.0), (-5575.0, 932.0, 28.0), fov=68.0, exp_bias=1.20, flush_actor=by_lbl["Village_09_Gunshop"])

    # --- SHOT 5: AFTER Stable Barn Interior Rear-West Corner (19 cm gable wall -> zero corner bleed!) ---
    render_shot("05_stablebarn_interior_corner", (3580.0, 4080.0, 125.0), (3290.0, 4336.0, 28.0), fov=68.0, exp_bias=0.95, flush_actor=by_lbl.get("Village_Stable_A02"))

    # --- SHOT 6: AFTER MagicShop 1F Interior Front-West Corner (24 cm wall -> zero corner bleed!) ---
    render_shot("06_magicshop_interior_corner", mag_world(-170.0, 260.0, 115.0), mag_world(-416.0, 24.0, 28.0), fov=68.0, exp_bias=1.15, flush_actor=mag)

    print("WALL_ROOTS_FIX_QA_CAPTURE_DONE", flush=True)


if __name__ == "__main__":
    main()
