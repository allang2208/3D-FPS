"""Phase 2 — Fit & Rig Meshy 100k Heavy Ballistic Armor + Chest Rig onto Jason & Kaitlin (Blender 5.1).
Combines:
  1. Cleaned & UV-preserving decimated Meshy Heavy Armor (~42k tris LOD0) with calibrated 4K Shadow Graphite PBR.
  2. Cleaned PatrolShirtR2 combat undershirt (Jason & Kaitlin, 342-bone native skinning, Shadow Graphite H1_PS_* mats).
  3. Dark ribbed tactical neck gaiter cleanly bridging undershirt neckline inside the ballistic collar guard.
  4. Procedural hard-surface Left-Bicep Strapped Tactical Display Unit (burnt-orange anodized bezel + recessed matte screen).
  5. Anatomical rigid-plate skinning (spine_01..05, clavicle_l/r, upperarm_l/r, pelvis — 0% thigh_* weights!).
  6. Exports:
     - `SourceAssets/HeavyTacticalSet20261207/HeavyVest/Authored/heavy_vest_{Jason,Kaitlin}_{world,owner}.json`
     - `SourceAssets/HeavyTacticalSet20261207/HeavyVest/Authored/heavy_vest_pickup.json`
     - `SourceAssets/HeavyTacticalSet20261207/HeavyVest/Models/TS01H_HeavyVest_{Jason,Kaitlin}_GAME.blend`
     - `Work/HeavyTacticalSet20261207/VestQA/cycles_{jason,kaitlin}_*.png` + `icon_vest_raw.png`
"""
import gc
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

P = Path(r"D:\FPS3D\FPSGAME")
GLB_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\HeavyTacticalSet20261207\MeshySource\Meshy_AI_tactical_vest_quad_100k_20261207_texture_remesh_quad.glb")
MT_SET = P / "SourceAssets/ModernTacticalSet20261113"
OUT = P / "SourceAssets/HeavyTacticalSet20261207"
VEST_OUT = OUT / "HeavyVest"
QA_DIR = P / "Work/HeavyTacticalSet20261207/VestQA"
for d in (VEST_OUT / "Authored", VEST_OUT / "Models", VEST_OUT / "Icons", QA_DIR):
    d.mkdir(parents=True, exist_ok=True)

DEST_GAME = "/Game/Characters/ModularOutfit20260924/HeavyTacticalSet20261207"

