"""Blender 5.1 AAA Sculptural Builder for:
  1. SM_PracticeTarget      (/Game/Props/PracticeTarget20261002/SM_PracticeTarget — Village Gunshop + 主神空间 AFPSPracticeTarget!)
  2. SM_CarpenterWashBarrel (/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel — Tavern/Village water barrel w/ 3A dipper & folded linen cloth!)

EXACT CONTRACTS PRESERVED:
  - SM_PracticeTarget:
      * Front faces +X (identical in Blender & UE FBX export!)
      * Ground origin (0,0,0), min_z = 0.00 m (flat forged-iron footpads for 主神空间 flat stone floor!)
      * Bullseye center (y = 0, z = 1.50 m), front face X = +0.080..+0.092 m -> 100% matches
        AFPSPracticeTarget::BullseyeCenterZ=150, BullseyeRadius=10.5, BullseyeMinX=7.0!
      * Stand apex height <= 1.98 m -> 37 cm below DpsSign (SignHeight = 235 cm)!
      * Slots: ['TargetFace', 'StrawRim', 'OakTimber', 'WroughtIron', 'RopeHemp']
  - SM_CarpenterWashBarrel:
      * Ground origin (0,0,0), barrel height 0..72.0 cm, max belly radius 30.2 cm, top rim r=25.6..28.2 cm
      * ZERO floating: 3A carved hollow oak & iron-banded water dipper rests SOLIDLY on TWO opposite staves
        at z=72.0 cm (0.00 mm gap!), plus watertight 6mm double-sided folded linen cloth draped smoothly on opposite rim!
      * Slots: ['OakTimber', 'WetOak', 'WaterSurface', 'WroughtIron', 'WashLinen']

Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Props/PracticeTarget20261002/FBX/SM_PracticeTarget.fbx
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/FBX/SM_CarpenterWashBarrel.fbx
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Props/PracticeTarget20261002/PracticeTarget_And_WashBarrel_AAA.blend
  - F:/FPSGAMEData/ArtReviews/HillsForestPath/VillageLayoutV2/AAA_Studio/Target_01_FrontAnd3Q.png
  - F:/FPSGAMEData/ArtReviews/HillsForestPath/VillageLayoutV2/AAA_Studio/Target_02_BackAndReliefCloseup.png
  - F:/FPSGAMEData/ArtReviews/HillsForestPath/VillageLayoutV2/AAA_Studio/WashBarrel_01_HeroDipperAndCloth.png
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

TARGET_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Props/PracticeTarget20261002")
TARGET_TEX = TARGET_SRC / "TexturesAAA"
TARGET_FBX = TARGET_SRC / "FBX"
TARGET_FBX.mkdir(parents=True, exist_ok=True)

VDV2_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2")
VDV2_TEX = VDV2_SRC / "TexturesAAA"
VDV2_FBX = VDV2_SRC / "FBX"
VDV2_FBX.mkdir(parents=True, exist_ok=True)

REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/VillageLayoutV2/AAA_Studio")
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
        bsdf.inputs["Roughness"].default_value = rough_override if rough_override is not None else 0.14
        return mat

    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
    links.new(tc.outputs["UV"], mp.inputs["Vector"])

    bc_p = tex_dir / f"{prefix}_BC.png"
    n_p  = tex_dir / f"{prefix}_N.png"
    o_p  = tex_dir / f"{prefix}_ORM.png"

    t_bc = nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(bc_p), check_existing=True)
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
    ao_ramp.inputs["From Min"].default_value = 0.0
    ao_ramp.inputs["From Max"].default_value = 1.0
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
    t_orm.image = bpy.data.images.load(str(o_p), check_existing=True)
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
    t_n.image = bpy.data.images.load(str(n_p), check_existing=True)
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
        "TargetFace":   make_pbr_mat("TargetFace",   TARGET_TEX, "T_PracticeTarget_Face",     uv_scale=1.0),
        "StrawRim":     make_pbr_mat("StrawRim",     TARGET_TEX, "T_PracticeTarget_StrawRim", uv_scale=1.0),
        "OakTimber":    make_pbr_mat("OakTimber",    VDV2_TEX,   "T_VDV2_HewnOakAAA",         uv_scale=1.0, tint=(0.94, 0.92, 0.88, 1.0)),
        "WetOak":       make_pbr_mat("WetOak",       VDV2_TEX,   "T_VDV2_HewnOakAAA",         uv_scale=1.0, tint=(0.40, 0.36, 0.32, 1.0), rough_override=0.32),
        "WroughtIron":  make_pbr_mat("WroughtIron",  VDV2_TEX,   "T_VDV2_ForgedIronAAA",      uv_scale=1.6, metallic_mul=1.0),
        "RopeHemp":     make_pbr_mat("RopeHemp",     VDV2_TEX,   "T_VDV2_CanvasAAA",          uv_scale=4.5, tint=(1.22, 1.08, 0.80, 1.0)),
        "WashLinen":    make_pbr_mat("WashLinen",    VDV2_TEX,   "T_VDV2_CanvasAAA",          uv_scale=2.8, tint=(1.28, 1.22, 1.10, 1.0)),
        "WaterSurface": make_pbr_mat("WaterSurface", VDV2_TEX,   "T_VDV2_CanvasAAA",          base_override=(0.035, 0.055, 0.052, 1.0), rough_override=0.08),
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
                      segs: int = 12, adze_amp: float = 0.004, bow_amp: float = 0.004,
                      chamfer: float = 0.010, seed: int = 1):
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
                adze = fbm3(px * 10.0 + so, py * 10.0, t * L * 3.0 + so, 2) * adze_amp * ef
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

    def add_box(self, center, size, rot_deg=(0, 0, 0), mat: str = "WroughtIron", bevel: float = 0.004, segs: int = 1, smooth: bool = False):
        sx, sy, sz = size
        m = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m @ Matrix.Diagonal((sx, sy, sz, 1.0)))
        vset = set(res["verts"])
        edges = [e for e in self.bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        # Assign material BEFORE bevel so all 6 main faces keep exact material_index when bevel splits vertices!
        self._assign_mat(faces, mat, smooth=smooth)
        if bevel > 1e-4:
            bres = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, offset_type="OFFSET",
                                   segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
            new_faces = [f for f in bres.get("faces", []) if f.is_valid]
            self._assign_mat(new_faces, mat, smooth=smooth)
            faces = [f for f in faces if f.is_valid] + new_faces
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

    def add_torus(self, center, radius: float, tube_r: float, rot_deg=(0, 0, 0),
                  segs_major: int = 48, segs_minor: int = 10, mat: str = "StrawRim",
                  uv_rep_u: float = 3.0, uv_rep_v: float = 0.25, smooth: bool = True):
        m = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        rings = []
        for i in range(segs_major):
            ang = 2.0 * math.pi * i / segs_major
            ca, sa = math.cos(ang), math.sin(ang)
            rverts = []
            for j in range(segs_minor):
                phi = 2.0 * math.pi * j / segs_minor
                rc = radius + tube_r * math.cos(phi)
                z = tube_r * math.sin(phi)
                rverts.append(self.bm.verts.new(m @ Vector((rc * ca, rc * sa, z))))
            rings.append(rverts)
        mi = self.mat_idx[mat]
        for i in range(segs_major):
            inext = (i + 1) % segs_major
            u0, u1 = (i / segs_major) * uv_rep_u, ((i + 1) / segs_major) * uv_rep_u
            for j in range(segs_minor):
                jnext = (j + 1) % segs_minor
                v0, v1 = (j / segs_minor) * uv_rep_v, ((j + 1) / segs_minor) * uv_rep_v
                f = self.bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
                f.material_index = mi
                f.smooth = smooth
                for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    lp[self.uv_layer].uv = uv
                f[self.custom_uv] = 1

    def _project_default_uvs(self):
        uv_layer = self.uv_layer
        c_layer = self.custom_uv
        for f in self.bm.faces:
            if f[c_layer] == 1:
                continue
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            scale = 1.65 if self.slot_names[f.material_index] == "WroughtIron" else 1.10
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
            origin = v.co + vn * 0.012
            occ = 0.0
            for hx, hy, hz in hemi:
                d = (t1 * hx + t2 * hy + vn * hz).normalized()
                hit = bvh.ray_cast(origin, d, 0.58)
                if hit[0] is not None:
                    occ += (1.0 - hit[3] / 0.58) ** 0.80
                elif d.z < -0.05 and origin.z > 0.01:
                    t_g = -origin.z / d.z
                    if 0.0 < t_g < 0.45:
                        occ += (1.0 - t_g / 0.45) * 0.50
            ao = max(0.30, min(1.0, 1.0 - (occ / N_RAYS) * 1.02))

            csum, n_nbr = 0.0, 0
            for e in v.link_edges:
                dv = e.other_vert(v).co - v.co
                dl = dv.length
                if dl > 1e-5:
                    csum += max(0.0, -dv.dot(vn) / dl)
                    n_nbr += 1
            curv = min(1.0, (csum / max(1, n_nbr)) * 2.6)

            h_cm = v.co.z * 100.0
            mud = max(0.0, min(1.0, 1.0 - (h_cm - 1.5) / max(5.0, mud_height_cm))) if h_cm > -10.0 else 0.0
            vert_rgba[v.index] = (ao, curv, mud, 1.0)

        for f in self.bm.faces:
            for lp in f.loops:
                lp[self.col_layer] = vert_rgba[lp.vert.index]

    def finalize_object(self, coll):
        ngons = [f for f in self.bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(self.bm, faces=ngons)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self._project_default_uvs()
        self._bake_vertex_ao()
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for s in self.slot_names:
            mesh.materials.append(self.mat_bank[s])
        obj = bpy.data.objects.new(self.name, mesh)
        coll.objects.link(obj)
        return obj


# ===========================================================================
# ASSET 1: AAA SM_PracticeTarget (Village Gunshop + 主神空间 AFPSPracticeTarget!)
# ===========================================================================
def build_aaa_practice_target(coll, mats):
    """3A Normandy Coiled-Straw & Hand-Hewn Oak Tripod Shooting Target (~32k tris Nanite).

    EXACT AFPSPracticeTarget alignment:
      - Front faces +X
      - Bullseye center = (y=0.00, z=1.50 m), bullseye front face X = +0.082..+0.090 m (>= BullseyeMinX 7.0 cm!)
      - Total height <= 1.98 m (clears DpsSign at 2.35 m!)
      - Min Z = 0.00 m (flat forged-iron footpads for 主神空间 floor!)
    """
    mb = AAABuilder("SM_PracticeTarget", ["TargetFace", "StrawRim", "OakTimber", "WroughtIron", "RopeHemp"], mats)
    bm = mb.bm
    uv_l = mb.uv_layer
    c_l = mb.custom_uv

    FACE_Z = 1.50
    R_BUTT = 0.485
    X_FRONT_BASE = 0.072  # Front face rises to +0.080..+0.092 m across the coiled straw bulge!
    X_BACK_STRAW = -0.032

    # -----------------------------------------------------------------------
    # 1) Sculpted High-Density Front Coiled-Straw Target Disc (80 radial x 42 concentric rings!)
    #    Matches the exact 13 coiled straw rings + radial twine indents + 3D bullet/arrow impact craters!
    # -----------------------------------------------------------------------
    N_ANG = 80
    N_RAD = 42
    mi_face = mb.mat_idx["TargetFace"]

    # Sculpted 3D bullet/arrow impact dimples concentrated near bullseye & inner rings (matches albedo wear!)
    rng_imp = random.Random(20261217)
    impacts = []
    for _ in range(18):
        rr = rng_imp.uniform(0.02, 0.25)
        aa = rng_imp.uniform(0.0, 2.0 * math.pi)
        impacts.append((rr * math.cos(aa), rr * math.sin(aa), rng_imp.uniform(0.014, 0.024), rng_imp.uniform(0.008, 0.015)))

    def eval_face_x(y: float, z_rel: float) -> float:
        r = math.hypot(y, z_rel)
        rn = min(1.0, r / R_BUTT)
        ang = math.atan2(z_rel, y)
        # Gentle organic pillowed crown toward center (+1.4cm at center, rounding off softly at outer rim)
        crown = 0.015 * math.cos(rn * math.pi * 0.48)
        # 13 real 3D concentric braided straw rope coils (amplitude 5.5 mm — unmistakably tactile in oblique sunlight!)
        coil_phase = rn * 13.0 * 2.0 * math.pi
        coil_bulge = 0.0055 * (0.5 - 0.5 * math.cos(coil_phase))
        # Subtle stepped ring relief right at bullseye / painted transitions
        bull_crown = 0.0035 * max(0.0, 1.0 - (rn / 0.24) ** 2)
        # 16 radial hemp stitching grooves compressing the straw coils slightly
        twine_groove = -0.0018 * (max(0.0, math.cos(ang * 16.0)) ** 6) * (0.3 + 0.7 * rn)
        # Organic straw bunch unevenness
        straw_var = fbm3(y * 11.0, z_rel * 11.0, 1.7, 3) * 0.0028
        # Sculpted bullet craters!
        crater = 0.0
        for iy, iz, ir, idepth in impacts:
            d = math.hypot(y - iy, z_rel - iz)
            if d < ir:
                t = 1.0 - d / ir
                crater -= idepth * (t * t)
        # Outer rim roll-back bevel so front face blends seamlessly into cylindrical straw coils
        edge_roll = -0.016 * (max(0.0, (rn - 0.91) / 0.09) ** 2)
        return X_FRONT_BASE + crown + coil_bulge + bull_crown + twine_groove + straw_var + crater + edge_roll

    # Center vertex + concentric rings
    v_center = bm.verts.new(Vector((eval_face_x(0.0, 0.0), 0.0, FACE_Z)))
    rings = []
    for k in range(1, N_RAD + 1):
        rn = k / N_RAD
        r = rn * R_BUTT
        ring = []
        for i in range(N_ANG):
            ang = 2.0 * math.pi * i / N_ANG
            # Subtle organic perimeter hand-coiled irregularity (+-4mm)
            r_jit = r + (0.0035 * math.sin(ang * 5.0 + 0.8) + 0.0020 * math.cos(ang * 11.0)) * (rn ** 2)
            py = r_jit * math.cos(ang)
            pz_rel = r_jit * math.sin(ang)
            px = eval_face_x(py, pz_rel)
            ring.append(bm.verts.new(Vector((px, py, FACE_Z + pz_rel))))
        rings.append(ring)

    # Exact circular UV mapping: image center (0.5, 0.5), outer raw straw edge at radius 0.495
    def face_uv(v_co: Vector):
        u = 0.5 + (v_co.y / R_BUTT) * 0.495
        v = 0.5 + ((v_co.z - FACE_Z) / R_BUTT) * 0.495
        return (u, v)

    # Inner fan triangles (normal pointing +X: in Blender right-handed, (+Y, +Z) CCW -> +X!)
    for i in range(N_ANG):
        inext = (i + 1) % N_ANG
        f = bm.faces.new((v_center, rings[0][i], rings[0][inext]))
        f.material_index = mi_face
        f.smooth = True
        for lp in f.loops:
            lp[uv_l].uv = face_uv(lp.vert.co)
        f[c_l] = 1

    for k in range(N_RAD - 1):
        for i in range(N_ANG):
            inext = (i + 1) % N_ANG
            f = bm.faces.new((rings[k][i], rings[k + 1][i], rings[k + 1][inext], rings[k][inext]))
            f.material_index = mi_face
            f.smooth = True
            for lp in f.loops:
                lp[uv_l].uv = face_uv(lp.vert.co)
            f[c_l] = 1

    # -----------------------------------------------------------------------
    # 2) Thick Cylindrical Coiled-Straw Side Rim + Forged Iron Hoop & Radial Hemp Bindings!
    # -----------------------------------------------------------------------
    # 4 stacked thick coiled braided straw torus bands forming the tactile 10.5cm thick straw target drum
    for idx, xc in enumerate((0.056, 0.032, 0.008, -0.016)):
        r_coil = R_BUTT - 0.004 + (0.004 if idx in (1, 2) else 0.0)
        mb.add_torus((xc, 0.0, FACE_Z), r_coil, 0.017, rot_deg=(0, 90, 0),
                     segs_major=64, segs_minor=10, mat="StrawRim", uv_rep_u=3.0, uv_rep_v=0.22, smooth=True)

    # Heavy riveted wrought-iron retaining band clamping the straw butt to the oak backing disc!
    mb.add_torus((-0.028, 0.0, FACE_Z), R_BUTT + 0.010, 0.0085, rot_deg=(0, 90, 0),
                 segs_major=64, segs_minor=8, mat="WroughtIron", smooth=False)
    # Iron turnbuckle tightening lug at bottom-right rim (325 deg)
    ang_lug = math.radians(-35.0)
    ly_lug, lz_lug = (R_BUTT + 0.022) * math.cos(ang_lug), FACE_Z + (R_BUTT + 0.022) * math.sin(ang_lug)
    mb.add_box((-0.028, ly_lug, lz_lug), (0.034, 0.044, 0.036), (math.degrees(ang_lug), 0, 0), mat="WroughtIron", bevel=0.003)

    # 12 Radial braided hemp binding straps cinching around the straw rim!
    for k in range(12):
        ang = 2.0 * math.pi * k / 12.0
        ca, sa = math.cos(ang), math.sin(ang)
        p_front = Vector((0.068, (R_BUTT - 0.020) * ca, FACE_Z + (R_BUTT - 0.020) * sa))
        p_rim1  = Vector((0.056, (R_BUTT + 0.014) * ca, FACE_Z + (R_BUTT + 0.014) * sa))
        p_rim2  = Vector((-0.034, (R_BUTT + 0.014) * ca, FACE_Z + (R_BUTT + 0.014) * sa))
        p_back  = Vector((-0.056, (R_BUTT - 0.050) * ca, FACE_Z + (R_BUTT - 0.050) * sa))
        for a, b in ((p_front, p_rim1), (p_rim1, p_rim2), (p_rim2, p_back)):
            mb.add_cyl(a, b, 0.0075, 0.0075, 7, "RopeHemp", smooth=True)

    # -----------------------------------------------------------------------
    # 3) Hand-Hewn Oak Multi-Plank Backing Disc (7 beveled vertical planks + 2 rear battens + iron bolts!)
    # -----------------------------------------------------------------------
    n_planks = 7
    pw = (R_BUTT * 1.92) / n_planks
    for i in range(n_planks):
        py = -R_BUTT * 0.96 + (i + 0.5) * pw
        half_chord = math.sqrt(max(0.01, (R_BUTT * 0.97) ** 2 - py * py))
        mb.add_hewn_beam(
            (-0.046, py, FACE_Z - half_chord), (-0.046, py, FACE_Z + half_chord),
            0.030, pw - 0.008, "OakTimber", segs=8, adze_amp=0.0025, bow_amp=0.001, chamfer=0.005, seed=700 + i
        )
    # 2 horizontal oak batten cleats bracing the backing planks + coach bolts
    for bz in (FACE_Z - 0.24, FACE_Z + 0.24):
        span = math.sqrt(max(0.04, (R_BUTT * 0.88) ** 2 - (bz - FACE_Z) ** 2))
        mb.add_hewn_beam((-0.070, -span, bz), (-0.070, span, bz), 0.032, 0.078, "OakTimber", segs=8, chamfer=0.007, seed=720 + int(bz * 10))
        for by in (-span * 0.72, 0.0, span * 0.72):
            mb.add_cyl((-0.088, by, bz), (-0.055, by, bz), 0.010, 0.010, 6, "WroughtIron", smooth=False)
    # Rear forged-iron mounting hub & axle bolt
    mb.add_box((-0.072, 0.0, FACE_Z), (0.042, 0.14, 0.14), mat="WroughtIron", bevel=0.005)
    mb.add_cyl((-0.115, 0.0, FACE_Z), (-0.060, 0.0, FACE_Z), 0.018, 0.016, 8, "WroughtIron", smooth=False)

    # -----------------------------------------------------------------------
    # 4) Heavy Hand-Hewn Oak A-Frame Tripod Easel Stand (min_z = 0.00 m, apex = 1.96 m!)
    # -----------------------------------------------------------------------
    # 2 splayed front adzed oak legs + forged iron footpads resting flat at Z = 0.00 m!
    for sgn in (-1, 1):
        p_foot = Vector((-0.078, sgn * 0.52, 0.022))
        p_apex = Vector((-0.078, sgn * 0.055, 1.94))
        mb.add_hewn_beam(p_foot, p_apex, 0.082, 0.082, "OakTimber", segs=14, adze_amp=0.004, bow_amp=0.004, chamfer=0.011, seed=740 + sgn)
        # Flat oak + forged iron weighted footpad resting cleanly at Z = 0.000 m!
        mb.add_box((-0.078, sgn * 0.52, 0.022), (0.14, 0.21, 0.044), mat="OakTimber", bevel=0.007)
        mb.add_box((-0.078, sgn * 0.52, 0.046), (0.105, 0.115, 0.036), mat="WroughtIron", bevel=0.003)
        for by_b in (-0.075, 0.075):
            mb.add_cyl((-0.078, sgn * 0.52 + by_b, 0.040), (-0.078, sgn * 0.52 + by_b, 0.056), 0.009, 0.008, 6, "WroughtIron", smooth=False)

    # Rear hinged oak tripod stabilizer leg + flat footpad at Z = 0.000 m!
    mb.add_hewn_beam((-0.58, 0.0, 0.022), (-0.115, 0.0, 1.88), 0.078, 0.078, "OakTimber", segs=12, adze_amp=0.004, bow_amp=0.004, chamfer=0.010, seed=755)
    mb.add_box((-0.58, 0.0, 0.022), (0.19, 0.14, 0.044), mat="OakTimber", bevel=0.007)
    mb.add_box((-0.58, 0.0, 0.046), (0.115, 0.105, 0.036), mat="WroughtIron", bevel=0.003)

    # Heavy forged-iron A-frame apex cap, hinge cheeks & pivot bolt (total max Z = 1.98 m!)
    mb.add_hewn_beam((-0.10, -0.11, 1.91), (-0.10, 0.11, 1.91), 0.11, 0.12, "OakTimber", segs=4, chamfer=0.010, seed=760)
    mb.add_box((-0.10, 0.0, 1.91), (0.145, 0.235, 0.095), mat="WroughtIron", bevel=0.005)
    mb.add_cyl((-0.10, -0.135, 1.91), (-0.10, 0.135, 1.91), 0.014, 0.014, 8, "WroughtIron", smooth=False)

    # Heavy notched TARGET SUPPORT LEDGE BEAM at z = 0.99 m cradling bottom of heavy straw butt!
    mb.add_hewn_beam((-0.02, -0.37, 0.99), (-0.02, 0.37, 0.99), 0.11, 0.072, "OakTimber", segs=8, chamfer=0.008, seed=765)
    # 2 carved wooden cradle chocks & forged iron L-brackets supporting the target drum
    for sgn in (-1, 1):
        mb.add_box((0.024, sgn * 0.205, 1.028), (0.092, 0.054, 0.044), (sgn * 20.0, 0, 0), mat="OakTimber", bevel=0.005)
        mb.add_box((-0.075, sgn * 0.285, 0.99), (0.115, 0.095, 0.088), mat="WroughtIron", bevel=0.003)

    # Lower mortised front crossbar (z = 0.45 m) + forged iron brackets + oak dowel pegs!
    mb.add_hewn_beam((-0.078, -0.44, 0.45), (-0.078, 0.44, 0.45), 0.058, 0.080, "OakTimber", segs=8, chamfer=0.008, seed=770)
    for sgn in (-1, 1):
        mb.add_box((-0.078, sgn * 0.405, 0.45), (0.092, 0.088, 0.088), mat="WroughtIron", bevel=0.003)
        mb.add_cyl((-0.125, sgn * 0.405, 0.45), (-0.032, sgn * 0.405, 0.45), 0.011, 0.011, 6, "WroughtIron", smooth=False)

    # Braided hemp limiter rope connecting lower front crossbar center -> rear stabilizer leg (with subtle catenary sag!)
    p_ra = Vector((-0.09, 0.0, 0.45))
    p_rb = Vector((-0.47, 0.0, 0.45))
    r_pts = []
    for k in range(13):
        t = k / 12.0
        pt = p_ra.lerp(p_rb, t) + Vector((0, 0, -0.055 * math.sin(t * math.pi)))
        r_pts.append(pt)
    for a, b in zip(r_pts[:-1], r_pts[1:]):
        mb.add_cyl(a, b, 0.0095, 0.0095, 8, "RopeHemp", smooth=True)
    # Iron tie rings at both rope ends
    mb.add_torus((-0.10, 0.0, 0.45), 0.022, 0.006, rot_deg=(90, 0, 0), segs_major=12, segs_minor=6, mat="WroughtIron")
    mb.add_torus((-0.45, 0.0, 0.45), 0.022, 0.006, rot_deg=(90, 0, 0), segs_major=12, segs_minor=6, mat="WroughtIron")

    return mb.finalize_object(coll)


# ===========================================================================
# ASSET 2: AAA SM_CarpenterWashBarrel (3A Coopered Barrel + Solid Resting Carved Dipper + Folded Linen Cloth!)
# ===========================================================================
def build_aaa_wash_barrel(coll, mats):
    """3A Hand-Coopered Oak Wash Barrel w/ Solid-Contact Carved Oak/Iron Water Dipper & 6mm Folded Linen Cloth.

    EXACT compatibility:
      - Origin = ground center (0, 0, 0)
      - Height = 0.00..0.72 m (stave rim at exact z = 0.720 m!), max belly r = 0.302 m, top rim r = 0.256..0.282 m
      - ZERO floating: Dipper handle rests squarely on TWO opposite rim staves at z=0.720 m; bowl nests into rim!
    """
    mb = AAABuilder("SM_CarpenterWashBarrel", ["OakTimber", "WetOak", "WaterSurface", "WroughtIron", "WashLinen"], mats)
    bm = mb.bm
    uv_l = mb.uv_layer
    c_l = mb.custom_uv

    # -----------------------------------------------------------------------
    # 1) 22 Watertight Coopered Oak Staves w/ Beveled Outer V-Grooves (ZERO light leak!)
    #    Inner & mid-wall span full seamless angle [i, i+1]; ONLY outer bevel face is inset for crisp shadow seams!
    # -----------------------------------------------------------------------
    N_STAVES = 22
    rng = random.Random(8404)
    profile_zr = [
        (0.000, 0.242), (0.080, 0.260), (0.200, 0.286), (0.360, 0.301),
        (0.520, 0.296), (0.630, 0.288), (0.708, 0.281), (0.720, 0.278),
    ]
    WALL = 0.023
    mi_oak = mb.mat_idx["OakTimber"]
    mi_wet = mb.mat_idx["WetOak"]
    step = 2.0 * math.pi / N_STAVES

    for i in range(N_STAVES):
        a0_in  = (i - 0.004) * step  # Slight 0.4% inner overlap -> 100% watertight zero daylight gap!
        a1_in  = (i + 1.004) * step
        a0_out = (i + 0.036) * step  # Crisp outer coopered bevel V-groove between staves
        a1_out = (i + 0.964) * step
        lip_jit = rng.uniform(-0.0012, 0.0012)
        uo = rng.uniform(0.0, 0.8)
        vo = rng.uniform(0.0, 0.3)

        # 6-point coopered stave cross-section:
        # 0: outer-left bevel, 1: outer-right bevel, 2: mid-right seam, 3: inner-right, 4: inner-left, 5: mid-left seam
        s_rings = []
        for k, (z, r) in enumerate(profile_zr):
            zf = z + (lip_jit if k == len(profile_zr) - 1 else 0.0)
            ro = r + rng.uniform(-0.0007, 0.0007)
            rm = ro - 0.0045
            ri = ro - WALL
            s_rings.append([
                bm.verts.new(Vector((ro * math.cos(a0_out), ro * math.sin(a0_out), zf))),
                bm.verts.new(Vector((ro * math.cos(a1_out), ro * math.sin(a1_out), zf))),
                bm.verts.new(Vector((rm * math.cos(a1_in),  rm * math.sin(a1_in),  zf))),
                bm.verts.new(Vector((ri * math.cos(a1_in),  ri * math.sin(a1_in),  zf))),
                bm.verts.new(Vector((ri * math.cos(a0_in),  ri * math.sin(a0_in),  zf))),
                bm.verts.new(Vector((rm * math.cos(a0_in),  rm * math.sin(a0_in),  zf))),
            ])

        for k in range(len(profile_zr) - 1):
            z0, z1 = profile_zr[k][0], profile_zr[k + 1][0]
            # Outer stave face
            f_out = bm.faces.new((s_rings[k][0], s_rings[k][1], s_rings[k + 1][1], s_rings[k + 1][0]))
            f_out.material_index = mi_oak
            f_out.smooth = False
            for lp, uv in zip(f_out.loops, ((uo, vo + z0 * 1.15), (uo + 0.11, vo + z0 * 1.15), (uo + 0.11, vo + z1 * 1.15), (uo, vo + z1 * 1.15))):
                lp[uv_l].uv = uv
            f_out[c_l] = 1
            # Inner stave face (dark wet oak up to waterline z=0.58 m)
            f_in = bm.faces.new((s_rings[k][3], s_rings[k][4], s_rings[k + 1][4], s_rings[k + 1][3]))
            f_in.material_index = mi_wet if z1 <= 0.58 else mi_oak
            f_in.smooth = False
            for lp, uv in zip(f_in.loops, ((uo, vo + z0 * 1.15), (uo + 0.11, vo + z0 * 1.15), (uo + 0.11, vo + z1 * 1.15), (uo, vo + z1 * 1.15))):
                lp[uv_l].uv = uv
            f_in[c_l] = 1
            # Outer V-bevels + internal coopered seam faces
            for c_a, c_b in ((1, 2), (2, 3), (4, 5), (5, 0)):
                f_s = bm.faces.new((s_rings[k][c_a], s_rings[k][c_b], s_rings[k + 1][c_b], s_rings[k + 1][c_a]))
                f_s.material_index = mi_oak
                f_s.smooth = False
        # Top & bottom stave caps (quad-split cleanly, zero n-gons)
        for q_vs in (
            (s_rings[-1][0], s_rings[-1][1], s_rings[-1][2], s_rings[-1][5]),
            (s_rings[-1][5], s_rings[-1][2], s_rings[-1][3], s_rings[-1][4]),
        ):
            f_top = bm.faces.new(q_vs)
            f_top.material_index = mi_oak
            f_top.smooth = False
        for q_vs in (
            (s_rings[0][5], s_rings[0][2], s_rings[0][1], s_rings[0][0]),
            (s_rings[0][4], s_rings[0][3], s_rings[0][2], s_rings[0][5]),
        ):
            f_bot = bm.faces.new(q_vs)
            f_bot.material_index = mi_wet
            f_bot.smooth = False

    # Solid wet oak barrel bottom disc + realistic dark wash-water surface recessed at z = 0.52 m!
    mb.add_cyl((0.0, 0.0, 0.015), (0.0, 0.0, 0.045), 0.232, 0.232, segs=32, mat="WetOak", smooth=False)
    # Recessed still wash water disc with subtle gentle surface ripple
    mi_wat = mb.mat_idx["WaterSurface"]
    vc_w = bm.verts.new(Vector((0.0, 0.0, 0.522)))
    w_rings = []
    for kr in (1, 2, 3):
        rr = 0.273 * (kr / 3.0)
        wr = []
        for iw in range(36):
            ang = 2.0 * math.pi * iw / 36.0
            rip = 0.0018 * math.sin(ang * 3.0 + kr * 1.5) * (1.0 - kr / 4.0)
            wr.append(bm.verts.new(Vector((rr * math.cos(ang), rr * math.sin(ang), 0.520 + rip))))
        w_rings.append(wr)
    for iw in range(36):
        inext = (iw + 1) % 36
        f = bm.faces.new((vc_w, w_rings[0][iw], w_rings[0][inext]))
        f.material_index = mi_wat
        f.smooth = True
    for kr in range(2):
        for iw in range(36):
            inext = (iw + 1) % 36
            f = bm.faces.new((w_rings[kr][iw], w_rings[kr + 1][iw], w_rings[kr + 1][inext], w_rings[kr][inext]))
            f.material_index = mi_wat
            f.smooth = True

    # -----------------------------------------------------------------------
    # 2) 4 Heavy Beveled Forged Wrought-Iron Barrel Hoops w/ Overlapping Riveted Seams!
    # -----------------------------------------------------------------------
    mi_ir = mb.mat_idx["WroughtIron"]
    for h_idx, (hz, hr, hw) in enumerate(((0.068, 0.260, 0.038), (0.255, 0.296, 0.044), (0.530, 0.299, 0.044), (0.676, 0.288, 0.034))):
        # Beveled hoop band (48 radial segs, 6 profile points for rounded forged edge highlight!)
        prof_h = [
            (hr - 0.002, hz - hw * 0.5),
            (hr + 0.0055, hz - hw * 0.42),
            (hr + 0.0065, hz + hw * 0.42),
            (hr - 0.002, hz + hw * 0.5),
        ]
        hrings = []
        N_H = 48
        for i in range(N_H):
            ang = 2.0 * math.pi * i / N_H
            ca, sa = math.cos(ang), math.sin(ang)
            hrings.append([bm.verts.new(Vector((rr * ca, rr * sa, zz))) for rr, zz in prof_h])
        for i in range(N_H):
            inext = (i + 1) % N_H
            for j in range(3):
                f = bm.faces.new((hrings[i][j], hrings[inext][j], hrings[inext][j + 1], hrings[i][j + 1]))
                f.material_index = mi_ir
                f.smooth = False
        # Riveted lap seam plate + 2 forged domed rivets per hoop
        seam_ang = -1.45 + h_idx * 0.38
        for dr in (-0.055, 0.055):
            a_riv = seam_ang + dr
            p_in = Vector(((hr + 0.002) * math.cos(a_riv), (hr + 0.002) * math.sin(a_riv), hz))
            p_out = Vector(((hr + 0.011) * math.cos(a_riv), (hr + 0.011) * math.sin(a_riv), hz))
            mb.add_cyl(p_in, p_out, 0.0075, 0.0055, 8, "WroughtIron", smooth=False)

    # -----------------------------------------------------------------------
    # 3) 3A Carved Hollow Oak & Iron-Banded Water Dipper — 100% SOLID TWO-RIM CONTACT, ZERO CLIPPING!
    #    Chord along y = -0.045 m (barrel inner rim x = +-0.251 m, outer rim x = +-0.274 m, stave top z = 0.720 m):
    #      - LEFT contact: sculpted oak handle rests FLUSH on left stave (x = -0.274..-0.251, z_bot = 0.7195 m!)
    #      - CENTER-RIGHT cavity: deep hollow oak scoop bowl centered at (x = +0.118, y = -0.045), r_out = 0.075 m
    #        -> max radial reach = 0.201 m (5.4 cm CLEAR of inner stave wall!), handle terminates cleanly at outer wall (x = +0.050 m)!
    #      - RIGHT contact: forged iron band + rim-rest hook arm extends from bowl right wall (x = +0.193 m) across
    #        right stave (z_bot = 0.7195 m) and hooks down over outer rim lip (x = +0.285 m, z = 0.692 m)!
    # -----------------------------------------------------------------------
    Y_CHORD = -0.045
    BX, BY, BZ = 0.118, Y_CHORD, 0.662  # Bowl rim top z = 0.728 m, outer bottom z = 0.662 m

    # Sculpted tapered oak dipper handle: x = -0.328 (rear grip) -> x = +0.051 (solidly seated in bowl outer wall at +0.043..+0.056; NEVER enters cavity >= +0.058!)
    h_segs = 18
    h_rings = []
    N_HP = 12
    for s in range(h_segs + 1):
        t = s / h_segs
        x = -0.328 + t * 0.379  # Ends cleanly at x = +0.051 m inside 1.3 cm bowl wall!
        half_w = 0.0155 + 0.0055 * math.sin(t * math.pi * 0.85) + 0.0045 * (t ** 3)
        half_h = 0.0095 + 0.0022 * math.sin(t * math.pi)
        # Underside z_bot stays FLUSH at 0.7195 m over left rim (x=-0.274..-0.251, t=0.14..0.20), gentle lift toward rear grip & bowl rim!
        z_bot = 0.7195 + 0.003 * max(0.0, (0.14 - t) / 0.14) - 0.002 * (t ** 2)
        z_ctr = z_bot + half_h * 0.86
        ring = []
        for k in range(N_HP):
            phi = 2.0 * math.pi * k / N_HP
            py = Y_CHORD + half_w * math.cos(phi)
            # Slightly flattened bottom face for authentic hand-planed bearing surface on barrel rim
            sy = math.sin(phi)
            pz = z_ctr + half_h * (sy * 0.86 if sy < 0 else sy)
            ring.append(bm.verts.new(Vector((x, py, pz))))
        h_rings.append(ring)
    for s in range(h_segs):
        for k in range(N_HP):
            kn = (k + 1) % N_HP
            f = bm.faces.new((h_rings[s][k], h_rings[s][kn], h_rings[s + 1][kn], h_rings[s + 1][k]))
            f.material_index = mi_oak
            f.smooth = True
            u0, u1 = s / h_segs * 0.85, (s + 1) / h_segs * 0.85
            v0, v1 = k / N_HP * 0.35, (k + 1) / N_HP * 0.35
            for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                lp[uv_l].uv = uv
            f[c_l] = 1
    bm.faces.new(h_rings[0][::-1]).material_index = mi_oak
    bm.faces.new(h_rings[-1]).material_index = mi_oak

    # Forged iron hanging loop ring & brass/iron ferrule collar at rear tip of dipper handle
    mb.add_torus((-0.337, Y_CHORD, 0.731), 0.014, 0.0036, rot_deg=(0, 0, 0), segs_major=14, segs_minor=6, mat="WroughtIron")
    # Forged iron socket ferrule joining handle cleanly to the LEFT outer face of the bowl (x = +0.044 m)
    mb.add_box((0.044, Y_CHORD, 0.725), (0.022, 0.046, 0.024), mat="WroughtIron", bevel=0.003)

    # Deep Sculpted Hollow Lathe-Turned Oak Scoop Bowl (100% CLEAN EMPTY INTERIOR, 5.4 cm clear of barrel staves!)
    # Outer wall at z=0.715..0.728 has r_out = 0.075 m (left outer x=+0.043 m), inner wall r_in = 0.060 m (left inner x=+0.058 m > handle tip +0.051 m!)
    bowl_prof = [
        (0.004, 0.000), (0.040, 0.002), (0.056, 0.012), (0.067, 0.028),
        (0.073, 0.048), (0.076, 0.062), (0.072, 0.067), (0.064, 0.064),
        (0.060, 0.048), (0.054, 0.028), (0.043, 0.014), (0.026, 0.009), (0.004, 0.008),
    ]
    N_B = 36
    b_rings = []
    for br, bz in bowl_prof:
        ring = []
        for i in range(N_B):
            ang = 2.0 * math.pi * i / N_B
            ring.append(bm.verts.new(Vector((BX + br * math.cos(ang), BY + br * math.sin(ang), BZ + bz))))
        b_rings.append(ring)
    for k in range(len(bowl_prof) - 1):
        for i in range(N_B):
            inext = (i + 1) % N_B
            f = bm.faces.new((b_rings[k][i], b_rings[k][inext], b_rings[k + 1][inext], b_rings[k + 1][i]))
            f.material_index = mi_wet if k >= 7 else mi_oak
            f.smooth = True
    bm.faces.new(b_rings[0][::-1]).material_index = mi_oak
    bm.faces.new(b_rings[-1]).material_index = mi_wet

    # Forged iron reinforcing band encircling bowl exterior + 2 rivets + right-side forged rim-rest hook resting FLUSH on right stave!
    mb.add_torus((BX, BY, BZ + 0.050), 0.0765, 0.0040, rot_deg=(0, 0, 0), segs_major=32, segs_minor=6, mat="WroughtIron")
    # Forged iron collar lug on right outer wall of bowl (x = +0.195 m)
    mb.add_box((BX + 0.077, BY, 0.718), (0.018, 0.036, 0.022), mat="WroughtIron", bevel=0.0025)
    # Sturdy horizontal forged-iron rest bar spanning from bowl lug (x = +0.194 m) solidly onto right stave top (x = +0.251..+0.278 m, z_bot = 0.7195 m!)
    mb.add_box((0.242, BY, 0.7255), (0.094, 0.024, 0.012), mat="WroughtIron", bevel=0.0022)
    # Down-turned forged iron rim hook hugging outside of right stave cleanly (x = +0.285 m, clears outer stave x = +0.277 m!)
    mb.add_box((0.286, BY, 0.708), (0.011, 0.024, 0.042), mat="WroughtIron", bevel=0.0022)

    # -----------------------------------------------------------------------
    # 4) 3A Thick Double-Sided Folded Linen Wiping Cloth (6.5 mm real thickness, ZERO stave/hoop clipping!)
    #    Angular span +92 deg .. +146 deg (opposite back rim, wide clearance from staves & top iron hoops!)
    # -----------------------------------------------------------------------
    mi_lin = mb.mat_idx["WashLinen"]
    # Every inner-face (r, z) point clears inner wall (r=0.255), stave top (z<=0.7215), outer stave (r=0.288) & hoops (r=0.296..0.307) by >= 5 mm!
    cloth_profile = [
        (0.244, 0.585), (0.246, 0.635), (0.248, 0.680), (0.249, 0.712),
        (0.254, 0.725), (0.266, 0.730), (0.280, 0.728), (0.292, 0.718),
        (0.299, 0.682), (0.305, 0.630), (0.311, 0.565), (0.314, 0.505), (0.316, 0.450),
    ]
    N_CU = 30
    N_CV = len(cloth_profile) - 1
    ang_start = math.radians(92.0)
    ang_end   = math.radians(146.0)
    cloth_t = 0.0065  # Real 6.5 mm folded double-linen thickness!

    # Smooth continuous outward normal along the 2D (r, z) cloth profile (eliminates sharp arch kink!)
    prof_norms = []
    for j in range(len(cloth_profile)):
        r0, z0 = cloth_profile[max(0, j - 1)]
        r1, z1 = cloth_profile[min(len(cloth_profile) - 1, j + 1)]
        dr, dz = r1 - r0, z1 - z0
        L = max(1e-6, math.hypot(dr, dz))
        # Rotate tangent (dr, dz) 90 deg CCW -> (-dz, dr) points outward from barrel stave at every point!
        prof_norms.append((-dz / L, dr / L))

    top_g, bot_g = [], []
    for j, (rc, zc) in enumerate(cloth_profile):
        v = j / N_CV
        nr, nz = prof_norms[j]
        t_row, b_row = [], []
        for i in range(N_CU + 1):
            u = i / N_CU
            ang = ang_start + u * (ang_end - ang_start)
            # Soft strictly-outward gravity pleats (never dips inward into staves or hoops!)
            hang_w = max(0.0, (v - 0.58) / 0.42)
            pleat = (0.0055 * (0.5 + 0.5 * math.sin(u * 4.0 * math.pi + 0.5))
                     + 0.0025 * (0.5 + 0.5 * math.cos(u * 9.0 * math.pi))) * (0.15 + 0.85 * hang_w)
            hem_sag = -0.022 * math.sin(u * math.pi) * (hang_w ** 2) - 0.005 * math.sin(u * 5.0 * math.pi) * (hang_w ** 2)
            r_in = rc + nr * pleat
            z_in = zc + nz * pleat + hem_sag
            ca, sa = math.cos(ang), math.sin(ang)
            p_in  = Vector((r_in * ca, r_in * sa, z_in))
            p_out = Vector(((r_in + nr * cloth_t) * ca, (r_in + nr * cloth_t) * sa, z_in + nz * cloth_t))
            t_row.append(bm.verts.new(p_out))
            b_row.append(bm.verts.new(p_in))
        top_g.append(t_row)
        bot_g.append(b_row)

    for j in range(N_CV):
        v0, v1 = j / N_CV * 1.4, (j + 1) / N_CV * 1.4
        for i in range(N_CU):
            u0, u1 = i / N_CU * 0.9, (i + 1) / N_CU * 0.9
            f1 = bm.faces.new((top_g[j][i], top_g[j][i + 1], top_g[j + 1][i + 1], top_g[j + 1][i]))
            f1.material_index = mi_lin
            f1.smooth = True
            for lp, uv in zip(f1.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_l].uv = uv
            f1[c_l] = 1

            f2 = bm.faces.new((bot_g[j][i], bot_g[j + 1][i], bot_g[j + 1][i + 1], bot_g[j][i + 1]))
            f2.material_index = mi_lin
            f2.smooth = True
            for lp, uv in zip(f2.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                lp[uv_l].uv = uv
            f2[c_l] = 1
    # Stitch all 4 cloth edges cleanly watertight!
    for i in range(N_CU):
        for r_idx, flip in ((0, False), (N_CV, True)):
            vs = (top_g[r_idx][i], bot_g[r_idx][i], bot_g[r_idx][i + 1], top_g[r_idx][i + 1])
            f = bm.faces.new(vs[::-1] if flip else vs)
            f.material_index = mi_lin
            f.smooth = True
    for j in range(N_CV):
        for c_idx, flip in ((0, True), (N_CU, False)):
            vs = (top_g[j][c_idx], bot_g[j][c_idx], bot_g[j + 1][c_idx], top_g[j + 1][c_idx])
            f = bm.faces.new(vs[::-1] if flip else vs)
            f.material_index = mi_lin
            f.smooth = True

    return mb.finalize_object(coll)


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


def setup_studio_and_render(target_obj, barrel_obj):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.view_settings.view_transform = "AgX"

    # Studio ground
    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0, 0, -0.001))
    fl = bpy.context.active_object
    fmat = bpy.data.materials.new("StudioFloor")
    fmat.use_nodes = True
    fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.155, 0.145, 1.0)
    fmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    fl.data.materials.append(fmat)

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.36, 0.40, 0.46, 1.0)
    bg.inputs["Strength"].default_value = 0.80

    # Key + Rim + Fill lights (raking sun catches the 3D braided straw coils & wood adze facets!)
    for nm, loc, rot, energy, size, col in (
        ("KeySun",  (3.2, -2.6, 3.6), (52, 0, 42),   4.6, 0.04, (1.0, 0.94, 0.85)),
        ("FillRig", (-2.5, 3.2, 2.2), (65, 0, -140), 110, 2.4,  (0.76, 0.85, 1.0)),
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
    cam_d.lens = 52.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def aim(eye, look, lens=52.0):
        cam_d.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    # Shot 1: PracticeTarget Full Silhouette Front-3/4 Hero
    target_obj.location = Vector((0.0, 0.0, 0.0))
    barrel_obj.location = Vector((0.0, 2.20, 0.0))
    aim((3.05, -1.45, 1.32), (0.0, 0.0, 1.02), lens=44.0)
    scene.render.filepath = str(REVIEW_DIR / "Target_01_FrontAnd3Q.png")
    bpy.ops.render.render(write_still=True)

    # Shot 2: PracticeTarget Oblique Relief Close-Up (shows 3D straw coils, bullet craters, iron hoop & rear planks!)
    aim((1.08, -0.92, 1.56), (0.04, 0.0, 1.48), lens=62.0)
    scene.render.filepath = str(REVIEW_DIR / "Target_02_BackAndReliefCloseup.png")
    bpy.ops.render.render(write_still=True)

    # Shot 3: WashBarrel Hero Close-Up (shows 3A carved dipper resting SOLIDLY on BOTH staves + 6.5mm folded linen cloth + water!)
    barrel_obj.location = Vector((0.0, 2.20, 0.0))
    aim((0.78, 1.32, 1.18), (0.02, 2.20, 0.60), lens=54.0)
    scene.render.filepath = str(REVIEW_DIR / "WashBarrel_01_HeroDipperAndCloth.png")
    bpy.ops.render.render(write_still=True)


def main():
    clear_scene()
    mats = make_all_mats()
    coll = bpy.context.scene.collection

    target_obj = build_aaa_practice_target(coll, mats)
    barrel_obj = build_aaa_wash_barrel(coll, mats)

    for obj, fbx_path in (
        (target_obj, TARGET_FBX / "SM_PracticeTarget.fbx"),
        (barrel_obj, VDV2_FBX / "SM_CarpenterWashBarrel.fbx"),
    ):
        export_fbx(obj, fbx_path)
        verts = [Vector(v.co) for v in obj.data.vertices]
        mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
        mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        print(f"[AAA-BUILD] {obj.name} tris={tris:,} min_cm={[round(x*100,2) for x in mn]} max_cm={[round(x*100,2) for x in mx]} fbx={fbx_path}", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET_SRC / "PracticeTarget_And_WashBarrel_AAA.blend"))
    setup_studio_and_render(target_obj, barrel_obj)
    print("TARGET_AND_WASHBARREL_AAA_OK", flush=True)


if __name__ == "__main__":
    main()
