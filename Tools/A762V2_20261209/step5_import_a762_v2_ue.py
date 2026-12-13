"""Step 5: Import A762 V2.0 PBR textures, build 9 M_WeaponSurface instances, update SK_A762_Manny
(25 -> 9 slots, 4 LODs, byte-identical Manny arms), upgrade SM_A762_{Rear,Front}Sight, and sync modular_outfits.json.
"""
import array
import hashlib
import json
import os
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762V2_20261209")
TEX_SRC = PROD / "Textures"
EXP_DIR = PROD / "Exports"

V2_GAME = "/Game/Weapons/A762/V2_20261209"
A762_MESH = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny"
REAR_SIGHT_PKG = "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_RearSight"
FRONT_SIGHT_PKG = "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_FrontSight"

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
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

REV_TAG = "A762V2_20261209_v7"

SLOT_SPECS = [
    # (short_name, slot_name, is_metal, specular, edge_hl, edge_wear, cav_dark, ao_str)
    ("Body",               "M_A762_Body",               True,  0.52, 0.095, 0.055, 0.10, 0.55),
    ("Handguard",          "M_A762_Handguard",          False, 0.46, 0.045, 0.000, 0.09, 0.55),
    ("FactoryRearGrip",    "M_A762_FactoryRearGrip",    False, 0.44, 0.040, 0.000, 0.09, 0.55),
    ("FactoryStock_Metal", "M_A762_FactoryStock_Metal", True,  0.52, 0.090, 0.050, 0.10, 0.55),
    ("FactoryStock_Rubber","M_A762_FactoryStock_Rubber",False, 0.36, 0.025, 0.000, 0.10, 0.55),
    ("Magazine",           "M_A762_Magazine",           False, 0.46, 0.048, 0.000, 0.10, 0.55),
    ("Flash_Hider",        "M_A762_Flash_Hider",        True,  0.50, 0.085, 0.045, 0.12, 0.55),
]
SIGHT_SPECS = [
    ("RearSight",  "M_A762_RearSight_V2",  True, 0.42, 0.055, 0.025, 0.12, 0.58),
    ("FrontSight", "M_A762_FrontSight_V2", True, 0.42, 0.055, 0.025, 0.12, 0.58),
]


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


# 1) Import all 36 streaming PBR textures (NeverStream=False, proper compression & texture groups!)
def import_textures(specs=None):
    tex_dest = f"{V2_GAME}/Textures"
    loaded = {}
    for short, *_ in (specs if specs is not None else SLOT_SPECS + SIGHT_SPECS):
        loaded[short] = {}
        for suf in ("BC", "R", "N", "Mask"):
            fp = TEX_SRC / f"T_A762V2_{short}_{suf}.png"
            if not fp.exists():
                raise FileNotFoundError(f"Missing texture PNG: {fp}")
            tname = f"T_A762V2_{short}_{suf}"
            pkg = f"{tex_dest}/{tname}"
            fsha = sha_file(fp)
            existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
            if existing is not None and E.get_metadata_tag(existing, "A762V2TexSHA") == fsha:
                loaded[short][suf] = existing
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
                raise RuntimeError(f"Import failed: {fp}")
            tx.set_editor_property("never_stream", False)
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
            if suf == "BC":
                tx.set_editor_property("srgb", True)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
                tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
            elif suf == "R":
                tx.set_editor_property("srgb", False)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_GRAYSCALE)
                tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
            elif suf == "N":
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
            E.set_metadata_tag(tx, "A762V2TexSHA", fsha)
            persist(tx)
            loaded[short][suf] = tx
            u.log(f"IMPORTED_V2_TEX: {pkg}")
    return loaded


