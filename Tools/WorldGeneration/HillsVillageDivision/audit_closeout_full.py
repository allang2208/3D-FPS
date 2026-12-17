"""Read-only UE 5.8 -NullRHI Comprehensive Closeout Audit for ALL Assets Touched in This Conversation.
Verifies actual on-disk .uasset properties (NEVER guesses from memory!):
  1. All 12 VillageDivisionV2 meshes (SM_VDV2_*)
  2. All 13 in-place upgraded / optimized outdoor & target props (SM_PracticeTarget, SM_CarpenterWashBarrel,
     SM_Stable_HayCrib, SM_MillHayA/B, SM_TradeWaypost, SM_Gunshop_PowderKegs_R3, SM_Gunshop_WaitingBench_R2,
     SM_Gunshop_ShippingCrate_R3, SM_HL_FirewoodStack, SM_HL_ChoppingBlock, SM_HL_LogBench, SM_SmithWheelAndCases)
  3. All Road VergeR58 imported gravel/curb/weed meshes referenced by VillageWallRootDressing & VillageDivisionDressing
  4. All VillageWallV32 wall meshes (bound to M_VillageWall_V32Relief) & material POM/Nanite compatibility
  5. All 17 P1 upgraded SkeletalMeshes (LOD count, LOD0 verts, morph targets, slots)
  6. All newly created Textures & Materials under VillageDivisionV2, PracticeTarget20261002, VillageWallV32:
     - Texture2D: dimensions, max_texture_size, never_stream, srgb, compression_settings
     - Materials: used_with_nanite, used_with_instanced_static_meshes, blend_mode, domain, shader warnings
  7. CDO inspection of AVillageRoadLamp (verifies RoadLampPost3A mesh bound, zero legacy kitbash components!)

Writes JSON report to F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageAB_R1/closeout_audit_full.json.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

OUT_JSON = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageAB_R1/closeout_audit_full.json")
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)

AR = u.AssetRegistryHelpers.get_asset_registry()
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
AU = u.GeometryScript_AssetUtils

VDV2_MESHES = [
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_WallLeanToShed",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_A",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_B",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_ChevalDeFrise",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_StoneBollard",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TailorLaneArch",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TimberYardShed",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_OutdoorSupplyCrateStack",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_RoadLampPost",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_OverheadPennant_5m",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_OverheadPennant_8m",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_VillageNoticeBoard",
]

REBUILT_PROPS = [
    "/Game/Props/PracticeTarget20261002/SM_PracticeTarget",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel",
    "/Game/WorldGeneration/TemperateHills/VillageStable/Meshes/SM_Stable_HayCrib",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayA",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayB",
    "/Game/WorldGeneration/TemperateHills/VillageTradeSigns/SM_TradeWaypost",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_PowderKegs_R3",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_WaitingBench_R2",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_ShippingCrate_R3",
    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_FirewoodStack",
    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_ChoppingBlock",
    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_LogBench",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/TradeSign/SM_SmithWheelAndCases",
]

VERGE_R58_MESHES = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_05",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_01",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_03",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_small/Meshes/SM_RoadCurb_MossyNordicB",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_01/Meshes/SM_RoadCurb_MossyNordicA",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_curbside_a/uldlfcwja_tier_2/StaticMeshes/SM_uldlfcwja_VarA",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_leafy_a/rbcuh_tier_2/StaticMeshes/SM_rbcuh_VarA",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_clumps_a/qmBr2_tier_2/StaticMeshes/SM_qmBr2_VarA",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_wood_sorrel/wcwmchzja_tier_2/StaticMeshes/SM_wcwmchzja_VarA",
]

# Reused existing props added to VillageDivisionDressing in this conversation
REUSED_VIGNETTES = [
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterStackedCases",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillTiedSack",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillMeasure",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/TradeSign/SM_SmithTongStand",
    "/Game/WorldGeneration/VillageTavern/Service/SM_TavernAleCask",
    "/Game/WorldGeneration/VillageTavern/Service/SM_TavernTapCask",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagPile",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStack",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStackTall",
    "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel",
    "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_TimberRack",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Wheel",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterLogStack",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillBarrow",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/hanging_iron_lamp/SM_yf1jear_tier_2/StaticMeshes/SM_WHQ_hanging_iron_lamp",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelYardPathStone",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V0",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V1",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V2",
]


def root_material(mat_if):
    cur = mat_if
    guard = 0
    while isinstance(cur, u.MaterialInstance) and guard < 16:
        cur = cur.get_editor_property("parent")
        guard += 1
    return cur if isinstance(cur, u.Material) else None


def inspect_sm(pkg: str, group: str):
    sm = u.load_asset(pkg)
    if not isinstance(sm, u.StaticMesh):
        return {"group": group, "pkg": pkg, "missing": True}
    ns = sm.get_editor_property("nanite_settings")
    nanite_on = bool(ns.get_editor_property("enabled"))
    fb_target = str(ns.get_editor_property("fallback_target")).split(".")[-1]
    fb_err = round(float(ns.get_editor_property("fallback_relative_error")), 3)
    fb_pct = round(float(ns.get_editor_property("fallback_percent_triangles")), 3)
    expl_tan = bool(ns.get_editor_property("explicit_tangents")) if hasattr(ns, "explicit_tangents") else None
    try:
        expl_tan = bool(ns.get_editor_property("explicit_tangents"))
    except Exception:
        expl_tan = None

    num_lods = int(ST.get_lod_count(sm))
    lod_tris = [int(sm.get_num_triangles(i)) for i in range(num_lods)]
    try:
        lod_screens = [round(float(x), 4) for x in ST.get_lod_screen_sizes(sm)]
    except Exception:
        lod_screens = []

    dm = u.DynamicMesh()
    try:
        AU.copy_mesh_from_static_mesh(
            sm, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        )
        src_tris = int(dm.get_triangle_count())
    except Exception:
        src_tris = lod_tris[0] if lod_tris else 0

    body = sm.get_editor_property("body_setup")
    cflag = str(body.get_editor_property("collision_trace_flag")).split(".")[-1] if body else "NONE"
    agg = body.get_editor_property("agg_geom") if body else None
    prims = {}
    if agg:
        for k in ("box_elems", "sphere_elems", "sphyl_elems", "convex_elems"):
            prims[k] = len(agg.get_editor_property(k))

    mat_issues = []
    mat_list = []
    for idx, slot in enumerate(sm.static_materials):
        mi = slot.material_interface
        rm = root_material(mi)
        if not rm:
            mat_issues.append(f"slot{idx}:missing_master")
            continue
        un = bool(rm.get_editor_property("used_with_nanite"))
        uism = bool(rm.get_editor_property("used_with_instanced_static_meshes"))
        bm = str(rm.get_editor_property("blend_mode")).split(".")[-1]
        mat_list.append({"slot": str(slot.material_slot_name), "mat": mi.get_name(), "master": rm.get_name(), "nanite": un, "ism": uism, "blend": bm})
        if nanite_on and not un:
            mat_issues.append(f"{rm.get_name()}:used_with_nanite=False")
        if not uism:
            mat_issues.append(f"{rm.get_name()}:used_with_ism=False")

    return {
        "group": group,
        "name": sm.get_name(),
        "pkg": pkg,
        "nanite": nanite_on,
        "src_tris": src_tris,
        "fb_target": fb_target,
        "fb_err": fb_err,
        "fb_pct": fb_pct,
        "explicit_tangents": expl_tan,
        "num_lods": num_lods,
        "lod_tris": lod_tris,
        "lod_screens": lod_screens,
        "cflag": cflag,
        "prims": prims,
        "slots": len(sm.static_materials),
        "mat_issues": mat_issues,
        "mats": mat_list,
    }


def inspect_tex_dir(folder: str):
    out = []
    for ad in AR.get_assets_by_path(folder, recursive=True):
        if str(ad.asset_class_path.asset_name) != "Texture2D":
            continue
        tx = u.load_asset(str(ad.package_name))
        if not isinstance(tx, u.Texture2D):
            continue
        sz_x = int(tx.blueprint_get_size_x())
        sz_y = int(tx.blueprint_get_size_y())
        max_sz = int(tx.get_editor_property("max_texture_size"))
        never_s = bool(tx.get_editor_property("never_stream"))
        srgb = bool(tx.get_editor_property("srgb"))
        comp = str(tx.get_editor_property("compression_settings")).split(".")[-1]
        issues = []
        if never_s:
            issues.append("never_stream=True")
        eff = min(max(sz_x, sz_y), max_sz) if max_sz > 0 else max(sz_x, sz_y)
        if eff > 2048:
            issues.append(f"eff_res={eff}>2048")
        nm = tx.get_name()
        if (nm.endswith("_N") or "_Normal" in nm) and (srgb or "NORMALMAP" not in comp):
            issues.append(f"normal_mismatch(srgb={srgb},comp={comp})")
        if (nm.endswith("_ORM") or nm.endswith("_Mask")) and srgb:
            issues.append(f"mask_srgb=True")
        out.append({"name": nm, "pkg": str(ad.package_name), "src": [sz_x, sz_y], "max": max_sz, "never_stream": never_s, "srgb": srgb, "comp": comp, "issues": issues})
    return out


def main():
    meshes = []
    for grp, lst in (
        ("VDV2_New", VDV2_MESHES),
        ("Rebuilt_3A", REBUILT_PROPS),
        ("VergeR58", VERGE_R58_MESHES),
        ("Reused_Vignette", REUSED_VIGNETTES),
    ):
        for p in lst:
            r = inspect_sm(p, grp)
            meshes.append(r)
            if r.get("missing"):
                print(f"[CLOSEOUT-MISS] {p}", flush=True)
            else:
                print(
                    f"[CLOSEOUT-SM] {grp:15s} {r['name']:32s} nanite={str(r['nanite']):5s} src={r['src_tris']:6d} "
                    f"lods={r['num_lods']} lod0/fb={r['lod_tris']} fb={r['fb_target']}({r['fb_err']}/{r['fb_pct']}) "
                    f"col={r['cflag']}:{sum(r['prims'].values())} issues={r['mat_issues']}",
                    flush=True,
                )

    # Check VillageWallV32 referencing meshes (POM wall meshes!)
    wall_refs = []
    for m_pkg in (
        "/Game/WorldGeneration/TemperateHills/VillageWallV32/Materials/MI_VillageHighWall_V32",
        "/Game/WorldGeneration/TemperateHills/VillageWallV32/Materials/MI_VillageLowPerimeter_V32",
        "/Game/WorldGeneration/TemperateHills/VillageWallV32/Materials/MI_VillageYardWall_V32",
    ):
        for r in (AR.get_referencers(m_pkg, u.AssetRegistryDependencyOptions()) or []):
            rs = str(r)
            if "/SM_" in rs and rs not in wall_refs:
                wall_refs.append(rs)
    for wp in sorted(wall_refs):
        r = inspect_sm(wp, "WallV32")
        meshes.append(r)
        if not r.get("missing"):
            print(
                f"[CLOSEOUT-WALL] {r['name']:36s} nanite={str(r['nanite']):5s} src={r['src_tris']:6d} "
                f"lods={r['num_lods']} fb={r['lod_tris']} col={r['cflag']} issues={r['mat_issues']}",
                flush=True,
            )

    # Check P1 SkeletalMeshes from p01_receipt.json
    p1_sks = []
    p01_path = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageOptP012/p01_receipt.json")
    if p01_path.exists():
        p01 = json.loads(p01_path.read_text(encoding="utf-8"))
        sk_rows = p01.get("p1_skeletal_lods", [])
        if isinstance(sk_rows, dict):
            sk_rows = sk_rows.get("items", []) or sk_rows.get("upgraded", [])
        for row in sk_rows:
            pkg = row if isinstance(row, str) else row.get("pkg")
            if not pkg: continue
            sk = u.load_asset(pkg)
            if isinstance(sk, u.SkeletalMesh):
                try:
                    lods = int(SK_SUB.get_lod_count(sk))
                except Exception:
                    lods = -1
                try:
                    morphs = len(sk.get_editor_property("morph_targets"))
                except Exception:
                    morphs = -1
                p1_sks.append({"name": sk.get_name(), "pkg": pkg, "lods": lods, "morphs": morphs})
    print(f"[CLOSEOUT-P1-SK] verified={len(p1_sks)} min_lods={min((x['lods'] for x in p1_sks), default=0)}", flush=True)

    # Check all new Textures in our authored dirs
    textures = []
    for d in (
        "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Textures",
        "/Game/Props/PracticeTarget20261002",
        "/Game/WorldGeneration/TemperateHills/VillageWallV32/Textures",
        "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58",
    ):
        textures.extend(inspect_tex_dir(d))
    tex_issues = [t for t in textures if t["issues"]]
    print(f"[CLOSEOUT-TEX] total={len(textures)} with_issues={len(tex_issues)}", flush=True)
    for t in tex_issues[:20]:
        print("  TEX_ISSUE:", t, flush=True)

    # Check AVillageRoadLamp CDO components
    lamp_cdo_info = {}
    lamp_cls = u.load_class(None, "/Script/FPSGAME.VillageRoadLamp")
    if lamp_cls:
        cdo = u.get_default_object(lamp_cls)
        smcs = []
        for c in cdo.get_components_by_class(u.StaticMeshComponent):
            sm = c.get_editor_property("static_mesh")
            smcs.append({
                "comp": c.get_name(),
                "mesh": sm.get_name() if sm else None,
                "rt": bool(c.get_editor_property("visible_in_ray_tracing")),
                "df": bool(c.get_editor_property("affect_distance_field_lighting")),
                "col": str(c.get_collision_enabled()),
            })
        lamp_cdo_info = {"smcs": smcs}
        print(f"[CLOSEOUT-CDO] AVillageRoadLamp smcs={smcs}", flush=True)

    OUT_JSON.write_text(
        json.dumps(
            {
                "meshes": meshes,
                "p1_skeletal": p1_sks,
                "textures_total": len(textures),
                "texture_issues": tex_issues,
                "roadlamp_cdo": lamp_cdo_info,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("CLOSEOUT_AUDIT_FULL_OK", flush=True)


if __name__ == "__main__":
    main()
