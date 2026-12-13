import json
import os
import traceback
import unreal

REPORT_PATH = r"D:\FPS3D\FPSGAME\Work\MimicCaller\verify_mimic_caller_report.json"
HOSTS_JSON = r"D:\FPS3D\FPSGAME\Content\ColdSteelData\mimic_caller_hosts.json"
RIG_JSON = r"D:\FPS3D\FPSGAME\Content\ColdSteelData\mimic_caller_disguise_rig.json"
MAP_PATH = "/Game/GameMaps/Design/L_QuarryCavern_Subject"


def inspect_static_mesh(pkg_path):
    sm = unreal.EditorAssetLibrary.load_asset(pkg_path)
    if not sm:
        return {"path": pkg_path, "loaded": False}
    ns = sm.get_editor_property("nanite_settings")
    nanite_on = bool(ns.get_editor_property("enabled"))
    fallback_pct = float(ns.get_editor_property("fallback_percent_triangles"))
    num_lods = int(sm.get_num_lods())
    lod_tris = []
    for i in range(num_lods):
        try:
            lod_tris.append(int(unreal.EditorStaticMeshLibrary.get_number_verts(sm, i)))
        except Exception:
            lod_tris.append(-1)
    # Try getting polygon/triangle count via StaticMeshEditorSubsystem
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    lod_polys = []
    if sub:
        for i in range(num_lods):
            try:
                lod_polys.append(int(sub.get_number_triangles(sm, i)))
            except Exception:
                lod_polys.append(-1)
    bs = sm.get_editor_property("body_setup")
    trace_flag = str(bs.get_editor_property("collision_trace_flag")) if bs else "NONE"
    convex_count = -1
    simple_count = -1
    if sub:
        try:
            convex_count = int(sub.get_convex_collision_count(sm))
            simple_count = int(sub.get_simple_collision_count(sm))
        except Exception:
            pass
    mats = []
    for slot in sm.get_editor_property("static_materials"):
        mi = slot.get_editor_property("material_interface")
        m_info = {"slot": str(slot.get_editor_property("material_slot_name")), "mat": mi.get_path_name() if mi else None}
        if mi:
            base = mi
            try:
                while isinstance(base, unreal.MaterialInstance) and base.get_editor_property("parent"):
                    base = base.get_editor_property("parent")
                m_info["base"] = base.get_path_name()
                if isinstance(base, unreal.Material):
                    m_info["used_with_nanite"] = bool(base.get_editor_property("used_with_nanite"))
                    m_info["blend_mode"] = str(base.get_editor_property("blend_mode"))
            except Exception as e:
                m_info["mat_err"] = str(e)
        mats.append(m_info)
    return {
        "path": pkg_path,
        "loaded": True,
        "nanite_enabled": nanite_on,
        "fallback_percent_triangles": round(fallback_pct, 3),
        "num_lods": num_lods,
        "lod_tris": lod_polys if lod_polys else lod_tris,
        "collision_trace_flag": trace_flag,
        "convex_count": convex_count,
        "simple_count": simple_count,
        "materials": mats,
    }


