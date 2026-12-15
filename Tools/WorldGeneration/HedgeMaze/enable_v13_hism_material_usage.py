"""UE 5.8 Headless V13 Material Usage Fixer:
Enables bUsedWithInstancedStaticMeshes = True on EVERY base UMaterial used by HedgeMaze V13 HISM pools
(both /Game/Dungeons/HedgeMaze/* and any reused props/materials), recompiles SM6 + ISM permutations,
verifies PS instruction count > 0, and saves the updated Material .uassets to disk!
This prevents runtime CheckMaterialUsage shader-map eviction & guarantees cooked-build HISM rendering.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

CATALOG_PATH = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/hedgemaze_catalog.json")
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-GeneratorV13/v13_hism_material_audit.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

ed = u.MaterialEditingLibrary
eal = u.EditorAssetLibrary


def collect_base_materials():
    bases = {}

    def register_mat(mat):
        if not mat:
            return
        base = mat.get_base_material() if hasattr(mat, "get_base_material") else mat
        if isinstance(base, u.Material):
            bases[base.get_path_name()] = base

    # 1) All materials referenced by catalog meshes & material overrides
    cat = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    for k, mp in cat.get("meshes", {}).items():
        sm = u.load_object(None, mp)
        if not isinstance(sm, u.StaticMesh):
            print(f"[WARN] Catalog mesh not found: {k} -> {mp}")
            continue
        for si in range(len(sm.static_materials)):
            register_mat(sm.get_material(si))

    for k, matp in cat.get("materials", {}).items():
        m = u.load_object(None, matp)
        if isinstance(m, u.MaterialInterface):
            register_mat(m)

    # 2) Every UMaterial under /Game/Dungeons/HedgeMaze/
    for asset_path in eal.list_assets("/Game/Dungeons/HedgeMaze", recursive=True, include_folder=False):
        obj = eal.load_asset(asset_path)
        if isinstance(obj, u.MaterialInterface):
            register_mat(obj)

    return bases


def main():
    bases = collect_base_materials()
    results = []
    sm6_fails = 0
    saved_cnt = 0

    for mp, mat in sorted(bases.items()):
        was_ism = bool(mat.get_editor_property("used_with_instanced_static_meshes"))
        changed = False
        # Only mutate/save project-owned HedgeMaze materials + safe custom materials (avoid touching engine content!)
        if not was_ism and mp.startswith("/Game/"):
            mat.set_editor_property("used_with_instanced_static_meshes", True)
            changed = True
        if changed or "/Dungeons/HedgeMaze/" in mp:
            ed.recompile_material(mat)
        st = ed.get_statistics(mat)
        ps = int(st.num_pixel_shader_instructions)
        smp = int(st.num_samplers)
        if ps <= 0:
            sm6_fails += 1
        saved = False
        if changed:
            saved = bool(eal.save_loaded_asset(mat, only_if_is_dirty=False))
            if saved:
                saved_cnt += 1
        results.append({
            "path": mp,
            "was_ism": was_ism,
            "now_ism": bool(mat.get_editor_property("used_with_instanced_static_meshes")),
            "changed_and_saved": saved,
            "ps_instructions": ps,
            "samplers": smp,
        })
        print(f"[V13-MAT] {mp} | ism: {was_ism}->{mat.get_editor_property('used_with_instanced_static_meshes')} | ps={ps} smp={smp} | saved={saved}")

    rep = {
        "total_base_materials": len(results),
        "updated_and_saved": saved_cnt,
        "sm6_compile_fails": sm6_fails,
        "materials": results,
    }
    RECEIPT_PATH.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(f"[V13-MAT-DONE] total={len(results)} saved={saved_cnt} sm6_fails={sm6_fails}")
    assert sm6_fails == 0, f"SM6 compile failures detected: {sm6_fails}"


if __name__ == "__main__":
    main()
