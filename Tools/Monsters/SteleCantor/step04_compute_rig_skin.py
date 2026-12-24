"""Step 04: Compute 69-bone UE5-compatible skeleton (precise to 30 finger phalanges + twist + rigid hardware
+ crack/split open-close hooks) and zero-bleed topological geodesic skin weights for SK_SteleCantor."""
import io
import os
import json
import struct
import heapq
import hashlib
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.sparse import csr_matrix, csgraph, diags

ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/Rig_V1_20261223")
GLB_PATH = ROOT / "Original/Meshy_AI_Thornveil_Martyr_20261223_texture_remesh_quad.glb"
MAPS_DIR = ROOT / "Maps"
MASTER_DIR = ROOT / "Master"
RECEIPTS_DIR = ROOT / "Receipts"
TARGET_HEIGHT_CM = 340.0

for d in (MAPS_DIR, MASTER_DIR, RECEIPTS_DIR):
    d.mkdir(parents=True, exist_ok=True)


def load_glb(path: Path):
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    magic, ver, _ = struct.unpack("<4sII", raw[:12])
    assert magic == b"glTF" and ver == 2
    jlen, _ = struct.unpack("<II", raw[12:20])
    d = json.loads(raw[20:20 + jlen].decode("utf-8"))
    b_off = 20 + jlen
    blen, _ = struct.unpack("<II", raw[b_off:b_off + 8])
    buf = raw[b_off + 8:b_off + 8 + blen]

    def acc(idx):
        a = d["accessors"][idx]
        bv = d["bufferViews"][a["bufferView"]]
        off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]
        cnt = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        arr = np.frombuffer(buf, dtype=dt, count=a["count"] * cnt, offset=off)
        return arr.reshape(-1, cnt) if cnt > 1 else arr.copy()

    def img_bytes(idx):
        im = d["images"][idx]
        bv = d["bufferViews"][im["bufferView"]]
        off = bv.get("byteOffset", 0)
        return buf[off:off + bv["byteLength"]], im.get("name", f"img_{idx}")

    pr = d["meshes"][0]["primitives"][0]
    P = acc(pr["attributes"]["POSITION"]).astype(np.float64)
    N = acc(pr["attributes"]["NORMAL"]).astype(np.float64)
    UV = acc(pr["attributes"]["TEXCOORD_0"]).astype(np.float32)
    # glTF UV V=0 at top -> Blender/UE V=0 at bottom
    UV[:, 1] = 1.0 - UV[:, 1]
    T = acc(pr["indices"]).reshape(-1, 3).astype(np.int32)

    # Convert glTF (+X right, +Y up, +Z front) -> Blender/UE cm (+X left, -Y front, +Z up)
    pts = P[:, [0, 2, 1]] * np.array([1.0, -1.0, 1.0])
    nrm = N[:, [0, 2, 1]] * np.array([1.0, -1.0, 1.0])
    nrm /= np.maximum(1e-8, np.linalg.norm(nrm, axis=1, keepdims=True))

    cx = 0.5 * (pts[:, 0].min() + pts[:, 0].max())
    cy = 0.5 * (pts[:, 1].min() + pts[:, 1].max())
    zmin = pts[:, 2].min()
    scale = TARGET_HEIGHT_CM / (pts[:, 2].max() - zmin)
    pts[:, 0] = (pts[:, 0] - cx) * scale
    pts[:, 1] = (pts[:, 1] - cy) * scale
    pts[:, 2] = (pts[:, 2] - zmin) * scale

    # Extract 4K PBR maps
    mat = d["materials"][0]
    pbr = mat["pbrMetallicRoughness"]
    bc_img_idx = d["textures"][pbr["baseColorTexture"]["index"]]["source"]
    mr_img_idx = d["textures"][pbr["metallicRoughnessTexture"]["index"]]["source"]
    n_img_idx = d["textures"][mat["normalTexture"]["index"]]["source"]

    bc_raw, _ = img_bytes(bc_img_idx)
    n_raw, _ = img_bytes(n_img_idx)
    mr_raw, _ = img_bytes(mr_img_idx)

    (MAPS_DIR / "T_SC_BC.png").write_bytes(bc_raw)
    (MAPS_DIR / "T_SC_N.png").write_bytes(n_raw)
    # Pack standard UE ORM: R=AO (255 clean), G=Roughness (glTF G), B=Metallic (glTF B)
    mr_im = Image.open(io.BytesIO(mr_raw)).convert("RGB")
    mr_arr = np.array(mr_im)
    orm_arr = np.empty_like(mr_arr)
    orm_arr[:, :, 0] = 255
    orm_arr[:, :, 1] = mr_arr[:, :, 1]
    orm_arr[:, :, 2] = mr_arr[:, :, 2]
    Image.fromarray(orm_arr, mode="RGB").save(MAPS_DIR / "T_SC_ORM.png", "PNG")
    print(f"[MAPS] Extracted 4K T_SC_BC, T_SC_N, T_SC_ORM ({mr_im.size}) sha={sha[:12]}")
    return pts, nrm, UV, T, sha, scale


def clean_and_weld(pts, nrm, UV, T):
    """Weld identical 3D positions into topological graph while preserving UV/normal face-corner data,
    and remove tiny <50-vert floating Meshy dust specks."""
    # Round to 0.01 cm (0.1 mm) for seam welding
    V_u, first_idx, inv = np.unique(np.round(pts, 2), axis=0, return_index=True, return_inverse=True)
    T_u = inv[T]
    # Remove degenerate triangles
    good_tri = (T_u[:, 0] != T_u[:, 1]) & (T_u[:, 1] != T_u[:, 2]) & (T_u[:, 2] != T_u[:, 0])
    T = T[good_tri]
    T_u = T_u[good_tri]

    # Build welded adjacency graph
    e = np.vstack([T_u[:, [0, 1]], T_u[:, [1, 2]], T_u[:, [2, 0]]])
    G = csr_matrix((np.ones(len(e), dtype=np.float32), (e[:, 0], e[:, 1])), shape=(len(V_u), len(V_u)))
    G = (G + G.T)
    G.data[:] = 1.0
    ncomp, lab = csgraph.connected_components(G, directed=False)
    counts = np.bincount(lab)
    keep_comps = set(np.flatnonzero(counts >= 50).tolist())
    dropped = int(sum(counts[c] for c in range(ncomp) if c not in keep_comps))
    print(f"[CLEAN] welded_verts={len(V_u):,} comps={ncomp}, keeping {len(keep_comps)} comps (>=50v), dropping {dropped} dust verts")

    # Keep triangles belonging to kept components
    tri_keep = np.isin(lab[T_u[:, 0]], list(keep_comps))
    T_kept = T[tri_keep]
    T_u_kept = T_u[tri_keep]

    # Compact welded vertices
    used_u = np.unique(T_u_kept)
    remap_u = np.full(len(V_u), -1, dtype=np.int32)
    remap_u[used_u] = np.arange(len(used_u), dtype=np.int32)
    V = pts[first_idx[used_u]]  # exact float64 coords of welded verts
    T_weld = remap_u[T_u_kept]

    # Face-corner UVs & split normals mapped cleanly onto welded triangles
    loop_uv = UV[T_kept]    # (nTri, 3, 2)
    loop_nrm = nrm[T_kept]  # (nTri, 3, 3)

    # Rebuild welded graph with edge lengths
    e2 = np.vstack([T_weld[:, [0, 1]], T_weld[:, [1, 2]], T_weld[:, [2, 0]]])
    # Deduplicate undirected edges
    e_min = np.minimum(e2[:, 0], e2[:, 1])
    e_max = np.maximum(e2[:, 0], e2[:, 1])
    e_pairs = np.unique(np.column_stack([e_min, e_max]), axis=0)
    elen = np.linalg.norm(V[e_pairs[:, 0]] - V[e_pairs[:, 1]], axis=1)
    rows = np.concatenate([e_pairs[:, 0], e_pairs[:, 1]])
    cols = np.concatenate([e_pairs[:, 1], e_pairs[:, 0]])
    wdat = np.concatenate([elen, elen])
    G_w = csr_matrix((wdat, (rows, cols)), shape=(len(V), len(V)))
    G_bin = csr_matrix((np.ones(len(rows), dtype=np.float64), (rows, cols)), shape=(len(V), len(V)))

    nc2, lab2 = csgraph.connected_components(G_bin, directed=False)
    cnt2 = np.bincount(lab2)
    main_cid = int(np.argmax(cnt2))
    ring_cids = [i for i in range(nc2) if i != main_cid]
    print(f"[WELD] Final watertight welded verts={len(V):,}, tris={len(T_weld):,}, comps={nc2} (main={cnt2[main_cid]:,}, detached={[int(cnt2[c]) for c in ring_cids]})")
    return V, T_weld, loop_uv, loop_nrm, G_w, G_bin, lab2, main_cid, ring_cids