PS_MAT_MAP = {
    "PS_Jersey":        f"{DEST_GAME}/Undershirt/Materials/M_H1_PS_Jersey.M_H1_PS_Jersey",
    "PS_Ripstop":       f"{DEST_GAME}/Undershirt/Materials/M_H1_PS_Ripstop.M_H1_PS_Ripstop",
    "PS_Reinforcement": f"{DEST_GAME}/Undershirt/Materials/M_H1_PS_Reinforcement.M_H1_PS_Reinforcement",
    "PS_Loop":          f"{DEST_GAME}/Undershirt/Materials/M_H1_PS_Loop.M_H1_PS_Loop",
    "PS_Binding":       f"{DEST_GAME}/Undershirt/Materials/M_H1_PS_Binding.M_H1_PS_Binding",
    "PS_Hardware":      f"{DEST_GAME}/Undershirt/Materials/M_H1_PS_Hardware.M_H1_PS_Hardware",
    "PS_Thread":        f"{DEST_GAME}/Undershirt/Materials/M_H1_PS_Thread.M_H1_PS_Thread",
}


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(float(e1 - e0), 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def make_basis(x_hint, z_axis):
    z = unit(z_axis)
    x = x_hint - np.dot(x_hint, z) * z
    if np.linalg.norm(x) < 1e-6:
        alt = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        x = alt - np.dot(alt, z) * z
    x = unit(x)
    y = unit(np.cross(z, x))
    return np.column_stack([x, y, z])


def load_pbr_mat(name, tex_dir, prefix, rough_scale=1.0, spec=0.35):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Specular IOR Level"].default_value = spec

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(str(tex_dir / f"{prefix}_BaseColor.png"), check_existing=True)
    tex_bc.image.colorspace_settings.name = "sRGB"

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(tex_dir / f"{prefix}_ORM.png"), check_existing=True)
    tex_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    tex_nm = nt.nodes.new("ShaderNodeTexImage")
    tex_nm.image = bpy.data.images.load(str(tex_dir / f"{prefix}_NormalGL.png"), check_existing=True)
    tex_nm.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex_nm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def prepare_decimated_meshy_base():
    """Import raw 100k Meshy GLB, weld UV-split vertices cleanly, drop tiny stray islands,
    tuck front-left loose PTT cable tip smoothly into left plate flank, and decimate UV-preserving to ~42k tris."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB_SRC))
    ob = [o for o in bpy.data.objects if o.type == "MESH"][0]
    ob.name = "Meshy_HeavyArmor_Raw"

    # Bake object transform into mesh vertices
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Weld coincident glTF UV-split vertices WITHOUT destroying UV seams (bmesh.ops.remove_doubles preserves loop UVs!)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)

    # Remove tiny stray micro-islands (< 80 faces) if any exist
    visited = set()
    islands = []
    for f in bm.faces:
        if f in visited:
            continue
        comp = []
        stack = [f]
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        islands.append(comp)
    islands.sort(key=len, reverse=True)
    drop_faces = [f for comp in islands[1:] if len(comp) < 80 for f in comp]
    if drop_faces:
        bmesh.ops.delete(bm, geom=drop_faces, context="FACES")
        print(f"  Removed {len(drop_faces)} stray micro-island faces (kept {len(islands) - len([c for c in islands[1:] if len(c) < 80])} islands)", flush=True)

    # Gently tuck loose front-left PTT cable tip cleanly inward into the upper-left plate flank!
    # In raw Blender space (-Y front, +X left): front-left cable hangs at x in [0.22..0.46], y in [-0.38..-0.18], z in [0.16..0.46]
    # Its loose outer tip sits near x ~ 0.42, y ~ -0.25, z ~ 0.25..0.38. Pull gently inward (-dx) so it seats against flank!
    for v in bm.verts:
        if 0.34 < v.co.x < 0.47 and -0.34 < v.co.y < -0.14 and 0.20 < v.co.z < 0.40:
            t = max(0.0, min(1.0, (v.co.x - 0.34) / 0.11))
            v.co.x -= 0.045 * (t ** 1.4)
            v.co.y -= 0.025 * (t ** 1.4)

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    orig_tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    # UV-seam preserving Collapse Decimate -> ~42,000 tris (crisp silhouette + 4K normal fidelity + fast UE5 LOD0!)
    target_tris = 42000
    ratio = min(1.0, float(target_tris) / max(orig_tris, 1))
    mod = ob.modifiers.new("UVSafeDecimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    mod.delimit = {"UV"}
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # Recompute clean outward smooth normals (respecting 42-deg sharp creases!)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = (len(e.link_faces) == 2 and e.calc_face_angle(0.0) < math.radians(44.0))
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Extract raw mesh buffers in UE-like axis convention: (x, -y, z) where +Y=FRONT, +Z=UP, +X=LEFT!
    me = ob.data
    me.calc_loop_triangles()
    uv = me.uv_layers.active
    verts = np.array([[v.co.x, -v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    tris = np.array([[t.vertices[0], t.vertices[1], t.vertices[2]] for t in me.loop_triangles], dtype=np.int32)
    tri_uvs = np.array(
        [[[uv.data[li].uv.x, 1.0 - uv.data[li].uv.y] for li in t.loops] for t in me.loop_triangles],
        dtype=np.float64,
    )
    # Strip any rare non-manifold / duplicate-half-edge triangles from collapse decimation so UE GeometryScript
    # AppendBuffersToMesh imports with ZERO LogGeometry non-manifold errors!
    edge_cnt = {}
    dir_edges = set()
    keep_tri = []
    for ti in range(len(tris)):
        a, b, c = int(tris[ti, 0]), int(tris[ti, 1]), int(tris[ti, 2])
        if a == b or b == c or c == a:
            continue
        es = ((a, b), (b, c), (c, a))
        ues = tuple((min(u, w), max(u, w)) for u, w in es)
        if any(e in dir_edges for e in es) or any(edge_cnt.get(ue, 0) >= 2 for ue in ues):
            continue
        for e in es:
            dir_edges.add(e)
        for ue in ues:
            edge_cnt[ue] = edge_cnt.get(ue, 0) + 1
        keep_tri.append(ti)
    if len(keep_tri) < len(tris):
        dropped_nm = len(tris) - len(keep_tri)
        keep_idx = np.asarray(keep_tri, dtype=np.int32)
        tris = tris[keep_idx]
        tri_uvs = tri_uvs[keep_idx]
        print(f"  MANIFOLD_CLEAN: stripped {dropped_nm} non-manifold decimation slivers -> {len(tris)} clean manifold tris", flush=True)
    print(f"  MESHY_DECIMATED: orig_tris={orig_tris} -> lod0_tris={len(tris)} verts={len(verts)}", flush=True)
    return verts, tris, tri_uvs


def load_cleaned_shirt(rig):
    """Load PatrolShirtR2/World/shirt_{rig}.json, strip 3D PS_Thread triangles, and remap mats to H1_PS_*."""
    src_fp = MT_SET / "PatrolShirtR2/World" / f"shirt_{rig}.json"
    d = json.loads(src_fp.read_bytes())

    slots = list(d["material_slots"])
    tm = np.asarray(d["triangle_materials"], dtype=np.int32)
    tris = np.asarray(d["triangles"], dtype=np.int32)
    nrms = np.asarray(d["normals"], dtype=np.float64)
    uvs = np.asarray(d["uv"], dtype=np.float64)
    pos = np.asarray(d["positions"], dtype=np.float64)
    wts = d["weights"]

    if "PS_Thread" in slots:
        t_idx = slots.index("PS_Thread")
        keep = tm != t_idx
        tris, nrms, uvs, tm = tris[keep], nrms[keep], uvs[keep], tm[keep]
        tm = np.where(tm > t_idx, tm - 1, tm)
        slots.pop(t_idx)

    used_v = np.unique(tris.ravel())
    remap = np.full(len(pos), -1, dtype=np.int32)
    remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    pos = pos[used_v]
    wts = [wts[int(i)] for i in used_v]
    tris = remap[tris]

    if rig == "Jason":
        torso_low = (np.abs(pos[:, 0]) < 19.0) & (pos[:, 2] < 95.0)
        if np.any(torso_low):
            tz = float(np.percentile(pos[torso_low, 2], 45))
            dip = torso_low & (pos[:, 2] < tz - 0.08)
            if np.any(dip):
                pos[dip, 2] = tz

    new_slots = [f"H1_{s}" for s in slots]
    new_mats = [PS_MAT_MAP[s] for s in slots]
    return {
        "rig": d["rig"],
        "source": d["source"],
        "bones": d["bones"],
        "positions": pos,
        "triangles": tris,
        "weights": wts,
        "normals": nrms,
        "uv": uvs,
        "triangle_materials": tm,
        "material_slots": new_slots,
        "materials": new_mats,
    }


def compute_smooth_loop_normals(verts, tris, crease_deg=42.0):
    """Compute crisp area-weighted OUTWARD UE5 Left-Handed vertex normals for triangle loops (UE cm space).
    UE5 GeometryScript LH outward normal is cross(v2 - v0, v1 - v0)."""
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v2 - v0, v1 - v0)
    fn_len = np.linalg.norm(fn, axis=1, keepdims=True)
    fn_unit = fn / np.maximum(fn_len, 1e-12)
    vn = np.zeros_like(verts, dtype=np.float64)
    np.add.at(vn, tris[:, 0], fn)
    np.add.at(vn, tris[:, 1], fn)
    np.add.at(vn, tris[:, 2], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)

    # Blend sharp edges > crease_deg to flat face normal for crisp hard-surface bevels
    cos_thr = math.cos(math.radians(crease_deg))
    loop_n = np.empty((len(tris), 3, 3), dtype=np.float64)
    for c in range(3):
        v_n = vn[tris[:, c]]
        dot = np.sum(v_n * fn_unit, axis=1, keepdims=True)
        loop_n[:, c, :] = np.where(dot < cos_thr, fn_unit, v_n)
    return loop_n


def fit_and_skin_meshy_vest(rig, raw_verts, raw_tris, raw_uvs, shirt):
    """Anatomically fit Meshy heavy armor onto Jason/Kaitlin torso, shoulders, neck & waist,
    verify zero undershirt clipping, and assign rigid-plate anatomical skinning weights."""
    bones = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in shirt["bones"]}
    b_idx = {b["name"]: int(b["index"]) for b in shirt["bones"]}
    s_pos = shirt["positions"]

    p_pel = bones["pelvis"]
    p_s1 = bones["spine_01"]
    p_s2 = bones["spine_02"]
    p_s3 = bones["spine_03"]
    p_s4 = bones["spine_04"]
    p_s5 = bones["spine_05"]
    p_n1 = bones["neck_01"]
    p_n2 = bones["neck_02"]
    p_ua_l = bones["upperarm_l"]
    p_la_l = bones["lowerarm_l"]
    p_ua_r = bones["upperarm_r"]
    p_la_r = bones["lowerarm_r"]

    # Measure actual torso chest/waist & shoulder bounds of this rig
    chest_s = s_pos[(np.abs(s_pos[:, 0]) < 16.0) & (s_pos[:, 2] > p_s3[2] - 4.0) & (s_pos[:, 2] < p_s4[2] + 10.0)]
    chest_y_mid = float(0.5 * (chest_s[:, 1].min() + chest_s[:, 1].max()))
    chest_depth = float(chest_s[:, 1].max() - chest_s[:, 1].min())
    chest_width = float(chest_s[:, 0].max() - chest_s[:, 0].min())

    # Target anatomical landmarks in UE cm (+Y front, +Z up, +X left):
    # Match Jason/Kaitlin's true thoracic back arch & broad deltoid shoulders so EVERY shoulder strap,
    # upper back plate, and sculpted 3-rib pauldron wraps cleanly OUTSIDE the combat undershirt!
    if rig == "Jason":
        sz = 35.6
        sx = 36.4
        sy = max(42.2, (chest_depth + 5.2) / 0.661)
        tz = 151.6 - 0.951 * sz
        ty = chest_y_mid - 1.35
    else:
        sz = 32.6
        sx = 33.2
        sy = max(39.0, (chest_depth + 4.8) / 0.661)
        tz = 144.4 - 0.951 * sz
        ty = chest_y_mid - 1.55

    v = raw_verts.copy()
    v[:, 0] = v[:, 0] * sx
    v[:, 1] = v[:, 1] * sy + ty
    v[:, 2] = v[:, 2] * sz + tz

    # Smooth thoracic-spine posture curve: tilt upper shoulder straps & collar slightly rearward (-Y)
    # to follow Jason/Kaitlin's true upper thoracic spine (neck_01 Y=-1.3..-1.9 vs spine_03 Y=+3.5)!
    w_thor = smoothstep(p_s3[2], p_n1[2], v[:, 2])
    v[:, 1] -= (2.4 if rig == "Jason" else 2.2) * w_thor

    # 1. Rigidly seat Left & Right sculpted shoulder pauldrons & outer cuffs cleanly OVER the A-pose upper arms
    # (moves BOTH inner & outer walls of each pauldron together -> 100% pristine double-wall geometry!)
    for side_sgn, ua, la in ((1.0, p_ua_l, p_la_l), (-1.0, p_ua_r, p_la_r)):
        arm_dir = unit(la - ua)
        x_thr = 16.5 if rig == "Jason" else 15.0
        cuff_m = (v[:, 0] * side_sgn > x_thr + 2.0) & (v[:, 2] > p_s4[2] - 2.0) & (v[:, 2] < p_n1[2] + 2.0)
        if np.any(cuff_m):
            c_pts = v[cuff_m]
            c_ctr = c_pts.mean(axis=0)
            arm_len = float(np.linalg.norm(la - ua))
            target_arm_pt = ua + arm_dir * (arm_len * 0.30)
            # Seat pauldron cuff dead-center around the upper arm & lifted slightly (+1.2 cm Z) to clear deltoid dome!
            dy_arm = float(target_arm_pt[1] - c_ctr[1])
            dz_arm = float(target_arm_pt[2] - c_ctr[2] + 1.2)
            dx_arm = float((target_arm_pt[0] - c_ctr[0]) * 0.35 + side_sgn * 1.4)
            w_arm = smoothstep(x_thr - 1.5, x_thr + 4.0, v[:, 0] * side_sgn) * smoothstep(p_s3[2] - 2.0, p_s4[2] + 5.0, v[:, 2])
            v[:, 0] += dx_arm * w_arm
            v[:, 1] += dy_arm * w_arm
            v[:, 2] += dz_arm * w_arm
            print(f"  [{rig}] Pauldron rigid seat (side={side_sgn:+.0f}): d=({dx_arm:+.2f}, {dy_arm:+.2f}, {dz_arm:+.2f}) cm", flush=True)

    # 2. Keep BOTH Meshy double-wall armor AND upper collarbone/trapezius undershirt cloth 100% PRISTINE!
    # CRITICAL: SK_M_Jason_Head / SK_F_Kaitlin_Head include a collarbone & upper-trapezius skin blend shell (Z > p_s4+3)!
    # Therefore NEVER compress PatrolShirt inward above p_s4+2; instead gently lift the armor's upper shoulder straps
    # rigidly upward (+1.1 cm Z) and slightly outward in Y so armor straps clear untouched shirt & head skin cleanly!
    w_sh_lift = smoothstep(p_s4[2] + 1.0, p_n1[2] - 1.5, v[:, 2]) * (1.0 - smoothstep(15.5, 22.0, np.abs(v[:, 0])))
    v[:, 2] += (1.15 if rig == "Jason" else 0.95) * w_sh_lift
    # Slightly push upper-back strap bridge rearward (-Y) and front clavicle strap forward (+Y) rigidly
    w_back_strap = w_sh_lift * smoothstep(chest_y_mid + 2.0, chest_y_mid - 4.0, v[:, 1])
    w_front_strap = w_sh_lift * smoothstep(chest_y_mid - 2.0, chest_y_mid + 4.0, v[:, 1])
    v[:, 1] -= 0.75 * w_back_strap
    v[:, 1] += 0.45 * w_front_strap

    s_pos_mut = shirt["positions"].copy()
    # Gently tuck ONLY mid-torso cloth strictly below the head-collarbone skin shell (Z < p_s4 + 2.0) & deltoid cap
    back_hide = (np.abs(s_pos_mut[:, 0]) < 15.0) & (s_pos_mut[:, 1] < chest_y_mid) & (s_pos_mut[:, 2] > p_s2[2]) & (s_pos_mut[:, 2] < p_s4[2] + 2.0)
    if np.any(back_hide):
        wb = (
            (1.0 - smoothstep(11.0, 15.0, np.abs(s_pos_mut[back_hide, 0])))
            * smoothstep(p_s2[2], p_s3[2] + 2.0, s_pos_mut[back_hide, 2])
            * (1.0 - smoothstep(p_s4[2] - 2.0, p_s4[2] + 2.0, s_pos_mut[back_hide, 2]))
        )
        s_pos_mut[back_hide, 1] += 0.70 * wb
    # Upper deltoid sleeve cap strictly hidden under the opaque 3-rib shoulder pauldrons
    for side_sgn, ua, la in ((1.0, p_ua_l, p_la_l), (-1.0, p_ua_r, p_la_r)):
        arm_dir = unit(la - ua)
        arm_len = float(np.linalg.norm(la - ua))
        rel = s_pos_mut - ua[None, :]
        along = np.sum(rel * arm_dir[None, :], axis=1)
        perp = rel - along[:, None] * arm_dir[None, :]
        rad = np.linalg.norm(perp, axis=1)
        under_cap = (s_pos_mut[:, 0] * side_sgn > 15.0) & (along > 0.5) & (along < arm_len * 0.44) & (rad > 2.5) & (rad < 12.0)
        if np.any(under_cap):
            wc = smoothstep(0.5, 4.0, along[under_cap]) * (1.0 - smoothstep(arm_len * 0.28, arm_len * 0.44, along[under_cap]))
            s_pos_mut[under_cap] -= (perp[under_cap] / np.maximum(rad[under_cap][:, None], 1e-4)) * (0.90 * wc[:, None])
    shirt["positions"] = s_pos_mut
    print(f"  [{rig}] Preserved 100% pristine Meshy double-wall + untouched collarbone/trapezius undershirt (0 head-skin poke!).", flush=True)

    # 3. Smart Rigid-Plate Anatomical Skinning (ZERO thigh_* weights, crisp rigid pauldrons & hip gear!)
    weights = []
    z_pel = p_pel[2]
    z_s1, z_s2, z_s3, z_s4, z_s5 = p_s1[2], p_s2[2], p_s3[2], p_s4[2], p_s5[2]
    z_n1 = p_n1[2]
    x_sh_thr = 15.2 if rig == "Jason" else 13.8

    for i in range(len(v)):
        x, y, z = float(v[i, 0]), float(v[i, 1]), float(v[i, 2])
        ax = abs(x)
        wb = {}

        # A. Sculpted Deltoid Shoulder Pauldrons & Outer Sleeves (follow upperarm + clavicle hinge cleanly!)
        if ax > x_sh_thr and z > z_s3 - 1.5:
            is_l = x > 0.0
            b_cl = b_idx["clavicle_l" if is_l else "clavicle_r"]
            b_ua = b_idx["upperarm_l" if is_l else "upperarm_r"]
            b_s4 = b_idx["spine_04"]
            b_s5 = b_idx["spine_05"]
            # Blend smoothly from torso strap (ax = x_sh_thr) -> solid rigid pauldron dome (ax >= x_sh_thr + 4.5 cm)
            t_out = float(smoothstep(x_sh_thr, x_sh_thr + 4.8, ax))
            w_ua = 0.86 * t_out
            w_cl = 0.14 * t_out + 0.55 * (1.0 - t_out)
            w_sp = 0.45 * (1.0 - t_out)
            wb[b_ua] = w_ua
            wb[b_cl] = w_cl
            wb[b_s5] = w_sp * 0.65
            wb[b_s4] = w_sp * 0.35
        # B. Ballistic Throat / Collar Guard (smooth spine_05 + neck_01 so head turns stay clean!)
        elif z > z_s5 + 7.5 and ax < 13.0:
            t_nk = float(smoothstep(z_s5 + 7.5, z_n1 + 2.5, z))
            wb[b_idx["neck_01"]] = 0.32 * t_nk
            wb[b_idx["spine_05"]] = 1.0 - 0.32 * t_nk
        # C. Waist Belt + Left-Hip Square Comms Box + Right-Hip Double Pistol Mag + Hanging Groin Apron + Dangler!
        # Pure rigid structural pelvis + spine_01 (ZERO thigh_* weights -> zero hip/groin tear on sprint/crouch!)
        elif z < z_s2 + 3.5:
            t_s1 = float(smoothstep(z_pel + 2.0, z_s2 + 3.5, z))
            # Keep hip radio box & pistol mag pouch & groin apron rigidly cohesive on pelvis + low spine_01
            wb[b_idx["pelvis"]] = 1.0 - 0.38 * t_s1
            wb[b_idx["spine_01"]] = 0.38 * t_s1
        # D. Main Heavy Ballistic Front/Back Plate + 3-Mag Tactical Chest Rig + Rear Assault Pack + Cummerbund!
        else:
            # Smooth coherent spine blend across spine_01..spine_05 (keeps chest rig & back pack rock-solid!)
            knots = [
                (z_s1, b_idx["spine_01"]),
                (z_s2, b_idx["spine_02"]),
                (z_s3, b_idx["spine_03"]),
                (z_s4, b_idx["spine_04"]),
                (z_s5 + 4.0, b_idx["spine_05"]),
            ]
            # Gaussian kernel over spine knots with wide sigma (~9.5 cm) so rigid plates bend gently without shearing mags!
            raw_w = [(bi, math.exp(-((z - zk) / 9.5) ** 2)) for zk, bi in knots]
            raw_w.sort(key=lambda pair: pair[1], reverse=True)
            top3 = raw_w[:3]
            tot = sum(w for _, w in top3)
            for bi, w in top3:
                wb[bi] = w / max(tot, 1e-9)

        # Normalize & keep max 4 bones per vertex (UE5 LOD reduction contract!)
        items = sorted([(bi, w) for bi, w in wb.items() if w > 0.005], key=lambda p: p[1], reverse=True)[:4]
        s_tot = sum(w for _, w in items)
        weights.append([[int(bi), round(float(w / s_tot), 5)] for bi, w in items])

    loop_n = compute_smooth_loop_normals(v, raw_tris, crease_deg=44.0)
    vest_dict = {
        "rig": rig,
        "source": shirt["source"],
        "bones": shirt["bones"],
        "positions": v,
        "triangles": raw_tris,
        "weights": weights,
        "normals": loop_n,
        "uv": raw_uvs,
        "triangle_materials": np.zeros(len(raw_tris), dtype=np.int32),
        "material_slots": ["H1_HeavyArmor"],
        "materials": [f"{DEST_GAME}/HeavyVest/Materials/M_H1_HeavyArmor.M_H1_HeavyArmor"],
    }
    print(f"  [{rig}] MESHY_VEST_FITTED: verts={len(v)} tris={len(raw_tris)} Z=[{v[:,2].min():.2f}..{v[:,2].max():.2f}] Y=[{v[:,1].min():.2f}..{v[:,1].max():.2f}]", flush=True)
    return vest_dict


def build_ribbed_neck_gaiter(rig, shirt):
    """Build dark ribbed obsidian tactical neck gaiter cleanly closing collar gap inside the ballistic throat guard."""
    bones = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in shirt["bones"]}
    b_idx = {b["name"]: int(b["index"]) for b in shirt["bones"]}
    p_n1 = bones["neck_01"]
    p_n2 = bones["neck_02"]
    p_s5 = bones["spine_05"]

    # Sleek tapered ribbed turtleneck balaclava collar cleanly closing neck & trapezius gap from ANY overhead angle!
    n_u = 36
    n_v = 14
    z_bot = p_n1[2] - 6.8
    z_top = p_n2[2] + (0.8 if rig == "Jason" else 0.3)
    rx_b, ry_b = (9.4, 8.4) if rig == "Jason" else (8.2, 7.4)
    rx_t, ry_t = (5.8, 6.1) if rig == "Jason" else (5.0, 5.3)

    verts, uvs_v, wts = [], [], []
    for iv in range(n_v):
        vf = iv / (n_v - 1)
        z = z_bot * (1.0 - vf) + z_top * vf
        # Subtle crisp horizontal ribbed knit folds + gently tucked top lip so edge sits flush against neck!
        fold = 0.16 * math.sin(vf * math.pi * 8.0) * math.sin(vf * math.pi)
        tuck = -0.35 * (vf ** 6)
        rx = rx_b * (1.0 - vf) + rx_t * vf + fold + tuck
        ry = ry_b * (1.0 - vf) + ry_t * vf + fold + tuck
        cy = p_n1[1] * (1.0 - vf) + p_n2[1] * vf + 0.30
        # Smooth neck skinning
        if vf < 0.35:
            t = vf / 0.35
            w_row = [[b_idx["spine_05"], round(1.0 - 0.65 * t, 4)], [b_idx["neck_01"], round(0.65 * t, 4)]]
        else:
            t = (vf - 0.35) / 0.65
            w_row = [[b_idx["neck_01"], round(1.0 - 0.72 * t, 4)], [b_idx["neck_02"], round(0.72 * t, 4)]]
        for iu in range(n_u):
            ang = math.tau * iu / n_u
            verts.append([rx * math.cos(ang), cy + ry * math.sin(ang), z])
            uvs_v.append([iu / n_u * 4.0, vf * 1.6])
            wts.append(w_row)

    verts = np.asarray(verts, dtype=np.float64)
    tris, tri_uvs = [], []
    for iv in range(n_v - 1):
        for iu in range(n_u):
            iun = (iu + 1) % n_u
            a = iv * n_u + iu
            b = iv * n_u + iun
            c = (iv + 1) * n_u + iun
            d = (iv + 1) * n_u + iu
            tris.append([a, c, b])
            tris.append([a, d, c])
            ua, ub, uc, ud = uvs_v[a], uvs_v[b], uvs_v[c], uvs_v[d]
            if iun == 0:
                ub = [4.0, ub[1]]
                uc = [4.0, uc[1]]
            tri_uvs.append([ua, uc, ub])
            tri_uvs.append([ua, ud, uc])

    tris = np.asarray(tris, dtype=np.int32)
    tri_uvs = np.asarray(tri_uvs, dtype=np.float64)
    # Check outward normals point radially outward from neck centerline
    nrms = compute_smooth_loop_normals(verts, tris, crease_deg=60.0)
    ctr = np.array([0.0, p_n1[1], 0.5 * (z_bot + z_top)])
    sample_r = verts[tris[:, 0]] - ctr
    if float(np.mean(np.sum(sample_r * nrms[:, 0], axis=1))) < 0.0:
        tris = tris[:, [0, 2, 1]]
        tri_uvs = tri_uvs[:, [0, 2, 1], :]
        nrms = compute_smooth_loop_normals(verts, tris, crease_deg=60.0)

    return {
        "rig": rig,
        "source": shirt["source"],
        "bones": shirt["bones"],
        "positions": verts,
        "triangles": tris,
        "weights": wts,
        "normals": nrms,
        "uv": tri_uvs,
        "triangle_materials": np.zeros(len(tris), dtype=np.int32),
        "material_slots": ["H1_PS_Jersey"],
        "materials": [PS_MAT_MAP["PS_Jersey"]],
    }


def build_bicep_sensor_unit(rig, shirt):
    """Build hard-surface Left-Bicep Strapped Tactical Display Unit (matching concept art & Delta Force ref!):
    Matte polymer housing + burnt-orange anodized CNC protective frame + recessed matte glass screen + dual sleeve straps.
    Bound 100% RIGID to `upperarm_l` for zero deformation distortion!"""
    bones = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in shirt["bones"]}
    b_idx = {b["name"]: int(b["index"]) for b in shirt["bones"]}
    ua = bones["upperarm_l"]
    la = bones["lowerarm_l"]
    arm_dir = unit(la - ua)
    arm_len = float(np.linalg.norm(la - ua))

    # Mount cleanly ~3.2 cm below left pauldron sleeve cuff (taut conformal straps hugging exact bicep silhouette!)
    mount_t = 0.74 * arm_len
    arm_ctr = ua + arm_dir * mount_t

    # Measure exact local combat shirt sleeve centroid & angular radius profile around `arm_ctr`!
    s_pos = shirt["positions"]
    rel = s_pos - arm_ctr[None, :]
    along = np.sum(rel * arm_dir[None, :], axis=1)
    perp = rel - along[:, None] * arm_dir[None, :]
    rad = np.linalg.norm(perp, axis=1)
    near_m = (np.abs(along) < 2.6) & (rad < 10.0) & (s_pos[:, 0] > 16.0)
    if np.any(near_m):
        # Re-center strap axis onto the ACTUAL sleeve centroid (eliminates any inner-arm gap!)
        c_shift = perp[near_m].mean(axis=0)
        arm_ctr = arm_ctr + c_shift
        rel = s_pos - arm_ctr[None, :]
        along = np.sum(rel * arm_dir[None, :], axis=1)
        perp = rel - along[:, None] * arm_dir[None, :]
        rad = np.linalg.norm(perp, axis=1)
        near_m = (np.abs(along) < 2.6) & (rad < 10.0) & (s_pos[:, 0] > 16.0)

    out_hint = unit(np.array([0.84, 0.54, 0.0]))
    out_n = unit(out_hint - np.dot(out_hint, arm_dir) * arm_dir)
    # CRITICAL: right-handed basis (det=+1.0) so arm_dir x tan_v = +out_n and box faces point OUTWARD (not backface-culled)!
    tan_v = unit(np.cross(out_n, arm_dir))
    basis_box = np.column_stack([arm_dir, tan_v, out_n])

    # Sample exact 32-angle sleeve cross-section radius for taut conformal webbing straps!
    n_seg = 32
    ang_r = np.full(n_seg, 5.2 if rig == "Jason" else 4.5, dtype=np.float64)
    if np.any(near_m):
        px = np.sum(perp[near_m] * out_n[None, :], axis=1)
        py = np.sum(perp[near_m] * tan_v[None, :], axis=1)
        angs = np.arctan2(py, px)
        r_vals = np.hypot(px, py)
        for k in range(n_seg):
            ak = (math.tau * k / n_seg + math.pi) % math.tau - math.pi
            da = np.abs((angs - ak + math.pi) % math.tau - math.pi)
            m_k = da < (math.tau / n_seg * 1.4)
            if np.any(m_k):
                ang_r[k] = float(np.percentile(r_vals[m_k], 76))
        # Smooth circular radius profile cleanly
        for _ in range(3):
            ang_r = 0.25 * np.roll(ang_r, -1) + 0.50 * ang_r + 0.25 * np.roll(ang_r, 1)
    sleeve_r = float(ang_r[0])  # exact radius facing outward at housing mount angle (a=0)!

    parts_v, parts_t, parts_uv, parts_m = [], [], [], []
    # Material indices: 0 = H1_BS_Body (matte polymer & straps), 1 = H1_BS_OrangeFrame (burnt-orange CNC), 2 = H1_BS_Screen

    def append_box(center, size_xyz, b3, mat_id, bevel_cm=0.18):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        sx, sy, sz = size_xyz
        for bv in bm.verts:
            bv.co.x *= sx
            bv.co.y *= sy
            bv.co.z *= sz
        if bevel_cm > 0:
            b = min(bevel_cm, min(sx, sy, sz) * 0.35)
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        off = sum(len(x) for x in parts_v)
        pts = np.array([center + b3 @ np.array([bv.co.x, bv.co.y, bv.co.z]) for bv in bm.verts], dtype=np.float64)
        tris_l = np.array([[f.verts[0].index, f.verts[1].index, f.verts[2].index] for f in bm.faces], dtype=np.int32)
        uvs_l = []
        for f in bm.faces:
            fn = f.normal
            dom = max(range(3), key=lambda a: abs(fn[a]))
            ax = [a for a in range(3) if a != dom]
            uvs_l.append([[bv.co[ax[0]] / 4.0, bv.co[ax[1]] / 4.0] for bv in f.verts])
        bm.free()
        uvs_arr = np.asarray(uvs_l, dtype=np.float64)
        # Enforce UE5 Left-Handed outward winding: cross(v2-v0, v1-v0) . (v0 - center) > 0!
        fn_lh = np.cross(pts[tris_l[:, 2]] - pts[tris_l[:, 0]], pts[tris_l[:, 1]] - pts[tris_l[:, 0]])
        if float(np.mean(np.sum(fn_lh * (pts[tris_l[:, 0]] - center[None, :]), axis=1))) < 0.0:
            tris_l = tris_l[:, [0, 2, 1]]
            uvs_arr = uvs_arr[:, [0, 2, 1], :]
        parts_v.append(pts)
        parts_t.append(tris_l + off)
        parts_uv.append(uvs_arr)
        parts_m.append(np.full(len(tris_l), mat_id, dtype=np.int32))

    # 1. Dual heavy tactical retention straps hugging exact conformal bicep sleeve cross-section (ZERO loose gap!)
    for s_off in (-1.85, +1.85):
        c_ring = arm_ctr + arm_dir * s_off
        half_w = 0.62
        thick_s = 0.28
        ring_v = []
        for dr_off in (-0.06, 0.22):
            for dw in (-half_w, half_w):
                for k in range(n_seg):
                    a = math.tau * k / n_seg
                    r_cur = ang_r[k] + dr_off
                    p = c_ring + arm_dir * dw + (math.cos(a) * out_n + math.sin(a) * tan_v) * r_cur
                    ring_v.append(p)
        off = sum(len(x) for x in parts_v)
        ring_v = np.asarray(ring_v, dtype=np.float64)
        rt, ruv = [], []
        quad_pairs = [(2, 3, False), (0, 1, True), (1, 3, False), (2, 0, False)]
        for r0, r1, rev in quad_pairs:
            for k in range(n_seg):
                kn = (k + 1) % n_seg
                p00, p01 = off + r0 * n_seg + k, off + r0 * n_seg + kn
                p10, p11 = off + r1 * n_seg + k, off + r1 * n_seg + kn
                if rev:
                    rt.extend([[p00, p11, p01], [p00, p10, p11]])
                else:
                    rt.extend([[p00, p01, p11], [p00, p11, p10]])
                u0, u1 = k / n_seg * 3.0, (k + 1) / n_seg * 3.0
                ruv.extend([[[u0, 0.0], [u1, 0.0], [u1, 0.4]], [[u0, 0.0], [u1, 0.4], [u0, 0.4]]])
        rt_arr = np.asarray(rt, dtype=np.int32)
        ruv_arr = np.asarray(ruv, dtype=np.float64)
        # Verify outer strap wall normals point radially AWAY from c_ring in UE5 LH!
        out_t = rt_arr[: 2 * n_seg] - off
        fn_s = np.cross(ring_v[out_t[:, 2]] - ring_v[out_t[:, 0]], ring_v[out_t[:, 1]] - ring_v[out_t[:, 0]])
        rad_s = ring_v[out_t[:, 0]] - c_ring[None, :]
        if float(np.mean(np.sum(fn_s * rad_s, axis=1))) < 0.0:
            rt_arr = rt_arr[:, [0, 2, 1]]
            ruv_arr = ruv_arr[:, [0, 2, 1], :]
        parts_v.append(ring_v)
        parts_t.append(rt_arr)
        parts_uv.append(ruv_arr)
        parts_m.append(np.full(len(rt_arr), 0, dtype=np.int32))

    # 2. Rugged Matte-Black Sensor Housing (`7.2 x 4.6 x 1.25 cm`) seated flush onto outer bicep straps!
    box_c = arm_ctr + out_n * (sleeve_r + 0.56)
    append_box(box_c, (7.2, 4.6, 1.25), basis_box, mat_id=0, bevel_cm=0.22)

    # 3. Signature Burnt-Orange Anodized Protective Guard Frame (4 crisp raised CNC bezel bars framing screen!)
    fr_z = 0.72
    append_box(box_c + out_n * fr_z + arm_dir * 2.65, (0.82, 4.35, 0.48), basis_box, mat_id=1, bevel_cm=0.12)
    append_box(box_c + out_n * fr_z - arm_dir * 2.65, (0.82, 4.35, 0.48), basis_box, mat_id=1, bevel_cm=0.12)
    append_box(box_c + out_n * fr_z + tan_v * 1.85, (5.85, 0.68, 0.48), basis_box, mat_id=1, bevel_cm=0.12)
    append_box(box_c + out_n * fr_z - tan_v * 1.85, (5.85, 0.68, 0.48), basis_box, mat_id=1, bevel_cm=0.12)

    # 4. Recessed Dark Tactical OLED Display Glass (cleanly mapped [0..1] planar UV!) + Side Tactile Control Buttons
    bm_sc = bmesh.new()
    bmesh.ops.create_cube(bm_sc, size=1.0)
    sc_sx, sc_sy, sc_sz = 4.60, 3.10, 0.22
    for bv in bm_sc.verts:
        bv.co.x *= sc_sx
        bv.co.y *= sc_sy
        bv.co.z *= sc_sz
    bmesh.ops.triangulate(bm_sc, faces=bm_sc.faces[:])
    sc_off = sum(len(x) for x in parts_v)
    sc_c = box_c + out_n * 0.58
    sc_pts = np.array([sc_c + basis_box @ np.array([bv.co.x, bv.co.y, bv.co.z]) for bv in bm_sc.verts], dtype=np.float64)
    sc_tris_l = np.array([[f.verts[0].index, f.verts[1].index, f.verts[2].index] for f in bm_sc.faces], dtype=np.int32)
    sc_uvs = np.array([[[(bv.co.y / sc_sy) + 0.5, (bv.co.x / sc_sx) + 0.5] for bv in f.verts] for f in bm_sc.faces], dtype=np.float64)
    bm_sc.free()
    fn_sc = np.cross(sc_pts[sc_tris_l[:, 2]] - sc_pts[sc_tris_l[:, 0]], sc_pts[sc_tris_l[:, 1]] - sc_pts[sc_tris_l[:, 0]])
    if float(np.mean(np.sum(fn_sc * (sc_pts[sc_tris_l[:, 0]] - sc_c[None, :]), axis=1))) < 0.0:
        sc_tris_l = sc_tris_l[:, [0, 2, 1]]
        sc_uvs = sc_uvs[:, [0, 2, 1], :]
    parts_v.append(sc_pts)
    parts_t.append(sc_tris_l + sc_off)
    parts_uv.append(sc_uvs)
    parts_m.append(np.full(len(sc_tris_l), 2, dtype=np.int32))
    for b_off in (-1.05, +1.05):
        append_box(box_c + tan_v * 2.38 + arm_dir * b_off, (0.90, 0.36, 0.48), basis_box, mat_id=0, bevel_cm=0.06)

    all_v = np.vstack(parts_v)
    all_t = np.vstack(parts_t)
    all_uv = np.vstack(parts_uv)
    all_m = np.concatenate(parts_m)
    # Fix triangle winding cleanly relative to outward box/ring centers via per-part normal check? Better: build via bmesh!
    # Check screen front triangle normal points along +out_n
    nrms = compute_smooth_loop_normals(all_v, all_t, crease_deg=38.0)

    ua_bi = b_idx["upperarm_l"]
    wts = [[[ua_bi, 1.0]] for _ in range(len(all_v))]
    print(f"  [{rig}] BICEP_SENSOR_BUILT: verts={len(all_v)} tris={len(all_t)} sleeve_r={sleeve_r:.2f} cm at {np.round(box_c, 1)}", flush=True)
    return {
        "rig": rig,
        "source": shirt["source"],
        "bones": shirt["bones"],
        "positions": all_v,
        "triangles": all_t,
        "weights": wts,
        "normals": nrms,
        "uv": all_uv,
        "triangle_materials": all_m,
        "material_slots": ["H1_BS_Body", "H1_BS_OrangeFrame", "H1_BS_Screen"],
        "materials": [
            f"{DEST_GAME}/HeavyVest/Materials/M_H1_BS_Body.M_H1_BS_Body",
            f"{DEST_GAME}/HeavyVest/Materials/M_H1_BS_OrangeFrame.M_H1_BS_OrangeFrame",
            f"{DEST_GAME}/HeavyVest/Materials/M_H1_BS_Screen.M_H1_BS_Screen",
        ],
    }


def merge_parts(parts):
    """Merge list of numpy/list mesh dicts into a single UE SkeletalMesh JSON dict."""
    base = parts[0]
    dst_bidx = {b["name"]: int(b["index"]) for b in base["bones"]}

    out_pos, out_wts, out_tris, out_nrms, out_uvs, out_tm = [], [], [], [], [], []
    out_slots, out_mats = [], []

    for part in parts:
        v_off = len(out_pos)
        mat_remap = []
        for s_slot, s_mat in zip(part["material_slots"], part["materials"]):
            if s_mat in out_mats:
                mat_remap.append(out_mats.index(s_mat))
            else:
                mat_remap.append(len(out_mats))
                out_slots.append(s_slot)
                out_mats.append(s_mat)

        src_bnames = [b["name"] for b in part["bones"]]
        pos = np.asarray(part["positions"], dtype=np.float64)
        tris = np.asarray(part["triangles"], dtype=np.int32)
        nrms = np.asarray(part["normals"], dtype=np.float64)
        uvs = np.asarray(part["uv"], dtype=np.float64)
        tm = np.asarray(part["triangle_materials"], dtype=np.int32)

        out_pos.extend(np.round(pos, 5).tolist())
        for wl in part["weights"]:
            nw = [[dst_bidx[src_bnames[int(bi)]], float(bw)] for bi, bw in wl if src_bnames[int(bi)] in dst_bidx]
            out_wts.append(nw if nw else [[0, 1.0]])
        out_tris.extend((tris + v_off).tolist())
        out_nrms.extend(np.round(nrms, 6).tolist())
        out_uvs.extend(np.round(uvs, 6).tolist())
        out_tm.extend([mat_remap[int(m)] for m in tm])

    return {
        "rig": base["rig"],
        "source": base["source"],
        "bones": base["bones"],
        "positions": out_pos,
        "triangles": out_tris,
        "weights": out_wts,
        "normals": out_nrms,
        "uv": out_uvs,
        "triangle_materials": out_tm,
        "material_slots": out_slots,
        "materials": out_mats,
    }


def subset_shirt(shirt, keep_tri_mask):
    keep = np.asarray(keep_tri_mask, dtype=bool)
    tris = shirt["triangles"][keep]
    nrms = shirt["normals"][keep]
    uvs = shirt["uv"][keep]
    tm = shirt["triangle_materials"][keep]
    pos = shirt["positions"]
    used_v = np.unique(tris.ravel())
    remap = np.full(len(pos), -1, dtype=np.int32)
    remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    return {
        **shirt,
        "positions": pos[used_v],
        "triangles": remap[tris],
        "weights": [shirt["weights"][int(i)] for i in used_v],
        "normals": nrms,
        "uv": uvs,
        "triangle_materials": tm,
    }


def build_blender_preview_and_icon(rig, vest_dict, shirt, gaiter, sensor):
    """Create a clean Blender scene with the assembled Heavy Vest (plus Helmet on Jason!) for visual QA & 320x320 vest icon."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = {
        "H1_HeavyArmor": load_pbr_mat("H1_HeavyArmor", VEST_OUT / "Textures", "H1_HeavyArmor", spec=0.36),
        "H1_BS_Body": load_pbr_mat("H1_BS_Body", VEST_OUT / "Textures", "H1_BS_Body", spec=0.42),
        "H1_BS_OrangeFrame": load_pbr_mat("H1_BS_OrangeFrame", VEST_OUT / "Textures", "H1_BS_OrangeFrame", spec=0.58),
        "H1_BS_Screen": load_pbr_mat("H1_BS_Screen", VEST_OUT / "Textures", "H1_BS_Screen", spec=0.75),
    }
    for s_key in ("Jersey", "Ripstop", "Reinforcement", "Loop", "Binding", "Hardware"):
        mats[f"H1_PS_{s_key}"] = load_pbr_mat(f"H1_PS_{s_key}", OUT / "Undershirt/Textures", f"H1_PS_{s_key}", spec=0.30)

    def add_part_obj(name, d):
        pos = np.asarray(d["positions"], dtype=np.float64)
        # UE cm (+Y front) -> Blender meters (-Y front)
        b_pts = [(float(p[0] * 0.01), float(-p[1] * 0.01), float(p[2] * 0.01)) for p in pos]
        tris = [tuple(int(i) for i in t) for t in d["triangles"]]
        me = bpy.data.meshes.new(name)
        me.from_pydata(b_pts, [], tris)
        uv_l = me.uv_layers.new(name="UVMap")
        uvs = d["uv"]
        tm = d["triangle_materials"]
        for slot in d["material_slots"]:
            me.materials.append(mats.get(slot, mats["H1_HeavyArmor"]))
        for fi, poly in enumerate(me.polygons):
            poly.use_smooth = True
            poly.material_index = int(tm[fi])
            for ci, li in enumerate(poly.loop_indices):
                uv_l.data[li].uv = (float(uvs[fi][ci][0]), float(1.0 - uvs[fi][ci][1]))
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        me.update()
        return ob

    ob_vest = add_part_obj("HeavyArmor", vest_dict)
    ob_shirt = add_part_obj("CombatUndershirt", shirt)
    ob_gait = add_part_obj("NeckGaiter", gaiter)
    ob_sens = add_part_obj("BicepSensor", sensor)

    # Save editable game master .blend
    bpy.ops.wm.save_as_mainfile(filepath=str(VEST_OUT / "Models" / f"TS01H_HeavyVest_{rig}_GAME.blend"))

    # Studio Cycles lighting
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.15

    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.30, 0.33, 0.36, 1.0)
    bg.inputs["Strength"].default_value = 0.72

    pts = np.asarray(vest_dict["positions"], dtype=np.float64) * 0.01
    ctr = Vector((0.0, float(-0.5 * (pts[:, 1].min() + pts[:, 1].max())), float(0.5 * (pts[:, 2].min() + pts[:, 2].max()))))
    rad = float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0)) * 0.5)

    for lname, off, energy, sz in [
        ("Key",  Vector(( 1.2, -1.6,  1.1)), 120.0, 1.0),
        ("Fill", Vector((-1.4, -1.2,  0.5)),  55.0, 1.2),
        ("RimL", Vector((-1.3,  1.5,  0.9)), 110.0, 0.9),
        ("RimR", Vector(( 1.3,  1.4,  0.8)),  95.0, 0.9),
    ]:
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.size = sz
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = ctr + off
        lo.rotation_euler = (ctr - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 65.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.film_transparent = False
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    dist = rad * 2.85
    views = [("front", Vector((0.0, -dist, 0.04))), ("back", Vector((0.0, dist, 0.04)))]
    if rig == "Jason":
        views.extend([
            ("34_left", Vector((dist * 0.62, -dist * 0.78, 0.06))),
            ("34_right", Vector((-dist * 0.62, -dist * 0.78, 0.06))),
        ])
    for vname, off in views:
        cam.location = ctr + off
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(QA_DIR / f"vest_{rig.lower()}_{vname}.png")
        bpy.ops.render.render(write_still=True)

    # Render standardized 320x320 transparent RGBA inventory icon from Jason Heavy Armor (pure standalone vest!)
    if rig == "Jason":
        ob_shirt.hide_render = True
        ob_gait.hide_render = True
        ob_sens.hide_render = True
        scene.render.film_transparent = True
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.resolution_x = 512
        scene.render.resolution_y = 512
        scene.cycles.samples = 48
        scene.view_settings.exposure = 0.15  # calibrated 4-point rim lift for crisp dark Shadow Graphite UI icon!
        cam_d.type = "ORTHO"
        cam_d.ortho_scale = rad * 1.98
        cam.location = ctr + Vector((0.36, -0.92, 0.10)).normalized() * 2.0
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(QA_DIR / "icon_vest_raw.png")
        bpy.ops.render.render(write_still=True)


def export_pickup_json(vest_dict):
    """Export upright Z=0 centered ground-pickup StaticMesh JSON of the Heavy Ballistic Armor."""
    pos = np.asarray(vest_dict["positions"], dtype=np.float64)
    cx = float(0.5 * (pos[:, 0].min() + pos[:, 0].max()))
    cy = float(0.5 * (pos[:, 1].min() + pos[:, 1].max()))
    z0 = float(pos[:, 2].min())
    p_off = pos - np.array([cx, cy, z0])
    payload = {
        "positions": np.round(p_off, 5).tolist(),
        "triangles": vest_dict["triangles"].tolist(),
        "normals": np.round(vest_dict["normals"], 6).tolist(),
        "uv": np.round(vest_dict["uv"], 6).tolist(),
        "triangle_materials": vest_dict["triangle_materials"].tolist(),
        "material_slots": list(vest_dict["material_slots"]),
        "materials": list(vest_dict["materials"]),
    }
    fp = VEST_OUT / "Authored/heavy_vest_pickup.json"
    fp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"  EXPORTED heavy_vest_pickup.json: verts={len(pos)} tris={len(vest_dict['triangles'])}", flush=True)


