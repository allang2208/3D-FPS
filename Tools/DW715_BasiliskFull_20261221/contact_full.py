"""DW715 right index pad contact & trigger-finger coordination (supports gun-spinning free_r blending)."""
from solver_full import *
from scipy.spatial import cKDTree

geo = np.load(job / 'surface.npz')
w_skin = geo['w'].astype(float)
co = geo['co']
na = int(geo['narm'])
parts = json.loads((job / 'parts.json').read_text())
a_tr, z_tr = parts['DW715_DW_Trigger0']
trigger = I('WPN_Trigger')
tri_all = geo['tri']
tri_tr = tri_all[(tri_all.min(1) >= a_tr) & (tri_all.max(1) < z_tr)]
v_tr = co[tri_tr]
points = np.concatenate([(i * v_tr[:, 0] + j * v_tr[:, 1] + (8 - i - j) * v_tr[:, 2]) / 8 for i in range(9) for j in range(9 - i)])
joint = [I('index_0%d_r' % i) for i in (1, 2, 3)]
f1, f2, tip = joint
pad = np.where(w_skin[:na, tip] + w_skin[:na, f2] > .12)[0]
padw = w_skin[pad] / w_skin[pad].sum(1, keepdims=True)
ib = inv(rest)


def face(t):
    surface = xform(points, t @ ib[trigger])
    band = surface[(np.abs(surface[:, 2] + 1.44) < .17) & (np.abs(surface[:, 0]) < .26)]
    return float(np.percentile(band[:, 1], 3))


def index_finger(p, b, u, key, free_r=None):
    """Keep right index pad cleanly seated on DW715 trigger face during grip/fire,
    outboard clear during melee/draw/holster, and hands-off during gun-spin (free_r > 0)."""
    g = p[:, wp]
    local = inv(g[:, None]) @ p
    m = local[:, trigger]
    front = face(m[0]) + (face(m[-1]) - face(m[0])) * u
    # Preserve pre-solved free-spin right fingers if free_r is supplied
    p_orig_idx = [p[:, j].copy() for j in joint] if free_r is not None else None

    flex = np.zeros((len(u), 3))
    if key in ('charge_hip', 'charge_ads', 'fire', 'fire_ads'):
        for k, n in enumerate(joint):
            ix = idsrc[lookup(ns[n])]
            link = sdata['parents'][ix]
            q = inv(b[:, link]) @ b[:, ix]
            q_ref = inv(src0[link]) @ src0[ix]
            flex[:, k] = R.from_matrix(rot(q) @ rot(q_ref).T).magnitude()

    mcp = pos(local[:, f1])
    base = inv(orig[wp]) @ orig
    dip = np.stack([-1.20 + flex[:, 1] * .24, front + .37 - flex[:, 0] * .09, -1.46 + .09 * u], 1)
    la = norm(pos(old[f2]))
    lb = norm(pos(old[tip]))
    ray = unit(dip - mcp)
    d = np.clip(norm(dip - mcp), abs(la - lb) + .05, la + lb - .035)
    pole = unit(np.array([-1., 0., .02]) - ray * (-ray[:, 0] + .02 * ray[:, 2])[:, None])
    proj = (la * la - lb * lb + d * d) / (2 * d)
    pip = mcp + ray * proj[:, None] + pole * np.sqrt(np.maximum(0., la * la - proj * proj))[:, None]
    dip = mcp + ray * d[:, None]
    axis = unit(np.stack([-dip[:, 0], front - .82 - dip[:, 1] + .1 * flex[:, 2], -.055 * u], 1))
    for j, pt, dr in [(f1, mcp, pip - mcp), (f2, pip, dip - pip), (tip, dip, axis)]:
        r = rot(base[j])
        r = between(-r[:, 0], dr) @ r
        p[:, j] = g @ mat(r, pt)

    if key in ('charge_hip', 'charge_ads', 'fire', 'fire_ads'):
        return np.zeros(len(u))

    if free_r is not None:
        # During inspect gun-spin, blend cleanly from trigger-seated index -> pose_fit's hooked spin index!
        for j, p_spin in zip(joint, p_orig_idx):
            r_mix = turn(rot(p[:, j]), rot(p_spin), free_r)
            t_mix = pos(p[:, j]) + (pos(p_spin) - pos(p[:, j])) * free_r[:, None]
            p[:, j] = mat(r_mix, t_mix)
        return free_r

    if key in ('idle', 'aim_idle', 'ads_in', 'ads_out', 'walk_loop', 'jog_loop', 'jog_out',
               'sprint_in', 'sprint_loop', 'sprint_out', 'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
               'jump', 'freefall_loop', 'jump_land'):
        # Keep right index comfortably seated on frame/trigger in locomotion/idle (same rest contact as idle[0])
        return np.zeros(len(u))

    def motion(j):
        ix = idsrc[lookup(ns[j])]
        pa = sdata['parents'][ix]
        a = inv(b[:, pa]) @ b[:, ix]
        a0 = inv(src0[pa]) @ src0[ix]
        return R.from_matrix(rot(a) @ rot(a0).T).as_rotvec(degrees=True)

    free = blur(smooth(1., 24., norm(motion(f1)) + .65 * norm(motion(f2))), 1.35, mode='nearest')
    spread = [[-.34, -.94, .10], [.04, -.99, .08], [.15, -.98, -.055]]
    for k, j in enumerate(joint):
        dr = unit(np.array(spread[k]))
        target = between(-rot(base[j])[:, 0], dr) @ rot(base[j])
        r = turn(rot(p[:, j]), rot(g) @ target, free)
        p[:, j] = mat(r, pos(p[:, J[j]] @ old[j]))
    for k in (1, 2, 3):
        j = I('thumb_0%d_r' % k)
        rv = motion(j)
        rv = blur(rv, 1., axis=0, mode='nearest') * np.minimum(.54, 10. / np.maximum(.01, norm(rv)))[:, None]
        q = rot(old[j]) @ R.from_rotvec(rv, degrees=True).as_matrix()
        p[:, j] = p[:, J[j]] @ mat(q, pos(old[j]))
    return free


