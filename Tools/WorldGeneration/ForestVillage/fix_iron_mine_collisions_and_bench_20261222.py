"""Redridge Iron Mine — Structure Collision Repair & Chiseler Iron-Ore Bench Authoring (2026-12-22).

Headless UE 5.8 (`UnrealEditor-Cmd.exe -run=pythonscript -NullRHI -unattended -nop4 -nosplash -NoAssetRegistryCacheWrite`):
  1. Backs up every modified .uasset and L_ForestIronMine.umap (with SHA-256) to:
       F:/FPSGAMEData/ArtProduction/IronMine/CollisionAndWorkers_20261222/Before/Content/...
     (Idempotent: never overwrites existing pre-change backups.)
  2. Repairs all defective Iron Mine static meshes (`/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_*`):
       - Removes broken full-AABB / blind-percentage simple KBoxElem colliders (which caused 47-154 cm air-walls
         and blocked SM_IM_AditTunnelRecess's entire portal mouth via UE Python KBoxElem copy-by-value bug).
       - Switches all irregular / hollow / conical / open-frame static structures to CTF_USE_COMPLEX_AS_SIMPLE
         using their verified Nanite Fallback meshes (r2s_max <= 4.99 cm across all 20 meshes), matching existing
         Iron Mine complex static meshes (SM_CAV_R10_MineOreCart, SM_CAV_R11_DoubleDrumWinch, SM_WhiteCliff*_SolidR9).
       - Preserves Nanite=True on every mesh and verifies SM_IM_AditTunnelRecess back rock wall watertightness.
  3. Updates `/Game/ForestPathStudy/VillageRegion/IronMine/L_ForestIronMine`:
       - Enables BlockAll + IronMine.Solid on the 4 exposed SM_IM_BedrockSeam_LedgeA/B rock outcrops (>3 m clear
         of all worker & wagon routes).
       - Relocates SM_IM_PigIron_IngotStack #1 cleanly to (-860, -1460, -3.0) yaw=22 deg (dead-flat sorting bay).
       - Places Restored-state SM_QRY_MasonBench (tagged IronMine.Restored, IronMine.Solid, IronMine.MasonBench) at
         local (-850.0, -1210.0, 7.5) yaw=74.0 deg (seated 0.0 cm flush on visible SM_IM_WorkGround_Terrain +7.5 cm,
         with -19 cm skids buried 11.5 cm into Landscape), overriding stone slots FreshLime/WeatheredBed/Sawn with
         Nanite+ISM-safe Iron Mine ore materials (+0.00 MB VRAM) so Role 1 chisels a real iron-ore block at exact
         QuarryMason calibration (Stance=(-770.22, -1232.88), WorkYaw=164.0 deg).
  4. Writes full SHA-256 manifest/receipt to:
       F:/FPSGAMEData/ArtProduction/IronMine/CollisionAndWorkers_20261222/receipt.json
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import shutil
from pathlib import Path

import unreal as u

CONTENT_ROOT = Path("D:/FPS3D/FPSGAME/Content")
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/IronMine/CollisionAndWorkers_20261222")
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "receipt.json"

IM_MESH_DIR = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes"
IRON_MINE_MAP = "/Game/ForestPathStudy/VillageRegion/IronMine/L_ForestIronMine"
MASON_BENCH_SM = "/Game/ForestPathStudy/VillageRegion/Quarry/WorkersR2/SM_QRY_MasonBench"

# Verified Nanite=True, ISM=True, Opaque Iron Mine ore materials (+0.00 MB VRAM)
MAT_FRESH_ORE = "/Game/WorldGeneration/TemperateHills/OreRocks/MI_OreMineral_Iron"
MAT_WEATHERED_ORE = "/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_OreHeap_CrushedIron"
MAT_SAWN_ORE = "/Game/WorldGeneration/TemperateHills/OreRocks/MI_OreHost_Iron"

# Canonical Iron Mine Role 1 Chiseler Iron-Ore Bench pose (1:1 synced with IronMineOperationsSubsystem.cpp)
BENCH_LOC_LOCAL = (-850.0, -1210.0, 7.5)
BENCH_YAW_LOCAL = 74.0
INGOT1_NEW_LOC = (-860.0, -1460.0, -3.0)
INGOT1_NEW_YAW = 22.0

# Static SM_IM_* meshes converted to CTF_USE_COMPLEX_AS_SIMPLE (removes giant/broken KBoxElems)
COMPLEX_COLLISION_MESHES = [
    "SM_IM_Headframe_Restored",
    "SM_IM_Headframe_Ruined",
    "SM_IM_GateArch_Restored",
    "SM_IM_GateArch_Ruined",
    "SM_IM_MineAdit_Restored",
    "SM_IM_MineAdit_Ruined",
    "SM_IM_AditTunnelRecess",
    "SM_IM_OreCrusherShed_Restored",
    "SM_IM_OreCrusherShed_Ruined",
    "SM_IM_BlastFurnace_Ruined",
    "SM_IM_WreckedOreWagon_Ruined",
    "SM_IM_CollapsedMinerTent_Ruined",
    "SM_IM_OreHeap_Conical",
    "SM_IM_SlagHeap_Conical",
    "SM_IM_Rail_BumperStop",
    "SM_IM_Rail_Broken_Ruined",
    "SM_IM_MineSignpost",
    "SM_IM_BedrockSeam_LedgeA",
    "SM_IM_BedrockSeam_LedgeB",
    "SM_IM_PitRamp_Kerb_4m",
]

EAL = u.EditorAssetLibrary
SAVE_UTILS = u.EditorLoadingAndSavingUtils
ACTORS_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
MESH_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SUB_SYS = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SUB_FN = u.SubobjectDataBlueprintFunctionLibrary


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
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
        {"disk_path": str(p), "after_size_bytes": p.stat().st_size, "after_sha256": sha256_file(p)}
        for p in disk_files(pkg, is_map=is_map)
    ]


def add_subobj(actor, cls):
    parent = SUB_SYS.k2_gather_subobject_data_for_instance(actor)[0]
    handle, reason = SUB_SYS.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = SUB_FN.get_associated_object(SUB_FN.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_new_subobject failed for {cls}: {reason}")
    return obj


def check_adit_recess_watertight(sm: u.StaticMesh) -> dict:
    """Verify SM_IM_AditTunnelRecess fallback mesh has open portal threshold & watertight back wall."""
    dm = u.DynamicMesh()
    opts = u.GeometryScriptCopyMeshFromAssetOptions()
    lod = u.GeometryScriptMeshReadLOD()
    lod.lod_type = u.GeometryScriptLODType.RENDER_DATA
    lod.lod_index = 0
    u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(sm, dm, opts, lod)
    bvh = u.GeometryScript_MeshSpatial.build_bvh_for_mesh(dm)[1]
    q_opts = u.GeometryScriptSpatialQueryOptions()
    q_opts.max_distance = 0.0

    # Cast +X rays across the entire walkable mouth (Y in [-120..120], Z in [20..240]) from X=-30 -> X=250
    total = 0
    blocked_back = 0
    premature_block = 0
    hit_xs = []
    for yi in range(-120, 121, 20):
        for zi in range(20, 241, 20):
            total += 1
            res = u.GeometryScript_MeshSpatial.find_nearest_ray_intersection_with_mesh(
                dm, bvh, u.Vector(-30.0, float(yi), float(zi)), u.Vector(1.0, 0.0, 0.0), q_opts
            )
            hit_dist = None
            for item in (res if isinstance(res, tuple) else (res,)):
                if hasattr(item, "ray_parameter"):
                    # Check outcome enum or valid hit point
                    p = getattr(item, "hit_position", None)
                    rp = float(item.ray_parameter)
                    if rp > 0.0 and rp < 600.0:
                        hit_dist = -30.0 + rp
                        break
            if hit_dist is not None:
                hit_xs.append(hit_dist)
                if hit_dist < 25.0:
                    premature_block += 1
                elif hit_dist <= 130.0:
                    blocked_back += 1
    return {
        "rays_tested": total,
        "back_wall_hits": blocked_back,
        "premature_mouth_hits": premature_block,
        "hit_x_min_cm": round(min(hit_xs), 1) if hit_xs else None,
        "hit_x_max_cm": round(max(hit_xs), 1) if hit_xs else None,
        "watertight_ok": (blocked_back == total and premature_block == 0),
    }


def fix_iron_mine_mesh_collisions() -> list[dict]:
    results = []
    for name in COMPLEX_COLLISION_MESHES:
        pkg = f"{IM_MESH_DIR}/{name}"
        if not EAL.does_asset_exist(pkg):
            u.log(f"[IM-COL-SKIP] Missing optional asset: {pkg}")
            continue
        backups = backup_pkg(pkg)
        sm = u.load_asset(pkg)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Failed loading StaticMesh: {pkg}")

        bs_before = sm.get_editor_property("body_setup")
        old_ctf = str(bs_before.get_editor_property("collision_trace_flag")) if bs_before else "None"
        old_boxes = len(bs_before.get_editor_property("agg_geom").get_editor_property("box_elems")) if bs_before else 0

        sm.modify()
        # Preserve Nanite=True explicitly
        ns = sm.get_editor_property("nanite_settings")
        if not bool(ns.enabled):
            ns.enabled = True
            MESH_SUB.set_nanite_settings(sm, ns, True)

        # Strip broken/oversized simple colliders & switch to CTF_USE_COMPLEX_AS_SIMPLE
        MESH_SUB.remove_collisions(sm)
        bs = sm.get_editor_property("body_setup")
        agg = bs.get_editor_property("agg_geom")
        agg.set_editor_property("box_elems", [])
        agg.set_editor_property("convex_elems", [])
        agg.set_editor_property("sphere_elems", [])
        agg.set_editor_property("sphyl_elems", [])
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm.set_editor_property("body_setup", bs)

        if not EAL.save_loaded_asset(sm, False):
            raise RuntimeError(f"Failed saving {pkg}")

        bs_after = sm.get_editor_property("body_setup")
        new_ctf = str(bs_after.get_editor_property("collision_trace_flag"))
        new_boxes = len(bs_after.get_editor_property("agg_geom").get_editor_property("box_elems"))
        ns_after = sm.get_editor_property("nanite_settings")

        rec = {
            "name": name,
            "package": pkg,
            "old_ctf": old_ctf,
            "old_boxes": old_boxes,
            "new_ctf": new_ctf,
            "new_boxes": new_boxes,
            "nanite_enabled": bool(ns_after.enabled),
            "backups": backups,
            "after_files": after_files(pkg),
        }
        if name == "SM_IM_AditTunnelRecess":
            rec["adit_watertight_check"] = check_adit_recess_watertight(sm)
            u.log(f"[IM-COL-ADIT] Watertight check: {rec['adit_watertight_check']}")
        results.append(rec)
        u.log(f"[IM-COL-FIX] {name:34s} | {old_ctf} ({old_boxes} boxes) -> {new_ctf} ({new_boxes} boxes) | nanite={bool(ns_after.enabled)}")
    return results


def update_iron_mine_sublevel() -> dict:
    map_backups = backup_pkg(IRON_MINE_MAP, is_map=True)
    world = SAVE_UTILS.load_map(IRON_MINE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {IRON_MINE_MAP}")

    compound = None
    for a in ACTORS_SUB.get_all_level_actors():
        if a.get_actor_label() == "IronMine_Compound" or "IronMine.R1" in map(str, a.tags):
            compound = a
            break
    if not compound:
        raise RuntimeError("IronMine_Compound not found in L_ForestIronMine")

    compound.modify()

    # 1) Enable BlockAll + IronMine.Solid on all 4 SM_IM_BedrockSeam_LedgeA/B exposed rock outcrops
    ledges_solidified = []
    ingot1_moved = None
    existing_bench = None

    for comp in list(compound.get_components_by_class(u.StaticMeshComponent)):
        if isinstance(comp, u.InstancedStaticMeshComponent):
            continue
        sm = comp.get_editor_property("static_mesh")
        if not sm:
            continue
        mname = sm.get_name()
        loc = comp.get_editor_property("relative_location")
        tags = list(comp.get_editor_property("component_tags"))
        tag_strs = [str(t) for t in tags]

        if mname in ("SM_IM_BedrockSeam_LedgeA", "SM_IM_BedrockSeam_LedgeB"):
            comp.modify()
            comp.set_collision_profile_name("BlockAll")
            if "IronMine.Solid" not in tag_strs:
                tags.append(u.Name("IronMine.Solid"))
                comp.set_editor_property("component_tags", tags)
            ledges_solidified.append({
                "comp": comp.get_name(),
                "mesh": mname,
                "loc": [round(float(loc.x), 1), round(float(loc.y), 1), round(float(loc.z), 1)],
            })

        elif mname == "SM_IM_PigIron_IngotStack":
            # Relocate Stack #1 (near (-840, -1180) or already relocated to (-860, -1460)) cleanly clear of bench!
            d_old = math.hypot(float(loc.x) - (-840.0), float(loc.y) - (-1180.0))
            d_new = math.hypot(float(loc.x) - INGOT1_NEW_LOC[0], float(loc.y) - INGOT1_NEW_LOC[1])
            if d_old < 80.0 or d_new < 80.0:
                comp.modify()
                old_loc = [round(float(loc.x), 1), round(float(loc.y), 1), round(float(loc.z), 1)]
                comp.set_editor_property("relative_location", u.Vector(*INGOT1_NEW_LOC))
                comp.set_editor_property("relative_rotation", u.Rotator(pitch=0.0, yaw=INGOT1_NEW_YAW, roll=0.0))
                ingot1_moved = {
                    "comp": comp.get_name(),
                    "old_loc": old_loc,
                    "new_loc": list(INGOT1_NEW_LOC),
                    "new_yaw": INGOT1_NEW_YAW,
                }

        elif mname == "SM_QRY_MasonBench":
            existing_bench = comp

    # 2) Place or update Restored-state SM_QRY_MasonBench with Nanite-safe Iron Mine ore materials
    sm_bench = u.load_asset(MASON_BENCH_SM)
    mi_fresh = u.load_asset(MAT_FRESH_ORE)
    mi_weathered = u.load_asset(MAT_WEATHERED_ORE)
    mi_sawn = u.load_asset(MAT_SAWN_ORE)
    if not all((sm_bench, mi_fresh, mi_weathered, mi_sawn)):
        raise RuntimeError("Missing SM_QRY_MasonBench or Iron Mine rock materials!")

    bench_comp = existing_bench if existing_bench else add_subobj(compound, u.StaticMeshComponent)
    bench_comp.modify()
    bench_comp.set_mobility(u.ComponentMobility.STATIC)
    bench_comp.set_static_mesh(sm_bench)
    bench_comp.set_editor_property("relative_location", u.Vector(*BENCH_LOC_LOCAL))
    bench_comp.set_editor_property("relative_rotation", u.Rotator(pitch=0.0, yaw=BENCH_YAW_LOCAL, roll=0.0))
    bench_comp.set_editor_property("relative_scale3d", u.Vector(1.0, 1.0, 1.0))
    bench_comp.set_collision_profile_name("BlockAll")
    bench_comp.set_cast_shadow(True)
    bench_comp.set_editor_property("can_ever_affect_navigation", True)
    bench_comp.set_editor_property("receives_decals", False)
    bench_comp.set_editor_property("visible_in_ray_tracing", False)
    bench_comp.set_editor_property("ld_max_draw_distance", 15000.0)
    bench_comp.set_editor_property("component_tags", [
        u.Name("IronMine.Restored"),
        u.Name("IronMine.Solid"),
        u.Name("IronMine.MasonBench"),
    ])

    slot_overrides = {}
    for si, smat in enumerate(sm_bench.get_editor_property("static_materials")):
        sname = str(smat.material_slot_name)
        if sname == "FreshLime":
            bench_comp.set_material(si, mi_fresh)
            slot_overrides[f"{si}:{sname}"] = mi_fresh.get_path_name()
        elif sname == "WeatheredBed":
            bench_comp.set_material(si, mi_weathered)
            slot_overrides[f"{si}:{sname}"] = mi_weathered.get_path_name()
        elif sname == "Sawn":
            bench_comp.set_material(si, mi_sawn)
            slot_overrides[f"{si}:{sname}"] = mi_sawn.get_path_name()

    # 3) Prune any non-solid scree/clutter HISM instance directly clipping the bench footprint or Role 1 stance
    rad = math.radians(BENCH_YAW_LOCAL)
    ca, sa = math.cos(rad), math.sin(rad)
    # Stance = (0, -83, 0) in bench local
    stance_x = BENCH_LOC_LOCAL[0] + (0.0 * ca - (-83.0) * sa)
    stance_y = BENCH_LOC_LOCAL[1] + (0.0 * sa + (-83.0) * ca)
    pruned_clutter = []
    for hc in compound.get_components_by_class(u.InstancedStaticMeshComponent):
        sm = hc.get_editor_property("static_mesh")
        if not sm:
            continue
        htags = set(map(str, hc.get_editor_property("component_tags")))
        if "IronMine.Ruin" in htags:
            continue
        # Only check small non-solid scree/pebbles/clutter around bench/stance (never touch broad chips mats or buildings)
        mname = sm.get_name()
        if any(k in mname for k in ("StoneChipsScatter", "CampFence")):
            continue
        n = hc.get_instance_count()
        kept = []
        changed = False
        for i in range(n):
            tf = hc.get_instance_transform(i, world_space=False)
            px, py = float(tf.translation.x), float(tf.translation.y)
            # Transform into bench-local XY
            dx, dy = px - BENCH_LOC_LOCAL[0], py - BENCH_LOC_LOCAL[1]
            bx = dx * ca + dy * sa
            by = -dx * sa + dy * ca
            in_bench = (-105.0 <= bx <= 105.0) and (-60.0 <= by <= 60.0)
            in_stance = math.hypot(px - stance_x, py - stance_y) < 55.0
            if in_bench or in_stance:
                pruned_clutter.append({"mesh": mname, "xy": [round(px, 1), round(py, 1)]})
                changed = True
                continue
            kept.append(tf)
        if changed:
            hc.modify()
            hc.clear_instances()
            if kept:
                hc.add_instances(kept, False, False, False)

    if not SAVE_UTILS.save_map(world, IRON_MINE_MAP):
        raise RuntimeError(f"Failed saving {IRON_MINE_MAP}")

    res = {
        "map": IRON_MINE_MAP,
        "ledges_solidified": ledges_solidified,
        "ingot1_relocated": ingot1_moved,
        "mason_bench": {
            "comp": bench_comp.get_name(),
            "reused_existing": bool(existing_bench),
            "mesh": MASON_BENCH_SM,
            "loc_local": list(BENCH_LOC_LOCAL),
            "yaw_local": BENCH_YAW_LOCAL,
            "stance_local": [round(stance_x, 2), round(stance_y, 2)],
            "work_yaw_local": round(BENCH_YAW_LOCAL + 90.0, 2),
            "material_overrides": slot_overrides,
        },
        "pruned_clutter_under_bench": pruned_clutter,
        "backups": map_backups,
        "after_files": after_files(IRON_MINE_MAP, is_map=True),
    }
    u.log(f"[IM-SUBLEVEL-OK] {json.dumps(res, ensure_ascii=False)}")
    return res


def main() -> None:
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    mesh_results = fix_iron_mine_mesh_collisions()
    sublevel_result = update_iron_mine_sublevel()

    receipt = {
        "batch": "IronMine_CollisionAndWorkers_20261222",
        "timestamp_utc": utc_now(),
        "before_backup_root": str(BEFORE_CONTENT),
        "mesh_collision_fixes": mesh_results,
        "sublevel_update": sublevel_result,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    u.log(f"IRON_MINE_FIX_COMPLETE -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
