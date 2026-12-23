"""Headless UE 5.8 batch importer for QJB-201 Wave 2 R5 + All-7-Rifles Large-Drum Reload Rollout:
1. SHA-256 backup of SK_LMG201_Cover10.uasset + all 58 replaced drum AnimSequence .uassets to:
   F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201_MW19_GMod_20261222/Game_R1/Before/
   along with backup_manifest.json & one-click restore_before.ps1!
2. Re-import upgraded 11.35mm M27 belt SK_LMG201_Cover10_Wave2.fbx -> /Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10
   (preserving SK_LMG201_FeedSkeleton, all 17 exact material bindings, and 4 LODs!).
3. Import 48 mechanical Foley SoundWaves (48kHz PCM FORCE_INLINE) -> /Game/Weapons/LMG201_MW19_R5/Audio/
   + 29 60Hz AnimSequences -> /Game/Weapons/LMG201_MW19_R5/Animations/
   + 4 Foregrip Reference Poses -> /Game/Weapons/LMG201_MW19_R5/Grips/
   (BC_M4Viewmodel + finalize_authored_animation + post-save readback gate!).
4. Overwrite in-place ALL 58 upgraded R5 large-drum reload AnimSequences across all 7 other large-drum rifles:
   AKM (2), A762 (2), Saiga-12K AKM_R2 (12), M4A1 (2), HK416 (2), QBZ-191 (2), M16A2 MW19_R1 (36)
   with exact skeleton/preview-mesh preservation & post-save readback verification!
"""
from array import array
from datetime import datetime
from pathlib import Path
import ast, gc, hashlib, json, math, shutil, struct, zipfile
import unreal as u


def read_npy_bytes(buf: bytes):
    assert buf[:6] == b"\x93NUMPY", "Invalid npy magic"
    major = buf[6]
    if major == 1:
        hlen = struct.unpack("<H", buf[8:10])[0]
        off = 10
    else:
        hlen = struct.unpack("<I", buf[8:12])[0]
        off = 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode("latin1").strip())
    data = buf[off + hlen:]
    descr = hdr["descr"]
    shape = hdr["shape"]
    if descr in ("<f4", "f4"):
        arr = array("f"); arr.frombytes(data)
    elif descr in ("<f8", "f8"):
        arr = array("d"); arr.frombytes(data)
    elif descr in ("<i4", "i4"):
        arr = array("i"); arr.frombytes(data)
    elif descr in ("<i8", "i8"):
        arr = array("q"); arr.frombytes(data)
    elif descr.startswith("<U") or descr.startswith("U"):
        ch_len = int(descr.split("U")[1])
        n = 1
        for d in shape:
            n *= d
        arr = [data[i * ch_len * 4:(i + 1) * ch_len * 4].decode("utf-32-le").rstrip("\x00") for i in range(n)]
    else:
        raise RuntimeError(f"Unsupported npy descr: {descr}")
    return arr, shape


def load_npz_stdlib(path: Path) -> dict:
    out = {}
    with zipfile.ZipFile(path, "r") as zf:
        for nm in zf.namelist():
            if nm.endswith(".npy"):
                out[nm[:-4]] = read_npy_bytes(zf.read(nm))
    return out


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_DIR = PRJ / "Work" / TOOL_DIR.name
FORMAL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1")
BEFORE_DIR = FORMAL_DIR / "Before"
BEFORE_DIR.mkdir(parents=True, exist_ok=True)

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"

SK_LMG201_PATH = "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10"
SKEL_LMG201_PATH = "/Game/Weapons/LMG201/BeltFeed08/SK_LMG201_FeedSkeleton"
BARE_SKIN_PATH = "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"
MAT_BASE = "/Game/Weapons/LMG201Upgrade_20261221/Materials"

EXPECTED_SLOTS = [
    "M_LMG201_MannySkin_0", "M_LMG201_MannySkin_1", "M_LMG201_MannySkin_2",
    "M_LMG201_Receiver", "M_LMG201_HandguardBarrel", "M_LMG201_FactoryMuzzle",
    "M_LMG201_FactoryStock", "M_LMG201_FactoryRearGrip", "M_LMG201_Magazine",
    "M_LMG201_Cloth33__OldBox_Cloth", "M_LMG201_Cloth33__NewBox_Cloth",
    "M_LMG201_Cloth33__OldBelt_B53_Case", "M_LMG201_Cloth33__OldBelt_B53_Copper", "M_LMG201_Cloth33__OldBelt_B53_Link",
    "M_LMG201_Cloth33__NewBelt_B53_Case", "M_LMG201_Cloth33__NewBelt_B53_Copper", "M_LMG201_Cloth33__NewBelt_B53_Link",
]


