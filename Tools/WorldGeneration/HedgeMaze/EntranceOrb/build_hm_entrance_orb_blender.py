"""Blender 5.1 asset generator (V3 Photorealistic Abyssal Singularity) for the Hedge Maze Entrance Orb.

Generates 7 sculpted, high-density, organically varied FBX static meshes (UE cm scale)
in F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EntranceOrb_20261230/:

  1. SM_HM_Orb_SingularityCore.fbx   - R = 94 cm high-res 64x44 sphere (boiling WPO event-horizon core)
  2. SM_HM_Orb_CoronaFlares.fbx      - Nested R = 114 & 134 cm turbulent dark-ether/plasma corona shells
                                       + 6 organic undulating solar-prominence flare petals licking off the surface
  3. SM_HM_Orb_GravitationalLens.fbx - R = 176 cm smooth gravitational refraction/lensing distortion shell
  4. SM_HM_Orb_DarkEtherSwirl.fbx    - 8 wide ruffled billowing 3D spiral smoke/ether ribbons (96 steps)
                                       violently sweeping inward from R=395 cm -> R=90 cm (translucent dark-violet smoke)
  5. SM_HM_Orb_EnergyFilaments.fbx   - 10 organically perturbed jagged spiral plasma/lightning ribbons (96 steps)
                                       racing inward from R=425 cm -> R=88 cm (crackling electric-violet arcs)
  6. SM_HM_Orb_GroundSiphon.fbx      - Swirling ground-to-orb etheric updraft funnel & 6 rising mist tendrils
                                       lifting off meadow grass (Z=-220 cm rel) spiraling straight up into orb underside!
  7. SM_HM_Orb_ConvergingSparks.fbx  - 220 varied-scale velocity-elongated sparks & drifting violet cinders
                                       (1.8..5.0 cm) with rest center in UV1/UV2 for GPU helical inward WPO

All meshes are centered at the orb center (0, 0, 0). Actor sits at GroundZ and places
the orb center at relative Z = +205 cm (so GroundSiphon bottom at rel Z = -212 cm touches GroundZ - 7 cm!).
"""
from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT_DIR = Path(
    os.environ.get(
        "FPSGAME_ISOLATED_OUT_DIR",
        r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EntranceOrb_20261230",
    )
)
OUT_DIR.mkdir(parents=True, exist_ok=True)

CORE_RADIUS_CM = 94.0
LENS_RADIUS_CM = 176.0
ORB_CENTER_HEIGHT_CM = 205.0
MOTE_ENCODE_MAX_CM = 460.0


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01


def ensure_material(name: str):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    return mat


def export_fbx(obj, fbx_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
        colors_type="SRGB",
    )


def add_uv_sphere_to_bmesh(bm, uv_layer, col_layer, radius_cm: float, segs: int, rings: int, col_rgba=(1.0, 0.0, 0.0, 1.0), wobble_amp: float = 0.0, seed: int = 0):
    rng = random.Random(seed)
    res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius_cm, calc_uvs=True)
    verts = res["verts"]
    if wobble_amp > 0.0:
        for v in verts:
            d = v.co.normalized()
            w = (
                math.sin(d.x * 5.0 + d.y * 4.0 + seed) * math.cos(d.z * 5.5 - seed * 0.7)
                + 0.5 * math.sin(d.y * 9.0 - d.z * 8.0)
            )
            v.co = d * (radius_cm + w * wobble_amp)
    vert_set = set(verts)
    for f in bm.faces:
        if all(v in vert_set for v in f.verts):
            f.smooth = True
            for loop in f.loops:
                co = loop.vert.co.normalized()
                u = 0.5 + math.atan2(co.y, co.x) / (2.0 * math.pi)
                v = 0.5 + math.asin(max(-1.0, min(1.0, co.z))) / math.pi
                loop[uv_layer].uv = (u, v)
                if col_layer is not None:
                    loop[col_layer] = col_rgba


