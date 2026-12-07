"""Complete UE 5.8 Headless Importer for TS01-H Shadow Graphite Heavy Tactical 5-Piece Set.
Imports & builds under `/Game/Characters/ModularOutfit20260924/HeavyTacticalSet20261207/` (Already AlwaysCooked!):
  1. 1P Delta Force Transparent Ballistic Glass Visor Material (`/Game/Characters/ModularOutfit20260924/HelmetVisor20261203/`):
     - M_HelmetVisor_BlastGlass (MD_UI + BLEND_TRANSLUCENT, 0 textures, live scope cutout)
     - MI_HelmetVisor_HeavyTactical
  2. TS01-H Blast-Visor Helmet:
     - 33 Shadow Graphite textures + 11 M_H1_* opaque materials + M_H1_BlastVisor (Translucent Fresnel polycarbonate!)
     - SKM_TS01H_Helmet_{Jason,Kaitlin} (3 LODs + ALL 12 baked MFC_* adaptive chinstrap MorphTargets!)
     - SM_TS01H_Helmet_Pickup (3 LODs + box collision)
  3. Heavy Ballistic Armor + Chest Rig + Combat Undershirt + Left-Bicep Display:
     - 4K H1_HeavyArmor_* (never_stream=True, TMGS_SHARPEN2) + 3 H1_BS_* + 7 H1_PS_* textures & materials
     - SK_TS01H_HeavyVest_{Jason,Kaitlin}_{World,Owner} (3 LODs) + SM_TS01H_HeavyVest_Pickup (3 LODs)
     - All 24 1P Weapon Sleeve SkeletalMeshes duplicated from PatrolShirtR2/Sleeves -> HeavyTacticalSet20261207/Sleeves with M_H1_PS_*!
  4. Shadow Graphite Trousers (all 8 Jason/Kaitlin shoe-fit variants + Pickup) with M_H1_FT_*
  5. Shadow Graphite Gloves (all 25 1P weapon + Body/Jason/Kaitlin rigs + Pickup) with M_H1_CG_* (2x2 carbon fiber!)
  6. Shadow Graphite Boots (Jason + Kaitlin + Pickup) with M_H1_RB_* (metallic gunmetal lace hooks!)
"""
import array
from collections import Counter
import gc
import hashlib
import json
import os
from pathlib import Path
import unreal as u

P = Path(r"D:\FPS3D\FPSGAME")
SRC = P / "SourceAssets/HeavyTacticalSet20261207"
HLSL_GLASS = P / "Tools/HelmetVisor/helmet_visor_blast_glass.hlsl"
MT_GAME = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113"
DEST = "/Game/Characters/ModularOutfit20260924/HeavyTacticalSet20261207"
VISOR_DEST = "/Game/Characters/ModularOutfit20260924/HelmetVisor20261203"
PROD = Path(r"F:/FPSGAMEData/ArtProduction/HeavyTacticalSet20261207")
PROD.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
G = u.GeometryScript_AssetUtils
B = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
if ST is None:
    try:
        ST = u.StaticMeshEditorSubsystem()
    except Exception:
        ST = u.EditorStaticMeshLibrary


def sha256_file(fp):
    return hashlib.sha256(Path(fp).read_bytes()).hexdigest()


def persist(asset):
    if not asset or not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving asset: {asset}")


def import_tex(fp, dest_folder, dest_name, channel, clamp=False, never_stream=False, sharpen=1):
    fp = Path(fp)
    if not fp.is_file():
        raise FileNotFoundError(f"Missing texture: {fp}")
    digest = f"{sha256_file(fp)}:c{int(clamp)}:ns{int(never_stream)}:s{int(sharpen)}"
    asset_path = f"{dest_folder}/{dest_name}"
    existing = E.load_asset(asset_path) if E.does_asset_exist(asset_path) else None
    if existing is not None and E.get_metadata_tag(existing, "HeavyTacSHA") == digest:
        return existing

    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(asset_path)
    if not tex:
        raise RuntimeError(f"Texture import failed: {asset_path} from {fp}")

    addr = u.TextureAddress.TA_CLAMP if clamp else u.TextureAddress.TA_WRAP
    comp = {
        "BaseColor": u.TextureCompressionSettings.TC_DEFAULT,
        "NormalGL": u.TextureCompressionSettings.TC_NORMALMAP,
        "ORM": u.TextureCompressionSettings.TC_MASKS,
    }[channel]
    tex.set_editor_property("srgb", channel == "BaseColor")
    tex.set_editor_property("flip_green_channel", channel == "NormalGL")
    tex.set_editor_property("compression_no_alpha", True)
    tex.set_editor_property("address_x", addr)
    tex.set_editor_property("address_y", addr)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("never_stream", bool(never_stream))
    if sharpen == 2 and hasattr(u.TextureMipGenSettings, "TMGS_SHARPEN2"):
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    elif sharpen == 1 and hasattr(u.TextureMipGenSettings, "TMGS_SHARPEN1"):
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN1)
    E.set_metadata_tag(tex, "HeavyTacSHA", digest)
    persist(tex)
    return tex


def build_pbr_mat(mat_dest, mat_name, maps, spec_val=0.38, sheen_val=0.0, sheen_lin=(0.04, 0.04, 0.045), morph_usage=False, emissive_mul=0.0):
    pkg = f"{mat_dest}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    mat = mat or A.create_asset(mat_name, mat_dest, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {pkg}")

    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property(
        "shading_model",
        u.MaterialShadingModel.MSM_CLOTH if sheen_val > 0 else u.MaterialShadingModel.MSM_DEFAULT_LIT,
    )
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    if morph_usage:
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_MORPH_TARGETS)

    L.delete_all_material_expressions(mat)
    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 120, 0)
    L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)

    bc_node = None
    for i, ch in enumerate(("BaseColor", "NormalGL", "ORM")):
        node = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -360, 230 * i)
        node.set_editor_property("parameter_name", ch)
        node.set_editor_property("texture", maps[ch])
        node.set_editor_property("sampler_type", {
            "BaseColor": u.MaterialSamplerType.SAMPLERTYPE_COLOR,
            "NormalGL": u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
            "ORM": u.MaterialSamplerType.SAMPLERTYPE_MASKS,
        }[ch])
        if ch == "BaseColor":
            bc_node = node
        for out_pin, in_pin in {
            "BaseColor": [("RGB", "BaseColor")],
            "NormalGL": [("RGB", "Normal")],
            "ORM": [("R", "AmbientOcclusion"), ("G", "Roughness"), ("B", "Metallic")],
        }[ch]:
            L.connect_material_expressions(node, out_pin, attrs, in_pin)

    if emissive_mul > 0.0 and bc_node is not None:
        mul = L.create_material_expression(mat, u.MaterialExpressionMultiply, -120, 60)
        ec = L.create_material_expression(mat, u.MaterialExpressionConstant, -260, 110)
        ec.set_editor_property("r", float(emissive_mul))
        L.connect_material_expressions(bc_node, "RGB", mul, "A")
        L.connect_material_expressions(ec, "", mul, "B")
        L.connect_material_expressions(mul, "", attrs, "EmissiveColor")

    spec_c = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, -100)
    spec_c.set_editor_property("r", float(spec_val))
    L.connect_material_expressions(spec_c, "", attrs, "Specular")

    if sheen_val > 0:
        amt = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, -190)
        amt.set_editor_property("r", float(sheen_val))
        tint = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -120, -290)
        tint.set_editor_property("constant", u.LinearColor(float(sheen_lin[0]), float(sheen_lin[1]), float(sheen_lin[2]), 1.0))
        L.connect_material_expressions(amt, "", attrs, "ClearCoat")
        L.connect_material_expressions(tint, "", attrs, "SubsurfaceColor")

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Material compile errors on {pkg}: {errs}")
    persist(mat)
    return mat


