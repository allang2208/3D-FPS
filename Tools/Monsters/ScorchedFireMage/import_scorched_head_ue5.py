"""UE 5.8 Headless Importer for Boss 「焦痕火法」 (`AScorchedFireMage`) Repaired Head SkeletalMesh:
  1. Imports 3 calibrated 2K streaming PBR textures (`NeverStream=False`):
       /Game/Monsters/ScorchedFireMage/Textures/T_ScorchedFireMage_Head_{BC,N,ORM}
  2. Builds SM6 SkeletalMesh material (`MSM_DEFAULT_LIT`, `TwoSided=False`, `MATUSAGE_SKELETAL_MESH`):
       /Game/Monsters/ScorchedFireMage/Materials/M_ScorchedFireMage_Head
  3. Builds native 342-bone SkeletalMesh sharing `SKM_Jason_body_Skeleton` (100% `SetLeaderPoseComponent`
     compatible with `SK_Jason_Base` + `SK_ObsScholarRobe_Jason`, `MH_DEP=0`) + 4 Skeletal LODs:
       /Game/Monsters/ScorchedFireMage/Meshes/SK_ScorchedFireMage_Head
  4. Writes import receipt JSON to F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ScorchedFireMage\.
"""
from __future__ import annotations

from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ScorchedFireMage")
TEX_DIR = SRC_ROOT / "Textures"
HEAD_JSON = SRC_ROOT / "Authored" / "scorched_head_Jason.json.gz"
RECEIPT_OUT = SRC_ROOT / "ue5_head_import_receipt.json"

DEST = "/Game/Monsters/ScorchedFireMage"
DONOR_BODY = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
G = u.GeometryScript_AssetUtils
B = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def persist(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")
    return obj


def import_tex(name: str, kind: str):
    dest_folder = f"{DEST}/Textures"
    src_file = TEX_DIR / f"{name}.png"
    if not src_file.exists():
        raise RuntimeError(f"Missing texture file: {src_file}")
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dest_folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.factory = u.TextureFactory()
    A.import_asset_tasks([task])

    pkg = f"{dest_folder}/{name}"
    tex = E.load_asset(pkg)
    if not tex:
        raise RuntimeError(f"Failed to import texture: {pkg}")

    comp = u.TextureCompressionSettings
    if kind == "BC":
        tex.set_editor_property("compression_settings", comp.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_CHARACTER)
    elif kind == "N":
        tex.set_editor_property("compression_settings", comp.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", False)  # Already DirectX -Y!
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_CHARACTER_NORMAL_MAP)
    else:
        tex.set_editor_property("compression_settings", comp.TC_MASKS)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_CHARACTER)

    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    persist(tex)
    print(f"[UE-TEX-OK] {pkg} ({kind}, NeverStream=False)", flush=True)
    return tex


