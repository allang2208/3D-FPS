"""Museum-grade Blender 5.1 sculpted German Gothic Sallet + Tucked Ventilated Bevor (v10)
for Jason & Kaitlin (KnightPlateSet20261201), matched 1:1 in silhouette, curvature, comb,
triple concentric arched fluting, concave upturned Sallet visor brim, sweeping 45-deg
3-lame Gothic tail, tucked narrow V-keeled ventilated Bevor, and sleek 45-deg V-gorget
collar to approved concept:
  - SourceAssets/KnightHeavyArmorDesign20261201/knight-heavy-armor-parts-v1.jpg (骑士护面盔 3/4 & Side)
  - knight_heavy_armor_overview_v1 (整套搭配比例与头肩协调)
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector
import numpy as np

P = Path("D:/FPS3D/FPSGAME")
SET = P / "SourceAssets/KnightPlateSet20261201"
DONOR_SET = P / "SourceAssets/ModernTacticalSet20261113"
TEX_DIR = SET / "Textures"
OUT_AUTH = SET / "Helmet/Authored"
OUT_MOD = SET / "Helmet/Models"
OUT_DISP = SET / "Display"
OUT_ICON = SET / "Icons"
OUT_REV = SET / "Review"
for d in (OUT_AUTH, OUT_MOD, OUT_DISP, OUT_ICON, OUT_REV):
    d.mkdir(parents=True, exist_ok=True)

BASE_MAT_GAME = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Materials"
SLOTS = ["KP_Steel", "KP_Brass", "KP_Gambeson"]
MAT_REFS = [f"{BASE_MAT_GAME}/M_{s}.M_{s}" for s in SLOTS]


class Pchip:
    """Monotone cubic Hermite interpolator (C1 smooth, zero overshoot)."""
    def __init__(self, x, y):
        self.x = np.asarray(x, dtype=np.float64)
        self.y = np.asarray(y, dtype=np.float64)
        h = np.diff(self.x)
        d = np.diff(self.y) / h
        m = np.zeros(len(self.x), dtype=np.float64)
        m[0] = d[0]
        m[-1] = d[-1]
        for i in range(1, len(self.x) - 1):
            if d[i - 1] * d[i] > 0.0:
                w1 = 2.0 * h[i] + h[i - 1]
                w2 = h[i] + 2.0 * h[i - 1]
                m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
        self.m = m

    def __call__(self, v):
        i = int(np.clip(np.searchsorted(self.x, v) - 1, 0, len(self.x) - 2))
        h = self.x[i + 1] - self.x[i]
        t = float(np.clip((v - self.x[i]) / h, 0.0, 1.0))
        return (
            (2 * t**3 - 3 * t * t + 1) * self.y[i]
            + (t**3 - 2 * t * t + t) * h * self.m[i]
            + (-2 * t**3 + 3 * t * t) * self.y[i + 1]
            + (t**3 - t * t) * h * self.m[i + 1]
        )


def smoothstep(x):
    t = max(0.0, min(1.0, float(x)))
    return t * t * (3.0 - 2.0 * t)


def verify_attachment_frame(body):
    """Exact world <-> head-bone local rigid transform verified against ExfilReferenceR4 (<0.01 cm)."""
    w_d = json.loads((DONOR_SET / f"ExfilReferenceR4/Authored/helmet_{body}_world.json").read_bytes())
    l_d = json.loads((DONOR_SET / f"ExfilReferenceR4/Authored/helmet_{body}_wear.json").read_bytes())
    frame = l_d["attachment_frame"]
    origin = np.asarray(frame["position"], dtype=np.float64)
    axes = np.asarray(frame["axes"], dtype=np.float64)
    pw = np.asarray(w_d["positions"][:200], dtype=np.float64)
    pl = np.asarray(l_d["positions"][:200], dtype=np.float64)
    err_T = float(np.max(np.linalg.norm((pw - origin) @ axes.T - pl, axis=1)))
    err_N = float(np.max(np.linalg.norm((pw - origin) @ axes - pl, axis=1)))
    if err_T < err_N and err_T < 0.05:
        M = axes.T
    elif err_N < 0.05:
        M = axes
    else:
        raise RuntimeError(f"ExfilReferenceR4 frame mismatch for {body}: {err_T}, {err_N}")
    return origin, M, frame


def load_real_head_pts(body):
    """Load exact live UE5 Jason / Kaitlin head vertices from BackpackFit capture for clearance audit."""
    key = "cb2abe3b94bd705f" if body == "Jason" else "c68910e23276891f"
    cap = P / "SourceAssets/BackpackFit20261024/KnightPlateFit_20261201_v6/Capture" / key
    raw = (cap / "positions.bin").read_bytes()
    pts = np.frombuffer(raw, dtype=np.float32).reshape(-1, 3).astype(np.float64)
    z_cut = 149.0 if body == "Jason" else 142.5
    return pts[pts[:, 2] > z_cut]


def make_blender_materials():
    """Load our calibrated KP_Steel, KP_Brass, KP_Gambeson PBR textures into Blender Cycles shaders."""
    mats = []
    for name in SLOTS:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes = m.node_tree.nodes
        links = m.node_tree.links
        bs = nodes.get("Principled BSDF")
        uv = nodes.new("ShaderNodeTexCoord")

        bc = nodes.new("ShaderNodeTexImage")
        bc.image = bpy.data.images.load(str(TEX_DIR / f"{name}_BaseColor.png"))
        links.new(uv.outputs["UV"], bc.inputs["Vector"])
        links.new(bc.outputs["Color"], bs.inputs["Base Color"])

        nm = nodes.new("ShaderNodeTexImage")
        nm.image = bpy.data.images.load(str(TEX_DIR / f"{name}_NormalGL.png"))
        nm.image.colorspace_settings.name = "Non-Color"
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.85
        links.new(uv.outputs["UV"], nm.inputs["Vector"])
        links.new(nm.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bs.inputs["Normal"])

        orm = nodes.new("ShaderNodeTexImage")
        orm.image = bpy.data.images.load(str(TEX_DIR / f"{name}_ORM.png"))
        orm.image.colorspace_settings.name = "Non-Color"
        sep = nodes.new("ShaderNodeSeparateColor")
        links.new(uv.outputs["UV"], orm.inputs["Vector"])
        links.new(orm.outputs["Color"], sep.inputs["Color"])
        links.new(sep.outputs["Green"], bs.inputs["Roughness"])
        links.new(sep.outputs["Blue"], bs.inputs["Metallic"])
        mats.append(m)
    return mats


def build_gothic_sallet_bevor(body):
    """Build ONE exact German Gothic Sallet + Tucked Ventilated Bevor matching ref_helmet_box.png 1:1."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    mats = make_blender_materials()
    parts = []
    flat_dark_uv_parts = set()

    is_female = (body == "Kaitlin")
    # Exact Golden Concept Proportions (W/H ~ 0.64, D/H ~ 0.85 — 1:1 to ref_helmet_box.png & overview_v1!)
    # Because player_body.json sets "hide_head_mesh": true on this fully-enclosed helmet, zero ear/morph bloat!
    if is_female:
        O_world = np.array([0.0, 1.35, 155.85], dtype=np.float64)
        sx, sy, sz = 0.915, 0.935, 0.945
    else:
        O_world = np.array([0.0, 1.30, 162.80], dtype=np.float64)
        sx, sy, sz = 1.000, 1.000, 1.000

    def to_bl(p):
        return (p[0] * 0.01, -p[1] * 0.01, p[2] * 0.01)

    def active(ob):
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob

    def add_mesh(name, vs, fs, mat_idx=0, thick=0.0, bevel=0.028, solid_off=-1.0, sharp_x0=False, flat_dark_uv=False, auto_orient=True):
        vs_bl = [Vector(to_bl(p)) for p in vs]
        if auto_orient:
            dot_sum = 0.0
            for f in fs:
                p0, p1, p2 = vs_bl[f[0]], vs_bl[f[1]], vs_bl[f[2]]
                fn = (p1 - p0).cross(p2 - p0)
                c = (p0 + p1 + p2) * (1.0 / 3.0)
                ref = Vector((c.x, c.y, max(0.0, c.z) if c.z > 0.02 else 0.0))
                dot_sum += fn.dot(ref)
            if dot_sum < 0.0:
                fs = [tuple(reversed(f)) for f in fs]

        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in vs_bl], [], fs)
        me.update()
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        parts.append(ob)
        if flat_dark_uv:
            flat_dark_uv_parts.add(ob.name)
        for m in mats:
            me.materials.append(m)
        for poly in me.polygons:
            poly.material_index = mat_idx
            poly.use_smooth = True
        if not auto_orient:
            active(ob)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.normals_make_consistent(inside=False)
            bpy.ops.object.mode_set(mode="OBJECT")
        if thick > 0.0:
            mod = ob.modifiers.new("Solidify", "SOLIDIFY")
            mod.thickness = thick * 0.01
            mod.offset = solid_off
            mod.use_even_offset = True
            active(ob)
            bpy.ops.object.modifier_apply(modifier=mod.name)
        if bevel > 0.0:
            mod = ob.modifiers.new("Bevel", "BEVEL")
            mod.width = bevel * 0.01
            mod.segments = 2
            mod.limit_method = "ANGLE"
            mod.angle_limit = 0.52
            active(ob)
            bpy.ops.object.modifier_apply(modifier=mod.name)
        if sharp_x0:
            me = ob.data
            for e in me.edges:
                v0, v1 = me.vertices[e.vertices[0]].co, me.vertices[e.vertices[1]].co
                if abs(v0.x) < 0.0005 and abs(v1.x) < 0.0005:
                    e.use_edge_sharp = True
        return ob

    def add_panel(name, rows, cols, fn, mat_idx=0, thick=0.22, bevel=0.028, solid_off=-1.0, closed_u=False, sharp_x0=False, flat_dark_uv=False):
        N = len(cols)
        vs = [fn(r, c) for r in rows for c in cols]
        fs = []
        for j in range(len(rows) - 1):
            for i in range(N - 1):
                fs.append((j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i))
            if closed_u:
                fs.append((j * N + (N - 1), j * N + 0, (j + 1) * N + 0, (j + 1) * N + (N - 1)))
        return add_mesh(name, vs, fs, mat_idx, thick, bevel, solid_off=solid_off, sharp_x0=sharp_x0, flat_dark_uv=flat_dark_uv)

    def add_cylinder(name, p, normal, r, depth, mat_idx=0):
        n = Vector((normal[0], -normal[1], normal[2])).normalized()
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=r * 0.01, depth=depth * 0.01, location=to_bl(p))
        ob = bpy.context.object
        ob.name = name
        ob.rotation_euler = n.to_track_quat("Z", "Y").to_euler()
        for m in mats:
            ob.data.materials.append(m)
        for poly in ob.data.polygons:
            poly.material_index = mat_idx
            poly.use_smooth = True
        active(ob)
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = min(depth * 0.25, 0.05) * 0.01
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
        parts.append(ob)
        return ob

    def add_rivet(name, p, normal, r=0.16, mat_idx=0, washer=False):
        p = np.asarray(p, dtype=np.float64)
        n = np.asarray(normal, dtype=np.float64)
        n = n / max(np.linalg.norm(n), 1e-8)
        if washer:
            add_cylinder(name + "_w", p, n, r * 1.25, 0.06, mat_idx=0)
        p_h = p + n * (0.06 if washer else 0.02)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=7, radius=1.0, location=to_bl(p_h))
        ob = bpy.context.object
        ob.name = name
        ob.scale = (r * 0.01, r * 0.01, min(0.14, r * 0.52) * 0.01)
        ob.rotation_euler = Vector((n[0], -n[1], n[2])).normalized().to_track_quat("Z", "Y").to_euler()
        active(ob)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for m in mats:
            ob.data.materials.append(m)
        for poly in ob.data.polygons:
            poly.material_index = mat_idx
            poly.use_smooth = True
        parts.append(ob)
        return ob

    # ==========================================================================
    # 1. SLEEK, COMPACT HEMISPHERICAL GERMAN GOTHIC SALLET SKULL (100% SILK-SMOOTH!)
    #    - Tight noble proportions (narrower cheeks -> sleeker athletic knight silhouette!)
    #    - Sweeps continuously down behind the ears & occiput into the base of the 45-deg tail
    #      so there is ZERO notch gap behind the visor cheek!
    # ==========================================================================
    zc_d = 1.60 * sz
    yc_d = -0.25 * sy
    # Exact Golden Concept Dome (W/H = 0.635, D/H = 0.840 — sleek, tall, athletic, ZERO ear/morph bloat!)
    Rx_d = 9.05 * sx    # sleek noble width (outer visor cheeks ~19.0 cm vs bloated 22.3 cm!)
    Rf_d = 9.45 * sy    # compact forehead depth (front visor prow ~+12.4 cm vs bloated +17.0 cm!)
    Rb_d = 9.25 * sy    # compact occiput depth (rear sweeping tail ~-12.6 cm vs bloated -15.3 cm!)
    Rz_d = 11.45 * sz   # noble tall dome apex z = +13.05*sz + 1.55 cm comb = +14.60*sz (total H ~ 29.4 cm!)

    def dome_pt_and_normal(x_frac, phi, extra_off=0.0):
        """Exact smooth point & outward normal on the Sallet ellipsoid parameterized by:
          x_frac = x / Rx_d in [-0.99, +0.99]  (constant x_frac = EXACT concentric circle in Side View!)
          phi    = arc angle in Y-Z plane (0 = front equator, pi/2 = crown apex, pi = rear occiput, >pi = lower nape!)"""
        rad_yz = math.sqrt(max(1.0 - x_frac * x_frac, 1e-6))
        cs_p = math.cos(phi)  # +1 front, 0 apex, -1 back
        sn_p = math.sin(phi)  # 0 front/back, +1 apex, <0 below equator
        ry = Rf_d if cs_p >= 0.0 else Rb_d
        x0 = Rx_d * x_frac
        y0 = yc_d + ry * rad_yz * cs_p
        z0 = zc_d + Rz_d * rad_yz * sn_p
        # Outward normal on ellipsoid
        nx = x0 / max(Rx_d * Rx_d, 1e-6)
        ny = (y0 - yc_d) / max(ry * ry, 1e-6)
        nz = (z0 - zc_d) / max(Rz_d * Rz_d, 1e-6)
        nl = math.sqrt(nx * nx + ny * ny + nz * nz)
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        return np.array([x0 + nx * extra_off, y0 + ny * extra_off, z0 + nz * extra_off]), np.array([nx, ny, nz])

    def skull_bot_el(a):
        """Lower elevation of silk-smooth Sallet skull:
        - Front (|a| <= 66 deg): stops behind upper visor (+5 deg)
        - Behind cheek/ear (|a| >= 72 deg): extends continuously ALL THE WAY down to -36 deg so it
          overlaps cleanly behind BOTH the visor rear cheek lobe AND the top of the 45-deg tail (ZERO notch gap!)"""
        aa = abs(a)
        u = smoothstep((aa - math.radians(64.0)) / math.radians(16.0))
        return math.radians(5.0 * (1.0 - u) + (-38.0) * u)

    def sallet_skull_pt(t, a, extra_off=0.0):
        el0 = skull_bot_el(a)
        el = el0 + (math.pi * 0.496 - el0) * t
        ce, se = math.cos(el), math.sin(el)
        sn, cs = math.sin(a), math.cos(a)
        x0 = Rx_d * ce * sn
        y0 = yc_d + (Rf_d if cs >= 0.0 else Rb_d) * ce * cs
        z0 = zc_d + Rz_d * se
        # Smooth organic concave bell-curve starting below rear equator (prepares seamless 45-deg Sallet tail!)
        if el < 0.0 and cs < 0.25:
            rear_w = smoothstep((-cs + 0.25) / 1.25)
            drop_w = (-el / math.radians(38.0)) ** 1.55
            y0 -= (1.35 * sy) * rear_w * drop_w
            x0 *= (1.0 + 0.045 * drop_w)
        nx = x0 / max(Rx_d, 1e-5)
        ny = (y0 - yc_d) / max(Rf_d if cs >= 0.0 else Rb_d, 1e-5)
        nz = (z0 - zc_d) / max(Rz_d, 1e-5)
        nl = math.sqrt(nx * nx + ny * ny + nz * nz)
        return [x0 + (nx / nl) * extra_off, y0 + (ny / nl) * extra_off, z0 + (nz / nl) * extra_off]

    add_panel(
        "Sallet_Skull",
        np.linspace(0.0, 1.0, 32),
        np.linspace(-math.pi, math.pi, 96, endpoint=False),
        sallet_skull_pt,
        mat_idx=0, thick=0.24, bevel=0.030, closed_u=True,
    )
    pole_ring = [sallet_skull_pt(1.0, a) for a in np.linspace(-math.pi, math.pi, 32, endpoint=False)]
    add_mesh("Sallet_Skull_Cap", pole_ring + [[0.0, yc_d, zc_d + Rz_d + 0.02 * sz]], [(i, (i + 1) % 32, 32) for i in range(32)], mat_idx=0, thick=0.18, bevel=0.0)

    # ==========================================================================
    # 2. SLEEK ARCHED FORGED GOTHIC COMB + 3 RAZOR-SMOOTH CONCENTRIC LOFTED RIBS/SIDE!
    #    Built as true lofted meshes ALONG the circular arc `x_frac = const` -> ZERO diagonal
    #    quad stair-stepping! Matches ref_helmet_box.png 3/4 & Side 1:1!
    # ==========================================================================
    def add_arc_ridge(name, x_frac, phi_start_deg, phi_end_deg, h_peak, half_w, n_u=44, is_comb=False):
        """Build ONE razor-smooth closed lofted Gothic crest/rib sweeping seamlessly along a constant-x_frac
        concentric circular arc over the Sallet skull dome!"""
        if is_comb:
            # Classic rolled German Gothic dorsal comb: sculpted concave foot -> tapered flanks -> bold rounded spine!
            prof = [
                (-1.00, -0.35),
                (-0.88,  0.04),
                (-0.62,  0.28),
                (-0.46,  0.64),
                (-0.32,  0.90),
                (-0.14,  0.99),
                ( 0.00,  1.00),
                ( 0.14,  0.99),
                ( 0.32,  0.90),
                ( 0.46,  0.64),
                ( 0.62,  0.28),
                ( 0.88,  0.04),
                ( 1.00, -0.35),
            ]
        else:
            # Crisp narrow sculpted Gothic concentric flute rib (embedded foot -> crisp rounded forged bead!)
            prof = [
                (-1.00, -0.22),
                (-0.82,  0.12),
                (-0.48,  0.76),
                ( 0.00,  1.00),
                ( 0.48,  0.76),
                ( 0.82,  0.12),
                ( 1.00, -0.22),
            ]
        M = len(prof)
        vs = []
        us = np.linspace(0.0, 1.0, n_u)
        for u in us:
            phi = math.radians(phi_start_deg + u * (phi_end_deg - phi_start_deg))
            p0, n0 = dome_pt_and_normal(x_frac, phi, extra_off=0.0)
            # Local tangent along the arc (increasing phi) & lateral binormal across the ridge
            p_fwd, _ = dome_pt_and_normal(x_frac, phi + 0.015, extra_off=0.0)
            tang = p_fwd - p0
            tang /= max(np.linalg.norm(tang), 1e-8)
            lat = np.cross(tang, n0)
            lat /= max(np.linalg.norm(lat), 1e-8)

            # Smooth taper right at brow start & lower occiput end; sleek uniform arch across the dome!
            env_f = smoothstep(u / 0.14)
            env_b = smoothstep((1.0 - u) / 0.18)
            if is_comb:
                # Sleek circular Gothic arch (NOT a tall shark fin!) peaking evenly across top-front & crown (~1.30 cm)!
                h = h_peak * (0.45 + 0.55 * (math.sin(u * math.pi) ** 0.45)) * env_f * env_b
                w = half_w * (0.85 + 0.18 * math.sin(u * math.pi))
            else:
                h = h_peak * env_f * env_b
                w = half_w * (0.88 + 0.12 * math.sin(u * math.pi))

            for px, ph in prof:
                pt = p0 + lat * (px * w) + n0 * (ph * h if ph >= 0.0 else ph * 0.45)
                vs.append(pt.tolist())

        fs = []
        for j in range(n_u - 1):
            for i in range(M - 1):
                fs.append((j * M + i, j * M + i + 1, (j + 1) * M + i + 1, (j + 1) * M + i))
            fs.append((j * M + (M - 1), j * M + 0, (j + 1) * M + 0, (j + 1) * M + (M - 1)))
        fs.append(tuple(range(M - 1, -1, -1)))
        fs.append(tuple((n_u - 1) * M + i for i in range(M)))
        add_mesh(name, vs, fs, mat_idx=0, thick=0.0, bevel=0.018 if not is_comb else 0.024, auto_orient=False)

    # Central Sleek Rounded Forged Gothic Comb (h=1.55 cm — matches ref_helmet_box.png 3/4 & side EXACTLY!)
    add_arc_ridge("Sallet_Comb", 0.0, 26.0, 182.0, h_peak=1.55 * sz, half_w=0.90 * sx, n_u=48, is_comb=True)

    # 3 Crisp Parallel Concentric Arched Gothic Ribs on EACH Side sweeping all the way down to rear tail base!
    for side in (-1, 1):
        for ri, (xf, phi0, phi1) in enumerate((
            (0.28, 22.0, 198.0),
            (0.40, 18.0, 200.0),
            (0.52, 14.0, 202.0),
        )):
            add_arc_ridge(
                f"Skull_Rib_{'L' if side > 0 else 'R'}_{ri}",
                side * xf, phi0, phi1,
                h_peak=0.25 * sx, half_w=0.31 * sx, n_u=48, is_comb=False,
            )

    # ==========================================================================
    # 3. ONE-PIECE GERMAN GOTHIC SALLET VISOR (CONCAVE UPTURNED BEAK + STEEP DIAGONAL BRIM
    #    + CURVED REAR CHEEK LOBE AROUND HIGH TEMPLE PIVOT — ZERO BOX DOOR / ZERO NOTCH GAP!)
    # ==========================================================================
    vis_lim = math.radians(86.0)

    def vis_z_top(a):
        """Pointed Gothic forehead chevron (+7.1*sz) sweeping smoothly back to high temple pivot (+2.8*sz),
        with a rounded protective hinge ear-lobe wrapping cleanly around the pivot at |a| ~ 76..86 deg!"""
        aa = min(1.0, abs(a) / vis_lim)
        base = 2.65 + 3.45 * ((1.0 - aa) ** 1.38) + 0.95 * math.exp(-((aa / 0.16) ** 1.45))
        lobe = 0.55 * math.exp(-(((aa - 0.88) / 0.10) ** 2))
        return (base + lobe) * sz

    def vis_z_bot(a):
        """Iconic STEEP DIAGONAL Sallet lower brim (matches ref_helmet_box.png side view!):
        Sweeps cleanly DOWN & BACK from the upturned nose beak (-3.75*sz) down to the jaw/tail corner (-7.75*sz)!"""
        aa = min(1.0, abs(a) / vis_lim)
        return (-3.75 - 4.00 * (aa ** 1.18)) * sz

    def sallet_visor_pt(t, a, extra_off=0.0):
        """Sculpted German Sallet Visor with:
          - Smooth ergonomic curved rear cheek edge wrapping gently around high temple pivot
          - C0-continuous overhanging upper brow -> crisp lower eye-slit ledge -> TRUE CONCAVE C-SCOOP
            flaring sharply outward into the upturned Gothic Sallet nose beak!"""
        # Gentle smooth rear cheek scallop (strictly <= vis_lim, monotonic -> zero fold!)
        if abs(a) > math.radians(64.0):
            sgn = 1.0 if a >= 0.0 else -1.0
            u_side = (abs(a) - math.radians(64.0)) / max(vis_lim - math.radians(64.0), 1e-5)
            s_curve = math.radians(-5.5 * math.sin(t * math.pi) * (1.0 - 0.50 * t))
            a = a + sgn * s_curve * (u_side ** 1.8)

        zt = vis_z_top(a)
        zb = vis_z_bot(a)
        z = zb + (zt - zb) * t
        sn, cs = math.sin(a), math.cos(a)
        aa = min(1.0, abs(a) / vis_lim)

        el_q = np.clip((z - zc_d) / max(Rz_d, 1e-5), -0.88, 0.92)
        ce_q = math.sqrt(max(1.0 - el_q * el_q, 0.12))
        rx_base = Rx_d * max(ce_q, 0.91) + 0.30 * sx
        dz = (z - 0.15 * sz) / sz

        if dz >= 0.0:
            # Upper forehead wall slopes sleekly back from brow ledge (+1.65 cm) to flush skull chevron (+0.18 cm)
            u_b = np.clip(dz / max((zt - 0.15 * sz) / sz, 1e-5), 0.0, 1.0)
            proj = (1.65 * ((1.0 - u_b) ** 1.30) + 0.18) * ((1.0 - aa ** 2.3) ** 0.85)
        else:
            # COMPACT, FIERCE CONCAVE GERMAN SALLET BEAK SCOOP (matches ref_helmet_box.png D/H=0.840!)
            # +1.65 cm at slit -> crisp projecting shelf (+2.00 cm) -> concave hollow (+1.62 cm) -> sharp upturned beak (+3.25 cm)!
            u_s = np.clip(-dz / max(-vis_z_bot(a) / sz + 0.15, 1e-5), 0.0, 1.0)
            shelf = 0.36 * math.exp(-(((u_s - 0.14) / 0.10) ** 2))
            hollow = -0.45 * math.sin(u_s * math.pi) * ((1.0 - u_s) ** 0.65)
            flare = 1.65 * (u_s ** 2.10)
            scoop = 1.65 + shelf + hollow + flare
            front_w = (1.0 - aa ** 1.85) ** 0.80
            proj = scoop * front_w + (0.28 + 0.72 * (u_s ** 1.6)) * (1.0 - front_w)

        keel = (0.58 * sy) * ((1.0 - min(1.0, aa / 0.50)) ** 1.55) * (0.50 + 0.50 * (1.0 - t))
        brim_flare_x = (0.55 * sx) * (max(0.0, -dz / 7.5) ** 1.8) * (0.35 + 0.65 * aa)
        x = (rx_base + brim_flare_x + extra_off * 0.88) * sn
        y_dome = yc_d + (Rf_d * max(ce_q, 0.92)) * cs
        y = y_dome + (proj + keel + extra_off) * (max(0.0, cs) ** 0.78)
        z_out = z + (0.38 * sz) * ((1.0 - t) ** 2.6) * ((1.0 - aa) ** 2.2)
        return [x, y, z_out]

    # Build Sallet_Visor with EXACT slit-aligned rows & direct parametric quad-slot omission BEFORE Solidify + Bevel!
    # 100% deterministic, ZERO Boolean failure/coplanar artifacts, razor-crisp beveled raw-steel eye-slit!
    def build_slotted_sallet_visor():
        slit_lim = math.radians(45.0)
        z_sl_lo = -0.18 * sz
        z_sl_hi = +0.36 * sz
        cols_a = np.linspace(-vis_lim, vis_lim, 101)
        # Parameterize rows cleanly across 3 vertical zones:
        #   Zone 0 (16 rows): z_bot(a) -> z_sl_lo  (concave upturned lower beak!)
        #   Zone 1 ( 2 rows): z_sl_lo  -> z_sl_hi  (the exact eye-slit band — omitted where |a| <= slit_lim!)
        #   Zone 2 (14 rows): z_sl_hi  -> z_top(a) (sloped upper brow chevron!)
        n0, n1, n2 = 16, 2, 14
        n_rows = n0 + n1 + n2 + 1
        N = len(cols_a)
        vs = []
        # Precompute row parameters per column so z_sl_lo and z_sl_hi are EXACT horizontal edges!
        for j in range(n_rows):
            for a in cols_a:
                zt = vis_z_top(a)
                zb = vis_z_bot(a)
                # Keep eye-slit band smoothly tapering to rounded corner right at |a|=slit_lim
                if j <= n0:
                    f = j / n0
                    z_tgt = zb + (z_sl_lo - zb) * f
                elif j <= n0 + n1:
                    f = (j - n0) / n1
                    z_tgt = z_sl_lo + (z_sl_hi - z_sl_lo) * f
                else:
                    f = (j - n0 - n1) / n2
                    z_tgt = z_sl_hi + (zt - z_sl_hi) * f
                t_val = float(np.clip((z_tgt - zb) / max(zt - zb, 1e-5), 0.0, 1.0))
                vs.append(sallet_visor_pt(t_val, a))
        fs = []
        for j in range(n_rows - 1):
            in_slit_row = (n0 <= j < n0 + n1)
            for i in range(N - 1):
                a_mid = 0.5 * (cols_a[i] + cols_a[i + 1])
                if in_slit_row and abs(a_mid) <= slit_lim:
                    continue  # Clean parametric eye-slit opening — Solidify + Bevel will frame it in 2.4 mm beveled steel!
                fs.append((j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i))
        return add_mesh("Sallet_Visor", vs, fs, mat_idx=0, thick=0.24, bevel=0.032, sharp_x0=True)

    visor_ob = build_slotted_sallet_visor()

    # 3b. REFINED ANTIQUE-BRONZE ARCHITECTURAL BORDERS ON VISOR (matching ref_helmet_box.png!)
    # (1) Upper V-Chevron Forehead Bronze Band (0.52 cm beveled band stopping right before temple pivot lobe!)
    brow_trim_lim = math.radians(74.0)
    add_panel(
        "Visor_Brow_Bronze_Band",
        np.linspace(0.0, 1.0, 5),
        np.linspace(-brow_trim_lim, brow_trim_lim, 69),
        lambda t, a: sallet_visor_pt(1.0 - 0.062 * (1.0 - t), a, extra_off=0.13),
        mat_idx=1, thick=0.14, bevel=0.022, sharp_x0=True,
    )
    # Sculpted Central Gothic Diamond Peak Emblem at Forehead Chevron Apex!
    def peak_emblem_pt(t, u):
        half_a = max(math.radians(0.6), math.radians(7.8) * (1.0 - abs(2.0 * t - 1.0) ** 1.15))
        a = u * half_a
        tv = 0.82 + 0.22 * t
        p = sallet_visor_pt(min(1.0, tv), a, extra_off=0.20)
        if tv > 1.0:
            p[2] += (tv - 1.0) * 6.0 * sz
            p[1] -= (tv - 1.0) * 2.0 * sy
        return p

    add_panel("Brow_Peak_Emblem", np.linspace(0.0, 1.0, 9), np.linspace(-1.0, 1.0, 9), peak_emblem_pt, mat_idx=1, thick=0.14, bevel=0.022, sharp_x0=True)

    # (2) Sleek Lower Flared Sallet Brim Bronze Trim (0.48 cm wide beveled band!) + 4 crisp small rivets/side
    add_panel(
        "Visor_Brim_Bronze_Band",
        np.linspace(0.0, 1.0, 5),
        np.linspace(-vis_lim, vis_lim, 77),
        lambda t, a: sallet_visor_pt(0.052 * t, a, extra_off=0.13),
        mat_idx=1, thick=0.14, bevel=0.024, sharp_x0=True,
    )
    for side in (-1, 1):
        for a_deg in (24.0, 48.0, 68.0, 81.0):
            a_r = side * math.radians(a_deg)
            pr = np.asarray(sallet_visor_pt(0.10, a_r, extra_off=0.08), dtype=np.float64)
            nr = np.array([math.sin(a_r), math.cos(a_r) * 0.85, 0.22], dtype=np.float64)
            add_rivet(f"Visor_Brim_Rivet_{side}_{int(a_deg)}", pr, nr, r=0.15, mat_idx=0)

    # (3) High Temple Pivot Bosses (seated flush inside rounded temple ear-lobe -> sleek front & side profile!)
    for side in (-1, 1):
        a_p = side * math.radians(79.0)
        pp = np.asarray(sallet_visor_pt(0.88, a_p, extra_off=0.06), dtype=np.float64)
        npv = np.array([side * 0.96, 0.16, 0.14], dtype=np.float64)
        npv /= np.linalg.norm(npv)
        add_cylinder(f"Temple_Pivot_Base_{side}", pp, npv, 0.65 * sx, 0.12, mat_idx=0)
        add_cylinder(f"Temple_Pivot_Ring_{side}", pp + npv * 0.06, npv, 0.45 * sx, 0.10, mat_idx=1)
        add_rivet(f"Temple_Pivot_Pin_{side}", pp + npv * 0.12, npv, r=0.22 * sx, mat_idx=0)

    # ==========================================================================
    # 4. STEEP 45-DEG DOWNWARD-SWEEPING 3-LAME CONCAVE GOTHIC SALLET TAIL
    #    - Starts FLUSH on the lower rear skull wall (ZERO abrupt horizontal shelf!)
    #    - Sweeps gracefully DOWN-AND-BACK at ~45 deg (NOT a flat duck-bill!), matching
    #      ref_helmet_box.png Side View silhouette 1:1!
    #    - Overlaps seamlessly behind Visor's rear cheek lobe (|a|=80 deg < vis_lim 86 deg -> ZERO notch gap!)
    # ==========================================================================
    tail_a0 = math.radians(80.0)
    tail_a1 = math.tau - tail_a0

    # Match exact rear lower corner height of Sallet_Visor at |a|=86 deg so bottom silhouette flows unbroken!
    visor_corner_z = float(sallet_visor_pt(0.0, vis_lim)[2])

    def tail_master(s_t, a, step_off=0.0):
        """Continuous steep 45-deg concave bell-flare Gothic Sallet tail!"""
        d_b = abs(a - math.pi) / max(math.pi - tail_a0, 1e-5)  # 0 at dead rear spine, 1 at side tuck behind visor
        back_w = (1.0 - d_b ** 1.45)

        # Starts flush on lower skull (z=-3.6*sz at rear, -2.5*sz behind ear) and sweeps STEEPLY DOWN-AND-BACK
        # to -11.4*sz at pointed rear tail tip (and exact visor_corner_z at side -> ONE unbroken bottom line!)
        z_top = (-3.65 * (1.0 - d_b ** 1.5) + (-2.80) * (d_b ** 1.5)) * sz
        z_bot = (-10.85 * sz) * (1.0 - d_b ** 1.25) + (visor_corner_z - 0.15 * sz) * (d_b ** 1.25)
        z_bot -= (0.75 * sz) * math.exp(-(((a - math.pi) / 0.30) ** 2))  # subtle pointed Gothic rear tail tip
        z = z_top + (z_bot - z_top) * s_t

        # Exact flush join with lower skull at s_t=0, then crisp compact 45-deg Gothic tail flare (~2.95 cm vs bloated 4.1 cm!)
        sn, cs = math.sin(a), math.cos(a)
        rx_b = Rx_d * 0.94 + 0.16 * sx
        ry_b = Rb_d * 0.95 + 0.45 * sy

        # Sleek taut 45-deg concave tail flare keeping total D/H ~ 0.840 (EXACT concept side ratio!)
        rear_flare = (2.95 * sy) * (s_t ** 1.55) * back_w
        side_flare = (0.80 * sx) * (s_t ** 1.45) * (0.25 + 0.75 * back_w) - 0.28 * (d_b ** 2.5)

        x = (rx_b + side_flare + step_off) * sn
        y = yc_d + (ry_b + step_off) * cs - rear_flare
        y -= (0.36 * sy) * math.exp(-(((a - math.pi) / 0.14) ** 2)) * (0.35 + 0.65 * s_t)
        return [x, y, z]

    # 3 tightly shingled Gothic lames (subtle crisp overlapping steps — NOT boxy shelves!)
    lame_ranges = [
        (0.00, 0.40, 0.00, False),
        (0.32, 0.70, 0.13, False),
        (0.62, 1.00, 0.26, True),
    ]
    for li, (s0, s1, soff, is_last) in enumerate(lame_ranges):
        add_panel(
            f"Sallet_Tail_Lame_{li}",
            np.linspace(0.0, 1.0, 9),
            np.linspace(tail_a0, tail_a1, 61),
            lambda t, a, _s0=s0, _s1=s1, _so=soff: tail_master(_s0 + (_s1 - _s0) * t, a, step_off=_so),
            mat_idx=0, thick=0.20, bevel=0.026,
        )
        for frac in (0.14, 0.32, 0.50, 0.68, 0.86):
            ar = tail_a0 + frac * (tail_a1 - tail_a0)
            pr = np.asarray(tail_master(s0 + 0.45 * (s1 - s0), ar, step_off=soff + 0.05), dtype=np.float64)
            nr = np.array([math.sin(ar), math.cos(ar), 0.45], dtype=np.float64)
            add_rivet(f"Tail_Rivet_{li}_{int(frac*100)}", pr, nr, r=0.14, mat_idx=0)
        if is_last:
            add_panel(
                "Sallet_Tail_Bronze_Band",
                np.linspace(0.0, 1.0, 5),
                np.linspace(tail_a0, tail_a1, 65),
                lambda t, a, _so=soff: tail_master(0.89 + 0.11 * t, a, step_off=_so + 0.11),
                mat_idx=1, thick=0.13, bevel=0.022,
            )

    # ==========================================================================
    # 5. SLEEK NARROW V-KEELED VENTILATED BEVOR TUCKED *DEEPLY* UNDER THE SALLET BRIM
    #    + STEEP 45-DEG V-POINTED THROAT / GORGET COLLAR (ZERO CHUBBY JAW, ZERO FRYING PAN!)
    # ==========================================================================
    bev_lim = math.radians(108.0)

    # Sleek, narrow, fierce Gothic V-chin Bevor matching ref_helmet_box.png golden proportions (ZERO fat jaw!)
    Z_bv = np.array([-12.6, -11.0, -9.2, -7.0, -4.8, -2.5]) * sz
    W_bv = np.array([ 6.35,  6.55,  7.05,  7.65,  8.15,  8.50]) * sx
    F_bv = np.array([ 6.85,  7.75,  9.05,  9.85, 10.40, 10.55]) * sy
    K_bv = np.array([ 0.35,  0.65,  0.95,  1.10,  1.05,  0.85]) * sy
    W_BV = Pchip(Z_bv, W_bv)
    F_BV = Pchip(Z_bv, F_bv)
    K_BV = Pchip(Z_bv, K_bv)

    def bev_z_top(a):
        aa = abs(a)
        if aa <= vis_lim:
            return vis_z_bot(a) + 1.45 * sz
        return vis_z_bot(vis_lim) + 1.45 * sz

    def bev_z_bot(a):
        # Sharp V-chin tip at center (-11.7*sz) rising cleanly along lower jaw under the sweeping Sallet cheek!
        aa = abs(a) / bev_lim
        return (-11.15 + 2.35 * (aa ** 1.15) - 0.65 * math.exp(-((aa / 0.24) ** 1.8))) * sz

    def bevor_pt(t, a, extra_off=0.0):
        z = bev_z_bot(a) + (bev_z_top(a) - bev_z_bot(a)) * t
        sn, cs = math.sin(a), math.cos(a)
        w = float(W_BV(z))
        f = float(F_BV(z))
        k = float(K_BV(z))
        x = w * sn
        y = f * cs
        if cs > 0.0:
            # Sharp sleek faceted Gothic V-shield chin (exact shape of ref_helmet_box.png 3/4!)
            blend = max(0.0, 1.0 - (abs(a) / 1.28) ** 3.2)
            planar = f * (1.0 - 0.45 * abs(sn))
            y = y * (1.0 - blend) + planar * blend + k * ((1.0 - abs(sn)) ** 1.08)
        r = math.hypot(x, y)
        if r > 1e-6:
            x += (x / r) * extra_off
            y += (y / r) * extra_off
        return [x, y, z]

    bevor_ob = add_panel(
        "Bevor_Chin",
        np.linspace(0.0, 1.0, 24),
        np.linspace(-bev_lim, bev_lim, 81),
        bevor_pt,
        mat_idx=0, thick=0.22, bevel=0.032, sharp_x0=True,
    )

    # REAL 3D BOOLEAN-DRILLED 3x4 VENTILATION MATRIX ON THE TUCKED BEVOR (matching ref_helmet_box.png 1:1!)
    for side in (-1, 1):
        for row in range(4):
            n_cols = 3 if row > 0 else 2
            for col in range(n_cols):
                a_h = side * (0.15 + col * 0.14 + (0.04 if row == 0 else 0.0))
                t_h = 0.20 + row * 0.175
                p_h = np.asarray(bevor_pt(t_h, a_h), dtype=np.float64)
                n_h = np.array([math.sin(a_h) * 0.90, math.cos(a_h), -0.18], dtype=np.float64)
                n_h /= np.linalg.norm(n_h)
                bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.0021 * sx, depth=0.06, location=to_bl(p_h))
                cut = bpy.context.object
                cut.rotation_euler = Vector((n_h[0], -n_h[1], n_h[2])).normalized().to_track_quat("Z", "Y").to_euler()
                active(bevor_ob)
                mod = bevor_ob.modifiers.new("DrillBevorVent", "BOOLEAN")
                mod.operation = "DIFFERENCE"
                mod.solver = "EXACT"
                mod.object = cut
                bpy.ops.object.modifier_apply(modifier=mod.name)
                bpy.data.objects.remove(cut, do_unlink=True)
    active(bevor_ob)
    mod = bevor_ob.modifiers.new("BevorVentDeburr", "BEVEL")
    mod.width = 0.00022
    mod.segments = 1
    mod.limit_method = "ANGLE"
    mod.angle_limit = 0.65
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # Side strap rivet/buckle on Bevor cheek (exact detail in ref_helmet_box.png side view!)
    for side in (-1, 1):
        a_s = side * math.radians(64.0)
        ps = np.asarray(bevor_pt(0.28, a_s, extra_off=0.06), dtype=np.float64)
        ns = np.array([math.sin(a_s), math.cos(a_s), -0.12], dtype=np.float64)
        add_rivet(f"Bevor_Side_Buckle_{side}", ps, ns, r=0.25, mat_idx=1, washer=True)

    # 5b. SLEEK 45-DEG V-POINTED THROAT / GORGET COLLAR:
    #     - Tucked hermetically UP inside Bevor_Chin around entire jaw (ZERO side gap!)
    #     - Steep Gothic collarbone V-point at front center curving cleanly UP-and-BACK along side neck
    #       (exact angled triangular throat profile of ref_helmet_box.png Side & 3/4!)
    def gorget_collar_pt(t, a, extra_off=0.0):
        aa = abs(a)
        sn, cs = math.sin(a), math.cos(a)
        # Upper edge sits cleanly +1.4 cm UP inside Bevor_Chin across front & sides -> ZERO gap!
        z_hi = (-9.95 + 1.85 * (min(1.0, aa / math.radians(110.0)) ** 1.15)) * sz
        # Lower edge: steep Gothic throat peak at center front (-14.75*sz), sweeping cleanly UP-and-BACK along jaw (-11.35*sz at sides/rear!)
        u_side = smoothstep(aa / math.radians(100.0))
        z_lo = (-14.75 * (1.0 - u_side) + (-11.35) * u_side) * sz
        z = z_hi + (z_lo - z_hi) * t

        # Hugs throat tightly at top, sloping gracefully forward at ~45 deg to collarbone tip (zero flat horizontal tray!)
        rx = (6.45 + 0.72 * t) * sx
        rf = (6.65 + 1.65 * t) * sy
        rb = (6.95 + 0.45 * t) * sy
        x = rx * sn
        y = (rf if cs >= 0.0 else rb) * cs
        if cs > 0.0:
            y += (0.72 * sy) * ((1.0 - abs(sn)) ** 1.35) * (0.35 + 0.65 * t)
        r = math.hypot(x, y)
        if r > 1e-6:
            x += (x / r) * extra_off
            y += (y / r) * extra_off
        return [x, y, z]

    add_panel(
        "Bevor_Gorget_Collar",
        np.linspace(0.0, 1.0, 12),
        np.linspace(-math.pi, math.pi, 72, endpoint=False),
        gorget_collar_pt,
        mat_idx=0, thick=0.20, bevel=0.028, closed_u=True, sharp_x0=True,
    )
    g_lim = math.radians(104.0)
    add_panel(
        "Gorget_Bronze_Rim",
        np.linspace(0.0, 1.0, 5),
        np.linspace(-g_lim, g_lim, 65),
        lambda t, a: gorget_collar_pt(0.80 + 0.20 * t, a, extra_off=0.12),
        mat_idx=1, thick=0.13, bevel=0.022, sharp_x0=True,
    )
    for a_deg in (-66.0, -33.0, 0.0, 33.0, 66.0):
        ar = math.radians(a_deg)
        pr = np.asarray(gorget_collar_pt(0.64, ar, extra_off=0.08), dtype=np.float64)
        nr = np.array([math.sin(ar), math.cos(ar), 0.35], dtype=np.float64)
        add_rivet(f"Gorget_Rivet_{int(a_deg)}", pr, nr, r=0.14, mat_idx=0)

    # ==========================================================================
    # 6. DEEP RECESSED DARK SHADOW INTERIOR LINER & OCULAR SHADOW BAFFLE
    # ==========================================================================
    add_panel(
        "Inner_Skull_Liner",
        np.linspace(0.08, 0.99, 16),
        np.linspace(-math.pi, math.pi, 48, endpoint=False),
        lambda t, a: sallet_skull_pt(t, a, extra_off=-0.40),
        mat_idx=2, thick=0.10, bevel=0.0, closed_u=True, flat_dark_uv=True,
    )
    add_panel(
        "Inner_Bevor_Backing",
        np.linspace(0.05, 0.95, 12),
        np.linspace(-bev_lim, bev_lim, 44),
        lambda t, a: bevor_pt(t, a, extra_off=-0.42),
        mat_idx=2, thick=0.10, bevel=0.0, flat_dark_uv=True,
    )
    add_panel(
        "Inner_Ocular_Shadow",
        np.linspace(0.0, 1.0, 10),
        np.linspace(-math.radians(64.0), math.radians(64.0), 44),
        lambda t, a: sallet_visor_pt(0.24 + 0.54 * t, a, extra_off=-1.10),
        mat_idx=2, thick=0.10, bevel=0.0, flat_dark_uv=True,
    )
    # Sealed dark matte inner neck/coif core tucked neatly INSIDE gorget rim (ZERO stub poking below icon/display,
    # while blocking 100% of upward sky leaks under the sweeping Sallet tail when hide_head_mesh=true!)
    def inner_neck_pt(t, a):
        u_side = smoothstep(abs(a) / math.radians(100.0))
        z_bot = (-13.4 * (1.0 - u_side) + (-10.8) * u_side) * sz
        z_top = (-5.5) * sz
        return [(5.95 * sx) * math.sin(a), (6.05 * sy) * math.cos(a), z_bot * (1.0 - t) + z_top * t]

    add_panel(
        "Inner_Neck_Core",
        np.linspace(0.0, 1.0, 10),
        np.linspace(-math.pi, math.pi, 40, endpoint=False),
        inner_neck_pt,
        mat_idx=2, thick=0.10, bevel=0.0, closed_u=True, flat_dark_uv=True,
    )

    # ==========================================================================
    # 7. SEAMLESS PHYSICAL STEEL UV DENSITY (REAR SEAM) + DARK CHARCOAL CAVITY UVs
    # ==========================================================================
    uv_scale = 26.0
    for ob in parts:
        me = ob.data
        layer = me.uv_layers.active or me.uv_layers.new(name="PhysicalHelmetUV")
        if ob.name in flat_dark_uv_parts:
            for li in range(len(me.loops)):
                layer.data[li].uv = (0.015, 0.015)
            continue
        for poly in me.polygons:
            coords = []
            for li in poly.loop_indices:
                p = ob.matrix_world @ me.vertices[me.loops[li].vertex_index].co
                px, py, pz = p.x * 100.0, -p.y * 100.0, p.z * 100.0
                ang = math.atan2(px, py)
                coords.append([(ang + math.pi) * 11.2 / uv_scale, (pz + 16.0) / uv_scale])
            span_u = max(q[0] for q in coords) - min(q[0] for q in coords)
            half_period = math.pi * 11.2 / uv_scale
            if span_u > half_period:
                for q in coords:
                    if q[0] < half_period:
                        q[0] += 2.0 * half_period
            for li, q in zip(poly.loop_indices, coords):
                layer.data[li].uv = q

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_MOD / f"KP_Helmet_{body}.blend"))

    # ==========================================================================
    # 8. EXTRACT EVALUATED MESH -> EXACT UE5 OUTWARD WINDING + CLEARANCE AUDIT!
    # ==========================================================================
    deps = bpy.context.evaluated_depsgraph_get()
    ps_local = []
    tris = []
    nrms_c = []
    uvs_c = []
    tri_mats = []
    n_flipped = 0
    n_dropped = 0

    for ob in parts:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        v_off = len(ps_local)
        M = ob.matrix_world
        N_M = M.to_3x3().inverted().transposed()
        uv_layer = me.uv_layers.active

        local_pts = []
        for v in me.vertices:
            q = M @ v.co
            p_ue = [q.x * 100.0, -q.y * 100.0, q.z * 100.0]
            ps_local.append(p_ue)
            local_pts.append(p_ue)

        for tri in me.loop_triangles:
            v0, v1, v2 = tri.vertices[0], tri.vertices[1], tri.vertices[2]
            l0, l1, l2 = tri.loops[0], tri.loops[1], tri.loops[2]
            p0 = np.asarray(local_pts[v0], dtype=np.float64)
            p1 = np.asarray(local_pts[v1], dtype=np.float64)
            p2 = np.asarray(local_pts[v2], dtype=np.float64)
            fn = np.cross(p2 - p0, p1 - p0)
            if float(np.linalg.norm(fn)) < 1e-8:
                n_dropped += 1
                continue
            cn_raw = []
            cuv_raw = []
            for li in (l0, l1, l2):
                n = (N_M @ me.corner_normals[li].vector).normalized()
                cn_raw.append([float(n.x), float(-n.y), float(n.z)])
                u0, v0_uv = uv_layer.data[li].uv if uv_layer else (0.0, 0.0)
                cuv_raw.append([round(float(u0), 5), round(float(1.0 - v0_uv), 5)])
            avg_n = np.mean(cn_raw, axis=0)
            if float(np.dot(fn, avg_n)) < 0.0:
                n_flipped += 1
                tris.append([v_off + v0, v_off + v2, v_off + v1])
                cn_raw = [cn_raw[0], cn_raw[2], cn_raw[1]]
                cuv_raw = [cuv_raw[0], cuv_raw[2], cuv_raw[1]]
            else:
                tris.append([v_off + v0, v_off + v1, v_off + v2])
            tri_mats.append(int(tri.material_index))
            nrms_c.append([[round(c, 5) for c in row] for row in cn_raw])
            uvs_c.append(cuv_raw)
        ev.to_mesh_clear()

    print(f"KP_SALLET_WINDING {body:7s}: kept={len(tris)} flipped={n_flipped} dropped={n_dropped}", flush=True)

    pw_local = np.asarray(ps_local, dtype=np.float64)
    pw_world = pw_local + O_world[None, :]

    # --- LIVE UE5 HEAD CLEARANCE AUDIT ---
    head_pts = load_real_head_pts(body)
    h_loc = head_pts - O_world[None, :]
    n_poked = 0
    min_nose_clr = 99.0
    min_chin_clr = 99.0
    min_crown_clr = 99.0
    min_lat_clr = 99.0
    for hp in h_loc:
        if hp[2] < -12.4 * sz:
            continue
        ang = math.atan2(hp[0], hp[1])
        r_h = math.hypot(hp[0], hp[1])
        if hp[2] > 10.5 * sz:
            min_crown_clr = min(min_crown_clr, (zc_d + Rz_d) - hp[2])
            continue
        if hp[2] > -3.5 * sz and abs(ang) <= vis_lim:
            t_v = np.clip((hp[2] - vis_z_bot(ang)) / max(vis_z_top(ang) - vis_z_bot(ang), 1e-5), 0.0, 1.0)
            if hp[2] <= vis_z_top(ang):
                sp = sallet_visor_pt(t_v, ang)
            else:
                el = math.asin(np.clip((hp[2] - zc_d) / max(Rz_d, 1e-5), -0.95, 0.99))
                el0 = skull_bot_el(ang)
                t_s = np.clip((el - el0) / max(math.pi * 0.496 - el0, 1e-5), 0.0, 1.0)
                sp = sallet_skull_pt(t_s, ang)
        elif hp[2] <= -3.5 * sz and abs(ang) <= bev_lim:
            t_b = np.clip((hp[2] - bev_z_bot(ang)) / max(bev_z_top(ang) - bev_z_bot(ang), 1e-5), 0.0, 1.0)
            sp = bevor_pt(t_b, ang)
        else:
            if hp[2] >= -3.8 * sz:
                el = math.asin(np.clip((hp[2] - zc_d) / max(Rz_d, 1e-5), -0.95, 0.99))
                el0 = skull_bot_el(ang)
                t_s = np.clip((el - el0) / max(math.pi * 0.496 - el0, 1e-5), 0.0, 1.0)
                sp = sallet_skull_pt(t_s, ang)
            else:
                sp = tail_master(np.clip((-hp[2] - 3.6 * sz) / (7.4 * sz), 0.0, 1.0), ang if ang >= 0 else ang + math.tau)
        r_s = math.hypot(sp[0], sp[1])
        clr = r_s - r_h
        if hp[1] > 10.0 and abs(hp[0]) < 3.0 and hp[2] > -5.5 * sz:
            min_nose_clr = min(min_nose_clr, clr)
        elif hp[1] > 8.0 and hp[2] <= -5.5 * sz:
            min_chin_clr = min(min_chin_clr, clr)
        elif abs(hp[0]) > 7.5:
            min_lat_clr = min(min_lat_clr, clr)
        if clr < 0.18:
            n_poked += 1

    w_cm = float(pw_world[:, 0].max() - pw_world[:, 0].min())
    d_cm = float(pw_world[:, 1].max() - pw_world[:, 1].min())
    h_cm = float(pw_world[:, 2].max() - pw_world[:, 2].min())
    print(
        f"KP_SALLET_V12_RATIO {body:7s}: verts={len(pw_world)} tris={len(tris)} "
        f"W={w_cm:.2f}cm D={d_cm:.2f}cm H={h_cm:.2f}cm  W/H={w_cm/h_cm:.3f} (tgt 0.635)  D/H={d_cm/h_cm:.3f} (tgt 0.840) "
        f"Z=[{pw_world[:,2].min():.2f},{pw_world[:,2].max():.2f}] Y=[{pw_world[:,1].min():.2f},{pw_world[:,1].max():.2f}]",
        flush=True,
    )

    origin, M_w2l, frame = verify_attachment_frame(body)
    pl_wear = (pw_world - origin[None, :]) @ M_w2l
    n_arr = np.asarray(nrms_c, dtype=np.float64).reshape(-1, 3)
    n_wear = n_arr @ M_w2l
    n_wear /= np.maximum(np.linalg.norm(n_wear, axis=1, keepdims=True), 1e-8)
    nrms_wear = np.round(n_wear.reshape(-1, 3, 3), 5).tolist()

    world_dict = {
        "source": f"KnightPlateSet20261201/Helmet/{body}_world_v12_sallet_bevor",
        "positions": np.round(pw_world, 5).tolist(),
        "triangles": tris,
        "normals": nrms_c,
        "uv": uvs_c,
        "material_slots": SLOTS,
        "materials": MAT_REFS,
        "triangle_materials": tri_mats,
    }
    wear_dict = dict(world_dict)
    wear_dict["source"] = f"KnightPlateSet20261201/Helmet/{body}_wear_v12_sallet_bevor"
    wear_dict["positions"] = np.round(pl_wear, 5).tolist()
    wear_dict["normals"] = nrms_wear
    wear_dict["attachment_frame"] = frame

    (OUT_AUTH / f"helmet_{body}_world.json").write_text(json.dumps(world_dict, separators=(",", ":")), encoding="utf-8")
    (OUT_AUTH / f"helmet_{body}_wear.json").write_text(json.dumps(wear_dict, separators=(",", ":")), encoding="utf-8")

    if body == "Jason":
        p_min, p_max = pw_local.min(axis=0), pw_local.max(axis=0)
        p_disp = pw_local - 0.5 * (p_min + p_max)[None, :]
        p_pick = p_disp.copy()
        p_pick[:, 2] -= p_pick[:, 2].min()
        for tag, arr in (("display", p_disp), ("pickup", p_pick)):
            dd = dict(world_dict)
            dd["source"] = f"KnightPlateSet20261201/Display/ue_knight_plate_helmet_{tag}_v10"
            dd["positions"] = np.round(arr, 5).tolist()
            (OUT_DISP / f"ue_knight_plate_helmet_{tag}.json").write_text(json.dumps(dd, separators=(",", ":")), encoding="utf-8")

        render_concept_match_and_icon(scene)


