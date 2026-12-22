"""Build editable Blender 5.1 Master (.blend) with both R & L DW715 rigs + clean V9 bare hands + all 36 60Hz Actions,
and write Production source-asset archive + Files.json provenance manifest."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
CLIPS = WORK / "Clips"

ART_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DualDW715_MW19_20261220")
MASTER_DIR = ART_ROOT / "Master"
RECIPE_DIR = ART_ROOT / "Recipe"
REVIEWS = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\DualDW715_MW19_20261220")
MASTER_DIR.mkdir(parents=True, exist_ok=True)
RECIPE_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HERE))
import blender_scene as BS


def bake_action(rig, bone_names, side, role):
    """Create a named 60 Hz Blender Action on rig containing exact loc/quat/scale keyframes for every bone."""
    ch, sc = BS.load_clip(side, role)
    n_frames = len(ch)
    act = bpy.data.actions.new(name=f"A_DualDW715_{side.upper()}_{role}")
    act.use_fake_user = True
    rig.animation_data_create()
    rig.animation_data.action = act

    # Blender 5.1 layered action slot API compatibility: assign action & keyframe via pose bones cleanly
    if hasattr(act, "slots") and len(act.slots) == 0:
        slot = act.slots.new(id_type="OBJECT", name=rig.name)
        rig.animation_data.action_slot = slot
    elif hasattr(act, "slots") and len(act.slots) > 0:
        rig.animation_data.action_slot = act.slots[0]

    # Sample key frames directly into pose bones at 60fps
    pb_map = {bn: rig.pose.bones.get(bn) for bn in bone_names}
    active_bones = [
        (i, bn, pb_map[bn])
        for i, bn in enumerate(bone_names)
        if pb_map[bn] is not None and (i >= 88 or bn.endswith(f"_{side}") or bn in ("ik_hand_gun", f"ik_hand_{side}"))
    ]
    for f in range(n_frames):
        fr_num = f + 1
        row_c = ch[f]
        row_s = sc[f]
        for i, bn, pb in active_bones:
            pb.location = (float(row_c[i, 0]), float(row_c[i, 1]), float(row_c[i, 2]))
            pb.rotation_quaternion = (float(row_c[i, 3]), float(row_c[i, 4]), float(row_c[i, 5]), float(row_c[i, 6]))
            sv = float(row_s[i])
            pb.scale = (sv, sv, sv)
            pb.keyframe_insert("location", frame=fr_num)
            pb.keyframe_insert("rotation_quaternion", frame=fr_num)
            pb.keyframe_insert("scale", frame=fr_num)
    return act


def sha256_file(p: Path):
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def main():
    ctx = BS.build_dual_dw715_scene(res_x=1280, res_y=720, lens=18.0)
    sc = ctx["scene"]
    sc.render.fps = 60
    rig_r, rig_l = ctx["rig_r"], ctx["rig_l"]
    bnames = ctx["bone_names"]

    manifest = json.loads((WORK / "retarget_manifest.json").read_text(encoding="utf8"))
    # Bake key showcase & reload actions into editable Blender 5.1 Master (all 18 roles x 2 sides = 36 actions!)
    roles = list(manifest["r"].keys())
    for role in roles:
        bake_action(rig_r, bnames, "r", role)
        bake_action(rig_l, bnames, "l", role)
    # Leave idle active on frame 1 so opening the .blend immediately displays the symmetric dual combat stance!
    rig_r.animation_data.action = bpy.data.actions["A_DualDW715_R_idle"]
    rig_l.animation_data.action = bpy.data.actions["A_DualDW715_L_idle"]
    sc.frame_start = 1
    sc.frame_end = 120
    sc.frame_set(1)

    blend_out = MASTER_DIR / "DualDW715_MW19_V9_R1.blend"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out), compress=True)
    print(f"Saved editable Blender 5.1 Master ({len(roles)*2} baked 60Hz actions) -> {blend_out}")

    # Copy Recipe scripts & key metadata into ArtProduction archive
    for pyf in sorted(HERE.glob("*.py")):
        shutil.copy2(pyf, RECIPE_DIR / pyf.name)
    for jf in (WORK / "source.json", WORK / "optimized_grip.json", WORK / "retarget_manifest.json"):
        if jf.exists():
            shutil.copy2(jf, ART_ROOT / jf.name)

    # Build Files.json provenance manifest
    tracked = [
        blend_out,
        REVIEWS / "Index.html",
        REVIEWS / "DualDW715_MW19_FullSet_1x.mp4",
        REVIEWS / "DualDW715_MW19_SlowMo_05x.mp4",
        REVIEWS / "DW715_Grip_Closeup_Audit.jpg",
        REVIEWS / "DW715_KeyStates_1P_Audit.jpg",
    ]
    files_meta = []
    for p in tracked:
        if p.exists():
            files_meta.append(dict(
                name=p.name,
                path=str(p),
                bytes=p.stat().st_size,
                sha256=sha256_file(p),
            ))
    files_json = ART_ROOT / "Files.json"
    files_json.write_text(json.dumps(dict(
        package="DualDW715_MW19_20261220",
        status="offline_review_only",
        source_gma=r"E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma",
        source_mdl="models/weapons/cod2019/c_akimbo_357.mdl",
        target_weapon="ue_dan_wesson715",
        clips_per_side=len(roles),
        total_clips=len(roles) * 2,
        fps=60,
        audit=manifest["audit"],
        files=files_meta,
    ), indent=2, ensure_ascii=False), encoding="utf8")
    print(f"Wrote provenance manifest -> {files_json}")


if __name__ == "__main__":
    main()
