# -*- coding: utf-8 -*-
"""Stage, import, readback-verify, and atomically publish modular Pickaxe assets
into F:/FPSGAMEData/Content/Items/ProductionTools/PickaxeMods20261220/ via isolated UE 5.8 host."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

UE_CMD = Path(r"E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
UE_SCRIPT = Path(r"D:/FPS3D/FPSGAME/Tools/Production/PickaxeMods/import_pickaxe_grips_ue.py")

CONTENT_PICK = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/RusticPickaxe20260919")
CONTENT_ENH = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/Enhance20260925")
CONTENT_DEST = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/PickaxeMods20261220")

BATCH_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/PickaxeMods_20261220")
HOST_DIR = BATCH_ROOT / "Host"
TRASH_DIR = Path(r"F:/FPSGAMEData/trash/OreVeinUpgrade20261204/PickaxeMods_20261220")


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


def remove_host_safely():
    if not HOST_DIR.exists():
        return
    for rel in (
        "Content/Items/ProductionTools/RusticPickaxe20260919",
        "Content/Items/ProductionTools/Enhance20260925",
    ):
        junc = HOST_DIR / rel
        if junc.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(junc)], check=False)
    shutil.rmtree(HOST_DIR, ignore_errors=True)


def setup_isolated_host() -> Path:
    remove_host_safely()
    tools_dir = HOST_DIR / "Content" / "Items" / "ProductionTools"
    tools_dir.mkdir(parents=True, exist_ok=True)
    (HOST_DIR / "Config").mkdir(parents=True, exist_ok=True)

    # Read-only junctions to existing RusticPickaxe20260919 + Enhance20260925 (never modified!)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tools_dir / "RusticPickaxe20260919"), str(CONTENT_PICK)], check=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tools_dir / "Enhance20260925"), str(CONTENT_ENH)], check=True)

    uproj = HOST_DIR / "PickaxeModsHost.uproject"
    uproj.write_text(json.dumps({
        "FileVersion": 3,
        "EngineAssociation": "5.8",
        "Category": "",
        "Description": "Isolated staging host for Pickaxe modular grips",
        "Plugins": [
            {"Name": "PythonScriptPlugin", "Enabled": True},
            {"Name": "EditorScriptingUtilities", "Enabled": True},
        ],
    }, indent=2), encoding="utf-8")
    return uproj


def run_ue_python(uproj: Path, mode: str, out_json: Path, log_path: Path):
    env = os.environ.copy()
    env["PICKAXE_MOD_MODE"] = mode
    env["PICKAXE_MOD_OUT"] = str(out_json)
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
    print(f"[UE-{mode.upper()}] Running isolated UE 5.8 host...", flush=True)
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if res.returncode != 0 or not out_json.exists():
        tail_log = ""
        if log_path.exists():
            tail_log = "\n".join(log_path.read_text(encoding="utf-8", errors="ignore").splitlines()[-45:])
        raise RuntimeError(
            f"UE {mode} failed rc={res.returncode}\nSTDOUT:{res.stdout[-1200:]}\nSTDERR:{res.stderr[-1200:]}\nLOG:\n{tail_log}"
        )
    print(f"[UE-{mode.upper()}] PASS -> {out_json}", flush=True)


def main():
    ue_open = is_ue_gui_running()
    BATCH_ROOT.mkdir(parents=True, exist_ok=True)
    TRASH_DIR.mkdir(parents=True, exist_ok=True)

    uproj = setup_isolated_host()
    staged_json = BATCH_ROOT / "staged_grips.json"
    readback_json = BATCH_ROOT / "readback_grips.json"

    try:
        run_ue_python(uproj, "author", staged_json, BATCH_ROOT / "ue_author.log")
        run_ue_python(uproj, "readback", readback_json, BATCH_ROOT / "ue_readback.log")

        staged_root = HOST_DIR / "Content" / "Items" / "ProductionTools" / "PickaxeMods20261220"
        uassets = sorted(staged_root.rglob("*.uasset"))
        assert len(uassets) == 15 + 7 + 6, f"Expected 28 uassets (15 tex + 7 mat + 6 sm), got {len(uassets)}"

        CONTENT_DEST.mkdir(parents=True, exist_ok=True)
        published = {
            "batch": "PickaxeMods_Grips_20261220",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "ue_gui_open_during_publish": ue_open,
            "sk_probe": json.loads(staged_json.read_text(encoding="utf-8"))["sk_probe"],
            "readback": json.loads(readback_json.read_text(encoding="utf-8")),
            "assets": [],
            "backed_up": [],
        }

        for src in uassets:
            rel = src.relative_to(staged_root)
            dst = CONTENT_DEST / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                if ue_open:
                    raise RuntimeError(f"Refusing to overwrite existing asset while UnrealEditor GUI is running: {dst}")
                bak = TRASH_DIR / "BeforePublish" / rel
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bak)
                published["backed_up"].append({"path": str(dst), "backup": str(bak), "sha256": sha256_file(bak)})
            shutil.copy2(src, dst)
            published["assets"].append({
                "rel": str(rel).replace("\\", "/"),
                "target": str(dst),
                "bytes": dst.stat().st_size,
                "sha256": sha256_file(dst),
            })

        pub_path = BATCH_ROOT / "published_grips.json"
        pub_path.write_text(json.dumps(published, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[PUBLISH-OK] Published {len(published['assets'])} assets -> {pub_path}", flush=True)
        print("SK_PROBE:", json.dumps(published["sk_probe"], ensure_ascii=False, indent=2), flush=True)
    finally:
        remove_host_safely()


if __name__ == "__main__":
    main()
