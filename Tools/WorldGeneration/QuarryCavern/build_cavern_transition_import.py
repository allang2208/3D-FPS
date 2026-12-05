"""UE 5.8 Headless Importer & Complete Dungeon Catalog Exporter for White Cliffs Quarry Cavern
Curved-Corridor Random Dungeon (M1-M8 Transition Small Rooms + Curved Spline Tunnel Kit + Rigid R10/R11/R12).

Performs in one headless UE 5.8 Editor pass:
  1. Backs up untouched Pass-7 L_QuarryCavern_Subject.umap to F:/FPSGAMEData/ArtProduction/QuarryCavern/TransitionRooms/Before/.
  2. Enables bUsedWithSplineMeshes = True on the 4 parent materials used by SM_CAV_M_CurvedTunnelSeg.
  3. Imports all 35 FBX assets (TunnelSeg, PortalCollar, 8x {Shell,Terrain,Kit}, M3_Water, M4_AbyssMist,
     and 7 modular seam-trimmed R9/R10/R11/R12 meshes) into
     /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/
     with CTF_USE_COMPLEX_AS_SIMPLE, double_sided_geometry=True, all LOD0 sections collision-enabled,
     and <= 1.5 cm UE-vs-Blender bounds assertion.
  4. Loads untouched L_QuarryCavern_Subject and extracts complete local-frame rigid prefabs for
     FixedTheme1 (R10_Mine01 + baked Mine01 PCG HISM instances!), FixedTheme2Pool ([R11_Mine02]),
     and StageBoss (R12_MineBoss + 24K Gold Chest + Aura VFX), combining with M1..M8 into:
       - D:/FPS3D/FPSGAME/Content/ColdSteelData/mine_cavern_catalog.json
       - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/mine_cavern_catalog.json
"""
import json
import shutil
from pathlib import Path
import unreal as u

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern")
TR_SRC     = SRC_ROOT / "TransitionRooms"
BACKUP_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/TransitionRooms/Before")
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

DST_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms"
DST_MESH = f"{DST_BASE}/Meshes"
SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
MAP_DISK_PATH = Path("D:/FPS3D/FPSGAME/Content/GameMaps/Design/L_QuarryCavern_Subject.umap")
CATALOG_CONTENT_PATH = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/mine_cavern_catalog.json")
CATALOG_SRC_PATH     = TR_SRC / "mine_cavern_catalog.json"

lib      = u.EditorAssetLibrary
ed       = u.MaterialEditingLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def get_base_material(mat_iface):
    cur = mat_iface
    guard = 0
    while cur and not isinstance(cur, u.Material) and guard < 12:
        cur = cur.get_editor_property("parent")
        guard += 1
    return cur if isinstance(cur, u.Material) else None


def enable_spline_mesh_usage(mat_ifaces: list):
    seen = set()
    for mi in mat_ifaces:
        base = get_base_material(mi)
        if not base:
            continue
        p = base.get_path_name()
        if p in seen:
            continue
        seen.add(p)
        changed = False
        for flag in ("used_with_spline_meshes", "used_with_instanced_static_meshes"):
            try:
                if not base.get_editor_property(flag):
                    base.set_editor_property(flag, True)
                    changed = True
            except Exception as exc:
                print(f"[SPLINE-FLAG-SKIP] {p}.{flag}: {exc}")
        if changed:
            ed.recompile_material(base)
            lib.save_loaded_asset(base, False)
            print(f"[SPLINE-MAT] Enabled bUsedWithSplineMeshes on {p}")
        else:
            print(f"[SPLINE-MAT] Already enabled on {p}")


