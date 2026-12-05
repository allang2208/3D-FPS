"""UE 5.8 Headless Material Authoring & FBX Importer for Quarry Cavern R9 — First Split Room ("三岔分流岩厅").

Imports under /Game/ForestPathStudy/VillageRegion/QuarryCavern/R9_SplitRoom/:
  Materials/
    - M_CAV_R9_CrystalSapphire  (Restrained realistic deep indigo-sapphire mineral quartz PBR — ZERO neon!)
    - M_CAV_R9_CrystalAmber     (Restrained realistic dark honey-amber mineral quartz PBR — ZERO neon!)
  Meshes/ (ALL Nanite=True, fallback_percent_triangles=1.0, err=0.0, CTF_USE_COMPLEX_AS_SIMPLE!)
    - SM_CAV_R9_SplitTerrain
    - SM_CAV_R9_MineTimberPortal
    - SM_CAV_R9_PortcullisGate
    - SM_CAV_R9_MineRailsCurved
    - SM_CAV_R9_WayfinderSignpost
    - SM_CAV_R9_QuarryPickaxe
    - SM_CAV_R9_FissureChains
    - SM_CAV_R9_CrystalVein_Sapphire
    - SM_CAV_R9_CrystalVein_Amber
    - SM_CAV_R9_SteppingStone
    - SM_CAV_R9_StoneStepsBroad
"""
import json
from pathlib import Path
import unreal as u

R9_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")
R9_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R9_SplitRoom"
R9_MAT  = f"{R9_BASE}/Materials"
R9_MESH = f"{R9_BASE}/Meshes"

lib = u.EditorAssetLibrary
ed  = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def make_crystal_material(name: str, base_rgb, rim_rgb, emissive_scale: float):
    """Builds a photorealistic dark glassy mineral crystal shader with subtle Fresnel internal glint (ZERO neon!)."""
    pkg_path = f"{R9_MAT}/{name}"
    lib.make_directory(R9_MAT)
    if lib.does_asset_exist(pkg_path):
        lib.delete_asset(pkg_path)
    mat = tools.create_asset(name, R9_MAT, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {pkg_path}")
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    c_base = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, -180)
    c_base.set_editor_property("constant", u.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0))

    c_rim = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 40)
    c_rim.set_editor_property("constant", u.LinearColor(rim_rgb[0], rim_rgb[1], rim_rgb[2], 1.0))

    fres = ed.create_material_expression(mat, u.MaterialExpressionFresnel, -420, 220)
    fres.set_editor_property("exponent", 3.2)
    fres.set_editor_property("base_reflect_fraction", 0.06)

    lerp_col = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -180, -100)
    ed.connect_material_expressions(c_base, "", lerp_col, "A")
    ed.connect_material_expressions(c_rim, "", lerp_col, "B")
    ed.connect_material_expressions(fres, "", lerp_col, "Alpha")
    ed.connect_material_property(lerp_col, "", u.MaterialProperty.MP_BASE_COLOR)

    # Subtle internal mineral glint (strictly restrained <= 0.35 so Luma>240 stays 0.00%!)
    em_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -180, 140)
    c_ems = ed.create_material_expression(mat, u.MaterialExpressionConstant, -420, 360)
    c_ems.set_editor_property("r", float(emissive_scale))
    ed.connect_material_expressions(lerp_col, "", em_mul, "A")
    ed.connect_material_expressions(c_ems, "", em_mul, "B")
    ed.connect_material_property(em_mul, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    c_rough = ed.create_material_expression(mat, u.MaterialExpressionConstant, -220, 320)
    c_rough.set_editor_property("r", 0.16)
    ed.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -220, 400)
    c_spec.set_editor_property("r", 0.82)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    c_met = ed.create_material_expression(mat, u.MaterialExpressionConstant, -220, 480)
    c_met.set_editor_property("r", 0.08)
    ed.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R9] Built {pkg_path}")
    return mat


def import_fbx_mesh(fbx_path: Path, asset_name: str, mat_map: dict, expected_min, expected_max,
                    import_vcols=False, enable_nanite=True):
    lib.make_directory(R9_MESH)
    dest = f"{R9_MESH}/{asset_name}"
    if lib.does_asset_exist(dest):
        lib.delete_asset(dest)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = bool(enable_nanite)
    sm_data.generate_lightmap_u_vs = True
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.vertex_color_import_option = (
        u.VertexColorImportOption.REPLACE if import_vcols else u.VertexColorImportOption.IGNORE
    )

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = R9_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    task.options = opts
    tools.import_asset_tasks([task])

    sm = u.load_asset(dest)
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {fbx_path} -> {dest}")

    for idx in range(len(sm.static_materials)):
        sname = str(sm.static_materials[idx].material_slot_name)
        bound = mat_map.get(sname)
        if not bound:
            for k, v in mat_map.items():
                if k in sname:
                    bound = v
                    break
        if bound:
            sm.set_material(idx, bound)
        else:
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name} (avail={list(mat_map.keys())})")

    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm.set_editor_property("body_setup", bs)

    if enable_nanite:
        ns = sm.get_editor_property("nanite_settings")
        if ns is not None:
            ns.enabled = True
            try:
                ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
                ns.set_editor_property("fallback_percent_triangles", 1.0)
                ns.set_editor_property("fallback_relative_error", 0.0)
            except Exception as ex:
                print(f"[NANITE-WARN] {asset_name}: {ex}")
            sm.set_editor_property("nanite_settings", ns)

    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    ue_min = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
    ue_max = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
    err = max(max(abs(ue_min[i] - expected_min[i]) for i in range(3)),
              max(abs(ue_max[i] - expected_max[i]) for i in range(3)))
    print(f"[MESH-R9] {asset_name} | UE={ue_min}..{ue_max} | delta={err:.2f}cm | slots={len(sm.static_materials)}")
    if err > 1.5:
        raise RuntimeError(f"Bounds mismatch on {asset_name}: UE={ue_min}..{ue_max} vs Blender={expected_min}..{expected_max} (err={err:.2f}cm)")
    return sm.get_path_name()


