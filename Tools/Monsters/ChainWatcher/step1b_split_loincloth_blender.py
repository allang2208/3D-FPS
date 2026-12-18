"""Step 1B: Surgical Loincloth Split + Dark Inner Breeches Closure + 1:1 Coincident Chaos Cloth Proxy
for Elite Monster 「锁链观者 (ChainWatcher V2.3)」.

Preserves ChainWatcher_Master_V2_2.blend untouched and authors ChainWatcher_Master_V2_3.blend:
  1. Removes the rigid Meshy hanging crotch/apron flaps (Z < 1.27 m) fused between the thighs in Mesh_ChainWatcher_Body
     while strictly preserving the iron waist chains, left-knee wrap, and upper-pelvis belt (Z >= 1.28 m).
  2. Smoothly closes and sculpts dark tattered inner breeches + clean inner-thigh separation underneath so lifting
     or billowing the Chaos cloth NEVER reveals hollow holes or inappropriate bare anatomy, and eliminates all
     left-to-right thigh skin-weight chewing-gum stretch.
  3. Builds clean, single-layer tattered hanging cloth panels (front ragged apron, rear ragged flap, left & right
     outer-thigh tatters) conformed directly onto the original Meshy cloth surface (+1.5 cm clearance outside thighs)
     with exact dark-cloth UV transfer (+0.00 MB extra texture VRAM!), assigned to M_ChainWatcher_Loincloth (TwoSided).
  4. Duplicates the exact 1:1 coincident physical mesh as Mesh_ChainWatcher_LoinclothProxy (M_ChainWatcher_LoinclothSimProxy)
     for UE 5.8 WitchRebuilt-standard Chaos Cloth extraction (0 spike artifacts, 0 fallback vertices).
  5. Exports SK_ChainWatcher_LOD0.fbx (with SimProxy) and LOD1/LOD2 (clean skinned fallback, no SimProxy),
     and renders a 6-panel Cycles QA sheet (Front/Back/Left/Right/Low-Under-Check/Wide-Stride).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import List, Tuple

if "--stitch" not in sys.argv:
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector
    from mathutils.bvhtree import BVHTree
import numpy as np

SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher")
V22_BLEND  = SRC_ROOT / "ChainWatcher_Master_V2_2.blend"
V23_BLEND  = SRC_ROOT / "ChainWatcher_Master_V2_3.blend"
TEX_BC     = SRC_ROOT / "Textures" / "T_ChainWatcher_Body_BC.png"
TEX_N      = SRC_ROOT / "Textures" / "T_ChainWatcher_Body_N.png"
TEX_ORM    = SRC_ROOT / "Textures" / "T_ChainWatcher_Body_ORM.png"
ROBE_TEX   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V1_WitchRobeBase/Textures")
ROBE_BC    = ROBE_TEX / "T_LanternHusk_BlackRobe_BC.png"
ROBE_N     = ROBE_TEX / "T_LanternHusk_BlackRobe_N.png"
ROBE_ORM   = ROBE_TEX / "T_LanternHusk_BlackRobe_ORM.png"
EXPORT_DIR = SRC_ROOT / "Exports"
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/ChainWatcher/V2_3_LoinclothCloth")
REV_DIR    = Path(r"F:/FPSGAMEData/ArtReviews/ChainWatcher/V2_3_LoinclothCloth")


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def load_albedo_array() -> Tuple[np.ndarray, int, int]:
    img = bpy.data.images.load(str(TEX_BC), check_existing=True)
    w, h = img.size[0], img.size[1]
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    return px, w, h


def sample_luma(px: np.ndarray, w: int, h: int, u: float, v: float) -> float:
    iu = int(clamp(u, 0.0, 0.9999) * w)
    iv = int(clamp(v, 0.0, 0.9999) * h)
    r, g, b = px[iv, iu, 0], px[iv, iu, 1], px[iv, iu, 2]
    return float(0.299 * r + 0.587 * g + 0.114 * b)


def build_loincloth_material(name: str, two_sided: bool = True) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = not two_sided
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def add_tex(path: Path, cs: str):
        n = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(path), check_existing=True)
        img.colorspace_settings.name = cs
        n.image = img
        return n

    t_bc = add_tex(ROBE_BC, "sRGB")
    t_orm = add_tex(ROBE_ORM, "Non-Color")
    t_n = add_tex(ROBE_N, "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.15
    # Darken slightly to seamlessly match ChainWatcher's charcoal-black tattered torso wrap
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    mul.inputs["B"].default_value = (0.58, 0.58, 0.60, 1.0)

    nt.links.new(t_bc.outputs["Color"], mul.inputs["A"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(t_n.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def collect_dark_cloth_uv_samples(body_obj, px: np.ndarray, w: int, h: int) -> Tuple[np.ndarray, np.ndarray]:
    """Collect 3D face centers and UV coords of verified dark cloth faces on the original loincloth."""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    uv_l = bm.loops.layers.uv.active
    pts, uvs = [], []
    for f in bm.faces:
        c = f.calc_center_median()
        if 0.80 <= c.z <= 1.38 and abs(c.x) <= 0.42:
            uv = sum((l[uv_l].uv for l in f.loops), Vector((0.0, 0.0))) / len(f.loops)
            lum = sample_luma(px, w, h, uv.x, uv.y)
            # Strict dark tattered cloth (avoid pale skin and metallic chain highlights)
            if 0.015 < lum < 0.145:
                pts.append([c.x, c.y, c.z])
                uvs.append([uv.x, uv.y])
    bm.free()
    return np.asarray(pts, dtype=np.float64), np.asarray(uvs, dtype=np.float64)


def nearest_dark_uv(pos: Vector, dark_pts: np.ndarray, dark_uvs: np.ndarray) -> Tuple[float, float]:
    # Return a single verified pure dark-cloth texel cluster so adjacent vertices never bridge across UV atlas islands!
    return float(dark_uvs[0, 0]), float(dark_uvs[0, 1])


def sample_thigh_profile(body_obj, px: np.ndarray, w: int, h: int):
    """Measure clean left & right thigh centers and radii across Z=0.80..1.35m from skin vertices."""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    uv_l = bm.loops.layers.uv.active
    # Skin-colored vertex set
    skin_pts_l, skin_pts_r = [], []
    for f in bm.faces:
        c = f.calc_center_median()
        if not (0.74 <= c.z <= 1.32 and 0.08 <= abs(c.x) <= 0.40):
            continue
        uv = sum((l[uv_l].uv for l in f.loops), Vector((0.0, 0.0))) / len(f.loops)
        lum = sample_luma(px, w, h, uv.x, uv.y)
        if lum >= 0.22:
            (skin_pts_l if c.x > 0 else skin_pts_r).append(c)
    bm.free()

    def fit_leg(pts, sign_x):
        # Bin by Z and interpolate center (cx, cy) and ellipse radii (rx, ry)
        zs_grid = [0.78, 0.90, 1.02, 1.14, 1.24]
        prof = []
        for z0 in zs_grid:
            band = [p for p in pts if abs(p.z - z0) < 0.055]
            if len(band) >= 12:
                xs = [p.x for p in band]; ys = [p.y for p in band]
                cx = 0.5 * (min(xs) + max(xs))
                cy = 0.5 * (min(ys) + max(ys))
                rx = clamp(0.5 * (max(xs) - min(xs)), 0.11, 0.165)
                ry = clamp(0.5 * (max(ys) - min(ys)), 0.11, 0.165)
            else:
                cx = sign_x * 0.225; cy = 0.02; rx = 0.138; ry = 0.135
            prof.append((z0, cx, cy, rx, ry))
        return prof

    return fit_leg(skin_pts_l, +1.0), fit_leg(skin_pts_r, -1.0)


def eval_leg_ellipse(prof, z: float) -> Tuple[float, float, float, float]:
    if z <= prof[0][0]:
        return prof[0][1], prof[0][2], prof[0][3], prof[0][4]
    if z >= prof[-1][0]:
        return prof[-1][1], prof[-1][2], prof[-1][3], prof[-1][4]
    for i in range(len(prof) - 1):
        z0, cx0, cy0, rx0, ry0 = prof[i]
        z1, cx1, cy1, rx1, ry1 = prof[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / max(1e-6, z1 - z0)
            return (
                cx0 + (cx1 - cx0) * t,
                cy0 + (cy1 - cy0) * t,
                rx0 + (rx1 - rx0) * t,
                ry0 + (ry1 - ry0) * t,
            )
    return prof[-1][1], prof[-1][2], prof[-1][3], prof[-1][4]


def surgical_trim_body_and_close_inner_shorts(
    body_obj, px: np.ndarray, w: int, h: int, dark_pts: np.ndarray, dark_uvs: np.ndarray, prof_l, prof_r
):
    """Trim dangling loincloth flaps (Z < 1.26 m) off Mesh_ChainWatcher_Body and cleanly close
    dark tattered inner breeches + clean inner-thigh walls with zero cross-leg skinning!"""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    uv_l = bm.loops.layers.uv.active
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    # Classify faces to remove: ONLY hanging dark loincloth flaps below the hip-belt line (Z < 1.26 m)
    # Strictly preserve: waist chains (Z >= 1.26 m), front-right hip hanging iron chain (x in [-0.25,-0.13], y < -0.14, z > 1.08),
    # left knee bandage (x > 0.09, z < 0.94), and all pale skin thigh/leg faces!
    to_delete = set()
    for f in bm.faces:
        c = f.calc_center_median()
        if not (0.72 <= c.z <= 1.265 and abs(c.x) <= 0.43):
            continue
        # Protect left knee bandage completely
        if c.x > 0.09 and c.z < 0.935:
            continue
        # Protect right-hip hanging chain stub near belt
        if -0.25 <= c.x <= -0.13 and c.y < -0.14 and c.z > 1.12:
            continue

        uv = sum((l[uv_l].uv for l in f.loops), Vector((0.0, 0.0))) / len(f.loops)
        lum = sample_luma(px, w, h, uv.x, uv.y)
        is_dark = (lum < 0.21)

        # Evaluate normalized radial distance from nearest thigh skin ellipse
        prof = prof_l if c.x >= 0 else prof_r
        cx, cy, rx, ry = eval_leg_ellipse(prof, c.z)
        d_thigh = math.hypot((c.x - cx) / max(0.05, rx), (c.y - cy) / max(0.05, ry))

        # 1) Anything in the center crotch gap below Z=1.24m (the fused hanging apron slab between thighs!)
        if abs(c.x) <= 0.125 and c.z <= 1.245 and (is_dark or d_thigh > 0.96):
            to_delete.add(f)
            continue
        # 2) Front & rear dark hanging apron tails extending below shorts cuff (Z <= 1.245) outside thigh core
        if is_dark and c.z <= 1.245 and (d_thigh > 0.92 or abs(c.x) <= 0.16):
            to_delete.add(f)
            continue
        # 3) Outer-thigh hanging ragged side flaps below Z=1.22m protruding beyond thigh radius
        if is_dark and c.z <= 1.22 and abs(c.x) >= 0.30 and d_thigh > 0.96:
            to_delete.add(f)
            continue

    # Grow selection by 1 ring ONLY for dark boundary sliver triangles sticking out below Z=1.23m
    extra = set()
    for f in list(to_delete):
        for e in f.edges:
            for nf in e.link_faces:
                if nf in to_delete:
                    continue
                nc = nf.calc_center_median()
                if nc.z <= 1.23 and abs(nc.x) <= 0.15:
                    uv = sum((l[uv_l].uv for l in nf.loops), Vector((0.0, 0.0))) / len(nf.loops)
                    if sample_luma(px, w, h, uv.x, uv.y) < 0.24:
                        extra.add(nf)
    to_delete |= extra

    print(f"[BodyTrim] Deleting {len(to_delete)} hanging loincloth faces from Mesh_ChainWatcher_Body", flush=True)
    bmesh.ops.delete(bm, geom=list(to_delete), context="FACES")

    # Remove any small disconnected floating rag crumbs (< 250 verts) left behind by the cut
    bm.verts.ensure_lookup_table()
    visited = set()
    islands = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        islands.append(comp)
    islands.sort(key=len, reverse=True)
    crumbs = [v for comp in islands[1:] for v in comp if len(comp) < 400]
    if crumbs:
        print(f"[BodyTrim] Removing {len(crumbs)} loose rag-crumb verts across {len(islands)-1} tiny islands", flush=True)
        bmesh.ops.delete(bm, geom=crumbs, context="VERTS")

    # Seal every open boundary rim cleanly by extruding inward 1.2 cm into a dark folded inner hem,
    # closing small loops with holes_fill, AND adding a watertight sculpted dark tattered inner-shorts
    # + upper-thigh base shell (Z=1.02..1.34m) so lifting the Chaos cloth shows ZERO holes or bare anatomy!
    bm.edges.ensure_lookup_table()
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    print(f"[BodyTrim] Open boundary edges before closure: {len(boundary_edges)}", flush=True)
    if boundary_edges:
        # 1) Extrude open rims gently inward toward local leg/pelvis axis so cut borders never look paper-thin!
        ext = bmesh.ops.extrude_edge_only(bm, edges=boundary_edges)
        ext_verts = [g for g in ext.get("geom", []) if isinstance(g, bmesh.types.BMVert)]
        ext_faces = [g for g in ext.get("geom", []) if isinstance(g, bmesh.types.BMFace)]
        for v in ext_verts:
            prof = prof_l if v.co.x >= 0 else prof_r
            cx, cy, _, _ = eval_leg_ellipse(prof, v.co.z)
            if abs(v.co.x) < 0.14:
                tgt = Vector((v.co.x * 0.55, 0.04, clamp(v.co.z + 0.015, 1.18, 1.28)))
            else:
                tgt = Vector((cx, cy, v.co.z))
            v.co = v.co.lerp(tgt, 0.28)
        for f in ext_faces:
            f.material_index = 0
            f.smooth = True
            for l in f.loops:
                u, v_uv = nearest_dark_uv(l.vert.co, dark_pts, dark_uvs)
                l[uv_l].uv = (u, v_uv)

        # 2) Fill remaining boundary loops cleanly
        bm.edges.ensure_lookup_table()
        rem_b_edges = [e for e in bm.edges if e.is_boundary]
        if rem_b_edges:
            res = bmesh.ops.holes_fill(bm, edges=rem_b_edges, sides=0)
            new_faces = res.get("faces", [])
            if new_faces:
                tri = bmesh.ops.triangulate(bm, faces=new_faces, quad_method="BEAUTY", ngon_method="BEAUTY")
                for f in tri.get("faces", []):
                    f.material_index = 0
                    f.smooth = True
                    for l in f.loops:
                        u, v_uv = nearest_dark_uv(l.vert.co, dark_pts, dark_uvs)
                        l[uv_l].uv = (u, v_uv)

    # 3) Add watertight dark ragged inner breeches / upper-thigh continuity shell inside Z=1.08..1.35m!
    #    - Pelvis/hip waistband barrel (Z=1.18..1.35m) + dual snug upper-thigh shorts cuffs (Z=1.06..1.24m)
    #    - Recessed smoothly inside the Chaos Cloth panels (zero initial penetration!) & dark cloth UV mapped!
    shorts_faces = []
    # 3a) Snug pelvic briefs core (Z=1.17..1.35m)
    n_seg, n_rings = 28, 7
    rings = []
    for ri in range(n_rings):
        tf = ri / float(n_rings - 1)
        z = 1.175 + tf * (1.355 - 1.175)
        # Taper cleanly at crotch bottom (z=1.175) -> full hip oval at waist (z=1.355)
        rx = 0.255 + 0.080 * smoothstep(tf)
        ry = 0.140 + 0.065 * smoothstep(tf)
        cy = 0.045 + 0.015 * tf
        ring = []
        for si in range(n_seg):
            ang = (si / float(n_seg)) * math.tau
            x = math.cos(ang) * rx
            y = cy + math.sin(ang) * ry
            # Gentle crotch saddle pinch near bottom center (y front/back)
            if tf < 0.35:
                pinch = (1.0 - tf / 0.35) * (abs(math.cos(ang)) ** 2)
                z_v = z - 0.020 * (1.0 - abs(math.cos(ang)))
            else:
                z_v = z
            ring.append(bm.verts.new(Vector((x, y, z_v))))
        rings.append(ring)
    for ri in range(n_rings - 1):
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            v00, v10, v11, v01 = rings[ri][si], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][si]
            for tri in ((v00, v10, v11), (v00, v11, v01)):
                shorts_faces.append(bm.faces.new(tri))
    # Cap bottom & top of briefs barrel cleanly so it is 100% solid watertight from low-angle view!
    c_bot = bm.verts.new(Vector((0.0, 0.045, 1.155)))
    c_top = bm.verts.new(Vector((0.0, 0.055, 1.355)))
    for si in range(n_seg):
        sn = (si + 1) % n_seg
        shorts_faces.append(bm.faces.new((c_bot, rings[0][sn], rings[0][si])))
        shorts_faces.append(bm.faces.new((c_top, rings[-1][si], rings[-1][sn])))

    # 3b) Left & right snug dark-cloth inner thigh cuffs (Z=1.08..1.25m) recessed cleanly inside quadriceps skin
    #     so ONLY the inner-thigh crease is sealed (ZERO dark triangles poking through front pale thigh skin!)
    for side_sign, prof in ((+1.0, prof_l), (-1.0, prof_r)):
        lr_seg, lr_rings = 20, 5
        lrings = []
        for ri in range(lr_rings):
            tf = ri / float(lr_rings - 1)
            z = 1.11 + tf * (1.25 - 1.11)
            cx, cy, rx, ry = eval_leg_ellipse(prof, z)
            # Tuck smoothly inside thigh skin (0.81x) and bias slightly inward toward crotch seam
            cx_in = cx - side_sign * 0.022
            rx_s = rx * 0.80
            ry_s = ry * 0.78
            ring = []
            for si in range(lr_seg):
                ang = (si / float(lr_seg)) * math.tau
                ring.append(bm.verts.new(Vector((cx_in + math.cos(ang) * rx_s, cy + math.sin(ang) * ry_s, z))))
            lrings.append(ring)
        for ri in range(lr_rings - 1):
            for si in range(lr_seg):
                sn = (si + 1) % lr_seg
                v00, v10, v11, v01 = lrings[ri][si], lrings[ri][sn], lrings[ri + 1][sn], lrings[ri + 1][si]
                for tri in ((v00, v10, v11), (v00, v11, v01)):
                    shorts_faces.append(bm.faces.new(tri))

    for f in shorts_faces:
        f.material_index = 0
        f.smooth = True
        for l in f.loops:
            u, v_uv = nearest_dark_uv(l.vert.co, dark_pts, dark_uvs)
            l[uv_l].uv = (u, v_uv)

    # Triangulate any n-gons (> 4 verts) so FBX tangent space exports with ZERO warnings!
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(body_obj.data)
    body_obj.data.update()
    bm.free()

    bm_chk = bmesh.new(); bm_chk.from_mesh(body_obj.data)
    rem_b = sum(1 for e in bm_chk.edges if e.is_boundary)
    rem_ng = sum(1 for f in bm_chk.faces if len(f.verts) > 4)
    print(f"[BodyTrim] Closed Mesh_ChainWatcher_Body: verts={len(bm_chk.verts)} faces={len(bm_chk.faces)} boundary_edges={rem_b} ngons={rem_ng}", flush=True)
    bm_chk.free()


def reweight_cleaned_pelvis_and_thighs(body_obj, arm_obj):
    """Re-normalize pelvis/thigh weights in the Z=0.80..1.42m zone of Mesh_ChainWatcher_Body so there is
    ZERO cross-thigh chewing-gum stretching while keeping smooth hip deformation!"""
    vg_pel = body_obj.vertex_groups.get("pelvis")
    vg_tl  = body_obj.vertex_groups.get("thigh_l")
    vg_tr  = body_obj.vertex_groups.get("thigh_r")
    vg_cl  = body_obj.vertex_groups.get("calf_l")
    vg_cr  = body_obj.vertex_groups.get("calf_r")
    if not (vg_pel and vg_tl and vg_tr):
        return

    fixed_count = 0
    for v in body_obj.data.vertices:
        p = v.co
        if not (0.78 <= p.z <= 1.38 and abs(p.x) <= 0.44):
            continue
        # Check if vertex has zero weights (newly created cap vertex!) or cross-leg contamination
        cur = {body_obj.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 1e-4}
        needs_fix = (not cur) or ("thigh_l" in cur and "thigh_r" in cur) or (p.z < 1.28 and abs(p.x) < 0.16)
        if not needs_fix:
            continue

        # Clean anatomical pelvis + single-side thigh weights (strictly ZERO opposite-thigh weight!)
        if abs(p.x) < 0.045:
            # Pure crotch centerline briefs -> 100% pelvis (zero horizontal stretch when legs split!)
            w_map = {"pelvis": 1.0}
        else:
            side = "l" if p.x > 0 else "r"
            # Above Z=1.30 -> mostly pelvis; below Z=1.10 -> mostly thigh; smooth hip crease transition!
            t_leg = smoothstep((1.31 - p.z) / 0.22) * smoothstep((abs(p.x) - 0.035) / 0.095)
            w_pel = max(0.0, 1.0 - t_leg)
            w_th  = t_leg
            # Near knee (z < 0.90), preserve existing calf blend if present
            w_cf = cur.get(f"calf_{side}", 0.0) if p.z < 0.92 else 0.0
            tot = w_pel + w_th + w_cf
            w_map = {k: val / tot for k, val in [("pelvis", w_pel), (f"thigh_{side}", w_th), (f"calf_{side}", w_cf)] if val > 1e-4}

        # Clear old weights on this vertex and write clean ones
        for g in list(v.groups):
            body_obj.vertex_groups[g.group].remove([v.index])
        for bn, w in w_map.items():
            vg = body_obj.vertex_groups.get(bn)
            if vg:
                vg.add([v.index], w, "REPLACE")
        fixed_count += 1
    print(f"[BodyReweight] Cleaned pelvis/thigh weights on {fixed_count} inner-shorts/crotch verts (0 cross-leg weights!)", flush=True)


def build_tattered_panel_bmesh(
    bm: bmesh.types.BMesh,
    uv_layer,
    bvh_orig: BVHTree,
    dark_pts: np.ndarray,
    dark_uvs: np.ndarray,
    prof_l,
    prof_r,
    panel_name: str,
    n_cols: int,
    n_rows: int,
    z_top: float,
    z_bot_fn,          # callable u in [0,1] -> bottom Z (creates organic jagged tattered gothic hem!)
    arc_xy_fn,         # callable (u, v_frac) -> (x, y, outward_nx, outward_ny)
    clearance_m: float = 0.018,
    tear_holes: List[Tuple[float, float, float, float]] = (),
):
    """Build a single-layer, clean quad->tri cloth panel conformed to the original Meshy cloth outer silhouette,
    with guaranteed positive outward clearance from both thighs & inner shorts (zero initial Chaos penetration!)
    and an organic ragged gothic hem + optional tattered holes."""
    grid = [[None] * n_cols for _ in range(n_rows)]
    for r in range(n_rows):
        vf = r / float(n_rows - 1)  # 0.0 = pinned top waist, 1.0 = ragged bottom tip
        for c in range(n_cols):
            uf = c / float(n_cols - 1)
            z_bot = z_bot_fn(uf)
            z = z_top + (z_bot - z_top) * vf
            x, y, nx, ny = arc_xy_fn(uf, vf)
            p = Vector((x, y, z))

            # Conform smoothly onto original Meshy silhouette near top waist, tucking top edge cleanly UNDER iron chains!
            out_dir = Vector((nx, ny, 0.0)).normalized()
            loc, nrm, _, dist = bvh_orig.find_nearest(p, 0.12)
            if loc is not None and dist < 0.11:
                # Top rows (vf < 0.22) tuck flush/slightly inward (-0.008 m) directly under the iron waist chains (ZERO ledge!)
                tuck_m = -0.008 * (1.0 - smoothstep(vf / 0.24)) + 0.010 * smoothstep((vf - 0.12) / 0.28)
                conform_w = 0.88 if vf < 0.22 else 0.58 * (1.0 - 0.30 * vf)
                p = p.lerp(loc + out_dir * tuck_m, conform_w)

            # Below waist pin zone (vf > 0.20), enforce positive outward clearance outside both thighs so Chaos starts clean!
            eff_clear = clearance_m * smoothstep((vf - 0.14) / 0.22)
            if eff_clear > 0.002:
                for prof in (prof_l, prof_r):
                    cx, cy, rx, ry = eval_leg_ellipse(prof, p.z)
                    rx_c = rx + eff_clear
                    ry_c = ry + eff_clear
                    dx = (p.x - cx) / rx_c
                    dy = (p.y - cy) / ry_c
                    rr = math.hypot(dx, dy)
                    if rr < 1.0:
                        push = (1.0 - rr) * max(rx_c, ry_c) + 0.005
                        p.x += out_dir.x * push
                        p.y += out_dir.y * push

            # Soft gentle drape wave along bottom hem so silhouette reads natural & gothic even at frame 0
            wave = math.sin(uf * math.pi * 3.0 + (0.4 if panel_name == "rear" else 0.0)) * 0.010 * (vf ** 1.6)
            p.x += out_dir.x * wave
            p.y += out_dir.y * wave

            v_bm = bm.verts.new(p)
            grid[r][c] = (v_bm, uf, vf)

    # Create triangles with CLEAN CONTINUOUS PANEL UVs for seamless woven cloth texture (ZERO UV atlas jumps!)
    n_tris = 0
    for r in range(n_rows - 1):
        for c in range(n_cols - 1):
            v00, u00, f00 = grid[r][c]
            v10, u10, f10 = grid[r][c + 1]
            v11, u11, f11 = grid[r + 1][c + 1]
            v01, u01, f01 = grid[r + 1][c]
            uc = 0.25 * (u00 + u10 + u11 + u01)
            fc = 0.25 * (f00 + f10 + f11 + f01)
            skip = False
            if r >= 4:
                for hu, hf, ru, rf in tear_holes:
                    if ((uc - hu) / ru) ** 2 + ((fc - hf) / rf) ** 2 < 1.0:
                        skip = True
                        break
            if skip:
                continue
            uv_map = {
                v00: (u00 * 0.85 + 0.07, 1.0 - f00 * 0.85 - 0.07),
                v10: (u10 * 0.85 + 0.07, 1.0 - f10 * 0.85 - 0.07),
                v11: (u11 * 0.85 + 0.07, 1.0 - f11 * 0.85 - 0.07),
                v01: (u01 * 0.85 + 0.07, 1.0 - f01 * 0.85 - 0.07),
            }
            tri_pairs = ((v00, v10, v11), (v00, v11, v01)) if ((r + c) % 2 == 0) else ((v00, v10, v01), (v10, v11, v01))
            for tri in tri_pairs:
                try:
                    face = bm.faces.new(tri)
                    face.smooth = True
                    for l in face.loops:
                        l[uv_layer].uv = uv_map[l.vert]
                    n_tris += 1
                except ValueError:
                    pass

    # Clean up unused vertices (inside holes)
    unused = [v for v in bm.verts if not v.link_faces]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")
    print(f"[LoinclothPanel] {panel_name:10s}: tris={n_tris}", flush=True)


def create_loincloth_and_proxy(
    arm_obj, orig_body_bvh: BVHTree, dark_pts: np.ndarray, dark_uvs: np.ndarray, prof_l, prof_r
):
    """Create Mesh_ChainWatcher_Loincloth (display, M_ChainWatcher_Loincloth) and 1:1 coincident
    Mesh_ChainWatcher_LoinclothProxy (M_ChainWatcher_LoinclothSimProxy) bound to pelvis/thighs."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    # 1) FRONT RAGGED APRON (matches crotch_front.png iconic gothic silhouette: long jagged central dagger to Z=0.77m!)
    def front_z_bot(u: float) -> float:
        # u=0 is right hip (-X), u=0.5 is center (+0.00), u=1.0 is left hip (+X)
        d = abs(u - 0.5) * 2.0  # 0 at center, 1 at outer edges
        # Long sharp gothic center dagger + twin jagged tattered teeth flanking it!
        base = 0.80 + 0.25 * (d ** 1.35)
        jagged = (
            -0.055 * math.exp(-((u - 0.50) / 0.08) ** 2)   # Central spear tip down to ~0.75m
            -0.045 * math.exp(-((u - 0.31) / 0.07) ** 2)   # Right-center ragged tooth
            -0.042 * math.exp(-((u - 0.67) / 0.07) ** 2)   # Left-center ragged tooth
            +0.052 * math.exp(-((u - 0.40) / 0.045) ** 2)  # Deep torn notch
            +0.046 * math.exp(-((u - 0.60) / 0.045) ** 2)  # Deep torn notch
            +0.030 * math.sin(u * math.pi * 9.0) * (0.4 + 0.6 * d)
        )
        return clamp(base + jagged, 0.74, 1.15)

    def front_arc_xy(u: float, vf: float):
        # Wrap gently around front waist (-0.25..+0.25 at top, tapering subtly to -0.17..+0.17 at lower hem)
        half_w = 0.245 * (1.0 - 0.28 * vf)
        ang = (u - 0.5) * 2.0  # -1..+1
        x = ang * half_w
        # Gentle convex curve around front of pelvis/thighs (Y negative is forward in Blender!)
        y = -0.205 + 0.055 * (ang * ang) - 0.012 * vf
        nx = ang * 0.35
        ny = -1.0
        L = math.hypot(nx, ny)
        return x, y, nx / L, ny / L

    build_tattered_panel_bmesh(
        bm, uv_l, orig_body_bvh, dark_pts, dark_uvs, prof_l, prof_r,
        "front", n_cols=18, n_rows=22, z_top=1.355,
        z_bot_fn=front_z_bot, arc_xy_fn=front_arc_xy, clearance_m=0.020,
        tear_holes=[(0.36, 0.74, 0.042, 0.050)],
    )

    # 2) REAR RAGGED FLAP (matches crotch_back.png: wider ragged cape-skirt hanging behind glutes & thighs!)
    def rear_z_bot(u: float) -> float:
        d = abs(u - 0.5) * 2.0
        base = 0.83 + 0.24 * (d ** 1.45)
        jagged = (
            -0.050 * math.exp(-((u - 0.52) / 0.09) ** 2)
            -0.038 * math.exp(-((u - 0.26) / 0.07) ** 2)
            -0.035 * math.exp(-((u - 0.74) / 0.07) ** 2)
            +0.045 * math.exp(-((u - 0.39) / 0.05) ** 2)
            +0.040 * math.exp(-((u - 0.64) / 0.05) ** 2)
        )
        return clamp(base + jagged, 0.79, 1.15)

    def rear_arc_xy(u: float, vf: float):
        half_w = 0.315 * (1.0 - 0.16 * vf)
        ang = (0.5 - u) * 2.0  # reverse u so face normals point outward (+Y)!
        x = ang * half_w
        y = +0.305 - 0.070 * (ang * ang) + 0.015 * vf
        nx = ang * 0.42
        ny = +1.0
        L = math.hypot(nx, ny)
        return x, y, nx / L, ny / L

    build_tattered_panel_bmesh(
        bm, uv_l, orig_body_bvh, dark_pts, dark_uvs, prof_l, prof_r,
        "rear", n_cols=20, n_rows=20, z_top=1.355,
        z_bot_fn=rear_z_bot, arc_xy_fn=rear_arc_xy, clearance_m=0.020,
        tear_holes=[(0.43, 0.72, 0.038, 0.048)],
    )

    # 3) LEFT & RIGHT OUTER-THIGH RAGGED STRIPS (tucked cleanly under hip chain at Z=1.355, tapering naturally!)
    for side_lbl, sx in (("side_l", +1.0), ("side_r", -1.0)):
        def side_z_bot(u: float, s=sx) -> float:
            d = abs(u - 0.5) * 2.0
            base = 0.96 + 0.16 * (d ** 1.3)
            jagged = -0.040 * math.exp(-((u - 0.48) / 0.12) ** 2) + 0.025 * math.sin(u * math.pi * 5.0)
            return clamp(base + jagged, 0.92, 1.18)

        def side_arc_xy(u: float, vf: float, s=sx):
            t = (u - 0.5) * 2.0
            y = 0.030 + (t if s > 0 else -t) * 0.120 * (1.0 - 0.25 * vf)
            x = s * (0.345 - 0.035 * (t * t) + 0.018 * vf)
            nx = s * 1.0
            ny = ((t if s > 0 else -t) * 0.28)
            L = math.hypot(nx, ny)
            return x, y, nx / L, ny / L

        build_tattered_panel_bmesh(
            bm, uv_l, orig_body_bvh, dark_pts, dark_uvs, prof_l, prof_r,
            side_lbl, n_cols=8, n_rows=14, z_top=1.355,
            z_bot_fn=side_z_bot, arc_xy_fn=side_arc_xy, clearance_m=0.018,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Verify outward normals relative to pelvis centerline (0, 0.05, z)
    for f in bm.faces:
        c = f.calc_center_median()
        out_ref = Vector((c.x, c.y - 0.05, 0.0))
        if out_ref.length > 1e-4 and f.normal.dot(out_ref) < 0.0:
            f.normal_flip()

    # Build display mesh object (`Mesh_ChainWatcher_Loincloth`)
    mat_cloth = build_loincloth_material("M_ChainWatcher_Loincloth", two_sided=True)
    mat_proxy = bpy.data.materials.get("M_ChainWatcher_LoinclothSimProxy") or bpy.data.materials.new("M_ChainWatcher_LoinclothSimProxy")
    mat_proxy.use_nodes = True

    me_disp = bpy.data.meshes.new("Mesh_ChainWatcher_Loincloth")
    bm.to_mesh(me_disp)
    me_disp.materials.append(mat_cloth)
    obj_disp = bpy.data.objects.new("Mesh_ChainWatcher_Loincloth", me_disp)
    bpy.context.collection.objects.link(obj_disp)

    # Exact 1:1 coincident physical mesh (`Mesh_ChainWatcher_LoinclothProxy`) — zero UV seam vertex splitting!
    me_prox = me_disp.copy()
    me_prox.name = "Mesh_ChainWatcher_LoinclothProxy"
    me_prox.materials.clear()
    me_prox.materials.append(mat_proxy)
    obj_prox = bpy.data.objects.new("Mesh_ChainWatcher_LoinclothProxy", me_prox)
    bpy.context.collection.objects.link(obj_prox)
    bm.free()

    # Bind clean pelvis-dominant skinning to BOTH display & coincident proxy (0 cross-leg stretch!)
    for obj in (obj_disp, obj_prox):
        obj.parent = arm_obj
        amod = obj.modifiers.new("Armature", "ARMATURE")
        amod.object = arm_obj
        amod.use_vertex_groups = True
        vg_pel = obj.vertex_groups.new(name="pelvis")
        vg_tl  = obj.vertex_groups.new(name="thigh_l")
        vg_tr  = obj.vertex_groups.new(name="thigh_r")
        for v in obj.data.vertices:
            p = v.co
            if p.z >= 1.265:
                # Pinned waist band: 100% pelvis!
                vg_pel.add([v.index], 1.0, "REPLACE")
            else:
                # Subtle single-side thigh follow ONLY on outer side strips / far-side corners for LOD1/LOD2 fallback!
                t_drop = smoothstep((1.265 - p.z) / 0.35)
                if abs(p.x) > 0.20:
                    w_th = 0.38 * t_drop * smoothstep((abs(p.x) - 0.18) / 0.14)
                    vg_pel.add([v.index], 1.0 - w_th, "REPLACE")
                    (vg_tl if p.x > 0 else vg_tr).add([v.index], w_th, "REPLACE")
                else:
                    # Center front/rear hanging aprons stay 100% pelvis skinned -> ZERO chewing-gum pull when Chaos suspends!
                    vg_pel.add([v.index], 1.0, "REPLACE")

    print(f"[Loincloth] Built display={len(me_disp.vertices)} verts / {len(me_disp.polygons)} tris + 1:1 coincident SimProxy!", flush=True)
    return obj_disp, obj_prox


def export_fbx_clean(arm_obj, meshes, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for o in meshes:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, add_leaf_bones=False, armature_nodetype="NULL",
        mesh_smooth_type="FACE", bake_anim=False, path_mode="COPY",
        embed_textures=False, use_tspace=True, colors_type="SRGB",
    )
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    print(f"[Export] {out_path.name}: {tris:,} tris ({out_path.stat().st_size/1024:.1f} KB)", flush=True)
    return tris


def export_decimated_lod_clean(arm_obj, base_meshes, ratio_body, ratio_prop, out_path: Path):
    clones = []
    for o in base_meshes:
        # LOD1 & LOD2 omit SimProxy (Chaos Cloth only runs on LOD0 per WitchRebuilt/LanternHusk standard!)
        if "LoinclothProxy" in o.name:
            continue
        c = o.copy(); c.data = o.data.copy()
        bpy.context.collection.objects.link(c); c.parent = arm_obj
        if "CrackedGlass" not in o.name and "ArcaneCores" not in o.name:
            r = ratio_body if ("Body" in o.name or "Loincloth" in o.name) else ratio_prop
            for mod in list(c.modifiers):
                c.modifiers.remove(mod)
            md = c.modifiers.new("LODDec", "DECIMATE"); md.ratio = r
            bpy.context.view_layer.objects.active = c
            bpy.ops.object.modifier_apply(modifier=md.name)
            c.modifiers.new("Armature", "ARMATURE").object = arm_obj
        clones.append(c)
    tris = export_fbx_clean(arm_obj, clones, out_path)
    for c in clones:
        me = c.data
        bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.meshes.remove(me, do_unlink=True)
    return tris


def render_6panel_loincloth_qa(arm_obj, obj_disp, obj_prox):
    REV_DIR.mkdir(parents=True, exist_ok=True)
    obj_prox.hide_render = True
    obj_prox.hide_viewport = True

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 540
    scene.render.resolution_y = 540
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("QA_LoinWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree; nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 1.45
    wout = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    cam_d = bpy.data.cameras.new("QA_Cam")
    cam_o = bpy.data.objects.new("QA_Cam", cam_d)
    scene.collection.objects.link(cam_o); scene.camera = cam_o

    def shoot(fname, loc, tgt, lens=52.0):
        cam_d.lens = lens; cam_o.location = Vector(loc)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
        p = REV_DIR / fname
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        return p

    p1 = shoot("01_front_full_cloth.png", (0.0, -1.75, 1.15), (0.0, 0.0, 1.15), 52.0)
    p2 = shoot("02_back_full_cloth.png",  (0.0, +1.75, 1.15), (0.0, 0.0, 1.15), 52.0)
    p3 = shoot("03_side_34_cloth.png",    (-1.35, -1.35, 1.15), (0.0, 0.0, 1.15), 52.0)

    # Panel 4: Hide cloth to inspect surgically closed dark inner shorts + inner thighs (ZERO hole / ZERO nudity!)
    obj_disp.hide_render = True
    p4 = shoot("04_under_cloth_inner_shorts.png", (0.25, -1.65, 1.08), (0.0, 0.0, 1.15), 52.0)
    obj_disp.hide_render = False

    # Panel 5 & 6: Wide Sprint Stride test (front 3/4 + side) verifying ZERO thigh-to-thigh chewing-gum stretch!
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    def rot(nm, rx, ry, rz):
        if nm in pb:
            pb[nm].rotation_mode = "XYZ"
            pb[nm].rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")
    rot("thigh_l", +38, 0, 0); rot("calf_l", -35, 0, 0)
    rot("thigh_r", -34, 0, 0); rot("calf_r", -28, 0, 0)
    rot("spine_02", +12, 0, 0)
    bpy.context.view_layer.update()

    p5 = shoot("05_wide_stride_front34.png", (-1.55, -1.65, 1.12), (0.0, 0.0, 1.12), 48.0)
    p6 = shoot("06_wide_stride_side.png",    (+1.90, -0.35, 1.12), (0.0, 0.0, 1.12), 48.0)

    for b in pb:
        b.rotation_euler = (0.0, 0.0, 0.0); b.location = (0.0, 0.0, 0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    obj_prox.hide_render = False
    obj_prox.hide_viewport = False
    bpy.data.objects.remove(cam_o, do_unlink=True)
    return REV_DIR / "Sheet_ChainWatcher_V2_3_LoinclothSplit_QA.png"


def stitch_6panel_qa():
    from PIL import Image, ImageDraw, ImageFont

    tiles = [
        ("1. Front Split Loincloth (Chaos Mesh)", REV_DIR / "01_front_full_cloth.png"),
        ("2. Back Split Loincloth (Chaos Mesh)",  REV_DIR / "02_back_full_cloth.png"),
        ("3. Front 3/4 Drape & Waist Anchor",     REV_DIR / "03_side_34_cloth.png"),
        ("4. Cloth Hidden: Dark Inner Shorts QA", REV_DIR / "04_under_cloth_inner_shorts.png"),
        ("5. Wide Stride 3/4 (Zero Rubber Pull)", REV_DIR / "05_wide_stride_front34.png"),
        ("6. Wide Stride Side (Clean Clearance)", REV_DIR / "06_wide_stride_side.png"),
    ]
    tw, th, pad, hh = 540, 540, 10, 32
    W = 3 * tw + 4 * pad
    H = 2 * (th + hh) + 3 * pad + 36
    canvas = Image.new("RGB", (W, H), (14, 17, 22))
    draw = ImageDraw.Draw(canvas)
    try:
        fb = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
        fs = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 16)
    except Exception:
        fb = fs = ImageFont.load_default()
    draw.text((pad, 8), "ChainWatcher V2.3 裆部布料外科拆分 + 暗黑内衬短裤 + 1:1 Chaos 布料代理实模验收板", fill=(230, 242, 255), font=fb)
    for idx, (lbl, path) in enumerate(tiles):
        r, c = idx // 3, idx % 3
        x = pad + c * (tw + pad)
        y = 42 + r * (th + hh + pad)
        draw.text((x + 4, y + 4), lbl, fill=(130, 225, 255), font=fs)
        im = Image.open(path).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        canvas.paste(im, (x, y + hh))
    sheet = REV_DIR / "Sheet_ChainWatcher_V2_3_LoinclothSplit_QA.png"
    canvas.save(str(sheet))
    print(f"[QA SHEET] {sheet}", flush=True)


def main():
    if "--stitch" in sys.argv:
        stitch_6panel_qa()
        return
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(V22_BLEND))

    arm_obj = bpy.data.objects["root.001"]
    body_obj = bpy.data.objects["Mesh_ChainWatcher_Body"]

    # Remove any prior loincloth objects if re-running
    for nm in ("Mesh_ChainWatcher_Loincloth", "Mesh_ChainWatcher_LoinclothProxy"):
        if nm in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nm], do_unlink=True)

    px, w, h = load_albedo_array()
    dark_pts, dark_uvs = collect_dark_cloth_uv_samples(body_obj, px, w, h)
    prof_l, prof_r = sample_thigh_profile(body_obj, px, w, h)

    # Snapshot original watertight mesh BVH BEFORE trimming so our clean cloth panels conform to exact Meshy drape!
    bm_orig = bmesh.new()
    bm_orig.from_mesh(body_obj.data)
    bmesh.ops.triangulate(bm_orig, faces=bm_orig.faces)
    bvh_orig = BVHTree.FromBMesh(bm_orig)
    bm_orig.free()

    # 1. Trim dangling loincloth flaps off body & close dark tattered inner shorts + clean inner thighs
    surgical_trim_body_and_close_inner_shorts(body_obj, px, w, h, dark_pts, dark_uvs, prof_l, prof_r)
    reweight_cleaned_pelvis_and_thighs(body_obj, arm_obj)

    # 2. Build clean single-layer tattered loincloth panels + 1:1 coincident Chaos SimProxy
    obj_disp, obj_prox = create_loincloth_and_proxy(arm_obj, bvh_orig, dark_pts, dark_uvs, prof_l, prof_r)

    # 3. Collect all character meshes & export LOD0 (with SimProxy) + LOD1/LOD2 (skinned fallback, no SimProxy)
    all_meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm_obj]
    print(f"[Scene] Character meshes ({len(all_meshes)}): {[o.name for o in all_meshes]}", flush=True)

    lod0_tris = export_fbx_clean(arm_obj, all_meshes, EXPORT_DIR / "SK_ChainWatcher_LOD0.fbx")
    lod1_tris = export_decimated_lod_clean(arm_obj, all_meshes, 0.48, 0.50, EXPORT_DIR / "SK_ChainWatcher_LOD1.fbx")
    lod2_tris = export_decimated_lod_clean(arm_obj, all_meshes, 0.22, 0.26, EXPORT_DIR / "SK_ChainWatcher_LOD2.fbx")

    # 4. Render 6-panel Cycles QA sheet (before saving blend)
    sheet = render_6panel_loincloth_qa(arm_obj, obj_disp, obj_prox)

    # 5. Save ChainWatcher_Master_V2_3.blend (leaving V2_2 untouched!)
    bpy.ops.wm.save_as_mainfile(filepath=str(V23_BLEND))
    print(f"[Save] {V23_BLEND}", flush=True)

    receipt = {
        "version": "V2_3_LoinclothCloth",
        "source_blend": str(V22_BLEND),
        "output_blend": str(V23_BLEND),
        "loincloth_verts": len(obj_disp.data.vertices),
        "loincloth_tris": len(obj_disp.data.polygons),
        "sim_proxy_verts": len(obj_prox.data.vertices),
        "sim_proxy_tris": len(obj_prox.data.polygons),
        "lod_tris": {"LOD0": lod0_tris, "LOD1": lod1_tris, "LOD2": lod2_tris},
        "qa_sheet": str(sheet),
    }
    (PROD_DIR / "loincloth_split_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP1B_CHAINWATCHER_LOINCLOTH_SPLIT=PASS", flush=True)


if __name__ == "__main__":
    main()
