"""Import & secondary-develop Plains-R6 broad-crown Quixel Megaplants trees (English Oak, Silver Birch,
Goat/Pond Willow) and flowering woodland-edge shrubs (Beach Rose, Rose Hip, White-Blooming Elderberry).

Produces:
  - Nanite Voxelized Foliage StaticMeshes under /Game/ForestPathStudy/VillageRegion/Plains/{Trees,Shrubs}/
  - Strict VRAM caps across all Megaplant_Library & Plains textures (<=1024 albedo, <=512 normal/mask, never_stream=False)
  - Clean trunk-only simple capsule collision on trees; non-blocking walkthrough on shrubs
  - Appends all new records cleanly into plains-asset-catalog.json!
"""
import json
import os
import shutil
from pathlib import Path

import unreal as u

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

PL_BASE = "/Game/ForestPathStudy/VillageRegion/Plains"
MP_ROOTS = [
    "/Game/Megaplant_Library/Tree_English_Oak",
    "/Game/Megaplant_Library/Tree_Silver_Birch",
    "/Game/Megaplant_Library/Tree_Goat_Willow",
    "/Game/Megaplant_Library/Shrub_Beach_Rose",
]

# Secondary-development specs for converting UE 5.8 Megaplants Nanite Assembly SkeletalMeshes -> StaticMeshes
MEGAPLANT_SPECS = [
    # 1. Broad-Crown English Pasture Oak (widened from narrow Forest Oak -> stately 13-15m wide spreading crown!)
    {
        "role": "plains_tree_english_oak", "cat": "tree_canopy", "layer": "Trees",
        "src_sk": "/Game/Megaplant_Library/Tree_English_Oak/Tree_English_Oak_Forest_01/SK_English_Oak_Forest_01_B",
        "dest": f"{PL_BASE}/Trees/SM_PlainsEnglishOak_A",
        "crown_width": 1.72, "crown_start_z": 0.22, "droop": 0.04, "trunk_r": 1.24, "trunk_col": True,
    },
    {
        "role": "plains_tree_english_oak", "cat": "tree_canopy", "layer": "Trees",
        "src_sk": "/Game/Megaplant_Library/Tree_English_Oak/Tree_English_Oak_Forest_01/SK_English_Oak_Forest_01_C",
        "dest": f"{PL_BASE}/Trees/SM_PlainsEnglishOak_B",
        "crown_width": 1.64, "crown_start_z": 0.24, "droop": 0.03, "trunk_r": 1.20, "trunk_col": True,
    },
    # 2. Silvery-White Barked Silver Birch (mature tall graceful multi-stem & broad silhouettes!)
    {
        "role": "plains_tree_silver_birch", "cat": "tree_canopy", "layer": "Trees",
        "src_sk": "/Game/Megaplant_Library/Tree_Silver_Birch/Tree_Silver_Birch_01/SK_Silver_Birch_01_A",
        "dest": f"{PL_BASE}/Trees/SM_PlainsSilverBirch_A",
        "crown_width": 1.22, "crown_start_z": 0.24, "droop": 0.05, "trunk_r": 1.02, "trunk_col": True,
    },
    {
        "role": "plains_tree_silver_birch", "cat": "tree_canopy", "layer": "Trees",
        "src_sk": "/Game/Megaplant_Library/Tree_Silver_Birch/Tree_Silver_Birch_01/SK_Silver_Birch_01_B",
        "dest": f"{PL_BASE}/Trees/SM_PlainsSilverBirch_B",
        "crown_width": 1.20, "crown_start_z": 0.24, "droop": 0.06, "trunk_r": 1.02, "trunk_col": True,
    },
    # 3. Pondside Riparian Willow (mature largest 01_A & 01_B Goat Willows -> lush wide dome + gracefully drooping pondside willow!)
    {
        "role": "plains_tree_goat_willow", "cat": "tree_canopy", "layer": "Trees",
        "src_sk": "/Game/Megaplant_Library/Tree_Goat_Willow/Tree_Goat_Willow_01/SK_Goat_Willow_01_A",
        "dest": f"{PL_BASE}/Trees/SM_PlainsGoatWillow_A",
        "crown_width": 1.28, "crown_start_z": 0.16, "droop": 0.18, "trunk_r": 1.05, "trunk_col": True,
    },
    {
        "role": "plains_tree_goat_willow", "cat": "tree_canopy", "layer": "Trees",
        "src_sk": "/Game/Megaplant_Library/Tree_Goat_Willow/Tree_Goat_Willow_01/SK_Goat_Willow_01_B",
        "dest": f"{PL_BASE}/Trees/SM_PlainsPondWillow_B",
        "crown_width": 1.42, "crown_start_z": 0.18, "droop": 0.34, "trunk_r": 1.06, "trunk_col": True,
    },
    # 4. Flowering Woodland-Edge Beach Rose (dense wild-rose mounds studded with pink blossoms!)
    {
        "role": "plains_shrub_beach_rose", "cat": "shrub_plains", "layer": "Shrubs",
        "src_sk": "/Game/Megaplant_Library/Shrub_Beach_Rose/Shrub_Beach_Rose_01/SK_Beach_Rose_01_C",
        "dest": f"{PL_BASE}/Shrubs/SM_PlainsBeachRose_A",
        "crown_width": 1.12, "crown_start_z": 0.15, "droop": 0.0, "trunk_r": 1.0, "trunk_col": False,
    },
    {
        "role": "plains_shrub_beach_rose", "cat": "shrub_plains", "layer": "Shrubs",
        "src_sk": "/Game/Megaplant_Library/Shrub_Beach_Rose/Shrub_Beach_Rose_01/SK_Beach_Rose_01_D",
        "dest": f"{PL_BASE}/Shrubs/SM_PlainsBeachRose_B",
        "crown_width": 1.15, "crown_start_z": 0.15, "droop": 0.0, "trunk_r": 1.0, "trunk_col": False,
    },
]


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())