def build_singularity_core():
    name = "SM_HM_Orb_SingularityCore"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(ensure_material("M_HM_Orb_SingularityCore"))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    add_uv_sphere_to_bmesh(bm, uv_layer, None, CORE_RADIUS_CM, 64, 44)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def build_gravitational_lens():
    name = "SM_HM_Orb_GravitationalLens"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(ensure_material("M_HM_Orb_GravitationalLens"))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    add_uv_sphere_to_bmesh(bm, uv_layer, None, LENS_RADIUS_CM, 48, 32)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def build_corona_flares():
    """Builds 2 organically perturbed nested billowing plasma/smoke shells (R=112, 134 cm)
    plus a skewed chaotic accretion-halo veil wrapping the orb so there is ZERO cartoon bubble edge!"""
    name = "SM_HM_Orb_CoronaFlares"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(ensure_material("M_HM_Orb_CoronaFlares"))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    # Inner turbulent photosphere mist shell (VC.r = 1.0 inner brighter, VC.g = 0.0 shell mode)
    add_uv_sphere_to_bmesh(bm, uv_layer, col_layer, 112.0, 48, 32, col_rgba=(1.0, 0.0, 0.25, 1.0), wobble_amp=5.5, seed=17)
    # Outer tattered dark-violet storm vapor shell (VC.r = 0.68 softer, VC.g = 0.45 outer smoky)
    add_uv_sphere_to_bmesh(bm, uv_layer, col_layer, 138.0, 44, 28, col_rgba=(0.68, 0.45, 0.78, 1.0), wobble_amp=9.0, seed=39)

    # Skewed organic gravitational accretion disc / swirling dust-plasma skirt around orb equator
    # (R_inner = 96 cm -> R_outer = 235 cm, subtly undulating like a cosmic accretion disk!)
    rot_disc = Matrix.Rotation(math.radians(24.0), 3, "X") @ Matrix.Rotation(math.radians(-16.0), 3, "Y")
    az_steps = 72
    rad_steps = 10
    r_in, r_out = 96.0, 238.0
    rings = []
    for ri in range(rad_steps + 1):
        tr = ri / float(rad_steps)
        r = r_in + (r_out - r_in) * (tr ** 1.15)
        ring = []
        for ai in range(az_steps):
            ang = ai * (2.0 * math.pi / az_steps)
            z_wave = (math.sin(ang * 3.0 + tr * 4.0) * 14.0 + math.cos(ang * 5.0 - tr * 3.0) * 7.0) * tr
            p = rot_disc @ Vector((r * math.cos(ang), r * math.sin(ang), z_wave))
            ring.append(bm.verts.new(p))
        rings.append((ring, tr))

    for ri in range(rad_steps):
        r0, t0 = rings[ri]
        r1, t1 = rings[ri + 1]
        for ai in range(az_steps):
            an = (ai + 1) % az_steps
            f = bm.faces.new((r0[ai], r0[an], r1[an], r1[ai]))
            f.smooth = True
            u0 = ai / float(az_steps)
            u1 = (ai + 1) / float(az_steps)
            # Soft bell radial fade: 0 at inner plunge & outer edge, peaks around R=130..165 cm
            def disc_env(t):
                return math.sin(min(1.0, t / 0.22) * math.pi * 0.5) * (1.0 - max(0.0, (t - 0.35) / 0.65) ** 1.5)
            uvs = [(u0 * 3.0, t0), (u1 * 3.0, t0), (u1 * 3.0, t1), (u0 * 3.0, t1)]
            envs = [disc_env(t0), disc_env(t0), disc_env(t1), disc_env(t1)]
            for loop, uv, ev in zip(f.loops, uvs, envs):
                loop[uv_layer].uv = uv
                # VC.r = radial env, VC.g = 1.0 (accretion disc mode!), VC.b = phase
                loop[col_layer] = (max(0.0, min(1.0, ev)), 1.0, 0.5, 1.0)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def build_dark_ether_swirl():
    """Builds 8 wide, softly ruffled 3D spiral smoke/ether wind-curtains (96 steps)
    sweeping organically inward from R=380..430 cm -> R=88 cm.
    Designed for translucent dark-violet smoky ether + glowing plasma ridges (NOT cartoon wires!)."""
    name = "SM_HM_Orb_DarkEtherSwirl"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(ensure_material("M_HM_Orb_DarkEtherSwirl"))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    # (az0, tilt_deg, roll_deg, r_outer, turns, w_out, w_in, phase, dark_weight)
    specs = [
        (0.00,  18.0,   5.0, 390.0, 1.35, 86.0, 34.0, 0.00, 1.0),
        (1.57, -22.0,  64.0, 415.0, 1.45, 78.0, 30.0, 0.14, 0.85),
        (3.14,  26.0, 128.0, 385.0, 1.32, 84.0, 32.0, 0.28, 1.0),
        (4.71, -16.0, 210.0, 405.0, 1.40, 74.0, 28.0, 0.42, 0.90),
        (0.75,  44.0,  92.0, 365.0, 1.22, 68.0, 26.0, 0.56, 0.80),
        (2.35, -42.0, 174.0, 372.0, 1.28, 66.0, 26.0, 0.70, 0.85),
        (3.92,  35.0, 268.0, 395.0, 1.38, 72.0, 28.0, 0.84, 0.95),
        (5.45, -34.0, 325.0, 380.0, 1.30, 70.0, 28.0, 0.93, 0.88),
    ]

    steps = 96
    r_inner = CORE_RADIUS_CM * 0.92
    for idx, (az0, tilt_deg, roll_deg, r_outer, turns, w_out, w_in, phase, dark_w) in enumerate(specs):
        rot = Matrix.Rotation(math.radians(roll_deg), 3, "Z") @ Matrix.Rotation(math.radians(tilt_deg), 3, "X")
        pts = []
        for s in range(steps + 1):
            t = s / float(steps)
            # Smooth gravitational spiral decay with slight organic turbulence wobble
            r = r_inner + (r_outer - r_inner) * ((1.0 - t) ** 1.42)
            theta = az0 + t * turns * 2.0 * math.pi
            z_off = (1.0 - t) * (36.0 * math.sin(t * math.pi * 1.6 + phase * 6.283) + 14.0 * math.cos(t * 9.0 + idx))
            p_loc = Vector((r * math.cos(theta), r * math.sin(theta), z_off))
            pts.append(rot @ p_loc)

        # Curved 3-vertex-wide cupped ribbon profile (gives natural volumetric shading & soft curl!)
        for fin in range(2):
            ring_verts = []
            for s in range(steps + 1):
                t = s / float(steps)
                p = pts[s]
                tangent = (pts[min(steps, s + 1)] - pts[max(0, s - 1)]).normalized()
                radial = p.normalized()
                side_a = tangent.cross(radial)
                if side_a.length < 1e-5:
                    side_a = tangent.cross(Vector((0, 0, 1)))
                side_a.normalize()
                side_b = tangent.cross(side_a).normalized()

                twist = t * math.pi * 1.85 + fin * (math.pi * 0.5) + phase * 3.14
                w_dir = side_a * math.cos(twist) + side_b * math.sin(twist)
                cup_dir = -side_a * math.sin(twist) + side_b * math.cos(twist)

                # Smooth pointed dissolution all the way to 0 width at outer tip (ZERO blunt cut ends!)
                tip_taper = (t / 0.28) ** 0.85 if t < 0.28 else 1.0
                half_w = max(0.4, 0.5 * (w_out * (1.0 - t) + w_in * t) * tip_taper)
                cup_depth = half_w * 0.22

                v_l = bm.verts.new(p - w_dir * half_w + cup_dir * cup_depth)
                v_c = bm.verts.new(p)
                v_r = bm.verts.new(p + w_dir * half_w + cup_dir * cup_depth)
                ring_verts.append((v_l, v_c, v_r, t))

            for s in range(steps):
                a_l, a_c, a_r, ta = ring_verts[s]
                b_l, b_c, b_r, tb = ring_verts[s + 1]
                def env_r(tv):
                    fi = min(1.0, max(0.0, tv / 0.26))
                    fi = fi * fi * (3.0 - 2.0 * fi)
                    fo = 1.0 - min(1.0, max(0.0, (tv - 0.86) / 0.14))
                    return max(0.0, min(1.0, fi * fo))
                for (q0, q1, q2, q3, u_a, u_b) in [
                    (a_l, a_c, b_c, b_l, 0.0, 0.5),
                    (a_c, a_r, b_r, b_c, 0.5, 1.0),
                ]:
                    try:
                        f = bm.faces.new((q0, q1, q2, q3))
                    except ValueError:
                        continue
                    f.smooth = True
                    uvs = [(u_a, ta), (u_b, ta), (u_b, tb), (u_a, tb)]
                    rs = [env_r(ta), env_r(ta), env_r(tb), env_r(tb)]
                    for loop, uv, rm in zip(f.loops, uvs, rs):
                        loop[uv_layer].uv = uv
                        loop[col_layer] = (rm, phase, dark_w, 1.0)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def build_energy_filaments():
    """Builds 10 organically jittered, forked-feeling spiral electric plasma/lightning ribbons
    sweeping inward from R=390..440 cm -> R=86 cm."""
    name = "SM_HM_Orb_EnergyFilaments"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(ensure_material("M_HM_Orb_EnergyFilaments"))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    rng = random.Random(20261239)
    steps = 96
    r_inner = CORE_RADIUS_CM * 0.90

    for i in range(10):
        az0 = i * (2.0 * math.pi / 10.0) + rng.uniform(-0.18, 0.18)
        tilt_deg = rng.uniform(-48.0, 48.0)
        roll_deg = rng.uniform(0.0, 360.0)
        r_outer = rng.uniform(370.0, 435.0)
        turns = rng.uniform(1.30, 1.75)
        w_out = rng.uniform(22.0, 32.0)
        w_in = rng.uniform(11.0, 16.0)
        phase = (i * 0.113 + rng.uniform(0.0, 0.06)) % 1.0
        speed_tag = rng.uniform(0.45, 1.0)
        handed = 1.0 if (i % 4 != 3) else -1.0

        rot = Matrix.Rotation(math.radians(roll_deg), 3, "Z") @ Matrix.Rotation(math.radians(tilt_deg), 3, "X")
        pts = []
        # Deterministic organic jagged electric micro-kinks along path (subtle ±12 cm crackling feel)
        j_seed = rng.uniform(0.0, 100.0)
        for s in range(steps + 1):
            t = s / float(steps)
            r = r_inner + (r_outer - r_inner) * ((1.0 - t) ** 1.48)
            theta = az0 + handed * t * turns * 2.0 * math.pi
            crack = (1.0 - t * 0.6) * (
                9.0 * math.sin(t * 23.0 + j_seed)
                + 5.5 * math.cos(t * 41.0 - j_seed * 1.7)
            )
            z_off = (1.0 - t) * 28.0 * math.sin(t * 4.5 + phase * 6.283) + crack
            p_loc = Vector(((r + crack * 0.55) * math.cos(theta), (r + crack * 0.55) * math.sin(theta), z_off))
            pts.append(rot @ p_loc)

        for fin in range(2):
            ring_verts = []
            for s in range(steps + 1):
                t = s / float(steps)
                p = pts[s]
                tangent = (pts[min(steps, s + 1)] - pts[max(0, s - 1)]).normalized()
                radial = p.normalized()
                side_a = tangent.cross(radial)
                if side_a.length < 1e-5:
                    side_a = tangent.cross(Vector((0, 0, 1)))
                side_a.normalize()
                side_b = tangent.cross(side_a).normalized()
                twist = t * math.pi * 2.2 + fin * (math.pi * 0.5)
                w_dir = side_a * math.cos(twist) + side_b * math.sin(twist)
                tip_taper = (t / 0.26) ** 0.85 if t < 0.26 else 1.0
                half_w = max(0.4, 0.5 * (w_out * (1.0 - t) + w_in * t) * tip_taper)
                ring_verts.append((bm.verts.new(p - w_dir * half_w), bm.verts.new(p + w_dir * half_w), t))

            for s in range(steps):
                a0, a1, ta = ring_verts[s]
                b0, b1, tb = ring_verts[s + 1]
                try:
                    f = bm.faces.new((a0, a1, b1, b0))
                except ValueError:
                    continue
                f.smooth = True
                def env_r(tv):
                    fi = min(1.0, max(0.0, tv / 0.20))
                    fo = 1.0 - min(1.0, max(0.0, (tv - 0.89) / 0.11))
                    return max(0.0, min(1.0, fi * fo))
                uvs = [(0.0, ta), (1.0, ta), (1.0, tb), (0.0, tb)]
                rs = [env_r(ta), env_r(ta), env_r(tb), env_r(tb)]
                for loop, uv, rm in zip(f.loops, uvs, rs):
                    loop[uv_layer].uv = uv
                    loop[col_layer] = (rm, phase, speed_tag, 1.0)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def build_ground_siphon():
    """Builds an organic wispy ground-to-orb etheric updraft (NO stepped horizontal rings!):
    1 softly flared billowing smoke funnel + 8 steeply rising twisted mist tendrils lifting off
    the meadow floor (rel Z = -215 cm) and spiraling gently up into the orb's underside."""
    name = "SM_HM_Orb_GroundSiphon"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(ensure_material("M_HM_Orb_GroundSiphon"))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    # 1) Soft tapered atmospheric vortex veil rising from meadow floor -> orb underside
    z_bot = -(ORB_CENTER_HEIGHT_CM + 10.0)
    z_top = -58.0
    az_steps = 56
    h_steps = 32
    rings = []
    for hi in range(h_steps + 1):
        tv = hi / float(h_steps)
        z = z_bot + (z_top - z_bot) * tv
        r = 62.0 + 210.0 * ((1.0 - tv) ** 1.65)
        twist = tv * math.pi * 0.85
        ring = []
        for ai in range(az_steps):
            ang = ai * (2.0 * math.pi / az_steps) + twist
            wob = 16.0 * math.sin(ang * 3.0 + tv * 4.0) * (1.0 - tv * 0.45)
            ring.append(bm.verts.new(Vector(((r + wob) * math.cos(ang), (r + wob) * math.sin(ang), z))))
        rings.append((ring, tv))

    for hi in range(h_steps):
        r0, t0 = rings[hi]
        r1, t1 = rings[hi + 1]
        for ai in range(az_steps):
            an = (ai + 1) % az_steps
            f = bm.faces.new((r0[ai], r0[an], r1[an], r1[ai]))
            f.smooth = True
            u0 = (ai / float(az_steps)) * 2.0
            u1 = ((ai + 1) / float(az_steps)) * 2.0
            def v_env(tv):
                fi = min(1.0, max(0.0, tv / 0.28))
                fi = fi * fi * (3.0 - 2.0 * fi)
                fo = 1.0 - min(1.0, max(0.0, (tv - 0.72) / 0.28))
                return max(0.0, min(1.0, fi * fo))
            uvs = [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]
            envs = [v_env(t0), v_env(t0), v_env(t1), v_env(t1)]
            for loop, uv, ev in zip(f.loops, uvs, envs):
                loop[uv_layer].uv = uv
                loop[col_layer] = (ev, 0.0, 0.0, 1.0)

    # 2) 8 steeply sweeping organic rising energy/mist wisps (helical twist tilted into slope -> ZERO cylinder rings!)
    steps = 72
    for i in range(8):
        az0 = i * (2.0 * math.pi / 8.0) + (0.18 if i % 2 else -0.12)
        phase = i / 8.0
        r_start = 185.0 + 70.0 * ((i % 3) / 2.0)
        pts = []
        for s in range(steps + 1):
            t = s / float(steps)
            z = z_bot + (z_top + 28.0 - z_bot) * (t ** 0.88)
            r = 52.0 + (r_start - 52.0) * ((1.0 - t) ** 1.45)
            # Gentle steep spiral (0.55 turns total) so wisps sweep diagonally UPWARD instead of flat horizontal rings!
            ang = az0 + t * 2.0 * math.pi * 0.55
            wob = 10.0 * math.sin(t * 9.0 + i * 2.1) * (1.0 - t * 0.5)
            pts.append(Vector(((r + wob) * math.cos(ang), (r + wob) * math.sin(ang), z)))

        ring_verts = []
        for s in range(steps + 1):
            t = s / float(steps)
            p = pts[s]
            tangent = (pts[min(steps, s + 1)] - pts[max(0, s - 1)]).normalized()
            radial = Vector((p.x, p.y, 0.0)).normalized()
            side_a = tangent.cross(radial).normalized()
            # Twist ribbon smoothly around its rising centerline so it reads as wispy curling smoke from all angles!
            tw = t * math.pi * 1.6 + i * 0.8
            w_dir = (side_a * math.cos(tw) + radial * math.sin(tw)).normalized()
            taper = (t / 0.22) ** 0.8 if t < 0.22 else (1.0 - max(0.0, (t - 0.82) / 0.18))
            half_w = max(0.5, (14.0 + 18.0 * (1.0 - t)) * taper)
            ring_verts.append((bm.verts.new(p - w_dir * half_w), bm.verts.new(p + w_dir * half_w), t))

        for s in range(steps):
            a0, a1, ta = ring_verts[s]
            b0, b1, tb = ring_verts[s + 1]
            try:
                f = bm.faces.new((a0, a1, b1, b0))
            except ValueError:
                continue
            f.smooth = True
            def r_env(tv):
                fi = min(1.0, max(0.0, tv / 0.28))
                fi = fi * fi * (3.0 - 2.0 * fi)
                fo = 1.0 - min(1.0, max(0.0, (tv - 0.78) / 0.22))
                return max(0.0, min(1.0, fi * fo))
            uvs = [(0.0, ta), (1.0, ta), (1.0, tb), (0.0, tb)]
            envs = [r_env(ta), r_env(ta), r_env(tb), r_env(tb)]
            for loop, uv, ev in zip(f.loops, uvs, envs):
                loop[uv_layer].uv = uv
                loop[col_layer] = (ev, phase, 1.0, 1.0)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def build_converging_sparks(count: int = 220):
    """Builds 220 varied-scale photographic velocity-elongated sparks & drifting violet cinders
    (1.8..5.0 cm) orbiting & spiraling inward via GPU WPO (rest center encoded in UV1/UV2)."""
    name = "SM_HM_Orb_ConvergingSparks"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(ensure_material("M_HM_Orb_ConvergingSparks"))

    bm = bmesh.new()
    uv0_layer = bm.loops.layers.uv.new("UVMap")
    uv1_layer = bm.loops.layers.uv.new("MoteCenterXY")
    uv2_layer = bm.loops.layers.uv.new("MoteCenterZSeed")
    col_layer = bm.loops.layers.color.new("Col")

    rng = random.Random(20261240)
    for i in range(count):
        golden = (i + 0.5) / float(count)
        z_unit = max(-0.88, min(0.84, 1.0 - 2.0 * golden + rng.uniform(-0.10, 0.10)))
        xy_rad = math.sqrt(max(0.04, 1.0 - z_unit * z_unit))
        az = i * 2.399963229728653 + rng.uniform(-0.25, 0.25)
        r0 = rng.uniform(120.0, 440.0)
        p0 = Vector((r0 * xy_rad * math.cos(az), r0 * xy_rad * math.sin(az), r0 * z_unit))

        enc_x = max(0.0, min(1.0, p0.x / MOTE_ENCODE_MAX_CM * 0.5 + 0.5))
        enc_y = max(0.0, min(1.0, p0.y / MOTE_ENCODE_MAX_CM * 0.5 + 0.5))
        enc_z = max(0.0, min(1.0, p0.z / MOTE_ENCODE_MAX_CM * 0.5 + 0.5))
        seed = rng.random()

        phase = (i / float(count) + rng.uniform(0.0, 0.08)) % 1.0
        speed_norm = rng.uniform(0.20, 1.0)
        dir_norm = rng.uniform(0.0, 1.0)

        # Crisp micro-sparks (1.8..4.6 cm) elongated tangentially along spiral motion!
        tang_dir = Vector((-math.sin(az), math.cos(az), -z_unit * 0.28)).normalized()
        rad_dir = p0.normalized()
        up_dir = tang_dir.cross(rad_dir)
        if up_dir.length < 1e-4:
            up_dir = Vector((0, 0, 1))
        up_dir.normalize()

        len_half = rng.uniform(3.0, 8.2)
        wid_half = rng.uniform(1.5, 3.4)

        # Two crossed elongated spark fins along motion tangent (photographic streak from all 360°!)
        for (ax_u, ax_v) in [(rad_dir * wid_half, tang_dir * len_half), (up_dir * wid_half, tang_dir * len_half)]:
            v0 = bm.verts.new(p0 - ax_u - ax_v)
            v1 = bm.verts.new(p0 + ax_u - ax_v)
            v2 = bm.verts.new(p0 + ax_u + ax_v)
            v3 = bm.verts.new(p0 - ax_u + ax_v)
            f = bm.faces.new((v0, v1, v2, v3))
            f.smooth = False
            for loop, quv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
                loop[uv0_layer].uv = quv
                loop[uv1_layer].uv = (enc_x, enc_y)
                loop[uv2_layer].uv = (enc_z, seed)
                loop[col_layer] = (phase, speed_norm, dir_norm, 1.0)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def main():
    reset_scene()

    objs = [
        ("SM_HM_Orb_SingularityCore", build_singularity_core()),
        ("SM_HM_Orb_CoronaFlares", build_corona_flares()),
        ("SM_HM_Orb_GravitationalLens", build_gravitational_lens()),
        ("SM_HM_Orb_DarkEtherSwirl", build_dark_ether_swirl()),
        ("SM_HM_Orb_EnergyFilaments", build_energy_filaments()),
        ("SM_HM_Orb_GroundSiphon", build_ground_siphon()),
        ("SM_HM_Orb_ConvergingSparks", build_converging_sparks(220)),
    ]

    receipt = {"version": "V3_PhotorealisticSingularity", "meshes": {}}
    for name, obj in objs:
        fbx_path = OUT_DIR / f"{name}.fbx"
        export_fbx(obj, fbx_path)
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        dims = [round(v, 2) for v in obj.dimensions]
        receipt["meshes"][name] = {
            "fbx": str(fbx_path),
            "verts": len(obj.data.vertices),
            "tris": tris,
            "dims_cm": dims,
            "uv_layers": [u.name for u in obj.data.uv_layers],
        }
        print(f"[EXPORT-V3] {name}: verts={len(obj.data.vertices)} tris={tris} dims={dims} uvs={len(obj.data.uv_layers)}")

    (OUT_DIR / "blender_export_receipt_v3.json").write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
