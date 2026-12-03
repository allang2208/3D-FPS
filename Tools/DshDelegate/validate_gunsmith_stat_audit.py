#!/usr/bin/env python3
"""Zero-LLM L0 validator for DSH Gunsmith Stat Audit outputs.

Validates <stage_dir>/outputs/:
  1. audit_findings.json  (100% 40-weapon coverage, 100% preflag triage, zero hallucinated IDs)
  2. adjustment_plan.csv  (fact-anchored current_value vs baseline_facts.json, linked to findings)
  3. AUDIT_REPORT.md      (complete executive report, no TODO/TBD/FIXME)

Exit code: 0 = PASS, 1 = FAIL, 2 = config error.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

VALID_VERDICTS = {"healthy", "needs_minor_tuning", "needs_rebalance", "has_p0_bug"}
VALID_TRIAGE_STATUS = {"confirmed_bug", "confirmed_imbalance", "design_intentional", "false_positive"}
VALID_SEVERITIES = {"P0_Bug", "P1_SevereImbalance", "P2_Tuning", "P3_Polish"}
VALID_CATEGORIES = {
    "unparsed_key",
    "hardcoded_cpp_drift",
    "copy_stat_mismatch",
    "stacking_explosion",
    "strict_dominance",
    "zero_tradeoff",
    "tier_cost_mismatch",
    "class_disparity",
    "underpowered_slot",
    "other",
}
VALID_ACTIONS = {"adjust_json", "adjust_cpp", "adjust_cpp_and_json", "keep_monitor"}
VALID_PRIORITIES = {"P0", "P1", "P2", "P3"}
VALID_ACTION_LAYERS = {"json_only", "cpp_only", "cpp_and_json"}

REQUIRED_CSV_COLS = [
    "plan_id",
    "finding_id",
    "priority",
    "action_layer",
    "source_file",
    "weapon_id",
    "slot",
    "option_id",
    "stat_key",
    "current_value",
    "proposed_value",
    "reason",
    "needs_copy_sync",
]

FORBIDDEN_STRINGS = ("TODO", "TBD", "FIXME", "待补充", "待填写")


def is_float_close(raw: str, expected: Any, tol: float = 1e-3) -> bool:
    s = str(raw).strip()
    if isinstance(expected, bool):
        return s.lower() == str(expected).lower()
    if isinstance(expected, (int, float)):
        try:
            return abs(float(s) - float(expected)) <= tol
        except ValueError:
            return False
    return s == str(expected)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate DSH Gunsmith Stat Audit outputs")
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--max-errors", type=int, default=30)
    args = parser.parse_args()

    stage_dir = Path(args.stage_dir).resolve()
    inputs_dir = stage_dir / "inputs"
    outputs_dir = stage_dir / "outputs"
    facts_path = inputs_dir / "baseline_facts.json"

    if not facts_path.exists():
        print(f"AUDIT_VALIDATE: ERROR missing {facts_path}")
        return 2

    facts = json.loads(facts_path.read_text(encoding="utf-8-sig"))
    expected_weapons: dict[str, dict[str, Any]] = {w["weapon_id"]: w for w in facts["weapons"]}
    expected_preflags: dict[str, dict[str, Any]] = {p["flag_id"]: p for p in facts["preflags"]}

    # Build fast lookup: (weapon_id, slot, option_id) -> option dict
    opt_lookup: dict[tuple[str, str, str], dict[str, Any]] = {}
    slots_by_weapon: dict[str, set[str]] = {}
    all_slots: set[str] = set()
    all_option_ids: set[str] = set()
    for wid, w in expected_weapons.items():
        slots_by_weapon[wid] = set(w["slots"])
        all_slots.update(w["slots"])
        for slot, opts in w["options_by_slot"].items():
            for o in opts:
                opt_lookup[(wid, slot, o["option_id"])] = o
                all_option_ids.add(o["option_id"])

    errors: list[str] = []

    def err(msg: str) -> None:
        errors.append(msg)

    findings_path = outputs_dir / "audit_findings.json"
    plan_path = outputs_dir / "adjustment_plan.csv"
    report_path = outputs_dir / "AUDIT_REPORT.md"

    for p in (findings_path, plan_path, report_path):
        if not p.exists() or p.stat().st_size == 0:
            err(f"Missing or empty required output: {p.relative_to(stage_dir).as_posix()}")

    if errors:
        for e in errors[: args.max_errors]:
            print(f"FAIL: {e}")
        print(f"AUDIT_VALIDATE: FAIL ({len(errors)} errors)")
        return 1

    # 1. Validate audit_findings.json
    try:
        af = json.loads(findings_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(f"FAIL: audit_findings.json invalid JSON: {exc}")
        return 1

    if not isinstance(af, dict):
        err("audit_findings.json root must be a JSON object")
        af = {}

    for req_key in ("summary", "weapon_summaries", "preflag_triage", "findings"):
        if req_key not in af:
            err(f"audit_findings.json missing top-level key '{req_key}'")

    # Validate findings[]
    findings_raw = af.get("findings", [])
    if not isinstance(findings_raw, list) or len(findings_raw) < 12:
        err(f"audit_findings.json findings must be a list with >= 12 entries (got {len(findings_raw) if isinstance(findings_raw, list) else type(findings_raw).__name__})")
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
        wid = str(f.get("weapon_id", "")).strip()
        slot = str(f.get("slot", "")).strip()
        oid = str(f.get("option_id", "")).strip()

        if sev not in VALID_SEVERITIES:
            err(f"finding {fid}: invalid severity '{sev}' (allowed: {sorted(VALID_SEVERITIES)})")
        if cat not in VALID_CATEGORIES:
            err(f"finding {fid}: invalid category '{cat}' (allowed: {sorted(VALID_CATEGORIES)})")
        if act not in VALID_ACTIONS:
            err(f"finding {fid}: invalid action '{act}' (allowed: {sorted(VALID_ACTIONS)})")
        for txt_field in ("source_file", "evidence", "recommended_change"):
            val = str(f.get(txt_field, "")).strip()
            if len(val) < 4:
                err(f"finding {fid}: '{txt_field}' is empty or too short")
            for bad in FORBIDDEN_STRINGS:
                if bad in val:
                    err(f"finding {fid}: '{txt_field}' contains forbidden placeholder '{bad}'")

        # Fact-anchor check for weapon_id / slot / option_id
        if wid and wid != "*":
            if wid not in expected_weapons:
                err(f"finding {fid}: unknown weapon_id '{wid}' (not in baseline_facts.json)")
            else:
                if slot and slot != "*" and slot not in slots_by_weapon[wid]:
                    err(f"finding {fid}: slot '{slot}' not valid for weapon '{wid}'")
                elif slot and slot != "*" and oid and oid != "*":
                    if (wid, slot, oid) not in opt_lookup:
                        err(f"finding {fid}: option ({wid}, {slot}, {oid}) does not exist in baseline_facts.json")
        elif wid == "*":
            if oid and oid != "*" and oid not in all_option_ids:
                err(f"finding {fid}: shared option_id '{oid}' not found in any weapon in baseline_facts.json")

    # Validate weapon_summaries[] — 100% coverage of all 40 weapons
    ws_raw = af.get("weapon_summaries", [])
    if not isinstance(ws_raw, list):
        err("weapon_summaries must be a list")
        ws_raw = []
    seen_ws: set[str] = set()
    for idx, ws in enumerate(ws_raw):
        if not isinstance(ws, dict):
            err(f"weapon_summaries[{idx}] must be an object")
            continue
        wid = str(ws.get("weapon_id", "")).strip()
        if wid not in expected_weapons:
            err(f"weapon_summaries[{idx}]: unknown weapon_id '{wid}'")
            continue
        if wid in seen_ws:
            err(f"weapon_summaries: duplicate weapon_id '{wid}'")
        seen_ws.add(wid)
        if ws.get("verdict") not in VALID_VERDICTS:
            err(f"weapon_summaries[{wid}]: invalid verdict '{ws.get('verdict')}'")
        if len(str(ws.get("key_risk", "")).strip()) < 4:
            err(f"weapon_summaries[{wid}]: missing/short key_risk")
        for ref_fid in ws.get("finding_ids", []):
            if ref_fid not in findings_by_id:
                err(f"weapon_summaries[{wid}]: references unknown finding_id '{ref_fid}'")

    missing_ws = sorted(set(expected_weapons.keys()) - seen_ws)
    if missing_ws:
        err(f"weapon_summaries missing {len(missing_ws)} weapons: {missing_ws[:10]}")

    # Validate preflag_triage[] — 100% resolution of all preflags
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
        if len(str(pt.get("rationale", "")).strip()) < 6:
            err(f"preflag_triage[{pfid}]: rationale too short")
        if st in ("confirmed_bug", "confirmed_imbalance"):
            ref_fid = str(pt.get("finding_id", "")).strip()
            if ref_fid not in findings_by_id:
                err(f"preflag_triage[{pfid}]: status={st} must link to a valid finding_id (got '{ref_fid}')")

    missing_pf = sorted(set(expected_preflags.keys()) - seen_pf)
    if missing_pf:
        err(f"preflag_triage missing {len(missing_pf)} preflags: {missing_pf[:12]}")

    # 2. Validate adjustment_plan.csv
    plan_rows: list[dict[str, str]] = []
    try:
        with plan_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                err("adjustment_plan.csv has no header row")
            else:
                missing_cols = [c for c in REQUIRED_CSV_COLS if c not in reader.fieldnames]
                if missing_cols:
                    err(f"adjustment_plan.csv missing columns: {missing_cols}")
                for rnum, row in enumerate(reader, 2):
                    plan_rows.append(row)
                    pid = (row.get("plan_id") or "").strip()
                    fid = (row.get("finding_id") or "").strip()
                    pri = (row.get("priority") or "").strip()
                    layer = (row.get("action_layer") or "").strip()
                    wid = (row.get("weapon_id") or "").strip()
                    slot = (row.get("slot") or "").strip()
                    oid = (row.get("option_id") or "").strip()
                    skey = (row.get("stat_key") or "").strip()
                    cur_v = (row.get("current_value") or "").strip()
                    prop_v = (row.get("proposed_value") or "").strip()
                    reason = (row.get("reason") or "").strip()

                    if not pid:
                        err(f"adjustment_plan.csv line {rnum}: missing plan_id")
                    if fid not in findings_by_id:
                        err(f"adjustment_plan.csv line {rnum} ({pid}): unknown finding_id '{fid}'")
                    if pri not in VALID_PRIORITIES:
                        err(f"adjustment_plan.csv line {rnum} ({pid}): invalid priority '{pri}'")
                    if layer not in VALID_ACTION_LAYERS:
                        err(f"adjustment_plan.csv line {rnum} ({pid}): invalid action_layer '{layer}'")
                    if not prop_v or not reason:
                        err(f"adjustment_plan.csv line {rnum} ({pid}): proposed_value or reason is empty")
                    for bad in FORBIDDEN_STRINGS:
                        if bad in prop_v or bad in reason:
                            err(f"adjustment_plan.csv line {rnum} ({pid}): contains forbidden placeholder '{bad}'")

                    # Fact-anchor current_value against baseline_facts.json
                    if wid and wid != "*":
                        if wid not in expected_weapons:
                            err(f"adjustment_plan.csv line {rnum} ({pid}): unknown weapon_id '{wid}'")
                        elif slot and slot != "*" and oid and oid != "*":
                            opt = opt_lookup.get((wid, slot, oid))
                            if opt is None:
                                err(f"adjustment_plan.csv line {rnum} ({pid}): unknown option ({wid}, {slot}, {oid})")
                            elif skey and skey in opt["stats"] and cur_v not in ("", "N/A", "missing", "none"):
                                actual = opt["stats"][skey]
                                if not is_float_close(cur_v, actual):
                                    err(f"adjustment_plan.csv line {rnum} ({pid}): current_value '{cur_v}' != actual baseline {skey}={actual} for ({wid},{slot},{oid})")
    except Exception as exc:
        err(f"adjustment_plan.csv parse error: {exc}")

    if len(plan_rows) < 5:
        err(f"adjustment_plan.csv has too few actionable rows ({len(plan_rows)} < 5)")

    # Ensure every actionable P0/P1 finding has at least one row in adjustment_plan.csv
    planned_fids = {(r.get("finding_id") or "").strip() for r in plan_rows}
    for fid, f in findings_by_id.items():
        if f.get("severity") in ("P0_Bug", "P1_SevereImbalance") and f.get("action") in ("adjust_json", "adjust_cpp", "adjust_cpp_and_json"):
            if fid not in planned_fids:
                err(f"Actionable {f.get('severity')} finding '{fid}' has no matching row in adjustment_plan.csv")

    # 3. Validate AUDIT_REPORT.md
    rep_text = report_path.read_text(encoding="utf-8-sig")
    rep_lines = [l for l in rep_text.splitlines() if l.strip()]
    if len(rep_lines) < 60:
        err(f"AUDIT_REPORT.md too short ({len(rep_lines)} non-empty lines < 60)")
    for bad in FORBIDDEN_STRINGS:
        if bad in rep_text:
            err(f"AUDIT_REPORT.md contains forbidden placeholder '{bad}'")
    for must_kw in ("P0", "堆叠", "上位", "拍板"):
        if must_kw not in rep_text:
            err(f"AUDIT_REPORT.md missing expected section/keyword '{must_kw}'")

    if errors:
        for e in errors[: args.max_errors]:
            print(f"FAIL: {e}")
        if len(errors) > args.max_errors:
            print(f"... and {len(errors) - args.max_errors} more errors")
        print(f"AUDIT_VALIDATE: FAIL ({len(errors)} errors)")
        return 1

    sev_counts: dict[str, int] = {}
    for f in findings_by_id.values():
        s = f["severity"]
        sev_counts[s] = sev_counts.get(s, 0) + 1
    print(
        f"AUDIT_VALIDATE: PASS | weapons={len(seen_ws)}/{len(expected_weapons)} "
        f"preflags={len(seen_pf)}/{len(expected_preflags)} "
        f"findings={len(findings_by_id)} ({sev_counts}) "
        f"plan_rows={len(plan_rows)} report_lines={len(rep_lines)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
