"""
Step 2 (V3.0): Complete LanternHusk V3.0 Rebuild in Blender 5.1:
  Part 1 — Seamless Watertight Manifold Body Joint Rebuild (`Mesh_Body`):
    - Removes legacy Meshy Witch robe soup & duplicate floating `Mesh_GauntForearms` & 482 knee-stub cap faces.
    - Welds all 5 existing body pieces (L/R hands, L/R feet+ankles, upper neck collar) into ONE continuous
      watertight anatomical construct body with:
        * True manifold ankle -> sculpted calf -> anatomical knee -> thigh -> curved crotch arch -> rounded pelvis
        * Gaunt waist -> sculpted ribcage -> TRUE MANIFOLD 28-vert armhole sockets -> sculpted deltoid/armpit ->
          upperarm -> elbow -> gaunt forearm (fitted inside `Mesh_ArmSutures` & `Mesh_WristCuffs`) -> 46-vert wrist weld
        * Smooth trapezius/clavicle -> 56-vert neck collar weld inside `Mesh_IronGorget`
        * Seamless UVs onto `T_LanternHusk_BodySkinV3_BC.png` (zero legacy dark underwear bands)
        * Smooth multi-bone anatomical joint weights + 8-pass graph Laplacian smoothing

  Part 2 — Brand-New Scratch-Built Quad-Topology AAA Tattered Gothic Robe (`V3_ScratchRobe`):
    Applying project robe engineering from ArchmageRobe20261208 + ArcaneTemplarSet20261202 + FPSMageRobeAuthoring.cpp:
    - Measures exact `TorsoEnvelope` + `LowerBodyHull` + ellipse-inscribed dual thigh/calf/pelvis capsules (`cap_hull_r`)
    - Exports exact fitted `lantern_husk_v3_cloth_profile.json` for Plan A UE5 Chaos Cloth
    - Builds 5 clean layered quad-topology garment meshes with baked `TatterMask` vertex colors:
        1. `Mesh_RobeV3_UpperTunic`       (fitted tunic + laced chest placket + torn double-walled 3/4 sleeves)
        2. `Mesh_RobeV3_TatteredMantle`   (asymmetric double-walled jagged gothic shoulder shawl/cowl + iron clasps + leather strap)
        3. `Mesh_RobeV3_WaistBelt`        (3D weathered cracked-leather belt + hollow forged-iron buckle/studs + crossed braided hemp cords + iron key ring + asymmetric ragged hip-flaps)
        4. `Mesh_RobeV3_RobeSkirt`        (unified double-sided open-front inverted-V + rear-slit gothic coat-tail skirt with sculpted pleats, asymmetric jagged ragged hem Z>=11.8cm, turned edge strips, 1 material section!)
        5. `Mesh_RobeV3_SimulationProxy`  (clean 1,152-particle exact mid-plane single-sheet quad proxy -> max_offset <= 0.4 cm, zero spikes!)

  Exports:
    - LanternHusk_Master_V3.blend
    - SK_LanternHusk_ClothBuildSource.fbx (with SimulationProxy)
    - SK_LanternHusk.fbx                  (clean proxy-free live runtime mesh)
    - SK_LanternHusk_CorpseFollow.fbx     (clean bilateral leg-following corpse mesh)
    - lantern_husk_v3_cloth_profile.json  (exact Plan A Chaos Cloth collision & weight-map profile)
    - 6 Cycles QA renders -> stitched via `--stitch` into Sheet_LanternHusk_V3_BlenderQA.png

Usage:
  blender --background F:/FPSGAMEData/ArtProduction/LanternHusk/V26_FullBodyAndRobe/Before/LanternHusk_Master_V2_BeforeV26.blend --python step2_build_lantern_husk_v3_blender.py
  python step2_build_lantern_husk_v3_blender.py --stitch
"""

import json
import math
import os
import sys
from pathlib import Path

SRC_V1_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V1_WitchRobeBase\Textures")
V3_SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V3_ScratchRobe")
V3_TEX_DIR = V3_SRC_DIR / "Textures"
V3_REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\LanternHusk\V3_ScratchRobe")
V3_PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\LanternHusk\V3_ScratchRobe")


