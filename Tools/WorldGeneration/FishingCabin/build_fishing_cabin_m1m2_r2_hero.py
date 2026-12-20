"""Blender 5.1 Unlimited-Detail Hero Builder for Fishing Cabin M1 + Lakeside High-Stilt Pier M2 (`FishingCabin-R2-4KPBR`).

Upgrades M1 & M2 to museum-grade macro architectural detail with ZERO polygon cap:
  - M1 Fishing Cabin (`SM_FC_FishingCabin` & `_Wild`):
      * ~1,300+ individual beveled, staggered, organically varied Normandy slate roof shingles + 28 curved ridge tiles
      * ~350+ individually sculpted interlocking fieldstone & ashlar plinth/quoin/chimney blocks over recessed mortar core
      * 360-deg solid stone fireplace with 5-piece voussoir arch, keystone, forged iron swinging crane, andirons, grate & firewood
      * Half-round patinated copper eaves gutter + 9 iron brackets + collector hopper + curved downspout + lead chimney flashing
      * Chamfer-stopped Normandy timber framing with ~120 wooden draw-bore trunnels, curved knee braces & bolted iron straps
      * 4 multi-pane leaded casement windows + 8 louvered/paneled shutters with scroll-tipped iron strap hinges & S-shutter dogs
      * Hand-carved 3D bas-relief Leaping River-Trout & Crossed-Oars scalloped shield plaque with 3D braided rope border
      * Beaded tongue-and-groove oak wainscoting, iron-nailed beveled oak floorboards, loft shelf & twin brass entry lanterns
  - M2 High-Stilt Lake Pier (`SM_FC_LakePier` & `_Wild`):
      * 18 organic round debarked oak tree-trunk pilings (tapered, buried to -310 cm, waterline algae band) with iron hoops & bolted collars
      * ~56 individual hand-hewn beveled deck planks with ~220+ galvanized carriage-bolt heads & scuppered wheel-guard curbs
      * 2.5-turn stanchion-wrapped 3-strand braided hemp rope swags through forged iron eye-bolts + hanging rope boat-slip bumpers
      * 4 vertical rubbed-timber boat-slip fender logs, 4 sculpted cast-iron horn cleats, 2 iron mooring rings
      * Carved angler's rod-rest rack with 4 cast antique-bronze U-cradles
      * Scroll-forged wrought-iron pier-end lantern gallows + 6-link iron chain + hexagonal antique-brass/glass fisherman's beacon

Clean Welded Continuous UV_SourceTile + Exact Per-Face 9-Set Tagging (`fc_uv_set`) -> Ready for
Cardinal 0/90-deg Packing + RTX 3080 Ti OptiX 4K Full-PBR Baking!
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

THIS_DIR = Path(__file__).resolve().parent
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, PROPS_LIB, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from fc_r2_materials_and_uv import (
    APPROVED_SOURCES,
    BLEND_DIR,
    SRC_ROOT,
    TEXTURE_SETS,
    build_source_pbr_material,
)
from hunter_lodge_weathering import bake_rich_weathering

# Shared Local Datums (UE cm, exported into Blender meters via * 0.01)
FL_Z = 50.0       # Cabin floor & veranda deck top Z (-5.65 m world)
PIER_Z = -60.0    # Pier deck top Z (-6.75 m world, +85 cm above water)
WATER_Z = -145.0  # Emerald Lake water surface Z (-7.60 m world)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


class HeroBuilder:
    """High-craft Blender 5.1 bmesh builder producing welded rectilinear UVs + exact 9-set tags + zero Z-fighting."""

    def __init__(self, name: str, seed: int = 20261217):
        self.name = name
        self.rng = random.Random(seed)
        self.parts: list[tuple[bmesh.types.BMesh, str, int]] = []  # (bm, mat_key, set_idx)
        self.colliders: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
        # Fast single-bmesh accumulation directly into one master BMesh per object (huge speedup for 100k+ tris!)
        self.bm = bmesh.new()
        self.uv_src = self.bm.loops.layers.uv.new("UV_SourceTile")
        self.set_layer = self.bm.faces.layers.int.new("fc_uv_set")
        self.mat_keys: list[str] = []
        self.mat_idx_map: dict[str, int] = {}

    def _mat_idx(self, mat_key: str) -> int:
        if mat_key not in self.mat_idx_map:
            self.mat_idx_map[mat_key] = len(self.mat_keys)
            self.mat_keys.append(mat_key)
        return self.mat_idx_map[mat_key]

    def _uv_scale_m(self, mat_key: str) -> float:
        spec = APPROVED_SOURCES.get(mat_key)
        return float(spec["uv_scale"]) if spec else 1.0

    def add_collider(self, center_cm: tuple[float, float, float], size_cm: tuple[float, float, float]):
        self.colliders.append((center_cm, size_cm))

    def _commit_temp_bm(
        self,
        tbm: bmesh.types.BMesh,
        mat_key: str,
        set_idx: int,
        xform_m: Matrix | None = None,
        uv_mode: str = "box",
        uv_long_axis: int = 0,
        uv_jitter: tuple[float, float] = (0.0, 0.0),
    ):
        """
        Finalize a watertight local primitive BMesh (in meters), apply clean welded rectilinear UVs
        so bevels stay attached to parent faces (zero fragmented micro-islands!), transform into
        world meters, and merge cleanly into `self.bm`.
        """
        # Guarantee outward winding on every primitive!
        bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
        t_uv = tbm.loops.layers.uv.get("UV_SourceTile")
        scale_m = self._uv_scale_m(mat_key)
        jx, jy = uv_jitter

        if t_uv is None:
            t_uv = tbm.loops.layers.uv.new("UV_SourceTile")
            if uv_mode == "box":
                # Clean 100% Positive-Winding, 0-Overlap, 0-Degenerate Cardinal Box Unwrap:
                # Every face projects onto its dominant cardinal plane with STRICTLY RIGHT-HANDED (u, v)
                # basis so signed 2D UV area is ALWAYS > 0 (zero inverted normals, zero zero-area slivers,
                # zero clamshell corner self-overlap!).
                # Respects `uv_long_axis` (0=X, 1=Y, 2=Z) so wood grain ALWAYS runs along the plank/post/beam length!
                # Also respects per-material `grain_axis == "V"` (rotating UV by +90 deg via (-v, u), det=+1)
                # so both U-grain (TW_WalnutPlank) and V-grain (VDV2_HewnOakAAA) align 100% with MikkTSpace tangents!
                grain_v = (APPROVED_SOURCES.get(mat_key, {}).get("grain_axis", "U") == "V")
                for f in tbm.faces:
                    n = f.normal
                    ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                    if az >= ax and az >= ay:
                        if n.z >= 0.0:
                            proj, off_u, off_v = "Z+", 0.0, 0.0
                        else:
                            proj, off_u, off_v = "Z-", 4.0, 0.0
                    elif ax >= ay and ax >= az:
                        if n.x >= 0.0:
                            proj, off_u, off_v = "X+", 8.0, 0.0
                        else:
                            proj, off_u, off_v = "X-", 12.0, 0.0
                    else:
                        if n.y >= 0.0:
                            proj, off_u, off_v = "Y+", 16.0, 0.0
                        else:
                            proj, off_u, off_v = "Y-", 20.0, 0.0

                    for l in f.loops:
                        co = l.vert.co
                        # Right-handed bases guaranteeing (du x dv) . n > 0 for ALL 6 orientations & ALL 3 long axes!
                        if proj == "Z+":
                            u, v = (co.y, -co.x) if uv_long_axis == 1 else (co.x, co.y)
                        elif proj == "Z-":
                            u, v = (co.y, co.x) if uv_long_axis == 1 else (co.x, -co.y)
                        elif proj == "X+":
                            u, v = (co.z, -co.y) if uv_long_axis == 2 else (co.y, co.z)
                        elif proj == "X-":
                            u, v = (co.z, co.y) if uv_long_axis == 2 else (-co.y, co.z)
                        elif proj == "Y+":
                            u, v = (co.z, co.x) if uv_long_axis == 2 else (-co.x, co.z)
                        else:  # Y-
                            u, v = (co.z, -co.x) if uv_long_axis == 2 else (co.x, co.z)
                        if grain_v:
                            u, v = (-v, u)
                        l[t_uv].uv = (u / scale_m + jx + off_u, v / scale_m + jy + off_v)

        if xform_m is not None:
            bmesh.ops.transform(tbm, matrix=xform_m, verts=tbm.verts)

        # Copy into master self.bm
        mi = self._mat_idx(mat_key)
        vmap = {}
        for v in tbm.verts:
            vmap[v] = self.bm.verts.new(v.co)
        for f in tbm.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.material_index = mi
            nf.smooth = f.smooth
            nf[self.set_layer] = set_idx
            for ol, nl in zip(f.loops, nf.loops):
                nl[self.uv_src].uv = ol[t_uv].uv
        tbm.free()

    def block(
        self,
        center_cm: tuple[float, float, float],
        size_cm: tuple[float, float, float],
        mat: str,
        set_idx: int,
        rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
        bevel_cm: float = 0.45,
        segments: int = 2,
        jitter_uv: bool = False,
        smooth: bool = False,
        long_axis: int | None = None,
    ):
        sx, sy, sz = size_cm[0] * 0.01, size_cm[1] * 0.01, size_cm[2] * 0.01
        tbm = bmesh.new()
        bmesh.ops.create_cube(tbm, size=1.0)
        bmesh.ops.scale(tbm, vec=(sx, sy, sz), verts=tbm.verts)
        if bevel_cm > 0.0:
            max_b = min(sx, sy, sz) * 0.36
            bev = min(bevel_cm * 0.01, max_b)
            if bev > 0.0005:
                bmesh.ops.bevel(
                    tbm,
                    geom=list(tbm.edges),
                    offset=bev,
                    offset_type="OFFSET",
                    segments=segments,
                    profile=0.5,
                    affect="EDGES",
                    clamp_overlap=True,
                )
        for f in tbm.faces:
            f.smooth = smooth
        if long_axis is None:
            _wood_mats = {
                "DarkHewnTimber", "WarmPlanedOak", "CarvedHeartwoodOak",
                "InteriorOakFloor", "WeatheredPierDeck", "WetPierTimber",
                "WildDebrisWood", "ButcherBlockOak", "WalnutEndGrain", "BambooRodShaft",
            }
            if (mat in _wood_mats) and (sz > sx and sz > sy):
                long_axis = 2
            elif sy > sx:
                long_axis = 1
            else:
                long_axis = 0
        xform = Matrix.Translation(Vector(center_cm) * 0.01) @ Euler(
            (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ"
        ).to_matrix().to_4x4()
        jv = (self.rng.uniform(0.0, 1.0), self.rng.uniform(0.0, 1.0)) if jitter_uv else (0.0, 0.0)
        self._commit_temp_bm(tbm, mat, set_idx, xform_m=xform, uv_mode="box", uv_long_axis=long_axis, uv_jitter=jv)

    def beam(
        self,
        p0_cm: tuple[float, float, float],
        p1_cm: tuple[float, float, float],
        width_cm: float,
        depth_cm: float,
        mat: str,
        set_idx: int,
        bevel_cm: float = 0.45,
        segments: int = 1,
    ):
        p0 = Vector(p0_cm) * 0.01
        p1 = Vector(p1_cm) * 0.01
        d = p1 - p0
        length = d.length
        if length < 1e-4:
            return
        mid = 0.5 * (p0 + p1)
        x_dir = d.normalized()
        up_ref = Vector((0.0, 0.0, 1.0)) if abs(x_dir.z) < 0.94 else Vector((1.0, 0.0, 0.0))
        y_dir = up_ref.cross(x_dir).normalized()
        z_dir = x_dir.cross(y_dir).normalized()
        rot_m = Matrix((
            (x_dir.x, y_dir.x, z_dir.x, 0.0),
            (x_dir.y, y_dir.y, z_dir.y, 0.0),
            (x_dir.z, y_dir.z, z_dir.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        ))
        xform = Matrix.Translation(mid) @ rot_m
        tbm = bmesh.new()
        bmesh.ops.create_cube(tbm, size=1.0)
        sx, sy, sz = length, width_cm * 0.01, depth_cm * 0.01
        bmesh.ops.scale(tbm, vec=(sx, sy, sz), verts=tbm.verts)
        bev = min(bevel_cm * 0.01, min(sy, sz) * 0.30)
        if bev > 0.0004:
            bmesh.ops.bevel(tbm, geom=list(tbm.edges), offset=bev, segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)
        self._commit_temp_bm(tbm, mat, set_idx, xform_m=xform, uv_mode="box", uv_long_axis=0, uv_jitter=(self.rng.uniform(0, 1), self.rng.uniform(0, 1)))

    def cylinder(
        self,
        p0_cm: tuple[float, float, float],
        p1_cm: tuple[float, float, float],
        r0_cm: float,
        r1_cm: float,
        mat: str,
        set_idx: int,
        segs: int = 16,
        rings: int = 1,
        organic_wobble_cm: float = 0.0,
        bevel_caps: bool = True,
    ):
        """Watertight capped cylinder/tapered log with clean single-seam cylindrical UV unwrap!"""
        p0 = Vector(p0_cm) * 0.01
        p1 = Vector(p1_cm) * 0.01
        d = p1 - p0
        length = d.length
        if length < 1e-4:
            return
        z_dir = d.normalized()
        ref = Vector((1.0, 0.0, 0.0)) if abs(z_dir.x) < 0.9 else Vector((0.0, 1.0, 0.0))
        x_dir = ref.cross(z_dir).normalized()
        y_dir = z_dir.cross(x_dir).normalized()
        rot_m = Matrix((
            (x_dir.x, y_dir.x, z_dir.x, 0.0),
            (x_dir.y, y_dir.y, z_dir.y, 0.0),
            (x_dir.z, y_dir.z, z_dir.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        ))
        xform = Matrix.Translation(p0) @ rot_m

        tbm = bmesh.new()
        t_uv = tbm.loops.layers.uv.new("UV_SourceTile")
        scale_m = self._uv_scale_m(mat)
        jx, jy = self.rng.uniform(0.0, 1.0), self.rng.uniform(0.0, 1.0)
        circum = math.pi * (r0_cm + r1_cm) * 0.01

        ring_verts = []
        n_rings = max(1, rings)
        ph_x = self.rng.uniform(0.0, 6.28)
        ph_y = self.rng.uniform(0.0, 6.28)
        # Add clean chamfer rings near both caps (t_eps) so smooth wall normals NEVER bleed into flat end caps!
        t_eps = min(0.03, 0.008 / max(length, 1e-4))
        t_list = [0.0]
        if bevel_caps and length > 0.025:
            t_list.append(t_eps)
        for ri in range(1, n_rings):
            t_list.append(ri / n_rings)
        if bevel_caps and length > 0.025:
            t_list.append(1.0 - t_eps)
        t_list.append(1.0)

        for idx_t, t in enumerate(t_list):
            z = t * length
            r = (r0_cm + (r1_cm - r0_cm) * t) * 0.01
            if bevel_caps and (idx_t == 0 or idx_t == len(t_list) - 1) and length > 0.025:
                r *= 0.94
            wob = organic_wobble_cm * 0.01 * math.sin(t * math.pi)
            ox = wob * math.sin(t * 4.2 + ph_x)
            oy = wob * math.cos(t * 3.7 + ph_y)
            row = []
            for si in range(segs):
                ang = (si / segs) * 2.0 * math.pi
                r_loc = r * (1.0 + (0.025 * math.sin(ang * 3.0 + ph_x) if organic_wobble_cm > 0 else 0.0))
                row.append(tbm.verts.new((ox + math.cos(ang) * r_loc, oy + math.sin(ang) * r_loc, z)))
            ring_verts.append((t, row))

        # Side quads with continuous right-handed cylindrical UVs (pure quads -> 100% valid MikkTSpace tangents!)
        for ri in range(len(ring_verts) - 1):
            t0, row0 = ring_verts[ri]
            t1, row1 = ring_verts[ri + 1]
            v0_uv = (t0 * length) / scale_m + jy
            v1_uv = (t1 * length) / scale_m + jy
            is_chamfer = bevel_caps and (ri == 0 or ri == len(ring_verts) - 2) and length > 0.025
            for si in range(segs):
                sn = (si + 1) % segs
                u0_uv = (si / segs) * circum / scale_m + jx
                u1_uv = ((si + 1) / segs) * circum / scale_m + jx
                f = tbm.faces.new((row0[si], row0[sn], row1[sn], row1[si]))
                f.smooth = not is_chamfer
                uvs = ((u0_uv, v0_uv), (u1_uv, v0_uv), (u1_uv, v1_uv), (u0_uv, v1_uv))
                for l, uv in zip(f.loops, uvs):
                    l[t_uv].uv = uv

        # Pure TRIANGULATED center-fan end caps (ZERO N-gons! MikkTSpace tangents 100% exact!)
        v_bot_c = tbm.verts.new((0.0, 0.0, 0.0))
        v_top_c = tbm.verts.new((0.0, 0.0, length))
        r_bot_m = r0_cm * 0.01
        r_top_m = r1_cm * 0.01
        for si in range(segs):
            sn = (si + 1) % segs
            # Bottom cap (outward normal -Z -> right-handed winding v_bot_c, row0[sn], row0[si])
            fb = tbm.faces.new((v_bot_c, ring_verts[0][1][sn], ring_verts[0][1][si]))
            fb.smooth = False
            for l in fb.loops:
                l[t_uv].uv = (l.vert.co.x / scale_m + jx + 6.0, -l.vert.co.y / scale_m + jy)
            # Top cap (outward normal +Z -> right-handed winding v_top_c, row[-1][si], row[-1][sn])
            ft = tbm.faces.new((v_top_c, ring_verts[-1][1][si], ring_verts[-1][1][sn]))
            ft.smooth = False
            for l in ft.loops:
                l[t_uv].uv = (l.vert.co.x / scale_m + jx + 12.0, l.vert.co.y / scale_m + jy)

        self._commit_temp_bm(tbm, mat, set_idx, xform_m=xform, uv_mode="custom")

    def torus(
        self,
        center_cm: tuple[float, float, float],
        major_r_cm: float,
        minor_r_cm: float,
        mat: str,
        set_idx: int,
        axis: str = "Z",
        major_segs: int = 18,
        minor_segs: int = 10,
    ):
        R = major_r_cm * 0.01
        r = minor_r_cm * 0.01
        tbm = bmesh.new()
        t_uv = tbm.loops.layers.uv.new("UV_SourceTile")
        scale_m = self._uv_scale_m(mat)
        grid = []
        for i in range(major_segs):
            a = (i / major_segs) * 2.0 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            ring = []
            for j in range(minor_segs):
                b = (j / minor_segs) * 2.0 * math.pi
                cb, sb = math.cos(b), math.sin(b)
                rr = R + r * cb
                ring.append(tbm.verts.new((rr * ca, rr * sa, r * sb)))
            grid.append(ring)
        for i in range(major_segs):
            inxt = (i + 1) % major_segs
            for j in range(minor_segs):
                jnxt = (j + 1) % minor_segs
                f = tbm.faces.new((grid[i][j], grid[inxt][j], grid[inxt][jnxt], grid[i][jnxt]))
                f.smooth = True
                u0, u1 = (i / major_segs) * (2 * math.pi * R) / scale_m, ((i + 1) / major_segs) * (2 * math.pi * R) / scale_m
                v0, v1 = (j / minor_segs) * (2 * math.pi * r) / scale_m, ((j + 1) / minor_segs) * (2 * math.pi * r) / scale_m
                for l, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    l[t_uv].uv = uv
        rot = Matrix.Identity(4)
        if axis == "X":
            rot = Matrix.Rotation(math.radians(90.0), 4, "Y")
        elif axis == "Y":
            rot = Matrix.Rotation(math.radians(90.0), 4, "X")
        xform = Matrix.Translation(Vector(center_cm) * 0.01) @ rot
        self._commit_temp_bm(tbm, mat, set_idx, xform_m=xform, uv_mode="custom")

    def tube_path(
        self,
        pts_cm: list[tuple[float, float, float]],
        radius_cm: float,
        mat: str,
        set_idx: int,
        segs: int = 10,
        cyclic: bool = False,
        twist_strands: int = 0,
        pitch_cm: float = 10.0,
    ):
        """
        Sweep a smooth watertight tube (or 3-strand twisted braided rope if twist_strands==3!)
        along arbitrary 3D polyline with continuous cylindrical UV mapping!
        """
        if len(pts_cm) < 2:
            return
        pts = [Vector(p) * 0.01 for p in pts_cm]
        r_m = radius_cm * 0.01
        scale_m = self._uv_scale_m(mat)

        # Compute parallel-transport frames (Bishop frames -> zero sudden twist flips!)
        n_pts = len(pts)
        tangents = []
        for i in range(n_pts):
            if cyclic:
                t = pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]
            elif i == 0:
                t = pts[1] - pts[0]
            elif i == n_pts - 1:
                t = pts[-1] - pts[-2]
            else:
                t = pts[i + 1] - pts[i - 1]
            tangents.append(t.normalized() if t.length > 1e-6 else Vector((1, 0, 0)))

        normals = []
        ref = Vector((0, 0, 1)) if abs(tangents[0].z) < 0.9 else Vector((1, 0, 0))
        n0 = tangents[0].cross(ref).normalized()
        normals.append(n0)
        for i in range(1, n_pts):
            prev_n = normals[-1]
            t = tangents[i]
            proj = prev_n - t * prev_n.dot(t)
            if proj.length < 1e-5:
                ref2 = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
                proj = t.cross(ref2)
            normals.append(proj.normalized())

        # Cumulative arc length for accurate rope pitch & UV V
        arc = [0.0]
        for i in range(1, n_pts):
            arc.append(arc[-1] + (pts[i] - pts[i - 1]).length)

        strands = max(1, twist_strands)
        strand_r = r_m * (0.41 if strands == 3 else 1.0)
        orbit_r = r_m * (0.68 if strands == 3 else 0.0)
        pitch_m = max(pitch_cm * 0.01, 0.02)

        for st in range(strands):
            phase0 = (st / strands) * 2.0 * math.pi
            tbm = bmesh.new()
            t_uv = tbm.loops.layers.uv.new("UV_SourceTile")
            rings = []
            for i in range(n_pts):
                t_vec = tangents[i]
                n_vec = normals[i]
                b_vec = t_vec.cross(n_vec).normalized()
                tw_ang = phase0 + (arc[i] / pitch_m) * 2.0 * math.pi
                c_pt = pts[i] + (n_vec * math.cos(tw_ang) + b_vec * math.sin(tw_ang)) * orbit_r
                ring = []
                for k in range(segs):
                    ang = (k / segs) * 2.0 * math.pi
                    p = c_pt + (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * strand_r
                    ring.append(tbm.verts.new(p))
                rings.append(ring)

            n_seg_len = n_pts if cyclic else (n_pts - 1)
            circ = 2.0 * math.pi * strand_r
            for i in range(n_seg_len):
                inxt = (i + 1) % n_pts
                v0 = arc[i] / scale_m
                v1 = (arc[inxt] if inxt > i else (arc[-1] + (pts[0] - pts[-1]).length)) / scale_m
                for k in range(segs):
                    knxt = (k + 1) % segs
                    u0 = (k / segs) * circ / scale_m
                    u1 = ((k + 1) / segs) * circ / scale_m
                    f = tbm.faces.new((rings[i][k], rings[i][knxt], rings[inxt][knxt], rings[inxt][k]))
                    f.smooth = True
                    for l, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                        l[t_uv].uv = uv

            if not cyclic:
                # Pure TRIANGULATED center-fan rope end caps (ZERO N-gons!)
                c0 = sum((v.co for v in rings[0]), Vector((0, 0, 0))) / len(rings[0])
                c1 = sum((v.co for v in rings[-1]), Vector((0, 0, 0))) / len(rings[-1])
                vc0 = tbm.verts.new(c0)
                vc1 = tbm.verts.new(c1)
                for k in range(segs):
                    kn = (k + 1) % segs
                    a0 = (k / segs) * 2.0 * math.pi
                    a1 = ((k + 1) / segs) * 2.0 * math.pi
                    f0 = tbm.faces.new((vc0, rings[0][kn], rings[0][k]))
                    f0.smooth = False
                    for l, uv in zip(f0.loops, ((0.5, 0.5), (0.5 + 0.05 * math.cos(a1), 0.5 + 0.05 * math.sin(a1)), (0.5 + 0.05 * math.cos(a0), 0.5 + 0.05 * math.sin(a0)))):
                        l[t_uv].uv = uv
                    f1 = tbm.faces.new((vc1, rings[-1][k], rings[-1][kn]))
                    f1.smooth = False
                    for l, uv in zip(f1.loops, ((0.7, 0.5), (0.7 + 0.05 * math.cos(a0), 0.5 + 0.05 * math.sin(a0)), (0.7 + 0.05 * math.cos(a1), 0.5 + 0.05 * math.sin(a1)))):
                        l[t_uv].uv = uv
            self._commit_temp_bm(tbm, mat, set_idx, xform_m=None, uv_mode="custom")

    def prism_verts(self, verts_cm: list[tuple[float, float, float]], faces: list[tuple[int, ...]], mat: str, set_idx: int, long_axis: int = 1, smooth: bool = False, bevel_cm: float = 0.0, segments: int = 2):
        tbm = bmesh.new()
        bvs = [tbm.verts.new(Vector(v) * 0.01) for v in verts_cm]
        for fi in faces:
            f = tbm.faces.new([bvs[idx] for idx in fi])
            f.smooth = smooth
        bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces[:])
        if bevel_cm > 0.0:
            bmesh.ops.bevel(
                tbm,
                geom=list(tbm.edges),
                offset=bevel_cm * 0.01,
                segments=segments,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
            bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces[:])
        self._commit_temp_bm(tbm, mat, set_idx, xform_m=None, uv_mode="box", uv_long_axis=long_axis)

    def add_fieldstone_course_strip(
        self,
        axis: str,
        fixed_coord_cm: float,
        out_dir: float,
        u0_cm: float,
        u1_cm: float,
        z0_cm: float,
        z1_cm: float,
        n_rows: int,
        avg_w_cm: float,
        depth_cm: float,
        set_idx: int,
        mat: str = "AshlarStone",
        mat_alt: str = "FieldstoneRubble",
        gap_cm: float = 1.2,
    ):
        """
        Lay individually beveled, running-bond fieldstone/ashlar blocks along a wall face!
        Every block protrudes slightly differently (+0..1.4 cm) for crisp real 3D mortar shadows
        and exact 0.0 cm^2 coplanar Z-fighting against the recessed inner mortar core!
        """
        row_h = (z1_cm - z0_cm) / n_rows
        for ri in range(n_rows):
            rz_lo = z0_cm + ri * row_h + 0.5 * gap_cm
            rz_hi = z0_cm + (ri + 1) * row_h - 0.5 * gap_cm
            bh = max(4.0, rz_hi - rz_lo)
            zc = 0.5 * (rz_lo + rz_hi)
            u = u0_cm + (0.45 * avg_w_cm if (ri % 2 == 1) else 0.0)
            # Fill leading half-block on odd rows (embed back -1.4 cm inside mortar core -> 0.0 cm^2 coplanar!)
            if ri % 2 == 1 and (u - u0_cm) > 10.0:
                w0 = (u - u0_cm) - gap_cm
                if w0 > 6.0:
                    uc = u0_cm + 0.5 * gap_cm + 0.5 * w0
                    d_var = depth_cm + self.rng.uniform(-0.5, 0.9)
                    fc = fixed_coord_cm + out_dir * (0.5 * d_var - 1.4)
                    pos = (fc, uc, zc) if axis == "X" else (uc, fc, zc)
                    sz = (d_var, w0, bh) if axis == "X" else (w0, d_var, bh)
                    self.block(pos, sz, mat if self.rng.random() > 0.35 else mat_alt, set_idx, bevel_cm=1.1, segments=2, jitter_uv=True)
            while u < u1_cm - 6.0:
                w_try = avg_w_cm * self.rng.uniform(0.76, 1.28)
                u_end = min(u1_cm - 0.5 * gap_cm, u + w_try)
                bw = u_end - (u + 0.5 * gap_cm)
                if bw < 6.0:
                    break
                uc = u + 0.5 * gap_cm + 0.5 * bw
                d_var = depth_cm + self.rng.uniform(-0.6, 1.1)
                fc = fixed_coord_cm + out_dir * (0.5 * d_var - 1.4)
                pos = (fc, uc, zc) if axis == "X" else (uc, fc, zc)
                sz = (d_var, bw, bh) if axis == "X" else (bw, d_var, bh)
                m_use = mat if self.rng.random() > 0.32 else mat_alt
                self.block(pos, sz, m_use, set_idx, bevel_cm=1.15, segments=2, jitter_uv=True)
                u = u_end + 0.5 * gap_cm

    def finalize_object(
        self,
        ground_mud_cm: float = 0.0,
        deck_mud_z_cm: float | None = None,
        stain_zones: list | None = None,
        wear_zones: list | None = None,
        ao_radius_m: float = 0.42,
    ) -> bpy.types.Object:
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.update()

        obj = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(obj)
        for mk in self.mat_keys:
            mat = build_source_pbr_material(f"SrcMat_{mk}", mk)
            me.materials.append(mat)

        # Bake rich 14-ray multi-island BVH vertex color ('Col') to drive procedural moss/soot/AO into 4K BaseColor!
        bake_rich_weathering(
            obj,
            ground_mud_cm=ground_mud_cm,
            deck_mud_z_cm=deck_mud_z_cm,
            ao_radius_m=ao_radius_m,
            stain_zones=stain_zones or [],
            wear_zones=wear_zones or [],
        )
        return obj


# =============================================================================
# SHARED HERO SUB-ASSEMBLIES (3A MACRO DETAIL!)
# =============================================================================

def add_hex_fisherman_lantern(
    b: HeroBuilder,
    hang_pt_cm: tuple[float, float, float],
    set_idx: int,
    chain_links: int = 4,
    scale: float = 1.0,
    lit: bool = True,
):
    """Build a detailed 6-sided antique-brass & wavy-glass fisherman's lantern suspended by interlocking iron chain links!"""
    hx, hy, hz = hang_pt_cm
    s = scale
    # Interlocking forged iron chain links descending from hang_pt
    link_step = 4.2 * s
    for li in range(chain_links):
        lz = hz - (li + 0.5) * link_step
        b.torus((hx, hy, lz), 2.3 * s, 0.55 * s, "ForgedIron", set_idx, axis=("X" if li % 2 == 0 else "Y"), major_segs=14, minor_segs=8)

    top_z = hz - chain_links * link_step
    # Top brass bail ring + stepped ventilator dome + rain cap (overlap joints by 0.7 cm -> 0.0 cm^2 cap Z-fight!)
    b.torus((hx, hy, top_z - 1.5 * s), 2.6 * s, 0.55 * s, "AntiqueBrass", set_idx, axis="X", major_segs=14, minor_segs=8)
    b.cylinder((hx, hy, top_z - 6.7 * s), (hx, hy, top_z - 3.0 * s), 5.2 * s, 2.2 * s, "AntiqueBrass", set_idx, segs=12)
    b.cylinder((hx, hy, top_z - 12.6 * s), (hx, hy, top_z - 5.9 * s), 13.5 * s, 5.4 * s, "PatinatedCopper", set_idx, segs=6)
    b.cylinder((hx, hy, top_z - 14.0 * s), (hx, hy, top_z - 11.7 * s), 14.2 * s, 14.2 * s, "AntiqueBrass", set_idx, segs=6)

    # 6 slender brass corner mullions framing beveled glass lantern cage (embedded 0.8 cm into top/bottom rims!)
    cage_top = top_z - 13.8 * s
    cage_bot = top_z - 34.5 * s
    r_cage = 10.6 * s
    for k in range(6):
        ang = math.radians(k * 60.0 + 30.0)
        mx = hx + math.cos(ang) * r_cage
        my = hy + math.sin(ang) * r_cage
        b.cylinder((mx, my, cage_bot - 0.8 * s), (mx, my, cage_top + 0.8 * s), 0.72 * s, 0.72 * s, "AntiqueBrass", set_idx, segs=8)

    # 6 translucent antique glass lantern panes (dedicated Glass slot, set_idx=-1)
    for k in range(6):
        a0 = math.radians(k * 60.0 + 30.0)
        a1 = math.radians((k + 1) * 60.0 + 30.0)
        am = 0.5 * (a0 + a1)
        px = hx + math.cos(am) * (r_cage * 0.84)
        py = hy + math.sin(am) * (r_cage * 0.84)
        w_pane = 2.0 * r_cage * math.sin(math.radians(30.0)) * 0.82
        b.block(
            (px, py, 0.5 * (cage_top + cage_bot)),
            (0.55 * s, w_pane, (cage_top - cage_bot) - 1.4 * s),
            "AntiqueGlass",
            -1,
            rot_deg=(0.0, 0.0, math.degrees(am)),
            bevel_cm=0.05,
            segments=1,
        )

    # Bottom stepped brass oil reservoir & base finial (overlap joints cleanly -> 0.0 cm^2!)
    b.cylinder((hx, hy, cage_bot - 2.6 * s), (hx, hy, cage_bot + 0.4 * s), 12.2 * s, 12.6 * s, "AntiqueBrass", set_idx, segs=6)
    b.cylinder((hx, hy, cage_bot - 8.4 * s), (hx, hy, cage_bot - 1.9 * s), 9.4 * s, 11.4 * s, "AntiqueBrass", set_idx, segs=12)
    b.cylinder((hx, hy, cage_bot - 11.2 * s), (hx, hy, cage_bot - 7.7 * s), 1.8 * s, 5.2 * s, "AntiqueBrass", set_idx, segs=10)

    # Glowing oil-wick mantle inside cage (Restored state)
    if lit:
        b.cylinder((hx, hy, cage_bot + 0.2 * s), (hx, hy, cage_bot + 4.4 * s), 3.4 * s, 2.8 * s, "AntiqueBrass", set_idx, segs=10)
        b.cylinder((hx, hy, cage_bot + 3.8 * s), (hx, hy, cage_bot + 12.5 * s), 2.4 * s, 1.3 * s, "LanternGlow", -1, segs=12)