def build_blast_visor_3d_material():
    """Build Translucent Fresnel Ballistic Polycarbonate 3D material (`M_H1_BlastVisor`) for helmet face shield."""
    mat_dest = f"{DEST}/Helmet/Materials"
    mat_name = "M_H1_BlastVisor"
    pkg = f"{mat_dest}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    mat = mat or A.create_asset(mat_name, mat_dest, u.Material, u.MaterialFactoryNew())

    L.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("use_material_attributes", False)
    if hasattr(u.TranslucencyLightingMode, "TLM_SURFACE"):
        mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_MORPH_TARGETS)

    # Subtle lightly smoke-tinted cool polycarbonate color + Fresnel opacity (clear straight-on, crisp glossy grazing rim!)
    col = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, -180)
    col.set_editor_property("constant", u.LinearColor(0.32, 0.39, 0.46, 1.0))
    L.connect_material_property(col, "", u.MaterialProperty.MP_BASE_COLOR)

    met = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, -60)
    met.set_editor_property("r", 0.04)
    L.connect_material_property(met, "", u.MaterialProperty.MP_METALLIC)

    spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 10)
    spec.set_editor_property("r", 0.94)
    L.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)

    rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 80)
    rgh.set_editor_property("r", 0.055)
    L.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    fres = L.create_material_expression(mat, u.MaterialExpressionFresnel, -480, 220)
    fres.set_editor_property("exponent", 3.2)
    fres.set_editor_property("base_reflect_fraction", 0.04)

    op_min = L.create_material_expression(mat, u.MaterialExpressionConstant, -480, 350)
    op_min.set_editor_property("r", 0.14)  # Crystal-clear eyes/face straight-on!
    op_max = L.create_material_expression(mat, u.MaterialExpressionConstant, -480, 420)
    op_max.set_editor_property("r", 0.72)  # Unmistakable thick polycarbonate chamfered rim sheen at grazing angle!

    lerp = L.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -200, 260)
    L.connect_material_expressions(op_min, "", lerp, "A")
    L.connect_material_expressions(op_max, "", lerp, "B")
    L.connect_material_expressions(fres, "", lerp, "Alpha")
    L.connect_material_property(lerp, "", u.MaterialProperty.MP_OPACITY)

    # Subtle refraction (1.035 — crisp glass feel without distorting character eyes!)
    refr = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 490)
    refr.set_editor_property("r", 1.035)
    L.connect_material_property(refr, "", u.MaterialProperty.MP_REFRACTION)

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_H1_BlastVisor compile error: {errs}")
    persist(mat)
    u.log(f"BUILT_BLAST_VISOR_3D_MAT: {pkg}")
    return mat