def run_asset_audit():
    hosts = json.load(open(HOSTS_JSON, "r", encoding="utf-8"))["hosts"]
    res = {"grotto_meshes": [], "disguise_and_props": [], "animations": [], "materials": [], "problems": []}

    for h in hosts:
        code, side = h["room"], h["side"]
        for role, expect_nanite in (("shell", True), ("terrain", False), ("dressing", True)):
            info = inspect_static_mesh(h[role])
            info["variant"] = f"{code}_{side}"
            info["role"] = role
            res["grotto_meshes"].append(info)
            if not info.get("loaded"):
                res["problems"].append(f"Missing grotto mesh: {h[role]}")
                continue
            if info["nanite_enabled"] != expect_nanite:
                res["problems"].append(f"{code}_{side}_{role} nanite={info['nanite_enabled']} expected={expect_nanite}")
            if expect_nanite:
                for m in info["materials"]:
                    if m.get("used_with_nanite") is False:
                        res["problems"].append(f"{code}_{side}_{role} mat {m.get('base')} used_with_nanite=False")
            if "COMPLEX_AS_SIMPLE" not in info["collision_trace_flag"]:
                res["problems"].append(f"{code}_{side}_{role} collision={info['collision_trace_flag']}")

    # Prop static meshes (purple back-crystal cluster, limbs, ground rope & kerosene lantern intentionally retired from runtime)
    prop_checks = [
        ("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes/SM_CAV_MimicCaller_CharredRemains", None, 1),
        ("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes/SM_MimicCaller_HallucinationEyes", False, 1),
    ]
    unique_anchor_meshes = sorted({pa["mesh"] for h in hosts for pa in h.get("prop_anchors", [])})
    for mpath in unique_anchor_meshes:
        if "SM_Prop_Lantern" in mpath or "SM_Prop_Rope" in mpath:
            res["problems"].append(f"Retired prop still present in mimic_caller_hosts.json: {mpath}")
        prop_checks.append((mpath, None, 1))
    if not unique_anchor_meshes:
        res["problems"].append("No rock/rubble prop_anchors found in mimic_caller_hosts.json")
    for path, expect_nanite, min_lods in prop_checks:
        info = inspect_static_mesh(path)
        res["disguise_and_props"].append(info)
        if not info.get("loaded"):
            res["problems"].append(f"Missing prop mesh: {path}")
            continue
        if expect_nanite is not None and info["nanite_enabled"] != expect_nanite:
            res["problems"].append(f"{path} nanite={info['nanite_enabled']} expected={expect_nanite}")
        if info["num_lods"] < min_lods:
            res["problems"].append(f"{path} num_lods={info['num_lods']} < {min_lods}")
        if info["nanite_enabled"]:
            for m in info["materials"]:
                if m.get("used_with_nanite") is False:
                    res["problems"].append(f"{path} mat {m.get('base')} used_with_nanite=False")

    # Animations (Observatory Female Researcher sitting/snap + pure SK_MimicSprite awaken/burn)
    anims = [
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Animations/A_MimicCaller_ResearcherHuddle",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Animations/A_MimicCaller_ResearcherSnap",
        "/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_DisguiseAwaken",
        "/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_BurnRetreat",
    ]
    for ap in anims:
        a = unreal.EditorAssetLibrary.load_asset(ap)
        if not a:
            res["animations"].append({"path": ap, "loaded": False})
            res["problems"].append(f"Missing anim: {ap}")
        else:
            skel = a.get_editor_property("skeleton")
            length = float(a.get_play_length())
            res["animations"].append({
                "path": ap,
                "loaded": True,
                "play_length": round(length, 3),
                "skeleton": skel.get_path_name() if skel else None,
            })
            if not skel or length <= 0.1:
                res["problems"].append(f"Invalid anim {ap}: skel={skel} len={length}")

    # Materials
    mats = [
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Materials/M_CAV_MimicCaller_Charred",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Materials/M_MimicCaller_HallucinationEyes",
    ]
    for mp in mats:
        m = unreal.EditorAssetLibrary.load_asset(mp)
        if not m:
            res["materials"].append({"path": mp, "loaded": False})
            res["problems"].append(f"Missing mat: {mp}")
        else:
            entry = {"path": mp, "loaded": True, "class": m.get_class().get_name()}
            res["materials"].append(entry)

    # Check Researcher disguise body/head/hair Groom + pure SK_MimicSprite + mutation VFX + 10 approved audio assets
    required_extra = [
        "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body",
        "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/SKM_Kaitlin_head_Customizable",
        "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_updo_braids",
        "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_updo_braids",
        "/Game/Monsters/MineZombies/MimicSprite/Meshes/SK_MimicSprite",
        "/Game/Skills/IceSpike/FrostV2/NS_FrostCrystalsV2",
        "/Game/Weapons/RiftSlash20260930/NS_RiftSlashMotes",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_WeakCry_01",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_WeakCry_06",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_CrystalFriction_Loop",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_Shriek",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_HallucinationWhisper_01",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_HallucinationWhisper_02",
    ]
    res["extra_loaded"] = {}
    for ep in required_extra:
        ok = unreal.EditorAssetLibrary.load_asset(ep) is not None
        res["extra_loaded"][ep] = ok
        if not ok:
            res["problems"].append(f"Missing required asset: {ep}")
    res["sk_mimic_sprite_loaded"] = res["extra_loaded"].get("/Game/Monsters/MineZombies/MimicSprite/Meshes/SK_MimicSprite", False)

    res["pass"] = len(res["problems"]) == 0
    return res


def run_pool_self_test():
    raw = unreal.DungeonEventSystemTools.run_attribute_check_and_pool_self_test()
    data = json.loads(raw)
    ok = (
        bool(data.get("soft_bounds_ok"))
        and bool(data.get("pool_ok"))
        and int(data.get("univ_dup_runs", 999)) == 0
        and int(data.get("excl_dup_runs", 999)) == 0
        and int(data.get("large_pool_dup_runs", 999)) == 0
        and int(data.get("mimic_caller_total", 0)) >= 225
    )
    return {"pass": ok, "data": data}


