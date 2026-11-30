"""Author the Witch's Hut hilltop compound for the 'Rescue the Mage' quest (HillsVillageMagicShop).

Builds 5 atmospheric, deeply-grounded 3-LOD meshes + 1K procedural PBR textures + exact collision specs
and renders a 4-view Blender Cycles QA contact sheet before UE5 import.

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/WitchHut/author_witch_hut_assets.py"
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHut")
TEX_DIR = PROD_DIR / "Textures"
FBX_DIR = PROD_DIR / "FBX"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutR1")


def _fbm(size: int, seed: int, octaves: int = 5, persistence: float = 0.52) -> np.ndarray:
    from PIL import Image
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    tot = 0.0
    for oc in range(octaves):
        freq = 2 ** (oc + 2)
        grid = rng.random((freq, freq), dtype=np.float32)
        im = Image.fromarray((grid * 255.0).astype(np.uint8), "L").resize((size, size), Image.Resampling.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        tot += amp
        amp *= persistence
    return acc / max(tot, 1e-6)


def _height_to_normal_dx(h: np.ndarray, strength: float = 3.2) -> np.ndarray:
    """Convert [0,1] heightmap to DirectX (green-down) tangent-space RGB normal map [0..255]."""
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    nx = -gx
    ny = gy  # DirectX green-down
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def _save_pbr(prefix: str, bc: np.ndarray, height: np.ndarray, rough: np.ndarray, metal: np.ndarray, ao: np.ndarray, n_str: float = 3.0) -> None:
    from PIL import Image
    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"{prefix}_BC.png", "PNG")
    Image.fromarray(_height_to_normal_dx(height, n_str), "RGB").save(TEX_DIR / f"{prefix}_N.png", "PNG")
    orm = np.stack([np.clip(ao, 0.0, 1.0), np.clip(rough, 0.05, 0.98), np.clip(metal, 0.0, 1.0)], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"{prefix}_ORM.png", "PNG")


def generate_textures() -> None:
    from PIL import Image, ImageDraw, ImageFilter
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    N = 1024
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / float(N)

    # 1. Gnarled mossy dark timber planks (T_WitchHut_Timber)
    f1 = _fbm(N, 7101, 5)
    f2 = _fbm(N, 7102, 4)
    grain = np.sin((x * 58.0 + f1 * 6.5) * math.tau) * 0.5 + 0.5
    plank_seam = np.abs(np.sin(x * 8.0 * math.pi)) ** 0.14
    moss = np.clip((f2 - 0.56) * 3.8, 0.0, 1.0) * np.clip(1.2 - y * 0.9, 0.2, 1.0)
    h_tim = np.clip(0.35 + 0.35 * grain + 0.25 * f1, 0.0, 1.0) * plank_seam
    wood_c = np.stack([
        0.13 + 0.11 * h_tim,
        0.10 + 0.08 * h_tim,
        0.075 + 0.055 * h_tim,
    ], axis=-1)
    moss_c = np.array([0.08, 0.14, 0.06], dtype=np.float32)
    bc_tim = wood_c * (1.0 - moss[:, :, None] * 0.65) + moss_c[None, None, :] * (moss[:, :, None] * 0.65)
    _save_pbr("T_WitchHut_Timber", bc_tim, h_tim, 0.72 + 0.18 * (1.0 - h_tim), np.zeros((N, N), np.float32), 0.55 + 0.45 * plank_seam, 3.6)

    # 2. Lichen & moss-draped dark hill-slate masonry (T_WitchHut_Stone)
    fs1 = _fbm(N, 7201, 5)
    fs2 = _fbm(N, 7202, 4)
    rows = 10.0
    row_i = np.floor(y * rows)
    u_shift = (x * 5.0 + (row_i % 2) * 0.5 + fs2 * 0.12) % 1.0
    v_loc = (y * rows + fs2 * 0.08) % 1.0
    edge_u = np.minimum(u_shift, 1.0 - u_shift)
    edge_v = np.minimum(v_loc, 1.0 - v_loc)
    mortar = np.clip(np.minimum(edge_u * 12.0, edge_v * 10.0), 0.0, 1.0)
    h_st = np.clip((0.35 + 0.55 * fs1) * (0.25 + 0.75 * mortar), 0.0, 1.0)
    moss_s = np.clip((fs2 - 0.52) * 3.2, 0.0, 1.0)
    st_c = np.stack([
        0.14 + 0.14 * h_st,
        0.145 + 0.13 * h_st,
        0.14 + 0.12 * h_st,
    ], axis=-1)
    bc_st = st_c * (1.0 - moss_s[:, :, None] * 0.55) + np.array([0.09, 0.145, 0.075], np.float32) * (moss_s[:, :, None] * 0.55)
    _save_pbr("T_WitchHut_Stone", bc_st, h_st, 0.76 + 0.16 * (1.0 - mortar), np.zeros((N, N), np.float32), 0.45 + 0.55 * mortar, 4.4)

    # 3. Tangled aged moss-dark reed thatch (T_WitchHut_Thatch)
    ft1 = _fbm(N, 7301, 5)
    ft2 = _fbm(N, 7302, 4)
    strands = np.sin((x * 140.0 + ft1 * 9.0) * math.tau) * 0.5 + 0.5
    tiers = np.clip(((y * 7.0 + ft2 * 0.25) % 1.0) ** 0.45, 0.15, 1.0)
    h_th = np.clip(0.30 + 0.45 * strands + 0.25 * ft1, 0.0, 1.0) * tiers
    moss_t = np.clip((ft2 - 0.46) * 2.8, 0.0, 1.0)
    th_c = np.stack([
        0.16 + 0.15 * h_th,
        0.13 + 0.12 * h_th,
        0.075 + 0.065 * h_th,
    ], axis=-1)
    bc_th = th_c * (1.0 - moss_t[:, :, None] * 0.55) + np.array([0.07, 0.135, 0.055], np.float32) * (moss_t[:, :, None] * 0.55)
    _save_pbr("T_WitchHut_Thatch", bc_th, h_th, 0.85 + 0.10 * (1.0 - strands), np.zeros((N, N), np.float32), 0.45 + 0.55 * tiers, 4.2)

    # 4. Pitted forged wrought iron (T_WitchHut_Iron)
    fi1 = _fbm(N, 7401, 5)
    fi2 = _fbm(N, 7402, 4)
    rust = np.clip((fi2 - 0.60) * 3.5, 0.0, 1.0)
    iron_c = np.stack([0.09 + 0.07 * fi1, 0.095 + 0.07 * fi1, 0.105 + 0.075 * fi1], axis=-1)
    rust_c = np.array([0.22, 0.10, 0.045], np.float32)
    bc_ir = iron_c * (1.0 - rust[:, :, None] * 0.65) + rust_c * (rust[:, :, None] * 0.65)
    _save_pbr("T_WitchHut_Iron", bc_ir, fi1, 0.36 + 0.42 * rust + 0.14 * (1.0 - fi1), 0.86 * (1.0 - rust * 0.65), 0.72 + 0.28 * fi1, 2.6)

    # 5. Carved obsidian-slate ritual dais with faint arcane runes (T_WitchHut_RuneStone)
    fr1 = _fbm(N, 7501, 5)
    im_r = Image.new("L", (N, N), 0)
    dr = ImageDraw.Draw(im_r)
    cx, cy = N // 2, N // 2
    for rad in (int(N * 0.43), int(N * 0.36), int(N * 0.24)):
        dr.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=220, width=7)
    for k in range(12):
        a = k * math.tau / 12.0
        x0, y0 = cx + int(math.cos(a) * N * 0.24), cy + int(math.sin(a) * N * 0.24)
        x1, y1 = cx + int(math.cos(a) * N * 0.43), cy + int(math.sin(a) * N * 0.43)
        dr.line([x0, y0, x1, y1], fill=190, width=5)
        # Small witch sigil chevron between rings
        am = a + math.tau / 24.0
        xm, ym = cx + int(math.cos(am) * N * 0.395), cy + int(math.sin(am) * N * 0.395)
        dr.regular_polygon((xm, ym, 14), 3, rotation=math.degrees(am), outline=235)
    im_r = im_r.filter(ImageFilter.GaussianBlur(1.2))
    rune = np.asarray(im_r, dtype=np.float32) / 255.0
    h_rn = np.clip(0.50 + 0.35 * fr1 - 0.35 * rune, 0.0, 1.0)
    base_rn = np.stack([0.10 + 0.09 * fr1, 0.105 + 0.09 * fr1, 0.12 + 0.10 * fr1], axis=-1)
    glow_rn = np.array([0.28, 0.75, 0.48], np.float32)
    bc_rn = base_rn * (1.0 - rune[:, :, None] * 0.75) + glow_rn * (rune[:, :, None] * 0.75)
    _save_pbr("T_WitchHut_RuneStone", bc_rn, h_rn, 0.72 * (1.0 - rune * 0.55), np.zeros((N, N), np.float32), 0.65 + 0.35 * fr1, 3.8)
    print(f"WITCH_HUT_TEXTURES_READY -> {TEX_DIR}", flush=True)


def make_bl_mat(name: str, tex_prefix: str | None = None, emissive_rgb=None, emissive_strength=0.0, alpha=1.0, base_rgb=(0.3, 0.3, 0.3)) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    sh = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    l.new(sh.outputs[0], out.inputs["Surface"])

    if tex_prefix:
        def load_img(suffix: str, noncolor: bool = False):
            node = n.new("ShaderNodeTexImage")
            node.image = bpy.data.images.load(str(TEX_DIR / f"{tex_prefix}_{suffix}.png"), check_existing=True)
            if noncolor:
                node.image.colorspace_settings.name = "Non-Color"
            return node

        l.new(load_img("BC").outputs["Color"], sh.inputs["Base Color"])
        n_tex = load_img("N", True)
        sep = n.new("ShaderNodeSeparateColor")
        comb = n.new("ShaderNodeCombineColor")
        inv = n.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        l.new(n_tex.outputs["Color"], sep.inputs[0])
        l.new(sep.outputs[0], comb.inputs[0])
        l.new(sep.outputs[1], inv.inputs[1])
        l.new(inv.outputs[0], comb.inputs[1])
        l.new(sep.outputs[2], comb.inputs[2])
        nm = n.new("ShaderNodeNormalMap")
        l.new(comb.outputs[0], nm.inputs["Color"])
        l.new(nm.outputs["Normal"], sh.inputs["Normal"])

        orm = load_img("ORM", True)
        sep_o = n.new("ShaderNodeSeparateColor")
        l.new(orm.outputs["Color"], sep_o.inputs[0])
        l.new(sep_o.outputs[1], sh.inputs["Roughness"])
        l.new(sep_o.outputs[2], sh.inputs["Metallic"])
    else:
        sh.inputs["Base Color"].default_value = (*base_rgb, 1.0)
        sh.inputs["Roughness"].default_value = 0.25

    if emissive_rgb is not None and emissive_strength > 0.0:
        sh.inputs["Emission Color"].default_value = (*emissive_rgb, 1.0)
        sh.inputs["Emission Strength"].default_value = emissive_strength
    if alpha < 0.99:
        sh.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"
    return mat


def add_box(bm: bmesh.types.BMesh, center, size, rot_deg=(0.0, 0.0, 0.0), mat_idx: int = 0, uv_scale: float = 0.004, taper_top: float = 1.0):
    """Add an oriented box (in cm) with clean box-projected UVs and optional top taper."""
    sx, sy, sz = size
    verts = []
    for dz in (-0.5, 0.5):
        sc = taper_top if dz > 0 else 1.0
        for dy in (-0.5, 0.5):
            for dx in (-0.5, 0.5):
                verts.append(Vector((dx * sx * sc, dy * sy * sc, dz * sz)))
    rot = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix()
    ctr = Vector(center)
    bvs = [bm.verts.new(ctr + rot @ v) for v in verts]
    faces_idx = [
        (0, 2, 3, 1), (4, 5, 7, 6),
        (0, 1, 5, 4), (2, 6, 7, 3),
        (0, 4, 6, 2), (1, 3, 7, 5),
    ]
    uv_lay = bm.loops.layers.uv.verify()
    for fi in faces_idx:
        f = bm.faces.new([bvs[i] for i in fi])
        f.material_index = mat_idx
        f.smooth = False
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            p = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_lay].uv = (p.x * uv_scale, p.y * uv_scale)
            elif ax >= ay:
                lp[uv_lay].uv = (p.y * uv_scale, p.z * uv_scale)
            else:
                lp[uv_lay].uv = (p.x * uv_scale, p.z * uv_scale)


def add_cylinder(bm: bmesh.types.BMesh, p0, p1, r0: float, r1: float, segs: int = 12, mat_idx: int = 0, uv_scale: float = 0.005, cap: bool = True, crook: float = 0.0):
    """Add a possibly crooked/gnarled cylinder or branch pole from p0 to p1."""
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-4:
        return
    z_dir = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(z_dir.z) < 0.92 else Vector((1, 0, 0))
    x_dir = z_dir.cross(ref).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    rings = 5 if crook > 0.0 else 2
    ring_verts = []
    for ri in range(rings):
        t = ri / float(rings - 1)
        r = r0 * (1.0 - t) + r1 * t
        bend = math.sin(t * math.pi) * crook
        c = v0.lerp(v1, t) + x_dir * bend + y_dir * (bend * 0.45)
        rv = []
        for s in range(segs):
            a = s * math.tau / segs
            rv.append(bm.verts.new(c + (x_dir * math.cos(a) + y_dir * math.sin(a)) * r))
        ring_verts.append(rv)

    uv_lay = bm.loops.layers.uv.verify()
    for ri in range(rings - 1):
        t0, t1 = ri / float(rings - 1), (ri + 1) / float(rings - 1)
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new([ring_verts[ri][s], ring_verts[ri][sn], ring_verts[ri + 1][sn], ring_verts[ri + 1][s]])
            f.material_index = mat_idx
            f.smooth = True
            u0, u1 = s / float(segs) * (r0 * math.tau * uv_scale), (s + 1) / float(segs) * (r0 * math.tau * uv_scale)
            v_0, v_1 = t0 * length * uv_scale, t1 * length * uv_scale
            for lp, uv_c in zip(f.loops, [(u0, v_0), (u1, v_0), (u1, v_1), (u0, v_1)]):
                lp[uv_lay].uv = uv_c
    if cap:
        for ring, rev in ((ring_verts[0], True), (ring_verts[-1], False)):
            verts_c = list(reversed(ring)) if rev else ring
            f = bm.faces.new(verts_c)
            f.material_index = mat_idx
            f.smooth = False
            for lp in f.loops:
                lp[uv_lay].uv = (lp.vert.co.x * uv_scale, lp.vert.co.y * uv_scale)


def add_lathe(bm: bmesh.types.BMesh, center, profile_rz: list[tuple[float, float]], segs: int = 20, mat_idx: int = 0, uv_scale: float = 0.005, cap_bottom: bool = True, cap_top: bool = False):
    """Revolve a (radius, z) profile around local Z at center."""
    ctr = Vector(center)
    rings = []
    for r, z in profile_rz:
        rv = []
        for s in range(segs):
            a = s * math.tau / segs
            rv.append(bm.verts.new(ctr + Vector((math.cos(a) * r, math.sin(a) * r, z))))
        rings.append((r, z, rv))
    uv_lay = bm.loops.layers.uv.verify()
    for ri in range(len(rings) - 1):
        r0, z0, rv0 = rings[ri]
        r1, z1, rv1 = rings[ri + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new([rv0[s], rv0[sn], rv1[sn], rv1[s]])
            f.material_index = mat_idx
            f.smooth = True
            u0, u1 = s / float(segs) * 2.0, (s + 1) / float(segs) * 2.0
            for lp, uv_c in zip(f.loops, [(u0, z0 * uv_scale), (u1, z0 * uv_scale), (u1, z1 * uv_scale), (u0, z1 * uv_scale)]):
                lp[uv_lay].uv = uv_c
    if cap_bottom and rings[0][0] > 0.1:
        f = bm.faces.new(list(reversed(rings[0][2])))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_lay].uv = (lp.vert.co.x * uv_scale, lp.vert.co.y * uv_scale)
    if cap_top and rings[-1][0] > 0.1:
        f = bm.faces.new(rings[-1][2])
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_lay].uv = (lp.vert.co.x * uv_scale, lp.vert.co.y * uv_scale)


def finalize_mesh(name: str, bm: bmesh.types.BMesh, mats: list[bpy.types.Material]) -> bpy.types.Object:
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def export_fbx(obj: bpy.types.Object, fname: str) -> None:
    FBX_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    saved_loc = obj.location.copy()
    saved_rot = obj.rotation_euler.copy()
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_DIR / fname),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        mesh_smooth_type="FACE",
        use_tspace=True,
        path_mode="STRIP",
    )
    obj.location = saved_loc
    obj.rotation_euler = saved_rot


def build_cottage(mats: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, list[dict]]:
    """Build crooked mossy timber-and-stone Witch's Cottage with deep hillside stone retaining plinth."""
    mat_list = [mats["Stone"], mats["Timber"], mats["Thatch"], mats["Iron"], mats["PoisonGlow"], mats["WindowGlow"]]
    # Indices: 0 Stone, 1 Timber, 2 Thatch, 3 Iron, 4 PoisonGlow, 5 WindowGlow
    bm = bmesh.new()

    # 1. Deep embedded mossy stone retaining plinth (-260..+24 cm) -> 0 floating on 2m hillside slope!
    add_box(bm, (0, 0, -118), (580, 500, 284), (0, 0, 0), 0, 0.0032, taper_top=0.94)
    # Front east (+Y) stone porch landing & stepped stone stairs
    add_box(bm, (0, 295, -124), (270, 140, 272), (0, 0, 1.5), 0, 0.0035, taper_top=0.95)
    add_box(bm, (0, 388, -138), (220, 72, 260), (0, 0, -1.0), 0, 0.0035)
    add_box(bm, (0, 444, -152), (190, 62, 248), (0, 0, 1.0), 0, 0.0035)

    # 2. Main cabin lower stone wainscot + slightly crooked upper dark-timber walls (flaring outward slightly!)
    add_box(bm, (0, 0, 74), (520, 430, 104), (0, 0, 0), 0, 0.0035, taper_top=1.02)
    add_box(bm, (0, 0, 206), (512, 424, 168), (0.8, -1.2, 0.6), 1, 0.0036, taper_top=1.07)

    # Heavy gnarled corner timber posts & horizontal beams
    for sx in (-256, 256):
        for sy in (-210, 210):
            add_cylinder(bm, (sx, sy, 18), (sx * 1.06, sy * 1.05, 294), 16, 14, 8, 1, 0.004, crook=6.5)
    # Cross timber framing braces on all 4 facades
    add_box(bm, (0, 218, 126), (534, 22, 24), (0, 1.2, 0), 1, 0.004)
    add_box(bm, (0, -218, 126), (534, 22, 24), (0, -1.0, 0), 1, 0.004)
    add_box(bm, (-262, 0, 126), (22, 444, 24), (1.0, 0, 0), 1, 0.004)
    add_box(bm, (262, 0, 126), (22, 444, 24), (-1.0, 0, 0), 1, 0.004)

    # 3. Crooked front door (+Y) with forged iron hinges & porch canopy
    add_box(bm, (0, 219, 134), (118, 22, 212), (0, 2.2, 0), 1, 0.0045)
    add_box(bm, (-64, 221, 134), (18, 28, 226), (0, 1.5, 0), 1, 0.0045)
    add_box(bm, (64, 221, 134), (18, 28, 226), (0, -1.5, 0), 1, 0.0045)
    add_box(bm, (0, 222, 242), (156, 32, 22), (0, -2.0, 0), 1, 0.0045)
    for hz in (88, 178):
        add_box(bm, (-30, 231, hz), (52, 6, 10), (0, 2.0, 0), 3, 0.006)
    add_cylinder(bm, (36, 233, 128), (36, 242, 128), 6, 6, 8, 3)

    # Porch overhang supported by 2 gnarled branch posts + hanging iron lantern
    add_cylinder(bm, (-115, 344, 14), (-118, 342, 260), 13, 11, 8, 1, 0.005, crook=8.0)
    add_cylinder(bm, (115, 344, 14), (118, 340, 260), 13, 11, 8, 1, 0.005, crook=-7.5)
    add_box(bm, (0, 296, 272), (296, 168, 24), (-14.0, 0, 0), 2, 0.0038)
    add_box(bm, (0, 340, 252), (264, 18, 18), (0, 1.0, 0), 1, 0.004)
    # Hanging porch witch lantern (sickly green-amber glow)
    add_cylinder(bm, (94, 340, 246), (94, 340, 214), 2.5, 2.5, 6, 3)
    add_lathe(bm, (94, 340, 182), [(10, 0), (14, 12), (13, 28), (5, 34)], 8, 3, cap_bottom=True, cap_top=True)
    add_lathe(bm, (94, 340, 187), [(8.5, 0), (10.5, 10), (9.5, 20)], 8, 5, cap_bottom=True, cap_top=True)

    # 4. Eerie glowing crooked mullioned windows (front flanking + west/east/south walls)
    win_specs = [
        ((-158, 218, 182), (0, 0, 0), 3.0),
        ((158, 218, 182), (0, 0, 0), -2.5),
        ((-266, 35, 184), (0, 0, 90), 2.0),
        ((266, -20, 184), (0, 0, 90), -2.5),
    ]
    for wpos, wrot, tilt in win_specs:
        # Window frame + sickly amber-green pane + crooked timber shutter
        add_box(bm, wpos, (78, 18, 92), (wrot[0], wrot[1] + tilt, wrot[2]), 1, 0.005)
        add_box(bm, wpos, (56, 22, 70), (wrot[0], wrot[1] + tilt, wrot[2]), 5, 0.005)
        # Cross mullions
        add_box(bm, wpos, (60, 26, 8), (wrot[0], wrot[1] + tilt, wrot[2]), 1, 0.005)
        add_box(bm, wpos, (8, 26, 74), (wrot[0], wrot[1] + tilt, wrot[2]), 1, 0.005)

    # 5. Steep crooked Witch-Hat Thatch Roof (multi-tier curved sagging eaves + peaked crooked crest to Z=685cm!)
    # Lower flaring thatch roof shell (gable along X with crooked swooping ridge)
    roof_slices = [
        # (z, half_x, half_y, shift_x, shift_y)
        (274.0, 358.0, 304.0,   0.0,   4.0),
        (345.0, 315.0, 240.0,  -6.0,   0.0),
        (430.0, 260.0, 162.0, -14.0,  -4.0),
        (525.0, 210.0,  86.0, -22.0,  -8.0),
        (615.0, 165.0,  26.0, -30.0, -10.0),
        (672.0, 145.0,   5.0, -36.0, -10.0),
    ]
    uv_lay = bm.loops.layers.uv.verify()
    ring_list = []
    for z_r, hx, hy, sx_o, sy_o in roof_slices:
        # 8-point rounded octagon loop around the rectangular gable cross-section
        pts = [
            (sx_o - hx, sy_o - hy), (sx_o, sy_o - hy * 1.04), (sx_o + hx, sy_o - hy),
            (sx_o + hx * 1.03, sy_o),
            (sx_o + hx, sy_o + hy), (sx_o, sy_o + hy * 1.04), (sx_o - hx, sy_o + hy),
            (sx_o - hx * 1.03, sy_o),
        ]
        ring_list.append([bm.verts.new(Vector((px, py, z_r))) for px, py in pts])
    for ri in range(len(ring_list) - 1):
        r0, r1 = ring_list[ri], ring_list[ri + 1]
        for k in range(8):
            kn = (k + 1) % 8
            f = bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])
            f.material_index = 2
            f.smooth = True
            for lp in f.loops:
                lp[uv_lay].uv = ((lp.vert.co.x + lp.vert.co.y) * 0.0032, lp.vert.co.z * 0.0035)
    # Close roof underside soffit & top ridge cap cleanly (watertight!)
    f_bot = bm.faces.new(list(reversed(ring_list[0])))
    f_bot.material_index = 1
    for lp in f_bot.loops:
        lp[uv_lay].uv = (lp.vert.co.x * 0.004, lp.vert.co.y * 0.004)
    f_top = bm.faces.new(ring_list[-1])
    f_top.material_index = 2
    for lp in f_top.loops:
        lp[uv_lay].uv = (lp.vert.co.x * 0.004, lp.vert.co.y * 0.004)

    # Gnarled wooden roof ridgepole + crossed witch-antler gable finials!
    add_cylinder(bm, (-220, -10, 668), (168, -10, 672), 14, 12, 8, 1, 0.004, crook=7.0)
    for fx in (-185, 130):
        add_cylinder(bm, (fx, -10, 662), (fx + (-22 if fx < 0 else 22), -10, 742), 7, 3, 6, 1, 0.005, crook=5.0)
        add_cylinder(bm, (fx, -10, 662), (fx + (12 if fx < 0 else -12), 28, 728), 6, 2.5, 6, 1, 0.005, crook=-4.0)

    # 6. Crooked stone chimney rising through the north/west roof slope to Z=755 cm!
    add_box(bm, (168, -165, 220), (112, 108, 420), (0, 3.2, 4.0), 0, 0.0036, taper_top=0.86)
    add_box(bm, (186, -168, 560), (88, 86, 310), (1.5, -5.5, 2.0), 0, 0.0036, taper_top=0.90)
    add_box(bm, (172, -166, 720), (106, 102, 24), (1.0, -4.0, 2.0), 0, 0.0036)

    # 7. Exterior potion shelf on east-front wall with glowing toxic green flasks
    add_box(bm, (-158, 232, 118), (94, 28, 10), (0, 2.0, 0), 1, 0.005)
    for b_idx, bx in enumerate((-184, -160, -138)):
        add_lathe(bm, (bx, 234, 123), [(10, 0), (11, 10), (4, 18), (4.5, 26)], 10, 4 if b_idx != 1 else 5, cap_bottom=True, cap_top=True)

    ob = finalize_mesh("SM_WitchHut_Cottage", bm, mat_list)
    export_fbx(ob, "SM_WitchHut_Cottage.fbx")
    boxes = [
        {"center": [0.0, 0.0, 145.0], "extent": [285.0, 245.0, 290.0]},
        {"center": [0.0, 295.0, -40.0], "extent": [140.0, 75.0, 62.0]},
        {"center": [172.0, -165.0, 260.0], "extent": [62.0, 60.0, 260.0]},
    ]
    return ob, boxes


