"""Headless UE 5.8 Importer for PlatinumVeinHarvest_20261220 inside an isolated Host project.
Authors:
  - /Game/WorldGeneration/TemperateHills/OreRocks/Textures/T_HillsPlatinumVeinMV_<Key>_{BC,N,ORM} (12 maps)
  - /Game/WorldGeneration/TemperateHills/OreRocks/MI_OreHost_Platinum_<Key> (4 MIs parented to existing M_HillsPreciousOreMV)
  - /Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{0..3}A_Platinum (4 meshes: Nanite ON, 1 slot, 4 LODs, multi-hull UCX, -45cm root)
  - /Game/Items/Smelting/Ore/MI_platinum_ore (1 pickup MI parented to existing M_Ore_Tinted)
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
ORE_PICKUP_OUT = "/Game/Items/Smelting/Ore"
A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
K = u.TextureCompressionSettings


def save(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_name())
    return asset.get_path_name()


def get_or_create(dest, name, cls, factory):
    pkg = f"{dest}/{name}"
    return u.load_asset(pkg) if E.does_asset_exist(pkg) else A.create_asset(name, dest, cls, factory)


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
EXPECTED = {
    "SM_LS_Rock_00A_Platinum": "A_RidgeLode",
    "SM_LS_Rock_01A_Platinum": "B_BandedSlab",
    "SM_LS_Rock_02A_Platinum": "C_SpireVein",
    "SM_LS_Rock_03A_Platinum": "D_ShearBlock",
}
if {e["name"]: e["variant"] for e in entries} != EXPECTED:
    raise ValueError("PlatinumVeinHarvest batch must cover exactly SM_LS_Rock_0{0..3}A_Platinum -> A..D")

master = u.load_asset(f"{OUT}/M_HillsPreciousOreMV")
if not master:
    raise RuntimeError("Missing staged parent master M_HillsPreciousOreMV")

ore_tinted = u.load_asset("/Game/Items/Smelting/M_Ore_Tinted")
if not ore_tinted:
    raise RuntimeError("Missing staged parent material /Game/Items/Smelting/M_Ore_Tinted")

# 1) Import 12 2K PBR textures
saved_textures = []
tex_by_key = {}
for entry in entries:
    key = entry["variant"]
    tmap = {}
    for tag, codec in (("BC", K.TC_DEFAULT), ("N", K.TC_NORMALMAP), ("ORM", K.TC_MASKS)):
        tex = import_file(root / "Textures" / f"T_HillsPlatinumVeinMV_{key}_{tag}.png", TEX_OUT, False)
        tex.set_editor_property("compression_settings", codec)
        tex.set_editor_property("srgb", tag == "BC")
        tex.set_editor_property("never_stream", False)
        tex.set_editor_property("flip_green_channel", False)
        saved_textures.append(save(tex))
        tmap[tag] = tex
    tex_by_key[key] = tmap

# 2) Create 4 MI_OreHost_Platinum_<Key> & import 4 Nanite+4LOD SM_LS_Rock_0{0..3}A_Platinum
instances = {}
records = []
for entry in entries:
    name = entry["name"]
    key = entry["variant"]
    tmap = tex_by_key[key]

    mi = get_or_create(OUT, f"MI_OreHost_Platinum_{key}", u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi, master)
    for param, tag in (("OreVein_BC", "BC"), ("OreVein_ORM", "ORM"), ("OreVein_N", "N")):
        L.set_material_instance_texture_parameter_value(mi, param, tmap[tag])
    L.update_material_instance(mi)
    for param, tag in (("OreVein_BC", "BC"), ("OreVein_ORM", "ORM"), ("OreVein_N", "N")):
        mapped = L.get_material_instance_texture_parameter_value(mi, param)
        if not mapped or mapped.get_path_name() != tmap[tag].get_path_name():
            raise RuntimeError(f"Platinum/{key} failed binding texture param {param}")
    instances[key] = save(mi)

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
        mineral="Platinum",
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
    u.log("PLATINUM_UE saved " + str(rec))
    records.append(rec)

# 3) Create /Game/Items/Smelting/Ore/MI_platinum_ore pickup material (cold steel-blue platinum ore chunk!)
mi_pickup = get_or_create(ORE_PICKUP_OUT, "MI_platinum_ore", u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
L.set_material_instance_parent(mi_pickup, ore_tinted)
L.set_material_instance_vector_parameter_value(mi_pickup, "Tint", u.LinearColor(0.36, 0.72, 1.00, 1.0))
L.set_material_instance_scalar_parameter_value(mi_pickup, "Metallic", 0.78)
L.set_material_instance_scalar_parameter_value(mi_pickup, "Roughness", 0.24)
L.update_material_instance(mi_pickup)
pickup_mi_path = save(mi_pickup)
u.log("PLATINUM_UE saved pickup MI " + pickup_mi_path)

receipt = dict(
    batch="PlatinumVeinHarvest_20261220",
    mineral="Platinum",
    master=master.get_path_name(),
    instances=instances,
    textures=saved_textures,
    meshes=records,
    pickup_material=pickup_mi_path,
)
report.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("PLATINUM_UE ALL 21 PACKAGES SAVED")
