"""Blender 5.1 processing for HedgeMaze Gold Event #7:
  「诡异的幽光枯树 · The Bellbound Hollow (`eerieGlowDeadTree`)」

Pipeline:
  1. Load Meshy quad-remeshed GLB from
     F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EerieGlowDeadTree/RawMeshy/
  2. Extract 4K glTF PBR -> UE budget: BC 2K sRGB, N 2K (DX + GL preview), ORM 1K linear.
  3. Purge stray Meshy micro-debris shells.
  4. Bake a cyan "ghost-light" glow mask into vertex color R for the hollow trunk cavity interior
     (hemisphere occlusion inside the cavity box + depth weighting toward the back wall, Laplacian-smoothed).
  5. Normalize to 3.00 m height, MinZ = 0, centered XY, rotate +90 deg Z so the hollow mouth faces +X (UE Actor forward).
  6. Build a tiny Non-Nanite wisp-mote mesh (icospheres drifting inside / out of the hollow, vertex color G = phase, B = amplitude).
  7. Derive analytical collision boxes + cyan light anchor, export both FBX + manifest, save master .blend, render a Cycles preview.
Blender +X -> UE +X, Blender +Y -> UE -Y (FBX -Z forward / Y up). Manifest UE vectors already apply the Y flip.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

RAW_GLB = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\EerieGlowDeadTree\RawMeshy\Meshy_AI_The_Bellbound_Hollow_20261218_texture_remesh_quad.glb")
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\EerieGlowDeadTree")
TEX_DIR = SRC_ROOT / "Textures"
EXP_DIR = SRC_ROOT / "Export_V1"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261218-EerieGlowDeadTree")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261218-EerieGlowDeadTree")
for d in (TEX_DIR, EXP_DIR, PROD_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

TREE_NAME = "SM_HM_EGT_HollowTree"
MOTES_NAME = "SM_HM_EGT_WispMotes"
TARGET_HEIGHT_M = 3.00
CYAN = (0.10, 0.95, 0.85)

# Raw GLB-space cavity (Blender coords, hollow mouth faces -Y). Measured by front/back ray depth probe:
# mouth plane y~-0.20, back wall y~+0.13..+0.23, lower hollow x[-0.12,0.15] z[-0.56,0.05], upper split z[0.28,0.52].
CAV_BOX_MIN = Vector((-0.21, -0.27, -0.64))
CAV_BOX_MAX = Vector((0.23, 0.27, 0.58))
CAV_CENTER_RAW = Vector((0.02, 0.02, -0.26))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def save_resized_rgba(src_img, out_size: int, out_path: Path, colorspace: str, mode: str) -> None:
    w, h = src_img.size
    arr = np.array(src_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    if mode == "normal_dx":
        arr[:, :, 1] = 1.0 - arr[:, :, 1]
    elif mode == "orm":
        arr[:, :, 0] = np.clip(arr[:, :, 0], 0.15, 1.0)
        arr[:, :, 1] = np.clip(arr[:, :, 1], 0.30, 0.98)  # dead bark: never glossy
        arr[:, :, 2] = np.clip(arr[:, :, 2], 0.0, 1.0)
    arr[:, :, 3] = 1.0
    if w == h and w > out_size and (w % out_size == 0):
        f = w // out_size
        arr = arr.reshape(out_size, f, out_size, f, 4).mean(axis=(1, 3))
        w = h = out_size
    dst = bpy.data.images.new(name=out_path.stem, width=w, height=h, alpha=False)
    dst.colorspace_settings.name = colorspace
    dst.pixels.foreach_set(arr.reshape(-1))
    dst.filepath_raw = str(out_path)
    dst.file_format = "PNG"
    dst.save()
    bpy.data.images.remove(dst)
    print(f"[TEX] Saved {out_path.name} ({w}x{h}, {mode})", flush=True)


def extract_textures():
    out = {}
    for img in list(bpy.data.images):
        nm = img.name.lower()
        if "normal" in nm:
            out["n_dx"] = TEX_DIR / "T_HM_EGT_Tree_N.png"
            out["n_gl"] = TEX_DIR / "T_HM_EGT_Tree_N_GL.png"
            save_resized_rgba(img, 2048, out["n_dx"], "Non-Color", "normal_dx")
            save_resized_rgba(img, 2048, out["n_gl"], "Non-Color", "normal_gl")
        elif "metallic" in nm or "roughness" in nm:
            out["orm"] = TEX_DIR / "T_HM_EGT_Tree_ORM.png"
            save_resized_rgba(img, 1024, out["orm"], "Non-Color", "orm")
        elif "texture_0" in nm and "bc" not in out:
            out["bc"] = TEX_DIR / "T_HM_EGT_Tree_BC.png"
            save_resized_rgba(img, 2048, out["bc"], "sRGB", "bc")
    assert {"bc", "n_dx", "n_gl", "orm"} <= set(out), f"Missing GLB maps: {list(out)}"
    return out


def purge_micro_shells(bm, max_verts: int = 16) -> int:
    bm.verts.ensure_lookup_table()
    visited = set()
    doomed = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack, comp = [v], []
        while stack:
            cur = stack.pop()
            if cur.index in visited:
                continue
            visited.add(cur.index)
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    stack.append(ov)
        if len(comp) < max_verts:
            doomed.extend(comp)
    if doomed:
        bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    return len(doomed)


def hemisphere_dirs(n: int, seed: int = 7):
    rng = random.Random(seed)
    dirs = []
    for i in range(n):
        u1 = (i + rng.random()) / n
        u2 = rng.random()
        r = math.sqrt(u1)
        phi = 2.0 * math.pi * u2
        dirs.append((r * math.cos(phi), r * math.sin(phi), math.sqrt(max(0.0, 1.0 - u1))))
    return dirs


def smoothstep(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def bake_glow_mask(obj) -> dict:
    """Vertex color R = cavity glow mask (raw GLB space, before normalization).

    Computed on a position-welded copy (UV-seam duplicates merged) so smoothing is continuous across seams,
    then mapped back to every original vertex by nearest welded position.
    A vertex glows only if a point just off its surface is *enclosed* by the hollow (back + both side walls
    hit within reach) -> outer bark grooves around the mouth stay dark.
    """
    from mathutils.kdtree import KDTree

    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    dirs = hemisphere_dirs(18)
    reach = 0.48
    enclose_dirs = [Vector((0.0, 1.0, 0.0)), Vector((1.0, 0.0, 0.0)), Vector((-1.0, 0.0, 0.0)),
                    Vector((0.0, 0.94, 0.34)), Vector((0.0, 0.94, -0.34))]

    mask = np.zeros(len(bm.verts), dtype=np.float64)
    cand = 0
    for v in bm.verts:
        p = v.co
        if not (CAV_BOX_MIN.x <= p.x <= CAV_BOX_MAX.x and CAV_BOX_MIN.y <= p.y <= CAV_BOX_MAX.y and CAV_BOX_MIN.z <= p.z <= CAV_BOX_MAX.z):
            continue
        n = v.normal
        if n.length < 0.5:
            continue
        cand += 1
        q = p + n * 0.03
        enclosed = 0
        for d in enclose_dirs:
            loc, _, _, _ = bvh.ray_cast(q, d.normalized(), reach)
            if loc is not None:
                enclosed += 1
        if enclosed < 4:
            continue
        t = n.orthogonal().normalized()
        b = n.cross(t)
        origin = p + n * 0.0025
        hits = 0
        for dx, dy, dz in dirs:
            d = (t * dx + b * dy + n * dz).normalized()
            loc, _, _, _ = bvh.ray_cast(origin, d, reach)
            if loc is not None:
                hits += 1
        occ = hits / len(dirs)
        interior = smoothstep(0.40, 0.80, occ) * (1.0 if enclosed == 5 else 0.6)
        if interior <= 0.0:
            continue
        # Deeper (toward back wall +Y) burns brighter; mouth lips stay dim. Upper split gets a softer ember.
        depth_w = smoothstep(-0.19, 0.12, p.y)
        upper = p.z > 0.12
        lip_fade = smoothstep(CAV_BOX_MIN.z, CAV_BOX_MIN.z + 0.10, p.z) * (1.0 - smoothstep(CAV_BOX_MAX.z - 0.10, CAV_BOX_MAX.z, p.z))
        gain = (0.55 if upper else 1.0) * lip_fade
        mask[v.index] = interior * (0.30 + 0.70 * depth_w) * gain

    # Laplacian smoothing over welded vertex adjacency (kills speckle; keeps the cavity silhouette soft)
    for _ in range(6):
        nxt = mask.copy()
        for v in bm.verts:
            if not v.link_edges:
                continue
            s = sum(mask[e.other_vert(v).index] for e in v.link_edges)
            avg = s / len(v.link_edges)
            nxt[v.index] = 0.5 * mask[v.index] + 0.5 * avg
        mask = nxt
    mask = np.clip(mask * 1.15, 0.0, 1.0)

    kd = KDTree(len(bm.verts))
    for v in bm.verts:
        kd.insert(v.co, v.index)
    kd.balance()
    bm.free()
    orig_mask = np.zeros(len(me.vertices), dtype=np.float32)
    for v in me.vertices:
        _, idx, _ = kd.find(v.co)
        orig_mask[v.index] = mask[idx]

    # Write POINT-domain byte color attribute (R = glow, G = B = 0, A = 1)
    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    attr = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
    cols = np.zeros((len(me.vertices), 4), dtype=np.float32)
    cols[:, 0] = orig_mask
    cols[:, 3] = 1.0
    attr.data.foreach_set("color", cols.reshape(-1))
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.find("Col")
    lit = int((mask > 0.05).sum())
    print(f"[GLOW] cavity candidates={cand} lit_verts(>0.05)={lit} max={mask.max():.3f}", flush=True)
    return {"cavity_candidates": cand, "lit_verts": lit, "mask_max": round(float(mask.max()), 3)}


def compute_normalize(obj):
    vs = np.array([v.co[:] for v in obj.data.vertices])
    mn, mx = vs.min(axis=0), vs.max(axis=0)
    scale = TARGET_HEIGHT_M / max(1e-4, mx[2] - mn[2])
    cx, cy = 0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1])
    return cx, cy, float(mn[2]), scale


def raw_to_norm(p, cx, cy, minz, scale) -> Vector:
    q = Vector(((p[0] - cx) * scale, (p[1] - cy) * scale, (p[2] - minz) * scale))
    return Matrix.Rotation(math.radians(90.0), 3, "Z") @ q  # (x, y) -> (-y, x): mouth -Y -> +X


def apply_normalize(obj, cx, cy, minz, scale):
    me = obj.data
    rot = Matrix.Rotation(math.radians(90.0), 3, "Z")
    for v in me.vertices:
        p = v.co
        v.co = rot @ Vector(((p.x - cx) * scale, (p.y - cy) * scale, (p.z - minz) * scale))
    me.update()
    vs = np.array([v.co[:] for v in me.vertices])
    mn, mx = vs.min(axis=0), vs.max(axis=0)
    print(f"[NORM] scale={scale:.4f} min={mn.round(3)} max={mx.round(3)} size={(mx - mn).round(3)}", flush=True)
    return vs, {"min_m": mn.round(4).tolist(), "max_m": mx.round(4).tolist(), "size_m": (mx - mn).round(4).tolist(), "scale": round(scale, 5)}


def derive_collision(vs: np.ndarray):
    """Two analytical boxes in UE cm (Y flipped): trunk column + low root mound. Branch tips/root claws stay non-blocking."""
    boxes = []
    trunk = vs[(vs[:, 2] > 0.35) & (vs[:, 2] < 2.05)]
    tx0, tx1 = np.percentile(trunk[:, 0], [6, 94])
    ty0, ty1 = np.percentile(trunk[:, 1], [6, 94])
    boxes.append(((tx0 + tx1) * 50.0, -(ty0 + ty1) * 50.0, 120.0, (tx1 - tx0) * 50.0, (ty1 - ty0) * 50.0, 120.0))
    base = vs[(vs[:, 2] < 0.30)]
    bx0, bx1 = np.percentile(base[:, 0], [14, 86])
    by0, by1 = np.percentile(base[:, 1], [14, 86])
    boxes.append(((bx0 + bx1) * 50.0, -(by0 + by1) * 50.0, 14.0, (bx1 - bx0) * 50.0, (by1 - by0) * 50.0, 14.0))
    boxes = [tuple(round(float(x), 1) for x in b) for b in boxes]
    print(f"[COL] boxes(cx,cy,cz,hx,hy,hz cm)={boxes}", flush=True)
    return boxes


def build_wisp_motes(tree_obj, norm_args):
    """~14 icospheres floating inside / drifting out of the hollow. Vertex color: R=1, G=phase, B=amplitude."""
    cx, cy, minz, scale = norm_args
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(tree_obj, dg)
    rng = random.Random(1218)
    mouth_dir = Vector((1.0, 0.0, 0.0))  # normalized space: mouth faces +X

    # Raw-space sampling volumes: (xmin,xmax, ymin,ymax, zmin,zmax, count, radius range)
    volumes = [
        ((-0.08, 0.12), (-0.14, 0.10), (-0.50, -0.02), 8, (0.006, 0.010)),   # deep inside lower hollow
        ((-0.06, 0.10), (-0.34, -0.22), (-0.42, -0.06), 4, (0.005, 0.008)),  # drifting out of the mouth
        ((-0.05, 0.04), (-0.05, 0.10), (0.30, 0.48), 2, (0.004, 0.006)),     # upper split ember
    ]
    pts = []
    for (xr, yr, zr, count, rr) in volumes:
        tries = 0
        made = 0
        while made < count and tries < 4000:
            tries += 1
            raw = Vector((rng.uniform(*xr), rng.uniform(*yr), rng.uniform(*zr)))
            p = raw_to_norm(raw, cx, cy, minz, scale)
            r = rng.uniform(*rr) * scale
            loc, _, _, dist = bvh.find_nearest(p)
            if loc is None or dist < r + 0.05:
                continue
            # Must see open air toward the mouth (+X) -> genuinely inside the cavity air, not inside bark
            hit, _, _, hd = bvh.ray_cast(p, mouth_dir, 1.2)
            if hit is not None and raw.y > -0.22:
                continue
            if any((p - q).length < 0.11 for q, _ in pts):
                continue
            pts.append((p, r))
            made += 1
    bm = bmesh.new()
    col_layer = bm.verts.layers.float_color.new("Col")
    for i, (p, r) in enumerate(pts):
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(p))
        phase = rng.random()
        amp = rng.uniform(0.35, 1.0)
        for v in res["verts"]:
            v[col_layer] = (1.0, phase, amp, 1.0)
    me = bpy.data.meshes.new(MOTES_NAME)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.color_attributes.active_color = me.color_attributes["Col"]
    ob = bpy.data.objects.new(MOTES_NAME, me)
    bpy.context.scene.collection.objects.link(ob)
    print(f"[MOTES] {len(pts)} wisps, verts={len(me.vertices)} tris~{len(me.polygons)}", flush=True)
    return ob, [[round(p.x * 100.0, 1), round(-p.y * 100.0, 1), round(p.z * 100.0, 1), round(r * 100.0, 2)] for p, r in pts]


def build_tree_mat(tex):
    mat = bpy.data.materials.new("M_HM_EGT_HollowTree")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(tex["bc"]), check_existing=True)
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(tex["orm"]), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(tex["n_gl"]), check_existing=True)
    t_n.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    sepv = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vc.outputs["Color"], sepv.inputs["Color"])
    bsdf.inputs["Emission Color"].default_value = (*CYAN, 1.0)
    nt.links.new(sepv.outputs["Red"], bsdf.inputs["Emission Strength"])
    return mat


def build_mote_mat():
    mat = bpy.data.materials.new("M_HM_EGT_WispMote")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*CYAN, 1.0)
    em.inputs["Strength"].default_value = 9.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def export_fbx(obj, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, global_scale=1.0, apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE",
        use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, path_mode="STRIP", colors_type="LINEAR",
    )
    print(f"[FBX] {path}", flush=True)


def render_preview(tree, motes, light_anchor_m):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
    except Exception:
        pass
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    scene.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.05, 0.065, 0.08, 1.0)
    bg.inputs[1].default_value = 0.55
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=4.0, depth=0.04, location=(0, 0, -0.02))
    flr = bpy.context.active_object
    fm = bpy.data.materials.new("QAFloor")
    fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.06, 0.07, 0.05, 1.0)
    fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    flr.data.materials.append(fm)

    def add_light(kind, name, loc, energy, color, size=1.0, tgt=None):
        ld = bpy.data.lights.new(name, kind)
        ld.energy = energy
        ld.color = color
        if kind == "AREA":
            ld.size = size
        else:
            ld.shadow_soft_size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        if tgt is not None:
            lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()
    add_light("AREA", "Moon", (3.5, -3.0, 5.0), 160, (0.70, 0.80, 1.0), 3.0, (0, 0, 1.3))
    add_light("AREA", "Rim", (-4.0, 1.0, 3.5), 90, (0.75, 0.85, 1.0), 2.5, (0, 0, 1.4))
    # Cyan cavity light (mirrors the in-game managed point light)
    add_light("POINT", "CavityCyan", light_anchor_m, 55, CYAN, 0.18)

    cd = bpy.data.cameras.new("Cam")
    co = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(co)
    scene.camera = co

    def snap(loc, tgt, fname, lens=50.0):
        cd.lens = lens
        co.location = Vector(loc)
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / fname)
        bpy.ops.render.render(write_still=True)
        print(f"[QA] {fname}", flush=True)

    snap((6.2, -1.6, 1.8), (0.0, 0.0, 1.35), "QA_01_Front34_Dusk.png", 45.0)
    snap((2.1, -0.25, 1.15), (0.0, 0.0, 1.05), "QA_02_Hollow_Macro.png", 40.0)
    snap((-5.8, 1.8, 1.9), (0.0, 0.0, 1.4), "QA_03_Back34.png", 45.0)


def main():
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(meshes) == 1, f"Expected 1 mesh, got {len(meshes)}"
    obj = meshes[0]
    obj.name = TREE_NAME
    obj.data.name = TREE_NAME
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    tex = extract_textures()

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    purged = purge_micro_shells(bm, 4)  # only degenerate <=3-vert scraps; chain links / thorns are small shells and must survive
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    print(f"[CLEAN] purged micro-shell verts={purged}", flush=True)

    glow_stats = bake_glow_mask(obj)
    norm_args = compute_normalize(obj)
    cx, cy, minz, scale = norm_args
    vs, bounds = apply_normalize(obj, *norm_args)
    boxes = derive_collision(vs)
    anchor = raw_to_norm(CAV_CENTER_RAW, cx, cy, minz, scale)
    light_anchor_ue = [round(anchor.x * 100.0, 1), round(-anchor.y * 100.0, 1), round(anchor.z * 100.0, 1)]
    print(f"[ANCHOR] cavity light (UE cm) = {light_anchor_ue}", flush=True)

    obj.data.materials.clear()
    obj.data.materials.append(build_tree_mat(tex))

    motes, mote_pts = build_wisp_motes(obj, norm_args)
    motes.data.materials.append(build_mote_mat())

    tree_fbx = EXP_DIR / f"{TREE_NAME}.fbx"
    motes_fbx = EXP_DIR / f"{MOTES_NAME}.fbx"
    export_fbx(obj, tree_fbx)
    export_fbx(motes, motes_fbx)

    blend_path = SRC_ROOT / "EerieGlowDeadTree_Master_V1.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    manifest = {
        "event_id": "eerieGlowDeadTree",
        "mesh_name": TREE_NAME,
        "motes_name": MOTES_NAME,
        "fbx_path": str(tree_fbx),
        "motes_fbx_path": str(motes_fbx),
        "blend_path": str(blend_path),
        "textures": {k: str(v) for k, v in tex.items()},
        "purged_micro_shell_verts": purged,
        "glow_mask": glow_stats,
        "bounds": bounds,
        "collision_boxes_cm": boxes,
        "cavity_light_anchor_cm": light_anchor_ue,
        "wisp_motes_cm": mote_pts,
        "verts": len(obj.data.vertices),
        "polys": len(obj.data.polygons),
        "tris": sum(len(p.vertices) - 2 for p in obj.data.polygons),
    }
    (PROD_DIR / "ue_export_manifest_v1.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MANIFEST] {json.dumps({k: manifest[k] for k in ('bounds', 'collision_boxes_cm', 'cavity_light_anchor_cm', 'tris')})}", flush=True)

    render_preview(obj, motes, anchor)
    print("EERIE_GLOW_TREE_BLENDER_ALL_OK", flush=True)


if __name__ == "__main__":
    main()
