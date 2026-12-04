"""Run isolated F-drive KitchenHearthHost for zero-contention UE 5.8 import
and verified SHA-256 publishing of /Game/WorldGeneration/VillageTavern/KitchenHearth/*.uasset.

Follows WORKFLOW.md §4.1:
  - Isolated host: F:/FPSGAMEData/ArtProduction/HillsVillageTavern/KitchenHearth20261203/Host
  - Shared warm DDC: F:/FPSGAMEData/Caches/DerivedDataCache
  - Stages read-only masonry/iron supplier packages (HearthStone, Soot, Iron)
  - Saves upgraded SM_TavernCookHearth + SM_TavernCookHearthRuined + 4 PBR materials + 13 textures
  - Backs up previous live .uasset files into Before/ before publishing!
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

BATCH_ROOT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageTavern/KitchenHearth20261203")
HOST = BATCH_ROOT / "Host"
LIVE_CONTENT = Path("F:/FPSGAMEData/Content")
REL_DIR = Path("WorldGeneration/VillageTavern/KitchenHearth")
OUT_QA = Path("F:/FPSGAMEData/ArtReviews/HillsVillageTavern/KitchenHearth20261203")
LOG_PATH = OUT_QA / "hearth_import_ue5.log"
UE_CMD = Path(r"E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe")
TOOL_DIR = Path(__file__).resolve().parent
SCRIPT = TOOL_DIR / "import_hearth.py"


def stage_suppliers(stage_dir: Path) -> None:
    inputs = json.loads((TOOL_DIR / "surfaces.json").read_text(encoding="utf-8"))
    pending = [v for k, v in inputs.items() if not k.startswith("Quixel")]
    seen: set[str] = set()
    while pending:
        pkg = pending.pop()
        if pkg in seen:
            continue
        seen.add(pkg)
        rel = Path(pkg.removeprefix("/Game/") + ".uasset")
        src = LIVE_CONTENT / rel
        if not src.is_file():
            continue
        dst = stage_dir / "Content" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        for ext in (".ubulk", ".uexp", ".uptnl"):
            pl = src.with_suffix(ext)
            if pl.exists():
                shutil.copy2(pl, dst.with_suffix(ext))
        data = src.read_bytes()
        for imp in set(re.findall(rb"/Game/[a-zA-Z0-9_/-]+", data)):
            ref = imp.decode("ascii")
            if ref not in seen and (LIVE_CONTENT / (ref[6:] + ".uasset")).is_file():
                pending.append(ref)
    print(f"[HEARTH-HOST] Staged {len(seen)} read-only supplier packages.", flush=True)


def setup_host() -> Path:
    if HOST.exists():
        shutil.rmtree(HOST)
    (HOST / "Content").mkdir(parents=True, exist_ok=True)
    (HOST / "Config").mkdir(parents=True, exist_ok=True)
    uproject = HOST / "KitchenHearthHost.uproject"
    uproject.write_text(
        json.dumps(
            {
                "FileVersion": 3,
                "EngineAssociation": "5.8",
                "Plugins": [
                    {"Name": "PythonScriptPlugin", "Enabled": True},
                    {"Name": "EditorScriptingUtilities", "Enabled": True},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (HOST / "Config/DefaultEngine.ini").write_text(
        "\n".join(
            [
                "[ConsoleVariables]",
                "Interchange.FeatureFlags.Import.FBX=0",
                "",
                "[/Script/Engine.RendererSettings]",
                "r.Substrate=True",
                "r.Substrate.ProjectGBufferFormat=0",
                "r.VirtualTextures=True",
                "",
            ]
        ),
        encoding="utf-8",
    )
    stage_suppliers(HOST)
    (HOST / "Content" / REL_DIR).mkdir(parents=True, exist_ok=True)
    return uproject


def publish_outputs() -> None:
    saved_json = HOST / "saved.json"
    if not saved_json.exists():
        raise RuntimeError(f"Missing saved.json from import_hearth.py in {HOST}")
    names = json.loads(saved_json.read_text(encoding="utf-8"))
    src_dir = HOST / "Content" / REL_DIR
    dst_dir = LIVE_CONTENT / REL_DIR
    before_dir = BATCH_ROOT / "Before"
    if before_dir.exists() and any(before_dir.glob("*.uasset")):
        before_dir = BATCH_ROOT / "Before_WoodRedesign"
    if dst_dir.exists() and any(dst_dir.glob("*.uasset")):
        before_dir.mkdir(parents=True, exist_ok=True)
        for f in dst_dir.glob("*"):
            if f.is_file():
                shutil.copy2(f, before_dir / f.name)

    dst_dir.mkdir(parents=True, exist_ok=True)
    published = {}
    for name in names:
        for ext in (".uasset", ".uexp", ".ubulk", ".uptnl"):
            sf = src_dir / (name + ext)
            if not sf.exists():
                if ext == ".uasset":
                    raise RuntimeError(f"Missing expected hearth asset: {sf}")
                continue
            df = dst_dir / sf.name
            shutil.copy2(sf, df)
            sha_s = hashlib.sha256(sf.read_bytes()).hexdigest()
            sha_d = hashlib.sha256(df.read_bytes()).hexdigest()
            assert sha_s == sha_d, f"SHA mismatch on {sf.name}"
            published[sf.name] = {"bytes": df.stat().st_size, "sha256": sha_d}

    receipt = {
        "dest_package_root": "/Game/WorldGeneration/VillageTavern/KitchenHearth",
        "dest_disk_root": str(dst_dir),
        "count": len(published),
        "assets": published,
    }
    rec_p = BATCH_ROOT / "publish_receipt.json"
    rec_p.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    shutil.copy2(saved_json, TOOL_DIR.parents[3] / "SourceAssets/HillsVillageTavern/KitchenHearth/saved.json")
    print(f"[HEARTH-PUBLISH] Published {len(published)} verified files -> {dst_dir} (receipt={rec_p})", flush=True)


def main() -> None:
    OUT_QA.mkdir(parents=True, exist_ok=True)
    uproject = setup_host()
    cmd = [
        str(UE_CMD),
        str(uproject),
        "/Engine/Maps/Entry",
        "-run=pythonscript",
        f"-script={SCRIPT}",
        "-unattended",
        "-nop4",
        "-nosplash",
        "-NoSound",
        "-NullRHI",
        "-Multiprocess",
        "-NoAssetRegistryCacheWrite",
        "-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache",
        "-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen",
        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT",
        "-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False",
        "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False",
        f"-abslog={LOG_PATH}",
    ]
    print("[HEARTH-HOST] Launching isolated UE 5.8 NullRHI host...", flush=True)
    res = subprocess.run(cmd, capture_output=False)
    print(f"[HEARTH-HOST] ExitCode={res.returncode}", flush=True)
    if res.returncode != 0:
        sys.exit(res.returncode)
    publish_outputs()


if __name__ == "__main__":
    main()