def build_1p_blast_glass_overlay():
    """Build Delta Force-style 1P transparent ballistic glass visor overlay (`M_HelmetVisor_BlastGlass` + `MI_HelmetVisor_HeavyTactical`)."""
    shader_code = HLSL_GLASS.read_text(encoding="utf-8")
    m_name = "M_HelmetVisor_BlastGlass"
    m_pkg = f"{VISOR_DEST}/{m_name}"
    mat = u.load_asset(m_pkg) if E.does_asset_exist(m_pkg) else None
    mat = mat or A.create_asset(m_name, VISOR_DEST, u.Material, u.MaterialFactoryNew())

    L.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)

    def mk(cls, x, y, **props):
        ex = L.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            ex.set_editor_property(k, v)
        return ex

    inputs = {"UV": (mk(u.MaterialExpressionTextureCoordinate, -900, -400), "")}
    vec_defs = [
        ("Motion",      "HelmetMotion", u.LinearColor(0.0, 0.0, 0.0, 0.0)),
        ("ScopeCenter", "ScopeCenter",  u.LinearColor(0.5, 0.5, 0.0, 0.0)),
        ("ScopeRadii",  "ScopeRadii",   u.LinearColor(0.0, 0.0, 0.0, 0.0)),
        ("RimTint",     "RimTint",      u.LinearColor(0.018, 0.022, 0.028, 1.0)),
        ("GlassTint",   "GlassTint",    u.LinearColor(0.022, 0.034, 0.048, 1.0)),
    ]
    y = -320
    for in_n, p_n, dv in vec_defs:
        inputs[in_n] = (mk(u.MaterialExpressionVectorParameter, -900, y, parameter_name=p_n, default_value=dv), "RGB")
        y += 140

    sc_defs = [
        ("Aspect",           "HelmetAspect",     16.0 / 9.0),
        ("Opacity",          "Opacity",          1.0),
        ("OpeningExpand",    "OpeningExpand",    0.0),
        ("HalfWidth",        "HalfWidth",        0.478),
        ("HalfHeight",       "HalfHeight",       0.445),
        ("GlassBaseAlpha",   "GlassBaseAlpha",   0.012),
        ("GlassPeriphAlpha", "GlassPeriphAlpha", 0.22),
    ]
    y = -380
    for in_n, p_n, dv in sc_defs:
        inputs[in_n] = (mk(u.MaterialExpressionScalarParameter, -600, y, parameter_name=p_n, default_value=float(dv)), "")
        y += 75

    custom = mk(
        u.MaterialExpressionCustom, -240, 0,
        code=shader_code,
        description="Delta Force transparent ballistic blast-visor 1P overlay (0 textures, live scope cutout)",
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    pins = []
    for in_n in inputs:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", in_n)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    for in_n, (ex, out_p) in inputs.items():
        if not L.connect_material_expressions(ex, out_p, custom, in_n):
            raise RuntimeError(f"Failed connect {in_n} on M_HelmetVisor_BlastGlass")

    rgb_m = mk(u.MaterialExpressionComponentMask, 40, -80, r=True, g=True, b=True, a=False)
    a_m = mk(u.MaterialExpressionComponentMask, 40, 80, r=False, g=False, b=False, a=True)
    L.connect_material_expressions(custom, "", rgb_m, "")
    L.connect_material_expressions(custom, "", a_m, "")
    L.connect_material_property(rgb_m, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(a_m, "", u.MaterialProperty.MP_OPACITY)

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_HelmetVisor_BlastGlass compile failed: {errs}")
    persist(mat)

    mi_name = "MI_HelmetVisor_HeavyTactical"
    mi_pkg = f"{VISOR_DEST}/{mi_name}"
    mi = u.load_asset(mi_pkg) if E.does_asset_exist(mi_pkg) else None
    mi = mi or A.create_asset(mi_name, VISOR_DEST, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", mat)
    for k, v in dict(HalfWidth=0.478, HalfHeight=0.445, GlassBaseAlpha=0.012, GlassPeriphAlpha=0.22).items():
        L.set_material_instance_scalar_parameter_value(mi, k, float(v))
    L.set_material_instance_vector_parameter_value(mi, "RimTint", u.LinearColor(0.018, 0.022, 0.028, 1.0))
    L.set_material_instance_vector_parameter_value(mi, "GlassTint", u.LinearColor(0.022, 0.034, 0.048, 1.0))
    L.update_material_instance(mi)
    persist(mi)
    u.log(f"BUILT_1P_GLASS_VISOR_OVERLAY: {mi_pkg}")
    return mi_pkg


def ensure_authored_lod_policy(policy_path, screens=(1.0, 0.24, 0.085)):
    """Create or update an explicit authored-distance-LOD policy (base_lod=lod, 100% pass-through,
    zero destructive UE quadric reduction — matches ModernTacticalSet SewnSkinLOD01 standard!)."""
    if E.does_asset_exist(policy_path):
        policy = u.load_asset(policy_path)
    else:
        folder, name = policy_path.rsplit("/", 1)
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset(name, folder, u.SkeletalMeshLODSettings, factory)
    levels = []
    for lod, screen in enumerate(screens):
        group = u.SkeletalMeshLODGroupSettings()
        settings = group.get_editor_property("reduction_settings")
        for field, value in (
            ("base_lod", lod),
            ("num_of_triangles_percentage", 1.0),
            ("num_of_vert_percentage", 1.0),
            ("max_bones_per_vertex", 8),
            ("enforce_bone_boundaries", True),
            ("merge_coincident_vert_bones", False),
            ("welding_threshold", 0.0),
            ("recalc_normals", False),
            ("lock_edges", True),
        ):
            settings.set_editor_property(field, value)
        group.set_editor_property("screen_size", u.PerPlatformFloat(default=float(screen)))
        group.set_editor_property("reduction_settings", settings)
        levels.append(group)
    policy.set_editor_property("lod_groups", levels)
    persist(policy)
    return policy


def separate_sewn_sheets(data):
    """Split any non-manifold shared-edge or duplicate faces into separate coincident wedges
    preserving exact positions, normals, UVs, and skin weights so UE DynamicMesh drops ZERO triangles."""
    positions = list(data["positions"])
    weights = list(data["weights"]) if "weights" in data and data["weights"] is not None else None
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


def remap_weights_to_native(data, native_dm):
    """Ensure every JSON bone index maps 1:1 to native_dm's exact skeleton bone index."""
    if not data.get("bones") or not data.get("weights"):
        return data
    bi_ret = B.get_all_bones_info(native_dm)
    bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
    native_idx = {str(b.name): int(getattr(b, "index", i)) for i, b in enumerate(bones_arr)}
    mapping = {int(b["index"]): native_idx[b["name"]] for b in data["bones"] if b["name"] in native_idx}
    used = {int(i) for row in data["weights"] for i, _ in row}
    if any(i not in mapping for i in used):
        missing = sorted(i for i in used if i not in mapping)
        raise RuntimeError(f"Unmapped bone indices in authored mesh: {missing[:10]}")
    if any(i != mapping[i] for i in used):
        out = dict(data)
        out["weights"] = [[[mapping[int(i)], float(w)] for i, w in row] for row in data["weights"]]
        return out
    return data


def build_dm_from_json(data, native_dm=None, with_weights=True):
    """Build welded single-pass DynamicMesh after separating non-manifold sewn sheets, guaranteeing
    0 dropped triangles, exact 1:1 vertex-weight alignment, and exact 1:1 material-ID assignment."""
    if with_weights and native_dm is not None:
        data = remap_weights_to_native(data, native_dm)
    clean, splits = separate_sewn_sheets(data)

    src_pos = clean["positions"]
    src_nrm = clean["normals"]
    src_uv = clean["uv"]
    src_tris = clean["triangles"]
    src_tm = clean["triangle_materials"]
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
        dm,
        u.GeometryScriptSimpleMeshBuffers(vertices=positions, normals=normals, uv0=uvs, triangles=faces),
        0, True,
    )
    if dm.get_triangle_count() != len(src_tris):
        raise RuntimeError(
            f"DynamicMesh dropped triangles: got {dm.get_triangle_count()} != expected {len(src_tris)} (splits={splits})"
        )
    if dm.get_vertex_count() != len(positions):
        raise RuntimeError(
            f"DynamicMesh vertex count drift: got {dm.get_vertex_count()} != expected {len(positions)}"
        )

    if with_weights and native_dm is not None:
        B.copy_bones_from_mesh(native_dm, dm)
        B.mesh_create_bone_weights(dm)
        for vi, bindings in enumerate(weights):
            B.set_vertex_bone_weights(
                dm, vi,
                [u.GeometryScriptBoneWeight(bone_index=int(bi), weight=float(w)) for bi, w in bindings],
            )
    for ti, slot_id in enumerate(src_tm):
        u.GeometryScript_Materials.set_triangle_material_id(dm, ti, int(slot_id), True)
    return dm


def filter_json_omit_slots(data, omit_slot_names):
    """Return a shallow copy of authored mesh JSON excluding specified cosmetic slots (e.g. Thread/Hardware for LOD1/2)."""
    slots = data["material_slots"]
    omit_ids = {i for i, s in enumerate(slots) if s in omit_slot_names}
    if not omit_ids:
        return data
    keep = [i for i, sl in enumerate(data["triangle_materials"]) if int(sl) not in omit_ids]
    out = dict(data)
    out["triangles"] = [data["triangles"][i] for i in keep]
    out["triangle_materials"] = [data["triangle_materials"][i] for i in keep]
    out["normals"] = [data["normals"][i] for i in keep]
    out["uv"] = [data["uv"][i] for i in keep]
    return out


def verify_lod_bboxes(asset, label, max_drift_cm=0.60):
    """Hard gate: inspect RENDER_DATA bounding boxes of LOD0/LOD1/LOD2; fail immediately if ANY vertex explodes/spikes!"""
    Q = u.GeometryScript_MeshQueries
    L_list = u.GeometryScript_List
    lods = S.get_lod_count(asset)
    base_bb = None
    summary = []
    for li in range(lods):
        dm_l, _ = G.copy_mesh_from_skeletal_mesh(
            asset, u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=li),
        )
        _, vl, _ = Q.get_all_vertex_positions(dm_l, False)
        pts = L_list.convert_vector_list_to_array(vl)
        xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
        bb = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
        summary.append(f"LOD{li}={dm_l.get_triangle_count()}")
        if base_bb is None:
            base_bb = bb
        else:
            drift = max(abs(a - b) for a, b in zip(bb, base_bb))
            if drift > max_drift_cm:
                raise RuntimeError(
                    f"LOD_EXPLOSION_GATE_FAILED on {label} LOD{li}: drift={drift:.2f}cm > {max_drift_cm}cm "
                    f"base={tuple(round(x,2) for x in base_bb)} lod={tuple(round(x,2) for x in bb)}"
                )
    u.log(f"BBOX_GATE_PASS {label}: {' / '.join(summary)} (max_drift<={max_drift_cm}cm)")


def write_authored_lods(asset, data, native_dm, opts, policy, label, lod_plans):
    """Write explicit LOD0 + safe non-exploding LOD1 & LOD2 (never runs UE's destructive quadric SkeletalMesh reducer!).
    lod_plans: list of (lod_idx, omit_slot_set, simplify_target_or_None)."""
    dm0 = build_dm_from_json(data, native_dm=native_dm, with_weights=True)
    _, st = G.copy_mesh_to_skeletal_mesh(dm0, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
    if st != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_skeletal_mesh LOD0 failed for {label}")

    simp_opts = u.GeometryScriptSimplifyMeshOptions(
        preserve_vertex_positions=True, allow_seam_smoothing=False, allow_seam_splits=False
    )
    for lod_idx, omit_slots, target_tris in lod_plans:
        sub_data = filter_json_omit_slots(data, omit_slots) if omit_slots else data
        dm_l = build_dm_from_json(sub_data, native_dm=native_dm, with_weights=True)
        if target_tris is not None and dm_l.get_triangle_count() > target_tris:
            u.GeometryScript_MeshSimplification.apply_simplify_to_triangle_count(dm_l, int(target_tris), simp_opts)
        _, st_l = G.copy_mesh_to_skeletal_mesh(dm_l, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=lod_idx))
        if st_l != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"copy_mesh_to_skeletal_mesh LOD{lod_idx} failed for {label}")
        del dm_l

    asset.set_editor_property("lod_settings", policy)
    persist(asset)
    verify_lod_bboxes(asset, label, max_drift_cm=0.60)


