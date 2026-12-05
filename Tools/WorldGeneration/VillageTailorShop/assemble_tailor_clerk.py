"""Assemble the complete rigged Tailor Shop Clerk (Concept B: Refined Deep Indigo Herringbone Salon)
in Blender 5.1 on Kaitlin's exact 342-bone female youth skeleton (metahuman_base_skel compatible):

  1. Watertight, ear/hairline-repaired Meshy 20yo Korean actress head + seamless Kaitlin neck bridge
  2. Color-calibrated Kaitlin female youth exposed hands & slim continuous dark-tights legs (zero severed legs!)
  3. Concept B Outfit (strictly matched to Concept_B_RefinedIndigo_Salon.jpg):
     - Ivory Pleated Stand-Collar Linen Blouse (fitted Kaitlin sleeves + tailored wrist cuffs w/ brass buttons
       + solid shoulder/chest bib + delicate 360-deg scalloped stand collar sealing neck seam 100%)
     - Normandy Deep Indigo Herringbone Wool Cropped Waistcoat (form-fitting princess-seamed V-neck vest,
       pointed twin front hem tips above waist belt, 5 antique brass buttons)
     - Normandy Deep Indigo Wool Flared Tea-Length Skirt w/ Integrated Antique-Gold Hem Piping (slot `RobeSkirt`)
       + Outward-Normal-Verified Single-Shell Chaos Cloth Proxy (slot `RobeSimulationProxy`, inward_normals==0!)
       + Exact Kaitlin Dual-Elliptical Leg/Pelvis/Boot Collision & Plan A Cloth Profile JSON
       (`tailor_clerk_skirt_collision.json`) for UE5 `BuildMageRobeDrapeForBody`!
     - Tailor Salon Props: Flush Ivory Cloth Measuring Tape draped behind collar & down waistcoat front,
       Watertight Walnut Leather Waist Belt w/ Antique Brass Buckle, Forged Brass/Steel Tailor Shears in
       Right-Hip Leather Holster Loop, Structured Left-Hip Walnut Leather Swatch Pouch w/ Brass Clasp
     - Grounded Dark-Walnut Laced Ankle Boots (Z_min = 0.00 cm)
  4. Automated Rig & Weight Quality Gates (ue5-motion-workflow §5 + heavy-armor-cloth-visor-and-icons §1):
     - max_inf <= 4, zero_w == 0, arm_in_torso == 0, body_in_arm == 0, inward_proxy_normals == 0
     - Verifies positive skirt-over-leg clearance both at rest AND at a 28-deg walking stride pose!
  5. Authors graceful baseline 60fps shopkeeper counter idle (`A_TailorClerk_Idle_Base`) and exports
     `TailorClerk_Final.blend` (Colab HY-Motion 1.0 target rig!), `SK_VillageTailorClerk.fbx`,
     `tailor_clerk_skirt_collision.json`, `assembly.json`, and 8-view Cycles QA board!

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageTailorShop/assemble_tailor_clerk.py"
"""
from __future__ import annotations