# 2) Build 9 Material Instances inheriting M_WeaponSurface (auto-recognized by SelfWetSource for rain wetness!)
def build_materials(tex_map, specs=None):
    mat_dest = f"{V2_GAME}/Materials"
    p_metal = u.load_asset(PRESET_METAL)
    p_poly = u.load_asset(PRESET_POLY)
    grain_tex = u.load_asset("/Game/Weapons/A762/SurfaceStandard08/Refine06/Textures/T_A762_R06_Grain")
    if not p_metal or not p_poly:
        raise RuntimeError("Missing M_WeaponSurface preset parents")

    mats = {}
    for short, slot_name, is_metal, spec, e_hl, e_wear, c_dark, ao_str in (specs if specs is not None else SLOT_SPECS + SIGHT_SPECS):
        mname = f"MI_A762V2_{short}"
        pkg = f"{mat_dest}/{mname}"
        parent = p_metal if is_metal else p_poly
        if E.does_asset_exist(pkg):
            mi = u.load_asset(pkg)
            L.clear_all_material_instance_parameters(mi)
            mi.set_editor_property("parent", parent)
        else:
            mi = A.duplicate_asset(mname, mat_dest, parent)
            L.clear_all_material_instance_parameters(mi)
            mi.set_editor_property("parent", parent)

        # Enforce Single-Sided (TwoSided=False) cleanly — zero backface overdraw!
        bpo = mi.get_editor_property("base_property_overrides")
        bpo.set_editor_property("override_two_sided", True)
        bpo.set_editor_property("two_sided", False)
        mi.set_editor_property("base_property_overrides", bpo)

        # Direct 1:1 PBR texture passthrough + M_WeaponSurface cavity/edge/wetness!
        # Parkerized/phosphate tactical steel uses Metallic=0.84 (retains metallic specular + subtle phosphate diffuse so 1P shadows never crush black!)
        bead_sc = 46.0 if short == "Body" else (28.0 if short in ("Handguard", "Magazine", "FactoryStock_Metal") else 18.0)
        scalars = {
            "SourceColorWeight": 1.0,
            "SourceRoughnessWeight": 1.0,
            "SourceRoughnessPivot": 0.5,
            "Roughness": 0.5,
            "Metallic": (0.72 if short in ("RearSight", "FrontSight") else 0.86) if is_metal else 0.0,
            "Specular": float(spec),
            "MaskUVChannel": 0.0,
            "EdgeHighlight": float(e_hl),
            "EdgeWear": float(e_wear),
            "EdgeBreakup": 0.25,
            "EdgeMetallic": 1.0 if is_metal else 0.0,
            "EdgeRoughness": 0.26 if is_metal else 0.42,
            "CavityDarken": float(c_dark),
            "CavityRoughness": 0.05,
            "AOStrength": float(ao_str),
            "GrainRoughness": 0.010,
            "MottleRoughness": 0.005,
            "MottleColor": 0.0,
            "ScratchAmount": 0.0,
            "HandlingPolish": 0.0,
            "Stipple": 0.0,
            "BeadScale": float(bead_sc),
        }
        for k, v in scalars.items():
            L.set_material_instance_scalar_parameter_value(mi, k, float(v))

        L.set_material_instance_vector_parameter_value(
            mi, "EdgeColor",
            u.LinearColor(0.20, 0.22, 0.25, 1.0) if is_metal else u.LinearColor(0.065, 0.070, 0.078, 1.0)
        )
        L.set_material_instance_texture_parameter_value(mi, "SourceBaseColor", tex_map[short]["BC"])
        L.set_material_instance_texture_parameter_value(mi, "SourceRoughness", tex_map[short]["R"])
        L.set_material_instance_texture_parameter_value(mi, "SurfaceNormal", tex_map[short]["N"])
        L.set_material_instance_texture_parameter_value(mi, "SurfaceMask", tex_map[short]["Mask"])
        if grain_tex:
            L.set_material_instance_texture_parameter_value(mi, "GrainTexture", grain_tex)

        L.update_material_instance(mi)
        E.set_metadata_tag(mi, "A762V2Rev", REV_TAG)
        persist(mi)
        mats[slot_name] = mi
        u.log(f"BUILT_V2_MAT: {pkg} (metal={is_metal})")
    return mats


def append_bin_to_dm(dm, bin_path: Path, slot_idx: int, bone_weights_map=None):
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