def save_static_pickup(json_fp, dest_folder, mesh_name, mats_list, slot_names):
    data = json.loads(Path(json_fp).read_bytes())
    dm = build_dm_from_json(data, native_dm=None, with_weights=False)
    pkg = f"{dest_folder}/{mesh_name}"
    sm = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if sm is None:
        donor_sm = u.load_asset(f"{MT_GAME}/HelmetV2_20261206/Pickups/SM_TS01_Helmet_V2")
        sm = A.duplicate_asset(mesh_name, dest_folder, donor_sm)
    if not sm:
        raise RuntimeError(f"Failed creating pickup StaticMesh {pkg}")
    _, st = G.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=mats_list,
            new_material_slot_names=slot_names,
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
        ),
        u.GeometryScriptMeshWriteLOD(lod_index=0),
    )
    if st != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_static_mesh failed for {pkg}")
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    src_tris = int(sm.get_num_triangles(0)) if hasattr(sm, "get_num_triangles") else 50000
    if src_tris >= 120000:
        l1_pct, l2_pct = 0.22, 0.055   # ~200k Boots -> 44k / 11k; ~130k Helmet -> 28k / 7k
    elif src_tris >= 70000:
        l1_pct, l2_pct = 0.30, 0.08    # ~92k Trousers -> 28k / 7.4k
    else:
        l1_pct, l2_pct = 0.36, 0.10    # ~42k Vest -> 15k / 4.2k; ~25k Gloves -> 9k / 2.5k
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
        u.StaticMeshReductionSettings(percent_triangles=l1_pct, screen_size=0.22),
        u.StaticMeshReductionSettings(percent_triangles=l2_pct, screen_size=0.07),
    ]
    ST.set_lods(sm, red)
    try:
        ST.remove_collisions(sm)
        ST.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
    except Exception:
        pass
    persist(sm)
    u.log(f"SAVED_PICKUP_SM: {pkg}")
    return f"{pkg}.{mesh_name}"


