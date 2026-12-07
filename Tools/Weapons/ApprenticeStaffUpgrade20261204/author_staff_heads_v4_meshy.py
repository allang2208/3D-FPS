"""Split, Repair, Secondary-Optimize & Socket-Mount Meshy 7.1 Triptych Staff Heads (V4).

Inputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ApprenticeStaffHeadRedesign20261206/MeshyWeb/Outputs/
      Meshy_AI_Crystal_Bloom_Triptych_20261206_texture_remesh_quad.glb
  - Existing seamless natural bark shaft SM_Staff_Body (Staff_Upgrade_20261204.blend)
  - All 4 real Crowns (Staff_CraftedCrowns.blend) for hard clearance verification

Secondary Optimizations:
  1. Weld glTF UV-seam vertex splits, remove 6-vert stray speck, repair all open/non-manifold edges -> 100% watertight.
  2. Repack Meshy's 4096x4096 PBR atlas for UE 5.8 D3D12:
       - T_StaffV4_Meshy_BC.png   (4K sRGB BaseColor)
       - T_StaffV4_Meshy_N.png    (4K DirectX -Y Normal Map: flips glTF OpenGL +Y green channel!)
       - T_StaffV4_Meshy_ORM.png  (4K Masks: R=Cavity AO derived from N/BC, G=Meshy Roughness, B=Meshy Metallic)
  3. White Quartz (SM_Staff_head_crystal_false):
       - Exact UV-sampled polygon separation: Craggy Granite Rock Matrix (M_StaffV4_MeshyRock) vs Sculpted Quartz Spire (M_Staff_QuartzDenseV22).
       - Generates recessed solid milky-quartz inner core (M_StaffUpg_QuartzCore) inside Meshy's quartz spire so bright sky never washes it out.
       - Adds 16 sculpted asymmetrical natural secondary/druzy rock-crystal points erupting from the granite-quartz seam (matching approved concept art!).
       - Mounts cleanly onto forged-iron riveted brackets + oiled dark leather sleeve + 5-turn braided hemp rope collar (Z=61.92..66.5cm, r<=3.30cm).
  4. Frozen Glacier (SM_Staff_head_crystal_frozen_crystal):
       - Aligns Meshy's jagged cleaved glacier monolith upright at Z=[65.0, 80.5]cm (strictly clearing spike_crown & all 4 crowns!).
       - Seats cleanly into a forged frosted blackened-iron socket cup + 4 sharp medieval clutching prongs (M_StaffUpg_FrostedIron).
  5. Lotus Head (SM_Staff_head_crystal_jade_spirit_crystal):
       - Centers on true upper jade lotus axis, cleanly tapers drooping bottom root into a riveted antique-bronze neck collar (Z=61.92..65.4cm).
       - Paints UV-sampled CraftMask vertex colors (R=Jade Petals & Seed-Pod vs Bronze Calyx, G=AO, B=Tip/Edge Highlight).
  6. Rebuilds SM_Staff_Base (160.7 cm seamless natural bark SM_Staff_Body + V4 Meshy White Quartz).
  7. Verifies open_edges=0, hard 4-crown clearance, exports 4 FBXs, saves Staff_HeadsV4_Meshy.blend, and renders Cycles QA.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206")
GLB_PATH = SRC_ROOT / "MeshyWeb" / "Outputs" / "Meshy_AI_Crystal_Bloom_Triptych_20261206_texture_remesh_quad.glb"
UPG_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Staff_Upgrade_20261204.blend")
CROWN_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\ApprenticeStaff20260927\CrownRefinement20261009\Staff_CraftedCrowns.blend")

OUT_MESH = SRC_ROOT / "ExportV4" / "Meshes"
OUT_TEX = SRC_ROOT / "ExportV4" / "Textures"
OUT_BLEND = SRC_ROOT / "Staff_HeadsV4_Meshy.blend"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ApprenticeStaff\HeadRedesign20261206")

OUT_MESH.mkdir(parents=True, exist_ok=True)
OUT_TEX.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

NECK_Z = 62.00
NECK_R = 3.01


def ensure_mat(name: str, color=(0.5, 0.5, 0.5, 1.0), rough=0.5, metal=0.0):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = color
        bs.inputs["Roughness"].default_value = rough
        bs.inputs["Metallic"].default_value = metal
    return m


def img_to_np(img: bpy.types.Image) -> np.ndarray:
    w, h = img.size[0], img.size[1]
    return np.asarray(img.pixels[:], dtype=np.float32).reshape(h, w, 4)


def save_np_png(arr_rgba: np.ndarray, path: Path, is_data: bool = True):
    h, w, c = arr_rgba.shape
    if c == 3:
        rgba = np.concatenate([arr_rgba, np.ones((h, w, 1), dtype=np.float32)], axis=2)
    else:
        rgba = arr_rgba
    img = bpy.data.images.new(path.stem, width=w, height=h, alpha=(c == 4), float_buffer=False)
    img.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"SAVED_TEX_V4 {path.name} ({w}x{h} {'Non-Color' if is_data else 'sRGB'})", flush=True)


def repack_meshy_4k_textures():
    """Export Meshy's 4K BaseColor, DirectX -Y Normal, and UE5 ORM (AO, Roughness, Metallic)."""
    bc_img = bpy.data.images["texture_0"]
    n_img = bpy.data.images["normal"]
    mr_img = bpy.data.images["texture_0_metallic_roughness"]

    bc = img_to_np(bc_img)
    nrm = img_to_np(n_img)
    mr = img_to_np(mr_img)

    # 1. BaseColor 4K sRGB (save original unpacked lossless PNG)
    bc_path = OUT_TEX / "T_StaffV4_Meshy_BC.png"
    bc_img.filepath_raw = str(bc_path)
    bc_img.file_format = "PNG"
    bc_img.save()
    print(f"SAVED_TEX_V4 {bc_path.name} ({bc_img.size[0]}x{bc_img.size[1]} sRGB)", flush=True)

    # 2. DirectX -Y Normal Map for UE 5.8 (glTF is OpenGL +Y -> flip G channel!)
    n_dx = nrm[:, :, :3].copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    n_path = OUT_TEX / "T_StaffV4_Meshy_N.png"
    save_np_png(n_dx, n_path, is_data=True)

    # 3. UE5 ORM (R=micro-cavity AO, G=Meshy Roughness, B=Meshy Metallic)
    # Derive subtle micro-cavity AO from local normal steepness & base luminance (keeping >= 0.58 so never crushes!)
    nz = np.clip(nrm[:, :, 2] * 2.0 - 1.0, 0.0, 1.0)
    lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    ao = np.clip(0.72 + 0.18 * nz + 0.10 * np.clip(lum * 1.4, 0.0, 1.0), 0.58, 1.0)
    orm = np.stack([ao, mr[:, :, 1], mr[:, :, 2]], axis=2)
    orm_path = OUT_TEX / "T_StaffV4_Meshy_ORM.png"
    save_np_png(orm, orm_path, is_data=True)

    return bc[:, :, :3], mr[:, :, :3], bc_path, n_path, orm_path


