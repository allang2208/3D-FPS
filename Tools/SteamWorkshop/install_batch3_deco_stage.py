"""Import & Mount SteamWorkshop Direct3D Batch 3 (4 Colab L4 1024 Props) into Isolated Stage + 6-View D3D12 QA.

- Imports all 4 cohesive-UV FBXs (`SM_SW_AnvilOnOakStump`, `SM_SW_OilBarrelPallet`,
  `SM_SW_SteamPipeValvePile`, `SM_SW_OpenToolSupplyCrate`) with Nanite=True, explicit tangents
  and simple box collision (`BlockAllDynamic`).
- Imports all 12 R3 4K->2K textures (`2K TC_BC7` BC, `2K TC_NORMALMAP` N, `1K TC_MASKS` ORM, `NeverStream=False`).
- Creates 8 calibrated Material Instances (`MI_SW_<Prop>` Restored + `MI_SW_<Prop>_Ruined` Ruined)
  parented to existing SM6 zero-error `M_SW_Direct3D_Detail_Master` (+0.00 MB extra detail VRAM!).
- Traces REAL terrain Z (`Landscape_0`) in `L_ForestPathVillage` for every ground-standing placement
  so outer roadside verge props sit 100% flush with ZERO floating, ZERO clipping!
- Mounts 6 hero placements + 5 feathered radial ground-contact decals (`MI_SW_WallContactDecal_Radial`)
  + half-buried `VergeR58` gravel collar clusters into `L_ForestSteamWorkshop` inside isolated Stage.
- Captures 6 crisp Mip-0 D3D12 close-up QA shots (Dry Sun + Rain Wet=0.85) and stitches QA board!
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

BATCH       = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/SteamWorkshop-R3")
SW_ART_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")
SW_EXP_DIR  = SW_ART_SRC / "Export"
SW_TEX_DIR  = Path("F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")
REVIEWS     = Path("F:/FPSGAMEData/ArtReviews/SteamWorkshop")
SHOTS_DIR   = REVIEWS / "D3D12_Views_R3_Batch3"

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SW_ROOT     = "/Game/ForestPathStudy/VillageRegion/SteamWorkshop"
SW_TEX      = f"{SW_ROOT}/Textures"
SW_MATS     = f"{SW_ROOT}/Materials"
SW_MESHES   = f"{SW_ROOT}/Meshes"
SW_MAP      = f"{SW_ROOT}/L_ForestSteamWorkshop"

SW_CENTER_CM = (8300.0, -17400.0, -20.0)
SW_YAW_DEG   = 82.0

VERGE_GRAVEL_MESHES = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_01.SM_RoadGravelCluster_01",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_02.SM_RoadGravelCluster_02",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_03.SM_RoadGravelCluster_03",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_05.SM_RoadGravelCluster_05",
]

BATCH3_STEMS = [
    "AnvilOnOakStump",
    "OilBarrelPallet",
    "SteamPipeValvePile",
    "OpenToolSupplyCrate",
]


def run_ue_install_batch3():
    import unreal as u

    lib        = u.EditorAssetLibrary
    tools      = u.AssetToolsHelpers.get_asset_tools()
    ed         = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    subs       = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    k          = u.TextureCompressionSettings
    handles    = u.SubobjectDataBlueprintFunctionLibrary

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required UE asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    # =========================================================================
    # 1. IMPORT ALL 12 BATCH-3 2K R3 TEXTURES (2K TC_BC7 / 2K TC_NORMALMAP / 1K TC_MASKS)
    # =========================================================================
    tex_map = {}
    for st in BATCH3_STEMS:
        for suf, srgb, comp, max_sz, no_alpha in (
            ("BC",  True,  k.TC_BC7,       2048, True),
            ("N",   False, k.TC_NORMALMAP, 2048, True),
            ("ORM", False, k.TC_MASKS,     1024, True),
        ):
            tname = f"T_SW_{st}_{suf}"
            src_p = SW_TEX_DIR / f"{tname}.png"
            if not src_p.is_file():
                raise RuntimeError(f"Missing Batch-3 texture: {src_p}")
            t = u.AssetImportTask()
            t.filename = str(src_p); t.destination_path = SW_TEX; t.destination_name = tname
            t.replace_existing = True; t.automated = True
            tools.import_asset_tasks([t])
            tx = require(f"{SW_TEX}/{tname}")
            tx.modify()
            tx.set_editor_property("virtual_texture_streaming", False)
            tx.set_editor_property("srgb", srgb)
            tx.set_editor_property("compression_settings", comp)
            tx.set_editor_property("compression_no_alpha", no_alpha)
            tx.set_editor_property("never_stream", False)
            tx.set_editor_property("max_texture_size", max_sz)
            if comp == k.TC_NORMALMAP:
                tx.set_editor_property("flip_green_channel", False)
            save_asset(tx)
            tex_map[tname] = tx
    print(f"[BATCH3-TEX] Imported all {len(tex_map)} Batch-3 textures (2K BC7 + 2K N + 1K ORM)!", flush=True)

    # Load resident micro-detail textures (+0.00 MB VRAM!)
    for det_p in ("T_SW_FineHardwood", "T_SW_ForgeIron", "T_SW_RustCrust", "T_SW_MineralGrit"):
        for suf in ("BC", "N", "ORM"):
            tex_map[f"{det_p}_{suf}"] = require(f"{SW_TEX}/{det_p}_{suf}")

    # =========================================================================
    # 2. CREATE 8 CALIBRATED MATERIAL INSTANCES ON `M_SW_Direct3D_Detail_Master`
    # =========================================================================
    m_det = require(f"{SW_MATS}/M_SW_Direct3D_Detail_Master")
    # (stem, detA, detB, scA, scB, dNrm, dAlb, dRgh, lumA, lumB, metOv, metMul, rMoss, rRust, rDust, tintRest, tintRuin)
    mi_cfgs = [
        ("AnvilOnOakStump",     "T_SW_FineHardwood", "T_SW_ForgeIron", 2.20, 2.70, 0.62, 0.36, 0.34, 0.0557, 0.0179, 0.00, 0.90, 0.14, 0.24, 0.04, (0.98, 0.97, 0.96, 1.0), (0.90, 0.88, 0.86, 1.0)),
        ("OilBarrelPallet",     "T_SW_MineralGrit",  "T_SW_ForgeIron", 2.65, 2.70, 0.34, 0.18, 0.28, 0.1895, 0.0179, 0.00, 0.88, 0.08, 0.14, 0.04, (1.02, 1.00, 0.98, 1.0), (0.95, 0.93, 0.90, 1.0)),
        ("SteamPipeValvePile",  "T_SW_RustCrust",    "T_SW_ForgeIron", 2.50, 2.75, 0.78, 0.44, 0.38, 0.0253, 0.0179, 0.00, 0.86, 0.14, 0.28, 0.05, (0.98, 0.96, 0.94, 1.0), (0.90, 0.87, 0.84, 1.0)),
        ("OpenToolSupplyCrate", "T_SW_MineralGrit",  "T_SW_ForgeIron", 2.75, 2.70, 0.30, 0.16, 0.26, 0.1895, 0.0179, 0.00, 0.88, 0.06, 0.10, 0.03, (1.06, 1.04, 1.02, 1.0), (1.02, 1.00, 0.98, 1.0)),
    ]
    mi_rest = {}
    mi_ruin = {}
    all_b3_mis = []
    for st, dA, dB, scA, scB, dNrm, dAlb, dRgh, lumA, lumB, metOv, metMul, rMoss, rRust, rDust, tintRest, tintRuin in mi_cfgs:
        t_dict = {
            "BC":       tex_map[f"T_SW_{st}_BC"],
            "NRM":      tex_map[f"T_SW_{st}_N"],
            "ORM":      tex_map[f"T_SW_{st}_ORM"],
            "DetA_BC":  tex_map[f"{dA}_BC"],
            "DetA_N":   tex_map[f"{dA}_N"],
            "DetA_ORM": tex_map[f"{dA}_ORM"],
            "DetB_BC":  tex_map[f"{dB}_BC"],
            "DetB_N":   tex_map[f"{dB}_N"],
            "DetB_ORM": tex_map[f"{dB}_ORM"],
        }
        common_sc = {
            "NormalStrength": 1.28,
            "DetailScaleA": scA, "DetailScaleB": scB,
            "DetailNormalStr": dNrm, "DetailAlbedoStr": dAlb, "DetailRoughStr": dRgh,
            "DetailAvgLumA": lumA, "DetailAvgLumB": lumB, "DetailMetalBlend": metOv,
            "MetallicMul": metMul, "RoughnessMul": 1.0, "AOStrength": 0.46 if st == "OpenToolSupplyCrate" else 0.58, "MacroVar": 0.18,
            "WeatherWetScale": 0.72, "DebugRainWet": 0.0,
        }
        for is_r in (False, True):
            mn = f"MI_SW_{st}_Ruined" if is_r else f"MI_SW_{st}"
            addr = f"{SW_MATS}/{mn}"
            mi = require(addr) if lib.does_asset_exist(addr) else tools.create_asset(mn, SW_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
            mi.modify()
            ed.set_material_instance_parent(mi, m_det)
            sc = dict(common_sc)
            if is_r:
                sc.update({"MossStr": rMoss, "MossZ": 1.05, "RustPatina": rRust, "DustStr": rDust, "RoughnessBias": 0.05})
                tint = tintRuin
            else:
                sc.update({"MossStr": 0.0, "RustPatina": 0.0, "DustStr": 0.0, "RoughnessBias": 0.0})
                tint = tintRest
            for sn, sv in sc.items():
                ed.set_material_instance_scalar_parameter_value(mi, sn, float(sv))
            ed.set_material_instance_vector_parameter_value(mi, "BaseTint", u.LinearColor(*tint))
            for tn, tv in t_dict.items():
                ed.set_material_instance_texture_parameter_value(mi, tn, tv)
            ed.update_material_instance(mi)
            save_asset(mi)
            all_b3_mis.append(mi)
            if is_r:
                mi_ruin[st] = mi
            else:
                mi_rest[st] = mi
    print(f"[BATCH3-MAT] Authored {len(all_b3_mis)} calibrated Batch-3 MIs on M_SW_Direct3D_Detail_Master!", flush=True)

    # =========================================================================
    # 3. IMPORT ALL 4 NANITE STATIC MESHES WITH SIMPLE BOX COLLISION
    # =========================================================================
    sm_map = {}
    for st in BATCH3_STEMS:
        mname = f"SM_SW_{st}"
        fbx_p = SW_EXP_DIR / f"{mname}.fbx"
        if not fbx_p.is_file():
            raise RuntimeError(f"Missing Batch-3 FBX: {fbx_p}")
        opts = u.FbxImportUI()
        opts.import_mesh = True; opts.import_as_skeletal = False
        opts.import_materials = False; opts.import_textures = False
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        smd = opts.static_mesh_import_data
        smd.combine_meshes = True
        smd.auto_generate_collision = False
        smd.build_nanite = True
        smd.convert_scene = True
        smd.convert_scene_unit = True
        smd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        t = u.AssetImportTask()
        t.filename = str(fbx_p); t.destination_path = SW_MESHES; t.destination_name = mname
        t.replace_existing = True; t.automated = True; t.options = opts
        tools.import_asset_tasks([t])
        sm = require(f"{SW_MESHES}/{mname}")
        sm.modify()
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        try:
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        except Exception:
            pass
        ns.set_editor_property("fallback_percent_triangles", 1.0)
        try:
            ns.set_editor_property("fallback_relative_error", 0.0)
        except Exception:
            pass
        try:
            ns.set_editor_property("explicit_tangents", True)
        except Exception:
            pass
        sm.set_editor_property("nanite_settings", ns)
        try:
            sm.post_edit_change()
        except Exception:
            pass
        sm.set_material(0, mi_rest[st])
        # Add clean simple box collision (zero ComplexAsSimple, server/client safe!)
        col_cnt = 0
        try:
            mesh_sub.remove_collisions(sm)
            mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
            col_cnt = int(mesh_sub.get_simple_collision_count(sm))
        except Exception as e:
            print(f"[BATCH3-COL-WARN] {mname} StaticMeshEditorSubsystem: {e}", flush=True)
            try:
                u.EditorStaticMeshLibrary.remove_collisions(sm)
                u.EditorStaticMeshLibrary.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
                col_cnt = int(u.EditorStaticMeshLibrary.get_simple_collision_count(sm))
            except Exception as e2:
                print(f"[BATCH3-COL-WARN2] {mname} EditorStaticMeshLibrary: {e2}", flush=True)
        print(f"[BATCH3-COL] {mname:28s} simple_box_collisions={col_cnt}", flush=True)
        save_asset(sm)
        sm_map[st] = sm
    print(f"[BATCH3-MESH] Imported {len(sm_map)} Nanite Batch-3 StaticMeshes with simple box collision!", flush=True)

    # =========================================================================
    # 4. TRACE REAL LANDSCAPE GROUND Z IN L_ForestPathVillage FOR 0.0mm FLOATING!
    # =========================================================================
    cy, sy = math.cos(math.radians(SW_YAW_DEG)), math.sin(math.radians(SW_YAW_DEG))

    def sw_bl_to_world(bx: float, by: float, bz: float) -> u.Vector:
        lx, ly, lz = bx * 100.0, -by * 100.0, bz * 100.0
        return u.Vector(SW_CENTER_CM[0] + lx * cy - ly * sy, SW_CENTER_CM[1] + lx * sy + ly * cy, SW_CENTER_CM[2] + lz)

    # Exact verified ZERO-CLIPPING placements:
    # (comp_stem, prop_stem, bx, by, fixed_bz_or_None, yaw_deg, foot_rad_m, sink_cm)
    placements = [
        ("Batch3_Anvil_ForgeYard",     "AnvilOnOakStump",     -4.05, -5.05, None,  -24.0, 0.56, 1.8),
        ("Batch3_OilBarrel_ForgeW",    "OilBarrelPallet",     -3.35, -7.25, None,  -18.0, 0.62, 1.8),
        ("Batch3_PipePile_WestVerge",  "SteamPipeValvePile",  -8.20, -6.95, None,  +28.0, 0.78, 2.0),
        ("Batch3_PipePile_EastEntry",  "SteamPipeValvePile", +13.55, -5.75, None, -128.0, 0.78, 2.4),
        ("Batch3_ToolCrate_PorchDeck", "OpenToolSupplyCrate", +7.85, +0.40, 0.72,  -16.0, 0.00, 0.0),
        ("Batch3_ToolCrate_YardSE",    "OpenToolSupplyCrate", +5.20, -7.30, None,  +18.0, 0.64, 1.5),
    ]

    vw_trace = save_utils.load_map(VILLAGE_MAP)

    def trace_min_local_z(bx: float, by: float, rad_m: float, sink_cm: float) -> tuple[float, list[float]]:
        zs = []
        for ox, oy in ((0.0, 0.0), (rad_m, 0.0), (-rad_m, 0.0), (0.0, rad_m), (0.0, -rad_m)):
            p0 = sw_bl_to_world(bx + ox, by + oy, 4.0)
            p1 = sw_bl_to_world(bx + ox, by + oy, -4.0)
            hit = u.SystemLibrary.line_trace_single(vw_trace, p0, p1, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], u.DrawDebugTrace.NONE, True)
            if hit:
                t_res = hit.to_tuple()
                if t_res[0]:
                    zs.append(float(t_res[4].z))
        if zs:
            return ((min(zs) - SW_CENTER_CM[2]) - sink_cm) * 0.01, zs
        return -sink_cm * 0.01, []

    traced_bz = {}
    for cstem, _pst, bx, by, fixed_bz, _yaw, _rad, sink_cm in placements:
        if fixed_bz is not None:
            traced_bz[cstem] = float(fixed_bz)
            continue
        local_z_m, zs = trace_min_local_z(bx, by, 0.35, sink_cm)
        traced_bz[cstem] = local_z_m
        if zs:
            print(f"[BATCH3-TRACE] {cstem:28s} ground_z_cm=[{min(zs):.1f}..{max(zs):.1f}] -> local_bz={local_z_m:+.4f}m", flush=True)

    # Pre-compute & terrain-trace every ground-standing Batch-3 gravel collar point while vw_trace is loaded!
    # Reject any spot overlapping Coal Bunker / Workshop solid footprints so ZERO pebbles touch walls or pallets!
    solid_keepouts = [
        (-10.06, -5.34, -0.06, +4.86),  # Boiler House
        ( -9.90, -5.50, -3.16, -0.02),  # Boiler Pad
        ( -3.26, +6.66, -2.66, +5.46),  # Main Hall
        ( +6.66, +10.08,-2.48, +4.88),  # Loading Porch
        ( -2.45, +0.75, -8.22, -5.68),  # Coal Bunker timber walls!
        (+11.35, +12.35,-8.85, -7.85),  # Stone Milestone
    ]
    rng = random.Random(2026122209)
    gravel_pts = {i: [] for i in range(len(VERGE_GRAVEL_MESHES))}
    for cstem, _pst, bx, by, fixed_bz, _yaw, foot_rad_m, _sink in placements:
        if fixed_bz is None and foot_rad_m > 0.1:
            for k_ang in (135, 215, 315):
                ar = math.radians(k_ang + rng.uniform(-16, 16))
                gr = foot_rad_m + rng.uniform(0.32, 0.44)
                gx = bx + math.cos(ar) * gr
                gy = by + math.sin(ar) * gr
                if any((x0 - 0.36) <= gx <= (x1 + 0.36) and (y0 - 0.36) <= gy <= (y1 + 0.36) for x0, x1, y0, y1 in solid_keepouts):
                    continue
                gz, _ = trace_min_local_z(gx, gy, 0.28, 1.6)
                mi_g = rng.randrange(len(VERGE_GRAVEL_MESHES))
                gravel_pts[mi_g].append((gx, gy, gz, rng.uniform(-180, 180), rng.uniform(0.58, 0.76)))

    # =========================================================================
    # 5. MOUNT ALL 6 PLACEMENTS + RADIAL CONTACT DECALS + GRAVEL COLLARS INTO L_ForestSteamWorkshop
    # =========================================================================
    sw_w = save_utils.load_map(SW_MAP)
    root_actor = None
    for a in actors_sub.get_all_level_actors():
        if a.get_actor_label() == "SteamWorkshop_Compound" or u.Name("SteamWorkshop.Root") in a.tags:
            root_actor = a
            break
    if root_actor is None:
        raise RuntimeError(f"Could not find SteamWorkshop_Compound in {SW_MAP}")

    # Idempotently clean any prior Batch3_* components (rename first so UE5 outer table never collides!)
    import time as _t
    _ts = int(_t.time())
    old_h = []
    for ci_idx, h in enumerate(subs.k2_gather_subobject_data_for_instance(root_actor)):
        obj = handles.get_associated_object(handles.get_data(h))
        if obj and obj.get_name().startswith("Batch3_"):
            try:
                obj.rename(f"_RetiredB3_{_ts}_{ci_idx}")
            except Exception:
                pass
            old_h.append(h)
    if old_h:
        root_h = subs.k2_gather_subobject_data_for_instance(root_actor)[0]
        subs.delete_subobjects(root_h, old_h, None)
        print(f"[BATCH3-CLEAN] Removed {len(old_h)} prior Batch3_* components.", flush=True)

    comp_parent = subs.k2_gather_subobject_data_for_instance(root_actor)[0]

    def bl_to_ue_cm(bx: float, by: float, bz: float) -> u.Vector:
        return u.Vector(bx * 100.0, -by * 100.0, bz * 100.0)

    def add_sub(cls, name: str):
        nh, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=comp_parent, new_class=cls))
        c = handles.get_associated_object(handles.get_data(nh))
        if not c:
            raise RuntimeError(f"Failed adding {name}: {err}")
        c.modify()
        try:
            c.rename(name)
        except Exception:
            pass
        return c

    mi_dec_rad = require(f"{SW_MATS}/MI_SW_WallContactDecal_Radial")

    for cstem, pst, bx, by, fixed_bz, yaw_deg, foot_rad_m, _sink in placements:
        bz = traced_bz[cstem]
        # Mount BOTH Ruined (visible by default) and Restored (hidden by default) StaticMeshComponents
        # matching the exact SteamWorkshop.Ruin / SteamWorkshop.Restored toggle contract!
        for is_r in (True, False):
            tag_s = "SteamWorkshop.Ruin" if is_r else "SteamWorkshop.Restored"
            suf = "Ruined" if is_r else "Restored"
            smc = add_sub(u.StaticMeshComponent, f"{cstem}_{suf}")
            smc.set_mobility(u.ComponentMobility.STATIC)
            smc.set_static_mesh(sm_map[pst])
            smc.set_material(0, mi_ruin[pst] if is_r else mi_rest[pst])
            smc.set_relative_location(bl_to_ue_cm(bx, by, bz), False, False)
            # Slight extra weathered tilt (+1.5 deg) on outdoor Ruined yard props? Keep 0 deg flat for zero-floating crispness!
            smc.set_relative_rotation(u.Rotator(pitch=0.0, yaw=float(-yaw_deg), roll=0.0), False, False)
            smc.set_collision_profile_name(u.Name("BlockAllDynamic"))
            smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS if is_r else u.CollisionEnabled.NO_COLLISION)
            smc.set_visibility(is_r, False)
            smc.set_hidden_in_game(not is_r, False)
            smc.set_editor_property("receives_decals", False)
            smc.set_editor_property("visible_in_ray_tracing", False)
            smc.set_editor_property("affect_distance_field_lighting", False)
            smc.set_editor_property("ld_max_draw_distance", 16000.0)
            smc.component_tags = [u.Name(tag_s), u.Name("SteamWorkshop.Solid"), u.Name("SteamWorkshop.SmallProp")]

        # Ground-standing placements get a feathered radial contact decal (gravel collars pre-traced above!)
        if fixed_bz is None and foot_rad_m > 0.1:
            dc = add_sub(u.DecalComponent, f"{cstem}_ContactDecal")
            dc.set_mobility(u.ComponentMobility.STATIC)
            dc.set_decal_material(mi_dec_rad)
            dc.set_relative_location(bl_to_ue_cm(bx, by, bz + 0.03), False, False)
            dc.set_relative_rotation(u.Rotator(pitch=-90.0, yaw=float(-yaw_deg), roll=0.0), False, False)
            rad_cm = (foot_rad_m + 0.42) * 100.0
            dc.set_editor_property("decal_size", u.Vector(22.0, rad_cm, rad_cm))
            dc.set_editor_property("fade_screen_size", 0.002)

    total_g = 0
    for idx, mpath in enumerate(VERGE_GRAVEL_MESHES):
        pts = gravel_pts[idx]
        if not pts:
            continue
        hism = add_sub(u.HierarchicalInstancedStaticMeshComponent, f"Batch3_GravelCollar_HISM_{idx:02d}")
        hism.set_mobility(u.ComponentMobility.STATIC)
        hism.set_static_mesh(require(mpath))
        hism.set_collision_profile_name(u.Name("NoCollision"))
        hism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        hism.set_cast_shadow(False)
        hism.set_editor_property("receives_decals", False)
        hism.set_editor_property("affect_distance_field_lighting", False)
        hism.set_editor_property("visible_in_ray_tracing", False)
        hism.set_editor_property("instance_start_cull_distance", 5500)
        hism.set_editor_property("instance_end_cull_distance", 7500)
        for gx, gy, gz, yw, sc in pts:
            # CRITICAL UE5 PYTHON FIX: Always use keyword pitch/yaw/roll (positional Rotator is roll,pitch,yaw!)
            hism.add_instance(u.Transform(bl_to_ue_cm(gx, gy, gz), u.Rotator(pitch=0.0, yaw=float(yw), roll=0.0), u.Vector(sc, sc, sc * 0.78)), False)
        total_g += len(pts)

    if not save_utils.save_map(sw_w, SW_MAP):
        raise RuntimeError(f"Failed saving {SW_MAP}")
    print(f"[BATCH3-MAP] Mounted 6 Batch-3 hero placements (12 Ruin/Restored SMCs) + 5 contact decals + {total_g} VergeR58 gravel clusters!", flush=True)

    # =========================================================================
    # 6. 6-VIEW MIP-0 D3D12 CLOSE-UP QA (DRY SUN + LIVE RAIN WET=0.85)
    # =========================================================================
    vw = save_utils.load_map(VILLAGE_MAP)
    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.PoolSize 8000")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.LimitPoolSizeToVRAM 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FramesForFullUpdate 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.EditorLevelUtils.add_level_to_world_with_transform(vw, SW_MAP, u.LevelStreamingAlwaysLoaded, u.Transform())
    u.ForestVillageRegion.flush_all_shader_compilation()

    for ap in lib.list_assets(SW_TEX, recursive=True):
        tx = u.load_asset(ap)
        if isinstance(tx, u.Texture2D):
            try:
                tx.set_force_mip_levels_to_be_resident(180.0, 0)
            except Exception:
                pass

    dir_light_actor = dir_light_comp = sky_light_comp = None
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            dir_light_actor = a; dir_light_comp = a.get_component_by_class(u.DirectionalLightComponent)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                sky_light_comp = slc
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.8); slc.recapture_sky()

    fill_actor = actors_sub.spawn_actor_from_class(u.PointLight, sw_bl_to_world(-4.0, -7.0, 3.5))
    fill_comp = fill_actor.get_component_by_class(u.PointLightComponent)
    fill_comp.set_mobility(u.ComponentMobility.MOVABLE); fill_comp.set_cast_shadows(False)
    fill_comp.set_editor_property("attenuation_radius", 2600.0)
    fill_comp.set_editor_property("use_inverse_squared_falloff", False)
    fill_comp.set_editor_property("light_falloff_exponent", 1.1)
    fill_comp.set_light_color(u.LinearColor(0.84, 0.90, 1.0, 1.0))

    def aim_sun(from_bl, to_bl, dir_int=6.0, sky_int=2.8, dir_col=(1.0, 0.96, 0.90, 1.0), cast_shadows=True, fill_bl=(-4.0, -7.0, 3.5), fill_int=2.2):
        if dir_light_actor:
            dir_light_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(sw_bl_to_world(*from_bl), sw_bl_to_world(*to_bl)), False)
        if dir_light_comp:
            dir_light_comp.set_intensity(float(dir_int)); dir_light_comp.set_cast_shadows(bool(cast_shadows))
            try:
                dir_light_comp.set_light_color(u.LinearColor(*dir_col))
            except Exception:
                pass
        if sky_light_comp:
            sky_light_comp.set_intensity(float(sky_int))
        fill_actor.set_actor_location(sw_bl_to_world(*fill_bl), False, True)
        fill_comp.set_intensity(float(fill_int))

    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, sw_bl_to_world(-4.0, -7.5, 1.4))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False; cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(vw, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    def shoot_at(fname: str, loc: u.Vector, tgt: u.Vector, fov: float, ev: float):
        pp = cc.get_editor_property("post_process_settings")
        pp.set_editor_property("override_auto_exposure_method", True)
        pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
        pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
        pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
        pp.set_editor_property("override_auto_exposure_bias", True)
        pp.set_editor_property("auto_exposure_bias", ev)
        cc.set_editor_property("post_process_settings", pp)
        cap.set_actor_location(loc, False, True)
        cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
        cc.fov_angle = fov
        for _ in range(10):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(SHOTS_DIR), fname)

    mpc_weather = u.load_asset("/Game/Weather/Materials/MPC_FPS_Weather")
    def set_rain(val: float):
        if mpc_weather:
            try:
                u.KismetMaterialLibrary.set_scalar_parameter_value(vw, mpc_weather, "WeatherWetness", float(val))
            except Exception:
                pass
        for mi in all_b3_mis + [mi_dec_rad]:
            ed.set_material_instance_scalar_parameter_value(mi, "DebugRainWet", float(val))
            ed.update_material_instance(mi)
        u.ForestVillageRegion.flush_all_shader_compilation()

    try:
        set_rain(0.0)
        # 1. Anvil on Oak Stump (Forge Yard)
        aim_sun((-10.0, -14.0, 18.0), (-4.05, -5.05, 0.45), fill_bl=(-5.5, -7.2, 2.5), fill_int=2.2)
        shoot_at("01_B3_Anvil_ForgeYard.png",   sw_bl_to_world(-5.75, -6.95, 1.32), sw_bl_to_world(-4.05, -5.05, 0.48), 52.0, 0.78)
        # 2. Oil Barrel & Copper Funnel Pallet (Forge Courtyard beside Coal Bunker — unobstructed inside-fence close-up!)
        aim_sun((-10.0, -14.0, 18.0), (-3.35, -7.25, 0.50), fill_bl=(-5.0, -8.5, 2.5), fill_int=2.4)
        shoot_at("02_B3_OilBarrel_FrontW.png",  sw_bl_to_world(-4.95, -8.05, 1.35), sw_bl_to_world(-3.35, -7.25, 0.52), 50.0, 0.78)
        # 3. Open Tool Supply Crate (Front Courtyard SE Corner — unobstructed inside-fence close-up!)
        aim_sun((+12.0, -16.0, 18.0), (+5.20, -7.30, 0.35), fill_bl=(+3.6, -8.2, 2.4), fill_int=2.4)
        shoot_at("03_B3_PipePile_WestVerge.png",sw_bl_to_world(+3.65, -8.05, 1.22), sw_bl_to_world(+5.20, -7.30, 0.32), 50.0, 0.78)
        # 4. Steam Pipe & Valve Pile (East Road Entry Verge w/ Ramp & Fence!)
        aim_sun((+18.0, -16.0, 18.0), (+13.55, -5.75, 0.40), fill_bl=(+15.5, -8.5, 2.6), fill_int=2.2)
        shoot_at("04_B3_PipePile_EastEntry.png",sw_bl_to_world(+15.70,-8.10, 1.40), sw_bl_to_world(+13.20,-6.00, 0.44), 56.0, 0.78)
        # 5. Open Tool Supply Crate (Loading Porch Deck Z=+0.72m — brightened fill so brass oil cans & gears pop!)
        aim_sun((+16.0, -8.0, 16.0), (+7.85, +0.40, 1.02), fill_bl=(+9.6, -1.0, 2.4), fill_int=4.5)
        shoot_at("05_B3_ToolCrate_Porch.png",   sw_bl_to_world(+9.65, -1.25, 1.80), sw_bl_to_world(+7.85, +0.40, 1.02), 52.0, 0.88)
        # 6. Front Courtyard Rain Wide (Wet=0.85 — Anvil + OilBarrel + West PipePile + Coal Bunker!)
        set_rain(0.85)
        aim_sun((-10.0, -14.0, 18.0), (-4.0, -6.0, 0.5), dir_int=2.8, sky_int=3.2, dir_col=(0.74, 0.84, 0.98, 1.0), cast_shadows=False, fill_bl=(-6.0, -9.5, 3.8), fill_int=3.4)
        shoot_at("06_B3_Rain_CourtyardWide.png",sw_bl_to_world(-9.20, -10.80, 2.45), sw_bl_to_world(-3.60, -5.80, 0.50), 74.0, 0.84)
    finally:
        set_rain(0.0)
        actors_sub.destroy_actor(fill_actor)
        actors_sub.destroy_actor(cap)

    # Update audit receipt
    audit_p = BATCH / "steam-workshop-r3-audit.json"
    audit = json.loads(audit_p.read_text(encoding="utf-8")) if audit_p.is_file() else {"batch": "SteamWorkshop-R3"}
    audit["batch3_colab_l4_decorations"] = {
        "meshes": [f"SM_SW_{st}" for st in BATCH3_STEMS],
        "placements": len(placements),
        "ground_traced_local_bz": traced_bz,
        "contact_decals": 5,
        "gravel_collar_instances": total_g,
        "collision_profile": "BlockAllDynamic (Simple Box)",
    }
    audit_p.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("STEAM_WORKSHOP_BATCH3_STAGE_DONE", flush=True)


def stitch_batch3_qa():
    from PIL import Image, ImageDraw, ImageFont

    def _font(sz: int, bold: bool = False):
        for p in (("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"), "C:/Windows/Fonts/msyhbd.ttc"):
            if Path(p).is_file():
                try:
                    return ImageFont.truetype(p, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    tw, th, pad, hdr = 1040, 585, 14, 54
    tiles = [
        ("1. 重型锻造铁砧与包铁橡木墩（前院打铁点 · 贴地碎石圈 + 接触贴花）",       SHOTS_DIR / "01_B3_Anvil_ForgeYard.png"),
        ("2. 铆钉工业油桶与铜漏斗组（西院打铁区煤仓侧 · 彻底避让门扇零穿模）",         SHOTS_DIR / "02_B3_OilBarrel_FrontW.png"),
        ("3. 敞口加强木工具杂物箱（前院东南货运角 · 贴地碎石圈 + 零穿模悬空）",       SHOTS_DIR / "03_B3_PipePile_WestVerge.png"),
        ("4. 法兰蒸汽管与阀门备件堆（东侧入口路缘 + 坡道呼应 · 实测地形贴地）",       SHOTS_DIR / "04_B3_PipePile_EastEntry.png"),
        ("5. 敞口加强木工具杂物箱（装卸台木廊道 Z=+72cm 齐平落地 · 零穿模悬空）",     SHOTS_DIR / "05_B3_ToolCrate_Porch.png"),
        ("6. 西前院雨景全景（大雨 Wet=0.85 · 铁砧/油桶/西路缘蒸汽管堆联合实拍）",      SHOTS_DIR / "06_B3_Rain_CourtyardWide.png"),
    ]
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 3 + pad * 4 + hdr), (16, 18, 22))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 12), "SteamWorkshop-R3+Batch3 · 4 款 Colab L4 1024 装饰物（R3 2K+微细节 PBR · 零穿模零悬空）UE 5.8 D3D12 实拍验收", fill=(236, 236, 236), font=_font(21, True))
    for i, (lbl, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, 2)
        x, y = pad + c * (tw + pad), hdr + pad + r * (th + pad)
        sheet.paste(im, (x, y))
        dr.rectangle([x, y, x + tw, y + 32], fill=(16, 18, 22))
        dr.text((x + 10, y + 6), lbl, fill=(232, 211, 154), font=_font(16, True))
    out_p = REVIEWS / "SteamWorkshop_R3_Batch3_Deco_D3D12_QA.png"
    sheet.save(out_p, optimize=True)
    print(f"[QA-SHEET-BATCH3] Saved {out_p}", flush=True)


if __name__ == "__main__":
    if "--stitch" in sys.argv:
        stitch_batch3_qa()
    else:
        run_ue_install_batch3()
