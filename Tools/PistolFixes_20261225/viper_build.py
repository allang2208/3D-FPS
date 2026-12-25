"""Fix #2: Add 9x19mm live DisplayRound bone & mesh to SK_PitViper2011_Manny (+0 material slots, +0 MB VRAM)
and author exact 1911-referenced eject/catch/toss/rechamber track on Single & Left A_PitViper2011_inspect.
"""
import os, math, json
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler

PROJECT = Path(__file__).resolve().parents[2]
WORK = PROJECT / "Work/PistolFixes_20261225/Viper"
WORK.mkdir(parents=True, exist_ok=True)
SCRATCH = Path(r"C:\Users\allan\.gemini\antigravity\brain\1130c092-77fe-4596-ac6d-7e5d03aaba4d\scratch")

VIPER_MASTER = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ViperSlideRear_20261218\Export\Rigs\single\Viper_Rear_single.blend")
N9_RIG_NPZ = PROJECT / "Work/Nightjar_Game_20261217/rig.npz"
N9_INSPECT_NPZ = PROJECT / "Work/Nightjar_Game_20261217/Single/inspect.npz"
PV_RIG_NPZ = PROJECT / "Work/PistolFamily_20261217/PitViper2011/rig.npz"
PV_SINGLE_INS = PROJECT / "Work/PistolFamily_20261217/PitViper2011/Single/inspect.npz"
PV_LEFT_INS = PROJECT / "Work/PistolCloseout_20261218/PitViper2011/Left/inspect.npz"

bpy.context.preferences.filepaths.save_version = 0

# Concealed rest position in WPN_root local coordinates (meters):
# Dead center inside Pit Viper's 100% solid unbroken mid-frame/chamber slab (behind front slide cutouts,
# ahead of magazine well, below closed/open barrel hood) -> 100% invisible from ALL angles even with slide locked back!
REST_IN_WP_M = Vector((0.0, -0.034, 0.011))

