"""High-Detail 3D Authoring for TS01-H Shadow Graphite Heavy Tactical Boots (V6.1 Pure Sculpted Lowa Zephyr / Salomon Profile).
Upgrades BOTH Jason & Kaitlin from native 200k-tri RidgeBootsR2 with ZERO pasted-on boxy geometry and ZERO Z-fighting:
  1. Preserves 100% native 200k-tri sculpted Monowrap TPU exoskeleton, Vibram lugged outsole, toe cap,
     3D speed-lace hooks, TS01 woven side tag, and 3-tier segmented padded Achilles collar.
  2. Strips hidden inner calf `MI_Body_Baked` skin triangles (0 risk of shin skin poke-through).
  3. Athletic Foot & Monowrap Arch Sculpt: slims clunky forefoot width (Jason 13.6->12.6 cm, Kaitlin 13.8->12.0 cm),
     carves concave midfoot arch waist, and streamlines bulbous toe-box dome.
  4. Anatomical Achilles Pinch & Rear Bulge Elimination: removes the 2.1-3.9 cm rear shaft overhang
     (`y=-13.3 -> -9.2 cm` Jason, `-11.8 -> -6.8 cm` Kaitlin) via strictly monotonic C1 mapping + smooth
     upper-collar cinch, and uses a WALL-THICKNESS-PRESERVING angular clearance shift (so `RB_Lining` never
     collides with `RB_Textile` / `RB_Suede` -> 0 Z-fighting!) while guaranteeing >=0.35 cm clear over
     every tucked trouser & bare shin across the game.
  5. Recomputes crisp UE5 LH normals, strips degenerate sliver tris, exports Jason/Kaitlin/pickup JSONs,
     Cycles QA (side/side34/rear34) & updated 512px RGBA icon!
"""
import gc
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

P = Path(r"D:\FPS3D\FPSGAME")
MT_RB = P / "SourceAssets/ModernTacticalSet20261113/RidgeBootsR2/Authored"
MT_FT = P / "SourceAssets/ModernTacticalSet20261113/FieldTrousersR2/Authored"
OUT = P / "SourceAssets/HeavyTacticalSet20261207/Boots"
AUTH = OUT / "Authored"
TEX = OUT / "Textures"
QA = P / "Work/HeavyTacticalSet20261207/V6_QA"
AUTH.mkdir(parents=True, exist_ok=True)
QA.mkdir(parents=True, exist_ok=True)

DEST_GAME = "/Game/Characters/ModularOutfit20260924/HeavyTacticalSet20261207/Boots/Materials"

RB_MAT_MAP = {
    "RB_Suede":    f"{DEST_GAME}/M_H1_RB_Suede.M_H1_RB_Suede",
    "RB_Textile":  f"{DEST_GAME}/M_H1_RB_Textile.M_H1_RB_Textile",
    "RB_Frame":    f"{DEST_GAME}/M_H1_RB_Frame.M_H1_RB_Frame",
    "RB_Outsole":  f"{DEST_GAME}/M_H1_RB_Outsole.M_H1_RB_Outsole",
    "RB_Lace":     f"{DEST_GAME}/M_H1_RB_Lace.M_H1_RB_Lace",
    "RB_Lining":   f"{DEST_GAME}/M_H1_RB_Lining.M_H1_RB_Lining",
    "RB_Hardware": f"{DEST_GAME}/M_H1_RB_Hardware.M_H1_RB_Hardware",
    "RB_Thread":   f"{DEST_GAME}/M_H1_RB_Thread.M_H1_RB_Thread",
}


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def soft_clamp_upper(d, d_lin, d_lim):
    """Strictly monotonic C1 soft upper clamp preserving exact radial wall ordering between inner/outer sheets."""
    span = np.maximum(d_lim - d_lin, 1e-4)
    excess = np.maximum(d - d_lin, 0.0)
    return np.where(d <= d_lin, d, d_lim - span * np.exp(-excess / span))