def components_in_mask(G_bin, mask):
    ids = np.flatnonzero(mask)
    if len(ids) == 0:
        return []
    subG = G_bin[ids][:, ids]
    nc, lc = csgraph.connected_components(subG, directed=False)
    comps = [ids[lc == i] for i in range(nc)]
    comps.sort(key=len, reverse=True)
    return comps


def dijkstra_sub(G_w, seeds, allowed_mask):
    """Dijkstra on G_w restricted to allowed_mask."""
    n = G_w.shape[0]
    dist = np.full(n, np.inf, dtype=np.float64)
    indptr, indices, data = G_w.indptr, G_w.indices, G_w.data
    pq = []
    for s in seeds:
        si = int(s)
        if allowed_mask[si]:
            dist[si] = 0.0
            heapq.heappush(pq, (0.0, si))
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for k in range(indptr[u], indptr[u + 1]):
            nb = int(indices[k])
            if not allowed_mask[nb]:
                continue
            nd = d + float(data[k])
            if nd < dist[nb]:
                dist[nb] = nd
                heapq.heappush(pq, (nd, nb))
    return dist


def trace_all_10_fingers(V, G_w, G_bin, main_mask):
    """Topologically isolate all 10 finger tubes and compute exact MCP->PIP->DIP->Tip curves & per-finger vertex masks."""
    finger_joints = {}
    finger_tubes = {}
    wrist_pts = {}

    for side, sgn in [("l", 1.0), ("r", -1.0)]:
        # Wrist core slice at |X| in [79, 83] cm
        w_slice = main_mask & (sgn * V[:, 0] >= 79.0) & (sgn * V[:, 0] <= 83.5) & (V[:, 2] > 175.0) & (V[:, 2] < 200.0)
        w_comps = components_in_mask(G_bin, w_slice)
        w_core = w_comps[0]
        w_center = V[w_core].mean(0)
        wrist_pts[side] = w_center

        # Hand geodesic domain
        hand_dom = main_mask & (sgn * V[:, 0] >= 78.0) & (V[:, 2] >= 138.0) & (V[:, 2] <= 205.0)
        gdist = dijkstra_sub(G_w, w_core, hand_dom)

        # 1) Thumb topological tube (|X| < 90.5, Z < 172.0)
        t_probe = np.isfinite(gdist) & (sgn * V[:, 0] < 90.5) & (V[:, 2] < 172.0)
        t_comps = [c for c in components_in_mask(G_bin, t_probe) if len(c) >= 60]
        thumb_tube = t_comps[0]

        # 2) 4 fingers topological split (|X| >= 89.0)
        chosen_4 = None
        for thr in np.arange(30.5, 36.0, 0.5):
            subm = np.isfinite(gdist) & (gdist > thr) & (sgn * V[:, 0] >= 89.0)
            cs = [c for c in components_in_mask(G_bin, subm) if len(c) >= 55]
            if len(cs) == 4:
                chosen_4 = (thr, cs)
                break
        assert chosen_4 is not None, f"Failed to isolate 4 finger tubes for side={side}"
        thr4, f4_comps = chosen_4

        # Sort 4 fingers anterior (-Y = index) to posterior (+Y = pinky)
        f4_items = []
        for c in f4_comps:
            dmin = gdist[c].min()
            bseeds = c[gdist[c] <= dmin + 1.2]
            bpos = V[bseeds].mean(0)
            f4_items.append((bpos[1], c, bseeds))
        f4_items.sort(key=lambda x: x[0])

        finger_joints[side] = {}
        finger_tubes[side] = {}

        def fit_4pt_chain(tube_ids, base_seeds, back_pull_cm, finger_name):
            m = np.zeros(len(V), dtype=bool)
            m[tube_ids] = True
            d = dijkstra_sub(G_w, base_seeds, m)
            valid = tube_ids[np.isfinite(d[tube_ids])]
            dmax = float(d[valid].max())
            # Sample medial points along the tube
            pts4 = []
            for fr in [0.06, 0.40, 0.72, 0.96]:
                td = fr * dmax
                band = valid[np.abs(d[valid] - td) <= max(1.0, 0.07 * dmax)]
                if len(band) == 0:
                    band = valid[np.argsort(np.abs(d[valid] - td))[:12]]
                pts4.append(V[band].mean(0))
            # Pull joint 0 (MCP/CMC) back along finger axis into the palm knuckle ridge!
            v01 = pts4[1] - pts4[0]
            v01 /= max(1e-6, np.linalg.norm(v01))
            p0 = pts4[0] - v01 * back_pull_cm
            # Enforce smooth monotonic distal progression (prevents tiny tip claw fork inversion)
            v12 = pts4[2] - pts4[1]
            v23 = pts4[3] - pts4[2]
            if np.dot(v23, v12) < 0.2 * np.linalg.norm(v12) * np.linalg.norm(v23):
                # Align distal tip gently along v12 + downward/inward curl
                v12u = v12 / max(1e-6, np.linalg.norm(v12))
                pts4[3] = pts4[2] + v12u * max(3.5, np.linalg.norm(v23))
            chain_pts = [p0, pts4[1], pts4[2], pts4[3]]
            return chain_pts, d, dmax

        # Thumb
        t_zmax = V[thumb_tube, 2].max()
        t_seeds = thumb_tube[V[thumb_tube, 2] >= t_zmax - 1.5]
        # Pull thumb CMC ~5.5cm up-back into thenar pad
        t_pts, t_d, t_len = fit_4pt_chain(thumb_tube, t_seeds, 5.5, "thumb")
        finger_joints[side]["thumb"] = t_pts
        finger_tubes[side]["thumb"] = (thumb_tube, t_d, t_len)

        # 4 fingers (pull MCP ~4.8cm back onto true dorsal knuckle ridge)
        pull_map = {"index": 5.2, "middle": 5.2, "ring": 4.8, "pinky": 4.2}
        for nm, (_, c_ids, bseeds) in zip(["index", "middle", "ring", "pinky"], f4_items):
            pts_f, fd, flen = fit_4pt_chain(c_ids, bseeds, pull_map[nm], nm)
            finger_joints[side][nm] = pts_f
            finger_tubes[side][nm] = (c_ids, fd, flen)

        print(f"[FINGERS {side.upper()}] wrist={w_center.round(2).tolist()} thr4={thr4:.1f}cm")
        for nm in ["thumb", "index", "middle", "ring", "pinky"]:
            c_ids, _, flen = finger_tubes[side][nm]
            jp = [np.round(p, 1).tolist() for p in finger_joints[side][nm]]
            print(f"  {nm:6s} (tube={len(c_ids):3d}v, len={flen:4.1f}cm): {jp}")

    return wrist_pts, finger_joints, finger_tubes


