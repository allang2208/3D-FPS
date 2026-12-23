"""QJB-201 Wave 1 Unified UE 5.8 Headless Importer (2026-12-22):
1. Re-imports Set 4 4K PBR textures (T_LMG201_V3_BarrelHandguard_{BaseColor,NormalDX,ORM}_4K)
   and in-place 17-slot 4-LOD SK_LMG201_Cover10 (preserving SK_LMG201_FeedSkeleton & all bindings).
2. Imports 5x 3-LOD 4K Universal Muzzles for QJB-201 (0 extra texture VRAM, reusing existing 4K PBR materials):
   - /Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_M73B_LMG201
   - /Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_KRS42_LMG201
   - /Game/Weapons/Suppressors_20261220/Meshes/SM_NT4S_LMG201
   - /Game/Weapons/Suppressors_20261220/Meshes/SM_KESTREL9K_LMG201
   - /Game/Weapons/Suppressors_20261220/Meshes/SM_VEX30M_LMG201
3. Authors 2x 4-LOD Direct R3 One-Piece Integrated Tactical Lasers via GeometryScript + donor strip/append
   (preserving native Emitter/AimGuide sockets & 4K RL-01 R4 / BL-01 R3 + M_Q191_Seat materials):
   - /Game/Weapons/TacticalDevices20260913/DirectFit20261219/SM_Direct_LMG201_0_1_RL
   - /Game/Weapons/TacticalDevices20260913/DirectFit20261219/SM_Direct_LMG201_0_1_BL
"""
import array
import hashlib
import json
from pathlib import Path
import unreal as u

V3_PROD  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221")
MUZ_SRC  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201TacticalAndMuzzles_20261222\Muzzles")
R3_SRC   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201TacticalAndMuzzles_20261222\DirectR3")
R3_CUTS  = Path(r"F:\FPSGAMEData\ArtProduction\RailLock_20261219\Direct_R3\Source\cut.json")
OUT_REC  = Path(r"D:\FPS3D\FPSGAME\Work\LMG201TacticalAndMuzzles_20261222\lmg201_wave1_ue_import_receipt.json")
OUT_REC.parent.mkdir(parents=True, exist_ok=True)

TEX_DST   = "/Game/Weapons/LMG201Upgrade_20261221/Textures"
MAT_BASE  = "/Game/Weapons/LMG201Upgrade_20261221/Materials"
SK_PATH   = "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10"
SKEL_PATH = "/Game/Weapons/LMG201/BeltFeed08/SK_LMG201_FeedSkeleton"
BARE_SKIN = "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"
SEAT_MAT  = "/Game/Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat"
R3_OUT    = "/Game/Weapons/TacticalDevices20260913/DirectFit20261219"

EXPECTED_SLOTS = [
    "M_LMG201_MannySkin_0", "M_LMG201_MannySkin_1", "M_LMG201_MannySkin_2",
    "M_LMG201_Receiver", "M_LMG201_HandguardBarrel", "M_LMG201_FactoryMuzzle",
    "M_LMG201_FactoryStock", "M_LMG201_FactoryRearGrip", "M_LMG201_Magazine",
    "M_LMG201_Cloth33__OldBox_Cloth", "M_LMG201_Cloth33__NewBox_Cloth",
    "M_LMG201_Cloth33__OldBelt_B53_Case", "M_LMG201_Cloth33__OldBelt_B53_Copper", "M_LMG201_Cloth33__OldBelt_B53_Link",
    "M_LMG201_Cloth33__NewBelt_B53_Case", "M_LMG201_Cloth33__NewBelt_B53_Copper", "M_LMG201_Cloth33__NewBelt_B53_Link",
]

A  = u.AssetToolsHelpers.get_asset_tools()
E  = u.EditorAssetLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

AU   = u.GeometryScript_AssetUtils
LU   = u.GeometryScript_List
ED   = u.GeometryScript_MeshEdits
UVS  = u.GeometryScript_UVs
NRM  = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

saved = []


def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    pkg = asset.get_path_name().split(".")[0]
    saved.append(pkg)
    u.log("WAVE1_SAVED " + pkg)
    return asset


def import_one(src_file, dst_path, dst_name, options=None, factory=None):
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dst_path
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options is not None:
        task.options = options
    if factory is not None:
        task.factory = factory
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Import failed: {src_file}")
    obj = u.load_asset(dst_path + "/" + dst_name)
    if not obj:
        raise RuntimeError(f"Load failed: {dst_path}/{dst_name}")
    return obj


def import_static_mesh(fn: Path, dst_path: str, dst_name: str):
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = False
    d.generate_lightmap_u_vs = False
    d.build_nanite = False
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    return import_one(fn, dst_path, dst_name, options=opt, factory=u.FbxFactory())