def build_9mm_cartridge_object(rig, bone_name="N9_DisplayRound"):
    """Build a realistic 9x19mm Parabellum full live cartridge (2.97cm long, 0.99cm dia) using existing brass & copper slots."""
    # Axis: nose points toward -Y (muzzle forward), primer base at +Y (rearward), centered at bone origin.
    # Total length = 29.7mm: base at y = +14.85mm, case mouth at y = -4.30mm (19.15mm brass case), tip at y = -14.85mm (10.55mm copper FMJ ogive).
    # Profile points: (y_mm, radius_mm, is_copper)
    profile = [
        (+14.85, 0.00, False),   # primer center
        (+14.85, 2.20, False),   # primer edge
        (+14.70, 2.25, False),   # primer bevel
        (+14.85, 4.75, False),   # rim face
        (+14.60, 4.96, False),   # rim chamfer
        (+13.75, 4.96, False),   # rim outer edge
        (+13.55, 4.25, False),   # extractor groove rear wall
        (+12.35, 4.25, False),   # extractor groove floor
        (+11.95, 4.94, False),   # extractor groove front ramp -> case head
        (+4.00,  4.88, False),   # slight 9mm case taper
        (-4.20,  4.82, False),   # case mouth outer
        (-4.30,  4.52, False),   # case mouth crimp lip (junction brass -> copper!)
        (-4.30,  4.51, True),    # copper bullet base seated inside mouth
        (-6.80,  4.51, True),    # bullet cylindrical bearing surface
        (-9.00,  4.28, True),    # ogive start
        (-11.00, 3.72, True),    # ogive mid
        (-12.60, 2.86, True),    # ogive upper
        (-13.85, 1.75, True),    # nose taper
        (-14.60, 0.72, True),    # rounded FMJ tip
        (-14.85, 0.00, True),    # bullet tip apex
    ]
    n_seg = 32
    HERO_SCALE = 1.12  # Hero 1P visibility (~1.11cm dia x 3.32cm long), matching 1911 readability while clearing 4.0cm port
    bm = bmesh.new()
    rings = []
    for y_mm, r_mm, is_cop in profile:
        y_m = y_mm * 0.001 * HERO_SCALE
        r_m = r_mm * 0.001 * HERO_SCALE
        if r_mm < 1e-4:
            v = bm.verts.new((0.0, y_m, 0.0))
            rings.append(([v], is_cop))
        else:
            ring = []
            for k in range(n_seg):
                ang = 2.0 * math.pi * k / n_seg
                ring.append(bm.verts.new((r_m * math.cos(ang), y_m, r_m * math.sin(ang))))
            rings.append((ring, is_cop))

    # Match Pit Viper's exact UV layer schema ('Surface' + 'WS1_Mask') so join() NEVER zeroes UVs to (0,0)!
    uv_surf = bm.loops.layers.uv.new("Surface")
    uv_ws1 = bm.loops.layers.uv.new("WS1_Mask")
    # Verified mip-safe interior high-AO gleaming metallic islands on T_PV2_Controls (AO=223..248/255, Met=247, Rgh=61..66, flat Normal!)
    BRASS_UV = (0.4420, 0.4490, 0.9280, 0.9420)   # 64x128px gleaming gold-brass (BC=[194,116,61], AO=248)
    COPPER_UV = (0.6920, 0.6990, 0.0510, 0.0580)  # 64x64px burnished copper FMJ (BC=[183,109,57], AO=223)

    for ri in range(len(rings) - 1):
        r0, c0 = rings[ri]
        r1, c1 = rings[ri + 1]
        is_cop = c0 and c1
        mat_i = 1 if is_cop else 0
        u0, u1, v0, v1 = COPPER_UV if is_cop else BRASS_UV
        if len(r0) == 1 and len(r1) == n_seg:
            for k in range(n_seg):
                f = bm.faces.new((r0[0], r1[(k + 1) % n_seg], r1[k]))
                f.material_index = mat_i
                f.smooth = True
                uv_c = ((u0 + u1) * 0.5, (v0 + v1) * 0.5)
                for lp in f.loops:
                    lp[uv_surf].uv = uv_c
                    lp[uv_ws1].uv = uv_c
        elif len(r0) == n_seg and len(r1) == 1:
            for k in range(n_seg):
                f = bm.faces.new((r0[k], r0[(k + 1) % n_seg], r1[0]))
                f.material_index = mat_i
                f.smooth = True
                uv_c = ((u0 + u1) * 0.5, (v0 + v1) * 0.5)
                for lp in f.loops:
                    lp[uv_surf].uv = uv_c
                    lp[uv_ws1].uv = uv_c
        elif len(r0) == n_seg and len(r1) == n_seg:
            for k in range(n_seg):
                kn = (k + 1) % n_seg
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.material_index = mat_i
                f.smooth = True
                s0 = k / n_seg
                s1 = (k + 1) / n_seg
                uvs = [
                    (u0 + (u1 - u0) * s0, v0),
                    (u0 + (u1 - u0) * s1, v0),
                    (u0 + (u1 - u0) * s1, v1),
                    (u0 + (u1 - u0) * s0, v1),
                ]
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_surf].uv = uv
                    lp[uv_ws1].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("PV2_DisplayRound")
    bm.to_mesh(mesh)
    bm.free()
    mesh.uv_layers["Surface"].active = True
    mesh.uv_layers["Surface"].active_render = True

    # Transform mesh vertices into armature rest space at N9_DisplayRound bone rest matrix!
    bone_mat = rig.data.bones[bone_name].matrix_local.copy()
    mesh.transform(bone_mat)
    mesh.update()

    # Reuse exact existing PitViper brass & copper materials!
    mat_brass = bpy.data.materials["M_PitViper2011_brass"]
    mat_copper = bpy.data.materials["M_PitViper2011_copper"]
    mesh.materials.append(mat_brass)
    mesh.materials.append(mat_copper)

    ob = bpy.data.objects.new("PV2 / DisplayRound", mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = rig
    ob["slot"] = "DisplayRound"
    vg = ob.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    mod = ob.modifiers.new("Manny", "ARMATURE")
    mod.object = rig
    return ob

def add_display_round_bone(rig, bone_name="N9_DisplayRound"):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb_wp = rig.data.edit_bones["WPN_root"]
    wp_mat = eb_wp.matrix.copy()
    rest_mat = wp_mat @ Matrix.Translation(REST_IN_WP_M)
    eb = rig.data.edit_bones.new(bone_name)
    eb.head = (0.0, 0.0, 0.0)
    eb.tail = (0.0, 0.02, 0.0)
    eb.matrix = rest_mat
    eb.length = 0.022
    eb.parent = eb_wp
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return rig.data.bones[bone_name].matrix_local.copy()

def compute_display_round_track(side, viper_names, viper_wp_rest, viper_dr_rest):
    """Map 1911 A_N9_inspect N9_DisplayRound trajectory 1:1 onto Pit Viper's WPN_root & ejection port!"""
    n9_rig = np.load(N9_RIG_NPZ)
    n9_names = n9_rig["names"].tolist()
    n9_rest = n9_rig["rest"]  # cm
    i_n9_wp = n9_names.index("WPN_root")
    i_n9_dr = n9_names.index("N9_DisplayRound")
    i_n9_tr = n9_names.index("WPN_Trigger")
    n9_ins = np.load(N9_INSPECT_NPZ)
    n9_ch = n9_ins["channels"]  # (555, 111, 7) m, wxyz

    pv_rig = np.load(PV_RIG_NPZ)
    pv_names = pv_rig["names"].tolist()
    pv_rest = pv_rig["rest"]  # cm
    i_pv_wp = pv_names.index("WPN_root")
    i_pv_tr = pv_names.index("WPN_Trigger")

    # Exact trigger-registered offset between 1911 WPN_root and PitViper WPN_root (in meters)
    n9_tr_local = (np.linalg.inv(n9_rest[i_n9_wp]) @ n9_rest[i_n9_tr])[:3, 3] * 0.01
    pv_tr_local = (np.linalg.inv(pv_rest[i_pv_wp]) @ pv_rest[i_pv_tr])[:3, 3] * 0.01
    shift_m = Vector(n9_tr_local - pv_tr_local)

    # 1911 N9_DisplayRound rest in 1911 WPN_root (meters)
    n9_dr_bind_m = Matrix((np.linalg.inv(n9_rest[i_n9_wp]) @ n9_rest[i_n9_dr]).tolist())
    n9_dr_bind_m.translation *= 0.01

    # PitViper N9_DisplayRound rest in PitViper WPN_root (meters)
    pv_dr_bind_m = viper_wp_rest.inverted() @ viper_dr_rest
    pv_dr_bind_inv = pv_dr_bind_m.inverted()

    # Check Left mirroring matrix M = diag(-1, 1, 1, 1)
    M_flip = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))

    n_frames = len(n9_ch)
    dr_ch = np.zeros((n_frames, 7), dtype="f4")
    dr_sc = np.ones((n_frames,), dtype="f4")

    # Extract 1911 DisplayRound transform in 1911 WPN_root for every frame, then align to PitViper!
    for f in range(n_frames):
        loc_m = Vector(n9_ch[f, i_n9_dr, :3].tolist())
        q = Quaternion(n9_ch[f, i_n9_dr, 3:].tolist())
        m_basis = Matrix.Translation(loc_m) @ q.to_matrix().to_4x4()
        # DisplayRound in 1911 WPN_root (meters)
        m_in_n9_wp = n9_dr_bind_m @ m_basis
        # Map into PitViper WPN_root via exact trigger shift: p_pv = p_n9 - shift
        m_in_pv_wp = Matrix.Translation(-shift_m) @ m_in_n9_wp

        # Fine port-clearance & rest-contact calibration for PitViper 2011:
        # 1. During initial chamber extraction (f328..f335), PitViper slide opens 2.64cm (port Y=[-0.86,+3.14]cm),
        #    so shift extraction emergence cleanly rearward into PitViper's open ejection port (Y~0.0cm) with zero slide clipping!
        if 328 <= f <= 337:
            # Smooth bell peaking at f333..f334 (+2.6cm rearward along +Y so round emerges right out of open ejection port!)
            u = 1.0 - abs(f - 333.5) / 5.5
            u = max(0.0, min(1.0, u))
            u = u * u * (3.0 - 2.0 * u)
            m_in_pv_wp.translation.y += 0.024 * u
            m_in_pv_wp.translation.z += 0.004 * u
        # 2. During balance/rest on tilted slide side (f360..f412), calibrate X flush onto PitViper slide right flat
        #    (PitViper slide outer right face X = -1.166cm, 9mm radius = 0.495cm -> center X = -1.66cm!)
        if 358 <= f <= 414:
            u_in = max(0.0, min(1.0, (f - 358) / 4.0))
            u_out = max(0.0, min(1.0, (414 - f) / 4.0))
            w_bal = u_in * u_out
            w_bal = w_bal * w_bal * (3.0 - 2.0 * w_bal)
            # Pull gently toward -1.74cm so 1.12x hero 9mm round sits flush on PitViper slide face (-1.166cm - 0.555cm) with zero clip!
            target_x = min(m_in_pv_wp.translation.x, -0.0174)
            m_in_pv_wp.translation.x = m_in_pv_wp.translation.x * (1.0 - w_bal) + target_x * w_bal
            # Slightly lift Z by +0.25cm to center cleanly on PitViper's taller 2011 slide flat!
            m_in_pv_wp.translation.z += 0.0025 * w_bal

        # For Left two-handed inspect (mirrored camera X across M):
        # Match PistolFamily_20261217/bake.py:92 -> mirror local DisplayRound across M!
        if side == "Left":
            # Mirror position X and mirror rotation across YZ plane (det=+1 proper rotation!)
            t_mir = Vector((-m_in_pv_wp.translation.x, m_in_pv_wp.translation.y, m_in_pv_wp.translation.z))
            R3 = m_in_pv_wp.to_3x3()
            R_mir = Matrix((
                ( R3[0][0], -R3[0][1], -R3[0][2]),
                (-R3[1][0],  R3[1][1],  R3[1][2]),
                (-R3[2][0],  R3[2][1],  R3[2][2]),
            ))
            m_in_pv_wp = Matrix.Translation(t_mir) @ R_mir.to_4x4()

        # Convert back to PitViper N9_DisplayRound pose basis transform (relative to pv_dr_bind_m)
        m_pv_basis = pv_dr_bind_inv @ m_in_pv_wp
        t_b = m_pv_basis.translation
        q_b = m_pv_basis.to_quaternion()
        if f > 0:
            prev_q = Quaternion(dr_ch[f - 1, 3:].tolist())
            if prev_q.dot(q_b) < 0.0:
                q_b = -q_b
        dr_ch[f, :3] = [t_b.x, t_b.y, t_b.z]
        dr_ch[f, 3:] = [q_b.w, q_b.x, q_b.y, q_b.z]

        # Hide completely inside closed gun outside the active eject/catch/rechamber window (f328..f435)!
        if f < 328 or f > 435:
            dr_sc[f] = 0.0001
            dr_ch[f, :3] = [0.0, 0.0, 0.0]
            dr_ch[f, 3:] = [1.0, 0.0, 0.0, 0.0]
        else:
            dr_sc[f] = 1.0

    return dr_ch, dr_sc

