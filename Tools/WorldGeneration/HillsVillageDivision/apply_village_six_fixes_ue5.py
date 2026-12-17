"""Headless UE 5.8 Installer for Village & GodSpace 6-Point Polish Pass:
  1. Re-imports 3A Nanite SM_PracticeTarget + 2K DirectX PBR Face/Rim textures into
     /Game/Props/PracticeTarget20261002/ (syncs BOTH Village Gunshop & 主神空间 AFPSPracticeTarget!).
  2. Re-imports 3A Nanite SM_CarpenterWashBarrel (solid 0.0mm resting carved oak/iron dipper +
     6mm double-sided folded linen cloth + recessed wash water) into
     /Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/.
  3. Audits ALL material slots across SM_Gunshop_AmmoCrateStack_R2 and ALL meshes spawned by
     VillageDivisionDressing.cpp, patching UsedWithInstancedStaticMeshes=True (+ UsedWithNanite
     where needed) to eliminate ALL WorldGridMaterial checkerboard ('马赛克') fallbacks.
  4. Fixes floating SM_MillHayB bales inside Tavern front feed troughs (Village_02_Tavern) and
     Stable stall feed cribs in /Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage.
  5. Optimizes T_VDV2_*AAA_ORM max_texture_size 2048->1024 to trim streaming pool footprint.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unreal as u

TARGET_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Props/PracticeTarget20261002")
TARGET_TEX = TARGET_SRC / "TexturesAAA"
TARGET_FBX = TARGET_SRC / "FBX/SM_PracticeTarget.fbx"

WASH_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/FBX/SM_CarpenterWashBarrel.fbx")
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageLayoutV2-R1/six_fixes_receipt.json")

TARGET_PKG_ROOT = "/Game/Props/PracticeTarget20261002"
TARGET_TEX_DIR  = f"{TARGET_PKG_ROOT}/Textures"
TARGET_MAT_DIR  = f"{TARGET_PKG_ROOT}/Materials"
WASH_PKG_DIR    = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1"
VDV2_MAT_DIR    = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials"
VDV2_TEX_DIR    = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Textures"
MAP_PKG         = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"

LIB = u.EditorAssetLibrary
ED = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()

VDV2_ALL_MESHES = [
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_WallLeanToShed",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_A",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_B",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_ChevalDeFrise",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TailorLaneArch",
    "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TimberYardShed",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagPile",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStack",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStackTall",
    "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel",
    "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_AmmoCrateStack_R2",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_ShippingCrate_R3",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_PowderKegs_R3",
    "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_WaitingBench_R2",
    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_FirewoodStack",
    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_ChoppingBlock",
    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_LogBench",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_TimberRack",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Wheel",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterLogStack",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillBarrow",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/TradeSign/SM_SmithWheelAndCases",
    "/Game/WorldGeneration/TemperateHills/VillageTradeSigns/SM_TradeWaypost",
    "/Game/Props/PracticeTarget20261002/SM_PracticeTarget",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/hanging_iron_lamp/SM_yf1jear_tier_2/StaticMeshes/SM_WHQ_hanging_iron_lamp",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelYardPathStone",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V0",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V1",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V2",
]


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
    print(f"[TEX] {pkg} max={max_size} sRGB={srgb}", flush=True)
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
    print(f"[MI] {pkg}", flush=True)
    return mi


def reimport_mesh_inplace(fbx_path: Path, dest_dir: str, asset_name: str, use_nanite: bool = True):
    """Replace StaticMesh IN-PLACE (keeps all SoftObjectPath & Level/BP references 100% intact!)."""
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
    data.build_nanite = use_nanite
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
    ns.set_editor_property("enabled", use_nanite)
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
    for idx, slot in enumerate(mesh.static_materials):
        if slot.material_interface is None:
            raise RuntimeError(f"Null material slot {idx} on {mesh.get_name()}")
    return bound


def make_kbox(cx, cy, cz, sx, sy, sz):
    box = u.KBoxElem()
    box.set_editor_property("center", u.Vector(float(cx), float(cy), float(cz)))
    box.set_editor_property("rotation", u.Rotator(0.0, 0.0, 0.0))
    box.set_editor_property("x", float(sx))
    box.set_editor_property("y", float(sy))
    box.set_editor_property("z", float(sz))
    return box


def upgrade_practice_target(master_aaa, mi_oak, mi_iron, mi_rope) -> dict:
    fbx_sha = hashlib.sha256(TARGET_FBX.read_bytes()).hexdigest()
    existing_sm = u.load_asset(f"{TARGET_PKG_ROOT}/SM_PracticeTarget") if LIB.does_asset_exist(f"{TARGET_PKG_ROOT}/SM_PracticeTarget") else None
    if isinstance(existing_sm, u.StaticMesh) and LIB.get_metadata_tag(existing_sm, "PracticeTargetAAASha") == fbx_sha:
        bb = existing_sm.get_bounding_box()
        rec = {
            "asset": existing_sm.get_path_name(),
            "nanite": bool(existing_sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
            "min_cm": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
            "max_cm": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
            "reused_up_to_date": True,
        }
        print(f"[TARGET-AAA] Up-to-date sha={fbx_sha[:10]} min={rec['min_cm']} max={rec['max_cm']} nanite={rec['nanite']}", flush=True)
        return rec

    for d in (TARGET_PKG_ROOT, TARGET_TEX_DIR, TARGET_MAT_DIR):
        LIB.make_directory(d)

    f_bc  = import_tex(TARGET_TEX / "T_PracticeTarget_Face_BC.png",  TARGET_TEX_DIR, "T_PracticeTarget_Face_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   2048)
    f_n   = import_tex(TARGET_TEX / "T_PracticeTarget_Face_N.png",   TARGET_TEX_DIR, "T_PracticeTarget_Face_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 2048)
    f_orm = import_tex(TARGET_TEX / "T_PracticeTarget_Face_ORM.png", TARGET_TEX_DIR, "T_PracticeTarget_Face_ORM", False, u.TextureCompressionSettings.TC_MASKS,     1024)

    r_bc  = import_tex(TARGET_TEX / "T_PracticeTarget_StrawRim_BC.png",  TARGET_TEX_DIR, "T_PracticeTarget_StrawRim_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   1024)
    r_n   = import_tex(TARGET_TEX / "T_PracticeTarget_StrawRim_N.png",   TARGET_TEX_DIR, "T_PracticeTarget_StrawRim_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 1024)
    r_orm = import_tex(TARGET_TEX / "T_PracticeTarget_StrawRim_ORM.png", TARGET_TEX_DIR, "T_PracticeTarget_StrawRim_ORM", False, u.TextureCompressionSettings.TC_MASKS,     512)

    mi_face = make_mi(
        TARGET_MAT_DIR, "MI_PracticeTarget_FaceAAA", master_aaa, f_bc, f_n, f_orm,
        scalars={"UVScale": 1.0, "RoughnessMin": 0.62, "RoughnessMax": 0.94, "MetallicScale": 0.0,
                 "WetDarken": 0.56, "WetRoughFloor": 0.28, "MudStrength": 0.0, "EdgeWearStrength": 0.14,
                 "WorldVarStrength": 0.04, "NormalStrength": 1.32},
        vectors={"BaseColorTint": (1.0, 1.0, 1.0, 1.0)},
    )
    mi_rim = make_mi(
        TARGET_MAT_DIR, "MI_PracticeTarget_StrawRimAAA", master_aaa, r_bc, r_n, r_orm,
        scalars={"UVScale": 1.0, "RoughnessMin": 0.72, "RoughnessMax": 0.96, "MetallicScale": 0.0,
                 "WetDarken": 0.54, "WetRoughFloor": 0.30, "MudStrength": 0.0, "EdgeWearStrength": 0.12,
                 "WorldVarStrength": 0.06, "NormalStrength": 1.25},
        vectors={"BaseColorTint": (1.0, 1.0, 1.0, 1.0)},
    )

    mesh = reimport_mesh_inplace(TARGET_FBX, TARGET_PKG_ROOT, "SM_PracticeTarget", use_nanite=True)
    bound = bind_slots(mesh, {
        "TargetFace": mi_face,
        "StrawRim": mi_rim,
        "OakTimber": mi_oak,
        "WroughtIron": mi_iron,
        "RopeHemp": mi_rope,
    })

    # Keep CTF_USE_COMPLEX_AS_SIMPLE so AFPSPracticeTarget bullseye/ring hits are 100% triangle-exact!
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    LIB.set_metadata_tag(mesh, "PracticeTargetAAASha", hashlib.sha256(TARGET_FBX.read_bytes()).hexdigest())
    save(mesh)

    bb = mesh.get_bounding_box()
    rec = {
        "asset": mesh.get_path_name(),
        "nanite": bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "min_cm": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
        "max_cm": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
        "slots": bound,
    }
    print(f"[TARGET-AAA] min={rec['min_cm']} max={rec['max_cm']} nanite={rec['nanite']}", flush=True)
    # Safety assert against AFPSPracticeTarget::IsBullseyeLocation (BullseyeMinX=7.0, SignHeight=235)
    if rec["max_cm"][0] < 7.5 or rec["max_cm"][2] > 210.0:
        raise RuntimeError(f"SM_PracticeTarget bounds violated AFPSPracticeTarget contract: {rec}")
    return rec


def upgrade_wash_barrel(master_aaa, mi_oak, mi_iron) -> dict:
    fbx_sha = hashlib.sha256(WASH_FBX.read_bytes()).hexdigest()
    existing_sm = u.load_asset(f"{WASH_PKG_DIR}/SM_CarpenterWashBarrel") if LIB.does_asset_exist(f"{WASH_PKG_DIR}/SM_CarpenterWashBarrel") else None
    if isinstance(existing_sm, u.StaticMesh) and LIB.get_metadata_tag(existing_sm, "WashBarrelAAASha") == fbx_sha:
        bb = existing_sm.get_bounding_box()
        rec = {
            "asset": existing_sm.get_path_name(),
            "nanite": bool(existing_sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
            "min_cm": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
            "max_cm": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
            "reused_up_to_date": True,
        }
        print(f"[WASHBARREL-AAA] Up-to-date sha={fbx_sha[:10]} min={rec['min_cm']} max={rec['max_cm']} nanite={rec['nanite']}", flush=True)
        return rec

    # Reuse existing 2K textures (+0 MB VRAM!) for WetOak & WashLinen MIs
    oak_bc  = require(f"{VDV2_TEX_DIR}/T_VDV2_HewnOakAAA_BC")
    oak_n   = require(f"{VDV2_TEX_DIR}/T_VDV2_HewnOakAAA_N")
    oak_orm = require(f"{VDV2_TEX_DIR}/T_VDV2_HewnOakAAA_ORM")
    cnv_bc  = require(f"{VDV2_TEX_DIR}/T_VDV2_CanvasAAA_BC")
    cnv_n   = require(f"{VDV2_TEX_DIR}/T_VDV2_CanvasAAA_N")
    cnv_orm = require(f"{VDV2_TEX_DIR}/T_VDV2_CanvasAAA_ORM")

    mi_wet_oak = make_mi(
        VDV2_MAT_DIR, "MI_VDV2_WetOakAAA", master_aaa, oak_bc, oak_n, oak_orm,
        scalars={"UVScale": 1.0, "RoughnessMin": 0.22, "RoughnessMax": 0.44, "MetallicScale": 0.0,
                 "WetDarken": 0.72, "WetRoughFloor": 0.16, "MudStrength": 0.0, "EdgeWearStrength": 0.06,
                 "WorldVarStrength": 0.05, "NormalStrength": 1.15},
        vectors={"BaseColorTint": (0.38, 0.34, 0.30, 1.0)},
    )
    mi_wash_linen = make_mi(
        VDV2_MAT_DIR, "MI_VDV2_WashLinenAAA", master_aaa, cnv_bc, cnv_n, cnv_orm,
        scalars={"UVScale": 2.6, "RoughnessMin": 0.72, "RoughnessMax": 0.94, "MetallicScale": 0.0,
                 "WetDarken": 0.50, "WetRoughFloor": 0.26, "MudStrength": 0.0, "EdgeWearStrength": 0.12,
                 "WorldVarStrength": 0.05, "NormalStrength": 1.25},
        vectors={"BaseColorTint": (1.28, 1.22, 1.10, 1.0)},
    )
    mi_water = make_mi(
        VDV2_MAT_DIR, "MI_VDV2_BarrelWaterAAA", master_aaa, cnv_bc, cnv_n, cnv_orm,
        scalars={"UVScale": 1.8, "RoughnessMin": 0.06, "RoughnessMax": 0.14, "MetallicScale": 0.0,
                 "WetDarken": 0.85, "WetRoughFloor": 0.06, "MudStrength": 0.0, "EdgeWearStrength": 0.0,
                 "WorldVarStrength": 0.02, "NormalStrength": 0.18},
        vectors={"BaseColorTint": (0.14, 0.22, 0.20, 1.0)},
    )

    mesh = reimport_mesh_inplace(WASH_FBX, WASH_PKG_DIR, "SM_CarpenterWashBarrel", use_nanite=True)
    bound = bind_slots(mesh, {
        "OakTimber": mi_oak,
        "WetOak": mi_wet_oak,
        "WaterSurface": mi_water,
        "WroughtIron": mi_iron,
        "WashLinen": mi_wash_linen,
    })

    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    for k in ("convex_elems", "sphere_elems", "sphyl_elems"):
        agg.set_editor_property(k, [])
    agg.set_editor_property("box_elems", [make_kbox(0.0, 0.0, 36.0, 62.0, 62.0, 72.0)])
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
    u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
        cooked, mesh, u.GeometryScriptSetSimpleCollisionOptions()
    )
    LIB.set_metadata_tag(mesh, "WashBarrelAAASha", hashlib.sha256(WASH_FBX.read_bytes()).hexdigest())
    save(mesh)

    bb = mesh.get_bounding_box()
    rec = {
        "asset": mesh.get_path_name(),
        "nanite": bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "min_cm": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
        "max_cm": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
        "slots": bound,
    }
    print(f"[WASHBARREL-AAA] min={rec['min_cm']} max={rec['max_cm']} nanite={rec['nanite']}", flush=True)
    return rec


def audit_and_fix_all_ism_materials() -> list[dict]:
    """Ensure EVERY material slot on EVERY VillageDivisionDressing ISM mesh has UsedWithInstancedStaticMeshes=True!"""
    masters: dict[str, tuple[u.Material, bool]] = {}
    for mpath in VDV2_ALL_MESHES:
        if not LIB.does_asset_exist(mpath):
            continue
        sm = u.load_asset(mpath)
        if not isinstance(sm, u.StaticMesh):
            continue
        sm_nanite = bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
        for slot in sm.static_materials:
            mi = slot.material_interface
            if mi is None:
                continue
            cur = mi
            while isinstance(cur, u.MaterialInstance):
                cur = cur.get_editor_property("parent")
            if isinstance(cur, u.Material):
                key = cur.get_path_name().split(".")[0]
                prev_m, prev_n = masters.get(key, (cur, False))
                masters[key] = (cur, prev_n or sm_nanite)

    # Also explicitly add all GunWorkbench ammo materials so nothing in Gunshop crates EVER falls back to checkerboard!
    for extra in (
        "/Game/Building/GunWorkbenchApproved20261006/Materials/M_GWDesign_Ammo_556_Paper",
        "/Game/Building/GunWorkbenchApproved20261006/Materials/M_GWDesign_Ammo_762_Paper",
        "/Game/Building/GunWorkbenchApproved20261006/Materials/M_GWDesign_Ammo_9_Paper",
        "/Game/Building/GunWorkbenchApproved20261006/Materials/M_GWDesign_AmmoMetal",
        "/Game/WorldGeneration/TemperateHills/VillageGunshop/Materials/M_GunshopR3_CratePine",
        "/Game/WorldGeneration/TemperateHills/VillageGunshop/Materials/M_GunshopR3_BluedSteel",
        "/Game/WorldGeneration/TemperateHills/VillageGunshop/Materials/M_GunshopR3_AntiqueBrass",
        "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableWeatheredRope",
    ):
        if LIB.does_asset_exist(extra):
            cur = u.load_asset(extra)
            while isinstance(cur, u.MaterialInstance):
                cur = cur.get_editor_property("parent")
            if isinstance(cur, u.Material):
                key = cur.get_path_name().split(".")[0]
                prev_m, prev_n = masters.get(key, (cur, False))
                masters[key] = (cur, prev_n)

    patched = []
    for key, (mat, need_nanite) in sorted(masters.items()):
        changes = []
        if not bool(mat.get_editor_property("used_with_instanced_static_meshes")):
            mat.modify()
            mat.set_editor_property("used_with_instanced_static_meshes", True)
            changes.append("used_with_instanced_static_meshes")
        if need_nanite and not bool(mat.get_editor_property("used_with_nanite")):
            mat.modify()
            mat.set_editor_property("used_with_nanite", True)
            changes.append("used_with_nanite")
        if changes:
            ED.recompile_material(mat)
            if hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
                u.ForestVillageRegion.flush_all_shader_compilation()
            st = ED.get_statistics(mat)
            ps = int(st.get_editor_property("num_pixel_shader_instructions"))
            samplers = int(st.get_editor_property("num_pixel_texture_samples"))
            if ps <= 0:
                raise RuntimeError(f"Material failed compile after ISM/Nanite flag patch: {key} (ps={ps}, samplers={samplers})")
            save(mat)
            rec = {"master": key, "patched_flags": changes, "ps": ps, "samplers": samplers}
            patched.append(rec)
            print(f"[ISM-MAT-FIX] {key.split('/')[-1]} flags={changes} ps={ps} samplers={samplers}", flush=True)
    return patched


def fix_tavern_and_stable_hay_troughs() -> dict:
    """Drop floating SM_MillHayB bales cleanly onto the boarded trough floor in L_AbandonedVillage.umap!"""
    world = u.EditorLoadingAndSavingUtils.load_map(MAP_PKG)
    if not world:
        raise RuntimeError(f"Failed loading {MAP_PKG}")
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(actors_sub.get_all_level_actors())

    tavern_fixed = 0
    stable_fixed = 0

    # 1) Tavern West Hitching Rail (Village_02_Tavern, authored by stone_court.py lines 51-53)
    tavern = next((a for a in all_actors if "VillageTavern.Site" in map(str, a.tags)), None)
    if tavern:
        hay_b_mesh = require("/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayB")
        bb = hay_b_mesh.get_bounding_box()
        mid = (bb.max + bb.min) * 0.5
        ext = bb.max - bb.min
        # Exact seated transforms matching stone_court.py HayCrib floor (z_floor = 31.37cm, trough center y = -778cm!)
        stations = [-557.0, -350.0, -143.0]
        new_poses = []
        for i, sx_pos in enumerate(stations):
            f = u.Transform(
                location=u.Vector(sx_pos, -778.0, 30.8),
                rotation=u.Rotator(0.0, 0.0, float(3 - i * 2)),
                scale=u.Vector(104.0 / ext.x, 28.0 / ext.y, 30.0 / ext.z),
            )
            new_poses.append(u.MathLibrary.compose_transforms(u.Transform(location=u.Vector(-mid.x, -mid.y, -bb.min.z)), f))

        for comp in tavern.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = comp.static_mesh
            if not sm or sm.get_name() != "SM_MillHayB":
                continue
            tags = list(map(str, comp.component_tags))
            if "VillageTavern.Repaired" not in tags:
                continue
            if comp.get_instance_count() == 3:
                tavern.modify()
                comp.modify()
                comp.clear_instances()
                comp.add_instances(new_poses, False, False, False)
                tavern_fixed += 3
                print(f"[HAY-FIX] Village_02_Tavern {comp.get_name()} reseated 3 SM_MillHayB to y=-778, z=30.8 (floor=31.4cm)!", flush=True)

    # 2) Stable Interior Stall HayCribs (install_stable.py line 115: z=52 -> z=40.5 on 41.0cm full-scale crib floor!)
    for act in all_actors:
        lbl = act.get_actor_label()
        if not lbl.startswith("Village_Stable_"):
            continue
        for comp in act.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = comp.static_mesh
            if not sm or sm.get_name() not in ("SM_MillHayA", "SM_MillHayB"):
                continue
            n = comp.get_instance_count()
            updated = False
            for idx in range(n):
                tf = comp.get_instance_transform(idx, True)
                p = tf.translation
                # Stall HayCribs sit at y ~= 3819, z_raw_bottom ~= 52 (within 48..58 cm above ground Z~0)
                if 3200.0 <= p.x <= 5100.0 and 3780.0 <= p.y <= 3860.0 and 48.0 <= p.z <= 58.0:
                    if not updated:
                        act.modify()
                        comp.modify()
                        updated = True
                    new_tf = u.Transform(
                        location=u.Vector(p.x, p.y, p.z - 11.5),
                        rotation=tf.rotation.rotator(),
                        scale=tf.scale3d,
                    )
                    comp.update_instance_transform(idx, new_tf, True, True, True)
                    stable_fixed += 1
            if updated:
                print(f"[HAY-FIX] {lbl} {comp.get_name()} dropped stall crib hay by -11.5cm to flush crib floor!", flush=True)

    if tavern_fixed == 0:
        raise RuntimeError("Did not find Village_02_Tavern 3-instance SM_MillHayB component to fix!")
    if not u.EditorLoadingAndSavingUtils.save_map(world, MAP_PKG):
        raise RuntimeError(f"Failed saving {MAP_PKG}")
    return {"tavern_hay_fixed": tavern_fixed, "stable_hay_fixed": stable_fixed}


def trim_vdv2_orm_vram() -> list[str]:
    """Lower VDV2 ORM max_texture_size 2048->1024 (keeps BC & N at crisp 2048 while saving ~40 MiB streaming VRAM!)."""
    trimmed = []
    for fam in ("T_VDV2_CanvasAAA", "T_VDV2_BannerLinenAAA", "T_VDV2_HewnOakAAA",
                "T_VDV2_ForgedIronAAA", "T_VDV2_LimestoneAAA", "T_VDV2_RoofSlateAAA"):
        pkg = f"{VDV2_TEX_DIR}/{fam}_ORM"
        if LIB.does_asset_exist(pkg):
            tex = u.load_asset(pkg)
            if isinstance(tex, u.Texture2D) and int(tex.get_editor_property("max_texture_size")) > 1024:
                tex.modify()
                tex.set_editor_property("max_texture_size", 1024)
                save(tex)
                trimmed.append(pkg)
                print(f"[ORM-VRAM-TRIM] {fam}_ORM max_texture_size -> 1024", flush=True)
    return trimmed


def main():
    master_aaa = require(f"{VDV2_MAT_DIR}/M_VDV2_AAA_Surface")
    mi_oak     = require(f"{VDV2_MAT_DIR}/MI_VDV2_HewnOakAAA")
    mi_iron    = require(f"{VDV2_MAT_DIR}/MI_VDV2_ForgedIronAAA")
    mi_rope    = require(f"{VDV2_MAT_DIR}/MI_VDV2_RopeHempAAA")

    target_rec = upgrade_practice_target(master_aaa, mi_oak, mi_iron, mi_rope)
    barrel_rec = upgrade_wash_barrel(master_aaa, mi_oak, mi_iron)
    ism_fixes  = audit_and_fix_all_ism_materials()
    hay_fixes  = fix_tavern_and_stable_hay_troughs()
    orm_trim   = trim_vdv2_orm_vram()

    if hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "revision": "VillageSixFixes-R1",
        "practice_target_aaa": target_rec,
        "wash_barrel_aaa": barrel_rec,
        "ism_materials_patched": ism_fixes,
        "hay_troughs_fixed": hay_fixes,
        "orm_vram_trimmed": orm_trim,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"SIX_FIXES_UE5_OK ism_patched={len(ism_fixes)} tavern_hay={hay_fixes['tavern_hay_fixed']} stable_hay={hay_fixes['stable_hay_fixed']}", flush=True)


if __name__ == "__main__":
    main()
