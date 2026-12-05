#!/usr/bin/env python3
"""Zero-LLM deterministic L0 validator for DSH Full Magic Numerical Audit outputs.

Validates <stage_dir>/outputs/:
  1. simulate_magic_balance.py   (valid Python simulation script, zero placeholders)
  2. magic_simulation_matrix.csv (100% 16-skill Base + Post-Spec 20pt coverage,
                                  DPH/DPC/CD/Cycle/SustainedDPS/BurstDPS/DPM/Toughness/TTK
                                  math self-consistency & baseline anchor checks)
  3. audit_findings.json         (100% 16-skill summaries, 100% 22-preflag triage,
                                  fact-anchored skill_id/spec_node_id findings,
                                  tier progression, element comparison, rotations,
                                  and Light Tier II sanctuaryDomain design budget)
  4. adjustment_plan.csv         (actionable tuning/fix rows linked to finding_id)
  5. AUDIT_REPORT.md             (complete Chinese executive report, zero placeholders)

Exit code: 0 = PASS, 1 = FAIL, 2 = config error.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

VALID_VERDICTS = {"healthy", "needs_minor_tuning", "needs_rebalance", "has_p0_bug"}
VALID_TRIAGE_STATUS = {"confirmed_bug", "confirmed_imbalance", "design_intentional", "false_positive"}
VALID_SEVERITIES = {"P0_Bug", "P1_SevereImbalance", "P2_Tuning", "P3_Polish"}
VALID_CATEGORIES = {
    "toughness_arg3_bug",
    "targeting_bug",
    "infinite_cd_loop",
    "uptime_overflow",
    "status_bug",
    "dph_outlier",
    "dps_outlier",
    "tier_inversion",
    "mana_economy",
    "scaling_anomaly",
    "formula_drift",
    "floor_bypass",
    "staff_hookup_gap",
    "occlusion_bug",
    "overload_inconsistency",
    "level_index_and_slot_drift",
    "spec_power_creep",
    "spec_trap_node",
    "other",
}
VALID_ACTIONS = {"adjust_json", "adjust_cpp", "adjust_cpp_and_json", "keep_monitor"}
VALID_PRIORITIES = {"P0", "P1", "P2", "P3"}
VALID_ACTION_LAYERS = {"json_only", "cpp_only", "cpp_and_json"}

REQUIRED_SIM_COLS = [
    "scenario_id",
    "skill_id",
    "school",
    "tier",
    "profile_id",
    "monster_id",
    "skill_level",
    "build_type",
    "spec_archetype",
    "spec_points_spent",
    "raw_dph",
    "mitigated_dph",
    "burst_dph_crit",
    "hits_per_cast_1t",
    "dpc_1t",
    "dpc_3t",
    "dpc_5t",
    "cast_commit_sec",
    "base_cd_sec",
    "effective_cd_sec",
    "effective_cycle_sec",
    "sustained_dps_1t",
    "sustained_dps_3t",
    "sustained_dps_5t",
    "burst_dps_3s",
    "burst_dps_5s",
    "gross_mp_cost",
    "net_mp_cost",
    "dpm_1t",
    "time_to_oom_sec",
    "uptime_ratio",
    "toughness_current",
    "toughness_if_fixed",
    "ttk_1t_sec",
    "heal_or_shield_per_cast",
    "notes",
]

REQUIRED_PLAN_COLS = [
    "plan_id",
    "finding_id",
    "priority",
    "action_layer",
    "source_file",
    "skill_id",
    "spec_node_id",
    "param_key",
    "current_value",
    "proposed_value",
    "expected_dph_delta",
    "expected_dps_delta",
    "reason",
    "needs_copy_sync",
]

FORBIDDEN_STRINGS = ("TODO", "TBD", "FIXME", "待补充", "待填写", "以下省略", "其余略", "此处略")


def parse_float(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null", "n/a", "-"):
        return None
    if s.lower() in ("inf", "infinity", "∞"):
        return float("inf")
    try:
        return float(s)
    except ValueError:
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate DSH Full Magic Numerical Audit outputs")
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--max-errors", type=int, default=35)
    args = parser.parse_args()

    stage_dir = Path(args.stage_dir).resolve()
    inputs_dir = stage_dir / "inputs"
    outputs_dir = stage_dir / "outputs"
    facts_path = inputs_dir / "magic_baseline_facts.json"

    if not facts_path.exists():
        print(f"MAGIC_AUDIT_VALIDATE: ERROR missing {facts_path}")
        return 2

    facts = json.loads(facts_path.read_text(encoding="utf-8-sig"))
    expected_skills: dict[str, dict[str, Any]] = facts["skills"]
    expected_skill_ids = set(expected_skills.keys())
    expected_preflags: dict[str, dict[str, Any]] = {p["flag_id"]: p for p in facts["preflags"]}
    expected_profiles = set(facts["player_profiles"].keys())
    expected_monsters = {m["id"] for m in facts["all_monsters"]}
    spec_nodes_by_skill: dict[str, set[str]] = {
        sid: {n["id"] for n in sk["specialization"]["nodes"]}
        for sid, sk in expected_skills.items()
    }
    all_spec_nodes: set[str] = set().union(*spec_nodes_by_skill.values())

    errors: list[str] = []

    def err(msg: str) -> None:
        errors.append(msg)

    sim_py_path = outputs_dir / "simulate_magic_balance.py"
    sim_csv_path = outputs_dir / "magic_simulation_matrix.csv"
    findings_path = outputs_dir / "audit_findings.json"
    plan_path = outputs_dir / "adjustment_plan.csv"
    report_path = outputs_dir / "AUDIT_REPORT.md"

    for p in (sim_py_path, sim_csv_path, findings_path, plan_path, report_path):
        if not p.exists() or p.stat().st_size == 0:
            err(f"Missing or empty required output: {p.relative_to(stage_dir).as_posix()}")

    if errors:
        for e in errors[: args.max_errors]:
            print(f"FAIL: {e}")
        print(f"MAGIC_AUDIT_VALIDATE: FAIL ({len(errors)} errors)")
        return 1

    # 1. Validate simulate_magic_balance.py
    py_txt = sim_py_path.read_text(encoding="utf-8-sig")
    py_lines = py_txt.splitlines()
    if len(py_lines) < 100:
        err(f"simulate_magic_balance.py too short ({len(py_lines)} lines, expected >= 100)")
    try:
        ast.parse(py_txt)
    except SyntaxError as exc:
        err(f"simulate_magic_balance.py syntax error: {exc}")
    if "magic_baseline_facts.json" not in py_txt:
        err("simulate_magic_balance.py must read inputs/magic_baseline_facts.json")
    for bad in FORBIDDEN_STRINGS:
        if bad in py_txt:
            err(f"simulate_magic_balance.py contains forbidden placeholder '{bad}'")

    # 2. Validate magic_simulation_matrix.csv
    sim_rows: list[dict[str, str]] = []
    try:
        with sim_csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            cols = reader.fieldnames or []
            missing_cols = [c for c in REQUIRED_SIM_COLS if c not in cols]
            if missing_cols:
                err(f"magic_simulation_matrix.csv missing required columns: {missing_cols}")
            else:
                sim_rows = list(reader)
    except Exception as exc:
        err(f"magic_simulation_matrix.csv read error: {exc}")

    if len(sim_rows) < 96:
        err(f"magic_simulation_matrix.csv has only {len(sim_rows)} rows (expected >= 96 covering all 16 skills Base + Post-Spec across profiles/monsters)")

    seen_scenarios: set[str] = set()
    base_skills_seen: set[str] = set()
    spec_skills_seen: set[str] = set()
    profiles_seen: set[str] = set()
    monsters_seen: set[str] = set()
    storm_domain_cores_seen: set[str] = set()
    p3_lv20_base_checked: set[str] = set()
    anchors_p3_lv20 = facts.get("base_sanity_anchors", {}).get("P3_Endgame_Lv30_SkillLv20", {})

    for idx, row in enumerate(sim_rows, start=2):
        sc_id = (row.get("scenario_id") or "").strip()
        sid = (row.get("skill_id") or "").strip()
        pid = (row.get("profile_id") or "").strip()
        mid = (row.get("monster_id") or "").strip()
        btype = (row.get("build_type") or "").strip()
        arch = (row.get("spec_archetype") or "").strip()

        if not sc_id:
            err(f"sim CSV row {idx}: empty scenario_id")
        elif sc_id in seen_scenarios:
            err(f"sim CSV row {idx}: duplicate scenario_id '{sc_id}'")
        seen_scenarios.add(sc_id)

        if sid not in expected_skill_ids:
            err(f"sim CSV row {idx}: unknown skill_id '{sid}'")
            continue
        if pid not in expected_profiles:
            err(f"sim CSV row {idx}: unknown profile_id '{pid}' (allowed: {sorted(expected_profiles)})")
        else:
            profiles_seen.add(pid)
        if mid not in expected_monsters:
            err(f"sim CSV row {idx}: unknown monster_id '{mid}'")
        else:
            monsters_seen.add(mid)

        if btype not in ("base_no_spec", "post_spec_20pt", "post_spec_mid"):
            err(f"sim CSV row {idx}: invalid build_type '{btype}' (use base_no_spec | post_spec_20pt | post_spec_mid)")

        pts = parse_float(row.get("spec_points_spent"))
        slv = parse_float(row.get("skill_level"))
        if pts is None or slv is None:
            err(f"sim CSV row {idx}: non-numeric spec_points_spent or skill_level")
        else:
            if btype == "base_no_spec":
                base_skills_seen.add(sid)
                if abs(pts) > 1e-6:
                    err(f"sim CSV row {idx} ({sc_id}): base_no_spec must have spec_points_spent=0, got {pts}")
            elif btype == "post_spec_20pt":
                spec_skills_seen.add(sid)
                if pts < 1 or pts > 20:
                    err(f"sim CSV row {idx} ({sc_id}): post_spec_20pt spec_points_spent must be in [1,20], got {pts}")
                if sid == "stormDomain":
                    al = arch.lower()
                    if "resonance" in al or "conduit" in al or "共鸣" in al:
                        storm_domain_cores_seen.add("conduitResonanceCore")
                    if "beacon" in al or "灯塔" in al:
                        storm_domain_cores_seen.add("stormBeaconCore")
            elif btype == "post_spec_mid":
                spec_skills_seen.add(sid)
                if pts < 1 or pts > slv:
                    err(f"sim CSV row {idx} ({sc_id}): post_spec_mid spec_points_spent ({pts}) exceeds skill_level ({slv})")

        # Numeric parsing & math consistency checks
        num_fields = [
            "raw_dph", "mitigated_dph", "burst_dph_crit", "hits_per_cast_1t",
            "dpc_1t", "dpc_3t", "dpc_5t", "cast_commit_sec", "base_cd_sec",
            "effective_cd_sec", "effective_cycle_sec", "sustained_dps_1t",
            "sustained_dps_3t", "sustained_dps_5t", "burst_dps_3s", "burst_dps_5s",
            "gross_mp_cost", "net_mp_cost", "dpm_1t", "uptime_ratio",
            "toughness_current", "toughness_if_fixed", "heal_or_shield_per_cast"
        ]
        vals: dict[str, float] = {}
        bad_num = False
        for nf in num_fields:
            v = parse_float(row.get(nf))
            if v is None or math.isnan(v) or math.isinf(v):
                err(f"sim CSV row {idx} ({sc_id}): invalid/non-finite numeric value for '{nf}': {row.get(nf)!r}")
                bad_num = True
            else:
                vals[nf] = v
        if bad_num:
            continue

        if vals["effective_cycle_sec"] <= 0:
            err(f"sim CSV row {idx} ({sc_id}): effective_cycle_sec must be > 0, got {vals['effective_cycle_sec']}")
            continue
        if vals["raw_dph"] < 0 or vals["dpc_1t"] < 0 or vals["effective_cd_sec"] < 0:
            err(f"sim CSV row {idx} ({sc_id}): negative damage or cooldown")
        if vals["dpc_3t"] + 1e-2 < vals["dpc_1t"] or vals["dpc_5t"] + 1e-2 < vals["dpc_3t"]:
            err(f"sim CSV row {idx} ({sc_id}): non-monotonic target scaling dpc_1t={vals['dpc_1t']} dpc_3t={vals['dpc_3t']} dpc_5t={vals['dpc_5t']}")

        # Sustained DPS == DPC / EffectiveCycle consistency (3% tolerance)
        if vals["dpc_1t"] > 0:
            exp_dps1 = vals["dpc_1t"] / vals["effective_cycle_sec"]
            if abs(vals["sustained_dps_1t"] - exp_dps1) > max(1.5, 0.035 * exp_dps1):
                err(f"sim CSV row {idx} ({sc_id}): sustained_dps_1t={vals['sustained_dps_1t']} disagrees with dpc_1t/effective_cycle_sec={exp_dps1:.2f}")
        if vals["dpc_3t"] > 0:
            exp_dps3 = vals["dpc_3t"] / vals["effective_cycle_sec"]
            if abs(vals["sustained_dps_3t"] - exp_dps3) > max(3.0, 0.035 * exp_dps3):
                err(f"sim CSV row {idx} ({sc_id}): sustained_dps_3t={vals['sustained_dps_3t']} disagrees with dpc_3t/effective_cycle_sec={exp_dps3:.2f}")
        if vals["dpc_1t"] > 0 and vals["net_mp_cost"] >= 1.0:
            exp_dpm = vals["dpc_1t"] / vals["net_mp_cost"]
            if abs(vals["dpm_1t"] - exp_dpm) > max(1.5, 0.035 * exp_dpm):
                err(f"sim CSV row {idx} ({sc_id}): dpm_1t={vals['dpm_1t']} disagrees with dpc_1t/net_mp_cost={exp_dpm:.2f}")

        # Anchor sanity check on P3 Lv20 Base rows (base_cd_sec must match C++ baseline!)
        if pid == "P3_Endgame_Lv30_Standard" and btype == "base_no_spec" and slv is not None and abs(slv - 20) < 1e-6:
            p3_lv20_base_checked.add(sid)
            anc = anchors_p3_lv20.get(sid)
            if anc and "base_cd_sec" in anc:
                exp_bcd = float(anc["base_cd_sec"])
                if abs(vals["base_cd_sec"] - exp_bcd) > 0.25:
                    err(f"sim CSV row {idx} ({sc_id}): P3 Lv20 base_cd_sec={vals['base_cd_sec']} mismatches C++ anchor {exp_bcd}")

    missing_base = sorted(expected_skill_ids - base_skills_seen)
    missing_spec = sorted(expected_skill_ids - spec_skills_seen)
    missing_p3_base = sorted(expected_skill_ids - p3_lv20_base_checked)
    if missing_base:
        err(f"magic_simulation_matrix.csv missing base_no_spec rows for skills: {missing_base}")
    if missing_spec:
        err(f"magic_simulation_matrix.csv missing post_spec rows for skills: {missing_spec}")
    if missing_p3_base:
        err(f"magic_simulation_matrix.csv missing P3_Endgame_Lv30_Standard Lv20 base_no_spec rows for: {missing_p3_base}")
    if len(profiles_seen) < 3:
        err(f"magic_simulation_matrix.csv must cover >= 3 player profiles, got {sorted(profiles_seen)}")
    if len(monsters_seen) < 2:
        err(f"magic_simulation_matrix.csv must cover >= 2 benchmark monsters, got {sorted(monsters_seen)}")
    if len(storm_domain_cores_seen) < 2:
        err(f"magic_simulation_matrix.csv must simulate BOTH exclusive stormDomain cores (conduitResonanceCore & stormBeaconCore), got {sorted(storm_domain_cores_seen)}")

    # 3. Validate audit_findings.json
    try:
        af = json.loads(findings_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        err(f"audit_findings.json invalid JSON: {exc}")
        af = {}

    if not isinstance(af, dict):
        err("audit_findings.json root must be a JSON object")
        af = {}

    for rk in (
        "summary",
        "skill_summaries",
        "preflag_triage",
        "findings",
        "tier_progression_audit",
        "element_comparison",
        "rotation_simulations",
        "light_tier2_design_budget",
    ):
        if rk not in af:
            err(f"audit_findings.json missing top-level key '{rk}'")

    # Validate findings[]
    findings_raw = af.get("findings", [])
    if not isinstance(findings_raw, list) or len(findings_raw) < 18:
        err(f"audit_findings.json findings must be a list with >= 18 entries, got {len(findings_raw) if isinstance(findings_raw, list) else type(findings_raw).__name__}")
        findings_raw = []

    findings_by_id: dict[str, dict[str, Any]] = {}
    for idx, f in enumerate(findings_raw):
        if not isinstance(f, dict):
            err(f"findings[{idx}] must be an object")
            continue
        fid = str(f.get("finding_id", "")).strip()
        if not fid:
            err(f"findings[{idx}] missing finding_id")
            continue
        if fid in findings_by_id:
            err(f"duplicate finding_id '{fid}'")
        findings_by_id[fid] = f

        sev = f.get("severity")
        cat = f.get("category")
        act = f.get("action")
        sid = str(f.get("skill_id", "")).strip()
        nid = str(f.get("spec_node_id", "")).strip()

        if sev not in VALID_SEVERITIES:
            err(f"finding {fid}: invalid severity '{sev}'")
        if cat not in VALID_CATEGORIES:
            err(f"finding {fid}: invalid category '{cat}'")
        if act not in VALID_ACTIONS:
            err(f"finding {fid}: invalid action '{act}'")
        for tf in ("source_file", "evidence", "recommended_change"):
            val = str(f.get(tf, "")).strip()
            if len(val) < 6:
                err(f"finding {fid}: '{tf}' is empty or too short")
            for bad in FORBIDDEN_STRINGS:
                if bad in val:
                    err(f"finding {fid}: '{tf}' contains forbidden placeholder '{bad}'")

        if sid and sid != "*":
            if sid not in expected_skill_ids:
                err(f"finding {fid}: unknown skill_id '{sid}'")
            elif nid and nid != "*" and nid not in spec_nodes_by_skill[sid]:
                err(f"finding {fid}: spec_node_id '{nid}' not found in skill '{sid}'")
        elif sid == "*" and nid and nid != "*" and nid not in all_spec_nodes:
            err(f"finding {fid}: spec_node_id '{nid}' not found in any magic skill")

    # Validate skill_summaries[] — 100% 16/16 coverage
    ss_raw = af.get("skill_summaries", [])
    if not isinstance(ss_raw, list):
        err("skill_summaries must be a list")
        ss_raw = []
    seen_ss: set[str] = set()
    for idx, ss in enumerate(ss_raw):
        if not isinstance(ss, dict):
            err(f"skill_summaries[{idx}] must be an object")
            continue
        sid = str(ss.get("skill_id", "")).strip()
        if sid not in expected_skill_ids:
            err(f"skill_summaries[{idx}]: unknown skill_id '{sid}'")
            continue
        if sid in seen_ss:
            err(f"skill_summaries: duplicate skill_id '{sid}'")
        seen_ss.add(sid)
        if ss.get("verdict") not in VALID_VERDICTS:
            err(f"skill_summaries[{sid}]: invalid verdict '{ss.get('verdict')}'")
        for req_s in ("base_vs_spec_gain_summary", "dph_and_cd_profile", "key_risk"):
            if len(str(ss.get(req_s, "")).strip()) < 6:
                err(f"skill_summaries[{sid}]: missing/short '{req_s}'")
        for ref_fid in ss.get("finding_ids", []):
            if ref_fid not in findings_by_id:
                err(f"skill_summaries[{sid}]: unknown finding_id '{ref_fid}'")

    missing_ss = sorted(expected_skill_ids - seen_ss)
    if missing_ss:
        err(f"skill_summaries missing {len(missing_ss)} magic skills: {missing_ss}")

    # Validate preflag_triage[] — 100% 22/22 coverage
    pt_raw = af.get("preflag_triage", [])
    if not isinstance(pt_raw, list):
        err("preflag_triage must be a list")
        pt_raw = []
    seen_pf: set[str] = set()
    for idx, pt in enumerate(pt_raw):
        if not isinstance(pt, dict):
            err(f"preflag_triage[{idx}] must be an object")
            continue
        pfid = str(pt.get("flag_id", "")).strip()
        if pfid not in expected_preflags:
            err(f"preflag_triage[{idx}]: unknown flag_id '{pfid}'")
            continue
        if pfid in seen_pf:
            err(f"preflag_triage: duplicate flag_id '{pfid}'")
        seen_pf.add(pfid)
        st = pt.get("status")
        if st not in VALID_TRIAGE_STATUS:
            err(f"preflag_triage[{pfid}]: invalid status '{st}'")
        if len(str(pt.get("rationale", "")).strip()) < 8:
            err(f"preflag_triage[{pfid}]: rationale too short")
        if st in ("confirmed_bug", "confirmed_imbalance"):
            ref_fid = str(pt.get("finding_id", "")).strip()
            if ref_fid not in findings_by_id:
                err(f"preflag_triage[{pfid}]: status={st} must link to valid finding_id (got '{ref_fid}')")

    missing_pf = sorted(set(expected_preflags.keys()) - seen_pf)
    if missing_pf:
        err(f"preflag_triage missing {len(missing_pf)} preflags: {missing_pf}")

    # Validate rotation_simulations & light_tier2_design_budget
    rots = af.get("rotation_simulations", [])
    if not isinstance(rots, list) or len(rots) < 3:
        err("rotation_simulations must contain >= 3 multi-spell elemental rotation simulations (fire/ice/storm)")

    lt2 = af.get("light_tier2_design_budget", {})
    if not isinstance(lt2, dict):
        err("light_tier2_design_budget must be an object")
    else:
        for lk in ("target_skill_id", "recommended_tree_slot", "base_stats_lv1_to_lv20", "target_metrics_p3_lv20", "spec_tree_budget_guidelines"):
            if lk not in lt2:
                err(f"light_tier2_design_budget missing key '{lk}'")

    # 4. Validate adjustment_plan.csv
    plan_rows: list[dict[str, str]] = []
    try:
        with plan_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            cols = reader.fieldnames or []
            missing_cols = [c for c in REQUIRED_PLAN_COLS if c not in cols]
            if missing_cols:
                err(f"adjustment_plan.csv missing required columns: {missing_cols}")
            else:
                plan_rows = list(reader)
    except Exception as exc:
        err(f"adjustment_plan.csv read error: {exc}")

    if len(plan_rows) < 15:
        err(f"adjustment_plan.csv has only {len(plan_rows)} rows (expected >= 15 actionable fixes/rebalances)")

    seen_pids: set[str] = set()
    for idx, row in enumerate(plan_rows, start=2):
        pid = (row.get("plan_id") or "").strip()
        fid = (row.get("finding_id") or "").strip()
        prio = (row.get("priority") or "").strip()
        layer = (row.get("action_layer") or "").strip()
        sid = (row.get("skill_id") or "").strip()
        nid = (row.get("spec_node_id") or "").strip()
        reason = (row.get("reason") or "").strip()
        sync = (row.get("needs_copy_sync") or "").strip().lower()

        if not pid:
            err(f"plan CSV row {idx}: missing plan_id")
        elif pid in seen_pids:
            err(f"plan CSV row {idx}: duplicate plan_id '{pid}'")
        seen_pids.add(pid)

        if fid not in findings_by_id:
            err(f"plan CSV row {idx} ({pid}): unknown finding_id '{fid}'")
        if prio not in VALID_PRIORITIES:
            err(f"plan CSV row {idx} ({pid}): invalid priority '{prio}'")
        if layer not in VALID_ACTION_LAYERS:
            err(f"plan CSV row {idx} ({pid}): invalid action_layer '{layer}'")
        if sid != "*" and sid not in expected_skill_ids:
            err(f"plan CSV row {idx} ({pid}): unknown skill_id '{sid}'")
        if sid != "*" and nid and nid != "*" and nid not in spec_nodes_by_skill.get(sid, set()):
            err(f"plan CSV row {idx} ({pid}): spec_node_id '{nid}' not in skill '{sid}'")
        if sync not in ("true", "false", "yes", "no"):
            err(f"plan CSV row {idx} ({pid}): needs_copy_sync must be true/false, got '{sync}'")
        if len(reason) < 8:
            err(f"plan CSV row {idx} ({pid}): reason too short")
        for col_val in row.values():
            if col_val:
                for bad in FORBIDDEN_STRINGS:
                    if bad in str(col_val):
                        err(f"plan CSV row {idx} ({pid}): contains forbidden placeholder '{bad}'")

    # 5. Validate AUDIT_REPORT.md
    rep_txt = report_path.read_text(encoding="utf-8-sig")
    rep_lines = rep_txt.splitlines()
    if len(rep_lines) < 160:
        err(f"AUDIT_REPORT.md too short ({len(rep_lines)} lines, expected >= 160)")
    for bad in FORBIDDEN_STRINGS:
        if bad in rep_txt:
            err(f"AUDIT_REPORT.md contains forbidden placeholder '{bad}'")
    for kw in ("DPH", "冷却", "专精", "削韧", "圣辉领域"):
        if kw not in rep_txt:
            err(f"AUDIT_REPORT.md missing required topic keyword '{kw}'")
    missing_report_skills = [
        sid for sid, sk in expected_skills.items()
        if sid not in rep_txt and sk["name"] not in rep_txt
    ]
    if missing_report_skills:
        err(f"AUDIT_REPORT.md does not cover all 16 magic skills; missing: {missing_report_skills}")

    if errors:
        for e in errors[: args.max_errors]:
            print(f"FAIL: {e}")
        if len(errors) > args.max_errors:
            print(f"... (+{len(errors) - args.max_errors} more errors)")
        print(f"MAGIC_AUDIT_VALIDATE: FAIL ({len(errors)} errors)")
        return 1

    print(
        f"MAGIC_AUDIT_VALIDATE: PASS ("
        f"skills={len(seen_ss)}/16, preflags={len(seen_pf)}/{len(expected_preflags)}, "
        f"sim_rows={len(sim_rows)}, findings={len(findings_by_id)}, "
        f"plan_rows={len(plan_rows)}, report_lines={len(rep_lines)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