def build_cauldron(mats: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, list[dict]]:
    """Build bubbling emerald poison cauldron, iron tripod, stone hearth ring & leaning witch broom."""
    mat_list = [mats["Stone"], mats["Timber"], mats["Iron"], mats["PoisonGlow"], mats["WindowGlow"]]
    bm = bmesh.new()

    # Deep embedded stone hearth ring (-90..+24 cm)
    for k in range(12):
        a = k * math.tau / 12.0
        sx, sy = math.cos(a) * 86.0, math.sin(a) * 86.0
        add_box(bm, (sx, sy, -32.0), (42, 34, 116), (0, 0, math.degrees(a)), 0, 0.0045)
    # Charred firepit logs & glowing ember bed
    add_lathe(bm, (0, 0, 2), [(74, 0), (70, 14), (48, 22)], 12, 4, cap_bottom=True, cap_top=True)
    for ang in (15, 72, 130):
        dx, dy = math.cos(math.radians(ang)) * 55, math.sin(math.radians(ang)) * 55
        add_cylinder(bm, (-dx, -dy, 12), (dx, dy, 18), 8.5, 7.5, 7, 1)

    # Heavy cast-iron witch cauldron (D=112 cm, belly at Z=68 cm)
    caul_prof = [
        (36, 26), (52, 42), (58, 66), (54, 92), (44, 108), (51, 118), (47, 122), (41, 114),
    ]
    add_lathe(bm, (0, 0, 0), caul_prof, 22, 2, cap_bottom=True, cap_top=False)
    # Glowing bubbling toxic emerald liquid disc + floating bubbles!
    add_lathe(bm, (0, 0, 106), [(44, 0), (43, 6), (0.5, 8)], 18, 3, cap_bottom=True, cap_top=False)
    for bx, by, br in ((-14, 8, 9), (16, -6, 7.5), (2, 18, 6.5), (-18, -14, 5.5), (12, 12, 5.0)):
        add_lathe(bm, (bx, by, 109), [(br * 0.4, 0), (br, br * 0.55), (br * 0.6, br * 0.95), (0.5, br * 1.05)], 10, 3, cap_bottom=True, cap_top=False)

    # Forged iron tripod poles arching to Z=225 cm + hanging chain
    for k in range(3):
        a = k * math.tau / 3.0 + 0.35
        add_cylinder(bm, (math.cos(a) * 116, math.sin(a) * 116, -65), (math.cos(a) * 8, math.sin(a) * 8, 226), 6.5, 5.0, 8, 2, crook=4.0)
    add_cylinder(bm, (0, 0, 224), (0, 0, 114), 3.0, 3.0, 6, 2)
    # Wooden stirring ladle protruding from cauldron
    add_cylinder(bm, (-8, -6, 100), (42, 34, 178), 3.5, 4.2, 6, 1, crook=3.0)

    # Nearby leaning witch broom & glowing potion bottle
    add_cylinder(bm, (124, -68, -40), (108, -42, 148), 3.2, 2.8, 6, 1, crook=4.5)
    add_lathe(bm, (124, -68, -10), [(22, 0), (18, 22), (7, 46)], 10, 1, cap_bottom=True, cap_top=True)
    add_lathe(bm, (-104, 58, 0), [(14, 0), (15, 16), (6, 28), (7, 38)], 10, 3, cap_bottom=True, cap_top=True)

    ob = finalize_mesh("SM_WitchHut_Cauldron", bm, mat_list)
    export_fbx(ob, "SM_WitchHut_Cauldron.fbx")
    boxes = [{"center": [0.0, 0.0, 85.0], "extent": [95.0, 95.0, 100.0]}]
    return ob, boxes


