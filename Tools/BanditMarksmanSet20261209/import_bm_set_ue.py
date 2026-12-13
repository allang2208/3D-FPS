"""UE 5.8 Headless Importer for the complete 5-piece Bandit Marksman Set (`BanditMarksmanSet20261209`, Shooter 2/3):
  1. 9 seamless 2K streaming PBR texture triples (27 PNGs -> T_BM_*_{BC,N,ORM}, NeverStream=False, TMGS_SHARPEN2).
  2. 9 grounded PBR Materials (`M_BM_*`, MSM_DEFAULT_LIT + MATUSAGE_SKELETAL_MESH/STATIC_MESH/CLOTHING=True).
  3. `ue_bandit_mask`: `SK_BanditMask_{Jason,Kaitlin}` (`follow_body_pose: true` on `metahuman_base_skel`, 3 LODs,
     BBOX_GATE <= 0.60 cm) + `SM_BanditMask_Pickup` (Non-Nanite, 3 LODs, single box collision).
  4. `ue_bandit_tunic`: `SK_BanditTunic_{Jason,Kaitlin}_{World,Owner}` (pure pelvis->thigh split-tasset skinning,
     ZERO Chaos Cloth!) + ALL 23 1P short-sleeve weapon rigs `FP/<Rig>/SK_<Rig>_BanditTunic` + `SM_BanditTunic_Pickup`.
  5. `ue_bandit_gloves`: ALL 26 rigs (24 1P + Jason + Kaitlin, 3 LODs, BBOX_GATE <= 0.60 cm) + `SM_BanditGloves_Pickup`.
  6. `ue_bandit_pants`: ALL 10 boot-cut variants (Jason & Kaitlin x {"", _boot, _low, _mid, _high}, 3 LODs) + `SM_BanditPants_Pickup`.
  7. `ue_bandit_boots`: `SK_BanditBoots_{Jason,Kaitlin}` (3 LODs, BBOX_GATE <= 0.60 cm) + `SM_BanditBoots_Pickup`.
  8. 5 UI Icon Textures (`T_BM_{Mask,Tunic,Gloves,Pants,Boots}_Icon`, TC_EDITOR_ICON, TEXTUREGROUP_UI, TMGS_NO_MIPMAPS).

Stage control via env `BM_UE_STAGE` (comma-separated or `all`):
  textures, materials, mask, gloves, pants, boots, tunic, fp, icons
"""
from __future__ import annotations

from collections import Counter
import gc
import gzip
import hashlib
import json
import os
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD_SET = Path(r"F:/FPSGAMEData/ArtProduction/BanditMarksmanSet20261209")
TEX_SRC = PROD_SET / "Textures"
ICON_DIR = ROOT / "Content/ColdSteelData/Icons/BanditMarksmanSet20261209"

SET_GAME = "/Game/Characters/ModularOutfit20260924/BanditMarksmanSet20261209"
DONOR_GAME = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
G = u.GeometryScript_AssetUtils
B = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

REV_TAG = "BanditMarksmanSet20261209_v1"

