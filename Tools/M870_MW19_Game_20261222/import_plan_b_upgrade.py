"""Headless UE 5.8 batch importer for M870 Plan B + Vertical Thumb + Hero 4K PBR Speedloader + COD R6:
  1. AnimSequences (/Game/Weapons/M870_MW19_20261222/{Animations,Grips}/):
     - A_M870_MW19_super_sprint_in, super_sprint_loop, super_sprint_out (Plan B single-hand + left-arm swing)
     - A_M870_MW19_grip_vertical (wrapped left thumb, zero hitchhiker flare)
     - A_M870_MW19_loader_normal, loader_empty (COD MW19 R6 kinetic punch + f=74 drop handover)
  2. Isolated Hero 4K PBR Speedloader Package (/Game/Weapons/M870_MW19_20261222/Speedloader/):
     - T_M870_Speedloader_{BC,N,ORM} (4096x4096 PBR)
     - M_M870_Speedloader_Hero (SM6 native PBR, used_with_skeletal_mesh=True, used_with_static_lighting=True)
     - SK_M870_Speedloader_Hero (3 Non-Nanite LODs on SK_M870_MW19_Manny_Skeleton)
     - SM_M870_LoaderGuide_Hero (3 Non-Nanite LODs, MikkTSpace tangents)
     - SM_M870_Speedloader_Dropped (3 Non-Nanite LODs, MikkTSpace tangents, +0.0 MB extra VRAM)
  Zero impact on ue_super90 or legacy /Game/Weapons/M870/ rollback assets.
"""
from array import array
from pathlib import Path
import ast, gc, json, math, struct, zipfile
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK_UP = PRJ / "Work" / "M870_MW19_Game_20261222" / "PlanB_Upgrade"
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221")
HERO_DIR = SRC_ROOT / "Speedloader_Hero_20261222"
PROBE = json.loads((SRC_ROOT / "MannyRig" / "ue_m870_manny_probe.json").read_text(encoding="utf8"))
MAN = json.loads((HERO_DIR / "speedloader_hero_manifest.json").read_text(encoding="utf8"))

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

SK_MANNY = u.load_asset("/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny")
SKEL_MANNY = u.load_asset("/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny_Skeleton")
BC_ASSET = u.load_asset("/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel")
assert SK_MANNY and SKEL_MANNY and BC_ASSET, "Missing Manny base assets"
BONE_NAMES = PROBE["all_bones"]


def read_npy_bytes(buf: bytes):
    assert buf[:6] == b"\x93NUMPY"
    major = buf[6]
    hlen = struct.unpack("<H", buf[8:10])[0] if major == 1 else struct.unpack("<I", buf[8:12])[0]
    off = 10 if major == 1 else 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode("latin1").strip())
    data = buf[off + hlen:]
    tc = {"<f4": "f", "f4": "f", "<f8": "d", "f8": "d", "<i4": "i", "i4": "i", "<i8": "q", "i8": "q"}[hdr["descr"]]
    arr = array(tc); arr.frombytes(data)
    return arr, hdr["shape"]


def load_npz_stdlib(path: Path) -> dict:
    out = {}
    with zipfile.ZipFile(path, "r") as zf:
        for nm in zf.namelist():
            if nm.endswith(".npy"):
                out[nm[:-4]] = read_npy_bytes(zf.read(nm))
    return out


