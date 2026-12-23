"""Pure-Python 3D math, canonical PRX-7H blade mapping, and exact ArmHinge55 IK + twist solver
shared across Groups A, B, C, and D for 100%-uniform Super90 PRISM handstop poses (no numpy needed in UE Python)."""
import math

FINGER_NAMES = [
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
]

# ASH12SupportArm.cpp L26-30 exact 19-finger order (NOTE: thumb before pinky/ring!)
ASH12_FINGER_ORDER = [
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
]

def v_add(a, b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def v_sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def v_mul(a, s): return (a[0]*s, a[1]*s, a[2]*s)
def v_dot(a, b): return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
def v_cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def v_len(a): return math.sqrt(a[0]*a[0] + a[1]*a[1] + a[2]*a[2])
def v_dist(a, b): return v_len(v_sub(a, b))
def v_unit(a):
    n = v_len(a)
    return (a[0]/n, a[1]/n, a[2]/n) if n > 1e-10 else (1.0, 0.0, 0.0)
def v_lerp(a, b, t): return (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, a[2]+(b[2]-a[2])*t)

def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-9, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)

def m_mul(A, B):
    return tuple(
        tuple(A[r][0]*B[0][c] + A[r][1]*B[1][c] + A[r][2]*B[2][c] for c in range(3))
        for r in range(3)
    )

def m_T(A):
    return ((A[0][0], A[1][0], A[2][0]), (A[0][1], A[1][1], A[2][1]), (A[0][2], A[1][2], A[2][2]))

def m_vec(A, v):
    return (A[0][0]*v[0] + A[0][1]*v[1] + A[0][2]*v[2],
            A[1][0]*v[0] + A[1][1]*v[1] + A[1][2]*v[2],
            A[2][0]*v[0] + A[2][1]*v[1] + A[2][2]*v[2])

def q_norm(q):
    x, y, z, w = q
    n = math.sqrt(x*x + y*y + z*z + w*w)
    if n < 1e-12: return (0.0, 0.0, 0.0, 1.0)
    return (x/n, y/n, z/n, w/n)

def q_inv(q):
    x, y, z, w = q_norm(q)
    return (-x, -y, -z, w)

def q_mul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return q_norm((
        aw*bx + ax*bw + ay*bz - az*by,
        aw*by - ax*bz + ay*bw + az*bx,
        aw*bz + ax*by - ay*bx + az*bw,
        aw*bw - ax*bx - ay*by - az*bz,
    ))

def q_rot(q, v):
    return m_vec(q2m(q), v)

def q_ang_deg(a, b):
    d = abs(a[0]*b[0] + a[1]*b[1] + a[2]*b[2] + a[3]*b[3])
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))

def q_slerp(a, b, t):
    ax, ay, az, aw = q_norm(a); bx, by, bz, bw = q_norm(b)
    dot = ax*bx + ay*by + az*bz + aw*bw
    if dot < 0.0:
        bx, by, bz, bw = -bx, -by, -bz, -bw
        dot = -dot
    if dot > 0.99995:
        return q_norm((ax+(bx-ax)*t, ay+(by-ay)*t, az+(bz-az)*t, aw+(bw-aw)*t))
    th = math.acos(min(1.0, max(-1.0, dot)))
    st = math.sin(th)
    wa = math.sin((1.0 - t) * th) / st
    wb = math.sin(t * th) / st
    return q_norm((ax*wa + bx*wb, ay*wa + by*wb, az*wa + bz*wb, aw*wa + bw*wb))

def q2m(q):
    x, y, z, w = q_norm(q)
    return (
        (1-2*(y*y+z*z), 2*(x*y-z*w),   2*(x*z+y*w)),
        (2*(x*y+z*w),   1-2*(x*x+z*z), 2*(y*z-x*w)),
        (2*(x*z-y*w),   2*(y*z+x*w),   1-2*(x*x+y*y)),
    )

def m2q(R):
    tr = R[0][0] + R[1][1] + R[2][2]
    if tr > 0.0:
        S = math.sqrt(tr + 1.0) * 2.0
        qw = 0.25 * S; qx = (R[2][1] - R[1][2]) / S; qy = (R[0][2] - R[2][0]) / S; qz = (R[1][0] - R[0][1]) / S
    elif R[0][0] > R[1][1] and R[0][0] > R[2][2]:
        S = math.sqrt(1.0 + R[0][0] - R[1][1] - R[2][2]) * 2.0
        qw = (R[2][1] - R[1][2]) / S; qx = 0.25 * S; qy = (R[0][1] + R[1][0]) / S; qz = (R[0][2] + R[2][0]) / S
    elif R[1][1] > R[2][2]:
        S = math.sqrt(1.0 + R[1][1] - R[0][0] - R[2][2]) * 2.0
        qw = (R[0][2] - R[2][0]) / S; qx = (R[0][1] + R[1][0]) / S; qy = 0.25 * S; qz = (R[1][2] + R[2][1]) / S
    else:
        S = math.sqrt(1.0 + R[2][2] - R[0][0] - R[1][1]) * 2.0
        qw = (R[1][0] - R[0][1]) / S; qx = (R[0][2] + R[2][0]) / S; qy = (R[1][2] + R[2][1]) / S; qz = 0.25 * S
    q = q_norm((qx, qy, qz, qw))
    return (-q[0], -q[1], -q[2], -q[3]) if q[3] < 0.0 else q

