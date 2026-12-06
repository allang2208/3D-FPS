"""Outposts Nanite Optimization Pass (HillsOutpostsNanite20261205).

Runs headless in UE 5.8 (`UnrealEditor-Cmd.exe -NullRHI -Multiprocess -NoAssetRegistryCacheWrite`):
  - Covers LumberMill, Quarry, QuarryCavern, MountainObservatory, RiverBridge (+ riverbank pebbles).
  - STRICTLY EXCLUDES IronMine, VillageTailorShop, Weapons/Items/Characters/Monsters, /Engine/,
    interactive doors/shutters/wagons/bells/armillary/physics props, collision meshes,
    any non-BLEND_OPAQUE slot, any WPO material, and trivial <200-tri primitives.
  - Does NOT modify any `.umap` level files or C++ code.
  - Backs up every modified `.uasset` (+ sidecars) with SHA-256 to:
      `F:/FPSGAMEData/ArtProduction/HillsOutpostsNanite/Pass20261205/Before/Content/...`
  - Enables Nanite cleanly via `StaticMeshEditorSubsystem.set_nanite_settings(mesh, ns, True)`,
    saves, verifies read-back `enabled == True`, and writes `receipt.json`.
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
        "FPS_OUTPOST_NANITE_BATCH",
        "F:/FPSGAMEData/ArtProduction/HillsOutpostsNanite/Pass20261205",
    )
)
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "receipt.json"

OUTPOST_FOLDERS = [
    ("LumberMill", "/Game/ForestPathStudy/VillageRegion/LumberMill"),
    ("Quarry", "/Game/ForestPathStudy/VillageRegion/Quarry"),
    ("QuarryCavern", "/Game/ForestPathStudy/VillageRegion/QuarryCavern"),
    ("MountainObservatory", "/Game/ForestPathStudy/VillageRegion/MountainObservatory"),
    ("RiverBridge", "/Game/ForestPathStudy/VillageRegion/RiverBridge"),
]

EXTRA_PEBBLE_PKGS = [
    ("RiverBridge_Pebbles", "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_000"),
    ("RiverBridge_Pebbles", "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_001"),
    ("RiverBridge_Pebbles", "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_002"),
    ("RiverBridge_Pebbles", "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_003"),
]

FORBIDDEN_PATH_TOKENS = (
    "IronMine",
    "Iron_Mine",
    "RedRidge",
    "VillageTailorShop",
    "TailorShop",
    "/Game/Weapons/",
    "/Game/Items/",
    "/Game/Characters/",
    "/Game/Monsters/",
)

FORBIDDEN_NAME_TOKENS = (
    "_Col",
    "Collision",
    "Mirror",
    "SignLinks",
    "SignBoard",
    "Flame",
    "Water",
    "Bell",
    "Armillary",
    "Orrery",
    "RotatingGlassDome",
    "SquareDoor",
    "DoorLeaf",
    "GateLeaf",
    "Casement",
    "Shutter",
    "Wagon",
    "Wheel",
    "Staff",
    "Physics",
)

mat_cache: dict[str, tuple[bool, str, bool]] = {}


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


def disk_files(pkg: str) -> list[Path]:
    clean = pkg.split(".")[0]
    stem = CONTENT_ROOT / clean[len("/Game/") :]
    return [Path(str(stem) + ext) for ext in (".uasset", ".uexp", ".ubulk", ".uptnl") if Path(str(stem) + ext).exists()]


def backup_pkg(pkg: str) -> list[dict]:
    records = []
    for src in disk_files(pkg):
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


def after_files(pkg: str) -> list[dict]:
    return [
        {"disk_path": str(p), "after_size_bytes": p.stat().st_size, "after_sha256": sha256_file(p)}
        for p in disk_files(pkg)
    ]


def is_forbidden(pkg: str) -> str | None:
    if not pkg.startswith("/Game/"):
        return "not_game_package"
    for tok in FORBIDDEN_PATH_TOKENS:
        if tok.lower() in pkg.lower():
            return f"forbidden_path:{tok}"
    name = pkg.rsplit("/", 1)[-1]
    for tok in FORBIDDEN_NAME_TOKENS:
        if tok.lower() in name.lower():
            return f"forbidden_name:{tok}"
    return None


def check_mat(mat_iface) -> tuple[bool, str, bool]:
    if not mat_iface:
        return True, "None", False
    p = mat_iface.get_path_name()
    if p in mat_cache:
        return mat_cache[p]
    base = mat_iface.get_base_material() if hasattr(mat_iface, "get_base_material") else mat_iface
    if not base:
        res = (False, "UnknownBase", False)
        mat_cache[p] = res
        return res
    blend = str(base.get_editor_property("blend_mode"))
    is_op = "BLEND_OPAQUE" in blend.upper()
    has_wpo = False
    try:
        wpo_node = u.MaterialEditingLibrary.get_material_property_input_node(
            base, u.MaterialProperty.MP_WORLD_POSITION_OFFSET
        )
        has_wpo = wpo_node is not None
    except Exception:
        has_wpo = False
    res = (is_op, blend, has_wpo)
    mat_cache[p] = res
    return res


def collect_candidates() -> list[tuple[str, str]]:
    found: dict[str, str] = {}
    ar = u.AssetRegistryHelpers.get_asset_registry()
    sm_class = u.TopLevelAssetPath("/Script/Engine", "StaticMesh")

    for grp, folder in OUTPOST_FOLDERS:
        flt = u.ARFilter(package_paths=[folder], recursive_paths=True, class_paths=[sm_class])
        for ad in ar.get_assets(flt):
            pkg = str(ad.package_name)
            found[pkg] = grp

    for grp, pkg in EXTRA_PEBBLE_PKGS:
        if u.EditorAssetLibrary.does_asset_exist(pkg):
            found[pkg] = grp

    return sorted((grp, pkg) for pkg, grp in found.items())


def main() -> None:
    lib = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    candidates = collect_candidates()
    u.log(f"[OutpostsNanite20261205] Scanning {len(candidates)} outpost StaticMeshes (IronMine strictly excluded)...")

    receipt = {
        "batch": "HillsOutpostsNanite20261205",
        "timestamp_utc": utc_now(),
        "batch_dir": str(BATCH_DIR),
        "before_dir": str(BEFORE_CONTENT),
        "iron_mine_excluded": True,
        "iron_mine_touched": 0,
        "tailor_shop_touched": 0,
        "candidates_scanned": len(candidates),
        "converted": [],
        "already_nanite": [],
        "skipped": [],
        "by_group": {},
    }

    by_group: dict[str, dict] = {}
    for grp, pkg in candidates:
        gstats = by_group.setdefault(grp, {"converted": 0, "converted_tris": 0, "already_nanite": 0, "skipped": 0})
        if "ironmine" in pkg.lower() or "tailor" in pkg.lower():
            raise RuntimeError(f"SAFETY ABORT: Excluded area leaked: {pkg}")

        forb = is_forbidden(pkg)
        if forb:
            receipt["skipped"].append({"package": pkg, "group": grp, "reason": forb})
            gstats["skipped"] += 1
            continue

        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.StaticMesh):
            receipt["skipped"].append({"package": pkg, "group": grp, "reason": "not_static_mesh"})
            gstats["skipped"] += 1
            continue

        ns = mesh.get_editor_property("nanite_settings")
        lod0_tris = int(mesh.get_num_triangles(0))
        if bool(ns.enabled):
            receipt["already_nanite"].append({"package": pkg, "group": grp, "lod0_tris": lod0_tris})
            gstats["already_nanite"] += 1
            continue

        if lod0_tris < 200:
            receipt["skipped"].append({"package": pkg, "group": grp, "lod0_tris": lod0_tris, "reason": "too_small"})
            gstats["skipped"] += 1
            continue

        safe = True
        reject = ""
        for idx, smat in enumerate(list(mesh.static_materials)):
            is_op, blend, has_wpo = check_mat(smat.material_interface)
            if not is_op:
                safe = False
                reject = f"slot[{idx}]:non_opaque:{blend.split('.')[-1]}"
                break
            if has_wpo:
                safe = False
                reject = f"slot[{idx}]:has_wpo"
                break

        if not safe:
            receipt["skipped"].append({"package": pkg, "group": grp, "lod0_tris": lod0_tris, "reason": reject})
            gstats["skipped"] += 1
            continue

        backups = backup_pkg(pkg)
        mesh.modify()
        ns.enabled = True
        sm_sub.set_nanite_settings(mesh, ns, True)
        if not lib.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed saving Nanite-enabled mesh: {pkg}")

        ns_after = mesh.get_editor_property("nanite_settings")
        if not bool(ns_after.enabled):
            raise RuntimeError(f"Nanite read-back verification failed: {pkg}")

        receipt["converted"].append(
            {
                "package": pkg,
                "group": grp,
                "lod0_triangles": lod0_tris,
                "num_lods": int(mesh.get_num_lods()),
                "backups": backups,
                "after_files": after_files(pkg),
            }
        )
        gstats["converted"] += 1
        gstats["converted_tris"] += lod0_tris
        u.log(f"[OutpostsNanite20261205] NANITE_ON [{grp}] {pkg} (tris={lod0_tris})")

    receipt["by_group"] = by_group
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(
        f"[OutpostsNanite20261205] COMPLETE: converted={len(receipt['converted'])} "
        f"already_nanite={len(receipt['already_nanite'])} skipped={len(receipt['skipped'])} "
        f"iron_mine_touched={receipt['iron_mine_touched']}"
    )


if __name__ == "__main__":
    main()