def import_file(file_path: Path, folder: str, name=None):
    task = u.AssetImportTask()
    task.filename = str(file_path)
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = True
    if name:
        task.destination_name = name
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("Import produced no assets: " + str(file_path))
    return [u.load_asset(str(p)) for p in task.imported_object_paths if u.load_asset(str(p))]


def import_tex(raw_file: Path, folder: str, name: str, comp_name: str, srgb: bool, max_size: int, alpha_cov=False):
    lib.make_directory(folder)
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        import_file(raw_file, folder, name)
        tex = u.load_asset(path)
    else:
        tex = import_file(raw_file, folder, name)[0]
    tex.modify()
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, "TC_" + comp_name))
    tex.set_editor_property("compression_no_alpha", False)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if alpha_cov:
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
        try:
            tex.set_editor_property("alpha_coverage_thresholds", u.Vector4(0.0, 0.0, 0.0, 0.48))
        except Exception:
            pass
    save(tex)
    return tex


def stage_clean_gltf(raw_gltf: Path, stage_dir: Path, keep_names=None):
    data = json.loads(raw_gltf.read_text(encoding="utf-8-sig"))
    for geom in data.get("meshes", []):
        for part in geom.get("primitives", []):
            part.pop("material", None)
    for k in ("materials", "textures", "images", "samplers"):
        data.pop(k, None)
    nodes = data.get("nodes", [])
    if keep_names:
        wanted = {n.lower() for n in keep_names}
        kept_idx = [i for i, n in enumerate(nodes) if n.get("name", "").lower() in wanted]
        if kept_idx and data.get("scenes"):
            data["scenes"][0]["nodes"] = kept_idx
    stage_dir.mkdir(parents=True, exist_ok=True)
    for buf in data.get("buffers", []):
        src_b = raw_gltf.parent / buf["uri"]
        dst_b = stage_dir / buf["uri"]
        dst_b.parent.mkdir(parents=True, exist_ok=True)
        if not dst_b.exists():
            shutil.copy2(src_b, dst_b)
    out_gltf = stage_dir / raw_gltf.name
    out_gltf.write_text(json.dumps(data), encoding="utf-8")
    return out_gltf