TEX_KEYS = [
    "OiledLeather",
    "StitchedLeather",
    "WaxedLinen",
    "AshWrap",
    "DarkTwill",
    "DarkSuede",
    "RawhideCord",
    "OxidizedIron",
    "BootSole",
]


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def persist(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")
    return obj


def node(mat, cls, x=0, y=0, **props):
    ex = L.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        ex.set_editor_property(k, v)
    return ex


def wire(src_ex, dst_ex, dst_pin, src_pin=""):
    if not L.connect_material_expressions(src_ex, src_pin, dst_ex, dst_pin):
        raise RuntimeError(f"Failed connecting pin {src_pin} -> {dst_pin}")


def set_mat_usage(mat, usage, value: bool = True):
    if hasattr(L, "set_base_material_usage"):
        try:
            L.set_base_material_usage(mat, usage, bool(value))
            return
        except TypeError:
            L.set_base_material_usage(mat, usage)
            return
    if hasattr(L, "set_material_usage"):
        try:
            L.set_material_usage(mat, usage, bool(value))
            return
        except TypeError:
            L.set_material_usage(mat, usage)


def import_streaming_textures():
    """Import all 9 2K seamless PBR texture triples (27 PNGs) with NeverStream=False & TMGS_SHARPEN2."""
    tex_dest = f"{SET_GAME}/Textures"
    out = {}
    for key in TEX_KEYS:
        out[key] = {}
        for suf in ("BC", "N", "ORM"):
            fp = TEX_SRC / f"T_BM_{key}_{suf}.png"
            if not fp.exists():
                raise FileNotFoundError(f"Missing texture PNG: {fp}")
            tname = f"T_BM_{key}_{suf}"
            pkg = f"{tex_dest}/{tname}"
            sha = sha_bytes(fp.read_bytes())
            existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
            if existing is not None and E.get_metadata_tag(existing, "BMTexSHA") == sha:
                out[key][suf] = existing
                continue
            task = u.AssetImportTask()
            task.filename = str(fp)
            task.destination_path = tex_dest
            task.destination_name = tname
            task.automated = True
            task.replace_existing = True
            task.save = False
            A.import_asset_tasks([task])
            tx = u.load_asset(pkg)
            if not tx:
                raise RuntimeError(f"Failed importing texture {fp}")
            tx.set_editor_property("never_stream", False)
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
            if suf == "BC":
                tx.set_editor_property("srgb", True)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
            elif suf == "N":
                tx.set_editor_property("srgb", False)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
                try:
                    tx.set_editor_property("flip_green_channel", False)
                except Exception:
                    pass
            else:
                tx.set_editor_property("srgb", False)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
            E.set_metadata_tag(tx, "BMTexSHA", sha)
            persist(tx)
            out[key][suf] = tx
            u.log(f"IMPORTED_TEX: {pkg} ({suf})")
    u.log(f"BM_TEXTURES_READY: {len(out)} triples (27 streaming 2K textures)")
    return out


def build_bm_materials():
    """Build 9 grounded PBR materials (MSM_DEFAULT_LIT + MATUSAGE_SKELETAL_MESH/STATIC_MESH/CLOTHING)."""
    mat_dir = f"{SET_GAME}/Materials"
    tex_dir = f"{SET_GAME}/Textures"

    specs = {
        "OiledLeather":    dict(spec=0.34, rough_mul=1.00, rough_bias=0.00, metal_mul=0.0, fuzz=0.00, fuzz_tint=(0.0, 0.0, 0.0)),
        "StitchedLeather": dict(spec=0.32, rough_mul=1.00, rough_bias=0.00, metal_mul=0.0, fuzz=0.00, fuzz_tint=(0.0, 0.0, 0.0)),
        "WaxedLinen":      dict(spec=0.16, rough_mul=1.00, rough_bias=0.00, metal_mul=0.0, fuzz=0.09, fuzz_tint=(0.30, 0.29, 0.28)),
        "AshWrap":         dict(spec=0.14, rough_mul=1.00, rough_bias=0.00, metal_mul=0.0, fuzz=0.11, fuzz_tint=(0.44, 0.41, 0.36)),
        "DarkTwill":       dict(spec=0.16, rough_mul=1.00, rough_bias=0.00, metal_mul=0.0, fuzz=0.10, fuzz_tint=(0.24, 0.25, 0.27)),
        "DarkSuede":       dict(spec=0.18, rough_mul=0.98, rough_bias=0.00, metal_mul=0.0, fuzz=0.15, fuzz_tint=(0.30, 0.27, 0.25)),
        "RawhideCord":     dict(spec=0.24, rough_mul=1.02, rough_bias=0.02, metal_mul=0.0, fuzz=0.00, fuzz_tint=(0.0, 0.0, 0.0)),
        "OxidizedIron":    dict(spec=0.58, rough_mul=0.95, rough_bias=0.00, metal_mul=1.0, fuzz=0.00, fuzz_tint=(0.0, 0.0, 0.0)),
        "BootSole":        dict(spec=0.20, rough_mul=1.00, rough_bias=0.00, metal_mul=0.0, fuzz=0.00, fuzz_tint=(0.0, 0.0, 0.0)),
    }

    mats = {}
    for key, cfg in specs.items():
        name = f"M_BM_{key}"
        pkg = f"{mat_dir}/{name}"
        mat = u.load_asset(pkg) if E.does_asset_exist(pkg) else A.create_asset(name, mat_dir, u.Material, u.MaterialFactoryNew())
        L.delete_all_material_expressions(mat)
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        mat.set_editor_property("two_sided", False)
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        mat.set_editor_property("use_material_attributes", False)
        set_mat_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
        set_mat_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH, True)
        set_mat_usage(mat, u.MaterialUsage.MATUSAGE_CLOTHING, True)

        tex_bc = u.load_asset(f"{tex_dir}/T_BM_{key}_BC")
        tex_n = u.load_asset(f"{tex_dir}/T_BM_{key}_N")
        tex_orm = u.load_asset(f"{tex_dir}/T_BM_{key}_ORM")
        if not (tex_bc and tex_n and tex_orm):
            raise RuntimeError(f"Missing T_BM_{key}_* textures under {tex_dir}")

        uv = node(mat, u.MaterialExpressionTextureCoordinate, -820, 0)
        s_bc = node(mat, u.MaterialExpressionTextureSample, -560, -240, texture=tex_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        s_orm = node(mat, u.MaterialExpressionTextureSample, -560, 0, texture=tex_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        s_n = node(mat, u.MaterialExpressionTextureSample, -560, 260, texture=tex_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        wire(uv, s_bc, "UVs")
        wire(uv, s_orm, "UVs")
        wire(uv, s_n, "UVs")

        # Subtle physical Fresnel velvet/wool micro-fuzz grazing sheen on suede & woven fabrics (zero extra textures, SM6 clean!)
        bc_out_node, bc_out_pin = s_bc, "RGB"
        if float(cfg.get("fuzz", 0.0)) > 0.0:
            fr = node(mat, u.MaterialExpressionFresnel, -420, -440, exponent=3.8, base_reflect_fraction=0.0)
            fr_mul = node(mat, u.MaterialExpressionMultiply, -260, -440, const_b=float(cfg["fuzz"]))
            wire(fr, fr_mul, "A")
            ft = cfg["fuzz_tint"]
            fz_col = node(mat, u.MaterialExpressionConstant3Vector, -420, -340, constant=u.LinearColor(ft[0], ft[1], ft[2], 1.0))
            bc_lerp = node(mat, u.MaterialExpressionLinearInterpolate, -120, -280)
            wire(s_bc, bc_lerp, "A", "RGB")
            wire(fz_col, bc_lerp, "B")
            wire(fr_mul, bc_lerp, "Alpha")
            bc_out_node, bc_out_pin = bc_lerp, ""

        r_mul = node(mat, u.MaterialExpressionMultiply, -260, 20, const_b=float(cfg["rough_mul"]))
        wire(s_orm, r_mul, "A", "G")
        r_add = node(mat, u.MaterialExpressionAdd, -140, 20, const_b=float(cfg["rough_bias"]))
        wire(r_mul, r_add, "A")
        r_cl = node(mat, u.MaterialExpressionClamp, -20, 20, min_default=0.18, max_default=0.98)
        wire(r_add, r_cl, str(L.get_material_expression_input_names(r_cl)[0]))

        if cfg["metal_mul"] > 0.0:
            m_node = node(mat, u.MaterialExpressionMultiply, -180, -80, const_b=float(cfg["metal_mul"]))
            wire(s_orm, m_node, "A", "B")
        else:
            m_node = node(mat, u.MaterialExpressionConstant, -180, -80, r=0.0)
        sp_c = node(mat, u.MaterialExpressionConstant, -180, 140, r=float(cfg["spec"]))

        L.connect_material_property(bc_out_node, bc_out_pin, u.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        L.connect_material_property(r_cl, "", u.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(m_node, "", u.MaterialProperty.MP_METALLIC)
        L.connect_material_property(sp_c, "", u.MaterialProperty.MP_SPECULAR)
        L.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)

        errs = L.recompile_material(mat)
        if errs:
            raise RuntimeError(f"Material compile failed {name}: {errs}")
        persist(mat)
        mats[key] = mat
        u.log(f"BUILT_MAT: {pkg}")

    return mats


def ensure_lod_policy(asset_path: str, ratios=(1.0, 0.50, 0.22), screens=(1.0, 0.28, 0.11)):
    if E.does_asset_exist(asset_path):
        policy = u.load_asset(asset_path)
    else:
        folder, name = asset_path.rsplit("/", 1)
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset(name, folder, u.SkeletalMeshLODSettings, factory)
    groups = []
    for frac, screen in zip(ratios, screens):
        grp = u.SkeletalMeshLODGroupSettings()
        red = grp.get_editor_property("reduction_settings")
        for k, v in dict(
            base_lod=0,
            num_of_triangles_percentage=float(frac),
            num_of_vert_percentage=float(frac),
            max_bones_per_vertex=8,
            enforce_bone_boundaries=True,
            merge_coincident_vert_bones=False,
            welding_threshold=0.0,
            recalc_normals=False,
            lock_edges=True,
        ).items():
            red.set_editor_property(k, v)
        grp.set_editor_property("screen_size", u.PerPlatformFloat(default=float(screen)))
        grp.set_editor_property("reduction_settings", red)
        groups.append(grp)
    policy.set_editor_property("lod_groups", groups)
    return persist(policy)


def ensure_corner_format(data: dict):
    tris = data["triangles"]
    nrms = data["normals"]
    uvs = data["uv"]
    if len(tris) == 0:
        return
    if not isinstance(nrms[0][0], (list, tuple)):
        data["normals"] = [[nrms[a], nrms[b], nrms[c]] for a, b, c in tris]
    if not isinstance(uvs[0][0], (list, tuple)):
        data["uv"] = [[uvs[a], uvs[b], uvs[c]] for a, b, c in tris]


def read_mesh_json(path: Path):
    raw = path.read_bytes()
    digest = sha_bytes(raw)
    data = json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
    ensure_corner_format(data)
    return data, digest


def separate_sewn_sheets(data: dict):
    positions = list(data["positions"])
    weights = list(data["weights"]) if data.get("weights") is not None else None
    triangles = [list(t) for t in data["triangles"]]
    normals = data["normals"]
    uvs = data["uv"]
    wedges = {}
    incidence = Counter()
    seen = set()
    splits = 0
    for idx, face in enumerate(triangles):
        keys = [
            (v, round(normals[idx][c][0], 6), round(normals[idx][c][1], 6), round(normals[idx][c][2], 6),
             round(uvs[idx][c][0], 6), round(uvs[idx][c][1], 6))
            for c, v in enumerate(face)
        ]
        corners = [wedges.setdefault(k, len(wedges)) for k in keys]
        edges = [tuple(sorted((corners[i], corners[i - 1]))) for i in range(3)]
        tri_key = tuple(sorted(corners))
        if len(set(corners)) < 3 or tri_key in seen or any(incidence[e] >= 2 for e in edges):
            new_face = []
            for src_v in face:
                new_face.append(len(positions))
                positions.append(positions[src_v])
                if weights is not None:
                    weights.append(weights[src_v])
            triangles[idx] = new_face
            splits += 1
        else:
            seen.add(tri_key)
            incidence.update(edges)
    out = dict(data)
    out["positions"] = positions
    out["triangles"] = triangles
    if weights is not None:
        out["weights"] = weights
    return out, splits


def remap_weights_to_native(data: dict, native_dm):
    bi_ret = B.get_all_bones_info(native_dm)
    bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
    native_idx = {str(b.name): int(getattr(b, "index", i)) for i, b in enumerate(bones_arr)}
    mapping = {int(b["index"]): native_idx[b["name"]] for b in data["bones"] if b["name"] in native_idx}
    used = {int(i) for row in data["weights"] for i, _ in row}
    if any(i not in mapping for i in used):
        missing = sorted(i for i in used if i not in mapping)
        raise RuntimeError(f"Unmapped bone indices: {missing[:10]}")
    if any(i != mapping[i] for i in used):
        out = dict(data)
        out["weights"] = [[[mapping[int(i)], float(w)] for i, w in row] for row in data["weights"]]
        return out
    return data


def build_dm_from_json(data: dict, native_dm=None, with_weights: bool = True):
    if with_weights and native_dm is not None:
        data = remap_weights_to_native(data, native_dm)
    clean, splits = separate_sewn_sheets(data)
    src_pos, src_nrm, src_uv, src_tris, src_tm = (
        clean["positions"], clean["normals"], clean["uv"], clean["triangles"], clean["triangle_materials"],
    )
    src_w = clean.get("weights") if with_weights else None

    positions, normals, uvs, weights, faces = [], [], [], [], []
    lookup = {}
    for fi, face in enumerate(src_tris):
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
                normals.append(u.Vector(n[0], n[1], n[2]))
                uvs.append(u.Vector2D(uv[0], uv[1]))
                if with_weights:
                    weights.append(src_w[vi])
            row.append(dvi)
        faces.append(u.IntVector(row[0], row[1], row[2]))

    dm = u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(
        dm, u.GeometryScriptSimpleMeshBuffers(vertices=positions, normals=normals, uv0=uvs, triangles=faces), 0, True
    )
    if dm.get_triangle_count() != len(src_tris):
        raise RuntimeError(f"DynamicMesh dropped tris: {dm.get_triangle_count()} != {len(src_tris)} (splits={splits})")
    if with_weights and native_dm is not None:
        B.copy_bones_from_mesh(native_dm, dm)
        B.mesh_create_bone_weights(dm)
        for vi, bindings in enumerate(weights):
            B.set_vertex_bone_weights(dm, vi, [u.GeometryScriptBoneWeight(bone_index=int(bi), weight=float(w)) for bi, w in bindings])
    for ti, slot_id in enumerate(src_tm):
        u.GeometryScript_Materials.set_triangle_material_id(dm, ti, int(slot_id), True)
    return dm


def save_skeletal_mesh(source_path: Path, donor_asset_path: str, dest_folder: str, dest_name: str, policy, lod0_max_tris: int = 0):
    data, fp = read_mesh_json(source_path)
    fp_key = f"{fp}_v1t{lod0_max_tris}"
    dest_path = f"{dest_folder}/{dest_name}"
    existing = u.load_asset(dest_path) if E.does_asset_exist(dest_path) else None
    if existing is not None and E.get_metadata_tag(existing, "BMSourceSHA") == fp_key:
        u.log(f"SKIP_UPTODATE_SK: {dest_path}")
        return dict(asset=existing.get_path_name(), source_sha256=fp, triangles=len(data["triangles"]), lods=S.get_lod_count(existing))

    donor = u.load_asset(donor_asset_path)
    if not donor:
        raise RuntimeError(f"Missing donor SkeletalMesh: {donor_asset_path}")
    native_dm, status = G.copy_mesh_from_skeletal_mesh(
        donor, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD()
    )
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_from_skeletal_mesh failed: {donor_asset_path}")

    materials = [u.load_asset(ref) for ref in data["materials"]]
    if not all(materials):
        missing = [r for r, m in zip(data["materials"], materials) if not m]
        raise RuntimeError(f"Missing materials for {dest_path}: {missing}")

    dm = build_dm_from_json(data, native_dm=native_dm, with_weights=True)
    dm_box = u.GeometryScript_MeshQueries.get_mesh_bounding_box(dm)
    if lod0_max_tris > 0 and dm.get_triangle_count() > lod0_max_tris:
        simp_opts = u.GeometryScriptSimplifyMeshOptions(preserve_vertex_positions=True, allow_seam_smoothing=False, allow_seam_splits=False)
        u.GeometryScript_MeshSimplification.apply_simplify_to_triangle_count(dm, lod0_max_tris, simp_opts)
    lod0_tris_final = dm.get_triangle_count()
    asset = existing if existing is not None else A.duplicate_asset(dest_name, dest_folder, donor)
    if not asset:
        raise RuntimeError(f"Could not create/load SkeletalMesh {dest_path}")

    asset.set_editor_property("physics_asset", None)
    asset.set_editor_property("lod_settings", None)
    try:
        asset.set_editor_property("post_process_anim_blueprint", None)
    except Exception:
        pass
    count = S.get_lod_count(asset)
    if count > 1 and not S.remove_lods(asset, list(range(count - 1, 0, -1))):
        raise RuntimeError(f"Could not drop old LODs on {dest_path}")
    build = S.get_lod_build_settings(asset, 0)
    build.set_editor_property("use_full_precision_u_vs", True)
    build.set_editor_property("recompute_normals", False)
    S.set_lod_build_settings(asset, 0, build)

    opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=materials,
        new_material_slot_names=data["material_slots"],
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, status = G.copy_mesh_to_skeletal_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_skeletal_mesh failed for {dest_path}")

    asset.set_editor_property("lod_settings", policy)
    if not S.regenerate_lod(asset, 3, True, False):
        raise RuntimeError(f"regenerate_lod failed for {dest_path}")

    chk_dm, _ = G.copy_mesh_from_skeletal_mesh(
        asset, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD(lod_index=0)
    )
    chk_box = u.GeometryScript_MeshQueries.get_mesh_bounding_box(chk_dm)
    d_max = max(
        abs(chk_box.min.x - dm_box.min.x), abs(chk_box.min.y - dm_box.min.y), abs(chk_box.min.z - dm_box.min.z),
        abs(chk_box.max.x - dm_box.max.x), abs(chk_box.max.y - dm_box.max.y), abs(chk_box.max.z - dm_box.max.z),
    )
    if d_max > 0.60:
        raise RuntimeError(f"BBOX_GATE FAIL on {dest_path}: delta={d_max:.3f} cm > 0.60 cm")

    E.set_metadata_tag(asset, "BMSetRevision", REV_TAG)
    E.set_metadata_tag(asset, "BMSourceSHA", fp_key)
    persist(asset)
    res = dict(
        asset=asset.get_path_name(),
        source_sha256=fp,
        triangles=lod0_tris_final,
        lods=S.get_lod_count(asset),
        bbox_delta_cm=round(float(d_max), 4),
    )
    u.log(f"SAVED_SK: {dest_path} tris={res['triangles']} lods={res['lods']} bbox_delta={res['bbox_delta_cm']:.4f}cm")
    del asset, donor, native_dm, dm, chk_dm, data
    gc.collect()
    return res


def save_pickup_static(source_path: Path, dest_folder: str, dest_name: str, item_tag: str, lod0_max_tris: int = 12000, lod_ratios=(1.0, 0.38, 0.14)):
    data, fp = read_mesh_json(source_path)
    fp_key = f"{fp}_v1t{lod0_max_tris}_{int(lod_ratios[0]*100)}"
    dest_path = f"{dest_folder}/{dest_name}"
    existing = u.load_asset(dest_path) if E.does_asset_exist(dest_path) else None
    if existing is not None and E.get_metadata_tag(existing, "BMSourceSHA") == fp_key:
        u.log(f"SKIP_UPTODATE_SM: {dest_path}")
        return dict(asset=existing.get_path_name(), source_sha256=fp, triangles=len(data["triangles"]), lods=ST.get_lod_count(existing))

    slots = data["material_slots"]
    mats = [u.load_asset(ref) for ref in data["materials"]]
    if not all(mats):
        raise RuntimeError(f"Missing materials for {dest_path}: {slots}")

    dm = build_dm_from_json(data, native_dm=None, with_weights=False)
    if lod0_max_tris > 0 and dm.get_triangle_count() > lod0_max_tris:
        simp_opts = u.GeometryScriptSimplifyMeshOptions(preserve_vertex_positions=True, allow_seam_smoothing=False, allow_seam_splits=False)
        u.GeometryScript_MeshSimplification.apply_simplify_to_triangle_count(dm, lod0_max_tris, simp_opts)
    pk_tris_final = int(dm.get_triangle_count() * lod_ratios[0])
    if existing:
        asset = existing
        opts = u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True, new_materials=mats, new_material_slot_names=slots,
            enable_recompute_normals=False, enable_recompute_tangents=True,
        )
        _, status = G.copy_mesh_to_static_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD())
    else:
        opts = u.GeometryScriptCreateNewStaticMeshAssetOptions(
            enable_recompute_normals=False, enable_recompute_tangents=True, enable_collision=False
        )
        asset, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, dest_path, opts)
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"Failed saving StaticMesh {dest_path}")

    asset.set_editor_property(
        "static_materials", [u.StaticMaterial(material_interface=m, material_slot_name=s) for s, m in zip(slots, mats)]
    )
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in zip(lod_ratios, (1.0, 0.25, 0.08))
    ]
    if ST.set_lods(asset, red) != 3:
        raise RuntimeError(f"set_lods(3) failed on {dest_path}")
    for lod in range(3):
        b = ST.get_lod_build_settings(asset, lod)
        b.set_editor_property("use_full_precision_u_vs", True)
        b.set_editor_property("use_high_precision_tangent_basis", True)
        ST.set_lod_build_settings(asset, lod, b)

    try:
        ns = asset.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        asset.set_editor_property("nanite_settings", ns)
    except Exception:
        pass
    ST.remove_collisions(asset)
    shape_enum = getattr(u, "ScriptCollisionShapeType", getattr(u, "ScriptingCollisionShapeType", None))
    ST.add_simple_collisions(asset, shape_enum.BOX)
    bs = asset.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)

    E.set_metadata_tag(asset, "EquipmentDefinition", item_tag)
    E.set_metadata_tag(asset, "BMSetRevision", REV_TAG)
    E.set_metadata_tag(asset, "BMSourceSHA", fp_key)
    persist(asset)
    res = dict(asset=asset.get_path_name(), source_sha256=fp, triangles=pk_tris_final, lods=ST.get_lod_count(asset))
    u.log(f"SAVED_PICKUP_SM: {dest_path} tris={res['triangles']} lods={res['lods']}")
    del dm, data, asset
    gc.collect()
    return res


