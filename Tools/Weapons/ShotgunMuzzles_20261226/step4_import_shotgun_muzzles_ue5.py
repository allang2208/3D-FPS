r"""FPSGAME | 12-Gauge Shotgun Exclusive Muzzles Upgrade (`ShotgunMuzzles_20261226`)
Step 4 — UE 5.8 Headless Importer (-NullRHI) & Hard Rollback-Safety Verification Gate

Creates brand-new rollback-safe formal package root `/Game/Weapons/ShotgunMuzzles_20261226/`:
  1. 15 x 4K Streaming PBR Textures under `/Game/Weapons/ShotgunMuzzles_20261226/Textures/`
     (`TC_DEFAULT` BC sRGB, `TC_MASKS` ORM linear, `TC_NORMALMAP flip_green_channel=False` NormalDX, ALL `NeverStream=False`).
  2. 5 Single-Slot SM6 MaterialInstances under `/Game/Weapons/ShotgunMuzzles_20261226/Materials/`
     (`MI_CK12F_Choke`, `MI_BC12V_Birdcage`, `MI_SV12X_Suppressor`, `MI_SV12XLP_Suppressor`, `MI_DB12W_Duckbill`)
     inheriting `/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master` (auto `WeaponWetness` rain + `used_with_static_lighting=True`).
  3. 5 Explicit 4-LOD Non-Nanite NoCollision StaticMeshes under `/Game/Weapons/ShotgunMuzzles_20261226/Meshes/`
     (`SM_CK12F_Choke`, `SM_BC12V_Birdcage`, `SM_SV12X_Suppressor`, `SM_SV12XLP_Suppressor`, `SM_DB12W_Duckbill`)
     imported via GeometryScript `.bin` with 1 material slot (1 Draw Call!), `FullPrecisionUVs=True`,
     `HighPrecisionTangentBasis=True`, and exact `Muzzle` & `AimGuide` sockets!
  4. Refreshes all 4 ColdSteel Gunsmith FramedFirearms icons (PNG + UE Texture2D `.uasset`):
     `muzzle_shotgun_choke`, `muzzle_shotgun_birdcage_flash_hider`, `muzzle_shotgun_suppressor`, `muzzle_shotgun_duckbill`.
  5. HARD SHA-256 UNTOUCHED GATE asserting all 11 legacy `.uasset` meshes/audio remain 100.00% byte-identical!
"""
import array, hashlib, json, shutil
from pathlib import Path
import unreal as u

ROOT       = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Model_R2")
BK_MAN     = json.loads(Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Backup_BeforeUpgrade_20261226\backup_manifest.json").read_text(encoding="utf-8"))
TEX_SRC    = PROD_ROOT / "Textures"
MESH_SRC   = PROD_ROOT / "Meshes"
ICON_SRC   = PROD_ROOT / "IconsOut" / "FramedFirearms"

GAME_FRAMED_DIR = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms"
PKG_ROOT        = "/Game/Weapons/ShotgunMuzzles_20261226"
TEX_UE_DIR      = f"{PKG_ROOT}/Textures"
MAT_UE_DIR      = f"{PKG_ROOT}/Materials"
MESH_UE_DIR     = f"{PKG_ROOT}/Meshes"
MASTER_MAT_PATH = "/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master"
REV_TAG         = "ShotgunMuzzles_20261226_R3"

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

ASSETS = [
    ("CK12F",   "SM_CK12F_Choke",        "MI_CK12F_Choke",        "T_CK12F"),
    ("BC12V",   "SM_BC12V_Birdcage",     "MI_BC12V_Birdcage",     "T_BC12V"),
    ("SV12X",   "SM_SV12X_Suppressor",   "MI_SV12X_Suppressor",   "T_SV12X"),
    ("SV12XLP", "SM_SV12XLP_Suppressor", "MI_SV12XLP_Suppressor", "T_SV12XLP"),
    ("DB12W",   "SM_DB12W_Duckbill",     "MI_DB12W_Duckbill",     "T_DB12W"),
]

ICON_STEMS = [
    "muzzle_shotgun_choke",
    "muzzle_shotgun_birdcage_flash_hider",
    "muzzle_shotgun_suppressor",
    "muzzle_shotgun_duckbill",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pick(r, cls):
    if isinstance(r, tuple):
        for x in r:
            if isinstance(x, cls):
                return x
    return r


def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))


