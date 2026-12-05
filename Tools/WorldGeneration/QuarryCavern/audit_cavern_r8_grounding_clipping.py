"""UE 5.8 Headless Read-Only Forensic Grounding & Anti-Clipping Audit for:
  /Game/GameMaps/Design/L_QuarryCavern_Subject (QuarryCavern R8 Dungeon Entry Camp).

Uses UE5's ACTUAL StaticMesh local bounds, actor/HISM world transforms, and engine
LineTraceSingle against real world collision (SM_CAV_R8_CampTerrain, tent decks,
pedestal, crates, rocks, cliffs) to catch EVERY floating object, overhanging corner,
floating tent stake, terrain poke-through on tent decks or stairs, HISM floating/clipping,
and pairwise 3D OBB penetration across ALL actors in the live map!
"""
import json
import math
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
R8_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
OUT_JSON = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R8_CampGrotto/r8-ue5-forensic-audit.json")

save_utils = u.EditorLoadingAndSavingUtils
eas = u.get_editor_subsystem(u.EditorActorSubsystem)


def xform_pt(xf: u.Transform, p):
    v = xf.transform_location(u.Vector(float(p[0]), float(p[1]), float(p[2])))
    return (v.x, v.y, v.z)


def get_mesh_local_minmax(sm: u.StaticMesh):
    bb = sm.get_bounding_box()
    return (bb.min.x, bb.min.y, bb.min.z), (bb.max.x, bb.max.y, bb.max.z)


def world_obb_from_xf(xf: u.Transform, mn, mx):
    corners = [
        xform_pt(xf, (x, y, z))
        for x in (mn[0], mx[0])
        for y in (mn[1], mx[1])
        for z in (mn[2], mx[2])
    ]
    zmid = 0.5 * (mn[2] + mx[2])
    poly_xy = [
        xform_pt(xf, (mn[0], mn[1], zmid))[:2],
        xform_pt(xf, (mx[0], mn[1], zmid))[:2],
        xform_pt(xf, (mx[0], mx[1], zmid))[:2],
        xform_pt(xf, (mn[0], mx[1], zmid))[:2],
    ]
    return poly_xy, min(c[2] for c in corners), max(c[2] for c in corners), corners


def obb_overlap_cm(poly1, z1a, z1b, poly2, z2a, z2b, pad=0.0):
    dz = min(z1b, z2b) - max(z1a, z2a)
    if dz <= 1.0:
        return 0.0
    min_pen = 1e9
    for poly in (poly1, poly2):
        for i in range(4):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % 4]
            ex, ey = x1 - x0, y1 - y0
            el = math.hypot(ex, ey)
            if el < 1e-6:
                continue
            ax, ay = -ey / el, ex / el
            p1 = [px * ax + py * ay for px, py in poly1]
            p2 = [px * ax + py * ay for px, py in poly2]
            pen = min(max(p1), max(p2)) - max(min(p1), min(p2)) + pad
            if pen <= 0.0:
                return 0.0
            min_pen = min(min_pen, pen)
    return min_pen


def trace_down_world(world, x, y, z_start, z_end, ignore_actors):
    hit = u.SystemLibrary.line_trace_single(
        world,
        u.Vector(float(x), float(y), float(z_start)),
        u.Vector(float(x), float(y), float(z_end)),
        u.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True,  # trace_complex!
        list(ignore_actors),
        u.DrawDebugTrace.NONE,
        True,
    )
    if not hit:
        return None
    # UE Python HitResult tuple or struct
    if hasattr(hit, "blocking_hit"):
        if not hit.blocking_hit:
            return None
        return hit.impact_point.z, hit.actor.get_actor_label() if hit.actor else "None", hit.impact_normal.z
    # Some UE5 builds return tuple from break_hit_result
    tup = hit.to_tuple()
    # (blocking_hit, initial_overlap, time, distance, location, impact_point, normal, impact_normal, phys_mat, hit_actor, ...)
    if not tup[0]:
        return None
    imp = tup[5]
    nrm = tup[7]
    act = tup[9]
    return imp.z, (act.get_actor_label() if act else "None"), nrm.z


