#!/usr/bin/env python3
"""Safe targeted merger for DSH Magic Copy Standardization (magic_copy_standardize_r1).

Reads validated <stage_dir>/outputs/magic_copy_patch.json and cleanly updates ONLY:
  1. Content/ColdSteelData/skills.json          -> 17 magic skill descriptions
  2. Content/ColdSteelData/skill-tree.json      -> 121 magic specialization node texts
  3. Content/ColdSteelData/status_effects.json  -> 15 magic status effect descriptions
  4. Source/FPSGAME/UI/ColdSteelSkillPageLayout.cpp -> 46 Note(...) string literals (printf-locked)

Never overwrites non-magic entries or parallel sessions' additions.
Automatically backs up all 4 target files with SHA-256 receipt before modifying.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
CONTENT = PROJECT / "Content/ColdSteelData"
LAYOUT_CPP = PROJECT / "Source/FPSGAME/UI/ColdSteelSkillPageLayout.cpp"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cpp_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def apply_cpp_notes(cpp_text: str, facts: dict, patch_notes: dict[str, list[str]]) -> tuple[str, int]:
    """Replace exact TEXT("...") literals in ColdSteelSkillPageLayout.cpp using exact current_text anchors."""
    updated = cpp_text
    replaced = 0
    seen_shared: set[str] = set()

    for sid, new_list in patch_notes.items():
        fact_notes = facts["skills"][sid]["current_cpp_page_notes"]
        for new_txt, fnote in zip(new_list, fact_notes):
            group = fnote.get("shared_printf_group")
            if group:
                if group in seen_shared:
                    continue
                seen_shared.add(group)
            old_lit = f'TEXT("{cpp_escape(fnote["current_text"])}")'
            new_lit = f'TEXT("{cpp_escape(new_txt.strip())}")'
            if old_lit == new_lit:
                continue
            count = updated.count(old_lit)
            if count != 1:
                raise RuntimeError(
                    f"Ambiguous or missing C++ literal for {sid}[{fnote['note_index']}] "
                    f"(line ~{fnote['line_hint']}): matches={count}"
                )
            updated = updated.replace(old_lit, new_lit, 1)
            replaced += 1
    return updated, replaced


def main() -> int:
    parser = argparse.ArgumentParser(description="Safely merge validated magic copy patch into formal files")
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    stage_dir = Path(args.stage_dir).resolve()
    # Mandatory L0 gate before touching any formal file
    val = subprocess.run(
        [sys.executable, str(PROJECT / "Tools/DshDelegate/validate_magic_copy_standardize.py"), "--stage-dir", str(stage_dir)],
        capture_output=True,
        text=True,
    )
    print(val.stdout.strip())
    if val.returncode != 0:
        if val.stderr:
            print(val.stderr.strip())
        print("APPLY_ABORTED: L0 validation failed.")
        return 1

    facts = json.loads((stage_dir / "inputs/magic_copy_facts.json").read_text(encoding="utf-8-sig"))
    patch = json.loads((stage_dir / "outputs/magic_copy_patch.json").read_text(encoding="utf-8-sig"))

    skills_path = CONTENT / "skills.json"
    tree_path = CONTENT / "skill-tree.json"
    status_path = CONTENT / "status_effects.json"

    skills = json.loads(skills_path.read_text(encoding="utf-8"))
    tree = json.loads(tree_path.read_text(encoding="utf-8"))
    status = json.loads(status_path.read_text(encoding="utf-8"))
    cpp_orig = LAYOUT_CPP.read_text(encoding="utf-8")

    ch_skills = 0
    for sid, desc in patch["skills_descriptions"].items():
        if skills[sid].get("description") != desc.strip():
            skills[sid]["description"] = desc.strip()
            ch_skills += 1

    ch_specs = 0
    for sid, n_map in patch["spec_node_texts"].items():
        for node in tree["specializations"][sid]["nodes"]:
            nid = node["id"]
            if nid in n_map and node.get("text") != n_map[nid].strip():
                node["text"] = n_map[nid].strip()
                ch_specs += 1

    ch_status = 0
    st_patch = patch["status_descriptions"]
    for entry in status["effects"]:
        t = entry.get("type")
        if t in st_patch and entry.get("description") != st_patch[t].strip():
            entry["description"] = st_patch[t].strip()
            ch_status += 1

    cpp_new, ch_cpp = apply_cpp_notes(cpp_orig, facts, patch["cpp_page_notes"])

    print(
        f"MERGE_PREVIEW: skills_desc_changed={ch_skills}/17, spec_texts_changed={ch_specs}/121, "
        f"status_desc_changed={ch_status}/15, cpp_notes_changed={ch_cpp}"
    )
    if args.dry_run:
        return 0

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = stage_dir / f"backup_before_apply_{ts}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    receipt = {"timestamp": ts, "files": {}}
    for p in (skills_path, tree_path, status_path, LAYOUT_CPP):
        shutil.copy2(p, backup_dir / p.name)
        receipt["files"][p.name] = {"path": str(p), "before_sha256": sha256(p)}

    skills_path.write_text(json.dumps(skills, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tree_path.write_text(json.dumps(tree, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    LAYOUT_CPP.write_text(cpp_new, encoding="utf-8")

    for p in (skills_path, tree_path, status_path, LAYOUT_CPP):
        receipt["files"][p.name]["after_sha256"] = sha256(p)
    receipt["counts"] = {
        "skills_desc_changed": ch_skills,
        "spec_texts_changed": ch_specs,
        "status_desc_changed": ch_status,
        "cpp_notes_changed": ch_cpp,
    }
    receipt_path = stage_dir / "promote_receipt.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"APPLY_OK: backup={backup_dir}, receipt={receipt_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
