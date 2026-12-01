"""Run headless UE5 import of Wooden Buckler assets followed immediately by full fps.shield.Review."""
import json
import os
import runpy
import sys
from pathlib import Path
import unreal

IMPORT_SCRIPT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\import_wooden_buckler_assets.py")
OUT_JSON = Path(r"D:\FPS3D\FPSGAME\Work\WoodenBuckler20261128\shield_review_20261128.json")
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
if OUT_JSON.exists():
    OUT_JSON.unlink()

unreal.log("=== PHASE 1: Importing Wooden Buckler Mesh, 2K PBR & 6 Animations ===")
runpy.run_path(str(IMPORT_SCRIPT), run_name="__main__")

unreal.log("=== PHASE 2: Running fps.shield.Review Full Validation Suite ===")
editor_sub = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
world = editor_sub.get_editor_world() if editor_sub else None
if not world:
    unreal.log_error("ShieldReview runner: no editor world available")
    sys.exit(1)

cmd = f"fps.shield.Review {OUT_JSON}"
unreal.log(f"Running command: {cmd}")
unreal.SystemLibrary.execute_console_command(world, cmd)

if not OUT_JSON.exists():
    unreal.log_error(f"ShieldReview runner: output JSON missing at {OUT_JSON}")
    sys.exit(2)

report = json.loads(OUT_JSON.read_text("utf-8"))
passed = report.get("passed", 0)
failed = report.get("failed", -1)
total = report.get("total", 0)
unreal.log(f"SHIELD_REVIEW_FINAL: {passed}/{total} passed, {failed} failures")
for c in report.get("checks", []):
    status = "PASS" if c.get("passed") else "FAIL"
    unreal.log(f"  [{status}] {c.get('name')}: {c.get('detail')}")

if failed != 0 or total == 0:
    sys.exit(3)
