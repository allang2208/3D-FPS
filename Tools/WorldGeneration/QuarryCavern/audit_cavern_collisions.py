"""Read-only Deep UE 5.8 Collision & Chaos Player-Capsule Sweep Audit for /Game/GameMaps/Design/L_QuarryCavern_Subject.
Tests EXACT player capsule (R=42, HH=96, trace_complex=False) against every wooden frame, post, railing,
gantry, catwalk, ramp, staircase, timber gallery, tent frame, shoring prop, barricade, crate, cart & ladder!"""
import json
import os
from pathlib import Path
import unreal as u

MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT = Path(os.environ.get("CAVERN_COLLISION_AUDIT_OUT",
                          "F:/FPSGAMEData/ArtProduction/QuarryCavern/R11_Polish20261202/collision_audit_deep.json"))
OUT.parent.mkdir(parents=True, exist_ok=True)

world = u.EditorLoadingAndSavingUtils.load_map(MAP)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
actors = actor_sub.get_all_level_actors()

mesh_cache = {}
def inspect_sm(sm):
    if not sm:
        return {}
    p = sm.get_path_name()
    if p in mesh_cache:
        return mesh_cache[p]
    bs = sm.get_editor_property("body_setup")
    tf = str(bs.get_editor_property("collision_trace_flag")) if bs else "NONE"
    ds = bool(bs.get_editor_property("double_sided_geometry")) if bs else False
    ag = bs.get_editor_property("agg_geom") if bs else None
    n_simple = 0
    if ag:
        for f in ("box_elems", "sphere_elems", "sphyl_elems", "convex_elems"):
            try:
                n_simple += len(ag.get_editor_property(f))
            except Exception:
                pass
    ns = sm.get_editor_property("nanite_settings")
    nanite_on = bool(ns.enabled) if ns else False
    fb_pct = float(ns.fallback_percent_triangles) if ns else 0.0
    tris = sm.get_num_triangles(0) if hasattr(sm, "get_num_triangles") else -1
    # Check per-section collision flags on LOD 0!
    n_sec = sm.get_num_sections(0) if hasattr(sm, "get_num_sections") else 0
    sec_coll_disabled = []
    for si in range(n_sec):
        try:
            en = mesh_sub.is_section_collision_enabled(sm, 0, si)
            if not en:
                sec_coll_disabled.append(si)
        except Exception:
            pass
    b = sm.get_bounding_box()
    sz = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    info = {
        "path": p, "tf": tf, "double_sided": ds, "n_simple": n_simple, "nanite": nanite_on,
        "fb_pct": round(fb_pct, 3), "lod0_tris": tris, "size_cm": sz,
        "n_sections": n_sec, "sec_coll_disabled": sec_coll_disabled,
    }
    mesh_cache[p] = info
    return info

# 1) Inspect EVERY component with a StaticMesh (StaticMeshActor, HISM, ISM, PCG, Blueprint!)
all_comp_rows = []
broken_sweep = []
sec_disabled_meshes = []
pawn_unblocked = []
no_coll_wood_or_struct = []

for a in actors:
    lbl = a.get_actor_label()
    acls = a.get_class().get_name()
    for comp in a.get_components_by_class(u.StaticMeshComponent):
        sm = comp.static_mesh
        if not sm:
            continue
        ce = str(comp.get_collision_enabled())
        prof = str(comp.get_collision_profile_name())
        pawn_resp = str(comp.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN))
        obj_type = str(comp.get_collision_object_type())
        mi = inspect_sm(sm)
        uses_complex = "USE_COMPLEX_AS_SIMPLE" in mi["tf"]
        has_simple = mi["n_simple"] > 0
        is_no_coll = "NO_COLLISION" in ce
        b_sweep = (not is_no_coll) and (not uses_complex) and (not has_simple)
        p_unblk = (not is_no_coll) and ("BLOCK" not in pawn_resp)
        cnt = comp.get_instance_count() if isinstance(comp, u.InstancedStaticMeshComponent) else 1
        row = {
            "actor": lbl, "class": acls, "comp": comp.get_name(), "inst_count": cnt,
            "mesh": sm.get_name(), "mesh_path": mi["path"],
            "ce": ce, "prof": prof, "pawn_resp": pawn_resp, "obj_type": obj_type,
            "tf": mi["tf"], "double_sided": mi["double_sided"], "n_simple": mi["n_simple"],
            "sec_coll_disabled": mi["sec_coll_disabled"], "size_cm": mi["size_cm"],
            "broken_sweep": b_sweep, "pawn_unblocked": p_unblk,
        }
        all_comp_rows.append(row)
        if b_sweep:
            broken_sweep.append(row)
        if p_unblk:
            pawn_unblocked.append(row)
        if mi["sec_coll_disabled"]:
            sec_disabled_meshes.append(row)
        if is_no_coll:
            tok = (lbl + " " + sm.get_name()).lower()
            if max(mi["size_cm"]) > 50.0 and not any(w in tok for w in (
                "water", "lake", "rubble", "chip", "grass", "moss", "fern", "stal", "decal",
                "fog", "rope", "bucket", "bowl", "spoon", "tankard", "scroll", "pelt", "hammer",
                "mallet", "shovel", "prybar", "pickaxe", "crystal", "flame", "ballast", "spoil",
                "offcut", "plank", "spike", "chain", "tools", "shrub", "hazel", "rock", "slab",
                "aura", "vfx"
            )):
                no_coll_wood_or_struct.append(row)

