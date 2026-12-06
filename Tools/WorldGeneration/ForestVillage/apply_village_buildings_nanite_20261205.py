"""Batch R3 Village Buildings Nanite Optimization (VillageBuildingsNanite20261205).

Runs headless in UE 5.8 (`UnrealEditor-Cmd.exe -NullRHI -Multiprocess -NoAssetRegistryCacheWrite`):
  - STRICTLY EXCLUDES all TailorShop assets (`VillageTailorShop`, `*Tailor*`), all `/Engine/`,
    all `/Game/Weapons/`, `/Game/Items/`, `/Game/Characters/` (protects 1P viewmodels & outfits),
    all moving parts (signs, windmill sails/rotors, door leaves, shutters), mirrors, `*_Col`,
    any non-`BLEND_OPAQUE` material, any WPO material, and trivial `<200`-tri primitives.
  - Does NOT modify `L_AbandonedVillage.umap` (zero level-edit conflict with TailorShop dev).
  - Backs up every modified `.uasset` (+ sidecars) with SHA-256 to:
      `F:/FPSGAMEData/ArtProduction/HillsVillageNanite/Pass20261205/Before/Content/...`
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
        "FPS_VILLAGE_NANITE_BATCH",
        "F:/FPSGAMEData/ArtProduction/HillsVillageNanite/Pass20261205",
    )
)
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "receipt.json"
AUDIT_JSON = Path(
    r"C:\Users\allan\.gemini\antigravity\brain\66ccda89-2553-492c-bc10-018ee601036e\scratch\village_buildings_nanite_audit.json"
)

BUILDING_FOLDERS = [
    "/Game/WorldGeneration/TemperateHills/VillageHerbalist",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter",
    "/Game/WorldGeneration/TemperateHills/VillageBakery",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill",
    "/Game/WorldGeneration/TemperateHills/VillageStable",
    "/Game/WorldGeneration/TemperateHills/VillageWarehouse",
    "/Game/WorldGeneration/TemperateHills/OldChapel",
]

ALLOWED_EXTRA_PREFIXES = (
    "/Game/WorldGeneration/TemperateHills/",
    "/Game/WorldGeneration/VillageTavern/",
    "/Game/Building/GunAssembly",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA",
    "/Game/UnrealNormandy/StaticMeshes/SM_Stone_04A",
    "/Game/UndergroundTunnel/Meshes/Props/SM_WoodCrate01a",
    "/Game/Props/CastingStation20260926/SM_RackFile",
)

FORBIDDEN_PATH_TOKENS = (
    "VillageTailorShop",
    "TailorShop",
    "TailorDisplay",
    "TailorClerk",
    "/Game/Weapons/",
    "/Game/Items/",
    "/Game/Characters/",
)

FORBIDDEN_NAME_TOKENS = (
    "_Col",
    "Collision",
    "Mirror",
    "SignLinks",
    "SignBoard",
    "CandleFlame",
    "FlameBead",
    "HearthFlame",
    "DoorLeaf",
    "Casement",
    "Shutter",
    "Sail",
    "Rotor",
    "Vane",
    "Blade",
    "WindmillHub",
    "WindmillShaft",
    "Lute",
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


def collect_candidates() -> list[str]:
    pkgs: set[str] = set()
    ar = u.AssetRegistryHelpers.get_asset_registry()
    sm_class = u.TopLevelAssetPath("/Script/Engine", "StaticMesh")

    # 1. All StaticMeshes in approved building folders (strictly excluding VillageTailorShop)
    for folder in BUILDING_FOLDERS:
        flt = u.ARFilter(package_paths=[folder], recursive_paths=True, class_paths=[sm_class])
        for ad in ar.get_assets(flt):
            pkg = str(ad.package_name)
            if not is_forbidden(pkg):
                pkgs.add(pkg)

    # 2. All convertible StaticMeshes placed on non-TailorShop actors from our verified audit JSON
    if AUDIT_JSON.exists():
        audit = json.loads(AUDIT_JSON.read_text(encoding="utf-8"))
        for actor in audit.get("actors", []):
            lbl = actor.get("label", "")
            tags = " ".join(actor.get("tags", []))
            if "tailor" in lbl.lower() or "tailor" in tags.lower():
                continue
            for m in actor.get("non_nanite_details", []):
                if not m.get("convertible", False):
                    continue
                pkg = m.get("package", "")
                if is_forbidden(pkg):
                    continue
                if any(pkg.startswith(pref) for pref in ALLOWED_EXTRA_PREFIXES):
                    pkgs.add(pkg)

    return sorted(pkgs)


def classify_group(pkg: str) -> str:
    if "/Building/GunAssembly" in pkg:
        return "VillageGunshop_GunAssembly"
    for folder in BUILDING_FOLDERS:
        if pkg.startswith(folder + "/"):
            return folder.rsplit("/", 1)[-1]
    if "/VillageTavern/" in pkg:
        return "VillageTavern"
    if "/ForestPathStudy/" in pkg:
        return "VillageStable_RoadRocks_Shared"
    return "Village_Shared"


def main() -> None:
    lib = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    candidates = collect_candidates()
    u.log(f"[VillageNanite20261205] Scanning {len(candidates)} candidate StaticMeshes (TailorShop strictly excluded)...")

    receipt = {
        "batch": "VillageBuildingsNanite20261205",
        "timestamp_utc": utc_now(),
        "batch_dir": str(BATCH_DIR),
        "before_dir": str(BEFORE_CONTENT),
        "tailor_shop_excluded": True,
        "tailor_shop_touched": 0,
        "candidates_scanned": len(candidates),
        "converted": [],
        "already_nanite": [],
        "skipped": [],
        "by_group": {},
    }

    by_group: dict[str, dict] = {}
    for pkg in candidates:
        forb = is_forbidden(pkg)
        if forb:
            receipt["skipped"].append({"package": pkg, "reason": forb})
            continue
        if "tailor" in pkg.lower():
            raise RuntimeError(f"SAFETY ABORT: TailorShop package leaked into candidate set: {pkg}")

        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.StaticMesh):
            receipt["skipped"].append({"package": pkg, "reason": "not_static_mesh"})
            continue

        ns = mesh.get_editor_property("nanite_settings")
        lod0_tris = int(mesh.get_num_triangles(0))
        grp = classify_group(pkg)
        gstats = by_group.setdefault(grp, {"converted": 0, "converted_tris": 0, "already_nanite": 0, "skipped": 0})

        if bool(ns.enabled):
            receipt["already_nanite"].append({"package": pkg, "group": grp, "lod0_tris": lod0_tris})
            gstats["already_nanite"] += 1
            continue

        if lod0_tris < 200:
            receipt["skipped"].append({"package": pkg, "group": grp, "lod0_tris": lod0_tris, "reason": "too_small"})
            gstats["skipped"] += 1
            continue

        # Strict material check across all slots
        safe = True
        reject = ""
        slots_info = []
        for idx, smat in enumerate(list(mesh.static_materials)):
            is_op, blend, has_wpo = check_mat(smat.material_interface)
            slots_info.append({"slot": idx, "name": str(smat.material_slot_name), "blend": blend, "wpo": has_wpo})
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
            raise RuntimeError(f"Failed to save Nanite-enabled mesh: {pkg}")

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
        u.log(f"[VillageNanite20261205] NANITE_ON [{grp}] {pkg} (tris={lod0_tris})")

    receipt["by_group"] = by_group
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(
        f"[VillageNanite20261205] COMPLETE: converted={len(receipt['converted'])} "
        f"already_nanite={len(receipt['already_nanite'])} skipped={len(receipt['skipped'])} "
        f"tailor_touched={receipt['tailor_shop_touched']}"
    )


if __name__ == "__main__":
    main()
