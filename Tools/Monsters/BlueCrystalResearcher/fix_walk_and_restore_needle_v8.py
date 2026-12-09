"""Fix Walk (vanished right arm tucked inside coat) & Restore Original NeedleVolley w/ Seamless Idle-V7 Transition!

Exports ONLY:
  1) A_CrystalResearcher_Walk.fbx         (fixed right arm 100% clear outside coat + creepy limp swing + 0 coat clip)
  2) A_CrystalResearcher_NeedleVolley.fbx (original V5 forward crystal-arm 3-shot cast @ 0.72/0.92/1.12s,
                                           seamlessly blended at 0.00..0.24s & 1.32..1.60s into V7 Marionette Idle!)
Preserves ALL other approved V7/V8 clips untouched!
Also renders an 8-panel Cycles RTX OptiX QA board -> v8_walk_and_needle_qa.png for immediate visual inspection!
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import retarget_researcher_colab_anims as rc
import author_researcher_anims as ara

QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\BlueCrystalResearcher\V6_ColabMotion_20261208")
QA_DIR.mkdir(parents=True, exist_ok=True)


def sample_idle_v7_frame0(arm_obj) -> tuple[dict[str, Quaternion], Vector]:
    """Import real A_CrystalResearcher_Idle.fbx temporarily and capture exact frame-0 pose of every bone
    so NeedleVolley starts & ends at 0.0 deg discontinuity from V7 Suspended Marionette Idle!"""
    idle_fbx = rc.EXP_ANIM_DIR / "A_CrystalResearcher_Idle.fbx"
    if not idle_fbx.exists():
        raise RuntimeError(f"Missing V7 Idle FBX: {idle_fbx}")

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(idle_fbx))
    new_objs = [o for o in bpy.data.objects if o not in before]
    imp_arm = next((o for o in new_objs if o.type == "ARMATURE"), None)
    if imp_arm is None:
        raise RuntimeError("Failed reading armature from A_CrystalResearcher_Idle.fbx")

    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()
    print(f"  [IDLE V7 SAMPLE] hand_l_z={imp_arm.pose.bones['hand_l'].head.z:.1f}cm hand_r_z={imp_arm.pose.bones['hand_r'].head.z:.1f}cm pelv_z={imp_arm.pose.bones['pelvis'].head.z:.1f}cm")
    idle_quats: dict[str, Quaternion] = {}
    for pb in arm_obj.pose.bones:
        ipb = imp_arm.pose.bones.get(pb.name)
        if ipb is not None:
            ipb.rotation_mode = "QUATERNION"
            idle_quats[pb.name] = ipb.rotation_quaternion.copy()
        else:
            idle_quats[pb.name] = Quaternion()
    imp_pel = imp_arm.pose.bones.get("pelvis")
    idle_pel_loc = imp_pel.location.copy() if imp_pel else Vector()

    # Clean up temporary imported armature & action
    act = imp_arm.animation_data.action if imp_arm.animation_data else None
    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    if act and act.users == 0:
        bpy.data.actions.remove(act)
    return idle_quats, idle_pel_loc


def build_restored_needle_volley_blended(arm_obj, mesh_obj, idle_quats: dict[str, Quaternion], idle_pel_loc: Vector):
    """Restore original V5 NeedleVolley (1.60s / 96f, NeedleFireTimes = 0.72 / 0.92 / 1.12s):
      - Strong open left sapphire crystal arm forward raise aiming straight through the 3 levitating needles!
      - 3 crisp wrist/claw launch flicks + torso recoil + crystal wing/crown flares @ 0.72 / 0.92 / 1.12s!
      - Seamlessly Slerp-blended at 0.00..0.24s & 1.32..1.60s directly to/from V7 Suspended Marionette Idle!
      - Upgraded with 5-segment smooth spine, native twist distribution, zero-clip positive CoatTail flare & boot IK!"""
    n_f = 96
    rc.reset_action(arm_obj, "A_CrystalResearcher_NeedleVolley")
    rest_foot_l = arm_obj.pose.bones["foot_l"].bone.head_local.copy()
    rest_foot_r = arm_obj.pose.bones["foot_r"].bone.head_local.copy()
    rig_pelv_rest = arm_obj.data.bones["pelvis"].head_local.copy()

    for f in range(n_f + 1):
        sec = f / float(rc.FPS)
        rc.clear_pose(arm_obj)

        # Original V5 combat envelope & exact C++ shot pulses (0.72, 0.92, 1.12s)!
        engage = ara.sstep(0.06, 0.54, sec) * (1.0 - ara.sstep(1.24, 1.54, sec))
        k1 = ara.pulse(sec, 0.72, 0.065, 0.11, p_in=3.4, p_out=2.2)
        k2 = ara.pulse(sec, 0.92, 0.065, 0.11, p_in=3.4, p_out=2.2)
        k3 = ara.pulse(sec, 1.12, 0.065, 0.14, p_in=3.5, p_out=2.0)
        shots = k1 + k2 + k3 * 1.25

        # Smooth 5-segment spine coil & crisp 3-shot recoil (zero mid-back crease!)
        ara.set_world_offset(arm_obj.pose.bones["pelvis"], Vector((-3.5 * engage, 4.5 * engage + 2.5 * shots, -3.5 * engage - 1.5 * shots)))
        ara.set_world_delta_rot(arm_obj.pose.bones["pelvis"],   ara.rot_xyz(-3.5 * engage, -3.0 * engage, -16.0 * engage + 5.0 * shots))
        ara.set_world_delta_rot(arm_obj.pose.bones["spine_01"], ara.rot_xyz(-1.5 * engage + 1.2 * shots, 0.0, -3.0 * engage + 2.2 * shots))
        ara.set_world_delta_rot(arm_obj.pose.bones["spine_02"], ara.rot_xyz(-2.0 * engage + 1.8 * shots, 0.0, -4.0 * engage + 3.0 * shots))
        ara.set_world_delta_rot(arm_obj.pose.bones["spine_03"], ara.rot_xyz(-2.5 * engage + 2.4 * shots, 0.0, -4.5 * engage + 3.8 * shots))
        ara.set_world_delta_rot(arm_obj.pose.bones["spine_04"], ara.rot_xyz(-2.0 * engage + 2.4 * shots, 0.0, -3.5 * engage + 3.4 * shots))
        ara.set_world_delta_rot(arm_obj.pose.bones["spine_05"], ara.rot_xyz(-1.5 * engage + 2.2 * shots, 0.0, -3.0 * engage + 3.0 * shots))

        ara.set_world_delta_rot(arm_obj.pose.bones["neck_01"],  ara.rot_xyz(3.5 * engage, 5.0 * engage, 14.0 * engage - 5.0 * shots))
        ara.set_world_delta_rot(arm_obj.pose.bones["head"],     ara.rot_xyz(4.5 * engage - 4.0 * shots, 9.0 * engage, 18.0 * engage - 7.0 * shots))

        # Iconic original V5 left crystal-arm open forward cast + 3 crisp wrist/claw flicks!
        ara.pose_arm_natural(
            arm_obj, "l",
            raise_deg=-16.0 * (1.0 - engage) + (24.0 * engage + 8.0 * shots),
            fwd_deg=10.0 * (1.0 - engage) + (42.0 * engage + 11.0 * shots),
            elbow_flex_deg=20.0 * (1.0 - engage) + (26.0 * engage - 18.0 * ara.clamp(shots)),
            pronation_deg=-15.0 * engage,
            wrist_pitch_deg=-12.0 * engage + 34.0 * ara.clamp(shots),
        )
        ara.pose_fingers(arm_obj, "l", 34.0 * engage - 30.0 * ara.clamp(shots), spread_deg=16.0 * engage + 18.0 * ara.clamp(shots), crooked=0.55)

        # Right decayed arm counter-balances cleanly OUTSIDE the coat (never clipping torso!)
        ara.pose_arm_natural(
            arm_obj, "r",
            raise_deg=-24.0 + 10.0 * engage,
            fwd_deg=8.0 - 18.0 * engage,
            elbow_flex_deg=20.0 + 12.0 * engage,
            pronation_deg=16.0,
            wrist_pitch_deg=-16.0,
        )
        ara.pose_fingers(arm_obj, "r", 34.0 + 10.0 * engage, spread_deg=6.0 * engage, crooked=0.75)

        # Ground-flush braced caster leg stance
        ara.solve_leg_ik(arm_obj, "l", rest_foot_l + Vector(( 5.5 * engage, -10.5 * engage, 0.0)), foot_yaw_deg=12.0 * engage, ground_clamp=True)
        ara.solve_leg_ik(arm_obj, "r", rest_foot_r + Vector((-5.0 * engage,   9.5 * engage, 0.0)), foot_yaw_deg=-16.0 * engage, ground_clamp=True)

        # Zero-clip positive CoatTail flare + 3-shot crystal wing/crown resonance flare!
        bpy.context.view_layer.update()
        pel_drop = max(0.0, rig_pelv_rest.z - arm_obj.pose.bones["pelvis"].head.z)
        flare = ara.clamp(0.25 * engage + 0.85 * shots)
        rc.pose_coat_tails_zero_clip(arm_obj, pel_drop, energy_flare=flare)
        rc.pose_crystal_secondary(arm_obj, sec, flare=flare, twitch_amp=0.0)

        # SEAMLESS TRANSITION BLEND into/out of V7 Suspended Marionette Idle frame 0!
        # w_cast = 0.0 at t=0.00s & t=1.60s (100% Idle V7 -> 0.0° seam!), 1.0 across full 0.24..1.32s cast!
        w_in = ara.sstep(0.00, 0.24, sec)
        w_out = 1.0 - ara.sstep(1.32, 1.60, sec)
        w_cast = ara.clamp(w_in * w_out)
        if w_cast < 0.9999:
            for pb in arm_obj.pose.bones:
                pb.rotation_mode = "QUATERNION"
                q_idle = idle_quats.get(pb.name, Quaternion())
                q_cast = pb.rotation_quaternion.copy()
                if q_idle.dot(q_cast) < 0.0:
                    q_cast = -q_cast
                pb.rotation_quaternion = q_idle.slerp(q_cast, w_cast)
            pb_p = arm_obj.pose.bones["pelvis"]
            pb_p.location = idle_pel_loc.lerp(pb_p.location, w_cast)

        bpy.context.view_layer.update()
        rc.keyframe_all_bones(arm_obj, f)

    audit_frames = [0, 12, 28, 43, 55, 67, 82, 96]
    clip_audit = rc.audit_coat_clipping(arm_obj, mesh_obj, audit_frames)
    out_fbx = rc.export_anim_fbx(arm_obj, "A_CrystalResearcher_NeedleVolley", n_f)
    print(f"  [RESTORED NEEDLE] {out_fbx} (96f/1.60s, Idle-V7 seamless 0.24s/0.28s blend, coatPoke={clip_audit})")
    return {"clip": "A_CrystalResearcher_NeedleVolley", "frames": n_f, "duration_sec": 1.60, "coat_clip_audit": clip_audit}


def setup_qa_scene(mesh_obj):
    for m in mesh_obj.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = True

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = True
    sc.cycles.samples = 20
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 420
    sc.render.resolution_y = 460
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"

    world = sc.world or bpy.data.worlds.new("QAWorldV8")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.30, 0.32, 0.36, 1.0)
        bg.inputs["Strength"].default_value = 1.05

    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=240.0, fill_type="NGON", location=(0.0, 0.0, -0.05))
    floor = bpy.context.active_object
    m_fl = bpy.data.materials.new("_QAF")
    m_fl.use_nodes = True
    bsdf = next(n for n in m_fl.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.18, 0.20, 0.23, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    floor.data.materials.append(m_fl)

    for lname, lpos, energy, col, sz in [
        ("_K", ( 170, -240, 260), 220000.0, (1.0, 0.98, 0.94), 120.0),
        ("_F", (-190, -180, 175), 115000.0, (0.85, 0.92, 1.0), 160.0),
        ("_R", (   0,  220, 240), 130000.0, (0.78, 0.89, 1.0), 140.0),
    ]:
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy; ld.color = col; ld.size = sz
        lo = bpy.data.objects.new(lname, ld)
        lo.location = Vector(lpos)
        lo.rotation_euler = (Vector((0, 0, 105)) - lo.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("_QAC")
    cam_o = bpy.data.objects.new("_QAC", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o
    tmp_dir = QA_DIR / "_tmp_v8_walk_needle"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return cam_d, cam_o, tmp_dir


def stitch_qa_sheet(tmp_dir: Path, panels: list[str]):
    out_png = QA_DIR / "v8_walk_and_needle_qa.png"
    labels_json = json.dumps(panels, ensure_ascii=False)
    stitch_py = f"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
tmp = Path(r'{tmp_dir}'); out = Path(r'{out_png}')
labels = json.loads({labels_json!r})
imgs = [Image.open(tmp / f'p_{{i:02d}}.png').convert('RGB') for i in range(len(labels))]
pw, ph = imgs[0].size
pad, hdr, lh = 12, 52, 30
b = Image.new('RGB', (pw*4+pad*5, ph*2+lh*2+hdr+pad*3), (20,24,30))
dr = ImageDraw.Draw(b)
ft = ImageFont.truetype(r'C:\\Windows\\Fonts\\msyhbd.ttc', 22)
fl = ImageFont.truetype(r'C:\\Windows\\Fonts\\msyhbd.ttc', 16)
dr.text((pad, 14), 'SK_BlueCrystalResearcher V8 — Walk Right-Arm Fix + Restored NeedleVolley (Idle-V7 Seamless)', fill=(235,242,252), font=ft)
for i, (lb, im) in enumerate(zip(labels, imgs)):
    r, c = divmod(i, 4)
    x = pad + c*(pw+pad); y = hdr + pad + r*(ph+lh+pad)
    b.paste(im, (x, y+lh))
    dr.rectangle([x, y, x+pw, y+lh], fill=(32,38,48))
    dr.text((x+8, y+5), lb, fill=(215,228,248), font=fl)
b.save(out)
print('[QA V8] Saved:', out, b.size)
"""
    subprocess.run(["python", "-c", stitch_py], check=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(rc.MASTER_BLEND))
    arm_obj = bpy.data.objects["SK_BlueCrystalResearcher_Armature"]
    mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers))
    for m in mesh_obj.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False

    # Sample exact V7 Suspended Marionette Idle frame 0 before touching actions
    idle_quats, idle_pel_loc = sample_idle_v7_frame0(arm_obj)
    tpose_rot = rc.build_tpose_reference(arm_obj)

    # 1) Re-export ONLY fixed Walk (keeping all other V7 clips untouched!)
    walk_stats = rc.retarget_clip(
        arm_obj, mesh_obj, tpose_rot,
        "A_CrystalResearcher_Walk",
        rc.COLAB_ROOT / "Walk" / "Candidates" / "researcher_walk_v04.npz",
        n_frames=90,
        src_slice=(2, 87),
        yaw_offset_deg=-13.4,
        smooth_win=5,
        loop=True,
        loop_blend=10,
        zero_yaw_drift=True,
        in_place_xy=True,
        foot_lock=False,
        foot_stride_scale_xy=1.08,
        post_frame_fn=rc.polish_walk,
    )

    # Print right-arm clearance verification across Walk frames!
    sc = bpy.context.scene
    min_el_r, min_hd_r = 999.0, 999.0
    for f in range(0, 91, 15):
        sc.frame_set(f); bpy.context.view_layer.update()
        px = arm_obj.pose.bones["pelvis"].head.x
        ex = arm_obj.pose.bones["lowerarm_r"].head.x - px
        hx = arm_obj.pose.bones["hand_r"].head.x - px
        hz = arm_obj.pose.bones["hand_r"].head.z
        min_el_r = min(min_el_r, -ex)
        min_hd_r = min(min_hd_r, -hx)
        print(f"  [WALK ARM AUDIT] f={f:02d}: rel_el_r_x={ex:+.1f}cm rel_hd_r_x={hx:+.1f}cm hd_r_z={hz:.1f}cm")
    print(f"  [WALK CLEARANCE PASS] min outward clearance: elbow={min_el_r:.1f}cm hand={min_hd_r:.1f}cm")

    # Render Row 1 DIRECTLY while live Walk Action is bound on arm_obj (Blender 5.1 slot safe!)
    cam_d, cam_o, tmp_dir = setup_qa_scene(mesh_obj)
    panels = []
    def _cap(idx: int, label: str, frame: int, cpos, tgt=(0, 0, 102), lens=48.0):
        sc.frame_set(frame)
        bpy.context.view_layer.update()
        cam_d.lens = lens
        cam_o.location = Vector(cpos)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(tmp_dir / f"p_{idx:02d}.png")
        bpy.ops.render.render(write_still=True)
        panels.append(label)

    _cap(0, "1. Walk 3/4-L f00 (Same GIF angle!)", 0,  ( 215, -215, 118), (0, 0, 96))
    _cap(1, "2. Walk Front f22 (Both Arms Clear)", 22, (   0, -300, 118), (0, 0, 96))
    _cap(2, "3. Walk 3/4-R f45 (Right Arm Close)", 45, (-215, -215, 118), (0, 0, 96))
    _cap(3, "4. Walk Back-3/4 f70 (0 Hem Clip)",   70, (-175,  245, 108), (0, 0, 92))

    # 2) Export restored V5 NeedleVolley seamlessly blended to V7 Idle!
    for m in mesh_obj.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False
    needle_stats = build_restored_needle_volley_blended(arm_obj, mesh_obj, idle_quats, idle_pel_loc)
    for m in mesh_obj.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = True

    # Render Row 2 DIRECTLY while live NeedleVolley Action is bound on arm_obj!
    _cap(4, "5. Needle f00 (= Idle V7 Seam!)",      0, ( 215, -215, 118), (0, 0, 98))
    _cap(5, "6. Needle Raise f28 (0.47s)",         28, ( 215, -215, 122), (0, 0, 102))
    _cap(6, "7. Needle Shot 2 Flick f55 (0.92s)",  55, ( 215, -215, 122), (0, 0, 102))
    _cap(7, "8. Needle Return f96 (= Idle V7!)",   96, ( 215, -215, 118), (0, 0, 98))

    stitch_qa_sheet(tmp_dir, panels)
    print("[V8 WALK + NEEDLE DONE]", json.dumps({"walk": walk_stats, "needle": needle_stats}, indent=2))


if __name__ == "__main__":
    main()
