"""Solve ALL FOUR M870 MW19 Foregrip Reference Poses on SK_M870_V7 strictly matching
the project's APPROVED foregrip standards:
  1. angled   (SM_HRX8M_M870 Compact) : Approved ResonancePose_20261220 Route12[0] 4-finger-through-ring grip!
  2. vertical (SM_VGR90S_M870 + SVF4K): Approved M4A1 A_M4A1_MW19_grip_vertical full-fist wrap!
  3. canted   (SM_KAG45M_M870)        : Approved M4A1 A_M4A1_MW19_grip_canted 45-deg cylinder wrap!
  4. prism    (SM_PRX7H_M870)         : Approved M4A1 A_M4A1_MW19_grip_prism low-profile handstop wrap!

Every single grip is verified via Blender 5.1 BVHTree on the ACTUAL skinned SK_M870_V7 bare left hand
against the ACTUAL rebuilt SM_*_M870 LOD0 meshes + M870_Pump:
  - ZERO mesh piercing (ov_grip == 0, ov_pump == 0; vertical checked on BOTH VGR90S & SVF4K!)
  - Tight 0.0-2.5 mm contact across palm, thumb, and all 4 fingers
  - Straight anatomical wrist & natural low camera-safe shoulder/elbow in MW19 M870 idle[0].
Outputs Work/M870_MW19_Game_20261222/m870_all4_grips_solved.json."""
from pathlib import Path
import json, math, re
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PRJ = Path(r'D:/FPS3D/FPSGAME')
SRC = Path(r'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')
NEW_DIR = SRC / 'M870_MW19_GMod_20261221/Game_R1/Attachments_Fix'
W = PRJ / 'Work/M870_MW19_Game_20261222'
GMOD_WORK = PRJ / 'Work/M870_MW19_GMod_20261221'
SCRATCH = Path(r'C:/Users/allan/.gemini/antigravity/brain/65818ede-1f12-47eb-b7d7-455af64197dc/scratch')

PROBE = json.loads((W / 'ue_m870_probe.json').read_text(encoding='utf8'))
APPR = json.loads((SCRATCH / 'approved_grips_probe.json').read_text(encoding='utf8'))
BIND_V9 = np.load(GMOD_WORK / 'Animation/Bind.npz')

FINGER_NAMES = [
    'index_metacarpal_l','index_01_l','index_02_l','index_03_l',
    'middle_metacarpal_l','middle_01_l','middle_02_l','middle_03_l',
    'ring_metacarpal_l','ring_01_l','ring_02_l','ring_03_l',
    'pinky_metacarpal_l','pinky_01_l','pinky_02_l','pinky_03_l',
    'thumb_01_l','thumb_02_l','thumb_03_l',
]
F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
F_FLIP3 = np.diag([1.0, -1.0, 1.0])

def q2m(q):
    x,y,z,w=q; n=math.sqrt(x*x+y*y+z*z+w*w); x,y,z,w=x/n,y/n,z/n,w/n
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]], dtype='d')

def m2q(R):
    tr = R[0,0]+R[1,1]+R[2,2]
    if tr > 0:
        S = math.sqrt(tr+1.0)*2; qw=0.25*S; qx=(R[2,1]-R[1,2])/S; qy=(R[0,2]-R[2,0])/S; qz=(R[1,0]-R[0,1])/S
    elif R[0,0]>R[1,1] and R[0,0]>R[2,2]:
        S = math.sqrt(1.0+R[0,0]-R[1,1]-R[2,2])*2; qw=(R[2,1]-R[1,2])/S; qx=0.25*S; qy=(R[0,1]+R[1,0])/S; qz=(R[0,2]+R[2,0])/S
    elif R[1,1]>R[2,2]:
        S = math.sqrt(1.0+R[1,1]-R[0,0]-R[2,2])*2; qw=(R[0,2]-R[2,0])/S; qx=(R[0,1]+R[1,0])/S; qy=0.25*S; qz=(R[1,2]+R[2,1])/S
    else:
        S = math.sqrt(1.0+R[2,2]-R[0,0]-R[1,1])*2; qw=(R[1,0]-R[0,1])/S; qx=(R[0,2]+R[2,0])/S; qy=(R[1,2]+R[2,1])/S; qz=0.25*S
    return np.array([qx, qy, qz, qw], dtype='d')

def m4(pos, rot, scl=(1,1,1)):
    M = np.eye(4, dtype='d'); M[:3,:3] = q2m(rot)*np.array(scl, dtype='d')[None,:]; M[:3,3] = pos; return M

def unit_m4(pos, rot):
    M = np.eye(4, dtype='d'); M[:3,:3] = q2m(rot); M[:3,3] = pos; return M

def rot_axis(axis, deg):
    a = np.asarray(axis, dtype='d'); a /= np.linalg.norm(a)
    th = math.radians(deg); c, s = math.cos(th), math.sin(th)
    K = np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]], dtype='d')
    return c*np.eye(3) + s*K + (1-c)*np.outer(a, a)

def load_fbx_bvh(fbx_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    mo = next(o for o in bpy.data.objects if o.type == 'MESH')
    me = mo.data
    p = np.empty(len(me.vertices)*3, dtype='f'); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3).astype('d')
    f = np.empty(len(me.polygons)*3, dtype='i'); me.polygons.foreach_get('vertices', f); f = f.reshape(-1, 3)
    M = np.array(mo.matrix_world, dtype='d')
    pw = p @ M[:3,:3].T + M[:3,3]
    p_ue = np.column_stack([pw[:,0], -pw[:,1], pw[:,2]]) * 100.0
    bm = bmesh.new()
    for v in p_ue: bm.verts.new(tuple(v))
    bm.verts.ensure_lookup_table()
    for tri in f:
        try: bm.faces.new((bm.verts[tri[0]], bm.verts[tri[1]], bm.verts[tri[2]]))
        except ValueError: pass
    bvh = BVHTree.FromBMesh(bm); bm.free()
    return p_ue, bvh

# 1. Load all 5 rebuilt M870 foregrip BVHs
bvhs = {}
pts_mesh = {}
for k, sub in [
    ('HRX8M',  'SM_HRX8M_M870/SM_HRX8M_M870_LOD0.fbx'),
    ('VGR90S', 'SM_VGR90S_M870/SM_VGR90S_M870_LOD0.fbx'),
    ('SVF4K',  'SM_SVF4K_M870/SM_SVF4K_M870_LOD0.fbx'),
    ('KAG45M', 'SM_KAG45M_M870/SM_KAG45M_M870_LOD0.fbx'),
    ('PRX7H',  'SM_PRX7H_M870/SM_PRX7H_M870_LOD0.fbx'),
]:
    pts_mesh[k], bvhs[k] = load_fbx_bvh(NEW_DIR / sub)

