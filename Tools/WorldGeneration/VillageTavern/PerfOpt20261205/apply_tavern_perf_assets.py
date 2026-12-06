"""Batch B Tavern Performance Asset Optimization (PerfOpt20261205).

Runs headless in UE 5.8 (`UnrealEditor-Cmd.exe -NullRHI`) against the project via `/Game/...` package paths:
  1. Backs up every target `.uasset` (and sidecars if any) with SHA-256 to
     `F:/FPSGAMEData/ArtProduction/HillsVillageTavern/PerfOpt20261205/Before/Content/...`.
  2. Enables Nanite cleanly on the 3 non-Nanite large structural meshes that triggered
     136-210 page VSM overlap warnings in Tavern PIE:
       - /Game/WorldGeneration/VillageTavern/PolishV2/Meshes/SM_InnTimberFrame_PolishV3
       - /Game/WorldGeneration/VillageTavern/Inn/SM_InnFloors_StoneCourt
       - /Game/WorldGeneration/TemperateHills/VillageStable/Meshes/SM_Stable_FenceRails
  3. Caps `max_texture_size = 4096` on the 4 8K Jason normal/SRMF textures (`341.6 MiB -> ~85 MiB` VRAM):
       - /Game/AsianMale_Jason/Texture/T_Body_N
       - /Game/AsianMale_Jason/Texture/T_Body_SRMF
       - /Game/AsianMale_Jason/Texture/T_Head_LOD2_N
       - /Game/AsianMale_Jason/Texture/T_Head_SRMF
  4. Saves packages, reads back verified properties, and writes `receipt.json` to F drive.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import shutil
from pathlib import Path

import unreal as u

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
CONTENT_ROOT = PROJECT_ROOT / "Content"
BATCH_DIR = Path(
    os.environ.get(
        "FPS_TAVERN_PERF_BATCH",
        "F:/FPSGAMEData/ArtProduction/HillsVillageTavern/PerfOpt20261205",
    )
)
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "receipt.json"

NANITE_MESH_PKGS = [
    "/Game/WorldGeneration/VillageTavern/PolishV2/Meshes/SM_InnTimberFrame_PolishV3",
    "/Game/WorldGeneration/VillageTavern/Inn/SM_InnFloors_StoneCourt",
    "/Game/WorldGeneration/TemperateHills/VillageStable/Meshes/SM_Stable_FenceRails",
]

TEXTURE_CAP_PKGS = [
    "/Game/AsianMale_Jason/Texture/T_Body_N",
    "/Game/AsianMale_Jason/Texture/T_Body_SRMF",
    "/Game/AsianMale_Jason/Texture/T_Head_LOD2_N",
    "/Game/AsianMale_Jason/Texture/T_Head_SRMF",
]
TARGET_MAX_TEX_SIZE = 4096


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def pkg_to_disk_files(pkg_path: str) -> list[Path]:
    clean = pkg_path.split(".")[0]
    if not clean.startswith("/Game/"):
        raise RuntimeError(f"Package path must start with /Game/: {pkg_path}")
    stem = CONTENT_ROOT / clean[len("/Game/") :]
    found = []
    for ext in (".uasset", ".uexp", ".ubulk", ".uptnl"):
        p = Path(str(stem) + ext)
        if p.exists():
            found.append(p)
    if not found:
        raise RuntimeError(f"Missing disk file for package {pkg_path} (expected {stem}.uasset)")
    return found


def backup_package(pkg_path: str) -> list[dict]:
    records = []
    for src in pkg_to_disk_files(pkg_path):
        rel = src.relative_to(CONTENT_ROOT)
        dst = BEFORE_CONTENT / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        records.append(
            {
                "disk_path": str(src),
                "backup_path": str(dst),
                "before_size_bytes": dst.stat().st_size,
                "before_sha256": sha256_file(dst),
            }
        )
    return records


def record_after_files(pkg_path: str) -> list[dict]:
    records = []
    for src in pkg_to_disk_files(pkg_path):
        records.append(
            {
                "disk_path": str(src),
                "after_size_bytes": src.stat().st_size,
                "after_sha256": sha256_file(src),
            }
        )
    return records


def audit_mesh_materials(mesh: u.StaticMesh) -> list[dict]:
    slots = []
    for idx, smat in enumerate(list(mesh.static_materials)):
        mat_iface = smat.material_interface
        blend = None
        mat_path = mat_iface.get_path_name() if mat_iface else None
        if mat_iface:
            base = mat_iface.get_base_material() if hasattr(mat_iface, "get_base_material") else mat_iface
            if base:
                try:
                    blend = str(base.get_editor_property("blend_mode"))
                except Exception:
                    blend = "unknown"
        slots.append(
            {
                "slot_index": idx,
                "slot_name": str(smat.material_slot_name),
                "material": mat_path,
                "blend_mode": blend,
            }
        )
        if blend and ("TRANSLUCENT" in blend.upper() or "ADDITIVE" in blend.upper() or "MODULATE" in blend.upper()):
            raise RuntimeError(
                f"Refusing to enable Nanite on {mesh.get_path_name()}: slot {idx} ({smat.material_slot_name}) has blend_mode={blend}"
            )
    return slots


def main() -> None:
    lib = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    receipt = {
        "batch": "PerfOpt20261205",
        "timestamp_utc": utc_now(),
        "batch_dir": str(BATCH_DIR),
        "before_dir": str(BEFORE_CONTENT),
        "nanite_meshes": [],
        "textures": [],
    }

    # 1. Enable Nanite on 3 large non-Nanite structural StaticMeshes
    for pkg in NANITE_MESH_PKGS:
        backups = backup_package(pkg)
        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError(f"Failed to load StaticMesh: {pkg}")

        slots = audit_mesh_materials(mesh)
        ns_before = mesh.get_editor_property("nanite_settings")
        before_enabled = bool(ns_before.enabled)
        lod0_tris = int(mesh.get_num_triangles(0))
        num_lods = int(mesh.get_num_lods())

        if not before_enabled:
            mesh.modify()
            ns_before.enabled = True
            sm_sub.set_nanite_settings(mesh, ns_before, True)
            if not lib.save_loaded_asset(mesh, False):
                raise RuntimeError(f"Failed to save StaticMesh after enabling Nanite: {pkg}")

        # Verify read-back
        ns_after = mesh.get_editor_property("nanite_settings")
        after_enabled = bool(ns_after.enabled)
        if not after_enabled:
            raise RuntimeError(f"Nanite verification failed (still False) on {pkg}")

        entry = {
            "package": pkg,
            "before_nanite_enabled": before_enabled,
            "after_nanite_enabled": after_enabled,
            "lod0_triangles": lod0_tris,
            "num_lods": num_lods,
            "materials": slots,
            "backups": backups,
            "after_files": record_after_files(pkg),
        }
        receipt["nanite_meshes"].append(entry)
        u.log(f"[PerfOpt20261205] NANITE OK {pkg}: {before_enabled} -> {after_enabled} (lod0_tris={lod0_tris})")

    # 2. Cap MaxTextureSize=4096 on 4 8K Jason textures
    for pkg in TEXTURE_CAP_PKGS:
        backups = backup_package(pkg)
        tex = u.load_asset(pkg)
        if not isinstance(tex, u.Texture2D):
            raise RuntimeError(f"Failed to load Texture2D: {pkg}")

        before_max = int(tex.get_editor_property("max_texture_size"))
        before_x = int(tex.blueprint_get_size_x())
        before_y = int(tex.blueprint_get_size_y())
        never_stream = bool(tex.get_editor_property("never_stream"))
        vt_stream = bool(tex.get_editor_property("virtual_texture_streaming"))
        comp = str(tex.get_editor_property("compression_settings"))

        if before_max == 0 or before_max > TARGET_MAX_TEX_SIZE:
            tex.modify()
            tex.set_editor_property("max_texture_size", TARGET_MAX_TEX_SIZE)
            if hasattr(tex, "post_edit_change"):
                tex.post_edit_change()
            if not lib.save_loaded_asset(tex, False):
                raise RuntimeError(f"Failed to save Texture2D after capping MaxTextureSize: {pkg}")

        after_max = int(tex.get_editor_property("max_texture_size"))
        after_x = int(tex.blueprint_get_size_x())
        after_y = int(tex.blueprint_get_size_y())
        if after_max != TARGET_MAX_TEX_SIZE:
            raise RuntimeError(f"MaxTextureSize verification failed on {pkg}: got {after_max}")

        entry = {
            "package": pkg,
            "before_max_texture_size": before_max,
            "after_max_texture_size": after_max,
            "before_size": [before_x, before_y],
            "after_size": [after_x, after_y],
            "never_stream": never_stream,
            "virtual_texture_streaming": vt_stream,
            "compression_settings": comp,
            "backups": backups,
            "after_files": record_after_files(pkg),
        }
        receipt["textures"].append(entry)
        u.log(
            f"[PerfOpt20261205] TEX OK {pkg}: max={before_max}->{after_max} size={before_x}x{before_y}->{after_x}x{after_y}"
        )

    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[PerfOpt20261205] RECEIPT WRITTEN: {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
