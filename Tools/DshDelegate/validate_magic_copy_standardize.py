#!/usr/bin/env python3
"""Zero-LLM deterministic L0 validator for DSH Magic Skill Copy Standardization (magic_copy_standardize_r1).

Validates <stage_dir>/outputs/:
  1. magic_copy_patch.json
     - 100% exact coverage of 17 magic skills' skills.json descriptions
     - 100% exact coverage of 121 magic specialization nodes' skill-tree.json texts
     - 100% exact coverage of 15 magic status_effects.json descriptions
     - 100% exact coverage of 17 magic skills' 46 ColdSteelSkillPageLayout.cpp Note strings
       with 1-to-1 printf specifier lock (zero FString::Printf crash risk)
     - Strict adherence to Docs/Skills/skill-copy-standard-20261205.md & 2026-10-27 percentage rules
     - Strict Phase 1 + Phase 2 numeric truth anchors & stale-number rejection
  2. COPY_AUDIT_CHANGELOG.md
     - Complete Chinese changelog documenting all standardized & corrected items

Exit code: 0 = PASS, 1 = FAIL, 2 = config error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FORBIDDEN_TERMS = [
    "百分点",
    "百分之",
    "改造暴击率",
    "暴击率加成",
    "暴击伤害加成",
    "核心专精。",
    "【核心 · 互斥】",
    "TODO",
    "TBD",
    "FIXME",
    "待补充",
    "待填写",
    "以下省略",
    "其余略",
    "此处略",
]

# Disallow ambiguous '/级' shorthand in spec node texts (must expand per-rank with ' / ')
PER_RANK_SHORTHAND_RE = re.compile(r"/\s*级")
# Disallow raw C++ identifiers or English 'ICD' in player-facing Chinese copy
RAW_DEV_TERM_RE = re.compile(r"\b(?:ICD|matk|Matk|Cooldown|Duration|TickDamage|ApplyHitWithToughnessScale)\b")
# Disallow fullwidth math signs directly before digits (+ / - should be ASCII '+' or '-' per 2026-10-27 rule)
FULLWIDTH_SIGN_NUM_RE = re.compile(r"[＋－−]\s*\d")
# Disallow missing sign after '/' in signed percentage ladders like "+8%/16%" or "-8%/15%"
UNSIGNED_PCT_LADDER_RE = re.compile(r"[+-]\d+(?:\.\d+)?%\s*/\s*\d+(?:\.\d+)?%")
# Printf specifier parser (ignores literal %%)
PRINTF_RE = re.compile(r"%(?:%|[+\-#0 ]*\d*(?:\.\d+)?[dfsux])")
# Detect unescaped single '%' in printf strings (must be '%%' if not a valid printf specifier)
SINGLE_PCT_BAD_RE = re.compile(r"%(?![%+\-#0 \d\.dfsux])")


def extract_printf_specifiers(text: str) -> list[str]:
    return [m.group(0) for m in PRINTF_RE.finditer(text) if m.group(0) != "%%"]


def check_unescaped_percent_in_printf(text: str) -> list[str]:
    """In FString::Printf format strings, literal percent signs MUST be written '%%'."""
    bad: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "%":
            if i + 1 < n and text[i + 1] == "%":
                i += 2
                continue
            m = PRINTF_RE.match(text, i)
            if m and m.group(0) != "%%":
                i = m.end()
                continue
            bad.append(text[max(0, i - 6) : min(n, i + 8)])
        i += 1
    return bad


# Mandatory truth anchors (substrings that MUST appear) and stale traps (substrings that MUST NOT appear)
SPEC_REQUIRED_SUBSTRINGS: dict[tuple[str, str], list[str]] = {
    ("flameArmor", "blazingEdge"): ["0.55", "0.35", "0.40", "0.45"],
    ("flameArmor", "lastingEmber"): ["85%", "-5% / -10% / -15%"],
    ("iceSpike", "glacialLanceCore"): ["【核心】", "100%", "320", "1.8"],
    ("iceWall", "tacticalCover"): ["-8% / -15%", "12%", "20%", "不叠加"],
    ("iceArmor", "shatterAegisCore"): ["【核心】", "18%", "120%", "5.5", "260"],
    ("iceArmor", "enduringFrost"): ["85%", "-5% / -10% / -15%"],
    ("absoluteZero", "dualCollapseCore"): ["【核心】", "100%", "1.8"],
    ("lightningStrike", "farReach"): ["-4% / -8% / -12%"],
    ("lightningStrike", "staticReflux"): ["0.6", "1.0", "2.0", "4", "6"],
    ("stormDomain", "conduitResonanceCore"): ["【核心二选一 · 与风暴灯塔互斥】", "20%", "115%", "领域"],
    ("stormDomain", "stormBeaconCore"): ["【核心二选一 · 与雷鸣共鸣互斥】"],
    ("stormDomain", "eyeOfStorm"): ["-10% / -18%", "85%", "4"],
    ("thunderLance", "voltAmplify"): ["16%", "10"],
    ("thunderLance", "mobileOverchargeCore"): ["【核心】", "145%", "65%", "30%"],
    ("thunderLance", "arcReflux"): ["-8% / -15%", "3"],
    ("lightningHaste", "blinkArcCore"): ["【核心】", "1.0", "4.5", "过载"],
    ("lightningHaste", "sustainedCurrent"): ["85%", "-5% / -10% / -15%"],
    ("holyLight", "martyrAegisCore"): ["【核心】", "60%", "35%", "120%"],
    ("holyLight", "beaconReach"): ["-4% / -8% / -12%"],
    ("holyLight", "graceOverflow"): ["-12% / -24%", "20%", "1.5"],
    ("sanctuaryDomain", "graceReflux"): ["-8% / -15%", "85%", "5"],
    ("sanctuaryDomain", "radiantCitadelCore"): ["【核心二选一 · 与炽阳圣域互斥】", "50%", "25%", "15%"],
    ("sanctuaryDomain", "blazingSanctuaryCore"): ["【核心二选一 · 与圣城庇护互斥】", "45%", "3.2", "320%", "280"],
}

SPEC_FORBIDDEN_SUBSTRINGS: dict[tuple[str, str], list[str]] = {
    ("iceSpike", "glacialLanceCore"): ["125%"],
    ("absoluteZero", "dualCollapseCore"): ["75%"],
    ("holyLight", "martyrAegisCore"): ["100% 转", "100%转", "溢出治疗 100%"],
    ("thunderLance", "mobileOverchargeCore"): ["135%"],
    ("iceArmor", "shatterAegisCore"): ["再次施放刷新时"],
    ("lightningHaste", "blinkArcCore"): ["9.0", "1.5 s"],
}

SKILL_DESC_REQUIRED: dict[str, list[str]] = {
    "flameArmor": ["0.55"],
    "dragonBreath": ["法杖", "45"],
    "iceArmor": ["法杖"],
    "fireTornado": ["法杖", "3", "6"],
    "sanctuaryDomain": ["法杖", "2.5", "0.5"],
}

STATUS_REQUIRED: dict[str, list[str]] = {
    "burn": ["12"],
    "chill": ["15", "20"],
    "electrified": ["15", "5"],
    "iceWallCover": ["不叠加"],
    "holyAegis": ["60%", "圣城庇护"],
    "sanctuaryDomain": ["0.5", "2.5"],
}

CPP_NOTE_REQUIRED: dict[str, list[str]] = {
    "fireball": ["20"],
    "fireTornado": ["3", "6", "原地"],
    "flameArmor": ["0.55"],
    "dragonBreath": ["45"],
    "iceWall": ["0.65", "0.05", "魔攻"],
    "iceArmor": ["法杖", "85"],
    "holyLight": ["15", "0.15", "0.35", "0.55"],
    "sanctuaryDomain": ["85", "2.5"],
}

CPP_NOTE_FORBIDDEN: dict[str, list[str]] = {
    "fireball": ["常规减冷却最低"],
    "fireTornado": ["陡峭断崖时停止并消散"],
}


def check_common_style(text: str, label: str, errors: list[str], is_spec: bool = False, is_printf: bool = False) -> None:
    if "\n" in text or "\r" in text:
        errors.append(f"{label}: must be a single paragraph with no line breaks")
    for bad in FORBIDDEN_TERMS:
        if bad in text:
            errors.append(f"{label}: contains forbidden term '{bad}'")
    m_dev = RAW_DEV_TERM_RE.search(text)
    if m_dev:
        errors.append(f"{label}: contains raw dev/English identifier '{m_dev.group(0)}' (use Chinese term)")
    # Fullwidth signs before numbers forbidden in player copy (except printf formulas if needed — wait, even formulas should use ASCII +/-!)
    m_fw = FULLWIDTH_SIGN_NUM_RE.search(text)
    if m_fw:
        errors.append(f"{label}: uses fullwidth sign before digit '{m_fw.group(0)}' (use ASCII '+' or '-')")
    m_un = UNSIGNED_PCT_LADDER_RE.search(text)
    if m_un:
        errors.append(f"{label}: unsigned/unspaced percentage ladder '{m_un.group(0)}' (expand as '+8% / +16%' or '-8% / -15%')")
    if is_spec and PER_RANK_SHORTHAND_RE.search(text):
        errors.append(f"{label}: spec node uses forbidden '/级' shorthand (must expand all rank values with ' / ')")
    if is_printf:
        bad_pcts = check_unescaped_percent_in_printf(text)
        if bad_pcts:
            errors.append(f"{label}: unescaped literal '%' in FString::Printf format string near {bad_pcts[:3]} (must use '%%')")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate DSH Magic Copy Standardization outputs")
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--max-errors", type=int, default=40)
    args = parser.parse_args()

    stage_dir = Path(args.stage_dir).resolve()
    facts_path = stage_dir / "inputs/magic_copy_facts.json"
    patch_path = stage_dir / "outputs/magic_copy_patch.json"
    changelog_path = stage_dir / "outputs/COPY_AUDIT_CHANGELOG.md"

    if not facts_path.exists():
        print(f"MAGIC_COPY_VALIDATE: ERROR missing {facts_path}")
        return 2

    facts = json.loads(facts_path.read_text(encoding="utf-8-sig"))
    errors: list[str] = []

    for p in (patch_path, changelog_path):
        if not p.exists() or p.stat().st_size == 0:
            errors.append(f"Missing or empty output file: {p.relative_to(stage_dir).as_posix()}")

    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        print(f"MAGIC_COPY_VALIDATE: FAIL ({len(errors)} errors)")
        return 1

    try:
        patch = json.loads(patch_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(f"FAIL: outputs/magic_copy_patch.json invalid JSON: {exc}")
        print("MAGIC_COPY_VALIDATE: FAIL (1 errors)")
        return 1

    if not isinstance(patch, dict):
        errors.append("magic_copy_patch.json root must be a JSON object")
        patch = {}

    for section in ("skills_descriptions", "spec_node_texts", "status_descriptions", "cpp_page_notes"):
        if section not in patch or not isinstance(patch[section], dict):
            errors.append(f"magic_copy_patch.json missing object key '{section}'")

    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        print(f"MAGIC_COPY_VALIDATE: FAIL ({len(errors)} errors)")
        return 1

    expected_skills: dict[str, Any] = facts["skills"]
    expected_skill_ids = set(expected_skills.keys())
    expected_status_types = set(facts["magic_status_types"])

    # 1. Validate skills_descriptions (17/17 exact match)
    sd_map: dict[str, Any] = patch["skills_descriptions"]
    if set(sd_map.keys()) != expected_skill_ids:
        missing = sorted(expected_skill_ids - set(sd_map.keys()))
        extra = sorted(set(sd_map.keys()) - expected_skill_ids)
        errors.append(f"skills_descriptions keys mismatch: missing={missing}, extra={extra}")
    for sid in sorted(expected_skill_ids & set(sd_map.keys())):
        txt = sd_map[sid]
        if not isinstance(txt, str):
            errors.append(f"skills_descriptions[{sid}]: must be string")
            continue
        txt = txt.strip()
        if not (45 <= len(txt) <= 185):
            errors.append(f"skills_descriptions[{sid}]: length {len(txt)} out of budget [45, 185]")
        check_common_style(txt, f"skills_descriptions[{sid}]", errors)
        for req in SKILL_DESC_REQUIRED.get(sid, []):
            if req not in txt:
                errors.append(f"skills_descriptions[{sid}]: missing required truth anchor '{req}'")

    # 2. Validate spec_node_texts (17 skills / 121 nodes exact match)
    sp_map: dict[str, Any] = patch["spec_node_texts"]
    if set(sp_map.keys()) != expected_skill_ids:
        missing = sorted(expected_skill_ids - set(sp_map.keys()))
        extra = sorted(set(sp_map.keys()) - expected_skill_ids)
        errors.append(f"spec_node_texts skill keys mismatch: missing={missing}, extra={extra}")

    spec_count = 0
    for sid in sorted(expected_skill_ids & set(sp_map.keys())):
        node_map = sp_map[sid]
        if not isinstance(node_map, dict):
            errors.append(f"spec_node_texts[{sid}]: must be object")
            continue
        fact_nodes = {n["id"]: n for n in expected_skills[sid]["specialization_nodes"]}
        if set(node_map.keys()) != set(fact_nodes.keys()):
            missing = sorted(set(fact_nodes.keys()) - set(node_map.keys()))
            extra = sorted(set(node_map.keys()) - set(fact_nodes.keys()))
            errors.append(f"spec_node_texts[{sid}] node keys mismatch: missing={missing}, extra={extra}")
        for nid, fnode in fact_nodes.items():
            if nid not in node_map:
                continue
            spec_count += 1
            txt = node_map[nid]
            if not isinstance(txt, str):
                errors.append(f"spec_node_texts[{sid}.{nid}]: must be string")
                continue
            txt = txt.strip()
            if not (24 <= len(txt) <= 170):
                errors.append(f"spec_node_texts[{sid}.{nid}]: length {len(txt)} out of budget [24, 170]")
            check_common_style(txt, f"spec_node_texts[{sid}.{nid}]", errors, is_spec=True)

            # Enforce core prefix standardization
            if fnode["is_core"]:
                partners = fnode.get("exclusive_partner_names") or []
                if partners:
                    expected_prefix = f"【核心二选一 · 与{partners[0]}互斥】"
                    if not txt.startswith(expected_prefix):
                        errors.append(f"spec_node_texts[{sid}.{nid}]: exclusive core MUST start with '{expected_prefix}'")
                else:
                    if not txt.startswith("【核心】"):
                        errors.append(f"spec_node_texts[{sid}.{nid}]: single core MUST start with '【核心】'")
            else:
                if txt.startswith("【核心"):
                    errors.append(f"spec_node_texts[{sid}.{nid}]: non-core node must NOT start with '【核心'")

            for req in SPEC_REQUIRED_SUBSTRINGS.get((sid, nid), []):
                if req not in txt:
                    errors.append(f"spec_node_texts[{sid}.{nid}]: missing required truth anchor '{req}'")
            for forb in SPEC_FORBIDDEN_SUBSTRINGS.get((sid, nid), []):
                if forb in txt:
                    errors.append(f"spec_node_texts[{sid}.{nid}]: contains stale/forbidden pre-rebalance value '{forb}'")

    # 3. Validate status_descriptions (15/15 exact match)
    st_map: dict[str, Any] = patch["status_descriptions"]
    if set(st_map.keys()) != expected_status_types:
        missing = sorted(expected_status_types - set(st_map.keys()))
        extra = sorted(set(st_map.keys()) - expected_status_types)
        errors.append(f"status_descriptions keys mismatch: missing={missing}, extra={extra}")
    for stype in sorted(expected_status_types & set(st_map.keys())):
        txt = st_map[stype]
        if not isinstance(txt, str):
            errors.append(f"status_descriptions[{stype}]: must be string")
            continue
        txt = txt.strip()
        if not (16 <= len(txt) <= 120):
            errors.append(f"status_descriptions[{stype}]: length {len(txt)} out of budget [16, 120]")
        check_common_style(txt, f"status_descriptions[{stype}]", errors)
        for req in STATUS_REQUIRED.get(stype, []):
            if req not in txt:
                errors.append(f"status_descriptions[{stype}]: missing required truth anchor '{req}'")

    # 4. Validate cpp_page_notes (17 skills / 46 note strings + exact printf specifier lock)
    cn_map: dict[str, Any] = patch["cpp_page_notes"]
    if set(cn_map.keys()) != expected_skill_ids:
        missing = sorted(expected_skill_ids - set(cn_map.keys()))
        extra = sorted(set(cn_map.keys()) - expected_skill_ids)
        errors.append(f"cpp_page_notes keys mismatch: missing={missing}, extra={extra}")

    note_count = 0
    for sid in sorted(expected_skill_ids & set(cn_map.keys())):
        notes_out = cn_map[sid]
        fact_notes = expected_skills[sid]["current_cpp_page_notes"]
        if not isinstance(notes_out, list) or len(notes_out) != len(fact_notes):
            errors.append(
                f"cpp_page_notes[{sid}]: must be list of exact length {len(fact_notes)}, "
                f"got {len(notes_out) if isinstance(notes_out, list) else type(notes_out).__name__}"
            )
            continue
        combined = []
        for idx, (txt, fnote) in enumerate(zip(notes_out, fact_notes)):
            note_count += 1
            if not isinstance(txt, str):
                errors.append(f"cpp_page_notes[{sid}][{idx}]: must be string")
                continue
            txt = txt.strip()
            if not (35 <= len(txt) <= 320):
                errors.append(f"cpp_page_notes[{sid}][{idx}]: length {len(txt)} out of budget [35, 320]")
            is_pf = bool(fnote["is_printf"])
            check_common_style(txt, f"cpp_page_notes[{sid}][{idx}]", errors, is_printf=is_pf)
            if is_pf:
                got_specs = extract_printf_specifiers(txt)
                exp_specs = fnote["printf_specifiers"]
                if got_specs != exp_specs:
                    errors.append(
                        f"cpp_page_notes[{sid}][{idx}]: printf specifiers mismatch! "
                        f"expected={exp_specs}, got={got_specs}"
                    )
            else:
                if "%%" in txt:
                    errors.append(f"cpp_page_notes[{sid}][{idx}]: non-printf string must use single '%', not '%%'")
            combined.append(txt)

        joined = " ".join(combined)
        for req in CPP_NOTE_REQUIRED.get(sid, []):
            if req not in joined:
                errors.append(f"cpp_page_notes[{sid}]: missing required truth anchor '{req}' across its notes")
        for forb in CPP_NOTE_FORBIDDEN.get(sid, []):
            if forb in joined:
                errors.append(f"cpp_page_notes[{sid}]: contains stale pre-rebalance text '{forb}'")

    # Shared printf group equality check (stormDomain & thunderLance share 1 FString::Printf literal in C++)
    if "stormDomain" in cn_map and "thunderLance" in cn_map:
        sd_n = cn_map["stormDomain"]
        tl_n = cn_map["thunderLance"]
        if isinstance(sd_n, list) and isinstance(tl_n, list) and len(sd_n) >= 2 and len(tl_n) >= 2:
            if sd_n[1] != tl_n[1]:
                errors.append("cpp_page_notes: stormDomain[1] and thunderLance[1] share ONE C++ FString::Printf literal and MUST be identical")

    # 5. Validate COPY_AUDIT_CHANGELOG.md
    cl_txt = changelog_path.read_text(encoding="utf-8-sig")
    cl_lines = cl_txt.splitlines()
    if len(cl_lines) < 35:
        errors.append(f"COPY_AUDIT_CHANGELOG.md too short ({len(cl_lines)} lines, expected >= 35)")
    for bad in FORBIDDEN_TERMS:
        if bad in cl_txt:
            errors.append(f"COPY_AUDIT_CHANGELOG.md contains forbidden term '{bad}'")

    if errors:
        for e in errors[: args.max_errors]:
            print(f"FAIL: {e}")
        if len(errors) > args.max_errors:
            print(f"... (+{len(errors) - args.max_errors} more errors)")
        print(f"MAGIC_COPY_VALIDATE: FAIL ({len(errors)} errors)")
        return 1

    print(
        f"MAGIC_COPY_VALIDATE: PASS ("
        f"skills={len(sd_map)}/17, spec_nodes={spec_count}/121, "
        f"status_effects={len(st_map)}/15, cpp_notes={note_count}/46, "
        f"changelog_lines={len(cl_lines)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