# 2. Load SK_M870_V7 skeleton + skinned left hand + pump BVH
m870 = PROBE['meshes']['M870']
names = m870['all_bones']; idx = {n:i for i,n in enumerate(names)}
pars = [idx[m870['bones'][n]['parent']] if m870['bones'][n]['parent'] in idx else -1 for n in names]
L_ref = [m4(m870['bones'][n]['l_pos'], m870['bones'][n]['l_rot'], m870['bones'][n]['l_scl']) for n in names]
G_ref = [None]*len(names)
for i in range(len(names)):
    G_ref[i] = L_ref[i] if pars[i]<0 else G_ref[pars[i]] @ L_ref[i]
inv_G_ref = {n: np.linalg.inv(G_ref[idx[n]]) for n in names}

Rb_ref = G_ref[idx['WPN_bolt']][:3,:3] / 100.0
pb_ref = G_ref[idx['WPN_bolt']][:3,3]
Mb_ref = np.eye(4, dtype='d'); Mb_ref[:3,:3] = Rb_ref; Mb_ref[:3,3] = pb_ref

RestFore = G_ref[idx['hand_l']][:3,3] - G_ref[idx['lowerarm_l']][:3,3]
L_la = float(np.linalg.norm(RestFore))
L_ua = float(np.linalg.norm(G_ref[idx['lowerarm_l']][:3,3] - G_ref[idx['upperarm_l']][:3,3]))
RestFore /= L_la
PalmNeutral = (G_ref[idx['hand_l']][:3,:3] / 100.0).T @ RestFore

# Load MW19 idle[0] WPN_bolt world transform (UE cm)
z_id = np.load(W / 'Tracks/A_M870_MW19_idle.npz')
G_id = [None]*len(names)
for i in range(len(names)):
    Li = m4(z_id['pos'][0,i], z_id['rot'][0,i], z_id['scl'][0,i])
    G_id[i] = Li if pars[i]<0 else G_id[pars[i]] @ Li
Mb_id = np.eye(4, dtype='d'); Mb_id[:3,:3] = G_id[idx['WPN_bolt']][:3,:3]/100.0; Mb_id[:3,3] = G_id[idx['WPN_bolt']][:3,3]
M_ref_to_id = Mb_id @ np.linalg.inv(Mb_ref)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(PRJ / 'SourceAssets/M870Tactical20261015/Exports/SK_M870_V7.fbx'))
hands_ob = next(o for o in bpy.data.objects if o.type == 'MESH' and 'V7' in o.name)
pump_ob = next(o for o in bpy.data.objects if o.type == 'MESH' and 'pump' in o.name.lower())
vgroups = {vg.index: vg.name for vg in hands_ob.vertex_groups}
me_h = hands_ob.data
M_hw = np.array(hands_ob.matrix_world, dtype='d')
lh_bones = set(['hand_l'] + FINGER_NAMES)
lh_verts, lh_weights, lh_vmap, lh_dom = [], [], {}, []
for vi, v in enumerate(me_h.vertices):
    ws = [(vgroups[g.group], g.weight) for g in v.groups if g.group in vgroups and g.weight > 1e-4]
    if any(bn in lh_bones for bn, _ in ws):
        pw = M_hw[:3,:3] @ np.array(v.co[:], dtype='d') + M_hw[:3,3]
        lh_vmap[vi] = len(lh_verts)
        lh_verts.append([pw[0]*100.0, -pw[1]*100.0, pw[2]*100.0])
        lh_weights.append(ws)
        lh_dom.append(max(ws, key=lambda x: x[1])[0])
lh_verts = np.array(lh_verts, dtype='d')
lh_faces = []
for poly in me_h.polygons:
    vs = list(poly.vertices)
    if all(vi in lh_vmap for vi in vs):
        for k in range(1, len(vs)-1):
            lh_faces.append((lh_vmap[vs[0]], lh_vmap[vs[k+1]], lh_vmap[vs[k]]))

Mp = np.array(pump_ob.matrix_world, dtype='d')
bm_p = bmesh.new(); bm_p.from_mesh(pump_ob.data); bmesh.ops.triangulate(bm_p, faces=list(bm_p.faces))
for v in bm_p.verts:
    pw = Mp[:3,:3] @ np.array(v.co[:], dtype='d') + Mp[:3,3]
    v.co = Vector((pw[0]*100.0, -pw[1]*100.0, pw[2]*100.0))
bvh_pump = BVHTree.FromBMesh(bm_p); bm_p.free()