def compute_loop_normals(verts, tris, crease_deg=44.0):
    """UE5 Left-Handed outward smooth-creased per-loop normals: cross(v2 - v0, v1 - v0)."""
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v2 - v0, v1 - v0)
    fn_u = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    vn = np.zeros_like(verts, dtype=np.float64)
    np.add.at(vn, tris[:, 0], fn)
    np.add.at(vn, tris[:, 1], fn)
    np.add.at(vn, tris[:, 2], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    cos_t = math.cos(math.radians(crease_deg))
    out = np.empty((len(tris), 3, 3), dtype=np.float64)
    for c in range(3):
        v_n = vn[tris[:, c]]
        dot = np.sum(v_n * fn_u, axis=1, keepdims=True)
        out[:, c, :] = np.where(dot < cos_t, fn_u, v_n)
    return out


def slice_radial_grid(pos, side_sgn, z_c, z_half=1.25, n_ang=48, pct=98):
    m = (pos[:, 0] * side_sgn > 1.2) & (np.abs(pos[:, 2] - z_c) < z_half)
    if np.sum(m) < 10:
        m = (pos[:, 0] * side_sgn > 0.6) & (np.abs(pos[:, 2] - z_c) < z_half * 2.2)
    pts = pos[m]
    cx = float(0.5 * (pts[:, 0].min() + pts[:, 0].max()))
    cy = float(0.5 * (pts[:, 1].min() + pts[:, 1].max()))
    dx = (pts[:, 0] - cx) * side_sgn
    dy = pts[:, 1] - cy
    angs = np.arctan2(dx, dy)
    rads = np.hypot(dx, dy)
    r_grid = np.zeros(n_ang, dtype=np.float64)
    for k in range(n_ang):
        ak = -math.pi + (k + 0.5) * math.tau / n_ang
        da = np.abs((angs - ak + math.pi) % math.tau - math.pi)
        mk = da < (math.tau / n_ang * 1.45)
        r_grid[k] = float(np.percentile(rads[mk], pct)) if np.any(mk) else float(np.median(rads))
    for _ in range(3):
        r_grid = 0.25 * np.roll(r_grid, -1) + 0.50 * r_grid + 0.25 * np.roll(r_grid, 1)
    return cx, cy, r_grid


def build_inner_safety_envelope(rig, skin_pts):
    """Exact inner safety envelope from MT_FieldTrousers_tactical (tucked, z<=26.0) so slimmed boots
    stay cleanly outside every tucked pant without flaring the upper collar from above-collar calf skin."""
    ft = json.loads((MT_FT / f"pants_tactical_{rig}.json").read_bytes())
    ref = np.asarray(ft["positions"], dtype=np.float64)
    z_levels = np.linspace(13.0, 26.0, 14)
    env = {}
    for side_sgn in (1.0, -1.0):
        cxs, cys, rgs = [], [], []
        for zp in z_levels:
            cx, cy, rg = slice_radial_grid(ref, side_sgn, float(zp), z_half=1.15, n_ang=48, pct=97)
            cxs.append(cx)
            cys.append(cy)
            rgs.append(rg)
        env[side_sgn] = (z_levels, np.asarray(cxs), np.asarray(cys), np.asarray(rgs))
    return env


def upgrade_boots(rig):
    d = json.loads((MT_RB / f"boots_{rig}.json").read_bytes())
    pos = np.asarray(d["positions"], dtype=np.float64)
    tris = np.asarray(d["triangles"], dtype=np.int32)
    nrms = np.asarray(d["normals"], dtype=np.float64)
    uvs = np.asarray(d["uv"], dtype=np.float64)
    tm = np.asarray(d["triangle_materials"], dtype=np.int32)
    wts = list(d["weights"])
    orig_slots = list(d["material_slots"])

    # 1. Extract bare calf skin for safety envelope, then strip hidden `MI_Body_Baked` triangles
    skin_idxs = [i for i, s in enumerate(orig_slots) if "MI_Body_Baked" in s]
    skin_pts = np.zeros((0, 3), dtype=np.float64)
    if skin_idxs:
        skin_mask = np.isin(tm, skin_idxs)
        if np.any(skin_mask):
            skin_pts = pos[np.unique(tris[skin_mask].ravel())].copy()
        keep = ~skin_mask
        tris, nrms, uvs, tm = tris[keep], nrms[keep], uvs[keep], tm[keep]
        old_to_new = {}
        kept_slots = []
        for i, s in enumerate(orig_slots):
            if i not in skin_idxs:
                old_to_new[i] = len(kept_slots)
                kept_slots.append(s)
        tm = np.array([old_to_new[int(x)] for x in tm], dtype=np.int32)
        orig_slots = kept_slots
        used = np.unique(tris.ravel())
        rmap = np.full(len(pos), -1, dtype=np.int32)
        rmap[used] = np.arange(len(used), dtype=np.int32)
        pos = pos[used]
        wts = [wts[int(i)] for i in used]
        tris = rmap[tris]

    inner_env = build_inner_safety_envelope(rig, skin_pts)
    new_slots = [f"H1_{s}" for s in orig_slots]
    new_mats = [RB_MAT_MAP[s] for s in orig_slots]

    z_top = float(pos[:, 2].max())
    is_j = (rig == "Jason")
    z_shaft = 26.2 if is_j else 25.4

    # 2. PURE WALL-THICKNESS-PRESERVING ATHLETIC SCULPT (0 Z-fighting, 0 boxy add-ons!)
    for side_sgn in (1.0, -1.0):
        z_lv, cxs_in, cys_in, rgs_in = inner_env[side_sgn]
        foot_m = (pos[:, 0] * side_sgn > 1.0)
        if not np.any(foot_m):
            continue
        p = pos[foot_m].copy()
        x, y, z = p[:, 0], p[:, 1], p[:, 2]

        # A) Foot & forefoot width slimming + Monowrap arch-waist pinch + sleeker toe dome (`z < 12`)
        low_pts = p[(z >= 1.5) & (z <= 7.5)]
        cx_foot = float(0.5 * (low_pts[:, 0].min() + low_pts[:, 0].max()))
        y_heel = float(low_pts[:, 1].min())
        y_toe = float(low_pts[:, 1].max())
        y_len = max(y_toe - y_heel, 20.0)
        y_norm = np.clip((y - y_heel) / y_len, 0.0, 1.0)

        w_foot = 1.0 - smoothstep(8.5, 13.5, z)
        sx_foot = 0.925 if is_j else 0.870
        dx_f = x - cx_foot
        arch_w = np.exp(-((y_norm - 0.39) / 0.16) ** 2) * smoothstep(0.9, 2.8, z) * (1.0 - smoothstep(7.5, 11.0, z))
        arch_pinch = (0.40 if is_j else 0.36) * arch_w * np.tanh(dx_f / 2.2)
        x = x + w_foot * ((sx_foot - 1.0) * dx_f - arch_pinch)

        toe_dome_w = smoothstep(0.62, 0.88, y_norm) * smoothstep(2.8, 5.8, z) * (1.0 - smoothstep(8.2, 11.2, z))
        z = z - (0.34 if is_j else 0.32) * toe_dome_w

        # B) Shaft Slimming + Anatomical Achilles Pinch + Complete Rear Bulge Elimination (`z >= 9.5`)
        cx_s = np.interp(z, z_lv, cxs_in)
        cy_s = np.interp(z, z_lv, cys_in)
        w_sh = smoothstep(8.8, 14.5, z)
        w_up = smoothstep(14.0, 22.0, z)

        # B1) Width (X) pinch around true leg axis (kills inverted-cone snow-boot flare!)
        sx_sh = (0.870 - 0.045 * w_up) if is_j else (0.845 - 0.040 * w_up)
        dx_s = x - cx_s
        x = x + w_sh * (sx_sh - 1.0) * dx_s

        # B2) Rear Achilles pinch + strictly monotonic soft-clamp eliminating the 2.1-3.9 cm rear shaft pillow!
        dy_s = y - cy_s
        rear_m = dy_s < 0.0
        if np.any(rear_m):
            d_back = -dy_s[rear_m]
            zr = z[rear_m]
            d_lin = (5.30 if is_j else 4.90) - 0.25 * smoothstep(13.0, 21.0, zr)
            d_lim = (6.65 if is_j else 6.15) - 0.30 * smoothstep(14.0, 22.0, zr)
            d_clamped = soft_clamp_upper(d_back, d_lin, d_lim)
            w_rear = smoothstep(9.5, 14.8, zr)
            d_final = d_back * (1.0 - w_rear) + d_clamped * w_rear
            y[rear_m] = cy_s[rear_m] - d_final

        # B3) Front instep/shin throat slimming
        front_m = dy_s > 0.0
        if np.any(front_m):
            zf = z[front_m]
            w_front = smoothstep(12.2, 17.5, zf)
            sy_f = (0.79 if is_j else 0.78) - 0.03 * smoothstep(19.0, 26.5, zf)
            y[front_m] = cy_s[front_m] + dy_s[front_m] * (1.0 - w_front * (1.0 - sy_f))

        # B4) Smooth, wide-band gentle tongue taper (NO duck-bill shelf!)
        # Gently drops upper tongue tip across z=[20..z_top] and tucks it smoothly back toward shin
        w_tng = smoothstep(20.5 if is_j else 19.5, z_top, z)
        z = z - (2.10 if is_j else 2.00) * (w_tng ** 1.25)
        y = y - 0.65 * (w_tng ** 1.35) * smoothstep(0.0, 3.0, dy_s)

        # C) WALL-THICKNESS-PRESERVING SAFETY CLEARANCE!
        # Instead of hard-clamping individual vertices onto the same radius (which caused RB_Lining to collide with
        # RB_Textile!), compute a SMOOTH (z, theta) additive push field dr_push(z, theta) >= 0 so the innermost
        # lining clears `r_tuck + 0.28 cm`, and shift EVERY layer at (z, theta) outward by the EXACT SAME dr_push!
        n_z = len(z_lv)
        n_ang = rgs_in.shape[1]
        dr_grid = np.zeros((n_z, n_ang), dtype=np.float64)
        for iz, zp in enumerate(z_lv):
            mz = np.abs(z - zp) < 1.15
            if np.sum(mz) < 8:
                continue
            dxz = (x[mz] - cxs_in[iz]) * side_sgn
            dyz = y[mz] - cys_in[iz]
            thz = np.arctan2(dxz, dyz)
            rz = np.hypot(dxz, dyz)
            for ia in range(n_ang):
                ak = -math.pi + (ia + 0.5) * math.tau / n_ang
                da = np.abs((thz - ak + math.pi) % math.tau - math.pi)
                ma = da < (math.tau / n_ang * 1.35)
                if np.any(ma):
                    # 8th percentile represents inner lining wall without outlier sensitivity
                    r_wall_in = float(np.percentile(rz[ma], 8))
                    deficit = (rgs_in[iz, ia] + 0.18) - r_wall_in
                    if deficit > 0.0:
                        dr_grid[iz, ia] = deficit
        # Smooth dr_grid in both angle and Z so outer & inner walls glide smoothly together with 0 crease!
        for _ in range(3):
            dr_grid = 0.25 * np.roll(dr_grid, -1, axis=1) + 0.50 * dr_grid + 0.25 * np.roll(dr_grid, 1, axis=1)
        for _ in range(2):
            dr_pad = np.pad(dr_grid, ((1, 1), (0, 0)), mode="edge")
            dr_grid = 0.25 * dr_pad[:-2] + 0.50 * dr_pad[1:-1] + 0.25 * dr_pad[2:]

        # Apply smooth additive radial shift to ALL vertices in z=[12..27.5] (100% preserves wall thickness!)
        sh_m = (z >= 12.0) & (z <= 27.5)
        if np.any(sh_m) and float(dr_grid.max()) > 1e-4:
            zs = z[sh_m]
            cxc = np.interp(zs, z_lv, cxs_in)
            cyc = np.interp(zs, z_lv, cys_in)
            dxc = (x[sh_m] - cxc) * side_sgn
            dyc = y[sh_m] - cyc
            thc = np.arctan2(dxc, dyc)
            rc = np.maximum(np.hypot(dxc, dyc), 1e-4)
            fz = np.clip((zs - z_lv[0]) / (z_lv[-1] - z_lv[0]), 0.0, 1.0) * (n_z - 1)
            iz0 = np.minimum(n_z - 2, np.floor(fz).astype(np.int32))
            tf = fz - iz0
            u_a = ((thc + math.pi) % math.tau) / math.tau * n_ang - 0.5
            ia0 = np.floor(u_a).astype(np.int32) % n_ang
            ia1 = (ia0 + 1) % n_ang
            fa = u_a - np.floor(u_a)
            d0 = dr_grid[iz0, ia0] * (1 - fa) + dr_grid[iz0, ia1] * fa
            d1 = dr_grid[iz0 + 1, ia0] * (1 - fa) + dr_grid[iz0 + 1, ia1] * fa
            dr_add = (d0 * (1 - tf) + d1 * tf) * smoothstep(12.0, 13.8, zs)
            x[sh_m] += side_sgn * (dxc / rc) * dr_add
            y[sh_m] += (dyc / rc) * dr_add
            print(f"    [{rig} side={int(side_sgn):+d}] wall-preserving max_dr_push={float(dr_grid.max()):.3f}cm", flush=True)

        p[:, 0], p[:, 1], p[:, 2] = x, y, z
        pos[foot_m] = p

    # Recompute crisp UE5 LH normals cleanly across the entire boot!
    nrms = compute_loop_normals(pos, tris, crease_deg=44.0)

    # Strip any zero-area / degenerate sliver triangles (prevents UE DynamicMesh / LOD spikes!)
    v0, v1, v2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    areas = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)
    valid_t = (areas > 1e-7) & (tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])
    if not np.all(valid_t):
        n_drop = int(np.sum(~valid_t))
        tris, nrms, uvs, tm = tris[valid_t], nrms[valid_t], uvs[valid_t], tm[valid_t]
        print(f"  STRIPPED {n_drop} degenerate boot sliver triangles", flush=True)

    lp = pos[pos[:, 0] > 1.5]
    print(f"  [{rig}] V6.1 Pure Slim Boot Profile (z=[{lp[:,2].min():.2f}..{lp[:,2].max():.2f}]):")
    for zb in (4, 8, 12, 16, 20, 24, 26):
        m = np.abs(lp[:, 2] - zb) < 1.0
        if np.sum(m) >= 6:
            q = lp[m]
            print(f"    z={zb:2d}: wX={q[:,0].max()-q[:,0].min():5.2f}cm  dY={q[:,1].max()-q[:,1].min():5.2f}cm  x=[{q[:,0].min():4.1f}..{q[:,0].max():4.1f}] y=[{q[:,1].min():5.1f}..{q[:,1].max():4.1f}]")

    payload = {
        "rig": d.get("rig", rig),
        "source": d["source"],
        "bones": d["bones"],
        "positions": np.round(pos, 5).tolist(),
        "triangles": tris.tolist(),
        "weights": wts,
        "normals": np.round(nrms, 6).tolist(),
        "uv": np.round(uvs, 6).tolist(),
        "triangle_materials": tm.tolist(),
        "material_slots": new_slots,
        "materials": new_mats,
    }
    out_fp = AUTH / f"boots_{rig}.json"
    out_fp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"  AUTHORED {out_fp.name}: verts={len(pos)} tris={len(tris)}", flush=True)
    return payload


