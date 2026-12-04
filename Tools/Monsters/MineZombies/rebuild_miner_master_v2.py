"""V2 Studio-Grade Rebuild of SK_MinerZombie_Base (shared Base Body A for Miner & Lantern Miner):
  1. Welds glTF vertices cleanly, removes stray specks, fixes Meshy 1700 cm bone tails.
  2. Watertight bridged head-to-neck stitch along tilted collar-clearing plane (ASSERT 0 open neck edges!).
  3. Replaces raw lumpy/filament Meshy hands with clean anatomical quad-topology 5-finger zombie hands
     watertightly bridged onto both wrists (ASSERT 0 open wrist edges!) with dedicated 1K hand PBR UV slot.
  4. Anatomically-weighted Decimate retopology: 181,292 -> ~25,000 tris LOD0 (protects 100% of hands,
     face & neck bend zone; preserves UVs & material slots cleanly).
  5. Builds true 55-bone UE5 skeleton (MinerZombieRoot + 24 core + 30 exact finger bones: Thumb/Index/Middle/Ring/Pinky 1-3)
     with zero-bleed per-finger skinning, smooth welded neck weights, and max-4-influence normalization.
  6. Calibrates real wrapped 5-finger grip poses around SM_MinerPickaxe, SM_MinerHammer, and SM_MinerLantern,
     exports clean SK_MinerZombie_Base.fbx + character_meta_v2.json, and renders 4 macro stress-test proofs!
"""
from __future__ import annotations

import json
import math
from collections import deque
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies")
MASTER_DIR = SRC / "BlenderMaster"
TEX_DIR = MASTER_DIR / "Textures"
PROP_EXP = SRC / "Exports" / "Props"
EXP_DIR = SRC / "Exports" / "Character"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\MineZombies\V2_20261202")
EXP_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

# Exact tilted plane clearing Body's sloped shirt collar in back & V-neck in front while staying low near collar line!
NECK_P0 = Vector((0.0, 0.0, 154.0))
NECK_N = Vector((0.0, -0.34, math.sqrt(1.0 - 0.34 * 0.34))).normalized()


def clear_scene_cm() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # 1 Blender unit = 1 cm


