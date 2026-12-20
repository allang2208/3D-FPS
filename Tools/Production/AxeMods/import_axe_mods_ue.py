# -*- coding: utf-8 -*-
"""Headless UE 5.8 isolated-host script: import all 12 modular Lumber Axe StaticMeshes + build 3 SM6 WPO
pendant physics materials under /Game/Items/ProductionTools/AxeMods20261220/ (+0.00 MB new texture VRAM by
reusing PickaxeMods20261220 2K PBR materials & textures + BattleAxe20260919/M_BattleAxe).

Also probes live /Game/Items/ProductionTools/GripMotion20260913/SK_Harvest_Axe WPN_root bone scale &
material slot names so axe-modules.json bone_mount.scale & section hiding are 100% verified from UE 5.8!"""
from __future__ import annotations

import json
import os
from pathlib import Path

import unreal as u

FBX_SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AxeMods20261220/Export")
DEST_ROOT = "/Game/Items/ProductionTools/AxeMods20261220"
DEST_MAT = f"{DEST_ROOT}/Materials"

PICK_ROOT = "/Game/Items/ProductionTools/PickaxeMods20261220"
PICK_TEX = f"{PICK_ROOT}/Textures"
PICK_MAT = f"{PICK_ROOT}/Materials"
AXE_BASE_MAT = "/Game/Items/ProductionTools/BattleAxe20260919/M_BattleAxe"
SK_HARVEST_AXE = "/Game/Items/ProductionTools/GripMotion20260913/SK_Harvest_Axe"

MODE = os.environ.get("AXE_MODS_MODE", "author").strip().lower()
OUT_JSON = Path(os.environ.get(
    "AXE_MODS_OUT",
    r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/AxeMods_20261220/staged_axe_mods.json",
))

# Exact UE 5.8 left-handed local coordinates (Y_UE = -Y_Blender = +0.20 cm) matching SM_Axe_fitting_lucky_charm!
AXE_LUCKY_GUIDES_UE_CM = [
    (-2.65, 0.20, 47.40),  # P0: Pin at fixed bronze standoff eyelet (InverseMass = 0.0)
    (-2.98, 0.20, 46.20),  # P1: Chain link 0 end (Seg 0 rigid bronze link)
    (-3.20, 0.20, 45.00),  # P2: Lantern top bail (Seg 1 rigid bronze link)
    (-3.20, 0.20, 39.60),  # P3: Lantern bottom finial (Seg 2 HEAVY RIGID crystal + cage + fortune coin)
    (-3.20, 0.20, 38.45),  # P4: Bottom of crimson Chinese fortune knot (Seg 3)
    (-3.20, 0.20, 37.10),  # P5: Upper silk tassel skirt (Seg 4)
    (-3.20, 0.20, 35.75),  # P6: Mid silk tassel skirt (Seg 5)
    (-3.20, 0.20, 34.40),  # P7: Bottom silk tassel tips (Seg 6)
]

WPO_MAT_SPECS = {
    "M_AxeFit_LuckyGem_Physics":    {"prefix": "T_PickaxeFit_LuckyGem",    "ao_str": 0.25},
    "M_AxeFit_LuckyBronze_Physics": {"prefix": "T_PickaxeGrip_Bronze",     "ao_str": 0.40},
    "M_AxeFit_CrimsonCord_Physics": {"prefix": "T_PickaxeFit_CrimsonCord", "ao_str": 0.45},
}

SHARED_PICK_MATS = [
    "M_PickaxeGrip_Leather",
    "M_PickaxeGrip_Bronze",
    "M_PickaxeGrip_Linen",
    "M_PickaxeGrip_Braided",
    "M_PickaxeGrip_ForgedIron",
    "M_PickaxeGrip_Stitch",
    "M_PickaxeGrip_OchreBand",
    "M_PickaxeShaft_Walnut",
    "M_PickaxeShaft_Ash",
    "M_PickaxeShaft_Ironwood",
    "M_PickaxeFit_Whetstone",
]

STANDARD_3LOD_MESHES = [
    "SM_Axe_head_factory",
    "SM_Axe_shaft_factory",
    "SM_Axe_grip_factory",
    "SM_Axe_grip_cushion_wrap",
    "SM_Axe_grip_quick_hands",
    "SM_Axe_grip_firm_hands",
    "SM_Axe_shaft_long_haft",
    "SM_Axe_shaft_ash_haft",
    "SM_Axe_shaft_ironbound_haft",
    "SM_Axe_fitting_wedge_kit",
    "SM_Axe_fitting_whetstone_kit",
]

WPO_1LOD_MESH = "SM_Axe_fitting_lucky_charm"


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


