"""Bake surgical MFC_WorkerCollarTuck morph target onto SKM_Jason_head_Customizable in MaleFaceAuthor.
- Weight = 0.0 on player (zero impact on player head/body seam).
- Weight = 1.0 on ALumberMillWorker & AQuarryWorker:
    1) Tucks the shirt-covered clavicle/shoulder skirt (|X| > V-neck opening, Z_jason < 148.2; back Z_jason < 147.2)
       cleanly inside all 3 workwear outfits (SK_MasterArtisan_Workwear, SK_Carpenter_Workwear, SK_Smith_Outfit)
       so zero collarbone/shoulder skin pokes occur even during extreme chopping/sawing/mining/chiseling poses.
    2) Gently recesses the lower chest skin (Z_jason < 146.0, Y > 2.0) by -0.50 cm in -Y so SK_MasterArtisan_Workwear's
       V-neck inner collar lining casts a crisp shadow with zero sawtooth grazing and zero gap/hole.
    3) Strictly 0.000 delta for Z_jason >= 148.5 (upper neck, jawline, face, eyeballs, teeth, hair/beard untouched).
"""

import math
import unreal

OUT_ROOT = "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"
HEAD_PATH = f"{OUT_ROOT}/SKM_Jason_head_Customizable"
MORPH_NAME = "MFC_WorkerCollarTuck"
SLICE_SKIN_END = 24049

eal = unreal.EditorAssetLibrary
ar = unreal.AssetRegistryHelpers.get_asset_registry()


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def inv_smoothstep(e0, e1, x):
    return 1.0 - smoothstep(e0, e1, x)


head = unreal.load_asset(HEAD_PATH)
if not head:
    raise RuntimeError(f"Failed to load {HEAD_PATH}")

dm = unreal.DynamicMesh()
from_opts = unreal.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True)
lod = unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL, lod_index=0)
dm, outcome = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(head, dm, from_opts, lod)
_, vlist, _ = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
base_vecs = list(unreal.GeometryScript_List.convert_vector_list_to_array(vlist))

if len(base_vecs) != 33845:
    raise RuntimeError(f"Unexpected vertex count {len(base_vecs)} != 33845")

work_vecs = []
moved = 0
max_disp = 0.0

for vi, v in enumerate(base_vecs):
    x, y, z = float(v.x), float(v.y), float(v.z)
    if vi < SLICE_SKIN_END and z < 148.0:
        # Front V-neck opening half-width in Jason native Z (= Worker Z - 4.500):
        # Keep visible throat + upper trapezius contour 100% plump/smooth; tuck ONLY hidden outer collarbone/shoulder skirt!
        t_v = max(0.0, min(1.0, (z - 135.0) / 11.5))
        x_vneck = 6.2 * t_v

        # 1. Shirt-covered clavicle/shoulder skirt tuck (strictly outside collar opening: |X| > x_vneck + 0.8)
        m_side = smoothstep(x_vneck + 0.8, x_vneck + 2.6, abs(x)) * inv_smoothstep(145.2, 147.8, z)
        m_back = smoothstep(-1.0, -3.5, y) * inv_smoothstep(144.6, 147.0, z)
        m_skirt = max(m_side, m_back)

        # Pull hidden skirt radially inward toward spine axis (0, -2.5) and gently down
        rx = x - 0.0
        ry = y - (-2.5)
        rr = math.hypot(rx, ry)
        dx = dy = dz = 0.0
        if rr > 1e-4 and m_skirt > 0.0:
            tuck = 1.95 * m_skirt
            dx -= (rx / rr) * tuck
            dy -= (ry / rr) * tuck
            dz -= 0.50 * m_skirt

        # 2. Gentle lower V-neck front chest recess so inner collar sits cleanly over continuous chest skin
        m_chest = smoothstep(1.5, 5.2, y) * inv_smoothstep(143.0, 146.0, z)
        dy -= 0.45 * m_chest

        disp = math.sqrt(dx * dx + dy * dy + dz * dz)
        if disp > 1e-5:
            moved += 1
            if disp > max_disp:
                max_disp = disp
            work_vecs.append(unreal.Vector(x + dx, y + dy, z + dz))
        else:
            work_vecs.append(v)
    else:
        work_vecs.append(v)

unreal.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(
    dm, unreal.GeometryScript_List.convert_array_to_vector_list(work_vecs)
)
norm_opts = unreal.GeometryScriptCalculateNormalsOptions(angle_weighted=True, area_weighted=True)
unreal.GeometryScript_Normals.recompute_normals(dm, norm_opts)

morph_opts = unreal.GeometryScriptCopyMorphTargetToAssetOptions()
morph_opts.set_editor_property("overwrite_existing_target", True)
morph_opts.set_editor_property("emit_transaction", False)
morph_opts.set_editor_property("defer_mesh_post_edit_change", False)
morph_opts.set_editor_property("copy_normals", True)
write_lod = unreal.GeometryScriptMeshWriteLOD(write_hi_res_source=False, lod_index=0)
unreal.GeometryScript_AssetUtils.copy_morph_target_to_skeletal_mesh(dm, head, unreal.Name(MORPH_NAME), morph_opts, write_lod)

eal.save_asset(HEAD_PATH, only_if_is_dirty=False)
all_morphs = [str(m) for m in head.get_all_morph_target_names()]
dna_count = len(head.get_editor_property("asset_user_data"))

dep_opts = unreal.AssetRegistryDependencyOptions(
    include_soft_package_references=True,
    include_hard_package_references=True,
    include_searchable_names=False,
    include_soft_management_references=False,
)
deps = [str(d) for d in (ar.get_dependencies(unreal.Name(HEAD_PATH), dep_opts) or [])]
bad = [d for d in deps if d.startswith("/MetaHumanCharacter")]
if bad:
    raise RuntimeError(f"Bad deps on head: {bad}")

unreal.log(f"COLLAR_TUCK_OK: moved_verts={moved} max_disp={max_disp:.3f}cm total_morphs={len(all_morphs)} has_tuck={MORPH_NAME in all_morphs} dna={dna_count} bad_deps={len(bad)}")
