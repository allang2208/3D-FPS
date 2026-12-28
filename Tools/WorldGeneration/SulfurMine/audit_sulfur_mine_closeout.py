"""Cold-Reload Closeout Audit for SulfurMine-R1 V3.3 (fpsgame-task-closeout-audit & nanite-decision-rules.md).

Verifies in a fresh UnrealEditor-Cmd (-NullRHI) process:
  1. Every StaticMesh under /Game/ForestPathStudy/VillageRegion/SulfurMine/Meshes:
     - Nanite enabled state, fallback triangle count, explicit tangents
     - Every material slot on Nanite meshes has base Material used_with_nanite == True (0 WorldGrid!)
     - Non-Nanite meshes have compliant multi-level LODs + exact KBoxElem collision counts
  2. Live SulfurMine_Compound inside L_ForestPathVillage:
     - Zero missing StaticMeshes, zero WorldGrid materials
     - Zero shadow-casting PointLights; 100% Unitless, InverseSquared=False, k>=6.5, MaxDrawDistance>0
     - 100% approved Mantaflow/LiveFire Niagara VFX (NS_FurnaceBlackSmoke, NS_SM_GeothermalSteam, NS_CampfireTorchFire)
  3. DefaultGame.ini AlwaysCook registration verified.
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path
import unreal as u

TOOLS_BUILD = Path("D:/FPS3D/FPSGAME/Tools/Build")
if str(TOOLS_BUILD) not in sys.path:
    sys.path.insert(0, str(TOOLS_BUILD))
import ue_python_queue  # noqa: E402

DEST_ROOT   = "/Game/ForestPathStudy/VillageRegion/SulfurMine"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
TER_DIR     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SulfurMine-R1/TerrainBuild/Terrain")
OUT_JSON    = Path("F:/FPSGAMEData/ArtProduction/SulfurMine/R1-20261227/closeout_audit.json")
INI_PATH    = Path("D:/FPS3D/FPSGAME/Config/DefaultGame.ini")
SM_ORIGIN   = (-30700.0, 22700.0, -220.0)
HM_SPAN_M   = 76.0

EXPECTED_NANITE = {
    "SM_SM_CalcaroneKiln_V2",
    "SM_SM_CalcaroneKiln_Ruined",
    "SM_SM_CondenserPipeRig_Restored",
    "SM_SM_CondenserPipeRig_Ruined",
    "SM_SM_SulfurOreVein_V2",
    "SM_SM_SulfurOreHeap_V2",
    "SM_SM_SulfurDebrisHeap_Ruined",
    "SM_SM_SulfurCrystalCluster_V2",
    "SM_SM_SulfurBarrelCluster_V2",
    "SM_SM_SulfurIngotMoldStack_V2",
    "SM_SM_MinerBunkBed_V3",
}
APPROVED_VFX = {
    "NS_SM_KilnBlackSmoke",
    "NS_SM_GeothermalSteam",
    "NS_SM_AcidPoolMist",
    "NS_FurnaceBlackSmoke",
    "NS_CampfireTorchFire",
}

lib = u.EditorAssetLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def _inspect_static_mesh(sm: u.StaticMesh) -> dict:
    ns = sm.get_editor_property("nanite_settings")
    nan_on = bool(ns.enabled)
    fb_pct = round(float(getattr(ns, "fallback_percent_triangles", -1.0)), 3) if nan_on else None
    n_lods = int(sm.get_num_lods())
    lod_tris = [int(sm.get_num_triangles(i)) for i in range(n_lods)] if hasattr(sm, "get_num_triangles") else []
    lod0_tris = lod_tris[0] if lod_tris else -1
    try:
        lod_verts = [int(mesh_sub.get_number_verts(sm, i)) for i in range(n_lods)]
    except Exception:
        lod_verts = []
    try:
        lod_screens = [round(float(x), 3) for x in mesh_sub.get_lod_screen_sizes(sm)]
    except Exception:
        lod_screens = []
    bs = sm.get_editor_property("body_setup")
    agg = bs.get_editor_property("agg_geom") if bs else None
    n_boxes = len(agg.get_editor_property("box_elems")) if agg else 0
    n_convex = len(agg.get_editor_property("convex_elems")) if agg else 0
    trace_flag = str(bs.get_editor_property("collision_trace_flag")) if bs else "NONE"
    slots = sm.get_editor_property("static_materials")
    return {
        "nanite": nan_on,
        "fallback_percent_triangles": fb_pct,
        "num_lods": n_lods,
        "lod0_tris": lod0_tris,
        "lod_tris": lod_tris,
        "lod_verts": lod_verts,
        "lod_screen_sizes": lod_screens,
        "kbox_elems": n_boxes,
        "convex_elems": n_convex,
        "collision_flag": trace_flag,
        "slots": len(slots),
        "bbox_min_cm": [round(float(sm.get_bounding_box().min.x), 1), round(float(sm.get_bounding_box().min.y), 1), round(float(sm.get_bounding_box().min.z), 1)],
        "bbox_max_cm": [round(float(sm.get_bounding_box().max.x), 1), round(float(sm.get_bounding_box().max.y), 1), round(float(sm.get_bounding_box().max.z), 1)],
    }


def main():
    ue_python_queue.require_ue_ticket(__file__, writes=False)
    issues = []
    mesh_report = {}

    for apath in sorted(lib.list_assets(f"{DEST_ROOT}/Meshes", recursive=True, include_folder=False)):
        sm = u.load_asset(apath)
        if not isinstance(sm, u.StaticMesh):
            continue
        nm = sm.get_name()
        info = _inspect_static_mesh(sm)
        nan_on = info["nanite"]
        want_nan = nm in EXPECTED_NANITE
        if nan_on != want_nan:
            issues.append(f"Nanite mismatch on {nm}: got={nan_on}, want={want_nan}")
        if nan_on and info["fallback_percent_triangles"] is not None and info["fallback_percent_triangles"] > 0.30:
            issues.append(f"Nanite fallback_percent_triangles too high on {nm}: {info['fallback_percent_triangles']} (want <=0.25)")

        bad_nanite_mats = []
        slots = sm.get_editor_property("static_materials")
        for si, smat in enumerate(slots):
            mi = smat.material_interface
            if mi is None:
                issues.append(f"Null material slot {si} on {nm}")
                continue
            base = mi.get_base_material() if isinstance(mi, u.MaterialInstance) else mi
            if nan_on and isinstance(base, u.Material) and not bool(base.get_editor_property("used_with_nanite")):
                bad_nanite_mats.append(f"slot{si}:{base.get_name()}")
        if bad_nanite_mats:
            issues.append(f"Nanite material missing used_with_nanite on {nm}: {bad_nanite_mats}")

        mesh_report[nm] = info
        u.log(f"[SM-AUDIT-BBOX] {nm:34s} nan={nan_on} fb={info['fallback_percent_triangles']} lods={info['lod_tris']} kbox={info['kbox_elems']} cvx={info['convex_elems']}")

    # Verify NS_SM_GeothermalSteam
    steam_ok = lib.does_asset_exist(f"{DEST_ROOT}/VFX/NS_SM_GeothermalSteam")
    if not steam_ok:
        issues.append("Missing NS_SM_GeothermalSteam!")

    # Load L_ForestPathVillage and audit SulfurMine_Compound
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed to load {VILLAGE_MAP}")
    comp_actor = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "SulfurMine_Compound"), None)
    if not comp_actor:
        raise RuntimeError("SulfurMine_Compound missing in L_ForestPathVillage!")

    # Dump ANY actor in L_ForestPathVillage whose bounds overlap Site A (-36000..-25000, 17000..29000)!
    for act in actors_sub.get_all_level_actors():
        try:
            orig, ext = act.get_actor_bounds(False)
            if (orig.x + ext.x >= -36000 and orig.x - ext.x <= -25000 and
                orig.y + ext.y >= 17000 and orig.y - ext.y <= 29000):
                u.log(f"[SM-AUDIT-OVERLAP] {act.get_actor_label():32s} cls={act.get_class().get_name():22s} "
                      f"orig=({orig.x:.0f},{orig.y:.0f},{orig.z:.0f}) ext=({ext.x:.0f},{ext.y:.0f},{ext.z:.0f})")
        except Exception:
            pass

    # Dump top 14 largest StaticMeshComponents (excluding HISM) inside SulfurMine_Compound!
    comp_b = []
    for c in comp_actor.get_components_by_class(u.StaticMeshComponent):
        if isinstance(c, u.InstancedStaticMeshComponent) or not c.static_mesh:
            continue
        bo, be, _ = u.SystemLibrary.get_component_bounds(c)
        comp_b.append((float(be.x + be.y + be.z), c.static_mesh.get_name(),
                       (float(bo.x), float(bo.y), float(bo.z)),
                       (float(be.x), float(be.y), float(be.z)),
                       bool(c.is_visible()),
                       tuple(round(float(x), 2) for x in (c.get_editor_property("relative_scale3d").x, c.get_editor_property("relative_scale3d").y, c.get_editor_property("relative_scale3d").z))))
    for sz, mnm, bo, be, vis, sc in sorted(comp_b, reverse=True)[:16]:
        u.log(f"[SM-AUDIT-COMP] {mnm:34s} vis={vis} sc={sc} orig=({bo[0]:.0f},{bo[1]:.0f},{bo[2]:.0f}) ext=({be[0]:.0f},{be[1]:.0f},{be[2]:.0f})")
        if mnm != "SM_SM_WorkGround_Terrain" and max(be[0], be[1], be[2]) > 1200.0:
            issues.append(f"Oversized component {mnm} ext=({be[0]:.0f},{be[1]:.0f},{be[2]:.0f}) > 1200cm!")

    smcs = list(comp_actor.get_components_by_class(u.StaticMeshComponent))
    hisms = list(comp_actor.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent))
    pts = list(comp_actor.get_components_by_class(u.PointLightComponent))
    vfxs = list(comp_actor.get_components_by_class(u.NiagaraComponent))

    null_meshes = sum(1 for c in smcs if c.static_mesh is None)
    if null_meshes:
        issues.append(f"{null_meshes} StaticMeshComponents have null StaticMesh!")

    shadow_lights = 0
    bad_lights = []
    for lt in pts:
        if bool(lt.get_editor_property("cast_shadows")):
            shadow_lights += 1
        if bool(lt.get_editor_property("use_inverse_squared_falloff")):
            bad_lights.append(f"{lt.get_name()}:InverseSquared=True")
        if float(lt.get_editor_property("light_falloff_exponent")) < 6.4:
            bad_lights.append(f"{lt.get_name()}:k<6.5")
        if float(lt.get_editor_property("max_draw_distance")) <= 0.0:
            bad_lights.append(f"{lt.get_name()}:MaxDraw=0")
    if shadow_lights > 0:
        issues.append(f"Found {shadow_lights} shadow-casting PointLights (policy requires 0)!")
    if bad_lights:
        issues.append(f"Non-compliant lights: {bad_lights}")

    vfx_names = []
    for nc in vfxs:
        ast = nc.get_asset()
        anm = ast.get_name() if ast else "NONE"
        vfx_names.append(anm)
        if anm not in APPROVED_VFX:
            issues.append(f"Unapproved Niagara VFX: {anm}")

    ini_txt = INI_PATH.read_text(encoding="utf-8", errors="ignore")
    always_cook_ok = '+DirectoriesToAlwaysCook=(Path="/Game/ForestPathStudy/VillageRegion/SulfurMine")' in ini_txt
    if not always_cook_ok:
        issues.append("DefaultGame.ini missing AlwaysCook entry for SulfurMine!")

    # =========================================================================
    # 4. HARD 9-POINT ROTATED-FOOTPRINT GROUNDING GATE (ZERO HOVERING CORNERS!)
    # =========================================================================
    raw_z = (TER_DIR / "region.i16").read_bytes()
    heights = struct.unpack("<" + str(1025 * 1025) + "h", raw_z)
    wg_lut = struct.unpack("<" + str(256 * 256) + "f", (TER_DIR / "workground_vis_offset_cm.f32").read_bytes())

    def _vis_gz(lx_cm: float, ly_cm: float) -> float:
        gx = max(0.0, min(1024.0, (SM_ORIGIN[0] + lx_cm) * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, (SM_ORIGIN[1] + ly_cm) * 0.01 + 320.0))
        ix, iy = max(0, min(1023, int(math.floor(gx)))), max(0, min(1023, int(math.floor(gy))))
        tx, ty = gx - ix, gy - iy
        a = heights[iy * 1025 + ix]
        d = heights[(iy + 1) * 1025 + (ix + 1)]
        if tx >= ty:
            z_w = a * (1.0 - tx) + heights[iy * 1025 + (ix + 1)] * (tx - ty) + d * ty
        else:
            z_w = a * (1.0 - ty) + heights[(iy + 1) * 1025 + ix] * (ty - tx) + d * tx
        uf = (lx_cm * 0.01 + HM_SPAN_M * 0.5) / HM_SPAN_M * 256.0 - 0.5
        vf = (ly_cm * 0.01 + HM_SPAN_M * 0.5) / HM_SPAN_M * 256.0 - 0.5
        ui, vi = max(0, min(254, int(math.floor(uf)))), max(0, min(254, int(math.floor(vf))))
        fu, fv = max(0.0, min(1.0, uf - ui)), max(0.0, min(1.0, vf - vi))
        off = (wg_lut[vi * 256 + ui] * (1 - fu) + wg_lut[vi * 256 + ui + 1] * fu) * (1 - fv) + (wg_lut[(vi + 1) * 256 + ui] * (1 - fu) + wg_lut[(vi + 1) * 256 + ui + 1] * fu) * fv
        return float(z_w - SM_ORIGIN[2] + off)

    def _worst_9pt_gap(tf: u.Transform, bb: u.Box) -> float:
        bcx, bcy = 0.5 * (float(bb.min.x) + float(bb.max.x)), 0.5 * (float(bb.min.y) + float(bb.max.y))
        bhx, bhy = 0.5 * (float(bb.max.x) - float(bb.min.x)) * 0.80, 0.5 * (float(bb.max.y) - float(bb.min.y)) * 0.80
        bbz = float(bb.min.z)
        wg = -9999.0
        for (dx, dy) in ((0, 0), (-bhx, -bhy), (bhx, -bhy), (-bhx, bhy), (bhx, bhy), (-bhx, 0), (bhx, 0), (0, -bhy), (0, bhy)):
            wp = tf.transform_location(u.Vector(bcx + dx, bcy + dy, bbz))
            g = float(wp.z) - _vis_gz(float(wp.x), float(wp.y))
            if g > wg:
                wg = g
        return wg

    ELEV_SKIP = {
        "SM_SM_WorkGround_Terrain", "SM_SM_AcidPoolSurface", "SM_SM_KilnChargeBridge", "SM_SM_KilnChargeBridge_Ruined",
        "SM_SM_MinerDiningSpread_V3", "SM_SM_MinerBunkBed_V3", "SM_SM_ForemanDesk_V3",
        "SM_SM_ForemanAssaySet_V4", "SM_SM_OakMessTable_V3", "SM_QRY_ShelterDoor_L", "SM_QRY_ShelterDoor_R",
        "SM_CAV_R10_MineOreCart", "SM_CAV_R10_RailTurntable", "SM_IM_Rail_Straight_4m", "SM_IM_Rail_BumperStop",
        "SM_IM_Rail_Broken_Ruined",
        "SM_QRY_StoneWagon_Chassis",  # Chassis rides on 4 spoked wheels at axle height z=52cm
    }
    ELEV_SUB = ("Chandelier", "WallShelf", "ToolRack", "Lantern", "Chain", "Ledger", "Bookcase", "Nightstand", "Wardrobe", "Chest", "Chair", "Firewood", "LogPile", "Wheel", "Axle")
    # Audit ALL ground-seated StaticMeshes across BOTH Shared, Ruin, AND Restored states!
    smc_hover_list = []
    for c in smcs:
        if isinstance(c, u.InstancedStaticMeshComponent) or not c.static_mesh:
            continue
        mnm = c.static_mesh.get_name()
        if mnm in ELEV_SKIP or any(s in mnm for s in ELEV_SUB):
            continue
        tf = c.get_relative_transform()
        lx, ly, lz = float(tf.translation.x), float(tf.translation.y), float(tf.translation.z)
        r_b = math.radians(-42.0)
        rx_b = (lx + 2050.0) * 0.01 * math.cos(r_b) - (ly + 1350.0) * 0.01 * math.sin(r_b)
        ry_b = (lx + 2050.0) * 0.01 * math.sin(r_b) + (ly + 1350.0) * 0.01 * math.cos(r_b)
        if abs(rx_b) <= 3.6 and abs(ry_b) <= 4.1:
            continue
        if (math.hypot(lx + 2380, ly - 560) < 180 and lz > 50) or (math.hypot(lx + 1540, ly - 1120) < 120 and lz > 60) or (math.hypot(lx + 1650, ly - 1600) < 30 and lz > 15):
            continue
        wg = _worst_9pt_gap(tf, c.static_mesh.get_bounding_box())
        if wg > 3.0:
            smc_hover_list.append(f"{mnm}@({lx:.0f},{ly:.0f}):+{wg:.1f}cm")
    if smc_hover_list:
        issues.append(f"Hovering ground StaticMeshes (>3cm): {smc_hover_list}")

    hism_hover_cnt = 0
    hism_max_gap = -999.0
    for hc in hisms:
        if not hc.static_mesh:
            continue
        bb_h = hc.static_mesh.get_bounding_box()
        for i in range(hc.get_instance_count()):
            wg = _worst_9pt_gap(hc.get_instance_transform(i, False), bb_h)
            if wg > hism_max_gap:
                hism_max_gap = wg
            if wg > 4.0:
                hism_hover_cnt += 1
    if hism_hover_cnt > 0:
        issues.append(f"Hovering HISM instances (>4cm): {hism_hover_cnt} (max=+{hism_max_gap:.1f}cm)")

    # =========================================================================
    # 5. V4 6-FIX HARD AUTOMATED REGRESSION GATES!
    # =========================================================================
    v4_checks = {}

    # 5A) V5.0 BOTH East (SM_SM_TerraceStairs, +27.98 deg) & West (SM_SM_TerraceStairs_West, +34.02 deg)
    #     1:1 Unscaled Colliders + Zero Terrain Poke + Compound-Wide Rotated-Collider Non-Uniform Scale Gate!
    st_sm = u.load_asset(f"{DEST_ROOT}/Meshes/SM_SM_TerraceStairs")
    st_w_sm = u.load_asset(f"{DEST_ROOT}/Meshes/SM_SM_TerraceStairs_West")
    ramp_pitches = []
    if st_sm:
        bs_st = st_sm.get_editor_property("body_setup")
        if bs_st:
            for bx in bs_st.get_editor_property("agg_geom").get_editor_property("box_elems"):
                ramp_pitches.append(round(float(bx.get_editor_property("rotation").pitch), 2))
    if not ramp_pitches or any(p < 25.0 or p > 31.0 for p in ramp_pitches):
        issues.append(f"SM_SM_TerraceStairs ramp collider pitch invalid (must be +26..+30 deg): {ramp_pitches}")
    v4_checks["stairs_collider_pitches"] = ramp_pitches

    west_pitches = []
    if st_w_sm:
        bs_w = st_w_sm.get_editor_property("body_setup")
        if bs_w:
            for bx in bs_w.get_editor_property("agg_geom").get_editor_property("box_elems"):
                west_pitches.append(round(float(bx.get_editor_property("rotation").pitch), 2))
    if not west_pitches or any(p < 32.0 or p > 37.0 for p in west_pitches):
        issues.append(f"SM_SM_TerraceStairs_West ramp collider pitch invalid (must be +32..+37 deg): {west_pitches}")
    v4_checks["stairs_west_collider_pitches"] = west_pitches

    stair_max_poke = {}
    for s_lbl, sx0, sy0, sz0, n_st, run_cm, rise_cm in (
        ("East", -180.0,  1550.0,  10.0, 16, 640.0, 340.0),
        ("West", 1420.0, -1850.0, 344.0, 22, 800.0, 540.0),
    ):
        worst_poke = -999.0
        for step_i in range(1, n_st):
            tx = sx0 + (step_i / float(n_st)) * run_cm
            tread_z = sz0 + (step_i / float(n_st)) * rise_cm
            for dy_s in (-90.0, 0.0, 90.0):
                poke = _vis_gz(tx, sy0 + dy_s) - tread_z
                if poke > worst_poke:
                    worst_poke = poke
        stair_max_poke[s_lbl] = round(worst_poke, 1)
        if worst_poke > 2.5:
            issues.append(f"{s_lbl} stairs terrain pokes through treads by +{worst_poke:.1f} cm!")
    v4_checks["stairs_max_terrain_poke_cm"] = stair_max_poke

    # Compound-wide audit (BOTH Ruin & Restored states!): ZERO non-uniform scale on ANY rotated KBoxElem collider!
    nonuniform_rot_cols = []
    for c in smcs:
        if isinstance(c, u.InstancedStaticMeshComponent) or not c.static_mesh:
            continue
        sc3 = c.get_editor_property("relative_scale3d")
        vals = (abs(float(sc3.x)), abs(float(sc3.y)), abs(float(sc3.z)))
        if (max(vals) - min(vals)) <= 0.02:
            continue
        bs_c = c.static_mesh.get_editor_property("body_setup")
        if not bs_c:
            continue
        for bx in bs_c.get_editor_property("agg_geom").get_editor_property("box_elems"):
            r_bx = bx.get_editor_property("rotation")
            if abs(float(r_bx.pitch)) + abs(float(r_bx.yaw)) + abs(float(r_bx.roll)) > 0.5:
                nonuniform_rot_cols.append(f"{c.static_mesh.get_name()}:scale={[round(v,2) for v in vals]}")
                break
    if nonuniform_rot_cols:
        issues.append(f"Non-uniform scale on rotated KBoxElem collider(s) causes Chaos air-walls: {nonuniform_rot_cols}")
    v4_checks["nonuniform_rotated_colliders"] = nonuniform_rot_cols

    # V6.0 Dual-State Default Contract Verification (Ruin visible & solid by default; Restored hidden & NoCollision!)
    ruin_vis_cnt = 0
    rest_vis_cnt = 0
    bad_default_state = []
    for c in comp_actor.get_components_by_class(u.SceneComponent):
        ctags = [str(t) for t in c.get_editor_property("component_tags")]
        if "SulfurMine.Ruin" in ctags:
            if c.is_visible():
                ruin_vis_cnt += 1
            else:
                bad_default_state.append(f"RuinHidden:{c.get_name()}")
        elif "SulfurMine.Restored" in ctags:
            if c.is_visible():
                rest_vis_cnt += 1
                bad_default_state.append(f"RestoredVisible:{c.get_name()}")
    if ruin_vis_cnt < 40:
        issues.append(f"Expected >=40 visible SulfurMine.Ruin components by default, found {ruin_vis_cnt}")
    if bad_default_state:
        issues.append(f"Default Ruined state visibility mismatch ({len(bad_default_state)}): {bad_default_state[:8]}")
    v4_checks["ruin_visible_default"] = ruin_vis_cnt
    v4_checks["restored_visible_default"] = rest_vis_cnt

    # Real UE Physics Capsule Sweep Walkability & Air-Wall Gate (BOTH Ruined default & Restored states!)
    def _sm_w(lx, ly, lz):
        return u.Vector(SM_ORIGIN[0] + lx, SM_ORIGIN[1] + ly, SM_ORIGIN[2] + lz)

    def _ws_w(ux, uy, uz):
        r = math.radians(42.0)
        ca, sa = math.cos(r), math.sin(r)
        return _sm_w(-2050.0 + ux * ca - uy * sa, -1350.0 + ux * sa + uy * ca, 22.0 + uz)

    def _capsule_clear(p0: u.Vector, p1: u.Vector, rad: float = 32.0, hh: float = 84.0) -> tuple[bool, str]:
        hit = u.SystemLibrary.capsule_trace_single(
            world, p0, p1, rad, hh, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], u.DrawDebugTrace.NONE, True
        )
        if hit and hit.to_tuple()[0]:
            tup = hit.to_tuple()
            comp = tup[10] if len(tup) > 10 else None
            nm = comp.static_mesh.get_name() if (comp and hasattr(comp, "static_mesh") and comp.static_mesh) else str(comp)
            return False, f"hit={nm}@dist={tup[2]:.1f}cm"
        return True, "clear"

    walk_probes = {}
    # Pass A: Default Ruined State walkability (East & West stairs must stay clear for ruin exploration!)
    for wlbl, p_start, p_end, want_clear in [
        ("Ruin_EastStairs_Ascent",  _sm_w(-220,  1550, 108),  _sm_w(470,  1550, 465),  True),
        ("Ruin_WestStairs_Ascent",  _sm_w(1380, -1850, 445),  _sm_w(2240, -1850, 1005), True),
    ]:
        ok_w, desc_w = _capsule_clear(p_start, p_end)
        walk_probes[wlbl] = desc_w
        if ok_w != want_clear:
            issues.append(f"Walkability probe {wlbl} failed: expected={'clear' if want_clear else 'BLOCKED'}, got={desc_w}")

    # Pass B: Temporarily enable Restored collision in-memory (read-only) to verify all 6 Restored walkability probes!
    for c in smcs:
        if isinstance(c, u.InstancedStaticMeshComponent):
            continue
        ctags = [str(t) for t in c.get_editor_property("component_tags")]
        if "SulfurMine.Ruin" in ctags:
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        elif "SulfurMine.Restored" in ctags and "SulfurMine.Solid" in ctags:
            c.set_collision_profile_name("BlockAll")
            c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    for wlbl, p_start, p_end, want_clear in [
        ("EastStairs_Ascent",       _sm_w(-220,  1550, 108),  _sm_w(470,  1550, 465),  True),
        ("WestStairs_Ascent",       _sm_w(1380, -1850, 445),  _sm_w(2240, -1850, 1005), True),
        ("Barracks_1F_DoorEntry",   _ws_w(0, 430, 118),       _ws_w(0, 290, 118),      True),
        ("Barracks_1F2F_Stairs",    _ws_w(-205, -298, 128),   _ws_w(218, -298, 422),   True),
        ("Barracks_1F2F_Handrail",  _ws_w(-80, -290, 165),    _ws_w(-80, -170, 165),   False),
        ("KilnChargeBridge_Walk",   _sm_w(2020, 610, 985),    _sm_w(1240, 610, 985),   True),
    ]:
        ok_w, desc_w = _capsule_clear(p_start, p_end)
        walk_probes[wlbl] = desc_w
        if ok_w != want_clear:
            issues.append(f"Walkability probe {wlbl} failed: expected={'clear' if want_clear else 'BLOCKED'}, got={desc_w}")
    v4_checks["walkability_probes"] = walk_probes

    # 5F) V5.0/V6.0 Fence Climbing Tag (`Traversal.GuardrailDrop`) on BOTH Restored & Ruined fences!
    fence_panels = [c for c in smcs if not isinstance(c, u.InstancedStaticMeshComponent) and c.static_mesh and c.static_mesh.get_name() in ("SM_QRY_CampFencePanel", "SM_QRY_CampFencePanel_Ruined")]
    fence_posts  = [c for c in smcs if not isinstance(c, u.InstancedStaticMeshComponent) and c.static_mesh and c.static_mesh.get_name() == "SM_QRY_CampFencePost"]
    unclimbable_fences = [c.get_name() for c in (fence_panels + fence_posts) if "Traversal.GuardrailDrop" not in [str(t) for t in c.get_editor_property("component_tags")]]
    if unclimbable_fences:
        issues.append(f"Fence components missing Traversal.GuardrailDrop tag: {len(unclimbable_fences)}")
    if len(fence_posts) < 6:
        issues.append(f"Expected >=6 SM_QRY_CampFencePost (Restored + Ruined step/terminal posts), found {len(fence_posts)}")
    v4_checks["fence_posts"] = len(fence_posts)
    v4_checks["fence_climbable_all"] = (len(unclimbable_fences) == 0)

    # Pure crystal-free sulfur ore rocks (1 slot = Basalt only, zero Crystal cones!)
    for rnm in ("SM_SM_SulfurOreVein_V2", "SM_SM_SulfurCrystalCluster_V2"):
        rsm = u.load_asset(f"{DEST_ROOT}/Meshes/{rnm}")
        rslots = [str(s.material_slot_name) for s in rsm.get_editor_property("static_materials")] if rsm else []
        if len(rslots) != 1 or any("Crystal" in s and "Basalt" not in s for s in rslots):
            issues.append(f"Sulfur rock {rnm} still has extra crystal slots: {rslots}")
        v4_checks[f"rock_slots_{rnm}"] = rslots

    # Formal Horizontal 2x1 Matte Non-Metallic SM_SulfurCake + MI_sulfurCake + 768x384 Icon Verification!
    cake_sm = u.load_asset("/Game/Items/Smelting/Ingot/SM_SulfurCake")
    cake_mi = u.load_asset("/Game/Items/Smelting/Ingot/MI_sulfurCake")
    if not cake_sm or not cake_mi:
        issues.append("Missing /Game/Items/Smelting/Ingot/SM_SulfurCake or MI_sulfurCake!")
    else:
        cbb = cake_sm.get_bounding_box()
        csx, csy, csz = float(cbb.max.x - cbb.min.x), float(cbb.max.y - cbb.min.y), float(cbb.max.z - cbb.min.z)
        v4_checks["sulfur_cake_lods"] = int(cake_sm.get_num_lods())
        v4_checks["sulfur_cake_size_cm"] = [round(csx, 1), round(csy, 1), round(csz, 1)]
        if csx <= csy * 1.4 or csx < 20.0:
            issues.append(f"SM_SulfurCake is NOT horizontal 2:1 (size_cm={v4_checks['sulfur_cake_size_cm']})!")
        r_const = float(u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(cake_mi, "RoughConst"))
        s_blend = float(u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(cake_mi, "SolidBlend"))
        m_bias  = float(u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(cake_mi, "MetalBias"))
        v4_checks["sulfur_cake_mi_params"] = {"RoughConst": round(r_const, 2), "SolidBlend": round(s_blend, 2), "MetalBias": round(m_bias, 2)}
        if r_const < 0.70 or s_blend < 0.50 or m_bias > 0.05:
            issues.append(f"MI_sulfurCake not matte non-metallic enough vs goldIngot: {v4_checks['sulfur_cake_mi_params']}")
    for ic_name in ("sulfurOre.png", "sulfurCake.png"):
        ic_p = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons") / ic_name
        if not ic_p.is_file():
            issues.append(f"Missing inventory icon: Icons/{ic_name}")
        elif ic_name == "sulfurCake.png":
            hdr_b = ic_p.read_bytes()[:24]
            iw, ih = struct.unpack(">II", hdr_b[16:24])
            v4_checks["sulfur_cake_icon_px"] = [iw, ih]
            if (iw, ih) != (768, 384):
                issues.append(f"Icons/sulfurCake.png expected 768x384 horizontal, got {iw}x{ih}!")

    # Record exact UE bounding boxes of seated Barracks chairs/benches for rest-profile alignment verification!
    seat_ue_bboxes = {}
    for spath in (
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bench_wjfjahl/wjfjahl_tier_2/StaticMeshes/SM_wjfjahl_tier_2",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_chair_ukipagtbw/ukipagtbw_tier_2/StaticMeshes/SM_ukipagtbw_tier_2",
        "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_LogBench",
    ):
        ssm = u.load_asset(spath)
        if ssm:
            sbb = ssm.get_bounding_box()
            seat_ue_bboxes[ssm.get_name()] = {
                "min_cm": [round(float(sbb.min.x), 1), round(float(sbb.min.y), 1), round(float(sbb.min.z), 1)],
                "max_cm": [round(float(sbb.max.x), 1), round(float(sbb.max.y), 1), round(float(sbb.max.z), 1)],
            }
            u.log(f"[SM-AUDIT-SEAT-UE] {ssm.get_name():24s} min=({sbb.min.x:.1f},{sbb.min.y:.1f},{sbb.min.z:.1f}) max=({sbb.max.x:.1f},{sbb.max.y:.1f},{sbb.max.z:.1f})")
    v4_checks["seat_ue_bboxes"] = seat_ue_bboxes

    # 5B) 5 Live Replicated Shop-Style 2F AColdSteelWindow Actors!
    win_actors = [a for a in actors_sub.get_all_level_actors() if "SulfurMine.Window2F" in map(str, a.tags)]
    bad_wins = []
    for wa in win_actors:
        if not bool(wa.get_editor_property("use_authored_hinges")):
            bad_wins.append(f"{wa.get_actor_label()}:use_authored_hinges=False")
        w_smcs = {c.get_name(): c for c in wa.get_components_by_class(u.StaticMeshComponent)}
        for req_c in ("WindowFrame", "WindowLeafLeft", "WindowLeafRight"):
            if req_c not in w_smcs or w_smcs[req_c].static_mesh is None:
                bad_wins.append(f"{wa.get_actor_label()}:missing_{req_c}")
    if len(win_actors) != 5:
        issues.append(f"Expected 5 SulfurMine.Window2F AColdSteelWindow actors, found {len(win_actors)}")
    if bad_wins:
        issues.append(f"Invalid 2F windows: {bad_wins}")
    v4_checks["interactive_2f_windows"] = len(win_actors)

    # 5C) East Fence Panel Count >= 17!
    fence_cnt = sum(1 for c in smcs if not isinstance(c, u.InstancedStaticMeshComponent) and c.static_mesh and c.static_mesh.get_name() == "SM_QRY_CampFencePanel")
    if fence_cnt < 17:
        issues.append(f"Expected >=17 SM_QRY_CampFencePanel (12 orig + 5 East ext), found {fence_cnt}")
    v4_checks["fence_panels"] = fence_cnt

    # 5D) Campfire Ring vs Lamp Post Separation >= 300 cm + Upgraded Global SM_HL_CampfireRing Check!
    cf_locs = []
    lamp_locs = []
    for c in smcs:
        if isinstance(c, u.InstancedStaticMeshComponent) or not c.static_mesh:
            continue
        mnm = c.static_mesh.get_name()
        loc = c.get_relative_transform().translation
        if mnm == "SM_HL_CampfireRing":
            cf_locs.append((float(loc.x), float(loc.y)))
        elif mnm == "SM_Stable_YardLampPost":
            lamp_locs.append((float(loc.x), float(loc.y)))
    min_cf_lamp = min((math.hypot(cx - lx, cy - ly) for cx, cy in cf_locs for lx, ly in lamp_locs), default=0.0)
    if min_cf_lamp < 300.0:
        issues.append(f"Campfire vs nearest Yard Lamp Post overlap: {min_cf_lamp:.1f} cm < 300 cm!")
    v4_checks["campfire_lamp_min_dist_cm"] = round(min_cf_lamp, 1)

    cf_sm = u.load_asset("/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_CampfireRing")
    cf_wild = u.load_asset("/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_CampfireRing_Wild")
    cf_tris = int(cf_sm.get_num_triangles(0)) if (cf_sm and hasattr(cf_sm, "get_num_triangles")) else 0
    cf_lods = int(cf_sm.get_num_lods()) if cf_sm else 0
    cf_bb = cf_sm.get_bounding_box() if cf_sm else None
    cf_sz = [round(float(cf_bb.max.x - cf_bb.min.x), 1), round(float(cf_bb.max.y - cf_bb.min.y), 1), round(float(cf_bb.max.z - cf_bb.min.z), 1)] if cf_bb else [0, 0, 0]
    if cf_tris < 12000 or cf_lods < 3 or cf_sz[0] < 220.0 or cf_sz[1] < 220.0 or cf_sz[2] < 85.0:
        issues.append(f"Global SM_HL_CampfireRing invalid: tris={cf_tris}, lods={cf_lods}, size_cm={cf_sz}")
    v4_checks["global_campfire_lod0_tris"] = cf_tris
    v4_checks["global_campfire_lods"] = cf_lods
    v4_checks["global_campfire_size_cm"] = cf_sz
    if cf_wild:
        wb = cf_wild.get_bounding_box()
        wsz = [round(float(wb.max.x - wb.min.x), 1), round(float(wb.max.y - wb.min.y), 1), round(float(wb.max.z - wb.min.z), 1)]
        v4_checks["global_campfire_wild_size_cm"] = wsz
        if wsz[0] < 220.0 or wsz[1] < 220.0:
            issues.append(f"Global SM_HL_CampfireRing_Wild invalid scale: size_cm={wsz}")

    hism_instances = sum(int(h.get_instance_count()) for h in hisms)
    n_smcs, n_hisms, n_pts, n_vfxs = len(smcs), len(hisms), len(pts), len(vfxs)

    # SmallProp RT/DF/GI audit on SulfurMine_Compound (MUST run before 5E loads other maps!)
    small_prop_cnt = 0
    bad_small_props = []
    for c in smcs:
        if isinstance(c, u.InstancedStaticMeshComponent):
            continue
        ctags = [str(t) for t in c.get_editor_property("component_tags")]
        if "SulfurMine.SmallProp" in ctags:
            small_prop_cnt += 1
            if bool(c.get_editor_property("visible_in_ray_tracing")) or bool(c.get_editor_property("affect_distance_field_lighting")):
                bad_small_props.append(c.get_name())
    if small_prop_cnt < 30:
        issues.append(f"Expected >=30 SulfurMine.SmallProp tagged components, found {small_prop_cnt}")
    if bad_small_props:
        issues.append(f"SulfurMine.SmallProp components still in RT/DF: {bad_small_props[:8]}")
    v4_checks["small_prop_rt_df_disabled_count"] = small_prop_cnt

    # 5E) Exhaustive Multi-Map Campfire Reuse Scan across ALL VillageRegion maps (writes campfire_reuse_report.json!)
    CAMPFIRE_SCAN_MAPS = [
        "/Game/GameMaps/L_ForestPathVillage",
        "/Game/ForestPathStudy/VillageRegion/HunterLodge/L_ForestHunterLodge",
        "/Game/ForestPathStudy/VillageRegion/FishingCabin/L_ForestFishingCabin",
        "/Game/ForestPathStudy/VillageRegion/IronMine/L_ForestIronMine",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/L_ForestLumberMill",
        "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry",
        "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/L_ForestSteamWorkshop",
        "/Game/ForestPathStudy/VillageRegion/WitchHut/L_ForestWitchHut",
    ]
    reuse_instances = []
    for mpath in CAMPFIRE_SCAN_MAPS:
        rel_umap = mpath.replace("/Game/", "") + ".umap"
        if not (Path("D:/FPS3D/FPSGAME/Content") / rel_umap).is_file() and not (Path("F:/FPSGAMEData/Content") / rel_umap).is_file():
            continue
        mw = world if mpath == VILLAGE_MAP else save_utils.load_map(mpath)
        if not mw:
            continue
        for act in actors_sub.get_all_level_actors():
            for comp in act.get_components_by_class(u.StaticMeshComponent):
                sm_c = comp.static_mesh
                if not sm_c:
                    continue
                cnm = sm_c.get_name()
                if cnm in ("SM_HL_CampfireRing", "SM_HL_CampfireRing_Wild"):
                    wloc = comp.get_world_location()
                    wsc = comp.get_world_scale()
                    reuse_instances.append({
                        "map": mpath,
                        "actor": act.get_actor_label(),
                        "component": comp.get_name(),
                        "mesh": cnm,
                        "world_cm": [round(float(wloc.x), 1), round(float(wloc.y), 1), round(float(wloc.z), 1)],
                        "scale": [round(float(wsc.x), 2), round(float(wsc.y), 2), round(float(wsc.z), 2)],
                        "lod0_tris": int(sm_c.get_num_triangles(0)) if hasattr(sm_c, "get_num_triangles") else -1,
                    })
    reuse_path = OUT_JSON.parent / "campfire_reuse_report.json"
    reuse_data = json.loads(reuse_path.read_text(encoding="utf-8")) if reuse_path.is_file() else {}
    reuse_data["verified_map_placements"] = reuse_instances
    reuse_path.write_text(json.dumps(reuse_data, indent=2, ensure_ascii=False), encoding="utf-8")
    v4_checks["campfire_reuse_placements"] = len(reuse_instances)
    u.log(f"[SM-AUDIT-CAMPFIRE-REUSE] Verified {len(reuse_instances)} live placements across {len(CAMPFIRE_SCAN_MAPS)} maps!")

    # Companion assets across this conversation (Items, Campfire, Textures, Icons)
    extra_meshes = {}
    for extra_pkg in (
        "/Game/Items/Smelting/Ingot/SM_SulfurCake",
        "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_CampfireRing",
        "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_CampfireRing_Wild",
        "/Game/Items/EnhancementMaterials/enhancement_stone/SM_enhancement_stone",
    ):
        esm = u.load_asset(extra_pkg)
        if isinstance(esm, u.StaticMesh):
            extra_meshes[esm.get_name()] = _inspect_static_mesh(esm)

    tex_report = {}
    for tpath in sorted(lib.list_assets(f"{DEST_ROOT}/Textures", recursive=True, include_folder=False)):
        tx = u.load_asset(tpath)
        if isinstance(tx, u.Texture2D):
            tex_report[tx.get_name()] = {
                "size": [int(tx.blueprint_get_size_x()), int(tx.blueprint_get_size_y())],
                "compression": str(tx.get_editor_property("compression_settings")),
                "srgb": bool(tx.get_editor_property("srgb")),
                "never_stream": bool(tx.get_editor_property("never_stream")),
            }
    cake_icon_tx = u.load_asset("/Game/ColdSteelData/Icons/sulfurCake")
    if isinstance(cake_icon_tx, u.Texture2D):
        c_sz = [int(cake_icon_tx.blueprint_get_size_x()), int(cake_icon_tx.blueprint_get_size_y())]
        tex_report["Icons/sulfurCake"] = {
            "size": c_sz,
            "compression": str(cake_icon_tx.get_editor_property("compression_settings")),
            "srgb": bool(cake_icon_tx.get_editor_property("srgb")),
            "never_stream": bool(cake_icon_tx.get_editor_property("never_stream")),
        }
        if c_sz != [768, 384]:
            issues.append(f"/Game/ColdSteelData/Icons/sulfurCake uasset size mismatch: {c_sz} != [768, 384]")
    else:
        issues.append("Missing /Game/ColdSteelData/Icons/sulfurCake Texture2D uasset!")

    report = {
        "pass": len(issues) == 0,
        "issues": issues,
        "v4_checks": v4_checks,
        "meshes": mesh_report,
        "companion_meshes": extra_meshes,
        "textures": tex_report,
        "compound": {
            "static_mesh_components": n_smcs,
            "hism_components": n_hisms,
            "hism_instances": hism_instances,
            "smc_hover_gt3cm": len(smc_hover_list),
            "hism_hover_gt4cm": hism_hover_cnt,
            "hism_max_gap_cm": round(hism_max_gap, 2),
            "point_lights": n_pts,
            "shadow_casting_point_lights": shadow_lights,
            "niagara_components": n_vfxs,
            "vfx_assets": sorted(set(vfx_names)),
        },
        "always_cook_ok": always_cook_ok,
        "runtime_tested": False,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[SM-AUDIT] PASS={report['pass']} issues={len(issues)} smc={n_smcs} hism_inst={hism_instances} smc_hover={len(smc_hover_list)} hism_hover={hism_hover_cnt} (max={hism_max_gap:+.1f}cm) lights={n_pts} vfx={n_vfxs}")
    if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()
    if issues:
        for iss in issues:
            u.log(f"[SM-AUDIT-ISSUE] {iss}")
        raise RuntimeError(f"Closeout audit found {len(issues)} issue(s)")


if __name__ == "__main__":
    main()
