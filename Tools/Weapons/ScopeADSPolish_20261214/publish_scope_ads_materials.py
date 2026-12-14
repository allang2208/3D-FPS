"""
Backup pre-edit scope materials & publish Plan-A + Edge Softening SM6 shaders for:
  1) /Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens (+ M_PeakwatchVariableLens)
  2) /Game/Weapons/ScopeOptics20260927/M_ScopePeripheralOptics
Verifies zero SM6 compile errors & records pixel instruction counts and SHA-256 receipt.
"""

import hashlib
import json
import os
import runpy
import shutil
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
CONTENT_F = Path(r"F:\FPSGAMEData\Content")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\ScopeADSPolish_20261214")
BEFORE = PROD / "Before"
BEFORE.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pkg_to_disk(pkg: str) -> Path:
    rel = pkg.replace("/Game/", "", 1) + ".uasset"
    pf = CONTENT_F / rel
    return pf if pf.exists() else (ROOT / "Content" / rel)


# 1) Backup pre-edit .uassets once (preserve original rollback untouched!)
targets = [
    "/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens",
    "/Game/Weapons/SharedPhysicalOptics20261030/M_PeakwatchVariableLens",
    "/Game/Weapons/ScopeOptics20260927/M_ScopePeripheralOptics",
]
backups = []
for pkg in targets:
    src = pkg_to_disk(pkg)
    dst = BEFORE / src.name
    if src.exists() and not dst.exists():
        shutil.copy2(src, dst)
    if dst.exists():
        backups.append({"pkg": pkg, "backup": str(dst), "sha256": sha256_file(dst)})

# 2) Publish ONLY M_PhysicalScopeLens + M_PeakwatchVariableLens (leave bow optics untouched!)
glass_mod = runpy.run_path(str(ROOT / "SourceAssets/SharedPhysicalOptics20261030/late_glass.py"))
lens_hlsl = (ROOT / "SourceAssets/SharedPhysicalOptics20261030/lens.hlsl").read_text(encoding="utf-8")
L = u.MaterialEditingLibrary
for lens_pkg in targets[:2]:
    m = u.load_asset(lens_pkg)
    if not m:
        raise RuntimeError(f"Missing {lens_pkg}")
    glass_mod["set_picture_shader"](m, lens_hlsl)
    glass_mod["configure_late_glass"](m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f"SM6 compile error on {lens_pkg}: {errs}")
    if not u.EditorAssetLibrary.save_loaded_asset(m, False):
        raise RuntimeError(f"Failed to save {lens_pkg}")

# 3) Publish M_ScopePeripheralOptics via official create_optical_material.py + strict compile-error gate
runpy.run_path(str(ROOT / "Tools/Weapons/ScopeOptics20260927/create_optical_material.py"))
pp_mat = u.load_asset(targets[2])
pp_errs = L.recompile_material(pp_mat)
if pp_errs:
    raise RuntimeError(f"SM6 compile error on {targets[2]}: {pp_errs}")
u.EditorAssetLibrary.save_loaded_asset(pp_mat, False)

# 4) Verify final SM6 stats & zero compile errors on all 3 materials
verified = []
for pkg in targets:
    mat = u.load_asset(pkg)
    if not mat:
        raise RuntimeError(f"Missing material after publish: {pkg}")
    stats = L.get_statistics(mat)
    ps_inst = int(stats.num_pixel_shader_instructions)
    if ps_inst <= 0:
        raise RuntimeError(f"SM6 shader compile failed on {pkg}: ps_instructions={ps_inst}")
    disk_p = pkg_to_disk(pkg)
    rec = {
        "pkg": pkg,
        "ps_instructions": ps_inst,
        "vs_instructions": int(stats.num_vertex_shader_instructions),
        "scalars": [str(x) for x in L.get_scalar_parameter_names(mat)],
        "vectors": [str(x) for x in L.get_vector_parameter_names(mat)],
        "sha256": sha256_file(disk_p) if disk_p.exists() else "",
    }
    verified.append(rec)
    u.log(f"SCOPE_ADS_MAT_VERIFIED: {pkg} ps={ps_inst} scalars={rec['scalars']} vectors={rec['vectors']}")

receipt = {"backups": backups, "verified": verified}
(PROD / "materials_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("SCOPE_ADS_MATERIALS_PUBLISH_COMPLETE")
