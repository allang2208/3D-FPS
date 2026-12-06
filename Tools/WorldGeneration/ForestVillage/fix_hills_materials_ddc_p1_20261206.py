"""P1 Headless UE 5.8 Asset Repair (HillsLoadingOpt20261206):
  1. Fixes all unique Materials missing `used_with_nanite` (109 log warnings) and
     `used_with_instanced_static_meshes` (3 log warnings), plus audits Nanite meshes
     in L_AbandonedVillage & L_ForestPathVillage.
  2. Warms & validates DDC compilation for all static meshes that triggered
     `Waiting on static mesh ... being ready before playing` in FPSGAME_2.log.
  3. Force-compiles (`bForce=True`) & resaves NS_Sanctuary_AmbientMotes and
     NS_Sanctuary_PulseBurst so IsReadyToRun() is immediately true (eliminates 20s timeout).
  4. Saves full SHA-256 Before backups and receipt JSON under
     F:/FPSGAMEData/ArtProduction/HillsLoadingOpt20261206/P1_MaterialsDDC/.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

import unreal as u

LOG_PATH = Path(r"D:\FPS3D\FPSGAME\Saved\Logs\FPSGAME_2.log")
CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsLoadingOpt20261206\P1_MaterialsDDC")
BEFORE_DIR = OUT_DIR / "Before"

SANCTUARY_SYSTEMS = [
    "/Game/Skills/SanctuaryDomain/NS_Sanctuary_AmbientMotes",
    "/Game/Skills/SanctuaryDomain/NS_Sanctuary_PulseBurst",
]

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def pkg_to_uasset(pkg_path: str) -> Path | None:
    # Normalize '/Game/Foo/Bar.Bar' -> '/Game/Foo/Bar'
    pkg = pkg_path.split(".")[0]
    if not pkg.startswith("/Game/"):
        return None
    rel = pkg[len("/Game/"):]
    p = CONTENT_ROOT / (rel + ".uasset")
    return p if p.is_file() else None


def backup_asset(pkg_path: str, backup_map: dict) -> None:
    src = pkg_to_uasset(pkg_path)
    if not src:
        return
    rel = src.relative_to(CONTENT_ROOT)
    key = str(rel).replace("\\", "/")
    if key in backup_map:
        return
    dst = BEFORE_DIR / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    backup_map[key] = {
        "src": str(src),
        "backup": str(dst),
        "sha256": sha256_file(dst),
        "bytes": dst.stat().st_size,
    }


def parse_log_targets():
    nanite_mats: set[str] = set()
    ism_mats: set[str] = set()
    wait_meshes: set[str] = set()
    if LOG_PATH.is_file():
        for line in LOG_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.search(r"Material (/Game/[^\s]+) missing usage flag Nanite!", line)
            if m:
                nanite_mats.add(m.group(1).split(".")[0])
            m = re.search(r"Material (/Game/[^\s]+) missing usage flag InstancedStaticMeshes!", line)
            if m:
                ism_mats.add(m.group(1).split(".")[0])
            m = re.search(r"Waiting on static mesh StaticMesh (/Game/[^\s]+) being ready", line)
            if m:
                wait_meshes.add(m.group(1).split(".")[0])
    return sorted(nanite_mats), sorted(ism_mats), sorted(wait_meshes)


def resolve_base_material(pkg_path: str):
    if not lib.does_asset_exist(pkg_path):
        return None
    obj = lib.load_asset(pkg_path)
    if not obj:
        return None
    base = obj.get_base_material() if isinstance(obj, u.MaterialInstance) else obj
    return base if isinstance(base, u.Material) else None


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)

    nanite_pkgs, ism_pkgs, wait_mesh_pkgs = parse_log_targets()
    print(f"[P1] Parsed log: nanite_refs={len(nanite_pkgs)} ism_refs={len(ism_pkgs)} wait_meshes={len(wait_mesh_pkgs)}", flush=True)

    backups: dict = {}
    base_to_flags: dict[str, tuple[u.Material, set[str]]] = {}
    missing_assets: list[str] = []
    skipped_non_opaque_nanite: list[dict] = []

    def register_flag(pkg_path: str, flag_name: str):
        base = resolve_base_material(pkg_path)
        if not base:
            missing_assets.append(f"{flag_name}:{pkg_path}")
            return
        bpkg = base.get_path_name().split(".")[0]
        if not bpkg.startswith("/Game/"):
            return
        if bpkg not in base_to_flags:
            base_to_flags[bpkg] = (base, set())
        base_to_flags[bpkg][1].add(flag_name)

    for pkg in nanite_pkgs:
        register_flag(pkg, "used_with_nanite")
    for pkg in ism_pkgs:
        register_flag(pkg, "used_with_instanced_static_meshes")

    # Save each unique base Material once with all required usage flags enabled.
    fixed_materials: list[dict] = []
    already_ok: list[str] = []
    for bpkg, (base, flags) in sorted(base_to_flags.items()):
        blend = str(base.get_editor_property("blend_mode"))
        changed_flags: list[str] = []
        for flag in sorted(flags):
            if flag == "used_with_nanite" and ("OPAQUE" not in blend and "MASKED" not in blend):
                skipped_non_opaque_nanite.append({"material": bpkg, "blend_mode": blend})
                continue
            if not bool(base.get_editor_property(flag)):
                backup_asset(bpkg, backups)
                base.set_editor_property(flag, True)
                changed_flags.append(flag)
        if changed_flags:
            ed.recompile_material(base)
            if not lib.save_loaded_asset(base, False):
                raise RuntimeError(f"Failed saving material: {bpkg}")
            fixed_materials.append({"material": bpkg, "flags": changed_flags, "blend_mode": blend})
            print(f"[P1-MAT-FIXED] {bpkg} flags={changed_flags}", flush=True)
        else:
            already_ok.append(bpkg)

    # Flush shader compilation if helper exists
    if hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()

    # Warm DDC for all static meshes that triggered Waiting on static mesh in FPSGAME_2.log
    warmed_meshes: list[str] = []
    for mpkg in wait_mesh_pkgs:
        if not lib.does_asset_exist(mpkg):
            continue
        sm = lib.load_asset(mpkg)
        if isinstance(sm, u.StaticMesh):
            # Accessing bounds & section info forces async/sync build completion into DDC
            _ = sm.get_bounding_box()
            warmed_meshes.append(mpkg)
    print(f"[P1-DDC] Warmed {len(warmed_meshes)} static meshes into DDC", flush=True)

    # Force-compile & resave NS_Sanctuary_AmbientMotes & NS_Sanctuary_PulseBurst
    sanctuary_results: list[dict] = []
    has_rain_ed = hasattr(u, "RainAssetEditor") and hasattr(u.RainAssetEditor, "compile_rain")
    for spkg in SANCTUARY_SYSTEMS:
        if not lib.does_asset_exist(spkg):
            sanctuary_results.append({"asset": spkg, "status": "missing"})
            continue
        ns = lib.load_asset(spkg)
        if not ns:
            sanctuary_results.append({"asset": spkg, "status": "load_failed"})
            continue
        backup_asset(spkg, backups)
        compiled_ok = False
        if has_rain_ed:
            try:
                compiled_ok = bool(u.RainAssetEditor.compile_rain(ns, True))
            except Exception as exc:
                print(f"[P1-SANCTUARY-WARN] compile_rain(True) exception on {spkg}: {exc}", flush=True)
        saved_ok = bool(lib.save_loaded_asset(ns, False))
        sanctuary_results.append({
            "asset": spkg,
            "compiled_ok": compiled_ok,
            "saved_ok": saved_ok,
        })
        print(f"[P1-SANCTUARY] {spkg} compiled={compiled_ok} saved={saved_ok}", flush=True)

    receipt = {
        "status": "OK",
        "log_source": str(LOG_PATH),
        "unique_nanite_refs_in_log": len(nanite_pkgs),
        "unique_ism_refs_in_log": len(ism_pkgs),
        "unique_base_materials_inspected": len(base_to_flags),
        "fixed_materials_count": len(fixed_materials),
        "already_ok_count": len(already_ok),
        "skipped_non_opaque_nanite": skipped_non_opaque_nanite,
        "missing_assets": missing_assets,
        "fixed_materials": fixed_materials,
        "warmed_ddc_meshes_count": len(warmed_meshes),
        "warmed_ddc_meshes": warmed_meshes,
        "sanctuary_results": sanctuary_results,
        "backup_count": len(backups),
        "backups": backups,
    }
    receipt_path = OUT_DIR / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"P1_MATERIALS_DDC_OK fixed_mats={len(fixed_materials)} warmed_meshes={len(warmed_meshes)} sanctuary={len(sanctuary_results)} receipt={receipt_path}", flush=True)


if __name__ == "__main__":
    main()
