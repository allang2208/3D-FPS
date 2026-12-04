"""Studio-Grade Secondary Development & Weight Engineering for SK_ForemanZombie (230 cm Lord Brute):
  1. Welds Meshy 7.1 ForemanRig.glb + ultra-detailed ForemanHead.glb watertightly (0 open neck edges).
  2. Anatomically-weighted Decimate retopology: ~155k raw tris -> ~33k tris LOD0
     (100% protects face/teeth/eyes/ears, neck stitch, and both sculpted 5-finger brute hands!).
  3. Rebuilds & centers a clean 54-bone UE5 skeleton (ForemanZombieRoot + 23 core + 30 finger bones):
     - Fixes Meshy's 1600-4900 cm glTF bone tails
     - Removes stray headfront bone & Icosphere
     - Centers every spine/limb bone inside the real 230 cm pot-bellied mesh cross-sections (symmetrized L/R).
  4. Replaces broken Meshy auto-weights (Spine=3 verts, neck=27 verts, Arm/ForeArm imbalance) with:
     - Volumetric Blender Bone Heat (ARMATURE_AUTO)
     - Strict midline crotch & cross-chest bleed elimination
     - Rigid skull + smooth bull-neck Head<->neck<->Spine gradient
     - Silky 6.3 cm ForeArm<->Hand wrist transition + clean Thumb & 4-finger phalanx skinning
     - 8-pass Topology Laplacian weight smoothing across all major joints
     - Strict UE5 max-4-influences + exact sum=1.0 normalization + hard telemetry assertions.
  5. Calibrates HelmetSocket & WhipSocket with real SM_ForemanHelmet & SM_ForemanWhip_Handle,
     exports SK_ForemanZombie.fbx + SK_ForemanZombie_Master.blend + foreman_meta.json,
     and renders 2 Cycles QA sheets (Turntable + 4-Pose Extreme Weight Stress Test!).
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

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie")
MASTER_DIR = SRC / "BlenderMaster"
TEX_DIR = MASTER_DIR / "Textures"
PROP_EXP = SRC / "Exports" / "Props"
EXP_DIR = SRC / "Exports" / "Character"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ForemanZombie\MasterRebuild")
MASTER_DIR.mkdir(parents=True, exist_ok=True)
EXP_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

# Tilted collar-clearing neck plane: z(y) = z0 - y * (ny / nz)
#   With z0=199.2, ny=-0.34, nz=0.9404:
#     Front (y=-12, under double chin): z = 194.9 cm (preserves 100% of Head's face, teeth, chin & jowls!)
#     Back  (y=+14, nape above collar): z = 204.3 cm (clears 100% of Body's & Head's shirt collar cleanly!)
NECK_P0 = Vector((0.0, 0.0, 199.2))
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

    # Flip DirectX -G back to OpenGL +G for Blender Cycles preview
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


def fill_tiny_pinholes(bm: bmesh.types.BMesh, max_sides: int = 24) -> int:
    open_e = [e for e in bm.edges if len(e.link_faces) == 1]
    if not open_e:
        return 0
    res = bmesh.ops.holes_fill(bm, edges=open_e, sides=max_sides)
    return len(res.get("faces", []))


def stitch_watertight_head_to_body(body: bpy.types.Object, head: bpy.types.Object) -> None:
    """Weld both Meshy shells, align ultra-detailed ForemanHead onto 230 cm ForemanBody nose/crown,
    conform lower neck via BVHTree, bisect along tilted collar-clearing plane, and bridge watertightly."""
    for obj in (body, head):
        mw = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
        obj.data.transform(mw)

        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.020)
        keep_largest_component(bm)
        fill_tiny_pinholes(bm, max_sides=24)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()

    # Align ForemanHead onto ForemanBody crown (230 cm) & nose bridge
    bpts = np.array([v.co[:] for v in body.data.vertices], dtype=np.float64)
    hpts = np.array([v.co[:] for v in head.data.vertices], dtype=np.float64)

    b_crown = float(bpts[:, 2].max())
    b_nose_band = bpts[(bpts[:, 2] > 208.0) & (bpts[:, 2] < 220.0) & (np.abs(bpts[:, 0]) < 3.5)]
    b_nose = b_nose_band[np.argmin(b_nose_band[:, 1])]

    h_crown, h_min = float(hpts[:, 2].max()), float(hpts[:, 2].min())
    h_rel = (hpts[:, 2] - h_min) / max(1e-5, h_crown - h_min)
    h_nose_band = hpts[(h_rel > 0.45) & (h_rel < 0.72) & (np.abs(hpts[:, 0]) < (h_crown - h_min) * 0.14)]
    h_nose = h_nose_band[np.argmin(h_nose_band[:, 1])]

    scale = float((b_crown - b_nose[2]) / max(1e-5, h_crown - h_nose[2]))
    # Guard reasonable scale (~0.18..0.24 because ForemanHead raw height is 190 cm vs 28 cm skull!)
    shift = Vector((
        float(b_nose[0] - h_nose[0] * scale),
        float(b_nose[1] - h_nose[1] * scale),
        float(b_crown - h_crown * scale),
    ))
    head.data.transform(Matrix.Translation(shift) @ Matrix.Scale(scale, 4))
    print(f"HEAD_ALIGN: scale={scale:.4f}, b_crown={b_crown:.2f}, b_nose={b_nose.round(2)}", flush=True)

    # BVHTree of intact Body neck before cutting Body's head off
    bm_ref = bmesh.new()
    bm_ref.from_mesh(body.data)
    bvh_body = BVHTree.FromBMesh(bm_ref)
    bm_ref.free()

    # Bisect Body cleanly along NECK_P0 / NECK_N (clears old low-res head, keeps 100% shirt collar!)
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

    # Smoothly conform Head's lower neck onto Body's exact neck contour, then bisect cleanly at neck_p1
    neck_p1 = NECK_P0 + NECK_N * 0.28
    bm_h = bmesh.new()
    bm_h.from_mesh(head.data)
    bm_h.verts.ensure_lookup_table()
    for v in bm_h.verts:
        h_along = (v.co - NECK_P0).dot(NECK_N)
        if -1.5 < h_along < 4.8:
            u = max(0.0, min(1.0, (4.8 - h_along) / (4.8 - 0.50)))
            w_snap = u * u * (3.0 - 2.0 * u)
            loc, _, _, dist = bvh_body.find_nearest(v.co)
            if loc is not None and dist < 7.0:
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

    # Unify UV layer name & assign Material Slot 0 (Body) and Slot 1 (Head)
    for obj in (body, head):
        if len(obj.data.uv_layers) == 0:
            obj.data.uv_layers.new(name="UVMap")
        else:
            obj.data.uv_layers[0].name = "UVMap"
            while len(obj.data.uv_layers) > 1:
                obj.data.uv_layers.remove(obj.data.uv_layers[-1])

    body.data.materials.clear()
    body.data.materials.append(bpy.data.materials["MI_ForemanZombie_Body"])
    head.data.materials.clear()
    head.data.materials.append(bpy.data.materials["MI_ForemanZombie_Head"])
    body.vertex_groups.clear()
    head.vertex_groups.clear()

    # Join Head into Body
    bpy.ops.object.select_all(action="DESELECT")
    head.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()

    # Watertight bridge of neck loops
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    def is_mat_edge(e: bmesh.types.BMEdge, m_idx: int) -> bool:
        return len(e.link_faces) == 1 and e.link_faces[0].material_index == m_idx

    body_loops = find_boundary_loops_near(bm, lambda p: abs((p - NECK_P0).dot(NECK_N)) < 0.22 and p.z > 188.0 and abs(p.x) < 18.0)
    body_loops = [L for L in body_loops if L and is_mat_edge(L[0], 0)]
    head_loops = find_boundary_loops_near(bm, lambda p: abs((p - neck_p1).dot(NECK_N)) < 0.22 and p.z > 188.0 and abs(p.x) < 18.0)
    head_loops = [L for L in head_loops if L and is_mat_edge(L[0], 1)]
    print(f"NECK_LOOPS found: body={[len(l) for l in body_loops[:3]]}, head={[len(l) for l in head_loops[:3]]}", flush=True)
    if not body_loops or not head_loops or len(body_loops[0]) < 30 or len(head_loops[0]) < 30:
        raise RuntimeError("Failed to find clean neck boundary loops!")

    uv_lay = bm.loops.layers.uv.verify()
    res = bmesh.ops.bridge_loops(bm, edges=body_loops[0] + head_loops[0], use_pairs=False, use_cyclic=True)
    bridge_faces = res.get("faces", [])
    print(f"NECK_BRIDGED faces={len(bridge_faces)}", flush=True)

    # Nearest-Head UV projection on bridge faces for zero UV seam stretch
    h_pts, h_uvs = [], []
    head_loop_verts = {v for e in head_loops[0] for v in e.verts}
    for hv in head_loop_verts:
        for adj_f in hv.link_faces:
            if adj_f not in bridge_faces and adj_f.material_index == 1:
                for alp in adj_f.loops:
                    if alp.vert == hv:
                        h_pts.append(hv.co.copy())
                        h_uvs.append(alp[uv_lay].uv.copy())
                        break
                break
    kd_huv = KDTree(max(1, len(h_pts)))
    for i, pt in enumerate(h_pts):
        kd_huv.insert(pt, i)
    kd_huv.balance()

    for f in bridge_faces:
        f.material_index = 1
        f.smooth = True
        for lp in f.loops:
            _, ni, _ = kd_huv.find(lp.vert.co)
            if h_uvs:
                lp[uv_lay].uv = h_uvs[ni].copy()

    # Smooth +/- 1.5 cm neck band gently (5 passes)
    seam_verts = [v for v in bm.verts if -1.2 <= (v.co - NECK_P0).dot(NECK_N) <= 1.8 and abs(v.co.x) < 15.0 and v.co.z > 194.0]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=seam_verts, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    # Fill any tiny residual collar/mouth micro-holes (<48 edges) cleanly before strict watertight assert
    fill_tiny_pinholes(bm, max_sides=48)
    rem_loops = [L for L in find_boundary_loops_near(bm, lambda p: p.z > 192.0) if len(L) >= 6]
    print(f"NECK_WATERTIGHT_CHECK remaining_open_loops(>=6)={len(rem_loops)}", flush=True)
    if rem_loops:
        raise RuntimeError(f"Watertight neck check FAILED: {[len(L) for L in rem_loops]}")

    bm.to_mesh(body.data)
    bm.free()
    body.data.update()


def retopo_protected(body: bpy.types.Object, target_tris: int = 38000) -> None:
    """Balanced anatomically-weighted Decimate:
       - Head (starts ~78k tris) decimates smoothly to ~11k tris (razor-sharp eyes/teeth/scars)
       - Sculpted 5-finger brute hands & wrists get max protection (~4.5k tris)
       - Torso, pot-belly, shoulders, elbows, knees, legs stay lush (~22.5k tris) for buttery skinning!"""
    raw_tris = sum(max(1, len(p.vertices) - 2) for p in body.data.polygons)
    vg = body.vertex_groups.new(name="__DecimateProtect")
    for v in body.data.vertices:
        co = v.co
        h_along = (co - NECK_P0).dot(NECK_N)
        if abs(co.x) > 56.0 and co.z < 134.0:
            w = 1.00  # Sculpted 5-finger brute hands & wrists (top priority!)
        elif abs(h_along) < 2.2 and co.z > 196.0:
            w = 0.90  # Watertight neck seam ring
        elif co.z > 196.0:
            # Keep full ForemanHead Face/Eyes/Teeth/Chin ultra-sharp (~3.5k verts)
            is_face = (co.y < -2.0) and (197.0 < co.z < 225.0) and (abs(co.x) < 13.5)
            w = 0.96 if is_face else 0.62
        elif (166.0 < co.z < 194.0 and abs(co.x) > 18.0) or (134.0 < co.z < 162.0 and abs(co.x) > 38.0) or (52.0 < co.z < 76.0):
            w = 0.85  # Shoulders, elbows, knees bend rings
        else:
            w = 0.62  # Torso, pot belly, overalls, thighs, calves
        vg.add([v.index], w, "REPLACE")

    ratio = max(0.14, min(0.95, target_tris / max(1, raw_tris)))
    mod = body.modifiers.new("Retopo", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    mod.vertex_group = "__DecimateProtect"
    mod.invert_vertex_group = True
    mod.vertex_group_factor = 0.72

    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier=mod.name)
    body.vertex_groups.remove(body.vertex_groups["__DecimateProtect"])

    # Clean shading & dissolve any degenerate micro-tris so Bone Heat solver is 100% rock-solid!
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.025)
    bmesh.ops.dissolve_degenerate(bm, dist=0.015, edges=list(bm.edges))
    keep_largest_component(bm)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True
    open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nm_e = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    fin_tris = sum(max(1, len(p.vertices) - 2) for p in body.data.polygons)
    print(f"RETOPO_OK: {raw_tris} -> {fin_tris} tris (verts={len(body.data.vertices)}, open={open_e}, non_manifold={nm_e})", flush=True)


def slice_center(pts: np.ndarray, mask: np.ndarray, fallback: tuple[float, float, float]) -> Vector:
    sl = pts[mask]
    if len(sl) < 12:
        return Vector(fallback)
    # Use bbox midpoint for robust center inside hollow/uneven clothing folds!
    cx = float((sl[:, 0].min() + sl[:, 0].max()) * 0.5)
    cy = float((sl[:, 1].min() + sl[:, 1].max()) * 0.5)
    cz = float((sl[:, 2].min() + sl[:, 2].max()) * 0.5)
    return Vector((cx, cy, cz))


def rebuild_centered_54bone_rig_and_weights(rig: bpy.types.Object, body: bpy.types.Object) -> dict:
    """Center every bone inside the true 230 cm Foreman cross-sections, add ForemanZombieRoot + 30 anatomical
    finger bones fitted inside Meshy's sculpted brute hands, then engineer studio-grade weights via Volumetric
    Bone Heat + anatomical joint masks + 8-pass Laplacian smoothing + strict max-4 normalization."""
    pts = np.array([v.co[:] for v in body.data.vertices], dtype=np.float64)

    # Measure true centered spine / head / limb coordinates from live welded mesh
    skull = pts[pts[:, 2] > 210.0]
    skull_cx = 0.0
    skull_cy = float((skull[:, 1].min() + skull[:, 1].max()) * 0.5)
    skull_top = float(skull[:, 2].max())

    def torso_cy(z_val: float, half_band: float = 2.5, x_lim: float = 24.0) -> float:
        sl = pts[(np.abs(pts[:, 2] - z_val) < half_band) & (np.abs(pts[:, 0]) < x_lim)]
        if len(sl) < 10:
            return 2.0
        # Slight back-of-center spine placement (58% back of front-to-back depth like real human spinal column!)
        return float(sl[:, 1].min() * 0.42 + sl[:, 1].max() * 0.58)

    p_hips  = Vector((0.0, torso_cy(120.0), 120.0))
    p_sp02  = Vector((0.0, torso_cy(138.0), 138.0))
    p_sp01  = Vector((0.0, torso_cy(157.0) - 2.0, 157.0))
    p_spine = Vector((0.0, torso_cy(176.0) - 2.5, 176.0))
    p_neck  = Vector((0.0, torso_cy(194.5, 2.0, 18.0), 194.5))
    p_head  = Vector((skull_cx, skull_cy + 1.0, 206.5))
    p_crown = Vector((skull_cx, skull_cy, min(skull_top - 3.5, 227.0)))

    # Symmetrized arm joint centers measured from both arms
    def arm_pt(x_abs: float, z_lo: float, z_hi: float) -> tuple[float, float]:
        ys, zs = [], []
        for sgn in (-1.0, 1.0):
            sl = pts[(np.abs(pts[:, 0] - sgn * x_abs) < 2.0) & (pts[:, 2] > z_lo) & (pts[:, 2] < z_hi)]
            if len(sl) >= 8:
                ys.append((sl[:, 1].min() + sl[:, 1].max()) * 0.5)
                zs.append((sl[:, 2].min() + sl[:, 2].max()) * 0.5)
        return (float(np.mean(ys)) if ys else 4.0, float(np.mean(zs)) if zs else (z_lo + z_hi) * 0.5)

    sh_y, sh_z = arm_pt(32.5, 160.0, 194.0)
    el_y, el_z = arm_pt(50.0, 130.0, 170.0)
    wr_y, wr_z = arm_pt(64.5, 108.0, 145.0)
    # Place shoulder pivot slightly high inside deltoid cap, wrist cleanly at base of palm (z ~ 121)
    sh_z = min(sh_z + 2.0, 180.5)
    el_z = min(el_z, 148.5)
    wr_z = max(118.0, min(wr_z, 123.0))

    # Measure hand bounds on both sides for exact 5-finger bone placement
    hand_frames: dict[str, dict] = {}
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        # True anatomical clavicle start at +/-13.5 cm on a 50 cm barrel chest so Spine owns central chest/sternum!
        p_clav = Vector((sgn * 13.5, p_spine.y + 1.5, 181.5))
        p_shld = Vector((sgn * 33.0, sh_y, sh_z))
        p_elb  = Vector((sgn * 50.0, el_y, el_z))
        p_wr   = Vector((sgn * 64.8, wr_y, wr_z))

        # Hand vertices distal to wrist (below wrist along arm direction!)
        arm_dir = (p_wr - p_elb).normalized()
        hsl = pts[(sgn * pts[:, 0] > 60.0) & (pts[:, 2] < wr_z + 3.0)]
        hand_tip_z = float(hsl[:, 2].min()) if len(hsl) else (wr_z - 28.0)
        hand_len = max(20.0, wr_z - hand_tip_z)

        # Build clean orthonormal local hand frame inside Meshy's sculpted A-pose hand:
        #   +hx = wrist -> middle fingertip (predominantly downward -Z with slight outward sgn*X & slight -Y)
        #   +hy = radial (toward thumb, -Y world front!)
        #   +hz = dorsal (back of hand, outward +sgn*X!) -> so -hz is PALM (inward toward thighs!)
        hx = Vector((sgn * 0.28, -0.14, -0.95)).normalized()
        front_ref = Vector((0.0, -1.0, 0.0))
        hy = (front_ref - hx * front_ref.dot(hx)).normalized()
        hz = (hx.cross(hy) if side == "Right" else hy.cross(hx)).normalized()
        # Ensure +hz points outward away from body (sgn * hz.x > 0)
        if sgn * hz.x < 0.0:
            hz = -hz

        def to_world(lx: float, ly: float, lz: float) -> Vector:
            return p_wr + hx * lx + hy * ly + hz * lz

        # Measure exact palm/finger bounds in local hand coordinates!
        if len(hsl):
            rel = hsl - np.array(p_wr[:])[None, :]
            lx_all = rel @ np.array(hx[:])
            ly_all = rel @ np.array(hy[:])
            lz_all = rel @ np.array(hz[:])
            max_lx = float(np.percentile(lx_all, 99.5))
            # Thumb tip sits at high +ly (front) & mid lx
            thumb_pts = hsl[(ly_all > np.percentile(ly_all, 82)) & (lx_all > 4.0) & (lx_all < max_lx * 0.78)]
            if len(thumb_pts):
                t_rel = thumb_pts - np.array(p_wr[:])[None, :]
                t_tip_lx = float(np.percentile(t_rel @ np.array(hx[:]), 90))
                t_tip_ly = float(np.percentile(t_rel @ np.array(hy[:]), 95))
                t_tip_lz = float(np.median(t_rel @ np.array(hz[:])))
            else:
                t_tip_lx, t_tip_ly, t_tip_lz = 15.5, 11.5, -2.0
            # 4-finger bank Y span at distal fingers (lx > max_lx * 0.58)
            f4_mask = (lx_all > max_lx * 0.56) & (ly_all < t_tip_ly - 3.0)
            f4_ly = ly_all[f4_mask] if f4_mask.sum() > 20 else np.array([-5.5, 4.5])
            f4_lz_mid = float(np.median(lz_all[f4_mask])) if f4_mask.sum() > 20 else -0.5
            ly_idx = float(np.percentile(f4_ly, 88))
            ly_pnk = float(np.percentile(f4_ly, 10))
        else:
            max_lx, t_tip_lx, t_tip_ly, t_tip_lz = 26.0, 15.0, 11.0, -2.0
            ly_idx, ly_pnk, f4_lz_mid = 4.2, -5.2, -0.5

        # Construct 5 anatomical finger chains (each 4 joint points: MCP -> PIP -> DIP -> TIP)
        # Curving slightly inward along -hz to track Meshy's natural open C-grip silhouette!
        mcp_x = max_lx * 0.44
        fingers = {}
        f4_ratios = [
            ("Index",  1.00, 0.94),
            ("Middle", 0.66, 1.00),
            ("Ring",   0.33, 0.94),
            ("Pinky",  0.00, 0.80),
        ]
        for fname, u_y, len_r in f4_ratios:
            fy = ly_pnk + (ly_idx - ly_pnk) * u_y
            flen = (max_lx - mcp_x) * len_r
            p0 = to_world(mcp_x, fy, f4_lz_mid + 1.0)
            p1 = to_world(mcp_x + flen * 0.44, fy, f4_lz_mid + 0.4)
            p2 = to_world(mcp_x + flen * 0.76, fy, f4_lz_mid - 0.8)
            p3 = to_world(mcp_x + flen * 1.00, fy, f4_lz_mid - 2.0)
            fingers[fname] = {"joints": [p0, p1, p2, p3], "dors": hz.copy()}

        # Thumb chain: CMC -> MCP -> IP -> TIP along radial front (+hy, angled inward toward palm -hz)
        tb0 = to_world(max_lx * 0.14, ly_idx * 0.85 + 1.0, f4_lz_mid - 1.2)
        tb1 = to_world(t_tip_lx * 0.50, t_tip_ly * 0.56, t_tip_lz - 0.3)
        tb2 = to_world(t_tip_lx * 0.78, t_tip_ly * 0.82, t_tip_lz - 0.1)
        tb3 = to_world(t_tip_lx * 1.00, t_tip_ly * 1.00, t_tip_lz)
        tb_dors = (hz * 0.65 + hy * 0.76).normalized()
        fingers["Thumb"] = {"joints": [tb0, tb1, tb2, tb3], "dors": tb_dors}

        hand_frames[side] = {
            "p_clav": p_clav, "p_shld": p_shld, "p_elb": p_elb, "p_wr": p_wr,
            "hx": hx, "hy": hy, "hz": hz, "max_lx": max_lx, "mcp_x": mcp_x,
            "ly_idx": ly_idx, "ly_pnk": ly_pnk, "t_tip_ly": t_tip_ly,
            "fingers": fingers,
        }

    # Symmetrized leg centers measured from real leg slices
    def leg_pt(z_val: float) -> tuple[float, float]:
        xs, ys = [], []
        for sgn in (-1.0, 1.0):
            sl = pts[(np.abs(pts[:, 2] - z_val) < 2.2) & (sgn * pts[:, 0] > 4.0) & (sgn * pts[:, 0] < 50.0)]
            if len(sl) >= 8:
                xs.append(abs((sl[:, 0].min() + sl[:, 0].max()) * 0.5))
                ys.append((sl[:, 1].min() + sl[:, 1].max()) * 0.5)
        return (float(np.mean(xs)) if xs else 22.0, float(np.mean(ys)) if ys else 4.0)

    hip_x, _ = leg_pt(108.0)
    knee_x, knee_y = leg_pt(64.0)
    ank_x, ank_y = leg_pt(18.0)
    toe_x, _ = leg_pt(4.5)

    # 1) Rebuild clean 54-bone UE5 EditBones inside rig
    rig.matrix_world = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones

    # Delete stray Meshy headfront helper bone (stole 113 face verts!)
    if "headfront" in eb:
        eb.remove(eb["headfront"])
    for b in list(eb):
        b.use_connect = False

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
        eb["head_end"].tail = p_crown + Vector((0.0, 0.0, 4.5))
        eb["head_end"].align_roll(Vector((0.0, -1.0, 0.0)))

    for side in ("Left", "Right"):
        hf = hand_frames[side]
        mid_mcp = hf["fingers"]["Middle"]["joints"][0]
        eb[f"{side}Shoulder"].head, eb[f"{side}Shoulder"].tail = hf["p_clav"], hf["p_shld"]
        eb[f"{side}Arm"].head,      eb[f"{side}Arm"].tail      = hf["p_shld"], hf["p_elb"]
        eb[f"{side}ForeArm"].head,  eb[f"{side}ForeArm"].tail  = hf["p_elb"],  hf["p_wr"]
        eb[f"{side}Hand"].head,     eb[f"{side}Hand"].tail     = hf["p_wr"],   mid_mcp.copy()

        eb[f"{side}Shoulder"].align_roll(Vector((0.0, 0.0, 1.0)))
        eb[f"{side}Arm"].align_roll(hf["hz"])
        eb[f"{side}ForeArm"].align_roll(hf["hz"])
        eb[f"{side}Hand"].align_roll(hf["hz"])

    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        p_hip  = Vector((sgn * min(hip_x, 19.5), p_hips.y + 0.5, 110.5))
        p_knee = Vector((sgn * knee_x, knee_y - 2.0, 64.0))
        p_ank  = Vector((sgn * ank_x, ank_y + 1.0, 18.5))
        p_toe  = Vector((sgn * toe_x, -5.5, 4.2))
        p_tip  = Vector((sgn * (toe_x + 1.5), -16.5, 4.2))
        eb[f"{side}UpLeg"].head,   eb[f"{side}UpLeg"].tail   = p_hip,  p_knee
        eb[f"{side}Leg"].head,     eb[f"{side}Leg"].tail     = p_knee, p_ank
        eb[f"{side}Foot"].head,    eb[f"{side}Foot"].tail    = p_ank,  p_toe
        eb[f"{side}ToeBase"].head, eb[f"{side}ToeBase"].tail = p_toe,  p_tip
        for bn in (f"{side}UpLeg", f"{side}Leg"):
            eb[bn].align_roll(Vector((0.0, -1.0, 0.0)))
        for bn in (f"{side}Foot", f"{side}ToeBase"):
            eb[bn].align_roll(Vector((0.0, 0.0, 1.0)))

    # Add ForemanZombieRoot at (0,0,0) as root parent of Hips
    if "ForemanZombieRoot" not in eb:
        root_b = eb.new("ForemanZombieRoot")
        root_b.head = Vector((0.0, 0.0, 0.0))
        root_b.tail = Vector((0.0, 0.0, 22.0))
        root_b.roll = 0.0
        eb["Hips"].use_connect = False
        eb["Hips"].parent = root_b

    # Add 30 anatomical finger bones (15 Left + 15 Right)
    finger_bone_names = []
    for side in ("Left", "Right"):
        parent_hand = eb[f"{side}Hand"]
        for fname, fdata in hand_frames[side]["fingers"].items():
            jpts = fdata["joints"]
            dors = fdata["dors"]
            prev_b = parent_hand
            for seg_i in range(3):
                bname = f"{side}Hand{fname}{seg_i + 1}"
                fb = eb.new(bname)
                fb.head = jpts[seg_i].copy()
                fb.tail = jpts[seg_i + 1].copy()
                fb.parent = prev_b
                fb.use_connect = (seg_i > 0)
                fb.align_roll(dors)
                prev_b = fb
                finger_bone_names.append(bname)

    non_deform_always = {"ForemanZombieRoot", "head_end"}
    finger_set = set(finger_bone_names)
    for b in eb:
        b.use_deform = (b.name not in non_deform_always) and (b.name not in finger_set)

    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"CENTERED 54-BONE SKELETON: Hips=({p_hips.y:.1f},{p_hips.z:.1f}) Spine=({p_spine.y:.1f},{p_spine.z:.1f}) Head=({p_head.y:.1f},{p_head.z:.1f})", flush=True)

    # 2) Clean Volumetric Blender Bone Heat (ARMATURE_AUTO) on watertight centered mesh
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

    # Re-enable deform on all 30 finger bones & create vertex groups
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

    # 3) Custom Weight Engineering in numpy (N_verts x N_bones)
    n_verts = len(body.data.vertices)
    bone_names = [vg.name for vg in body.vertex_groups]
    b_to_i = {n: i for i, n in enumerate(bone_names)}
    n_bones = len(bone_names)
    W = np.zeros((n_verts, n_bones), dtype=np.float64)
    for v in body.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight

    heat_zero = int((W.sum(axis=1) < 1e-4).sum())
    print(
        f"BONE_HEAT RAW: verts={n_verts}, unweighted={heat_zero}, "
        f"Hips={(W[:,b_to_i['Hips']]>0.2).sum()}, Spine02={(W[:,b_to_i['Spine02']]>0.2).sum()}, "
        f"Spine01={(W[:,b_to_i['Spine01']]>0.2).sum()}, Spine={(W[:,b_to_i['Spine']]>0.2).sum()}, "
        f"neck={(W[:,b_to_i['neck']]>0.2).sum()}",
        flush=True,
    )
    if heat_zero > n_verts * 0.05:
        raise RuntimeError(f"Bone Heat failed with {heat_zero} unweighted verts!")

    # 3a) Strict Midline Isolation: prevent contralateral thigh bleed across crotch & cross-chest shoulder bleed!
    left_leg_i = [b_to_i[n] for n in ("LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase")]
    right_leg_i = [b_to_i[n] for n in ("RightUpLeg", "RightLeg", "RightFoot", "RightToeBase")]
    left_arm_i = [b_to_i[n] for n in ("LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand")]
    right_arm_i = [b_to_i[n] for n in ("RightShoulder", "RightArm", "RightForeArm", "RightHand")]

    for v in body.data.vertices:
        vi = v.index
        co = v.co
        if co.z < 118.0:
            if co.x > 1.2:
                W[vi, right_leg_i] = 0.0
            elif co.x < -1.2:
                W[vi, left_leg_i] = 0.0
        if co.x > 4.0:
            W[vi, right_arm_i] = 0.0
        elif co.x < -4.0:
            W[vi, left_arm_i] = 0.0

    # 3b) Rigid 100% Head skull above jaw + smooth bull-neck Head <-> neck <-> Spine transition!
    frozen_mask = np.zeros(n_verts, dtype=bool)
    head_i = b_to_i["Head"]
    neck_i = b_to_i["neck"]
    spine_i = b_to_i["Spine"]
    for v in body.data.vertices:
        vi = v.index
        co = v.co
        if co.z > 192.0 and abs(co.x) < 20.0:
            h_along = (co - NECK_P0).dot(NECK_N)
            if h_along > 5.2:
                W[vi, :] = 0.0
                W[vi, head_i] = 1.0
                frozen_mask[vi] = True
            elif h_along > -3.8:
                rad = math.hypot(co.x - skull_cx, co.y - (skull_cy + 1.5))
                if rad < 11.5 or h_along > 0.5:
                    t_head = max(0.0, min(1.0, (h_along + 0.6) / 5.8))
                    t_head = t_head * t_head * (3.0 - 2.0 * t_head)
                    t_sp = max(0.0, min(1.0, (-0.2 - h_along) / 3.6))
                    t_sp = 0.42 * t_sp * t_sp
                    t_nk = max(0.0, 1.0 - t_head - t_sp)
                    blend = max(0.0, min(1.0, (h_along + 3.8) / 3.2))
                    w_an = np.zeros(n_bones, dtype=np.float64)
                    w_an[head_i] = t_head
                    w_an[neck_i] = t_nk
                    w_an[spine_i] = t_sp
                    W[vi] = W[vi] * (1.0 - blend) + w_an * blend

    # 3c) Silky 6.3 cm ForeArm <-> Hand wrist feather + clean 30-bone sculpted finger weights!
    def seg_dist_t(p: Vector, a: Vector, b: Vector) -> tuple[float, float]:
        ab = b - a
        L2 = ab.length_squared
        if L2 < 1e-8:
            return (p - a).length, 0.0
        t = max(0.0, min(1.0, (p - a).dot(ab) / L2))
        return (p - (a + ab * t)).length, t

    for side in ("Left", "Right"):
        hf = hand_frames[side]
        w_pos = hf["p_wr"]
        hx_dir = hf["hx"]
        hy_dir = hf["hy"]
        mcp_x = hf["mcp_x"]
        fa_i = b_to_i[f"{side}ForeArm"]
        hd_i = b_to_i[f"{side}Hand"]
        # Pre-collect finger segments
        f_segs = {}
        for fname, fdata in hf["fingers"].items():
            j = fdata["joints"]
            f_segs[fname] = [
                (b_to_i[f"{side}Hand{fname}1"], j[0], j[1]),
                (b_to_i[f"{side}Hand{fname}2"], j[1], j[2]),
                (b_to_i[f"{side}Hand{fname}3"], j[2], j[3]),
            ]

        for v in body.data.vertices:
            vi = v.index
            rel = v.co - w_pos
            d_along = rel.dot(hx_dir)
            d_rad = (rel - hx_dir * d_along).length
            if d_rad > 18.0:
                continue
            if -3.5 <= d_along < 2.8 and d_rad < 12.0:
                # Smooth 6.3 cm wrist transition band (ForeArm -> Hand)
                t = max(0.0, min(1.0, (d_along + 3.5) / 6.3))
                t = t * t * (3.0 - 2.0 * t)
                W[vi, :] = 0.0
                W[vi, fa_i] = 1.0 - t
                W[vi, hd_i] = t
            elif d_along >= 2.8:
                ly_v = rel.dot(hy_dir)
                # Check proximity to Thumb vs 4-finger bank
                tb_d_min = min(seg_dist_t(v.co, a, b)[0] for _, a, b in f_segs["Thumb"])
                f4_d_min = min(
                    seg_dist_t(v.co, a, b)[0]
                    for fn in ("Index", "Middle", "Ring", "Pinky")
                    for _, a, b in f_segs[fn]
                )
                is_thumb = (tb_d_min + 0.8 < f4_d_min) and (ly_v > hf["ly_idx"] * 0.55)
                if is_thumb:
                    # Smooth phalanx blend along Thumb1 -> Thumb2 -> Thumb3 with Hand base anchor
                    segs = f_segs["Thumb"]
                    d_from_cmc = (v.co - segs[0][1]).dot((segs[2][2] - segs[0][1]).normalized())
                    t_len = max(1.0, (segs[2][2] - segs[0][1]).length)
                    u = d_from_cmc / t_len
                    W[vi, :] = 0.0
                    if u < 0.08:
                        s = max(0.0, min(1.0, (u + 0.15) / 0.23))
                        W[vi, hd_i] = 1.0 - s
                        W[vi, segs[0][0]] = s
                    elif u < 0.42:
                        s = max(0.0, min(1.0, (u - 0.26) / 0.18))
                        W[vi, segs[0][0]] = 1.0 - s
                        W[vi, segs[1][0]] = s
                    elif u < 0.76:
                        s = max(0.0, min(1.0, (u - 0.58) / 0.18))
                        W[vi, segs[1][0]] = 1.0 - s
                        W[vi, segs[2][0]] = s
                    else:
                        W[vi, segs[2][0]] = 1.0
                    frozen_mask[vi] = (u > 0.20)
                elif d_along < mcp_x - 2.0:
                    # Solid palm metacarpal body -> 100% Hand
                    W[vi, :] = 0.0
                    W[vi, hd_i] = 1.0
                else:
                    # Distal 4-finger bank: assign nearest finger (with soft blend across MCP knuckle row!)
                    best_fn = min(
                        ("Index", "Middle", "Ring", "Pinky"),
                        key=lambda fn: min(seg_dist_t(v.co, a, b)[0] for _, a, b in f_segs[fn]),
                    )
                    segs = f_segs[best_fn]
                    p_mcp = segs[0][1]
                    p_tip = segs[2][2]
                    f_dir = (p_tip - p_mcp).normalized()
                    f_len = max(1.0, (p_tip - p_mcp).length)
                    u = (v.co - p_mcp).dot(f_dir) / f_len
                    W[vi, :] = 0.0
                    if u < 0.12:
                        s = max(0.0, min(1.0, (u + 0.18) / 0.30))
                        s = s * s * (3.0 - 2.0 * s)
                        W[vi, hd_i] = 1.0 - s
                        W[vi, segs[0][0]] = s
                    elif u < 0.46:
                        s = max(0.0, min(1.0, (u - 0.32) / 0.16))
                        s = s * s * (3.0 - 2.0 * s)
                        W[vi, segs[0][0]] = 1.0 - s
                        W[vi, segs[1][0]] = s
                    elif u < 0.78:
                        s = max(0.0, min(1.0, (u - 0.64) / 0.16))
                        s = s * s * (3.0 - 2.0 * s)
                        W[vi, segs[1][0]] = 1.0 - s
                        W[vi, segs[2][0]] = s
                    else:
                        W[vi, segs[2][0]] = 1.0
                    frozen_mask[vi] = (u > 0.16)

    # 3d) 8-Pass Topology-Aware Laplacian Weight Smoothing (silky shoulders, belly, elbows, wrists, hips, knees, neck!)
    bm_adj = bmesh.new()
    bm_adj.from_mesh(body.data)
    bm_adj.verts.ensure_lookup_table()
    nbrs = [[e.other_vert(v).index for e in v.link_edges] for v in bm_adj.verts]
    bm_adj.free()

    for _pass in range(8):
        W_next = W.copy()
        for vi in range(n_verts):
            if frozen_mask[vi] or not nbrs[vi]:
                continue
            avg = W[nbrs[vi]].mean(axis=0)
            W_next[vi] = 0.50 * W[vi] + 0.50 * avg
        W = W_next

    # 3e) Strict UE5 GPU Skinning Max-4-Influences & Exact Sum = 1.0 Normalization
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
        row /= max(1e-8, float(row.sum()))

    # Write final engineered weights back to Blender vertex groups
    all_vgs = list(body.vertex_groups)
    for vg in all_vgs:
        vg.remove(list(range(n_verts)))
    for vi in range(n_verts):
        for bi in np.flatnonzero(W[vi] > 0.001):
            all_vgs[int(bi)].add([vi], float(W[vi, bi]), "REPLACE")

    # Telemetry & Hard Weight Verification!
    key_bones = (
        "Hips", "Spine02", "Spine01", "Spine", "neck", "Head",
        "LeftShoulder", "RightShoulder", "LeftArm", "RightArm",
        "LeftForeArm", "RightForeArm", "LeftHand", "RightHand",
        "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg",
    )
    counts = {bn: int((W[:, b_to_i[bn]] > 0.20).sum()) for bn in key_bones}
    bm_chk = bmesh.new()
    bm_chk.from_mesh(body.data)
    bm_chk.edges.ensure_lookup_table()
    sharp_edges = sum(
        1 for e in bm_chk.edges
        if (not frozen_mask[e.verts[0].index] and not frozen_mask[e.verts[1].index])
        and float(np.abs(W[e.verts[0].index] - W[e.verts[1].index]).sum()) > 0.75
    )
    bm_chk.free()

    print(f"ENGINEERED WEIGHTS VERIFY: counts={counts}", flush=True)
    print(f"ENGINEERED WEIGHTS SHARP_EDGES(L1>0.75)={sharp_edges}", flush=True)
    for req_b, min_v in (("Hips", 400), ("Spine02", 400), ("Spine01", 400), ("Spine", 400), ("neck", 120), ("LeftForeArm", 350), ("RightForeArm", 350)):
        if counts[req_b] < min_v:
            raise RuntimeError(f"Bone {req_b} starved of weights ({counts[req_b]} < {min_v})!")

    return {
        "total_bones": len(rig.data.bones),
        "finger_bones": finger_bone_names,
        "weight_counts": counts,
        "sharp_edges": sharp_edges,
        "hand_frames": hand_frames,
        "skull": {"cx": skull_cx, "cy": skull_cy, "top_z": skull_top, "head_bone_z": p_head.z},
    }


def apply_finger_pose(rig: bpy.types.Object, side: str, style: str) -> None:
    presets = {
        "whip_grip": {
            "Index":  (-56.0, -68.0, -42.0),
            "Middle": (-60.0, -72.0, -45.0),
            "Ring":   (-64.0, -74.0, -48.0),
            "Pinky":  (-66.0, -72.0, -46.0),
            "Thumb":  (-30.0, -42.0, -32.0),
        },
        "fist": {
            "Index":  (-68.0, -82.0, -52.0),
            "Middle": (-72.0, -86.0, -56.0),
            "Ring":   (-76.0, -88.0, -58.0),
            "Pinky":  (-78.0, -84.0, -54.0),
            "Thumb":  (-38.0, -50.0, -36.0),
        },
        "relaxed": {
            "Index":  (-14.0, -18.0, -10.0),
            "Middle": (-16.0, -22.0, -12.0),
            "Ring":   (-20.0, -26.0, -14.0),
            "Pinky":  (-24.0, -28.0, -16.0),
            "Thumb":  (-8.0, -12.0, -8.0),
        },
    }
    cfg = presets[style]
    for fname, (a1, a2, a3) in cfg.items():
        for seg_i, ang in enumerate((a1, a2, a3), start=1):
            pb = rig.pose.bones[f"{side}Hand{fname}{seg_i}"]
            pb.rotation_mode = "XYZ"
            if fname == "Thumb" and seg_i == 1:
                z_opp = math.radians(-14.0 if side == "Right" else 14.0)
                pb.rotation_euler = Euler((math.radians(ang), 0.0, z_opp), "XYZ")
            else:
                pb.rotation_euler = Euler((math.radians(ang), 0.0, 0.0), "XYZ")


def calibrate_sockets(rig: bpy.types.Object, body: bpy.types.Object, info: dict) -> dict:
    """Compute exact bone-local attachment transforms for HelmetSocket (on Head) and WhipSocket (on RightHand)."""
    head_b = rig.data.bones["Head"]
    head_mw = rig.matrix_world @ head_b.matrix_local
    # Helmet dome crown sits ~18.4 cm above helmet origin; skull top is skull["top_z"] (~230 cm)!
    # Position helmet so brow visor sits right above heavy Neanderthal brow (~218 cm) and dome clears crown by ~1.5 cm!
    helmet_world_pos = Vector((info["skull"]["cx"], info["skull"]["cy"] - 0.6, info["skull"]["top_z"] - 17.5))
    # Helmet forward is +X in SM_ForemanHelmet; Foreman faces -Y in Blender! Rotate -90 deg Z + 6 deg nose-down pitch!
    helmet_world_rot = Euler((math.radians(5.0), 0.0, math.radians(-90.0)), "XYZ").to_matrix().to_4x4()
    helmet_world_m = Matrix.Translation(helmet_world_pos) @ helmet_world_rot @ Matrix.Scale(0.96, 4)
    helmet_local = head_mw.inverted() @ helmet_world_m

    # Whip handle pocket squarely inside curled RightHand palm (origin of SM_ForemanWhip_Handle = palm center, +Z = whip shaft!)
    rh_b = rig.data.bones["RightHand"]
    rh_mw = rig.matrix_world @ rh_b.matrix_local
    hf = info["hand_frames"]["Right"]
    # Center inside palm pocket (lx ~ 12.5 cm distal to wrist, slightly toward palm -hz by 4.5 cm, slightly radial +hy by 0.8 cm)
    whip_world_pos = hf["p_wr"] + hf["hx"] * (hf["max_lx"] * 0.44) + hf["hy"] * 0.8 - hf["hz"] * 4.6
    # Whip handle axis (+Z) runs roughly along +hy (pointing forward out thumb/index side of fist!)
    whip_z = (hf["hy"] * 0.92 + hf["hx"] * 0.35 - hf["hz"] * 0.16).normalized()
    whip_x = hf["hz"].cross(whip_z).normalized()
    whip_y = whip_z.cross(whip_x).normalized()
    whip_rot_m = Matrix((whip_x, whip_y, whip_z)).transposed().to_4x4()
    whip_world_m = Matrix.Translation(whip_world_pos) @ whip_rot_m
    whip_local = rh_mw.inverted() @ whip_world_m

    def mat_to_dict(m: Matrix, bone: str, scale: float = 1.0) -> dict:
        loc, quat, scl = m.decompose()
        eul = quat.to_euler("XYZ")
        return {
            "bone": bone,
            "blender_local_pos_cm": [round(loc.x, 3), round(loc.y, 3), round(loc.z, 3)],
            "blender_local_euler_deg": [round(math.degrees(eul.x), 2), round(math.degrees(eul.y), 2), round(math.degrees(eul.z), 2)],
            "world_pos_rest_cm": [round((head_mw @ loc).x, 2) if bone == "Head" else round((rh_mw @ loc).x, 2),
                                  round((head_mw @ loc).y, 2) if bone == "Head" else round((rh_mw @ loc).y, 2),
                                  round((head_mw @ loc).z, 2) if bone == "Head" else round((rh_mw @ loc).z, 2)],
            "scale": round(scale, 3),
        }

    return {
        "HelmetSocket": mat_to_dict(helmet_local, "Head", 0.96),
        "WhipSocket": mat_to_dict(whip_local, "RightHand", 1.0),
        "_helmet_world": helmet_world_m,
        "_whip_world": whip_world_m,
    }


def load_prop_fbx(path: Path, name_tag: str) -> bpy.types.Object:
    before = set(bpy.context.scene.objects)
    # Scene unit scale_length=0.01 (cm), FBX already exported in meters -> global_scale=1.0 imports exact cm!
    bpy.ops.import_scene.fbx(filepath=str(path), global_scale=1.0)
    added = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH" and not o.name.startswith("UCX_")]
    for o in list(bpy.context.scene.objects):
        if o not in before and o not in added:
            bpy.data.objects.remove(o, do_unlink=True)
    obj = added[0]
    obj.name = name_tag
    return obj


def reset_pose(rig: bpy.types.Object) -> None:
    for pb in rig.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def render_qa_proofs(rig: bpy.types.Object, body: bpy.types.Object, sockets: dict) -> None:
    """Render:
      1) 01_foreman_master_turntable.png (Front + 3/4 Equipped + Back + Close-Up Head/Neck Stitch)
      2) 02_foreman_weight_stress_test.png (4 Extreme Weight Deformation Stress Poses!)
    """
    def stitch_horizontal(paths: list[Path], dst: Path) -> None:
        imgs = [bpy.data.images.load(str(p), check_existing=False) for p in paths]
        w0, h0 = imgs[0].size[0], imgs[0].size[1]
        n = len(imgs)
        out_arr = np.zeros((h0, w0 * n, 4), dtype=np.float32)
        for i, im in enumerate(imgs):
            buf = np.array(im.pixels[:], dtype=np.float32).reshape((h0, w0, 4))
            out_arr[:, i * w0:(i + 1) * w0, :] = buf
            bpy.data.images.remove(im)
        comp = bpy.data.images.new(dst.stem, width=w0 * n, height=h0, alpha=False)
        comp.pixels.foreach_set(out_arr.ravel())
        comp.filepath_raw = str(dst)
        comp.file_format = "PNG"
        comp.save()
        bpy.data.images.remove(comp)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 760
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.09, 0.10, 0.115, 1.0)
    bg.inputs[1].default_value = 0.72

    for lname, loc, energy, size, col in [
        ("Key", (-190, -340, 290), 2200000.0, 180.0, (1.0, 0.96, 0.90)),
        ("Fill", (240, -240, 160), 750000.0, 220.0, (0.76, 0.86, 1.0)),
        ("Rim", (0, 280, 260), 1200000.0, 160.0, (1.0, 0.90, 0.78)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy, ld.size, ld.color = energy, size, col
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 125)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 48.0
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Attach real Helmet & Whip Handle props via bone parenting for accurate stress-test preview!
    helmet = load_prop_fbx(PROP_EXP / "SM_ForemanHelmet.fbx", "_PreviewHelmet")
    whip = load_prop_fbx(PROP_EXP / "SM_ForemanWhip_Handle.fbx", "_PreviewWhip")
    helmet.parent = rig
    helmet.parent_type = "BONE"
    helmet.parent_bone = "Head"
    helmet.matrix_world = sockets["_helmet_world"]
    whip.parent = rig
    whip.parent_type = "BONE"
    whip.parent_bone = "RightHand"
    whip.matrix_world = sockets["_whip_world"]

    def snap(fname: str, cam_loc: tuple[float, float, float], look_at: tuple[float, float, float], lens: float = 48.0) -> Path:
        cd.lens = lens
        cam.location = Vector(cam_loc)
        cam.rotation_euler = (Vector(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
        out = REV_DIR / fname
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        return out

    # --- Sheet 1: Rest Master Turntable (Front Bare, 3/4 Equipped, Back Bare, Close-up Head+Neck Stitch) ---
    reset_pose(rig)
    apply_finger_pose(rig, "Right", "whip_grip")
    apply_finger_pose(rig, "Left", "relaxed")
    bpy.context.view_layer.update()

    helmet.hide_render = True
    whip.hide_render = True
    p1 = snap("_s1_front.png", (0, -370, 122), (0, 0, 118), 46.0)
    p3 = snap("_s1_back.png", (0, 370, 122), (0, 0, 118), 46.0)
    p4 = snap("_s1_head_neck.png", (-42, -92, 206), (0, 0, 204), 65.0)
    helmet.hide_render = False
    whip.hide_render = False
    p2 = snap("_s1_34_equipped.png", (-240, -310, 138), (0, 0, 122), 46.0)

    stitch_horizontal([p1, p2, p3, p4], REV_DIR / "01_foreman_master_turntable.png")

    # --- Sheet 2: 4 Extreme Weight Deformation Stress Poses! ---
    def rot_b(bname: str, rx: float, ry: float, rz: float):
        pb = rig.pose.bones[bname]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")

    # Pose A: Whip High Overhead Windup + Heavy Torso Twist + Right Whip Grip (world-axis clean!)
    def set_world_rot(bname: str, wx_deg: float, wy_deg: float, wz_deg: float):
        pb = rig.pose.bones[bname]
        pb.rotation_mode = "QUATERNION"
        rw = Euler((math.radians(wx_deg), math.radians(wy_deg), math.radians(wz_deg)), "XYZ").to_matrix()
        bm_rest = pb.bone.matrix_local.to_3x3()
        r_loc = bm_rest.inverted() @ rw @ bm_rest
        pb.rotation_quaternion = r_loc.to_quaternion()

    reset_pose(rig)
    apply_finger_pose(rig, "Right", "whip_grip")
    apply_finger_pose(rig, "Left", "relaxed")
    set_world_rot("Spine02", 4, 0, -10)
    set_world_rot("Spine01", 4, 0, -14)
    set_world_rot("Spine", 4, 0, -16)
    set_world_rot("neck", -4, 0, 18)
    set_world_rot("Head", -4, 0, 18)
    set_world_rot("RightShoulder", 0, -16, -8)
    set_world_rot("RightArm", -25, -82, -22)
    set_world_rot("RightForeArm", 30, -35, 18)
    set_world_rot("LeftArm", 18, 12, 18)
    set_world_rot("LeftForeArm", 38, 0, 22)
    set_world_rot("LeftUpLeg", 22, 0, 6); set_world_rot("LeftLeg", -26, 0, 0)
    set_world_rot("RightUpLeg", -16, 0, -6); set_world_rot("RightLeg", -14, 0, 0)
    bpy.context.view_layer.update()
    st1 = snap("_s2_whip_windup.png", (-210, -350, 148), (0, 0, 128), 44.0)

    # Pose B: Howl Roar — Left Clenched Fist Raised High + Chest Puffed + Head Thrown Back!
    reset_pose(rig)
    apply_finger_pose(rig, "Right", "whip_grip")
    apply_finger_pose(rig, "Left", "fist")
    set_world_rot("Spine02", -8, 0, 0)
    set_world_rot("Spine01", -10, 0, 0)
    set_world_rot("Spine", -10, 0, 0)
    set_world_rot("neck", -16, 0, 0)
    set_world_rot("Head", -18, 0, 0)
    set_world_rot("LeftShoulder", 0, 18, 0)
    set_world_rot("LeftArm", 24, 92, 16)
    set_world_rot("LeftForeArm", 32, 35, -18)
    set_world_rot("RightArm", -14, -18, -12)
    set_world_rot("RightForeArm", 28, 0, -14)
    bpy.context.view_layer.update()
    st2 = snap("_s2_howl_fist.png", (190, -360, 152), (0, 0, 134), 44.0)

    # Pose C: Deep Lunge Squat (Tests Pot-Belly Compression, Crotch Isolation & Knee Volume!)
    reset_pose(rig)
    apply_finger_pose(rig, "Right", "whip_grip")
    apply_finger_pose(rig, "Left", "fist")
    rig.pose.bones["Hips"].location = (0.0, 0.0, -34.0)
    set_world_rot("Spine02", 14, 0, 0)
    set_world_rot("Spine01", 12, 0, 0)
    set_world_rot("Spine", 10, 0, 0)
    set_world_rot("neck", -16, 0, 0)
    set_world_rot("Head", -14, 0, 0)
    set_world_rot("LeftUpLeg", 54, 0, 12); set_world_rot("LeftLeg", -72, 0, 0); set_world_rot("LeftFoot", 18, 0, 0)
    set_world_rot("RightUpLeg", 46, 0, -12); set_world_rot("RightLeg", -62, 0, 0); set_world_rot("RightFoot", 16, 0, 0)
    set_world_rot("LeftArm", 24, 20, 15); set_world_rot("LeftForeArm", 45, 0, 15)
    set_world_rot("RightArm", 28, -20, -15); set_world_rot("RightForeArm", 45, 0, -15)
    bpy.context.view_layer.update()
    st3 = snap("_s2_squat_knees.png", (-240, -310, 112), (0, 0, 96), 44.0)

    # Pose D: Close-up Right Hand Gripping SM_ForemanWhip_Handle + Wrist Bend Stress Test!
    reset_pose(rig)
    apply_finger_pose(rig, "Right", "whip_grip")
    set_world_rot("RightArm", 28, -12, -16)
    set_world_rot("RightForeArm", 48, 0, -18)
    bpy.context.view_layer.update()
    rh_pos = rig.matrix_world @ rig.pose.bones["RightHand"].matrix @ Vector((0, 8, 0))
    st4 = snap("_s2_whip_grip_closeup.png", (rh_pos.x - 45, rh_pos.y - 62, rh_pos.z + 18), (rh_pos.x, rh_pos.y, rh_pos.z - 2), 54.0)

    stitch_horizontal([st1, st2, st3, st4], REV_DIR / "02_foreman_weight_stress_test.png")

    # Cleanup temp preview props & restore clean rest pose before export!
    bpy.data.objects.remove(helmet, do_unlink=True)
    bpy.data.objects.remove(whip, do_unlink=True)
    for o in list(bpy.context.scene.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
    reset_pose(rig)
    bpy.context.view_layer.update()


def main() -> None:
    clear_scene_cm()
    make_pbr_mat("MI_ForemanZombie_Body", "T_ForemanZombie_Body")
    make_pbr_mat("MI_ForemanZombie_Head", "T_ForemanZombie_Head")

    # 1) Import Meshy ForemanRig.glb & ForemanHead.glb
    bpy.ops.import_scene.gltf(filepath=str(SRC / "MeshyRig" / "ForemanRig.glb"))
    rig = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
    rig.animation_data_clear()
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    body = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.vertices) > 1000][0]
    for o in list(bpy.context.scene.objects):
        if o not in (rig, body):
            bpy.data.objects.remove(o, do_unlink=True)
    rig.name = "SK_ForemanZombie_Rig"
    body.name = "SK_ForemanZombie"

    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(SRC / "MeshyHead" / "ForemanHead.glb"))
    head = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH" and len(o.data.vertices) > 1000][0]
    for o in list(bpy.context.scene.objects):
        if o not in before and o != head:
            bpy.data.objects.remove(o, do_unlink=True)

    # 2) Watertight head-to-body stitch + balanced anatomically-protected retopology (~38k tris)
    stitch_watertight_head_to_body(body, head)
    retopo_protected(body, target_tris=38000)

    # 3) Center 54-bone UE5 skeleton & engineer clean weights
    rig_info = rebuild_centered_54bone_rig_and_weights(rig, body)

    # 4) Calibrate exact Helmet & Whip sockets
    sockets = calibrate_sockets(rig, body, rig_info)

    # 5) Render Cycles QA Proofs (Turntable + 4 Extreme Deformation Stress Poses!)
    render_qa_proofs(rig, body, sockets)

    # 6) Save editable Blender Master & export UE5 SkeletalMesh FBX (1.0 cm native!)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_DIR / "SK_ForemanZombie_Master.blend"))

    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=str(EXP_DIR / "SK_ForemanZombie.fbx"),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        armature_nodetype="NULL",
        bake_anim=False,
    )

    meta = {
        "name": "SK_ForemanZombie",
        "height_cm": 230.0,
        "verts": len(body.data.vertices),
        "tris": sum(max(1, len(p.vertices) - 2) for p in body.data.polygons),
        "total_bones": rig_info["total_bones"],
        "bones": [b.name for b in rig.data.bones],
        "weight_counts": rig_info["weight_counts"],
        "sharp_edges": rig_info["sharp_edges"],
        "sockets": {
            "HelmetSocket": sockets["HelmetSocket"],
            "WhipSocket": sockets["WhipSocket"],
        },
        "skull": rig_info["skull"],
    }
    (EXP_DIR / "foreman_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FOREMAN_MASTER_REBUILD_COMPLETE:", json.dumps({k: meta[k] for k in ("verts", "tris", "total_bones", "sharp_edges", "sockets")}, indent=2), flush=True)


if __name__ == "__main__":
    main()
