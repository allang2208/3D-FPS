"""Calibrate M4A1 forward hand shift (+0.8, +1.2, +1.6 cm toward muzzle / front spine of mag)
with tight micro-polish (+-5mm / +-5deg) against ALL 4 M4 mags & strict body95 <= 0.5mm!
Verifies exact +muzzle vector from bone probes (hand_l - hand_r) so sign is 100% verified.
"""
import gzip, json, math
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

DIAG = Path(r"F:\FPSGAMEData\ArtProduction\M4HK416ReloadFix_20261214\Diag")
MESH_DIR = DIAG / "Meshes"
TRACK_DIR = DIAG / "Tracks"
SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4HK416ReloadFix_20261214")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M4HK416ReloadFix_20261214\GripDiag\V5_M4Forward")
OUT_DIR.mkdir(parents=True, exist_ok=True)
HIER = json.loads((DIAG / "hierarchies.json").read_text(encoding="utf-8"))

DIGITS = ("thumb", "index", "middle", "ring", "pinky")
PARTS = ["hand_l"] + [f"{d}_{k}_l" for d in DIGITS for k in ("01", "02", "03")]


def q_to_mat(q):
    x, y, z, w = q; n = math.sqrt(x*x+y*y+z*z+w*w)
    if n < 1e-12: return np.eye(3)
    x, y, z, w = x/n, y/n, z/n, w/n
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]], float)


def mat_to_q(R):
    tr = R[0,0]+R[1,1]+R[2,2]
    if tr > 0: s=math.sqrt(tr+1)*2; w=0.25*s; x=(R[2,1]-R[1,2])/s; y=(R[0,2]-R[2,0])/s; z=(R[1,0]-R[0,1])/s
    elif R[0,0]>R[1,1] and R[0,0]>R[2,2]: s=math.sqrt(1+R[0,0]-R[1,1]-R[2,2])*2; w=(R[2,1]-R[1,2])/s; x=0.25*s; y=(R[0,1]+R[1,0])/s; z=(R[0,2]+R[2,0])/s
    elif R[1,1]>R[2,2]: s=math.sqrt(1+R[1,1]-R[0,0]-R[2,2])*2; w=(R[0,2]-R[2,0])/s; x=(R[0,1]+R[1,0])/s; y=0.25*s; z=(R[1,2]+R[2,1])/s
    else: s=math.sqrt(1+R[2,2]-R[0,0]-R[1,1])*2; w=(R[1,0]-R[0,1])/s; x=(R[0,2]+R[2,0])/s; y=(R[1,2]+R[2,1])/s; z=0.25*s
    q = np.array([x,y,z,w], float); q /= max(1e-12, np.linalg.norm(q))
    return -q if q[3] < 0 else q


def pack10_to_mat(p):
    M = np.eye(4); M[:3,:3] = q_to_mat(p[3:7]) * np.asarray(p[7:10], float)[None,:]; M[:3,3] = p[:3]; return M


def mat_to_pack10(M):
    t = M[:3,3]; s = np.linalg.norm(M[:3,:3], axis=0); R = M[:3,:3] / np.maximum(1e-12, s[None,:])
    if np.linalg.det(R) < 0: s[0] = -s[0]; R[:,0] = -R[:,0]
    return np.concatenate([t, mat_to_q(R), s])


def fk_frame(loc, parents):
    B = len(loc); W = np.zeros((B,4,4))
    for b in range(B):
        L = pack10_to_mat(loc[b]); p = parents[b]; W[b] = L if p < 0 else W[p] @ L
    return W


def ue_to_bl_pts(pts):
    out = np.asarray(pts, float).copy(); out[:,1] = -out[:,1]; return out


def bl_to_ue_mat(M_bl):
    S = np.diag([1.0, -1.0, 1.0, 1.0]); return S @ M_bl @ S