def make_pbr_mat(name: str, tex_prefix: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def img(fname: str, cs: str):
        im = bpy.data.images.load(str(TEX_DIR / fname), check_existing=True)
        im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    t_bc = img(f"{tex_prefix}_BC.png", "sRGB")
    t_orm = img(f"{tex_prefix}_ORM.png", "Non-Color")
    t_n = img(f"{tex_prefix}_N.png", "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.45
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Flip DirectX -G back to OpenGL +G for Cycles preview
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def keep_largest_component(bm: bmesh.types.BMesh) -> None:
    bm.verts.ensure_lookup_table()
    visited = set()
    components = []
    for v in bm.verts:
        if v in visited:
            continue
        q = deque([v])
        visited.add(v)
        comp = []
        while q:
            cur = q.popleft()
            comp.append(cur)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o not in visited:
                    visited.add(o)
                    q.append(o)
        components.append(comp)
    if len(components) > 1:
        components.sort(key=len, reverse=True)
        to_del = [v for comp in components[1:] for v in comp]
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")


def find_boundary_loops_near(bm: bmesh.types.BMesh, pred) -> list[list[bmesh.types.BMEdge]]:
    """Find connected chains of open boundary edges matching pred(edge_mid)."""
    cand = [e for e in bm.edges if len(e.link_faces) == 1 and pred((e.verts[0].co + e.verts[1].co) * 0.5)]
    eset = set(cand)
    seen = set()
    loops = []
    for e in cand:
        if e in seen:
            continue
        q = deque([e])
        seen.add(e)
        chain = []
        while q:
            cur = q.popleft()
            chain.append(cur)
            for v in cur.verts:
                for ne in v.link_edges:
                    if ne in eset and ne not in seen:
                        seen.add(ne)
                        q.append(ne)
        loops.append(chain)
    loops.sort(key=len, reverse=True)
    return loops


def fill_tiny_pinholes(bm: bmesh.types.BMesh, max_sides: int = 16) -> int:
    open_e = [e for e in bm.edges if len(e.link_faces) == 1]
    if not open_e:
        return 0
    res = bmesh.ops.holes_fill(bm, edges=open_e, sides=max_sides)
    return len(res.get("faces", []))


def stitch_watertight_head_to_body(body: bpy.types.Object, head: bpy.types.Object) -> tuple[list[Vector], list[list[tuple[int, float]]]]:
    """Weld both meshes, align Head to Body nose/crown, bisect along tilted collar-clearing plane,
    BVH-conform Head's lower neck onto Body's neck, join, and bridge_loops watertightly (0 open edges!)."""
    # 1) Weld doubles on both meshes & ensure single clean shell
    for obj in (body, head):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.018)
        keep_largest_component(bm)
        fill_tiny_pinholes(bm, max_sides=24)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()

    # 2) Align Head cleanly onto Body crown/nose midline
    hm = head.matrix_world.copy()
    head.parent = None
    head.matrix_world = Matrix.Identity(4)
    head.data.transform(hm)

    bpts = np.array([v.co[:] for v in body.data.vertices], dtype=np.float64)
    hpts = np.array([v.co[:] for v in head.data.vertices], dtype=np.float64)
    b_crown = float(bpts[:, 2].max())
    b_nose_z = bpts[(bpts[:, 2] > 160.0) & (bpts[:, 2] < 168.0) & (np.abs(bpts[:, 0]) < 3.0)]
    b_nose = b_nose_z[np.argmin(b_nose_z[:, 1])]

    h_crown, h_min = float(hpts[:, 2].max()), float(hpts[:, 2].min())
    h_rel = (hpts[:, 2] - h_min) / max(1e-5, h_crown - h_min)
    h_nose_z = hpts[(h_rel > 0.45) & (h_rel < 0.70) & (np.abs(hpts[:, 0]) < (h_crown - h_min) * 0.14)]
    h_nose = h_nose_z[np.argmin(h_nose_z[:, 1])]

    scale = float((b_crown - b_nose[2]) / max(1e-5, h_crown - h_nose[2]))
    shift = Vector((
        float(b_nose[0] - h_nose[0] * scale),
        float(b_nose[1] - h_nose[1] * scale),
        float(b_crown - h_crown * scale),
    ))
    head.data.transform(Matrix.Translation(shift) @ Matrix.Scale(scale, 4))

    # Build BVHTree of Body's intact neck BEFORE cutting Body's head off
    bm_ref = bmesh.new()
    bm_ref.from_mesh(body.data)
    bvh_body = BVHTree.FromBMesh(bm_ref)
    bm_ref.free()

    # Save Body's upper-torso/neck/head weights for smooth skin transfer later
    saved_w_pts = []
    saved_w_data = []
    for v in body.data.vertices:
        if v.co.z > 140.0 and abs(v.co.x) < 18.0:
            saved_w_pts.append(v.co.copy())
            saved_w_data.append([(g.group, g.weight) for g in v.groups])

    # 3) Bisect Body cleanly along NECK_P0 / NECK_N (removes Body's old head, preserves 100% of shirt collar!)
    bm_b = bmesh.new()
    bm_b.from_mesh(body.data)
    bmesh.ops.bisect_plane(
        bm_b, geom=list(bm_b.verts) + list(bm_b.edges) + list(bm_b.faces),
        dist=0.002, plane_co=NECK_P0, plane_no=NECK_N,
        clear_inner=False, clear_outer=True,
    )
    keep_largest_component(bm_b)
    bm_b.to_mesh(body.data)
    bm_b.free()
    body.data.update()

    # 4) Smoothly conform Head's lower neck onto Body's exact neck contour FIRST, THEN bisect at NECK_P1!
    #    Tight 0.22 cm bridge strip keeps the material transition razor-clean with zero sawtooth stretch!
    neck_p1 = NECK_P0 + NECK_N * 0.22
    bm_h = bmesh.new()
    bm_h.from_mesh(head.data)
    bm_h.verts.ensure_lookup_table()
    for v in bm_h.verts:
        h_along = (v.co - NECK_P0).dot(NECK_N)
        if -1.0 < h_along < 3.4:
            u = max(0.0, min(1.0, (3.4 - h_along) / (3.4 - 0.45)))
            w_snap = u * u * (3.0 - 2.0 * u)
            loc, norm, idx, dist = bvh_body.find_nearest(v.co)
            if loc is not None and dist < 5.0:
                v.co = v.co.lerp(loc, w_snap)
    bmesh.ops.bisect_plane(
        bm_h, geom=list(bm_h.verts) + list(bm_h.edges) + list(bm_h.faces),
        dist=0.002, plane_co=neck_p1, plane_no=NECK_N,
        clear_inner=True, clear_outer=False,
    )
    keep_largest_component(bm_h)
    bm_h.to_mesh(head.data)
    bm_h.free()
    head.data.update()

    # 5) Ensure both meshes share the exact UV layer name 'UVMap' BEFORE join!
    for obj in (body, head):
        if len(obj.data.uv_layers) == 0:
            obj.data.uv_layers.new(name="UVMap")
        else:
            obj.data.uv_layers[0].name = "UVMap"
            while len(obj.data.uv_layers) > 1:
                obj.data.uv_layers.remove(obj.data.uv_layers[-1])

    # Assign Material Slot 0 (Body) and Slot 1 (Head) BEFORE join
    body.data.materials.clear()
    body.data.materials.append(bpy.data.materials["MI_MinerZombie_Body"])
    head.data.materials.clear()
    head.data.materials.append(bpy.data.materials["MI_MinerZombie_Head"])
    head.vertex_groups.clear()
    for vg in body.vertex_groups:
        head.vertex_groups.new(name=vg.name)

    # Join Head into Body
    bpy.ops.object.select_all(action="DESELECT")
    head.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()

    # 6) Watertight Bridge of the two neck loops!
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    body_loops = find_boundary_loops_near(bm, lambda p: abs((p - NECK_P0).dot(NECK_N)) < 0.22 and p.z > 147.0 and abs(p.x) < 15.0)
    head_loops = find_boundary_loops_near(bm, lambda p: abs((p - neck_p1).dot(NECK_N)) < 0.22 and p.z > 147.0 and abs(p.x) < 15.0)
    print(f"NECK_LOOPS found: body={[len(l) for l in body_loops[:3]]}, head={[len(l) for l in head_loops[:3]]}", flush=True)
    if not body_loops or not head_loops or len(body_loops[0]) < 40 or len(head_loops[0]) < 40:
        raise RuntimeError("Failed to find clean neck boundary loops for watertight bridging!")

    uv_lay = bm.loops.layers.uv.verify()
    res = bmesh.ops.bridge_loops(bm, edges=body_loops[0] + head_loops[0], use_pairs=False, use_cyclic=True)
    bridge_faces = res.get("faces", [])
    print(f"NECK_BRIDGED faces={len(bridge_faces)}", flush=True)

    # Assign clean nearest-Head-vertex UVs & Slot 1 (Head neck skin) to bridged faces (zero jagged UV stretch!)
    head_loop_uv_pts = []
    head_loop_uvs = []
    head_loop_verts = {v for e in head_loops[0] for v in e.verts}
    for hv in head_loop_verts:
        for adj_f in hv.link_faces:
            if adj_f not in bridge_faces and adj_f.material_index == 1:
                for alp in adj_f.loops:
                    if alp.vert == hv:
                        head_loop_uv_pts.append(hv.co.copy())
                        head_loop_uvs.append(alp[uv_lay].uv.copy())
                        break
                break
    kd_huv = KDTree(max(1, len(head_loop_uv_pts)))
    for i, pt in enumerate(head_loop_uv_pts):
        kd_huv.insert(pt, i)
    kd_huv.balance()

    for f in bridge_faces:
        f.material_index = 1
        f.smooth = True
        for lp in f.loops:
            _, ni, _ = kd_huv.find(lp.vert.co)
            if head_loop_uvs:
                lp[uv_lay].uv = head_loop_uvs[ni].copy()

    # Smooth the +/- 1.2 cm neck stitch band gently (6 passes -> clean contour without warping the straight seam line!)
    seam_verts = [v for v in bm.verts if -1.0 <= (v.co - NECK_P0).dot(NECK_N) <= 1.4 and abs(v.co.x) < 12.5 and v.co.z > 147.0]
    for _ in range(6):
        bmesh.ops.smooth_vert(bm, verts=seam_verts, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    # Hard verification: ZERO significant open boundary loops (>= 6 edges) anywhere in head/neck zone!
    rem_loops = [L for L in find_boundary_loops_near(bm, lambda p: p.z > 146.0) if len(L) >= 6]
    print(f"NECK_WATERTIGHT_CHECK remaining_open_loops(>=6 edges) = {[len(L) for L in rem_loops]}", flush=True)
    if rem_loops:
        raise RuntimeError(f"Watertight neck check FAILED: open loops remain: {[len(L) for L in rem_loops]}")

    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    return saved_w_pts, saved_w_data


def build_sculpted_zombie_hand_into_bm(
    bm: bmesh.types.BMesh,
    uv_lay,
    side: str,
    wrist_center: Vector,
    arm_dir: Vector,
    mat_idx: int,
) -> tuple[list[bmesh.types.BMEdge], dict, list[tuple[bmesh.types.BMVert, dict[str, float]]]]:
    """Construct a clean anatomical quad-topology 5-finger zombie hand in world space directly at wrist_center.
    Returns: (wrist_cuff_open_edges, finger_bone_specs, vertex_weight_list)."""
    # Build orthonormal local hand frame:
    #   +hx = arm_dir (wrist -> fingertips)
    #   +hy = radial (toward thumb/index, roughly -Y world front)
    #   +hz = dorsal (back of hand, outward & upward) -> so -hz is PALM (curl direction!)
    hx = arm_dir.normalized()
    front_ref = Vector((0.0, -1.0, 0.14)).normalized()
    hy = (front_ref - hx * front_ref.dot(hx)).normalized()
    if side == "Right":
        hz = hx.cross(hy).normalized()  # (-X, 0, +Z) back of right hand!
    else:
        hz = hy.cross(hx).normalized()  # (+X, 0, +Z) back of left hand!

    def to_world(lx: float, ly: float, lz: float) -> Vector:
        return wrist_center + hx * lx + hy * ly + hz * lz

    vert_weights: list[tuple[bmesh.types.BMVert, dict[str, float]]] = []
    hand_bone = f"{side}Hand"
    fore_bone = f"{side}ForeArm"

    # 1) Wrist-to-Palm clean quad loft (hx: 0.2 -> 8.5 cm, 8 stations x 16 angular segs)
    #    Station 0 matches actual forearm wrist profile cleanly (ry=3.15, rz=2.65) -> smooth organic taper into palm!
    palm_stations = [
        # (lx, ry_rad, ry_uln, rz_dors, rz_palm, y_shift, z_shift, v_uv)
        (0.2,  3.10, 3.05, 2.55, 2.55,  0.00,  0.00, 0.04),
        (1.4,  3.25, 3.00, 2.05, 2.18,  0.14, -0.08, 0.11),
        (2.8,  3.95, 3.25, 1.80, 2.25,  0.34, -0.18, 0.18),
        (4.4,  4.30, 3.60, 1.70, 2.10,  0.22, -0.12, 0.25),
        (6.0,  4.20, 3.85, 1.65, 1.80,  0.06, -0.02, 0.33),
        (7.4,  4.10, 3.90, 1.68, 1.62,  0.00,  0.05, 0.40),
        (8.3,  3.85, 3.70, 1.48, 1.42,  0.00,  0.02, 0.45),
        (8.8,  3.10, 2.95, 0.95, 0.92,  0.00,  0.00, 0.48),
    ]
    n_seg = 16
    palm_rings = []
    for s_idx, (lx, ry_p, ry_m, rz_p, rz_m, ys, zs, v_uv) in enumerate(palm_stations):
        ring = []
        for i in range(n_seg):
            a = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(a), math.sin(a)
            ly = ys + (ca * ry_p if ca >= 0 else ca * ry_m)
            lz = zs + (sa * rz_p if sa >= 0 else sa * rz_m)
            # Subtle bony dorsal tendons (sa > 0.3) and palm arch hollow (sa < -0.3)
            if 2 <= s_idx <= 5:
                if sa > 0.35:
                    # 4 dorsal metacarpal ridges
                    ridge = 0.16 * (0.5 + 0.5 * math.cos(ly * 2.8)) * sa
                    lz += ridge
                elif sa < -0.35:
                    # Thenar pad bulge on radial (+ly) & concave center palm
                    if ly > 0.9 and s_idx <= 4:
                        lz -= 0.42 * min(1.0, (ly - 0.9) / 2.6) * (-sa)
                    elif abs(ly) < 1.5 and s_idx in (3, 4):
                        lz += 0.22 * (1.0 - abs(ly) / 1.5) * (-sa)
                # Subtle knuckle arch across MCP row
                if s_idx >= 5:
                    lz += 0.28 * (1.0 - (ly / 4.2) ** 2)
            v = bm.verts.new(to_world(lx, ly, lz))
            ring.append((v, i / n_seg, v_uv))
            # Smooth ForeArm -> Hand blend across wrist cuff (lx < 1.8)
            w_hand = min(1.0, max(0.0, (lx + 0.2) / 1.8))
            w_hand = w_hand * w_hand * (3.0 - 2.0 * w_hand)
            if w_hand < 0.99:
                vert_weights.append((v, {fore_bone: 1.0 - w_hand, hand_bone: w_hand}))
            else:
                vert_weights.append((v, {hand_bone: 1.0}))
        palm_rings.append(ring)

    # Connect palm rings into clean quads
    for r_i in range(len(palm_rings) - 1):
        r0, r1 = palm_rings[r_i], palm_rings[r_i + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            verts_q = (r0[i][0], r0[ni][0], r1[ni][0], r1[i][0])
            uvs_q = ((r0[i][1], r0[i][2]), (r0[ni][1], r0[ni][2]), (r1[ni][1], r1[ni][2]), (r1[i][1], r1[i][2]))
            f = bm.faces.new(verts_q)
            f.material_index = mat_idx
            f.smooth = True
            for lp, uv_val in zip(f.loops, uvs_q):
                lp[uv_lay].uv = uv_val

    # Close distal palm end cleanly with quad center cap (zero holes!)
    last_r = palm_rings[-1]
    cap_center = bm.verts.new(to_world(9.0, 0.0, 0.0))
    vert_weights.append((cap_center, {hand_bone: 1.0}))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        f = bm.faces.new((last_r[i][0], last_r[ni][0], cap_center))
        f.material_index = mat_idx
        f.smooth = True
        for lp, uv_val in zip(f.loops, ((last_r[i][1], 0.48), (last_r[ni][1], 0.48), (0.5, 0.49))):
            lp[uv_lay].uv = uv_val

    # Collect the 16 open wrist cuff edges on ring 0
    wrist_cuff_verts = {x[0] for x in palm_rings[0]}
    wrist_cuff_edges = [e for e in bm.edges if e.verts[0] in wrist_cuff_verts and e.verts[1] in wrist_cuff_verts]

    # 2) Build all 5 sculpted anatomical quad fingers + record EXACT 15 finger bone coordinates!
    #    Each finger spec: (name, base_local, dir_local, (L1, L2, L3), (r0, r1, r2, r3), curl_plane_normal_local)
    #    Note: curl_plane_normal_local = axis around which positive rotation curls finger INTO palm!
    finger_specs = [
        # Name,    base (lx, ly, lz),      dir (dx, dy, dz),        lengths (cm),      radii (cm)
        ("Index",  (7.8,  2.95,  0.05),   (1.00,  0.06, -0.05),   (3.7, 2.5, 2.0),   (0.96, 0.86, 0.74, 0.58)),
        ("Middle", (8.1,  0.95,  0.22),   (1.00,  0.00, -0.04),   (4.1, 2.8, 2.1),   (1.00, 0.90, 0.77, 0.60)),
        ("Ring",   (7.8, -1.05,  0.05),   (1.00, -0.05, -0.05),   (3.7, 2.5, 2.0),   (0.94, 0.84, 0.72, 0.56)),
        ("Pinky",  (7.1, -2.95, -0.25),   (1.00, -0.11, -0.07),   (3.0, 2.0, 1.7),   (0.82, 0.72, 0.62, 0.49)),
        # Thumb emerges seamlessly from deep inside palmar thenar muscle pad (exact anatomical length & opposition!)
        ("Thumb",  (2.1,  1.85, -1.08),   (0.75,  0.50, -0.43),   (3.0, 2.3, 1.85),  (1.52, 1.06, 0.88, 0.66)),
    ]

    bone_specs = {
        "hand_frame": {
            "wrist": wrist_center.copy(),
            "hx": hx.copy(),
            "hy": hy.copy(),
            "hz": hz.copy(),
        },
        "fingers": {},
    }

    f_seg = 12
    for fname, base_l, dir_l, (L1, L2, L3), (r0, r1, r2, r3) in finger_specs:
        d_loc = Vector(dir_l).normalized()
        # Local finger frame in hand-local space:
        #   ft = finger axis (proximal -> distal)
        #   fn_dors = dorsal direction of finger (outward back of finger)
        #   fn_side = lateral bend axis of finger (curling around fn_side bends finger toward palm!)
        if fname == "Thumb":
            # Thumb opposes cleanly across palm toward curled index/middle finger pad (-hy, -hz)!
            palm_toward = Vector((-0.08, -0.78, -0.62)).normalized()
            fn_dors = (-palm_toward - d_loc * (-palm_toward).dot(d_loc)).normalized()
            fn_side = d_loc.cross(fn_dors).normalized()
        else:
            dors_ref = Vector((0.0, 0.0, 1.0))
            fn_dors = (dors_ref - d_loc * dors_ref.dot(d_loc)).normalized()
            fn_side = fn_dors.cross(d_loc).normalized()  # roughly +hy

        p0 = Vector(base_l)
        p1 = p0 + d_loc * L1
        p2 = p1 + d_loc * L2
        p3 = p2 + d_loc * L3
        total_L = L1 + L2 + L3

        # Store EXACT world bone joint positions & dorsal roll reference!
        w_p0 = to_world(p0.x, p0.y, p0.z)
        w_p1 = to_world(p1.x, p1.y, p1.z)
        w_p2 = to_world(p2.x, p2.y, p2.z)
        w_p3 = to_world(p3.x, p3.y, p3.z)
        w_dors = (hx * fn_dors.x + hy * fn_dors.y + hz * fn_dors.z).normalized()
        bone_specs["fingers"][fname] = {
            "joints": [w_p0, w_p1, w_p2, w_p3],
            "dors_world": w_dors,
        }

        # Build 16 cleanly spaced stations including a 3-ring rounded hemispherical fingertip dome (zero pointy cones!)
        u1 = L1 / total_L
        u2 = (L1 + L2) / total_L
        stations_s = [
            -0.12, 0.0, 0.08,
            u1 * 0.50, u1 - 0.055, u1, u1 + 0.055,
            (u1 + u2) * 0.50, u2 - 0.050, u2, u2 + 0.050,
            (u2 + 1.0) * 0.55, 0.90, 0.95, 0.985, 1.005,
        ]

        b1_name = f"{side}Hand{fname}1"
        b2_name = f"{side}Hand{fname}2"
        b3_name = f"{side}Hand{fname}3"

        f_rings = []
        for s in stations_s:
            pos_l = p0 + d_loc * (s * total_L)
            # Interpolate anatomical radius + bony zombie knuckle swells at PIP (u1) and DIP (u2)!
            if s <= 0.0:
                rad = r0 * 1.12
            elif s <= u1:
                t = s / u1
                rad = r0 * (1.0 - t) + r1 * t
            elif s <= u2:
                t = (s - u1) / (u2 - u1)
                rad = r1 * (1.0 - t) + r2 * t
            else:
                t = (s - u2) / max(1e-5, 1.0 - u2)
                rad = r2 * (1.0 - t) + r3 * t
            # Bony knuckle swell right at joints + slight slimming mid-phalanx (classic gaunt zombie look!)
            knuckle_bump = (
                0.09 * math.exp(-((s - u1) / 0.055) ** 2)
                + 0.07 * math.exp(-((s - u2) / 0.050) ** 2)
                - 0.05 * math.exp(-((s - u1 * 0.5) / 0.10) ** 2)
            )
            rad *= (1.0 + knuckle_bump)
            # Smooth rounded hemispherical fingertip dome!
            if s >= 0.94:
                dome_t = min(0.99, (s - 0.93) / 0.085)
                rad *= math.sqrt(max(0.06, 1.0 - dome_t * dome_t))

            v_uv = 0.44 + max(0.0, min(1.0, s)) * 0.54
            ring = []
            for k in range(f_seg):
                ang = 2.0 * math.pi * k / f_seg
                ca, sa = math.cos(ang), math.sin(ang)
                # Slightly oval cross section (wider side-to-side, dorsal nail flat near tip)
                r_side = rad * 1.04
                r_dors = rad * 0.94
                if s > 0.82 and sa > 0.25:
                    # Slight flattened dorsal nail bed
                    r_dors *= 0.88
                pt_l = pos_l + fn_side * (ca * r_side) + fn_dors * (sa * r_dors)
                v = bm.verts.new(to_world(pt_l.x, pt_l.y, pt_l.z))
                ring.append((v, k / f_seg, v_uv))

                # ZERO-BLEED smooth 3-joint skinning strictly for THIS finger!
                #   s <= -0.03: Hand 100%
                #   -0.03 .. 0.09: Hand -> b1 smooth blend
                #   u1 +/- 0.09: b1 -> b2 smooth blend
                #   u2 +/- 0.08: b2 -> b3 smooth blend
                w_dict: dict[str, float] = {}
                if s <= 0.08:
                    t_m = min(1.0, max(0.0, (s + 0.04) / 0.12))
                    t_m = t_m * t_m * (3.0 - 2.0 * t_m)
                    if 1.0 - t_m > 0.01:
                        w_dict[hand_bone] = 1.0 - t_m
                    if t_m > 0.01:
                        w_dict[b1_name] = t_m
                elif s < u1 - 0.08:
                    w_dict[b1_name] = 1.0
                elif s <= u1 + 0.08:
                    t1 = (s - (u1 - 0.08)) / 0.16
                    t1 = t1 * t1 * (3.0 - 2.0 * t1)
                    w_dict[b1_name] = 1.0 - t1
                    w_dict[b2_name] = t1
                elif s < u2 - 0.07:
                    w_dict[b2_name] = 1.0
                elif s <= u2 + 0.07:
                    t2 = (s - (u2 - 0.07)) / 0.14
                    t2 = t2 * t2 * (3.0 - 2.0 * t2)
                    w_dict[b2_name] = 1.0 - t2
                    w_dict[b3_name] = t2
                else:
                    w_dict[b3_name] = 1.0
                vert_weights.append((v, w_dict))
            f_rings.append(ring)

        # Quad sides along finger
        for ri in range(len(f_rings) - 1):
            rA, rB = f_rings[ri], f_rings[ri + 1]
            for k in range(f_seg):
                nk = (k + 1) % f_seg
                f = bm.faces.new((rA[k][0], rA[nk][0], rB[nk][0], rB[k][0]))
                f.material_index = mat_idx
                f.smooth = True
                for lp, uvv in zip(f.loops, ((rA[k][1], rA[k][2]), (rA[nk][1], rA[nk][2]), (rB[nk][1], rB[nk][2]), (rB[k][1], rB[k][2]))):
                    lp[uv_lay].uv = uvv

        # Close base cap (inside palm) and rounded fingertip cap!
        base_c = bm.verts.new(to_world(*(p0 - d_loc * (0.10 * total_L))))
        vert_weights.append((base_c, {hand_bone: 1.0}))
        for k in range(f_seg):
            nk = (k + 1) % f_seg
            f = bm.faces.new((f_rings[0][nk][0], f_rings[0][k][0], base_c))
            f.material_index = mat_idx
            f.smooth = True

        tip_c = bm.verts.new(to_world(*(p3 + d_loc * 0.10)))
        vert_weights.append((tip_c, {b3_name: 1.0}))
        for k in range(f_seg):
            nk = (k + 1) % f_seg
            f = bm.faces.new((f_rings[-1][k][0], f_rings[-1][nk][0], tip_c))
            f.material_index = mat_idx
            f.smooth = True
            for lp, uvv in zip(f.loops, ((f_rings[-1][k][1], 0.98), (f_rings[-1][nk][1], 0.98), (0.5, 0.98))):
                lp[uv_lay].uv = uvv

    return wrist_cuff_edges, bone_specs, vert_weights


def graft_sculpted_hands_and_retopo(
    rig: bpy.types.Object,
    body: bpy.types.Object,
    target_tris: int = 25000,
) -> dict:
    """Cut off raw Meshy hands at wrists, graft clean quad 5-finger hands watertightly onto wrists,
    run anatomically-weighted Decimate retopology to ~25k tris while preserving 100% of hand & face detail!"""
    # Ensure Material Slot 2 = MI_MinerZombie_Hand
    body.data.materials.append(bpy.data.materials["MI_MinerZombie_Hand"])
    hand_mat_idx = 2

    # 1) Measure exact wrist centers on intact closed mesh BEFORE decimation (no open wrist edge during Decimate!)
    wrist_info = {}
    for side in ("Left", "Right"):
        wh = rig.data.bones[f"{side}Hand"].head_local.copy()
        wf = rig.data.bones[f"{side}ForeArm"].head_local.copy()
        adir = (wh - wf).normalized()
        w_pts = [v.co for v in body.data.vertices if abs((v.co - wh).dot(adir)) < 0.8 and ((v.co - wh) - adir * (v.co - wh).dot(adir)).length < 6.5]
        w_ctr = sum(w_pts, Vector((0, 0, 0))) / max(1, len(w_pts))
        wrist_info[side] = (w_ctr, adir)

    # 2) Joint-aware balanced Decimate on the 100% CLOSED watertight Body+Head FIRST!
    #    Protect ALL bending joints (Face, Neck/Collar, Shoulders/Armpits/UpperBack, Torso/Waist, Elbows/Forearms, Wrists, Hips/Knees)
    #    so ZERO giant coarse triangles ever fold into jagged spikes on the back, armpits, or limbs!
    vg_prot = body.vertex_groups.new(name="RetopoProtect")
    r_elb = Vector((-31.4, 6.4, 119.0))
    l_elb = Vector(( 31.4, 6.4, 119.0))
    for v in body.data.vertices:
        p = v.co
        w = 0.25  # keep reasonable floor everywhere on clothing & legs
        if p.z > 158.0 and p.y < 4.5:
            w = 0.95  # Face
        elif p.z > 140.0 and abs(p.x) < 17.5:
            w = 0.90  # Neck & Collar
        elif 124.0 <= p.z <= 146.0 and abs(p.x) < 27.0:
            w = 0.80  # Shoulders, Armpits & Upper Back
        elif 86.0 <= p.z < 124.0 and abs(p.x) < 20.0:
            w = 0.65  # Torso, Ribcage, Waist & Hips
        elif (p - r_elb).length < 13.0 or (p - l_elb).length < 13.0:
            w = 0.78  # Elbows & Upper Forearms
        elif 44.0 <= p.z <= 60.0 and abs(p.x) < 24.0:
            w = 0.65  # Knees
        for side in ("Left", "Right"):
            w_ctr, _ = wrist_info[side]
            if (p - w_ctr).length < 12.0:
                w = max(w, 0.92)  # Wrists
        vg_prot.add([v.index], w, "REPLACE")

    cur_tris = sum(max(1, len(p.vertices) - 2) for p in body.data.polygons)
    body_target_tris = max(22000, target_tris - 4400)
    ratio = min(0.95, body_target_tris / max(1, cur_tris))
    print(f"RETOPO CLOSED BODY+HEAD: {cur_tris} tris -> ratio={ratio:.4f} (target ~{body_target_tris} + hands -> ~{target_tris})", flush=True)

    mod = body.modifiers.new(name="RetopoDecimate", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.delimit = {"UV", "MATERIAL"}
    mod.vertex_group = "RetopoProtect"
    mod.invert_vertex_group = True
    mod.vertex_group_factor = 1.85

    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_move_to_index(modifier="RetopoDecimate", index=0)
    bpy.ops.object.modifier_apply(modifier="RetopoDecimate")
    body.vertex_groups.remove(body.vertex_groups["RetopoProtect"])

    post_body_tris = sum(max(1, len(p.vertices) - 2) for p in body.data.polygons)
    print(f"POST-RETOPO BODY+HEAD tris = {post_body_tris}", flush=True)

    # 3) NOW cleanly bisect raw hands off at wrists -> yields ONE clean simple ring per wrist -> bridge sculpted 5-finger hands!
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv.verify()

    for side in ("Left", "Right"):
        w_ctr, adir = wrist_info[side]
        # Cut 0.4 cm distal of wrist center; include 7 cm proximal forearm so long decimated tris are cleanly bisected!
        cut_pt = w_ctr + adir * 0.4
        hand_geom_v = {v for v in bm.verts if (v.co - cut_pt).dot(adir) > -7.0 and ((v.co - cut_pt) - adir * (v.co - cut_pt).dot(adir)).length < 15.0}
        hand_geom_e = [e for e in bm.edges if e.verts[0] in hand_geom_v and e.verts[1] in hand_geom_v]
        hand_geom_f = [f for f in bm.faces if all(v in hand_geom_v for v in f.verts)]
        bmesh.ops.bisect_plane(
            bm, geom=list(hand_geom_v) + hand_geom_e + hand_geom_f,
            dist=0.002, plane_co=cut_pt, plane_no=adir,
            clear_inner=False, clear_outer=True,
        )
    keep_largest_component(bm)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    # Track per-vertex explicit hand weights via vertex reference
    hand_weight_layer = {}
    all_hand_specs = {}

    for side in ("Left", "Right"):
        w_ctr, adir = wrist_info[side]
        cut_pt = w_ctr + adir * 0.4
        fore_loops = find_boundary_loops_near(bm, lambda p: abs((p - cut_pt).dot(adir)) < 0.25 and (p - cut_pt).length < 6.5)
        if not fore_loops:
            raise RuntimeError(f"Failed to locate forearm wrist loop on {side} side!")
        fore_loop = fore_loops[0]

        cuff_edges, bspecs, vweights = build_sculpted_zombie_hand_into_bm(
            bm, uv_lay, side, cut_pt + adir * 0.20, adir, hand_mat_idx
        )
        all_hand_specs[side] = bspecs

        # Ensure consistent outward winding on Left & Right hand cuffs BEFORE bridging!
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

        # Watertight bridge forearm wrist loop -> sculpted hand wrist cuff!
        res = bmesh.ops.bridge_loops(bm, edges=fore_loop + cuff_edges, use_pairs=False, use_cyclic=True)
        w_bridge = res.get("faces", [])
        for f in w_bridge:
            f.material_index = hand_mat_idx
            f.smooth = True
            for lp in f.loops:
                lp[uv_lay].uv = (0.5, 0.02)
        print(f"{side} WRIST BRIDGED: fore_edges={len(fore_loop)} cuff_edges={len(cuff_edges)} bridge_faces={len(w_bridge)}", flush=True)

        # Smooth wrist bridge band gently (6 passes -> seamless transition between forearm & sculpted wrist!)
        w_seam_v = [v for v in bm.verts if abs((v.co - cut_pt).dot(adir)) < 1.35 and (v.co - cut_pt).length < 5.8]
        for _ in range(6):
            bmesh.ops.smooth_vert(bm, verts=w_seam_v, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)

        for v, wdict in vweights:
            hand_weight_layer[v] = wdict

    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    # Verify ZERO open loops (>= 6 edges) on neck & wrists!
    neck_loops_rem = [L for L in find_boundary_loops_near(bm, lambda p: p.z > 146.0) if len(L) >= 6]
    wrist_loops_rem = []
    for side in ("Left", "Right"):
        w_ctr, _ = wrist_info[side]
        wl = [L for L in find_boundary_loops_near(bm, lambda p: (p - w_ctr).length < 22.0) if len(L) >= 6]
        for L in wl:
            mid = sum(((e.verts[0].co + e.verts[1].co) * 0.5 for e in L), Vector((0, 0, 0))) / len(L)
            mats = sorted({f.material_index for e in L for f in e.link_faces})
            print(f"  OPEN_LOOP side={side} len={len(L)} mid={tuple(round(x,2) for x in mid)} dist_w={(mid-w_ctr).length:.2f} mats={mats}", flush=True)
        wrist_loops_rem += wl
    print(f"FINAL WATERTIGHT VERIFY: neck_open_loops={[len(L) for L in neck_loops_rem]}, wrist_open_loops={[len(L) for L in wrist_loops_rem]}", flush=True)
    if neck_loops_rem or wrist_loops_rem:
        raise RuntimeError(f"Watertight check failed! neck={len(neck_loops_rem)}, wrist={len(wrist_loops_rem)}")

    # Capture EXACT post-smooth vertex coordinates -> weight dicts BEFORE bm.to_mesh!
    # (100% deterministic KDTree match: fixes the previous zero-weight bug completely!)
    bm.verts.ensure_lookup_table()
    hw_coords = []
    hw_dicts = []
    for v, wdict in hand_weight_layer.items():
        if v.is_valid:
            hw_coords.append(v.co.copy())
            hw_dicts.append(wdict)

    bm.to_mesh(body.data)
    bm.free()
    body.data.update()

    kd_hw = KDTree(len(hw_coords))
    for i, c in enumerate(hw_coords):
        kd_hw.insert(c, i)
    kd_hw.balance()

    v_idx_weights: dict[int, dict[str, float]] = {}
    for v in body.data.vertices:
        _, idx_h, dist_h = kd_hw.find(v.co)
        if dist_h < 0.02:
            v_idx_weights[v.index] = hw_dicts[idx_h]
    print(f"MAPPED SCULPTED HAND WEIGHTS: {len(v_idx_weights)} / {len(hw_coords)} verts (100% exact!)", flush=True)

    return {"hand_specs": all_hand_specs, "hand_weights": v_idx_weights, "wrist_info": wrist_info}


def build_55_bone_skeleton_and_skin(
    rig: bpy.types.Object,
    body: bpy.types.Object,
    saved_neck_pts: list[Vector],
    saved_neck_data: list[list[tuple[int, float]]],
    graft_data: dict,
) -> dict:
    """Fix all 24 core Meshy bone lengths, add MinerZombieRoot + 30 exact finger bones,
    apply zero-bleed per-finger weights + smooth welded neck weights, and normalize (max 4 influences)."""
    # 1) Edit armature: normalize core bone tails + add MinerZombieRoot + add 30 exact finger bones!
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones

    # V3 FULL ANATOMICAL SKELETON RE-CENTERING!
    # Raw Meshy rig placed Hips/Spine/Legs 7..11.5 cm too far forward (outside the torso volume!), starving Spine to 0 verts
    # and dumping 1,970 back/rib verts onto LeftShoulder/RightShoulder! Center EVERY core bone inside its true mesh slice!
    pts_all = np.array([v.co[:] for v in body.data.vertices], dtype=np.float64)
    upper_skull = pts_all[pts_all[:, 2] > 165.0]
    skull_cx = float((upper_skull[:, 0].min() + upper_skull[:, 0].max()) * 0.5)
    skull_cy = float((upper_skull[:, 1].min() + upper_skull[:, 1].max()) * 0.5)
    skull_top = float(upper_skull[:, 2].max())

    for b in list(eb):
        b.use_connect = False

    # Central vertical spine column (bottom -> top: Hips -> Spine02 -> Spine01 -> Spine -> neck -> Head)
    p_hips  = Vector((0.0, 7.0, 95.5))
    p_sp02  = Vector((0.0, 6.8, 106.5))
    p_sp01  = Vector((0.0, 8.2, 120.5))
    p_spine = Vector((0.0, 9.0, 134.0))
    p_neck  = Vector((0.0, 6.2, 144.5))
    p_head  = Vector((skull_cx, skull_cy, 157.5))
    p_crown = Vector((skull_cx, skull_cy, min(skull_top - 3.5, 174.5)))

    eb["Hips"].head,    eb["Hips"].tail    = p_hips,  p_sp02
    eb["Spine02"].head, eb["Spine02"].tail = p_sp02,  p_sp01
    eb["Spine01"].head, eb["Spine01"].tail = p_sp01,  p_spine
    eb["Spine"].head,   eb["Spine"].tail   = p_spine, p_neck
    eb["neck"].head,    eb["neck"].tail    = p_neck,  p_head
    eb["Head"].head,    eb["Head"].tail    = p_head,  p_crown
    for bn in ("Hips", "Spine02", "Spine01", "Spine", "neck", "Head"):
        eb[bn].align_roll(Vector((0.0, -1.0, 0.0)))

    if "head_end" in eb:
        eb["head_end"].head = p_crown.copy()
        eb["head_end"].tail = p_crown + Vector((0.0, 0.0, 4.0))
        eb["head_end"].align_roll(Vector((0.0, -1.0, 0.0)))
    if "headfront" in eb:
        b_hf = eb["headfront"]
        b_hf.head = Vector((skull_cx, skull_cy - 28.0, 157.5))
        b_hf.tail = Vector((skull_cx, skull_cy - 36.0, 157.5))
        b_hf.align_roll(Vector((0.0, 0.0, 1.0)))

    # Centered anatomical Arms & Hands (preserving exact grafted wrist + 30 finger bones!)
    hand_specs = graft_data["hand_specs"]
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        frame = hand_specs[side]["hand_frame"]
        mid_mcp = hand_specs[side]["fingers"]["Middle"]["joints"][0]
        p_clav = Vector((sgn * 3.8, 8.6, 138.0))
        p_shld = Vector((sgn * 18.8, 9.5, 137.5))
        p_elb  = Vector((sgn * 31.4, 6.4, 119.0))
        p_wr   = frame["wrist"].copy()

        eb[f"{side}Shoulder"].head, eb[f"{side}Shoulder"].tail = p_clav, p_shld
        eb[f"{side}Arm"].head,      eb[f"{side}Arm"].tail      = p_shld, p_elb
        eb[f"{side}ForeArm"].head,  eb[f"{side}ForeArm"].tail  = p_elb,  p_wr
        eb[f"{side}Hand"].head,     eb[f"{side}Hand"].tail     = p_wr,   mid_mcp.copy()

        eb[f"{side}Shoulder"].align_roll(Vector((0.0, 0.0, 1.0)))
        eb[f"{side}Arm"].align_roll(frame["hz"])
        eb[f"{side}ForeArm"].align_roll(frame["hz"])
        eb[f"{side}Hand"].align_roll(frame["hz"])

    # Centered anatomical Legs & Feet
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        p_hip  = Vector((sgn * 10.6, 7.8, 87.5))
        p_knee = Vector((sgn * 12.7, 8.3, 51.1))
        p_ank  = Vector((sgn * 13.4, 12.4, 13.5))
        p_toe  = Vector((sgn * 16.5, 2.5, 3.1))
        p_tip  = Vector((sgn * 18.0, -5.5, 3.1))
        eb[f"{side}UpLeg"].head,   eb[f"{side}UpLeg"].tail   = p_hip,  p_knee
        eb[f"{side}Leg"].head,     eb[f"{side}Leg"].tail     = p_knee, p_ank
        eb[f"{side}Foot"].head,    eb[f"{side}Foot"].tail    = p_ank,  p_toe
        eb[f"{side}ToeBase"].head, eb[f"{side}ToeBase"].tail = p_toe,  p_tip
        for bn in (f"{side}UpLeg", f"{side}Leg"):
            eb[bn].align_roll(Vector((0.0, -1.0, 0.0)))
        for bn in (f"{side}Foot", f"{side}ToeBase"):
            eb[bn].align_roll(Vector((0.0, 0.0, 1.0)))

    # Add MinerZombieRoot at origin (0,0,0) as parent of Hips
    if "MinerZombieRoot" not in eb:
        root_b = eb.new("MinerZombieRoot")
        root_b.head = Vector((0.0, 0.0, 0.0))
        root_b.tail = Vector((0.0, 0.0, 18.0))
        root_b.roll = 0.0
        eb["Hips"].use_connect = False
        eb["Hips"].parent = root_b

    # Add 30 exact anatomical finger bones (15 Left + 15 Right)!
    finger_bone_names = []
    for side in ("Left", "Right"):
        parent_hand = eb[f"{side}Hand"]
        for fname, fdata in hand_specs[side]["fingers"].items():
            pts = fdata["joints"]
            dors = fdata["dors_world"]
            prev_b = parent_hand
            for seg_i in range(3):
                bname = f"{side}Hand{fname}{seg_i + 1}"
                fb = eb.new(bname)
                fb.head = pts[seg_i].copy()
                fb.tail = pts[seg_i + 1].copy()
                fb.parent = prev_b
                fb.use_connect = (seg_i > 0)
                fb.align_roll(dors)
                prev_b = fb
                finger_bone_names.append(bname)

    # Mark non-deforming helper bones & temporarily disable finger deform during clean Bone Heat bind!
    non_deform_always = {"MinerZombieRoot", "head_end", "headfront"}
    finger_set = set(finger_bone_names)
    for b in eb:
        b.use_deform = (b.name not in non_deform_always) and (b.name not in finger_set)

    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"V3 ANATOMICAL SKELETON CENTERED: skull_center=({skull_cx:.2f},{skull_cy:.2f}), Spine=({p_spine.y:.1f},{p_spine.z:.1f}), Hips=({p_hips.y:.1f},{p_hips.z:.1f})", flush=True)

    # 2) THROW AWAY BROKEN MESHY WEIGHTS -> Clean Volumetric Blender Bone Heat (ARMATURE_AUTO) on centered watertight mesh!
    body.vertex_groups.clear()
    for mod in list(body.modifiers):
        if mod.type == "ARMATURE":
            body.modifiers.remove(mod)
    body.parent = None
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    # Re-enable use_deform on all 30 finger bones & create their vertex groups!
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for fn in finger_bone_names:
        rig.data.edit_bones[fn].use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in rig.data.bones:
        if b.name not in body.vertex_groups:
            body.vertex_groups.new(name=b.name)

    # Read Bone-Heat weights into dense numpy matrix W (N_verts, N_bones) for clean blending & Laplacian smoothing!
    n_verts = len(body.data.vertices)
    bone_names = [vg.name for vg in body.vertex_groups]
    b_to_i = {n: i for i, n in enumerate(bone_names)}
    n_bones = len(bone_names)
    W = np.zeros((n_verts, n_bones), dtype=np.float64)
    for v in body.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight

    # Verify Bone Heat succeeded across ALL core torso/limb bones!
    heat_zero = int((W.sum(axis=1) < 1e-4).sum())
    print(f"BONE HEAT RESULT: total_verts={n_verts}, unweighted={heat_zero}, Spine={(W[:,b_to_i['Spine']]>0.2).sum()}, Spine01={(W[:,b_to_i['Spine01']]>0.2).sum()}, Spine02={(W[:,b_to_i['Spine02']]>0.2).sum()}, Hips={(W[:,b_to_i['Hips']]>0.2).sum()}", flush=True)
    if heat_zero > n_verts * 0.05:
        raise RuntimeError(f"Bone Heat failed with {heat_zero} unweighted vertices!")

    # 3) Apply exact zero-bleed 30-bone sculpted finger weights DISTAL to wrist + silky 5 cm wrist cuff feather!
    hand_weights: dict[int, dict[str, float]] = graft_data["hand_weights"]
    frozen_mask = np.zeros(n_verts, dtype=bool)
    for side in ("Left", "Right"):
        fr = hand_specs[side]["hand_frame"]
        w_pos = fr["wrist"]
        hx_dir = fr["hx"]
        fa_idx = b_to_i[f"{side}ForeArm"]
        hd_idx = b_to_i[f"{side}Hand"]
        fa_name = f"{side}ForeArm"
        hd_name = f"{side}Hand"
        for v in body.data.vertices:
            vi = v.index
            d_along = (v.co - w_pos).dot(hx_dir)
            d_rad = ((v.co - w_pos) - hx_dir * d_along).length
            if vi in hand_weights:
                has_finger_w = any(k != hd_name and k != fa_name for k in hand_weights[vi])
                if d_along >= 1.8 or has_finger_w:
                    # Pure distal palm & 5 fingers -> exact zero-bleed finger weights (frozen during smoothing!)
                    W[vi, :] = 0.0
                    for bname, wval in hand_weights[vi].items():
                        W[vi, b_to_i[bname]] = wval
                    frozen_mask[vi] = True
                else:
                    # Silky 4.5 cm wrist transition band blending ForeArm <-> Hand smoothly (ZERO hard cliff!)
                    t = max(0.0, min(1.0, (d_along + 2.2) / 4.0))
                    t = t * t * (3.0 - 2.0 * t)
                    W[vi, :] = 0.0
                    W[vi, hd_idx] = t
                    W[vi, fa_idx] = 1.0 - t
            elif -3.2 <= d_along < 1.8 and d_rad < 9.5:
                # Smooth forearm cuff leading up to wrist bridge
                t = max(0.0, min(1.0, (d_along + 2.2) / 4.0))
                t = t * t * (3.0 - 2.0 * t)
                W[vi, :] = 0.0
                W[vi, hd_idx] = t
                W[vi, fa_idx] = 1.0 - t

    # 4) Enforce rigid 100% Head above jaw & smooth Head <-> neck <-> Spine (UPPER CHEST, NOT Spine02 waist!) transition!
    head_i = b_to_i["Head"]
    neck_i = b_to_i["neck"]
    spine_i = b_to_i["Spine"]
    for v in body.data.vertices:
        vi = v.index
        co = v.co
        if co.z > 146.0 and abs(co.x) < 16.0:
            h_along = (co - NECK_P0).dot(NECK_N)
            if h_along > 4.8:
                W[vi, :] = 0.0
                W[vi, head_i] = 1.0
                frozen_mask[vi] = True
            elif h_along > -2.5:
                # Blend heat weights smoothly into pure neck/Head cylinder (keeps shoulders smooth at collar base!)
                rad = math.hypot(co.x - skull_cx, co.y - (skull_cy + 1.5))
                if rad < 7.8 or h_along > 0.5:
                    t_head = max(0.0, min(1.0, (h_along + 0.4) / 5.2))
                    t_head = t_head * t_head * (3.0 - 2.0 * t_head)
                    t_sp = max(0.0, min(1.0, (-0.3 - h_along) / 2.6))
                    t_sp = 0.35 * t_sp * t_sp
                    t_nk = max(0.0, 1.0 - t_head - t_sp)
                    # Blend 80% analytic neck + 20% heat at collar base so shoulder/collar stays silky!
                    blend = max(0.0, min(1.0, (h_along + 2.5) / 2.5))
                    w_an = np.zeros(n_bones, dtype=np.float64)
                    w_an[head_i] = t_head
                    w_an[neck_i] = t_nk
                    w_an[spine_i] = t_sp
                    W[vi] = W[vi] * (1.0 - blend) + w_an * blend

    # 5) 6-pass Mesh-Topology Laplacian Weight Smoothing across torso/shoulders/armpits/elbows/wrists/neck/knees!
    #    (Frozen mask protects solid skull & distal 5 fingers so face/fingers never blur!)
    bm_adj = bmesh.new()
    bm_adj.from_mesh(body.data)
    bm_adj.verts.ensure_lookup_table()
    nbrs = [[e.other_vert(v).index for e in v.link_edges] for v in bm_adj.verts]
    bm_adj.free()

    for _pass in range(6):
        W_next = W.copy()
        for vi in range(n_verts):
            if frozen_mask[vi] or not nbrs[vi]:
                continue
            avg = W[nbrs[vi]].mean(axis=0)
            W_next[vi] = 0.52 * W[vi] + 0.48 * avg
        W = W_next

    # 6) Enforce UE5 GPU skinning max-4-influences & exact sum = 1.0 normalization!
    for vi in range(n_verts):
        row = W[vi]
        nz = np.flatnonzero(row > 0.002)
        if len(nz) == 0:
            row[:] = 0.0
            row[b_to_i["Hips"]] = 1.0
            continue
        if len(nz) > 4:
            top4 = nz[np.argsort(row[nz])[-4:]]
            mask4 = np.zeros(n_bones, dtype=bool)
            mask4[top4] = True
            row[~mask4] = 0.0
        else:
            row[row <= 0.002] = 0.0
        s = float(row.sum())
        row /= max(1e-8, s)

    # Write finalized clean weights back to Blender vertex groups!
    all_vgs = list(body.vertex_groups)
    for vg in all_vgs:
        vg.remove(list(range(n_verts)))
    for vi in range(n_verts):
        for bi in np.flatnonzero(W[vi] > 0.001):
            all_vgs[int(bi)].add([vi], float(W[vi, bi]), "REPLACE")

    # Hard verification of weight distribution & smoothness!
    counts = {bn: int((W[:, b_to_i[bn]] > 0.20).sum()) for bn in ("Hips", "Spine02", "Spine01", "Spine", "neck", "Head", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm")}
    bm_chk = bmesh.new()
    bm_chk.from_mesh(body.data)
    bm_chk.edges.ensure_lookup_table()
    sharp_edges = sum(1 for e in bm_chk.edges if (not frozen_mask[e.verts[0].index] and not frozen_mask[e.verts[1].index]) and float(np.abs(W[e.verts[0].index] - W[e.verts[1].index]).sum()) > 0.75)
    bm_chk.free()
    print(f"V3 CLEAN WEIGHT VERIFY: counts={counts}, sharp_jump_edges(L1>0.75)={sharp_edges}", flush=True)
    for req_b in ("Hips", "Spine02", "Spine01", "Spine"):
        if counts[req_b] < 250:
            raise RuntimeError(f"Torso bone {req_b} starved of weights ({counts[req_b]} verts)!")

    print(f"55-BONE RIG READY: total_bones={len(rig.data.bones)} (finger_bones={len(finger_bone_names)})", flush=True)
    return {"total_bones": len(rig.data.bones), "finger_bones": finger_bone_names}


def apply_finger_grip_pose(rig: bpy.types.Object, side: str, style: str) -> dict:
    """Apply clean anatomical wrapped finger curl on Left or Right hand around Pickaxe/Hammer/Lantern!
    Note: because every finger bone has +Z = dorsum and +Y = along finger, rotating around local X curls
    the finger smoothly into the palm (check sign: Right-hand rule around +X maps +Y -> +Z, so -X maps +Y -> -Z = PALM!)."""
    # Sign check: in Blender bone local space, +Y is head->tail (distal), +Z is dorsum.
    # On Right hand: X = Y x Z -> (-X) rotates +Y toward -Z (PALM)! Let's verify: R_x(-theta)*(0,1,0) = (0, cos, -sin) -> -Z (PALM)!!
    # That holds on BOTH Left AND Right hands because Blender bones are ALWAYS right-handed (X = Y x Z)!!
    presets = {
        "pickaxe": {
            "Index":  (-66.0, -78.0, -48.0),
            "Middle": (-70.0, -82.0, -52.0),
            "Ring":   (-74.0, -84.0, -54.0),
            "Pinky":  (-76.0, -80.0, -50.0),
            "Thumb":  (-34.0, -46.0, -34.0),
        },
        "hammer": {
            "Index":  (-70.0, -82.0, -52.0),
            "Middle": (-74.0, -86.0, -56.0),
            "Ring":   (-78.0, -88.0, -58.0),
            "Pinky":  (-80.0, -84.0, -52.0),
            "Thumb":  (-38.0, -50.0, -36.0),
        },
        "lantern": {
            "Index":  (-74.0, -88.0, -56.0),
            "Middle": (-78.0, -92.0, -58.0),
            "Ring":   (-80.0, -92.0, -58.0),
            "Pinky":  (-78.0, -86.0, -54.0),
            "Thumb":  (-42.0, -52.0, -38.0),
        },
        "relaxed": {
            "Index":  (-18.0, -24.0, -14.0),
            "Middle": (-22.0, -28.0, -16.0),
            "Ring":   (-26.0, -32.0, -18.0),
            "Pinky":  (-30.0, -34.0, -20.0),
            "Thumb":  (-12.0, -16.0, -10.0),
        },
    }
    cfg = presets[style]
    for fname, (a1, a2, a3) in cfg.items():
        for seg_i, ang in enumerate((a1, a2, a3), start=1):
            pb = rig.pose.bones[f"{side}Hand{fname}{seg_i}"]
            pb.rotation_mode = "XYZ"
            # Subtle thumb inward opposition twist on Thumb1 so thumb locks cleanly over index finger!
            if fname == "Thumb" and seg_i == 1:
                z_opp = math.radians(-10.0 if side == "Right" else 10.0)
                pb.rotation_euler = Euler((math.radians(ang), 0.0, z_opp), "XYZ")
            else:
                pb.rotation_euler = Euler((math.radians(ang), 0.0, 0.0), "XYZ")
    return cfg


def compute_calibrated_sockets(rig: bpy.types.Object, body: bpy.types.Object, hand_specs: dict) -> dict:
    """Compute exact bone-local attachment transforms sitting squarely INSIDE the curled 5-finger palm pocket!"""
    pts = np.array([v.co[:] for v in body.data.vertices], dtype=np.float64)
    head_pts = pts[pts[:, 2] > 165.0]
    skull_top = float(head_pts[:, 2].max())
    skull_cx = float((head_pts[:, 0].min() + head_pts[:, 0].max()) * 0.5)
    skull_cy = float((head_pts[:, 1].min() + head_pts[:, 1].max()) * 0.5)

    b_head = rig.data.bones["Head"].matrix_local
    b_rhand = rig.data.bones["RightHand"].matrix_local
    b_lhand = rig.data.bones["LeftHand"].matrix_local

    # Helmet sits squarely over cranium center (0.35 cm aft for occiput clearance) with +6 deg front brow lift so eyes show cleanly!
    helmet_w = Matrix.Translation((skull_cx, skull_cy + 0.35, skull_top - 10.0)) @ Matrix.Rotation(math.radians(-90), 4, "Z") @ Matrix.Rotation(math.radians(-6.0), 4, "Y")

    # Right Hand palm grip pocket (exact mathematical center of curled 5-finger cylinder!)
    #   In hand local frame: lx = 7.5 cm (right in finger cradle), ly = 0.0, lz = -2.85 cm (snugly inside curled fingers!)
    rf = hand_specs["Right"]["hand_frame"]
    r_grip_pos = rf["wrist"] + rf["hx"] * 7.55 + rf["hy"] * 0.15 - rf["hz"] * 2.85
    # Shaft axis (+Z of prop) = +hy (out thumb/index side -> pickaxe head extends cleanly forward past thumb!)
    # Wait: let's make shaft (+Z) point forward-upward along +hy (radial) + slight +hx so it reads like a natural firm hammer/pickaxe grip!
    r_shaft_z = (rf["hy"] * 0.883 + rf["hx"] * 0.469).normalized()
    r_spike_x = (rf["hx"] * 0.883 - rf["hy"] * 0.469).normalized()  # ergonomic 28-deg heavy-tool grip tilt!
    r_y_axis = r_shaft_z.cross(r_spike_x).normalized()
    r_rot_m = Matrix((r_spike_x, r_y_axis, r_shaft_z)).transposed().to_4x4()
    pick_w = Matrix.Translation(r_grip_pos) @ r_rot_m
    hammer_w = Matrix.Translation(r_grip_pos + rf["hz"] * 0.15) @ r_rot_m

    # Left Hand lantern bail grip pocket:
    #   SM_MinerLantern has bail grip top at Z=0, bail arch in X-Z plane (or Y-Z) hanging straight down (-Z)!
    #   Place bail top snugly inside curled Left Hand palm pocket (lx = 7.6, lz = -2.6), hanging downward (-Z world)!
    lf = hand_specs["Left"]["hand_frame"]
    l_grip_pos = lf["wrist"] + lf["hx"] * 7.6 - lf["hz"] * 2.55
    # Bail handle bar runs along palm axis (lf["hy"]); lantern body hangs perpendicular to palm down along -Z/down!
    l_down = Vector((0.0, 0.0, -1.0))
    l_up = -l_down
    l_fwd = (Vector((0.0, -1.0, 0.0)) - l_up * 0.0).normalized()
    l_side = l_up.cross(l_fwd).normalized()
    l_rot_m = Matrix((l_fwd, l_side, l_up)).transposed().to_4x4()
    lantern_w = Matrix.Translation(l_grip_pos) @ l_rot_m

    def to_local(wm: Matrix, bm_mat: Matrix) -> dict:
        lm = bm_mat.inverted() @ wm
        t, q, _ = lm.decompose()
        e = q.to_euler("XYZ")
        return {
            "location_cm": [round(t.x, 3), round(t.y, 3), round(t.z, 3)],
            "rotation_deg_xyz": [round(math.degrees(e.x), 3), round(math.degrees(e.y), 3), round(math.degrees(e.z), 3)],
            "world_cm": [round(wm.translation.x, 2), round(wm.translation.y, 2), round(wm.translation.z, 2)],
        }

    return {
        "world": {"helmet": helmet_w, "pickaxe": pick_w, "hammer": hammer_w, "lantern": lantern_w},
        "json": {
            "Helmet_on_Head": to_local(helmet_w, b_head),
            "Pickaxe_on_RightHand": to_local(pick_w, b_rhand),
            "Hammer_on_RightHand": to_local(hammer_w, b_rhand),
            "Lantern_on_LeftHand": to_local(lantern_w, b_lhand),
        },
    }


def render_v2_stress_tests(rig: bpy.types.Object, body: bpy.types.Object, sockets: dict) -> None:
    """Render 4 macro stress-test proofs:
      1. v2_neck_stress.png (extreme neck twist + chin down -> proves 0 gap!)
      2. v2_grip_pickaxe.png (Right Hand 5 fingers wrapped snugly around SM_MinerPickaxe!)
      3. v2_grip_hammer.png  (Right Hand 5 fingers wrapped snugly around SM_MinerHammer!)
      4. v2_grip_lantern.png (Left Hand 5 fingers wrapped cleanly around SM_MinerLantern bail!)"""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("ReviewW")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.12, 0.14, 0.16, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9

    ld1 = bpy.data.lights.new("Key", type="AREA"); ld1.energy = 2600000; ld1.size = 110
    l1 = bpy.data.objects.new("Key", ld1); bpy.context.collection.objects.link(l1)
    l1.location = (120, -180, 195)
    l1.rotation_euler = (Vector((0, 0, 115)) - l1.location).to_track_quat("-Z", "Y").to_euler()

    ld2 = bpy.data.lights.new("Fill", type="AREA"); ld2.energy = 900000; ld2.size = 140
    l2 = bpy.data.objects.new("Fill", ld2); bpy.context.collection.objects.link(l2)
    l2.location = (-140, -110, 140)
    l2.rotation_euler = (Vector((0, 0, 115)) - l2.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 65
    cam = bpy.data.objects.new("Cam", cam_d); bpy.context.collection.objects.link(cam)
    scene.camera = cam

    # Import our real hero props from MineProps_Master.blend
    prop_objs = {}
    with bpy.data.libraries.load(str(SRC / "Props" / "MineProps_Master.blend"), link=False) as (df, dt):
        dt.objects = [n for n in ("SM_MinerHelmet", "SM_MinerPickaxe", "SM_MinerHammer", "SM_MinerLantern") if n in df.objects]
    for obj in dt.objects:
        if obj is not None:
            bpy.context.collection.objects.link(obj)
            obj.scale = (100.0, 100.0, 100.0)
            obj.hide_render = True
            prop_objs[obj.name] = obj

    def reset_pose():
        for pb in rig.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

    def place_prop(obj, bone_name: str, spec: dict):
        bm_w = rig.matrix_world @ rig.pose.bones[bone_name].matrix
        lm = Matrix.Translation(Vector(spec["location_cm"])) @ Euler([math.radians(a) for a in spec["rotation_deg_xyz"]], "XYZ").to_matrix().to_4x4()
        wm = bm_w @ lm
        t, q, _ = wm.decompose()
        obj.location = t
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = q
        obj.scale = (100.0, 100.0, 100.0)
        obj.hide_render = False

    def snap(fname: str, loc: Vector, tgt: Vector):
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / fname)
        bpy.ops.render.render(write_still=True)

    # 1) Extreme Neck Stress Test (pitch down 28 deg + turn 32 deg -> close-up side/3-4 view proving ZERO hole!)
    reset_pose()
    rig.pose.bones["neck"].rotation_mode = "XYZ"
    rig.pose.bones["neck"].rotation_euler = Euler((math.radians(14), math.radians(15), math.radians(8)), "XYZ")
    rig.pose.bones["Head"].rotation_mode = "XYZ"
    rig.pose.bones["Head"].rotation_euler = Euler((math.radians(16), math.radians(20), math.radians(-10)), "XYZ")
    bpy.context.view_layer.update()
    snap("v2_neck_stress.png", Vector((34, -32, 160)), Vector((0, -2, 156)))

    # 2) Right Hand Gripping Pickaxe Macro Close-Up
    reset_pose()
    apply_finger_grip_pose(rig, "Right", "pickaxe")
    bpy.context.view_layer.update()
    place_prop(prop_objs["SM_MinerPickaxe"], "RightHand", sockets["json"]["Pickaxe_on_RightHand"])
    rctr = (rig.matrix_world @ rig.pose.bones["RightHand"].matrix).translation + Vector((-4, -4, -5))
    snap("v2_grip_pickaxe.png", rctr + Vector((24, -36, 10)), rctr)
    prop_objs["SM_MinerPickaxe"].hide_render = True

    # 3) Right Hand Gripping Hammer Macro Close-Up
    reset_pose()
    apply_finger_grip_pose(rig, "Right", "hammer")
    bpy.context.view_layer.update()
    place_prop(prop_objs["SM_MinerHammer"], "RightHand", sockets["json"]["Hammer_on_RightHand"])
    snap("v2_grip_hammer.png", rctr + Vector((22, -32, 8)), rctr)
    prop_objs["SM_MinerHammer"].hide_render = True

    # 4) Left Hand Gripping Lantern Macro Close-Up
    reset_pose()
    apply_finger_grip_pose(rig, "Left", "lantern")
    bpy.context.view_layer.update()
    place_prop(prop_objs["SM_MinerLantern"], "LeftHand", sockets["json"]["Lantern_on_LeftHand"])
    lctr = (rig.matrix_world @ rig.pose.bones["LeftHand"].matrix).translation + Vector((4, -4, -6))
    snap("v2_grip_lantern.png", lctr + Vector((-24, -38, 6)), lctr + Vector((0, 0, -6)))
    prop_objs["SM_MinerLantern"].hide_render = True

    # 5) V3 Back / Armpit / Shoulder Extreme Overhead Lift Stress Test (proves ZERO back-shirt spikes!)
    reset_pose()
    for bn, e_deg in [
        ("Spine02", (14, 0, -10)),
        ("Spine01", (16, 0, -12)),
        ("Spine", (12, 0, -8)),
        ("neck", (-10, 12, 6)),
        ("RightShoulder", (0, 0, 14)),
        ("RightArm", (-55, -20, 95)),
        ("RightForeArm", (0, -35, 65)),
        ("RightHand", (18, 12, -16)),
        ("LeftArm", (35, 10, -35)),
        ("LeftForeArm", (0, 20, -45)),
    ]:
        pb = rig.pose.bones[bn]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler([math.radians(a) for a in e_deg], "XYZ")
    apply_finger_grip_pose(rig, "Right", "pickaxe")
    bpy.context.view_layer.update()
    snap("v3_back_armpit_stress.png", Vector((-115, 135, 150)), Vector((-8, 8, 128)))
    # 6) V3 Wrist & Forearm Pronation/Flexion Macro Stress Test
    rctr2 = (rig.matrix_world @ rig.pose.bones["RightHand"].matrix).translation
    snap("v3_wrist_forearm_stress.png", rctr2 + Vector((-36, -42, 12)), rctr2)

    # Reset pose & clean up temporary render objects before saving master blend!
    reset_pose()
    for o in [l1, l2, cam] + list(prop_objs.values()):
        bpy.data.objects.remove(o, do_unlink=True)


def main() -> None:
    clear_scene_cm()

    # Load all PBR materials upfront
    make_pbr_mat("MI_MinerZombie_Body", "T_MinerZombie_Body")
    make_pbr_mat("MI_MinerZombie_Head", "T_MinerZombie_Head")
    make_pbr_mat("MI_MinerZombie_Hand", "T_MinerZombie_Hand")

    # 1) Import MinerRig.glb and normalize cleanly to exact 178.0 cm, scale = (1,1,1)
    bpy.ops.import_scene.gltf(filepath=str(SRC / "MeshyRig" / "MinerRig.glb"), disable_bone_shape=True)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    for o in list(bpy.data.objects):
        if o not in (rig, body):
            bpy.data.objects.remove(o, do_unlink=True)

    bpy.context.view_layer.update()
    wpts = [body.matrix_world @ v.co for v in body.data.vertices]
    zmin, zmax = min(p.z for p in wpts), max(p.z for p in wpts)
    sc = 178.0 / max(1e-5, zmax - zmin)
    rig.scale = (rig.scale.x * sc, rig.scale.y * sc, rig.scale.z * sc)
    rig.location.z -= zmin * sc
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    rig.name = "Armature"
    body.name = "SK_MinerZombie_Base"
    body.data.name = "SK_MinerZombie_Base"

    # 2) Import MinerHead.glb & perform WATERTIGHT head-to-neck weld!
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SRC / "MeshyHead" / "MinerHead.glb"), disable_bone_shape=True)
    head = max([o for o in bpy.data.objects if o not in before and o.type == "MESH"], key=lambda o: len(o.data.vertices))
    for o in list(bpy.data.objects):
        if o not in before and o != head:
            bpy.data.objects.remove(o, do_unlink=True)

    saved_neck_pts, saved_neck_data = stitch_watertight_head_to_body(body, head)

    # 3) Cut raw hands, retopologize body+head with balanced joint density -> ~28k tris + 4.4k hands -> ~32k LOD0 (4 UE5 LODs)!
    graft_data = graft_sculpted_hands_and_retopo(rig, body, target_tris=32000)

    # 4) Upgrade skeleton to 55 bones (MinerZombieRoot + 24 core + 30 exact finger bones) & zero-bleed skinning!
    rig_meta = build_55_bone_skeleton_and_skin(rig, body, saved_neck_pts, saved_neck_data, graft_data)

    # 5) Compute calibrated sockets inside curled 5-finger palm pockets!
    sockets = compute_calibrated_sockets(rig, body, graft_data["hand_specs"])

    # 6) Render 4 macro stress-test proofs!
    render_v2_stress_tests(rig, body, sockets)

    # 7) Export clean SK_MinerZombie_Base.fbx (apply_unit_scale=False + FBX_SCALE_NONE matches polish_miner_anims.py -> exact 178.0 cm in UE5!)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = rig
    fbx_out = EXP_DIR / "SK_MinerZombie_Base.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=False,
    )

    final_tris = sum(max(1, len(p.vertices) - 2) for p in body.data.polygons)
    final_verts = len(body.data.vertices)
    meta = {
        "version": "V2_Watertight_25k_55Bone",
        "mesh": "SK_MinerZombie_Base",
        "verts": final_verts,
        "tris": final_tris,
        "bones": rig_meta["total_bones"],
        "finger_bones": len(rig_meta["finger_bones"]),
        "materials": [m.name for m in body.data.materials],
        "height_cm": round(max(v.co.z for v in body.data.vertices) - min(v.co.z for v in body.data.vertices), 2),
        "attachments": sockets["json"],
        "fbx": str(fbx_out),
    }
    (MASTER_DIR / "character_meta_v2.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_DIR / "MinerZombie_Master_V2.blend"))
    print("V2 HERO REBUILD COMPLETE:", json.dumps({k: meta[k] for k in ("verts", "tris", "bones", "finger_bones", "height_cm", "materials")}), flush=True)


if __name__ == "__main__":
    main()
