r"""Step 4B — Create SM_DesertEagle_GripSurface, import 6 dual-format icons, and run full 13-SM + 3-MI + 9-Tex + 6-Icon cold readback receipt."""
import json
import shutil
import struct
from pathlib import Path
import unreal as u

ROOT       = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleGunsmith_20261227\Model_R1")
GRIP_DIR   = PROD_ROOT / "GripSurface"
ICON_SRC   = GRIP_DIR / "IconsOut"
GAME_ICON_DIR   = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"

DE50_PKG_ROOT = "/Game/Weapons/DesertEagle/Gunsmith20261227"
REV_TAG       = "DesertEagleGunsmith_20261227"

E      = u.EditorAssetLibrary
AT     = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
AU     = u.GeometryScript_AssetUtils
ED     = u.GeometryScript_MeshEdits
NRM    = u.GeometryScript_Normals
UVS    = u.GeometryScript_UVs
MATS   = u.GeometryScript_Materials
LU     = u.GeometryScript_List


def pick(r, cls):
    if isinstance(r, tuple):
        for x in r:
            if isinstance(x, cls):
                return x
    return r


def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))


def import_grip_sm(bin_path: Path, ue_path: str, mi, slot_name: str):
    assert bin_path.exists(), f"Missing .bin: {bin_path}"
    dest_dir = ue_path.rsplit("/", 1)[0]
    if not E.does_directory_exist(dest_dir):
        E.make_directory(dest_dir)

    data = bin_path.read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    off = 8
    pos = struct.unpack_from(f"<{nv*3}f", data, off); off += nv * 12
    nrm = struct.unpack_from(f"<{nv*3}f", data, off); off += nv * 12
    uv0 = struct.unpack_from(f"<{nv*2}f", data, off); off += nv * 8
    tri = struct.unpack_from(f"<{nt*3}I", data, off); off += nt * 12

    dm = u.DynamicMesh()
    MATS.enable_material_i_ds(dm)
    UVS.set_num_uv_sets(dm, 1)

    pos_list = [(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]) for i in range(nv)]
    used_dir = set()
    tri_list = []
    for ti in range(nt):
        a, b, c = int(tri[ti * 3]), int(tri[ti * 3 + 1]), int(tri[ti * 3 + 2])
        if a == b or b == c or c == a:
            continue
        if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a2, b2, c2 = na, nb, nc
        else:
            a2, b2, c2 = a, b, c
        used_dir.add((a2, b2)); used_dir.add((b2, c2)); used_dir.add((c2, a2))
        tri_list.append((a2, b2, c2, a, b, c))

    v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list([u.Vector(*p) for p in pos_list]), True)
    t_ids = ids(ED.add_triangles_to_mesh, dm, LU.convert_array_to_triangle_list([u.IntVector(v_ids[a2], v_ids[b2], v_ids[c2]) for a2, b2, c2, _, _, _ in tri_list]), 0, True)
    for tid, (_, _, _, oa, ob, oc) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, 0, True)
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[oa * 3], nrm[oa * 3 + 1], nrm[oa * 3 + 2])
        gn.vector1 = u.Vector(nrm[ob * 3], nrm[ob * 3 + 1], nrm[ob * 3 + 2])
        gn.vector2 = u.Vector(nrm[oc * 3], nrm[oc * 3 + 1], nrm[oc * 3 + 2])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        guv = u.GeometryScriptUVTriangle()
        guv.uv0 = u.Vector2D(uv0[oa * 2], uv0[oa * 2 + 1])
        guv.uv1 = u.Vector2D(uv0[ob * 2], uv0[ob * 2 + 1])
        guv.uv2 = u.Vector2D(uv0[oc * 2], uv0[oc * 2 + 1])
        UVS.set_mesh_triangle_u_vs(dm, 0, tid, guv, True)

    if not E.does_asset_exist(ue_path):
        ok = E.duplicate_asset("/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_GripSurface", ue_path)
        assert ok, f"Failed duplicating shell StaticMesh to {ue_path}"
    sm = u.load_asset(ue_path)
    assert sm is not None, f"Failed loading {ue_path}"

    AU.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=[mi],
            new_material_slot_names=[slot_name],
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            enable_remove_degenerates=False,
            use_original_vertex_order=True,
        ),
        u.GeometryScriptMeshWriteLOD(lod_index=0),
    )

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)

    lods = [
        u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
        u.StaticMeshReductionSettings(percent_triangles=0.50, screen_size=0.22),
        u.StaticMeshReductionSettings(percent_triangles=0.24, screen_size=0.08),
        u.StaticMeshReductionSettings(percent_triangles=0.10, screen_size=0.03),
    ]
    SM_SUB.set_lods_with_notification(
        sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True
    )
    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("remove_degenerates", False)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        SM_SUB.set_lod_build_settings(sm, li, cfg)

    sm.set_material(0, mi)
    E.set_metadata_tag(sm, "DE50GunsmithRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed on {ue_path}"
    u.log(f"GRIP_SM_OK {ue_path} lods={[int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]}")


def import_6_icons():
    ref_tex  = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/muzzle_brake")
    ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
    ref_grp  = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
    ref_mip  = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

    stems = [
        "ue_desert_eagle_reargrip_pistol_grip_granular",
        "ue_desert_eagle_reargrip_pistol_grip_diamond",
        "ue_desert_eagle_reargrip_pistol_grip_quickdot",
    ]
    results = []
    for stem in stems:
        for sub, dest_ue, game_dir in [
            ("",               "/Game/ColdSteelData/AttachmentIcons20260913",                GAME_ICON_DIR),
            ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", GAME_FRAMED_DIR),
        ]:
            src_png = (ICON_SRC / sub / f"{stem}.png") if sub else (ICON_SRC / f"{stem}.png")
            assert src_png.exists(), f"Missing icon PNG: {src_png}"
            dst_png = game_dir / f"{stem}.png"
            shutil.copy2(src_png, dst_png)

            task = u.AssetImportTask()
            task.set_editor_property("filename", str(dst_png))
            task.set_editor_property("destination_path", dest_ue)
            task.set_editor_property("destination_name", stem)
            task.set_editor_property("automated", True)
            task.set_editor_property("replace_existing", True)
            task.set_editor_property("replace_existing_settings", True)
            task.set_editor_property("save", False)
            AT.import_asset_tasks([task])

            tex = u.load_asset(f"{dest_ue}/{stem}")
            assert tex is not None, f"Failed importing icon {dest_ue}/{stem}"
            tex.set_editor_property("srgb", True)
            tex.set_editor_property("compression_settings", ref_comp)
            tex.set_editor_property("lod_group", ref_grp)
            tex.set_editor_property("mip_gen_settings", ref_mip)
            tex.set_editor_property("never_stream", True)
            assert E.save_loaded_asset(tex, False), f"Save failed on icon {dest_ue}/{stem}"
            results.append({"path": f"{dest_ue}/{stem}", "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())]})
            u.log(f"ICON_OK {dest_ue}/{stem} {tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()}")
    return results


# 1. Create & save SM_DesertEagle_GripSurface
mi_gran = u.load_asset(f"{DE50_PKG_ROOT}/Materials/MI_DE50_Grip_Granular_V2")
assert mi_gran is not None, "Missing MI_DE50_Grip_Granular_V2"
import_grip_sm(GRIP_DIR / "de50_lp.bin", f"{DE50_PKG_ROOT}/Meshes/SM_DesertEagle_GripSurface", mi_gran, "M_DE50_GripSurface")

# 2. Import 6 dual-format icons
icon_res = import_6_icons()

# 3. Full cold-readback verification across ALL 13 StaticMeshes + 3 MIs + 9 Textures + 6 Icons!
receipt = {"rev": REV_TAG, "attachments": {}, "grip_materials": {}, "grip_mesh": None, "icons": icon_res, "PASS": False}
fitted = json.loads((PROD_ROOT / "fitted_manifest.json").read_text(encoding="utf-8"))

for key, pinfo in fitted["parts"].items():
    sm = u.load_asset(pinfo["ue_path"])
    assert sm is not None, f"Cold readback missing {pinfo['ue_path']}"
    lods = [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]
    ns = sm.get_editor_property("nanite_settings")
    assert not ns.get_editor_property("enabled"), f"Nanite enabled on {pinfo['ue_path']}"
    assert int(SM_SUB.get_simple_collision_count(sm)) == 0 and int(SM_SUB.get_convex_collision_count(sm)) == 0
    assert len(lods) == 3, f"Expected 3 LODs on {pinfo['ue_path']}, got {lods}"
    for m in sm.static_materials:
        assert m.material_interface is not None, f"Null mat on {pinfo['ue_path']}"
    socks = {}
    for sn in pinfo.get("sockets", {}):
        s = sm.find_socket(sn)
        assert s is not None, f"Missing socket {sn} on {pinfo['ue_path']}"
        socks[sn] = [round(float(s.relative_location.x), 4), round(float(s.relative_location.y), 4), round(float(s.relative_location.z), 4)]
    receipt["attachments"][key] = {
        "ue_path": pinfo["ue_path"], "lods": lods, "collisions": [0, 0], "nanite": False,
        "slots": [f"{m.material_slot_name}:{m.material_interface.get_path_name()}" for m in sm.static_materials],
        "sockets": socks, "PASS": True,
    }

for suf in ("Granular", "Diamond", "QuickDot"):
    mi_p = f"{DE50_PKG_ROOT}/Materials/MI_DE50_Grip_{suf}_V2"
    mi = u.load_asset(mi_p)
    assert mi is not None
    sp = [str(n) for n in MEL.get_scalar_parameter_names(mi)]
    assert "WeaponWetness" in sp
    texs = []
    for k in ("BC", "ORM", "N"):
        tp = f"{DE50_PKG_ROOT}/Textures/T_DE50_Grip_{suf}_V2_{k}"
        t = u.load_asset(tp)
        assert t is not None and int(t.blueprint_get_size_x()) == 4096
        texs.append({"path": tp, "size": [int(t.blueprint_get_size_x()), int(t.blueprint_get_size_y())]})
    receipt["grip_materials"][suf] = {"path": mi_p, "wetness": True, "textures": texs, "PASS": True}

gsm = u.load_asset(f"{DE50_PKG_ROOT}/Meshes/SM_DesertEagle_GripSurface")
assert gsm is not None
glods = [int(gsm.get_num_triangles(i)) for i in range(gsm.get_num_lods())]
assert len(glods) == 4 and int(SM_SUB.get_simple_collision_count(gsm)) == 0 and len(gsm.static_materials) == 1
bb = gsm.get_bounding_box()
receipt["grip_mesh"] = {
    "ue_path": f"{DE50_PKG_ROOT}/Meshes/SM_DesertEagle_GripSurface",
    "lods": glods, "collisions": [0, 0], "nanite": False, "slots": [str(gsm.static_materials[0].material_slot_name)],
    "bbox_min_cm": [round(float(bb.min.x), 3), round(float(bb.min.y), 3), round(float(bb.min.z), 3)],
    "bbox_max_cm": [round(float(bb.max.x), 3), round(float(bb.max.y), 3), round(float(bb.max.z), 3)],
    "PASS": True,
}

receipt["PASS"] = True
rec_path = PROD_ROOT / "ue5_import_receipt.json"
rec_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log(f"STEP4B_ALL_COLD_READBACK_PASS -> {rec_path}")
