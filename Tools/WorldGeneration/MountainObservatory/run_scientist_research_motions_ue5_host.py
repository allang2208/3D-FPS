"""Isolated F-drive UE 5.8 D3D12 runner for Scientist upgraded sleeve mesh + 4 Colab 2F Study research animations:
  1. Backs up prior SK_Obs_Scientist / Skeleton / StandingIdle into F:/FPSGAMEData/ArtProduction/ObservatoryScientistMotion/R1/Before/
  2. Launches isolated ScientistHost (-d3d12 -RenderOffscreen) to import & verify all 17 .uassets + capture D3D12 renders
  3. Publishes all verified .uassets to F:/FPSGAMEData/Content/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/
  4. Composes a 2x2 UE 5.8 D3D12 verification sheet
  5. Archives unselected Colab candidates into D:/FPS3D/FPSGAME/trash/ObservatoryScientistMotionR1_20261203/ with SHA-256 manifest
  6. Writes final SHA-256 receipt -> F:/FPSGAMEData/ArtProduction/ObservatoryScientistMotion/R1/motion_import_receipt.json
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_scientist_robe_a_ue5_host as base_host  # noqa: E402

HOST = base_host.HOST
LIVE_CONTENT = base_host.LIVE_CONTENT
SCI_REL = base_host.SCI_REL
UE_CMD = base_host.UE_CMD

SCRIPT = Path(r"D:\FPS3D\FPSGAME\Tools\WorldGeneration\MountainObservatory\import_scientist_research_motions_ue.py")
BATCH_OUT = Path("F:/FPSGAMEData/ArtProduction/ObservatoryScientistMotion/R1")
BEFORE_DIR = BATCH_OUT / "Before"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/Scientist_ResearchMotions_UE5")
LOG_PATH = REVIEW_DIR / "research_motions_ue5.log"
RAW_RECEIPT = BATCH_OUT / "ue_host_import_raw.json"
FINAL_RECEIPT = BATCH_OUT / "motion_import_receipt.json"

MOTION_SRC = Path("D:/FPS3D/FPSGAME/SourceAssets/ObservatoryScientistMotion/R1")
TRASH_DIR = Path("D:/FPS3D/FPSGAME/trash/ObservatoryScientistMotionR1_20261203")

SELECTED_STEMS = {
    "StudyNotes": "sci_study_notes_v04",
    "WriteCalc": "sci_write_calc_v03",
    "PonderChin": "sci_ponder_chin_v02",
    "InspectAstrolabe": "sci_inspect_astrolabe_v04",
}

ANIM_NAMES = [
    "A_Obs_Scientist_StudyNotes.uasset",
    "A_Obs_Scientist_WriteCalc.uasset",
    "A_Obs_Scientist_PonderChin.uasset",
    "A_Obs_Scientist_InspectAstrolabe.uasset",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_existing() -> dict:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    dst_sci = LIVE_CONTENT / SCI_REL
    hashes = {}
    for rel in ("SK_Obs_Scientist.uasset", "SK_Obs_Scientist_Skeleton.uasset", "A_Obs_Scientist_StandingIdle.uasset"):
        sf = dst_sci / rel
        if sf.exists():
            bf = BEFORE_DIR / rel
            if not bf.exists():
                shutil.copy2(sf, bf)
            hashes[rel] = sha256_file(bf)
    (BEFORE_DIR / "backup_sha256.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    return hashes


def copy_with_retry(src: Path, dst: Path, retries: int = 36, delay_s: float = 5.0) -> None:
    import time

    dst.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, retries + 1):
        try:
            shutil.copy2(src, dst)
            return
        except PermissionError:
            if attempt == retries:
                raise
            print(f"[SCI-MOTION-PUBLISH] Waiting for transient read lock on {dst.name} ({attempt}/{retries})...")
            time.sleep(delay_s)


def publish_all() -> dict:
    src_sci = HOST / "Content" / SCI_REL
    dst_sci = LIVE_CONTENT / SCI_REL
    dst_sci.mkdir(parents=True, exist_ok=True)

    wanted_files = [
        "SK_Obs_Scientist.uasset",
        "SK_Obs_Scientist_Skeleton.uasset",
        "A_Obs_Scientist_StandingIdle.uasset",
        "Materials/M_Obs_Sci_RobeA.uasset",
        "Materials/M_Obs_Sci_Head.uasset",
        "Materials/M_Obs_Sci_Glasses.uasset",
        "Materials/M_Obs_Sci_Lens.uasset",
        "Textures/T_Obs_Sci_RobeA_BC.uasset",
        "Textures/T_Obs_Sci_RobeA_N.uasset",
        "Textures/T_Obs_Sci_RobeA_ORM.uasset",
        "Textures/T_Obs_Sci_Head_BC.uasset",
        "Textures/T_Obs_Sci_Head_N.uasset",
        "Textures/T_Obs_Sci_Head_ORM.uasset",
    ] + [f"Animations/{aname}" for aname in ANIM_NAMES]

    published_hashes = {}
    for rel in wanted_files:
        sf = src_sci / rel
        if not sf.exists():
            raise RuntimeError(f"Missing expected imported Scientist asset: {sf}")
        df = dst_sci / rel
        copy_with_retry(sf, df)
        published_hashes[rel] = {"bytes": df.stat().st_size, "sha256": sha256_file(df)}

    print(f"[SCI-MOTION-PUBLISH] Published {len(published_hashes)} verified .uasset files -> {dst_sci}")
    return published_hashes


def compose_d3d12_sheet() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    shots = [
        ("1. StudyNotes (研读星图手稿)", REVIEW_DIR / "01_A_Obs_Scientist_StudyNotes_UE5.png"),
        ("2. WriteCalc (推演记录笔记)", REVIEW_DIR / "02_A_Obs_Scientist_WriteCalc_UE5.png"),
        ("3. PonderChin (托腮沉思推演)", REVIEW_DIR / "03_A_Obs_Scientist_PonderChin_UE5.png"),
        ("4. InspectAstrolabe (抬手拨测星轨)", REVIEW_DIR / "04_A_Obs_Scientist_InspectAstrolabe_UE5.png"),
    ]
    font = None
    for fp in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\arial.ttf"):
        if Path(fp).exists():
            font = ImageFont.truetype(fp, 20)
            break
    w, h = 720, 900
    hdr = 42
    sheet = Image.new("RGB", (w * 2, (h + hdr) * 2), (20, 24, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, (label, path) in enumerate(shots):
        r, c = divmod(idx, 2)
        x0, y0 = c * w, r * (h + hdr)
        draw.text((x0 + 18, y0 + 10), f"UE 5.8 D3D12 | {label}", fill=(238, 222, 178), font=font)
        im = Image.open(path).convert("RGB")
        if im.size != (w, h):
            im = im.resize((w, h), Image.Resampling.LANCZOS)
        sheet.paste(im, (x0, y0 + hdr))
    out_p = REVIEW_DIR / "SCIENTIST_RESEARCH_UE5_D3D12_SHEET.png"
    sheet.save(out_p)
    print(f"[SCI-MOTION-SHEET] Saved 2x2 UE 5.8 D3D12 sheet -> {out_p}")

    neck_shots = [
        ("Front Bust (Neck & Stand Collar)", REVIEW_DIR / "neck_front_UE5.png"),
        ("3/4 Bust (Chin & Shirt V-Seam)", REVIEW_DIR / "neck_34_UE5.png"),
        ("Back/Side Nape (Collar Rim)", REVIEW_DIR / "neck_back_UE5.png"),
    ]
    if all(p.exists() for _, p in neck_shots):
        nw, nh = 680, 760
        nsheet = Image.new("RGB", (nw * 3, nh + hdr), (20, 24, 30))
        ndraw = ImageDraw.Draw(nsheet)
        for idx, (label, path) in enumerate(neck_shots):
            x0 = idx * nw
            ndraw.text((x0 + 18, 10), f"UE 5.8 D3D12 | {label}", fill=(238, 222, 178), font=font)
            im = Image.open(path).convert("RGB")
            if im.size != (nw, nh):
                im = im.resize((nw, nh), Image.Resampling.LANCZOS)
            nsheet.paste(im, (x0, hdr))
        neck_out = REVIEW_DIR / "SCIENTIST_NECK_CHECK_UE5_D3D12.png"
        nsheet.save(neck_out)
        print(f"[SCI-MOTION-SHEET] Saved 1x3 UE 5.8 D3D12 neck check -> {neck_out}")
    return out_p


def archive_unselected_candidates() -> dict:
    TRASH_DIR.mkdir(parents=True, exist_ok=True)
    manifest_p = TRASH_DIR / "archived_manifest.json"
    existing_files = []
    if manifest_p.exists():
        try:
            existing_files = json.loads(manifest_p.read_text(encoding="utf-8")).get("files", [])
        except Exception:
            existing_files = []
    moved = []
    for folder_name, keep_stem in SELECTED_STEMS.items():
        cand_dir = MOTION_SRC / folder_name / "Candidates"
        if not cand_dir.exists():
            continue
        dst_sub = TRASH_DIR / folder_name
        dst_sub.mkdir(parents=True, exist_ok=True)
        for fp in sorted(cand_dir.iterdir()):
            if not fp.is_file():
                continue
            # Keep winner NPZ/BVH + preview sheet/GIF/HTML; archive non-winning variant NPZ/BVH files cleanly!
            if fp.suffix.lower() in (".npz", ".bvh") and fp.stem != keep_stem:
                dst = dst_sub / fp.name
                h = sha256_file(fp)
                shutil.move(str(fp), str(dst))
                moved.append({"file": f"{folder_name}/{fp.name}", "sha256": h})
    all_files = existing_files + moved
    manifest = {"archived_at": datetime.now(timezone.utc).isoformat(), "moved_count": len(all_files), "files": all_files}
    manifest_p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[SCI-MOTION-TRASH] Archived {len(moved)} new ({len(all_files)} total) unselected candidate files -> {TRASH_DIR}")
    return manifest


def main() -> None:
    before_hashes = backup_existing()
    base_host.calibrate_ue_textures()
    uproject = base_host.setup_host()
    # Keep already-compiled Materials/ & Textures/ cached in ScientistHost so shaders are warm & never fall back to WorldGridMaterial!
    # Clean Animations + Mesh/Skeleton/Idle whenever SK_Obs_Scientist.fbx is newer than the cached mesh asset!
    host_sci = HOST / "Content" / SCI_REL
    host_anim = host_sci / "Animations"
    if host_anim.exists():
        for stale in host_anim.glob("*.uasset"):
            stale.unlink(missing_ok=True)
    fbx_src = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist/RobeAAssembly/SK_Obs_Scientist.fbx")
    cached_sk = host_sci / "SK_Obs_Scientist.uasset"
    if fbx_src.exists() and (not cached_sk.exists() or fbx_src.stat().st_mtime > cached_sk.stat().st_mtime):
        for nm in ("SK_Obs_Scientist.uasset", "SK_Obs_Scientist_Skeleton.uasset", "A_Obs_Scientist_StandingIdle.uasset"):
            (host_sci / nm).unlink(missing_ok=True)
        print("[SCI-MOTION-HOST] Detected updated SK_Obs_Scientist.fbx -> refreshing Mesh/Skeleton/Idle (reusing warm Materials/Textures)")
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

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
    print("[SCI-MOTION-HOST] Launching isolated UE 5.8 D3D12 host...")
    res = subprocess.run(cmd, capture_output=False)
    print(f"[SCI-MOTION-HOST] ExitCode={res.returncode}")
    if res.returncode != 0:
        sys.exit(res.returncode)

    published = publish_all()
    sheet_path = compose_d3d12_sheet()
    trash_info = archive_unselected_candidates()

    raw_data = json.loads(RAW_RECEIPT.read_text(encoding="utf-8")) if RAW_RECEIPT.exists() else {}
    receipt = {
        "imported_at": datetime.now(timezone.utc).isoformat(),
        "source_engine": "Colab HY-Motion 1.0 Lite (NVIDIA L4) + Blender 5.1 60fps Robe-Safe Polish",
        "backup_dir": str(BEFORE_DIR),
        "backup_sha256": before_hashes,
        "ue_host_report": raw_data,
        "published_dir": str(LIVE_CONTENT / SCI_REL),
        "published_assets": published,
        "d3d12_sheet": str(sheet_path),
        "trash_archive": str(TRASH_DIR),
        "archived_unselected_count": trash_info["moved_count"],
        "runtime_tested": False,
    }
    FINAL_RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SCI_MOTION_RECEIPT_WRITTEN {FINAL_RECEIPT}")


if __name__ == "__main__":
    main()
