"""Import & verify Bespoke Tailoring Workbench (V1_20261204) in an isolated UE 5.8 host,
render 6-angle real D3D12 QA screenshots, and write the asset receipt.

Designed to run inside a clean no-Game-DLL UE 5.8 host on F: so there are ZERO
Windows file-sharing conflicts even while the main FPSGAME UnrealEditor.exe is open.

Creates /Game/Building/TailoringWorkbench20261204/:
  Textures/  -> 18 PBR textures (Wood, CuttingMat, Metal, Fabrics, Accents, ClothSurface)
  Materials/ -> M_TW_{Wood,CuttingMat,Metal,Fabrics,Accents,ClothSurface,ChalkLine}
                + 5 tiered MI_TailorFabric_{Linen,Canvas,Leather,Runesilk,Starweave}
  Meshes/    -> SM_TailoringWorkbench (3 LODs + 10 UCX convex hulls + TailorWorkOrigin socket)
"""
from __future__ import annotations

import json
import os
import sys
import math
from pathlib import Path
import unreal as u

# The historical workbench installer may only build into an isolated host.
_project = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_project / "Tools" / "Build"))
from ue_python_queue import require_ue_ticket

require_ue_ticket(__file__)
_content = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
_package = Path("Building/TailoringWorkbench20261204")
if (_content / _package).resolve() == (_project / "Content" / _package).resolve():
    raise RuntimeError("Use an isolated workbench host. Direct production replacement is retired.")
if (_content / _package / "Materials" / "MI_TailorFabric_Wool.uasset").exists():
    raise RuntimeError("The workbench host still contains retired fabric assets. Use a clean host.")

SRC_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Building\TailoringWorkbench\V1_20261204\Textures")
SRC_MESH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Building\TailoringWorkbench\V1_20261204\Meshes")
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\TailoringWorkbench\V1_20261204")
RECEIPT = _content.parent / "Saved" / ("Tailoring_" + os.environ["FPSGAME_QUEUE_BATCH"] + ".json")
if RECEIPT.exists():
    raise FileExistsError(RECEIPT)
QA_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT.parent.mkdir(parents=True, exist_ok=True)

ROOT = "/Game/Building/TailoringWorkbench20261204"
TEX_DIR = f"{ROOT}/Textures"
MAT_DIR = f"{ROOT}/Materials"
MESH_DIR = f"{ROOT}/Meshes"

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
u.load_module("StaticMeshEditor")
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

report = {
    "package_root": ROOT,
    "textures": [],
    "materials": [],
    "material_instances": [],
    "mesh": {},
    "qa_renders": [],
    "runtime_tested": False,
}


def save_asset(obj):
    if not EAL.save_loaded_asset(obj, False):
        raise RuntimeError("Failed to save " + obj.get_path_name())


def import_tex(png_file: Path, asset_name: str, kind: str, max_size: int = 2048):
    if not png_file.exists():
        raise RuntimeError(f"Missing PNG: {png_file}")
    task = u.AssetImportTask()
    task.filename = str(png_file)
    task.destination_path = TEX_DIR
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.TextureFactory()
    AT.import_asset_tasks([task])
    tex = u.load_asset(f"{TEX_DIR}/{asset_name}")
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {TEX_DIR}/{asset_name}")
    if kind == "BaseColor":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
    elif kind == "Normal":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", False)
    else:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("max_texture_size", int(max_size))
    save_asset(tex)
    report["textures"].append({
        "path": tex.get_path_name(),
        "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())],
        "kind": kind,
        "max_size": int(max_size),
    })
    print(f"TW_TEX_OK {asset_name} {tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()}", flush=True)
    return tex


