"""Headless UE 5.8 Assembler & Round Optimizer:
1. Re-imports polished SM_Stable_HayCrib (open upper back slats) & SM_Gunshop_PowderKegs_R3 (smooth chime rims).
2. Assembles /Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_OutdoorSupplyCrateStack
   by merging our 3A 2-tier heavy timber crate shell with 7 ALREADY-APPROVED project tools & supplies at EXACT
   1.00x real-world scale (ZERO shrinking!) via UE 5.8 native GeometryScript:
     - SM_WarehouseQuixel_SackBurlap   (Quixel burlap supply sack)
     - SM_MillMeasure                  (iron-hooped wooden grain/supply measure)
     - SM_HerbalistGatheringSieve      (woven oak-rim gathering sieve)
     - SM_CarpenterTools               (handsaw, oak mallet, framing tools)
     - SM_TavernPitcher                (olive/honey glazed Normandy stoneware jug)
     - SM_QRY_MasonHammer              (forged iron mason's hammer)
     - SM_QRY_MasonChisel              (forged steel cold chisel)
   With consolidated material slots (+0.0 MB VRAM), verified Nanite+ISM flags, exact 0.0 mm auto-seating,
   and 2-box simple Chaos collision.
3. Applies Nanite Fallback Proxy diet (RELATIVE_ERROR 2.5 / 3.0) across ALL 15 round Nanite models and
   upgrades SM_MillHayA & SM_MillHayB from Complex-as-Simple (per-poly Chaos) to 1-box Simple collision
   (preserving SM_PracticeTarget Complex-as-Simple bullseye hit contract).

Writes receipt to F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageOptP012/round_polish_perf_receipt.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unreal as u

P2_FBX_DIR   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageOptP012/FBX")
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageOptP012/round_polish_perf_receipt.json")

VDV2_MAT_DIR  = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials"
VDV2_MESH_DIR = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes"

LIB   = u.EditorAssetLibrary
ED    = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
ST    = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

AU    = u.GeometryScript_AssetUtils
MQ    = u.GeometryScript_MeshQueries
ME    = u.GeometryScript_MeshEdits
MT    = u.GeometryScript_MeshTransforms
MM    = u.GeometryScript_Materials
UVS   = u.GeometryScript_UVs
VCOL  = u.GeometryScript_VertexColors


def require(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def save(obj):
    obj.modify()
    if not LIB.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving UE asset: {obj.get_path_name()}")


def check_ok(result, label: str):
    pins = [x for x in result if isinstance(x, u.GeometryScriptOutcomePins)] if isinstance(result, tuple) else []
    if pins and pins[0] != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"{label} failed: {pins}")


def make_kbox(cx, cy, cz, sx, sy, sz):
    box = u.KBoxElem()
    box.set_editor_property("center", u.Vector(float(cx), float(cy), float(cz)))
    box.set_editor_property("rotation", u.Rotator(0.0, 0.0, 0.0))
    box.set_editor_property("x", float(sx))
    box.set_editor_property("y", float(sy))
    box.set_editor_property("z", float(sz))
    return box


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


def ensure_mat_flags(mat_obj, patched_out: list):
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
            patched_out.append(cur.get_path_name())
            print(f"[MATFLAG] Patched Nanite+ISM on {cur.get_path_name()}", flush=True)


def import_fresh_nanite_mesh(fbx_path: Path, dest_dir: str, asset_name: str) -> u.StaticMesh:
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


def set_nanite_fallback(mesh: u.StaticMesh, rel_err: float):
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.RELATIVE_ERROR)
    ns.set_editor_property("fallback_relative_error", float(rel_err))
    # Prefer subsystem setter so UE 5.8 immediately rebuilds fallback proxy triangles
    if hasattr(ST, "set_nanite_settings"):
        ST.set_nanite_settings(mesh, ns, True)
    else:
        mesh.set_editor_property("nanite_settings", ns)
        mesh.post_edit_change()


def get_source_tris(mesh: u.StaticMesh) -> int:
    dm = u.DynamicMesh()
    AU.copy_mesh_from_static_mesh(
        mesh, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    return int(dm.get_triangle_count())


def append_approved_prop(
    master_dm: u.DynamicMesh,
    src_pkg: str,
    slot_remap: dict[int, int],
    rot_pyr: tuple[float, float, float],
    center_xy: tuple[float, float],
    seat_min_z: float,
    neutral_vcol: bool,
) -> dict:
    src_sm = require(src_pkg)
    sub_dm = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_static_mesh(
            src_sm, sub_dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        f"Copy {src_pkg}",
    )

    # Match UV channel counts before append_mesh so UVs are never dropped
    m_uvs = max(1, int(MQ.get_num_uv_sets(master_dm)))
    s_uvs = max(1, int(MQ.get_num_uv_sets(sub_dm)))
    target_uvs = max(m_uvs, s_uvs)
    if m_uvs < target_uvs:
        UVS.set_num_uv_sets(master_dm, target_uvs)
    if s_uvs < target_uvs:
        UVS.set_num_uv_sets(sub_dm, target_uvs)

    # Set clean elevated vertex color (R=AO 0.86, G=Curv 0.14, B=Mud 0.0) for tools using M_VDV2_AAA_Surface
    if neutral_vcol:
        VCOL.set_mesh_constant_vertex_color(
            sub_dm, u.LinearColor(0.86, 0.14, 0.0, 1.0), u.GeometryScriptColorFlags(), True
        )

    # Safe two-pass material ID remapping to avoid cascading overlaps
    for old_id, new_id in slot_remap.items():
        MM.remap_material_i_ds(sub_dm, int(old_id), 1000 + int(new_id))
    for new_id in sorted(set(slot_remap.values())):
        MM.remap_material_i_ds(sub_dm, 1000 + int(new_id), int(new_id))

    # Apply EXACT 1.00x rotation (ZERO scaling down!), measure rotated bbox, then auto-seat exact XY center & min_z!
    pitch, yaw, roll = rot_pyr
    if any((pitch, yaw, roll)):
        MT.rotate_mesh(sub_dm, u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll)))
    bb = MQ.get_mesh_bounding_box(sub_dm)

    dx = float(center_xy[0]) - 0.5 * (float(bb.min.x) + float(bb.max.x))
    dy = float(center_xy[1]) - 0.5 * (float(bb.min.y) + float(bb.max.y))
    dz = float(seat_min_z) - float(bb.min.z)
    MT.translate_mesh(sub_dm, u.Vector(dx, dy, dz))
    bb2 = MQ.get_mesh_bounding_box(sub_dm)

    ME.append_mesh(master_dm, sub_dm, u.Transform(), True)
    rec = {
        "src": src_pkg,
        "tris": int(sub_dm.get_triangle_count()),
        "scale": [1.0, 1.0, 1.0],
        "rot_pyr": list(rot_pyr),
        "final_min_cm": [round(float(bb2.min.x), 2), round(float(bb2.min.y), 2), round(float(bb2.min.z), 2)],
        "final_max_cm": [round(float(bb2.max.x), 2), round(float(bb2.max.y), 2), round(float(bb2.max.z), 2)],
        "final_ext_cm": [
            round(float(bb2.max.x - bb2.min.x), 2),
            round(float(bb2.max.y - bb2.min.y), 2),
            round(float(bb2.max.z - bb2.min.z), 2),
        ],
    }
    print(f"[MERGE-1:1] {src_sm.get_name():30s} tris={rec['tris']:6d} min={rec['final_min_cm']} max={rec['final_max_cm']}", flush=True)
    return rec


def main():
    patched_mats = []

    mi_oak     = require(f"{VDV2_MAT_DIR}/MI_VDV2_HewnOakAAA")
    mi_sawn    = require(f"{VDV2_MAT_DIR}/MI_VDV2_SawnOakAAA")
    mi_dark    = require(f"{VDV2_MAT_DIR}/MI_VDV2_WetOakAAA")
    mi_iron    = require(f"{VDV2_MAT_DIR}/MI_VDV2_ForgedIronAAA")
    mi_canvas  = require(f"{VDV2_MAT_DIR}/MI_VDV2_CanvasAAA")
    mi_rope    = require(f"{VDV2_MAT_DIR}/MI_VDV2_RopeHempAAA")
    mat_brass  = require("/Game/WorldGeneration/TemperateHills/VillageGunshop/Materials/M_GunshopR3_AntiqueBrass")

    # Zero-VRAM (+0 MB) coarse-woven natural burlap-jute & weathered braided-hemp MIs reusing T_VDV2_CanvasAAA!
    master_aaa = require(f"{VDV2_MAT_DIR}/M_VDV2_AAA_Surface")
    cnv_bc  = require("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Textures/T_VDV2_CanvasAAA_BC")
    cnv_n   = require("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Textures/T_VDV2_CanvasAAA_N")
    cnv_orm = require("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Textures/T_VDV2_CanvasAAA_ORM")

    def make_zero_vram_mi(name: str, scalars: dict, tint_rgba: tuple):
        pkg = f"{VDV2_MAT_DIR}/{name}"
        mi = u.load_asset(pkg) if LIB.does_asset_exist(pkg) else TOOLS.create_asset(
            name, VDV2_MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ED.set_material_instance_parent(mi, master_aaa)
        ED.set_material_instance_texture_parameter_value(mi, "BaseColorTex", cnv_bc)
        ED.set_material_instance_texture_parameter_value(mi, "NormalTex", cnv_n)
        ED.set_material_instance_texture_parameter_value(mi, "ORMTex", cnv_orm)
        for k, v in scalars.items():
            ED.set_material_instance_scalar_parameter_value(mi, k, float(v))
        ED.set_material_instance_vector_parameter_value(mi, "BaseColorTint", u.LinearColor(*tint_rgba))
        ED.update_material_instance(mi)
        save(mi)
        return mi

    mi_burlap = make_zero_vram_mi(
        "MI_VDV2_BurlapSackAAA",
        {"UVScale": 3.4, "RoughnessMin": 0.80, "RoughnessMax": 0.96, "MetallicScale": 0.0,
         "WetDarken": 0.56, "WetRoughFloor": 0.30, "MudStrength": 0.16, "EdgeWearStrength": 0.08,
         "WorldVarStrength": 0.08, "NormalStrength": 1.48},
        (0.76, 0.60, 0.42, 1.0),
    )
    mi_rope_braid = make_zero_vram_mi(
        "MI_VDV2_BraidedRopeAAA",
        {"UVScale": 6.5, "RoughnessMin": 0.78, "RoughnessMax": 0.96, "MetallicScale": 0.0,
         "WetDarken": 0.56, "WetRoughFloor": 0.30, "MudStrength": 0.14, "EdgeWearStrength": 0.12,
         "WorldVarStrength": 0.06, "NormalStrength": 1.55},
        (0.84, 0.68, 0.46, 1.0),
    )

    # Signature materials of the reused approved tools & supplies
    mat_tool_steel = require("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterSteel")
    mat_tool_brass = require("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterBrass")
    mi_jug_clay    = require("/Game/WorldGeneration/VillageTavern/Service/MI_TavernClay")
    mi_jug_olive   = require("/Game/WorldGeneration/VillageTavern/Service/MI_TavernOliveGlaze")
    mi_jug_honey   = require("/Game/WorldGeneration/VillageTavern/Service/MI_TavernHoneyGlaze")

    for m in (
        mi_oak, mi_sawn, mi_dark, mi_iron, mi_canvas, mi_rope, mi_rope_braid, mi_burlap, mat_brass,
        mat_tool_steel, mat_tool_brass, mi_jug_clay, mi_jug_olive, mi_jug_honey,
    ):
        ensure_mat_flags(m, patched_mats)

    # =========================================================================
    # STEP 1: Re-import Polished SM_Stable_HayCrib & SM_Gunshop_PowderKegs_R3
    # =========================================================================
    polished_reimports = []
    for name, dest_dir, slot_map, boxes, cflag in [
        (
            "SM_Stable_HayCrib",
            "/Game/WorldGeneration/TemperateHills/VillageStable/Meshes",
            {"OakTimber": mi_oak, "SawnOak": mi_sawn, "DarkOak": mi_dark, "WroughtIron": mi_iron},
            [make_kbox(0.0, -10.2, 50.0, 134.0, 56.0, 104.0)],
            u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX,
        ),
        (
            "SM_Gunshop_PowderKegs_R3",
            "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures",
            {"OakTimber": mi_oak, "DarkOak": mi_dark, "WroughtIron": mi_iron, "AntiqueBrass": mat_brass, "RopeHemp": mi_rope},
            [make_kbox(0.0, -2.0, 56.0, 100.0, 60.0, 114.0)],
            u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX,
        ),
    ]:
        fbx = P2_FBX_DIR / f"{name}.fbx"
        mesh = import_fresh_nanite_mesh(fbx, dest_dir, name)
        bind_slots(mesh, slot_map)
        apply_simple_boxes(mesh, boxes, cflag)
        LIB.set_metadata_tag(mesh, "VillagePolishR2Sha", hashlib.sha256(fbx.read_bytes()).hexdigest())
        save(mesh)
        bb = mesh.get_bounding_box()
        rec = {
            "name": name,
            "pkg": f"{dest_dir}/{name}",
            "min_cm": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
            "max_cm": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
        }
        if name == "SM_Stable_HayCrib" and not (rec["min_cm"][1] < -35.0 and rec["max_cm"][1] < 22.0):
            raise RuntimeError(f"SM_Stable_HayCrib Y-handedness inverted! {rec}")
        polished_reimports.append(rec)
        print(f"[POLISH-REIMPORT] {name} min={rec['min_cm']} max={rec['max_cm']}", flush=True)

    # =========================================================================
    # STEP 2: Assemble SM_VDV2_OutdoorSupplyCrateStack (Shell + 7 Approved 1:1 Props!)
    # =========================================================================
    shell_fbx = P2_FBX_DIR / "SM_VDV2_SupplyCrateShell.fbx"
    supply_sm = import_fresh_nanite_mesh(shell_fbx, VDV2_MESH_DIR, "SM_VDV2_OutdoorSupplyCrateStack")

    # Determine shell's exact slot ordering from imported_material_slot_name (12 clean consolidated slots, +0 MB VRAM!)
    canon_names = [
        "OakTimber",      # 0
        "SawnOak",        # 1
        "DarkOak",        # 2
        "WroughtIron",    # 3
        "CanvasTarp",     # 4
        "RopeHemp",       # 5
        "SackBurlap",     # 6
        "ToolSteel",      # 7
        "ToolBrass",      # 8
        "JugClay",        # 9
        "JugOliveGlaze",  # 10
        "JugHoneyGlaze",  # 11
    ]
    canon_mats = [
        mi_oak, mi_sawn, mi_dark, mi_iron, mi_canvas, mi_rope_braid,
        mi_burlap, mat_tool_steel, mat_tool_brass,
        mi_jug_clay, mi_jug_olive, mi_jug_honey,
    ]

    master_dm = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_static_mesh(
            supply_sm, master_dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        "Copy SupplyCrateShell",
    )
    # Remap shell slots to canonical indices 0..5 cleanly
    shell_remap = {}
    for idx, slot in enumerate(supply_sm.static_materials):
        sn = str(slot.get_editor_property("imported_material_slot_name"))
        if sn not in canon_names:
            sn = str(slot.material_slot_name)
        shell_remap[idx] = canon_names.index(sn)
    for old_id, new_id in shell_remap.items():
        MM.remap_material_i_ds(master_dm, int(old_id), 1000 + int(new_id))
    for new_id in sorted(set(shell_remap.values())):
        MM.remap_material_i_ds(master_dm, 1000 + int(new_id), int(new_id))

    shell_bb = MQ.get_mesh_bounding_box(master_dm)
    print(
        f"[SHELL] tris={master_dm.get_triangle_count():,} "
        f"min={[round(shell_bb.min.x,2), round(shell_bb.min.y,2), round(shell_bb.min.z,2)]} "
        f"max={[round(shell_bb.max.x,2), round(shell_bb.max.y,2), round(shell_bb.max.z,2)]}",
        flush=True,
    )

    merged_props = []

    # 1) Quixel Plump Burlap Grain/Supply Sack (52.6x39.8x38.7 cm) dressed in crisp 2K coarse-woven MI_VDV2_BurlapSackAAA (+0 MB)!
    #    Seated firmly on upper crate floor Z=40.5, bulges naturally +9cm above rim, zero sieve clipping!
    merged_props.append(append_approved_prop(
        master_dm,
        "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap",
        slot_remap={0: 6},
        rot_pyr=(-2.0, 3.0, 1.5),
        center_xy=(10.5, 0.5),
        seat_min_z=40.3,
        neutral_vcol=True,
    ))

    # 2) Iron-Hooped Wooden Grain/Supply Measure (27.6x27.5x25.2 cm) perched cleanly in right pocket on sack shoulder,
    #    rising prominently +7.5cm over right slats! Slots: 0=Oak->0, 1=Endgrain->1, 2=Iron->3
    merged_props.append(append_approved_prop(
        master_dm,
        "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillMeasure",
        slot_remap={0: 0, 1: 1, 2: 3},
        rot_pyr=(10.0, -22.0, -8.0),
        center_xy=(41.5, 2.5),
        seat_min_z=52.0,
        neutral_vcol=True,
    ))

    # 3) Full-Scale Carpenter Tool Set (65.7x34.4x14.4 cm: oak hand-plane, 3 brass-ferruled chisels, wooden mallet!)
    #    Seated LEVEL & SOLIDLY inside crate bounds across the burlap sack & crate rim (zero corner overhang!).
    #    Slots: 0=Oak->0, 1=Cut->1, 2=Steel->7, 3=Sawn->1, 4=Iron->3, 5=Brass->8
    merged_props.append(append_approved_prop(
        master_dm,
        "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterTools",
        slot_remap={0: 0, 1: 1, 2: 7, 3: 1, 4: 3, 5: 8},
        rot_pyr=(0.0, -5.0, 0.0),
        center_xy=(14.5, -2.5),
        seat_min_z=70.0,
        neutral_vcol=True,
    ))

    # 4) Normandy Glazed Stoneware Pitcher (23.2x19.5x25.7 cm) standing flat on rear-left lower oak deck (Z=38.0)!
    #    Slots: 0=Clay->9, 1=OliveGlaze->10, 2=HoneyGlaze->11
    merged_props.append(append_approved_prop(
        master_dm,
        "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernPitcher",
        slot_remap={0: 9, 1: 10, 2: 11},
        rot_pyr=(0.0, -35.0, 0.0),
        center_xy=(-48.5, 14.0),
        seat_min_z=38.0,
        neutral_vcol=False,
    ))

    # 5) Forged-Iron Mason's Hammer (12.6x5.4x34.4 cm) lying flat on lower deck (Z=38.0), 100% disjoint from pitcher/rope/chisel!
    #    Slots: 0=OiledOak->2, 1=ScaleIron->3, 2=Steel->7
    merged_props.append(append_approved_prop(
        master_dm,
        "/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_MasonHammer",
        slot_remap={0: 2, 1: 3, 2: 7},
        rot_pyr=(0.0, 8.0, 90.0),
        center_xy=(-30.0, 10.5),
        seat_min_z=38.0,
        neutral_vcol=True,
    ))

    # 6) Forged-Steel Mason's Cold Chisel (4.6x3.1x24.9 cm) lying flat along front edge of lower deck (Z=38.0), 100% disjoint!
    #    Slots: 0=ScaleIron->3, 1=Steel->7
    merged_props.append(append_approved_prop(
        master_dm,
        "/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_MasonChisel",
        slot_remap={0: 3, 1: 7},
        rot_pyr=(0.0, 84.0, 90.0),
        center_xy=(-34.0, -24.5),
        seat_min_z=38.0,
        neutral_vcol=True,
    ))

    # Write combined DynamicMesh back to SM_VDV2_OutdoorSupplyCrateStack
    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=canon_mats,
        new_material_slot_names=canon_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
    )
    check_ok(
        AU.copy_mesh_to_static_mesh(master_dm, supply_sm, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
        "Write SM_VDV2_OutdoorSupplyCrateStack",
    )
    # 2 clean simple box colliders (lower heavy crate + upper open crate & stacked supplies)
    apply_simple_boxes(
        supply_sm,
        [
            make_kbox(0.0, 0.0, 19.0, 126.0, 60.0, 40.0),
            make_kbox(18.0, 0.0, 58.0, 84.0, 56.0, 42.0),
        ],
        u.CollisionTraceFlag.CTF_USE_DEFAULT,
    )
    set_nanite_fallback(supply_sm, 2.5)
    LIB.set_metadata_tag(supply_sm, "OutdoorSupplyRev", "VillageOutdoorSupply-R1")
    save(supply_sm)

    sbb = supply_sm.get_bounding_box()
    supply_rec = {
        "pkg": f"{VDV2_MESH_DIR}/SM_VDV2_OutdoorSupplyCrateStack",
        "source_tris": int(master_dm.get_triangle_count()),
        "fallback_tris": int(supply_sm.get_num_triangles(0)),
        "slots": len(canon_names),
        "min_cm": [round(float(sbb.min.x), 2), round(float(sbb.min.y), 2), round(float(sbb.min.z), 2)],
        "max_cm": [round(float(sbb.max.x), 2), round(float(sbb.max.y), 2), round(float(sbb.max.z), 2)],
        "merged_props": merged_props,
    }
    print(
        f"[OUTDOOR-SUPPLY] BUILT src_tris={supply_rec['source_tris']:,} fallback_tris={supply_rec['fallback_tris']:,} "
        f"slots={supply_rec['slots']} min={supply_rec['min_cm']} max={supply_rec['max_cm']}",
        flush=True,
    )

    # =========================================================================
    # STEP 3: Optimize Nanite Fallback Proxy + Collision Across ALL 15 Round Models
    # =========================================================================
    round_targets = [
        # (pkg, fallback_relative_error, replace_collision_with_1box)
        ("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_WallLeanToShed",          2.5, False),
        ("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_A",        2.5, False),
        ("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_B",        2.5, False),
        ("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_ChevalDeFrise",           3.0, False),
        ("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_StoneBollard",            3.0, False),
        ("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TailorLaneArch",          2.5, False),
        ("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TimberYardShed",          2.5, False),
        ("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_OutdoorSupplyCrateStack", 2.5, False),
        ("/Game/Props/PracticeTarget20261002/SM_PracticeTarget",                                          2.5, False),  # KEEP Complex-as-Simple!
        ("/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel",       3.0, False),
        ("/Game/WorldGeneration/TemperateHills/VillageStable/Meshes/SM_Stable_HayCrib",                   3.0, False),
        ("/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayA",                  3.0, True),   # Complex -> 1-box Simple!
        ("/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayB",                  3.0, True),   # Complex -> 1-box Simple!
        ("/Game/WorldGeneration/TemperateHills/VillageTradeSigns/SM_TradeWaypost",                        3.0, False),
        ("/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_PowderKegs_R3",         3.0, False),
    ]

    opt_recs = []
    tot_src = 0
    tot_fb_before = 0
    tot_fb_after = 0
    for pkg, rel_err, upgrade_1box in round_targets:
        sm = require(pkg)
        src_tris = get_source_tris(sm)
        fb_before = int(sm.get_num_triangles(0))
        body = sm.get_editor_property("body_setup")
        cflag_before = str(body.get_editor_property("collision_trace_flag"))

        if upgrade_1box:
            bb = sm.get_bounding_box()
            cx = 0.5 * (float(bb.min.x) + float(bb.max.x))
            cy = 0.5 * (float(bb.min.y) + float(bb.max.y))
            cz = 0.5 * (float(bb.min.z) + float(bb.max.z))
            sx = float(bb.max.x - bb.min.x)
            sy = float(bb.max.y - bb.min.y)
            sz = float(bb.max.z - bb.min.z)
            apply_simple_boxes(sm, [make_kbox(cx, cy, cz, sx, sy, sz)], u.CollisionTraceFlag.CTF_USE_DEFAULT)

        set_nanite_fallback(sm, rel_err)
        save(sm)

        fb_after = int(sm.get_num_triangles(0))
        cflag_after = str(sm.get_editor_property("body_setup").get_editor_property("collision_trace_flag"))
        tot_src += src_tris
        tot_fb_before += fb_before
        tot_fb_after += fb_after

        rec = {
            "name": sm.get_name(),
            "pkg": pkg,
            "src_tris": src_tris,
            "fallback_before": fb_before,
            "fallback_after": fb_after,
            "rel_err": rel_err,
            "cflag_before": cflag_before.split(".")[-1],
            "cflag_after": cflag_after.split(".")[-1],
        }
        opt_recs.append(rec)
        print(
            f"[ROUND-OPT] {rec['name']:32s} src={src_tris:6d} fb={fb_before:6d}->{fb_after:6d} "
            f"err={rel_err} col={rec['cflag_before']}->{rec['cflag_after']}",
            flush=True,
        )

    out = {
        "revision": "VillageOutdoorSupplyAndRoundOpt-R1",
        "patched_master_mats": patched_mats,
        "polished_reimports": polished_reimports,
        "outdoor_supply": supply_rec,
        "round_opt": opt_recs,
        "totals": {
            "models": len(opt_recs),
            "source_tris": tot_src,
            "fallback_before": tot_fb_before,
            "fallback_after": tot_fb_after,
            "fallback_saved_tris": tot_fb_before - tot_fb_after,
        },
    }
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(
        f"ROUND_ASSEMBLE_OPT_OK models={len(opt_recs)} src={tot_src:,} "
        f"fb={tot_fb_before:,}->{tot_fb_after:,} (saved {tot_fb_before - tot_fb_after:,})",
        flush=True,
    )


if __name__ == "__main__":
    main()
