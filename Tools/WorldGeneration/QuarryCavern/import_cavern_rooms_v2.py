"""UE 5.8 Headless Importer for White Cliffs Quarry Cavern V2 AAA Transition Small Rooms (M1..M8).

Imports all 26 upgraded V2 room FBXs (8x {Shell, Terrain, Kit} + M3_Water + M4_AbyssMist) from
F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/RoomsV2/
into /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/ with
CTF_USE_COMPLEX_AS_SIMPLE, double_sided_geometry=True, and exact R10/R11/R12 AAA materials,
then updates `small_rooms` (including all grounded Quixel HISM prop instances, updated bounds,
and calibrated lights) inside BOTH mine_cavern_catalog.json copies!
"""
import json
from pathlib import Path
import unreal as u

TR_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms")
V2_PLAN_PATH = TR_SRC / "RoomsV2" / "transition-rooms-v2-plan.json"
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
    v2_plan = json.loads(V2_PLAN_PATH.read_text(encoding="utf-8"))

    mat_vdb     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst")
    mat_floor   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
    mat_rock    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock")
    mat_oak     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    mat_deck    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank")
    mat_sleeper = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineRailSleeper")
    mat_iron    = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    mat_water   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_SubterraneanLake")
    mat_abyss   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Materials/M_CAV_AbyssMist")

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
        "AbyssMist":                mat_abyss,
    }

    small_rooms_cat = []
    for r in v2_plan["rooms"]:
        code = r["code"]
        mesh_items = []
        for m in r["meshes"]:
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
                "tags": [f"SmallRoom.{code}"],
            })

        lights = []
        for li, ld in enumerate(r.get("lights", [])):
            lights.append({
                "label": f"{code}_Light_{li}",
                "loc": ld["loc"],
                "intensity": ld["intensity"],
                "radius": ld["radius"],
                "falloff_exp": ld["falloff_exp"],
                "rgb": ld["rgb"],
                "source_radius": 140.0,
                "soft_source_radius": 200.0,
                "inv_exp": 0.76,
                "spec_scale": 0.16,
                "max_draw": 5200.0,
                "fade_range": 1000.0,
            })

        small_rooms_cat.append({
            "id": r["id"],
            "code": code,
            "name": r["name"],
            "role": "small_transition",
            "tier": r["tier"],
            "area_m2": r["area_m2"],
            "has_exit": True,
            "entry_socket": r["entry_socket"],
            "exit_socket": r["exit_socket"],
            "bounds_min": r["bounds_min"],
            "bounds_max": r["bounds_max"],
            "meshes": mesh_items,
            "his_instances": r.get("his_instances", []),
            "lights": lights,
            "event_anchors": r["event_anchors"],
        })
        n_props = sum(len(g.get("instances", [])) for g in r.get("his_instances", []))
        print(f"[IMPORT-ROOM-V2] {code} ({r['name']}) | meshes={len(mesh_items)} hisms={len(r.get('his_instances', []))} ({n_props} props) lights={len(lights)}")

    cat = json.loads(CATALOG_CONTENT_PATH.read_text(encoding="utf-8"))
    cat["small_rooms"] = small_rooms_cat
    out_str = json.dumps(cat, indent=2, ensure_ascii=False)
    CATALOG_CONTENT_PATH.write_text(out_str, encoding="utf-8")
    CATALOG_SRC_PATH.write_text(out_str, encoding="utf-8")
    print(f"ROOMS_V2_IMPORT_OK | small_rooms={len(small_rooms_cat)} | catalog={CATALOG_CONTENT_PATH}")


if __name__ == "__main__":
    main()
