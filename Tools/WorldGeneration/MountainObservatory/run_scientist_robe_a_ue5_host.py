"""Run isolated F-drive ScientistHost for zero-contention UE 5.8 D3D12 import & live QA
of Option A Deep Indigo Astronomer Long Robe SK_Obs_Scientist (4 clean Substrate materials,
4 LODs, MH_DEP=0, zero Bard dependency) and publish verified .uasset files to F:/FPSGAMEData/Content/.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

HOST = Path("F:/FPSGAMEData/ArtProduction/MountainObservatory/ScientistHost")
LIVE_CONTENT = Path("F:/FPSGAMEData/Content")
SCI_REL = Path("ForestPathStudy/VillageRegion/MountainObservatory/Scientist")
LOG_PATH = Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/Scientist_RobeA_UE5/robe_a_ue5_qa.log")
UE_CMD = Path(r"E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe")
SCRIPT = Path(r"D:\FPS3D\FPSGAME\Tools\WorldGeneration\MountainObservatory\import_scientist_robe_a_ue.py")
COMPOSE = Path(r"D:\FPS3D\FPSGAME\Tools\WorldGeneration\MountainObservatory\compose_scientist_robe_a_sheets.py")


def ensure_junction(link: Path, target: Path):
    if link.exists():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True, text=True)


def setup_host() -> Path:
    HOST.mkdir(parents=True, exist_ok=True)
    uproject = HOST / "ScientistHost.uproject"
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

    for rel in ("AsianMale_Jason", "Characters", "UI", "WorldGeneration"):
        ensure_junction(HOST / "Content" / rel, LIVE_CONTENT / rel)

    dst_sci = HOST / "Content" / SCI_REL
    dst_sci.mkdir(parents=True, exist_ok=True)
    return uproject


def calibrate_ue_textures():
    """System-Python ACES Filmic shadow calibration before UE 5.8 import:
      1. Head: warm dark-espresso matte hair (#362820) out of ACES toe crush.
      2. Robe A: gentle deep slate-indigo wool shadow lift (#222E42) so UE5 ACES Filmic preserves
         the exact Option A midnight-indigo hue & fold readability without crushing to pitch black!
    """
    import numpy as np
    from PIL import Image

    sci_src = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist")
    out_dir = sci_src / "RobeAAssembly/Textures"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Head espresso hair ACES calibration + DX normal pre-flip (zero UE post-import flip_green error!)
    h_bc = np.asarray(Image.open(sci_src / "MeshyHead/Cleaned/Textures/T_Obs_Sci_Head_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    h_n = np.asarray(Image.open(sci_src / "MeshyHead/Cleaned/Textures/T_Obs_Sci_Head_N.png").convert("RGB"), dtype=np.uint8)
    h_orm = np.asarray(Image.open(sci_src / "MeshyHead/Cleaned/Textures/T_Obs_Sci_Head_ORM.png").convert("RGB"), dtype=np.float32) / 255.0
    luma_h = 0.299 * h_bc[:, :, 0] + 0.587 * h_bc[:, :, 1] + 0.114 * h_bc[:, :, 2]
    th = np.clip((0.30 - luma_h) / 0.16, 0.0, 1.0)
    hair_w = th * th * (3.0 - 2.0 * th)
    h_lift = np.empty_like(h_bc)
    h_lift[:, :, 0] = np.clip(h_bc[:, :, 0] * 1.48 + 0.082, 0.0, 1.0)
    h_lift[:, :, 1] = np.clip(h_bc[:, :, 1] * 1.28 + 0.054, 0.0, 1.0)
    h_lift[:, :, 2] = np.clip(h_bc[:, :, 2] * 1.10 + 0.036, 0.0, 1.0)
    h_bc_out = h_bc * (1.0 - hair_w[:, :, None]) + h_lift * hair_w[:, :, None]
    r_ch = h_orm[:, :, 1]
    r_hair = np.clip(0.66 + (r_ch - 0.28) * 0.32, 0.66, 0.88)
    h_orm_out = h_orm.copy()
    h_orm_out[:, :, 1] = r_ch * (1.0 - hair_w) + r_hair * hair_w
    h_orm_out[:, :, 2] = 0.0
    h_n_dx = h_n.copy()
    h_n_dx[:, :, 1] = 255 - h_n_dx[:, :, 1]
    Image.fromarray(np.clip(h_bc_out * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(out_dir / "T_Obs_Sci_Head_BC_UE.png")
    Image.fromarray(h_n_dx).save(out_dir / "T_Obs_Sci_Head_N_UE.png")
    Image.fromarray(np.clip(h_orm_out * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(out_dir / "T_Obs_Sci_Head_ORM_UE.png")

    # 2. Option A Robe slate-indigo wool + warm chestnut leather + subtle brass ACES lift + DX normal pre-flip!
    r_bc = np.asarray(Image.open(out_dir / "T_Obs_Sci_RobeA_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    r_n = np.asarray(Image.open(out_dir / "T_Obs_Sci_RobeA_N.png").convert("RGB"), dtype=np.uint8)
    r_orm = np.asarray(Image.open(out_dir / "T_Obs_Sci_RobeA_ORM.png").convert("RGB"), dtype=np.float32) / 255.0
    luma_r = 0.299 * r_bc[:, :, 0] + 0.587 * r_bc[:, :, 1] + 0.114 * r_bc[:, :, 2]
    # Cool/neutral dark wool cloth mask (matches Option A #2C394C-#3B4A60 matte slate-indigo under UE5 ACES!)
    t_dark = np.clip((0.44 - luma_r) / 0.26, 0.0, 1.0)
    t_cool = np.clip((r_bc[:, :, 2] - r_bc[:, :, 0] + 0.045) / 0.075, 0.0, 1.0)
    indigo_w = (t_dark * t_dark * (3.0 - 2.0 * t_dark)) * t_cool
    # Warm dark leather/boot/belt shadow lift (keeps rich chestnut brown readable under ACES, skips bright hands/cream shirt!)
    t_warm_dark = np.clip((0.36 - luma_r) / 0.20, 0.0, 1.0) * (1.0 - t_cool)
    leather_w = t_warm_dark * t_warm_dark * (3.0 - 2.0 * t_warm_dark)

    r_indigo = np.empty_like(r_bc)
    # Desaturated matte slate-indigo wool (#252C38-#313B4B) matching Option A 1:1 under UE5 ACES Filmic (zero royal-blue oversaturation!)
    gray_r = luma_r
    r_desat_r = r_bc[:, :, 0] * 0.55 + gray_r * 0.45
    r_desat_g = r_bc[:, :, 1] * 0.55 + gray_r * 0.45
    r_desat_b = r_bc[:, :, 2] * 0.55 + gray_r * 0.45
    r_indigo[:, :, 0] = np.clip(r_desat_r * 1.24 + 0.072, 0.0, 1.0)
    r_indigo[:, :, 1] = np.clip(r_desat_g * 1.28 + 0.082, 0.0, 1.0)
    r_indigo[:, :, 2] = np.clip(r_desat_b * 1.35 + 0.104, 0.0, 1.0)

    r_leather = np.empty_like(r_bc)
    # Deep weathered espresso-chestnut leather matching Option A's belt, satchel & boots 1:1!
    r_leather[:, :, 0] = np.clip(r_bc[:, :, 0] * 1.18 + 0.036, 0.0, 1.0)
    r_leather[:, :, 1] = np.clip(r_bc[:, :, 1] * 1.14 + 0.028, 0.0, 1.0)
    r_leather[:, :, 2] = np.clip(r_bc[:, :, 2] * 1.10 + 0.022, 0.0, 1.0)

    r_bc_out = r_bc.copy()
    r_bc_out = r_bc_out * (1.0 - indigo_w[:, :, None]) + r_indigo * indigo_w[:, :, None]
    r_bc_out = r_bc_out * (1.0 - leather_w[:, :, None]) + r_leather * leather_w[:, :, None]

    # Ensure matte wool roughness on indigo cloth (0.78..0.92), crisp satin on leather, clean metallic sheen on brass!
    r_orm_out = r_orm.copy()
    is_brass = r_orm[:, :, 2] > 0.30
    wool_r = np.clip(0.78 + (r_orm[:, :, 1] - 0.45) * 0.32, 0.78, 0.92)
    r_orm_out[:, :, 1] = np.where(is_brass, r_orm[:, :, 1], r_orm[:, :, 1] * (1.0 - indigo_w) + wool_r * indigo_w)

    r_n_dx = r_n.copy()
    r_n_dx[:, :, 1] = 255 - r_n_dx[:, :, 1]
    Image.fromarray(np.clip(r_bc_out * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(out_dir / "T_Obs_Sci_RobeA_BC_UE.png")
    Image.fromarray(r_n_dx).save(out_dir / "T_Obs_Sci_RobeA_N_UE.png")
    Image.fromarray(np.clip(r_orm_out * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(out_dir / "T_Obs_Sci_RobeA_ORM_UE.png")
    print("[SCI-ROBEA-TEX-CAL] Wrote UE5 ACES slate-indigo Robe A + espresso Head + DX-normal maps")


def publish_outputs():
    src_sci = HOST / "Content" / SCI_REL
    dst_sci = LIVE_CONTENT / SCI_REL
    dst_sci.mkdir(parents=True, exist_ok=True)

    wanted_root = {
        "SK_Obs_Scientist.uasset",
        "SK_Obs_Scientist_Skeleton.uasset",
        "A_Obs_Scientist_StandingIdle.uasset",
    }
    wanted_mats = {
        "M_Obs_Sci_RobeA.uasset",
        "M_Obs_Sci_Head.uasset",
        "M_Obs_Sci_Glasses.uasset",
        "M_Obs_Sci_Lens.uasset",
    }
    wanted_tex = {
        "T_Obs_Sci_RobeA_BC.uasset",
        "T_Obs_Sci_RobeA_N.uasset",
        "T_Obs_Sci_RobeA_ORM.uasset",
        "T_Obs_Sci_Head_BC.uasset",
        "T_Obs_Sci_Head_N.uasset",
        "T_Obs_Sci_Head_ORM.uasset",
    }

    copied = []
    for name in sorted(wanted_root):
        sf = src_sci / name
        if not sf.exists():
            raise RuntimeError(f"Missing expected Scientist root asset: {sf}")
        shutil.copy2(sf, dst_sci / name)
        copied.append(name)

    for sub, names in (("Materials", wanted_mats), ("Textures", wanted_tex)):
        (dst_sci / sub).mkdir(parents=True, exist_ok=True)
        for name in sorted(names):
            sf = src_sci / sub / name
            if not sf.exists():
                raise RuntimeError(f"Missing expected Scientist {sub} asset: {sf}")
            shutil.copy2(sf, dst_sci / sub / name)
            copied.append(f"{sub}/{name}")

    print(f"[SCIENTIST-ROBEA-PUBLISH] Published {len(copied)} verified .uasset files to {dst_sci}: {copied}")


def main():
    calibrate_ue_textures()
    uproject = setup_host()
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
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
    print("[SCIENTIST-ROBEA-HOST] Launching isolated UE 5.8 D3D12 host...")
    res = subprocess.run(cmd, capture_output=False)
    print(f"[SCIENTIST-ROBEA-HOST] ExitCode={res.returncode}")
    if res.returncode != 0:
        sys.exit(res.returncode)
    publish_outputs()
    subprocess.run([sys.executable, str(COMPOSE)], check=True)


if __name__ == "__main__":
    main()
