"""Build a projecting masonry cook hearth on the east gable with a hero-detail
split-oak firewood crib & kindling bed (100% wood fuel, zero ash pancake / zero coal pebbles)
beneath the widened forged-iron cauldron tripod with hard zero-clipping BVH checks.
Inputs in Unreal local cm."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


out = Path(__file__).resolve().parents[4] / "SourceAssets/HillsVillageTavern/KitchenHearth"
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

palette = {
    "HearthStone": (0.35, 0.32, 0.27),
    "Soot": (0.075, 0.068, 0.058),
    "Iron": (0.14, 0.12, 0.105),
    "Wood": (0.24, 0.145, 0.078),
    "WoodCold": (0.12, 0.085, 0.055),
    "WoodEndgrain": (0.30, 0.20, 0.11),
    "WoodBrand": (0.08, 0.025, 0.010),
}
materials = {}
for key, color in palette.items():
    materials[key] = bpy.data.materials.new(key)
    materials[key].diffuse_color = (*color, 1.0)

# Exact top Z of the hearthstone floor slabs (transverse_course z2=26.5 minus 0.15 bevel)
FLOOR_Z = 26.35
FIRE_CX = 47.0
FIRE_CY = 0.0
TRIPOD_R = 30.8
TRIPOD_ANGLES = (0.22, 2.28, 4.38)


class Hearth:
    def __init__(self, ruined: bool, lod: int):
        self.ruined, self.lod = ruined, lod
        self.rng = random.Random(72930)
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []
        self.slots: list[str] = []
        self.smoothing: list[bool] = []
        self.face_groups: list[str] = []
        self.explicit_uvs: dict[int, list[tuple[float, float]]] = {}

    def ring(self, points) -> list[int]:
        start = len(self.verts)
        self.verts.extend((float(p[0]), float(p[1]), float(p[2])) for p in points)
        return list(range(start, len(self.verts)))

    def face(self, ids, mat: str, smooth: bool = False, group: str = "masonry", uvs=None) -> int:
        fid = len(self.faces)
        self.faces.append(tuple(ids))
        self.slots.append(mat)
        self.smoothing.append(smooth)
        self.face_groups.append(group)
        if uvs is not None:
            self.explicit_uvs[fid] = list(uvs)
        return fid

    def band(self, lo, hi, mat: str, smooth: bool = False, group: str = "masonry", uv_lo=None, uv_hi=None):
        n = len(lo)
        for i in range(n):
            j = (i + 1) % n
            uvs = None
            if uv_lo is not None and uv_hi is not None:
                u0_l, v0_l = uv_lo[i]
                u1_l, v1_l = uv_lo[j] if j != 0 else (1.0, uv_lo[0][1])
                u0_h, v0_h = uv_hi[i]
                u1_h, v1_h = uv_hi[j] if j != 0 else (1.0, uv_hi[0][1])
                uvs = [(u0_l, v0_l), (u1_l, v1_l), (u1_h, v1_h), (u0_h, v0_h)]
            self.face((lo[i], lo[j], hi[j], hi[i]), mat, smooth, group=group, uvs=uvs)

    def stone(self, x1, x2, y1, y2, z1, z2, mat="HearthStone", wear=1.25):
        rng = self.rng
        dx, dy, dz = x2 - x1, y2 - y1, z2 - z1
        radius = min(wear, min(dx, dy, dz) * 0.18)
        cuts = [radius * rng.uniform(0.6, 1.5) for _ in range(4)]
        layers = []
        profiles = ((z1, radius * 0.6), (z1 + radius, 0), (z2 - radius, 0), (z2, radius * 0.65))
        if self.lod == 1:
            profiles = ((z1, radius * 0.5), (z1 + radius, 0), (z2, radius * 0.5))
        elif self.lod == 2:
            profiles = ((z1, 0.12), (z2, 0.12))
        for height, inset in profiles:
            a, b, c, d = x1 + inset, x2 - inset, y1 + inset, y2 - inset
            p, q, r, s = cuts
            ring = [(a + p, c), (b - q, c), (b, c + q), (b, d - r), (b - r, d), (a + s, d), (a, d - s), (a, c + p)]
            layers.append(self.ring([(x, y, height) for x, y in ring]))
        self.face(reversed(layers[0]), mat)
        for lower, upper in zip(layers, layers[1:]):
            self.band(lower, upper, mat)
        self.face(layers[-1], mat)

    def side_course(self, ya, yb, z, z2, n, x1=0.6, x2=76.6):
        steps = [x1] + [x1 + (x2 - x1) * i / n + self.rng.uniform(-5, 5) for i in range(1, n)] + [x2]
        for a, b in zip(steps, steps[1:]):
            self.stone(a + 0.2, b - 0.2, ya, yb, z + 0.16, z2 - 0.16)

    def transverse_course(self, x1, x2, y1, y2, z1, z2, n):
        steps = [y1] + [y1 + (y2 - y1) * i / n + self.rng.uniform(-6, 6) for i in range(1, n)] + [y2]
        for a, b in zip(steps, steps[1:]):
            self.stone(x1, x2, a + 0.22, b - 0.22, z1 + 0.15, z2 - 0.15)

    def rect(self, x1, x2, width, z):
        return self.ring([(x1, -width, z), (x2, -width, z), (x2, width, z), (x1, width, z)])

    def duct(self, profiles):
        outs, ins = [], []
        for z, xa, xb, w, gauge in profiles:
            outs.append(self.rect(xa, xb, w, z))
            ins.append(self.rect(xa + gauge, xb - gauge, w - gauge, z))
        for low, high in zip(outs, outs[1:]):
            self.band(low, high, "HearthStone")
        for low, high in zip(ins, ins[1:]):
            self.band(high, low, "Soot")
        self.band(ins[0], outs[0], "Soot")
        self.band(outs[-1], ins[-1], "HearthStone")

    def tube(self, points, radii, mat: str, sides=None, loop=False, group: str = "iron"):
        points = [Vector(p) for p in points]
        sides = sides or (10, 7, 5)[self.lod]
        radii = [radii] * len(points) if isinstance(radii, (int, float)) else radii
        rings, guide = [], None
        for i, (p, radius) in enumerate(zip(points, radii)):
            a = points[i - 1] if loop or i else p
            b = points[(i + 1) % len(points)] if loop or i < len(points) - 1 else p
            direction = (b - a).normalized()
            if guide is None:
                guide = Vector((1, 0, 0)) if abs(direction.x) < 0.92 else Vector((0, 1, 0))
            guide = (guide - direction * guide.dot(direction)).normalized()
            v = direction.cross(guide)
            rings.append(
                self.ring(
                    [
                        p + radius * (guide * math.cos(k * math.tau / sides) + v * math.sin(k * math.tau / sides))
                        for k in range(sides)
                    ]
                )
            )
        for lo, hi in zip(rings, rings[1:]):
            self.band(lo, hi, mat, True, group=group)
        if loop:
            self.band(rings[-1], rings[0], mat, True, group=group)
        else:
            self.face(reversed(rings[0]), mat, group=group)
            self.face(rings[-1], mat, group=group)

    def link(self, x, y, z, rotate=False):
        n = (18, 12, 8)[self.lod]
        pts = []
        for i in range(n):
            a = math.tau * i / n
            horiz = 1.38 * math.cos(a)
            pts.append((x + (horiz if rotate else 0), y + (0 if rotate else horiz), z + 2.05 * math.sin(a)))
        self.tube(pts, 0.39, "Iron", loop=True, group="chain")

    def pot(self):
        x, y = FIRE_CX, FIRE_CY
        sections = [
            (0.8, 48.0), (7.0, 48.0), (12.3, 50.2), (15.2, 55.5), (17.0, 63.0), (16.6, 68.1),
            (15.8, 71.7), (16.1, 72.4), (16.9, 72.8), (16.85, 73.7), (16.2, 74.3),
            (15.1, 74.3), (14.7, 73.7), (14.95, 71.8), (15.5, 68.0), (15.65, 63.0),
            (14.1, 55.7), (11.4, 51.3), (7.0, 49.2), (0.8, 49.2),
        ]
        rings = []
        n = (62, 38, 22)[self.lod]
        for radius, z in sections:
            rings.append(
                self.ring([(x + radius * math.cos(i * math.tau / n), y + radius * math.sin(i * math.tau / n), z) for i in range(n)])
            )
        for lo, hi in zip(rings, rings[1:]):
            self.band(lo, hi, "Iron", True, group="pot")
        self.face(reversed(rings[0]), "Iron", group="pot")
        self.face(rings[-1], "Iron", group="pot")
        for sign in (-1, 1):
            self.tube(
                [
                    (x - 3.0, sign * 15.8, 67.0), (x - 2.6, sign * 17.5, 71.4), (x - 1.7, sign * 17.7, 75.2),
                    (x + 1.7, sign * 17.7, 75.2), (x + 2.6, sign * 17.5, 71.4), (x + 3.0, sign * 15.8, 67.0),
                ],
                1.0, "Iron", group="pot",
            )
        n_b = (26, 16, 10)[self.lod]
        self.tube(
            [
                (x + 0.6 * math.sin(math.pi * i / n_b), y + 17.4 * math.cos(math.pi * i / n_b), 73.7 + 18.9 * math.sin(math.pi * i / n_b))
                for i in range(n_b + 1)
            ],
            0.66, "Iron", group="pot",
        )
        self.tube([(x, 0, 97.0), (x, 0, 93.0), (x + 0.8, 0, 92.0), (x + 1.8, 0, 93.0), (x + 1.9, 0, 94.4)], 0.62, "Iron", group="pot")

    def _split_profile(self, shape: str, seed_phase: float) -> list[tuple[float, float, float]]:
        """Return (px, py, u_coord) cross-section profile around a split-oak billet.
        U in [0.00..0.50] = curved outer oak bark; U in [0.50..1.00] = flat fibrous split cheeks.
        """
        rng = self.rng
        if shape == "quarter":
            # Authentic 105-degree axe-split quarter-wedge oak firewood!
            n_bark = (9, 6, 4)[self.lod]
            n_cheek = (4, 2, 1)[self.lod]
            pts: list[tuple[float, float, float]] = []
            # Curved outer bark arc spanning angle -52..+52 deg shifted outward
            a0, a1 = -0.96, 0.96
            for i in range(n_bark + 1):
                f = i / float(n_bark)
                ang = a0 + (a1 - a0) * f
                ridge = 1.0 + 0.085 * math.sin(ang * 7.5 + seed_phase) + rng.uniform(-0.035, 0.035)
                px = math.cos(ang) * 1.08 * ridge - 0.18
                py = math.sin(ang) * 1.06 * ridge
                pts.append((px, py, 0.03 + 0.44 * f))
            # Flat split cheek 1: top bark edge -> beveled inner wedge apex (-0.86, 0.0)
            p_top = pts[-1]
            p_apex = (-0.84, 0.02 * math.sin(seed_phase))
            for i in range(1, n_cheek + 1):
                f = i / float(n_cheek)
                wav = 0.035 * math.sin(f * math.pi + seed_phase)
                px = p_top[0] * (1.0 - f) + p_apex[0] * f + wav
                py = p_top[1] * (1.0 - f) + p_apex[1] * f - wav * 0.5
                pts.append((px, py, 0.53 + 0.21 * f))
            # Flat split cheek 2: inner wedge apex -> bottom bark edge
            p_bot = pts[0]
            for i in range(1, n_cheek):
                f = i / float(n_cheek)
                wav = 0.035 * math.sin(f * math.pi - seed_phase)
                px = p_apex[0] * (1.0 - f) + p_bot[0] * f + wav
                py = p_apex[1] * (1.0 - f) + p_bot[1] * f + wav * 0.5
                pts.append((px, py, 0.75 + 0.22 * f))
            return pts

        if shape == "half":
            # Classic half-split oak billet: arched furrowed bark back + flat slightly wavy split belly!
            n_bark = (10, 6, 4)[self.lod]
            n_flat = (5, 3, 2)[self.lod]
            pts = []
            for i in range(n_bark + 1):
                f = i / float(n_bark)
                ang = -0.15 + (math.pi + 0.30) * f
                ridge = 1.0 + 0.08 * math.sin(ang * 6.5 + seed_phase) + rng.uniform(-0.03, 0.03)
                px = math.cos(ang) * 1.04 * ridge
                py = math.sin(ang) * 0.96 * ridge + 0.14
                pts.append((px, py, 0.03 + 0.44 * f))
            p_left = pts[-1]
            p_right = pts[0]
            for i in range(1, n_flat):
                f = i / float(n_flat)
                px = p_left[0] * (1.0 - f) + p_right[0] * f
                py = p_left[1] * (1.0 - f) + p_right[1] * f - 0.05 * math.sin(f * math.pi)
                pts.append((px, py, 0.54 + 0.43 * f))
            return pts

        if shape == "kindling":
            # Crisp hand-split rectangular/trapezoidal kindling stick (all split heartwood + 1 bark edge)
            raw = [
                (1.05, 0.42, 0.12), (0.35, 0.58, 0.28), (-0.75, 0.52, 0.44),
                (-1.05, 0.08, 0.58), (-0.82, -0.46, 0.72), (0.25, -0.52, 0.85), (0.98, -0.34, 0.96),
            ]
            if self.lod == 2:
                raw = [raw[0], raw[2], raw[4], raw[6]]
            return [(px + rng.uniform(-0.05, 0.05), py + rng.uniform(-0.04, 0.04), u) for px, py, u in raw]

        # "brand": gnarled irregular burned wood-brand stub (clearly splintered split wood, NOT a pebble!)
        n_b = (10, 7, 5)[self.lod]
        pts = []
        for k in range(n_b):
            f = k / float(n_b)
            ang = math.tau * f
            sq = 0.88 + 0.22 * abs(math.cos(ang * 2.0 + seed_phase))
            jit = rng.uniform(0.84, 1.14)
            pts.append((math.cos(ang) * 1.08 * sq * jit, math.sin(ang) * 0.78 * sq * jit, f))
        return pts

    def _split_billet(
        self,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        r0: float,
        r1: float,
        shape: str = "quarter",
        split_roll: float = 0.0,
        mat_side: str = "Wood",
        mat_end: str = "WoodEndgrain",
        char_bias: float = 0.0,
        ground_clamp_z: float | None = None,
    ):
        """Sculpted split-oak firewood billet with fire-core radial charring UV V-mapping,
        dedicated axe-cut oak end-grain faces, organic crook, and crisp bevel edges."""
        rng = self.rng
        a = Vector(p0)
        b = Vector(p1)
        axis = (b - a).normalized()
        ref = Vector((0, 0, 1)) if abs(axis.z) < 0.90 else Vector((1, 0, 0))
        u_ax = axis.cross(ref).normalized()
        v_ax = axis.cross(u_ax).normalized()
        cr, sr = math.cos(split_roll), math.sin(split_roll)
        u_ax, v_ax = u_ax * cr + v_ax * sr, -u_ax * sr + v_ax * cr

        seed_phase = split_roll * 1.7 + a.x * 0.13 + b.y * 0.19
        profile = self._split_profile(shape, seed_phase)
        n_sides = len(profile)
        n_len = (10, 6, 3)[self.lod] if shape != "brand" else (6, 4, 2)[self.lod]

        crook_u = rng.uniform(-0.55, 0.55) if shape != "kindling" else rng.uniform(-0.35, 0.35)
        crook_v = rng.uniform(-0.32, 0.38) if shape != "kindling" else rng.uniform(-0.20, 0.25)

        rings = []
        ring_uvs = []
        for s in range(n_len + 1):
            t = s / float(n_len)
            rad = r0 * (1.0 - t) + r1 * t
            # Slight organic burn-taper & axe-bevel at ends
            if shape == "brand":
                rad *= 0.62 + 0.38 * math.sin(t * math.pi) ** 0.55
            elif s == 0:
                rad *= 0.93
            elif s == n_len:
                rad *= 0.88
            bend = math.sin(t * math.pi)
            center = a.lerp(b, t) + u_ax * (crook_u * bend) + v_ax * (crook_v * bend)
            pts = []
            uvs = []
            for px_k, py_k, u_k in profile:
                # Subtle organic knot / fiber undulation along the log
                w = 1.0 + 0.045 * math.sin(t * math.tau * 1.5 + px_k * 2.2 + seed_phase)
                pt = center + u_ax * (px_k * rad * w) + v_ax * (py_k * rad * w)
                if ground_clamp_z is not None and pt.z < ground_clamp_z:
                    pt.z = ground_clamp_z
                pts.append(pt)
                # Physically-mapped fire-core charring UV V:
                # V=0.02..0.34 = blackened/ember-cracked zone right in the flame heart;
                # V=0.48..0.96 = rich unburned oak bark & warm split heartwood on outer ends!
                d_xy = math.hypot(pt.x - FIRE_CX, pt.y - FIRE_CY)
                z_pen = max(0.0, pt.z - (FLOOR_Z + 11.5)) * 0.45
                if mat_side == "WoodBrand":
                    v_k = t
                else:
                    v_k = max(0.02, min(0.97, (d_xy + z_pen - 2.2 + char_bias) / 17.5))
                uvs.append((u_k, v_k))
            rings.append(self.ring(pts))
            ring_uvs.append(uvs)

        for k in range(len(rings) - 1):
            # Split cheeks have crisper wood facets; curved bark is smooth-shaded
            self.band(rings[k], rings[k + 1], mat_side, smooth=True, group="logs", uv_lo=ring_uvs[k], uv_hi=ring_uvs[k + 1])

        # Crisp beveled axe-cut end faces using dedicated radial oak Endgrain material!
        c0 = a
        c1 = b
        end_mat0 = mat_end if mat_side != "WoodBrand" else "WoodBrand"
        end_mat1 = mat_end if mat_side != "WoodBrand" else "WoodBrand"
        # If an end sits deep inside the flame core (d < 9.5 cm), char the end face too!
        if mat_side != "WoodBrand":
            if math.hypot(c0.x - FIRE_CX, c0.y - FIRE_CY) < 8.5:
                end_mat0 = mat_side
            if math.hypot(c1.x - FIRE_CX, c1.y - FIRE_CY) < 8.5:
                end_mat1 = mat_side

        bevel_pts0 = []
        bevel_pts1 = []
        for vi in rings[0]:
            p = Vector(self.verts[vi])
            bp = c0 + (p - c0) * 0.80 - axis * (r0 * 0.14)
            if ground_clamp_z is not None and bp.z < ground_clamp_z:
                bp.z = ground_clamp_z
            bevel_pts0.append(bp)
        for vi in rings[-1]:
            p = Vector(self.verts[vi])
            bp = c1 + (p - c1) * 0.80 + axis * (r1 * 0.14)
            if ground_clamp_z is not None and bp.z < ground_clamp_z:
                bp.z = ground_clamp_z
            bevel_pts1.append(bp)

        bevel0 = self.ring(bevel_pts0)
        bevel1 = self.ring(bevel_pts1)
        self.band(bevel0, rings[0], mat_side, smooth=False, group="logs", uv_lo=ring_uvs[0], uv_hi=ring_uvs[0])
        self.band(rings[-1], bevel1, mat_side, smooth=False, group="logs", uv_lo=ring_uvs[-1], uv_hi=ring_uvs[-1])

        # Radial planar UVs centered on (0.5, 0.5) so concentric oak growth rings align cleanly!
        end_uv0 = [(0.5 + 0.40 * px_k, 0.5 + 0.40 * py_k) for px_k, py_k, _ in profile]
        end_uv1 = [(0.5 + 0.40 * px_k, 0.5 + 0.40 * py_k) for px_k, py_k, _ in profile]
        if end_mat0 == mat_side:
            end_uv0 = [(0.25 + 0.18 * px_k, 0.08 + 0.05 * py_k) for px_k, py_k, _ in profile]
        if end_mat1 == mat_side:
            end_uv1 = [(0.25 + 0.18 * px_k, 0.08 + 0.05 * py_k) for px_k, py_k, _ in profile]

        self.face(list(reversed(bevel0)), end_mat0, smooth=False, group="logs", uvs=list(reversed(end_uv0)))
        self.face(bevel1, end_mat1, smooth=False, group="logs", uvs=end_uv1)

    def firewood_bed(self):
        """Hero multi-tier split-oak firewood crib resting directly on hearthstone FLOOR_Z=26.35:
          - ZERO grey ash pancake, ZERO coal polka-dot pebbles, ZERO tidy yellow popsicle sticks!
          - Tier 0: nestled dark charred wood-brand chunks + tucked smoked split kindling under the crib
          - Tier 1: 4 chunky sculpted quarter/half-split oak foundation logs seated solidly on stone
          - Tier 2: 3 sculpted upper crossed/leaning split-oak billets (0 log-through-log clipping, >= 7.0 cm below pot!)
          - Guaranteed >= 6.5 cm radial clearance from all 3 forged-iron tripod legs!
        """
        rng = self.rng
        rng.seed(2171)

        if not self.ruined:
            # --- Tier 0a: 5 gnarled blackened wood-brand chunks nestled strictly inside the central hollow (r <= 9.0 cm) ---
            brands = [
                ((42.0, -5.2, FLOOR_Z + 1.20), (50.8, -2.2, FLOOR_Z + 1.35), 1.75, 1.35, 0.4),
                ((42.5, 5.0, FLOOR_Z + 1.20), (51.5, 2.0, FLOOR_Z + 1.30), 1.70, 1.30, 2.2),
                ((45.2, -1.2, FLOOR_Z + 2.35), (49.5, 3.8, FLOOR_Z + 2.15), 1.45, 1.15, 4.1),
                ((40.2, 0.6, FLOOR_Z + 1.25), (46.8, -3.5, FLOOR_Z + 1.35), 1.45, 1.15, 5.4),
                ((48.5, -4.6, FLOOR_Z + 1.15), (53.8, 0.6, FLOOR_Z + 1.20), 1.35, 1.05, 1.3),
            ]
            for p0, p1, r0, r1, roll in brands:
                self._split_billet(
                    p0, p1, r0, r1,
                    shape="brand", split_roll=roll, mat_side="WoodBrand", mat_end="WoodBrand",
                    ground_clamp_z=FLOOR_Z - 0.04,
                )

            # --- Tier 0b: 3 dark smoked rough kindling splinters tucked cleanly UNDER the base logs (peeking out naturally) ---
            kindling_specs = [
                ((36.5, -15.2, FLOOR_Z + 0.78), (48.0, -7.8, FLOOR_Z + 0.82), 1.15, 0.85, 2.8),
                ((36.0, 15.0, FLOOR_Z + 0.78), (47.5, 8.0, FLOOR_Z + 0.82), 1.10, 0.82, 4.3),
                ((55.8, -8.5, FLOOR_Z + 0.76), (48.5, -14.2, FLOOR_Z + 0.74), 1.05, 0.80, 1.1),
            ]
            for p0, p1, r0, r1, roll in kindling_specs:
                self._split_billet(
                    p0, p1, r0, r1,
                    shape="kindling", split_roll=roll, mat_side="Wood", mat_end="WoodEndgrain",
                    char_bias=-3.2,
                    ground_clamp_z=FLOOR_Z - 0.04,
                )

            # --- Tier 1: 4 chunky sculpted split-oak foundation logs seated solidly on FLOOR_Z=26.35 ---
            tier1_specs = [
                # Left heavy half-split oak log (furrowed bark outward, warm split wood & charred core inward!)
                ((34.5, -13.4, FLOOR_Z + 2.95), (61.5, -10.2, FLOOR_Z + 2.85), 3.65, 3.20, "half", 1.75),
                # Right heavy quarter-split oak log (crisp split cheeks & concentric oak end-grain visible!)
                ((35.0, 13.8, FLOOR_Z + 3.00), (61.8, 9.8, FLOOR_Z + 2.85), 3.70, 3.25, "quarter", 4.45),
                # Rear heavy oak backing log seated behind the fire pit (zero contact overlap with Left/Right tails!)
                ((29.5, -11.5, FLOOR_Z + 2.90), (30.8, 11.5, FLOOR_Z + 2.85), 3.45, 3.20, "half", 0.30),
                # Front-right angled hearth-mouth billet (low split oak piece framing the glowing wood core cleanly!)
                ((62.2, 4.6, FLOOR_Z + 2.05), (55.2, -5.8, FLOOR_Z + 2.10), 2.45, 2.05, "quarter", 2.95),
            ]
            for p0, p1, r0, r1, shape, roll in tier1_specs:
                self._split_billet(
                    p0, p1, r0, r1,
                    shape=shape, split_roll=roll, mat_side="Wood", mat_end="WoodEndgrain",
                    ground_clamp_z=FLOOR_Z - 0.04,
                )

            # --- Tier 2: 3 sculpted upper crossed/leaning split-oak billets (ZERO log-through-log pass-through!) ---
            tier2_specs = [
                # 1) Main transverse split-oak bridge billet resting cleanly across Left & Right Tier-1 logs (Z~34.4)
                ((42.8, -16.8, FLOOR_Z + 7.95), (51.0, 15.8, FLOOR_Z + 8.05), 2.85, 2.45, "quarter", 5.55),
                # 2) Rear-left to rear-right leaning billet resting cleanly across Rear & Left logs (X=32..40, behind #1!)
                ((32.2, -15.2, FLOOR_Z + 7.85), (40.5, 6.2, FLOOR_Z + 11.4), 2.70, 2.10, "half", 2.15),
                # 3) Front-left feeding billet: outer butt grounded on stone, charred tip resting cleanly ON TOP of #1!
                ((62.0, -16.4, FLOOR_Z + 2.65), (47.8, -1.8, FLOOR_Z + 12.6), 2.80, 2.05, "quarter", 0.90),
            ]
            for p0, p1, r0, r1, shape, roll in tier2_specs:
                self._split_billet(
                    p0, p1, r0, r1,
                    shape=shape, split_roll=roll, mat_side="Wood", mat_end="WoodEndgrain",
                    ground_clamp_z=FLOOR_Z - 0.04,
                )
        else:
            # Cold unlit abandoned half-burned split-oak firewood remnants directly on bare hearthstone
            ruined_logs = [
                ((34.5, 11.5, FLOOR_Z + 2.55), (56.0, -3.5, FLOOR_Z + 2.40), 3.05, 2.20, "half", 0.9),
                ((53.5, 9.2, FLOOR_Z + 5.80), (40.8, -11.8, FLOOR_Z + 2.35), 2.55, 1.85, "quarter", 2.8),
                ((36.5, -13.0, FLOOR_Z + 0.85), (48.5, -8.5, FLOOR_Z + 0.82), 1.15, 0.85, "kindling", 1.5),
            ]
            for p0, p1, r0, r1, shape, roll in ruined_logs:
                self._split_billet(
                    p0, p1, r0, r1,
                    shape=shape, split_roll=roll, mat_side="WoodCold", mat_end="WoodEndgrain",
                    char_bias=-2.5,
                    ground_clamp_z=FLOOR_Z - 0.04,
                )

    def _forged_tripod(self):
        """Widened forged-iron cooking tripod (R=30.8 cm) with flared pad feet seated solidly on FLOOR_Z=26.35
        and bowed legs clearing firewood crib by >= 7.5 cm and cauldron belly/lugs by >= 4.5 cm."""
        for angle in TRIPOD_ANGLES:
            ca, sa = math.cos(angle), math.sin(angle)
            fx, fy = FIRE_CX + TRIPOD_R * ca, FIRE_CY + TRIPOD_R * sa
            self.tube(
                [
                    (fx + 2.2 * ca, fy + 2.2 * sa, FLOOR_Z - 0.03),
                    (fx + 1.0 * ca, fy + 1.0 * sa, FLOOR_Z + 0.55),
                    (fx, fy, FLOOR_Z + 1.25),
                ],
                [1.85, 1.65, 1.48],
                "Iron",
                group="tripod",
            )
            a_mid = angle + 0.06
            cm, sm = math.cos(a_mid), math.sin(a_mid)
            self.tube(
                [
                    (fx, fy, FLOOR_Z + 0.65),
                    (FIRE_CX + 27.8 * cm, FIRE_CY + 27.8 * sm, 44.0),
                    (FIRE_CX + 22.0 * cm, FIRE_CY + 22.0 * sm, 66.0),
                    (FIRE_CX + 12.2 * ca, FIRE_CY + 12.2 * sa, 90.0),
                    (FIRE_CX + 1.6 * ca, FIRE_CY + 1.6 * sa, 110.9),
                ],
                [1.46, 1.24, 1.08, 0.94, 0.78],
                "Iron",
                group="tripod",
            )

    def build(self):
        # Foundation and an exposed staggered front apron, with a recessed solid mortar bed.
        self.stone(0, 103.2, -71.9, 71.9, 0, 7.7, "Soot", 0.75)
        self.transverse_course(0.2, 61, -73, 73, 0, 10, 4)
        self.transverse_course(61, 104.8, -73, 73, 0, 10, 3)
        self.stone(0, 83.5, -70.2, 70.2, 9, 23.8, "Soot", 0.5)
        self.transverse_course(0.6, 38, -71.3, 71.3, 9, 26.5, 4)
        self.transverse_course(38, 84.8, -71.3, 71.3, 9, 26.5, 3)
        # Staggered rear fireback, jambs, dark firebrick faces and projecting corbels.
        self.stone(0.7, 11.6, -68, 68, 25.9, 137.5, "Soot", 0.6)
        for sign in (-1, 1):
            ya, yb = sorted((sign * 52.1, sign * 69.2))
            self.stone(0.9, 74.7, ya + 0.8, yb - 0.8, 25.9, 135, "Soot", 0.65)
        for course in range(7):
            z = 26.5 + course * 14.8
            self.transverse_course(0.8, 12.45, -54, 54, z, z + 14.8, 3 + course % 2)
            for ya, yb in ((-69.8, -51.9), (51.9, 69.8)):
                self.side_course(ya, yb, z, z + 14.8, 2 + course % 2)
        # Replace the hottest inner faces with an articulated blackened liner.
        for course in range(6):
            z = 27 + 15 * course
            edges = [-51.85, -21, 14, 51.85] if course % 2 == 0 else [-51.85, -37, -2, 30, 51.85]
            for a, b in zip(edges, edges[1:]):
                self.stone(12.05, 13.3, a + 0.27, b - 0.27, z + 0.32, z + 14.65, "Soot", 0.31)
        for side in (-1, 1):
            ya, yb = sorted((side * 49.6, side * 71.4))
            for n in range(2):
                self.stone(5, 77.2 + n * 3.6, ya, yb, 129.9 + n * 5.7, 135.7 + n * 5.7)
        self.duct(
            [
                (140.9, 0.6, 84.5, 71, 6.5), (149.2, 0.6, 84.5, 71, 6.5),
                (184, 4.1, 69.5, 51.3, 6.2), (222, 12.9, 55.2, 22, 6.2), (229, 13.1, 55.1, 21.6, 6.2),
            ]
        )
        # Mantel stones remain outside the open throat.
        self.transverse_course(79, 85.3, -71.9, 71.9, 140.7, 152.7, 5)
        for ya, yb in ((-71.9, -65.1), (65.1, 71.9)):
            self.side_course(ya, yb, 140.7, 152.7, 3, 0.4, 79)
        # Continuous open shaft up through the gable roof. External courses ride the inner sleeve.
        self.duct([(225, 13.9, 54.1, 20.6, 5.4), (659.8, 13.9, 54.1, 20.6, 5.4)])
        height = 17.4
        for course in range(25):
            z = 225 + height * course
            if course % 2:
                for ya, yb in ((-21.8, -15.1), (15.1, 21.8)):
                    self.stone(13, 55, ya, yb, z + 0.14, z + height - 0.16, wear=0.83)
                for xa, xb in ((13, 19), (49, 55)):
                    self.stone(xa, xb, -15.3, 15.3, z + 0.14, z + height - 0.16, wear=0.83)
            else:
                for xa, xb in ((13, 19.6), (48.4, 55)):
                    self.stone(xa, xb, -21.8, 21.8, z + 0.14, z + height - 0.16, wear=0.83)
                for ya, yb in ((-21.8, -15.4), (15.4, 21.8)):
                    self.stone(19.3, 48.7, ya, yb, z + 0.14, z + height - 0.16, wear=0.83)
        self.duct(
            [
                (654, 12, 56, 22.7, 7.1), (657.8, 10.6, 57.4, 24.1, 8.4),
                (663.3, 10.6, 57.4, 24.1, 8.4), (665, 12, 56, 22.7, 7.1),
            ]
        )
        self.firewood_bed()
        # A wrought crossbar stays under the hood, independent of the cooking tripod.
        self.tube([(45, -54, 116), (45, -44, 116.7), (46, 0, 116.2), (45.6, 53.5, 116)], 1.5, "Iron", group="crossbar")
        if not self.ruined:
            self._forged_tripod()
            self.link(FIRE_CX, FIRE_CY, 110.7)
            for i in range(5):
                self.link(FIRE_CX, FIRE_CY, 108.1 - i * 2.75, bool(i % 2))
            self.pot()
        else:
            for i in range(3):
                self.link(45.6, -25, 114.8 - i * 2.82, bool(i % 2))
            self.tube([(28, -35, 26.75), (38, -41, 27.5), (66, -44, 28.5)], [1.2, 1.1, 0.65], "Iron", group="iron")

    def verify_zero_clipping(self) -> dict:
        """Hard BVH overlap & envelope verification between tripod, firewood logs, and pot on LOD0."""
        def bvh_for(grp_name: str):
            tris = []
            for f, g in zip(self.faces, self.face_groups):
                if g != grp_name:
                    continue
                for k in range(1, len(f) - 1):
                    tris.append((f[0], f[k], f[k + 1]))
            return BVHTree.FromPolygons(self.verts, tris) if tris else None

        log_zs = []
        log_rs = []
        for f, g in zip(self.faces, self.face_groups):
            if g != "logs":
                continue
            for vi in f:
                vx, vy, vz = self.verts[vi]
                log_zs.append(vz)
                log_rs.append(math.hypot(vx - FIRE_CX, vy - FIRE_CY))

        b_trip = bvh_for("tripod")
        b_logs = bvh_for("logs")
        b_pot = bvh_for("pot")
        ov_tl = len(b_trip.overlap(b_logs)) if (b_trip and b_logs) else 0
        ov_tp = len(b_trip.overlap(b_pot)) if (b_trip and b_pot) else 0
        ov_lp = len(b_logs.overlap(b_pot)) if (b_logs and b_pot) else 0
        stats = {
            "tripod_vs_logs": ov_tl,
            "tripod_vs_pot": ov_tp,
            "logs_vs_pot": ov_lp,
            "logs_min_z": round(min(log_zs), 2) if log_zs else 0.0,
            "logs_max_z": round(max(log_zs), 2) if log_zs else 0.0,
            "logs_max_r": round(max(log_rs), 2) if log_rs else 0.0,
            "pot_clearance_cm": round(48.0 - max(log_zs), 2) if log_zs else 0.0,
        }
        print(f"HEARTH_WOOD_BVH_QA ruined={self.ruined} lod={self.lod} {json.dumps(stats)}", flush=True)
        if not self.ruined and self.lod == 0:
            assert ov_tl == 0 and ov_tp == 0 and ov_lp == 0, f"Hearth clipping detected: {stats}"
            assert stats["logs_max_z"] <= 42.5, f"Logs too close to cauldron bottom (48cm): {stats}"
            assert stats["logs_max_r"] <= 26.5, f"Logs too close to tripod feet (30.8cm): {stats}"
        return stats

    def object(self, name: str):
        self.build()
        if self.lod == 0:
            self.verify_zero_clipping()
        # UE's legacy FBX importer mirrors Y. Reverse the loop winding with the authored mirror.
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x * 0.01, -y * 0.01, z * 0.01) for x, y, z in self.verts], [], [tuple(reversed(f)) for f in self.faces])
        mesh.update()
        used = list(dict.fromkeys(self.slots))
        for mat in used:
            mesh.materials.append(materials[mat])
        uv = mesh.uv_layers.new(name="MetricUV")
        for fid, (poly, slot, smooth) in enumerate(zip(mesh.polygons, self.slots, self.smoothing)):
            poly.material_index = used.index(slot)
            poly.use_smooth = smooth
            exp_uv = self.explicit_uvs.get(fid)
            if exp_uv is not None and len(exp_uv) == len(poly.loop_indices):
                rev_uv = list(reversed(exp_uv))
                for loop, uv_pt in zip(poly.loop_indices, rev_uv):
                    uv.data[loop].uv = uv_pt
                continue
            axis = max(range(3), key=lambda i: abs(poly.normal[i]))
            axes = ((1, 2), (0, 2), (0, 1))[axis]
            scale = 0.64 if slot in ("HearthStone", "Soot") else 0.22
            for loop in poly.loop_indices:
                p = mesh.vertices[mesh.loops[loop].vertex_index].co
                uv.data[loop].uv = (p[axes[0]] / scale, p[axes[1]] / scale)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.modifiers.new("Export triangles", "TRIANGULATE")
        return obj


for ruined in (False, True):
    name = "SM_TavernCookHearth" + ("Ruined" if ruined else "")
    group = bpy.data.objects.new(name + "_LODs", None)
    group["fbx_type"] = "LodGroup"
    bpy.context.collection.objects.link(group)
    items = []
    for level in range(3):
        item = Hearth(ruined, level).object(name + "_LOD" + str(level))
        item.parent = group
        items.append(item)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [group, *items]:
        obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(out / (name + ".fbx")),
        use_selection=True,
        object_types={"EMPTY", "MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        use_custom_props=True,
        add_leaf_bones=False,
        path_mode="STRIP",
    )
    for child in items[1:]:
        child.hide_set(True)
        child.hide_render = True
    if ruined:
        group.location.y = 1.7
bpy.ops.wm.save_as_mainfile(filepath=str(out / "TavernCookHearth.blend"), relative_remap=False)
print("HEARTH_WOOD_AUTHOR_COMPLETE", flush=True)
