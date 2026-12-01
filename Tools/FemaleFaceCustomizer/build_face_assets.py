"""Build SKM_Kaitlin_head_Customizable (40 MFC_* morphs), MI_FFC_EyeL/R, TransferRef, and 21 self-contained Female Groom bindings in AuthorHost."""

import array
import json
import os
import pathlib
import time
import unreal

MORPH_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130/MorphData")
REPORT_PATH = pathlib.Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130/build_report.json")

OUT_ROOT = "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130"
SRC_HEAD = "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Face/SKM_MHC_Kaitlin_FaceMesh"
DST_HEAD = f"{OUT_ROOT}/SKM_Kaitlin_head_Customizable"
SRC_EYEL_MAT = "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Face/Materials/MI_EyeL_Baked"
SRC_EYER_MAT = "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Face/Materials/MI_EyeR_Baked"
DST_EYEL_MAT = f"{OUT_ROOT}/Materials/MI_FFC_EyeL"
DST_EYER_MAT = f"{OUT_ROOT}/Materials/MI_FFC_EyeR"
MI_HAIR_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Common/Materials/MI_Hair"
BODY_MESH_PATH = "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base"

MH_LEGACY01_HEAD = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy01"
MH_LEGACY01_SKEL = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy01_Skeleton"
MH_LEGACY02_HEAD = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy02"
MH_LEGACY02_SKEL = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy02_Skeleton"
WORLD_GRID_MAT = "/Engine/EngineMaterials/WorldGridMaterial"