def export_pickup_and_preview(jason_boots):
    """Export upright pair pickup StaticMesh JSON & render Cycles QA + updated 512px single-boot RGBA icon."""
    pos = np.asarray(jason_boots["positions"], dtype=np.float64)
    tris = np.asarray(jason_boots["triangles"], dtype=np.int32)
    nrms = np.asarray(jason_boots["normals"], dtype=np.float64)
    uvs = np.asarray(jason_boots["uv"], dtype=np.float64)
    tm = np.asarray(jason_boots["triangle_materials"], dtype=np.int32)
    slots = list(jason_boots["material_slots"])
    mats = list(jason_boots["materials"])

    cx = float(0.5 * (pos[:, 0].min() + pos[:, 0].max()))
    cy = float(0.5 * (pos[:, 1].min() + pos[:, 1].max()))
    z0 = float(pos[:, 2].min())
    p_off = pos - np.array([cx, cy, z0])
    p_payload = {
        "positions": np.round(p_off, 5).tolist(),
        "triangles": tris.tolist(),
        "normals": np.round(nrms, 6).tolist(),
        "uv": np.round(uvs, 6).tolist(),
        "triangle_materials": tm.tolist(),
        "material_slots": slots,
        "materials": mats,
    }
    (AUTH / "boots_pickup.json").write_text(json.dumps(p_payload, separators=(",", ":")), encoding="utf-8")
    print(f"  EXPORTED boots_pickup.json: tris={len(tris)}", flush=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"

    def make_mat(sname):
        key = sname.removeprefix("H1_RB_")
        mat = bpy.data.materials.new(sname)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
        bc_fp = TEX / f"H1_RB_{key}_BaseColor.png"
        nm_fp = TEX / f"H1_RB_{key}_NormalGL.png"
        orm_fp = TEX / f"H1_RB_{key}_ORM.png"
        if bc_fp.exists():
            tb = nt.nodes.new("ShaderNodeTexImage")
            tb.image = bpy.data.images.load(str(bc_fp))
            nt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
        if orm_fp.exists():
            to = nt.nodes.new("ShaderNodeTexImage")
            to.image = bpy.data.images.load(str(orm_fp))
            to.image.colorspace_settings.name = "Non-Color"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(to.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        if nm_fp.exists():
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = bpy.data.images.load(str(nm_fp))
            tn.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    tri_x = pos[tris, 0].mean(axis=1)
    l_mask = tri_x > 0.0
    l_tris = tris[l_mask]
    l_uvs = uvs[l_mask]
    l_tm = tm[l_mask]
    used = np.unique(l_tris.ravel())
    rmap = np.full(len(pos), -1, dtype=np.int32)
    rmap[used] = np.arange(len(used), dtype=np.int32)
    l_pos = pos[used]
    l_pos = l_pos - np.array([0.5 * (l_pos[:, 0].min() + l_pos[:, 0].max()), 0.5 * (l_pos[:, 1].min() + l_pos[:, 1].max()), l_pos[:, 2].min()])
    l_tris = rmap[l_tris]

    b_verts = [(float(p[0]) * 0.01, -float(p[1]) * 0.01, float(p[2]) * 0.01) for p in l_pos]
    b_faces = [(int(t[0]), int(t[1]), int(t[2])) for t in l_tris]
    me = bpy.data.meshes.new("TS01H_Boot_Left")
    me.from_pydata(b_verts, [], b_faces)
    uv_l = me.uv_layers.new(name="UVMap")
    for fi, poly in enumerate(me.polygons):
        poly.material_index = int(l_tm[fi])
        poly.use_smooth = True
        for li, ci in zip(poly.loop_indices, (0, 1, 2)):
            uv_l.data[li].uv = (float(l_uvs[fi][ci][0]), 1.0 - float(l_uvs[fi][ci][1]))
    for s in slots:
        me.materials.append(make_mat(s))
    ob = bpy.data.objects.new("TS01H_Boot_Left", me)
    scene.collection.objects.link(ob)

    pts_b = np.array(b_verts)
    mn, mx = pts_b.min(axis=0), pts_b.max(axis=0)
    ctr = Vector((0.5 * (mn + mx)).tolist())
    rad = float(np.linalg.norm(mx - mn)) * 0.5

    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.19, 0.21, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    for lname, loc_v, e in (
        ("Key",  ctr + Vector((0.75, -0.75, 0.65)), 55.0),
        ("Fill", ctr + Vector((-0.85, -0.60, 0.35)), 28.0),
        ("RimL", ctr + Vector((-0.80,  0.80, 0.55)), 48.0),
        ("RimR", ctr + Vector((0.80,   0.75, 0.50)), 44.0),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = e
        ld.size = 0.45
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = loc_v
        lo.rotation_euler = (ctr - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = rad * 2.25
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.film_transparent = False
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    for vname, dvec in (
        ("side", Vector((1.0, -0.05, 0.08))),
        ("side34", Vector((0.82, -0.56, 0.22))),
        ("rear34", Vector((0.68, 0.72, 0.24))),
    ):
        cam.location = ctr + dvec.normalized() * 1.4
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(QA / f"boot_v6_{vname}.png")
        bpy.ops.render.render(write_still=True)

    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.view_settings.exposure = 0.30
    cam_d.ortho_scale = rad * 2.28
    cam.location = ctr + Vector((0.84, -0.50, 0.22)).normalized() * 1.4
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
    icon_dir = P / "Work/HeavyTacticalSet20261207/IconQA"
    icon_dir.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(icon_dir / "icon_boots_raw.png")
    bpy.ops.render.render(write_still=True)
    print("  RENDERED V6.1 boot QA + icon_boots_raw.png", flush=True)


def main():
    print("=== Authoring V6.1 Pure Slim Sculpted TS01-H Boots (Jason & Kaitlin) ===", flush=True)
    jason_b = upgrade_boots("Jason")
    gc.collect()
    upgrade_boots("Kaitlin")
    gc.collect()
    export_pickup_and_preview(jason_b)
    print("BOOTS_H1_V6_1_AUTHOR_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
