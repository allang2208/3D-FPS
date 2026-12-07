"""Scheme A — Import Adaptive Chinstrap SkeletalMesh Helmets (`SKM_TS01_Helmet_{Jason,Kaitlin}_V2`)
with 12 Face-Linked MorphTargets (`MFC_Face_1..6` + 6 Sculpt Sliders) + `head`/`neck_02` Skinning.
Also enables `MATUSAGE_SKELETAL_MESH` & `MATUSAGE_MORPH_TARGETS` on all 11 `M_V2_*` materials
and publishes `skeletal_mesh` + `follow_body_pose: true` to `player_body.json`.
"""
import array
import gc
import hashlib
import json
from pathlib import Path
import unreal as u

P = Path(r"D:\FPS3D\FPSGAME")
SRC = P / "SourceAssets/ModernTacticalSet20261113/HelmetV2_20261206"
DEST = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/HelmetV2_20261206"
PROD = Path(r"F:/FPSGAMEData/ArtProduction/ModernTacticalV2_20261206/Phase1_Helmet")
PROD.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
G = u.GeometryScript_AssetUtils
B = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)


def persist(asset):
    if not asset or not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed to save asset: {asset}")


def enable_skeletal_and_morph_material_usage():
    """Ensure all 11 M_V2_* materials compile cleanly with SkeletalMesh + MorphTargets usage."""
    surf_meta = json.loads((SRC / "surfaces.json").read_text(encoding="utf-8"))
    mat_lookup = {}
    for name in surf_meta.keys():
        pkg = f"{DEST}/Materials/M_V2_{name}"
        mat = u.load_asset(pkg)
        if not mat:
            raise RuntimeError(f"Missing material {pkg}")
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH)
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_MORPH_TARGETS)
        errs = L.recompile_material(mat)
        if errs:
            raise RuntimeError(f"Recompile failed on {pkg}: {errs}")
        persist(mat)
        mat_lookup[name] = mat
        u.log(f"V2_MAT_SKEL_USAGE_OK: {pkg}")
    return mat_lookup


def ensure_lod_policy():
    policy_path = f"{DEST}/Wear/DA_TS01_Helmet_V2_LOD"
    if E.does_asset_exist(policy_path):
        return u.load_asset(policy_path)
    folder, name = policy_path.rsplit("/", 1)
    factory = u.DataAssetFactory()
    factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
    policy = A.create_asset(name, folder, u.SkeletalMeshLODSettings, factory)
    levels = []
    for ratio, screen in ((1.00, 1.00), (0.50, 0.18), (0.20, 0.06)):
        group = u.SkeletalMeshLODGroupSettings()
        settings = group.get_editor_property("reduction_settings")
        for field, value in (
            ("base_lod", 0),
            ("num_of_triangles_percentage", ratio),
            ("num_of_vert_percentage", ratio),
            ("max_bones_per_vertex", 4),
            ("enforce_bone_boundaries", True),
            ("merge_coincident_vert_bones", False),
            ("welding_threshold", 0.0),
            ("recalc_normals", False),
            ("lock_edges", True),
        ):
            settings.set_editor_property(field, value)
        group.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
        group.set_editor_property("reduction_settings", settings)
        levels.append(group)
    policy.set_editor_property("lod_groups", levels)
    persist(policy)
    return policy