def q_ang_deg(q1, q2) -> float:
    d = abs(q1.x * q2.x + q1.y * q2.y + q1.z * q2.z + q1.w * q2.w)
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


def ue_to_disk_uasset(ue_path: str) -> Path:
    assert ue_path.startswith("/Game/")
    rel = ue_path[len("/Game/"):].split(".")[0]
    return PRJ / "Content" / (rel + ".uasset")


def backup_assets_sha256(ue_paths: list) -> dict:
    """Back up every existing overwritten .uasset into BEFORE_DIR (mirroring Content/ relative structure)
    without ever clobbering an already-saved pre-upgrade backup!"""
    manifest_path = BEFORE_DIR / "backup_manifest.json"
    existing = json.loads(manifest_path.read_text(encoding="utf8")) if manifest_path.exists() else {"created_at": datetime.now().isoformat(), "files": {}}
    backed = 0
    for up in ue_paths:
        src = ue_to_disk_uasset(up)
        if not src.exists():
            continue
        rel = str(src.relative_to(PRJ / "Content"))
        dst = BEFORE_DIR / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            backed += 1
        if rel not in existing["files"]:
            existing["files"][rel] = {
                "ue_path": up,
                "src": str(src),
                "backup": str(dst),
                "sha256": sha256_file(dst),
                "bytes": dst.stat().st_size,
            }
    manifest_path.write_text(json.dumps(existing, indent=2), encoding="utf8")
    # Write one-click restore_before.ps1
    ps1 = [
        "# Restore pre-Wave2-R5 SK_LMG201_Cover10 + all 58 rifle drum reload .uassets",
        '$ErrorActionPreference = "Stop"',
        f'$Before = "{BEFORE_DIR}"',
        f'$Content = "{PRJ / "Content"}"',
        '$Manifest = Get-Content (Join-Path $Before "backup_manifest.json") -Raw | ConvertFrom-Json',
        'foreach ($prop in $Manifest.files.PSObject.Properties) {',
        '    $rel = $prop.Name',
        '    $src = Join-Path $Before $rel',
        '    $dst = Join-Path $Content $rel',
        '    Copy-Item -LiteralPath $src -Destination $dst -Force',
        '}',
        'Write-Host "Restored $($Manifest.files.PSObject.Properties.Count) .uasset files cleanly."',
    ]
    (BEFORE_DIR / "restore_before.ps1").write_text("\n".join(ps1) + "\n", encoding="utf8")
    print(f"BACKUP_DONE new_copied={backed} total_tracked={len(existing['files'])} -> {BEFORE_DIR}", flush=True)
    return existing


def reimport_sk_lmg201_wave2() -> dict:
    """Re-import upgraded 11.35mm M27 belt SK_LMG201_Cover10_Wave2.fbx in-place onto SK_LMG201_Cover10."""
    cv = "Interchange.FeatureFlags.Import.FBX"
    prev_ic = u.SystemLibrary.get_console_variable_int_value(cv)
    u.SystemLibrary.execute_console_command(None, f"{cv} 0")
    try:
        skel = u.load_asset(SKEL_LMG201_PATH)
        bare = u.load_asset(BARE_SKIN_PATH)
        fbx_sk = FORMAL_DIR / "SK_LMG201_Cover10_Wave2.fbx"
        assert skel is not None and bare is not None and fbx_sk.exists(), f"Missing SK prereqs: {fbx_sk}"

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

        task = u.AssetImportTask()
        task.filename = str(fbx_sk)
        task.destination_path = "/Game/Weapons/LMG201/Cover10"
        task.destination_name = "SK_LMG201_Cover10"
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = opts
        task.factory = u.FbxFactory()
        AT.import_asset_tasks([task])

        sk = u.load_asset(SK_LMG201_PATH)
        assert sk is not None and sk.skeleton == skel, "SK_LMG201_Cover10 skeleton drifted!"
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
        EAL.set_metadata_tag(sk, "LMG201_Wave2_R5", "11.35mm_M27_Belt_14Bridges_DualSideRails_V7")
        if not EAL.save_loaded_asset(sk, False):
            raise RuntimeError("Failed to save SK_LMG201_Cover10")
        print(f"SK_LMG201_WAVE2_IMPORTED slots={len(sk_mats)} lods={sk_lods}", flush=True)
        return {"path": SK_LMG201_PATH, "slots": len(sk_mats), "lods": sk_lods, "fbx": str(fbx_sk)}
    finally:
        u.SystemLibrary.execute_console_command(None, f"{cv} {prev_ic}")