def get_or_create_mat(name: str) -> u.Material:
    path = f"{MAT_DIR}/{name}"
    if EAL.does_asset_exist(path):
        mat = u.load_asset(path)
        for ex in list(MEL.get_material_expressions(mat)):
            MEL.delete_material_expression(mat, ex)
    else:
        mat = AT.create_asset(name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    return mat


def nd(mat, cls, **props):
    n = MEL.create_material_expression(mat, cls)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(src, out_name: str, dst, pin_name: str):
    if not MEL.connect_material_expressions(src, out_name, dst, pin_name):
        raise RuntimeError(f"Wire failed {src.get_name()}.{out_name} -> {dst.get_name()}.{pin_name}")


def prop(src, out_name: str, target):
    if not MEL.connect_material_property(src, out_name, target):
        raise RuntimeError(f"Prop connect failed -> {target}")


def build_pbr_mat(name: str, tex_bc, tex_orm, tex_nrm, ao_floor: float = 0.45, rough_mul: float = 1.0,
                  spec_val: float = 0.42, use_tint_param: bool = False):
    mat = get_or_create_mat(name)
    s_bc = nd(mat, u.MaterialExpressionTextureSample, texture=tex_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = nd(mat, u.MaterialExpressionTextureSample, texture=tex_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_nrm = nd(mat, u.MaterialExpressionTextureSample, texture=tex_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # Multiply BaseColor by baked BVH vertex-color crevice AO (Col.R)
    vc = nd(mat, u.MaterialExpressionVertexColor)
    c_floor = nd(mat, u.MaterialExpressionConstant, r=ao_floor)
    c_one = nd(mat, u.MaterialExpressionConstant, r=1.0)
    ao_lerp = nd(mat, u.MaterialExpressionLinearInterpolate)
    wire(c_floor, "", ao_lerp, "A")
    wire(c_one, "", ao_lerp, "B")
    wire(vc, "R", ao_lerp, "Alpha")

    bc_mul = nd(mat, u.MaterialExpressionMultiply)
    wire(s_bc, "RGB", bc_mul, "A")
    wire(ao_lerp, "", bc_mul, "B")

    if use_tint_param:
        tint = nd(mat, u.MaterialExpressionVectorParameter, parameter_name="ClothTint",
                  default_value=u.LinearColor(0.85, 0.80, 0.70, 1.0))
        bc_tint = nd(mat, u.MaterialExpressionMultiply)
        wire(bc_mul, "", bc_tint, "A")
        wire(tint, "RGB", bc_tint, "B")
        prop(bc_tint, "", u.MaterialProperty.MP_BASE_COLOR)
    else:
        prop(bc_mul, "", u.MaterialProperty.MP_BASE_COLOR)

    # Ambient Occlusion = ORM.R * VertexColor.R
    ao_mul = nd(mat, u.MaterialExpressionMultiply)
    wire(s_orm, "R", ao_mul, "A")
    wire(vc, "R", ao_mul, "B")
    prop(ao_mul, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    # Roughness
    if abs(rough_mul - 1.0) > 1e-3:
        rm_c = nd(mat, u.MaterialExpressionConstant, r=rough_mul)
        r_mul = nd(mat, u.MaterialExpressionMultiply)
        wire(s_orm, "G", r_mul, "A")
        wire(rm_c, "", r_mul, "B")
        prop(r_mul, "", u.MaterialProperty.MP_ROUGHNESS)
    else:
        prop(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)

    # Metallic & Specular & Normal
    prop(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    sp_c = nd(mat, u.MaterialExpressionConstant, r=spec_val)
    prop(sp_c, "", u.MaterialProperty.MP_SPECULAR)
    prop(s_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    save_asset(mat)
    report["materials"].append(mat.get_path_name())
    print(f"TW_MAT_OK {mat.get_path_name()}", flush=True)
    return mat


def build_chalk_mat():
    mat = get_or_create_mat("M_TW_ChalkLine")
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    vc = nd(mat, u.MaterialExpressionVertexColor)
    boost = nd(mat, u.MaterialExpressionScalarParameter, parameter_name="EmissiveBoost", default_value=2.4)
    em = nd(mat, u.MaterialExpressionMultiply)
    wire(vc, "", em, "A")
    wire(boost, "", em, "B")
    prop(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    prop(vc, "A", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_asset(mat)
    report["materials"].append(mat.get_path_name())
    print(f"TW_MAT_OK {mat.get_path_name()}", flush=True)
    return mat


def create_fabric_mi(parent_mat, name: str, tint_rgba):
    path = f"{MAT_DIR}/{name}"
    if EAL.does_asset_exist(path):
        mi = u.load_asset(path)
    else:
        mi = AT.create_asset(name, MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent_mat)
    MEL.set_material_instance_vector_parameter_value(mi, "ClothTint", u.LinearColor(*tint_rgba))
    MEL.update_material_instance(mi)
    save_asset(mi)
    report["material_instances"].append(mi.get_path_name())
    return mi


def import_workbench_mesh(mat_map: dict):
    lod0_fbx = SRC_MESH / "SM_TailoringWorkbench_LOD0.fbx"
    if not lod0_fbx.exists():
        raise RuntimeError(f"Missing LOD0 FBX: {lod0_fbx}")

    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.one_convex_hull_per_ucx = True
    sdata.generate_lightmap_u_vs = False
    sdata.convert_scene = True
    sdata.convert_scene_unit = True
    sdata.force_front_x_axis = False
    sdata.transform_vertex_to_absolute = True
    sdata.remove_degenerates = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    sdata.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    task = u.AssetImportTask()
    task.filename = str(lod0_fbx)
    task.destination_path = MESH_DIR
    task.destination_name = "SM_TailoringWorkbench"
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    task.options = opts
    AT.import_asset_tasks([task])

    sm = u.load_asset(f"{MESH_DIR}/SM_TailoringWorkbench")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError("Failed to import SM_TailoringWorkbench")

    # Import LOD1 and LOD2
    for lod_idx in (1, 2):
        lod_fbx = SRC_MESH / f"SM_TailoringWorkbench_LOD{lod_idx}.fbx"
        if lod_fbx.exists():
            res = SM_SUB.import_lod(sm, lod_idx, str(lod_fbx))
            if res < 0:
                raise RuntimeError(f"LOD{lod_idx} import failed")

    # Bind exact 5 PBR materials by slot name
    mats_arr = sm.get_editor_property("static_materials")
    bound = []
    for idx, slot in enumerate(mats_arr):
        sname = str(slot.material_slot_name)
        target_mat = mat_map.get(sname)
        if not target_mat:
            for k, v in mat_map.items():
                if k.lower() in sname.lower():
                    target_mat = v
                    break
        if target_mat:
            sm.set_material(idx, target_mat)
            bound.append({"index": idx, "slot": sname, "material": target_mat.get_path_name()})
        else:
            raise RuntimeError(f"Unmapped material slot {idx}: {sname}")

    # Full precision UVs + MikkTSpace tangents + clean LOD screen sizes (non-Nanite)
    lod_count = int(SM_SUB.get_lod_count(sm))
    for i in range(lod_count):
        bs = SM_SUB.get_lod_build_settings(sm, i)
        bs.use_full_precision_u_vs = True
        bs.use_high_precision_tangent_basis = True
        bs.recompute_normals = False
        bs.recompute_tangents = True
        bs.use_mikk_t_space = True
        bs.generate_lightmap_u_vs = False
        bs.remove_degenerates = False
        SM_SUB.set_lod_build_settings(sm, i, bs)
    SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.34, 0.14])
    nan = sm.get_editor_property("nanite_settings")
    nan.enabled = False
    SM_SUB.set_nanite_settings(sm, nan, True)

    body = sm.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)

    # Measure exact imported bounds in UE cm
    b = sm.get_bounds()
    bmin = b.origin - b.box_extent
    bmax = b.origin + b.box_extent
    print(f"UE_MESH_BOUNDS min=({bmin.x:.2f},{bmin.y:.2f},{bmin.z:.2f}) max=({bmax.x:.2f},{bmax.y:.2f},{bmax.z:.2f})", flush=True)

    # Add exact TailorWorkOrigin socket right at the center of the 112x78 cm cutting mat!
    sock_name = "TailorWorkOrigin"
    existing = sm.find_socket(sock_name)
    if existing is None:
        sock = u.StaticMeshSocket(outer=sm)
        sock.set_editor_property("socket_name", sock_name)
        sock.set_editor_property("relative_location", u.Vector(-14.0, 5.0, 94.60))
        sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
        sm.add_socket(sock)
    else:
        existing.set_editor_property("relative_location", u.Vector(-14.0, 5.0, 94.60))
        existing.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))

    save_asset(sm)

    lods_info = [{"lod": i, "triangles": int(sm.get_num_triangles(i))} for i in range(lod_count)]
    col_count = int(SM_SUB.get_convex_collision_count(sm))
    report["mesh"] = {
        "path": sm.get_path_name(),
        "bounds_min_cm": [round(float(bmin.x), 2), round(float(bmin.y), 2), round(float(bmin.z), 2)],
        "bounds_max_cm": [round(float(bmax.x), 2), round(float(bmax.y), 2), round(float(bmax.z), 2)],
        "bounds_size_cm": [round(float(b.box_extent.x * 2.0), 2), round(float(b.box_extent.y * 2.0), 2), round(float(b.box_extent.z * 2.0), 2)],
        "lods": lods_info,
        "convex_collision_hulls": col_count,
        "socket_TailorWorkOrigin": [-14.0, 5.0, 94.60],
        "bound_slots": bound,
    }
    print(f"TW_MESH_OK lods={lods_info} ucx={col_count}", flush=True)
    return sm


def render_d3d12_qa(sm):
    """Render 6 D3D12 studio QA views of SM_TailoringWorkbench (matching qa_tailoring_workbench_ue.py)."""
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for a in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass
    for cvar in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.MipMapLODBias 0", "r.ForceLOD 0"):
        u.SystemLibrary.execute_console_command(world, cvar)

    def spawn_dir(pitch, yaw, intensity, rgb, cast_shadows):
        a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 450), u.Rotator(0.0, float(pitch), float(yaw)))
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
        lc.set_editor_property("cast_shadows", bool(cast_shadows))
        lc.set_editor_property("light_source_angle", 10.0)

    spawn_dir(-42.0, -125.0, 3.8, (1.00, 0.95, 0.88), True)
    spawn_dir(-26.0,   42.0, 2.0, (0.86, 0.92, 1.00), False)
    spawn_dir(-20.0,  145.0, 1.8, (1.00, 0.96, 0.88), False)
    spawn_dir(-72.0,  -90.0, 1.1, (0.98, 0.96, 0.93), False)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 420), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.15)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl, col in (
        (u.Vector(0.0, 0.0, -2.0),     u.Vector(24.0, 24.0, 0.04), (0.14, 0.13, 0.12)),
        (u.Vector(-950.0, 0.0, 350.0), u.Vector(0.1, 24.0, 12.0),  (0.10, 0.11, 0.13)),
        (u.Vector( 950.0, 0.0, 350.0), u.Vector(0.1, 24.0, 12.0),  (0.10, 0.11, 0.13)),
        (u.Vector(0.0, -950.0, 350.0), u.Vector(24.0, 0.1, 12.0),  (0.10, 0.11, 0.13)),
        (u.Vector(0.0,  950.0, 350.0), u.Vector(24.0, 0.1, 12.0),  (0.10, 0.11, 0.13)),
    ):
        bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        bm = bd.static_mesh_component
        bm.set_static_mesh(cube_mesh)
        bm.set_world_scale3d(scl)
        bm.set_cast_shadow(False)
        if base_mat:
            bmid = bm.create_dynamic_material_instance(0, base_mat)
            if bmid:
                bmid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))

    bench = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    bench.static_mesh_component.set_static_mesh(sm)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 260, 180), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    pps = cap.get_editor_property("post_process_settings")
    for k, v in (
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("auto_exposure_bias", 0.25),
        ("bloom_intensity", 0.12),
        ("vignette_intensity", 0.06),
    ):
        pps.set_editor_property("override_" + k, True)
        pps.set_editor_property(k, v)
    cap.set_editor_property("post_process_settings", pps)

    views = [
        ("01_front_34",       u.Vector(-175, 225, 162),  u.Vector(0, 0, 76),     44.0),
        ("02_back_34",        u.Vector(190, -210, 168),  u.Vector(0, 0, 78),     44.0),
        ("03_top_cutting",    u.Vector(-14, 34, 228),    u.Vector(-14, 5, 94.5), 42.0),
        ("04_sewing_tools",   u.Vector(28, 122, 140),    u.Vector(72, -4, 104),  40.0),
        ("05_dressform_lamp", u.Vector(-22, 134, 152),   u.Vector(-76, -24, 116),40.0),
        ("06_front_elev",     u.Vector(0, 265, 92),      u.Vector(0, 0, 68),     42.0),
    ]
    for vname, eye, aim, fov in views:
        cap.set_editor_property("fov_angle", float(fov))
        rot = u.MathLibrary.find_look_at_rotation(eye, aim)
        cap_actor.set_actor_location_and_rotation(eye, rot, False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(5):
            cap.capture_scene()
        out_png = QA_DIR / f"{vname}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(QA_DIR), f"{vname}.png")
        report["qa_renders"].append(str(out_png))
        print(f"TW_QA_RENDER {out_png}", flush=True)


def main():
    # 1. Import 18 PBR textures
    t_wood = (
        import_tex(SRC_TEX / "T_TW_Wood_BaseColor.png", "T_TW_Wood_BaseColor", "BaseColor", 2048),
        import_tex(SRC_TEX / "T_TW_Wood_ORM.png",       "T_TW_Wood_ORM",       "ORM",       2048),
        import_tex(SRC_TEX / "T_TW_Wood_Normal.png",    "T_TW_Wood_Normal",    "Normal",    2048),
    )
    t_mat = (
        import_tex(SRC_TEX / "T_TW_CuttingMat_BaseColor.png", "T_TW_CuttingMat_BaseColor", "BaseColor", 2048),
        import_tex(SRC_TEX / "T_TW_CuttingMat_ORM.png",       "T_TW_CuttingMat_ORM",       "ORM",       2048),
        import_tex(SRC_TEX / "T_TW_CuttingMat_Normal.png",    "T_TW_CuttingMat_Normal",    "Normal",    2048),
    )
    t_metal = (
        import_tex(SRC_TEX / "T_TW_Metal_BaseColor.png", "T_TW_Metal_BaseColor", "BaseColor", 2048),
        import_tex(SRC_TEX / "T_TW_Metal_ORM.png",       "T_TW_Metal_ORM",       "ORM",       2048),
        import_tex(SRC_TEX / "T_TW_Metal_Normal.png",    "T_TW_Metal_Normal",    "Normal",    2048),
    )
    t_fab = (
        import_tex(SRC_TEX / "T_TW_Fabrics_BaseColor.png", "T_TW_Fabrics_BaseColor", "BaseColor", 2048),
        import_tex(SRC_TEX / "T_TW_Fabrics_ORM.png",       "T_TW_Fabrics_ORM",       "ORM",       2048),
        import_tex(SRC_TEX / "T_TW_Fabrics_Normal.png",    "T_TW_Fabrics_Normal",    "Normal",    2048),
    )
    t_acc = (
        import_tex(SRC_TEX / "T_TW_Accents_BaseColor.png", "T_TW_Accents_BaseColor", "BaseColor", 1024),
        import_tex(SRC_TEX / "T_TW_Accents_ORM.png",       "T_TW_Accents_ORM",       "ORM",       1024),
        import_tex(SRC_TEX / "T_TW_Accents_Normal.png",    "T_TW_Accents_Normal",    "Normal",    1024),
    )
    t_cloth = (
        import_tex(SRC_TEX / "T_TW_ClothSurface_BaseColor.png", "T_TW_ClothSurface_BaseColor", "BaseColor", 1024),
        import_tex(SRC_TEX / "T_TW_ClothSurface_ORM.png",       "T_TW_ClothSurface_ORM",       "ORM",       1024),
        import_tex(SRC_TEX / "T_TW_ClothSurface_Normal.png",    "T_TW_ClothSurface_Normal",    "Normal",    1024),
    )

    # 2. Build 5 Workbench PBR materials + ClothSurface + 5 Tiered Fabric MIs + ChalkLine
    mat_map = {
        "TW_Wood":       build_pbr_mat("M_TW_Wood",       *t_wood,  ao_floor=0.45, rough_mul=1.0, spec_val=0.40),
        "TW_CuttingMat": build_pbr_mat("M_TW_CuttingMat", *t_mat,   ao_floor=0.55, rough_mul=1.0, spec_val=0.25),
        "TW_Metal":      build_pbr_mat("M_TW_Metal",      *t_metal, ao_floor=0.48, rough_mul=1.0, spec_val=0.55),
        "TW_Fabrics":    build_pbr_mat("M_TW_Fabrics",    *t_fab,   ao_floor=0.46, rough_mul=1.0, spec_val=0.28),
        "TW_Accents":    build_pbr_mat("M_TW_Accents",    *t_acc,   ao_floor=0.48, rough_mul=1.0, spec_val=0.42),
    }
    m_cloth = build_pbr_mat("M_TW_ClothSurface", *t_cloth, ao_floor=0.75, rough_mul=1.0, spec_val=0.24, use_tint_param=True)
    build_chalk_mat()

    fabric_tiers = [
        ("MI_TailorFabric_Linen",     (0.68, 0.61, 0.49, 1.0)),
        ("MI_TailorFabric_Canvas",    (0.36, 0.42, 0.31, 1.0)),
        ("MI_TailorFabric_Leather",   (0.45, 0.24, 0.14, 1.0)),
        ("MI_TailorFabric_Runesilk",  (0.37, 0.19, 0.48, 1.0)),
        ("MI_TailorFabric_Starweave", (0.58, 0.67, 0.78, 1.0)),
    ]
    for mi_name, rgba in fabric_tiers:
        create_fabric_mi(m_cloth, mi_name, rgba)

    # 3. Import SM_TailoringWorkbench (3 LODs + 10 UCX + TailorWorkOrigin socket)
    sm = import_workbench_mesh(mat_map)

    # 4. Render 6 D3D12 real-engine QA views
    render_d3d12_qa(sm)

    RECEIPT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TAILORING_UE_IMPORT_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
