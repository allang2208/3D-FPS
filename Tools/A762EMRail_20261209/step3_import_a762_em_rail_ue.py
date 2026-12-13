"""Step 3: Import A762 Legendary Electromagnetic Accelerator Rail System into UE 5.8.

Creates:
  - /Game/Weapons/A762/V2_20261209/EMRail/Textures/T_A762EM_{Body,Handguard}_{BC,R,N,Mask}
  - /Game/Weapons/A762/V2_20261209/EMRail/Textures/T_A762EM_Emissive_{RGB,PulseMask}
  - /Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_{Body,Handguard,Copper}
  - /Game/Weapons/A762/V2_20261209/EMRail/Materials/M_A762EM_Emissive (SM6, EyeAdaptationInverse, TwoSided=False)
  - /Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny (11 slots, slots 0..8 exact parity with SK_A762_Manny, 4 LODs, Non-Nanite)
  - Syncs Content/ColdSteelData/modular_outfits.json (hide_source_materials: [7, 8] for 3P/multiplayer).
"""
import array
import hashlib
import json
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762EMRail_20261209")
TEX_SRC = PROD / "Textures"
EXP_DIR = PROD / "Exports"

V2_GAME = "/Game/Weapons/A762/V2_20261209"
EM_GAME = f"{V2_GAME}/EMRail"
SRC_SK = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny"
DST_SK = f"{EM_GAME}/SK_A762_EMRail_Manny"

PRESET_METAL = "/Game/Weapons/WeaponSurface/Presets/MI_WS_CleanSatinSteel"
PRESET_POLY = "/Game/Weapons/WeaponSurface/Presets/MI_WS_CleanPolymer"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
UVS = u.GeometryScript_UVs
NRM = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials
BW = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

REV_TAG = "A762EMRail_20261209_v2_3"

UNIFIED_FACTORY_SLOTS = (
    # (short, slot_name, is_metal, metallic, spec, edge_hl, edge_wear, cav_dark, ao_str, bead_sc, edge_col)
    ("FactoryRearGrip",     "M_A762_FactoryRearGrip",     False, 0.00, 0.36, 0.025, 0.000, 0.12, 0.58, 18.0, (0.045, 0.052, 0.064)),
    ("FactoryStock_Metal",  "M_A762_FactoryStock_Metal",  True,  0.76, 0.50, 0.042, 0.025, 0.11, 0.58, 28.0, (0.115, 0.135, 0.165)),
    ("FactoryStock_Rubber", "M_A762_FactoryStock_Rubber", False, 0.00, 0.28, 0.014, 0.000, 0.14, 0.62, 18.0, (0.030, 0.036, 0.044)),
    ("Magazine",            "M_A762_Magazine",            False, 0.00, 0.42, 0.038, 0.000, 0.12, 0.58, 28.0, (0.060, 0.070, 0.084)),
    ("Flash_Hider",         "M_A762_Flash_Hider",         True,  0.78, 0.50, 0.045, 0.025, 0.11, 0.58, 18.0, (0.115, 0.135, 0.165)),
)


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def persist(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def check_ok(result, label):
    pins = [x for x in result if isinstance(x, u.GeometryScriptOutcomePins)] if isinstance(result, tuple) else []
    if pins and pins[0] != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"{label} failed: {pins}")


def import_one_tex(fp: Path, dest_dir: str, tname: str, kind: str):
    if not fp.exists():
        raise FileNotFoundError(f"Missing texture PNG: {fp}")
    pkg = f"{dest_dir}/{tname}"
    fsha = sha_file(fp)
    existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if existing is not None and E.get_metadata_tag(existing, "A762EMTexSHA") == fsha:
        return existing

    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = dest_dir
    task.destination_name = tname
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])

    tx = u.load_asset(pkg)
    if not tx:
        raise RuntimeError(f"Import failed: {fp}")
    tx.set_editor_property("never_stream", False)
    tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    if kind == "BC":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "R":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_GRAYSCALE)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        try:
            tx.set_editor_property("flip_green_channel", False)
        except Exception:
            pass
    else:  # Mask
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)

    E.set_metadata_tag(tx, "A762EMTexSHA", fsha)
    persist(tx)
    u.log(f"IMPORTED_EM_TEX: {pkg}")
    return tx


