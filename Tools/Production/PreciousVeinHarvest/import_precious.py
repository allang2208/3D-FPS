"""Headless UE 5.8 Importer for PreciousVeinHarvest_20261220 (Copper, Silver, Gold) inside an isolated Host project.
Authors:
  - /Game/WorldGeneration/TemperateHills/OreRocks/M_HillsPreciousOreMV (Single-slot HISM-safe PBR: BC / N / ORM)
  - /Game/WorldGeneration/TemperateHills/OreRocks/Textures/T_Hills{Copper,Silver,Gold}VeinMV_<Key>_{BC,N,ORM} (36 maps)
  - /Game/WorldGeneration/TemperateHills/OreRocks/MI_OreHost_{Copper,Silver,Gold}_<Key> (12 MIs)
  - /Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{0..3}A_{Copper,Silver,Gold} (12 meshes: 1 slot, 4 LODs, Non-Nanite, multi-hull UCX, -45cm root)
"""
import json, os
from pathlib import Path
import unreal as u

root = Path(os.environ["HARVEST_AUTHOR_ROOT"]).resolve()
report = Path(os.environ["HARVEST_RECEIPT"]).resolve()
project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if project != report.parent / "Host" or "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Only the isolated headless host may write these staging packages.")

OUT = "/Game/WorldGeneration/TemperateHills/OreRocks"
TEX_OUT = OUT + "/Textures"
A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
K = u.TextureCompressionSettings
T = u.MaterialSamplerType
P = u.MaterialProperty


def save(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_name())
    return asset.get_path_name()


def get_or_create(name, cls, factory):
    pkg = f"{OUT}/{name}"
    return u.load_asset(pkg) if E.does_asset_exist(pkg) else A.create_asset(name, OUT, cls, factory)


def import_file(f: Path, dest: str, is_fbx: bool = False):
    if not f.is_file():
        raise FileNotFoundError(str(f))
    t = u.AssetImportTask()
    t.filename = str(f)
    t.destination_path = dest
    t.destination_name = f.stem
    t.automated = True
    t.replace_existing = True
    t.replace_existing_settings = True
    t.save = False
    if is_fbx:
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_animations = False
        opts.import_materials = False
        opts.import_textures = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        data = opts.static_mesh_import_data
        data.combine_meshes = True
        data.auto_generate_collision = False
        data.one_convex_hull_per_ucx = True
        data.convert_scene_unit = True
        data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        data.set_editor_property("generate_lightmap_u_vs", False)
        t.factory = u.FbxFactory()
        t.options = opts
    A.import_asset_tasks([t])
    asset = u.load_asset(f"{dest}/{f.stem}")
    if not asset:
        raise RuntimeError(f"Import failed: {f}")
    asset.modify()
    return asset


entries = json.loads((root / "variants.json").read_text(encoding="utf-8"))
MINERALS = ("Copper", "Silver", "Gold")
SLOTS = (("00A", "A_RidgeLode"), ("01A", "B_BandedSlab"), ("02A", "C_SpireVein"), ("03A", "D_ShearBlock"))
EXPECTED = {f"SM_LS_Rock_{shape}_{m}": (m, key) for m in MINERALS for shape, key in SLOTS}
if {e["name"]: (e["mineral"], e["variant"]) for e in entries} != EXPECTED:
    raise ValueError("PreciousVeinHarvest batch must cover all 12 SM_LS_Rock_0{0..3}A_{Copper,Silver,Gold} -> A..D")

# 1) Import all 36 2K PBR textures
saved_textures = []
tex_by_key = {}
for entry in entries:
    m = entry["mineral"]
    key = entry["variant"]
    tmap = {}
    for tag, codec in (("BC", K.TC_DEFAULT), ("N", K.TC_NORMALMAP), ("ORM", K.TC_MASKS)):
        tex = import_file(root / "Textures" / f"T_Hills{m}VeinMV_{key}_{tag}.png", TEX_OUT, False)
        tex.set_editor_property("compression_settings", codec)
        tex.set_editor_property("srgb", tag == "BC")
        tex.set_editor_property("never_stream", False)
        tex.set_editor_property("flip_green_channel", False)
        saved_textures.append(save(tex))
        tmap[tag] = tex
    tex_by_key[(m, key)] = tmap

# 2) Build shared single-slot HISM-safe master material M_HillsPreciousOreMV
master = get_or_create("M_HillsPreciousOreMV", u.Material, u.MaterialFactoryNew())
L.delete_all_material_expressions(master)
master.set_editor_property("used_with_instanced_static_meshes", True)
master.set_editor_property("used_with_nanite", True)

default_t = tex_by_key[("Copper", "A_RidgeLode")]

n_bc = L.create_material_expression(master, u.MaterialExpressionTextureSampleParameter2D, -580, -280)
n_bc.set_editor_property("parameter_name", "OreVein_BC")
n_bc.set_editor_property("texture", default_t["BC"])
n_bc.set_editor_property("sampler_type", T.SAMPLERTYPE_COLOR)

n_tint = L.create_material_expression(master, u.MaterialExpressionVectorParameter, -580, -520)
n_tint.set_editor_property("parameter_name", "AlbedoTint")
n_tint.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