def add_sculpted_trout_crest_plaque(
    b: HeroBuilder,
    center_cm: tuple[float, float, float],
    set_idx: int,
    facing_x: float = 1.0,
    broken: bool = False,
):
    """
    Masterpiece hand-carved 3D bas-relief nautical emblem:
      - Molded scalloped shield backing with 3D braided rope rim
      - Crossed turned-handle wooden oars with beveled blades & brass tip ferrules
      - High-resolution smooth sculpted S-curved leaping river trout with dorsal, caudal, pectoral & anal fins!
    """
    cx, cy, cz = center_cm
    fx = facing_x
    tilt = 14.0 if broken else 0.0

    # 1. Crossed turned-handle oars behind shield (strictly offset at fx*(-5.5) -> clear of gable wall!)
    for sign in (-1.0, 1.0):
        ang = math.radians(sign * 34.0 + tilt)
        dy_l, dz_l = math.cos(ang), math.sin(ang)
        ox = cx - fx * 4.8 + (0.0 if sign < 0 else fx * 3.4)  # staggered 3.4 cm in X -> 0.0 cm^2 oar-crossing Z-fight!
        # Turned oar shaft
        p0 = (ox, cy - dy_l * 74.0, cz - dz_l * 74.0)
        p1 = (ox, cy + dy_l * 52.0, cz + dz_l * 52.0)
        b.cylinder(p0, p1, 2.1, 2.4, "CarvedHeartwoodOak", set_idx, segs=12)
        # Turned grip pommel
        p_grip = (ox, cy - dy_l * 82.0, cz - dz_l * 82.0)
        b.cylinder(p_grip, p0, 1.5, 2.0, "DarkHewnTimber", set_idx, segs=10)
        # Beveled oar blade + brass tip band
        bm_c = (ox, cy + dy_l * 66.0, cz + dz_l * 66.0)
        b.block(bm_c, (2.2, 34.0, 11.2), "CarvedHeartwoodOak", set_idx, rot_deg=(math.degrees(ang), 0.0, 0.0), bevel_cm=0.55, segments=2)
        bf_c = (ox, cy + dy_l * 83.2, cz + dz_l * 83.2)
        b.block(bf_c, (2.5, 3.2, 11.6), "AntiqueBrass", set_idx, rot_deg=(math.degrees(ang), 0.0, 0.0), bevel_cm=0.2, segments=1)

    # 2. Scalloped oak heraldic shield backing (front plane @ cx + fx*2.0)
    b.block((cx + fx * 1.4, cy, cz), (4.2, 74.0, 48.0), "DarkHewnTimber", set_idx, rot_deg=(tilt, 0.0, 0.0), bevel_cm=1.2, segments=2)
    b.block((cx + fx * 3.8, cy, cz), (2.4, 64.0, 39.0), "CarvedHeartwoodOak", set_idx, rot_deg=(tilt, 0.0, 0.0), bevel_cm=0.75, segments=2)

    # 3D Braided Rope Frame wrapping the plaque perimeter!
    rope_pts = []
    n_rp = 32
    for k in range(n_rp):
        ang = (k / n_rp) * 2.0 * math.pi
        # Superellipse shield border (smooth rounded rectangle!)
        ca, sa = math.cos(ang), math.sin(ang)
        sy_r = math.copysign(abs(ca) ** 0.72, ca) * 33.5
        sz_r = math.copysign(abs(sa) ** 0.72, sa) * 20.5
        if broken and k in (14, 15, 16):
            sz_r -= 2.2
        rope_pts.append((cx + fx * 5.2, cy + sy_r, cz + sz_r))
    b.tube_path(rope_pts, radius_cm=1.7, mat="BraidedHempRope", set_idx=set_idx, segs=8, cyclic=True, twist_strands=3, pitch_cm=7.5)

    # 4 Brass corner rosette studs on shield frame
    for sy_b in (-27.0, 27.0):
        for sz_b in (-15.0, 15.0):
            b.cylinder((cx + fx * 4.4, cy + sy_b, cz + sz_b), (cx + fx * 6.5, cy + sy_b, cz + sz_b), 1.6, 1.3, "AntiqueBrass", set_idx, segs=10)

    # 3. High-Resolution Sculpted 3D Leaping River Trout (smooth S-curve body + carved fins + bronze eye!)
    # Spine from tail (-24 cm Y) to nose (+24 cm Y) arching upward in mid-leap!
    t_prof = [
        # (u_y_cm, z_arch_cm, half_height_cm, thickness_x_cm)
        (-22.0, -5.5, 1.8, 1.2),
        (-16.0, -0.5, 4.4, 2.4),
        (-9.0, 4.6, 7.6, 3.8),
        (-1.0, 7.4, 8.9, 4.6),
        (7.5, 6.8, 8.4, 4.5),
        (15.0, 3.4, 6.6, 3.7),
        (21.0, -0.6, 4.2, 2.6),
        (25.0, -2.8, 1.6, 1.2),
    ]
    tbm = bmesh.new()
    t_uv = tbm.loops.layers.uv.new("UV_SourceTile")
    n_seg = 14
    rings = []
    for idx, (uy, uz, hh, tx) in enumerate(t_prof):
        ring = []
        for k in range(n_seg):
            ang = (k / n_seg) * 2.0 * math.pi
            # Elliptical bas-relief fish cross-section protruding cleanly forward from plaque face!
            px = (cx + fx * (5.6 + tx * (0.45 + 0.55 * math.cos(ang)))) * 0.01
            py = (cy + uy) * 0.01
            pz = (cz + uz + hh * math.sin(ang)) * 0.01
            ring.append(tbm.verts.new((px, py, pz)))
        rings.append((idx / (len(t_prof) - 1), ring))

    for i in range(len(rings) - 1):
        u0, r0 = rings[i]
        u1, r1 = rings[i + 1]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = tbm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.smooth = True
            for l, uv in zip(f.loops, ((u0 * 0.7, k / n_seg * 0.4), (u0 * 0.7, (k + 1) / n_seg * 0.4), (u1 * 0.7, (k + 1) / n_seg * 0.4), (u1 * 0.7, k / n_seg * 0.4))):
                l[t_uv].uv = uv
    # Triangulated nose & tail caps (ZERO N-gons!)
    c_tail = sum((v.co for v in rings[0][1]), Vector((0, 0, 0))) / n_seg
    c_nose = sum((v.co for v in rings[-1][1]), Vector((0, 0, 0))) / n_seg
    vt_c = tbm.verts.new(c_tail)
    vn_c = tbm.verts.new(c_nose)
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        a0, a1 = (k / n_seg) * 6.28, ((k + 1) / n_seg) * 6.28
        ft_f = tbm.faces.new((vt_c, rings[0][1][kn], rings[0][1][k]))
        fn_f = tbm.faces.new((vn_c, rings[-1][1][k], rings[-1][1][kn]))
        for cf, ox_u in ((ft_f, 0.85), (fn_f, 0.92)):
            cf.smooth = False
            for l, uv in zip(cf.loops, ((ox_u, 0.5), (ox_u + 0.03 * math.cos(a0), 0.5 + 0.03 * math.sin(a0)), (ox_u + 0.03 * math.cos(a1), 0.5 + 0.03 * math.sin(a1)))):
                l[t_uv].uv = uv
    b._commit_temp_bm(tbm, "CarvedHeartwoodOak", set_idx, xform_m=None, uv_mode="custom")

    # Sculpted Tapered Multi-Ray Flared Caudal Tail Fin, Sweeping Dorsal Fin & Pectoral/Anal Fins (NO blocky rectangles!)
    def _add_sculpted_fin(pts_yz: list[tuple[float, float]], x_base: float, thick_cm: float):
        """Extrude a clean tapered beveled polygon fin in the YZ plane at X=x_base (triangulated fans -> 0 N-gons!)."""
        n_p = len(pts_yz)
        tbm_f = bmesh.new()
        t_uv_f = tbm_f.loops.layers.uv.new("UV_SourceTile")
        x0 = (x_base - fx * 0.5 * thick_cm) * 0.01
        x1 = (x_base + fx * 0.5 * thick_cm) * 0.01
        v_back = [tbm_f.verts.new((x0, (cy + py) * 0.01, (cz + pz) * 0.01)) for py, pz in pts_yz]
        v_front = [tbm_f.verts.new((x1, (cy + py) * 0.01, (cz + pz) * 0.01)) for py, pz in pts_yz]
        cy_m = sum(py for py, _ in pts_yz) / n_p
        cz_m = sum(pz for _, pz in pts_yz) / n_p
        vc_b = tbm_f.verts.new((x0, (cy + cy_m) * 0.01, (cz + cz_m) * 0.01))
        vc_f = tbm_f.verts.new((x1, (cy + cy_m) * 0.01, (cz + cz_m) * 0.01))
        for k in range(n_p):
            kn = (k + 1) % n_p
            fb = tbm_f.faces.new((vc_b, v_back[kn], v_back[k]))
            ff = tbm_f.faces.new((vc_f, v_front[k], v_front[kn]))
            fs = tbm_f.faces.new((v_back[k], v_back[kn], v_front[kn], v_front[k]))
            for cf, ox in ((ff, 0.0), (fb, 2.0), (fs, 4.0)):
                cf.smooth = False
                for l in cf.loops:
                    l[t_uv_f].uv = ((l.vert.co.y - cy * 0.01) / 0.45 + ox, (l.vert.co.z - cz * 0.01) / 0.45)
        b._commit_temp_bm(tbm_f, "CarvedHeartwoodOak", set_idx, xform_m=None, uv_mode="custom")

    # Forked flared caudal tail fin
    _add_sculpted_fin([(-20.0, -4.0), (-29.5, 2.5), (-32.0, -3.5), (-27.0, -7.2), (-31.5, -13.5), (-23.0, -14.0), (-19.5, -7.2)], cx + fx * 6.8, 1.8)
    # Sweeping curved dorsal fin
    _add_sculpted_fin([(-8.5, 9.5), (-6.0, 17.5), (1.0, 19.0), (6.5, 16.5), (8.0, 10.5)], cx + fx * 7.0, 1.6)
    # Swept ventral pectoral fin
    _add_sculpted_fin([(4.5, -1.5), (12.5, 0.5), (11.0, -6.5), (4.0, -8.2)], cx + fx * 8.4, 1.8)
    # Rear adipose & anal fins
    _add_sculpted_fin([(-14.5, -3.0), (-8.5, -2.5), (-10.5, -8.5), (-15.0, -7.2)], cx + fx * 7.0, 1.4)
    # Carved gill arc + burnished brass trout eye!
    b.cylinder((cx + fx * 9.8, cy + 16.5, cz + 2.6), (cx + fx * 11.4, cy + 16.5, cz + 2.6), 1.35, 1.05, "AntiqueBrass", set_idx, segs=12)