def import_pbr_tex(png_path: Path, dest_dir: str, asset_name: str, kind: str, max_sz: int = 4096):
    assert png_path.exists(), f"Missing PNG: {png_path}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    t = u.load_asset(f"{dest_dir}/{asset_name}")
    assert t is not None, f"Failed importing texture {dest_dir}/{asset_name}"
    t.set_editor_property("never_stream", False)
    t.set_editor_property("max_texture_size", max_sz)
    t.set_editor_property("lod_bias", 0)
    if kind == "BC":
        t.set_editor_property("srgb", True)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "ORM":
        # CRITICAL: M_UGR2_Guard_Master binds ORMMap with SAMPLERTYPE_MASKS -> MUST use TC_MASKS!
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "N":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        t.set_editor_property("flip_green_channel", False)
    E.set_metadata_tag(t, "ShotgunMuzzlesRev", REV_TAG)
    assert E.save_loaded_asset(t, False), f"Save failed on {dest_dir}/{asset_name}"
    u.log(f"TEX_OK {dest_dir}/{asset_name} kind={kind} max_sz={max_sz}")
    return t


def create_or_update_mi(master, mat_name: str, tag: str, tex_prefix: str):
    tdir = TEX_SRC / tag
    t_bc  = import_pbr_tex(tdir / f"{tex_prefix}_BaseColor_4K.png", TEX_UE_DIR, f"{tex_prefix}_BC",  "BC",  4096)
    t_orm = import_pbr_tex(tdir / f"{tex_prefix}_ORM_4K.png",       TEX_UE_DIR, f"{tex_prefix}_ORM", "ORM", 4096)
    t_n   = import_pbr_tex(tdir / f"{tex_prefix}_NormalDX_4K.png",  TEX_UE_DIR, f"{tex_prefix}_N",   "N",   4096)
    mi_p  = f"{MAT_UE_DIR}/{mat_name}"
    mi = u.load_asset(mi_p) if E.does_asset_exist(mi_p) else AT.create_asset(mat_name, MAT_UE_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    assert mi is not None, f"Failed creating MI {mi_p}"
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"),       t_orm)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"),    t_n)
    MEL.update_material_instance(mi)
    E.set_metadata_tag(mi, "ShotgunMuzzlesRev", REV_TAG)
    assert E.save_loaded_asset(mi, False), f"Save failed on MI {mi_p}"
    u.log(f"MI_OK  {mi_p}")
    return mi