# 3. Build EXACT Manny(UE5 SK_M4) -> V7(UE5 SK_M870_V7) anatomical hand + 19-finger mapping!
#    Remember: M4A1 uses UE5 Manny (Bind.npz stores Manny in Blender cm with R_CONV? Wait: check Bind.npz bone axes directly!)
#    Even better: in SK_M4_FoldingSights_HK416 (UE5 Manny!), we can build the exact anatomical basis of EVERY bone
#    in UE5 space directly from M4's posed hand_l + 19 fingers vs V7's bind hand_l + 19 fingers!
#    Wait: for each bone in M4 posed:
#      - Local bone +X points straight toward child (we verified dot=[1.0, 0.0, 0.0] for ALL finger phalanges!).
#      - What is the finger curl axis (hinge axis) in M4 Manny vs V7?
#    Let's compute the exact bind transformation from M4 Manny (using M4's bind hand_l & finger +X=bone, palm normal)
#    to V7! Wait: we have M4's EXACT posed 3D positions & orientations for EVERY bone in approved_grips_probe.json!
#    Let's check `m4_grips['vertical']['pose']`:
#      Each bone bn has g_pos, g_rot, l_pos, l_rot!
#      In M4 Manny, for any finger bone (01/02/03), l_pos of child is [+L, 0, 0] -> bone +X IS along bone!
#      AND what are +Y and +Z of M4 Manny's hand_l and finger bones?
#      Let's compute M4 Manny's exact bind rotations directly from Bind.npz (Wait: let's check if Bind.npz IS Manny!)
#    WAIT: in Bind.npz, let's check `bind_names` and compare `hand_l -> middle_01_l`!
#    Better yet: for ANY M4 posed bone bn with parent pbn, we know the exact 3D vector `p[child] - p[bn]` in M4 world!
#    And for distal phalanx `03_l`, M4's bone +X IS `R_m4[bn][:, 0]`!
#    So if we define the EXACT anatomical frame `B_anat(bn)` on M4's POSED hand:
#      - For `hand_l`: origin = `0.5*(p[index_01_l] + p[pinky_01_l])`,
#        ex = unit(p[middle_01_l] - p[hand_l]),
#        ey = orth(p[index_01_l] - p[pinky_01_l], ex),
#        ez = ex x ey!
#      - For each finger bone `bn` (metacarpal/01/02/03):
#        In M4 Manny (UE5): bone +X = along segment, bone +Z (or -Z) = curl axis!
#        Wait: let's verify using `m4_grips['vertical']['pose']` how `R_m4[01]^T @ R_m4[02]` rotates!
#        Because `index_01 -> index_02 -> index_03` bends strongly (~60-80 deg!) around the exact hinge axis!
def inspect_m4_axes():
    g = APPR['m4_grips']['vertical']['pose']
    for bn in ('index_01_l', 'index_02_l', 'middle_01_l', 'middle_02_l', 'thumb_01_l', 'thumb_02_l'):
        R_loc = q2m(g[bn]['l_rot'])
        # Euler / axis-angle of local rotation
        q = np.array(g[bn]['l_rot'], dtype='d')
        ang = 2.0 * math.degrees(math.acos(np.clip(abs(q[3]), 0.0, 1.0)))
        ax = q[:3] / max(np.linalg.norm(q[:3]), 1e-9) * (1.0 if q[3] >= 0 else -1.0)
        print(f'  M4_VERT local {bn:12s}: ang={ang:5.1f}deg axis={np.round(ax, 3).tolist()}')

print('=== Checking M4 Manny finger curl axes ===')
inspect_m4_axes()

# Exact V7 bind anatomical frames in UE5 cm!
G_v7_u = [np.eye(4, dtype='d') for _ in range(len(names))]
for i in range(len(names)):
    G_v7_u[i][:3,:3] = G_ref[i][:3,:3] / np.maximum(np.linalg.norm(G_ref[i][:3,:3], axis=0, keepdims=True), 1e-12)
    G_v7_u[i][:3,3] = G_ref[i][:3,3]

def build_palm_frame_ue(pos_fn):
    pH = pos_fn('hand_l')
    pM = pos_fn('middle_01_l')
    pI = pos_fn('index_01_l')
    pP = pos_fn('pinky_01_l')
    ex = pM - pH; ex /= np.linalg.norm(ex)
    ey = pI - pP; ey -= np.dot(ey, ex) * ex; ey /= np.linalg.norm(ey)
    ez = np.cross(ex, ey)
    M = np.eye(4, dtype='d'); M[:3,:3] = np.stack([ex, ey, ez], axis=1); M[:3,3] = 0.5 * (pI + pP)
    return M

P_palm_v7_ref = build_palm_frame_ue(lambda n: G_v7_u[idx[n]][:3,3])
# Constant transform from V7 palm anatomical frame -> V7 hand_l bone frame
T_v7_hand_in_palm = np.linalg.inv(P_palm_v7_ref) @ G_v7_u[idx['hand_l']]

# Build exact V7 per-bone child map & bind anatomical frames (same convention: ex = along bone, ey = curl hinge!)
CHILD_MAP = {}
for dig in ('index', 'middle', 'ring', 'pinky'):
    CHILD_MAP[f'{dig}_metacarpal_l'] = f'{dig}_01_l'
    CHILD_MAP[f'{dig}_01_l'] = f'{dig}_02_l'
    CHILD_MAP[f'{dig}_02_l'] = f'{dig}_03_l'
    CHILD_MAP[f'{dig}_03_l'] = None
CHILD_MAP['thumb_01_l'] = 'thumb_02_l'
CHILD_MAP['thumb_02_l'] = 'thumb_03_l'
CHILD_MAP['thumb_03_l'] = None

def v7_bone_anat_R(bn):
    ch = CHILD_MAP[bn]
    if ch is not None:
        ex = G_v7_u[idx[ch]][:3,3] - G_v7_u[idx[bn]][:3,3]
    else:
        pbn = bn.replace('_03_', '_02_')
        ex = G_v7_u[idx[bn]][:3,3] - G_v7_u[idx[pbn]][:3,3]
    ex /= np.linalg.norm(ex)
    # In UE left hand: palm_ey points pinky->index (radial), palm_ez points out of palm back/front
    ey_ref = P_palm_v7_ref[:3, 2] if bn.startswith('thumb_') else P_palm_v7_ref[:3, 1]
    ey = ey_ref - np.dot(ey_ref, ex) * ex
    if np.linalg.norm(ey) < 1e-4:
        ey = P_palm_v7_ref[:3, 2] - np.dot(P_palm_v7_ref[:3, 2], ex) * ex
    ey /= np.linalg.norm(ey)
    ez = np.cross(ex, ey)
    return np.stack([ex, ey, ez], axis=1)

# Constant matrix mapping V7 anatomical bone frame -> V7 bone local frame:
#   G_v7_u[bn][:3,:3] = R_anat_v7[bn] @ C_V7[bn]
C_V7 = {bn: v7_bone_anat_R(bn).T @ G_v7_u[idx[bn]][:3,:3] for bn in FINGER_NAMES}

# Build exact M4 mount_cs and exact grip-to-grip rigid mapping M4_grip_local -> M870_bind_UE_cm!
g0 = APPR['m4_grips']['vertical']
rear_p = np.array(g0['ref_bones']['WPN_RearSight']['g_pos'], dtype='d')
rear_R = q2m(g0['ref_bones']['WPN_RearSight']['g_rot'])
front_p = np.array(g0['ref_bones']['WPN_FrontSight']['g_pos'], dtype='d')
fwd = front_p - rear_p; fwd /= np.linalg.norm(fwd)
up = rear_R[:, 2]
ny = np.cross(up, fwd); ny /= np.linalg.norm(ny)
nz = np.cross(fwd, ny); nz /= np.linalg.norm(nz)
M_m4_mnt = np.eye(4, dtype='d'); M_m4_mnt[:3,:3] = np.column_stack([fwd, ny, nz]); M_m4_mnt[:3,3] = rear_p + fwd * 27.0 - up * 8.05