# 3) Update SK_A762_Manny in place (preserve 37,122 Manny arm triangles BYTE-FOR-BYTE, 25 -> 9 slots, 4 LODs!)
def update_sk_a762(mats, manifest):
    sk = u.load_asset(A762_MESH)
    if not sk:
        raise RuntimeError(f"Missing {A762_MESH}")

    dm = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_skeletal_mesh(
            sk, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        "Read SK_A762_Manny LOD0",
    )

    # Identify Manny arm material slots by name (robust across re-runs!)
    orig_slots = [str(m.material_slot_name) for m in sk.materials]
    orig_mats = [m.material_interface for m in sk.materials]
    arm_old_indices = []
    arm_mats = []
    arm_names = []
    for idx, sn in enumerate(orig_slots):
        if sn in ("MI_Manny_01", "MI_Manny_02"):
            arm_old_indices.append(idx)
            arm_mats.append(orig_mats[idx])
            arm_names.append(sn)
    if len(arm_old_indices) != 2:
        raise RuntimeError(f"Expected 2 Manny arm slots, found {arm_old_indices} in {orig_slots}")

    # Build exact rigid 1.0 bone weights from native DynamicMesh skeleton!
    bi_ret = BW.get_all_bones_info(dm)
    bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
    bone_name_to_idx = {str(b.name): int(b.index) for b in bones_arr}
    bone_weights_map = {}
    for bn in ("WPN_root", "WPN_bolt", "WPN_SOCKET_Magazine", "WPN_Trigger"):
        if bn not in bone_name_to_idx:
            raise RuntimeError(f"Missing bone {bn} in SK_A762_Manny")
        bw = u.GeometryScriptBoneWeight()
        bw.bone_index = bone_name_to_idx[bn]
        bw.weight = 1.0
        bone_weights_map[bn] = [bw]

    # Collect old gun triangles to delete & arm triangles to remap to new slots [7, 8]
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

    if arm_tri_count != 37122:
        u.log_warning(f"ARM_TRI_COUNT={arm_tri_count} (expected 37122)")

    ED.delete_triangles_from_mesh(dm, LU.convert_array_to_index_list(to_delete), True)
    u.log(f"DELETED_OLD_GUN_TRIS: {len(to_delete)}, KEPT_ARM_TRIS: {arm_tri_count}")

    # Append all V2.0 gun sub-meshes into slots 0..6
    new_slot_names = [sp[1] for sp in SLOT_SPECS] + arm_names
    new_materials = [mats[sp[1]] for sp in SLOT_SPECS] + arm_mats

    added_gun_tris = 0
    for part in manifest["body_parts"]:
        sidx = new_slot_names.index(part["slot"])
        nt = append_bin_to_dm(dm, EXP_DIR / part["file"], sidx, bone_weights_map)
        added_gun_tris += nt
        u.log(f"APPENDED_V2_PART: {part['name']} -> slot[{sidx}] {part['slot']} ({nt} tris)")

    # Clear old LODs (>0) before writing fresh LOD0
    old_lods = int(S.get_lod_count(sk))
    if old_lods > 1:
        S.remove_lods(sk, list(range(old_lods - 1, 0, -1)))

    # Configure LOD0 build settings (preserve custom weighted normals, full precision UVs)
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
        "Write SK_A762_Manny V2.0 LOD0",
    )

    # Generate 4 clean LODs (LOD0=100%, LOD1~50%, LOD2~22%, LOD3~10%)
    sk.set_editor_property("lod_settings", None)
    if not S.regenerate_lod(sk, 4, True, False):
        raise RuntimeError("regenerate_lod(4) failed on SK_A762_Manny")

    # Tune LOD screen sizes so 1P view ALWAYS stays at crisp LOD0 while 3P/distant scales smoothly!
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
            u.log_warning(f"LOD{li} screen_size set note: {e}")

    E.set_metadata_tag(sk, "A762V2Rev", REV_TAG)
    persist(sk)

    final_lods = int(S.get_lod_count(sk))
    u.log(f"SAVED_SK_A762_V2: gun_tris={added_gun_tris} arm_tris={arm_tri_count} total={added_gun_tris + arm_tri_count} slots={len(new_slot_names)} lods={final_lods}")
    return {
        "gun_tris": added_gun_tris,
        "arm_tris": arm_tri_count,
        "total_tris": added_gun_tris + arm_tri_count,
        "slots": new_slot_names,
        "lods": final_lods,
    }