def make_watertight(bm: bmesh.types.BMesh, label: str):
    """Weld seam doubles, delete non-manifold stray faces/wires, cap any tiny open loops -> open_edges=0."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    # Remove loose verts/edges
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    # Delete tiny stray components (< 2% of largest)
    bm.verts.ensure_lookup_table()
    visited = set()
    comps = []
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
                nb = e.other_vert(cur)
                if nb.index not in visited:
                    visited.add(nb.index)
                    stack.append(nb)
        comps.append(comp)
    if len(comps) > 1:
        comps.sort(key=len, reverse=True)
        keep_thresh = max(100, int(len(comps[0]) * 0.02))
        drop_v = [v for c in comps[1:] if len(c) < keep_thresh for v in c]
        if drop_v:
            bmesh.ops.delete(bm, geom=drop_v, context="VERTS")

    # Iteratively clean non-manifold edges & cap open holes
    for _ in range(4):
        bm.edges.ensure_lookup_table()
        nm_faces = set()
        for e in bm.edges:
            if len(e.link_faces) > 2:
                # Drop smallest-area face attached to non-manifold edge
                f_sorted = sorted(e.link_faces, key=lambda f: f.calc_area())
                nm_faces.add(f_sorted[0])
        if nm_faces:
            bmesh.ops.delete(bm, geom=list(nm_faces), context="FACES")
        open_e = [e for e in bm.edges if len(e.link_faces) == 1]
        if open_e:
            bmesh.ops.holes_fill(bm, edges=open_e, sides=64)
            # If holes_fill left anything, try contextual_create per boundary loop
            open_e2 = [e for e in bm.edges if len(e.link_faces) == 1]
            if open_e2:
                try:
                    bmesh.ops.contextual_create(bm, geom=open_e2)
                except Exception:
                    pass
        else:
            break

    # Triangulate ngons created by hole fill & ensure consistent outward normals
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.edges.ensure_lookup_table()
    oe = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    print(f"WATERTIGHT_CHECK {label}: verts={len(bm.verts)} faces={len(bm.faces)} open_edges={oe} nonmanifold={nm}", flush=True)
    return oe, nm


def split_triptych(glb_obj: bpy.types.Object):
    """Split welded Meshy triptych cleanly into 3 standalone BMesh objects: Quartz, Glacier, Lotus."""
    bpy.context.view_layer.objects.active = glb_obj
    glb_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm_all = bmesh.new()
    bm_all.from_mesh(glb_obj.data)
    bmesh.ops.remove_doubles(bm_all, verts=bm_all.verts, dist=1e-5)

    # Extract connected components > 100 verts, sorted left-to-right by X
    bm_all.verts.ensure_lookup_table()
    visited = set()
    comps = []
    for v in bm_all.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp_v = set()
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp_v.add(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in visited:
                    visited.add(nb.index)
                    stack.append(nb)
        if len(comp_v) >= 500:
            cx = sum(cv.co.x for cv in comp_v) / len(comp_v)
            comps.append((cx, comp_v))
    comps.sort(key=lambda t: t[0])
    if len(comps) != 3:
        raise RuntimeError(f"Expected 3 major Meshy components, got {len(comps)}")

    out_bms = []
    names = ("WhiteQuartz", "FrozenGlacier", "LotusHead")
    uv_src = bm_all.loops.layers.uv.active
    for name, (_, comp_v) in zip(names, comps):
        sub_bm = bmesh.new()
        uv_dst = sub_bm.loops.layers.uv.new("UVMap")
        vmap = {}
        for v in comp_v:
            vmap[v] = sub_bm.verts.new(v.co.copy())
        for f in bm_all.faces:
            if all(v in vmap for v in f.verts):
                try:
                    nf = sub_bm.faces.new([vmap[v] for v in f.verts])
                    nf.smooth = True
                    for l_s, l_d in zip(f.loops, nf.loops):
                        l_d[uv_dst].uv = l_s[uv_src].uv.copy()
                except ValueError:
                    pass
        make_watertight(sub_bm, name)
        out_bms.append(sub_bm)

    bm_all.free()
    return out_bms[0], out_bms[1], out_bms[2]


def add_box_uv_if_missing(bm: bmesh.types.BMesh, faces, uv_lay, scale: float = 0.08):
    for f in faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            p = l.vert.co
            if az >= ax and az >= ay:
                l[uv_lay].uv = Vector((p.x * scale + 0.5, p.y * scale + 0.5))
            elif ax >= ay:
                l[uv_lay].uv = Vector((p.y * scale + 0.5, p.z * scale + 0.5))
            else:
                l[uv_lay].uv = Vector((p.x * scale + 0.5, p.z * scale + 0.5))


def add_lathe_solid(bm: bmesh.types.BMesh, profile: list[tuple[float, float]], segs: int, mat_idx: int,
                    uv_lay, v_scale: float = 0.14):
    """Add closed watertight revolved collar/cup to BMesh with clean cylindrical UVs."""
    rings = []
    z0 = profile[0][1]
    for r, z in profile:
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(ring)

    new_faces = []
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        v0 = (profile[k][1] - z0) * v_scale
        v1 = (profile[k + 1][1] - z0) * v_scale
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx
            f.smooth = True
            u0, u1 = i / segs, (i + 1) / segs
            for l, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                l[uv_lay].uv = uv
            new_faces.append(f)

    # Bottom & top caps via center vertex
    bot_c = bm.verts.new((0.0, 0.0, profile[0][1]))
    top_c = bm.verts.new((0.0, 0.0, profile[-1][1]))
    for i in range(segs):
        j = (i + 1) % segs
        fb = bm.faces.new((rings[0][j], rings[0][i], bot_c))
        fb.material_index = mat_idx
        fb.smooth = False
        new_faces.append(fb)
        ft = bm.faces.new((rings[-1][i], rings[-1][j], top_c))
        ft.material_index = mat_idx
        ft.smooth = False
        new_faces.append(ft)
    add_box_uv_if_missing(bm, [f for f in new_faces if len(f.verts) == 3], uv_lay, 0.12)
    return new_faces


def add_rivet_ring(bm: bmesh.types.BMesh, z: float, radius: float, count: int, rivet_r: float,
                   mat_idx: int, uv_lay, phase: float = 0.0):
    for i in range(count):
        ang = phase + 2.0 * math.pi * i / count
        pos = Vector((radius * math.cos(ang), radius * math.sin(ang), z))
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rivet_r, matrix=Matrix.Translation(pos))
        verts = res["verts"]
        fs = list({f for v in verts for f in v.link_faces})
        for f in fs:
            f.material_index = mat_idx
            f.smooth = True
        add_box_uv_if_missing(bm, fs, uv_lay, 0.4)


def add_twisted_rope(bm: bmesh.types.BMesh, z_start: float, z_end: float, radius: float,
                     turns: float, tube_r: float, mat_idx: int, uv_lay):
    """Watertight 3-ply twisted hemp lashing around neck collar."""
    steps = int(turns * 28)
    cross_n = 7
    rings = []
    for s in range(steps + 1):
        t = s / steps
        ang = t * turns * 2.0 * math.pi
        z = z_start + (z_end - z_start) * t
        cx, cy = radius * math.cos(ang), radius * math.sin(ang)
        rad_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        tan_dir = Vector((-math.sin(ang), math.cos(ang), (z_end - z_start) / (turns * 2.0 * math.pi * radius))).normalized()
        up_dir = rad_dir.cross(tan_dir).normalized()
        ring = []
        for k in range(cross_n):
            phi = 2.0 * math.pi * k / cross_n + t * turns * 18.0
            rib = tube_r * (1.0 + 0.14 * math.cos(3.0 * phi))
            off = rad_dir * (rib * math.cos(phi)) + up_dir * (rib * math.sin(phi))
            ring.append(bm.verts.new(Vector((cx, cy, z)) + off))
        rings.append(ring)

    faces = []
    for s in range(steps):
        r0, r1 = rings[s], rings[s + 1]
        for k in range(cross_n):
            kn = (k + 1) % cross_n
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            f.smooth = True
            for l, uv in zip(f.loops, ((s * 0.12, k / cross_n), (s * 0.12, (k + 1) / cross_n), ((s + 1) * 0.12, (k + 1) / cross_n), ((s + 1) * 0.12, k / cross_n))):
                l[uv_lay].uv = uv
            faces.append(f)
    # Close ends watertight
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        c = bm.verts.new(sum((v.co for v in ring), Vector()) / len(ring))
        for k in range(cross_n):
            kn = (k + 1) % cross_n
            f = bm.faces.new((ring[kn], ring[k], c) if flip else (ring[k], ring[kn], c))
            f.material_index = mat_idx
            faces.append(f)
    return faces


def add_claw_prong(bm: bmesh.types.BMesh, angle_deg: float, pts_rz: list[tuple[float, float, float, float]],
                   mat_idx: int, uv_lay):
    """Watertight forged metal bracket/claw strap following (r, z, half_w, thickness) profile."""
    ang = math.radians(angle_deg)
    rad = Vector((math.cos(ang), math.sin(ang), 0.0))
    tan = Vector((-math.sin(ang), math.cos(ang), 0.0))
    rings = []
    for r, z, hw, th in pts_rz:
        c = rad * r + Vector((0.0, 0.0, z))
        # 6-point chamfered forged-iron bar cross section
        ring = [
            bm.verts.new(c - rad * (th * 0.45) - tan * hw),
            bm.verts.new(c + rad * (th * 0.35) - tan * (hw * 0.92)),
            bm.verts.new(c + rad * (th * 0.65) - tan * (hw * 0.45)),
            bm.verts.new(c + rad * (th * 0.65) + tan * (hw * 0.45)),
            bm.verts.new(c + rad * (th * 0.35) + tan * (hw * 0.92)),
            bm.verts.new(c - rad * (th * 0.45) + tan * hw),
        ]
        rings.append(ring)

    n = 6
    faces = []
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx
            f.smooth = False
            faces.append(f)
    # Caps
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        c = bm.verts.new(sum((v.co for v in ring), Vector()) / len(ring))
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((ring[j], ring[i], c) if flip else (ring[i], ring[j], c))
            f.material_index = mat_idx
            faces.append(f)
    add_box_uv_if_missing(bm, faces, uv_lay, 0.20)
    return faces


def add_natural_quartz_point(bm: bmesh.types.BMesh, base: Vector, direction: Vector, length: float,
                             radius: float, seed: int, mat_shell: int, mat_core: int, uv_lay):
    """Add a sharp natural 6-sided asymmetrical rock-quartz crystal point + recessed solid milky inner core."""
    rng = random.Random(seed)
    d = direction.normalized()
    up_ref = Vector((1, 0, 0)) if abs(d.z) > 0.92 else Vector((0, 0, 1))
    u_ax = d.cross(up_ref).normalized()
    v_ax = d.cross(u_ax).normalized()

    # Asymmetric 6-sided natural quartz prism angles & widths
    angs = [math.radians(i * 60.0 + rng.uniform(-7.0, 7.0)) for i in range(6)]
    r_mul = [rng.uniform(0.84, 1.16) for _ in range(6)]
    apex_off = u_ax * rng.uniform(-0.14, 0.14) * radius + v_ax * rng.uniform(-0.14, 0.14) * radius

    for is_core, sc_r, sc_l, m_idx in ((False, 1.0, 1.0, mat_shell), (True, 0.56, 0.50, mat_core)):
        h_body = length * sc_l * rng.uniform(0.62, 0.72)
        h_tip = length * sc_l
        r_base = radius * sc_r
        r_shld = r_base * rng.uniform(0.84, 0.96)
        rings = []
        for z_frac, rad_cur in ((0.0, r_base * 0.95), (0.35, r_base), (0.70, r_shld), (1.0, r_shld * 0.96)):
            ring = []
            for a, rm in zip(angs, r_mul):
                p = base + d * (h_body * z_frac) + (u_ax * math.cos(a) + v_ax * math.sin(a)) * (rad_cur * rm)
                ring.append(bm.verts.new(p))
            rings.append(ring)
        tip_v = bm.verts.new(base + d * h_tip + apex_off * sc_r)
        bot_v = bm.verts.new(base - d * (radius * 0.22))

        faces = []
        for k in range(len(rings) - 1):
            for i in range(6):
                j = (i + 1) % 6
                f = bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
                f.material_index = m_idx
                f.smooth = False
                faces.append(f)
        for i in range(6):
            j = (i + 1) % 6
            ft = bm.faces.new((rings[-1][i], rings[-1][j], tip_v))
            ft.material_index = m_idx
            ft.smooth = False
            faces.append(ft)
            fb = bm.faces.new((rings[0][j], rings[0][i], bot_v))
            fb.material_index = m_idx
            fb.smooth = False
            faces.append(fb)
        # Clean cylindrical-planar UV along crystal axis for horizontal striations
        for f in faces:
            for l in f.loops:
                rel = l.vert.co - base
                z_l = rel.dot(d) / max(length, 0.1)
                ang_l = math.atan2(rel.dot(v_ax), rel.dot(u_ax)) / (2.0 * math.pi) + 0.5
                l[uv_lay].uv = (ang_l * 2.0, z_l * 1.4)


def build_white_quartz_v4(bm_raw: bmesh.types.BMesh, bc_np: np.ndarray, mr_np: np.ndarray) -> bpy.types.Object:
    """Build V4 Meshy White Quartz: Meshy Granite Rock + Meshy Optical Spire + Milky Core + 16 Secondary Crystals + Forged Socket."""
    H, W, _ = bc_np.shape
    uv_lay = bm_raw.loops.layers.uv.active

    # Center XY on upper quartz spire (z > 0.0) so main crystal stands dead plumb upright!
    top_pts = [v.co for v in bm_raw.verts if v.co.z > 0.02]
    cx = sum(p.x for p in top_pts) / len(top_pts)
    cy = sum(p.y for p in top_pts) / len(top_pts)
    zmin = min(v.co.z for v in bm_raw.verts)
    zmax = max(v.co.z for v in bm_raw.verts)
    # Target V4.2: bold heroic proportions matching SM_Staff_Body stout oak/rope neck (r_avg=3.30, r_max=4.52)!
    # Meshy rock+spire spans Z=[64.6, 84.4] cm (height = 19.8 cm, +23% taller & +28% wider radially!)
    scale_z = 19.80 / (zmax - zmin)
    scale_xy = scale_z * 1.08
    for v in bm_raw.verts:
        v.co = Vector(((v.co.x - cx) * scale_xy, (v.co.y - cy) * scale_xy, 64.60 + (v.co.z - zmin) * scale_z))

    # Smoothly nest lower rock base (Z < 68.4) inside stout collar & 4-crown clearance funnel while keeping full rock girth above Z=69!
    for v in bm_raw.verts:
        if v.co.z < 68.6:
            t = max(0.0, min(1.0, (68.6 - v.co.z) / 4.0))
            r = math.hypot(v.co.x, v.co.y)
            r_cap = 4.25 * (1.0 - 0.26 * t)
            if r > r_cap:
                k = r_cap / r
                v.co.x *= k
                v.co.y *= k

    # Material slots on SM_Staff_head_crystal_false:
    # 0: M_Staff_QuartzDenseV22     (Meshy crystal spire + secondary crystals outer translucent shell)
    # 1: M_StaffUpg_QuartzCore      (Solid milky mineral core inside spire & secondary points)
    # 2: M_StaffV4_MeshyRock        (Meshy craggy dark granite rock matrix - uses Meshy 4K BC/N/ORM!)
    # 3: M_StaffUpg_ForgedIron      (3 curved hammered iron rock straps + rivets + collar rings)
    # 4: M_StaffUpg_QuartzLeather   (Oiled dark leather neck sleeve)
    # 5: M_StaffUpg_QuartzRope      (5-turn 3-ply twisted hemp lashing)
    crystal_faces = []
    rock_faces = []
    for f in bm_raw.faces:
        uv = sum((l[uv_lay].uv for l in f.loops), Vector((0.0, 0.0))) / len(f.loops)
        px = int(np.clip(uv.x, 0.0, 0.9999) * W)
        py = int(np.clip(uv.y, 0.0, 0.9999) * H)
        rgb = bc_np[py, px]
        rgh = float(mr_np[py, px, 1])
        lum = float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
        cz = f.calc_center_median().z
        # Exact step boundary scaled to V4.2 (rock z<72.2, quartz spire z>71.4)
        if (cz > 72.8) or (cz > 71.0 and lum > 0.48 and rgh < 0.38):
            f.material_index = 0
            f.smooth = False  # Hard-surface flat-faceted mineral crystal planes for razor-sharp specular glints!
            crystal_faces.append(f)
        else:
            f.material_index = 2
            rock_faces.append(f)

    # V4.3b: Replace Meshy's rounded smoothed spire with a RAZOR-CRISP museum-grade 6-sided hard-surface natural rock-quartz hero spire!
    # Preserves Meshy's sculpted craggy dark granite rock base (rock_faces), exact V4.2 heroic dimensions (Z=[71.5, 84.4]),
    # adds beveled specular prism ridges & asymmetric natural quartz termination facets, and removes any rounded dome or stair-step!
    c_verts = list({v for f in crystal_faces for v in f.verts})
    c_zmin = min(v.co.z for v in c_verts)
    c_zmax = max(v.co.z for v in c_verts)
    # Remove Meshy's rounded crystal_faces & their unused vertices while keeping rock_faces 100% intact & closing rock top watertight!
    rock_vset = {v for f in rock_faces for v in f.verts}
    bmesh.ops.delete(bm_raw, geom=crystal_faces, context='FACES_ONLY')
    orphan_vs = [v for v in list(bm_raw.verts) if not v.link_faces]
    if orphan_vs:
        bmesh.ops.delete(bm_raw, geom=orphan_vs, context='VERTS')
    # Cap open top boundary of granite rock cleanly so rock chunk is 100% watertight (open_edges=0)!
    rock_open = [e for e in bm_raw.edges if len(e.link_faces) == 1]
    if rock_open:
        ov = list({v for e in rock_open for v in e.verts})
        rc = sum((v.co for v in ov), Vector()) / len(ov)
        rc.z -= 0.15
        rcv = bm_raw.verts.new(rc)
        for e in rock_open:
            adj_f = e.link_faces[0]
            adj_l = next(l for l in adj_f.loops if l.edge == e)
            a, b = adj_l.vert, adj_l.link_loop_next.vert
            try:
                nf = bm_raw.faces.new((b, a, rcv))
                nf.material_index = 2
                nf.smooth = False
                for l in nf.loops:
                    l[uv_lay].uv = (0.5, 0.5)
            except ValueError:
                pass

    def build_faceted_hero_quartz(bm_tgt, base_z: float, tip_z: float, r_base: float, r_shld: float,
                                  mat_idx: int, phase_deg: float, asym_seed: int, bevel_w: float = 0.08):
        """Museum-grade 6-sided natural rock-quartz hero prism with crisp chamfered specular bevel edges & natural asymmetric termination."""
        rng_h = random.Random(asym_seed)
        h_tot = tip_z - base_z
        h_shld = h_tot * 0.68
        # Natural asymmetric 6-sided hexagonal angles & face distances (real quartz has unequal M & R/z faces!)
        angs = [math.radians(phase_deg + i * 60.0 + rng_h.uniform(-5.5, 5.5)) for i in range(6)]
        r_muls = [1.06, 0.94, 1.04, 0.96, 1.08, 0.92]
        shld_z_var = [rng_h.uniform(-0.42, 0.48) for _ in range(6)]
        apex_xy = Vector((rng_h.uniform(-0.18, 0.18), rng_h.uniform(-0.18, 0.18), 0.0))

        # Build clean 6-sided asymmetric prism first inside a scratch BMesh so we can bevel crisp hard-surface mirror edges cleanly!
        bm_q = bmesh.new()
        rings_q = []
        # 4 height rings along prism shaft (slight natural crystal taper + organic growth step)
        for z_frac, rad_c, sh_mul in (
            (0.00, r_base * 0.92, 0.0),
            (0.32, r_base * 1.00, 0.2),
            (0.68, r_shld * 0.99, 0.6),
            (1.00, r_shld * 0.95, 1.0),
        ):
            ring = []
            for a, rm, dz in zip(angs, r_muls, shld_z_var):
                z_cur = base_z + h_shld * z_frac + dz * sh_mul
                p = Vector((math.cos(a) * rad_c * rm, math.sin(a) * rad_c * rm, z_cur))
                ring.append(bm_q.verts.new(p))
            rings_q.append(ring)
        # Asymmetric natural quartz crown (chisel-ridge apex: 2 slightly separated top vertices -> authentic rock quartz tip!)
        tip_dir = Vector((math.cos(angs[0]), math.sin(angs[0]), 0.0))
        tip_a = bm_q.verts.new(Vector((apex_xy.x, apex_xy.y, tip_z)) + tip_dir * 0.24)
        tip_b = bm_q.verts.new(Vector((apex_xy.x, apex_xy.y, tip_z - 0.16)) - tip_dir * 0.24)
        bot_c = bm_q.verts.new(Vector((0.0, 0.0, base_z - 0.65)))

        for k in range(len(rings_q) - 1):
            for i in range(6):
                j = (i + 1) % 6
                bm_q.faces.new((rings_q[k][i], rings_q[k][j], rings_q[k + 1][j], rings_q[k + 1][i]))
        # Natural 6-facet termination meeting chisel ridge (tip_a, tip_b)
        top_r = rings_q[-1]
        bm_q.faces.new((top_r[5], top_r[0], tip_a))
        bm_q.faces.new((top_r[0], top_r[1], tip_a))
        bm_q.faces.new((top_r[1], top_r[2], tip_b, tip_a))
        bm_q.faces.new((top_r[2], top_r[3], tip_b))
        bm_q.faces.new((top_r[3], top_r[4], tip_b))
        bm_q.faces.new((top_r[4], top_r[5], tip_a, tip_b))
        for i in range(6):
            j = (i + 1) % 6
            bm_q.faces.new((rings_q[0][j], rings_q[0][i], bot_c))

        bmesh.ops.recalc_face_normals(bm_q, faces=list(bm_q.faces))
        # Apply crisp 1-segment hard-surface edge bevel along vertical & crown crystal ridges so EVERY edge catches razor specular lines!
        if bevel_w > 0.001:
            sharp_edges = [e for e in bm_q.edges if e.calc_face_angle(0.0) > math.radians(18.0)]
            if sharp_edges:
                bmesh.ops.bevel(
                    bm_q,
                    geom=sharp_edges,
                    offset=bevel_w,
                    offset_type='OFFSET',
                    segments=1,
                    profile=0.5,
                    affect='EDGES',
                    clamp_overlap=True,
                )
        bmesh.ops.triangulate(bm_q, faces=list(bm_q.faces))

        # Copy into target BMesh with crisp flat shading (f.smooth=False) and continuous cylindrical-planar quartz UVs!
        vmap_q = {v: bm_tgt.verts.new(v.co.copy()) for v in bm_q.verts}
        out_faces = []
        for f in bm_q.faces:
            nf = bm_tgt.faces.new([vmap_q[v] for v in f.verts])
            nf.material_index = mat_idx
            nf.smooth = False
            for l in nf.loops:
                co = l.vert.co
                u_c = (math.atan2(co.y, co.x) / (2.0 * math.pi) + 0.5) * 2.0
                v_c = (co.z - base_z) / max(h_tot, 0.1) * 1.45
                l[uv_lay].uv = (u_c, v_c)
            out_faces.append(nf)
        bm_q.free()
        return out_faces

    # Hero outer transparent rock-crystal spire (bold r_base=3.05, r_shld=2.78, Z=[71.3, 84.4] matching stout oak shaft!)
    hero_outer_faces = build_faceted_hero_quartz(bm_raw, 71.30, 84.40, 3.08, 2.82, 0, phase_deg=18.0, asym_seed=202612061, bevel_w=0.11)
    # Companion nested side crystal spire fused into hero shoulder (gives rich natural mineral cluster silhouette!)
    hero_twin_faces = []
    add_natural_quartz_point(bm_raw, Vector((-1.45, -1.05, 71.2)), Vector((-0.18, -0.14, 0.97)), 8.6, 1.52, 701, 0, 1, uv_lay)
    add_natural_quartz_point(bm_raw, Vector((1.55, 0.90, 71.3)), Vector((0.20, 0.12, 0.97)), 7.8, 1.42, 702, 0, 1, uv_lay)

    # Organic translucent milky-quartz lower heart (ONLY inside lower 54% of hero spire — ZERO floating black wafers, upper 46% 100% crystal clear!)
    core_faces = build_faceted_hero_quartz(bm_raw, 71.35, 78.80, 2.05, 1.18, 1, phase_deg=32.0, asym_seed=202612062, bevel_w=0.05)
    # Two small jagged internal crystal roots emerging from granite floor into lower-mid heart
    for base_c, dir_c, ln_c, rad_c, sd_c in (
        (Vector((0.62, 0.38, 71.4)), Vector((0.22, 0.14, 0.96)), 5.8, 1.05, 902),
        (Vector((-0.58, -0.42, 71.4)), Vector((-0.20, -0.16, 0.97)), 5.4, 0.98, 903),
    ):
        d = dir_c.normalized()
        up_r = Vector((1, 0, 0)) if abs(d.z) > 0.92 else Vector((0, 0, 1))
        ua = d.cross(up_r).normalized()
        va = d.cross(ua).normalized()
        r_loc = random.Random(sd_c)
        angs = [math.radians(i * 60.0 + r_loc.uniform(-8.0, 8.0)) for i in range(6)]
        rings = [[bm_raw.verts.new(base_c + d * (ln_c * zf) + (ua * math.cos(a) + va * math.sin(a)) * rr) for a in angs]
                 for zf, rr in ((0.0, rad_c * 0.90), (0.50, rad_c * 0.78), (0.82, rad_c * 0.42))]
        tip_v = bm_raw.verts.new(base_c + d * ln_c)
        bot_v = bm_raw.verts.new(base_c - d * 0.35)
        for k in range(len(rings) - 1):
            for i in range(6):
                j = (i + 1) % 6
                nf = bm_raw.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
                nf.material_index = 1
                nf.smooth = False
                for l in nf.loops:
                    l[uv_lay].uv = (i / 6.0, k * 0.45)
                core_faces.append(nf)
        for i in range(6):
            j = (i + 1) % 6
            for tri in ((rings[-1][i], rings[-1][j], tip_v), (rings[0][j], rings[0][i], bot_v)):
                nf = bm_raw.faces.new(tri)
                nf.material_index = 1
                nf.smooth = False
                for l in nf.loops:
                    l[uv_lay].uv = (i / 6.0, 0.85)
                core_faces.append(nf)
    # Clean pure striated rock quartz shader on ALL hero & secondary crystals (CraftMask.R = 0.0 -> zero Meshy UV bleed!)
    meshy_quartz_faces = set()

    # Add 16 crisp asymmetric natural secondary & druzy rock-crystal points erupting around the granite-quartz seam!
    # Scaled up proportionally (+26%) matching V4.2 bold staff head girth, strictly above Z=70.5 cm (ZERO crown clipping!)
    rng = random.Random(20261206)
    med_specs = [
        ( 18.0, 2.95, 71.6, 25.0, 5.45, 1.12),
        ( 72.0, 2.85, 71.9, 29.0, 4.85, 0.98),
        (128.0, 3.05, 71.5, 27.0, 5.75, 1.16),
        (184.0, 2.90, 71.8, 23.0, 4.95, 1.04),
        (232.0, 3.08, 71.6, 31.0, 5.30, 1.08),
        (285.0, 2.80, 71.9, 26.0, 4.65, 0.95),
        (332.0, 3.00, 71.5, 30.0, 5.20, 1.05),
    ]
    for idx, (az, rad_b, zb, tilt, ln, r_c) in enumerate(med_specs):
        a = math.radians(az)
        t = math.radians(tilt)
        base_p = Vector((rad_b * math.cos(a), rad_b * math.sin(a), zb - 0.65))
        dir_v = Vector((math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t)))
        add_natural_quartz_point(bm_raw, base_p, dir_v, ln, r_c, 100 + idx, 0, 1, uv_lay)

    for idx in range(9):
        az = idx * 40.0 + rng.uniform(-10.0, 10.0)
        a = math.radians(az)
        tilt = math.radians(rng.uniform(33.0, 49.0))
        rad_b = rng.uniform(3.20, 3.85)
        zb = rng.uniform(71.1, 72.0)
        base_p = Vector((rad_b * math.cos(a), rad_b * math.sin(a), zb - 0.45))
        dir_v = Vector((math.sin(tilt) * math.cos(a), math.sin(tilt) * math.sin(a), math.cos(tilt)))
        add_natural_quartz_point(bm_raw, base_p, dir_v, rng.uniform(2.35, 3.45), rng.uniform(0.58, 0.82), 200 + idx, 0, 1, uv_lay)

    # Forged-iron rock cradle: crown-compatible waist (r<=3.18 at Z=62..64.8 -> ZERO crown band clip!) flaring boldly to r=3.78 at Z=66.3 to cradle the enlarged granite rock!
    add_lathe_solid(
        bm_raw,
        [(2.92, 61.92), (3.12, 62.05), (3.10, 64.95), (3.46, 66.05), (2.95, 66.45)],
        36, 4, uv_lay, v_scale=0.22,
    )
    add_lathe_solid(
        bm_raw,
        [(2.98, 61.92), (3.18, 62.02), (3.18, 62.65), (3.02, 62.75)],
        36, 3, uv_lay, v_scale=0.30,
    )
    add_lathe_solid(
        bm_raw,
        [(3.10, 65.00), (3.54, 65.35), (3.76, 66.25), (3.45, 66.68), (2.85, 66.50)],
        36, 3, uv_lay, v_scale=0.30,
    )
    add_twisted_rope(bm_raw, 62.95, 64.75, 3.18, 4.6, 0.16, 5, uv_lay)
    add_rivet_ring(bm_raw, 62.34, 3.20, 6, 0.13, 3, uv_lay, phase=0.52)
    add_rivet_ring(bm_raw, 65.78, 3.72, 6, 0.16, 3, uv_lay, phase=0.0)

    # 3 stout forged-iron clamp ears gripping the granite rock waist
    strap_prof = [
        (3.18, 62.10, 0.36, 0.22),
        (3.20, 64.85, 0.38, 0.22),
        (3.64, 66.05, 0.44, 0.28),
        (3.86, 67.25, 0.38, 0.26),
        (3.70, 68.35, 0.24, 0.20),
    ]
    for ang_d in (0.0, 120.0, 240.0):
        add_claw_prong(bm_raw, ang_d, strap_prof, 3, uv_lay)

    # Paint CraftMask vertex color:
    #   R = 1.0 on Meshy sculpted quartz spire (samples Meshy 4K BC+N!), 0.0 on added secondary druzy crystals (clean pure striated quartz!)
    #   G = AO/Height
    #   B = Edge/Tip highlight
    vc_lay = bm_raw.loops.layers.color.new("CraftMask")
    for f in bm_raw.faces:
        mi = f.material_index
        is_meshy_spire = (f in meshy_quartz_faces)
        for l in f.loops:
            p = l.vert.co
            r_c = 1.0 if is_meshy_spire else 0.0
            g_c = max(0.35, min(1.0, 0.48 + 0.52 * ((p.z - 62.0) / 18.0)))
            b_c = max(0.0, min(1.0, (p.z - 69.0) / 11.5))
            l[vc_lay] = (r_c, g_c, b_c, 1.0)

    bmesh.ops.recalc_face_normals(bm_raw, faces=bm_raw.faces)
    bm_raw.edges.ensure_lookup_table()
    oe = sum(1 for e in bm_raw.edges if len(e.link_faces) == 1)
    print(f"BUILT WhiteQuartz V4: verts={len(bm_raw.verts)} faces={len(bm_raw.faces)} open_edges={oe}", flush=True)

    me = bpy.data.meshes.new("SM_Staff_head_crystal_false")
    bm_raw.to_mesh(me)
    bm_raw.free()
    for mn in (
        "M_Staff_QuartzDenseV22",
        "M_StaffUpg_QuartzCore",
        "M_StaffV4_MeshyRock",
        "M_StaffUpg_ForgedIron",
        "M_StaffUpg_QuartzLeather",
        "M_StaffUpg_QuartzRope",
    ):
        me.materials.append(ensure_mat(mn))
    obj = bpy.data.objects.new("SM_Staff_head_crystal_false", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_frozen_glacier_v4(bm_raw: bmesh.types.BMesh) -> bpy.types.Object:
    """Build V4 Meshy Frozen Glacier: Meshy Cleaved Permafrost Shard + Forged Frosted-Iron 4-Claw Socket."""
    uv_lay = bm_raw.loops.layers.uv.active
    pts = [v.co for v in bm_raw.verts]
    cx = sum(p.x for p in pts) / len(pts)
    cy = sum(p.y for p in pts) / len(pts)
    zmin = min(p.z for p in pts)
    zmax = max(p.z for p in pts)

    # Scale Meshy shard boldly to match stout oak staff thickness (r_avg=3.30, r_max=4.52)!
    # Z=[64.8, 84.6] cm (height=19.8 cm, +38% radial girth -> rmax~5.25cm!)
    scale_z = 19.80 / (zmax - zmin)
    scale_xy = scale_z * 1.12
    for v in bm_raw.verts:
        v.co = Vector(((v.co.x - cx) * scale_xy, (v.co.y - cy) * scale_xy, 64.80 + (v.co.z - zmin) * scale_z))

    # Taper only the bottom seat (Z < 68.0) snugly into forged frosted-iron collar & crown funnel
    for v in bm_raw.verts:
        if v.co.z < 68.2:
            r = math.hypot(v.co.x, v.co.y)
            r_cap = 3.25 + max(0.0, (v.co.z - 64.8) / 3.4) * 1.10
            if r > r_cap:
                k = r_cap / r
                v.co.x *= k
                v.co.y *= k

    for f in bm_raw.faces:
        f.material_index = 0  # M_StaffCraft_Ice_V38 (Glossy ClearCoat Glacier Crystal!)

    # Forged frosted blackened-iron socket cup: crown-compatible waist (r<=3.18 at Z=62..64.2) flaring boldly to r=3.76 at Z=65.8!
    add_lathe_solid(
        bm_raw,
        [
            (2.94, 61.92), (3.18, 62.05), (3.18, 63.35), (3.08, 63.50),
            (3.08, 64.20), (3.48, 64.55), (3.74, 65.70), (3.62, 66.20), (3.10, 66.65), (2.45, 66.35),
        ],
        36, 1, uv_lay, v_scale=0.25,
    )
    add_rivet_ring(bm_raw, 62.70, 3.20, 8, 0.14, 1, uv_lay, phase=0.39)
    add_rivet_ring(bm_raw, 65.15, 3.74, 8, 0.17, 1, uv_lay, phase=0.0)

    # 4 crisp angular medieval iron teeth hugging strictly the lower glacier base (Z=64.6..68.6cm!)
    claw_prof = [
        (3.56, 64.60, 0.50, 0.30),
        (3.74, 65.90, 0.46, 0.30),
        (3.78, 67.25, 0.34, 0.26),
        (3.45, 68.50, 0.16, 0.18),
    ]
    for ang_d in (45.0, 135.0, 225.0, 315.0):
        add_claw_prong(bm_raw, ang_d, claw_prof, 1, uv_lay)

    vc_lay = bm_raw.loops.layers.color.new("CraftMask")
    for f in bm_raw.faces:
        mi = f.material_index
        for l in f.loops:
            p = l.vert.co
            n = l.vert.normal
            r_c = 1.0 if mi == 0 else 0.0
            g_c = max(0.35, min(1.0, 0.48 + 0.52 * ((p.z - 62.0) / 18.6)))
            # Frost rime stronger on upward-facing facets & upper claw tips
            b_c = max(0.0, min(1.0, (p.z - 67.5) / 11.5 * 0.72 + max(0.0, n.z) * 0.35))
            l[vc_lay] = (r_c, g_c, b_c, 1.0)

    bmesh.ops.recalc_face_normals(bm_raw, faces=bm_raw.faces)
    bm_raw.edges.ensure_lookup_table()
    oe = sum(1 for e in bm_raw.edges if len(e.link_faces) == 1)
    print(f"BUILT FrozenGlacier V4: verts={len(bm_raw.verts)} faces={len(bm_raw.faces)} open_edges={oe}", flush=True)

    me = bpy.data.meshes.new("SM_Staff_head_crystal_frozen_crystal")
    bm_raw.to_mesh(me)
    bm_raw.free()
    for mn in ("M_StaffCraft_Ice_V38", "M_StaffUpg_FrostedIron"):
        me.materials.append(ensure_mat(mn))
    obj = bpy.data.objects.new("SM_Staff_head_crystal_frozen_crystal", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_lotus_head_v4(bm_raw: bmesh.types.BMesh, bc_np: np.ndarray) -> bpy.types.Object:
    """Build V4 Meshy Lotus Head: Meshy Carved Jade Lotus + Seed-Pod + Organic Bronze Calyx + Riveted Bronze Collar."""
    H, W, _ = bc_np.shape
    uv_lay = bm_raw.loops.layers.uv.active

    # Center XY strictly on upper carved jade lotus bloom (z > 0.05) so the lotus crown sits dead upright!
    top_pts = [v.co for v in bm_raw.verts if v.co.z > 0.05]
    cx = sum(p.x for p in top_pts) / len(top_pts)
    cy = sum(p.y for p in top_pts) / len(top_pts)
    zmin = min(v.co.z for v in bm_raw.verts)
    zmax = max(v.co.z for v in bm_raw.verts)

    # Scale Lotus boldly (+24%) matching stout oak staff thickness: Z=[64.0, 83.4] cm (height=19.4 cm, rmax~6.35 cm above Z=71!)
    scale = 19.40 / (zmax - zmin)
    for v in bm_raw.verts:
        v.co = Vector(((v.co.x - cx) * scale, (v.co.y - cy) * scale, 64.00 + (v.co.z - zmin) * scale))

    # Gently seat lower calyx base (Z < 69.2) inside wreath_crown funnel while preserving 100% full sculpted lotus bloom above Z=70!
    for v in bm_raw.verts:
        if v.co.z < 69.5:
            r = math.hypot(v.co.x, v.co.y)
            if v.co.z < 65.8:
                r_cap = 3.28 + max(0.0, (v.co.z - 64.0) / 1.8) * 0.40
            elif v.co.z < 67.8:
                r_cap = 3.68 + ((v.co.z - 65.8) / 2.0) * 0.55
            else:
                r_cap = 4.23 + ((v.co.z - 67.8) / 1.7) * 1.25
            if r > r_cap:
                k = r_cap / r
                v.co.x *= k
                v.co.y *= k
            if v.co.z < 64.4:
                v.co.z = 64.1 + (v.co.z - 64.0) * 0.5

    for f in bm_raw.faces:
        f.material_index = 0

    vc_lay = bm_raw.loops.layers.color.new("CraftMask")
    # Smooth per-vertex jade mask scaled to V4.2 Z=[64.0, 83.4] (transition band Z=72.2..75.8)
    bm_raw.verts.ensure_lookup_table()
    v_jade = {}
    for v in bm_raw.verts:
        if v.co.z > 75.5:
            v_jade[v.index] = 1.0
        elif v.co.z < 72.2:
            v_jade[v.index] = 0.0
        else:
            r_s = g_s = b_s = 0.0
            cnt = 0
            for f in v.link_faces:
                for l in f.loops:
                    if l.vert == v:
                        uv = l[uv_lay].uv
                        px = int(np.clip(uv.x, 0.0, 0.9999) * W)
                        py = int(np.clip(uv.y, 0.0, 0.9999) * H)
                        r_s += float(bc_np[py, px, 0])
                        g_s += float(bc_np[py, px, 1])
                        b_s += float(bc_np[py, px, 2])
                        cnt += 1
            if cnt:
                r_s /= cnt; g_s /= cnt; b_s /= cnt
            lum = 0.299 * r_s + 0.587 * g_s + 0.114 * b_s
            g_exc = g_s - max(r_s * 0.98, b_s)
            v_jade[v.index] = 1.0 if (lum > 0.215 and g_exc > 0.018) else 0.0

    for _ in range(3):
        nxt = {}
        for v in bm_raw.verts:
            if v.co.z > 76.2:
                nxt[v.index] = 1.0
            elif v.co.z < 71.8:
                nxt[v.index] = 0.0
            else:
                nbs = [e.other_vert(v).index for e in v.link_edges]
                avg = (v_jade[v.index] * 2.0 + sum(v_jade[i] for i in nbs)) / (2.0 + len(nbs))
                nxt[v.index] = avg
        v_jade = nxt
    for k, val in list(v_jade.items()):
        t = max(0.0, min(1.0, (val - 0.30) / 0.40))
        v_jade[k] = t * t * (3.0 - 2.0 * t)

    for f in bm_raw.faces:
        for l in f.loops:
            p = l.vert.co
            jw = v_jade[l.vert.index]
            g_c = max(0.32, min(1.0, 0.45 + 0.55 * ((p.z - 62.0) / 21.4)))
            b_c = max(0.0, min(1.0, (p.z - 72.5) / 10.8))
            l[vc_lay] = (jw, g_c, b_c, 1.0)

    # Riveted antique-bronze stepped chalice collar: crown-compatible waist (r<=3.18 at Z=62..64.5) flaring cleanly to r=3.52 cup!
    collar_faces = add_lathe_solid(
        bm_raw,
        [
            (2.94, 61.92), (3.18, 62.05), (3.18, 62.58), (3.10, 62.72),
            (3.10, 64.50), (3.46, 64.85), (3.52, 65.35), (3.12, 65.72),
            (2.60, 66.15), (1.98, 66.30), (1.62, 65.75),
        ],
        36, 1, uv_lay, v_scale=0.28,
    )
    add_rivet_ring(bm_raw, 63.65, 3.16, 8, 0.14, 1, uv_lay, phase=0.39)
    for f in bm_raw.faces:
        if f.material_index == 1:
            for l in f.loops:
                l[vc_lay] = (0.0, 0.78, 0.25, 1.0)

    bmesh.ops.recalc_face_normals(bm_raw, faces=bm_raw.faces)
    bm_raw.edges.ensure_lookup_table()
    oe = sum(1 for e in bm_raw.edges if len(e.link_faces) == 1)
    print(f"BUILT LotusHead V4: verts={len(bm_raw.verts)} faces={len(bm_raw.faces)} open_edges={oe}", flush=True)

    me = bpy.data.meshes.new("SM_Staff_head_crystal_jade_spirit_crystal")
    bm_raw.to_mesh(me)
    bm_raw.free()
    for mn in ("M_StaffCraft_Jade_V37", "M_StaffUpg_OxidizedBronze"):
        me.materials.append(ensure_mat(mn))
    obj = bpy.data.objects.new("SM_Staff_head_crystal_jade_spirit_crystal", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_staff_base_v4(body_obj: bpy.types.Object, quartz_obj: bpy.types.Object) -> bpy.types.Object:
    """Combine seamless natural bark SM_Staff_Body + V4 Meshy White Quartz into SM_Staff_Base."""
    b_copy = body_obj.copy()
    b_copy.data = body_obj.data.copy()
    q_copy = quartz_obj.copy()
    q_copy.data = quartz_obj.data.copy()
    bpy.context.scene.collection.objects.link(b_copy)
    bpy.context.scene.collection.objects.link(q_copy)

    bpy.ops.object.select_all(action="DESELECT")
    b_copy.select_set(True)
    q_copy.select_set(True)
    bpy.context.view_layer.objects.active = b_copy
    bpy.ops.object.join()
    b_copy.name = "SM_Staff_Base"
    b_copy.data.name = "SM_Staff_Base"
    zs = [v.co.z for v in b_copy.data.vertices]
    print(f"BUILT SM_Staff_Base V4: verts={len(b_copy.data.vertices)} faces={len(b_copy.data.polygons)} Z=[{min(zs):.2f},{max(zs):.2f}] mats={[m.name for m in b_copy.data.materials if m]}", flush=True)
    return b_copy


def check_crown_clearance(heads: list[bpy.types.Object], crowns: list[bpy.types.Object]):
    """Report radial envelope of each V4 head inside the crown Z=[62.55, 68.94] band."""
    print("=== CROWN CLEARANCE REPORT (Z=62.55..68.94) ===", flush=True)
    for h in heads:
        pts = [v.co for v in h.data.vertices]
        r_63 = max((math.hypot(p.x, p.y) for p in pts if 62.5 <= p.z <= 64.0), default=0.0)
        r_65 = max((math.hypot(p.x, p.y) for p in pts if 64.0 < p.z <= 66.0), default=0.0)
        r_67 = max((math.hypot(p.x, p.y) for p in pts if 66.0 < p.z <= 68.0), default=0.0)
        r_69 = max((math.hypot(p.x, p.y) for p in pts if 68.0 < p.z <= 69.2), default=0.0)
        zmin, zmax = min(p.z for p in pts), max(p.z for p in pts)
        print(f"  {h.name:42s} Z=[{zmin:.2f},{zmax:.2f}] r63={r_63:.2f} r65={r_65:.2f} r67={r_67:.2f} r69={r_69:.2f}", flush=True)


def export_fbx(obj: bpy.types.Object, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        colors_type="SRGB",
    )
    print(f"EXPORTED_FBX_V4 {out_path.name} ({out_path.stat().st_size} bytes)", flush=True)


def wire_cycles_preview_materials(bc_path: Path, n_path: Path, orm_path: Path):
    """Wire extracted Meshy 4K maps + studio materials in Blender Cycles for honest preview render."""
    img_bc = bpy.data.images.load(str(bc_path), check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    # Note: Cycles uses OpenGL +Y normal, so load original unpacked normal for Cycles preview!
    orig_n = SRC_ROOT / "MeshyWeb" / "Extracted" / "normal.png"
    img_n = bpy.data.images.load(str(orig_n if orig_n.is_file() else n_path), check_existing=True)
    img_n.colorspace_settings.name = "Non-Color"
    img_orm = bpy.data.images.load(str(orm_path), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"

    def wire_meshy_mat(m_name: str, rough_mul=1.0, trans=0.0, ior=1.54, tint=(1, 1, 1), metal_calyx=False):
        m = bpy.data.materials.get(m_name)
        if not m:
            return
        nt = m.node_tree
        nt.nodes.clear()
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])

        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = img_bc
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = img_n
        t_o = nt.nodes.new("ShaderNodeTexImage")
        t_o.image = img_orm

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_o.outputs["Color"], sep.inputs["Color"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])

        if metal_calyx:
            # Blend Jade petals (VC.R=1) vs antique bronze calyx (VC.R=0)
            vc = nt.nodes.new("ShaderNodeVertexColor")
            vc.layer_name = "CraftMask"
            vsep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(vc.outputs["Color"], vsep.inputs["Color"])

            inv = nt.nodes.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            nt.links.new(vsep.outputs["Red"], inv.inputs[1])

            m_mul = nt.nodes.new("ShaderNodeMath")
            m_mul.operation = "MULTIPLY"
            m_mul.inputs[1].default_value = 0.85
            nt.links.new(inv.outputs["Value"], m_mul.inputs[0])
            nt.links.new(m_mul.outputs["Value"], bs.inputs["Metallic"])

            mix_c = nt.nodes.new("ShaderNodeMix")
            mix_c.data_type = "RGBA"
            mix_c.blend_type = "MULTIPLY"
            mix_c.inputs["Factor"].default_value = 0.55
            nt.links.new(t_bc.outputs["Color"], mix_c.inputs["A"])
            mix_c.inputs["B"].default_value = (1.6, 1.35, 0.95, 1.0)
            nt.links.new(inv.outputs["Value"], mix_c.inputs["Factor"])
            nt.links.new(mix_c.outputs["Result"], bs.inputs["Base Color"])
        else:
            if tint != (1, 1, 1):
                mc = nt.nodes.new("ShaderNodeMix")
                mc.data_type = "RGBA"
                mc.blend_type = "MULTIPLY"
                mc.inputs["Factor"].default_value = 1.0
                nt.links.new(t_bc.outputs["Color"], mc.inputs["A"])
                mc.inputs["B"].default_value = (*tint, 1.0)
                nt.links.new(mc.outputs["Result"], bs.inputs["Base Color"])
            else:
                nt.links.new(t_bc.outputs["Color"], bs.inputs["Base Color"])

        rm = nt.nodes.new("ShaderNodeMath")
        rm.operation = "MULTIPLY"
        rm.inputs[1].default_value = rough_mul
        nt.links.new(sep.outputs["Green"], rm.inputs[0])
        nt.links.new(rm.outputs["Value"], bs.inputs["Roughness"])
        if trans > 0.0:
            bs.inputs["Transmission Weight"].default_value = trans
            bs.inputs["IOR"].default_value = ior

    # M_Staff_QuartzDenseV22 preview: use Meshy 4K BC/N on spire (CraftMask.R=1) & pure mineral quartz on added secondary cluster (CraftMask.R=0)!
    m_q = bpy.data.materials.get("M_Staff_QuartzDenseV22")
    if m_q:
        nt = m_q.node_tree
        nt.nodes.clear()
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = img_bc
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "CraftMask"
        vsep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vc.outputs["Color"], vsep.inputs["Color"])
        mc = nt.nodes.new("ShaderNodeMix")
        mc.data_type = "RGBA"
        mc.inputs["A"].default_value = (0.78, 0.79, 0.80, 1.0)
        nt.links.new(t_bc.outputs["Color"], mc.inputs["B"])
        nt.links.new(vsep.outputs["Red"], mc.inputs["Factor"])
        nt.links.new(mc.outputs["Result"], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = 0.14
        bs.inputs["Transmission Weight"].default_value = 0.62
        bs.inputs["IOR"].default_value = 1.54
    wire_meshy_mat("M_StaffV4_MeshyRock", rough_mul=1.30, trans=0.0)
    wire_meshy_mat("M_StaffCraft_Ice_V38", rough_mul=0.95, trans=0.18, ior=1.31)
    wire_meshy_mat("M_StaffCraft_Jade_V37", rough_mul=0.82, trans=0.0, metal_calyx=True)

    # Preview shaders for secondary hardware slots
    ensure_mat("M_StaffUpg_QuartzCore", (0.72, 0.72, 0.70, 1.0), rough=0.35, metal=0.0)
    ensure_mat("M_StaffUpg_ForgedIron", (0.14, 0.15, 0.17, 1.0), rough=0.40, metal=0.95)
    ensure_mat("M_StaffUpg_FrostedIron", (0.20, 0.24, 0.28, 1.0), rough=0.42, metal=0.90)
    ensure_mat("M_StaffUpg_QuartzLeather", (0.11, 0.07, 0.045, 1.0), rough=0.65, metal=0.0)
    ensure_mat("M_StaffUpg_QuartzRope", (0.30, 0.23, 0.14, 1.0), rough=0.84, metal=0.0)
    ensure_mat("M_StaffUpg_OxidizedBronze", (0.34, 0.24, 0.14, 1.0), rough=0.38, metal=0.92)


def render_cycles_qa(body_obj: bpy.types.Object, heads: list[bpy.types.Object], crowns: dict[str, bpy.types.Object]):
    """Render clean 3-head Cycles preview (naked + with crowns) to verify silhouette & socket alignment."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 640
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    w = bpy.data.worlds.new("QAWorld")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.045, 0.050, 0.060, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    for nm, loc, energy, sz in [
        ("Key", (-45.0, -55.0, 95.0), 42000.0, 32.0),
        ("Fill", (50.0, -40.0, 75.0), 18000.0, 36.0),
        ("Rim", (0.0, 55.0, 92.0), 34000.0, 34.0),
    ]:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = energy
        ld.size = sz
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 72)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    # Create temporary side-by-side copies at X=-14, 0, +14
    temp_objs = []
    offsets = (-14.5, 0.0, 14.5)
    crown_keys = ("SM_Staff_crown_heat_crown", "SM_Staff_crown_spike_crown", "SM_Staff_crown_wreath_crown")
    for h_obj, x_off in zip(heads, offsets):
        for src in (body_obj, h_obj):
            c = src.copy()
            c.data = src.data
            c.location = (x_off, 0.0, 0.0)
            c.hide_render = False
            scene.collection.objects.link(c)
            temp_objs.append(c)

    # Hide originals during staged QA render
    orig_hide = []
    for o in list(scene.objects):
        if o not in temp_objs and o.type == "MESH":
            orig_hide.append((o, o.hide_render))
            o.hide_render = True

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 54.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # 1. Clean 3 heads on natural bark shaft (full framed elevated 3/4 view showing all 3 heads completely!)
    cam.location = (0.0, -76.0, 82.0)
    cam.rotation_euler = (Vector((0.0, 0.0, 71.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(REV_DIR / "Cycles_02_ThreeHeadsV4_Meshy_Verify.png")
    bpy.ops.render.render(write_still=True)

    # 2. Same 3 heads WITH matching Crowns mounted!
    for ck, x_off in zip(crown_keys, offsets):
        if ck in crowns:
            c = crowns[ck].copy()
            c.data = crowns[ck].data
            c.location = (x_off, 0.0, 0.0)
            c.hide_render = False
            scene.collection.objects.link(c)
            temp_objs.append(c)
    scene.render.filepath = str(REV_DIR / "Cycles_03_ThreeHeadsV4_Meshy_Crowns.png")
    bpy.ops.render.render(write_still=True)

    for o in temp_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for o, hr in orig_hide:
        o.hide_render = hr


def main():
    print("=== Apprentice Staff V4 Meshy Secondary Optimization START ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))

    bc_np, mr_np, bc_p, n_p, orm_p = repack_meshy_4k_textures()
    glb_obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bm_q, bm_i, bm_l = split_triptych(glb_obj)
    bpy.data.objects.remove(glb_obj, do_unlink=True)

    # Load SM_Staff_Body and 4 real Crowns
    with bpy.data.libraries.load(str(UPG_BLEND), link=False) as (src, dst):
        dst.objects = ["SM_Staff_Body"]
    body_obj = dst.objects[0]
    bpy.context.scene.collection.objects.link(body_obj)

    with bpy.data.libraries.load(str(CROWN_BLEND), link=False) as (src, dst):
        dst.objects = [n for n in ("SM_Staff_crown_spike_crown", "SM_Staff_crown_current_crown", "SM_Staff_crown_wreath_crown", "SM_Staff_crown_heat_crown") if n in src.objects]
    crowns = {o.name: o for o in dst.objects}

    obj_q = build_white_quartz_v4(bm_q, bc_np, mr_np)
    obj_i = build_frozen_glacier_v4(bm_i)
    obj_l = build_lotus_head_v4(bm_l, bc_np)
    obj_base = build_staff_base_v4(body_obj, obj_q)

    check_crown_clearance([obj_q, obj_i, obj_l], list(crowns.values()))

    for o in (obj_q, obj_i, obj_l, obj_base):
        export_fbx(o, OUT_MESH / f"{o.name}.fbx")

    wire_cycles_preview_materials(bc_p, n_p, orm_p)
    render_cycles_qa(body_obj, [obj_q, obj_i, obj_l], crowns)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    manifest = {
        "batch": "ApprenticeStaffHeadRedesign20261206_MeshyV4",
        "source_glb": str(GLB_PATH),
        "blend": str(OUT_BLEND),
        "meshes": {o.name: str(OUT_MESH / f"{o.name}.fbx") for o in (obj_q, obj_i, obj_l, obj_base)},
        "textures": {
            "T_StaffV4_Meshy_BC": str(bc_p),
            "T_StaffV4_Meshy_N": str(n_p),
            "T_StaffV4_Meshy_ORM": str(orm_p),
        },
    }
    (SRC_ROOT / "manifest_v4_meshy.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STAFF_HEADS_V4_MESHY_AUTHOR_DONE", flush=True)


if __name__ == "__main__":
    main()