CLEAN_BODY_DONORS = {
    "Jason":   "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base",
    "Kaitlin": "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base",
}


def import_mask():
    policy = ensure_lod_policy(f"{SET_GAME}/Mask/DA_BM_Mask_LODPolicy", ratios=(1.0, 0.48, 0.20), screens=(1.0, 0.26, 0.10))
    out_dir = PROD_SET / "Mask/Authored"
    bodies = {}
    for body in ("Jason", "Kaitlin"):
        src_fp = out_dir / f"mask_{body}.json.gz"
        res = save_skeletal_mesh(src_fp, CLEAN_BODY_DONORS[body], f"{SET_GAME}/Mask/{body}", f"SK_BanditMask_{body}", policy, lod0_max_tris=20000)
        bodies[body] = res
    pickup_res = save_pickup_static(out_dir / "pickup_bm_mask.json.gz", f"{SET_GAME}/Pickups", "SM_BanditMask_Pickup", "ue_bandit_mask", lod0_max_tris=12000)
    return dict(bodies=bodies, pickup=pickup_res)


def import_gloves():
    mo = json.loads((ROOT / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8-sig"))
    donor_rigs = dict(mo["items"]["ue_modern_tactical_gloves"]["rig_meshes"])
    k_rigs = mo["body_variants"]["kaitlin"]["items"]["ue_modern_tactical_gloves"]["rig_meshes"]
    if "Kaitlin" in k_rigs:
        donor_rigs["Kaitlin"] = k_rigs["Kaitlin"]
    policy = ensure_lod_policy(f"{SET_GAME}/Gloves/DA_BM_Gloves_LODPolicy", ratios=(1.0, 0.48, 0.20), screens=(1.0, 0.28, 0.11))
    out_dir = PROD_SET / "Gloves/Authored"
    rigs_out = {}
    for rig_name, donor_ref in sorted(donor_rigs.items()):
        src_fp = out_dir / f"gloves_{rig_name}.json.gz"
        if not src_fp.exists():
            raise FileNotFoundError(f"Missing authored glove rig: {src_fp}")
        donor_pkg = donor_ref.split(".")[0]
        # 1P hero gloves (local player only): keep LOD0 pristine (no Quadric pre-decimation scaring curved leather bevels);
        # 3P Jason/Kaitlin (multiplayer replicated): cap LOD0 at 38k with 3 automatic LODs (100% / 48% / 20%).
        lod0_cap = 38000 if rig_name in ("Jason", "Kaitlin") else 0
        res = save_skeletal_mesh(src_fp, donor_pkg, f"{SET_GAME}/Gloves/{rig_name}", f"SK_BanditGloves_{rig_name}", policy, lod0_max_tris=lod0_cap)
        rigs_out[rig_name] = res
    pickup_res = save_pickup_static(out_dir / "pickup_bm_gloves.json.gz", f"{SET_GAME}/Pickups", "SM_BanditGloves_Pickup", "ue_bandit_gloves", lod0_max_tris=18000)
    return dict(rig_meshes=rigs_out, pickup=pickup_res)


def import_pants():
    policy = ensure_lod_policy(f"{SET_GAME}/Pants/DA_BM_Pants_LODPolicy", ratios=(1.0, 0.48, 0.20), screens=(1.0, 0.28, 0.10))
    out_dir = PROD_SET / "Pants/Authored"
    donor_map = {
        "":      "",
        "_boot": "_boot",
        "_low":  "_short",
        "_mid":  "_tactical",
        "_high": "_high",
    }
    variants = {}
    for body in ("Jason", "Kaitlin"):
        variants[body] = {}
        for suffix, donor_suf in donor_map.items():
            src_fp = out_dir / f"pants{suffix}_{body}.json.gz"
            donor_pkg = f"{DONOR_GAME}/FieldTrousersR2/Wear/{body}/SK_TS01_FieldTrousers{donor_suf}_{body}"
            dest_name = f"SK_BanditPants{suffix}_{body}"
            res = save_skeletal_mesh(src_fp, donor_pkg, f"{SET_GAME}/Pants/{body}", dest_name, policy, lod0_max_tris=26000)
            variants[body][suffix or "_default"] = res
    pickup_res = save_pickup_static(out_dir / "pickup_bm_pants.json.gz", f"{SET_GAME}/Pickups", "SM_BanditPants_Pickup", "ue_bandit_pants", lod0_max_tris=16000)
    return dict(variants=variants, pickup=pickup_res)


def import_boots():
    policy = ensure_lod_policy(f"{SET_GAME}/Boots/DA_BM_Boots_LODPolicy", ratios=(1.0, 0.45, 0.18), screens=(1.0, 0.26, 0.10))
    out_dir = PROD_SET / "Boots/Authored"
    bodies = {}
    for body in ("Jason", "Kaitlin"):
        src_fp = out_dir / f"boots_{body}.json.gz"
        donor_pkg = f"{DONOR_GAME}/RidgeBootsR2/Wear/{body}/SK_TS01_RidgeBoots_{body}"
        res = save_skeletal_mesh(src_fp, donor_pkg, f"{SET_GAME}/Boots/{body}", f"SK_BanditBoots_{body}", policy, lod0_max_tris=24000)
        bodies[body] = res
    pickup_res = save_pickup_static(out_dir / "pickup_bm_boots.json.gz", f"{SET_GAME}/Pickups", "SM_BanditBoots_Pickup", "ue_bandit_boots", lod0_max_tris=12000)
    return dict(bodies=bodies, pickup=pickup_res)


def import_tunic():
    """Import Jason/Kaitlin World & Owner short-sleeve leather tunics (zero Chaos Cloth, pure pelvis->thigh tassets) + Pickup."""
    policy = ensure_lod_policy(f"{SET_GAME}/Tunic/DA_BM_Tunic_LODPolicy", ratios=(1.0, 0.46, 0.18), screens=(1.0, 0.26, 0.10))
    auth_dir = PROD_SET / "Tunic/Authored"
    res = {"wear": {}, "owner": {}, "pickup": None}
    for body in ("Jason", "Kaitlin"):
        for mode, out_key, max_t in (("world", "wear", 58000), ("owner", "owner", 28000)):
            src_fp = auth_dir / f"tunic_{body}_{mode}.json.gz"
            dest_name = f"SK_BanditTunic_{body}_{'World' if mode == 'world' else 'Owner'}"
            r = save_skeletal_mesh(src_fp, CLEAN_BODY_DONORS[body], f"{SET_GAME}/Tunic/{body}", dest_name, policy, lod0_max_tris=max_t)
            res[out_key][body] = r
    res["pickup"] = save_pickup_static(auth_dir / "pickup_bm_tunic.json.gz", f"{SET_GAME}/Pickups", "SM_BanditTunic_Pickup", "ue_bandit_tunic", lod0_max_tris=18000)
    return res


def import_fp_sleeves():
    """Import ALL 23 genuine short-sleeve 1P weapon rigs (mid-bicep rolled linen + leather cap, bare elbow exposed!)."""
    mo = json.loads((ROOT / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8-sig"))
    donor_rigs = mo["items"]["ue_field_sweater_charcoal"]["rig_meshes"]
    policy = ensure_lod_policy(f"{SET_GAME}/FP/DA_BM_FP_LODPolicy", ratios=(1.0, 0.55, 0.28), screens=(1.0, 0.28, 0.12))
    fp_dir = PROD_SET / "FP/Authored"
    out = {}
    for rig_key, donor_ref in sorted(donor_rigs.items()):
        if rig_key in ("Body", "Jason", "Kaitlin"):
            continue
        src_fp = fp_dir / f"tunic_fp_{rig_key}.json.gz"
        if not src_fp.exists():
            raise FileNotFoundError(f"Missing authored 1P short sleeve: {src_fp}")
        donor_pkg = donor_ref.split(".")[0]
        res = save_skeletal_mesh(src_fp, donor_pkg, f"{SET_GAME}/FP/{rig_key}", f"SK_{rig_key}_BanditTunic", policy, lod0_max_tris=10000)
        out[rig_key] = res
    u.log(f"BM_1P_SHORT_SLEEVES_OK: {len(out)} weapon rigs")
    return out


def import_icons():
    out = {}
    if not ICON_DIR.exists():
        return out
    dest = f"{SET_GAME}/Icons"
    for iid, piece in (
        ("ue_bandit_mask", "Mask"),
        ("ue_bandit_tunic", "Tunic"),
        ("ue_bandit_gloves", "Gloves"),
        ("ue_bandit_pants", "Pants"),
        ("ue_bandit_boots", "Boots"),
    ):
        fp = ICON_DIR / f"{iid}.png"
        if not fp.exists():
            raise FileNotFoundError(f"Missing studio icon PNG: {fp}")
        tname = f"T_BM_{piece}_Icon"
        pkg = f"{dest}/{tname}"
        task = u.AssetImportTask()
        task.filename = str(fp)
        task.destination_path = dest
        task.destination_name = tname
        task.automated = True
        task.replace_existing = True
        task.save = False
        A.import_asset_tasks([task])
        tx = u.load_asset(pkg)
        if not tx:
            raise RuntimeError(f"Icon import failed: {fp}")
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("never_stream", False)
        persist(tx)
        out[piece] = tx.get_path_name()
        u.log(f"SAVED_ICON: {pkg}")
    return out


def main():
    stage_raw = os.environ.get("BM_UE_STAGE", "all").strip().lower()
    stages = set(s.strip() for s in stage_raw.split(",") if s.strip())
    run_all = ("all" in stages)

    sum_fp = PROD_SET / "ue_import_summary.json"
    summary = json.loads(sum_fp.read_text(encoding="utf-8")) if sum_fp.exists() else {"revision": REV_TAG}
    summary["revision"] = REV_TAG

    if run_all or "textures" in stages:
        import_streaming_textures()
    if run_all or "materials" in stages:
        mats = build_bm_materials()
        summary["materials"] = {k: m.get_path_name() for k, m in mats.items()}
    if run_all or "mask" in stages:
        summary["mask"] = import_mask()
    if run_all or "gloves" in stages:
        summary["gloves"] = import_gloves()
    if run_all or "pants" in stages:
        summary["pants"] = import_pants()
    if run_all or "boots" in stages:
        summary["boots"] = import_boots()
    if run_all or "tunic" in stages:
        summary["tunic"] = import_tunic()
    if run_all or "fp" in stages:
        summary["fp_sleeves"] = import_fp_sleeves()
    if run_all or "icons" in stages:
        summary["icons"] = import_icons()

    sum_fp.parent.mkdir(parents=True, exist_ok=True)
    sum_fp.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    u.log(f"BM_SET_UE_IMPORT_SUCCESS (stages={stage_raw}) -> {sum_fp}")
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
