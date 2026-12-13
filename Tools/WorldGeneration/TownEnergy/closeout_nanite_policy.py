"""Apply closeout Nanite & LOD policy to TownEnergy AmberR4 assets with PreChange backup."""
from pathlib import Path
import json
import shutil
import unreal as u

ROOT = "/Game/WorldGeneration/HillsNightRaid/TownEnergy/AmberR4"
NANITE_MESHES = {
    "SM_TE_Plinth": 0.50,   # 125,856 tris static opaque base -> fallback > LOD1 (54,118)
    "SM_TE_Harness": 0.60,  # 58,224 tris rigid-bobbing opaque waist chains -> fallback > LOD1 (30,276)
    "SM_TE_Veins": 0.58,    # 46,556 tris rigid-bobbing opaque internal veins -> fallback > LOD1 (23,278)
}
LINK_MESH = "SM_TE_Link"
LINK_LODS = ((1.0, 1.0), (0.49, 0.26), (0.23, 0.11))
NANITE_MATERIALS = [
    "M_TE_Rock",
    "M_TE_Receiver",
    "M_TE_Bronze",
    "M_TE_Iron",
    "M_TE_Moss",
    "M_TE_Veins",
]

lib = u.EditorAssetLibrary
sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
mat_lib = u.MaterialEditingLibrary
project = Path(__file__).resolve().parents[3]
out_dir = (project / "Content").resolve().parent / "ArtProduction/TownEnergy/Closeout20261213"
pre_dir = out_dir / "PreChange"


def backup_asset(asset_path: str):
    rel = asset_path.removeprefix("/Game/") + ".uasset"
    src = project / "Content" / rel
    dst = pre_dir / rel
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def save_asset(obj, saved_list):
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError("Failed to save " + obj.get_path_name())
    saved_list.append(obj.get_path_name())
    u.log("TE_CLOSEOUT_SAVED " + obj.get_path_name())


def main():
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = []

    # 1. Backup all assets we will modify
    for name in list(NANITE_MESHES.keys()) + [LINK_MESH] + NANITE_MATERIALS:
        backup_asset(f"{ROOT}/{name}")

    # 2. Enable used_with_nanite on all 6 opaque materials used by Nanite meshes
    for name in NANITE_MATERIALS:
        path = f"{ROOT}/{name}"
        mat = lib.load_asset(path)
        if not isinstance(mat, u.Material):
            raise RuntimeError("Missing material " + path)
        blend = mat.get_editor_property("blend_mode")
        if blend not in (u.BlendMode.BLEND_OPAQUE, u.BlendMode.BLEND_MASKED):
            raise RuntimeError(f"Incompatible blend mode on {name}: {blend}")
        if not mat.get_editor_property("used_with_nanite"):
            mat.set_editor_property("used_with_nanite", True)
            mat_lib.recompile_material(mat)
            save_asset(mat, saved)

    # 3. Enable Nanite with explicit tangents and monotonic fallback on 3 high-poly rigid opaque meshes
    for name, fb_pct in NANITE_MESHES.items():
        path = f"{ROOT}/{name}"
        mesh = lib.load_asset(path)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError("Missing mesh " + path)
        if str(lib.get_metadata_tag(mesh, "AuthoringSource")) != "TownEnergyAmberR4":
            raise RuntimeError("Unexpected AuthoringSource on " + path)
        ns = mesh.get_editor_property("nanite_settings").copy()
        if not ns.get_editor_property("enabled") or abs(float(ns.get_editor_property("fallback_percent_triangles")) - fb_pct) > 1e-4 or not ns.get_editor_property("explicit_tangents"):
            ns.set_editor_property("enabled", True)
            ns.set_editor_property("explicit_tangents", True)
            ns.set_editor_property("generate_fallback", u.NaniteGenerateFallback.ENABLED)
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
            ns.set_editor_property("fallback_percent_triangles", fb_pct)
            mesh.set_editor_property("nanite_settings", ns)
            if not u.PlazaInstanceTools.build_nanite_data(mesh):
                raise RuntimeError("build_nanite_data returned False for " + name)
            u.log("TE_CLOSEOUT_NANITE_BUILT " + name)
            save_asset(mesh, saved)
        else:
            u.log("TE_CLOSEOUT_NANITE_ALREADY_BUILT " + name)

    # 4. Fix SM_TE_Link LOD screen sizes for the 4-chain ISM (~580 cm combined bounds)
    link_path = f"{ROOT}/{LINK_MESH}"
    link_mesh = lib.load_asset(link_path)
    if not isinstance(link_mesh, u.StaticMesh):
        raise RuntimeError("Missing mesh " + link_path)
    opts = u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size = False
    opts.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in LINK_LODS
    ]
    if sm.set_lods(link_mesh, opts) != 3:
        raise RuntimeError("Failed to rebuild 3 LODs on " + LINK_MESH)
    save_asset(link_mesh, saved)

    if hasattr(u, "AssetCompilingManager"):
        u.AssetCompilingManager.get().finish_all_compilation()

    receipt = {
        "batch": "Closeout20261213",
        "saved": saved,
        "nanite_meshes": NANITE_MESHES,
        "nanite_materials": NANITE_MATERIALS,
        "link_lods": LINK_LODS,
        "backup_dir": str(pre_dir),
    }
    (out_dir / "policy_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("TE_CLOSEOUT_POLICY_DONE")


if __name__ == "__main__":
    main()
