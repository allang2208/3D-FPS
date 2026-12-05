"""UE 5.8 Headless Importer for White Cliffs Quarry Cavern V2 OpenVDB + 2K Heightmap Curved Tunnels
(T01..T10), Organic V2 Portal Socket Arch, and Skirt-Tapered Fixed Room Terrains (R9..R12).

Imports all 36 FBX assets into /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/
with CTF_USE_COMPLEX_AS_SIMPLE, double_sided_geometry=True, exact M_CAV_VDB_TriplanarKarst &
M_CAV_R10_MineFloor material binding (100% continuous with R8..R12 & M1..M8!), and writes the
normalized `tunnel_modules` array into BOTH D:/FPS3D/FPSGAME/Content/ColdSteelData/mine_cavern_catalog.json
and F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/mine_cavern_catalog.json.
"""
import json
from pathlib import Path
import unreal as u

TR_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms")
TUN_PLAN_PATH = TR_SRC / "Tunnels" / "vdb-tunnels-plan.json"
MOD_META_PATH = TR_SRC / "fixed-rooms-mod-meta.json"
DST_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"

CATALOG_CONTENT_PATH = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/mine_cavern_catalog.json")
CATALOG_SRC_PATH     = TR_SRC / "mine_cavern_catalog.json"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def import_mesh(fbx_path: Path, asset_name: str, mat_map: dict, expected_min=None, expected_max=None, solid=True):
    lib.make_directory(DST_MESH)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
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
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = u.load_asset(f"{DST_MESH}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {asset_name} from {fbx_path}")

    for idx in range(len(sm.static_materials)):
        sname = str(sm.static_materials[idx].material_slot_name)
        bound = mat_map.get(sname)
        if bound is None:
            for k, v in mat_map.items():
                if k in sname:
                    bound = v
                    break
        if bound is not None:
            sm.set_material(idx, bound)
        else:
            print(f"[WARN] Unmatched slot '{sname}' on {asset_name}")

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if bs is not None:
        bs.set_editor_property(
            "collision_trace_flag",
            u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if solid else u.CollisionTraceFlag.CTF_USE_DEFAULT,
        )
        bs.set_editor_property("double_sided_geometry", bool(solid))
    for sec in range(len(sm.static_materials)):
        try:
            mesh_sub.enable_section_collision(sm, bool(solid), 0, sec)
        except Exception:
            pass
    lib.save_loaded_asset(sm, False)

    if expected_min is not None and expected_max is not None:
        b = sm.get_bounding_box()
        ue_min = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
        ue_max = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
        err = max(max(abs(ue_min[i] - expected_min[i]) for i in range(3)),
                  max(abs(ue_max[i] - expected_max[i]) for i in range(3)))
        if err > 2.0:
            raise RuntimeError(f"Bounds mismatch on {asset_name}: UE={ue_min}..{ue_max} vs Blender={expected_min}..{expected_max} (err={err:.2f}cm)")
    return sm.get_path_name().split(".")[0]


