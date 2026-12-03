#!/usr/bin/env python3
"""Consolidated L0 validator for a DSH Desktop handoff pack.

Reads <stage_dir>/handoff_manifest.json, runs validate_artifact.py on every
configured output (plus any custom validator scripts), writes <stage_dir>/report.json
with file SHA-256 digests, and prints a compact summary safe for both DSH self-fix
and low-token Gemini review.

Exit code: 0 = PASS, 1 = FAIL, 2 = config error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_under(path_str: str, base_dir: Path) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else (base_dir / p).resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate all outputs in a DSH handoff pack")
    parser.add_argument("--stage-dir", required=True, help="Path to FPSGAME/Work/DshDelegate/<task_id>")
    parser.add_argument("--max-print-errors", type=int, default=6, help="Max errors printed per target")
    args = parser.parse_args()

    stage_dir = Path(args.stage_dir).resolve()
    manifest_path = stage_dir / "handoff_manifest.json"
    if not manifest_path.exists():
        print(f"PACK_STATUS: ERROR\nDETAIL: missing {manifest_path}")
        return 2

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    tools_dir = Path(__file__).resolve().parent
    validator_py = tools_dir / "validate_artifact.py"
    outputs: list[dict[str, Any]] = list(manifest.get("outputs", []))
    custom_validators: list[dict[str, Any]] = list(manifest.get("custom_validators", []))

    if not outputs and not custom_validators:
        print("PACK_STATUS: ERROR\nDETAIL: manifest defines no outputs or custom_validators")
        return 2

    results: list[dict[str, Any]] = []
    all_ok = True
    total_errors = 0

    for idx, item in enumerate(outputs):
        staged_rel = item["staged"]
        staged_path = resolve_under(staged_rel, stage_dir)
        rules_rel = item.get("rules")
        entry: dict[str, Any] = {
            "name": item.get("name", Path(staged_rel).name),
            "staged": staged_rel,
            "staged_abs": str(staged_path),
            "dest": item.get("dest"),
            "exists": staged_path.exists(),
            "bytes": staged_path.stat().st_size if staged_path.exists() else 0,
            "sha256": sha256_file(staged_path) if staged_path.exists() else None,
            "status": "PASS",
            "error_count": 0,
            "errors": [],
            "stats": {},
        }

        if not staged_path.exists():
            entry["status"] = "FAIL"
            entry["error_count"] = 1
            entry["errors"] = [f"staged output file not found: {staged_path}"]
            all_ok = False
            total_errors += 1
        elif staged_path.stat().st_size == 0:
            entry["status"] = "FAIL"
            entry["error_count"] = 1
            entry["errors"] = [f"staged output file is empty: {staged_path}"]
            all_ok = False
            total_errors += 1
        elif rules_rel:
            rules_path = resolve_under(rules_rel, stage_dir)
            sub_report = stage_dir / f".l0_item_{idx:02d}.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(validator_py),
                    "--file",
                    str(staged_path),
                    "--rules",
                    str(rules_path),
                    "--report",
                    str(sub_report),
                    "--max-print-errors",
                    str(args.max_print_errors),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if sub_report.exists():
                sub = json.loads(sub_report.read_text(encoding="utf-8"))
                entry["status"] = sub.get("status", "FAIL")
                entry["error_count"] = int(sub.get("error_count", 0))
                entry["errors"] = list(sub.get("errors", []))
                entry["stats"] = sub.get("stats", {})
            elif proc.returncode != 0:
                entry["status"] = "FAIL"
                entry["error_count"] = 1
                entry["errors"] = [proc.stdout.strip() or proc.stderr.strip() or f"validator exited {proc.returncode}"]
            if proc.returncode != 0 or entry["status"] != "PASS":
                all_ok = False
                total_errors += max(1, entry["error_count"])

        results.append(entry)

    custom_results: list[dict[str, Any]] = []
    for cidx, cv in enumerate(custom_validators):
        cname = cv.get("name", f"custom_{cidx}")
        cmd = cv.get("command")
        if not cmd:
            continue
        proc = subprocess.run(
            cmd,
            cwd=str(stage_dir),
            shell=isinstance(cmd, str),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=int(cv.get("timeout_sec", 120)),
        )
        ok = proc.returncode == 0
        if not ok:
            all_ok = False
            total_errors += 1
        out_lines = [l for l in (proc.stdout + "\n" + proc.stderr).splitlines() if l.strip()]
        custom_results.append(
            {
                "name": cname,
                "status": "PASS" if ok else "FAIL",
                "exit_code": proc.returncode,
                "tail": out_lines[-25:],
            }
        )

    pack_status = "PASS" if all_ok else "FAIL"
    report = {
        "task_id": manifest.get("task_id", stage_dir.name),
        "validated_at": datetime.now().isoformat(timespec="seconds"),
        "status": pack_status,
        "total_errors": total_errors,
        "outputs": results,
        "custom_validators": custom_results,
    }
    report_path = stage_dir / "report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"PACK_STATUS: {pack_status} "
        f"(task={report['task_id']}, outputs={len(results)}, custom={len(custom_results)}, errors={total_errors})"
    )
    for r in results:
        recs = r["stats"].get("record_count", r["stats"].get("lines", "-"))
        sha = (r["sha256"] or "-")[:12]
        print(f"  [{r['status']}] {r['staged']} (bytes={r['bytes']}, items={recs}, sha256={sha})")
        for err in r["errors"][: args.max_print_errors]:
            print(f"    - {err}")
        if r["error_count"] > args.max_print_errors:
            print(f"    ... (+{r['error_count'] - args.max_print_errors} more)")
    for cr in custom_results:
        print(f"  [{cr['status']}] custom:{cr['name']} (exit={cr['exit_code']})")
        if cr["status"] != "PASS":
            for line in cr["tail"][-15:]:
                print(f"    - {line}")
    print(f"REPORT: {report_path}")
    return 0 if pack_status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