def build_cage_base(mats: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, list[dict]]:
    """Build permanent carved octagonal dark-slate arcane prison pedestal (deep embedded skirt -180..+18 cm)."""
    mat_list = [mats["RuneStone"], mats["Stone"], mats["Iron"], mats["PoisonGlow"]]
    bm = bmesh.new()

    # Deep octagonal plinth (-180..+18 cm) -> 0 floating on any hilltop slope!
    add_lathe(bm, (0, 0, 0), [(188, -180), (174, 6), (166, 18)], 8, 1, uv_scale=0.0032, cap_bottom=True, cap_top=True)
    # Top carved rune slab (material 0 = RuneStone with UV mapped directly across circle!)
    uv_lay = bm.loops.layers.uv.verify()
    top_vs = []
    for k in range(16):
        a = k * math.tau / 16.0
        top_vs.append(bm.verts.new(Vector((math.cos(a) * 156.0, math.sin(a) * 156.0, 19.5))))
    f_disc = bm.faces.new(top_vs)
    f_disc.material_index = 0
    for lp in f_disc.loops:
        lp[uv_lay].uv = (lp.vert.co.x / 320.0 + 0.5, lp.vert.co.y / 320.0 + 0.5)

    # Approach stone step facing +Y (clearing side)
    add_box(bm, (0, 188, -76), (140, 62, 168), (0, 0, 0), 1, 0.004)

    # 4 corner iron rune bollards around the dais perimeter
    for k in range(4):
        a = (k + 0.5) * math.tau / 4.0
        px, py = math.cos(a) * 154.0, math.sin(a) * 154.0
        add_cylinder(bm, (px, py, 14), (px, py, 128), 11, 8, 8, 2, crook=2.5)
        add_lathe(bm, (px, py, 128), [(12, 0), (6, 22), (0.8, 30)], 6, 3, cap_bottom=True, cap_top=False)

    ob = finalize_mesh("SM_WitchHut_CageBase", bm, mat_list)
    export_fbx(ob, "SM_WitchHut_CageBase.fbx")
    boxes = [{"center": [0.0, 0.0, -80.0], "extent": [168.0, 168.0, 99.0]}]
    return ob, boxes