def q_axis_angle(axis, rad):
    ax = v_unit(axis)
    h = 0.5 * rad
    s = math.sin(h)
    return q_norm((ax[0]*s, ax[1]*s, ax[2]*s, math.cos(h)))

def rot_axis_rad(axis, rad):
    return q2m(q_axis_angle(axis, rad))

def make_from_xz(x, z):
    ex = v_unit(x)
    ey = v_unit(v_cross(z, ex))
    ez = v_cross(ex, ey)
    return (
        (ex[0], ey[0], ez[0]),
        (ex[1], ey[1], ez[1]),
        (ex[2], ey[2], ez[2]),
    )

def find_between(a, b):
    u0, v0 = v_unit(a), v_unit(b)
    d = max(-1.0, min(1.0, v_dot(u0, v0)))
    if d > 1.0 - 1e-10: return ((1.0,0.0,0.0),(0.0,1.0,0.0),(0.0,0.0,1.0))
    if d < -1.0 + 1e-10:
        ort = (1.0, 0.0, 0.0) if abs(u0[0]) < 0.9 else (0.0, 1.0, 0.0)
        return rot_axis_rad(v_cross(u0, ort), math.pi)
    ax = v_cross(u0, v0)
    return rot_axis_rad(ax, math.atan2(v_len(ax), d))

def unwind_rad(r):
    while r > math.pi: r -= 2.0 * math.pi
    while r < -math.pi: r += 2.0 * math.pi
    return r

def twist_angle(R_q, axis):
    q = m2q(R_q)
    ax = v_unit(axis)
    return unwind_rad(2.0 * math.atan2(q[0]*ax[0] + q[1]*ax[1] + q[2]*ax[2], q[3]))

