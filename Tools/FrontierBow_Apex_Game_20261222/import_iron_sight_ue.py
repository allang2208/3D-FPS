"""Headless UE 5.8 importer for SM_Frontier_ApexIronSight into /Game/Weapons/FrontierBow_Apex_20261222/Sight/:
  - Creates 4 clean SM6 PBR/emissive UE materials:
      M_Frontier_IronSight_Body     (VertexColor BaseColor + Metallic=0.88 + Roughness=0.34, dark anodized/brass/steel)
      M_Frontier_IronSight_PinCyan  (Crisp ice-cyan fiber-optic center dot, low-glare Emissive=3.2)
      M_Frontier_IronSight_PinAmber (Warm amber drop rangefinder dots, Emissive=2.5)
      M_Frontier_IronSight_Level    (Subtle emerald spirit-level bubble vial, Emissive=1.5)
  - Imports SM_Frontier_ApexIronSight.fbx (Replace Vertex Colors, Non-Nanite, 3 auto-generated LODs, NoCollision).
  - Binds all 4 materials cleanly and saves with full readback receipt!
"""
import json
from datetime import datetime
from pathlib import Path
import unreal as u

SRC_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\FrontierBow_ApexBocek_20261222\Game_R1\Sight\SM_Frontier_ApexIronSight.fbx")
RECEIPT_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\FrontierBow_ApexBocek_20261222\Game_R1\Sight\ue_sight_import_receipt.json")
PKG_DIR = "/Game/Weapons/FrontierBow_Apex_20261222/Sight"

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary


def load_or_create_mat(name: str) -> u.Material:
    path = f"{PKG_DIR}/{name}"
    if EAL.does_asset_exist(path):
        mat = u.load_asset(path)
        if mat:
            return mat
    fac = u.MaterialFactoryNew()
    mat = AT.create_asset(name, PKG_DIR, u.Material, fac)
    assert mat is not None, f"Failed to create material {path}"
    return mat


def build_body_material() -> u.Material:
    mat = load_or_create_mat("M_Frontier_IronSight_Body")
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_static_lighting", True)
    vc = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor, -360, -80)
    met = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -260, 80)
    met.set_editor_property("r", 0.86)
    rgh = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -260, 180)
    rgh.set_editor_property("r", 0.34)
    spec = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -260, 280)
    spec.set_editor_property("r", 0.55)
    # VertexColor RGB output pin is empty string "" in UE 5.8 Python API (not "RGB").
    assert MEL.connect_material_property(vc, "", u.MaterialProperty.MP_BASE_COLOR)
    assert MEL.connect_material_property(met, "", u.MaterialProperty.MP_METALLIC)
    assert MEL.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    assert MEL.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)
    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    assert EAL.save_loaded_asset(mat, False)
    return mat


def build_emissive_material(name: str, base_rgb, emis_rgb, strength: float, roughness: float = 0.16) -> u.Material:
    mat = load_or_create_mat(name)
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_static_lighting", True)
    c_base = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -120)
    c_base.set_editor_property("constant", u.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0))
    c_em = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, 60)
    c_em.set_editor_property("constant", u.LinearColor(emis_rgb[0] * strength, emis_rgb[1] * strength, emis_rgb[2] * strength, 1.0))
    rgh = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -260, 220)
    rgh.set_editor_property("r", roughness)
    assert MEL.connect_material_property(c_base, "", u.MaterialProperty.MP_BASE_COLOR)
    assert MEL.connect_material_property(c_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert MEL.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    assert EAL.save_loaded_asset(mat, False)
    return mat


def import_mesh(mats_by_name: dict):
    assert SRC_FBX.exists(), f"Missing FBX: {SRC_FBX}"
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = True
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.build_nanite = False
    sm_data.import_uniform_scale = 1.0

    task = u.AssetImportTask()
    task.filename = str(SRC_FBX)
    task.destination_path = PKG_DIR
    task.destination_name = "SM_Frontier_ApexIronSight"
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    AT.import_asset_tasks([task])

    sm_path = f"{PKG_DIR}/SM_Frontier_ApexIronSight"
    sm = u.load_asset(sm_path)
    assert sm is not None, f"Failed to load imported StaticMesh: {sm_path}"

    # Bind exact 4 materials by slot name
    static_mats = list(sm.get_editor_property("static_materials"))
    bound = []
    for idx, smat in enumerate(static_mats):
        sname = str(smat.material_slot_name)
        target = mats_by_name.get(sname)
        if target is None:
            for k, v in mats_by_name.items():
                if k in sname:
                    target = v
                    break
        assert target is not None, f"Unmatched material slot {idx}: {sname}"
        smat.material_interface = target
        bound.append((idx, sname, target.get_path_name()))
    sm.set_editor_property("static_materials", static_mats)

    # Configure clean 3-LOD reduction (Non-Nanite small weapon sight) & disable collision
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass
    try:
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    except Exception:
        pass
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    assert sm_sub is not None, "Missing StaticMeshEditorSubsystem"
    lod_opts = u.StaticMeshReductionOptions()
    s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.0; s0.screen_size = 1.0
    s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.48; s1.screen_size = 0.25
    s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.22; s2.screen_size = 0.08
    lod_opts.reduction_settings = [s0, s1, s2]
    lod_opts.auto_compute_lod_screen_size = False
    sm_sub.set_lods(sm, lod_opts)
    sm_sub.remove_collisions(sm)

    EAL.set_metadata_tag(sm, "FrontierBow_Apex_20261222", "ApexBocekInspired_OpenIronSight_1x")
    assert EAL.save_loaded_asset(sm, False), "Failed to save SM_Frontier_ApexIronSight"

    num_lods = int(sm.get_num_lods()) if hasattr(sm, "get_num_lods") else -1
    b = sm.get_bounding_box()
    receipt = dict(
        timestamp=datetime.now().isoformat(),
        mesh_path=sm.get_path_name(),
        num_lods=num_lods,
        bounds_min=[round(b.min.x, 3), round(b.min.y, 3), round(b.min.z, 3)],
        bounds_max=[round(b.max.x, 3), round(b.max.y, 3), round(b.max.z, 3)],
        materials=bound,
    )
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"SIGHT_IMPORT_OK lods={num_lods} bounds={receipt['bounds_min']}..{receipt['bounds_max']} mats={len(bound)}")


def main():
    mats = {
        "M_Frontier_IronSight_Body": build_body_material(),
        "M_Frontier_IronSight_PinCyan": build_emissive_material("M_Frontier_IronSight_PinCyan", (0.15, 0.90, 1.0), (0.22, 0.96, 1.0), 3.2, 0.14),
        "M_Frontier_IronSight_PinAmber": build_emissive_material("M_Frontier_IronSight_PinAmber", (1.0, 0.65, 0.18), (1.0, 0.62, 0.14), 2.5, 0.16),
        "M_Frontier_IronSight_Level": build_emissive_material("M_Frontier_IronSight_Level", (0.22, 0.88, 0.36), (0.24, 0.95, 0.38), 1.5, 0.12),
    }
    import_mesh(mats)


if __name__ == "__main__":
    main()