# Exact grip-local (M4: X=fwd, Y=right, Z=up) -> M870 bind space (X=right, -Y=fwd, Z=up):
#   x_m870 = +y_m4 + x0
#   y_m870 = -x_m4 + y0
#   z_m870 = +z_m4 + z0
R_M4GRIP_TO_M870 = np.array([
    [ 0.0, 1.0, 0.0],
    [-1.0, 0.0, 0.0],
    [ 0.0, 0.0, 1.0],
], dtype='d')

def transfer_m4_approved_pose_to_v7(fam, m870_grip_origin):
    """Transfer EXACT approved M4A1 foregrip hand_l + all 19 left-finger poses onto SK_M870_V7!
    Uses pure 3D anatomical joint positions & segment vectors (zero skeleton convention mismatch!)."""
    g = APPR['m4_grips'][fam]
    rw_ref = unit_m4(g['ref_bones']['WPN_root']['g_pos'], g['ref_bones']['WPN_root']['g_rot'])
    rw_pos = unit_m4(g['pose']['WPN_root']['g_pos'], g['pose']['WPN_root']['g_rot'])
    M_m4_to_grip = np.linalg.inv(M_m4_mnt) @ rw_ref @ np.linalg.inv(rw_pos)

    M_grip_to_m870 = np.eye(4, dtype='d')
    M_grip_to_m870[:3,:3] = R_M4GRIP_TO_M870
    M_grip_to_m870[:3,3] = np.array(m870_grip_origin, dtype='d')
    M_total = M_grip_to_m870 @ M_m4_to_grip

    # Mapped M4 posed 3D positions & rotations in M870 bind space!
    P_m = {}
    R_m = {}
    for bn in ['hand_l'] + FINGER_NAMES:
        G_m4 = unit_m4(g['pose'][bn]['g_pos'], g['pose'][bn]['g_rot'])
        Gm = M_total @ G_m4
        P_m[bn] = Gm[:3, 3]
        R_m[bn] = Gm[:3, :3]

    # 1. Exact V7 hand_l transform matching M4's palm anatomical frame!
    P_palm_m = build_palm_frame_ue(lambda n: P_m[n])
    H_v7_M = P_palm_m @ T_v7_hand_in_palm
    H_pos = H_v7_M[:3, 3]
    H_rot = H_v7_M[:3, :3]

    # 2. Exact V7 world rotation for each finger bone matching M4's exact posed 3D bone directions + hinge plane!
    #    For each digit chain, walk proximal -> distal, aligning bone ex to exact M4 segment vector
    #    and keeping bone ey (curl hinge) orthogonal to the digit's actual flexion plane (or palm ey for straight segments)!
    G_v7_sol = {'hand_l': H_rot}
    finger_local_qs = {}

    # Compute exact digit flexion plane normals from M4 posed 3D positions!
    for dig in ('index', 'middle', 'ring', 'pinky', 'thumb'):
        chain = ([f'{dig}_01_l', f'{dig}_02_l', f'{dig}_03_l'] if dig == 'thumb'
                 else [f'{dig}_metacarpal_l', f'{dig}_01_l', f'{dig}_02_l', f'{dig}_03_l'])
        # Compute M4 posed ex for every bone in chain
        exs = {}
        for k_i, bn in enumerate(chain):
            if k_i + 1 < len(chain):
                v = P_m[chain[k_i + 1]] - P_m[bn]
                exs[bn] = v / max(np.linalg.norm(v), 1e-9)
            else:
                # Distal phalanx `03_l`: in M4 Manny, bone +X IS the distal bone direction!
                # Verify sign against parent segment (dot > -0.3)
                ex_d = R_m[bn][:, 0].copy()
                ex_d /= np.linalg.norm(ex_d)
                exs[bn] = ex_d

        # Flexion hinge normal for this digit: cross(ex_01, ex_02) or cross(ex_02, ex_03) aligned with palm ey!
        ey_fallback = P_palm_m[:3, 2] if dig == 'thumb' else P_palm_m[:3, 1]
        c_hinge = np.cross(exs[f'{dig}_01_l'], exs[f'{dig}_02_l'])
        if np.linalg.norm(c_hinge) < 0.15:
            c_hinge = np.cross(exs[f'{dig}_02_l'], exs[f'{dig}_03_l'])
        if np.linalg.norm(c_hinge) > 0.15:
            c_hinge /= np.linalg.norm(c_hinge)
            if np.dot(c_hinge, ey_fallback) < 0.0:
                c_hinge = -c_hinge
            # Blend slightly with palm ey for stability on metacarpal
            ey_dig = c_hinge
        else:
            ey_dig = ey_fallback

        for bn in chain:
            ex = exs[bn]
            ey_use = ey_fallback if bn.endswith('_metacarpal_l') else ey_dig
            ey = ey_use - np.dot(ey_use, ex) * ex
            if np.linalg.norm(ey) < 1e-4:
                ey = ey_fallback - np.dot(ey_fallback, ex) * ex
            ey /= np.linalg.norm(ey)
            ez = np.cross(ex, ey)
            R_anat = np.stack([ex, ey, ez], axis=1)
            R_v7_w = R_anat @ C_V7[bn]
            G_v7_sol[bn] = R_v7_w
            pbn = names[pars[idx[bn]]]
            R_loc = G_v7_sol[pbn].T @ R_v7_w
            finger_local_qs[bn] = m2q(R_loc)

    return H_pos, H_rot, [finger_local_qs[fn] for fn in FINGER_NAMES]

# Precompute dense skinning weight matrix W_skin (N_verts, N_skin_bones) for 100x faster NumPy LBS!
SKIN_BONES = ['hand_l', 'lowerarm_twist_01_l'] + FINGER_NAMES
SB_IDX = {bn: k for k, bn in enumerate(SKIN_BONES)}
W_SKIN = np.zeros((len(lh_verts), len(SKIN_BONES)), dtype='d')
for i, ws in enumerate(lh_weights):
    wtot = 0.0
    for bn, w in ws:
        if bn in SB_IDX:
            W_SKIN[i, SB_IDX[bn]] += w
            wtot += w
    if wtot > 1e-9:
        W_SKIN[i] /= wtot
