#!/usr/bin/env python3
"""Safely promote validated staged outputs from FPSGAME/Work/DshDelegate/<task_id>/ to target paths.

Verifies report.json status == PASS and SHA-256 tamper check before copying.
Always backs up overwritten destination files with SHA-256 receipt before copying.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Promote validated DSH staged outputs into FPSGAME")
    parser.add_argument("--stage-dir", required=True, help="Staging directory under FPSGAME/Work/DshDelegate/<task_id>")
    parser.add_argument(
        "--from-manifest",
        action="store_true",
        help="Read staged->dest mappings automatically from <stage_dir>/handoff_manifest.json",
    )
    parser.add_argument(
        "--map",
        dest="mappings",
        action="append",
        default=[],
        help="Manual mapping 'staged_rel_path=dest_path' (dest_path relative to project root or absolute). Repeatable.",
    )
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[2]), help="FPSGAME root dir")
    parser.add_argument("--force", action="store_true", help="Allow promoting even if report.json is not PASS")
    parser.add_argument("--dry-run", action="store_true", help="Verify paths and hashes without copying")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    stage_dir = Path(args.stage_dir).resolve()
    report_path = stage_dir / "report.json"

    validated_hashes: dict[str, str] = {}
    if not args.force:
        if not report_path.exists():
            print(f"PROMOTE_BLOCKED: missing {report_path}; run validate.cmd / validate_pack.py first")
            return 2
        rep = json.loads(report_path.read_text(encoding="utf-8"))
        if rep.get("status") != "PASS":
            print(f"PROMOTE_BLOCKED: stage status is {rep.get('status')!r}, expected 'PASS'")
            return 2
        for item in rep.get("outputs", []):
            if item.get("staged_abs") and item.get("sha256"):
                validated_hashes[str(Path(item["staged_abs"]).resolve())] = str(item["sha256"])

    raw_mappings: list[tuple[str, str]] = []
    if args.from_manifest:
        mpath = stage_dir / "handoff_manifest.json"
        if not mpath.exists():
            print(f"PROMOTE_ERROR: missing {mpath}")
            return 2
        manifest = json.loads(mpath.read_text(encoding="utf-8-sig"))
        for item in manifest.get("outputs", []):
            if item.get("dest"):
                raw_mappings.append((item["staged"], item["dest"]))
    for item in args.mappings:
        if "=" not in item:
            print(f"PROMOTE_ERROR: invalid --map syntax (expected src=dst): {item}")
            return 2
        src_s, dst_s = item.split("=", 1)
        raw_mappings.append((src_s, dst_s))

    if not raw_mappings:
        print("PROMOTE_ERROR: no mappings specified (use --from-manifest or --map src=dst)")
        return 2

    pairs: list[tuple[Path, Path]] = []
    for src_s, dst_s in raw_mappings:
        src = (stage_dir / src_s).resolve() if not Path(src_s).is_absolute() else Path(src_s).resolve()
        dst = (project_root / dst_s).resolve() if not Path(dst_s).is_absolute() else Path(dst_s).resolve()
        if not src.exists():
            print(f"PROMOTE_ERROR: staged source not found: {src}")
            return 2
        if not args.force and str(src) in validated_hashes:
            cur_hash = sha256_file(src)
            if cur_hash != validated_hashes[str(src)]:
                print(
                    f"PROMOTE_BLOCKED: staged file modified after last validation ({src.name}); "
                    "re-run validate_pack.py first"
                )
                return 2
        pairs.append((src, dst))

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_root = stage_dir / f"backup_before_promote_{ts}"
    receipt_entries: list[dict[str, Any]] = []

    for idx, (src, dst) in enumerate(pairs):
        entry: dict[str, Any] = {
            "source": str(src),
            "destination": str(dst),
            "source_sha256": sha256_file(src),
            "source_bytes": src.stat().st_size,
            "existed_before": dst.exists(),
            "backup_path": None,
            "before_sha256": None,
        }
        if dst.exists():
            entry["before_sha256"] = sha256_file(dst)
            bpath = backup_root / f"{idx:02d}_{dst.name}"
            entry["backup_path"] = str(bpath)
            if not args.dry_run:
                backup_root.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bpath)
        if not args.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            entry["after_sha256"] = sha256_file(dst)
        receipt_entries.append(entry)

    receipt = {
        "promoted_at": datetime.now().isoformat(timespec="seconds"),
        "dry_run": args.dry_run,
        "stage_dir": str(stage_dir),
        "files": receipt_entries,
    }
    receipt_path = stage_dir / "promote_receipt.json"
    if not args.dry_run:
        receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"PROMOTE_STATUS: {'DRY_RUN_OK' if args.dry_run else 'PROMOTED'} (files={len(receipt_entries)})")
    for e in receipt_entries:
        print(f"  - {Path(e['source']).name} -> {e['destination']} (sha256={e['source_sha256'][:12]})")

    if not args.dry_run:
        try:
            proc = subprocess.run(
                ["git", "-C", str(project_root), "diff", "--stat", "--"] + [str(d) for _, d in pairs],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            if proc.stdout.strip():
                print("GIT_DIFF_STAT:")
                for line in proc.stdout.strip().splitlines()[:15]:
                    print(f"  {line}")
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