def correction(frame):
    skin = inv(frame[wp]) @ frame @ ib
    sm = (padw @ skin.reshape(len(ns), 16)).reshape(-1, 4, 4)
    verts = mv(rot(sm), co[pad]) + pos(sm)
    surface = xform(points, skin[trigger])
    edge = surface[surface[:, 1] < np.quantile(surface[:, 1], .64)]
    ref = cKDTree(edge[:, [0, 2]])
    dist, idx = ref.query(verts[:, [0, 2]], k=24)
    y = np.quantile(edge[idx, 1], .08, axis=1)
    mask = smooth(.50, .08, dist[:, 0]) * smooth(1.1, .48, abs(verts[:, 2] + 1.48)) * smooth(-1.25, -.55, verts[:, 1] - y)
    shift = np.clip(y - .008 - verts[:, 1], -.18, .045) * mask * smooth(.52, .12, verts[:, 1] - y)
    delta = np.zeros((na, 3), 'f')
    delta[pad] = np.linalg.solve(rot(sm), np.stack([shift * 0, shift, shift * 0], 1)[..., None])[..., 0] * .01
    return delta


def pad_fit(p, u):
    if u.max() > .95 and not getattr(pad_fit, 'made', False):
        samples = [int(np.abs(u - i).argmin()) for i in (0., .5, 1.)]
        np.savez_compressed(
            job / 'Contact.npz',
            shape=np.stack([correction(p[i]) for i in samples]),
            names=['DW715_Index_Seat', 'DW715_Index_Press', 'DW715_Index_Cocked'],
        )
        pad_fit.made = True
    return np.stack([np.maximum(1. - u * 2., 0.), 1. - abs(2. * u - 1.), np.maximum(u * 2. - 1., 0.)], 1).astype('f')
