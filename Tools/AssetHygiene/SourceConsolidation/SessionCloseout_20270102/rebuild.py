"""Isolated empty-directory rebuild & formal-entry verification tool for SessionCloseout_20270102.

Supports all 5 consolidated unique-source branches:
  - HM-ORB-V3-R01       : Procedural Blender 5.1 V3 meshes + 2x 1K RGBA VFX textures
  - HM-HP-STAIR-V7-R01  : Procedural Blender 5.1 V7 18-step descent corridor (LOD0/1/2 + .blend)
  - HM-WARMUP-CORR-R01  : Deterministic Blender 5.1 side-corridor terrain trim from MeshesV18
  - HM-BGM-20261230-R01 : Lossless 48kHz/24-bit FLAC -> bit-exact PCM WAV master decode
  - TL01-AXECHOP-R01    : Direct 48kHz/24-bit Mono Scheme-2 4-take master staging & verification

Usage:
  python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SessionCloseout_20270102/rebuild.py --all --out-dir <empty_dir>
  python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SessionCloseout_20270102/rebuild.py --id HM-ORB-V3-R01 --out-dir <empty_dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:/FPS3D/FPSGAME")
MASTERS_ROOT = ROOT / "SourceAssets/ProductionMasters_20261228/HedgeMazeCloseout_20270102"
BLENDER_CANDIDATES = [
    Path(r"E:/Program Files/Blender Foundation/Blender 5.1/blender.exe"),
    Path(r"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe"),
]

ALL_IDS = [
    "HM-ORB-V3-R01",
    "HM-HP-STAIR-V7-R01",
    "HM-WARMUP-CORR-R01",
    "HM-BGM-20261230-R01",
    "TL01-AXECHOP-R01",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pcm_sha256_and_info(wav_path: Path) -> dict:
    import soundfile as sf

    info = sf.info(str(wav_path))
    data, sr = sf.read(str(wav_path), dtype="int32", always_2d=True)
    h = hashlib.sha256(data.tobytes()).hexdigest()
    return {
        "samplerate": int(sr),
        "channels": int(data.shape[1]),
        "frames": int(data.shape[0]),
        "subtype": str(info.subtype),
        "pcm_sha256": h,
        "file_sha256": sha256_file(wav_path),
        "bytes": wav_path.stat().st_size,
    }


def find_blender() -> Path:
    for c in BLENDER_CANDIDATES:
        if c.is_file():
            return c
    raise FileNotFoundError("Blender 5.1 executable not found")


def find_ffmpeg() -> str:
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass
    for c in [Path(r"C:/Program Files/人人译视界/ffmpeg.exe")]:
        if c.is_file():
            return str(c)
    raise FileNotFoundError("ffmpeg executable not found")


def run_cmd(cmd: list[str], env: dict[str, str] | None = None) -> str:
    r = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    if r.returncode != 0:
        raise RuntimeError(
            f"Command failed ({r.returncode}): {' '.join(cmd)}\nSTDOUT:\n{r.stdout[-1500:]}\nSTDERR:\n{r.stderr[-1500:]}"
        )
    return r.stdout


def rebuild_orb(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = out_dir / "Textures"
    tex_dir.mkdir(parents=True, exist_ok=True)

    blender = find_blender()
    env_mesh = {**os.environ, "FPSGAME_ISOLATED_OUT_DIR": str(out_dir)}
    script_mesh = ROOT / "Tools/WorldGeneration/HedgeMaze/EntranceOrb/build_hm_entrance_orb_blender.py"
    run_cmd([str(blender), "--background", "--factory-startup", "--python", str(script_mesh)], env=env_mesh)

    env_tex = {**os.environ, "FPSGAME_ISOLATED_OUT_DIR": str(tex_dir)}
    script_tex = ROOT / "Tools/WorldGeneration/HedgeMaze/EntranceOrb/generate_vfx_textures.py"
    run_cmd([sys.executable, "-B", "-X", "utf8", str(script_tex)], env=env_tex)

    expected_fbx = [
        "SM_HM_Orb_SingularityCore.fbx",
        "SM_HM_Orb_CoronaFlares.fbx",
        "SM_HM_Orb_GravitationalLens.fbx",
        "SM_HM_Orb_DarkEtherSwirl.fbx",
        "SM_HM_Orb_EnergyFilaments.fbx",
        "SM_HM_Orb_GroundSiphon.fbx",
        "SM_HM_Orb_ConvergingSparks.fbx",
    ]
    expected_png = [
        "T_HM_Orb_Turbulence_RGBA.png",
        "T_HM_Orb_TendrilPlasma_RGBA.png",
    ]
    receipt_mesh = json.loads((out_dir / "blender_export_receipt_v3.json").read_text(encoding="utf-8"))
    outputs = {}
    for name in expected_fbx:
        p = out_dir / name
        assert p.is_file() and p.stat().st_size > 0, f"Missing {p}"
        outputs[name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    for name in expected_png:
        p = tex_dir / name
        assert p.is_file() and p.stat().st_size > 0, f"Missing {p}"
        outputs[f"Textures/{name}"] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}

    return {
        "id": "HM-ORB-V3-R01",
        "outDir": out_dir.as_posix(),
        "allowedInputs": [script_mesh.as_posix(), script_tex.as_posix()],
        "meshSummary": receipt_mesh.get("meshes", receipt_mesh),
        "outputs": outputs,
        "passed": True,
    }


def rebuild_hp_stairs(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    blender = find_blender()
    script = ROOT / "Tools/WorldGeneration/HedgeMaze/HiddenPassage/build_hidden_passage_architecture_blender.py"
    env = {**os.environ, "FPSGAME_ISOLATED_OUT_DIR": str(out_dir)}
    stdout = run_cmd(
        [str(blender), "--background", "--factory-startup", "--python", str(script), "--", "--descent-only"],
        env=env,
    )
    expected = [
        "SM_HM_HP_DescentCorridor.fbx",
        "SM_HM_HP_DescentCorridor_LOD1.fbx",
        "SM_HM_HP_DescentCorridor_LOD2.fbx",
        "HM_HiddenPassage_V7_DescentStairs.blend",
    ]
    outputs = {}
    for name in expected:
        p = out_dir / name
        assert p.is_file() and p.stat().st_size > 0, f"Missing {p}"
        outputs[name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}

    m0 = re.search(r"SM_HM_HP_DescentCorridor\s*\|\s*verts=\s*(\d+)\s*\|\s*tris=\s*(\d+)", stdout)
    assert m0, f"Missing LOD0 export line in Blender stdout:\n{stdout[-800:]}"
    verts0, tris0 = int(m0.group(1)), int(m0.group(2))
    assert verts0 == 16249 and tris0 == 29158, f"Unexpected topology: verts={verts0}, tris={tris0}"

    return {
        "id": "HM-HP-STAIR-V7-R01",
        "outDir": out_dir.as_posix(),
        "allowedInputs": [
            script.as_posix(),
            "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/FloorV32/02_Relief",
            "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/WallV32/02_Relief",
        ],
        "lod0Verts": verts0,
        "lod0Tris": tris0,
        "outputs": outputs,
        "passed": True,
    }


def rebuild_warmup(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    blender = find_blender()
    script = ROOT / "Tools/WorldGeneration/HedgeMaze/WarmupSideCorridors/trim_camp_terrain_side_corridors_blender.py"
    env = {**os.environ, "FPSGAME_ISOLATED_OUT_DIR": str(out_dir)}
    run_cmd([str(blender), "--background", "--factory-startup", "--python", str(script)], env=env)

    fbx = out_dir / "SM_HM_CampTerrain_SideCorridorsTrimmed.fbx"
    rec_path = out_dir / "terrain_trim_receipt.json"
    assert fbx.is_file() and fbx.stat().st_size > 0, f"Missing {fbx}"
    rec = json.loads(rec_path.read_text(encoding="utf-8"))
    assert rec.get("playable_touched") == 0, f"Playable vertices touched: {rec}"
    assert rec.get("modified_verts", 0) > 0, f"No modified vertices: {rec}"

    return {
        "id": "HM-WARMUP-CORR-R01",
        "outDir": out_dir.as_posix(),
        "allowedInputs": [
            script.as_posix(),
            "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV18/SM_HM_CampTerrain_Trimmed.fbx",
        ],
        "terrainReceipt": rec,
        "outputs": {
            fbx.name: {"bytes": fbx.stat().st_size, "sha256": sha256_file(fbx)},
            rec_path.name: {"bytes": rec_path.stat().st_size, "sha256": sha256_file(rec_path)},
        },
        "passed": True,
    }


def rebuild_bgm(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    flac = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Audio/HedgeMazeBGM_20261230/Masters/S_HedgeMazeBGM.flac")
    assert flac.is_file(), f"Missing lossless FLAC master: {flac}"
    ffmpeg = find_ffmpeg()
    out_wav = out_dir / "S_HedgeMazeBGM.wav"
    run_cmd([ffmpeg, "-y", "-i", str(flac), "-c:a", "pcm_s24le", "-ar", "48000", "-ac", "2", str(out_wav)])
    pcm = pcm_sha256_and_info(out_wav)
    assert pcm["samplerate"] == 48000 and pcm["channels"] == 2 and pcm["subtype"] == "PCM_24", f"Bad WAV format: {pcm}"

    # Verify against canonical index if already generated
    idx_path = MASTERS_ROOT / "HM-BGM-20261230-R01/index.json"
    if idx_path.is_file():
        idx = json.loads(idx_path.read_text(encoding="utf-8"))
        expected_pcm = idx.get("canonicalPcmSha256")
        if expected_pcm:
            assert pcm["pcm_sha256"] == expected_pcm, f"PCM mismatch: {pcm['pcm_sha256']} != {expected_pcm}"

    return {
        "id": "HM-BGM-20261230-R01",
        "outDir": out_dir.as_posix(),
        "allowedInputs": [flac.as_posix()],
        "flacSource": {"path": flac.as_posix(), "bytes": flac.stat().st_size, "sha256": sha256_file(flac)},
        "rebuiltWav": pcm,
        "passed": True,
    }


def rebuild_axechop(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    src_root = ROOT / "SourceAssets/ProductionTools/AxeChopAudio_20270102"
    masters_dir = src_root / "Masters"
    spec_src = src_root / "import_spec.json"
    manifest_src = masters_dir / "master_manifest.json"
    manifest = json.loads(manifest_src.read_text(encoding="utf-8"))
    expected_map = {m["asset_name"]: m["sha256"].lower() for m in manifest["masters"]}

    outputs = {}
    allowed_inputs = [spec_src.as_posix(), manifest_src.as_posix()]
    for name in ["SW_Axe_ChopWood_01", "SW_Axe_ChopWood_02", "SW_Axe_ChopWood_03", "SW_Axe_ChopWood_04"]:
        src_wav = masters_dir / f"{name}.wav"
        assert src_wav.is_file(), f"Missing master WAV: {src_wav}"
        allowed_inputs.append(src_wav.as_posix())
        dst_wav = out_dir / f"{name}.wav"
        shutil.copy2(src_wav, dst_wav)
        pcm = pcm_sha256_and_info(dst_wav)
        assert pcm["samplerate"] == 48000 and pcm["channels"] == 1 and pcm["subtype"] == "PCM_24", f"Bad WAV: {pcm}"
        assert pcm["file_sha256"].lower() == expected_map[name], f"SHA mismatch on {name}"
        outputs[f"{name}.wav"] = pcm

    shutil.copy2(spec_src, out_dir / "import_spec.json")
    return {
        "id": "TL01-AXECHOP-R01",
        "outDir": out_dir.as_posix(),
        "allowedInputs": allowed_inputs,
        "outputs": outputs,
        "passed": True,
    }


DISPATCH = {
    "HM-ORB-V3-R01": rebuild_orb,
    "HM-HP-STAIR-V7-R01": rebuild_hp_stairs,
    "HM-WARMUP-CORR-R01": rebuild_warmup,
    "HM-BGM-20261230-R01": rebuild_bgm,
    "TL01-AXECHOP-R01": rebuild_axechop,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", choices=ALL_IDS, help="Single branch ID to rebuild")
    ap.add_argument("--all", action="store_true", help="Rebuild all 5 branches")
    ap.add_argument("--out-dir", required=True, help="Empty target directory for isolated rebuild")
    ap.add_argument("--receipt", help="Optional JSON path to write rebuild results")
    args = ap.parse_args()

    ids = ALL_IDS if args.all else ([args.id] if args.id else [])
    if not ids:
        raise SystemExit("Specify --id <ID> or --all")

    out_root = Path(args.out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    results = {}
    for tid in ids:
        sub = out_root / tid if len(ids) > 1 else out_root
        if sub.exists() and any(sub.iterdir()):
            raise RuntimeError(f"Output directory must be empty for isolated rebuild: {sub}")
        print(f"[REBUILD] Starting {tid} -> {sub}", flush=True)
        res = DISPATCH[tid](sub)
        results[tid] = res
        print(f"[REBUILD] PASS {tid}", flush=True)

    if args.receipt:
        rp = Path(args.receipt)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