def import_all_textures():
    tex_dest = f"{EM_GAME}/Textures"
    out = {}
    for short in ("Body", "Handguard"):
        out[short] = {}
        for suf in ("BC", "R", "N", "Mask"):
            out[short][suf] = import_one_tex(
                TEX_SRC / f"T_A762EM_{short}_{suf}.png",
                tex_dest,
                f"T_A762EM_{short}_{suf}",
                suf,
            )
    out["Emissive"] = {
        "RGB": import_one_tex(TEX_SRC / "T_A762EM_Emissive_RGB.png", tex_dest, "T_A762EM_Emissive_RGB", "BC"),
        "PulseMask": import_one_tex(TEX_SRC / "T_A762EM_Emissive_PulseMask.png", tex_dest, "T_A762EM_Emissive_PulseMask", "R"),
    }
    # V2.3 Unified dark obsidian-titanium BC textures for reused factory parts (reuse crisp V2 R/N/Mask maps -> minimal VRAM!)
    for short, *_ in UNIFIED_FACTORY_SLOTS:
        bc_tx = import_one_tex(TEX_SRC / f"T_A762EM_{short}_BC.png", tex_dest, f"T_A762EM_{short}_BC", "BC")
        r_tx = u.load_asset(f"{V2_GAME}/Textures/T_A762V2_{short}_R")
        n_tx = u.load_asset(f"{V2_GAME}/Textures/T_A762V2_{short}_N")
        m_tx = u.load_asset(f"{V2_GAME}/Textures/T_A762V2_{short}_Mask")
        if not all((bc_tx, r_tx, n_tx, m_tx)):
            raise RuntimeError(f"Missing V2 R/N/Mask texture for unified slot {short}")
        out[short] = {"BC": bc_tx, "R": r_tx, "N": n_tx, "Mask": m_tx}
    return out


def build_weapon_surface_mi(mname, mat_dest, parent, tex_quad, metallic, spec, edge_hl, edge_wear, cav_dark, ao_str, bead_sc, edge_col):
    pkg = f"{mat_dest}/{mname}"
    if E.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
        L.clear_all_material_instance_parameters(mi)
        mi.set_editor_property("parent", parent)
    else:
        mi = A.duplicate_asset(mname, mat_dest, parent)
        L.clear_all_material_instance_parameters(mi)
        mi.set_editor_property("parent", parent)

    bpo = mi.get_editor_property("base_property_overrides")
    bpo.set_editor_property("override_two_sided", True)
    bpo.set_editor_property("two_sided", False)
    mi.set_editor_property("base_property_overrides", bpo)

    grain_tex = u.load_asset("/Game/Weapons/A762/SurfaceStandard08/Refine06/Textures/T_A762_R06_Grain")
    is_metal = metallic >= 0.5
    scalars = {
        "SourceColorWeight": 1.0,
        "SourceRoughnessWeight": 1.0,
        "SourceRoughnessPivot": 0.5,
        "Roughness": 0.5,
        "Metallic": float(metallic),
        "Specular": float(spec),
        "MaskUVChannel": 0.0,
        "EdgeHighlight": float(edge_hl),
        "EdgeWear": float(edge_wear),
        "EdgeBreakup": 0.22,
        "EdgeMetallic": 1.0 if is_metal else 0.0,
        "EdgeRoughness": 0.24 if is_metal else 0.40,
        "CavityDarken": float(cav_dark),
        "CavityRoughness": 0.05,
        "AOStrength": float(ao_str),
        "GrainRoughness": 0.008,
        "MottleRoughness": 0.004,
        "MottleColor": 0.0,
        "ScratchAmount": 0.0,
        "HandlingPolish": 0.0,
        "Stipple": 0.0,
        "BeadScale": float(bead_sc),
    }
    for k, v in scalars.items():
        L.set_material_instance_scalar_parameter_value(mi, k, float(v))
    L.set_material_instance_vector_parameter_value(mi, "EdgeColor", edge_col)
    L.set_material_instance_texture_parameter_value(mi, "SourceBaseColor", tex_quad["BC"])
    L.set_material_instance_texture_parameter_value(mi, "SourceRoughness", tex_quad["R"])
    L.set_material_instance_texture_parameter_value(mi, "SurfaceNormal", tex_quad["N"])
    L.set_material_instance_texture_parameter_value(mi, "SurfaceMask", tex_quad["Mask"])
    if grain_tex:
        L.set_material_instance_texture_parameter_value(mi, "GrainTexture", grain_tex)

    L.update_material_instance(mi)
    E.set_metadata_tag(mi, "A762EMRev", REV_TAG)
    persist(mi)
    u.log(f"BUILT_EM_MI: {pkg} (Metallic={metallic:.2f})")
    return mi