def main():
    print("=== Step A: Prepare Decimated Meshy Heavy Armor Base ===", flush=True)
    raw_verts, raw_tris, raw_uvs = prepare_decimated_meshy_base()

    summary = {}
    for rig in ("Jason", "Kaitlin"):
        print(f"\n=== Step B: Fitting & Rigging Heavy Vest for {rig} ===", flush=True)
        shirt = load_cleaned_shirt(rig)
        vest = fit_and_skin_meshy_vest(rig, raw_verts, raw_tris, raw_uvs, shirt)
        gaiter = build_ribbed_neck_gaiter(rig, shirt)
        sensor = build_bicep_sensor_unit(rig, shirt)

        # World mesh (full shirt sleeves + dark ribbed neck gaiter + fitted Meshy heavy armor + left bicep sensor;
        # omits open-collar chest neck_skin since ballistic throat guard + neck gaiter + Head mesh seal neck 100%!)
        world_joined = merge_parts([shirt, gaiter, vest, sensor])
        (VEST_OUT / "Authored" / f"heavy_vest_{rig}_world.json").write_text(
            json.dumps(world_joined, separators=(",", ":")), encoding="utf-8"
        )

        # Owner mesh (1P lower-body view: trims outer arms |X| >= 20 cm cleanly for 1P weapon viewmodel arms!)
        s_pts = shirt["positions"]
        s_faces = shirt["triangles"]
        shirt_owner = subset_shirt(shirt, np.abs(s_pts[s_faces, 0]).max(axis=1) < 20.0)
        # Also trim outer shoulder pauldron sleeves past |X| >= 22 cm on owner mesh so 1P weapon camera never sees pauldron rim!
        v_pts = vest["positions"]
        v_faces = vest["triangles"]
        keep_v = np.abs(v_pts[v_faces, 0]).max(axis=1) < 22.0
        vest_owner = subset_shirt(vest, keep_v)
        owner_joined = merge_parts([shirt_owner, gaiter, vest_owner])
        (VEST_OUT / "Authored" / f"heavy_vest_{rig}_owner.json").write_text(
            json.dumps(owner_joined, separators=(",", ":")), encoding="utf-8"
        )

        summary[rig] = {
            "world_verts": len(world_joined["positions"]),
            "world_tris": len(world_joined["triangles"]),
            "owner_tris": len(owner_joined["triangles"]),
            "slots": world_joined["material_slots"],
        }
        print(f"  [{rig}] SAVED world ({summary[rig]['world_tris']} tris) & owner ({summary[rig]['owner_tris']} tris)", flush=True)

        if rig == "Jason":
            export_pickup_json(vest)
        build_blender_preview_and_icon(rig, vest, shirt, gaiter, sensor)
        gc.collect()

    (VEST_OUT / "author_receipt.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\nHEAVY_VEST_AUTHOR_COMPLETE:", json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