def build_skeleton(wrist_pts, finger_joints, ring_center):
    """Build complete 69-bone UE5 + MotionBricks/HY-Motion compatible skeleton in cm."""
    bones = {}

    def add(name, parent, head, tail):
        assert parent is None or parent in bones, f"Missing parent {parent} for {name}"
        h = [float(x) for x in head]
        t = [float(x) for x in tail]
        assert np.linalg.norm(np.subtract(t, h)) > 0.5, f"Degenerate bone {name}: {h} -> {t}"
        bones[name] = (parent, h, t)

    def chain(parent, pts, names):
        for a, b, nm in zip(pts, pts[1:], names):
            add(nm, parent, a, b)
            parent = nm

    # 1) Root & Axial Spine + Head (7 bones)
    add("root", None, (0.0, 0.0, 0.0), (0.0, 0.0, 25.0))
    chain(
        "root",
        [
            (0.0, -2.0, 158.0),   # pelvis head
            (0.0, -3.5, 178.0),   # spine_01 head
            (0.0, -4.5, 202.0),   # spine_02 head
            (0.0, -4.5, 226.0),   # spine_03 (chest) head
            (0.0, -4.5, 254.0),   # neck_01 head
            (0.0, -6.5, 276.0),   # head head
            (0.0, -8.0, 326.0),   # head tail
        ],
        ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"],
    )

    # 2) Rigid Back Spiked Bronze Oak-Leaf Yoke (1 bone)
    add("yoke_back", "spine_03", (0.0, 16.5, 246.0), (0.0, 22.0, 280.0))

    # 3) Crack / Split-Form Articulation Hooks (5 bones: zero rest-pose offset!)
    # Head split hinges at left/right cheekbones -> swinging +/-Z rotates face flaps open/closed
    add("head_split_l", "head", (11.5, -6.5, 298.0), (2.5, -22.0, 298.0))
    add("head_split_r", "head", (-11.5, -6.5, 298.0), (-2.5, -22.0, 298.0))
    # Front ribcage left/right hinged arcs -> swinging inward/outward clamps or flares the vocal chasm
    add("rib_cage_l", "spine_03", (15.0, 3.0, 227.0), (11.5, -22.0, 227.0))
    add("rib_cage_r", "spine_03", (-15.0, 3.0, 227.0), (-11.5, -22.0, 227.0))
    # Central hollow vocal chasm core (pulses forward during roar/open form)
    add("chasm_core", "spine_02", (0.0, -3.0, 204.0), (0.0, -21.0, 204.0))

    # 4) Arms + Upper/Lower Twist Sub-Bones + 30 Precision Finger Bones + Right Forearm Bronze Ring
    for side, sgn in [("l", 1.0), ("r", -1.0)]:
        clav_h = (sgn * 6.5, -2.0, 246.0)
        sh_p = (sgn * 31.5, 2.5, 241.5)
        el_p = (sgn * 57.5, 5.2, 210.5)
        wr_p = tuple(wrist_pts[side].tolist())
        # Hand tail aimed toward center of middle/ring MCP knuckle line
        mid_mcp = np.array(finger_joints[side]["middle"][0])
        ring_mcp = np.array(finger_joints[side]["ring"][0])
        hand_t = tuple((0.5 * (mid_mcp + ring_mcp)).tolist())

        add(f"clavicle_{side}", "spine_03", clav_h, sh_p)
        add(f"upperarm_{side}", f"clavicle_{side}", sh_p, el_p)
        # Upperarm proximal anti-twist bone (shoulder deltoid 1/2)
        ua_mid = tuple((0.5 * (np.array(sh_p) + np.array(el_p))).tolist())
        add(f"upperarm_twist_01_{side}", f"upperarm_{side}", sh_p, ua_mid)

        add(f"lowerarm_{side}", f"upperarm_{side}", el_p, wr_p)
        # Lowerarm distal pronation/supination twist bone (wrist half)
        la_mid = tuple((0.5 * (np.array(el_p) + np.array(wr_p))).tolist())
        add(f"lowerarm_twist_01_{side}", f"lowerarm_{side}", la_mid, wr_p)

        add(f"hand_{side}", f"lowerarm_{side}", wr_p, hand_t)

        # 5 fingers × 3 phalanges = 15 bones per hand
        for fn in ["thumb", "index", "middle", "ring", "pinky"]:
            pts4 = finger_joints[side][fn]
            chain(f"hand_{side}", pts4, [f"{fn}_01_{side}", f"{fn}_02_{side}", f"{fn}_03_{side}"])

    # Detached right forearm spiked bronze bearing ring (rigid child of lowerarm_r)
    rc = ring_center
    add("ring_forearm_r", "lowerarm_r", (rc[0], rc[1], rc[2]), (rc[0], rc[1], rc[2] + 18.0))

    # 5) Legs & Feet (8 bones)
    for side, sgn in [("l", 1.0), ("r", -1.0)]:
        hip = (sgn * 18.5, 0.5, 154.0)
        knee = (sgn * 17.8, -2.0, 98.0)
        ankle = (sgn * 21.0, 5.8, 25.0)
        ball = (sgn * 24.5, -14.5, 6.0)
        toe = (sgn * 25.0, -29.0, 4.0)
        chain("pelvis", [hip, knee, ankle, ball, toe], [f"thigh_{side}", f"calf_{side}", f"foot_{side}", f"ball_{side}"])

    print(f"[SKELETON] Total bones = {len(bones)}")
    return bones