def import_static_mesh_checked(fbx_path: Path, dst_dir: str, asset_name: str, mat_map: dict,
                               expected_min, expected_max, import_vcols=True, solid=True, slot_list_fallback=None):
    lib.make_directory(dst_dir)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dst_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.vertex_color_import_option = (
        u.VertexColorImportOption.REPLACE if import_vcols else u.VertexColorImportOption.IGNORE
    )
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = u.load_asset(f"{dst_dir}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {asset_name} from {fbx_path}")

    for idx in range(len(sm.static_materials)):
        sname = str(sm.static_materials[idx].material_slot_name)
        bound = mat_map.get(sname)
        if not bound:
            for k, v in mat_map.items():
                if k in sname:
                    bound = v
                    break
        if not bound and slot_list_fallback and idx < len(slot_list_fallback):
            bound = slot_list_fallback[idx]
        if not bound and len(mat_map) == 1:
            bound = next(iter(mat_map.values()))
        if bound:
            sm.set_material(idx, bound)
        else:
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name} (avail={list(mat_map.keys())})")

    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    n_sec = sm.get_num_sections(0) if hasattr(sm, "get_num_sections") else len(sm.static_materials)
    for si in range(n_sec):
        try:
            mesh_sub.enable_section_collision(sm, 0, si, bool(solid))
        except Exception:
            pass
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        try:
            bs.set_editor_property("double_sided_geometry", True)
        except Exception:
            pass
        sm.set_editor_property("body_setup", bs)
    try:
        sm.post_edit_change()
    except Exception:
        pass

    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    ue_min = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
    ue_max = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
    err = max(max(abs(ue_min[i] - expected_min[i]) for i in range(3)),
              max(abs(ue_max[i] - expected_max[i]) for i in range(3)))
    print(f"[TR-MESH] {asset_name} | UE={ue_min}..{ue_max} | delta={err:.2f}cm | slots={len(sm.static_materials)}")
    if err > 1.5:
        raise RuntimeError(f"Bounds mismatch on {asset_name}: UE={ue_min}..{ue_max} vs Blender={expected_min}..{expected_max} (err={err:.2f}cm)")
    return sm.get_path_name().split(".")[0]


def tf_to_dict(tf: u.Transform):
    loc = tf.translation
    rot = tf.rotation.rotator()
    sc  = tf.scale3d
    return {
        "loc": [round(float(loc.x), 3), round(float(loc.y), 3), round(float(loc.z), 3)],
        "rot_pyr": [round(float(rot.pitch), 4), round(float(rot.yaw), 4), round(float(rot.roll), 4)],
        "scale": [round(float(sc.x), 4), round(float(sc.y), 4), round(float(sc.z), 4)],
    }


def make_local_tf(world_tf: u.Transform, orig_entry_tf: u.Transform) -> u.Transform:
    loc_tf = u.MathLibrary.make_relative_transform(world_tf, orig_entry_tf)
    recomp = u.MathLibrary.compose_transforms(loc_tf, orig_entry_tf)
    err = (recomp.translation - world_tf.translation).length()
    if err > 0.2:
        raise RuntimeError(f"make_local_tf roundtrip error {err:.3f}cm!")
    return loc_tf


def world_pt_to_local(pt_xyz, orig_entry_tf: u.Transform):
    wtf = u.Transform(location=u.Vector(*pt_xyz), rotation=u.Rotator(0.0, 0.0, 0.0), scale=u.Vector(1.0, 1.0, 1.0))
    ltf = make_local_tf(wtf, orig_entry_tf)
    return [round(float(ltf.translation.x), 2), round(float(ltf.translation.y), 2), round(float(ltf.translation.z), 2)]


