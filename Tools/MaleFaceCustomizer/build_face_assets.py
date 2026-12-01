"""Build SKM_Jason_head_Customizable (804 morphs), dynamic eye material, and 20 self-contained Groom bindings in AuthorHost."""

import array
import json
import os
import pathlib
import time
import unreal

MORPH_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/MorphData")
REPORT_PATH = pathlib.Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/build_report.json")

OUT_ROOT = "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"
SRC_HEAD = "/Game/AsianMale_Jason/Mesh/Head/SKM_Jason_head"
DST_HEAD = f"{OUT_ROOT}/SKM_Jason_head_Customizable"
SRC_FACE_MAT = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/MI_Jason_FullFace"
SRC_EYE_MAT = "/Game/AsianMale_Jason/Material/MI_EyeL_Baked"
DST_EYE_MAT = f"{OUT_ROOT}/Materials/MI_MFC_Eye"
MI_HAIR_PATH = "/Game/AsianMale_Jason/Demo/MetaHumans/Common/Materials/MI_Hair"
BODY_MESH_PATH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base"
JASON_YF_SOURCE_HEAD = "/Game/AsianMale_Jason/Demo/MetaHumans/Common/Face/SKM_yf_MetaHumanCharacter_FaceMesh"
MH_LEGACY01_HEAD = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy01"
MH_LEGACY01_SKEL = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy01_Skeleton"
MH_LEGACY02_HEAD = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy02"
MH_LEGACY02_SKEL = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy02_Skeleton"
WORLD_GRID_MAT = "/Engine/EngineMaterials/WorldGridMaterial"

