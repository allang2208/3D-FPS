"""UE 5.8 Headless (-NullRHI) Asset Importer (V4 — Ore Spider V7.4 OptiX Crystal Fusion) for
Mine-Exclusive Gold Event: 「共鸣的石钟乳 (resonantStalactite)」

Imports:
  - 3 Streaming RTX OptiX Crystal Textures under /Game/Dungeons/UniversalEvents/MineEvents/Textures/:
      T_DungeonEvent_ResonantStalactite_{SculptN (2K), BakeMask (2K), WorldAO (1K)}
  - Material Instance /Game/Dungeons/UniversalEvents/MineEvents/Materials/MI_ResonantStalactite_Crystal
      (Parent: /Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal)
  - 4 StaticMeshes under /Game/Dungeons/UniversalEvents/MineEvents/Meshes/:
      SM_DungeonEvent_ResonantStalactite{, _HeroTip, _Ceiling, _Water}
    (Non-Nanite 3-LOD 100%/52%/24% on crystal meshes so M_BlueCrystalSpider_Crystal pixel-shader
     refraction & HostRock root transition execute 100% 1:1 — exact ExposedCrystalVein V5 standard!)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/ResonantStalactite")
META     = SRC_DIR / "resonant_stalactite_blender_receipt.json"
DST_ROOT = "/Game/Dungeons/UniversalEvents/MineEvents"
DST_MESH = f"{DST_ROOT}/Meshes"
DST_MAT  = f"{DST_ROOT}/Materials"
DST_TEX  = f"{DST_ROOT}/Textures"
RECEIPT  = SRC_DIR / "ue5_resonant_stalactite_import_receipt.json"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
ed       = u.MaterialEditingLibrary


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Failed loading required UE asset: {path}")
    return obj


def import_baked_texture(src_file: Path, asset_name: str, is_normal: bool, max_size: int):
    if not src_file.exists():
        raise FileNotFoundError(src_file)
    lib.make_directory(DST_TEX)
    pkg = f"{DST_TEX}/{asset_name}"
    t = u.AssetImportTask()
    t.filename = str(src_file)
    t.destination_name = asset_name
    t.destination_path = DST_TEX
    t.automated = True
    t.replace_existing = True
    t.save = False
    tools.import_asset_tasks([t])
    tex = u.load_asset(pkg)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed importing texture {asset_name} from {src_file}")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", max_size)
    if is_normal:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    if not lib.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving texture {pkg}")
    print(f"[UE-TEX] {asset_name:44s} | max_size={max_size} normal={is_normal} streaming=True", flush=True)
    return tex


def make_or_update_crystal_mi(parent_mat, t_sculpt, t_bmask, t_wao):
    lib.make_directory(DST_MAT)
    name = "MI_ResonantStalactite_Crystal"
    pkg = f"{DST_MAT}/{name}"
    if lib.does_asset_exist(pkg):
        mi = lib.load_asset(pkg)
    else:
        mi = tools.create_asset(name, DST_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if mi is None:
        raise RuntimeError(f"Failed creating MI {pkg}")
    ed.set_material_instance_parent(mi, parent_mat)
    ed.set_material_instance_texture_parameter_value(mi, "SculptN",  t_sculpt)
    ed.set_material_instance_texture_parameter_value(mi, "BakeMask", t_bmask)
    ed.set_material_instance_texture_parameter_value(mi, "WorldAO",  t_wao)
    # Exact 1:1 BlueCrystalOreSpider V7.4 & ExposedCrystalVein V5 sapphire calibration
    ed.set_material_instance_vector_parameter_value(mi, "CoreDeepColor", u.LinearColor(0.0010, 0.0028, 0.0135, 1.0))
    ed.set_material_instance_vector_parameter_value(mi, "BodyMidColor",  u.LinearColor(0.0052, 0.0155, 0.0640, 1.0))
    ed.set_material_instance_vector_parameter_value(mi, "TipTransColor", u.LinearColor(0.024,  0.062,  0.172,  1.0))
    ed.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", 0.115)
    ed.update_material_instance(mi)
    if not lib.save_loaded_asset(mi, False):
        raise RuntimeError(f"Failed saving {mi.get_path_name()}")
    print(f"[UE-MAT] Saved {mi.get_path_name()} -> parent={parent_mat.get_path_name()}", flush=True)
    return mi


def import_one(
    fbx_path: Path,
    asset_name: str,
    slot_map: dict,
    make_3lods: bool,
    hull_count: int,
) -> dict:
    if not fbx_path.exists():
        raise FileNotFoundError(fbx_path)

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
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

    sm = must_load(f"{DST_MESH}/{asset_name}")
    # Purge any stale unused material slots left behind from earlier mesh versions (e.g. V1 WetCalcite)
    try:
        mesh_sub.remove_unused_material_slots(sm)
    except Exception:
        pass
    bound = []
    for i, smat in enumerate(sm.get_editor_property("static_materials")):
        sname = str(smat.get_editor_property("material_slot_name")).split(".")[0]
        m_obj = slot_map.get(sname) or slot_map.get("*")
        if m_obj is None:
            for k, v in slot_map.items():
                if k != "*" and k.lower() in sname.lower():
                    m_obj = v
                    break
        if m_obj is None:
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name}")
        sm.set_material(i, m_obj)
        bound.append(f"{sname}={m_obj.get_name()}")

    if hasattr(mesh_sub, "get_lod_build_settings"):
        lod_bs = mesh_sub.get_lod_build_settings(sm, 0)
        lod_bs.use_full_precision_u_vs = True
        lod_bs.recompute_normals = False
        lod_bs.recompute_tangents = True
        mesh_sub.set_lod_build_settings(sm, 0, lod_bs)

    # Explicitly disable Nanite so M_BlueCrystalSpider_Crystal pixel-shader executes 100% 1:1!
    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)
    mesh_sub.set_nanite_settings(sm, ns, True)

    if make_3lods:
        try:
            lod_opts = u.StaticMeshReductionOptions()
            s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
            s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.52; s1.screen_size = 0.35
            s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.24; s2.screen_size = 0.14
            lod_opts.reduction_settings = [s0, s1, s2]
            lod_opts.auto_compute_lod_screen_size = False
            mesh_sub.set_lods(sm, lod_opts)
        except Exception as e:
            print(f"[WARN-LOD] {asset_name}: {e}", flush=True)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")

    if hull_count > 0:
        try:
            mesh_sub.remove_collisions(sm)
            mesh_sub.set_convex_decomposition_collisions(sm, hull_count, 16, 100000)
        except Exception:
            pass
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
        bs.set_editor_property("double_sided_geometry", False)
    else:
        try:
            mesh_sub.remove_collisions(sm)
        except Exception:
            pass

    for sec in range(sm.get_num_sections(0)):
        try:
            mesh_sub.enable_section_collision(sm, hull_count > 0, 0, sec)
        except Exception:
            pass

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")

    b = sm.get_bounds()
    o, e = b.origin, b.box_extent
    rec = {
        "package": sm.get_path_name().split(".")[0],
        "tris": int(sm.get_num_triangles(0)),
        "lods": int(mesh_sub.get_lod_count(sm)),
        "nanite": bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "hull_count": int(hull_count),
        "slots": bound,
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), round(o.z - e.z, 2)],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), round(o.z + e.z, 2)],
    }
    print(f"[MESH] {asset_name:44s} | {json.dumps(rec, ensure_ascii=False)}", flush=True)
    return rec


def main():
    t0 = time.time()
    print("=== START import_resonant_stalactite_ue5.py (V4 OptiX Crystal Fusion) ===", flush=True)
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    meta = json.loads(META.read_text(encoding="utf-8"))

    # 1) Import streaming RTX OptiX 2K SculptN + 2K BakeMask + 1K WorldAO
    t_sculpt = import_baked_texture(Path(meta["textures"]["SculptN"]),  "T_DungeonEvent_ResonantStalactite_SculptN",  is_normal=True,  max_size=2048)
    t_bmask  = import_baked_texture(Path(meta["textures"]["BakeMask"]), "T_DungeonEvent_ResonantStalactite_BakeMask", is_normal=False, max_size=2048)
    t_wao    = import_baked_texture(Path(meta["textures"]["WorldAO"]),  "T_DungeonEvent_ResonantStalactite_WorldAO",  is_normal=False, max_size=1024)

    # 2) Reuse EXACT BlueCrystalOreSpider V7.4 master materials + Wet Karst Spring materials
    m_host_rock = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock")
    m_cry_base  = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal")
    m_karst     = must_load("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_KarstMineralSpringRock")
    m_water     = must_load("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_KarstSpringWater")

    mi_crystal = make_or_update_crystal_mi(m_cry_base, t_sculpt, t_bmask, t_wao)

    shared_slots = {
        "CrystalHostRock": m_host_rock,
        "ResonantCrystal": mi_crystal,
        "KarstBasinRock":  m_karst,
        "WetCalcite":      m_karst,
    }

    r_main  = import_one(SRC_DIR / "SM_DungeonEvent_ResonantStalactite.fbx",         "SM_DungeonEvent_ResonantStalactite",         shared_slots,   make_3lods=True,  hull_count=6)
    r_tip   = import_one(SRC_DIR / "SM_DungeonEvent_ResonantStalactite_HeroTip.fbx", "SM_DungeonEvent_ResonantStalactite_HeroTip", shared_slots,   make_3lods=True,  hull_count=2)
    r_ceil  = import_one(SRC_DIR / "SM_DungeonEvent_ResonantStalactite_Ceiling.fbx", "SM_DungeonEvent_ResonantStalactite_Ceiling", shared_slots,   make_3lods=True,  hull_count=0)
    r_water = import_one(SRC_DIR / "SM_DungeonEvent_ResonantStalactite_Water.fbx",   "SM_DungeonEvent_ResonantStalactite_Water",   {"*": m_water}, make_3lods=False, hull_count=0)

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "version": "V4_OptixCrystalFusion",
        "elapsed_sec": round(time.time() - t0, 2),
        "material_instance": mi_crystal.get_path_name().split(".")[0],
        "textures": [
            f"{DST_TEX}/T_DungeonEvent_ResonantStalactite_SculptN",
            f"{DST_TEX}/T_DungeonEvent_ResonantStalactite_BakeMask",
            f"{DST_TEX}/T_DungeonEvent_ResonantStalactite_WorldAO",
        ],
        "main": r_main,
        "hero_tip": r_tip,
        "ceiling": r_ceil,
        "water": r_water,
    }
    RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== DONE import_resonant_stalactite_ue5.py V4 in {rec['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