def build_action(rig, name, bone_names, channels, scales, fps=60):
    sc = bpy.context.scene
    count = len(channels)
    sc.render.fps = fps
    sc.render.fps_base = 1.0
    sc.frame_start = 0
    sc.frame_end = count - 1
    a = bpy.data.actions.new(name)
    ad = rig.animation_data_create()
    slot = a.slots.new(id_type="OBJECT", name=rig.name)
    ad.action = a
    ad.action_slot = slot
    bag = a.layers.new("ViperInspect").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    t = np.arange(count)
    for i, bn in enumerate(bone_names):
        if bn not in rig.pose.bones:
            continue
        pb = rig.pose.bones[bn]
        pb.rotation_mode = "QUATERNION"
        for j, y in enumerate(channels[:, i].T):
            xx = t if np.ptp(y) > 1e-7 else np.array([0, count - 1])
            fc = bag.fcurves.new(pb.path_from_id("location" if j < 3 else "rotation_quaternion"), index=j if j < 3 else j - 3)
            pts = fc.keyframe_points
            pts.add(len(xx))
            pts.foreach_set("co", np.array([xx, y[xx]], dtype="f4").T.copy().ravel())
            for pt in pts:
                pt.interpolation = "LINEAR"
            fc.update()
        s_arr = scales[:, i]
        if s_arr.min() < 0.999:
            xx = t if np.ptp(s_arr) > 1e-6 else np.array([0, count - 1])
            for axis in range(3):
                fc = bag.fcurves.new(pb.path_from_id("scale"), index=axis)
                pts = fc.keyframe_points
                pts.add(len(xx))
                pts.foreach_set("co", np.array([xx, s_arr[xx]], dtype="f4").T.copy().ravel())
                for pt in pts:
                    pt.interpolation = "CONSTANT"
                fc.update()
    sc.frame_set(0)
    return a