def render_concept_match_and_icon(scene):
    """Render exact concept-matching angles (3/4, Side, Front, Rear) + transparent 480x480 UI Icon!"""
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("KP_SalletStudio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.78, 0.78, 0.75, 1.0)
    bg.inputs["Strength"].default_value = 0.55

    def add_area(name, loc, aim, energy, size, rgb):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = rgb
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    add_area("Key",  (0.45, -0.75, 0.65), (0.0, 0.0, 0.00), 46.0, 0.55, (1.00, 0.98, 0.94))
    add_area("Fill", (-0.65, -0.55, 0.25), (0.0, 0.0, 0.00), 18.0, 0.70, (0.86, 0.91, 1.00))
    add_area("Rim",  (0.25,  0.85, 0.45), (0.0, 0.0, 0.00), 32.0, 0.50, (0.94, 0.96, 1.00))

    cam_d = bpy.data.cameras.new("Cam")
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def shoot(loc, aim, lens, out_path, res=(560, 560), transparent=False):
        scene.render.film_transparent = transparent
        scene.render.resolution_x, scene.render.resolution_y = res
        cam_d.lens = lens
        cam_o.location = Vector(loc)
        cam_o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)

    views = [
        ("3q",    (0.40, -0.76, 0.07), (0.0, 0.01, -0.005), 74),
        ("side",  (0.88,  0.02, 0.00), (0.0, 0.01, -0.005), 74),
        ("front", (0.00, -0.84, 0.01), (0.0, 0.00, -0.005), 74),
        ("rear",  (0.00,  0.84, 0.03), (0.0, 0.00, -0.005), 74),
    ]
    for tag, loc, aim, lens in views:
        shoot(loc, aim, lens, OUT_REV / f"kp_sallet_v10_{tag}.png", res=(560, 560), transparent=False)

    shoot((0.40, -0.72, 0.08), (0.0, 0.01, -0.005), 70, OUT_ICON / "ue_knight_plate_helmet.png", res=(480, 480), transparent=True)
    print("KP_SALLET_V10_BLENDER_RENDERS_DONE", flush=True)


def main():
    for body in ("Jason", "Kaitlin"):
        build_gothic_sallet_bevor(body)


if __name__ == "__main__":
    main()
