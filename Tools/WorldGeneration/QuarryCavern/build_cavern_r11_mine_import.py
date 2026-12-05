"""UE 5.8 Headless Importer for Mine Room 02 V2 (R11_MineRoom02):
  - Imports SM_CAV_R11_Mine02Terrain (Non-Nanite M_CAV_R10_MineFloor for full 2K POM ground displacement)
  - Imports all 9 sculptural hero & architectural FBX kits from r11-mine-room02-plan.json
  - Reuses 100% verified zero-error Mine Room 01 master materials (0 new shaders!):
      DarkWood   -> M_CAV_R10_MineWeatheredOak
      ScaleIron  -> MI_DarkForgedIron
      MineRock   -> MI_CAV_R10_MineWallRock
      QuixelRope -> MI_CAV_Quixel_Rope
  - Enforces CTF_USE_COMPLEX_AS_SIMPLE exact triangle collision & <= 1.5 cm Blender-to-UE bounds assert!
"""
import json
from pathlib import Path
import unreal as u

R11_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R11_MineRoom02")
R11_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R11_MineRoom02/Meshes"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def import_static_mesh_checked(fbx_path: Path, dst_dir: str, asset_name: str, mat_map: dict,
                               expected_min, expected_max, import_vcols=False, enable_nanite=False):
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
    sm_data.build_nanite = bool(enable_nanite)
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
    # Enable collision on EVERY LOD 0 material section (prevents any multi-slot beam/deck/railing section losing physics!)
    n_sec = sm.get_num_sections(0) if hasattr(sm, "get_num_sections") else len(sm.static_materials)
    for si in range(n_sec):
        try:
            mesh_sub.enable_section_collision(sm, 0, si, True)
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
    print(f"[MESH-R11] {asset_name} | UE={ue_min}..{ue_max} | delta={err:.2f}cm | slots={len(sm.static_materials)}")
    if err > 1.5:
        raise RuntimeError(f"Bounds mismatch on {asset_name}: UE={ue_min}..{ue_max} vs Blender={expected_min}..{expected_max} (err={err:.2f}cm)")
    return sm.get_path_name()


def main():
    plan = json.loads((R11_SRC / "r11-mine-room02-plan.json").read_text(encoding="utf-8"))

    # 100% Unified Second-Dev Zero-Error Mine Materials (reused directly from Mine Room 01 + R11 Pit Rock!)
    mat_floor   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
    mat_oak     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    mat_deck    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank")
    mat_sleeper = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineRailSleeper")
    mat_iron    = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    mat_rock    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R11_MineWallRockPit")
    mat_rope    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_Quixel_Rope")

    kit_mats = {
        "DarkWood":    mat_oak,
        "DeckPlank":   mat_deck,
        "RailSleeper": mat_sleeper,
        "ScaleIron":   mat_iron,
        "MineRock":    mat_rock,
        "QuixelRope":  mat_rope,
    }

    tb = plan["terrain_bounds"]
    terr_ue = import_static_mesh_checked(
        Path(plan["terrain_fbx"]), R11_MESH, "SM_CAV_R11_Mine02Terrain",
        {"M_CAV_R10_MineFloor": mat_floor}, tb["min_cm"], tb["max_cm"],
        import_vcols=True, enable_nanite=False,
    )

    kits_ue = {}
    for kkey, meta in plan["kit_metas"].items():
        kits_ue[kkey] = import_static_mesh_checked(
            Path(meta["fbx"]), R11_MESH, meta["name"],
            kit_mats, meta["min_cm"], meta["max_cm"],
            import_vcols=True, enable_nanite=False,
        )

    cat = {
        "batch": "QuarryCavern-R11-MineRoom02-WideGantryArena",
        "terrain_mesh": terr_ue,
        "kit_meshes": kits_ue,
    }
    out_path = R11_SRC / "r11-mine-room02-assets-catalog.json"
    out_path.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MINE_ROOM02_IMPORT_OK -> {out_path}")


if __name__ == "__main__":
    main()