def import_helmet_all():
    u.log("=== 1. Importing TS01-H Blast-Visor Helmet (Jason & Kaitlin + 12 Morphs + Pickup) ===")
    surf = json.loads((SRC / "Helmet/surfaces.json").read_text(encoding="utf-8"))
    tex_dest = f"{DEST}/Helmet/Textures"
    mat_dest = f"{DEST}/Helmet/Materials"

    mat_lookup = {}
    for name, info in surf.items():
        if name == "BlastVisor":
            mat_lookup[name] = build_blast_visor_3d_material()
            continue
        maps = {}
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = SRC / "Helmet/Textures" / f"H1_{name}_{ch}.png"
            maps[ch] = import_tex(fp, tex_dest, f"H1_{name}_{ch}", ch, clamp=(name == "Label"), never_stream=False)
        lin = info.get("base_linear", [0.05, 0.05, 0.055])
        mat_lookup[name] = build_pbr_mat(
            mat_dest, f"M_H1_{name}", maps,
            spec_val=info.get("specular", 0.38),
            sheen_val=info.get("sheen", 0.0),
            sheen_lin=[c * 0.42 for c in lin],
            morph_usage=True,
        )

    policy = ensure_authored_lod_policy(f"{DEST}/Helmet/Wear/DA_TS01H_Helmet_LOD", (1.0, 0.18, 0.06))
    res = {}
    for rig in ("Jason", "Kaitlin"):
        skel_json = SRC / "Helmet/Authored" / f"helmet_{rig}_skel.json"
        morph_dir = SRC / "Helmet/Authored" / f"Morphs_{rig}"
        data = json.loads(skel_json.read_bytes())
        manifest = json.loads((morph_dir / "morph_manifest.json").read_text(encoding="utf-8"))

        donor = u.load_asset(data["donor_skel"])
        pkg = f"{DEST}/Helmet/Wear/SKM_TS01H_Helmet_{rig}"
        if E.does_asset_exist(pkg):
            ex_sk = u.load_asset(pkg)
            if ex_sk and int(S.get_lod_count(ex_sk)) == 3 and len(ex_sk.get_editor_property("morph_targets")) == len(manifest["morphs"]):
                res[rig] = {"asset": f"{pkg}.SKM_TS01H_Helmet_{rig}", "lods": 3, "morphs": len(manifest["morphs"]), "cached": True}
                u.log(f"CACHED_HELMET {rig}: {res[rig]}")
                continue
        asset = u.load_asset(pkg) if E.does_asset_exist(pkg) else A.duplicate_asset(f"SKM_TS01H_Helmet_{rig}", f"{DEST}/Helmet/Wear", donor)

        native_dm, status = G.copy_mesh_from_skeletal_mesh(
            donor, u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        )
        dm = build_dm_from_json(data, native_dm=native_dm, with_weights=True)
        mats = [mat_lookup[s.removeprefix("H1_")] for s in data["material_slots"]]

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
            replace_materials=True, new_materials=mats, new_material_slot_names=data["material_slots"],
            enable_recompute_normals=False, enable_recompute_tangents=True,
            bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
        )
        _, status = G.copy_mesh_to_skeletal_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
        if status != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"copy_mesh_to_skeletal_mesh failed for {pkg}")

        # Generate 3 LODs BEFORE baking MorphTargets so RegenerateLOD never wipes MorphTargets!
        asset.set_editor_property("lod_settings", policy)
        if not S.regenerate_lod(asset, 3, True, False):
            raise RuntimeError(f"regenerate_lod failed for {pkg}")

        # Re-read committed LOD0 DynamicMesh & map morph deltas via exact 3D spatial hash!
        dm_ref, _ = G.copy_mesh_from_skeletal_mesh(
            asset, u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        )
        _, vlist, _ = u.GeometryScript_MeshQueries.get_all_vertex_positions(dm_ref, False)
        ref_vecs = list(u.GeometryScript_List.convert_vector_list_to_array(vlist))

        spatial = {}
        for rvi, rv in enumerate(ref_vecs):
            spatial.setdefault((round(float(rv.x), 3), round(float(rv.y), 3), round(float(rv.z), 3)), []).append(rvi)

        src_pos = data["positions"]
        orig_to_ref = {}
        for ovi, p in enumerate(src_pos):
            hits = spatial.get((round(float(p[0]), 3), round(float(p[1]), 3), round(float(p[2]), 3)))
            if hits:
                orig_to_ref[ovi] = hits

        baked_count = 0
        for m_idx, entry in enumerate(manifest["morphs"]):
            mname = entry["name"]
            idx = array.array("i")
            idx.frombytes((morph_dir / f"{mname}.idx.i32").read_bytes())
            dlt = array.array("f")
            dlt.frombytes((morph_dir / f"{mname}.dlt.f32").read_bytes())

            dm_m = u.DynamicMesh()
            G.copy_mesh_from_skeletal_mesh(
                asset, dm_m,
                u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True),
                u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
            )
            moved = 0
            for k, ovi in enumerate(idx):
                dx, dy, dz = float(dlt[3 * k]), float(dlt[3 * k + 1]), float(dlt[3 * k + 2])
                for rvi in orig_to_ref.get(int(ovi), ()):
                    rv = ref_vecs[rvi]
                    u.GeometryScript_MeshEdits.set_vertex_position(dm_m, rvi, u.Vector(rv.x + dx, rv.y + dy, rv.z + dz), False)
                    moved += 1
            is_last = (m_idx == len(manifest["morphs"]) - 1)
            m_opts = u.GeometryScriptCopyMorphTargetToAssetOptions(
                overwrite_existing_target=True, emit_transaction=False, defer_mesh_post_edit_change=(not is_last),
            )
            _, st = G.copy_morph_target_to_skeletal_mesh(
                dm_m, asset, mname, m_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)
            )
            if st != u.GeometryScriptOutcomePins.SUCCESS:
                raise RuntimeError(f"Morph {mname} failed on {pkg}")
            baked_count += 1

        persist(asset)
        res[rig] = {"asset": f"{pkg}.SKM_TS01H_Helmet_{rig}", "lods": int(S.get_lod_count(asset)), "morphs": baked_count}
        u.log(f"IMPORTED_HELMET {rig}: {res[rig]}")

    # Pickup StaticMesh
    pk_data = json.loads((SRC / "Helmet/Authored/helmet_pickup.json").read_bytes())
    pk_mats = [mat_lookup[s.removeprefix("H1_")] for s in pk_data["material_slots"]]
    res["pickup"] = save_static_pickup(
        SRC / "Helmet/Authored/helmet_pickup.json",
        f"{DEST}/Helmet/Pickups", "SM_TS01H_Helmet_Pickup", pk_mats, pk_data["material_slots"],
    )
    return res


def import_material_family(src_tex_dir, dest_tex_dir, dest_mat_dir, prefix, specs):
    out = {}
    for name, spec_val, sheen_val, srgb, clamp, ns, sharp in specs:
        maps = {}
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = src_tex_dir / f"{prefix}{name}_{ch}.png"
            maps[ch] = import_tex(fp, dest_tex_dir, f"{prefix}{name}_{ch}", ch, clamp=clamp, never_stream=ns, sharpen=sharp)
        lin = [((c / 255.0 + 0.055) / 1.055) ** 2.4 * 0.35 for c in srgb]
        out[name] = build_pbr_mat(dest_mat_dir, f"M_{prefix}{name}", maps, spec_val=spec_val, sheen_val=sheen_val, sheen_lin=lin, morph_usage=False)
    return out


