r"""UE 5.8 Headless Importer for QBZ-191 Overheat V2:
  1. Upgrades /Game/Weapons/QBZ191/Obsidian20261216/Heat/M_SpiralHeat & M_MoltenCrown in-place
     (+0 MB texture VRAM! Adds Overlimit01, Quench01 iridescent steel-blue temper, and AdsDim).
  2. Imports Non-Nanite zero-collision SM_QBZ191_ThermalVortex & SM_QBZ191_SlagBurst +
     authors SM6 zero-error M_QBZ191_ThermalVortex & M_QBZ191_SlagBurst.
"""
import json
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\QBZ191OverheatV2_20261225")
SHD_DIR  = PROD_DIR / "Shaders"
FBX_DIR  = PROD_DIR / "FBX"
DEST     = "/Game/Weapons/QBZ191/Obsidian20261216/Heat"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

saved = []

def save_obj(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    saved.append(obj.get_path_name())

def make_node(mat, cls, x, y, **kwargs):
    n = L.create_material_expression(mat, cls, x, y)
    for k, v in kwargs.items():
        n.set_editor_property(k, v)
    return n

def build_custom_additive_mat(name, hlsl_file, scalar_params, with_heat_mask=False, two_sided=False, skeletal=True):
    path = f"{DEST}/{name}"
    mat = u.load_asset(path) if E.does_asset_exist(path) else AT.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("disable_depth_test", False)
    if skeletal:
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)

    clock = make_node(mat, u.MaterialExpressionTime, -1080, 120)
    edge  = make_node(mat, u.MaterialExpressionFresnel, -1080, 260)
    uv    = make_node(mat, u.MaterialExpressionTextureCoordinate, -1080, 420, coordinate_index=0)

    binds = [
        ("ClockSeconds", clock, ""),
        ("RimLight", edge, ""),
        ("ArtUV", uv, ""),
    ]
    for idx, (in_name, param_name, default_val) in enumerate(scalar_params):
        sp = make_node(mat, u.MaterialExpressionScalarParameter, -1080, -340 + idx * 105,
                       parameter_name=param_name, default_value=float(default_val))
        binds.append((in_name, sp, ""))

    if with_heat_mask:
        tx = u.load_asset(f"{DEST}/T_QBZ191_HeatMask")
        if not tx:
            raise RuntimeError("Missing existing T_QBZ191_HeatMask!")
        samp = make_node(mat, u.MaterialExpressionTextureSample, -820, 520,
                         texture=tx, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        binds.append(("HeatMask", samp, "RGB"))

    custom = make_node(mat, u.MaterialExpressionCustom, -360, -80,
                       description=name, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for key, _, _ in binds:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", key)
        inputs.append(ci)
    custom.set_editor_property("inputs", inputs)
    custom.set_editor_property("code", (SHD_DIR / hlsl_file).read_text(encoding="utf-8-sig"))

    for key, expr, out_pin in binds:
        if not L.connect_material_expressions(expr, out_pin, custom, key):
            raise RuntimeError(f"Failed binding {key} on {name}")
    if not L.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(f"Failed emissive connect on {name}")
    alpha = make_node(mat, u.MaterialExpressionConstant, -320, 260, r=1.0)
    if not L.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY):
        raise RuntimeError(f"Failed opacity connect on {name}")

    L.recompile_material(mat)
    save_obj(mat)
    u.log(f"MAT_SAVED: {path}")
    return mat

# 1) Upgrade M_SpiralHeat & M_MoltenCrown in-place (retains Heat01 + adds Overlimit01, Quench01, AdsDim!)
build_custom_additive_mat(
    "M_SpiralHeat", "SpiralV2.ush",
    [("HeatAmount", "Heat01", 0.0), ("OverlimitAmount", "Overlimit01", 0.0),
     ("QuenchAmount", "Quench01", 0.0), ("AdsDim", "AdsDim", 0.0)],
    with_heat_mask=True, two_sided=False, skeletal=True,
)
build_custom_additive_mat(
    "M_MoltenCrown", "CrownV2.ush",
    [("HeatAmount", "Heat01", 0.0), ("OverlimitAmount", "Overlimit01", 0.0),
     ("QuenchAmount", "Quench01", 0.0), ("AdsDim", "AdsDim", 0.0)],
    with_heat_mask=False, two_sided=False, skeletal=True,
)

# 2) Author M_QBZ191_ThermalVortex & M_QBZ191_SlagBurst
m_vortex = build_custom_additive_mat(
    "M_QBZ191_ThermalVortex", "ThermalVortex.ush",
    [("Progress01", "Progress01", 0.0), ("Intensity", "Intensity", 1.0), ("AdsDim", "AdsDim", 0.0)],
    with_heat_mask=False, two_sided=True, skeletal=False,
)
m_slag = build_custom_additive_mat(
    "M_QBZ191_SlagBurst", "SlagBurst.ush",
    [("Progress01", "Progress01", 0.0), ("Detonate01", "Detonate01", 0.0)],
    with_heat_mask=False, two_sided=True, skeletal=False,
)

# 3) Import SM_QBZ191_ThermalVortex & SM_QBZ191_SlagBurst (Non-Nanite, NoCollision!)
def import_vfx_sm(name, fbx_file, mat):
    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("automated_import_should_detect_type", False)
    sm_data = opts.static_mesh_import_data
    sm_data.set_editor_property("combine_meshes", True)
    sm_data.set_editor_property("auto_generate_collision", False)
    sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_file))
    task.set_editor_property("destination_path", DEST)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sm = u.load_asset(f"{DEST}/{name}")
    assert sm is not None, f"Failed import {name}"
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    SM_SUB.remove_collisions(sm)
    if len(sm.static_materials) > 0:
        sm.set_material(0, mat)
    save_obj(sm)
    u.log(f"SM_VFX_SAVED: {sm.get_path_name()} tris={sm.get_num_triangles(0)}")

import_vfx_sm("SM_QBZ191_ThermalVortex", FBX_DIR / "SM_QBZ191_ThermalVortex.fbx", m_vortex)
import_vfx_sm("SM_QBZ191_SlagBurst",     FBX_DIR / "SM_QBZ191_SlagBurst.fbx",     m_slag)

(PROD_DIR / "ue5_vfx_import_receipt.json").write_text(json.dumps({"saved": saved}, indent=2), encoding="utf-8")
u.log("QBZ191_OVERHEAT_V2_ASSETS_ALL_PASS")