def enforce_megaplant_vram_caps():
    """Cap all Megaplant_Library textures strictly (<=1024 color/foliage, <=512 normal/mask/disp, never_stream=False)
    and inspect base materials for ISM + Nanite safety."""
    capped = 0
    for root in MP_ROOTS:
        for sub in ("Textures", "Materials"):
            sub_dir = f"{root}/{sub}"
            if not lib.does_directory_exist(sub_dir):
                continue
            for ap in lib.list_assets(sub_dir, recursive=True, include_folder=False):
                obj = u.load_asset(ap)
                if isinstance(obj, u.Texture2D):
                    nm = obj.get_name().lower()
                    is_color = nm.endswith("_c") or nm.endswith("_ca")
                    cap = 1024 if is_color else 512
                    cur_max = int(obj.get_editor_property("max_texture_size"))
                    cur_ns = bool(obj.get_editor_property("never_stream"))
                    if cur_max != cap or cur_ns:
                        obj.modify()
                        obj.set_editor_property("max_texture_size", cap)
                        obj.set_editor_property("never_stream", False)
                        save(obj)
                        capped += 1
                    u.log(f"[R6-TEX] {obj.get_name():38s} | raw={obj.blueprint_get_size_x()}x{obj.blueprint_get_size_y()} cap={cap} ns=False")
                elif isinstance(obj, u.MaterialInstanceConstant):
                    base = obj.get_base_material()
                    sp = [str(p) for p in ed.get_scalar_parameter_names(obj)]
                    vp = [str(p) for p in ed.get_vector_parameter_names(obj)]
                    u.log(
                        f"[R6-MI]  {obj.get_name():34s} | base={base.get_name() if base else None} "
                        f"ism={base.get_editor_property('used_with_instanced_static_meshes') if base else None} "
                        f"nanite={base.get_editor_property('used_with_nanite') if base else None} "
                        f"scalars={sp[:6]} vectors={vp[:4]}"
                    )
    u.log(f"[PLAINS-R6] Capped {capped} Megaplant_Library textures for lean VRAM streaming.")


def convert_megaplants(skip_existing: bool):
    lib.make_directory(f"{PL_BASE}/Trees")
    lib.make_directory(f"{PL_BASE}/Shrubs")
    only_rebuild = {s.strip() for s in os.environ.get("FPS_PLAINS_R6_REBUILD", "").split(",") if s.strip()}
    entries = []
    for sp in MEGAPLANT_SPECS:
        dst = sp["dest"]
        short_nm = dst.rsplit("/", 1)[-1]
        do_skip = (skip_existing and short_nm not in only_rebuild and lib.does_asset_exist(dst))
        if do_skip:
            sm = u.load_asset(dst)
        else:
            if lib.does_asset_exist(dst):
                # Fully load existing package so UPackage::SavePackage can cleanly overwrite it
                u.load_asset(dst)
            sk = u.load_asset(sp["src_sk"])
            if not isinstance(sk, u.SkeletalMesh):
                raise RuntimeError(f"Missing Megaplant SkeletalMesh: {sp['src_sk']}")
            sm = u.TemperateForestAuthoringLibrary.convert_megaplant_skeletal_to_static_mesh(
                sk,
                dst,
                float(sp["crown_width"]),
                float(sp["crown_start_z"]),
                float(sp["droop"]),
                float(sp["trunk_r"]),
                bool(sp["trunk_col"]),
            )
            if not isinstance(sm, u.StaticMesh):
                raise RuntimeError(f"Conversion failed for {sp['src_sk']} -> {dst}")

        sm.modify()
        lib.set_metadata_tag(sm, "ForestEcologyLayer", sp["layer"])
        lib.set_metadata_tag(sm, "PlainsCategory", sp["cat"])
        lib.set_metadata_tag(sm, "PlainsRole", sp["role"])
        save(sm)

        bb = sm.get_bounding_box()
        sz = [round(float(bb.max.x - bb.min.x), 1), round(float(bb.max.y - bb.min.y), 1), round(float(bb.max.z - bb.min.z), 1)]
        mat0 = sm.static_materials[0].material_interface.get_path_name() if sm.static_materials and sm.static_materials[0].material_interface else ""
        entries.append({
            "role": sp["role"],
            "category": sp["cat"],
            "layer": sp["layer"],
            "mesh": sm.get_path_name(),
            "material": mat0,
            "size_cm": sz,
            "min_z_cm": round(float(bb.min.z), 2),
            "max_z_cm": round(float(bb.max.z), 2),
            "verts_lod0": 0,
        })
        u.log(f"[R6-MEGAPLANT] {sp['role']:26s} | {sm.get_name():24s} | sz_cm={sz} | mats={len(sm.static_materials)}")
    return entries