# 2) REAL Player Capsule Sweep (R=42, HH=96, trace_complex=False!) & Thin Line Trace across ALL 4 ROOMS!
#    Use ObjectTypeQuery WorldStatic & WorldDynamic (matches Player Pawn collision profile!)
obj_types = [u.ObjectTypeQuery.OBJECT_TYPE_QUERY1, u.ObjectTypeQuery.OBJECT_TYPE_QUERY2]  # WorldStatic, WorldDynamic
def run_probe(name, p0, p1, mode="capsule", rad=42.0, hh=96.0):
    s, e = u.Vector(*p0), u.Vector(*p1)
    if mode == "capsule":
        hs = u.SystemLibrary.capsule_trace_single_for_objects(
            world, s, e, rad, hh, obj_types, False, [], u.DrawDebugTrace.NONE, True
        )
        hc = u.SystemLibrary.capsule_trace_single_for_objects(
            world, s, e, rad, hh, obj_types, True, [], u.DrawDebugTrace.NONE, True
        )
    else:
        hs = u.SystemLibrary.line_trace_single_for_objects(
            world, s, e, obj_types, False, [], u.DrawDebugTrace.NONE, True
        )
        hc = u.SystemLibrary.line_trace_single_for_objects(
            world, s, e, obj_types, True, [], u.DrawDebugTrace.NONE, True
        )
    def fmt(h):
        if not h:
            return None
        t = h.to_tuple()
        # (blocking_hit, initial_overlap, time, distance, location, impact_point, normal, impact_normal, phys_mat, hit_actor, hit_comp, ...)
        act = t[9].get_actor_label() if t[9] else "None"
        comp = t[10].get_name() if t[10] else "None"
        pt = [round(t[5].x, 1), round(t[5].y, 1), round(t[5].z, 1)]
        return {"hit": bool(t[0]), "init_ov": bool(t[1]), "actor": act, "comp": comp, "pt": pt}
    res = {"name": name, "mode": mode, "simple": fmt(hs), "complex": fmt(hc)}
    print(f"PROBE {name:36s} [{mode:7s}] | simple={res['simple']} | complex={res['complex']}")
    return res