def import_anim_npz(ue_path: str, npz_path: Path, label: str) -> dict:
    z = load_npz_stdlib(npz_path)
    pos_f, pos_sh = z["pos"]; rot_f, _ = z["rot"]; scl_f, _ = z["scl"]
    fps = int(z["fps"][0][0])
    num_keys, num_bones, _ = pos_sh
    assert num_bones == len(BONE_NAMES)

    seq = u.load_asset(ue_path)
    assert seq and seq.get_skeleton() == SKEL_MANNY, f"Missing/mismatched seq: {ue_path}"
    seq.set_editor_property("bone_compression_settings", BC_ASSET)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_preview_skeletal_mesh(SK_MANNY)

    ctrl = seq.get_editor_property("controller")
    dmi = seq.get_editor_property("data_model_interface")
    existing = {str(x).strip().lower() for x in dmi.get_bone_track_names()}
    s3, s4 = num_bones * 3, num_bones * 4

    ctrl.open_bracket(f"M870 PlanB upgrade {label}", False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(BONE_NAMES):
            o3, o4 = bi * 3, bi * 4
            pl = [u.Vector(pos_f[k * s3 + o3], pos_f[k * s3 + o3 + 1], pos_f[k * s3 + o3 + 2]) for k in range(num_keys)]
            rl = [u.Quat(rot_f[k * s4 + o4], rot_f[k * s4 + o4 + 1], rot_f[k * s4 + o4 + 2], rot_f[k * s4 + o4 + 3]) for k in range(num_keys)]
            sl = [u.Vector(scl_f[k * s3 + o3], scl_f[k * s3 + o3 + 1], scl_f[k * s3 + o3 + 2]) for k in range(num_keys)]
            has_track = (dmi.is_valid_bone_track_name(bn) if hasattr(dmi, "is_valid_bone_track_name") else (bn.lower() in existing))
            if not has_track and bn.lower() not in existing:
                ctrl.add_bone_curve(bn, False)
            ctrl.set_bone_track_keys(bn, pl, rl, sl, False)
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {ue_path}")
    seq.modify()
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Save anim failed: {ue_path}")
    dmi = seq.get_editor_property("data_model_interface")
    got_keys = int(dmi.get_number_of_keys())
    assert got_keys == num_keys, f"Key mismatch {ue_path}: got={got_keys} exp={num_keys}"
    print(f"ANIM_SAVED {label:22s} | keys={got_keys:3d} dur={(got_keys-1)/fps:.4f}s", flush=True)
    return {"ue_path": ue_path, "keys": got_keys, "fps": fps}


def import_texture(src_file: str, dst_dir: str, name: str, srgb: bool, comp: u.TextureCompressionSettings):
    task = u.AssetImportTask()
    task.filename = src_file
    task.destination_path = dst_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    AT.import_asset_tasks([task])
    tex = u.load_asset(f"{dst_dir}/{name}")
    assert tex is not None, f"Texture import failed: {src_file}"
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    if hasattr(tex, "update_resource"):
        tex.update_resource()
    tex.modify()
    assert EAL.save_loaded_asset(tex, False), f"Save texture failed: {name}"
    print(f"TEX_SAVED {dst_dir}/{name} srgb={srgb}", flush=True)
    return tex


def build_hero_material(pkg_dir: str, name: str, t_bc, t_nrm, t_orm):
    ue_path = f"{pkg_dir}/{name}"
    if EAL.does_asset_exist(ue_path):
        mat = u.load_asset(ue_path)
    else:
        mat = AT.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    assert mat is not None
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", True)
    mat.set_editor_property("two_sided", False)

    n_bc = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, -240)
    n_bc.texture = t_bc
    n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    MEL.connect_material_property(n_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)

    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 40)
    n_orm.texture = t_orm
    n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    MEL.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)

    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 320)
    n_nrm.texture = t_nrm
    n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    MEL.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    mat.modify()
    assert EAL.save_loaded_asset(mat, False), f"Save material failed: {ue_path}"
    print(f"MAT_SAVED {ue_path} skel=True static_light=True", flush=True)
    return mat


def import_static_mesh_3lod(ue_path: str, lod_files: list, mat, screen_sizes=(1.0, 0.35, 0.14)):
    dst_dir, name = ue_path.rsplit("/", 1)
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True; opt.import_as_skeletal = False
    opt.import_materials = False; opt.import_textures = False; opt.import_animations = False
    opt.override_full_name = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True; d.auto_generate_collision = False; d.remove_degenerates = False
    d.generate_lightmap_u_vs = False; d.build_nanite = False
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(lod_files[0]); task.destination_path = dst_dir; task.destination_name = name
    task.automated = True; task.replace_existing = True; task.replace_existing_settings = True; task.save = False
    task.options = opt; task.factory = u.FbxFactory()
    AT.import_asset_tasks([task])
    mesh = u.load_asset(ue_path)
    assert mesh is not None, f"StaticMesh import failed: {ue_path}"
    for j, fbx_j in enumerate(lod_files[1:], 1):
        assert SM_SUB.import_lod(mesh, j, str(fbx_j)) == j, f"LOD {j} failed: {ue_path}"
    SM_SUB.set_lod_screen_sizes(mesh, list(screen_sizes))
    for j in range(len(lod_files)):
        cfg = SM_SUB.get_lod_build_settings(mesh, j)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        cfg.set_editor_property("use_mikk_t_space", True)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("generate_lightmap_u_vs", False)
        SM_SUB.set_lod_build_settings(mesh, j, cfg)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", ns)
    for si in range(len(mesh.static_materials)):
        mesh.set_material(si, mat)
    mesh.modify()
    assert EAL.save_loaded_asset(mesh, False), f"Save SM failed: {ue_path}"
    bb = mesh.get_bounding_box()
    info = {"ue_path": ue_path, "lods": int(mesh.get_num_lods()), "tris0": int(mesh.get_num_triangles(0)),
            "min": [round(bb.min.x, 2), round(bb.min.y, 2), round(bb.min.z, 2)],
            "max": [round(bb.max.x, 2), round(bb.max.y, 2), round(bb.max.z, 2)]}
    print(f"SM_SAVED {ue_path} LODs={info['lods']} tris0={info['tris0']}", flush=True)
    return info


