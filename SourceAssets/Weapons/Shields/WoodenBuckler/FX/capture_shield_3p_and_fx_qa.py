"""Headless UE 5.8 D3D12 visual QA capture + optional 60-check fps.shield.Review in one clean UE5 session."""
import json
import os
from pathlib import Path
import unreal as u

OUT_DIR = os.environ.get(
    "SHIELD_3P_QA_DIR",
    "F:/FPSGAMEData/ArtReviews/WoodenBuckler20261128/ThirdPersonQA_V1",
)
REVIEW_JSON = os.environ.get(
    "SHIELD_REVIEW_JSON",
    "D:/FPS3D/FPSGAME/Saved/ShieldReview_ChargeFXAnd3PV1.json",
)

world = u.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Entry")
if not world:
    raise RuntimeError("Failed loading /Engine/Maps/Entry")

for cmd in (
    "r.Shadow.Virtual.Enable 0",
    "r.AntiAliasingMethod 1",
    "r.Nanite 0",
    "r.ForceLOD 0",
    "r.TextureStreaming 0",
    "r.Streaming.FullyLoadUsedTextures 1",
):
    u.SystemLibrary.execute_console_command(world, cmd)

if REVIEW_JSON:
    p = Path(REVIEW_JSON)
    if p.exists():
        p.unlink()
    u.SystemLibrary.execute_console_command(world, f"fps.shield.Review {REVIEW_JSON}")
    if p.exists():
        rep = json.loads(p.read_text("utf-8"))
        u.log(f"SHIELD_REVIEW_FINAL: {rep.get('passed')}/{rep.get('total')} passed, {rep.get('failed')} failures")
        for c in rep.get("checks", []):
            if not c.get("passed") or "third_person" in c.get("name", "") or "fx." in c.get("name", ""):
                u.log(f"  [{'PASS' if c.get('passed') else 'FAIL'}] {c.get('name')}: {c.get('detail')}")

u.SystemLibrary.execute_console_command(world, f"fps.shield.Capture3PQA {OUT_DIR}")
u.log(f"CAPTURE_3P_QA_SCRIPT_DONE {OUT_DIR}")