def add_shuttered_casement_window(
    b: HeroBuilder,
    center_cm: tuple[float, float, float],
    wall_axis: str,
    out_dir: float,
    set_frame: int,
    set_hero: int,
    wild: bool = False,
    shutter_broken: bool = False,
    w_cm: float = 112.0,
    h_cm: float = 128.0,
    wall_t: float = 20.0,
):
    """
    Detailed Normandy casement window:
      - Deep chamfered limestone/oak sill with carved underside drip ledge
      - Molded surround frame, central beveled mullion, cross transom & fine iron lead cames
      - Wrought-iron interior casement stay bar & bronze latch handle
      - Pair of louvered/framed oak shutters with scroll-tipped forged iron strap hinges, pintles & S-shutter dogs!
    """
    cx, cy, cz = center_cm
    hw, hh = 0.5 * w_cm, 0.5 * h_cm
    ft = wall_t + 6.4

    def _p(out_off: float, u_off: float, z_off: float) -> tuple[float, float, float]:
        if wall_axis == "X":
            return (cx + out_dir * out_off, cy + u_off, cz + z_off)
        return (cx + u_off, cy + out_dir * out_off, cz + z_off)

    def _sz(d_out: float, d_u: float, d_z: float) -> tuple[float, float, float]:
        return (d_out, d_u, d_z) if wall_axis == "X" else (d_u, d_out, d_z)

    # Outer timber surround jambs + heavy header lintel + projecting stone sill with twin corbels
    b.block(_p(0.0, 0.0, hh + 5.6), _sz(ft + 2.6, w_cm + 22.0, 12.0), "DarkHewnTimber", set_frame, bevel_cm=0.65, segments=2)
    b.block(_p(out_dir * 0.0 + 3.2, 0.0, -hh - 5.8), _sz(ft + 10.0, w_cm + 24.0, 11.4), "ChiseledFlagstone", 0, bevel_cm=0.8, segments=2)
    for su in (-hw + 12.0, hw - 12.0):
        b.block(_p(14.5, su, -hh - 14.5), _sz(12.0, 10.5, 11.0), "ChiseledFlagstone", 0, bevel_cm=0.65, segments=2)
    for su in (-hw - 5.2, hw + 5.2):
        b.block(_p(0.0, su, 0.0), _sz(ft, 11.0, h_cm + 2.0), "DarkHewnTimber", set_frame, bevel_cm=0.55, segments=2)

    # Recessed inner oak casement sash frames (double-leaf casement!)
    b.block(_p(0.0, 0.0, 0.0), _sz(7.4, 7.6, h_cm - 2.0), "WarmPlanedOak", set_hero, bevel_cm=0.35, segments=1)
    b.block(_p(0.0, 0.0, 12.0), _sz(6.4, w_cm - 4.0, 6.4), "WarmPlanedOak", set_hero, bevel_cm=0.3, segments=1)
    # Slender forged-iron leaded glass cames (3x4 leaded panes!)
    for su in (-0.25 * w_cm, 0.25 * w_cm):
        b.block(_p(0.0, su, 0.0), _sz(2.6, 1.8, h_cm - 4.0), "ForgedIron", set_hero, bevel_cm=0.1, segments=1)
    for sz_c in (-0.30 * h_cm, -0.04 * h_cm, 0.30 * h_cm):
        b.block(_p(0.0, 0.0, sz_c), _sz(2.6, w_cm - 4.0, 1.8), "ForgedIron", set_hero, bevel_cm=0.1, segments=1)

    # Translucent Antique Wavy Glass Pane (dedicated Glass slot, set_idx=-1)
    b.block(_p(0.0, 0.0, 0.0), _sz(1.0, w_cm - 4.0, h_cm - 4.0), "AntiqueGlass", -1, bevel_cm=0.0, segments=1)

    # Interior bronze casement latch handle + iron stay bar
    b.block(_p(-4.5, 2.0, -6.0), _sz(3.2, 2.2, 11.0), "AntiqueBrass", set_hero, bevel_cm=0.2, segments=1)
    b.block(_p(-5.2, 14.0, -hh + 6.0), _sz(2.0, 22.0, 1.8), "ForgedIron", set_hero, bevel_cm=0.1, segments=1)

    # Exterior Paneled & Louvered Oak Shutters (open flat against exterior wall, with wrought-iron strap hinges!)
    sh_w = hw - 3.5
    sh_h = h_cm - 3.0
    sh_out = 0.5 * wall_t + 6.2
    for side in (-1.0, 1.0):
        u_sh = side * (hw + 0.5 * sh_w + 5.8)
        if wild and shutter_broken and side > 0:
            # Crooked 3-board walnut shutter dangling askew off its lower rusted iron hinge (matching Restored detail!)
            _rng_save = b.rng.getstate()
            tilt_sh = 14.0
            rot_sh = (tilt_sh, 0.0, 0.0) if wall_axis == "X" else (0.0, -tilt_sh, 0.0)
            rad_sh = math.radians(tilt_sh)
            cs_sh, sn_sh = math.cos(rad_sh), math.sin(rad_sh)
            cu_sh, cz_sh = u_sh - 3.0, -6.0

            def _sp(dx_o: float, du_l: float, dz_l: float):
                # Rotate (du_l, dz_l) in wall plane by tilt_sh around broken shutter center!
                ru = cu_sh + du_l * cs_sh - dz_l * sn_sh
                rz = cz_sh + du_l * sn_sh + dz_l * cs_sh
                return _p(sh_out + 1.5 + dx_o, ru, rz)

            inner_w = sh_w - 15.8
            sb_w = inner_w / 3.0
            for sbi in range(3):
                du_b = -0.5 * inner_w + (sbi + 0.5) * sb_w
                b.block(_sp(0.0, du_b, 0.0), _sz(2.5, sb_w - 0.45, sh_h - 10.0), "WildDebrisWood", 12, rot_deg=rot_sh, bevel_cm=0.28, segments=1, jitter_uv=True, long_axis=2)
            for st_s in (-1.0, 1.0):
                b.block(_sp(0.4, st_s * (0.5 * sh_w - 4.2), 0.0), _sz(4.0, 8.2, sh_h), "WildDebrisWood", 12, rot_deg=rot_sh, bevel_cm=0.35, segments=1, jitter_uv=True, long_axis=2)
            for rl_z in (-0.5 * sh_h + 4.5, 0.0, 0.5 * sh_h - 4.5):
                b.block(_sp(0.6, 0.0, rl_z), _sz(4.2, sh_w - 16.0, 8.6), "WildDebrisWood", 12, rot_deg=rot_sh, bevel_cm=0.35, segments=1, jitter_uv=True)
            for hz in (-0.34 * sh_h, 0.34 * sh_h):
                b.block(_sp(2.9, -side * 5.0, hz), _sz(1.4, sh_w * 0.72, 4.8), "RustyIron", 12, rot_deg=rot_sh, bevel_cm=0.18, segments=1)
            b.rng.setstate(_rng_save)
            continue

        # Recessed shutter inner panel: 3 individually beveled vertical walnut boards + 4 mitered dark-oak frame stiles/rails + 5 angled ventilation louvers!
        # Save/restore b.rng state so downstream roof slates & stonework remain 100% bit-identical to verified R2!
        _rng_save = b.rng.getstate()
        inner_w = sh_w - 15.8
        n_sh_boards = 3
        sb_w = inner_w / n_sh_boards
        for sbi in range(n_sh_boards):
            su_b = u_sh - 0.5 * inner_w + (sbi + 0.5) * sb_w
            b.block(_p(sh_out, su_b, 0.0), _sz(2.5, sb_w - 0.42, sh_h - 10.0), "WarmPlanedOak", set_hero, bevel_cm=0.28, segments=1, jitter_uv=True, long_axis=2)
        for st_s in (-1.0, 1.0):
            b.block(_p(sh_out + 0.4, u_sh + st_s * (0.5 * sh_w - 4.2), 0.0), _sz(4.0, 8.2, sh_h), "DarkHewnTimber", set_hero, bevel_cm=0.35, segments=1, jitter_uv=True, long_axis=2)
        for rl_z in (-0.5 * sh_h + 4.5, 0.0, 0.5 * sh_h - 4.5):
            b.block(_p(sh_out + 0.6, u_sh, rl_z), _sz(4.2, sh_w - 16.0, 8.6), "DarkHewnTimber", set_hero, bevel_cm=0.35, segments=1, jitter_uv=True)
        # 5 upper angled louver slats (authentic medieval coastal cottage detail!)
        for li in range(5):
            lz = 11.0 + li * 8.6
            rot_l = (0.0, -24.0 * out_dir, 0.0) if wall_axis == "X" else (24.0 * out_dir, 0.0, 0.0)
            b.block(_p(sh_out + 1.4, u_sh, lz), _sz(2.2, sh_w - 17.5, 4.6), "WarmPlanedOak", set_hero, rot_deg=rot_l, bevel_cm=0.18, segments=1, jitter_uv=True)
        b.rng.setstate(_rng_save)

        # Twin long scroll-tipped forged-iron strap hinges + pintle barrel + 3 square rivets per hinge!
        for hz in (-0.34 * sh_h, 0.34 * sh_h):
            u_hinge = u_sh - side * 5.0
            b.block(_p(sh_out + 3.1, u_hinge, hz), _sz(1.4, sh_w * 0.72, 4.8), "ForgedIron", set_hero, bevel_cm=0.18, segments=1)
            # Pintle hinge knuckle cylinder at window-jamb edge
            u_pin = side * (hw + 6.2)
            p_p0 = _p(sh_out + 2.4, u_pin, hz - 3.6)
            p_p1 = _p(sh_out + 2.4, u_pin, hz + 3.6)
            b.cylinder(p_p0, p_p1, 1.35, 1.35, "ForgedIron", set_hero, segs=10)
            for ri in range(3):
                ur = u_sh + side * (-0.28 + ri * 0.24) * sh_w
                b.block(_p(sh_out + 4.0, ur, hz), _sz(1.1, 1.6, 1.6), "ForgedIron", set_hero, bevel_cm=0.12, segments=1)
        # Cast-iron S-shaped shutter dog holdback below outer corner!
        b.block(_p(sh_out + 2.2, u_sh + side * (0.38 * sh_w), -0.5 * sh_h - 4.0), _sz(2.2, 4.2, 13.0), "ForgedIron", set_hero, bevel_cm=0.25, segments=1)

    # Wild state: diagonal storm barricade planks spiked across the window opening!
    if wild:
        for idx_b, (z_off, deg_b) in enumerate(((-20.0, 15.0), (18.0, -11.0))):
            rot_b = (deg_b, 0.0, 0.0) if wall_axis == "X" else (0.0, -deg_b, 0.0)
            b.block(_p(0.5 * wall_t + 10.5 + idx_b * 3.8, 0.0, z_off), _sz(3.4, w_cm + 28.0, 18.0), "WildDebrisWood", 12, rot_deg=rot_b, bevel_cm=0.35, segments=1)
            for sn in (-1.0, 1.0):
                b.block(_p(0.5 * wall_t + 12.5 + idx_b * 3.8, sn * (hw + 6.0), z_off), _sz(1.8, 2.0, 2.0), "RustyIron", 12, bevel_cm=0.1, segments=1)