n_mul_bc = L.create_material_expression(master, u.MaterialExpressionMultiply, -240, -320)
L.connect_material_expressions(n_bc, "", n_mul_bc, "A")
L.connect_material_expressions(n_tint, "", n_mul_bc, "B")
if not L.connect_material_property(n_mul_bc, "", P.MP_BASE_COLOR):
    raise RuntimeError("Connect BaseColor failed")

n_orm = L.create_material_expression(master, u.MaterialExpressionTextureSampleParameter2D, -580, 40)
n_orm.set_editor_property("parameter_name", "OreVein_ORM")
n_orm.set_editor_property("texture", default_t["ORM"])
n_orm.set_editor_property("sampler_type", T.SAMPLERTYPE_MASKS)
if not L.connect_material_property(n_orm, "R", P.MP_AMBIENT_OCCLUSION):
    raise RuntimeError("Connect AO failed")
if not L.connect_material_property(n_orm, "G", P.MP_ROUGHNESS):
    raise RuntimeError("Connect Roughness failed")
if not L.connect_material_property(n_orm, "B", P.MP_METALLIC):
    raise RuntimeError("Connect Metallic failed")

n_norm = L.create_material_expression(master, u.MaterialExpressionTextureSampleParameter2D, -580, 360)
n_norm.set_editor_property("parameter_name", "OreVein_N")
n_norm.set_editor_property("texture", default_t["N"])
n_norm.set_editor_property("sampler_type", T.SAMPLERTYPE_NORMAL)
if not L.connect_material_property(n_norm, "", P.MP_NORMAL):
    raise RuntimeError("Connect Normal failed")

L.recompile_material(master)
master_path = save(master)

# 3) Create 12 per-variant MI_OreHost_{Mineral}_{Key} instances and import SM_LS_Rock_0{0..3}A_{Mineral}
instances = {}
records = []
for entry in entries:
    name = entry["name"]
    m = entry["mineral"]
    key = entry["variant"]
    tmap = tex_by_key[(m, key)]

    mi = get_or_create(f"MI_OreHost_{m}_{key}", u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi, master)
    for param, tag in (("OreVein_BC", "BC"), ("OreVein_ORM", "ORM"), ("OreVein_N", "N")):
        L.set_material_instance_texture_parameter_value(mi, param, tmap[tag])
    L.update_material_instance(mi)
    for param, tag in (("OreVein_BC", "BC"), ("OreVein_ORM", "ORM"), ("OreVein_N", "N")):
        mapped = L.get_material_instance_texture_parameter_value(mi, param)
        if not mapped or mapped.get_path_name() != tmap[tag].get_path_name():
            raise RuntimeError(f"{m}/{key} failed binding texture param {param}")
    instances[f"{m}_{key}"] = save(mi)

    asset = import_file(root / "FBX" / f"{name}.fbx", OUT, True)
    if len(asset.get_editor_property("static_materials")) != 1:
        raise RuntimeError(f"Expected 1 material slot on {name}")
    asset.set_material(0, mi)

    ns = asset.get_editor_property("nanite_settings")
    ns.enabled = True
    ns.explicit_tangents = True
    ns.keep_percent_triangles = 1.0
    ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
    ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles = 1.0
    asset.set_editor_property("nanite_settings", ns)

    settings = u.StaticMeshReductionOptions()
    levels = []
    for ratio, screen in [(1.0, 1.0), (0.25, 0.42), (0.067, 0.20), (0.018, 0.07)]:
        lv = u.StaticMeshReductionSettings()
        lv.percent_triangles = ratio
        lv.screen_size = screen
        levels.append(lv)
    settings.reduction_settings = levels
    settings.auto_compute_lod_screen_size = False
    sm.set_lods(asset, settings)

    body = asset.get_editor_property("body_setup")
    convex = len(body.get_editor_property("agg_geom").get_editor_property("convex_elems"))
    lods = sm.get_lod_count(asset)
    box = asset.get_bounding_box()
    nanite_on = bool(asset.get_editor_property("nanite_settings").enabled)
    if not nanite_on or convex != entry["hulls"] or lods != 4 or abs(box.min.z + 45.0) > 1.0:
        raise RuntimeError(
            f"{name} contract failed: nanite={nanite_on}, UCX={convex} (want {entry['hulls']}), LOD={lods}, min_z={box.min.z:.2f}"
        )

    mesh_path = save(asset)
    rec = dict(
        path=mesh_path,
        mineral=m,
        material=mi.get_path_name(),
        nanite=nanite_on,
        slots=1,
        lods=lods,
        convex_col=convex,
        verts_lod0=sm.get_number_verts(asset, 0),
        source_tris=entry["tris"],
        size_cm=list((box.max - box.min).to_tuple()),
        min_z_cm=box.min.z,
        max_z_cm=box.max.z,
    )
    u.log("PRECIOUS_UE saved " + str(rec))
    records.append(rec)

receipt = dict(
    batch="PreciousVeinHarvest_20261220",
    minerals=list(MINERALS),
    master=master_path,
    instances=instances,
    textures=saved_textures,
    meshes=records,
)
report.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("PRECIOUS_UE ALL 61 PACKAGES SAVED")