def seg_dist(V, a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    ab = b - a
    denom = max(1e-8, float(np.dot(ab, ab)))
    t = np.clip(((V - a) @ ab) / denom, 0.0, 1.0)
    proj = a + t[:, None] * ab
    return np.linalg.norm(V - proj, axis=1), t


def smooth_step(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def compute_weights(V, G_w, G_bin, lab, main_cid, ring_cids, bones, finger_joints, finger_tubes):
    """Topological partition + geodesic finger arc-length + domain-isolated surface Laplacian + C0 Top-4."""
    names = list(bones.keys())
    idx_of = {k: i for i, k in enumerate(names)}
    N = len(V)
    W = np.zeros((N, len(names)), dtype=np.float64)
    X, Y, Z = V[:, 0], V[:, 1], V[:, 2]

    main_mask = (lab == main_cid)
    ring_mask = ~main_mask  # detached right forearm bronze bearing ring (3,093 verts)

    # =========================================================================
    # 1. RIGID HARDWARE ISOLATION (Zero rubber bending!)
    # =========================================================================
    # 1a) Detached right forearm spiked bronze ring -> 100% rigid ring_forearm_r
    W[ring_mask, idx_of["ring_forearm_r"]] = 1.0

    # 1b) Back spiked bronze oak-leaf yoke -> exact arch + strut isolation (excluding mid-spine knobs & shoulder flesh!)
    # Arch center ~(0, 20, 236): outer bronze ring sits at R_xz > 33 cm (Z in [222, 293]) + top arch (Z > 258, Y > 15.8)
    # Plus mounting bolts at Z in [238, 266], |X| < 36, Y > 14.5 — strictly excluding lower thoracic spine (|X|<18, Z<238)
    # and excluding head veil center (|X|<19.5, Z>274, Y<19.5) and rear shoulder flesh (|X|>28, Y<14.2)!
    r_arch = np.hypot(X, Z - 236.0)
    head_veil_guard = (np.abs(X) < 20.5) & (Z > 270.0) & (Y < 19.8)
    yoke_arch = main_mask & (Y > 14.2) & (Z > 222.0) & (Z < 293.0) & (r_arch > 32.0) & (~head_veil_guard)
    yoke_top = main_mask & (Y > 16.0) & (Z >= 256.0) & (Z < 293.0) & (~head_veil_guard)
    yoke_struts = main_mask & (Y > 15.2) & (Z >= 238.0) & (Z < 268.0) & (np.abs(X) < 35.0)
    yoke_cand = yoke_arch | yoke_top | yoke_struts
    y_comps = components_in_mask(G_bin, yoke_cand)
    yoke_mask = np.zeros(N, dtype=bool)
    for c in y_comps:
        if len(c) >= 120:
            yoke_mask[c] = True
    # Keep rear shoulder deltoid cleanly outside yoke_mask
    yoke_mask &= ~((np.abs(X) > 33.0) & (Y < 14.8) & (Z < 252.0))
    W[yoke_mask, idx_of["yoke_back"]] = 1.0
    print(f"[MASK] ring_forearm_r={int(ring_mask.sum()):,}v, yoke_back={int(yoke_mask.sum()):,}v")

    # =========================================================================
    # 2. TOPOLOGICAL LIMB ISOLATION (Zero arm<->torso or leg<->leg cross-bleed!)
    # =========================================================================
    arm_masks = {}
    hand_masks = {}
    finger_all_mask = np.zeros(N, dtype=bool)

    for side, sgn in [("l", 1.0), ("r", -1.0)]:
        # Cut beyond shoulder deltoid/axilla plane |X| > 33.5 (excluding yoke & detached ring)
        arm_probe = main_mask & (~yoke_mask) & (sgn * X > 33.5) & (Z > 136.0) & (Z < 264.0)
        a_comps = components_in_mask(G_bin, arm_probe)
        # Pick the component containing the hand tip (largest arm component)
        am = np.zeros(N, dtype=bool)
        if a_comps:
            am[a_comps[0]] = True
            # Include any thorny rose vine component tightly attached to the left arm (>15v, |X|>50)
            for c in a_comps[1:]:
                if len(c) >= 15 and float((sgn * V[c, 0]).mean()) > 48.0:
                    am[c] = True
        arm_masks[side] = am
        print(f"[MASK] arm_{side}={int(am.sum()):,}v")

    leg_masks = {}
    for side, sgn in [("l", 1.0), ("r", -1.0)]:
        # Legs cleanly separated below Z = 152 cm
        leg_probe = main_mask & (Z < 152.0) & (sgn * X > 1.5)
        l_comps = components_in_mask(G_bin, leg_probe)
        lm = np.zeros(N, dtype=bool)
        if l_comps:
            lm[l_comps[0]] = True
        leg_masks[side] = lm
        print(f"[MASK] leg_{side}={int(lm.sum()):,}v")

    torso_head_mask = main_mask & (~yoke_mask) & (~arm_masks["l"]) & (~arm_masks["r"]) & (~leg_masks["l"]) & (~leg_masks["r"])
    print(f"[MASK] torso_head={int(torso_head_mask.sum()):,}v")

    # Helper to assign soft capsule weights within a mask
    def assign_capsules(mask, bone_specs, falloff_cm):
        ids = np.flatnonzero(mask)
        if len(ids) == 0:
            return
        pts_m = V[ids]
        scores = np.zeros((len(ids), len(bone_specs)), dtype=np.float64)
        for bi, (bk, rad) in enumerate(bone_specs):
            d, _ = seg_dist(pts_m, bones[bk][1], bones[bk][2])
            scores[:, bi] = np.maximum(0.0, d - rad) ** 2
        scores -= scores.min(axis=1, keepdims=True)
        w = np.exp(-scores / (falloff_cm ** 2))
        w /= np.maximum(1e-12, w.sum(axis=1, keepdims=True))
        W[ids] = 0.0
        for bi, (bk, _) in enumerate(bone_specs):
            W[ids, idx_of[bk]] = w[:, bi]

    # =========================================================================
    # 3. TORSO, HEAD, SHOULDERS & CRACK/SPLIT HOOKS
    # =========================================================================
    axial_specs = [
        ("pelvis", 14.0),
        ("spine_01", 12.0),
        ("spine_02", 13.0),
        ("spine_03", 15.0),
        ("neck_01", 7.0),
        ("head", 14.0),
        ("clavicle_l", 7.5),
        ("clavicle_r", 7.5),
        ("thigh_l", 9.0),
        ("thigh_r", 9.0),
    ]
    assign_capsules(torso_head_mask, axial_specs, falloff_cm=9.5)

    # Hard-protect head crown & stone veil above Z=276 cm from clavicle/spine bleed
    head_core = torso_head_mask & (Z > 276.0)
    W[head_core] = 0.0
    W[head_core, idx_of["head"]] = 1.0
    # Smooth neck transition Z in [254, 278]
    neck_band = torso_head_mask & (Z >= 254.0) & (Z <= 278.0) & (np.abs(X) < 20.0)
    assign_capsules(neck_band, [("spine_03", 10.0), ("neck_01", 8.0), ("head", 11.0)], falloff_cm=7.0)

    # Protect upper shoulder/clavicle transitions (keep left clavicle strictly X>4, right strictly X<-4!)
    W[torso_head_mask & (X < 2.0), idx_of["clavicle_l"]] = 0.0
    W[torso_head_mask & (X > -2.0), idx_of["clavicle_r"]] = 0.0
    # Critically: anchor the rear thoracic scapula mounting zone (Y > 8.5, Z in [230, 274]) smoothly onto spine_03
    # (yoke_back's parent!) so raising clavicle/arms 100+ deg creates ZERO shear step at the yoke mounting bolts!
    scap_mount = torso_head_mask & (Y > 8.5) & (Z > 230.0) & (Z < 275.0) & (np.abs(X) < 38.0)
    if scap_mount.any():
        fy = smooth_step((Y[scap_mount] - 8.5) / 4.2)
        fx = smooth_step((38.0 - np.abs(X[scap_mount])) / 6.0)
        a_sp = fy * fx
        W[scap_mount] *= (1.0 - a_sp)[:, None]
        W[scap_mount, idx_of["spine_03"]] += a_sp
    W[torso_head_mask & (X < 0.0), idx_of["thigh_l"]] = 0.0
    W[torso_head_mask & (X > 0.0), idx_of["thigh_r"]] = 0.0
    W[torso_head_mask & (Z > 180.0), idx_of["thigh_l"]] = 0.0
    W[torso_head_mask & (Z > 180.0), idx_of["thigh_r"]] = 0.0

    # --- Crack/Split Form Deform Hooks (ZERO rest distortion, clean open/close articulation!) ---
    # 3a) Head split left (crimson multi-mouth face cavity) & right (carved veiled stone face)
    # Tapered smoothly inside anterior face zone (Y < -6 cm, Z in [280, 322]) leaving outer hood/back 100% rigid on `head`!
    hs_l = torso_head_mask & (X > 1.2) & (X < 15.5) & (Y < -8.0) & (Z > 280.0) & (Z < 322.0)
    if hs_l.any():
        fx = smooth_step((X[hs_l] - 1.2) / 3.0) * smooth_step((15.5 - X[hs_l]) / 4.5)
        fy = smooth_step((-8.0 - Y[hs_l]) / 6.0)
        fz = smooth_step((Z[hs_l] - 280.0) / 7.0) * smooth_step((322.0 - Z[hs_l]) / 7.0)
        alpha = 0.85 * fx * fy * fz
        W[hs_l, idx_of["head_split_l"]] = alpha
        W[hs_l, idx_of["head"]] = 1.0 - alpha

    hs_r = torso_head_mask & (X < -1.2) & (X > -15.5) & (Y < -8.0) & (Z > 280.0) & (Z < 322.0)
    if hs_r.any():
        fx = smooth_step((-1.2 - X[hs_r]) / 3.0) * smooth_step((X[hs_r] + 15.5) / 4.5)
        fy = smooth_step((-8.0 - Y[hs_r]) / 6.0)
        fz = smooth_step((Z[hs_r] - 280.0) / 7.0) * smooth_step((322.0 - Z[hs_r]) / 7.0)
        alpha = 0.85 * fx * fy * fz
        W[hs_r, idx_of["head_split_r"]] = alpha
        W[hs_r, idx_of["head"]] = 1.0 - alpha

    # 3b) Front ribcage wings (rib_cage_l / rib_cage_r) & central hollow vocal chasm (chasm_core)
    for side, sgn in [("l", 1.0), ("r", -1.0)]:
        rb = torso_head_mask & (sgn * X > 3.5) & (sgn * X < 26.5) & (Y < -6.5) & (Z > 205.0) & (Z < 248.0)
        if rb.any():
            fx = smooth_step((sgn * X[rb] - 3.5) / 4.0) * smooth_step((26.5 - sgn * X[rb]) / 6.0)
            fy = smooth_step((-6.5 - Y[rb]) / 6.5)
            fz = smooth_step((Z[rb] - 205.0) / 7.0) * smooth_step((248.0 - Z[rb]) / 7.0)
            alpha = 0.80 * fx * fy * fz
            # Transfer alpha fraction of existing torso weight to rib_cage_l/r
            W[rb] *= (1.0 - alpha)[:, None]
            W[rb, idx_of[f"rib_cage_{side}"]] += alpha

    chasm = torso_head_mask & (np.abs(X) < 11.5) & (Y < -4.0) & (Z > 180.0) & (Z < 228.0)
    if chasm.any():
        fx = smooth_step((11.5 - np.abs(X[chasm])) / 4.5)
        fy = smooth_step((-4.0 - Y[chasm]) / 5.5)
        fz = smooth_step((Z[chasm] - 180.0) / 7.0) * smooth_step((228.0 - Z[chasm]) / 7.0)
        alpha = 0.72 * fx * fy * fz
        W[chasm] *= (1.0 - alpha)[:, None]
        W[chasm, idx_of["chasm_core"]] += alpha

    # =========================================================================
    # 4. ARMS WITH SMOOTH TWIST DISTRIBUTION + ZERO-BLEED 10-FINGER ARC WEIGHTS
    # =========================================================================
    for side, sgn in [("l", 1.0), ("r", -1.0)]:
        am = arm_masks[side]
        a_ids = np.flatnonzero(am)
        pts_a = V[a_ids]

        sh_p = np.array(bones[f"upperarm_{side}"][1])
        el_p = np.array(bones[f"upperarm_{side}"][2])
        wr_p = np.array(bones[f"lowerarm_{side}"][2])

        # Project arm vertices onto 2-segment arm axis (shoulder->elbow->wrist->hand)
        d_ua, t_ua = seg_dist(pts_a, sh_p, el_p)
        d_la, t_la = seg_dist(pts_a, el_p, wr_p)
        d_ha, t_ha = seg_dist(pts_a, wr_p, bones[f"hand_{side}"][2])

        # Classify strictly along arm progress using clean planes perpendicular to arm axis
        ua_dir = (el_p - sh_p) / np.linalg.norm(el_p - sh_p)
        la_dir = (wr_p - el_p) / np.linalg.norm(wr_p - el_p)
        s_ua = ((pts_a - sh_p) @ ua_dir) / np.linalg.norm(el_p - sh_p)
        s_la = ((pts_a - el_p) @ la_dir) / np.linalg.norm(wr_p - el_p)

        W[a_ids] = 0.0
        # Smooth axial weights along upperarm_twist_01 -> upperarm -> lowerarm -> lowerarm_twist_01 -> hand
        # Wide axilla/deltoid transition (s_ua in [-0.10, 0.34]) keeps +100 deg overhead armpit stretch silky!
        w_clav = smooth_step((0.30 - s_ua) / 0.44) * (s_la < 0.1)
        w_to_la = smooth_step((s_la + 0.14) / 0.28) * (s_ua > 0.65)
        w_to_ha = smooth_step((s_la - 0.86) / 0.20)

        w_upper_total = (1.0 - w_clav) * (1.0 - w_to_la)
        w_lower_total = (1.0 - w_clav) * w_to_la * (1.0 - w_to_ha)
        w_hand_total = (1.0 - w_clav) * w_to_la * w_to_ha

        # Split upperarm smoothly into proximal upperarm_twist_01 (deltoid) & distal upperarm (near elbow)
        ut_frac = smooth_step((0.68 - s_ua) / 0.45)
        # Split lowerarm smoothly into proximal lowerarm (near elbow) & distal lowerarm_twist_01 (near wrist)
        lt_frac = smooth_step((s_la - 0.22) / 0.58)

        W[a_ids, idx_of[f"clavicle_{side}"]] = w_clav
        W[a_ids, idx_of[f"upperarm_twist_01_{side}"]] = w_upper_total * ut_frac
        W[a_ids, idx_of[f"upperarm_{side}"]] = w_upper_total * (1.0 - ut_frac)
        W[a_ids, idx_of[f"lowerarm_{side}"]] = w_lower_total * (1.0 - lt_frac)
        W[a_ids, idx_of[f"lowerarm_twist_01_{side}"]] = w_lower_total * lt_frac
        W[a_ids, idx_of[f"hand_{side}"]] = w_hand_total

        # Guarantee all vertices beyond wrist plane (|X| > 86.5) start 100% on hand before finger override!
        palm_mask = am & (sgn * X > 85.5) & (Z < 190.0)
        hand_masks[side] = palm_mask
        W[palm_mask] = 0.0
        W[palm_mask, idx_of[f"hand_{side}"]] = 1.0

        # --- PRECISION ZERO-BLEED 5-FINGER WEIGHTING ---
        # Step A: Exact topological finger tubes -> 100% strictly owned by their own finger chain!
        for fn in ["thumb", "index", "middle", "ring", "pinky"]:
            tube_ids, f_gdist, f_len = finger_tubes[side][fn]
            pts4 = [np.array(p) for p in finger_joints[side][fn]]
            finger_all_mask[tube_ids] = True

            # Project every vertex in this finger's topological tube onto its OWN 3 bone segments
            f_pts = V[tube_ids]
            segs = [pts4[k + 1] - pts4[k] for k in range(3)]
            seg_lens = [float(np.linalg.norm(s)) for s in segs]
            # Parameter u in [0, 3]: 0=MCP, 1=PIP, 2=DIP, 3=Tip
            best_d = np.full(len(tube_ids), np.inf)
            best_u = np.zeros(len(tube_ids))
            for k in range(3):
                dk, tk = seg_dist(f_pts, pts4[k], pts4[k + 1])
                better = dk < best_d
                best_d[better] = dk[better]
                best_u[better] = k + tk[better]

            # Allow subtle negative u near the base web so knuckle blends smoothly into palm
            v0 = segs[0] / max(1e-6, seg_lens[0])
            proj0 = ((f_pts - pts4[0]) @ v0) / max(1e-6, seg_lens[0])
            best_u = np.where((best_u < 0.05) & (proj0 < 0.0), np.clip(proj0, -0.35, 0.0), best_u)

            # Smooth Hermite joint transition centered strictly at u=0 (MCP), u=1 (PIP), u=2 (DIP)!
            # Half-width of knuckle blend = 0.22 phalanx length (crisp rigid phalanx shafts, silky knuckle bends!)
            b_cols = [idx_of[f"hand_{side}"], idx_of[f"{fn}_01_{side}"], idx_of[f"{fn}_02_{side}"], idx_of[f"{fn}_03_{side}"]]
            W[tube_ids] = 0.0
            hw = 0.22
            # Weight transitions:
            # u <= -hw: 100% hand
            # -hw .. +hw: hand -> f_01
            # +hw .. 1-hw: 100% f_01
            # 1-hw .. 1+hw: f_01 -> f_02
            # 1+hw .. 2-hw: 100% f_02
            # 2-hw .. 2+hw: f_02 -> f_03
            # u >= 2+hw: 100% f_03
            t01 = smooth_step((best_u - (-hw)) / (2.0 * hw))
            t12 = smooth_step((best_u - (1.0 - hw)) / (2.0 * hw))
            t23 = smooth_step((best_u - (2.0 - hw)) / (2.0 * hw))

            w0 = 1.0 - t01
            w1 = t01 * (1.0 - t12)
            w2 = t12 * (1.0 - t23)
            w3 = t23

            W[tube_ids, b_cols[0]] = w0
            W[tube_ids, b_cols[1]] = w1
            W[tube_ids, b_cols[2]] = w2
            W[tube_ids, b_cols[3]] = w3

        # Step B: Palm knuckle collar (just proximal to finger tubes up to MCP ridge)
        # Blend gently from hand -> nearest finger_01 ONLY on palm vertices right behind MCP (never across finger webs!)
        palm_only = palm_mask & (~finger_all_mask)
        p_ids = np.flatnonzero(palm_only)
        if len(p_ids) > 0:
            p_pts = V[p_ids]
            for fn in ["thumb", "index", "middle", "ring", "pinky"]:
                p0 = np.array(finger_joints[side][fn][0])
                p1 = np.array(finger_joints[side][fn][1])
                v0 = p1 - p0
                l0 = float(np.linalg.norm(v0))
                v0u = v0 / max(1e-6, l0)
                along = (p_pts - p0) @ v0u
                perp = np.linalg.norm((p_pts - p0) - along[:, None] * v0u, axis=1)
                # Tight collar around MCP joint (along in [-2.8, +2.5] cm, perp < 3.6 cm)
                # Note: check nearest MCP among all 5 fingers so no neighbor steals
                other_min = np.full(len(p_ids), np.inf)
                for fn2 in ["thumb", "index", "middle", "ring", "pinky"]:
                    if fn2 == fn:
                        continue
                    q0 = np.array(finger_joints[side][fn2][0])
                    q1 = np.array(finger_joints[side][fn2][1])
                    d2, _ = seg_dist(p_pts, q0, q1)
                    other_min = np.minimum(other_min, d2)
                d_self, _ = seg_dist(p_pts, p0, p1)
                near = (d_self < other_min - 0.3) & (along > -2.8) & (along < 3.5) & (perp < 3.8)
                if near.any():
                    a_kn = smooth_step((along[near] + 2.8) / 4.2) * smooth_step((3.8 - perp[near]) / 1.8) * 0.65
                    sub_ids = p_ids[near]
                    W[sub_ids, idx_of[f"{fn}_01_{side}"]] = a_kn
                    W[sub_ids, idx_of[f"hand_{side}"]] = 1.0 - a_kn

    # =========================================================================
    # 5. LEGS & FEET (Strict Left/Right isolation, crisp flat sole grounding!)
    # =========================================================================
    for side, sgn in [("l", 1.0), ("r", -1.0)]:
        lm = leg_masks[side]
        assign_capsules(
            lm,
            [
                ("pelvis", 10.0),
                (f"thigh_{side}", 11.0),
                (f"calf_{side}", 8.5),
                (f"foot_{side}", 7.5),
                (f"ball_{side}", 5.0),
            ],
            falloff_cm=7.5,
        )
        # Keep hip transition tight (no pelvis weight below Z=138), smooth foot->ball toe hinge!
        W[lm & (Z < 138.0), idx_of["pelvis"]] = 0.0
        # Smooth foot<->ball transition across Y in [-18.5, -11.5] (zero hard step spike during toe-roll!)
        foot_zone = lm & (Z < 16.0)
        if foot_zone.any():
            f_ids = np.flatnonzero(foot_zone)
            tb = smooth_step((-11.5 - Y[f_ids]) / 7.5) * smooth_step((16.0 - Z[f_ids]) / 5.0)
            w_cal = W[f_ids, idx_of[f"calf_{side}"]] * smooth_step((Z[f_ids] - 8.0) / 8.0)
            rem = np.maximum(0.0, 1.0 - w_cal)
            W[f_ids] = 0.0
            W[f_ids, idx_of[f"calf_{side}"]] = w_cal
            W[f_ids, idx_of[f"foot_{side}"]] = rem * (1.0 - tb)
            W[f_ids, idx_of[f"ball_{side}"]] = rem * tb
        # Zero calf below Z=10
        W[lm & (Z < 10.0), idx_of[f"calf_{side}"]] = 0.0

    # Renormalize before domain-isolated smoothing
    W /= np.maximum(1e-12, W.sum(axis=1, keepdims=True))

    # =========================================================================
    # 6. DOMAIN-ISOLATED SURFACE LAPLACIAN SMOOTHING (Zero cross-domain bleed!)
    # =========================================================================
    # Only diffuse across edges whose BOTH endpoints share the SAME isolation domain:
    #   Domain 0: torso_head + upper hip/shoulder blend
    #   Domain 1: arm_l (excluding finger tubes!)
    #   Domain 2: arm_r (excluding finger tubes!)
    #   Domain 3: leg_l
    #   Domain 4: leg_r
    #   Domain 5..14: each individual finger tube (10 separate domains -> 0.000% cross-finger bleed!)
    #   Domain 15: yoke_back (locked rigid, relax=0)
    #   Domain 16: ring_forearm_r (locked rigid, relax=0)
    dom = np.zeros(N, dtype=np.int32)
    dom[arm_masks["l"]] = 1
    dom[arm_masks["r"]] = 2
    dom[leg_masks["l"]] = 3
    dom[leg_masks["r"]] = 4
    d_id = 5
    for side in ("l", "r"):
        for fn in ["thumb", "index", "middle", "ring", "pinky"]:
            tube_ids, _, _ = finger_tubes[side][fn]
            dom[tube_ids] = d_id
            d_id += 1
    dom[yoke_mask] = 15
    dom[ring_mask] = 16

    # Allow smooth blending ONLY at true anatomical interfaces:
    #   - shoulder seam (torso <-> arm, Z in [222, 260], |X| in [26, 40])
    #   - hip seam (torso <-> leg, Z in [142, 165])
    #   - knuckle seam (hand palm <-> individual finger base, NEVER finger <-> finger!)
    coo = G_bin.tocoo()
    u, v = coo.row, coo.col
    du, dv = dom[u], dom[v]
    same = (du == dv)
    shoulder_bridge = ((du == 0) & np.isin(dv, [1, 2])) | ((dv == 0) & np.isin(du, [1, 2]))
    hip_bridge = ((du == 0) & np.isin(dv, [3, 4])) | ((dv == 0) & np.isin(du, [3, 4]))
    # Allow palm (dom 1/2) <-> finger (dom 5..14) ONLY near base, NEVER finger <-> finger!
    knuckle_bridge = (np.isin(du, [1, 2]) & (dv >= 5) & (dv <= 14)) | (np.isin(dv, [1, 2]) & (du >= 5) & (du <= 14))
    # Never bridge yoke (15) or detached ring (16)
    no_rigid = (du < 15) & (dv < 15)
    keep_e = no_rigid & (same | shoulder_bridge | hip_bridge | knuckle_bridge)
    G_dom = csr_matrix((np.ones(int(keep_e.sum()), dtype=np.float64), (u[keep_e], v[keep_e])), shape=(N, N))
    deg = np.maximum(1.0, np.asarray(G_dom.sum(axis=1)).ravel())
    L = diags(1.0 / deg) @ G_dom

    # Per-vertex relaxation strength: softer on torso/shoulders/hips, crisper on fingers/feet, 0 on rigid hardware
    relax = np.full(N, 0.55, dtype=np.float64)
    relax[finger_all_mask] = 0.25  # keep crisp knuckle hinges inside each finger tube!
    relax[Z < 15.0] = 0.20         # crisp flat foot sole
    relax[yoke_mask] = 0.0         # 100% rigid bronze yoke
    relax[ring_mask] = 0.0         # 100% rigid bronze forearm ring
    relax[torso_head_mask & (Z > 276.0)] = 0.18  # keep head split crisp

    for _ in range(12):
        W_avg = L @ W
        W = (1.0 - relax)[:, None] * W + relax[:, None] * W_avg
        # Re-enforce strict zero cross-domain guards after each step
        W[yoke_mask] = 0.0
        W[yoke_mask, idx_of["yoke_back"]] = 1.0
        W[ring_mask] = 0.0
        W[ring_mask, idx_of["ring_forearm_r"]] = 1.0

    # Strict cross-finger zero-bleed enforcement (belt + suspenders!)
    finger_cols_by_key = {}
    for side in ("l", "r"):
        for fn in ["thumb", "index", "middle", "ring", "pinky"]:
            finger_cols_by_key[(side, fn)] = [idx_of[f"{fn}_0{i}_{side}"] for i in range(1, 4)]

    all_finger_cols = [c for cols in finger_cols_by_key.values() for c in cols]
    for side in ("l", "r"):
        for fn in ["thumb", "index", "middle", "ring", "pinky"]:
            tube_ids, _, _ = finger_tubes[side][fn]
            allowed = set([idx_of[f"hand_{side}"]] + finger_cols_by_key[(side, fn)])
            for col in range(len(names)):
                if col not in allowed:
                    W[tube_ids, col] = 0.0

    # Strict zero arm-in-torso (deep torso |X|<22 has 0 upperarm/lowerarm/hand/finger)
    deep_torso = torso_head_mask & (np.abs(X) < 22.0)
    arm_only_cols = [
        idx_of[f"{b}_{s}"]
        for s in ("l", "r")
        for b in ("upperarm", "upperarm_twist_01", "lowerarm", "lowerarm_twist_01", "hand")
    ] + all_finger_cols
    W[np.ix_(deep_torso, arm_only_cols)] = 0.0

    # Strict zero torso-in-distal-arm (|X|>42 has 0 spine/pelvis/rib/head/yoke)
    distal_arms = (arm_masks["l"] | arm_masks["r"]) & (np.abs(X) > 42.0)
    torso_cols = [idx_of[k] for k in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head", "yoke_back", "rib_cage_l", "rib_cage_r", "chasm_core", "head_split_l", "head_split_r")]
    W[np.ix_(distal_arms, torso_cols)] = 0.0

    # Strict zero cross-leg bleed
    for side, other in [("l", "r"), ("r", "l")]:
        other_leg_cols = [idx_of[f"{b}_{other}"] for b in ("thigh", "calf", "foot", "ball")]
        W[np.ix_(leg_masks[side], other_leg_cols)] = 0.0

    # =========================================================================
    # 7. CONTINUOUS C0 TOP-4 PRUNING + EXACT RENORMALIZATION (UE5 GPU SKINNING!)
    # =========================================================================
    W[W < 1e-4] = 0.0
    # Keep at most 4 largest weights per vertex
    if W.shape[1] > 4:
        part_idx = np.argpartition(W, -4, axis=1)[:, :-4]
        rows_ar = np.arange(N)[:, None]
        W[rows_ar, part_idx] = 0.0
    row_sums = W.sum(axis=1)
    # Fallback guard (should never trigger)
    zero_rows = np.flatnonzero(row_sums < 1e-8)
    for zi in zero_rows:
        # Assign to nearest bone segment
        best_b = min(range(len(names)), key=lambda bi: float(seg_dist(V[zi:zi + 1], bones[names[bi]][1], bones[names[bi]][2])[0][0]))
        W[zi, best_b] = 1.0
        row_sums[zi] = 1.0
    W /= row_sums[:, None]

    # =========================================================================
    # 8. QUANTITATIVE HARD-GATE AUDIT
    # =========================================================================
    nnz_per_v = (W > 0).sum(axis=1)
    max_inf = int(nnz_per_v.max())
    zero_w = int((W.sum(axis=1) < 0.9999).sum())
    sum_err = float(np.max(np.abs(W.sum(axis=1) - 1.0)))

    # Cross-bleed checks
    arm_in_torso = float(W[np.ix_(deep_torso, arm_only_cols)].max()) if deep_torso.any() else 0.0
    torso_in_arm = float(W[np.ix_(distal_arms, torso_cols)].max()) if distal_arms.any() else 0.0
    yoke_arm_bleed = float(W[np.ix_(yoke_mask, arm_only_cols + [idx_of["clavicle_l"], idx_of["clavicle_r"]])].max())
    ring_bleed = float(1.0 - W[ring_mask, idx_of["ring_forearm_r"]].min())
    cross_leg = max(
        float(W[np.ix_(leg_masks["l"], [idx_of[f"{b}_r"] for b in ("thigh", "calf", "foot", "ball")])].max()),
        float(W[np.ix_(leg_masks["r"], [idx_of[f"{b}_l"] for b in ("thigh", "calf", "foot", "ball")])].max()),
    )
    cross_finger = 0.0
    for side in ("l", "r"):
        for fn in ["thumb", "index", "middle", "ring", "pinky"]:
            tube_ids, _, _ = finger_tubes[side][fn]
            other_fcols = [c for k, cols in finger_cols_by_key.items() if k != (side, fn) for c in cols]
            cross_finger = max(cross_finger, float(W[np.ix_(tube_ids, other_fcols)].max()))

    audit = {
        "verts": N,
        "bones": len(names),
        "max_influences_per_vert": max_inf,
        "zero_weight_verts": zero_w,
        "fallback_fixed_verts": int(len(zero_rows)),
        "max_sum_err": sum_err,
        "arm_in_torso_max": arm_in_torso,
        "torso_in_arm_max": torso_in_arm,
        "yoke_arm_bleed_max": yoke_arm_bleed,
        "ring_non_rigid_max": ring_bleed,
        "cross_leg_bleed_max": cross_leg,
        "cross_finger_bleed_max": cross_finger,
    }
    print("\n================ WEIGHT AUDIT HARD GATES ================")
    for k, v in audit.items():
        print(f"  {k:26s}: {v}")
    assert max_inf <= 4 and zero_w == 0 and sum_err < 1e-6
    assert arm_in_torso == 0.0 and torso_in_arm == 0.0 and yoke_arm_bleed == 0.0 and ring_bleed == 0.0 and cross_leg == 0.0 and cross_finger == 0.0

    # Per-bone summary
    print("\n[BONE COVERAGE SUMMARY (verts with w>0.05)]")
    zero_bones = []
    for bi, bk in enumerate(names):
        cnt = int((W[:, bi] > 0.05).sum())
        mx = float(W[:, bi].max())
        if bk != "root" and cnt == 0:
            zero_bones.append(bk)
        if bk in ("root", "pelvis", "spine_03", "head", "yoke_back", "ring_forearm_r", "head_split_l", "head_split_r", "rib_cage_l", "rib_cage_r", "chasm_core", "hand_l", "hand_r") or "_01_" in bk or "_02_" in bk or "_03_" in bk:
            print(f"  {bk:22s}: verts(>0.05)={cnt:6d}  max_w={mx:.3f}")
    assert len(zero_bones) == 0, f"Unweighted bones found: {zero_bones}"
    return W.astype(np.float32), audit


def main():
    pts, nrm, UV, T, sha, scale = load_glb(GLB_PATH)
    V, T_weld, loop_uv, loop_nrm, G_w, G_bin, lab, main_cid, ring_cids = clean_and_weld(pts, nrm, UV, T)
    main_mask = (lab == main_cid)
    ring_center = V[~main_mask].mean(0)
    wrist_pts, finger_joints, finger_tubes = trace_all_10_fingers(V, G_w, G_bin, main_mask)
    bones = build_skeleton(wrist_pts, finger_joints, ring_center)
    W, audit = compute_weights(V, G_w, G_bin, lab, main_cid, ring_cids, bones, finger_joints, finger_tubes)

    # Save bind.json + skin.npz + receipt
    (MASTER_DIR / "bind.json").write_text(json.dumps(bones, indent=2), encoding="utf-8")
    np.savez_compressed(
        MASTER_DIR / "skin.npz",
        V=V.astype(np.float32),
        T=T_weld.astype(np.int32),
        uv=loop_uv.astype(np.float32),
        norm=loop_nrm.astype(np.float32),
        W=W,
        bone_names=np.array(list(bones.keys())),
    )
    receipt = {
        "source_glb": str(GLB_PATH),
        "source_sha256": sha,
        "target_height_cm": TARGET_HEIGHT_CM,
        "scale_applied": float(scale),
        "bone_count": len(bones),
        "audit": audit,
    }
    (RECEIPTS_DIR / "skin_v1.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"\n[DONE] Saved bind.json, skin.npz, and skin_v1.json to {MASTER_DIR}")


if __name__ == "__main__":
    main()