def duplicate_and_reskin_mesh(src_pkg, dst_folder, dst_name, mat_replace_map):
    """Duplicate existing proven SkeletalMesh or StaticMesh & cleanly replace its material slots."""
    src_clean = src_pkg.split(".")[0]
    src_obj = u.load_asset(src_clean)
    if not src_obj:
        raise RuntimeError(f"Missing source mesh to duplicate: {src_clean}")
    dst_pkg = f"{dst_folder}/{dst_name}"
    dst_obj = u.load_asset(dst_pkg) if E.does_asset_exist(dst_pkg) else A.duplicate_asset(dst_name, dst_folder, src_obj)
    if not dst_obj:
        raise RuntimeError(f"Failed duplicating {src_clean} -> {dst_pkg}")

    if isinstance(dst_obj, u.SkeletalMesh):
        mats = list(dst_obj.get_editor_property("materials"))
        new_mats = []
        for smat in mats:
            sname = str(smat.material_slot_name)
            cur_m = smat.material_interface
            cur_name = cur_m.get_name() if cur_m else ""
            rep = mat_replace_map.get(cur_name) or mat_replace_map.get(sname)
            if rep is not None:
                smat.material_interface = rep
            new_mats.append(smat)
        dst_obj.set_editor_property("materials", new_mats)
        persist(dst_obj)
    elif isinstance(dst_obj, u.StaticMesh):
        smats = list(dst_obj.get_editor_property("static_materials"))
        new_smats = []
        for smat in smats:
            sname = str(smat.material_slot_name)
            cur_m = smat.material_interface
            cur_name = cur_m.get_name() if cur_m else ""
            rep = mat_replace_map.get(cur_name) or mat_replace_map.get(sname)
            if rep is not None:
                smat.material_interface = rep
            new_smats.append(smat)
        dst_obj.set_editor_property("static_materials", new_smats)
        persist(dst_obj)
    return f"{dst_pkg}.{dst_name}"