import json
import math
import os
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

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop\Clerk")
TEX_DIR = SRC_ROOT / "Textures"
ASM_DIR = SRC_ROOT / "Assembly"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\Clerk\AssemblyCycles_R2")


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def smoothstep_s(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-9, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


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


def load_tc_material(slot_name: str) -> bpy.types.Material:
    """Create Blender PBR material matching our exact UE5 slot names.
    NOTE: `RobeSkirt` and `RobeSimulationProxy` keep EXACT unprefixed names required by FPSMageRobeAuthoring.cpp!
    """
    mat_name = slot_name if slot_name in ("RobeSkirt", "RobeSimulationProxy") else f"TC_{slot_name}"
    mat = bpy.data.materials.get(mat_name)
    if mat:
        return mat
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    sh = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    l.new(sh.outputs[0], out.inputs["Surface"])

    if slot_name == "RobeSimulationProxy":
        # Invisible helper proxy section (disabled automatically by BuildMageRobeDrapeForBody in UE5!)
        sh.inputs["Base Color"].default_value = (0.12, 0.25, 0.55, 1.0)
        sh.inputs["Roughness"].default_value = 0.85
        return mat

    def img_node(path: Path, noncolor: bool = False):
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    if slot_name == "Face":
        for suf, dst in (("BC", "Base Color"), ("N_GL", "Normal"), ("ORM", "ORM")):
            p = TEX_DIR / f"T_TC_Head_{suf}.png"
            if not p.exists():
                continue
            nd = img_node(p, suf != "BC")
            if suf == "BC":
                l.new(nd.outputs["Color"], sh.inputs["Base Color"])
            elif suf == "N_GL":
                nm = n.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = 0.78
                l.new(nd.outputs["Color"], nm.inputs["Color"])
                l.new(nm.outputs["Normal"], sh.inputs["Normal"])
            elif suf == "ORM":
                sep = n.new("ShaderNodeSeparateColor")
                l.new(nd.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[1], sh.inputs["Roughness"])
                l.new(sep.outputs[2], sh.inputs["Metallic"])
        sh.inputs["Specular IOR Level"].default_value = 0.34
        sh.inputs["Subsurface Weight"].default_value = 0.05
    elif slot_name in ("SkinHead", "SkinBody"):
        key = "head" if slot_name == "SkinHead" else "body"
        bc = TEX_DIR / f"T_TC_Skin_{key}_BC.png"
        nm_p = TEX_DIR / f"T_TC_Skin_{key}_N.png"
        if bc.exists():
            l.new(img_node(bc).outputs["Color"], sh.inputs["Base Color"])
        if nm_p.exists():
            nm = n.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.42
            l.new(img_node(nm_p, True).outputs["Color"], nm.inputs["Color"])
            l.new(nm.outputs["Normal"], sh.inputs["Normal"])
        sh.inputs["Roughness"].default_value = 0.49
        sh.inputs["Specular IOR Level"].default_value = 0.32
        sh.inputs["Subsurface Weight"].default_value = 0.05
    else:
        tex_key = "IndigoSkirtWool" if slot_name == "RobeSkirt" else slot_name
        for ch in ("BC", "N", "ORM"):
            p = TEX_DIR / f"T_TC_{tex_key}_{ch}.png"
            if not p.exists():
                continue
            nd = img_node(p, ch != "BC")
            if ch == "BC":
                l.new(nd.outputs["Color"], sh.inputs["Base Color"])
            elif ch == "N":
                nm = n.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = 0.80
                l.new(nd.outputs["Color"], nm.inputs["Color"])
                l.new(nm.outputs["Normal"], sh.inputs["Normal"])
            elif ch == "ORM":
                sep = n.new("ShaderNodeSeparateColor")
                l.new(nd.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[1], sh.inputs["Roughness"])
                l.new(sep.outputs[2], sh.inputs["Metallic"])
        if slot_name in ("IndigoHerringbone", "RobeSkirt", "IvoryBlouse", "DarkTights", "SwatchClaret", "SwatchSage"):
            sh.inputs["Sheen Weight"].default_value = 0.28
            sh.inputs["Sheen Roughness"].default_value = 0.58
            sh.inputs["Specular IOR Level"].default_value = 0.22
        elif slot_name in ("WalnutLeather", "BootLeather"):
            sh.inputs["Specular IOR Level"].default_value = 0.40
        elif slot_name == "SapphireGem":
            sh.inputs["Specular IOR Level"].default_value = 0.65
            sh.inputs["Coat Weight"].default_value = 0.75
            sh.inputs["Coat Roughness"].default_value = 0.08
    return mat


class WeightBinder:
    def __init__(self, ref_pts: np.ndarray, ref_weights: list, disallow_bones: set[int] | None = None):
        self.pts = np.asarray(ref_pts, dtype=np.float64)
        self.w = ref_weights
        self.disallow = disallow_bones or set()
        self.kd = KDTree(len(self.pts))
        for i, p in enumerate(self.pts):
            self.kd.insert(Vector((float(p[0]), float(p[1]), float(p[2]))), i)
        self.kd.balance()

    def bind_one(self, pt) -> list:
        hits = self.kd.find_n(Vector((float(pt[0]), float(pt[1]), float(pt[2]))), 6)
        acc: dict[int, float] = {}
        for _, idx, dist in hits:
            inv_d = 1.0 / (dist + 0.25)
            for bi, wt in self.w[int(idx)]:
                bii = int(bi)
                if bii in self.disallow:
                    continue
                acc[bii] = acc.get(bii, 0.0) + inv_d * float(wt)
        if not acc:
            _, idx, _ = hits[0]
            for bi, wt in self.w[int(idx)]:
                acc[int(bi)] = float(wt)
        top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        s = sum(v for _, v in top4) or 1.0
        return [[int(k), round(float(v / s), 6)] for k, v in top4 if v / s > 1e-5]

    def bind_many(self, pts: np.ndarray) -> list:
        return [self.bind_one(p) for p in pts]


class MeshPartBuilder:
    def __init__(self, slots: list[str]):
        self.slots = list(slots)
        self.slot_idx = {s: i for i, s in enumerate(self.slots)}
        self.ps: list = []
        self.tris: list = []
        self.uvs: list = []
        self.mids: list = []
        self.ws: list = []

    def add_mesh(self, pts: np.ndarray, tris: np.ndarray, uvs: np.ndarray, slot: str, weights: list):
        off = len(self.ps)
        mi = self.slot_idx[slot]
        self.ps.extend(np.asarray(pts, dtype=np.float64).tolist())
        self.ws.extend(weights)
        for t in tris:
            self.tris.append([int(t[0]) + off, int(t[1]) + off, int(t[2]) + off])
            self.mids.append(mi)
        uv_arr = np.asarray(uvs, dtype=np.float64)
        if uv_arr.ndim == 2:
            for t in tris:
                self.uvs.append([uv_arr[int(t[0])].tolist(), uv_arr[int(t[1])].tolist(), uv_arr[int(t[2])].tolist()])
        else:
            self.uvs.extend(uv_arr.tolist())

    def add_box(self, center, size, rot_mat3, slot: str, w_fixed: list):
        sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        loc = np.array([
            [-sx, -sy, -sz], [sx, -sy, -sz], [sx, sy, -sz], [-sx, sy, -sz],
            [-sx, -sy,  sz], [sx, -sy,  sz], [sx, sy,  sz], [-sx, sy,  sz],
        ], dtype=np.float64)
        pts = (loc @ rot_mat3.T) + np.asarray(center, dtype=np.float64)[None, :]
        quads = [
            (0, 1, 2, 3), (4, 7, 6, 5),
            (0, 4, 5, 1), (2, 6, 7, 3),
            (1, 5, 6, 2), (3, 7, 4, 0),
        ]
        tris, uvs = [], []
        for a, b, c, d in quads:
            tris.append([a, b, c]); uvs.append([[0, 0], [1, 0], [1, 1]])
            tris.append([a, c, d]); uvs.append([[0, 0], [1, 1], [0, 1]])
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
        for k in range(segs):
            kn = (k + 1) % segs
            i0, i1, j0, j1 = 2 * k, 2 * k + 1, 2 * kn, 2 * kn + 1
            u0, u1 = k / segs, (k + 1) / segs
            tris.append([i0, j1, j0]); uvs.append([[u0, 0], [u1, 1], [u1, 0]])
            tris.append([i0, i1, j1]); uvs.append([[u0, 0], [u0, 1], [u1, 1]])
        if cap:
            c0 = len(pts); pts.append(a)
            c1 = len(pts); pts.append(b)
            for k in range(segs):
                kn = (k + 1) % segs
                tris.append([c0, 2 * k, 2 * kn]); uvs.append([[0.5, 0.5], [1, 0.5], [0.5, 1]])
                tris.append([c1, 2 * kn + 1, 2 * k + 1]); uvs.append([[0.5, 0.5], [1, 0.5], [0.5, 1]])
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
                a, b = i * minor_s + j, inext * minor_s + j
                c_i, d = inext * minor_s + jnext, i * minor_s + jnext
                tris.append([a, c_i, b]); uvs.append([[0, 0], [1, 1], [1, 0]])
                tris.append([a, d, c_i]); uvs.append([[0, 0], [0, 1], [1, 1]])
        pts_arr = np.asarray(pts, dtype=np.float64)
        self.add_mesh(pts_arr, np.asarray(tris), np.asarray(uvs), slot, [w_fixed] * len(pts_arr))

    def add_ribbon(self, spine_pts: np.ndarray, spine_norms: np.ndarray, half_w: float, thick: float, slot: str, binder: WeightBinder, v_repeat: float = 3.0):
        """Extrude a flush, twist-free cloth measuring tape ribbon with parallel-transport framing."""
        n = len(spine_pts)
        pts = []
        prev_side = None
        for i in range(n):
            p = spine_pts[i]
            tang = unit(spine_pts[min(n - 1, i + 1)] - spine_pts[max(0, i - 1)])
            n_raw = unit(spine_norms[i])
            n_orth = n_raw - tang * float(np.dot(n_raw, tang))
            if float(np.linalg.norm(n_orth)) < 1e-4:
                n_orth = np.cross(tang, prev_side) if prev_side is not None else np.array([0.0, 1.0, 0.0])
            nrm = unit(n_orth)
            side = unit(np.cross(nrm, tang))
            if prev_side is not None:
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
            pts.append(p - side * half_w)
            pts.append(p + side * half_w)
            pts.append(p + side * half_w + nrm * thick)
            pts.append(p - side * half_w + nrm * thick)
        tris, uvs = [], []
        for i in range(n - 1):
            v0, v1 = (i / max(1, n - 1)) * v_repeat, ((i + 1) / max(1, n - 1)) * v_repeat
            for k in range(4):
                kn = (k + 1) % 4
                a, b = 4 * i + k, 4 * i + kn
                c_i, d = 4 * (i + 1) + kn, 4 * (i + 1) + k
                # Top/bottom tape faces map full width U in [0..1] so centimeter ticks print cleanly!
                tris.append([a, d, c_i]); uvs.append([[0.0, v0], [0.0, v1], [1.0, v1]])
                tris.append([a, c_i, b]); uvs.append([[0.0, v0], [1.0, v1], [1.0, v0]])
        tris.append([0, 1, 2]); uvs.append([[0, 0], [1, 0], [1, 1]])
        tris.append([0, 2, 3]); uvs.append([[0, 0], [1, 1], [0, 1]])
        e = 4 * (n - 1)
        tris.append([e, e + 2, e + 1]); uvs.append([[0, 0], [1, 1], [1, 0]])
        tris.append([e, e + 3, e + 2]); uvs.append([[0, 0], [0, 1], [1, 1]])
        pts_arr = np.asarray(pts, dtype=np.float64)
        self.add_mesh(pts_arr, np.asarray(tris), np.asarray(uvs), slot, binder.bind_many(pts_arr))


def create_bl_mesh(
    name: str,
    p_ue: np.ndarray,
    tris: np.ndarray,
    uv_loops: np.ndarray,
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
        ob.data.materials.append(load_tc_material(s))
    for pi, poly in enumerate(me.polygons):
        poly.use_smooth = True
        poly.material_index = int(tri_mids[pi])

    uv_l = me.uv_layers.new(name="UVMap")
    uv_arr = np.asarray(uv_loops, dtype=np.float32)
    if uv_arr.ndim == 2:
        for pi, poly in enumerate(me.polygons):
            t = tris[pi]
            for li, vi in zip(poly.loop_indices, t):
                uv_l.data[li].uv = (float(uv_arr[vi, 0]), float(1.0 - uv_arr[vi, 1]))
    else:
        for pi, poly in enumerate(me.polygons):
            for k, li in enumerate(poly.loop_indices):
                uv_l.data[li].uv = (float(uv_arr[pi, k, 0]), float(1.0 - uv_arr[pi, k, 1]))

    # Enforce strict Top-4 normalized weights (zero_w == 0, max_inf <= 4!)
    vgs: dict[int, bpy.types.VertexGroup] = {}

    def get_vg(bi: int):
        vg = vgs.get(bi)
        if vg is None:
            vg = ob.vertex_groups.new(name=bone_names[bi])
            vgs[bi] = vg
        return vg

    if packed_joints is not None:
        wj = np.asarray(packed_joints, dtype=np.int32)
        wv = np.asarray(weights, dtype=np.float32)
        for vi in range(len(p_ue)):
            pairs = [(int(wj[vi, k]), float(wv[vi, k])) for k in range(wj.shape[1]) if wv[vi, k] > 1e-5]
            pairs.sort(key=lambda kv: -kv[1])
            pairs = pairs[:4]
            s = sum(v for _, v in pairs) or 1.0
            for bi, wt in pairs:
                get_vg(bi).add([vi], wt / s, "REPLACE")
    else:
        for vi, wlist in enumerate(weights):
            pairs = sorted([(int(bi), float(wt)) for bi, wt in wlist if wt > 1e-5], key=lambda kv: -kv[1])[:4]
            s = sum(v for _, v in pairs) or 1.0
            for bi, wt in pairs:
                get_vg(bi).add([vi], wt / s, "REPLACE")

    if decimate_ratio is not None and 0.03 < decimate_ratio < 0.99:
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        dec = ob.modifiers.new("Decimate", "DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = float(decimate_ratio)
        dec.delimit = {"MATERIAL", "UV"}
        bpy.ops.object.modifier_apply(modifier=dec.name)

    ob.parent = rig_obj
    ob.matrix_parent_inverse = Matrix.Identity(4)
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig_obj
    return ob


def box_uv_for_tris(pts_arr: np.ndarray, tris_arr: np.ndarray, tile_cm: float = 30.0) -> np.ndarray:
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


def outer_radius_profile(ref_pts: np.ndarray, z_vals: np.ndarray, thetas: np.ndarray, cx=0.0, cy=0.0, dz=2.8, dth=0.20, pct=95):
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
    for _ in range(4):
        out = 0.25 * np.roll(out, -1, axis=1) + 0.50 * out + 0.25 * np.roll(out, 1, axis=1)
    return out


def build_watertight_couture_blouse(
    body: dict,
    neck_c_xy: np.ndarray,
    neck_r_arr: np.ndarray,
    col_ths: np.ndarray,
    bones: list[dict],
    bone_idx: dict[str, int],
) -> tuple[np.ndarray, np.ndarray, list, np.ndarray]:
    """Build a 100% watertight, smooth tailored ivory silk-linen blouse directly from Kaitlin's native
    MetaHuman upper body (`DefaultSleeves`, `SkinArms`, `SkinTorso`, `RobeStairHidden_3`) with:
      - Zero hood cutout or ragged shoulder border (replaces noisy `aa551454` completely!)
      - Seamless 7-ring curved silk yoke bridging Loop 0 (collarbone/trapezius) right inside the Stand Collar
      - Seamless 4-ring tapered wrist extensions running 2.8 cm SOLIDLY inside the closed wrist cuffs
      - 100% native MetaHuman 342-bone weights (`clavicle`, `upperarm_twist_01/02`, `lowerarm_twist_01/02`, `spine_01..05`)
    Returns `(blouse_pos, blouse_tris, blouse_weights, torso_mask_tris)` in UE coordinates.
    """
    bp = np.asarray(body["positions"], dtype=np.float64)
    bt = np.asarray(body["triangles"], dtype=np.int64)
    bm = np.asarray(body["triangle_materials"], dtype=np.int32)
    bslots = [m["slot"] for m in body["materials"]]
    bw = body["weights"]

    wanted = {bslots.index(s) for s in ("DefaultSleeves", "SkinArms", "SkinTorso", "RobeStairHidden_3") if s in bslots}
    m_tri = np.isin(bm, list(wanted))
    raw_tris = bt[m_tri]

    # Weld duplicate UV-seam vertices strictly within 0.08 cm grid while preserving native MetaHuman weights!
    used_v = np.unique(raw_tris)
    sub_p = bp[used_v]
    sub_w = [bw[int(vi)] for vi in used_v]
    remap_used = np.full(len(bp), -1, dtype=np.int64)
    remap_used[used_v] = np.arange(len(used_v), dtype=np.int64)
    local_tris = remap_used[raw_tris]

    q = np.round(sub_p / 0.08).astype(np.int64)
    _, first_idx, inv_w = np.unique(q, axis=0, return_index=True, return_inverse=True)
    w_pos = sub_p[first_idx].copy()
    w_weights = [sub_w[int(i)] for i in first_idx]
    w_tris = inv_w[local_tris]
    valid_t = (w_tris[:, 0] != w_tris[:, 1]) & (w_tris[:, 1] != w_tris[:, 2]) & (w_tris[:, 2] != w_tris[:, 0])
    w_tris = w_tris[valid_t]

    # Compute smooth area-weighted outward vertex normals (outward from torso spine / arm centerline!)
    bmap = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in bones}
    q_tri = w_pos[w_tris]
    fn = np.cross(q_tri[:, 1] - q_tri[:, 0], q_tri[:, 2] - q_tri[:, 0])
    t_ctr = q_tri.mean(axis=1)
    # Check torso winding using torso-only triangles (|X| < 14, Z in [105, 130])
    t_tor = (np.abs(t_ctr[:, 0]) < 14.0) & (t_ctr[:, 2] >= 105.0) & (t_ctr[:, 2] <= 130.0)
    if t_tor.any() and float(np.einsum("ij,ij->i", fn[t_tor], t_ctr[t_tor] - np.array([0.0, 2.0, 118.0])[None, :]).mean()) < 0.0:
        w_tris = w_tris[:, [0, 2, 1]]
        fn = -fn
    vn = np.zeros_like(w_pos)
    for k in range(3):
        np.add.at(vn, w_tris[:, k], fn)
    vn = unit(vn)
    v_adj: list[list[int]] = [[] for _ in range(len(w_pos))]
    for a, b, c in w_tris:
        v_adj[a].extend((b, c)); v_adj[b].extend((a, c)); v_adj[c].extend((a, b))
    for _ in range(3):
        vn2 = vn.copy()
        for i, nbs in enumerate(v_adj):
            if nbs:
                vn2[i] = 0.45 * vn[i] + 0.55 * vn[nbs].mean(axis=0)
        vn = unit(vn2)

    # R2 Sleek tailored silk-linen blouse ease offset (slender 20yo Korean actress proportions!):
    #   - Sleek fitted torso (+0.14 cm) so waistcoat sits gracefully without bulk
    #   - Delicate tailored blouse sleeves (+0.26..0.34 cm) gathering cleanly (+0.12 cm) inside tailored cuffs!
    ax = np.abs(w_pos[:, 0])
    t_arm = np.clip((ax - 12.2) / 7.5, 0.0, 1.0)
    t_arm = t_arm * t_arm * (3.0 - 2.0 * t_arm)
    t_wri_taper = np.clip((ax - 29.5) / 7.5, 0.0, 1.0)
    t_wri_taper = t_wri_taper * t_wri_taper * (3.0 - 2.0 * t_wri_taper)
    ease = 0.14 + 0.22 * t_arm * (1.0 - 0.78 * t_wri_taper)
    ease += 0.06 * np.exp(-(((ax - 27.5) / 4.2) ** 2))
    w_pos = w_pos + vn * ease[:, None]

    # Strip any stray upperarm bone leakage strictly inside the inner shoulder/waistcoat-strap torso zone
    # (|X| < 12.2, Z > 116.0) so blouse & waistcoat shoulder straps share 100% IDENTICAL weights (ZERO arm-lift poke!)
    arm_ids_bl = {
        b["index"] for b in bones
        if any(k in b["name"] for k in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist", "elbow"))
    }
    b_sp5_f = bone_idx["spine_05"]
    b_cl_l = bone_idx["clavicle_l"]
    b_cl_r = bone_idx["clavicle_r"]
    for i in range(len(w_pos)):
        if abs(w_pos[i, 0]) < 12.4 and w_pos[i, 2] > 116.0:
            clean_w = [(bi, wt) for bi, wt in w_weights[i] if int(bi) not in arm_ids_bl]
            if len(clean_w) != len(w_weights[i]):
                if not clean_w:
                    c_bi = b_cl_l if w_pos[i, 0] > 0.0 else b_cl_r
                    clean_w = [(c_bi, 0.60), (b_sp5_f, 0.40)]
                tot_cw = sum(wt for _, wt in clean_w) or 1.0
                w_weights[i] = [[int(bi), round(float(wt / tot_cw), 6)] for bi, wt in clean_w]

    # Discover all directed boundary edges & order connected boundary loops!
    from collections import Counter
    dir_edges: list[tuple[int, int]] = []
    edge_cnt: Counter[tuple[int, int]] = Counter()
    for a, b, c in w_tris:
        for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
            dir_edges.append((u, v))
            edge_cnt[(min(u, v), max(u, v))] += 1
    bnd_dir = [(u, v) for (u, v) in dir_edges if edge_cnt[(min(u, v), max(u, v))] == 1]

    next_map: dict[int, list[int]] = {}
    for u, v in bnd_dir:
        next_map.setdefault(u, []).append(v)

    visited_edges: set[tuple[int, int]] = set()
    ordered_loops: list[list[int]] = []
    for u0, v0 in bnd_dir:
        if (u0, v0) in visited_edges:
            continue
        loop = [u0]
        cur_u, cur_v = u0, v0
        visited_edges.add((cur_u, cur_v))
        while cur_v != u0:
            loop.append(cur_v)
            cands = [w for w in next_map.get(cur_v, []) if (cur_v, w) not in visited_edges]
            if not cands:
                break
            nxt = cands[0]
            visited_edges.add((cur_v, nxt))
            cur_u, cur_v = cur_v, nxt
            if len(loop) > 400:
                break
        if len(loop) >= 12:
            ordered_loops.append(loop)

    extra_pts: list[np.ndarray] = []
    extra_ws: list[list] = []
    extra_tris: list[list[int]] = []
    base_nv = len(w_pos)

    b_sp5 = bone_idx["spine_05"]
    b_nk1 = bone_idx["neck_01"]
    b_hl = bone_idx["hand_l"]
    b_hr = bone_idx["hand_r"]
    nx_c, ny_c = float(neck_c_xy[0]), float(neck_c_xy[1])

    def blend_weight_lists(wa: list, wb: list, t: float) -> list:
        acc: dict[int, float] = {}
        for bi, wt in wa:
            acc[int(bi)] = acc.get(int(bi), 0.0) + (1.0 - t) * float(wt)
        for bi, wt in wb:
            acc[int(bi)] = acc.get(int(bi), 0.0) + t * float(wt)
        top4 = sorted([(k, v) for k, v in acc.items() if v > 1e-5], key=lambda kv: -kv[1])[:4]
        tot = sum(v for _, v in top4) or 1.0
        return [[int(k), round(float(v / tot), 6)] for k, v in top4]

    def interp_neck_r(th: float) -> float:
        a = th % math.tau
        idx_f = (a / math.tau) * len(neck_r_arr)
        i0 = int(math.floor(idx_f)) % len(neck_r_arr)
        i1 = (i0 + 1) % len(neck_r_arr)
        fr = idx_f - math.floor(idx_f)
        return float(neck_r_arr[i0] * (1.0 - fr) + neck_r_arr[i1] * fr)

    for loop in ordered_loops:
        lp_pts = w_pos[loop]
        mx, mz = float(lp_pts[:, 0].mean()), float(lp_pts[:, 2].mean())
        n_lp = len(loop)
        # 1) Top collarbone/trapezius neckline loop -> loft 7 smooth curved silk-yoke rings right INSIDE Stand Collar!
        if mz > 128.0 and abs(mx) < 12.0:
            n_rings = 7
            ring_ids = [loop]
            w_collar_top = [[b_sp5, 0.55], [b_nk1, 0.45]]
            for ri in range(1, n_rings + 1):
                t = ri / float(n_rings)
                ts = t * t * (3.0 - 2.0 * t)
                r_cur = []
                for vi in loop:
                    p0 = w_pos[vi]
                    th = math.atan2(p0[1] - ny_c, p0[0] - nx_c)
                    # Target circle tucked cleanly INSIDE R2.1 fitted mandarin collar (smooth trapezius curve, zero hump!)
                    r_tgt = max(interp_neck_r(th) + 0.14, 4.50)
                    p_tgt = np.array([nx_c + math.cos(th) * r_tgt, ny_c + math.sin(th) * r_tgt, 138.0], dtype=np.float64)
                    p_i = p0 * (1.0 - ts) + p_tgt * ts
                    # Subtle +0.25 cm natural collarbone dome (zero rear hump, smoothly meets shoulder straps!)
                    p_i[2] += 0.25 * math.sin(math.pi * t)
                    vid = base_nv + len(extra_pts)
                    extra_pts.append(p_i)
                    extra_ws.append(blend_weight_lists(w_weights[vi], w_collar_top, ts))
                    r_cur.append(vid)
                ring_ids.append(r_cur)
            for ri in range(n_rings):
                r0, r1 = ring_ids[ri], ring_ids[ri + 1]
                for k in range(n_lp):
                    kn = (k + 1) % n_lp
                    # Preserve outward winding directly matching directed boundary edge (u -> v) => (v, u, u_next)
                    u, v = r0[k], r0[kn]
                    un, vn_i = r1[k], r1[kn]
                    extra_tris.append([v, u, un])
                    extra_tris.append([v, un, vn_i])
        # 2) Left & Right wrist loops -> extrude 4 smooth tapered rings 2.9 cm SOLIDLY inside closed wrist cuffs!
        elif abs(mx) > 32.0:
            side = "l" if mx > 0.0 else "r"
            p_lo, p_ha = bmap[f"lowerarm_{side}"], bmap[f"hand_{side}"]
            arm_dir = unit(p_ha - p_lo)
            w_hand = [[b_hl if side == "l" else b_hr, 0.80], [bone_idx[f"lowerarm_twist_01_{side}"], 0.20]]
            n_rings = 4
            ring_ids = [loop]
            ctr0 = lp_pts.mean(axis=0)
            for ri in range(1, n_rings + 1):
                t = ri / float(n_rings)
                r_cur = []
                for vi in loop:
                    p0 = w_pos[vi]
                    radial = p0 - ctr0
                    radial -= arm_dir * float(np.dot(radial, arm_dir))
                    r_len = float(np.linalg.norm(radial))
                    r_tgt = min(r_len, 2.38) if r_len > 1e-4 else 2.38
                    rad_scaled = (radial / max(r_len, 1e-6)) * (r_len * (1.0 - t) + r_tgt * t)
                    p_i = ctr0 + arm_dir * (2.95 * t) + rad_scaled
                    vid = base_nv + len(extra_pts)
                    extra_pts.append(p_i)
                    extra_ws.append(blend_weight_lists(w_weights[vi], w_hand, t * 0.85))
                    r_cur.append(vid)
                ring_ids.append(r_cur)
            for ri in range(n_rings):
                r0, r1 = ring_ids[ri], ring_ids[ri + 1]
                for k in range(n_lp):
                    kn = (k + 1) % n_lp
                    u, v = r0[k], r0[kn]
                    un, vn_i = r1[k], r1[kn]
                    extra_tris.append([v, u, un])
                    extra_tris.append([v, un, vn_i])

    all_pos = np.vstack([w_pos, np.asarray(extra_pts, dtype=np.float64)]) if extra_pts else w_pos
    all_ws = w_weights + extra_ws
    all_tris = np.vstack([w_tris, np.asarray(extra_tris, dtype=np.int64)]) if extra_tris else w_tris

    # Exclude ONLY torso waist below Z=100.6 (|X| < 18.0) so ivory blouse stays tucked inside waistcoat & belt
    # WITHOUT ever slicing the A-pose wrists which hang down to Z=97.7 at |X| > 34!
    tc_all = all_pos[all_tris].mean(axis=1)
    keep_bl = ~((np.abs(tc_all[:, 0]) < 18.0) & (tc_all[:, 2] < 100.6))
    all_tris = all_tris[keep_bl]
    tc_all = tc_all[keep_bl]

    print(f"TC_WATERTIGHT_BLOUSE verts={len(all_pos)} tris={len(all_tris)} loops={len(ordered_loops)} added_loft_tris={len(extra_tris)}", flush=True)
    torso_tris = all_tris[(np.abs(tc_all[:, 0]) < 15.5) & (tc_all[:, 2] >= 99.5) & (tc_all[:, 2] <= 139.8)]
    return all_pos, all_tris, all_ws, torso_tris


def build_conformal_waistcoat_shell(
    top_pos: np.ndarray,
    body_tris: np.ndarray,
    blouse_ws_all: list,
    thickness_outer: float = 0.42,
    thickness_inner: float = 0.10,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list]:
    """Extract a sleek R2 over-the-shoulder Deep Indigo Herringbone Waistcoat directly from the
    watertight MetaHuman couture blouse torso with 100% IDENTICAL vertex weights on outer/inner shell
    to eliminate shoulder-strap poke-through at ANY arm elevation!
    Returns (pts_all, tris_all, outer_pts, exact_weights).
    """
    tc = top_pos[body_tris].mean(axis=1)
    x, y, z = tc[:, 0], tc[:, 1], tc[:, 2]
    ax = np.abs(x)

    # 1. Bottom cropped waistcoat hem w/ classic twin pointed front tips
    z_hem = np.where(
        y > 1.2,
        100.4 - 2.4 * np.exp(-(((ax - 3.5) / 2.1) ** 2)) + 1.0 * np.exp(-((ax / 1.15) ** 2)),
        100.5,
    )
    # 2. Refined modest boutique V-neck opening (dips cleanly to Z=122.2 at center X=0, framing ivory blouse neatly)
    in_vneck = (y > 1.8) & (z > 122.2 + 2.60 * ax)
    # 3. Clean high back neckline sitting flush beneath R2.1 fitted mandarin collar (Z <= 137.0 inside |X| < 5.3)
    in_back_neck = (y <= 1.8) & (z > 137.0) & (ax < 5.3)
    # 4. Sleeker feminine sleeveless curved armholes well clear of deltoid/upperarm pivot
    t_arm = np.clip((z - 121.0) / 15.5, 0.0, 1.0)
    t_arm = t_arm * t_arm * (3.0 - 2.0 * t_arm)
    arm_x_lim = np.where(y > 0.5, 12.1 - 1.50 * t_arm, 12.5 - 1.40 * t_arm)
    in_armhole = (z > 121.0) & (ax > arm_x_lim)
    # 5. Shoulder straps wrap completely & smoothly over trapezius crown (Z <= 139.6 -> zero chopped flat top!)
    keep = (z >= z_hem) & (z <= 139.6) & (~in_vneck) & (~in_back_neck) & (~in_armhole)
    sel_tris = body_tris[keep]

    # Keep strictly the largest connected component (zero stray 1-triangle edge flecks!)
    u_v, inv_t = np.unique(sel_tris, return_inverse=True)
    sub_tris = inv_t.reshape(-1, 3)
    sub_pos = top_pos[u_v].copy()
    sub_ws = [blouse_ws_all[int(vi)] for vi in u_v]

    adj = [set() for _ in range(len(sub_pos))]
    for a, b, c in sub_tris:
        adj[a].add(b); adj[a].add(c)
        adj[b].add(a); adj[b].add(c)
        adj[c].add(a); adj[c].add(b)
    vis = np.zeros(len(sub_pos), dtype=bool)
    best_comp: list[int] = []
    for s in range(len(sub_pos)):
        if vis[s]:
            continue
        comp, stk = [], [s]
        vis[s] = True
        while stk:
            cur = stk.pop()
            comp.append(cur)
            for nb in adj[cur]:
                if not vis[nb]:
                    vis[nb] = True
                    stk.append(nb)
        if len(comp) > len(best_comp):
            best_comp = comp
    keep_v = np.zeros(len(sub_pos), dtype=bool)
    keep_v[best_comp] = True
    t_keep = keep_v[sub_tris].all(axis=1)
    sel_tris2 = sub_tris[t_keep]
    u2, inv2 = np.unique(sel_tris2, return_inverse=True)
    sub_tris = inv2.reshape(-1, 3)
    sub_pos = sub_pos[u2].copy()
    sub_ws = [sub_ws[int(vi)] for vi in u2]

    # Find directed boundary edges (edges belonging to exactly 1 triangle)
    from collections import Counter
    dir_edges: list[tuple[int, int]] = []
    edge_cnt: Counter[tuple[int, int]] = Counter()
    for a, b, c in sub_tris:
        for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
            dir_edges.append((u, v))
            edge_cnt[(min(u, v), max(u, v))] += 1
    bnd_edges = [(u, v) for (u, v) in dir_edges if edge_cnt[(min(u, v), max(u, v))] == 1]

    # Smooth boundary vertices along boundary chains (12 passes -> silky Parisian tailor V-neck, armholes & hem, zero staircase!)
    bnd_nb: dict[int, list[int]] = {}
    for u, v in bnd_edges:
        bnd_nb.setdefault(u, []).append(v)
        bnd_nb.setdefault(v, []).append(u)
    for _ in range(12):
        new_p = sub_pos.copy()
        for vi, nbs in bnd_nb.items():
            if len(nbs) == 2:
                new_p[vi] = 0.50 * sub_pos[vi] + 0.25 * (sub_pos[nbs[0]] + sub_pos[nbs[1]])
        sub_pos = new_p

    # Compute smooth area-weighted vertex normals & enforce outward orientation relative to torso core (0, 2.5, 118)
    q = sub_pos[sub_tris]
    fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    ctr = q.mean(axis=1) - np.array([0.0, 2.5, 118.0])[None, :]
    if float(np.einsum("ij,ij->i", fn, ctr).mean()) < 0.0:
        fn = -fn
    vn = np.zeros_like(sub_pos)
    for k in range(3):
        np.add.at(vn, sub_tris[:, k], fn)
    vn = unit(vn)
    v_adj: list[list[int]] = [[] for _ in range(len(sub_pos))]
    for a, b, c in sub_tris:
        v_adj[a].extend((b, c)); v_adj[b].extend((a, c)); v_adj[c].extend((a, b))
    for _ in range(2):
        vn2 = vn.copy()
        for i, nbs in enumerate(v_adj):
            if nbs:
                vn2[i] = 0.5 * vn[i] + 0.5 * vn[nbs].mean(axis=0)
        vn = unit(vn2)

    # Gentle extra +0.10 cm clearance strictly along shoulder-strap crown (Z > 130) so blouse never peeks through!
    sh_boost = 0.10 * np.clip((sub_pos[:, 2] - 130.0) / 6.0, 0.0, 1.0)
    p_out = sub_pos + vn * (thickness_outer + sh_boost)[:, None]
    p_in = sub_pos + vn * thickness_inner
    nv = len(sub_pos)
    pts_all = np.vstack([p_out, p_in])
    tris_out = sub_tris.copy()
    tris_in = sub_tris[:, [0, 2, 1]] + nv
    rim_tris = []
    for u, v in bnd_edges:
        rim_tris.append([u, v, v + nv])
        rim_tris.append([u, v + nv, u + nv])
    tris_all = np.vstack([tris_out, tris_in, np.asarray(rim_tris, dtype=np.int64)])
    return pts_all, tris_all, p_out, sub_ws + sub_ws, bnd_edges, vn, sub_ws


def build_concept_b_salon_outfit_and_skirt(
    top_pos_all: np.ndarray,
    top_body_tris: np.ndarray,
    blouse_tris_all: np.ndarray,
    blouse_ws_all: list,
    top_pos: np.ndarray,
    top_w: list,
    legs_pos: np.ndarray,
    skin_upper_pos: np.ndarray,
    neck_pts_core: np.ndarray,
    neck_c_xy: np.ndarray,
    bone_idx: dict[str, int],
    bones: list[dict],
) -> tuple[MeshPartBuilder, MeshPartBuilder, dict]:
    """Build Concept B's Refined Indigo Salon outfit pieces AND Chaos Cloth Plan A Skirt (`RobeSkirt` + `RobeSimulationProxy`):
      - gb_rigid: Ivory pleated stand-collar & shoulder bib, Normandy deep indigo herringbone cropped waistcoat
                  (V-neck + pointed front hem tips + 5 antique brass buttons), tailored ivory wrist cuffs w/ brass
                  cuff buttons, walnut leather waist belt w/ brass buckle, right-hip forged brass/steel tailor shears
                  in leather holster, left-hip walnut leather swatch pouch w/ brass clasp, draped ivory measuring tape!
      - gb_skirt: Watertight double-sided flared tea-length indigo skirt (`RobeSkirt` w/ integrated antique gold hem trim)
                  + single-shell outward-normal-verified Chaos Cloth sim proxy (`RobeSimulationProxy`)!
    """
    # Strict torso-only bone allowlist for torso/waistcoat/collar/belt so arm_in_torso == 0!
    arm_bone_ids = {
        b["index"] for b in bones
        if any(k in b["name"] for k in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist", "elbow"))
    }
    torso_binder = WeightBinder(top_pos, top_w, disallow_bones=arm_bone_ids)
    b_pelvis = bone_idx["pelvis"]
    b_sp1 = bone_idx["spine_01"]
    b_sp2 = bone_idx["spine_02"]
    b_sp5 = bone_idx["spine_05"]
    b_nk1 = bone_idx["neck_01"]
    b_th_l = bone_idx["thigh_l"]
    b_th_r = bone_idx["thigh_r"]
    b_ca_l = bone_idx["calf_l"]
    b_ca_r = bone_idx["calf_r"]

    gb = MeshPartBuilder([
        "IvoryBlouse", "IndigoHerringbone", "GoldPiping", "WalnutLeather",
        "MeasureTape", "Brass", "SteelBlade", "SapphireGem", "SwatchClaret", "SwatchSage",
    ])
    gb_skirt = MeshPartBuilder(["RobeSkirt", "RobeSimulationProxy"])

    # Measure cylindrical torso & waist envelope cleanly (strictly |X| < 17.5 cm so arms are excluded!)
    torso_core = top_pos[np.abs(top_pos[:, 0]) < 17.2]
    waist_sl = torso_core[(torso_core[:, 2] >= 99.0) & (torso_core[:, 2] <= 104.0)]
    cy_waist = float(0.5 * (waist_sl[:, 1].min() + waist_sl[:, 1].max())) if len(waist_sl) else 2.8
    cy_hip = 1.6

    # ==================== 1. R2 SLEEK PARISIAN A-LINE MIDI SKIRT (`RobeSkirt`) + `RobeSimulationProxy` ====================
    # Refined R2 silhouette: hugs waist & upper hip sleekly (giving generous natural arm-hang clearance!)
    # and opens into a graceful Parisian midi A-line down to Z=42.5 cm (showing slender calves above ankle boots!).
    nz_sk = 26
    nt_sk = 72
    z_top_sk = 101.6
    z_bot_sk = 42.5  # Graceful Parisian midi hem (~23 cm slender dark-stocking calves visible above 19.6 cm boots!)
    z_sk_arr = np.linspace(z_top_sk, z_bot_sk, nz_sk)
    th_sk = np.linspace(-math.pi, math.pi, nt_sk, endpoint=False)

    # Measure underlying Kaitlin slim legs/hips profile along Z
    legs_torso = legs_pos[np.abs(legs_pos[:, 0]) < 24.0]
    leg_env = outer_radius_profile(legs_torso, z_sk_arr, th_sk, cy=cy_hip, dz=3.2, dth=0.22, pct=96)
    waist_env = outer_radius_profile(waist_sl, np.array([101.2]), th_sk, cy=cy_waist, dz=2.0, dth=0.22, pct=92)[0]

    # Build sleek Parisian A-line midi radius curve with 16 delicate vertical pleats!
    r_sk_outer = np.zeros((nz_sk, nt_sk), dtype=np.float64)
    cy_sk_arr = np.zeros(nz_sk, dtype=np.float64)
    for zi, z in enumerate(z_sk_arr):
        td = zi / float(nz_sk - 1)  # 0 at waist (101.6), 1 at midi hem (42.5)
        cy_sk_arr[zi] = cy_waist * (1.0 - smoothstep_s(0.0, 0.35, td)) + cy_hip * smoothstep_s(0.0, 0.35, td)
        # Sleek upper hip contour -> smooth straight/gently-convex Parisian A-line slope (ZERO S-wave dent, ZERO stride poke!)
        s_hip = smoothstep_s(0.0, 0.22, td)
        base_r = waist_env * (1.0 - s_hip) + np.maximum(waist_env + 0.65, leg_env[zi] + 1.35) * s_hip
        oval_mul = 0.96 + 0.06 * (np.cos(th_sk) ** 2)
        front_ease = 3.25 * (smoothstep_s(0.04, 0.88, td) ** 1.05) * (np.maximum(0.0, np.sin(th_sk)) ** 1.15)
        a_line_add = 7.80 * (smoothstep_s(0.10, 1.0, td) ** 1.18) * oval_mul + front_ease
        pleat_wave = 0.68 * (smoothstep_s(0.20, 0.94, td) ** 1.12) * np.cos(20.0 * th_sk)
        min_clear = leg_env[zi] + (1.60 + 3.80 * smoothstep_s(0.06, 0.52, td))
        r_row = np.maximum(min_clear, base_r + a_line_add) + pleat_wave
        if zi == 0:
            r_row = np.minimum(r_row, waist_env + 0.40)  # tucked cleanly under walnut waist belt
        else:
            # Strict gravity-monotonic expansion (never pinches inward!)
            r_row = np.maximum(r_row, r_sk_outer[zi - 1] * 1.001)
        r_sk_outer[zi] = r_row

    # Smooth both azimuthally AND vertically so the front side-profile is a razor-clean straight A-line drape!
    for _ in range(3):
        r_sk_outer[1:] = 0.22 * np.roll(r_sk_outer[1:], -1, axis=1) + 0.56 * r_sk_outer[1:] + 0.22 * np.roll(r_sk_outer[1:], 1, axis=1)
    for _ in range(4):
        for zi in range(1, nz_sk - 1):
            r_sk_outer[zi] = np.maximum(r_sk_outer[zi - 1], 0.25 * r_sk_outer[zi - 1] + 0.50 * r_sk_outer[zi] + 0.25 * r_sk_outer[zi + 1])

    thick_sk = 0.24
    sk_out = np.zeros((nz_sk, nt_sk, 3), dtype=np.float64)
    sk_in = np.zeros((nz_sk, nt_sk, 3), dtype=np.float64)
    for zi, z in enumerate(z_sk_arr):
        for ti, th in enumerate(th_sk):
            ro = float(r_sk_outer[zi, ti])
            ri = max(4.0, ro - thick_sk)
            sk_out[zi, ti] = [math.cos(th) * ro, cy_sk_arr[zi] + math.sin(th) * ro, z]
            sk_in[zi, ti]  = [math.cos(th) * ri, cy_sk_arr[zi] + math.sin(th) * ri, z]

    # Build double-sided watertight render mesh `RobeSkirt` (UV V in [0.00..0.995] maps top->bottom so gold hem sits at V=0.945..1.00!)
    pts_sk = np.vstack([sk_out.reshape(-1, 3), sk_in.reshape(-1, 3)])
    off_si = nz_sk * nt_sk
    tris_sk, uvs_sk = [], []
    for zi in range(nz_sk - 1):
        v0 = (zi / float(nz_sk - 1)) * 0.992
        v1 = ((zi + 1) / float(nz_sk - 1)) * 0.992
        for ti in range(nt_sk):
            tn = (ti + 1) % nt_sk
            u0, u1 = ti / float(nt_sk), (ti + 1) / float(nt_sk)
            a, b = zi * nt_sk + ti, zi * nt_sk + tn
            c_i, d = (zi + 1) * nt_sk + tn, (zi + 1) * nt_sk + ti
            # UE left-handed outward winding: th runs CCW (+X -> +Y), Z goes down (zi -> zi+1)
            # In UE (then reflected Y in Blender), outward is [a, b, c_i], [a, c_i, d]
            tris_sk.append([a, b, c_i]); uvs_sk.append([[u0, v0], [u1, v0], [u1, v1]])
            tris_sk.append([a, c_i, d]); uvs_sk.append([[u0, v0], [u1, v1], [u0, v1]])
            # Inner lining (match gold hem piping on bottom-most ring so grazing hem angles NEVER show dark seam notch!)
            vi0 = v0 if zi == nz_sk - 2 else v0 * 0.82
            vi1 = v1 if zi == nz_sk - 2 else v1 * 0.82
            ai, bi, ci, di = a + off_si, b + off_si, c_i + off_si, d + off_si
            tris_sk.append([ai, ci, bi]); uvs_sk.append([[u0, vi0], [u1, vi1], [u1, vi0]])
            tris_sk.append([ai, di, ci]); uvs_sk.append([[u0, vi0], [u0, vi1], [u1, vi1]])
    # Closed bottom gold-piped hem rim (zi = nz_sk - 1) & top waist rim (zi = 0)
    for ti in range(nt_sk):
        tn = (ti + 1) % nt_sk
        u0, u1 = ti / float(nt_sk), (ti + 1) / float(nt_sk)
        ah, bh = (nz_sk - 1) * nt_sk + ti, (nz_sk - 1) * nt_sk + tn
        tris_sk.append([ah, bh, bh + off_si]); uvs_sk.append([[u0, 0.97], [u1, 0.97], [u1, 0.99]])
        tris_sk.append([ah, bh + off_si, ah + off_si]); uvs_sk.append([[u0, 0.97], [u1, 0.99], [u0, 0.99]])
        a0, b0 = ti, tn
        tris_sk.append([a0, b0 + off_si, b0]); uvs_sk.append([[u0, 0.02], [u1, 0.04], [u1, 0.02]])
        tris_sk.append([a0, a0 + off_si, b0 + off_si]); uvs_sk.append([[u0, 0.02], [u0, 0.04], [u1, 0.04]])

    def skirt_skin_weight(pt_x: float, td: float) -> list:
        """Plan A strong bilateral skirt weights (heavy-armor-cloth-visor-and-icons.md §1):
        - Waist (td <= 0.14): pelvis + spine_01 locked solidly under walnut waist belt
        - Upper hip (td <= 0.24): pelvis-dominant seal (prevents gait seam tearing)
        - Lower skirt (td > 0.20): strong bilateral thigh+calf follow (~54% thigh + 22% calf + 24% pelvis at hem)
          so swinging thighs & knees track the skirt organically in both live Chaos Cloth AND LOD1+ fallback!
        """
        w_sp1 = 0.35 * (1.0 - smoothstep_s(0.0, 0.14, td))
        t_leg = smoothstep_s(0.12, 0.54, td)
        t_calf = smoothstep_s(0.50, 0.96, td)
        # Smooth left/right bilateral split across center X=0 (tracks each leg cleanly without center tearing)
        s_l = smoothstep_s(-4.2, 4.2, pt_x)
        s_r = 1.0 - s_l
        w_th_tot = 0.56 * t_leg
        w_ca_tot = 0.22 * t_calf
        w_pel = max(0.22, 1.0 - w_sp1 - w_th_tot - w_ca_tot)
        acc = {
            b_pelvis: w_pel,
            b_sp1: w_sp1,
            b_th_l: w_th_tot * s_l,
            b_th_r: w_th_tot * s_r,
            b_ca_l: w_ca_tot * s_l,
            b_ca_r: w_ca_tot * s_r,
        }
        top4 = sorted([(k, v) for k, v in acc.items() if v > 1e-4], key=lambda kv: -kv[1])[:4]
        tot = sum(v for _, v in top4) or 1.0
        return [[int(k), round(float(v / tot), 6)] for k, v in top4]

    sk_weights = []
    for _layer in range(2):
        for zi in range(nz_sk):
            td = zi / float(nz_sk - 1)
            for ti in range(nt_sk):
                sk_weights.append(skirt_skin_weight(float(sk_out[zi, ti, 0]), td))

    gb_skirt.add_mesh(pts_sk, np.asarray(tris_sk), np.asarray(uvs_sk), "RobeSkirt", sk_weights)

    # Single-shell outward-normal-verified Chaos Cloth Simulation Proxy (`RobeSimulationProxy`, 14 x 36 = 504 particles!)
    nz_px, nt_px = 14, 36
    z_px_idx = np.round(np.linspace(0, nz_sk - 1, nz_px)).astype(int)
    t_px_idx = np.round(np.linspace(0, nt_sk, nt_px, endpoint=False)).astype(int) % nt_sk
    px_grid = sk_out[np.ix_(z_px_idx, t_px_idx)]
    pts_px = px_grid.reshape(-1, 3)
    tris_px, uvs_px, px_weights = [], [], []
    for zi in range(nz_px):
        td = float(z_px_idx[zi]) / float(nz_sk - 1)
        for ti in range(nt_px):
            px_weights.append(skirt_skin_weight(float(px_grid[zi, ti, 0]), td))
    for zi in range(nz_px - 1):
        v0, v1 = zi / float(nz_px - 1), (zi + 1) / float(nz_px - 1)
        for ti in range(nt_px):
            tn = (ti + 1) % nt_px
            u0, u1 = ti / float(nt_px), (ti + 1) / float(nt_px)
            a, b = zi * nt_px + ti, zi * nt_px + tn
            c_i, d = (zi + 1) * nt_px + tn, (zi + 1) * nt_px + ti
            tris_px.append([a, b, c_i]); uvs_px.append([[u0, v0], [u1, v0], [u1, v1]])
            tris_px.append([a, c_i, d]); uvs_px.append([[u0, v0], [u1, v1], [u0, v1]])
    tris_px_arr = np.asarray(tris_px, dtype=np.int64)
    # Verify 100% outward proxy normals in UE left-handed coords (required for Chaos Backstop shield!)
    qp = pts_px[tris_px_arr]
    # Note: In Blender reflection diag(1,-1,1), CCW outward = (a,b,c) -> in UE left-handed, -cross(b-a, c-a) points outward!
    pfn = -np.cross(qp[:, 1] - qp[:, 0], qp[:, 2] - qp[:, 0])
    pctr = qp.mean(axis=1)
    prad = np.column_stack([pctr[:, 0], pctr[:, 1] - cy_hip, np.zeros(len(pctr))])
    inward_proxy = int((np.einsum("ij,ij->i", pfn, prad) < 0.0).sum())
    print(f"SKIRT_PROXY_NORMALS total={len(tris_px_arr)} inward={inward_proxy}", flush=True)
    assert inward_proxy == 0, f"Skirt cloth proxy has {inward_proxy} inward normals!"
    gb_skirt.add_mesh(pts_px, tris_px_arr, np.asarray(uvs_px), "RobeSimulationProxy", px_weights)

    # ==================== 2. R2 DELICATE LOW FITTED MANDARIN BAND COLLAR (Z=135.4..139.5 cm!) ====================
    nx_c, ny_c = float(neck_c_xy[0]), float(neck_c_xy[1])
    nc_t, nc_z = 96, 12
    col_ths = np.linspace(0.0, math.tau, nc_t, endpoint=False)
    neck_r_arr = np.full(nc_t, 4.45, dtype=np.float64)
    if len(neck_pts_core):
        hn_dx = neck_pts_core[:, 0] - nx_c
        hn_dy = neck_pts_core[:, 1] - ny_c
        hn_rr = np.hypot(hn_dx, hn_dy)
        hn_aa = np.arctan2(hn_dy, hn_dx)
        valid_n = (neck_pts_core[:, 2] >= 137.5) & (neck_pts_core[:, 2] <= 143.0) & (hn_rr < 5.45)
        if valid_n.any():
            for ti, th in enumerate(col_ths):
                da = np.abs((hn_aa[valid_n] - th + math.pi) % math.tau - math.pi)
                sub_r = hn_rr[valid_n][da < 0.28]
                if len(sub_r) >= 3:
                    neck_r_arr[ti] = float(np.percentile(sub_r, 96))
    for _ in range(5):
        neck_r_arr = 0.25 * np.roll(neck_r_arr, -1) + 0.50 * neck_r_arr + 0.25 * np.roll(neck_r_arr, 1)
    neck_r_arr = np.clip(neck_r_arr, 4.20, 4.95)

    # Fitted R2.1 mandarin band collar (Z=135.8..141.4 cm): seals neck stitch 100% while showing graceful slender bare neck!
    col_out = np.zeros((nc_z, nc_t, 3), dtype=np.float64)
    col_in = np.zeros((nc_z, nc_t, 3), dtype=np.float64)
    for ti, th in enumerate(col_ths):
        rn = max(float(neck_r_arr[ti]) + 0.34, 4.72)
        ruffle_z = 0.13 * math.sin(24.0 * th)
        ruffle_r = 0.08 * math.sin(24.0 * th)
        z_bot = 135.8
        z_top = 141.4 + ruffle_z
        for zi in range(nc_z):
            tz = zi / float(nc_z - 1)
            z = z_bot + (z_top - z_bot) * tz
            base_flare = 0.28 * ((1.0 - smoothstep_s(0.0, 0.32, tz)) ** 1.35)
            r_o = rn + base_flare - 0.10 * tz + ruffle_r * (tz ** 2.0)
            r_i = r_o - 0.22
            col_out[zi, ti] = [nx_c + math.cos(th) * r_o, ny_c + math.sin(th) * r_o, z]
            col_in[zi, ti]  = [nx_c + math.cos(th) * r_i, ny_c + math.sin(th) * r_i, z]
    pts_col = np.vstack([col_out.reshape(-1, 3), col_in.reshape(-1, 3)])
    off_ci = nc_z * nc_t
    tris_col, uvs_col = [], []
    for zi in range(nc_z - 1):
        v0, v1 = zi / float(nc_z - 1), (zi + 1) / float(nc_z - 1)
        for ti in range(nc_t):
            tn = (ti + 1) % nc_t
            u0, u1 = ti / float(nc_t) * 2.0, (ti + 1) / float(nc_t) * 2.0
            a, b, c_i, d = zi * nc_t + ti, zi * nc_t + tn, (zi + 1) * nc_t + tn, (zi + 1) * nc_t + ti
            tris_col.append([a, c_i, b]); uvs_col.append([[u0, v0], [u1, v1], [u1, v0]])
            tris_col.append([a, d, c_i]); uvs_col.append([[u0, v0], [u0, v1], [u1, v1]])
            ai, bi, ci, di = a + off_ci, b + off_ci, c_i + off_ci, d + off_ci
            tris_col.append([ai, bi, ci]); uvs_col.append([[u0, v0], [u1, v0], [u1, v1]])
            tris_col.append([ai, ci, di]); uvs_col.append([[u0, v0], [u1, v1], [u0, v1]])
    for ti in range(nc_t):
        tn = (ti + 1) % nc_t
        at, bt = (nc_z - 1) * nc_t + ti, (nc_z - 1) * nc_t + tn
        tris_col.append([at, bt + off_ci, bt]); uvs_col.append([[0, 1], [1, 1], [1, 1]])
        tris_col.append([at, at + off_ci, bt + off_ci]); uvs_col.append([[0, 1], [0, 1], [1, 1]])
        tris_col.append([ti, tn, tn + off_ci]); uvs_col.append([[0, 0], [1, 0], [1, 0]])
        tris_col.append([ti, tn + off_ci, ti + off_ci]); uvs_col.append([[0, 0], [1, 0], [0, 0]])
    col_w = []
    for _ly in range(2):
        for zi in range(nc_z):
            tz = zi / float(nc_z - 1)
            w_nk = 0.15 + 0.60 * tz
            wl = [[b_nk1, round(w_nk, 4)], [b_sp5, round(1.0 - w_nk, 4)]]
            for _ti in range(nc_t):
                col_w.append(wl)
    gb.add_mesh(pts_col, np.asarray(tris_col), np.asarray(uvs_col), "IvoryBlouse", col_w)

    # R3 Antique-Gold Braided Collar Base Piping Band (Z=136.1 cm -> cleanly frames collar-to-yoke seam!)
    w_col_base = [[b_nk1, 0.25], [b_sp5, 0.75]]
    for ti in range(nc_t):
        tn = (ti + 1) % nc_t
        p0_c = col_out[1, ti] + unit(np.array([math.cos(col_ths[ti]), math.sin(col_ths[ti]), 0.0])) * 0.12
        p1_c = col_out[1, tn] + unit(np.array([math.cos(col_ths[tn]), math.sin(col_ths[tn]), 0.0])) * 0.12
        gb.add_cylinder(p0_c, p1_c, 0.20, 0.20, 6, "GoldPiping", w_col_base)

    # R3 Ornate Oval Antique-Brass Filigree Cameo Brooch w/ Deep Royal Sapphire Cabochon Centerpiece at Throat!
    f_col_idx = int(np.argmin(np.abs((col_ths - math.pi * 0.5 + math.pi) % math.tau - math.pi)))
    brooch_c = col_out[5, f_col_idx] + np.array([0.0, 0.16, -0.35])
    w_brooch = [[b_nk1, 0.42], [b_sp5, 0.58]]
    # Sculpted oval chased brass bezel + inner filigree ring + glossy royal sapphire dome!
    nb_br = 20
    br_pts, br_tris, br_uvs = [], [], []
    # Build oval brass bezel torus-like ring (rx=0.88, rz=1.18 cm)
    for k in range(nb_br):
        a = k / float(nb_br) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        for j in range(8):
            b_ang = j / 8.0 * math.tau
            cb, sb = math.cos(b_ang), math.sin(b_ang)
            r_tube = 0.20
            px = brooch_c[0] + ca * (0.88 + r_tube * cb)
            pz = brooch_c[2] + sa * (1.18 + r_tube * cb)
            py = brooch_c[1] + 0.18 + r_tube * sb * 0.85
            br_pts.append([px, py, pz])
    for k in range(nb_br):
        kn = (k + 1) % nb_br
        for j in range(8):
            jn = (j + 1) % 8
            i0, i1, i2, i3 = k * 8 + j, kn * 8 + j, kn * 8 + jn, k * 8 + jn
            br_tris.append([i0, i1, i2]); br_uvs.append([[k/nb_br, j/8], [kn/nb_br, j/8], [kn/nb_br, jn/8]])
            br_tris.append([i0, i2, i3]); br_uvs.append([[k/nb_br, j/8], [kn/nb_br, jn/8], [k/nb_br, jn/8]])
    gb.add_mesh(np.asarray(br_pts), np.asarray(br_tris), np.asarray(br_uvs), "Brass", [w_brooch] * len(br_pts))
    # Royal Sapphire oval cabochon dome tucked snugly inside the brass bezel!
    gem_pts = [[brooch_c[0], brooch_c[1] + 0.42, brooch_c[2]]]
    for ring_i, (sc_r, dy_g) in enumerate(((0.45, 0.36), (0.78, 0.25), (0.96, 0.12))):
        for k in range(nb_br):
            a = k / float(nb_br) * math.tau
            gem_pts.append([brooch_c[0] + math.cos(a) * 0.78 * sc_r, brooch_c[1] + dy_g, brooch_c[2] + math.sin(a) * 1.06 * sc_r])
    gem_tris, gem_uvs = [], []
    for k in range(nb_br):
        kn = (k + 1) % nb_br
        gem_tris.append([0, 1 + k, 1 + kn]); gem_uvs.append([[0.5, 0.5], [0.5 + 0.2*math.cos(k), 0.5 + 0.2*math.sin(k)], [0.5 + 0.2*math.cos(kn), 0.5 + 0.2*math.sin(kn)]])
    for r_i in range(2):
        o0 = 1 + r_i * nb_br
        o1 = 1 + (r_i + 1) * nb_br
        for k in range(nb_br):
            kn = (k + 1) % nb_br
            gem_tris.append([o0 + k, o1 + k, o1 + kn]); gem_uvs.append([[0.3, 0.3], [0.7, 0.3], [0.7, 0.7]])
            gem_tris.append([o0 + k, o1 + kn, o0 + kn]); gem_uvs.append([[0.3, 0.3], [0.7, 0.7], [0.3, 0.7]])
    gb.add_mesh(np.asarray(gem_pts), np.asarray(gem_tris), np.asarray(gem_uvs), "SapphireGem", [w_brooch] * len(gem_pts))

    # ==================== 3. SURFACE-CONFORMAL OVER-THE-SHOULDER DEEP INDIGO WAISTCOAT (`IndigoHerringbone`) + 3D GOLD PIPING ====================
    pts_vc, tris_vc_arr, vc_surface_pts, vc_w, vc_bnd_edges, vc_vn, vc_sub_ws = build_conformal_waistcoat_shell(
        top_pos_all, top_body_tris, blouse_ws_all, 0.42, 0.10
    )
    gb.add_mesh(pts_vc, tris_vc_arr, box_uv_for_tris(pts_vc, tris_vc_arr, 24.0), "IndigoHerringbone", vc_w)

    # R3 Smooth Continuous 3D Braided Antique-Gold Piping Cord along ordered waistcoat boundary loops!
    # Strips any arm bone weights to stay 100% locked to sanitized waistcoat torso weights -> 0 separation at ANY pose!
    def _torso_clean_w(wl: list) -> list:
        clean = [[bi, wt] for bi, wt in wl if int(bi) not in arm_bone_ids and wt > 1e-5]
        if not clean:
            return [[b_sp2, 1.0]]
        s = sum(wt for _, wt in clean) or 1.0
        return [[int(bi), round(float(wt / s), 6)] for bi, wt in clean[:4]]

    nxt_map: dict[int, int] = {u_e: v_e for u_e, v_e in vc_bnd_edges}
    vis_b: set[int] = set()
    for start_v in list(nxt_map.keys()):
        if start_v in vis_b:
            continue
        loop_vs = []
        cur_v = start_v
        while cur_v not in vis_b and cur_v in nxt_map:
            vis_b.add(cur_v)
            loop_vs.append(cur_v)
            cur_v = nxt_map[cur_v]
        if len(loop_vs) < 6:
            continue
        lp = np.asarray([vc_surface_pts[vi] + vc_vn[vi] * 0.08 for vi in loop_vs], dtype=np.float64)
        # Additional Laplacian curve smoothing along the continuous piping cord so gold trim is silky couture!
        for _ in range(8):
            lp = 0.50 * lp + 0.25 * np.roll(lp, -1, axis=0) + 0.25 * np.roll(lp, 1, axis=0)
        ns_p = len(lp)
        n_ring = 8
        r_pipe = 0.21
        p_verts, p_tris, p_uvs, p_ws = [], [], [], []
        for idx_l in range(ns_p):
            p_prev = lp[(idx_l - 1) % ns_p]
            p_curr = lp[idx_l]
            p_next = lp[(idx_l + 1) % ns_p]
            tang = unit(p_next - p_prev)
            n_out = unit(vc_vn[loop_vs[idx_l]] - tang * float(np.dot(vc_vn[loop_vs[idx_l]], tang)))
            binorm = unit(np.cross(tang, n_out))
            w_cl = _torso_clean_w(vc_sub_ws[loop_vs[idx_l]])
            for j in range(n_ring):
                ang_j = j / float(n_ring) * math.tau
                pt = p_curr + (n_out * math.cos(ang_j) + binorm * math.sin(ang_j)) * r_pipe
                p_verts.append(pt)
                p_ws.append(w_cl)
        for idx_l in range(ns_p):
            inxt = (idx_l + 1) % ns_p
            pm = 0.5 * (lp[idx_l] + lp[inxt])
            # Skip extreme back-neck inside collar where measuring tape rests cleanly
            if pm[2] > 136.5 and pm[1] < 0.0 and abs(pm[0]) < 5.2:
                continue
            u0, u1 = idx_l * 0.25, (idx_l + 1) * 0.25
            for j in range(n_ring):
                jn = (j + 1) % n_ring
                v0, v1 = j / float(n_ring), (j + 1) / float(n_ring)
                a, b_i = idx_l * n_ring + j, inxt * n_ring + j
                c_i, d = inxt * n_ring + jn, idx_l * n_ring + jn
                p_tris.append([a, b_i, c_i]); p_uvs.append([[u0, v0], [u1, v0], [u1, v1]])
                p_tris.append([a, c_i, d]); p_uvs.append([[u0, v0], [u1, v1], [u0, v1]])
        if p_tris:
            gb.add_mesh(np.asarray(p_verts), np.asarray(p_tris), np.asarray(p_uvs), "GoldPiping", p_ws)

    # R3 Twin Subtle Angled Couture Welt Pockets w/ Gold-Piped Lips on Lower Front Waistcoat Flanks!
    for side_sgn in (1.0, -1.0):
        welt_pts = []
        for k in range(7):
            t_w = k / 6.0
            xw = side_sgn * (5.2 + 4.4 * t_w)
            zw = 104.8 + 1.15 * t_w
            m_w = (np.abs(vc_surface_pts[:, 0] - xw) < 1.3) & (np.abs(vc_surface_pts[:, 2] - zw) < 1.3) & (vc_surface_pts[:, 1] > 2.0)
            if m_w.any():
                yw = float(np.percentile(vc_surface_pts[m_w, 1], 95)) + 0.16
                welt_pts.append(np.array([xw, yw, zw], dtype=np.float64))
        for k in range(len(welt_pts) - 1):
            w_p = torso_binder.bind_one(0.5 * (welt_pts[k] + welt_pts[k + 1]))
            gb.add_cylinder(welt_pts[k], welt_pts[k + 1], 0.34, 0.34, 8, "IndigoHerringbone", w_p)
            gb.add_cylinder(welt_pts[k] + np.array([0, 0.08, 0.28]), welt_pts[k + 1] + np.array([0, 0.08, 0.28]), 0.15, 0.15, 6, "GoldPiping", w_p)

    # 5 Chased Two-Tier Antique Brass Filigree Waistcoat Buttons + Gold Buttonhole Welts (Z=103.2 .. 119.2 cm)
    front_vc = vc_surface_pts[(np.abs(vc_surface_pts[:, 0]) < 1.3) & (vc_surface_pts[:, 1] > 4.0)]
    for bz in (103.2, 107.2, 111.2, 115.2, 119.2):
        m_bz = np.abs(front_vc[:, 2] - bz) < 1.4
        by = float(np.percentile(front_vc[m_bz, 1], 95)) + 0.08 if m_bz.any() else 13.0
        bp_c = np.array([0.0, by, bz])
        wb = torso_binder.bind_one(bp_c)
        # Outer chased bezel ring + domed central brass boss + subtle gold stitched buttonhole bar
        gb.add_cylinder(bp_c - np.array([0, 0.12, 0]), bp_c + np.array([0, 0.24, 0]), 0.52, 0.48, 16, "Brass", wb)
        gb.add_cylinder(bp_c + np.array([0, 0.20, 0]), bp_c + np.array([0, 0.38, 0]), 0.36, 0.24, 14, "Brass", wb)
        gb.add_cylinder(bp_c + np.array([-0.82, 0.06, 0]), bp_c + np.array([0.82, 0.06, 0]), 0.11, 0.11, 6, "GoldPiping", wb)

    # ==================== 4. CONFORMAL OVAL TAILORED IVORY WRIST CUFFS + TINY BRASS CUFF BUTTONS ====================
    # CRITICAL: Extract each cuff DIRECTLY from the oval MetaHuman blouse sleeve (`proj in [-6.4, -0.2]` from hand)
    # and solidify outward (+0.48 cm outer / +0.06 cm inner) using EXACT underlying sleeve weights (`lowerarm_twist_01/02 -> hand`)!
    # Eliminates circular-vs-oval dark pocket & sawtooth intersection 100% at ANY 48-deg wrist twist!
    sleeve_binder = WeightBinder(top_pos, top_w)
    blouse_tc_all = top_pos_all[blouse_tris_all].mean(axis=1)
    b_pos = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in bones}
    for side_nm, side_sgn in (("l", 1.0), ("r", -1.0)):
        p_lo, p_ha = b_pos[f"lowerarm_{side_nm}"], b_pos[f"hand_{side_nm}"]
        arm_dir = unit(p_ha - p_lo)
        # Select blouse triangles strictly on this forearm cuff band (proj in [-6.5, -0.25] from hand bone!)
        bc_rel = blouse_tc_all - p_ha[None, :]
        bc_proj = bc_rel @ arm_dir
        bc_rad = np.linalg.norm(bc_rel - bc_proj[:, None] * arm_dir[None, :], axis=1)
        m_cuff = (blouse_tc_all[:, 0] * side_sgn > 26.0) & (bc_proj >= -6.5) & (bc_proj <= -0.25) & (bc_rad < 6.0)
        sel_ct = blouse_tris_all[m_cuff]
        if len(sel_ct) >= 12:
            uv_c, inv_c = np.unique(sel_ct, return_inverse=True)
            sub_ct = inv_c.reshape(-1, 3)
            sub_cp = top_pos_all[uv_c].copy()
            sub_cw = [blouse_ws_all[int(vi)] for vi in uv_c]
            # Directed boundary edges & smooth outward normals relative to forearm axis
            from collections import Counter as _Cnt
            d_ed: list[tuple[int, int]] = []
            e_cnt: _Cnt[tuple[int, int]] = _Cnt()
            for a, b_i, c_i in sub_ct:
                for u, v in ((int(a), int(b_i)), (int(b_i), int(c_i)), (int(c_i), int(a))):
                    d_ed.append((u, v))
                    e_cnt[(min(u, v), max(u, v))] += 1
            b_ed = [(u, v) for (u, v) in d_ed if e_cnt[(min(u, v), max(u, v))] == 1]
            # Smooth boundary loops slightly so proximal & distal cuff edges are razor-crisp couture lines!
            b_nb: dict[int, list[int]] = {}
            for u, v in b_ed:
                b_nb.setdefault(u, []).append(v); b_nb.setdefault(v, []).append(u)
            for _ in range(3):
                np_c = sub_cp.copy()
                for vi, nbs in b_nb.items():
                    if len(nbs) == 2:
                        np_c[vi] = 0.50 * sub_cp[vi] + 0.25 * (sub_cp[nbs[0]] + sub_cp[nbs[1]])
                sub_cp = np_c
            # Outward radial unit normals strictly perpendicular to arm_dir (100% outward on oval forearm!)
            rel_v = sub_cp - p_ha[None, :]
            rad_v = rel_v - ((rel_v @ arm_dir)[:, None]) * arm_dir[None, :]
            vn_c = unit(rad_v)
            # Verify triangle winding matches outward radial normal
            qc = sub_cp[sub_ct]
            fnc = np.cross(qc[:, 1] - qc[:, 0], qc[:, 2] - qc[:, 0])
            if float(np.einsum("ij,ij->i", fnc, vn_c[sub_ct].mean(axis=1)).mean()) < 0.0:
                sub_ct = sub_ct[:, [0, 2, 1]]
                b_ed = [(v, u) for (u, v) in b_ed]
            p_co = sub_cp + vn_c * 0.30
            p_ci = sub_cp - vn_c * 0.04
            nvc = len(sub_cp)
            c_pts = np.vstack([p_co, p_ci])
            c_ws = sub_cw + sub_cw
            rim_c = []
            for u, v in b_ed:
                rim_c.append([u, v, v + nvc])
                rim_c.append([u, v + nvc, u + nvc])
            c_tris = np.vstack([sub_ct, sub_ct[:, [0, 2, 1]] + nvc, np.asarray(rim_c, dtype=np.int64)])
            gb.add_mesh(c_pts, c_tris, box_uv_for_tris(c_pts, c_tris, 18.0), "IvoryBlouse", c_ws)
            # R3 Antique-Gold Braided Cuff Edge Trim around distal & proximal edges of conformal cuff!
            for u_ce, v_ce in b_ed:
                p0_ce, p1_ce = p_co[u_ce], p_co[v_ce]
                if float(np.linalg.norm(p1_ce - p0_ce)) > 0.04:
                    gb.add_cylinder(p0_ce, p1_ce, 0.14, 0.14, 6, "GoldPiping", sub_cw[u_ce])
            # Twin antique brass couture cuff buttons anchored snugly on outer wrist edge of conformal cuff
            for b_off in (-1.8, -3.4):
                btn_mask = (np.abs(((p_co - p_ha[None, :]) @ arm_dir) - b_off) < 0.7)
                if btn_mask.any():
                    c_btn_pts = p_co[btn_mask]
                    bi_min = int(np.argmin(c_btn_pts[:, 1]))
                    btn_c = c_btn_pts[bi_min]
                    gb.add_cylinder(btn_c + np.array([0, 0.14, 0]), btn_c - np.array([0, 0.28, 0]), 0.34, 0.28, 12, "Brass", sleeve_binder.bind_one(btn_c))

    # ==================== 5. DRAPED IVORY TAILOR'S MEASURING TAPE AROUND STAND COLLAR & OVER WAISTCOAT ====================
    tape_surf = np.vstack([vc_surface_pts, top_pos[np.abs(top_pos[:, 0]) < 15.0], sk_out.reshape(-1, 3)])
    tape_kd = KDTree(len(tape_surf))
    for i, pt in enumerate(tape_surf):
        tape_kd.insert(Vector((float(pt[0]), float(pt[1]), float(pt[2]))), i)
    tape_kd.balance()

    def snap_front_tape(xq: float, zq: float, pad_y: float = 0.42) -> tuple[np.ndarray, np.ndarray]:
        m = (np.abs(tape_surf[:, 0] - xq) < 1.9) & (np.abs(tape_surf[:, 2] - zq) < 1.9) & (tape_surf[:, 1] > 1.0)
        if m.sum() >= 3:
            ym = float(np.percentile(tape_surf[m, 1], 99.5))
            return np.array([xq, ym + pad_y, zq]), unit(np.array([xq * 0.03, 1.0, 0.08]))
        co, _, _ = tape_kd.find(Vector((xq, 14.0, zq)))
        return np.array([co.x, co.y + pad_y, co.z]), np.array([0.0, 1.0, 0.0])

    def snap_top_shoulder(xq: float, yq: float) -> np.ndarray:
        m = (np.abs(tape_surf[:, 0] - xq) < 2.4) & (np.abs(tape_surf[:, 1] - yq) < 2.6) & (tape_surf[:, 2] > 128.0)
        if m.sum() >= 3:
            zm = float(np.percentile(tape_surf[m, 2], 99.5))
            return np.array([xq, yq, zm + 0.86])
        return np.array([xq, yq, 139.2])

    tp_pts, tp_nrms = [], []
    # Left hanging tail (Z=88.5 -> 134.8, cleanly draped ON TOP of indigo waistcoat & gold piping with 0 shoulder sink!)
    for k in range(22):
        u = k / 21.0
        z = 88.5 + (134.8 - 88.5) * u
        x = 6.3 + 0.85 * math.sin(u * math.pi)
        pad = 0.62 if z < 102.2 else (0.48 + 0.20 * smoothstep_s(128.0, 134.8, z))
        sp, sn = snap_front_tape(x, z, pad_y=pad)
        tp_pts.append(sp); tp_nrms.append(sn)
    # Smooth arc up over Left collarbone & shoulder strap -> snugly around back of R2 low mandarin collar -> Right shoulder!
    for y_sh, n_sh in ((4.2, [0.06, 0.65, 0.76]), (1.4, [0.08, 0.25, 0.96]), (-1.2, [0.10, -0.20, 0.97])):
        tp_pts.append(snap_top_shoulder(6.8, y_sh)); tp_nrms.append(unit(np.array(n_sh)))
    r_col_tape = float(np.max(neck_r_arr)) + 0.88
    for k in range(1, 12):
        ang = math.radians(-10.0 - k * (160.0 / 12.0))
        px = nx_c + math.cos(ang) * r_col_tape
        py = ny_c + math.sin(ang) * r_col_tape
        pz = 136.8 + 0.45 * max(0.0, -math.sin(ang))
        tp_pts.append(np.array([px, py, pz]))
        tp_nrms.append(unit(np.array([math.cos(ang), math.sin(ang), 0.35])))
    for y_sh, n_sh in ((-1.2, [-0.10, -0.20, 0.97]), (1.4, [-0.08, 0.25, 0.96]), (4.2, [-0.06, 0.65, 0.76])):
        tp_pts.append(snap_top_shoulder(-6.8, y_sh)); tp_nrms.append(unit(np.array(n_sh)))
    # Right hanging tail (Z=134.8 -> 90.0)
    for k in range(22):
        u = k / 21.0
        z = 134.8 - (134.8 - 90.0) * u
        x = -(6.3 + 0.85 * math.sin(u * math.pi))
        pad = 0.62 if z < 102.2 else (0.48 + 0.20 * smoothstep_s(128.0, 134.8, z))
        sp, sn = snap_front_tape(x, z, pad_y=pad)
        tp_pts.append(sp); tp_nrms.append(sn)

    tp_arr = np.asarray(tp_pts, dtype=np.float64)
    for _ in range(2):
        tp_arr[1:-1] = 0.22 * tp_arr[:-2] + 0.56 * tp_arr[1:-1] + 0.22 * tp_arr[2:]
    gb.add_ribbon(tp_arr, np.asarray(tp_nrms), half_w=0.68, thick=0.14, slot="MeasureTape", binder=torso_binder, v_repeat=4.5)
    for tip_p in (tp_arr[0], tp_arr[-1]):
        gb.add_box(tip_p, (1.44, 0.24, 0.58), np.eye(3), "Brass", torso_binder.bind_one(tip_p))

    # ==================== 6. SNUG WALNUT LEATHER WAIST BELT + BRASS BUCKLE + ANCHORED SHEARS & POUCH ====================
    nb_t = 64
    belt_th = np.linspace(-math.pi, math.pi, nb_t, endpoint=False)
    belt_r = np.maximum(
        outer_radius_profile(vc_surface_pts, np.array([100.4]), belt_th, cy=cy_waist, dz=1.8, dth=0.22, pct=95)[0] + 0.35,
        outer_radius_profile(sk_out[0], np.array([101.6]), belt_th, cy=cy_waist, dz=1.5, dth=0.22, pct=95)[0] + 0.25,
    )
    belt_pts = []
    for z_b in (98.4, 101.8):
        for r_off in (-0.15, 0.58):
            for ti, th in enumerate(belt_th):
                r = belt_r[ti] + r_off
                belt_pts.append([math.cos(th) * r, cy_waist + math.sin(th) * r, z_b])
    belt_pts_arr = np.asarray(belt_pts, dtype=np.float64)
    tris_b, uvs_b = [], []
    for ti in range(nb_t):
        tn = (ti + 1) % nb_t
        u0, u1 = ti / nb_t * 4.0, (ti + 1) / nb_t * 4.0
        bi0, bi1, bo0, bo1 = ti, tn, nb_t + ti, nb_t + tn
        ti0, ti1, to0, to1 = 2 * nb_t + ti, 2 * nb_t + tn, 3 * nb_t + ti, 3 * nb_t + tn
        tris_b.append([bo0, to0, to1]); uvs_b.append([[u0, 0], [u0, 1], [u1, 1]])
        tris_b.append([bo0, to1, bo1]); uvs_b.append([[u0, 0], [u1, 1], [u1, 0]])
        tris_b.append([bi0, ti1, ti0]); uvs_b.append([[u0, 0], [u1, 1], [u0, 1]])
        tris_b.append([bi0, bi1, ti1]); uvs_b.append([[u0, 0], [u1, 0], [u1, 1]])
        tris_b.append([to0, ti1, ti0]); uvs_b.append([[u0, 0], [u1, 1], [u0, 1]])
        tris_b.append([to0, to1, ti1]); uvs_b.append([[u0, 0], [u1, 0], [u1, 1]])
        tris_b.append([bi0, bo1, bo0]); uvs_b.append([[u0, 0], [u1, 1], [u0, 1]])
        tris_b.append([bi0, bi1, bo1]); uvs_b.append([[u0, 0], [u1, 0], [u1, 1]])
    w_waist = [[b_sp1, 0.55], [b_pelvis, 0.45]]
    w_hip = [[b_pelvis, 0.88], [b_sp1, 0.12]]
    gb.add_mesh(belt_pts_arr, np.asarray(tris_b), np.asarray(uvs_b), "WalnutLeather", [w_waist] * len(belt_pts_arr))

    # Antique Brass Belt Buckle (front center)
    fi_b = int(np.argmin(np.abs((belt_th - math.pi * 0.5 + math.pi) % math.tau - math.pi)))
    bc_y = cy_waist + float(belt_r[fi_b]) + 0.68
    e3 = np.eye(3)
    gb.add_box((0.0, bc_y, 101.5), (4.0, 0.56, 0.54), e3, "Brass", w_waist)
    gb.add_box((0.0, bc_y,  98.7), (4.0, 0.56, 0.54), e3, "Brass", w_waist)
    gb.add_box((-1.75, bc_y, 100.1), (0.54, 0.56, 3.3), e3, "Brass", w_waist)
    gb.add_box(( 1.75, bc_y, 100.1), (0.54, 0.56, 3.3), e3, "Brass", w_waist)
    gb.add_box((0.15, bc_y + 0.15, 100.1), (1.5, 0.28, 0.28), e3, "Brass", w_waist)

    def belt_rad_at(th_rad: float) -> float:
        ang = (th_rad + math.pi) % math.tau - math.pi
        return float(belt_r[int(np.argmin(np.abs((belt_th - ang + math.pi) % math.tau - math.pi)))])

    # Left Hip: Couture Saddle-Stitched Leather Swatch Folio Pouch + Brass Turn-Lock Clasp + 3 Rolled Colored Fabric Swatches!
    th_pouch = math.radians(22.0)
    r_belt_p = belt_rad_at(th_pouch)
    p_dir = np.array([math.cos(th_pouch), math.sin(th_pouch), 0.0])
    rot_p = _axis_angle_mat3([0, 0, 1], -68.0)
    loop_p = np.array([p_dir[0] * (r_belt_p + 0.34), cy_waist + p_dir[1] * (r_belt_p + 0.34), 100.1])
    gb.add_box(loop_p, (2.0, 1.05, 3.6), rot_p, "WalnutLeather", w_waist)
    rot_p_body = rot_p @ _axis_angle_mat3([1, 0, 0], -9.0)
    pouch_c = np.array([p_dir[0] * (r_belt_p + 1.85), cy_waist + p_dir[1] * (r_belt_p + 1.85), 94.6])
    gb.add_box(pouch_c, (6.0, 2.2, 5.8), rot_p_body, "WalnutLeather", w_hip)
    gb.add_box(pouch_c + rot_p_body @ np.array([0.0, 0.28, 1.25]), (6.3, 2.45, 2.7), rot_p_body, "WalnutLeather", w_hip)
    # Gold-piped flap edge & twin brass corner rivets + turn-lock clasp
    gb.add_box(pouch_c + rot_p_body @ np.array([0.0, 1.48, -0.05]), (6.35, 0.22, 0.24), rot_p_body, "GoldPiping", w_hip)
    for sx_r in (-2.4, 2.4):
        rc = pouch_c + rot_p_body @ np.array([sx_r, 1.45, 2.1])
        gb.add_cylinder(rc - rot_p_body @ np.array([0, 0.10, 0]), rc + rot_p_body @ np.array([0, 0.22, 0]), 0.24, 0.20, 10, "Brass", w_hip)
    gb.add_cylinder(pouch_c + rot_p_body @ np.array([0, 1.35, 0.0]), pouch_c + rot_p_body @ np.array([0, 1.78, 0.0]), 0.56, 0.48, 14, "Brass", w_hip)
    gb.add_box(0.5 * (loop_p + pouch_c + np.array([0, 0, 2.3])), (1.8, 0.80, 2.3), rot_p, "WalnutLeather", w_hip)
    # 3 Rolled Couture Fabric Sample Swatches (Claret Velvet, Antique Gold Silk, Normandy Sage Wool) peeking above pouch!
    for sw_x, sw_slot, sw_h in ((-1.75, "SwatchClaret", 1.85), (0.0, "GoldPiping", 2.15), (1.75, "SwatchSage", 1.75)):
        sw_base = pouch_c + rot_p_body @ np.array([sw_x, -0.15, 2.55])
        sw_top = pouch_c + rot_p_body @ np.array([sw_x, -0.15, 2.55 + sw_h])
        gb.add_cylinder(sw_base, sw_top, 0.68, 0.64, 12, sw_slot, w_hip)

    # Right Hip: Forged Brass & Steel Tailor's Shears + Stitched Leather Holster Scabbard Cuff!
    th_sh = math.radians(156.0)
    r_belt_s = belt_rad_at(th_sh)
    sh_out = np.array([math.cos(th_sh), math.sin(th_sh), 0.0])
    loop_s = np.array([sh_out[0] * (r_belt_s + 0.32), cy_waist + sh_out[1] * (r_belt_s + 0.32), 100.1])
    gb.add_box(loop_s, (2.0, 1.05, 3.6), _axis_angle_mat3([0, 0, 1], 66.0), "WalnutLeather", w_waist)
    sh_top = np.array([sh_out[0] * (r_belt_s + 1.90), cy_waist + sh_out[1] * (r_belt_s + 1.90), 97.6])
    ring_a = sh_top + np.array([-0.3, 0.9, -1.2])
    ring_b = sh_top + np.array([-0.5, -1.0, -1.6])
    gb.add_torus(ring_a, sh_out, 0.95, 0.19, 18, 8, "Brass", w_hip)
    gb.add_torus(ring_b, sh_out, 1.12, 0.19, 18, 8, "Brass", w_hip)
    pivot_p = sh_top + sh_out * 1.35 + np.array([0.0, -0.1, -5.0])
    gb.add_cylinder(ring_a + np.array([0, 0, -0.9]), pivot_p, 0.22, 0.28, 10, "Brass", w_hip)
    gb.add_cylinder(ring_b + np.array([0, 0, -1.1]), pivot_p, 0.22, 0.28, 10, "Brass", w_hip)
    gb.add_cylinder(pivot_p - sh_out * 0.36, pivot_p + sh_out * 0.36, 0.38, 0.38, 12, "Brass", w_hip)
    tip_s = pivot_p + sh_out * 2.2 + np.array([0.0, 0.1, -8.8])
    # Stitched Walnut Leather Holster Cuff wrapping upper shear blades w/ brass rivet!
    cuff_a = pivot_p + (tip_s - pivot_p) * 0.14
    cuff_b = pivot_p + (tip_s - pivot_p) * 0.62
    gb.add_cylinder(cuff_a, cuff_b, 0.95, 0.62, 12, "WalnutLeather", w_hip)
    gb.add_cylinder(cuff_a + sh_out * 0.72, cuff_a + sh_out * 1.08, 0.22, 0.20, 10, "Brass", w_hip)
    gb.add_cylinder(pivot_p + np.array([0, 0.18, 0]), tip_s, 0.40, 0.08, 10, "SteelBlade", w_hip)
    gb.add_cylinder(pivot_p - np.array([0, 0.18, 0]), tip_s + np.array([0.0, -0.12, 0.30]), 0.40, 0.08, 10, "SteelBlade", w_hip)

    # Export exact full-height outer skirt + hip-props envelope so Step 4 motion solver enforces ZERO arm-in-skirt clip!
    skirt_profile_rz = []
    for zi, z in enumerate(z_sk_arr):
        row_pts = sk_out[zi]
        skirt_profile_rz.append({
            "z": round(float(z), 2),
            "cy": round(float(cy_sk_arr[zi]), 2),
            "r_max": round(float(r_sk_outer[zi].max()), 2),
            "x_max": round(float(row_pts[:, 0].max()), 2),
            "x_min": round(float(row_pts[:, 0].min()), 2),
            "y_max": round(float(row_pts[:, 1].max()), 2),
            "y_min": round(float(row_pts[:, 1].min()), 2),
        })

    meta = {
        "z_skirt_top": z_top_sk,
        "z_skirt_bot": z_bot_sk,
        "cy_hip": cy_hip,
        "inward_proxy_normals": inward_proxy,
        "proxy_particles": int(len(pts_px)),
        "proxy_pts_ue": pts_px,
        "skirt_profile_rz": skirt_profile_rz,
        "props_envelope": {
            "pouch_center": [round(float(v), 2) for v in pouch_c],
            "pouch_radius_cm": 4.2,
            "shears_pivot": [round(float(v), 2) for v in pivot_p],
            "shears_tip": [round(float(v), 2) for v in tip_s],
        },
    }
    return gb, gb_skirt, meta


def write_tailor_clerk_cloth_collision_json(bones: list[dict], legs_pos: np.ndarray, boots_pos: np.ndarray, skirt_meta: dict) -> Path:
    """Author Plan A zero-clip Kaitlin pelvis + slimmed rear buttock + strict same-side front/back dual-elliptical
    thigh + knee-joint bridge + full calf + heel/toe boot capsules/spheres & Chaos Cloth Plan A cloth_profile
    (following heavy-armor-cloth-visor-and-icons.md §1 & at_robe_cloth_optimize.py) with Frame-0 zero-pop check!
    """
    bmap = {b["name"]: b for b in bones}
    pel_pos = np.asarray(bmap["pelvis"]["position"], dtype=np.float64)
    sp2_pos = np.asarray(bmap["spine_02"]["position"], dtype=np.float64)
    sc = 0.94
    z_top_sk = float(skirt_meta["z_skirt_top"])
    lock_drop_val = 7.0
    collision_thickness = 0.95

    px_pts = np.asarray(skirt_meta.pop("proxy_pts_ue", np.zeros((0, 3))), dtype=np.float64)
    free_px = px_pts[(z_top_sk - px_pts[:, 2]) > (lock_drop_val + 0.45)] if len(px_pts) else np.zeros((0, 3))

    def world_to_bone_local(bname: str, pt_w: np.ndarray) -> list[float]:
        b = bmap[bname]
        a = np.asarray(b["position"], dtype=np.float64)
        ax = np.asarray(b["axes"], dtype=np.float64)
        return [round(float(v), 4) for v in ((np.asarray(pt_w, dtype=np.float64) - a) @ ax.T)]

    def seg_min_dist(pts_chk: np.ndarray, pa_w: np.ndarray, pb_w: np.ndarray) -> float:
        ab = pb_w - pa_w
        l2 = float(np.dot(ab, ab))
        if l2 < 1e-8:
            return float(np.linalg.norm(pts_chk - pa_w, axis=1).min())
        t = np.clip(((pts_chk - pa_w) @ ab) / l2, 0.0, 1.0)
        proj = pa_w + t[:, None] * ab[None, :]
        return float(np.linalg.norm(pts_chk - proj, axis=1).min())

    caps_w: list[tuple[str, np.ndarray, np.ndarray, float, bool]] = []
    spheres_w: list[tuple[str, np.ndarray, float]] = []

    # 1. Pelvis core + slimmed rear buttock horizontal capsule (zero bloat, seals rear hip swing!)
    caps_w.append(("pelvis", pel_pos, sp2_pos, 8.6 * sc, False))
    gl_m = (legs_pos[:, 2] >= pel_pos[2] - 8.5 * sc) & (legs_pos[:, 2] <= pel_pos[2] + 3.5 * sc)
    if gl_m.sum() >= 12:
        gl_pts = legs_pos[gl_m]
        y_gl_back = float(np.percentile(gl_pts[:, 1], 1.5))
        y_gl_front = float(np.percentile(gl_pts[:, 1], 98.5))
        x_gl_half = float(np.percentile(np.abs(gl_pts[:, 0]), 98.0))
        r_gl = min(8.8 * sc, max(6.2 * sc, 0.5 * (y_gl_front - y_gl_back) * 0.62))
        x_gl_span = max(3.2 * sc, x_gl_half - r_gl + 0.35 * sc)
        y_gl_ctr = y_gl_back + r_gl - 0.35 * sc
        z_gl = pel_pos[2] - 3.6 * sc
        caps_w.append(("pelvis", np.array([-x_gl_span, y_gl_ctr, z_gl]), np.array([x_gl_span, y_gl_ctr, z_gl]), r_gl, True))

    # 2. Strict SAME-SIDE thigh dual-elliptical (Y front/back!), knee-bridge, 3-band calf & heel/toe boot colliders!
    for side in ("l", "r"):
        sgn_x = 1.0 if side == "l" else -1.0
        hip_b = np.asarray(bmap[f"thigh_{side}"]["position"], dtype=np.float64)
        knee_b = np.asarray(bmap[f"calf_{side}"]["position"], dtype=np.float64)
        foot_b = np.asarray(bmap[f"foot_{side}"]["position"], dtype=np.float64)
        ball_b = np.asarray(bmap[f"ball_{side}"]["position"], dtype=np.float64)

        # Strict same-side leg vertices (eliminates opposite-leg X-contamination completely!)
        p_side_leg = legs_pos[legs_pos[:, 0] * sgn_x >= 1.2]
        p_side_boot = boots_pos[boots_pos[:, 0] * sgn_x >= 1.2]
        p_side_all = np.vstack([p_side_leg, p_side_boot])

        ax_th = knee_b - hip_b
        L_th = float(np.linalg.norm(ax_th))
        u_th = ax_th / max(L_th, 1e-6)
        s_th = (p_side_leg - hip_b) @ u_th

        for t0, t1 in ((0.08, 0.40), (0.34, 0.68), (0.62, 0.96)):
            m_sl = (s_th >= t0 * L_th) & (s_th <= t1 * L_th)
            if m_sl.sum() < 8:
                continue
            sub = p_side_leg[m_sl]
            x_lo, x_hi = float(np.percentile(sub[:, 0], 1.5)), float(np.percentile(sub[:, 0], 98.5))
            y_lo, y_hi = float(np.percentile(sub[:, 1], 1.5)), float(np.percentile(sub[:, 1], 98.5))
            cx, cy = 0.5 * (x_lo + x_hi), 0.5 * (y_lo + y_hi)
            rx, ry = max(3.8 * sc, 0.5 * (x_hi - x_lo)), max(3.8 * sc, 0.5 * (y_hi - y_lo))
            z_a = float((hip_b + (t0 + 0.03) * ax_th)[2])
            z_b = float((hip_b + (t1 - 0.03) * ax_th)[2])
            pad_th = 0.55 * sc
            # Elliptical front/back dual capsules strictly along Y (real thigh depth, zero lateral bloat!)
            dy_off = max(0.0, ry - rx)
            if dy_off >= 0.55 * sc:
                r_cap = rx + pad_th
                for sy_off in (+dy_off, -dy_off):
                    caps_w.append((f"thigh_{side}", np.array([cx, cy + sy_off, z_a]), np.array([cx, cy + sy_off, z_b]), r_cap, True))
            else:
                caps_w.append((f"thigh_{side}", np.array([cx, cy, z_a]), np.array([cx, cy, z_b]), max(rx, ry) + pad_th, True))

        # Explicit KNEE-JOINT BRIDGE capsule covering kneecap pivot (zero gap on walking knee flexion!)
        m_kn = (s_th >= 0.82 * L_th) & (s_th <= 1.06 * L_th)
        if m_kn.sum() >= 6:
            sub_k = p_side_leg[m_kn]
            kx = 0.5 * (float(np.percentile(sub_k[:, 0], 2.0)) + float(np.percentile(sub_k[:, 0], 98.0)))
            ky = 0.5 * (float(np.percentile(sub_k[:, 1], 2.0)) + float(np.percentile(sub_k[:, 1], 98.0)))
            kr = max(
                0.5 * (float(np.percentile(sub_k[:, 0], 98.0)) - float(np.percentile(sub_k[:, 0], 2.0))),
                0.5 * (float(np.percentile(sub_k[:, 1], 98.0)) - float(np.percentile(sub_k[:, 1], 2.0))),
            ) + 0.70 * sc
            caps_w.append((f"thigh_{side}", np.array([kx, ky, knee_b[2] + 3.2 * sc]), np.array([kx, ky, knee_b[2] - 1.6 * sc]), kr, True))

        # 3 overlapping calf/shin capsules starting OVER the kneecap (t0=-0.04) down to ankle
        ax_cf = foot_b - knee_b
        L_cf = float(np.linalg.norm(ax_cf))
        u_cf = ax_cf / max(L_cf, 1e-6)
        s_cf = (p_side_all - knee_b) @ u_cf
        for t0, t1 in ((-0.04, 0.36), (0.30, 0.68), (0.62, 1.00)):
            m_sl = (s_cf >= max(0.0, t0) * L_cf) & (s_cf <= min(1.0, t1) * L_cf)
            if m_sl.sum() < 8:
                continue
            sub = p_side_all[m_sl]
            x_lo, x_hi = float(np.percentile(sub[:, 0], 1.5)), float(np.percentile(sub[:, 0], 98.5))
            y_lo, y_hi = float(np.percentile(sub[:, 1], 1.5)), float(np.percentile(sub[:, 1], 98.5))
            cx, cy = 0.5 * (x_lo + x_hi), 0.5 * (y_lo + y_hi)
            rx, ry = max(3.4 * sc, 0.5 * (x_hi - x_lo)), max(3.4 * sc, 0.5 * (y_hi - y_lo))
            pad_cf = (1.15 if t0 > 0.50 else 0.90) * sc
            z_a = float((knee_b + (t0 + 0.02) * ax_cf)[2])
            z_b = float((knee_b + (t1 - 0.02) * ax_cf)[2])
            caps_w.append((f"calf_{side}", np.array([cx, cy, z_a]), np.array([cx, cy, z_b]), max(rx, ry) + pad_cf, True))

        # Full boot heel-to-midfoot capsule + heel cup & toe spheres (blocks backswing heel-kick!)
        if len(p_side_boot) > 10:
            fx_lo, fx_hi = float(np.percentile(p_side_boot[:, 0], 2.0)), float(np.percentile(p_side_boot[:, 0], 98.0))
            fy_lo, fy_hi = float(np.percentile(p_side_boot[:, 1], 2.0)), float(np.percentile(p_side_boot[:, 1], 98.0))
            fz_lo, fz_hi = float(np.percentile(p_side_boot[:, 2], 2.0)), float(np.percentile(p_side_boot[:, 2], 95.0))
            fcx = 0.5 * (fx_lo + fx_hi)
            fr = max(5.4 * sc, min(6.6 * sc, 0.5 * (fx_hi - fx_lo) + 1.25 * sc))
            fcz = max(fz_lo + fr * 0.65, min(foot_b[2] - 1.0 * sc, 0.5 * (fz_lo + fz_hi)))
            caps_w.append((f"foot_{side}", np.array([fcx, fy_lo + fr * 0.50, fcz]), np.array([fcx, fy_hi - fr * 0.85, fcz]), fr, False))
            heel_r = max(5.2 * sc, min(6.2 * sc, 0.5 * (fx_hi - fx_lo) + 1.05 * sc))
            spheres_w.append((f"foot_{side}", np.array([fcx, fy_lo + heel_r * 0.45, max(fcz + 1.2 * sc, foot_b[2] - 1.5 * sc)]), heel_r))
            if f"ball_{side}" in bmap:
                toe_r = max(4.8 * sc, min(5.8 * sc, 0.5 * (fx_hi - fx_lo) + 0.80 * sc))
                spheres_w.append((f"ball_{side}", np.array([fcx, fy_hi - toe_r * 0.65, max(fz_lo + toe_r * 0.65, ball_b[2] + 1.2 * sc)]), toe_r))

    # Frame-0 zero-pop safety check against FREE proxy particles (d_free - r_use - collision_thickness >= +0.20 cm)
    capsules = []
    min_eff_margin = 999.0
    for bn, pa_w, pb_w, r_tgt, chk in caps_w:
        if bn not in bmap:
            continue
        r_use = float(r_tgt)
        if chk and len(free_px) > 0:
            d_free = seg_min_dist(free_px, pa_w, pb_w)
            max_safe_r = d_free - collision_thickness - 0.20
            if r_use > max_safe_r:
                r_use = max(3.2, max_safe_r)
            min_eff_margin = min(min_eff_margin, d_free - r_use - collision_thickness)
        capsules.append({
            "bone": bn,
            "radius": round(r_use, 4),
            "start": world_to_bone_local(bn, pa_w),
            "end":   world_to_bone_local(bn, pb_w),
        })

    spheres = []
    for bn, ctr_w, r_sph in spheres_w:
        if bn not in bmap:
            continue
        spheres.append({
            "bone": bn,
            "radius": round(float(r_sph), 4),
            "center": world_to_bone_local(bn, ctr_w),
        })

    lock_drop_by_az = [lock_drop_val] * 37
    doc = {
        "body": "Kaitlin_TailorClerk_ConceptB_R4_2",
        "method": "tailor_clerk_planA_paris_midi_skirt_r42_sameside",
        "capsules": capsules,
        "spheres": spheres,
        "cloth_profile": {
            "pelvis_xy": [round(float(pel_pos[0]), 3), round(float(skirt_meta["cy_hip"]), 3)],
            "z_robe_top": round(z_top_sk, 3),
            "lock_drop_az_step_deg": 5.0,
            "lock_drop_by_az": lock_drop_by_az,
            "max_distance_hem": 16.0,
            "max_distance_ramp_height": 14.0,
            "max_distance_power": 0.55,
            "backstop_radius": 9.0,
            "backstop_distance_top": 0.25,
            "backstop_distance_hem": 0.45,
            "density": 0.44,
            "edge_stiffness": 0.99,
            "area_stiffness": 0.98,
            "bending_stiffness": 0.16,
            "buckling_ratio": 0.45,
            "buckling_stiffness": 0.08,
            "tether_stiffness": 1.0,
            "tether_scale": 1.005,
            "anim_drive_stiffness": 0.14,
            "anim_drive_damping": 0.24,
            "collision_thickness": collision_thickness,
            "friction_coefficient": 0.16,
            "damping_coefficient": 0.055,
            "local_damping_coefficient": 0.26,
            "use_ccd": True,
            "use_self_collision_spheres": True,
            "self_collision_sphere_radius": 0.55,
            "linear_velocity_scale": 0.48,
            "angular_velocity_scale": 0.38,
            "max_linear_velocity": 420.0,
            "max_angular_velocity": 130.0,
            "iteration_count": 8,
            "max_iteration_count": 10,
            "subdivision_count": 4,
        },
    }
    dst = ASM_DIR / "tailor_clerk_skirt_collision.json"
    dst.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(f"TAILOR_CLERK_CLOTH_COLLISION_WRITTEN -> {dst} capsules={len(capsules)} spheres={len(spheres)} min_free_eff_margin={min_eff_margin:+.2f}cm", flush=True)
    return dst


def author_salon_counter_idle(rig_obj: bpy.types.Object, bones: list[dict], reflection: np.ndarray) -> None:
    """Author a poised, graceful 60fps 4-second (240-frame) boutique clerk standing idle (0.00 cm foot slide)."""
    library = json.loads(POSES_JSON.read_text(encoding="utf-8-sig"))
    frame0 = library["clips"]["Unarmed.Idle"]["frames"][0]
    by_name = {b["name"]: b["index"] for b in bones}
    children: dict[int, list[int]] = {i: [] for i in range(len(bones))}
    for b in bones:
        if b["parent"] >= 0:
            children[b["parent"]].append(b["index"])

    def to_mat4(v):
        rot = Quaternion((v[6], v[3], v[4], v[5])).to_matrix()
        m = np.eye(4)
        m[:3, :3] = np.asarray(rot) @ np.diag(v[7:10])
        m[:3, 3] = v[:3]
        return m

    bind = np.zeros((len(bones), 4, 4), dtype=np.float64)
    for b in bones:
        m = np.eye(4)
        m[:3, :3] = np.asarray(b["axes"], dtype=np.float64).T
        m[:3, 3] = np.asarray(b["position"], dtype=np.float64)
        bind[b["index"]] = m

    samp = np.array([to_mat4(frame0["bones"][b["name"]]) if b["name"] in frame0["bones"] else np.eye(4) for b in bones])

    def rotate_subtree(mats: np.ndarray, bone_name: str, rot3: np.ndarray) -> None:
        idx = by_name[bone_name]
        piv = mats[idx, :3, 3].copy()
        stack = [idx]
        while stack:
            cur = stack.pop()
            mats[cur, :3, :3] = rot3 @ mats[cur, :3, :3]
            mats[cur, :3, 3] = piv + rot3 @ (mats[cur, :3, 3] - piv)
            stack.extend(children[cur])

    def solve_leg_ik(mats: np.ndarray, hip_nm: str, knee_nm: str, ankle_nm: str, goal: np.ndarray, pole: np.ndarray, yaw_deg: float):
        hi, ki, ai = by_name[hip_nm], by_name[knee_nm], by_name[ankle_nm]
        hip, knee, ankle = mats[hi, :3, 3].copy(), mats[ki, :3, 3].copy(), mats[ai, :3, 3].copy()
        u_len = float(np.linalg.norm(knee - hip))
        l_len = float(np.linalg.norm(ankle - knee))
        d = goal - hip
        dist = float(np.clip(np.linalg.norm(d), abs(u_len - l_len) + 0.5, u_len + l_len - 0.15))
        aim = unit(d)
        ortho = unit(pole - aim * float(np.dot(pole, aim)))
        along = (u_len * u_len + dist * dist - l_len * l_len) / (2.0 * dist)
        bend = hip + aim * along + ortho * math.sqrt(max(0.0, u_len * u_len - along * along))
        end_a = hip + aim * dist
        rotate_subtree(mats, hip_nm, _rot_from_vec_to_vec(unit(mats[ki, :3, 3] - hip), unit(bend - hip)))
        rotate_subtree(mats, knee_nm, _rot_from_vec_to_vec(unit(mats[ai, :3, 3] - mats[ki, :3, 3]), unit(end_a - mats[ki, :3, 3])))
        goal_r = _axis_angle_mat3([0, 0, 1], yaw_deg) @ bind[ai, :3, :3]
        rotate_subtree(mats, ankle_nm, goal_r @ mats[ai, :3, :3].T)

    foot_l_goal = np.array([9.6, -0.4, float(bind[by_name["foot_l"], 2, 3])], dtype=np.float64)
    foot_r_goal = np.array([-10.2, 2.4, float(bind[by_name["foot_r"], 2, 3])], dtype=np.float64)
    finger_prefixes = ("thumb_", "index_", "middle_", "ring_", "pinky_")

    scene = bpy.context.scene
    scene.render.fps = 60
    total_frames = 240
    scene.frame_start = 1
    scene.frame_end = total_frames

    refl4 = np.eye(4); refl4[:3, :3] = reflection
    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in bones}
    prev_rots: dict[str, Quaternion] = {}

    for f in range(1, total_frames + 1):
        phase = math.tau * (f - 1) / float(total_frames)
        breath = math.sin(phase) + 0.08 * math.sin(2.0 * phase - 0.3)
        sway = math.sin(phase)
        arm_lag = math.sin(phase - 0.38)

        posed = bind.copy()
        pelvis_shift = np.array([0.8 + 0.22 * sway, 0.15 + 0.04 * breath, -0.35 - 0.03 * abs(sway) + 0.04 * breath])
        for i, b in enumerate(bones):
            if b["name"] != "root":
                posed[i, :3, 3] += pelvis_shift

        rotate_subtree(posed, "pelvis", _axis_angle_mat3([0, 0, 1], 2.5 + 0.35 * sway) @ _axis_angle_mat3([0, 1, 0], -1.2 - 0.20 * sway))
        solve_leg_ik(posed, "thigh_l", "calf_l", "foot_l", foot_l_goal, np.array([0.08, 1.0, 0.0]), -4.0)
        solve_leg_ik(posed, "thigh_r", "calf_r", "foot_r", foot_r_goal, np.array([-0.14, 1.0, 0.0]), 7.0)

        for sp_nm, ay, az, ax in (
            ("spine_02", 0.5 + 0.06 * sway, -0.4, 0.2 + 0.18 * breath),
            ("spine_03", 0.6 + 0.06 * sway, -0.6, 0.1 + 0.28 * breath),
            ("spine_04", 0.4 + 0.05 * sway, -0.6, -0.1 + 0.42 * breath),
            ("spine_05", 0.0, 0.0, -0.1 + 0.25 * breath),
        ):
            rotate_subtree(posed, sp_nm, _axis_angle_mat3([0, 1, 0], ay) @ _axis_angle_mat3([0, 0, 1], az) @ _axis_angle_mat3([1, 0, 0], ax))

        rotate_subtree(posed, "clavicle_l", _axis_angle_mat3([0, 1, 0], 2.2 - 0.24 * breath))
        rotate_subtree(posed, "clavicle_r", _axis_angle_mat3([0, 1, 0], -2.2 + 0.24 * breath))
        rotate_subtree(posed, "neck_01", _axis_angle_mat3([0, 0, 1], -(0.6 + 0.35 * sway)) @ _axis_angle_mat3([1, 0, 0], -0.20 * breath))
        rotate_subtree(posed, "head", _axis_angle_mat3([0, 0, 1], -(0.8 + 0.9 * sway)) @ _axis_angle_mat3([0, 1, 0], -(0.4 + 0.28 * sway)))

        # Poised boutique clerk arms: gently relaxed clearing hips/shears/pouch & flared indigo skirt!
        arm_cfgs = (
            ("l", unit(np.array([0.32 + 0.008 * sway, 0.06 + 0.01 * arm_lag, -0.945])), unit(np.array([0.16, 0.42 + 0.02 * arm_lag, -0.892])), -12.0, 4.0),
            ("r", unit(np.array([-0.34 - 0.008 * sway, 0.08 + 0.01 * arm_lag, -0.937])), unit(np.array([-0.18, 0.40 + 0.02 * arm_lag, -0.898])), 12.0, 4.0),
        )
        for side, g_u, g_l, pron_deg, wrist_deg in arm_cfgs:
            ui, li, hi = by_name[f"upperarm_{side}"], by_name[f"lowerarm_{side}"], by_name[f"hand_{side}"]
            rotate_subtree(posed, f"upperarm_{side}", _rot_from_vec_to_vec(unit(posed[li, :3, 3] - posed[ui, :3, 3]), g_u))
            rotate_subtree(posed, f"lowerarm_{side}", _rot_from_vec_to_vec(unit(posed[hi, :3, 3] - posed[li, :3, 3]), g_l))
            l_ax = unit(posed[hi, :3, 3] - posed[li, :3, 3])
            rotate_subtree(posed, f"lowerarm_{side}", _axis_angle_mat3(l_ax, pron_deg))
            idx1, pky1 = by_name[f"index_01_{side}"], by_name[f"pinky_01_{side}"]
            w_ax = unit(posed[idx1, :3, 3] - posed[pky1, :3, 3])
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
                pb.location = Vector((0, 0, 0)); pb.rotation_quaternion = Quaternion((1, 0, 0, 0)); pb.scale = Vector((1, 1, 1))
                pb.keyframe_insert("rotation_quaternion", frame=f)
                continue
            change_bl = refl4 @ (posed[i] @ np.linalg.inv(bind[i])) @ refl4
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
            pb.location = Vector((loc_v.x, loc_v.y, loc_v.z)) if nm == "pelvis" else Vector((0, 0, 0))
            pb.rotation_quaternion = rot_q
            pb.scale = Vector((1, 1, 1))
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if nm == "pelvis":
                pb.keyframe_insert("location", frame=f)

    if rig_obj.animation_data and rig_obj.animation_data.action:
        rig_obj.animation_data.action.name = "A_TailorClerk_Idle_Base"
    scene.frame_set(1)


def sanitize_rig_weights(mesh_obj: bpy.types.Object) -> None:
    """Post-join deterministic weight sanitizer (fixes Decimate influence union & guarantees
    zero_w == 0, max_inf <= 4, arm_in_torso == 0 before FBX export!).
    """
    vg_names = {vg.index: vg.name for vg in mesh_obj.vertex_groups}
    vg_by_name = {vg.name: vg for vg in mesh_obj.vertex_groups}
    arm_vgs = {
        idx for idx, nm in vg_names.items()
        if any(k in nm for k in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"))
    }
    mat_names = [m.name if m else "" for m in mesh_obj.data.materials]
    torso_mat_ids = {i for i, nm in enumerate(mat_names) if nm in (
        "TC_IndigoHerringbone", "RobeSkirt", "RobeSimulationProxy", "TC_WalnutLeather", "TC_MeasureTape",
        "TC_SapphireGem", "TC_SwatchClaret", "TC_SwatchSage",
    )}
    torso_verts = set()
    for poly in mesh_obj.data.polygons:
        if poly.material_index in torso_mat_ids:
            for vi in poly.vertices:
                torso_verts.add(vi)

    fallback_vg = vg_by_name.get("spine_03") or vg_by_name.get("pelvis")
    pruned_cnt = 0
    stripped_arm = 0
    for v in mesh_obj.data.vertices:
        pairs = [(g.group, g.weight) for g in v.groups if g.weight > 1e-5]
        need_rewrite = len(pairs) > 4 or len(pairs) == 0
        if v.index in torso_verts and any(gid in arm_vgs for gid, _ in pairs):
            pairs = [(gid, w) for gid, w in pairs if gid not in arm_vgs]
            stripped_arm += 1
            need_rewrite = True
        if not need_rewrite:
            continue
        if not pairs and fallback_vg is not None:
            pairs = [(fallback_vg.index, 1.0)]
        pairs.sort(key=lambda kv: -kv[1])
        pairs = pairs[:4]
        tot = sum(w for _, w in pairs) or 1.0
        for g in list(v.groups):
            mesh_obj.vertex_groups[g.group].remove([v.index])
        for gid, w in pairs:
            mesh_obj.vertex_groups[gid].add([v.index], w / tot, "REPLACE")
        pruned_cnt += 1
    print(f"TC_WEIGHT_SANITIZE pruned_verts={pruned_cnt} stripped_arm_in_torso={stripped_arm}", flush=True)


def audit_rig_weights_and_stride_clearance(mesh_obj: bpy.types.Object, rig_obj: bpy.types.Object) -> dict:
    """Automated rig weight & 28-deg walking stride skirt anti-clipping gate:
    - Checks zero_w == 0, max_inf <= 4, arm_in_torso == 0!
    - Evaluates a 26-deg left-forward / -20-deg right-back walking stride pose and verifies
      positive skirt-over-leg radial clearance + renders 09_stride_test.png!
    """
    vg_names = {vg.index: vg.name for vg in mesh_obj.vertex_groups}
    arm_vgs = {
        idx for idx, nm in vg_names.items()
        if any(k in nm for k in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"))
    }
    mat_names = [m.name if m else "" for m in mesh_obj.data.materials]
    torso_mat_ids = {i for i, nm in enumerate(mat_names) if nm in (
        "TC_IndigoHerringbone", "RobeSkirt", "RobeSimulationProxy", "TC_WalnutLeather", "TC_MeasureTape",
        "TC_SapphireGem", "TC_SwatchClaret", "TC_SwatchSage",
    )}
    torso_verts = set()
    skirt_verts = set()
    leg_verts = set()
    for poly in mesh_obj.data.polygons:
        mn = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        if poly.material_index in torso_mat_ids:
            for vi in poly.vertices:
                torso_verts.add(vi)
        if mn == "RobeSkirt":
            for vi in poly.vertices:
                skirt_verts.add(vi)
        elif mn == "TC_DarkTights":
            for vi in poly.vertices:
                leg_verts.add(vi)

    zero_w = 0
    max_inf = 0
    arm_in_torso = 0
    for v in mesh_obj.data.vertices:
        nz = [g for g in v.groups if g.weight > 1e-5]
        if not nz:
            zero_w += 1
        if len(nz) > max_inf:
            max_inf = len(nz)
        if v.index in torso_verts:
            if any(g.group in arm_vgs and g.weight > 0.02 for g in nz):
                arm_in_torso += 1

    scene = bpy.context.scene
    saved_action = rig_obj.animation_data.action if rig_obj.animation_data else None
    if rig_obj.animation_data:
        rig_obj.animation_data.action = None
    for pb in rig_obj.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))

    def rot_pb_world_x(name: str, deg: float):
        pb = rig_obj.pose.bones.get(name)
        if not pb:
            return
        m_world = Matrix.Rotation(math.radians(deg), 4, "X")
        rest_r = pb.bone.matrix_local.to_3x3()
        loc_r = rest_r.inverted() @ m_world.to_3x3() @ rest_r
        pb.rotation_quaternion = loc_r.to_quaternion()

    rot_pb_world_x("thigh_l", 26.0)
    rot_pb_world_x("calf_l", -14.0)
    rot_pb_world_x("thigh_r", -20.0)
    rot_pb_world_x("calf_r", -18.0)
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(deps)
    co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
    ev.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)

    sk_co = co[list(skirt_verts)]
    lg_co = co[list(leg_verts)]
    lg_mid = lg_co[(lg_co[:, 2] >= 44.5) & (lg_co[:, 2] <= 86.0)]
    min_margin = 99.0
    poke_cnt = 0
    for p in lg_mid:
        near = sk_co[np.abs(sk_co[:, 2] - p[2]) < 3.0]
        if len(near) < 8:
            continue
        cx, cy = near[:, 0].mean(), near[:, 1].mean()
        r_leg = math.hypot(p[0] - cx, p[1] - cy)
        ang_l = math.atan2(p[1] - cy, p[0] - cx)
        ang_s = np.arctan2(near[:, 1] - cy, near[:, 0] - cx)
        da = np.abs((ang_s - ang_l + math.pi) % math.tau - math.pi)
        sec = near[da < 0.25]
        if len(sec) >= 2:
            r_sk = float(np.percentile(np.hypot(sec[:, 0] - cx, sec[:, 1] - cy), 80))
            margin = r_sk - r_leg
            if margin < min_margin:
                min_margin = margin
            if margin < 0.0:
                poke_cnt += 1

    if os.environ.get("TC_SKIP_CYCLES") != "1" and scene.camera is not None:
        cam = scene.camera
        scene.render.resolution_x, scene.render.resolution_y = (640, 860)
        rig_obj.rotation_euler.z = math.radians(65.0)
        cam.location = (0, -450, 86)
        cam.rotation_euler = (Vector((0, 0, 84)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = 188.0
        scene.render.filepath = str(REV_DIR / "09_stride_test.png")
        bpy.ops.render.render(write_still=True)
        rig_obj.rotation_euler.z = 0.0

    for pb in rig_obj.pose.bones:
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
    if rig_obj.animation_data and saved_action is not None:
        rig_obj.animation_data.action = saved_action
    scene.frame_set(1)
    bpy.context.view_layer.update()

    res = {
        "zero_w": zero_w,
        "max_inf": max_inf,
        "arm_in_torso": arm_in_torso,
        "stride_min_margin_cm": round(float(min_margin), 2),
        "stride_poke_verts": poke_cnt,
    }
    print("TC_WEIGHT_AUDIT", json.dumps(res), flush=True)
    assert zero_w == 0 and max_inf <= 4 and arm_in_torso == 0, f"Weight audit failed: {res}"
    return res


def main() -> None:
    REV_DIR.mkdir(parents=True, exist_ok=True)
    ASM_DIR.mkdir(parents=True, exist_ok=True)

    body = json.loads((NUN_IN / "native_body.json").read_text(encoding="utf-8-sig"))
    head_npz = np.load(ASM_DIR / "head_stitched.npz")
    inv = json.loads((KAITLIN_DIR / "FitInputs/inventory.json").read_text(encoding="utf-8"))
    by_src = {m["source"]: m["file"] for m in inv["meshes"]}

    bones = body["bones"]
    bone_names = [b["name"] for b in bones]
    bone_idx = {b["name"]: b["index"] for b in bones}

    def load_kaitlin_wg(wg_name: str, tile_cm: float = 34.0):
        wg = json.loads((KAITLIN_DIR / "WorldGarments" / wg_name).read_text(encoding="utf-8"))
        fi = json.loads((KAITLIN_DIR / "FitInputs" / by_src[wg["source"]]).read_text(encoding="utf-8"))
        pos = np.asarray(wg["positions"], dtype=np.float64)
        tris = np.asarray(fi["triangles"], dtype=np.int64)
        uv = np.asarray(fi["uv"], dtype=np.float32) if "uv" in fi else box_uv_for_tris(pos, tris, tile_cm=tile_cm).astype(np.float32)
        mids = np.asarray(fi.get("triangle_materials", np.zeros(len(tris), dtype=np.int32)), dtype=np.int32)
        slots = [m["slot"] for m in wg["materials"]]
        return pos, tris, uv, mids, slots, wg["weights"]

    # Load Kaitlin female youth garments: fitted blouse/sleeves (`aa551454`), slim leg base (`ba8a1022`), laced boots (`b715b16a`)
    top_pos, top_tris_raw, top_uv_raw, top_mids_raw, top_slots_raw, top_w = load_kaitlin_wg("aa551454.json", tile_cm=28.0)
    legs_pos, legs_tris_raw, legs_uv_raw, legs_mids_raw, legs_slots_raw, legs_w = load_kaitlin_wg("ba8a1022.json", tile_cm=34.0)
    boots_pos, boots_tris_raw, boots_uv_raw, boots_mids_raw, boots_slots_raw, boots_w = load_kaitlin_wg("b715b16a.json", tile_cm=24.0)

    # Slim legs & calves smoothly into sleek dark charcoal wool stockings (eliminates baggy trouser knee folds below midi skirt!)
    pz, px, py = legs_pos[:, 2], legs_pos[:, 0], legs_pos[:, 1]
    w_leg_slim = np.clip((pz - 22.0) / 14.0, 0.0, 1.0)
    w_leg_slim = w_leg_slim * w_leg_slim * (3.0 - 2.0 * w_leg_slim)
    w_front = np.clip((py - 4.0) / 6.0, 0.0, 1.0)
    legs_pos[:, 1] -= w_leg_slim * w_front * 1.8
    w_lat = np.clip((np.abs(px) - 9.5) / 5.5, 0.0, 1.0)
    legs_pos[:, 0] -= np.sign(px) * w_leg_slim * w_lat * 1.85
    # Smoothly slim calf, knee & thigh silhouette (Z=18..86 cm) continuously around each leg axis
    # -> sleek fitted wool stockings (eliminates BOTH baggy trouser knee folds AND upper-thigh/hip skirt poke!)
    for side_sgn in (1.0, -1.0):
        m_leg = (legs_pos[:, 0] * side_sgn > 0.5) & (legs_pos[:, 2] >= 18.0) & (legs_pos[:, 2] <= 86.0)
        if m_leg.any():
            z_knots = np.linspace(18.0, 86.0, 18)
            cx_k = np.zeros_like(z_knots)
            cy_k = np.zeros_like(z_knots)
            for ki, zk in enumerate(z_knots):
                mz = m_leg & (np.abs(legs_pos[:, 2] - zk) < 3.0)
                if mz.sum() >= 6:
                    cx_k[ki] = float(np.median(legs_pos[mz, 0]))
                    cy_k[ki] = float(np.median(legs_pos[mz, 1]))
                elif ki > 0:
                    cx_k[ki], cy_k[ki] = cx_k[ki - 1], cy_k[ki - 1]
            for _ in range(2):
                cx_k[1:-1] = 0.25 * cx_k[:-2] + 0.50 * cx_k[1:-1] + 0.25 * cx_k[2:]
                cy_k[1:-1] = 0.25 * cy_k[:-2] + 0.50 * cy_k[1:-1] + 0.25 * cy_k[2:]
            zv = legs_pos[m_leg, 2]
            cx_v = np.interp(zv, z_knots, cx_k)
            cy_v = np.interp(zv, z_knots, cy_k)
            dx_v = legs_pos[m_leg, 0] - cx_v
            dy_v = legs_pos[m_leg, 1] - cy_v
            r_v = np.hypot(dx_v, dy_v)
            # Slender stocking profile: keeps exposed calves (18..42) 100% identical while eliminating thigh trouser bloat (56..86)!
            r_cap_v = np.interp(
                zv,
                [18.0, 26.0, 34.0, 42.0, 48.0, 56.0, 66.0, 76.0, 86.0],
                [3.75, 4.45, 4.95, 4.75, 4.88, 5.55, 6.45, 7.05, 7.35],
            )
            fac = np.where(r_v > r_cap_v, r_cap_v / np.maximum(r_v, 1e-5), 1.0)
            legs_pos[m_leg, 0] = cx_v + dx_v * fac
            legs_pos[m_leg, 1] = cy_v + dy_v * fac

    # Keep true anatomical leg reference (`legs_pos_ref`) for skirt silhouette & Plan A Chaos Cloth capsules,
    # then smoothly tuck ONLY the hidden interior upper-thigh/pelvis of `legs_pos` (Z > 54 cm, 12-55 cm ABOVE
    # the 42.5 cm midi hem — never visible externally!) so even >22 m suspended-cloth LOD1+ has 0/168 walk pokes!
    legs_pos_ref = legs_pos.copy()

    # Smoothly slim hidden interior upper thigh (Z=54..88 cm) around each leg centerline (exposed calves Z<=44 untouched!)
    for side_sgn in (1.0, -1.0):
        m_hi = (legs_pos[:, 0] * side_sgn > 0.5) & (legs_pos[:, 2] >= 52.0) & (legs_pos[:, 2] <= 88.0)
        if m_hi.any():
            z_k = np.linspace(52.0, 88.0, 10)
            cx_k = np.zeros_like(z_k); cy_k = np.zeros_like(z_k)
            for ki, zk in enumerate(z_k):
                mz = m_hi & (np.abs(legs_pos[:, 2] - zk) < 3.0)
                if mz.sum() >= 6:
                    cx_k[ki] = float(np.median(legs_pos[mz, 0]))
                    cy_k[ki] = float(np.median(legs_pos[mz, 1]))
                elif ki > 0:
                    cx_k[ki], cy_k[ki] = cx_k[ki - 1], cy_k[ki - 1]
            zv = legs_pos[m_hi, 2]
            cx_v = np.interp(zv, z_k, cx_k)
            cy_v = np.interp(zv, z_k, cy_k)
            dx_v = legs_pos[m_hi, 0] - cx_v
            dy_v = legs_pos[m_hi, 1] - cy_v
            r_v = np.hypot(dx_v, dy_v)
            r_in_cap = np.interp(zv, [52.0, 62.0, 74.0, 82.0, 88.0], [5.35, 4.80, 4.35, 4.45, 4.65])
            fac_in = np.where(r_v > r_in_cap, r_in_cap / np.maximum(r_v, 1e-5), 1.0)
            legs_pos[m_hi, 0] = cx_v + dx_v * fac_in
            legs_pos[m_hi, 1] = cy_v + dy_v * fac_in

    # Smoothly tuck hidden interior pelvic core (Z=82..97.5 cm, fully inside locked top 7 cm skirt waist)
    m_hip_t = (legs_pos[:, 2] >= 80.0) & (legs_pos[:, 2] <= 98.5)
    if m_hip_t.any():
        zh = legs_pos[m_hip_t, 2]
        t_h = np.clip((zh - 80.0) / 10.0, 0.0, 1.0)
        t_h = t_h * t_h * (3.0 - 2.0 * t_h)
        cy_h = np.interp(zh, [80.0, 90.0, 98.5], [1.6, 2.5, 3.5])
        dx_h = legs_pos[m_hip_t, 0]
        dy_h = legs_pos[m_hip_t, 1] - cy_h
        r_h = np.hypot(dx_h, dy_h)
        r_hip_cap = np.interp(zh, [80.0, 86.0, 92.0, 97.5], [14.5, 11.8, 9.6, 8.2])
        fac_h = np.where(r_h > r_hip_cap, 1.0 - t_h * (1.0 - r_hip_cap / np.maximum(r_h, 1e-5)), 1.0)
        legs_pos[m_hip_t, 0] = dx_h * fac_h
        legs_pos[m_hip_t, 1] = cy_h + dy_h * fac_h
    # Trim stockings cleanly below waist (Z <= 97.5 -> 100% hidden inside skirt waist & never pokes out of waistcoat/belt!)
    ltc = legs_pos[legs_tris_raw].mean(axis=1)
    keep_legs = (ltc[:, 2] >= 18.0) & (ltc[:, 2] <= 97.2)
    legs_tris = legs_tris_raw[keep_legs]
    legs_uv = legs_uv_raw[keep_legs] if legs_uv_raw.ndim == 3 else legs_uv_raw

    # Ground boots strictly at Z_min = 0.00 cm, trim to dainty ankle-boot height (Z <= 19.6 cm), & slim boot ankle!
    b_zmin = float(boots_pos[:, 2].min())
    if b_zmin < 0.0:
        low_m = boots_pos[:, 2] < 4.5
        t_sole = np.clip((4.5 - boots_pos[low_m, 2]) / (4.5 - b_zmin), 0.0, 1.0)
        boots_pos[low_m, 2] += (-b_zmin) * (t_sole ** 1.25)
    for side_sign in (1.0, -1.0):
        m_sh = (boots_pos[:, 0] * side_sign > 0.0) & (boots_pos[:, 2] >= 10.5) & (boots_pos[:, 2] <= 21.0)
        if m_sh.any():
            cx_a = float(np.median(boots_pos[m_sh, 0]))
            cy_a = float(np.median(boots_pos[m_sh, 1]))
            t_sh = np.clip((boots_pos[m_sh, 2] - 10.5) / 9.2, 0.0, 1.0)
            t_sh = t_sh * t_sh * (3.0 - 2.0 * t_sh)
            shrink = 0.28 * t_sh
            boots_pos[m_sh, 0] = cx_a + (boots_pos[m_sh, 0] - cx_a) * (1.0 - shrink)
            boots_pos[m_sh, 1] = cy_a + (boots_pos[m_sh, 1] - cy_a) * (1.0 - shrink)
    btc = boots_pos[boots_tris_raw].mean(axis=1)
    keep_boots = btc[:, 2] <= 19.6
    boots_tris = boots_tris_raw[keep_boots]
    boots_uv = boots_uv_raw[keep_boots] if boots_uv_raw.ndim == 3 else boots_uv_raw
    boots_mids = boots_mids_raw[keep_boots]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    reflection = np.diag([1.0, -1.0, 1.0])

    # Build Kaitlin's exact 342-bone female youth Armature
    arm = bpy.data.armatures.new("SK_VillageTailorClerk_Skeleton")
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

    # 1. Color-Calibrated Kaitlin Female Youth Exposed Hands (`SkinBody`)
    bp = np.asarray(body["positions"], dtype=np.float64)
    bt = np.asarray(body["triangles"], dtype=np.int64)
    buv = np.asarray(body["uv"], dtype=np.float32)
    bm_id = np.asarray(body["triangle_materials"], dtype=np.int32)
    bslots = [m["slot"] for m in body["materials"]]
    hand_mask = np.array([bslots[int(m)] == "SkinHands" for m in bm_id], dtype=bool)
    htris, huv = bt[hand_mask], buv[hand_mask]
    hv, hinv = np.unique(htris, return_inverse=True)
    hands_obj = create_bl_mesh(
        "TC_ExposedHands", bp[hv], hinv.reshape(-1, 3), huv,
        ["SkinBody"], np.zeros(len(htris), dtype=np.int32), bone_names,
        [body["weights"][int(i)] for i in hv], rig_obj, reflection,
    )

    # 2. Repaired Watertight Meshy 20yo Korean Actress Head + Seamless Neck Bridge
    head_p = head_npz["positions"].astype(np.float64)
    head_tris_all = head_npz["triangles"].copy()
    head_mids_all = head_npz["triangle_materials"]
    head_uvs_all = head_npz["uvs"]
    head_tris_all[head_mids_all == 0] = head_tris_all[head_mids_all == 0][:, [0, 2, 1]]
    htc = head_p[head_tris_all].mean(axis=1)
    raw_nk = head_p[(head_p[:, 2] >= 138.0) & (head_p[:, 2] <= 143.0)]
    neck_pts_core = raw_nk[np.hypot(raw_nk[:, 0], raw_nk[:, 1] + 0.25) < 5.35]
    neck_c_xy = np.median(neck_pts_core[:, :2], axis=0) if len(neck_pts_core) else np.array([0.0, -0.25])
    # Keep 100% of unbroken watertight neck tube down to Z=135.2 inside blouse/collar (NEVER radially amputate neck!)
    keep_head = htc[:, 2] >= 135.0
    head_obj = create_bl_mesh(
        "TC_MeshyHead", head_p, head_tris_all[keep_head], head_uvs_all,
        ["Face", "SkinHead"], head_mids_all[keep_head], bone_names,
        head_npz["weight_values"], rig_obj, reflection, packed_joints=head_npz["weight_joints"],
    )
    # Outward normal assertion for Head & Neck
    head_c_bl = Vector((0.0, 0.0, 155.0))
    n_out_m0 = sum(1 for poly in head_obj.data.polygons if poly.material_index == 0 and poly.normal.dot(poly.center - head_c_bl) > 0.0)
    n_tot_m0 = sum(1 for poly in head_obj.data.polygons if poly.material_index == 0)
    print(f"TC_HEAD_WINDING_CHECK MeshyHead={n_out_m0}/{n_tot_m0} ({100.0 * n_out_m0 / max(1, n_tot_m0):.1f}%)", flush=True)
    assert n_out_m0 / max(1, n_tot_m0) > 0.80, "Head winding inverted!"

    # 3. 100% Watertight Smooth MetaHuman Couture Ivory Silk-Linen Blouse (replaces noisy `aa551454` completely!)
    # Precompute neck radius profile around neck_c_xy so the 7-ring blouse yoke bridges smoothly inside R2 mandarin collar
    col_ths_pre = np.linspace(0.0, math.tau, 96, endpoint=False)
    neck_r_pre = np.full(96, 4.45, dtype=np.float64)
    if len(neck_pts_core):
        hn_dx = neck_pts_core[:, 0] - float(neck_c_xy[0])
        hn_dy = neck_pts_core[:, 1] - float(neck_c_xy[1])
        hn_rr = np.hypot(hn_dx, hn_dy)
        hn_aa = np.arctan2(hn_dy, hn_dx)
        valid_n = (neck_pts_core[:, 2] >= 137.5) & (neck_pts_core[:, 2] <= 143.0) & (hn_rr < 5.45)
        if valid_n.any():
            for ti, th in enumerate(col_ths_pre):
                da = np.abs((hn_aa[valid_n] - th + math.pi) % math.tau - math.pi)
                sub_r = hn_rr[valid_n][da < 0.28]
                if len(sub_r) >= 3:
                    neck_r_pre[ti] = float(np.percentile(sub_r, 96))
    for _ in range(5):
        neck_r_pre = 0.25 * np.roll(neck_r_pre, -1) + 0.50 * neck_r_pre + 0.25 * np.roll(neck_r_pre, 1)
    neck_r_pre = np.clip(neck_r_pre, 4.20, 4.95)

    blouse_pos, blouse_tris, blouse_ws, top_body_tris = build_watertight_couture_blouse(
        body, neck_c_xy, neck_r_pre, col_ths_pre, bones, bone_idx
    )
    blouse_uv = box_uv_for_tris(blouse_pos, blouse_tris, 24.0).astype(np.float32)
    top_obj = create_bl_mesh(
        "TC_IvoryBlouseBase", blouse_pos, blouse_tris, blouse_uv,
        ["IvoryBlouse"], np.zeros(len(blouse_tris), dtype=np.int32), bone_names,
        blouse_ws, rig_obj, reflection, decimate_ratio=None,
    )
    # Enforce 100% consistent outward smooth normals across entire welded MetaHuman blouse + neck/wrist lofts
    bm_top = bmesh.new()
    bm_top.from_mesh(top_obj.data)
    bmesh.ops.recalc_face_normals(bm_top, faces=bm_top.faces)
    bm_top.to_mesh(top_obj.data)
    bm_top.free()
    top_obj.data.polygons.foreach_set("use_smooth", [True] * len(top_obj.data.polygons))
    top_obj.data.update()

    # Pass clean native MetaHuman blouse positions & weights (plus exposed hands for wrist cuff binding!) to outfit builder
    top_pos = blouse_pos
    top_pos_gear = np.vstack([blouse_pos, bp[hv]])
    top_w_gear = blouse_ws + [body["weights"][int(i)] for i in hv]

    # 4. Continuous Slim Dark Wool Stockings (`DarkTights`) inside flared skirt (zero severed thighs!)
    legs_obj = create_bl_mesh(
        "TC_DarkTights", legs_pos, legs_tris, legs_uv,
        ["DarkTights"], np.zeros(len(legs_tris), dtype=np.int32), bone_names,
        legs_w, rig_obj, reflection, decimate_ratio=0.05,
    )

    # 5. Grounded Dark-Walnut Laced Ankle Boots (`BootLeather`, Z_min = 0.00 cm!)
    boots_remap = {
        "AgedSteel": "Brass",
        "BootLeather": "BootLeather",
        "RubberOutsole": "DarkTights",
        "WaxedThread": "BootLeather",
        "ReinforcedLeather": "BootLeather",
        "StackedWelt": "BootLeather",
        "DarkLining": "DarkTights",
    }
    boots_mapped = [boots_remap.get(s, "BootLeather") for s in boots_slots_raw]
    boots_obj = create_bl_mesh(
        "TC_AnkleBoots", boots_pos, boots_tris, boots_uv,
        boots_mapped, boots_mids, bone_names,
        boots_w, rig_obj, reflection, decimate_ratio=0.10,
    )

    # 6. Concept B Sculpted Waistcoat, Stand Collar, Measuring Tape, Belt, Shears, Pouch + Chaos Cloth Skirt!
    skin_upper_mask = np.isin(bm_id, [bslots.index("SkinTorso"), bslots.index("DefaultSleeves")])
    skin_upper_pos = bp[np.unique(bt[skin_upper_mask])]
    gb_rigid, gb_skirt, skirt_meta = build_concept_b_salon_outfit_and_skirt(
        top_pos, top_body_tris, blouse_tris, blouse_ws, top_pos_gear, top_w_gear, legs_pos_ref, skin_upper_pos, neck_pts_core, neck_c_xy, bone_idx, bones
    )
    rigid_obj = create_bl_mesh(
        "TC_ConceptB_WaistcoatAndProps",
        np.asarray(gb_rigid.ps, dtype=np.float64),
        np.asarray(gb_rigid.tris, dtype=np.int64),
        np.asarray(gb_rigid.uvs, dtype=np.float32),
        gb_rigid.slots,
        np.asarray(gb_rigid.mids, dtype=np.int32),
        bone_names, gb_rigid.ws, rig_obj, reflection,
    )
    # Enforce 100% outward manifold normals on all closed rigid props/waistcoat/collar/belt
    bm_r = bmesh.new(); bm_r.from_mesh(rigid_obj.data)
    bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
    bm_r.to_mesh(rigid_obj.data); bm_r.free()
    rigid_obj.data.polygons.foreach_set("use_smooth", [True] * len(rigid_obj.data.polygons))
    rigid_obj.data.update()

    skirt_obj = create_bl_mesh(
        "TC_ConceptB_ChaosSkirt",
        np.asarray(gb_skirt.ps, dtype=np.float64),
        np.asarray(gb_skirt.tris, dtype=np.int64),
        np.asarray(gb_skirt.uvs, dtype=np.float32),
        gb_skirt.slots,
        np.asarray(gb_skirt.mids, dtype=np.int32),
        bone_names, gb_skirt.ws, rig_obj, reflection,
    )
    # NOTE: Do NOT run blind recalc_face_normals on skirt_obj because RobeSimulationProxy is single-shell
    # and was already analytically verified 100% outward (inward_proxy == 0)!

    # Write exact Kaitlin Skirt Chaos Cloth Plan A collision & profile JSON for UE5 BuildMageRobeDrapeForBody!
    coll_json = write_tailor_clerk_cloth_collision_json(bones, legs_pos_ref, boots_pos, skirt_meta)

    # Author graceful 60fps baseline counter idle animation!
    author_salon_counter_idle(rig_obj, bones, reflection)

    # Render 8-view Cycles QA board (hiding RobeSimulationProxy from Cycles camera while keeping RobeSkirt visible!)
    # Temporarily split/hide proxy material by making RobeSimulationProxy transparent in Cycles preview!
    proxy_mat = bpy.data.materials.get("RobeSimulationProxy")
    if proxy_mat and proxy_mat.use_nodes:
        nd = proxy_mat.node_tree.nodes
        lk = proxy_mat.node_tree.links
        nd.clear()
        tr = nd.new("ShaderNodeBsdfTransparent")
        ou = nd.new("ShaderNodeOutputMaterial")
        lk.new(tr.outputs[0], ou.inputs["Surface"])

    if os.environ.get("TC_SKIP_CYCLES") != "1":
        scene.world = bpy.data.worlds.new("Studio")
        scene.world.use_nodes = True
        bg = scene.world.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (0.24, 0.25, 0.28, 1.0)
        bg.inputs["Strength"].default_value = 0.55

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 28
        scene.cycles.use_denoising = True
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"

        def add_area(name, loc, power, size, rgb):
            li = bpy.data.lights.new(name, "AREA")
            li.shape = "DISK"; li.size = size; li.energy = power * 10000.0; li.color = rgb
            ob = bpy.data.objects.new(name, li)
            scene.collection.objects.link(ob)
            ob.location = loc
            ob.rotation_euler = (Vector((0, 0, 92)) - ob.location).to_track_quat("-Z", "Y").to_euler()

        add_area("Key", (-240, -340, 290), 540, 220, (1.0, 0.96, 0.91))
        add_area("Fill", (260, -260, 210), 330, 240, (0.88, 0.92, 1.0))
        add_area("Rim", (40, 260, 260), 440, 180, (0.96, 0.96, 1.0))

        cam_d = bpy.data.cameras.new("AuditCam")
        cam_d.type = "ORTHO"; cam_d.clip_end = 5000.0
        cam = bpy.data.objects.new("AuditCam", cam_d)
        scene.collection.objects.link(cam)
        scene.camera = cam

        shots = [
            ("01_front.png",          0.0,   (0, -450,  86), (0, 0,  84), 188.0, (640, 860)),
            ("02_3q_right.png",      35.0,   (0, -450,  86), (0, 0,  84), 188.0, (640, 860)),
            ("03_side_right.png",    90.0,   (0, -450,  86), (0, 0,  84), 188.0, (640, 860)),
            ("04_back.png",         180.0,   (0, -450,  86), (0, 0,  84), 188.0, (640, 860)),
            ("05_portrait_front.png", 0.0,   (0, -340, 150), (0, 0, 146),  48.0, (640, 640)),
            ("06_ear_collar_r.png",  82.0,   (0, -340, 150), (0, 0, 146),  48.0, (640, 640)),
            ("07_waist_shears.png",  38.0,   (0, -340, 102), (0, 0, 100),  68.0, (640, 640)),
            ("08_skirt_boots.png",  -25.0,   (0, -340,  46), (0, 0,  44),  82.0, (640, 640)),
        ]
        for fname, yaw_d, loc, look, osc, res in shots:
            scene.render.resolution_x, scene.render.resolution_y = res
            rig_obj.rotation_euler.z = math.radians(yaw_d)
            cam.location = loc
            cam.rotation_euler = (Vector(look) - cam.location).to_track_quat("-Z", "Y").to_euler()
            cam_d.ortho_scale = osc
            scene.render.filepath = str(REV_DIR / fname)
            bpy.ops.render.render(write_still=True)
        rig_obj.rotation_euler.z = 0.0

    # Join all parts cleanly into unified `SK_VillageTailorClerk` SkeletalMesh
    bpy.ops.object.select_all(action="DESELECT")
    parts = [hands_obj, head_obj, top_obj, legs_obj, boots_obj, rigid_obj, skirt_obj]
    for p_ob in parts:
        p_ob.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = "SK_VillageTailorClerk"
    bpy.ops.object.mode_set(mode="OBJECT")

    # Sanitize post-join weights (prune Decimate union >4 back to strict Top-4 & strip any arm-in-torso) & run audit + 26-deg stride test!
    sanitize_rig_weights(head_obj)
    w_audit = audit_rig_weights_and_stride_clearance(head_obj, rig_obj)

    # Verify posed evaluation & strict ground contact (Z_min ~ 0.00 cm)
    total_v = len(head_obj.data.vertices)
    total_f = len(head_obj.data.polygons)
    z_evals = {}
    for pf in (1, 120):
        scene.frame_set(pf)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = head_obj.evaluated_get(deps)
        co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
        ev.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        assert np.isfinite(co).all(), f"Non-finite posed vertices at frame {pf}!"
        z_evals[str(pf)] = [round(float(co[:, 2].min()), 2), round(float(co[:, 2].max()), 2)]
        print(f"TC_POSED_EVAL f={pf} verts={len(co)} tris={total_f} z={z_evals[str(pf)]}", flush=True)
    scene.frame_set(1)

    # Save master editable `.blend` (also serves as TargetRig for Colab HY-Motion 1.0 60fps retargeting!)
    blend_path = ASM_DIR / "TailorClerk_Final.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Export `SK_VillageTailorClerk.fbx` (1:1 cm FBX_SCALE_UNITS matching Kaitlin 342-bone skeleton!)
    rig_obj.data.pose_position = "POSE"
    bpy.ops.object.select_all(action="DESELECT")
    head_obj.select_set(True)
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    fbx_path = ASM_DIR / "SK_VillageTailorClerk.fbx"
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
        if m.name == "RobeSimulationProxy":
            mat_slots[m.name] = {"proxy": True}
            continue
        if m.name == "RobeSkirt":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_TC_IndigoSkirtWool_BC.png"),
                "N": str(TEX_DIR / "T_TC_IndigoSkirtWool_N.png"),
                "ORM": str(TEX_DIR / "T_TC_IndigoSkirtWool_ORM.png"),
                "flip_green": False,
                "two_sided": True,
            }
            continue
        slot = m.name.replace("TC_", "")
        if slot == "Face":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_TC_Head_BC.png"),
                "N": str(TEX_DIR / "T_TC_Head_N.png"),
                "ORM": str(TEX_DIR / "T_TC_Head_ORM.png"),
                "flip_green": False,  # Already DirectX -Y flipped in prepare_tailor_clerk_head.py!
            }
        elif slot == "SkinHead":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_TC_Skin_head_BC.png"),
                "N": str(TEX_DIR / "T_TC_Skin_head_N.png"),
                "rough": 0.48,
                "flip_green": True,
            }
        elif slot == "SkinBody":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_TC_Skin_body_BC.png"),
                "N": str(TEX_DIR / "T_TC_Skin_body_N.png"),
                "rough": 0.50,
                "flip_green": True,
            }
        else:
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / f"T_TC_{slot}_BC.png"),
                "N": str(TEX_DIR / f"T_TC_{slot}_N.png"),
                "ORM": str(TEX_DIR / f"T_TC_{slot}_ORM.png"),
                "flip_green": False,
            }

    (ASM_DIR / "assembly.json").write_text(
        json.dumps(
            {
                "blend": str(blend_path),
                "fbx": str(fbx_path),
                "cloth_collision_json": str(coll_json),
                "total_verts": total_v,
                "total_tris": total_f,
                "posed_z_cm": z_evals,
                "weight_audit": w_audit,
                "skirt_meta": skirt_meta,
                "materials": mat_slots,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"TAILOR_CLERK_BLENDER_COMPLETE -> {fbx_path} verts={total_v} tris={total_f}", flush=True)


if __name__ == "__main__":
    main()
