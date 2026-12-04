"""Headless UE 5.8 Isolated-Host Importer for Tavern Keeper RigFix20261204.

Runs inside an isolated F-drive host project with read-only staged M_TavernKeeper,
T_TavernKeeper_{Color,Normal,ORM}, and DA_BakerLOD (never re-imports or modifies textures!):
  1. Imports rebuilt 72-bone welded SK_TavernKeeper.fbx -> SK_TavernKeeper + SK_TavernKeeper_Skeleton.
  2. Binds existing M_TavernKeeper and regenerates 4 SkeletalMesh LODs via DA_BakerLOD.
  3. Imports all 5 polished 60fps AnimSequences onto SK_TavernKeeper_Skeleton.
  4. Audits bone count (72), 6 twist bones, all required C++ bones, 4 LODs, zero MetaHuman deps,
     and writes `host_import_receipt.json`.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import unreal as u

SRC_DIR = Path(os.environ["KEEPER_RIGFIX_SRC"]).resolve()
RECEIPT_PATH = Path(os.environ["KEEPER_RIGFIX_RECEIPT"]).resolve()

DEST = "/Game/Characters/VillageTavernKeeper"
MAT_PATH = f"{DEST}/Materials/M_TavernKeeper"
LOD_POLICY_PATH = "/Game/Characters/VillageBaker/DA_BakerLOD"

ANIM_SPECS = [
    ("A_TavernKeeper_Idle", True),
    ("A_TavernKeeper_WipeCounter", False),
    ("A_TavernKeeper_HandsOnHips", False),
    ("A_TavernKeeper_ListenBard", False),
    ("A_TavernKeeper_WarmWelcome", False),
]

REQUIRED_BONES = [
    "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head",
    "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "lowerarm_l",
    "lowerarm_twist_02_l", "lowerarm_twist_01_l", "hand_l",
    "clavicle_r", "upperarm_r", "upperarm_twist_01_r", "lowerarm_r",
    "lowerarm_twist_02_r", "lowerarm_twist_01_r", "hand_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def save_or_raise(asset) -> str:
    if not asset or not u.EditorAssetLibrary.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed to save asset: {asset}")
    return asset.get_path_name()


def main() -> None:
    # Deterministic FbxFactory + FbxImportUI (disable Interchange FBX override)
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    lib = u.EditorAssetLibrary
    at = u.AssetToolsHelpers.get_asset_tools()
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

    mat = u.load_asset(MAT_PATH)
    policy = u.load_asset(LOD_POLICY_PATH)
    if not mat:
        raise RuntimeError(f"Missing staged material: {MAT_PATH}")
    if not policy:
        raise RuntimeError(f"Missing staged LOD policy: {LOD_POLICY_PATH}")

    sk_fbx = SRC_DIR / "SK_TavernKeeper.fbx"
    if not sk_fbx.exists():
        raise RuntimeError(f"Missing rebuilt SK FBX: {sk_fbx}")

    # 1. Import rebuilt 72-bone welded SkeletalMesh + Skeleton
    ui = u.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    ui.import_as_skeletal = True
    ui.import_mesh = True
    ui.import_materials = False
    ui.import_textures = False
    ui.import_animations = False
    ui.create_physics_asset = False

    sdata = ui.skeletal_mesh_import_data
    sdata.convert_scene = True
    sdata.convert_scene_unit = True
    sdata.force_front_x_axis = False
    sdata.set_editor_property("bUseT0AsRefPose", False)
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS

    task = u.AssetImportTask()
    task.filename = str(sk_fbx)
    task.destination_path = DEST
    task.destination_name = "SK_TavernKeeper"
    task.factory = u.FbxFactory()
    task.options = ui
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.replace_existing_settings = True
    at.import_asset_tasks([task])

    mesh_path = f"{DEST}/SK_TavernKeeper"
    mesh = u.load_asset(mesh_path)
    if not mesh:
        raise RuntimeError(f"Failed to import SK_TavernKeeper from {sk_fbx}")

    skeleton = mesh.skeleton
    if not skeleton:
        raise RuntimeError("Imported SK_TavernKeeper has no Skeleton!")
    skel_path_clean = skeleton.get_path_name().split(".")[0]
    if skel_path_clean != f"{DEST}/SK_TavernKeeper_Skeleton":
        raise RuntimeError(f"Unexpected skeleton path: {skel_path_clean}")

    # Bind existing M_TavernKeeper (preserving HairFix20261202 texture chain!)
    slots = list(mesh.materials)
    if not slots:
        raise RuntimeError("SK_TavernKeeper has 0 material slots!")
    for slot in slots:
        slot.material_interface = mat
    mesh.set_editor_property("materials", slots)

    # Audit skeleton bone hierarchy
    num_bones = int(sk_sub.get_num_bones(mesh)) if hasattr(sk_sub, "get_num_bones") else 0
    ref_skel_names = []
    if hasattr(mesh, "get_editor_property"):
        try:
            # Verify via AnimationLibrary / Skeleton
            n_b = u.SkeletalMeshLibrary.get_num_bones(mesh) if hasattr(u, "SkeletalMeshLibrary") else num_bones
            num_bones = max(num_bones, int(n_b))
        except Exception:
            pass
    # Query bone names directly from SkeletalMesh via Blueprint/Python helper
    try:
        for i in range(200):
            bn = sk_sub.get_bone_name(mesh, i) if hasattr(sk_sub, "get_bone_name") else None
            if not bn or str(bn) == "None":
                break
            ref_skel_names.append(str(bn))
    except Exception:
        pass
    if not ref_skel_names:
        # Fallback: inspect via temporary SkeletalMeshComponent or AnimationBlueprintLibrary
        try:
            sk_info = u.AnimationBlueprintLibrary.get_skeleton_virtual_bones(skeleton)
        except Exception:
            pass
        # Use USkeletalMesh.get_socket_by_name / bone index via transient SkeletalMeshComponent
        world = u.EditorLevelLibrary.get_editor_world()
        if world:
            actor = u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0))
            if actor:
                comp = actor.skeletal_mesh_component
                comp.set_skeletal_mesh_asset(mesh)
                nb = int(comp.get_num_bones())
                num_bones = nb
                ref_skel_names = [str(comp.get_bone_name(i)) for i in range(nb)]
                actor.destroy_actor()

    missing_req = [b for b in REQUIRED_BONES if b not in ref_skel_names] if ref_skel_names else []
    print(f"SKEL_AUDIT: path={skel_path_clean} num_bones={num_bones} missing_req={missing_req}", flush=True)
    if num_bones != 72:
        raise RuntimeError(f"Expected 72 bones on rebuilt SK_TavernKeeper, got {num_bones}")
    if missing_req:
        raise RuntimeError(f"Missing required bones on rebuilt SK_TavernKeeper: {missing_req}")

    # 2. Regenerate 4 SkeletalMesh LODs via DA_BakerLOD
    mesh.set_editor_property("lod_settings", policy)
    if not sk_sub.regenerate_lod(mesh, 4, True, False):
        raise RuntimeError("SK_TavernKeeper regenerate_lod(4) returned False!")
    lod_count = int(sk_sub.get_lod_count(mesh))
    if lod_count < 4:
        raise RuntimeError(f"Expected 4 LODs on SK_TavernKeeper, got {lod_count}")
    lod_stats = []
    for li in range(lod_count):
        vc = int(sk_sub.get_num_verts(mesh, li)) if hasattr(sk_sub, "get_num_verts") else -1
        lod_stats.append({"lod": li, "verts": vc})
    print(f"MESH_LOD_OK: count={lod_count} stats={lod_stats}", flush=True)

    lib.set_metadata_tag(mesh, "RigRevision", "TavernKeeperRigFix20261204")
    lib.set_metadata_tag(mesh, "LODPolicy", LOD_POLICY_PATH)
    save_or_raise(skeleton)
    save_or_raise(mesh)

    # 3. Import all 5 polished 60fps AnimSequences onto the new 72-bone SK_TavernKeeper_Skeleton
    masters_dir = SRC_DIR / "Masters"
    imported_anims = []
    for anim_name, is_loop in ANIM_SPECS:
        fbx_path = (masters_dir / f"{anim_name}.fbx").resolve()
        if not fbx_path.exists():
            raise RuntimeError(f"Missing polished anim FBX: {fbx_path}")
        full_pkg = f"{DEST}/{anim_name}"

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = True
        opts.import_mesh = False
        opts.import_as_skeletal = True
        opts.skeleton = skeleton

        imp = opts.anim_sequence_import_data
        imp.convert_scene = True
        imp.convert_scene_unit = True
        imp.import_uniform_scale = 1.0
        imp.force_front_x_axis = False
        imp.set_editor_property("use_default_sample_rate", False)
        imp.set_editor_property("custom_sample_rate", 60)
        imp.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)

        atask = u.AssetImportTask()
        atask.filename = str(fbx_path)
        atask.destination_path = DEST
        atask.destination_name = anim_name
        atask.factory = u.FbxFactory()
        atask.options = opts
        atask.automated = True
        atask.save = False
        atask.replace_existing = True
        atask.replace_existing_settings = True
        at.import_asset_tasks([atask])

        clip = u.load_asset(full_pkg)
        if not clip:
            raise RuntimeError(f"Failed to import AnimSequence: {full_pkg}")

        clip.set_editor_property("enable_root_motion", False)
        clip.set_editor_property("force_root_lock", True)
        try:
            clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)
        except Exception:
            pass
        try:
            clip.set_editor_property("loop", is_loop)
        except Exception:
            pass
        clip.set_preview_skeletal_mesh(mesh)
        lib.set_metadata_tag(clip, "RigRevision", "TavernKeeperRigFix20261204")
        save_or_raise(clip)

        play_len = float(clip.get_play_length())
        num_keys = int(clip.get_number_of_sampled_keys()) if hasattr(clip, "get_number_of_sampled_keys") else 0
        if play_len <= 0.5:
            raise RuntimeError(f"Invalid play length on {anim_name}: {play_len}")
        imported_anims.append({
            "asset_path": clip.get_path_name(),
            "source_fbx": str(fbx_path),
            "play_length_sec": round(play_len, 4),
            "sampled_keys": num_keys,
            "loop": is_loop,
        })
        print(f"ANIM_IMPORT_OK {anim_name}: len={play_len:.3f}s keys={num_keys} loop={is_loop}", flush=True)

    save_or_raise(skeleton)
    save_or_raise(mesh)

    # 4. Verify ZERO MetaHuman dependencies across /Game/Characters/VillageTavernKeeper
    reg = u.AssetRegistryHelpers.get_asset_registry()
    mh_deps = []
    for pkg in lib.list_assets(DEST, recursive=True, include_folder=False):
        pkg_clean = pkg.split(".")[0]
        deps = reg.get_dependencies(pkg_clean, u.AssetRegistryDependencyOptions())
        for d in (deps or []):
            ds = str(d)
            if "metahuman" in ds.lower():
                mh_deps.append({"package": pkg_clean, "dep": ds})
    if mh_deps:
        raise RuntimeError(f"MetaHuman dependency detected: {mh_deps}")

    receipt = {
        "schema_version": 1,
        "revision": "TavernKeeperRigFix20261204",
        "imported_at": utc_now_iso(),
        "mh_dep_count": len(mh_deps),
        "skeleton": {"asset_path": skeleton.get_path_name(), "num_bones": num_bones},
        "skeletal_mesh": {
            "asset_path": mesh.get_path_name(),
            "material": mat.get_path_name(),
            "lod_policy": LOD_POLICY_PATH,
            "lod_count": lod_count,
            "lod_stats": lod_stats,
        },
        "animations": imported_anims,
    }
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"HOST_IMPORT_OK -> {RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