def build_emissive_material(mat_dest, em_tex):
    mname = "M_A762EM_Emissive"
    pkg = f"{mat_dest}/{mname}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        factory = u.MaterialFactoryNew()
        mat = A.create_asset(mname, mat_dest, u.Material, factory)

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)

    # Sample EmissiveRGB & PulseMask
    n_rgb = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -900, -180)
    n_rgb.set_editor_property("parameter_name", "EmissiveRGB")
    n_rgb.set_editor_property("texture", em_tex["RGB"])
    n_rgb.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    n_mask = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -900, 120)
    n_mask.set_editor_property("parameter_name", "PulseMask")
    n_mask.set_editor_property("texture", em_tex["PulseMask"])
    n_mask.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)

    # Animated Lorentz flux wave: 1.0 + PulseMask.R * 0.36 * sin(Time * 4.8 + UV.x * 16.0)
    n_time = L.create_material_expression(mat, u.MaterialExpressionTime, -1200, 380)
    n_tspd = L.create_material_expression(mat, u.MaterialExpressionConstant, -1200, 480)
    n_tspd.set_editor_property("r", 4.8)
    n_tmul = L.create_material_expression(mat, u.MaterialExpressionMultiply, -1040, 400)
    L.connect_material_expressions(n_time, "", n_tmul, "A")
    L.connect_material_expressions(n_tspd, "", n_tmul, "B")

    n_uv = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1200, 600)
    n_u = L.create_material_expression(mat, u.MaterialExpressionComponentMask, -1060, 600)
    n_u.set_editor_property("r", True)
    n_u.set_editor_property("g", False)
    n_u.set_editor_property("b", False)
    n_u.set_editor_property("a", False)
    L.connect_material_expressions(n_uv, "", n_u, "")

    n_ufreq = L.create_material_expression(mat, u.MaterialExpressionConstant, -1060, 700)
    n_ufreq.set_editor_property("r", 14.0)
    n_umul = L.create_material_expression(mat, u.MaterialExpressionMultiply, -900, 620)
    L.connect_material_expressions(n_u, "", n_umul, "A")
    L.connect_material_expressions(n_ufreq, "", n_umul, "B")

    n_phase = L.create_material_expression(mat, u.MaterialExpressionAdd, -760, 460)
    L.connect_material_expressions(n_tmul, "", n_phase, "A")
    L.connect_material_expressions(n_umul, "", n_phase, "B")

    n_sin = L.create_material_expression(mat, u.MaterialExpressionSine, -640, 460)
    L.connect_material_expressions(n_phase, "", n_sin, "")

    n_amp = L.create_material_expression(mat, u.MaterialExpressionConstant, -640, 560)
    n_amp.set_editor_property("r", 0.36)
    n_smod = L.create_material_expression(mat, u.MaterialExpressionMultiply, -500, 460)
    L.connect_material_expressions(n_sin, "", n_smod, "A")
    L.connect_material_expressions(n_amp, "", n_smod, "B")

    n_pmul = L.create_material_expression(mat, u.MaterialExpressionMultiply, -400, 260)
    L.connect_material_expressions(n_smod, "", n_pmul, "A")
    L.connect_material_expressions(n_mask, "R", n_pmul, "B")

    n_one = L.create_material_expression(mat, u.MaterialExpressionConstant, -400, 380)
    n_one.set_editor_property("r", 1.0)
    n_pulse = L.create_material_expression(mat, u.MaterialExpressionAdd, -280, 260)
    L.connect_material_expressions(n_one, "", n_pulse, "A")
    L.connect_material_expressions(n_pmul, "", n_pulse, "B")

    # EyeAdaptationInverse clamped [0.38..2.25] so glow stays readable day & night!
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -620, -20)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -460, -20)
    n_eclamp.set_editor_property("min_default", 0.38)
    n_eclamp.set_editor_property("max_default", 2.25)
    L.connect_material_expressions(n_eye, "", n_eclamp, "")

    n_gain = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -620, 80)
    n_gain.set_editor_property("parameter_name", "EmissiveGain")
    n_gain.set_editor_property("default_value", 3.6)

    n_eg = L.create_material_expression(mat, u.MaterialExpressionMultiply, -320, 40)
    L.connect_material_expressions(n_eclamp, "", n_eg, "A")
    L.connect_material_expressions(n_gain, "", n_eg, "B")

    n_ep = L.create_material_expression(mat, u.MaterialExpressionMultiply, -180, 120)
    L.connect_material_expressions(n_eg, "", n_ep, "A")
    L.connect_material_expressions(n_pulse, "", n_ep, "B")

    n_emit = L.create_material_expression(mat, u.MaterialExpressionMultiply, -60, 20)
    L.connect_material_expressions(n_rgb, "RGB", n_emit, "A")
    L.connect_material_expressions(n_ep, "", n_emit, "B")

    # Dark glossy quartz backing for BaseColor + crisp specular
    n_bc_scale = L.create_material_expression(mat, u.MaterialExpressionConstant, -500, -260)
    n_bc_scale.set_editor_property("r", 0.08)
    n_bc = L.create_material_expression(mat, u.MaterialExpressionMultiply, -320, -240)
    L.connect_material_expressions(n_rgb, "RGB", n_bc, "A")
    L.connect_material_expressions(n_bc_scale, "", n_bc, "B")

    n_rough = L.create_material_expression(mat, u.MaterialExpressionConstant, -260, -140)
    n_rough.set_editor_property("r", 0.18)
    n_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -260, -80)
    n_met.set_editor_property("r", 0.05)
    n_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -260, -20)
    n_spec.set_editor_property("r", 0.60)

    L.connect_material_property(n_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(n_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(n_rough, "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(n_emit, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "A762EMRev", REV_TAG)
    persist(mat)
    u.log(f"BUILT_EM_EMISSIVE: {pkg} (TwoSided=False, EyeAdaptationInverse=[0.38..2.25])")
    return mat


def append_bin_to_dm(dm, bin_path: Path, slot_idx: int, bone_weights_map):
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt, n_uv = head["vertices"], head["triangles"], head["uv_sets"]

        def rd(code, cnt):
            arr = array.array(code)
            arr.fromfile(f, cnt)
            return arr

        pos = rd("f", nv * 3)
        tri = rd("i", nt * 3)
        nrm = rd("f", nt * 9)
        uvs = [rd("f", nt * 6) for _ in range(n_uv)]

    verts_in = LU.convert_array_to_vector_list([u.Vector(pos[3 * i], pos[3 * i + 1], pos[3 * i + 2]) for i in range(nv)])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)

    bname = head.get("bone")
    if bname and bone_weights_map is not None:
        bw_list = bone_weights_map[bname]
        for vid in v_ids:
            BW.set_vertex_bone_weights(dm, vid, bw_list)

    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[tri[3 * i]], v_ids[tri[3 * i + 1]], v_ids[tri[3 * i + 2]]) for i in range(nt)
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    if len(t_ids) != nt or any(t < 0 for t in t_ids):
        raise RuntimeError(f"Append triangles failed on {bin_path.name}: got {len(t_ids)} vs {nt}")

    for i, tid in enumerate(t_ids):
        MATS.set_triangle_material_id(dm, tid, int(slot_idx), True)
        b9 = i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6], ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)
    return nt