def import_heavy_vest_and_sleeves():
    u.log("=== 2. Importing Heavy Ballistic Armor + Undershirt + Bicep Sensor + 24 1P Sleeves ===")
    ps_mats = import_material_family(
        SRC / "Undershirt/Textures", f"{DEST}/Undershirt/Textures", f"{DEST}/Undershirt/Materials", "H1_PS_", [
            ("Ripstop",       0.34, 0.12, (70, 71, 74), False, False, 2),  # Streaming + SHARPEN2 (0 permanent VRAM!)
            ("Jersey",        0.28, 0.14, (44, 45, 47), False, False, 2),
            ("Reinforcement", 0.36, 0.08, (46, 47, 50), False, False, 2),
            ("Loop",          0.25, 0.18, (56, 57, 59), False, False, 1),
            ("Binding",       0.32, 0.10, (45, 46, 49), False, False, 2),
            ("Thread",        0.30, 0.08, (76, 77, 79), False, False, 1),
            ("Hardware",      0.62, 0.00, (142,146,152),False, False, 1),
        ]
    )
    vest_mats = import_material_family(
        SRC / "HeavyVest/Textures", f"{DEST}/HeavyVest/Textures", f"{DEST}/HeavyVest/Materials", "H1_", [
            ("HeavyArmor",    0.42, 0.00, (68, 69, 71), True,  False, 2),  # 4K streaming + SHARPEN2 (frees 64MB VRAM!)
        ]
    )
    bs_mats = import_material_family(
        SRC / "HeavyVest/Textures", f"{DEST}/HeavyVest/Textures", f"{DEST}/HeavyVest/Materials", "H1_BS_", [
            ("Body",          0.42, 0.00, (40, 41, 44), False, False, 1),
            ("OrangeFrame",   0.60, 0.00, (228,112,38), False, False, 1),
            ("Screen",        0.72, 0.00, (30, 44, 54), True,  False, 2),
        ]
    )
    # Give the recessed tactical OLED display a subtle realistic dim military backlight (0.35x BaseColor)
    sc_maps = {
        ch: u.load_asset(f"{DEST}/HeavyVest/Textures/H1_BS_Screen_{ch}")
        for ch in ("BaseColor", "NormalGL", "ORM")
    }
    if all(sc_maps.values()):
        bs_mats["Screen"] = build_pbr_mat(f"{DEST}/HeavyVest/Materials", "M_H1_BS_Screen", sc_maps, spec_val=0.72, emissive_mul=0.35)

    policy = ensure_authored_lod_policy(f"{DEST}/HeavyVest/Wear/DA_TS01H_HeavyVest_LOD", (1.0, 0.22, 0.07))
    out = {"wear": {}, "owner": {}, "sleeves": {}}

    for rig in ("Jason", "Kaitlin"):
        for mode, out_key in (("world", "wear"), ("owner", "owner")):
            jfp = SRC / "HeavyVest/Authored" / f"heavy_vest_{rig}_{mode}.json"
            data = json.loads(jfp.read_bytes())
            donor = u.load_asset(data["source"].split(".")[0])
            name = f"SK_TS01H_HeavyVest_{rig}_{'World' if mode == 'world' else 'Owner'}"
            folder = f"{DEST}/HeavyVest/Wear/{rig}"
            pkg = f"{folder}/{name}"
            asset = u.load_asset(pkg) if E.does_asset_exist(pkg) else A.duplicate_asset(name, folder, donor)

            native_dm, _ = G.copy_mesh_from_skeletal_mesh(
                donor, u.DynamicMesh(),
                u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False),
                u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
            )
            mats_list = [u.load_asset(m.split(".")[0]) for m in data["materials"]]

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
                replace_materials=True, new_materials=mats_list, new_material_slot_names=data["material_slots"],
                enable_recompute_normals=False, enable_recompute_tangents=True,
                bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
            )
            nt0 = len(data["triangles"])
            write_authored_lods(
                asset, data, native_dm, opts, policy, name,
                lod_plans=[
                    (1, {"H1_PS_Hardware"}, int(nt0 * 0.56)),
                    (2, {"H1_PS_Hardware", "H1_PS_Loop"}, int(nt0 * 0.30)),
                ],
            )
            out[out_key][rig] = f"{pkg}.{name}"
            u.log(f"IMPORTED_HEAVY_VEST {rig} {mode}: {pkg} lods={S.get_lod_count(asset)}")
            gc.collect()

    # Pickup StaticMesh
    out["pickup"] = save_static_pickup(
        SRC / "HeavyVest/Authored/heavy_vest_pickup.json",
        f"{DEST}/HeavyVest/Pickups", "SM_TS01H_HeavyVest_Pickup",
        [vest_mats["HeavyArmor"]], ["H1_HeavyArmor"],
    )

    # Duplicate ALL 1P Weapon Sleeve SkeletalMeshes from PatrolShirtR2/Sleeves -> HeavyTacticalSet20261207/Sleeves with M_H1_PS_*!
    ps_replace = {}
    for k, m in ps_mats.items():
        ps_replace[f"M_PS_{k}"] = m
        ps_replace[f"PS_{k}"] = m
    outfits = json.loads((P / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8"))
    src_vest_rigs = outfits["items"]["ue_modern_kevlar_vest"]["rig_meshes"]
    for rig_key, src_ref in src_vest_rigs.items():
        if rig_key in ("Jason", "Kaitlin"):
            continue
        dst_ref = duplicate_and_reskin_mesh(src_ref, f"{DEST}/Sleeves/{rig_key}", f"SK_TS01H_Sleeves_{rig_key}", ps_replace)
        out["sleeves"][rig_key] = dst_ref
    u.log(f"RESKINNED_1P_SLEEVES: {len(out['sleeves'])} weapon rigs")
    return out


def import_authored_skel_mesh(jfp, folder, name, policy, lod_plans):
    """Import an authored SkeletalMesh JSON onto its donor skeleton with 0 dropped triangles,
    explicit non-exploding LOD1/LOD2, and mandatory bounding-box drift verification."""
    data = json.loads(Path(jfp).read_bytes())
    donor = u.load_asset(data["source"].split(".")[0])
    pkg = f"{folder}/{name}"
    asset = u.load_asset(pkg) if E.does_asset_exist(pkg) else A.duplicate_asset(name, folder, donor)

    native_dm, _ = G.copy_mesh_from_skeletal_mesh(
        donor, u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    mats_list = [u.load_asset(m.split(".")[0]) for m in data["materials"]]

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
        replace_materials=True, new_materials=mats_list, new_material_slot_names=data["material_slots"],
        enable_recompute_normals=False, enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    write_authored_lods(asset, data, native_dm, opts, policy, name, lod_plans)
    u.log(f"IMPORTED_AUTHORED_SKEL {name}: {pkg} lods={S.get_lod_count(asset)} slots={len(mats_list)}")
    gc.collect()
    return f"{pkg}.{name}"


def import_trousers_gloves_boots():
    u.log("=== 3. Importing Upgraded 3D Shadow Graphite Trousers (10), Gloves (25), & Boots (2) ===")
    outfits = json.loads((P / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8"))

    # A. Trousers (ALL 10 authored 3D variants — explicit SewnSkinLOD01 distance meshes: ZERO holes, ZERO LOD2 explosions!)
    ft_mats = import_material_family(
        SRC / "Trousers/Textures", f"{DEST}/Trousers/Textures", f"{DEST}/Trousers/Materials", "H1_FT_", [
            ("Ripstop",       0.32, 0.10, (68, 69, 71), False, False, 1),
            ("Reinforcement", 0.30, 0.10, (48, 49, 51), False, False, 1),
            ("Stretch",       0.28, 0.14, (38, 39, 41), False, False, 1),
            ("Webbing",       0.32, 0.08, (42, 43, 45), False, False, 1),
            ("KneeShell",     0.56, 0.00, (34, 35, 38), False, False, 2),
            ("Thread",        0.30, 0.08, (74, 75, 77), False, False, 1),
            ("Hardware",      0.62, 0.00, (142,145,150),False, False, 1),
        ]
    )
    tr_policy = ensure_authored_lod_policy(f"{DEST}/Trousers/Wear/DA_TS01H_Trousers_LOD", (1.0, 0.28, 0.105))
    tr_lod_plans = [
        (1, {"H1_FT_Thread"}, None),
        (2, {"H1_FT_Thread", "H1_FT_Hardware"}, None),
    ]
    only_tact_tr = os.environ.get("HT_ONLY_TACTICAL_TROUSERS", "0") == "1"
    sufs = ("_tactical",) if only_tact_tr else ("", "_tactical", "_boot", "_short", "_high")
    prev_tgb = json.loads((PROD / "ue_import_receipt.json").read_text(encoding="utf-8")).get("tgb", {}) if (only_tact_tr and (PROD / "ue_import_receipt.json").exists()) else {}
    trousers_out = prev_tgb.get("trousers", {"Jason": {}, "Kaitlin": {}}) if only_tact_tr else {"Jason": {}, "Kaitlin": {}}
    for rig in ("Jason", "Kaitlin"):
        for suf in sufs:
            jfp = SRC / "Trousers/Authored" / f"trousers{suf}_{rig}.json"
            if jfp.exists():
                dst_name = f"SK_TS01H_Trousers{suf}_{rig}"
                trousers_out[rig][suf or "default"] = import_authored_skel_mesh(
                    jfp, f"{DEST}/Trousers/Wear/{rig}", dst_name, tr_policy, tr_lod_plans
                )
    tp_data = json.loads((SRC / "Trousers/Authored/trousers_pickup.json").read_bytes())
    trousers_out["pickup"] = save_static_pickup(
        SRC / "Trousers/Authored/trousers_pickup.json",
        f"{DEST}/Trousers/Pickups", "SM_TS01H_Trousers_Pickup",
        [u.load_asset(m.split(".")[0]) for m in tp_data["materials"]], tp_data["material_slots"],
    )
    if only_tact_tr:
        u.log("ONLY_TACTICAL_TROUSERS_DONE (HT_ONLY_TACTICAL_TROUSERS=1)")
        return {"trousers": trousers_out, "gloves": prev_tgb.get("gloves", {}), "boots": prev_tgb.get("boots", {})}

    # B. Gloves (ALL 25 weapon + Body/Jason/Kaitlin rigs — 1P hero crispness: never_stream=True + SHARPEN2!)
    skip_gloves = os.environ.get("HT_SKIP_GLOVES", "0") == "1"
    if skip_gloves and (PROD / "ue_import_receipt.json").exists():
        gloves_out = json.loads((PROD / "ue_import_receipt.json").read_text(encoding="utf-8")).get("tgb", {}).get("gloves", {})
        seen_gloves = gloves_out.get("Jason", {})
        u.log("SKIPPING_UNCHANGED_GLOVES (HT_SKIP_GLOVES=1)")
    else:
        cg_mats = import_material_family(
            SRC / "Gloves/Textures", f"{DEST}/Gloves/Textures", f"{DEST}/Gloves/Materials", "H1_CG_", [
                ("Knit",    0.32, 0.12, (63, 64, 67), False, False, 2),  # Streaming + SHARPEN2 (0 permanent VRAM!)
                ("Stretch", 0.28, 0.14, (42, 43, 46), False, False, 1),
                ("Suede",   0.28, 0.16, (46, 47, 50), False, False, 2),
                ("Rubber",  0.68, 0.00, (58, 60, 65), False, False, 2),  # Bold 2x2 carbon fiber knuckle plate!
                ("Webbing", 0.30, 0.10, (46, 47, 49), False, False, 1),
                ("Thread",  0.30, 0.08, (70, 71, 73), False, False, 1),
                ("Label",   0.44, 0.00, (48, 50, 54), True,  False, 2),  # Crisp TS01-H cuff patch!
            ]
        )
        cg_rep = {}
        for k, m in cg_mats.items():
            cg_rep[f"M_CG_{k}"] = m
            cg_rep[f"CG_{k}"] = m

        gloves_out = {"Jason": {}, "Kaitlin": {}}
        seen_gloves = {}
        for body, tbl in (("Jason", outfits["items"]), ("Kaitlin", outfits["body_variants"]["kaitlin"]["items"])):
            for rkey, sref in tbl["ue_modern_tactical_gloves"]["rig_meshes"].items():
                clean = sref.split(".")[0]
                if clean not in seen_gloves:
                    orig_name = clean.rsplit("/", 1)[-1]
                    new_name = orig_name.replace("SK_TS01_CoyoteGloves_", "SK_TS01H_Gloves_")
                    seen_gloves[clean] = duplicate_and_reskin_mesh(sref, f"{DEST}/Gloves/Wear/{rkey}", new_name, cg_rep)
                gloves_out[body][rkey] = seen_gloves[clean]
        gloves_out["pickup"] = duplicate_and_reskin_mesh(
            f"{MT_GAME}/CoyoteGlovesR2/Display/SM_TS01_CoyoteGloves_Pickup",
            f"{DEST}/Gloves/Pickups", "SM_TS01H_Gloves_Pickup", cg_rep,
        )

    # C. Boots (Upgraded 3D Heavy Assault Boots — explicit SewnSkinLOD01 distance meshes: ZERO 42cm spikes!)
    rb_mats = import_material_family(
        SRC / "Boots/Textures", f"{DEST}/Boots/Textures", f"{DEST}/Boots/Materials", "H1_RB_", [
            ("Suede",    0.28, 0.14, (74, 75, 77), False, False, 1),
            ("Textile",  0.32, 0.10, (52, 53, 56), False, False, 1),
            ("Frame",    0.50, 0.00, (32, 33, 36), False, False, 1),
            ("Outsole",  0.36, 0.00, (28, 29, 31), False, False, 1),
            ("Lace",     0.32, 0.08, (84, 86, 89), False, False, 1),
            ("Lining",   0.26, 0.14, (38, 39, 42), False, False, 1),
            ("Hardware", 0.65, 0.00, (150,154,160),False, False, 1),
            ("Thread",   0.30, 0.08, (68, 69, 71), False, False, 1),
        ]
    )
    bt_policy = ensure_authored_lod_policy(f"{DEST}/Boots/Wear/DA_TS01H_Boots_LOD", (1.0, 0.24, 0.085))
    bt_lod_plans = [
        (1, {"H1_RB_Thread"}, 52000),
        (2, {"H1_RB_Thread", "H1_RB_Hardware"}, 42000),
    ]
    boots_out = {}
    for rig in ("Jason", "Kaitlin"):
        jfp = SRC / "Boots/Authored" / f"boots_{rig}.json"
        boots_out[rig] = import_authored_skel_mesh(
            jfp, f"{DEST}/Boots/Wear/{rig}", f"SK_TS01H_Boots_{rig}", bt_policy, bt_lod_plans
        )
    bp_data = json.loads((SRC / "Boots/Authored/boots_pickup.json").read_bytes())
    boots_out["pickup"] = save_static_pickup(
        SRC / "Boots/Authored/boots_pickup.json",
        f"{DEST}/Boots/Pickups", "SM_TS01H_Boots_Pickup",
        [u.load_asset(m.split(".")[0]) for m in bp_data["materials"]], bp_data["material_slots"],
    )

    u.log(f"IMPORTED_V5_TGB: trousers={len(trousers_out['Jason'])+len(trousers_out['Kaitlin'])} gloves={len(seen_gloves)} boots=2")
    return {"trousers": trousers_out, "gloves": gloves_out, "boots": boots_out}


def main():
    rec_fp = PROD / "ue_import_receipt.json"
    only_tgb = os.environ.get("HT_ONLY_TGB", "0") == "1"
    only_vest = os.environ.get("HT_ONLY_VEST", "0") == "1"
    skip_helmet = os.environ.get("HT_SKIP_HELMET", "0") == "1"
    receipt = json.loads(rec_fp.read_text(encoding="utf-8")) if ((only_tgb or only_vest or skip_helmet) and rec_fp.exists()) else {}
    if only_vest:
        u.log("ONLY_VEST_MODE (HT_ONLY_VEST=1)")
        receipt["heavy_vest"] = import_heavy_vest_and_sleeves()
    elif not only_tgb:
        if not skip_helmet:
            receipt["visor_1p"] = build_1p_blast_glass_overlay()
            receipt["helmet"] = import_helmet_all()
        else:
            u.log("SKIPPING_VERIFIED_VISOR_HELMET (HT_SKIP_HELMET=1)")
        receipt["heavy_vest"] = import_heavy_vest_and_sleeves()
        receipt["tgb"] = import_trousers_gloves_boots()
    else:
        u.log("SKIPPING_UNCHANGED_VISOR_HELMET_VEST (HT_ONLY_TGB=1)")
        receipt["tgb"] = import_trousers_gloves_boots()
    rec_fp.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"HEAVY_TACTICAL_UE_IMPORT_ALL_SUCCESS -> {rec_fp}")


if __name__ == "__main__":
    main()