def import_skeletal_mesh_3lod(ue_path: str, lod_files: list, mat):
    dst_dir, name = ue_path.rsplit("/", 1)
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opt.import_mesh = True; opt.import_as_skeletal = True
    opt.import_materials = False; opt.import_textures = False; opt.import_animations = False
    opt.skeleton = SKEL_MANNY
    opt.create_physics_asset = False
    opt.override_full_name = True
    d = opt.skeletal_mesh_import_data
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(lod_files[0]); task.destination_path = dst_dir; task.destination_name = name
    task.automated = True; task.replace_existing = True; task.replace_existing_settings = True; task.save = False
    task.options = opt; task.factory = u.FbxFactory()
    AT.import_asset_tasks([task])
    sk = u.load_asset(ue_path)
    assert sk is not None, f"SkeletalMesh import failed: {ue_path}"
    assert sk.get_editor_property("skeleton") == SKEL_MANNY, "Skeleton mismatch on SK_M870_Speedloader_Hero"

    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    bs = sk_sub.get_lod_build_settings(sk, 0)
    bs.use_full_precision_u_vs = True
    bs.use_high_precision_tangent_basis = True
    bs.recompute_normals = False
    bs.recompute_tangents = True
    bs.use_mikk_t_space = True
    sk_sub.set_lod_build_settings(sk, 0, bs)

    nanite = sk.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    sk.set_editor_property("nanite_settings", nanite)

    lod_da = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
    if lod_da:
        sk.set_editor_property("lod_settings", lod_da)
    ok_lod = sk_sub.regenerate_lod(sk, 3, True, False)
    assert ok_lod, f"regenerate_lod(3) failed on {ue_path}"

    mats = [s.copy() for s in sk.get_editor_property("materials")]
    for sm in mats:
        sm.material_interface = mat
    sk.set_editor_property("materials", mats)
    sk.set_editor_property("physics_asset", None)
    sk.modify()
    assert EAL.save_loaded_asset(sk, False), f"Save SK failed: {ue_path}"
    n_lods = int(sk_sub.get_lod_count(sk))
    bb = sk.get_bounds()
    info = {
        "ue_path": ue_path,
        "skel": sk.get_editor_property("skeleton").get_path_name(),
        "lods": n_lods,
        "verts_per_lod": [int(sk_sub.get_num_verts(sk, i)) for i in range(n_lods)],
        "mat_slots": len(mats),
        "origin": [round(bb.origin.x, 2), round(bb.origin.y, 2), round(bb.origin.z, 2)],
        "extent": [round(bb.box_extent.x, 2), round(bb.box_extent.y, 2), round(bb.box_extent.z, 2)],
    }
    print(f"SK_SAVED {ue_path} LODs={info['lods']} verts={info['verts_per_lod']} slots={info['mat_slots']} bb={info['origin']}+/-{info['extent']}", flush=True)
    return info


