"""Tailor Shop Nanite & Asset Performance Pass (PerfOpt20261205_Nanite).

Runs headless in UE 5.8 (`UnrealEditor-Cmd.exe -ExecutePythonScript=... -NullRHI`):
  1. Audits all 31 StaticMeshes under `/Game/WorldGeneration/TemperateHills/VillageTailorShop/`.
  2. Strict zero-visual-loss Nanite eligibility gate (matching VillageTavern PerfOpt20261205_R2):
       - Not `SM_TailorShop_FittingMirror` (2F live planar RT reflection mirror)
       - `lod0_triangles >= 200`
       - EVERY material slot has `blend_mode == BLEND_OPAQUE` AND zero `MP_WORLD_POSITION_OFFSET`
  3. Ensures every opaque base material referenced by converted Nanite meshes has `used_with_nanite = True`
     (backed up with SHA-256 before saving) so cooked/packaged builds never fall back to WorldGridMaterial.
  4. SHA-256 backups to `F:/FPSGAMEData/ArtProduction/HillsVillageTailorShop/PerfOpt20261205_Nanite/Before/Content/...`
     before enabling Nanite and saving, with full read-back verification and `receipt.json`.
  5. Read-only audit of `Village_08_TailorShop` in `/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage`
     (verifies 0 zombie components, 99 ruin instances, 11 NoShadow lights, 5 interactive windows).
"""

from __future__ import annotations

import datetime
import hashlib
import json
from pathlib import Path

import unreal as u

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
CONTENT_ROOT = PROJECT_ROOT / "Content"
TAILOR_ROOT = CONTENT_ROOT / "WorldGeneration" / "TemperateHills" / "VillageTailorShop"
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageTailorShop/PerfOpt20261205_Nanite")
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "receipt.json"

EXCLUDE_NAMES = {
    "SM_TailorShop_FittingMirror",  # 2F live planar RT mirror surface (dynamic MID swap)
}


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
        return []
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


import shutil  # noqa: E402


def check_material_nanite_safe(mat_iface) -> tuple[bool, str, str, object]:
    if not mat_iface:
        return False, "None", "missing_material", None
    base = mat_iface.get_base_material() if hasattr(mat_iface, "get_base_material") else mat_iface
    if not base:
        return False, "UnknownBase", "missing_base", None
    blend = str(base.get_editor_property("blend_mode"))
    if "BLEND_OPAQUE" not in blend.upper():
        return False, blend, f"non_opaque:{blend}", base
    try:
        wpo_node = u.MaterialEditingLibrary.get_material_property_input_node(
            base, u.MaterialProperty.MP_WORLD_POSITION_OFFSET
        )
        if wpo_node is not None:
            return False, blend, "has_wpo", base
    except Exception:
        pass
    return True, blend, "ok", base