def build_sk_a762_em_rail(mats, manifest):
    if E.does_asset_exist(DST_SK):
        sk = u.load_asset(DST_SK)
        if not sk:
            raise RuntimeError(f"Failed to load existing {DST_SK}")
    else:
        src = u.load_asset(SRC_SK)
        if not src:
            raise RuntimeError(f"Missing source skeletal mesh: {SRC_SK}")
        sk = A.duplicate_asset("SK_A762_EMRail_Manny", EM_GAME, src)
        if not sk:
            raise RuntimeError(f"Failed to duplicate {SRC_SK} -> {DST_SK}")

    dm = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_skeletal_mesh(
            sk, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        "Read duplicated SK_A762_EMRail_Manny LOD0",
    )

    orig_slots = [str(m.material_slot_name) for m in sk.materials]
    orig_mats = [m.material_interface for m in sk.materials]
    arm_old_indices, arm_mats, arm_names = [], [], []
    for idx, sn in enumerate(orig_slots):
        if sn in ("MI_Manny_01", "MI_Manny_02"):
            arm_old_indices.append(idx)
            arm_mats.append(orig_mats[idx])
            arm_names.append(sn)
    if len(arm_old_indices) != 2:
        raise RuntimeError(f"Expected 2 Manny arm slots, got {arm_old_indices} in {orig_slots}")

    bi_ret = BW.get_all_bones_info(dm)
    bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
    bone_name_to_idx = {str(b.name): int(b.index) for b in bones_arr}
    bone_weights_map = {}
    for bn in ("WPN_root", "WPN_bolt", "WPN_SOCKET_Magazine", "WPN_Trigger"):
        bw = u.GeometryScriptBoneWeight()
        bw.bone_index = bone_name_to_idx[bn]
        bw.weight = 1.0
        bone_weights_map[bn] = [bw]

    # Delete old gun tris, keep Manny arms byte-identical at exact slots [7, 8]!
    all_tids = ids(Q.get_all_triangle_i_ds, dm)
    to_delete = []
    arm_remap = {arm_old_indices[0]: 7, arm_old_indices[1]: 8}
    arm_tri_count = 0
    for tid in all_tids:
        ret = MATS.get_triangle_material_id(dm, tid)
        mid = int(ret[0]) if isinstance(ret, tuple) else int(ret)
        if mid in arm_remap:
            MATS.set_triangle_material_id(dm, tid, arm_remap[mid], True)
            arm_tri_count += 1
        else:
            to_delete.append(tid)

    ED.delete_triangles_from_mesh(dm, LU.convert_array_to_index_list(to_delete), True)
    u.log(f"EM_KEPT_ARM_TRIS: {arm_tri_count} (deleted {len(to_delete)} old gun tris)")

    # Exact 11-slot order (0..8 match SK_A762_Manny index-for-index!)
    new_slot_names = [
        "M_A762_Body",
        "M_A762_Handguard",
        "M_A762_FactoryRearGrip",
        "M_A762_FactoryStock_Metal",
        "M_A762_FactoryStock_Rubber",
        "M_A762_Magazine",
        "M_A762_Flash_Hider",
        arm_names[0],
        arm_names[1],
        "M_A762_EMRail_Emissive",
        "M_A762_EMRail_Copper",
    ]
    new_materials = [
        mats["M_A762_Body"],
        mats["M_A762_Handguard"],
        mats["M_A762_FactoryRearGrip"],
        mats["M_A762_FactoryStock_Metal"],
        mats["M_A762_FactoryStock_Rubber"],
        mats["M_A762_Magazine"],
        mats["M_A762_Flash_Hider"],
        arm_mats[0],
        arm_mats[1],
        mats["M_A762_EMRail_Emissive"],
        mats["M_A762_EMRail_Copper"],
    ]
    if any(m is None for m in new_materials):
        raise RuntimeError(f"Missing material in slot table: {new_materials}")

    added_gun_tris = 0
    for part in manifest["em_parts"]:
        sidx = new_slot_names.index(part["slot"])
        nt = append_bin_to_dm(dm, EXP_DIR / part["file"], sidx, bone_weights_map)
        added_gun_tris += nt
        u.log(f"APPENDED_EM_PART: {part['name']} -> slot[{sidx}] {part['slot']} ({nt} tris)")

    for part in manifest["reused_v2_parts"]:
        sidx = new_slot_names.index(part["slot"])
        nt = append_bin_to_dm(dm, Path(part["abs_file"]), sidx, bone_weights_map)
        added_gun_tris += nt
        u.log(f"APPENDED_V2_REUSE: {part['name']} -> slot[{sidx}] {part['slot']} ({nt} tris)")

    old_lods = int(S.get_lod_count(sk))
    if old_lods > 1:
        S.remove_lods(sk, list(range(old_lods - 1, 0, -1)))

    b0 = S.get_lod_build_settings(sk, 0)
    b0.set_editor_property("use_full_precision_u_vs", True)
    b0.set_editor_property("recompute_normals", False)
    b0.set_editor_property("recompute_tangents", True)
    S.set_lod_build_settings(sk, 0, b0)

    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=new_materials,
        new_material_slot_names=new_slot_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
        use_original_vertex_order=True,
    )
    check_ok(
        AU.copy_mesh_to_skeletal_mesh(dm, sk, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
        "Write SK_A762_EMRail_Manny LOD0",
    )

    sk.set_editor_property("lod_settings", None)
    if not S.regenerate_lod(sk, 4, True, False):
        raise RuntimeError("regenerate_lod(4) failed on SK_A762_EMRail_Manny")

    lod_screens = [1.0, 0.42, 0.18, 0.07]
    for li, ssz in enumerate(lod_screens):
        try:
            linfo = S.get_lod_info(sk, li)
            if linfo:
                ss = linfo.get_editor_property("screen_size")
                ss.set_editor_property("default", float(ssz))
                linfo.set_editor_property("screen_size", ss)
                S.set_lod_info(sk, li, linfo)
        except Exception as e:
            u.log_warning(f"LOD{li} screen_size note: {e}")

    E.set_metadata_tag(sk, "A762EMRev", REV_TAG)
    persist(sk)

    final_lods = int(S.get_lod_count(sk))
    u.log(f"SAVED_SK_A762_EMRAIL: gun_tris={added_gun_tris} arm_tris={arm_tri_count} total={added_gun_tris + arm_tri_count} slots={len(new_slot_names)} lods={final_lods}")
    return {
        "asset": DST_SK,
        "gun_tris": added_gun_tris,
        "arm_tris": arm_tri_count,
        "total_tris": added_gun_tris + arm_tri_count,
        "slots": new_slot_names,
        "lods": final_lods,
    }


def sync_modular_outfits():
    mo_path = ROOT / "Content/ColdSteelData/modular_outfits.json"
    data = json.loads(mo_path.read_text(encoding="utf-8-sig"))
    base_key = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny.SK_A762_Manny"
    em_key = f"{DST_SK}.SK_A762_EMRail_Manny"
    base_prof = dict(data["profiles"][base_key])
    base_prof["hide_source_materials"] = [7, 8]
    data["profiles"][em_key] = base_prof
    for variant in data.get("body_variants", {}).values():
        vprofs = variant.get("profiles", {})
        if base_key in vprofs:
            vbase = dict(vprofs[base_key])
            vbase["hide_source_materials"] = [7, 8]
            vprofs[base_key]["hide_source_materials"] = [7, 8]
            vprofs[em_key] = vbase
    mo_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED_MODULAR_OUTFITS: added {em_key} hide_source_materials=[7, 8]")
    return em_key


def main():
    manifest = json.loads((EXP_DIR / "manifest.json").read_text(encoding="utf-8"))
    tex_map = import_all_textures()
    mat_dest = f"{EM_GAME}/Materials"
    p_metal = u.load_asset(PRESET_METAL)
    p_poly = u.load_asset(PRESET_POLY)
    if not p_metal or not p_poly:
        raise RuntimeError("Missing M_WeaponSurface preset parents")

    mats = {
        "M_A762_Body": build_weapon_surface_mi(
            "MI_A762EM_Body", mat_dest, p_metal, tex_map["Body"],
            metallic=0.76, spec=0.50, edge_hl=0.042, edge_wear=0.025, cav_dark=0.11, ao_str=0.58,
            bead_sc=46.0, edge_col=u.LinearColor(0.115, 0.135, 0.165, 1.0),
        ),
        "M_A762_Handguard": build_weapon_surface_mi(
            "MI_A762EM_Handguard", mat_dest, p_poly, tex_map["Handguard"],
            metallic=0.06, spec=0.48, edge_hl=0.048, edge_wear=0.0, cav_dark=0.10, ao_str=0.58,
            bead_sc=28.0, edge_col=u.LinearColor(0.095, 0.115, 0.145, 1.0),
        ),
        "M_A762_EMRail_Copper": build_weapon_surface_mi(
            "MI_A762EM_Copper", mat_dest, p_metal, tex_map["Handguard"],
            metallic=0.94, spec=0.58, edge_hl=0.090, edge_wear=0.035, cav_dark=0.12, ao_str=0.60,
            bead_sc=32.0, edge_col=u.LinearColor(0.58, 0.32, 0.14, 1.0),
        ),
        "M_A762_EMRail_Emissive": build_emissive_material(mat_dest, tex_map["Emissive"]),
    }
    for short, slot_name, is_metal, met, spec, e_hl, e_w, c_d, ao_s, b_sc, e_rgb in UNIFIED_FACTORY_SLOTS:
        mats[slot_name] = build_weapon_surface_mi(
            f"MI_A762EM_{short}", mat_dest, p_metal if is_metal else p_poly, tex_map[short],
            metallic=met, spec=spec, edge_hl=e_hl, edge_wear=e_w, cav_dark=c_d, ao_str=ao_s,
            bead_sc=b_sc, edge_col=u.LinearColor(e_rgb[0], e_rgb[1], e_rgb[2], 1.0),
        )

    sk_res = build_sk_a762_em_rail(mats, manifest)
    mo_key = sync_modular_outfits()
    receipt = {
        "rev": REV_TAG,
        "sk_a762_em_rail": sk_res,
        "modular_outfits_key": mo_key,
    }
    (PROD / "stage3_ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("A762_EM_RAIL_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