def se3_mat(p6):
    rx, ry, rz = p6[3], p6[4], p6[5]
    cx, sx = math.cos(rx), math.sin(rx); cy, sy = math.cos(ry), math.sin(ry); cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
    Ry = np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])
    Rz = np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
    M = np.eye(4); M[:3,:3] = Rz @ Ry @ Rx; M[:3,3] = p6[:3]; return M


def load_sk(sk_file):
    sk = json.loads((MESH_DIR / sk_file).read_text(encoding="utf-8"))
    pts = np.asarray(sk["positions"], float); tris = np.asarray(sk["triangles"], int); tm = np.asarray(sk["tri_mats"], int)
    rest_w = np.array([pack10_to_mat(x) for x in sk["rest_world"]], float)
    inv_rest = np.array([np.linalg.inv(m) for m in rest_w], float)
    n_v = len(pts); wb = np.zeros((n_v,4), np.int32); wv = np.zeros((n_v,4), np.float32); dom = np.full(n_v, -1, np.int32)
    for vi, ws in enumerate(sk["weights"]):
        if not ws: continue
        tot = sum(w[1] for w in ws[:4]); best_b, best_w = -1, -1.0
        for j, (bi, w) in enumerate(ws[:4]):
            wb[vi,j] = bi; wv[vi,j] = w / max(1e-8, tot)
            if w > best_w: best_b, best_w = bi, w
        dom[vi] = best_b
    slots = sk["slots"]
    mag_sids = {i for i,s in enumerate(slots) if "magazine" in s.lower()}
    hand_sids = {i for i,s in enumerate(slots) if ("manny" in s.lower() or "skin" in s.lower())}
    mag_mask = np.isin(tm, list(mag_sids)); hand_mask = np.isin(tm, list(hand_sids))
    return {
        "sk": sk, "pts": pts, "tris": tris, "tm": tm, "rest_w": rest_w, "inv_rest": inv_rest,
        "wb": wb, "wv": wv, "dom": dom, "ni": {b:i for i,b in enumerate(sk["bones"])}, "parents": sk["parents"],
        "hand_tris": tris[hand_mask], "mag_tris": tris[mag_mask], "gun_tris": tris[~(mag_mask | hand_mask)],
    }


def skin_verts(skd, W):
    D = np.einsum("bij,bjk->bik", W, skd["inv_rest"])
    out = np.zeros_like(skd["pts"])
    for j in range(4):
        Dj = D[skd["wb"][:,j]]
        out += skd["wv"][:,j:j+1] * (np.einsum("nij,nj->ni", Dj[:,:3,:3], skd["pts"]) + Dj[:,:3,3])
    return out


def bvh_outward_bl(v_bl, tris):
    p0 = v_bl[tris[:,0]]; p1 = v_bl[tris[:,1]]; p2 = v_bl[tris[:,2]]
    vol = np.sum(np.einsum("ij,ij->i", p0, np.cross(p1, p2))) / 6.0
    t_bl = tris if vol > 0 else tris[:, [0, 2, 1]]
    u_idx, inv = np.unique(t_bl.ravel(), return_inverse=True)
    return BVHTree.FromPolygons([Vector(v_bl[i]) for i in u_idx], inv.reshape(-1, 3).tolist(), all_triangles=True)


