"""Pure SMPL-H neural retargeting of Colab HY-Motion `demolisher_shove_v2a_v01` & `v03` onto SK_MinerZombie_Base.

- ZERO procedural arm/leg IK overrides (preserves 100% organic clavicle, shoulder, elbow, wrist & ankle biomechanics!).
- `stance_plant = False`, `foot_lock = True`, `ground_feet = True` (preserves natural forward step lunge without freezing feet!).
- Dynamic 30-bone LeftHand finger blend (claw -> open splayed shove palm during forward push -> claw),
  RightHand maintains clean dynamite grip (`hammer`).
- Renders bright high-res Cycles 5-beat x 2-variant QA board (`shove_colab_v2_cycles_qa.png`) WITH real Helmet,
  ChestHarness, WaistRig & RightHand Dynamite mounted so shoulders/elbows/wrists/ankles can be visually audited!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\MineZombies")
import retarget_polish_blender as rpb  # noqa: E402
import retarget_colab_miner_v2 as rcm  # noqa: E402

CAND_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\ColabMotion_R1\demolisher_shove_v2a\Candidates")
OUT_ANIM_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\Exports\Animations")
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\DemolisherMiner\V1_20261205")
DEMO_PROPS_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\Props\DemolisherProps_Master.blend")
MINE_PROPS_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props\MineProps_Master.blend")


def smooth01(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def export_armature_fbx(arm, out_fbx: Path) -> None:
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )


def apply_left_shove_palm_fingers(arm, total_frames: int) -> None:
    """Smoothly splay LeftHand 15 fingers open during forward shove window (u=0.22..0.62), keep RightHand dynamite grip."""
    scene = bpy.context.scene
    for f in range(total_frames):
        scene.frame_set(f)
        u = f / max(1, total_frames - 1)
        open_a = smooth01((u - 0.16) / 0.12) * smooth01((0.68 - u) / 0.16)
        rcm.blend_30_finger_pose(arm, "Left", "claw", "open", open_a)
        rcm.apply_30_finger_pose(arm, "Right", "hammer", 1.0)
        for side in ("Left", "Right"):
            for fname in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
                for seg_i in (1, 2, 3):
                    pb = arm.pose.bones.get(f"{side}Hand{fname}{seg_i}")
                    if pb is not None:
                        pb.rotation_mode = "QUATERNION"
                        pb.keyframe_insert(data_path="rotation_quaternion", frame=f)


def mount_demolisher_props_for_qa(arm) -> None:
    def link_obj(blend_path: Path, obj_name: str):
        with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
            if obj_name in data_from.objects:
                data_to.objects = [obj_name]
        obj = bpy.data.objects.get(obj_name)
        if obj and obj.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(obj)
        return obj

    def attach_to_bone(obj, bone_name: str, world_mat_at_rest: Matrix):
        if obj is None or bone_name not in arm.data.bones:
            return
        obj.parent = arm
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        b = arm.data.bones[bone_name]
        bone_rest = arm.matrix_world @ b.matrix_local
        tail_off = Matrix.Translation((0.0, b.length, 0.0))
        obj.matrix_parent_inverse = (bone_rest @ tail_off).inverted()
        obj.matrix_basis = world_mat_at_rest

    helmet = link_obj(MINE_PROPS_BLEND, "SM_MinerHelmet")
    chest = link_obj(DEMO_PROPS_BLEND, "SM_DemolisherChestHarness")
    waist = link_obj(DEMO_PROPS_BLEND, "SM_DemolisherWaistRig")
    dyn = link_obj(DEMO_PROPS_BLEND, "SM_DemolisherDynamite")

    q_up = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-90.0)).to_matrix().to_4x4()
    if chest:
        m = Matrix.Translation(arm.data.bones["Spine01"].head_local) @ q_up @ Matrix.Diagonal((100.0, 100.0, 100.0, 1.0))
        attach_to_bone(chest, "Spine01", m)
    if waist:
        m = Matrix.Translation(arm.data.bones["Hips"].head_local) @ q_up @ Matrix.Diagonal((100.0, 100.0, 100.0, 1.0))
        attach_to_bone(waist, "Hips", m)
    if helmet:
        hd = arm.data.bones["Head"].head_local + Vector((0.0, -3.5, 11.5))
        m = Matrix.Translation(hd) @ q_up @ Matrix.Diagonal((100.0, 100.0, 100.0, 1.0))
        attach_to_bone(helmet, "Head", m)
    if dyn:
        rh = arm.data.bones["RightHand"].head_local
        rm = arm.data.bones["RightHandMiddle1"].head_local
        ri = arm.data.bones["RightHandIndex1"].head_local
        rp = arm.data.bones["RightHandPinky1"].head_local
        hx = (rm - rh).normalized()
        rad = ri - rp
        hy = (rad - hx * rad.dot(hx)).normalized()
        hz = hx.cross(hy).normalized()
        if hz.z < 0.0:
            hz = -hz
        palm = rh + hx * 7.55 + hy * 0.15 - hz * 2.85
        pz = (hy * 0.90 + hx * 0.43).normalized()
        px = (hx * 0.90 - hy * 0.43).normalized()
        py = pz.cross(px).normalized()
        rot_m = Matrix((px, py, pz)).transposed().to_4x4()
        m = Matrix.Translation(palm) @ rot_m @ Matrix.Diagonal((100.0, 100.0, 100.0, 1.0))
        attach_to_bone(dyn, "RightHand", m)


def render_qa_beats(arm, total_frames: int, fps: int, prefix: str) -> List[Path]:
    mount_demolisher_props_for_qa(arm)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 460
    scene.render.resolution_y = 520
    scene.render.image_settings.file_format = "PNG"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("QAWorld")
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.06, 0.065, 0.075, 1.0)
        bg.inputs[1].default_value = 1.0

    bpy.ops.mesh.primitive_plane_add(size=420.0, location=(0.0, -15.0, 0.0))
    fl = bpy.context.active_object
    fmat = bpy.data.materials.new("QAFloor")
    bsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.14, 0.14, 0.15, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.80
    fl.data.materials.append(fmat)

    for lname, loc, energy, col in (
        ("Key", (-180.0, -260.0, 260.0), 1700000.0, (1.0, 0.95, 0.88)),
        ("Fill", (240.0, -170.0, 180.0), 800000.0, (0.85, 0.90, 1.0)),
        ("Rim", (40.0, 220.0, 230.0), 900000.0, (1.0, 0.78, 0.58)),
    ):
        ld = bpy.data.lights.new(lname, "POINT")
        ld.energy = energy
        ld.color = col
        ld.shadow_soft_size = 38.0
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("QACam")
    cd.lens = 48.0
    co = bpy.data.objects.new("QACam", cd)
    co.location = (-225.0, -235.0, 132.0)
    direction = Vector((0.0, -18.0, 96.0)) - co.location
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(co)
    scene.camera = co

    # Auto-detect exact frame where hands reach maximum forward (-Y) thrust!
    best_f = int(round(0.38 * (total_frames - 1)))
    best_fwd = -1e9
    for f in range(total_frames):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        lh = rpb.bone_world_mat(arm, "LeftHand").translation
        rh = rpb.bone_world_mat(arm, "RightHand").translation
        fwd = -(lh.y + rh.y) * 0.5
        if fwd > best_fwd:
            best_fwd = fwd
            best_f = f

    peak_s = round(best_f / float(fps), 3)
    print(f"COLAB_SHOVE_PEAK {prefix}: frame={best_f}/{total_frames - 1} ({peak_s}s), avg_hand_fwd={best_fwd:.1f} cm", flush=True)

    beats = [
        ("00_start", 0),
        ("01_windup", max(1, best_f // 2)),
        ("02_peak", best_f),
        ("03_follow", min(total_frames - 2, best_f + int(0.22 * fps))),
        ("04_end", total_frames - 1),
    ]
    out_paths = []
    QA_DIR.mkdir(parents=True, exist_ok=True)
    for tag, fr in beats:
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        p = QA_DIR / f"_tmp_colab_{prefix}_{tag}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        out_paths.append((tag, fr, round(fr / float(fps), 2), p))
    return out_paths, best_f, peak_s


def main() -> None:
    specs = [
        {
            "clip_name": "A_Demolisher_Shove",
            "npz_path": str(CAND_DIR / "demolisher_shove_v2a_v01.npz"),
            "output_fbx": str(OUT_ANIM_DIR / "A_Demolisher_Shove.fbx"),
            "fps": 60,
            "target_duration_s": 1.40,
            "loop": False,
            "root_mode": "in_place",
            "stance_plant": False,
            "foot_lock": True,
            "ground_feet": True,
            "mirror_x": False,
            "right_grip": "hammer",
            "left_grip": "claw",
            "prefix": "v2a_v01",
        },
        {
            "clip_name": "A_Demolisher_Shove_B",
            "npz_path": str(CAND_DIR / "demolisher_shove_v2a_v03.npz"),
            "output_fbx": str(OUT_ANIM_DIR / "A_Demolisher_Shove_B.fbx"),
            "fps": 60,
            "target_duration_s": 1.40,
            "loop": False,
            "root_mode": "in_place",
            "stance_plant": False,
            "foot_lock": True,
            "ground_feet": True,
            "mirror_x": False,
            "right_grip": "hammer",
            "left_grip": "claw",
            "prefix": "v2a_v03",
        },
    ]

    summary = []
    for sp in specs:
        prefix = sp.pop("prefix")
        rep = rcm.retarget_clip(dict(sp))
        arm = bpy.data.objects["Armature"]
        total_f = int(rep["frames"])
        apply_left_shove_palm_fingers(arm, total_f)
        export_armature_fbx(arm, Path(sp["output_fbx"]))
        beats, peak_f, peak_s = render_qa_beats(arm, total_f, int(sp["fps"]), prefix)
        rep["peak_frame"] = peak_f
        rep["peak_time_s"] = peak_s
        rep["beats"] = [{"tag": t, "frame": fr, "sec": sec} for t, fr, sec, _ in beats]
        summary.append(rep)

    (QA_DIR / "shove_colab_v2_report.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("COLAB_SHOVE_V2_RETARGET_ALL_OK", flush=True)


if __name__ == "__main__":
    main()