def main():
    receipt = {"anims": [], "speedloader": {}}

    # 1. Import 6 upgraded AnimSequences (Plan B 3 sprint + Vertical thumb + COD R6 2 speedloader)
    anim_jobs = [
        ("/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_super_sprint_in",   WORK_UP / "A_M870_MW19_super_sprint_in.npz",   "super_sprint_in"),
        ("/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_super_sprint_loop", WORK_UP / "A_M870_MW19_super_sprint_loop.npz", "super_sprint_loop"),
        ("/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_super_sprint_out",  WORK_UP / "A_M870_MW19_super_sprint_out.npz",  "super_sprint_out"),
        ("/Game/Weapons/M870_MW19_20261222/Grips/A_M870_MW19_grip_vertical",          WORK_UP / "A_M870_MW19_grip_vertical.npz",     "grip_vertical"),
        ("/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_loader_normal",     WORK_UP / "A_M870_MW19_loader_normal.npz",     "loader_normal"),
        ("/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_loader_empty",      WORK_UP / "A_M870_MW19_loader_empty.npz",      "loader_empty"),
    ]
    for ue_p, npz_p, lbl in anim_jobs:
        receipt["anims"].append(import_anim_npz(ue_p, npz_p, lbl))

    # 2. Import Isolated Hero 4K PBR Speedloader Package (/Game/Weapons/M870_MW19_20261222/Speedloader/)
    sp_dir = "/Game/Weapons/M870_MW19_20261222/Speedloader"
    t_bc = import_texture(MAN["textures"]["bc"], sp_dir, "T_M870_Speedloader_BC", True, u.TextureCompressionSettings.TC_DEFAULT)
    t_nrm = import_texture(MAN["textures"]["nrm"], sp_dir, "T_M870_Speedloader_N", False, u.TextureCompressionSettings.TC_NORMALMAP)
    t_orm = import_texture(MAN["textures"]["orm"], sp_dir, "T_M870_Speedloader_ORM", False, u.TextureCompressionSettings.TC_MASKS)
    mat = build_hero_material(sp_dir, "M_M870_Speedloader_Hero", t_bc, t_nrm, t_orm)

    receipt["speedloader"]["skeletal"] = import_skeletal_mesh_3lod(
        f"{sp_dir}/SK_M870_Speedloader_Hero", [r["file"] for r in MAN["skeletal"]], mat
    )
    receipt["speedloader"]["guide"] = import_static_mesh_3lod(
        f"{sp_dir}/SM_M870_LoaderGuide_Hero", [r["file"] for r in MAN["guide"]], mat
    )
    receipt["speedloader"]["dropped"] = import_static_mesh_3lod(
        f"{sp_dir}/SM_M870_Speedloader_Dropped", [r["file"] for r in MAN["dropped"]], mat
    )

    # Confirm Super90 untouched & compare Hero vs Legacy bounding boxes + WPN_Shell alignment!
    leg_sk = u.load_asset("/Game/Weapons/Super90/Speedloader20261007/SK_Super90_LoaderProps")
    leg_gd = u.load_asset("/Game/Weapons/M870/Speedloader20261016/SM_M870_LoaderGuide")
    assert leg_sk is not None and leg_gd is not None
    l_bb = leg_sk.get_bounds()
    g_bb = leg_gd.get_bounding_box()
    print(f"LEGACY_REF SK_Super90_LoaderProps origin={[round(l_bb.origin.x,2),round(l_bb.origin.y,2),round(l_bb.origin.z,2)]} ext={[round(l_bb.box_extent.x,2),round(l_bb.box_extent.y,2),round(l_bb.box_extent.z,2)]}", flush=True)
    print(f"LEGACY_REF SM_M870_LoaderGuide min={[round(g_bb.min.x,2),round(g_bb.min.y,2),round(g_bb.min.z,2)]} max={[round(g_bb.max.x,2),round(g_bb.max.y,2),round(g_bb.max.z,2)]}", flush=True)
    print(f"HERO_GUIDE min={receipt['speedloader']['guide']['min']} max={receipt['speedloader']['guide']['max']}", flush=True)
    print(f"HERO_DROPPED min={receipt['speedloader']['dropped']['min']} max={receipt['speedloader']['dropped']['max']}", flush=True)
    # Check WPN_Shell ref bone orientation in SK_M870_MW19_Manny vs SK_M870_Speedloader_Hero
    mod_h = u.SkeletonModifier()
    hero_sk = u.load_asset(f"{sp_dir}/SK_M870_Speedloader_Hero")
    if mod_h.set_skeletal_mesh(hero_sk):
        sh_gt = mod_h.get_bone_transform("WPN_Shell", True)
        mg_gt = mod_h.get_bone_transform("WPN_SOCKET_Magazine", True)
        print(f"HERO_SK_BONES WPN_Shell pos={[round(sh_gt.translation.x,2),round(sh_gt.translation.y,2),round(sh_gt.translation.z,2)]} rot={[round(sh_gt.rotation.x,4),round(sh_gt.rotation.y,4),round(sh_gt.rotation.z,4),round(sh_gt.rotation.w,4)]} scl={[round(sh_gt.scale3d.x,2),round(sh_gt.scale3d.y,2),round(sh_gt.scale3d.z,2)]}", flush=True)
        print(f"HERO_SK_BONES WPN_SOCKET_Mag pos={[round(mg_gt.translation.x,2),round(mg_gt.translation.y,2),round(mg_gt.translation.z,2)]} rot={[round(mg_gt.rotation.x,4),round(mg_gt.rotation.y,4),round(mg_gt.rotation.z,4),round(mg_gt.rotation.w,4)]}", flush=True)

    rc_path = HERO_DIR / "ue_plan_b_import_receipt.json"
    rc_path.write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"M870_PLAN_B_UE_IMPORT_DONE receipt={rc_path}", flush=True)


if __name__ == "__main__":
    main()
