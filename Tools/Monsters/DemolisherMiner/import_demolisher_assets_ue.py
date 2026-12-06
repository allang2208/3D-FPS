"""Headless UE 5.8 importer for DemolisherMinerZombie (爆破专家) textures, materials, and 4 modular props.

Destination: /Game/Monsters/MineZombies/Demolisher/
  (Physically stored on F:/FPSGAMEData/Content/Monsters/MineZombies/Demolisher/,
   automatically covered by Config/DefaultGame.ini DirectoriesToAlwaysCook '/Game/Monsters/MineZombies'.)

Reuses existing MineZombies shared materials directly:
  - /Game/Monsters/MineZombies/Materials/M_MineProp_Leather
  - /Game/Monsters/MineZombies/Materials/M_MineProp_Iron
  - /Game/Monsters/MineZombies/Materials/M_MineProp_Brass
  - /Game/Monsters/MineZombies/Props/SM_MinerHelmet (unchanged!)
  - /Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base (unchanged!)

Writes publish receipt strictly to F: drive:
  F:/FPSGAMEData/ArtProduction/DemolisherMiner/V1_20261205/assets_import_receipt.json
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner")
TEX_DIR = SRC / "Textures"
PROP_DIR = SRC / "Exports" / "Props"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\DemolisherMiner\V1_20261205")
PROD_DIR.mkdir(parents=True, exist_ok=True)

DEST = "/Game/Monsters/MineZombies/Demolisher"
SHARED_MATS = "/Game/Monsters/MineZombies/Materials"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary

receipt = {
    "feature": "DemolisherMiner_V1_20261205",
    "package_root": DEST,
    "textures": {},
    "materials": {},
    "static_meshes": {},
    "saved": False,
    "runtime_tested": False,
    "timestamp": time.time(),
}


def save_asset(asset) -> None:
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to save asset: {asset.get_path_name()}")


def node(mat, kind, **props):
    n = LIB.create_material_expression(mat, kind)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(a, b, pin=None, output=""):
    names = [str(n) for n in LIB.get_material_expression_input_names(b)]
    if pin is None:
        pin = names[0]
    if pin not in names:
        pin = next((n for n in names if n.replace(" ", "") == pin.replace(" ", "")), pin)
    if not LIB.connect_material_expressions(a, output, b, pin):
        raise RuntimeError(f"Failed wiring {output} -> {pin} (available: {names})")


def prop(n, mp, output=""):
    if not LIB.connect_material_property(n, output, mp):
        raise RuntimeError(f"Failed connecting material property {mp}")


def tex_sample(mat, tex, stype=None, uv_node=None):
    n = node(mat, u.MaterialExpressionTextureSample, texture=tex)
    if stype is not None:
        n.set_editor_property("sampler_type", stype)
    if uv_node is not None:
        wire(uv_node, n, "UVs")
    return n


def new_material(name: str, is_skeletal: bool = False):
    pkg_dir = f"{DEST}/Materials"
    pkg_path = f"{pkg_dir}/{name}"
    m = u.load_asset(pkg_path) or TOOLS.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    for expr in list(LIB.get_material_expressions(m)):
        LIB.delete_material_expression(m, expr)
    if is_skeletal:
        m.set_editor_property("used_with_skeletal_mesh", True)
    return m


def import_texture(src_file: Path, name: str, is_srgb: bool, is_normal: bool, max_size: int):
    dest_dir = f"{DEST}/Textures"
    t = u.AssetImportTask()
    t.filename = str(src_file)
    t.destination_name = name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    TOOLS.import_asset_tasks([t])
    tex = u.load_asset(f"{dest_dir}/{name}")
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("max_texture_size", max_size)
    if is_normal:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    elif not is_srgb:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    save_asset(tex)
    receipt["textures"][name] = tex.get_path_name()
    return tex


def build_pbr_mat(mat_name: str, tex_bc, tex_n, tex_orm, is_skeletal: bool = False, uv_scale: float = 1.0):
    m = new_material(mat_name, is_skeletal=is_skeletal)
    uv = None
    if abs(uv_scale - 1.0) > 1e-4:
        uv = node(m, u.MaterialExpressionTextureCoordinate, u_tiling=uv_scale, v_tiling=uv_scale)
    s_bc = tex_sample(m, tex_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
    s_orm = tex_sample(m, tex_orm, u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    s_n = tex_sample(m, tex_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    prop(s_bc, u.MaterialProperty.MP_BASE_COLOR, "RGB")
    prop(s_orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
    prop(s_orm, u.MaterialProperty.MP_ROUGHNESS, "G")
    prop(s_orm, u.MaterialProperty.MP_METALLIC, "B")
    prop(s_n, u.MaterialProperty.MP_NORMAL, "RGB")
    LIB.recompile_material(m)
    save_asset(m)
    receipt["materials"][mat_name] = m.get_path_name()
    return m


def build_fuse_ember_mat():
    """Dynamic emissive burning fuse ember material with ScalarParameter 'EmissiveBoost' & VectorParameter 'EmberColor'."""
    m = new_material("M_Demolisher_FuseEmber", is_skeletal=False)
    col = node(m, u.MaterialExpressionVectorParameter, parameter_name=u.Name("EmberColor"),
               default_value=u.LinearColor(1.0, 0.38, 0.05, 1.0))
    boost = node(m, u.MaterialExpressionScalarParameter, parameter_name=u.Name("EmissiveBoost"), default_value=14.0)
    mul = node(m, u.MaterialExpressionMultiply)
    wire(col, mul, "A", "RGB")
    wire(boost, mul, "B")
    rough = node(m, u.MaterialExpressionConstant, r=0.22)
    prop(col, u.MaterialProperty.MP_BASE_COLOR, "RGB")
    prop(rough, u.MaterialProperty.MP_ROUGHNESS)
    prop(mul, u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.recompile_material(m)
    save_asset(m)
    receipt["materials"]["M_Demolisher_FuseEmber"] = m.get_path_name()
    return m


def import_static_prop(fbx_name: str, asset_name: str, mat_map: dict[str, u.MaterialInterface], auto_col: bool = False):
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.convert_scene = True
    sd.convert_scene_unit = True
    sd.auto_generate_collision = auto_col
    sd.import_uniform_scale = 1.0

    t = u.AssetImportTask()
    t.filename = str(PROP_DIR / fbx_name)
    t.destination_name = asset_name
    t.destination_path = f"{DEST}/Props"
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = u.load_asset(f"{DEST}/Props/{asset_name}")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {asset_name}")

    old_mats = list(sm.get_editor_property("static_materials"))
    new_mats = u.Array(u.StaticMaterial)
    bound_list = []
    for idx, osm in enumerate(old_mats):
        sname = str(osm.get_editor_property("material_slot_name"))
        matched = None
        for key, m_obj in mat_map.items():
            if key in sname:
                matched = m_obj
                break
        if matched is None:
            raise RuntimeError(f"Unmatched material slot '{sname}' on {asset_name} (keys={list(mat_map.keys())})")
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", matched)
        nsm.set_editor_property("material_slot_name", u.Name(sname))
        try:
            nsm.set_editor_property("imported_material_slot_name", u.Name(sname))
        except Exception:
            pass
        new_mats.append(nsm)
        bound_list.append({"idx": idx, "slot": sname, "material": matched.get_path_name()})
    sm.set_editor_property("static_materials", new_mats)

    # Generate 3-tier LODs cleanly for runtime performance
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    if sm_sub:
        try:
            lods = u.StaticMeshReductionOptions()
            lods.auto_compute_lod_screen_size = True
            s0 = u.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0)
            s1 = u.StaticMeshReductionSettings(percent_triangles=0.45, screen_size=0.35)
            s2 = u.StaticMeshReductionSettings(percent_triangles=0.20, screen_size=0.14)
            lods.reduction_settings = [s0, s1, s2]
            sm_sub.set_lods(sm, lods)
        except Exception as exc:
            u.log_warning(f"LOD generation skipped on {asset_name}: {exc}")

    save_asset(sm)
    b = sm.get_bounds()
    receipt["static_meshes"][asset_name] = {
        "path": sm.get_path_name(),
        "bounds_extent_cm": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
        "materials": bound_list,
    }
    print(f"[UE_IMPORT_OK] {asset_name} extent_cm={receipt['static_meshes'][asset_name]['bounds_extent_cm']}")
    return sm


def main() -> None:
    # 1. Load reused MineZombies shared prop materials
    m_leather = u.load_asset(f"{SHARED_MATS}/M_MineProp_Leather")
    m_iron = u.load_asset(f"{SHARED_MATS}/M_MineProp_Iron")
    m_brass = u.load_asset(f"{SHARED_MATS}/M_MineProp_Brass")
    for m_name, m_obj in (("M_MineProp_Leather", m_leather), ("M_MineProp_Iron", m_iron), ("M_MineProp_Brass", m_brass)):
        if not isinstance(m_obj, u.MaterialInterface):
            raise RuntimeError(f"Missing shared MineZombies material: {SHARED_MATS}/{m_name}")

    # 2. Import Demolisher textures (Body/Head/Hand blast-soot + Dynamite/FuseRope)
    tx = {}
    for prefix, msz in (
        ("T_DemolisherMiner_Body", 2048),
        ("T_DemolisherMiner_Head", 2048),
        ("T_DemolisherMiner_Hand", 1024),
        ("T_Demolisher_Dynamite", 2048),
        ("T_Demolisher_FuseRope", 1024),
    ):
        tx[f"{prefix}_BC"]  = import_texture(TEX_DIR / f"{prefix}_BC.png",  f"{prefix}_BC",  True,  False, msz)
        tx[f"{prefix}_N"]   = import_texture(TEX_DIR / f"{prefix}_N.png",   f"{prefix}_N",   False, True,  msz)
        tx[f"{prefix}_ORM"] = import_texture(TEX_DIR / f"{prefix}_ORM.png", f"{prefix}_ORM", False, False, msz)

    # 3. Build Demolisher materials
    build_pbr_mat("M_DemolisherMiner_Body", tx["T_DemolisherMiner_Body_BC"], tx["T_DemolisherMiner_Body_N"], tx["T_DemolisherMiner_Body_ORM"], is_skeletal=True)
    build_pbr_mat("M_DemolisherMiner_Head", tx["T_DemolisherMiner_Head_BC"], tx["T_DemolisherMiner_Head_N"], tx["T_DemolisherMiner_Head_ORM"], is_skeletal=True)
    build_pbr_mat("M_DemolisherMiner_Hand", tx["T_DemolisherMiner_Hand_BC"], tx["T_DemolisherMiner_Hand_N"], tx["T_DemolisherMiner_Hand_ORM"], is_skeletal=True)
    m_dyn = build_pbr_mat("M_Demolisher_Dynamite", tx["T_Demolisher_Dynamite_BC"], tx["T_Demolisher_Dynamite_N"], tx["T_Demolisher_Dynamite_ORM"], is_skeletal=False, uv_scale=1.6)
    m_fuse = build_pbr_mat("M_Demolisher_FuseRope", tx["T_Demolisher_FuseRope_BC"], tx["T_Demolisher_FuseRope_N"], tx["T_Demolisher_FuseRope_ORM"], is_skeletal=False, uv_scale=2.4)
    m_ember = build_fuse_ember_mat()

    # 4. Import 4 modular props & bind exact shared + new materials
    mat_map = {
        "Dynamite":  m_dyn,
        "FuseRope":  m_fuse,
        "FuseEmber": m_ember,
        "Leather":   m_leather,
        "Iron":      m_iron,
        "Brass":     m_brass,
    }
    import_static_prop("SM_DemolisherDynamite.fbx", "SM_DemolisherDynamite", mat_map, auto_col=False)
    import_static_prop("SM_DemolisherDynamite_Projectile.fbx", "SM_DemolisherDynamite_Projectile", mat_map, auto_col=False)
    import_static_prop("SM_DemolisherChestHarness.fbx", "SM_DemolisherChestHarness", mat_map, auto_col=False)
    import_static_prop("SM_DemolisherWaistRig.fbx", "SM_DemolisherWaistRig", mat_map, auto_col=False)

    receipt["saved"] = True
    out_path = PROD_DIR / "assets_import_receipt.json"
    out_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("DEMOLISHER_UE_IMPORT_COMPLETE:", out_path)


if __name__ == "__main__":
    main()
