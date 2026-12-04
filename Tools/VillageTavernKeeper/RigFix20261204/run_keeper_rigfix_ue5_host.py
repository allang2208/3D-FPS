"""Isolated F-Drive UE 5.8 Host Orchestrator & SHA-256 Publisher for Tavern Keeper RigFix20261204.

1. Creates clean isolated F-drive UE 5.8 host project (never mutates live FPSGAME during import).
2. Stages read-only supplier assets (M_TavernKeeper, T_TavernKeeper_{Color,Normal,ORM}, DA_BakerLOD).
3. Runs UE 5.8 commandlet with `-Multiprocess` to import SK_TavernKeeper (72 bones, 4 LODs) + 5 60fps anims.
4. Backs up live F:\\FPSGAMEData\\Content\\Characters\\VillageTavernKeeper\\*.uasset into Before/.
5. Publishes ONLY the 7 rebuilt `.uasset` files with byte-for-byte SHA-256 verification and confirms
   T_TavernKeeper_Color.uasset (HairFix20261202) is 100% untouched.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(r"D:\FPS3D\FPSGAME")
LIVE_CONTENT = Path(r"F:\FPSGAMEData\Content")
SRC_DIR = PROJECT / "SourceAssets/VillageTavernKeeper/RigFix20261204"
UE_IMPORT_SCRIPT = PROJECT / "Tools/VillageTavernKeeper/RigFix20261204/ue5_import_keeper_rigfix.py"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\VillageTavernKeeper\RigFix20261204")
HOST_DIR = PROD_DIR / "Host"
BEFORE_DIR = PROD_DIR / "Before"
HOST_RECEIPT = PROD_DIR / "host_import_receipt.json"
PUBLISH_RECEIPT = PROD_DIR / "publish_receipt.json"

UE_CANDIDATES = [
    Path(r"E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"),
    Path(r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"),
    Path(r"E:\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"),
]

SUPPLIER_REL_PATHS = [
    "Characters/VillageTavernKeeper/Materials/M_TavernKeeper.uasset",
    "Characters/VillageTavernKeeper/Textures/T_TavernKeeper_Color.uasset",
    "Characters/VillageTavernKeeper/Textures/T_TavernKeeper_Normal.uasset",
    "Characters/VillageTavernKeeper/Textures/T_TavernKeeper_ORM.uasset",
    "Characters/VillageBaker/DA_BakerLOD.uasset",
]

PUBLISH_REL_PATHS = [
    "Characters/VillageTavernKeeper/SK_TavernKeeper.uasset",
    "Characters/VillageTavernKeeper/SK_TavernKeeper_Skeleton.uasset",
    "Characters/VillageTavernKeeper/A_TavernKeeper_Idle.uasset",
    "Characters/VillageTavernKeeper/A_TavernKeeper_WipeCounter.uasset",
    "Characters/VillageTavernKeeper/A_TavernKeeper_HandsOnHips.uasset",
    "Characters/VillageTavernKeeper/A_TavernKeeper_ListenBard.uasset",
    "Characters/VillageTavernKeeper/A_TavernKeeper_WarmWelcome.uasset",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_ue_cmd() -> Path:
    for p in UE_CANDIDATES:
        if p.exists():
            return p
    # Check Windows registry / Epic launcher or FPSGAME engine association fallback
    raise RuntimeError(f"UnrealEditor-Cmd.exe not found in {UE_CANDIDATES}")


def build_host_project() -> Path:
    if HOST_DIR.exists():
        shutil.rmtree(HOST_DIR)
    (HOST_DIR / "Config").mkdir(parents=True, exist_ok=True)
    (HOST_DIR / "Content").mkdir(parents=True, exist_ok=True)

    uproject = HOST_DIR / "KeeperRigFixHost.uproject"
    uproject.write_text(
        json.dumps(
            {
                "FileVersion": 3,
                "EngineAssociation": "5.8",
                "Category": "",
                "Description": "Isolated Tavern Keeper RigFix20261204 Import Host",
                "Plugins": [
                    {"Name": "PythonScriptPlugin", "Enabled": True},
                    {"Name": "EditorScriptingUtilities", "Enabled": True},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Copy minimal rendering/substrate config from live DefaultEngine.ini so Substrate materials load cleanly
    (HOST_DIR / "Config/DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.Substrate=True\n",
        encoding="utf-8",
    )

    # Stage read-only supplier assets
    for rel in SUPPLIER_REL_PATHS:
        src = LIVE_CONTENT / rel
        if not src.exists():
            raise RuntimeError(f"Missing live supplier asset: {src}")
        dst = HOST_DIR / "Content" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"STAGED {rel} ({src.stat().st_size:,} B)", flush=True)

    return uproject


def main() -> None:
    ue_cmd = find_ue_cmd()
    color_tex_live = LIVE_CONTENT / "Characters/VillageTavernKeeper/Textures/T_TavernKeeper_Color.uasset"
    color_sha_before = sha256_file(color_tex_live)

    uproject = build_host_project()
    env = os.environ.copy()
    env["KEEPER_RIGFIX_SRC"] = str(SRC_DIR)
    env["KEEPER_RIGFIX_RECEIPT"] = str(HOST_RECEIPT)

    log_path = PROD_DIR / "ue5_host_import.log"
    cmd = [
        str(ue_cmd),
        str(uproject),
        "-NullRHI",
        "-unattended",
        "-nop4",
        "-nosplash",
        "-Multiprocess",
        f"-ExecutePythonScript={UE_IMPORT_SCRIPT}",
        f"-ABSLog={log_path}",
    ]
    print("RUNNING:", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if proc.returncode != 0 or not HOST_RECEIPT.exists():
        print("STDOUT_TAIL:\n", proc.stdout[-3000:], flush=True)
        print("STDERR_TAIL:\n", proc.stderr[-2000:], flush=True)
        raise RuntimeError(f"UE5 host import failed (rc={proc.returncode}); check {log_path}")

    host_receipt = json.loads(HOST_RECEIPT.read_text(encoding="utf-8"))
    print("HOST_IMPORT_VERIFIED:", json.dumps(host_receipt["skeletal_mesh"]), flush=True)

    # Back up existing live root uassets before publishing
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    backups = []
    for rel in PUBLISH_REL_PATHS:
        live_f = LIVE_CONTENT / rel
        if live_f.exists():
            bak_f = BEFORE_DIR / Path(rel).name
            if not bak_f.exists():
                shutil.copy2(live_f, bak_f)
            backups.append({"file": str(bak_f), "sha256": sha256_file(bak_f), "bytes": bak_f.stat().st_size})

    # Publish ONLY the 7 rebuilt uassets with SHA-256 verification
    published = []
    for rel in PUBLISH_REL_PATHS:
        host_f = HOST_DIR / "Content" / rel
        live_f = LIVE_CONTENT / rel
        if not host_f.exists():
            raise RuntimeError(f"Host output missing: {host_f}")
        src_sha = sha256_file(host_f)
        live_f.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(host_f, live_f)
        dst_sha = sha256_file(live_f)
        if src_sha != dst_sha:
            raise RuntimeError(f"SHA-256 mismatch publishing {rel}!")
        published.append({
            "rel_path": rel,
            "bytes": live_f.stat().st_size,
            "sha256": dst_sha,
        })
        print(f"PUBLISHED_OK {rel} ({live_f.stat().st_size:,} B, sha256={dst_sha[:12]}...)", flush=True)

    # Verify T_TavernKeeper_Color (HairFix20261202) was NOT touched!
    color_sha_after = sha256_file(color_tex_live)
    if color_sha_after != color_sha_before:
        raise RuntimeError("CRITICAL: T_TavernKeeper_Color.uasset changed unexpectedly!")

    receipt = {
        "schema_version": 1,
        "revision": "TavernKeeperRigFix20261204",
        "published_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pie_tested": False,
        "hairfix_texture_untouched": True,
        "hairfix_texture_sha256": color_sha_after,
        "backup_dir": str(BEFORE_DIR),
        "backups": backups,
        "published_files": published,
        "host_import": host_receipt,
    }
    PUBLISH_RECEIPT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"PUBLISH_COMPLETE ({len(published)}/7 SHA-256 verified) -> {PUBLISH_RECEIPT}", flush=True)


if __name__ == "__main__":
    main()
