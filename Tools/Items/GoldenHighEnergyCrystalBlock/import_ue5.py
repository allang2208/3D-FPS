"""UE 5.8 Headless (-NullRHI) Importer for Golden High-Energy Crystal Block (2x2 Quest/Core Item).

Publishes into ALREADY-COOKED /Game/Items/Smelting/Ore (F drive via Content/ junction):
  1. /Game/Items/Smelting/Ore/T_GoldenEnergyCrystalBlock_{BC,N,ORM,Emissive} (2K streaming)
  2. /Game/Items/Smelting/Ore/M_GoldenEnergyCrystalBlock (SM6 MSM_ClearCoat + gentle golden pulse)
     + /Game/Items/Smelting/Ore/MI_GoldenEnergyCrystalBlock
  3. /Game/Items/Smelting/Ore/SM_GoldenEnergyCrystalBlock (Non-Nanite 3 LODs + convex collision >= 1)
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/GoldenHighEnergyCrystalBlock/20261213-V2")
FBX_DIR = SRC_ROOT / "FBX"
TEX_DIR = SRC_ROOT / "Textures"
RECEIPT_PATH = SRC_ROOT / "ue5_import_receipt.json"
PKG_DIR = "/Game/Items/Smelting/Ore"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
MESH_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

receipt = {
    "feature": "GoldenHighEnergyCrystalBlock_V2_Cubic_20261213",
    "timestamp": time.time(),
    "textures": {},
    "materials": {},
    "meshes": {},
    "runtime_tested": False,
}


def save_asset(asset, retries: int = 6):
    for i in range(retries):
        if EAL.save_loaded_asset(asset, only_if_is_dirty=False):
            return
        if i + 1 < retries:
            time.sleep(1.0)
    raise RuntimeError(f"Failed saving asset: {asset.get_path_name()}")


def clear_material_expressions(mat):
    if hasattr(MEL, "get_material_expressions"):
        for e in list(MEL.get_material_expressions(mat)):
            MEL.delete_material_expression(mat, e)
        rem = list(MEL.get_material_expressions(mat))
        assert len(rem) == 0, f"Stale expressions remained: {len(rem)}"
    else:
        MEL.delete_all_material_expressions(mat)


def ensure_material(pkg_dir: str, name: str):
    EAL.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if EAL.does_asset_exist(full):
        mat = EAL.load_asset(full)
        clear_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed creating material {full}")
    return mat


def make_expr(mat, cls, x=0, y=0, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def must_wire(src, src_out: str, dst, dst_in: str):
    if not MEL.connect_material_expressions(src, src_out, dst, dst_in):
        raise RuntimeError(f"Wire failed: {src.get_name()}.{src_out!r} -> {dst.get_name()}.{dst_in!r}")


def must_prop(src, src_out: str, prop):
    if not MEL.connect_material_property(src, src_out, prop):
        raise RuntimeError(f"Connect property failed: {src.get_name()}.{src_out!r} -> {prop}")


def import_texture(src_file: Path, name: str, is_srgb: bool, is_normal: bool, is_mask: bool = False):
    assert src_file.exists(), f"Missing texture: {src_file}"
    EAL.make_directory(PKG_DIR)
    pkg = f"{PKG_DIR}/{name}"
    t = u.AssetImportTask()
    t.filename = str(src_file)
    t.destination_path = PKG_DIR
    t.destination_name = name
    t.automated = True
    t.replace_existing = True
    t.save = False
    TOOLS.import_asset_tasks([t])
    tex = EAL.load_asset(pkg)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {pkg}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", 2048)
    if is_normal:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    elif is_mask:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    save_asset(tex)
    receipt["textures"][name] = tex.get_path_name()
    print(f"  [TEX-OK] {name}", flush=True)
    return tex


def build_material(t_bc, t_n, t_orm, t_em):
    mat = ensure_material(PKG_DIR, "M_GoldenEnergyCrystalBlock")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("two_sided", False)

    s_bc = make_expr(mat, u.MaterialExpressionTextureSample, -720, -320, texture=t_bc,
                     sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_n = make_expr(mat, u.MaterialExpressionTextureSample, -720, -80, texture=t_n,
                    sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    s_orm = make_expr(mat, u.MaterialExpressionTextureSample, -720, 160, texture=t_orm,
                      sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_em = make_expr(mat, u.MaterialExpressionTextureSample, -720, 420, texture=t_em,
                     sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    # ClearCoat strictly on glassy non-metallic crystal facets: saturate((0.30 - Roughness) * 6.0) * (1 - Metallic) * 0.65
    c_thresh = make_expr(mat, u.MaterialExpressionConstant, -520, 120, r=0.30)
    sub_r = make_expr(mat, u.MaterialExpressionSubtract, -380, 140)
    must_wire(c_thresh, "", sub_r, "A")
    must_wire(s_orm, "G", sub_r, "B")
    c_gain = make_expr(mat, u.MaterialExpressionConstant, -380, 220, r=6.0)
    mul_r = make_expr(mat, u.MaterialExpressionMultiply, -240, 160)
    must_wire(sub_r, "", mul_r, "A")
    must_wire(c_gain, "", mul_r, "B")
    sat_r = make_expr(mat, u.MaterialExpressionSaturate, -120, 160)
    must_wire(mul_r, "", sat_r, "")

    one_minus_m = make_expr(mat, u.MaterialExpressionOneMinus, -380, 280)
    must_wire(s_orm, "B", one_minus_m, "")
    coat_mask = make_expr(mat, u.MaterialExpressionMultiply, -100, 260)
    must_wire(sat_r, "", coat_mask, "A")
    must_wire(one_minus_m, "", coat_mask, "B")
    c_coat_str = make_expr(mat, u.MaterialExpressionScalarParameter, -100, 340,
                           parameter_name="ClearCoatStrength", default_value=0.72)
    coat_out = make_expr(mat, u.MaterialExpressionMultiply, 40, 280)
    must_wire(coat_mask, "", coat_out, "A")
    must_wire(c_coat_str, "", coat_out, "B")

    coat_r = make_expr(mat, u.MaterialExpressionScalarParameter, 40, 360,
                       parameter_name="ClearCoatRoughness", default_value=0.12)

    # Gentle living pulse on emissive golden veins (0.88 + 0.12*sin(Time * 1.6))
    e_time = make_expr(mat, u.MaterialExpressionTime, -720, 620)
    c_freq = make_expr(mat, u.MaterialExpressionConstant, -720, 700, r=0.25)
    t_mul = make_expr(mat, u.MaterialExpressionMultiply, -560, 640)
    must_wire(e_time, "", t_mul, "A")
    must_wire(c_freq, "", t_mul, "B")
    e_sin = make_expr(mat, u.MaterialExpressionSine, -440, 640)
    must_wire(t_mul, "", e_sin, "")
    c_amp = make_expr(mat, u.MaterialExpressionConstant, -440, 720, r=0.12)
    amp_mul = make_expr(mat, u.MaterialExpressionMultiply, -320, 640)
    must_wire(e_sin, "", amp_mul, "A")
    must_wire(c_amp, "", amp_mul, "B")
    c_base = make_expr(mat, u.MaterialExpressionConstant, -320, 720, r=0.92)
    pulse = make_expr(mat, u.MaterialExpressionAdd, -200, 640)
    must_wire(amp_mul, "", pulse, "A")
    must_wire(c_base, "", pulse, "B")

    em_boost = make_expr(mat, u.MaterialExpressionScalarParameter, -320, 520,
                         parameter_name="EmissiveBoost", default_value=1.45)
    em_gain = make_expr(mat, u.MaterialExpressionMultiply, -80, 560)
    must_wire(em_boost, "", em_gain, "A")
    must_wire(pulse, "", em_gain, "B")
    em_out = make_expr(mat, u.MaterialExpressionMultiply, 60, 480)
    must_wire(s_em, "RGB", em_out, "A")
    must_wire(em_gain, "", em_out, "B")

    mma = make_expr(mat, u.MaterialExpressionMakeMaterialAttributes, 240, 120)
    must_wire(s_bc, "RGB", mma, "BaseColor")
    must_wire(s_n, "RGB", mma, "Normal")
    must_wire(s_orm, "R", mma, "AmbientOcclusion")
    must_wire(s_orm, "G", mma, "Roughness")
    must_wire(s_orm, "B", mma, "Metallic")
    must_wire(em_out, "", mma, "EmissiveColor")
    must_wire(coat_out, "", mma, "ClearCoat")
    must_wire(coat_r, "", mma, "ClearCoatRoughness")
    must_prop(mma, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)

    err = MEL.recompile_material(mat)
    if err:
        raise RuntimeError(f"M_GoldenEnergyCrystalBlock compile failed: {err}")
    save_asset(mat)
    receipt["materials"]["M_GoldenEnergyCrystalBlock"] = mat.get_path_name()

    mi_path = f"{PKG_DIR}/MI_GoldenEnergyCrystalBlock"
    mi = EAL.load_asset(mi_path) if EAL.does_asset_exist(mi_path) else TOOLS.create_asset(
        "MI_GoldenEnergyCrystalBlock", PKG_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    mi.set_editor_property("parent", mat)
    MEL.set_material_instance_scalar_parameter_value(mi, "EmissiveBoost", 1.65)
    MEL.set_material_instance_scalar_parameter_value(mi, "ClearCoatStrength", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi, "ClearCoatRoughness", 0.12)
    MEL.update_material_instance(mi)
    save_asset(mi)
    receipt["materials"]["MI_GoldenEnergyCrystalBlock"] = mi.get_path_name()
    print("  [MAT-OK] M_GoldenEnergyCrystalBlock + MI_GoldenEnergyCrystalBlock compiled 0 errors", flush=True)
    return mat, mi


def import_mesh(mi):
    lod0 = FBX_DIR / "SM_GoldenEnergyCrystalBlock_LOD0.fbx"
    lod1 = FBX_DIR / "SM_GoldenEnergyCrystalBlock_LOD1.fbx"
    lod2 = FBX_DIR / "SM_GoldenEnergyCrystalBlock_LOD2.fbx"
    assert lod0.exists() and lod1.exists() and lod2.exists(), "Missing LOD FBXs!"

    pkg = f"{PKG_DIR}/SM_GoldenEnergyCrystalBlock"
    task = u.AssetImportTask()
    task.filename = str(lod0)
    task.destination_path = PKG_DIR
    task.destination_name = "SM_GoldenEnergyCrystalBlock"
    task.automated = True
    task.replace_existing = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    TOOLS.import_asset_tasks([task])
    sm = EAL.load_asset(pkg)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {pkg}")

    MESH_SUB.import_lod(sm, 1, str(lod1))
    MESH_SUB.import_lod(sm, 2, str(lod2))

    # Non-Nanite small item pickup (3 LODs)
    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    sm.set_material(0, mi)

    MESH_SUB.remove_collisions(sm)
    MESH_SUB.set_convex_decomposition_collisions(sm, 4, 16, 100000)
    bs = sm.get_editor_property("body_setup")
    assert bs is not None, "Missing BodySetup"
    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    agg = bs.get_editor_property("agg_geom")
    convex_count = len(agg.get_editor_property("convex_elems"))
    if convex_count < 1:
        shape_enum = getattr(u, "ScriptCollisionShapeType", None) or u.ScriptingCollisionShapeType
        MESH_SUB.add_simple_collisions(sm, shape_enum.NDOP10_Z)
        agg = sm.get_editor_property("body_setup").get_editor_property("agg_geom")
        convex_count = len(agg.get_editor_property("convex_elems"))
    assert convex_count >= 1, f"Convex collision failed: {convex_count}"

    save_asset(sm)
    lod_tris = [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]
    b = sm.get_bounding_box()
    assert len(lod_tris) == 3 and lod_tris[0] >= 4000, f"Unexpected LOD tris: {lod_tris}"
    assert 15.0 <= float(b.max.z) <= 35.0 and abs(float(b.min.z)) <= 1.0, f"Unexpected UE cm bounds Z: {b.min.z}..{b.max.z}"
    receipt["meshes"]["SM_GoldenEnergyCrystalBlock"] = {
        "path": sm.get_path_name(),
        "nanite": False,
        "lods": lod_tris,
        "convex_elems": convex_count,
        "bounds_min": [round(float(b.min.x), 2), round(float(b.min.y), 2), round(float(b.min.z), 2)],
        "bounds_max": [round(float(b.max.x), 2), round(float(b.max.y), 2), round(float(b.max.z), 2)],
    }
    print(f"  [MESH-OK] SM_GoldenEnergyCrystalBlock lods={lod_tris} convex={convex_count} boundsZ=({b.min.z:.1f}..{b.max.z:.1f})", flush=True)


def main():
    t0 = time.time()
    print("=== Importing Golden High-Energy Crystal Block (UE 5.8) ===", flush=True)
    t_bc  = import_texture(TEX_DIR / "T_GoldenEnergyCrystalBlock_BC.png", "T_GoldenEnergyCrystalBlock_BC", is_srgb=True, is_normal=False)
    t_n   = import_texture(TEX_DIR / "T_GoldenEnergyCrystalBlock_N.png", "T_GoldenEnergyCrystalBlock_N", is_srgb=False, is_normal=True)
    t_orm = import_texture(TEX_DIR / "T_GoldenEnergyCrystalBlock_ORM.png", "T_GoldenEnergyCrystalBlock_ORM", is_srgb=False, is_normal=False, is_mask=True)
    t_em  = import_texture(TEX_DIR / "T_GoldenEnergyCrystalBlock_Emissive.png", "T_GoldenEnergyCrystalBlock_Emissive", is_srgb=True, is_normal=False)

    _, mi = build_material(t_bc, t_n, t_orm, t_em)
    import_mesh(mi)

    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== COMPLETE in {time.time() - t0:.1f}s -> {RECEIPT_PATH} ===", flush=True)


if __name__ == "__main__":
    main()
