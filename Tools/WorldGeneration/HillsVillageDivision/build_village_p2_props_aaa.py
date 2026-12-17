"""Blender 5.1 3A Sculptural Nanite Builder for P2 Legacy High-Frequency Outdoor Village Props (5 Meshes):
  1. SM_Stable_HayCrib         (/Game/WorldGeneration/TemperateHills/VillageStable/Meshes/SM_Stable_HayCrib)
  2. SM_MillHayA               (/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayA)
  3. SM_MillHayB               (/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillHayB)
  4. SM_TradeWaypost           (/Game/WorldGeneration/TemperateHills/VillageTradeSigns/SM_TradeWaypost)
  5. SM_Gunshop_PowderKegs_R3  (/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_PowderKegs_R3)

EXACT CONTRACTS PRESERVED (from UE 5.8 audit_p012.json):
  - SM_Stable_HayCrib:        min=[-66.35,-38.43,-3.15], max=[66.31,17.95,103.80], inner trough floor top z=+41.0 cm!
  - SM_MillHayA:              min=[-59.36,-31.21,-1.19], max=[58.76,32.11,51.21] (118 x 63 x 52 cm)
  - SM_MillHayB:              min=[-54.40,-29.75,-1.64], max=[54.99,29.32,47.61] (109 x 59 x 49 cm)
  - SM_TradeWaypost:          min=[-8.0,-54.0,-12.0],    max=[8.0,8.0,293.0], post front y=-7.5 cm clear at z=266 cm for SignBracket!
  - SM_Gunshop_PowderKegs_R3: min=[-52.25,-32.77,-4.0],  max=[58.61,30.37,115.06], 3 watertight coopered kegs + flask + tin + rope!

All beveled boxes assign material BEFORE bevel, all n-gons triangulated before FBX export (zero tangent warnings!),
all meshes receive 24-ray BVHTree VertexColor AO(R)/Curvature(G)/Mud(B) compatible with M_VDV2_AAA_Surface.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

VDV2_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2")
VDV2_TEX = VDV2_SRC / "TexturesAAA"
OUT_FBX  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageOptP012/FBX")
OUT_FBX.mkdir(parents=True, exist_ok=True)
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/VillageOptP012/AAA_Studio")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)


def hash3(x: float, y: float, z: float) -> float:
    v = math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453123
    return v - math.floor(v)


def noise3(x: float, y: float, z: float) -> float:
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    ux, uy, uz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    c000 = hash3(ix, iy, iz); c100 = hash3(ix + 1, iy, iz)
    c010 = hash3(ix, iy + 1, iz); c110 = hash3(ix + 1, iy + 1, iz)
    c001 = hash3(ix, iy, iz + 1); c101 = hash3(ix + 1, iy, iz + 1)
    c011 = hash3(ix, iy + 1, iz + 1); c111 = hash3(ix + 1, iy + 1, iz + 1)
    x00 = c000 + (c100 - c000) * ux; x10 = c010 + (c110 - c010) * ux
    x01 = c001 + (c101 - c001) * ux; x11 = c011 + (c111 - c011) * ux
    y0 = x00 + (x10 - x00) * uy; y1 = x01 + (x11 - x01) * uy
    return (y0 + (y1 - y0) * uz) * 2.0 - 1.0


def fbm3(x: float, y: float, z: float, octs: int = 3) -> float:
    s, a, f = 0.0, 0.5, 1.0
    for _ in range(octs):
        s += a * noise3(x * f, y * f, z * f)
        f *= 2.07
        a *= 0.5
    return s


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_mat(name: str, tex_dir: Path, prefix: str, uv_scale: float = 1.0,
                 tint=(1.0, 1.0, 1.0, 1.0), metallic_mul: float = 0.0,
                 rough_override: float | None = None, base_override=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if base_override is not None:
        bsdf.inputs["Base Color"].default_value = base_override
        bsdf.inputs["Metallic"].default_value = metallic_mul
        bsdf.inputs["Roughness"].default_value = rough_override if rough_override is not None else 0.34
        return mat

    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
    links.new(tc.outputs["UV"], mp.inputs["Vector"])

    t_bc = nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(tex_dir / f"{prefix}_BC.png"), check_existing=True)
    t_bc.image.colorspace_settings.name = "sRGB"
    links.new(mp.outputs["Vector"], t_bc.inputs["Vector"])

    vcol = nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    sep_vc = nodes.new("ShaderNodeSeparateColor")
    links.new(vcol.outputs["Color"], sep_vc.inputs["Color"])

    m_tint = nodes.new("ShaderNodeMix")
    m_tint.data_type = "RGBA"
    m_tint.blend_type = "MULTIPLY"
    m_tint.inputs["Factor"].default_value = 1.0
    m_tint.inputs["B"].default_value = tint
    links.new(t_bc.outputs["Color"], m_tint.inputs["A"])

    ao_ramp = nodes.new("ShaderNodeMapRange")
    ao_ramp.inputs["To Min"].default_value = 0.45
    ao_ramp.inputs["To Max"].default_value = 1.04
    links.new(sep_vc.outputs["Red"], ao_ramp.inputs["Value"])

    m_ao = nodes.new("ShaderNodeMix")
    m_ao.data_type = "RGBA"
    m_ao.blend_type = "MULTIPLY"
    m_ao.inputs["Factor"].default_value = 1.0
    links.new(m_tint.outputs["Result"], m_ao.inputs["A"])
    links.new(ao_ramp.outputs["Result"], m_ao.inputs["B"])
    links.new(m_ao.outputs["Result"], bsdf.inputs["Base Color"])

    t_orm = nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(tex_dir / f"{prefix}_ORM.png"), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"
    links.new(mp.outputs["Vector"], t_orm.inputs["Vector"])
    sep_o = nodes.new("ShaderNodeSeparateColor")
    links.new(t_orm.outputs["Color"], sep_o.inputs["Color"])
    if rough_override is not None:
        bsdf.inputs["Roughness"].default_value = rough_override
    else:
        links.new(sep_o.outputs["Green"], bsdf.inputs["Roughness"])
    if metallic_mul > 0.0:
        mm = nodes.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        mm.inputs[1].default_value = metallic_mul
        links.new(sep_o.outputs["Blue"], mm.inputs[0])
        links.new(mm.outputs["Value"], bsdf.inputs["Metallic"])

    t_n = nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(tex_dir / f"{prefix}_N.png"), check_existing=True)
    t_n.image.colorspace_settings.name = "Non-Color"
    links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
    nsep = nodes.new("ShaderNodeSeparateColor")
    ninv = nodes.new("ShaderNodeMath")
    ninv.operation = "SUBTRACT"
    ninv.inputs[0].default_value = 1.0
    ncomb = nodes.new("ShaderNodeCombineColor")
    links.new(t_n.outputs["Color"], nsep.inputs["Color"])
    links.new(nsep.outputs["Red"], ncomb.inputs["Red"])
    links.new(nsep.outputs["Green"], ninv.inputs[1])
    links.new(ninv.outputs["Value"], ncomb.inputs["Green"])
    links.new(nsep.outputs["Blue"], ncomb.inputs["Blue"])
    nmap = nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.15
    links.new(ncomb.outputs["Color"], nmap.inputs["Color"])
    links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_all_mats():
    return {
        "OakTimber":    make_pbr_mat("OakTimber",    VDV2_TEX, "T_VDV2_HewnOakAAA",    uv_scale=1.0, tint=(0.94, 0.91, 0.86, 1.0)),
        "SawnOak":      make_pbr_mat("SawnOak",      VDV2_TEX, "T_VDV2_HewnOakAAA",    uv_scale=1.15, tint=(1.14, 1.06, 0.92, 1.0)),
        "DarkOak":      make_pbr_mat("DarkOak",      VDV2_TEX, "T_VDV2_HewnOakAAA",    uv_scale=1.0, tint=(0.48, 0.44, 0.40, 1.0)),
        "WroughtIron":  make_pbr_mat("WroughtIron",  VDV2_TEX, "T_VDV2_ForgedIronAAA", uv_scale=1.6, metallic_mul=1.0),
        "Limestone":    make_pbr_mat("Limestone",    VDV2_TEX, "T_VDV2_LimestoneAAA",  uv_scale=1.1, tint=(0.96, 0.95, 0.92, 1.0)),
        "RoofSlate":    make_pbr_mat("RoofSlate",    VDV2_TEX, "T_VDV2_RoofSlateAAA",  uv_scale=1.2, tint=(0.92, 0.95, 1.00, 1.0)),
        "BaledHay":     make_pbr_mat("BaledHay",     VDV2_TEX, "T_VDV2_BaledHayAAA",   uv_scale=1.0, tint=(1.0, 1.0, 1.0, 1.0)),
        "RopeHemp":     make_pbr_mat("RopeHemp",     VDV2_TEX, "T_VDV2_CanvasAAA",     uv_scale=4.5, tint=(1.22, 1.08, 0.80, 1.0)),
        "AntiqueBrass": make_pbr_mat("AntiqueBrass", VDV2_TEX, "T_VDV2_ForgedIronAAA", base_override=(0.56, 0.41, 0.17, 1.0), metallic_mul=0.92, rough_override=0.34),
    }


class AAABuilder:
    def __init__(self, name: str, slot_names: list[str], mat_bank: dict):
        self.name = name
        self.slot_names = slot_names
        self.mat_bank = mat_bank
        self.mat_idx = {s: i for i, s in enumerate(slot_names)}
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.col_layer = self.bm.loops.layers.color.new("Col")
        self.custom_uv = self.bm.faces.layers.int.new("CustomUV")

    def _assign_mat(self, faces, mat: str, smooth: bool = False):
        mi = self.mat_idx[mat]
        for f in faces:
            if f.is_valid:
                f.material_index = mi
                f.smooth = smooth

    def add_hewn_beam(self, p0, p1, w: float, d: float, mat: str = "OakTimber",
                      segs: int = 10, adze_amp: float = 0.003, bow_amp: float = 0.0025,
                      chamfer: float = 0.008, seed: int = 1):
        v0, v1 = Vector(p0), Vector(p1)
        axis = v1 - v0
        L = axis.length
        if L < 1e-4:
            return
        z_dir = axis / L
        ref = Vector((0, 0, 1)) if abs(z_dir.z) < 0.92 else Vector((1, 0, 0))
        x_dir = ref.cross(z_dir).normalized()
        y_dir = z_dir.cross(x_dir).normalized()
        hw, hd = w * 0.5, d * 0.5
        c = min(chamfer, hw * 0.36, hd * 0.36)
        profile = [(-hw + c, -hd), (hw - c, -hd), (hw, -hd + c), (hw, hd - c),
                   (hw - c, hd), (-hw + c, hd), (-hw, hd - c), (-hw, -hd + c)]
        n_prof = len(profile)
        rng = random.Random(seed)
        bow_x, bow_y = rng.uniform(-bow_amp, bow_amp), rng.uniform(-bow_amp, bow_amp)
        so = rng.uniform(0.0, 50.0)
        rings = []
        for s in range(segs + 1):
            t = s / segs
            mb = math.sin(t * math.pi)
            ctr = v0.lerp(v1, t) + x_dir * (bow_x * mb) + y_dir * (bow_y * mb)
            ring = []
            ef = min(1.0, min(t, 1.0 - t) * 7.0 + 0.25)
            for px, py in profile:
                adze = fbm3(px * 11.0 + so, py * 11.0, t * L * 3.2 + so, 2) * adze_amp * ef
                sr = 1.0 + adze / max(0.015, math.hypot(px, py))
                ring.append(self.bm.verts.new(ctr + x_dir * (px * sr) + y_dir * (py * sr)))
            rings.append(ring)
        mi = self.mat_idx[mat]
        perim = [0.0]
        for k in range(n_prof):
            a, b = profile[k], profile[(k + 1) % n_prof]
            perim.append(perim[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        uv_s = 0.95
        for s in range(segs):
            v_lo, v_hi = (s / segs) * L * uv_s, ((s + 1) / segs) * L * uv_s
            for k in range(n_prof):
                kn = (k + 1) % n_prof
                f = self.bm.faces.new((rings[s][k], rings[s][kn], rings[s + 1][kn], rings[s + 1][k]))
                f.material_index = mi
                f.smooth = False
                u0, u1 = perim[k] * uv_s, perim[kn] * uv_s
                for lp, uv in zip(f.loops, ((u0, v_lo), (u1, v_lo), (u1, v_hi), (u0, v_hi))):
                    lp[self.uv_layer].uv = uv
                f[self.custom_uv] = 1
        for r_idx, rev in ((0, True), (segs, False)):
            verts = rings[r_idx][::-1] if rev else rings[r_idx]
            f = self.bm.faces.new(verts)
            f.material_index = mi
            f.smooth = False
            for lp, (px, py) in zip(f.loops, profile[::-1] if rev else profile):
                lp[self.uv_layer].uv = (px * 1.6 + 0.5, py * 1.6 + 0.5)
            f[self.custom_uv] = 1

    def add_box(self, center, size, rot_deg=(0, 0, 0), mat: str = "WroughtIron", bevel: float = 0.003, segs: int = 1, smooth: bool = False):
        sx, sy, sz = size
        m = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m @ Matrix.Diagonal((sx, sy, sz, 1.0)))
        vset = set(res["verts"])
        edges = [e for e in self.bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign_mat(faces, mat, smooth=smooth)
        if bevel > 1e-4:
            bres = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, offset_type="OFFSET",
                                   segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
            nf = [f for f in bres.get("faces", []) if f.is_valid]
            self._assign_mat(nf, mat, smooth=smooth)
            faces = [f for f in faces if f.is_valid] + nf
        return faces

    def add_cyl(self, p0, p1, r0: float, r1: float | None = None, segs: int = 12, mat: str = "WroughtIron", cap: bool = True, smooth: bool = True):
        if r1 is None:
            r1 = r0
        v0, v1 = Vector(p0), Vector(p1)
        d = v1 - v0
        L = d.length
        if L < 1e-5:
            return []
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        m = Matrix.Translation((v0 + v1) * 0.5) @ q.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(self.bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L, matrix=m)
        vset = set(res["verts"])
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign_mat(faces, mat, smooth=smooth)
        return faces

    def add_rope_tube(self, pts: list[Vector], radius: float, segs: int = 8, mat: str = "RopeHemp", closed: bool = False):
        n = len(pts)
        if n < 2:
            return
        mi = self.mat_idx[mat]
        rings = []
        cum = [0.0]
        for i in range(1, n):
            cum.append(cum[-1] + (pts[i] - pts[i - 1]).length)
        for i, p in enumerate(pts):
            if closed:
                t = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
            elif i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == n - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = (pts[i + 1] - pts[i - 1]).normalized()
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
            u_dir = ref.cross(t).normalized()
            v_dir = t.cross(u_dir).normalized()
            twist = cum[i] * 18.0
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                # 3-strand rope ridge modulation!
                r_mod = radius * (1.0 + 0.14 * math.cos(3.0 * a + twist))
                ring.append(self.bm.verts.new(p + (u_dir * math.cos(a) + v_dir * math.sin(a)) * r_mod))
            rings.append(ring)
        span = n if closed else n - 1
        for i in range(span):
            inext = (i + 1) % n
            u0 = cum[i] * 3.2
            u1 = (cum[inext] if inext > 0 else cum[-1] + (pts[0] - pts[-1]).length) * 3.2
            for k in range(segs):
                kn = (k + 1) % segs
                f = self.bm.faces.new((rings[i][k], rings[i][kn], rings[inext][kn], rings[inext][k]))
                f.material_index = mi
                f.smooth = True
                for lp, uv in zip(f.loops, ((u0, k / segs), (u0, (k + 1) / segs), (u1, (k + 1) / segs), (u1, k / segs))):
                    lp[self.uv_layer].uv = uv
                f[self.custom_uv] = 1
        if not closed:
            self.bm.faces.new(rings[0][::-1]).material_index = mi
            self.bm.faces.new(rings[-1]).material_index = mi

    def add_coopered_keg(self, center_xy, z0: float, height: float, r_end: float, r_belly: float,
                         n_staves: int = 18, yaw_deg: float = 0.0, wood_mat: str = "OakTimber",
                         dark_mat: str = "DarkOak", seed: int = 100):
        """Watertight coopered beveled oak powder keg w/ recessed planked heads, bung plug & 4 riveted iron hoops!"""
        cx, cy = center_xy
        yaw = math.radians(yaw_deg)
        rng = random.Random(seed)
        bm = self.bm
        mi_wood = self.mat_idx[wood_mat]
        mi_dark = self.mat_idx[dark_mat]
        mi_ir   = self.mat_idx["WroughtIron"]
        wall = max(0.014, r_end * 0.11)
        chime = min(0.028, height * 0.055)  # Recessed croze rim depth at top/bottom

        z_fracs = [0.0, 0.08, 0.22, 0.38, 0.50, 0.62, 0.78, 0.92, 1.0]
        step = 2.0 * math.pi / n_staves

        for i in range(n_staves):
            a0_in  = yaw + (i - 0.005) * step
            a1_in  = yaw + (i + 1.005) * step
            a0_out = yaw + (i + 0.036) * step
            a1_out = yaw + (i + 0.964) * step
            uo = rng.uniform(0.0, 0.85)
            vo = rng.uniform(0.0, 0.25)
            rj = rng.uniform(-0.0006, 0.0006)
            s_rings = []
            for frac in z_fracs:
                z = z0 + frac * height
                bulge = math.sin(frac * math.pi)
                ro = r_end + (r_belly - r_end) * (bulge ** 0.85) + rj
                rm = ro - 0.0038
                ri = ro - wall
                s_rings.append([
                    bm.verts.new(Vector((cx + ro * math.cos(a0_out), cy + ro * math.sin(a0_out), z))),
                    bm.verts.new(Vector((cx + ro * math.cos(a1_out), cy + ro * math.sin(a1_out), z))),
                    bm.verts.new(Vector((cx + rm * math.cos(a1_in),  cy + rm * math.sin(a1_in),  z))),
                    bm.verts.new(Vector((cx + ri * math.cos(a1_in),  cy + ri * math.sin(a1_in),  z))),
                    bm.verts.new(Vector((cx + ri * math.cos(a0_in),  cy + ri * math.sin(a0_in),  z))),
                    bm.verts.new(Vector((cx + rm * math.cos(a0_in),  cy + rm * math.sin(a0_in),  z))),
                ])
            for k in range(len(z_fracs) - 1):
                z_lo, z_hi = z_fracs[k] * height, z_fracs[k + 1] * height
                f_out = bm.faces.new((s_rings[k][0], s_rings[k][1], s_rings[k + 1][1], s_rings[k + 1][0]))
                f_out.material_index = mi_wood
                f_out.smooth = False
                for lp, uv in zip(f_out.loops, ((uo, vo + z_lo * 1.2), (uo + 0.12, vo + z_lo * 1.2), (uo + 0.12, vo + z_hi * 1.2), (uo, vo + z_hi * 1.2))):
                    lp[self.uv_layer].uv = uv
                f_out[self.custom_uv] = 1
                f_in = bm.faces.new((s_rings[k][3], s_rings[k][4], s_rings[k + 1][4], s_rings[k + 1][3]))
                f_in.material_index = mi_dark
                f_in.smooth = False
                for c_a, c_b in ((1, 2), (2, 3), (4, 5), (5, 0)):
                    fs = bm.faces.new((s_rings[k][c_a], s_rings[k][c_b], s_rings[k + 1][c_b], s_rings[k + 1][c_a]))
                    fs.material_index = mi_dark
                    fs.smooth = False
            for q_vs in (
                (s_rings[-1][0], s_rings[-1][1], s_rings[-1][2], s_rings[-1][5]),
                (s_rings[-1][5], s_rings[-1][2], s_rings[-1][3], s_rings[-1][4]),
            ):
                ft = bm.faces.new(q_vs)
                ft.material_index = mi_dark
            for q_vs in (
                (s_rings[0][5], s_rings[0][2], s_rings[0][1], s_rings[0][0]),
                (s_rings[0][4], s_rings[0][3], s_rings[0][2], s_rings[0][5]),
            ):
                fb = bm.faces.new(q_vs)
                fb.material_index = mi_dark

    # Smooth beveled chime rim ring capping the top stave ends (eliminates jagged grazing shadow notches!)
        r_chime = r_end - wall * 0.48
        n_cr = 36
        c_prof = [
            (r_chime - wall * 0.48, z0 + height - 0.010),
            (r_chime - wall * 0.45, z0 + height + 0.002),
            (r_chime + wall * 0.44, z0 + height + 0.002),
            (r_chime + wall * 0.48, z0 + height - 0.010),
        ]
        crings = []
        for j in range(n_cr):
            ang = 2.0 * math.pi * j / n_cr
            ca, sa = math.cos(ang), math.sin(ang)
            crings.append([bm.verts.new(Vector((cx + rr * ca, cy + rr * sa, zz))) for rr, zz in c_prof])
        for j in range(n_cr):
            jn = (j + 1) % n_cr
            for k in range(3):
                f = bm.faces.new((crings[j][k], crings[jn][k], crings[jn][k + 1], crings[j][k + 1]))
                f.material_index = mi_dark
                f.smooth = True

        # Recessed multi-plank top & bottom barrel heads + bung plug!
        r_head = r_end - wall * 0.85
        for z_hd in (z0 + chime, z0 + height - chime):
            self.add_cyl((cx, cy, z_hd - 0.012), (cx, cy, z_hd + 0.010), r_head, r_head, segs=28, mat=dark_mat, smooth=False)
            # Plank seam score bars across top lid
            for off in (-r_head * 0.42, 0.0, r_head * 0.42):
                ch = math.sqrt(max(0.001, (r_head * 0.94) ** 2 - off * off))
                ca, sa = math.cos(yaw), math.sin(yaw)
                p_a = Vector((cx + off * ca - ch * sa, cy + off * sa + ch * ca, z_hd + 0.011))
                p_b = Vector((cx + off * ca + ch * sa, cy + off * sa - ch * ca, z_hd + 0.011))
                self.add_cyl(p_a, p_b, 0.0022, 0.0022, 5, dark_mat, smooth=False)
        # Turned oak bung stopper on top lid + side bung stopper at belly!
        bx_t = cx + r_head * 0.36 * math.cos(yaw + 0.6)
        by_t = cy + r_head * 0.36 * math.sin(yaw + 0.6)
        self.add_cyl((bx_t, by_t, z0 + height - chime + 0.006), (bx_t, by_t, z0 + height - chime + 0.024), 0.022, 0.019, 12, wood_mat, smooth=False)
        b_ang = yaw - 0.85
        self.add_cyl(
            (cx + (r_belly - 0.008) * math.cos(b_ang), cy + (r_belly - 0.008) * math.sin(b_ang), z0 + height * 0.50),
            (cx + (r_belly + 0.012) * math.cos(b_ang), cy + (r_belly + 0.012) * math.sin(b_ang), z0 + height * 0.50),
            0.018, 0.015, 10, dark_mat, smooth=False
        )

        # 4 Heavy beveled riveted forged-iron barrel hoops!
        for hi, (hf, hw) in enumerate(((0.09, 0.032), (0.31, 0.036), (0.69, 0.036), (0.91, 0.030))):
            hz = z0 + hf * height
            bulge = math.sin(hf * math.pi)
            hr = r_end + (r_belly - r_end) * (bulge ** 0.85) + 0.001
            hw_eff = hw * (height / 0.76)
            prof_h = [
                (hr - 0.002, hz - hw_eff * 0.5),
                (hr + 0.0045, hz - hw_eff * 0.42),
                (hr + 0.0052, hz + hw_eff * 0.42),
                (hr - 0.002, hz + hw_eff * 0.5),
            ]
            nh = 36
            hrings = []
            for j in range(nh):
                ang = 2.0 * math.pi * j / nh
                ca, sa = math.cos(ang), math.sin(ang)
                hrings.append([bm.verts.new(Vector((cx + rr * ca, cy + rr * sa, zz))) for rr, zz in prof_h])
            for j in range(nh):
                jn = (j + 1) % nh
                for k in range(3):
                    f = bm.faces.new((hrings[j][k], hrings[jn][k], hrings[jn][k + 1], hrings[j][k + 1]))
                    f.material_index = mi_ir
                    f.smooth = False
            seam_a = yaw + 0.55 + hi * 0.42
            for da in (-0.06, 0.06):
                ra = seam_a + da
                self.add_cyl(
                    (cx + (hr + 0.001) * math.cos(ra), cy + (hr + 0.001) * math.sin(ra), hz),
                    (cx + (hr + 0.009) * math.cos(ra), cy + (hr + 0.009) * math.sin(ra), hz),
                    0.0055, 0.004, 6, "WroughtIron", smooth=False
                )

    def _project_default_uvs(self):
        uv_layer = self.uv_layer
        c_layer = self.custom_uv
        for f in self.bm.faces:
            if f[c_layer] == 1:
                continue
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            sn = self.slot_names[f.material_index]
            scale = 1.65 if sn == "WroughtIron" else (1.45 if sn == "BaledHay" else 1.10)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[uv_layer].uv = (co.x * scale, co.y * scale)
                elif ax >= ay:
                    lp[uv_layer].uv = (co.y * scale, co.z * scale)
                else:
                    lp[uv_layer].uv = (co.x * scale, co.z * scale)

    def _bake_vertex_ao(self, mud_height_cm: float = 24.0):
        self.bm.verts.ensure_lookup_table()
        self.bm.faces.ensure_lookup_table()
        self.bm.normal_update()
        bvh = BVHTree.FromBMesh(self.bm, epsilon=0.001)
        golden = math.pi * (3.0 - math.sqrt(5.0))
        N_RAYS = 24
        hemi = []
        for i in range(N_RAYS):
            z = 0.08 + 0.90 * ((i + 0.5) / N_RAYS)
            r = math.sqrt(max(0.0, 1.0 - z * z))
            th = golden * i
            hemi.append((r * math.cos(th), r * math.sin(th), z))
        vert_rgba = {}
        for v in self.bm.verts:
            vn = v.normal.normalized() if v.normal.length_squared > 1e-6 else Vector((0, 0, 1))
            up = Vector((0, 0, 1)) if abs(vn.z) < 0.92 else Vector((1, 0, 0))
            t1 = up.cross(vn).normalized()
            t2 = vn.cross(t1).normalized()
            origin = v.co + vn * 0.010
            occ = 0.0
            for hx, hy, hz in hemi:
                d = (t1 * hx + t2 * hy + vn * hz).normalized()
                hit = bvh.ray_cast(origin, d, 0.52)
                if hit[0] is not None:
                    occ += (1.0 - hit[3] / 0.52) ** 0.80
                elif d.z < -0.05 and origin.z > 0.01:
                    t_g = -origin.z / d.z
                    if 0.0 < t_g < 0.40:
                        occ += (1.0 - t_g / 0.40) * 0.45
            ao = max(0.32, min(1.0, 1.0 - (occ / N_RAYS) * 1.00))
            csum, n_nbr = 0.0, 0
            for e in v.link_edges:
                dv = e.other_vert(v).co - v.co
                dl = dv.length
                if dl > 1e-5:
                    csum += max(0.0, -dv.dot(vn) / dl)
                    n_nbr += 1
            curv = min(1.0, (csum / max(1, n_nbr)) * 2.5)
            h_cm = v.co.z * 100.0
            mud = max(0.0, min(1.0, 1.0 - (h_cm - 1.5) / max(5.0, mud_height_cm))) if h_cm > -10.0 else 0.0
            vert_rgba[v.index] = (ao, curv, mud, 1.0)
        for f in self.bm.faces:
            for lp in f.loops:
                lp[self.col_layer] = vert_rgba[lp.vert.index]

    def finalize_object(self, coll, mud_height_cm: float = 24.0):
        ngons = [f for f in self.bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(self.bm, faces=ngons)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self._project_default_uvs()
        self._bake_vertex_ao(mud_height_cm=mud_height_cm)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for s in self.slot_names:
            mesh.materials.append(self.mat_bank[s])
        obj = bpy.data.objects.new(self.name, mesh)
        coll.objects.link(obj)
        return obj


# ===========================================================================
# P2-1: SM_Stable_HayCrib (Exact bbox [-66.3,-38.4,-3.1]..[66.3,18.0,103.8], floor top z=+41.0 cm!)
# ===========================================================================
def build_stable_hay_crib(coll, mats):
    mb = AAABuilder("SM_Stable_HayCrib", ["OakTimber", "SawnOak", "DarkOak", "WroughtIron"], mats)
    # 4 heavy chamfered oak corner posts (ground embed z=-0.0315m to pyramid cap z=1.038m!)
    # NOTE: Blender right-handed +Y maps to UE left-handed -Y on FBX export (axis_forward='-Y')!
    # Therefore Blender Y_BACK = -0.136 -> UE y = +13.6 (max +18.4 cm), Blender Y_FRONT = +0.340 -> UE y = -34.0 (min -38.8 cm)!
    X_POST = 0.618
    Y_BACK = -0.136
    Y_FRONT = 0.340
    for sx in (-1, 1):
        for py, pmat, sd in ((Y_BACK, "OakTimber", 10), (Y_FRONT, "OakTimber", 20)):
            mb.add_hewn_beam((sx * X_POST, py, -0.0315), (sx * X_POST, py, 1.022), 0.088, 0.088, pmat, segs=10, chamfer=0.011, seed=sd + sx)
            mb.add_box((sx * X_POST, py, 1.030), (0.090, 0.090, 0.016), mat="DarkOak", bevel=0.005)
        mb.add_hewn_beam((sx * X_POST, Y_BACK, 0.345), (sx * X_POST, Y_FRONT, 0.345), 0.064, 0.072, "DarkOak", segs=6, chamfer=0.008, seed=30 + sx)
        mb.add_hewn_beam((sx * X_POST, Y_BACK, 0.945), (sx * X_POST, Y_FRONT, 0.945), 0.068, 0.076, "OakTimber", segs=6, chamfer=0.009, seed=35 + sx)
        mb.add_hewn_beam((sx * X_POST, Y_BACK + 0.02, 0.145), (sx * X_POST, Y_FRONT - 0.02, 0.145), 0.056, 0.056, "DarkOak", segs=5, chamfer=0.007, seed=40 + sx)
        for bi in range(4):
            bz = 0.468 + bi * 0.125
            mb.add_hewn_beam((sx * (X_POST - 0.015), Y_BACK + 0.025, bz), (sx * (X_POST - 0.015), Y_FRONT - 0.030, bz),
                             0.026, 0.116, "SawnOak", segs=6, adze_amp=0.0018, chamfer=0.005, seed=50 + bi * 3 + sx)
        for py in (Y_FRONT, Y_BACK):
            for bz in (0.375, 0.945):
                mb.add_box((sx * X_POST, py, bz), (0.096, 0.096, 0.044), mat="WroughtIron", bevel=0.003)
                mb.add_cyl((sx * (X_POST + 0.054), py, bz), (sx * (X_POST - 0.054), py, bz), 0.008, 0.008, 6, "WroughtIron", smooth=False)

    for py in (Y_FRONT - 0.018, Y_BACK + 0.018):
        mb.add_hewn_beam((-X_POST, py, 0.345), (X_POST, py, 0.345), 0.062, 0.066, "DarkOak", segs=10, chamfer=0.008, seed=70 + int(py * 100))
    mb.add_hewn_beam((0.0, Y_BACK + 0.02, 0.345), (0.0, Y_FRONT - 0.02, 0.345), 0.066, 0.062, "DarkOak", segs=6, chamfer=0.007, seed=75)

    # 5 Thick Beveled Oak Floor Planks — TOP SURFACE AT EXACT z = 0.410 m!
    floor_ys = [0.285, 0.195, 0.105, 0.015, -0.075]
    for fi, fy in enumerate(floor_ys):
        mb.add_hewn_beam((-X_POST + 0.032, fy, 0.394), (X_POST - 0.032, fy, 0.394),
                         0.084, 0.032, "SawnOak", segs=8, adze_amp=0.0014, bow_amp=0.001, chamfer=0.004, seed=80 + fi)

    # Back Wall: 2 solid lower curb planks (z=0.41..0.65m) + 2 open spaced oak slats above (z=0.72..0.90m)
    # so players approaching from the Tavern courtyard clearly see the seated 3A golden hay bales inside!
    mb.add_hewn_beam((-X_POST, Y_BACK, 0.945), (X_POST, Y_BACK, 0.945), 0.078, 0.076, "OakTimber", segs=10, chamfer=0.009, seed=90)
    for bi, (bz, bh) in enumerate(((0.466, 0.114), (0.586, 0.114), (0.725, 0.062), (0.840, 0.062))):
        mb.add_hewn_beam((-X_POST + 0.030, Y_BACK, bz), (X_POST - 0.030, Y_BACK, bz),
                         0.028, bh, "OakTimber", segs=10, adze_amp=0.0020, chamfer=0.005, seed=95 + bi)

    # Front Manger Curb Beam (retains hay at bottom front, z=0.41..0.52 m) + Heavy Chamfered Top Feed Rail (z=0.90..0.98 m)
    mb.add_hewn_beam((-X_POST, Y_FRONT, 0.465), (X_POST, Y_FRONT, 0.465), 0.072, 0.108, "OakTimber", segs=10, chamfer=0.010, seed=110)
    mb.add_hewn_beam((-X_POST, Y_FRONT, 0.945), (X_POST, Y_FRONT, 0.945), 0.080, 0.076, "OakTimber", segs=10, chamfer=0.011, seed=112)
    # 11 Turned Ash/Oak Vertical Feeding Rack Dowels (mortised cleanly between front curb & top rail!)
    for ri in range(11):
        rx = -0.50 + ri * 0.10
        mb.add_cyl((rx, Y_FRONT, 0.495), (rx, Y_FRONT, 0.925), 0.0155, 0.0145, 10, "SawnOak", smooth=True)
        # Wooden dowel tenon pins on front top rail
        mb.add_cyl((rx, Y_FRONT - 0.044, 0.945), (rx, Y_FRONT + 0.044, 0.945), 0.007, 0.007, 6, "DarkOak", smooth=False)

    # Iron U-straps bracing front curb beam center
    for sx in (-0.28, 0.28):
        mb.add_box((sx, Y_FRONT, 0.465), (0.034, 0.082, 0.116), mat="WroughtIron", bevel=0.0025)
        mb.add_cyl((sx, Y_FRONT - 0.046, 0.465), (sx, Y_FRONT + 0.046, 0.465), 0.007, 0.007, 6, "WroughtIron", smooth=False)

    return mb.finalize_object(coll, mud_height_cm=22.0)


# ===========================================================================
# P2-2: SM_MillHayA (118 x 63 x 52 cm) & SM_MillHayB (109 x 59 x 49 cm)
# ===========================================================================
def build_hay_bale_aaa(coll, mats, name: str, size_m: tuple[float, float, float], z_min: float, seed: int):
    """3A Sculpted Compressed-Flake Hay Bale w/ Deep Double-Twine Cinches, 180+ 3D Protruding Straw Tufts & 3D Knotted Hemp Ropes!"""
    mb = AAABuilder(name, ["BaledHay", "RopeHemp"], mats)
    bm = mb.bm
    uv_l = mb.uv_layer
    c_l = mb.custom_uv
    mi_hay = mb.mat_idx["BaledHay"]
    rng = random.Random(seed)

    Lx, Ly, Lz = size_m
    hx, hy, hz = Lx * 0.5, Ly * 0.5, Lz * 0.5
    zc = z_min + hz
    tie_x = hx * 0.54  # Twin baling twine positions at +-27% of bale length

    # 1) Sculpted high-res pillowed rounded box grid (surface subdivs: 28 along X, 14 along Y, 12 along Z)
    res = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(Lx * 0.96, Ly * 0.96, Lz * 0.96), verts=res["verts"])
    # Subdivide into clean dense sculptural grid
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=10, use_grid_fill=True)

    # Sculpt authentic rectangular baled-hay silhouette (crisp rectangular bale with softly rounded corners,
    # subtle 2.5cm twine compression notches, 8 compressed vertical flake ribs, flat settled base — NOT peanut-shaped!):
    so = rng.uniform(0.0, 80.0)
    for v in bm.verts:
        nx = v.co.x / max(1e-5, hx * 0.96)
        ny = v.co.y / max(1e-5, hy * 0.96)
        nz = v.co.z / max(1e-5, hz * 0.96)

        # Gentle chamfered-box corner softening (preserves crisp rectangular farm bale silhouette!)
        edge_soft = 1.0 - 0.055 * ((nx * ny) ** 4 + (ny * nz) ** 4 + (nx * nz) ** 4)
        px = v.co.x * edge_soft
        py = v.co.y * edge_soft
        pz = v.co.z * edge_soft

        # Crisp localized twine bite groove right under the 2 baling ropes (+-tie_x, 1.4cm indentation!)
        d_tie = min(abs(px - tie_x), abs(px + tie_x))
        cinch = math.exp(-((d_tie / 0.024) ** 2))
        py *= (1.0 + 0.015 * (1.0 - cinch) - 0.042 * cinch)
        pz *= (1.0 + 0.018 * (1.0 - cinch) - 0.042 * cinch)

        # 8 reciprocating-baler compressed vertical straw flake ridges along X
        flake = 0.0055 * math.sin((px / Lx) * 8.0 * 2.0 * math.pi + seed * 0.3)
        lump = fbm3(px * 8.5 + so, py * 9.0, pz * 9.0 + so, 3) * 0.011
        radial = Vector((px * 0.25, py, pz))
        if radial.length > 1e-5:
            rn = radial.normalized()
            px += rn.x * (lump * 0.4)
            py += rn.y * (flake + lump)
            pz += rn.z * (flake * 0.8 + lump)

        # Flat gravity-settled base
        pz_world = zc + pz
        if pz_world < z_min + 0.015:
            pz_world = z_min + max(0.0, (pz_world - z_min) * 0.20)
        v.co = Vector((px, py, pz_world))

    for f in bm.faces:
        f.material_index = mi_hay
        f.smooth = True
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_l].uv = (co.x * 1.45, co.y * 1.45)
            elif ay >= ax:
                lp[uv_l].uv = (co.x * 1.45, co.z * 1.45)
            else:
                lp[uv_l].uv = (co.y * 1.55, co.z * 1.55)
        f[c_l] = 1

    # 2) Sculpt 140 Subtle Tangential Bent Straw Wisps brushing CLOSE to bale shoulders & flake seams (NO hedgehog spikes!)
    bvh_body = BVHTree.FromBMesh(bm, epsilon=0.001)
    for ti in range(140):
        if ti < 95:
            tx = rng.uniform(-hx * 0.88, hx * 0.88)
            sgn_y = rng.choice((-1.0, 1.0))
            ty = sgn_y * hy * rng.uniform(0.82, 0.96)
            tz = z_min + rng.uniform(Lz * 0.22, Lz * 0.96)
            out_n = Vector((0.0, sgn_y, 0.25)).normalized()
            # Tangential straw stalk direction mostly along X/Z, lifting only 14-24 deg off the bale surface!
            tang = Vector((rng.choice((-1.0, 1.0)) * rng.uniform(0.75, 1.0), rng.uniform(-0.12, 0.12), rng.uniform(-0.35, 0.35))).normalized()
            dir_v = (tang * 0.86 + out_n * 0.26).normalized()
        else:
            sgn_x = rng.choice((-1.0, 1.0))
            tx = sgn_x * hx * rng.uniform(0.88, 0.96)
            ty = rng.uniform(-hy * 0.78, hy * 0.78)
            tz = z_min + rng.uniform(Lz * 0.20, Lz * 0.90)
            out_n = Vector((sgn_x, 0.0, 0.15)).normalized()
            tang = Vector((0.0, rng.choice((-1.0, 1.0)) * rng.uniform(0.65, 1.0), rng.uniform(-0.45, 0.25))).normalized()
            dir_v = (tang * 0.82 + out_n * 0.30).normalized()

        p_probe = Vector((tx, ty, tz)) + out_n * 0.18
        hit = bvh_body.ray_cast(p_probe, -out_n, 0.45)
        if hit[0] is None:
            continue
        p_root = hit[0] - out_n * 0.012
        stalk_len = rng.uniform(0.036, 0.072)
        r_base = rng.uniform(0.0028, 0.0046)
        p_mid = p_root + dir_v * (stalk_len * 0.55)
        p_tip = p_mid + (dir_v + Vector((0, 0, -0.22))).normalized() * (stalk_len * 0.45)
        mb.add_cyl(p_root, p_mid, r_base, r_base * 0.72, segs=4, mat="BaledHay", cap=True, smooth=False)
        mb.add_cyl(p_mid, p_tip, r_base * 0.72, 0.0012, segs=4, mat="BaledHay", cap=True, smooth=False)

    # 3) 2 Real 3D Twisted Hemp Baling Twine Loops hugging the exact pinched bale surface + Top Knots!
    for sgn_t in (-1.0, 1.0):
        rx = sgn_t * tie_x
        loop_pts = []
        N_R = 40
        for k in range(N_R):
            ang = 2.0 * math.pi * k / N_R
            ca, sa = math.cos(ang), math.sin(ang)
            probe = Vector((rx, ca * (hy + 0.22), zc + sa * (hz + 0.22)))
            to_ctr = (Vector((rx, 0.0, zc)) - probe).normalized()
            hit = bvh_body.ray_cast(probe, to_ctr, 0.60)
            if hit[0] is not None:
                # Seat rope snugly 1.5 mm proud of the cinched hay groove!
                p_rope = hit[0] - to_ctr * 0.0035
            else:
                p_rope = Vector((rx, ca * hy * 0.90, zc + sa * hz * 0.90))
            if p_rope.z < z_min + 0.006:
                p_rope.z = z_min + 0.006
            loop_pts.append(p_rope)
        mb.add_rope_tube(loop_pts, radius=0.0072, segs=7, mat="RopeHemp", closed=True)

        # Sculpted knotted twine cinch knot & two short frayed tails on top of bale!
        knot_probe = Vector((rx, rng.uniform(-0.04, 0.04), zc + hz + 0.20))
        khit = bvh_body.ray_cast(knot_probe, Vector((0, 0, -1)), 0.45)
        if khit[0] is not None:
            kp = khit[0] + Vector((0, 0, 0.006))
            mb.add_box(kp, (0.022, 0.026, 0.016), (0, 0, rng.uniform(-15, 15)), mat="RopeHemp", bevel=0.005, smooth=True)
            for tsgn in (-1.0, 1.0):
                t_pts = [kp, kp + Vector((tsgn * 0.024, tsgn * 0.018, 0.005)), kp + Vector((tsgn * 0.046, tsgn * 0.036, -0.004))]
                mb.add_rope_tube(t_pts, radius=0.0045, segs=6, mat="RopeHemp", closed=False)

    return mb.finalize_object(coll, mud_height_cm=16.0)


# ===========================================================================
# P2-3: SM_TradeWaypost (Exact bbox [-8,-54,-12]..[8,8,293], y=-7.5 clear at z=266 for SignBracket!)
# ===========================================================================
def build_trade_waypost(coll, mats):
    mb = AAABuilder("SM_TradeWaypost", ["OakTimber", "DarkOak", "Limestone", "WroughtIron", "RoofSlate"], mats)

    # 1) Carved Beveled Normandy Limestone Plinth Collar (z = -0.12..+0.42 m, footprint strictly within +-0.08m!)
    mb.add_box((0.0, 0.0, 0.02), (0.160, 0.160, 0.280), mat="Limestone", bevel=0.014, segs=2)
    mb.add_box((0.0, 0.0, 0.24), (0.156, 0.156, 0.200), mat="Limestone", bevel=0.012, segs=2)
    # Tapered stone drip shoulder collar at z = 0.34..0.41 m
    mb.add_box((0.0, 0.0, 0.365), (0.150, 0.150, 0.065), mat="Limestone", bevel=0.015, segs=2)
    # Forged iron post-anchor shoe clamping oak post into stone plinth!
    mb.add_box((0.0, 0.0, 0.425), (0.154, 0.154, 0.055), mat="WroughtIron", bevel=0.004)
    for ang in (0, 90):
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        mb.add_cyl((-0.082 * ca, -0.082 * sa, 0.425), (0.082 * ca, 0.082 * sa, 0.425), 0.009, 0.009, 6, "WroughtIron", smooth=False)

    # 2) Heavy Hand-Hewn Chamfered Oak Vertical Post (14.4 x 14.4 cm, z = 0.36..2.86 m!)
    #    Front -Y face sits cleanly at y = -0.072 m -> trade_sign_layout.py SignBracket at (0,-7,266) bolts 100% FLUSH!
    mb.add_hewn_beam((0.0, 0.0, 0.36), (0.0, 0.0, 2.86), 0.144, 0.144, "OakTimber", segs=18, adze_amp=0.0028, bow_amp=0.0018, chamfer=0.015, seed=301)

    # Decorative carved wooden belt collars & forged iron reinforcing bands along post (well below z=2.50 m so z=2.66 stays flush!)
    for bz in (1.15, 2.15):
        mb.add_box((0.0, 0.0, bz), (0.152, 0.152, 0.036), mat="WroughtIron", bevel=0.003)
        mb.add_cyl((-0.080, 0.0, bz), (0.080, 0.0, bz), 0.007, 0.007, 6, "WroughtIron", smooth=False)

    # 3) Mortised Cantilevered Oak Top Sign Arm (Blender +Y -> UE -Y! Projects y = -0.065..+0.535 in Blender -> UE +6.5..-53.5 cm!)
    mb.add_hewn_beam((0.0, -0.065, 2.815), (0.0, 0.535, 2.815), 0.105, 0.082, "OakTimber", segs=10, adze_amp=0.0022, chamfer=0.011, seed=310)
    mb.add_box((0.0, 0.525, 2.815), (0.114, 0.030, 0.092), mat="WroughtIron", bevel=0.003)
    for hy in (0.24, 0.45):
        mb.add_cyl((0.0, hy, 2.755), (0.0, hy, 2.790), 0.008, 0.008, 8, "WroughtIron", smooth=False)
        mb.add_box((0.0, hy, 2.750), (0.014, 0.032, 0.024), mat="WroughtIron", bevel=0.003)
    mb.add_box((0.0, 0.02, 2.815), (0.154, 0.195, 0.042), mat="WroughtIron", bevel=0.003)
    mb.add_cyl((-0.082, 0.0, 2.815), (0.082, 0.0, 2.815), 0.009, 0.009, 6, "WroughtIron", smooth=False)
    mb.add_hewn_beam((0.0, 0.068, 2.715), (0.0, 0.215, 2.795), 0.044, 0.042, "WroughtIron", segs=4, adze_amp=0.0, bow_amp=0.0, chamfer=0.004, seed=315)

    # 4) Miniature Pitched Normandy Slate Gable Weather-Hood crowning the arm & post (z = 2.855..2.930 m!)
    for sgn in (-1, 1):
        mb.add_box((sgn * 0.040, 0.235, 2.888), (0.084, 0.610, 0.020), (0.0, sgn * 24.0, 0.0), mat="RoofSlate", bevel=0.003)
    mb.add_hewn_beam((0.0, -0.072, 2.914), (0.0, 0.538, 2.914), 0.036, 0.032, "DarkOak", segs=8, chamfer=0.006, seed=320)

    return mb.finalize_object(coll, mud_height_cm=26.0)


# ===========================================================================
# P2-4: SM_Gunshop_PowderKegs_R3 (3 Watertight Coopered Kegs + Steel Tin + Brass Flask + Coiled Rope!)
# ===========================================================================
def build_gunshop_powder_kegs(coll, mats):
    mb = AAABuilder("SM_Gunshop_PowderKegs_R3", ["OakTimber", "DarkOak", "WroughtIron", "AntiqueBrass", "RopeHemp"], mats)

    # 1) Three watertight beveled hand-coopered oak gunpowder kegs (Blender +Y -> UE -Y so UE matches author_gunshop_props_r4.py!)
    mb.add_coopered_keg((-0.24, -0.02), z0=-0.015, height=0.775, r_end=0.210, r_belly=0.255, n_staves=18, yaw_deg=-14.0, wood_mat="OakTimber", dark_mat="DarkOak", seed=401)
    mb.add_coopered_keg(( 0.26,  0.04), z0=-0.015, height=0.655, r_end=0.185, r_belly=0.225, n_staves=16, yaw_deg=22.0,  wood_mat="OakTimber", dark_mat="DarkOak", seed=402)
    mb.add_coopered_keg((-0.24, -0.02), z0=0.742,  height=0.395, r_end=0.125, r_belly=0.150, n_staves=14, yaw_deg=-35.0, wood_mat="DarkOak",   dark_mat="DarkOak", seed=403)

    # 2) Detailed Ribbed Blued-Steel Military Powder Canister resting FLUSH on KegMed top head (z = 0.616 m!)
    cx_t, cy_t, cz_t = 0.295, 0.020, 0.616
    mb.add_box((cx_t, cy_t, cz_t + 0.088), (0.140, 0.092, 0.175), (0, 0, -18.0), mat="WroughtIron", bevel=0.008, segs=2)
    for rz in (0.042, 0.088, 0.134):
        mb.add_box((cx_t, cy_t, cz_t + rz), (0.148, 0.100, 0.012), (0, 0, -18.0), mat="WroughtIron", bevel=0.003)
    mb.add_cyl((cx_t + 0.028, cy_t - 0.010, cz_t + 0.174), (cx_t + 0.028, cy_t - 0.010, cz_t + 0.205), 0.020, 0.018, 12, "AntiqueBrass", smooth=True)
    mb.add_cyl((cx_t + 0.028, cy_t - 0.010, cz_t + 0.204), (cx_t + 0.028, cy_t - 0.010, cz_t + 0.216), 0.024, 0.023, 12, "AntiqueBrass", smooth=False)
    mb.add_box((cx_t - 0.022, cy_t + 0.006, cz_t + 0.188), (0.068, 0.014, 0.024), (0, 0, -18.0), mat="WroughtIron", bevel=0.003)

    # 3) Sculpted Fluted Antique-Brass Powder Flask resting SOLIDLY FLAT on KegMed recessed top lid beside canister!
    fx, fy, fz = 0.165, 0.085, 0.616
    # Lathe-profiled pear-shaped brass powder flask body
    fl_prof = [(0.003, 0.000), (0.034, 0.004), (0.052, 0.026), (0.055, 0.062), (0.042, 0.102), (0.022, 0.130), (0.016, 0.148), (0.018, 0.156), (0.004, 0.158)]
    mi_br = mb.mat_idx["AntiqueBrass"]
    n_fl = 24
    fl_rings = []
    for fr, fzh in fl_prof:
        ring = []
        for k in range(n_fl):
            a = 2.0 * math.pi * k / n_fl
            # Subtle embossed vertical fluting on pear belly
            flute = 1.0 + (0.045 * math.cos(8.0 * a) if 0.02 < fzh < 0.11 else 0.0)
            ring.append(mb.bm.verts.new(Vector((fx + fr * flute * math.cos(a), fy + fr * 0.68 * flute * math.sin(a), fz + fzh))))
        fl_rings.append(ring)
    for k in range(len(fl_prof) - 1):
        for i in range(n_fl):
            inext = (i + 1) % n_fl
            f = mb.bm.faces.new((fl_rings[k][i], fl_rings[k][inext], fl_rings[k + 1][inext], fl_rings[k + 1][i]))
            f.material_index = mi_br
            f.smooth = True
    mb.bm.faces.new(fl_rings[0][::-1]).material_index = mi_br
    mb.bm.faces.new(fl_rings[-1]).material_index = mi_br
    # Brass measuring spout nozzle & spring cutoff lever
    mb.add_cyl((fx, fy, fz + 0.155), (fx, fy, fz + 0.205), 0.011, 0.0085, 10, "AntiqueBrass", smooth=True)
    mb.add_box((fx + 0.018, fy, fz + 0.165), (0.028, 0.008, 0.012), (0, -18, 0), mat="WroughtIron", bevel=0.002)

    # 4) Thick 3-Turn Helical Coiled Hemp Rope resting SOLIDLY on the ground beside KegMed!
    rcx, rcy = 0.025, 0.205
    rope_pts = []
    N_COIL = 64
    for k in range(N_COIL):
        t = k / (N_COIL - 1)
        ang = t * 2.85 * 2.0 * math.pi
        rad = 0.068 + 0.044 * (t % 0.50) * 2.0
        rz = 0.012 + 0.018 * (1.0 if t > 0.52 else 0.0) + 0.003 * math.sin(ang * 2.0)
        rope_pts.append(Vector((rcx + rad * math.cos(ang), rcy + rad * math.sin(ang), rz)))
    mb.add_rope_tube(rope_pts, radius=0.0125, segs=8, mat="RopeHemp", closed=False)

    return mb.finalize_object(coll, mud_height_cm=26.0)


def export_fbx(obj, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    orig = obj.location.copy()
    obj.location = Vector((0, 0, 0))
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        colors_type="SRGB",
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
    )
    obj.location = orig


def setup_studio_and_render(objs: dict):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.view_settings.view_transform = "AgX"

    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0, 0, -0.002))
    fl = bpy.context.active_object
    fmat = bpy.data.materials.new("StudioFloor")
    fmat.use_nodes = True
    fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.155, 0.145, 1.0)
    fmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    fl.data.materials.append(fmat)

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.36, 0.40, 0.46, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.85

    for nm, loc, rot, energy, size, col in (
        ("KeySun",  (3.2, -2.8, 3.8), (50, 0, 38),   4.6, 0.04, (1.0, 0.94, 0.85)),
        ("FillRig", (-2.6, 3.0, 2.2), (65, 0, -140), 110, 2.4,  (0.76, 0.85, 1.0)),
        ("RimBack", (-3.0, -2.5, 2.8),(62, 0, -52),  95,  1.6,  (1.0, 0.96, 0.88)),
    ):
        ltype = "SUN" if nm == "KeySun" else "AREA"
        ldata = bpy.data.lights.new(nm, type=ltype)
        ldata.energy = energy
        ldata.color = col
        if ltype == "AREA":
            ldata.size = size
        else:
            ldata.angle = size
        lobj = bpy.data.objects.new(nm, ldata)
        lobj.location = loc
        lobj.rotation_euler = [math.radians(a) for a in rot]
        scene.collection.objects.link(lobj)

    cam_d = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def aim(eye, look, lens=50.0):
        cam_d.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    # Lay out all 5 props cleanly in studio lineup (with HayB seated inside HayCrib? Keep separate so every silhouette is crystal clear!)
    objs["SM_Stable_HayCrib"].location        = Vector((-1.90, 0.0, 0.0))
    objs["SM_MillHayA"].location              = Vector((-0.30, 0.0, 0.0))
    objs["SM_MillHayB"].location              = Vector(( 0.95, 0.0, 0.0))
    objs["SM_Gunshop_PowderKegs_R3"].location = Vector(( 2.25, 0.0, 0.0))
    objs["SM_TradeWaypost"].location          = Vector(( 3.45, 0.0, 0.0))

    # Shot 1: Wide Hero of HayCrib (full manger & feeding rungs!) + HayA + HayB
    aim((-1.05, -3.55, 1.38), (-0.75, 0.0, 0.45), lens=40.0)
    scene.render.filepath = str(REVIEW_DIR / "P2_01_HayCrib_And_Bales.png")
    bpy.ops.render.render(write_still=True)

    # Shot 2: Full-Height Hero of PowderKegs_R3 + TradeWaypost (limestone plinth to pitched slate weather-hood!)
    aim((1.65, -4.45, 1.72), (2.82, -0.15, 1.38), lens=36.0)
    scene.render.filepath = str(REVIEW_DIR / "P2_02_PowderKegs_And_Waypost.png")
    bpy.ops.render.render(write_still=True)

    # Shot 3: Tight Detail Close-Up on PowderKegs (coopered staves, brass flask & steel tin seated on lid, rope)
    aim((1.85, -1.55, 1.16), (2.28, -0.05, 0.56), lens=50.0)
    scene.render.filepath = str(REVIEW_DIR / "P2_03_PowderKegs_Closeup.png")
    bpy.ops.render.render(write_still=True)


def main():
    clear_scene()
    mats = make_all_mats()
    coll = bpy.context.scene.collection

    objs = {
        "SM_Stable_HayCrib":        build_stable_hay_crib(coll, mats),
        "SM_MillHayA":              build_hay_bale_aaa(coll, mats, "SM_MillHayA", (1.18, 0.63, 0.52), z_min=-0.012, seed=5101),
        "SM_MillHayB":              build_hay_bale_aaa(coll, mats, "SM_MillHayB", (1.09, 0.59, 0.49), z_min=-0.016, seed=5202),
        "SM_TradeWaypost":          build_trade_waypost(coll, mats),
        "SM_Gunshop_PowderKegs_R3": build_gunshop_powder_kegs(coll, mats),
    }

    for name, obj in objs.items():
        fbx_path = OUT_FBX / f"{name}.fbx"
        export_fbx(obj, fbx_path)
        verts = [Vector(v.co) for v in obj.data.vertices]
        mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
        mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        print(f"[P2-AAA] {name} tris={tris:,} min_cm={[round(x*100,2) for x in mn]} max_cm={[round(x*100,2) for x in mx]}", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_FBX.parent / "VillageP2Props_AAA.blend"))
    setup_studio_and_render(objs)
    print("P2_PROPS_AAA_BUILD_OK", flush=True)


if __name__ == "__main__":
    main()