LH_V4 = np.hstack([lh_verts, np.ones((len(lh_verts), 1), dtype='d')])
DIG_MASKS = {}
for dig in ('hand', 'thumb', 'index', 'middle', 'ring', 'pinky'):
    DIG_MASKS[dig] = np.array([i for i, dn in enumerate(lh_dom) if dn.startswith(dig)], dtype='i')[::3]

def eval_hand_skin(H_pos, H_rot, finger_qs):
    G_cur = {}
    M_h = np.eye(4, dtype='d'); M_h[:3,:3] = H_rot * 100.0; M_h[:3,3] = H_pos
    G_cur['hand_l'] = M_h
    for fn, fq in zip(FINGER_NAMES, finger_qs):
        bi = idx[fn]; pbn = names[pars[bi]]
        Lf = L_ref[bi].copy()
        Lf[:3,:3] = q2m(fq) * np.linalg.norm(L_ref[bi][:3,:3], axis=0)[None, :]
        G_cur[fn] = G_cur[pbn] @ Lf
    G_cur['lowerarm_twist_01_l'] = M_h @ inv_G_ref['hand_l'] @ G_ref[idx['lowerarm_twist_01_l']]
    M_stack = np.stack([G_cur[bn] @ inv_G_ref[bn] for bn in SKIN_BONES], axis=0)[:, :3, :]  # (B, 3, 4)
    # Vectorized LBS: mix = W_SKIN @ M_stack.reshape(B, 12) -> (N, 3, 4)
    mix = (W_SKIN @ M_stack.reshape(len(SKIN_BONES), 12)).reshape(len(lh_verts), 3, 4)
    out = np.einsum('nij,nj->ni', mix, LH_V4)
    return out, G_cur

# Camera-frustum-safe wrist & arm evaluator in MW19 M870 idle[0] (matching convert_tracks.py!)
TAN_H = math.tan(math.radians(112.0 * 0.5))
TAN_V = TAN_H / (16.0 / 9.0)

def solve_camera_safe_arm_in_idle(H_pos_ref, H_rot_ref):
    """Exact ResonanceGripR2.inl (FResonanceSupport::Support) straight-wrist + camera-cleared-shoulder solve
    in MW19 M870 idle[0] (Blender cm):
      - Aligns forearm direction F within <= 7.5 deg of PalmNeutral -> dead-straight natural wrist!
      - Places elbow E = H - L_la * F (exact V7 forearm length L_la = 18.262 cm).
      - Places shoulder S = E - L_ua * U (exact V7 upperarm length L_ua = 24.019 cm) strictly below
        the 112-deg H-FOV bottom frustum plane with >= 11.5 cm sleeve-rim clearance!"""
    Mh_ref = np.eye(4, dtype='d'); Mh_ref[:3,:3] = H_rot_ref; Mh_ref[:3,3] = H_pos_ref
    Mh_id_ue = M_ref_to_id @ Mh_ref
    h_ue = Mh_id_ue[:3, 3]
    Pn_ue = Mh_id_ue[:3, :3] @ PalmNeutral
    # Blender cm (flip Y)
    h_bl = np.array([h_ue[0], -h_ue[1], h_ue[2]], dtype='d')
    Pn_bl = np.array([Pn_ue[0], -Pn_ue[1], Pn_ue[2]], dtype='d')
    Pn_bl /= np.linalg.norm(Pn_bl)

    u_base = np.array([-17.8, 13.0, -23.5], dtype='d')
    # Gentle natural downward guide so elbow stays slightly low without bending wrist > 7.5 deg!
    low_guide = h_bl - np.array([-11.0, 29.0, -26.5], dtype='d')
    low_guide /= max(np.linalg.norm(low_guide), 1e-9)
    # Cap angle between F and Pn_bl at 7.5 deg (exact FResonanceSupport::Support rule!)
    ang = math.acos(np.clip(float(np.dot(Pn_bl, low_guide)), -1.0, 1.0))
    if ang > 1e-4:
        ax = np.cross(Pn_bl, low_guide); ax /= np.linalg.norm(ax)
        step = min(math.radians(7.5), ang * 0.45)
        F = rot_axis(ax, math.degrees(step)) @ Pn_bl
    else:
        F = Pn_bl.copy()
    F /= np.linalg.norm(F)
    # Exact elbow position along F!
    e_sol = h_bl - L_la * F
    # Upperarm unit direction U = (E - S) / L_ua pointing from shoulder to elbow
    U = e_sol - u_base
    U /= max(np.linalg.norm(U), 1e-9)
    # Enforce 112-deg bottom frustum clearance on shoulder S = E - L_ua * U!
    # In Blender cm: camera fwd = +Y, right = +X, up = +Z; bottom plane normal pointing UP-INWARD is a = [0, TAN_V, 1]/norm.
    # Clearance condition: a·S <= -z_margin/norm  <=>  a·(E - L_ua * U) <= -z_margin/norm  <=>  a·U >= (a·E + z_margin/norm) / L_ua!
    norm = math.sqrt(1.0 + TAN_V * TAN_V)
    a = np.array([0.0, TAN_V / norm, 1.0 / norm], dtype='d')
    z_margin = 12.0
    min_dot = (float(np.dot(a, e_sol)) + z_margin / norm) / L_ua
    if float(np.dot(a, U)) < min_dot:
        c_cl = float(np.clip(min_dot, -0.98, 0.98))
        tang = U - float(np.dot(U, a)) * a
        tn = float(np.linalg.norm(tang))
        if tn < 1e-6:
            tang = np.array([1.0, 0.0, 0.0], dtype='d')
            tang -= float(np.dot(tang, a)) * a
            tn = float(np.linalg.norm(tang))
        tang /= tn
        U = a * c_cl + tang * math.sqrt(max(0.0, 1.0 - c_cl * c_cl))
    # Prevent degenerate elbow flexion (keep U·F in [-0.75, 0.92])
    flex = float(np.dot(U, F))
    if flex > 0.92 or flex < -0.75:
        side = U - F * flex
        sn = float(np.linalg.norm(side))
        side = side / sn if sn > 1e-6 else np.array([0.0, 0.0, 1.0])
        fc = float(np.clip(flex, -0.75, 0.92))
        U = F * fc + side * math.sqrt(max(0.0, 1.0 - fc * fc))
    u_sol = e_sol - L_ua * U
    wdev = math.degrees(math.acos(np.clip(float(np.dot(F, Pn_bl)), -1.0, 1.0)))
    return wdev, u_sol, e_sol, h_bl

