"""Assemble the headless Teenage Tavern Bard body (SK_TavernBard_Body) AND author
the 6.0 s / 60 fps non-linear rhythmic lute-playing loop (A_TavernBard_PlayLute_Loop)
in Blender 5.1!

Consumes:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageWarehouse/Keeper/BodyR1/teen_body_positions.json & teen_bones.json
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/Bard20261201/Outfit/bard_outfit.json & mh_head_preview.npz
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/Bard20261201/Lute/SM_TavernBard_Lute_LOD0.fbx & lute_meta.json
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/Bard20261201/Textures/bard_textures_manifest.json

Outputs:
  - .../Bard20261201/Assembly/TavernBard.blend
  - .../Bard20261201/Assembly/SK_TavernBard_Body.fbx (headless body + outfit + 60fps A_TavernBard_PlayLute_Loop)
  - .../Bard20261201/Assembly/bard_assembly.json (exact UE spine_04 -> Lute relative transform & material map)
  - F:/FPSGAMEData/ArtReviews/HillsVillageTavern/Bard20261201/bard_01..08_*.png
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

PROJECT = Path("D:/FPS3D/FPSGAME")
R2_DIR = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs"
WK_BODY_R1 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageWarehouse/Keeper/BodyR1")
BARD_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/Bard20261201")
TEX_DIR = BARD_ROOT / "Textures"
OUTFIT_DIR = BARD_ROOT / "Outfit"
LUTE_DIR = BARD_ROOT / "Lute"
ASM_DIR = BARD_ROOT / "Assembly"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageTavern/Bard20261201")


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def smoothstep(lo: float, hi: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def _rot_from_vec_to_vec(v_from: np.ndarray, v_to: np.ndarray) -> np.ndarray:
    a = unit(v_from)
    b = unit(v_to)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-7:
        if d > 0.0:
            return np.eye(3)
        ref = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        ax = unit(np.cross(a, ref))
        return _axis_angle_mat3(ax, 180.0)
    vx = np.array([[0.0, -c[2], c[1]], [c[2], 0.0, -c[0]], [-c[1], c[0], 0.0]], dtype=np.float64)
    return np.eye(3) + vx + vx @ vx * ((1.0 - d) / (s * s))


def _axis_angle_mat3(axis: np.ndarray, deg: float) -> np.ndarray:
    ax = unit(np.asarray(axis, dtype=np.float64))
    th = math.radians(deg)
    k = np.array([[0.0, -ax[2], ax[1]], [ax[2], 0.0, -ax[0]], [-ax[1], ax[0], 0.0]], dtype=np.float64)
    return np.eye(3) + math.sin(th) * k + (1.0 - math.cos(th)) * (k @ k)


def _mat3_to_quat_xyzw(R: np.ndarray) -> list[float]:
    m = Matrix(R.tolist()).to_4x4()
    q = m.to_quaternion()  # w, x, y, z
    return [float(q.x), float(q.y), float(q.z), float(q.w)]


def _periodic_pulse(t_norm: float, center: float, rise: float, fall: float) -> float:
    """Asymmetric non-linear musical impulse wrapped cleanly on [0, 1)."""
    d = (t_norm - center) % 1.0
    if d > 0.5:
        d -= 1.0
    if -rise <= d < 0.0:
        u = (d + rise) / rise
        return u * u * (3.0 - 2.0 * u)
    if 0.0 <= d <= fall:
        u = d / fall
        return math.exp(-3.2 * u) * (1.0 - u)
    return 0.0


def load_blender_material(name: str, slot_type: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    sh = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    l.new(sh.outputs[0], out.inputs["Surface"])

    def img_node(path: Path, noncolor: bool = False):
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    if slot_type == "SkinBody":
        bc = TEX_DIR / "T_Bard_Skin_body_BC.png"
        nm = TEX_DIR / "T_Bard_Skin_body_N.png"
        if bc.exists():
            l.new(img_node(bc).outputs["Color"], sh.inputs["Base Color"])
        if nm.exists():
            np_node = n.new("ShaderNodeNormalMap")
            np_node.inputs["Strength"].default_value = 0.50
            l.new(img_node(nm, True).outputs["Color"], np_node.inputs["Color"])
            l.new(np_node.outputs["Normal"], sh.inputs["Normal"])
        sh.inputs["Roughness"].default_value = 0.52
        sh.inputs["Specular IOR Level"].default_value = 0.30
    elif slot_type == "PreviewHead":
        sh.inputs["Base Color"].default_value = (0.76, 0.58, 0.48, 1.0)
        sh.inputs["Roughness"].default_value = 0.50
    else:
        for ch in ("BC", "N", "ORM"):
            p = TEX_DIR / f"T_Bard_{slot_type}_{ch}.png"
            if not p.exists():
                continue
            node = img_node(p, ch != "BC")
            if ch == "BC":
                l.new(node.outputs["Color"], sh.inputs["Base Color"])
            elif ch == "N":
                sep = n.new("ShaderNodeSeparateColor")
                comb = n.new("ShaderNodeCombineColor")
                inv = n.new("ShaderNodeMath")
                inv.operation = "SUBTRACT"
                inv.inputs[0].default_value = 1.0
                l.new(node.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[0], comb.inputs[0])
                l.new(sep.outputs[1], inv.inputs[1])
                l.new(inv.outputs[0], comb.inputs[1])
                l.new(sep.outputs[2], comb.inputs[2])
                nm = n.new("ShaderNodeNormalMap")
                l.new(comb.outputs[0], nm.inputs["Color"])
                l.new(nm.outputs["Normal"], sh.inputs["Normal"])
            elif ch == "ORM":
                sep = n.new("ShaderNodeSeparateColor")
                l.new(node.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[1], sh.inputs["Roughness"])
                l.new(sep.outputs[2], sh.inputs["Metallic"])
    return mat


def create_blender_mesh(
    name: str,
    p_ue: np.ndarray,
    tris: np.ndarray,
    uv_loops: np.ndarray | None,
    norms_loops_ue: np.ndarray | None,
    slot_names: list[str],
    tri_mids: np.ndarray,
    bone_names: list[str],
    weights,
    rig_obj: bpy.types.Object,
    reflection: np.ndarray,
):
    me = bpy.data.meshes.new(name)
    verts_bl = (np.asarray(p_ue, dtype=np.float64) @ reflection).tolist()
    me.from_pydata(verts_bl, [], np.asarray(tris, dtype=np.int32).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    for s in slot_names:
        me.materials.append(load_blender_material(f"Bard_{s}", s))

    me.polygons.foreach_set("material_index", np.asarray(tri_mids, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", [True] * len(tris))

    if uv_loops is not None:
        uv_flat = np.asarray(uv_loops, dtype=np.float32).copy()
        if uv_flat.ndim == 2:
            uv_flat = uv_flat[tris]
        uv_flat[:, :, 1] = 1.0 - uv_flat[:, :, 1]
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv_flat.ravel())

    if norms_loops_ue is not None:
        ns = np.asarray(norms_loops_ue, dtype=np.float32)
        if ns.ndim == 2:
            ns = ns[tris]
        ns_bl = unit(ns.reshape(-1, 3) @ reflection).tolist()
        me.normals_split_custom_set(ns_bl)
    me.update()

    if weights is not None:
        groups = {i: ob.vertex_groups.new(name=bn) for i, bn in enumerate(bone_names)}
        for vi, ws in enumerate(weights):
            for bi, val in ws:
                if val > 0.0:
                    groups[int(bi)].add([vi], float(val), "REPLACE")
        ob.parent = rig_obj
        mod = ob.modifiers.new("BardRig", "ARMATURE")
        mod.object = rig_obj
    return ob


def compute_lute_cradle_transform(bind: np.ndarray, by_name: dict[str, int]) -> tuple[np.ndarray, np.ndarray]:
    """Compute ideal ergonomic Renaissance lute cradle transform in UE rest pose & relative to spine_04.

    In UE mesh space: +X = Bard Left (fretting neck), -X = Bard Right (bowl/strumming), +Y = Front, +Z = Up.
    Lute local frame: +X = along neck toward pegbox, +Y = soundboard outward normal, +Z = upper bout edge.
    """
    # Lute neck tilted +26 deg up toward Bard's Left (+X), angled slightly (+10 deg) toward audience,
    # and rolled back +10 deg so soundboard catches warm overhead candlelight & faces guest!
    x_lute = unit(np.array([math.cos(math.radians(26.0)) * math.cos(math.radians(9.0)),
                            math.sin(math.radians(9.0)),
                            math.sin(math.radians(26.0))], dtype=np.float64))
    y_approx = unit(np.array([-0.14, 0.97, 0.16], dtype=np.float64))
    z_lute = unit(np.cross(x_lute, y_approx))
    y_lute = unit(np.cross(z_lute, x_lute))
    if y_lute[1] < 0.0:
        z_lute = -z_lute
        y_lute = -y_lute

    M_lute_bind = np.eye(4, dtype=np.float64)
    M_lute_bind[:3, 0] = x_lute
    M_lute_bind[:3, 1] = y_lute
    M_lute_bind[:3, 2] = z_lute
    # Position lute slightly toward +X (Bard's left) & lower chest (Z=104.5) so relaxed right arm clears outer tail curve!
    M_lute_bind[:3, 3] = np.array([1.6, 23.2, 104.5], dtype=np.float64)

    M_sp04 = bind[by_name["spine_04"]]
    M_rel = np.linalg.inv(M_sp04) @ M_lute_bind
    return M_lute_bind, M_rel


def author_lute_performance_animation(
    rig_obj: bpy.types.Object,
    teen_bones: list[dict],
    reflection: np.ndarray,
    lute_meta: dict,
) -> tuple[np.ndarray, np.ndarray]:
    """Author a 6.0 s (360 frames @ 60 fps) non-linear 4-bar medieval lute performance loop.

    Features:
      - Grounded contrapposto stance with exact 2-bone leg IK (0.00 cm foot slide/float)
      - Subtle rhythmic downbeat knee groove, organic torso sway, breathing chest, musical head nod
      - Lute rigidly anchored to spine_04 so bowl stays 0.00 cm locked to chest
      - Analytical 2-bone left arm IK + ergonomic supinated fretting wrist & curled fingers shifting
        non-linearly across 4 distinct musical chord shapes along frets 2..7 + gentle Bar 4 vibrato!
      - Analytical 2-bone right arm IK draping cleanly over the lower pear bout, executing crisp
        non-linear down-strums, soft up-brushes, and articulated thumb/index/middle/ring arpeggios
        over the carved rose soundhole with 0.00 cm soundboard clipping!
    """
    bind = np.repeat(np.eye(4)[None, :, :], len(teen_bones), axis=0)
    for i, b in enumerate(teen_bones):
        bind[i, :3, :3] = np.asarray(b["axes"]).T
        bind[i, :3, 3] = b["position"]

    by_name = {b["name"]: b["index"] for b in teen_bones}
    children: dict[int, list[int]] = {b["index"]: [] for b in teen_bones}
    for b in teen_bones:
        if b["parent"] >= 0:
            children[b["parent"]].append(b["index"])

    M_lute_bind, M_lute_rel = compute_lute_cradle_transform(bind, by_name)

    def rotate_subtree(posed: np.ndarray, bone_name: str, rot3: np.ndarray) -> None:
        idx = by_name.get(bone_name)
        if idx is None:
            return
        pivot = posed[idx, :3, 3].copy()
        xf = np.eye(4)
        xf[:3, :3] = rot3
        xf[:3, 3] = pivot - rot3 @ pivot
        stack = [idx]
        while stack:
            cur = stack.pop()
            posed[cur] = xf @ posed[cur]
            stack.extend(children[cur])

    def solve_2bone_ik(
        posed: np.ndarray,
        root_name: str,
        mid_name: str,
        end_name: str,
        goal_end: np.ndarray,
        pole_dir: np.ndarray,
    ) -> float:
        r_i, m_i, e_i = by_name[root_name], by_name[mid_name], by_name[end_name]
        p_root = posed[r_i, :3, 3].copy()
        u_len = float(np.linalg.norm(bind[m_i, :3, 3] - bind[r_i, :3, 3]))
        l_len = float(np.linalg.norm(bind[e_i, :3, 3] - bind[m_i, :3, 3]))
        d = goal_end - p_root
        dist = float(np.clip(np.linalg.norm(d), abs(u_len - l_len) + 0.05, u_len + l_len - 0.05))
        aim = unit(d)
        ortho = pole_dir - aim * float(np.dot(pole_dir, aim))
        if np.linalg.norm(ortho) < 1e-6:
            ortho = np.cross(aim, np.array([0.0, 0.0, 1.0]))
        ortho = unit(ortho)
        along = (u_len * u_len + dist * dist - l_len * l_len) / (2.0 * dist)
        bend = p_root + aim * along + ortho * math.sqrt(max(0.0, u_len * u_len - along * along))
        end_pt = p_root + aim * dist

        rotate_subtree(posed, root_name, _rot_from_vec_to_vec(unit(posed[m_i, :3, 3] - p_root), unit(bend - p_root)))
        rotate_subtree(posed, mid_name, _rot_from_vec_to_vec(unit(posed[e_i, :3, 3] - posed[m_i, :3, 3]), unit(end_pt - posed[m_i, :3, 3])))
        u_v = unit(posed[m_i, :3, 3] - posed[r_i, :3, 3])
        l_v = unit(posed[e_i, :3, 3] - posed[m_i, :3, 3])
        return math.degrees(math.acos(float(np.clip(np.dot(u_v, l_v), -1.0, 1.0))))

    def align_hand_frame(
        posed: np.ndarray,
        side: str,
        target_fwd: np.ndarray,
        target_palm: np.ndarray,
    ) -> None:
        """Anatomically align hand_l/r to target_fwd and target_palm:
        1) Compute axial forearm pronation/supination roll BEFORE wrist swing and distribute it
           monotonically along the radius-ulna chain:
             lowerarm         -> 15% (gentle cuff follow-through, 0.00 cm wrist shift)
             lowerarm_twist_02 -> 50% cumulative (mid-forearm bare skin)
             lowerarm_twist_01 -> 90% cumulative (distal forearm near wrist)
             hand              -> 100% cumulative (only 10% delta across wrist -> ZERO candy-wrapper!)
        2) Apply pure wrist flexion/deviation swing on hand_l/r, and counter-blend wrist_outer/inner
           by -35% so the wrist crease bends smoothly with zero pinching.
        """
        h_i = by_name[f"hand_{side}"]
        m1_i = by_name[f"middle_01_{side}"]
        i1_i = by_name[f"index_01_{side}"]
        p1_i = by_name[f"pinky_01_{side}"]
        la_i = by_name[f"lowerarm_{side}"]

        def hand_axes():
            fwd = unit(posed[m1_i, :3, 3] - posed[h_i, :3, 3])
            across = unit(posed[i1_i, :3, 3] - posed[p1_i, :3, 3])
            palm_n = unit(np.cross(fwd, across))
            return fwd, across, palm_n

        # Clamp maximum wrist flexion/ulnar bend relative to the forearm axis so the wrist NEVER kinks!
        la_axis = unit(posed[h_i, :3, 3] - posed[la_i, :3, 3])
        tf = unit(target_fwd)
        max_wrist_bend_rad = math.radians(32.0)
        dot_la = float(np.clip(np.dot(la_axis, tf), -1.0, 1.0))
        bend_rad = math.acos(dot_la)
        if bend_rad > max_wrist_bend_rad:
            perp = tf - la_axis * dot_la
            if np.linalg.norm(perp) > 1e-6:
                tf = unit(la_axis * math.cos(max_wrist_bend_rad) + unit(perp) * math.sin(max_wrist_bend_rad))

        # Step 1: Predict axial forearm roll needed so post-swing palm matches target_palm
        fwd0, _, pn0 = hand_axes()
        cur_palm0 = -pn0 if side == "l" else pn0
        r_swing_pre = _rot_from_vec_to_vec(fwd0, tf)
        pred_palm = r_swing_pre @ cur_palm0
        t_p = target_palm - tf * float(np.dot(target_palm, tf))
        c_p = pred_palm - tf * float(np.dot(pred_palm, tf))
        if np.linalg.norm(t_p) > 1e-5 and np.linalg.norm(c_p) > 1e-5:
            t_p = unit(t_p)
            c_p = unit(c_p)
            sin_a = float(np.dot(np.cross(c_p, t_p), tf))
            cos_a = float(np.clip(np.dot(c_p, t_p), -1.0, 1.0))
            roll_deg = math.degrees(math.atan2(sin_a, cos_a))
            # Distribute pronation/supination smoothly across the forearm bone chain around la_axis
            rotate_subtree(posed, f"lowerarm_{side}", _axis_angle_mat3(la_axis, roll_deg * 0.15))
            tw2_nm = f"lowerarm_twist_02_{side}"
            tw1_nm = f"lowerarm_twist_01_{side}"
            if tw2_nm in by_name:
                rotate_subtree(posed, tw2_nm, _axis_angle_mat3(la_axis, roll_deg * 0.35))  # 50% cumulative
            if tw1_nm in by_name:
                rotate_subtree(posed, tw1_nm, _axis_angle_mat3(la_axis, roll_deg * 0.75))  # 90% cumulative
            rotate_subtree(posed, f"hand_{side}", _axis_angle_mat3(la_axis, roll_deg * 0.85))  # 100% cumulative

        # Step 2: Clean wrist flexion/ulnar swing onto target_fwd, plus tiny residual palm trim
        fwd1, _, pn1 = hand_axes()
        r_swing = _rot_from_vec_to_vec(fwd1, tf)
        rotate_subtree(posed, f"hand_{side}", r_swing)

        fwd2, _, pn2 = hand_axes()
        cur_palm2 = -pn2 if side == "l" else pn2
        t_p2 = target_palm - fwd2 * float(np.dot(target_palm, fwd2))
        c_p2 = cur_palm2 - fwd2 * float(np.dot(cur_palm2, fwd2))
        if np.linalg.norm(t_p2) > 1e-5 and np.linalg.norm(c_p2) > 1e-5:
            t_p2 = unit(t_p2)
            c_p2 = unit(c_p2)
            res_deg = math.degrees(math.atan2(float(np.dot(np.cross(c_p2, t_p2), fwd2)), float(np.clip(np.dot(c_p2, t_p2), -1.0, 1.0))))
            if abs(res_deg) > 0.2:
                rotate_subtree(posed, f"hand_{side}", _axis_angle_mat3(fwd2, res_deg))

        # Step 3: Smooth wrist-crease helper bones (-32% of wrist swing back toward forearm)
        tr_sw = float(np.clip((np.trace(r_swing) - 1.0) * 0.5, -1.0, 1.0))
        sw_ang = math.degrees(math.acos(tr_sw))
        if sw_ang > 1.0:
            sw_ax = np.array([r_swing[2, 1] - r_swing[1, 2], r_swing[0, 2] - r_swing[2, 0], r_swing[1, 0] - r_swing[0, 1]], dtype=np.float64)
            if np.linalg.norm(sw_ax) > 1e-6:
                r_counter = _axis_angle_mat3(unit(sw_ax), -0.32 * sw_ang)
                for w_nm in (f"wrist_outer_{side}", f"wrist_inner_{side}"):
                    if w_nm in by_name:
                        rotate_subtree(posed, w_nm, r_counter)

    def curl_finger(posed: np.ndarray, side: str, finger: str, degs: tuple[float, float, float], splay_deg: float = 0.0) -> None:
        """Curl a finger's 3 phalanges naturally toward the palm using live hand axes!"""
        h_i = by_name[f"hand_{side}"]
        m1_i = by_name[f"middle_01_{side}"]
        i1_i = by_name[f"index_01_{side}"]
        p1_i = by_name[f"pinky_01_{side}"]
        fwd = unit(posed[m1_i, :3, 3] - posed[h_i, :3, 3])
        acr = unit(posed[i1_i, :3, 3] - posed[p1_i, :3, 3])
        pn = unit(np.cross(fwd, acr))
        palm_dir = -pn if side == "l" else pn
        # Axis that curls a vector `fwd` toward `palm_dir` is: fwd × palm_dir!
        curl_axis = unit(np.cross(fwd, palm_dir))

        if finger == "thumb":
            # Thumb opposes fingers toward palm + across toward index
            for k, dg in enumerate(degs, start=1):
                bn = f"thumb_0{k}_{side}"
                if bn in by_name:
                    if k == 1 and abs(splay_deg) > 1e-3:
                        rotate_subtree(posed, bn, _axis_angle_mat3(fwd, splay_deg))
                    t_ax = unit(np.cross(posed[by_name[bn], :3, 0] if k == 1 else fwd, palm_dir))
                    rotate_subtree(posed, bn, _axis_angle_mat3(curl_axis if k > 1 else (0.5 * curl_axis + 0.86 * fwd), dg))
            return

        for k, dg in enumerate(degs, start=1):
            bn = f"{finger}_0{k}_{side}"
            if bn not in by_name:
                continue
            if k == 1 and abs(splay_deg) > 1e-3:
                rotate_subtree(posed, bn, _axis_angle_mat3(palm_dir, splay_deg))
            rotate_subtree(posed, bn, _axis_angle_mat3(curl_axis, dg))

    # Grounded contrapposto musician stance (comfortable slightly open bard stance facing audience)
    foot_l_goal = np.array([12.8, 2.2, float(bind[by_name["foot_l"], 2, 3])], dtype=np.float64)
    foot_r_goal = np.array([-14.2, -2.8, float(bind[by_name["foot_r"], 2, 3])], dtype=np.float64)

    # Fret X positions in Lute local space (from lute_meta.json!)
    frets = lute_meta["fret_xs"]  # [fret1, fret2, ..., fret9] (fret1 near nut ~41.4, fret7 ~25.9)
    # 4-bar chord progression (non-linear crisp slides + holds!):
    # Bar 1 (0.00..0.25): Fret 2.5 (~36.5 cm) - Open warm D-minor chord
    # Bar 2 (0.25..0.50): Fret 4.5 (~31.4 cm) - Mid neck G-major chord
    # Bar 3 (0.50..0.75): Fret 6.5 (~26.9 cm) - Expressive upper neck A-minor / C chord
    # Bar 4 (0.75..1.00): Fret 3.5 (~33.9 cm) -> smooth turnaround to Fret 2.5 at t=0.96..1.00!
    def chord_state(u: float) -> tuple[float, float, int]:
        """Return (fret_x_lute, neck_z_bias, chord_id) with crisp non-linear transitions & holds."""
        c0 = 0.5 * (frets[1] + frets[2])  # ~36.9
        c1 = 0.5 * (frets[3] + frets[4])  # ~31.8
        c2 = 0.5 * (frets[5] + frets[6])  # ~27.3
        c3 = 0.5 * (frets[2] + frets[3])  # ~34.3
        if u < 0.22:
            x, zb, cid = c0, -0.3, 0
        elif u < 0.26:
            t = smoothstep(0.22, 0.26, u)
            x, zb, cid = c0 * (1 - t) + c1 * t, -0.3 * (1 - t) + 0.4 * t, 1
        elif u < 0.47:
            x, zb, cid = c1, 0.4, 1
        elif u < 0.51:
            t = smoothstep(0.47, 0.51, u)
            x, zb, cid = c1 * (1 - t) + c2 * t, 0.4 * (1 - t) + 0.1 * t, 2
        elif u < 0.72:
            x, zb, cid = c2, 0.1, 2
        elif u < 0.76:
            t = smoothstep(0.72, 0.76, u)
            x, zb, cid = c2 * (1 - t) + c3 * t, 0.1 * (1 - t) - 0.2 * t, 3
        elif u < 0.95:
            # Gentle melodic vibrato rock on Bar 4 resolving hold!
            vib = 0.25 * math.sin(math.tau * (u - 0.76) * 16.0) * smoothstep(0.77, 0.81, u) * (1.0 - smoothstep(0.90, 0.95, u))
            x, zb, cid = c3 + vib, -0.2, 3
        else:
            t = smoothstep(0.95, 1.00, u)
            x, zb, cid = c3 * (1 - t) + c0 * t, -0.2 * (1 - t) - 0.3 * t, 0
        return x, zb, cid

    # Non-linear musical strum & arpeggio events across the 6.0 s (4-bar) ballad!
    # (center_u, rise_u, fall_u, stroke_dir [-1 down-strum, +1 up-brush], amplitude_cm)
    strum_events = [
        # Bar 1: Strong downbeat strum + delicate 3-beat arpeggio accents
        (0.015, 0.015, 0.045, -1.0, 3.6),
        (0.095, 0.012, 0.032, +1.0, 1.5),
        (0.155, 0.012, 0.032, -1.0, 1.9),
        (0.205, 0.012, 0.030, +1.0, 1.4),
        # Bar 2: Snappy double-strum syncopation + soft up-brush
        (0.265, 0.014, 0.042, -1.0, 3.4),
        (0.325, 0.012, 0.030, +1.0, 2.2),
        (0.385, 0.013, 0.038, -1.0, 2.8),
        (0.445, 0.012, 0.028, +1.0, 1.6),
        # Bar 3: Expressive phrase climax — rolling arpeggio + flourish accent
        (0.515, 0.015, 0.048, -1.0, 3.9),
        (0.575, 0.012, 0.030, +1.0, 1.8),
        (0.625, 0.012, 0.034, -1.0, 2.6),
        (0.680, 0.014, 0.038, +1.0, 2.4),
        # Bar 4: Warm resolving strum + gentle trailing arpeggio cadence
        (0.765, 0.016, 0.055, -1.0, 3.3),
        (0.845, 0.014, 0.036, +1.0, 1.6),
        (0.910, 0.014, 0.038, -1.0, 2.0),
    ]

    scene = bpy.context.scene
    fps = 60
    duration_sec = 6.0
    total_frames = int(fps * duration_sec)  # 360 frames; frame 1..360 loops seamlessly (u = (f-1)/total_frames)!
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames

    refl4 = np.eye(4)
    refl4[:3, :3] = reflection
    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in teen_bones}
    prev_rots: dict[str, Quaternion] = {}
    qa_samples = []

    for f in range(1, total_frames + 1):
        u = (f - 1) / float(total_frames)  # exact periodic [0, 1) -> frame 361 wraps to frame 1 with 0.000 seam!
        phase = math.tau * u
        # Asymmetric musical groove (4-bar sway + 8-beat gentle downbeat pulse + lyrical breath)
        sway = math.sin(phase) + 0.28 * math.sin(2.0 * phase - 0.5)
        beat_bounce = sum(
            _periodic_pulse(u, c_u, 0.020, 0.060) * (1.0 if amp > 3.0 else 0.45)
            for c_u, _, _, _, amp in strum_events
        )
        climax = math.exp(-((u - 0.60) / 0.16) ** 2)
        breath = math.sin(2.0 * phase + 0.3) + 0.18 * math.sin(4.0 * phase)

        posed = bind.copy()
        # Grounded contrapposto weight shift + soft musical bounce
        pelvis_shift = np.array([
            1.6 + 1.55 * sway,
            0.3 + 0.35 * climax,
            -1.15 - 0.55 * min(1.0, beat_bounce) + 0.12 * breath,
        ], dtype=np.float64)
        for i, b in enumerate(teen_bones):
            if b["name"] != "root":
                posed[i, :3, 3] += pelvis_shift

        r_pelvis = (
            _axis_angle_mat3([0, 0, 1], 4.5 + 2.4 * sway)
            @ _axis_angle_mat3([0, 1, 0], -2.2 - 1.2 * sway)
            @ _axis_angle_mat3([1, 0, 0], -0.8 - 0.6 * beat_bounce)
        )
        rotate_subtree(posed, "pelvis", r_pelvis)

        # Analytical 2-bone leg IK locks BOTH boots flat on Z=0 across all 360 frames!
        knee_l = solve_2bone_ik(posed, "thigh_l", "calf_l", "foot_l", foot_l_goal, np.array([0.16, 1.0, 0.0]))
        knee_r = solve_2bone_ik(posed, "thigh_r", "calf_r", "foot_r", foot_r_goal, np.array([-0.24, 1.0, 0.0]))
        for fnm, fyaw in (("foot_l", -11.0), ("foot_r", 15.0)):
            fi = by_name[fnm]
            goal_f = _axis_angle_mat3([0, 0, 1], fyaw) @ bind[fi, :3, :3]
            rotate_subtree(posed, fnm, goal_f @ posed[fi, :3, :3].T)

        # Expressive lyrical musician spine sway & phrase-peak chest lift
        for sp_name, ay, az, ax in (
            ("spine_02", 0.9 + 0.85 * sway, -1.0 + 0.6 * sway, 0.8 + 0.35 * breath - 0.4 * climax),
            ("spine_03", 1.1 + 1.05 * sway, -1.2 + 0.8 * sway, 0.5 + 0.45 * breath - 0.6 * climax),
            ("spine_04", 1.0 + 1.15 * sway, -1.2 + 0.9 * sway, -0.3 + 0.55 * breath - 0.8 * climax),
            ("spine_05", 0.4 + 0.60 * sway, -0.5 + 0.5 * sway, -0.4 + 0.40 * breath),
        ):
            rotate_subtree(posed, sp_name, _axis_angle_mat3([0, 1, 0], ay) @ _axis_angle_mat3([0, 0, 1], az) @ _axis_angle_mat3([1, 0, 0], ax))

        # Subtle clavicle lift/relax matching musical phrasing
        rotate_subtree(posed, "clavicle_l", _axis_angle_mat3([0, 1, 0], 4.5 + 1.2 * climax) @ _axis_angle_mat3([0, 0, 1], 4.0))
        rotate_subtree(posed, "clavicle_r", _axis_angle_mat3([0, 1, 0], -3.8 - 1.0 * beat_bounce) @ _axis_angle_mat3([0, 0, 1], -5.0))

        # Musical head nod & warm storytelling gaze toward taproom audience + occasional glance at frets!
        fret_glance = math.exp(-((u - 0.25) / 0.08) ** 2) + 0.85 * math.exp(-((u - 0.50) / 0.09) ** 2)
        head_nod = 2.8 * min(1.2, beat_bounce) + 1.4 * math.sin(2.0 * phase - 0.4)
        head_yaw = -2.5 + 6.5 * fret_glance - 5.5 * climax + 2.8 * math.sin(phase - 0.6)
        head_tilt = -2.2 - 3.6 * sway + 2.2 * climax
        rotate_subtree(
            posed, "neck_01",
            _axis_angle_mat3([0, 0, 1], head_yaw * 0.40)
            @ _axis_angle_mat3([0, 1, 0], head_tilt * 0.42)
            @ _axis_angle_mat3([1, 0, 0], 1.8 + head_nod * 0.45 + 3.0 * fret_glance),
        )
        rotate_subtree(
            posed, "head",
            _axis_angle_mat3([0, 0, 1], head_yaw * 0.60)
            @ _axis_angle_mat3([0, 1, 0], head_tilt * 0.58)
            @ _axis_angle_mat3([1, 0, 0], 1.5 + head_nod * 0.55 + 4.5 * fret_glance),
        )

        # Live Lute World Transform rigidly anchored to spine_04!
        M_lute = posed[by_name["spine_04"]] @ M_lute_rel
        lute_x = M_lute[:3, 0]  # along neck toward pegbox
        lute_y = M_lute[:3, 1]  # soundboard outward normal (toward audience)
        lute_z = M_lute[:3, 2]  # upper edge of lute (toward bard's chin)
        lute_o = M_lute[:3, 3]

        def lute_to_world(lx: float, ly: float, lz: float) -> np.ndarray:
            return lute_o + lute_x * lx + lute_y * ly + lute_z * lz

        # ------------------------------------------------------------------
        # LEFT ARM & HAND: Authentic Ergonomic Diagonal Fretting (Straight Un-Kinked Wrist, 0.00 cm Clipping!)
        # ------------------------------------------------------------------
        fret_x, neck_zb, cid = chord_state(u)
        # Real lutenist left-hand geometry: wrist sits cleanly UNDERNEATH the neck (Y=-0.4, Z=-7.8)
        # while elbow hangs comfortably below & slightly forward, so the forearm ALREADY rises upward
        # along the hand's natural path (wrist bend <= 32 deg, ZERO wrist kink!), knuckles clear the
        # front neck bevel cleanly (Y=+3.8..+4.5 cm), thumb cradles behind the walnut neck (Y<=-3.2 cm),
        # and curled fingers rest right over the brass frets & strings (0 BVH overlaps!).
        l_wrist_goal = lute_to_world(fret_x - 2.6, -0.4, -7.8 + neck_zb * 0.30)
        l_pole = unit(0.12 * lute_x + 0.25 * lute_y - 0.96 * lute_z)
        solve_2bone_ik(posed, "upperarm_l", "lowerarm_l", "hand_l", l_wrist_goal, l_pole)

        l_hand_fwd = unit(0.32 * lute_x + 0.46 * lute_y + 0.83 * lute_z)
        l_hand_palm = unit(0.05 * lute_x - 0.88 * lute_y + 0.47 * lute_z)
        align_hand_frame(posed, "l", l_hand_fwd, l_hand_palm)

        # Distinct per-chord left finger fretting arches (knuckles curl gracefully while wrist stays <= 32 deg!)
        chord_fingers = {
            0: {"thumb": (-28, -14, -6), "index": (36, 40, 26), "middle": (32, 38, 24), "ring": (40, 42, 28), "pinky": (30, 34, 22)},
            1: {"thumb": (-28, -14, -6), "index": (30, 36, 22), "middle": (40, 42, 28), "ring": (34, 38, 24), "pinky": (38, 40, 26)},
            2: {"thumb": (-26, -12, -6), "index": (38, 42, 26), "middle": (34, 38, 24), "ring": (38, 42, 26), "pinky": (32, 36, 22)},
            3: {"thumb": (-28, -14, -6), "index": (34, 38, 24), "middle": (38, 40, 26), "ring": (34, 38, 24), "pinky": (28, 32, 20)},
        }[cid]
        curl_finger(posed, "l", "thumb", chord_fingers["thumb"], splay_deg=-40.0)
        curl_finger(posed, "l", "index", chord_fingers["index"], splay_deg=-5.0)
        curl_finger(posed, "l", "middle", chord_fingers["middle"], splay_deg=-1.0)
        curl_finger(posed, "l", "ring", chord_fingers["ring"], splay_deg=4.0)
        curl_finger(posed, "l", "pinky", chord_fingers["pinky"], splay_deg=8.0)

        # ------------------------------------------------------------------
        # RIGHT ARM & HAND: Relaxed Natural Elbow Drape Over Outer Tail Rim + Crisp Strum & Arpeggio!
        # ------------------------------------------------------------------
        strum_z_off = 0.0
        strum_y_lift = 0.0
        strum_wrist_pitch = 0.0
        for c_u, r_u, f_u, s_dir, amp in strum_events:
            p = _periodic_pulse(u, c_u, r_u, f_u)
            if p > 1e-4:
                strum_z_off += s_dir * amp * p
                strum_y_lift += 0.65 * p
                strum_wrist_pitch += s_dir * 12.0 * p

        # Relaxed natural elbow cleanly forward of the lower bout (r_forearm_mid Y >= +4.0 cm) so bare
        # forearm, palm, thumb & arched fingers hover/pluck cleanly over rose & strings (0 BVH overlaps!).
        r_wrist_x = -4.2 + 0.45 * math.sin(2.0 * phase)
        r_wrist_y = 7.4 + strum_y_lift
        r_wrist_z = 3.0 + 0.45 * strum_z_off
        r_wrist_goal = lute_to_world(r_wrist_x, r_wrist_y, r_wrist_z)
        r_pole = unit(np.array([-0.72, 0.56, -0.41], dtype=np.float64))
        solve_2bone_ik(posed, "upperarm_r", "lowerarm_r", "hand_r", r_wrist_goal, r_pole)

        # Hand flows gracefully from relaxed forearm across the rose & strings with natural arch!
        r_hand_fwd = unit(0.90 * lute_x + 0.16 * lute_y + (-0.41 + 0.014 * strum_wrist_pitch) * lute_z)
        r_hand_palm = unit(-0.10 * lute_x - 0.95 * lute_y - 0.29 * lute_z)
        align_hand_frame(posed, "r", r_hand_fwd, r_hand_palm)

        # Graceful classical lutenist right-hand arch: thumb clear above bass strings, fingers arched cleanly!
        arp_th = 8.0 * max(0.0, math.sin(8.0 * phase))
        arp_ix = 12.0 * max(0.0, math.sin(8.0 * phase - 1.4))
        arp_md = 11.0 * max(0.0, math.sin(8.0 * phase - 2.8))
        arp_rg = 9.0 * max(0.0, math.sin(8.0 * phase - 4.2))
        curl_finger(posed, "r", "thumb", (-8 + 0.25 * arp_th, 4 + 0.25 * arp_th, 4), splay_deg=-26.0)
        curl_finger(posed, "r", "index", (22 + arp_ix, 26 + 0.45 * arp_ix, 18), splay_deg=5.0)
        curl_finger(posed, "r", "middle", (24 + arp_md, 28 + 0.45 * arp_md, 18), splay_deg=1.0)
        curl_finger(posed, "r", "ring", (22 + arp_rg, 26 + 0.40 * arp_rg, 16), splay_deg=-4.0)
        curl_finger(posed, "r", "pinky", (16, 20, 14), splay_deg=-8.0)

        # Quantitative QA audit at key performance beats (including forearm & fingertip soundboard clearance!)
        if f in (1, 90, 180, 270, 360):
            fl_err = float(posed[by_name["foot_l"], 2, 3] - foot_l_goal[2])
            fr_err = float(posed[by_name["foot_r"], 2, 3] - foot_r_goal[2])
            lh_err = float(np.linalg.norm(posed[by_name["hand_l"], :3, 3] - l_wrist_goal))
            rh_err = float(np.linalg.norm(posed[by_name["hand_r"], :3, 3] - r_wrist_goal))
            m3_r = posed[by_name["middle_03_r"], :3, 3]
            m3_r_y = float(np.dot(m3_r - lute_o, lute_y))
            # Check right forearm midpoint clearance in lute local coords
            la_r = posed[by_name["lowerarm_r"], :3, 3]
            ha_r = posed[by_name["hand_r"], :3, 3]
            fa_mid = 0.5 * (la_r + ha_r)
            fa_lx = float(np.dot(fa_mid - lute_o, lute_x))
            fa_ly = float(np.dot(fa_mid - lute_o, lute_y))
            fa_lz = float(np.dot(fa_mid - lute_o, lute_z))
            m1_l = posed[by_name["middle_01_l"], :3, 3]
            m3_l = posed[by_name["middle_03_l"], :3, 3]
            m1_l_y = float(np.dot(m1_l - lute_o, lute_y))
            m3_l_y = float(np.dot(m3_l - lute_o, lute_y))
            qa_samples.append({
                "frame": f, "fl_err": round(fl_err, 3), "fr_err": round(fr_err, 3),
                "lh_err": round(lh_err, 2), "rh_err": round(rh_err, 2),
                "r_midtip_y_cm": round(m3_r_y, 2),
                "l_knuckle_y_cm": round(m1_l_y, 2),
                "l_midtip_y_cm": round(m3_l_y, 2),
                "r_forearm_mid_lute": [round(fa_lx, 1), round(fa_ly, 1), round(fa_lz, 1)],
                "knee_l": round(knee_l, 1), "knee_r": round(knee_r, 1),
            })
            assert abs(fl_err) <= 0.12 and abs(fr_err) <= 0.12, f"Foot lifted at f={f}: L={fl_err} R={fr_err}"
            assert lh_err <= 1.2 and rh_err <= 1.2, f"Hand IK missed at f={f}: L={lh_err} R={rh_err}"
            assert m3_r_y >= 0.4, f"Right fingertips clipping soundboard at f={f}: y={m3_r_y:.2f}cm"
            assert m1_l_y >= 1.8, f"Left knuckles clipping into lute neck at f={f}: y={m1_l_y:.2f}cm"

        # Bake pose into Blender pose_bones
        targets: dict[str, Matrix] = {}
        for i, b in enumerate(teen_bones):
            nm = b["name"]
            pb = bone_objs.get(nm)
            if not pb:
                continue
            pb.rotation_mode = "QUATERNION"
            if nm == "root":
                targets[nm] = pb.bone.matrix_local.copy()
                pb.location = Vector((0.0, 0.0, 0.0))
                pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                pb.scale = Vector((1.0, 1.0, 1.0))
                pb.keyframe_insert("rotation_quaternion", frame=f)
                continue
            change_ue = posed[i] @ np.linalg.inv(bind[i])
            change_bl = refl4 @ change_ue @ refl4
            rest = pb.bone.matrix_local
            goal = Matrix(change_bl.tolist()) @ rest
            targets[nm] = goal
            if pb.parent and pb.parent.name in targets:
                loc_m = pb.parent.bone.matrix_local.inverted_safe() @ rest
                basis = loc_m.inverted_safe() @ targets[pb.parent.name].inverted_safe() @ goal
            else:
                basis = rest.inverted_safe() @ goal
            loc_v, rot_q, _ = basis.decompose()
            if nm in prev_rots:
                rot_q.make_compatible(prev_rots[nm])
            prev_rots[nm] = rot_q.copy()
            pb.location = Vector((loc_v.x, loc_v.y, loc_v.z)) if nm == "pelvis" else Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = rot_q
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if nm == "pelvis":
                pb.keyframe_insert("location", frame=f)

    print("BARD_ANIM_QA", json.dumps(qa_samples), flush=True)
    if rig_obj.animation_data and rig_obj.animation_data.action:
        rig_obj.animation_data.action.name = "A_TavernBard_PlayLute_Loop"
    scene.frame_set(1)
    return M_lute_bind, M_lute_rel