probes = [
    # --- ROOM 5: MINE BOSS ARENA (R12) ---
    ("R12_NorthApproach_PostW",   (5550, -13180, -210), (5120, -13180, -210), "capsule", 38, 88),
    ("R12_NorthApproach_PostE",   (5550, -13180, -210), (5980, -13180, -210), "capsule", 38, 88),
    ("R12_NorthArch_JambW",       (5550, -13790, -220), (5120, -13790, -220), "capsule", 38, 88),
    ("R12_ArenaCenter_Floor",     (5550, -16350, -240), (5550, -16350, -520), "capsule", 38, 88),
    ("R12_Pillar_NW",             (4850, -15330, -280), (4350, -15330, -280), "capsule", 38, 88),
    ("R12_Pillar_NE",             (6250, -15330, -280), (6750, -15330, -280), "capsule", 38, 88),
    ("R12_Pillar_SW",             (4850, -17370, -280), (4350, -17370, -280), "capsule", 38, 88),
    ("R12_Pillar_SE",             (6250, -17370, -280), (6750, -17370, -280), "capsule", 38, 88),
    ("R12_BossDais_Floor",        (5550, -17820, -200), (5550, -17820, -480), "capsule", 38, 88),
    ("R12_SouthMonolith_Face",    (5550, -18150, -220), (5550, -18800, -220), "capsule", 38, 88),
    ("R12_RuinedCrusherWheel",    (4920, -17950, -220), (4920, -18550, -220), "capsule", 38, 88),
    ("R12_WestPerimeterCurb",     (3880, -16350, -310), (3420, -16350, -310), "capsule", 38, 88),
    ("R12_RewardPortcullisGate",  (6420, -18400, -160), (6420, -18880, -160), "capsule", 38, 88),
    ("R12_RewardGate_JumpOver",   (6420, -18400,  -95), (6420, -18880,  -95), "capsule", 38, 88),
    ("R12_RewardGate_BypassL",    (6120, -18400, -240), (6120, -18880, -240), "capsule", 38, 88),
    ("R12_RewardGate_BypassR",    (6740, -18400, -240), (6740, -18880, -240), "capsule", 38, 88),
    ("R12_R11Gate_WalkThrough",   (5550, -12250, -245), (5550, -12900, -245), "capsule", 38, 88),
    ("R12_RewardVault_Floor",     (6445, -19120, -200), (6445, -19120, -480), "capsule", 38, 88),
    ("R12_RewardVault_Chest",     (6445, -19180, -240), (6445, -19680, -240), "capsule", 38, 88),
    ("R12_Vault_NWBulkhead",      (6360, -19040, -240), (5900, -19040, -240), "capsule", 38, 88),
    ("R12_Vault_SouthNicheWall",  (6445, -19760, -240), (6445, -20180, -240), "capsule", 38, 88),
    ("R12_Vault_WestDadoWall",    (6240, -19540, -240), (5760, -19540, -240), "capsule", 38, 88),
    # --- ROOM 4: MINE ROOM 02 (R11) ---
    ("R11_NorthDrift_PostW",      (5550, -7820, 120),  (5100, -7820, 120),  "capsule", 38, 88),
    ("R11_NorthDrift_PostE",      (5550, -7820, 120),  (6000, -7820, 120),  "capsule", 38, 88),
    ("R11_NorthTerrace_Deck",     (5550, -8700, 140),  (5550, -8700, -80),  "capsule", 38, 88),
    ("R11_NorthTerrace_NE_Wing",  (7350, -8750, 140),  (7350, -8750, -80),  "capsule", 38, 88),
    ("R11_NorthTerrace_NW_Wing",  (3680, -8750, 140),  (3680, -8750, -80),  "capsule", 38, 88),
    ("R11_NorthTerrace_RailW",    (4550, -8780, 96),   (4550, -9180, 96),   "capsule", 38, 88),
    ("R11_NorthTerrace_RailE",    (6500, -8780, 96),   (6500, -9180, 96),   "capsule", 38, 88),
    ("R11_GrandStairs_Mid",       (5550, -9300, 100),  (5550, -9300, -340), "capsule", 38, 88),
    ("R11_WestCatwalk_Deck",      (3720, -10200, 140), (3720, -10200, -80), "capsule", 38, 88),
    ("R11_WestCatwalk_Rail",      (3740, -10200, 96),  (4200, -10200, 96),  "capsule", 38, 88),
    ("R11_WestCatwalk_UnderPost", (4180, -10380, -220),(3780, -10380, -220),"capsule", 38, 88),
    ("R11_MidWestStairs_Mid",     (4280, -9610, 40),   (4280, -9610, -340), "capsule", 38, 88),
    ("R11_DoubleDrumWinch",       (3920, -10550, 96),  (3520, -10550, 96),  "capsule", 38, 88),
    ("R11_EastRamp_UpperDeck",    (7350, -9500, 80),   (7350, -9500, -250), "capsule", 38, 88),
    ("R11_EastRamp_RailW",        (7350, -9500, 10),   (6900, -9500, 10),   "capsule", 38, 88),
    ("R11_OreBunkerHopper",       (7200, -10350, -84), (7680, -10350, -84), "capsule", 38, 88),
    ("R11_HoistGantry_NW_Pier",   (5150, -10000, -240),(4700, -10000, -240),"capsule", 38, 88),
    ("R11_HoistGantry_NE_Pier",   (5950, -10000, -240),(6400, -10000, -240),"capsule", 38, 88),
    ("R11_HoistGantry_SW_Pier",   (5150, -11100, -240),(4700, -11100, -240),"capsule", 38, 88),
    ("R11_HoistGantry_SE_Pier",   (5950, -11100, -240),(6400, -11100, -240),"capsule", 38, 88),
    ("R11_TippedCartW",           (4880, -10660, -270),(4400, -10660, -270),"capsule", 38, 88),
    ("R11_CartSouth",             (5800, -11480, -250),(6250, -11480, -250),"capsule", 38, 88),
    ("R11_DeepCore_PortalJambW",  (5550, -12520, -240),(5150, -12520, -240),"capsule", 38, 88),
    # --- ROOM 3: MINE ROOM 01 (R10) ---
    ("R10_AditTimber_WallW",      (5550, -4550, 140),  (5150, -4550, 140),  "capsule", 38, 88),
    ("R10_AditTimber_WallE",      (5550, -4550, 140),  (5950, -4550, 140),  "capsule", 38, 88),
    ("R10_WestMezzanine_Deck",    (4680, -5800, 320),  (4680, -5800, 120),  "capsule", 38, 88),
    ("R10_WestMezzanine_Rail",    (4720, -5800, 276),  (5150, -5800, 276),  "capsule", 38, 88),
    ("R10_OreChuteHoist",         (5200, -6100, 276),  (4820, -6100, 276),  "capsule", 38, 88),
    ("R10_EastDrift_Barricade",   (6350, -6100, 120),  (6900, -6100, 120),  "capsule", 38, 88),
    ("R10_East_ShoringProp_00",   (6300, -5527, 120),  (6680, -5527, 120),  "capsule", 38, 88),
    ("R10_LogPile_SE",            (5700, -6879, 80),   (6180, -6879, 80),   "capsule", 38, 88),
    ("R10_Nook_WorkTable",        (6000, -5050, 90),   (6450, -5050, 90),   "capsule", 38, 88),
    ("R10_Nook_StepLadder",       (6250, -5022, 120),  (6600, -5022, 120),  "capsule", 38, 88),
    ("R10_Adit_Crate",            (5520, -4522, 90),   (5820, -4522, 90),   "capsule", 38, 88),
    # --- ROOM 2: SPLIT ROOM (R9) ---
    ("R9_Mine_TimberPortalW",     (5550, -3950, 140),  (5200, -3950, 140),  "capsule", 38, 88),
    ("R9_Wayfinder_Signpost",     (5300, -2450, 140),  (5780, -2450, 140),  "capsule", 38, 88),
    # --- ROOM 1: CAMP (R8) ---
    ("R8_Tent1_Structure",        (1650, -200, 280),   (1650, -700, 280),   "capsule", 38, 88),
    ("R8_Tent2_Structure",        (1950, 180, 280),    (1950, 700, 280),    "capsule", 38, 88),
    ("R8_Workbench",              (1650, -360, 280),   (1650, -640, 280),   "capsule", 38, 88),
    ("R8_Camp_RoastSupports",     (1280, 345, 220),    (1680, 345, 220),    "capsule", 38, 88),
]

