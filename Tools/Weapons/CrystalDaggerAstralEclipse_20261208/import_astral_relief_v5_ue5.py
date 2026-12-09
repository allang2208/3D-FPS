"""Headless UE 5.8 Importer for Astral Eclipse 3D CAD-Conformal Jewelry Relief (V5).

Imports all 6 blade-variant 3D relief StaticMeshes + creates 3 shared SM6 VertexColor materials
under /Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D/:
- Materials/M_AstralRelief_Platinum
- Materials/M_AstralRelief_IndigoEnamel
- Materials/M_AstralRelief_StarGem
- SM_CrystalDagger_AstralEclipse_{Factory,Swift,HeavyBack,FoldedBalanced,CrescentRecurve,CrystalStrata}
  * Nanite = False, AutoGenerateCollision = False, GenerateLightmapUVs = False
  * VertexColorImportOption = REPLACE, ImportNormalsAndTangents
  * 3 LODs (100% / 45% / 18%), 3 named material slots (0..2)
  * Metadata tag RuneRevision = CrystalDaggerAstralEclipse_CADReliefV5
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import unreal as u

V4_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\MeleeUniversalRunesV4_20261208")
if str(V4_DIR) not in sys.path:
    sys.path.insert(0, str(V4_DIR))

import import_runes_v4_ue5 as v4  # noqa: E402

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CrystalDaggerAstralEclipse_20261208\CADReliefV5")
AUDIT_PATH = PROD_DIR / "cad_relief_v5_audit.json"
RECEIPT_PATH = PROD_DIR / "relief3d_import_receipt.json"

RELIEF_PKG = "/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D"
RELIEF_MAT_PKG = f"{RELIEF_PKG}/Materials"

VARIANT_INFO = [
    ("factory", "Factory"),
    ("swift_blade", "Swift"),
    ("heavy_back_blade", "HeavyBack"),
    ("folded_balanced_blade", "FoldedBalanced"),
    ("crescent_recurve_blade", "CrescentRecurve"),
    ("crystal_strata_blade", "CrystalStrata"),
]

SLOT_NAMES = [
    "M_AstralRelief_Platinum",
    "M_AstralRelief_IndigoEnamel",
    "M_AstralRelief_StarGem",
]

E = u.MaterialEditingLibrary
L = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def get_or_create_mat(pkg_dir: str, name: str) -> u.Material:
    pkg_path = f"{pkg_dir}/{name}"
    mat = u.load_asset(pkg_path)
    if not isinstance(mat, u.Material):
        mat = T.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed to create/load material: {pkg_path}")
    return mat


def wire_vc_alpha(vc_node, dst_node, dst_pin: str):
    for cand in ("Alpha", "A"):
        if E.connect_material_expressions(vc_node, cand, dst_node, dst_pin):
            return
    raise RuntimeError(f"Failed wiring VertexColor alpha to {dst_node.get_name()}.{dst_pin}")


def build_vc_sm6_material(
    name: str,
    hlsl_body: str,
    extra_inputs: dict[str, tuple] | None = None,
    need_vc_alpha: bool = False,
) -> u.Material:
    mat = get_or_create_mat(RELIEF_MAT_PKG, name)
    for expr in list(E.get_material_expressions(mat)):
        E.delete_material_expression(mat, expr)

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)

    vc = E.create_material_expression(mat, u.MaterialExpressionVertexColor, -780, 120)

    custom = E.create_material_expression(mat, u.MaterialExpressionCustom, -420, 120)
    custom.set_editor_property("description", name)
    custom.set_editor_property("code", hlsl_body)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)

    in_map: dict[str, tuple] = {"VC": (vc, "")}
    if need_vc_alpha:
        in_map["VCA"] = (vc, "__ALPHA__")
    if extra_inputs:
        for k, val in extra_inputs.items():
            if k == "ScalarGlow":
                sp = E.create_material_expression(mat, u.MaterialExpressionScalarParameter, -780, 280)
                sp.set_editor_property("parameter_name", "GlowStrength")
                sp.set_editor_property("default_value", float(val[0]))
                in_map[k] = (sp, "")
            elif k == "ScalarPulse":
                sp = E.create_material_expression(mat, u.MaterialExpressionScalarParameter, -780, 360)
                sp.set_editor_property("parameter_name", "PulseSpeed")
                sp.set_editor_property("default_value", float(val[0]))
                in_map[k] = (sp, "")
            elif k == "Time":
                tn = E.create_material_expression(mat, u.MaterialExpressionTime, -780, 440)
                in_map[k] = (tn, "")

    in_pins = []
    for k in in_map.keys():
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        in_pins.append(ci)
    custom.set_editor_property("inputs", in_pins)

    out_pins = []
    for pname, width in (("Metallic", 1), ("Emissive", 3), ("AO", 1), ("NormalTS", 3)):
        co = u.CustomOutput()
        co.set_editor_property("output_name", pname)
        co.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
        out_pins.append(co)
    custom.set_editor_property("additional_outputs", out_pins)

    for k, (src, spin) in in_map.items():
        if spin == "__ALPHA__":
            wire_vc_alpha(src, custom, k)
        else:
            v4.wire(src, spin, custom, k)

    m_rgb = E.create_material_expression(mat, u.MaterialExpressionComponentMask, -180, 40)
    m_rgb.set_editor_properties({"r": True, "g": True, "b": True, "a": False})
    v4.wire(custom, "", m_rgb, "")

    m_rgh = E.create_material_expression(mat, u.MaterialExpressionComponentMask, -180, 140)
    m_rgh.set_editor_properties({"r": False, "g": False, "b": False, "a": True})
    v4.wire(custom, "", m_rgh, "")

    slab = E.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 140, 80)
    slab.set_editor_property("shading_model_override", u.MaterialShadingModel.MSM_DEFAULT_LIT)

    v4.wire(m_rgb, "", slab, "BaseColor")
    E.connect_material_property(m_rgb, "", u.MaterialProperty.MP_BASE_COLOR)
    v4.wire(m_rgh, "", slab, "Roughness")
    E.connect_material_property(m_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    v4.wire(custom, "Metallic", slab, "Metallic")
    E.connect_material_property(custom, "Metallic", u.MaterialProperty.MP_METALLIC)
    v4.wire(custom, "NormalTS", slab, "Normal")
    E.connect_material_property(custom, "NormalTS", u.MaterialProperty.MP_NORMAL)
    v4.wire(custom, "Emissive", slab, "Emissive Color")
    E.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    E.connect_material_property(custom, "AO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    E.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)

    errs = E.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Compile error on {name}: {errs}")
    L.set_metadata_tag(mat, "RuneRevision", "CrystalDaggerAstralEclipse_CADReliefV5")
    v4.save(mat)
    return mat


def build_relief_materials() -> list[u.Material]:
    plat_hlsl = """
    float p = pow(saturate(VC.r), 0.55);
    float ao = pow(saturate(VC.g), 0.65);
    float3 c0 = float3(0.140, 0.160, 0.220);
    float3 c1 = float3(0.620, 0.660, 0.740);
    float3 c2 = float3(0.940, 0.960, 1.000);
    float3 col = (p < 0.46) ? lerp(c0, c1, p / 0.46) : lerp(c1, c2, saturate((p - 0.46) / 0.54));
    float rough = lerp(0.42, 0.22, p);
    Metallic = 0.84;
    Emissive = float3(0.0, 0.0, 0.0);
    AO = lerp(0.45, 1.0, ao);
    NormalTS = float3(0.0, 0.0, 1.0);
    return float4(col, rough);
    """
    m_plat = build_vc_sm6_material("M_AstralRelief_Platinum", plat_hlsl)

    enam_hlsl = """
    float ao = pow(saturate(VC.g), 0.65);
    float mflag = saturate(VC.b);
    float3 ind = lerp(float3(0.020, 0.028, 0.072), float3(0.058, 0.082, 0.185), ao);
    float3 mort = lerp(float3(0.240, 0.220, 0.200), float3(0.580, 0.550, 0.500), ao);
    float3 col = lerp(ind, mort, mflag);
    float rough = lerp(0.44, 0.58, mflag);
    Metallic = lerp(0.14, 0.00, mflag);
    Emissive = float3(0.0, 0.0, 0.0);
    AO = lerp(0.48, 1.0, ao);
    NormalTS = float3(0.0, 0.0, 1.0);
    return float4(col, rough);
    """
    m_enam = build_vc_sm6_material("M_AstralRelief_IndigoEnamel", enam_hlsl)

    gem_hlsl = """
    float3 col = VC.rgb;
    float pulse = 1.0 + 0.12 * sin(Time * ScalarPulse);
    Metallic = 0.0;
    Emissive = col * (saturate(VCA) * ScalarGlow * pulse);
    AO = 1.0;
    NormalTS = float3(0.0, 0.0, 1.0);
    return float4(col, 0.04);
    """
    m_gem = build_vc_sm6_material(
        "M_AstralRelief_StarGem",
        gem_hlsl,
        extra_inputs={"ScalarGlow": (2.6,), "ScalarPulse": (1.6,), "Time": ()},
        need_vc_alpha=True,
    )
    return [m_plat, m_enam, m_gem]


def import_relief_mesh(fbx_path: Path, mesh_name: str, mats: list[u.Material]) -> dict:
    if not fbx_path.exists():
        raise FileNotFoundError(f"Missing FBX: {fbx_path}")

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.auto_generate_collision = False
    sd.generate_lightmap_u_vs = False
    sd.convert_scene = True
    sd.convert_scene_unit = True
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = RELIEF_PKG
    task.destination_name = mesh_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    task.factory = u.FbxFactory()
    T.import_asset_tasks([task])

    mesh = u.load_asset(f"{RELIEF_PKG}/{mesh_name}.{mesh_name}")
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {RELIEF_PKG}/{mesh_name}")

    slots = list(mesh.get_editor_property("static_materials"))
    if len(slots) != 3:
        raise RuntimeError(f"Expected 3 material slots on {mesh_name}, got {len(slots)}")
    for idx, (slot, mat, sname) in enumerate(zip(slots, mats, SLOT_NAMES)):
        slot.set_editor_property("material_slot_name", u.Name(sname))
        slot.set_editor_property("material_interface", mat)
        mesh.set_material(idx, mat)
    mesh.set_editor_property("static_materials", slots)

    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = False
    mesh.set_editor_property("nanite_settings", ns)

    if hasattr(SM_SUB, "remove_collisions"):
        SM_SUB.remove_collisions(mesh)

    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=p, screen_size=s)
        for p, s in ((1.0, 1.0), (0.45, 0.25), (0.18, 0.08))
    ]
    if SM_SUB.set_lods(mesh, red) != 3:
        raise RuntimeError(f"Failed generating 3 LODs on {mesh_name}")

    for lod_idx in range(3):
        bs = SM_SUB.get_lod_build_settings(mesh, lod_idx)
        bs.set_editor_property("recompute_normals", False)
        bs.set_editor_property("recompute_tangents", False if lod_idx == 0 else True)
        bs.set_editor_property("use_mikk_t_space", True)
        bs.set_editor_property("use_high_precision_tangent_basis", True)
        bs.set_editor_property("use_full_precision_u_vs", True)
        SM_SUB.set_lod_build_settings(mesh, lod_idx, bs)

    L.set_metadata_tag(mesh, "RuneRevision", "CrystalDaggerAstralEclipse_CADReliefV5")
    v4.save(mesh)

    lod_tris = [int(mesh.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(mesh)))]
    b = mesh.get_bounds()
    return {
        "path": mesh.get_path_name(),
        "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        "slots": [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")],
        "lod_triangles": lod_tris,
        "bounds_cm": [round(b.box_extent.x * 2.0, 3), round(b.box_extent.y * 2.0, 3), round(b.box_extent.z * 2.0, 3)],
    }


def main():
    mats_only = os.environ.get("FPS_RELIEF_MATS_ONLY") == "1"
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    receipt = {"complete": False, "materials": [], "meshes": {}, "errors": []}
    if mats_only and RECEIPT_PATH.exists():
        try:
            prev = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
            if isinstance(prev.get("meshes"), dict):
                receipt["meshes"] = prev["meshes"]
        except Exception:
            pass
    try:
        mats = build_relief_materials()
        receipt["materials"] = [m.get_path_name() for m in mats]

        if not mats_only:
            for variant, suffix in VARIANT_INFO:
                sm_name = f"SM_CrystalDagger_AstralEclipse_{suffix}"
                fbx_path = PROD_DIR / f"{sm_name}.fbx"
                receipt["meshes"][variant] = import_relief_mesh(fbx_path, sm_name, mats)

        receipt["complete"] = True
        RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log(f"ASTRAL_RELIEF_V5_UE5_IMPORT_OK mats_only={mats_only} meshes={len(receipt['meshes'])} mats={len(receipt['materials'])}")
    except Exception as exc:
        receipt["errors"].append(repr(exc))
        RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
