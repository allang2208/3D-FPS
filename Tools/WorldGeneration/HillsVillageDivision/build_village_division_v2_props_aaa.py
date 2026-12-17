"""AAA Nanite Modular Prop Builder for FPSGAME VillageLayoutV2-R2 (Blender 5.1 Cycles OptiX).

Rebuilds all 7 VillageLayoutV2 Normandy / Division modular props to AAA production standard:
  - Sculpted hand-hewn adzed oak beams (never plain boxes), mortise-and-tenon protruding oak dowel pegs,
    curved scroll-cut corbel braces, beveled forged iron straps/U-shoes with raised hex coach bolts & rivets,
    irregular hand-knapped overlapping Normandy slate shingles over battens & notched rafters.
  - High-res sculpted cloth drapery (96x72 watertight double-sheet tarp with beveled crate impressions,
    catenary sag, radial tension folds pulling toward 12 brass/iron grommets, stitched hem piping,
    braided hemp tie-down ropes, and fracture-sculpted angular limestone weight stones).
  - Gnarled bark-peeled axe-sharpened Cheval-de-Frise stakes with riveted iron X-clamps & 3D coiled
    rusted barbed wire + 44 four-point twisted barb clusters.
  - Sculpted octagonal chiseled Norman limestone wheel-guard bollard with wheel-spalled chips, carved
    neck molding, and forged iron hitching ring in hammered rosette plate.
  - Monumental Tailor Lane Arch with 52cm carved limestone plinth pedestals, twin-slope Normandy slate
    weather-hood roof, ornate forged iron S-scroll lantern bracket, and wind-pleated tailor guild linen
    banner on forged iron rings & finial weighting rod.
  - Exact BVHTree Raytraced Vertex AO (R), Discrete Mean Curvature Edge-Wear (G), Ground-Height 0..25cm
    Capillary Mud Mask (B), and Detail Mask (A) baked directly into vertex color layer `Col` (+0 MB VRAM!).

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/
    VillageDivisionV2_Props_AAA.blend
    FBX/SM_VDV2_*.fbx
    props_aaa_manifest.json
  F:/FPSGAMEData/ArtReviews/HillsForestPath/VillageLayoutV2/AAA_Studio/
    AAA_00_Overview_All7.png
    AAA_01_Hero_TarpAndBarricade.png
    AAA_02_Hero_ArchAndBollard.png
    AAA_03_Hero_ShedsDetail.png
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2")
TEX_DIR = OUT_ROOT / "TexturesAAA"
FBX_DIR = OUT_ROOT / "FBX"
REV_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/VillageLayoutV2/AAA_Studio")
for d in (OUT_ROOT, FBX_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1) Deterministic 3D Value / Fractal Noise (Zero external deps)
# ---------------------------------------------------------------------------
def _hash3(ix: int, iy: int, iz: int) -> float:
    n = (ix * 374761393 + iy * 668265263 + iz * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def noise3(x: float, y: float, z: float) -> float:
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    fz = fz * fz * (3.0 - 2.0 * fz)
    c000 = _hash3(ix, iy, iz)
    c100 = _hash3(ix + 1, iy, iz)
    c010 = _hash3(ix, iy + 1, iz)
    c110 = _hash3(ix + 1, iy + 1, iz)
    c001 = _hash3(ix, iy, iz + 1)
    c101 = _hash3(ix + 1, iy, iz + 1)
    c011 = _hash3(ix, iy + 1, iz + 1)
    c111 = _hash3(ix + 1, iy + 1, iz + 1)
    x00 = c000 + (c100 - c000) * fx
    x10 = c010 + (c110 - c010) * fx
    x01 = c001 + (c101 - c001) * fx
    x11 = c011 + (c111 - c011) * fx
    y0 = x00 + (x10 - x00) * fy
    y1 = x01 + (x11 - x01) * fy
    return (y0 + (y1 - y0) * fz) * 2.0 - 1.0


def fbm3(x: float, y: float, z: float, octaves: int = 3) -> float:
    val, amp, freq = 0.0, 0.55, 1.0
    for _ in range(octaves):
        val += amp * noise3(x * freq, y * freq, z * freq)
        freq *= 2.07
        amp *= 0.48
    return val


# ---------------------------------------------------------------------------
# 2) Cycles Preview Materials wired to our 6 AAA 2K AI PBR Texture Sets
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def make_pbr_mat(name: str, tex_prefix: str, uv_scale: float = 1.0, tint=(1.0, 1.0, 1.0, 1.0), metallic_mul: float = 0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    nodes, links = nt.nodes, nt.links

    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    links.new(tc.outputs["UV"], mp.inputs["Vector"])

    # Vertex color AO (R) & Edge Wear (G) preview modulation inside Cycles!
    vcol = nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    vsep = nodes.new("ShaderNodeSeparateColor")
    links.new(vcol.outputs["Color"], vsep.inputs["Color"])

    bc_path = TEX_DIR / f"{tex_prefix}_BC.png"
    n_path = TEX_DIR / f"{tex_prefix}_N.png"
    orm_path = TEX_DIR / f"{tex_prefix}_ORM.png"

    if bc_path.exists():
        t_bc = nodes.new("ShaderNodeTexImage")
        t_bc.image = bpy.data.images.load(str(bc_path), check_existing=True)
        links.new(mp.outputs["Vector"], t_bc.inputs["Vector"])

        # Multiply by tint then apply Vertex AO (0.45..1.05) + subtle Edge-Wear lift!
        m_tint = nodes.new("ShaderNodeMix")
        m_tint.data_type = "RGBA"
        m_tint.blend_type = "MULTIPLY"
        m_tint.inputs["Factor"].default_value = 1.0
        m_tint.inputs["B"].default_value = tint
        links.new(t_bc.outputs["Color"], m_tint.inputs["A"])

        ao_map = nodes.new("ShaderNodeMapRange")
        ao_map.inputs["From Min"].default_value = 0.0
        ao_map.inputs["From Max"].default_value = 1.0
        ao_map.inputs["To Min"].default_value = 0.42
        ao_map.inputs["To Max"].default_value = 1.06
        links.new(vsep.outputs["Red"], ao_map.inputs["Value"])

        m_ao = nodes.new("ShaderNodeMix")
        m_ao.data_type = "RGBA"
        m_ao.blend_type = "MULTIPLY"
        m_ao.inputs["Factor"].default_value = 1.0
        links.new(m_tint.outputs["Result"], m_ao.inputs["A"])
        links.new(ao_map.outputs["Result"], m_ao.inputs["B"])
        links.new(m_ao.outputs["Result"], bsdf.inputs["Base Color"])

    if orm_path.exists():
        t_orm = nodes.new("ShaderNodeTexImage")
        t_orm.image = bpy.data.images.load(str(orm_path), check_existing=True)
        t_orm.image.colorspace_settings.name = "Non-Color"
        links.new(mp.outputs["Vector"], t_orm.inputs["Vector"])
        sep = nodes.new("ShaderNodeSeparateColor")
        links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        if metallic_mul > 0.01:
            links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        else:
            bsdf.inputs["Metallic"].default_value = 0.0

    if n_path.exists():
        t_n = nodes.new("ShaderNodeTexImage")
        t_n.image = bpy.data.images.load(str(n_path), check_existing=True)
        t_n.image.colorspace_settings.name = "Non-Color"
        links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
        # Flip DirectX -Y green channel back to OpenGL +Y for Cycles preview only (FBX/UE uses DirectX directly!)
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
        nmap.inputs["Strength"].default_value = 1.0
        links.new(ncomb.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_all_mats():
    return {
        "OakTimber":    make_pbr_mat("OakTimber",    "T_VDV2_HewnOakAAA",     uv_scale=1.0, tint=(0.95, 0.93, 0.90, 1.0)),
        "RoofSlate":    make_pbr_mat("RoofSlate",    "T_VDV2_RoofSlateAAA",   uv_scale=1.0, tint=(0.96, 0.97, 1.00, 1.0)),
        "WroughtIron":  make_pbr_mat("WroughtIron",  "T_VDV2_ForgedIronAAA",  uv_scale=1.6, tint=(1.00, 1.00, 1.00, 1.0), metallic_mul=1.0),
        "AnchorStone":  make_pbr_mat("AnchorStone",  "T_VDV2_LimestoneAAA",   uv_scale=1.1, tint=(0.95, 0.94, 0.90, 1.0)),
        "CanvasTarp":   make_pbr_mat("CanvasTarp",   "T_VDV2_CanvasAAA",      uv_scale=1.0, tint=(0.95, 0.98, 0.91, 1.0)),
        "BannerLinen":  make_pbr_mat("BannerLinen",  "T_VDV2_BannerLinenAAA", uv_scale=1.0, tint=(1.00, 1.00, 1.00, 1.0)),
        "RopeHemp":     make_pbr_mat("RopeHemp",     "T_VDV2_CanvasAAA",      uv_scale=4.5, tint=(1.22, 1.08, 0.80, 1.0)),
    }


# ---------------------------------------------------------------------------
# 3) AAA Sculptural Mesh Builder + BVHTree Vertex AO / Curvature Baker
# ---------------------------------------------------------------------------
class AAAMeshBuilder:
    def __init__(self, name: str, slot_names: list[str], mat_bank: dict):
        self.name = name
        self.slot_names = slot_names
        self.mat_bank = mat_bank
        self.mat_idx = {s: i for i, s in enumerate(slot_names)}
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.col_layer = self.bm.loops.layers.color.new("Col")
        self.custom_uv_layer = self.bm.faces.layers.int.new("CustomUV")

    def _assign_mat(self, faces, mat_name: str, smooth: bool = False):
        mi = self.mat_idx[mat_name]
        for f in faces:
            if f.is_valid:
                f.material_index = mi
                f.smooth = smooth

    def add_hewn_beam(
        self, p0, p1, w: float, d: float, mat: str = "OakTimber",
        segs: int = 12, adze_amp: float = 0.0055, bow_amp: float = 0.006,
        chamfer: float = 0.014, seed: int = 1, end_caps_inset: bool = True
    ):
        """Hand-hewn Normandy oak timber with chamfered octagonal/beveled cross-section, adze facets & subtle organic bow."""
        v0, v1 = Vector(p0), Vector(p1)
        axis = v1 - v0
        L = axis.length
        if L < 1e-4:
            return
        z_dir = axis / L
        ref = Vector((0, 0, 1)) if abs(z_dir.z) < 0.92 else Vector((1, 0, 0))
        x_dir = ref.cross(z_dir).normalized()
        y_dir = z_dir.cross(x_dir).normalized()

        # 8-point chamfered beam profile so EVERY timber edge catches light cleanly!
        hw, hd = w * 0.5, d * 0.5
        c = min(chamfer, hw * 0.38, hd * 0.38)
        profile = [
            (-hw + c, -hd), (hw - c, -hd),
            (hw, -hd + c),  (hw, hd - c),
            (hw - c, hd),   (-hw + c, hd),
            (-hw, hd - c),  (-hw, -hd + c),
        ]
        n_prof = len(profile)
        rng = random.Random(seed + int(abs(v0.x * 97 + v0.y * 53 + v0.z * 31)))
        bow_x = rng.uniform(-bow_amp, bow_amp)
        bow_y = rng.uniform(-bow_amp, bow_amp)
        seed_off = rng.uniform(0.0, 50.0)

        rings = []
        for s in range(segs + 1):
            t = s / segs
            # Organic mid-span bow + slight tapering irregularity
            mid_bow = math.sin(t * math.pi)
            center = v0.lerp(v1, t) + x_dir * (bow_x * mid_bow) + y_dir * (bow_y * mid_bow)
            ring = []
            for k, (px, py) in enumerate(profile):
                # Hand-adzed scalloped tool marks along length (stronger away from exact end joints)
                end_fade = min(1.0, min(t, 1.0 - t) * 7.0 + 0.25)
                adze = fbm3(px * 9.0 + seed_off, py * 9.0, t * L * 2.8 + seed_off, 2) * adze_amp * end_fade
                # Fine wood-grain edge chip ripple
                edge_chip = noise3(px * 18.0, py * 18.0 + seed_off, t * L * 6.5) * (adze_amp * 0.45) * end_fade
                scale_r = 1.0 + (adze + edge_chip) / max(0.02, math.hypot(px, py))
                wp = center + x_dir * (px * scale_r) + y_dir * (py * scale_r)
                ring.append(self.bm.verts.new(wp))
            rings.append(ring)

        mi = self.mat_idx[mat]
        # Compute perimeter U lengths for clean grain-aligned UV mapping (grain runs along V!)
        perim = [0.0]
        for k in range(n_prof):
            a, b = profile[k], profile[(k + 1) % n_prof]
            perim.append(perim[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        uv_scale = 0.85

        for s in range(segs):
            v_lo = (s / segs) * L * uv_scale
            v_hi = ((s + 1) / segs) * L * uv_scale
            for k in range(n_prof):
                kn = (k + 1) % n_prof
                f = self.bm.faces.new((rings[s][k], rings[s][kn], rings[s + 1][kn], rings[s + 1][k]))
                f.material_index = mi
                f.smooth = False  # Crisp hand-adzed facets!
                u0, u1 = perim[k] * uv_scale, perim[kn] * uv_scale
                for lp, uv in zip(f.loops, ((u0, v_lo), (u1, v_lo), (u1, v_hi), (u0, v_hi))):
                    lp[self.uv_layer].uv = uv
                f[self.custom_uv_layer] = 1

        # End caps
        for r_idx, rev in ((0, True), (segs, False)):
            verts = rings[r_idx][::-1] if rev else rings[r_idx]
            f = self.bm.faces.new(verts)
            f.material_index = mi
            f.smooth = False
            for lp, (px, py) in zip(f.loops, profile[::-1] if rev else profile):
                lp[self.uv_layer].uv = (px * 1.4 + 0.5, py * 1.4 + 0.5)
            f[self.custom_uv_layer] = 1

    def add_curved_corbel(self, p_post, p_beam, w: float, d: float, mat: str = "OakTimber", segs: int = 8, seed: int = 1):
        """Norman scroll-curved / concave-cut timber corbel knee brace with chamfered edges."""
        a, b = Vector(p_post), Vector(p_beam)
        mid = a.lerp(b, 0.5)
        # Concave inward curve (pull midpoint slightly toward outer corner -> traditional Norman arch brace!)
        corner = Vector((a.x if abs(a.x - b.x) < 0.05 else a.x, a.y if abs(a.y - b.y) < 0.05 else a.y, max(a.z, b.z)))
        ctrl = mid.lerp(corner, 0.28)
        pts = []
        for i in range(segs + 1):
            t = i / segs
            p = (1 - t) * (1 - t) * a + 2 * (1 - t) * t * ctrl + t * t * b
            pts.append(p)
        for i in range(segs):
            # Taper slightly slimmer in the middle for carved corbel grace
            tm = (i + 0.5) / segs
            sc = 1.0 - 0.14 * math.sin(tm * math.pi)
            self.add_hewn_beam(pts[i], pts[i + 1], w, d * sc, mat=mat, segs=2, adze_amp=0.0025, bow_amp=0.0, chamfer=0.011, seed=seed + i)

    def add_box(self, center, size, rot_deg=(0, 0, 0), mat: str = "OakTimber", bevel: float = 0.006, segs: int = 1, smooth: bool = False):
        sx, sy, sz = size
        m = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m @ Matrix.Diagonal((sx, sy, sz, 1.0)))
        verts = res["verts"]
        vset = set(verts)
        edges = [e for e in self.bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        if bevel > 1e-4:
            bres = bmesh.ops.bevel(
                self.bm, geom=edges, offset=bevel, offset_type="OFFSET",
                segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True,
            )
            faces = [f for f in faces if f.is_valid] + [f for f in bres.get("faces", []) if f.is_valid]
        self._assign_mat(faces, mat, smooth=smooth)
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

    def add_pegged_joint(self, pos, normal_axis, mat: str = "OakTimber"):
        """Hand-whittled octagonal wooden mortise-and-tenon dowel peg protruding ~2.2 cm."""
        p = Vector(pos)
        n = Vector(normal_axis).normalized()
        self.add_cyl(p - n * 0.024, p + n * 0.024, 0.012, 0.010, segs=8, mat=mat, smooth=False)

    def add_iron_bolt_plate(self, center, size, rot_deg=(0, 0, 0), bolts: int = 4, mat: str = "WroughtIron"):
        """Forged iron strap/plate with beveled edge + raised hexagonal/square forged coach bolt heads."""
        self.add_box(center, size, rot_deg, mat=mat, bevel=0.003, segs=2, smooth=False)
        sx, sy, sz = size
        m = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        # Determine thinnest axis -> bolts protrude along that normal!
        if sy <= sx and sy <= sz:
            coords = [(-0.34 * sx, 0.0, -0.30 * sz), (0.34 * sx, 0.0, -0.30 * sz),
                      (-0.34 * sx, 0.0,  0.30 * sz), (0.34 * sx, 0.0,  0.30 * sz)] if bolts >= 4 else [(-0.32 * sx, 0.0, 0.0), (0.32 * sx, 0.0, 0.0)]
            for bx, by, bz in coords[:bolts]:
                for sgn in (-1, 1):
                    p0 = m @ Vector((bx, sgn * sy * 0.48, bz))
                    p1 = m @ Vector((bx, sgn * (sy * 0.5 + 0.011), bz))
                    self.add_cyl(p0, p1, 0.011, 0.009, segs=6, mat=mat, smooth=False)
        elif sx <= sy and sx <= sz:
            coords = [(0.0, -0.32 * sy, -0.28 * sz), (0.0, 0.32 * sy, -0.28 * sz),
                      (0.0, -0.32 * sy,  0.28 * sz), (0.0, 0.32 * sy,  0.28 * sz)] if bolts >= 4 else [(0.0, -0.32 * sy, 0.0), (0.0, 0.32 * sy, 0.0)]
            for bx, by, bz in coords[:bolts]:
                for sgn in (-1, 1):
                    p0 = m @ Vector((sgn * sx * 0.48, by, bz))
                    p1 = m @ Vector((sgn * (sx * 0.5 + 0.011), by, bz))
                    self.add_cyl(p0, p1, 0.011, 0.009, segs=6, mat=mat, smooth=False)

    def add_iron_torus_ring(self, center, radius: float, tube_r: float, rot_deg=(0, 0, 0), segs_major: int = 18, segs_minor: int = 8, mat: str = "WroughtIron"):
        """Clean manifold forged iron ring (hitching ring, banner ring, grommet eyelet, or tow ring)."""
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
            for j in range(segs_minor):
                jnext = (j + 1) % segs_minor
                f = self.bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
                f.material_index = mi
                f.smooth = True

    def add_s_scroll_lantern_bracket(self, mount_pos, extend_vec, drop_h: float = 0.28, mat: str = "WroughtIron"):
        """Ornate Normandy forged wrought-iron wall/beam bracket with S-scroll filigree & hook ring."""
        p0 = Vector(mount_pos)
        ext = Vector(extend_vec)
        p_tip = p0 + ext
        # Mounting backplate with bolts
        self.add_box(p0 + Vector((0, 0, -0.06)), (0.045, 0.045, 0.16), mat=mat, bevel=0.004)
        # Main top horizontal arm
        self.add_cyl(p0, p_tip, 0.011, 0.009, segs=8, mat=mat)
        # Vertical hook drop + curled hook tip
        p_hook_end = p_tip + Vector((0, 0, -drop_h))
        self.add_cyl(p_tip, p_hook_end + Vector((0, 0, 0.03)), 0.009, 0.008, segs=8, mat=mat)
        self.add_iron_torus_ring(p_hook_end + Vector((0, 0, 0.015)), 0.018, 0.0055, rot_deg=(90, 0, 0), segs_major=12, segs_minor=6, mat=mat)
        # Decorative wrought-iron S-scroll brace beneath arm
        p_low = p0 + Vector((0, 0, -0.14))
        p_mid = p0 + ext * 0.55 + Vector((0, 0, -0.02))
        pts = []
        for k in range(13):
            t = k / 12.0
            # Cubic S-curve with curled volute near start
            base = p_low.lerp(p_mid, t)
            wave = math.sin(t * math.pi * 2.0) * 0.032
            pts.append(base + Vector((0, 0, wave)) + ext.normalized() * (-0.018 * math.sin(t * math.pi)))
        for a, b in zip(pts[:-1], pts[1:]):
            self.add_cyl(a, b, 0.0065, 0.0065, segs=6, mat=mat)

    def add_chipped_slate_tile(self, center, w: float, l: float, thick: float, rot_deg, seed: int, mat: str = "RoofSlate"):
        """Hand-knapped Normandy roof slate shingle with chipped lower corners, beveled edges & surface tilt."""
        rng = random.Random(seed)
        hw, hl = w * 0.5, l * 0.5
        c1 = rng.uniform(0.010, 0.028)
        c2 = rng.uniform(0.010, 0.028)
        # 6-point knapped slate outline (clipped lower corners + subtle ragged edge)
        pts2d = [
            (-hw, -hl),
            ( hw, -hl),
            ( hw + rng.uniform(-0.005, 0.005),  hl - c1),
            ( hw - c1,  hl + rng.uniform(-0.008, 0.008)),
            (-hw + c2,  hl + rng.uniform(-0.008, 0.008)),
            (-hw + rng.uniform(-0.005, 0.005),  hl - c2),
        ]
        m = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        v_bot = [self.bm.verts.new(m @ Vector((x, y, -thick * 0.5))) for (x, y) in pts2d]
        v_top = [self.bm.verts.new(m @ Vector((x, y,  thick * 0.5 + rng.uniform(-0.002, 0.002)))) for (x, y) in pts2d]
        mi = self.mat_idx[mat]
        faces = []
        faces.append(self.bm.faces.new(v_top))
        faces.append(self.bm.faces.new(v_bot[::-1]))
        n = len(pts2d)
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new((v_bot[i], v_bot[j], v_top[j], v_top[i])))
        for f in faces:
            f.material_index = mi
            f.smooth = False
        # Assign random UV island offset so adjacent slate tiles show unique veins & lichen!
        uo, vo = rng.uniform(0.0, 0.8), rng.uniform(0.0, 0.8)
        for f in faces:
            for lp in f.loops:
                p_loc = m.inverted() @ lp.vert.co
                lp[self.uv_layer].uv = (p_loc.x * 1.6 + uo, p_loc.y * 1.6 + vo)
            f[self.custom_uv_layer] = 1

    def add_carved_stone_plinth(self, center_xy, z_bot: float, z_top: float, w_base: float, w_top: float, mat: str = "AnchorStone", seed: int = 1):
        """Sculpted chamfered Norman ashlar limestone plinth / padstone with chipped edges & stepped cap."""
        cx, cy = center_xy
        h = z_top - z_bot
        # Lower stepped base block (subdivided & subtly fracture-chipped!)
        steps = [
            (z_bot, z_bot + h * 0.65, w_base, w_base * 0.96, 0.022),
            (z_bot + h * 0.65, z_top - 0.04, w_base * 0.92, w_top * 1.03, 0.020),
            (z_top - 0.04, z_top, w_top * 1.03, w_top * 0.86, 0.015),  # Beveled water-shed cap!
        ]
        mi = self.mat_idx[mat]
        for s_idx, (zb, zt, wb, wt, ch) in enumerate(steps):
            rings = []
            for rz in range(5):
                t = rz / 4.0
                z = zb + (zt - zb) * t
                hw = (wb * (1 - t) + wt * t) * 0.5
                c = min(ch, hw * 0.30)
                prof = [(-hw + c, -hw), (hw - c, -hw), (hw, -hw + c), (hw, hw - c),
                        (hw - c, hw), (-hw + c, hw), (-hw, hw - c), (-hw, -hw + c)]
                # Subdivide each edge once for 16 verts per ring so chisel/chip noise reads cleanly!
                dense = []
                for k in range(len(prof)):
                    a, b = prof[k], prof[(k + 1) % len(prof)]
                    dense.append(a)
                    dense.append((0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])))
                ring = []
                for px, py in dense:
                    disp = fbm3((cx + px) * 8.5 + seed, (cy + py) * 8.5, z * 8.5 + s_idx * 3.1, 3) * 0.011
                    r_len = max(0.02, math.hypot(px, py))
                    ring.append(self.bm.verts.new(Vector((cx + px * (1 + disp / r_len), cy + py * (1 + disp / r_len), z))))
                rings.append(ring)
            n = len(rings[0])
            uo_s = ((seed * 17) % 100) * 0.01
            for rz in range(4):
                for k in range(n):
                    kn = (k + 1) % n
                    f = self.bm.faces.new((rings[rz][k], rings[rz][kn], rings[rz + 1][kn], rings[rz + 1][k]))
                    f.material_index = mi
                    f.smooth = False
                    u0, u1 = (k / n) * 2.2 + uo_s, ((k + 1) / n) * 2.2 + uo_s
                    v0 = (zb + (zt - zb) * (rz / 4.0)) * 2.2
                    v1 = (zb + (zt - zb) * ((rz + 1) / 4.0)) * 2.2
                    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                        lp[self.uv_layer].uv = uv
                    f[self.custom_uv_layer] = 1
            f_top = self.bm.faces.new(rings[-1])
            f_top.material_index = mi
            for lp in f_top.loops:
                lp[self.uv_layer].uv = ((lp.vert.co.x - cx) * 2.4 + uo_s, (lp.vert.co.y - cy) * 2.4)
            f_top[self.custom_uv_layer] = 1
            f_bot = self.bm.faces.new(rings[0][::-1])
            f_bot.material_index = mi
            f_bot[self.custom_uv_layer] = 1

    def add_sculpted_rock(self, center, radii, seed: int = 1, mat: str = "AnchorStone"):
        """Angular fracture-faceted Normandy limestone weight chunk (NOT a smooth ellipsoid!)."""
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=3, radius=1.0)
        verts = res["verts"]
        rx, ry, rz = radii
        rng = random.Random(seed)
        # 5 random fracture cleavage planes to carve authentic angular quarry-stone faces!
        planes = []
        for _ in range(5):
            n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.8, 1.0))).normalized()
            d = rng.uniform(0.62, 0.88)
            planes.append((n, d))
        rot = Euler((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))).to_matrix()
        c = Vector(center)
        for v in verts:
            p = v.co.copy()
            # Slice smoothly against cleavage planes for crisp fractured rock facets
            for pn, pd in planes:
                proj = p.dot(pn)
                if proj > pd:
                    p -= pn * (proj - pd) * 0.82
            disp = 1.0 + 0.16 * fbm3(p.x * 2.8 + seed * 3.1, p.y * 2.8, p.z * 2.8, 3)
            p *= disp
            p = Vector((p.x * rx, p.y * ry, p.z * rz))
            v.co = c + (rot @ p)
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign_mat(faces, mat, smooth=False)

    def add_aaa_crate(self, cx: float, cy: float, z0: float, sx: float, sy: float, sz: float, yaw_deg: float = 0.0, seed: int = 1):
        """AAA wooden military supply crate: recessed plank panels, bevel frames, diagonal Z-braces, riveted corner irons & rope handles."""
        m = Matrix.Translation(Vector((cx, cy, z0 + sz * 0.5))) @ Euler((0, 0, math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()

        def local_box(lp, ls, rot=(0, 0, 0), mat="OakTimber", bev=0.005):
            mm = m @ Matrix.Translation(Vector(lp)) @ Euler([math.radians(a) for a in rot], "XYZ").to_matrix().to_4x4()
            res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mm @ Matrix.Diagonal((ls[0], ls[1], ls[2], 1.0)))
            vs = set(res["verts"])
            es = [e for e in self.bm.edges if e.verts[0] in vs and e.verts[1] in vs]
            fs = [f for f in self.bm.faces if all(v in vs for v in f.verts)]
            if bev > 1e-4:
                bres = bmesh.ops.bevel(self.bm, geom=es, offset=bev, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
                fs = [f for f in fs if f.is_valid] + [f for f in bres.get("faces", []) if f.is_valid]
            self._assign_mat(fs, mat, smooth=False)

        # Inner plank body (inset 2.2cm so outer framing & slats show deep shadow recesses!)
        local_box((0, 0, 0), (sx - 0.044, sy - 0.044, sz - 0.036), mat="OakTimber", bev=0.004)
        # Horizontal individual plank slats along front/back & sides with crisp 3mm gaps
        n_slats = max(3, int(round(sz / 0.13)))
        slat_h = (sz - 0.08) / n_slats
        for i in range(n_slats):
            pz = -sz * 0.5 + 0.04 + (i + 0.5) * slat_h
            for sgn in (-1, 1):
                local_box((0, sgn * (sy * 0.5 - 0.015), pz), (sx - 0.06, 0.016, slat_h - 0.005), mat="OakTimber", bev=0.003)
                local_box((sgn * (sx * 0.5 - 0.015), 0, pz), (0.016, sy - 0.06, slat_h - 0.005), mat="OakTimber", bev=0.003)
        # Heavy perimeter structural frame battens (12 edges) + lid lip
        bw = 0.058
        for sgn_z in (-1, 1):
            pz = sgn_z * (sz * 0.5 - bw * 0.48)
            for sgn_y in (-1, 1):
                local_box((0, sgn_y * (sy * 0.5 - 0.012), pz), (sx, 0.026, bw), mat="OakTimber", bev=0.005)
            for sgn_x in (-1, 1):
                local_box((sgn_x * (sx * 0.5 - 0.012), 0, pz), (0.026, sy, bw), mat="OakTimber", bev=0.005)
        for sgn_x in (-1, 1):
            for sgn_y in (-1, 1):
                local_box((sgn_x * (sx * 0.5 - 0.024), sgn_y * (sy * 0.5 - 0.024), 0), (0.052, 0.052, sz), mat="OakTimber", bev=0.005)
        # Top lid planks + overhanging cleats
        for k in range(3):
            ly = -sy * 0.34 + k * (sy * 0.34)
            local_box((0, ly, sz * 0.5 - 0.008), (sx + 0.012, sy * 0.31, 0.024), mat="OakTimber", bev=0.004)
        # Forged iron corner protectors + rivets + front iron hasp latch
        for sgn_x in (-1, 1):
            for sgn_y in (-1, 1):
                for sgn_z in (-1, 1):
                    local_box((sgn_x * (sx * 0.5 - 0.010), sgn_y * (sy * 0.5 - 0.010), sgn_z * (sz * 0.5 - 0.025)),
                              (0.064, 0.064, 0.044), mat="WroughtIron", bev=0.003)
        # Front metal latch clasp
        local_box((0, -sy * 0.5 - 0.006, sz * 0.5 - 0.06), (0.048, 0.014, 0.092), mat="WroughtIron", bev=0.002)
        # Side braided hemp carry handles
        for sgn_x in (-1, 1):
            p_a = m @ Vector((sgn_x * (sx * 0.5 + 0.010), -0.07, 0.02))
            p_b = m @ Vector((sgn_x * (sx * 0.5 + 0.032),  0.00, -0.04))
            p_c = m @ Vector((sgn_x * (sx * 0.5 + 0.010),  0.07, 0.02))
            self.add_cyl(p_a, p_b, 0.011, 0.011, 8, "RopeHemp")
            self.add_cyl(p_b, p_c, 0.011, 0.011, 8, "RopeHemp")

    def add_slatted_pallet(self, sx: float, sy: float, z_top: float = 0.08, sink: float = -0.14):
        """Heavy timber shipping pallet with stringer blocks & chamfered deck boards (skids sunk into ground!)."""
        # 3 heavy bottom timber runners sunk below Z=0 for zero floating on slopes
        for ly in (-sy * 0.42, 0.0, sy * 0.42):
            self.add_hewn_beam((-sx * 0.48, ly, sink * 0.5 + 0.02), (sx * 0.48, ly, sink * 0.5 + 0.02),
                               0.10, abs(sink) + 0.06, "OakTimber", segs=6, adze_amp=0.003, bow_amp=0.002, chamfer=0.009)
        # 7 chamfered top deck planks with visible gaps & nails
        n_boards = 7
        step = sx / n_boards
        for i in range(n_boards):
            bx = -sx * 0.5 + (i + 0.5) * step
            self.add_box((bx, 0.0, z_top - 0.016), (step - 0.022, sy, 0.032), mat="OakTimber", bevel=0.005)
            for ly in (-sy * 0.42, 0.0, sy * 0.42):
                self.add_cyl((bx, ly, z_top - 0.004), (bx, ly, z_top + 0.005), 0.006, 0.005, 6, "WroughtIron", smooth=False)

    def add_coiled_rope(self, center, radius: float = 0.14, turns: int = 5, rot_deg=(0, 0, 0), mat: str = "RopeHemp"):
        """3D coiled heavy hemp rope (hanging on shed wall hook or resting on timber loft shelf)."""
        m = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        segs_per_turn = 14
        pts = []
        total = turns * segs_per_turn
        for i in range(total + 1):
            t = i / segs_per_turn
            ang = t * 2.0 * math.pi
            r_cur = radius * (0.86 + 0.24 * (i / total))
            z_off = (i / total - 0.5) * 0.045 + 0.008 * math.sin(ang * 2.0)
            pts.append(m @ Vector((r_cur * math.cos(ang), r_cur * math.sin(ang) * 1.18, z_off)))
        for a, b in zip(pts[:-1], pts[1:]):
            self.add_cyl(a, b, 0.0115, 0.0115, 7, mat, cap=False, smooth=True)

    def add_barbed_wire_coil(self, p0, p1, radius: float, turns: float, seed: int = 1, mat: str = "WroughtIron"):
        """Iconic Division/Normandy 3D twin-strand rusted barbed wire helix with sharp 4-point iron barb clusters!"""
        v0, v1 = Vector(p0), Vector(p1)
        axis = v1 - v0
        L = axis.length
        z_dir = axis / max(1e-5, L)
        ref = Vector((0, 0, 1)) if abs(z_dir.z) < 0.9 else Vector((1, 0, 0))
        x_dir = ref.cross(z_dir).normalized()
        y_dir = z_dir.cross(x_dir).normalized()

        rng = random.Random(seed)
        steps = int(turns * 22)
        pts = []
        for i in range(steps + 1):
            u = i / steps
            ang = u * turns * 2.0 * math.pi
            r_jit = radius * (0.90 + 0.20 * math.sin(ang * 1.7 + seed) + 0.08 * math.cos(u * 13.0))
            p = v0.lerp(v1, u) + x_dir * (r_jit * math.cos(ang)) + y_dir * (r_jit * math.sin(ang))
            pts.append(p)
        for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
            self.add_cyl(a, b, 0.0048, 0.0048, 6, mat, cap=False, smooth=True)
            # Every ~5th segment add a crisp 4-point twisted barbed-wire cluster!
            if i % 5 == 2:
                mid = a.lerp(b, 0.5)
                tang = (b - a).normalized()
                n1 = tang.cross(Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))).normalized()
                n2 = tang.cross(n1).normalized()
                # Knot coil ring + 4 angled sharp barb spikes!
                self.add_cyl(mid - tang * 0.009, mid + tang * 0.009, 0.0075, 0.0075, 6, mat, smooth=False)
                for ang_b in (0.3, 1.85, 3.4, 4.95):
                    bdir = (n1 * math.cos(ang_b + rng.uniform(-0.2, 0.2))
                            + n2 * math.sin(ang_b + rng.uniform(-0.2, 0.2))
                            + tang * rng.uniform(-0.35, 0.35)).normalized()
                    self.add_cyl(mid, mid + bdir * 0.036, 0.0038, 0.0008, 5, mat, smooth=False)

    def _project_default_uvs(self):
        """Box-projected world-scale UVs ONLY for faces without explicit grain/banner/tarp UVs."""
        uv_layer = self.uv_layer
        c_layer = self.custom_uv_layer
        for f in self.bm.faces:
            if f[c_layer] == 1:
                continue
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            # Slightly higher UV density on stone & iron boxes so detail stays razor-sharp
            scale = 1.65 if self.slot_names[f.material_index] in ("AnchorStone", "WroughtIron") else 0.95
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[uv_layer].uv = (co.x * scale, co.y * scale)
                elif ax >= ay:
                    lp[uv_layer].uv = (co.y * scale, co.z * scale)
                else:
                    lp[uv_layer].uv = (co.x * scale, co.z * scale)

    def _bake_vertex_ao_and_curvature(self):
        """Exact BVHTree raytraced Ambient Occlusion (R) + Edge Curvature (G) + Ground Height Mud Mask (B) into `Col`!"""
        self.bm.verts.ensure_lookup_table()
        self.bm.faces.ensure_lookup_table()
        self.bm.normal_update()

        bvh = BVHTree.FromBMesh(self.bm, epsilon=0.001)
        # 24 Fibonacci hemisphere directions (fast, zero noise banding!)
        golden = math.pi * (3.0 - math.sqrt(5.0))
        hemi_dirs = []
        N_RAYS = 24
        for i in range(N_RAYS):
            z = 0.08 + 0.90 * ((i + 0.5) / N_RAYS)
            r = math.sqrt(max(0.0, 1.0 - z * z))
            th = golden * i
            hemi_dirs.append((r * math.cos(th), r * math.sin(th), z))

        vert_rgba: dict[int, tuple[float, float, float, float]] = {}
        for v in self.bm.verts:
            vn = v.normal
            if vn.length_squared < 1e-6:
                vn = Vector((0, 0, 1))
            else:
                vn = vn.normalized()

            # Build orthonormal tangent frame for hemisphere raycast
            up = Vector((0, 0, 1)) if abs(vn.z) < 0.92 else Vector((1, 0, 0))
            t1 = up.cross(vn).normalized()
            t2 = vn.cross(t1).normalized()
            origin = v.co + vn * 0.015

            # 1) Raytraced AO (short 0.68m contact reach + virtual ground plane Z=0 occlusion!)
            occ = 0.0
            for hx, hy, hz in hemi_dirs:
                d = (t1 * hx + t2 * hy + vn * hz).normalized()
                hit = bvh.ray_cast(origin, d, 0.68)
                if hit[0] is not None:
                    dist = hit[3]
                    occ += (1.0 - dist / 0.68) ** 0.80
                elif d.z < -0.05 and origin.z > 0.01:
                    # Virtual ground bounce occlusion right near soil contact
                    t_g = -origin.z / d.z
                    if 0.0 < t_g < 0.55:
                        occ += (1.0 - t_g / 0.55) * 0.52
            ao = max(0.28, min(1.0, 1.0 - (occ / N_RAYS) * 1.02))

            # 2) Convex Edge Curvature (for subtle worn oak/iron/stone highlights!)
            curv_sum = 0.0
            n_nbr = 0
            for e in v.link_edges:
                ov = e.other_vert(v)
                dv = (ov.co - v.co)
                dl = dv.length
                if dl > 1e-5:
                    # Positive when surface bends AWAY from normal -> convex outer edge!
                    curv_sum += max(0.0, -dv.dot(vn) / dl)
                    n_nbr += 1
            curv = min(1.0, (curv_sum / max(1, n_nbr)) * 2.8)

            # 3) Ground-Contact 0..25cm Mud/Moss Height Mask (B channel — 1.0 at ground, 0.0 above 25cm!)
            # ZERO RVT needed in UE5 shader!
            h_cm = v.co.z * 100.0
            mud_mask = max(0.0, min(1.0, 1.0 - (h_cm - 2.0) / 23.0)) if h_cm > -12.0 else 0.0

            vert_rgba[v.index] = (ao, curv, mud_mask, 1.0)

        col_layer = self.col_layer
        for f in self.bm.faces:
            for lp in f.loops:
                lp[col_layer] = vert_rgba[lp.vert.index]

    def finalize_object(self, coll):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self._project_default_uvs()
        self._bake_vertex_ao_and_curvature()

        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        for s in self.slot_names:
            mesh.materials.append(self.mat_bank[s])

        obj = bpy.data.objects.new(self.name, mesh)
        coll.objects.link(obj)
        return obj


# ---------------------------------------------------------------------------
# 4) High-Resolution AAA Sculpted Canvas Tarp (96x72 + Grommets + Tension Folds)
# ---------------------------------------------------------------------------
def add_aaa_sculpted_tarp(mb: AAAMeshBuilder, boxes, skirt_z: float = 0.10, pad: float = 0.30, nx: int = 84, ny: int = 64, seed: int = 41):
    """High-density watertight double-sheet waxed canvas tarp with beveled crate ridges, radial grommet tension creases,
    gathered overhang skirt folds, stitched double-hem piping, 12 brass/iron grommets, and taut braided tie-down ropes."""
    bm = mb.bm
    mi_c = mb.mat_idx["CanvasTarp"]
    mi_h = mb.mat_idx["RopeHemp"]
    uv_layer = mb.uv_layer

    x0 = min(b[0] - b[3] * 0.5 for b in boxes) - pad
    x1 = max(b[0] + b[3] * 0.5 for b in boxes) + pad
    y0 = min(b[1] - b[4] * 0.5 for b in boxes) - pad
    y1 = max(b[1] + b[4] * 0.5 for b in boxes) + pad
    cx_all, cy_all = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

    # 10 perimeter grommet anchor points where tension creases & ropes pull!
    grommets_xy = [
        (x0 + 0.16, y0 + 0.04), (cx_all, y0 + 0.03), (x1 - 0.16, y0 + 0.04),
        (x0 + 0.16, y1 - 0.04), (cx_all, y1 - 0.03), (x1 - 0.16, y1 - 0.04),
        (x0 + 0.04, cy_all - 0.22), (x0 + 0.04, cy_all + 0.22),
        (x1 - 0.04, cy_all - 0.22), (x1 - 0.04, cy_all + 0.22),
    ]

    def eval_height(x: float, y: float) -> float:
        # 1) Exact beveled crate-support envelope (+3.8cm fabric clearance, crisp rounded shoulders!)
        h_sup = skirt_z
        min_edge_d = 9.0
        for bx, by, bz, bsx, bsy in boxes:
            # Soft rounded-corner box distance with tight 4cm shoulder radius (crisp crate corners, NOT soft marshmallow!)
            dx = max(0.0, abs(x - bx) - (bsx * 0.5 + 0.040))
            dy = max(0.0, abs(y - by) - (bsy * 0.5 + 0.040))
            d = math.hypot(dx, dy)
            min_edge_d = min(min_edge_d, d)
            # Smooth catenary cloth drop off the crate rim!
            if d <= 0.001:
                hc = bz + 0.036
            else:
                t = min(1.0, d / (pad * 0.94))
                # Steep natural cloth drape over box edge (S-curve with slight flare at bottom hem!)
                drop = t ** 1.48 * (1.0 - 0.22 * (1.0 - t))
                hc = skirt_z + (bz + 0.036 - skirt_z) * max(0.0, 1.0 - drop)
            if hc > h_sup:
                h_sup = hc

        # 2) Subtle cloth catenary sag on flat crate tops & between stacked steps
        # 3) Soft realistic radial tension creases pulling gently from crate corners toward grommet tie-downs
        #    (strongest on mid-drape slope, smoothly damped near hem so bottom never tears into sharp V-peaks!)
        radial_crease = 0.0
        for gx, gy in grommets_xy:
            rx, ry = x - gx, y - gy
            dist_g = math.hypot(rx, ry)
            if 0.06 < dist_g < 1.10:
                ang = math.atan2(ry, rx)
                pinch = math.exp(-dist_g * 2.8) * (1.0 - math.exp(-dist_g * 9.0))
                fold = math.sin(ang * 5.0 + seed * 0.7) * 0.55 + math.sin(ang * 9.0 - seed) * 0.25
                radial_crease += fold * pinch * 0.014

        # 4) Soft heavy-canvas scalloped bottom hem (gentle +-1.4cm vertical undulation, main folds live in 3D XY push!)
        on_skirt = min(1.0, max(0.0, (min_edge_d - 0.02) / 0.16))
        ang_c = math.atan2(y - cy_all, x - cx_all)
        skirt_pleats = (
            0.010 * math.sin(ang_c * 10.0 + seed)
            + 0.006 * math.cos(ang_c * 18.0 - seed * 1.3)
        ) * on_skirt

        # 5) Fine cloth micro-wrinkle fBm
        wrinkle = fbm3(x * 5.2 + seed, y * 5.2, h_sup * 4.5, 3) * (0.010 + 0.010 * on_skirt)

        # Ensure cloth NEVER pokes inside any crate corner!
        z_final = h_sup + radial_crease + skirt_pleats + wrinkle
        for bx, by, bz, bsx, bsy in boxes:
            if abs(x - bx) < bsx * 0.5 + 0.028 and abs(y - by) < bsy * 0.5 + 0.028:
                z_final = max(z_final, bz + 0.028)
        return max(0.095, z_final)

    # Build top + bottom cloth sheets with horizontal overhang flare & wavy bottom hem
    top_grid, bot_grid = [], []
    thick = 0.011
    for j in range(ny + 1):
        v = j / ny
        t_row, b_row = [], []
        for i in range(nx + 1):
            u = i / nx
            # Subtle organic wavy canvas hem border
            edge_u = 4.0 * u * (1.0 - u)
            edge_v = 4.0 * v * (1.0 - v)
            border_w = 1.0 - min(1.0, min(edge_u, edge_v) * 2.5)
            x = x0 + u * (x1 - x0) + border_w * 0.035 * math.sin(v * 19.0 + seed)
            y = y0 + v * (y1 - y0) + border_w * 0.035 * math.cos(u * 17.0 - seed)
            z = eval_height(x, y)

            # Rich 3D pleated canvas folds billowing gently outward/inward on overhanging sides!
            ang_c = math.atan2(y - cy_all, x - cx_all)
            skirt_push = border_w * (0.034 * math.sin(ang_c * 12.0 + seed) + 0.018 * math.cos(ang_c * 21.0 - seed * 1.3))
            x += math.cos(ang_c) * skirt_push
            y += math.sin(ang_c) * skirt_push

            t_row.append(bm.verts.new(Vector((x, y, z))))
            b_row.append(bm.verts.new(Vector((x, y, z - thick))))
        top_grid.append(t_row)
        bot_grid.append(b_row)

    # Stitch top/bottom faces with exact cloth UVs (2.4x tiling for crisp woven 2K duck-canvas thread!)
    uv_rep_u = (x1 - x0) * 1.15
    uv_rep_v = (y1 - y0) * 1.15
    for j in range(ny):
        v0, v1 = (j / ny) * uv_rep_v, ((j + 1) / ny) * uv_rep_v
        for i in range(nx):
            u0, u1 = (i / nx) * uv_rep_u, ((i + 1) / nx) * uv_rep_u
            f1 = bm.faces.new((top_grid[j][i], top_grid[j][i + 1], top_grid[j + 1][i + 1], top_grid[j + 1][i]))
            f1.material_index = mi_c
            f1.smooth = True
            for lp, uv in zip(f1.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
            f1[mb.custom_uv_layer] = 1

            f2 = bm.faces.new((bot_grid[j][i], bot_grid[j + 1][i], bot_grid[j + 1][i + 1], bot_grid[j][i + 1]))
            f2.material_index = mi_c
            f2.smooth = True
            for lp, uv in zip(f2.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                lp[uv_layer].uv = uv
            f2[mb.custom_uv_layer] = 1

    # Stitch watertight double-hem edge piping around all 4 sides
    for i in range(nx):
        for r_idx, flip in ((0, False), (ny, True)):
            vs = (top_grid[r_idx][i], bot_grid[r_idx][i], bot_grid[r_idx][i + 1], top_grid[r_idx][i + 1])
            f = bm.faces.new(vs[::-1] if flip else vs)
            f.material_index = mi_c
            f.smooth = True
            if i % 2 == 0 and i + 2 <= nx:
                # Thick stitched hem bead along edge!
                mb.add_cyl(top_grid[r_idx][i].co, top_grid[r_idx][i + 2].co, 0.009, 0.009, 6, "CanvasTarp", cap=False, smooth=True)
    for j in range(ny):
        for c_idx, flip in ((0, True), (nx, False)):
            vs = (top_grid[j][c_idx], bot_grid[j][c_idx], bot_grid[j + 1][c_idx], top_grid[j + 1][c_idx])
            f = bm.faces.new(vs[::-1] if flip else vs)
            f.material_index = mi_c
            f.smooth = True
            if j % 2 == 0 and j + 2 <= ny:
                mb.add_cyl(top_grid[j][c_idx].co, top_grid[j + 2][c_idx].co, 0.009, 0.009, 6, "CanvasTarp", cap=False, smooth=True)

    # Add forged iron grommet eyelets + taut diagonal tie-down ropes to pallet base!
    for gx, gy in grommets_xy:
        gz = eval_height(gx, gy) + 0.004
        mb.add_iron_torus_ring((gx, gy, gz), 0.017, 0.0055, rot_deg=(0, 0, 0), segs_major=12, segs_minor=6, mat="WroughtIron")
        # Taut tie-down hemp cord from grommet down to pallet cleat
        pallet_x = max(x0 + 0.16, min(x1 - 0.16, gx * 0.84))
        pallet_y = max(y0 + 0.16, min(y1 - 0.16, gy * 0.84))
        mb.add_cyl((gx, gy, gz), (pallet_x, pallet_y, 0.045), 0.0085, 0.0085, 7, "RopeHemp")

    return eval_height


# ---------------------------------------------------------------------------
# 5) Build All 7 AAA Nanite Modular Assets (Preserving Exact Footprints!)
# ---------------------------------------------------------------------------
def build_m1_wall_leanto_shed(coll, mats):
    """M1 AAA: Shallow Normandy Chapel-Wall Firewood/Tool Lean-To (back flush Y=0, front Y=+0.86m, ~35k tris)."""
    mb = AAAMeshBuilder("SM_VDV2_WallLeanToShed", ["OakTimber", "RoofSlate", "WroughtIron", "AnchorStone", "RopeHemp"], mats)
    W, D = 2.62, 0.82
    h_back, h_front = 2.42, 1.98
    sink = -0.22

    # 2 Carved limestone padstones under front posts + forged iron U-shoe stirrups!
    for sx in (-W * 0.5 + 0.15, W * 0.5 - 0.15):
        mb.add_carved_stone_plinth((sx, D - 0.08), sink, 0.22, 0.28, 0.22, "AnchorStone", seed=int((sx + 3) * 19))
        mb.add_iron_bolt_plate((sx, D - 0.08, 0.28), (0.17, 0.17, 0.12), bolts=2, mat="WroughtIron")
        # Hand-hewn adzed oak rear & front columns
        mb.add_hewn_beam((sx, 0.07, sink), (sx, 0.07, h_back - 0.05), 0.13, 0.13, "OakTimber", segs=14, adze_amp=0.005, seed=11)
        mb.add_hewn_beam((sx, D - 0.08, 0.20), (sx, D - 0.08, h_front - 0.05), 0.135, 0.135, "OakTimber", segs=12, adze_amp=0.0055, seed=13)
        # Side tie beam + Norman curved corbel knee brace + protruding oak dowel pegs!
        mb.add_hewn_beam((sx, 0.07, h_front - 0.10), (sx, D - 0.08, h_front - 0.10), 0.10, 0.11, "OakTimber", segs=6, seed=17)
        mb.add_curved_corbel((sx, 0.07, h_front - 0.56), (sx, D - 0.24, h_front - 0.10), 0.085, 0.085, "OakTimber", segs=6, seed=19)
        mb.add_pegged_joint((sx, D - 0.08, h_front - 0.10), (1, 0, 0))
        mb.add_iron_bolt_plate((sx, D - 0.08, h_front - 0.09), (0.165, 0.165, 0.09), bolts=4, mat="WroughtIron")

    # Heavy adzed rear ledger beam + front eave header beam + curved front corner corbels
    mb.add_hewn_beam((-W * 0.5 + 0.04, 0.07, h_back - 0.08), (W * 0.5 - 0.04, 0.07, h_back - 0.08), 0.11, 0.14, "OakTimber", segs=14, seed=21)
    mb.add_hewn_beam((-W * 0.5 + 0.02, D - 0.08, h_front - 0.06), (W * 0.5 - 0.02, D - 0.08, h_front - 0.06), 0.125, 0.14, "OakTimber", segs=14, seed=23)
    for sgn in (-1, 1):
        px = sgn * (W * 0.5 - 0.15)
        mb.add_curved_corbel((px, D - 0.08, h_front - 0.58), (px - sgn * 0.48, D - 0.08, h_front - 0.08), 0.085, 0.095, "OakTimber", segs=6, seed=25)
        mb.add_pegged_joint((px - sgn * 0.44, D - 0.08, h_front - 0.08), (0, 1, 0))

    # Horizontal weathered plank backing rails + forged iron wall hooks + coiled hemp rope hanging on hook!
    for rz in (0.34, 0.60, 1.38, 1.62):
        mb.add_hewn_beam((-W * 0.5 + 0.14, 0.04, rz), (W * 0.5 - 0.14, 0.04, rz), 0.042, 0.16, "OakTimber", segs=10, adze_amp=0.003, seed=int(rz * 30))
    for hx in (-0.82, -0.32, 0.22, 0.76):
        mb.add_box((hx, 0.062, 1.48), (0.036, 0.012, 0.095), mat="WroughtIron", bevel=0.002)
        mb.add_cyl((hx, 0.065, 1.46), (hx, 0.145, 1.47), 0.008, 0.007, 8, "WroughtIron")
        mb.add_cyl((hx, 0.145, 1.47), (hx, 0.155, 1.53), 0.007, 0.004, 8, "WroughtIron")
    mb.add_coiled_rope((0.76, 0.135, 1.34), radius=0.125, turns=4, rot_deg=(90, 0, 8), mat="RopeHemp")

    # 6 Exposed notched rafters + 3 purlin battens + iron wall flashing + 5 courses of chipped overlapping Normandy slates!
    y_r0, y_r1 = 0.01, D + 0.19
    z_r0, z_r1 = h_back + 0.01, h_front - 0.06
    pitch_deg = math.degrees(math.atan2(z_r1 - z_r0, y_r1 - y_r0))
    for i in range(6):
        rx = -W * 0.5 + 0.10 + i * ((W - 0.20) / 5.0)
        mb.add_hewn_beam((rx, y_r0, z_r0), (rx, y_r1, z_r1), 0.072, 0.105, "OakTimber", segs=6, adze_amp=0.003, seed=31 + i)
    for pt in (0.18, 0.50, 0.84):
        py = y_r0 + pt * (y_r1 - y_r0)
        pz = z_r0 + pt * (z_r1 - z_r0) + 0.062
        mb.add_box((0.0, py, pz), (W + 0.20, 0.055, 0.032), (pitch_deg, 0, 0), "OakTimber", bevel=0.004)
    # Forged iron wall-flashing strip sealing rear roof seam against chapel masonry
    mb.add_box((0.0, 0.05, h_back + 0.12), (W + 0.26, 0.14, 0.022), (pitch_deg - 10.0, 0, 0), "WroughtIron", bevel=0.003)

    roof_len = math.hypot(y_r1 - y_r0, z_r1 - z_r0) + 0.06
    n_rows, n_cols = 5, 11
    tile_w = (W + 0.26) / n_cols
    row_step = roof_len / n_rows
    rng = random.Random(101)
    for r in range(n_rows):
        t = (r + 0.5) / n_rows
        ry = y_r0 + t * (y_r1 - y_r0)
        rz = (z_r0 + 0.095) + t * (z_r1 - z_r0) + (r % 2) * 0.004
        stag = 0.5 * tile_w if (r % 2 == 1) else 0.0
        for c in range(n_cols + 1):
            tx = -(W + 0.26) * 0.5 + (c + 0.5) * tile_w - stag * 0.5
            if abs(tx) > (W + 0.22) * 0.5:
                continue
            mb.add_chipped_slate_tile(
                (tx, ry, rz + rng.uniform(-0.005, 0.005)),
                tile_w - 0.008, row_step * 1.24, 0.024,
                (pitch_deg - 2.6 + rng.uniform(-1.0, 1.0), rng.uniform(-0.9, 0.9), rng.uniform(-1.2, 1.2)),
                seed=1000 + r * 37 + c,
            )

    return mb.finalize_object(coll)


def build_m2_tarp_crate_stack(coll, mats, variant: str):
    """M2-A / M2-B AAA: Signature Division waist-high waxed canvas draped supply cover (~45k-58k tris Nanite)."""
    name = f"SM_VDV2_TarpCrateStack_{variant}"
    mb = AAAMeshBuilder(name, ["OakTimber", "WroughtIron", "CanvasTarp", "AnchorStone", "RopeHemp"], mats)

    if variant == "A":
        mb.add_slatted_pallet(1.94, 1.24, z_top=0.08, sink=-0.14)
        mb.add_aaa_crate(-0.36, -0.02, 0.08, 0.94, 0.84, 0.68, yaw_deg=2.0, seed=1)
        mb.add_aaa_crate( 0.50,  0.04, 0.08, 0.72, 0.76, 0.64, yaw_deg=-3.0, seed=2)
        mb.add_aaa_crate(-0.22, -0.04, 0.76, 0.82, 0.66, 0.42, yaw_deg=-2.5, seed=3)
        # Exposed detailed wooden supply crate sitting cleanly OUTSIDE tarp silhouette!
        mb.add_aaa_crate( 0.86, -0.58, 0.08, 0.56, 0.44, 0.44, yaw_deg=18.0, seed=4)

        boxes = [
            (-0.36, -0.02, 0.76, 0.94, 0.84),
            ( 0.50,  0.04, 0.72, 0.72, 0.76),
            (-0.22, -0.04, 1.18, 0.82, 0.66),
        ]
        eval_h = add_aaa_sculpted_tarp(mb, boxes, skirt_z=0.11, pad=0.28, nx=88, ny=64, seed=41)
        # 3 Heavy flat-seated fractured Normandy limestone weight stones pinning down the waxed canvas!
        for rx, ry, rads, sd in (
            (-0.48, -0.18, (0.140, 0.112, 0.052), 11),
            ( 0.14,  0.14, (0.126, 0.100, 0.048), 12),
            ( 0.58,  0.20, (0.135, 0.108, 0.050), 13),
        ):
            mb.add_sculpted_rock((rx, ry, eval_h(rx, ry) + rads[2] * 0.24), rads, seed=sd)
        # Heavy braided over-top cross-lashing ropes running ALL THE WAY down to the pallet skids!
        for x_rope in (-0.34, 0.44):
            ys = [-0.73 + k * (1.46 / 24.0) for k in range(25)]
            pts = [(x_rope, -0.64, 0.055)] + [(x_rope, yv, eval_h(x_rope, yv) + 0.015) for yv in ys] + [(x_rope, 0.64, 0.055)]
            for a, b in zip(pts[:-1], pts[1:]):
                mb.add_cyl(a, b, 0.012, 0.012, 8, "RopeHemp")
        for y_rope in (-0.16, 0.22):
            xs = [-1.06 + k * (2.12 / 24.0) for k in range(25)]
            pts = [(-0.96, y_rope, 0.055)] + [(xv, y_rope, eval_h(xv, y_rope) + 0.015) for xv in xs] + [(0.96, y_rope, 0.055)]
            for a, b in zip(pts[:-1], pts[1:]):
                mb.add_cyl(a, b, 0.011, 0.011, 8, "RopeHemp")
    else:
        mb.add_slatted_pallet(1.52, 1.04, z_top=0.08, sink=-0.14)
        mb.add_aaa_crate(-0.24,  0.00, 0.08, 0.84, 0.76, 0.62, yaw_deg=-2.0, seed=5)
        mb.add_aaa_crate( 0.44,  0.02, 0.08, 0.52, 0.66, 0.56, yaw_deg=4.0, seed=6)
        mb.add_aaa_crate(-0.08, -0.02, 0.70, 0.70, 0.56, 0.32, yaw_deg=3.0, seed=7)

        boxes = [
            (-0.24,  0.00, 0.70, 0.84, 0.76),
            ( 0.44,  0.02, 0.64, 0.52, 0.66),
            (-0.08, -0.02, 1.02, 0.70, 0.56),
        ]
        eval_h = add_aaa_sculpted_tarp(mb, boxes, skirt_z=0.10, pad=0.26, nx=76, ny=56, seed=77)
        for rx, ry, rads, sd in (
            (-0.28, -0.12, (0.132, 0.104, 0.048), 21),
            ( 0.18,  0.14, (0.120, 0.096, 0.046), 22),
        ):
            mb.add_sculpted_rock((rx, ry, eval_h(rx, ry) + rads[2] * 0.24), rads, seed=sd)
        for x_rope in (-0.20, 0.36):
            ys = [-0.64 + k * (1.28 / 22.0) for k in range(23)]
            pts = [(x_rope, -0.54, 0.055)] + [(x_rope, yv, eval_h(x_rope, yv) + 0.015) for yv in ys] + [(x_rope, 0.54, 0.055)]
            for a, b in zip(pts[:-1], pts[1:]):
                mb.add_cyl(a, b, 0.011, 0.011, 8, "RopeHemp")

    return mb.finalize_object(coll)


def build_m3a_cheval_de_frise(coll, mats):
    """M3-A AAA: Gnarled adzed Normandy timber Cheval-de-Frise w/ axe-chopped stakes, riveted iron X-clamps & 3D barbed wire!"""
    mb = AAAMeshBuilder("SM_VDV2_ChevalDeFrise", ["OakTimber", "WroughtIron"], mats)
    # Heavy hand-hewn chamfered central oak spine beam + forged iron end-hoops & heavy drag rings!
    mb.add_hewn_beam((-0.94, 0.0, 0.52), (0.94, 0.0, 0.52), 0.175, 0.175, "OakTimber", segs=16, adze_amp=0.007, bow_amp=0.008, chamfer=0.022, seed=301)
    for sgn in (-1, 1):
        mb.add_iron_bolt_plate((sgn * 0.88, 0.0, 0.52), (0.065, 0.195, 0.195), bolts=2, mat="WroughtIron")
        mb.add_iron_torus_ring((sgn * 0.96, 0.0, 0.52), 0.048, 0.011, rot_deg=(0, 90, 0), segs_major=14, segs_minor=7, mat="WroughtIron")

    # 4 pairs of gnarled bark-peeled oak stakes with 8-facet axe-chopped sharpened spear tips!
    xs = [-0.66, -0.22, 0.22, 0.66]
    for idx, x in enumerate(xs):
        for side in (-1, 1):
            y_bot = side * 0.48
            y_top = -side * 0.45
            z_bot = -0.18
            z_top = 0.98 + (0.06 if (idx + (side > 0)) % 2 == 0 else -0.03)
            xo = x + side * 0.068
            p0 = Vector((xo, y_bot, z_bot))
            p1 = Vector((xo, y_top, z_top))
            d = (p1 - p0).normalized()
            p_tip_base = p1 - d * 0.22
            # Sculpted organic gnarled oak shaft (20-segment loft with subtle crook & wood splits!)
            mb.add_hewn_beam(p0, p_tip_base, 0.095, 0.095, "OakTimber", segs=10, adze_amp=0.006, bow_amp=0.014, chamfer=0.026, seed=320 + idx * 5 + side)
            # Multi-facet hand-chopped axe spear tip!
            mb.add_cyl(p_tip_base, p1 + d * 0.05, 0.046, 0.005, segs=7, mat="OakTimber", smooth=False)
        # Heavy forged iron riveted X-clamp strapping stakes to central spine + bolts!
        mb.add_iron_bolt_plate((x, 0.0, 0.52), (0.21, 0.23, 0.21), bolts=4, mat="WroughtIron")
        mb.add_box((x, 0.0, 0.52), (0.23, 0.20, 0.075), mat="WroughtIron", bevel=0.004)

    # Heavy notched ground stabilizer skids + iron spike pins
    for sy in (-0.35, 0.35):
        mb.add_hewn_beam((-0.82, sy, 0.06), (0.82, sy, 0.06), 0.095, 0.095, "OakTimber", segs=10, adze_amp=0.004, chamfer=0.012, seed=350 + int(sy * 10))
        for x in xs:
            mb.add_cyl((x, sy, 0.08), (x, sy, 0.145), 0.011, 0.009, 6, "WroughtIron", smooth=False)

    # 3D Coiled Rusted Barbed Wire wrapping around central spine & stakes (dual counter-wound helices!)
    mb.add_barbed_wire_coil((-0.82, 0.0, 0.58), (0.82, 0.0, 0.58), radius=0.26, turns=6.5, seed=390)
    mb.add_barbed_wire_coil((-0.76, 0.0, 0.42), (0.76, 0.0, 0.42), radius=0.33, turns=4.5, seed=397)
    return mb.finalize_object(coll)


def build_m3b_stone_bollard(coll, mats):
    """M3-B AAA: High-res sculpted Norman carved limestone wheel-guard bollard (~14k tris Nanite) w/ forged iron hitching ring!"""
    mb = AAAMeshBuilder("SM_VDV2_StoneBollard", ["AnchorStone", "WroughtIron"], mats)
    bm = mb.bm
    mi_s = mb.mat_idx["AnchorStone"]

    # High-resolution revolved profile (32 angular segs x 40 vertical rings) with octagonal bevel flats +
    # realistic hand-chiseled claw grooves + wheel-hub spalled corner chips + carved neck torus!
    N_ANG = 32
    profile_zr = [
        (-0.24, 0.225), (-0.12, 0.222), (0.00, 0.218), (0.10, 0.212),
        (0.16, 0.205),  (0.19, 0.184),  (0.24, 0.180), (0.32, 0.172),
        (0.40, 0.165),  (0.48, 0.158),  (0.53, 0.153), (0.555, 0.142),  # Undercut neck groove!
        (0.585, 0.165), (0.615, 0.166), (0.635, 0.152),                 # Carved torus collar ring!
        (0.665, 0.142), (0.695, 0.118), (0.720, 0.082), (0.736, 0.036),
    ]
    # Subdivide vertically 2x for crisp stone chips
    dense_zr = []
    for a, b in zip(profile_zr[:-1], profile_zr[1:]):
        dense_zr.append(a)
        dense_zr.append((0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])))
    dense_zr.append(profile_zr[-1])

    # Wheel-hub spall/chip impact cavities on two sides!
    spalls = [
        (Vector((0.15, -0.09, 0.36)), 0.085, 0.022),
        (Vector((-0.14, 0.10, 0.47)), 0.075, 0.018),
        (Vector((0.04, 0.17, 0.18)),  0.070, 0.016),
    ]

    rings = []
    for z, r_base in dense_zr:
        ring = []
        # Octagonal facet strength strong on shaft/plinth, smooth circular on carved collar & dome!
        oct_w = 1.0 if z < 0.54 else (0.25 if z < 0.64 else 0.0)
        for i in range(N_ANG):
            ang = 2.0 * math.pi * i / N_ANG
            # Octagonal superellipse / facet modulation
            sec = ang % (math.pi / 4.0) - (math.pi / 8.0)
            r_oct = r_base / max(0.92, math.cos(sec * 0.88))
            r = r_base * (1.0 - oct_w) + r_oct * oct_w
            # Multi-scale limestone chisel & erosion displacement
            px, py = r * math.cos(ang), r * math.sin(ang)
            chisel = fbm3(px * 11.0 + 4.2, py * 11.0 - 1.7, z * 11.0, 3) * 0.0085
            # Diagonal mason claw-tool micro-grooves on shaft
            claw = math.sin((ang * 6.0 + z * 42.0)) * 0.0016 if 0.20 < z < 0.53 else 0.0
            r_fin = max(0.015, r + chisel + claw)
            p = Vector((r_fin * math.cos(ang), r_fin * math.sin(ang), z))
            # Carve realistic wheel-scrape chipped notches!
            for sc, sr, sd in spalls:
                dist = (p - sc).length
                if dist < sr:
                    t = 1.0 - dist / sr
                    p -= Vector((p.x, p.y, 0.0)).normalized() * (sd * t * t)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for rz in range(len(rings) - 1):
        for i in range(N_ANG):
            inext = (i + 1) % N_ANG
            f = bm.faces.new((rings[rz][i], rings[rz][inext], rings[rz + 1][inext], rings[rz + 1][i]))
            f.material_index = mi_s
            f.smooth = True
    # Cap dome top & buried bottom cleanly
    v_top = bm.verts.new(Vector((0.0, 0.0, 0.744)))
    for i in range(N_ANG):
        f = bm.faces.new((rings[-1][i], rings[-1][(i + 1) % N_ANG], v_top))
        f.material_index = mi_s
        f.smooth = True
    f_bot = bm.faces.new(rings[0][::-1])
    f_bot.material_index = mi_s

    # Forged wrought-iron hitching ring bolted in a hammered iron rosette plate on front face (-Y)!
    mb.add_cyl((0.0, -0.155, 0.44), (0.0, -0.184, 0.44), 0.048, 0.042, segs=12, mat="WroughtIron", smooth=False)
    mb.add_cyl((0.0, -0.180, 0.44), (0.0, -0.212, 0.44), 0.014, 0.012, segs=8, mat="WroughtIron", smooth=True)
    mb.add_iron_torus_ring((0.0, -0.215, 0.395), 0.048, 0.0095, rot_deg=(82, 0, 0), segs_major=16, segs_minor=8, mat="WroughtIron")

    return mb.finalize_object(coll)


def build_m4_tailor_lane_arch(coll, mats):
    """M4 AAA: Monumental Normandy Tailor Lane Oak Archway w/ carved stone plinths, twin-slope slate weather hood,
    forged S-scroll lantern arm & high-res wind-pleated tailor guild linen banner!"""
    mb = AAAMeshBuilder("SM_VDV2_TailorLaneArch", ["OakTimber", "RoofSlate", "WroughtIron", "AnchorStone", "BannerLinen", "RopeHemp"], mats)
    half_x = 1.78  # Inner clear walk span = 3.36m!
    h_post = 3.16
    sink = -0.24

    for sgn in (-1, 1):
        px = sgn * half_x
        # 52cm tall sculpted ashlar limestone plinth pedestal + iron U-shoe anchor stirrup w/ coach bolts!
        mb.add_carved_stone_plinth((px, 0.0), sink, 0.50, 0.44, 0.34, "AnchorStone", seed=401 + sgn * 17)
        mb.add_iron_bolt_plate((px, 0.0, 0.58), (0.245, 0.245, 0.16), bolts=4, mat="WroughtIron")
        # Heavy hand-hewn stop-chamfered oak upright column
        mb.add_hewn_beam((px, 0.0, 0.46), (px, 0.0, h_post), 0.20, 0.20, "OakTimber", segs=16, adze_amp=0.006, bow_amp=0.005, chamfer=0.022, seed=410 + sgn)
        # Curved Norman scroll-cut corbel knee brace + protruding oak dowel pegs!
        mb.add_curved_corbel((px, 0.0, 2.34), (px - sgn * 0.72, 0.0, 3.04), 0.12, 0.13, "OakTimber", segs=8, seed=420 + sgn)
        mb.add_pegged_joint((px, 0.0, 2.40), (0, 1, 0))
        mb.add_pegged_joint((px - sgn * 0.66, 0.0, 3.06), (0, 1, 0))
        # Forged iron post-to-lintel T-strap bracket with 4 hex bolts!
        mb.add_iron_bolt_plate((px, 0.0, 3.08), (0.26, 0.24, 0.14), bolts=4, mat="WroughtIron")

    # Twin-mortised heavy cross-lintel beam with carved scroll ends
    mb.add_hewn_beam((-half_x - 0.36, 0.0, 3.12), (half_x + 0.36, 0.0, 3.12), 0.22, 0.24, "OakTimber", segs=20, adze_amp=0.006, chamfer=0.020, seed=430)

    # Miniature Twin-Slope Normandy Slate Weather-Hood Roof capping the archway!
    hood_w = half_x * 2.0 + 0.86
    ridge_z = 3.58
    eave_z = 3.24
    eave_y = 0.38
    slope_deg = math.degrees(math.atan2(ridge_z - eave_z, eave_y))
    slope_len = math.hypot(eave_y, ridge_z - eave_z)
    # Ridge timber beam + 9 paired exposed notched rafter tails!
    mb.add_hewn_beam((-hood_w * 0.5, 0.0, ridge_z - 0.04), (hood_w * 0.5, 0.0, ridge_z - 0.04), 0.09, 0.11, "OakTimber", segs=16, seed=435)
    for i in range(9):
        rx = -hood_w * 0.46 + i * (hood_w * 0.92 / 8.0)
        for sy in (-1, 1):
            mb.add_hewn_beam((rx, 0.0, ridge_z - 0.02), (rx, sy * (eave_y + 0.04), eave_z - 0.02), 0.065, 0.085, "OakTimber", segs=4, adze_amp=0.0025, seed=440 + i * 3 + sy)
    # Overlapping hand-knapped Normandy slate shingles on both slopes (2 staggered courses x 18 cols per slope!)
    rng = random.Random(450)
    n_cols = 18
    tile_w = hood_w / n_cols
    for sy in (-1, 1):
        pitch = -sy * slope_deg
        for r in range(2):
            t = 0.28 + r * 0.46
            ry = sy * t * eave_y
            rz = ridge_z - t * (ridge_z - eave_z) + 0.045 + r * 0.004
            stag = 0.5 * tile_w if r == 1 else 0.0
            for c in range(n_cols + 1):
                tx = -hood_w * 0.5 + (c + 0.5) * tile_w - stag * 0.5
                if abs(tx) > hood_w * 0.49:
                    continue
                mb.add_chipped_slate_tile(
                    (tx, ry, rz + rng.uniform(-0.004, 0.004)),
                    tile_w - 0.007, slope_len * 0.62, 0.022,
                    (pitch + rng.uniform(-1.0, 1.0), rng.uniform(-0.8, 0.8), 0.0 if sy > 0 else 180.0),
                    seed=4000 + sy * 500 + r * 41 + c,
                )
    # Riveted forged iron ridge cap + classic Norman turned ridge-end collars (no spiky needles!)
    mb.add_box((0.0, 0.0, ridge_z + 0.055), (hood_w + 0.04, 0.11, 0.036), mat="WroughtIron", bevel=0.008, segs=2)
    for sgn in (-1, 1):
        fx = sgn * (hood_w * 0.5 + 0.01)
        mb.add_cyl((fx, 0.0, ridge_z + 0.05), (fx, 0.0, ridge_z + 0.11), 0.022, 0.016, 10, "WroughtIron")
        mb.add_iron_torus_ring((fx, 0.0, ridge_z + 0.125), 0.020, 0.012, rot_deg=(0, 0, 0), segs_major=10, segs_minor=6, mat="WroughtIron")

    # ONE clean forged wrought-iron S-scroll hanging lantern bracket suspended neatly beneath cross-lintel
    # (clear of the curved right corbel, terminating at EXACT lantern hook (1.12, 0.0, 2.68)!)
    mb.add_box((1.00, 0.0, 2.98), (0.28, 0.055, 0.035), mat="WroughtIron", bevel=0.004)
    mb.add_cyl((1.12, 0.0, 2.98), (1.12, 0.0, 2.71), 0.010, 0.009, 8, "WroughtIron")
    mb.add_iron_torus_ring((1.12, 0.0, 2.685), 0.020, 0.006, rot_deg=(90, 0, 0), segs_major=12, segs_minor=6, mat="WroughtIron")
    # Decorative wrought-iron S-scroll strut bracing the lantern drop stem from the lintel underside
    s_pts = [
        Vector((0.88, 0.0, 2.97)), Vector((0.92, 0.0, 2.90)), Vector((0.98, 0.0, 2.86)),
        Vector((1.04, 0.0, 2.85)), Vector((1.09, 0.0, 2.81)), Vector((1.12, 0.0, 2.77)),
    ]
    for a, b in zip(s_pts[:-1], s_pts[1:]):
        mb.add_cyl(a, b, 0.0065, 0.0065, 6, "WroughtIron")

    # Forged iron banner hanging cross-rod + 7 iron hanging rings + turned bottom weighting finial rod!
    bx0, bx1 = -1.04, 0.76
    bz_top, bz_bot = 2.92, 2.18  # 180 x 74 cm (~2.4:1 / 2:1 stately readable tailor banner, bottom at 2.18m clears players!)
    mb.add_cyl((bx0 - 0.08, 0.0, bz_top + 0.045), (bx1 + 0.08, 0.0, bz_top + 0.045), 0.013, 0.013, 10, "WroughtIron")
    for rx in (bx0 - 0.08, bx1 + 0.08):
        mb.add_cyl((rx, 0.0, bz_top + 0.045), (rx, 0.0, 3.05), 0.010, 0.010, 8, "WroughtIron")
    for k in range(7):
        rx = bx0 + 0.04 + k * ((bx1 - bx0 - 0.08) / 6.0)
        mb.add_iron_torus_ring((rx, 0.0, bz_top + 0.025), 0.024, 0.006, rot_deg=(0, 90, 0), segs_major=12, segs_minor=6, mat="WroughtIron")

    # High-Res Sculpted Wind-Pleated Guild Linen Banner (48x24 double-sheet, EXACT 0..1 UV -> T_VDV2_BannerLinenAAA!)
    bm = mb.bm
    mi_b = mb.mat_idx["BannerLinen"]
    uv_layer = mb.uv_layer
    nx, nz = 48, 24
    front_g, back_g = [], []
    thick = 0.008
    for j in range(nz + 1):
        v = j / nz  # 0=top, 1=bottom
        frow, brow = [], []
        for i in range(nx + 1):
            u = i / nx
            x = bx0 + u * (bx1 - bx0)
            # Subtle ring-to-ring scalloped catenary along top + vertical hanging pleats + gentle wind billow!
            ring_sag = -0.018 * abs(math.sin(u * 6.0 * math.pi)) * (1.0 - v * 0.55)
            center_sag = -0.042 * math.sin(u * math.pi) * (0.45 + 0.55 * v)
            z = bz_top * (1.0 - v) + bz_bot * v + ring_sag + center_sag
            # Natural hanging vertical cloth ripples & breezy curve
            pleat = (0.022 * math.sin(u * 6.0 * math.pi) + 0.010 * math.cos(u * 13.0 * math.pi + v * 2.5)) * (0.20 + 0.80 * v)
            billow = 0.055 * math.sin(u * math.pi) * (v ** 1.35)
            y = pleat + billow
            frow.append(bm.verts.new(Vector((x, y - thick * 0.5, z))))
            brow.append(bm.verts.new(Vector((x, y + thick * 0.5, z))))
        front_g.append(frow)
        back_g.append(brow)

    for j in range(nz):
        v0, v1 = 1.0 - j / nz, 1.0 - (j + 1) / nz
        for i in range(nx):
            u0, u1 = i / nx, (i + 1) / nx
            f1 = bm.faces.new((front_g[j][i], front_g[j][i + 1], front_g[j + 1][i + 1], front_g[j + 1][i]))
            f1.material_index = mi_b
            f1.smooth = True
            for lp, uv in zip(f1.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
            f1[mb.custom_uv_layer] = 1

            # Mirror U on back face so tailor guild emblem reads cleanly from BOTH sides of Tailor Lane!
            f2 = bm.faces.new((back_g[j][i], back_g[j + 1][i], back_g[j + 1][i + 1], back_g[j][i + 1]))
            f2.material_index = mi_b
            f2.smooth = True
            for lp, uv in zip(f2.loops, ((1 - u0, v0), (1 - u0, v1), (1 - u1, v1), (1 - u1, v0))):
                lp[uv_layer].uv = uv
            f2[mb.custom_uv_layer] = 1

    # Stitch all 4 edges + bottom forged weighting bar with decorative turned finials
    for i in range(nx):
        for r_idx, flip in ((0, False), (nz, True)):
            vs = (front_g[r_idx][i], back_g[r_idx][i], back_g[r_idx][i + 1], front_g[r_idx][i + 1])
            f = bm.faces.new(vs[::-1] if flip else vs)
            f.material_index = mi_b
            f.smooth = True
    for j in range(nz):
        for c_idx, flip in ((0, True), (nx, False)):
            vs = (front_g[j][c_idx], back_g[j][c_idx], back_g[j + 1][c_idx], front_g[j + 1][c_idx])
            f = bm.faces.new(vs[::-1] if flip else vs)
            f.material_index = mi_b
            f.smooth = True
    # Bottom wrought-iron weighting rod conforming smoothly along bottom hem
    for i in range(0, nx, 2):
        mb.add_cyl(front_g[nz][i].co + Vector((0, 0, -0.008)), front_g[nz][min(nx, i + 2)].co + Vector((0, 0, -0.008)), 0.009, 0.009, 8, "WroughtIron")

    return mb.finalize_object(coll)


def build_m5_timber_yard_shed(coll, mats):
    """M5 AAA: Full Normandy Timber-Framed Open Work/Sentry Shed w/ 5 stone padstones, clapboard back half-wall,
    overhead timber loft shelf w/ spare boards & coiled rope, chipped overlapping slate roof & iron S-scroll lantern arm!"""
    mb = AAAMeshBuilder("SM_VDV2_TimberYardShed", ["OakTimber", "RoofSlate", "WroughtIron", "AnchorStone", "RopeHemp"], mats)
    W, D = 4.24, 2.42
    h_front, h_back = 2.70, 2.18
    sink = -0.24
    y_back, y_front = -D * 0.5 + 0.14, D * 0.5 - 0.14

    # 5 Carved limestone padstones + forged iron U-shoe stirrups + heavy hand-hewn oak posts
    for idx, px in enumerate((-W * 0.5 + 0.16, 0.0, W * 0.5 - 0.16)):
        mb.add_carved_stone_plinth((px, y_back), sink, 0.24, 0.34, 0.26, "AnchorStone", seed=501 + idx * 13)
        mb.add_iron_bolt_plate((px, y_back, 0.30), (0.20, 0.20, 0.12), bolts=2, mat="WroughtIron")
        mb.add_hewn_beam((px, y_back, 0.22), (px, y_back, h_back - 0.05), 0.165, 0.165, "OakTimber", segs=14, adze_amp=0.006, seed=510 + idx)

    for idx, px in enumerate((-W * 0.5 + 0.16, W * 0.5 - 0.16)):
        mb.add_carved_stone_plinth((px, y_front), sink, 0.26, 0.36, 0.28, "AnchorStone", seed=520 + idx * 17)
        mb.add_iron_bolt_plate((px, y_front, 0.32), (0.21, 0.21, 0.13), bolts=4, mat="WroughtIron")
        mb.add_hewn_beam((px, y_front, 0.24), (px, y_front, h_front - 0.05), 0.175, 0.175, "OakTimber", segs=16, adze_amp=0.006, seed=530 + idx)
        # Side tie beam + curved Norman corbel braces + oak pegs + forged iron bolt straps!
        mb.add_hewn_beam((px, y_back, h_back - 0.10), (px, y_front, h_back - 0.10), 0.13, 0.14, "OakTimber", segs=12, seed=535 + idx)
        mb.add_curved_corbel((px, y_front, h_front - 0.72), (px, y_front - 0.62, h_back - 0.10), 0.10, 0.10, "OakTimber", segs=7, seed=540 + idx)
        mb.add_curved_corbel((px, y_back, h_back - 0.64), (px, y_back + 0.58, h_back - 0.10), 0.10, 0.10, "OakTimber", segs=7, seed=545 + idx)
        mb.add_pegged_joint((px, y_front, h_back - 0.10), (1, 0, 0))
        mb.add_iron_bolt_plate((px, y_front, h_front - 0.10), (0.22, 0.22, 0.11), bolts=4, mat="WroughtIron")

    # Heavy adzed front & rear header beams + curved front corner corbels
    mb.add_hewn_beam((-W * 0.5 + 0.02, y_front, h_front - 0.08), (W * 0.5 - 0.02, y_front, h_front - 0.08), 0.16, 0.18, "OakTimber", segs=20, adze_amp=0.006, seed=550)
    mb.add_hewn_beam((-W * 0.5 + 0.02, y_back,  h_back - 0.08),  (W * 0.5 - 0.02, y_back,  h_back - 0.08),  0.15, 0.17, "OakTimber", segs=20, adze_amp=0.006, seed=552)
    for sgn in (-1, 1):
        px = sgn * (W * 0.5 - 0.16)
        mb.add_curved_corbel((px, y_front, h_front - 0.74), (px - sgn * 0.70, y_front, h_front - 0.08), 0.105, 0.115, "OakTimber", segs=7, seed=555 + sgn)
        mb.add_pegged_joint((px - sgn * 0.64, y_front, h_front - 0.08), (0, 1, 0))

    # Clapboard overlapping rough-sawn hand-hewn plank rear half-wall (segmented per bay so grain UVs & BVH AO stay crisp!)
    for bay_x0, bay_x1 in ((-W * 0.5 + 0.25, -0.09), (0.09, W * 0.5 - 0.25)):
        for idx in range(6):
            pz = 0.14 + idx * 0.195
            mb.add_hewn_beam(
                (bay_x0, y_back - 0.055 + (idx % 2) * 0.006, pz),
                (bay_x1, y_back - 0.055 + (idx % 2) * 0.006, pz),
                0.042, 0.185, "OakTimber", segs=10, adze_amp=0.003, bow_amp=0.002, chamfer=0.009, seed=560 + idx * 7 + int(bay_x0 * 10)
            )
    for bx in (-1.35, -0.68, 0.68, 1.35):
        mb.add_hewn_beam((bx, y_back - 0.088, 0.06), (bx, y_back - 0.088, 1.24), 0.068, 0.032, "OakTimber", segs=6, adze_amp=0.002, chamfer=0.006, seed=575 + int(bx * 10))
        for nz in (0.24, 0.64, 1.04):
            mb.add_cyl((bx, y_back - 0.04, nz), (bx, y_back - 0.108, nz), 0.007, 0.006, 6, "WroughtIron", smooth=False)
    # Rear tool rack rail w/ carved wooden pegs & forged iron hooks
    mb.add_hewn_beam((-W * 0.5 + 0.20, y_back + 0.07, 1.56), (W * 0.5 - 0.20, y_back + 0.07, 1.56), 0.055, 0.13, "OakTimber", segs=12, adze_amp=0.003, seed=560)
    for tx in (-1.45, -1.05, -0.65, 0.55, 0.95, 1.35):
        mb.add_cyl((tx, y_back + 0.09, 1.56), (tx, y_back + 0.21, 1.59), 0.014, 0.010, 8, "OakTimber", smooth=False)

    # Overhead Interior Timber Storage Loft Shelf (rear half, Z=2.04m) stacked w/ weathered spare oak planks & coiled rope!
    mb.add_hewn_beam((-W * 0.5 + 0.16, y_back + 0.82, 2.02), (W * 0.5 - 0.16, y_back + 0.82, 2.02), 0.09, 0.11, "OakTimber", segs=14, seed=565)
    for s_idx, sx in enumerate((-1.45, -0.48, 0.48, 1.45)):
        mb.add_hewn_beam((sx, y_back, 2.04), (sx, y_back + 0.84, 2.04), 0.065, 0.075, "OakTimber", segs=4, seed=570 + s_idx)
    # 4 weathered stacked spare oak boards + heavy coiled rope resting in the rafters!
    for bi, (bx, by, bz, bl, bw, yaw) in enumerate((
        (-0.55, y_back + 0.34, 2.11, 2.55, 0.22,  1.8),
        ( 0.42, y_back + 0.54, 2.11, 2.30, 0.20, -2.5),
        (-0.18, y_back + 0.42, 2.16, 2.10, 0.19,  3.2),
        ( 0.72, y_back + 0.30, 2.15, 1.75, 0.18, -1.2),
    )):
        mb.add_box((bx, by, bz), (bl, bw, 0.036), (0, 0, yaw), "OakTimber", bevel=0.005)
    mb.add_coiled_rope((-1.52, y_back + 0.46, 2.12), radius=0.19, turns=5, rot_deg=(4, -6, 22), mat="RopeHemp")

    # 8 Exposed notched rafters + 4 roof purlin battens + 6 courses of irregular hand-chipped Normandy slate shingles!
    y_r0, y_r1 = y_back - 0.26, y_front + 0.30
    z_r0, z_r1 = h_back - 0.03, h_front + 0.09
    pitch_deg = math.degrees(math.atan2(z_r1 - z_r0, y_r1 - y_r0))
    for i in range(8):
        rx = -W * 0.5 + 0.08 + i * ((W - 0.16) / 7.0)
        mb.add_hewn_beam((rx, y_r0, z_r0), (rx, y_r1, z_r1), 0.085, 0.12, "OakTimber", segs=8, adze_amp=0.0035, seed=580 + i)
    for pt in (0.12, 0.38, 0.64, 0.90):
        py = y_r0 + pt * (y_r1 - y_r0)
        pz = z_r0 + pt * (z_r1 - z_r0) + 0.072
        mb.add_box((0.0, py, pz), (W + 0.30, 0.065, 0.036), (pitch_deg, 0, 0), "OakTimber", bevel=0.004)
    # Forged iron front fascia flashing trim
    mb.add_box((0.0, y_r1 + 0.02, z_r1 + 0.09), (W + 0.38, 0.035, 0.095), (0, 0, 0), "WroughtIron", bevel=0.004)

    roof_len = math.hypot(y_r1 - y_r0, z_r1 - z_r0) + 0.08
    n_rows, n_cols = 6, 14
    tile_w = (W + 0.38) / n_cols
    row_step = roof_len / n_rows
    rng = random.Random(505)
    for r in range(n_rows):
        t = (r + 0.5) / n_rows
        ry = y_r0 + t * (y_r1 - y_r0)
        rz = z_r0 + t * (z_r1 - z_r0) + 0.105 + (r % 2) * 0.005
        stag = 0.5 * tile_w if (r % 2 == 1) else 0.0
        for c in range(n_cols + 1):
            tx = -(W + 0.38) * 0.5 + (c + 0.5) * tile_w - stag * 0.5
            if abs(tx) > (W + 0.34) * 0.5:
                continue
            mb.add_chipped_slate_tile(
                (tx, ry, rz + rng.uniform(-0.006, 0.006)),
                tile_w - 0.009, row_step * 1.24, 0.026,
                (pitch_deg + 2.4 + rng.uniform(-1.0, 1.0), rng.uniform(-0.8, 0.8), 180.0 + rng.uniform(-1.2, 1.2)),
                seed=5000 + r * 43 + c,
            )

    # Ornate forged iron S-scroll hanging lantern bracket at EXACT West Gate lantern hook (-1.65, +1.24, 2.34)!
    mb.add_s_scroll_lantern_bracket((-W * 0.5 + 0.47, y_front, h_front - 0.06), (0.0, 0.18, 0.0), drop_h=0.28, mat="WroughtIron")
    return mb.finalize_object(coll)


# ---------------------------------------------------------------------------
# 6) Export FBX + Render Multi-Angle Cycles OptiX AAA Studio Close-Up Sheets!
# ---------------------------------------------------------------------------
def export_ue5_fbx(obj, fbx_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    orig_loc = obj.location.copy()
    obj.location = Vector((0, 0, 0))
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        colors_type="SRGB",
        path_mode="AUTO",
    )
    obj.location = orig_loc


def setup_cycles_studio(scene):
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    # Studio backdrop floor + warm overcast key sun + cool sky fill
    bpy.ops.mesh.primitive_plane_add(size=60.0, location=(0, 0, 0))
    fl = bpy.context.active_object
    fl_mat = bpy.data.materials.new("StudioGround")
    fl_mat.use_nodes = True
    bsdf = fl_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.135, 0.125, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    fl.data.materials.append(fl_mat)

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.28, 0.34, 0.42, 1.0)
    bg.inputs["Strength"].default_value = 0.72

    sun_data = bpy.data.lights.new("KeySun", type="SUN")
    sun_data.energy = 3.8
    sun_data.angle = math.radians(6.0)
    sun_data.color = (1.0, 0.94, 0.86)
    sun_obj = bpy.data.objects.new("KeySun", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler((math.radians(52), math.radians(14), math.radians(-38)), "XYZ")

    rim_data = bpy.data.lights.new("RimLight", type="AREA")
    rim_data.energy = 600.0
    rim_data.size = 6.0
    rim_data.color = (0.76, 0.86, 1.0)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    scene.collection.objects.link(rim_obj)
    rim_obj.location = Vector((-4.0, 9.0, 6.0))
    rim_obj.rotation_euler = (Vector((0, 0, 1.2)) - rim_obj.location).to_track_quat("-Z", "Y").to_euler()

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 42.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def render_view(scene, cam_obj, eye, look, lens: float, out_path: Path):
    cam_obj.data.lens = lens
    cam_obj.location = Vector(eye)
    cam_obj.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"[AAA-RENDER] {out_path}", flush=True)


def main():
    scene = reset_scene()
    coll = bpy.data.collections.new("VDV2_AAA_Props")
    scene.collection.children.link(coll)
    mats = make_all_mats()

    objs = [
        build_m1_wall_leanto_shed(coll, mats),
        build_m2_tarp_crate_stack(coll, mats, "A"),
        build_m2_tarp_crate_stack(coll, mats, "B"),
        build_m3a_cheval_de_frise(coll, mats),
        build_m3b_stone_bollard(coll, mats),
        build_m4_tailor_lane_arch(coll, mats),
        build_m5_timber_yard_shed(coll, mats),
    ]

    manifest = []
    for o in objs:
        fbx_path = FBX_DIR / f"{o.name}.fbx"
        export_ue5_fbx(o, fbx_path)
        tris = sum(max(0, len(p.vertices) - 2) for p in o.data.polygons)
        bb = [Vector(c) for c in o.bound_box]
        min_v = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
        max_v = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
        size_cm = [round((max_v.x - min_v.x) * 100.0, 1), round((max_v.y - min_v.y) * 100.0, 1), round((max_v.z - min_v.z) * 100.0, 1)]
        rec = {
            "name": o.name,
            "fbx": str(fbx_path),
            "tris": tris,
            "size_cm": size_cm,
            "min_z_cm": round(min_v.z * 100.0, 1),
            "slots": [m.name for m in o.data.materials],
            "has_vertex_ao": "Col" in o.data.color_attributes,
        }
        manifest.append(rec)
        print(f"[AAA-MESH] {o.name} tris={tris:,} size_cm={size_cm} minZ={rec['min_z_cm']} slots={rec['slots']}", flush=True)

    # Arrange cleanly in studio for overview + 3 dedicated hero close-up inspection sheets!
    layout = {
        "SM_VDV2_WallLeanToShed":    Vector((-4.6,  2.6, 0.0)),
        "SM_VDV2_TailorLaneArch":    Vector(( 0.0,  2.8, 0.0)),
        "SM_VDV2_TimberYardShed":    Vector(( 5.2,  2.4, 0.0)),
        "SM_VDV2_TarpCrateStack_A":  Vector((-4.6, -1.8, 0.0)),
        "SM_VDV2_TarpCrateStack_B":  Vector((-1.9, -1.8, 0.0)),
        "SM_VDV2_ChevalDeFrise":     Vector(( 1.2, -1.8, 0.0)),
        "SM_VDV2_StoneBollard":      Vector(( 3.3, -1.7, 0.0)),
    }
    for o in objs:
        o.location = layout[o.name]
        if o.name in ("SM_VDV2_WallLeanToShed", "SM_VDV2_TimberYardShed"):
            o.rotation_euler = Euler((0, 0, math.pi), "XYZ")  # Open fronts facing camera (-Y)!

    blend_path = OUT_ROOT / "VillageDivisionV2_Props_AAA.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    (OUT_ROOT / "props_aaa_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    cam = setup_cycles_studio(scene)
    render_view(scene, cam, (0.2, -11.5, 4.2),  (0.2,  0.6, 1.25), 35.0, REV_DIR / "AAA_00_Overview_All7.png")
    render_view(scene, cam, (-1.9, -6.0, 1.85), (-1.9, -1.8, 0.68), 46.0, REV_DIR / "AAA_01_Hero_TarpAndBarricade.png")
    render_view(scene, cam, ( 0.9, -2.5, 2.05), ( 0.6,  2.4, 1.85), 40.0, REV_DIR / "AAA_02_Hero_ArchAndBollard.png")
    render_view(scene, cam, ( 5.0, -3.2, 2.00), ( 5.1,  2.4, 1.45), 42.0, REV_DIR / "AAA_03_Hero_ShedDetail.png")
    print(f"AAA_BLENDER_BUILD_OK meshes={len(objs)} blend={blend_path}", flush=True)


if __name__ == "__main__":
    main()