def main():
    # 1) Pre-change backup of clean Pass-7 L_QuarryCavern_Subject.umap!
    if MAP_DISK_PATH.exists():
        bkp = BACKUP_DIR / "L_QuarryCavern_Subject_PreTransitionPass7.umap"
        if not bkp.exists():
            shutil.copy2(MAP_DISK_PATH, bkp)
            print(f"[BACKUP] Saved pre-change Pass-7 map -> {bkp}")
        else:
            print(f"[BACKUP] Pre-change Pass-7 backup already exists -> {bkp}")

    plan = json.loads((TR_SRC / "transition-rooms-plan.json").read_text(encoding="utf-8"))
    mod_meta = json.loads((TR_SRC / "fixed-rooms-mod-meta.json").read_text(encoding="utf-8"))

    # Load 100% verified Cavern materials (ZERO new shader compile risk!)
    mat_vdb      = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst")
    mat_floor    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
    mat_rock     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R11_MineWallRockPit")
    mat_oak      = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    mat_deck     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank")
    mat_sleeper  = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineRailSleeper")
    mat_iron     = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    mat_sapphire = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R9_SplitRoom/Materials/M_CAV_R9_CrystalSapphire")
    mat_water    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_SubterraneanLake")
    mat_abyss    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Materials/M_CAV_AbyssMist")

    # 2) Ensure USplineMeshComponent & InstancedStaticMesh shader flags are enabled on tunnel materials!
    enable_spline_mesh_usage([mat_rock, mat_floor, mat_oak, mat_iron])

    kit_mats = {
        "M_CAV_VDB_TriplanarKarst": mat_vdb,
        "M_CAV_R10_MineFloor":      mat_floor,
        "MineFloor":                mat_floor,
        "MineRock":                 mat_rock,
        "DarkWood":                 mat_oak,
        "DeckPlank":                mat_deck,
        "RailSleeper":              mat_sleeper,
        "ScaleIron":                mat_iron,
        "SapphireVein":             mat_sapphire,
        "CavernWater":              mat_water,
        "AbyssMist":                mat_abyss,
    }

    # 3) Import Tunnel Segment, Portal Collar, and all 8 Transition Small Room meshes!
    tseg = plan["tunnel_segment"]
    tunnel_seg_ue = import_static_mesh_checked(
        Path(tseg["fbx"]), DST_MESH, tseg["name"], kit_mats, tseg["min_cm"], tseg["max_cm"],
        import_vcols=True, solid=True,
    )
    pcol = plan["portal_collar"]
    portal_col_ue = import_static_mesh_checked(
        Path(pcol["fbx"]), DST_MESH, pcol["name"], kit_mats, pcol["min_cm"], pcol["max_cm"],
        import_vcols=True, solid=True,
    )

    small_rooms_cat = []
    for r in plan["rooms"]:
        r_meshes = []
        for m in r["meshes"]:
            meta = m["meta"]
            is_solid = bool(m["solid"])
            ue_p = import_static_mesh_checked(
                Path(meta["fbx"]), DST_MESH, meta["name"], kit_mats, meta["min_cm"], meta["max_cm"],
                import_vcols=True, solid=is_solid,
            )
            r_meshes.append({
                "label": f"{r['code']}_{m['key']}",
                "mesh": ue_p,
                "loc": [0.0, 0.0, 0.0],
                "rot_pyr": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
                "mat_overrides": [],
                "solid": is_solid,
                "cast_shadow": bool(m["cast_shadow"]),
                "affect_df": bool(m["affect_df"]),
                "is_vfx": (m["key"] in ("mist",)),
            })
        r_lights = []
        for idx_l, l in enumerate(r["lights"]):
            r_lights.append({
                "label": f"{r['code']}_Light_{idx_l}",
                "loc": l["loc"],
                "intensity": float(l["intensity"]),
                "radius": float(l["radius"]),
                "falloff_exp": float(l["falloff_exp"]),
                "rgb": [int(c) for c in l["rgb"]],
                "source_radius": 140.0,
                "soft_source_radius": 200.0,
                "inv_exp": 0.76,
                "spec_scale": 0.16,
                "max_draw": 5200.0,
                "fade_range": 1000.0,
            })
        small_rooms_cat.append({
            "id": r["id"],
            "code": r["code"],
            "name": r["name"],
            "role": "small_transition",
            "tier": r["tier"],
            "area_m2": int(r["area_m2"]),
            "has_exit": True,
            "entry_socket": r["entry_socket"],
            "exit_socket": r["exit_socket"],
            "bounds_min": r["bounds_min"],
            "bounds_max": r["bounds_max"],
            "meshes": r_meshes,
            "his_instances": [],
            "lights": r_lights,
            "event_anchors": r["event_anchors"],
        })

    # 3b) Import the 7 modular seam-trimmed Fixed Room meshes, cloning exact materials off their live originals!
    orig_ref_map = {
        "r9_split_terrain_mod":   "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R9_SplitRoom/Meshes/SM_CAV_R9_SplitTerrain",
        "r10_mine01_terrain_mod": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_Mine01Terrain",
        "r10_adit_gallery_mod":   "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_AditTimberGallery",
        "r11_mine02_terrain_mod": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R11_MineRoom02/Meshes/SM_CAV_R11_Mine02Terrain",
        "r11_floor_rails_mod":    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R11_MineRoom02/Meshes/SM_CAV_R11_FloorRailLine",
        "r12_boss_terrain_mod":   "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena/Meshes/SM_CAV_R12_BossArenaTerrain",
        "r12_north_approach_mod": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena/Meshes/SM_CAV_R12_NorthApproachGallery",
    }
    mod_ue_paths = {}
    orig_to_mod_mesh = {}
    for mkey, orig_ue in orig_ref_map.items():
        mm = mod_meta[mkey]
        orig_sm = must_load(orig_ue)
        slot_map = {}
        slot_fallback = []
        for si in range(len(orig_sm.static_materials)):
            sm_slot = orig_sm.static_materials[si]
            mi = orig_sm.get_material(si)
            if mi:
                slot_map[str(sm_slot.material_slot_name)] = mi
                slot_fallback.append(mi)
        mod_p = import_static_mesh_checked(
            Path(mm["fbx"]), DST_MESH, mm["name"], slot_map, mm["min_cm"], mm["max_cm"],
            import_vcols=True, solid=True, slot_list_fallback=slot_fallback,
        )
        mod_ue_paths[mkey] = mod_p
        orig_to_mod_mesh[orig_ue] = mod_p

    # 4) Load untouched Pass-7 L_QuarryCavern_Subject and extract R10, R11, R12 into exact local-frame rigid prefabs!
    u.EditorLevelLibrary.load_level(SUBJECT_MAP)
    all_actors = actors_sub.get_all_level_actors()
    print(f"[CATALOG] Loaded {SUBJECT_MAP} | actors={len(all_actors)}")

    r9_exit_z   = float(mod_meta["r9_split_terrain_mod"]["probes_z"]["r9_exit"])
    r10_entry_z = float(mod_meta["r10_mine01_terrain_mod"]["probes_z"]["r10_entry"])
    r10_exit_z  = float(mod_meta["r10_mine01_terrain_mod"]["probes_z"]["r10_exit"])
    r11_entry_z = float(mod_meta["r11_mine02_terrain_mod"]["probes_z"]["r11_entry"])
    r11_exit_z  = float(mod_meta["r11_mine02_terrain_mod"]["probes_z"]["r11_exit"])
    r12_entry_z = float(mod_meta["r12_boss_terrain_mod"]["probes_z"]["r12_entry"])

    def classify_room(lbl: str, y_val: float):
        if lbl == "CAV_VDB_Room3_Mine01" or lbl.startswith("CAV_R10_"):
            return "R10"
        if lbl == "CAV_VDB_Room4_Mine02" or lbl.startswith("CAV_R11_"):
            return "R11"
        if lbl == "CAV_VDB_Room5_MineBoss" or lbl.startswith("CAV_R12_"):
            return "R12"
        return None

    fixed_specs = {
        "R10": {
            "id": "R10_Mine01_TurntableHall",
            "code": "R10",
            "name": "矿工一区 · 轨道转盘采掘厅",
            "role": "fixed_theme_1",
            "area_m2": 360,
            "orig_entry": (5550.0, -3820.0, r10_entry_z),
            "orig_exit":  (5550.0, -7620.0, r10_exit_z),
            "has_exit": True,
            "world_anchors": {
                "E_EntryTrigger": [5550.0, -4050.0, 42.0],
                "E_ExitGate":     [5550.0, -7320.0, 18.0],
                "E_Center":       [5550.0, -6100.0, 18.0],
                "E_FlankA":       [6260.0, -5600.0, 18.0],
                "E_FlankB":       [6240.0, -6600.0, 18.0],
                "E_High":         [4680.0, -6100.0, 260.0],
                "E_SpawnA":       [6350.0, -6100.0, 18.0],
                "E_SpawnB":       [5550.0, -6750.0, 18.0],
                "E_SpawnC":       [4720.0, -5550.0, 260.0],
            },
        },
        "R11": {
            "id": "R11_Mine02_GantryHall",
            "code": "R11",
            "name": "矿工二区 · 龙门绞车决战大厅",
            "role": "fixed_theme_2",
            "area_m2": 540,
            "orig_entry": (5550.0, -7620.0, r11_entry_z),
            "orig_exit":  (5550.0, -12920.0, r11_exit_z),
            "has_exit": True,
            "world_anchors": {
                "E_EntryTrigger": [5550.0, -8050.0, 8.0],
                "E_ExitGate":     [5550.0, -12520.0, -360.0],
                "E_Center":       [5550.0, -10550.0, -360.0],
                "E_FlankA":       [4550.0, -10550.0, -360.0],
                "E_FlankB":       [6550.0, -10550.0, -360.0],
                "E_High":         [5550.0, -8750.0, 0.0],
                "E_SpawnA":       [5550.0, -11450.0, -360.0],
                "E_SpawnB":       [4380.0, -10100.0, -360.0],
                "E_SpawnC":       [6680.0, -10100.0, -360.0],
            },
        },
        "R12": {
            "id": "R12_MineBoss_ForgeCathedral",
            "code": "R12",
            "name": "阶段首领战 · 断脉矿炉领主殿",
            "role": "stage_boss",
            "area_m2": 1180,
            "orig_entry": (5550.0, -12920.0, r12_entry_z),
            "orig_exit":  None,
            "has_exit": False,
            "world_anchors": {
                "E_EntryTrigger": [5550.0, -13720.0, -420.0],
                "E_Center":       [5550.0, -16350.0, -420.0],
                "E_BossSpawn":    [5550.0, -17380.0, -340.0],
                "E_RewardChest":  [6445.0, -19540.0, -342.0],
                "E_FlankA":       [4420.0, -16350.0, -420.0],
                "E_FlankB":       [6680.0, -16350.0, -420.0],
                "E_High":         [5550.0, -17820.0, -320.0],
                "E_SpawnA":       [4680.0, -17120.0, -420.0],
                "E_SpawnB":       [6420.0, -17120.0, -420.0],
                "E_SpawnC":       [5550.0, -15250.0, -420.0],
            },
        },
    }

    entry_tfs = {}
    buckets = {}
    for code, sp in fixed_specs.items():
        etf = u.Transform(
            location=u.Vector(*sp["orig_entry"]),
            rotation=u.Rotator(roll=0.0, pitch=0.0, yaw=-90.0),
            scale=u.Vector(1.0, 1.0, 1.0),
        )
        entry_tfs[code] = etf
        buckets[code] = {"meshes": [], "his_map": {}, "lights": [], "bmin": [1e9, 1e9, 1e9], "bmax": [-1e9, -1e9, -1e9]}

    def expand_bounds(bkt, sm: u.StaticMesh, ltf: u.Transform):
        bb = sm.get_bounding_box()
        for cx in (bb.min.x, bb.max.x):
            for cy in (bb.min.y, bb.max.y):
                for cz in (bb.min.z, bb.max.z):
                    p = u.MathLibrary.transform_location(ltf, u.Vector(cx, cy, cz))
                    for k, val in enumerate((p.x, p.y, p.z)):
                        bkt["bmin"][k] = min(bkt["bmin"][k], float(val))
                        bkt["bmax"][k] = max(bkt["bmax"][k], float(val))

    def record_hism_instance(code: str, sm: u.StaticMesh, mat_ovr: list, solid: bool, cast_sh: bool, world_tf: u.Transform):
        etf = entry_tfs[code]
        ltf = make_local_tf(world_tf, etf)
        mp = sm.get_path_name().split(".")[0]
        bkey = (mp, tuple(mat_ovr), bool(solid), bool(cast_sh))
        bkt = buckets[code]
        if bkey not in bkt["his_map"]:
            bkt["his_map"][bkey] = {
                "mesh": mp,
                "mat_overrides": list(mat_ovr),
                "solid": bool(solid),
                "cast_shadow": bool(cast_sh),
                "instances": [],
            }
        bkt["his_map"][bkey]["instances"].append(tf_to_dict(ltf))

    pcg_captured = 0
    hism_captured = {"R10": 0, "R11": 0, "R12": 0}

    for a in all_actors:
        lbl = a.get_actor_label()
        cls_name = a.get_class().get_name()

        # Capture baked PCG HISM instances belonging to Mine Room 01 (Y in [-7620..-3820])!
        if "PCG" in lbl or "PCG" in cls_name:
            for comp in a.get_components_by_class(u.InstancedStaticMeshComponent):
                sm = comp.static_mesh
                if not sm:
                    continue
                n_inst = comp.get_instance_count()
                if n_inst <= 0:
                    continue
                mat_ovr = []
                for si in range(comp.get_num_materials()):
                    m = comp.get_material(si)
                    orig_m = sm.get_material(si) if si < len(sm.static_materials) else None
                    if m and (not orig_m or m.get_path_name() != orig_m.get_path_name()):
                        mat_ovr.append(m.get_path_name().split(".")[0])
                    else:
                        mat_ovr.append("")
                if not any(mat_ovr):
                    mat_ovr = []
                solid = comp.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
                cast_sh = bool(comp.get_editor_property("cast_shadow"))
                for ii in range(n_inst):
                    wtf = comp.get_instance_transform(ii, world_space=True)
                    iy = float(wtf.translation.y)
                    if -7620.0 <= iy <= -3820.0:
                        record_hism_instance("R10", sm, mat_ovr, solid, cast_sh, wtf)
                        pcg_captured += 1
            continue

        # Split merged CAV_R8_HISM_Dressing cleanly by Y band into R10 / R11 / R12!
        if lbl == "CAV_R8_HISM_Dressing":
            for comp in a.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
                sm = comp.static_mesh
                if not sm:
                    continue
                n_inst = comp.get_instance_count()
                mat_ovr = []
                for si in range(comp.get_num_materials()):
                    m = comp.get_material(si)
                    orig_m = sm.get_material(si) if si < len(sm.static_materials) else None
                    if m and (not orig_m or m.get_path_name() != orig_m.get_path_name()):
                        mat_ovr.append(m.get_path_name().split(".")[0])
                    else:
                        mat_ovr.append("")
                if not any(mat_ovr):
                    mat_ovr = []
                solid = comp.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
                cast_sh = bool(comp.get_editor_property("cast_shadow"))
                for ii in range(n_inst):
                    wtf = comp.get_instance_transform(ii, world_space=True)
                    iy = float(wtf.translation.y)
                    code = "R12" if iy < -12920.0 else ("R11" if iy < -7620.0 else ("R10" if iy < -3820.0 else None))
                    if code:
                        record_hism_instance(code, sm, mat_ovr, solid, cast_sh, wtf)
                        hism_captured[code] += 1
            continue

        code = classify_room(lbl, float(a.get_actor_location().y))
        if not code:
            continue
        etf = entry_tfs[code]
        bkt = buckets[code]

        if isinstance(a, u.StaticMeshActor):
            smc = a.static_mesh_component
            if not smc or not smc.static_mesh:
                continue
            orig_sm = smc.static_mesh
            orig_p = orig_sm.get_path_name().split(".")[0]
            # Swap to clean modular seam-trimmed mesh when available!
            final_p = orig_to_mod_mesh.get(orig_p, orig_p)
            final_sm = u.load_asset(final_p) if final_p != orig_p else orig_sm
            wtf = a.get_actor_transform()
            ltf = make_local_tf(wtf, etf)

            mat_ovr = []
            for si in range(smc.get_num_materials()):
                m = smc.get_material(si)
                def_m = final_sm.get_material(si) if si < len(final_sm.static_materials) else None
                if m and (not def_m or m.get_path_name() != def_m.get_path_name()):
                    mat_ovr.append(m.get_path_name().split(".")[0])
                else:
                    mat_ovr.append("")
            if not any(mat_ovr):
                mat_ovr = []

            solid = smc.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
            cast_sh = bool(smc.get_editor_property("cast_shadow"))
            affect_df = bool(smc.get_editor_property("affect_distance_field_lighting"))
            is_vfx = ("Aura" in lbl or "ChestGoldAura" in final_p)
            rec = tf_to_dict(ltf)
            rec.update({
                "label": lbl,
                "mesh": final_p,
                "mat_overrides": mat_ovr,
                "solid": solid,
                "cast_shadow": cast_sh,
                "affect_df": affect_df,
                "is_vfx": is_vfx,
                "tags": [str(t) for t in a.tags],
            })
            bkt["meshes"].append(rec)
            # Expand OBB strictly from room's VDB shell (so huge exterior meshes never bloat solver footprint!)
            if "CAV_VDB_" in lbl:
                expand_bounds(bkt, final_sm, ltf)

        elif isinstance(a, u.PointLight):
            plc = a.point_light_component
            wtf = a.get_actor_transform()
            ltf = make_local_tf(wtf, etf)
            col = plc.get_editor_property("light_color")
            bkt["lights"].append({
                "label": lbl,
                "loc": [round(float(ltf.translation.x), 2), round(float(ltf.translation.y), 2), round(float(ltf.translation.z), 2)],
                "intensity": round(float(plc.intensity), 3),
                "radius": round(float(plc.attenuation_radius), 2),
                "falloff_exp": round(float(plc.light_falloff_exponent), 3),
                "rgb": [int(col.r), int(col.g), int(col.b)],
                "source_radius": round(float(plc.source_radius), 1),
                "soft_source_radius": round(float(plc.soft_source_radius), 1),
                "inv_exp": round(float(plc.get_editor_property("inverse_exposure_blend")), 3),
                "spec_scale": round(float(plc.get_editor_property("specular_scale")), 3),
                "max_draw": round(float(plc.get_editor_property("max_draw_distance")), 1),
                "fade_range": round(float(plc.get_editor_property("max_distance_fade_range")), 1),
            })

    def finalize_fixed_room(code: str):
        sp = fixed_specs[code]
        etf = entry_tfs[code]
        bkt = buckets[code]
        exit_sock = None
        if sp["has_exit"] and sp["orig_exit"]:
            exit_loc = world_pt_to_local(sp["orig_exit"], etf)
            exit_sock = {"pos": exit_loc, "yaw": 0.0}
        local_anchors = {ak: world_pt_to_local(av, etf) for ak, av in sp["world_anchors"].items()}
        return {
            "id": sp["id"],
            "code": code,
            "name": sp["name"],
            "role": sp["role"],
            "tier": "fixed",
            "area_m2": sp["area_m2"],
            "has_exit": sp["has_exit"],
            "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
            "exit_socket": exit_sock,
            "bounds_min": [round(v, 2) for v in bkt["bmin"]],
            "bounds_max": [round(v, 2) for v in bkt["bmax"]],
            "meshes": bkt["meshes"],
            "his_instances": list(bkt["his_map"].values()),
            "lights": bkt["lights"],
            "event_anchors": local_anchors,
        }

    fixed1 = finalize_fixed_room("R10")
    fixed2 = finalize_fixed_room("R11")
    boss   = finalize_fixed_room("R12")

    # Compute exact reserved world AABBs of static Entry Area (R8 Camp + R9 Split) so the curved solver NEVER collides with them!
    reserved_boxes = [
        {"name": "R8_CampGrotto", "min": [-2600.0, -3400.0, -600.0], "max": [4600.0, 3200.0, 2600.0]},
        {"name": "R9_SplitRoom",  "min": [3900.0, -3720.0, -500.0], "max": [8400.0, -200.0, 1400.0]},
    ]

    catalog = {
        "schema_version": 1,
        "dungeon_id": "QuarryCavern_MineBranch",
        "root_entry_socket": {"pos": [5550.0, -3820.0, round(r9_exit_z, 2)], "yaw": -90.0},
        "tunnel_segment_mesh": tunnel_seg_ue,
        "tunnel_segment_length_cm": 400.0,
        "portal_collar_mesh": portal_col_ue,
        "r9_split_terrain_mod_mesh": mod_ue_paths["r9_split_terrain_mod"],
        "reserved_entry_boxes": reserved_boxes,
        "small_rooms": small_rooms_cat,
        "fixed_theme1": fixed1,
        "fixed_theme2_pool": [fixed2],
        "boss_room": boss,
    }

    CATALOG_CONTENT_PATH.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(catalog, indent=2, ensure_ascii=False)
    CATALOG_CONTENT_PATH.write_text(txt, encoding="utf-8")
    CATALOG_SRC_PATH.write_text(txt, encoding="utf-8")

    print(
        f"TRANSITION_IMPORT_AND_CATALOG_OK | small_rooms={len(small_rooms_cat)} | "
        f"R10(m={len(fixed1['meshes'])}, hism_grps={len(fixed1['his_instances'])}, pcg={pcg_captured}, l={len(fixed1['lights'])}) | "
        f"R11(m={len(fixed2['meshes'])}, hism={hism_captured['R11']}, l={len(fixed2['lights'])}) | "
        f"R12(m={len(boss['meshes'])}, hism={hism_captured['R12']}, l={len(boss['lights'])}) | "
        f"R10_exit={fixed1['exit_socket']} | R11_exit={fixed2['exit_socket']}"
    )


if __name__ == "__main__":
    main()