def build_dynamic_mesh_with_map(data, native_dm):
    """Build DynamicMesh preserving exact split hard-surface normals/UVs, and return
    `(dm, base_xyz, orig_to_dm_verts)` so morph deltas scatter onto EVERY split vertex 1:1!"""
    positions = []
    base_xyz = []
    normals = []
    uvs = []
    weights = []
    faces = []
    lookup = {}
    orig_to_dm = {}

    src_pos = data["positions"]
    src_nrm = data["normals"]
    src_uv = data["uv"]
    src_w = data["weights"]

    for fi, face in enumerate(data["triangles"]):
        row = []
        for ci, vi in enumerate(face):
            n = src_nrm[fi][ci]
            uv = src_uv[fi][ci]
            key = (vi, round(n[0], 6), round(n[1], 6), round(n[2], 6), round(uv[0], 6), round(uv[1], 6))
            dvi = lookup.get(key)
            if dvi is None:
                dvi = len(positions)
                lookup[key] = dvi
                p = src_pos[vi]
                positions.append(u.Vector(p[0], p[1], p[2]))
                base_xyz.append((float(p[0]), float(p[1]), float(p[2])))
                normals.append(u.Vector(n[0], n[1], n[2]))
                uvs.append(u.Vector2D(uv[0], uv[1]))
                weights.append(src_w[vi])
                orig_to_dm.setdefault(vi, []).append(dvi)
            row.append(dvi)
        faces.append(u.IntVector(row[0], row[1], row[2]))

    dm = u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(
        dm,
        u.GeometryScriptSimpleMeshBuffers(vertices=positions, normals=normals, uv0=uvs, triangles=faces),
        0,
        True,
    )
    B.copy_bones_from_mesh(native_dm, dm)
    B.mesh_create_bone_weights(dm)
    for vi, bindings in enumerate(weights):
        B.set_vertex_bone_weights(
            dm,
            vi,
            [u.GeometryScriptBoneWeight(bone_index=int(bi), weight=float(w)) for bi, w in bindings],
        )
    for ti, slot in enumerate(data["triangle_materials"]):
        u.GeometryScript_Materials.set_triangle_material_id(dm, ti, int(slot), True)
    return dm, base_xyz, orig_to_dm