def build_cage_barrier(mats: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, list[dict]]:
    """Build active wrought-iron & translucent glowing arcane cage (tagged WitchHut.CageLocked, vanishes when Witch dies!)."""
    mat_list = [mats["Iron"], mats["ArcaneBarrier"], mats["PoisonGlow"]]
    bm = bmesh.new()

    # 10 arched gnarled iron cage ribs rising from R=144cm @ Z=18cm -> spiked apex at Z=285cm!
    for k in range(10):
        a = k * math.tau / 10.0
        ca, sa = math.cos(a), math.sin(a)
        pts = [
            (ca * 144, sa * 144, 18),
            (ca * 146, sa * 146, 125),
            (ca * 136, sa * 136, 205),
            (ca * 82,  sa * 82,  262),
            (ca * 18,  sa * 18,  284),
        ]
        for i in range(len(pts) - 1):
            add_cylinder(bm, pts[i], pts[i + 1], 4.8, 4.2, 6, 0)
    # 3 forged iron horizontal binding hoops
    for hz, hr in ((72, 145), (168, 141), (242, 102)):
        for k in range(16):
            a0, a1 = k * math.tau / 16.0, (k + 1) * math.tau / 16.0
            add_cylinder(bm, (math.cos(a0) * hr, math.sin(a0) * hr, hz), (math.cos(a1) * hr, math.sin(a1) * hr, hz), 4.0, 4.0, 6, 0)
    # Spiked iron finial crown + glowing witch hex crystal at top
    add_cylinder(bm, (0, 0, 276), (0, 0, 326), 14, 3, 8, 0)
    add_lathe(bm, (0, 0, 294), [(16, 0), (22, 12), (10, 32), (1, 44)], 6, 2, cap_bottom=True, cap_top=False)

    # Translucent glowing arcane seal veil shell (inner cylinder R=138cm) + tilted runic halo ring!
    add_lathe(bm, (0, 0, 0), [(139, 22), (139, 195), (96, 254)], 20, 1, cap_bottom=False, cap_top=False)
    # Floating angled witch-seal sigil ring around waist height
    for k in range(20):
        a0, a1 = k * math.tau / 20.0, (k + 1) * math.tau / 20.0
        z0 = 132.0 + math.sin(a0) * 26.0
        z1 = 132.0 + math.sin(a1) * 26.0
        add_cylinder(bm, (math.cos(a0) * 158, math.sin(a0) * 158, z0), (math.cos(a1) * 158, math.sin(a1) * 158, z1), 3.6, 3.6, 6, 2)

    ob = finalize_mesh("SM_WitchHut_CageBarrier", bm, mat_list)
    export_fbx(ob, "SM_WitchHut_CageBarrier.fbx")
    boxes = [{"center": [0.0, 0.0, 150.0], "extent": [146.0, 146.0, 134.0]}]
    return ob, boxes


