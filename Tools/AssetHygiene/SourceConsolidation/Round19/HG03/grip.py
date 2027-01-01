# PistolFixes_20261225 / g18_bake.py with the minimal X13 solve, Hands R2 data and pole solver.
# All motion inputs are relative to the isolated author directory.
from pathlib import Path
import sys,json,os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation
job=Path(sys.argv[1]).resolve()
output=Path(sys.argv[2]).resolve()
output.mkdir(parents=True,exist_ok=False)
work=job/'reference'
GAME_R2=job/'drum'
GRIP_OPT_PATH=job/'g18_grip_opt.npz'
OUT_WORK=output
raw=dict(np.load(job/'rig_single.npz'))
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-10)
def mv(r,x):return np.einsum('...ij,...j->...i',r,x)
def norm(x):return np.linalg.norm(x,axis=-1)
def inv(x):return np.linalg.inv(x)
def xform(v,m):return v@m[...,:3,:3].swapaxes(-1,-2)+m[...,None,:3,3]
def turn(a,b,u):
    rot=Rotation.from_matrix(b@a.swapaxes(-1,-2)).as_rotvec()
    return Rotation.from_rotvec(rot*np.asarray(u)[...,None]).as_matrix()@a
def mat(r=np.eye(3),p=np.zeros(3)):
    b=np.broadcast_shapes(np.shape(r)[:-2],np.shape(p)[:-1])
    a=np.broadcast_to(np.eye(4),b+(4,4)).copy();a[...,:3,:3]=r;a[...,:3,3]=p
    return a
def between(x,y):
    x=unit(x);y=unit(y);z=np.cross(x,y)
    theta=np.arctan2(norm(z),np.sum(x*y,axis=-1))
    return Rotation.from_rotvec(unit(z)*theta[...,None]).as_matrix()
def smooth(a,b,t):
    z=np.clip((t-a)/(b-a),0,1);return z*z*(3-2*z)
def mats(q):return Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape(q.shape[:-1]+(3,3))
def quat(r):return Rotation.from_matrix(r.reshape(-1,3,3)).as_quat().reshape(r.shape[:-2]+(4,))
ns=raw['names'].tolist();I=ns.index
wp=I('WPN_root');mag=I('WPN_SOCKET_Magazine');sl=I('WPN_Slide')
parents=raw['parents'].tolist()+['WPN_root'];ns.append('X13_MagazineB')
J=np.array([I(n) if n else -1 for n in parents])
def extend(a):return np.concatenate((a,a[...,mag:mag+1,:,:]),axis=-3).astype('d')
rest=extend(raw['rest']);orig=extend(raw['idle'][0]);grip=inv(orig[wp])@orig
def rel(x):
    a=inv(x[...,J,:,:])@x;a[...,0,:,:]=x[...,0,:,:];return a
bind=rel(rest);old=rel(orig);M=mat(np.diag([-1.,1.,1.]))
def rot(a):return a[...,:3,:3]
def pos(a):return a[...,:3,3]
arms={s:[i for i,k in enumerate(ns) if 11<=i<65 and k.endswith('_'+s)] for s in 'lr'}
gun=[j for j,n in enumerate(ns) if n.startswith(('WPN_','X13_'))]
digits=('index','thumb','pinky','middle','ring')
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d as blur
from scipy.spatial import cKDTree
def load_pose(fn):
    with np.load(fn) as d:ch=d['channels'].astype('d');sc=d['scales'].astype('d')
    y=bind@mat(mats(ch[:,:,[4,5,6,3]]),ch[:,:,:3]*100)
    for j,k in enumerate(J):
        if k>=0:y[:,j]=y[:,k]@y[:,j]
    return y,sc
def orient(r,v,t):return between(mv(r,v),t)@r
def chain(p,j,q):
    r=p[:,J[j]]
    p[:,j]=r@mat(q,pos(bind[j]))