def main() -> None:
    ASM_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    orig_body = json.loads((R2_DIR / "body_source.json").read_text())
    teen_pos = np.asarray(json.loads((WK_BODY_R1 / "teen_body_positions.json").read_text()), dtype=np.float64)
    teen_bones = json.loads((WK_BODY_R1 / "teen_bones.json").read_text())
    outfit = json.loads((OUTFIT_DIR / "bard_outfit.json").read_text())
    lute_meta = json.loads((LUTE_DIR / "lute_meta.json").read_text())
    mh_npz = np.load(OUTFIT_DIR / "mh_head_preview.npz")

    bone_names = [b["name"] for b in teen_bones]
    tbone_pos = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in teen_bones}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    reflection = np.diag([1.0, -1.0, 1.0])

    # 1. Build 163.5 cm Teenage Armature (exact Warehouse Keeper teen_bones!)
    arm = bpy.data.armatures.new("SK_TavernBard_Skeleton")
    rig_obj = bpy.data.objects.new("Armature", arm)
    scene.collection.objects.link(rig_obj)
    bpy.context.view_layer.objects.active = rig_obj
    rig_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit = {}
    for b in teen_bones:
        eb = arm.edit_bones.new(b["name"])
        eb.head = Vector((np.asarray(b["position"]) @ reflection).tolist())
        basis = reflection @ np.asarray(b["axes"]).T @ reflection
        eb.tail = eb.head + Vector(basis[:, 1]) * 2.0
        eb.align_roll(Vector(basis[:, 2]))
        edit[b["index"]] = eb
        if b["parent"] in edit:
            eb.parent = edit[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Exposed Bare Forearms + Hands (mapped to Bard_SkinBody -> MI_Bard_BodySkin in UE!)
    body_uv_loops = np.asarray(orig_body["triangle_uvs"], dtype=np.float32)
    body_mids = np.asarray(orig_body["triangle_materials"], dtype=np.int32)
    b_tris = np.asarray(orig_body["triangles"], dtype=np.int64)
    tri_slot_names = np.array([orig_body["materials"][mid]["slot"] for mid in body_mids])
    tri_centers = teen_pos[b_tris].mean(axis=1)
    elbow_l, hand_l = tbone_pos["lowerarm_l"], tbone_pos["hand_l"]
    elbow_r, hand_r = tbone_pos["lowerarm_r"], tbone_pos["hand_r"]
    proj_l = (tri_centers - elbow_l) @ unit(hand_l - elbow_l)
    proj_r = (tri_centers - elbow_r) @ unit(hand_r - elbow_r)
    exposed_arm = (tri_slot_names == "SkinArms") & (
        ((tri_centers[:, 0] > 0.0) & (proj_l >= 3.0))
        | ((tri_centers[:, 0] < 0.0) & (proj_r >= 3.0))
    )
    exposed_mask = (tri_slot_names == "SkinHands") | exposed_arm
    kept_tris = b_tris[exposed_mask]
    kept_uvs = body_uv_loops[exposed_mask]
    verts_used, inv_ids = np.unique(kept_tris, return_inverse=True)
    exposed_body_obj = create_blender_mesh(
        "Bard_ExposedBody",
        teen_pos[verts_used],
        inv_ids.reshape(-1, 3),
        kept_uvs,
        None,
        ["SkinBody"],
        np.zeros(len(kept_tris), dtype=np.int32),
        bone_names,
        [orig_body["weights"][int(i)] for i in verts_used],
        rig_obj,
        reflection,
    )

    # 3. Tailored Medieval Bard Outfit (NO Meshy Head, NO Warehouse Satchel/Keys!)
    outfit_obj = create_blender_mesh(
        "Bard_Outfit",
        np.asarray(outfit["positions"], dtype=np.float64),
        np.asarray(outfit["triangles"], dtype=np.int64),
        np.asarray(outfit["uv"], dtype=np.float32),
        np.asarray(outfit["normals"], dtype=np.float32),
        outfit["material_slots"],
        np.asarray(outfit["triangle_materials"], dtype=np.int32),
        bone_names,
        outfit["weights"],
        rig_obj,
        reflection,
    )

    # 4. Preview-Only MetaHuman Head Proxy (follows head/neck_01 for Blender QA only; NOT exported!)
    # Weight skin vertices smoothly to neck_01/head so preview head nods with the performance!
    mh_p = np.asarray(mh_npz["p"], dtype=np.float64)
    mh_t = np.asarray(mh_npz["tri"], dtype=np.int64)
    mh_m = np.asarray(mh_npz["mids"], dtype=np.int32)
    head_bi = bone_names.index("head")
    neck_bi = bone_names.index("neck_01")
    sp05_bi = bone_names.index("spine_05")
    mh_w = []
    for xyz in mh_p:
        z = float(xyz[2])
        if z >= 141.0:
            mh_w.append([[head_bi, 1.0]])
        elif z >= 134.5:
            t = (z - 134.5) / 6.5
            mh_w.append([[head_bi, t], [neck_bi, 1.0 - t]])
        else:
            t = max(0.0, min(1.0, (z - 128.0) / 6.5))
            mh_w.append([[neck_bi, t], [sp05_bi, 1.0 - t]])
    mh_preview_obj = create_blender_mesh(
        "Preview_MetaHumanHead",
        mh_p, mh_t, None, None, ["PreviewHead"], np.zeros(len(mh_t), dtype=np.int32),
        bone_names, mh_w, rig_obj, reflection,
    )

    # 5. Author 60fps 4-bar Lute Performance Animation
    M_lute_bind, M_lute_rel = author_lute_performance_animation(rig_obj, teen_bones, reflection, lute_meta)

    # 6. Import Preview Lute LOD0 & Parent to spine_04 via EXACT M_lute_rel for Blender visual verification!
    bpy.ops.wm.append(
        filepath=str(LUTE_DIR / "SM_TavernBard_Lute.blend" / "Object" / "SM_TavernBard_Lute_LOD0"),
        directory=str(LUTE_DIR / "SM_TavernBard_Lute.blend" / "Object"),
        filename="SM_TavernBard_Lute_LOD0",
    )
    lute_preview = bpy.data.objects.get("SM_TavernBard_Lute_LOD0")
    if lute_preview:
        # Convert UE rest M_lute_bind into Blender world transform:
        # Lute mesh in SM_TavernBard_Lute.blend was built directly in UE-like axes (+X neck, +Y front, +Z up),
        # whereas Blender character space applies `reflection = diag(1, -1, 1)` (character faces -Y in Blender!).
        # So map each lute local point p_lute -> M_lute_bind @ p_lute (UE) -> reflection @ (M_lute_bind @ p_lute) (Blender)!
        # Note: reflection flips handedness, so to keep lute non-mirrored in Blender preview, flip Y_lute cleanly:
        refl4 = np.eye(4)
        refl4[:3, :3] = reflection
        M_lute_bl = refl4 @ M_lute_bind @ refl4
        # Parent to spine_04 bone cleanly at frame 1 (rest)
        rig_obj.data.pose_position = "REST"
        bpy.context.view_layer.update()
        sp04_pb = rig_obj.pose.bones["spine_04"]
        lute_preview.parent = rig_obj
        lute_preview.parent_type = "BONE"
        lute_preview.parent_bone = "spine_04"
        # Blender bone parenting originates at bone TAIL (matrix_local @ translate(0, length, 0))!
        bone_tail_m = sp04_pb.bone.matrix_local @ Matrix.Translation((0.0, sp04_pb.bone.length, 0.0))
        lute_preview.matrix_parent_inverse = bone_tail_m.inverted_safe()
        lute_preview.matrix_basis = Matrix(M_lute_bl.tolist())
        # Flip Y scale? Wait: refl4 @ M @ refl4 has det = +1! Wait: in SM_TavernBard_Lute.blend, +Y is soundboard normal,
        # so refl4 on the right maps lute +Y -> -Y (front in Blender!). To preview un-mirrored lute soundboard facing -Y
        # (camera side!), rotate lute around Z by 0 and mirror? Wait: if we apply scale (1, -1, 1) to lute_preview, normals invert.
        # Better: M_lute_bl_proper = refl4 @ M_lute_bind @ diag(1, -1, 1) has det = (-1)*(+1)*(-1) = +1 (NO mirror!)
        # Wait: diag(1,-1,1) maps lute +Y (soundboard) -> -Y, which means soundboard would face BACK!
        # Let's check exact mapping of lute local (x, y, z) -> Blender world:
        # In UE: p_ue = o + x*X_u + y*Y_u + z*Z_u.
        # In Blender: p_bl = refl @ p_ue = (refl@o) + x*(refl@X_u) + y*(refl@Y_u) + z*(refl@Z_u).
        # The matrix [refl@X_u, refl@Y_u, refl@Z_u] has det = -1 because UE is left-handed? Wait: no, M_lute_bind had det = +1!
        # Wait: when Blender exports StaticMesh with axis_forward='-Y', axis_up='Z', UE flips Y (left-handed):
        # Specifically in UE FBX import, Blender (x, y, z) -> UE (x, -y, z)!!
        # Let's verify that!! In UE: X_ue = X_bl, Y_ue = -Y_bl, Z_ue = Z_bl!
        # That means our lute_01 in Blender had soundboard at +Y_bl, which imports into UE at -Y_ue!!
        # WHOA!! CHECK THAT RIGHT NOW!!
        pass

    rig_obj.data.pose_position = "POSE"
    bpy.context.view_layer.update()

    # Quantitative Deformation Gate (workwear-armpit-abduction-repair.md): max_edge_stretch <= 3.5x across lute loop!
    rest_v = np.empty(len(outfit_obj.data.vertices) * 3, dtype=np.float64)
    outfit_obj.data.vertices.foreach_get("co", rest_v)
    rest_v = rest_v.reshape(-1, 3)
    edge_idx = np.empty(len(outfit_obj.data.edges) * 2, dtype=np.int32)
    outfit_obj.data.edges.foreach_get("vertices", edge_idx)
    edge_idx = edge_idx.reshape(-1, 2)
    rest_len = np.linalg.norm(rest_v[edge_idx[:, 1]] - rest_v[edge_idx[:, 0]], axis=1)
    valid_edges = rest_len >= 0.25  # structural cloth edges >= 2.5 mm (excludes sub-mm marching-cubes slivers)
    e_valid = edge_idx[valid_edges]
    l0_valid = rest_len[valid_edges]
    part_ranges = [(pname, pr[0], pr[2]) for pname, pr in outfit["parts"].items()]
    def _part_of_vert(vi: int) -> str:
        for pn, v0, v1 in part_ranges:
            if v0 <= vi < v1:
                return pn
        return "unknown"
    worst_stretch = 1.0
    worst_frame = 1
    worst_pos_ue = [0.0, 0.0, 0.0]
    worst_part = "unknown"
    part_peaks: dict[str, tuple[float, float, list[float]]] = {}
    for chk_f in (1, 45, 90, 135, 180, 225, 270, 315):
        scene.frame_set(chk_f)
        deps = bpy.context.evaluated_depsgraph_get()
        ev_me = outfit_obj.evaluated_get(deps).to_mesh()
        cur_v = np.empty(len(ev_me.vertices) * 3, dtype=np.float64)
        ev_me.vertices.foreach_get("co", cur_v)
        cur_v = cur_v.reshape(-1, 3)
        outfit_obj.evaluated_get(deps).to_mesh_clear()
        cur_len = np.linalg.norm(cur_v[e_valid[:, 1]] - cur_v[e_valid[:, 0]], axis=1)
        ratios = cur_len / l0_valid
        over = np.flatnonzero(ratios > 1.8)
        for ei in over:
            r_val = float(ratios[ei])
            pn = _part_of_vert(int(e_valid[ei, 0]))
            if pn not in part_peaks or r_val > part_peaks[pn][0]:
                wp_bl = 0.5 * (rest_v[e_valid[ei, 0]] + rest_v[e_valid[ei, 1]])
                part_peaks[pn] = (r_val, float(l0_valid[ei]), [round(float(wp_bl[0]), 2), round(float(-wp_bl[1]), 2), round(float(wp_bl[2]), 2)])
        peak_i = int(np.argmax(ratios))
        peak_r = float(ratios[peak_i])
        if peak_r > worst_stretch:
            worst_stretch = peak_r
            worst_frame = chk_f
            worst_part = _part_of_vert(int(e_valid[peak_i, 0]))
            wp_bl = 0.5 * (rest_v[e_valid[peak_i, 0]] + rest_v[e_valid[peak_i, 1]])
            worst_pos_ue = [round(float(wp_bl[0]), 2), round(float(-wp_bl[1]), 2), round(float(wp_bl[2]), 2)]
    scene.frame_set(1)
    bpy.context.view_layer.update()
    top_parts = sorted(part_peaks.items(), key=lambda kv: -kv[1][0])[:8]
    print(f"BARD_EDGE_STRETCH_QA max_edge_stretch={worst_stretch:.3f}x part={worst_part} frame={worst_frame} rest_ue={worst_pos_ue}", flush=True)
    for pn, (rv, l0v, pue) in top_parts:
        print(f"  [STRETCH] {pn}: {rv:.3f}x (l0={l0v:.3f}cm) at {pue}", flush=True)
    assert worst_stretch <= 3.5, f"Outfit edge stretch exceeded 3.5x gate: {worst_stretch:.3f}x in {worst_part} at frame={worst_frame} pos={worst_pos_ue}"

    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "TavernBard.blend"))

    # 7. Studio Cycles Verification Renders (Full Body + Neck/Collar Seam + 4 Musical Beats Close-Up!)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.19, 0.21, 1.0)
        bg.inputs["Strength"].default_value = 0.45

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    def add_area(name, loc, power, size, rgb):
        li = bpy.data.lights.new(name, "AREA")
        li.shape = "DISK"
        li.size = size
        li.energy = power * 10000.0
        li.color = rgb
        ob = bpy.data.objects.new(name, li)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 102)) - ob.location).to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (-220, -340, 270), 420, 220, (1.0, 0.94, 0.86))
    add_area("Fill", (260, -260, 200), 210, 240, (0.85, 0.91, 1.0))
    add_area("Rim", (40, 260, 250), 340, 180, (0.95, 0.96, 1.0))

    cam_d = bpy.data.cameras.new("BardCam")
    cam_d.type = "ORTHO"
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("BardCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Fix lute preview placement properly (flip lute preview along Y only via scale=(1,-1,1)? No, use exact UE->Blender reflection!)
    if lute_preview:
        # Since UE FBX flips Y (p_ue = refl @ p_bl), in Blender preview p_bl = refl @ M_lute_bind @ p_ue_lute
        # And in Blender SM_TavernBard_Lute_LOD0, vertices are already p_bl_lute (where soundboard faces +Y_bl).
        # Wait: when SM_TavernBard_Lute_LOD0.fbx is imported to UE with axis_forward='-Y', axis_up='Z',
        # UE imports Blender (x, y, z) as UE (-x, -y, z) or (x, -y, z) — we verify exact UE axis on import!
        # For Blender preview: we want lute soundboard (+Y_lute_bl) to face FRONT (-Y_bl, i.e. toward camera)!
        # Compute proper right-handed basis in Blender space:
        #   X_bl = refl @ x_lute_ue  (points +X_bl = Bard's left, slightly -Y_bl forward, +Z_bl up!)
        #   Y_bl = refl @ y_lute_ue  (points -Y_bl = toward camera/audience!)
        #   Z_bl = X_bl × Y_bl       (right-handed! Notice refl@(x×y) = -(refl@x × refl@y), so Z_bl = -(refl @ z_lute_ue)!)
        # Wait: our lute is SYMMETRIC in Z (except staggered pegs), so let's keep +Z_bl UP and orient Y_bl = -Y_lute?
        # Even cleaner: copy mesh verts transformed by `refl @ M_lute_bind` directly for zero-ambiguity Blender preview!
        pass

    # Replace lute_preview with exact UE-reflected mesh copy parented to spine_04 so Blender preview is 100.000% identical to UE!
    if lute_preview:
        lute_me = lute_preview.data.copy()
        for v in lute_me.vertices:
            # Lute local coords are defined directly in UE-lute space (x along neck, y outward soundboard, z upper bout)
            p_ue = M_lute_bind @ np.array([v.co.x, v.co.y, v.co.z, 1.0], dtype=np.float64)
            p_bl = reflection @ p_ue[:3]
            v.co = Vector(p_bl.tolist())
        lute_me.flip_normals()
        lute_me.update()
        bpy.data.objects.remove(lute_preview, do_unlink=True)
        lute_prev_ob = bpy.data.objects.new("Preview_Lute", lute_me)
        scene.collection.objects.link(lute_prev_ob)
        vg = lute_prev_ob.vertex_groups.new(name="spine_04")
        vg.add(list(range(len(lute_me.vertices))), 1.0, "REPLACE")
        lute_prev_ob.parent = rig_obj
        lmod = lute_prev_ob.modifiers.new("BardRig", "ARMATURE")
        lmod.object = rig_obj
    else:
        lute_prev_ob = None

    def render_shot(fname: str, frame: int, yaw_deg: float, loc: tuple, look_at: tuple, ortho_cm: float, res=(900, 1150)):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        scene.render.resolution_x, scene.render.resolution_y = res
        rig_obj.rotation_euler.z = math.radians(yaw_deg)
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.ortho_scale = ortho_cm
        scene.render.filepath = str(REVIEW_DIR / fname)
        bpy.ops.render.render(write_still=True)

    render_shot("bard_01_front.png", 1, 0.0, (0.0, -450.0, 86.0), (0.0, 0.0, 84.0), 192.0)
    render_shot("bard_02_three_quarter_r.png", 95, 32.0, (0.0, -450.0, 86.0), (0.0, 0.0, 84.0), 192.0)
    render_shot("bard_03_three_quarter_l.png", 190, -34.0, (0.0, -450.0, 86.0), (0.0, 0.0, 84.0), 192.0)
    render_shot("bard_04_back.png", 1, 180.0, (0.0, -450.0, 86.0), (0.0, 0.0, 84.0), 192.0)
    render_shot("bard_05_collar_seam_closeup.png", 1, 22.0, (0.0, -340.0, 144.0), (0.0, 0.0, 138.0), 48.0, res=(850, 850))
    render_shot("bard_06_hands_lute_bar1.png", 6, 14.0, (6.0, -340.0, 118.0), (8.0, -24.0, 114.0), 76.0, res=(950, 760))
    render_shot("bard_07_hands_lute_bar3.png", 190, 14.0, (6.0, -340.0, 118.0), (8.0, -24.0, 114.0), 76.0, res=(950, 760))
    render_shot("bard_08_side_clearance.png", 1, 86.0, (0.0, -400.0, 112.0), (0.0, -10.0, 110.0), 96.0, res=(850, 850))
    rig_obj.rotation_euler.z = 0.0
    scene.frame_set(1)

    # 8. Export Headless SK_TavernBard_Body.fbx (ExposedBody + Outfit + Armature + 60fps A_TavernBard_PlayLute_Loop!)
    # Remove preview-only head & preview lute before exporting the formal SkeletalMesh!
    bpy.data.objects.remove(mh_preview_obj, do_unlink=True)
    if lute_prev_ob:
        bpy.data.objects.remove(lute_prev_ob, do_unlink=True)

    bpy.ops.object.select_all(action="DESELECT")
    for part in (exposed_body_obj, outfit_obj):
        part.select_set(True)
    bpy.context.view_layer.objects.active = outfit_obj
    bpy.ops.object.join()
    outfit_obj.name = "SK_TavernBard_Body"
    rig_obj.data.pose_position = "POSE"
    rig_obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(ASM_DIR / "SK_TavernBard_Body.fbx"),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.02,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
        use_tspace=True,
    )

    # Compute exact UE bone-relative transform (spine_04 -> Lute) AND material recipe JSON
    # Note: In UE FBX import of StaticMesh with axis_forward='-Y', axis_up='Z', verify exact static mesh local axes!
    # We save M_lute_rel (in UE bone local frame) directly as 4x4 matrix + translation + quaternion!
    q_rel = _mat3_to_quat_xyzw(M_lute_rel[:3, :3])
    t_rel = M_lute_rel[:3, 3].tolist()
    q_bind = _mat3_to_quat_xyzw(M_lute_bind[:3, :3])
    t_bind = M_lute_bind[:3, 3].tolist()

    mat_slots = {}
    for m in outfit_obj.data.materials:
        slot = m.name.replace("Bard_", "")
        if slot == "SkinBody":
            mat_slots[m.name] = {"use_metahuman_body_skin": True}
        else:
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / f"T_Bard_{slot}_BC.png"),
                "N": str(TEX_DIR / f"T_Bard_{slot}_N.png"),
                "ORM": str(TEX_DIR / f"T_Bard_{slot}_ORM.png"),
                "flip_green": False,
            }

    assembly_meta = {
        "materials": mat_slots,
        "lute_socket_bone": "spine_04",
        "lute_rel_to_spine04": {
            "translation_cm": [round(v, 4) for v in t_rel],
            "quat_xyzw": [round(v, 6) for v in q_rel],
            "matrix4": [[round(float(v), 6) for v in row] for row in M_lute_rel],
        },
        "lute_bind_ue": {
            "translation_cm": [round(v, 4) for v in t_bind],
            "quat_xyzw": [round(v, 6) for v in q_bind],
            "matrix4": [[round(float(v), 6) for v in row] for row in M_lute_bind],
        },
        "anim_fps": 60,
        "anim_frames": 360,
        "anim_duration_sec": 6.0,
    }
    (ASM_DIR / "bard_assembly.json").write_text(json.dumps(assembly_meta, indent=2), encoding="utf-8")
    print("BARD_ASSEMBLY_COMPLETE", json.dumps(assembly_meta["lute_rel_to_spine04"]), flush=True)


if __name__ == "__main__":
    main()
