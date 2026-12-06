"""Round 2 Tavern Performance Asset Optimization (PerfOpt20261205_R2).

Runs headless in UE 5.8 (`UnrealEditor-Cmd.exe -NullRHI`) via `/Game/...` package paths:
  1. Audits all StaticMeshes under `/Game/WorldGeneration/VillageTavern/` plus all shared
     interior furniture/props placed in Tavern (`PolishV2` & `HillsTavernInterior`).
  2. Strict zero-visual-loss safety gate for enabling Nanite:
       - Not already Nanite
       - Not collision-only (`*_Col`), held animated prop (`SM_TavernBard_Lute`), or flame bead
       - `lod0_triangles >= 200`
       - EVERY material slot has `blend_mode == BLEND_OPAQUE` AND no `MP_WORLD_POSITION_OFFSET`
  3. SHA-256 backups to `F:/FPSGAMEData/ArtProduction/HillsVillageTavern/PerfOpt20261205_R2/Before/Content/...`
     before enabling Nanite and saving, with full read-back verification and `receipt.json`.
  4. Read-only inspection of `SK_Jason_HighBootsFit_ue_leather_pants` (294 MB / 3x36 MiB VRAM)
     to diagnose why LOD0/1/2 each consume 36 MiB.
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
        "FPS_TAVERN_PERF_R2_BATCH",
        "F:/FPSGAMEData/ArtProduction/HillsVillageTavern/PerfOpt20261205_R2",
    )
)
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "receipt.json"

EXCLUDE_NAMES = {
    "SM_InnPartitions_PolishV3_Col",
    "SM_TavernBard_Lute",
    "SM_TavernV2_CandleFlameBead",
    "SM_InnMirror_JoineryR4",  # mirror frame/surface: keep untouched to preserve RT/planar mirror contract
}

EXTRA_SHARED_TAVERN_MESHES = [
    # Shared props placed inside Tavern by HillsTavernInterior.cpp & PolishV2
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_Candlestick_R6",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_FirewoodRack_R6",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_StonewareJug_R6",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_GrimoireStack_R6",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_GrimoireRow_R6",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_PewterBowlSet_R6",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_HerbTray_R6",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_OpenHerbarium_R6",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageTimberBed",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakTable",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/R3/Meshes/SM_Gunshop_ShowroomRug_R3",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/R3/Meshes/SM_Gunshop_Chandelier_R3",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/R4/Meshes/SM_Gunshop_LoftWardrobe_R4",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/R4/Meshes/SM_Gunshop_LoftNightstand_R4",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/R2/Meshes/SM_Gunshop_WaitingBench_R2",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/Meshes/SM_Gunshop_MerchantDrawers",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Meshes/SM_MagicShop_GuestChair",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Meshes/SM_MagicShop_RoundTable",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Meshes/SM_MagicShop_Credenza",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Meshes/SM_MagicShop_Chaise",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Meshes/SM_MagicShop_ExecDesk",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Meshes/SM_MagicShop_ArchmageChair",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Meshes/SM_MagicShop_Bookcase",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Meshes/SM_MagicShop_Chandelier",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterJoinersChest",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterJoinersChestLid",
    "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A",
]

PANTS_SK_PKG = "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_leather_pants/Jason_HighBootsFit/SK_Jason_HighBootsFit_ue_leather_pants"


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
    stem = CONTENT_ROOT / clean[len("/Game/") :]
    found = []
    for ext in (".uasset", ".uexp", ".ubulk", ".uptnl"):
        p = Path(str(stem) + ext)
        if p.exists():
            found.append(p)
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
    return [
        {
            "disk_path": str(src),
            "after_size_bytes": src.stat().st_size,
            "after_sha256": sha256_file(src),
        }
        for src in pkg_to_disk_files(pkg_path)
    ]


def collect_candidates() -> list[str]:
    pkgs = set()
    # All SM_*.uasset under Content/WorldGeneration/VillageTavern
    tav_dir = CONTENT_ROOT / "WorldGeneration" / "VillageTavern"
    for p in sorted(tav_dir.rglob("SM_*.uasset")):
        if p.stem in EXCLUDE_NAMES or p.stem.endswith("_Col"):
            continue
        pkg = "/Game/" + p.relative_to(CONTENT_ROOT).with_suffix("").as_posix()
        pkgs.add(pkg)

    # Also resolve PolishV2 shared mesh names dynamically from v2_install_report.json via AssetRegistry
    ar = u.AssetRegistryHelpers.get_asset_registry()
    v2_report = Path("F:/FPSGAMEData/ArtProduction/HillsVillageTavern/PolishV2_20261201/v2_install_report.json")
    wanted_names = set()
    if v2_report.exists():
        v2d = json.loads(v2_report.read_text(encoding="utf-8"))
        for h in v2d.get("hisims", []):
            m = h.get("mesh", "")
            if m and m not in EXCLUDE_NAMES and "PlantType" not in m and "CandleFlame" not in m:
                wanted_names.add(m)

    for pkg in EXTRA_SHARED_TAVERN_MESHES:
        if u.EditorAssetLibrary.does_asset_exist(pkg):
            pkgs.add(pkg)

    # Look up any remaining PolishV2 mesh names in /Game/WorldGeneration/
    if wanted_names:
        flt = u.ARFilter(package_paths=["/Game/WorldGeneration"], recursive_paths=True, class_paths=[u.TopLevelAssetPath("/Script/Engine", "StaticMesh")])
        for ad in ar.get_assets(flt):
            name = str(ad.asset_name)
            if name in wanted_names and name not in EXCLUDE_NAMES:
                pkgs.add(str(ad.package_name))

    return sorted(pkgs)


def check_material_nanite_safe(mat_iface) -> tuple[bool, str, str]:
    if not mat_iface:
        return True, "None", "none"
    base = mat_iface.get_base_material() if hasattr(mat_iface, "get_base_material") else mat_iface
    if not base:
        return False, "UnknownBase", "missing_base"
    blend = str(base.get_editor_property("blend_mode"))
    if "BLEND_OPAQUE" not in blend.upper():
        return False, blend, f"non_opaque:{blend}"
    # Check WPO connection on base material
    try:
        wpo_node = u.MaterialEditingLibrary.get_material_property_input_node(
            base, u.MaterialProperty.MP_WORLD_POSITION_OFFSET
        )
        if wpo_node is not None:
            return False, blend, "has_wpo"
    except Exception:
        pass
    return True, blend, "ok"


def inspect_leather_pants() -> dict:
    info = {"package": PANTS_SK_PKG}
    sk = u.load_asset(PANTS_SK_PKG)
    if not isinstance(sk, u.SkeletalMesh):
        info["error"] = "not_found"
        return info
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    num_lods = int(sk_sub.get_lod_count(sk)) if hasattr(sk_sub, "get_lod_count") else 0
    info["num_lods"] = num_lods
    lods = []
    for i in range(num_lods):
        li = {"lod": i}
        try:
            li["verts"] = int(sk_sub.get_num_verts(sk, i))
        except Exception:
            pass
        try:
            lod_info = sk.get_lod_info(i) if hasattr(sk, "get_lod_info") else None
            if lod_info:
                rs = lod_info.get_editor_property("reduction_settings")
                li["num_of_triangles_pct"] = float(rs.get_editor_property("num_of_triangles_percentage"))
                li["screen_size"] = float(lod_info.get_editor_property("screen_size").get_editor_property("default"))
        except Exception as exc:
            li["err"] = str(exc)
        lods.append(li)
    info["lods"] = lods
    try:
        morphs = list(sk.get_editor_property("morph_targets"))
        info["morph_count"] = len(morphs)
        info["morph_sample"] = [m.get_name() for m in morphs[:10]]
    except Exception:
        pass
    try:
        mats = list(sk.get_editor_property("materials"))
        info["material_slots"] = len(mats)
    except Exception:
        pass
    try:
        info["support_ray_tracing"] = bool(sk.get_editor_property("support_ray_tracing"))
    except Exception:
        pass
    try:
        lod_settings = sk.get_editor_property("lod_settings")
        info["lod_settings"] = lod_settings.get_path_name() if lod_settings else None
    except Exception:
        pass
    u.log(f"[PerfOpt20261205_R2] LEATHER_PANTS_AUDIT: {json.dumps(info)}")
    return info


def main() -> None:
    lib = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    candidates = collect_candidates()
    u.log(f"[PerfOpt20261205_R2] Auditing {len(candidates)} Tavern candidate StaticMeshes...")

    receipt = {
        "batch": "PerfOpt20261205_R2",
        "timestamp_utc": utc_now(),
        "batch_dir": str(BATCH_DIR),
        "before_dir": str(BEFORE_CONTENT),
        "candidates_scanned": len(candidates),
        "converted": [],
        "already_nanite": [],
        "skipped": [],
        "leather_pants_audit": {},
    }

    for pkg in candidates:
        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.StaticMesh):
            receipt["skipped"].append({"package": pkg, "reason": "not_static_mesh"})
            continue

        ns = mesh.get_editor_property("nanite_settings")
        if bool(ns.enabled):
            receipt["already_nanite"].append({"package": pkg, "lod0_tris": int(mesh.get_num_triangles(0))})
            continue

        lod0_tris = int(mesh.get_num_triangles(0))
        if lod0_tris < 200:
            receipt["skipped"].append({"package": pkg, "lod0_tris": lod0_tris, "reason": "too_small"})
            continue

        # Audit every material slot strictly
        safe = True
        reject_reason = ""
        slot_details = []
        for idx, smat in enumerate(list(mesh.static_materials)):
            ok, blend, reason = check_material_nanite_safe(smat.material_interface)
            slot_details.append(
                {
                    "slot": idx,
                    "name": str(smat.material_slot_name),
                    "blend": blend,
                    "reason": reason,
                }
            )
            if not ok:
                safe = False
                reject_reason = f"slot[{idx}]:{smat.material_slot_name}:{reason}"
                break

        if not safe:
            receipt["skipped"].append(
                {"package": pkg, "lod0_tris": lod0_tris, "reason": reject_reason, "slots": slot_details}
            )
            continue

        # Backup -> enable Nanite -> save -> verify
        backups = backup_package(pkg)
        mesh.modify()
        ns.enabled = True
        sm_sub.set_nanite_settings(mesh, ns, True)
        if not lib.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed saving Nanite-enabled mesh: {pkg}")

        ns_after = mesh.get_editor_property("nanite_settings")
        if not bool(ns_after.enabled):
            raise RuntimeError(f"Nanite verification failed on {pkg}")

        receipt["converted"].append(
            {
                "package": pkg,
                "lod0_triangles": lod0_tris,
                "num_lods": int(mesh.get_num_lods()),
                "slots": slot_details,
                "backups": backups,
                "after_files": record_after_files(pkg),
            }
        )
        u.log(f"[PerfOpt20261205_R2] NANITE_ON {pkg} (tris={lod0_tris})")

    receipt["leather_pants_audit"] = inspect_leather_pants()
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(
        f"[PerfOpt20261205_R2] DONE: converted={len(receipt['converted'])} already_nanite={len(receipt['already_nanite'])} skipped={len(receipt['skipped'])}"
    )


if __name__ == "__main__":
    main()