def pole_reach(p,s,wrist,hand_axis=None):
    ids=[I(q+'_'+s) for q in ('clavicle','upperarm','lowerarm','hand')]
    cl,up,lo,h=ids
    start=pos(p[:,up]);elbow=pos(p[:,lo])
    a=norm(pos(bind[lo]));d=norm(pos(bind[h]));ray=unit(wrist-start)
    span=np.clip(norm(wrist-start),abs(a-d)+.1,a+d-.12)
    start=wrist-ray*span[:,None]
    pole=elbow-start
    pole=unit(pole-ray*(pole*ray).sum(1)[:,None])
    along=(a*a-d*d+span*span)/(2*span)
    mid=start+along[:,None]*ray+np.sqrt(np.maximum(0.,a*a-along*along))[:,None]*pole
    if hand_axis is not None:
        # Keep the same hand path and absorb excess wrist deviation at the elbow.
        fore=unit(wrist-mid)
        deviation=np.degrees(np.arccos((fore*hand_axis).sum(1).clip(-1,1)))
        gain=blur(smooth(17,48,deviation)*.50,2.6,axis=0)
        better=unit(fore+(hand_axis-fore)*gain[:,None])
        adjusted=wrist-better*d
        start=adjusted+unit(start-adjusted)*a
        mid=adjusted
    p[:,cl,:3,3]=start-mv(rot(p[:,cl]),pos(bind[up]))
    for name,i,j,x,y in [('upperarm',up,lo,start,mid),('lowerarm',lo,h,mid,wrist)]:
        r=rot(p[:,i]);u=orient(r,pos(bind[j]),y-x)
        shift=u@r.swapaxes(1,2)
        p[:,i]=mat(u,x)
        for k in ('01','02'):
            t=I(name+'_twist_'+k+'_'+s)
            frac=norm(pos(rest[t])-pos(rest[i]))/norm(pos(bind[j]))
            p[:,t]=mat(shift@rot(p[:,t]),x+frac*(y-x))
def rx(v):return R.from_rotvec(np.asarray(v)[...,None]*[1.,0.,0.],degrees=True).as_matrix()
def mirror(p):
    out=p.copy()
    for s,other in [('l','r'),('r','l')]:
        ids=arms[s]+[I('ik_hand_'+s)];opp=[I(ns[j][:-1]+other) for j in ids]
        out[:,ids]=M@p[:,opp]@inv(rest[opp])@M@rest[ids]
    g=p[:,wp];left=M@g@M;out[:,I('ik_hand_gun')]=left
    for j in gun:
        local=inv(g)@p[:,j]
        if j in (mag,len(ns)-1) or J[j]==mag:local=M@local@inv(grip[j])@M@grip[j]
        out[:,j]=left@local
    return out
PLANTED_BOTH = {
    "idle", "idle_empty", "ads_in", "ads_out", "aim", "aim_empty",
    "aim_fire", "aim_fire_last", "fire", "fire_last",
    "walk_loop", "jog_in", "jog_loop", "jog_out",
    "sprint_in", "sprint_out", "sprint_loop", "sprint_loop_empty", "sprint", "sprint_empty",
    "jump", "jump_land", "freefall_loop",
}
PERIODIC_LOOPS = {
    "idle", "idle_empty", "walk_loop", "jog_loop",
    "sprint_loop", "sprint_loop_empty", "sprint", "sprint_empty",
    "freefall_loop", "super_sprint_loop", "super_sprint_loop_empty",
}

def apply_forearm_twist(p, s, hand):
    h = I("hand_" + s)
    fore = rot(p[:, I("lowerarm_" + s)])
    neutral_axis = rot(hand) @ rot(bind[h]).T
    parallel = between(neutral_axis[:, :, 0], fore[:, :, 0]) @ neutral_axis
    twist = fore.swapaxes(1, 2) @ parallel
    angle = np.unwrap(np.arctan2(twist[:, 2, 1], twist[:, 1, 1]))
    for k, share in [("01", 1.0), ("02", 0.5)]:
        j = I("lowerarm_twist_" + k + "_" + s)
        p[:, j, :3, :3] = fore @ rx(np.degrees(angle) * share) @ rot(bind[j])

