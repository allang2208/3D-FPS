# -*- coding: utf-8 -*-
"""Stage, import, independent-readback verify, and atomically publish Phase 3 Pickaxe modular fittings
(9 2K PBR textures + 3 SM6 materials + 3 3-LOD fitting StaticMeshes)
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
UE_SCRIPT = Path(r"D:/FPS3D/FPSGAME/Tools/Production/PickaxeMods/import_pickaxe_fittings_ue.py")

CONTENT_PICK = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/RusticPickaxe20260919")
CONTENT_ENH = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/Enhance20260925")
CONTENT_DEST = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/PickaxeMods20261220")

BATCH_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/PickaxeMods_20261220")
HOST_DIR = BATCH_ROOT / "HostFittings"
TRASH_DIR = Path(r"F:/FPSGAMEData/trash/OreVeinUpgrade20261204/PickaxeMods_Fittings_20261220")

PUBLISH_REL_PATHS = [
    # 9 new 2K fitting PBR textures
    "Textures/T_PickaxeFit_Whetstone_BaseColor.uasset",
    "Textures/T_PickaxeFit_Whetstone_Normal.uasset",
    "Textures/T_PickaxeFit_Whetstone_ORM.uasset",
    "Textures/T_PickaxeFit_LuckyGem_BaseColor.uasset",
    "Textures/T_PickaxeFit_LuckyGem_Normal.uasset",
    "Textures/T_PickaxeFit_LuckyGem_ORM.uasset",
    "Textures/T_PickaxeFit_CrimsonCord_BaseColor.uasset",
    "Textures/T_PickaxeFit_CrimsonCord_Normal.uasset",
    "Textures/T_PickaxeFit_CrimsonCord_ORM.uasset",
    # 3 new SM6 UV0 materials
    "Materials/M_PickaxeFit_Whetstone.uasset",
    "Materials/M_PickaxeFit_LuckyGem.uasset",
    "Materials/M_PickaxeFit_CrimsonCord.uasset",
    # 3 new 3-LOD fitting StaticMeshes
    "SM_Pickaxe_fitting_wedge_kit.uasset",
    "SM_Pickaxe_fitting_whetstone_kit.uasset",
    "SM_Pickaxe_fitting_lucky_charm.uasset",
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

    subprocess.run(["cmd", "/c", "mklink", "/J", str(tools_dir / "RusticPickaxe20260919"), str(CONTENT_PICK)], check=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tools_dir / "Enhance20260925"), str(CONTENT_ENH)], check=True)
    shutil.copytree(CONTENT_DEST, tools_dir / "PickaxeMods20261220")

    uproj = HOST_DIR / "PickaxeFittingsHost.uproject"
    uproj.write_text(json.dumps({
        "FileVersion": 3,
        "EngineAssociation": "5.8",
        "Category": "",
        "Description": "Isolated staging host for Pickaxe modular fittings",
        "Plugins": [
            {"Name": "PythonScriptPlugin", "Enabled": True},
            {"Name": "EditorScriptingUtilities", "Enabled": True},
        ],
    }, indent=2), encoding="utf-8")
    return uproj


def run_ue_python(uproj: Path, mode: str, out_json: Path, log_path: Path):
    env = os.environ.copy()
    env["PICKAXE_FIT_MODE"] = mode
    env["PICKAXE_FIT_OUT"] = str(out_json)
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
    print(f"[UE-FITTINGS-{mode.upper()}] Running isolated UE 5.8 host...", flush=True)
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if res.returncode != 0 or not out_json.exists():
        tail_log = ""
        if log_path.exists():
            tail_log = "\n".join(log_path.read_text(encoding="utf-8", errors="ignore").splitlines()[-45:])
        raise RuntimeError(f"UE {mode} failed rc={res.returncode}\nLOG:\n{tail_log}")
    print(f"[UE-FITTINGS-{mode.upper()}] PASS -> {out_json}", flush=True)


def main():
    ue_open = is_ue_gui_running()
    BATCH_ROOT.mkdir(parents=True, exist_ok=True)
    TRASH_DIR.mkdir(parents=True, exist_ok=True)

    uproj = setup_isolated_host()
    staged_json = BATCH_ROOT / "staged_fittings.json"
    readback_json = BATCH_ROOT / "readback_fittings.json"

    try:
        run_ue_python(uproj, "author", staged_json, BATCH_ROOT / "ue_fittings_author.log")
        run_ue_python(uproj, "readback", readback_json, BATCH_ROOT / "ue_fittings_readback.log")

        staged_root = HOST_DIR / "Content" / "Items" / "ProductionTools" / "PickaxeMods20261220"
        published = {
            "batch": "PickaxeMods_Fittings_20261220",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "ue_gui_open_during_publish": ue_open,
            "readback": json.loads(readback_json.read_text(encoding="utf-8")),
            "assets": [],
            "backed_up": [],
        }

        for rel_str in PUBLISH_REL_PATHS:
            src = staged_root / rel_str
            if not src.exists():
                raise FileNotFoundError(f"Missing staged asset: {src}")
            dst = CONTENT_DEST / rel_str
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                if ue_open:
                    raise RuntimeError(f"Refusing to overwrite existing asset while UnrealEditor GUI is open: {dst}")
                bak = TRASH_DIR / "BeforeFittings" / rel_str
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bak)
                published["backed_up"].append({"path": str(dst), "backup": str(bak), "sha256": sha256_file(bak)})
            shutil.copy2(src, dst)
            published["assets"].append({
                "rel": rel_str,
                "target": str(dst),
                "bytes": dst.stat().st_size,
                "sha256": sha256_file(dst),
            })

        pub_path = BATCH_ROOT / "published_fittings.json"
        pub_path.write_text(json.dumps(published, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[PUBLISH-FITTINGS-OK] Published {len(published['assets'])} new assets -> {pub_path}", flush=True)
    finally:
        remove_host_safely()


if __name__ == "__main__":
    main()
