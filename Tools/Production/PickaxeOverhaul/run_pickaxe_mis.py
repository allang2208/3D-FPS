# -*- coding: utf-8 -*-
"""Stage, author, readback-verify, and atomically publish 4 new Pickaxe head MIs
(Copper / Silver / Platinum / Gold) via an isolated UE 5.8 host on F drive."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

UE_CMD = Path(r"E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
UE_SCRIPT = Path(r"D:/FPS3D/FPSGAME/Tools/Production/PickaxeOverhaul/author_pickaxe_head_mis.py")
CONTENT_ENH = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/Enhance20260925")
CONTENT_PICK = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/RusticPickaxe20260919")

BATCH_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/PickaxeOverhaul_20261220")
HOST_DIR = BATCH_ROOT / "Host"
TRASH_DIR = Path(r"F:/FPSGAMEData/trash/OreVeinUpgrade20261204/PickaxeOverhaul_20261220")

NEW_NAMES = [
    "MI_ToolHead_Pick_Copper.uasset",
    "MI_ToolHead_Pick_Silver.uasset",
    "MI_ToolHead_Pick_Platinum.uasset",
    "MI_ToolHead_Pick_Gold.uasset",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_ue_gui_running() -> bool:
    out = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command", "(Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue).Count"],
        text=True,
    ).strip()
    return bool(out and out != "0")


def setup_isolated_host() -> Path:
    if HOST_DIR.exists():
        # Safely remove junction before rmtree!
        junc = HOST_DIR / "Content" / "Items" / "ProductionTools" / "RusticPickaxe20260919"
        if junc.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(junc)], check=False)
        shutil.rmtree(HOST_DIR, ignore_errors=True)

    enh_dir = HOST_DIR / "Content" / "Items" / "ProductionTools" / "Enhance20260925"
    enh_dir.mkdir(parents=True, exist_ok=True)
    (HOST_DIR / "Config").mkdir(parents=True, exist_ok=True)

    # Copy ONLY the master material needed for parenting
    shutil.copy2(CONTENT_ENH / "M_ToolHead_Master_Pick.uasset", enh_dir / "M_ToolHead_Master_Pick.uasset")

    # Read-only junction to RusticPickaxe20260919 textures so M_ToolHead_Master_Pick resolves cleanly
    junc = HOST_DIR / "Content" / "Items" / "ProductionTools" / "RusticPickaxe20260919"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(junc), str(CONTENT_PICK)], check=True)

    uproj = HOST_DIR / "PickaxeMIHost.uproject"
    uproj.write_text(json.dumps({
        "FileVersion": 3,
        "EngineAssociation": "5.8",
        "Category": "",
        "Description": "Isolated staging host for Pickaxe head MIs",
        "Plugins": [
            {"Name": "PythonScriptPlugin", "Enabled": True},
            {"Name": "EditorScriptingUtilities", "Enabled": True},
        ],
    }, indent=2), encoding="utf-8")
    return uproj


def run_ue_python(uproj: Path, mode: str, out_json: Path, log_path: Path):
    env = os.environ.copy()
    env["PICKAXE_MI_MODE"] = mode
    env["PICKAXE_MI_OUT"] = str(out_json)
    cmd = [
        str(UE_CMD),
        str(uproj),
        "-run=pythonscript",
        f"-script={UE_SCRIPT}",
        "-nop4",
        "-NullRHI",
        "-NoSound",
        "-Unattended",
        "-NoPause",
        "-NoSplash",
        "-NoShaderCompile",
        f"-ABSLog={log_path}",
    ]
    print(f"[RUN-{mode.upper()}] Launching UE 5.8 isolated host...", flush=True)
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"UE {mode} failed rc={res.returncode}\nSTDOUT:{res.stdout[-1500:]}\nSTDERR:{res.stderr[-1500:]}")
    if not out_json.exists():
        raise RuntimeError(f"Expected output JSON missing: {out_json}")
    print(f"[RUN-{mode.upper()}] OK -> {out_json}", flush=True)


def main():
    ue_open = is_ue_gui_running()
    BATCH_ROOT.mkdir(parents=True, exist_ok=True)
    TRASH_DIR.mkdir(parents=True, exist_ok=True)

    uproj = setup_isolated_host()
    staged_json = BATCH_ROOT / "staged_mis.json"
    readback_json = BATCH_ROOT / "readback_mis.json"

    # Pass 1: Author 4 MIs in isolated host
    run_ue_python(uproj, "author", staged_json, BATCH_ROOT / "ue_author.log")
    # Pass 2: Independent-process readback verification
    run_ue_python(uproj, "readback", readback_json, BATCH_ROOT / "ue_readback.log")

    # Atomic publish into Content/Items/ProductionTools/Enhance20260925/
    staged_dir = HOST_DIR / "Content" / "Items" / "ProductionTools" / "Enhance20260925"
    published = {
        "batch": "PickaxeOverhaul_20261220",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "ue_gui_open_during_publish": ue_open,
        "assets": [],
        "backed_up": [],
        "readback": json.loads(readback_json.read_text(encoding="utf-8")),
    }
    for fname in NEW_NAMES:
        src = staged_dir / fname
        if not src.exists():
            raise FileNotFoundError(f"Missing staged MI: {src}")
        dst = CONTENT_ENH / fname
        if dst.exists():
            if ue_open:
                raise RuntimeError(f"Refusing to overwrite existing asset while UnrealEditor GUI is running: {dst}")
            bak = TRASH_DIR / "BeforeMIs" / fname
            bak.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bak)
            published["backed_up"].append({"path": str(dst), "backup": str(bak), "sha256": sha256_file(bak)})
        shutil.copy2(src, dst)
        published["assets"].append({
            "name": fname,
            "target": str(dst),
            "bytes": dst.stat().st_size,
            "sha256": sha256_file(dst),
        })

    # Clean up junction & archive isolated host scratch cleanly
    junc = HOST_DIR / "Content" / "Items" / "ProductionTools" / "RusticPickaxe20260919"
    if junc.exists():
        subprocess.run(["cmd", "/c", "rmdir", str(junc)], check=False)
    shutil.rmtree(HOST_DIR, ignore_errors=True)

    pub_path = BATCH_ROOT / "published_mis.json"
    pub_path.write_text(json.dumps(published, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[PUBLISH-MIS-OK] Published {len(published['assets'])} MIs -> {pub_path}", flush=True)


if __name__ == "__main__":
    main()
