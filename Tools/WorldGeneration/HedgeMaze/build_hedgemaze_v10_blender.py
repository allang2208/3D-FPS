"""Blender 5.1 V10 Dense Botanical Vine Arch + Lush Hanging Dark-Emerald Ivy Curtains + Town-Standard Split-Slot Camp Tents:
1. SM_HM_V10_BotanicalVineArch :
   - Addresses User Point 1 (denser mass) & Point 2 (thick gnarled roots -> tapered crown & fine living tips):
     * 12 primary muscular gnarled rooted trunks (6 Left + 6 Right, r_root = 8.2..12.8 cm gripping soil/plinth ->
       r_pillar = 5.2..7.5 cm -> r_shoulder = 3.6..5.2 cm -> r_crown = 2.0..3.4 cm -> fine 0.35 cm clinging tips!)
     * 6 splayed flaring buttress ground root spurs anchoring both pillar bases into damp mud
     * 6 interwoven secondary braided arch cords wrapping tightly around the primary arch bundle (total 18 braided arch cords!)
     * ~210 Runions Space-Colonization Order-2 & Order-3 twigs with Murray's Law (r^2.15) tapering to 0.20 cm living tips
     * 24 natural gravity-draped catenary woody runners hanging from shoulders/flanks
     * Real Quixel 2K Yew_Bark 3D vertex bark-ridge micro-displacement + 16-ray BVH crevice AO + strict live Pillar BVH clipped=0!
2. SM_HM_V10_BotanicalVineArch_Ivy :
   - Addresses User Point 3 (replace plastic variegated rkEit with dense hanging dark-emerald European castle ivy):
     * Uses Quixel Megascans English_Ivy_xfcnebhqx (deep dark-emerald 3/5-lobed castle ivy, ZERO variegated cream patches!)
     * Layer A: ~135 dense 3D ivy leaf clusters (VarF/G/H/I) wrapping arch shoulders, crown crevices & upper climbers
     * Layer B: ~155 genuine 76 cm vertical hanging ivy curtains (VarB/C/D) deformed with organic 3D S-curve gravity drapes
       (45..120 cm lengths cascading richly off shoulders & arch flanks, airy tiered veils under the arch crown!)
3. SM_HM_V10_Tent_Workshop & SM_HM_V10_Tent_Quartermaster :
   - Addresses User Point 4 (Camp wood floor & structure upgraded to approved Town Shop materials):
     * Cleanly splits R8 Tent Slot 1 into:
         Slot 1 (Poles, Rafters & Beams, max_z > 0.14m) with clean 1.0m beam UV -> Town Shop MI_TavernV2_DarkJoinery
         Slot 5 (Wooden Floor Deck, max_z <= 0.14m) with straight orthogonal plank UV -> Town Shop M_TavernV2_FloorOak (4K Normandy oak!)

Outputs into F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV10/ + hedgemaze-v10-props.json.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_hedgemaze_v8_props_blender as v8
import build_hedgemaze_v9_props_blender as v9

SRC_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB_IVY   = SRC_ROOT / "Fab" / "plant_english_ivy" / "extracted"
FAB7_ROOT = SRC_ROOT / "FabV7"
R8_TENT_D = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
MESH_OUT  = SRC_ROOT / "MeshesV10"
PLAN_V10  = SRC_ROOT / "hedgemaze-v10-props.json"
YEW_DISP  = FAB7_ROOT / "surf_yew_bark" / "extracted" / "Yew_Bark_ubkmehzya_2K_Displacement.jpg"
MESH_OUT.mkdir(parents=True, exist_ok=True)

PILLAR_HY_CM = 222.0


def load_hanging_strand_tpl_cm(fbx_path: Path):
    """Loads a vertical hanging ivy strand (VarB/C/D) normalized so TOP anchor = (0, 0, 0) and strand drapes DOWN (-Z)!"""
    bm = v8.import_fbx_as_bmesh_ue_cm(fbx_path)
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    if max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)) < 12.0:
        for v in bm.verts:
            v.co *= 100.0
        xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    cx, cy, zmax, zmin = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), max(zs), min(zs)
    height = max(10.0, zmax - zmin)
    # Shift so top of strand is at Z = 0, draping down to Z = -height!
    for v in bm.verts:
        v.co = Vector((v.co.x - cx, v.co.y - cy, v.co.z - zmax))
    uv_l = bm.loops.layers.uv.active
    vs = [v.co.copy() for v in bm.verts]
    fs = [([v.index for v in f.verts], [lp[uv_l].uv.copy() if uv_l else Vector((0, 0)) for lp in f.loops], f.smooth) for f in bm.faces]
    bm.free()
    return {"verts": vs, "faces": fs, "height_cm": height}


def stamp_curved_hanging_strand(
    dst_bm,
    tpl: dict,
    anchor: Vector,
    yaw_rad: float,
    scale_z: float,
    scale_xy: float,
    sway_x: float,
    sway_y: float,
    phase: float,
    tint_seed: float,
    ao_top: float = 0.62,
):
    """Stamps a real 3D Quixel vertical hanging ivy strand with a natural organic S-curve gravity drape
    and root-to-tip botanical shading baked into vertex colors!"""
    uv_l = dst_bm.loops.layers.uv.verify()
    vc_l = dst_bm.loops.layers.color.verify()
    ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)
    h_cm = max(10.0, tpl["height_cm"])

    new_vs = []
    v_ts = []
    for co in tpl["verts"]:
        # t_down: 0 at top anchor -> 1 at hanging bottom tip
        t_down = max(0.0, min(1.0, -co.z / h_cm))
        # Rotate leaf cross-section around Z
        rx = (co.x * ca - co.y * sa) * scale_xy
        ry = (co.x * sa + co.y * ca) * scale_xy
        rz = co.z * scale_z
        # Organic gravity S-curve drape so every curtain hangs softly & naturally!
        dx = sway_x * (t_down ** 1.35) + math.sin(t_down * math.pi * 1.65 + phase) * 3.8 * t_down
        dy = sway_y * (t_down ** 1.35) + math.cos(t_down * math.pi * 1.45 + phase) * 3.5 * t_down
        new_vs.append(dst_bm.verts.new(Vector((anchor.x + rx + dx, anchor.y + ry + dy, anchor.z + rz))))
        v_ts.append(t_down)

    for vids, uvs, sm in tpl["faces"]:
        try:
            f = dst_bm.faces.new([new_vs[i] for i in vids])
            f.smooth = sm
            f.material_index = 0
            for lp, vi, uv in zip(f.loops, vids, uvs):
                td = v_ts[vi]
                # VC.r = canopy AO (darker tucked inside arch top -> fresher exposed hanging tip!)
                # VC.g = per-strand botanical hue/value variation
                # VC.b = tip translucency allowance
                ao_v = ao_top + (1.0 - ao_top) * (td ** 0.75)
                lp[uv_l].uv = uv
                lp[vc_l] = (ao_v, tint_seed, 0.45 + 0.55 * td, 1.0)
        except ValueError:
            pass


def stamp_ivy_cluster_vc(dst_bm, tpl: dict, mat4: Matrix, ao_v: float, tint_seed: float):
    uv_l = dst_bm.loops.layers.uv.verify()
    vc_l = dst_bm.loops.layers.color.verify()
    new_vs = [dst_bm.verts.new(mat4 @ co) for co in tpl["verts"]]
    for vids, uvs, sm in tpl["faces"]:
        try:
            f = dst_bm.faces.new([new_vs[i] for i in vids])
            f.smooth = sm
            f.material_index = 0
            for lp, uv in zip(f.loops, uvs):
                lp[uv_l].uv = uv
                lp[vc_l] = (ao_v, tint_seed, 0.55, 1.0)
        except ValueError:
            pass


def run_dense_space_colonization(parent_branches, pillar_bvh: BVHTree, rng: random.Random):
    """Dense Runions Space Colonization + Murray's Law (r^2.15) generating ~200+ organic gnarled Order-2/3 branches
    with muscular branch collars tapering cleanly down to 0.20 cm living shoot tips!"""
    attractors = []
    # Rich crescent halo around the thick braided arch bundle (denser on shoulders/flanks, airy above crown!)
    for _ in range(560):
        t = rng.uniform(0.04, 0.96)
        u = (t - 0.5) * 2.0
        y = u * (PILLAR_HY_CM - 6.0)
        arch_z = 382.0 + 150.0 * (math.sin(t * math.pi) ** 0.80)
        if abs(u) < 0.62:
            dz = rng.uniform(-22.0, 56.0)
            dx = rng.uniform(-52.0, 52.0)
        else:
            dz = rng.uniform(-72.0, 48.0)
            dx = rng.uniform(-60.0, 60.0)
        p = Vector((dx, y, arch_z + dz))
        # Preserve clean open portal passage headroom in center
        if abs(p.y) < 125.0 and p.z < 404.0:
            p.z = 404.0 + rng.uniform(6.0, 32.0)
        p = v9.keep_outside_pillar_and_lantern(p, pillar_bvh, clearance_cm=4.2)
        attractors.append(p)

    # Extra pillar-shoulder & lower-trunk gnarled gnarls/shoots
    for side in (-1.0, 1.0):
        yc = side * PILLAR_HY_CM
        for _ in range(70):
            ang = rng.uniform(-1.35, 1.35)
            rad = rng.uniform(56.0, 82.0)
            z = rng.uniform(35.0, 395.0)
            p = v9.keep_outside_pillar_and_lantern(Vector((math.cos(ang) * rad, yc + math.sin(ang) * rad, z)), pillar_bvh, clearance_cm=4.2)
            attractors.append(p)

    nodes = []
    for pts, rads in parent_branches:
        stride = max(1, len(pts) // 16)
        for i in range(2, len(pts) - 2, stride):
            nodes.append({
                "pos": pts[i].copy(),
                "parent": -1,
                "children": [],
                "is_anchor": True,
                "order": 1,
                "anchor_r": rads[i],
            })

    influence_d = 54.0
    kill_d = 11.5
    step_d = 8.5

    for _ in range(20):
        if not attractors:
            break
        pulls = {}
        surviving = []
        for a in attractors:
            best_i, best_d = -1, influence_d
            for ni, nd in enumerate(nodes):
                d = (a - nd["pos"]).length
                if d < best_d:
                    best_d = d
                    best_i = ni
            if best_d < kill_d:
                continue
            surviving.append(a)
            if best_i >= 0:
                pulls.setdefault(best_i, []).append((a - nodes[best_i]["pos"]).normalized())
        attractors = surviving
        if not pulls:
            break

        added = 0
        for ni, dirs in pulls.items():
            avg_d = Vector((0.0, 0.0, 0.0))
            for d in dirs:
                avg_d += d
            if avg_d.length < 1e-4:
                continue
            avg_d.normalize()
            curl = Vector((rng.uniform(-0.24, 0.24), rng.uniform(-0.24, 0.24), rng.uniform(-0.10, 0.22)))
            g_dir = (avg_d + curl * 0.45).normalized()
            new_p = v9.keep_outside_pillar_and_lantern(nodes[ni]["pos"] + g_dir * step_d, pillar_bvh, clearance_cm=2.2)
            if (new_p - nodes[ni]["pos"]).length < 3.5:
                continue
            new_idx = len(nodes)
            child_order = 2 if nodes[ni]["is_anchor"] else min(3, nodes[ni]["order"] + (1 if len(nodes[ni]["children"]) > 0 else 0))
            nodes.append({"pos": new_p, "parent": ni, "children": [], "is_anchor": False, "order": child_order, "anchor_r": 0.0})
            nodes[ni]["children"].append(new_idx)
            added += 1
        if added == 0:
            break

    # Murray's Law bottom-up radius calculation (thick muscular collars -> fine 0.22 cm tips!)
    tip_r = 0.22
    radii_n = [tip_r] * len(nodes)
    for ni in range(len(nodes) - 1, -1, -1):
        ch = nodes[ni]["children"]
        if not ch:
            radii_n[ni] = tip_r
        else:
            r_calc = sum(radii_n[c] ** 2.15 for c in ch) ** (1.0 / 2.15)
            if nodes[ni]["is_anchor"]:
                radii_n[ni] = min(nodes[ni]["anchor_r"] * 0.68, max(0.75, r_calc * 1.15))
            else:
                radii_n[ni] = min(2.65, max(tip_r * 1.18, r_calc * 1.08))

    extracted = []
    visited = set()
    for ni, nd in enumerate(nodes):
        for ci in nd["children"]:
            if (ni, ci) in visited:
                continue
            chain_p = [nd["pos"].copy()]
            r0 = min(radii_n[ci] * 1.38, (nd["anchor_r"] * 0.68 if nd["is_anchor"] else radii_n[ni] * 0.95))
            chain_r = [max(0.48, r0)]
            cur_p, cur = ni, ci
            ord_min = nodes[ci]["order"]
            while True:
                visited.add((cur_p, cur))
                chain_p.append(nodes[cur]["pos"].copy())
                chain_r.append(radii_n[cur])
                kids = [k for k in nodes[cur]["children"] if (cur, k) not in visited]
                if not kids:
                    break
                kids.sort(key=lambda k: radii_n[k], reverse=True)
                cur_p, cur = cur, kids[0]
            if len(chain_p) >= 3:
                sm_p = v9.resample_catmull(chain_p, step_cm=7.0)
                sm_r = []
                for k in range(len(sm_p)):
                    f = k / max(1, len(sm_p) - 1)
                    idx_f = f * (len(chain_r) - 1)
                    i0 = min(len(chain_r) - 2, int(idx_f))
                    t0 = idx_f - i0
                    sm_r.append(chain_r[i0] * (1.0 - t0) + chain_r[i0 + 1] * t0)
                extracted.append((sm_p, sm_r, ord_min))
    return extracted


def build_v10_dense_vine_arch(pillar_bvh: BVHTree):
    """Builds the V10 Dense Muscular Tapered Botanical Vine Arch + Lush Draped Dark-Emerald Hanging Ivy Curtains!"""
    rng = random.Random(10420)
    bark_disp = v9.load_bark_disp_array(YEW_DISP)

    # Load dark Gothic European castle English_Ivy_xfcnebhqx:
    #   Hanging curtains: VarB/C/D (76 cm pure vertical hanging garlands, LOD1/LOD2!)
    #   Wrapping 3D mats: VarF/G/H/I (dense cushion clusters!)
    hanging_tpls = []
    for var in ("VarB", "VarC", "VarD"):
        fp = FAB_IVY / f"English_Ivy_xfcnebhqx_Mid_xfcnebhqx_{var}_LOD2.fbx"
        if fp.exists():
            hanging_tpls.append(load_hanging_strand_tpl_cm(fp))
    cluster_tpls = []
    for var in ("VarF", "VarG", "VarH", "VarI"):
        fp = FAB_IVY / f"English_Ivy_xfcnebhqx_Mid_xfcnebhqx_{var}_LOD2.fbx"
        if fp.exists():
            cluster_tpls.append(v8.load_quixel_tpl_cm(fp))
    assert hanging_tpls and cluster_tpls, "Missing English_Ivy_xfcnebhqx FBX variants!"

    bm = bmesh.new()
    ibm = bmesh.new()
    main_trunks = []
    hanging_runners = []

    # -------------------------------------------------------------------------
    # A) 12 PRIMARY MUSCULAR GNARLED ROOTED TRUNKS (6 Left + 6 Right!)
    #    Thick gnarled roots gripping ground (r_root = 8.2..12.8 cm!) ->
    #    muscular pillar climbers (r = 5.4..7.8 cm) -> strong braided arch shoulders (3.8..5.4 cm) ->
    #    gracefully tapered crown (2.0..3.4 cm) -> fine 0.35 cm clinging tips on far side!
    # -------------------------------------------------------------------------
    trunk_specs = [
        # (side, start_ang_deg, spiral_dir, peak_z, braid_x, braid_z, freq, phase, r_root, r_shoulder, r_crown)
        (-1.0,  -28.0,  1.0, 534.0, 18.0, 14.0, 2.0, 0.0, 12.6, 5.4, 3.2),
        (-1.0,   36.0, -1.0, 548.0, 21.0, 15.0, 2.4, 1.1, 11.4, 4.9, 2.9),
        (-1.0,   92.0,  1.0, 518.0, 16.0, 12.0, 2.8, 2.3, 10.2, 4.4, 2.5),
        (-1.0,  -78.0, -1.0, 560.0, 24.0, 16.0, 1.9, 3.4,  9.5, 4.1, 2.3),
        (-1.0,  128.0,  1.0, 506.0, 14.0, 11.0, 3.2, 4.5,  8.8, 3.7, 2.0),
        (-1.0,    5.0, -1.0, 526.0, 12.0, 10.0, 3.6, 5.4,  8.2, 3.5, 1.9),

        ( 1.0,   28.0, -1.0, 538.0, 19.0, 14.5, 2.1, 0.6, 12.4, 5.3, 3.1),
        ( 1.0,  -38.0,  1.0, 552.0, 22.0, 15.5, 2.5, 1.7, 11.2, 4.8, 2.8),
        ( 1.0,  -95.0, -1.0, 522.0, 15.5, 12.5, 2.9, 2.9, 10.0, 4.3, 2.4),
        ( 1.0,   76.0,  1.0, 564.0, 23.0, 16.5, 2.0, 4.0,  9.4, 4.0, 2.2),
        ( 1.0, -130.0, -1.0, 510.0, 13.5, 10.5, 3.3, 5.1,  8.6, 3.6, 2.0),
        ( 1.0,   -6.0,  1.0, 530.0, 11.5,  9.5, 3.7, 0.2,  8.2, 3.4, 1.8),
    ]

    for idx_t, (side, ang_deg, sp_dir, peak_z, bx, bz, bfreq, bph, r_root, r_sh, r_crown) in enumerate(trunk_specs):
        # 1) Climb organically from soil (Z=-28) around pillar up to cornice shoulder
        climb_pts = v9.grow_thomas_luft_pillar_climber(
            pillar_bvh, side=side, start_angle_rad=math.radians(ang_deg),
            spiral_dir=sp_dir, target_z=374.0 + (idx_t % 4) * 7.5, rng=rng, r_base=r_sh * 1.15,
        )

        # 2) Continuous graceful rounded multi-strand braided arch span across portal
        p_start = climb_pts[-1]
        far_side = -side
        yc_far = far_side * PILLAR_HY_CM
        arch_pts = []
        n_arch = 36
        for i in range(1, n_arch):
            t = i / (n_arch - 1)
            u = (1.0 - 2.0 * t) * side
            y_ideal = u * (PILLAR_HY_CM - 34.0)
            env = math.sin(t * math.pi)
            z_ideal = 382.0 + (peak_z - 382.0) * (env ** 0.80)
            ang_b = t * math.tau * bfreq + bph
            x_b = math.cos(ang_b) * bx * (0.28 + 0.72 * env) + math.sin(t * math.pi * 1.5 + idx_t) * 6.5 * env
            z_b = math.sin(ang_b) * bz * (0.22 + 0.78 * env)
            p_ideal = Vector((x_b, y_ideal, z_ideal + z_b))
            w_st = max(0.0, 1.0 - t * 4.5)
            w_st = w_st * w_st * (3.0 - 2.0 * w_st)
            p_cur = p_ideal.lerp(p_start + Vector((0.0, -side * 30.0 * t, 22.0 * t)), w_st)
            p_cur = v9.keep_outside_pillar_and_lantern(p_cur, pillar_bvh, clearance_cm=r_crown + 2.2)
            arch_pts.append(p_cur)

        # 3) Coil gracefully down opposite shoulder and taper to a fine clinging living tip
        tail_pts = []
        p_tail = arch_pts[-1].copy()
        for k in range(1, 13):
            tk = k / 12.0
            ang_t = math.radians(side * 42.0 + (idx_t % 3 - 1) * 28.0) + tk * 1.35 * sp_dir
            r_wrap = 54.0 + 4.0 * math.sin(tk * math.pi)
            p_next = Vector((
                math.cos(ang_t) * r_wrap * (0.35 + 0.65 * tk) + p_tail.x * (1.0 - tk) * 0.3,
                yc_far + math.sin(ang_t) * r_wrap * (0.5 + 0.5 * tk),
                p_tail.z - tk * rng.uniform(75.0, 138.0),
            ))
            p_next = v9.keep_outside_pillar_and_lantern(p_next, pillar_bvh, clearance_cm=2.4)
            tail_pts.append(p_next)

        full_pts = v9.resample_catmull(climb_pts + arch_pts + tail_pts, step_cm=9.5)
        # 3-pass gentle Laplacian smoothing + re-project outside pillar/lantern -> eliminates ANY sharp elbow kink at keep-out boundary!
        for _ in range(3):
            sm_next = [full_pts[0].copy()]
            for i in range(1, len(full_pts) - 1):
                p_sm = full_pts[i] * 0.50 + (full_pts[i - 1] + full_pts[i + 1]) * 0.25
                sm_next.append(v9.keep_outside_pillar_and_lantern(p_sm, pillar_bvh, clearance_cm=2.4))
            sm_next.append(full_pts[-1].copy())
            full_pts = sm_next
        n_fp = len(full_pts)
        # DRAMATIC AUTHENTIC BOTANICAL ROOT-TO-TIP TAPER:
        #   0.00..0.12 : massive flaring buttress root collar (r_root*1.25 -> r_root*0.88)
        #   0.12..0.38 : muscular pillar climber (r_root*0.88 -> r_sh)
        #   0.38..0.68 : braided arch shoulder -> crown (r_sh -> r_crown)
        #   0.68..1.00 : graceful thinning across far shoulder -> fine clinging tip (r_crown -> 0.32 cm!)
        full_rads = []
        for i in range(n_fp):
            f = i / max(1, n_fp - 1)
            if f < 0.12:
                t0 = f / 0.12
                rad = r_root * (1.26 - 0.38 * (t0 ** 0.65))
            elif f < 0.38:
                t1 = (f - 0.12) / 0.26
                rad = (r_root * 0.88) * (1.0 - t1) + r_sh * t1
            elif f < 0.68:
                t2 = (f - 0.38) / 0.30
                rad = r_sh * (1.0 - t2) + r_crown * t2
            else:
                t3 = (f - 0.68) / 0.32
                rad = r_crown * ((1.0 - t3) ** 0.90) + 0.32 * t3
            full_rads.append(rad)

        v9.add_gnarled_bark_tube(bm, full_pts, full_rads, bark_disp, n_sides=9, twist_rate=0.017 * sp_dir, disp_amp=0.40, seed=100 + idx_t * 17, cap_tip=True, cap_base=True)
        main_trunks.append((full_pts, full_rads))

    # -------------------------------------------------------------------------
    # B) 8 SPLAYED FLARING BUTTRESS GROUND ROOTS (4 per pillar!) + 6 INTERWOVEN SECONDARY ARCH CORDS
    #    Anchors the massive ancient root network visually into the damp soil & stone plinth!
    # -------------------------------------------------------------------------
    for side in (-1.0, 1.0):
        yc = side * PILLAR_HY_CM
        # Keep buttress roots gripping the outer/back/front-outer earthen corners (never poking into center stone walkway!)
        root_angs = (-132.0, -78.0, -24.0, 26.0) if side < 0.0 else (132.0, 78.0, 24.0, -26.0)
        for r_idx, ang_d in enumerate(root_angs):
            ang = math.radians(ang_d)
            dx, dy = math.cos(ang), math.sin(ang)
            r_pts = []
            for k in range(11):
                t = k / 10.0
                # Climbs from stone plinth knuckle (Z=72) flaring organically down into damp soil (Z=-22)!
                rad_out = 56.0 + 48.0 * (t ** 1.15)
                sw = math.sin(t * math.pi * 1.4 + r_idx) * 10.0 * t
                p = Vector((
                    dx * rad_out - dy * sw,
                    yc + dy * rad_out + dx * sw,
                    72.0 * ((1.0 - t) ** 1.45) - 22.0 * (t ** 1.5),
                ))
                p = v9.keep_outside_pillar_and_lantern(p, pillar_bvh, clearance_cm=2.0)
                r_pts.append(p)
            r_rads = [7.8 * ((1.0 - k / 10.0) ** 0.55) + 1.2 for k in range(11)]
            v9.add_gnarled_bark_tube(bm, r_pts, r_rads, bark_disp, n_sides=8, twist_rate=0.022, disp_amp=0.42, seed=310 + int(side * 10) + r_idx, cap_tip=True, cap_base=True)

    # 6 Secondary Interwoven Braided Arch Cords wrapping tightly around the primary arch bundle (denser crown mass!)
    for sc_i in range(6):
        side = -1.0 if sc_i % 2 == 0 else 1.0
        pts_s = []
        rads_s = []
        n_s = 34
        ph = sc_i * 1.05
        bf = 3.2 + (sc_i % 3) * 0.6
        for i in range(n_s):
            t = i / (n_s - 1)
            u = (1.0 - 2.0 * t) * side
            y = u * (PILLAR_HY_CM - 24.0)
            env = math.sin(t * math.pi)
            z_base = 376.0 + (154.0 + (sc_i % 3) * 10.0) * (env ** 0.80)
            ang = t * math.tau * bf + ph
            rad_orbit = 16.0 + 12.0 * env
            p = Vector((math.cos(ang) * rad_orbit, y, z_base + math.sin(ang) * (rad_orbit * 0.72)))
            p = v9.keep_outside_pillar_and_lantern(p, pillar_bvh, clearance_cm=2.5)
            pts_s.append(p)
            # Thick at shoulder base (3.8 cm) -> slim mid-crown (1.7 cm) -> fine tip (0.30 cm)!
            rads_s.append(3.8 * ((1.0 - t) ** 0.85) + 0.30)
        v9.add_gnarled_bark_tube(bm, pts_s, rads_s, bark_disp, n_sides=6, twist_rate=0.024 * side, disp_amp=0.32, seed=520 + sc_i * 19, cap_tip=True, cap_base=True)
        main_trunks.append((pts_s, rads_s))

    # -------------------------------------------------------------------------
    # C) DENSE RUNIONS SPACE COLONIZATION + MURRAY'S LAW ORDER-2 & ORDER-3 TWIGS (~200+ branches!)
    # -------------------------------------------------------------------------
    sc_branches = run_dense_space_colonization(main_trunks, pillar_bvh, rng)
    for b_idx, (b_pts, b_rads, b_ord) in enumerate(sc_branches):
        ns = 6 if b_ord == 2 else 5
        v9.add_gnarled_bark_tube(bm, b_pts, b_rads, bark_disp, n_sides=ns, twist_rate=0.026, disp_amp=0.28, seed=600 + b_idx * 7, cap_tip=True, cap_base=False)

    # -------------------------------------------------------------------------
    # D) 24 NATURAL GRAVITY-DRAPED CATENARY WOODY RUNNERS (dense shoulders + graceful crown tips!)
    # -------------------------------------------------------------------------
    for h_idx in range(24):
        tr_pts, _ = main_trunks[h_idx % 12]
        # Spread across both shoulders AND airy high crown
        f_a = rng.uniform(0.37, 0.76)
        ai = int(f_a * (len(tr_pts) - 1))
        anchor = tr_pts[ai].copy()
        if abs(anchor.y) > 95.0:
            drape_len = rng.uniform(44.0, 92.0)
        else:
            # Keep walkable central portal headroom clean (Z >= 355 cm)
            drape_len = min(rng.uniform(28.0, 56.0), max(22.0, anchor.z - 355.0))
        sway_x = rng.uniform(-18.0, 18.0)
        sway_y = rng.uniform(-18.0, 18.0)
        h_pts = []
        n_h = 11
        for k in range(n_h):
            t = k / (n_h - 1)
            p = Vector((
                anchor.x + sway_x * math.sin(t * math.pi * 0.85) + math.sin(t * math.pi * 2.1 + h_idx) * 3.5 * t,
                anchor.y + sway_y * (t ** 1.25) + math.cos(t * math.pi * 1.8 + h_idx) * 3.0 * t,
                anchor.z - drape_len * (t ** 1.15),
            ))
            p = v9.keep_outside_pillar_and_lantern(p, pillar_bvh, clearance_cm=2.2)
            h_pts.append(p)
        h_rads = [1.15 * ((1.0 - k / (n_h - 1)) ** 0.82) + 0.18 for k in range(n_h)]
        v9.add_gnarled_bark_tube(bm, h_pts, h_rads, bark_disp, n_sides=5, twist_rate=0.03, disp_amp=0.22, seed=900 + h_idx * 11, cap_tip=True, cap_base=False)
        hanging_runners.append((h_pts, h_rads))

    # -------------------------------------------------------------------------
    # E) LUSH, DENSE, HANGING DARK-EMERALD EUROPEAN CASTLE IVY (English_Ivy_xfcnebhqx!)
    #    Layer A: Dense 3D Ivy Leaf Cushions wrapping shoulders, crown & climbers (~130 clusters)
    #    Layer B: Lush Cascading S-Curved Vertical Hanging Ivy Curtains (VarB/C/D, ~155 garlands!)
    # -------------------------------------------------------------------------
    ivy_clusters = 0
    ivy_curtains = 0

    # Layer A: Dense 3D Ivy Cushions hugging the braided arch & shoulders (leaving front lantern 100% clear!)
    for idx_t, (tr_pts, tr_rads) in enumerate(main_trunks[:12]):
        for i in range(5, len(tr_pts) - 4, 3):
            p = tr_pts[i]
            is_arch = (p.z > 370.0)
            prob = 0.54 if (is_arch and abs(p.y) > 85.0) else (0.38 if is_arch else 0.22)
            if rng.random() > prob:
                continue
            side = -1.0 if p.y < 0.0 else 1.0
            loc_p = Vector((p.x, p.y - side * PILLAR_HY_CM, p.z))
            if -125.0 < loc_p.x < -30.0 and abs(loc_p.y) < 46.0 and 172.0 < loc_p.z < 338.0:
                continue
            if is_arch:
                out_v = Vector((rng.uniform(-0.85, 0.85), rng.uniform(-0.35, 0.35), rng.uniform(-0.30, 0.70))).normalized()
                sc = rng.uniform(0.84, 1.28) if abs(p.y) > 95.0 else rng.uniform(0.68, 1.05)
                ao_v = 0.52 + 0.38 * v8.smoothstep(380.0, 560.0, p.z)
            else:
                out_v = Vector((loc_p.x, loc_p.y, 12.0)).normalized()
                sc = rng.uniform(0.48, 0.78)
                ao_v = 0.48 + 0.30 * v8.smoothstep(0.0, 360.0, p.z)
            ang_z = math.atan2(out_v.y, out_v.x)
            tilt_y = math.pi * 0.5 + rng.uniform(-0.48, 0.48)
            roll_x = rng.uniform(-0.55, 0.55)
            mat4 = Matrix.Translation(p + out_v * (tr_rads[i] + 1.8)) @ Matrix.Rotation(ang_z, 4, "Z") @ Matrix.Rotation(tilt_y, 4, "Y") @ Matrix.Rotation(roll_x, 4, "X") @ Matrix.Scale(sc, 4)
            stamp_ivy_cluster_vc(ibm, rng.choice(cluster_tpls), mat4, ao_v=ao_v, tint_seed=rng.uniform(0.15, 0.95))
            ivy_clusters += 1

    # Layer B1: Lush Cascading Vertical Hanging Ivy Curtains (VarB/C/D) draping gracefully along the ENTIRE arch span!
    #           Densest & longest framing the left/right shoulders (75..130 cm drapes), tiered lush drapes under crown (48..92 cm)!
    for c_idx in range(165):
        tr_pts, tr_rads = main_trunks[c_idx % 12]
        # Sample along arch section (Z > 368 cm)
        arch_indices = [k for k, pt in enumerate(tr_pts) if pt.z > 368.0]
        if not arch_indices:
            continue
        ai = rng.choice(arch_indices)
        anchor = tr_pts[ai] + Vector((rng.uniform(-12.0, 12.0), rng.uniform(-8.0, 8.0), rng.uniform(-6.0, 6.0)))
        tpl = rng.choice(hanging_tpls)
        if abs(anchor.y) > 95.0:
            # Dense dramatic cascading shoulder curtains!
            scale_z = rng.uniform(0.95, 1.62)
            scale_xy = rng.uniform(1.05, 1.48)
        else:
            # Tiered airy-lush crown curtains preserving clean walkable headroom (bottom tip >= 340 cm!)
            max_sz = max(0.55, (anchor.z - 340.0) / max(10.0, tpl["height_cm"]))
            scale_z = min(max_sz, rng.uniform(0.62, 1.24))
            scale_xy = rng.uniform(0.95, 1.38)
        stamp_curved_hanging_strand(
            ibm, tpl, anchor,
            yaw_rad=rng.uniform(0.0, math.tau),
            scale_z=scale_z, scale_xy=scale_xy,
            sway_x=rng.uniform(-14.0, 14.0), sway_y=rng.uniform(-12.0, 12.0),
            phase=rng.uniform(0.0, math.tau),
            tint_seed=rng.uniform(0.10, 0.95),
            ao_top=0.52,
        )
        ivy_curtains += 1

    # Layer B2: Hanging Ivy Curtains paired directly onto every single gravity-draped woody runner!
    for h_pts, _ in hanging_runners:
        anchor = h_pts[1]
        tpl = rng.choice(hanging_tpls)
        drape_h = max(30.0, h_pts[0].z - h_pts[-1].z)
        scale_z = min(1.55, max(0.55, (drape_h * 1.15) / max(10.0, tpl["height_cm"])))
        stamp_curved_hanging_strand(
            ibm, tpl, anchor,
            yaw_rad=rng.uniform(0.0, math.tau),
            scale_z=scale_z, scale_xy=rng.uniform(1.05, 1.45),
            sway_x=(h_pts[-1].x - anchor.x) * 0.85, sway_y=(h_pts[-1].y - anchor.y) * 0.85,
            phase=rng.uniform(0.0, math.tau),
            tint_seed=rng.uniform(0.10, 0.95),
            ao_top=0.56,
        )
        ivy_curtains += 1

    # Layer B3: Pillar-draping ivy strands cascading softly from the cornice corners & upper climber elbows (NEVER blocking front lantern!)
    for side in (-1.0, 1.0):
        yc = side * PILLAR_HY_CM
        for p_idx in range(10):
            # Hang from inner/back/outer cornice corners (X in [-25..+58], avoiding front -X lantern!)
            ang = rng.uniform(-1.15, 1.15)
            r_c = rng.uniform(54.0, 66.0)
            z_a = rng.uniform(335.0, 388.0)
            anchor = Vector((math.cos(ang) * r_c, yc + math.sin(ang) * r_c, z_a))
            tpl = rng.choice(hanging_tpls)
            stamp_curved_hanging_strand(
                ibm, tpl, anchor,
                yaw_rad=rng.uniform(0.0, math.tau),
                scale_z=rng.uniform(0.75, 1.38), scale_xy=rng.uniform(0.95, 1.32),
                sway_x=rng.uniform(-6.0, 6.0), sway_y=rng.uniform(-6.0, 6.0),
                phase=rng.uniform(0.0, math.tau),
                tint_seed=rng.uniform(0.10, 0.95),
                ao_top=0.48,
            )
            ivy_curtains += 1

    # -------------------------------------------------------------------------
    # F) STRICT LIVE V8 PILLAR BVH ZERO-CLIP PASS + 16-RAY BVH CREVICE AO!
    # -------------------------------------------------------------------------
    for _ in range(6):
        for v in bm.verts:
            v.co = v9.keep_outside_pillar_and_lantern(v.co, pillar_bvh, clearance_cm=1.8)

    clipped = 0
    for v in bm.verts:
        side = -1.0 if v.co.y < 0.0 else 1.0
        loc_p = Vector((v.co.x, v.co.y - side * PILLAR_HY_CM, v.co.z))
        if -46.0 <= loc_p.z <= 452.0 and abs(loc_p.x) < 75.0 and abs(loc_p.y) < 75.0:
            c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(loc_p)
            if c_loc is not None and (loc_p - c_loc).dot(c_nrm) < -0.2:
                clipped += 1
    print(f"[BVH-ZEROCLIP-V10] SM_HM_V10_BotanicalVineArch verts={len(bm.verts)} sc_branches={len(sc_branches)} ivy_clusters={ivy_clusters} ivy_curtains={ivy_curtains} clipped={clipped}")
    assert clipped == 0, f"V10 BotanicalVineArch clipped {clipped} vertices!"

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    v8.bake_bvh_cavity_ao_ue(bm, ray_dist_cm=42.0, samples=16)

    def export_vine(b_m, name, mats):
        bmesh.ops.triangulate(b_m, faces=b_m.faces[:])
        for v in b_m.verts:
            v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
        bmesh.ops.reverse_faces(b_m, faces=b_m.faces[:])
        b_m.normal_update()
        me = bpy.data.meshes.new(name)
        for nm in mats:
            mt = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
            me.materials.append(mt)
        b_m.to_mesh(me)
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        fp = MESH_OUT / f"{name}.fbx"
        v8.export_fbx(obj, fp)
        tris = len(me.polygons)
        b_m.free()
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(me)
        print(f"[V10-VINE-OK] {name:32s} | tris={tris:6d} -> {fp}")
        return {"name": name, "fbx": str(fp), "tris": tris}

    return (
        export_vine(bm, "SM_HM_V10_BotanicalVineArch", ["M_HM_V9_GnarledVineBark"]),
        export_vine(ibm, "SM_HM_V10_BotanicalVineArch_Ivy", ["M_HM_V10_GothicHangingIvy"]),
    )


# -----------------------------------------------------------------------------
# 2. SPLIT-SLOT CAMP TENTS (Town-Shop Oak Floor Plank Slot + Dark Joinery Timber Slot!)
# -----------------------------------------------------------------------------
def build_split_slot_camp_tent(src_fbx: Path, out_name: str):
    """Preserves 100% of R8 Tent geometry, canvas, rope, iron & leather slots, while cleanly splitting
    Slot 1 (timber) into:
      - Slot 1: Wooden Poles, Rafters & Frame (max_z > 0.14m) with clean 1.0m beam UVs -> Town Shop MI_TavernV2_DarkJoinery
      - Slot 5: Wooden Floor Deck (max_z <= 0.14m) with straight orthogonal plank UVs (1.40m) -> Town Shop M_TavernV2_FloorOak!
    """
    v8.clear_scene()
    bpy.ops.import_scene.fbx(filepath=str(src_fbx))
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(mesh_objs) == 1, f"Expected 1 mesh in {src_fbx}, found {len(mesh_objs)}"
    obj = mesh_objs[0]
    me = obj.data
    me.name = out_name
    obj.name = out_name

    # Append Slot 5 (M_TavernV2_FloorOak) BEFORE touching polygon.material_index!
    m_floor = bpy.data.materials.get("M_TavernV2_FloorOak") or bpy.data.materials.new("M_TavernV2_FloorOak")
    me.materials.append(m_floor)
    floor_slot_idx = len(me.materials) - 1  # = 5

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    uv_l = bm.loops.layers.uv.verify()

    floor_faces = 0
    pole_faces = 0
    for f in bm.faces:
        if f.material_index != 1:
            continue
        max_z = max(v.co.z for v in f.verts)
        if max_z <= 0.145:
            # Tent wooden floor deck -> Slot 5 with straight orthogonal plank-aligned UVs!
            # (M_TavernV2_FloorOak tiles 1.35x on 4K T_WoodSurface_00A planks -> 1.55 m UV pitch = crisp realistic 16 cm boards!)
            f.material_index = floor_slot_idx
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_l].uv = (co.x / 1.55, co.y / 1.55)
            floor_faces += 1
        else:
            # Tent structural wooden poles, ridge beam & rafters -> Slot 1 with crisp distortion-free beam box-UV!
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    u_c, v_c = co.x / 1.15, co.y / 1.15
                elif ax >= ay:
                    u_c, v_c = co.y / 1.15, co.z / 1.15
                else:
                    u_c, v_c = co.x / 1.15, co.z / 1.15
                lp[uv_l].uv = (u_c, v_c)
            pole_faces += 1

    bm.to_mesh(me)
    bm.free()
    fp = MESH_OUT / f"{out_name}.fbx"
    v8.export_fbx(obj, fp)
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"[V10-TENT-OK] {out_name:30s} | slots={len(me.materials)} | floor_polys={floor_faces:4d} (slot {floor_slot_idx}) | pole_polys={pole_faces:4d} (slot 1) -> {fp}")
    return {"name": out_name, "fbx": str(fp), "tris": tris, "slots": len(me.materials), "floor_polys": floor_faces, "pole_polys": pole_faces}


def main():
    v8.clear_scene()
    res = {}

    # 1) Build live V8 Gate Pillar BVHTree
    pbm = bmesh.new()
    v8.populate_v8_gate_pillar_bmesh(pbm)
    bmesh.ops.triangulate(pbm, faces=pbm.faces[:])
    pbm.normal_update()
    pillar_bvh = BVHTree.FromBMesh(pbm)

    # 2) Build V10 Dense Muscular Tapered Vine Arch + Lush Draped Dark-Emerald Ivy Curtains
    res["vine_arch"], res["vine_arch_ivy"] = build_v10_dense_vine_arch(pillar_bvh)
    pbm.free()

    # 3) Build Split-Slot Camp Tents (Town-Shop Oak Floor Deck + Dark Joinery Timber Poles!)
    res["tent_workshop"]      = build_split_slot_camp_tent(R8_TENT_D / "SM_CAV_R8_Tent_Workshop.fbx",      "SM_HM_V10_Tent_Workshop")
    res["tent_quartermaster"] = build_split_slot_camp_tent(R8_TENT_D / "SM_CAV_R8_Tent_Quartermaster.fbx", "SM_HM_V10_Tent_Quartermaster")

    PLAN_V10.write_text(json.dumps({"version": "V10_DenseRootTaperedVine_LushHangingIvy_TownShopCampWood", "meshes": res}, indent=2), encoding="utf-8")
    print(f"[DONE-V10-BLENDER] Wrote {PLAN_V10} | count={len(res)}")


if __name__ == "__main__":
    main()
