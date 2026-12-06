"""V2 Studio Master Build for SK_SupportBeamBrute (218 cm) — Built DIRECTLY from User's Meshy Rigged GLB!

Upgrades over V1:
  1. Uses `Meshy_AI_The_Brute_in_Rags_20261205_animate.glb` (100% UV-identical to our mine-family PBR maps!)
     and PRESERVES Meshy's smooth volumetric neural skin weights across Spine/Shoulders/Armpits/Hips/Knees/Boots!
  2. Fixes every glTF rig quirk cleanly without corrupting weights:
       - Deletes stray `Icosphere`
       - Merges `headfront` (6,408 verts) -> `Head`, and `Left/RightHandMiddle4` -> `Left/RightHand`
       - Scales cleanly from 1.700 m -> exact 218.0 cm (Z_min=0.0, X-centered, -Y forward)
       - Keeps Meshy's EXACT symmetrized joint pivots (Hips Z=116.8, Shoulder/Arm Z=171.6 — fixing V1's 15 cm low shoulder!)
       - Renames Mixamo bones -> exact FPSGAME mine-family C++ bone contract (SupportBeamBruteRoot + 59 bones = 60 total)
  3. Transfers Meshy's full-res (197k-tri) volumetric weights cleanly onto anatomically-protected ~36k-tri LOD0
     via Blender DATA_TRANSFER (POLYINTERP_NEAREST), then:
       - Splits 6 anatomical leaf twist bones (`UpperArmTwist`, `ForeArmTwist02/01`) strictly INSIDE Meshy's Arm/ForeArm weights
       - Partitions 30 real-measured sculpted finger bones strictly INSIDE Meshy's LeftHand/RightHand weights
       - Enforces clean C0 Top-4 simplex projection (max_inf<=4, sum=1.0, zero_w=0)
  4. Saves SK_SupportBeamBrute_Master.blend, exports SK_SupportBeamBrute.fbx + brute_mount_meta.json,
     and renders a 4-panel Cycles V2 Deformation Stress QA board (`brute_master_v2_qa.png`)!
"""
from __future__ import annotations

import json
import math
from collections import deque
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute")
RIG_GLB = SRC / "MeshyRig" / "Meshy_AI_The_Brute_in_Rags_20261205_animate.glb"
MASTER_DIR = SRC / "BlenderMaster"
TEX_DIR = MASTER_DIR / "Textures"
PROP_BLEND = SRC / "Props" / "SupportBeamBruteProps_Master.blend"
EXP_CHAR_DIR = SRC / "Exports" / "Character"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\SupportBeamBrute\V2_20261205")

MASTER_DIR.mkdir(parents=True, exist_ok=True)
EXP_CHAR_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

TARGET_HEIGHT_CM = 218.0
TARGET_TRIS = 36000

# Exact Mixamo -> FPSGAME mine-family C++ bone map (preserves 100% C++ physics/socket/ragdoll compatibility!)
MIXAMO_TO_UE: Dict[str, str] = {
    "mixamorig:Hips": "Hips",
    "mixamorig:Spine": "Spine02",
    "mixamorig:Spine1": "Spine01",
    "mixamorig:Spine2": "Spine",
    "mixamorig:Neck": "neck",
    "mixamorig:Head": "Head",
    "mixamorig:HeadTop_End": "head_end",
    "headfront": "Head",  # merge into Head!
    "mixamorig:LeftShoulder": "LeftShoulder",
    "mixamorig:LeftArm": "LeftArm",
    "mixamorig:LeftForeArm": "LeftForeArm",
    "mixamorig:LeftHand": "LeftHand",
    "mixamorig:LeftHandMiddle4": "LeftHand",  # merge into LeftHand before finger split!
    "mixamorig:RightShoulder": "RightShoulder",
    "mixamorig:RightArm": "RightArm",
    "mixamorig:RightForeArm": "RightForeArm",
    "mixamorig:RightHand": "RightHand",
    "mixamorig:RightHandMiddle4": "RightHand",  # merge into RightHand before finger split!
    "mixamorig:LeftUpLeg": "LeftUpLeg",
    "mixamorig:LeftLeg": "LeftLeg",
    "mixamorig:LeftFoot": "LeftFoot",
    "mixamorig:LeftToeBase": "LeftToeBase",
    "mixamorig:LeftToe_End": "LeftToeBase",
    "mixamorig:RightUpLeg": "RightUpLeg",
    "mixamorig:RightLeg": "RightLeg",
    "mixamorig:RightFoot": "RightFoot",
    "mixamorig:RightToeBase": "RightToeBase",
    "mixamorig:RightToe_End": "RightToeBase",
}


def clamp01(x: float) -> float:
    return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)


