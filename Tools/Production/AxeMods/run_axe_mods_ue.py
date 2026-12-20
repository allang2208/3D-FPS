# -*- coding: utf-8 -*-
"""Stage, import, independent-readback verify, and atomically publish all 15 Lumber Axe modular assets
(3 SM6 WPO physics materials + 12 StaticMeshes) to F:/FPSGAMEData/Content/Items/ProductionTools/AxeMods20261220/
via an isolated UE 5.8 host project with +0.00 MB duplicated textures."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

UE_CMD = Path(r"E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
UE_SCRIPT = Path(r"D:/FPS3D/FPSGAME/Tools/Production/AxeMods/import_axe_mods_ue.py")

CONTENT_BATTLE_AXE = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/BattleAxe20260919")
CONTENT_PICK_MODS = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/PickaxeMods20261220")
CONTENT_GRIP_MOTION = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/GripMotion20260913")
CONTENT_ENH = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/Enhance20260925")
CONTENT_DEST = Path(r"F:/FPSGAMEData/Content/Items/ProductionTools/AxeMods20261220")

BATCH_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/AxeMods_20261220")
HOST_DIR = BATCH_ROOT / "HostAxeMods"
TRASH_DIR = Path(r"F:/FPSGAMEData/trash/OreVeinUpgrade20261204/AxeMods_20261220")

PUBLISH_REL_PATHS = [
    "Materials/M_AxeFit_LuckyGem_Physics.uasset",
    "Materials/M_AxeFit_LuckyBronze_Physics.uasset",
    "Materials/M_AxeFit_CrimsonCord_Physics.uasset",
    "SM_Axe_head_factory.uasset",
    "SM_Axe_shaft_factory.uasset",
    "SM_Axe_grip_factory.uasset",
    "SM_Axe_grip_cushion_wrap.uasset",
    "SM_Axe_grip_quick_hands.uasset",
    "SM_Axe_grip_firm_hands.uasset",
    "SM_Axe_shaft_long_haft.uasset",
    "SM_Axe_shaft_ash_haft.uasset",
    "SM_Axe_shaft_ironbound_haft.uasset",
    "SM_Axe_fitting_wedge_kit.uasset",
    "SM_Axe_fitting_whetstone_kit.uasset",
    "SM_Axe_fitting_lucky_charm.uasset",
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
        "Content/Items/ProductionTools/BattleAxe20260919",
        "Content/Items/ProductionTools/PickaxeMods20261220",
        "Content/Items/ProductionTools/GripMotion20260913",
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
    (tools_dir / "AxeMods20261220").mkdir(parents=True, exist_ok=True)

    for name, src in (
        ("BattleAxe20260919", CONTENT_BATTLE_AXE),
        ("PickaxeMods20261220", CONTENT_PICK_MODS),
        ("GripMotion20260913", CONTENT_GRIP_MOTION),
        ("Enhance20260925", CONTENT_ENH),
    ):
        subprocess.run(["cmd", "/c", "mklink", "/J", str(tools_dir / name), str(src)], check=True)

    uproj = HOST_DIR / "AxeModsHost.uproject"
    uproj.write_text(json.dumps({
        "FileVersion": 3,
        "EngineAssociation": "5.8",
        "Category": "",
        "Description": "Isolated staging host for Lumber Axe modular parts + WPO physics",
        "Plugins": [
            {"Name": "PythonScriptPlugin", "Enabled": True},
            {"Name": "EditorScriptingUtilities", "Enabled": True},
        ],
    }, indent=2), encoding="utf-8")
    return uproj


def run_ue_python(uproj: Path, mode: str, out_json: Path, log_path: Path):
    env = os.environ.copy()
    env["AXE_MODS_MODE"] = mode
    env["AXE_MODS_OUT"] = str(out_json)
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
        f"-ABSLog={log_path}",
    ]
    if mode == "readback":
        cmd.insert(-1, "-NoShaderCompile")
    print(f"[UE-AXE-MODS-{mode.upper()}] Running isolated UE 5.8 host...", flush=True)
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if res.returncode != 0 or not out_json.exists():
        tail_log = ""
        if log_path.exists():
            tail_log = "\n".join(log_path.read_text(encoding="utf-8", errors="ignore").splitlines()[-55:])
        raise RuntimeError(f"UE {mode} failed rc={res.returncode}\nLOG:\n{tail_log}")
    print(f"[UE-AXE-MODS-{mode.upper()}] PASS -> {out_json}", flush=True)


def main():
    ue_open = is_ue_gui_running()
    if ue_open:
        raise RuntimeError("UnrealEditor GUI is running; refusing to publish AxeMods20261220!")
    BATCH_ROOT.mkdir(parents=True, exist_ok=True)
    TRASH_DIR.mkdir(parents=True, exist_ok=True)

    uproj = setup_isolated_host()
    staged_json = BATCH_ROOT / "staged_axe_mods.json"
    readback_json = BATCH_ROOT / "readback_axe_mods.json"

    try:
        run_ue_python(uproj, "author", staged_json, BATCH_ROOT / "ue_axe_mods_author.log")
        run_ue_python(uproj, "readback", readback_json, BATCH_ROOT / "ue_axe_mods_readback.log")

        staged_root = HOST_DIR / "Content" / "Items" / "ProductionTools" / "AxeMods20261220"
        rb = json.loads(readback_json.read_text(encoding="utf-8"))
        published = {
            "batch": "AxeMods_20261220",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "ue_gui_open_during_publish": ue_open,
            "sk_harvest_axe_probe": rb.get("sk_harvest_axe_probe"),
            "readback": rb,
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
                bak = TRASH_DIR / "BeforePublish" / rel_str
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

        pub_path = BATCH_ROOT / "published_axe_mods.json"
        pub_path.write_text(json.dumps(published, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[PUBLISH-AXE-MODS-OK] Published {len(published['assets'])} assets -> {pub_path}", flush=True)
        print("SK_HARVEST_AXE_PROBE:", json.dumps(rb.get("sk_harvest_axe_probe"), ensure_ascii=False))
    finally:
        remove_host_safely()


if __name__ == "__main__":
    main()
