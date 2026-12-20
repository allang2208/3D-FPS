"""Blender 5.1 processing for HedgeMaze Gold Event #8:
  「幽灵蔷薇 · Pale Thorn Rose Tree (`ghostRose`)」

Pipeline:
  1. Load Meshy quad-remeshed GLB from
     F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/GhostRose/RawMeshy/
  2. Extract 4K glTF PBR -> UE budget: BC 2K sRGB, N 2K (DX + GL preview), ORM 1K linear.
  3. Purge only degenerate <=3-vert scraps (thorns / leaves are small shells and must survive).
  4. Bake a cyan ghost-light mask into vertex color R for the pale rose petals & buds only
     (BaseColor sampled at each vertex UV: luminance + cool-tint gate, ground mound excluded),
     brighter toward each bloom's heart; blooms are clustered to derive light / mote anchors.
  5. Normalize to 2.40 m height, MinZ = 0, centered XY, rotate +90 deg Z so the sculpted front faces +X.
  6. Build a tiny Non-Nanite petal-mote mesh (icospheres hovering around the blooms; vertex color G = phase, B = amplitude)
     that reuses the approved additive wisp material M_HM_EGT_WispMote in UE (+0 new material / texture).
  7. Derive analytical collision boxes + 2 cyan bloom light anchors, export FBX + manifest, save .blend, render a Cycles preview.
Blender +X -> UE +X, Blender +Y -> UE -Y. Manifest UE vectors already apply the Y flip.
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

RAW_GLB = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\GhostRose\RawMeshy\Meshy_AI_Pale_Thorn_Rose_Tree_20261218_texture_remesh_quad.glb")
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\GhostRose")
TEX_DIR = SRC_ROOT / "Textures"
EXP_DIR = SRC_ROOT / "Export_V1"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261218-GhostRose")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261218-GhostRose")
for d in (TEX_DIR, EXP_DIR, PROD_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

TREE_NAME = "SM_HM_GRS_GhostRoseTree"
MOTES_NAME = "SM_HM_GRS_PetalMotes"
TARGET_HEIGHT_M = 2.40
CYAN = (0.10, 0.95, 0.85)
GROUND_Z_RAW = -0.75  # raw GLB: mound / roots below this never glow


def save_resized_rgba(src_img, out_size, out_path: Path, colorspace, mode):
    w, h = src_img.size
    arr = np.array(src_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    if mode == "normal_dx":
        arr[:, :, 1] = 1.0 - arr[:, :, 1]
    elif mode == "orm":
        arr[:, :, 0] = np.clip(arr[:, :, 0], 0.15, 1.0)
        arr[:, :, 1] = np.clip(arr[:, :, 1], 0.28, 0.98)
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
            out["n_dx"] = TEX_DIR / "T_HM_GRS_Tree_N.png"
            out["n_gl"] = TEX_DIR / "T_HM_GRS_Tree_N_GL.png"
            save_resized_rgba(img, 2048, out["n_dx"], "Non-Color", "normal_dx")
            save_resized_rgba(img, 2048, out["n_gl"], "Non-Color", "normal_gl")
        elif "metallic" in nm or "roughness" in nm:
            out["orm"] = TEX_DIR / "T_HM_GRS_Tree_ORM.png"
            save_resized_rgba(img, 1024, out["orm"], "Non-Color", "orm")
        elif "texture_0" in nm and "bc" not in out:
            out["bc"] = TEX_DIR / "T_HM_GRS_Tree_BC.png"
            save_resized_rgba(img, 2048, out["bc"], "sRGB", "bc")
    assert {"bc", "n_dx", "n_gl", "orm"} <= set(out), f"Missing GLB maps: {list(out)}"
    return out


def purge_micro_shells(bm, max_verts=4):
    bm.verts.ensure_lookup_table()
    visited, doomed = set(), []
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
            stack.extend(e.other_vert(cur) for e in cur.link_edges if e.other_vert(cur).index not in visited)
        if len(comp) < max_verts:
            doomed.extend(comp)
    if doomed:
        bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    return len(doomed)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def bake_petal_glow(obj, base_img):
    """Vertex color R = petal glow. Returns bloom clusters [(centroid_raw, radius_raw, n)]."""
    me = obj.data
    w, h = base_img.size
    px = np.array(base_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    uv = np.zeros(len(me.loops) * 2, dtype=np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    vi = np.zeros(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", vi)
    xs = np.clip((uv[:, 0] % 1.0) * w, 0, w - 1).astype(int)
    ys = np.clip((uv[:, 1] % 1.0) * h, 0, h - 1).astype(int)
    col = px[ys, xs, :3]
    vc = np.zeros((len(me.vertices), 3))
    cnt = np.zeros(len(me.vertices))
    np.add.at(vc, vi, col)
    np.add.at(cnt, vi, 1)
    vc /= np.maximum(cnt, 1)[:, None]
    lum = vc @ np.array([0.2126, 0.7152, 0.0722])
    cool = vc[:, 2] - vc[:, 0]
    co = np.array([v.co[:] for v in me.vertices])

    base = smoothstep(0.50, 0.68, lum) * smoothstep(-0.02, 0.05, cool) * (co[:, 2] > GROUND_Z_RAW)

    # Bloom clustering over position-welded petal verts (connected components of the masked subgraph)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    petal = base > 0.5
    comp_id = -np.ones(len(me.vertices), dtype=np.int64)
    # Weld UV-seam duplicates via rounded position keys so one bloom = one component
    keys = {}
    for i in np.nonzero(petal)[0]:
        k = tuple(np.round(co[i] / 2e-5).astype(np.int64))
        keys.setdefault(k, []).append(i)
    parent = {}

    def find(a):
        while parent.get(a, a) != a:
            parent[a] = parent.get(parent[a], parent[a])
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for group in keys.values():
        for j in group[1:]:
            union(group[0], j)
    for e in bm.edges:
        a, b = e.verts[0].index, e.verts[1].index
        if petal[a] and petal[b]:
            union(a, b)
    bm.free()
    roots = {}
    for i in np.nonzero(petal)[0]:
        r = find(int(i))
        roots.setdefault(r, []).append(int(i))
    blooms = []
    for idxs in roots.values():
        if len(idxs) < 300:
            continue
        pts = co[idxs]
        c = pts.mean(axis=0)
        rad = float(np.percentile(np.linalg.norm(pts - c, axis=1), 90))
        blooms.append((c, rad, len(idxs), idxs))
    blooms.sort(key=lambda b: -b[0][2])

    # Brighter heart: weight by distance to own bloom centre (1.0 core -> 0.62 rim)
    heart = np.full(len(me.vertices), 0.75)
    for c, rad, _, idxs in blooms:
        d = np.linalg.norm(co[idxs] - c, axis=1) / max(rad, 1e-4)
        heart[idxs] = 1.0 - 0.38 * np.clip(d, 0.0, 1.0)
    mask = np.clip(base * heart, 0.0, 1.0).astype(np.float32)

    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    attr = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
    cols = np.zeros((len(me.vertices), 4), dtype=np.float32)
    cols[:, 0] = mask
    cols[:, 3] = 1.0
    attr.data.foreach_set("color", cols.reshape(-1))
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.find("Col")
    lit = int((mask > 0.05).sum())
    print(f"[GLOW] petal verts lit={lit} blooms={len(blooms)} sizes={[b[2] for b in blooms]}", flush=True)
    return [(Vector(b[0].tolist()), b[1], b[2]) for b in blooms], {"lit_verts": lit, "blooms": len(blooms)}


def compute_normalize(obj):
    vs = np.array([v.co[:] for v in obj.data.vertices])
    mn, mx = vs.min(axis=0), vs.max(axis=0)
    scale = TARGET_HEIGHT_M / max(1e-4, mx[2] - mn[2])
    return 0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1]), float(mn[2]), scale


ROT = Matrix.Rotation(math.radians(90.0), 3, "Z")


def raw_to_norm(p, cx, cy, minz, scale):
    return ROT @ Vector(((p[0] - cx) * scale, (p[1] - cy) * scale, (p[2] - minz) * scale))


def apply_normalize(obj, cx, cy, minz, scale):
    me = obj.data
    for v in me.vertices:
        v.co = raw_to_norm(v.co, cx, cy, minz, scale)
    me.update()
    vs = np.array([v.co[:] for v in me.vertices])
    mn, mx = vs.min(axis=0), vs.max(axis=0)
    print(f"[NORM] scale={scale:.4f} min={mn.round(3)} max={mx.round(3)} size={(mx - mn).round(3)}", flush=True)
    return vs, {"min_m": mn.round(4).tolist(), "max_m": mx.round(4).tolist(), "size_m": (mx - mn).round(4).tolist(), "scale": round(scale, 5)}


def ue_cm(p):
    return [round(p.x * 100.0, 1), round(-p.y * 100.0, 1), round(p.z * 100.0, 1)]


def derive_collision(vs):
    """Trunk column + low root mound (UE cm, Y flipped). Branch tips, leaves & blooms stay non-blocking."""
    trunk = vs[(vs[:, 2] > 0.30) & (vs[:, 2] < 1.40)]
    tx0, tx1 = np.percentile(trunk[:, 0], [30, 70])
    ty0, ty1 = np.percentile(trunk[:, 1], [30, 70])
    hx = max(10.0, (tx1 - tx0) * 50.0)
    hy = max(14.0, (ty1 - ty0) * 50.0)
    b1 = ((tx0 + tx1) * 50.0, -(ty0 + ty1) * 50.0, 90.0, hx, hy, 90.0)
    base = vs[vs[:, 2] < 0.12]
    bx0, bx1 = np.percentile(base[:, 0], [12, 88])
    by0, by1 = np.percentile(base[:, 1], [12, 88])
    b2 = ((bx0 + bx1) * 50.0, -(by0 + by1) * 50.0, 6.0, (bx1 - bx0) * 50.0, (by1 - by0) * 50.0, 6.0)
    boxes = [tuple(round(float(x), 1) for x in b) for b in (b1, b2)]
    print(f"[COL] boxes(cx,cy,cz,hx,hy,hz cm)={boxes}", flush=True)
    return boxes


def build_petal_motes(tree_obj, blooms_norm):
    """2 motes per bloom hovering just in front / around it. Vertex color: R=1, G=phase, B=amplitude."""
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(tree_obj, dg)
    rng = random.Random(1219)
    pts = []
    for c, rad, _ in blooms_norm:
        made, tries = 0, 0
        per = 2 if rad > 0.06 else 1
        while made < per and tries < 600:
            tries += 1
            d = Vector((rng.uniform(0.2, 1.0), rng.uniform(-1.0, 1.0), rng.uniform(-0.6, 1.0))).normalized()
            p = c + d * rad * rng.uniform(1.25, 2.1)
            r = rng.uniform(0.008, 0.013)
            loc, _, _, dist = bvh.find_nearest(p)
            if loc is None or dist < r + 0.035:
                continue
            if any((p - q).length < 0.10 for q, _ in pts):
                continue
            pts.append((p, r))
            made += 1
    bm = bmesh.new()
    layer = bm.verts.layers.float_color.new("Col")
    for p, r in pts:
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(p))
        phase, amp = rng.random(), rng.uniform(0.35, 1.0)
        for v in res["verts"]:
            v[layer] = (1.0, phase, amp, 1.0)
    me = bpy.data.meshes.new(MOTES_NAME)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.color_attributes.active_color = me.color_attributes["Col"]
    ob = bpy.data.objects.new(MOTES_NAME, me)
    bpy.context.scene.collection.objects.link(ob)
    print(f"[MOTES] {len(pts)} motes, verts={len(me.vertices)}", flush=True)
    return ob, [ue_cm(p) + [round(r * 100.0, 2)] for p, r in pts]


def build_tree_mat(tex):
    mat = bpy.data.materials.new("M_HM_GRS_GhostRoseTree")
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
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.8
    nt.links.new(sepv.outputs["Red"], mul.inputs[0])
    bsdf.inputs["Emission Color"].default_value = (*CYAN, 1.0)
    nt.links.new(mul.outputs[0], bsdf.inputs["Emission Strength"])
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


def export_fbx(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, global_scale=1.0, apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE",
        use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, path_mode="STRIP", colors_type="LINEAR",
    )
    print(f"[FBX] {path}", flush=True)


def render_preview(light_anchors_m):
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
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.065, 0.08, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=4.0, depth=0.04, location=(0, 0, -0.02))
    flr = bpy.context.active_object
    fm = bpy.data.materials.new("QAFloor")
    fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.06, 0.07, 0.05, 1.0)
    flr.data.materials.append(fm)

    def add_light(kind, name, loc, energy, color, size, tgt=None):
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
    add_light("AREA", "Moon", (3.5, -3.0, 4.5), 140, (0.70, 0.80, 1.0), 3.0, (0, 0, 1.2))
    add_light("AREA", "Rim", (-4.0, 1.0, 3.2), 80, (0.75, 0.85, 1.0), 2.5, (0, 0, 1.2))
    for i, a in enumerate(light_anchors_m):
        add_light("POINT", f"Bloom{i}", a, 30, CYAN, 0.15)

    cd = bpy.data.cameras.new("Cam")
    co = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(co)
    scene.camera = co

    def snap(loc, tgt, fname, lens):
        cd.lens = lens
        co.location = Vector(loc)
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / fname)
        bpy.ops.render.render(write_still=True)
        print(f"[QA] {fname}", flush=True)

    snap((5.2, -1.4, 1.5), (0.0, 0.0, 1.2), "QA_01_Front34_Dusk.png", 45.0)
    snap((1.6, -0.3, 1.75), (0.0, 0.0, 1.6), "QA_02_Bloom_Macro.png", 45.0)
    snap((-4.8, 1.6, 1.6), (0.0, 0.0, 1.2), "QA_03_Back34.png", 45.0)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(meshes) == 1, f"Expected 1 mesh, got {len(meshes)}"
    obj = meshes[0]
    obj.name = obj.data.name = TREE_NAME
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    base_img = bpy.data.images["texture_0"]
    tex = extract_textures()

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    purged = purge_micro_shells(bm, 4)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    print(f"[CLEAN] purged micro-shell verts={purged}", flush=True)

    blooms_raw, glow_stats = bake_petal_glow(obj, base_img)
    cx, cy, minz, scale = compute_normalize(obj)
    vs, bounds = apply_normalize(obj, cx, cy, minz, scale)
    boxes = derive_collision(vs)
    blooms = [(raw_to_norm(c, cx, cy, minz, scale), r * scale, n) for c, r, n in blooms_raw]

    # Two cyan bloom lights: mean of upper / lower bloom halves, pushed 14 cm toward the viewer (+X)
    zs = sorted(b[0].z for b in blooms)
    split = zs[len(zs) // 2] if zs else 1.2
    upper = [b[0] for b in blooms if b[0].z >= split] or [Vector((0, 0, 1.8))]
    lower = [b[0] for b in blooms if b[0].z < split] or [Vector((0, 0, 1.0))]
    anchors = []
    for grp in (upper, lower):
        m = sum(grp, Vector()) / len(grp)
        anchors.append(m + Vector((0.14, 0.0, 0.0)))
    print(f"[ANCHOR] bloom lights (UE cm) = {[ue_cm(a) for a in anchors]} blooms={[ue_cm(b[0]) + [round(b[1]*100,1)] for b in blooms]}", flush=True)

    obj.data.materials.clear()
    obj.data.materials.append(build_tree_mat(tex))
    motes, mote_pts = build_petal_motes(obj, blooms)
    motes.data.materials.append(build_mote_mat())

    tree_fbx = EXP_DIR / f"{TREE_NAME}.fbx"
    motes_fbx = EXP_DIR / f"{MOTES_NAME}.fbx"
    export_fbx(obj, tree_fbx)
    export_fbx(motes, motes_fbx)
    blend_path = SRC_ROOT / "GhostRose_Master_V1.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    manifest = {
        "event_id": "ghostRose",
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
        "bloom_light_anchors_cm": [ue_cm(a) for a in anchors],
        "blooms_cm": [ue_cm(b[0]) + [round(b[1] * 100.0, 1)] for b in blooms],
        "petal_motes_cm": mote_pts,
        "verts": len(obj.data.vertices),
        "tris": sum(len(p.vertices) - 2 for p in obj.data.polygons),
    }
    (PROD_DIR / "ue_export_manifest_v1.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MANIFEST] tris={manifest['tris']} bounds={bounds}", flush=True)
    render_preview(anchors)
    print("GHOST_ROSE_BLENDER_ALL_OK", flush=True)


if __name__ == "__main__":
    main()