probe_results = [run_probe(*p) for p in probes]

# Also check if ANY StaticMeshComponent or HISM in MineRoom01/02 has zero collision triangles or disabled sections
report = {
    "total_mesh_components": len(all_comp_rows),
    "broken_sweep_count": len(broken_sweep),
    "pawn_unblocked_count": len(pawn_unblocked),
    "sec_disabled_count": len(sec_disabled_meshes),
    "no_coll_wood_or_struct_count": len(no_coll_wood_or_struct),
    "broken_sweep": broken_sweep,
    "pawn_unblocked": pawn_unblocked,
    "sec_disabled_meshes": sec_disabled_meshes,
    "no_coll_wood_or_struct": no_coll_wood_or_struct,
    "probes": probe_results,
    "all_components": all_comp_rows,
}
OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"DEEP_AUDIT_SUMMARY comps={len(all_comp_rows)} broken_sweep={len(broken_sweep)} pawn_unblocked={len(pawn_unblocked)} sec_disabled={len(sec_disabled_meshes)} no_coll_struct={len(no_coll_wood_or_struct)}")
for r in broken_sweep:
    print("  BROKEN_SWEEP:", r["actor"], r["mesh"], r["tf"], "simp=", r["n_simple"], "ce=", r["ce"])
for r in pawn_unblocked:
    print("  PAWN_UNBLK:", r["actor"], r["mesh"], r["prof"], r["pawn_resp"])
for r in sec_disabled_meshes:
    print("  SEC_DISABLED:", r["actor"], r["mesh"], r["sec_coll_disabled"])
for r in no_coll_wood_or_struct:
    print("  NO_COLL:", r["actor"], r["mesh"], r["size_cm"])
print("DEEP_COLLISION_AUDIT_DONE")