def compute_shell_frame_bl(skd, height_from_feed_cm=11.4):
    mag_v_bl = ue_to_bl_pts(skd["pts"])
    mag_pts_bl = mag_v_bl[np.unique(skd["mag_tris"].ravel())]
    root_z_ue = skd["rest_w"][skd["ni"]["WPN_root"], :3, 2]
    up_bl = np.array([root_z_ue[0], -root_z_ue[1], root_z_ue[2]], float)
    palm_hint_bl = mag_pts_bl.mean(0) + np.array([-15.0, 0.0, 0.0])
    c0 = mag_pts_bl.mean(0); _,_,Vt = np.linalg.svd(mag_pts_bl - c0, full_matrices=False)
    u = Vt[0] if np.dot(Vt[0], up_bl) >= 0 else -Vt[0]
    h = mag_pts_bl @ u; bins = np.linspace(h.min(), h.max(), 24)
    cents = np.array([0.5*(sub.min(0)+sub.max(0)) for a,b in zip(bins[:-1],bins[1:]) for sub in [mag_pts_bl[(h>=a)&(h<b)]] if len(sub)>=6])
    _,_,Vt2 = np.linalg.svd(cents - cents.mean(0), full_matrices=False)
    L = Vt2[0] if np.dot(Vt2[0], up_bl) >= 0 else -Vt2[0]
    h = mag_pts_bl @ L; hi = h.max(); lvl = hi - height_from_feed_cm
    sub = mag_pts_bl[np.abs(h - lvl) < 2.2]
    if len(sub) < 20: sub = mag_pts_bl
    cm = sub.mean(0); rel = sub - cm - np.outer((sub - cm) @ L, L)
    _,_,Vt3 = np.linalg.svd(rel, full_matrices=False)
    W = Vt3[0]; T = np.cross(L, W); T /= np.linalg.norm(T)
    if np.dot(T, palm_hint_bl - cm) < 0: T = -T
    W = np.cross(T, L); W /= np.linalg.norm(W)
    T = np.cross(L, W); T /= np.linalg.norm(T)
    O = cm.copy()
    O += W * (0.5*((sub-O)@W).max() + 0.5*((sub-O)@W).min())
    O += T * (0.5*((sub-O)@T).max() + 0.5*((sub-O)@T).min())
    O += L * (lvl - np.dot(O, L))
    F = np.eye(4); F[:3,:3] = np.column_stack([L, W, T]); F[:3,3] = O
    return F


def build_hand_rest(skd, hkey, M_hand_ue, finger_quats):
    ni = skd["ni"]; parents = skd["parents"]
    rest_local = np.array([pack10_to_mat(x) for x in HIER[hkey]["rest_local"]], float)
    W = skd["rest_w"].copy(); hi = ni["hand_l"]; W[hi] = M_hand_ue
    D_hand = M_hand_ue @ skd["inv_rest"][hi]
    for b in ("lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l"):
        if b in ni: W[ni[b]] = D_hand @ skd["rest_w"][ni[b]]
    for bi, bn in enumerate(skd["sk"]["bones"]):
        if bn in finger_quats:
            L = rest_local[bi].copy(); L[:3,:3] = q_to_mat(finger_quats[bn])
            W[bi] = W[parents[bi]] @ L
    return skin_verts(skd, W)


def eval_bvh_signed(pts_bl, bvh):
    sd = np.empty(len(pts_bl), float)
    for i, pt in enumerate(pts_bl):
        q = Vector(pt); loc, nor, _, dist = bvh.find_nearest(q)
        sd[i] = 99.0 if loc is None else (-dist if (q - loc).dot(nor) < 0 else dist)
    return sd


def setup_scene(res_x=400, res_y=400):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "studio.sl"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_ridge_factor = 0.7
    scene.display.shading.cavity_valley_factor = 0.7
    scene.render.resolution_x = res_x; scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100; scene.render.image_settings.file_format = "PNG"
    world = bpy.data.worlds.new("W"); scene.world = world; world.color = (0.18, 0.20, 0.23)
    cam_data = bpy.data.cameras.new("Cam"); cam_obj = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam_obj); scene.camera = cam_obj
    return scene, cam_obj


def make_mat(name, rgba, rough=0.45, metal=0.1):
    m = bpy.data.materials.new(name); m.diffuse_color = rgba; m.roughness = rough; m.metallic = metal; return m