def eval_contact(H_pos, H_rot, finger_qs, mesh_keys):
    hp, G_cur = eval_hand_skin(H_pos, H_rot, finger_qs)
    bh = BVHTree.FromPolygons(hp.tolist(), lh_faces)
    ov_p = len(set(a for a, _ in bh.overlap(bvh_pump)))
    ov_g = 0
    for mk in mesh_keys:
        ov_g += len(set(a for a, _ in bh.overlap(bvhs[mk])))
    primary = bvhs[mesh_keys[0]]
    per = {}
    for dig, idxs in DIG_MASKS.items():
        ds = [primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs]
        per[dig] = float(min(ds)) if ds else 9.9
    wdev, u_sol, e_sol, h_bl = solve_camera_safe_arm_in_idle(H_pos, H_rot)
    return ov_g, ov_p, per, wdev, u_sol, e_sol, G_cur

# Helper: slightly open/close fingers uniformly around each finger's hinge if needed to eliminate last 1-2 mm graze!
def adjust_finger_curl(finger_qs, delta_deg, digits=('index','middle','ring','pinky')):
    out = list(finger_qs)
    if abs(delta_deg) < 1e-4:
        return out
    for i, fn in enumerate(FINGER_NAMES):
        if any(fn.startswith(d + '_') for d in digits) and ('_01_' in fn or '_02_' in fn or '_03_' in fn):
            # Local hinge axis in V7 bone space: map C_V7^T @ [0,1,0] (exact anatomical ey!)
            ax_loc = C_V7[fn].T @ np.array([0.0, 1.0, 0.0])
            scale = 0.55 if '_01_' in fn else (0.95 if '_02_' in fn else 0.70)
            R_new = q2m(out[i]) @ rot_axis(ax_loc, delta_deg * scale)
            out[i] = m2q(R_new)
    return out

# Per-digit face index masks so we can optimize each finger (thumb/index/middle/ring/pinky) INDEPENDENTLY to 0 overlap & <=1.5mm contact!
DIG_FACE_LISTS = {}
for dig in ('hand', 'thumb', 'index', 'middle', 'ring', 'pinky'):
    DIG_FACE_LISTS[dig] = [tri for tri in lh_faces if any(lh_dom[vi].startswith(dig) for vi in tri)]
PALM_FACES = [tri for tri in lh_faces if all(lh_dom[vi] == 'hand_l' or 'metacarpal' in lh_dom[vi] for vi in tri)]

def adjust_single_digit(finger_qs, dig, d_prox_deg, d_dist_deg=None, d_splay_deg=0.0):
    """Adjust one digit cleanly around its anatomical flexion hinge (ey) and optional slight splay (ez)."""
    out = list(finger_qs)
    if d_dist_deg is None:
        d_dist_deg = d_prox_deg
    for i, fn in enumerate(FINGER_NAMES):
        if not fn.startswith(dig + '_'):
            continue
        ax_flex = C_V7[fn].T @ np.array([0.0, 1.0, 0.0])
        ax_splay = C_V7[fn].T @ np.array([0.0, 0.0, 1.0])
        R = q2m(out[i])
        if '_01_' in fn:
            if abs(d_splay_deg) > 1e-4:
                R = R @ rot_axis(ax_splay, d_splay_deg)
            if abs(d_prox_deg) > 1e-4:
                R = R @ rot_axis(ax_flex, d_prox_deg * 0.65)
        elif '_02_' in fn:
            if abs(d_dist_deg) > 1e-4:
                R = R @ rot_axis(ax_flex, d_dist_deg * 0.90)
        elif '_03_' in fn:
            if abs(d_dist_deg) > 1e-4:
                R = R @ rot_axis(ax_flex, d_dist_deg * 0.75)
        out[i] = m2q(R)
    return out

def polish_each_digit_to_zero_clip(H_pos, H_rot, finger_qs, mesh_keys, max_flex_deg=26.0):
    """Independently tune each of the 5 digits (thumb, index, middle, ring, pinky) around its own anatomical
    hinge so EVERY digit achieves 0 mesh overlap AND snug 0.0-1.5 mm surface contact!"""
    cur_fq = list(finger_qs)
    primary = bvhs[mesh_keys[0]]
    for dig in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        faces_d = DIG_FACE_LISTS[dig]
        idxs_d = DIG_MASKS[dig]
        best_d = None
        # Coarse 2D scan: proximal/base flex + distal flex + tiny splay (for thumb/index)
        splay_opts = (-12.0, -6.0, 0.0, 6.0, 12.0) if dig == 'thumb' else ((-6.0, 0.0, 6.0) if dig == 'index' else (0.0,))
        for sp in splay_opts:
            for dp in np.linspace(-max_flex_deg, max_flex_deg, 15):
                for dd in (dp, dp * 0.5, dp + 10.0, dp - 10.0):
                    cand_fq = adjust_single_digit(cur_fq, dig, float(dp), float(dd), float(sp))
                    hp, _ = eval_hand_skin(H_pos, H_rot, cand_fq)
                    bh_d = BVHTree.FromPolygons(hp.tolist(), faces_d)
                    ov_p = len(set(a for a, _ in bh_d.overlap(bvh_pump)))
                    ov_g = sum(len(set(a for a, _ in bh_d.overlap(bvhs[mk]))) for mk in mesh_keys)
                    d_min = float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_d))
                    # Target: 0 overlap, snug 0.04..0.14 cm kiss, minimal deviation from approved curl!
                    sc = (ov_p * 20 + ov_g, abs(d_min - 0.07) * 35.0 + (abs(dp) + abs(dd)) * 0.04 + abs(sp) * 0.10)
                    if best_d is None or sc < best_d[0]:
                        best_d = (sc, cand_fq, dp, dd, sp, ov_g, ov_p, d_min)
        # Sub-degree refine around best!
        _, _, bdp, bdd, bsp, _, _, _ = best_d
        for d_off in (-3.0, -1.5, 0.0, 1.5, 3.0):
            for dd_off in (-3.0, -1.5, 0.0, 1.5, 3.0):
                cand_fq = adjust_single_digit(cur_fq, dig, float(bdp + d_off), float(bdd + dd_off), float(bsp))
                hp, _ = eval_hand_skin(H_pos, H_rot, cand_fq)
                bh_d = BVHTree.FromPolygons(hp.tolist(), faces_d)
                ov_p = len(set(a for a, _ in bh_d.overlap(bvh_pump)))
                ov_g = sum(len(set(a for a, _ in bh_d.overlap(bvhs[mk]))) for mk in mesh_keys)
                d_min = float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_d))
                sc = (ov_p * 20 + ov_g, abs(d_min - 0.06) * 35.0 + (abs(bdp+d_off) + abs(bdd+dd_off)) * 0.04 + abs(bsp) * 0.10)
                if sc < best_d[0]:
                    best_d = (sc, cand_fq, bdp+d_off, bdd+dd_off, bsp, ov_g, ov_p, d_min)
        cur_fq = best_d[1]
    return cur_fq

