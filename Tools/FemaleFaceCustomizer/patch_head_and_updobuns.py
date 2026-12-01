"""Surgical AuthorHost asset update:
1. Re-bake refined MFC_Sculpt_JawWidth & MFC_Sculpt_CheekWidth onto SKM_Kaitlin_head_Customizable (preserving DNA/RigLogic and all other morphs/bindings).
2. Boost GA_FFC_Hair_updo_buns root width & hair_shadow_density=1.0 so forehead scalp does not bleed pale under front key light.
3. Verify zero /MetaHumanCharacter dependencies across all FemaleFaceCustomizer20261130 assets.
"""

import array
import json
import pathlib
import unreal

MORPH_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130/MorphData")
OUT_ROOT = "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130"
HEAD_PATH = f"{OUT_ROOT}/SKM_Kaitlin_head_Customizable"
UPDO_BUNS_PATH = f"{OUT_ROOT}/Grooms/Hair/GA_FFC_Hair_updo_buns"

eal = unreal.EditorAssetLibrary
ar = unreal.AssetRegistryHelpers.get_asset_registry()

# 1. Re-bake refined JawWidth & CheekWidth morphs on SKM_Kaitlin_head_Customizable
head = unreal.load_asset(HEAD_PATH)
if not head:
    raise RuntimeError(f"Failed to load {HEAD_PATH}")

manifest = json.loads((MORPH_DIR / "morph_manifest.json").read_text(encoding="utf-8"))
dm = unreal.DynamicMesh()
from_opts = unreal.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True)
lod = unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL, lod_index=0)
dm, outcome = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(head, dm, from_opts, lod)
_, vlist, _ = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
base_vecs = list(unreal.GeometryScript_List.convert_vector_list_to_array(vlist))
if len(base_vecs) != manifest["total_verts"]:
    raise RuntimeError(f"Vertex count mismatch: {len(base_vecs)} != {manifest['total_verts']}")

base_xyz = [(float(v.x), float(v.y), float(v.z)) for v in base_vecs]
work_vecs = [unreal.Vector(x, y, z) for x, y, z in base_xyz]

morph_opts = unreal.GeometryScriptCopyMorphTargetToAssetOptions()
morph_opts.set_editor_property("overwrite_existing_target", True)
morph_opts.set_editor_property("emit_transaction", False)
morph_opts.set_editor_property("copy_normals", True)
write_lod = unreal.GeometryScriptMeshWriteLOD(write_hi_res_source=False, lod_index=0)
norm_opts = unreal.GeometryScriptCalculateNormalsOptions(angle_weighted=True, area_weighted=True)

targets = ["MFC_Sculpt_JawWidth", "MFC_Sculpt_CheekWidth"]
for idx_t, mname in enumerate(targets):
    morph_opts.set_editor_property("defer_mesh_post_edit_change", idx_t < len(targets) - 1)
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

    for k in range(n):
        vi = idx_arr[k]
        bx, by, bz = base_xyz[vi]
        work_vecs[vi] = unreal.Vector(bx, by, bz)

eal.save_asset(HEAD_PATH, only_if_is_dirty=False)
final_morphs = len(head.get_all_morph_target_names())
dna_count = len(head.get_editor_property("asset_user_data"))
unreal.log(f"PATCH_OK: Head saved; morphs={final_morphs}, asset_user_data={dna_count}")

# 2. Boost GA_FFC_Hair_updo_buns root density & shadow density
groom = unreal.load_asset(UPDO_BUNS_PATH)
if not groom:
    raise RuntimeError(f"Failed to load {UPDO_BUNS_PATH}")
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
eal.save_asset(UPDO_BUNS_PATH, only_if_is_dirty=False)
unreal.log("PATCH_OK: GA_FFC_Hair_updo_buns saved with boosted root density & hair_shadow_density=1.0")

# 3. Verify zero /MetaHumanCharacter deps across OUT_ROOT
bad_deps = {}
dep_opts = unreal.AssetRegistryDependencyOptions(
    include_soft_package_references=True,
    include_hard_package_references=True,
    include_searchable_names=False,
    include_soft_management_references=False,
)
for pkg in eal.list_assets(OUT_ROOT, recursive=True, include_folder=False):
    pkg_name = pkg.split(".")[0]
    deps = [str(d) for d in (ar.get_dependencies(unreal.Name(pkg_name), dep_opts) or [])]
    bad = [d for d in deps if d.startswith("/MetaHumanCharacter")]
    if bad:
        bad_deps[pkg_name] = bad
if bad_deps:
    raise RuntimeError(f"Forbidden /MetaHumanCharacter deps found: {bad_deps}")
unreal.log("PATCH_DONE: 0 /MetaHumanCharacter deps verified")
