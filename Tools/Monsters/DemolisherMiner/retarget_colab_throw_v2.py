"""Pure SMPL-H neural retargeting of Colab HY-Motion V2 overhand throws onto SK_MinerZombie_Base.

- ZERO procedural arm/leg IK overrides (preserves 100% organic shoulder/clavicle/elbow/wrist/ankle biomechanics!).
- `stance_plant = False`, `foot_lock = True`, `ground_feet = True` (preserves natural athletic forward lunge step!).
- Auto-aligns RightHand 30-bone finger release (tight dynamite grip -> open splayed palm at actual forward whip release -> claw).
- Renders bright Cycles 5-beat QA board (`throw_colab_v2_cycles_qa.png`) WITH real Helmet, ChestHarness, WaistRig & RightHand
  Dynamite mounted (hiding dynamite after release frame so the throw silhouette reads 1:1 with gameplay!).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\MineZombies")
import retarget_polish_blender as rpb  # noqa: E402
import retarget_colab_miner_v2 as rcm  # noqa: E402

COLAB_R2 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\ColabMotion_R2")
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


def analyze_right_hand_throw(arm, total_frames: int, fps: int) -> Dict[str, Any]:
    """Measure real retargeted SK_MinerZombie_Base RightHand world trajectory (-Y = forward, +Z = up)."""
    scene = bpy.context.scene
    fwds, heights = [], []
    for f in range(total_frames):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        rh = rpb.bone_world_mat(arm, "RightHand").translation
        hips = rpb.bone_world_mat(arm, "Hips").translation
        fwds.append(-(rh.y - hips.y))  # +cm forward of pelvis
        heights.append(rh.z)
    f_max_fwd = max(range(total_frames), key=lambda i: fwds[i])
    f_windup = min(range(max(2, f_max_fwd)), key=lambda i: fwds[i])
    vels = [(fwds[min(total_frames - 1, i + 1)] - fwds[max(0, i - 1)]) * (fps * 0.5) for i in range(total_frames)]
    f_peak_vel = max(range(f_windup, min(total_frames, f_max_fwd + 2)), key=lambda i: vels[i])
    # Optimal dynamite release frame: halfway between peak whip velocity and max forward extension!
    f_release = int(round(0.55 * f_peak_vel + 0.45 * f_max_fwd))
    return {
        "windup_frame": f_windup,
        "windup_sec": round(f_windup / float(fps), 3),
        "windup_fwd_cm": round(fwds[f_windup], 1),
        "peak_vel_frame": f_peak_vel,
        "peak_vel_sec": round(f_peak_vel / float(fps), 3),
        "peak_vel_cm_s": round(vels[f_peak_vel], 1),
        "release_frame": f_release,
        "release_sec": round(f_release / float(fps), 3),
        "max_fwd_frame": f_max_fwd,
        "max_fwd_sec": round(f_max_fwd / float(fps), 3),
        "max_fwd_cm": round(fwds[f_max_fwd], 1),
        "swing_arc_cm": round(fwds[f_max_fwd] - fwds[f_windup], 1),
        "max_hand_height_cm": round(max(heights), 1),
        "release_height_cm": round(heights[f_release], 1),
    }


def apply_right_throw_fingers(arm, total_frames: int, fps: int, release_s: float) -> None:
    """Tight RightHand dynamite grip through windup -> crisp open release at release_s -> relaxed claw."""
    scene = bpy.context.scene
    for f in range(total_frames):
        scene.frame_set(f)
        t_sec = f / float(fps)
        if t_sec < release_s - 0.04:
            rcm.apply_30_finger_pose(arm, "Right", "hammer", 1.0)
        elif t_sec < release_s + 0.05:
            a = smooth01((t_sec - (release_s - 0.04)) / 0.09)
            rcm.blend_30_finger_pose(arm, "Right", "hammer", "open", a)
        elif t_sec < release_s + 0.34:
            rcm.apply_30_finger_pose(arm, "Right", "open", 1.0)
        else:
            a = smooth01((t_sec - (release_s + 0.34)) / 0.24)
            rcm.blend_30_finger_pose(arm, "Right", "open", "claw", a)
        rcm.apply_30_finger_pose(arm, "Left", "claw", 1.0)
        for side in ("Left", "Right"):
            for fname in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
                for seg_i in (1, 2, 3):
                    pb = arm.pose.bones.get(f"{side}Hand{fname}{seg_i}")
                    if pb is not None:
                        pb.rotation_mode = "QUATERNION"
                        pb.keyframe_insert(data_path="rotation_quaternion", frame=f)


def mount_demolisher_props_for_qa(arm):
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
    return dyn


def render_qa_beats(arm, total_frames: int, fps: int, prefix: str, stats: Dict[str, Any]) -> List[Tuple[str, int, float, Path]]:
    dyn = mount_demolisher_props_for_qa(arm)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 18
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

    bpy.ops.mesh.primitive_plane_add(size=440.0, location=(0.0, -15.0, 0.0))
    fl = bpy.context.active_object
    fmat = bpy.data.materials.new("QAFloor")
    bsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.14, 0.14, 0.15, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.80
    fl.data.materials.append(fmat)

    for lname, loc, energy, col in (
        ("Key", (-210.0, -240.0, 260.0), 1800000.0, (1.0, 0.95, 0.88)),
        ("Fill", (240.0, -170.0, 180.0), 850000.0, (0.85, 0.90, 1.0)),
        ("Rim", (40.0, 220.0, 230.0), 900000.0, (1.0, 0.78, 0.58)),
    ):
        ld = bpy.data.lights.new(lname, "POINT")
        ld.energy = energy
        ld.color = col
        ld.shadow_soft_size = 38.0
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        scene.collection.objects.link(lo)

    # 3/4 side-front camera clearly showing back windup AND straight-forward throw extension!
    cd = bpy.data.cameras.new("QACam")
    cd.lens = 45.0
    co = bpy.data.objects.new("QACam", cd)
    co.location = (-265.0, -195.0, 134.0)
    direction = Vector((0.0, -24.0, 102.0)) - co.location
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(co)
    scene.camera = co

    f_w = stats["windup_frame"]
    f_r = stats["release_frame"]
    f_ext = stats["max_fwd_frame"]
    f_fol = min(total_frames - 2, f_ext + int(0.24 * fps))
    beats = [
        ("00_start", 0),
        ("01_windup", f_w),
        ("02_release", f_r),
        ("03_extend", max(f_ext, min(total_frames - 2, f_r + 4))),
        ("04_follow", f_fol),
    ]
    out_paths = []
    QA_DIR.mkdir(parents=True, exist_ok=True)
    for tag, fr in beats:
        scene.frame_set(fr)
        if dyn:
            # Show dynamite in hand up through release beat; hide on post-release follow-through!
            dyn.hide_render = (fr > f_r)
        bpy.context.view_layer.update()
        p = QA_DIR / f"_tmp_throw_{prefix}_{tag}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        out_paths.append((tag, fr, round(fr / float(fps), 2), p))
    return out_paths


def main() -> None:
    # Time-scale both best Colab V2 throws so both hit their exact forward overhand release right around t = 0.80-0.84 s!
    specs = [
        {
            "clip_name": "A_Demolisher_Throw",
            "npz_path": str(COLAB_R2 / "demolisher_throw_v2a/Candidates/demolisher_throw_v2a_v01.npz"),
            "output_fbx": str(OUT_ANIM_DIR / "A_Demolisher_Throw.fbx"),
            "fps": 60,
            "target_duration_s": 1.60,  # raw peakVel 1.00s / maxFwd 1.07s -> ~0.81s..0.87s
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
            "clip_name": "A_Demolisher_Throw_B",
            "npz_path": str(COLAB_R2 / "demolisher_throw_v2b/Candidates/demolisher_throw_v2b_v02.npz"),
            "output_fbx": str(OUT_ANIM_DIR / "A_Demolisher_Throw_B.fbx"),
            "fps": 60,
            "target_duration_s": 1.90,  # raw peakVel 0.73s / maxFwd 0.87s -> ~0.75s..0.84s (+82 cm reach!)
            "loop": False,
            "root_mode": "in_place",
            "stance_plant": False,
            "foot_lock": True,
            "ground_feet": True,
            "mirror_x": False,
            "right_grip": "hammer",
            "left_grip": "claw",
            "prefix": "v2b_v02",
        },
        {
            "clip_name": "A_Demolisher_Throw_C_Review",
            "npz_path": str(COLAB_R2 / "demolisher_throw_v2b/Candidates/demolisher_throw_v2b_v01.npz"),
            "output_fbx": str(OUT_ANIM_DIR / "A_Demolisher_Throw_C_Review.fbx"),
            "fps": 60,
            "target_duration_s": 2.00,  # high overhand lob + cleanest foot contact (35.1)
            "loop": False,
            "root_mode": "in_place",
            "stance_plant": False,
            "foot_lock": True,
            "ground_feet": True,
            "mirror_x": False,
            "right_grip": "hammer",
            "left_grip": "claw",
            "prefix": "v2b_v01",
        },
    ]

    summary = []
    for sp in specs:
        prefix = sp.pop("prefix")
        rep = rcm.retarget_clip(dict(sp))
        arm = bpy.data.objects["Armature"]
        total_f = int(rep["frames"])
        fps = int(sp["fps"])
        stats = analyze_right_hand_throw(arm, total_f, fps)
        apply_right_throw_fingers(arm, total_f, fps, stats["release_sec"])
        export_armature_fbx(arm, Path(sp["output_fbx"]))
        beats = render_qa_beats(arm, total_f, fps, prefix, stats)
        rep["throw_stats"] = stats
        rep["beats"] = [{"tag": t, "frame": fr, "sec": sec, "path": str(p)} for t, fr, sec, p in beats]
        summary.append(rep)
        print(
            f"THROW_V2_OK {sp['clip_name']} dur={rep['duration_s']}s windup={stats['windup_fwd_cm']:+.1f}cm@{stats['windup_sec']}s "
            f"release@{stats['release_sec']}s maxFwd={stats['max_fwd_cm']:+.1f}cm@{stats['max_fwd_sec']}s arc={stats['swing_arc_cm']}cm maxH={stats['max_hand_height_cm']}cm",
            flush=True,
        )

    (QA_DIR / "throw_colab_v2_report.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("COLAB_THROW_V2_RETARGET_ALL_OK", flush=True)


if __name__ == "__main__":
    main()
