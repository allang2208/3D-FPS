"""Run isolated F-drive BardMeshyHost for zero-contention UE 5.8 import, studio D3D12 QA,
and verified publishing of /Game/WorldGeneration/VillageTavern/BardMeshy/*.uasset (MH_DEP=0).

Follows WORKFLOW.md §4.1:
  - Isolated host: F:/FPSGAMEData/ArtProduction/HillsVillageTavern/BardFaceMeshy20261203/Host
  - Shared warm DDC: F:/FPSGAMEData/Caches/DerivedDataCache
  - Read-only junctions ONLY for Characters (DA_BakerLOD) & WorldGeneration/VillageTavern/Bard (reused M_Bard_*)
  - Writes ONLY into isolated Content/WorldGeneration/VillageTavern/BardMeshy, then publishes with SHA-256 receipt!
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image

BATCH_ROOT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageTavern/BardFaceMeshy20261203")
HOST = BATCH_ROOT / "Host"
LIVE_CONTENT = Path("F:/FPSGAMEData/Content")
REL_DIR = Path("WorldGeneration/VillageTavern/BardMeshy")
OUT_QA = Path("F:/FPSGAMEData/ArtReviews/HillsVillageTavern/BardFaceMeshy20261203/UE5_StudioQA")
LOG_PATH = OUT_QA / "bard_meshy_import_ue5.log"
UE_CMD = Path(r"E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe")
SCRIPT = Path(r"D:\FPS3D\FPSGAME\Tools\WorldGeneration\VillageTavern\Bard20261201\import_bard_meshy_ue.py")


def ensure_junction(link: Path, target: Path) -> None:
    if link.exists():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True, text=True)


def setup_host() -> Path:
    HOST.mkdir(parents=True, exist_ok=True)
    uproject = HOST / "BardMeshyHost.uproject"
    uproject.write_text(
        json.dumps(
            {
                "FileVersion": 3,
                "EngineAssociation": "5.8",
                "Plugins": [
                    {"Name": name, "Enabled": True}
                    for name in ("PythonScriptPlugin", "EditorScriptingUtilities", "GeometryScripting")
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    cfg = HOST / "Config/DefaultEngine.ini"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(
        "\n".join(
            [
                "[/Script/Engine.RendererSettings]",
                "r.SkinCache.CompileShaders=True",
                "r.Substrate=True",
                "r.Substrate.ProjectGBufferFormat=0",
                "r.VirtualTextures=True",
                "r.GPUSkin.UnlimitedBoneInfluences=True",
                "r.GPUSkin.Support16BitBoneIndex=True",
                "",
                "[/Script/WindowsTargetPlatform.WindowsTargetSettings]",
                "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12",
                "-D3D12TargetedShaderFormats=PCD3D_SM5",
                "+D3D12TargetedShaderFormats=PCD3D_SM6",
                "",
            ]
        ),
        encoding="utf-8",
    )

    # Read-only junctions ONLY for Characters (DA_BakerLOD) and Bard (reused M_Bard_* outfit materials & SM_TavernBard_Lute)
    ensure_junction(HOST / "Content/Characters", LIVE_CONTENT / "Characters")
    ensure_junction(HOST / "Content/WorldGeneration/VillageTavern/Bard", LIVE_CONTENT / "WorldGeneration/VillageTavern/Bard")

    # Isolated real output directory inside Host: wipe before full import so UE never hits stale delete_asset linkers!
    out_host_dir = HOST / "Content" / REL_DIR
    if os.environ.get("BARD_QA_ONLY") != "1" and out_host_dir.exists():
        shutil.rmtree(out_host_dir)
    out_host_dir.mkdir(parents=True, exist_ok=True)
    return uproject


def compose_studio_sheet() -> None:
    names = [
        "01_bust_front.png",
        "02_bust_34_l.png",
        "03_bust_34_r.png",
        "04_bust_side.png",
        "05_collar_back.png",
        "06_full_front.png",
    ]
    if not all((OUT_QA / n).exists() for n in names):
        return
    sz = 512
    sheet = Image.new("RGB", (sz * 3, sz * 2), (24, 26, 29))
    for i, n in enumerate(names):
        im = Image.open(OUT_QA / n).convert("RGB").resize((sz, sz), Image.Resampling.LANCZOS)
        sheet.paste(im, ((i % 3) * sz, (i // 3) * sz))
    dst = OUT_QA / "UE5_D3D12_STUDIO_SHEET.png"
    sheet.save(dst, optimize=True)
    print(f"[BARD-MESHY-QA] Composed studio sheet -> {dst}")


def publish_outputs() -> None:
    src_dir = HOST / "Content" / REL_DIR
    dst_dir = LIVE_CONTENT / REL_DIR
    before_dir = BATCH_ROOT / "Before"
    if dst_dir.exists() and any(dst_dir.rglob("*.uasset")):
        before_dir.mkdir(parents=True, exist_ok=True)
        for f in dst_dir.rglob("*.uasset"):
            rel = f.relative_to(dst_dir)
            out_b = before_dir / rel
            out_b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, out_b)

    dst_dir.mkdir(parents=True, exist_ok=True)
    expected = [
        "SK_TavernBard_Meshy.uasset",
        "SK_TavernBard_Meshy_Skeleton.uasset",
        "A_TavernBard_PlayLute_Loop.uasset",
        "Materials/M_Bard_MeshyHead.uasset",
        "Materials/M_Bard_SkinBody_Meshy.uasset",
        "Textures/T_Bard_MeshyHead_BC.uasset",
        "Textures/T_Bard_MeshyHead_N.uasset",
        "Textures/T_Bard_MeshyHead_ORM.uasset",
        "Textures/T_Bard_SkinBody_Meshy_BC.uasset",
        "Textures/T_Bard_SkinBody_Meshy_N.uasset",
    ]
    published = {}
    for rel_str in expected:
        sf = src_dir / rel_str
        if not sf.exists():
            raise RuntimeError(f"Missing expected imported .uasset: {sf}")
        df = dst_dir / rel_str
        df.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(sf, df)
        sha_s = hashlib.sha256(sf.read_bytes()).hexdigest()
        sha_d = hashlib.sha256(df.read_bytes()).hexdigest()
        assert sha_s == sha_d, f"SHA mismatch on {rel_str}"
        published[rel_str] = {"bytes": df.stat().st_size, "sha256": sha_d}

    receipt = {
        "dest_package_root": "/Game/WorldGeneration/VillageTavern/BardMeshy",
        "dest_disk_root": str(dst_dir),
        "count": len(published),
        "stale": 0,
        "assets": published,
    }
    rec_p = BATCH_ROOT / "publish_receipt.json"
    rec_p.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[BARD-MESHY-PUBLISH] Published {len(published)} verified .uasset files -> {dst_dir} (receipt={rec_p})")


def main() -> None:
    uproject = setup_host()
    OUT_QA.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(UE_CMD),
        str(uproject),
        "/Engine/Maps/Entry",
        "-run=pythonscript",
        f"-script={SCRIPT}",
        "-RenderOffscreen",
        "-AllowCommandletRendering",
        "-d3d12",
        "-Multiprocess",
        "-unattended",
        "-nop4",
        "-nosplash",
        "-NoSound",
        "-AssetGatherAll=false",
        "-NoAssetRegistryCacheWrite",
        "-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache",
        "-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen",
        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT",
        "-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False",
        "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False",
        f"-abslog={LOG_PATH}",
    ]
    print("[BARD-MESHY-HOST] Launching isolated UE 5.8 D3D12 host...")
    res = subprocess.run(cmd, capture_output=False)
    print(f"[BARD-MESHY-HOST] ExitCode={res.returncode}")
    if res.returncode != 0:
        sys.exit(res.returncode)
    compose_studio_sheet()
    publish_outputs()


if __name__ == "__main__":
    main()