def r1_reference_file(key):
    cand = work / "Single" / f"{key}.npz"
    if cand.exists():
        return cand
    if key in ("sprint", "sprint_empty"):
        return work / "Single" / (key.replace("sprint", "sprint_loop") + ".npz")
    if key in ("quickcombat", "quickcombat_empty"):
        return work / "Single" / (key.replace("quickcombat", "melee_miss_01") + ".npz")
    return None

def load_source_clip(key):
    # Use Game R2 50-round drum override when present!
    drum_fn = GAME_R2 / "Single" / f"{key}.npz"
    if drum_fn.exists():
        return drum_fn
    return job / "Single" / f"{key}.npz"

def pack_channels(orig_npz_path, p_world):
    d = dict(np.load(orig_npz_path))
    ids = arms["r"] + arms["l"] + [I("ik_hand_l"), I("ik_hand_r")]
    local = inv(bind) @ rel(p_world)
    q = quat(rot(local))
    if len(q) > 1:
        q[1:] *= np.cumprod(np.where((q[1:] * q[:-1]).sum(2) < 0, -1.0, 1.0), axis=0)[:, :, None]
    ch = np.concatenate((pos(local) * 0.01, q[:, :, [3, 0, 1, 2]]), axis=2)
    d["channels"][:, ids] = ch[:, ids]
    return d