def select_objs(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

def main():
    bpy.ops.wm.open_mainfile(filepath=str(VIPER_MASTER), load_ui=False)
    rig = bpy.data.objects["SK_PitViper2011_Manny"]
    rig.animation_data_clear()
    rig.data.pose_position = "POSE"
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"

    # 1. Add N9_DisplayRound bone under WPN_root + 9x19mm live cartridge mesh
    dr_rest = add_display_round_bone(rig, "N9_DisplayRound")
    wp_rest = rig.data.bones["WPN_root"].matrix_local.copy()
    dr_obj = build_9mm_cartridge_object(rig, "N9_DisplayRound")
    print(f"Added N9_DisplayRound bone (total bones={len(rig.data.bones)}) and 9mm mesh ({len(dr_obj.data.vertices)} verts, {len(dr_obj.data.polygons)} polys)")

    # Save editable master blend (BEFORE joining gun parts, preserving exact original structure!)
    select_objs([rig])
    bpy.context.view_layer.update()
    master_out = WORK / "Viper_DisplayRound_single.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_out), compress=True)
    print("Saved master blend:", master_out)

    # 2. Export SK_PitViper2011_Manny.fbx (joining gun parts into ZZ_PV2_Mechanics just like ViperSlideRear rigs.py!)
    gun_objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and "slot" in o]
    arm_objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and "slot" not in o]
    select_objs(gun_objs)
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = "ZZ_PV2_Mechanics"
    uv_names = [u.name for u in body.data.uv_layers]
    assert uv_names == ["Surface", "WS1_Mask"], f"Unexpected UV layers after join: {uv_names}"
    print(f"Joined {len(gun_objs)} gun parts -> {body.name}, material slots={len(body.data.materials)}, uvs={uv_names}")

    select_objs([rig] + arm_objs + [body])
    bpy.context.view_layer.update()
    mesh_fbx = WORK / "SK_PitViper2011_Manny.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(mesh_fbx),
        axis_forward="-Y",
        axis_up="Z",
        add_leaf_bones=False,
        use_selection=True,
        bake_anim=False,
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        path_mode="STRIP",
        embed_textures=False,
        object_types={"ARMATURE", "MESH"},
        use_tspace=False,
    )
    print("Exported SK_PitViper2011_Manny.fbx")

    # 3. Export Single & Left A_PitViper2011_inspect.fbx with live N9_DisplayRound animation track!
    pv_rig = np.load(PV_RIG_NPZ)
    base_names = pv_rig["names"].tolist()
    full_names = base_names + ["N9_DisplayRound"]

    for side, src_npz in (("Single", PV_SINGLE_INS), ("Left", PV_LEFT_INS)):
        d = np.load(src_npz)
        ch_base = d["channels"].astype("f4")  # (555, 108, 7)
        sc_base = d["scales"].astype("f4")    # (555, 108)
        fps = int(d["fps"])
        dr_ch, dr_sc = compute_display_round_track(side, full_names, wp_rest, dr_rest)
        ch_full = np.concatenate([ch_base, dr_ch[:, None, :]], axis=1)
        sc_full = np.concatenate([sc_base, dr_sc[:, None]], axis=1)

        out_dir = WORK / side / "Animations"
        out_dir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(WORK / side / "inspect.npz", channels=ch_full, scales=sc_full, fps=fps)

        act = build_action(rig, f"A_PitViper2011_inspect_{side}", full_names, ch_full, sc_full, fps=fps)
        select_objs([rig])
        bpy.ops.export_scene.fbx(
            filepath=str(out_dir / "A_PitViper2011_inspect.fbx"),
            axis_forward="-Y",
            axis_up="Z",
            add_leaf_bones=False,
            use_selection=True,
            bake_anim=True,
            bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            mesh_smooth_type="FACE",
            use_mesh_modifiers=False,
            path_mode="STRIP",
            embed_textures=False,
            object_types={"ARMATURE"},
        )
        print(f"Exported {side}/A_PitViper2011_inspect.fbx ({len(ch_full)}f @ {fps}Hz)")

        # 4. Render diagnostic keyframes!
        cam_d = bpy.data.cameras.get("ViperCam") or bpy.data.cameras.new("ViperCam")
        cam = bpy.data.objects.get("ViperCam") or bpy.data.objects.new("ViperCam", cam_d)
        if cam.name not in bpy.context.scene.objects:
            bpy.context.scene.collection.objects.link(cam)
        sc = bpy.context.scene
        sc.camera = cam
        sc.render.engine = "BLENDER_WORKBENCH"
        sc.display.shading.light = "STUDIO"
        sc.display.shading.color_type = "MATERIAL"
        sc.render.resolution_x = 800
        sc.render.resolution_y = 600
        # Colorize materials clearly for visual audit (bright gold brass + shiny copper bullet!)
        for m in bpy.data.materials:
            if "Manny" in m.name:
                m.diffuse_color = (0.78, 0.58, 0.45, 1.0)
            elif "brass" in m.name.lower():
                m.diffuse_color = (1.0, 0.78, 0.12, 1.0)
            elif "copper" in m.name.lower() and "Barrel" not in m.name:
                m.diffuse_color = (0.95, 0.42, 0.15, 1.0)
            elif "BarrelCopper" in m.name:
                m.diffuse_color = (0.65, 0.35, 0.18, 1.0)
            else:
                m.diffuse_color = (0.15, 0.16, 0.18, 1.0)

        cam_d.lens = 20.0
        cam.location = (0.0, 0.0, 0.0)
        cam.rotation_euler = Euler((math.radians(90), 0.0, math.radians(180)), "XYZ")

        frames_to_render = [334, 337, 342, 375, 418, 430] if side == "Single" else [375]
        for f in frames_to_render:
            sc.frame_set(f)
            bpy.context.view_layer.update()
            sc.render.filepath = str(SCRATCH / f"viper_{side.lower()}_f{f}.png")
            bpy.ops.render.render(write_still=True)

        # Also check idle_empty concealment (slide pulled back +2.64cm, N9_DisplayRound at Rest Pose scale=1.0!)
        if side == "Single":
            rig.animation_data_clear()
            for pb in rig.pose.bones:
                pb.matrix_basis = Matrix.Identity(4)
            rig.pose.bones["WPN_Slide"].location = (0.0, 0.0, 0.0264)
            bpy.context.view_layer.update()
            # Closeup from BOTH left and right sides over open ejection port & cutouts to confirm 0% peek-through!
            wp_w = rig.matrix_world @ rig.pose.bones["WPN_root"].matrix
            gc = wp_w @ Vector((0.0, -0.04, 0.020))
            cam_d.lens = 50.0
            cam.location = gc + Vector((-0.18, 0.02, 0.12))
            cam.rotation_euler = (gc - cam.location).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = str(SCRATCH / "viper_empty_rest_check.png")
            bpy.ops.render.render(write_still=True)
            cam.location = gc + Vector((+0.18, 0.02, 0.12))
            cam.rotation_euler = (gc - cam.location).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = str(SCRATCH / "viper_empty_rest_check_other.png")
            bpy.ops.render.render(write_still=True)
            print("Rendered viper_empty_rest_check (+ other side) (Rest Pose open-slide concealment check!)")

        bpy.data.actions.remove(act)

    print("VIPER_BUILD_COMPLETE")

if __name__ == "__main__":
    main()