def build_rig_skeletal_helmet(rig, mat_lookup, policy):
    skel_json = SRC / "Authored" / f"helmet_{rig}_skel.json"
    morph_dir = SRC / "Authored" / f"Morphs_{rig}"
    data = json.loads(skel_json.read_bytes())
    manifest = json.loads((morph_dir / "morph_manifest.json").read_text(encoding="utf-8"))

    donor = u.load_asset(data["donor_skel"])
    if not donor:
        raise RuntimeError(f"Missing donor skeleton mesh: {data['donor_skel']}")

    pkg = f"{DEST}/Wear/SKM_TS01_Helmet_{rig}_V2"
    asset = u.load_asset(pkg)
    if not asset:
        asset = A.duplicate_asset(f"SKM_TS01_Helmet_{rig}_V2", f"{DEST}/Wear", donor)
    if not asset:
        raise RuntimeError(f"Failed creating or loading {pkg}")

    native_dm, status = G.copy_mesh_from_skeletal_mesh(
        donor,
        u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"Failed reading native bones from {data['donor_skel']}")

    dm, base_xyz, orig_to_dm = build_dynamic_mesh_with_map(data, native_dm)
    if dm.get_triangle_count() != len(data["triangles"]):
        raise RuntimeError(f"Triangle count mismatch on {rig}: {dm.get_triangle_count()} != {len(data['triangles'])}")

    mats = [mat_lookup[s.removeprefix("V2_")] for s in data["material_slots"]]

    # Strip donor LODs, physics, post-process anim BP, and old donor morph targets if any
    asset.set_editor_property("physics_asset", None)
    asset.set_editor_property("lod_settings", None)
    try:
        asset.set_editor_property("post_process_anim_blueprint", None)
    except Exception:
        pass
    old_lods = S.get_lod_count(asset)
    if old_lods > 1:
        S.remove_lods(asset, list(range(old_lods - 1, 0, -1)))

    build = S.get_lod_build_settings(asset, 0)
    build.set_editor_property("use_full_precision_u_vs", True)
    build.set_editor_property("recompute_normals", False)
    S.set_lod_build_settings(asset, 0, build)

    opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=mats,
        new_material_slot_names=data["material_slots"],
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, status = G.copy_mesh_to_skeletal_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_skeletal_mesh failed for {pkg}")

    # Generate 3 LODs FIRST (BEFORE baking MorphTargets so RegenerateLOD NEVER overwrites/wipes baked MorphTargets!)
    asset.set_editor_property("lod_settings", policy)
    if not S.regenerate_lod(asset, 3, True, False):
        raise RuntimeError(f"regenerate_lod failed for {pkg}")

    # Re-read the committed LOD0 source DynamicMesh and match EVERY vertex by exact 3D spatial position!
    # (NEVER assume rvi == dvi because copy_mesh_to_skeletal_mesh reorders vertices by material section!)
    dm_ref, status = G.copy_mesh_from_skeletal_mesh(
        asset,
        u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    _, vlist, _ = u.GeometryScript_MeshQueries.get_all_vertex_positions(dm_ref, False)
    ref_vecs = list(u.GeometryScript_List.convert_vector_list_to_array(vlist))
    ref_xyz = [(float(v.x), float(v.y), float(v.z)) for v in ref_vecs]

    # Exact spatial hash lookup from base JSON positions (`data["positions"]`) -> `dm_ref` vertex indices!
    src_pos = data["positions"]
    cell_size = 0.05  # 0.5 mm grid cell
    ref_buckets = {}
    for rvi, (rx, ry, rz) in enumerate(ref_xyz):
        k = (int(round(rx / cell_size)), int(round(ry / cell_size)), int(round(rz / cell_size)))
        ref_buckets.setdefault(k, []).append(rvi)

    # Pre-check how many vertices changed order vs base_xyz (diagnostic)
    direct_mismatch = sum(
        1 for i in range(min(len(ref_xyz), len(base_xyz)))
        if abs(ref_xyz[i][0] - base_xyz[i][0]) + abs(ref_xyz[i][1] - base_xyz[i][1]) + abs(ref_xyz[i][2] - base_xyz[i][2]) > 0.01
    )
    u.log(f"[{rig}] LOD0 ref_verts={len(ref_xyz)} build_verts={len(base_xyz)} direct_index_mismatches={direct_mismatch}")

    # Map every original vertex `oi` -> all matching `rvi` in `dm_ref` within 0.05 cm (0.5 mm)
    orig_to_ref = {}
    for oi, (ox, oy, oz) in enumerate(src_pos):
        cx, cy, cz = int(round(ox / cell_size)), int(round(oy / cell_size)), int(round(oz / cell_size))
        hits = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for rvi in ref_buckets.get((cx + dx, cy + dy, cz + dz), ()):
                        rx, ry, rz = ref_xyz[rvi]
                        if (rx - ox) ** 2 + (ry - oy) ** 2 + (rz - oz) ** 2 <= 0.0025:  # <= 0.05 cm
                            hits.append(rvi)
        if hits:
            orig_to_ref[oi] = hits

    work_vecs = [u.Vector(x, y, z) for x, y, z in ref_xyz]

    morph_opts = u.GeometryScriptCopyMorphTargetToAssetOptions()
    morph_opts.set_editor_property("overwrite_existing_target", True)
    morph_opts.set_editor_property("emit_transaction", False)
    morph_opts.set_editor_property("copy_normals", True)
    write_lod = u.GeometryScriptMeshWriteLOD(write_hi_res_source=False, lod_index=0)

    morph_entries = manifest["morphs"]
    baked_names = []
    for idx_m, entry in enumerate(morph_entries):
        mname = entry["name"]
        is_last = (idx_m == len(morph_entries) - 1)
        morph_opts.set_editor_property("defer_mesh_post_edit_change", not is_last)

        idx_arr = array.array("i")
        idx_arr.frombytes((morph_dir / f"{mname}.idx.i32").read_bytes())
        dlt_arr = array.array("f")
        dlt_arr.frombytes((morph_dir / f"{mname}.dlt.f32").read_bytes())

        touched = []
        max_d_cm = 0.0
        for k in range(len(idx_arr)):
            oi = idx_arr[k]
            dx, dy, dz = float(dlt_arr[3 * k]), float(dlt_arr[3 * k + 1]), float(dlt_arr[3 * k + 2])
            dmag = (dx * dx + dy * dy + dz * dz) ** 0.5
            if dmag > max_d_cm:
                max_d_cm = dmag
            for rvi in orig_to_ref.get(oi, ()):
                bx, by, bz = ref_xyz[rvi]
                work_vecs[rvi] = u.Vector(bx + dx, by + dy, bz + dz)
                touched.append(rvi)

        if len(touched) < 50:
            raise RuntimeError(f"[{rig}] Morph {mname} spatial match failed: touched={len(touched)}")
        u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(
            dm_ref, u.GeometryScript_List.convert_array_to_vector_list(work_vecs)
        )
        _, st_m = G.copy_morph_target_to_skeletal_mesh(dm_ref, asset, u.Name(mname), morph_opts, write_lod)
        if st_m != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"[{rig}] copy_morph_target_to_skeletal_mesh failed on {mname}: {st_m}")
        u.log(f"[{rig}] BAKED_MORPH {mname:24s} touched_dm_verts={len(touched):5d} max_delta_mm={max_d_cm*10.0:.2f}")
        baked_names.append(mname)

        for rvi in touched:
            bx, by, bz = ref_xyz[rvi]
            work_vecs[rvi] = u.Vector(bx, by, bz)

    actual_morphs = [str(n) for n in asset.get_all_morph_target_names()]
    lod_count = S.get_lod_count(asset)
    if len(actual_morphs) < len(baked_names) or lod_count != 3:
        raise RuntimeError(f"[{rig}] Verification failed: morphs={len(actual_morphs)}/{len(baked_names)} lods={lod_count}")

    E.set_metadata_tag(asset, "V2HelmetSchemeA", "SkeletalAdaptiveChinstrap_20261206")
    persist(asset)
    u.log(f"V2_SKEL_HELMET_SAVED: {asset.get_path_name()} tris={len(data['triangles'])} lods={lod_count} morphs={len(actual_morphs)} ({actual_morphs[:4]}...)")

    res = {
        "asset": asset.get_path_name(),
        "skeleton": asset.skeleton.get_path_name(),
        "triangles": len(data["triangles"]),
        "lods": lod_count,
        "morphs": actual_morphs,
    }
    del dm, dm_ref, native_dm, data, asset
    gc.collect()
    u.SystemLibrary.collect_garbage()
    return res