def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def append_bin_to_dm(dm, bin_path: Path, slot_idx: int):
    raw = bin_path.read_bytes()
    nl = raw.index(b"\n")
    head = json.loads(raw[:nl].decode("utf-8"))
    nv = int(head["vertices"])
    nt = int(head["triangles"])
    nuv = int(head.get("uv_sets", 1))
    mv = memoryview(raw)[nl + 1:]
    off = 0

    def take(tp, count):
        nonlocal off
        arr = array.array(tp)
        nb = count * arr.itemsize
        arr.frombytes(mv[off:off + nb])
        off += nb
        return arr

    pos = take("f", nv * 3)
    tri = take("i", nt * 3)
    nrm = take("f", nt * 9)
    uvs = [take("f", nt * 6) for _ in range(nuv)]

    wedge_map = {}
    pos_list = []
    used_dir = set()
    tri_list = []
    uv0_arr = uvs[0]
    for ti in range(nt):
        oa, ob, oc = tri[ti * 3], tri[ti * 3 + 1], tri[ti * 3 + 2]
        if oa == ob or ob == oc or oc == oa:
            continue
        b9 = ti * 9
        b6 = ti * 6
        w_tri = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9 + ci * 3], nrm[b9 + ci * 3 + 1], nrm[b9 + ci * 3 + 2]
            u0, v0 = uv0_arr[b6 + ci * 2], uv0_arr[b6 + ci * 2 + 1]
            key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list)
                wedge_map[key] = wi
                pos_list.append((pos[vi * 3], pos[vi * 3 + 1], pos[vi * 3 + 2]))
            w_tri.append(wi)
        a, b, c = w_tri[0], w_tri[1], w_tri[2]
        if a == b or b == c or c == a:
            continue
        if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
        used_dir.add((a, b)); used_dir.add((b, c)); used_dir.add((c, a))
        tri_list.append((a, b, c, ti))

    verts_in = LU.convert_array_to_vector_list([u.Vector(p[0], p[1], p[2]) for p in pos_list])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)
    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for (a, b, c, _) in tri_list
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    if len(t_ids) != len(tri_list) or any(t < 0 for t in t_ids):
        raise RuntimeError(f"Append triangles failed on {bin_path.name}")

    for tid, (_, _, _, orig_i) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, int(slot_idx), True)
        b9 = orig_i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = orig_i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6], ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)
    return len(tri_list)


