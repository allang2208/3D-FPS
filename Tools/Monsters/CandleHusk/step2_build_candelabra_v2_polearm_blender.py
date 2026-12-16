"""
Step 2 (V2 Polearm Upgrade):
Build Hero 189 cm Two-Handed Polearm 5-Candle Gothic Candelabra (SM_CandleHusk_Candelabra)
with Extended Rear Left-Hand Grip + Butt-Spike + Extended Upper Fluted Pole + 5-Candle Cathedral Crown,
AND anatomically curl CandleHusk's right-hand fingers & thumb tightly around the helical leather grip
(mesh-only Rest-Pose bake on Mesh_Body, 100% preserving shared SK_LanternHusk_Skeleton!).

Outputs on F: (WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/
    - CandleHusk_Candelabra_V2_Polearm_Editable.blend
    - SM_CandleHusk_Candelabra.fbx
    - CandleHusk_Master_V2_Polearm.blend
    - SK_CandleHusk_ClothBuildSource.fbx
    - SK_CandleHusk.fbx
    - SK_CandleHusk_CorpseFollow.fbx
    - candle_sockets.json (includes 5 wick sockets + exact polearm shaft & rear left-hand grip anchors for 2H Charge Thrust!)
  F:/FPSGAMEData/ArtReviews/CandleHusk/V2_PolearmGrip/
    - Sheet_CandleHusk_V2_PolearmGrip_BlenderQA.png (6-panel Cycles hero QA: Full Polearm + 2x Right-Fist Grip Macros + Idle/Walk/Chase!)
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CandleHusk\V2_PolearmGrip")

if "--stitch" in sys.argv:
    from PIL import Image, ImageDraw, ImageFont

    panels = [
        ("1. V2 Polearm 5-Candle Candelabra (189 cm Full)", REV_DIR / "_tmp_p1_polearm_full.png"),
        ("2. Right-Hand Grip Macro — Thumb & Palm Lock", REV_DIR / "_tmp_p2_grip_palm.png"),
        ("3. Right-Hand Grip Macro — Knuckles & Finger Wrap", REV_DIR / "_tmp_p3_grip_knuckles.png"),
        ("4. CandleHusk Real Idle Pose (Front 3/4)", REV_DIR / "_tmp_p4_idle.png"),
        ("5. CandleHusk Real Walk Pose (f20 Carry)", REV_DIR / "_tmp_p5_walk.png"),
        ("6. CandleHusk Real Chase Pose (f34 Charge-Ready)", REV_DIR / "_tmp_p6_chase.png"),
    ]
    pw, ph, hdr, lh = 640, 640, 56, 30
    sheet = Image.new("RGB", (pw * 3, hdr + (ph + lh) * 2), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 21)
        fb = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
    except Exception:
        fh = fb = ImageFont.load_default()
    draw.text(
        (20, 15),
        "CandleHusk (持烛魔偶) V2.2 — 180 cm Polearm 5-Candle Candelabra & Real Animated Fist-Lock Grip Blender QA",
        fill=(242, 224, 192),
        font=fh,
    )
    for i, (lbl, p) in enumerate(panels):
        c, r = i % 3, i // 3
        x0, y0 = c * pw, hdr + r * (ph + lh)
        draw.rectangle([x0, y0, x0 + pw, y0 + lh], fill=(24, 28, 34))
        draw.text((x0 + 10, y0 + 6), lbl, fill=(228, 222, 208), font=fb)
        if p.exists():
            im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
            sheet.paste(im, (x0, y0 + lh))
            p.unlink(missing_ok=True)
    out = REV_DIR / "Sheet_CandleHusk_V2_PolearmGrip_BlenderQA.png"
    sheet.save(out, optimize=True)
    print("STITCHED:", out, flush=True)
    raise SystemExit(0)

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

LANTERN_MASTER_BLEND = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V3_ScratchRobe\LanternHusk_Master_V3.blend"
)
ANIM_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\ColabMotion_20261214\Masters"
)
SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk")
TEX_DIR = SRC_DIR / "Textures"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CandleHusk\V2_PolearmGrip")


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def quintic_smooth(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def cubic_bezier(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    u = 1.0 - t
    return (u ** 3) * p0 + 3.0 * (u ** 2) * t * p1 + 3.0 * u * (t ** 2) * p2 + (t ** 3) * p3


def make_beveled_square_profile(rx: float, ry: float, bevel: float = 0.28) -> list[tuple[float, float]]:
    b = clamp(bevel, 0.05, 0.45)
    bx, by = rx * (1.0 - b), ry * (1.0 - b)
    return [
        (rx, -by), (rx, by), (bx, ry), (-bx, ry),
        (-rx, by), (-rx, -by), (-bx, -ry), (bx, -ry),
    ]


def make_circle_profile(r: float, n: int = 12) -> list[tuple[float, float]]:
    return [(r * math.cos(2.0 * math.pi * i / n), r * math.sin(2.0 * math.pi * i / n)) for i in range(n)]


class PolearmCandelabraBuilder:
    """
    Analytical quad-clean CAD & sculpted builder for the V2 189 cm Polearm 5-Candle Gothic Candelabra.
    Coordinate system:
      - Origin (0, 0, 0) = Primary Right-Hand Grip center (Z in [-0.092 .. +0.095 m])
      - Rear Left-Hand Two-Handed Grip zone: Z in [-0.655 .. -0.305 m] (ideal left grip at Z = -0.45 m)
      - Forged Butt-Spike & Counterweight Pommel: Z in [-0.785 .. -0.655 m]
      - Upper Cathedral Fluted Pole + Lantern-Knop Guard + Capital + 5-Candle Crown: Z in [+0.095 .. +1.105 m]
      - 5-Candle Fan spans along +-X with subtle +-Y 3D stagger.
    """

    MAT_IRON = 0
    MAT_LEATHER = 1
    MAT_WAX = 2
    MAT_EMBER = 3

    def __init__(self) -> None:
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.verify()

    def _set_quad(self, v0, v1, v2, v3, uv0, uv1, uv2, uv3, mat_idx: int, smooth: bool = True):
        try:
            f = self.bm.faces.new((v0, v1, v2, v3))
        except ValueError:
            return None
        f.material_index = mat_idx
        f.smooth = smooth
        for lp, uv in zip(f.loops, (uv0, uv1, uv2, uv3)):
            lp[self.uv_layer].uv = uv
        return f

    def _cap_ring(self, ring, center_pos: Vector, flip: bool, mat_idx: int, smooth: bool = False, uv_center=(0.5, 0.5), uv_r=0.12):
        vc = self.bm.verts.new(center_pos)
        n = len(ring)
        for i in range(n):
            a = ring[i]
            b = ring[(i + 1) % n]
            ang0 = 2.0 * math.pi * i / n
            ang1 = 2.0 * math.pi * ((i + 1) % n) / n
            uv0 = (uv_center[0] + uv_r * math.cos(ang0), uv_center[1] + uv_r * math.sin(ang0))
            uv1 = (uv_center[0] + uv_r * math.cos(ang1), uv_center[1] + uv_r * math.sin(ang1))
            verts = (vc, b, a) if flip else (vc, a, b)
            uvs = (uv_center, uv1, uv0) if flip else (uv_center, uv0, uv1)
            try:
                f = self.bm.faces.new(verts)
                f.material_index = mat_idx
                f.smooth = smooth
                for lp, uv in zip(f.loops, uvs):
                    lp[self.uv_layer].uv = uv
            except ValueError:
                pass

    def add_lathe(
        self,
        profile_zr: list[tuple[float, float]],
        n_seg: int,
        mat_idx: int,
        origin: Vector = Vector((0, 0, 0)),
        flute_amp: float = 0.0,
        flute_count: int = 0,
        twist_rad: float = 0.0,
        scallop_fn=None,
        cap_bot: bool = True,
        cap_top: bool = True,
        smooth: bool = True,
        uv_u_scale: float = 1.0,
        uv_v_scale: float = 6.0,
        v_override: list[float] | None = None,
    ) -> None:
        rings = []
        v_coords = []
        arc = 0.0
        z0 = profile_zr[0][0]
        z1 = profile_zr[-1][0]
        dz_tot = max(1e-5, z1 - z0)

        for idx, (z, r) in enumerate(profile_zr):
            if idx > 0:
                pz, pr = profile_zr[idx - 1]
                arc += math.hypot(z - pz, r - pr)
            t_z = (z - z0) / dz_tot
            v_val = v_override[idx] if v_override is not None else arc * uv_v_scale
            v_coords.append(v_val)
            ring = []
            for j in range(n_seg):
                ang = 2.0 * math.pi * j / n_seg
                ang_tw = ang + twist_rad * t_z
                rr = r
                if flute_count > 0 and flute_amp != 0.0:
                    c = math.cos(flute_count * ang_tw)
                    rr += flute_amp * (abs(c) ** 0.75 * (1.0 if c >= 0 else -1.0))
                zz = z
                if scallop_fn is not None:
                    rr, zz = scallop_fn(rr, zz, ang, t_z)
                p = origin + Vector((rr * math.cos(ang), rr * math.sin(ang), zz))
                ring.append(self.bm.verts.new(p))
            rings.append(ring)

        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            va, vb = v_coords[i], v_coords[i + 1]
            for j in range(n_seg):
                jn = (j + 1) % n_seg
                u0 = (j / n_seg) * uv_u_scale
                u1 = ((j + 1) / n_seg) * uv_u_scale
                self._set_quad(r0[j], r0[jn], r1[jn], r1[j], (u0, va), (u1, va), (u1, vb), (u0, vb), mat_idx, smooth)

        if cap_bot and profile_zr[0][1] > 1e-5:
            self._cap_ring(rings[0], origin + Vector((0, 0, profile_zr[0][0])), True, mat_idx, smooth=False)
        if cap_top and profile_zr[-1][1] > 1e-5:
            self._cap_ring(rings[-1], origin + Vector((0, 0, profile_zr[-1][0])), False, mat_idx, smooth=False)

    def add_helical_leather_grip(self, z_bot: float, z_top: float, r_base: float, swell_amp: float, n_wraps: float) -> None:
        """Sculpted 3D helical overlapping leather grip wrap with real raised strap edges."""
        n_gu = 28
        n_gv = max(36, int(round((z_top - z_bot) * 320.0)))
        g_rings = []
        v_scale = max(1.0, (z_top - z_bot) / 0.17)
        for iv in range(n_gv):
            t = iv / (n_gv - 1)
            z = z_bot + (z_top - z_bot) * t
            swell = 1.0 + swell_amp * math.sin(math.pi * t)
            rb = r_base * swell
            end_env = smoothstep(min(t, 1.0 - t) / 0.06)
            ring = []
            for iu in range(n_gu):
                ang = 2.0 * math.pi * iu / n_gu
                phase = (t * n_wraps + ang / (2.0 * math.pi)) % 1.0
                lap = (
                    0.00095 * (1.0 - math.exp(-((phase / 0.18) ** 2)))
                    - 0.00068 * math.exp(-(((phase - 0.05) / 0.07) ** 2))
                )
                rr = rb + lap * end_env
                ring.append(self.bm.verts.new(Vector((rr * math.cos(ang), rr * math.sin(ang), z))))
            g_rings.append(ring)
        for iv in range(n_gv - 1):
            r0, r1 = g_rings[iv], g_rings[iv + 1]
            va = (iv / (n_gv - 1)) * v_scale
            vb = ((iv + 1) / (n_gv - 1)) * v_scale
            for iu in range(n_gu):
                iun = (iu + 1) % n_gu
                self._set_quad(
                    r0[iu], r0[iun], r1[iun], r1[iu],
                    (iu / n_gu, va), ((iu + 1) / n_gu, va), ((iu + 1) / n_gu, vb), (iu / n_gu, vb),
                    self.MAT_LEATHER, True,
                )

    def add_ferrule_collar(self, z_center: float, half_h: float, r_inner: float, r_outer: float, rivets: int = 6) -> None:
        prof = [
            (z_center - half_h * 1.15, r_inner),
            (z_center - half_h * 0.85, r_outer * 0.96),
            (z_center - half_h * 0.35, r_outer),
            (z_center + half_h * 0.35, r_outer),
            (z_center + half_h * 0.85, r_outer * 0.96),
            (z_center + half_h * 1.15, r_inner),
        ]
        self.add_lathe(prof, 16, self.MAT_IRON, cap_bot=False, cap_top=False, smooth=False)
        if rivets > 0:
            self.add_rivet_ring(z_center, r_outer, rivets, rivet_r=0.0023, mat_idx=self.MAT_IRON)

    def add_swept_curve(
        self,
        pts: list[Vector],
        base_profile: list[tuple[float, float]],
        scales: list[float],
        mat_idx: int,
        cap_start: bool = True,
        cap_end: bool = True,
        smooth: bool = True,
        uv_u_scale: float = 1.0,
        uv_v_scale: float = 8.0,
        twist_total: float = 0.0,
    ) -> None:
        m = len(pts)
        n = len(base_profile)
        if m < 2:
            return
        tangents = []
        for i in range(m):
            if i == 0:
                t = pts[1] - pts[0]
            elif i == m - 1:
                t = pts[-1] - pts[-2]
            else:
                t = pts[i + 1] - pts[i - 1]
            tangents.append(t.normalized() if t.length > 1e-8 else Vector((0, 0, 1)))

        t0 = tangents[0]
        ref = Vector((0, 1, 0)) if abs(t0.dot(Vector((0, 1, 0)))) < 0.92 else Vector((1, 0, 0))
        norm = (ref - t0 * ref.dot(t0)).normalized()
        binorm = t0.cross(norm).normalized()

        frames = [(norm, binorm)]
        for i in range(1, m):
            ta, tb = tangents[i - 1], tangents[i]
            rot_q = ta.rotation_difference(tb)
            norm = (rot_q @ norm).normalized()
            norm = (norm - tb * norm.dot(tb)).normalized()
            binorm = tb.cross(norm).normalized()
            frames.append((norm, binorm))

        rings = []
        v_arc = [0.0]
        for i in range(1, m):
            v_arc.append(v_arc[-1] + (pts[i] - pts[i - 1]).length)

        for i in range(m):
            sc = scales[i]
            n_vec, b_vec = frames[i]
            tw = twist_total * (i / max(1, m - 1))
            ct, st = math.cos(tw), math.sin(tw)
            rn = n_vec * ct + b_vec * st
            rb = -n_vec * st + b_vec * ct
            ring = []
            for px, py in base_profile:
                p = pts[i] + rn * (px * sc) + rb * (py * sc)
                ring.append(self.bm.verts.new(p))
            rings.append(ring)

        for i in range(m - 1):
            r0, r1 = rings[i], rings[i + 1]
            va, vb = v_arc[i] * uv_v_scale, v_arc[i + 1] * uv_v_scale
            for j in range(n):
                jn = (j + 1) % n
                u0 = (j / n) * uv_u_scale
                u1 = ((j + 1) / n) * uv_u_scale
                self._set_quad(r0[j], r0[jn], r1[jn], r1[j], (u0, va), (u1, va), (u1, vb), (u0, vb), mat_idx, smooth)

        if cap_start:
            self._cap_ring(rings[0], pts[0], True, mat_idx, smooth=False)
        if cap_end:
            self._cap_ring(rings[-1], pts[-1], False, mat_idx, smooth=False)

    def add_rivet_ring(self, z: float, radius: float, count: int, rivet_r: float = 0.0026, mat_idx: int = 0) -> None:
        for i in range(count):
            ang = 2.0 * math.pi * i / count
            center = Vector((radius * math.cos(ang), radius * math.sin(ang), z))
            nrm = Vector((math.cos(ang), math.sin(ang), 0.0))
            t1 = Vector((-math.sin(ang), math.cos(ang), 0.0))
            t2 = Vector((0.0, 0.0, 1.0))
            base = [
                self.bm.verts.new(center + (t1 * math.cos(2 * math.pi * k / 6) + t2 * math.sin(2 * math.pi * k / 6)) * rivet_r)
                for k in range(6)
            ]
            top = [
                self.bm.verts.new(
                    center + nrm * (rivet_r * 0.72)
                    + (t1 * math.cos(2 * math.pi * k / 6) + t2 * math.sin(2 * math.pi * k / 6)) * (rivet_r * 0.55)
                )
                for k in range(6)
            ]
            for k in range(6):
                kn = (k + 1) % 6
                self._set_quad(base[k], base[kn], top[kn], top[k], (0.1, 0.1), (0.2, 0.1), (0.2, 0.2), (0.1, 0.2), mat_idx, smooth=False)
            self._cap_ring(top, center + nrm * (rivet_r * 0.85), False, mat_idx, smooth=False)

    def add_chain_link(self, center: Vector, tangent: Vector, normal: Vector, length: float = 0.015, width: float = 0.0088, wire_r: float = 0.0018) -> None:
        t = tangent.normalized()
        n = (normal - t * normal.dot(t)).normalized()
        b = t.cross(n).normalized()
        n_loop = 16
        pts = []
        a_half, b_half = length * 0.5, width * 0.5
        for i in range(n_loop):
            th = 2.0 * math.pi * i / n_loop
            ca, sa = math.cos(th), math.sin(th)
            px = a_half * (abs(ca) ** 0.72) * (1.0 if ca >= 0 else -1.0)
            py = b_half * (abs(sa) ** 0.82) * (1.0 if sa >= 0 else -1.0)
            pts.append(center + t * px + n * py)
        prof = make_circle_profile(wire_r, 6)
        rings = []
        for i in range(n_loop):
            lt = (pts[(i + 1) % n_loop] - pts[(i - 1) % n_loop]).normalized()
            ln = b
            lb = lt.cross(ln).normalized()
            rings.append([self.bm.verts.new(pts[i] + ln * px + lb * py) for px, py in prof])
        for i in range(n_loop):
            r0, r1 = rings[i], rings[(i + 1) % n_loop]
            for j in range(len(prof)):
                jn = (j + 1) % len(prof)
                self._set_quad(r0[j], r0[jn], r1[jn], r1[j], (j / 6.0, i / 16.0), ((j + 1) / 6.0, i / 16.0), ((j + 1) / 6.0, (i + 1) / 16.0), (j / 6.0, (i + 1) / 16.0), self.MAT_IRON, True)

    def add_catenary_chain(self, p_start: Vector, p_end: Vector, sag: float = 0.032, n_links: int = 11) -> None:
        for i in range(n_links):
            t = (i + 0.5) / n_links
            p = p_start.lerp(p_end, t) - Vector((0, 0, sag * 4.0 * t * (1.0 - t)))
            ta = max(0.0, t - 0.04)
            tb = min(1.0, t + 0.04)
            p_a = p_start.lerp(p_end, ta) - Vector((0, 0, sag * 4.0 * ta * (1.0 - ta)))
            p_b = p_start.lerp(p_end, tb) - Vector((0, 0, sag * 4.0 * tb * (1.0 - tb)))
            tang = (p_b - p_a).normalized()
            ref_n = Vector((0, 1, 0)) if (i % 2 == 0) else Vector((0, 0, 1)).cross(tang).cross(tang)
            if ref_n.length < 1e-4:
                ref_n = Vector((1, 0, 0))
            self.add_chain_link(p, tang, ref_n.normalized())

    def add_bobeche_drip_pan(self, center: Vector, outer_r: float = 0.035, petals: int = 10, add_drop_finial: bool = True) -> None:
        prof = [
            (-0.018, 0.0088),
            (-0.014, 0.0144),
            (-0.009, 0.0114),
            (-0.005, 0.0200),
            (-0.002, outer_r * 0.72),
            ( 0.002, outer_r * 0.94),
            ( 0.006, outer_r),
            ( 0.0085, outer_r * 0.97),
            ( 0.0055, outer_r * 0.85),
            ( 0.0010, outer_r * 0.62),
            (-0.0010, 0.0124),
        ]

        def scallop(r, z, ang, tz):
            if 0.35 < tz < 0.88:
                w = math.sin(clamp((tz - 0.35) / 0.53, 0.0, 1.0) * math.pi)
                p_wave = 0.5 + 0.5 * math.cos(petals * ang)
                r += outer_r * 0.095 * w * (p_wave ** 1.4)
                z += 0.0028 * w * p_wave
            return r, z

        self.add_lathe(prof, petals * 3, self.MAT_IRON, origin=center, scallop_fn=scallop, cap_bot=True, cap_top=True, smooth=True)

        for k in range(6):
            ang = 2.0 * math.pi * k / 6.0
            rad_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            base_c = center + rad_dir * (outer_r * 0.62) + Vector((0, 0, 0.002))
            p_pts = [
                base_c,
                base_c + rad_dir * 0.004 + Vector((0, 0, 0.007)),
                base_c + rad_dir * 0.001 + Vector((0, 0, 0.014)),
            ]
            self.add_swept_curve(p_pts, make_beveled_square_profile(0.0024, 0.0014), [1.0, 0.82, 0.18], self.MAT_IRON, True, True, False)

        if add_drop_finial:
            drop_prof = [
                (-0.045, 0.0006),
                (-0.037, 0.0048),
                (-0.032, 0.0070),
                (-0.025, 0.0044),
                (-0.021, 0.0094),
                (-0.017, 0.0088),
            ]
            self.add_lathe(drop_prof, 8, self.MAT_IRON, origin=center, cap_bot=True, cap_top=False, smooth=False)

    def add_sculpted_candle(
        self,
        pan_center: Vector,
        pan_outer_r: float,
        height: float,
        radius: float,
        lean_x_deg: float,
        lean_y_deg: float,
        seed: int,
    ) -> tuple[Vector, Vector]:
        rng = random.Random(seed)
        rot_m = Euler((math.radians(lean_y_deg), math.radians(lean_x_deg), 0.0), "XYZ").to_matrix()
        up_dir = (rot_m @ Vector((0, 0, 1))).normalized()
        base_origin = pan_center + Vector((0, 0, 0.0015))

        n_seg = 32
        pool_prof = [
            (0.0005, pan_outer_r * 0.72),
            (0.0042, pan_outer_r * 0.78),
            (0.0062, pan_outer_r * 0.66),
            (0.0090, radius * 1.16),
            (0.0145, radius * 1.03),
        ]

        def pool_wobble(r, z, ang, tz):
            wob = 1.0 + 0.09 * math.sin(3 * ang + seed) + 0.06 * math.cos(5 * ang - seed * 0.7)
            return r * wob, z + 0.0012 * math.sin(4 * ang + seed) * (1.0 - tz)

        self.add_lathe(pool_prof, n_seg, self.MAT_WAX, origin=pan_center, scallop_fn=pool_wobble, cap_bot=False, cap_top=False, smooth=True, v_override=[0.02, 0.06, 0.11, 0.16, 0.22])

        n_u, n_v = 32, 26
        slump_phase = rng.uniform(0.0, 2.0 * math.pi)
        slump_amp = rng.uniform(0.0075, 0.0125)
        crater_depth = rng.uniform(0.010, 0.014)

        rings, v_uvs = [], []
        for iv in range(n_v):
            ring = []
            if iv <= 19:
                t = iv / 19.0
                v_uvs.append(0.08 + 0.88 * t)
                for iu in range(n_u):
                    ang = 2.0 * math.pi * iu / n_u
                    rim_mod = (
                        -slump_amp * (0.5 + 0.5 * math.cos(ang - slump_phase)) ** 1.6
                        + 0.0032 * math.sin(3 * ang + seed)
                        + 0.0018 * math.cos(5 * ang - seed)
                    )
                    z_loc = t * (height + rim_mod)
                    flare_bot = 1.0 + 0.13 * math.exp(-((t / 0.14) ** 2))
                    lip_swell = 1.0 + 0.045 * math.exp(-(((t - 0.96) / 0.07) ** 2))
                    surf_wave = 1.0 + 0.032 * math.sin(4 * ang + t * 5.0 + seed) + 0.022 * math.cos(7 * ang - t * 3.0)
                    r_loc = radius * (1.0 - 0.07 * t) * flare_bot * lip_swell * surf_wave
                    ring.append(self.bm.verts.new(base_origin + rot_m @ Vector((r_loc * math.cos(ang), r_loc * math.sin(ang), z_loc))))
            else:
                tc = (iv - 19) / float(n_v - 20)
                v_uvs.append(0.96 + 0.038 * tc)
                for iu in range(n_u):
                    ang = 2.0 * math.pi * iu / n_u
                    rim_mod = (
                        -slump_amp * (0.5 + 0.5 * math.cos(ang - slump_phase)) ** 1.6
                        + 0.0032 * math.sin(3 * ang + seed)
                        + 0.0018 * math.cos(5 * ang - seed)
                    )
                    h_rim = height + rim_mod
                    r_loc = (radius * 0.93 * 1.045) * (1.0 - 0.90 * (tc ** 0.85))
                    bowl_drop = crater_depth * (smoothstep(tc) ** 1.15)
                    z_loc = (h_rim * (1.0 - 0.55 * tc) + (height - slump_amp * 0.5) * (0.55 * tc)) - bowl_drop
                    ring.append(self.bm.verts.new(base_origin + rot_m @ Vector((r_loc * math.cos(ang), r_loc * math.sin(ang), z_loc))))
            rings.append(ring)

        for iv in range(n_v - 1):
            r0, r1 = rings[iv], rings[iv + 1]
            va, vb = v_uvs[iv], v_uvs[iv + 1]
            for iu in range(n_u):
                iun = (iu + 1) % n_u
                self._set_quad(r0[iu], r0[iun], r1[iun], r1[iu], (iu / n_u, va), ((iu + 1) / n_u, va), ((iu + 1) / n_u, vb), (iu / n_u, vb), self.MAT_WAX, True)

        pool_center_loc = Vector((0, 0, height - slump_amp * 0.5 - crater_depth - 0.001))
        self._cap_ring(rings[-1], base_origin + rot_m @ pool_center_loc, False, self.MAT_WAX, smooth=True, uv_center=(0.5, 0.99), uv_r=0.02)

        for d in range(rng.randint(5, 7)):
            ang = slump_phase + rng.uniform(-1.6, 1.6) if d < 3 else rng.uniform(0.0, 2.0 * math.pi)
            rim_mod = -slump_amp * (0.5 + 0.5 * math.cos(ang - slump_phase)) ** 1.6 + 0.0032 * math.sin(3 * ang + seed)
            z_start = height + rim_mod - 0.003
            z_end = max(0.012, z_start - height * rng.uniform(0.28, 0.86))
            drip_r = rng.uniform(0.0022, 0.0038)
            ang_drift = rng.uniform(-0.18, 0.18)
            d_pts, d_scl = [], []
            for k in range(12):
                tk = k / 11.0
                zk = z_start * (1.0 - tk) + z_end * tk
                ak = ang + ang_drift * math.sin(tk * math.pi * 1.4)
                t_norm = clamp(zk / max(1e-4, height), 0.0, 1.0)
                r_col = radius * (1.0 - 0.07 * t_norm) * (1.0 + 0.13 * math.exp(-((t_norm / 0.14) ** 2)))
                bead = 1.0 + 0.52 * math.exp(-(((tk - 0.88) / 0.14) ** 2))
                tip_taper = smoothstep((1.0 - tk) / 0.12) if tk > 0.88 else (0.55 + 0.45 * smoothstep(tk / 0.15))
                sc = max(0.18, bead * tip_taper)
                p_loc = Vector(((r_col + drip_r * 0.42 * sc) * math.cos(ak), (r_col + drip_r * 0.42 * sc) * math.sin(ak), zk))
                d_pts.append(base_origin + rot_m @ p_loc)
                d_scl.append(sc)
            self.add_swept_curve(d_pts, make_circle_profile(drip_r, 8), d_scl, self.MAT_WAX, True, True, True, uv_v_scale=3.0)

        n_over = rng.randint(2, 3)
        for ov in range(n_over):
            ang = slump_phase + ov * (2.0 * math.pi / n_over) + rng.uniform(-0.4, 0.4)
            rd = Vector((math.cos(ang), math.sin(ang), 0.0))
            hang_len = rng.uniform(0.018, 0.036)
            wr = rng.uniform(0.0024, 0.0036)
            p0 = pan_center + rd * (pan_outer_r * 0.72) + Vector((0, 0, 0.0055))
            p1 = pan_center + rd * (pan_outer_r * 1.04) + Vector((0, 0, 0.0075))
            p2 = pan_center + rd * (pan_outer_r * 1.08) + Vector((0, 0, -hang_len * 0.35))
            p3 = pan_center + rd * (pan_outer_r * 1.03) + Vector((0, 0, -hang_len))
            ov_pts = [cubic_bezier(p0, p1, p2, p3, k / 10.0) for k in range(11)]
            ov_scl = [0.75 + 0.25 * math.sin(math.pi * k / 10.0) + (0.35 if k == 9 else 0.0) for k in range(11)]
            ov_scl[-1] = 0.22
            self.add_swept_curve(ov_pts, make_circle_profile(wr, 8), ov_scl, self.MAT_WAX, True, True, True, uv_v_scale=3.0)

        wick_len = crater_depth + rng.uniform(0.0165, 0.0205)
        bend_ang = rng.uniform(0.0, 2.0 * math.pi)
        bend_dir = Vector((math.cos(bend_ang), math.sin(bend_ang), 0.0))
        w_base = base_origin + rot_m @ (pool_center_loc - Vector((0, 0, 0.002)))
        w_pts = []
        for k in range(8):
            tk = k / 7.0
            w_pts.append(w_base + rot_m @ (Vector((0, 0, tk * wick_len)) + bend_dir * (0.0042 * (tk ** 2.0))))
        self.add_swept_curve(w_pts[:6], make_circle_profile(0.0018, 6), [1.20, 1.08, 1.02, 0.96, 0.92, 0.90], self.MAT_IRON, False, True, True)
        self.add_swept_curve(w_pts[5:], make_circle_profile(0.0022, 8), [0.95, 1.32, 0.72], self.MAT_EMBER, True, True, True)
        return w_pts[-1], up_dir

    def build_polearm_candelabra(self) -> tuple[bpy.types.Object, list[dict]]:
        """Assemble the 189 cm V2 Polearm 5-Candle Gothic Candelabra centered at primary right-hand grip Z=0."""
        # ── 1. Weighted Gothic Polearm Butt-Spike & Counterweight Pommel (Z = -0.785 .. -0.650 m) ──
        butt_prof = [
            (-0.785, 0.0005),
            (-0.742, 0.0085),
            (-0.715, 0.0155),
            (-0.702, 0.0210),
            (-0.684, 0.0220),
            (-0.670, 0.0175),
            (-0.658, 0.0218),
            (-0.650, 0.0150),
        ]
        self.add_lathe(butt_prof, 8, self.MAT_IRON, cap_bot=True, cap_top=True, smooth=False)
        self.add_rivet_ring(-0.658, 0.0218, 8, rivet_r=0.0023, mat_idx=self.MAT_IRON)

        # 6 Forged Gothic Counterweight Flanges around the butt-cap (Z = -0.720 .. -0.670)
        for i in range(6):
            ang = 2.0 * math.pi * i / 6.0
            rd = Vector((math.cos(ang), math.sin(ang), 0.0))
            pts = [
                rd * 0.012 + Vector((0, 0, -0.724)),
                rd * 0.026 + Vector((0, 0, -0.706)),
                rd * 0.028 + Vector((0, 0, -0.690)),
                rd * 0.021 + Vector((0, 0, -0.676)),
                rd * 0.014 + Vector((0, 0, -0.666)),
            ]
            self.add_swept_curve(pts, make_beveled_square_profile(0.0036, 0.0026), [0.50, 1.0, 1.15, 0.85, 0.45], self.MAT_IRON, True, True, False)

        # ── 2. Extended Rear Left-Hand Two-Handed Leather Grip Zone (Z = -0.652 .. -0.302 m, 35 cm!) ──
        # Ideal left-hand anchor during Two-Handed Charge Thrust: Z = -0.45 m (45 cm behind right hand!)
        self.add_helical_leather_grip(z_bot=-0.652, z_top=-0.302, r_base=0.0124, swell_amp=0.045, n_wraps=15.0)
        self.add_ferrule_collar(z_center=-0.300, half_h=0.011, r_inner=0.0122, r_outer=0.0195, rivets=6)

        # ── 3. Lower Spiral-Fluted Polearm Shaft Segment (Z = -0.300 .. -0.092 m, 20.8 cm) ──
        low_shaft_prof = [(-0.300 + 0.208 * (k / 24.0), 0.0122 + 0.0004 * math.sin(math.pi * k / 24.0)) for k in range(25)]
        self.add_lathe(
            low_shaft_prof, 32, self.MAT_IRON,
            flute_amp=0.0017, flute_count=6, twist_rad=math.radians(150.0),
            cap_bot=False, cap_top=False, smooth=True,
        )
        self.add_ferrule_collar(z_center=-0.196, half_h=0.010, r_inner=0.0122, r_outer=0.0190, rivets=6)

        # Lower right-hand bolster ferrule (locks right pinky firmly into primary grip!)
        self.add_ferrule_collar(z_center=-0.094, half_h=0.011, r_inner=0.0122, r_outer=0.0202, rivets=8)

        # ── 4. Primary Right-Hand Helical Leather Grip (Z = -0.092 .. +0.095 m, 18.7 cm) ──
        # Radius = 1.18..1.24 cm (diameter ~2.46 cm — matched millimeter-flush to real animated 68/74/52 deg fist bore!)
        self.add_helical_leather_grip(z_bot=-0.092, z_top=+0.095, r_base=0.0118, swell_amp=0.045, n_wraps=8.5)

        # ── 5. Upper Bolster & 8-Rib Gothic Lantern-Knop Handguard (Z = +0.092 .. +0.205 m) ──
        knop_prof = [
            (0.092, 0.0124),
            (0.098, 0.0208),
            (0.105, 0.0225),
            (0.112, 0.0272),
            (0.118, 0.0258),
            (0.124, 0.0168),
            (0.138, 0.0195),
            (0.155, 0.0225),
            (0.172, 0.0195),
            (0.186, 0.0165),
            (0.194, 0.0235),
            (0.204, 0.0150),
        ]
        self.add_lathe(knop_prof, 16, self.MAT_IRON, cap_bot=True, cap_top=True, smooth=False)
        self.add_rivet_ring(0.102, 0.0220, 8, rivet_r=0.0022, mat_idx=self.MAT_IRON)

        for i in range(8):
            ang = 2.0 * math.pi * i / 8.0
            rd = Vector((math.cos(ang), math.sin(ang), 0.0))
            p0 = rd * 0.0180 + Vector((0, 0, 0.118))
            p1 = rd * 0.0365 + Vector((0, 0, 0.138))
            p2 = rd * 0.0365 + Vector((0, 0, 0.172))
            p3 = rd * 0.0180 + Vector((0, 0, 0.192))
            rib_pts = [cubic_bezier(p0, p1, p2, p3, k / 10.0) for k in range(11)]
            rib_scl = [0.85 + 0.35 * math.sin(math.pi * k / 10.0) for k in range(11)]
            self.add_swept_curve(rib_pts, make_beveled_square_profile(0.0035, 0.0027), rib_scl, self.MAT_IRON, True, True, False)
        self.add_rivet_ring(0.155, 0.0355, 8, rivet_r=0.0032, mat_idx=self.MAT_IRON)

        # ── 6. Extended Upper Spiral-Fluted Cathedral Polearm Shaft (Z = +0.200 .. +0.625 m, 42.5 cm!) ──
        up_shaft_prof = [
            (0.200 + 0.425 * (k / 40.0), 0.0132 + 0.0032 * (k / 40.0))
            for k in range(41)
        ]
        self.add_lathe(
            up_shaft_prof, 32, self.MAT_IRON,
            flute_amp=0.0023, flute_count=6, twist_rad=math.radians(290.0),
            cap_bot=False, cap_top=False, smooth=True,
        )
        # 2 Forged Polearm Reinforcement Collars dividing the long upper pole cleanly into thirds
        self.add_ferrule_collar(z_center=0.342, half_h=0.012, r_inner=0.0155, r_outer=0.0230, rivets=6)
        self.add_ferrule_collar(z_center=0.486, half_h=0.013, r_inner=0.0164, r_outer=0.0242, rivets=8)

        # ── 7. Corbelled Octagonal Gothic Capital + Polearm Thrusting Guard Spurs (Z = +0.620 .. +0.710 m) ──
        z_crown_base = 0.620  # Shifted +0.290 m higher than V1 to give true commanding polearm reach!
        dz = z_crown_base - 0.330

        calyx_prof = [
            (0.330 + dz, 0.0172),
            (0.338 + dz, 0.0258),
            (0.348 + dz, 0.0226),
            (0.362 + dz, 0.0305),
            (0.376 + dz, 0.0378),
            (0.388 + dz, 0.0415),
            (0.397 + dz, 0.0362),
            (0.401 + dz, 0.0215),
        ]

        def calyx_cusps(r, z, ang, tz):
            if tz > 0.52:
                w = smoothstep((tz - 0.52) / 0.38)
                c8 = 0.5 + 0.5 * math.cos(8 * ang)
                r += 0.0050 * w * (c8 ** 1.6)
                z += 0.0042 * w * (c8 ** 1.4)
            return r, z

        self.add_lathe(calyx_prof, 32, self.MAT_IRON, scallop_fn=calyx_cusps, cap_bot=False, cap_top=True, smooth=True)
        self.add_rivet_ring(0.364 + dz, 0.0318, 8, rivet_r=0.0028, mat_idx=self.MAT_IRON)

        # Polearm Halberd-Style Thrusting Cross-Spurs just below the capital (Z = 0.618..0.665 m)
        for sgn in (-1.0, +1.0):
            spur_pts = [
                Vector((sgn * 0.022, 0.0, 0.630)),
                Vector((sgn * 0.056, 0.0, 0.624)),
                Vector((sgn * 0.084, 0.0, 0.640)),
                Vector((sgn * 0.098, 0.0, 0.664)),
            ]
            self.add_swept_curve(spur_pts, make_beveled_square_profile(0.0062, 0.0038), [1.10, 0.95, 0.55, 0.14], self.MAT_IRON, True, True, False)

        # ── 8. 5-Branch Forged Wrought-Iron Cathedral Candelabra Crown (Z = 0.680 .. 1.115 m) ──
        # Slightly bolder scale (~1.05x vs V1 local -> matches V1's 1.06x world presence at hero_scale=1.0!)
        stations = [
            # (idx, pan_pos, outer_r, candle_h, candle_r, lean_x, lean_y, seed)
            (1, Vector((-0.198, -0.022, 0.422 + dz)), 0.0345, 0.128, 0.0145, -3.0, +1.8, 5101),
            (2, Vector((-0.108, +0.024, 0.460 + dz)), 0.0365, 0.166, 0.0158, -1.6, -1.8, 5202),
            (3, Vector(( 0.000,  0.000, 0.496 + dz)), 0.0410, 0.210, 0.0180, +0.7, +0.9, 5303),
            (4, Vector((+0.108, +0.024, 0.460 + dz)), 0.0365, 0.148, 0.0154, +2.2, -1.4, 5404),
            (5, Vector((+0.198, -0.022, 0.422 + dz)), 0.0345, 0.114, 0.0142, +3.6, +2.1, 5505),
        ]

        # Center Sovereign Pedestal (#3)
        ctr_prof = [
            (0.394 + dz, 0.0205),
            (0.410 + dz, 0.0142),
            (0.434 + dz, 0.0165),
            (0.443 + dz, 0.0228),
            (0.451 + dz, 0.0156),
            (0.472 + dz, 0.0136),
            (0.482 + dz, 0.0188),
        ]
        self.add_lathe(ctr_prof, 16, self.MAT_IRON, flute_amp=0.0015, flute_count=8, cap_bot=False, cap_top=False, smooth=True)

        arm_prof = make_beveled_square_profile(0.0072, 0.0056)
        brace_prof = make_beveled_square_profile(0.0046, 0.0038)
        scroll_prof = make_beveled_square_profile(0.0042, 0.0034)

        for sgn in (-1.0, +1.0):
            # Inner S-scroll arm (#2, #4)
            in_end = Vector((sgn * 0.108, +0.024, 0.444 + dz))
            p0 = Vector((sgn * 0.024, +0.004, 0.362 + dz))
            p1 = Vector((sgn * 0.094, +0.017, 0.346 + dz))
            p2 = Vector((sgn * 0.120, +0.028, 0.404 + dz))
            p3 = in_end
            in_pts = [cubic_bezier(p0, p1, p2, p3, k / 22.0) for k in range(23)]
            in_scl = [1.18 - 0.34 * (k / 22.0) + 0.10 * math.sin(math.pi * k / 22.0) for k in range(23)]
            self.add_swept_curve(in_pts, arm_prof, in_scl, self.MAT_IRON, True, True, False)

            # Inner gothic C-volute spiral
            v0 = Vector((sgn * 0.038, +0.008, 0.386 + dz))
            v1 = Vector((sgn * 0.072, +0.015, 0.422 + dz))
            v2 = Vector((sgn * 0.092, +0.019, 0.386 + dz))
            v3 = Vector((sgn * 0.072, +0.015, 0.370 + dz))
            vol_pts = [cubic_bezier(v0, v1, v2, v3, k / 16.0) for k in range(17)]
            self.add_swept_curve(vol_pts, scroll_prof, [0.95 - 0.50 * (k / 16.0) for k in range(17)], self.MAT_IRON, True, True, False)

            # Outer sweeping cathedral wing arm (#1, #5)
            out_end = Vector((sgn * 0.198, -0.022, 0.406 + dz))
            q0 = Vector((sgn * 0.022, -0.004, 0.346 + dz))
            q1 = Vector((sgn * 0.112, -0.015, 0.306 + dz))
            q2 = Vector((sgn * 0.206, -0.025, 0.352 + dz))
            q3 = out_end
            out_pts = [cubic_bezier(q0, q1, q2, q3, k / 26.0) for k in range(27)]
            out_scl = [1.22 - 0.38 * (k / 26.0) + 0.08 * math.sin(math.pi * k / 26.0) for k in range(27)]
            self.add_swept_curve(out_pts, arm_prof, out_scl, self.MAT_IRON, True, True, False)

            # Pointed Gothic Trefoil Arch Strut
            in_weld_a = cubic_bezier(p0, p1, p2, p3, 0.58)
            b0 = Vector((sgn * 0.016, +0.003, 0.438 + dz))
            b1 = Vector((sgn * 0.056, +0.012, 0.442 + dz))
            b2 = Vector((sgn * 0.088, +0.019, 0.418 + dz))
            br1_pts = [cubic_bezier(b0, b1, b2, in_weld_a, k / 14.0) for k in range(15)]
            self.add_swept_curve(br1_pts, brace_prof, [0.92] * 15, self.MAT_IRON, True, True, False)

            # Secondary outer Gothic arch truss
            in_weld_b = cubic_bezier(p0, p1, p2, p3, 0.45)
            out_weld_b = cubic_bezier(q0, q1, q2, q3, 0.72)
            c1 = in_weld_b.lerp(out_weld_b, 0.35) + Vector((0.0, 0.0, 0.026))
            c2 = in_weld_b.lerp(out_weld_b, 0.72) + Vector((0.0, 0.0, 0.018))
            br2_pts = [cubic_bezier(in_weld_b, c1, c2, out_weld_b, k / 14.0) for k in range(15)]
            self.add_swept_curve(br2_pts, brace_prof, [0.88] * 15, self.MAT_IRON, True, True, False)

            # Lower spiral volute
            sp_anchor = cubic_bezier(q0, q1, q2, q3, 0.46)
            s1 = sp_anchor + Vector((sgn * 0.026, -0.003, 0.024))
            s2 = sp_anchor + Vector((sgn * 0.013, -0.002, 0.038))
            s3 = sp_anchor + Vector((-sgn * 0.006, 0.000, 0.026))
            sp_pts = [cubic_bezier(sp_anchor, s1, s2, s3, k / 14.0) for k in range(15)]
            self.add_swept_curve(sp_pts, scroll_prof, [0.90 - 0.45 * (k / 14.0) for k in range(15)], self.MAT_IRON, True, True, False)

            # Draped 3D catenary iron link chain
            ch_a = Vector((sgn * 0.108, +0.024, 0.442 + dz))
            ch_b = Vector((sgn * 0.196, -0.021, 0.406 + dz))
            self.add_catenary_chain(ch_a, ch_b, sag=0.032, n_links=11)

        # ── 9. 5 Scalloped Bobeches + 5 Sculpted Dripping Candles + Charred Wicks ──
        sockets = []
        for idx, pan_pos, outer_r, c_h, c_r, lx, ly, seed in stations:
            self.add_bobeche_drip_pan(pan_pos, outer_r=outer_r, petals=(12 if idx == 3 else 10), add_drop_finial=(idx != 3))
            wick_tip, up_dir = self.add_sculpted_candle(pan_pos, outer_r, c_h, c_r, lx, ly, seed)
            sockets.append({
                "name": f"candle_wick_{idx}",
                "index": idx,
                "prop_blender_m": [round(wick_tip.x, 5), round(wick_tip.y, 5), round(wick_tip.z, 5)],
                "prop_up_blender": [round(up_dir.x, 5), round(up_dir.y, 5), round(up_dir.z, 5)],
                "prop_ue_cm": [round(wick_tip.x * 100.0, 3), round(-wick_tip.y * 100.0, 3), round(wick_tip.z * 100.0, 3)],
                "prop_up_ue": [round(up_dir.x, 5), round(-up_dir.y, 5), round(up_dir.z, 5)],
            })

        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new("SM_CandleHusk_Candelabra")
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.update()

        obj = bpy.data.objects.new("SM_CandleHusk_Candelabra", mesh)
        bpy.context.collection.objects.link(obj)
        return obj, sockets


def build_pbr_mat(name: str, bc_p: Path | None, n_p: Path | None, orm_p: Path | None, normal_str: float = 1.15, emissive_col=None, emissive_str: float = 0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if emissive_col is not None and bc_p is None:
        bsdf.inputs["Base Color"].default_value = (0.18, 0.06, 0.02, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
        bsdf.inputs["Emission Color"].default_value = (*emissive_col, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emissive_str
        return mat

    def load_img(p: Path, cs: str):
        img = bpy.data.images.load(str(p), check_existing=True)
        img.colorspace_settings.name = cs
        return img

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_img(bc_p, "sRGB")
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_img(orm_p, "Non-Color")
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_img(n_p, "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = normal_str
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if "TallowWax" in name and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.35
        bsdf.inputs["Subsurface Scale"].default_value = 0.012
    return mat


def create_candelabra_materials() -> list:
    return [
        build_pbr_mat(
            "M_CandleHusk_CandelabraIron",
            TEX_DIR / "T_CandleHusk_CandelabraIron_BC.png",
            TEX_DIR / "T_CandleHusk_CandelabraIron_N.png",
            TEX_DIR / "T_CandleHusk_CandelabraIron_ORM.png",
            normal_str=1.25,
        ),
        build_pbr_mat(
            "M_CandleHusk_GripLeather",
            TEX_DIR / "T_CandleHusk_GripLeather_BC.png",
            TEX_DIR / "T_CandleHusk_GripLeather_N.png",
            TEX_DIR / "T_CandleHusk_GripLeather_ORM.png",
            normal_str=1.20,
        ),
        build_pbr_mat(
            "M_CandleHusk_TallowWax",
            TEX_DIR / "T_CandleHusk_TallowWax_BC.png",
            TEX_DIR / "T_CandleHusk_TallowWax_N.png",
            TEX_DIR / "T_CandleHusk_TallowWax_ORM.png",
            normal_str=1.15,
        ),
        build_pbr_mat(
            "M_CandleHusk_WickEmber",
            None, None, None,
            emissive_col=(1.0, 0.42, 0.06),
            emissive_str=14.0,
        ),
    ]


def setup_cycles_studio(scene, bg_col=(0.055, 0.062, 0.075), samples=28, res=900):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_World")
    scene.world.use_nodes = True
    wn = scene.world.node_tree.nodes
    wl = scene.world.node_tree.links
    wn.clear()
    wout = wn.new("ShaderNodeOutputWorld")
    wbg = wn.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (*bg_col, 1.0)
    wbg.inputs["Strength"].default_value = 0.85
    wl.new(wbg.outputs["Background"], wout.inputs["Surface"])


def add_area_light(name, loc, tgt, energy, size, col):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.size = size
    ld.color = col
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()
    return lo


def add_candle_preview_lights(sockets_world: list[tuple[Vector, Vector]]):
    objs = []
    for idx, (wp, up) in enumerate(sockets_world):
        ld = bpy.data.lights.new(f"QA_FlameGlow_{idx}", type="POINT")
        ld.energy = 2.8 if idx == 2 else 1.9
        ld.shadow_soft_size = 0.018
        ld.color = (1.0, 0.56, 0.16)
        lo = bpy.data.objects.new(f"QA_FlameGlow_{idx}", ld)
        bpy.context.collection.objects.link(lo)
        lo.location = wp + up * 0.028
        objs.append(lo)
    return objs


def export_fbx_subset(arm, objs_to_export, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    if arm is not None:
        arm.select_set(True)
    for o in objs_to_export:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm if arm is not None else objs_to_export[0]
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types=({"ARMATURE", "MESH"} if arm is not None else {"MESH"}),
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        armature_nodetype="NULL",
        mesh_smooth_type="FACE",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
        use_tspace=True,
        colors_type="SRGB",
    )
    print(f"[Export] {out_path.name} ({out_path.stat().st_size / 1024:.1f} KB, meshes={len(objs_to_export)})", flush=True)


def export_static_fbx(obj, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_viewport = False
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
        use_tspace=True,
        colors_type="SRGB",
    )
    print(f"[Export] {out_path.name} ({out_path.stat().st_size / 1024:.1f} KB, verts={len(obj.data.vertices)})", flush=True)


def normalize_weights(pairs, max_influences=4):
    acc = {}
    for bn, w in pairs:
        if w > 1e-6:
            acc[bn] = acc.get(bn, 0.0) + float(w)
    items = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:max_influences]
    tot = sum(w for _, w in items)
    if tot <= 1e-8:
        return [("pelvis", 1.0)]
    return [(bn, w / tot) for bn, w in items]


def apply_corpse_skirt_weights(skirt_obj, bones):
    pel_y = bones["pelvis"][0].y

    def w_skirt_corpse(side):
        th_b, ca_b = f"thigh_{side}", f"calf_{side}"

        def _fn(pt):
            x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
            if z > 0.942:
                return [("pelvis", 1.0)]
            az_abs = abs(math.atan2(x, -(y - pel_y)))
            az_leg = 0.78 + 0.22 * quintic_smooth((az_abs - 0.06) / 0.30)
            if z > 0.74:
                w_th = 0.97 * quintic_smooth((0.942 - z) / 0.202) * az_leg
                return [("pelvis", 1.0 - w_th), (th_b, w_th)]
            elif z > 0.52:
                w_th = 0.97 * az_leg
                return [("pelvis", 1.0 - w_th), (th_b, w_th)]
            else:
                t_ca = smoothstep((0.52 - z) / 0.24)
                w_leg = 0.97 * az_leg
                return [("pelvis", 1.0 - w_leg), (th_b, w_leg * (1.0 - 0.78 * t_ca)), (ca_b, w_leg * 0.78 * t_ca)]

        return _fn

    bm_cf = bmesh.new()
    bm_cf.from_mesh(skirt_obj.data)
    dvert_lay = bm_cf.verts.layers.deform.verify()
    vg_map = {vg.name: vg.index for vg in skirt_obj.vertex_groups}

    def get_vg(bn):
        if bn not in vg_map:
            vg_map[bn] = skirt_obj.vertex_groups.new(name=bn).index
        return vg_map[bn]

    mw_sk = skirt_obj.matrix_world
    for v in bm_cf.verts:
        pw = mw_sk @ v.co
        side = "l" if pw.x >= 0.0 else "r"
        wl = normalize_weights(w_skirt_corpse(side)(pw[:]), max_influences=4)
        dv = v[dvert_lay]
        dv.clear()
        for bn, w in wl:
            dv[get_vg(bn)] = w
    bm_cf.to_mesh(skirt_obj.data)
    bm_cf.free()
    skirt_obj.data.update()


def solve_real_animated_fist_grip(arm, body_obj) -> tuple[Vector, Vector, Vector, dict]:
    """
    Solve the EXACT closed-fist grip tunnel (grip_center, shaft_axis, palm_normal) directly from
    CandleHusk's REAL animated fist pose (A_LanternHusk_Idle f15, which shares the exact identical
    68/74/52 deg 4-finger & 43/42 deg thumb fist curl across all 8 state-machine animations!),
    then map (grip_center, shaft_axis, palm_normal) back into Rest Pose via weapon_r inverse!
    Leaves Mesh_Body 100% UNMODIFIED (zero double-curl, zero knuckle distortion, 100% bone-pivot lock!).
    """
    apply_anim_frame_world(arm, ANIM_DIR / "A_LanternHusk_Idle.fbx", 15)

    def ph(bn: str) -> Vector:
        return arm.matrix_world @ arm.pose.bones[bn].head

    def pt(bn: str) -> Vector:
        return arm.matrix_world @ arm.pose.bones[bn].tail

    loop_centers = {
        fn: (ph(f"{fn}_01_r") + ph(f"{fn}_02_r") + ph(f"{fn}_03_r") + pt(f"{fn}_03_r")) * 0.25
        for fn in ("index", "middle", "ring", "pinky")
    }
    p_wrist = ph("hand_r")
    p_mid1 = ph("middle_01_r")
    hand_down_p = (p_mid1 - p_wrist).normalized()
    knuckle_ax_p = (loop_centers["index"] - loop_centers["pinky"]).normalized()
    # Slight +7 deg ergonomic spearman tilt toward -hand_down so Idle holds the 5-candle crown proudly elevated
    # while keeping all 4 fingers + thumb 100% flush around the 2.46 cm leather grip!
    ax_p = (knuckle_ax_p * math.cos(math.radians(7.0)) - hand_down_p * math.sin(math.radians(7.0))).normalized()
    palm_p = hand_down_p.cross(ax_p).normalized()
    if (ph("thumb_02_r") - p_mid1).dot(palm_p) < 0:
        palm_p = -palm_p

    gp_core_p = (
        loop_centers["index"] * 0.30
        + loop_centers["middle"] * 0.35
        + loop_centers["ring"] * 0.25
        + loop_centers["pinky"] * 0.10
    )

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = body_obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    vg_names = {vg.index: vg.name for vg in body_obj.vertex_groups}
    hand_ids = {
        i for i, nm in vg_names.items()
        if nm.endswith("_r") and any(k in nm for k in ("hand", "thumb", "index", "middle", "ring", "pinky"))
    }
    mw = body_obj.matrix_world
    skin_pts = []
    for v_orig, v_ev in zip(body_obj.data.vertices, eval_mesh.vertices):
        bg = max(v_orig.groups, key=lambda g: g.weight, default=None)
        if bg and bg.group in hand_ids and bg.weight > 0.35:
            skin_pts.append((mw @ v_ev.co, vg_names[bg.group].split("_")[0]))
    eval_obj.to_mesh_clear()

    # Local +-10 mm 2D optimization strictly inside the REAL animated fist bore (target r=12.4 mm)!
    ref = Vector((0, 0, 1)) if abs(ax_p.z) < 0.9 else Vector((1, 0, 0))
    bu = (ref - ax_p * ref.dot(ax_p)).normalized()
    bv = ax_p.cross(bu).normalized()
    best_sc, best_gp_p, best_per = -1e9, gp_core_p, {}
    for iu in range(-10, 11):
        for iv in range(-10, 11):
            cand = gp_core_p + bu * (iu * 0.001) + bv * (iv * 0.001)
            per_g = {}
            min_d = 999.0
            for p, grp in skin_pts:
                rel = p - cand
                s = rel.dot(ax_p)
                if abs(s) > 0.075:
                    continue
                d = (rel - ax_p * s).length * 1000.0
                if d < min_d:
                    min_d = d
                if grp not in per_g or d < per_g[grp]:
                    per_g[grp] = d
            spread = sum(abs(per_g.get(k, 22.0) - 12.6) for k in ("hand", "index", "middle", "ring", "pinky", "thumb"))
            sc_v = min_d * 3.8 - spread * 0.28
            if sc_v > best_sc:
                best_sc, best_gp_p, best_per = sc_v, cand, per_g

    # Map solved fist-tunnel back to Rest Pose via weapon_r inverse!
    wr_rest = arm.matrix_world @ arm.data.bones["weapon_r"].matrix_local
    wr_pose = arm.matrix_world @ arm.pose.bones["weapon_r"].matrix
    rest_from_pose = wr_rest @ wr_pose.inverted()
    grip_rest = rest_from_pose @ best_gp_p
    axis_rest = (rest_from_pose.to_3x3() @ ax_p).normalized()
    palm_rest = (rest_from_pose.to_3x3() @ palm_p).normalized()

    # Reset all pose bones cleanly back to Rest Pose (Mesh_Body untouched!)
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    report = {
        "mode": "real_animated_fist_tunnel_zero_double_curl",
        "grip_radius_mm": 12.3,
        "min_skin_dist_mm": round(min(best_per.values()), 2),
        "per_group_min_dist_mm": {k: round(v, 2) for k, v in sorted(best_per.items())},
        "idle_f15_axis": [round(x, 4) for x in ax_p],
    }
    print("[FistGrip] Real Animated Fist Audit:", json.dumps(report, ensure_ascii=False), flush=True)
    return grip_rest, axis_rest, palm_rest, report


def apply_anim_frame_world(arm, fbx_path: Path, frame: int) -> None:
    """Import an FBX animation and transfer exact world-space bone poses top-down onto arm at `frame`."""
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    added_objs = [o for o in bpy.data.objects if o not in before_objs]
    src_arm = [o for o in added_objs if o.type == "ARMATURE"][0]
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()

    def depth_of(b):
        d = 0
        p = b.parent
        while p:
            d += 1
            p = p.parent
        return d

    arm_inv = arm.matrix_world.inverted()
    for b in sorted(arm.data.bones, key=depth_of):
        src_pb = src_arm.pose.bones.get(b.name)
        dst_pb = arm.pose.bones.get(b.name)
        if src_pb is not None and dst_pb is not None:
            dst_pb.matrix = arm_inv @ (src_arm.matrix_world @ src_pb.matrix)
            bpy.context.view_layer.update()
    for o in added_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()


def main() -> None:
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)

    # =========================================================================
    # PART A: Standalone Hero 189 cm Polearm 5-Candle Candelabra Prop + Panel 1
    # =========================================================================
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = create_candelabra_materials()
    builder = PolearmCandelabraBuilder()
    candelabra_obj, sockets = builder.build_polearm_candelabra()
    for m in mats:
        candelabra_obj.data.materials.append(m)

    n_verts = len(candelabra_obj.data.vertices)
    n_polys = len(candelabra_obj.data.polygons)
    bbox_z = [v.co.z for v in candelabra_obj.data.vertices]
    bbox_x = [v.co.x for v in candelabra_obj.data.vertices]
    print(
        f"[V2 Polearm] Built SM_CandleHusk_Candelabra: verts={n_verts}, polys={n_polys}, "
        f"Z=[{min(bbox_z)*100:.1f}..{max(bbox_z)*100:.1f}]cm (total={(max(bbox_z)-min(bbox_z))*100:.1f}cm), "
        f"X=[{min(bbox_x)*100:.1f}..{max(bbox_x)*100:.1f}]cm",
        flush=True,
    )

    standalone_blend = SRC_DIR / "CandleHusk_Candelabra_V2_Polearm_Editable.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(standalone_blend))
    export_static_fbx(candelabra_obj, SRC_DIR / "SM_CandleHusk_Candelabra.fbx")

    # Render Panel 1: Full 189 cm Polearm Standalone Silhouette
    scene = bpy.context.scene
    setup_cycles_studio(scene, bg_col=(0.048, 0.055, 0.068), samples=28, res=900)
    add_area_light("QA_Key",  (1.4, -2.4, 1.25), (0.0, 0.0, 0.18), 195.0, 1.3, (1.00, 0.94, 0.85))
    add_area_light("QA_Fill", (-1.6, -1.5, 0.45), (0.0, 0.0, 0.12), 95.0, 1.6, (0.76, 0.86, 1.00))
    add_area_light("QA_Rim",  (0.25, +2.0, 1.05), (0.0, 0.0, 0.25), 165.0, 1.1, (0.78, 0.90, 1.00))
    add_candle_preview_lights([(Vector(s["prop_blender_m"]), Vector(s["prop_up_blender"])) for s in sockets])

    cam_d = bpy.data.cameras.new("QA_Cam")
    cam_o = bpy.data.objects.new("QA_Cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o
    cam_d.lens = 48.0
    cam_o.location = Vector((0.18, -2.62, 0.22))
    cam_o.rotation_euler = (Vector((0.0, 0.0, 0.16)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(REV_DIR / "_tmp_p1_polearm_full.png")
    bpy.ops.render.render(write_still=True)

    # =========================================================================
    # PART B: Mount Polearm into LanternHusk_Master_V3.blend + Exact Right Fist Curl!
    # =========================================================================
    bpy.ops.wm.open_mainfile(filepath=str(LANTERN_MASTER_BLEND))

    for rem_name in ("Mesh_WeaponAxe_L", "Mesh_WeaponHook_R"):
        ro = bpy.data.objects.get(rem_name)
        if ro is not None:
            bpy.data.objects.remove(ro, do_unlink=True)

    arm = bpy.data.objects["root"]
    body_obj = bpy.data.objects["Mesh_Body"]
    bones_world = {
        b.name: (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local)
        for b in arm.data.bones
    }

    def bh(bn: str) -> Vector:
        return arm.matrix_world @ arm.data.bones[bn].head_local

    p_wrist = bh("hand_r")
    p_mid1 = bh("middle_01_r")
    hand_down = (p_mid1 - p_wrist).normalized()

    # Step 1: Solve exact closed fist tunnel directly from REAL animated A_LanternHusk_Idle f15 (zero double-curl!)
    grip_center, shaft_axis, palm_normal, fist_report = solve_real_animated_fist_grip(arm, body_obj)

    # Orient 5-candle fan (crown_x) perpendicular to palm_normal & shaft_axis (aligned along finger/wrist plane)
    # so ALL 5 CANDLES fan out WIDE BROADSIDE in Idle, Walk, AND horizontal Two-Handed Charge Thrust!
    crown_y = (palm_normal - shaft_axis * palm_normal.dot(shaft_axis)).normalized()
    crown_x = crown_y.cross(shaft_axis).normalized()

    mount_mat = Matrix((
        (crown_x.x, crown_y.x, shaft_axis.x, grip_center.x),
        (crown_x.y, crown_y.y, shaft_axis.y, grip_center.y),
        (crown_x.z, crown_y.z, shaft_axis.z, grip_center.z),
        (0.0,       0.0,       0.0,          1.0),
    ))

    # Build fresh polearm candelabra directly in CandleHusk scene at true 1.0x world scale
    mats_ch = create_candelabra_materials()
    builder_ch = PolearmCandelabraBuilder()
    cand_mounted, _ = builder_ch.build_polearm_candelabra()
    cand_mounted.name = "Mesh_CandleHusk_Candelabra"
    for m in mats_ch:
        cand_mounted.data.materials.append(m)

    cand_mounted.data.transform(mount_mat)
    cand_mounted.data.update()

    # Weight 100% to weapon_r + parent to root armature with exact matrix_parent_inverse (root.scale=0.01!)
    vg = cand_mounted.vertex_groups.new(name="weapon_r")
    vg.add(list(range(len(cand_mounted.data.vertices))), 1.0, "REPLACE")
    cand_mounted.parent = arm
    cand_mounted.matrix_parent_inverse = arm.matrix_world.inverted()
    arm_mod = cand_mounted.modifiers.new(name="Armature", type="ARMATURE")
    arm_mod.object = arm
    bpy.context.view_layer.update()

    # Compute exact mounted 5 wick sockets + polearm shaft/rear-grip anchors (for UE5 + upcoming 2H Charge Thrust IK!)
    rot3 = mount_mat.to_3x3()
    for s in sockets:
        pw = mount_mat @ Vector(s["prop_blender_m"])
        up_w = (rot3 @ Vector(s["prop_up_blender"])).normalized()
        s["skel_rest_blender_m"] = [round(pw.x, 5), round(pw.y, 5), round(pw.z, 5)]
        s["skel_rest_up_blender"] = [round(up_w.x, 5), round(up_w.y, 5), round(up_w.z, 5)]
        s["skel_comp_ue_cm"] = [round(pw.x * 100.0, 3), round(-pw.y * 100.0, 3), round(pw.z * 100.0, 3)]
        s["skel_comp_up_ue"] = [round(up_w.x, 5), round(-up_w.y, 5), round(up_w.z, 5)]

    rear_grip_rest = mount_mat @ Vector((0.0, 0.0, -0.450))
    butt_tip_rest = mount_mat @ Vector((0.0, 0.0, -0.785))
    crown_hub_rest = mount_mat @ Vector((0.0, 0.0, +0.690))

    socket_receipt = {
        "version": "V2_Polearm_189cm",
        "weapon_mesh": "SM_CandleHusk_Candelabra",
        "skeletal_mesh": "SK_CandleHusk",
        "attach_bone": "weapon_r",
        "candelabra_verts": n_verts,
        "candelabra_polys": n_polys,
        "total_length_cm": round((max(bbox_z) - min(bbox_z)) * 100.0, 2),
        "right_grip_rest_blender_m": [round(grip_center.x, 5), round(grip_center.y, 5), round(grip_center.z, 5)],
        "rear_left_grip_rest_blender_m": [round(rear_grip_rest.x, 5), round(rear_grip_rest.y, 5), round(rear_grip_rest.z, 5)],
        "shaft_axis_rest_blender": [round(shaft_axis.x, 5), round(shaft_axis.y, 5), round(shaft_axis.z, 5)],
        "butt_tip_rest_blender_m": [round(butt_tip_rest.x, 5), round(butt_tip_rest.y, 5), round(butt_tip_rest.z, 5)],
        "crown_hub_rest_blender_m": [round(crown_hub_rest.x, 5), round(crown_hub_rest.y, 5), round(crown_hub_rest.z, 5)],
        "fist_grip_audit": fist_report,
        "sockets": sockets,
    }
    (SRC_DIR / "candle_sockets.json").write_text(json.dumps(socket_receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Sockets] Saved V2 polearm sockets & rear-grip anchor -> {SRC_DIR / 'candle_sockets.json'}", flush=True)

    # Save clean rest-pose master .blend BEFORE exporting FBXs
    proxy_obj = bpy.data.objects["Mesh_RobeV3_SimulationProxy"]
    proxy_obj.hide_render = True
    proxy_obj.hide_viewport = True

    master_blend = SRC_DIR / "CandleHusk_Master_V2_Polearm.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"[Save] {master_blend}", flush=True)

    # Export 3 Skeletal FBXs (exact V3.7b Plan A pipeline!)
    all_meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("QA_")]
    clean_meshes = [o for o in all_meshes if o != proxy_obj]

    export_fbx_subset(arm, all_meshes, SRC_DIR / "SK_CandleHusk_ClothBuildSource.fbx")
    export_fbx_subset(arm, clean_meshes, SRC_DIR / "SK_CandleHusk.fbx")

    skirt_obj = bpy.data.objects["Mesh_RobeV3_RobeSkirt"]
    apply_corpse_skirt_weights(skirt_obj, bones_world)
    export_fbx_subset(arm, clean_meshes, SRC_DIR / "SK_CandleHusk_CorpseFollow.fbx")

    # =========================================================================
    # PART C: Render Panels 2..6 (2x Right-Fist Grip Macros + Idle / Walk / Chase!)
    # =========================================================================
    def setup_posed_scene(fbx_name: str, frame: int):
        bpy.ops.wm.open_mainfile(filepath=str(master_blend))
        a = bpy.data.objects["root"]
        bpy.data.objects["Mesh_RobeV3_SimulationProxy"].hide_render = True
        bpy.data.objects["Mesh_RobeV3_SimulationProxy"].hide_viewport = True
        apply_anim_frame_world(a, ANIM_DIR / fbx_name, frame)

        wr_rest = a.matrix_world @ a.data.bones["weapon_r"].matrix_local
        wr_pose = a.matrix_world @ a.pose.bones["weapon_r"].matrix
        p_from_r = wr_pose @ wr_rest.inverted()

        wicks = [
            (p_from_r @ Vector(s["skel_rest_blender_m"]), (p_from_r.to_3x3() @ Vector(s["skel_rest_up_blender"])).normalized())
            for s in sockets
        ]
        gp = p_from_r @ grip_center
        ax = (p_from_r.to_3x3() @ shaft_axis).normalized()
        butt_p = p_from_r @ butt_tip_rest
        hub_p = p_from_r @ crown_hub_rest
        print(
            f"[Pose QA] {fbx_name} f{frame}: grip={tuple(round(x,3) for x in gp)} "
            f"butt_Z={butt_p.z*100:.1f}cm center_wick_Z={wicks[2][0].z*100:.1f}cm axis={tuple(round(x,2) for x in ax)}",
            flush=True,
        )

        sc = bpy.context.scene
        setup_cycles_studio(sc, bg_col=(0.055, 0.062, 0.074), samples=28, res=900)
        add_area_light("QA_Key",  (1.8, -2.5, 2.5), (0.0, 0.0, 1.05), 220.0, 1.6, (1.00, 0.96, 0.90))
        add_area_light("QA_Fill", (-2.1, -1.6, 1.6), (0.0, 0.0, 1.00), 115.0, 2.0, (0.80, 0.89, 1.00))
        add_area_light("QA_Rim",  (0.2, +2.6, 2.4), (0.0, 0.0, 1.15), 185.0, 1.4, (0.76, 0.90, 1.00))
        add_candle_preview_lights(wicks)
        cd = bpy.data.cameras.new("QA_Cam")
        co = bpy.data.objects.new("QA_Cam", cd)
        bpy.context.collection.objects.link(co)
        sc.camera = co
        return sc, cd, co, gp, ax, hub_p, p_from_r

    def shoot_cam(sc, cd, co, fname, loc, tgt, lens=46.0):
        cd.lens = lens
        co.location = Vector(loc)
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(REV_DIR / fname)
        bpy.ops.render.render(write_still=True)

    # Idle f15 -> Panels 2, 3 (Macro Right-Fist Grip!) + Panel 4 (Full Idle)
    sc, cd, co, gp, ax, hub_p, p_from_r = setup_posed_scene("A_LanternHusk_Idle.fbx", 15)
    # Local hand directions in posed Idle f15 for razor-sharp macro framing:
    palm_posed = (p_from_r.to_3x3() @ palm_normal).normalized()
    back_posed = -palm_posed
    fore_posed = (p_from_r.to_3x3() @ hand_down).normalized()

    # Panel 2: Macro from Palm/Thumb side (distance 28 cm, 58mm macro lens — exact verified angle!)
    cam_p2 = gp + (palm_posed * 0.72 + ax * 0.25 + Vector((0, 0, 0.25))).normalized() * 0.28
    shoot_cam(sc, cd, co, "_tmp_p2_grip_palm.png", cam_p2, gp, lens=58.0)

    # Panel 3: Macro from Knuckle/Outer side (distance 28 cm, 58mm macro lens!)
    cam_p3 = gp + (back_posed * 0.78 + ax * 0.15 + Vector((0, 0, 0.25))).normalized() * 0.28
    shoot_cam(sc, cd, co, "_tmp_p3_grip_knuckles.png", cam_p3, gp, lens=58.0)

    # Panel 4: Full-Body Idle (Front 3/4 wide framing to capture entire 189 cm polearm!)
    shoot_cam(sc, cd, co, "_tmp_p4_idle.png", (0.55, -3.55, 1.25), (-0.28, -0.15, 1.05), lens=38.0)

    # Panel 5: Full-Body Walk f20
    sc, cd, co, gp, ax, hub_p, _ = setup_posed_scene("A_LanternHusk_Walk.fbx", 20)
    shoot_cam(sc, cd, co, "_tmp_p5_walk.png", (0.65, -3.65, 1.25), (-0.25, -0.05, 1.05), lens=38.0)

    # Panel 6: Full-Body Chase f34
    sc, cd, co, gp, ax, hub_p, _ = setup_posed_scene("A_LanternHusk_Chase.fbx", 34)
    shoot_cam(sc, cd, co, "_tmp_p6_chase.png", (0.95, -3.45, 1.15), (-0.20, -0.15, 0.95), lens=38.0)

    print("[DONE] V2 Polearm Candelabra + Tight Right-Fist Curl + 4 FBXs + 6 Cycles QA panels complete!", flush=True)


if __name__ == "__main__":
    main()