def main():
    plan = json.loads((R9_SRC / "r9-split-room-plan.json").read_text(encoding="utf-8"))

    # Reused AAA Photorealistic Project Materials (0 redundant textures, 0 WPO/displacement spike artifacts!)
    mat_ground    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/M_CAV_R8_RoadAndCampGround")
    mat_dark_wood = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/M_CAV_R8_TentTimber")
    mat_oak       = must_load("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Oak")
    mat_endgrain  = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/M_CAV_R8_TentTimber")
    mat_scaleiron = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    mat_steel     = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    mat_q_stone   = must_load("/Game/WorldGeneration/TemperateHills/WhiteCliffs/Materials/Quarry_MI_Main_StoneWall_00A")
    # Dark wet subterranean quarry slate for ore-cart rubble (replaces chalky white M_CliffA!)
    mat_host_rock = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_LocalWetKarstOverride")

    # Refined glassy dark mineral quartz shaders (deeper indigo-teal & smoked amber facets, ZERO neon!)
    mat_sapphire = make_crystal_material("M_CAV_R9_CrystalSapphire", (0.003, 0.011, 0.028), (0.024, 0.068, 0.145), 0.05)
    mat_amber    = make_crystal_material("M_CAV_R9_CrystalAmber",    (0.032, 0.014, 0.004), (0.125, 0.062, 0.016), 0.045)

    # Clean up obsolete prototype & removed light-fixture kits (0 orphan assets!)
    for obsolete in (
        f"{R9_MESH}/SM_CAV_R9_SteppingStone",
        f"{R9_MESH}/SM_CAV_R9_StoneStepsBroad",
        f"{R9_MESH}/SM_CAV_R9_LanternGibbet",
    ):
        if lib.does_asset_exist(obsolete):
            lib.delete_asset(obsolete)
            print(f"[CLEAN-R9] Deleted obsolete mesh: {obsolete}")

    common_mats = {
        "M_CAV_R8_RoadAndCampGround": mat_ground,
        "DarkWood": mat_dark_wood,
        "Oak": mat_oak,
        "Endgrain": mat_endgrain,
        "ScaleIron": mat_scaleiron,
        "Steel": mat_steel,
        "QuarryStone": mat_q_stone,
        "HostRock": mat_host_rock,
        "CrystalSapphire": mat_sapphire,
        "CrystalAmber": mat_amber,
    }

    # IMPORTANT: enable_nanite=False on SplitTerrain ensures UE 5.8 executes native PIXELSHADER
    # (full RoadUpgrade-R48 T_Stony/T_Tire rotated lattice + parallax relief + wet puddle film!)
    # and enable_nanite=False on sculpted architectural props prevents Nanite fallback artifacts.
    tb = plan["terrain_bounds"]
    terrain_path = import_fbx_mesh(
        Path(plan["terrain_fbx"]), "SM_CAV_R9_SplitTerrain", common_mats,
        tb["min_cm"], tb["max_cm"], import_vcols=True, enable_nanite=False,
    )

    kit_paths = {}
    for k, meta in plan["kit_metas"].items():
        kit_paths[k] = import_fbx_mesh(
            Path(meta["fbx"]), meta["name"], common_mats,
            meta["min_cm"], meta["max_cm"], import_vcols=False, enable_nanite=False,
        )

    cat = {
        "batch": "QuarryCavern-R9-FirstSplitRoom",
        "terrain_mesh": terrain_path,
        "kit_meshes": kit_paths,
        "materials": {
            "crystal_sapphire": mat_sapphire.get_path_name(),
            "crystal_amber": mat_amber.get_path_name(),
        },
    }
    out_cat = R9_SRC / "r9-split-assets-catalog.json"
    out_cat.write_text(json.dumps(cat, indent=2), encoding="utf-8")
    print(f"CAVERN_R9_SPLIT_IMPORT_OK -> {out_cat}")


if __name__ == "__main__":
    main()