def import_static_mesh_bin(bin_path: Path, sm_name: str, mi_name: str, mi_asset):
    assert bin_path.exists(), f"Missing .bin: {bin_path}"
    ue_path = f"{MESH_UE_DIR}/{sm_name}"
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt, nuv = int(head["vertices"]), int(head["triangles"]), int(head.get("uv_sets", 2))
        pos = array.array("f"); pos.fromfile(f, nv * 3)
        tri = array.array("i"); tri.fromfile(f, nt * 3)
        nrm = array.array("f"); nrm.fromfile(f, nt * 9)
        uvs = []
        for _ in range(nuv):
            a_uv = array.array("f"); a_uv.fromfile(f, nt * 6); uvs.append(a_uv)
        mat_ids = array.array("i"); mat_ids.fromfile(f, nt)

    dm = u.DynamicMesh()
    MATS.enable_material_i_ds(dm); UVS.set_num_uv_sets(dm, 2)
    uv0_arr = uvs[0]
    wedge_map, pos_list, used_dir, tri_list = {}, [], set(), []
    for ti in range(nt):
        oa, ob, oc = tri[ti*3], tri[ti*3+1], tri[ti*3+2]
        b9, b6 = ti*9, ti*6
        wt = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9+ci*3], nrm[b9+ci*3+1], nrm[b9+ci*3+2]
            u0, v0 = uv0_arr[b6+ci*2], uv0_arr[b6+ci*2+1]
            key = (vi, round(nx,4), round(ny,4), round(nz,4), round(u0,5), round(v0,5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list); wedge_map[key] = wi
                pos_list.append((pos[vi*3], pos[vi*3+1], pos[vi*3+2]))
            wt.append(wi)
        a, b, c = wt
        if a == b or b == c or c == a: continue
        if (a,b) in used_dir or (b,c) in used_dir or (c,a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
        used_dir.add((a,b)); used_dir.add((b,c)); used_dir.add((c,a))
        tri_list.append((a, b, c, ti))

    v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list([u.Vector(*p) for p in pos_list]), True)
    t_ids = ids(ED.add_triangles_to_mesh, dm, LU.convert_array_to_triangle_list([u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for a,b,c,_ in tri_list]), 0, True)
    for tid, (_, _, _, oi) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, 0, True)
        b9, b6 = oi*9, oi*6
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9],   nrm[b9+1], nrm[b9+2])
        gn.vector1 = u.Vector(nrm[b9+3], nrm[b9+4], nrm[b9+5])
        gn.vector2 = u.Vector(nrm[b9+6], nrm[b9+7], nrm[b9+8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        for ch, ca in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ca[b6], ca[b6+1]); guv.uv1 = u.Vector2D(ca[b6+2], ca[b6+3]); guv.uv2 = u.Vector2D(ca[b6+4], ca[b6+5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)

    if E.does_asset_exist(ue_path):
        sm = u.load_asset(ue_path)
    else:
        c_opts = u.GeometryScriptCreateNewStaticMeshAssetOptions()
        c_opts.set_editor_property("enable_recompute_normals", False)
        c_opts.set_editor_property("enable_recompute_tangents", True)
        c_opts.set_editor_property("enable_nanite", False)
        c_opts.set_editor_property("enable_collision", False)
        res = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, ue_path, c_opts)
        sm = pick(res, u.StaticMesh) or u.load_asset(ue_path)
    assert sm is not None, f"Failed creating/loading StaticMesh {ue_path}"

    AU.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=[mi_asset],
            new_material_slot_names=[mi_name],
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            enable_remove_degenerates=False,
            use_original_vertex_order=True,
        ),
        u.GeometryScriptMeshWriteLOD(lod_index=0),
    )

    ns = sm.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", False); sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)

    lods = [
        u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
        u.StaticMeshReductionSettings(percent_triangles=0.50, screen_size=0.22),
        u.StaticMeshReductionSettings(percent_triangles=0.24, screen_size=0.08),
        u.StaticMeshReductionSettings(percent_triangles=0.10, screen_size=0.03),
    ]
    SM_SUB.set_lods_with_notification(sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True)
    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("remove_degenerates", False)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        SM_SUB.set_lod_build_settings(sm, li, cfg)
    sm.set_material(0, mi_asset)

    # Author exact Muzzle & AimGuide sockets!
    for sk_name, loc in head["sockets"].items():
        sock = sm.find_socket(sk_name)
        if not sock:
            sock = u.StaticMeshSocket(outer=sm)
            sock.set_editor_property("socket_name", sk_name)
            sm.add_socket(sock)
        sock.set_editor_property("relative_location", u.Vector(*loc))
        sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
        sock.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))
    sm.modify()

    E.set_metadata_tag(sm, "ShotgunMuzzlesRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed on {ue_path}"

    lod_tris = [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]
    bb = sm.get_bounding_box()
    n_simp = int(SM_SUB.get_simple_collision_count(sm))
    n_conv = int(SM_SUB.get_convex_collision_count(sm))
    sock_out = {}
    for sk_name in ("Muzzle", "AimGuide"):
        sk = sm.find_socket(sk_name)
        assert sk is not None, f"Missing socket {sk_name} on {ue_path}"
        rl = sk.get_editor_property("relative_location")
        sock_out[sk_name] = [round(float(rl.x), 3), round(float(rl.y), 3), round(float(rl.z), 3)]

    assert len(lod_tris) == 4 and lod_tris[0] >= 3000 and n_simp == 0 and n_conv == 0 and len(sm.static_materials) == 1
    u.log(f"SM_OK {ue_path} lods={lod_tris} coll=({n_simp},{n_conv}) slots={len(sm.static_materials)} socks={sock_out} "
          f"bbox={[round(bb.min.x,3),round(bb.min.y,3),round(bb.min.z,3)]}..{[round(bb.max.x,3),round(bb.max.y,3),round(bb.max.z,3)]}")
    return {
        "ue_path": ue_path, "lods": lod_tris, "collisions": [n_simp, n_conv], "nanite": False,
        "slots": [str(m.material_slot_name) for m in sm.static_materials],
        "sockets": sock_out,
        "bbox_min_cm": [round(float(bb.min.x), 3), round(float(bb.min.y), 3), round(float(bb.min.z), 3)],
        "bbox_max_cm": [round(float(bb.max.x), 3), round(float(bb.max.y), 3), round(float(bb.max.z), 3)],
        "PASS": True,
    }


def update_framed_icons():
    ref_tex = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/muzzle_titanium_brake")
    ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
    ref_grp  = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
    ref_mip  = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

    dest_ue = "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms"
    results = []
    for stem in ICON_STEMS:
        src_new = ICON_SRC / f"{stem}.png"
        assert src_new.exists(), f"Missing icon PNG: {src_new}"
        dst_png = GAME_FRAMED_DIR / f"{stem}.png"
        shutil.copy2(src_new, dst_png)

        task = u.AssetImportTask()
        task.filename = str(dst_png)
        task.destination_path = dest_ue
        task.destination_name = stem
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        AT.import_asset_tasks([task])

        tex_pkg = f"{dest_ue}/{stem}"
        tx = u.load_asset(tex_pkg)
        assert tx is not None, f"Failed importing icon {tex_pkg}"
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", ref_comp)
        tx.set_editor_property("lod_group", ref_grp)
        tx.set_editor_property("mip_gen_settings", ref_mip)
        tx.set_editor_property("never_stream", True)
        E.set_metadata_tag(tx, "ShotgunMuzzlesRev", REV_TAG)
        assert E.save_loaded_asset(tx, False), f"Save failed on icon {tex_pkg}"
        results.append({"asset": tex_pkg, "png": str(dst_png), "saved": True})
        u.log(f"ICON_OK {tex_pkg}")
    return results


def main():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")
    master = u.load_asset(MASTER_MAT_PATH)
    assert master is not None, f"Missing master material {MASTER_MAT_PATH}"
    static_lit = bool(master.get_editor_property("used_with_static_lighting"))
    st_m = MEL.get_statistics(master)
    u.log(f"MASTER_CHECK {MASTER_MAT_PATH} staticLit={static_lit} ps={st_m.num_pixel_shader_instructions} vs={st_m.num_vertex_shader_instructions}")

    mesh_reports = {}
    for tag, sm_name, mi_name, tex_prefix in ASSETS:
        mi = create_or_update_mi(master, mi_name, tag, tex_prefix)
        mesh_reports[tag] = import_static_mesh_bin(MESH_SRC / f"{sm_name}.bin", sm_name, mi_name, mi)

    icon_reports = update_framed_icons()

    # HARD SHA-256 UNTOUCHED GATE on all 11 legacy shotgun muzzle .uasset files (100% rollback-safe!)
    untouched = {}
    for rel, info in BK_MAN["legacy_meshes_untouched_baseline"].items():
        p = Path(info["path"])
        now_sha = sha256_file(p)
        assert now_sha == info["sha256"], f"VIOLATION: legacy asset modified -> {rel}!"
        untouched[rel] = {"sha256": now_sha, "UNTOUCHED": True}
    u.log(f"UNTOUCHED_SHA256_GATE_PASS ({len(untouched)}/11 legacy .uasset files 100% byte-identical!)")

    receipt = {
        "rev": REV_TAG,
        "pkg_root": PKG_ROOT,
        "master": {"path": MASTER_MAT_PATH, "static_lit": static_lit, "ps": int(st_m.num_pixel_shader_instructions)},
        "meshes": mesh_reports,
        "icons": icon_reports,
        "untouched_legacy_count": len(untouched),
        "untouched_legacy": untouched,
    }
    (PROD_ROOT / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    (ROOT / r"Work\ShotgunMuzzles_20261226\Model_R2\ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("SHOTGUN_MUZZLES_UE5_IMPORT_ALL_PASS")


if __name__ == "__main__":
    main()