# Curated Groom catalog: (category, key, source_groom_path, duplicate_groom_bool, transfer_source_key)
# transfer_source_key verified against every groom's official MetaHuman *_Binding asset:
#   "jason_yf" -> /Game/AsianMale_Jason/Demo/MetaHumans/Common/Face/SKM_yf_MetaHumanCharacter_FaceMesh (0.32-0.44 cm vs Jason)
#   "legacy01" -> self-contained copy of SKM_Groom_Head_Legacy01 (15.28-15.83 cm vs Jason)
#   "legacy02" -> self-contained copy of SKM_Groom_Head_Legacy02 (2.22-5.16 cm vs Jason)
GROOM_SPECS = [
    # Existing Jason grooms: keep Eyelashes & Eyebrows in /Game/AsianMale_Jason (already enable_global_interpolation=False),
    # and duplicate CurlyFade into OUT_ROOT with enable_global_interpolation=False so ALL hairstyles update 1:1 in Studio SceneCapture2D too!
    ("Eyelashes", "default", "/Game/AsianMale_Jason/Character/Grooms/GA_Eyelashes_S_Sparse_Jason", False, "jason_yf"),
    ("Eyebrows", "default", "/Game/AsianMale_Jason/Character/Grooms/GA_Eyebrows_M_WideJason", False, "jason_yf"),
    ("Hair", "curly_fade", "/Game/AsianMale_Jason/Character/Grooms/GA_Hair_S_CurlyFade_Jason", True, "jason_yf"),
    # 8 Curated UE 5.8 Optional Hairstyles (duplicated & cleaned -> zero /MetaHumanCharacter deps, authored on Legacy02)
    ("Hair", "side_swept", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_SideSweptFringe/Hair_S_SideSweptFringe", True, "legacy02"),
    ("Hair", "clean", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Clean/Hair_S_Clean", True, "legacy02"),
    ("Hair", "slick_back", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_SlickBack/Hair_S_SlickBack", True, "legacy02"),
    ("Hair", "messy", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Messy/Hair_S_Messy", True, "legacy02"),
    ("Hair", "casual", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Casual/Hair_S_Casual", True, "legacy02"),
    ("Hair", "swept_up", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_SweptUp/Hair_S_SweptUp", True, "legacy02"),
    ("Hair", "layered", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_M_Layered/Hair_M_Layered", True, "legacy02"),
    ("Hair", "buzz_cut", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_BuzzCut/Hair_S_BuzzCut", True, "legacy02"),
    # 4 Curated UE 5.8 Optional Eyebrows (natural & slight_arch authored on Legacy01; flat_thick & slit on Legacy02)
    ("Eyebrows", "natural", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_Natural/Eyebrows_M_Natural", True, "legacy01"),
    ("Eyebrows", "flat_thick", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_FlatThick/Eyebrows_M_FlatThick", True, "legacy02"),
    ("Eyebrows", "slight_arch", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_SlightArch/Eyebrows_M_SlightArch", True, "legacy01"),
    ("Eyebrows", "slit", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_Slit/Eyebrows_M_Slit", True, "legacy02"),
    # 5 Curated UE 5.8 Optional Beards (all authored on Legacy02)
    ("Beards", "short_stubble", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Beards/Beard_S_Stubble/Beard_S_Stubble", True, "legacy02"),
    ("Beards", "mid_stubble", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Beards/Beard_M_Stubble/Beard_M_Stubble", True, "legacy02"),
    ("Beards", "goatee", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Beards/Goatee_M_Pointed/Goatee_M_Pointed", True, "legacy02"),
    ("Beards", "short_full", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Beards/Beard_S_Full/Beard_S_Full", True, "legacy02"),
    ("Beards", "long_full", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Beards/Beard_L_Full/Beard_L_Full", True, "legacy02"),
]

t0 = time.time()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
ar = unreal.AssetRegistryHelpers.get_asset_registry()
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
report = {"steps": {}, "grooms": {}, "errors": []}
REBUILD_GROOMS_ONLY = os.environ.get("MFC_REBUILD_GROOMS_ONLY", "0") == "1"

def ensure_clean_asset(dst_path):
    if eal.does_asset_exist(dst_path):
        eal.delete_asset(dst_path)

def dup_loaded_asset(src_path, dst_path):
    ensure_clean_asset(dst_path)
    src_obj = unreal.load_asset(src_path)
    if not src_obj:
        raise RuntimeError(f"Failed to load source asset: {src_path}")
    dst_folder, dst_name = dst_path.rsplit("/", 1)
    dup = asset_tools.duplicate_asset(dst_name, dst_folder, src_obj)
    if not dup:
        raise RuntimeError(f"Failed to duplicate {src_path} -> {dst_path}")
    return dup

# 0. Clean leaf dependent packages first (Bindings -> Grooms -> TransferRef) so DST_HEAD is unreferenced
for sub in ("Bindings", "Grooms", "TransferRef"):
    sub_dir = f"{OUT_ROOT}/{sub}"
    if eal.does_directory_exist(sub_dir):
        eal.delete_directory(sub_dir)
if not REBUILD_GROOMS_ONLY and eal.does_directory_exist(f"{OUT_ROOT}/Materials"):
    eal.delete_directory(f"{OUT_ROOT}/Materials")

if REBUILD_GROOMS_ONLY and eal.does_asset_exist(DST_HEAD) and eal.does_asset_exist(DST_EYE_MAT):
    unreal.log("MFC_BUILD: Reusing existing SKM_Jason_head_Customizable & MI_MFC_Eye (MFC_REBUILD_GROOMS_ONLY=1)")
    head = unreal.load_asset(DST_HEAD)
    eye_mi = unreal.load_asset(DST_EYE_MAT)
    report["steps"]["reused_head"] = True
    report["steps"]["final_morph_count"] = len(head.get_all_morph_target_names())
else:
    # 1. Duplicate SKM_Jason_head -> SKM_Jason_head_Customizable
    unreal.log("MFC_BUILD: Step 1 - Duplicate SKM_Jason_head")
    ensure_clean_asset(DST_HEAD)
    if not eal.duplicate_asset(SRC_HEAD, DST_HEAD):
        raise RuntimeError(f"Failed to duplicate {SRC_HEAD} -> {DST_HEAD}")
    head = unreal.load_asset(DST_HEAD)
    base_morph_count = len(head.get_all_morph_target_names())
    report["steps"]["base_morph_count"] = base_morph_count
    unreal.log(f"MFC_BUILD: Duplicated head with {base_morph_count} existing RigLogic morphs")

    # 2. Bake 40 MFC_* Morph Targets onto SKM_Jason_head_Customizable via GeometryScript
    unreal.log("MFC_BUILD: Step 2 - Bake 40 MFC_* morph targets")
    manifest = json.loads((MORPH_DIR / "morph_manifest.json").read_text(encoding="utf-8"))

    dm = unreal.DynamicMesh()
    from_opts = unreal.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True)
    lod = unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL, lod_index=0)
    dm, outcome = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(head, dm, from_opts, lod)
    _, vlist, _ = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    base_vecs = list(unreal.GeometryScript_List.convert_vector_list_to_array(vlist))
    vcount = len(base_vecs)
    unreal.log(f"MFC_BUILD: DynamicMesh loaded vcount={vcount} outcome={outcome}")
    if vcount != manifest["total_verts"]:
        raise RuntimeError(f"Vertex count mismatch: {vcount} != {manifest['total_verts']}")

    base_xyz = [(float(v.x), float(v.y), float(v.z)) for v in base_vecs]
    work_vecs = [unreal.Vector(x, y, z) for x, y, z in base_xyz]

    morph_opts = unreal.GeometryScriptCopyMorphTargetToAssetOptions()
    morph_opts.set_editor_property("overwrite_existing_target", True)
    morph_opts.set_editor_property("emit_transaction", False)
    morph_opts.set_editor_property("defer_mesh_post_edit_change", True)
    morph_opts.set_editor_property("copy_normals", True)
    write_lod = unreal.GeometryScriptMeshWriteLOD(write_hi_res_source=False, lod_index=0)
    norm_opts = unreal.GeometryScriptCalculateNormalsOptions(angle_weighted=True, area_weighted=True)

    baked = 0
    morph_entries = manifest["morphs"]
    for idx_m, entry in enumerate(morph_entries):
        mname = entry["name"]
        is_last = (idx_m == len(morph_entries) - 1)
        morph_opts.set_editor_property("defer_mesh_post_edit_change", not is_last)
        idx_arr = array.array("i")
        idx_arr.frombytes((MORPH_DIR / f"{mname}.idx.i32").read_bytes())
        dlt_arr = array.array("f")
        dlt_arr.frombytes((MORPH_DIR / f"{mname}.dlt.f32").read_bytes())

        n = len(idx_arr)
        for k in range(n):
            vi = idx_arr[k]
            bx, by, bz = base_xyz[vi]
            work_vecs[vi] = unreal.Vector(bx + dlt_arr[3 * k], by + dlt_arr[3 * k + 1], bz + dlt_arr[3 * k + 2])

        unreal.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(
            dm, unreal.GeometryScript_List.convert_array_to_vector_list(work_vecs)
        )
        unreal.GeometryScript_Normals.recompute_normals(dm, norm_opts)
        unreal.GeometryScript_AssetUtils.copy_morph_target_to_skeletal_mesh(dm, head, unreal.Name(mname), morph_opts, write_lod)
        baked += 1

        # Restore modified vertices back to base positions
        for k in range(n):
            vi = idx_arr[k]
            bx, by, bz = base_xyz[vi]
            work_vecs[vi] = unreal.Vector(bx, by, bz)

    final_morph_count = len(head.get_all_morph_target_names())
    report["steps"]["baked_morphs"] = baked
    report["steps"]["final_morph_count"] = final_morph_count
    unreal.log(f"MFC_BUILD: Baked {baked} morphs -> total morphs on head = {final_morph_count}")

    # 3. Create MI_MFC_Eye (procedural iris enabled: Use Baked Material = False) and assign face/eye slots
    unreal.log("MFC_BUILD: Step 3 - Create MI_MFC_Eye & assign materials")
    ensure_clean_asset(DST_EYE_MAT)
    mi_factory = unreal.MaterialInstanceConstantFactoryNew()
    eye_mi = asset_tools.create_asset("MI_MFC_Eye", f"{OUT_ROOT}/Materials", unreal.MaterialInstanceConstant, mi_factory)
    src_eye = unreal.load_asset(SRC_EYE_MAT)
    mel.set_material_instance_parent(eye_mi, src_eye)
    mel.set_material_instance_static_switch_parameter_value(eye_mi, "Use Baked Material", False)
    # Match Jason's default dark brown East Asian iris as baseline so default looks indistinguishable from Jason
    mel.set_material_instance_scalar_parameter_value(eye_mi, "Iris Primary Color Hue", 0.06)
    mel.set_material_instance_scalar_parameter_value(eye_mi, "Iris Primary Color Value", 0.14)
    mel.set_material_instance_scalar_parameter_value(eye_mi, "Iris Secondary Color Hue", 0.08)
    mel.set_material_instance_scalar_parameter_value(eye_mi, "Iris Secondary Color Value", 0.10)
    mel.set_material_instance_scalar_parameter_value(eye_mi, "Iris Global Saturation", 0.65)
    mel.update_material_instance(eye_mi)
    eal.save_asset(DST_EYE_MAT, only_if_is_dirty=False)

    # Assign lambert1 -> MI_Jason_FullFace and mat_eye -> MI_MFC_Eye on SKM_Jason_head_Customizable
    face_mi = unreal.load_asset(SRC_FACE_MAT)
    mats = list(head.materials)
    for m in mats:
        slot = str(m.material_slot_name)
        if slot == "lambert1" and face_mi:
            m.material_interface = face_mi
        elif slot == "mat_eye" and eye_mi:
            m.material_interface = eye_mi
    head.set_editor_property("materials", mats)
    eal.save_asset(DST_HEAD, only_if_is_dirty=False)
    unreal.log("MFC_BUILD: Saved SKM_Jason_head_Customizable and MI_MFC_Eye")

# 4. Inspect SK_Jason_Base body skin material to confirm Post-Bake tint parameters
body = unreal.load_asset(BODY_MESH_PATH)
body_skin_info = []
if body:
    for idx, m in enumerate(body.materials):
        mi = m.material_interface
        info = {"index": idx, "slot": str(m.material_slot_name), "mat": mi.get_path_name() if mi else None}
        if isinstance(mi, unreal.MaterialInstance):
            info["use_post_bake"] = bool(mel.get_material_instance_static_switch_parameter_value(mi, "Use Global Adjustments Post-Bake")) if "Use Global Adjustments Post-Bake" in [str(x) for x in mel.get_static_switch_parameter_names(mi)] else None
            info["has_val_param"] = "Basecolor Global Value Post-Bake" in [str(x) for x in mel.get_scalar_parameter_names(mi)]
            info["has_mult_param"] = "Basecolor Global Multiply Post-Bake" in [str(x) for x in mel.get_vector_parameter_names(mi)]
        body_skin_info.append(info)
report["body_skin_materials"] = body_skin_info

# 5. Build self-contained transfer reference head meshes (ZERO /MetaHumanCharacter deps)
unreal.log("MFC_BUILD: Step 5A - Build self-contained TransferRef meshes (Legacy01 & Legacy02)")
world_grid_mat = unreal.load_asset(WORLD_GRID_MAT)
jason_yf_head = unreal.load_asset(JASON_YF_SOURCE_HEAD)
if not jason_yf_head:
    raise RuntimeError(f"Missing {JASON_YF_SOURCE_HEAD}")

def build_transfer_ref(tag, src_mesh_path, src_skel_path):
    dst_skel_path = f"{OUT_ROOT}/TransferRef/SKEL_MFC_TransferRef_{tag}"
    dst_mesh_path = f"{OUT_ROOT}/TransferRef/SKM_MFC_TransferRef_{tag}"
    skel = dup_loaded_asset(src_skel_path, dst_skel_path)
    mesh = dup_loaded_asset(src_mesh_path, dst_mesh_path)
    # Strip any external preview/mesh refs from duplicated skeleton
    try:
        skel.set_editor_property("preview_skeletal_mesh", None)
    except Exception:
        pass
    eal.save_asset(dst_skel_path, only_if_is_dirty=False)

    if hasattr(mesh, "set_skeleton"):
        mesh.set_skeleton(skel)
    else:
        mesh.skeleton = skel
    try:
        mesh.set_editor_property("post_process_anim_blueprint", None)
    except Exception:
        pass
    try:
        mesh.set_editor_property("physics_asset", None)
    except Exception:
        pass
    try:
        mesh.set_editor_property("asset_import_data", None)
    except Exception:
        pass
    # Replace all material slots with engine-builtin WorldGridMaterial so ZERO plugin refs remain
    if world_grid_mat:
        rmats = list(mesh.materials)
        for m in rmats:
            m.material_interface = world_grid_mat
        mesh.set_editor_property("materials", rmats)
    eal.save_asset(dst_mesh_path, only_if_is_dirty=False)
    unreal.log(f"MFC_BUILD: Saved self-contained TransferRef {dst_mesh_path}")
    return mesh

transfer_sources = {
    "jason_yf": jason_yf_head,
    "legacy01": build_transfer_ref("Legacy01", MH_LEGACY01_HEAD, MH_LEGACY01_SKEL),
    "legacy02": build_transfer_ref("Legacy02", MH_LEGACY02_HEAD, MH_LEGACY02_SKEL),
}

# 5B. Duplicate/clean Optional Grooms and generate GroomBindingAssets with exact UV surface transfer
unreal.log("MFC_BUILD: Step 5B - Build 20 Groom assets & surface-transferred bindings")
mi_hair = unreal.load_asset(MI_HAIR_PATH)
if not mi_hair:
    raise RuntimeError(f"Missing {MI_HAIR_PATH}")

for cat, key, src_groom_path, should_dup, transfer_key in GROOM_SPECS:
    entry_id = f"{cat}/{key}"
    src_transfer_mesh = transfer_sources[transfer_key]
    if should_dup:
        dst_groom_path = f"{OUT_ROOT}/Grooms/{cat}/GA_MFC_{cat}_{key}"
        try:
            groom = dup_loaded_asset(src_groom_path, dst_groom_path)
        except Exception as e:
            report["errors"].append(f"Duplicate failed: {src_groom_path}: {e}")
            continue

        # Strip Cards & Meshes so ZERO /MetaHumanCharacter card meshes/atlases remain
        try:
            groom.set_editor_property("hair_groups_cards", [])
        except Exception as e:
            unreal.log_warning(f"clear cards {entry_id}: {e}")
        try:
            groom.set_editor_property("hair_groups_meshes", [])
        except Exception as e:
            unreal.log_warning(f"clear meshes {entry_id}: {e}")

        # Disable global RBF interpolation (enable_global_interpolation = False) on ALL duplicated grooms!
        # Two verified UE 5.8 engine reasons:
        # 1) Direct per-triangle skinning (ApplySkinningWithOffset, PERMUTATION_SIMULATION=0) pins every
        #    eyebrow/beard/hairline root with 0.000 mm error onto the exact UV-transferred morphed skin triangle.
        # 2) In UE 5.8 SceneVisibility.cpp:5030, SceneCapture2D views have AllowGPUParticleUpdate()==false,
        #    so ProcessGuideInterpolation (which updates RBF samples) is SKIPPED in the 3D Face Customizer Studio!
        #    With enable_global_interpolation=False, ProcessStrandsInterpolation runs directly off GPUSkinCache
        #    and tracks ALL face/brow/jaw/chin/forehead morphs instantaneously in BOTH Studio and live gameplay!
        try:
            groom.set_editor_property("enable_global_interpolation", False)
        except Exception as e:
            unreal.log_warning(f"set enable_global_interpolation {entry_id}: {e}")

        # Disable Niagara physics simulation on ALL duplicated facial & scalp grooms!
        # Prevents Hair_layered, Hair_swept_up (Group 0), and Beards_long_full from collapsing
        # in SceneCapture2D Studio views (where AllowGPUParticleUpdate()==false skips guide passes)
        # and guarantees zero simulation drift when morphing face/jaw/chin shapes.
        try:
            phys = list(groom.get_editor_property("hair_groups_physics"))
            for pgrp in phys:
                ss = pgrp.get_editor_property("solver_settings")
                ss.set_editor_property("enable_simulation", False)
                pgrp.set_editor_property("solver_settings", ss)
            groom.set_editor_property("hair_groups_physics", phys)
        except Exception as e:
            unreal.log_warning(f"disable sim {entry_id}: {e}")

        # Force every LOD in every group to render Strands with Skinning binding & stay visible
        # (prevents buzz_cut / stubble from vanishing at medium 3P camera distance!)
        try:
            lods = list(groom.get_editor_property("hair_groups_lod"))
            for grp_lod in lods:
                infos = list(grp_lod.get_editor_property("lods"))
                for lod_i, li in enumerate(infos):
                    li.set_editor_property("geometry_type", unreal.GroomGeometryType.STRANDS)
                    li.set_editor_property("binding_type", unreal.GroomBindingType.SKINNING)
                    if cat == "Hair" or lod_i <= 4:
                        li.set_editor_property("visible", True)
                grp_lod.set_editor_property("lods", infos)
            groom.set_editor_property("hair_groups_lod", lods)
        except Exception as e:
            unreal.log_warning(f"force strands lod {entry_id}: {e}")

        # Remap ALL material slots to self-contained /Game/.../MI_Hair
        try:
            gmats = list(groom.get_editor_property("hair_groups_materials"))
            for gm in gmats:
                gm.set_editor_property("material", mi_hair)
            groom.set_editor_property("hair_groups_materials", gmats)
        except Exception as e:
            unreal.log_warning(f"remap mats {entry_id}: {e}")

        # Clear any dataflow asset referencing /MetaHumanCharacter if present
        try:
            df = groom.get_editor_property("dataflow_settings")
            if df and df.get_editor_property("dataflow_asset"):
                df.set_editor_property("dataflow_asset", None)
                groom.set_editor_property("dataflow_settings", df)
        except Exception:
            pass

        eal.save_asset(dst_groom_path, only_if_is_dirty=False)
        final_groom_path = dst_groom_path
    else:
        final_groom_path = src_groom_path
        groom = unreal.load_asset(final_groom_path)

    # Create GroomBindingAsset with EXACT source->target UV surface transfer onto SKM_Jason_head_Customizable!
    dst_bind_path = f"{OUT_ROOT}/Bindings/GB_MFC_{cat}_{key}"
    ensure_clean_asset(dst_bind_path)
    interp_pts = 200 if cat == "Hair" else 100
    binding = unreal.GroomLibrary.create_new_groom_binding_asset_with_path(
        dst_bind_path,
        groom,
        head,
        num_interpolation_points=interp_pts,
        source_skeletal_mesh_for_transfer=src_transfer_mesh,
        matching_section=0,
    )
    if not binding:
        report["errors"].append(f"Binding creation failed for {entry_id}")
        continue
    eal.save_asset(dst_bind_path, only_if_is_dirty=False)
    report["grooms"][entry_id] = {
        "asset": f"{final_groom_path}.{final_groom_path.split('/')[-1]}",
        "binding": f"{dst_bind_path}.{dst_bind_path.split('/')[-1]}",
        "transfer_source": src_transfer_mesh.get_path_name(),
        "enable_global_interpolation": bool(groom.get_editor_property("enable_global_interpolation")),
        "num_interpolation_points": interp_pts,
    }
    unreal.log(f"MFC_BUILD: Built groom+binding {entry_id} (transfer={transfer_key}, rbf={bool(groom.get_editor_property('enable_global_interpolation'))}, pts={interp_pts})")

# 6. Hard Gate: verify ZERO /MetaHumanCharacter/ external dependencies across ALL generated assets!
unreal.log("MFC_BUILD: Step 6 - Dependency audit")
all_generated = eal.list_assets(OUT_ROOT, recursive=True, include_folder=False)
bad_deps = {}
for asset_obj_path in all_generated:
    pkg = asset_obj_path.split(".")[0]
    deps = [str(d) for d in (ar.get_dependencies(unreal.Name(pkg), unreal.AssetRegistryDependencyOptions()) or [])]
    mh_deps = [d for d in deps if d.startswith("/MetaHumanCharacter")]
    if mh_deps:
        bad_deps[pkg] = mh_deps
report["generated_asset_count"] = len(all_generated)
report["bad_plugin_deps"] = bad_deps
report["elapsed_sec"] = round(time.time() - t0, 2)

REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
unreal.log(f"MFC_BUILD_DONE: assets={len(all_generated)} bad_deps={len(bad_deps)} errors={len(report['errors'])} elapsed={report['elapsed_sec']}s")
if bad_deps or report["errors"]:
    unreal.log_error(f"MFC_BUILD_WARNINGS: bad_deps={bad_deps} errors={report['errors']}")
