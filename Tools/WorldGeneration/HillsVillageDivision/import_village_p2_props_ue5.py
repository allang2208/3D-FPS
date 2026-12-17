"""Headless UE 5.8 Importer for P2 3A Outdoor Village Props (5 Meshes, Nanite, +1 2K BaledHay PBR Set).

Imports in-place (preserving 100% of Level/C++/Blueprint SoftObjectPath references):
  1. /Game/WorldGeneration/TemperateHills/VillageStable/Meshes/SM_Stable_HayCrib
  2. /Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayA
  3. /Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayB
  4. /Game/WorldGeneration/TemperateHills/VillageTradeSigns/SM_TradeWaypost
  5. /Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_PowderKegs_R3

Writes receipt to F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageOptP012/p2_import_receipt.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unreal as u

VDV2_TEX_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/TexturesAAA")
P2_FBX_DIR   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageOptP012/FBX")
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageOptP012/p2_import_receipt.json")

VDV2_TEX_DIR = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Textures"
VDV2_MAT_DIR = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials"

LIB = u.EditorAssetLibrary
ED = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def require(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def save(obj):
    if not LIB.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving UE asset: {obj.get_path_name()}")


def import_tex(src_png: Path, dest_dir: str, asset_name: str, srgb: bool, comp, max_size: int):
    if not src_png.exists():
        raise RuntimeError(f"Missing texture file: {src_png}")
    pkg = f"{dest_dir}/{asset_name}"
    if LIB.does_asset_exist(pkg):
        LIB.delete_asset(pkg)
    task = u.AssetImportTask()
    task.filename = str(src_png)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = u.load_asset(pkg)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed importing Texture2D: {pkg}")
    tex.modify()
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if comp == u.TextureCompressionSettings.TC_NORMALMAP:
        tex.set_editor_property("flip_green_channel", False)
    save(tex)
    print(f"[P2-TEX] {pkg} max={max_size} sRGB={srgb}", flush=True)
    return tex


def make_mi(dest_dir: str, name: str, parent, tex_bc, tex_n, tex_orm, scalars: dict, vectors: dict | None = None):
    pkg = f"{dest_dir}/{name}"
    if LIB.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
    else:
        mi = TOOLS.create_asset(name, dest_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.modify()
    ED.set_material_instance_parent(mi, parent)
    ED.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex_bc)
    ED.set_material_instance_texture_parameter_value(mi, "NormalTex", tex_n)
    ED.set_material_instance_texture_parameter_value(mi, "ORMTex", tex_orm)
    for k, v in scalars.items():
        ED.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, rgba in (vectors or {}).items():
        ED.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*rgba))
    ED.update_material_instance(mi)
    save(mi)
    print(f"[P2-MI] {pkg}", flush=True)
    return mi


def make_kbox(cx, cy, cz, sx, sy, sz):
    box = u.KBoxElem()
    box.set_editor_property("center", u.Vector(float(cx), float(cy), float(cz)))
    box.set_editor_property("rotation", u.Rotator(0.0, 0.0, 0.0))
    box.set_editor_property("x", float(sx))
    box.set_editor_property("y", float(sy))
    box.set_editor_property("z", float(sz))
    return box


def import_fresh_nanite_mesh(fbx_path: Path, dest_dir: str, asset_name: str):
    if not fbx_path.exists():
        raise RuntimeError(f"Missing FBX: {fbx_path}")
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.set_editor_property("reset_to_fbx_on_material_conflict", True)

    data = opts.static_mesh_import_data
    data.combine_meshes = True
    data.convert_scene = True
    data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.transform_vertex_to_absolute = True
    data.bake_pivot_in_vertex = False
    data.generate_lightmap_u_vs = False
    data.auto_generate_collision = False
    data.remove_degenerates = True
    data.build_nanite = True
    data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = False
    task.save = False
    task.options = opts
    task.factory = u.FbxFactory()
    TOOLS.import_asset_tasks([task])

    imported = task.get_objects()
    mesh = imported[0] if (imported and isinstance(imported[0], u.StaticMesh)) else u.load_asset(f"{dest_dir}/{asset_name}")
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh: {dest_dir}/{asset_name}")
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    mesh.set_editor_property("nanite_settings", ns)
    return mesh


def bind_slots(mesh: u.StaticMesh, slot_map: dict):
    bound = {}
    for idx, slot in enumerate(mesh.static_materials):
        sn = str(slot.get_editor_property("imported_material_slot_name"))
        if sn not in slot_map:
            sn = str(slot.material_slot_name)
        if sn not in slot_map:
            raise RuntimeError(f"Unmapped slot {sn!r} on {mesh.get_name()}")
        mesh.set_material(idx, slot_map[sn])
        bound[sn] = slot_map[sn].get_path_name()
    return bound


def apply_simple_boxes(mesh: u.StaticMesh, boxes: list, trace_flag):
    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    for k in ("convex_elems", "sphere_elems", "sphyl_elems"):
        agg.set_editor_property(k, [])
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", trace_flag)
    if boxes:
        cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
        u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
            cooked, mesh, u.GeometryScriptSetSimpleCollisionOptions()
        )


def ensure_mat_flags(mat_obj):
    cur = mat_obj
    while isinstance(cur, u.MaterialInstance):
        cur = cur.get_editor_property("parent")
    if isinstance(cur, u.Material):
        changed = False
        for flag in ("used_with_nanite", "used_with_instanced_static_meshes"):
            if not bool(cur.get_editor_property(flag)):
                cur.modify()
                cur.set_editor_property(flag, True)
                changed = True
        if changed:
            ED.recompile_material(cur)
            save(cur)
            print(f"[P2-MATFLAG] Patched Nanite/ISM on {cur.get_name()}", flush=True)


def main():
    master_aaa = require(f"{VDV2_MAT_DIR}/M_VDV2_AAA_Surface")
    mi_oak     = require(f"{VDV2_MAT_DIR}/MI_VDV2_HewnOakAAA")
    mi_dark    = require(f"{VDV2_MAT_DIR}/MI_VDV2_WetOakAAA")
    mi_iron    = require(f"{VDV2_MAT_DIR}/MI_VDV2_ForgedIronAAA")
    mi_lime    = require(f"{VDV2_MAT_DIR}/MI_VDV2_LimestoneAAA")
    mi_slate   = require(f"{VDV2_MAT_DIR}/MI_VDV2_RoofSlateAAA")
    mi_rope    = require(f"{VDV2_MAT_DIR}/MI_VDV2_RopeHempAAA")
    mat_brass  = require("/Game/WorldGeneration/TemperateHills/VillageGunshop/Materials/M_GunshopR3_AntiqueBrass")
    ensure_mat_flags(mat_brass)

    # Import 1 new 2K BaledHay PBR texture set + 2 MIs (SawnOak reuses existing HewnOak textures = +0 MB!)
    hay_bc  = import_tex(VDV2_TEX_SRC / "T_VDV2_BaledHayAAA_BC.png",  VDV2_TEX_DIR, "T_VDV2_BaledHayAAA_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   2048)
    hay_n   = import_tex(VDV2_TEX_SRC / "T_VDV2_BaledHayAAA_N.png",   VDV2_TEX_DIR, "T_VDV2_BaledHayAAA_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 2048)
    hay_orm = import_tex(VDV2_TEX_SRC / "T_VDV2_BaledHayAAA_ORM.png", VDV2_TEX_DIR, "T_VDV2_BaledHayAAA_ORM", False, u.TextureCompressionSettings.TC_MASKS,     1024)

    mi_hay = make_mi(
        VDV2_MAT_DIR, "MI_VDV2_BaledHayAAA", master_aaa, hay_bc, hay_n, hay_orm,
        scalars={"UVScale": 1.0, "RoughnessMin": 0.74, "RoughnessMax": 0.96, "MetallicScale": 0.0,
                 "WetDarken": 0.54, "WetRoughFloor": 0.30, "MudStrength": 0.14, "EdgeWearStrength": 0.10,
                 "WorldVarStrength": 0.08, "NormalStrength": 1.30},
        vectors={"BaseColorTint": (1.0, 1.0, 1.0, 1.0)},
    )

    oak_bc  = require(f"{VDV2_TEX_DIR}/T_VDV2_HewnOakAAA_BC")
    oak_n   = require(f"{VDV2_TEX_DIR}/T_VDV2_HewnOakAAA_N")
    oak_orm = require(f"{VDV2_TEX_DIR}/T_VDV2_HewnOakAAA_ORM")
    mi_sawn = make_mi(
        VDV2_MAT_DIR, "MI_VDV2_SawnOakAAA", master_aaa, oak_bc, oak_n, oak_orm,
        scalars={"UVScale": 1.15, "RoughnessMin": 0.58, "RoughnessMax": 0.88, "MetallicScale": 0.0,
                 "WetDarken": 0.56, "WetRoughFloor": 0.24, "MudStrength": 0.16, "EdgeWearStrength": 0.14,
                 "WorldVarStrength": 0.08, "NormalStrength": 1.15},
        vectors={"BaseColorTint": (1.12, 1.05, 0.92, 1.0)},
    )

    specs = [
        (
            "SM_Stable_HayCrib",
            "/Game/WorldGeneration/TemperateHills/VillageStable/Meshes",
            {"OakTimber": mi_oak, "SawnOak": mi_sawn, "DarkOak": mi_dark, "WroughtIron": mi_iron},
            [make_kbox(0.0, -10.2, 50.0, 134.0, 56.0, 104.0)],
            u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX,
        ),
        (
            "SM_MillHayA",
            "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes",
            {"BaledHay": mi_hay, "RopeHemp": mi_rope},
            [],
            u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE,
        ),
        (
            "SM_MillHayB",
            "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes",
            {"BaledHay": mi_hay, "RopeHemp": mi_rope},
            [],
            u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE,
        ),
        (
            "SM_TradeWaypost",
            "/Game/WorldGeneration/TemperateHills/VillageTradeSigns",
            {"OakTimber": mi_oak, "DarkOak": mi_dark, "Limestone": mi_lime, "WroughtIron": mi_iron, "RoofSlate": mi_slate},
            [make_kbox(0.0, 0.0, 146.0, 18.0, 18.0, 294.0), make_kbox(0.0, -24.0, 284.0, 18.0, 62.0, 18.0)],
            u.CollisionTraceFlag.CTF_USE_DEFAULT,
        ),
        (
            "SM_Gunshop_PowderKegs_R3",
            "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures",
            {"OakTimber": mi_oak, "DarkOak": mi_dark, "WroughtIron": mi_iron, "AntiqueBrass": mat_brass, "RopeHemp": mi_rope},
            [make_kbox(0.0, -2.0, 56.0, 100.0, 60.0, 114.0)],
            u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX,
        ),
    ]

    imported_recs = []
    for name, dest_dir, slot_map, boxes, cflag in specs:
        fbx = P2_FBX_DIR / f"{name}.fbx"
        mesh = import_fresh_nanite_mesh(fbx, dest_dir, name)
        bound = bind_slots(mesh, slot_map)
        apply_simple_boxes(mesh, boxes, cflag)
        LIB.set_metadata_tag(mesh, "VillageP2AAASha", hashlib.sha256(fbx.read_bytes()).hexdigest())
        save(mesh)

        bb = mesh.get_bounding_box()
        rec = {
            "name": name,
            "pkg": f"{dest_dir}/{name}",
            "nanite": bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled")),
            "min_cm": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
            "max_cm": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
            "slots": bound,
        }
        imported_recs.append(rec)
        print(f"[P2-IMPORT] {name} nanite={rec['nanite']} min={rec['min_cm']} max={rec['max_cm']}", flush=True)
        # Strict UE-space Y-handedness & height contract assertions!
        if name == "SM_Stable_HayCrib" and not (rec["min_cm"][1] < -35.0 and rec["max_cm"][1] < 22.0):
            raise RuntimeError(f"SM_Stable_HayCrib Y-handedness inverted! {rec}")
        if name == "SM_TradeWaypost" and not (rec["min_cm"][1] < -50.0 and rec["max_cm"][1] < 12.0):
            raise RuntimeError(f"SM_TradeWaypost Y-handedness inverted! {rec}")

    RECEIPT_PATH.write_text(json.dumps({"revision": "VillageOptP012-P2", "meshes": imported_recs}, indent=2), encoding="utf-8")
    print(f"P2_UE5_IMPORT_OK count={len(imported_recs)}", flush=True)


if __name__ == "__main__":
    main()
