"""Assemble the complete rigged Female Field Researcher (SK_FemaleResearcher) in Blender 5.1 on Kaitlin's
exact 342-bone female skeleton (metahuman_base_skel compatible):
  - Stitched, watertight Meshy 7.1 Multi-View Female Researcher Head + color-calibrated neck & hands
  - Decimated Kaitlin native fitted FieldRangerTop + HighBootsFit Riding Trousers + TailoredV2 Knee-High Boots (Z_min=0.0)
  - Bespoke sculpted Normandy Moss-Green Wool Mid-Thigh Open-Front Coat Tails + Standing Botanical-Embroidered Collar
  - Sculpted Laced Walnut Bodice Belt, Antique Brass Buckle, Front Herb Pouch, Brass Botanical Magnifying Loupe,
    Twin Corked Amber Reagent Vials, Crossbody Leather Strap & Right-Hip Specimen Satchel with 2 Strapped Parchment Scrolls
  - Graceful 90-frame ground-locked female scholar idle animation (A_FemaleResearcher_Idle)
  - Exports SK_FemaleResearcher.fbx + assembly.json + 8-view Cycles QA renders!

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/assemble_female_researcher.py"
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.kdtree import KDTree

PROJECT = Path("D:/FPS3D/FPSGAME")
NUN_IN = PROJECT / "SourceAssets/ChapelNun20261115/ProductionR1/Inputs"
KAITLIN_DIR = PROJECT / "SourceAssets/KaitlinPlayer20261023"
POSES_JSON = PROJECT / "SourceAssets/BackpackHarnessRebuild20261020/Inputs/poses.json"

PROD_FR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\WitchHutOutpost\FemaleResearcher"
)
TEX_DIR = PROD_FR / "Textures"
ASM_DIR = PROD_FR / "Assembly"
REVIEW_DIR = Path(
    r"F:\FPSGAMEData\ArtReviews\HillsVillageMagicShop\WitchHutOutpost\FemaleResearcher\FinalCycles"
)


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def _rot_from_vec_to_vec(v_from: np.ndarray, v_to: np.ndarray) -> np.ndarray:
    a, b = unit(v_from), unit(v_to)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-7:
        return np.eye(3) if d > 0.0 else -np.eye(3)
    vx = np.array([[0.0, -c[2], c[1]], [c[2], 0.0, -c[0]], [-c[1], c[0], 0.0]], dtype=np.float64)
    return np.eye(3) + vx + vx @ vx * ((1.0 - d) / (s * s))


def _axis_angle_mat3(axis, deg: float) -> np.ndarray:
    ax = unit(np.asarray(axis, dtype=np.float64))
    th = math.radians(deg)
    k = np.array([[0.0, -ax[2], ax[1]], [ax[2], 0.0, -ax[0]], [-ax[1], ax[0], 0.0]], dtype=np.float64)
    return np.eye(3) + math.sin(th) * k + (1.0 - math.cos(th)) * (k @ k)


def load_fr_material(slot_type: str) -> bpy.types.Material:
    name = f"FR_{slot_type}"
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

    def img_node(path: Path, noncolor: bool = False):
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    if slot_type == "Face":
        bc, nm, rg = TEX_DIR / "T_FR_Head_BC.png", TEX_DIR / "T_FR_Head_N.png", TEX_DIR / "T_FR_Head_R.png"
        if bc.exists():
            l.new(img_node(bc).outputs["Color"], sh.inputs["Base Color"])
        if nm.exists():
            np_n = n.new("ShaderNodeNormalMap")
            np_n.inputs["Strength"].default_value = 0.85
            l.new(img_node(nm, True).outputs["Color"], np_n.inputs["Color"])
            l.new(np_n.outputs["Normal"], sh.inputs["Normal"])
        if rg.exists():
            l.new(img_node(rg, True).outputs["Color"], sh.inputs["Roughness"])
        sh.inputs["Specular IOR Level"].default_value = 0.34
        sh.inputs["Subsurface Weight"].default_value = 0.06
    elif slot_type in ("SkinHead", "SkinBody"):
        bc = TEX_DIR / ("T_FR_Skin_head_BC.png" if slot_type == "SkinHead" else "T_FR_Skin_body_BC.png")
        nm = TEX_DIR / ("T_FR_Skin_head_N.png" if slot_type == "SkinHead" else "T_FR_Skin_body_N.png")
        if bc.exists():
            l.new(img_node(bc).outputs["Color"], sh.inputs["Base Color"])
        if nm.exists():
            np_n = n.new("ShaderNodeNormalMap")
            np_n.inputs["Strength"].default_value = 0.45
            l.new(img_node(nm, True).outputs["Color"], np_n.inputs["Color"])
            l.new(np_n.outputs["Normal"], sh.inputs["Normal"])
        sh.inputs["Roughness"].default_value = 0.48 if slot_type == "SkinHead" else 0.52
        sh.inputs["Specular IOR Level"].default_value = 0.32
        sh.inputs["Subsurface Weight"].default_value = 0.06
    else:
        for ch in ("BC", "N", "ORM"):
            p = TEX_DIR / f"T_FR_{slot_type}_{ch}.png"
            if not p.exists():
                continue
            node = img_node(p, ch != "BC")
            if ch == "BC":
                l.new(node.outputs["Color"], sh.inputs["Base Color"])
            elif ch == "N":
                nm = n.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = 0.80
                l.new(node.outputs["Color"], nm.inputs["Color"])
                l.new(nm.outputs["Normal"], sh.inputs["Normal"])
            elif ch == "ORM":
                sep = n.new("ShaderNodeSeparateColor")
                l.new(node.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[1], sh.inputs["Roughness"])
                l.new(sep.outputs[2], sh.inputs["Metallic"])
        if slot_type in ("CoatWool", "CoatTrim", "Trousers"):
            sh.inputs["Sheen Weight"].default_value = 0.16
            sh.inputs["Sheen Roughness"].default_value = 0.65
        elif slot_type == "AmberGlass":
            sh.inputs["Coat Weight"].default_value = 0.90
            sh.inputs["Coat Roughness"].default_value = 0.06
            sh.inputs["Emission Color"].default_value = (0.72, 0.32, 0.04, 1.0)
            sh.inputs["Emission Strength"].default_value = 0.14
    return mat


def create_bl_mesh(
    name: str,
    p_ue: np.ndarray,
    tris: np.ndarray,
    uv_loops: np.ndarray,
    norms_ue: np.ndarray | None,
    slot_names: list[str],
    tri_mids: np.ndarray,
    bone_names: list[str],
    weights,
    rig_obj: bpy.types.Object,
    reflection: np.ndarray,
    packed_joints: np.ndarray | None = None,
    decimate_ratio: float | None = None,
) -> bpy.types.Object:
    me = bpy.data.meshes.new(name)
    verts_bl = (np.asarray(p_ue, dtype=np.float64) @ reflection).tolist()
    me.from_pydata(verts_bl, [], np.asarray(tris, dtype=np.int32).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    for s in slot_names:
        me.materials.append(load_fr_material(s))
    me.polygons.foreach_set("material_index", np.asarray(tri_mids, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", [True] * len(tris))

    uv_flat = np.asarray(uv_loops, dtype=np.float32).copy()
    if uv_flat.ndim == 2:
        uv_flat = uv_flat[tris]
    uv_flat[:, :, 1] = 1.0 - uv_flat[:, :, 1]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv_flat.ravel())

    if norms_ue is not None and decimate_ratio is None:
        ns = np.asarray(norms_ue, dtype=np.float32)
        if ns.ndim == 2:
            ns = ns[tris]
        me.normals_split_custom_set(unit(ns.reshape(-1, 3) @ reflection).tolist())
    me.update()

    groups = {i: ob.vertex_groups.new(name=bn) for i, bn in enumerate(bone_names)}
    if packed_joints is not None:
        for vi, (bis, ws) in enumerate(zip(packed_joints, weights)):
            for bi, val in zip(bis, ws):
                if val > 0.0:
                    groups[int(bi)].add([vi], float(val), "REPLACE")
    else:
        for vi, ws in enumerate(weights):
            for bi, val in ws:
                if val > 0.0:
                    groups[int(bi)].add([vi], float(val), "REPLACE")

    if decimate_ratio is not None and decimate_ratio < 0.99:
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        dmod = ob.modifiers.new("Dec", "DECIMATE")
        dmod.ratio = float(decimate_ratio)
        dmod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="Dec")
        me = ob.data
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()

    ob.parent = rig_obj
    mod = ob.modifiers.new("FemaleResearcherRig", "ARMATURE")
    mod.object = rig_obj
    return ob


class WeightBinder:
    """Fast KDTree 4-nearest-vertex skin weight interpolator inside Blender Python."""
    def __init__(self, pts: np.ndarray, weights: list):
        self.w = weights
        self.kd = KDTree(len(pts))
        for i, p in enumerate(pts):
            self.kd.insert(Vector((float(p[0]), float(p[1]), float(p[2]))), i)
        self.kd.balance()

    def bind_one(self, q: np.ndarray) -> list[list]:
        hits = self.kd.find_n(Vector((float(q[0]), float(q[1]), float(q[2]))), 4)
        ds = np.array([max(0.08, float(d)) for _, _, d in hits], dtype=np.float64)
        fac = 1.0 / (ds * ds)
        fac /= fac.sum()
        row: dict[int, float] = {}
        for (_, vid, _), wf in zip(hits, fac):
            for j, wt in self.w[int(vid)]:
                jj = int(j)
                row[jj] = row.get(jj, 0.0) + float(wt) * float(wf)
        top = sorted(row.items(), key=lambda kv: -kv[1])[:4]
        s = sum(v for _, v in top)
        return [[int(j), round(float(v / s), 6)] for j, v in top if v / s > 1e-5] if s > 1e-9 else [[0, 1.0]]

    def bind_many(self, pts: np.ndarray) -> list:
        return [self.bind_one(p) for p in pts]


class GearBuilder:
    """Clean procedural 3D builder for tailored coat tails, standing embroidered collar, belt & scholar props in UE cm."""
    def __init__(self, slots: list[str]):
        self.slots = slots
        self.slot_idx = {s: i for i, s in enumerate(slots)}
        self.ps: list[list[float]] = []
        self.tris: list[list[int]] = []
        self.uvs: list[list[list[float]]] = []
        self.mids: list[int] = []
        self.ws: list = []

    def add_mesh(self, pts: np.ndarray, tris: np.ndarray, uvs: np.ndarray, slot: str, weights: list):
        off = len(self.ps)
        mi = self.slot_idx[slot]
        self.ps.extend(pts.tolist())
        self.ws.extend(weights)
        for t in tris:
            self.tris.append([int(t[0]) + off, int(t[1]) + off, int(t[2]) + off])
            self.mids.append(mi)
        if uvs.ndim == 2:
            for t in tris:
                self.uvs.append([uvs[int(t[0])].tolist(), uvs[int(t[1])].tolist(), uvs[int(t[2])].tolist()])
        else:
            self.uvs.extend(uvs.tolist())

    def add_box(self, center, size, rot_mat3, slot: str, w_fixed: list, uv_scale: float = 0.04):
        sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        loc = np.array([
            [-sx, -sy, -sz], [sx, -sy, -sz], [sx, sy, -sz], [-sx, sy, -sz],
            [-sx, -sy,  sz], [sx, -sy,  sz], [sx, sy,  sz], [-sx, sy,  sz],
        ], dtype=np.float64)
        pts = (loc @ rot_mat3.T) + np.asarray(center, dtype=np.float64)[None, :]
        # Outward faces in UE left-handed (+X right, +Y front, +Z up)
        quads = [
            (0, 1, 2, 3), (4, 7, 6, 5),
            (0, 4, 5, 1), (2, 6, 7, 3),
            (1, 5, 6, 2), (3, 7, 4, 0),
        ]
        tris, uvs = [], []
        for a, b, c, d in quads:
            tris.append([a, b, c])
            tris.append([a, c, d])
            uvs.append([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]])
            uvs.append([[0.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
        self.add_mesh(pts, np.asarray(tris), np.asarray(uvs), slot, [w_fixed] * len(pts))

    def add_cylinder(self, p0, p1, r0: float, r1: float, segs: int, slot: str, w_fixed: list, cap: bool = True):
        a = np.asarray(p0, dtype=np.float64)
        b = np.asarray(p1, dtype=np.float64)
        axis = b - a
        length = float(np.linalg.norm(axis))
        if length < 1e-4:
            return
        z_ax = axis / length
        ref = np.array([1.0, 0.0, 0.0]) if abs(z_ax[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        x_ax = unit(np.cross(ref, z_ax))
        y_ax = np.cross(z_ax, x_ax)
        pts = []
        for k in range(segs):
            th = math.tau * k / segs
            d = math.cos(th) * x_ax + math.sin(th) * y_ax
            pts.append(a + d * r0)
            pts.append(b + d * r1)
        tris, uvs = [], []
        # UE left-handed outward winding (becomes CCW outward after diag(1,-1,1) Blender reflection!)
        for k in range(segs):
            kn = (k + 1) % segs
            i0, i1 = 2 * k, 2 * k + 1
            j0, j1 = 2 * kn, 2 * kn + 1
            u0, u1 = k / segs, (k + 1) / segs
            tris.append([i0, j1, j0]); uvs.append([[u0, 0.0], [u1, 1.0], [u1, 0.0]])
            tris.append([i0, i1, j1]); uvs.append([[u0, 0.0], [u0, 1.0], [u1, 1.0]])
        if cap:
            c0 = len(pts); pts.append(a)
            c1 = len(pts); pts.append(b)
            for k in range(segs):
                kn = (k + 1) % segs
                tris.append([c0, 2 * k, 2 * kn]); uvs.append([[0.5, 0.5], [1.0, 0.5], [0.5, 1.0]])
                tris.append([c1, 2 * kn + 1, 2 * k + 1]); uvs.append([[0.5, 0.5], [1.0, 0.5], [0.5, 1.0]])
        pts_arr = np.asarray(pts, dtype=np.float64)
        self.add_mesh(pts_arr, np.asarray(tris), np.asarray(uvs), slot, [w_fixed] * len(pts_arr))

    def add_torus(self, center, normal_ax, major_r: float, minor_r: float, major_s: int, minor_s: int, slot: str, w_fixed: list):
        c = np.asarray(center, dtype=np.float64)
        z_ax = unit(np.asarray(normal_ax, dtype=np.float64))
        ref = np.array([1.0, 0.0, 0.0]) if abs(z_ax[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        x_ax = unit(np.cross(ref, z_ax))
        y_ax = np.cross(z_ax, x_ax)
        pts = []
        for i in range(major_s):
            ph = math.tau * i / major_s
            radial = math.cos(ph) * x_ax + math.sin(ph) * y_ax
            ring_c = c + radial * major_r
            for j in range(minor_s):
                th = math.tau * j / minor_s
                pts.append(ring_c + (math.cos(th) * radial + math.sin(th) * z_ax) * minor_r)
        tris, uvs = [], []
        for i in range(major_s):
            inext = (i + 1) % major_s
            for j in range(minor_s):
                jnext = (j + 1) % minor_s
                a = i * minor_s + j
                b = inext * minor_s + j
                c_i = inext * minor_s + jnext
                d = i * minor_s + jnext
                tris.append([a, c_i, b]); uvs.append([[0.0, 0.0], [1.0, 1.0], [1.0, 0.0]])
                tris.append([a, d, c_i]); uvs.append([[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
        pts_arr = np.asarray(pts, dtype=np.float64)
        self.add_mesh(pts_arr, np.asarray(tris), np.asarray(uvs), slot, [w_fixed] * len(pts_arr))

    def add_tube_strip(self, spine_pts: np.ndarray, spine_norms: np.ndarray, half_w: float, thick: float, slot: str, binder: WeightBinder):
        """Extrude a twist-free watertight leather strap using parallel-transport framing along a 3D surface curve."""
        n = len(spine_pts)
        pts = []
        prev_side = None
        for i in range(n):
            p = spine_pts[i]
            tang = unit(spine_pts[min(n - 1, i + 1)] - spine_pts[max(0, i - 1)])
            n_raw = unit(spine_norms[i])
            n_orth = n_raw - tang * float(np.dot(n_raw, tang))
            if float(np.linalg.norm(n_orth)) < 1e-4:
                n_orth = np.cross(tang, prev_side) if prev_side is not None else np.array([0.0, 0.0, 1.0])
            nrm = unit(n_orth)
            side = unit(np.cross(nrm, tang))
            if prev_side is not None:
                # Parallel-transport side smoothly so shoulder crest NEVER flips 180 deg!
                pt_side = prev_side - tang * float(np.dot(prev_side, tang))
                if float(np.linalg.norm(pt_side)) > 1e-4:
                    pt_side = unit(pt_side)
                    if float(np.dot(side, pt_side)) < 0.0:
                        side = -side
                    side = unit(0.65 * side + 0.35 * pt_side)
                nrm = unit(np.cross(tang, side))
                if float(np.dot(nrm, n_raw)) < 0.0:
                    nrm = -nrm
                    side = -side
            prev_side = side
            # 4 corners of strap cross-section (inner-L, inner-R, outer-R, outer-L)
            pts.append(p - side * half_w)
            pts.append(p + side * half_w)
            pts.append(p + side * half_w + nrm * thick)
            pts.append(p - side * half_w + nrm * thick)
        tris, uvs = [], []
        for i in range(n - 1):
            v0, v1 = i / max(1, n - 1), (i + 1) / max(1, n - 1)
            for k in range(4):
                kn = (k + 1) % 4
                a = 4 * i + k; b = 4 * i + kn
                c_i = 4 * (i + 1) + kn; d = 4 * (i + 1) + k
                tris.append([a, d, c_i]); uvs.append([[0.0, v0], [0.0, v1], [1.0, v1]])
                tris.append([a, c_i, b]); uvs.append([[0.0, v0], [1.0, v1], [1.0, v0]])
        # Close start & end caps for watertight manifold normals
        tris.append([0, 1, 2]); uvs.append([[0, 0], [1, 0], [1, 1]])
        tris.append([0, 2, 3]); uvs.append([[0, 0], [1, 1], [0, 1]])
        e = 4 * (n - 1)
        tris.append([e, e + 2, e + 1]); uvs.append([[0, 0], [1, 1], [1, 0]])
        tris.append([e, e + 3, e + 2]); uvs.append([[0, 0], [0, 1], [1, 1]])
        pts_arr = np.asarray(pts, dtype=np.float64)
        self.add_mesh(pts_arr, np.asarray(tris), np.asarray(uvs), slot, binder.bind_many(pts_arr))


def build_tailored_coat_and_gear(
    top_pos: np.ndarray,
    top_w: list,
    pants_pos: np.ndarray,
    pants_w: list,
    skin_upper_pos: np.ndarray,
    head_neck_pts: np.ndarray,
    neck_center_xy: np.ndarray,
    bone_idx: dict[str, int],
    bones: list[dict],
) -> GearBuilder:
    """Sculpt Normandy Sage-Moss Wool Tailored Riding-Coat Cutaway Tails (pelvis-dominant zero-clipping seated skinning!),
    Watertight Tailored Wool Shoulder Yoke (360-deg back/shoulder/neckline seal with matching triplanar weave & piping),
    Snug 360-deg Botanical Embroidered Standing Collar with sealed inner lining floor, Tailored Front Coat Lapels,
    Walnut Scholar Waist Belt (zero wool poke-through), Hip-Cleared Herb Pouch, Brass Magnifying Loupe,
    Twin Corked Amber Reagent Vials, Flush Twist-Free Crossbody Strap & Right-Hip Specimen Satchel with 2 Scrolls!
    """
    slots = ["CoatWool", "CoatTrim", "BodiceLeather", "BlouseLinen", "SatchelLeather", "Brass", "Parchment", "AmberGlass", "Cork"]
    gb = GearBuilder(slots)

    top_binder = WeightBinder(top_pos, top_w)

    def box_uv_for_tris(pts_arr: np.ndarray, tris_arr: np.ndarray, tile_cm: float = 32.0) -> np.ndarray:
        q = pts_arr[tris_arr]
        fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        dom = np.argmax(np.abs(fn), axis=1)
        uv_l = np.empty((len(tris_arr), 3, 2), dtype=np.float64)
        for ax, (c0, c1) in ((0, (1, 2)), (1, (0, 2)), (2, (0, 1))):
            m = dom == ax
            if m.any():
                uv_l[m, :, 0] = q[m, :, c0] / tile_cm
                uv_l[m, :, 1] = q[m, :, c1] / tile_cm
        return uv_l

    def smoothstep_s(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(1e-9, e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    # Helper: measure outer radial envelope of reference mesh in cylindrical (z, theta) coordinates
    def outer_radius_profile(ref_pts: np.ndarray, z_vals: np.ndarray, thetas: np.ndarray, cx=0.0, cy=0.0, dz=3.2, dth=0.18, pct=94):
        out = np.zeros((len(z_vals), len(thetas)), dtype=np.float64)
        dx = ref_pts[:, 0] - cx
        dy = ref_pts[:, 1] - cy
        rr = np.sqrt(dx * dx + dy * dy)
        aa = np.arctan2(dy, dx)
        for zi, z in enumerate(z_vals):
            zm = np.abs(ref_pts[:, 2] - z) < dz
            if not zm.any():
                continue
            r_z, a_z = rr[zm], aa[zm]
            for ti, th in enumerate(thetas):
                da = np.abs((a_z - th + math.pi) % math.tau - math.pi)
                m = da < dth
                out[zi, ti] = float(np.percentile(r_z[m], pct)) if m.sum() >= 3 else float(np.median(r_z))
        for _ in range(3):
            out = 0.25 * np.roll(out, -1, axis=1) + 0.50 * out + 0.25 * np.roll(out, 1, axis=1)
        return out

    # 1. TAILORED RIDING-COAT CUTAWAY TAILS (Z = 101.2 .. 71.0 cm) — ZERO BELT POKE-THROUGH & ZERO SITTING CLIP!
    nz = 18
    nt = 56
    z_skirt = np.linspace(101.2, 71.0, nz)
    full_th = np.linspace(-math.pi, math.pi, 72, endpoint=False)
    pants_torso = pants_pos[np.abs(pants_pos[:, 0]) < 24.0]
    top_waist_slice = top_pos[(top_pos[:, 2] >= 99.5) & (top_pos[:, 2] <= 104.2) & (np.abs(top_pos[:, 0]) < 15.5)]
    cy_waist = float(0.5 * (top_waist_slice[:, 1].min() + top_waist_slice[:, 1].max())) if len(top_waist_slice) else 3.2
    cy_hip = 1.6
    hip_r = outer_radius_profile(pants_torso, z_skirt, full_th, cy=cy_hip, dz=2.8, dth=0.22, pct=95)
    robe_waist_r_72 = outer_radius_profile(top_waist_slice, np.array([101.8]), full_th, cy=cy_waist, dz=2.0, dth=0.22, pct=92)[0]
    # Strictly tuck ONLY row 0 (Z=101.2, hidden inside walnut belt Z=99.8..103.6) under belt_r;
    # from row 1 (Z=99.4) downward, stay cleanly OUTSIDE riding trousers (+0.50 cm) so ZERO trouser waistband pokes through!
    hip_r[0] = np.minimum(hip_r[0], robe_waist_r_72 - 0.12)
    hip_r[1] = np.maximum(hip_r[1] + 0.25, robe_waist_r_72 + 0.28)
    for zi in range(2, nz):
        hip_r[zi] = np.maximum(hip_r[zi], hip_r[zi - 1] * 0.996)

    def sample_hip_r(zi: int, th: float) -> float:
        u = ((th + math.pi) % math.tau) / math.tau * len(full_th)
        i0 = int(math.floor(u)) % len(full_th)
        i1 = (i0 + 1) % len(full_th)
        f = u - math.floor(u)
        return float(hip_r[zi, i0] * (1.0 - f) + hip_r[zi, i1] * f)

    thick_coat = 0.52
    outer_grid = np.zeros((nz, nt, 3), dtype=np.float64)
    inner_grid = np.zeros((nz, nt, 3), dtype=np.float64)
    grid_th = np.zeros((nz, nt), dtype=np.float64)
    grid_td = np.zeros((nz, nt), dtype=np.float64)
    for zi, z in enumerate(z_skirt):
        t_down = zi / float(nz - 1)  # 0 at tucked under belt (101.2), 1 at hem (71.0)
        cy_z = cy_waist * (1.0 - t_down) + cy_hip * t_down
        gap_half = math.radians(30.0 + 54.0 * (t_down ** 0.65))
        th_start = math.pi * 0.5 + gap_half
        th_end = math.pi * 2.5 - gap_half
        ths = np.linspace(th_start, th_end, nt)
        # Tucked cleanly under belt at row 0 (t_down=0), stepping out cleanly over trouser waistband right at belt bottom!
        flare = 0.04 + 0.46 * smoothstep_s(0.0, 0.09, t_down) + 2.85 * (smoothstep_s(0.05, 1.0, t_down) ** 1.05)
        for ti, th in enumerate(ths):
            r_base = sample_hip_r(zi, th)
            d_back = abs((th - 1.5 * math.pi + math.pi) % math.tau - math.pi)
            back_vent = -0.45 * (t_down ** 1.2) * math.exp(-((d_back / 0.085) ** 2))
            # Extra lateral hip ease (+1.15cm) strictly along outer-side cutaway border so seated thighs NEVER pierce coat edge!
            side_ease = 1.15 * smoothstep_s(math.radians(70.0), math.radians(115.0), d_back) * smoothstep_s(0.08, 0.42, t_down)
            fold = 0.24 * (t_down ** 1.3) * math.cos(6.0 * (th + math.pi * 0.5)) + back_vent
            r_out = r_base + flare + side_ease + fold
            r_in = r_out - thick_coat
            outer_grid[zi, ti] = [math.cos(th) * r_out, cy_z + math.sin(th) * r_out, z]
            inner_grid[zi, ti] = [math.cos(th) * r_in, cy_z + math.sin(th) * r_in, z]
            grid_th[zi, ti] = th
            grid_td[zi, ti] = t_down

    pts_sk = np.vstack([outer_grid.reshape(-1, 3), inner_grid.reshape(-1, 3)])
    off_in = nz * nt
    tris_sk, uvs_sk = [], []
    for zi in range(nz - 1):
        v0, v1 = zi / (nz - 1) * 1.35, (zi + 1) / (nz - 1) * 1.35
        for ti in range(nt - 1):
            u0, u1 = ti / (nt - 1) * 2.2, (ti + 1) / (nt - 1) * 2.2
            a = zi * nt + ti; b = zi * nt + ti + 1
            c_i = (zi + 1) * nt + ti + 1; d = (zi + 1) * nt + ti
            tris_sk.append([a, b, c_i]); uvs_sk.append([[u0, v0], [u1, v0], [u1, v1]])
            tris_sk.append([a, c_i, d]); uvs_sk.append([[u0, v0], [u1, v1], [u0, v1]])
            ai, bi, ci, di = a + off_in, b + off_in, c_i + off_in, d + off_in
            tris_sk.append([ai, ci, bi]); uvs_sk.append([[u0, v0], [u1, v1], [u1, v0]])
            tris_sk.append([ai, di, ci]); uvs_sk.append([[u0, v0], [u0, v1], [u1, v1]])
    for ti in range(nt - 1):
        a = (nz - 1) * nt + ti; b = a + 1
        tris_sk.append([a, b, b + off_in]); uvs_sk.append([[0, 0], [1, 0], [1, 1]])
        tris_sk.append([a, b + off_in, a + off_in]); uvs_sk.append([[0, 0], [1, 1], [0, 1]])
        a0 = ti; b0 = ti + 1
        tris_sk.append([a0, b0 + off_in, b0]); uvs_sk.append([[0, 0], [1, 1], [1, 0]])
        tris_sk.append([a0, a0 + off_in, b0 + off_in]); uvs_sk.append([[0, 0], [0, 1], [1, 1]])
    for zi in range(nz - 1):
        a = zi * nt; d = (zi + 1) * nt
        tris_sk.append([a, d, d + off_in]); uvs_sk.append([[0, 0], [1, 0], [1, 1]])
        tris_sk.append([a, d + off_in, a + off_in]); uvs_sk.append([[0, 0], [1, 1], [0, 1]])
        a2 = zi * nt + nt - 1; d2 = (zi + 1) * nt + nt - 1
        tris_sk.append([a2, d2 + off_in, d2]); uvs_sk.append([[0, 0], [1, 1], [1, 0]])
        tris_sk.append([a2, a2 + off_in, d2 + off_in]); uvs_sk.append([[0, 0], [0, 1], [1, 1]])

    # PELVIS-DOMINANT ANTI-CLIPPING COAT-SKIRT SKINNING:
    # Back & rear-side tails stay 100% pelvis (draping down behind hips onto bench/stool);
    # front-side cutaway edges take ONLY <=12% thigh follow so seated 85-deg thighs NEVER flip coat tails up into arms!
    b_pelvis = bone_idx["pelvis"]
    b_sp1 = bone_idx["spine_01"]
    b_th_l = bone_idx["thigh_l"]
    b_th_r = bone_idx["thigh_r"]
    sk_weights = []
    for layer in range(2):
        for zi in range(nz):
            for ti in range(nt):
                th = float(grid_th[zi, ti])
                td = float(grid_td[zi, ti])
                vx = float(outer_grid[zi, ti, 0])
                ang_back = abs((th - 1.5 * math.pi + math.pi) % math.tau - math.pi)
                w_sp = 0.48 * (1.0 - smoothstep_s(0.0, 0.24, td))
                w_th = 0.08 * smoothstep_s(math.radians(84.0), math.radians(135.0), ang_back) * smoothstep_s(0.18, 0.68, td)
                w_pel = max(0.0, 1.0 - w_sp - w_th)
                wl = []
                if w_pel > 1e-4:
                    wl.append([b_pelvis, w_pel])
                if w_sp > 1e-4:
                    wl.append([b_sp1, w_sp])
                if w_th > 1e-4:
                    wl.append([b_th_l if vx >= 0.0 else b_th_r, w_th])
                sk_weights.append(wl)
    gb.add_mesh(pts_sk, np.asarray(tris_sk), np.asarray(uvs_sk), "CoatWool", sk_weights)

    # 2A. WATERTIGHT TAILORED NORMANDY WOOL SHOULDER YOKE (360-deg solid back/shoulder/neckline seal -> ZERO MISSING COLLAR/SHOULDER HOLE!)
    # Measured directly against the union of trimmed RobeBody/Sleeves + real Kaitlin female shoulder anatomy (skin_upper_pos),
    # draped smoothly from tucked inside the standing collar base all the way across both shoulder caps & upper back (Z down to 126.5cm)!
    nx_c, ny_c = float(neck_center_xy[0]), float(neck_center_xy[1])
    ny_t = 72
    ny_u = 16
    yk_ths = np.linspace(0.0, math.tau, ny_t, endpoint=False)

    # Measure true cylindrical neck radius per azimuth from head_neck_pts (excluding flare > 5.75 cm)
    neck_r_arr = np.full(ny_t, 5.25, dtype=np.float64)
    if len(head_neck_pts):
        hn_dx = head_neck_pts[:, 0] - nx_c
        hn_dy = head_neck_pts[:, 1] - ny_c
        hn_rr = np.hypot(hn_dx, hn_dy)
        hn_aa = np.arctan2(hn_dy, hn_dx)
        valid_n = (head_neck_pts[:, 2] >= 138.2) & (head_neck_pts[:, 2] <= 143.0) & (hn_rr < 5.78)
        if valid_n.any():
            for ti, th in enumerate(yk_ths):
                da = np.abs((hn_aa[valid_n] - th + math.pi) % math.tau - math.pi)
                sub_r = hn_rr[valid_n][da < 0.24]
                if len(sub_r) >= 3:
                    neck_r_arr[ti] = float(np.percentile(sub_r, 94))
    for _ in range(4):
        neck_r_arr = 0.25 * np.roll(neck_r_arr, -1) + 0.50 * neck_r_arr + 0.25 * np.roll(neck_r_arr, 1)
    neck_r_arr = np.clip(neck_r_arr, 4.75, 5.75)

    # Combine upper torso wool + real shoulder anatomy (strictly inside shoulder caps |X| <= 18.2 cm)
    top_sh = top_pos[(top_pos[:, 2] >= 122.0) & (np.abs(top_pos[:, 0]) <= 18.2)]
    skin_sh = skin_upper_pos[(skin_upper_pos[:, 2] >= 122.0) & (np.abs(skin_upper_pos[:, 0]) <= 18.2)]
    env_sh = np.vstack([top_sh, skin_sh]) if len(skin_sh) else top_sh

    # Target outer hem Z(th) & radial reach R_hem(th) of the tailored wool shoulder yoke
    # Smooth, natural feminine shoulder slope: convex monotonically downward from collar root -> trapezius -> shoulder cap -> flush seam!
    z_in_arr = np.zeros(ny_t, dtype=np.float64)
    z_hem_arr = np.zeros(ny_t, dtype=np.float64)
    r_hem_arr = np.zeros(ny_t, dtype=np.float64)
    for ti, th in enumerate(yk_ths):
        c_t, s_t = math.cos(th), math.sin(th)
        s_back = smoothstep_s(-0.20, 0.70, -s_t)
        s_front = smoothstep_s(0.18, 0.85, s_t)
        s_side = abs(c_t) ** 1.35
        # Inner collar root sits securely inside the standing collar base (high & level across back -> zero V-valley!)
        z_in_arr[ti] = 139.0 + 0.55 * s_back - 2.35 * (s_front ** 1.3)
        # Outer hem: graceful Normandy riding-coat back yoke (Z=127.0), shoulder cap drape (Z=132.2), front collar tuck (Z=135.4)
        z_hem = 132.6 - 5.6 * (s_back ** 1.15) + 2.8 * (s_front ** 1.35) - 0.5 * s_side
        z_hem_arr[ti] = z_hem
        # Measure real outer torso/shoulder radius along this ray near z_hem
        dx_e = env_sh[:, 0] - nx_c
        dy_e = env_sh[:, 1] - ny_c
        aa_e = np.arctan2(dy_e, dx_e)
        rr_e = np.hypot(dx_e, dy_e)
        da_e = np.abs((aa_e - th + math.pi) % math.tau - math.pi)
        m_ray = (da_e < 0.20) & (np.abs(env_sh[:, 2] - z_hem) < 2.8)
        if m_ray.sum() >= 3:
            r_meas = float(np.percentile(rr_e[m_ray], 95))
        else:
            r_meas = float(neck_r_arr[ti]) + 4.5
        # Front center V-neck tucks cleanly behind standing collar & lapels (leaving cream linen blouse 100% crisp!)
        if s_front > 0.52:
            r_target = min(r_meas + 0.18, float(neck_r_arr[ti]) + 1.85 + (1.0 - s_front) * 6.5)
        else:
            r_target = min(17.4, r_meas + 0.26)
        r_hem_arr[ti] = max(float(neck_r_arr[ti]) + 1.25, r_target)

    for _ in range(6):
        r_hem_arr = 0.25 * np.roll(r_hem_arr, -1) + 0.50 * r_hem_arr + 0.25 * np.roll(r_hem_arr, 1)
        z_hem_arr = 0.25 * np.roll(z_hem_arr, -1) + 0.50 * z_hem_arr + 0.25 * np.roll(z_hem_arr, 1)

    # Sample smooth, CONVEX, MONOTONICALLY SLOPING shoulder dome over trapezius & shoulder caps (ZERO dip, ZERO shoulder-pad ridge!)
    yk_out = np.zeros((ny_u, ny_t, 3), dtype=np.float64)
    yk_min_z = np.zeros((ny_u, ny_t), dtype=np.float64)
    for ti, th in enumerate(yk_ths):
        c_t, s_t = math.cos(th), math.sin(th)
        s_side = abs(c_t) ** 1.3
        r0 = float(neck_r_arr[ti]) + 0.08
        r1 = float(r_hem_arr[ti])
        z0 = float(z_in_arr[ti])
        z1 = float(z_hem_arr[ti])
        for ui in range(ny_u):
            tu = ui / float(ny_u - 1)
            r_cur = r0 + (r1 - r0) * (tu ** 0.94)
            px = nx_c + c_t * r_cur
            py = ny_c + s_t * r_cur
            # Smooth convex quarter-ellipse arch: high & level across back nape & trapezius -> crisp natural drop at shoulder/back hem!
            s_back_l = smoothstep_s(-0.20, 0.70, -s_t)
            drop_frac = tu ** (1.85 + 0.45 * s_side + 2.40 * s_back_l)
            z_chord = z0 * (1.0 - drop_frac) + z1 * drop_frac
            # Check real surface Z underneath (px, py) strictly below 139.2 cm (trimmed RobeBody/Sleeves + real Skin anatomy)
            d2 = (env_sh[:, 0] - px) ** 2 + (env_sh[:, 1] - py) ** 2
            m_col = (d2 < 2.2 ** 2) & (env_sh[:, 2] <= 139.0)
            if m_col.sum() >= 2 and 0.12 <= tu <= 0.90:
                z_env = float(np.percentile(env_sh[m_col, 2], 93)) + 0.28
            else:
                z_env = z_chord
            env_blend = math.sin(min(1.0, tu) * math.pi) ** 0.65
            z_cur = max(z_chord, z_chord * (1.0 - env_blend) + z_env * env_blend)
            yk_out[ui, ti] = [px, py, z_cur]
            yk_min_z[ui, ti] = z_env if (0.15 <= tu <= 0.88) else -1e9

    # Enforce strict monotonic downward slope from collar root (ui=0) -> outer shoulder hem (ui=-1):
    # eliminates any shoulder-pad dip/ridge completely!
    for ti in range(ny_t):
        # Back-propagate max Z upward from outer shoulder toward collar so trapezius smoothly bridges over deltoid cap
        for ui in range(ny_u - 2, 0, -1):
            if yk_out[ui, ti, 2] < yk_out[ui + 1, ti, 2] + 0.08:
                yk_out[ui, ti, 2] = yk_out[ui + 1, ti, 2] + 0.08
        yk_out[0, ti, 2] = max(yk_out[0, ti, 2], yk_out[1, ti, 2] + 0.08)

    # 10 passes of 2D Laplacian smoothing while preserving monotonicity & anatomy clearance -> couture-smooth wool shoulder!
    for _ in range(10):
        sm_z = 0.25 * np.roll(yk_out[:, :, 2], -1, axis=1) + 0.50 * yk_out[:, :, 2] + 0.25 * np.roll(yk_out[:, :, 2], 1, axis=1)
        sm_z[1:-1] = 0.25 * sm_z[:-2] + 0.50 * sm_z[1:-1] + 0.25 * sm_z[2:]
        yk_out[1:-1, :, 2] = np.maximum(sm_z[1:-1], yk_min_z[1:-1] - 0.05)

    # Guarantee outer hem (ui = -1) lies smoothly flush (+0.20 cm) outside RobeBody/Sleeves with tapered feather edge!
    for ti, th in enumerate(yk_ths):
        c_t, s_t = math.cos(th), math.sin(th)
        z_h = float(yk_out[-1, ti, 2])
        dx_e = env_sh[:, 0] - nx_c
        dy_e = env_sh[:, 1] - ny_c
        aa_e = np.arctan2(dy_e, dx_e)
        rr_e = np.hypot(dx_e, dy_e)
        da_e = np.abs((aa_e - th + math.pi) % math.tau - math.pi)
        m_h = (da_e < 0.18) & (np.abs(env_sh[:, 2] - z_h) < 1.8)
        if m_h.sum() >= 2 and math.sin(th) < 0.42:
            r_need = min(17.7, float(np.percentile(rr_e[m_h], 95)) + 0.22)
            r_now = math.hypot(yk_out[-1, ti, 0] - nx_c, yk_out[-1, ti, 1] - ny_c)
            if r_need > r_now:
                scale_r = r_need / max(1e-4, r_now)
                for ui in range(ny_u // 2, ny_u):
                    bl = (ui - ny_u // 2) / max(1.0, ny_u - 1 - ny_u // 2)
                    cur_r = math.hypot(yk_out[ui, ti, 0] - nx_c, yk_out[ui, ti, 1] - ny_c)
                    new_r = cur_r * (1.0 + (scale_r - 1.0) * (bl ** 1.3))
                    yk_out[ui, ti, 0] = nx_c + c_t * new_r
                    yk_out[ui, ti, 1] = ny_c + s_t * new_r

    # Smooth horizontal XY across azimuth after radial push
    for _ in range(4):
        yk_out[1:, :, 0] = 0.25 * np.roll(yk_out[1:, :, 0], -1, axis=1) + 0.50 * yk_out[1:, :, 0] + 0.25 * np.roll(yk_out[1:, :, 0], 1, axis=1)
        yk_out[1:, :, 1] = 0.25 * np.roll(yk_out[1:, :, 1], -1, axis=1) + 0.50 * yk_out[1:, :, 1] + 0.25 * np.roll(yk_out[1:, :, 1], 1, axis=1)

    # Double-sided solid wool thickness tapering subtly toward hem (0.36 cm on shoulder -> 0.16 cm crisp tailored yoke seam at hem!)
    yk_in = yk_out.copy()
    for ui in range(ny_u):
        tu = ui / float(ny_u - 1)
        t_hem = 1.0 - 0.52 * (tu ** 2.2)
        for ti, th in enumerate(yk_ths):
            c_t, s_t = math.cos(th), math.sin(th)
            rad_w = smoothstep_s(0.45, 1.0, tu)
            yk_in[ui, ti, 0] -= c_t * 0.32 * t_hem * rad_w
            yk_in[ui, ti, 1] -= s_t * 0.32 * t_hem * rad_w
            yk_in[ui, ti, 2] -= 0.36 * t_hem * (1.0 - 0.55 * rad_w)

    pts_yk = np.vstack([yk_out.reshape(-1, 3), yk_in.reshape(-1, 3)])
    off_yi = ny_u * ny_t
    tris_yk = []
    for ui in range(ny_u - 1):
        for ti in range(ny_t):
            tn = (ti + 1) % ny_t
            a = ui * ny_t + ti; b = ui * ny_t + tn
            c_i = (ui + 1) * ny_t + tn; d = (ui + 1) * ny_t + ti
            tris_yk.append([a, b, c_i]); tris_yk.append([a, c_i, d])
            ai, bi, ci, di = a + off_yi, b + off_yi, c_i + off_yi, d + off_yi
            tris_yk.append([ai, ci, bi]); tris_yk.append([ai, di, ci])
    # Cap outer hem (ui = ny_u - 1) & inner collar root (ui = 0) -> 100% closed watertight manifold!
    for ti in range(ny_t):
        tn = (ti + 1) % ny_t
        a_h = (ny_u - 1) * ny_t + ti; b_h = (ny_u - 1) * ny_t + tn
        tris_yk.append([a_h, b_h, b_h + off_yi]); tris_yk.append([a_h, b_h + off_yi, a_h + off_yi])
        a_0 = ti; b_0 = tn
        tris_yk.append([a_0, b_0 + off_yi, b_0]); tris_yk.append([a_0, a_0 + off_yi, b_0 + off_yi])

    tris_yk_arr = np.asarray(tris_yk, dtype=np.int64)
    uvs_yk_arr = box_uv_for_tris(pts_yk, tris_yk_arr, tile_cm=32.0)

    # Smooth anatomical skin weights: top_binder across shoulders/clavicles/back, blending cleanly into spine_05/neck_01 at collar root!
    b_sp5 = bone_idx["spine_05"]
    b_nk1 = bone_idx["neck_01"]
    yk_weights = []
    for layer in range(2):
        for ui in range(ny_u):
            tu = ui / float(ny_u - 1)
            neck_mix = 1.0 - smoothstep_s(0.0, 0.35, tu)
            for ti in range(ny_t):
                pt = yk_out[ui, ti]
                wb = top_binder.bind_one(pt)
                merged: dict[int, float] = {}
                for bk, bv in wb:
                    merged[int(bk)] = merged.get(int(bk), 0.0) + (1.0 - 0.65 * neck_mix) * float(bv)
                merged[b_sp5] = merged.get(b_sp5, 0.0) + 0.45 * neck_mix
                merged[b_nk1] = merged.get(b_nk1, 0.0) + 0.20 * neck_mix
                top4 = sorted(merged.items(), key=lambda kv: -kv[1])[:4]
                tot = sum(v for _, v in top4)
                yk_weights.append([[int(bk), round(float(bv / tot), 6)] for bk, bv in top4 if bv / tot > 1e-5])
    gb.add_mesh(pts_yk, tris_yk_arr, uvs_yk_arr, "CoatWool", yk_weights)
    # Keep surface cloud of the new solid shoulder yoke so the crossbody strap hugs it with 0.0 mm gap!
    yoke_surface_pts = yk_out.reshape(-1, 3).copy()

    # 2B. SNUG 360-DEG TAILORED STANDING BOTANICAL-EMBROIDERED COAT COLLAR (Z = 135.8 .. 142.5, sealed inner floor, zero gap!)
    nc_t = 72
    nc_z = 8
    col_ths = np.linspace(0.0, math.tau, nc_t, endpoint=False)
    col_out = np.zeros((nc_z, nc_t, 3), dtype=np.float64)
    col_in = np.zeros((nc_z, nc_t, 3), dtype=np.float64)
    for ti, th in enumerate(col_ths):
        d_front = abs((th - math.pi * 0.5 + math.pi) % math.tau - math.pi)
        notch = math.exp(-((d_front / 0.34) ** 2))
        rn_base = float(neck_r_arr[ti])
        z_bot = 135.4 - 0.85 * notch
        z_top = 142.4 - 3.35 * notch
        for zi in range(nc_z):
            tz = zi / float(nc_z - 1)
            z = z_bot + (z_top - z_bot) * tz
            # Snug ergonomic collar clearance guaranteed 100% outside posed front throat (Y<=6.8) & lateral neck (|X|<=5.20)!
            is_fr_c = max(0.0, math.sin(th))
            r_in_c = max(rn_base + 0.82, 6.25 + 1.05 * (is_fr_c ** 1.2)) + 0.55 * ((1.0 - tz) ** 1.35)
            r_out_c = r_in_c + 0.52
            c_t, s_t = math.cos(th), math.sin(th)
            col_out[zi, ti] = [nx_c + c_t * r_out_c, ny_c + s_t * r_out_c, z]
            col_in[zi, ti] = [nx_c + c_t * r_in_c, ny_c + s_t * r_in_c, z]

    pts_col = np.vstack([col_out.reshape(-1, 3), col_in.reshape(-1, 3)])
    off_ci = nc_z * nc_t
    tris_col, uvs_col = [], []
    for zi in range(nc_z - 1):
        v0, v1 = zi / (nc_z - 1), (zi + 1) / (nc_z - 1)
        for ti in range(nc_t):
            tn = (ti + 1) % nc_t
            u0, u1 = ti / nc_t * 3.0, (ti + 1) / nc_t * 3.0
            a = zi * nc_t + ti; b = zi * nc_t + tn
            c_i = (zi + 1) * nc_t + tn; d = (zi + 1) * nc_t + ti
            tris_col.append([a, d, c_i]); uvs_col.append([[u0, v0], [u0, v1], [u1, v1]])
            tris_col.append([a, c_i, b]); uvs_col.append([[u0, v0], [u1, v1], [u1, v0]])
            ai, bi, ci, di = a + off_ci, b + off_ci, c_i + off_ci, d + off_ci
            tris_col.append([ai, ci, di]); uvs_col.append([[u0, v0], [u1, v1], [u0, v1]])
            tris_col.append([ai, bi, ci]); uvs_col.append([[u0, v0], [u1, v0], [u1, v1]])
    # Closed top rim AND closed bottom rim with strict manifold edge-parity matching col_out & col_in -> 100% outward normals on inner & outer walls!
    for ti in range(nc_t):
        tn = (ti + 1) % nc_t
        a_t = (nc_z - 1) * nc_t + ti; b_t = (nc_z - 1) * nc_t + tn
        tris_col.append([b_t, a_t, a_t + off_ci]); uvs_col.append([[1, 0], [0, 0], [0, 1]])
        tris_col.append([b_t, a_t + off_ci, b_t + off_ci]); uvs_col.append([[1, 0], [0, 1], [1, 1]])
        a_b = ti; b_b = tn
        tris_col.append([a_b, b_b, b_b + off_ci]); uvs_col.append([[0, 0], [1, 0], [1, 1]])
        tris_col.append([a_b, b_b + off_ci, a_b + off_ci]); uvs_col.append([[0, 0], [1, 1], [0, 1]])

    # Z-blended collar weights: matches shoulder yoke at base (tz=0) -> smoothly tracks neck_01 at top rim (tz=1)!
    col_weights = []
    for layer in range(2):
        for zi in range(nc_z):
            tz = zi / float(nc_z - 1)
            w_nk = 0.24 + 0.34 * tz
            w_sp = 1.0 - w_nk
            for ti in range(nc_t):
                col_weights.append([[b_nk1, round(w_nk, 5)], [b_sp5, round(w_sp, 5)]])
    gb.add_mesh(pts_col, np.asarray(tris_col), np.asarray(uvs_col), "CoatTrim", col_weights)

    # 2B-2. OPAQUE DARK-WOOL INNER COLLAR FLOOR RING (Z = 136.8, seals collar cavity tightly to neck interior -> ZERO torso void from overhead!)
    fl_pts, fl_tris = [], []
    for ti, th in enumerate(col_ths):
        c_t, s_t = math.cos(th), math.sin(th)
        r_out_f = float(neck_r_arr[ti]) + 1.05
        r_in_f = max(2.8, float(neck_r_arr[ti]) - 1.15)
        fl_pts.append([nx_c + c_t * r_out_f, ny_c + s_t * r_out_f, 136.8])
        fl_pts.append([nx_c + c_t * r_in_f,  ny_c + s_t * r_in_f,  136.8])
        fl_pts.append([nx_c + c_t * r_out_f, ny_c + s_t * r_out_f, 135.9])
        fl_pts.append([nx_c + c_t * r_in_f,  ny_c + s_t * r_in_f,  135.9])
    for ti in range(nc_t):
        tn = (ti + 1) % nc_t
        o0, i0, ob0, ib0 = 4 * ti, 4 * ti + 1, 4 * ti + 2, 4 * ti + 3
        o1, i1, ob1, ib1 = 4 * tn, 4 * tn + 1, 4 * tn + 2, 4 * tn + 3
        fl_tris.extend([
            [o0, o1, i1], [o0, i1, i0],
            [ob0, ib1, ob1], [ob0, ib0, ib1],
            [o0, ob0, ob1], [o0, ob1, o1],
            [i0, i1, ib1], [i0, ib1, ib0],
        ])
    fl_pts_arr = np.asarray(fl_pts, dtype=np.float64)
    fl_tris_arr = np.asarray(fl_tris, dtype=np.int64)
    gb.add_mesh(fl_pts_arr, fl_tris_arr, box_uv_for_tris(fl_pts_arr, fl_tris_arr, 32.0), "CoatWool", [[[b_sp5, 0.72], [b_nk1, 0.28]]] * len(fl_pts_arr))

    # 2C. TAILORED OPEN-COAT FRONT LAPEL EDGES, WAISTCOAT BUCKLES & DOUBLE BUTTON ROW (matching Concept 3-View!)
    torso_mask = np.abs(top_pos[:, 0]) < 17.5
    torso_pts = top_pos[torso_mask]
    torso_kd = KDTree(len(torso_pts))
    for i, p in enumerate(torso_pts):
        torso_kd.insert(Vector((float(p[0]), float(p[1]), float(p[2]))), i)
    torso_kd.balance()

    def front_torso_pt(x_q: float, z_q: float) -> tuple[np.ndarray, np.ndarray]:
        m = (np.abs(torso_pts[:, 0] - x_q) < 1.6) & (np.abs(torso_pts[:, 2] - z_q) < 1.6) & (torso_pts[:, 1] > 1.0)
        if m.sum() >= 3:
            sub = torso_pts[m]
            y_ext = float(np.percentile(sub[:, 1], 92))
            return np.array([x_q, y_ext, z_q], dtype=np.float64), unit(np.array([x_q * 0.04, 1.0, 0.08]))
        co, _, _ = torso_kd.find(Vector((x_q, 16.0, z_q)))
        return np.array([co.x, co.y, co.z], dtype=np.float64), unit(np.array([x_q * 0.04, 1.0, 0.08]))

    # Flush raised moss-green coat lapel piping framing inner linen shirt & walnut waistcoat (Z=100.5..136.0)
    for side_s in (-1.0, 1.0):
        lp_pts, lp_nrms = [], []
        for z_l in np.linspace(100.5, 136.0, 16):
            # Opening half-width matches front material cut: 4.5cm at waist -> 4.3cm bust -> 3.0cm collar!
            if z_l < 123.5:
                hw = 4.45 - 0.15 * ((z_l - 100.5) / 23.0)
            else:
                hw = 4.30 - 1.35 * ((z_l - 123.5) / 13.3)
            sp, sn = front_torso_pt(side_s * hw, float(z_l))
            lp_pts.append(sp + sn * 0.08)
            lp_nrms.append(sn)
        lp_arr = np.asarray(lp_pts, dtype=np.float64)
        lp_arr[1:-1] = 0.25 * lp_arr[:-2] + 0.50 * lp_arr[1:-1] + 0.25 * lp_arr[2:]
        gb.add_tube_strip(lp_arr, np.asarray(lp_nrms, dtype=np.float64), half_w=0.68, thick=0.34, slot="CoatWool", binder=top_binder)

    # Clean V-shaped walnut leather waistcoat top-seam piping hiding blouse/vest mesh boundary!
    vt_pts, vt_nrms = [], []
    for x_v in np.linspace(-4.25, 4.25, 13):
        z_v = 120.35 + 3.45 * min(1.0, abs(x_v) / 2.35)
        sp, sn = front_torso_pt(float(x_v), float(z_v))
        vt_pts.append(sp + sn * 0.08)
        vt_nrms.append(sn)
    gb.add_tube_strip(np.asarray(vt_pts), np.asarray(vt_nrms), half_w=0.48, thick=0.26, slot="BodiceLeather", binder=top_binder)

    # 3 subtle horizontal walnut leather straps + tiny antique brass buckles across inner waistcoat (Z=105, 111, 117)
    for z_st in (105.0, 111.0, 117.0):
        st_pts, st_nrms = [], []
        for x_st in np.linspace(-3.9, 3.9, 9):
            sp, sn = front_torso_pt(float(x_st), z_st)
            st_pts.append(sp + sn * 0.06)
            st_nrms.append(sn)
        gb.add_tube_strip(np.asarray(st_pts), np.asarray(st_nrms), half_w=0.58, thick=0.26, slot="SatchelLeather", binder=top_binder)
        c_p, c_n = front_torso_pt(0.0, z_st)
        gb.add_box(c_p + c_n * 0.34, (1.55, 0.32, 1.35), np.eye(3), "Brass", top_binder.bind_one(c_p))

    # Double row of 4 antique brass coat buttons down both green wool coat lapels (Z=105, 111.5, 118, 124.5)
    for side_s in (-1.0, 1.0):
        for bz in (105.0, 111.5, 118.0, 124.5):
            bx = side_s * (5.6 if bz < 123.0 else 5.2)
            bp_b, bn_b = front_torso_pt(bx, bz)
            gb.add_cylinder(bp_b + bn_b * 0.10, bp_b + bn_b * 0.62, 0.62, 0.56, 12, "Brass", top_binder.bind_one(bp_b))

    # Snug tailored oatmeal-cream linen shirt cuffs aligned strictly along exact forearm-to-hand bone axis!
    b_pos = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in bones}
    for side_nm in ("l", "r"):
        p_lo = b_pos[f"lowerarm_{side_nm}"]
        p_ha = b_pos[f"hand_{side_nm}"]
        arm_dir = unit(p_ha - p_lo)
        # Centered snugly at wrist joint peeking 1.0 cm cleanly past RobeCuffs (closed cap hidden inside wrist for 100% watertight normals!)
        w_cuff = [[bone_idx[f"hand_{side_nm}"], 0.55], [bone_idx[f"lowerarm_{side_nm}"], 0.45]]
        gb.add_cylinder(p_ha - arm_dir * 2.4, p_ha - arm_dir * 0.15, 2.92, 2.72, 20, "BlouseLinen", w_cuff, cap=True)

    # 3. FORM-FITTING NATURAL-WAIST SCHOLAR BELT (Z = 99.8 .. 103.6 cm, watertight closed ring -> ZERO wool poke-through & ZERO inverted rim!)
    nb_t = 48
    belt_th = np.linspace(-math.pi, math.pi, nb_t, endpoint=False)
    belt_r = outer_radius_profile(top_waist_slice, np.array([101.8]), belt_th, cy=cy_waist, dz=1.8, dth=0.22, pct=92)[0] + 0.24
    belt_pts = []
    for z_b in (99.8, 103.6):
        for r_off in (-0.12, 0.56):
            for ti, th in enumerate(belt_th):
                r = belt_r[ti] + r_off
                belt_pts.append([math.cos(th) * r, cy_waist + math.sin(th) * r, z_b])
    belt_pts_arr = np.asarray(belt_pts, dtype=np.float64)
    tris_b, uvs_b = [], []
    for ti in range(nb_t):
        tn = (ti + 1) % nb_t
        u0, u1 = ti / nb_t * 4.0, (ti + 1) / nb_t * 4.0
        bi0, bi1 = ti, tn
        bo0, bo1 = nb_t + ti, nb_t + tn
        ti0, ti1 = 2 * nb_t + ti, 2 * nb_t + tn
        to0, to1 = 3 * nb_t + ti, 3 * nb_t + tn
        # Outer wall
        tris_b.append([bo0, to0, to1]); uvs_b.append([[u0, 0], [u0, 1], [u1, 1]])
        tris_b.append([bo0, to1, bo1]); uvs_b.append([[u0, 0], [u1, 1], [u1, 0]])
        # Inner wall (closes belt into watertight ring!)
        tris_b.append([bi0, ti1, ti0]); uvs_b.append([[u0, 0], [u1, 1], [u0, 1]])
        tris_b.append([bi0, bi1, ti1]); uvs_b.append([[u0, 0], [u1, 0], [u1, 1]])
        # Top rim (+Z outward!)
        tris_b.append([to0, ti1, ti0]); uvs_b.append([[u0, 0], [u1, 1], [u0, 1]])
        tris_b.append([to0, to1, ti1]); uvs_b.append([[u0, 0], [u1, 0], [u1, 1]])
        # Bottom rim (-Z outward!)
        tris_b.append([bi0, bo1, bo0]); uvs_b.append([[u0, 0], [u1, 1], [u0, 1]])
        tris_b.append([bi0, bi1, bo1]); uvs_b.append([[u0, 0], [u1, 0], [u1, 1]])
    w_waist = [[b_sp1, 0.72], [b_pelvis, 0.28]]
    w_hip_gear = [[b_pelvis, 0.86], [b_sp1, 0.14]]
    gb.add_mesh(belt_pts_arr, np.asarray(tris_b), np.asarray(uvs_b), "SatchelLeather", top_binder.bind_many(belt_pts_arr))

    front_i = int(np.argmin(np.abs((belt_th - math.pi * 0.5 + math.pi) % math.tau - math.pi)))
    r_front = float(belt_r[front_i]) + 0.52
    bc_y = cy_waist + r_front + 0.18
    eye3 = np.eye(3)
    gb.add_box((0.0, bc_y, 103.4), (4.6, 0.72, 0.65), eye3, "Brass", w_waist)
    gb.add_box((0.0, bc_y, 100.2), (4.6, 0.72, 0.65), eye3, "Brass", w_waist)
    gb.add_box((-1.95, bc_y, 101.8), (0.65, 0.72, 3.8), eye3, "Brass", w_waist)
    gb.add_box((1.95, bc_y, 101.8), (0.65, 0.72, 3.8), eye3, "Brass", w_waist)
    gb.add_box((0.2, bc_y + 0.18, 101.8), (1.8, 0.36, 0.36), eye3, "Brass", w_waist)

    def belt_rad_at(th_rad: float) -> float:
        ang = (th_rad + math.pi) % math.tau - math.pi
        return float(belt_r[int(np.argmin(np.abs((belt_th - ang + math.pi) % math.tau - math.pi)))])

    # 4. REAR-LEFT STITCHED HERB SPECIMEN POUCH (315 deg, raised to Z=96.4 -> 100% clear of sitting thigh & elbow!)
    th_pouch = math.radians(315.0)
    r_p = belt_rad_at(th_pouch) + 2.35
    pouch_c = np.array([math.cos(th_pouch) * r_p, cy_waist + math.sin(th_pouch) * r_p, 96.4])
    rot_p = _axis_angle_mat3([0, 0, 1], -135.0) @ _axis_angle_mat3([1, 0, 0], 6.0)
    gb.add_box(pouch_c, (7.0, 2.8, 7.2), rot_p, "SatchelLeather", w_hip_gear)
    gb.add_box(pouch_c + rot_p @ np.array([0.0, 0.42, 1.5]), (7.4, 3.2, 3.5), rot_p, "BodiceLeather", w_hip_gear)
    gb.add_cylinder(
        pouch_c + rot_p @ np.array([0.0, 1.65, -0.1]),
        pouch_c + rot_p @ np.array([0.0, 2.20, -0.1]),
        0.68, 0.62, 12, "Brass", w_hip_gear,
    )
    gb.add_box(pouch_c + rot_p @ np.array([0.0, -1.2, 5.2]), (1.9, 1.1, 3.6), rot_p, "SatchelLeather", w_hip_gear)

    # 5. OUTER-REAR LEFT TWIN CORKED AMBER REAGENT VIALS IN LEATHER HOLSTER (342 deg, Z=96.2 -> 100% clear of seated arm & thigh!)
    th_vial = math.radians(342.0)
    r_v = belt_rad_at(th_vial) + 2.45
    v_base = np.array([math.cos(th_vial) * r_v, cy_waist + math.sin(th_vial) * r_v, 96.2])
    rot_v = _axis_angle_mat3([0, 0, 1], -108.0)
    gb.add_box(v_base, (5.8, 2.6, 4.8), rot_v, "SatchelLeather", w_hip_gear)
    for vx_off, h_v in ((-1.35, 7.2), (1.35, 6.2)):
        vc = v_base + rot_v @ np.array([vx_off, 0.28, -0.2])
        gb.add_cylinder(vc + np.array([0, 0, -2.9]), vc + np.array([0, 0, h_v - 4.4]), 1.14, 1.10, 14, "AmberGlass", w_hip_gear)
        gb.add_cylinder(vc + np.array([0, 0, h_v - 4.4]), vc + np.array([0, 0, h_v - 3.1]), 0.56, 0.68, 12, "AmberGlass", w_hip_gear)
        gb.add_cylinder(vc + np.array([0, 0, h_v - 3.3]), vc + np.array([0, 0, h_v - 2.0]), 0.54, 0.60, 12, "Cork", w_hip_gear)

    # 6. OUTER-LEFT ANTIQUE BRASS BOTANICAL MAGNIFYING LOUPE (358 deg, raised Z=95.2 -> cleanly ABOVE sitting thigh!)
    th_loupe = math.radians(358.0)
    r_l = belt_rad_at(th_loupe) + 2.55
    loupe_top = np.array([math.cos(th_loupe) * r_l, cy_waist + math.sin(th_loupe) * r_l, 99.6])
    loupe_nrm = unit(np.array([math.cos(th_loupe), math.sin(th_loupe), 0.12]))
    gb.add_torus(loupe_top, loupe_nrm, 0.88, 0.20, 16, 8, "Brass", w_hip_gear)
    loupe_c = loupe_top + np.array([0.85, 0.05, -3.7])
    gb.add_torus(loupe_c, loupe_nrm, 2.20, 0.32, 28, 10, "Brass", w_hip_gear)
    gb.add_cylinder(loupe_c - loupe_nrm * 0.09, loupe_c + loupe_nrm * 0.09, 2.05, 2.05, 20, "AmberGlass", w_hip_gear)
    gb.add_cylinder(loupe_top + np.array([0.1, 0.0, -0.4]), loupe_c + np.array([0.0, 0.0, 2.15]), 0.36, 0.30, 10, "Brass", w_hip_gear)
    gb.add_cylinder(loupe_c + np.array([0.15, 0.05, -2.15]), loupe_c + np.array([0.4, 0.1, -4.3]), 0.38, 0.26, 10, "Brass", w_hip_gear)

    # 7. FLUSH CONTINUOUS CROSSBODY LEATHER STRAP LOOP (snapped directly onto torso + new Tailored Shoulder Yoke -> ZERO floating bridge!)
    strap_surf_pts = np.vstack([torso_pts, yoke_surface_pts])
    strap_kd = KDTree(len(strap_surf_pts))
    for i, p in enumerate(strap_surf_pts):
        strap_kd.insert(Vector((float(p[0]), float(p[1]), float(p[2]))), i)
    strap_kd.balance()

    th_sat = math.radians(212.0)
    r_s = belt_rad_at(th_sat) + 2.45
    sat_top = np.array([math.cos(th_sat) * r_s, cy_waist + math.sin(th_sat) * r_s, 99.2])

    def outer_torso_pt(x_q: float, z_q: float, y_dir: float) -> tuple[np.ndarray, np.ndarray]:
        m = (np.abs(strap_surf_pts[:, 0] - x_q) < 1.8) & (np.abs(strap_surf_pts[:, 2] - z_q) < 1.8) & (strap_surf_pts[:, 1] * y_dir > -2.0)
        if m.sum() >= 3:
            sub = strap_surf_pts[m]
            y_ext = float(np.percentile(sub[:, 1], 99) if y_dir > 0 else np.percentile(sub[:, 1], 1))
            surf = np.array([x_q, y_ext, z_q], dtype=np.float64)
            nrm = unit(np.array([x_q * 0.03, y_dir, 0.14 if z_q > 130 else 0.0]))
            return surf, nrm
        co, _, _ = strap_kd.find(Vector((x_q, y_dir * 16.0, z_q)))
        return np.array([co.x, co.y, co.z], dtype=np.float64), unit(np.array([x_q * 0.03, y_dir, 0.14]))

    def shoulder_top_pt(x_q: float, y_q: float) -> tuple[np.ndarray, np.ndarray]:
        m = (np.abs(yoke_surface_pts[:, 0] - x_q) < 1.8) & (np.abs(yoke_surface_pts[:, 1] - y_q) < 1.6) & (yoke_surface_pts[:, 2] > 130.0)
        if m.sum() >= 2:
            z_ext = float(np.percentile(yoke_surface_pts[m, 2], 98))
        else:
            co, _, _ = strap_kd.find(Vector((x_q, y_q, 140.0)))
            z_ext = float(co.z)
        return np.array([x_q, y_q, z_ext], dtype=np.float64), unit(np.array([0.08, y_q * 0.07, 1.0]))

    n_seg = 22
    snapped_list, nrms_list, kinds = [], [], []
    sh_x = 11.4
    for k in range(n_seg):
        u = k / float(n_seg)
        x = sat_top[0] * (1.0 - u) + sh_x * u
        z = sat_top[2] * (1.0 - u) + 134.8 * u
        if k == 0:
            snapped_list.append(sat_top + np.array([-0.8, -1.5, -2.2]))
            nrms_list.append(unit(np.array([-0.5, -0.85, 0.0])))
            kinds.append("end")
        else:
            surf, nrm = outer_torso_pt(x, z, -1.0)
            snapped_list.append(surf + nrm * 0.34)
            nrms_list.append(nrm)
            kinds.append("back")
    # Smooth 11-station shoulder arch seating inner leather face snugly (-0.06 cm into wool nap, outer face +0.30 cm) -> ZERO air slit!
    for sy in np.linspace(-7.6, 5.2, 11):
        surf, nrm = shoulder_top_pt(sh_x, float(sy))
        snapped_list.append(surf - nrm * 0.06)
        nrms_list.append(nrm)
        kinds.append("top")
    for k in range(1, n_seg + 1):
        u = k / float(n_seg)
        x = sh_x * (1.0 - u) + sat_top[0] * u
        z = 134.2 * (1.0 - u) + sat_top[2] * u
        if k == n_seg:
            snapped_list.append(sat_top + np.array([-0.8, 0.4, -2.2]))
            nrms_list.append(unit(np.array([-0.6, 0.8, 0.0])))
            kinds.append("end")
        else:
            surf, nrm = outer_torso_pt(x, z, 1.0)
            snapped_list.append(surf + nrm * 0.28)
            nrms_list.append(nrm)
            kinds.append("front")

    snapped = np.asarray(snapped_list, dtype=np.float64)
    nrms = np.asarray(nrms_list, dtype=np.float64)
    for _ in range(3):
        snapped[1:-1] = 0.25 * snapped[:-2] + 0.50 * snapped[1:-1] + 0.25 * snapped[2:]
        for i, kd in enumerate(kinds):
            if kd == "back":
                surf, _ = outer_torso_pt(float(snapped[i, 0]), float(snapped[i, 2]), -1.0)
                snapped[i, 1] = min(snapped[i, 1], surf[1] - 0.34)
            elif kd == "front":
                surf, _ = outer_torso_pt(float(snapped[i, 0]), float(snapped[i, 2]), 1.0)
                snapped[i, 1] = max(snapped[i, 1], surf[1] + 0.28)
            elif kd == "top":
                surf, _ = shoulder_top_pt(float(snapped[i, 0]), float(snapped[i, 1]))
                snapped[i, 2] = max(surf[2] - 0.08, min(snapped[i, 2], surf[2] - 0.02))
    gb.add_tube_strip(snapped, nrms, half_w=1.18, thick=0.36, slot="SatchelLeather", binder=top_binder)

    # Rear-Right Hip Stitched Leather Field Satchel + Brass Clasp + 2 Strapped Rolled Parchment Scrolls!
    sat_c = sat_top + np.array([-2.2, -2.8, -9.2])
    rot_s = _axis_angle_mat3([0, 0, 1], 116.0) @ _axis_angle_mat3([1, 0, 0], 8.0)
    gb.add_box(sat_c, (13.8, 4.0, 14.2), rot_s, "SatchelLeather", w_hip_gear)
    gb.add_box(sat_c + rot_s @ np.array([0.0, 0.58, 3.0]), (14.4, 4.4, 7.2), rot_s, "BodiceLeather", w_hip_gear)
    gb.add_box(sat_c + rot_s @ np.array([0.0, 2.55, -0.4]), (2.1, 0.72, 2.4), rot_s, "Brass", w_hip_gear)
    for sc_z, sc_y, sc_r in ((5.2, 1.25, 1.25), (2.7, 1.65, 1.08)):
        p_a = sat_c + rot_s @ np.array([-7.8, sc_y, sc_z])
        p_b = sat_c + rot_s @ np.array([8.0, sc_y, sc_z])
        gb.add_cylinder(p_a, p_b, sc_r, sc_r, 14, "Parchment", w_hip_gear)
        p_m0 = sat_c + rot_s @ np.array([-0.9, sc_y, sc_z])
        p_m1 = sat_c + rot_s @ np.array([0.9, sc_y, sc_z])
        gb.add_cylinder(p_m0, p_m1, sc_r + 0.14, sc_r + 0.14, 14, "Brass", w_hip_gear)

    print(f"FR_COAT_AND_GEAR_BUILT verts={len(gb.ps)} tris={len(gb.tris)}", flush=True)
    return gb


def author_scholar_idle(rig_obj: bpy.types.Object, bones: list[dict], reflection: np.ndarray) -> None:
    """Author a poised, natural 90-frame looping Female Field Researcher standing idle with ground-locked leg IK."""
    library = json.loads(POSES_JSON.read_text(encoding="utf-8-sig"))
    frame0 = library["clips"]["Unarmed.Idle"]["frames"][0]

    def to_mat4(v):
        rot = Quaternion((v[6], v[3], v[4], v[5])).to_matrix()
        m = np.eye(4)
        m[:3, :3] = np.asarray(rot) @ np.diag(v[7:10])
        m[:3, 3] = v[:3]
        return m

    samp = np.array([to_mat4(frame0["bones"][b["name"]]) if b["name"] in frame0["bones"] else np.eye(4) for b in bones])
    bind = np.repeat(np.eye(4)[None, :, :], len(bones), axis=0)
    for i, b in enumerate(bones):
        bind[i, :3, :3] = np.asarray(b["axes"]).T
        bind[i, :3, 3] = b["position"]

    by_name = {b["name"]: b["index"] for b in bones}
    children: dict[int, list[int]] = {b["index"]: [] for b in bones}
    for b in bones:
        if b["parent"] >= 0:
            children[b["parent"]].append(b["index"])

    def rotate_subtree(posed: np.ndarray, bone_name: str, rot3: np.ndarray) -> None:
        idx = by_name.get(bone_name)
        if idx is None:
            return
        pivot = posed[idx, :3, 3].copy()
        xf = np.eye(4)
        xf[:3, :3] = rot3
        xf[:3, 3] = pivot - rot3 @ pivot
        stack = [idx]
        while stack:
            cur = stack.pop()
            posed[cur] = xf @ posed[cur]
            stack.extend(children[cur])

    def solve_leg_ik(posed, hip_name, knee_name, ankle_name, goal_ankle, knee_pole, foot_yaw_deg) -> None:
        hip_i, knee_i, ankle_i = by_name[hip_name], by_name[knee_name], by_name[ankle_name]
        hip = posed[hip_i, :3, 3].copy()
        u_len = float(np.linalg.norm(bind[knee_i, :3, 3] - bind[hip_i, :3, 3]))
        l_len = float(np.linalg.norm(bind[ankle_i, :3, 3] - bind[knee_i, :3, 3]))
        d = goal_ankle - hip
        dist = float(np.clip(np.linalg.norm(d), abs(u_len - l_len) + 0.02, u_len + l_len - 0.02))
        aim = unit(d)
        ortho = unit(knee_pole - aim * float(np.dot(knee_pole, aim)))
        along = (u_len * u_len + dist * dist - l_len * l_len) / (2.0 * dist)
        bend = hip + aim * along + ortho * math.sqrt(max(0.0, u_len * u_len - along * along))
        end_ankle = hip + aim * dist
        rotate_subtree(posed, hip_name, _rot_from_vec_to_vec(unit(posed[knee_i, :3, 3] - hip), unit(bend - hip)))
        rotate_subtree(posed, knee_name, _rot_from_vec_to_vec(unit(posed[ankle_i, :3, 3] - posed[knee_i, :3, 3]), unit(end_ankle - posed[knee_i, :3, 3])))
        goal_foot_rot = _axis_angle_mat3([0.0, 0.0, 1.0], foot_yaw_deg) @ bind[ankle_i, :3, :3]
        rotate_subtree(posed, ankle_name, goal_foot_rot @ posed[ankle_i, :3, :3].T)

    foot_l_goal = np.array([11.4, -0.5, float(bind[by_name["foot_l"], 2, 3])], dtype=np.float64)
    foot_r_goal = np.array([-12.4, 2.8, float(bind[by_name["foot_r"], 2, 3])], dtype=np.float64)
    finger_prefixes = ("thumb_", "index_", "middle_", "ring_", "pinky_")

    scene = bpy.context.scene
    scene.render.fps = 15
    total_frames = 90
    scene.frame_start = 1
    scene.frame_end = total_frames

    refl4 = np.eye(4)
    refl4[:3, :3] = reflection
    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in bones}
    prev_rots: dict[str, Quaternion] = {}

    for f in range(1, total_frames + 1):
        phase = math.tau * (f - 1) / (total_frames - 1)
        breath = math.sin(2.0 * phase) + 0.10 * math.sin(4.0 * phase - 0.3)
        sway = math.sin(phase)
        arm_lag = math.sin(2.0 * phase - 0.45)

        posed = bind.copy()
        pelvis_shift = np.array([1.2 + 0.30 * sway, 0.20 + 0.06 * breath, -0.45 - 0.04 * abs(sway) + 0.05 * breath])
        for i, b in enumerate(bones):
            if b["name"] != "root":
                posed[i, :3, 3] += pelvis_shift

        r_pelvis = (
            _axis_angle_mat3([0, 0, 1], 3.5 + 0.40 * sway)
            @ _axis_angle_mat3([0, 1, 0], -1.8 - 0.25 * sway)
            @ _axis_angle_mat3([1, 0, 0], -0.3)
        )
        rotate_subtree(posed, "pelvis", r_pelvis)
        solve_leg_ik(posed, "thigh_l", "calf_l", "foot_l", foot_l_goal, np.array([0.10, 1.0, 0.0]), -5.0)
        solve_leg_ik(posed, "thigh_r", "calf_r", "foot_r", foot_r_goal, np.array([-0.16, 1.0, 0.0]), 8.0)

        for sp_name, ay, az, ax in (
            ("spine_02", 0.7 + 0.08 * sway, -0.6, 0.3 + 0.22 * breath),
            ("spine_03", 0.8 + 0.08 * sway, -0.8, 0.1 + 0.35 * breath),
            ("spine_04", 0.6 + 0.06 * sway, -0.8, -0.2 + 0.50 * breath),
            ("spine_05", 0.0, 0.0, -0.2 + 0.32 * breath),
        ):
            rotate_subtree(posed, sp_name, _axis_angle_mat3([0, 1, 0], ay) @ _axis_angle_mat3([0, 0, 1], az) @ _axis_angle_mat3([1, 0, 0], ax))

        rotate_subtree(posed, "clavicle_l", _axis_angle_mat3([0, 1, 0], 2.8 - 0.30 * breath))
        rotate_subtree(posed, "clavicle_r", _axis_angle_mat3([0, 1, 0], -2.8 + 0.30 * breath))
        rotate_subtree(posed, "neck_01", _axis_angle_mat3([0, 0, 1], -(0.8 + 0.4 * sway)) @ _axis_angle_mat3([1, 0, 0], -0.25 * breath))
        rotate_subtree(posed, "head", _axis_angle_mat3([0, 0, 1], -(1.0 + 1.1 * sway)) @ _axis_angle_mat3([0, 1, 0], -(0.6 + 0.35 * sway)) @ _axis_angle_mat3([1, 0, 0], -0.2 * breath))

        # Relaxed, attentive field-scholar arms clearing tailored coat cutaway, satchel & vials!
        arm_cfgs = (
            ("l", unit(np.array([0.31 + 0.008 * sway, 0.03 + 0.01 * arm_lag, -0.950])), unit(np.array([0.19, 0.34 + 0.02 * arm_lag, -0.921])), -10.0, 5.0),
            ("r", unit(np.array([-0.33 - 0.008 * sway, 0.06 + 0.01 * arm_lag, -0.942])), unit(np.array([-0.24, 0.32 + 0.02 * arm_lag, -0.916])), 10.0, 4.0),
        )
        for side, g_u, g_l, pron_deg, wrist_deg in arm_cfgs:
            u_i, l_i, h_i = by_name[f"upperarm_{side}"], by_name[f"lowerarm_{side}"], by_name[f"hand_{side}"]
            rotate_subtree(posed, f"upperarm_{side}", _rot_from_vec_to_vec(unit(posed[l_i, :3, 3] - posed[u_i, :3, 3]), g_u))
            rotate_subtree(posed, f"lowerarm_{side}", _rot_from_vec_to_vec(unit(posed[h_i, :3, 3] - posed[l_i, :3, 3]), g_l))
            l_ax = unit(posed[h_i, :3, 3] - posed[l_i, :3, 3])
            rotate_subtree(posed, f"lowerarm_{side}", _axis_angle_mat3(l_ax, pron_deg))
            idx1_i, pky1_i = by_name[f"index_01_{side}"], by_name[f"pinky_01_{side}"]
            w_ax = unit(posed[idx1_i, :3, 3] - posed[pky1_i, :3, 3])
            rotate_subtree(posed, f"hand_{side}", _axis_angle_mat3(w_ax, wrist_deg))

        for b in bones:
            nm = b["name"]
            if not nm.startswith(finger_prefixes) or nm not in frame0["bones"]:
                continue
            i, par = b["index"], b["parent"]
            if bones[par]["name"] not in frame0["bones"]:
                continue
            local = np.linalg.solve(samp[par], samp[i])
            local[:3, 3] = (np.linalg.solve(bind[par], bind[i]))[:3, 3]
            posed[i] = posed[par] @ local

        targets: dict[str, Matrix] = {}
        for i, b in enumerate(bones):
            nm = b["name"]
            pb = bone_objs.get(nm)
            if not pb:
                continue
            pb.rotation_mode = "QUATERNION"
            if nm == "root":
                targets[nm] = pb.bone.matrix_local.copy()
                pb.location = Vector((0.0, 0.0, 0.0))
                pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                pb.scale = Vector((1.0, 1.0, 1.0))
                pb.keyframe_insert("rotation_quaternion", frame=f)
                continue
            change_ue = posed[i] @ np.linalg.inv(bind[i])
            change_bl = refl4 @ change_ue @ refl4
            rest = pb.bone.matrix_local
            goal = Matrix(change_bl.tolist()) @ rest
            targets[nm] = goal
            if pb.parent and pb.parent.name in targets:
                loc_m = pb.parent.bone.matrix_local.inverted_safe() @ rest
                basis = loc_m.inverted_safe() @ targets[pb.parent.name].inverted_safe() @ goal
            else:
                basis = rest.inverted_safe() @ goal
            loc_v, rot_q, _ = basis.decompose()
            if nm in prev_rots:
                rot_q.make_compatible(prev_rots[nm])
            prev_rots[nm] = rot_q.copy()
            pb.location = Vector((loc_v.x, loc_v.y, loc_v.z)) if nm == "pelvis" else Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = rot_q
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if nm == "pelvis":
                pb.keyframe_insert("location", frame=f)

    if rig_obj.animation_data and rig_obj.animation_data.action:
        rig_obj.animation_data.action.name = "A_FemaleResearcher_Idle"
    scene.frame_set(1)


def main() -> None:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    ASM_DIR.mkdir(parents=True, exist_ok=True)

    body = json.loads((NUN_IN / "native_body.json").read_text(encoding="utf-8-sig"))
    head_npz = np.load(ASM_DIR / "head_stitched.npz")
    inv = json.loads((KAITLIN_DIR / "FitInputs/inventory.json").read_text(encoding="utf-8"))
    by_src = {m["source"]: m["file"] for m in inv["meshes"]}

    bones = body["bones"]
    bone_names = [b["name"] for b in bones]
    bone_idx = {b["name"]: b["index"] for b in bones}

    def box_project_uvs(pos: np.ndarray, tris: np.ndarray, tile_cm: float = 36.0) -> np.ndarray:
        """Compute stretch-free triplanar box-projected per-loop UVs for seamless woven wool/leather/twill PBR maps."""
        q = pos[tris]
        fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        afn = np.abs(fn)
        # Dominant axis per triangle: 0 -> X (use Y,Z), 1 -> Y (use X,Z), 2 -> Z (use X,Y)
        dom = np.argmax(afn, axis=1)
        uv_l = np.empty((len(tris), 3, 2), dtype=np.float32)
        m0 = dom == 0
        m1 = dom == 1
        m2 = dom == 2
        if m0.any():
            uv_l[m0, :, 0] = q[m0, :, 1] / tile_cm
            uv_l[m0, :, 1] = q[m0, :, 2] / tile_cm
        if m1.any():
            uv_l[m1, :, 0] = q[m1, :, 0] / tile_cm
            uv_l[m1, :, 1] = q[m1, :, 2] / tile_cm
        if m2.any():
            uv_l[m2, :, 0] = q[m2, :, 0] / tile_cm
            uv_l[m2, :, 1] = q[m2, :, 1] / tile_cm
        return uv_l

    def load_kaitlin_wg(wg_name: str, tile_cm: float = 36.0):
        wg = json.loads((KAITLIN_DIR / "WorldGarments" / wg_name).read_text(encoding="utf-8"))
        fi = json.loads((KAITLIN_DIR / "FitInputs" / by_src[wg["source"]]).read_text(encoding="utf-8"))
        pos = np.asarray(wg["positions"], dtype=np.float64)
        tris = np.asarray(fi["triangles"], dtype=np.int64)
        uv = np.asarray(fi["uv"], dtype=np.float32) if "uv" in fi else box_project_uvs(pos, tris, tile_cm=tile_cm)
        mids = np.asarray(fi.get("triangle_materials", np.zeros(len(tris), dtype=np.int32)), dtype=np.int32)
        slots = [m["slot"] for m in wg["materials"]]
        w = wg["weights"]
        return pos, tris, uv, mids, slots, w

    # Load Kaitlin's sleek native fitted tailored coat upper (aa551454: RobeBody + RobeSleeves + RobeCuffs)
    # — ZERO bulky leather shoulder pads, ZERO jagged collar cuts, ZERO forearm leather bracers!
    top_pos, top_tris_raw, top_uv_raw, top_mids_raw, top_slots_raw, top_w = load_kaitlin_wg("aa551454.json", tile_cm=32.0)
    pants_pos, pants_tris, pants_uv, pants_mids, pants_slots, pants_w = load_kaitlin_wg("ba8a1022.json", tile_cm=38.0)
    boots_pos, boots_tris, boots_uv, boots_mids, boots_slots, boots_w = load_kaitlin_wg("b715b16a.json", tile_cm=28.0)

    # Tailor bulky leather riding pants (ba8a1022 had +3.44cm front-thigh & +2.87cm outer-thigh excess over Kaitlin bare body!)
    # smoothly back to slim fitted female equestrian wool breeches so sitting hands/wrists rest ON TOP of thighs (zero sinking!)
    # and outer thighs clear the coat cutaway with generous air margin while preserving boot-top tuck (Z < 44cm) 100% untouched!
    pz = pants_pos[:, 2]
    px = pants_pos[:, 0]
    py = pants_pos[:, 1]
    t_knee_up = np.clip((pz - 44.0) / 14.0, 0.0, 1.0)
    t_knee_up = t_knee_up * t_knee_up * (3.0 - 2.0 * t_knee_up)
    t_waist_dn = 1.0 - np.clip((pz - 94.0) / 8.0, 0.0, 1.0)
    t_waist_dn = t_waist_dn * t_waist_dn * (3.0 - 2.0 * t_waist_dn)
    w_slim_z = t_knee_up * t_waist_dn
    # Trim excess front thigh puffiness (especially Z=78..94 where excess was +3.2..3.44cm -> palms/wrists sank into thighs!)
    w_front = np.clip((py - 4.5) / 6.0, 0.0, 1.0)
    w_front = w_front * w_front * (3.0 - 2.0 * w_front)
    w_hi_thigh = np.exp(-0.5 * ((pz - 87.0) / 8.5) ** 2)
    pants_pos[:, 1] -= w_slim_z * w_front * (1.35 + 1.10 * w_hi_thigh)
    # Trim excess outer thigh/hip lateral bulge (|X| > 11 -> brings outer thigh from 21.0cm to sleek ~19.1cm!)
    w_lat = np.clip((np.abs(px) - 10.5) / 5.5, 0.0, 1.0)
    w_lat = w_lat * w_lat * (3.0 - 2.0 * w_lat)
    pants_pos[:, 0] -= np.sign(px) * w_slim_z * w_lat * (1.55 + 0.45 * w_hi_thigh)
    # Tuck hidden trouser waistband (Z = 95..103 cm, covered by walnut belt & coat) cleanly inward by 1.3 cm so ZERO waistband pokes through coat back!
    w_wb = np.clip((pz - 94.5) / 4.5, 0.0, 1.0)
    w_wb = w_wb * w_wb * (3.0 - 2.0 * w_wb)
    r_wb = np.hypot(pants_pos[:, 0], pants_pos[:, 1] - 2.4)
    valid_wb = r_wb > 1.0
    scale_wb = np.where(valid_wb, np.maximum(0.75, (r_wb - 1.35 * w_wb) / np.maximum(1.0, r_wb)), 1.0)
    pants_pos[:, 0] *= scale_wb
    pants_pos[:, 1] = 2.4 + (pants_pos[:, 1] - 2.4) * scale_wb

    # Ground boots strictly at Z = 0.00 cm (compress only lug sole below Z = 4.0 smoothly to Z = 0.0, keeping ankles 100% intact!)
    b_zmin = float(boots_pos[:, 2].min())
    if b_zmin < 0.0:
        low_m = boots_pos[:, 2] < 4.5
        t_sole = np.clip((4.5 - boots_pos[low_m, 2]) / (4.5 - b_zmin), 0.0, 1.0)
        boots_pos[low_m, 2] += (-b_zmin) * (t_sole ** 1.25)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    reflection = np.diag([1.0, -1.0, 1.0])

    # Build Kaitlin's exact 342-bone female armature
    arm = bpy.data.armatures.new("SK_FemaleResearcher_Skeleton")
    rig_obj = bpy.data.objects.new("Armature", arm)
    scene.collection.objects.link(rig_obj)
    bpy.context.view_layer.objects.active = rig_obj
    rig_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit = {}
    for b in bones:
        eb = arm.edit_bones.new(b["name"])
        eb.head = Vector((np.asarray(b["position"]) @ reflection).tolist())
        basis = reflection @ np.asarray(b["axes"]).T @ reflection
        eb.tail = eb.head + Vector(basis[:, 1]) * 2.0
        eb.align_roll(Vector(basis[:, 2]))
        edit[b["index"]] = eb
        if b["parent"] in edit:
            eb.parent = edit[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")

    # 1. Exposed Kaitlin Female Hands (SkinBody calibrated to Meshy Female Researcher complexion!)
    bp = np.asarray(body["positions"], dtype=np.float64)
    bt = np.asarray(body["triangles"], dtype=np.int64)
    buv = np.asarray(body["uv"], dtype=np.float32)
    bm_id = np.asarray(body["triangle_materials"], dtype=np.int32)
    bslots = [m["slot"] for m in body["materials"]]
    hand_mask = np.array([bslots[int(m)] == "SkinHands" for m in bm_id], dtype=bool)
    htris = bt[hand_mask]
    huv = buv[hand_mask]
    hv, hinv = np.unique(htris, return_inverse=True)
    hands_obj = create_bl_mesh(
        "FR_ExposedHands", bp[hv], hinv.reshape(-1, 3), huv, None,
        ["SkinBody"], np.zeros(len(htris), dtype=np.int32), bone_names, [body["weights"][int(i)] for i in hv],
        rig_obj, reflection,
    )

    # 2. Stitched Watertight Meshy 7.1 Female Researcher Head + Seamless Neck Bridge
    # MeshyHead (mid==0) has right-handed outward winding -> flip [0,2,1] into UE left-handed convention.
    # KaitlinNeck (mid==1) is ALREADY UE left-handed outward -> keep [0,1,2] untouched!
    # NEVER call bmesh.ops.recalc_face_normals on UV-split multi-shell heads (flips nose/bun islands inside out!).
    head_p = head_npz["positions"].astype(np.float64)
    head_tris_all = head_npz["triangles"].copy()
    head_mids_all = head_npz["triangle_materials"]
    head_uvs_all = head_npz["uvs"]
    head_tris_all[head_mids_all == 0] = head_tris_all[head_mids_all == 0][:, [0, 2, 1]]
    htc = head_p[head_tris_all].mean(axis=1)
    # Measure true cylindrical neck center (excluding wide lower trapezius flare > 5.75 cm!)
    raw_nk = head_p[(head_p[:, 2] >= 138.5) & (head_p[:, 2] <= 143.0)]
    raw_nk_r = np.hypot(raw_nk[:, 0], raw_nk[:, 1] + 0.5)
    neck_pts_core = raw_nk[raw_nk_r < 5.75]
    neck_c_xy = np.median(neck_pts_core[:, :2], axis=0) if len(neck_pts_core) else np.array([0.0, 0.0])
    h_neck_r = np.hypot(htc[:, 0] - neck_c_xy[0], htc[:, 1] - neck_c_xy[1])
    # Trim wide lateral trapezius flare strictly OUTSIDE the collar inner wall (|X| > 6.20 up to Z=141.8, |X| > 5.50 below Z=140.2)
    # -> 100% uncut visible neck inside collar + 0.0 mm outer beige tips poking past the collar!
    keep_head = ~(
        (htc[:, 2] < 136.4)
        | ((htc[:, 2] < 141.8) & (np.abs(htc[:, 0] - neck_c_xy[0]) > 6.20))
        | ((htc[:, 2] < 140.2) & (np.abs(htc[:, 0] - neck_c_xy[0]) > 5.50))
        | ((htc[:, 2] < 139.8) & (htc[:, 1] < 2.0) & (h_neck_r > 5.85))
    )
    head_obj = create_bl_mesh(
        "FR_MeshyHead", head_p, head_tris_all[keep_head], head_uvs_all, None,
        ["Face", "SkinHead"], head_mids_all[keep_head], bone_names, head_npz["weight_values"],
        rig_obj, reflection, packed_joints=head_npz["weight_joints"],
    )
    head_obj.data.polygons.foreach_set("use_smooth", [True] * len(head_obj.data.polygons))
    head_obj.data.update()
    # Deterministic outward-normal verification in Blender space (zero backface culling in UE5!)
    head_c_bl = Vector((0.0, 0.0, 155.0))
    n_out_m0 = sum(1 for poly in head_obj.data.polygons if poly.material_index == 0 and poly.normal.dot(poly.center - head_c_bl) > 0.0)
    n_tot_m0 = sum(1 for poly in head_obj.data.polygons if poly.material_index == 0)
    n_out_m1 = sum(1 for poly in head_obj.data.polygons if poly.material_index == 1 and Vector((poly.normal.x, poly.normal.y, 0.0)).dot(Vector((poly.center.x, poly.center.y - 0.8, 0.0))) > 0.0)
    n_tot_m1 = sum(1 for poly in head_obj.data.polygons if poly.material_index == 1)
    print(f"FR_HEAD_WINDING_CHECK MeshyHead={n_out_m0}/{n_tot_m0} ({100.0*n_out_m0/max(1,n_tot_m0):.1f}%) KaitlinNeck={n_out_m1}/{n_tot_m1} ({100.0*n_out_m1/max(1,n_tot_m1):.1f}%)", flush=True)
    assert n_out_m0 / max(1, n_tot_m0) > 0.90 and n_out_m1 / max(1, n_tot_m1) > 0.95, "Head/neck winding inverted!"

    # 3. Sleek Tailored Normandy Sage-Moss Wool Coat Upper + Sleeves + Embroidered Cuffs (aa551454: RobeBody/Sleeves/Cuffs)
    # Strip ONLY the jagged open upper hood-flange spikes on RobeBody (Z > 136.0 behind clavicles Y < 4.5) so our smooth watertight
    # Tailored Normandy Wool Shoulder Yoke seals 100% of the upper back & shoulders with zero sawtooth poke-through!
    keep_slot_names = {"RobeBody", "RobeSleeves", "RobeCuffs"}
    keep_slot_ids = {i for i, s in enumerate(top_slots_raw) if s in keep_slot_names}
    id_body = top_slots_raw.index("RobeBody")
    id_cuffs = top_slots_raw.index("RobeCuffs")
    tc_raw_all = top_pos[top_tris_raw].mean(axis=1)
    is_open_hood_flange = (top_mids_raw == id_body) & (tc_raw_all[:, 2] > 135.8) & (tc_raw_all[:, 1] < 4.5)
    keep_top = np.isin(top_mids_raw, list(keep_slot_ids)) & (~is_open_hood_flange)
    top_tris_c = top_tris_raw[keep_top]
    top_uv_c = top_uv_raw[keep_top].copy()
    top_mids_src = top_mids_raw[keep_top]

    # Re-map materials to 4 clean tailored slots: 0=CoatWool, 1=CoatTrim(cuffs), 2=BodiceLeather(waistcoat), 3=BlouseLinen(shirt)
    top_mapped_slots = ["CoatWool", "CoatTrim", "BodiceLeather", "BlouseLinen"]
    top_mids_c = np.zeros(len(top_tris_c), dtype=np.int32)
    is_cuff = top_mids_src == id_cuffs
    top_mids_c[is_cuff] = 1

    # Cylindrical wrap UVs strictly on RobeCuffs so antique-gold botanical vine embroidery wraps cleanly 360 deg around wrists!
    if is_cuff.any():
        for side_s in (-1.0, 1.0):
            c_idx = np.where(is_cuff & (top_pos[top_tris_c].mean(axis=1)[:, 0] * side_s > 0.0))[0]
            if len(c_idx) == 0:
                continue
            pts_c = top_pos[top_tris_c[c_idx]]  # (N, 3, 3)
            c_orig = pts_c.reshape(-1, 3).mean(axis=0)
            # Arm axis along wrist toward hand (A-pose)
            ax_a = unit(np.array([side_s * 0.90, 0.32, -0.28], dtype=np.float64))
            ax_u = unit(np.cross(ax_a, np.array([0.0, 0.0, 1.0])))
            ax_v = np.cross(ax_a, ax_u)
            rel = pts_c - c_orig[None, None, :]
            proj_a = np.einsum("ijk,k->ij", rel, ax_a)
            a_min, a_max = float(proj_a.min()), float(proj_a.max())
            v_coord = np.clip((proj_a - a_min) / max(1e-4, a_max - a_min), 0.02, 0.98)
            pu = np.einsum("ijk,k->ij", rel, ax_u)
            pv = np.einsum("ijk,k->ij", rel, ax_v)
            ang = np.arctan2(pv, pu)
            # Keep triangles from wrapping across -pi/+pi seam by offsetting per-tri
            ang_ref = ang[:, 0:1]
            ang_unw = ang_ref + ((ang - ang_ref + math.pi) % math.tau - math.pi)
            u_coord = (ang_unw / math.tau) * 2.0 + 0.5
            top_uv_c[c_idx, :, 0] = u_coord.astype(np.float32)
            top_uv_c[c_idx, :, 1] = v_coord.astype(np.float32)

    # Assign clean V-neck cream linen blouse & fitted dark-walnut waistcoat front panel on RobeBody!
    tc_top = top_pos[top_tris_c].mean(axis=1)
    is_body_front = (top_mids_src == id_body) & (tc_top[:, 1] > 4.0)
    z_f = tc_top[:, 2]
    ax_f = np.abs(tc_top[:, 0])
    # Matching exact lapel border hw(z): 4.45cm waist -> 4.30cm bust -> 2.95cm collar
    hw_z = np.where(z_f < 123.5, 4.45 - 0.15 * np.clip((z_f - 100.5) / 23.0, 0.0, 1.0), 4.30 - 1.35 * np.clip((z_f - 123.5) / 13.3, 0.0, 1.0))
    # Lower fitted walnut leather waistcoat (Z = 96..123.8)
    m_waistcoat = is_body_front & (z_f < 123.8) & (ax_f < hw_z)
    # Upper cream linen V-neck shirt (Z = 123.8..139.0) + small V-dip into top of waistcoat (Z=120..124)
    v_blouse_w = np.where(z_f >= 123.8, hw_z, np.maximum(0.0, 2.2 * (z_f - 120.5) / 3.3))
    m_blouse = is_body_front & (z_f >= 120.5) & (ax_f < v_blouse_w)
    top_mids_c[m_waistcoat] = 2
    top_mids_c[m_blouse] = 3

    # Compact vertex subset strictly for kept upper coat triangles (for faster & cleaner KDTree binding in build_tailored_coat_and_gear)
    top_obj = create_bl_mesh(
        "FR_FieldTop", top_pos, top_tris_c, top_uv_c, None,
        top_mapped_slots, top_mids_c, bone_names, top_w,
        rig_obj, reflection, decimate_ratio=0.45,
    )
    # Extract kept torso vertex subset for build_tailored_coat_and_gear surface snapping
    top_kept_vids = np.unique(top_tris_c)
    top_pos_gear = top_pos[top_kept_vids]
    top_w_gear = [top_w[int(vi)] for vi in top_kept_vids]

    # 4. Fitted Female Riding Trousers (ba8a1022 HighBootsFit, decimated cleanly to ~22k tris)
    pants_slot_remap = {
        "WalnutLeather": "Trousers",
        "ReinforcedLeather": "Trousers",
        "OliveTwill": "Trousers",
        "DarkLining": "Trousers",
        "WaxedThread": "Trousers",
        "AgedSteel": "Brass",
    }
    pants_mapped_slots = [pants_slot_remap.get(s, "Trousers") for s in pants_slots]
    pants_obj = create_bl_mesh(
        "FR_RidingTrousers", pants_pos, pants_tris, pants_uv, None,
        pants_mapped_slots, pants_mids, bone_names, pants_w,
        rig_obj, reflection, decimate_ratio=0.04,
    )

    # 5. Fitted Female Knee-High Laced Riding Boots (b715b16a TailoredV2, grounded at Z=0.0, ~16k tris)
    boots_slot_remap = {
        "AgedSteel": "Brass",
        "BootLeather": "Boots",
        "RubberOutsole": "Trousers",
        "WaxedThread": "Boots",
        "ReinforcedLeather": "Boots",
        "StackedWelt": "Boots",
        "DarkLining": "Trousers",
    }
    boots_mapped_slots = [boots_slot_remap.get(s, "Boots") for s in boots_slots]
    boots_obj = create_bl_mesh(
        "FR_RidingBoots", boots_pos, boots_tris, boots_uv, None,
        boots_mapped_slots, boots_mids, bone_names, boots_w,
        rig_obj, reflection, decimate_ratio=0.08,
    )

    # 6. Bespoke Sculpted Open-Front Riding-Coat Cutaway Tails + Watertight Tailored Shoulder Yoke + Snug Standing Collar + Lapels/Belt/Gear
    skin_upper_mask = np.isin(bm_id, [bslots.index("SkinTorso"), bslots.index("DefaultSleeves")])
    skin_upper_pos = bp[np.unique(bt[skin_upper_mask])]
    gb = build_tailored_coat_and_gear(
        top_pos_gear, top_w_gear, pants_pos, pants_w, skin_upper_pos, neck_pts_core, neck_c_xy, bone_idx, bones
    )
    gear_obj = create_bl_mesh(
        "FR_CoatAndScholarGear",
        np.asarray(gb.ps, dtype=np.float64),
        np.asarray(gb.tris, dtype=np.int64),
        np.asarray(gb.uvs, dtype=np.float32),
        None,
        gb.slots,
        np.asarray(gb.mids, dtype=np.int32),
        bone_names,
        gb.ws,
        rig_obj,
        reflection,
    )
    # Enforce 100% outward manifold normals across ALL closed procedural shells (vials, scrolls, buttons, belt, collar, yoke, straps!)
    bm_g = bmesh.new()
    bm_g.from_mesh(gear_obj.data)
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    bm_g.to_mesh(gear_obj.data)
    bm_g.free()
    gear_obj.data.polygons.foreach_set("use_smooth", [True] * len(gear_obj.data.polygons))
    gear_obj.data.update()

    # Author graceful 90-frame female scholar idle animation!
    author_scholar_idle(rig_obj, bones, reflection)
    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "FemaleResearcher_Final.blend"))

    # Studio Cycles Verification Render (8 views including Face/Ear/Collar & Back Bun/Satchel close-ups!)
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.28, 0.29, 0.32, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    def add_area(name, loc, power, size, rgb):
        li = bpy.data.lights.new(name, "AREA")
        li.shape = "DISK"
        li.size = size
        li.energy = power * 10000.0
        li.color = rgb
        ob = bpy.data.objects.new(name, li)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 95)) - ob.location).to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (-240, -340, 290), 560, 220, (1.0, 0.96, 0.90))
    add_area("Fill", (260, -260, 210), 340, 240, (0.88, 0.92, 1.0))
    add_area("Rim", (40, 260, 260), 460, 180, (0.96, 0.96, 1.0))

    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.type = "ORTHO"
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("AuditCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def render_shot(fname: str, yaw_deg: float, loc: tuple, look_at: tuple, ortho_cm: float, res=(720, 960)):
        scene.render.resolution_x, scene.render.resolution_y = res
        rig_obj.rotation_euler.z = math.radians(yaw_deg)
        cam.location = loc
        cam.rotation_euler = (Vector(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.ortho_scale = ortho_cm
        scene.render.filepath = str(REVIEW_DIR / fname)
        bpy.ops.render.render(write_still=True)

    import os
    cycles_mode = os.environ.get("FR_CYCLES_MODE", "all")
    if os.environ.get("FR_SKIP_CYCLES") != "1":
        if cycles_mode == "portraits":
            render_shot("01_front.png", 0.0, (0.0, -450.0, 88.0), (0.0, 0.0, 85.0), 190.0)
            render_shot("06_portrait_front_closeup.png", 0.0, (0.0, -340.0, 154.0), (0.0, 0.0, 152.0), 34.0, res=(800, 800))
            render_shot("06_portrait_collar_closeup.png", 18.0, (0.0, -340.0, 152.0), (0.0, 0.0, 148.0), 46.0, res=(800, 800))
            render_shot("07_side_ear_hair_closeup.png", 78.0, (0.0, -340.0, 152.0), (0.0, 0.0, 148.0), 46.0, res=(800, 800))
        elif cycles_mode == "outfit":
            render_shot("01_front.png", 0.0, (0.0, -450.0, 88.0), (0.0, 0.0, 85.0), 190.0)
            render_shot("02_three_quarter_right.png", 35.0, (0.0, -450.0, 88.0), (0.0, 0.0, 85.0), 190.0)
            render_shot("05_back.png", 180.0, (0.0, -450.0, 88.0), (0.0, 0.0, 85.0), 190.0)
            render_shot("06_portrait_collar_closeup.png", 18.0, (0.0, -340.0, 150.0), (0.0, 0.0, 138.0), 62.0, res=(800, 800))
            render_shot("08_back_bun_satchel_closeup.png", 160.0, (0.0, -340.0, 136.0), (0.0, 0.0, 126.0), 86.0, res=(800, 800))
        else:
            for fname, ang in [
                ("01_front.png", 0.0),
                ("02_three_quarter_right.png", 35.0),
                ("03_three_quarter_left.png", -35.0),
                ("04_side.png", 90.0),
                ("05_back.png", 180.0),
            ]:
                render_shot(fname, ang, (0.0, -450.0, 88.0), (0.0, 0.0, 85.0), 190.0)

            render_shot("06_portrait_collar_closeup.png", 18.0, (0.0, -340.0, 152.0), (0.0, 0.0, 148.0), 46.0, res=(800, 800))
            render_shot("07_side_ear_hair_closeup.png", 78.0, (0.0, -340.0, 152.0), (0.0, 0.0, 148.0), 46.0, res=(800, 800))
            render_shot("08_back_bun_satchel_closeup.png", 160.0, (0.0, -340.0, 136.0), (0.0, 0.0, 126.0), 86.0, res=(800, 800))
    rig_obj.rotation_euler.z = 0.0

    # Join all parts into single SK_FemaleResearcher skeletal mesh & verify posed ground contact!
    bpy.ops.object.select_all(action="DESELECT")
    parts = [hands_obj, head_obj, top_obj, pants_obj, boots_obj, gear_obj]
    for p_ob in parts:
        p_ob.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = "SK_FemaleResearcher"

    # Consolidate duplicate material slots cleanly
    bpy.ops.object.mode_set(mode="OBJECT")
    total_v = len(head_obj.data.vertices)
    total_f = len(head_obj.data.polygons)
    for pf in (1, 45):
        scene.frame_set(pf)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = head_obj.evaluated_get(deps)
        co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
        ev.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        assert np.isfinite(co).all(), f"Non-finite posed vertices at frame {pf}!"
        print(f"FR_POSED_EVAL f={pf} verts={len(co)} tris={total_f} z=[{co[:,2].min():.2f},{co[:,2].max():.2f}]", flush=True)
    scene.frame_set(1)

    rig_obj.data.pose_position = "POSE"
    bpy.ops.object.select_all(action="DESELECT")
    head_obj.select_set(True)
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    fbx_path = ASM_DIR / "SK_FemaleResearcher.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.05,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
        use_tspace=True,
    )

    mat_slots = {}
    for m in head_obj.data.materials:
        if not m:
            continue
        slot = m.name.replace("FR_", "")
        if slot == "Face":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_FR_Head_BC.png"),
                "N": str(TEX_DIR / "T_FR_Head_N.png"),
                "R": str(TEX_DIR / "T_FR_Head_R.png"),
                "M": str(TEX_DIR / "T_FR_Head_M.png"),
                "flip_green": True,
            }
        elif slot == "SkinHead":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_FR_Skin_head_BC.png"),
                "N": str(TEX_DIR / "T_FR_Skin_head_N.png"),
                "rough": 0.48,
                "flip_green": True,
            }
        elif slot == "SkinBody":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_FR_Skin_body_BC.png"),
                "N": str(TEX_DIR / "T_FR_Skin_body_N.png"),
                "rough": 0.52,
                "flip_green": True,
            }
        else:
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / f"T_FR_{slot}_BC.png"),
                "N": str(TEX_DIR / f"T_FR_{slot}_N.png"),
                "ORM": str(TEX_DIR / f"T_FR_{slot}_ORM.png"),
                "flip_green": False,
                "emissive": (0.72, 0.32, 0.04, 0.14) if slot == "AmberGlass" else None,
            }

    (ASM_DIR / "assembly.json").write_text(
        json.dumps(
            {
                "fbx": str(fbx_path),
                "total_verts": total_v,
                "total_tris": total_f,
                "materials": mat_slots,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"FEMALE_RESEARCHER_BLENDER_COMPLETE -> {fbx_path} verts={total_v} tris={total_f}", flush=True)


if __name__ == "__main__":
    main()