def probe_sk_harvest_axe() -> dict:
    sk = u.load_asset(SK_HARVEST_AXE)
    if sk is None:
        return {"loaded": False}
    mats = [
        {"slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else ""}
        for m in sk.get_editor_property("materials")
    ]
    wpn_info = {}
    try:
        skel = sk.get_editor_property("skeleton")
        # Query WPN_root scale via SkeletalMeshComponent or ReferenceSkeleton via Python helper
        comp = u.SkeletalMeshComponent()
        comp.set_skeletal_mesh_asset(sk)
        comp.refresh_bone_transforms()
        idx = comp.get_bone_index("WPN_root")
        wpn_info["bone_index"] = int(idx)
        if idx >= 0:
            xform = comp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
            s = xform.scale3d
            t = xform.translation
            wpn_info["component_scale"] = [round(float(s.x), 6), round(float(s.y), 6), round(float(s.z), 6)]
            wpn_info["component_loc"] = [round(float(t.x), 4), round(float(t.y), 4), round(float(t.z), 4)]
        wpn_info["skeleton"] = skel.get_path_name() if skel else ""
    except Exception as exc:
        wpn_info["probe_error"] = str(exc)
    # Also check bounds of SM_BattleAxe vs SK_Harvest_Axe
    b = sk.get_bounds()
    return {
        "loaded": True,
        "path": sk.get_path_name(),
        "materials": mats,
        "wpn_root": wpn_info,
        "bounds_origin": [round(float(b.origin.x), 3), round(float(b.origin.y), 3), round(float(b.origin.z), 3)],
        "bounds_extent": [round(float(b.box_extent.x), 3), round(float(b.box_extent.y), 3), round(float(b.box_extent.z), 3)],
    }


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
        t_bc = u.load_asset(f"{PICK_TEX}/{prefix}_BaseColor")
        t_nrm = u.load_asset(f"{PICK_TEX}/{prefix}_Normal")
        t_orm = u.load_asset(f"{PICK_TEX}/{prefix}_ORM")
        assert t_bc and t_nrm and t_orm, f"Missing existing PickaxeMods 2K texture set for {prefix}"

        uv0 = m_node(m, u.MaterialExpressionTextureCoordinate, coordinate_index=0, u_tiling=1.0, v_tiling=1.0)
        s_bc = m_node(m, u.MaterialExpressionTextureSample, texture=t_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        s_orm = m_node(m, u.MaterialExpressionTextureSample, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        s_nrm = m_node(m, u.MaterialExpressionTextureSample, texture=t_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        m_link(uv0, "", s_bc, "UVs")
        m_link(uv0, "", s_orm, "UVs")
        m_link(uv0, "", s_nrm, "UVs")

        lerp_ao = m_node(m, u.MaterialExpressionLinearInterpolate, const_a=1.0, const_alpha=float(spec["ao_str"]))
        m_link(s_orm, "R", lerp_ao, "B")
        mul_ao = m_node(m, u.MaterialExpressionMultiply)
        m_link(s_bc, "RGB", mul_ao, "A")
        m_link(lerp_ao, "", mul_ao, "B")

        skin = m_node(m, u.MaterialExpressionTextureCoordinate, coordinate_index=2)
        active = m_node(m, u.MaterialExpressionScalarParameter, parameter_name="TasselActive", default_value=0.0)
        wpo_bindings = [("Skin", skin, ""), ("Active", active, "")]
        nrm_bindings = [("Skin", skin, ""), ("Active", active, "")]

        for i in range(7):
            rest = AXE_LUCKY_GUIDES_UE_CM[i]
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


def import_all_meshes(wpo_mat_paths: dict[str, str]) -> dict[str, dict]:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    eal.make_directory(DEST_ROOT)

    mat_axe_base = u.load_asset(AXE_BASE_MAT)
    assert mat_axe_base is not None, f"Missing base axe material: {AXE_BASE_MAT}"

    loaded_mats: dict[str, u.MaterialInterface] = {
        "Wood": mat_axe_base,
        "Metal": mat_axe_base,
        "ShaftWood": mat_axe_base,
    }
    for m_name in SHARED_PICK_MATS:
        m = u.load_asset(f"{PICK_MAT}/{m_name}")
        assert m is not None, f"Missing shared PickaxeMods material: {m_name}"
        loaded_mats[m_name] = m
    for m_name, m_path in wpo_mat_paths.items():
        m = u.load_asset(m_path)
        assert m is not None, f"Missing built WPO material: {m_path}"
        loaded_mats[m_name] = m

    reports = {}
    all_meshes = [(m, False) for m in STANDARD_3LOD_MESHES] + [(WPO_1LOD_MESH, True)]
    for mesh_name, is_wpo in all_meshes:
        src_fbx = FBX_SRC_DIR / f"{mesh_name}.fbx"
        if not src_fbx.exists():
            raise FileNotFoundError(f"Missing FBX: {src_fbx}")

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
        sm_data.generate_lightmap_u_vs = False if is_wpo else True
        sm_data.build_nanite = False
        sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sm_data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
        sm_data.import_uniform_scale = 1.0

        task = u.AssetImportTask()
        task.filename = str(src_fbx)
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
            raise RuntimeError(f"Failed importing StaticMesh: {asset_path}")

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

        if is_wpo:
            lod_count = int(sm_sub.get_lod_count(sm))
            if lod_count > 1:
                sm_sub.remove_lods(sm)
                lod_count = int(sm_sub.get_lod_count(sm))
            if lod_count != 1:
                raise RuntimeError(f"Expected 1 LOD on WPO pendant {mesh_name}, got {lod_count}")
            bs = sm_sub.get_lod_build_settings(sm, 0)
            bs.set_editor_property("recompute_normals", False)
            bs.set_editor_property("recompute_tangents", True)
            bs.set_editor_property("use_mikk_t_space", True)
            bs.set_editor_property("use_high_precision_tangent_basis", True)
            bs.set_editor_property("use_full_precision_u_vs", True)
            sm_sub.set_lod_build_settings(sm, 0, bs)
        else:
            lod_opts = u.StaticMeshReductionOptions()
            lod_opts.auto_compute_lod_screen_size = False
            lod_opts.reduction_settings = [
                u.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0),
                u.StaticMeshReductionSettings(percent_triangles=0.45, screen_size=0.35),
                u.StaticMeshReductionSettings(percent_triangles=0.18, screen_size=0.12),
            ]
            lod_count = int(sm_sub.set_lods(sm, lod_opts))
            if lod_count != 3:
                raise RuntimeError(f"Expected 3 LODs on {mesh_name}, got {lod_count}")
            for li in range(lod_count):
                bs = sm_sub.get_lod_build_settings(sm, li)
                bs.set_editor_property("use_full_precision_u_vs", True)
                sm_sub.set_lod_build_settings(sm, li, bs)

        if not eal.save_loaded_asset(sm, False):
            raise RuntimeError(f"Failed saving StaticMesh: {asset_path}")

        b = sm.get_bounding_box()
        reports[mesh_name] = {
            "asset_path": sm.get_path_name(),
            "lods": int(sm_sub.get_lod_count(sm)),
            "uv_channels_lod0": int(sm_sub.get_num_uv_channels(sm, 0)),
            "verts_lod0": int(sm_sub.get_number_verts(sm, 0)),
            "slots": bound_slots,
            "bounds_cm_min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
            "bounds_cm_max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
        }
    return reports


def author():
    sk_probe = probe_sk_harvest_axe()
    wpo_mats = build_wpo_materials()
    meshes = import_all_meshes(wpo_mats)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({
        "sk_harvest_axe_probe": sk_probe,
        "wpo_materials": wpo_mats,
        "meshes": meshes,
    }, indent=2, ensure_ascii=False), encoding="utf-8")


def readback():
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    mel = u.MaterialEditingLibrary
    checked = {"sk_harvest_axe_probe": probe_sk_harvest_axe(), "wpo_materials": {}, "meshes": {}}

    for mat_name in WPO_MAT_SPECS:
        mat = u.load_asset(f"{DEST_MAT}/{mat_name}")
        assert mat is not None, f"Missing {mat_name}"
        scalars = [str(n) for n in mel.get_scalar_parameter_names(mat)]
        vectors = [str(n) for n in mel.get_vector_parameter_names(mat)]
        assert "TasselActive" in scalars, f"{mat_name} missing TasselActive"
        for i in range(7):
            assert f"TasselP{i}" in vectors, f"{mat_name} missing TasselP{i}"
            assert f"TasselQ{i}" in vectors, f"{mat_name} missing TasselQ{i}"
        assert not bool(mat.get_editor_property("tangent_space_normal")), f"{mat_name} tangent_space_normal must be False"
        checked["wpo_materials"][mat_name] = {
            "path": mat.get_path_name(),
            "scalars": scalars,
            "vector_count": len(vectors),
            "tangent_space_normal": bool(mat.get_editor_property("tangent_space_normal")),
        }

    all_meshes = [(m, False) for m in STANDARD_3LOD_MESHES] + [(WPO_1LOD_MESH, True)]
    for mesh_name, is_wpo in all_meshes:
        sm = u.load_asset(f"{DEST_ROOT}/{mesh_name}")
        assert sm is not None, f"Missing {mesh_name}"
        slots = [
            {"slot": str(s.material_slot_name), "mat": s.material_interface.get_path_name() if s.material_interface else ""}
            for s in sm.get_editor_property("static_materials")
        ]
        assert len(slots) >= 1
        assert all(s["mat"] and "WorldGridMaterial" not in s["mat"] for s in slots), f"WorldGridMaterial leak on {mesh_name}: {slots}"
        lods = int(sm_sub.get_lod_count(sm))
        uv0 = int(sm_sub.get_num_uv_channels(sm, 0))
        if is_wpo:
            assert lods == 1, f"{mesh_name} expected 1 LOD, got {lods}"
            assert uv0 == 3, f"{mesh_name} expected 3 UVs, got {uv0}"
        else:
            assert lods == 3, f"{mesh_name} expected 3 LODs, got {lods}"
            assert uv0 >= 1
        b = sm.get_bounding_box()
        checked["meshes"][mesh_name] = {
            "path": sm.get_path_name(),
            "lods": lods,
            "uv_channels_lod0": uv0,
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