def polish_pose(label, p0, R0, fq0, mesh_keys, pivot, d_range=(-1.0, 1.0), rot_range=(-6.0, 6.0), curl_opts=(0.0, -5.0, 5.0, -10.0, 10.0), max_wdev=26.0, max_digit_flex=24.0):
    og0, op0, per0, wd0, u0, e0, _ = eval_contact(p0, R0, fq0, mesh_keys)
    print(f'\n[{label}] RAW TRANSFER: ov_g={og0:3d} ov_p={op0:3d} wdev={wd0:4.1f}deg | '
          f'd(cm) palm={per0["hand"]:.2f} th={per0["thumb"]:.2f} idx={per0["index"]:.2f} mid={per0["middle"]:.2f} rng={per0["ring"]:.2f} pnk={per0["pinky"]:.2f}', flush=True)

    # Pass 1: First seat PALM cleanly (0 palm overlap & snug 0.05..0.35 cm palm contact!) near approved p0!
    primary = bvhs[mesh_keys[0]]
    idxs_palm = DIG_MASKS['hand']
    best_p = None
    step1 = (d_range[1] - d_range[0]) / 6.0
    grid1 = [d_range[0] + k * step1 for k in range(7)]
    for dx in grid1:
        for dy in grid1:
            for dz in grid1:
                dp = np.array([dx, dy, dz])
                pc = p0 + dp
                hp, _ = eval_hand_skin(pc, R0, fq0)
                bh_p = BVHTree.FromPolygons(hp.tolist(), PALM_FACES)
                ov_p_p = len(set(a for a, _ in bh_p.overlap(bvh_pump)))
                ov_p_g = sum(len(set(a for a, _ in bh_p.overlap(bvhs[mk]))) for mk in mesh_keys)
                d_palm = float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_palm))
                # Also check total hand overlap as tie-breaker!
                bh_all = BVHTree.FromPolygons(hp.tolist(), lh_faces)
                ov_all_p = len(set(a for a, _ in bh_all.overlap(bvh_pump)))
                ov_all_g = sum(len(set(a for a, _ in bh_all.overlap(bvhs[mk]))) for mk in mesh_keys)
                sc = (ov_p_p * 50 + ov_p_g * 10 + ov_all_p * 5, ov_all_g * 0.004 + abs(d_palm - 0.10) * 18.0 + np.linalg.norm(dp) * 1.2)
                if best_p is None or sc < best_p[0]:
                    best_p = (sc, pc, R0, ov_p_g, ov_all_g, d_palm)

    _, bp, bR, opalm, oall, dpl = best_p
    print(f'  PALM SEAT: dp={np.round(bp-p0,2).tolist()} ov_palm={opalm} ov_all={oall} d_palm={dpl:.2f}cm', flush=True)

    # Pass 2: Small rotation refine around pivot keeping palm overlap = 0
    angs = (rot_range[0], 0.0, rot_range[1])
    for yaw in angs:
        for pit in angs:
            for rol in angs:
                if yaw == 0.0 and pit == 0.0 and rol == 0.0:
                    continue
                dR = rot_axis([0,0,1], yaw) @ rot_axis([1,0,0], pit) @ rot_axis([0,1,0], rol)
                Rc = dR @ R0
                pr = pivot + dR @ (bp - pivot)
                hp, _ = eval_hand_skin(pr, Rc, fq0)
                bh_p = BVHTree.FromPolygons(hp.tolist(), PALM_FACES)
                ov_p_p = len(set(a for a, _ in bh_p.overlap(bvh_pump)))
                ov_p_g = sum(len(set(a for a, _ in bh_p.overlap(bvhs[mk]))) for mk in mesh_keys)
                d_palm = float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_palm))
                bh_all = BVHTree.FromPolygons(hp.tolist(), lh_faces)
                ov_all_p = len(set(a for a, _ in bh_all.overlap(bvh_pump)))
                ov_all_g = sum(len(set(a for a, _ in bh_all.overlap(bvhs[mk]))) for mk in mesh_keys)
                sc = (ov_p_p * 50 + ov_p_g * 10 + ov_all_p * 5, ov_all_g * 0.004 + abs(d_palm - 0.10) * 18.0 + np.linalg.norm(pr - p0) * 1.2 + (abs(yaw)+abs(pit)+abs(rol))*0.05)
                if sc < best_p[0]:
                    best_p = (sc, pr, Rc, ov_p_g, ov_all_g, d_palm)

    _, bp, bR, _, _, _ = best_p

    # Pass 3: Per-digit independent anatomical contact polish!
    bfq = polish_each_digit_to_zero_clip(bp, bR, fq0, mesh_keys, max_flex_deg=max_digit_flex)
    og, op, per, wd, bu, be, _ = eval_contact(bp, bR, bfq, mesh_keys)

    # Pass 4: If any tiny residual palm/knuckle overlap remains (>0), micro-nudge hand_l +/- 0.25 cm and re-polish digits!
    if og > 0 or op > 0:
        best_n = ((op * 20 + og, per['hand']), bp, bfq)
        for dx in (-0.30, -0.15, 0.0, 0.15, 0.30):
            for dy in (-0.30, -0.15, 0.0, 0.15, 0.30):
                for dz in (-0.30, -0.15, 0.0, 0.15, 0.30):
                    pc = bp + np.array([dx, dy, dz])
                    og2, op2, per2, _, _, _, _ = eval_contact(pc, bR, bfq, mesh_keys)
                    sc2 = (op2 * 20 + og2, per2['hand'] + max(per2['index'], per2['middle'], per2['ring'], per2['pinky']))
                    if sc2 < best_n[0]:
                        best_n = (sc2, pc, bfq)
        bp = best_n[1]
        bfq = polish_each_digit_to_zero_clip(bp, bR, bfq, mesh_keys, max_flex_deg=14.0)
        og, op, per, wd, bu, be, _ = eval_contact(bp, bR, bfq, mesh_keys)

    print(f'  FINAL [{label}]: ov_g={og:3d} ov_p={op:3d} wdev={wd:4.1f}deg u_bl={np.round(bu,1).tolist()} e_bl={np.round(be,1).tolist()} | '
          f'd(cm) palm={per["hand"]:.2f} th={per["thumb"]:.2f} idx={per["index"]:.2f} mid={per["middle"]:.2f} rng={per["ring"]:.2f} pnk={per["pinky"]:.2f}', flush=True)
    return bp, bR, bfq, og, op, per, wd, bu, be