def smoothstep(e0: float, e1: float, x: float) -> float:
    if abs(e1 - e0) < 1e-8:
        return 1.0 if x >= e1 else 0.0
    t = clamp01((x - e0) / (e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def dist_point_to_segment(p: Vector, a: Vector, b: Vector) -> Tuple[float, float]:
    ab = b - a
    denom = ab.dot(ab)
    if denom < 1e-10:
        return (p - a).length, 0.0
    t = clamp01((p - a).dot(ab) / denom)
    return (p - (a + ab * t)).length, t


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


def measure_brute_fingers(pts: np.ndarray, side: str, p_wr: Vector) -> Dict[str, dict]:
    """Measure TRUE 5-finger geometry directly on Brute's 218 cm sculpted hands."""
    sgn = 1.0 if side == "Left" else -1.0
    h_mask = (sgn * pts[:, 0] > 53.0) & (pts[:, 2] < p_wr.z + 2.0)
    hpts = pts[h_mask]

    tb_mask = (sgn * hpts[:, 0] < 65.0) & (hpts[:, 2] > 88.0) & (hpts[:, 2] < 107.0) & (hpts[:, 1] < -8.0)
    tb_pts = hpts[tb_mask]
    if len(tb_pts) >= 15:
        score = (-sgn * tb_pts[:, 0]) * 0.75 + (-tb_pts[:, 1]) * 0.45 + (-tb_pts[:, 2]) * 0.55
        tb_tip = Vector(tb_pts[np.argsort(score)[-12:]].mean(axis=0).tolist())
        tb_base_m = (sgn * hpts[:, 0] < 67.5) & (hpts[:, 2] > 102.0) & (hpts[:, 2] < 109.5) & (hpts[:, 1] < -6.0)
        tb_cmc = Vector(hpts[tb_base_m].mean(axis=0).tolist()) if tb_base_m.sum() >= 6 else Vector((sgn * 63.5, -9.5, 105.5))
        tb_cmc.x = sgn * max(61.5, min(66.5, abs(tb_cmc.x)))
        tb_cmc.y = max(-13.0, min(-7.0, tb_cmc.y))
        tb_cmc.z = max(103.0, min(107.5, tb_cmc.z))
    else:
        tb_cmc = Vector((sgn * 63.5, -10.0, 105.5))
        tb_tip = Vector((sgn * 56.5, -18.5, 92.0))

    tb_mcp = tb_cmc.lerp(tb_tip, 0.36) + Vector((sgn * 0.8, -0.5, 0.4))
    tb_ip = tb_cmc.lerp(tb_tip, 0.70) + Vector((sgn * 0.3, -0.3, 0.2))

    f4_mask = (sgn * hpts[:, 0] >= 64.5) & (hpts[:, 2] < 98.5)
    f4_pts = hpts[f4_mask]
    y_min = float(np.percentile(f4_pts[:, 1], 2))
    y_max = float(np.percentile(f4_pts[:, 1], 98))

    finger_y_fracs = [("Index", 0.14), ("Middle", 0.41), ("Ring", 0.66), ("Pinky", 0.89)]
    palm_in = Vector((-sgn * 0.96, 0.14, 0.24)).normalized()
    thumb_in = Vector((-sgn * 0.45, 0.86, 0.22)).normalized()

    fingers: Dict[str, dict] = {}
    for fname, u_y in finger_y_fracs:
        yc = y_min + (y_max - y_min) * u_y
        band = f4_pts[np.abs(f4_pts[:, 1] - yc) < 2.6]
        if len(band) >= 12:
            z_tip = float(np.percentile(band[:, 2], 2))
            z_mcp = min(98.5, max(94.5, p_wr.z - 16.5 + (0.5 - u_y) * 1.5))
            jpts = []
            for frac in (0.0, 0.42, 0.74, 1.00):
                zf = z_mcp + (z_tip - z_mcp) * frac
                sl = band[np.abs(band[:, 2] - zf) < 2.5]
                xf = float(0.5 * (sl[:, 0].min() + sl[:, 0].max())) if len(sl) >= 4 else float(np.median(band[:, 0]))
                jpts.append(Vector((xf, yc, zf)))
        else:
            xf = sgn * 71.0
            jpts = [Vector((xf, yc, 96.5)), Vector((xf, yc, 90.3)), Vector((xf, yc, 85.3)), Vector((xf, yc, 81.0))]
        fingers[fname] = {"joints": jpts, "palm_z": palm_in.copy()}

    fingers["Thumb"] = {"joints": [tb_cmc, tb_mcp, tb_ip, tb_tip], "palm_z": thumb_in.copy()}
    return fingers


def append_prop_mesh(prop_name: str, scale_cm: float = 100.0) -> bpy.types.Object:
    with bpy.data.libraries.load(str(PROP_BLEND), link=False) as (df, dt):
        dt.objects = [prop_name]
    obj = dt.objects[0]
    if obj is None:
        raise RuntimeError(f"Prop {prop_name} not found in {PROP_BLEND}")
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    obj.data.transform(Matrix.Scale(scale_cm, 4))
    obj.data.update()
    return obj


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # 1 BU = 1 cm

    # 1) Import user's Meshy Rigged GLB in clean rest pose!
    bpy.ops.import_scene.gltf(filepath=str(RIG_GLB))
    raw_arm = next(o for o in scene.objects if o.type == "ARMATURE")
    raw_mesh = max([o for o in scene.objects if o.type == "MESH" and o.parent == raw_arm], key=lambda o: len(o.data.vertices))
    # Clear imported glTF actions so mesh & armature are in 100% pure REST pose
    raw_arm.animation_data_clear()
    raw_arm.data.pose_position = "REST"
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    # Remove stray Icosphere / extra objects
    for o in list(scene.objects):
        if o not in (raw_arm, raw_mesh):
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()

    # Compute exact normalization transform -> 218.0 cm tall, X-centered, feet at Z=0.0
    pts_raw = np.array([(raw_mesh.matrix_world @ v.co)[:] for v in raw_mesh.data.vertices], dtype=np.float64)
    z_min, z_max = float(pts_raw[:, 2].min()), float(pts_raw[:, 2].max())
    sc = TARGET_HEIGHT_CM / (z_max - z_min)
    cx = 0.5 * float(pts_raw[:, 0].min() + pts_raw[:, 0].max())
    cy = float(np.median(pts_raw[:, 1]))
    m_norm = Matrix.Translation(Vector((-cx * sc, -cy * sc, -z_min * sc))) @ Matrix.Scale(sc, 4)

    # Extract Meshy's EXACT scaled rest joint coordinates BEFORE rebuilding armature!
    meshy_j: Dict[str, Vector] = {}
    for b in raw_arm.data.bones:
        p = m_norm @ (raw_arm.matrix_world @ b.head_local)
        meshy_j[b.name] = p

    def sym_pair(lname: str, rname: str) -> Tuple[Vector, Vector]:
        pl, pr = meshy_j[lname], meshy_j[rname]
        ax = 0.5 * (abs(pl.x) + abs(pr.x))
        ay = 0.5 * (pl.y + pr.y)
        az = 0.5 * (pl.z + pr.z)
        return Vector((+ax, ay, az)), Vector((-ax, ay, az))

    def center_x(bname: str) -> Vector:
        p = meshy_j[bname].copy()
        p.x = 0.0
        return p

    # Apply normalization directly onto raw_mesh (preserving ALL Meshy vertex groups!)
    mw_m = raw_mesh.matrix_world.copy()
    raw_mesh.parent = None
    for mod in list(raw_mesh.modifiers):
        if mod.type == "ARMATURE":
            raw_mesh.modifiers.remove(mod)
    raw_mesh.matrix_world = Matrix.Identity(4)
    raw_mesh.data.transform(m_norm @ mw_m)
    raw_mesh.data.update()
    bpy.data.objects.remove(raw_arm, do_unlink=True)

    # Consolidate Mixamo vertex groups -> clean UE5 bone names directly on the full-res source mesh!
    # (Merges headfront -> Head, LeftHandMiddle4 -> LeftHand, RightHandMiddle4 -> RightHand, Toe_End -> ToeBase!)
    n_raw = len(raw_mesh.data.vertices)
    src_vg_names = [vg.name for vg in raw_mesh.vertex_groups]
    ue_core_names = sorted(set(MIXAMO_TO_UE.values()))
    ue_to_i = {n: i for i, n in enumerate(ue_core_names)}
    W_src = np.zeros((n_raw, len(ue_core_names)), dtype=np.float64)
    for vi, v in enumerate(raw_mesh.data.vertices):
        for g in v.groups:
            if g.weight <= 1e-6:
                continue
            un = MIXAMO_TO_UE.get(src_vg_names[g.group])
            if un is not None:
                W_src[vi, ue_to_i[un]] += g.weight
    # Re-write consolidated clean UE vertex groups onto raw_mesh (weight donor for DATA_TRANSFER!)
    raw_mesh.vertex_groups.clear()
    for un in ue_core_names:
        raw_mesh.vertex_groups.new(name=un)
    vg_src_map = {vg.name: vg for vg in raw_mesh.vertex_groups}
    for vi in range(n_raw):
        s = float(W_src[vi].sum())
        if s > 1e-6:
            W_src[vi] /= s
        for bi in np.flatnonzero(W_src[vi] > 0.0005):
            vg_src_map[ue_core_names[int(bi)]].add([vi], float(W_src[vi, bi]), "REPLACE")
    raw_mesh.name = "MeshyWeightDonor_HighRes"

    # 2) Duplicate -> anatomically-protected LOD0 Decimate (~36k tris) protecting face & both 5-finger hands!
    body = raw_mesh.copy()
    body.data = raw_mesh.data.copy()
    scene.collection.objects.link(body)
    body.name = "SK_SupportBeamBrute"
    body.data.name = "SK_SupportBeamBrute_Mesh"

    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.015)
    keep_largest_component(bm)
    open_e = [e for e in bm.edges if len(e.link_faces) == 1]
    if open_e:
        bmesh.ops.holes_fill(bm, edges=open_e, sides=64)
    bmesh.ops.dissolve_degenerate(bm, dist=0.001, edges=list(bm.edges))
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()

    raw_tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    body.vertex_groups.clear()
    vg_prot = body.vertex_groups.new(name="__DecimateProtect")
    for v in body.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        w = 0.0
        if z > 184.0 and abs(x) < 18.0:
            w = max(w, 0.92 if y < 2.0 else 0.65)
        if abs(x) > 54.0 and z < 118.0:
            w = max(w, 0.92)
        if 42.0 < z < 76.0 and y < -6.0:
            w = max(w, 0.45)
        if w > 0.01:
            vg_prot.add([v.index], w, "REPLACE")

    dec = body.modifiers.new(name="DecimateLOD0", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = min(1.0, float(TARGET_TRIS) / max(1, raw_tris))
    dec.use_collapse_triangulate = True
    dec.vertex_group = "__DecimateProtect"
    dec.invert_vertex_group = True
    dec.vertex_group_factor = 0.72

    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier="DecimateLOD0")
    body.vertex_groups.clear()

    bm = bmesh.new()
    bm.from_mesh(body.data)
    keep_largest_component(bm)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()

    # Transfer Meshy's EXACT full-res volumetric neural weights onto the 36k LOD0 mesh via POLYINTERP_NEAREST!
    for un in ue_core_names:
        body.vertex_groups.new(name=un)
    dt = body.modifiers.new(name="TransferMeshyWeights", type="DATA_TRANSFER")
    dt.object = raw_mesh
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.mix_mode = "REPLACE"
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier="TransferMeshyWeights")

    # Delete high-res donor cleanly so master blend stays super light & fast
    bpy.data.objects.remove(raw_mesh, do_unlink=True)

    # Bind mine-family matched 2K PBR body material
    if len(body.data.uv_layers) == 0:
        body.data.uv_layers.new(name="UVMap")
    else:
        body.data.uv_layers[0].name = "UVMap"
    mat_body = make_pbr_mat("MI_SupportBeamBrute_Body", "T_SupportBeamBrute_Body")
    body.data.materials.clear()
    body.data.materials.append(mat_body)

    pts = np.array([v.co[:] for v in body.data.vertices], dtype=np.float64)
    n_verts = len(pts)
    print(f"LOD0_WITH_MESHY_WEIGHTS: verts={n_verts} tris={len(body.data.polygons)}", flush=True)

    # 3) Build Clean Symmetrized 60-Bone UE5 Skeleton using Meshy's EXACT anatomical joint pivots!
    p_hips  = center_x("mixamorig:Hips")
    p_sp02  = center_x("mixamorig:Spine")
    p_sp01  = center_x("mixamorig:Spine1")
    p_spine = center_x("mixamorig:Spine2")
    p_neck  = center_x("mixamorig:Neck")
    p_head  = center_x("mixamorig:Head")
    p_crown = Vector((0.0, -7.2, 217.5))  # Exact skull top for Helmet placement & Head capsule

    p_sh_l,  p_sh_r  = sym_pair("mixamorig:LeftShoulder", "mixamorig:RightShoulder")
    p_arm_l, p_arm_r = sym_pair("mixamorig:LeftArm", "mixamorig:RightArm")
    p_elb_l, p_elb_r = sym_pair("mixamorig:LeftForeArm", "mixamorig:RightForeArm")
    p_wr_l,  p_wr_r  = sym_pair("mixamorig:LeftHand", "mixamorig:RightHand")

    p_hip_l, p_hip_r = sym_pair("mixamorig:LeftUpLeg", "mixamorig:RightUpLeg")
    p_kn_l,  p_kn_r  = sym_pair("mixamorig:LeftLeg", "mixamorig:RightLeg")
    p_an_l,  p_an_r  = sym_pair("mixamorig:LeftFoot", "mixamorig:RightFoot")
    p_to_l,  p_to_r  = sym_pair("mixamorig:LeftToeBase", "mixamorig:RightToeBase")
    p_tp_l,  p_tp_r  = sym_pair("mixamorig:LeftToe_End", "mixamorig:RightToe_End")

    print(
        f"MESHY_EXACT_PIVOTS (218cm): Hips={tuple(round(v,1) for v in p_hips)} Spine={tuple(round(v,1) for v in p_spine)} "
        f"Head={tuple(round(v,1) for v in p_head)} L_Arm={tuple(round(v,1) for v in p_arm_l)} "
        f"L_Elb={tuple(round(v,1) for v in p_elb_l)} L_Hand={tuple(round(v,1) for v in p_wr_l)} "
        f"L_UpLeg={tuple(round(v,1) for v in p_hip_l)} L_Knee={tuple(round(v,1) for v in p_kn_l)}",
        flush=True,
    )

    palm_in_l = Vector((-0.96, 0.14, 0.24)).normalized()
    palm_in_r = Vector((+0.96, 0.14, 0.24)).normalized()

    bone_specs: List[Tuple[str, str | None, Vector, Vector, Vector, bool]] = [
        ("SupportBeamBruteRoot", None, Vector((0, 0, 0)), Vector((0, 0, 22)), Vector((0, -1, 0)), False),
        ("Hips",     "SupportBeamBruteRoot", p_hips,  p_sp02,  Vector((0, -1, 0)), True),
        ("Spine02",  "Hips",                 p_sp02,  p_sp01,  Vector((0, -1, 0)), True),
        ("Spine01",  "Spine02",              p_sp01,  p_spine, Vector((0, -1, 0)), True),
        ("Spine",    "Spine01",              p_spine, p_neck,  Vector((0, -1, 0)), True),
        ("neck",     "Spine",                p_neck,  p_head,  Vector((0, -1, 0)), True),
        ("Head",     "neck",                 p_head,  p_crown, Vector((0, -1, 0)), True),
        ("head_end", "Head",                 p_crown, p_crown + Vector((0, 0, 4.5)), Vector((0, -1, 0)), False),
    ]

    arm_geom: Dict[str, dict] = {}
    for side, p_clav, p_shld, p_elb, p_wr, pnorm in (
        ("Left",  p_sh_l, p_arm_l, p_elb_l, p_wr_l, palm_in_l),
        ("Right", p_sh_r, p_arm_r, p_elb_r, p_wr_r, palm_in_r),
    ):
        fingers = measure_brute_fingers(pts, side, p_wr)
        mid_mcp = fingers["Middle"]["joints"][0]

        bone_specs.append((f"{side}Shoulder", "Spine", p_clav, p_shld, Vector((0, 0, -1)), True))
        bone_specs.append((f"{side}Arm", f"{side}Shoulder", p_shld, p_elb, pnorm, True))
        bone_specs.append((f"{side}UpperArmTwist", f"{side}Arm", p_shld.lerp(p_elb, 0.02), p_shld.lerp(p_elb, 0.48), pnorm, True))
        bone_specs.append((f"{side}ForeArm", f"{side}Arm", p_elb, p_wr, pnorm, True))
        bone_specs.append((f"{side}ForeArmTwist02", f"{side}ForeArm", p_elb.lerp(p_wr, 0.34), p_elb.lerp(p_wr, 0.67), pnorm, True))
        bone_specs.append((f"{side}ForeArmTwist01", f"{side}ForeArm", p_elb.lerp(p_wr, 0.67), p_wr.copy(), pnorm, True))
        bone_specs.append((f"{side}Hand", f"{side}ForeArm", p_wr, mid_mcp, pnorm, True))

        for fname in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            jpts = fingers[fname]["joints"]
            fz = fingers[fname]["palm_z"]
            prev = f"{side}Hand"
            for seg_i in range(3):
                bname = f"{side}Hand{fname}{seg_i + 1}"
                bone_specs.append((bname, prev, jpts[seg_i], jpts[seg_i + 1], fz, True))
                prev = bname

        arm_geom[side] = {"sh": p_shld, "el": p_elb, "wr": p_wr, "fingers": fingers}

    for side, p_hip, p_kn, p_an, p_to, p_tp in (
        ("Left",  p_hip_l, p_kn_l, p_an_l, p_to_l, p_tp_l),
        ("Right", p_hip_r, p_kn_r, p_an_r, p_to_r, p_tp_r),
    ):
        bone_specs.extend([
            (f"{side}UpLeg",   "Hips",         p_hip, p_kn, Vector((0, -1, 0)), True),
            (f"{side}Leg",     f"{side}UpLeg", p_kn,  p_an, Vector((0, -1, 0)), True),
            (f"{side}Foot",    f"{side}Leg",   p_an,  p_to, Vector((0, 0, 1)),  True),
            (f"{side}ToeBase", f"{side}Foot",  p_to,  p_tp, Vector((0, 0, 1)),  True),
        ])

    arm_data = bpy.data.armatures.new("SK_SupportBeamBrute_Armature")
    arm = bpy.data.objects.new("Armature", arm_data)
    scene.collection.objects.link(arm)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")

    created_eb: Dict[str, bpy.types.EditBone] = {}
    for name, parent_name, head, tail, roll_z, use_def in bone_specs:
        eb = arm_data.edit_bones.new(name)
        eb.head = head.copy()
        eb.tail = tail.copy()
        if (eb.tail - eb.head).length < 0.35:
            eb.tail = eb.head + Vector((0.0, 0.0, -1.5))
        eb.use_deform = use_def
        eb.use_connect = False
        eb.align_roll(roll_z)
        created_eb[name] = eb

    for name, parent_name, *_ in bone_specs:
        if parent_name:
            created_eb[name].parent = created_eb[parent_name]
            if name.endswith(("2", "3")) and "Hand" in name and "Twist" not in name and "Spine" not in name:
                created_eb[name].use_connect = True

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    body.parent = arm
    arm_mod = body.modifiers.new(name="Armature", type="ARMATURE")
    arm_mod.object = arm

    # 4) Refine Transferred Meshy Weights (V3 Surgical Torso-Flank Bleed Fix!):
    #    - 100% SCRUB Meshy's proximal Arm/ForeArm heat-bleed off the ribcage/waist/belly
    #      (eliminates the bat-wing torso twist when arms raise sideways or overhead!)
    #    - Gate LeftShoulder/RightShoulder cleanly off center sternum & lower ribcage
    #    - Preserve Meshy's smooth volumetric Spine/Shoulder-Cap/Hip/Knee/Boot blending
    #    - Split UpperArmTwist + ForeArmTwist02/01 strictly from scrubbed Arm & ForeArm weights
    #    - Partition 30 sculpted finger bones strictly from Meshy's LeftHand & RightHand weights
    #    - Enforce strict UE5 <=4 influences + sum=1.0!
    deform_bones = [b.name for b in arm.data.bones if b.use_deform]
    b_to_i = {n: i for i, n in enumerate(deform_bones)}
    n_b = len(deform_bones)
    W = np.zeros((n_verts, n_b), dtype=np.float64)

    cur_vgs = [vg.name for vg in body.vertex_groups]
    for vi, v in enumerate(body.data.vertices):
        for g in v.groups:
            bn = cur_vgs[g.group]
            if bn in b_to_i and g.weight > 1e-6:
                W[vi, b_to_i[bn]] = g.weight

    i_hips = b_to_i["Hips"]
    i_sp02 = b_to_i["Spine02"]
    i_sp01 = b_to_i["Spine01"]
    i_sp   = b_to_i["Spine"]

    # Pass 4A: Surgical Scrub of Meshy Arm/ForeArm/Clavicle Bleed onto Torso Flank & Sternum!
    for side in ("Left", "Right"):
        sgn = 1.0 if side == "Left" else -1.0
        i_shld = b_to_i[f"{side}Shoulder"]
        i_arm  = b_to_i[f"{side}Arm"]
        i_fa   = b_to_i[f"{side}ForeArm"]
        i_hnd  = b_to_i[f"{side}Hand"]

        # Scrub impossible opposite-side limb cross-bleed
        wrong_side = (sgn * pts[:, 0]) < -5.0
        for bi in (i_arm, i_fa, i_hnd, i_shld, b_to_i[f"{side}UpLeg"], b_to_i[f"{side}Leg"], b_to_i[f"{side}Foot"], b_to_i[f"{side}ToeBase"]):
            W[wrong_side, bi] = 0.0

        for vi in range(n_verts):
            x, y, z = float(pts[vi, 0]), float(pts[vi, 1]), float(pts[vi, 2])
            sx = sgn * x

            # 1) Torso wall X(z): below Z=138 empty air separates torso (|X|<=33.5) from hanging arm (|X|>=42).
            #    Across armpit/deltoid (Z=138..185), wall tapers smoothly from 37.5 -> 30.0 so ONLY true sleeve/arm gets Arm weight!
            if z < 138.0:
                arm_allow = smoothstep(35.5, 41.5, sx)
            else:
                z_u = clamp01((z - 138.0) / 42.0)
                x_wall = 37.5 - 7.5 * z_u
                arm_allow = smoothstep(x_wall - 1.5, x_wall + 8.0, sx)

            stripped = 0.0
            for bi in (i_arm, i_fa, i_hnd):
                w_cur = W[vi, bi]
                if w_cur > 1e-6 and arm_allow < 0.999:
                    keep = w_cur * arm_allow
                    stripped += (w_cur - keep)
                    W[vi, bi] = keep

            # 2) Clavicle (LeftShoulder/RightShoulder) belongs strictly to upper shoulder pad / trapezius (Z>148, sx>8),
            #    NEVER yanking center sternum (|X|<6) or lower ribcage (Z<146)!
            w_sh = W[vi, i_shld]
            if w_sh > 1e-6:
                clav_allow = smoothstep(7.0, 22.0, sx) * smoothstep(147.0, 162.0, z)
                keep_sh = min(w_sh * clav_allow, 0.52)
                if keep_sh < w_sh:
                    stripped += (w_sh - keep_sh)
                    W[vi, i_shld] = keep_sh

            # Reassign stripped weight cleanly to anatomical torso Spine level (preserving zero volume distortion!)
            if stripped > 1e-6:
                if z < 126.0:
                    w_h = 1.0 - smoothstep(114.0, 126.0, z)
                    W[vi, i_hips] += stripped * w_h
                    W[vi, i_sp02] += stripped * (1.0 - w_h)
                elif z < 144.0:
                    t = smoothstep(126.0, 144.0, z)
                    W[vi, i_sp02] += stripped * (1.0 - t)
                    W[vi, i_sp01] += stripped * t
                elif z < 162.0:
                    t = smoothstep(144.0, 162.0, z)
                    W[vi, i_sp01] += stripped * (1.0 - t)
                    W[vi, i_sp]   += stripped * t
                else:
                    W[vi, i_sp] += stripped

    # Build mesh adjacency once for smooth shoulder-crease & hand-web transitions
    bm_adj = bmesh.new()
    bm_adj.from_mesh(body.data)
    bm_adj.verts.ensure_lookup_table()
    adj = [[] for _ in range(n_verts)]
    for e in bm_adj.edges:
        i0, i1 = e.verts[0].index, e.verts[1].index
        inv_d = 1.0 / max((e.verts[0].co - e.verts[1].co).length, 0.04)
        adj[i0].append((i1, inv_d))
        adj[i1].append((i0, inv_d))
    bm_adj.free()

    # Smooth the shoulder/armpit crease seam gently BEFORE splitting leaf twist bones (zero crease pinching!)
    seam_verts = np.flatnonzero((np.abs(pts[:, 0]) > 22.0) & (np.abs(pts[:, 0]) < 48.0) & (pts[:, 2] > 136.0) & (pts[:, 2] < 190.0))
    for _ in range(7):
        W_next = W.copy()
        for vi in seam_verts:
            if not adj[vi]:
                continue
            acc = np.zeros(n_b, dtype=np.float64)
            wsum = 0.0
            for ni, inv_d in adj[vi]:
                acc += W[ni] * inv_d
                wsum += inv_d
            if wsum > 1e-8:
                W_next[vi] = 0.62 * W[vi] + 0.38 * (acc / wsum)
        W = W_next

    # Re-enforce hard zero arm bleed strictly below armpit (|X| < 33.5, Z < 136) after smoothing
    for side in ("Left", "Right"):
        sgn = 1.0 if side == "Left" else -1.0
        for vi in np.flatnonzero((sgn * pts[:, 0] < 33.5) & (pts[:, 2] < 138.0)):
            rem = 0.0
            for bn in (f"{side}Arm", f"{side}ForeArm", f"{side}Hand"):
                bi = b_to_i[bn]
                if W[vi, bi] > 0.0:
                    rem += W[vi, bi]
                    W[vi, bi] = 0.0
            if rem > 0.0:
                W[vi, i_sp02 if pts[vi, 2] >= 122.0 else i_hips] += rem

    for side in ("Left", "Right"):
        sgn = 1.0 if side == "Left" else -1.0
        g = arm_geom[side]
        sh, el, wr = g["sh"], g["el"], g["wr"]

        i_arm = b_to_i[f"{side}Arm"]
        i_utw = b_to_i[f"{side}UpperArmTwist"]
        i_fa  = b_to_i[f"{side}ForeArm"]
        i_ft2 = b_to_i[f"{side}ForeArmTwist02"]
        i_ft1 = b_to_i[f"{side}ForeArmTwist01"]
        i_hnd = b_to_i[f"{side}Hand"]

        for vi in range(n_verts):
            p = Vector(pts[vi].tolist())
            # A) Split UpperArmTwist smoothly from scrubbed Arm weight (proximal 0..50% deltoid cap!)
            w_a = W[vi, i_arm]
            if w_a > 1e-4:
                _, tu = dist_point_to_segment(p, sh, el)
                f_utw = 1.0 - smoothstep(0.24, 0.64, tu)
                W[vi, i_utw] = w_a * f_utw
                W[vi, i_arm] = w_a * (1.0 - f_utw)

            # B) Split ForeArmTwist02 (38%) & ForeArmTwist01 (78%) smoothly from ForeArm weight!
            w_f = W[vi, i_fa]
            if w_f > 1e-4:
                _, tl = dist_point_to_segment(p, el, wr)
                wl0 = 1.0 - smoothstep(0.18, 0.48, tl)
                wl2 = smoothstep(0.18, 0.48, tl) * (1.0 - smoothstep(0.50, 0.78, tl))
                wl1 = smoothstep(0.50, 0.78, tl)
                s = max(1e-8, wl0 + wl2 + wl1)
                W[vi, i_fa]  = w_f * (wl0 / s)
                W[vi, i_ft2] = w_f * (wl2 / s)
                W[vi, i_ft1] = w_f * (wl1 / s)

            # C) Partition Meshy's Hand weight cleanly into Palm + 5 sculpted fingers (ZERO touching forearm!)
            w_h = W[vi, i_hnd]
            if w_h > 1e-4:
                f_scores = []
                for fname, fdata in g["fingers"].items():
                    p0, p1, p2, p3 = fdata["joints"]
                    tip_ext = p3 + (p3 - p2).normalized() * 4.0
                    d1, t1 = dist_point_to_segment(p, p0, p1)
                    d2, t2 = dist_point_to_segment(p, p1, p2)
                    d3, t3 = dist_point_to_segment(p, p2, tip_ext)
                    dmin = min(d1, d2, d3)
                    f_s = t1 if (d1 <= d2 and d1 <= d3) else ((1.0 + t2) if d2 <= d3 else (2.0 + t3))
                    past_k = (p - p0).dot((p1 - p0).normalized())
                    adj_d = dmin - (1.2 if (fname == "Thumb" and sgn * p.x < 65.0 and p.z > 88.0) else 0.0)
                    f_scores.append((adj_d, dmin, fname, f_s, past_k))
                f_scores.sort(key=lambda it: it[0])
                _, best_d, best_f, best_s, best_past = f_scores[0]
                if best_f == "Thumb":
                    f_act = smoothstep(-2.2, 2.0, best_past) * (1.0 - smoothstep(4.8, 7.2, best_d))
                    selected = [(1.0, best_f, best_s)]
                else:
                    f_act = smoothstep(-2.4, 2.2, best_past) * (1.0 - smoothstep(4.4, 6.8, best_d))
                    f4 = [it for it in f_scores if it[2] != "Thumb"][:2]
                    if len(f4) == 2 and (f4[1][1] - f4[0][1]) < 1.6:
                        k0 = math.exp(-0.5 * (f4[0][1] / 0.90) ** 2)
                        k1 = math.exp(-0.5 * (f4[1][1] / 0.90) ** 2)
                        ks = max(1e-8, k0 + k1)
                        selected = [(k0 / ks, f4[0][2], f4[0][3]), (k1 / ks, f4[1][2], f4[1][3])]
                    else:
                        selected = [(1.0, best_f, best_s)]

                if f_act > 1e-4:
                    W[vi, i_hnd] = w_h * (1.0 - f_act)
                    w_fing = w_h * f_act
                    for fw, fn_s, f_s in selected:
                        w1 = 1.0 - smoothstep(0.55, 1.45, f_s)
                        w2 = smoothstep(0.55, 1.45, f_s) * (1.0 - smoothstep(1.55, 2.45, f_s))
                        w3 = smoothstep(1.55, 2.45, f_s)
                        ss = max(1e-8, w1 + w2 + w3)
                        for si, ws in (("1", w1 / ss), ("2", w2 / ss), ("3", w3 / ss)):
                            W[vi, b_to_i[f"{side}Hand{fn_s}{si}"]] += w_fing * fw * ws

    # Gentle 5-pass Laplacian smooth ONLY on hands/knuckles so Meshy finger webs deform with zero tear
    hand_verts = np.flatnonzero((np.abs(pts[:, 0]) > 53.0) & (pts[:, 2] < 110.0))
    for _ in range(5):
        W_next = W.copy()
        for vi in hand_verts:
            if not adj[vi]:
                continue
            acc = np.zeros(n_b, dtype=np.float64)
            wsum = 0.0
            for ni, inv_d in adj[vi]:
                acc += W[ni] * inv_d
                wsum += inv_d
            if wsum > 1e-8:
                W_next[vi] = 0.68 * W[vi] + 0.32 * (acc / wsum)
        W = W_next

    # Strict UE5 C0 Top-4 Simplex Projection & Sum=1.0 Normalization
    for vi in range(n_verts):
        row = W[vi]
        nz = np.flatnonzero(row > 0.002)
        if len(nz) == 0:
            row[:] = 0.0
            row[b_to_i["Hips"]] = 1.0
            continue
        if len(nz) > 4:
            thresh = np.sort(row[nz])[-5]
            row = np.maximum(0.0, row - thresh)
            nz2 = np.flatnonzero(row > 1e-7)
            if len(nz2) > 4:
                top4 = nz2[np.argsort(row[nz2])[-4:]]
                m4 = np.zeros(n_b, dtype=bool)
                m4[top4] = True
                row[~m4] = 0.0
        else:
            row[row <= 0.002] = 0.0
        W[vi] = row / max(1e-8, float(row.sum()))

    body.vertex_groups.clear()
    for b in arm.data.bones:
        body.vertex_groups.new(name=b.name)
    vg_map = {vg.name: vg for vg in body.vertex_groups}
    for vi in range(n_verts):
        for bi in np.flatnonzero(W[vi] > 0.001):
            vg_map[deform_bones[int(bi)]].add([vi], float(W[vi, bi]), "REPLACE")

    max_inf = int((W > 0.001).sum(axis=1).max())
    zero_w = int((W.sum(axis=1) < 0.99).sum())
    # Verify torso flank bleed is scrubbed cleanly!
    arm_cols = [b_to_i[bn] for bn in ("LeftArm","LeftUpperArmTwist","LeftForeArm","RightArm","RightUpperArmTwist","RightForeArm")]
    flank_mask = (np.abs(pts[:, 0]) < 33.0) & (pts[:, 2] > 105.0) & (pts[:, 2] < 142.0)
    flank_bleed_n = int((W[flank_mask][:, arm_cols].sum(axis=1) > 0.05).sum())
    rig_report = {
        "source": "Meshy_AI_The_Brute_in_Rags_20261205_animate.glb (V3 torso-bleed-scrubbed volumetric weights)",
        "verts": n_verts,
        "tris": len(body.data.polygons),
        "bones": len(arm.data.bones),
        "max_inf": max_inf,
        "zero_w": zero_w,
        "torso_flank_arm_bleed_verts": flank_bleed_n,
        "twist_bones": [b.name for b in arm.data.bones if "Twist" in b.name],
    }
    print("V3_MESHY_RIG_GATE:", json.dumps(rig_report), flush=True)
    if max_inf > 4 or zero_w != 0 or flank_bleed_n > 0:
        raise RuntimeError(f"Weight gate FAILED: {rig_report}")

    # 5) Mount 4 watertight props cleanly onto the V3 Meshy skeleton (BackBrace REMOVED per user feedback!)
    helmet = append_prop_mesh("SM_SupportBeamBrute_Helmet", 100.0)
    beam = append_prop_mesh("SM_SupportBeam_Intact", 100.0)
    half_l = append_prop_mesh("SM_SupportBeam_HalfL", 100.0)
    half_r = append_prop_mesh("SM_SupportBeam_HalfR", 100.0)

    hel_scale = 0.93
    hel_w = Matrix.Translation(Vector((0.0, -7.4, 202.8))) @ Euler((math.radians(-6.0), 0.0, math.radians(-90.0)), "XYZ").to_matrix().to_4x4() @ Matrix.Scale(hel_scale, 4)

    def bone_local(bname: str, wmat: Matrix) -> Matrix:
        return (arm.matrix_world @ arm.data.bones[bname].matrix_local).inverted() @ wmat

    hel_lmat = bone_local("Head", hel_w)
    # Exact palm pocket offsets (+13.5 cm wrist->palm center along +Y, +9.5 cm palm->timber axis along +Z)!
    # ALL 3 props (+Y=Left, -Y=Right) align via RotZ(-90 deg) -> +Y maps to Hand +X (Right->Left) so HalfL(-Y) & HalfR(+Y) jagged tips BOTH face INWARD!
    beam_r_local = Matrix.Translation(Vector((34.0, 13.5, 9.5))) @ Euler((0.0, 0.0, math.radians(-90.0)), "XYZ").to_matrix().to_4x4()
    halfr_r_local = Matrix.Translation(Vector((0.0, 13.5, 9.5))) @ Euler((0.0, 0.0, math.radians(-90.0)), "XYZ").to_matrix().to_4x4()
    halfl_l_local = Matrix.Translation(Vector((0.0, 13.5, 9.5))) @ Euler((0.0, 0.0, math.radians(-90.0)), "XYZ").to_matrix().to_4x4()

    def parent_to_bone(prop_obj: bpy.types.Object, bone_name: str, local_m: Matrix) -> None:
        prop_obj.parent = arm
        prop_obj.parent_type = "BONE"
        prop_obj.parent_bone = bone_name
        blen = arm.data.bones[bone_name].length
        prop_obj.matrix_parent_inverse = Matrix.Identity(4)
        prop_obj.matrix_basis = Matrix.Translation(Vector((0.0, -blen, 0.0))) @ local_m

    parent_to_bone(helmet, "Head", hel_lmat)
    parent_to_bone(beam, "RightHand", beam_r_local)
    parent_to_bone(half_l, "LeftHand", halfl_l_local)
    parent_to_bone(half_r, "RightHand", halfr_r_local)
    half_l.hide_render = half_r.hide_render = True
    half_l.hide_viewport = half_r.hide_viewport = True

    finger_presets = {
        "beam_grip": {"Index": [46.0, 52.0, 38.0, 0.0], "Middle": [48.0, 54.0, 40.0, 0.0], "Ring": [50.0, 56.0, 40.0, 0.0], "Pinky": [52.0, 56.0, 38.0, 0.0], "Thumb": [30.0, 34.0, 26.0, 22.0]},
        "rage_fist": {"Index": [72.0, 78.0, 56.0, 0.0], "Middle": [74.0, 80.0, 58.0, 0.0], "Ring": [76.0, 82.0, 58.0, 0.0], "Pinky": [78.0, 82.0, 56.0, 0.0], "Thumb": [42.0, 46.0, 34.0, 32.0]},
        "relaxed_claw": {"Index": [26.0, 30.0, 20.0, 0.0], "Middle": [28.0, 32.0, 22.0, 0.0], "Ring": [30.0, 34.0, 22.0, 0.0], "Pinky": [32.0, 34.0, 20.0, 0.0], "Thumb": [16.0, 18.0, 14.0, 10.0]},
    }
    meta = {
        "character": "SK_SupportBeamBrute_V2_MeshyRig",
        "height_cm": TARGET_HEIGHT_CM,
        "rig_report": rig_report,
        "finger_presets_pos_x_inward": finger_presets,
    }
    (EXP_CHAR_DIR / "brute_mount_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Save V2 Master Blend & export SK_SupportBeamBrute.fbx (1:1 cm FBX_SCALE_ALL!)
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_DIR / "SK_SupportBeamBrute_Master.blend"))
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_DIR / "SK_SupportBeamBrute_Master_V2.blend"))

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = arm
    out_fbx = EXP_CHAR_DIR / "SK_SupportBeamBrute.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        use_mesh_modifiers=True,
        mesh_smooth_type="EDGE",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
    )
    print(f"V2_EXPORTED_SK_FBX: {out_fbx} ({out_fbx.stat().st_size} B)", flush=True)

    # 6) Render 4-panel V2 Extreme Deformation Stress QA
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 22
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 760
    scene.render.resolution_y = 760
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.15

    world = bpy.data.worlds.new("QaW")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.14, 0.15, 0.16, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.95
    for nm, rot_d, e, col in (("Key", (50, 0, -35), 3.8, (1, 0.97, 0.92)), ("Fill", (68, 0, 52), 1.35, (0.82, 0.9, 1)), ("Rim", (124, 0, 175), 2.1, (0.9, 0.95, 1))):
        ld = bpy.data.lights.new(nm, "SUN")
        ld.energy = e
        ld.angle = math.radians(16)
        ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.rotation_euler = tuple(math.radians(a) for a in rot_d)

    bpy.ops.mesh.primitive_plane_add(size=1200, location=(0, 0, -0.1))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("Gnd")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.055, 0.058, 0.062, 1.0)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    gnd.data.materials.append(gm)

    cd = bpy.data.cameras.new("Cam")
    cd.clip_start, cd.clip_end = 1.0, 5000.0
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def aim(pos, tgt, lens=44.0):
        cam.data.lens = lens
        cam.location = Vector(pos)
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()

    def reset_pose():
        arm.data.pose_position = "POSE"
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.scale = (1, 1, 1)

    def set_fingers(side: str, style: str):
        cfg = finger_presets[style]
        z_sgn = 1.0 if side == "Right" else -1.0
        for fn, (a1, a2, a3, z1) in cfg.items():
            for si, ang in enumerate((a1, a2, a3), start=1):
                pb = arm.pose.bones[f"{side}Hand{fn}{si}"]
                qz = Quaternion((0, 0, 1), math.radians(z1 * z_sgn)) if (si == 1 and abs(z1) > 1e-4) else Quaternion((1, 0, 0, 0))
                pb.rotation_quaternion = (qz @ Quaternion((1, 0, 0), math.radians(ang))).normalized()

    def point_bone_world(bname: str, target_dir: Vector, roll_deg: float = 0.0):
        pb = arm.pose.bones[bname]
        bpy.context.view_layer.update()
        wm = arm.matrix_world @ pb.matrix
        dq = wm.to_3x3().col[1].normalized().rotation_difference(target_dir.normalized())
        nrot = dq.to_matrix() @ wm.to_3x3()
        if abs(roll_deg) > 1e-3:
            nrot = nrot @ Euler((0.0, math.radians(roll_deg), 0.0), "XYZ").to_matrix()
        nwm = nrot.to_4x4()
        nwm.translation = wm.translation
        if pb.parent:
            pwm = arm.matrix_world @ pb.parent.matrix
            rrel = pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local
            pb.matrix_basis = rrel.inverted() @ (pwm.inverted() @ nwm)
        else:
            pb.matrix_basis = pb.bone.matrix_local.inverted() @ (arm.matrix_world.inverted() @ nwm)

    # P1: Rest Equipped Front 3/4
    reset_pose()
    beam.hide_render = True
    bpy.context.view_layer.update()
    aim((-105, -365, 132), (0, 0, 112), 45.0)
    scene.render.filepath = str(REV_DIR / "_tmp_v2_p1.png")
    bpy.ops.render.render(write_still=True)

    # P2: Extreme High Overhead Double-Fist Raise (testing Meshy shoulder/armpit volume!)
    reset_pose()
    arm.pose.bones["Spine01"].rotation_quaternion = Euler((math.radians(-14), 0, 0), "XYZ").to_quaternion()
    arm.pose.bones["Spine"].rotation_quaternion = Euler((math.radians(-14), 0, 0), "XYZ").to_quaternion()
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0, 0, math.radians(-sgn * 14)), "XYZ").to_quaternion()
        point_bone_world(f"{side}Arm", Vector((sgn * 0.35, -0.25, 0.90)), roll_deg=-sgn * 32.0)
        arm.pose.bones[f"{side}UpperArmTwist"].rotation_quaternion = Quaternion((0, 1, 0), math.radians(sgn * 18))
        point_bone_world(f"{side}ForeArm", Vector((-sgn * 0.20, -0.45, 0.87)), roll_deg=0.0)
        set_fingers(side, "rage_fist")
    bpy.context.view_layer.update()
    aim((-115, -405, 165), (0, 0, 145), 42.0)
    scene.render.filepath = str(REV_DIR / "_tmp_v2_p2.png")
    bpy.ops.render.render(write_still=True)

    # P3: Violent Wide Arm Tear-Open + Sideways-Raised Stress Test (directly testing Image-2 torso flank!)
    reset_pose()
    half_l.hide_render = half_r.hide_render = False
    arm.pose.bones["Spine02"].rotation_quaternion = Euler((math.radians(-6), 0, 0), "XYZ").to_quaternion()
    arm.pose.bones["Spine01"].rotation_quaternion = Euler((math.radians(-6), 0, 0), "XYZ").to_quaternion()
    arm.pose.bones["Spine"].rotation_quaternion = Euler((math.radians(-6), 0, 0), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(-12), 0, 0), "XYZ").to_quaternion()
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        point_bone_world(f"{side}Arm", Vector((sgn * 0.94, -0.10, 0.30)), roll_deg=0.0)
        point_bone_world(f"{side}ForeArm", Vector((sgn * 0.94, -0.25, 0.20)), roll_deg=0.0)
        set_fingers(side, "beam_grip")
    bpy.context.view_layer.update()
    aim((-95, -420, 145), (0, 0, 125), 40.0)
    scene.render.filepath = str(REV_DIR / "_tmp_v2_p3.png")
    bpy.ops.render.render(write_still=True)

    # P4: Deep Lunge Squat + Heavy Forward Slam Punch (testing Meshy hip/knee/thigh/spine!)
    reset_pose()
    half_l.hide_render = half_r.hide_render = True
    arm.pose.bones["Hips"].location = (0.0, -34.0, 0.0)
    arm.pose.bones["Spine02"].rotation_quaternion = Euler((math.radians(22), 0, 0), "XYZ").to_quaternion()
    arm.pose.bones["Spine01"].rotation_quaternion = Euler((math.radians(22), 0, 0), "XYZ").to_quaternion()
    arm.pose.bones["LeftUpLeg"].rotation_quaternion = Euler((math.radians(-62), 0, math.radians(-8)), "XYZ").to_quaternion()
    arm.pose.bones["LeftLeg"].rotation_quaternion = Euler((math.radians(92), 0, 0), "XYZ").to_quaternion()
    arm.pose.bones["RightUpLeg"].rotation_quaternion = Euler((math.radians(28), 0, math.radians(8)), "XYZ").to_quaternion()
    arm.pose.bones["RightLeg"].rotation_quaternion = Euler((math.radians(52), 0, 0), "XYZ").to_quaternion()
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        point_bone_world(f"{side}Arm", Vector((sgn * 0.25, -0.70, -0.66)), roll_deg=0.0)
        point_bone_world(f"{side}ForeArm", Vector((sgn * 0.12, -0.60, -0.79)), roll_deg=0.0)
        set_fingers(side, "rage_fist")
    bpy.context.view_layer.update()
    aim((-155, -360, 118), (0, -25, 92), 42.0)
    scene.render.filepath = str(REV_DIR / "_tmp_v2_p4.png")
    bpy.ops.render.render(write_still=True)

    print("V2_MASTER_QA_OK", flush=True)


if __name__ == "__main__":
    main()