def solve_arm_hinge55(
    bind_pos, bind_rot, cur_pos, cur_rot,
    hand_target_pos, hand_target_rot,
    has_aux=False, has_u1=True, has_u2=True, has_l2=True, has_l1=True,
    keep_upper_base_rot=False,
):
    """Exact ArmHinge55 2-bone IK + pronation twist distribution matching GripPoseLayer.cpp.
    Preserves bone lengths to 0.000%, preserves natural vertical-grip elbow swivel (rimVis=0),
    and eliminates forearm/deltoid twist discontinuity on both Manny and V7 rigs.
    Inputs/outputs are dicts keyed by bone name -> (pos tuple3, rot 3x3)."""
    A = cur_pos["upperarm_l"]
    E0 = cur_pos["lowerarm_l"]
    H0 = cur_pos["hand_l"]
    L1 = v_dist(A, E0)
    L2 = v_dist(E0, H0)

    # Anti-singularity reach guard (keep bend >= ~30 deg by translating clavicle+shoulder slightly only if needed)
    max_safe = (L1 + L2) * 0.955
    dist_raw = v_dist(A, hand_target_pos)
    sh_shift = (0.0, 0.0, 0.0)
    if dist_raw > max_safe and max_safe > 1.0:
        sh_shift = v_mul(v_sub(hand_target_pos, A), 1.0 - max_safe / dist_raw)
        A = v_add(A, sh_shift)
        E0 = v_add(E0, sh_shift)
        H0 = v_add(H0, sh_shift)

    # Solve exact 2-bone elbow E1 preserving the swivel plane of (A, E0, H0)
    reach = max(abs(L1 - L2) + 1e-3, min(L1 + L2 - 1e-3, v_dist(A, hand_target_pos)))
    axis = v_unit(v_sub(hand_target_pos, A))
    along = (L1*L1 - L2*L2 + reach*reach) / (2.0 * reach)
    ref_v = v_sub(E0, A)
    perp = v_sub(ref_v, v_mul(axis, v_dot(ref_v, axis)))
    if v_len(perp) < 1e-6:
        perp = v_sub((0.0, 0.0, -1.0), v_mul(axis, v_dot((0.0, 0.0, -1.0), axis)))
    side = v_unit(perp)
    rad = math.sqrt(max(L1*L1 - along*along, 0.0))
    E1 = v_add(v_add(A, v_mul(axis, along)), v_mul(side, rad))
    H1 = v_add(A, v_mul(axis, reach))

    U0 = v_sub(bind_pos["lowerarm_l"], bind_pos["upperarm_l"])
    F0 = v_sub(bind_pos["hand_l"], bind_pos["lowerarm_l"])
    bind_ff = make_from_xz(F0, v_cross(U0, F0))

    def anatomical(U, F):
        bend_deg = math.degrees(math.atan2(v_len(v_cross(U, F)), v_dot(U, F)))
        cw = smoothstep(30.0, 70.0, bend_deg)
        return m_mul(m_mul(rot_axis_rad(F, math.radians(20.0) * cw), make_from_xz(F, v_cross(U, F))), m_T(bind_ff))

    U0_now = v_sub(E0, A); F0_now = v_sub(H0, E0)
    U1 = v_sub(E1, A);     F1 = v_sub(H1, E1); Fa = v_unit(F1)
    Dl0 = anatomical(U0_now, F0_now)
    Dl1 = anatomical(U1, F1)

    R_l_bind = bind_rot["lowerarm_l"]
    R_h_bind = bind_rot["hand_l"]
    elbow_base = m_mul(cur_rot["lowerarm_l"], m_T(R_l_bind))
    upper_base = twist_angle(m_mul(elbow_base, m_T(Dl0)), F0_now)

    shares = {"lowerarm_aux_l": 0.25, "lowerarm_twist_02_l": 0.55, "lowerarm_twist_01_l": 0.88} if has_aux else \
             {"lowerarm_aux_l": 0.25, "lowerarm_twist_02_l": 1.0/3.0, "lowerarm_twist_01_l": 2.0/3.0}

    if has_l1 and "lowerarm_twist_01_l" in cur_rot:
        forearm_base = (1.0 / shares["lowerarm_twist_01_l"]) * twist_angle(
            m_mul(m_mul(cur_rot["lowerarm_twist_01_l"], m_T(bind_rot["lowerarm_twist_01_l"])), m_T(elbow_base)), F0_now)
    else:
        forearm_base = 0.0

    total0 = twist_angle(m_mul(m_T(Dl0), m_mul(cur_rot["hand_l"], m_T(R_h_bind))), F0)
    total1_raw = twist_angle(m_mul(m_T(Dl1), m_mul(hand_target_rot, m_T(R_h_bind))), F0)
    total1 = total0 + unwind_rad(total1_raw - total0)

    cap = math.radians(110.0)
    cap_f = lambda x: max(-cap, min(cap, x))
    forearm = forearm_base + cap_f(total1) - cap_f(total0)
    upper_roll = upper_base + (total1 - cap_f(total1)) - (total0 - cap_f(total0))

    Elbow = m_mul(rot_axis_rad(Fa, upper_roll), Dl1)
    UpperFrame = m_mul(find_between(m_vec(Elbow, U0), U1), Elbow)

    out_pos = {}
    out_rot = {}
    if "clavicle_l" in cur_pos:
        out_pos["clavicle_l"] = v_add(cur_pos["clavicle_l"], v_mul(sh_shift, 0.7))
        out_rot["clavicle_l"] = cur_rot["clavicle_l"]
    out_pos["upperarm_l"] = A
    if keep_upper_base_rot:
        out_rot["upperarm_l"] = m_mul(find_between(U0_now, U1), cur_rot["upperarm_l"])
    else:
        out_rot["upperarm_l"] = m_mul(UpperFrame, bind_rot["upperarm_l"])

    for bn, present in (("upperarm_twist_01_l", has_u1), ("upperarm_twist_02_l", has_u2)):
        if not present or bn not in bind_pos: continue
        st = v_dot(v_sub(bind_pos[bn], bind_pos["upperarm_l"]), U0) / max(1e-9, v_dot(U0, U0))
        off = v_sub(v_sub(bind_pos[bn], bind_pos["upperarm_l"]), v_mul(U0, st))
        out_rot[bn] = m_mul(UpperFrame, bind_rot[bn])
        out_pos[bn] = v_add(v_add(A, v_mul(U1, st)), m_vec(UpperFrame, off))

    out_pos["lowerarm_l"] = E1
    out_rot["lowerarm_l"] = m_mul(Elbow, bind_rot["lowerarm_l"])

    for bn, present in (("lowerarm_aux_l", has_aux), ("lowerarm_twist_02_l", has_l2), ("lowerarm_twist_01_l", has_l1)):
        if not present or bn not in bind_pos: continue
        st = v_dot(v_sub(bind_pos[bn], bind_pos["lowerarm_l"]), F0) / max(1e-9, v_dot(F0, F0))
        off = v_sub(v_sub(bind_pos[bn], bind_pos["lowerarm_l"]), v_mul(F0, st))
        Seg = m_mul(rot_axis_rad(Fa, forearm * shares[bn]), Elbow)
        out_rot[bn] = m_mul(Seg, bind_rot[bn])
        out_pos[bn] = v_add(v_add(E1, v_mul(F1, st)), m_vec(Seg, off))

    out_pos["hand_l"] = H1
    out_rot["hand_l"] = hand_target_rot
    return out_pos, out_rot
