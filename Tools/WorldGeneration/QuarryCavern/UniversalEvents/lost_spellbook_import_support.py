"""Material and FBX helpers from the mine shrine importer, without its authoring entry point."""
from pathlib import Path
import unreal as u

DST_MAT  = "/Game/Dungeons/UniversalEvents/MineEvents/Materials"
DST_MESH = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes"

REUSED_MATS = {
    "blue_cry":   "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_OreSpiderCrystal_Outcrop",
    "host_rock":  "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock",
    "mine_floor": "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor",
}

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed       = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = lib.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def make_or_replace_material(pkg_dir: str, name: str, nanite: bool = True):
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    mat.set_editor_property("used_with_nanite", bool(nanite))
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    return mat


def node(mat, cls, x, y, **props):
    n = ed.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(src, dst, dst_pin: str = "", src_pin: str = ""):
    if not ed.connect_material_expressions(src, src_pin, dst, dst_pin):
        raise RuntimeError(f"Wire failed {src_pin} -> {dst_pin}")


def compile_and_save(mat):
    err = ed.recompile_material(mat)
    if err:
        raise RuntimeError(f"SM6 compile FAILED on {mat.get_path_name()}: {err}")
    assert lib.save_loaded_asset(mat, False), f"Failed saving {mat.get_path_name()}"
    print(f"  [MAT-OK] {mat.get_path_name()}", flush=True)


def import_mesh(fbx_path: Path, asset_name: str, slot_map: dict, nanite: bool, convex_hulls: int, replace_vc: bool):
    lib.make_directory(DST_MESH)
    pkg = f"{DST_MESH}/{asset_name}"

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sopt = opts.static_mesh_import_data
    sopt.combine_meshes = True
    sopt.auto_generate_collision = False
    sopt.generate_lightmap_u_vs = False
    sopt.remove_degenerates = True
    sopt.build_nanite = bool(nanite)
    sopt.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    if replace_vc:
        sopt.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    task.options = opts

    tools.import_asset_tasks([task])
    sm = lib.load_asset(pkg)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {pkg}")

    bound = []
    for idx, smat in enumerate(sm.static_materials):
        sn = str(smat.material_slot_name).split(".")[0]
        target = slot_map.get(sn) or slot_map.get("*")
        if target:
            sm.set_material(idx, target)
            bound.append(f"{sn}={target.get_name()}")
        else:
            bound.append(f"{sn}=UNBOUND")

    sm_sub = mesh_sub or u.new_object(u.StaticMeshEditorSubsystem)
    if sm_sub is not None and hasattr(sm_sub, "get_lod_build_settings"):
        lbs = sm_sub.get_lod_build_settings(sm, 0)
        lbs.use_full_precision_u_vs = True
        lbs.recompute_normals = False
        lbs.recompute_tangents = True
        sm_sub.set_lod_build_settings(sm, 0, lbs)

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = bool(nanite)
    if nanite:
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 0.08
    sm.set_editor_property("nanite_settings", ns)
    if nanite and hasattr(u, "PlazaInstanceTools"):
        u.PlazaInstanceTools.build_nanite_data(sm)

    if convex_hulls > 0 and sm_sub is not None:
        sm_sub.remove_collisions(sm)
        sm_sub.set_convex_decomposition_collisions(sm, convex_hulls, 16, 50000)
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    elif sm_sub is not None:
        sm_sub.remove_collisions(sm)

    assert lib.save_loaded_asset(sm, False), f"Failed saving {pkg}"

    b = sm.get_bounding_box()
    sz = [round(b.max.x - b.min.x, 2), round(b.max.y - b.min.y, 2), round(b.max.z - b.min.z, 2)]
    mn = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
    mx = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
    print(f"  [MESH-OK] {asset_name} | tris={sm.get_num_triangles(0):,} nanite={nanite} hulls={convex_hulls} size={sz} slots={bound}", flush=True)
    return pkg, sz, mn, mx