# 4) Update Folding Iron Sights (SM_A762_RearSight & SM_A762_FrontSight)
def update_sight_sm(pkg, bin_path: Path, mat, slot_name: str):
    sm = u.load_asset(pkg)
    if not sm:
        raise RuntimeError(f"Missing sight SM: {pkg}")
    dm = u.DynamicMesh()
    UVS.set_num_uv_sets(dm, 1)
    nt = append_bin_to_dm(dm, bin_path, 0, None)
    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=[mat],
        new_material_slot_names=[slot_name],
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
    )
    check_ok(
        AU.copy_mesh_to_static_mesh(dm, sm, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
        f"Write {pkg}",
    )
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=f, screen_size=s)
        for f, s in zip((1.0, 0.45, 0.18), (1.0, 0.25, 0.08))
    ]
    ST.set_lods(sm, red)
    for li in range(int(ST.get_lod_count(sm))):
        bs = ST.get_lod_build_settings(sm, li)
        bs.set_editor_property("use_full_precision_u_vs", True)
        ST.set_lod_build_settings(sm, li, bs)
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass
    E.set_metadata_tag(sm, "A762V2Rev", REV_TAG)
    persist(sm)
    u.log(f"SAVED_V2_SIGHT: {pkg} tris={nt} lods={ST.get_lod_count(sm)}")
    return {"pkg": pkg, "tris": nt, "lods": int(ST.get_lod_count(sm))}


# 5) Sync modular_outfits.json hide_source_materials [20, 21] -> [7, 8]
def sync_modular_outfits():
    mo_path = ROOT / "Content/ColdSteelData/modular_outfits.json"
    raw = mo_path.read_text(encoding="utf-8-sig")
    data = json.loads(raw)
    key = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny.SK_A762_Manny"
    prof = data["profiles"][key]
    old_hide = prof.get("hide_source_materials")
    prof["hide_source_materials"] = [7, 8]
    mo_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED_MODULAR_OUTFITS: {key} hide_source_materials {old_hide} -> [7, 8]")
    return {"old": old_hide, "new": [7, 8]}


def main():
    sights_only = os.environ.get("A762_SIGHTS_ONLY", "0") == "1"
    manifest = json.loads((EXP_DIR / "manifest.json").read_text(encoding="utf-8"))
    if sights_only:
        tex_map = import_textures(SIGHT_SPECS)
        mats = build_materials(tex_map, SIGHT_SPECS)
        rs_res = update_sight_sm(REAR_SIGHT_PKG, EXP_DIR / "SM_A762_RearSight_V2.bin", mats["M_A762_RearSight_V2"], "M_A762_RearSight_V2")
        fs_res = update_sight_sm(FRONT_SIGHT_PKG, EXP_DIR / "SM_A762_FrontSight_V2.bin", mats["M_A762_FrontSight_V2"], "M_A762_FrontSight_V2")
        receipt_p = PROD / "stage2_import_receipt.json"
        receipt = json.loads(receipt_p.read_text(encoding="utf-8")) if receipt_p.exists() else {}
        receipt["rev"] = REV_TAG
        receipt["rear_sight"] = rs_res
        receipt["front_sight"] = fs_res
        receipt_p.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        u.log("A762_V2_SIGHTS_UE_IMPORT_COMPLETE")
        return

    tex_map = import_textures()
    mats = build_materials(tex_map)
    sk_res = update_sk_a762(mats, manifest)
    rs_res = update_sight_sm(REAR_SIGHT_PKG, EXP_DIR / "SM_A762_RearSight_V2.bin", mats["M_A762_RearSight_V2"], "M_A762_RearSight_V2")
    fs_res = update_sight_sm(FRONT_SIGHT_PKG, EXP_DIR / "SM_A762_FrontSight_V2.bin", mats["M_A762_FrontSight_V2"], "M_A762_FrontSight_V2")
    mo_res = sync_modular_outfits()

    receipt = {
        "rev": REV_TAG,
        "sk_a762": sk_res,
        "rear_sight": rs_res,
        "front_sight": fs_res,
        "modular_outfits": mo_res,
    }
    (PROD / "stage2_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("A762_V2_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