def import_flowering_gltf_shrubs(src_root: Path, skip_existing: bool):
    """Import Quixel Rose Hip (pink wild-rose canes) & secondary-developed White-Blooming Elderberry."""
    m_grass = u.load_asset(f"{PL_BASE}/M_PlainsTallGrass")
    if not isinstance(m_grass, u.Material):
        raise RuntimeError(f"Missing M_PlainsTallGrass at {PL_BASE}/M_PlainsTallGrass")

    fab_root = src_root / "Fab"
    stage_root = src_root / "StagedGLTF"
    entries = []

    def make_red(pt, ss):
        rs = u.StaticMeshReductionSettings()
        rs.percent_triangles = float(pt)
        rs.screen_size = float(ss)
        return rs

    # --- A) Rose Hip (Quixel vk3leazja: arching wild-rose canes with 5-petaled pink flowers!) ---
    rh_role = "plains_shrub_rose_hip"
    rh_raw = fab_root / rh_role
    rh_pkg = f"{PL_BASE}/Shrubs/{rh_role}"
    rh_tex = f"{rh_pkg}/Textures"
    lib.make_directory(rh_pkg)
    lib.make_directory(rh_tex)

    existing_rh = [u.load_asset(p) for p in lib.list_assets(rh_pkg, recursive=True) if isinstance(u.load_asset(p), u.StaticMesh)]
    reuse_rh = skip_existing and len(existing_rh) >= 2
    if reuse_rh and lib.does_asset_exist(f"{rh_pkg}/MI_{rh_role}"):
        mi_rh = u.load_asset(f"{rh_pkg}/MI_{rh_role}")
        rh_sms = existing_rh
    else:
        t_bo = import_tex(rh_raw / "Textures/T_vk3leazja_2K_B-O.png", rh_tex, f"T_{rh_role}_BO", "DEFAULT", True, 1024, alpha_cov=True)
        t_n = import_tex(rh_raw / "Textures/T_vk3leazja_2K_N.png", rh_tex, f"T_{rh_role}_N", "NORMALMAP", False, 512)
        t_ort = import_tex(rh_raw / "Textures/T_vk3leazja_2K_ORT.png", rh_tex, f"T_{rh_role}_ORT", "MASKS", False, 512)

        mi_path = f"{rh_pkg}/MI_{rh_role}"
        mi_rh = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(f"MI_{rh_role}", rh_pkg, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi_rh.modify()
        ed.set_material_instance_parent(mi_rh, m_grass)
        ed.set_material_instance_texture_parameter_value(mi_rh, "BO", t_bo)
        ed.set_material_instance_texture_parameter_value(mi_rh, "N", t_n)
        ed.set_material_instance_texture_parameter_value(mi_rh, "ORT", t_ort)
        ed.set_material_instance_vector_parameter_value(mi_rh, "TintBase", u.LinearColor(0.56, 0.78, 0.40, 1.0))
        ed.set_material_instance_vector_parameter_value(mi_rh, "TintTip", u.LinearColor(0.92, 1.12, 0.62, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi_rh, "WindAmpCm", 5.2)
        ed.set_material_instance_scalar_parameter_value(mi_rh, "PreserveBlossomColor", 1.0)
        ed.set_material_instance_scalar_parameter_value(mi_rh, "SSSGain", 0.68)
        ed.update_material_instance(mi_rh)
        save(mi_rh)

        staged = stage_clean_gltf(rh_raw / "vk3leazja_tier_2.gltf", stage_root / rh_role, ["SM_vk3leazja_VarA", "SM_vk3leazja_VarF"])
        objs = import_file(staged, rh_pkg)
        rh_sms = [o for o in objs if isinstance(o, u.StaticMesh)]
        if not rh_sms:
            rh_sms = [u.load_asset(p) for p in lib.list_assets(rh_pkg, recursive=True) if isinstance(u.load_asset(p), u.StaticMesh)]
        for sm in rh_sms:
            sm.modify()
            for si in range(len(sm.static_materials)):
                sm.set_material(si, mi_rh)
            ns = sm.get_editor_property("nanite_settings")
            ns.enabled = False
            sm.set_editor_property("nanite_settings", ns)
            opts = u.StaticMeshReductionOptions()
            # Preserve flowers on LOD0 (reduced from ~43k -> ~14k tris for crisp GPU perf!)
            opts.reduction_settings = [make_red(0.32, 1.0), make_red(0.14, 0.36), make_red(0.05, 0.14)]
            opts.auto_compute_lod_screen_size = False
            if mesh_sub:
                mesh_sub.set_nanite_settings(sm, ns, apply_changes=True)
                mesh_sub.set_lods(sm, opts)
            elif hasattr(u, "EditorStaticMeshLibrary"):
                u.EditorStaticMeshLibrary.set_lods(sm, opts)
            lib.set_metadata_tag(sm, "ForestEcologyLayer", "Shrubs")
            lib.set_metadata_tag(sm, "PlainsCategory", "shrub_plains")
            lib.set_metadata_tag(sm, "PlainsRole", rh_role)
            save(sm)

    for sm in rh_sms:
        bb = sm.get_bounding_box()
        sz = [round(float(bb.max.x - bb.min.x), 1), round(float(bb.max.y - bb.min.y), 1), round(float(bb.max.z - bb.min.z), 1)]
        entries.append({
            "role": rh_role, "category": "shrub_plains", "layer": "Shrubs",
            "mesh": sm.get_path_name(), "material": mi_rh.get_path_name(),
            "size_cm": sz, "min_z_cm": round(float(bb.min.z), 2), "max_z_cm": round(float(bb.max.z), 2), "verts_lod0": 0,
        })
        u.log(f"[R6-SHRUB]     {rh_role:26s} | {sm.get_name():24s} | sz_cm={sz}")

    # --- B) Secondary-Developed White-Blooming Elderberry (SM_PlainsElderBloom_A/B) ---
    eb_role = "plains_shrub_elder_bloom"
    eb_raw = fab_root / "plains_shrub_elderberry"
    eb_src = src_root / "ElderBloom"
    eb_pkg = f"{PL_BASE}/Shrubs/{eb_role}"
    eb_tex = f"{eb_pkg}/Textures"
    lib.make_directory(eb_pkg)
    lib.make_directory(eb_tex)

    existing_eb = [u.load_asset(p) for p in lib.list_assets(eb_pkg, recursive=True) if isinstance(u.load_asset(p), u.StaticMesh)]
    force_eb = os.environ.get("FPS_PLAINS_R6_REBUILD_ELDER") == "1"
    reuse_eb = skip_existing and (not force_eb) and len(existing_eb) >= 2
    if reuse_eb and lib.does_asset_exist(f"{eb_pkg}/MI_PlainsElderFoliage") and lib.does_asset_exist(f"{eb_pkg}/MI_PlainsElderBlossom"):
        mi_ef = u.load_asset(f"{eb_pkg}/MI_PlainsElderFoliage")
        mi_eb = u.load_asset(f"{eb_pkg}/MI_PlainsElderBlossom")
        eb_sms = existing_eb
    else:
        tf_bo = import_tex(eb_raw / "Textures/T_wfzobb2ia_2K_B-O.png", eb_tex, "T_PlainsElderFoliage_BO", "DEFAULT", True, 1024, alpha_cov=True)
        tf_n = import_tex(eb_raw / "Textures/T_wfzobb2ia_2K_N.png", eb_tex, "T_PlainsElderFoliage_N", "NORMALMAP", False, 512)
        tf_ort = import_tex(eb_raw / "Textures/T_wfzobb2ia_2K_ORT.png", eb_tex, "T_PlainsElderFoliage_ORT", "MASKS", False, 512)

        tb_bo = import_tex(eb_src / "T_PlainsElderBlossom_BO.png", eb_tex, "T_PlainsElderBlossom_BO", "DEFAULT", True, 512, alpha_cov=True)
        tb_n = import_tex(eb_src / "T_PlainsElderBlossom_N.png", eb_tex, "T_PlainsElderBlossom_N", "NORMALMAP", False, 512)
        tb_ort = import_tex(eb_src / "T_PlainsElderBlossom_ORT.png", eb_tex, "T_PlainsElderBlossom_ORT", "MASKS", False, 512)

        # Slot 0: Rich summer-green Quixel Elderberry foliage & woody canes
        p_ef = f"{eb_pkg}/MI_PlainsElderFoliage"
        mi_ef = u.load_asset(p_ef) if lib.does_asset_exist(p_ef) else tools.create_asset("MI_PlainsElderFoliage", eb_pkg, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi_ef.modify()
        ed.set_material_instance_parent(mi_ef, m_grass)
        ed.set_material_instance_texture_parameter_value(mi_ef, "BO", tf_bo)
        ed.set_material_instance_texture_parameter_value(mi_ef, "N", tf_n)
        ed.set_material_instance_texture_parameter_value(mi_ef, "ORT", tf_ort)
        ed.set_material_instance_vector_parameter_value(mi_ef, "TintBase", u.LinearColor(0.46, 0.72, 0.34, 1.0))
        ed.set_material_instance_vector_parameter_value(mi_ef, "TintTip", u.LinearColor(0.84, 1.06, 0.54, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi_ef, "WindAmpCm", 5.2)
        ed.set_material_instance_scalar_parameter_value(mi_ef, "PreserveBlossomColor", 0.0)
        ed.set_material_instance_scalar_parameter_value(mi_ef, "SSSGain", 0.62)
        ed.update_material_instance(mi_ef)
        save(mi_ef)

        # Slot 1: Creamy-white frothy Elderflower umbel corymbs (phase-locked WindAmpCm = 5.2!)
        p_eb = f"{eb_pkg}/MI_PlainsElderBlossom"
        mi_eb = u.load_asset(p_eb) if lib.does_asset_exist(p_eb) else tools.create_asset("MI_PlainsElderBlossom", eb_pkg, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi_eb.modify()
        ed.set_material_instance_parent(mi_eb, m_grass)
        ed.set_material_instance_texture_parameter_value(mi_eb, "BO", tb_bo)
        ed.set_material_instance_texture_parameter_value(mi_eb, "N", tb_n)
        ed.set_material_instance_texture_parameter_value(mi_eb, "ORT", tb_ort)
        ed.set_material_instance_vector_parameter_value(mi_eb, "TintBase", u.LinearColor(0.68, 0.72, 0.62, 1.0))
        ed.set_material_instance_vector_parameter_value(mi_eb, "TintTip", u.LinearColor(0.86, 0.88, 0.78, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi_eb, "WindAmpCm", 5.2)
        ed.set_material_instance_scalar_parameter_value(mi_eb, "PreserveBlossomColor", 1.0)
        ed.set_material_instance_scalar_parameter_value(mi_eb, "SSSGain", 0.55)
        ed.update_material_instance(mi_eb)
        save(mi_eb)

        eb_sms = []
        for stem in ("SM_PlainsElderBloom_A", "SM_PlainsElderBloom_B"):
            sub_folder = f"{eb_pkg}/{stem}"
            if lib.does_directory_exist(sub_folder):
                lib.delete_directory(sub_folder)
            if lib.does_asset_exist(sub_folder):
                lib.delete_asset(sub_folder)
            objs = import_file(eb_src / f"{stem}.gltf", eb_pkg, stem)
            sm = next((o for o in objs if isinstance(o, u.StaticMesh)), None)
            if not sm:
                cands_sm = [u.load_asset(p) for p in lib.list_assets(sub_folder, recursive=True) if isinstance(u.load_asset(p), u.StaticMesh)] if lib.does_directory_exist(sub_folder) else []
                sm = cands_sm[0] if cands_sm else u.load_asset(sub_folder)
            if not isinstance(sm, u.StaticMesh):
                raise RuntimeError(f"Failed importing {stem}")
            if len(sm.static_materials) < 2:
                raise RuntimeError(f"{stem} imported with only {len(sm.static_materials)} material slot(s); expected 2!")
            sm.modify()
            for si, smat in enumerate(sm.static_materials):
                sname = str(smat.material_slot_name).lower()
                if "blossom" in sname or si == 1:
                    sm.set_material(si, mi_eb)
                else:
                    sm.set_material(si, mi_ef)
            ns = sm.get_editor_property("nanite_settings")
            ns.enabled = False
            sm.set_editor_property("nanite_settings", ns)
            opts = u.StaticMeshReductionOptions()
            opts.reduction_settings = [make_red(0.72, 1.0), make_red(0.32, 0.36), make_red(0.10, 0.14)]
            opts.auto_compute_lod_screen_size = False
            if mesh_sub:
                mesh_sub.set_nanite_settings(sm, ns, apply_changes=True)
                mesh_sub.set_lods(sm, opts)
            elif hasattr(u, "EditorStaticMeshLibrary"):
                u.EditorStaticMeshLibrary.set_lods(sm, opts)
            lib.set_metadata_tag(sm, "ForestEcologyLayer", "Shrubs")
            lib.set_metadata_tag(sm, "PlainsCategory", "shrub_plains")
            lib.set_metadata_tag(sm, "PlainsRole", eb_role)
            save(sm)
            eb_sms.append(sm)

    for sm in eb_sms:
        bb = sm.get_bounding_box()
        sz = [round(float(bb.max.x - bb.min.x), 1), round(float(bb.max.y - bb.min.y), 1), round(float(bb.max.z - bb.min.z), 1)]
        entries.append({
            "role": eb_role, "category": "shrub_plains", "layer": "Shrubs",
            "mesh": sm.get_path_name(), "material": mi_ef.get_path_name(),
            "size_cm": sz, "min_z_cm": round(float(bb.min.z), 2), "max_z_cm": round(float(bb.max.z), 2), "verts_lod0": 0,
        })
        u.log(f"[R6-SHRUB]     {eb_role:26s} | {sm.get_name():24s} | sz_cm={sz}")

    return entries


def import_woodland_r6(src_root: Path, skip_existing: bool = False):
    enforce_megaplant_vram_caps()
    new_entries = []
    new_entries.extend(convert_megaplants(skip_existing=skip_existing))
    new_entries.extend(import_flowering_gltf_shrubs(src_root, skip_existing=skip_existing))
    u.log(f"IMPORT_PLAINS_WOODLAND_R6_COMPLETE: {len(new_entries)} meshes ready.")
    return new_entries


if __name__ == "__main__":
    src = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
    skip = (os.environ.get("FPS_PLAINS_R6_SKIP") == "1")
    added = import_woodland_r6(src, skip_existing=skip)
    cat_p = src / "plains-asset-catalog.json"
    cat = json.loads(cat_p.read_text(encoding="utf-8")) if cat_p.is_file() else []
    r6_roles = {e["role"] for e in added}
    cat = [r for r in cat if r.get("role") not in r6_roles] + added
    cat_p.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[PLAINS-R6] Updated {cat_p} -> {len(cat)} total meshes")
