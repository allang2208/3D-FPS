"""Redridge Iron Mine Closure Pass (IronMineClosure20261206).

Runs headless in UE 5.8 (`UnrealEditor-Cmd.exe -run=pythonscript -NullRHI -Multiprocess -NoAssetRegistryCacheWrite`):
  1. Backs up every modified or removed asset/map with SHA-256 to:
       `F:/FPSGAMEData/ArtProduction/IronMine/Closure20261206/Before/Content/...`
  2. Loads `/Game/GameMaps/L_ForestPathVillage`, verifies streamed `L_ForestPathForest` has
     GPU-flushed `C=1.000` on Iron Mine yard & meandering valley road, executes
     `AForestVillageRegion::BakeMapRoads(TER_DIR)`, and saves `L_ForestPathVillage.umap`
     (fixes M-key World Map green-ground defect + runtime `MapRoadWeight` queries).
  3. Enables `used_with_nanite=True` on `M_IM_Adit_AbyssBlack` and enables Nanite on all 22
     eligible Opaque non-WPO Iron Mine StaticMeshes (10 Meshy hero landmarks + 11 R1 kits +
     1 R8 AditTunnelRecess), keeping WPO ground, moving wagon load/crate & HISM ore rocks non-Nanite.
  4. Verifies zero external referencers and removes the 5 unused `BlastFurnace_Ruined` assets
     from the AlwaysCook IronMine directory (~15 MB saved).
  5. Flushes async mesh/shader compilation and writes `closure_assets_receipt.json`.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import shutil
from pathlib import Path

import unreal as u

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
CONTENT_ROOT = PROJECT_ROOT / "Content"
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/IronMine/Closure20261206")
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "closure_assets_receipt.json"
TER_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2/TerrainBuild/Terrain")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
IM_MESHES = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes"
IM_MATS = "/Game/ForestPathStudy/VillageRegion/IronMine/Materials"
IM_TEX = "/Game/ForestPathStudy/VillageRegion/IronMine/Textures"

ABYSS_MAT = f"{IM_MATS}/M_IM_Adit_AbyssBlack"

NANITE_MESHES = [
    # 10 Meshy Hero Landmarks (315,584 LOD0 tris)
    f"{IM_MESHES}/SM_IM_Headframe_Restored",
    f"{IM_MESHES}/SM_IM_Headframe_Ruined",
    f"{IM_MESHES}/SM_IM_MineAdit_Restored",
    f"{IM_MESHES}/SM_IM_MineAdit_Ruined",
    f"{IM_MESHES}/SM_IM_GateArch_Restored",
    f"{IM_MESHES}/SM_IM_GateArch_Ruined",
    f"{IM_MESHES}/SM_IM_OreCrusherShed_Restored",
    f"{IM_MESHES}/SM_IM_OreCrusherShed_Ruined",
    f"{IM_MESHES}/SM_IM_WreckedOreWagon_Ruined",
    f"{IM_MESHES}/SM_IM_CollapsedMinerTent_Ruined",
    # 11 R1 Precision Kits / Cliffs / Rails / Stockpiles / Signpost (14,916 LOD0 tris)
    f"{IM_MESHES}/SM_IM_Cliff_BenchedFace",
    f"{IM_MESHES}/SM_IM_Cliff_TerraceWing",
    f"{IM_MESHES}/SM_IM_Rail_Straight_4m",
    f"{IM_MESHES}/SM_IM_Rail_Curve30_R6m",
    f"{IM_MESHES}/SM_IM_Rail_BumperStop",
    f"{IM_MESHES}/SM_IM_Rail_Broken_Ruined",
    f"{IM_MESHES}/SM_IM_MineCart_IronLoad",
    f"{IM_MESHES}/SM_IM_OreStockpile_Mound",
    f"{IM_MESHES}/SM_IM_SlagHeap_Mound",
    f"{IM_MESHES}/SM_IM_PigIron_IngotStack",
    f"{IM_MESHES}/SM_IM_MineSignpost",
    # 1 R8 Adit Tunnel Recess (slot 2 uses M_IM_Adit_AbyssBlack upgraded below)
    f"{IM_MESHES}/SM_IM_AditTunnelRecess",
]

# Delete strictly in reverse dependency order (mesh -> material -> textures)
PURGE_BLAST_FURNACE = [
    f"{IM_MESHES}/SM_IM_BlastFurnace_Ruined",
    f"{IM_MATS}/MI_SM_IM_BlastFurnace_Ruined",
    f"{IM_TEX}/T_SM_IM_BlastFurnace_Ruined_BC",
    f"{IM_TEX}/T_SM_IM_BlastFurnace_Ruined_N",
    f"{IM_TEX}/T_SM_IM_BlastFurnace_Ruined_ORM",
]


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


def disk_files(pkg: str, is_map: bool = False) -> list[Path]:
    clean = pkg.split(".")[0]
    stem = CONTENT_ROOT / clean[len("/Game/"):]
    exts = (".umap", ".uexp", ".ubulk", ".uptnl") if is_map else (".uasset", ".uexp", ".ubulk", ".uptnl")
    return [Path(str(stem) + ext) for ext in exts if Path(str(stem) + ext).exists()]


def backup_pkg(pkg: str, is_map: bool = False) -> list[dict]:
    records = []
    for src in disk_files(pkg, is_map=is_map):
        rel = src.relative_to(CONTENT_ROOT)
        dst = BEFORE_CONTENT / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        records.append({
            "disk_path": str(src),
            "backup_path": str(dst),
            "before_size_bytes": dst.stat().st_size,
            "before_sha256": sha256_file(dst),
        })
    return records


def after_files(pkg: str, is_map: bool = False) -> list[dict]:
    return [
        {
            "disk_path": str(p),
            "after_size_bytes": p.stat().st_size,
            "after_sha256": sha256_file(p),
        }
        for p in disk_files(pkg, is_map=is_map)
    ]


def resolve_base_material(mat):
    cur = mat
    while isinstance(cur, u.MaterialInstance):
        cur = cur.get_editor_property("parent")
    return cur if isinstance(cur, u.Material) else None


def check_opaque_no_wpo_nanite(mat) -> tuple[bool, str]:
    base = resolve_base_material(mat)
    if base is None:
        return False, "missing_base_material"
    blend = str(base.get_editor_property("blend_mode"))
    if "BLEND_OPAQUE" not in blend.upper():
        return False, f"non_opaque:{blend}"
    if not bool(base.get_editor_property("used_with_nanite")):
        return False, f"used_with_nanite_false:{base.get_name()}"
    try:
        wpo_node = u.MaterialEditingLibrary.get_material_property_input_node(
            base, u.MaterialProperty.MP_WORLD_POSITION_OFFSET
        )
        if wpo_node is not None:
            return False, f"has_wpo:{base.get_name()}"
    except Exception:
        pass
    return True, "ok"


def main() -> None:
    lib = u.EditorAssetLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    receipt: dict = {
        "batch": "IronMineClosure20261206",
        "timestamp_utc": utc_now(),
        "batch_dir": str(BATCH_DIR),
        "before_dir": str(BEFORE_CONTENT),
        "map_road_rebake": {},
        "material_nanite_updates": [],
        "nanite_converted": [],
        "nanite_already": [],
        "blast_furnace_purged": [],
    }

    # -------------------------------------------------------------------------
    # 1. REBAKE M-KEY WORLD MAP ROADS IN L_ForestPathVillage.umap
    # -------------------------------------------------------------------------
    u.log("[IronMineClosure20261206] Step 1: Rebaking MapRoadPaint in L_ForestPathVillage...")
    v_backups = backup_pkg(VILLAGE_MAP, is_map=True)
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed to load {VILLAGE_MAP}")

    all_actors = actors_sub.get_all_level_actors()
    ls = next(
        (a for a in all_actors if isinstance(a, u.Landscape) and "/L_ForestPathForest." in a.get_path_name()),
        None,
    )
    if not ls:
        raise RuntimeError("L_ForestPathForest Landscape actor not loaded inside L_ForestPathVillage!")

    probes = {}
    for tag, x, y in (
        ("IronMine_Center", 3800.0, -3900.0),
        ("IronMine_Road_Mid", -1816.1, 6967.7),
        ("IronMine_Road_Join", -7120.0, 17070.0),
    ):
        info = str(u.ForestVillageRegion.inspect_landscape_point(ls, u.Vector(x, y, 0.0)))
        probes[tag] = info
        if "C=1.000" not in info:
            raise RuntimeError(f"Expected C=1.000 on {tag}, got: {info}")

    region = next(
        a for a in all_actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    if not region.bake_map_roads(str(TER_DIR)):
        raise RuntimeError("region.bake_map_roads(TER_DIR) returned False!")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError(f"Failed saving {VILLAGE_MAP}")

    receipt["map_road_rebake"] = {
        "map": VILLAGE_MAP,
        "ter_dir": str(TER_DIR),
        "landscape_probes": probes,
        "backups": v_backups,
        "after_files": after_files(VILLAGE_MAP, is_map=True),
    }
    u.log("[IronMineClosure20261206] Step 1 DONE: Saved L_ForestPathVillage with updated MapRoadPaint.")

    # -------------------------------------------------------------------------
    # 2. ENABLE used_with_nanite ON M_IM_Adit_AbyssBlack & NANITE ON 22 MESHES
    # -------------------------------------------------------------------------
    u.log("[IronMineClosure20261206] Step 2: Enabling Nanite on 22 Iron Mine static meshes...")
    abyss_mat = u.load_asset(ABYSS_MAT)
    if not isinstance(abyss_mat, u.Material):
        raise RuntimeError(f"Missing material {ABYSS_MAT}")
    if not bool(abyss_mat.get_editor_property("used_with_nanite")):
        m_backups = backup_pkg(ABYSS_MAT)
        abyss_mat.modify()
        abyss_mat.set_editor_property("used_with_nanite", True)
        u.MaterialEditingLibrary.recompile_material(abyss_mat)
        if not lib.save_loaded_asset(abyss_mat, False):
            raise RuntimeError(f"Failed saving {ABYSS_MAT}")
        if not bool(abyss_mat.get_editor_property("used_with_nanite")):
            raise RuntimeError(f"Read-back failed for used_with_nanite on {ABYSS_MAT}")
        receipt["material_nanite_updates"].append({
            "package": ABYSS_MAT,
            "backups": m_backups,
            "after_files": after_files(ABYSS_MAT),
        })

    total_tris = 0
    for pkg in NANITE_MESHES:
        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError(f"Missing StaticMesh: {pkg}")

        lod0_tris = int(mesh.get_num_triangles(0))
        ns = mesh.get_editor_property("nanite_settings")
        if bool(ns.enabled):
            receipt["nanite_already"].append({"package": pkg, "lod0_triangles": lod0_tris})
            continue

        for idx, smat in enumerate(list(mesh.static_materials)):
            ok, reason = check_opaque_no_wpo_nanite(smat.material_interface)
            if not ok:
                raise RuntimeError(f"Material safety gate rejected {pkg} slot[{idx}]: {reason}")

        backups = backup_pkg(pkg)
        mesh.modify()
        ns.enabled = True
        sm_sub.set_nanite_settings(mesh, ns, True)
        if not lib.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed saving Nanite mesh: {pkg}")

        ns_after = mesh.get_editor_property("nanite_settings")
        if not bool(ns_after.enabled):
            raise RuntimeError(f"Nanite read-back failed for: {pkg}")

        total_tris += lod0_tris
        receipt["nanite_converted"].append({
            "package": pkg,
            "lod0_triangles": lod0_tris,
            "num_lods": int(mesh.get_num_lods()),
            "backups": backups,
            "after_files": after_files(pkg),
        })
        u.log(f"[IronMineClosure20261206] NANITE_ON {pkg} (tris={lod0_tris})")

    receipt["nanite_converted_count"] = len(receipt["nanite_converted"])
    receipt["nanite_converted_total_lod0_tris"] = total_tris

    # -------------------------------------------------------------------------
    # 3. PURGE 5 UNUSED BLAST FURNACE ASSETS (WITH REF CHECK & SHA-256 BACKUP)
    # -------------------------------------------------------------------------
    u.log("[IronMineClosure20261206] Step 3: Purging unused BlastFurnace_Ruined assets...")
    purge_set = set(PURGE_BLAST_FURNACE)
    purged_bytes = 0
    for pkg in PURGE_BLAST_FURNACE:
        if not lib.does_asset_exist(pkg):
            receipt["blast_furnace_purged"].append({"package": pkg, "status": "already_absent"})
            continue
        refs = [str(r) for r in lib.find_package_referencers_for_asset(pkg, False)]
        ext_refs = [r for r in refs if r not in purge_set]
        if ext_refs:
            raise RuntimeError(f"Refusing to delete {pkg}: external referencers exist: {ext_refs}")
        backups = backup_pkg(pkg)
        sz = sum(b["before_size_bytes"] for b in backups)
        if not lib.delete_asset(pkg):
            raise RuntimeError(f"delete_asset failed for {pkg}")
        if lib.does_asset_exist(pkg):
            raise RuntimeError(f"Asset still exists after delete: {pkg}")
        purged_bytes += sz
        receipt["blast_furnace_purged"].append({
            "package": pkg,
            "status": "deleted",
            "freed_bytes": sz,
            "backups": backups,
        })
        u.log(f"[IronMineClosure20261206] DELETED {pkg} ({sz} bytes)")

    receipt["blast_furnace_freed_bytes"] = purged_bytes

    # Flush async asset/shader compilation cleanly before commandlet exit
    u.ForestVillageRegion.flush_all_shader_compilation()

    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    u.log(
        f"[IronMineClosure20261206] COMPLETE: map_rebaked=True nanite_converted={len(receipt['nanite_converted'])} "
        f"tris={total_tris} purged={len(receipt['blast_furnace_purged'])} freed_mb={purged_bytes/1048576.0:.2f}"
    )


if __name__ == "__main__":
    main()