def build_material(t_bc, t_n, t_orm, t_em):
    mat_dir = f"{DEST}/Materials"
    mat_name = "M_ScorchedFireMage_Head"
    pkg = f"{mat_dir}/{mat_name}"
    mat = u.load_asset(pkg) if E.does_asset_exist(pkg) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("use_material_attributes", False)

    if hasattr(L, "set_base_material_usage"):
        try:
            L.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
        except TypeError:
            L.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    else:
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    s_bc = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -520, -280)
    s_bc.set_editor_property("texture", t_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    s_orm = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -520, -40)
    s_orm.set_editor_property("texture", t_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    s_n = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -520, 200)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # Eerie subdermal sapphire burn emissive with slow breathing pulse & clamped EyeAdaptationInverse!
    s_em = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 440)
    s_em.set_editor_property("texture", t_em)
    s_em.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    n_time = L.create_material_expression(mat, u.MaterialExpressionTime, -760, 660)
    n_wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -760, 760)
    n_gain = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 880)
    n_gain.set_editor_property("parameter_name", "BurnGlowStrength")
    n_gain.set_editor_property("default_value", 1.85)

    n_eai = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -760, 980)
    n_one = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -980, 980)
    n_one.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))
    L.connect_material_expressions(n_one, "", n_eai, "LightValueInput")

    n_glow = L.create_material_expression(mat, u.MaterialExpressionCustom, -320, 560)
    pins = []
    for pname in ("EmRGB", "T", "WorldPos", "Strength", "RawInv"):
        p = u.CustomInput(); p.set_editor_property("input_name", pname); pins.append(p)
    n_glow.set_editor_property("inputs", pins)
    n_glow.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_glow.set_editor_property("code", """// Eerie subdermal magic-crystal scorch blue glow ("幽幽蓝光") with subtle organic breathing & clamped exposure
float phase = T * 2.05 + WorldPos.z * 0.042 + WorldPos.x * 0.025;
float breath = 0.74 + 0.26 * (0.65 * sin(phase) + 0.35 * sin(phase * 2.13 + 1.4));
float safeInv = clamp(RawInv.x, 0.32, 2.15);
return EmRGB * (Strength * breath * safeInv);
""")
    L.connect_material_expressions(s_em, "RGB", n_glow, "EmRGB")
    L.connect_material_expressions(n_time, "", n_glow, "T")
    L.connect_material_expressions(n_wpos, "", n_glow, "WorldPos")
    L.connect_material_expressions(n_gain, "", n_glow, "Strength")
    L.connect_material_expressions(n_eai, "", n_glow, "RawInv")

    sp_c = L.create_material_expression(mat, u.MaterialExpressionConstant, -180, 120)
    sp_c.set_editor_property("r", 0.36)

    m_c = L.create_material_expression(mat, u.MaterialExpressionConstant, -180, -80)
    m_c.set_editor_property("r", 0.0)

    L.connect_material_property(s_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(m_c, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(sp_c, "", u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)
    L.connect_material_property(n_glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Material compile errors in {pkg}: {errs}")
    persist(mat)
    print(f"[UE-MAT-OK] {pkg} (SM6 0 errors, eerie sapphire burn glow wired!)", flush=True)
    return mat


def ensure_lod_policy(asset_path: str):
    if E.does_asset_exist(asset_path):
        policy = u.load_asset(asset_path)
    else:
        folder, name = asset_path.rsplit("/", 1)
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset(name, folder, u.SkeletalMeshLODSettings, factory)
    groups = []
    for frac, screen in zip((1.0, 0.48, 0.22, 0.10), (1.0, 0.36, 0.16, 0.07)):
        grp = u.SkeletalMeshLODGroupSettings()
        red = grp.get_editor_property("reduction_settings")
        for k, v in dict(
            base_lod=0,
            num_of_triangles_percentage=float(frac),
            num_of_vert_percentage=float(frac),
            max_bones_per_vertex=4,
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


def separate_sewn_sheets(data: dict):
    positions = list(data["positions"])
    weights = list(data["weights"])
    triangles = [list(t) for t in data["triangles"]]
    normals = data["normals"]
    uvs = data["uv"]
    wedges = {}
    incidence = Counter()
    seen = set()
    splits = 0
    for idx, face in enumerate(triangles):
        keys = [
            (v, round(normals[idx][c][0], 5), round(normals[idx][c][1], 5), round(normals[idx][c][2], 5),
             round(uvs[idx][c][0], 5), round(uvs[idx][c][1], 5))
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
                weights.append(weights[src_v])
            triangles[idx] = new_face
            splits += 1
        else:
            seen.add(tri_key)
            incidence.update(edges)
    out = dict(data)
    out["positions"] = positions
    out["triangles"] = triangles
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
    out = dict(data)
    out["weights"] = [[[mapping[int(i)], float(w)] for i, w in row] for row in data["weights"]]
    return out


def build_head_skeletal_mesh(mat, policy):
    raw = HEAD_JSON.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    data = json.loads(gzip.decompress(raw))

    donor = u.load_asset(DONOR_BODY)
    if not donor:
        raise RuntimeError(f"Missing donor body: {DONOR_BODY}")
    native_dm, status = G.copy_mesh_from_skeletal_mesh(
        donor, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD()
    )
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("copy_mesh_from_skeletal_mesh failed on donor SK_Jason_Base")

    data = remap_weights_to_native(data, native_dm)
    clean, splits = separate_sewn_sheets(data)
    src_pos, src_nrm, src_uv, src_tris, src_w = (
        clean["positions"], clean["normals"], clean["uv"], clean["triangles"], clean["weights"]
    )

    positions, normals, uvs, weights, faces = [], [], [], [], []
    lookup = {}
    for fi, face in enumerate(src_tris):
        row = []
        for ci, vi in enumerate(face):
            n = src_nrm[fi][ci]
            uv = src_uv[fi][ci]
            key = (vi, round(n[0], 5), round(n[1], 5), round(n[2], 5), round(uv[0], 5), round(uv[1], 5))
            dvi = lookup.get(key)
            if dvi is None:
                dvi = len(positions)
                lookup[key] = dvi
                p = src_pos[vi]
                positions.append(u.Vector(p[0], p[1], p[2]))
                normals.append(u.Vector(n[0], n[1], n[2]))
                uvs.append(u.Vector2D(uv[0], uv[1]))
                weights.append(src_w[vi])
            row.append(dvi)
        faces.append(u.IntVector(row[0], row[1], row[2]))

    dm = u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(
        dm, u.GeometryScriptSimpleMeshBuffers(vertices=positions, normals=normals, uv0=uvs, triangles=faces), 0, True
    )
    B.copy_bones_from_mesh(native_dm, dm)
    B.mesh_create_bone_weights(dm)
    for vi, bindings in enumerate(weights):
        B.set_vertex_bone_weights(dm, vi, [u.GeometryScriptBoneWeight(bone_index=int(bi), weight=float(w)) for bi, w in bindings])
    for ti in range(len(src_tris)):
        u.GeometryScript_Materials.set_triangle_material_id(dm, ti, 0, True)

    dest_folder = f"{DEST}/Meshes"
    dest_name = "SK_ScorchedFireMage_Head"
    dest_path = f"{dest_folder}/{dest_name}"
    asset = u.load_asset(dest_path) if E.does_asset_exist(dest_path) else A.duplicate_asset(dest_name, dest_folder, donor)
    asset.set_editor_property("physics_asset", None)
    asset.set_editor_property("lod_settings", None)
    cnt = S.get_lod_count(asset)
    if cnt > 1:
        S.remove_lods(asset, list(range(cnt - 1, 0, -1)))
    build = S.get_lod_build_settings(asset, 0)
    build.set_editor_property("use_full_precision_u_vs", True)
    build.set_editor_property("recompute_normals", False)
    S.set_lod_build_settings(asset, 0, build)

    opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=[mat],
        new_material_slot_names=["ScorchedFireMage_Head"],
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    G.copy_mesh_to_skeletal_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD())

    asset.set_editor_property("lod_settings", policy)
    S.regenerate_lod(asset, 4, True)
    persist(asset)

    b = asset.get_bounds()
    skel = asset.get_editor_property("skeleton")
    receipt = {
        "asset": asset.get_path_name(),
        "skeleton": skel.get_path_name() if skel else None,
        "source_sha256": sha,
        "lod0_tris": len(src_tris),
        "lod_count": S.get_lod_count(asset),
        "splits": splits,
        "bounds_min": [round(b.origin.x - b.box_extent.x, 2), round(b.origin.y - b.box_extent.y, 2), round(b.origin.z - b.box_extent.z, 2)],
        "bounds_max": [round(b.origin.x + b.box_extent.x, 2), round(b.origin.y + b.box_extent.y, 2), round(b.origin.z + b.box_extent.z, 2)],
    }
    print(f"[UE-SK-OK] {json.dumps(receipt)}", flush=True)
    return receipt


def main():
    t_bc = import_tex("T_ScorchedFireMage_Head_BC", "BC")
    t_n = import_tex("T_ScorchedFireMage_Head_N", "N")
    t_orm = import_tex("T_ScorchedFireMage_Head_ORM", "ORM")
    t_em = import_tex("T_ScorchedFireMage_Head_Emissive", "BC")
    mat = build_material(t_bc, t_n, t_orm, t_em)
    policy = ensure_lod_policy(f"{DEST}/Meshes/DA_ScorchedFireMage_HeadLOD")
    sk_receipt = build_head_skeletal_mesh(mat, policy)

    full_receipt = {
        "textures": [t_bc.get_path_name(), t_n.get_path_name(), t_orm.get_path_name(), t_em.get_path_name()],
        "material": mat.get_path_name(),
        "lod_policy": policy.get_path_name(),
        "skeletal_mesh": sk_receipt,
    }
    RECEIPT_OUT.write_text(json.dumps(full_receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[UE-IMPORT-COMPLETE] {RECEIPT_OUT}", flush=True)


if __name__ == "__main__":
    main()