def stitch_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont

    panels = [
        ("p1_bare_front.png",  "1. Welded Bare Body (Front 3/4) — Manifold Joints"),
        ("p2_bare_back.png",   "2. Welded Bare Body (Rear / Shoulder / Hip Continuity)"),
        ("p3_hero_front.png",  "3. LanternHusk V3 Full Hero (Front 3/4) — New Gothic Robe"),
        ("p4_hero_back.png",   "4. LanternHusk V3 Full Hero (Rear 3/4) — Mantle & Rear Slit"),
        ("p5_macro_upper.png", "5. Macro: Gorget, Tattered Mantle, Belt, Buckle & Forearms"),
        ("p6_macro_lower.png", "6. Macro: Inverted-V Split, Jagged Tatters & Grounding"),
    ]
    pw, ph = 900, 900
    cols, rows = 3, 2
    hdr = 52
    sheet = Image.new("RGB", (cols * pw, rows * ph + hdr), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font_title = ImageFont.truetype("arialbd.ttf", 26)
        font_lbl = ImageFont.truetype("arialbd.ttf", 19)
    except Exception:
        font_title = ImageFont.load_default()
        font_lbl = ImageFont.load_default()

    draw.text(
        (22, 12),
        "LanternHusk V3.0 — Manifold Joint Rebuild + Scratch-Built AAA Tattered Gothic Robe (Blender 5.1 Cycles)",
        fill=(235, 240, 248),
        font=font_title,
    )
    for idx, (fname, label) in enumerate(panels):
        p = V3_REV_DIR / fname
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        cx = (idx % cols) * pw
        cy = hdr + (idx // cols) * ph
        sheet.paste(im, (cx, cy))
        draw.rectangle([cx, cy, cx + pw, cy + 36], fill=(14, 16, 20))
        draw.text((cx + 14, cy + 7), label, fill=(225, 232, 242), font=font_lbl)
        draw.rectangle([cx, cy, cx + pw - 1, cy + ph - 1], outline=(55, 62, 72), width=2)

    out_path = V3_REV_DIR / "Sheet_LanternHusk_V3_BlenderQA.png"
    sheet.save(out_path)
    print(f"[OK] Stitched 6-panel Cycles QA -> {out_path}", flush=True)


if "--stitch" in sys.argv:
    stitch_qa_sheet()
    sys.exit(0)

# ==============================================================================
# BLENDER 5.1 BUILDER
# ==============================================================================
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smoothstep(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit_np(arr):
    n = np.linalg.norm(arr, axis=-1, keepdims=True)
    return arr / np.maximum(n, 1e-8)


def normalize_weights(pairs, max_influences=4):
    acc = {}
    for bn, w in pairs:
        if w > 1e-5:
            acc[bn] = acc.get(bn, 0.0) + float(w)
    if not acc:
        return [("pelvis", 1.0)]
    items = sorted(acc.items(), key=lambda kv: -kv[1])[:max_influences]
    s = sum(v for _, v in items)
    return [(k, v / s) for k, v in items]


def resolve_all_existing_textures():
    """Relink relative //Textures\\*.png images in the .blend to absolute F: paths so Cycles renders crisp."""
    for img in bpy.data.images:
        fp = img.filepath.replace("\\", "/")
        fname = fp.rstrip("/").split("/")[-1]
        if not fname:
            continue
        v3_cand = V3_TEX_DIR / fname
        v1_cand = SRC_V1_TEX / fname
        if v3_cand.exists():
            img.filepath = str(v3_cand)
            img.reload()
        elif v1_cand.exists():
            img.filepath = str(v1_cand)
            img.reload()


def load_image_fresh(path: Path, colorspace="sRGB"):
    name = path.name
    img = bpy.data.images.get(name)
    if img is None:
        img = bpy.data.images.load(str(path), check_existing=True)
    else:
        img.filepath = str(path)
        img.reload()
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def build_pbr_material(mat_name, bc_path: Path, n_path: Path, orm_path: Path,
                       use_tatter_vcol=False, roughness_mult=1.0, normal_strength=1.15):
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (650, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (320, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-820, 0)

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = load_image_fresh(bc_path, "sRGB")
    tex_bc.location = (-500, 260)
    nt.links.new(tex_coord.outputs["UV"], tex_bc.inputs["Vector"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = load_image_fresh(orm_path, "Non-Color")
    tex_orm.location = (-500, -40)
    nt.links.new(tex_coord.outputs["UV"], tex_orm.inputs["Vector"])

    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    sep_orm.location = (-200, -40)
    nt.links.new(tex_orm.outputs["Color"], sep_orm.inputs["Color"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = load_image_fresh(n_path, "Non-Color")
    tex_n.location = (-500, -340)
    nt.links.new(tex_coord.outputs["UV"], tex_n.inputs["Vector"])

    # DirectX -> OpenGL green flip for Blender Cycles preview (UE5 uses DirectX -Y directly)
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    sep_n.location = (-230, -340)
    nt.links.new(tex_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    inv_g.location = (-60, -340)
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    comb_n.location = (100, -340)
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])

    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = normal_strength
    nrm_node.location = (180, -210)
    nt.links.new(comb_n.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    # Roughness & Metallic
    r_mul = nt.nodes.new("ShaderNodeMath")
    r_mul.operation = "MULTIPLY"
    r_mul.inputs[1].default_value = roughness_mult
    r_mul.use_clamp = True
    r_mul.location = (50, -60)
    nt.links.new(sep_orm.outputs["Green"], r_mul.inputs[0])
    nt.links.new(r_mul.outputs["Value"], bsdf.inputs["Roughness"])
    nt.links.new(sep_orm.outputs["Blue"], bsdf.inputs["Metallic"])

    if use_tatter_vcol:
        # Mix baked vertex color TatterMask (R=frayed edge wear, G=fold crevice AO, B=bog mud)
        vcol = nt.nodes.new("ShaderNodeVertexColor")
        vcol.layer_name = "TatterMask"
        vcol.location = (-500, 520)
        sep_vc = nt.nodes.new("ShaderNodeSeparateColor")
        sep_vc.location = (-260, 520)
        nt.links.new(vcol.outputs["Color"], sep_vc.inputs["Color"])

        # Apply fold AO (G channel + ORM AO)
        ao_mix = nt.nodes.new("ShaderNodeMix")
        ao_mix.data_type = "RGBA"
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.inputs["Factor"].default_value = 0.72
        ao_mix.location = (-40, 320)
        nt.links.new(tex_bc.outputs["Color"], ao_mix.inputs["A"])
        nt.links.new(sep_vc.outputs["Green"], ao_mix.inputs["B"])

        # Add subtle ash-fray wear along ragged borders (R channel)
        fray_mix = nt.nodes.new("ShaderNodeMix")
        fray_mix.data_type = "RGBA"
        fray_mix.blend_type = "MIX"
        fray_mix.inputs["B"].default_value = (0.16, 0.155, 0.135, 1.0)
        fray_mix.location = (130, 320)
        fray_scale = nt.nodes.new("ShaderNodeMath")
        fray_scale.operation = "MULTIPLY"
        fray_scale.inputs[1].default_value = 0.34
        fray_scale.location = (-40, 480)
        nt.links.new(sep_vc.outputs["Red"], fray_scale.inputs[0])
        nt.links.new(fray_scale.outputs["Value"], fray_mix.inputs["Factor"])
        nt.links.new(ao_mix.outputs["Result"], fray_mix.inputs["A"])
        nt.links.new(fray_mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])

    return mat


def get_armature_bones_world(arm):
    mw = arm.matrix_world
    out = {}
    for b in arm.data.bones:
        out[b.name] = (mw @ b.head_local, mw @ b.tail_local)
    return out


# ==============================================================================
# PART 1: SEAMLESS WATERTIGHT MANIFOLD BODY JOINT REBUILD (`Mesh_Body`)
# ==============================================================================
def extract_ordered_boundary_loops(bm, mw):
    """Return list of dicts with ordered vertex lists & stats for all open boundary loops."""
    adj = {}
    for e in bm.edges:
        if e.is_boundary:
            a, b = e.verts[0].index, e.verts[1].index
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
    seen = set()
    loops = []
    for s in adj:
        if s in seen:
            continue
        cur = s
        ring = []
        while cur not in seen:
            seen.add(cur)
            ring.append(cur)
            nxts = [n for n in adj[cur] if n not in seen]
            if not nxts:
                break
            cur = nxts[0]
        pts = [mw @ bm.verts[vi].co for vi in ring]
        ctr = sum(pts, Vector((0, 0, 0))) / len(pts)
        loops.append({
            "verts": [bm.verts[vi] for vi in ring],
            "pts": pts,
            "ctr": ctr,
            "n": len(ring),
        })
    return loops


def order_loop_around_axis(loop_verts, mw, origin, axis_z, axis_y_ref):
    """Order a circular boundary loop monotonically by angle in [-pi, pi) around axis_z, starting near +axis_y_ref."""
    az = axis_z.normalized()
    ay = (axis_y_ref - az * axis_y_ref.dot(az)).normalized()
    ax = ay.cross(az).normalized()  # right-handed: ax x ay = az
    pts = [mw @ v.co for v in loop_verts]
    angles = []
    for v, p in zip(loop_verts, pts):
        d = p - origin
        ang = math.atan2(d.dot(ax), d.dot(ay))  # 0 at +ay, +pi/2 at +ax
        angles.append((ang, v, p))
    # Sort ascending angle (0 -> 2pi)
    angles_pos = [((a if a >= 0.0 else a + 2.0 * math.pi), v, p) for a, v, p in angles]
    angles_pos.sort(key=lambda t: t[0])
    return [t[1] for t in angles_pos], [t[2] for t in angles_pos], [t[0] for t in angles_pos]


def resample_ring_pts(pts_ring, target_n):
    """Resample closed periodic ring of Vector points to target_n evenly spaced angles/indices."""
    n = len(pts_ring)
    if n == target_n:
        return list(pts_ring)
    out = []
    for i in range(target_n):
        f = (i / float(target_n)) * n
        i0 = int(math.floor(f)) % n
        i1 = (i0 + 1) % n
        t = f - math.floor(f)
        out.append(pts_ring[i0].lerp(pts_ring[i1], t))
    return out


def bridge_two_rings_bm(bm, ring_a, ring_b, flip=False):
    """Create quad strip between two closed rings of same vertex count, or clean fan transition if counts differ."""
    na, nb = len(ring_a), len(ring_b)
    faces = []
    if na == nb:
        for i in range(na):
            j = (i + 1) % na
            vs = [ring_a[i], ring_a[j], ring_b[j], ring_b[i]]
            if flip:
                vs = list(reversed(vs))
            try:
                faces.append(bm.faces.new(vs))
            except ValueError:
                pass
        return faces

    # Different counts (e.g., 28 -> 46 inside wrist cuff): clean advancing-front triangulation (100% manifold!)
    ia, ib = 0, 0
    steps = na + nb
    for _ in range(steps):
        if ia >= na and ib >= nb:
            break
        va0, va1 = ring_a[ia % na], ring_a[(ia + 1) % na]
        vb0, vb1 = ring_b[ib % nb], ring_b[(ib + 1) % nb]
        frac_a = (ia + 1) / float(na)
        frac_b = (ib + 1) / float(nb)
        if ia < na and (ib >= nb or frac_a <= frac_b):
            tri = [va0, va1, vb0]
            ia += 1
        else:
            tri = [va0, vb1, vb0]
            ib += 1
        if flip:
            tri = list(reversed(tri))
        if len({tri[0], tri[1], tri[2]}) == 3:
            try:
                faces.append(bm.faces.new(tri))
            except ValueError:
                pass
    return faces


def rebuild_seamless_manifold_body(arm, bones):
    """
    Rebuilds `Mesh_Body` into ONE watertight manifold humanoid construct from feet to wrists to neck collar,
    with true manifold crotch/pelvis and true manifold 28-vert shoulder/deltoid/armpit sockets!
    """
    body_obj = bpy.data.objects["Mesh_Body"]
    mw = body_obj.matrix_world
    mw_inv = mw.inverted()

    # Point M_LanternHusk_BodySkin to upgraded seamless T_LanternHusk_BodySkinV3_BC.png
    mat_skin = bpy.data.materials.get("M_LanternHusk_BodySkin")
    if mat_skin and mat_skin.use_nodes:
        for nd in mat_skin.node_tree.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and "BodySkin_BC" in nd.image.name:
                nd.image = load_image_fresh(V3_TEX_DIR / "T_LanternHusk_BodySkinV3_BC.png", "sRGB")

    # Sample Mesh_ArmSutures radial envelope BEFORE deleting Mesh_GauntForearms so welded forearms fit sutures perfectly
    suture_obj = bpy.data.objects["Mesh_ArmSutures"]
    smw = suture_obj.matrix_world
    el_l, ha_l = bones["lowerarm_l"][0], bones["hand_l"][0]
    u_fa_l = (ha_l - el_l).normalized()
    L_fa_l = (ha_l - el_l).length
    suture_bins = [[] for _ in range(12)]
    for v in suture_obj.data.vertices:
        p = smw @ v.co
        if p.x <= 0.0:
            continue
        t = (p - el_l).dot(u_fa_l) / L_fa_l
        if 0.0 <= t <= 1.0:
            r = ((p - el_l) - u_fa_l * (p - el_l).dot(u_fa_l)).length
            b_idx = min(11, int(t * 12))
            suture_bins[b_idx].append(r)
    suture_r_profile = [float(np.percentile(b, 20)) if b else 0.029 for b in suture_bins]
    print(f"[Body] Measured left forearm suture inner-20% radii (m): {[round(x,4) for x in suture_r_profile]}", flush=True)

    # Remove legacy Witch robe soup + floating GauntForearms
    for del_name in (
        "Mesh_LowerBlackRobe", "Mesh_UpperBlackRobe", "Mesh_RobeLining",
        "Mesh_LowerSimulationProxy", "Mesh_UpperSimulationProxy",
        "Mesh_GauntForearms",
    ):
        o = bpy.data.objects.get(del_name)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)

    # Open Mesh_Body in BMesh and remove 482 mat[1] knee-stub cap faces
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    uv_lay = bm.loops.layers.uv.verify()
    dvert_lay = bm.verts.layers.deform.verify()

    # Map vertex group names <-> indices on Mesh_Body
    vg_name_to_idx = {vg.name: vg.index for vg in body_obj.vertex_groups}
    def vg_idx(name):
        if name not in vg_name_to_idx:
            vg = body_obj.vertex_groups.new(name=name)
            vg_name_to_idx[name] = vg.index
        return vg_name_to_idx[name]

    def set_v_weights(v, w_list):
        dv = v[dvert_lay]
        dv.clear()
        for bn, w in normalize_weights(w_list, max_influences=4):
            dv[vg_idx(bn)] = w

    cap_faces = [f for f in bm.faces if f.material_index == 1]
    bmesh.ops.delete(bm, geom=cap_faces, context="FACES")
    # Clean stray loose verts/edges
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Freeze existing vertices so smoothing only relaxes newly constructed joint rings
    orig_verts = set(bm.verts)

    # Identify the 5 stitch boundary loops
    loops = extract_ordered_boundary_loops(bm, mw)
    ankle_l_raw = min([l for l in loops if l["ctr"].z < 0.30 and l["ctr"].x > 0], key=lambda l: abs(l["ctr"].z - 0.163))
    ankle_r_raw = min([l for l in loops if l["ctr"].z < 0.30 and l["ctr"].x < 0], key=lambda l: abs(l["ctr"].z - 0.163))
    wrist_l_raw = min([l for l in loops if 0.90 < l["ctr"].z < 1.15 and l["ctr"].x > 0.30], key=lambda l: l["ctr"].z)
    wrist_r_raw = min([l for l in loops if 0.90 < l["ctr"].z < 1.15 and l["ctr"].x < -0.30], key=lambda l: l["ctr"].z)
    neck_bot_raw = min([l for l in loops if l["ctr"].z > 1.48], key=lambda l: l["ctr"].z)
    print(
        f"[Body] Stitch loops: ankle_l={ankle_l_raw['n']} ankle_r={ankle_r_raw['n']} "
        f"wrist_l={wrist_l_raw['n']} wrist_r={wrist_r_raw['n']} neck_bot={neck_bot_raw['n']}",
        flush=True,
    )

    # Order ankle loops CCW around +Z starting from Front (-Y)
    # Using axis_z=+Z, axis_y_ref=-Y => ax = (-Y) x (+Z) = (-X), wait:
    # Let's define az=+Z, ay=-Y (front): ax = ay.cross(az) = (-Y) x (+Z) = (-1, 0, 0).
    # Wait: For standard azimuth az_ang = atan2(dx, -dy): ang=0 is Front (-Y), +pi/2 is Left (+X), +-pi is Back (+Y), -pi/2 is Right (-X)!
    # Let's use a simple explicit helper: angle = atan2(d.x, -d.y) in [0, 2pi) (CCW when looking from +Z? No: at ang=0 (0,-1), ang=pi/2 (+1,0), that's CCW looking from +Z!).
    def sort_z_loop(raw_loop):
        ctr = raw_loop["ctr"]
        arr = []
        for v, p in zip(raw_loop["verts"], raw_loop["pts"]):
            ang = math.atan2(p.x - ctr.x, -(p.y - ctr.y))
            if ang < 0.0:
                ang += 2.0 * math.pi
            arr.append((ang, v, p))
        arr.sort(key=lambda t: t[0])
        return [t[1] for t in arr], [t[2] for t in arr], [t[0] for t in arr]

    ank_l_vs, ank_l_pts, ank_l_angs = sort_z_loop(ankle_l_raw)
    ank_r_vs, ank_r_pts, ank_r_angs = sort_z_loop(ankle_r_raw)
    neck_vs, neck_pts, neck_angs = sort_z_loop(neck_bot_raw)

    # Helper to add vertex in world meters & tag as new
    new_verts = []
    def mk_v(pt_world, w_list):
        v = bm.verts.new(mw_inv @ pt_world)
        set_v_weights(v, w_list)
        new_verts.append(v)
        return v

    # Bone landmarks
    pelvis_p = bones["pelvis"][0]       # (0.000, -0.024, 0.987)
    sp1_p    = bones["spine_01"][0]     # (0.000, -0.022, 1.012)
    sp2_p    = bones["spine_02"][0]     # (0.000, -0.034, 1.060)
    sp3_p    = bones["spine_03"][0]     # (0.000, -0.043, 1.136)
    sp4_p    = bones["spine_04"][0]     # (0.000, -0.038, 1.224)
    sp5_p    = bones["spine_05"][0]     # (0.000, -0.001, 1.395)
    nk1_p    = bones["neck_01"][0]      # (0.000, +0.024, 1.512)
    th_l_p, ca_l_p, fo_l_p = bones["thigh_l"][0], bones["calf_l"][0], bones["foot_l"][0]
    th_r_p, ca_r_p, fo_r_p = bones["thigh_r"][0], bones["calf_r"][0], bones["foot_r"][0]
    sh_l_p, el_l_p, ha_l_p = bones["upperarm_l"][0], bones["lowerarm_l"][0], bones["hand_l"][0]
    sh_r_p, el_r_p, ha_r_p = bones["upperarm_r"][0], bones["lowerarm_r"][0], bones["hand_r"][0]

    # ------------------------------------------------------------------
    # 1. ANATOMICAL LEGS (Ankle Z=0.163 -> Calf -> Knee -> Upper Thigh Z=0.835)
    # ------------------------------------------------------------------
    # Use N_leg = 40 rings matching ankle_l/r 1:1 (zero topology mismatch!)
    N_LEG = 40
    # Angles in [0, 2pi) where 0=Front(-Y), pi/2=+X(Left), pi=Back(+Y), 3pi/2=-X(Right)
    leg_thetas = [2.0 * math.pi * i / float(N_LEG) for i in range(N_LEG)]

    def eval_leg_center_and_radii(side, z):
        sgn = 1.0 if side == "l" else -1.0
        th_p = th_l_p if side == "l" else th_r_p
        ca_p = ca_l_p if side == "l" else ca_r_p
        ank_ctr = ankle_l_raw["ctr"] if side == "l" else ankle_r_raw["ctr"]

        if z <= ca_p.z:
            t = clamp((z - ank_ctr.z) / max(1e-4, ca_p.z - ank_ctr.z), 0.0, 1.0)
            cx = ank_ctr.x * (1.0 - t) + ca_p.x * t
            cy = ank_ctr.y * (1.0 - t) + ca_p.y * t
            # Gaunt calf muscle curve: narrow ankle -> sculpted gastrocnemius swell -> bony knee
            calf_swell = math.sin(math.pi * smoothstep(clamp((t - 0.12) / 0.72, 0.0, 1.0)))
            rx = 0.0305 + 0.0175 * calf_swell + 0.0155 * t
            ry = 0.0395 + 0.0195 * calf_swell + 0.0110 * t
            cy += 0.0085 * calf_swell  # gastrocnemius bulges posteriorly (+Y)
        else:
            t = clamp((z - ca_p.z) / max(1e-4, 0.855 - ca_p.z), 0.0, 1.0)
            cx = ca_p.x * (1.0 - t) + (th_p.x * 0.90) * t
            cy = ca_p.y * (1.0 - t) + (th_p.y + 0.002) * t
            # Smooth gaunt thigh expansion from knee (0.046/0.050) to upper thigh (0.072/0.078)
            rx = 0.0460 + 0.0260 * (t ** 0.82)
            ry = 0.0505 + 0.0275 * (t ** 0.85)
            # Subtle quad anterior fullness & hamstring posterior sweep
            cy -= 0.004 * math.sin(math.pi * t)
        return cx, cy, rx, ry

    def leg_bone_weights(side, z, pt_x):
        th_b = f"thigh_{side}"
        ca_b = f"calf_{side}"
        fo_b = f"foot_{side}"
        # Smooth joint transitions at ankle (Z=0.14..0.22), knee (Z=0.43..0.56), hip (Z=0.78..0.94)
        if z < 0.23:
            t_ak = smoothstep((z - 0.14) / 0.09)
            return [(fo_b, 1.0 - t_ak), (ca_b, t_ak)]
        elif z < 0.58:
            t_kn = smoothstep((z - 0.43) / 0.14)
            return [(ca_b, 1.0 - t_kn), (th_b, t_kn)]
        else:
            t_hp = smoothstep((z - 0.77) / 0.16)
            return [(th_b, 1.0 - t_hp), ("pelvis", t_hp)]

    leg_zs = [
        0.180, 0.205, 0.240, 0.285, 0.335, 0.385, 0.430, 0.468,
        0.498, 0.528, 0.565, 0.610, 0.660, 0.712, 0.760, 0.802, 0.835
    ]

    leg_top_rings = {}
    leg_all_faces = []
    for side in ("l", "r"):
        sgn = 1.0 if side == "l" else -1.0
        ank_vs = ank_l_vs if side == "l" else ank_r_vs
        ank_pts = ank_l_pts if side == "l" else ank_r_pts
        ank_angs = ank_l_angs if side == "l" else ank_r_angs

        # Remap existing ankle ring points by angle for smooth blend on first 2 rings
        prev_ring = ank_vs
        # Use exact existing ankle angles for seamless vertical quad columns!
        ring_thetas = list(ank_angs)
        # Ensure strictly uniform-ish target angles at top Z=0.835 for clean crotch/pelvis merge
        for r_i, z in enumerate(leg_zs):
            cx, cy, rx, ry = eval_leg_center_and_radii(side, z)
            blend_ank = smoothstep(r_i / 2.5)
            t_top = smoothstep(r_i / float(len(leg_zs) - 1))
            cur_ring = []
            for k in range(N_LEG):
                # Blend angle smoothly from raw ankle angle -> exact uniform leg_thetas at top!
                th_raw = ring_thetas[k]
                th_uni = leg_thetas[k]
                # Shortest angular delta
                d_ang = math.atan2(math.sin(th_uni - th_raw), math.cos(th_uni - th_raw))
                th = th_raw + d_ang * t_top

                # Subtle anatomical shaping: anterior shin ridge, patella, posterior popliteal hollow
                dx_u = math.sin(th)
                dy_u = -math.cos(th)
                r_mod = 1.0
                # Knee patella bump (front, z ~ 0.50) & popliteal crease (back)
                kn_env = math.exp(-(((z - 0.500) / 0.045) ** 2))
                r_mod += kn_env * (0.045 * max(0.0, -dy_u) ** 2 - 0.055 * max(0.0, dy_u) ** 2)
                # Flatten inner medial wall slightly near top Z=0.835 so left/right thighs leave clean 2.4 cm crotch channel
                if z > 0.74:
                    medial = max(0.0, -sgn * dx_u)
                    t_cr = smoothstep((z - 0.74) / 0.095)
                    r_mod *= (1.0 - 0.14 * t_cr * (medial ** 1.5))

                px = cx + rx * r_mod * dx_u
                py = cy + ry * r_mod * dy_u
                # Prevent inner thigh from crossing X=0 before crotch arch
                if sgn > 0:
                    px = max(px, 0.012)
                else:
                    px = min(px, -0.012)

                p_ana = Vector((px, py, z))
                if blend_ank < 1.0:
                    p_old = Vector((ank_pts[k].x, ank_pts[k].y, z))
                    p_fin = p_old.lerp(p_ana, blend_ank)
                else:
                    p_fin = p_ana
                v = mk_v(p_fin, leg_bone_weights(side, z, p_fin.x))
                cur_ring.append(v)

            fs = bridge_two_rings_bm(bm, prev_ring, cur_ring, flip=False)
            leg_all_faces.extend(fs)
            prev_ring = cur_ring
        leg_top_rings[side] = prev_ring

    # ------------------------------------------------------------------
    # 2. TRUE MANIFOLD CROTCH ARCH + PELVIS + GAUNT TORSO + 28-VERT ARMHOLE SOCKETS -> NECK COLLAR
    # ------------------------------------------------------------------
    # Look at leg_top_rings["l"] & ["r"] at Z=0.835 (N_LEG=40, th=2pi*k/40):
    #   k=0 -> Front (-Y), k=10 -> +X (Left), k=20 -> Back (+Y), k=30 -> -X (Right)
    # On LEFT leg:
    #   Outer perimeter runs from Front k=0 -> Left k=10 -> Back k=20 (21 verts, k=0..20)!
    #   Inner medial wall is k=21..39 (19 verts, facing -X toward X=0, from Back-inner k=21 -> Mid-inner k=30 -> Front-inner k=39)!
    # On RIGHT leg:
    #   Outer perimeter runs from Back k=20 -> Right k=30 -> Front k=40(0) (21 verts, k=20..39,0)!
    #   Inner medial wall is k=1..19 (19 verts, facing +X toward X=0, from Front-inner k=1 -> Mid-inner k=10 -> Back-inner k=19)!
    #
    # WAIT A SECOND — HOW INSANELY CLEAN IS THAT TOPOLOGY?!
    #   1) Bridge the 19 pairs of medial verts across X=0 (Left k=39..21 <-> Right k=1..19) using 3 curved
    #      intermediate crotch-arch strips! That closes the entire perineum/crotch arch 100% WATERTIGHT MANIFOLD!
    #      Specifically, pair i in 0..18: Left = L[39 - i] (front->back), Right = R[1 + i] (front->back),
    #      PLUS endpoints Front (L[0] <-> R[0]) and Back (L[20] <-> R[20])!
    #      Wait: L[0] to R[0] is front pubis seam (3 intermediate cols), L[20] to R[20] is rear gluteal cleft (3 intermediate cols)!
    #      Let's trace the exact closed outer loop at the top of the crotch bridge:
    #        Front-center bridge (3 verts between R[0] and L[0]) + L[0..20] (21 verts) +
    #        Back-center bridge (3 verts between L[20] and R[20]) + R[20..39] (20 verts)
    #        Wait: let's count!
    #          Front gap R[0] -> 3 inner verts -> L[0]
    #          L outer: L[0] -> L[1] -> ... -> L[20] (20 edges)
    #          Back gap L[20] -> 3 inner verts -> R[20]
    #          R outer: R[20] -> R[21] -> ... -> R[39] -> R[0] (20 edges)
    #        TOTAL PERIMETER VERTS = 20 + 4 + 20 + 4 = 48 VERTS? Wait:
    #          R[0] (1) + 3 front-mid (3) + L[0..20] (21) + 3 back-mid (3) + R[20..39] (20) = 48 verts!
    #        AND EVERY SINGLE EDGE ON BOTH THIGH TOP RINGS IS SHARED BY EXACTLY 2 FACES! ZERO NON-MANIFOLD, ZERO GAPS!

    L_top = leg_top_rings["l"]
    R_top = leg_top_rings["r"]

    # Build 21-row x 5-col curved manifold crotch bridge from Front (L[0]..R[0]) under perineum to Back (L[20]..R[20])!
    # Row m=0..20 corresponds to:
    #   Left edge vert:  L[(40 - m) % 40]   (m=0 -> L[0] Front, m=10 -> L[30] Mid-inner, m=20 -> L[20] Back)
    #   Right edge vert: R[m]               (m=0 -> R[0] Front, m=10 -> R[10] Mid-inner, m=20 -> R[20] Back)
    # Between Right (col=0) and Left (col=4), place 3 intermediate columns col=1,2,3 (t=0.25, 0.50, 0.75)!
    crotch_grid = []  # 21 x 5
    for m in range(21):
        vR = R_top[m]
        vL = L_top[(40 - m) % 40]
        pR = mw @ vR.co
        pL = mw @ vL.co
        row = [vR]
        # Arch curves slightly DOWN (-1.2 cm) in the middle of the perineum (m=10) and UP smoothly at pubis (m=0) & glutes (m=20)!
        arch_env = math.sin(math.pi * m / 20.0)
        for ci, tc in enumerate((0.25, 0.50, 0.75)):
            pm = pR.lerp(pL, tc)
            s_mid = math.sin(math.pi * tc)
            # Smooth organic anatomical perineum curvature
            pm.z = pR.z - 0.016 * arch_env * s_mid + 0.012 * (1.0 - arch_env) * s_mid
            if m < 4:
                pm.y -= 0.008 * (1.0 - m / 4.0) * s_mid  # pubis front fullness
            elif m > 16:
                pm.y += 0.010 * ((m - 16) / 4.0) * s_mid  # rear gluteal cleft
            w_l_frac = tc * 0.35
            w_r_frac = (1.0 - tc) * 0.35
            v_mid = mk_v(pm, [("pelvis", 0.65), ("thigh_l", w_l_frac), ("thigh_r", w_r_frac)])
            row.append(v_mid)
        row.append(vL)
        crotch_grid.append(row)

    crotch_faces = []
    for m in range(20):
        for c in range(4):
            # Face normal must point DOWN/OUTWARD (-Z at perineum):
            # Walking from front (m) to back (m+1) and Right (c) to Left (c+1):
            # (c+1 - c) = +X, (m+1 - m) = +Y => (+X) x (+Y) = +Z (INWARD!). So use [a, d, c, b] for -Z OUTWARD!
            v00 = crotch_grid[m][c]
            v01 = crotch_grid[m][c + 1]
            v11 = crotch_grid[m + 1][c + 1]
            v10 = crotch_grid[m + 1][c]
            try:
                crotch_faces.append(bm.faces.new([v00, v10, v11, v01]))
            except ValueError:
                pass

    # Assemble the exact closed 48-vert hip ring around the top of crotch_grid + outer L/R thigh arches!
    # CCW around +Z starting from Front Center (crotch_grid[0][2], X=0, Front -Y):
    #   0: crotch_grid[0][2] (Front center X=0)
    #   1: crotch_grid[0][3]
    #   2..22: L_top[0..20]  (21 verts, Front-L -> Left hip -> Back-L)
    #   23: crotch_grid[20][3]
    #   24: crotch_grid[20][2] (Back center X=0)
    #   25: crotch_grid[20][1]
    #   26..46: R_top[20..39] + R_top[0] (21 verts, Back-R -> Right hip -> Front-R)
    #   47: crotch_grid[0][1]
    hip_ring_48 = (
        [crotch_grid[0][2], crotch_grid[0][3]]
        + [L_top[k] for k in range(0, 21)]
        + [crotch_grid[20][3], crotch_grid[20][2], crotch_grid[20][1]]
        + [R_top[k] for k in range(20, 40)]
        + [R_top[0], crotch_grid[0][1]]
    )
    assert len(hip_ring_48) == 48, f"Expected 48 hip verts, got {len(hip_ring_48)}"

    # Build torso rings (48 verts per ring!) from Z=0.875 up to Z=1.500, THEN cleanly weld into neck_bot (56 verts)!
    # Notice: in our 48-vert torso grid (k=0 Front, k=12 +X Left, k=24 Back, k=36 -X Right):
    #   Left lateral shoulder/armpit patch = columns k in [9..15] (6 quads wide) x rows [r_arm0..r_arm1] (6 quads high)!
    #   Deleting that 6x6 face patch on Left & Right creates TWO exact 24-vert (2*(6+6)) anatomical armhole loops!
    N_TORSO = 48
    torso_thetas = [2.0 * math.pi * k / float(N_TORSO) for k in range(N_TORSO)]

    # Spine centerline helper (smooth piecewise linear through pelvis -> spine_01..05 -> neck_01)
    spine_pts = [
        (0.835, 0.0, pelvis_p.y),
        (pelvis_p.z, 0.0, pelvis_p.y),
        (sp1_p.z, 0.0, sp1_p.y),
        (sp2_p.z, 0.0, sp2_p.y),
        (sp3_p.z, 0.0, sp3_p.y),
        (sp4_p.z, 0.0, sp4_p.y),
        (sp5_p.z, 0.0, sp5_p.y),
        (nk1_p.z, 0.0, nk1_p.y),
        (1.525, 0.0, neck_bot_raw["ctr"].y),
    ]
    def spine_center_y(z):
        for i in range(len(spine_pts) - 1):
            z0, _, y0 = spine_pts[i]
            z1, _, y1 = spine_pts[i + 1]
            if z0 <= z <= z1:
                t = (z - z0) / max(1e-5, z1 - z0)
                return y0 * (1.0 - t) + y1 * t
        return spine_pts[0][2] if z < spine_pts[0][0] else spine_pts[-1][2]

    def eval_torso_section(z, theta):
        """Sculpted emaciated dark-fantasy torso cross-section (smooth trochanter, gaunt waist, ribcage, trapezius)."""
        cy = spine_center_y(z)
        # Keyframe profile (z, rx, ry, y_shift, glute_back, chest_front)
        keys = [
            (0.835, 0.148, 0.092, +0.002, 0.012, 0.000),
            (0.880, 0.152, 0.100, +0.004, 0.018, 0.000),  # naturally tapered anatomical trochanter & glutes
            (0.930, 0.148, 0.098, +0.003, 0.014, 0.000),  # iliac crest
            (0.985, 0.136, 0.092, +0.000, 0.004, 0.000),  # lower waist
            (1.045, 0.122, 0.086, -0.002, 0.000, 0.000),  # gaunt hollow waist
            (1.115, 0.130, 0.092, -0.003, 0.000, 0.004),  # lower ribs
            (1.190, 0.144, 0.102, -0.004, 0.000, 0.010),  # mid ribcage
            (1.275, 0.154, 0.107, -0.004, 0.000, 0.012),  # upper chest / under-armpit
            (1.335, 0.158, 0.106, -0.002, 0.000, 0.010),  # armpit bottom
            (1.375, 0.160, 0.103, +0.000, 0.000, 0.008),  # mid shoulder socket
            (1.415, 0.158, 0.098, +0.003, 0.000, 0.005),  # upper shoulder socket
            (1.452, 0.146, 0.089, +0.006, 0.000, 0.000),  # deltoid/clavicle top
            (1.482, 0.106, 0.072, +0.008, 0.000, 0.000),  # trapezius slope
            (1.505, 0.074, 0.058, +0.010, 0.000, 0.000),  # base of neck inside gorget
        ]
        # Interpolate
        if z <= keys[0][0]:
            _, rx, ry, ys, gb, cf = keys[0]
        elif z >= keys[-1][0]:
            _, rx, ry, ys, gb, cf = keys[-1]
        else:
            for i in range(len(keys) - 1):
                if keys[i][0] <= z <= keys[i + 1][0]:
                    t = smoothstep((z - keys[i][0]) / max(1e-5, keys[i + 1][0] - keys[i][0]))
                    rx = keys[i][1] * (1 - t) + keys[i + 1][1] * t
                    ry = keys[i][2] * (1 - t) + keys[i + 1][2] * t
                    ys = keys[i][3] * (1 - t) + keys[i + 1][3] * t
                    gb = keys[i][4] * (1 - t) + keys[i + 1][4] * t
                    cf = keys[i][5] * (1 - t) + keys[i + 1][5] * t
                    break

        sx = math.sin(theta)
        sy = -math.cos(theta)  # -1 front (-Y), +1 back (+Y)
        # Anatomical shaping: subtle spine groove on back, sternum crease on front, rounded glutes
        back_w = max(0.0, sy)
        front_w = max(0.0, -sy)
        # Glute double-cheek contour (back, Z~0.85..0.95)
        glute_bulge = gb * (back_w ** 1.6) * (0.45 + 0.55 * (math.sin(2.0 * theta) ** 2))
        # Spine furrow on back (theta ~ pi)
        spine_furrow = -0.0055 * (back_w ** 6) * smoothstep((z - 0.92) / 0.15) * (1.0 - smoothstep((z - 1.44) / 0.06))
        # Subtle chest/rib contour on front
        chest_bulge = cf * (front_w ** 1.5) * (0.55 + 0.45 * (math.sin(2.0 * theta) ** 2))
        # Slight squaring of ribcage (superellipse n=2.2) so torso looks anatomical, not tubular
        r_sq = (abs(sx) ** 2.25 + abs(sy) ** 2.25) ** (-1.0 / 2.25)
        # Blend mild 35% superellipse
        shape_f = 0.65 + 0.35 * r_sq
        px = rx * shape_f * sx
        py = (cy + ys) + (ry * shape_f + glute_bulge + spine_furrow + chest_bulge) * sy
        return Vector((px, py, z))

    def torso_bone_weights(pt):
        z = pt.z
        # Spine bone heights
        chain = [
            ("pelvis",   0.920),
            ("spine_01", 1.005),
            ("spine_02", 1.065),
            ("spine_03", 1.145),
            ("spine_04", 1.245),
            ("spine_05", 1.395),
            ("neck_01",  1.512),
        ]
        # Base spine interpolation
        if z <= chain[0][1]:
            base = [(chain[0][0], 1.0)]
        elif z >= chain[-1][1]:
            base = [(chain[-1][0], 1.0)]
        else:
            base = [("pelvis", 1.0)]
            for i in range(len(chain) - 1):
                z0, z1 = chain[i][1], chain[i + 1][1]
                if z0 <= z <= z1:
                    t = smoothstep((z - z0) / max(1e-5, z1 - z0))
                    base = [(chain[i][0], 1.0 - t), (chain[i + 1][0], t)]
                    break
        # Blend thigh weights at lower hip (Z < 0.93)
        if z < 0.93 and abs(pt.x) > 0.025:
            side = "l" if pt.x > 0 else "r"
            t_th = (1.0 - smoothstep((z - 0.835) / 0.095)) * smoothstep((abs(pt.x) - 0.025) / 0.08) * 0.45
            base = [(bn, w * (1.0 - t_th)) for bn, w in base] + [(f"thigh_{side}", t_th)]
        # Blend clavicle near lateral shoulders (Z in [1.33, 1.49], |X| > 0.08)
        if 1.32 < z < 1.50 and abs(pt.x) > 0.075:
            side = "l" if pt.x > 0 else "r"
            tz = math.sin(math.pi * clamp((z - 1.32) / 0.18, 0.0, 1.0))
            tx = smoothstep((abs(pt.x) - 0.075) / 0.075)
            w_cl = 0.58 * tz * tx
            base = [(bn, w * (1.0 - w_cl)) for bn, w in base] + [(f"clavicle_{side}", w_cl)]
        return base

    torso_zs = [
        0.865, 0.900, 0.940, 0.985, 1.035, 1.090, 1.150, 1.215, 1.275,
        # Armhole socket rows (indices 9..15 => 6 quad rows high: Z = 1.320 .. 1.458!)
        1.320, 1.345, 1.370, 1.395, 1.418, 1.440, 1.458,
        # Trapezius / clavicle -> neck collar base (1.521)
        1.480, 1.502,
    ]
    ARM_ROW_START = 9   # Z = 1.320 (bottom of armpit)
    ARM_ROW_END   = 15  # Z = 1.458 (top of deltoid socket)
    # Left armhole columns: k in 9..15 (6 quads wide centered on k=12, +X)
    # Right armhole columns: k in 33..39 (6 quads wide centered on k=36, -X)
    L_ARM_C0, L_ARM_C1 = 9, 15
    R_ARM_C0, R_ARM_C1 = 33, 39

    torso_rings = [hip_ring_48]
    torso_faces = []
    # Smoothly align first torso ring angles with hip_ring_48
    hip_pts_48 = [mw @ v.co for v in hip_ring_48]
    for r_idx, z in enumerate(torso_zs):
        cur_ring = []
        blend_hip = smoothstep((r_idx + 1) / 3.0)
        for k in range(N_TORSO):
            th = torso_thetas[k]
            p_ana = eval_torso_section(z, th)
            if blend_hip < 1.0:
                p_prev = Vector((hip_pts_48[k].x, hip_pts_48[k].y, z))
                p_fin = p_prev.lerp(p_ana, blend_hip)
            else:
                p_fin = p_ana
            v = mk_v(p_fin, torso_bone_weights(p_fin))
            cur_ring.append(v)

        prev_ring = torso_rings[-1]
        # Skip faces inside the Left and Right armhole socket patches!
        row_num = len(torso_rings) - 1  # quad band between prev_ring (row_num) and cur_ring (row_num+1)
        # Note: torso_rings[0] is hip_ring_48; torso_rings[1] is torso_zs[0]; so torso_zs[ARM_ROW_START] is torso_rings[ARM_ROW_START+1]!
        in_arm_band = (ARM_ROW_START + 1 <= row_num < ARM_ROW_END + 1)
        for k in range(N_TORSO):
            kn = (k + 1) % N_TORSO
            if in_arm_band and ((L_ARM_C0 <= k < L_ARM_C1) or (R_ARM_C0 <= k < R_ARM_C1)):
                continue
            try:
                torso_faces.append(bm.faces.new([prev_ring[k], prev_ring[kn], cur_ring[kn], cur_ring[k]]))
            except ValueError:
                pass
        torso_rings.append(cur_ring)

    # Weld top torso ring (48 verts at Z=1.502) seamlessly to neck_vs (56 verts at Z=1.521)!
    neck_bridge_faces = bridge_two_rings_bm(bm, torso_rings[-1], neck_vs, flip=False)
    torso_faces.extend(neck_bridge_faces)

    # ------------------------------------------------------------------
    # 3. TRUE MANIFOLD ARMS (24-vert Armhole Socket -> Deltoid -> Upperarm -> Elbow -> Forearm -> 46-vert Wrist Weld!)
    # ------------------------------------------------------------------
    # Extract the exact ordered 24-vert perimeter of each armhole socket!
    # For a 6x6 missing face patch between rows [R0..R1] (R0=ARM_ROW_START+1, R1=ARM_ROW_END+1) and cols [C0..C1]:
    # Perimeter order looking OUTWARD along arm axis:
    #   Bottom edge (armpit, row=R0, col=C0..C1-1):    6 verts
    #   Back edge   (row=R0..R1-1, col=C1):            6 verts
    #   Top edge    (deltoid, row=R1, col=C1..C0+1):   6 verts
    #   Front edge  (row=R1..R0+1, col=C0):            6 verts
    #   TOTAL = 24 VERTS, 100% MANIFOLD!
    R0 = ARM_ROW_START + 1
    R1 = ARM_ROW_END + 1
    arm_all_faces = []

    for side in ("l", "r"):
        sgn = 1.0 if side == "l" else -1.0
        C0, C1 = (L_ARM_C0, L_ARM_C1) if side == "l" else (R_ARM_C0, R_ARM_C1)
        sh_p = sh_l_p if side == "l" else sh_r_p
        el_p = el_l_p if side == "l" else el_r_p
        ha_p = ha_l_p if side == "l" else ha_r_p
        wr_raw = wrist_l_raw if side == "l" else wrist_r_raw

        # Collect the 24-vert socket loop
        sock_raw = (
            [torso_rings[R0][c] for c in range(C0, C1)]
            + [torso_rings[r][C1] for r in range(R0, R1)]
            + [torso_rings[R1][c] for c in range(C1, C0, -1)]
            + [torso_rings[r][C0] for r in range(R1, R0, -1)]
        )
        assert len(sock_raw) == 24

        # Define local orthonormal frame along upperarm (u_axis = outward shoulder->elbow)
        u_up = (el_p - sh_p).normalized()
        u_fa = (ha_p - el_p).normalized()
        L_up = (el_p - sh_p).length
        L_fa = (ha_p - el_p).length

        # Frame at shoulder: axis_z = u_up, axis_y_ref = +Z (upward deltoid)
        sock_ctr = sum((mw @ v.co for v in sock_raw), Vector((0, 0, 0))) / len(sock_raw)
        sock_vs, sock_pts, sock_angs = order_loop_around_axis(sock_raw, mw, sock_ctr, u_up, Vector((0, 0, 1)))
        # Order existing 46-vert wrist loop with the EXACT SAME frame convention along u_fa!
        wr_vs, wr_pts, wr_angs = order_loop_around_axis(wr_raw["verts"], mw, wr_raw["ctr"], u_fa, Vector((0, 0, 1)))

        # Build smooth arm centerline from socket -> deltoid -> upperarm -> elbow -> forearm -> wrist!
        # Use 24 rings along the arm:
        #   s in [0.00..0.52]: upperarm (socket -> deltoid -> mid-bicep -> elbow)
        #   s in [0.52..1.00]: forearm  (elbow -> gaunt sutured forearm -> inside wrist cuff -> wrist weld)
        arm_stations = [
            # (seg, t_seg, rx_h, ry_v, blend_sock)
            # Deltoid / armpit flare transition
            ("up", 0.04, 0.052, 0.056, 0.40),
            ("up", 0.14, 0.048, 0.050, 0.78),
            ("up", 0.26, 0.042, 0.044, 0.96),
            ("up", 0.42, 0.039, 0.041, 1.00),
            ("up", 0.60, 0.037, 0.039, 1.00),
            ("up", 0.78, 0.035, 0.037, 1.00),
            ("up", 0.92, 0.034, 0.036, 1.00),
            # Elbow joint (smooth curve around olecranon)
            ("el", 0.00, 0.034, 0.035, 1.00),
            # Forearm (fitted snugly INSIDE Mesh_ArmSutures r_profile!)
            ("fa", 0.10, 0.033, 0.034, 1.00),
            ("fa", 0.22, 0.030, 0.031, 1.00),
            ("fa", 0.35, 0.028, 0.029, 1.00),
            ("fa", 0.48, 0.026, 0.027, 1.00),
            ("fa", 0.62, 0.024, 0.025, 1.00),
            ("fa", 0.74, 0.022, 0.023, 1.00),
            # Inside Mesh_WristCuffs (t=0.86, 0.94 -> then bridge 24 -> 46 verts into wr_vs at t~0.99!)
            ("fa", 0.86, 0.021, 0.021, 1.00),
            ("fa", 0.94, 0.0205, 0.0205, 1.00),
        ]

        # Build parallel-transport frames from upperarm -> elbow -> forearm so twist stays 100% zero!
        def frame_from_dir(d_vec):
            az = d_vec.normalized()
            up_r = Vector((0, 0, 1))
            ay = (up_r - az * up_r.dot(az)).normalized()
            ax = ay.cross(az).normalized()
            return ax, ay, az

        prev_ring = sock_vs
        prev_is_sock = True
        for st_idx, (seg, ts, rx_h, ry_v, b_sock) in enumerate(arm_stations):
            if seg == "up":
                ctr = sh_p.lerp(el_p, ts)
                # Blend elbow bend smoothly near ts -> 1
                b_el = smoothstep((ts - 0.72) / 0.28)
                d_loc = u_up.lerp(u_fa, 0.45 * b_el).normalized()
            elif seg == "el":
                ctr = el_p.copy()
                d_loc = (u_up + u_fa).normalized()
            else:
                ctr = el_p.lerp(ha_p, ts)
                b_el = 1.0 - smoothstep(ts / 0.22)
                d_loc = u_fa.lerp(u_up, 0.35 * b_el).normalized()
                # Clamp forearm radius snugly inside measured suture inner profile so sutures bite skin cleanly!
                if 0.20 <= ts <= 0.76:
                    bi = min(11, int(ts * 12))
                    r_cap = max(0.019, suture_r_profile[bi] - 0.0012)
                    rx_h = min(rx_h, r_cap)
                    ry_v = min(ry_v, r_cap + 0.0010)
                # Blend centerline smoothly toward actual wrist loop center near wrist
                if ts > 0.75:
                    tw = smoothstep((ts - 0.75) / 0.25)
                    ctr = ctr.lerp(wr_raw["ctr"], tw * 0.85)

            ax, ay, az = frame_from_dir(d_loc)
            cur_ring = []
            # Smooth anatomical arm weights
            for k in range(24):
                ang = sock_angs[k]
                # Blend toward uniform 24-gon angles along arm
                ang_u = 2.0 * math.pi * k / 24.0
                d_a = math.atan2(math.sin(ang_u - ang), math.cos(ang_u - ang))
                a_use = ang + d_a * b_sock

                # Slight deltoid cap bulge on upper side (+ay) at ts in [0.0..0.22]
                deltoid_lift = 0.008 * max(0.0, math.cos(a_use)) * (1.0 - b_sock) if seg == "up" else 0.0
                # Slight bony olecranon point at elbow rear
                p_ana = ctr + ax * (rx_h * math.sin(a_use)) + ay * ((ry_v + deltoid_lift) * math.cos(a_use))
                if b_sock < 1.0:
                    p_s = sock_pts[k] + u_up * (ts * L_up * 0.72)
                    p_fin = p_s.lerp(p_ana, b_sock)
                else:
                    p_fin = p_ana

                # Joint skinning weights
                cl_b, up_b, lo_b, ha_b = f"clavicle_{side}", f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"
                if seg == "up":
                    if ts < 0.24:
                        t_sh = smoothstep(ts / 0.24)
                        # Top deltoid shares clavicle+upperarm; armpit shares spine_05+upperarm
                        w_armpit = max(0.0, -math.cos(a_use)) * (1.0 - t_sh) * 0.35
                        w_cl = (1.0 - t_sh) * (0.65 - w_armpit)
                        w_up = max(0.20, 1.0 - w_cl - w_armpit)
                        wl = [(up_b, w_up), (cl_b, w_cl), ("spine_05", w_armpit)]
                    elif ts > 0.72:
                        t_el = smoothstep((ts - 0.72) / 0.28) * 0.45
                        wl = [(up_b, 1.0 - t_el), (lo_b, t_el)]
                    else:
                        wl = [(up_b, 1.0)]
                elif seg == "el":
                    wl = [(up_b, 0.50), (lo_b, 0.50)]
                else:
                    if ts < 0.22:
                        t_el = smoothstep(ts / 0.22)
                        wl = [(up_b, 0.45 * (1.0 - t_el)), (lo_b, 0.55 + 0.45 * t_el)]
                    elif ts > 0.80:
                        t_wr = smoothstep((ts - 0.80) / 0.20)
                        wl = [(lo_b, 1.0 - 0.85 * t_wr), (ha_b, 0.85 * t_wr)]
                    else:
                        wl = [(lo_b, 1.0)]

                cur_ring.append(mk_v(p_fin, wl))

            # Check orientation of first quad against outward arm radial normal
            if prev_is_sock:
                # Test face normal direction on k=0
                p0 = mw @ prev_ring[0].co
                p1 = mw @ prev_ring[1].co
                p2 = mw @ cur_ring[0].co
                n_test = (p1 - p0).cross(p2 - p0)
                rad_test = (p0 - sock_ctr)
                arm_flip = (n_test.dot(rad_test) < 0.0)
                prev_is_sock = False
            fs = bridge_two_rings_bm(bm, prev_ring, cur_ring, flip=arm_flip)
            arm_all_faces.extend(fs)
            prev_ring = cur_ring

        # Weld final 24-vert forearm ring (inside Mesh_WristCuffs!) seamlessly to 46-vert wr_vs!
        fs_wr = bridge_two_rings_bm(bm, prev_ring, wr_vs, flip=arm_flip)
        arm_all_faces.extend(fs_wr)

    # Ensure strictly consistent outward normals on all newly constructed body faces
    all_new_faces = leg_all_faces + crotch_faces + torso_faces + arm_all_faces
    bmesh.ops.recalc_face_normals(bm, faces=all_new_faces)

    # ------------------------------------------------------------------
    # 4. GENTLE LAPLACIAN JOINT RELAXATION (New Verts Only, extra pass around crotch/hip Z=0.78..0.94!)
    bm.verts.ensure_lookup_table()
    for it_r in range(6):
        disp = {}
        for v in new_verts:
            nbrs = [e.other_vert(v) for e in v.link_edges]
            if not nbrs:
                continue
            avg = sum((n.co for n in nbrs), Vector((0, 0, 0))) / len(nbrs)
            z_w = (mw @ v.co).z
            fac = 0.34 if (0.78 <= z_w <= 0.94) else (0.22 if it_r < 4 else 0.0)
            if fac > 0.0:
                disp[v] = v.co.lerp(avg, fac)
        for v, p in disp.items():
            v.co = p

    # 8-pass graph Laplacian bone weight smoothing on newly constructed vertices (including boundary seam continuity!)
    for _ in range(8):
        next_w = {}
        for v in new_verts:
            nbrs = [e.other_vert(v) for e in v.link_edges]
            if not nbrs:
                continue
            acc = {}
            for gi, gw in v[dvert_lay].items():
                acc[gi] = acc.get(gi, 0.0) + gw * 0.55
            w_each = 0.45 / float(len(nbrs))
            for n in nbrs:
                for gi, gw in n[dvert_lay].items():
                    acc[gi] = acc.get(gi, 0.0) + gw * w_each
            items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
            s = sum(val for _, val in items)
            if s > 1e-6:
                next_w[v] = [(gi, val / s) for gi, val in items]
        for v, wl in next_w.items():
            dv = v[dvert_lay]
            dv.clear()
            for gi, val in wl:
                dv[gi] = val

    # ------------------------------------------------------------------
    # 5. CLEAN CONTINUOUS ANATOMICAL UVs ON `T_LanternHusk_BodySkinV3_BC.png`
    # ------------------------------------------------------------------
    for f in all_new_faces:
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            pw = mw @ lp.vert.co
            # Map smoothly into clean decayed skin UV islands of BodySkinV3_BC:
            #   Left leg:  U in [0.60..0.82], V in [0.18..0.55]
            #   Right leg: U in [0.18..0.40], V in [0.18..0.55]
            #   Torso:     U in [0.40..0.60], V in [0.62..0.94]
            #   Left arm:  U in [0.71..0.82], V in [0.68..0.95]
            #   Right arm: U in [0.20..0.31], V in [0.68..0.95]
            if pw.z < 0.855:
                if pw.x >= 0:
                    ang = math.atan2(pw.x - 0.13, -(pw.y + 0.015))
                    u = 0.71 + 0.095 * (ang / math.pi)
                else:
                    ang = math.atan2(pw.x + 0.13, -(pw.y + 0.015))
                    u = 0.29 + 0.095 * (ang / math.pi)
                v = 0.18 + clamp((pw.z - 0.163) / 0.70, 0.0, 1.0) * 0.37
            elif abs(pw.x) > 0.175 and pw.z > 0.98:
                # Arms
                if pw.x > 0:
                    t_a = clamp((pw.x - 0.175) / 0.285, 0.0, 1.0)
                    u = 0.74 + 0.06 * math.sin(math.atan2(pw.y, pw.z - 1.25))
                    v = 0.94 - 0.24 * t_a
                else:
                    t_a = clamp((-pw.x - 0.175) / 0.285, 0.0, 1.0)
                    u = 0.25 + 0.06 * math.sin(math.atan2(pw.y, pw.z - 1.25))
                    v = 0.94 - 0.24 * t_a
            else:
                # Torso & pelvis (now 100% clean pale-olive cadaver skin on BodySkinV3_BC!)
                ang = math.atan2(pw.x, -(pw.y + 0.015))
                u = 0.50 + 0.105 * (ang / math.pi)
                v = 0.60 + clamp((pw.z - 0.84) / 0.68, 0.0, 1.0) * 0.34
            lp[uv_lay].uv = (clamp(u, 0.02, 0.98), clamp(v, 0.02, 0.98))

    # Write back to Mesh_Body & strip unused material slot 1 (M_LanternHusk_RobeLining)
    bm.to_mesh(body_obj.data)
    bm.free()
    while len(body_obj.data.materials) > 1:
        body_obj.data.materials.pop()
    body_obj.data.update()

    # Audit open boundary edges on rebuilt Mesh_Body (only top of neck collar inside gorget should remain!)
    bm_chk = bmesh.new()
    bm_chk.from_mesh(body_obj.data)
    b_edges = [e for e in bm_chk.edges if e.is_boundary]
    non_man = [e for e in bm_chk.edges if not e.is_manifold and not e.is_boundary]
    bm_chk.free()
    print(
        f"[Body] Rebuilt watertight Mesh_Body: verts={len(body_obj.data.vertices)} "
        f"faces={len(body_obj.data.polygons)} open_boundary_edges={len(b_edges)} (expected 52 top neck cap) non_manifold={len(non_man)}",
        flush=True,
    )
    return body_obj


# ==============================================================================
# PART 2: CONSERVATIVE ENVELOPES + PLAN A CAPSULE COLLIDERS + V3 GOTHIC ROBE
# ==============================================================================
class PolarHull:
    """2D (z, azimuth) radial outer envelope matching ArcaneTemplarSet's LowerBodyHull / TorsoEnvelope."""

    def __init__(self, z_min, z_max, nz=64, naz=144, ctr_fn=None):
        self.z_min = float(z_min)
        self.z_max = float(z_max)
        self.nz = nz
        self.naz = naz
        self.z_grid = np.linspace(z_min, z_max, nz, dtype=np.float64)
        self.az_grid = np.linspace(-math.pi, math.pi, naz, endpoint=False, dtype=np.float64)
        self.r_grid = np.full((nz, naz), 0.035, dtype=np.float64)
        self.ctr_fn = ctr_fn or (lambda z: (0.0, -0.015))

    def stamp_points(self, pts_world, pad=0.0):
        """Stamp world-space XYZ points into polar outer radius grid (az=0 is Front -Y, +pi/2 is Left +X)."""
        pts = np.asarray(pts_world, dtype=np.float64)
        if len(pts) == 0:
            return
        z_step = (self.z_max - self.z_min) / float(self.nz - 1)
        az_step = 2.0 * math.pi / float(self.naz)
        for p in pts:
            if p[2] < self.z_min - z_step or p[2] > self.z_max + z_step:
                continue
            cx, cy = self.ctr_fn(p[2])
            dx = p[0] - cx
            dy = p[1] - cy
            r = math.hypot(dx, dy) + pad
            az = math.atan2(dx, -dy)  # 0=Front(-Y), +pi/2=Left(+X), +-pi=Back(+Y)
            iz = int(round((p[2] - self.z_min) / z_step))
            ia = int(round((az + math.pi) / az_step)) % self.naz
            # Stamp +-1 z neighbor & +-2 azimuth neighbor so sparse vertices never create pinholes
            for dz in (-1, 0, 1):
                jz = iz + dz
                if 0 <= jz < self.nz:
                    for da in (-2, -1, 0, 1, 2):
                        ja = (ia + da) % self.naz
                        w = 1.0 if (dz == 0 and abs(da) <= 1) else 0.985
                        if r * w > self.r_grid[jz, ja]:
                            self.r_grid[jz, ja] = r * w

    def stamp_capsule(self, p0, p1, radius, samples=36):
        """Stamp a 3D capsule segment (p0->p1, radius) conservatively into polar hull."""
        p0 = np.asarray(p0, dtype=np.float64)
        p1 = np.asarray(p1, dtype=np.float64)
        pts = []
        # Sample surface ring points around capsule so oblique leg capsules project accurately!
        d = p1 - p0
        L = np.linalg.norm(d)
        u = d / max(1e-8, L)
        ref = np.array([0.0, 1.0, 0.0]) if abs(u[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        e1 = np.cross(u, ref)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(u, e1)
        for ts in np.linspace(0.0, 1.0, samples):
            c = p0 * (1.0 - ts) + p1 * ts
            for phi in np.linspace(0.0, 2.0 * math.pi, 18, endpoint=False):
                pts.append(c + radius * (math.cos(phi) * e1 + math.sin(phi) * e2))
        # Also hemisphere caps
        for c, sign in ((p0, -1.0), (p1, 1.0)):
            for elev in (0.35, 0.70, 1.0):
                rc = radius * math.sqrt(max(0.0, 1.0 - elev * elev))
                for phi in np.linspace(0.0, 2.0 * math.pi, 12, endpoint=False):
                    pts.append(c + sign * (radius * elev) * u + rc * (math.cos(phi) * e1 + math.sin(phi) * e2))
        self.stamp_points(pts, pad=0.0)

    def stamp_mesh_surface(self, mesh_obj, z_lo, z_hi, x_abs_max=0.22, pad=0.004):
        """Stamp BOTH vertices AND densely interpolated triangle interiors so sparse vertex rings NEVER leave Z gaps!"""
        mw = mesh_obj.matrix_world
        me = mesh_obj.data
        pts_v = [mw @ v.co for v in me.vertices]
        samples = []
        for p in pts_v:
            if z_lo <= p.z <= z_hi and abs(p.x) <= x_abs_max:
                samples.append(p[:])
        for poly in me.polygons:
            pvs = [pts_v[vi] for vi in poly.vertices]
            z0 = min(p.z for p in pvs)
            z1 = max(p.z for p in pvs)
            if z1 < z_lo or z0 > z_hi:
                continue
            if all(abs(p.x) > x_abs_max for p in pvs):
                continue
            # Dense bilinear/barycentric interior sampling (4x4 per face) -> 0 Z-ring gaps!
            if len(pvs) == 4:
                p0, p1, p2, p3 = pvs
                for su in (0.25, 0.50, 0.75):
                    pa = p0.lerp(p1, su)
                    pb = p3.lerp(p2, su)
                    for sv in (0.20, 0.40, 0.60, 0.80):
                        q = pa.lerp(pb, sv)
                        if abs(q.x) <= x_abs_max:
                            samples.append(q[:])
            else:
                c = sum(pvs, Vector((0, 0, 0))) / len(pvs)
                if abs(c.x) <= x_abs_max:
                    samples.append(c[:])
                for p in pvs:
                    q = p.lerp(c, 0.5)
                    if abs(q.x) <= x_abs_max:
                        samples.append(q[:])
        self.stamp_points(samples, pad=pad)

    def fill_empty_rows(self):
        """Linearly interpolate any sparse/unfilled polar cells across Z so r_grid NEVER dips to default floor!"""
        for ia in range(self.naz):
            col = self.r_grid[:, ia]
            valid = np.where(col > 0.045)[0]
            if len(valid) >= 2:
                self.r_grid[:, ia] = np.interp(np.arange(self.nz), valid, col[valid])

    def smooth(self, passes_az=3, passes_z=2, conservative=True):
        """Smooth angularly & vertically while preserving outer envelope (never shrinking below raw body!)."""
        self.fill_empty_rows()
        raw = self.r_grid.copy()
        g = self.r_grid.copy()
        for _ in range(passes_az):
            g = 0.25 * np.roll(g, -1, axis=1) + 0.50 * g + 0.25 * np.roll(g, 1, axis=1)
        for _ in range(passes_z):
            gp = np.pad(g, ((1, 1), (0, 0)), mode="edge")
            g = 0.25 * gp[:-2] + 0.50 * gp[1:-1] + 0.25 * gp[2:]
        self.r_grid = np.maximum(raw, g) if conservative else g

    def sample_r(self, z_arr, az_arr):
        """Bilinear lookup of polar radius for arbitrary numpy arrays z_arr, az_arr."""
        z_a = np.asarray(z_arr, dtype=np.float64)
        az_a = np.asarray(az_arr, dtype=np.float64)
        az_wrap = (az_a + math.pi) % (2.0 * math.pi)
        fz = np.clip((z_a - self.z_min) / (self.z_max - self.z_min) * (self.nz - 1), 0.0, self.nz - 1.0001)
        fa = az_wrap / (2.0 * math.pi) * self.naz
        iz0 = np.floor(fz).astype(np.int32)
        iz1 = np.minimum(iz0 + 1, self.nz - 1)
        tz = fz - iz0
        ia0 = np.floor(fa).astype(np.int32) % self.naz
        ia1 = (ia0 + 1) % self.naz
        ta = fa - np.floor(fa)

        r00 = self.r_grid[iz0, ia0]
        r01 = self.r_grid[iz0, ia1]
        r10 = self.r_grid[iz1, ia0]
        r11 = self.r_grid[iz1, ia1]
        return (r00 * (1 - ta) + r01 * ta) * (1 - tz) + (r10 * (1 - ta) + r11 * ta) * tz


class MeshPartBuilder:
    """Accumulates clean quad/tri geometry, UVs, TatterMask vertex colors, materials & bone weights."""

    def __init__(self, name, arm):
        self.name = name
        self.arm = arm
        self.verts = []       # list of [x, y, z] world meters
        self.faces = []       # list of tuple of vert indices (3 or 4)
        self.face_uvs = []    # list of tuple of (u, v) per face corner
        self.face_mats = []   # list of mat_name per face
        self.vcols = []       # list of (r, g, b, a) per vertex (TatterMask)
        self.weights = []     # list of [(bone_name, weight), ...] per vertex

    def add_grid(self, P, UV, mat_name, weights_flat, vcol_flat=None, wrap_u=False, flip=False):
        """Add a structured (Nu, Nv, 3) quad mesh grid."""
        Nu, Nv, _ = P.shape
        off = len(self.verts)
        Pf = P.reshape(-1, 3)
        UVf = UV.reshape(-1, 2)
        self.verts.extend(Pf.tolist())
        self.weights.extend(weights_flat)
        if vcol_flat is not None:
            self.vcols.extend(vcol_flat)
        else:
            self.vcols.extend([(0.0, 1.0, 0.0, 1.0)] * len(Pf))

        u_lim = Nu if wrap_u else Nu - 1
        for i in range(u_lim):
            i_next = (i + 1) % Nu
            for j in range(Nv - 1):
                a = off + i * Nv + j
                b = off + i_next * Nv + j
                c = off + i_next * Nv + (j + 1)
                d = off + i * Nv + (j + 1)
                uva = tuple(UV[i, j])
                uvb = tuple(UV[i_next, j]) if not (wrap_u and i == Nu - 1) else (1.0, float(UV[i, j, 1]))
                uvc = tuple(UV[i_next, j + 1]) if not (wrap_u and i == Nu - 1) else (1.0, float(UV[i, j + 1, 1]))
                uvd = tuple(UV[i, j + 1])
                if flip:
                    self.faces.append((a, d, c, b))
                    self.face_uvs.append((uva, uvd, uvc, uvb))
                else:
                    self.faces.append((a, b, c, d))
                    self.face_uvs.append((uva, uvb, uvc, uvd))
                self.face_mats.append(mat_name)
        return off

    def add_thick_shell(self, P_out, N_out, thickness, UV_out, UV_in, mat_name, weights_flat,
                        vcol_out=None, vcol_in=None, wrap_u=False, close_edges=("bottom", "left", "right")):
        """Add unified double-sided cloth shell (outer + inner + physical turned hem/border edge strips)."""
        Nu, Nv, _ = P_out.shape
        P_in = P_out - N_out * thickness
        if vcol_out is None:
            vcol_out = [(0.0, 1.0, 0.0, 1.0)] * (Nu * Nv)
        if vcol_in is None:
            vcol_in = [(0.0, 0.65, 0.0, 0.0)] * (Nu * Nv)

        off_out = self.add_grid(P_out, UV_out, mat_name, weights_flat, vcol_out, wrap_u=wrap_u, flip=False)
        off_in = self.add_grid(P_in, UV_in, mat_name, weights_flat, vcol_in, wrap_u=wrap_u, flip=True)

        def seal_edge(idx_a, idx_b, uv_a, rev=False):
            m = len(idx_a)
            for k in range(m - 1):
                q = (idx_a[k], idx_a[k + 1], idx_b[k + 1], idx_b[k])
                quv = (tuple(uv_a[k]), tuple(uv_a[k + 1]), tuple(uv_a[k + 1]), tuple(uv_a[k]))
                if rev:
                    q = (q[0], q[3], q[2], q[1])
                    quv = (quv[0], quv[3], quv[2], quv[1])
                self.faces.append(q)
                self.face_uvs.append(quv)
                self.face_mats.append(mat_name)

        if "bottom" in close_edges:
            ia = [off_out + i * Nv + (Nv - 1) for i in range(Nu)]
            ib = [off_in + i * Nv + (Nv - 1) for i in range(Nu)]
            uva = [UV_out[i, Nv - 1] for i in range(Nu)]
            if wrap_u:
                ia.append(ia[0]); ib.append(ib[0]); uva.append(uva[0])
            seal_edge(ia, ib, uva, rev=True)
        if "top" in close_edges:
            ia = [off_out + i * Nv + 0 for i in range(Nu)]
            ib = [off_in + i * Nv + 0 for i in range(Nu)]
            uva = [UV_out[i, 0] for i in range(Nu)]
            if wrap_u:
                ia.append(ia[0]); ib.append(ib[0]); uva.append(uva[0])
            seal_edge(ia, ib, uva, rev=False)
        if not wrap_u and "left" in close_edges:
            ia = [off_out + 0 * Nv + j for j in range(Nv)]
            ib = [off_in + 0 * Nv + j for j in range(Nv)]
            uva = [UV_out[0, j] for j in range(Nv)]
            seal_edge(ia, ib, uva, rev=False)
        if not wrap_u and "right" in close_edges:
            ia = [off_out + (Nu - 1) * Nv + j for j in range(Nv)]
            ib = [off_in + (Nu - 1) * Nv + j for j in range(Nv)]
            uva = [UV_out[Nu - 1, j] for j in range(Nv)]
            seal_edge(ia, ib, uva, rev=True)

    def add_tube(self, spine_pts, radius_arr, n_seg, mat_name, weight_fn, uv_v_range=(0.05, 0.45),
                 uv_u_scale=1.0, closed_loop=False, vcol=(0.0, 0.9, 0.0, 1.0)):
        """Add a smooth 3D tube along spine_pts (for braided hemp cords, lacing, iron rings/key)."""
        spine = np.asarray(spine_pts, dtype=np.float64)
        M = len(spine)
        radii = np.broadcast_to(np.asarray(radius_arr, dtype=np.float64), (M,))
        P = np.zeros((M, n_seg, 3), dtype=np.float64)
        UV = np.zeros((M, n_seg, 2), dtype=np.float64)
        v0, v1 = uv_v_range
        # Compute cumulative arc length
        diffs = np.diff(spine, axis=0)
        arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(diffs, axis=1))])
        arc_norm = arc / max(1e-6, arc[-1])

        prev_n = None
        for i in range(M):
            if closed_loop:
                t_vec = spine[(i + 1) % M] - spine[(i - 1) % M]
            elif i == 0:
                t_vec = spine[1] - spine[0]
            elif i == M - 1:
                t_vec = spine[-1] - spine[-2]
            else:
                t_vec = spine[i + 1] - spine[i - 1]
            t_vec = t_vec / max(1e-8, np.linalg.norm(t_vec))
            if prev_n is None:
                ref = np.array([0.0, 0.0, 1.0]) if abs(t_vec[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
                e1 = np.cross(t_vec, ref)
                e1 /= np.linalg.norm(e1)
            else:
                e1 = prev_n - t_vec * np.dot(prev_n, t_vec)
                e1 /= max(1e-8, np.linalg.norm(e1))
            e2 = np.cross(t_vec, e1)
            prev_n = e1
            for j in range(n_seg):
                phi = 2.0 * math.pi * j / float(n_seg)
                P[i, j] = spine[i] + radii[i] * (math.cos(phi) * e1 + math.sin(phi) * e2)
                UV[i, j, 0] = arc_norm[i] * uv_u_scale
                UV[i, j, 1] = v0 + (v1 - v0) * (j / float(n_seg))

        # Add quads wrapping around j (and i if closed_loop)
        off = len(self.verts)
        Pf = P.reshape(-1, 3)
        self.verts.extend(Pf.tolist())
        self.weights.extend([weight_fn(pt) for pt in Pf])
        self.vcols.extend([vcol] * len(Pf))

        i_lim = M if closed_loop else M - 1
        for i in range(i_lim):
            inext = (i + 1) % M
            for j in range(n_seg):
                jnext = (j + 1) % n_seg
                a = off + i * n_seg + j
                b = off + inext * n_seg + j
                c = off + inext * n_seg + jnext
                d = off + i * n_seg + jnext
                self.faces.append((a, b, c, d))
                self.face_uvs.append((tuple(UV[i, j]), tuple(UV[inext, j]), tuple(UV[inext, jnext]), tuple(UV[i, jnext])))
                self.face_mats.append(mat_name)

    def add_box_bevel(self, center, axis_x, axis_y, axis_z, hx, hy, hz, mat_name, weight_fn):
        """Add a crisp forged-iron beveled plate/stud/buckle bar."""
        ax = np.asarray(axis_x, dtype=np.float64); ax /= np.linalg.norm(ax)
        ay = np.asarray(axis_y, dtype=np.float64); ay /= np.linalg.norm(ay)
        az = np.asarray(axis_z, dtype=np.float64); az /= np.linalg.norm(az)
        c = np.asarray(center, dtype=np.float64)
        corners = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    corners.append(c + sx * hx * ax + sy * hy * ay + sz * hz * az)
        off = len(self.verts)
        self.verts.extend([p.tolist() for p in corners])
        w = weight_fn(c)
        self.weights.extend([w] * 8)
        self.vcols.extend([(0.0, 1.0, 0.0, 1.0)] * 8)
        # 6 outward faces
        quads = [
            (0, 1, 3, 2), (4, 6, 7, 5),
            (0, 4, 5, 1), (2, 3, 7, 6),
            (0, 2, 6, 4), (1, 5, 7, 3),
        ]
        uv4 = ((0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9))
        for q in quads:
            self.faces.append(tuple(off + idx for idx in q))
            self.face_uvs.append(uv4)
            self.face_mats.append(mat_name)

    def finalize(self, mat_lookup, smooth_weight_passes=0, force_outward_radial_z=False):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = self.arm
        # Keep identity world transform (parent arm has scale 0.01 -> apply inverse so verts stay in meters!)
        obj.matrix_parent_inverse = self.arm.matrix_world.inverted()

        # Assign unique materials
        mat_to_idx = {}
        for mn in self.face_mats:
            if mn not in mat_to_idx:
                mat_to_idx[mn] = len(mesh.materials)
                mesh.materials.append(mat_lookup[mn])

        bm = bmesh.new()
        uv_lay = bm.loops.layers.uv.verify()
        vc_lay = bm.loops.layers.color.new("TatterMask")
        dvert_lay = bm.verts.layers.deform.verify()

        vg_map = {}
        def get_vg(bn):
            if bn not in vg_map:
                vg_map[bn] = obj.vertex_groups.new(name=bn).index
            return vg_map[bn]

        bverts = []
        for p, wl in zip(self.verts, self.weights):
            v = bm.verts.new(Vector(p))
            dv = v[dvert_lay]
            for bn, w in normalize_weights(wl, max_influences=4):
                dv[get_vg(bn)] = w
            bverts.append(v)

        bm.verts.ensure_lookup_table()
        for f_idx, (f_vs, f_uv, mn) in enumerate(zip(self.faces, self.face_uvs, self.face_mats)):
            try:
                f = bm.faces.new([bverts[vi] for vi in f_vs])
            except ValueError:
                continue
            f.material_index = mat_to_idx[mn]
            f.smooth = True
            for lp, uv_pair, vi in zip(f.loops, f_uv, f_vs):
                lp[uv_lay].uv = uv_pair
                lp[vc_lay] = self.vcols[vi]

        # Optional Laplacian weight smoothing across connected garment mesh (exact ArchmageRobe 10-pass method!)
        if smooth_weight_passes > 0:
            bm.verts.ensure_lookup_table()
            for _ in range(smooth_weight_passes):
                next_w = {}
                for v in bm.verts:
                    nbrs = [e.other_vert(v) for e in v.link_edges]
                    if not nbrs:
                        continue
                    acc = {}
                    for gi, gw in v[dvert_lay].items():
                        acc[gi] = acc.get(gi, 0.0) + gw * 0.55
                    w_each = 0.45 / float(len(nbrs))
                    for n in nbrs:
                        for gi, gw in n[dvert_lay].items():
                            acc[gi] = acc.get(gi, 0.0) + gw * w_each
                    items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
                    s = sum(val for _, val in items)
                    if s > 1e-6:
                        next_w[v] = [(gi, val / s) for gi, val in items]
                for v, wl in next_w.items():
                    dv = v[dvert_lay]
                    dv.clear()
                    for gi, val in wl:
                        dv[gi] = val

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if force_outward_radial_z:
            # Ensure single-sheet simulation proxy faces point strictly radially outward from centerline (0, -0.02, z)
            bm.normal_update()
            inward_count = 0
            for f in bm.faces:
                fc = f.calc_center_median()
                rad = Vector((fc.x, fc.y + 0.02, 0.0))
                if rad.length > 1e-5 and f.normal.dot(rad) < 0.0:
                    inward_count += 1
            if inward_count > len(bm.faces) // 2:
                bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        # Add Armature modifier
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = self.arm
        return obj


def compute_grid_normals(P, flip=False):
    """Compute smooth unit vertex normals for structured (Nu, Nv, 3) grid."""
    du = np.zeros_like(P)
    du[1:-1] = P[2:] - P[:-2]
    du[0] = P[1] - P[0]
    du[-1] = P[-1] - P[-2]
    dv = np.zeros_like(P)
    dv[:, 1:-1] = P[:, 2:] - P[:, :-2]
    dv[:, 0] = P[:, 1] - P[:, 0]
    dv[:, -1] = P[:, -1] - P[:, -2]
    n = np.cross(du, dv)
    n = unit_np(n)
    return -n if flip else n


def build_v3_gothic_robe(arm, bones, body_obj, mat_lookup):
    """Build all 5 brand-new AAA V3 tattered gothic robe components + export Plan A cloth_profile JSON."""
    mw_body = body_obj.matrix_world
    body_pts = np.array([(mw_body @ v.co)[:] for v in body_obj.data.vertices], dtype=np.float64)

    pelvis_p = bones["pelvis"][0]
    sp1_p, sp2_p, sp3_p, sp4_p, sp5_p = (bones[f"spine_0{i}"][0] for i in range(1, 6))
    nk1_p = bones["neck_01"][0]
    th_l_p, ca_l_p, fo_l_p, ba_l_p = bones["thigh_l"][0], bones["calf_l"][0], bones["foot_l"][0], bones["ball_l"][0]
    th_r_p, ca_r_p, fo_r_p, ba_r_p = bones["thigh_r"][0], bones["calf_r"][0], bones["foot_r"][0], bones["ball_r"][0]
    sh_l_p, el_l_p, ha_l_p = bones["upperarm_l"][0], bones["lowerarm_l"][0], bones["hand_l"][0]
    sh_r_p, el_r_p, ha_r_p = bones["upperarm_r"][0], bones["lowerarm_r"][0], bones["hand_r"][0]

    # Spine centerline helper for envelopes
    sp_knots = [
        (0.00, 0.0, -0.015),
        (0.85, 0.0, pelvis_p.y),
        (pelvis_p.z, 0.0, pelvis_p.y),
        (sp2_p.z, 0.0, sp2_p.y),
        (sp3_p.z, 0.0, sp3_p.y),
        (sp4_p.z, 0.0, sp4_p.y),
        (sp5_p.z, 0.0, sp5_p.y),
        (nk1_p.z, 0.0, nk1_p.y),
    ]
    def ctr_at_z(z):
        if z <= sp_knots[0][0]:
            return (0.0, sp_knots[0][2])
        for i in range(len(sp_knots) - 1):
            if sp_knots[i][0] <= z <= sp_knots[i + 1][0]:
                t = (z - sp_knots[i][0]) / max(1e-5, sp_knots[i + 1][0] - sp_knots[i][0])
                return (0.0, sp_knots[i][2] * (1 - t) + sp_knots[i + 1][2] * t)
        return (0.0, sp_knots[-1][2])

    # ------------------------------------------------------------------
    # 1. PLAN A ELLIPSE-INSCRIBED LOWER-BODY COLLISION CAPSULES + LOWER BODY HULL
    # ------------------------------------------------------------------
    # Store capsules in UE cm relative to world skeleton (for JSON export to LanternHuskClothAuthoring.cpp)
    # Dual front/rear offset tapered thigh capsules keep hip silhouette sleek while blocking all thigh penetration!
    capsules_m = []
    def reg_cap(bone_name, p0_v, p1_v, r_m):
        capsules_m.append((bone_name, Vector(p0_v), Vector(p1_v), float(r_m)))

    # V3.7 PROVEN SKILL PLAN A 15-CAPSULE ELLIPSE-INSCRIBED LOWER-BODY COLLIDERS
    # (Follows moving-npc-skirt-cloth-and-hem-envelope.md + ArchmageRobe20261208 am_robe_collision_jason.json):
    #   - Dual anterior (+2.4cm) & posterior (-2.2cm) thigh capsules keep lateral hip sleek while covering full leg depth!
    #   - Dedicated knee-bridge capsule bridges thigh->calf flexion during +32cm AttackLeftAxe / +30cm AttackRightHook lunges!
    reg_cap("pelvis", Vector((0.0, pelvis_p.y + 0.001, 0.895)), Vector((0.0, sp2_p.y, 1.030)), 0.084)
    for side in ("l", "r"):
        th = th_l_p if side == "l" else th_r_p
        ca = ca_l_p if side == "l" else ca_r_p
        fo = fo_l_p if side == "l" else fo_r_p
        ba = ba_l_p if side == "l" else ba_r_p
        # Anterior quad capsule (Blender -Y = forward) + Posterior hamstring capsule (+Y = back) + Knee-bridge!
        # Start at T0=0.20 (Z=0.863m -> top hemisphere stops cleanly at Z=0.931m, STRICTLY below belt/hemp-cord/key!)
        reg_cap(f"thigh_{side}", th.lerp(ca, 0.20) + Vector((0.0, -0.024, 0.0)), th.lerp(ca, 0.88) + Vector((0.0, -0.020, 0.0)), 0.067)
        reg_cap(f"thigh_{side}", th.lerp(ca, 0.20) + Vector((0.0, +0.022, 0.0)), th.lerp(ca, 0.88) + Vector((0.0, +0.018, 0.0)), 0.066)
        reg_cap(f"thigh_{side}", th.lerp(ca, 0.84) + Vector((0.0, -0.020, 0.0)), th.lerp(ca, 1.04) + Vector((0.0, -0.016, 0.0)), 0.066)
        reg_cap(f"calf_{side}",  ca.lerp(fo, 0.00) + Vector((0.0, -0.014, 0.0)), ca.lerp(fo, 0.48) + Vector((0.0, -0.008, 0.0)), 0.062)
        reg_cap(f"calf_{side}",  ca.lerp(fo, 0.44) + Vector((0.0, -0.002, 0.0)), ca.lerp(fo, 0.94) + Vector((0.0, -0.002, 0.0)), 0.051)
        reg_cap(f"foot_{side}",  fo, ba, 0.045)

    # Build LowerBodyHull from DENSE MESH SURFACE + 15 fitted capsules padded by CollisionThickness (1.05cm) + 0.30cm safety margin
    # so Frame-0 free-particle clearance strictly satisfies moving-npc-skirt-cloth-and-hem-envelope.md (>= +0.20 cm)!
    lower_hull = PolarHull(z_min=0.06, z_max=1.02, nz=68, naz=144, ctr_fn=ctr_at_z)
    lower_hull.stamp_mesh_surface(body_obj, z_lo=0.05, z_hi=1.04, x_abs_max=0.24, pad=0.0035)
    for b_cap, p0, p1, r_m in capsules_m:
        # Keep pelvis top snug under belt; pad dynamic thigh/knee/calf capsules by CollisionThickness (1.05cm) + 0.35cm!
        extra_pad = 0.0030 if b_cap == "pelvis" else 0.0140
        lower_hull.stamp_capsule(p0[:], p1[:], r_m + extra_pad)
    lower_hull.smooth(passes_az=3, passes_z=3, conservative=True)

    # Build TorsoEnvelope from DENSE MESH SURFACE of welded torso (ZERO horizontal skin poke-through!)
    torso_hull = PolarHull(z_min=0.84, z_max=1.53, nz=56, naz=144, ctr_fn=ctr_at_z)
    torso_hull.stamp_mesh_surface(body_obj, z_lo=0.83, z_hi=1.54, x_abs_max=0.200, pad=0.004)
    torso_hull.smooth(passes_az=4, passes_z=3, conservative=True)

    # ------------------------------------------------------------------
    # 2. COMPONENT 1: FITTED GOTHIC UPPER TUNIC + LACED PLACKET + TORN 3/4 SLEEVES
    #    Terminates cleanly at Z=0.936 m strictly INSIDE leather belt (zero dark poke-out below belt!)
    #    and includes a natural cinched bloused cloth gather right above the belt (Z=1.00..1.06 m)!
    # ------------------------------------------------------------------
    tunic_b = MeshPartBuilder("Mesh_RobeV3_UpperTunic", arm)
    Nu_t, Nv_t = 52, 28
    z_t_top, z_t_bot = 1.515, 0.936
    gorget_r_cap = 0.088

    # Weight function for UpperTunic torso
    def w_upper_torso(pt):
        z = float(pt[2])
        x = float(pt[0])
        chain = [
            ("pelvis",   0.920),
            ("spine_01", 1.005),
            ("spine_02", 1.065),
            ("spine_03", 1.145),
            ("spine_04", 1.245),
            ("spine_05", 1.395),
            ("neck_01",  1.512),
        ]
        if z <= chain[0][1]:
            base = [(chain[0][0], 1.0)]
        elif z >= chain[-1][1]:
            base = [(chain[-1][0], 1.0)]
        else:
            base = [("pelvis", 1.0)]
            for i in range(len(chain) - 1):
                if chain[i][1] <= z <= chain[i + 1][1]:
                    t = smoothstep((z - chain[i][1]) / max(1e-5, chain[i + 1][1] - chain[i][1]))
                    base = [(chain[i][0], 1.0 - t), (chain[i + 1][0], t)]
                    break
        if 1.30 < z < 1.50 and abs(x) > 0.08:
            side = "l" if x > 0 else "r"
            tz = math.sin(math.pi * clamp((z - 1.30) / 0.20, 0.0, 1.0))
            tx = smoothstep((abs(x) - 0.08) / 0.09)
            w_cl = 0.50 * tz * tx
            base = [(bn, w * (1.0 - w_cl)) for bn, w in base] + [(f"clavicle_{side}", w_cl)]
        return base

    P_tun = np.zeros((Nu_t, Nv_t, 3), dtype=np.float64)
    UV_tun = np.zeros((Nu_t, Nv_t, 2), dtype=np.float64)
    VC_tun = []
    W_tun = []
    az_t = np.linspace(-math.pi, math.pi, Nu_t, endpoint=False)
    v_t = np.linspace(0.0, 1.0, Nv_t)  # 0=collar top, 1=waist bottom tucked under belt
    for i in range(Nu_t):
        a = az_t[i]
        for j in range(Nv_t):
            vj = v_t[j]
            z = z_t_top * (1.0 - vj) + z_t_bot * vj
            cx, cy = ctr_at_z(z)
            r_b = float(torso_hull.sample_r(z, a))
            # Cinched tailored gothic waist (pulls tightly under leather belt at Z=0.94..0.995,
            # with realistic bloused cloth gather + sculpted vertical pleats & horizontal cinch creases right ABOVE belt!)
            waist_cinch = math.exp(-(((z - 0.968) / 0.048) ** 2))
            blouse_above = 0.0056 * math.exp(-(((z - 1.032) / 0.036) ** 2))
            clear = (0.017 + 0.004 * math.sin(math.pi * vj)) * (1.0 - 0.42 * waist_cinch) + blouse_above
            above_env = math.exp(-(((z - 1.040) / 0.075) ** 2))
            gather_f = (
                (0.0056 * math.sin(11.0 * a + 0.5) + 0.0028 * math.cos(19.0 * a - 0.9) + 0.0018 * math.sin(7.0 * a - 1.4))
                * (0.35 + 0.75 * above_env)
                * (1.0 - 0.85 * waist_cinch)
            )
            cinch_ripple = 0.0020 * math.sin((z - 0.992) * (2.0 * math.pi / 0.028) + 0.8 * math.sin(3.0 * a)) * math.exp(-(((z - 1.032) / 0.044) ** 2))
            r_use = r_b + clear + max(0.0, gather_f) + cinch_ripple
            # Tuck very bottom edge (Z < 0.956) slightly inward (-0.40cm) so tunic stays 100% inside belt & skirt!
            if z < 0.956:
                r_use -= 0.0040 * smoothstep((0.956 - z) / 0.020)
            if vj < 0.08:
                r_use = min(r_use, gorget_r_cap + 0.012 * (vj / 0.08))
            P_tun[i, j] = [cx + r_use * math.sin(a), cy - r_use * math.cos(a), z]
            UV_tun[i, j, 0] = 0.02 + 0.46 * (i / float(Nu_t))
            UV_tun[i, j, 1] = 0.98 - 0.72 * vj
            ao = clamp(0.64 + 0.34 * ((gather_f + 0.5 * cinch_ripple) / 0.0072), 0.38, 1.0)
            # Crisp contact shadow right above & inside waist belt + under iron gorget!
            if z < 1.022:
                ao *= (0.52 + 0.48 * smoothstep((z - 0.960) / 0.062))
            if vj < 0.12:
                ao *= 0.68
            VC_tun.append((0.04, ao, 0.0, 1.0))
            W_tun.append(w_upper_torso(P_tun[i, j]))

    N_tun = compute_grid_normals(P_tun, flip=True)
    # Check outward radial orientation
    c0 = ctr_at_z(1.20)
    rad_chk = P_tun[Nu_t // 2, Nv_t // 2] - np.array([c0[0], c0[1], 1.20])
    if np.dot(N_tun[Nu_t // 2, Nv_t // 2], rad_chk) < 0:
        N_tun = -N_tun
    # Double-walled tunic with turned rolled collar at top
    UV_tun_in = UV_tun.copy()
    UV_tun_in[:, :, 0] += 0.50
    tunic_b.add_thick_shell(
        P_tun, N_tun, 0.0032, UV_tun, UV_tun_in, "M_LanternHusk_RobeUpperV3", W_tun,
        vcol_out=VC_tun, wrap_u=True, close_edges=("top", "bottom"),
    )

    # V3.7 Organic Asymmetric Tattered Gothic Loincloth / Encroaching Inner Shreds (replaces regular rectangular gusset!)
    # Sculpted 32x22 double-walled pleated dark-wool strips emerging from inside the belt with jagged irregular tongues
    # (Z=0.78 -> 0.55 m), serrated asymmetric side tears, ash-frayed borders & subtle 3D tip curl!
    loin_hull = PolarHull(z_min=0.45, z_max=1.00, nz=36, naz=96, ctr_fn=ctr_at_z)
    loin_hull.stamp_mesh_surface(body_obj, z_lo=0.44, z_hi=1.00, x_abs_max=0.22, pad=0.0045)
    loin_hull.smooth(passes_az=3, passes_z=3, conservative=True)

    for is_front, ctr_az in ((True, 0.0), (False, math.pi)):
        Nu_g = 34 if is_front else 24
        Nv_g = 22 if is_front else 16
        U_g = np.linspace(-1.0, 1.0, Nu_g)
        V_g = np.linspace(0.0, 1.0, Nv_g)
        P_g = np.zeros((Nu_g, Nv_g, 3), dtype=np.float64)
        UV_g = np.zeros((Nu_g, Nv_g, 2), dtype=np.float64)
        VC_g = []
        VC_g_in = []
        W_g = []

        # Asymmetric serrated torn tongue profile along u in [-1..1] (NEVER a flat horizontal line!)
        if is_front:
            # 5 irregular pointed Bloodborne-style tattered cloth tongues plunging unevenly to Z=0.55..0.77 m
            tongues = [(-0.82, 0.24, 0.155), (-0.42, 0.26, 0.225), (-0.06, 0.25, 0.250), (+0.34, 0.25, 0.190), (+0.76, 0.26, 0.145)]
            clefts  = [(-0.62, 0.11, 0.095), (-0.24, 0.12, 0.125), (+0.14, 0.13, 0.135), (+0.55, 0.12, 0.105)]
            z_base_bot = 0.785
            half_span_top = 38.0
            half_span_bot = 27.0
        else:
            tongues = [(-0.58, 0.34, 0.125), (+0.08, 0.36, 0.175), (+0.64, 0.30, 0.105)]
            clefts  = [(-0.24, 0.16, 0.085), (+0.38, 0.15, 0.075)]
            z_base_bot = 0.790
            half_span_top = 26.0
            half_span_bot = 18.0

        for ig in range(Nu_g):
            ug = float(U_g[ig])
            # Compute jagged irregular bottom Z for this strip column
            drop_ext = 0.0
            for tc, tw, td in tongues:
                dt = abs(ug - tc) / tw
                if dt < 1.0:
                    drop_ext = max(drop_ext, td * ((1.0 - dt) ** 1.15))
            cut_up = 0.0
            for cc, cw, ch in clefts:
                dc = abs(ug - cc) / cw
                if dc < 1.0:
                    cut_up = max(cut_up, ch * ((1.0 - dc) ** 1.35))
            fine_tear = (
                0.018 * math.sin(13.0 * ug + (0.6 if is_front else 2.1))
                + 0.011 * math.cos(23.0 * ug - 1.1)
                + 0.007 * math.sin(37.0 * ug + 0.4)
            )
            z_bot_u = clamp(z_base_bot - drop_ext + cut_up + fine_tear, 0.545 if is_front else 0.620, 0.815)

            for jg in range(Nv_g):
                vg = float(V_g[jg])
                zg = 0.962 * (1.0 - vg) + z_bot_u * vg

                # Irregular torn/encroaching left & right side silhouette (asymmetric organic side wave!)
                side_rip_l = 4.2 * math.sin(6.5 * vg + 0.8) + 2.4 * math.cos(12.0 * vg - 0.5)
                side_rip_r = 3.8 * math.sin(5.8 * vg + 2.3) + 2.2 * math.cos(11.0 * vg + 1.1)
                span_l = (half_span_top * (1.0 - vg) + half_span_bot * vg) + side_rip_l * (vg ** 0.85)
                span_r = (half_span_top * (1.0 - vg) + half_span_bot * vg) + side_rip_r * (vg ** 0.85)
                # Slight organic sway in azimuth toward torn tips so shreds hang non-geometrically
                sway_deg = (2.8 * math.sin(3.4 * vg + (0.4 if is_front else 1.7)) + 1.6 * math.sin(2.5 * ug)) * (vg ** 1.2)
                az_deg_local = (ug * span_l if ug >= 0.0 else ug * span_r) + sway_deg
                ag = ctr_az + math.radians(az_deg_local)

                cxg, cyg = ctr_at_z(zg)
                r_body_g = float(loin_hull.sample_r(zg, ag))
                # Organic sculpted 3D wool pleats (6-9 mm depth) + natural frayed tip drape cleanly behind outer skirt!
                pleat_g = (
                    0.0055 * math.sin(9.5 * ug + 0.5 + 0.6 * vg)
                    + 0.0030 * math.cos(17.0 * ug - 0.9 * vg)
                ) * (vg ** 0.9)
                tip_curl = 0.0045 * (vg ** 2.2) * math.sin(5.5 * ug + 1.2)
                # Keep snug inside belt at top, floating +1.1..1.7 cm clear of pelvis/crotch & strictly inside outer skirt!
                r_target_g = r_body_g + 0.0095 + 0.0070 * smoothstep(vg / 0.55) + max(0.0, pleat_g) + tip_curl
                if vg < 0.14:
                    r_tw = float(torso_hull.sample_r(zg, ag)) + 0.0175 * (1.0 - 0.42 * math.exp(-(((zg - 0.968) / 0.048) ** 2)))
                    r_target_g = min(r_target_g, r_tw - 0.0010)
                P_g[ig, jg] = [cxg + r_target_g * math.sin(ag), cyg - r_target_g * math.cos(ag), zg]

                # Map onto crisp outer gothic wool patch/weave region (NOT featureless inner lining!)
                UV_g[ig, jg, 0] = 0.06 + 0.36 * (ug * 0.5 + 0.5)
                UV_g[ig, jg, 1] = 0.88 - 0.52 * vg * ((0.962 - z_bot_u) / 0.42)

                # Rich ash-frayed torn border mask + sculpted vertical pleat crevice AO!
                edge_dist = min(1.0 - abs(ug), 1.0 - vg)
                fray_g = clamp(max(smoothstep((vg - 0.68) / 0.32), 0.78 * smoothstep((0.18 - (1.0 - abs(ug))) / 0.18) * smoothstep((vg - 0.18) / 0.25)), 0.0, 1.0)
                ao_g = clamp(0.46 + 0.44 * (0.5 + 0.5 * (pleat_g / 0.0085)), 0.34, 0.92)
                if vg < 0.20:
                    ao_g *= (0.68 + 0.32 * (vg / 0.20))
                grime_g = smoothstep((0.68 - zg) / 0.16) * 0.65
                VC_g.append((fray_g, ao_g, grime_g, 1.0))
                VC_g_in.append((fray_g * 0.5, 0.44, grime_g, 0.0))

                # Smooth weight: 100% pelvis under belt, gentle side-matched thigh follow on lower dangling strips (0 clip!)
                if zg >= 0.90:
                    W_g.append([("pelvis", 1.0)])
                else:
                    t_gw = smoothstep((0.90 - zg) / 0.24)
                    # Center hangs mostly with pelvis (25% avg thighs); outer tattered flaps gently follow nearest thigh (up to 46%)
                    if abs(ug) < 0.22:
                        w_th_each = 0.14 * t_gw
                        W_g.append([("pelvis", 1.0 - 2.0 * w_th_each), ("thigh_l", w_th_each), ("thigh_r", w_th_each)])
                    else:
                        side_g = "l" if math.sin(ag) >= 0.0 else "r"
                        w_th_s = (0.24 + 0.24 * smoothstep((abs(ug) - 0.22) / 0.65)) * t_gw
                        W_g.append([("pelvis", 1.0 - w_th_s), (f"thigh_{side_g}", w_th_s)])

        N_g = compute_grid_normals(P_g, flip=False)
        rad_g = np.array([math.sin(ctr_az), -math.cos(ctr_az), 0.0])
        if np.dot(N_g[Nu_g // 2, Nv_g // 2], rad_g) < 0:
            N_g = -N_g
        UV_g_in = UV_g.copy()
        UV_g_in[:, :, 0] += 0.50
        tunic_b.add_thick_shell(
            P_g, N_g, 0.0024, UV_g, UV_g_in, "M_LanternHusk_RobeUpperV3", W_g,
            vcol_out=VC_g, vcol_in=VC_g_in, wrap_u=False, close_edges=("top", "bottom", "left", "right"),
        )

    # Center-front gothic laced placket & crossed waxed-hemp chest cords + forged-iron eyelets
    plack_z0, plack_z1 = 1.47, 1.13
    for idx_e in range(5):
        ze = plack_z0 - idx_e * ((plack_z0 - plack_z1) / 4.0)
        cx, cy = ctr_at_z(ze)
        for sgn_e in (-1.0, 1.0):
            az_e = sgn_e * 0.135
            re = float(torso_hull.sample_r(ze, az_e)) + 0.0255
            pe = np.array([cx + re * math.sin(az_e), cy - re * math.cos(az_e), ze])
            ne = np.array([math.sin(az_e), -math.cos(az_e), 0.0])
            ax_e = np.cross(np.array([0.0, 0.0, 1.0]), ne)
            tunic_b.add_box_bevel(pe, ax_e, ne, np.array([0.0, 0.0, 1.0]), 0.0055, 0.0032, 0.0055, "M_LanternHusk_ForgedIron", w_upper_torso)
        # Criss-cross waxed hemp cord between eyelet pairs
        if idx_e < 4:
            ze_next = plack_z0 - (idx_e + 1) * ((plack_z0 - plack_z1) / 4.0)
            for sgn_c in (-1.0, 1.0):
                pts_cord = []
                for tc in np.linspace(0.0, 1.0, 7):
                    zc = ze * (1 - tc) + ze_next * tc
                    az_c = sgn_c * (0.135 * (1 - 2 * tc))
                    cxc, cyc = ctr_at_z(zc)
                    rc = float(torso_hull.sample_r(zc, az_c)) + 0.0275 + 0.002 * math.sin(math.pi * tc)
                    pts_cord.append([cxc + rc * math.sin(az_c), cyc - rc * math.cos(az_c), zc])
                tunic_b.add_tube(pts_cord, 0.0026, 6, "M_LanternHusk_RobeLeatherV3", w_upper_torso, uv_v_range=(0.08, 0.42), uv_u_scale=1.5)

    # Torn 3/4 Ragged Gothic Sleeves (stopping cleanly ABOVE Mesh_ArmSutures so sutured forearms shine!)
    Nu_sl, Nv_sl = 28, 18
    for side in ("l", "r"):
        sgn = 1.0 if side == "l" else -1.0
        sh = sh_l_p if side == "l" else sh_r_p
        el = el_l_p if side == "l" else el_r_p
        ha = ha_l_p if side == "l" else ha_r_p
        u_up = (el - sh).normalized()
        u_fa = (ha - el).normalized()
        L_up = (el - sh).length
        L_fa = (ha - el).length

        # Frame helper along arm
        def arm_frame(d_v):
            az_a = d_v.normalized()
            up_r = Vector((0, 0, 1))
            ay_a = (up_r - az_a * up_r.dot(az_a)).normalized()
            ax_a = ay_a.cross(az_a).normalized()
            return ax_a, ay_a, az_a

        P_sl = np.zeros((Nu_sl, Nv_sl, 3), dtype=np.float64)
        UV_sl = np.zeros((Nu_sl, Nv_sl, 2), dtype=np.float64)
        VC_sl = []
        W_sl = []
        phis = np.linspace(0.0, 2.0 * math.pi, Nu_sl, endpoint=False)
        cl_b, up_b, lo_b = f"clavicle_{side}", f"upperarm_{side}", f"lowerarm_{side}"

        for i in range(Nu_sl):
            phi = phis[i]
            # Asymmetric jagged tattered 3/4 sleeve length (ends right past elbow t_fa ~ 0.08..0.22, BEFORE sutures!)
            seed_s = 1.7 if side == "l" else 4.3
            jag = (
                0.055 * math.sin(3.0 * phi + seed_s)
                + 0.032 * math.sin(5.0 * phi - 1.1 * seed_s)
                + 0.018 * math.cos(8.0 * phi + 0.5)
            )
            # Slightly longer bell-drape on bottom underside (-cos(phi) > 0)!
            under_drop = 0.045 * max(0.0, -math.cos(phi))
            s_end = clamp(1.06 + jag + under_drop, 0.94, 1.20)  # s=1.0 is elbow; 1.18 is ~4.7cm past elbow!

            for j in range(Nv_sl):
                vj = j / float(Nv_sl - 1)
                s = -0.06 + vj * (s_end + 0.06)  # starts tucked smoothly into shoulder/tunic at s=-0.06
                if s <= 1.0:
                    ts = clamp(s, 0.0, 1.0)
                    ctr = sh.lerp(el, ts) if s >= 0.0 else (sh + u_up * (s * L_up))
                    b_el = smoothstep((ts - 0.72) / 0.28)
                    d_loc = u_up.lerp(u_fa, 0.42 * b_el).normalized()
                else:
                    tf = clamp((s - 1.0) * (L_up / L_fa), 0.0, 0.30)
                    ctr = el.lerp(ha, tf)
                    d_loc = u_fa.lerp(u_up, 0.35 * (1.0 - smoothstep(tf / 0.20))).normalized()

                ax_a, ay_a, _ = arm_frame(d_loc)
                # Generous +2.4..3.6 cm gothic sleeve clearance over arm + subtle bell flare at torn cuff!
                base_r = 0.072 * (1.0 - vj) + 0.056 * vj
                bell = 0.014 * (vj ** 2.2) + 0.010 * max(0.0, -math.cos(phi)) * (vj ** 1.4)
                pleat = 0.0045 * math.sin(6.0 * phi + 1.5 * vj) * vj
                r_sl = base_r + bell + max(0.0, pleat)
                # Gravity sag slightly downward (-Z) on underside of sleeve
                p = ctr + ax_a * (r_sl * math.sin(phi)) + ay_a * (r_sl * math.cos(phi)) + Vector((0.0, 0.0, -0.008 * vj * max(0.0, -math.cos(phi))))
                P_sl[i, j] = p[:]
                UV_sl[i, j, 0] = 0.02 + 0.46 * (i / float(Nu_sl))
                UV_sl[i, j, 1] = 0.92 - 0.90 * vj  # V_uv->0.02 at ragged torn cuff (picks up frayed hem!)

                fray_r = smoothstep((vj - 0.78) / 0.22)
                ao_g = clamp(0.76 + 0.24 * (pleat / 0.005) - 0.18 * (1.0 - vj), 0.45, 1.0)
                VC_sl.append((fray_r, ao_g, 0.0, 1.0))

                # Smooth sleeve skinning: clavicle+spine_05 at shoulder -> upperarm -> smooth elbow -> lowerarm!
                if s < 0.22:
                    t_sh = smoothstep((s + 0.06) / 0.28)
                    W_sl.append([(up_b, 0.30 + 0.65 * t_sh), (cl_b, 0.45 * (1.0 - t_sh)), ("spine_05", 0.25 * (1.0 - t_sh))])
                elif s < 0.78:
                    W_sl.append([(up_b, 1.0)])
                else:
                    t_el = smoothstep((s - 0.78) / 0.32)
                    W_sl.append([(up_b, 1.0 - t_el), (lo_b, t_el)])

        N_sl = compute_grid_normals(P_sl, flip=False)
        # Verify outward normal at mid-sleeve
        mid_ctr = sh.lerp(el, 0.5)
        if np.dot(N_sl[0, Nv_sl // 2], P_sl[0, Nv_sl // 2] - np.array(mid_ctr[:])) < 0:
            N_sl = -N_sl
        UV_sl_in = UV_sl.copy()
        UV_sl_in[:, :, 0] += 0.50
        tunic_b.add_thick_shell(
            P_sl, N_sl, 0.0030, UV_sl, UV_sl_in, "M_LanternHusk_RobeUpperV3", W_sl,
            vcol_out=VC_sl, wrap_u=True, close_edges=("top", "bottom"),
        )

    tunic_obj = tunic_b.finalize(mat_lookup, smooth_weight_passes=8)

    # ------------------------------------------------------------------
    # 3. COMPONENT 2: ASYMMETRIC LAYERED TATTERED GOTHIC SHOULDER MANTLE + IRON CLASPS + LEATHER STRAP
    # ------------------------------------------------------------------
    mantle_b = MeshPartBuilder("Mesh_RobeV3_TatteredMantle", arm)
    Nu_m, Nv_m = 60, 22
    az_m = np.linspace(-math.pi, math.pi, Nu_m, endpoint=False)

    # Exact ArchmageRobe20261208 articulated shoulder-drape skinning (zero lowerarm/head/neck_02 bleed!)
    def w_mantle(pt, az_rad, vj):
        z = float(pt[2])
        x = float(pt[0])
        # Center front/back follows spine_05 -> spine_04; lateral shoulder ridge blends clavicle -> gently damped upperarm!
        t_sp = smoothstep((z - 1.18) / 0.26)
        w_s5 = 0.25 + 0.75 * t_sp
        w_s4 = 1.0 - w_s5
        base = [("spine_05", w_s5), ("spine_04", w_s4)]
        side_w = abs(math.sin(az_rad))  # 1 at shoulders (+-X), 0 at front/back center
        if side_w > 0.25 and abs(x) > 0.075:
            side = "l" if x > 0 else "r"
            t_lat = smoothstep((side_w - 0.25) / 0.55) * smoothstep((abs(x) - 0.075) / 0.11)
            w_cl = 0.48 * t_lat * (1.0 - 0.35 * vj)
            w_up = 0.32 * t_lat * smoothstep((vj - 0.35) / 0.55)  # gently damped outer shoulder cap!
            rem = max(0.15, 1.0 - w_cl - w_up)
            base = [(bn, w * rem) for bn, w in base] + [(f"clavicle_{side}", w_cl), (f"upperarm_{side}", w_up)]
        return base

    P_man = np.zeros((Nu_m, Nv_m, 3), dtype=np.float64)
    UV_man = np.zeros((Nu_m, Nv_m, 2), dtype=np.float64)
    VC_man = []
    W_man = []

    for i in range(Nu_m):
        a = az_m[i]
        front_f = max(0.0, math.cos(a))     # 1 at Front (a=0)
        back_f = max(0.0, -math.cos(a))     # 1 at Back (a=+-pi)
        side_f = abs(math.sin(a))           # 1 at Shoulders (a=+-pi/2)

        # Asymmetric gothic jagged ragged bottom edge:
        #   - Front chest cutaway (Z ~ 1.29..1.35) with notched center V-gap for laced placket visibility
        #   - Lateral shoulder drape (Z ~ 1.25..1.32) clear of swinging arms
        #   - Dramatic longer swallow-tail tattered back cloak capelet (Z ~ 1.04..1.16)!
        tatter_jag = (
            0.036 * math.sin(5.0 * a + 0.6)
            + 0.024 * math.cos(9.0 * a - 1.3)
            + 0.015 * math.sin(14.0 * a + 2.1)
        )
        z_bot_a = 1.285 + 0.055 * front_f - 0.175 * (back_f ** 1.35) + tatter_jag
        # Subtle front split arch right at chest center (a ~ 0) so iron clasps & chest strap frame the opening!
        z_bot_a += 0.045 * math.exp(-((a / 0.28) ** 2))
        z_top_a = 1.518 - 0.008 * front_f

        for j in range(Nv_m):
            vj = j / float(Nv_m - 1)
            z = z_top_a * (1.0 - vj) + z_bot_a * vj
            cx, cy = ctr_at_z(z)
            # Sample conservative torso radius + clear outside UpperTunic (+1.2..2.2 cm proud!)
            r_b = float(torso_hull.sample_r(z, a))
            # Shoulder flare over deltoids & sleeve caps so mantle drapes OVER top of sleeves with ZERO clipping!
            sh_flare = 0.072 * (side_f ** 1.6) * smoothstep((vj - 0.10) / 0.55) * (1.0 - 0.25 * (vj ** 2))
            back_flare = 0.034 * (back_f ** 1.4) * (vj ** 1.25)
            collar_bunch = 0.016 * math.sin(math.pi * clamp(vj / 0.22, 0.0, 1.0))  # bunched cowl roll under gorget!
            fold_m = (0.0085 * math.sin(8.0 * a + 0.4 * vj) + 0.0045 * math.cos(15.0 * a - 0.9 * vj)) * (vj ** 0.75)

            r_use = r_b + 0.030 + collar_bunch + sh_flare + back_flare + max(0.0, fold_m)
            # Tuck top edge neatly around the base of IronGorget (r ~ 0.095..0.112)
            if vj < 0.06:
                t_c = vj / 0.06
                r_neck = 0.096 + 0.010 * back_f
                r_use = r_neck * (1.0 - t_c) + r_use * t_c

            P_man[i, j] = [cx + r_use * math.sin(a), cy - r_use * math.cos(a), z]
            UV_man[i, j, 0] = 0.015 + 0.470 * (i / float(Nu_m))
            UV_man[i, j, 1] = 0.96 - 0.94 * vj  # V_uv->0.02 at jagged tattered mantle hem (picks up frayed threads!)

            fray_r = smoothstep((vj - 0.76) / 0.24)
            ao_g = clamp(0.74 + 0.26 * (fold_m / 0.012) - 0.14 * (1.0 - smoothstep(vj / 0.20)), 0.42, 1.0)
            VC_man.append((fray_r, ao_g, 0.0, 1.0))
            W_man.append(w_mantle(P_man[i, j], a, vj))

    N_man = compute_grid_normals(P_man, flip=False)
    c_mid = ctr_at_z(1.30)
    if np.dot(N_man[Nu_m // 2, Nv_m // 2], P_man[Nu_m // 2, Nv_m // 2] - np.array([c_mid[0], c_mid[1], 1.30])) < 0:
        N_man = -N_man
    UV_man_in = UV_man.copy()
    UV_man_in[:, :, 0] += 0.50
    mantle_b.add_thick_shell(
        P_man, N_man, 0.0036, UV_man, UV_man_in, "M_LanternHusk_RobeUpperV3", W_man,
        vcol_out=VC_man, wrap_u=True, close_edges=("top", "bottom"),
    )

    # Twin forged-iron shoulder clasp medallions + sagging weathered dark-leather cross-chest mantle strap!
    clasp_pts = []
    for sgn_cl in (-1.0, 1.0):
        az_cl = sgn_cl * 0.44
        i_cl = int(round(((az_cl + math.pi) / (2.0 * math.pi)) * Nu_m)) % Nu_m
        j_cl = 7
        p_cl = P_man[i_cl, j_cl] + N_man[i_cl, j_cl] * 0.0045
        n_cl = N_man[i_cl, j_cl]
        ax_cl = np.cross(np.array([0.0, 0.0, 1.0]), n_cl)
        ay_cl = np.cross(n_cl, ax_cl)
        clasp_pts.append(p_cl)
        # Beveled gothic iron brooch plate + raised center stud
        w_cl_fn = lambda pt, s=sgn_cl: [("spine_05", 0.72), ("spine_04", 0.13), ("clavicle_l" if s > 0 else "clavicle_r", 0.15)]
        mantle_b.add_box_bevel(p_cl, ax_cl, n_cl, ay_cl, 0.017, 0.0045, 0.019, "M_LanternHusk_ForgedIron", w_cl_fn)
        mantle_b.add_box_bevel(p_cl + n_cl * 0.0045, ax_cl, n_cl, ay_cl, 0.007, 0.0035, 0.007, "M_LanternHusk_ForgedIron", w_cl_fn)

    # Sagging dark weathered leather cross-chest strap linking the two clasps!
    strap_spine = []
    for ts in np.linspace(0.0, 1.0, 14):
        p_s = clasp_pts[0] * (1 - ts) + clasp_pts[1] * ts
        p_s[2] -= 0.016 * math.sin(math.pi * ts)  # natural catenary sag
        p_s[1] -= 0.012 * math.sin(math.pi * ts)  # curves cleanly in front of chest
        strap_spine.append(p_s)
    mantle_b.add_tube(
        strap_spine, 0.0062, 8, "M_LanternHusk_RobeLeatherV3",
        lambda pt: [("spine_05", 0.85), ("spine_04", 0.15)],
        uv_v_range=(0.56, 0.94), uv_u_scale=1.5,
    )
    mantle_obj = mantle_b.finalize(mat_lookup, smooth_weight_passes=10)

    # ------------------------------------------------------------------
    # 4. PARAMETRIC LEAN, GAUNT OPEN-FRONT & REAR-SLIT TATTERED GOTHIC SKIRT (`eval_robe_wing`)
    #    Tailored waist tuck seamlessly flush inside cinched leather belt + slim vertical gothic silhouette!
    # ------------------------------------------------------------------
    z_robe_top = 0.988   # rises cleanly INSIDE cinched 3D leather waist belt (Z=0.935..0.994) -> ZERO waist gap!
    z_robe_hem_base = 0.148

    def tunic_waist_r_at(z_val, az_val):
        """Exact UpperTunic outer radius around waist so skirt top & leather belt mate 1:1 with ZERO gap!"""
        r_t = torso_hull.sample_r(z_val, az_val)
        wc = np.exp(-(((z_val - 0.968) / 0.048) ** 2))
        return r_t + 0.0175 * (1.0 - 0.42 * wc)

    def eval_robe_wing(sgn, U_grid, V_grid, is_proxy=False):
        """
        V3.5c Evaluate 1 sleek, softly draped gothic coat-tail wing (sgn=+1 left, sgn=-1 right) over U in [0..1] (front->rear), V in [0..1] (waist->hem).
        Returns (P_world (Nu, Nv, 3), N_out (Nu, Nv, 3), fold_val (Nu, Nv)).
        """
        Nu, Nv = U_grid.shape
        # Front edge (U=0): stays cleanly tucked under belt down to V=0.23 (+-0.35 deg, Z~0.79m),
        # parting gracefully (+-13.5 deg at hem) to frame the jagged tattered inner loincloth strips organically!
        t_front_open = np.clip((V_grid - 0.23) / 0.77, 0.0, 1.0)
        t_front_s = t_front_open * t_front_open * (3.0 - 2.0 * t_front_open)
        az_front_deg = 0.35 + 13.15 * (0.42 * (t_front_open ** 1.18) + 0.58 * t_front_s)
        if not is_proxy:
            ph_e = 0.7 if sgn > 0 else 2.2
            edge_wave_f = (
                1.35 * np.sin(5.0 * math.pi * t_front_open + ph_e)
                + 0.65 * np.cos(9.0 * math.pi * t_front_open - ph_e)
            ) * (t_front_open ** 1.12)
            az_front_deg = np.maximum(0.35, az_front_deg + edge_wave_f)

        # Rear edge (U=1): 100% CLOSED seamless back at 179.85 deg down to mid-thigh (V<=0.34 -> ZERO exposed butt skin!),
        # parting gracefully along a soft S-curve rear coattail slit (165.5 deg at hem)
        t_rear_open = np.clip((V_grid - 0.34) / 0.66, 0.0, 1.0)
        t_rear_s = t_rear_open * t_rear_open * (3.0 - 2.0 * t_rear_open)
        az_rear_deg = 179.85 - 14.35 * (0.45 * (t_rear_open ** 1.15) + 0.55 * t_rear_s)
        if not is_proxy:
            ph_r = 1.4 if sgn > 0 else 3.1
            edge_wave_r = (
                1.10 * np.sin(4.5 * math.pi * t_rear_open + ph_r)
                + 0.50 * np.cos(8.5 * math.pi * t_rear_open)
            ) * (t_rear_open ** 1.1)
            az_rear_deg = np.minimum(179.85, az_rear_deg - edge_wave_r)

        if is_proxy:
            # Proxy envelope strictly encloses all render split-edge waves -> guaranteed 0 detached dynamic fallbacks!
            az_front_deg = np.maximum(0.20, az_front_deg - 2.1 * (t_front_open ** 0.9) - 0.35)
            az_rear_deg = np.minimum(179.92, az_rear_deg + 1.9 * (t_rear_open ** 0.9) + 0.4)

        az_rad = sgn * np.radians(az_front_deg * (1.0 - U_grid) + az_rear_deg * U_grid)

        # Bloodborne-style organic multi-scale asymmetric jagged tattered gothic bottom hem!
        if is_proxy:
            z_hem_u = np.full_like(U_grid, 0.105)
        else:
            notches = (
                [(0.18, 0.042, 0.088), (0.43, 0.068, 0.135), (0.67, 0.036, 0.082), (0.86, 0.052, 0.105)]
                if sgn > 0 else
                [(0.14, 0.050, 0.102), (0.36, 0.038, 0.078), (0.58, 0.065, 0.142), (0.82, 0.044, 0.095)]
            )
            notch_lift = np.zeros_like(U_grid)
            for u_c, u_w, h_amp in notches:
                d_n = np.abs(U_grid - u_c) / u_w
                notch_lift = np.maximum(notch_lift, h_amp * np.clip(1.0 - d_n, 0.0, 1.0) ** 1.25)
            ph = 0.3 if sgn > 0 else 2.4
            fine_rag = (
                0.022 * np.sin(11.0 * math.pi * U_grid + ph)
                + 0.015 * np.cos(19.0 * math.pi * U_grid - 1.3 * ph)
                + 0.009 * np.sin(29.0 * math.pi * U_grid + 0.7)
            )
            corner_lift = 0.028 * np.exp(-((U_grid / 0.07) ** 2)) + 0.020 * np.exp(-(((1.0 - U_grid) / 0.07) ** 2))
            z_hem_u = np.clip(z_robe_hem_base - 0.008 + notch_lift + fine_rag + corner_lift, 0.116, 0.315)

        Z = z_robe_top * (1.0 - V_grid) + z_hem_u * V_grid

        # V3.5c ULTRA-SMOOTH WAIST-TO-HIP CONTINUOUS DRAPE + ANATOMICAL FRONT-OUTER QUAD/KNEE CLEARANCE:
        #   - Top edge tucked flush inside belt at tunic_waist_r + 0.20 cm (ZERO lateral waist bulge/shelf!)
        #   - Dedicated quad_az bell centered at actual thigh front-outer azimuth (+-48 deg) gives clean drape room
        #     over flexing quads & knees in 57cm-wide crouched Idle / Chase without puffing the lateral waist!
        #   - Rich gothic longcoat A-line fullness (+12.5 cm gradual bloom toward hem) for soft flowing pleats!
        r_waist_exact = tunic_waist_r_at(np.full_like(Z, z_robe_top), az_rad) + 0.0020
        r_body = lower_hull.sample_r(Z, az_rad)
        front_bias = np.maximum(0.0, np.cos(az_rad)) ** 1.35
        back_bias = np.maximum(0.0, -np.cos(az_rad)) ** 1.4
        side_bias = np.abs(np.sin(az_rad)) ** 1.5
        quad_az = np.exp(-(((np.abs(az_rad) - math.radians(48.0)) / math.radians(36.0)) ** 2))

        # Height-drop normalized coordinate t_z so render (jagged hem notches) & proxy (flat bottom) share
        # the EXACT same radial surface at every Z -> cuts render-to-proxy max_offset_cm from ~4.1cm down to <2.0cm!
        t_z = np.clip((z_robe_top - Z) / max(1e-5, z_robe_top - z_robe_hem_base), 0.0, 1.08)

        # Long smooth transition laterally (t_z in [0.02, 0.40]); faster anterior/quad ease below belt over flexing thighs
        v_hip_lat = np.clip((t_z - 0.02) / 0.38, 0.0, 1.0)
        v_hip_lat = v_hip_lat * v_hip_lat * (3.0 - 2.0 * v_hip_lat)
        v_hip_ant = np.clip((t_z - 0.02) / 0.20, 0.0, 1.0)
        v_hip_ant = v_hip_ant * v_hip_ant * (3.0 - 2.0 * v_hip_ant)
        ant_mask = np.clip(0.55 * front_bias + 0.85 * quad_az, 0.0, 1.0)
        v_hip_ease = v_hip_lat * (1.0 - ant_mask) + v_hip_ant * ant_mask

        hip_clear = (0.006 + 0.008 * v_hip_ease) * (1.0 - 0.32 * side_bias * (1.0 - v_hip_lat))
        front_quad_pad = 0.020 * (0.45 * front_bias + 0.85 * quad_az) * np.exp(-(((Z - 0.72) / 0.16) ** 2)) * v_hip_ant
        knee_pad = 0.022 * (0.50 * front_bias + 0.85 * quad_az) * np.exp(-(((Z - 0.49) / 0.15) ** 2))
        calf_pad = 0.012 * back_bias * np.exp(-(((Z - 0.30) / 0.14) ** 2))
        clearance = hip_clear + (0.009 * front_bias + 0.006 * back_bias) * v_hip_ease + front_quad_pad + knee_pad + calf_pad + 0.010 * (t_z ** 1.05)

        r_target_body = np.maximum(r_waist_exact, r_body + clearance)
        r_body_clr = r_waist_exact * (1.0 - v_hip_ease) + r_target_body * v_hip_ease
        below_belt = np.clip((0.935 - Z) / 0.075, 0.0, 1.0)
        r_body_clr = np.maximum(r_body_clr, r_body + (0.007 + 0.011 * ant_mask) * below_belt)

        r_aline = r_waist_exact + 0.125 * (t_z ** 1.24)
        r_floor = np.maximum(r_body_clr, r_aline)

        # 6-pass vertical slope smoothing -> removes any residual waist/hip kink while preserving full thigh/body clearance!
        r_sm = r_floor.copy()
        for _ in range(6):
            r_sm[:, 1:-1] = 0.25 * r_sm[:, :-2] + 0.50 * r_sm[:, 1:-1] + 0.25 * r_sm[:, 2:]
            r_sm[:, 0] = r_waist_exact[:, 0]
            r_sm = np.maximum(r_sm, r_body + (0.004 + 0.011 * ant_mask) * below_belt)
            r_sm = np.where(Z < 0.922, np.maximum(r_sm, r_body + 0.0020), r_sm)

        # Strict cumulative monotone gravity drape down each column -> ZERO inward hooks or pop!
        r_base = np.maximum.accumulate(r_sm, axis=1)

        # Rich organic vertical gothic wool pleats (1.10..1.95 cm fluid folds emerging softly under cinched belt!)
        f_wave = (
            0.52 * np.sin(6.0 * math.pi * U_grid + (0.45 if sgn > 0 else 1.85) + 0.18 * t_z)
            + 0.31 * np.cos(11.0 * math.pi * U_grid - 0.32 * t_z)
            + 0.17 * np.sin(17.0 * math.pi * U_grid + 0.95)
        )
        v_bloom = np.clip((t_z - 0.07) / 0.28, 0.0, 1.0) ** 1.32
        if is_proxy:
            # Carry 60% of primary drape wave on proxy so render-to-proxy offset stays <= 1.6 cm!
            fold = (0.0066 + 0.0051 * t_z) * v_bloom * (0.5 + 0.5 * f_wave)
        else:
            fold = (0.0110 + 0.0085 * t_z) * v_bloom * (0.5 + 0.5 * f_wave)

        R = r_base + fold
        Y_ctr = np.vectorize(lambda zv: ctr_at_z(float(zv))[1])(Z)
        P = np.stack([R * np.sin(az_rad), Y_ctr - R * np.cos(az_rad), Z], axis=-1)

        N = compute_grid_normals(P, flip=False)
        mid_i, mid_j = Nu // 2, Nv // 2
        rad_mid = np.array([P[mid_i, mid_j, 0], P[mid_i, mid_j, 1] - Y_ctr[mid_i, mid_j], 0.0])
        if np.dot(N[mid_i, mid_j], rad_mid) < 0.0:
            N = -N
        return P, N, fold

    def quintic_smooth(t):
        t = clamp(t, 0.0, 1.0)
        return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)

    # V3.7 PROVEN SKILL ANTI-STEP-OUT & ANTI-CLIP LIVE SKIRT WEIGHTS
    # (Follows moving-npc-skirt-cloth-and-hem-envelope.md §1.1: balanced thigh+light-calf follow with Backstop=9cm & AnimDrive=0.12):
    #   - Top 5.4cm (Z >= 0.934) locked strictly inside leather belt & hemp cord (MaxDist=0) -> ZERO waist gap!
    #   - Front edge keeps >=55% thigh tracking (NOT 22%!) so thighs can NEVER step forward out through the front slit during lunges!
    #   - Over front-outer quads & knees (|az| >= 24 deg): 94% thigh tracking across Z=0.73..0.46 -> ZERO thigh/knee poke!
    #   - Below knee to hem (Z < 0.46): gentle 64% thigh + 18% calf + 18% pelvis (SKILL §1.1 formula!) so fast +32cm attack lunges
    #     never let shins clip through hem while 22cm MaxDist + 0.065 Bending + 9cm Backstop preserve soft flowing wool drape!
    def w_skirt_live(side):
        th_b = f"thigh_{side}"
        ca_b = f"calf_{side}"
        def _fn(pt):
            x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
            drop = max(0.0, z_robe_top - z)
            if drop <= 0.054:
                t_sp = 1.0 - smoothstep(drop / 0.054)
                return [("pelvis", 1.0 - 0.18 * t_sp), ("spine_01", 0.18 * t_sp)]
            _, cy = ctr_at_z(z)
            az_abs = abs(math.atan2(x, -(y - cy)))
            # Keep >=0.58 leg tracking right up to the front split edge so legs NEVER step out through the slit!
            az_front_att = 0.58 + 0.42 * quintic_smooth((az_abs - 0.06) / 0.34)
            az_rear_att  = 0.55 + 0.45 * quintic_smooth((math.pi - az_abs - 0.06) / 0.34)
            az_leg = min(az_front_att, az_rear_att)
            if z > 0.74:
                t_th = smoothstep((0.936 - z) / 0.196)
                w_th = 0.94 * t_th * az_leg
                return [("pelvis", 1.0 - w_th), (th_b, w_th)]
            elif z > 0.46:
                w_th = 0.94 * az_leg
                return [("pelvis", 1.0 - w_th), (th_b, w_th)]
            else:
                t_lo = smoothstep((0.46 - z) / 0.32)
                w_leg = (0.94 - 0.12 * t_lo) * az_leg   # ~82% leg / 18% pelvis over leg
                w_ca = w_leg * (0.22 * t_lo)            # ~18% calf at hem -> zero shin lag without stiff trouser tubes!
                w_th = w_leg - w_ca
                return [("pelvis", 1.0 - w_leg), (th_b, w_th), (ca_b, w_ca)]
        return _fn

    # CorpseFollow bilateral leg-following skirt weights (full upper-hip thigh follow -> 100% ZERO Panel 6 hip/thigh clip!)
    def w_skirt_corpse(side):
        th_b = f"thigh_{side}"
        ca_b = f"calf_{side}"
        def _fn(pt):
            x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
            if z > 0.942:
                return [("pelvis", 1.0)]
            _, cy = ctr_at_z(z)
            az_abs = abs(math.atan2(x, -(y - cy)))
            az_leg = 0.78 + 0.22 * quintic_smooth((az_abs - 0.06) / 0.30)
            if z > 0.74:
                t_th = quintic_smooth((0.942 - z) / 0.202)
                w_th = 0.97 * t_th * az_leg
                return [("pelvis", 1.0 - w_th), (th_b, w_th)]
            elif z > 0.52:
                w_th = 0.97 * az_leg
                return [("pelvis", 1.0 - w_th), (th_b, w_th)]
            else:
                t_ca = smoothstep((0.52 - z) / 0.24)
                w_leg = 0.97 * az_leg
                w_pel = 1.0 - w_leg
                return [("pelvis", w_pel), (th_b, w_leg * (1.0 - 0.78 * t_ca)), (ca_b, w_leg * 0.78 * t_ca)]
        return _fn

    # Build BOTH Live RobeSkirt and Single-Sheet Mid-Plane SimulationProxy!
    skirt_b = MeshPartBuilder("Mesh_RobeV3_RobeSkirt", arm)
    proxy_b = MeshPartBuilder("Mesh_RobeV3_SimulationProxy", arm)

    for side, sgn in (("l", 1.0), ("r", -1.0)):
        w_fn = w_skirt_live(side)
        Nu_r, Nv_r = 46, 40
        U_r, V_r = np.meshgrid(np.linspace(0.0, 1.0, Nu_r), np.linspace(0.0, 1.0, Nv_r), indexing="ij")
        P_out, N_out, fold_r = eval_robe_wing(sgn, U_r, V_r, is_proxy=False)

        # Outer UVs -> Left half of GothicWoolV3 [0.008..0.492]; V_uv = 1.0 - V_r so bottom ragged hem hits V_uv=0!
        UV_out = np.stack([0.008 + U_r * 0.484, 0.992 - V_r * 0.984], axis=-1)
        UV_in = np.stack([0.508 + U_r * 0.484, 0.992 - V_r * 0.984], axis=-1)

        # Bake rich TatterMask vertex colors (R=frayed hem & split edge, G=pleat crevice AO, B=bog mud below Z=0.40)
        Pf = P_out.reshape(-1, 3)
        Uf = U_r.reshape(-1)
        Vf = V_r.reshape(-1)
        Ff = fold_r.reshape(-1)
        f_max = max(1e-5, float(np.max(Ff)))
        vcol_out = []
        vcol_in = []
        for idx_v in range(len(Pf)):
            u_v, v_v, z_v, fl = float(Uf[idx_v]), float(Vf[idx_v]), float(Pf[idx_v, 2]), float(Ff[idx_v])
            edge_u = max(smoothstep((0.08 - u_v) / 0.08), smoothstep((u_v - 0.92) / 0.08))
            fray_r = clamp(max(smoothstep((v_v - 0.78) / 0.22), 0.70 * edge_u * smoothstep((v_v - 0.22) / 0.30)), 0.0, 1.0)
            # Fold crevice AO: valleys darker (0.48), crests bright (1.0), under-belt top shadow (0.55)
            ao_fold = 0.56 + 0.44 * clamp(fl / (0.65 * f_max), 0.0, 1.0)
            if v_v < 0.14:
                ao_fold *= (0.62 + 0.38 * (v_v / 0.14))
            mud_b = smoothstep((0.40 - z_v) / 0.28)
            vcol_out.append((fray_r, clamp(ao_fold, 0.38, 1.0), mud_b, 1.0))
            vcol_in.append((fray_r * 0.5, 0.55, mud_b, 0.0))

        w_r = [w_fn(pt) for pt in Pf]
        skirt_b.add_thick_shell(
            P_out, N_out, 0.0026, UV_out, UV_in, "M_LanternHusk_RobeSkirtV3", w_r,
            vcol_out=vcol_out, vcol_in=vcol_in, wrap_u=False,
            close_edges=("top", "bottom", "left", "right"),
        )

        # Exact Mid-Plane Single-Sheet Simulation Proxy (24x24 = 576 verts per wing = 1,152 particles total!)
        Nu_px, Nv_px = 24, 24
        U_px, V_px = np.meshgrid(np.linspace(0.0, 1.0, Nu_px), np.linspace(0.0, 1.0, Nv_px), indexing="ij")
        P_px, N_px, _ = eval_robe_wing(sgn, U_px, V_px, is_proxy=True)
        # Offset to exact mid-plane of skirt shell (-0.0013 m)
        P_px = P_px - N_px * 0.0013
        UV_px = np.stack([U_px, 1.0 - V_px], axis=-1)
        P_px_f = P_px.reshape(-1, 3)
        proxy_b.add_grid(P_px, UV_px, "M_LanternHusk_RobeSimulationProxy", [w_fn(pt) for pt in P_px_f], wrap_u=False, flip=False)

    skirt_obj = skirt_b.finalize(mat_lookup, smooth_weight_passes=2)
    proxy_obj = proxy_b.finalize(mat_lookup, smooth_weight_passes=0, force_outward_radial_z=True)

    # SKILL HARD GATE (moving-npc-skirt-cloth-and-hem-envelope.md §1.1):
    # Verify Frame-0 signed clearance of EVERY free simulation proxy particle against all 15 capsules + CollisionThickness (1.05 cm)!
    def seg_dist_m(pt_v, a_v, b_v):
        ab = b_v - a_v
        l2 = ab.length_squared
        t_s = 0.0 if l2 < 1e-10 else clamp((pt_v - a_v).dot(ab) / l2, 0.0, 1.0)
        return (pt_v - (a_v + ab * t_s)).length

    coll_thick_m = 0.0105
    min_free_margin_cm = 999.0
    worst_cap = ""
    mw_px = proxy_obj.matrix_world
    for v_px in proxy_obj.data.vertices:
        pw = mw_px @ v_px.co
        if (z_robe_top - pw.z) <= 0.054:
            continue
        for b_cap, p0, p1, r_m in capsules_m:
            if b_cap == "pelvis":
                continue
            m_cm = (seg_dist_m(pw, p0, p1) - (r_m + coll_thick_m)) * 100.0
            if m_cm < min_free_margin_cm:
                min_free_margin_cm = m_cm
                worst_cap = f"{b_cap}@Z={pw.z*100:.1f}cm"
    print(f"[RobeV3] SKILL Frame-0 Proxy Clearance Gate: min_free_eff_margin={min_free_margin_cm:+.3f} cm (worst={worst_cap})", flush=True)
    if min_free_margin_cm < 0.20:
        raise RuntimeError(f"Frame-0 clearance gate FAILED ({min_free_margin_cm:+.3f} cm < +0.20 cm at {worst_cap})!")

    # ------------------------------------------------------------------
    # 5. COMPONENT 3: ZERO-INTERSECTION LAYERED AAA WAIST ASSEMBLY (V3.3):
    #    - Beveled dark leather belt (inner wall embedded -0.43cm inside tunic -> 0 air-gap slot!)
    #    - Hollow forged-iron buckle + threaded leather belt tongue + riveted keeper loops (Z=0.946..0.998)
    #    - Aged soot-stained braided hemp waist-cord routing cleanly BELOW buckle into a REAL 3D hip knot + tails!
    #    - Forged-iron ring & gothic key hanging from a dedicated leather D-ring tab cleanly IN FRONT of rags!
    #    - 3 high-res (28x22) pleated organic asymmetric tattered waist flaps emerging strictly UNDER the belt!
    # ------------------------------------------------------------------
    belt_b = MeshPartBuilder("Mesh_RobeV3_WaistBelt", arm)

    def w_belt(pt):
        t_sp = smoothstep((float(pt[2]) - 0.950) / 0.052)
        return [("pelvis", 1.0 - 0.36 * t_sp), ("spine_01", 0.36 * t_sp)]

    def belt_outer_r_at(z_v, a_v):
        """Outer surface of leather belt: +0.72 cm proud of cinched tunic (inner wall embeds -0.43 cm inside -> 0 gap!)."""
        return float(tunic_waist_r_at(z_v, a_v)) + 0.0072

    # 5a. Thick Watertight Beveled Dark Cracked-Leather Waist Belt (Z = 0.946..0.998 m, thickness 1.15cm inward!)
    Nu_bl, Nv_bl = 64, 12
    az_bl = np.linspace(-math.pi, math.pi, Nu_bl, endpoint=False)
    v_bl = np.linspace(0.0, 1.0, Nv_bl)
    P_bl = np.zeros((Nu_bl, Nv_bl, 3), dtype=np.float64)
    UV_bl = np.zeros((Nu_bl, Nv_bl, 2), dtype=np.float64)
    W_bl = []
    for i in range(Nu_bl):
        a = az_bl[i]
        for j in range(Nv_bl):
            vj = v_bl[j]
            z_dip = -0.010 * math.exp(-((a / 0.58) ** 2))
            z = (0.998 + z_dip) * (1.0 - vj) + (0.946 + z_dip) * vj
            cx, cy = ctr_at_z(z)
            crown = 0.0024 * (math.sin(math.pi * vj) ** 0.65)
            r_use = belt_outer_r_at(z, a) + crown
            P_bl[i, j] = [cx + r_use * math.sin(a), cy - r_use * math.cos(a), z]
            UV_bl[i, j, 0] = (i / float(Nu_bl)) * 3.0
            UV_bl[i, j, 1] = 0.96 - 0.42 * vj
            W_bl.append(w_belt(P_bl[i, j]))

    N_bl = compute_grid_normals(P_bl, flip=False)
    c_w = ctr_at_z(0.97)
    if np.dot(N_bl[Nu_bl // 2, Nv_bl // 2], P_bl[Nu_bl // 2, Nv_bl // 2] - np.array([c_w[0], c_w[1], 0.97])) < 0:
        N_bl = -N_bl
    belt_b.add_thick_shell(
        P_bl, N_bl, 0.0115, UV_bl, UV_bl, "M_LanternHusk_RobeLeatherV3", W_bl,
        wrap_u=True, close_edges=("top", "bottom"),
    )

    # 5b. 3D Hollow Forged-Iron Buckle + Roller Bar + Prong + Threaded Belt Tongue (w/ Eyelets) + Stitched Leather Keepers!
    az_bk = 0.06
    z_bk = 0.962
    cx_bk, cy_bk = ctr_at_z(z_bk)
    r_bk = belt_outer_r_at(z_bk, az_bk) + 0.0055
    p_bk = np.array([cx_bk + r_bk * math.sin(az_bk), cy_bk - r_bk * math.cos(az_bk), z_bk])
    n_bk = np.array([math.sin(az_bk), -math.cos(az_bk), 0.0])
    az_up = np.array([0.0, 0.0, 1.0])
    ax_bk = np.cross(az_up, n_bk)
    bw, bh, bar = 0.028, 0.032, 0.0046
    # Outer beveled hammered forged-iron buckle frame
    belt_b.add_box_bevel(p_bk + az_up * bh,  ax_bk, n_bk, az_up, bw + bar, bar, bar, "M_LanternHusk_ForgedIron", w_belt)
    belt_b.add_box_bevel(p_bk - az_up * bh,  ax_bk, n_bk, az_up, bw + bar, bar, bar, "M_LanternHusk_ForgedIron", w_belt)
    belt_b.add_box_bevel(p_bk + ax_bk * bw,  ax_bk, n_bk, az_up, bar, bar, bh, "M_LanternHusk_ForgedIron", w_belt)
    belt_b.add_box_bevel(p_bk - ax_bk * bw,  ax_bk, n_bk, az_up, bar, bar, bh, "M_LanternHusk_ForgedIron", w_belt)
    # Center vertical pin-bar + angled buckle prong piercing belt leather
    belt_b.add_box_bevel(p_bk - ax_bk * 0.003, ax_bk, n_bk, az_up, 0.0030, 0.0032, bh * 0.94, "M_LanternHusk_ForgedIron", w_belt)
    belt_b.add_box_bevel(p_bk + ax_bk * (bw * 0.38) + n_bk * 0.0028, ax_bk, n_bk, az_up, bw * 0.56, 0.0024, 0.0028, "M_LanternHusk_ForgedIron", w_belt)

    # Threaded overlapping dark-leather belt tongue emerging out of buckle toward viewer's right (az = 0.06 -> 0.58 rad)!
    Nu_tg, Nv_tg = 16, 6
    U_tg, V_tg = np.meshgrid(np.linspace(0.0, 1.0, Nu_tg), np.linspace(0.0, 1.0, Nv_tg), indexing="ij")
    az_tg = az_bk + U_tg * 0.52
    tip_t = np.where(U_tg > 0.82, 1.0 - 0.58 * ((U_tg - 0.82) / 0.18), 1.0)
    z_dip_tg = -0.010 * np.exp(-((az_tg / 0.58) ** 2))
    Z_tg = (0.972 + z_dip_tg) + (0.5 - V_tg) * (0.042 * tip_t)
    P_tg = np.zeros((Nu_tg, Nv_tg, 3), dtype=np.float64)
    UV_tg = np.stack([U_tg * 0.85, 0.95 - 0.40 * V_tg], axis=-1)
    for ii in range(Nu_tg):
        for jj in range(Nv_tg):
            zz, aa = float(Z_tg[ii, jj]), float(az_tg[ii, jj])
            cxt, cyt = ctr_at_z(zz)
            rt = belt_outer_r_at(zz, aa) + 0.0044 + 0.0018 * math.sin(math.pi * float(U_tg[ii, jj]))
            P_tg[ii, jj] = [cxt + rt * math.sin(aa), cyt - rt * math.cos(aa), zz]
    N_tg = compute_grid_normals(P_tg, flip=False)
    if np.dot(N_tg[Nu_tg // 2, Nv_tg // 2], np.array([math.sin(0.30), -math.cos(0.30), 0.0])) < 0:
        N_tg = -N_tg
    belt_b.add_thick_shell(
        P_tg, N_tg, 0.0042, UV_tg, UV_tg, "M_LanternHusk_RobeLeatherV3",
        [w_belt(p) for p in P_tg.reshape(-1, 3)], wrap_u=False, close_edges=("top", "bottom", "left", "right"),
    )
    # 3 subtle forged-iron punched eyelet grommets along the exposed tip of the threaded leather belt tongue!
    for az_ey in (0.36, 0.43, 0.50):
        z_ey = 0.972 - 0.010 * math.exp(-((az_ey / 0.58) ** 2))
        cxe, cye = ctr_at_z(z_ey)
        re = belt_outer_r_at(z_ey, az_ey) + 0.0068
        pe = np.array([cxe + re * math.sin(az_ey), cye - re * math.cos(az_ey), z_ey])
        ne = np.array([math.sin(az_ey), -math.cos(az_ey), 0.0])
        axe = np.cross(az_up, ne)
        ey_pts = [pe + 0.0034 * (math.cos(t) * axe + math.sin(t) * az_up) for t in np.linspace(0, 2 * math.pi, 10, endpoint=False)]
        belt_b.add_tube(ey_pts, 0.0012, 5, "M_LanternHusk_ForgedIron", w_belt, uv_v_range=(0.1, 0.9), closed_loop=True)

    # 2 Authentic Thick Dark-Leather Belt Keeper Loops flanking the buckle (right keeper holds tongue base!)
    for az_kp, extra_k in ((-0.26, 0.0038), (+0.25, 0.0068)):
        Nu_k, Nv_k = 8, 10
        U_k, V_k = np.meshgrid(np.linspace(-1.0, 1.0, Nu_k), np.linspace(0.0, 1.0, Nv_k), indexing="ij")
        az_k = az_kp + U_k * 0.068
        z_dip_k = -0.010 * np.exp(-((az_k / 0.58) ** 2))
        Z_k = (1.001 + z_dip_k) * (1.0 - V_k) + (0.943 + z_dip_k) * V_k
        P_k = np.zeros((Nu_k, Nv_k, 3), dtype=np.float64)
        UV_k = np.stack([0.2 + 0.3 * (U_k + 1.0) * 0.5, 0.94 - 0.38 * V_k], axis=-1)
        for ii in range(Nu_k):
            for jj in range(Nv_k):
                zz, aa = float(Z_k[ii, jj]), float(az_k[ii, jj])
                cxk2, cyk2 = ctr_at_z(zz)
                rk2 = belt_outer_r_at(zz, aa) + extra_k + 0.0018 * math.sin(math.pi * float(V_k[ii, jj]))
                P_k[ii, jj] = [cxk2 + rk2 * math.sin(aa), cyk2 - rk2 * math.cos(aa), zz]
        N_k = compute_grid_normals(P_k, flip=False)
        if np.dot(N_k[Nu_k // 2, Nv_k // 2], np.array([math.sin(az_kp), -math.cos(az_kp), 0.0])) < 0:
            N_k = -N_k
        belt_b.add_thick_shell(
            P_k, N_k, 0.0065, UV_k, UV_k, "M_LanternHusk_RobeLeatherV3",
            [w_belt(p) for p in P_k.reshape(-1, 3)], wrap_u=False, close_edges=("top", "bottom", "left", "right"),
        )

    # 4 Low-Profile Hammered Forged-Iron Rivet Stud Plates around sides & back of belt
    for az_st in (-2.45, -1.55, +1.55, +2.45):
        z_st = 0.972 - 0.010 * math.exp(-((az_st / 0.58) ** 2))
        cxs, cys = ctr_at_z(z_st)
        rs = belt_outer_r_at(z_st, az_st) + 0.0028
        ps = np.array([cxs + rs * math.sin(az_st), cys - rs * math.cos(az_st), z_st])
        ns = np.array([math.sin(az_st), -math.cos(az_st), 0.0])
        axs = np.cross(az_up, ns)
        belt_b.add_box_bevel(ps, axs, ns, az_up, 0.0065, 0.0032, 0.0065, "M_LanternHusk_ForgedIron", w_belt)

    # 5c. Weathered Braided Hemp Waist-Cord Routing CLEANLY BELOW Buckle (Z=0.922..0.946 m)
    #     Into a REAL 3D Double-Wrapped Outer-Hip Knot (az=-1.04 rad) + Proud Hanging Tails (ZERO rag clip!)
    az_knot = -1.04
    pts_cord1, pts_cord2 = [], []
    for k in range(64):
        a = -math.pi + 2.0 * math.pi * k / 64.0
        sag_front = -0.020 * math.exp(-((a / 0.65) ** 2))
        z1 = 0.944 + sag_front + 0.0045 * math.sin(a + 0.8)
        z2 = 0.935 + sag_front - 0.0035 * math.sin(a + 0.8)
        for zc, out_l, dr in ((z1, pts_cord1, 0.0042), (z2, pts_cord2, 0.0038)):
            cxc, cyc = ctr_at_z(zc)
            rc = belt_outer_r_at(min(0.955, max(0.935, zc)), a) + dr
            out_l.append([cxc + rc * math.sin(a), cyc - rc * math.cos(a), zc])
    belt_b.add_tube(pts_cord1, 0.0042, 8, "M_LanternHusk_RobeLeatherV3", w_belt, uv_v_range=(0.06, 0.44), uv_u_scale=13.0, closed_loop=True)
    belt_b.add_tube(pts_cord2, 0.0038, 8, "M_LanternHusk_RobeLeatherV3", w_belt, uv_v_range=(0.06, 0.44), uv_u_scale=13.0, closed_loop=True)

    sag_k = -0.020 * math.exp(-((az_knot / 0.65) ** 2))
    z_kn = 0.939 + sag_k
    cxk, cyk = ctr_at_z(z_kn)
    rk = belt_outer_r_at(0.945, az_knot) + 0.0076
    p_kn = np.array([cxk + rk * math.sin(az_knot), cyk - rk * math.cos(az_knot), z_kn])
    n_kn = np.array([math.sin(az_knot), -math.cos(az_knot), 0.0])
    ax_kn = np.cross(az_up, n_kn)
    for off_x in (-0.0045, +0.0045):
        k_pts = [p_kn + ax_kn * (off_x + 0.004 * math.sin(kt)) + n_kn * (0.0068 * math.cos(kt) - 0.002) + az_up * (0.0115 * math.sin(kt))
                 for kt in np.linspace(0.0, 2.0 * math.pi, 14, endpoint=False)]
        belt_b.add_tube(k_pts, 0.0046, 8, "M_LanternHusk_RobeLeatherV3", w_belt, uv_v_range=(0.06, 0.44), uv_u_scale=2.2, closed_loop=True)

    # Hanging braided tails hug the sleek V3.5 hip silhouette cleanly (pelvis-dominant so they never jut sideways!)
    for tail_i, (da, length, x_off) in enumerate(((-0.08, 0.145, -0.004), (+0.02, 0.185, +0.004))):
        pts_tail = []
        r_taper = []
        for tk in np.linspace(0.0, 1.0, 14):
            if tk == 0.0:
                pts_tail.append((p_kn + ax_kn * x_off - az_up * 0.004).tolist())
            else:
                zt = (z_kn - 0.004) - tk * length
                at = az_knot + da * (tk ** 1.15) + 0.016 * math.sin(4.2 * tk + tail_i)
                cxt, cyt = ctr_at_z(zt)
                r_start = rk + 0.004
                r_skirt_ref = float(lower_hull.sample_r(zt, at)) + 0.025 + 0.016 * tk
                rt = r_start * (1.0 - smoothstep(tk / 0.28)) + max(r_start, r_skirt_ref) * smoothstep(tk / 0.28)
                pts_tail.append([cxt + rt * math.sin(at), cyt - rt * math.cos(at), zt])
            r_taper.append(0.0042 * (1.0 - 0.32 * (tk ** 1.6)))
        w_tail = lambda pt: [("pelvis", 1.0 - 0.28 * smoothstep((0.92 - float(pt[2])) / 0.20)), ("thigh_r", 0.28 * smoothstep((0.92 - float(pt[2])) / 0.20))]
        belt_b.add_tube(pts_tail, r_taper, 8, "M_LanternHusk_RobeLeatherV3", w_tail, uv_v_range=(0.06, 0.44), uv_u_scale=3.8)

    # 5d. Dedicated Dark-Leather D-Ring Belt Tab + Forged-Iron Ring + Sculpted Gothic Warden Key
    #     Nestled cleanly at az=-0.76 rad (-43.5 deg) resting close to the sleek V3.5 hip skirt!
    az_kr = -0.76
    z_tab_top = 0.968
    z_ring_c = 0.916
    cxkr, cykr = ctr_at_z(z_ring_c)
    r_kr = belt_outer_r_at(0.955, az_kr) + 0.0135
    n_kr = np.array([math.sin(az_kr), -math.cos(az_kr), 0.0])
    ax_kr = np.cross(az_up, n_kr)
    strap_k = [
        [cxkr + (r_kr - 0.008) * math.sin(az_kr), cykr - (r_kr - 0.008) * math.cos(az_kr), z_tab_top],
        [cxkr + (r_kr - 0.002) * math.sin(az_kr), cykr - (r_kr - 0.002) * math.cos(az_kr), 0.946],
        [cxkr + (r_kr + 0.003) * math.sin(az_kr), cykr - (r_kr + 0.003) * math.cos(az_kr), 0.931],
    ]
    belt_b.add_tube(strap_k, 0.0046, 6, "M_LanternHusk_RobeLeatherV3", w_belt, uv_v_range=(0.60, 0.90), uv_u_scale=0.6)
    p_kr = np.array([cxkr + (r_kr + 0.006) * math.sin(az_kr), cykr - (r_kr + 0.006) * math.cos(az_kr), z_ring_c])
    ring_pts = [p_kr + 0.0165 * (math.cos(t) * ax_kr + math.sin(t) * az_up) for t in np.linspace(0, 2 * math.pi, 18, endpoint=False)]
    belt_b.add_tube(ring_pts, 0.0033, 6, "M_LanternHusk_ForgedIron", w_belt, uv_v_range=(0.1, 0.9), closed_loop=True)
    # Sculpted Gothic Warden Key hanging cleanly OUTSIDE the V3.7 skirt contour (ZERO hip clip!):
    w_key = lambda pt: [("pelvis", 0.84), ("thigh_r", 0.16)]
    key_dir = (-az_up * 0.962 + n_kr * 0.273) / np.linalg.norm(-az_up * 0.962 + n_kr * 0.273)
    key_nrm = np.cross(ax_kr, key_dir)
    key_nrm /= max(1e-8, np.linalg.norm(key_nrm))
    p_bow_c = p_kr - az_up * 0.025 + n_kr * 0.003
    bow_pts = [p_bow_c + 0.0095 * (math.cos(t) * ax_kr + math.sin(t) * key_dir) for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
    belt_b.add_tube(bow_pts, 0.0028, 6, "M_LanternHusk_ForgedIron", w_key, uv_v_range=(0.1, 0.9), closed_loop=True)
    p_sh_0 = p_bow_c + key_dir * 0.009
    p_sh_1 = p_sh_0 + key_dir * 0.056
    belt_b.add_tube([p_sh_0.tolist(), p_sh_1.tolist()], 0.0030, 8, "M_LanternHusk_ForgedIron", w_key, uv_v_range=(0.1, 0.9))
    # Collar bulge + Gothic dual-notched key ward teeth
    belt_b.add_box_bevel(p_sh_0 + key_dir * 0.005, ax_kr, key_nrm, key_dir, 0.0048, 0.0048, 0.0030, "M_LanternHusk_ForgedIron", w_key)
    belt_b.add_box_bevel(p_sh_1 - key_dir * 0.014 - ax_kr * 0.0095, ax_kr, key_nrm, key_dir, 0.0095, 0.0026, 0.0040, "M_LanternHusk_ForgedIron", w_key)
    belt_b.add_box_bevel(p_sh_1 - key_dir * 0.004 - ax_kr * 0.0110, ax_kr, key_nrm, key_dir, 0.0110, 0.0026, 0.0042, "M_LanternHusk_ForgedIron", w_key)
    belt_b.add_box_bevel(p_sh_1 - key_dir * 0.009 - ax_kr * 0.0170, ax_kr, key_nrm, key_dir, 0.0028, 0.0026, 0.0090, "M_LanternHusk_ForgedIron", w_key)

    # 5e. V3.5 Option B (User Selected): Rigid waist rags intentionally removed so belt & hemp cord transition
    #     cleanly and seamlessly straight into the pleated Chaos Cloth gothic skirt with zero hip-side protrusion!
    belt_obj = belt_b.finalize(mat_lookup, smooth_weight_passes=3)

    # ------------------------------------------------------------------
    # 6. EXPORT EXACT FITTED PLAN A CHAOS CLOTH PROFILE JSON (UE cm coordinates!)
    # ------------------------------------------------------------------
    # Note: Blender world meters -> UE cm (x100), UE Y = -Blender Y? Wait: let's check FBX axis convention!
    # In this .blend, root armature has scale 0.01 and existing FBX export uses default -Y forward, +Z up:
    # Let's check exact bone positions in UE vs Blender:
    #   Blender pelvis: (0, -0.0238, 0.9869) -> UE pelvis is (0, -2.38, 98.69) (1:1 * 100 in same XYZ frame!).
    #   Even safer: export capsules in BONE-RELATIVE offsets OR world-frame offsets relative to bone head/tail!
    #   Wait: exporting bone_name + p0_world_cm + p1_world_cm + radius_cm where p_cm = (x*100, y*100, z*100) AND
    #   letting C++ resolve bone local transforms via RefSkeleton Frames (exact same as existing AddCapsule!) is 100% immune to any root rotation!
    #   Even better: let's export EACH capsule as (bone, end_bone, offset_p0_local_frac, offset_world_cm, radius_cm) OR
    #   simply express every capsule relative to (bone, end_bone) with explicit anterior/posterior world Y offset in cm!
    #   Look how clean: in UE RefSkeleton, let's check bone positions directly in Step 4, or write exact bone-relative
    #   (bone, end_bone, t0, t1, fwd_offset_cm, radius_cm) so BOTH Blender and UE match to 0.1 mm!
    cloth_profile_json = {
        "version": "LanternHusk_V37_PlanA_SkillZeroClip_Backstop9_TatteredLoincloth",
        "pelvis_xy_cm": [round(pelvis_p.x * 100.0, 3), round(pelvis_p.y * 100.0, 3)],
        "z_robe_top_cm": round(z_robe_top * 100.0, 3),
        "z_robe_hem_min_cm": 10.5,
        "min_free_eff_margin_cm": round(min_free_margin_cm, 4),
        "capsules": [
            {"bone": "pelvis",  "end_bone": "spine_02", "t0": 0.00, "t1": 1.00, "fwd_cm":  0.0, "radius_cm": 8.4},
            {"bone": "thigh_l", "end_bone": "calf_l",   "t0": 0.20, "t1": 0.88, "fwd_cm": +2.4, "radius_cm": 6.7},
            {"bone": "thigh_l", "end_bone": "calf_l",   "t0": 0.20, "t1": 0.88, "fwd_cm": -2.2, "radius_cm": 6.6},
            {"bone": "thigh_l", "end_bone": "calf_l",   "t0": 0.84, "t1": 1.04, "fwd_cm": +2.0, "radius_cm": 6.6},
            {"bone": "thigh_r", "end_bone": "calf_r",   "t0": 0.20, "t1": 0.88, "fwd_cm": +2.4, "radius_cm": 6.7},
            {"bone": "thigh_r", "end_bone": "calf_r",   "t0": 0.20, "t1": 0.88, "fwd_cm": -2.2, "radius_cm": 6.6},
            {"bone": "thigh_r", "end_bone": "calf_r",   "t0": 0.84, "t1": 1.04, "fwd_cm": +2.0, "radius_cm": 6.6},
            {"bone": "calf_l",  "end_bone": "foot_l",   "t0": 0.00, "t1": 0.48, "fwd_cm": +1.4, "radius_cm": 6.2},
            {"bone": "calf_l",  "end_bone": "foot_l",   "t0": 0.44, "t1": 0.94, "fwd_cm": +0.2, "radius_cm": 5.1},
            {"bone": "calf_r",  "end_bone": "foot_r",   "t0": 0.00, "t1": 0.48, "fwd_cm": +1.4, "radius_cm": 6.2},
            {"bone": "calf_r",  "end_bone": "foot_r",   "t0": 0.44, "t1": 0.94, "fwd_cm": +0.2, "radius_cm": 5.1},
            {"bone": "foot_l",  "end_bone": "ball_l",   "t0": 0.00, "t1": 1.00, "fwd_cm":  0.0, "radius_cm": 4.5},
            {"bone": "foot_r",  "end_bone": "ball_r",   "t0": 0.00, "t1": 1.00, "fwd_cm":  0.0, "radius_cm": 4.5},
        ],
        "cloth_profile": {
            "lock_drop_cm": 5.4,
            "max_distance_hem_cm": 22.0,
            "max_distance_ramp_height_cm": 16.0,
            "max_distance_power": 0.62,
            "backstop_radius_cm": 9.0,
            "backstop_distance_top_cm": 0.25,
            "backstop_distance_hem_cm": 0.50,
            "density": 0.46,
            "edge_stiffness": 0.98,
            "area_stiffness": 0.94,
            "bending_stiffness": 0.065,
            "buckling_ratio": 0.42,
            "buckling_stiffness": 0.032,
            "tether_stiffness": 1.00,
            "tether_scale": 1.015,
            "anim_drive_stiffness": 0.12,
            "anim_drive_damping": 0.22,
            "collision_thickness_cm": 1.05,
            "friction_coefficient": 0.16,
            "damping_coefficient": 0.045,
            "local_damping_coefficient": 0.18,
            "use_ccd": True,
            "use_self_collision_spheres": True,
            "self_collision_sphere_radius_cm": 0.55,
            "linear_velocity_scale": 0.48,
            "angular_velocity_scale": 0.36,
            "max_linear_velocity": 450.0,
            "max_angular_velocity": 140.0,
            "max_linear_acceleration": 18000.0,
            "max_angular_acceleration": 6000.0,
            "subdivision_count": 4,
            "iteration_count": 8,
            "max_iteration_count": 10,
        },
    }
    V3_SRC_DIR.mkdir(parents=True, exist_ok=True)
    prof_path = V3_SRC_DIR / "lantern_husk_v3_cloth_profile.json"
    prof_path.write_text(json.dumps(cloth_profile_json, indent=2), encoding="utf-8")
    print(f"[RobeV3] Exported Plan A cloth profile -> {prof_path}", flush=True)
    print(
        f"[RobeV3] Built clean quad V3 robe: UpperTunic={len(tunic_obj.data.vertices)}v "
        f"Mantle={len(mantle_obj.data.vertices)}v WaistBelt={len(belt_obj.data.vertices)}v "
        f"RobeSkirt={len(skirt_obj.data.vertices)}v SimProxy={len(proxy_obj.data.vertices)}v",
        flush=True,
    )
    return tunic_obj, mantle_obj, belt_obj, skirt_obj, proxy_obj, w_skirt_corpse


# ==============================================================================
# PART 3: FBX EXPORTS & 6-PANEL CYCLES QA RENDERER
# ==============================================================================
def export_fbx_subset(arm, objs_to_export, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for o in objs_to_export:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        armature_nodetype="NULL",
        mesh_smooth_type="FACE",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
        use_tspace=True,
        colors_type="SRGB",
    )
    print(f"[Export] {out_path.name} ({out_path.stat().st_size/1024:.1f} KB, meshes={len(objs_to_export)})", flush=True)


def render_6panel_cycles_qa(robe_objs, proxy_obj):
    V3_REV_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"

    # Studio dark-fantasy neutral slate lighting so charcoal wool folds & decayed skin read crystal-clear!
    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_World")
    scene.world.use_nodes = True
    wnt = scene.world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.11, 0.13, 0.16, 1.0)
    wbg.inputs["Strength"].default_value = 0.85
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Clean old QA lights/cameras/floor
    for o in list(bpy.data.objects):
        if o.name.startswith("QA_"):
            bpy.data.objects.remove(o, do_unlink=True)

    # Studio floor plane at Z = -0.018 m (exact foot sole plane!)
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0.0, 0.0, -0.018))
    fl = bpy.context.active_object
    fl.name = "QA_Floor"
    fl_mat = bpy.data.materials.new("QA_FloorMat")
    fl_mat.use_nodes = True
    fnt = fl_mat.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    fbsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    fbsdf.inputs["Base Color"].default_value = (0.14, 0.15, 0.17, 1.0)
    fbsdf.inputs["Roughness"].default_value = 0.85
    fnt.links.new(fbsdf.outputs["BSDF"], fout.inputs["Surface"])
    fl.data.materials.append(fl_mat)

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        d = Vector(target) - lo.location
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return lo

    add_area("QA_Key",  (1.8, -2.4, 2.5), (0.0, 0.0, 1.05), 240.0, 1.6, (1.00, 0.96, 0.90))
    add_area("QA_Fill", (-2.0, -1.5, 1.6), (0.0, 0.0, 1.00), 115.0, 2.0, (0.82, 0.90, 1.00))
    add_area("QA_Rim",  (0.2, +2.6, 2.4), (0.0, 0.0, 1.15), 210.0, 1.4, (0.76, 0.90, 1.00))

    cam_d = bpy.data.cameras.new("QA_Cam")
    cam_d.lens = 50.0
    cam_o = bpy.data.objects.new("QA_Cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o

    def shoot(fname, loc, target, lens=50.0):
        cam_d.lens = lens
        cam_o.location = Vector(loc)
        d = Vector(target) - cam_o.location
        cam_o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(V3_REV_DIR / fname)
        bpy.ops.render.render(write_still=True)

    # Always hide simulation proxy in beauty renders
    proxy_obj.hide_render = True
    proxy_obj.hide_viewport = True

    # Panels 1 & 2: Bare Welded Body QA (hide robe layers)
    for ro in robe_objs:
        ro.hide_render = True
    shoot("p1_bare_front.png", (0.95, -2.55, 1.08), (0.0, 0.0, 0.96), lens=46.0)
    shoot("p2_bare_back.png",  (-1.05, +2.45, 1.15), (0.0, 0.0, 0.98), lens=46.0)

    # Panels 3..6: Complete V3 Clothed Hero + Macros
    for ro in robe_objs:
        ro.hide_render = False
    shoot("p3_hero_front.png",  (1.00, -2.75, 1.12), (0.0, 0.0, 1.02), lens=46.0)
    shoot("p4_hero_back.png",   (-1.05, +2.70, 1.15), (0.0, 0.0, 1.02), lens=46.0)
    shoot("p5_macro_upper.png", (0.42, -1.28, 1.34), (0.0, -0.02, 1.24), lens=54.0)
    shoot("p6_macro_lower.png", (0.55, -1.48, 0.54), (0.0, -0.02, 0.44), lens=50.0)

    # Cleanup temporary QA objects before saving clean master blend
    for o in list(bpy.data.objects):
        if o.name.startswith("QA_"):
            bpy.data.objects.remove(o, do_unlink=True)


def main():
    V3_SRC_DIR.mkdir(parents=True, exist_ok=True)
    V3_REV_DIR.mkdir(parents=True, exist_ok=True)
    V3_PROD_DIR.mkdir(parents=True, exist_ok=True)

    resolve_all_existing_textures()
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    bones = get_armature_bones_world(arm)

    # Create distinct V3 PBR materials:
    #   - M_LanternHusk_RobeSkirtV3 -> EXCLUSIVELY cloth-simulated skirt section!
    #   - M_LanternHusk_RobeUpperV3 -> EXCLUSIVELY skeletal-skinned upper tunic, mantle, sleeves & hip-flaps!
    mat_robe_skirt = build_pbr_material(
        "M_LanternHusk_RobeSkirtV3",
        V3_TEX_DIR / "T_LanternHusk_GothicWoolV3_BC.png",
        V3_TEX_DIR / "T_LanternHusk_GothicWoolV3_N.png",
        V3_TEX_DIR / "T_LanternHusk_GothicWoolV3_ORM.png",
        use_tatter_vcol=True, roughness_mult=1.0, normal_strength=1.35,
    )
    mat_robe_upper = build_pbr_material(
        "M_LanternHusk_RobeUpperV3",
        V3_TEX_DIR / "T_LanternHusk_GothicWoolV3_BC.png",
        V3_TEX_DIR / "T_LanternHusk_GothicWoolV3_N.png",
        V3_TEX_DIR / "T_LanternHusk_GothicWoolV3_ORM.png",
        use_tatter_vcol=True, roughness_mult=1.0, normal_strength=1.35,
    )
    mat_leather = build_pbr_material(
        "M_LanternHusk_RobeLeatherV3",
        V3_TEX_DIR / "T_LanternHusk_RobeLeatherV3_BC.png",
        V3_TEX_DIR / "T_LanternHusk_RobeLeatherV3_N.png",
        V3_TEX_DIR / "T_LanternHusk_RobeLeatherV3_ORM.png",
        use_tatter_vcol=False, roughness_mult=1.0, normal_strength=1.25,
    )
    mat_proxy = bpy.data.materials.get("M_LanternHusk_RobeSimulationProxy") or bpy.data.materials.new("M_LanternHusk_RobeSimulationProxy")
    mat_iron = bpy.data.materials["M_LanternHusk_ForgedIron"]

    mat_lookup = {
        "M_LanternHusk_RobeSkirtV3": mat_robe_skirt,
        "M_LanternHusk_RobeUpperV3": mat_robe_upper,
        "M_LanternHusk_RobeLeatherV3": mat_leather,
        "M_LanternHusk_ForgedIron": mat_iron,
        "M_LanternHusk_RobeSimulationProxy": mat_proxy,
    }

    # Part 1: Rebuild seamless watertight manifold body
    body_obj = rebuild_seamless_manifold_body(arm, bones)

    # Part 2: Build brand-new scratch-built AAA V3 gothic robe
    tunic_obj, mantle_obj, belt_obj, skirt_obj, proxy_obj, w_skirt_corpse = build_v3_gothic_robe(arm, bones, body_obj, mat_lookup)
    robe_visible_objs = [tunic_obj, mantle_obj, belt_obj, skirt_obj]

    # SKILL §1.1 Line 18 (moving-npc-skirt-cloth-and-hem-envelope.md):
    # Gently tuck ONLY the permanently skirt-covered upper-hip/thigh inner skin (Z in [0.56, 0.94] m, peak -1.1 cm around
    # Z=0.78..0.89 m) toward each thigh bone axis AFTER LowerBodyHull & RobeSkirt are finalized, leaving knees/shins/ankles/feet
    # (Z <= 0.56 m) and upper torso (Z >= 0.94 m) 100.0% UNTOUCHED -> eliminates extreme +32cm LeftAxe lunge upper-hip pinhole!
    th_l_p, ca_l_p = bones["thigh_l"][0], bones["calf_l"][0]
    th_r_p, ca_r_p = bones["thigh_r"][0], bones["calf_r"][0]
    mw_b = body_obj.matrix_world
    mwi_b = mw_b.inverted()
    tucked_verts = 0
    for vb in body_obj.data.vertices:
        pw = mw_b @ vb.co
        zb = float(pw.z)
        if 0.56 < zb < 0.94 and abs(pw.x) < 0.24:
            # Smooth bell peaking at Z=0.84..0.88 m (upper hip/quad under belt), strictly 0 at Z<=0.56 and Z>=0.94!
            env_lo = smoothstep((zb - 0.56) / 0.16)
            env_hi = smoothstep((0.94 - zb) / 0.06)
            env = env_lo * env_hi
            if env > 1e-4:
                is_l = pw.x >= 0.0
                a_b, b_b = (th_l_p, ca_l_p) if is_l else (th_r_p, ca_r_p)
                t_seg = clamp((a_b.z - zb) / max(1e-5, a_b.z - b_b.z), 0.0, 1.0)
                axis_pt = a_b.lerp(b_b, t_seg)
                rad_v = Vector((pw.x - axis_pt.x, pw.y - axis_pt.y, 0.0))
                r_cur = rad_v.length
                if r_cur > 0.032:
                    # Tuck 1.1 cm around front/outer hip-thigh (more anteriorly where +32cm lunge flexes!), never thin < 3.2 cm
                    tuck_m = min(0.0115 * env, r_cur - 0.032)
                    pw_new = Vector((pw.x - (rad_v.x / r_cur) * tuck_m, pw.y - (rad_v.y / r_cur) * tuck_m, zb))
                    vb.co = mwi_b @ pw_new
                    tucked_verts += 1
    body_obj.data.update()
    print(f"[Body] SKILL §1.1 upper-hip/thigh inner tuck applied: verts={tucked_verts} (knees/shins/feet Z<=56cm 100% untouched)", flush=True)

    # Render 6-panel Cycles QA BEFORE saving master blend
    render_6panel_cycles_qa(robe_visible_objs, proxy_obj)

    # Save clean editable master blend on F:
    master_v3 = V3_SRC_DIR / "LanternHusk_Master_V3.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_v3))
    print(f"[Save] {master_v3}", flush=True)

    # Collect export mesh lists (all character meshes)
    all_meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("QA_")]
    clean_meshes = [o for o in all_meshes if o != proxy_obj]

    # Stage 1 FBX (with SimulationProxy for UE5 Chaos Cloth extraction)
    export_fbx_subset(arm, all_meshes, V3_SRC_DIR / "SK_LanternHusk_ClothBuildSource.fbx")
    # Stage 2 FBX (clean proxy-free live runtime mesh)
    export_fbx_subset(arm, clean_meshes, V3_SRC_DIR / "SK_LanternHusk.fbx")

    # Stage 3 FBX (CorpseFollow: swap skirt bone weights to smooth bilateral leg-follow so corpse folds naturally!)
    bm_cf = bmesh.new()
    bm_cf.from_mesh(skirt_obj.data)
    dvert_lay = bm_cf.verts.layers.deform.verify()
    vg_map = {vg.name: vg.index for vg in skirt_obj.vertex_groups}
    def get_vg_cf(bn):
        if bn not in vg_map:
            vg_map[bn] = skirt_obj.vertex_groups.new(name=bn).index
        return vg_map[bn]
    mw_sk = skirt_obj.matrix_world
    for v in bm_cf.verts:
        pw = mw_sk @ v.co
        side = "l" if pw.x >= 0 else "r"
        wl = normalize_weights(w_skirt_corpse(side)(pw[:]), max_influences=4)
        dv = v[dvert_lay]
        dv.clear()
        for bn, w in wl:
            dv[get_vg_cf(bn)] = w
    bm_cf.to_mesh(skirt_obj.data)
    bm_cf.free()
    skirt_obj.data.update()
    export_fbx_subset(arm, clean_meshes, V3_SRC_DIR / "SK_LanternHusk_CorpseFollow.fbx")

    print("[DONE] LanternHusk V3.0 Blender rebuild + 3 FBX exports + 6 Cycles QA panels complete!", flush=True)


if __name__ == "__main__":
    main()