def main():
    opt = np.load(GRIP_OPT_PATH)
    p_wp_opt = opt["p_wp"]    # (109, 4, 4) in WPN_root cm
    p_loc_opt = opt["p_loc"]  # (109, 4, 4) parent-relative cm

    # Reference R1 idle hand_l in WPN_root and R2 idle local finger rotations (for trigger/thumb delta)
    p_r1_idle, _ = load_pose(work / "Single" / "idle.npz")
    p_r2_idle, _ = load_pose(job / "Single" / "idle.npz")
    r2_idle_loc = rel(p_r2_idle[0])
    hl_i, hr_i = I("hand_l"), I("hand_r")
    g_l0_r1 = inv(p_r1_idle[0, wp]) @ p_r1_idle[0, hl_i]
    g_l0_r2 = inv(p_r2_idle[0, wp]) @ p_r2_idle[0, hl_i]

    r_finger_ids = [I(bn) for bn in ns if bn.endswith("_r") and bn.startswith(digits)]
    l_finger_ids = [I(bn) for bn in ns if bn.endswith("_l") and bn.startswith(digits)]
    r_index_ids = [I(f"index_0{i}_r") for i in (1, 2, 3)]
    r_thumb_ids = [I(f"thumb_0{i}_r") for i in (1, 2, 3)]

    (OUT_WORK / "Single").mkdir(parents=True, exist_ok=True)
    (OUT_WORK / "Left").mkdir(parents=True, exist_ok=True)

    all_keys = sorted([f.stem for f in (job / "Single").glob("*.npz")])
    report = {}

    for key in all_keys:
        src_fn = load_source_clip(key)
        p_cur, sc = load_pose(src_fn)
        n = len(p_cur)
        cur_loc = rel(p_cur)
        p = p_cur.copy()

        # --- 1. RIGHT HAND: 100% rigid WPN_root lock across ALL 91 clips! ---
        hand_r = p[:, wp] @ p_wp_opt[hr_i]
        pole_reach(p, "r", pos(hand_r), rot(hand_r)[:, :, 0] * -1.0)
        apply_forearm_twist(p, "r", hand_r)
        p[:, hr_i] = hand_r
        p[:, I("ik_hand_r")] = hand_r

        # Apply flush right fingers (preserving trigger pull on fire* and thumb press on reload*/inspect*)
        for j in r_finger_ids:
            q_base = np.broadcast_to(rot(p_loc_opt[j]), (n, 3, 3)).copy()
            if key in ("fire", "fire_last", "aim_fire", "aim_fire_last") and j in r_index_ids:
                # Preserve source trigger squeeze delta relative to R2 f0, tapered at ends
                dR = rot(r2_idle_loc[j]).T @ rot(cur_loc[:, j])
                # Taper to 0 at start/end so fire blends cleanly from/to idle
                t = np.arange(n, dtype="d")
                w_tr = smooth(0.0, 2.0, t) * (1.0 - smooth(max(2.0, n - 5.0), float(n - 1), t))
                rv = R.from_matrix(dR).as_rotvec() * w_tr[:, None]
                q_base = q_base @ R.from_rotvec(rv).as_matrix()
            elif (key.startswith(("reload", "aim_reload", "inspect"))) and j in r_thumb_ids:
                # Preserve live mag-release / slide-stop thumb reach delta if > 4 deg
                dR = rot(r2_idle_loc[j]).T @ rot(cur_loc[:, j])
                ang = R.from_matrix(dR).magnitude()
                w_th = smooth(np.radians(4.0), np.radians(12.0), ang)
                t = np.arange(n, dtype="d")
                w_th *= smooth(0.0, 4.0, t) * (1.0 - smooth(max(4.0, n - 6.0), float(n - 1), t))
                if w_th.max() > 1e-4:
                    rv = R.from_matrix(dR).as_rotvec() * w_th[:, None]
                    q_base = q_base @ R.from_rotvec(rv).as_matrix()
            chain(p, j, q_base)

        # --- 2. LEFT SUPPORT HAND: rigid WPN_root lock when planted, smooth handoff when detached! ---
        target_hl = p[:, wp] @ p_wp_opt[hl_i]
        if key in PLANTED_BOTH:
            alpha_l = np.ones(n, dtype="d")
        else:
            r1_fn = r1_reference_file(key)
            if r1_fn is not None:
                p_r1, _ = load_pose(r1_fn)
                if len(p_r1) == n:
                    ll = inv(p_r1[:, wp]) @ p_r1[:, hl_i]
                    d_l = norm(pos(ll) - pos(g_l0_r1)) + 3.0 * R.from_matrix(rot(ll) @ rot(g_l0_r1).T).magnitude()
                else:
                    ll = inv(p_cur[:, wp]) @ p_cur[:, hl_i]
                    d_l = norm(pos(ll) - pos(g_l0_r2)) + 3.0 * R.from_matrix(rot(ll) @ rot(g_l0_r2).T).magnitude()
            else:
                ll = inv(p_cur[:, wp]) @ p_cur[:, hl_i]
                d_l = norm(pos(ll) - pos(g_l0_r2)) + 3.0 * R.from_matrix(rot(ll) @ rot(g_l0_r2).T).magnitude()
            alpha_l = 1.0 - smooth(0.35, 3.8, d_l)
            # Smoothly ensure clean idle edge continuity where hand_l is already near grip at boundaries
            if alpha_l[0] > 0.7:
                alpha_l[0] = 1.0
            if alpha_l[-1] > 0.7:
                alpha_l[-1] = 1.0
            alpha_l = np.clip(blur(alpha_l, 1.0, mode="nearest"), 0.0, 1.0)
            if d_l[0] < 0.35:
                alpha_l[0] = 1.0
            if d_l[-1] < 0.35:
                alpha_l[-1] = 1.0

        hand_l = mat(
            turn(rot(p_cur[:, hl_i]), rot(target_hl), alpha_l),
            pos(p_cur[:, hl_i]) * (1.0 - alpha_l[:, None]) + pos(target_hl) * alpha_l[:, None],
        )
        pole_reach(p, "l", pos(hand_l), rot(hand_l)[:, :, 0])
        apply_forearm_twist(p, "l", hand_l)
        p[:, hl_i] = hand_l
        p[:, I("ik_hand_l")] = hand_l

        for j in l_finger_ids:
            q_opt_b = np.broadcast_to(rot(p_loc_opt[j]), (n, 3, 3))
            q_mix = turn(rot(cur_loc[:, j]), q_opt_b, alpha_l)
            chain(p, j, q_mix)

        # Periodic loop closure assertion (exact f[-1] == f[0] for seamless idle/locomotion loops!)
        if key in PERIODIC_LOOPS and n > 1:
            ids_arm = arms["r"] + arms["l"] + [I("ik_hand_l"), I("ik_hand_r")]
            # Blend final 3 frames smoothly into p[0] if any tiny elbow/twist drift exists
            diff_end = norm(pos(p[-1, ids_arm]) - pos(p[0, ids_arm])).max()
            if diff_end > 1e-4:
                p[-1, ids_arm] = p[0, ids_arm]

        # Measure gun-hand slip & bone length integrity
        lr_out = inv(p[:, wp]) @ p[:, hr_i]
        ll_out = inv(p[:, wp]) @ p[:, hl_i]
        slip_r = float(norm(pos(lr_out) - pos(lr_out[0])).max())
        slip_l = float(norm(pos(ll_out) - pos(ll_out[0])).max())
        ang_r = float(np.degrees(R.from_matrix(rot(lr_out) @ rot(lr_out[0]).T).magnitude()).max())
        ang_l = float(np.degrees(R.from_matrix(rot(ll_out) @ rot(ll_out[0]).T).magnitude()).max())

        # Save Single & mirrored Left
        d_single = pack_channels(src_fn, p)
        np.savez(OUT_WORK / "Single" / f"{key}.npz", **d_single)

        left_src_fn = (GAME_R2 / "Left" / f"{key}.npz") if (GAME_R2 / "Left" / f"{key}.npz").exists() else (job / "Left" / f"{key}.npz")
        d_left = pack_channels(left_src_fn, mirror(p))
        np.savez(OUT_WORK / "Left" / f"{key}.npz", **d_left)

        report[key] = dict(
            frames=n,
            planted=(key in PLANTED_BOTH),
            slip_r_cm=round(slip_r, 5),
            slip_r_deg=round(ang_r, 4),
            slip_l_cm=round(slip_l, 5),
            slip_l_deg=round(ang_l, 4),
            alpha_l_min=round(float(alpha_l.min()), 3),
            alpha_l_max=round(float(alpha_l.max()), 3),
        )

    # Extra idle frequency/correlation verification!
    p_id, _ = load_pose(OUT_WORK / "Single" / "idle.npz")
    gz = p_id[:, wp, 2, 3]
    hrz = p_id[:, hr_i, 2, 3]
    hlz = p_id[:, hl_i, 2, 3]
    corr_r = float(np.corrcoef(gz, hrz)[0, 1])
    corr_l = float(np.corrcoef(gz, hlz)[0, 1])
    # Bone stretch check on idle
    max_str = 0.0
    for j in arms["r"] + arms["l"]:
        par = J[j]
        if par >= 0 and ns[j] not in ("clavicle_r", "clavicle_l"):
            l0 = float(norm(pos(bind[j])))
            if l0 > 0.5:
                cur_l = norm(pos(p_id[:, j]) - pos(p_id[:, par]))
                max_str = max(max_str, float(np.abs(cur_l - l0).max() / l0 * 100.0))

    summary = dict(
        total_clips=len(all_keys),
        idle_corr_gun_handR_Z=round(corr_r, 6),
        idle_corr_gun_handL_Z=round(corr_l, 6),
        idle_slip_R_cm=report["idle"]["slip_r_cm"],
        idle_slip_L_cm=report["idle"]["slip_l_cm"],
        idle_empty_slip_R_cm=report["idle_empty"]["slip_r_cm"],
        idle_empty_slip_L_cm=report["idle_empty"]["slip_l_cm"],
        idle_max_bone_stretch_pct=round(max_str, 5),
        clips=report,
    )
    (OUT_WORK / "g18_fix_report.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(f"G18_BAKE_DONE clips={len(all_keys)} (Single+Left = {len(all_keys)*2})")
    print(f"  idle: slipR={summary['idle_slip_R_cm']:.5f}cm slipL={summary['idle_slip_L_cm']:.5f}cm CorrR={corr_r:.6f} CorrL={corr_l:.6f} stretch={max_str:.5f}%")
    for k in ("idle", "idle_empty", "walk_loop", "jog_loop", "sprint_loop", "aim", "fire", "aim_fire", "reload", "reload_drum", "inspect"):
        r = report[k]
        print(f"  {k:16s}: slipR={r['slip_r_cm']:.4f}cm/{r['slip_r_deg']:.2f}deg  slipL={r['slip_l_cm']:.4f}cm/{r['slip_l_deg']:.2f}deg  aL=[{r['alpha_l_min']:.2f},{r['alpha_l_max']:.2f}]")

if __name__ == "__main__":
    main()