def build_fence_totem(mats: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, list[dict]]:
    """Build modular crooked dark-timber paling fence & witch-totem post with deep embedded feet (-130 cm)."""
    mat_list = [mats["Timber"], mats["Iron"], mats["PoisonGlow"]]
    bm = bmesh.new()

    # Main crooked totem pole + hanging glowing charm + side paling stakes
    add_cylinder(bm, (-110, 0, -130), (-106, 8, 228), 11, 7, 8, 0, crook=9.0)
    add_cylinder(bm, (-148, 4, 178), (-66, 8, 194), 5.5, 4.5, 6, 0, crook=3.0)
    # Glowing emerald witch charm hanging from cross-branch
    add_cylinder(bm, (-74, 8, 192), (-74, 8, 160), 1.8, 1.8, 5, 1)
    add_lathe(bm, (-74, 8, 140), [(8, 0), (11, 10), (5, 22)], 6, 2, cap_bottom=True, cap_top=True)

    # 5 crooked fence palings + 2 cross rails spanning X=[-90..+120]
    for sx, h_top, tilt in ((-62, 128, 3.5), (-18, 140, -2.5), (26, 122, 4.0), (70, 136, -3.0), (114, 152, 2.0)):
        add_cylinder(bm, (sx, 0, -125), (sx + tilt * 1.4, 2, h_top), 7.5, 5.0, 6, 0, crook=2.5)
    add_cylinder(bm, (-110, 6, 52), (118, 6, 58), 5.5, 5.0, 6, 0)
    add_cylinder(bm, (-108, 6, 104), (116, 6, 98), 5.5, 5.0, 6, 0)

    ob = finalize_mesh("SM_WitchHut_FenceTotem", bm, mat_list)
    export_fbx(ob, "SM_WitchHut_FenceTotem.fbx")
    boxes = [{"center": [4.0, 0.0, 65.0], "extent": [125.0, 18.0, 80.0]}]
    return ob, boxes