# Curated 21 Female Groom catalog: (category, key, source_groom_path, duplicate_groom_bool, transfer_source_key)
# transfer_source_key verified against raw binary official UE 5.8 *_Binding.uasset files:
#   "kaitlin_native" -> None (groom already authored directly on SKM_MHC_Kaitlin_FaceMesh!)
#   "legacy01"       -> self-contained copy of SKM_Groom_Head_Legacy01
#   "legacy02"       -> self-contained copy of SKM_Groom_Head_Legacy02
GROOM_SPECS = [
    # 10 Female Hairstyles (all duplicated into OUT_ROOT with enable_global_interpolation=False, sim=False, MI_Hair)
    ("Hair", "long_straight", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Hair_L_Straight", True, "kaitlin_native"),
    ("Hair", "long_bangs", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_L_StraightBangs/Hair_L_StraightBangs", True, "legacy01"),
    ("Hair", "low_ponytail", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_LowPonytail/Hair_S_LowPonytail", True, "legacy01"),
    ("Hair", "updo_bun", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Updo/Hair_S_Updo", True, "legacy01"),
    ("Hair", "updo_buns", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_UpdoBuns/Hair_S_UpdoBuns", True, "legacy01"),
    ("Hair", "updo_braids", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_UpdoBraids/Hair_S_UpdoBraids", True, "legacy01"),
    ("Hair", "bob_straight", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_M_BobStraight/Hair_M_BobStraight", True, "legacy01"),
    ("Hair", "bob_bangs", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_M_BobBangs/Hair_M_BobBangs", True, "legacy01"),
    ("Hair", "bob_curly", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_M_BobCurly/Hair_M_BobCurly", True, "legacy01"),
    ("Hair", "pixie", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Pixie/Hair_S_Pixie", True, "legacy01"),
    # 5 Female Eyebrows
    ("Eyebrows", "default", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Eyebrows_L_Shaded", True, "kaitlin_native"),
    ("Eyebrows", "slight_arch", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_SlightArch/Eyebrows_M_SlightArch", True, "legacy01"),
    ("Eyebrows", "fine", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_Fine/Eyebrows_M_Fine", True, "legacy01"),
    ("Eyebrows", "flat_thin", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_S_FlatThin/Eyebrows_S_FlatThin", True, "legacy02"),
    ("Eyebrows", "natural", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_Natural/Eyebrows_M_Natural", True, "legacy01"),
    # 6 Female Eyelashes (indexed via BeardStyleId 0..5 -> eyelash_styles on Kaitlin)
    ("Eyelashes", "thick_curl", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Eyelashes_L_ThickCurl", True, "kaitlin_native"),
    ("Eyelashes", "curl", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_L_Curl/Eyelashes_L_Curl", True, "legacy01"),
    ("Eyelashes", "slight_curl", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_L_SlightCurl/Eyelashes_L_SlightCurl", True, "legacy01"),
    ("Eyelashes", "fine", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_S_Fine/Eyelashes_S_Fine", True, "legacy01"),
    ("Eyelashes", "thin", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_S_Thin/Eyelashes_S_Thin", True, "legacy02"),
    ("Eyelashes", "sparse", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_S_Sparse/Eyelashes_S_Sparse", True, "legacy02"),
]

t0 = time.time()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
ar = unreal.AssetRegistryHelpers.get_asset_registry()
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
report = {"steps": {}, "grooms": {}, "errors": []}
REBUILD_GROOMS_ONLY = os.environ.get("FFC_REBUILD_GROOMS_ONLY", "0") == "1"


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

if REBUILD_GROOMS_ONLY and eal.does_asset_exist(DST_HEAD) and eal.does_asset_exist(DST_EYEL_MAT) and eal.does_asset_exist(DST_EYER_MAT):
    unreal.log("FFC_BUILD: Reusing existing SKM_Kaitlin_head_Customizable & MI_FFC_EyeL/R")
    head = unreal.load_asset(DST_HEAD)
    report["steps"]["reused_head"] = True
    report["steps"]["final_morph_count"] = len(head.get_all_morph_target_names())
else:
    # 1. Duplicate SKM_MHC_Kaitlin_FaceMesh -> SKM_Kaitlin_head_Customizable
    unreal.log("FFC_BUILD: Step 1 - Duplicate SKM_MHC_Kaitlin_FaceMesh")
    ensure_clean_asset(DST_HEAD)
    if not eal.duplicate_asset(SRC_HEAD, DST_HEAD):
        raise RuntimeError(f"Failed to duplicate {SRC_HEAD} -> {DST_HEAD}")
    head = unreal.load_asset(DST_HEAD)
    base_morph_count = len(head.get_all_morph_target_names())
    report["steps"]["base_morph_count"] = base_morph_count
    unreal.log(f"FFC_BUILD: Duplicated Kaitlin head with {base_morph_count} existing morphs")

    # Inspect and tune LOD1+ screen sizes so hero face morphs stay active on LOD0 across studio & gameplay distances
    try:
        skel_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
        lod_count = skel_sub.get_lod_count(head)
        report["steps"]["lod_count"] = lod_count
        lod_info = list(head.get_editor_property("lod_info"))
        orig_ss = []
        for idx_l, li in enumerate(lod_info):
            ss_prop = li.get_editor_property("screen_size")
            orig_ss.append(float(ss_prop.default))
            if idx_l == 1 and float(ss_prop.default) > 0.06:
                ss_prop.default = 0.06
                li.set_editor_property("screen_size", ss_prop)
            elif idx_l >= 2 and float(ss_prop.default) > 0.04:
                ss_prop.default = max(0.01, 0.04 / idx_l)
                li.set_editor_property("screen_size", ss_prop)
        head.set_editor_property("lod_info", lod_info)
        report["steps"]["orig_lod_screen_sizes"] = orig_ss
        unreal.log(f"FFC_BUILD: Tuned LOD screen sizes from {orig_ss} -> LOD1=0.06 so LOD0 morphs stay crisp")
    except Exception as e:
        unreal.log_warning(f"FFC_BUILD: LOD screen_size tuning skipped: {e}")

    # 2. Bake 40 MFC_* Morph Targets onto SKM_Kaitlin_head_Customizable LOD0 via GeometryScript
    unreal.log("FFC_BUILD: Step 2 - Bake 40 MFC_* morph targets onto LOD0")
    manifest = json.loads((MORPH_DIR / "morph_manifest.json").read_text(encoding="utf-8"))

    dm = unreal.DynamicMesh()
    from_opts = unreal.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True)
    lod = unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL, lod_index=0)
    dm, outcome = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(head, dm, from_opts, lod)
    _, vlist, _ = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    base_vecs = list(unreal.GeometryScript_List.convert_vector_list_to_array(vlist))
    vcount = len(base_vecs)
    unreal.log(f"FFC_BUILD: DynamicMesh loaded vcount={vcount} outcome={outcome}")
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

        for k in range(n):
            vi = idx_arr[k]
            bx, by, bz = base_xyz[vi]
            work_vecs[vi] = unreal.Vector(bx, by, bz)

    final_morph_count = len(head.get_all_morph_target_names())
    report["steps"]["baked_morphs"] = baked
    report["steps"]["final_morph_count"] = final_morph_count
    unreal.log(f"FFC_BUILD: Baked {baked} morphs -> total morphs on Kaitlin head = {final_morph_count}")

    # 3. Create MI_FFC_EyeL & MI_FFC_EyeR (Use Baked Material = False, inheriting Kaitlin's native emerald-hazel defaults!)
    unreal.log("FFC_BUILD: Step 3 - Create MI_FFC_EyeL & MI_FFC_EyeR and assign to eye slots")
    mi_factory = unreal.MaterialInstanceConstantFactoryNew()

    def build_eye_mi(dst_path, asset_name, src_parent_path):
        ensure_clean_asset(dst_path)
        mi = asset_tools.create_asset(asset_name, f"{OUT_ROOT}/Materials", unreal.MaterialInstanceConstant, mi_factory)
        parent = unreal.load_asset(src_parent_path)
        if not parent:
            raise RuntimeError(f"Missing source eye parent: {src_parent_path}")
        mel.set_material_instance_parent(mi, parent)
        mel.set_material_instance_static_switch_parameter_value(mi, "Use Baked Material", False)
        mel.update_material_instance(mi)
        eal.save_asset(dst_path, only_if_is_dirty=False)
        return mi

    eyeL_mi = build_eye_mi(DST_EYEL_MAT, "MI_FFC_EyeL", SRC_EYEL_MAT)
    eyeR_mi = build_eye_mi(DST_EYER_MAT, "MI_FFC_EyeR", SRC_EYER_MAT)

    mats = list(head.materials)
    assigned_eyes = []
    for m in mats:
        slot = str(m.material_slot_name)
        if slot == "eyeLeft_shader_shader":
            m.material_interface = eyeL_mi
            assigned_eyes.append(slot)
        elif slot == "eyeRight_shader_shader":
            m.material_interface = eyeR_mi
            assigned_eyes.append(slot)
    head.set_editor_property("materials", mats)
    eal.save_asset(DST_HEAD, only_if_is_dirty=False)
    report["steps"]["assigned_eye_slots"] = assigned_eyes
    unreal.log(f"FFC_BUILD: Saved SKM_Kaitlin_head_Customizable & MI_FFC_EyeL/R (slots={assigned_eyes})")

# 4. Verify SK_Kaitlin_Base skin materials have Post-Bake global tint enabled
body = unreal.load_asset(BODY_MESH_PATH)
body_skin_info = []
if body:
    for idx, m in enumerate(body.materials):
        mi = m.material_interface
        if idx < 3:  # summarize representative slots (all 17 share MI_Body_Baked)
            info = {"index": idx, "slot": str(m.material_slot_name), "mat": mi.get_path_name() if mi else None}
            if isinstance(mi, unreal.MaterialInstance):
                sw = [str(x) for x in mel.get_static_switch_parameter_names(mi)]
                sc = [str(x) for x in mel.get_scalar_parameter_names(mi)]
                vc = [str(x) for x in mel.get_vector_parameter_names(mi)]
                info["use_post_bake"] = bool(mel.get_material_instance_static_switch_parameter_value(mi, "Use Global Adjustments Post-Bake")) if "Use Global Adjustments Post-Bake" in sw else None
                info["has_val_param"] = "Basecolor Global Value Post-Bake" in sc
                info["has_mult_param"] = "Basecolor Global Multiply Post-Bake" in vc
            body_skin_info.append(info)
report["body_skin_materials"] = body_skin_info

# 5A. Build self-contained transfer reference head meshes (ZERO /MetaHumanCharacter deps)
unreal.log("FFC_BUILD: Step 5A - Build self-contained TransferRef meshes (Legacy01 & Legacy02)")
world_grid_mat = unreal.load_asset(WORLD_GRID_MAT)


def build_transfer_ref(tag, src_mesh_path, src_skel_path):
    dst_skel_path = f"{OUT_ROOT}/TransferRef/SKEL_FFC_TransferRef_{tag}"
    dst_mesh_path = f"{OUT_ROOT}/TransferRef/SKM_FFC_TransferRef_{tag}"
    skel = dup_loaded_asset(src_skel_path, dst_skel_path)
    mesh = dup_loaded_asset(src_mesh_path, dst_mesh_path)
    try:
        skel.set_editor_property("preview_skeletal_mesh", None)
    except Exception:
        pass
    eal.save_asset(dst_skel_path, only_if_is_dirty=False)

    if hasattr(mesh, "set_skeleton"):
        mesh.set_skeleton(skel)
    else:
        mesh.skeleton = skel
    for prop in ("post_process_anim_blueprint", "physics_asset", "asset_import_data"):
        try:
            mesh.set_editor_property(prop, None)
        except Exception:
            pass
    if world_grid_mat:
        rmats = list(mesh.materials)
        for m in rmats:
            m.material_interface = world_grid_mat
        mesh.set_editor_property("materials", rmats)
    eal.save_asset(dst_mesh_path, only_if_is_dirty=False)
    unreal.log(f"FFC_BUILD: Saved self-contained TransferRef {dst_mesh_path}")
    return mesh


transfer_sources = {
    "kaitlin_native": None,
    "legacy01": build_transfer_ref("Legacy01", MH_LEGACY01_HEAD, MH_LEGACY01_SKEL),
    "legacy02": build_transfer_ref("Legacy02", MH_LEGACY02_HEAD, MH_LEGACY02_SKEL),
}

# 5B. Duplicate/clean all 21 Female Grooms and generate GroomBindingAssets with exact UV surface transfer
unreal.log("FFC_BUILD: Step 5B - Build 21 Female Groom assets & surface-transferred bindings")
mi_hair = unreal.load_asset(MI_HAIR_PATH)
if not mi_hair:
    raise RuntimeError(f"Missing Kaitlin native MI_Hair: {MI_HAIR_PATH}")

for cat, key, src_groom_path, should_dup, transfer_key in GROOM_SPECS:
    entry_id = f"{cat}/{key}"
    src_transfer_mesh = transfer_sources[transfer_key]
    if should_dup:
        dst_groom_path = f"{OUT_ROOT}/Grooms/{cat}/GA_FFC_{cat}_{key}"
        try:
            groom = dup_loaded_asset(src_groom_path, dst_groom_path)
        except Exception as e:
            report["errors"].append(f"Duplicate failed: {src_groom_path}: {e}")
            continue

        # Strip Cards & Meshes so ZERO /MetaHumanCharacter card meshes/atlases remain
        for prop in ("hair_groups_cards", "hair_groups_meshes"):
            try:
                groom.set_editor_property(prop, [])
            except Exception as e:
                unreal.log_warning(f"clear {prop} {entry_id}: {e}")

        # Disable global RBF interpolation for exact per-triangle morph tracking in Studio & live gameplay
        try:
            groom.set_editor_property("enable_global_interpolation", False)
        except Exception as e:
            unreal.log_warning(f"set enable_global_interpolation {entry_id}: {e}")

        # Disable Niagara simulation so SceneCapture2D Studio never collapses strands and morphing never drifts
        try:
            phys = list(groom.get_editor_property("hair_groups_physics"))
            for pgrp in phys:
                ss = pgrp.get_editor_property("solver_settings")
                ss.set_editor_property("enable_simulation", False)
                pgrp.set_editor_property("solver_settings", ss)
            groom.set_editor_property("hair_groups_physics", phys)
        except Exception as e:
            unreal.log_warning(f"disable sim {entry_id}: {e}")

        # Force Strands + Skinning + Visible across LODs so lashes/brows/short hair never vanish at gameplay distances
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

        # Remap ALL material slots to self-contained Kaitlin native MI_Hair (M_hair_v4)
        try:
            gmats = list(groom.get_editor_property("hair_groups_materials"))
            for gm in gmats:
                gm.set_editor_property("material", mi_hair)
            groom.set_editor_property("hair_groups_materials", gmats)
        except Exception as e:
            unreal.log_warning(f"remap mats {entry_id}: {e}")

        # Boost updo_buns swept-back hairline strand width/root-scale/shadow-density so bare pale forehead scalp doesn't bleed through under front key light
        if cat == "Hair" and key == "updo_buns":
            try:
                grends = list(groom.get_editor_property("hair_groups_rendering"))
                for idx_r, gr in enumerate(grends):
                    geo = gr.get_editor_property("geometry_settings")
                    sh = gr.get_editor_property("shadow_settings")
                    geo.set_editor_property("hair_width", 0.0145 if idx_r != 1 else 0.0125)
                    geo.set_editor_property("hair_root_scale", 1.25)
                    sh.set_editor_property("hair_shadow_density", 1.0)
                    gr.set_editor_property("geometry_settings", geo)
                    gr.set_editor_property("shadow_settings", sh)
                groom.set_editor_property("hair_groups_rendering", grends)
                unreal.log("FFC_BUILD: Boosted updo_buns root density & hair_shadow_density=1.0")
            except Exception as e:
                unreal.log_warning(f"boost updo_buns {entry_id}: {e}")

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

    # Create GroomBindingAsset with EXACT source->target UV surface transfer onto SKM_Kaitlin_head_Customizable
    dst_bind_path = f"{OUT_ROOT}/Bindings/GB_FFC_{cat}_{key}"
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
        "transfer_source": src_transfer_mesh.get_path_name() if src_transfer_mesh else "kaitlin_native(None)",
        "enable_global_interpolation": bool(groom.get_editor_property("enable_global_interpolation")),
        "num_interpolation_points": interp_pts,
    }
    unreal.log(f"FFC_BUILD: Built groom+binding {entry_id} (transfer={transfer_key}, rbf={bool(groom.get_editor_property('enable_global_interpolation'))}, pts={interp_pts})")

# 6. Hard Gate: verify ZERO /MetaHumanCharacter/ external dependencies across ALL generated assets!
unreal.log("FFC_BUILD: Step 6 - Dependency audit")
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
unreal.log(f"FFC_BUILD_DONE: assets={len(all_generated)} bad_deps={len(bad_deps)} errors={len(report['errors'])} elapsed={report['elapsed_sec']}s")
if bad_deps or report["errors"]:
    unreal.log_error(f"FFC_BUILD_WARNINGS: bad_deps={bad_deps} errors={report['errors']}")
