"""Museum-grade Blender 5.1 sculpted 'Sovereign Cathedral-Crest Close-Helm' (V3-R2)
for Jason & Kaitlin (ArcaneTemplarSet20261202), matched 1:1 to approved V3 concept art:
  - SourceAssets/ArcanePlateRobeDesign20261202/arcane-templar-v3-turnaround.jpg
  - SourceAssets/ArcanePlateRobeDesign20261202/arcane-templar-v3-female-parts.jpg (Front + Side Ortho!)
  - SourceAssets/ArcanePlateRobeDesign20261202/arcane-templar-v3-details-1p.jpg (Top-Left Macro!)

V3-R2 Sculptural Upgrades:
  - Smooth full Gothic dome (zero pinched onion-cone) with raised central blued-flanked Gothic comb crest.
  - Zero stair-stepping two-tone fluting: smooth continuous recessed AT_BluedSteel skull base overlaid by
    individually-meshed, analytic-edge, beveled AT_PlatinumSteel sweeping vertical Gothic flute ribs!
  - Razor-crisp hammered AT_AntiqueGold Gothic Crown-Diadem with sharp pointed Gothic spire prongs & beaded brow rail.
  - Menacing razor-narrow (~0.85 cm) angled ocular shadow slit, dynamic Gothic nasal prow -> chin profile,
    6 beveled vertical lancet breath-slots, and anatomical tucked-inward curved nape lames (zero stove-pipe / zero gap!).
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
import numpy as np

P = Path("D:/FPS3D/FPSGAME")
SET = P / "SourceAssets/ArcaneTemplarSet20261202"
DONOR_SET = P / "SourceAssets/ModernTacticalSet20261113"
TEX_DIR = SET / "Textures"
OUT_AUTH = SET / "Helmet/Authored"
OUT_MOD = SET / "Helmet/Models"
OUT_DISP = SET / "Display"
OUT_REV = SET / "Review"
for d in (OUT_AUTH, OUT_MOD, OUT_DISP, OUT_REV):
    d.mkdir(parents=True, exist_ok=True)

BASE_MAT_GAME = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Materials"
SLOTS = ["AT_HelmetSteel", "AT_BluedSteel", "AT_HelmetCrownGold", "AT_EbonyLeather", "AT_DarkMaille", "AT_AntiqueGold"]
MAT_REFS = [f"{BASE_MAT_GAME}/M_{s}.M_{s}" for s in SLOTS]


def smoothstep(x):
    t = max(0.0, min(1.0, float(x)))
    return t * t * (3.0 - 2.0 * t)


def verify_attachment_frame(body):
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


def make_blender_materials():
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
        nmap.inputs["Strength"].default_value = 1.05 if name in ("AT_HelmetSteel", "AT_HelmetCrownGold") else 0.85
        links.new(uv.outputs["UV"], nm.inputs["Vector"])
        links.new(nm.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bs.inputs["Normal"])

        orm = nodes.new("ShaderNodeTexImage")
        orm.image = bpy.data.images.load(str(TEX_DIR / f"{name}_ORM.png"))
        orm.image.colorspace_settings.name = "Non-Color"
        sep = nodes.new("ShaderNodeSeparateColor")
        links.new(uv.outputs["UV"], orm.inputs["Vector"])
        links.new(orm.outputs["Color"], sep.inputs["Color"])
        # Multiply ORM.R ambient occlusion into BaseColor so Cycles preview shows real patina crevice depth!
        mix_ao = nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.88
        links.new(bc.outputs["Color"], mix_ao.inputs["A"])
        links.new(sep.outputs["Red"], mix_ao.inputs["B"])
        links.new(mix_ao.outputs["Result"], bs.inputs["Base Color"])
        links.new(sep.outputs["Green"], bs.inputs["Roughness"])
        links.new(sep.outputs["Blue"], bs.inputs["Metallic"])
        mats.append(m)
    return mats


def build_cathedral_crest_helm(body):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    mats = make_blender_materials()
    parts = []
    flat_dark_uv_parts = set()
    custom_uv_parts = set()

    is_female = (body == "Kaitlin")
    if is_female:
        O_world = np.array([0.0, 1.05, 153.20], dtype=np.float64)
        sx, sy, sz = 0.915, 0.935, 0.945
    else:
        O_world = np.array([0.0, 1.30, 161.10], dtype=np.float64)
        sx, sy, sz = 1.000, 1.000, 1.000

    def to_bl(p):
        return (p[0] * 0.01, -p[1] * 0.01, p[2] * 0.01)

    def active(ob):
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob

    def add_mesh(name, verts_cm, faces, mat_idx=0, thick=0.22, bevel=0.028, solid_off=-1.0, sharp_x0=False, flat_dark_uv=False, vert_uvs=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata([to_bl(v) for v in verts_cm], [], faces)
        me.update()
        if vert_uvs is not None:
            uv_layer = me.uv_layers.new(name="UVMap")
            for poly in me.polygons:
                for li in poly.loop_indices:
                    vi = me.loops[li].vertex_index
                    uv_layer.data[li].uv = (float(vert_uvs[vi][0]), float(vert_uvs[vi][1]))
            custom_uv_parts.add(name)
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        for m in mats:
            ob.data.materials.append(m)
        for poly in me.polygons:
            poly.material_index = mat_idx
            poly.use_smooth = True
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
            bpy.ops.object.modifier_apply(modifier=mod.name)
        if bevel > 0.0:
            mod = ob.modifiers.new("Bevel", "BEVEL")
            mod.width = bevel * 0.01
            mod.segments = 2
            mod.limit_method = "ANGLE"
            mod.angle_limit = 0.58
            bpy.ops.object.modifier_apply(modifier=mod.name)
        for poly in ob.data.polygons:
            poly.use_smooth = True
        if sharp_x0:
            for e in ob.data.edges:
                v0, v1 = ob.data.vertices[e.vertices[0]].co, ob.data.vertices[e.vertices[1]].co
                if abs(v0.x) < 0.0005 and abs(v1.x) < 0.0005:
                    e.use_edge_sharp = True
        if flat_dark_uv:
            flat_dark_uv_parts.add(name)
        parts.append(ob)
        return ob

    def add_panel(name, rows, cols, fn, mat_idx=0, thick=0.22, bevel=0.028, solid_off=-1.0, closed_u=False, sharp_x0=False, flat_dark_uv=False, uv_fn=None):
        N = len(cols)
        vs = [fn(r, c) for r in rows for c in cols]
        v_uvs = [uv_fn(r, c) for r in rows for c in cols] if uv_fn is not None else None
        fs = []
        for j in range(len(rows) - 1):
            for i in range(N - 1):
                fs.append((j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i))
            if closed_u:
                fs.append((j * N + (N - 1), j * N + 0, (j + 1) * N + 0, (j + 1) * N + (N - 1)))
        return add_mesh(name, vs, fs, mat_idx, thick, bevel, solid_off=solid_off, sharp_x0=sharp_x0, flat_dark_uv=flat_dark_uv, vert_uvs=v_uvs)

    def add_rivet(name, p, normal, r=0.18, mat_idx=2, washer=False):
        p = np.asarray(p, dtype=np.float64)
        n = np.asarray(normal, dtype=np.float64)
        n = n / max(np.linalg.norm(n), 1e-8)
        if washer:
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=r * 1.30 * 0.01, depth=0.07 * 0.01, location=to_bl(p))
            wo = bpy.context.object
            wo.name = name + "_w"
            wo.rotation_euler = Vector((n[0], -n[1], n[2])).normalized().to_track_quat("Z", "Y").to_euler()
            for m in mats:
                wo.data.materials.append(m)
            for poly in wo.data.polygons:
                poly.material_index = mat_idx
                poly.use_smooth = True
            parts.append(wo)
        p_h = p + n * (0.06 if washer else 0.02)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1.0, location=to_bl(p_h))
        ob = bpy.context.object
        ob.name = name
        ob.scale = (r * 0.01, r * 0.01, min(0.18, r * 0.55) * 0.01)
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
    # 1. SLEEK NOBLE GOTHIC OGIVAL SKULL + SUBTLE SCULPTED FLUTING + 100% FORGED-STEEL STEPPED COMB!
    #    Exact 1:1 V3 Top-Left Macro & Side Profile (graceful fluted forged steel, ZERO loud zebra stripes or yellow comb!)
    # ==========================================================================
    zc_d = 1.95 * sz
    yc_d = -0.60 * sy
    Rx_d = 8.38 * sx   # sleek noble narrow Gothic armet skull
    Rf_d = 9.42 * sy   # forward brow arch
    Rb_d = 10.48 * sy  # graceful Gothic occiput sweep
    Rz_d = 11.05 * sz  # slightly taller noble ogival cathedral dome

    def dome_pt_nrm(el, a, extra_off=0.0):
        """Smooth anatomical Gothic close-helm dome (tall ogival top, clean inward tuck below ear into nape)."""
        ce = math.cos(el)
        se = math.sin(el)
        sn = math.sin(a)
        cs = math.cos(a)
        ry = Rf_d if cs >= 0.0 else Rb_d
        x0 = Rx_d * ce * sn
        y0 = yc_d + ry * ce * cs
        z0 = zc_d + Rz_d * se
        if el < 0.0:
            t_lo = smoothstep(-el / math.radians(38.0))
            in_tuck = 1.0 - 0.16 * (t_lo ** 1.25)
            x0 *= in_tuck
            y0 = yc_d + (y0 - yc_d) * (1.0 - 0.18 * (t_lo ** 1.25) * (1.0 if cs < 0 else 0.3))
        nx = x0 / max(Rx_d * Rx_d, 1e-6)
        ny = (y0 - yc_d) / max(ry * ry, 1e-6)
        nz = (z0 - zc_d) / max(Rz_d * Rz_d, 1e-6)
        nl = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-12
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        return np.array([x0 + nx * extra_off, y0 + ny * extra_off, z0 + nz * extra_off]), np.array([nx, ny, nz])

    def skull_bot_el(a):
        u = smoothstep((abs(a) - math.radians(58.0)) / math.radians(26.0))
        return math.radians(14.0) * (1.0 - u) + math.radians(-38.0) * u

    # 1a. Burnished Forged Helmet Steel Base Skull
    def skull_base_pt(t_r, a):
        el0 = skull_bot_el(a)
        el = el0 + t_r * (math.radians(88.8) - el0)
        p, _ = dome_pt_nrm(el, a, extra_off=0.0)
        return p.tolist()

    add_panel(
        "Skull_Base_Platinum",
        np.linspace(0.0, 1.0, 44),
        np.linspace(-math.pi, math.pi, 96, endpoint=False),
        skull_base_pt,
        mat_idx=0, thick=0.22, bevel=0.025, closed_u=True, sharp_x0=True,
    )

    # 1b. GRACEFUL SCULPTED GOTHIC SKULL FLUTES: 3 delicate hairline shadow grooves + 4 smooth beveled steel lobes/side (EXACT V3!)
    for side in (-1, 1):
        for fi, (x_offset_frac, phi0_deg, phi1_deg, half_w_frac) in enumerate((
            (0.245, 29.0, 150.0, 0.012),
            (0.455, 30.0, 144.0, 0.012),
            (0.660, 32.0, 134.0, 0.011),
        )):
            def blued_band_pt(t_phi, t_w, sgn=side, xf=x_offset_frac, p0=phi0_deg, p1=phi1_deg, hw=half_w_frac):
                phi = math.radians(p0 + t_phi * (p1 - p0))
                end_taper = math.sin(math.pi * t_phi) ** 0.45
                x_f = sgn * (xf + t_w * hw * end_taper)
                rad_yz = math.sqrt(max(1.0 - x_f * x_f, 1e-4))
                cs_p, sn_p = math.cos(phi), math.sin(phi)
                ry = Rf_d if cs_p >= 0.0 else Rb_d
                x0 = Rx_d * x_f
                y0 = yc_d + ry * rad_yz * cs_p
                z0 = zc_d + Rz_d * rad_yz * sn_p
                nx = x0 / (Rx_d * Rx_d)
                ny = (y0 - yc_d) / (ry * ry)
                nz = (z0 - zc_d) / (Rz_d * Rz_d)
                nl = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-12
                nx, ny, nz = nx / nl, ny / nl, nz / nl
                dish = 0.02 + 0.04 * (t_w * t_w)
                return [x0 + nx * dish, y0 + ny * dish, z0 + nz * dish]

            add_panel(
                f"Skull_BluedFlute_{side}_{fi}",
                np.linspace(0.0, 1.0, 32),
                np.linspace(-1.0, 1.0, 5),
                blued_band_pt,
                mat_idx=1, thick=0.07, bevel=0.010,
            )

        for ri, (x_offset_frac, phi0_deg, phi1_deg, hw_r) in enumerate((
            (0.145, 26.0, 155.0, 0.058),
            (0.350, 27.0, 148.0, 0.062),
            (0.560, 28.0, 140.0, 0.060),
            (0.755, 30.0, 128.0, 0.052),
        )):
            def plat_rib_pt(t_phi, t_w, sgn=side, xf=x_offset_frac, p0=phi0_deg, p1=phi1_deg, hw=hw_r):
                phi = math.radians(p0 + t_phi * (p1 - p0))
                end_taper = math.sin(math.pi * t_phi) ** 0.38
                x_f = sgn * (xf + t_w * hw * end_taper)
                rad_yz = math.sqrt(max(1.0 - x_f * x_f, 1e-4))
                cs_p, sn_p = math.cos(phi), math.sin(phi)
                ry = Rf_d if cs_p >= 0.0 else Rb_d
                x0 = Rx_d * x_f
                y0 = yc_d + ry * rad_yz * cs_p
                z0 = zc_d + Rz_d * rad_yz * sn_p
                nx = x0 / (Rx_d * Rx_d)
                ny = (y0 - yc_d) / (ry * ry)
                nz = (z0 - zc_d) / (Rz_d * Rz_d)
                nl = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-12
                nx, ny, nz = nx / nl, ny / nl, nz / nl
                # Crisp sculpted Gothic steel flute ridge catching silky light
                crest = (0.04 + 0.25 * ((1.0 - abs(t_w)) ** 1.25)) * (0.25 + 0.75 * end_taper)
                return [x0 + nx * crest, y0 + ny * crest, z0 + nz * crest]

            add_panel(
                f"Skull_PlatRib_{side}_{ri}",
                np.linspace(0.0, 1.0, 34),
                np.linspace(-1.0, 1.0, 7),
                plat_rib_pt,
                mat_idx=0, thick=0.14, bevel=0.018,
            )

    # 1c. SLEEK 100% FORGED-STEEL SWEPT GOTHIC CATHEDRAL COMB (EXACT V3 — smooth low balanced sweep, ZERO shark-fin hump!)
    def central_comb_pt(t_phi, t_w):
        phi = math.radians(28.0 + t_phi * 160.0)
        cs_p, sn_p = math.cos(phi), math.sin(phi)
        ry = Rf_d if cs_p >= 0.0 else Rb_d
        y0 = yc_d + ry * cs_p
        z0 = zc_d + Rz_d * sn_p
        ny = (y0 - yc_d) / (ry * ry)
        nz = (z0 - zc_d) / (Rz_d * Rz_d)
        nl = math.hypot(ny, nz) + 1e-12
        ny, nz = ny / nl, nz / nl
        env = math.sin(math.pi * t_phi) ** 0.72
        h_comb = (0.20 + 1.46 * env * (0.85 + 0.15 * math.exp(-(((t_phi - 0.44) / 0.28) ** 2)))) * sz
        w_base = (0.98 * (0.45 + 0.55 * env)) * sx
        s_abs = abs(t_w)
        step_shoulder = 0.24 * h_comb * math.exp(-(((s_abs - 0.48) / 0.14) ** 2))
        x = t_w * w_base
        h = h_comb * ((1.0 - s_abs) ** 1.55) + step_shoulder * (1.0 - s_abs) - 0.10 * s_abs
        return [x, y0 + ny * h, z0 + nz * h]

    add_panel(
        "Skull_Central_GothicComb",
        np.linspace(0.0, 1.0, 48),
        np.linspace(-1.0, 1.0, 13),
        central_comb_pt,
        mat_idx=0, thick=0.18, bevel=0.018, sharp_x0=True,
    )

    # ==========================================================================
    # 2. DIGNIFIED V3 ROYAL GOTHIC CROWN-DIADEM — UPRIGHT CATHEDRAL POISE (EXACT 1:1 V3 TOP-LEFT MACRO!)
    #    - Balanced ornate chased gallery band (0.92 cm) + dignified upright spires (central lance 5.2 cm, refined side cusps)
    #    - Gentle natural crown standoff (ZERO exaggerated spiky outward horn flare!) + weathered antique brass-gold!
    # ==========================================================================
    SPIRE_SPECS = (
        (0.0,  4.35, 14.0, 2.20),   # Dignified tall central Gothic cathedral lance spire (EXACT V3 Top-Left!)
        (23.0, 1.55,  9.2, 2.60),   # Refined inner Gothic cusp spire
        (45.5, 2.35, 10.4, 2.40),   # Balanced brow-temple Gothic spire
        (69.0, 1.65,  9.8, 2.55),   # Mid-temple swept spire
        (91.5, 1.05,  8.8, 2.60),   # Rear temple ear-crown point
    )

    def crown_top_height(a):
        aa = abs(math.degrees(a))
        band = 0.92 * sz  # Balanced ornate filigree gallery band matching V3 Top-Left Macro!
        def spire(dist_deg, height_cm, half_w_deg, pwr):
            u = min(1.0, abs(dist_deg) / half_w_deg)
            return height_cm * ((1.0 - u) ** pwr)
        best = 0.0
        for s_deg, s_h, s_w, s_p in SPIRE_SPECS:
            best = max(best, spire(aa - s_deg, s_h * sz, s_w, s_p))
        taper = smoothstep((106.0 - aa) / 10.0)
        return (band + best) * taper + 0.30 * sz * (1.0 - taper)

    def crown_diadem_pt(t_h, a, extra_off=0.0):
        aa = abs(math.degrees(a))
        brow_el = math.radians(16.0 - 5.2 * math.exp(-((aa / 16.5) ** 2)) - 2.4 * smoothstep((aa - 48.0) / 50.0))
        h_cm = crown_top_height(a)
        el = brow_el + (t_h * h_cm) / max(Rz_d, 8.0)
        # Dignified upright Gothic crown poise (gentle 0.24 cm flare, ZERO sideways protruding horns!)
        flare = 0.24 * (t_h ** 1.55) * (0.55 + 0.45 * math.exp(-((aa / 16.0) ** 2)))
        bead = 0.13 * math.exp(-(((t_h - 0.06) / 0.035) ** 2)) + 0.10 * math.exp(-(((t_h - 0.24) / 0.035) ** 2))
        c_keel = 0.32 * ((1.0 - min(1.0, aa / 5.4)) ** 1.55) * (0.18 + 0.82 * t_h)
        p, _ = dome_pt_nrm(el, a, extra_off=0.18 + flare + bead + c_keel + extra_off)
        return p.tolist()

    crown_lim = math.radians(104.0)
    # 2a. Main Chased Gothic Filigree Diadem Body
    add_panel(
        "Crown_Gothic_Diadem",
        np.linspace(0.0, 1.0, 24),
        np.linspace(-crown_lim, crown_lim, 209),
        crown_diadem_pt,
        mat_idx=2, thick=0.17, bevel=0.020, sharp_x0=True,
        uv_fn=lambda th, a: ((a + crown_lim) / (2.0 * crown_lim) * 2.2, th),
    )

    # 2b. 3D RAISED ANTIQUE-BRASS GOTHIC UPPER ARCH MOLDING (same unified AT_HelmetCrownGold patina -> ZERO flashy yellow!)
    add_panel(
        "Crown_Upper_ArchRim",
        np.linspace(0.87, 1.00, 5),
        np.linspace(-crown_lim, crown_lim, 209),
        lambda th, a: crown_diadem_pt(th, a, extra_off=0.06 + 0.04 * math.sin(math.pi * (th - 0.87) / 0.13)),
        mat_idx=2, thick=0.10, bevel=0.014, sharp_x0=True,
        uv_fn=lambda th, a: ((a + crown_lim) / (2.0 * crown_lim) * 2.2, 0.92),
    )
    # 2c. 3D RAISED LOWER GALLERY MOLDING RAILS
    add_panel(
        "Crown_Lower_RimBottom",
        np.linspace(0.00, 0.08, 4),
        np.linspace(-crown_lim, crown_lim, 145),
        lambda th, a: crown_diadem_pt(th, a, extra_off=0.07),
        mat_idx=2, thick=0.10, bevel=0.014, sharp_x0=True,
        uv_fn=lambda th, a: ((a + crown_lim) / (2.0 * crown_lim) * 2.2, 0.02),
    )
    add_panel(
        "Crown_Lower_RimGallery",
        np.linspace(0.20, 0.27, 4),
        np.linspace(-crown_lim, crown_lim, 145),
        lambda th, a: crown_diadem_pt(th, a, extra_off=0.06),
        mat_idx=2, thick=0.09, bevel=0.012, sharp_x0=True,
        uv_fn=lambda th, a: ((a + crown_lim) / (2.0 * crown_lim) * 2.2, 0.25),
    )

    # 2d. 7 INDIVIDUAL 3D SCULPTED FACETED SPIRE RIBS (unified dignified antique brass!)
    for sp_deg_signed in (0.0, -23.0, 23.0, -45.5, 45.5, -69.0, 69.0):
        w_rib_deg = 2.0 if sp_deg_signed == 0.0 else 1.25
        lift_rib = 0.20 if sp_deg_signed == 0.0 else 0.13
        def spire_rib_pt(t_h, t_u, sd=sp_deg_signed, wd=w_rib_deg, lr=lift_rib):
            a_r = math.radians(sd + t_u * wd * (1.0 - 0.58 * t_h))
            lift = lr * ((1.0 - abs(t_u)) ** 1.15) * (0.35 + 0.65 * math.sin(math.pi * min(0.95, t_h)))
            return crown_diadem_pt(t_h, a_r, extra_off=lift)
        add_panel(
            f"Crown_SpireRib_{int(round(sp_deg_signed + 100))}",
            np.linspace(0.20, 0.99, 14),
            np.linspace(-1.0, 1.0, 5),
            spire_rib_pt,
            mat_idx=2, thick=0.09, bevel=0.013, sharp_x0=(sp_deg_signed == 0.0),
            uv_fn=lambda th, tu: (0.5, 0.85),
        )

    # 2e. ICONIC 3D CENTRAL GOTHIC DIAMOND CREST MEDALLION
    def crown_diamond_pt(t_v, t_u, scale_w=1.0, scale_h=1.0, lift=0.18):
        w_env = max(0.02, 1.0 - abs(t_v))
        a = math.radians(t_u * w_env * 6.0 * scale_w)
        t_h = 0.34 + t_v * 0.23 * scale_h
        return crown_diadem_pt(t_h, a, extra_off=lift * (1.0 - abs(t_u) * 0.50) * w_env)

    add_panel(
        "Crown_Center_DiamondFrame",
        np.linspace(-1.0, 1.0, 9),
        np.linspace(-1.0, 1.0, 9),
        lambda tv, tu: crown_diamond_pt(tv, tu, 1.15, 1.15, 0.10),
        mat_idx=2, thick=0.09, bevel=0.014, sharp_x0=True,
        uv_fn=lambda tv, tu: (0.04, 0.34),
    )
    add_panel(
        "Crown_Center_Diamond",
        np.linspace(-1.0, 1.0, 9),
        np.linspace(-1.0, 1.0, 9),
        lambda tv, tu: crown_diamond_pt(tv, tu, 0.78, 0.80, 0.24),
        mat_idx=2, thick=0.11, bevel=0.016, sharp_x0=True,
        uv_fn=lambda tv, tu: (0.50, 0.88),
    )

    # 2f. 41 Physical 3D Miniature Antique-Gold Pearl Beads along lower gallery + Subtle Spire Tip Finials!
    for bi_deg in np.linspace(-92.0, 92.0, 41):
        ar_b = math.radians(bi_deg)
        p_b = np.asarray(crown_diadem_pt(0.14, ar_b, extra_off=0.06), dtype=np.float64)
        n_b = np.array([math.sin(ar_b), math.cos(ar_b), 0.12], dtype=np.float64)
        add_rivet(f"Crown_PearlBead_{int(round(bi_deg + 100))}", p_b, n_b, r=0.090 * sx, mat_idx=2, washer=False)
    for sp_deg in (0.0, -23.0, 23.0, -45.5, 45.5, -69.0, 69.0):
        ar_s = math.radians(sp_deg)
        p_s = np.asarray(crown_diadem_pt(0.32, ar_s, extra_off=0.12), dtype=np.float64)
        n_s = np.array([math.sin(ar_s), math.cos(ar_s), 0.16], dtype=np.float64)
        if sp_deg != 0.0:
            add_rivet(f"Crown_SpireBoss_{int(round(sp_deg + 100))}", p_s, n_s, r=0.135 * sx, mat_idx=2, washer=False)
        p_tip = np.asarray(crown_diadem_pt(0.985, ar_s, extra_off=0.06), dtype=np.float64)
        add_rivet(f"Crown_SpireTip_{int(round(sp_deg + 100))}", p_tip, n_s, r=(0.115 if sp_deg == 0.0 else 0.095) * sx, mat_idx=2, washer=False)

    # ==========================================================================
    # 3. FIERCE ANGULAR ARMET VISOR, V-DIPPED HAWK OCULARIUM & SCULPTED CHIN PROW (EXACT V3 MACRO + SIDE!)
    # ==========================================================================
    vis_lim = math.radians(96.0)

    def brow_eave_pt(t, a, extra_off=0.0):
        aa = abs(math.degrees(a))
        el_top = math.radians(17.2 - 4.4 * math.exp(-((aa / 18.0) ** 2)))
        # Fierce V-dipped Gothic brow overhang plunging sharply down to meet nasal bridge -> TWIN 0.78cm HAWK EYE-SLITS!
        el_bot = math.radians(4.3 - 4.0 * math.exp(-((aa / 13.5) ** 2)) - 1.6 * smoothstep((aa - 48.0) / 42.0))
        el = el_top * (1.0 - t) + el_bot * t
        end_fade = smoothstep((94.0 - aa) / 22.0)
        step_ridge = 0.22 * math.exp(-(((t - 0.56) / 0.17) ** 2)) * end_fade
        prow = (0.18 + 1.55 * math.exp(-((aa / 28.0) ** 2))) * (0.20 + 0.80 * t) * sy * end_fade + step_ridge
        p, _ = dome_pt_nrm(el, a, extra_off=0.08 + prow + extra_off)
        return p.tolist()

    add_panel(
        "Visor_Brow_Eave",
        np.linspace(0.0, 1.0, 14),
        np.linspace(-vis_lim, vis_lim, 81),
        brow_eave_pt,
        mat_idx=0, thick=0.24, bevel=0.022, sharp_x0=True,
    )
    # Crisp Forged-Steel Beveled Lower Brow Lip (catches sharp rim light above hawk eye-slits — ZERO blue stripe!)
    add_panel(
        "Visor_Brow_LowerTrim",
        np.linspace(0.84, 1.00, 5),
        np.linspace(-math.radians(78.0), math.radians(78.0), 65),
        lambda t, a: brow_eave_pt(t, a, extra_off=0.09),
        mat_idx=0, thick=0.14, bevel=0.015, sharp_x0=True,
    )

    def visor_face_pt(t, a, extra_off=0.0):
        """t=0 along fierce hawk ocular slit rim, t=1 along sharp pointed Gothic chin -> upward jawline sweep."""
        aa = abs(math.degrees(a))
        sn, cs = math.sin(a), math.cos(a)
        # Kisses overhanging V-brow cleanly at nasal bridge (a=0 -> +2.06cm) while opening razor-sharp ~0.78cm hawk slits at eyes!
        z_top = (1.92 + 0.14 * math.exp(-((aa / 12.0) ** 2)) + 0.55 * smoothstep((aa - 46.0) / 40.0)) * sz
        u_jaw = smoothstep(aa / 82.0)
        z_bot = (-10.85 * (1.0 - u_jaw) + (-5.35) * u_jaw) * sz
        z = z_top * (1.0 - t) + z_bot * t

        # Dynamic angular V3 Armet / Sparrow-Beak silhouette: bold forward nasal prow tapering sharply back to sculpted Gothic chin!
        rx = (8.32 - 2.05 * (t ** 1.18)) * sx
        y_prow = (10.85 - 2.05 * (t ** 1.08)) * sy
        keel = 1.62 * sy * ((1.0 - min(1.0, abs(sn) * 1.28)) ** 1.48) * (0.98 - 0.16 * t)
        # Crisp horizontal sub-ocular cheek ridge + turned lower jawline flange + subtle cheek facets!
        sub_oc_ridge = 0.18 * math.exp(-(((t - 0.08) / 0.045) ** 2)) * smoothstep((68.0 - aa) / 18.0)
        jaw_flange = 0.22 * smoothstep((t - 0.85) / 0.15) * (1.0 - 0.50 * u_jaw)
        cheek_flute = 0.06 * math.cos(math.radians(aa * 9.0)) * math.sin(math.pi * t) * smoothstep((46.0 - aa) / 14.0) * smoothstep((aa - 6.0) / 6.0)
        x = rx * sn
        y = yc_d + (y_prow * cs + keel) if cs >= 0 else yc_d + (Rb_d * 0.90 * cs)
        r = math.hypot(x, y - yc_d)
        if r > 1e-6:
            x += (x / r) * (extra_off + sub_oc_ridge + jaw_flange + cheek_flute)
            y += ((y - yc_d) / r) * (extra_off + sub_oc_ridge + jaw_flange + cheek_flute)
        return [x, y, z]

    visor_ob = add_panel(
        "Visor_Cathedral_Faceplate",
        np.linspace(0.0, 1.0, 34),
        np.linspace(-vis_lim, vis_lim, 89),
        visor_face_pt,
        mat_idx=0, thick=0.25, bevel=0.020, sharp_x0=True,
    )

    # Boolean-cut 8 ULTRA-CRISP FINE GRADUATED VERTICAL LANCET BREATH-SLOTS (4 per cheek — EXACT V3 Top-Left!)
    slot_specs = [
        (8.8,  0.15, 0.83, 0.215),
        (18.6, 0.18, 0.76, 0.215),
        (28.8, 0.21, 0.67, 0.210),
        (39.2, 0.25, 0.55, 0.200),
    ]
    for side in (-1, 1):
        for a_deg, t0, t1, sw in slot_specs:
            ar = math.radians(side * a_deg)
            p_top = np.asarray(visor_face_pt(t0, ar, extra_off=0.0), dtype=np.float64)
            p_bot = np.asarray(visor_face_pt(t1, ar, extra_off=0.0), dtype=np.float64)
            p_mid = 0.5 * (p_top + p_bot)
            slot_h = float(np.linalg.norm(p_top - p_bot))
            axis_v = (p_top - p_bot) / max(slot_h, 1e-6)
            n_out = np.array([math.sin(ar), math.cos(ar), -0.10], dtype=np.float64)
            n_out /= np.linalg.norm(n_out)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=to_bl(p_mid))
            cut = bpy.context.object
            cut.scale = (sw * 0.01, 0.055, slot_h * 0.01)
            bz = Vector((axis_v[0], -axis_v[1], axis_v[2])).normalized()
            by = Vector((n_out[0], -n_out[1], n_out[2])).normalized()
            bx = by.cross(bz).normalized()
            by = bz.cross(bx).normalized()
            cut.rotation_euler = Matrix((bx, by, bz)).transposed().to_4x4().to_euler()
            active(cut)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            active(visor_ob)
            mod = visor_ob.modifiers.new("CutLancetSlot", "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.solver = "EXACT"
            mod.object = cut
            bpy.ops.object.modifier_apply(modifier=mod.name)
            bpy.data.objects.remove(cut, do_unlink=True)
    active(visor_ob)
    mod = visor_ob.modifiers.new("LancetBevel", "BEVEL")
    mod.width = 0.00020
    mod.segments = 1
    mod.limit_method = "ANGLE"
    mod.angle_limit = 0.65
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # Turned Forged Beveled Lower Visor Jawline/Chin Reinforcement Trim + Stepped Cheek Bevor Border!
    add_panel(
        "Visor_Lower_JawRim",
        np.linspace(0.90, 1.00, 5),
        np.linspace(-vis_lim, vis_lim, 73),
        lambda t, a: visor_face_pt(t, a, extra_off=0.14 * math.sin(math.pi * (t - 0.90) / 0.10) + 0.06),
        mat_idx=0, thick=0.14, bevel=0.016, sharp_x0=True,
    )
    # Recessed lower ocular rim bevel shelf along top of visor (catches sharp rim light beneath the dark eye-slit!)
    add_panel(
        "Visor_Ocular_LowerRim",
        np.linspace(0.00, 0.08, 5),
        np.linspace(-math.radians(74.0), math.radians(74.0), 61),
        lambda t, a: visor_face_pt(t, a, extra_off=0.12 * (1.0 - t / 0.08)),
        mat_idx=0, thick=0.14, bevel=0.015, sharp_x0=True,
    )

    # Ornate Multi-Tiered Temple Pivot Hinge Rosettes + 10 Fine Steel Cheek/Jaw Alignment Rivets!
    for side in (-1, 1):
        ar = side * math.radians(84.0)
        pp = np.asarray(visor_face_pt(0.08, ar, extra_off=0.16), dtype=np.float64)
        nn = np.array([math.sin(ar), math.cos(ar), 0.05], dtype=np.float64)
        add_rivet(f"Visor_Temple_SteelBase_{side}", pp, nn, r=0.50 * sx, mat_idx=0, washer=True)
        add_rivet(f"Visor_Temple_GoldRosette_{side}", pp + nn * 0.08, nn, r=0.24 * sx, mat_idx=5, washer=True)
        # 5 fine forged steel alignment rivets sweeping cleanly along cheek jawline & rear hinge border!
        for r_idx, (r_t, r_deg) in enumerate(((0.92, 22.0), (0.91, 44.0), (0.89, 66.0), (0.64, 82.0), (0.36, 84.0))):
            ar_r = side * math.radians(r_deg)
            pr = np.asarray(visor_face_pt(r_t, ar_r, extra_off=0.16), dtype=np.float64)
            nr = np.array([math.sin(ar_r), math.cos(ar_r), -0.08], dtype=np.float64)
            add_rivet(f"Visor_JawRivet_{side}_{r_idx}", pr, nr, r=0.135 * sx, mat_idx=0, washer=False)

    # ==========================================================================
    # 4. ANATOMICAL TUCKED-INWARD 4-LAME RIVETED NAPE PLATES + SNUG DARK MAILLE AVENTAIL!
    # ==========================================================================
    nape_lim = math.radians(70.0)
    for li, (z_hi, z_lo, r_in, r_out) in enumerate((
        (-2.2, -5.0, 0.85, 0.79),
        (-4.5, -7.2, 0.79, 0.79),
        (-6.7, -9.5, 0.79, 0.82),
        (-9.0, -11.8, 0.82, 0.86),
    )):
        def nape_pt(t, a_rel, z0=z_hi, z1=z_lo, ri=r_in, ro=r_out):
            a = math.pi + a_rel * (math.pi - nape_lim)
            z = (z0 * (1.0 - t) + z1 * t) * sz
            scale_r = ri * (1.0 - t) + ro * t
            rx = (8.05 * scale_r) * sx
            ry = (9.10 * scale_r) * sy
            x = rx * math.sin(a)
            y = yc_d + 0.35 * sy + ry * math.cos(a)
            return [x, y, z]

        add_panel(
            f"Nape_Lame_{li + 1}",
            np.linspace(0.0, 1.0, 6),
            np.linspace(-1.0, 1.0, 45),
            nape_pt,
            mat_idx=0, thick=0.19, bevel=0.020, sharp_x0=True,
        )
        # Fine steel rivets along each overlapping articulated nape lame!
        for a_rv in (-0.72, -0.36, 0.0, 0.36, 0.72):
            p_nr = np.asarray(nape_pt(0.75, a_rv), dtype=np.float64)
            a_ang = math.pi + a_rv * (math.pi - nape_lim)
            n_nr = np.array([math.sin(a_ang), math.cos(a_ang), -0.10], dtype=np.float64)
            add_rivet(f"Nape_Rivet_{li}_{int(round((a_rv + 1.0) * 10))}", p_nr + n_nr * 0.04, n_nr, r=0.125 * sx, mat_idx=5 if li == 3 else 0, washer=False)

    # Tight Dark Riveted Steel Chainmail Neck Aventail tucking deeply INSIDE cuirass standing V-collar (EXACT V3 Top-Left!)
    def maille_neck_pt(t, a):
        u_side = smoothstep(abs(a) / math.radians(105.0))
        z_hi = (-5.8 + 0.8 * u_side) * sz
        z_lo = (-14.0 * (1.0 - u_side) + (-12.6) * u_side) * sz
        z = z_hi * (1.0 - t) + z_lo * t
        rx = (6.35 + 0.70 * t) * sx
        ry = (6.75 + 0.80 * t) * sy
        return [rx * math.sin(a), yc_d + 0.70 * sy + ry * math.cos(a), z]

    add_panel(
        "Neck_Maille_Aventail",
        np.linspace(0.0, 1.0, 12),
        np.linspace(-math.pi, math.pi, 48, endpoint=False),
        maille_neck_pt,
        mat_idx=4, thick=0.14, bevel=0.0, closed_u=True,
        uv_fn=lambda t, a: ((a + math.pi) / (2.0 * math.pi) * 2.2, 1.0 - t * 0.7),
    )

    # ==========================================================================
    # 5. DEEP DARK INTERIOR SHADOW LINER & OCULAR/LANCET BACKING
    # ==========================================================================
    add_panel(
        "Inner_Skull_Shadow",
        np.linspace(0.05, 0.98, 14),
        np.linspace(-math.pi, math.pi, 40, endpoint=False),
        lambda t, a: dome_pt_nrm(skull_bot_el(a) + t * (math.radians(87.0) - skull_bot_el(a)), a, extra_off=-0.45)[0].tolist(),
        mat_idx=3, thick=0.10, bevel=0.0, closed_u=True, flat_dark_uv=True,
    )
    add_panel(
        "Inner_Visor_Shadow",
        np.linspace(0.02, 0.96, 12),
        np.linspace(-vis_lim, vis_lim, 40),
        lambda t, a: visor_face_pt(t, a, extra_off=-0.52),
        mat_idx=3, thick=0.10, bevel=0.0, flat_dark_uv=True,
    )
    add_panel(
        "Inner_Ocular_Shadow",
        np.linspace(0.0, 1.0, 10),
        np.linspace(-math.radians(66.0), math.radians(66.0), 40),
        lambda t, a: brow_eave_pt(0.2 + 0.8 * t, a, extra_off=-1.10),
        mat_idx=3, thick=0.10, bevel=0.0, flat_dark_uv=True,
    )

    # ==========================================================================
    # 6. SAVE EDITABLE .BLEND + EXPORT UE5 WORLD & HEAD-BONE WEAR JSONS!
    # ==========================================================================
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_MOD / f"AT_Helmet_{body}_v2.blend"))

    deps = bpy.context.evaluated_depsgraph_get()
    all_pts, all_tris, all_nrms, all_uvs, all_mats = [], [], [], [], []
    v_off = 0
    for ob in parts:
        eo = ob.evaluated_get(deps)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        nv = len(me.vertices)
        if nv == 0 or len(me.loop_triangles) == 0:
            eo.to_mesh_clear()
            continue
        M = eo.matrix_world
        pts_l = np.empty((nv, 3), dtype=np.float64)
        for i, v in enumerate(me.vertices):
            w = M @ v.co
            pts_l[i] = (w.x * 100.0, -w.y * 100.0, w.z * 100.0)
        all_pts.append(pts_l)

        is_flat_dark = ob.name in flat_dark_uv_parts
        use_custom_uv = (ob.name in custom_uv_parts) and (me.uv_layers.active is not None)
        uv_data = me.uv_layers.active.data if use_custom_uv else None
        for lt in me.loop_triangles:
            v0, v1, v2 = lt.vertices[0], lt.vertices[1], lt.vertices[2]
            p0, p1, p2 = pts_l[v0], pts_l[v1], pts_l[v2]
            ns_c, uvs_c = [], []
            for vi, li_idx in zip((v0, v1, v2), lt.loops):
                vn = M.to_3x3() @ me.loops[li_idx].normal
                n_ue = np.array([vn.x, -vn.y, vn.z], dtype=np.float64)
                n_ue /= max(np.linalg.norm(n_ue), 1e-8)
                ns_c.append(n_ue)
                if is_flat_dark:
                    uvs_c.append([0.5, 0.5])
                elif use_custom_uv:
                    u_l, v_l = uv_data[li_idx].uv
                    # Convert OpenGL V (bottom=0) -> UE5 V (top=0) so filigree & beads map right-side up in UE5!
                    uvs_c.append([round(float(u_l), 5), round(float(1.0 - v_l), 5)])
                else:
                    p = pts_l[vi]
                    u_c = (math.atan2(p[0], p[1] - yc_d) + math.pi) * 4.5 / 20.0
                    v_c = (p[2] + 15.0) / 20.0
                    uvs_c.append([round(u_c, 5), round(v_c, 5)])
            fn = np.cross(p2 - p0, p1 - p0)
            if float(np.dot(fn, ns_c[0] + ns_c[1] + ns_c[2])) < 0.0:
                all_tris.append([v0 + v_off, v2 + v_off, v1 + v_off])
                all_nrms.append([np.round(ns_c[0], 5).tolist(), np.round(ns_c[2], 5).tolist(), np.round(ns_c[1], 5).tolist()])
                all_uvs.append([uvs_c[0], uvs_c[2], uvs_c[1]])
            else:
                all_tris.append([v0 + v_off, v1 + v_off, v2 + v_off])
                all_nrms.append([np.round(ns_c[0], 5).tolist(), np.round(ns_c[1], 5).tolist(), np.round(ns_c[2], 5).tolist()])
                all_uvs.append(uvs_c)
            all_mats.append(int(lt.material_index))
        v_off += nv
        eo.to_mesh_clear()

    pw_local = np.vstack(all_pts)
    pw_world = pw_local + O_world[None, :]
    w_cm = float(pw_world[:, 0].max() - pw_world[:, 0].min())
    d_cm = float(pw_world[:, 1].max() - pw_world[:, 1].min())
    h_cm = float(pw_world[:, 2].max() - pw_world[:, 2].min())
    print(
        f"AT_CROWN_HELM_V3R2 {body:7s}: verts={len(pw_world)} tris={len(all_tris)} "
        f"W={w_cm:.2f}cm D={d_cm:.2f}cm H={h_cm:.2f}cm W/H={w_cm/h_cm:.3f} D/H={d_cm/h_cm:.3f} "
        f"Z=[{pw_world[:,2].min():.2f},{pw_world[:,2].max():.2f}]",
        flush=True,
    )

    origin, M_w2l, frame = verify_attachment_frame(body)
    pl_wear = (pw_world - origin[None, :]) @ M_w2l
    n_arr = np.asarray(all_nrms, dtype=np.float64).reshape(-1, 3)
    n_wear = n_arr @ M_w2l
    n_wear /= np.maximum(np.linalg.norm(n_wear, axis=1, keepdims=True), 1e-8)
    nrms_wear = np.round(n_wear.reshape(-1, 3, 3), 5).tolist()

    world_dict = {
        "source": f"ArcaneTemplarSet20261202/Helmet/{body}_world_v3r2",
        "positions": np.round(pw_world, 5).tolist(),
        "triangles": all_tris,
        "normals": all_nrms,
        "uv": all_uvs,
        "material_slots": SLOTS,
        "materials": MAT_REFS,
        "triangle_materials": all_mats,
    }
    wear_dict = dict(world_dict)
    wear_dict["source"] = f"ArcaneTemplarSet20261202/Helmet/{body}_wear_v3r2"
    wear_dict["positions"] = np.round(pl_wear, 5).tolist()
    wear_dict["normals"] = nrms_wear
    wear_dict["attachment_frame"] = frame

    (OUT_AUTH / f"helmet_{body}_world.json").write_text(json.dumps(world_dict, separators=(",", ":")), encoding="utf-8")
    (OUT_AUTH / f"helmet_{body}_wear.json").write_text(json.dumps(wear_dict, separators=(",", ":")), encoding="utf-8")

    if body == "Jason":
        p_min, p_max = pw_local.min(axis=0), pw_local.max(axis=0)
        p_pick = pw_local - 0.5 * (p_min + p_max)[None, :]
        p_pick[:, 2] -= p_pick[:, 2].min()
        dd = dict(world_dict)
        dd["source"] = "ArcaneTemplarSet20261202/Display/ue_arcane_templar_helmet_pickup"
        dd["positions"] = np.round(p_pick, 5).tolist()
        (OUT_DISP / "ue_arcane_templar_helmet_pickup.json").write_text(json.dumps(dd, separators=(",", ":")), encoding="utf-8")
        render_4view_preview(scene)


def render_4view_preview(scene):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("AT_HelmStudio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.28, 0.30, 0.34, 1.0)
    bg.inputs["Strength"].default_value = 0.72

    def add_area(name, loc, aim, energy, size, rgb):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = rgb
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    add_area("Key",  (0.45, -0.78, 0.62), (0.0, 0.0, 0.01), 54.0, 0.55, (1.00, 0.98, 0.95))
    add_area("Fill", (-0.65, -0.55, 0.25), (0.0, 0.0, 0.01), 22.0, 0.70, (0.85, 0.91, 1.00))
    add_area("Rim",  (0.20,  0.85, 0.45), (0.0, 0.0, 0.01), 38.0, 0.50, (0.94, 0.96, 1.00))

    cam_d = bpy.data.cameras.new("Cam")
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def shoot(loc, aim, lens, out_path, res=(512, 512)):
        scene.render.film_transparent = False
        scene.render.resolution_x, scene.render.resolution_y = res
        cam_d.lens = lens
        cam_o.location = Vector(loc)
        cam_o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)

    for tag, loc in (
        ("front", (0.00, -0.82, 0.01)),
        ("3q",    (0.42, -0.74, 0.06)),
        ("side",  (0.86,  0.00, 0.01)),
        ("rear",  (0.00,  0.84, 0.03)),
    ):
        shoot(loc, (0.0, 0.0, 0.005), 74, OUT_REV / f"at_helm_v2_{tag}.png")
    print("AT_CROWN_HELM_V2_CYCLES_4VIEW_DONE", flush=True)


def main():
    for body in ("Jason", "Kaitlin"):
        build_cathedral_crest_helm(body)


if __name__ == "__main__":
    main()