def render_qa_sheet(objs: dict[str, bpy.types.Object]) -> None:
    """Arrange the Witch's Hut clearing & render 4 Cycles views to verify proportions & zero floating."""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene

    # Position assembled clearing preview (exact layout matching install_witch_hut.py!)
    objs["Cottage"].location = (0.0, -260.0, 0.0)
    objs["Cauldron"].location = (230.0, 260.0, 0.0)
    objs["CageBase"].location = (-230.0, 290.0, 0.0)
    objs["CageBarrier"].location = (-230.0, 290.0, 0.0)
    objs["FenceTotem"].location = (-430.0, 120.0, 0.0)
    objs["FenceTotem"].rotation_euler = (0.0, 0.0, math.radians(65.0))

    # Add temporary ground disc + scale silhouettes (169cm Mage & 164cm Apprentice inside cage, 188cm Witch in front)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=950.0, depth=40.0, location=(0.0, 80.0, -20.0))
    gnd = bpy.context.active_object
    gnd.data.materials.append(make_bl_mat("QA_Ground", base_rgb=(0.14, 0.17, 0.11)))
    for nm, loc, h_cm, col in [
        ("Scale_Mage", (-265.0, 275.0, 19.5), 169.0, (0.42, 0.24, 0.58)),
        ("Scale_Apprentice", (-195.0, 305.0, 19.5), 164.0, (0.30, 0.28, 0.50)),
        ("Scale_Witch", (45.0, 285.0, 0.0), 188.0, (0.16, 0.28, 0.14)),
    ]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=24.0, depth=h_cm, location=(loc[0], loc[1], loc[2] + h_cm * 0.5))
        sc_ob = bpy.context.active_object
        sc_ob.name = nm
        sc_ob.data.materials.append(make_bl_mat(nm + "_M", base_rgb=col))

    scene.world = bpy.data.worlds.new("DuskHill")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.19, 0.24, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 576
    scene.view_settings.view_transform = "AgX"

    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun_d.energy = 2.8
    sun_d.color = (1.0, 0.90, 0.78)
    sun = bpy.data.objects.new("Sun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), math.radians(18), math.radians(-35))

    for l_nm, l_loc, l_col, l_pow in [
        ("CauldronLight", (230.0, 260.0, 160.0), (0.35, 1.0, 0.45), 180000.0),
        ("CageLight", (-230.0, 290.0, 230.0), (0.55, 0.95, 0.65), 160000.0),
    ]:
        pt_d = bpy.data.lights.new(l_nm, "POINT")
        pt_d.energy = l_pow
        pt_d.color = l_col
        pt = bpy.data.objects.new(l_nm, pt_d)
        scene.collection.objects.link(pt)
        pt.location = l_loc

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 32.0
    cam_d.clip_end = 10000.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    shots = [
        ("01_clearing_front.png", (120.0, 1080.0, 420.0), (-20.0, 40.0, 180.0), "Witch Hut Clearing (Front)"),
        ("02_cage_closeup.png", (-50.0, 740.0, 220.0), (-230.0, 290.0, 145.0), "Arcane Cage & Captive Room"),
        ("03_cauldron_porch.png", (620.0, 620.0, 250.0), (120.0, 90.0, 140.0), "Poison Cauldron & Crooked Porch"),
        ("04_aerial_overview.png", (760.0, 940.0, 920.0), (0.0, 20.0, 120.0), "Hilltop Compound Aerial"),
    ]
    for fname, loc, look, label in shots:
        cam.location = loc
        cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        out_p = REVIEW_DIR / fname
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
    print(f"WITCH_HUT_QA_RENDERS_DONE -> {REVIEW_DIR}", flush=True)


def compose_qa_sheet() -> None:
    from PIL import Image, ImageDraw
    tiles = [
        (REVIEW_DIR / "01_clearing_front.png", "Witch Hut Clearing (Front)"),
        (REVIEW_DIR / "02_cage_closeup.png", "Arcane Cage & Captive Room"),
        (REVIEW_DIR / "03_cauldron_porch.png", "Poison Cauldron & Crooked Porch"),
        (REVIEW_DIR / "04_aerial_overview.png", "Hilltop Compound Aerial"),
    ]
    sheet = Image.new("RGB", (768 * 2, (576 + 34) * 2), (24, 26, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, (p, lbl) in enumerate(tiles):
        r, c = divmod(idx, 2)
        im = Image.open(p).convert("RGB")
        sheet.paste(im, (c * 768, r * (576 + 34) + 34))
        draw.text((c * 768 + 14, r * (576 + 34) + 8), lbl, fill=(235, 240, 232))
    sheet.save(REVIEW_DIR / "witch_hut_qa.png", "PNG")
    print(f"WITCH_HUT_QA_SHEET -> {REVIEW_DIR / 'witch_hut_qa.png'}", flush=True)


def run_blender_build() -> None:
    global bpy, bmesh, Euler, Vector
    import bmesh
    import bpy
    from mathutils import Euler, Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01

    mats = {
        "Timber": make_bl_mat("M_WitchHut_Timber", "T_WitchHut_Timber"),
        "Stone": make_bl_mat("M_WitchHut_Stone", "T_WitchHut_Stone"),
        "Thatch": make_bl_mat("M_WitchHut_Thatch", "T_WitchHut_Thatch"),
        "Iron": make_bl_mat("M_WitchHut_Iron", "T_WitchHut_Iron"),
        "RuneStone": make_bl_mat("M_WitchHut_RuneStone", "T_WitchHut_RuneStone"),
        "PoisonGlow": make_bl_mat("M_WitchHut_PoisonGlow", None, emissive_rgb=(0.18, 0.92, 0.34), emissive_strength=5.5, base_rgb=(0.10, 0.45, 0.16)),
        "WindowGlow": make_bl_mat("M_WitchHut_WindowGlow", None, emissive_rgb=(0.75, 0.88, 0.28), emissive_strength=4.2, base_rgb=(0.35, 0.42, 0.14)),
        "ArcaneBarrier": make_bl_mat("M_WitchHut_ArcaneBarrier", None, emissive_rgb=(0.24, 0.86, 0.56), emissive_strength=2.8, alpha=0.28, base_rgb=(0.18, 0.65, 0.48)),
    }

    cottage, c_box = build_cottage(mats)
    cauldron, ca_box = build_cauldron(mats)
    cage_base, cb_box = build_cage_base(mats)
    cage_bar, bar_box = build_cage_barrier(mats)
    fence, f_box = build_fence_totem(mats)

    manifest = {
        "meshes": {
            "SM_WitchHut_Cottage": {"fbx": str(FBX_DIR / "SM_WitchHut_Cottage.fbx"), "nanite": True, "boxes": c_box},
            "SM_WitchHut_Cauldron": {"fbx": str(FBX_DIR / "SM_WitchHut_Cauldron.fbx"), "nanite": True, "boxes": ca_box},
            "SM_WitchHut_CageBase": {"fbx": str(FBX_DIR / "SM_WitchHut_CageBase.fbx"), "nanite": True, "boxes": cb_box},
            "SM_WitchHut_CageBarrier": {"fbx": str(FBX_DIR / "SM_WitchHut_CageBarrier.fbx"), "nanite": False, "boxes": bar_box},
            "SM_WitchHut_FenceTotem": {"fbx": str(FBX_DIR / "SM_WitchHut_FenceTotem.fbx"), "nanite": True, "boxes": f_box},
        },
        "textures_dir": str(TEX_DIR),
    }
    (PROD_DIR / "witch_hut_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    render_qa_sheet({
        "Cottage": cottage,
        "Cauldron": cauldron,
        "CageBase": cage_base,
        "CageBarrier": cage_bar,
        "FenceTotem": fence,
    })
    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_DIR / "WitchHut_Master.blend"))
    print("WITCH_HUT_AUTHORING_COMPLETE", flush=True)


if __name__ == "__main__":
    mode = sys.argv[sys.argv.index("--mode") + 1] if "--mode" in sys.argv else "build"
    if mode == "tex":
        generate_textures()
    elif mode == "sheet":
        compose_qa_sheet()
    else:
        run_blender_build()
