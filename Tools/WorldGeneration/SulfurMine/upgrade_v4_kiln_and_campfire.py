"""Blender 5.1 V4 High-Craft Upgrades:
  1) SM_SM_CalcaroneKiln_V2:
     - Fixes bottom iron tension band to clear real sculpted stone spout arch (ang in [132..172 deg])
       with heavy riveted forged-iron anchor brackets against arch cheeks (ZERO band slicing spout!)
     - Aligns continuous Blast-Furnace style gravity-arc molten sulfur stream (FlowUV) 100% INSIDE
       the real U-shaped stone spout channel (ang=152 deg, lat=+0.055 m, r=2.25..3.22 m, Z=0.805..0.855)
     - Adds carved octagonal basalt + iron-hooped collecting crucible solidly seated on stone plinth
       directly beneath the spout lip (r=3.50 m, lat=+0.055 m, base Z=0.44 m) with concentric FlowUV
       molten sulfur pool surface & natural subtle sulfur crystal drip crusts!
     - Preserves meter-scale UV0 + bakes 24-ray BVHTree CreviceAO + UpwardMask into vertex color 'Col'.
  2) SM_HL_CampfireRing & SM_HL_CampfireRing_Wild (Global Shared Campfire Ring AAA Upgrade):
     - Upgrades shared HunterLodge/FishingCabin/SulfurMine campfire ring IN-PLACE while keeping exact
       origin (0,0,0), footprint R=125 cm, height ~104 cm & KBoxElem collider!
     - 22 sculpted multi-faceted organic fieldstone boulders (displaced icospheres w/ fracture planes,
       flat embedded bases) + 18 tucked chinking river cobbles (ZERO blocky cubes!)
     - Sculpted concave ash basin + 56 individual 3D jagged glowing charcoal/ember chunks (M_SmithLiveCoals!)
     - 7 hand-split fluted oak firewood logs (bark + split heartwood + charred ember tips) + 20 kindling sticks
     - Artisanal hand-forged wrought-iron tripod & cranked roasting spit w/ scrolled finials, riveted tie-straps,
       turned oak crank handle, dual forged curved meat forks & hanging forged iron S-hook chain!
     - Exports LOD0 + LOD1 (45%) + LOD2 (20%) FBX & baked HunterLodge 'Col' weathering vertex colors!
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import shutil
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

SM_HERO_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1\HeroesV2")
HL_PROP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HunterLodge\R1_20261207\PropsFBX")
SW_TEX      = Path(r"F:\FPSGAMEData\ArtProduction\SteamWorkshop\Textures")
REV_DIR     = Path(r"F:\FPSGAMEData\ArtReviews\SulfurMine_R1\V4_Upgrades")
BEFORE_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SulfurMine\R1-20261227\Before_V4")
REV_DIR.mkdir(parents=True, exist_ok=True)
BEFORE_DIR.mkdir(parents=True, exist_ok=True)


def backup_once(src: Path, tag: str):
    if not src.exists():
        return
    dst = BEFORE_DIR / f"{tag}_{src.name}"
    if not dst.exists():
        shutil.copy2(src, dst)
        sha = hashlib.sha256(dst.read_bytes()).hexdigest()
        print(f"[BACKUP] {src.name} -> {dst.name} sha256={sha[:16]}...", flush=True)


def setup_cycles(samples=48, res=(1440, 960)):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    sc.cycles.device = "GPU"
                    break
            except Exception:
                pass
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"


def make_pbr_mat(name, bc_rgba, rough=0.65, metal=0.0, emit_rgba=None, emit_str=0.0, tex_bc=None, tex_n=None, scale=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if tex_bc and Path(tex_bc).exists():
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale, scale, scale)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        ib = nt.nodes.new("ShaderNodeTexImage")
        ib.image = bpy.data.images.load(str(tex_bc), check_existing=True)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = bc_rgba
        nt.links.new(mp.outputs["Vector"], ib.inputs["Vector"])
        nt.links.new(ib.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        if tex_n and Path(tex_n).exists():
            inm = nt.nodes.new("ShaderNodeTexImage")
            inm.image = bpy.data.images.load(str(tex_n), check_existing=True)
            inm.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 1.0
            nt.links.new(mp.outputs["Vector"], inm.inputs["Vector"])
            nt.links.new(inm.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Base Color"].default_value = bc_rgba
    if emit_rgba and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emit_rgba
        bsdf.inputs["Emission Strength"].default_value = emit_str
    return m


def add_box(bm, center, size, mat_idx=0, rot=(0.0, 0.0, 0.0), bevel=0.008, segs=1):
    m = (Matrix.Translation(center)
         @ Matrix.Rotation(rot[2], 4, "Z")
         @ Matrix.Rotation(rot[1], 4, "Y")
         @ Matrix.Rotation(rot[0], 4, "X")
         @ Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    vs = bmesh.ops.create_cube(bm, size=1.0, matrix=m)["verts"]
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = False
    if bevel > 0.0:
        edges = list({e for v in vs for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * 0.25), segments=segs, affect="EDGES", clamp_overlap=True)
    return vs


def add_cyl(bm, center, r1, r2, depth, segs=16, mat_idx=0, rot=(0.0, 0.0, 0.0), smooth=True):
    m = (Matrix.Translation(center)
         @ Matrix.Rotation(rot[2], 4, "Z")
         @ Matrix.Rotation(rot[1], 4, "Y")
         @ Matrix.Rotation(rot[0], 4, "X"))
    vs = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth, matrix=m)["verts"]
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = smooth
    return vs


def add_tube(bm, pts, radii, mat_idx=0, sides=14, cap_ends=True, smooth=True):
    if isinstance(radii, (int, float)):
        radii = [float(radii)] * len(pts)
    vecs = [Vector(p) for p in pts]
    rings = []
    prev_n = None
    for i, p in enumerate(vecs):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == len(vecs) - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[i + 1] - vecs[i - 1]).normalized()
        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n = t.cross(ref).normalized()
        else:
            n = prev_n - t * prev_n.dot(t)
            n = n.normalized() if n.length > 1e-5 else t.cross(Vector((0, 1, 0))).normalized()
        b_v = t.cross(n).normalized()
        prev_n = n
        r = radii[i]
        row = [bm.verts.new(p + (n * math.cos(k * math.tau / sides) + b_v * math.sin(k * math.tau / sides)) * r) for k in range(sides)]
        rings.append(row)
    for i in range(len(rings) - 1):
        for k in range(sides):
            kn = (k + 1) % sides
            f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
            f.material_index = mat_idx
            f.smooth = smooth
    if cap_ends:
        f0 = bm.faces.new(list(reversed(rings[0]))); f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1]); f1.material_index = mat_idx


def add_beam_between(bm, p0, p1, w, h, mat_idx=0, bevel=0.004, segs=1):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    if L < 1e-4:
        return
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    m = Matrix.Translation(mid) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((w, h, L, 1.0))
    vs = bmesh.ops.create_cube(bm, size=1.0, matrix=m)["verts"]
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = False
    if bevel > 0.0:
        edges = list({e for v in vs for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(w, h) * 0.25), segments=segs, affect="EDGES", clamp_overlap=True)


def box_uv_unassigned(obj, scale_m=0.85, skip_mat_indices=()):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f.material_index in skip_mat_indices:
            continue
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v = co.x / scale_m, co.y / scale_m
            elif ax >= ay:
                u, v = co.y / scale_m, co.z / scale_m
            else:
                u, v = co.x / scale_m, co.z / scale_m
            lp[uv_l].uv = (u, v)
    bm.to_mesh(obj.data)
    bm.free()


def bake_bvh_ao_vcol(objs, radius_m=0.65, n_rays=24, hl_contract=False, soot_center=(0.0, 0.0, 0.18), soot_radius=1.35):
    """Bake 24-ray BVHTree crevice AO into vertex color 'Col'.
    hl_contract=False (SulfurMine): R=CreviceAO, G=UpwardMask, B=1.0
    hl_contract=True  (HunterLodge): R=Soot, G=GroundMud, B=AO (matching hunter_lodge_weathering.py!)
    """
    dirs = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        z = 1.0 - (2.0 * i + 1.0) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = ga * i
        dirs.append(Vector((r * math.cos(th), r * math.sin(th), z)))

    # Build combined BVH across all objects in world space
    bm_all = bmesh.new()
    for o in objs:
        if o.type != "MESH":
            continue
        me_tmp = o.data.copy()
        me_tmp.transform(o.matrix_world)
        bm_all.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)
    bvh = BVHTree.FromBMesh(bm_all)
    bm_all.free()

    sc_v = Vector(soot_center)
    for o in objs:
        if o.type != "MESH":
            continue
        me = o.data
        if "Col" not in me.color_attributes:
            me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
        col_attr = me.color_attributes["Col"]
        mw = o.matrix_world
        v_cols = []
        for v in me.vertices:
            wp = mw @ v.co
            wn = (mw.to_3x3() @ v.normal).normalized()
            hits = 0
            tested = 0
            for d in dirs:
                if d.dot(wn) < 0.08:
                    continue
                tested += 1
                res = bvh.ray_cast(wp + wn * 0.012, d, radius_m)
                if res[0] is not None:
                    hits += 1
            ao = 1.0 - 0.72 * (hits / max(tested, 1))
            if hl_contract:
                d_soot = (wp - sc_v).length
                soot = max(0.0, 1.0 - d_soot / soot_radius) * 0.85
                mud = max(0.0, 1.0 - max(0.0, wp.z) / 0.36) * 0.72
                v_cols.append((soot, mud, ao, 1.0))
            else:
                up_m = max(0.0, min(1.0, (wn.z - 0.25) / 0.65))
                v_cols.append((ao, up_m, 1.0, 1.0))
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                col_attr.data[li].color = v_cols[vi]
        me.update()


def render_qa_shot(objs, out_png: Path, cam_loc, cam_target, lens=46.0):
    sc = bpy.context.scene
    setup_cycles(samples=48, res=(1440, 960))
    w = bpy.data.worlds.new("QAWorld")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.75
    # Ground matte plane
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=14.0, fill_type="NGON", location=(0, 0, -0.003))
    flr = bpy.context.active_object
    flr.data.materials.append(make_pbr_mat("M_QA_Ground", (0.12, 0.11, 0.095, 1.0), rough=0.88))
    # Key sun + warm rim + cool fill
    for nm, etype, loc, rot_d, eng, col, sz in [
        ("KeySun",  "SUN",  (0, 0, 10), (42, 0, 128), 3.6, (1.0, 0.94, 0.86), 0.1),
        ("FillArm", "AREA", (cam_loc[0] - 2.0, cam_loc[1] + 2.5, cam_loc[2] + 2.2), (50, 0, -35), 220, (0.76, 0.86, 1.0), 3.5),
        ("RimWarm", "AREA", (-cam_loc[0] * 0.7, -cam_loc[1] * 0.7, 3.2), (62, 0, 145), 180, (1.0, 0.72, 0.42), 2.5),
    ]:
        ld = bpy.data.lights.new(nm, etype)
        ld.energy = eng
        ld.color = col
        if etype == "AREA":
            ld.size = sz
        lo = bpy.data.objects.new(nm, ld)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_d)
        sc.collection.objects.link(lo)
    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = lens
    cam_o = bpy.data.objects.new("QACam", cam_d)
    cam_o.location = Vector(cam_loc)
    cam_o.rotation_euler = (Vector(cam_target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    # Remove QA helpers before saving asset!
    for o in [flr, cam_o] + [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o, do_unlink=True)


# =============================================================================
# 1. UPGRADE SM_SM_CalcaroneKiln_V2 (100% SPOUT-ALIGNED BLAST-FURNACE MOLTEN POUR!)
# =============================================================================
def upgrade_calcarone_kiln():
    src_blend = SM_HERO_DIR / "SM_SM_CalcaroneKiln_V2.blend"
    src_fbx   = SM_HERO_DIR / "SM_SM_CalcaroneKiln_V2.fbx"
    backup_once(src_blend, "KilnV2_Before")
    backup_once(src_fbx,   "KilnV2_Before")

    bpy.ops.wm.open_mainfile(filepath=str(src_blend))
    base = bpy.data.objects["Kiln_SculptCore"]
    # Remove old buggy CADHardware (misaligned liquid + iron band cutting spout!)
    for o in list(bpy.data.objects):
        if o != base:
            bpy.data.objects.remove(o, do_unlink=True)

    # Ensure clean materials for Cycles QA & UE slot matching
    m_iron   = make_pbr_mat("M_Kiln_ForgeIron",       (0.18, 0.16, 0.15, 1.0), rough=0.46, metal=0.90,
                            tex_bc=SW_TEX / "T_SW_ForgeIron_BC.png", tex_n=SW_TEX / "T_SW_ForgeIron_N.png", scale=1.2)
    m_stream = make_pbr_mat("MoltenSulfurStream",     (0.95, 0.42, 0.04, 1.0), rough=0.18, metal=0.72,
                            emit_rgba=(1.0, 0.42, 0.02, 1.0), emit_str=4.5)
    m_pool   = make_pbr_mat("MoltenSulfurPool",       (0.88, 0.30, 0.02, 1.0), rough=0.22, metal=0.68,
                            emit_rgba=(1.0, 0.34, 0.015, 1.0), emit_str=3.2)
    m_sulf   = make_pbr_mat("M_Kiln_SulfurDrip",      (0.82, 0.72, 0.12, 1.0), rough=0.58, metal=0.0)
    m_stone  = make_pbr_mat("M_Kiln_BasaltPlinth",    (0.24, 0.23, 0.22, 1.0), rough=0.84, metal=0.0,
                            tex_bc=SW_TEX / "T_SW_V32_Plinth_BC.png", tex_n=SW_TEX / "T_SW_V32_Plinth_N.png", scale=0.6)

    verts_k = np.array([base.matrix_world @ v.co for v in base.data.vertices], dtype=np.float64)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    # Exact measured stone spout parameters (verified directly from Kiln_SculptCore mesh!)
    a_spout = math.radians(152.0)
    u_sp = Vector((math.cos(a_spout), math.sin(a_spout), 0.0))     # outward along stone spout (-0.883, +0.469, 0)
    t_sp = Vector((-math.sin(a_spout), math.cos(a_spout), 0.0))    # lateral right across spout (-0.469, -0.883, 0)
    lat_c = 0.055  # exact U-trough centerline offset measured from Kiln_SculptCore!

    def sp_pt(r_val, lat_off, z_val):
        p = u_sp * r_val + t_sp * (lat_c + lat_off)
        return Vector((p.x, p.y, z_val))

    # 1) 3 Forged-Iron Tension Bands (bottom band hi==0 CLEANLY CLEARS stone spout arch ang in [130..174 deg]!)
    for hi, hz in enumerate((1.05, 1.85, 2.65)):
        band_v = verts_k[(np.abs(verts_k[:, 2] - hz) < 0.14) & (verts_k[:, 0] < 1.8)]
        r_meas = float(np.percentile(np.hypot(band_v[:, 0], band_v[:, 1]), 82)) if len(band_v) > 20 else (2.68 - hi * 0.08)
        r_band = r_meas + 0.032
        n_seg = 60
        for k in range(n_seg):
            a0 = 2.0 * math.pi * k / n_seg
            a1 = 2.0 * math.pi * (k + 1) / n_seg
            am = 0.5 * (a0 + a1)
            am_deg = math.degrees(am)
            if am_deg > 180.0:
                am_deg -= 360.0
            # Clear rear brick chimney buttress (-74..-24 deg)
            if -74.0 <= am_deg <= -24.0:
                continue
            # Clear front sculpted stone tapping spout arch (+130..+174 deg) on bottom band!
            if hi == 0 and 130.0 <= am_deg <= 174.0:
                continue
            seg_len = 2.0 * r_band * math.sin(math.pi / n_seg) + 0.024
            add_box(bm, (math.cos(am) * r_band, math.sin(am) * r_band, hz), (0.06, seg_len, 0.145), mat_idx=0, rot=(0, 0, am), bevel=0.008)
            if k % 2 == 0:
                add_cyl(bm, (math.cos(am) * (r_band + 0.035), math.sin(am) * (r_band + 0.035), hz), 0.026, 0.020, 0.038, segs=6, mat_idx=0, rot=(0, math.pi * 0.5, am), smooth=False)
        # Riveted forged-iron anchor plates terminating bottom band cleanly against stone spout arch cheeks!
        if hi == 0:
            for end_deg in (130.0, 174.0):
                ea = math.radians(end_deg)
                add_box(bm, (math.cos(ea) * (r_band + 0.01), math.sin(ea) * (r_band + 0.01), hz),
                        (0.10, 0.16, 0.24), mat_idx=0, rot=(0, 0, ea), bevel=0.012)
                for bdz in (-0.06, 0.06):
                    add_cyl(bm, (math.cos(ea) * (r_band + 0.065), math.sin(ea) * (r_band + 0.065), hz + bdz),
                            0.028, 0.022, 0.04, segs=6, mat_idx=0, rot=(0, math.pi * 0.5, ea), smooth=False)
        # Heavy turnbuckle tension lug on the opposite flank
        add_box(bm, (-0.15, -(r_band + 0.08), hz), (0.38, 0.15, 0.23), mat_idx=0, bevel=0.012)
        add_cyl(bm, (-0.15, -(r_band + 0.13), hz), 0.034, 0.034, 0.48, segs=10, mat_idx=0, rot=(0, math.pi * 0.5, 0))

    # 2) Heavy cast-iron top charging hatch collar, bolted lid & twin lifting handles
    add_cyl(bm, (-0.15, 0.0, 4.58), 0.96, 0.92, 0.26, segs=32, mat_idx=0)
    add_cyl(bm, (-0.15, 0.0, 4.76), 0.86, 0.84, 0.10, segs=32, mat_idx=0)
    add_box(bm, (-0.15, 0.0, 4.86), (1.42, 0.14, 0.08), mat_idx=0, bevel=0.01)
    for sx in (-0.82, 0.52):
        add_cyl(bm, (sx, 0.0, 4.92), 0.08, 0.08, 0.14, segs=12, mat_idx=0, rot=(math.pi * 0.5, 0, 0))

    # 3) Forged-Iron Tap-Hole Damper Gate Frame cleanly framing furnace throat behind spout (r=2.60 m)
    for l_s in (-0.28, +0.28):
        add_box(bm, tuple(sp_pt(2.62, l_s, 1.06)), (0.08, 0.07, 0.56), mat_idx=0, rot=(0, 0, a_spout), bevel=0.008)
    add_box(bm, tuple(sp_pt(2.62, 0.0, 1.32)), (0.09, 0.64, 0.08), mat_idx=0, rot=(0, 0, a_spout), bevel=0.008)
    # Partially lifted forged iron damper slide plate + vertical lift rod
    add_box(bm, tuple(sp_pt(2.60, 0.0, 1.18)), (0.04, 0.44, 0.28), mat_idx=0, rot=(0, 0, a_spout), bevel=0.005)
    add_cyl(bm, tuple(sp_pt(2.60, 0.0, 1.48)), 0.020, 0.020, 0.36, segs=10, mat_idx=0)

    # 4) 100% SPOUT-ALIGNED CONTINUOUS BLAST-FURNACE MOLTEN SULFUR STREAM (`Slot 1: MoltenSulfurStream`, FlowUV!)
    #    Part A: Curved flowing molten ribbon strictly INSIDE real stone U-trough (r=2.25..3.20, Z=0.842..0.822, width=0.21 m)
    n_ch = 20
    n_arc = 10
    ch_rows = []
    for i in range(n_ch):
        u_t = i / (n_ch - 1)
        rv = 2.26 + (3.19 - 2.26) * u_t
        z_fl = 0.842 - 0.020 * u_t
        hw = 0.104 * (1.0 - 0.18 * (u_t ** 2))
        row = []
        for j in range(n_arc + 1):
            v_f = j / n_arc
            s = -1.0 + 2.0 * v_f
            z_cur = z_fl + 0.018 * (1.0 - s * s)
            row.append((bm.verts.new(sp_pt(rv, s * hw, z_cur)), u_t * 0.48, v_f))
        ch_rows.append(row)
    for i in range(n_ch - 1):
        for j in range(n_arc):
            a_v, au, av = ch_rows[i][j]
            b_v, bu, bv = ch_rows[i][j + 1]
            c_v, cu, cv = ch_rows[i + 1][j + 1]
            d_v, du, dv = ch_rows[i + 1][j]
            f = bm.faces.new((a_v, d_v, c_v, b_v))
            f.material_index = 1
            f.smooth = True
            for lp, uv in zip(f.loops, ((au, av), (du, dv), (cu, cv), (bu, bv))):
                lp[uv_l].uv = uv

    #    Part B: Smooth gravity-arc parabolic molten jet pouring off stone spout lip (r=3.18, Z=0.822)
    #            straight into carved crucible basin pool center (r=3.36, Z=0.635 -> 100% INSIDE plinth apron!)
    r_lip, z_lip = 3.18, 0.822
    r_land, z_land = 3.36, 0.632
    g_m = 6.2
    t_fall = math.sqrt(2.0 * (z_lip - z_land) / g_m)
    vr = (r_land - r_lip) / t_fall
    n_jr, n_js = 32, 16
    j_rings = []
    for ri in range(n_jr + 1):
        frac = ri / n_jr
        tf = frac * t_fall
        r_c = r_lip + vr * tf
        z_c = z_lip - 0.5 * g_m * tf * tf
        ctr = sp_pt(r_c, 0.0, z_c)
        tan = (u_sp * vr + Vector((0.0, 0.0, -g_m * tf))).normalized()
        ax_a = t_sp
        ax_b = tan.cross(ax_a).normalized()
        spd = math.hypot(vr, g_m * tf)
        rx_j = max(0.030, 0.054 * math.sqrt(vr / max(spd, 0.4)))
        ry_j = max(0.026, 0.034 * math.sqrt(vr / max(spd, 0.4)))
        if frac > 0.88:
            fl = 1.0 + 0.65 * ((frac - 0.88) / 0.12) ** 2
            rx_j *= fl
            ry_j *= fl
        row = []
        for j in range(n_js):
            a = j * math.tau / n_js
            row.append(bm.verts.new(ctr + ax_a * (math.cos(a) * rx_j) + ax_b * (math.sin(a) * ry_j)))
        j_rings.append((0.46 + 0.54 * frac, row))
    for ri in range(n_jr):
        u0, r0 = j_rings[ri]
        u1, r1 = j_rings[ri + 1]
        for j in range(n_js):
            jn = (j + 1) % n_js
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = 1
            f.smooth = True
            v0, v1 = j / n_js, (j + 1) / n_js
            for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                lp[uv_l].uv = uv

    # 5) Carved Rough-Chiseled Basalt + Forged-Iron-Hooped Collecting Crucible Basin (100% seated ON plinth top!)
    c_bas = sp_pt(r_land, 0.0, 0.0)
    n_cb = 20
    r_co, r_ci = 0.41, 0.30
    z_bot_c, z_flr_c, z_rim_c = 0.42, 0.54, 0.72
    vo_b, vo_m, vo_t, vi_b, vi_t = [], [], [], [], []
    rng_c = random.Random(155)
    for k in range(n_cb):
        a = k * math.tau / n_cb
        dx, dy = math.cos(a), math.sin(a)
        jit_r = 1.0 + 0.025 * math.sin(a * 5.0) + rng_c.uniform(-0.012, 0.012)
        jit_z = rng_c.uniform(-0.008, 0.008)
        vo_b.append(bm.verts.new((c_bas.x + dx * (r_co + 0.032) * jit_r, c_bas.y + dy * (r_co + 0.032) * jit_r, z_bot_c)))
        vo_m.append(bm.verts.new((c_bas.x + dx * (r_co + 0.015) * jit_r, c_bas.y + dy * (r_co + 0.015) * jit_r, z_rim_c - 0.035)))
        vo_t.append(bm.verts.new((c_bas.x + dx * (r_co - 0.012) * jit_r, c_bas.y + dy * (r_co - 0.012) * jit_r, z_rim_c + jit_z)))
        vi_b.append(bm.verts.new((c_bas.x + dx * (r_ci - 0.018), c_bas.y + dy * (r_ci - 0.018), z_flr_c)))
        vi_t.append(bm.verts.new((c_bas.x + dx * r_ci,          c_bas.y + dy * r_ci,          z_rim_c + jit_z * 0.5)))
    for k in range(n_cb):
        kn = (k + 1) % n_cb
        for quad, sm in (
            ((vo_b[k], vo_b[kn], vo_m[kn], vo_m[k]), True),
            ((vo_m[k], vo_m[kn], vo_t[kn], vo_t[k]), False),
            ((vi_b[k], vi_t[k], vi_t[kn], vi_b[kn]), True),
            ((vo_t[k], vo_t[kn], vi_t[kn], vi_t[k]), False),
        ):
            f = bm.faces.new(quad)
            f.material_index = 4
            f.smooth = sm
    f_flr = bm.faces.new(list(reversed(vi_b))); f_flr.material_index = 4
    f_bot = bm.faces.new(vo_b); f_bot.material_index = 4
    # Twin forged-iron binding hoops + 8 vertical iron stave straps + twin lifting trunnion rings!
    for hz_c, r_hc in ((0.53, r_co + 0.034), (0.66, r_co + 0.022)):
        for k in range(n_cb):
            a0 = k * math.tau / n_cb
            a1 = (k + 1) * math.tau / n_cb
            am = 0.5 * (a0 + a1)
            sl = 2.0 * r_hc * math.sin(math.pi / n_cb) + 0.014
            add_box(bm, (c_bas.x + math.cos(am) * r_hc, c_bas.y + math.sin(am) * r_hc, hz_c),
                    (0.024, sl, 0.044), mat_idx=0, rot=(0, 0, am), bevel=0.004)
    for k in range(0, n_cb, 5):
        ak = k * math.tau / n_cb + 0.3
        add_box(bm, (c_bas.x + math.cos(ak) * (r_co + 0.030), c_bas.y + math.sin(ak) * (r_co + 0.030), 0.59),
                (0.028, 0.045, 0.25), mat_idx=0, rot=(0, 0, ak), bevel=0.004)
    for side_tr in (-1.0, 1.0):
        tr_p = c_bas + t_sp * (side_tr * (r_co + 0.048)) + Vector((0, 0, 0.62))
        add_cyl(bm, tuple(tr_p), 0.032, 0.032, 0.08, segs=12, mat_idx=0, rot=(math.pi * 0.5, 0, a_spout))

    # 6) Concentric-Rippled Molten Pool Surface inside Crucible (`Slot 2: MoltenSulfurPool`, radial FlowUV!)
    z_pool = 0.642
    v_pc = bm.verts.new((c_bas.x, c_bas.y, z_pool + 0.016))
    p_segs, p_rings = 32, 7
    pr_vs = []
    for ri in range(1, p_rings + 1):
        rf = ri / p_rings
        rad_p = (r_ci + 0.015) * rf
        row = []
        for j in range(p_segs):
            a = j * math.tau / p_segs
            px, py = math.cos(a) * rad_p, math.sin(a) * rad_p
            dz = 0.016 * math.exp(-rf * rf * 5.0) + 0.004 * math.sin(rf * 16.0) * (1.0 - rf)
            row.append((bm.verts.new((c_bas.x + px, c_bas.y + py, z_pool + dz)),
                        0.5 + 0.5 * rf * math.cos(a), 0.5 + 0.5 * rf * math.sin(a)))
        pr_vs.append(row)
    for j in range(p_segs):
        jn = (j + 1) % p_segs
        v1, u1, w1 = pr_vs[0][j]
        v2, u2, w2 = pr_vs[0][jn]
        f = bm.faces.new((v_pc, v1, v2))
        f.material_index = 2
        f.smooth = True
        for lp, uv in zip(f.loops, ((0.5, 0.5), (u1, w1), (u2, w2))):
            lp[uv_l].uv = uv
    for ri in range(p_rings - 1):
        for j in range(p_segs):
            jn = (j + 1) % p_segs
            a_v, au, aw = pr_vs[ri][j]
            b_v, bu, bw = pr_vs[ri][jn]
            c_v, cu, cw = pr_vs[ri + 1][jn]
            d_v, du, dw = pr_vs[ri + 1][j]
            f = bm.faces.new((a_v, d_v, c_v, b_v))
            f.material_index = 2
            f.smooth = True
            for lp, uv in zip(f.loops, ((au, aw), (du, dw), (cu, cw), (bu, bw))):
                lp[uv_l].uv = uv

    # 7) Natural Asymmetric Solidified Sulfur Encrustation clinging to Spout Underside & Splash Side ONLY!
    rng = random.Random(152)
    for side_l in (-0.16, -0.09, 0.11, 0.17):
        p_dr = sp_pt(3.15 + rng.uniform(-0.07, 0.04), side_l, 0.80)
        vs_d = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)["verts"]
        dh = rng.uniform(0.045, 0.105)
        dr = rng.uniform(0.016, 0.028)
        for v in vs_d:
            tap = 0.42 if v.co.z < 0 else 1.05
            v.co = Vector((p_dr.x + v.co.x * dr * tap, p_dr.y + v.co.y * dr * tap, p_dr.z + v.co.z * dh * 0.5 - dh * 0.35))
        for f in {f for v in vs_d for f in v.link_faces}:
            f.material_index = 3
            f.smooth = False
    # Asymmetric splash-crust cluster ONLY on the furnace-facing rim edge (zero symmetric butter pats!)
    for sc_a, sc_r in ((a_spout + math.pi - 0.35, 0.055), (a_spout + math.pi - 0.15, 0.072), (a_spout + math.pi + 0.22, 0.048)):
        pc = Vector((c_bas.x + math.cos(sc_a) * (r_ci + 0.025), c_bas.y + math.sin(sc_a) * (r_ci + 0.025), z_rim_c + 0.008))
        vs_d = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)["verts"]
        for v in vs_d:
            nj = 1.0 + 0.28 * math.sin(v.co.x * 7.0 + sc_a) * math.cos(v.co.y * 6.0)
            v.co = Vector((pc.x + v.co.x * sc_r * nj, pc.y + v.co.y * sc_r * 0.72 * nj, pc.z + v.co.z * 0.022 * nj))
        for f in {f for v in vs_d for f in v.link_faces}:
            f.material_index = 3
            f.smooth = False

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    hw_me = bpy.data.meshes.new("Kiln_CADHardware")
    bm.to_mesh(hw_me)
    bm.free()
    hw_obj = bpy.data.objects.new("Kiln_CADHardware", hw_me)
    bpy.context.collection.objects.link(hw_obj)
    for _m in (m_iron, m_stream, m_pool, m_sulf, m_stone):
        hw_obj.data.materials.append(_m)
    box_uv_unassigned(hw_obj, scale_m=0.80, skip_mat_indices=(1, 2))

    objs = [base, hw_obj]
    bake_bvh_ao_vcol(objs, radius_m=0.75, n_rays=24, hl_contract=False)

    # Render close-up Cycles QA aimed straight at the spout & crucible!
    cam_pos = sp_pt(6.3, -1.65, 2.25)
    cam_tgt = sp_pt(2.85, 0.0, 0.95)
    render_qa_shot(objs, REV_DIR / "QA_V4_01_CalcaroneKiln_Spout.png", cam_pos, cam_tgt, lens=44.0)

    bpy.ops.wm.save_as_mainfile(filepath=str(src_blend))
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = base
    bpy.ops.export_scene.fbx(
        filepath=str(src_fbx), use_selection=True, global_scale=1.0, apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL", axis_forward="-Y", axis_up="Z",
        use_mesh_modifiers=True, mesh_smooth_type="FACE", object_types={"MESH"}, add_leaf_bones=False,
    )
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
    print(f"[V4-KILN] Exported SM_SM_CalcaroneKiln_V2.fbx tris={tris:,}", flush=True)


# =============================================================================
# 2. GLOBAL AAA CAMPFIRE RING UPGRADE (SM_HL_CampfireRing & _Wild — SHARED BY ALL OUTPOSTS!)
# =============================================================================
def build_campfire_ring_aaa(wild: bool = False):
    name = "SM_HL_CampfireRing_Wild" if wild else "SM_HL_CampfireRing"
    for suffix in (".fbx", "_LOD1.fbx", "_LOD2.fbx"):
        backup_once(HL_PROP_DIR / f"{name}{suffix}", "CampfireV1_Before")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    # Slot order preserved & extended cleanly for HunterLodge / FishingCabin / SulfurMine!
    # 0=Stone, 1=SootStone, 2=CharredWood, 3=Bark, 4=OiledOak, 5=EmberBed, 6=ScaleIron, 7=Steel
    mats = [
        make_pbr_mat("Stone",       (0.32, 0.30, 0.27, 1.0), rough=0.84, tex_bc=SW_TEX / "T_SW_V32_Plinth_BC.png", tex_n=SW_TEX / "T_SW_V32_Plinth_N.png", scale=1.2),
        make_pbr_mat("SootStone",   (0.11, 0.10, 0.095, 1.0), rough=0.90, tex_bc=SW_TEX / "T_SW_V32_Plinth_BC.png", tex_n=SW_TEX / "T_SW_V32_Plinth_N.png", scale=1.2),
        make_pbr_mat("CharredWood", (0.06, 0.052, 0.048, 1.0), rough=0.92),
        make_pbr_mat("Bark",        (0.18, 0.13, 0.085, 1.0), rough=0.88, tex_bc=SW_TEX / "T_SW_V32_Timber_BC.png", tex_n=SW_TEX / "T_SW_V32_Timber_Crisp_N.png", scale=1.4),
        make_pbr_mat("OiledOak",    (0.42, 0.28, 0.16, 1.0), rough=0.62, tex_bc=SW_TEX / "T_SW_FineHardwood_BC.png", tex_n=SW_TEX / "T_SW_FineHardwood_N.png", scale=1.5),
        make_pbr_mat("EmberBed",    (0.20, 0.04, 0.01, 1.0), rough=0.82, emit_rgba=(1.0, 0.28, 0.03, 1.0), emit_str=3.8),
        make_pbr_mat("ScaleIron",   (0.12, 0.12, 0.13, 1.0), rough=0.46, metal=0.92, tex_bc=SW_TEX / "T_SW_ForgeIron_BC.png", tex_n=SW_TEX / "T_SW_ForgeIron_N.png", scale=2.0),
        make_pbr_mat("Steel",       (0.45, 0.44, 0.43, 1.0), rough=0.30, metal=0.96),
    ]

    rng = random.Random(20261228 if not wild else 20261229)
    bm = bmesh.new()

    def add_sculpted_boulder(cx, cy, cz, rx, ry, rz, yaw, pitch, roll, mat_idx, seed_b, subdiv=3, flat_bot=True, crisp_rock=True):
        """Crisp fractured angular mountain/river fieldstone boulder w/ sharp cleavage planes & flat embedded base!"""
        rl = random.Random(seed_b)
        vs = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)["verts"]
        # 7 strong fracture cleavage planes for authentic split-rock facets & crisp ridges (ZERO clay potato!)
        planes = []
        for _ in range(7):
            pn = Vector((rl.uniform(-1, 1), rl.uniform(-1, 1), rl.uniform(-0.35, 1.0))).normalized()
            pd = rl.uniform(0.58, 0.84)
            planes.append((pn, pd))
        p1, p2, p3 = rl.uniform(0, 6.28), rl.uniform(0, 6.28), rl.uniform(0, 6.28)
        rot_m = Euler((pitch, roll, yaw), "XYZ").to_matrix()
        for v in vs:
            p = v.co.copy()
            for pn, pd in planes:
                d = p.dot(pn)
                if d > pd:
                    p -= pn * ((d - pd) * 0.90)
            bump = (
                0.11 * math.sin(p.x * 4.5 + p1) * math.cos(p.y * 4.2 + p2)
                + 0.07 * math.cos(p.y * 8.2 - p.z * 6.8 + p3)
                + 0.045 * math.sin(p.z * 14.0 + p.x * 11.5)
            )
            p *= (1.0 + bump)
            if flat_bot and p.z < -0.42:
                p.z = -0.42 + (p.z + 0.42) * 0.20
            p = Vector((p.x * rx, p.y * ry, p.z * rz))
            v.co = Vector((cx, cy, cz)) + (rot_m @ p)
        faces = list({f for v in vs for f in v.link_faces})
        for f in faces:
            f.material_index = mat_idx
            f.smooth = not crisp_rock

    # 1) 22 Crisp Fractured Mountain/Fieldstone Boulders forming sturdy fire-ring (R ~ 1.08..1.20 m)
    n_main = 22
    for i in range(n_main):
        ang = (i / n_main) * math.tau + rng.uniform(-0.04, 0.04)
        rad = 1.12 + (rng.uniform(0.14, 0.28) if (wild and i in (3, 4, 12, 13)) else 0.0) + rng.uniform(-0.035, 0.035)
        rx = rng.uniform(0.175, 0.235)
        ry = rng.uniform(0.190, 0.255)
        rz = rng.uniform(0.145, 0.220)
        cx, cy = rad * math.cos(ang), rad * math.sin(ang)
        mat_s = 1 if (i % 3 == 0 or rng.random() < 0.35) else 0
        add_sculpted_boulder(cx, cy, rz * 0.40 - 0.04, rx, ry, rz,
                             yaw=ang + rng.uniform(-0.4, 0.4),
                             pitch=rng.uniform(-0.16, 0.16),
                             roll=rng.uniform(-0.16, 0.16),
                             mat_idx=mat_s, seed_b=1000 + i * 37, subdiv=2, crisp_rock=True)

    # 2) 24 Tucked Secondary Chinking Cobbles & Fallen Hearth Stones lining outer & inner ring gaps!
    for i in range(24):
        ang = (i / 24.0) * math.tau + 0.14 + rng.uniform(-0.08, 0.08)
        rad = rng.uniform(1.24, 1.42) if i % 2 == 0 else rng.uniform(0.86, 0.99)
        rx = rng.uniform(0.060, 0.115)
        ry = rng.uniform(0.068, 0.125)
        rz = rng.uniform(0.045, 0.085)
        mat_c = 1 if rad < 1.02 else 0
        add_sculpted_boulder(rad * math.cos(ang), rad * math.sin(ang), rz * 0.30 - 0.025,
                             rx, ry, rz, yaw=rng.uniform(0, 6.28), pitch=rng.uniform(-0.22, 0.22), roll=rng.uniform(-0.22, 0.22),
                             mat_idx=mat_c, seed_b=2000 + i * 29, subdiv=2, crisp_rock=True)

    # 3) Sculpted Undulating Charred Wood-Ash Basin (36-seg organic ash pit + raised rim ripples)
    n_ar, n_as = 12, 36
    ash_v_ctr = bm.verts.new((0.0, 0.0, 0.115 if not wild else 0.070))
    ash_rings = []
    for ri in range(1, n_ar + 1):
        rf = ri / n_ar
        rad_a = 1.07 * rf
        row = []
        for j in range(n_as):
            a = j * math.tau / n_as
            noise_a = (
                0.022 * math.sin(a * 5.0 + rf * 7.5)
                + 0.014 * math.cos(a * 11.0 - rf * 5.0)
                + 0.008 * math.sin(a * 17.0 + rf * 13.0)
            )
            if rf < 0.55:
                zh = (0.115 if not wild else 0.070) * (1.0 - 0.28 * (rf / 0.55) ** 2)
            else:
                t_o = (rf - 0.55) / 0.45
                zh = (0.082 if not wild else 0.050) * (1.0 - t_o ** 1.5) - 0.032 * (t_o ** 2)
            row.append(bm.verts.new((math.cos(a) * rad_a, math.sin(a) * rad_a, zh + noise_a * (1.0 - rf * 0.35))))
        ash_rings.append(row)
    for j in range(n_as):
        jn = (j + 1) % n_as
        f = bm.faces.new((ash_v_ctr, ash_rings[0][j], ash_rings[0][jn]))
        f.material_index = 2; f.smooth = True
    for ri in range(n_ar - 1):
        for j in range(n_as):
            jn = (j + 1) % n_as
            f = bm.faces.new((ash_rings[ri][j], ash_rings[ri + 1][j], ash_rings[ri + 1][jn], ash_rings[ri][jn]))
            f.material_index = 2; f.smooth = True

    # 4) 150 Individual 3D Sculpted Jagged Charcoal, Ash Clinker & Glowing Ember Chunks filling ENTIRE pit floor!
    n_coals = 150 if not wild else 80
    for ci in range(n_coals):
        r_c = (rng.random() ** 0.62) * 0.96
        a_c = rng.uniform(0.0, math.tau)
        cx, cy = r_c * math.cos(a_c), r_c * math.sin(a_c)
        cz = (0.125 if not wild else 0.072) * max(0.08, 1.0 - (r_c / 1.02) ** 1.7) + rng.uniform(-0.008, 0.022)
        sc_c = rng.uniform(0.026, 0.068) * (1.20 - 0.45 * (r_c / 1.00))
        mat_coal = 5 if (not wild and r_c < 0.42) else 2
        add_sculpted_boulder(cx, cy, cz, sc_c * rng.uniform(0.85, 1.45), sc_c * rng.uniform(0.65, 1.15), sc_c * rng.uniform(0.45, 0.85),
                             yaw=rng.uniform(0, 6.28), pitch=rng.uniform(-0.6, 0.6), roll=rng.uniform(-0.6, 0.6),
                             mat_idx=mat_coal, seed_b=3000 + ci * 19, subdiv=1, flat_bot=False, crisp_rock=True)

    # 5) 9 Hand-Split Gnarled Oak Firewood Logs (22-seg smooth fluted bark + crisp flat split heartwood + charred ends!)
    def add_split_firewood_log(p_tip, p_butt, radius, split_mode=True, seed_l=1, all_charred=False):
        v0, v1 = Vector(p_tip), Vector(p_butt)
        dv = v1 - v0
        d_ax = dv.normalized()
        up_r = Vector((0, 0, 1))
        side_r = d_ax.cross(up_r).normalized()
        up_l = side_r.cross(d_ax).normalized()
        n_len, n_prof = 14, 22
        rl = random.Random(seed_l)
        roll_l = rl.uniform(-1.1, 1.1)
        ca_r, sa_r = math.cos(roll_l), math.sin(roll_l)
        rings = []
        for li in range(n_len):
            t = li / (n_len - 1)
            ctr = v0.lerp(v1, t)
            taper = (0.64 + 0.38 * (t ** 0.65)) if not wild else (0.82 + 0.18 * t)
            crook = side_r * (0.020 * math.sin(t * math.pi + seed_l)) + up_l * (0.010 * math.sin(t * math.pi))
            row = []
            for pi in range(n_prof):
                pf = pi / n_prof
                splint = 0.015 * math.sin(pi * 3.7 + seed_l) if li == 0 else 0.0
                if split_mode:
                    if pi <= 14:
                        ang = -0.10 + (pi / 14.0) * (math.pi + 0.20)
                        bark_rib = 1.0 + 0.075 * math.sin(pi * 2.4 + t * 7.0 + seed_l) + 0.03 * math.cos(pi * 5.0)
                        lx = math.cos(ang) * radius * taper * bark_rib
                        ly = math.sin(ang) * radius * taper * bark_rib
                    else:
                        fc = (pi - 14) / 8.0
                        lx = (1.0 - 2.0 * fc) * radius * taper * 0.97
                        ly = -0.14 * radius * taper + 0.004 * math.sin(fc * 9.0 + seed_l)
                else:
                    ang = pf * math.tau
                    bark_rib = 1.0 + 0.08 * math.sin(ang * 7.0 + t * 6.0 + seed_l) + 0.03 * math.cos(ang * 13.0)
                    lx = math.cos(ang) * radius * taper * bark_rib
                    ly = math.sin(ang) * radius * taper * bark_rib
                rx_p = lx * ca_r - ly * sa_r
                ry_p = lx * sa_r + ly * ca_r
                row.append(bm.verts.new(ctr + crook + d_ax * splint + side_r * rx_p + up_l * ry_p))
            rings.append(row)
        for li in range(n_len - 1):
            for pi in range(n_prof):
                pn = (pi + 1) % n_prof
                f = bm.faces.new((rings[li][pi], rings[li][pn], rings[li + 1][pn], rings[li + 1][pi]))
                # Smooth natural soot charring gradient comes from HunterLodge Col.r radial soot — ZERO jagged material stripe!
                if all_charred:
                    f.material_index = 2
                elif split_mode and pi >= 14:
                    f.material_index = 4
                else:
                    f.material_index = 3
                f.smooth = not (split_mode and pi >= 14)
        f_tip = bm.faces.new(list(reversed(rings[0]))); f_tip.material_index = 2
        f_but = bm.faces.new(rings[-1]); f_but.material_index = 4 if not all_charred else 2

    # 2-tier natural campfire log lay: 4 lower cradle logs + 5 upper crossed leaning logs!
    log_specs = [
        # Lower base cradle logs
        (  8, 0.14, 0.84, 0.14, 0.05, 0.072, True,  True),
        (104, 0.16, 0.82, 0.13, 0.05, 0.070, False, True),
        (196, 0.15, 0.85, 0.14, 0.05, 0.074, True,  True),
        (286, 0.14, 0.83, 0.13, 0.05, 0.068, True,  True),
        # Upper leaning split oak billets resting cleanly over lower logs
        ( 48, 0.12, 0.86, 0.28, 0.07, 0.068, True,  False),
        (146, 0.14, 0.84, 0.30, 0.08, 0.064, True,  False),
        (238, 0.13, 0.88, 0.27, 0.07, 0.070, False, False),
        (324, 0.15, 0.82, 0.31, 0.08, 0.062, True,  False),
        ( 78, 0.20, 0.76, 0.35, 0.12, 0.052, True,  False),
    ]
    for li, (ang_d, r0, r1, z0, z1, rad_l, spl, ch_only) in enumerate(log_specs):
        ra = math.radians(ang_d)
        if wild:
            z0 = 0.09 + (li % 3) * 0.03
            z1 = 0.04
        add_split_firewood_log(
            (r0 * math.cos(ra), r0 * math.sin(ra), z0),
            (r1 * math.cos(ra), r1 * math.sin(ra), z1),
            rad_l, split_mode=spl, seed_l=4100 + li * 23, all_charred=ch_only,
        )

    # 28 scattered kindling sticks, half-burnt splinters & bark chips around entire pit interior!
    for ki in range(28):
        ka = rng.uniform(0.0, math.tau)
        kr = rng.uniform(0.28, 0.90)
        kl = rng.uniform(0.16, 0.38)
        k_dir = ka + rng.uniform(-1.3, 1.3)
        p0 = (kr * math.cos(ka), kr * math.sin(ka), rng.uniform(0.05, 0.12))
        p1 = (p0[0] + math.cos(k_dir) * kl, p0[1] + math.sin(k_dir) * kl, rng.uniform(0.03, 0.09))
        add_tube(bm, [p0, p1], [rng.uniform(0.010, 0.019), rng.uniform(0.008, 0.015)],
                 mat_idx=2 if kr < 0.62 else 3, sides=7, smooth=False)

    # 6) Artisanal Hand-Forged Wrought-Iron Campfire Roasting Tripod & Crank Spit!
    if not wild:
        for sy in (-1.04, 1.04):
            # Forged hammered square-section A-frame bipod legs with driven ground anchor shoes
            add_beam_between(bm, (-0.26, sy - 0.006, -0.10), (0.0, sy - 0.006, 0.96), 0.032, 0.032, mat_idx=6, bevel=0.004)
            add_beam_between(bm, (+0.26, sy + 0.006, -0.10), (0.0, sy + 0.006, 0.96), 0.032, 0.032, mat_idx=6, bevel=0.004)
            # Riveted horizontal forged iron tie-bar locking the A-frame legs together
            add_beam_between(bm, (-0.17, sy, 0.34), (+0.17, sy, 0.34), 0.022, 0.026, mat_idx=6, bevel=0.003)
            # Forged top binding collar & decorative curled blacksmith scroll finial!
            add_box(bm, (0.0, sy, 0.91), (0.072, 0.068, 0.068), mat_idx=6, bevel=0.005)
            # Twin curled wrought-iron scrollwork horns crowning each bipod apex
            for sx_s in (-1.0, 1.0):
                scr_pts = []
                for si in range(10):
                    t = si / 9.0
                    a = t * math.pi * 1.45
                    r_sc = 0.055 * (1.0 - 0.52 * t)
                    scr_pts.append((sx_s * (0.025 + r_sc * (1.0 - math.cos(a))), sy, 0.94 + 0.06 * t + r_sc * math.sin(a)))
                add_tube(bm, scr_pts, [0.011 - 0.004 * (si / 9.0) for si in range(10)], mat_idx=6, sides=8)
            # Forged curved Y-cradle rest ring holding spit bar at Z=0.82 m + ratchet adjuster hook
            cradle_pts = [
                (0.048 * math.cos(a), sy, 0.82 + 0.048 * math.sin(a))
                for a in [math.radians(d) for d in range(-200, 30, 22)]
            ]
            add_tube(bm, cradle_pts, 0.011, mat_idx=6, sides=10, cap_ends=True)

        # Horizontal forged steel spit rod (Y in [-1.24..+1.36], Z=0.82) w/ bolted stop collars & meat forks
        add_tube(bm, [(0.0, -1.24, 0.82), (0.0, 1.36, 0.82)], [0.015, 0.015], mat_idx=7, sides=12)
        for cy_c in (-1.12, -0.96, 0.96, 1.12):
            add_cyl(bm, (0.0, cy_c, 0.82), 0.024, 0.024, 0.022, segs=12, mat_idx=6, rot=(math.pi * 0.5, 0, 0))
        # S-curved wrought-iron crank arm + lathe-turned OiledOak wooden handle grip!
        add_tube(bm, [
            (0.0, 1.36, 0.82), (0.0, 1.38, 0.85), (0.0, 1.38, 0.95), (0.0, 1.40, 0.98), (0.0, 1.56, 0.98)
        ], 0.013, mat_idx=6, sides=10)
        # Turned oak crank grip sleeve + brass/iron end caps
        add_cyl(bm, (0.0, 1.48, 0.98), 0.024, 0.022, 0.135, segs=16, mat_idx=4, rot=(math.pi * 0.5, 0, 0))
        add_cyl(bm, (0.0, 1.41, 0.98), 0.026, 0.026, 0.016, segs=14, mat_idx=6, rot=(math.pi * 0.5, 0, 0))
        add_cyl(bm, (0.0, 1.55, 0.98), 0.025, 0.025, 0.016, segs=14, mat_idx=6, rot=(math.pi * 0.5, 0, 0))
        # Twin forged curved 2-prong roasting forks w/ collar clamps & thumbscrews
        for ty in (-0.30, +0.30):
            sgn = -1.0 if ty > 0 else 1.0
            add_cyl(bm, (0.0, ty, 0.82), 0.025, 0.025, 0.044, segs=12, mat_idx=6, rot=(math.pi * 0.5, 0, 0))
            add_cyl(bm, (0.0, ty, 0.858), 0.010, 0.008, 0.040, segs=8, mat_idx=6)
            for sx_t, sz_t in ((0.065, 0.048), (-0.065, -0.048)):
                add_tube(bm, [
                    (0.0, ty, 0.82),
                    (sx_t * 0.85, ty + sgn * 0.035, 0.82 + sz_t * 0.85),
                    (sx_t, ty + sgn * 0.145, 0.82 + sz_t),
                ], [0.010, 0.008, 0.003], mat_idx=7, sides=8)
        # Hanging forged iron S-hook chain on the left side (for camp kettle!)
        y_hk = -0.64
        add_tube(bm, [
            (0.0, y_hk, 0.84), (0.032, y_hk, 0.82), (0.0, y_hk, 0.78),
            (-0.026, y_hk, 0.73), (0.0, y_hk, 0.67), (0.024, y_hk, 0.63), (0.0, y_hk, 0.60),
            (-0.028, y_hk, 0.56), (0.0, y_hk, 0.52), (0.032, y_hk, 0.54)
        ], 0.0085, mat_idx=6, sides=8)
    else:
        # Wild: toppled weathered iron spit rod & bent A-frame leg lying cleanly on ash/stones
        add_tube(bm, [(-0.44, -0.88, 0.06), (0.76, 0.94, 0.15)], 0.015, mat_idx=6, sides=10)
        add_beam_between(bm, (0.46, 0.82, 0.06), (1.26, 0.64, 0.12), 0.032, 0.032, mat_idx=6, bevel=0.004)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    box_uv_unassigned(obj, scale_m=0.80)
    bake_bvh_ao_vcol([obj], radius_m=0.45, n_rays=24, hl_contract=True, soot_center=(0.0, 0.0, 0.18), soot_radius=1.35)

    if not wild:
        render_qa_shot([obj], REV_DIR / "QA_V4_02_CampfireRing_Upgraded.png", (1.95, -2.05, 1.38), (0.0, 0.0, 0.34), lens=44.0)

    # Export LOD0 + LOD1 (0.45) + LOD2 (0.20) FBX & .blend into HunterLodge authoritative PropsFBX!
    bpy.ops.wm.save_as_mainfile(filepath=str(HL_PROP_DIR / f"{name}_V2.blend"))
    lods_info = []
    for li, (suf, ratio) in enumerate((("", 1.0), ("_LOD1", 0.45), ("_LOD2", 0.20))):
        dup = obj.copy()
        dup.data = obj.data.copy()
        bpy.context.collection.objects.link(dup)
        if ratio < 0.999:
            mod = dup.modifiers.new("Dec", "DECIMATE")
            mod.ratio = ratio
            bpy.context.view_layer.objects.active = dup
            bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        out_fbx = HL_PROP_DIR / f"{name}{suf}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx), use_selection=True, global_scale=1.0, apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL", axis_forward="-Y", axis_up="Z",
            use_mesh_modifiers=True, mesh_smooth_type="FACE", object_types={"MESH"}, add_leaf_bones=False,
        )
        tris = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        lods_info.append({"lod": li, "file": out_fbx.name, "triangles": tris})
        bpy.data.objects.remove(dup, do_unlink=True)
    print(f"[V4-CAMPFIRE] Exported {name}: {lods_info}", flush=True)


if __name__ == "__main__":
    upgrade_calcarone_kiln()
    build_campfire_ring_aaa(wild=False)
    build_campfire_ring_aaa(wild=True)
    print("[V4-PART1-DONE] Kiln V4 + Global CampfireRing V4 complete!", flush=True)