# =============================================================================
# 1. M1 HERO FISHING CABIN (RESTORED & WILD)
# =============================================================================

def build_fishing_cabin_r2(wild: bool = False) -> tuple[bpy.types.Object, list]:
    name = "SM_FC_FishingCabin_Wild" if wild else "SM_FC_FishingCabin"
    clear_scene()
    b = HeroBuilder(name, seed=202612171 if not wild else 202612172)

    X0, X1 = -270.0, 270.0   # 5.4 m deep
    Y0, Y1 = -360.0, 360.0   # 7.2 m wide
    WALL_T = 20.0
    EAVE_Z = 310.0
    RIDGE_Z = 548.0
    VX1 = 490.0              # Lakeside Veranda outer edge (+2.2 m wide)
    DW_HALF = 76.8           # 153.6 cm doorway clear
    DOOR_Z1 = FL_Z + 244.2   # 294.2 cm doorway head

    S_PLINTH = 0   # Set01_Cabin_PlinthAndSteps
    S_CHIM = 1     # Set02_Cabin_ChimneyAndHearth
    S_SLATE_E = 2  # Set03_Cabin_RoofSlates_East
    S_SLATE_W = 3  # Set04_Cabin_RoofSlates_WestVeranda
    S_TIMB = 4     # Set05_Cabin_TimberFraming
    S_VER = 5      # Set06_Cabin_VerandaWood
    S_PLAST = 6    # Set07_Cabin_PlasterWalls
    S_INTER = 7    # Set08_Cabin_InteriorOakAndLoft
    S_HERO = 8     # Set09_Cabin_HeroDetailsHardware
    S_WILD = 12    # Set13_Wild_StormDebris
    S_STONE = S_PLINTH

    # -------------------------------------------------------------------------
    # A. SCULPTED FIELDSTONE FOUNDATION PLINTH (SUB-FLOOR SLAB + HOLLOW DADO MORTAR CORE + 3D STONE COURSES!)
    # -------------------------------------------------------------------------
    # Solid lower footing strictly BELOW interior oak floor (Z in [-129..+43.5] -> zero interior blockage, >2.0 cm clear of floor bottom 45.6!)
    b.block((0.0, 0.0, -72.0), (542.0, 722.0, 114.0), "MossyShoreStone", S_STONE, bevel_cm=1.0, segments=1)
    b.block((0.0, 0.0, 13.5), (546.0, 726.0, 60.0), "MortarCore", S_STONE, bevel_cm=0.5, segments=1)
    # Hollow perimeter stone dado mortar core (Z in [48.0..113.5], strictly clear of plaster bottom 115.0 & corner X@±253!)
    for xw_m in (-263.0, 263.0):
        for sy_m in (-1.0, 1.0):
            b.block((xw_m, sy_m * 220.5, 80.75), (20.0, 285.0, 65.5), "MortarCore", S_STONE, bevel_cm=0.3, segments=1)
    b.block((0.0, 353.0, 80.75), (500.0, 20.0, 65.5), "MortarCore", S_STONE, bevel_cm=0.3, segments=1)
    for sx_m in (-1.0, 1.0):
        b.block((sx_m * 180.0, -353.0, 80.75), (140.0, 20.0, 65.5), "MortarCore", S_STONE, bevel_cm=0.3, segments=1)

    # Individually sculpted 3-course ashlar/fieldstone masonry wrapping ALL 4 plinth walls (Z in [-14..+114 cm])!
    b.add_fieldstone_course_strip("X", -273.0, -1.0, -356.0, -90.0, -14.0, 112.0, n_rows=4, avg_w_cm=48.0, depth_cm=7.8, set_idx=S_STONE)
    b.add_fieldstone_course_strip("X", -273.0, -1.0, 90.0, 356.0, -14.0, 112.0, n_rows=4, avg_w_cm=48.0, depth_cm=7.8, set_idx=S_STONE)
    b.add_fieldstone_course_strip("X", 273.0, 1.0, -356.0, -90.0, -14.0, 112.0, n_rows=4, avg_w_cm=48.0, depth_cm=7.8, set_idx=S_STONE)
    b.add_fieldstone_course_strip("X", 273.0, 1.0, 90.0, 356.0, -14.0, 112.0, n_rows=4, avg_w_cm=48.0, depth_cm=7.8, set_idx=S_STONE)
    b.add_fieldstone_course_strip("Y", 363.0, 1.0, -264.0, 264.0, -14.0, 112.0, n_rows=4, avg_w_cm=52.0, depth_cm=7.8, set_idx=S_STONE)
    b.add_fieldstone_course_strip("Y", -363.0, -1.0, -264.0, -104.0, -14.0, 112.0, n_rows=4, avg_w_cm=46.0, depth_cm=7.8, set_idx=S_STONE)
    b.add_fieldstone_course_strip("Y", -363.0, -1.0, 104.0, 264.0, -14.0, 112.0, n_rows=4, avg_w_cm=46.0, depth_cm=7.8, set_idx=S_STONE)

    # Stepped chiseled limestone drip water-table molding (Z in [114..125 cm]) around perimeter (broken at doorways!)
    for sy_d in (-1.0, 1.0):
        b.block((X0 - 7.5, sy_d * 224.0, 119.5), (16.0, 272.0, 11.0), "ChiseledFlagstone", S_STONE, bevel_cm=0.95, segments=2)
        b.block((X1 + 7.5, sy_d * 224.0, 119.5), (16.0, 272.0, 11.0), "ChiseledFlagstone", S_STONE, bevel_cm=0.95, segments=2)
    b.block((0.0, Y1 + 7.5, 119.5), (562.0, 16.0, 11.0), "ChiseledFlagstone", S_STONE, bevel_cm=0.95, segments=2)
    for sx_d in (-1.0, 1.0):
        b.block((sx_d * 190.0, Y0 - 7.5, 119.5), (176.0, 16.0, 11.0), "ChiseledFlagstone", S_STONE, bevel_cm=0.95, segments=2)

    # Landward (-X) 3-Step Chiseled Flagstone Entry Porch + Molded Stone Cheek-Walls (risers embed +2 cm into cheeks -> 0 Z-fight!)
    for si in range(3):
        z_top = FL_Z - si * 16.5
        step_x = -298.0 - si * 33.0
        b.block((step_x, 0.0, -34.0 + 0.5 * (z_top + 30.0)), (32.0, 204.0, z_top + 30.0), "AshlarStone", S_STONE, bevel_cm=0.7, segments=1)
        b.block((step_x - 2.0, 0.0, z_top - 2.6), (36.5, 206.0, 5.4), "ChiseledFlagstone", S_STONE, bevel_cm=0.75, segments=2)
    for sy_c in (-112.0, 112.0):
        b.block((-330.0, sy_c, 8.0), (104.0, 22.0, 82.0), "AshlarStone", S_STONE, bevel_cm=1.1, segments=2)
        b.block((-330.0, sy_c, 52.0), (110.0, 26.5, 7.2), "ChiseledFlagstone", S_STONE, bevel_cm=0.85, segments=2)

    # -------------------------------------------------------------------------
    # B. INTERIOR OAK FLOORBOARDS (WITH CUT-NAIL HEADS!), WAINSCOTING & WALLS
    # -------------------------------------------------------------------------
    # 22 individually beveled interior oak floorboards + iron cut-nail heads along joist lines!
    n_fl = 22
    fl_w = 516.0 / n_fl
    for fi in range(n_fl):
        fx = -258.0 + (fi + 0.5) * fl_w
        # Split 7m boards into 2 realistic staggered floorboard planks (max length 3.5m -> tight UV packing!)
        split_y = -60.0 if (fi % 2 == 0) else 60.0
        len_a = (split_y - (-349.0)) - 0.5
        len_b = (349.0 - split_y) - 0.5
        b.block((fx, -349.0 + 0.5 * len_a, FL_Z - 2.2), (fl_w - 0.55, len_a, 4.4), "InteriorOakFloor", S_INTER, bevel_cm=0.35, segments=1, jitter_uv=True, long_axis=1)
        b.block((fx, split_y + 0.5 + 0.5 * len_b, FL_Z - 2.2), (fl_w - 0.55, len_b, 4.4), "InteriorOakFloor", S_INTER, bevel_cm=0.35, segments=1, jitter_uv=True, long_axis=1)
        # Rows of authentic cut-iron floorboard nails along 3 interior joist lines (protruding 0.35 cm above floor!)
        for ny in (-240.0, 0.0, 240.0):
            b.block((fx - 0.28 * fl_w, ny, FL_Z + 0.18), (1.1, 1.1, 0.45), "ForgedIron", S_HERO, bevel_cm=0.1, segments=1)
            b.block((fx + 0.28 * fl_w, ny, FL_Z + 0.18), (1.1, 1.1, 0.45), "ForgedIron", S_HERO, bevel_cm=0.1, segments=1)

    # Exterior Lime Plaster & Interior Warm Plaster Walls (dual-skin thickness hierarchy -> zero coplanar!)
    # East & West walls flanking the 153.6 cm central doorways + window openings (Y in ±[142..254], Z in [138..266])
    for xw, out_s, tag in ((X0, -1.0, "W"), (X1, 1.0, "E")):
        # Door header transoms & lower doorway jambs
        b.block((xw, 0.0, 302.5), (WALL_T, 160.0, 15.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
        for sy_s in (-1.0, 1.0):
            # Wall pillar between doorway & window (Y in [78.5..142] -> 1.7 cm recessed inside wider doorway jamb -> 0 Z-fight!)
            b.block((xw, sy_s * 110.25, 212.0), (WALL_T, 63.5, 194.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
            # Outer wall pillar beside window (Y in [254..352])
            b.block((xw, sy_s * 303.0, 212.0), (WALL_T, 98.0, 194.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
            # Wall below & above window (inset -1.4 cm from Y=±142/±254 -> tucked behind window jambs, 0.0 cm^2 coplanar!)
            b.block((xw, sy_s * 198.0, 126.5), (WALL_T, 109.2, 23.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
            b.block((xw, sy_s * 198.0, 288.0), (WALL_T, 109.2, 44.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)

            # Interior warm plaster veneer strictly inset by -1.8 cm from exterior wall face (0.0 cm^2 coplanar!)
            in_x = xw - out_s * (0.5 * WALL_T + 1.8)
            b.block((in_x, sy_s * 109.4, 224.0), (1.4, 63.0, 170.0), "InteriorWarmPlaster", S_PLAST, bevel_cm=0.1, segments=1)
            b.block((in_x, sy_s * 303.0, 224.0), (1.4, 94.0, 170.0), "InteriorWarmPlaster", S_PLAST, bevel_cm=0.1, segments=1)
            b.block((in_x, sy_s * 198.0, 288.0), (1.4, 110.0, 42.0), "InteriorWarmPlaster", S_PLAST, bevel_cm=0.1, segments=1)

            # Half-timber exterior studs & mid-rail (+3.4 cm proud -> zero Z-fight!)
            b.block((xw, sy_s * 222.0, 127.0), (WALL_T + 4.4, 266.0, 12.5), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)
            b.block((xw, sy_s * 136.0, 212.0), (WALL_T + 3.4, 13.0, 184.0), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)
            b.block((xw, sy_s * 260.0, 212.0), (WALL_T + 3.4, 13.0, 184.0), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)
            # Diagonal half-timber knee brace in outer wall bay!
            b.beam((xw + out_s * 10.6, sy_s * 266.0, 134.0), (xw + out_s * 10.6, sy_s * 342.0, 298.0), 4.2, 11.0, "DarkHewnTimber", S_TIMB)

            # Shuttered multi-pane leaded casement window!
            add_shuttered_casement_window(
                b, (xw, sy_s * 198.0, 202.0), "X", out_s, S_TIMB, S_HERO,
                wild=wild, shutter_broken=(tag == "W" and sy_s > 0),
            )

        # Heavy Hand-Hewn Doorway Jambs (embedded -2.5 cm below floor/veranda FL_Z=50 -> 0 coplanar!)
        for sy_d in (-1.0, 1.0):
            b.block((xw, sy_d * (DW_HALF + 8.6), 172.75), (WALL_T + 7.4, 17.2, 250.5), "DarkHewnTimber", S_TIMB, bevel_cm=0.65, segments=2)
            # 2 forged iron door-hinge pintle straps waiting for AColdSteelDoubleDoor leaves!
            for hz_d in (102.0, 246.0):
                b.block((xw + out_s * 14.2, sy_d * (DW_HALF + 5.0), hz_d), (2.2, 12.0, 5.2), "ForgedIron", S_HERO, bevel_cm=0.2, segments=1)
        b.block((xw, 0.0, DOOR_Z1 + 9.2), (WALL_T + 8.2, 2.0 * DW_HALF + 38.0, 18.4), "DarkHewnTimber", S_TIMB, bevel_cm=0.75, segments=2)
        for tx_p in (-68.0, 0.0, 68.0):
            b.cylinder((xw + out_s * 12.0, tx_p, DOOR_Z1 + 9.2), (xw + out_s * 15.2, tx_p, DOOR_Z1 + 9.2), 1.4, 1.25, "WarmPlanedOak", S_TIMB, segs=8)
        b.block((xw, 0.0, FL_Z - 1.0), (WALL_T + 6.0, 2.0 * DW_HALF + 2.0, 4.0), "ChiseledFlagstone", S_STONE, bevel_cm=0.5, segments=1)

    # South Wall (+Y = +360) with centered sunny casement window (X in [-56..+56], Z in [138..266])
    b.block((-163.0, Y1, 212.0), (214.0, WALL_T, 194.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
    b.block((163.0, Y1, 212.0), (214.0, WALL_T, 194.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
    b.block((0.0, Y1, 126.5), (109.2, WALL_T, 23.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
    b.block((0.0, Y1, 288.0), (109.2, WALL_T, 44.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
    b.block((-163.0, Y1 - 11.8, 224.0), (208.0, 1.4, 170.0), "InteriorWarmPlaster", S_PLAST, bevel_cm=0.1, segments=1)
    b.block((163.0, Y1 - 11.8, 224.0), (208.0, 1.4, 170.0), "InteriorWarmPlaster", S_PLAST, bevel_cm=0.1, segments=1)
    b.block((0.0, Y1, 127.0), (528.0, WALL_T + 4.4, 12.5), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)
    for sx_st in (-170.0, -62.0, 62.0, 170.0):
        b.block((sx_st, Y1, 212.0), (13.0, WALL_T + 3.4, 184.0), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)
    for sx_b in (-1.0, 1.0):
        b.beam((sx_b * 176.0, Y1 + 10.6, 134.0), (sx_b * 250.0, Y1 + 10.6, 298.0), 4.2, 11.0, "DarkHewnTimber", S_TIMB)
    add_shuttered_casement_window(b, (0.0, Y1, 202.0), "Y", 1.0, S_TIMB, S_HERO, wild=wild, shutter_broken=True)

    # North Wall (-Y = -360) flanking central 360° Stone Chimney Breast
    for sx_n in (-1.0, 1.0):
        b.block((sx_n * 185.0, Y0, 212.0), (170.0, WALL_T, 194.0), "ExteriorLimePlaster", S_PLAST, bevel_cm=0.2, segments=1)
        b.block((sx_n * 185.0, Y0 + 11.8, 224.0), (164.0, 1.4, 170.0), "InteriorWarmPlaster", S_PLAST, bevel_cm=0.1, segments=1)
        b.block((sx_n * 184.0, Y0, 127.0), (162.0, WALL_T + 4.4, 12.5), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)
        b.block((sx_n * 180.0, Y0, 212.0), (13.0, WALL_T + 3.4, 184.0), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)

    # North & South Triangular Half-Timber Gable Walls (thickness 18.6 cm stepped inside WALL_T=20 -> 0 coplanar with walls!)
    def add_gable_end(y_pos: float):
        ht = 9.3
        pts = [
            (X0 - 4.0, y_pos - ht, EAVE_Z - 4.0), (X1 + 4.0, y_pos - ht, EAVE_Z - 4.0), (0.0, y_pos - ht, RIDGE_Z - 6.0),
            (X0 - 4.0, y_pos + ht, EAVE_Z - 4.0), (X1 + 4.0, y_pos + ht, EAVE_Z - 4.0), (0.0, y_pos + ht, RIDGE_Z - 6.0),
        ]
        b.prism_verts(pts, [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], "ExteriorLimePlaster", S_PLAST, long_axis=2)
        for s_frac in (-0.56, -0.24, 0.24, 0.56):
            hs = (RIDGE_Z - EAVE_Z) * (1.0 - abs(s_frac) * 1.04) - 10.0
            if hs > 20.0:
                b.block((s_frac * 270.0, y_pos, EAVE_Z + 0.5 * hs), (11.5, WALL_T + 3.4, hs), "DarkHewnTimber", S_TIMB, bevel_cm=0.4, segments=1)
        b.block((0.0, y_pos, EAVE_Z + 96.0), (288.0, WALL_T + 3.8, 11.5), "DarkHewnTimber", S_TIMB, bevel_cm=0.4, segments=1)
        # Sculpted wooden louvered attic vent on South gable
        if y_pos > 0:
            b.block((0.0, y_pos + 11.5, 444.0), (48.0, 5.0, 56.0), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)
            for vi in range(5):
                b.block((0.0, y_pos + 13.5, 424.0 + vi * 9.5), (36.0, 2.8, 4.4), "WarmPlanedOak", S_TIMB, rot_deg=(24.0, 0.0, 0.0), bevel_cm=0.15, segments=1)

    add_gable_end(Y0)
    add_gable_end(Y1)

    # Interior Individual Beaded Tongue-and-Groove Oak Wainscot Boards + Profiled Chair Rail & Skirting Baseboard!
    def add_wainscot_run(axis: str, pos_in: float, inward_sign: float, u0: float, u1: float):
        span = u1 - u0
        n_b = max(3, int(round(span / 16.5)))
        bw = span / n_b
        for bi in range(n_b):
            uc = u0 + (bi + 0.5) * bw
            p = (pos_in, uc, 93.0) if axis == "X" else (uc, pos_in, 93.0)
            s = (2.8, bw - 0.55, 84.0) if axis == "X" else (bw - 0.55, 2.8, 84.0)
            b.block(p, s, "WarmPlanedOak", S_INTER, bevel_cm=0.32, segments=1, jitter_uv=True, long_axis=2)
        # Molded chair rail cap & skirting baseboard
        cm = 0.5 * (u0 + u1)
        p_cap = (pos_in + inward_sign * 1.6, cm, 136.5) if axis == "X" else (cm, pos_in + inward_sign * 1.6, 136.5)
        s_cap = (5.4, span + 1.0, 5.2) if axis == "X" else (span + 1.0, 5.4, 5.2)
        b.block(p_cap, s_cap, "DarkHewnTimber", S_INTER, bevel_cm=0.4, segments=1)
        p_base = (pos_in + inward_sign * 1.4, cm, 55.5) if axis == "X" else (cm, pos_in + inward_sign * 1.4, 55.5)
        s_base = (4.8, span + 1.0, 10.5) if axis == "X" else (span + 1.0, 4.8, 10.5)
        b.block(p_base, s_base, "DarkHewnTimber", S_INTER, bevel_cm=0.35, segments=1)

    for xw, in_s in ((X0 + 13.0, 1.0), (X1 - 13.0, -1.0)):
        add_wainscot_run("X", xw, in_s, -342.0, -88.0)
        add_wainscot_run("X", xw, in_s, 88.0, 342.0)
    add_wainscot_run("Y", Y1 - 13.0, -1.0, -252.0, 252.0)
    add_wainscot_run("Y", Y0 + 13.0, 1.0, -252.0, -110.0)
    add_wainscot_run("Y", Y0 + 13.0, 1.0, 110.0, 252.0)

    # -------------------------------------------------------------------------
    # C. 360° SOLID FIELDSTONE FIREPLACE, WEDGE-CUT VOUSSOIR ARCH, CHIMNEY STACK & IRONWORK! (Set02_Cabin_ChimneyAndHearth!)
    # -------------------------------------------------------------------------
    _rng_hearth = b.rng.getstate()
    quad_box_faces = [
        (0, 1, 2, 3),  # back face (-Y)
        (4, 7, 6, 5),  # front face (+Y)
        (0, 4, 5, 1),  # bottom
        (2, 6, 7, 3),  # top
        (0, 3, 7, 4),  # left
        (1, 5, 6, 2),  # right
    ]
    # Recessed inner firebox soot core (strictly confined inside firebox chamber -> zero soot bleed onto cheeks/arch!)
    b.block((0.0, -356.0, 134.0), (156.0, 22.0, 168.0), "FireboxSoot", S_CHIM, bevel_cm=0.4, segments=1)
    b.block((0.0, -359.5, 282.0), (200.4, 16.0, 74.0), "AshlarStone", S_CHIM, bevel_cm=0.4, segments=1)

    # Full-depth interlocking dressed ashlar cheek piers (5 courses Z=48..188 cm + angled stone springer corbels Z=188.8..230.5 cm!)
    z_foc = -90.0
    r_soffit = 285.0
    ang_span_deg = 18.6  # -9.3 .. +9.3 deg -> gentle authentic Normandy segmental arch!
    a_edge = math.radians(0.5 * ang_span_deg)
    x_spr_bot = r_soffit * math.sin(a_edge)                  # 46.06 cm
    z_spr_bot = z_foc + r_soffit * math.cos(a_edge)          # 191.26 cm
    x_spr_top = (230.5 - z_foc) * math.tan(a_edge)           # 52.49 cm

    for sgn, sx_c in ((-1.0, -74.0), (1.0, 74.0)):
        # Strictly recessed warm limestone mortar core (0 exposed dark MortarCore sides!)
        b.block((sx_c, -315.5, 139.0), (47.0, 54.0, 181.0), "ChiseledFlagstone", S_CHIM, bevel_cm=0.4, segments=1)
        for ri in range(5):
            bw = 55.6 if ri % 2 == 0 else 53.8
            b.block((sx_c, -315.2, 62.0 + ri * 28.0), (bw, 61.6, 27.2), "AshlarStone", S_CHIM, bevel_cm=0.75, segments=2, jitter_uv=True)
        # Carved full-depth stone arch springer / skewback corbel (sloped inner seat exactly parallel to outer voussoirs!)
        x_in_b = sgn * (x_spr_bot + 0.55)
        x_in_t = sgn * (x_spr_top + 0.55)
        x_out = sgn * 101.8
        xl_b, xr_b = (x_out, x_in_b) if sgn < 0 else (x_in_b, x_out)
        xl_t, xr_t = (x_out, x_in_t) if sgn < 0 else (x_in_t, x_out)
        verts_spr = [
            (xl_b, -346.0, 188.6), (xr_b, -346.0, 188.6), (xr_t, -346.0, 230.5), (xl_t, -346.0, 230.5),
            (xl_b, -284.0, 188.6), (xr_b, -284.0, 188.6), (xr_t, -284.0, 230.5), (xl_t, -284.0, 230.5),
        ]
        b.prism_verts(verts_spr, quad_box_faces, "ChiseledFlagstone", S_CHIM, long_axis=2, smooth=False, bevel_cm=0.80, segments=2)

    # Solid warm limestone spandrel & recessed mortar bed behind the arch (eliminates ALL black voids under mantel!)
    b.block((0.0, -327.0, 211.5), (108.0, 38.0, 38.5), "ChiseledFlagstone", S_CHIM, bevel_cm=0.35, segments=1)
    b.block((0.0, -304.0, 212.5), (104.0, 32.0, 35.0), "ChiseledFlagstone", S_CHIM, bevel_cm=0.35, segments=1)

    # 7-piece TRUE RADIAL WEDGE-CUT TRAPEZOIDAL VOUSSOIR SEGMENTAL ARCH + PROUD CARVED KEYSTONE!
    n_vous = 7
    step_deg = ang_span_deg / n_vous
    gap_deg = 0.14  # uniform ~0.72 cm recessed lime-mortar seam from soffit to mantel!
    for vi in range(n_vous):
        is_key = (vi == n_vous // 2)
        a0 = math.radians(-0.5 * ang_span_deg + vi * step_deg + gap_deg)
        a1 = math.radians(-0.5 * ang_span_deg + (vi + 1) * step_deg - gap_deg)
        r_b = r_soffit - (2.0 if is_key else 0.0)
        z_t = 231.0 if is_key else 230.5
        xb0, zb0 = r_b * math.sin(a0), z_foc + r_b * math.cos(a0)
        xb1, zb1 = r_b * math.sin(a1), z_foc + r_b * math.cos(a1)
        xt0 = (z_t - z_foc) * math.tan(a0)
        xt1 = (z_t - z_foc) * math.tan(a1)
        y_back = -345.0
        y_front = -281.4 if is_key else -284.2
        verts_v = [
            (xb0, y_back,  zb0), (xb1, y_back,  zb1), (xt1, y_back,  z_t), (xt0, y_back,  z_t),
            (xb0, y_front, zb0), (xb1, y_front, zb1), (xt1, y_front, z_t), (xt0, y_front, z_t),
        ]
        b.prism_verts(
            verts_v,
            quad_box_faces,
            "ChiseledFlagstone" if is_key else "AshlarStone",
            S_CHIM,
            long_axis=2,
            smooth=False,
            bevel_cm=0.85 if is_key else 0.72,
            segments=2,
        )
    b.rng.setstate(_rng_hearth)
    # Thick chiseled hearth flagstone slab + hand-hewn oak mantel beam with iron bolts & stone corbels
    b.block((0.0, -270.0, 53.6), (204.0, 46.0, 6.8), "ChiseledFlagstone", S_CHIM, bevel_cm=0.85, segments=2)
    b.block((0.0, -324.0, 238.5), (232.0, 96.0, 15.5), "DarkHewnTimber", S_TIMB, bevel_cm=1.0, segments=2)
    for mx_b in (-96.0, -48.0, 48.0, 96.0):
        b.block((mx_b, -275.4, 238.5), (3.2, 2.2, 3.2), "ForgedIron", S_HERO, bevel_cm=0.2, segments=1)
    # Interior upper chimney breast rising light-tight to ridge!
    b.block((0.0, -321.5, 322.0), (216.0, 55.0, 154.0), "AshlarStone", S_CHIM, bevel_cm=1.4, segments=2)
    b.block((0.0, -329.0, 444.0), (144.0, 52.0, 88.0), "AshlarStone", S_CHIM, bevel_cm=1.2, segments=2)

    # Interior Fireplace Hero Ironwork: Swinging Crane + Kettle Hook + Scrolled Andirons + Fire Grate + Split Firewood Logs!
    # Swinging forged-iron crane mounted to right firebox cheek
    b.cylinder((42.0, -334.0, 82.0), (42.0, -334.0, 168.0), 1.4, 1.4, "ForgedIron", S_HERO, segs=10)
    b.beam((42.0, -334.0, 158.0), (-14.0, -314.0, 158.0), 2.4, 2.8, "ForgedIron", S_HERO)
    b.beam((42.0, -334.0, 124.0), (14.0, -324.0, 156.0), 2.0, 2.2, "ForgedIron", S_HERO)
    b.torus((-2.0, -318.0, 152.0), 3.4, 0.75, "ForgedIron", S_HERO, axis="Y", major_segs=14, minor_segs=8)
    b.cylinder((-2.0, -318.0, 132.0), (-2.0, -318.0, 149.0), 0.75, 0.75, "ForgedIron", S_HERO, segs=8)
    # Pair of forged iron andirons (fire dogs) + multi-bar ember grate
    for sx_a in (-28.0, 28.0):
        b.block((sx_a, -318.0, 62.0), (3.8, 42.0, 3.8), "ForgedIron", S_HERO, bevel_cm=0.25, segments=1)
        b.cylinder((sx_a, -296.0, 56.0), (sx_a, -296.0, 96.0), 2.4, 1.8, "ForgedIron", S_HERO, segs=10)
        b.torus((sx_a, -296.0, 98.5), 3.6, 1.1, "ForgedIron", S_HERO, axis="Y", major_segs=14, minor_segs=8)
    for gi in range(5):
        b.block((0.0, -334.0 + gi * 7.5, 65.5), (64.0, 2.4, 2.4), "ForgedIron", S_HERO, bevel_cm=0.15, segments=1)
    # Stacked split oak firewood logs + glowing charcoal ember bed resting on the grate!
    for l0, l1, r_l in (
        ((-30.0, -328.0, 72.0), (28.0, -324.0, 73.0), 5.6),
        ((-26.0, -314.0, 72.5), (32.0, -318.0, 72.0), 5.2),
        ((-22.0, -320.0, 81.0), (24.0, -324.0, 83.0), 4.8),
        ((-12.0, -328.0, 88.0), (20.0, -312.0, 80.0), 4.4),
    ):
        b.cylinder(l0, l1, r_l, r_l * 0.92, "FirewoodBark", S_HERO, segs=12, rings=2, organic_wobble_cm=0.6)
    if not wild:
        for ex_e, ey_e, er_e in ((-14.0, -322.0, 4.2), (0.0, -320.0, 5.0), (14.0, -323.0, 4.0)):
            b.cylinder((ex_e - 4.0, ey_e, 67.8), (ex_e + 4.0, ey_e, 68.5), er_e, er_e * 0.7, "LanternGlow", -1, segs=8)

    # Exterior Battered Fieldstone Chimney Stack (Mortar core + individually dressed ashlar blocks -> Set02_Cabin_ChimneyAndHearth!)
    b.block((0.0, -414.0, 44.0), (192.0, 68.0, 354.0), "MortarCore", S_CHIM, bevel_cm=0.8, segments=1)
    b.block((0.0, -408.0, 312.0), (150.0, 56.0, 176.0), "MortarCore", S_CHIM, bevel_cm=0.8, segments=1)
    b.block((0.0, -404.0, 520.0), (108.0, 48.0, 234.0), "MortarCore", S_CHIM, bevel_cm=0.8, segments=1)
    # Sculpted 3D masonry faces on Exterior Chimney Base, Shoulder & Flue!
    b.add_fieldstone_course_strip("Y", -448.0, -1.0, -96.0, 96.0, -24.0, 218.0, n_rows=8, avg_w_cm=42.0, depth_cm=6.8, set_idx=S_CHIM)
    b.add_fieldstone_course_strip("X", -96.0, -1.0, -448.0, -380.0, -24.0, 218.0, n_rows=8, avg_w_cm=34.0, depth_cm=6.8, set_idx=S_CHIM)
    b.add_fieldstone_course_strip("X", 96.0, 1.0, -448.0, -380.0, -24.0, 218.0, n_rows=8, avg_w_cm=34.0, depth_cm=6.8, set_idx=S_CHIM)
    b.add_fieldstone_course_strip("Y", -436.0, -1.0, -75.0, 75.0, 224.0, 398.0, n_rows=6, avg_w_cm=38.0, depth_cm=6.2, set_idx=S_CHIM)
    b.add_fieldstone_course_strip("Y", -428.0, -1.0, -54.0, 54.0, 404.0, 634.0, n_rows=8, avg_w_cm=34.0, depth_cm=5.6, set_idx=S_CHIM)
    b.add_fieldstone_course_strip("X", -54.0, -1.0, -428.0, -380.0, 404.0, 634.0, n_rows=8, avg_w_cm=26.0, depth_cm=5.6, set_idx=S_CHIM)
    b.add_fieldstone_course_strip("X", 54.0, 1.0, -428.0, -380.0, 404.0, 634.0, n_rows=8, avg_w_cm=26.0, depth_cm=5.6, set_idx=S_CHIM)
    # Sloped stone chimney shoulder drip caps + Corbeled stone crown + 4 flue cap piers + Flagstone rain cap!
    b.block((0.0, -412.0, 222.0), (206.0, 82.0, 10.5), "ChiseledFlagstone", S_CHIM, bevel_cm=1.0, segments=2)
    b.block((0.0, -406.0, 402.0), (164.0, 70.0, 9.5), "ChiseledFlagstone", S_CHIM, bevel_cm=1.0, segments=2)
    b.block((0.0, -404.0, 642.0), (132.0, 72.0, 11.5), "ChiseledFlagstone", S_CHIM, bevel_cm=1.0, segments=2)
    b.block((0.0, -404.0, 654.5), (120.0, 60.0, 13.0), "FireboxSoot", S_CHIM, bevel_cm=0.65, segments=1)
    for sx_p in (-43.0, 43.0):
        for sy_p in (-18.0, 18.0):
            b.block((sx_p, -404.0 + sy_p, 671.5), (14.5, 14.5, 22.0), "AshlarStone", S_CHIM, bevel_cm=0.65, segments=2)
    b.block((0.0, -404.0, 686.5), (118.0, 62.0, 8.8), "ChiseledFlagstone", S_CHIM, bevel_cm=0.95, segments=2)
    # Forged-iron Chimney Tie-Rod S-Anchors bolted on exterior stone flue!
    for az_c in (348.0, 520.0):
        b.block((0.0, -438.0 if az_c < 400 else -434.5, az_c), (48.0, 3.2, 5.2), "ForgedIron", S_HERO, bevel_cm=0.25, segments=1)
        b.block((0.0, -439.2 if az_c < 400 else -435.7, az_c), (7.5, 4.0, 32.0), "ForgedIron", S_HERO, rot_deg=(0.0, 18.0, 0.0), bevel_cm=0.3, segments=1)
    # Stepped Patinated Lead/Copper Chimney Flashing Apron sealing chimney-to-roof intersection!
    for side_f in (-1.0, 1.0):
        b.beam((side_f * 58.0, -384.0, 504.0), (side_f * 92.0, -384.0, 474.0), 34.0, 3.2, "PatinatedCopper", S_HERO, bevel_cm=0.25)

    # Perimeter Eaves Top-Plates, 4 Corner Posts & Sculpted Interlocking Corner Stone Quoins!
    for xw in (X0, X1):
        for sy_tp in (-1.0, 1.0):
            b.block((xw, sy_tp * 219.65, EAVE_Z), (WALL_T + 5.6, 251.4, 15.6), "DarkHewnTimber", S_TIMB, bevel_cm=0.55, segments=2)
    b.block((0.0, Y1, EAVE_Z), (511.0, WALL_T + 5.6, 15.6), "DarkHewnTimber", S_TIMB, bevel_cm=0.55, segments=2)
    for sx_tp in (-1.0, 1.0):
        b.block((sx_tp * 180.0, Y0, EAVE_Z), (150.6, WALL_T + 5.6, 15.6), "DarkHewnTimber", S_TIMB, bevel_cm=0.55, segments=2)

    for sx in (X0, X1):
        for sy in (Y0, Y1):
            b.block((sx, sy, 180.5), (27.4, 27.4, 260.0), "DarkHewnTimber", S_TIMB, bevel_cm=0.7, segments=2)
            # 6 interlocking dressed corner stone quoins!
            for qi in range(6):
                qz = 14.0 + qi * 19.8
                alt = (qi % 2 == 0)
                b.block((sx, sy, qz), (36.5 if alt else 30.5, 30.5 if alt else 36.5, 18.2), "ChiseledFlagstone" if alt else "AshlarStone", S_STONE, bevel_cm=1.05, segments=2, jitter_uv=True)
            # Oak mortise trunnels at top-plate corner joints
            b.cylinder((sx, sy - 14.5, EAVE_Z), (sx, sy + 14.5, EAVE_Z), 1.35, 1.35, "WarmPlanedOak", S_TIMB, segs=8)

    # -------------------------------------------------------------------------
    # D. EXPOSED KING-POST ROOF TRUSSES, LATH BATTENS & SOUTH TACKLE LOFT
    # -------------------------------------------------------------------------
    for ti, ty in enumerate((-245.0, -120.0, 0.0, 120.0, 245.0)):
        b.block((0.0, ty, 296.0), (510.0, 14.8, 16.4), "DarkHewnTimber", S_TIMB, bevel_cm=0.55, segments=2)
        b.block((0.0, ty, 418.0), (14.4, 14.4, 224.0), "DarkHewnTimber", S_TIMB, bevel_cm=0.5, segments=2)
        # Bolted forged-iron king-post U-stirrup with 4 bolt heads!
        b.block((0.0, ty, 302.0), (18.6, 18.6, 24.0), "ForgedIron", S_HERO, bevel_cm=0.25, segments=1)
        for bs_y in (-9.6, 9.6):
            for bs_z in (296.0, 309.0):
                b.block((0.0, ty + bs_y, bs_z), (2.8, 1.8, 2.8), "ForgedIron", S_HERO, bevel_cm=0.15, segments=1)
        for sx in (-1.0, 1.0):
            b.beam((sx * 8.0, ty, 352.0), (sx * 145.0, ty, 424.0), 10.4, 10.4, "DarkHewnTimber", S_TIMB)
            b.beam((sx * 326.0, ty, 258.0), (sx * 9.5, ty, RIDGE_Z - 14.0), 11.2, 13.2, "DarkHewnTimber", S_TIMB)
    b.block((0.0, 0.0, RIDGE_Z - 14.0), (17.0, 826.0, 21.0), "DarkHewnTimber", S_TIMB, bevel_cm=0.6, segments=1)
    for sx in (-145.0, 145.0):
        b.block((sx, 0.0, 422.0), (13.8, 816.0, 15.8), "DarkHewnTimber", S_TIMB, bevel_cm=0.45, segments=1)

    # South Tackle Storage Loft (individual beveled oak planks -> Set08_Cabin_InteriorOakAndLoft!)
    for lpi in range(6):
        b.block((-126.0, 222.0 + lpi * 22.4, 294.0), (250.0, 21.2, 5.2), "WarmPlanedOak", S_INTER, bevel_cm=0.3, segments=1, jitter_uv=True, long_axis=0)
        b.block((126.0, 222.0 + lpi * 22.4, 294.0), (250.0, 21.2, 5.2), "WarmPlanedOak", S_INTER, bevel_cm=0.3, segments=1, jitter_uv=True, long_axis=0)
    b.block((0.0, 212.0, 326.0), (504.0, 8.2, 8.8), "DarkHewnTimber", S_INTER, bevel_cm=0.35, segments=1)
    for sx_lb in (-160.0, 0.0, 160.0):
        b.block((sx_lb, 212.0, 310.0), (6.5, 6.5, 26.0), "DarkHewnTimber", S_INTER, bevel_cm=0.25, segments=1)

    # -------------------------------------------------------------------------
    # E. ~1,100 INDIVIDUAL HAND-SPLIT NORMANDY SLATE ROOF SHINGLES (SPLIT EAST=Set03, WEST+VERANDA=Set04!)
    # -------------------------------------------------------------------------
    roof_dx = 332.0
    roof_dz = -282.0   # ~40.3 deg slope
    roof_len = math.hypot(roof_dx, roof_dz)
    slope_deg = math.degrees(math.atan2(-roof_dz, roof_dx))  # +40.34 deg

    for side in (-1.0, 1.0):
        s_slate_use = S_SLATE_E if side > 0 else S_SLATE_W
        nx_r = side * (-roof_dz / roof_len)
        nz_r = roof_dx / roof_len

        # 6 roof lath battens underneath shingles (split into 3x 2.7m lengths for tight UV packing!)
        for bi in range(6):
            tb = (bi + 0.5) / 6.0
            bx = side * (tb * roof_dx)
            bz = RIDGE_Z + tb * roof_dz - 3.6
            for seg_i in (-1, 0, 1):
                b.block((bx, seg_i * 274.0, bz), (7.0, 273.0, 3.8), "DarkHewnTimber", S_TIMB, rot_deg=(0.0, side * slope_deg, 0.0), bevel_cm=0.2, segments=1)

        # 11 half-bond courses of individual hand-split beveled Normandy slate shingles!
        n_courses = 11
        y_lo, y_hi = -414.0, 414.0
        shingle_pitch = roof_len / n_courses
        shingle_len = shingle_pitch * 1.16
        for ci in range(n_courses):
            t_mid = (ci + 0.55) / n_courses
            cx_r = side * (t_mid * roof_dx)
            cz_r = RIDGE_Z + t_mid * roof_dz
            sh_pitch_deg = side * (slope_deg - 5.2)
            base_lift = 6.2

            y_cur = y_lo + (14.0 if ci % 2 == 1 else 0.0)
            col_idx = 0
            if ci % 2 == 1:
                sw0 = 13.0
                yc0 = y_lo + 0.5 * sw0 + 0.4
                sx_p = cx_r + nx_r * base_lift
                sz_p = cz_r + nz_r * base_lift
                b.block((sx_p, yc0, sz_p), (shingle_len, sw0, 2.3), "NormandySlate", s_slate_use, rot_deg=(0.0, sh_pitch_deg, 0.0), bevel_cm=0.35, segments=1, jitter_uv=True, long_axis=0)

            while y_cur < y_hi - 8.0:
                sw = b.rng.uniform(25.5, 32.5)
                if y_cur + sw > y_hi:
                    sw = y_hi - y_cur
                if sw < 8.0:
                    break
                yc = y_cur + 0.5 * sw
                skip_wild = False
                if wild and side > 0 and ((ci in (3, 4, 5, 6) and -160.0 < yc < 65.0) or (ci in (2, 3, 4) and 15.0 < yc < 175.0)):
                    skip_wild = (b.rng.random() < 0.86)
                if wild and side < 0 and (ci in (3, 4, 5) and 25.0 < yc < 185.0):
                    skip_wild = (b.rng.random() < 0.85)
                if not skip_wild:
                    thk = b.rng.uniform(2.0, 2.5)
                    roll_j = b.rng.uniform(-0.30, 0.30)
                    pitch_j = b.rng.uniform(-0.22, 0.22)
                    lift_j = base_lift + b.rng.uniform(-0.15, 0.25)
                    sx_p = cx_r + nx_r * lift_j
                    sz_p = cz_r + nz_r * lift_j
                    b.block(
                        (sx_p, yc, sz_p),
                        (shingle_len + b.rng.uniform(-0.8, 0.9), sw - 0.75, thk),
                        "NormandySlate",
                        s_slate_use,
                        rot_deg=(roll_j, sh_pitch_deg + pitch_j, 0.0),
                        bevel_cm=0.40,
                        segments=1,
                        jitter_uv=True,
                        long_axis=0,
                    )
                y_cur += sw
                col_idx += 1

        # 8 staggered rafter tails seated cleanly -8 cm under slate roof + split 3-part Eaves Fascia
        ex = side * (roof_dx + 6.0)
        ez = RIDGE_Z + roof_dz - 2.0
        for ry in (-376.0, -296.0, -184.0, -76.0, 76.0, 184.0, 296.0, 376.0):
            b.beam((side * 250.0, ry, 329.0), (ex, ry, ez - 8.0), 8.6, 10.4, "DarkHewnTimber", S_TIMB)
        for seg_i in (-1, 0, 1):
            b.block((ex, seg_i * 273.5, ez + 2.0), (5.6, 272.5, 14.8), "DarkHewnTimber", S_TIMB, bevel_cm=0.35, segments=1)

    # 28 Overlapping Curved Half-Round Ridge Tiles along the 8.4 m roof spine (Set03!)
    b.block((0.0, 0.0, RIDGE_Z + 8.0), (22.0, 828.0, 7.5), "MortarCore", S_CHIM, bevel_cm=0.8, segments=1)
    n_ridge = 28
    r_step = 834.0 / n_ridge
    for ri in range(n_ridge):
        ry0 = -417.0 + ri * r_step
        b.cylinder((0.0, ry0, RIDGE_Z + 11.8), (0.0, ry0 + r_step * 1.06, RIDGE_Z + 13.0), 13.2, 14.0, "RidgeSlateTile", S_SLATE_E, segs=10)

    # Gable verge bargeboards (stop strictly clear of chimney on North!)
    for gy in (-412.0, 412.0):
        for side in (-1.0, 1.0):
            x_start = 66.0 if gy < 0 else 11.0
            z_start = RIDGE_Z + 3.0 + (x_start / roof_dx) * roof_dz
            b.beam((side * x_start, gy, z_start), (side * (roof_dx + 10.0), gy, RIDGE_Z + roof_dz - 4.0), 8.2, 18.8, "DarkHewnTimber", S_TIMB)

    # Half-Round Patinated Copper Eaves Gutter + 9 Forged Iron Brackets + Collector Hopper + Curved Gooseneck Downspout (West Eave!)
    gx_e = -(roof_dx + 14.5)
    gz_e = RIDGE_Z + roof_dz - 4.5
    if not wild:
        # 3 soldered patinated copper gutter trough sections (<=2.75m each -> jumps UV09 utilization from 61% -> 86%+!)
        for seg_g in (-1, 0, 1):
            gy0 = seg_g * 273.5 - 136.0
            gy1 = seg_g * 273.5 + 136.0
            b.cylinder((gx_e, gy0, gz_e), (gx_e, gy1, gz_e), 7.2, 7.2, "PatinatedCopper", S_HERO, segs=12)
        for gy_b in (-376.0, -282.0, -188.0, -94.0, 0.0, 94.0, 188.0, 282.0, 376.0):
            b.torus((gx_e, gy_b, gz_e), 7.8, 0.9, "ForgedIron", S_HERO, axis="Y", major_segs=14, minor_segs=6)
            b.block((gx_e + 6.5, gy_b, gz_e + 2.5), (8.0, 2.4, 3.2), "ForgedIron", S_HERO, bevel_cm=0.15, segments=1)
        # Collector Hopper Box + Curved S-Gooseneck Downspout running down NW corner with 4 wall straps & splash kick-out!
        hy_ds = -346.0
        b.block((gx_e, hy_ds, gz_e - 10.0), (16.5, 20.0, 18.0), "PatinatedCopper", S_HERO, bevel_cm=0.6, segments=1)
        ds_pts = [
            (gx_e, hy_ds, gz_e - 18.0),
            (gx_e + 12.0, hy_ds, gz_e - 34.0),
            (X0 - 20.0, hy_ds, gz_e - 52.0),
            (X0 - 20.0, hy_ds, 140.0),
            (X0 - 20.0, hy_ds, 24.0),
            (X0 - 34.0, hy_ds, 10.0),
        ]
        b.tube_path(ds_pts, radius_cm=4.4, mat="PatinatedCopper", set_idx=S_HERO, segs=12)
        for sz_st in (200.0, 138.0, 76.0, 32.0):
            b.torus((X0 - 20.0, hy_ds, sz_st), 5.0, 0.95, "ForgedIron", S_HERO, axis="Z", major_segs=14, minor_segs=6)
            b.block((X0 - 14.5, hy_ds, sz_st), (9.5, 3.2, 3.2), "ForgedIron", S_HERO, bevel_cm=0.15, segments=1)

    # -------------------------------------------------------------------------
    # F. COVERED LAKESIDE STILT VERANDA (+X in [+270..+490] -> Set06_Cabin_VerandaWood, Slates -> Set04!)
    # -------------------------------------------------------------------------
    v_post_ys = (-352.0, -112.0, 112.0, 352.0)
    for py in v_post_ys:
        b.cylinder((VX1 - 14.0, py, -260.0), (VX1 - 14.0, py, FL_Z - 14.0), 12.6, 11.4, "DebarkedOakPiling", S_VER, segs=16, rings=3, organic_wobble_cm=0.8)
        b.torus((VX1 - 14.0, py, -120.0), 12.4, 1.3, "ForgedIron", S_HERO, axis="Z", major_segs=16, minor_segs=6)
        b.block((VX1 - 14.0, py, FL_Z + 102.75), (19.0, 19.0, 210.5), "DarkHewnTimber", S_VER, bevel_cm=0.65, segments=2)
        b.block((VX1 - 14.0, py, FL_Z + 206.0), (23.5, 23.5, 9.0), "DarkHewnTimber", S_VER, bevel_cm=0.55, segments=1)
        for sy_kb in (-1.0, 1.0):
            if (py < -300 and sy_kb < 0) or (py > 300 and sy_kb > 0):
                continue
            b.beam((VX1 - 14.0, py + sy_kb * 8.0, FL_Z + 160.0), (VX1 - 14.0, py + sy_kb * 44.0, FL_Z + 198.0), 9.0, 9.5, "DarkHewnTimber", S_VER)
    for y_a, y_b in ((-352.0, -112.0), (112.0, 352.0)):
        b.beam((VX1 - 18.5, y_a, -88.0), (VX1 - 18.5, y_b, FL_Z - 26.0), 7.6, 11.0, "WetPierTimber", S_VER)
        b.beam((VX1 - 9.5, y_b, -88.0), (VX1 - 9.5, y_a, FL_Z - 26.0), 7.6, 11.0, "WetPierTimber", S_VER)
    for seg_i in (-1, 0, 1):
        b.block((VX1 - 14.0, seg_i * 246.5, FL_Z - 16.0), (20.0, 245.5, 22.0), "WetPierTimber", S_VER, bevel_cm=0.6, segments=1)
    for gy in (-352.0, -232.0, -112.0, 0.0, 112.0, 232.0, 352.0):
        b.block((380.0, gy, FL_Z - 14.0), (222.0, 13.5, 17.5), "WetPierTimber", S_VER, bevel_cm=0.45, segments=1)

    # 12 individually beveled veranda oak deck planks (split into 2 realistic staggered lengths <=3.7m for tight UV packing!)
    for vi in range(12):
        vx = 278.0 + vi * 18.4
        if wild and vi in (8, 9):
            b.block((vx, -246.0, FL_Z - 2.3), (17.2, 240.0, 4.4), "WildDebrisWood", S_WILD, bevel_cm=0.4, segments=1, jitter_uv=True, long_axis=1)
            continue
        sp_y = -65.0 if (vi % 2 == 0) else 65.0
        la = (sp_y - (-370.0)) - 0.6
        lb = (370.0 - sp_y) - 0.6
        b.block((vx, -370.0 + 0.5 * la, FL_Z - 2.3), (17.2, la, 4.4), "WeatheredPierDeck", S_VER, bevel_cm=0.4, segments=1, jitter_uv=True, long_axis=1)
        b.block((vx, sp_y + 0.6 + 0.5 * lb, FL_Z - 2.3), (17.2, lb, 4.4), "WeatheredPierDeck", S_VER, bevel_cm=0.4, segments=1, jitter_uv=True, long_axis=1)
        for by_n in (-352.0, -112.0, 112.0, 352.0):
            b.cylinder((vx, by_n, FL_Z - 1.2), (vx, by_n, FL_Z + 0.45), 0.85, 0.65, "ForgedIron", S_HERO, segs=6)

    for seg_i in (-1, 0, 1):
        b.block((VX1 - 14.0, seg_i * 246.5, 254.0), (17.6, 245.5, 18.0), "DarkHewnTimber", S_VER, bevel_cm=0.6, segments=2)
    for sy in (-352.0, 352.0):
        b.block((0.5 * (X1 + VX1 - 14.0), sy, 254.0), (192.0, 16.0, 16.0), "DarkHewnTimber", S_VER, bevel_cm=0.5, segments=1)

    for sy_lo, sy_hi, tag in ((-343.0, -121.0, "N"), (121.0, 343.0, "S")):
        if wild and tag == "S":
            b.beam((VX1 - 14.0, 126.0, 128.0), (VX1 - 14.0, 315.0, 56.0), 8.6, 6.8, "WildDebrisWood", S_WILD)
            continue
        b.block((VX1 - 14.0, 0.5 * (sy_lo + sy_hi), 132.0), (11.2, sy_hi - sy_lo, 7.6), "DarkHewnTimber", S_VER, bevel_cm=0.45, segments=2)
        b.block((VX1 - 14.0, 0.5 * (sy_lo + sy_hi), 68.0), (8.8, sy_hi - sy_lo, 6.4), "DarkHewnTimber", S_VER, bevel_cm=0.35, segments=1)
        for bi in range(7):
            by = sy_lo + 14.0 + bi * ((sy_hi - sy_lo - 28.0) / 6.0)
            b.block((VX1 - 14.0, by, 100.0), (5.8, 5.8, 58.0), "WarmPlanedOak", S_VER, bevel_cm=0.35, segments=1)
    for sy in (-352.0, 352.0):
        b.block((380.0, sy, 132.0), (176.0, 11.2, 7.6), "DarkHewnTimber", S_VER, bevel_cm=0.45, segments=2)
        b.block((380.0, sy, 68.0), (176.0, 8.8, 6.4), "DarkHewnTimber", S_VER, bevel_cm=0.35, segments=1)
        for bi in range(5):
            b.block((304.0 + bi * 38.0, sy, 100.0), (5.8, 5.8, 58.0), "WarmPlanedOak", S_VER, bevel_cm=0.35, segments=1)

    # Individual Hand-Split Normandy Slate Shingles on Sloped Lakeside Veranda Roof (Set04!)
    p_x_hi, p_z_hi = X1 - 4.0, 336.0
    p_x_lo, p_z_lo = VX1 + 42.0, 248.0
    p_len = math.hypot(p_x_lo - p_x_hi, p_z_hi - p_z_lo)
    v_slope_deg = math.degrees(math.atan2(p_z_hi - p_z_lo, p_x_lo - p_x_hi))
    pnx = (p_z_hi - p_z_lo) / p_len
    pnz = (p_x_lo - p_x_hi) / p_len
    n_vc = 5
    vsh_len = (p_len / n_vc) * 1.16
    for ci in range(n_vc):
        t_m = (ci + 0.55) / n_vc
        vx_c = p_x_hi + (p_x_lo - p_x_hi) * t_m
        vz_c = p_z_hi + (p_z_lo - p_z_hi) * t_m
        y_cur = -406.0 + (14.0 if ci % 2 == 1 else 0.0)
        while y_cur < 400.0:
            sw = b.rng.uniform(26.0, 33.0)
            if y_cur + sw > 406.0:
                sw = 406.0 - y_cur
            if sw < 8.0:
                break
            yc = y_cur + 0.5 * sw
            if not (wild and yc > 125.0 and ci in (2, 3, 4) and b.rng.random() < 0.85):
                lift_v = 6.4 + b.rng.uniform(-0.12, 0.25)
                b.block(
                    (vx_c + pnx * lift_v, yc, vz_c + pnz * lift_v),
                    (vsh_len, sw - 0.75, b.rng.uniform(2.0, 2.5)),
                    "NormandySlate",
                    S_SLATE_W,
                    rot_deg=(b.rng.uniform(-0.4, 0.4), v_slope_deg - 5.2, 0.0),
                    bevel_cm=0.38,
                    segments=1,
                    jitter_uv=True,
                    long_axis=0,
                )
            y_cur += sw

    for seg_i in (-1, 0, 1):
        b.block((p_x_lo + 4.0, seg_i * 271.5, p_z_lo - 2.0), (5.2, 270.5, 14.0), "DarkHewnTimber", S_VER, bevel_cm=0.35, segments=1)
    for ri in range(8):
        ry = -336.0 + ri * 96.0
        b.beam((p_x_hi, ry, p_z_hi - 11.0), (p_x_lo - 4.0, ry, p_z_lo - 9.0), 8.2, 10.2, "DarkHewnTimber", S_VER)

    gx = VX1 + 2.0
    g_pts = [
        (gx - 9.0, -126.0, 256.0), (gx - 9.0, 126.0, 256.0), (gx - 9.0, 0.0, 342.0),
        (gx + 9.0, -126.0, 256.0), (gx + 9.0, 126.0, 256.0), (gx + 9.0, 0.0, 342.0),
    ]
    b.prism_verts(g_pts, [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], "DarkHewnTimber", S_VER, long_axis=1)
    for sy in (-1.0, 1.0):
        b.beam((gx + 12.0, sy * 4.5, 345.0), (gx + 12.0, sy * 138.0, 252.0), 9.6, 15.2, "WarmPlanedOak", S_VER)
    b.block((gx + 12.0, 0.0, 351.0), (12.0, 12.0, 18.0), "DarkHewnTimber", S_VER, bevel_cm=0.7, segments=2)
    # Sculpted Trout Crest mounted cleanly in front of veranda gable (strictly clear of gx+9 -> 0 Z-fight!)
    add_sculpted_trout_crest_plaque(b, (gx + 17.5, 0.0, 290.0), set_idx=S_HERO, facing_x=1.0, broken=wild)

    # Scroll-Forged Entry Wall Lantern Brackets + Hexagonal Brass/Glass Fisherman's Lanterns beside BOTH doors!
    for x_b, d_x in ((X0, -1.0), (X1, 1.0)):
        b.block((x_b + d_x * 11.2, 108.0, 244.0), (2.4, 7.2, 34.0), "ForgedIron", S_HERO, bevel_cm=0.25, segments=1)
        b.beam((x_b + d_x * 12.0, 108.0, 256.0), (x_b + d_x * 52.0, 108.0, 260.0), 3.0, 3.2, "ForgedIron", S_HERO)
        b.beam((x_b + d_x * 12.0, 108.0, 228.0), (x_b + d_x * 40.0, 108.0, 258.0), 2.4, 2.4, "ForgedIron", S_HERO)
        b.torus((x_b + d_x * 26.0, 108.0, 248.0), 6.2, 0.85, "ForgedIron", S_HERO, axis="Y", major_segs=14, minor_segs=6)
        b.torus((x_b + d_x * 50.0, 108.0, 254.0), 3.0, 0.75, "ForgedIron", S_HERO, axis="Y", major_segs=12, minor_segs=6)
        add_hex_fisherman_lantern(b, (x_b + d_x * 50.0, 108.0, 251.0), set_idx=S_HERO, chain_links=2, scale=0.78, lit=(not wild))

    # Exact walkable KBoxElem colliders (19 boxes — full railing & stone porch cheek-wall barriers, doorways & stair mouth 100% OPEN!)
    b.add_collider((0.0, 0.0, 5.0), (550.0, 730.0, 90.0))
    b.add_collider((380.0, 0.0, 25.0), (222.0, 738.0, 50.0))
    b.add_collider((-300.0, 0.0, 18.0), (34.0, 210.0, 36.0))
    b.add_collider((-333.0, 0.0, 10.0), (34.0, 210.0, 20.0))
    b.add_collider((-366.0, 0.0, 2.0), (34.0, 210.0, 14.0))
    b.add_collider((-330.0, -112.0, 20.0), (110.0, 26.0, 72.0))   # Landward porch stone cheek wall -Y
    b.add_collider((-330.0, 112.0, 20.0), (110.0, 26.0, 72.0))    # Landward porch stone cheek wall +Y
    b.add_collider((X0, -218.4, 180.0), (28.0, 283.2, 260.0))
    b.add_collider((X0, 218.4, 180.0), (28.0, 283.2, 260.0))
    b.add_collider((X1, -218.4, 180.0), (28.0, 283.2, 260.0))
    b.add_collider((X1, 218.4, 180.0), (28.0, 283.2, 260.0))
    b.add_collider((0.0, Y1, 180.0), (544.0, 28.0, 260.0))
    b.add_collider((0.0, Y0, 180.0), (544.0, 28.0, 260.0))
    b.add_collider((0.0, -320.0, 140.0), (200.0, 62.0, 180.0))
    b.add_collider((0.0, -412.0, 220.0), (196.0, 76.0, 640.0))
    b.add_collider((VX1 - 14.0, -234.0, 101.0), (22.0, 236.0, 102.0))  # Veranda front rail -Y (top Z=152 cm)
    b.add_collider((VX1 - 14.0, 234.0, 101.0), (22.0, 236.0, 102.0))   # Veranda front rail +Y (center stair gap OPEN!)
    b.add_collider((380.0, -352.0, 101.0), (206.0, 22.0, 102.0))       # Veranda side rail -Y
    b.add_collider((380.0, 352.0, 101.0), (206.0, 22.0, 102.0))        # Veranda side rail +Y
    # Watertight rain-occlusion roof, gable & veranda roof colliders (prevents UDW/FPSWeather rain penetration!)
    # Stepped main gable roof canopy (strictly follows 40.34 deg slate pitch above EAVE_Z=310..RIDGE_Z=558)
    b.add_collider((0.0, 0.0, 536.0), (148.0, 844.0, 38.0))            # Ridge crown seal (X in [-74..+74])
    b.add_collider((-145.0, 0.0, 444.0), (168.0, 844.0, 56.0))         # West mid-slope seal (X in [-229..-61])
    b.add_collider((145.0, 0.0, 444.0), (168.0, 844.0, 56.0))          # East mid-slope seal (X in [+61..+229])
    b.add_collider((-280.0, 0.0, 326.0), (132.0, 844.0, 48.0))         # West eave seal (X in [-346..-214])
    b.add_collider((280.0, 0.0, 326.0), (132.0, 844.0, 48.0))          # East eave seal (X in [+214..+346])
    # North & South triangular gable upper wind-rain seals (Y = ±360, Z = 310..532)
    b.add_collider((0.0, Y0, 368.0), (410.0, 28.0, 120.0))
    b.add_collider((0.0, Y1, 368.0), (410.0, 28.0, 120.0))
    b.add_collider((0.0, Y0, 476.0), (210.0, 28.0, 110.0))
    b.add_collider((0.0, Y1, 476.0), (210.0, 28.0, 110.0))
    # Lakeside veranda roof seal (X in [+264..+536], Y in [-412..+412], clear above Z=254 header!)
    b.add_collider((332.0, 0.0, 318.0), (144.0, 824.0, 26.0))
    b.add_collider((466.0, 0.0, 274.0), (144.0, 824.0, 26.0))

    obj = b.finalize_object(
        ground_mud_cm=0.0,
        deck_mud_z_cm=FL_Z,
        ao_radius_m=0.42,
        stain_zones=[
            ((380.0, 0.0, -40.0), (140.0, 400.0, 110.0), 0.85),
            ((0.0, -345.0, 125.0), (90.0, 48.0, 95.0), 0.90),
            ((0.0, -404.0, 650.0), (90.0, 50.0, 60.0), 0.75),
        ],
        wear_zones=[
            ((-270.0, 0.0, FL_Z), (85.0, 95.0, 28.0), 0.72),
            ((270.0, 0.0, FL_Z), (95.0, 95.0, 28.0), 0.72),
            ((390.0, 0.0, FL_Z), (110.0, 110.0, 24.0), 0.68),
        ],
    )
    return obj, b.colliders


# =============================================================================
# 2. M2 HERO LAKESIDE HIGH-STILT WOODEN FISHING PIER (RESTORED & WILD)
# =============================================================================

def build_lake_pier_r2(wild: bool = False) -> tuple[bpy.types.Object, list]:
    name = "SM_FC_LakePier_Wild" if wild else "SM_FC_LakePier"
    clear_scene()
    b = HeroBuilder(name, seed=202612173 if not wild else 202612174)

    DECK_Z = PIER_Z        # -60.0 cm
    W_Z = WATER_Z          # -145.0 cm
    PILE_BOT = -310.0
    STAIR_X1 = 168.0
    WALK_X1 = 988.0
    THEAD_X1 = 1248.0

    S_DECK = 9     # Set10_Pier_DeckAndStairs
    S_PILE = 10    # Set11_Pier_PilingsAndSubstructure
    S_HRD = 11     # Set12_Pier_HardwareRopeBeacon
    S_WILD = 12    # Set13_Wild_StormDebris

    # -------------------------------------------------------------------------
    # A. 6-STEP VERANDA-TO-PIER TIMBER STAIRWAY (X in [0..168], Z=+50 -> -60 cm)
    # -------------------------------------------------------------------------
    n_steps = 6
    step_dx = STAIR_X1 / n_steps
    step_dz = (FL_Z - DECK_Z) / n_steps
    for sy_st in (-96.0, 0.0, 96.0):
        b.beam((2.0, sy_st, FL_Z - 14.0), (STAIR_X1 + 6.0, sy_st, DECK_Z - 14.0), 12.2, 18.2, "WetPierTimber", S_DECK)
    # Mossy shore stone landing pad embedded deep into lake bank (zero gap!)
    b.block((142.0, 0.0, DECK_Z - 64.0), (90.0, 228.0, 96.0), "MossyShoreStone", S_PILE, bevel_cm=2.2, segments=2)

    for si in range(n_steps):
        sx = (si + 0.5) * step_dx
        sz = FL_Z - (si + 0.55) * step_dz
        if wild and si == 3:
            b.block((sx, -16.0, sz - 3.0), (step_dx - 1.4, 162.0, 4.8), "WildDebrisWood", S_WILD, rot_deg=(3.5, 4.2, -2.0), bevel_cm=0.45, segments=1, jitter_uv=True, long_axis=1)
            continue
        b.block((sx, 0.0, sz), (step_dx - 1.2, 200.0, 5.0), "WeatheredPierDeck", S_DECK, bevel_cm=0.5, segments=2, jitter_uv=True, long_axis=1)
        # Carriage bolts pinning every stair tread (embedded -1.2 cm inside plank -> 0 coplanar!)
        for sy_b in (-96.0, 0.0, 96.0):
            b.cylinder((sx, sy_b, sz + 1.0), (sx, sy_b, sz + 3.1), 1.05, 0.85, "ForgedIron", S_HRD, segs=6)

    for sy_r in (-104.0, 104.0):
        b.block((12.0, sy_r, FL_Z + 38.0), (15.0, 15.0, 104.0), "DarkHewnTimber", S_DECK, bevel_cm=0.65, segments=2)
        b.block((STAIR_X1, sy_r, DECK_Z + 32.0), (15.8, 15.8, 122.0), "DarkHewnTimber", S_DECK, bevel_cm=0.65, segments=2)
        b.block((STAIR_X1, sy_r, DECK_Z + 94.5), (18.0, 18.0, 4.2), "DarkHewnTimber", S_DECK, bevel_cm=0.7, segments=1)
        if not (wild and sy_r > 0):
            b.beam((12.0, sy_r, FL_Z + 84.0), (STAIR_X1, sy_r, DECK_Z + 84.0), 8.8, 7.8, "DarkHewnTimber", S_DECK)
            b.beam((12.0, sy_r, FL_Z + 46.0), (STAIR_X1, sy_r, DECK_Z + 46.0), 6.8, 5.8, "WarmPlanedOak", S_DECK)

    # -------------------------------------------------------------------------
    # B. ORGANIC ROUND DEBARKED OAK PILINGS + BOLTED IRON COLLARS + CAP BEAMS + SWAY BRACES!
    # -------------------------------------------------------------------------
    walk_bents_x = (186.0, 382.0, 578.0, 774.0, 972.0)
    thead_bents_x = (1098.0, 1226.0)

    def add_round_oak_piling(px: float, py: float, top_z: float, tilted: bool = False):
        if tilted:
            b.cylinder((px, py, PILE_BOT), (px + 12.0, py + 18.0, top_z), 13.8, 11.4, "DebarkedOakPiling", S_PILE, segs=18, rings=4, organic_wobble_cm=1.2)
            return
        # Tapered organic debarked oak tree-trunk piling buried -80 cm into lakebed!
        b.cylinder((px, py, PILE_BOT), (px, py, top_z), 14.2, 11.6, "DebarkedOakPiling", S_PILE, segs=20, rings=5, organic_wobble_cm=1.1)
        # Waterline 2-piece bolted forged-iron pile-clamp collar (Z = W_Z + 22 cm)
        b.torus((px, py, W_Z + 22.0), 13.6, 1.55, "ForgedIron", S_HRD, axis="Z", major_segs=18, minor_segs=6)
        b.block((px + 14.5, py, W_Z + 22.0), (4.5, 6.2, 5.2), "ForgedIron", S_HRD, bevel_cm=0.25, segments=1)
        b.block((px - 14.5, py, W_Z + 22.0), (4.5, 6.2, 5.2), "ForgedIron", S_HRD, bevel_cm=0.25, segments=1)

        if top_z > DECK_Z + 20.0:
            # Chamfered pile-driver iron hoop band + beveled timber bollard cap (embedded -1.2 cm into piling top!)
            b.torus((px, py, top_z - 6.0), 12.2, 1.4, "ForgedIron", S_HRD, axis="Z", major_segs=18, minor_segs=6)
            b.cylinder((px, py, top_z - 1.2), (px, py, top_z + 4.5), 11.6, 8.6, "DarkHewnTimber", S_PILE, segs=16)
            # Forged-iron rope eye-bolt bolted cleanly into bollard neck (Z = DECK_Z + 76)!
            b.torus((px, py, DECK_Z + 76.0), 12.6, 1.15, "ForgedIron", S_HRD, axis="Z", major_segs=18, minor_segs=6)

    for bi, px in enumerate(walk_bents_x):
        for sy in (-1.0, 1.0):
            py = sy * 102.0
            is_slip_side = (sy > 0.0 and bi in (2, 3))
            is_stanchion = (not is_slip_side) and (bi in (1, 2, 3, 4))
            top_z = (DECK_Z + 92.0) if is_stanchion else (DECK_Z - 24.5)
            tilted = wild and (bi == 3 and sy < 0.0)
            add_round_oak_piling(px, py, top_z, tilted=tilted)
        # Heavy transverse cap beam + through-bolts + staggered double-sided diagonal sway braces!
        b.block((px, 0.0, DECK_Z - 29.25), (19.0, 236.0, 15.5), "WetPierTimber", S_PILE, bevel_cm=0.7, segments=2)
        for sx_b in (-10.2, 10.2):
            for sy_b in (-102.0, 102.0):
                b.block((px + sx_b, sy_b, DECK_Z - 29.25), (2.2, 3.6, 3.6), "ForgedIron", S_HRD, bevel_cm=0.2, segments=1)
        if bi >= 1:
            b.beam((px - 4.4, -98.0, W_Z + 12.0), (px - 4.4, 98.0, DECK_Z - 36.0), 7.2, 10.5, "WetPierTimber", S_PILE)
            b.beam((px + 4.4, 98.0, W_Z + 12.0), (px + 4.4, -98.0, DECK_Z - 36.0), 7.2, 10.5, "WetPierTimber", S_PILE)
            # Bolted iron gusset fish-plate at X-brace crossing center!
            b.block((px, 0.0, 0.5 * (W_Z + 12.0 + DECK_Z - 36.0)), (17.2, 14.0, 14.0), "ForgedIron", S_HRD, bevel_cm=0.25, segments=1)

    for ti, px in enumerate(thead_bents_x):
        for py in (-204.0, -76.0, 76.0, 204.0):
            is_stanchion = abs(py) > 150.0
            top_z = (DECK_Z + 92.0) if is_stanchion else (DECK_Z - 24.5)
            add_round_oak_piling(px, py, top_z)
        b.block((px, 0.0, DECK_Z - 29.25), (19.0, 446.0, 15.5), "WetPierTimber", S_PILE, bevel_cm=0.7, segments=2)
        for y_a, y_b in ((-200.0, -78.0), (78.0, 200.0)):
            b.beam((px - 4.4, y_a, W_Z + 12.0), (px - 4.4, y_b, DECK_Z - 36.0), 7.2, 10.5, "WetPierTimber", S_PILE)
            b.beam((px + 4.4, y_b, W_Z + 12.0), (px + 4.4, y_a, DECK_Z - 36.0), 7.2, 10.5, "WetPierTimber", S_PILE)

    # Longitudinal Stringers split into 4 natural scarf-jointed 2.68m bays -> tight UV packing!
    for sy_str in (-88.0, 0.0, 88.0):
        bay_l = (THEAD_X1 - STAIR_X1 - 8.0) / 4.0
        for bi_s in range(4):
            bx_s = STAIR_X1 + 4.0 + (bi_s + 0.5) * bay_l
            b.block((bx_s, sy_str, DECK_Z - 13.8), (bay_l - 0.6, 12.8, 13.4), "WetPierTimber", S_PILE, bevel_cm=0.5, segments=1)
    for sy_ts in (-192.0, -140.0, 140.0, 192.0):
        b.block((0.5 * (WALK_X1 + THEAD_X1), sy_ts, DECK_Z - 13.8), (THEAD_X1 - WALK_X1 - 4.0, 12.8, 13.4), "WetPierTimber", S_PILE, bevel_cm=0.5, segments=1)

    # -------------------------------------------------------------------------
    # C. INDIVIDUAL HAND-HEWN BEVELED DECK PLANKS + 220+ CARRIAGE BOLTS + WHEEL CURBS!
    # -------------------------------------------------------------------------
    n_walk_p = 38
    p_step = (WALK_X1 - STAIR_X1) / n_walk_p
    for pi in range(n_walk_p):
        px = STAIR_X1 + (pi + 0.5) * p_step
        if wild and pi in (10, 11, 22, 23):
            if pi in (10, 22):
                b.block((px, -24.0, DECK_Z - 9.0), (p_step - 2.0, 168.0, 4.8), "WildDebrisWood", S_WILD, rot_deg=(7.5, 11.0, -4.5), bevel_cm=0.45, segments=1, jitter_uv=True, long_axis=1)
            continue
        pw = 220.0 + b.rng.uniform(-2.6, 2.6)
        pz = DECK_Z - 2.5 + b.rng.uniform(-0.35, 0.35)
        b.block((px, b.rng.uniform(-1.2, 1.2), pz), (p_step - 1.5, pw, 5.0), "WeatheredPierDeck", S_DECK, rot_deg=(b.rng.uniform(-0.5, 0.5), b.rng.uniform(-0.4, 0.4), 0.0), bevel_cm=0.5, segments=2, jitter_uv=True, long_axis=1)
        # Galvanized carriage-bolt heads along all 3 stringer lines (embedded -2.5 cm inside plank -> 0 coplanar!)
        for sy_nb in (-88.0, 0.0, 88.0):
            b.cylinder((px, sy_nb, pz - 0.5), (px, sy_nb, pz + 3.05), 1.0, 0.8, "ForgedIron", S_HRD, segs=6)

    n_th_p = 12
    th_step = (THEAD_X1 - WALK_X1) / n_th_p
    for pi in range(n_th_p):
        px = WALK_X1 + (pi + 0.5) * th_step
        if wild and pi == 9:
            b.block((px, 38.0, DECK_Z - 7.5), (th_step - 2.0, 310.0, 4.8), "WildDebrisWood", S_WILD, rot_deg=(-5.5, 9.0, 3.0), bevel_cm=0.45, segments=1, jitter_uv=True, long_axis=1)
            continue
        pw = 440.0 + b.rng.uniform(-2.6, 2.6)
        pz = DECK_Z - 2.5 + b.rng.uniform(-0.3, 0.3)
        b.block((px, b.rng.uniform(-1.0, 1.0), pz), (th_step - 1.5, pw, 5.0), "WeatheredPierDeck", S_DECK, rot_deg=(b.rng.uniform(-0.4, 0.4), 0.0, 0.0), bevel_cm=0.5, segments=2, jitter_uv=True, long_axis=1)
        for sy_nb in (-192.0, -88.0, 0.0, 88.0, 192.0):
            b.cylinder((px, sy_nb, pz - 0.5), (px, sy_nb, pz + 3.05), 1.0, 0.8, "ForgedIron", S_HRD, segs=6)

    # Raised Timber Wheel-Guard Curb Rails on scupper drainage blocks (buried -1.2 cm into deck, +0.9 cm into curb -> 0 coplanar!)
    if not wild:
        for sx_a, sx_b, cy_c in ((210.0, 946.0, -100.0), (210.0, 520.0, 100.0), (800.0, 946.0, 100.0)):
            b.block((0.5 * (sx_a + sx_b), cy_c, DECK_Z + 6.4), (sx_b - sx_a, 8.2, 6.2), "DarkHewnTimber", S_DECK, bevel_cm=0.45, segments=1)
            for scx in range(int(sx_a) + 30, int(sx_b) - 10, 110):
                b.block((float(scx), cy_c, DECK_Z + 1.5), (16.0, 9.6, 5.4), "WetPierTimber", S_DECK, bevel_cm=0.2, segments=1)

    # South Boat-Boarding Step (+Y side, X in [540..780]) + Rubbed Timber Fender Logs + Hanging Hemp Rope Bumpers!
    for sx_bs in (566.0, 754.0):
        b.cylinder((sx_bs, 152.0, PILE_BOT), (sx_bs, 152.0, -114.0), 10.5, 9.2, "DebarkedOakPiling", S_PILE, segs=16, rings=3, organic_wobble_cm=0.7)
        b.block((sx_bs, 134.0, -118.0), (14.0, 62.0, 12.0), "WetPierTimber", S_PILE, bevel_cm=0.5, segments=1)
    for bpi in range(2):
        b.block((660.0, 127.0 + bpi * 25.0, -110.2), (242.0, 22.8, 4.6), "WeatheredPierDeck", S_DECK, bevel_cm=0.45, segments=2, jitter_uv=True, long_axis=0)
    # Intermediate step supported by stepped mortise brackets (9.5 vs 7.6 cm, ledger top -87.2 clear of step bottom -86.3!)
    b.block((660.0, 118.0, -84.0), (132.0, 22.0, 4.6), "WeatheredPierDeck", S_DECK, bevel_cm=0.45, segments=2, jitter_uv=True, long_axis=0)
    for sx_hb in (606.0, 714.0):
        b.block((sx_hb, 114.0, -90.5), (9.5, 10.0, 46.0), "WetPierTimber", S_PILE, bevel_cm=0.35, segments=1)
        b.block((sx_hb, 116.0, -90.4), (7.6, 22.0, 6.2), "WetPierTimber", S_PILE, bevel_cm=0.3, segments=1)

    # Vertical Rubbed-Timber Boat-Slip Fender Logs + Hanging Coiled Hemp Rope Hull Bumpers (protects user's M3 Rowboat!)
    for fx_b in (512.0, 808.0):
        b.cylinder((fx_b, 116.0, W_Z - 35.0), (fx_b, 116.0, DECK_Z + 12.0), 8.2, 7.6, "DebarkedOakPiling", S_PILE, segs=14, rings=2)
        b.torus((fx_b, 116.0, DECK_Z - 14.0), 8.4, 1.1, "ForgedIron", S_HRD, axis="Z", major_segs=14, minor_segs=6)
    if not wild:
        for rx_b in (604.0, 716.0):
            # Hanging cylindrical coiled hemp rope hull fender bumper on south boat-step outer edge!
            b.cylinder((rx_b, 168.0, -138.0), (rx_b, 168.0, -110.0), 6.2, 6.2, "BraidedHempRope", S_HRD, segs=14)
            for ci_r in range(5):
                b.torus((rx_b, 168.0, -134.0 + ci_r * 5.2), 6.2, 1.45, "BraidedHempRope", S_HRD, axis="Z", major_segs=14, minor_segs=8)
            b.cylinder((rx_b, 166.0, -112.0), (rx_b, 161.0, -104.0), 1.1, 1.1, "BraidedHempRope", S_HRD, segs=8)

    # -------------------------------------------------------------------------
    # D. 2.5-TURN STANCHION-WRAPPED 3-STRAND BRAIDED HEMP ROPES + CLEATS + ROD RACK + LANTERN GALLOWS!
    # -------------------------------------------------------------------------
    def add_stanchion_rope_wraps(px: float, py: float, z_mid: float):
        """Wrap 2.5 tight helical turns of braided 3-strand hemp rope physically around round bollard stanchion!"""
        pts = []
        n_w = 24
        r_wrap = 13.4
        for k in range(n_w + 1):
            t = k / n_w
            ang = t * 2.5 * 2.0 * math.pi
            pts.append((px + math.cos(ang) * r_wrap, py + math.sin(ang) * r_wrap, z_mid - 4.8 + t * 9.6))
        b.tube_path(pts, radius_cm=1.95, mat="BraidedHempRope", set_idx=S_HRD, segs=8, twist_strands=3, pitch_cm=9.5)

    def add_rope_swag(p0: tuple[float, float, float], p1: tuple[float, float, float], sag_cm: float = 20.0, set_use: int = S_HRD):
        pts = []
        n_seg = 12
        for k in range(n_seg + 1):
            t = k / n_seg
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            z = p0[2] + (p1[2] - p0[2]) * t - sag_cm * 4.0 * t * (1.0 - t)
            pts.append((x, y, z))
        b.tube_path(pts, radius_cm=2.25, mat="BraidedHempRope", set_idx=set_use, segs=8, twist_strands=3, pitch_cm=10.5)

    n_rope_pts = [
        (STAIR_X1, -104.0, DECK_Z + 76.0),
        (382.0, -102.0, DECK_Z + 76.0),
        (578.0, -102.0, DECK_Z + 76.0),
        (774.0, -102.0, DECK_Z + 76.0),
        (972.0, -102.0, DECK_Z + 76.0),
        (1098.0, -204.0, DECK_Z + 76.0),
        (1226.0, -204.0, DECK_Z + 76.0),
    ]
    for idx_rp, rp in enumerate(n_rope_pts):
        if idx_rp >= 1 and not (wild and idx_rp == 3):
            add_stanchion_rope_wraps(rp[0], rp[1], rp[2])
    for ri in range(len(n_rope_pts) - 1):
        if wild and ri in (2, 3):
            if ri == 2:
                # Snapped braided rope end dangling down toward lake!
                p_st = n_rope_pts[2]
                b.tube_path([(p_st[0], p_st[1], p_st[2]), (p_st[0] + 18.0, p_st[1] - 4.0, p_st[2] - 28.0), (p_st[0] + 24.0, p_st[1] - 6.0, p_st[2] - 66.0)], 2.1, "BraidedHempRope", S_WILD, segs=8, twist_strands=3, pitch_cm=10.0)
            continue
        add_rope_swag(n_rope_pts[ri], n_rope_pts[ri + 1], sag_cm=(38.0 if (wild and ri == 4) else 20.0))

    # South side wraps & swags
    for sp in ((382.0, 102.0, DECK_Z + 76.0), (972.0, 102.0, DECK_Z + 76.0), (1098.0, 204.0, DECK_Z + 76.0), (1226.0, 204.0, DECK_Z + 76.0)):
        add_stanchion_rope_wraps(sp[0], sp[1], sp[2])
    add_rope_swag((STAIR_X1, 104.0, DECK_Z + 76.0), (382.0, 102.0, DECK_Z + 76.0), sag_cm=20.0)
    if not wild:
        add_rope_swag((972.0, 102.0, DECK_Z + 76.0), (1098.0, 204.0, DECK_Z + 76.0), sag_cm=20.0)
        add_rope_swag((1098.0, 204.0, DECK_Z + 76.0), (1226.0, 204.0, DECK_Z + 76.0), sag_cm=20.0)

    # 4 Sculpted Cast-Iron Double-Horn Marine Mooring Cleats (cleanly overlapped tiers & buried base -> 0.0 cm^2!)
    for cx_c, cy_c, yaw_c in ((542.0, 98.0, 0.0), (778.0, 98.0, 0.0), (1234.0, -124.0, 90.0), (1234.0, 124.0, 90.0)):
        b.block((cx_c, cy_c, DECK_Z + 1.1), (20.0, 8.4, 4.4), "ForgedIron", S_HRD, rot_deg=(0.0, 0.0, yaw_c), bevel_cm=0.5, segments=2)
        b.block((cx_c, cy_c, DECK_Z + 5.4), (9.6, 4.8, 6.2), "ForgedIron", S_HRD, rot_deg=(0.0, 0.0, yaw_c), bevel_cm=0.45, segments=2)
        b.block((cx_c, cy_c, DECK_Z + 9.2), (28.5, 5.8, 3.6), "ForgedIron", S_HRD, rot_deg=(0.0, 0.0, yaw_c), bevel_cm=0.8, segments=2)
        for sx_cb in (-7.0, 7.0):
            dx_r = sx_cb * math.cos(math.radians(yaw_c))
            dy_r = sx_cb * math.sin(math.radians(yaw_c))
            b.cylinder((cx_c + dx_r, cy_c + dy_r, DECK_Z + 2.0), (cx_c + dx_r, cy_c + dy_r, DECK_Z + 4.3), 1.1, 0.9, "ForgedIron", S_HRD, segs=6)
    for mx_r in (558.0, 762.0):
        b.block((mx_r, 111.5, DECK_Z - 12.0), (9.0, 3.2, 9.0), "ForgedIron", S_HRD, bevel_cm=0.35, segments=1)
        b.torus((mx_r, 115.5, DECK_Z - 17.5), 6.2, 1.35, "ForgedIron", S_HRD, axis="Y", major_segs=16, minor_segs=8)

    # Carved Angler's Rod-Rest Rack on South T-Head edge (bases embedded -2.0 cm into deck -> 0 coplanar!)
    if not wild:
        for rx_p in (1126.0, 1198.0):
            b.block((rx_p, 190.0, DECK_Z + 37.0), (9.4, 9.4, 78.0), "DarkHewnTimber", S_HRD, bevel_cm=0.55, segments=2)
            b.block((rx_p, 190.0, DECK_Z + 4.0), (12.8, 12.8, 13.0), "ForgedIron", S_HRD, bevel_cm=0.25, segments=1)
        b.block((1162.0, 190.0, DECK_Z + 72.0), (88.0, 11.2, 7.2), "CarvedHeartwoodOak", S_HRD, bevel_cm=0.55, segments=2)
        for ri in range(4):
            ux = 1132.0 + ri * 20.0
            b.torus((ux, 184.0, DECK_Z + 77.5), 3.4, 0.95, "AntiqueBrass", S_HRD, axis="Y", major_segs=14, minor_segs=8)
            b.cylinder((ux, 184.0, DECK_Z + 73.0), (ux, 184.0, DECK_Z + 76.5), 1.3, 1.3, "AntiqueBrass", S_HRD, segs=8)

    # Signature Scroll-Forged Pier-End Lantern Gallows Post (embedded -3.0 cm into deck -> 0 coplanar!)
    gx_p, gy_p = 1168.0, -188.0
    if not wild:
        b.block((gx_p, gy_p, DECK_Z + 112.5), (16.2, 16.2, 231.0), "DarkHewnTimber", S_HRD, bevel_cm=0.85, segments=2)
        b.block((gx_p, gy_p, DECK_Z + 10.5), (20.4, 20.4, 23.0), "ForgedIron", S_HRD, bevel_cm=0.35, segments=1)
        b.block((gx_p, gy_p, DECK_Z + 230.5), (20.0, 20.0, 8.0), "DarkHewnTimber", S_HRD, bevel_cm=0.8, segments=2)
        # Tenon arm + diagonal brace + S-scrolled wrought-iron bracket + end iron finial strap!
        b.block((gx_p, gy_p + 42.0, DECK_Z + 216.0), (12.4, 84.0, 12.4), "DarkHewnTimber", S_HRD, bevel_cm=0.6, segments=2)
        b.beam((gx_p, gy_p + 6.0, DECK_Z + 158.0), (gx_p, gy_p + 56.0, DECK_Z + 212.0), 8.6, 8.6, "DarkHewnTimber", S_HRD)
        # S-scroll wrought-iron filigree inside bracket triangle!
        b.torus((gx_p, gy_p + 24.0, DECK_Z + 196.0), 10.5, 1.15, "ForgedIron", S_HRD, axis="X", major_segs=18, minor_segs=8)
        b.torus((gx_p, gy_p + 46.0, DECK_Z + 204.0), 6.2, 1.0, "ForgedIron", S_HRD, axis="X", major_segs=14, minor_segs=8)
        b.block((gx_p, gy_p + 76.0, DECK_Z + 216.0), (15.0, 12.0, 15.0), "ForgedIron", S_HRD, bevel_cm=0.3, segments=1)
        b.torus((gx_p, gy_p + 76.0, DECK_Z + 206.0), 3.6, 0.95, "ForgedIron", S_HRD, axis="X", major_segs=14, minor_segs=8)
        # Detailed 6-sided Antique-Brass & Leaded-Glass Fisherman's Beacon Lantern suspended on 5 iron chain links!
        add_hex_fisherman_lantern(b, (gx_p, gy_p + 76.0, DECK_Z + 202.0), set_idx=S_HRD, chain_links=5, scale=1.08, lit=True)
    else:
        b.beam((gx_p, gy_p, DECK_Z), (gx_p - 12.0, gy_p - 16.0, DECK_Z + 198.0), 15.5, 15.5, "WildDebrisWood", S_WILD)
        b.beam((gx_p - 11.0, gy_p - 14.0, DECK_Z + 188.0), (gx_p - 8.0, gy_p + 48.0, DECK_Z + 156.0), 11.2, 11.2, "WildDebrisWood", S_WILD)
        for li in range(4):
            b.torus((gx_p - 8.0, gy_p + 44.0, DECK_Z + 150.0 - li * 4.5), 2.4, 0.6, "RustyIron", S_WILD, axis=("X" if li % 2 == 0 else "Y"), major_segs=12, minor_segs=6)

    # Exact walkable KBoxElem colliders (25 boxes — ALL stair handrails, north/south rope rails & T-head flare/side rails covered; boat slip X in [525..795] +Y & front casting edge X=1248 100% OPEN!)
    for si in range(n_steps):
        sx = (si + 0.5) * step_dx
        z_top = FL_Z - (si + 0.55) * step_dz + 2.4
        z_bot = DECK_Z - 20.0
        b.add_collider((sx, 0.0, 0.5 * (z_top + z_bot)), (step_dx + 2.0, 200.0, z_top - z_bot))
    b.add_collider((578.0, 0.0, DECK_Z - 16.0), (824.0, 220.0, 32.0))
    b.add_collider((1118.0, 0.0, DECK_Z - 16.0), (264.0, 440.0, 32.0))
    b.add_collider((660.0, 118.0, -96.0), (132.0, 22.0, 24.0))
    b.add_collider((660.0, 139.0, -124.0), (242.0, 48.0, 32.0))
    # 4 Stepped Stair Handrail Barriers (left & right of 6-step stair, top follows rail smoothly!)
    for sy_sr in (-104.0, 104.0):
        b.add_collider((44.0, sy_sr, 84.0), (84.0, 20.0, 102.0))
        b.add_collider((128.0, sy_sr, 30.0), (88.0, 20.0, 102.0))
    # Main Walkway North Rope Rail (full span X=168..982)
    b.add_collider((575.0, -104.0, DECK_Z + 52.0), (814.0, 22.0, 104.0))
    # Main Walkway South Rope Rail WEST of boat slip (X=168..520, boat slip X=525..795 100% OPEN!)
    b.add_collider((344.0, 104.0, DECK_Z + 52.0), (352.0, 22.0, 104.0))
    # Main Walkway South Rope Rail EAST of boat slip (X=800..980)
    b.add_collider((890.0, 104.0, DECK_Z + 52.0), (180.0, 22.0, 104.0))
    # T-Head North & South Flared Rope Rails (3 tight non-intrusive stepped boxes per diagonal stanchion line (972,±102)->(1098,±204))
    for sy_f in (-1.0, 1.0):
        b.add_collider((994.0, sy_f * 122.0, DECK_Z + 52.0), (46.0, 34.0, 104.0))
        b.add_collider((1036.0, sy_f * 156.0, DECK_Z + 52.0), (46.0, 34.0, 104.0))
        b.add_collider((1078.0, sy_f * 190.0, DECK_Z + 52.0), (46.0, 34.0, 104.0))
    # T-Head North & South Outer Rope Rails (X=1088..1240; front lakeside fishing edge X=1248 stays OPEN!)
    b.add_collider((1164.0, -204.0, DECK_Z + 52.0), (156.0, 22.0, 104.0))
    b.add_collider((1164.0, 204.0, DECK_Z + 52.0), (156.0, 22.0, 104.0))

    obj = b.finalize_object(
        ground_mud_cm=0.0,
        deck_mud_z_cm=DECK_Z,
        ao_radius_m=0.46,
        stain_zones=[
            ((700.0, 0.0, W_Z + 15.0), (620.0, 280.0, 74.0), 0.95),
            ((1150.0, 30.0, DECK_Z), (130.0, 165.0, 24.0), 0.55),
            ((660.0, 136.0, -108.0), (145.0, 52.0, 36.0), 0.72),
        ],
        wear_zones=[
            ((84.0, 0.0, -5.0), (96.0, 86.0, 68.0), 0.76),
            ((578.0, 0.0, DECK_Z), (430.0, 78.0, 18.0), 0.72),
            ((1118.0, 0.0, DECK_Z), (125.0, 180.0, 18.0), 0.68),
        ],
    )
    return obj, b.colliders


if __name__ == "__main__":
    # Quick geometry sanity build saving working .blend scenes for the 4K UV Pack + OptiX Baker!
    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    for label, fn in (
        ("SM_FC_FishingCabin", lambda: build_fishing_cabin_r2(wild=False)),
        ("SM_FC_FishingCabin_Wild", lambda: build_fishing_cabin_r2(wild=True)),
        ("SM_FC_LakePier", lambda: build_lake_pier_r2(wild=False)),
        ("SM_FC_LakePier_Wild", lambda: build_lake_pier_r2(wild=True)),
    ):
        obj, colls = fn()
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
        non_m = sum(1 for e in bm.edges if len(e.link_faces) > 2)
        tris = sum(len(f.verts) - 2 for f in bm.faces)
        bm.free()
        out_bl = BLEND_DIR / f"{label}_R2_Source.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(out_bl))
        print(f"[R2-HERO-GEOM] {label:26s} | tris={tris:7d} | open={open_e} | non_man={non_m} | colls={len(colls)} -> {out_bl.name}", flush=True)