def publish_player_body(skel_results):
    pb_fp = P / "Content/ColdSteelData/player_body.json"
    raw = pb_fp.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    pb = json.loads(raw.decode("utf-8-sig"))

    # Jason
    j_he = pb["head_equipment"]["ue_modern_tactical_helmet"]
    j_he.pop("static_mesh", None)
    j_he["skeletal_mesh"] = skel_results["Jason"]["asset"]
    j_he["follow_body_pose"] = True
    j_he["attach_bone"] = "head"
    j_he["covers_scalp_hair"] = False
    j_he["hat_hair_mode"] = "deep_helmet"
    j_he["fits"]["jason"] = {"location": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}

    # Kaitlin
    k_he = pb["body_variants"]["kaitlin"]["head_equipment"]["ue_modern_tactical_helmet"]
    k_he.pop("static_mesh", None)
    k_he["skeletal_mesh"] = skel_results["Kaitlin"]["asset"]
    k_he["follow_body_pose"] = True
    k_he["attach_bone"] = "head"
    k_he["covers_scalp_hair"] = False
    k_he["hat_hair_mode"] = "deep_helmet"
    k_he["fits"]["kaitlin"] = {"location": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}

    tmp = pb_fp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(pb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8-sig" if bom else "utf-8")
    tmp.replace(pb_fp)
    u.log("V2_SKEL_PLAYER_BODY_PUBLISHED")


def main():
    mat_lookup = enable_skeletal_and_morph_material_usage()
    policy = ensure_lod_policy()
    results = {}
    for rig in ("Jason", "Kaitlin"):
        results[rig] = build_rig_skeletal_helmet(rig, mat_lookup, policy)
    publish_player_body(results)
    rec_fp = PROD / "helmet_v2_skeletal_receipt.json"
    rec_fp.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"HELMET_V2_SKEL_IMPORT_COMPLETE: {rec_fp}")


if __name__ == "__main__":
    main()