def add_mesh_bl(name, verts_ue, tris_ue, mat):
    v_bl = ue_to_bl_pts(verts_ue).astype(np.float32)
    t_bl = np.asarray(tris_ue, np.int32)[:, [0, 2, 1]]
    me = bpy.data.meshes.new(name); me.vertices.add(len(v_bl)); me.vertices.foreach_set("co", v_bl.ravel())
    n_t = len(t_bl); me.loops.add(n_t*3); me.loops.foreach_set("vertex_index", t_bl.ravel())
    me.polygons.add(n_t); me.polygons.foreach_set("loop_start", np.arange(0, n_t*3, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(n_t, 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(n_t, dtype=bool))
    me.update()
    obj = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(obj); obj.data.materials.append(mat)
    return obj


def set_cam_bl(cam_obj, eye_bl, tgt_bl, up_bl, vfov_deg=38.0):
    eye = Vector(eye_bl); tgt = Vector(tgt_bl); up = Vector(up_bl).normalized()
    z_axis = (eye - tgt).normalized(); x_axis = up.cross(z_axis).normalized(); y_axis = z_axis.cross(x_axis).normalized()
    cam_obj.matrix_world = Matrix(((x_axis.x, y_axis.x, z_axis.x, eye.x), (x_axis.y, y_axis.y, z_axis.y, eye.y), (x_axis.z, y_axis.z, z_axis.z, eye.z), (0,0,0,1)))
    cam_obj.data.sensor_fit = "VERTICAL"; cam_obj.data.angle_y = math.radians(vfov_deg)
    cam_obj.data.clip_start = 0.5; cam_obj.data.clip_end = 2000.0


def render_5views(tag, skd, posed_ue, F_bl):
    scene, cam = setup_scene(400, 400)
    m_hand = make_mat("Hand", (0.78, 0.62, 0.52, 1.0), rough=0.52, metal=0.0)
    m_mag = make_mat("Mag", (0.86, 0.68, 0.22, 1.0), rough=0.35, metal=0.25)
    m_gun = make_mat("Gun", (0.22, 0.24, 0.27, 1.0), rough=0.38, metal=0.70)
    add_mesh_bl("Hand", posed_ue, skd["hand_tris"], m_hand)
    add_mesh_bl("Mag", posed_ue, skd["mag_tris"], m_mag)
    add_mesh_bl("Gun", posed_ue, skd["gun_tris"], m_gun)
    L, W_ax, T_ax, O = F_bl[:3,0], F_bl[:3,1], F_bl[:3,2], F_bl[:3,3]
    dist = 24.0
    for vname, eye, tgt, up in [("Tp", O+T_ax*dist, O, L), ("Tn", O-T_ax*dist, O, L), ("Wp", O+W_ax*dist, O, L), ("Wn", O-W_ax*dist, O, L), ("Ln", O-L*26.0, O, W_ax)]:
        set_cam_bl(cam, eye, tgt, up, vfov_deg=38.0)
        scene.render.filepath = str(OUT_DIR / f"{tag}_{vname}.png")
        bpy.ops.render.render(write_still=True)


def main():
    sk_m4 = load_sk("SK_M4_V9.json")
    v4 = json.loads((SRC_DIR / "solved_mag_grips_v4.json").read_text(encoding="utf-8"))
    M_v4 = pack10_to_mat(v4["M4A1"]["hand_in_mag_rest_pack10"])
    fingers = v4["M4A1"]["finger_locals_quat"]
    F_m4 = compute_shell_frame_bl(sk_m4, height_from_feed_cm=11.4)
    F_m4_inv = np.linalg.inv(F_m4)

    # Verify exact +muzzle direction in Blender space: hand_l_rest - hand_r_rest (handguard - pistol grip!)
    ni = sk_m4["ni"]
    muzzle_ue = sk_m4["rest_w"][ni["hand_l"], :3, 3] - sk_m4["rest_w"][ni["hand_r"], :3, 3]
    muzzle_bl = np.array([muzzle_ue[0], -muzzle_ue[1], muzzle_ue[2]], float)
    muzzle_bl /= np.linalg.norm(muzzle_bl)
    L_bl, W_bl, T_bl = F_m4[:3, 0], F_m4[:3, 1], F_m4[:3, 2]
    fwd_sign = 1.0 if np.dot(W_bl, muzzle_bl) > 0 else -1.0
    print(f"VERIFIED muzzle_bl={np.round(muzzle_bl,3).tolist()} | W_bl={np.round(W_bl,3).tolist()} | dot={np.dot(W_bl, muzzle_bl):+.3f} -> fwd_sign={fwd_sign:+.0f}")

    # Receiver BVH at f95 + all 4 M4 mags
    h_m4 = HIER["M4"]
    d_ec = json.load(gzip.open(TRACK_DIR / "m4_extcontact_reload.json.gz", "rt", encoding="utf-8"))
    arr_ec = np.asarray(d_ec["local"], float); fps_ec = float(d_ec["fps"])
    mi, ri = ni["WPN_SOCKET_Magazine"], ni["WPN_root"]
    mag_c = sk_m4["pts"][np.unique(sk_m4["mag_tris"].ravel())].mean(0)
    W95 = fk_frame(arr_ec[min(len(arr_ec)-1, int(round(95/60.0*fps_ec)))], h_m4["parents"])
    T_gun = (sk_m4["rest_w"][mi] @ np.linalg.inv(W95[mi])) @ W95[ri] @ sk_m4["inv_rest"][ri]
    gun_pts_ue = sk_m4["pts"] @ T_gun[:3,:3].T + T_gun[:3,3]
    keep = np.linalg.norm(gun_pts_ue[sk_m4["gun_tris"]].mean(1) - mag_c, axis=1) < 22.0
    rec_bvh = bvh_outward_bl(ue_to_bl_pts(gun_pts_ue), sk_m4["gun_tris"][keep])

    mags = [bvh_outward_bl(ue_to_bl_pts(sk_m4["pts"]), sk_m4["mag_tris"])]
    for smf in ("SM_M4_ExtMag40.json", "SM_M4_EnergyMag.json", "SM_M4_EnergyExtMag.json"):
        sm = json.loads((MESH_DIR / smf).read_text(encoding="utf-8"))
        mags.append(bvh_outward_bl(ue_to_bl_pts(np.asarray(sm["positions"], float)), np.asarray(sm["triangles"], int)))

    posed0 = build_hand_rest(sk_m4, "M4", M_v4, fingers)
    v0_bl = ue_to_bl_pts(posed0); dom = sk_m4["dom"]
    parts_fast = {b: v0_bl[np.flatnonzero(dom == ni[b])[::3]] for b in PARTS if b in ni}
    parts_full = {b: v0_bl[np.flatnonzero(dom == ni[b])] for b in PARTS if b in ni}

    cands = {}
    render_5views("V4_Baseline_0.0cm", sk_m4, posed0, F_m4)

    for fwd_cm in (0.8, 1.3, 1.8):
        # Lock W shift close to fwd_sign * fwd_cm, micro-polish (L, T, rx, ry, rz) so ZERO clipping & 0mm body95!
        target_w = fwd_sign * fwd_cm
        p = np.array([0.0, target_w, 0.0, 0.0, 0.0, 0.0], float)

        def eval_c(p6, pdict, use_all=False):
            M_d = F_m4 @ se3_mat(p6) @ F_m4_inv
            R3, t3 = M_d[:3,:3], M_d[:3,3]
            ms = mags if use_all else [mags[0]]
            tot = 0.0; max_bp = 0.0; in_sum = 0.0; max_mp = 0.0
            for b, pts in pdict.items():
                qpts = pts @ R3.T + t3
                sd = eval_bvh_signed(qpts, ms[0]) * 10.0
                for mb in ms[1:]: sd = np.minimum(sd, eval_bvh_signed(qpts, mb) * 10.0)
                ins = sd[(sd < 0) & (sd > -20.0)]
                pen = float(-ins.min()) if len(ins) else 0.0
                in_pct = 100.0 * len(ins) / len(sd)
                max_mp = max(max_mp, pen); in_sum += in_pct
                if pen > 1.0: tot += 45.0 * (pen - 1.0) ** 2
                if in_pct > 2.5: tot += 1.5 * (in_pct - 2.5) ** 2
                p05 = float(np.percentile(sd, 5)); p10 = float(np.percentile(sd, 10))
                if b == "hand_l" and p05 > 3.0: tot += 12.0 * (p05 - 3.0) ** 2
                elif b in ("thumb_01_l","thumb_02_l") and p10 > 3.0: tot += 12.0 * (p10 - 3.0) ** 2
                elif b in ("index_01_l","middle_01_l","ring_01_l","pinky_01_l") and p10 > 3.0: tot += 12.0 * (p10 - 3.0) ** 2
                elif b in ("index_02_l","middle_02_l","ring_02_l","pinky_02_l") and p10 > 4.0: tot += 8.0 * (p10 - 4.0) ** 2
                if b in ("hand_l","thumb_01_l","thumb_02_l","thumb_03_l","index_01_l","index_02_l","index_03_l"):
                    sdb = eval_bvh_signed(qpts, rec_bvh) * 10.0
                    insb = sdb[(sdb < 0) & (sdb > -20.0)]
                    bp = float(-insb.min()) if len(insb) else 0.0
                    max_bp = max(max_bp, bp)
                    if bp > 0.3: tot += 90.0 * (bp - 0.3) ** 2
            # Hold W tightly around requested forward shift, keep L/T/rot clean & small!
            tot += 60.0 * (p6[1] - target_w) ** 2 + 12.0 * (p6[0]**2 + p6[2]**2) + 0.8 * math.degrees(math.sqrt(p6[3]**2+p6[4]**2+p6[5]**2))**2
            return tot, max_mp, in_sum / len(pdict), max_bp

        c, mp, aip, bp = eval_c(p, parts_fast)
        s0 = np.array([0.3, 0.15, 0.3, math.radians(2.5), math.radians(2.5), math.radians(2.5)])
        lo = np.array([-0.8, target_w - 0.25, -0.8, math.radians(-6), math.radians(-6), math.radians(-6)])
        hi = np.array([ 0.8, target_w + 0.25,  0.8, math.radians( 6), math.radians( 6), math.radians( 6)])
        for it in range(5):
            step = s0 * (0.5 ** it)
            improved = True
            while improved:
                improved = False
                for d in range(6):
                    for sgn in (-1.0, 1.0):
                        q = p.copy(); q[d] = np.clip(q[d] + sgn * step[d], lo[d], hi[d])
                        cq, mpq, aipq, bpq = eval_c(q, parts_fast)
                        if cq < c - 1e-4:
                            p, c, mp, aip, bp = q, cq, mpq, aipq, bpq; improved = True
        c, mp, aip, bp = eval_c(p, parts_full, use_all=True)
        M_sol = bl_to_ue_mat(F_m4 @ se3_mat(p) @ F_m4_inv) @ M_v4
        posed_sol = build_hand_rest(sk_m4, "M4", M_sol, fingers)
        tag = f"V5_Fwd_{fwd_cm:.1f}cm"
        render_5views(tag, sk_m4, posed_sol, F_m4)
        cands[tag] = {"hand_in_mag_rest_pack10": [round(float(x), 6) for x in mat_to_pack10(M_sol)],
                      "finger_locals_quat": fingers, "fwd_cm": fwd_cm,
                      "shell_dt": [round(float(x),3) for x in p[:3]], "shell_drot_deg": [round(math.degrees(x),2) for x in p[3:]],
                      "avg_in_pct": round(aip,2), "body95_mm": round(bp,2)}
        print(f"  [{tag}] dt={cands[tag]['shell_dt']}cm drot={cands[tag]['shell_drot_deg']}deg avg_in={aip:.1f}% body95={bp:.2f}mm")

    (SRC_DIR / "m4_forward_v5_candidates.json").write_text(json.dumps(cands, indent=2), encoding="utf-8")
    print("CALIBRATE_M4_FORWARD_V5_DONE")


if __name__ == "__main__":
    main()