def main():
    tun_plan = json.loads(TUN_PLAN_PATH.read_text(encoding="utf-8"))
    mod_meta = json.loads(MOD_META_PATH.read_text(encoding="utf-8"))

    # Exact same world-space Cavern materials as R8..R12 & M1..M8 -> ZERO seam break!
    mat_vdb     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst")
    mat_floor   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
    mat_rock    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock")
    mat_oak     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    mat_deck    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank")
    mat_sleeper = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineRailSleeper")
    mat_iron    = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    mat_water   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_SubterraneanLake")

    mat_map = {
        "M_CAV_VDB_TriplanarKarst": mat_vdb,
        "M_CAV_R10_MineFloor":      mat_floor,
        "MineFloor":                mat_floor,
        "MineRock":                 mat_rock,
        "DarkWood":                 mat_oak,
        "DeckPlank":                mat_deck,
        "RailSleeper":              mat_sleeper,
        "ScaleIron":                mat_iron,
        "CavernWater":              mat_water,
    }

    # 1) Re-import organic V2 Portal Arch Collar (ZERO floor threshold slab!)
    pc = tun_plan["portal_collar"]
    portal_ue = import_mesh(Path(pc["fbx"]), pc["name"], mat_map, pc["min_cm"], pc["max_cm"], solid=True)
    print(f"[IMPORT-V2] Portal Collar -> {portal_ue}")

    # 1B) Import all 5 Unified Flared-Root Triplanar Karst Stalactites & Stalagmites (M_CAV_VDB_TriplanarKarst!)
    for kf in tun_plan.get("karst_formations", []):
        kf_ue = import_mesh(Path(kf["fbx"]), kf["name"], mat_map, kf["min_cm"], kf["max_cm"], solid=bool(kf.get("solid", False)))
        print(f"[IMPORT-V2] Karst Formation ({'solid' if kf.get('solid') else 'no-col'}) -> {kf_ue}")

    # 1C) Enforce solid Complex-As-Simple Chaos collision on SM_CAV_R9_QuarryPickaxe globally!
    pick_sm = u.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R9_SplitRoom/Meshes/SM_CAV_R9_QuarryPickaxe")
    if pick_sm and isinstance(pick_sm, u.StaticMesh):
        bs = pick_sm.get_editor_property("body_setup")
        if bs is None:
            pick_sm.create_body_setup()
            bs = pick_sm.get_editor_property("body_setup")
        if bs is not None:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            bs.set_editor_property("double_sided_geometry", True)
            pick_sm.set_editor_property("body_setup", bs)
        for sec in range(len(pick_sm.static_materials)):
            try:
                mesh_sub.enable_section_collision(pick_sm, True, 0, sec)
            except Exception:
                pass
        try:
            pick_sm.post_edit_change()
        except Exception:
            pass
        lib.save_loaded_asset(pick_sm, False)
        print("[IMPORT-V2] Enabled Complex-As-Simple solid collision on SM_CAV_R9_QuarryPickaxe")

    # 2) Re-import 4 skirt-tapered fixed-room terrains (R9/R10/R11/R12) preserving exact existing material slots!
    for key in ("r9_split_terrain_mod", "r10_mine01_terrain_mod", "r11_mine02_terrain_mod", "r12_boss_terrain_mod"):
        mm = mod_meta[key]
        existing = u.load_asset(f"{DST_MESH}/{mm['name']}")
        saved_mats = {}
        if existing and isinstance(existing, u.StaticMesh):
            for si in range(len(existing.static_materials)):
                saved_mats[str(existing.static_materials[si].material_slot_name)] = existing.get_material(si)
        merged_map = dict(mat_map)
        merged_map.update({k: v for k, v in saved_mats.items() if v is not None})
        ue_p = import_mesh(Path(mm["fbx"]), mm["name"], merged_map, mm["min_cm"], mm["max_cm"], solid=True)
        print(f"[IMPORT-V2] Skirt-tapered Fixed Terrain -> {ue_p}")

    # 3) Import all 10 Monolithic OpenVDB + 2K Heightmap Curved Tunnels (T01..T10)!
    tunnel_modules_cat = []
    for t in tun_plan["tunnels"]:
        code = t["code"]
        mesh_items = []
        for m in t["meshes"]:
            meta = m["meta"]
            is_solid = bool(m.get("solid", True))
            ue_p = import_mesh(
                Path(meta["fbx"]), meta["name"], mat_map,
                meta.get("min_cm"), meta.get("max_cm"), solid=is_solid,
            )
            mesh_items.append({
                "label": f"{code}_{m['key']}",
                "mesh": ue_p,
                "loc": [0.0, 0.0, 0.0],
                "rot_pyr": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
                "solid": is_solid,
                "cast_shadow": bool(m.get("cast_shadow", is_solid)),
                "affect_df": bool(m.get("affect_df", is_solid)),
                "is_vfx": (not is_solid),
                "mat_overrides": [],
            })

        his_groups = []
        for hg in t.get("hisms", []):
            insts = []
            for ins in hg.get("instances", []):
                insts.append({
                    "loc": ins["loc"],
                    "rot_pyr": ins.get("rot_pyr") or ins.get("rot") or [0.0, 0.0, 0.0],
                    "scale": ins.get("scale", [1.0, 1.0, 1.0]),
                })
            ovrs = [hg["mat_override"]] if hg.get("mat_override") else []
            his_groups.append({
                "mesh": hg["mesh"],
                "mat_overrides": ovrs,
                "solid": bool(hg.get("solid", False)),
                "cast_shadow": False,
                "instances": insts,
            })

        tunnel_modules_cat.append({
            "code": code,
            "name": t["name"],
            "archetype": t["archetype"],
            "arc_len_cm": t["arc_len_cm"],
            "min_radius_cm": t["min_radius_cm"],
            "max_slope_deg": t["max_slope_deg"],
            "entry_socket": t["entry_socket"],
            "exit_socket": t["exit_socket"],
            "obb_segments": t["obb_segments"],
            "meshes": mesh_items,
            "his_instances": his_groups,
            "lights": t["lights"],
            "qa_cam": t["qa_cam"],
            "sample_pts": t["sample_pts"],
        })
        print(f"[IMPORT-V2] Tunnel {code} ({t['archetype']}) | meshes={len(mesh_items)} hisms={len(his_groups)} lights={len(t['lights'])}")

    # 4) Patch `tunnel_modules`, updated `portal_collar_mesh`, and R10 entry-throat moody fill into BOTH catalog JSONs!
    cat = json.loads(CATALOG_CONTENT_PATH.read_text(encoding="utf-8"))
    cat["portal_collar_mesh"] = portal_ue
    cat["tunnel_modules"] = tunnel_modules_cat
    if "fixed_theme1" in cat and isinstance(cat["fixed_theme1"].get("lights"), list):
        r10_lights = [l for l in cat["fixed_theme1"]["lights"] if l.get("label") != "CAV_R10_Bounce_EntryThroat"]
        r10_lights.insert(0, {
            "label": "CAV_R10_Bounce_EntryThroat",
            "loc": [220.0, 0.0, 235.0],
            "intensity": 18.0,
            "radius": 1320.0,
            "falloff_exp": 6.2,
            "rgb": [204, 174, 138],
            "source_radius": 145.0,
            "soft_source_radius": 210.0,
            "inv_exp": 0.76,
            "spec_scale": 0.16,
            "max_draw": 4800.0,
            "fade_range": 950.0,
        })
        cat["fixed_theme1"]["lights"] = r10_lights
    out_str = json.dumps(cat, indent=2, ensure_ascii=False)
    CATALOG_CONTENT_PATH.write_text(out_str, encoding="utf-8")
    CATALOG_SRC_PATH.write_text(out_str, encoding="utf-8")
    print(f"VDB_TUNNELS_IMPORT_OK | modules={len(tunnel_modules_cat)} | catalog={CATALOG_CONTENT_PATH}")


if __name__ == "__main__":
    main()
