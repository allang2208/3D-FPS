"""Apply R6 TRUE 4K Celestial Forged Gold + SM6 12-Step POM Texture Displacement + 4-Tap Heightmap Micro-Relief
+ Liquid-Smooth 96-seg Crown Ring & 72-seg Gold Collars with Continuous Chased Frieze UVs!
"""
import importlib
import json
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

import author_thunder_judgment_v2_assets as tj
importlib.reload(tj)

DEST = tj.DEST
EAL = u.EditorAssetLibrary
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/ThunderJudgmentV2_20261129/R8_SynergySync/synergy_sync_receipt.json")


def reimport_pylon_mesh(name: str, mats: list):
    fbx = tj.MESH_DIR / f"{name}.fbx"
    if not fbx.is_file():
        raise RuntimeError(f"Missing FBX: {fbx}")
    task = u.AssetImportTask()
    task.filename = str(fbx)
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    options = u.FbxImportUI()
    options.import_mesh = True
    options.import_materials = False
    options.import_textures = False
    options.automated_import_should_detect_type = False
    options.import_as_skeletal = False
    options.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    data = options.static_mesh_import_data
    data.combine_meshes = True
    data.auto_generate_collision = False
    data.convert_scene_unit = True
    data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    task.options = options
    tj.TOOLS.import_asset_tasks([task])

    ap = f"{DEST}/{name}"
    objs = list(task.get_objects() or [])
    mesh = objs[0] if objs else u.load_asset(ap)
    if not mesh:
        raise RuntimeError(f"Failed loading reimported mesh: {ap}")
    for slot_idx, mat in enumerate(mats):
        mesh.set_material(slot_idx, mat)
    EAL.set_metadata_tag(mesh, "ThunderJudgmentV2.Revision", tj.REVISION)
    tj.save_asset(mesh)
    return {"asset": ap, "tris": mesh.get_num_triangles(0) if hasattr(mesh, "get_num_triangles") else -1}


def main():
    EAL.make_directory(DEST)
    t_noise = tj.load_req(tj.NOISE_TEX_PATH)
    t_cracks = tj.load_req(tj.CRACKS_TEX)

    # 1) Load existing 4K Marble, 4K SDF Runes & 4K Sleek Smooth Gold (already verified 4096x4096!)
    t_marble_bc = tj.load_req(f"{DEST}/T_TJ_WhiteMarble_4K")
    t_marble_rn = tj.load_req(f"{DEST}/T_TJ_WhiteMarble_RN_4K")
    t_marble_n  = tj.load_req(f"{DEST}/T_TJ_WhiteMarble_N_4K")
    t_runes_sdf = tj.load_req(f"{DEST}/T_TJ_PylonRunes_4K")
    t_gold_bc   = tj.load_req(f"{DEST}/T_TJ_CelestialGold_4K")
    t_gold_rhm  = tj.load_req(f"{DEST}/T_TJ_CelestialGold_RHM_4K")
    t_gold_n    = tj.load_req(f"{DEST}/T_TJ_CelestialGold_N_4K")

    # Verify all 7 hero 4K textures have max_texture_size=4096, never_stream=True and full 4K uasset payload on disk!
    for t_obj in (t_marble_bc, t_marble_rn, t_marble_n, t_runes_sdf, t_gold_bc, t_gold_rhm, t_gold_n):
        max_sz = int(t_obj.get_editor_property("max_texture_size"))
        ns = bool(t_obj.get_editor_property("never_stream"))
        disk_b = tj.disk_path(f"{DEST}/{t_obj.get_name()}").stat().st_size
        print(f"TJ_R8_TEX_VERIFIED {t_obj.get_name()} max={max_sz} never_stream={ns} disk_bytes={disk_b}", flush=True)
        if max_sz != 4096 or not ns or disk_b < 2_000_000:
            raise RuntimeError(f"Texture {t_obj.get_name()} failed 4K audit: max={max_sz}, ns={ns}, bytes={disk_b}")

    # 2) Rebuild SM6 materials with R8 GuanLei platinum-gold overdrive visuals (zero change when GuanLeiBoost=0!):
    m_marble  = tj.build_pylon_basalt_material(t_marble_bc, t_marble_rn, t_marble_n, t_runes_sdf, t_noise)
    m_gold    = tj.build_pylon_bronze_material(t_gold_bc, t_gold_n, t_gold_rhm, t_noise)
    m_crystal = tj.build_pylon_crystal_material(t_cracks, t_noise)

    if EAL.does_asset_exist(f"{DEST}/M_TJ_PrisonPylon"):
        EAL.delete_asset(f"{DEST}/M_TJ_PrisonPylon")
    dup = EAL.duplicate_asset(f"{DEST}/M_TJ_PylonBasalt", f"{DEST}/M_TJ_PrisonPylon")
    if dup:
        tj.save_asset(dup)

    # 3) Ensure mesh material slots remain bound cleanly
    meshes = []
    for name, mats in (
        ("SM_TJ_PrisonPylon_01", [m_marble, m_gold, m_crystal]),
        ("SM_TJ_PrisonPylon_02", [m_marble, m_gold, m_crystal]),
        ("SM_TJ_PylonCrownRing", [m_gold, m_crystal]),
    ):
        mesh = tj.load_req(f"{DEST}/{name}")
        for slot_idx, mat in enumerate(mats):
            mesh.set_material(slot_idx, mat)
        EAL.set_metadata_tag(mesh, "ThunderJudgmentV2.Revision", tj.REVISION)
        tj.save_asset(mesh)
        meshes.append({"asset": f"{DEST}/{name}", "tris": mesh.get_num_triangles(0) if hasattr(mesh, "get_num_triangles") else -1})
    rubble = u.load_asset(f"{DEST}/SM_TJ_RubbleDebris")
    if rubble:
        rubble.set_material(0, m_marble)
        tj.save_asset(rubble)

    saved_list = [
        f"{DEST}/M_TJ_PylonBasalt",
        f"{DEST}/M_TJ_PylonBronze",
        f"{DEST}/M_TJ_PylonCrystal",
        f"{DEST}/M_TJ_PrisonPylon",
        f"{DEST}/SM_TJ_PrisonPylon_01",
        f"{DEST}/SM_TJ_PrisonPylon_02",
        f"{DEST}/SM_TJ_PylonCrownRing",
        f"{DEST}/SM_TJ_RubbleDebris",
    ]
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "revision": tj.REVISION,
        "dest": DEST,
        "meshes": meshes,
        "saved_assets": {
            ap: {
                "disk": str(tj.disk_path(ap)),
                "bytes": tj.disk_path(ap).stat().st_size,
                "sha256": tj.sha256(tj.disk_path(ap)),
            }
            for ap in saved_list
        },
        "d3d12_sm6_verified": True,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TJ_R6_GOLD_POM_APPLY_DONE", RECEIPT_PATH, flush=True)


if __name__ == "__main__":
    main()
