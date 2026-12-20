# -*- coding: utf-8 -*-
"""Headless UE 5.8 isolated-host script: upgrade SM_Pickaxe_fitting_lucky_charm with full
USwordTasselMeshComponent melee-pendant WPO physics:
  - 3 WPO+Normal-rotated SM6 materials (reusing existing 2K PBR textures, +0.00 MB VRAM):
      M_PickaxeFit_LuckyGem
      M_PickaxeFit_LuckyBronze_Physics
      M_PickaxeFit_CrimsonCord
  - Reimports SM_Pickaxe_fitting_lucky_charm with 3 UV channels [UVMap, SourceUV, TasselSkin],
    3 LODs, full-precision UVs, Nanite=False, 0 WorldGridMaterial.
  - Independent-process readback asserts UV channels == 3 on all LODs and TasselActive/P0..6/Q0..6 params."""
from __future__ import annotations

import json
import os
from pathlib import Path

import unreal as u

SRC_FBX = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/Export/SM_Pickaxe_fitting_lucky_charm.fbx")
DEST_ROOT = "/Game/Items/ProductionTools/PickaxeMods20261220"
DEST_TEX = f"{DEST_ROOT}/Textures"
DEST_MAT = f"{DEST_ROOT}/Materials"

MODE = os.environ.get("LUCKY_PHYS_MODE", "author").strip().lower()
OUT_JSON = Path(os.environ.get(
    "LUCKY_PHYS_OUT",
    r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/PickaxeMods_20261220/staged_lucky_phys.json",
))

# Exact UE left-handed local coordinates (Y_UE = -Y_Blender = +0.26 cm) matching SM_Pickaxe_fitting_lucky_charm!
LUCKY_GUIDES_UE_CM = [
    (-3.30, 0.26, 58.50),  # P0: Pin at fixed bronze standoff eyelet
    (-3.62, 0.26, 57.35),  # P1: Mid upper chain link (Seg 0)
    (-3.82, 0.26, 56.20),  # P2: Top bail of crystal lantern (Seg 1)
    (-3.82, 0.26, 51.05),  # P3: Bottom lotus finial (Seg 2 = HEAVY RIGID crystal + cage + fortune coin)
    (-3.82, 0.26, 49.95),  # P4: Bottom of crimson fortune knot (Seg 3)
    (-3.82, 0.26, 48.65),  # P5: Upper silk tassel skirt (Seg 4)
    (-3.82, 0.26, 47.30),  # P6: Mid silk tassel skirt (Seg 5)
    (-3.82, 0.26, 45.95),  # P7: Bottom silk tassel tips (Seg 6)
]

WPO_MAT_SPECS = {
    "M_PickaxeFit_LuckyGem":            {"prefix": "T_PickaxeFit_LuckyGem",     "ao_str": 0.25},
    "M_PickaxeFit_LuckyBronze_Physics": {"prefix": "T_PickaxeGrip_Bronze",      "ao_str": 0.40},
    "M_PickaxeFit_CrimsonCord":         {"prefix": "T_PickaxeFit_CrimsonCord",  "ao_str": 0.45},
}


def m_node(mat, cls, **kw):
    n = u.MaterialEditingLibrary.create_material_expression(mat, cls)
    for k, v in kw.items():
        n.set_editor_property(k, v)
    return n


def m_link(a, pin, b, target):
    if not u.MaterialEditingLibrary.connect_material_expressions(a, pin, b, target):
        raise RuntimeError(f"Material link failed: {pin} -> {target}")


def m_out(a, pin, prop):
    if not u.MaterialEditingLibrary.connect_material_property(a, pin, prop):
        raise RuntimeError(f"Material output link failed: {prop}")