def load_or_create_anim(ue_path: str, skel: u.Skeleton) -> u.AnimSequence:
    if EAL.does_asset_exist(ue_path):
        seq = u.load_asset(ue_path)
        if seq and seq.get_skeleton() == skel:
            return seq
        EAL.delete_asset(ue_path)
    pkg_dir, asset_name = ue_path.rsplit("/", 1)
    fac = u.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", skel)
    seq = AT.create_asset(asset_name, pkg_dir, u.AnimSequence, fac)
    if not seq:
        raise RuntimeError(f"Failed to create AnimSequence: {ue_path}")
    return seq


def write_anim_sequence(ue_path: str, npz_path: Path, skel: u.Skeleton, mesh: u.SkeletalMesh,
                        bc_asset, label: str, tag_key: str, check_bones: list, bone_names_override: list = None) -> dict:
    z = load_npz_stdlib(npz_path)
    pos_flat, pos_shape = z["pos"]
    rot_flat, _ = z["rot"]
    scl_flat, _ = z["scl"]
    bone_names = list(bone_names_override) if bone_names_override is not None else z["bone_names"][0]
    fps = int(round(float(z["fps"][0][0])))
    num_keys, num_bones, _ = pos_shape
    assert num_bones == len(bone_names), f"Bone count mismatch: {num_bones} vs {len(bone_names)}"

    seq = load_or_create_anim(ue_path, skel)
    seq.set_editor_property("bone_compression_settings", bc_asset)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_preview_skeletal_mesh(mesh)

    ctrl = seq.get_editor_property("controller")
    dmi = seq.get_editor_property("data_model_interface")
    cur_fr = dmi.get_frame_rate()
    cur_fps = float(cur_fr.numerator) / max(1.0, float(cur_fr.denominator))

    if abs(cur_fps - float(fps)) > 0.1 or int(dmi.get_number_of_keys()) < 2:
        existing_prime = {str(x) for x in dmi.get_bone_track_names()}
        ctrl.open_bracket(f"Prime {fps}Hz {label}", False)
        try:
            ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
            ctrl.set_number_of_frames(u.FrameNumber(2), False)
            bn0 = bone_names[0]
            if bn0 not in existing_prime:
                ctrl.add_bone_curve(bn0, False)
            ctrl.set_bone_track_keys(
                bn0,
                [u.Vector(0.0, 0.0, 0.0)] * 3,
                [u.Quat(0.0, 0.0, 0.0, 1.0)] * 3,
                [u.Vector(1.0, 1.0, 1.0)] * 3,
                False,
            )
        finally:
            ctrl.close_bracket(False)
        if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
                raise RuntimeError(f"prime finalize_authored_animation failed: {ue_path}")

    dmi = seq.get_editor_property("data_model_interface")
    existing_tracks = {str(x) for x in dmi.get_bone_track_names()}
    stride3 = num_bones * 3
    stride4 = num_bones * 4

    ctrl.open_bracket(f"{tag_key} import {label}", False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(bone_names):
            o3 = bi * 3; o4 = bi * 4
            px0, py0, pz0 = pos_flat[o3], pos_flat[o3 + 1], pos_flat[o3 + 2]
            const_p = True
            for k in range(1, num_keys):
                base = k * stride3 + o3
                if abs(pos_flat[base] - px0) > 1e-6 or abs(pos_flat[base + 1] - py0) > 1e-6 or abs(pos_flat[base + 2] - pz0) > 1e-6:
                    const_p = False; break
            pos_list = [u.Vector(px0, py0, pz0)] * num_keys if const_p else [
                u.Vector(pos_flat[k * stride3 + o3], pos_flat[k * stride3 + o3 + 1], pos_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]

            rx0, ry0, rz0, rw0 = rot_flat[o4], rot_flat[o4 + 1], rot_flat[o4 + 2], rot_flat[o4 + 3]
            const_r = True
            for k in range(1, num_keys):
                base = k * stride4 + o4
                if abs(rot_flat[base] - rx0) > 1e-6 or abs(rot_flat[base + 1] - ry0) > 1e-6 or abs(rot_flat[base + 2] - rz0) > 1e-6 or abs(rot_flat[base + 3] - rw0) > 1e-6:
                    const_r = False; break
            rot_list = [u.Quat(rx0, ry0, rz0, rw0)] * num_keys if const_r else [
                u.Quat(rot_flat[k * stride4 + o4], rot_flat[k * stride4 + o4 + 1], rot_flat[k * stride4 + o4 + 2], rot_flat[k * stride4 + o4 + 3])
                for k in range(num_keys)
            ]

            sx0, sy0, sz0 = scl_flat[o3], scl_flat[o3 + 1], scl_flat[o3 + 2]
            const_s = True
            for k in range(1, num_keys):
                base = k * stride3 + o3
                if abs(scl_flat[base] - sx0) > 1e-6 or abs(scl_flat[base + 1] - sy0) > 1e-6 or abs(scl_flat[base + 2] - sz0) > 1e-6:
                    const_s = False; break
            scl_list = [u.Vector(sx0, sy0, sz0)] * num_keys if const_s else [
                u.Vector(scl_flat[k * stride3 + o3], scl_flat[k * stride3 + o3 + 1], scl_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]

            if bn not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            if not ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False):
                raise RuntimeError(f"set_bone_track_keys failed: {ue_path} bone={bn}")
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {ue_path}")
    EAL.set_metadata_tag(seq, tag_key, f"Source=LMG201_MW19_GMod_20261222_R5; label={label}")
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"save_loaded_asset failed: {ue_path}")

    # Post-save readback verification
    dmi2 = seq.get_editor_property("data_model_interface")
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    valid_cb = [b for b in check_bones if b in bone_names]
    check_bis = [bone_names.index(b) for b in valid_cb]
    max_rot_err = 0.0
    max_pos_err = 0.0
    for s_i in (0, num_keys // 2, num_keys - 1):
        t_q = s_i / float(fps)
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, valid_cb, t_q, False, mesh)
        for p_xf, bi in zip(poses, check_bis):
            b3 = s_i * stride3 + bi * 3
            b4 = s_i * stride4 + bi * 4
            q_exp = u.Quat(rot_flat[b4], rot_flat[b4 + 1], rot_flat[b4 + 2], rot_flat[b4 + 3])
            max_rot_err = max(max_rot_err, q_ang_deg(p_xf.rotation, q_exp))
            dp = math.sqrt((p_xf.translation.x - pos_flat[b3]) ** 2 +
                           (p_xf.translation.y - pos_flat[b3 + 1]) ** 2 +
                           (p_xf.translation.z - pos_flat[b3 + 2]) ** 2)
            max_pos_err = max(max_pos_err, dp)

    expected_len = (num_keys - 1) / float(fps)
    if abs(len_after - expected_len) > 0.02 or n_after != num_keys or max_rot_err > 0.35 or max_pos_err > 0.05:
        raise RuntimeError(
            f"Readback gate failed for {ue_path}: len={len_after:.4f} (exp {expected_len:.4f}) "
            f"keys={n_after}/{num_keys} err=({max_rot_err:.4f}deg, {max_pos_err:.5f}cm)"
        )
    return dict(
        ue_path=ue_path, keys=n_after, fps=fps, play_length=round(len_after, 5),
        max_rot_err_deg=round(max_rot_err, 4), max_pos_err_cm=round(max_pos_err, 5),
    )


def import_lmg201_sounds(audio_manifest: list) -> list:
    folder = "/Game/Weapons/LMG201_MW19_R5/Audio"
    tasks = []
    for s in audio_manifest:
        t = u.AssetImportTask()
        t.filename = s["file"]
        t.destination_path = folder
        t.destination_name = Path(s["file"]).stem
        t.automated = True
        t.replace_existing = True
        t.replace_existing_settings = True
        t.save = False
        tasks.append(t)
    AT.import_asset_tasks(tasks)

    results = []
    for s in audio_manifest:
        ue_path = s["ue_path"]
        sw = u.load_asset(ue_path)
        if not sw:
            raise RuntimeError(f"SoundWave failed to import: {ue_path}")
        sw.set_editor_property("looping", False)
        sw.set_editor_property("loading_behavior", u.SoundWaveLoadingBehavior.FORCE_INLINE)
        sw.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
        EAL.set_metadata_tag(sw, "LMG201_MW19_R5", f"src={s['gma_member'][:160]}; sha={s['sha256'][:16]}")
        if not EAL.save_loaded_asset(sw, False):
            raise RuntimeError(f"Failed to save SoundWave: {ue_path}")
        dur = float(sw.get_editor_property("duration"))
        results.append(dict(ue_path=ue_path, duration=round(dur, 4), key=s["key"]))
    print(f"IMPORTED_LMG201_SOUNDS count={len(results)} -> {folder}", flush=True)
    return results


def import_mag40_sm() -> dict:
    """Import upgraded V4 40-rd Curved Magazine `SM_LMG201_Mag40_R5.fbx` -> `/Game/Weapons/LMG201_MW19_R5/Meshes/SM_LMG201_Mag40_R5`
    with exact `M_LMG201_Magazine` slot name + 4K PBR `M_LMG201_V3_Magazine40`, Non-Nanite, 3 LODs."""
    cv = "Interchange.FeatureFlags.Import.FBX"
    prev_ic = u.SystemLibrary.get_console_variable_int_value(cv)
    u.SystemLibrary.execute_console_command(None, f"{cv} 0")
    try:
        fbx_p = FORMAL_DIR / "SM_LMG201_Mag40_R5.fbx"
        assert fbx_p.exists(), f"Missing Mag40 FBX: {fbx_p}"
        mat_mag = u.load_asset(f"{MAT_BASE}/M_LMG201_V3_Magazine40")
        assert mat_mag is not None, "Missing M_LMG201_V3_Magazine40"

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_animations = False
        opts.import_materials = False
        opts.import_textures = False
        sm_data = opts.static_mesh_import_data
        sm_data.combine_meshes = True
        sm_data.auto_generate_collision = True
        sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sm_data.reorder_material_to_fbx_order = True

        task = u.AssetImportTask()
        task.filename = str(fbx_p)
        task.destination_path = "/Game/Weapons/LMG201_MW19_R5/Meshes"
        task.destination_name = "SM_LMG201_Mag40_R5"
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = opts
        task.factory = u.FbxFactory()
        AT.import_asset_tasks([task])

        sm_path = "/Game/Weapons/LMG201_MW19_R5/Meshes/SM_LMG201_Mag40_R5"
        sm = u.load_asset(sm_path)
        assert sm is not None, f"Failed to import {sm_path}"

        # Enforce Non-Nanite (1P fast-moving reload & Chaos physics drop prop)
        nanite = sm.get_editor_property("nanite_settings")
        nanite.enabled = False
        sm.set_editor_property("nanite_settings", nanite)

        # Bind exact M_LMG201_Magazine slot name + 4K PBR material
        sm_mats = list(sm.get_editor_property("static_materials"))
        assert len(sm_mats) == 1, f"Expected 1 material slot on SM_LMG201_Mag40_R5, got {len(sm_mats)}"
        sm_mats[0].material_slot_name = "M_LMG201_Magazine"
        sm_mats[0].material_interface = mat_mag
        sm.set_editor_property("static_materials", sm_mats)

        # Generate 3 clean LODs
        sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
        if sm_sub:
            lod_opts = u.StaticMeshReductionOptions()
            lod_opts.auto_compute_lod_screen_size = True
            l0 = u.StaticMeshReductionSettings(); l0.percent_triangles = 1.0; l0.screen_size = 1.0
            l1 = u.StaticMeshReductionSettings(); l1.percent_triangles = 0.50; l1.screen_size = 0.25
            l2 = u.StaticMeshReductionSettings(); l2.percent_triangles = 0.22; l2.screen_size = 0.08
            lod_opts.reduction_settings = [l0, l1, l2]
            sm_sub.set_lods_with_notification(sm, lod_opts, True)
            n_lods = int(sm_sub.get_lod_count(sm))
            n_tris = int(sm_sub.get_number_verts(sm, 0))
        else:
            n_lods = 1; n_tris = 0

        bb = sm.get_bounding_box()
        sz = bb.max - bb.min
        EAL.set_metadata_tag(sm, "LMG201_Wave2_R5", "V4_CurvedMag40_4K_PBR_WPN_SOCKET_Magazine_cm")
        if not EAL.save_loaded_asset(sm, False):
            raise RuntimeError(f"Failed to save {sm_path}")
        print(f"IMPORTED_MAG40_SM path={sm_path} tris={n_tris} lods={n_lods} size_cm=({sz.x:.2f},{sz.y:.2f},{sz.z:.2f}) slot=M_LMG201_Magazine", flush=True)
        return {"path": sm_path, "tris": n_tris, "lods": n_lods, "size_cm": [round(sz.x, 2), round(sz.y, 2), round(sz.z, 2)]}
    finally:
        u.SystemLibrary.execute_console_command(None, f"{cv} {prev_ic}")


def main():
    import sys as _sys
    skip_sk_sounds = "--skip-sk-sounds" in _sys.argv
    skip_sounds = "--skip-sounds" in _sys.argv
    only_4fixes = "--only-4fixes" in _sys.argv
    tman = json.loads((WORK_DIR / "tracks_manifest.json").read_text(encoding="utf8"))
    aman = json.loads((WORK_DIR / "audio_manifest.json").read_text(encoding="utf8"))
    dman = json.loads((WORK_DIR / "drum_rifles_manifest.json").read_text(encoding="utf8"))

    if only_4fixes:
        mag40_rec = import_mag40_sm()
        bc_asset = u.load_asset(BC_PATH)
        sk201 = u.load_asset(SK_LMG201_PATH)
        skel201 = sk201.skeleton
        bnames201 = tman["weapon"]["bone_names"]
        cb201 = [
            "hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "WPN_root",
            "LMG201_Cover", "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_bolt",
            "LMG201_Box", "New_LMG201_Box", "LMG201_Belt_00", "LMG201_Belt_05", "WPN_SOCKET_Magazine",
        ]
        target_clips = {"draw_first", "reload", "reload_empty", "reload_cloth_empty", "reload_empty_drum"}
        recs = []
        for c in tman["weapon"]["clips"]:
            if c["name"] in target_clips:
                recs.append(write_anim_sequence(
                    c["ue_path"], Path(c["file"]), skel201, sk201, bc_asset,
                    c["name"], "LMG201_MW19_R5", cb201, bone_names_override=bnames201,
                ))
        rec_4f = {
            "timestamp": datetime.now().isoformat(),
            "mag40_sm": mag40_rec,
            "updated_clips": recs,
            "max_rot_err_deg": max(r["max_rot_err_deg"] for r in recs),
            "max_pos_err_cm": max(r["max_pos_err_cm"] for r in recs),
        }
        (WORK_DIR / "ue_import_4fixes_receipt.json").write_text(json.dumps(rec_4f, indent=2), encoding="utf8")
        print(f"UE_IMPORT_4FIXES_OK mag40={mag40_rec['path']} clips={len(recs)} max_err=({rec_4f['max_rot_err_deg']}deg, {rec_4f['max_pos_err_cm']}cm)", flush=True)
        return

    # 1. SHA-256 backup BEFORE touching SK_LMG201_Cover10 or any of the 58 rifle drum AnimSequences!
    to_backup = [SK_LMG201_PATH] + [c["ue_anim_path"] for c in dman["clips"]]
    backup_assets_sha256(to_backup)

    # 2. Re-import upgraded SK_LMG201_Cover10 (11.35mm M27 belt + 14 bridges + right charging track/bolt/handle, 17 slots, 4 LODs)
    if skip_sk_sounds:
        sk_tmp = u.load_asset(SK_LMG201_PATH)
        sk_rec = {"path": SK_LMG201_PATH, "slots": len(sk_tmp.materials), "lods": int(SK_SUB.get_lod_count(sk_tmp)), "skipped_reimport": True}
        snd_recs = [{"ue_path": s["ue_path"], "key": s["key"], "skipped_reimport": True} for s in aman]
        print(f"SKIP_SK_SOUNDS verified SK slots={sk_rec['slots']} lods={sk_rec['lods']} sounds={len(snd_recs)}", flush=True)
    elif skip_sounds:
        sk_rec = reimport_sk_lmg201_wave2()
        snd_recs = [{"ue_path": s["ue_path"], "key": s["key"], "skipped_reimport": True} for s in aman]
        print(f"SKIP_SOUNDS verified SK slots={sk_rec['slots']} lods={sk_rec['lods']} sounds={len(snd_recs)}", flush=True)
    else:
        sk_rec = reimport_sk_lmg201_wave2()
        snd_recs = import_lmg201_sounds(aman)

    # 4. Import QJB-201 29 AnimSequences + 4 Foregrip Reference Poses -> /Game/Weapons/LMG201_MW19_R5/
    bc_asset = u.load_asset(BC_PATH)
    assert bc_asset is not None, f"Missing BC asset: {BC_PATH}"
    sk201 = u.load_asset(SK_LMG201_PATH)
    skel201 = sk201.skeleton
    bnames201 = tman["weapon"]["bone_names"]
    cb201 = [
        "hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "WPN_root",
        "LMG201_Cover", "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_bolt",
        "LMG201_Box", "New_LMG201_Box", "LMG201_Belt_00", "LMG201_Belt_05", "WPN_SOCKET_Magazine",
    ]
    lmg_anim_recs = []
    for c in tman["weapon"]["clips"]:
        cn = c["name"]
        ue_p = c["ue_path"]
        rec = write_anim_sequence(ue_p, Path(c["file"]), skel201, sk201, bc_asset, cn, "LMG201_MW19_R5", cb201, bone_names_override=bnames201)
        lmg_anim_recs.append(rec)
    lmg_grip_recs = []
    for g in tman["weapon"]["grips"]:
        gf = g["family"]
        ue_p = g["ue_path"]
        rec = write_anim_sequence(ue_p, Path(g["file"]), skel201, sk201, bc_asset, f"grip_{gf}", "LMG201_MW19_R5", cb201, bone_names_override=bnames201)
        lmg_grip_recs.append(rec)
    print(f"IMPORTED_LMG201_ANIMS clips={len(lmg_anim_recs)} grips={len(lmg_grip_recs)}", flush=True)

    # 5. Overwrite ALL 58 upgraded R5 large-drum reload AnimSequences across all 7 other drum rifles!
    mesh_cache = {}
    cb_rifle = ["hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "WPN_root", "WPN_SOCKET_Magazine", "WPN_bolt"]
    rifle_recs = []
    for idx_c, c in enumerate(dman["clips"]):
        mp = c["ue_mesh_path"].split(".")[0]
        if mp not in mesh_cache:
            sk_r = u.load_asset(mp)
            assert sk_r is not None, f"Missing rifle SK: {mp}"
            mesh_cache[mp] = (sk_r, sk_r.skeleton)
        sk_r, skel_r = mesh_cache[mp]
        rec = write_anim_sequence(
            c["ue_anim_path"], Path(c["npz"]), skel_r, sk_r, bc_asset,
            f"{c['label']}_{c['clip']}", "DrumR5_Rollout_20261222", cb_rifle,
        )
        rifle_recs.append(rec)
        if (idx_c + 1) % 10 == 0 or idx_c + 1 == len(dman["clips"]):
            print(f"  DRUM_RIFLES_PROGRESS {idx_c + 1}/{len(dman['clips'])}", flush=True)
            gc.collect()

    receipt = {
        "timestamp": datetime.now().isoformat(),
        "sk_lmg201": sk_rec,
        "lmg201_sounds": len(snd_recs),
        "lmg201_clips": len(lmg_anim_recs),
        "lmg201_grips": len(lmg_grip_recs),
        "other_rifle_drum_clips": len(rifle_recs),
        "max_rot_err_deg": max(r["max_rot_err_deg"] for r in (lmg_anim_recs + lmg_grip_recs + rifle_recs)),
        "max_pos_err_cm": max(r["max_pos_err_cm"] for r in (lmg_anim_recs + lmg_grip_recs + rifle_recs)),
        "details": {
            "lmg201_clips": lmg_anim_recs,
            "lmg201_grips": lmg_grip_recs,
            "other_rifle_drum_clips": rifle_recs,
            "lmg201_sounds": snd_recs,
        },
    }
    rec_text = json.dumps(receipt, indent=2)
    (WORK_DIR / "ue_import_receipt.json").write_text(rec_text, encoding="utf8")
    (FORMAL_DIR / "ue_import_receipt.json").write_text(rec_text, encoding="utf8")
    print(f"UE_BATCH_IMPORT_ALL_OK sounds={len(snd_recs)} lmg_clips={len(lmg_anim_recs)}+{len(lmg_grip_recs)} "
          f"other_rifles={len(rifle_recs)} max_err=({receipt['max_rot_err_deg']}deg, {receipt['max_pos_err_cm']}cm)", flush=True)


if __name__ == "__main__":
    main()