def trace_up_world(world, x, y, z_start, z_end, ignore_actors):
    return trace_down_world(world, x, y, z_start, z_end, ignore_actors)


def main():
    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {SUBJECT_MAP}")

    all_actors = eas.get_all_level_actors()
    smas = [a for a in all_actors if isinstance(a, u.StaticMeshActor)]
    by_label = {a.get_actor_label(): a for a in smas}

    terrain_act = by_label.get("CAV_R8_CampTerrain")
    if not terrain_act:
        raise RuntimeError("Missing CAV_R8_CampTerrain")
    hism_host = by_label.get("CAV_R8_HISM_Dressing")

    # Build ignore list that keeps ONLY terrain (for pure terrain elevation sampling)
    non_terrain = [a for a in all_actors if a != terrain_act]

    def terrain_z(x, y):
        res = trace_down_world(world, x, y, 800.0, -300.0, non_terrain)
        return res[0] if res else None

    # Exclude invisible/sky/seal/wall/ceiling/water/flame-volume from standard ground prop audit
    skip_prefixes = (
        "CAV_R8_CampTerrain", "CAV_R8_SubterraneanLake", "CAV_R8_RoofSeal",
        "CAV_R8_SideSeal", "CAV_R8_DeepArch_AbyssSeal", "CAV_R8_Wall_",
        "CAV_R8_Ceil_", "CAV_R8_DeepArch_Jamb", "CAV_R8_DeepArch_Back",
        "CAV_R8_DeepArch_Lintel", "CAV_R8_HISM_Dressing", "CAV_R8_FlameVol_",
        "CAV_R8_Hero_HornbeamTrunkCollider",
    )

    hanging_labels = {
        "CAV_R8_Tent1_HangingLantern",
        "CAV_R8_Tent2_HangingLantern",
        "CAV_R8_DeepArch_HangingLamp",
    }

    report = {
        "floating_props": [],
        "overhanging_corners": [],
        "tent_floor_pokes": [],
        "tent_stake_issues": [],
        "stair_terrain_pokes": [],
        "prop_overlaps": [],
        "torch_issues": [],
        "tent_interior_wall_clips": [],
        "hism_floating": [],
        "hism_overhang": [],
        "hism_bad_zone": [],
        "vine_floating": [],
        "hornbeam_tent2_clearance_cm": None,
        "summary": {},
    }

    # -------------------------------------------------------------------------
    # 1) Grounding & Corner Overhang Audit for EVERY StaticMeshActor Prop
    # -------------------------------------------------------------------------
    prop_obbs = []
    for act in smas:
        lbl = act.get_actor_label()
        if any(lbl.startswith(p) for p in skip_prefixes):
            continue
        smc = act.static_mesh_component
        if not smc or not smc.static_mesh:
            continue
        sm = smc.static_mesh
        mn, mx = get_mesh_local_minmax(sm)
        xf = act.get_actor_transform()
        poly_xy, z_min, z_max, corners = world_obb_from_xf(xf, mn, mx)

        if lbl in hanging_labels:
            # Verify hanging lantern/lamp is attached cleanly under tent hook or ceiling rock!
            ctr = xform_pt(xf, (0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1]), mx[2]))
            res_up = trace_up_world(world, ctr[0], ctr[1], ctr[2] - 4.0, ctr[2] + 80.0, [act])
            gap_up = (res_up[0] - ctr[2]) if res_up else 999.0
            if gap_up > 8.0:
                report["floating_props"].append({
                    "label": lbl, "type": "hanging_gap_up", "gap_cm": round(gap_up, 2),
                    "top_z": round(ctr[2], 2), "hit_z": round(res_up[0], 2) if res_up else None,
                    "hit_actor": res_up[1] if res_up else None,
                })
            continue

        # Store OBB for pairwise clipping checks (skip IslandSkirts & Stairs & Tents for generic OBB; handle separately!)
        if not (lbl.startswith("CAV_R8_IslandSkirt") or lbl.startswith("CAV_R8_FrontStair") or lbl.startswith("CAV_R8_BackStair") or lbl.startswith("CAV_R8_Tent_")):
            prop_obbs.append((lbl, poly_xy, z_min, z_max, act))

        # Skip stairs & island skirts from naive flat-bottom grounding (stairs follow slope, skirts embed vertically)
        if lbl.startswith("CAV_R8_IslandSkirt") or lbl.startswith("CAV_R8_FrontStair") or lbl.startswith("CAV_R8_BackStair"):
            continue
        if lbl.startswith("CAV_R8_Tent_"):
            continue

        # Compute 9-point bottom footprint in local space (center + 4 corners inset 12% + 4 edge midpoints)
        cx, cy = 0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1])
        hx, hy = 0.5 * (mx[0] - mn[0]), 0.5 * (mx[1] - mn[1])
        # For narrow/tall objects (torches, trees), sample tighter foot fraction
        frac = 0.35 if ("Torch" in lbl or "Hornbeam" in lbl or "Hazel" in lbl) else 0.82
        sample_local = [
            (cx, cy),
            (cx - hx * frac, cy - hy * frac), (cx + hx * frac, cy - hy * frac),
            (cx + hx * frac, cy + hy * frac), (cx - hx * frac, cy + hy * frac),
            (cx - hx * frac, cy), (cx + hx * frac, cy),
            (cx, cy - hy * frac), (cx, cy + hy * frac),
        ]

        # Trace down against EVERYTHING except self (and except flame volumes/tent canopy above)
        ignore_self = [act]
        gaps = []
        hit_actors = set()
        for lx, ly in sample_local:
            wx, wy, wz = xform_pt(xf, (lx, ly, mn[2]))
            res = trace_down_world(world, wx, wy, wz + 28.0, wz - 260.0, ignore_self)
            if res is None:
                gaps.append(999.0)
            else:
                hz, hlbl, hnz = res
                gaps.append(wz - hz)  # positive = floating ABOVE support; negative = embedded into support
                hit_actors.add(hlbl)

        ctr_gap = gaps[0]
        min_gap = min(gaps)
        max_gap = max(gaps)
        # Flag if the WHOLE object floats (min_gap > 1.2 cm) OR center floats > 2.5 cm
        if min_gap > 1.2 or ctr_gap > 2.8:
            report["floating_props"].append({
                "label": lbl, "mesh": sm.get_name(),
                "loc": [round(act.get_actor_location().x, 1), round(act.get_actor_location().y, 1), round(act.get_actor_location().z, 1)],
                "ctr_gap_cm": round(ctr_gap, 2), "min_gap_cm": round(min_gap, 2), "max_gap_cm": round(max_gap, 2),
                "supports": sorted(hit_actors),
            })
        # Flag if ANY corner overhangs/floats > 3.5 cm (e.g. stool leg, firewood end, crate corner, log end!)
        elif max_gap > 3.5:
            report["overhanging_corners"].append({
                "label": lbl, "mesh": sm.get_name(),
                "loc": [round(act.get_actor_location().x, 1), round(act.get_actor_location().y, 1), round(act.get_actor_location().z, 1)],
                "ctr_gap_cm": round(ctr_gap, 2), "min_gap_cm": round(min_gap, 2), "max_gap_cm": round(max_gap, 2),
                "supports": sorted(hit_actors),
            })

    # -------------------------------------------------------------------------
    # 2) Tent 1 & Tent 2 Deep Audit: Floor Deck Terrain Poke-Through + Guy Stakes!
    # -------------------------------------------------------------------------
    tent_specs = [
        ("CAV_R8_Tent_Workshop",      220.0, 240.0, 68.0,   0.0),
        ("CAV_R8_Tent_Quartermaster", 192.0, 210.0, 48.0, 168.0),
    ]
    for tlbl, hx, hy, porch_ext, aw_ext in tent_specs:
        tact = by_label.get(tlbl)
        if not tact:
            continue
        txf = tact.get_actor_transform()
        tloc = tact.get_actor_location()
        deck_top_z = tloc.z + 5.0
        deck_hx = hx - 16.0
        deck_hy = hy - 16.0

        # 2a) Dense 15x15 grid over the plank deck -> flag ANY terrain point poking near/above deck_top_z!
        max_poke = -999.0
        worst_poke_xy = None
        min_sub = 999.0
        worst_gap_xy = None
        for ix in range(15):
            lx = -deck_hx + (2.0 * deck_hx) * ix / 14.0
            for iy in range(15):
                ly = -deck_hy + (2.0 * deck_hy) * iy / 14.0
                wx, wy, _ = xform_pt(txf, (lx, ly, 0.0))
                tz = terrain_z(wx, wy)
                if tz is None:
                    continue
                poke = tz - (deck_top_z - 1.5)  # if > 0, terrain is within 1.5cm of or ABOVE planks!
                if poke > max_poke:
                    max_poke = poke
                    worst_poke_xy = (round(wx, 1), round(wy, 1), round(tz, 1), round(lx, 1), round(ly, 1))
                # Also check if sleeper beam bottom (-14.5 cm) floats above terrain!
                sleeper_clearance = (tloc.z - 14.5) - tz  # positive = floating air gap UNDER sleeper!
                if sleeper_clearance > 0.0 and sleeper_clearance < min_sub:
                    pass
                if (tloc.z - 14.5) - tz > 0.5:
                    if worst_gap_xy is None or ((tloc.z - 14.5) - tz) > worst_gap_xy[4]:
                        worst_gap_xy = (round(wx, 1), round(wy, 1), round(tz, 1), round(tloc.z - 14.5, 1), round((tloc.z - 14.5) - tz, 2))
        if max_poke > 0.0:
            report["tent_floor_pokes"].append({
                "tent": tlbl, "deck_top_z": round(deck_top_z, 1),
                "max_poke_cm": round(max_poke, 2), "worst_world_xyz_local_xy": worst_poke_xy,
            })
        if worst_gap_xy is not None:
            report["tent_floor_pokes"].append({
                "tent": tlbl, "type": "sleeper_under_air_gap",
                "worst_xy_tz_sleeperz_gap": worst_gap_xy,
            })

        # 2b) Check EVERY guy-rope stake & awning pole ground position!
        stake_locals = []
        for side in (-1, 1):
            if side == 1 and aw_ext > 10.0:
                aw_y1 = hy + aw_ext
                for px in (-hx + 36.0, 3.0, hx - 30.0):
                    stake_locals.append((f"awning_pole_{px:.0f}", px, aw_y1 + 10.0, -18.0))
                    stake_locals.append((f"awning_stake_{px:.0f}", px, aw_y1 + 78.0, -24.0))
            else:
                for sx in (-hx + 6.0, 0.0, hx - 6.0):
                    stake_locals.append((f"side{side}_stake_{sx:.0f}", sx, side * (hy + 74.0), -24.0))
            # Front ridge stakes
            stake_locals.append((f"front{side}_stake", hx + porch_ext + 68.0, side * (hy + 42.0), -24.0))

        for sname, lx, ly, bot_z_loc in stake_locals:
            wx, wy, _ = xform_pt(txf, (lx, ly, 0.0))
            tz = terrain_z(wx, wy)
            stake_bot_z = tloc.z + bot_z_loc
            stake_top_z = tloc.z + 22.0
            if tz is None or stake_bot_z > tz - 2.0 or (tloc.z - tz) > 18.0:
                report["tent_stake_issues"].append({
                    "tent": tlbl, "stake": sname,
                    "world_xy": [round(wx, 1), round(wy, 1)],
                    "tent_z": round(tloc.z, 1),
                    "terrain_z": round(tz, 1) if tz is not None else None,
                    "drop_below_tent_cm": round(tloc.z - tz, 1) if tz is not None else 999.0,
                    "stake_bottom_gap_cm": round(stake_bot_z - tz, 1) if tz is not None else 999.0,
                })

        # 2c) Check tent walls/corners against ALL nearby props (inside & outside!)
        # Wall lines: x in [-hx, +hx], y = +/-hy (and back wall x = -hx)
        for plbl, ppoly, pz1, pz2, pact in prop_obbs:
            if plbl.startswith("CAV_R8_Hero_EuropeanHornbeam"):
                continue
            # Transform prop corners into tent local space
            inv_xf = txf.inverse()
            pmn, pmx = get_mesh_local_minmax(pact.static_mesh_component.static_mesh)
            pxf = pact.get_actor_transform()
            lpts = []
            for x in (pmn[0], pmx[0]):
                for y in (pmn[1], pmx[1]):
                    for z in (pmn[2], pmx[2]):
                        w = pxf.transform_location(u.Vector(x, y, z))
                        lp = inv_xf.transform_location(w)
                        lpts.append((lp.x, lp.y, lp.z))
            lx0, lx1 = min(p[0] for p in lpts), max(p[0] for p in lpts)
            ly0, ly1 = min(p[1] for p in lpts), max(p[1] for p in lpts)
            lz0, lz1 = min(p[2] for p in lpts), max(p[2] for p in lpts)
            if lz1 < 5.0 or lz0 > 210.0:
                continue
            # Does prop straddle left wall (y = -hy), right wall (y = +hy), or back wall (x = -hx)?
            if lx1 > -hx - 6.0 and lx0 < hx + 6.0:
                if ly0 < -hy + 4.0 and ly1 > -hy - 4.0:
                    report["tent_interior_wall_clips"].append({"tent": tlbl, "prop": plbl, "wall": "left_-Y", "ly": [round(ly0,1), round(ly1,1)], "wall_y": -hy})
                if ly0 < hy + 4.0 and ly1 > hy - 4.0:
                    report["tent_interior_wall_clips"].append({"tent": tlbl, "prop": plbl, "wall": "right_+Y", "ly": [round(ly0,1), round(ly1,1)], "wall_y": hy})
            if ly1 > -hy - 6.0 and ly0 < hy + 6.0:
                if lx0 < -hx + 4.0 and lx1 > -hx - 4.0:
                    report["tent_interior_wall_clips"].append({"tent": tlbl, "prop": plbl, "wall": "back_-X", "lx": [round(lx0,1), round(lx1,1)], "wall_x": -hx})

    # Check Hornbeam trunk clearance to Tent 2 side awning!
    hb_act = by_label.get("CAV_R8_Hero_EuropeanHornbeam_Main")
    t2_act = by_label.get("CAV_R8_Tent_Quartermaster")
    if hb_act and t2_act:
        hb_loc = hb_act.get_actor_location()
        lp = t2_act.get_actor_transform().inverse().transform_location(hb_loc)
        # Tent 2 awning covers x in [-164, 170], y in [218, 378]
        dx = max(-164.0 - lp.x, 0.0, lp.x - 170.0)
        dy = max(218.0 - lp.y, 0.0, lp.y - 378.0)
        report["hornbeam_tent2_clearance_cm"] = {
            "hornbeam_in_tent2_local_xy": [round(lp.x, 1), round(lp.y, 1)],
            "dist_to_awning_rect_cm": round(math.hypot(dx, dy), 1),
        }

    # -------------------------------------------------------------------------
    # 3) Visual Stairs vs Terrain Crest Poke-Through Audit!
    # -------------------------------------------------------------------------
    for act in smas:
        lbl = act.get_actor_label()
        if not (lbl.startswith("CAV_R8_FrontStair_F") or lbl.startswith("CAV_R8_BackStair_F")):
            continue
        sm = act.static_mesh_component.static_mesh
        mn, mx = get_mesh_local_minmax(sm)
        xf = act.get_actor_transform()
        # Sample 7x5 points across stair mesh footprint and compare terrain_z against top surface of stair
        # Note: visual stairs have NoCollision, so we measure approximate ramp slope vs stair bbox top/mid!
        pokes = 0
        max_above = -999.0
        for iu in range(7):
            lx = mn[0] + (mx[0] - mn[0]) * (0.1 + 0.8 * iu / 6.0)
            for iv in range(5):
                ly = mn[1] + (mx[1] - mn[1]) * (0.1 + 0.8 * iv / 4.0)
                # Stairs ascend along local -Y or +Y; sample at local center line height
                wx, wy, wz_bot = xform_pt(xf, (lx, ly, mn[2]))
                _, _, wz_top = xform_pt(xf, (lx, ly, mx[2]))
                tz = terrain_z(wx, wy)
                if tz is not None and tz > wz_top - 4.0:
                    pokes += 1
                    max_above = max(max_above, tz - wz_top)
        if pokes > 0:
            report["stair_terrain_pokes"].append({
                "stair": lbl, "poke_pts": pokes, "max_above_top_cm": round(max_above, 2),
            })

    # -------------------------------------------------------------------------
    # 4) Pairwise True UE 3D OBB Penetration Check across ALL Props & Torches!
    # -------------------------------------------------------------------------
    allowed_pairs = {
        frozenset(("CAV_R8_Camp_GoddessPedestal", "CAV_R8_Camp_GoddessStatue_Diana")),
        frozenset(("CAV_R8_Tent2_Table", "CAV_R8_Tent2_TableLantern")),
        frozenset(("CAV_R8_Tent2_AwningCrateB", "CAV_R8_Tent2_AwningStackedSack")),
        frozenset(("CAV_R8_Entry_CrateA", "CAV_R8_Entry_RopeOnCrate")),
        frozenset(("CAV_R8_Hero_EuropeanHornbeam_Main", "CAV_R8_Hero_EuropeanHornbeam_Crown")),
    }
    for i in range(len(prop_obbs)):
        l1, p1, z1a, z1b, a1 = prop_obbs[i]
        for j in range(i + 1, len(prop_obbs)):
            l2, p2, z2a, z2b, a2 = prop_obbs[j]
            if frozenset((l1, l2)) in allowed_pairs:
                continue
            # Ignore huge canopy of Hornbeam overlapping distant low props (handle trunk separately)
            if "EuropeanHornbeam" in l1 or "EuropeanHornbeam" in l2:
                continue
            pen = obb_overlap_cm(p1, z1a, z1b, p2, z2a, z2b, pad=0.0)
            if pen > 1.5:
                report["prop_overlaps"].append({
                    "a": l1, "b": l2, "pen_cm": round(pen, 2),
                    "z_a": [round(z1a, 1), round(z1b, 1)], "z_b": [round(z2a, 1), round(z2b, 1)],
                })

    # Torch proximity check against barrels/crates/tents/boulders (< 45 cm!)
    for l1, p1, z1a, z1b, a1 in prop_obbs:
        if not l1.startswith("CAV_R8_Torch_"):
            continue
        loc1 = a1.get_actor_location()
        for l2, p2, z2a, z2b, a2 in prop_obbs:
            if l2 == l1 or l2.startswith("CAV_R8_Torch_") or "EuropeanHornbeam" in l2:
                continue
            pen45 = obb_overlap_cm(p1, z1a, z1b, p2, z2a, z2b, pad=35.0)
            if pen45 > 0.0:
                report["torch_issues"].append({
                    "torch": l1, "near": l2, "clearance_deficit_cm": round(pen45, 1),
                    "torch_xy": [round(loc1.x, 1), round(loc1.y, 1)],
                })

    # -------------------------------------------------------------------------
    # 5) ALL HISM Instances Grounding, Overhang & Bad-Zone Audit!
    # -------------------------------------------------------------------------
    if hism_host:
        hism_comps = hism_host.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent)
        for comp in hism_comps:
            sm = comp.static_mesh
            if not sm:
                continue
            mname = sm.get_name()
            mn, mx = get_mesh_local_minmax(sm)
            is_vine = ("vine" in mname.lower() or "ivy" in mname.lower() or "sfqns" in mname.lower())
            cnt = comp.get_instance_count()
            cx, cy = 0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1])
            hx, hy = 0.5 * (mx[0] - mn[0]), 0.5 * (mx[1] - mn[1])
            for idx in range(cnt):
                xf = comp.get_instance_transform(idx, world_space=True)
                if is_vine:
                    top_pt = xform_pt(xf, (cx, cy, mx[2]))
                    res_up = trace_up_world(world, top_pt[0], top_pt[1], top_pt[2] - 25.0, top_pt[2] + 180.0, [hism_host])
                    if res_up is None or (res_up[0] - top_pt[2]) > 25.0:
                        # Also check horizontal raycast for sideways rock anchor
                        hit_any = False
                        for dx, dy in ((80,0),(-80,0),(0,80),(0,-80)):
                            h2 = u.SystemLibrary.line_trace_single(
                                world, u.Vector(*top_pt), u.Vector(top_pt[0]+dx, top_pt[1]+dy, top_pt[2]+40),
                                u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [hism_host], u.DrawDebugTrace.NONE, True
                            )
                            if h2 and (h2.blocking_hit if hasattr(h2, "blocking_hit") else h2.to_tuple()[0]):
                                hit_any = True
                                break
                        if not hit_any:
                            report["vine_floating"].append({
                                "mesh": mname, "idx": idx,
                                "top_xyz": [round(v, 1) for v in top_pt],
                            })
                    continue

                # Ground HISM: check center + 4 bottom corners against terrain!
                pts = [
                    xform_pt(xf, (cx, cy, mn[2])),
                    xform_pt(xf, (cx - hx * 0.65, cy - hy * 0.65, mn[2])),
                    xform_pt(xf, (cx + hx * 0.65, cy - hy * 0.65, mn[2])),
                    xform_pt(xf, (cx + hx * 0.65, cy + hy * 0.65, mn[2])),
                    xform_pt(xf, (cx - hx * 0.65, cy + hy * 0.65, mn[2])),
                ]
                gaps = []
                for px, py, pz in pts:
                    tz = terrain_z(px, py)
                    gaps.append((pz - tz) if tz is not None else 999.0)
                min_g, ctr_g, max_g = min(gaps), gaps[0], max(gaps)
                if min_g > 2.5 or ctr_g > 4.0:
                    report["hism_floating"].append({
                        "mesh": mname, "idx": idx,
                        "ctr_xyz": [round(v, 1) for v in pts[0]],
                        "ctr_gap_cm": round(ctr_g, 1), "min_gap_cm": round(min_g, 1), "max_gap_cm": round(max_g, 1),
                    })
                elif max_g > 18.0:
                    # Boulders/moss overhanging steep drop-offs by > 18 cm!
                    report["hism_overhang"].append({
                        "mesh": mname, "idx": idx,
                        "ctr_xyz": [round(v, 1) for v in pts[0]],
                        "ctr_gap_cm": round(ctr_g, 1), "min_gap_cm": round(min_g, 1), "max_gap_cm": round(max_g, 1),
                    })

    report["summary"] = {
        "floating_props": len(report["floating_props"]),
        "overhanging_corners": len(report["overhanging_corners"]),
        "tent_floor_pokes": len(report["tent_floor_pokes"]),
        "tent_stake_issues": len(report["tent_stake_issues"]),
        "stair_terrain_pokes": len(report["stair_terrain_pokes"]),
        "prop_overlaps": len(report["prop_overlaps"]),
        "torch_issues": len(report["torch_issues"]),
        "tent_interior_wall_clips": len(report["tent_interior_wall_clips"]),
        "hism_floating": len(report["hism_floating"]),
        "hism_overhang": len(report["hism_overhang"]),
        "vine_floating": len(report["vine_floating"]),
    }

    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FORENSIC_AUDIT_DONE | {json.dumps(report['summary'])}", flush=True)


if __name__ == "__main__":
    main()