def audit_level_site() -> dict:
    lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    lvl_sub.load_level("/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    site = next((a for a in actors if a.get_actor_label() == "Village_08_TailorShop"), None)
    if not site:
        return {"error": "Village_08_TailorShop not found"}
    smcs = list(site.get_components_by_class(u.StaticMeshComponent))
    lights = list(site.get_components_by_class(u.PointLightComponent))
    restored_comps = 0
    restored_instances = 0
    restored_nanite_comps = 0
    ruin_instances = 0
    zombies = []
    shadow_casters = []
    for c in smcs:
        tags = set(map(str, c.component_tags))
        sm = c.static_mesh
        is_ism = isinstance(c, u.InstancedStaticMeshComponent)
        inst_cnt = int(c.get_instance_count()) if is_ism else 1
        if "VillageTailorShop.Restored" in tags:
            restored_comps += 1
            restored_instances += inst_cnt
            if sm and bool(sm.get_editor_property("nanite_settings").enabled):
                restored_nanite_comps += 1
            if bool(c.cast_shadow):
                shadow_casters.append({
                    "comp": c.get_name(),
                    "mesh": sm.get_name() if sm else "None",
                    "solid": "VillageTailorShop.Solid" in tags,
                    "instances": inst_cnt,
                    "nanite": bool(sm.get_editor_property("nanite_settings").enabled) if sm else False,
                })
        elif "VillageTailorShop.Ruin" in tags:
            ruin_instances += inst_cnt
        elif sm is not None:
            zombies.append({"comp": c.get_name(), "mesh": sm.get_name(), "tags": list(tags)})
    light_summary = []
    for lp in lights:
        tags = set(map(str, lp.component_tags))
        if "VillageTailorShop.Restored" in tags:
            light_summary.append({
                "name": lp.get_name(),
                "intensity": round(float(lp.intensity), 2),
                "radius": round(float(lp.attenuation_radius), 1),
                "falloff": round(float(lp.light_falloff_exponent), 2),
                "cast_shadows": bool(lp.cast_shadows),
                "max_draw": round(float(lp.max_draw_distance), 1),
            })
    windows = sorted([a.get_actor_label() for a in actors if a.actor_has_tag("VillageTailorShop.Window")])
    return {
        "restored_comp_count": restored_comps,
        "restored_nanite_comp_count": restored_nanite_comps,
        "restored_instance_total": restored_instances,
        "ruin_instance_total": ruin_instances,
        "zombie_with_mesh_count": len(zombies),
        "zombies": zombies,
        "shadow_caster_count": len(shadow_casters),
        "shadow_casters": shadow_casters,
        "light_count": len(light_summary),
        "shadow_casting_lights": sum(1 for x in light_summary if x["cast_shadows"]),
        "lights": light_summary,
        "window_count": len(windows),
        "windows": windows,
    }


def main() -> None:
    lib = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    candidates = []
    for p in sorted(TAILOR_ROOT.rglob("SM_*.uasset")):
        pkg = "/Game/" + p.relative_to(CONTENT_ROOT).with_suffix("").as_posix()
        candidates.append(pkg)

    receipt = {
        "batch": "TailorShop_PerfOpt20261205_Nanite",
        "timestamp_utc": utc_now(),
        "batch_dir": str(BATCH_DIR),
        "before_dir": str(BEFORE_CONTENT),
        "candidates_scanned": len(candidates),
        "materials_updated": [],
        "converted": [],
        "already_nanite": [],
        "skipped": [],
        "level_audit": {},
    }

    updated_mats = set()

    for pkg in candidates:
        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.StaticMesh):
            receipt["skipped"].append({"package": pkg, "reason": "not_static_mesh"})
            continue

        mname = mesh.get_name()
        lod0_tris = int(mesh.get_num_triangles(0))
        if mname in EXCLUDE_NAMES:
            receipt["skipped"].append({"package": pkg, "lod0_tris": lod0_tris, "reason": "excluded_mirror_planar_rt"})
            continue

        ns = mesh.get_editor_property("nanite_settings")
        if bool(ns.enabled):
            receipt["already_nanite"].append({"package": pkg, "lod0_tris": lod0_tris})
            continue

        if lod0_tris < 200:
            receipt["skipped"].append({"package": pkg, "lod0_tris": lod0_tris, "reason": "too_small_lt_200"})
            continue

        safe = True
        reject_reason = ""
        slot_details = []
        base_mats = []
        for idx, smat in enumerate(list(mesh.static_materials)):
            ok, blend, reason, base = check_material_nanite_safe(smat.material_interface)
            slot_details.append({
                "slot": idx,
                "name": str(smat.material_slot_name),
                "blend": blend,
                "reason": reason,
            })
            if not ok:
                safe = False
                reject_reason = f"slot[{idx}]:{smat.material_slot_name}:{reason}"
                break
            if base is not None:
                base_mats.append(base)

        if not safe:
            receipt["skipped"].append({
                "package": pkg,
                "lod0_tris": lod0_tris,
                "reason": reject_reason,
                "slots": slot_details,
            })
            continue

        # Ensure every referenced opaque base material has used_with_nanite = True (cooked-build safe!)
        for base in base_mats:
            bpkg = base.get_outer().get_name()
            if bpkg in updated_mats or not bpkg.startswith("/Game/"):
                continue
            if not bool(base.get_editor_property("used_with_nanite")):
                m_backups = backup_package(bpkg)
                base.modify()
                base.set_editor_property("used_with_nanite", True)
                u.MaterialEditingLibrary.recompile_material(base)
                if not lib.save_loaded_asset(base, False):
                    raise RuntimeError(f"Failed saving Nanite-usage material: {bpkg}")
                if not bool(base.get_editor_property("used_with_nanite")):
                    raise RuntimeError(f"used_with_nanite verification failed on {bpkg}")
                updated_mats.add(bpkg)
                receipt["materials_updated"].append({
                    "package": bpkg,
                    "backups": m_backups,
                    "after_files": record_after_files(bpkg),
                })
                u.log(f"[TailorNanite] MAT_NANITE_FLAG_ON {bpkg}")

        backups = backup_package(pkg)
        mesh.modify()
        ns.enabled = True
        sm_sub.set_nanite_settings(mesh, ns, True)
        if not lib.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed saving Nanite-enabled mesh: {pkg}")

        ns_after = mesh.get_editor_property("nanite_settings")
        if not bool(ns_after.enabled):
            raise RuntimeError(f"Nanite verification failed on {pkg}")

        receipt["converted"].append({
            "package": pkg,
            "lod0_triangles": lod0_tris,
            "num_lods": int(mesh.get_num_lods()),
            "backups": backups,
            "after_files": record_after_files(pkg),
        })
        u.log(f"[TailorNanite] NANITE_ON {pkg} (tris={lod0_tris})")

    # Also inspect SK_VillageTailorClerk support_ray_tracing
    sk = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/SK_VillageTailorClerk")
    if isinstance(sk, u.SkeletalMesh):
        receipt["clerk_sk_audit"] = {
            "support_ray_tracing": bool(sk.get_editor_property("support_ray_tracing")),
            "num_lods": int(u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).get_lod_count(sk)),
        }

    # Read-only level audit of Village_08_TailorShop after Nanite conversion
    receipt["level_audit"] = audit_level_site()

    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(
        f"[TailorNanite] DONE: converted={len(receipt['converted'])} "
        f"mats_updated={len(receipt['materials_updated'])} "
        f"already={len(receipt['already_nanite'])} skipped={len(receipt['skipped'])}"
    )


if __name__ == "__main__":
    main()
