"""Step 4: Import A762 V2.0 Magazine PBR textures & M_WeaponSurface materials, update SM_A762_ext_mag,
SM_A762_drum, SM_GA_a762_magazine (plus legacy sync copies Continuous07 / DrumJoint20260926) with 3-4 LODs & Non-Nanite.
"""
import array
import hashlib
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762MagsV2_20261209")
TEX_SRC = PROD / "Textures"
EXP_DIR = PROD / "Exports"
V2_GAME = "/Game/Weapons/A762/V2_20261209"
REV_TAG = "A762MagsV2_20261209_v3"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
AU = u.GeometryScript_AssetUtils
LU = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
UVS = u.GeometryScript_UVs
NRM = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

GROUP_SPECS = [
    # (group, is_metal, specular, edge_hl, edge_wear, cav_dark, ao_str, bead_scale)
    ("ExtMag_Polymer", False, 0.46, 0.048, 0.000, 0.10, 0.55, 28.0),
    ("ExtMag_Metal",   True,  0.54, 0.085, 0.045, 0.08, 0.55, 22.0),
    ("Drum_Steel",     True,  0.52, 0.095, 0.055, 0.10, 0.55, 34.0),
    ("Drum_Polymer",   False, 0.42, 0.035, 0.000, 0.10, 0.55, 24.0),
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


def import_textures():
    tex_dest = f"{V2_GAME}/Textures"
    loaded = {}
    for gname, *_ in GROUP_SPECS:
        loaded[gname] = {}
        for suf in ("BC", "R", "N", "Mask"):
            fp = TEX_SRC / f"T_A762V2_{gname}_{suf}.png"
            tname = f"T_A762V2_{gname}_{suf}"
            pkg = f"{tex_dest}/{tname}"
            fsha = sha_file(fp)
            existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
            if existing is not None and E.get_metadata_tag(existing, "A762MagTexSHA") == fsha:
                loaded[gname][suf] = existing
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
            else:
                tx.set_editor_property("srgb", False)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
                tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
            E.set_metadata_tag(tx, "A762MagTexSHA", fsha)
            persist(tx)
            loaded[gname][suf] = tx
            u.log(f"IMPORTED_MAG_TEX: {pkg}")
    return loaded


def build_materials(tex_map):
    mat_dest = f"{V2_GAME}/Materials"
    p_metal = u.load_asset("/Game/Weapons/WeaponSurface/Presets/MI_WS_CleanSatinSteel")
    p_poly = u.load_asset("/Game/Weapons/WeaponSurface/Presets/MI_WS_CleanPolymer")
    grain_tex = u.load_asset("/Game/Weapons/A762/SurfaceStandard08/Refine06/Textures/T_A762_R06_Grain")
    mats = {}
    for gname, is_metal, spec, e_hl, e_wear, c_dark, ao_str, bead_sc in GROUP_SPECS:
        mname = f"MI_A762V2_{gname}"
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

        bpo = mi.get_editor_property("base_property_overrides")
        bpo.set_editor_property("override_two_sided", True)
        bpo.set_editor_property("two_sided", False)
        mi.set_editor_property("base_property_overrides", bpo)

        # Match A762 V2.0 rifle satin parkerized charcoal gunmetal (0.92 on ExtMag_Metal for gleaming brass!)
        met_val = (0.92 if gname == "ExtMag_Metal" else 0.82) if is_metal else 0.0
        scalars = {
            "SourceColorWeight": 1.0,
            "SourceRoughnessWeight": 1.0,
            "SourceRoughnessPivot": 0.5,
            "Roughness": 0.5,
            "Metallic": met_val,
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
        L.set_material_instance_texture_parameter_value(mi, "SourceBaseColor", tex_map[gname]["BC"])
        L.set_material_instance_texture_parameter_value(mi, "SourceRoughness", tex_map[gname]["R"])
        L.set_material_instance_texture_parameter_value(mi, "SurfaceNormal", tex_map[gname]["N"])
        L.set_material_instance_texture_parameter_value(mi, "SurfaceMask", tex_map[gname]["Mask"])
        if grain_tex:
            L.set_material_instance_texture_parameter_value(mi, "GrainTexture", grain_tex)

        L.update_material_instance(mi)
        E.set_metadata_tag(mi, "A762MagsV2Rev", REV_TAG)
        persist(mi)
        mats[gname] = mi
        u.log(f"BUILT_MAG_MAT: {pkg}")
    return mats


def append_bin_to_dm(dm, bin_path: Path, slot_idx: int):
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt = head["vertices"], head["triangles"]

        def rd(code, cnt):
            arr = array.array(code)
            arr.fromfile(f, cnt)
            return arr

        pos = rd("f", nv * 3)
        tri = rd("i", nt * 3)
        nrm = rd("f", nt * 9)
        uv0 = rd("f", nt * 6)

    v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list([u.Vector(pos[3*i], pos[3*i+1], pos[3*i+2]) for i in range(nv)]), True)
    t_ids = ids(ED.add_triangles_to_mesh, dm, LU.convert_array_to_triangle_list([u.IntVector(v_ids[tri[3*i]], v_ids[tri[3*i+1]], v_ids[tri[3*i+2]]) for i in range(nt)]), 0, True)
    for i, tid in enumerate(t_ids):
        MATS.set_triangle_material_id(dm, tid, int(slot_idx), True)
        b9 = i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9+1], nrm[b9+2])
        gn.vector1 = u.Vector(nrm[b9+3], nrm[b9+4], nrm[b9+5])
        gn.vector2 = u.Vector(nrm[b9+6], nrm[b9+7], nrm[b9+8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = i * 6
        guv = u.GeometryScriptUVTriangle()
        guv.uv0 = u.Vector2D(uv0[b6], uv0[b6+1])
        guv.uv1 = u.Vector2D(uv0[b6+2], uv0[b6+3])
        guv.uv2 = u.Vector2D(uv0[b6+4], uv0[b6+5])
        UVS.set_mesh_triangle_u_vs(dm, 0, tid, guv, True)
    return nt


def update_static_mesh(pkg: str, entries, mat_lookup, lod_fracs=(1.0, 0.50, 0.24, 0.11), lod_screens=(1.0, 0.35, 0.14, 0.05)):
    sm = u.load_asset(pkg)
    if not sm:
        u.log_warning(f"SKIP_MISSING_SM: {pkg}")
        return None
    dm = u.DynamicMesh()
    UVS.set_num_uv_sets(dm, 1)
    new_mats = []
    new_slots = []
    total_tris = 0
    for idx, ent in enumerate(entries):
        nt = append_bin_to_dm(dm, EXP_DIR / ent["file"], idx)
        total_tris += nt
        new_slots.append(ent["slot"])
        new_mats.append(mat_lookup[ent.get("group", ent["slot"])])

    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=new_mats,
        new_material_slot_names=new_slots,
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
        for f, s in zip(lod_fracs, lod_screens)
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
    E.set_metadata_tag(sm, "A762MagsV2Rev", REV_TAG)
    persist(sm)
    bb = sm.get_bounding_box()
    res = {
        "pkg": pkg,
        "tris": int(sm.get_num_triangles(0)),
        "lods": int(ST.get_lod_count(sm)),
        "slots": new_slots,
        "bbox_min": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
        "bbox_max": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
    }
    u.log(f"UPDATED_MAG_SM: {pkg} tris={res['tris']} lods={res['lods']} slots={len(new_slots)} bb={res['bbox_min']}..{res['bbox_max']}")
    return res


def main():
    manifest = json.loads((EXP_DIR / "manifest.json").read_text(encoding="utf-8"))
    tex_map = import_textures()
    mats = build_materials(tex_map)
    mats["M_A762_Magazine"] = u.load_asset(f"{V2_GAME}/Materials/MI_A762V2_Magazine")

    receipt = {"rev": REV_TAG, "meshes": []}
    for pkg in [
        "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_ext_mag",
        "/Game/Weapons/A762/ExtendedMagazine20261001/SM_A762_ext_mag_Continuous07",
    ]:
        r = update_static_mesh(pkg, manifest["ExtMag"], mats)
        if r:
            receipt["meshes"].append(r)

    for pkg in [
        "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum",
        "/Game/Weapons/A762/DrumJoint20260926/SM_A762_drum",
    ]:
        r = update_static_mesh(pkg, manifest["Drum"], mats)
        if r:
            receipt["meshes"].append(r)

    if manifest.get("WorkbenchMag"):
        r = update_static_mesh(
            "/Game/Building/GunAssemblyCatalog20260928/a762/SM_GA_a762_magazine",
            manifest["WorkbenchMag"],
            mats,
            lod_fracs=(1.0, 0.45, 0.20),
            lod_screens=(1.0, 0.30, 0.10),
        )
        if r:
            receipt["meshes"].append(r)

    (PROD / "import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("A762_MAGS_V2_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