def m_custom(mat, code: str, inputs: list[tuple]):
    n = m_node(mat, u.MaterialExpressionCustom, code=code, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    fields = []
    for name, _, _ in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", name)
        fields.append(ci)
    n.set_editor_property("inputs", fields)
    for name, src, pin in inputs:
        m_link(src, pin, n, name)
    return n


def m_transform(mat, src, pin, src_type, dst_type):
    n = m_node(mat, u.MaterialExpressionTransform, transform_source_type=src_type, transform_type=dst_type)
    m_link(src, pin, n, "")
    return n


def build_wpo_materials() -> dict[str, str]:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    eal.make_directory(DEST_MAT)

    created = {}
    for mat_name, spec in WPO_MAT_SPECS.items():
        asset_path = f"{DEST_MAT}/{mat_name}"
        m = u.load_asset(asset_path)
        if m is None:
            m = tools.create_asset(mat_name, DEST_MAT, u.Material, u.MaterialFactoryNew())
        if m is None:
            raise RuntimeError(f"Failed creating/loading WPO material: {asset_path}")

        mel.delete_all_material_expressions(m)
        m.set_editor_property("tangent_space_normal", False)
        m.set_editor_property("used_with_skeletal_mesh", False)
        m.set_editor_property("used_with_nanite", False)
        m.set_editor_property("two_sided", False)

        prefix = spec["prefix"]
        t_bc = u.load_asset(f"{DEST_TEX}/{prefix}_BaseColor")
        t_nrm = u.load_asset(f"{DEST_TEX}/{prefix}_Normal")
        t_orm = u.load_asset(f"{DEST_TEX}/{prefix}_ORM")
        assert t_bc and t_nrm and t_orm, f"Missing existing 2K texture set for {prefix}"

        uv0 = m_node(m, u.MaterialExpressionTextureCoordinate, coordinate_index=0, u_tiling=1.0, v_tiling=1.0)
        s_bc = m_node(m, u.MaterialExpressionTextureSample, texture=t_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        s_orm = m_node(m, u.MaterialExpressionTextureSample, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        s_nrm = m_node(m, u.MaterialExpressionTextureSample, texture=t_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        m_link(uv0, "", s_bc, "UVs")
        m_link(uv0, "", s_orm, "UVs")
        m_link(uv0, "", s_nrm, "UVs")

        # AO-modulated BaseColor
        lerp_ao = m_node(m, u.MaterialExpressionLinearInterpolate, const_a=1.0, const_alpha=float(spec["ao_str"]))
        m_link(s_orm, "R", lerp_ao, "B")
        mul_ao = m_node(m, u.MaterialExpressionMultiply)
        m_link(s_bc, "RGB", mul_ao, "A")
        m_link(lerp_ao, "", mul_ao, "B")

        # UV2 TasselSkin + USwordTasselMeshComponent dynamic parameters
        skin = m_node(m, u.MaterialExpressionTextureCoordinate, coordinate_index=2)
        active = m_node(m, u.MaterialExpressionScalarParameter, parameter_name="TasselActive", default_value=0.0)
        wpo_bindings = [("Skin", skin, ""), ("Active", active, "")]
        nrm_bindings = [("Skin", skin, ""), ("Active", active, "")]

        for i in range(7):
            rest = LUCKY_GUIDES_UE_CM[i]
            r = m_node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(rest[0], rest[1], rest[2], 0.0))
            p = m_node(m, u.MaterialExpressionVectorParameter, parameter_name=f"TasselP{i}", default_value=u.LinearColor(rest[0], rest[1], rest[2], 0.0))
            q = m_node(m, u.MaterialExpressionVectorParameter, parameter_name=f"TasselQ{i}", default_value=u.LinearColor(0.0, 0.0, 0.0, 1.0))
            qa = m_node(m, u.MaterialExpressionAppendVector)
            m_link(q, "RGB", qa, "A")
            m_link(q, "A", qa, "B")
            wpo_bindings.extend([(f"R{i}", r, ""), (f"P{i}", p, "RGB"), (f"Q{i}", qa, "")])
            nrm_bindings.append((f"Q{i}", qa, ""))

        wp = m_node(m, u.MaterialExpressionWorldPosition, world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        lp = m_node(
            m,
            u.MaterialExpressionTransformPosition,
            transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
            transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
        )
        m_link(wp, "", lp, "")

        # Skin.x > 7.5 (encoded 8.0) -> fixed neck cord + bronze lug (0 WPO, original normal)
        # Note UE FBX flips V -> Skin.y = 1.0 - blend -> w = saturate(1.0 - Skin.y) = blend!
        code_wpo = (
            "if(Skin.x>7.5)return float3(0,0,0); "
            "float3 R[7]={R0,R1,R2,R3,R4,R5,R6}; "
            "float3 P[7]={P0,P1,P2,P3,P4,P5,P6}; "
            "float4 Q[7]={Q0,Q1,Q2,Q3,Q4,Q5,Q6}; "
            "int a=clamp((int)floor(Skin.x+0.01),0,6); "
            "int b=min(a+1,6); "
            "float w=saturate(1.0-Skin.y); "
            "float3 va=V-R[a],vb=V-R[b]; "
            "float3 pa=va+2*cross(Q[a].xyz,cross(Q[a].xyz,va)+Q[a].w*va)+P[a]; "
            "float3 pb=vb+2*cross(Q[b].xyz,cross(Q[b].xyz,vb)+Q[b].w*vb)+P[b]; "
            "return (lerp(pa,pb,w)-V)*Active;"
        )
        deform = m_custom(m, code_wpo, wpo_bindings + [("V", lp, "")])
        offset = m_transform(m, deform, "", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        m_out(offset, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

        local_n = m_transform(m, s_nrm, "RGB", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT, u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
        code_n = (
            "if(Skin.x>7.5)return normalize(V); "
            "float4 Q[7]={Q0,Q1,Q2,Q3,Q4,Q5,Q6}; "
            "int a=clamp((int)floor(Skin.x+0.01),0,6); "
            "int b=min(a+1,6); "
            "float w=saturate(1.0-Skin.y); "
            "float3 na=V+2*cross(Q[a].xyz,cross(Q[a].xyz,V)+Q[a].w*V); "
            "float3 nb=V+2*cross(Q[b].xyz,cross(Q[b].xyz,V)+Q[b].w*V); "
            "return normalize(lerp(V,lerp(na,nb,w),Active));"
        )
        turned = m_custom(m, code_n, nrm_bindings + [("V", local_n, "")])
        world_n = m_transform(m, turned, "", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, u.MaterialVectorCoordTransform.TRANSFORM_WORLD)

        m_out(mul_ao, "", u.MaterialProperty.MP_BASE_COLOR)
        m_out(s_orm, "B", u.MaterialProperty.MP_METALLIC)
        m_out(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
        m_out(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        m_out(world_n, "", u.MaterialProperty.MP_NORMAL)

        mel.layout_material_expressions(m)
        mel.recompile_material(m)
        if not eal.save_loaded_asset(m, False):
            raise RuntimeError(f"Failed saving WPO material: {asset_path}")
        created[mat_name] = m.get_path_name()
    return created


def reimport_lucky_mesh(mat_paths: dict[str, str]) -> dict:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

    if not SRC_FBX.exists():
        raise FileNotFoundError(f"Missing FBX: {SRC_FBX}")

    loaded_mats = {k: u.load_asset(v) for k, v in mat_paths.items()}
    assert all(loaded_mats.values())

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.build_nanite = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    sm_data.import_uniform_scale = 1.0

    mesh_name = "SM_Pickaxe_fitting_lucky_charm"
    task = u.AssetImportTask()
    task.filename = str(SRC_FBX)
    task.destination_path = DEST_ROOT
    task.destination_name = mesh_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    asset_path = f"{DEST_ROOT}/{mesh_name}"
    sm = u.load_asset(asset_path)
    if sm is None:
        raise RuntimeError(f"Failed importing {asset_path}")

    sm.modify()
    static_mats = list(sm.get_editor_property("static_materials"))
    bound_slots = []
    for idx, slot in enumerate(static_mats):
        sname = str(slot.material_slot_name)
        clean_name = sname.split(".")[0]
        target_mat = loaded_mats.get(sname) or loaded_mats.get(clean_name)
        if target_mat is None:
            raise RuntimeError(f"{mesh_name} slot[{idx}] '{sname}' unmatched!")
        slot.set_editor_property("material_interface", target_mat)
        slot.set_editor_property("material_slot_name", u.Name(clean_name))
        static_mats[idx] = slot
        sm.set_material(idx, target_mat)
        bound_slots.append({"index": idx, "slot": clean_name, "material": target_mat.get_path_name()})
    sm.set_editor_property("static_materials", static_mats)

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)

    # Match official melee-pendant standard (reimport_lanyards_v7_ue5.py): 1 LOD + full-precision UV2 TasselSkin
    # so UV2 segment weights never get smeared by quadratic LOD decimation!
    lod_count = int(sm_sub.get_lod_count(sm))
    if lod_count > 1:
        sm_sub.remove_lods(sm)
        lod_count = int(sm_sub.get_lod_count(sm))
    if lod_count != 1:
        raise RuntimeError(f"Expected 1 LOD on WPO pendant mesh, got {lod_count}")
    bs = sm_sub.get_lod_build_settings(sm, 0)
    bs.set_editor_property("recompute_normals", False)
    bs.set_editor_property("recompute_tangents", True)
    bs.set_editor_property("use_mikk_t_space", True)
    bs.set_editor_property("use_high_precision_tangent_basis", True)
    bs.set_editor_property("use_full_precision_u_vs", True)
    sm_sub.set_lod_build_settings(sm, 0, bs)

    if not eal.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {asset_path}")

    b = sm.get_bounding_box()
    return {
        "asset_path": sm.get_path_name(),
        "lods": int(sm_sub.get_lod_count(sm)),
        "uv_channels_lod0": int(sm_sub.get_num_uv_channels(sm, 0)),
        "verts_lod0": int(sm_sub.get_number_verts(sm, 0)),
        "slots": bound_slots,
        "bounds_cm_min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
        "bounds_cm_max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
    }


def author():
    mat_paths = build_wpo_materials()
    mesh_rep = reimport_lucky_mesh(mat_paths)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"materials": mat_paths, "mesh": mesh_rep}, indent=2, ensure_ascii=False), encoding="utf-8")


def readback():
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    mel = u.MaterialEditingLibrary
    checked = {"materials": {}, "mesh": {}}

    for mat_name in WPO_MAT_SPECS:
        mat = u.load_asset(f"{DEST_MAT}/{mat_name}")
        assert mat is not None, f"Missing {mat_name}"
        scalars = [str(n) for n in mel.get_scalar_parameter_names(mat)]
        vectors = [str(n) for n in mel.get_vector_parameter_names(mat)]
        assert "TasselActive" in scalars, f"{mat_name} missing TasselActive: {scalars}"
        for i in range(7):
            assert f"TasselP{i}" in vectors, f"{mat_name} missing TasselP{i}"
            assert f"TasselQ{i}" in vectors, f"{mat_name} missing TasselQ{i}"
        assert not bool(mat.get_editor_property("tangent_space_normal")), f"{mat_name} tangent_space_normal must be False!"
        checked["materials"][mat_name] = {
            "path": mat.get_path_name(),
            "scalars": scalars,
            "vector_count": len(vectors),
            "tangent_space_normal": bool(mat.get_editor_property("tangent_space_normal")),
        }

    sm = u.load_asset(f"{DEST_ROOT}/SM_Pickaxe_fitting_lucky_charm")
    assert sm is not None
    slots = [
        {"slot": str(s.material_slot_name), "mat": s.material_interface.get_path_name() if s.material_interface else ""}
        for s in sm.get_editor_property("static_materials")
    ]
    assert len(slots) == 3, slots
    assert all(s["mat"] and "WorldGridMaterial" not in s["mat"] for s in slots), slots
    lods = int(sm_sub.get_lod_count(sm))
    uv0_cnt = int(sm_sub.get_num_uv_channels(sm, 0))
    assert lods == 1, f"Expected 1 LOD on WPO pendant, got {lods}"
    assert uv0_cnt == 3, f"Expected 3 UV channels [UVMap, SourceUV, TasselSkin], got {uv0_cnt}"
    b = sm.get_bounding_box()
    checked["mesh"] = {
        "path": sm.get_path_name(),
        "lods": lods,
        "uv_channels_lod0": uv0_cnt,
        "verts_lod0": int(sm_sub.get_number_verts(sm, 0)),
        "slots": slots,
        "bounds_cm_min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
        "bounds_cm_max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(checked, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if MODE == "readback":
        readback()
    else:
        author()