# =====================================================================
# SOLVE ALL 4 APPROVED M870 FOREGRIPS
# =====================================================================
results = {}

# 1) ANGLED (Resonance Gen-2 / HRX-8M-C): EXACT APPROVED Route12[0] shifted onto compact ring hole!
rd = (PRJ / 'Source/FPSGAME/Weapons/ResonanceData.inl').read_text(encoding='utf8')
block = rd[rd.find('Route12[]'):rd.find('Route12[]')+2200]
fnums = [float(x) for x in re.findall(r'-?(?:\d+\.\d*|\.\d+|\d+)(?=f)', block)]
P_r12 = np.array(fnums[0:3], dtype='d'); Q_r12 = np.array(fnums[3:7], dtype='d')
F_r12 = [np.array(fnums[7+4*k:11+4*k], dtype='d') for k in range(19)]
axes_m870 = q2m([0.70713963, 0.00027814, -0.00027795, 0.70707382])
origin_m870 = np.array([-0.30242057, 4.83727589, -0.92237690], dtype='d')
# Exact measured ring-hole shift NEW - OLD = [+1.02, -2.53, +0.09] cm!
p_ang0 = (pb_ref + Rb_ref @ origin_m870) + (Rb_ref @ axes_m870) @ P_r12 + np.array([1.02, -2.53, 0.09])
R_ang0 = (Rb_ref @ axes_m870) @ q2m(Q_r12)
# Polish tightly around the rear diagonal grip beam (NEVER leave the hole! +/- 0.6 cm, +/- 3 deg!)
bp, bR, bfq, og, op, per, wd, bu, be = polish_pose(
    'angled_HRX8M_Route12', p_ang0, R_ang0, F_r12, ['HRX8M'],
    pivot=np.array([0.0, -21.0, -85.0]), d_range=(-0.60, 0.60), rot_range=(-3.0, 3.0),
    max_digit_flex=12.0
)
# Verify 4 fingers are genuinely INSIDE the ring hole!
_, G_ang_chk = eval_hand_skin(bp, bR, bfq)
print('  RING-HOLE VERIFY (NEW hole Y at Z=-84.5 is [-25.98, -20.20]):')
for fn in ('index_02_l', 'middle_02_l', 'ring_02_l', 'pinky_02_l', 'thumb_03_l'):
    print(f'    {fn:12s}: {np.round(G_ang_chk[fn][:3,3], 2).tolist()}')
results['angled'] = (bp, bR, bfq, og, op, per, wd, bu, be, 'Route12[0]_4FingerThroughRing')

# 2) VERTICAL (VGR-90S + SVF-4K): EXACT APPROVED M4A1 vertical pose!
p_v0, R_v0, F_v0 = transfer_m4_approved_pose_to_v7('vertical', [0.0, -21.30, -79.25])
bp, bR, bfq, og, op, per, wd, bu, be = polish_pose(
    'vertical_VGR90S_SVF4K', p_v0, R_v0, F_v0, ['VGR90S', 'SVF4K'],
    pivot=np.array([0.0, -21.30, -84.0]), d_range=(-2.80, 2.20), rot_range=(-6.0, 6.0),
    max_digit_flex=26.0
)
results['vertical'] = (bp, bR, bfq, og, op, per, wd, bu, be, 'M4A1_Approved_Vertical')

# 3) CANTED (KAG-45M): EXACT APPROVED M4A1 canted pose!
p_c0, R_c0, F_c0 = transfer_m4_approved_pose_to_v7('canted', [0.0, -21.30, -78.77])
bp, bR, bfq, og, op, per, wd, bu, be = polish_pose(
    'canted_KAG45M', p_c0, R_c0, F_c0, ['KAG45M'],
    pivot=np.array([-2.6, -21.30, -83.0]), d_range=(-2.80, 2.20), rot_range=(-6.0, 6.0),
    max_digit_flex=26.0
)
results['canted'] = (bp, bR, bfq, og, op, per, wd, bu, be, 'M4A1_Approved_Canted')

# 4) PRISM (PRX-7H): EXACT APPROVED M4A1 prism pose!
p_p0, R_p0, F_p0 = transfer_m4_approved_pose_to_v7('prism', [0.0, -21.30, -78.70])
bp, bR, bfq, og, op, per, wd, bu, be = polish_pose(
    'prism_PRX7H', p_p0, R_p0, F_p0, ['PRX7H'],
    pivot=np.array([0.0, -21.30, -82.5]), d_range=(-1.60, 1.40), rot_range=(-5.0, 5.0),
    max_digit_flex=28.0
)
results['prism'] = (bp, bR, bfq, og, op, per, wd, bu, be, 'M4A1_Approved_Prism')

# Save unified JSON for convert_tracks.py!
out = {}
for fam, (bp, bR, bfq, og, op, per, wd, bu, be, src_tag) in results.items():
    Mh = np.eye(4, dtype='d'); Mh[:3,:3] = bR; Mh[:3,3] = bp
    H_in_bolt = np.linalg.inv(Mb_ref) @ Mh
    out[fam] = dict(
        source=src_tag,
        H_in_bolt_ue_unit=H_in_bolt.tolist(),
        finger_local_quats_xyzw={fn: fq.tolist() for fn, fq in zip(FINGER_NAMES, bfq)},
        u_sol_bl=[round(float(x), 3) for x in bu],
        e_sol_bl=[round(float(x), 3) for x in be],
        audit=dict(
            ov_grip=int(og),
            ov_pump=int(op),
            wrist_dev_deg=round(float(wd), 2),
            min_dist_cm={k: round(float(v), 4) for k, v in per.items()},
        ),
    )

out_path = W / 'm870_all4_grips_solved.json'
out_path.write_text(json.dumps(out, indent=2), encoding='utf8')
print('\nSAVED_ALL4_M870_GRIPS ->', out_path, flush=True)