def run_dungeon_seed_audit():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    world = unreal.EditorLevelLibrary.get_editor_world()
    gen = None
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.MineCavernDungeonGenerator):
        gen = a
        break
    if not gen:
        return {"pass": False, "error": "AMineCavernDungeonGenerator not found in L_QuarryCavern_Subject"}

    batch_raw = gen.verify_seeds_batch_json(48200, 40)
    batch = json.loads(batch_raw)

    # Generate and run AuditMimicCallerJson across 30 seeds to verify natural spawn rate,
    # zero OBB overlaps, outward Left/Right enforcement, and live Chaos floor/headroom/boulder LOS.
    seeds_tested = 0
    eligible_seeds = 0
    active_seeds = 0
    total_eligible_rooms = 0
    total_branch_violations = 0
    total_outward_violations = 0
    total_obb_overlaps = 0
    failed_seeds = []
    active_details = []
    variant_hist = {}

    for seed in range(48200, 48230):
        ok_gen = gen.generate_with_seed(seed)
        audit_raw = gen.audit_mimic_caller_json()
        audit = json.loads(audit_raw)
        seeds_tested += 1
        elig = int(audit.get("eligible_count", 0))
        act = int(audit.get("active_count", 0))
        if elig > 0:
            eligible_seeds += 1
        total_eligible_rooms += elig
        total_branch_violations += int(audit.get("branch_violations", 0))
        total_outward_violations += int(audit.get("outward_violations", 0))
        total_obb_overlaps += int(audit.get("obb_overlaps", 0))
        if act > 0:
            active_seeds += 1
            key = f"{audit.get('active_room')}_{audit.get('active_side')}"
            variant_hist[key] = variant_hist.get(key, 0) + 1
            active_details.append(audit)
        if not ok_gen or not audit.get("pass"):
            failed_seeds.append({"seed": seed, "gen_ok": bool(ok_gen), "audit": audit})

    gen.clear_generated()

    ok = (
        int(batch.get("passed", 0)) == 40
        and int(batch.get("failed", 1)) == 0
        and int(batch.get("duplicate_small_rooms", 1)) == 0
        and total_branch_violations == 0
        and total_outward_violations == 0
        and total_obb_overlaps == 0
        and len(failed_seeds) == 0
        and active_seeds > 0
    )
    return {
        "pass": ok,
        "batch_40": {
            "passed": batch.get("passed"),
            "failed": batch.get("failed"),
            "duplicate_small_rooms": batch.get("duplicate_small_rooms"),
            "duplicate_theme_rooms": batch.get("duplicate_theme_rooms"),
            "avg_solve_ms": batch.get("avg_solve_ms"),
            "max_solve_ms": batch.get("max_solve_ms"),
        },
        "seeds_tested": seeds_tested,
        "eligible_seeds": eligible_seeds,
        "avg_eligible_rooms": round(total_eligible_rooms / max(1, seeds_tested), 2),
        "active_seeds": active_seeds,
        "natural_spawn_rate_pct": round(100.0 * active_seeds / max(1, seeds_tested), 1),
        "branch_violations": total_branch_violations,
        "outward_violations": total_outward_violations,
        "obb_overlaps": total_obb_overlaps,
        "variant_hist": variant_hist,
        "failed_seeds": failed_seeds,
        "active_samples": active_details[:6],
    }


def main():
    report = {"overall_pass": False}
    try:
        report["asset_audit"] = run_asset_audit()
        report["pool_self_test"] = run_pool_self_test()
        report["dungeon_audit"] = run_dungeon_seed_audit()
        report["overall_pass"] = (
            bool(report["asset_audit"]["pass"])
            and bool(report["pool_self_test"]["pass"])
            and bool(report["dungeon_audit"]["pass"])
        )
    except Exception as exc:
        report["exception"] = str(exc)
        report["traceback"] = traceback.format_exc()

    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    unreal.log(f"[MIMIC_QA] overall_pass={report['overall_pass']}")
    unreal.log(f"[MIMIC_QA] asset_audit_pass={report.get('asset_audit', {}).get('pass')} problems={len(report.get('asset_audit', {}).get('problems', []))}")
    unreal.log(f"[MIMIC_QA] pool_self_test_pass={report.get('pool_self_test', {}).get('pass')} mimic_caller_total={report.get('pool_self_test', {}).get('data', {}).get('mimic_caller_total')}")
    da = report.get("dungeon_audit", {})
    unreal.log(
        f"[MIMIC_QA] dungeon_audit_pass={da.get('pass')} seeds={da.get('seeds_tested')} "
        f"eligible_seeds={da.get('eligible_seeds')} active_seeds={da.get('active_seeds')} "
        f"obb_overlaps={da.get('obb_overlaps')} failed_seeds={len(da.get('failed_seeds', []))}"
    )
    if not report["overall_pass"]:
        unreal.log_error(f"[MIMIC_QA] FAILED! See {REPORT_PATH}")


if __name__ == "__main__":
    main()
