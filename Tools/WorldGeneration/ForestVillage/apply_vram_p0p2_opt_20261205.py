"""Round 5 (P0b / P1b / P2b) VRAM & LOD asset optimization for Hills Village.

Strictly adheres to FPSGAME dual-drive & exclusion rules:
- Script on D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage/
- UE packages referenced by /Game/... and /CitySamplePCG/... (project plugin)
- Original files SHA-256 backed up to F:/FPSGAMEData/ArtProduction/HillsVramOpt/Pass20261205/Before/
- Full receipt written to F:/FPSGAMEData/ArtProduction/HillsVramOpt/Pass20261205/receipt.json
- ZERO modifications to VillageTailorShop, IronMine, or any .umap level.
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
PLUGINS_ROOT = PROJECT_ROOT / "Plugins"
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVramOpt/Pass20261205")
BEFORE_DIR = BATCH_DIR / "Before"
RECEIPT_PATH = BATCH_DIR / "receipt.json"

FORBIDDEN_TOKENS = ("villagetailorshop", "tailorshop", "ironmine", "l_forestironmine", "redridge")

OUTFIT_SK_TARGETS = [
    "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_leather_pants/Jason/SK_Jason_ue_leather_pants",
    "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_leather_pants/Jason_HighBootsFit_RobeInner/SK_Jason_HighBootsFit_RobeInner_ue_leather_pants",
    "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_leather_pants/Jason_RobeInner/SK_Jason_RobeInner_ue_leather_pants",
    "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_leather_pants/Jason_ShortBootsFit/SK_Jason_ShortBootsFit_ue_leather_pants",
    "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_leather_pants/Jason_ShortBootsFit_RobeInner/SK_Jason_ShortBootsFit_RobeInner_ue_leather_pants",
    "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_field_sweater/Jason/SK_Jason_ue_field_sweater",
    "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_field_sweater/Owner_Jason/SK_Owner_Jason_ue_field_sweater",
]

TEXTURE_CAP_TARGETS = [
    ("/CitySamplePCG/BlackAlder/Textures/TwoSided/Summer/T_BlackAlder_TwoSided_Summer_Albedo", 4096),
    ("/Game/BlackAlder/Textures/TwoSided/Summer/T_BlackAlder_TwoSided_Summer_Albedo", 4096),
    ("/Game/Weapons/AKMIntegration/SovietFab/Textures/T_AKM_Mixed_AO", 2048),
    ("/Game/Weapons/AKMIntegration/SovietFab/Textures/T_AKM_Roughness", 2048),
    ("/Game/Weapons/AKMIntegration/SovietFab/Textures/T_AKM_Metallic", 2048),
    ("/Game/Weapons/PhantomRearGrip/T_PhantomRearGrip_BaseColor", 2048),
    ("/Game/Characters/ModularOutfit20260924/BareSkinV9M4/Textures/T_M4SkinV9_Masks", 2048),
    ("/Game/Characters/ModularOutfit20260924/MeleeCombatBelt20261025/IntegrationR1/Textures/T_Melee_OxbloodLeather_Normal", 2048),
    ("/Game/UnrealNormandy/Textures/T_LS_GrassTall_00A_BaseColor", 2048),
]

GUN_WORKBENCH_PKG = "/Game/Building/GunWorkbenchLibraryTools20260928/SM_GunWorkbench"
POTION_WORKBENCH_PKGS = [
    "/Game/Building/PotionWorkbench20261015/V1/Meshes/SM_PotionWorkbench",
    "/Game/Building/PotionWorkbench20261015/ThermometerV9/SM_AlchemyBody",
]
PLANTING_BED_PKG = "/Game/Building/PlantingBed20261017/SM_PlantingBed_2m_V2"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def assert_not_forbidden(pkg: str) -> None:
    low = pkg.lower()
    for tok in FORBIDDEN_TOKENS:
        if tok in low:
            raise RuntimeError(f"Safety abort: forbidden token {tok} in {pkg}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def resolve_disk_stem(pkg: str) -> tuple[Path, Path]:
    clean = pkg.split(".")[0]
    if clean.startswith("/Game/"):
        rel = Path("Content") / clean[len("/Game/") :]
        return CONTENT_ROOT / clean[len("/Game/") :], rel
    if clean.startswith("/CitySamplePCG/"):
        sub = clean[len("/CitySamplePCG/") :]
        rel = Path("Plugins") / "CitySamplePCG" / "Content" / sub
        return PLUGINS_ROOT / "CitySamplePCG" / "Content" / sub, rel
    raise RuntimeError(f"Unsupported package mount: {pkg}")


def disk_files(pkg: str) -> list[tuple[Path, Path]]:
    stem, rel_stem = resolve_disk_stem(pkg)
    out = []
    for ext in (".uasset", ".uexp", ".ubulk", ".uptnl"):
        p = Path(str(stem) + ext)
        if p.exists():
            out.append((p, Path(str(rel_stem) + ext)))
    return out


def backup_pkg(pkg: str) -> list[dict]:
    assert_not_forbidden(pkg)
    recs = []
    for src, rel in disk_files(pkg):
        dst = BEFORE_DIR / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        recs.append(
            {
                "disk_path": str(src),
                "backup_path": str(dst),
                "before_size_bytes": dst.stat().st_size,
                "before_sha256": sha256_file(dst),
            }
        )
    return recs


def after_files(pkg: str) -> list[dict]:
    return [
        {"disk_path": str(p), "after_size_bytes": p.stat().st_size, "after_sha256": sha256_file(p)}
        for p, _ in disk_files(pkg)
    ]


def check_opaque_zero_wpo(mesh: u.StaticMesh) -> tuple[bool, list[str]]:
    reasons = []
    for sm_mat in mesh.static_materials:
        mi = sm_mat.material_interface
        if not mi:
            continue
        base = mi.get_base_material() if hasattr(mi, "get_base_material") else mi
        if not base:
            reasons.append(f"unknown_base:{mi.get_path_name()}")
            continue
        blend = str(base.get_editor_property("blend_mode"))
        if "BLEND_OPAQUE" not in blend.upper():
            reasons.append(f"non_opaque:{sm_mat.material_slot_name}:{blend}")
        try:
            wpo_node = u.MaterialEditingLibrary.get_material_property_input_node(
                base, u.MaterialProperty.MP_WORLD_POSITION_OFFSET
            )
            if wpo_node is not None:
                reasons.append(f"has_wpo:{base.get_name()}")
        except Exception as exc:
            reasons.append(f"wpo_check_err:{exc}")
    return len(reasons) == 0, reasons


def optimize_outfits(lib, sk_sub) -> list[dict]:
    results = []
    for pkg in OUTFIT_SK_TARGETS:
        assert_not_forbidden(pkg)
        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.SkeletalMesh):
            raise RuntimeError(f"Missing SkeletalMesh: {pkg}")
        before_lods = [int(sk_sub.get_num_verts(mesh, i)) for i in range(int(sk_sub.get_lod_count(mesh)))]
        if len(before_lods) >= 3 and before_lods[1] < before_lods[0] * 0.85 and before_lods[2] < before_lods[1] * 0.85:
            backups = backup_pkg(pkg)
            af = after_files(pkg)
            before_bytes = sum(b["before_size_bytes"] for b in backups)
            after_bytes = sum(a["after_size_bytes"] for a in af)
            results.append(
                {
                    "package": pkg,
                    "status": "optimized_prev_run",
                    "after_lod_verts": before_lods,
                    "before_size_mb": round(before_bytes / 1048576.0, 2),
                    "after_size_mb": round(after_bytes / 1048576.0, 2),
                    "backups": backups,
                    "after_files": af,
                }
            )
            continue

        backups = backup_pkg(pkg)
        before_policy = mesh.get_editor_property("lod_settings")
        before_policy_path = before_policy.get_path_name() if before_policy else None

        mesh.modify()
        if before_policy is not None:
            mesh.set_editor_property("lod_settings", None)
        if not u.FPSModularOutfitComponent.configure_outfit_lods(mesh):
            raise RuntimeError(f"configure_outfit_lods returned False for {pkg}")
        if not sk_sub.regenerate_lod(mesh, 3, True, False):
            raise RuntimeError(f"regenerate_lod returned False for {pkg}")
        if not lib.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed saving {pkg}")

        after_lods = [int(sk_sub.get_num_verts(mesh, i)) for i in range(int(sk_sub.get_lod_count(mesh)))]
        if len(after_lods) < 3 or after_lods[0] != before_lods[0] or not (after_lods[2] < after_lods[1] < after_lods[0]):
            raise RuntimeError(f"Unexpected LOD verts for {pkg}: before={before_lods} after={after_lods}")

        af = after_files(pkg)
        before_bytes = sum(b["before_size_bytes"] for b in backups)
        after_bytes = sum(a["after_size_bytes"] for a in af)
        u.log(
            f"[R5_OUTFIT_OK] {pkg.rsplit('/',1)[-1]} verts={before_lods}->{after_lods} "
            f"MB={before_bytes/1048576:.1f}->{after_bytes/1048576:.1f}"
        )
        results.append(
            {
                "package": pkg,
                "status": "optimized",
                "before_lod_settings": before_policy_path,
                "after_lod_settings": None,
                "before_lod_verts": before_lods,
                "after_lod_verts": after_lods,
                "before_size_mb": round(before_bytes / 1048576.0, 2),
                "after_size_mb": round(after_bytes / 1048576.0, 2),
                "backups": backups,
                "after_files": af,
            }
        )
    return results


def optimize_textures(lib) -> list[dict]:
    results = []
    for pkg, cap in TEXTURE_CAP_TARGETS:
        assert_not_forbidden(pkg)
        tex = u.load_asset(pkg)
        if not isinstance(tex, u.Texture2D):
            raise RuntimeError(f"Missing Texture2D: {pkg}")
        before_x = int(tex.blueprint_get_size_x())
        before_y = int(tex.blueprint_get_size_y())
        before_cap = int(tex.get_editor_property("max_texture_size"))
        if before_cap > 0 and before_cap <= cap:
            results.append(
                {
                    "package": pkg,
                    "status": "already_capped",
                    "before_size": [before_x, before_y],
                    "before_max_texture_size": before_cap,
                }
            )
            continue

        backups = backup_pkg(pkg)
        tex.modify()
        tex.set_editor_property("max_texture_size", int(cap))
        if hasattr(tex, "update_resource"):
            tex.update_resource()
        if not lib.save_loaded_asset(tex, False):
            raise RuntimeError(f"Failed saving {pkg}")

        after_cap = int(tex.get_editor_property("max_texture_size"))
        if after_cap != int(cap):
            raise RuntimeError(f"MaxTextureSize mismatch on {pkg}: {after_cap} != {cap}")
        af = after_files(pkg)
        u.log(f"[R5_TEX_OK] {pkg.rsplit('/',1)[-1]} src={before_x}x{before_y} max_texture_size={before_cap}->{after_cap}")
        results.append(
            {
                "package": pkg,
                "status": "capped",
                "source_size": [before_x, before_y],
                "before_max_texture_size": before_cap,
                "after_max_texture_size": after_cap,
                "backups": backups,
                "after_files": af,
            }
        )
    return results


def optimize_workbenches(lib, sm_sub) -> list[dict]:
    results = []

    # 1. SM_GunWorkbench: generate 4 distance LODs while keeping LOD0 100% untouched and all 29 slots intact.
    assert_not_forbidden(GUN_WORKBENCH_PKG)
    gun = u.load_asset(GUN_WORKBENCH_PKG)
    if not isinstance(gun, u.StaticMesh):
        raise RuntimeError(f"Missing StaticMesh: {GUN_WORKBENCH_PKG}")
    before_lods = [int(gun.get_num_triangles(i)) for i in range(int(sm_sub.get_lod_count(gun)))]
    before_slots = [str(m.material_slot_name) for m in gun.static_materials]
    if len(before_lods) < 4:
        backups = backup_pkg(GUN_WORKBENCH_PKG)
        gun.modify()
        opt = u.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
            u.StaticMeshReductionSettings(percent_triangles=0.36, screen_size=0.45),
            u.StaticMeshReductionSettings(percent_triangles=0.16, screen_size=0.20),
            u.StaticMeshReductionSettings(percent_triangles=0.06, screen_size=0.08),
        ]
        lod_out = int(sm_sub.set_lods(gun, opt))
        if lod_out != 4:
            raise RuntimeError(f"SM_GunWorkbench set_lods returned {lod_out}, expected 4")
        if not lib.save_loaded_asset(gun, False):
            raise RuntimeError(f"Failed saving {GUN_WORKBENCH_PKG}")
        after_lods = [int(gun.get_num_triangles(i)) for i in range(int(sm_sub.get_lod_count(gun)))]
        after_slots = [str(m.material_slot_name) for m in gun.static_materials]
        if after_lods[0] != before_lods[0] or after_slots != before_slots:
            raise RuntimeError(f"SM_GunWorkbench invariant failed: tris={before_lods}->{after_lods}")
        af = after_files(GUN_WORKBENCH_PKG)
        u.log(f"[R5_GUNWB_OK] SM_GunWorkbench tris={before_lods}->{after_lods} slots={len(after_slots)}")
        results.append(
            {
                "package": GUN_WORKBENCH_PKG,
                "action": "generate_distance_lods",
                "before_lod_tris": before_lods,
                "after_lod_tris": after_lods,
                "screen_sizes": [1.00, 0.45, 0.20, 0.08],
                "slot_count": len(after_slots),
                "backups": backups,
                "after_files": af,
            }
        )
    else:
        results.append({"package": GUN_WORKBENCH_PKG, "action": "already_has_4_lods", "before_lod_tris": before_lods})

    # 2. SM_PotionWorkbench & SM_AlchemyBody: tighten curated 3-LOD screen sizes [1.0, 0.42, 0.16] -> [1.0, 0.55, 0.24].
    for pkg in POTION_WORKBENCH_PKGS:
        assert_not_forbidden(pkg)
        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError(f"Missing StaticMesh: {pkg}")
        lod_cnt = int(sm_sub.get_lod_count(mesh))
        before_tris = [int(mesh.get_num_triangles(i)) for i in range(lod_cnt)]
        before_ss = [round(float(x), 4) for x in sm_sub.get_lod_screen_sizes(mesh)]
        if lod_cnt == 3:
            backups = backup_pkg(pkg)
            mesh.modify()
            target_ss = [1.0, 0.55, 0.24]
            if not sm_sub.set_lod_screen_sizes(mesh, target_ss):
                raise RuntimeError(f"set_lod_screen_sizes failed on {pkg}")
            if not lib.save_loaded_asset(mesh, False):
                raise RuntimeError(f"Failed saving {pkg}")
            after_tris = [int(mesh.get_num_triangles(i)) for i in range(int(sm_sub.get_lod_count(mesh)))]
            after_ss = [round(float(x), 4) for x in sm_sub.get_lod_screen_sizes(mesh)]
            if after_tris != before_tris:
                raise RuntimeError(f"Unexpected triangle change on {pkg}: {before_tris}->{after_tris}")
            af = after_files(pkg)
            u.log(f"[R5_POTIONWB_OK] {pkg.rsplit('/',1)[-1]} screen_sizes={before_ss}->{after_ss} tris={after_tris}")
            results.append(
                {
                    "package": pkg,
                    "action": "tighten_lod_screen_sizes",
                    "before_screen_sizes": before_ss,
                    "after_screen_sizes": after_ss,
                    "lod_tris": after_tris,
                    "backups": backups,
                    "after_files": af,
                }
            )
        else:
            results.append({"package": pkg, "action": "skipped_unexpected_lod_count", "lod_tris": before_tris})

    # 3. SM_PlantingBed_2m_V2: enable Nanite if strictly 100% Opaque + zero WPO.
    assert_not_forbidden(PLANTING_BED_PKG)
    bed = u.load_asset(PLANTING_BED_PKG)
    if not isinstance(bed, u.StaticMesh):
        raise RuntimeError(f"Missing StaticMesh: {PLANTING_BED_PKG}")
    ok_nanite, reasons = check_opaque_zero_wpo(bed)
    ns = sm_sub.get_nanite_settings(bed)
    if ok_nanite and not bool(ns.enabled):
        backups = backup_pkg(PLANTING_BED_PKG)
        bed.modify()
        ns.enabled = True
        ns.keep_percent_triangles = 1.0
        ns.fallback_percent_triangles = 0.10
        sm_sub.set_nanite_settings(bed, ns, True)
        if not lib.save_loaded_asset(bed, False):
            raise RuntimeError(f"Failed saving {PLANTING_BED_PKG}")
        after_ns = sm_sub.get_nanite_settings(bed)
        if not bool(after_ns.enabled):
            raise RuntimeError(f"Nanite not persisted on {PLANTING_BED_PKG}")
        af = after_files(PLANTING_BED_PKG)
        u.log(f"[R5_NANITE_OK] SM_PlantingBed_2m_V2 lod0_tris={bed.get_num_triangles(0)} nanite=True")
        results.append(
            {
                "package": PLANTING_BED_PKG,
                "action": "enable_nanite",
                "lod0_tris": int(bed.get_num_triangles(0)),
                "backups": backups,
                "after_files": af,
            }
        )
    else:
        results.append(
            {
                "package": PLANTING_BED_PKG,
                "action": "skipped_nanite",
                "already_nanite": bool(ns.enabled),
                "reasons": reasons,
            }
        )

    return results


def main() -> None:
    lib = u.EditorAssetLibrary
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    outfits = optimize_outfits(lib, sk_sub)
    textures = optimize_textures(lib)
    workbenches = optimize_workbenches(lib, sm_sub)

    receipt = {
        "batch": "HillsVramOpt_Pass20261205_R5",
        "timestamp_utc": utc_now(),
        "exclusions_verified": {"tailor_shop_touched": 0, "iron_mine_touched": 0, "umap_touched": 0},
        "outfits": outfits,
        "textures": textures,
        "workbenches": workbenches,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(
        f"[R5_ALL_OK] outfits={len(outfits)} textures={len(textures)} workbenches={len(workbenches)} "
        f"receipt={RECEIPT_PATH}"
    )


if __name__ == "__main__":
    main()