def main():
    receipt = {"textures": {}, "sk": {}, "muzzles": {}, "direct_r3": {}}

    # =========================================================================
    # 1. Re-import Set 4 (BarrelHandguard) 4K PBR textures + 17-slot 4-LOD SK_LMG201_Cover10
    # =========================================================================
    for ch, is_srgb, comp, lod_grp in (
        ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
        ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
        ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
    ):
        tname = f"T_LMG201_V3_BarrelHandguard_{ch}_4K"
        fn = V3_PROD / "Textures" / "BarrelHandguard" / f"{tname}.png"
        assert fn.exists(), f"Missing texture: {fn}"
        t = import_one(fn, TEX_DST, tname)
        t.set_editor_property("srgb", is_srgb)
        t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property("lod_group", getattr(u.TextureGroup, lod_grp))
        t.set_editor_property("never_stream", False)
        if ch == "NormalDX":
            t.set_editor_property("flip_green_channel", False)
        persist(t)
        receipt["textures"][tname] = {"w": int(t.blueprint_get_size_x()), "h": int(t.blueprint_get_size_y())}

    skel = u.load_asset(SKEL_PATH)
    bare = u.load_asset(BARE_SKIN)
    fbx_sk = V3_PROD / "SK_LMG201_Cover10_V3.fbx"
    assert skel is not None and bare is not None and fbx_sk.exists()

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    opts.reset_to_fbx_on_material_conflict = True
    opts.skeleton = skel
    sdata = opts.skeletal_mesh_import_data
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sdata.set_editor_property("update_skeleton_reference_pose", False)
    sdata.set_editor_property("use_t0_as_ref_pose", False)
    sdata.set_editor_property("import_morph_targets", False)
    sdata.set_editor_property("preserve_smoothing_groups", True)
    sdata.set_editor_property("reorder_material_to_fbx_order", True)

    sk = import_one(fbx_sk, "/Game/Weapons/LMG201/Cover10", "SK_LMG201_Cover10", options=opts, factory=u.FbxFactory())
    assert sk.skeleton == skel, "Skeleton drifted!"
    sk_mats = list(sk.get_editor_property("materials"))
    actual_names = [str(s.material_slot_name) for s in sk_mats]
    assert actual_names == EXPECTED_SLOTS, f"Slot mismatch: {actual_names}"

    def lm(name):
        m = u.load_asset(f"{MAT_BASE}/{name}")
        assert m is not None, f"Missing material: {name}"
        return m

    BIND = {
        "M_LMG201_MannySkin_0":                 bare,
        "M_LMG201_MannySkin_1":                 bare,
        "M_LMG201_MannySkin_2":                 bare,
        "M_LMG201_Receiver":                    lm("M_LMG201_V3_Receiver"),
        "M_LMG201_HandguardBarrel":             lm("M_LMG201_V3_BarrelHandguard"),
        "M_LMG201_FactoryMuzzle":               lm("M_LMG201_V3_BarrelHandguard"),
        "M_LMG201_FactoryStock":                lm("M_LMG201_V3_FactoryStock"),
        "M_LMG201_FactoryRearGrip":             lm("M_LMG201_V3_FactoryRearGrip"),
        "M_LMG201_Magazine":                    lm("M_LMG201_V3_Magazine40"),
        "M_LMG201_Cloth33__OldBox_Cloth":       lm("M_LMG201_V3_ClothPouch"),
        "M_LMG201_Cloth33__NewBox_Cloth":       lm("M_LMG201_V3_ClothPouch"),
        "M_LMG201_Cloth33__OldBelt_B53_Case":   lm("M_LMG201_26_BeltCase"),
        "M_LMG201_Cloth33__OldBelt_B53_Copper": lm("M_LMG201_26_BeltCopper"),
        "M_LMG201_Cloth33__OldBelt_B53_Link":   lm("M_LMG201_26_BeltLink"),
        "M_LMG201_Cloth33__NewBelt_B53_Case":   lm("M_LMG201_26_BeltCase"),
        "M_LMG201_Cloth33__NewBelt_B53_Copper": lm("M_LMG201_26_BeltCopper"),
        "M_LMG201_Cloth33__NewBelt_B53_Link":   lm("M_LMG201_26_BeltLink"),
    }
    for i, smat in enumerate(sk_mats):
        smat.material_interface = BIND[str(smat.material_slot_name)]
        sk_mats[i] = smat
    sk.set_editor_property("materials", sk_mats)

    lod_da = u.load_asset("/Game/Weapons/DA_FactoryWeapon_LOD")
    if lod_da:
        sk.set_editor_property("lod_settings", lod_da)
    SK_SUB.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
    sk_lods = int(SK_SUB.get_lod_count(sk))
    assert sk_lods == 4, f"Expected 4 SK LODs, got {sk_lods}"
    persist(sk)
    receipt["sk"] = {"path": SK_PATH, "slots": len(sk_mats), "lods": sk_lods}

    # =========================================================================
    # 2. Import 5x 3-LOD 4K Universal Muzzles for QJB-201 (0 extra texture VRAM!)
    # =========================================================================
    manifest = json.loads((MUZ_SRC / "LMG201Muzzles_manifest.json").read_text(encoding="utf-8"))
    for asset_key, row in manifest["variants"].items():
        mat_path = row["ue_material"]
        mat = u.load_asset(mat_path)
        assert mat is not None, f"Missing 4K material: {mat_path}"
        dst_dir = row["ue_base"] + "/Meshes"
        asset_name = "SM_" + asset_key
        fbx_paths = [MUZ_SRC / f["file"] for f in row["files"]]
        for fp in fbx_paths:
            assert fp.exists(), f"Missing FBX: {fp}"

        mesh = import_static_mesh(fbx_paths[0], dst_dir, asset_name)
        for j, fp in enumerate(fbx_paths[1:], 1):
            if SM.import_lod(mesh, j, str(fp)) != j:
                raise RuntimeError(f"LOD {j} import failed for {asset_name}")
        if not SM.set_lod_screen_sizes(mesh, [1.0, 0.065, 0.020]):
            raise RuntimeError(f"set_lod_screen_sizes failed: {asset_name}")
        for idx in range(len(mesh.static_materials)):
            mesh.set_material(idx, mat)
        for tag, loc in row["sockets_ue_cm"].items():
            sock = mesh.find_socket(tag)
            if not sock:
                sock = u.StaticMeshSocket(outer=mesh)
                sock.set_editor_property("socket_name", tag)
                mesh.add_socket(sock)
            sock.set_editor_property("relative_location", u.Vector(*loc))
        mesh.modify()
        persist(mesh)

        num_lods = int(SM.get_lod_count(mesh))
        assert num_lods == 3, f"Expected 3 LODs on {asset_name}, got {num_lods}"
        receipt["muzzles"][dst_dir + "/" + asset_name] = {
            "lods": num_lods,
            "verts_lod0": int(SM.get_number_verts(mesh, 0)),
            "material": mat.get_path_name(),
            "sockets": {sn: [round(mesh.find_socket(sn).get_editor_property("relative_location").x, 4),
                             round(mesh.find_socket(sn).get_editor_property("relative_location").y, 4),
                             round(mesh.find_socket(sn).get_editor_property("relative_location").z, 4)]
                        for sn in ("Muzzle", "AimGuide")},
        }

    # =========================================================================
    # 3. Author 2x 4-LOD Direct R3 One-Piece Integrated Lasers (RL-01 R4 + BL-01 R3)
    # =========================================================================
    trim = u.load_asset(SEAT_MAT)
    assert trim is not None, f"Missing trim material: {SEAT_MAT}"
    cuts = json.loads(R3_CUTS.read_text(encoding="utf-8"))
    donors = {
        "RL": "/Game/Weapons/TacticalDevices20260913/RL01_R4/Meshes/SM_RL01_QBZ191_argent_1",
        "BL": "/Game/Weapons/TacticalDevices20260913/BL01_R3/Meshes/SM_BL01_QBZ191_argent_1",
    }

    for tag, donor_path in donors.items():
        key = f"LMG201_0_1_{tag}"
        dst_path = f"{R3_OUT}/SM_Direct_{key}"
        bin_path = R3_SRC / f"{key}.bin"
        assert bin_path.exists(), f"Missing clamp bin: {bin_path}"
        sig = hashlib.sha256(bin_path.read_bytes()).hexdigest()

        source = u.load_asset(donor_path)
        assert source is not None, f"Missing donor: {donor_path}"
        dm, status = AU.copy_mesh_from_static_mesh(
            source,
            u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
        )
        assert status == u.GeometryScriptOutcomePins.SUCCESS, f"Read donor failed: {donor_path}"
        rec = cuts[tag]
        assert dm.get_triangle_count() == rec["total"], f"Donor triangle mismatch for {tag}"
        ED.delete_triangles_from_mesh(dm, LU.convert_array_to_index_list(rec["drop"]), True)
        assert dm.get_triangle_count() == rec["retained"], f"Incomplete removal for {tag}"
        nt_clamp = append_bin_to_dm(dm, bin_path, 1)

        main_mat = source.get_material(0)
        assert main_mat is not None, f"Donor missing material 0: {donor_path}"

        asset = u.load_asset(dst_path) if E.does_asset_exist(dst_path) else None
        if not asset:
            c_opts = u.GeometryScriptCreateNewStaticMeshAssetOptions(
                enable_recompute_normals=False, enable_recompute_tangents=True, enable_collision=False
            )
            asset, st2 = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, dst_path, c_opts)
        else:
            w_opts = u.GeometryScriptCopyMeshToAssetOptions(
                replace_materials=True,
                new_materials=[main_mat, trim],
                new_material_slot_names=["Body", "DirectMount"],
                enable_recompute_normals=False,
                enable_recompute_tangents=True,
            )
            _, st2 = AU.copy_mesh_to_static_mesh(dm, asset, w_opts, u.GeometryScriptMeshWriteLOD())
        assert st2 == u.GeometryScriptOutcomePins.SUCCESS, f"Write Direct R3 failed: {dst_path}"

        asset.set_material(0, main_mat)
        asset.set_material(1, trim)
        for label in ("Emitter", "AimGuide"):
            socket = asset.find_socket(label)
            if not socket:
                socket = u.StaticMeshSocket(outer=asset)
                socket.set_editor_property("socket_name", label)
                asset.add_socket(socket)
            donor_sock = source.find_socket(label)
            for attr in ("relative_location", "relative_rotation", "relative_scale"):
                socket.set_editor_property(attr, donor_sock.get_editor_property(attr))

        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        red.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=pct, screen_size=size)
            for pct, size in [(1.0, 1.0), (0.47, 0.27), (0.16, 0.11), (0.055, 0.038)]
        ]
        SM.set_lods(asset, red)
        cfg = SM.get_lod_build_settings(asset, 0)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        SM.set_lod_build_settings(asset, 0, cfg)
        E.set_metadata_tag(asset, "DirectCut", sig)
        persist(asset)

        receipt["direct_r3"][dst_path] = {
            "lods": int(SM.get_lod_count(asset)),
            "clamp_tris": nt_clamp,
            "total_tris_lod0": int(dm.get_triangle_count()),
            "materials": [asset.get_material(0).get_path_name(), asset.get_material(1).get_path_name()],
            "sockets": {sn: [round(asset.find_socket(sn).get_editor_property("relative_location").x, 4),
                             round(asset.find_socket(sn).get_editor_property("relative_location").y, 4),
                             round(asset.find_socket(sn).get_editor_property("relative_location").z, 4)]
                        for sn in ("Emitter", "AimGuide")},
            "sha256": sig[:16],
        }

    receipt["saved_count"] = len(saved)
    receipt["saved"] = saved
    OUT_REC.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"LMG201_WAVE1_UE_IMPORT_OK saved={len(saved)}")


if __name__ == "__main__":
    main()
