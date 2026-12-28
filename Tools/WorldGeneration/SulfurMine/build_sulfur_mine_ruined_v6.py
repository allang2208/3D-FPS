"""Blender 5.1 V6 Bespoke Destroyed/Ruined Asset Builder for SulfurMine-R1 (Site A).

Builds 5 bespoke high-craft destroyed counterparts matching our approved V5.0 Restored footprints 1:1,
exported to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SulfurMine-R1/RuinedV6/
plus a 6-panel Cycles QA review sheet BEFORE UE 5.8 import:
  1. SM_SM_CalcaroneKiln_Ruined       (Nanite ON)  - Breached brick dome crater, collapsed chimney stub,
                                                     snapped/bent hanging iron hoops, dead cold blackened slag
                                                     trough (ZERO molten glow!), spilled brick & basalt rubble skirt.
  2. SM_SM_KilnChargeBridge_Ruined    (Non-Nanite) - Snapped/collapsed timber charging bridge matching exact
                                                     X=[0..8.6m] span & Z=-5.8m trestles, slumped west deck,
                                                     shattered handrails & splintered fallen beams + exact KBoxElems.
  3. SM_SM_LoadingPlatform_Ruined     (Non-Nanite) - Cracked basalt curb & caved-in listing charred timber deck
                                                     matching SM_QRY_LoadingPlatform (~6.8x3.2m) + exact KBoxElems.
  4. SM_SM_SulfurDebrisHeap_Ruined    (Nanite ON)  - Smashed charred ore-crib timbers, spilled dark ash/sulfur
                                                     gravel, stove-in barrel staves, burst sacks & cracked cakes.
  5. SM_SM_BrokenLampPost_Ruined      (Non-Nanite) - Leaning snapped timber lamp post w/ bent iron bracket,
                                                     broken chain stub & fallen shattered lantern husk (NO light!).
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

SM_SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1")
HERO_V2_DIR = SM_SRC_ROOT / "HeroesV2"
SW_TEX      = Path(r"F:\FPSGAMEData\ArtProduction\SteamWorkshop\Textures")
OUT_DIR     = SM_SRC_ROOT / "RuinedV6"
REV_DIR     = Path(r"F:\FPSGAMEData\ArtReviews\SulfurMine_R1\V6_RuinedQA")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)


def srgb_lin(r, g, b, a=1.0):
    def f(v): return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), a)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0


def setup_cycles(samples=40, res=(960, 640)):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dt
                prefs.get_devices()
                if any(d.type == dt for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = (d.type == dt)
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


def make_mat(name, bc_srgb, rough=0.80, metal=0.0, tex_bc=None, tex_n=None, scale=1.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bc_lin = srgb_lin(*bc_srgb)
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
        mix.inputs["B"].default_value = bc_lin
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
        bsdf.inputs["Base Color"].default_value = bc_lin
    return m


def add_box(bm, center, size, mat_idx=0, rot=(0.0, 0.0, 0.0), bevel=0.010, segs=1):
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
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * 0.24), segments=segs, affect="EDGES", clamp_overlap=True)
    return vs


def add_cyl(bm, center, r1, r2, depth, segs=14, mat_idx=0, rot=(0.0, 0.0, 0.0), smooth=True):
    m = (Matrix.Translation(center)
         @ Matrix.Rotation(rot[2], 4, "Z")
         @ Matrix.Rotation(rot[1], 4, "Y")
         @ Matrix.Rotation(rot[0], 4, "X"))
    vs = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth, matrix=m)["verts"]
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = smooth
    return vs


def add_beam_between(bm, p0, p1, w, h, mat_idx=0, bevel=0.010):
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
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(w, h) * 0.22), segments=1, affect="EDGES", clamp_overlap=True)


def add_jagged_chunk(bm, center, radii, mat_idx=0, seed=1, flat_bottom=True):
    rng = random.Random(seed)
    vs = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)["verts"]
    rot = Euler((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)), "XYZ").to_matrix()
    for v in vs:
        p = rot @ v.co
        n = 1.0 + 0.28 * math.sin(p.x * 4.5 + seed) * math.cos(p.y * 5.2 - seed) + 0.16 * math.sin(p.z * 6.3)
        q = Vector((p.x * radii[0] * n, p.y * radii[1] * n, p.z * radii[2] * n))
        if flat_bottom and q.z < -radii[2] * 0.35:
            q.z = -radii[2] * 0.35
        v.co = Vector(center) + q
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = False


def apply_box_uv(obj, scale_m=1.25):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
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


def bake_bvh_ao(objs, radius_m=0.65, n_rays=20):
    dirs = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        z = 1.0 - (2.0 * i + 1.0) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = ga * i
        dirs.append(Vector((r * math.cos(th), r * math.sin(th), z)))
    bm_all = bmesh.new()
    for o in objs:
        if o.type != "MESH":
            continue
        tmp = o.data.copy()
        tmp.transform(o.matrix_world)
        bm_all.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    bvh = BVHTree.FromBMesh(bm_all)
    bm_all.free()

    for o in objs:
        if o.type != "MESH":
            continue
        me = o.data
        if "Col" not in me.color_attributes:
            me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
        ca = me.color_attributes["Col"]
        mw = o.matrix_world
        vcols = []
        for v in me.vertices:
            wp = mw @ v.co
            wn = (mw.to_3x3() @ v.normal).normalized()
            hits = tested = 0
            for d in dirs:
                if d.dot(wn) < 0.08:
                    continue
                tested += 1
                if bvh.ray_cast(wp + wn * 0.012, d, radius_m)[0] is not None:
                    hits += 1
            ao = 1.0 - 0.72 * (hits / max(tested, 1))
            up_m = max(0.0, min(1.0, (wn.z - 0.20) / 0.70))
            vcols.append((ao, up_m, 1.0, 1.0))
        for poly in me.polygons:
            for li in poly.loop_indices:
                ca.data[li].color = vcols[me.loops[li].vertex_index]
        me.update()


def export_fbx(objs, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        colors_type="SRGB",
        object_types={"MESH"},
        add_leaf_bones=False,
    )


def render_qa(objs, out_png: Path, cam_loc, cam_target, lens=44.0, floor_z: float = -0.005):
    sc = bpy.context.scene
    setup_cycles(samples=36, res=(960, 640))
    w = bpy.data.worlds.new("QAWorldRuin")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.18, 0.22, 1.0)
        bg.inputs["Strength"].default_value = 0.80
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=18.0, fill_type="NGON", location=(0, 0, floor_z))
    flr = bpy.context.active_object
    flr.data.materials.append(make_mat("M_QA_Flr", (0.20, 0.19, 0.17), rough=0.90))
    for nm, etype, loc, rot_d, eng, col, sz in [
        ("KeySun",  "SUN",  (0, 0, 12), (42, 0, 132), 3.8, (1.0, 0.94, 0.86), 0.1),
        ("FillArm", "AREA", (cam_loc[0] - 2.5, cam_loc[1] + 2.5, cam_loc[2] + 2.5), (50, 0, -35), 240, (0.78, 0.88, 1.0), 4.0),
        ("RimBack", "AREA", (-cam_loc[0] * 0.7, -cam_loc[1] * 0.7, 3.8), (60, 0, 145), 180, (1.0, 0.85, 0.68), 3.0),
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
    for o in [flr, cam_o] + [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o, do_unlink=True)


# =============================================================================
# 1. SM_SM_CalcaroneKiln_Ruined (Breached Dome, Snapped Hoops, Dead Cold Slag, Spilled Bricks!)
# =============================================================================
def build_calcarone_kiln_ruined() -> dict:
    src_blend = HERO_V2_DIR / "SM_SM_CalcaroneKiln_V2.blend"
    bpy.ops.wm.open_mainfile(filepath=str(src_blend))
    base = bpy.data.objects["Kiln_SculptCore"]
    for o in list(bpy.data.objects):
        if o != base:
            bpy.data.objects.remove(o, do_unlink=True)

    # Breached crater carve directly on Kiln_SculptCore:
    # Asymmetric dramatic blast/collapse on the west/front upper dome + sheared rear chimney stub!
    bm_k = bmesh.new()
    bm_k.from_mesh(base.data)
    to_del = []
    for f in bm_k.faces:
        c = f.calc_center_median()
        ang = math.atan2(c.y, c.x)  # rad
        # Chimney buttress region (-74..-20 deg): shear cleanly at jagged ~3.85..4.45 m
        adeg = math.degrees(ang)
        if -80.0 <= adeg <= -18.0 and math.hypot(c.x, c.y) > 1.75:
            z_cut = 3.95 + 0.35 * math.sin(ang * 9.0) + 0.18 * math.cos(c.x * 4.5)
        else:
            # Main brick dome: deep dramatic U-breach facing yard (ang ~ 155 deg -> drops down to Z=2.35 m!),
            # rear/sides survive jaggedly up to Z=3.35..3.85 m so silhouette unmistakably reads "ruined Calcarone kiln"!
            d_breach = abs((ang - math.radians(148.0) + math.pi) % math.tau - math.pi)
            breach_dip = 1.15 * max(0.0, 1.0 - d_breach / 1.35) ** 1.4
            teeth = 0.24 * math.sin(ang * 11.0 + 0.6) + 0.14 * math.cos(ang * 19.0 - 0.3)
            z_cut = 3.65 - breach_dip + teeth
        if c.z > z_cut:
            to_del.append(f)
    bmesh.ops.delete(bm_k, geom=to_del, context="FACES")

    # Darken/thicken the jagged breached masonry lip with a rough inner wall shell so dome never looks paper-thin!
    bm_k.edges.ensure_lookup_table()
    bndry_edges = [e for e in bm_k.edges if len(e.link_faces) == 1]
    if bndry_edges:
        # Solidify only the open dome shell subtly inward (-0.28 m radial thickness) via extruded rim collar
        ret_ext = bmesh.ops.extrude_edge_only(bm_k, edges=bndry_edges)
        ext_verts = [g for g in ret_ext["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in ext_verts:
            if v.co.z > 1.60:
                r_xy = math.hypot(v.co.x, v.co.y)
                if r_xy > 0.35:
                    s_in = max(0.20, (r_xy - 0.32) / r_xy)
                    v.co.x *= s_in
                    v.co.y *= s_in
                    v.co.z -= 0.08
    bmesh.ops.recalc_face_normals(bm_k, faces=bm_k.faces)
    bm_k.to_mesh(base.data)
    bm_k.free()
    base.data.update()

    # Build ruined iron bands, dead blackened slag trough, cracked crucible & spilled brick rubble skirt!
    m_iron  = make_mat("M_Kiln_ForgeIron",    (0.20, 0.17, 0.15), rough=0.68, metal=0.78,
                       tex_bc=SW_TEX / "T_SW_ForgeIron_BC.png", tex_n=SW_TEX / "T_SW_ForgeIron_N.png", scale=1.2)
    m_stone = make_mat("M_Kiln_BasaltPlinth", (0.24, 0.23, 0.22), rough=0.88, metal=0.0,
                       tex_bc=SW_TEX / "T_SW_V32_Plinth_BC.png", tex_n=SW_TEX / "T_SW_V32_Plinth_N.png", scale=0.6)
    m_brick = make_mat("M_Kiln_SootBrick",    (0.30, 0.21, 0.17), rough=0.90, metal=0.0,
                       tex_bc=SW_TEX / "T_SW_V32_Brick_BC.png", tex_n=SW_TEX / "T_SW_V32_Brick_N.png", scale=1.1)
    m_slag  = make_mat("M_Kiln_ColdSlag",     (0.11, 0.11, 0.10), rough=0.86, metal=0.08)
    m_sulf  = make_mat("M_Kiln_SulfurDrip",   (0.76, 0.72, 0.18), rough=0.80, metal=0.0)
    m_char  = make_mat("M_Kiln_CharredWood",  (0.12, 0.10, 0.09), rough=0.92, metal=0.0)

    verts_k = np.array([base.matrix_world @ v.co for v in base.data.vertices], dtype=np.float64)
    bm = bmesh.new()
    rng = random.Random(202612281)

    a_spout = math.radians(152.0)
    u_sp = Vector((math.cos(a_spout), math.sin(a_spout), 0.0))
    t_sp = Vector((-math.sin(a_spout), math.cos(a_spout), 0.0))
    lat_c = 0.055
    def sp_pt(r_val, lat_off, z_val):
        p = u_sp * r_val + t_sp * (lat_c + lat_off)
        return Vector((p.x, p.y, z_val))

    # 1) Intact lower band + SNAPPED & TWISTED dangling upper iron hoops!
    for hi, hz in enumerate((1.05, 1.85, 2.60)):
        band_v = verts_k[(np.abs(verts_k[:, 2] - hz) < 0.16) & (verts_k[:, 0] < 1.8)]
        r_meas = float(np.percentile(np.hypot(band_v[:, 0], band_v[:, 1]), 82)) if len(band_v) > 20 else (2.68 - hi * 0.10)
        r_band = r_meas + 0.035
        n_seg = 56
        for k in range(n_seg):
            am = 2.0 * math.pi * (k + 0.5) / n_seg
            adeg = math.degrees(am)
            if adeg > 180.0:
                adeg -= 360.0
            if -76.0 <= adeg <= -22.0:
                continue
            if hi == 0 and 128.0 <= adeg <= 176.0:
                continue
            # Upper hoops snapped open across the breached front dome!
            if hi == 1 and 112.0 <= adeg <= 165.0:
                continue
            if hi == 2 and (88.0 <= adeg <= 180.0 or adeg <= -140.0):
                continue
            seg_len = 2.0 * r_band * math.sin(math.pi / n_seg) + 0.024
            droop = -0.14 if (hi == 2 and (72.0 <= adeg < 88.0 or -140.0 < adeg <= -122.0)) else 0.0
            tilt_r = 0.22 if droop < 0 else 0.0
            add_box(bm, (math.cos(am) * r_band, math.sin(am) * r_band, hz + droop),
                    (0.055, seg_len, 0.14), mat_idx=0, rot=(tilt_r, 0, am), bevel=0.008)
        # Hanging snapped steel hoop tails dangling over the masonry!
        if hi >= 1:
            for snap_deg, drop_len in ((110.0, 0.78), (168.0, 0.62)) if hi == 1 else ((86.0, 0.95),):
                sa = math.radians(snap_deg)
                p_top = Vector((math.cos(sa) * (r_band + 0.03), math.sin(sa) * (r_band + 0.03), hz))
                p_bot = p_top + Vector((math.cos(sa) * 0.22, math.sin(sa) * 0.22, -drop_len))
                add_beam_between(bm, p_top, p_bot, 0.05, 0.13, mat_idx=0, bevel=0.006)

    # 2) Bent crooked iron damper gate stuck half-jammed in spout throat + DEAD COLD BLACKENED SLAG PLUG!
    add_box(bm, tuple(sp_pt(2.62, -0.28, 1.02)), (0.08, 0.07, 0.52), mat_idx=0, rot=(0.12, 0.08, a_spout), bevel=0.008)
    add_box(bm, tuple(sp_pt(2.60, +0.04, 1.06)), (0.04, 0.44, 0.28), mat_idx=0, rot=(0.24, -0.15, a_spout + 0.18), bevel=0.005)
    # Cold dark solidified slag crust filling stone spout & spilling lifelessly into broken basalt basin
    for si in range(7):
        t = si / 6.0
        add_jagged_chunk(bm, sp_pt(2.35 + t * 0.95, rng.uniform(-0.04, 0.04), 0.82 - t * 0.04),
                         (0.14, 0.11, 0.06), mat_idx=3, seed=50 + si, flat_bottom=False)
    # Half-cracked overturned octagonal collecting crucible + cold dark slag/ash core
    cruc_p = sp_pt(3.52, 0.10, 0.30)
    add_cyl(bm, tuple(cruc_p), 0.54, 0.58, 0.44, segs=8, mat_idx=1, rot=(0.28, -0.16, a_spout), smooth=False)
    add_jagged_chunk(bm, cruc_p + Vector((0, 0, 0.18)), (0.42, 0.38, 0.12), mat_idx=3, seed=88)
    add_jagged_chunk(bm, cruc_p + Vector((-0.18, 0.14, 0.22)), (0.20, 0.16, 0.08), mat_idx=4, seed=89)

    # 3) Collapsed interior rubble mound visible inside the breached brick dome crater!
    add_jagged_chunk(bm, Vector((-0.15, 0.05, 1.45)), (1.95, 1.90, 0.85), mat_idx=3, seed=95)
    for ri in range(18):
        ang = rng.uniform(0.0, math.tau)
        rad = rng.uniform(0.3, 1.75)
        add_box(bm, (math.cos(ang) * rad - 0.12, math.sin(ang) * rad, 1.85 + rng.uniform(0.0, 0.55)),
                (rng.uniform(0.24, 0.40), rng.uniform(0.16, 0.26), rng.uniform(0.12, 0.20)),
                mat_idx=2 if ri % 3 != 0 else 1,
                rot=(rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8), rng.uniform(0, 6.28)), bevel=0.015)

    # 4) Rich Spilled Brick, Basalt Masonry & Charred Ash Rubble Skirt around the plinth base (grounded at Z=-0.06..0.55 m!)
    for i in range(64):
        # Concentrate heavy masonry spill right under the west/front dome breach, plinth apron & collapsed rear chimney!
        if i < 42:
            ang = math.radians(rng.uniform(95.0, 220.0))
            rad = rng.uniform(2.55, 4.10)
        else:
            ang = math.radians(rng.uniform(-95.0, -5.0))
            rad = rng.uniform(2.75, 4.10)
        px, py = math.cos(ang) * rad, math.sin(ang) * rad
        # Plinth top sits at ~Z=0.44m inside r<=3.4m, ground at Z=0 outside r>3.4m
        base_z = 0.44 if rad < 3.35 else 0.04
        if i % 4 == 0:
            add_jagged_chunk(bm, (px, py, base_z + 0.10), (rng.uniform(0.32, 0.58), rng.uniform(0.28, 0.50), rng.uniform(0.16, 0.28)),
                             mat_idx=3 if i % 8 == 0 else 1, seed=200 + i)
        else:
            bh = rng.uniform(0.11, 0.24)
            add_box(bm, (px, py, base_z + bh * 0.44),
                    (rng.uniform(0.22, 0.42), rng.uniform(0.14, 0.28), bh),
                    mat_idx=2 if i % 3 != 0 else 1,
                    rot=(rng.uniform(-0.45, 0.45), rng.uniform(-0.45, 0.45), rng.uniform(0, 6.28)), bevel=0.012)
    # 3 Broken charred charging-bridge timber stubs tumbled onto the kiln flank + cracked cast iron hatch lid on ground!
    for (p0, p1) in [
        ((-1.95, 2.45, 0.08), (-3.15, 2.85, 0.46)),
        ((-2.60, 1.90, 0.06), (-3.55, 1.35, 0.22)),
        ((-0.45, 2.95, 0.05), (-1.40, 3.60, 0.18)),
    ]:
        add_beam_between(bm, p0, p1, 0.18, 0.16, mat_idx=5, bevel=0.012)
    # Fallen cracked iron charging hatch lid leaning at the plinth foot!
    add_cyl(bm, (-2.65, -1.85, 0.36), 0.78, 0.76, 0.12, segs=24, mat_idx=0, rot=(0.55, 0.22, 0.8))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_hw = bpy.data.meshes.new("KilnRuinedDetails")
    bm.to_mesh(me_hw)
    bm.free()
    hw_obj = bpy.data.objects.new("KilnRuinedDetails", me_hw)
    bpy.context.collection.objects.link(hw_obj)
    for m in (m_iron, m_stone, m_brick, m_slag, m_sulf, m_char):
        hw_obj.data.materials.append(m)
    apply_box_uv(hw_obj, 0.95)

    objs = [base, hw_obj]
    bake_bvh_ao(objs, radius_m=0.72, n_rays=20)
    fbx_out = OUT_DIR / "SM_SM_CalcaroneKiln_Ruined.fbx"
    export_fbx(objs, fbx_out)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_DIR / "SM_SM_CalcaroneKiln_Ruined.blend"))
    render_qa(objs, REV_DIR / "01_CalcaroneKiln_Ruined.png", (-6.2, 5.2, 4.2), (0.0, 0.2, 1.8), lens=40.0)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
    print(f"[V6-RUIN] SM_SM_CalcaroneKiln_Ruined.fbx tris={tris:,}", flush=True)
    return {
        "name": "SM_SM_CalcaroneKiln_Ruined",
        "fbx": str(fbx_out),
        "nanite": True,
        "complex_collision": True,
        "colliders": None,
        "tris": tris,
    }


# =============================================================================
# 2. SM_SM_KilnChargeBridge_Ruined (Collapsed Charging Bridge matching X=[0..8.6m], Z=-5.8m!)
# =============================================================================
def build_kiln_charge_bridge_ruined() -> dict:
    clear_scene()
    bm = bmesh.new()
    m_char = make_mat("CharredTimber", (0.14, 0.11, 0.09), rough=0.88, tex_bc=SW_TEX / "T_SW_V32_Timber_BC.png", tex_n=SW_TEX / "T_SW_V32_Timber_N.png")
    m_wood = make_mat("TarredTimber",  (0.24, 0.18, 0.13), rough=0.82, tex_bc=SW_TEX / "T_SW_V32_Timber_BC.png", tex_n=SW_TEX / "T_SW_V32_Timber_N.png")
    m_iron = make_mat("ForgedIron",    (0.20, 0.17, 0.15), rough=0.65, metal=0.82, tex_bc=SW_TEX / "T_SW_ForgeIron_BC.png", tex_n=SW_TEX / "T_SW_ForgeIron_N.png")

    W = 2.20
    # East intact-but-sagging stub (X = 5.3..8.6 m, gentle -6 deg droop toward break!)
    for sy in (-0.82, 0.82):
        add_beam_between(bm, (8.70, sy, -0.20), (5.25, sy, -0.52), 0.22, 0.28, mat_idx=1)
    for i in range(11):
        t = i / 10.0
        px = 8.48 - t * 3.10
        pz = -0.03 - t * 0.30
        if i == 8:
            continue  # missing snapped plank gap
        add_box(bm, (px, (0.05 if i % 3 == 0 else 0.0), pz), (0.24, W - (0.35 if i > 8 else 0.0), 0.06),
                mat_idx=0 if i > 7 else 1, rot=(0.04 if i == 9 else 0.0, 0.10, 0.05 if i > 8 else 0.0), bevel=0.007)
    # East surviving crooked railing posts + broken rails
    for sy in (-1.08, 1.08):
        for px, pz, h, lean in ((8.35, 0.0, 1.04, 0.03), (7.00, -0.13, 0.96, 0.14), (5.65, -0.26, 0.58, -0.22)):
            add_box(bm, (px, sy, pz + h * 0.5), (0.12, 0.12, h), mat_idx=1, rot=(lean * sy, 0.08, 0), bevel=0.008)
        add_beam_between(bm, (8.40, sy, 1.00), (6.95, sy + 0.12 * sy, 0.82), 0.09, 0.08, mat_idx=1)

    # Collapsed Center/West Span: snapped cleanly off East Bent cap beam (X=5.45, Z=-0.52)
    # and crashed ALL THE WAY DOWN to Tier 2 terrace floor (X=1.45, Z=-5.45) -> 100% GRAVITY-SUPPORTED, ZERO FLOATING!
    p_hi = Vector((5.45, 0.0, -0.52))
    p_lo = Vector((1.45, 0.0, -5.45))
    dv_s = p_lo - p_hi
    slope_pitch = math.atan2(-dv_s.z, -dv_s.x)  # positive pitch tilts +X down -> align planks along crashed span!
    for sy in (-0.82, 0.82):
        add_beam_between(bm, p_hi + Vector((0, sy, -0.14)), p_lo + Vector((0, sy, -0.14)), 0.22, 0.28, mat_idx=0)
        add_box(bm, tuple(p_hi.lerp(p_lo, 0.45) + Vector((0, sy + 0.11 * (1 if sy > 0 else -1), -0.14))),
                (0.65, 0.03, 0.20), mat_idx=2, rot=(0, -slope_pitch, 0), bevel=0.004)
    for i in range(18):
        if i in (5, 11, 14):
            continue
        t = (i + 0.5) / 18.0
        pt = p_hi.lerp(p_lo, t)
        add_box(bm, tuple(pt + Vector((0, 0.04 * (i % 3 - 1), 0.04))),
                (0.24, W - (0.35 if i in (6, 12) else 0.0), 0.06),
                mat_idx=0 if i % 2 == 0 else 1,
                rot=(0.03 * (i % 3 - 1), -slope_pitch, 0.04 * (i % 2)), bevel=0.007)
    # Broken hanging railing posts riding down the crashed span
    for sy in (-1.08, 1.08):
        for t_p in (0.28, 0.65):
            pt = p_hi.lerp(p_lo, t_p)
            add_beam_between(bm, pt + Vector((0, sy, 0.0)), pt + Vector((-0.45, sy * 1.08, 0.68)), 0.11, 0.11, mat_idx=0)

    # Trestle Bent #1 (X=5.8, solidly seated down to Z=-5.8 m, carrying East stub & crashed hinge!)
    bx1 = 5.80
    add_box(bm, (bx1, 0.0, -0.64), (0.28, W + 0.28, 0.24), mat_idx=1, rot=(0.03, 0.06, 0), bevel=0.014)
    for sy in (-1, 1):
        add_beam_between(bm, (bx1, sy * 0.88, -0.64), (bx1 + 0.12, sy * 1.38, -5.80), 0.24, 0.24, mat_idx=1)
        add_beam_between(bm, (bx1, sy * 0.96, -1.95), (bx1 + 1.05, sy * 0.82, -0.42), 0.16, 0.16, mat_idx=1)
    add_beam_between(bm, (bx1, -1.15, -1.65), (bx1 + 0.10, +1.25, -4.45), 0.14, 0.14, mat_idx=0)

    # Trestle Bent #2 (X=2.8, crushed right under the fallen span at Z=-3.8.. -5.8 m!)
    bx2 = 2.80
    for sy in (-1, 1):
        add_beam_between(bm, (bx2 + 0.15, sy * 1.12, -3.72), (bx2, sy * 1.38, -5.80), 0.24, 0.24, mat_idx=0)
    # Splintered fallen timbers grounded flat on Tier 2 impact zone (Z=-5.55..-5.25 m)
    for (a0, a1) in [
        ((bx2 + 0.10, -1.10, -3.75), (bx2 + 1.35, -0.45, -5.65)),
        ((0.85, -0.95, -5.65), (2.55, -1.35, -5.35)),
        ((0.95, +0.85, -5.65), (2.75, +0.45, -5.30)),
    ]:
        add_beam_between(bm, a0, a1, 0.20, 0.18, mat_idx=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SM_KilnChargeBridge_Ruined")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_SM_KilnChargeBridge_Ruined", me)
    bpy.context.collection.objects.link(obj)
    for m in (m_char, m_wood, m_iron):
        obj.data.materials.append(m)
    apply_box_uv(obj, 1.4)
    bake_bvh_ao([obj], radius_m=0.65, n_rays=16)
    fbx_out = OUT_DIR / "SM_SM_KilnChargeBridge_Ruined.fbx"
    export_fbx([obj], fbx_out)
    render_qa([obj], REV_DIR / "02_KilnChargeBridge_Ruined.png", (4.5, -11.5, -0.8), (4.5, 0.0, -2.8), lens=34.0, floor_z=-5.65)

    colliders = [
        {"center": [700, 0, -22],   "size": [340, 224, 46]},     # East stub deck
        {"center": [580, 0, -325],  "size": [52, 260, 510]},     # East bent legs
        {"center": [345, 0, -298],  "size": [635, 224, 52], "rot_deg": [0.0, round(math.degrees(slope_pitch), 2), 0.0]},
        {"center": [280, 0, -475],  "size": [60, 270, 210]},     # Crushed west bent stumps
    ]
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"[V6-RUIN] SM_SM_KilnChargeBridge_Ruined.fbx tris={tris:,}", flush=True)
    return {
        "name": "SM_SM_KilnChargeBridge_Ruined",
        "fbx": str(fbx_out),
        "mat_keys": ["CharredTimber", "TarredTimber", "ForgedIron"],
        "nanite": False,
        "colliders": colliders,
        "tris": tris,
    }


# =============================================================================
# 3. SM_SM_LoadingPlatform_Ruined (Caved-in Timber Deck + Cracked Basalt Curb matching SM_QRY_LoadingPlatform!)
# =============================================================================
def build_loading_platform_ruined() -> dict:
    clear_scene()
    bm = bmesh.new()
    m_stone = make_mat("BasaltMasonry", (0.24, 0.24, 0.25), rough=0.88, tex_bc=SW_TEX / "T_SW_V32_Plinth_BC.png", tex_n=SW_TEX / "T_SW_V32_Plinth_N.png")
    m_char  = make_mat("CharredTimber", (0.14, 0.11, 0.09), rough=0.88, tex_bc=SW_TEX / "T_SW_V32_Timber_BC.png", tex_n=SW_TEX / "T_SW_V32_Timber_N.png")
    m_wood  = make_mat("TarredTimber",  (0.24, 0.18, 0.13), rough=0.82, tex_bc=SW_TEX / "T_SW_V32_Timber_BC.png", tex_n=SW_TEX / "T_SW_V32_Timber_N.png")
    m_iron  = make_mat("ForgedIron",    (0.20, 0.17, 0.15), rough=0.65, metal=0.82, tex_bc=SW_TEX / "T_SW_ForgeIron_BC.png", tex_n=SW_TEX / "T_SW_ForgeIron_N.png")
    rng = random.Random(202612283)

    # Cracked/breached basalt plinth (6.6 x 2.9 x 0.88 m, recessed down to -0.18 m for solid grounding!)
    for ix in range(-3, 4):
        if ix == 1:
            # Breached front masonry notch!
            add_box(bm, (ix * 0.94, +0.35, 0.22), (0.86, 1.95, 0.62), mat_idx=0, bevel=0.025)
            continue
        h_blk = 0.88 if ix != 2 else 0.64
        add_box(bm, (ix * 0.94, 0.0, h_blk * 0.5 - 0.08), (0.90, 2.84, h_blk + 0.16), mat_idx=0, bevel=0.028)
    # Spilled basalt masonry chunks out front of the breached bay
    for bi in range(8):
        add_box(bm, (0.95 + rng.uniform(-0.75, 0.85), -1.55 - rng.uniform(0.0, 0.75), 0.12),
                (rng.uniform(0.32, 0.56), rng.uniform(0.24, 0.44), rng.uniform(0.18, 0.30)),
                mat_idx=0, rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 6.28)), bevel=0.02)

    # Caved-in & splintered timber deck joists + planks across top (Z ~ 0.90 m on left, sagging to 0.55 m over breach!)
    for jy in (-1.10, 0.0, 1.10):
        add_beam_between(bm, (-3.15, jy, 0.88), (0.55, jy, 0.82), 0.16, 0.16, mat_idx=2)
        add_beam_between(bm, (0.65, jy, 0.56), (3.15, jy, 0.80), 0.16, 0.16, mat_idx=1)
    for pi in range(22):
        px = -3.05 + pi * 0.29
        if pi in (13, 14):
            continue  # collapsed hole
        sag = -0.26 * max(0.0, 1.0 - abs(px - 0.95) / 1.45)
        pitch = 0.18 if 0.2 < px < 1.1 else (-0.16 if 1.1 <= px < 2.2 else rng.uniform(-0.03, 0.03))
        add_box(bm, (px, rng.uniform(-0.08, 0.08), 0.93 + sag), (0.25, 2.86 - (0.65 if pi in (12, 15) else 0.0), 0.065),
                mat_idx=1 if abs(px - 0.95) < 1.5 else 2, rot=(rng.uniform(-0.04, 0.04), pitch, rng.uniform(-0.04, 0.04)), bevel=0.008)

    # Broken/leaning corner bollard posts & snapped rear backstop rail
    for (px, py, h, rx, ry) in [(-3.05, 1.32, 1.15, 0.08, -0.05), (3.05, 1.32, 0.72, -0.18, 0.22), (-3.05, -1.32, 0.65, 0.25, -0.14)]:
        add_box(bm, (px, py, 0.90 + h * 0.45), (0.16, 0.16, h), mat_idx=2, rot=(rx, ry, 0), bevel=0.01)
        add_box(bm, (px, py, 0.94), (0.20, 0.20, 0.08), mat_idx=3, bevel=0.006)
    add_beam_between(bm, (-3.05, 1.32, 1.78), (-0.15, 1.32, 1.02), 0.12, 0.10, mat_idx=1)

    # Collapsed splintered east ramp planks
    for ri in range(5):
        ry = -0.95 + ri * 0.48
        add_beam_between(bm, (-3.20, ry, 0.88), (-4.75, ry + rng.uniform(-0.12, 0.12), 0.04), 0.34, 0.08, mat_idx=1 if ri == 2 else 2)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SM_LoadingPlatform_Ruined")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_SM_LoadingPlatform_Ruined", me)
    bpy.context.collection.objects.link(obj)
    for m in (m_stone, m_char, m_wood, m_iron):
        obj.data.materials.append(m)
    apply_box_uv(obj, 1.3)
    bake_bvh_ao([obj], radius_m=0.65, n_rays=16)
    fbx_out = OUT_DIR / "SM_SM_LoadingPlatform_Ruined.fbx"
    export_fbx([obj], fbx_out)
    render_qa([obj], REV_DIR / "03_LoadingPlatform_Ruined.png", (-4.8, -5.8, 3.2), (0.0, 0.0, 0.6), lens=40.0)

    colliders = [
        {"center": [0, 0, 44], "size": [640, 290, 92]},
        {"center": [-395, 0, 38], "size": [165, 240, 18], "rot_deg": [0.0, -28.0, 0.0]},
    ]
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"[V6-RUIN] SM_SM_LoadingPlatform_Ruined.fbx tris={tris:,}", flush=True)
    return {
        "name": "SM_SM_LoadingPlatform_Ruined",
        "fbx": str(fbx_out),
        "mat_keys": ["BasaltMasonry", "CharredTimber", "TarredTimber", "ForgedIron"],
        "nanite": False,
        "colliders": colliders,
        "tris": tris,
    }


# =============================================================================
# 4. SM_SM_SulfurDebrisHeap_Ruined (Smashed Ore Crib + Stove-In Barrels + Burst Sacks + Spilled Tailings!)
# =============================================================================
def build_sulfur_debris_heap_ruined() -> dict:
    clear_scene()
    bm = bmesh.new()
    m_char   = make_mat("M_Debris_CharredTimber", (0.14, 0.11, 0.09), rough=0.88, tex_bc=SW_TEX / "T_SW_V32_Timber_BC.png", tex_n=SW_TEX / "T_SW_V32_Timber_N.png")
    m_iron   = make_mat("M_Debris_ForgeIron",     (0.20, 0.17, 0.15), rough=0.66, metal=0.80, tex_bc=SW_TEX / "T_SW_ForgeIron_BC.png", tex_n=SW_TEX / "T_SW_ForgeIron_N.png")
    m_basalt = make_mat("M_Debris_VolcanicBasalt",(0.18, 0.18, 0.19), rough=0.88)
    m_gravel = make_mat("M_Debris_SulfurGravel",  (0.58, 0.54, 0.16), rough=0.86)
    m_sulfur = make_mat("M_Debris_RawSulfur",     (0.84, 0.80, 0.10), rough=0.72)
    m_burlap = make_mat("M_Debris_Burlap",        (0.42, 0.35, 0.25), rough=0.92)
    rng = random.Random(202612284)

    # 1) High-res granular volcanic scree & dirty sulfur-ash spill mound (subdiv=5 + smooth shading -> zero low-poly facets!)
    vs_m = bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)["verts"]
    for v in vs_m:
        x, y, z = v.co.x, v.co.y, v.co.z
        r = math.hypot(x, y)
        ang = math.atan2(y, x)
        if z < -0.05:
            v.co = Vector((x * 2.02, y * 1.78, -0.10))
        else:
            p1 = math.exp(-((x + 0.18) ** 2 + (y - 0.12) ** 2) * 2.4) * 0.68
            p2 = math.exp(-((x - 0.42) ** 2 + (y + 0.20) ** 2) * 3.8) * 0.42
            grit = (0.055 * math.sin(x * 9.5 + y * 8.2)
                    + 0.032 * math.cos(x * 16.3 - y * 14.7)
                    + 0.018 * math.sin(ang * 13.0 + r * 18.0))
            v.co = Vector((x * 2.02 * (1.0 + 0.14 * math.sin(ang * 3.0 + 0.4)),
                           y * 1.78 * (1.0 + 0.12 * math.cos(ang * 4.0 - 0.3)),
                           max(-0.08, (p1 + p2) * (0.40 + 0.60 * z) + grit * (0.25 + 0.75 * max(0.0, 1.0 - r)))))
    for f in {f for v in vs_m for f in v.link_faces}:
        f.material_index = 2 if (f.calc_center_median().z < 0.20 and math.sin(f.calc_center_median().x * 5.0) > 0.15) else 3
        f.smooth = True

    # 2) Shattered, leaning charred crib walls on back & left sides (breached open on front!)
    for (p0, p1) in [
        ((-1.55, +1.25, -0.08), (-1.45, +1.35, 0.92)),
        ((+1.45, +1.20, -0.08), (+1.68, +1.42, 0.82)),
        ((-1.62, -1.15, -0.08), (-1.85, -1.05, 0.68)),
    ]:
        add_beam_between(bm, p0, p1, 0.18, 0.18, mat_idx=0)
    # Iron corner gussets on surviving crib corner post
    add_box(bm, (-1.50, +1.30, 0.25), (0.22, 0.22, 0.10), mat_idx=1, bevel=0.005)
    add_box(bm, (-1.48, +1.32, 0.62), (0.22, 0.22, 0.10), mat_idx=1, bevel=0.005)
    # Splintered horizontal crib planks skewed & broken across the heap
    for (p0, p1) in [
        ((-1.50, +1.28, 0.24), (+1.55, +1.28, 0.22)),
        ((-1.48, +1.30, 0.56), (+0.55, +1.26, 0.44)),
        ((-1.60, -1.12, 0.22), (-1.52, +1.24, 0.28)),
        ((-1.72, -1.06, 0.52), (-1.55, +0.35, 0.16)),
        ((+0.45, +0.60, 0.52), (+1.85, -0.55, 0.06)),
        ((-0.85, -0.65, 0.44), (-1.75, -1.55, 0.04)),
    ]:
        add_beam_between(bm, p0, p1, 0.08, 0.22, mat_idx=0)

    # 3) 2 Proper Hollow Stave-Built Stove-In Barrels (individual wooden staves + open rusted iron hoops!)
    def add_broken_stave_barrel(b_center, b_rot, missing_staves=(0, 1, 2)):
        xf_b = Matrix.Translation(b_center) @ Euler(b_rot, "XYZ").to_matrix().to_4x4()
        n_staves = 14
        for si in range(n_staves):
            if si in missing_staves:
                continue
            ang = si * math.tau / n_staves
            ca, sa = math.cos(ang), math.sin(ang)
            st_len = 0.68 if si not in (3, 13) else 0.46
            splay = 0.06 if si in (3, 13) else 0.0
            m_st = (xf_b
                    @ Matrix.Translation((ca * (0.265 + splay * 0.4), sa * (0.265 + splay * 0.4), -0.05 if st_len < 0.6 else 0.0))
                    @ Matrix.Rotation(ang, 4, "Z")
                    @ Matrix.Rotation(splay * 2.5, 4, "Y")
                    @ Matrix.Diagonal((0.026, 0.108, st_len, 1.0)))
            vs_st = bmesh.ops.create_cube(bm, size=1.0, matrix=m_st)["verts"]
            for f in {f for v in vs_st for f in v.link_faces}:
                f.material_index = 0
                f.smooth = False
        # Open rusted iron bands wrapping the stave barrel
        for ho in (-0.24, -0.04, +0.20):
            m_h = xf_b @ Matrix.Translation((0, 0, ho))
            vs_h = bmesh.ops.create_cone(bm, cap_ends=False, segments=18, radius1=0.285, radius2=0.285, depth=0.042, matrix=m_h)["verts"]
            for f in {f for v in vs_h for f in v.link_faces}:
                f.material_index = 1
                f.smooth = True

    add_broken_stave_barrel((-0.92, -0.78, 0.25), (1.42, 0.22, 0.65), missing_staves=(1, 2, 3))
    add_broken_stave_barrel((+1.18, -0.45, 0.24), (1.48, -0.18, -0.92), missing_staves=(5, 6, 7, 8))

    # 4) 2 Burst deflated burlap sacks + 52 dense volcanic basalt & yellow sulfur ore chunks embedded cleanly!
    for (sc_p, srot) in [((+0.36, -1.12, 0.14), (0.05, 0.12, 0.45)), ((-0.35, +0.72, 0.44), (-0.18, 0.24, -0.60))]:
        add_jagged_chunk(bm, sc_p, (0.44, 0.30, 0.15), mat_idx=5, seed=int(abs(sc_p[0] * 100)))
    for i in range(52):
        ang = rng.uniform(0.0, math.tau)
        rad = rng.uniform(0.12, 1.92)
        px, py = math.cos(ang) * rad, math.sin(ang) * rad
        pz = max(0.04, (1.0 - min(1.0, rad / 1.95) ** 1.25) * 0.64)
        add_jagged_chunk(bm, (px, py, pz),
                         (rng.uniform(0.08, 0.24), rng.uniform(0.07, 0.20), rng.uniform(0.06, 0.16)),
                         mat_idx=4 if i % 3 == 0 else 2, seed=400 + i)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SM_SulfurDebrisHeap_Ruined")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_SM_SulfurDebrisHeap_Ruined", me)
    bpy.context.collection.objects.link(obj)
    for m in (m_char, m_iron, m_basalt, m_gravel, m_sulfur, m_burlap):
        obj.data.materials.append(m)
    apply_box_uv(obj, 1.1)
    bake_bvh_ao([obj], radius_m=0.55, n_rays=20)
    fbx_out = OUT_DIR / "SM_SM_SulfurDebrisHeap_Ruined.fbx"
    export_fbx([obj], fbx_out)
    render_qa([obj], REV_DIR / "04_SulfurDebrisHeap_Ruined.png", (-3.8, -3.6, 2.4), (0.0, 0.0, 0.35), lens=42.0)

    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"[V6-RUIN] SM_SM_SulfurDebrisHeap_Ruined.fbx tris={tris:,}", flush=True)
    return {
        "name": "SM_SM_SulfurDebrisHeap_Ruined",
        "fbx": str(fbx_out),
        "nanite": True,
        "complex_collision": True,
        "colliders": None,
        "tris": tris,
    }


# =============================================================================
# 5. SM_SM_BrokenLampPost_Ruined (Leaning Unlit Lamp Post + Bent Arm + Fallen Shattered Lantern!)
# =============================================================================
def build_broken_lamp_post_ruined() -> dict:
    clear_scene()
    bm = bmesh.new()
    m_wood = make_mat("CharredTimber", (0.16, 0.13, 0.10), rough=0.88, tex_bc=SW_TEX / "T_SW_V32_Timber_BC.png", tex_n=SW_TEX / "T_SW_V32_Timber_N.png")
    m_iron = make_mat("ForgedIron",    (0.20, 0.17, 0.15), rough=0.66, metal=0.82, tex_bc=SW_TEX / "T_SW_ForgeIron_BC.png", tex_n=SW_TEX / "T_SW_ForgeIron_N.png")
    m_stone = make_mat("BasaltMasonry",(0.24, 0.24, 0.25), rough=0.88)

    # Cracked basalt footing collar (grounded to -0.15 m)
    add_box(bm, (0.0, 0.0, 0.10), (0.38, 0.38, 0.50), mat_idx=2, bevel=0.025)
    # Leaning weathered timber post (13 deg tilt, ~2.25 m tall, splintered snapped top!)
    p_bot = Vector((0.0, 0.0, 0.10))
    p_top = Vector((0.46, 0.12, 2.26))
    add_beam_between(bm, p_bot, p_top, 0.15, 0.15, mat_idx=0, bevel=0.012)
    # Splintered top cap shard
    add_box(bm, tuple(p_top + Vector((0.03, 0.01, 0.06))), (0.11, 0.08, 0.18), mat_idx=0, rot=(0.2, 0.35, 0.4), bevel=0.008)
    # Bent drooping forged-iron hanging bracket arm + iron collar strap
    arm_root = p_bot.lerp(p_top, 0.88)
    arm_mid  = arm_root + Vector((0.26, 0.04, 0.02))
    arm_tip  = arm_mid + Vector((0.18, 0.02, -0.16))  # bent downward!
    add_box(bm, tuple(arm_root), (0.19, 0.19, 0.08), mat_idx=1, rot=(0.05, 0.21, 0), bevel=0.006)
    add_beam_between(bm, arm_root, arm_mid, 0.035, 0.035, mat_idx=1, bevel=0.004)
    add_beam_between(bm, arm_mid, arm_tip, 0.030, 0.030, mat_idx=1, bevel=0.004)
    add_beam_between(bm, p_bot.lerp(p_top, 0.74), arm_mid, 0.026, 0.026, mat_idx=1, bevel=0.004)
    # Broken short chain stub hanging empty from bent tip
    add_beam_between(bm, arm_tip, arm_tip + Vector((0.0, 0.0, -0.14)), 0.018, 0.018, mat_idx=1, bevel=0.002)
    # Fallen open-frame crushed iron lantern cage lying dead in the dirt beside the post (ZERO glass, ZERO glow!)
    lan_c = Vector((0.72, 0.24, 0.11))
    xf_l = Matrix.Translation(lan_c) @ Euler((1.42, 0.18, 0.55), "XYZ").to_matrix().to_4x4()
    for lz, lr in ((-0.12, 0.11), (+0.12, 0.12)):
        vs_r = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=lr, radius2=lr * 0.85, depth=0.035,
                                     matrix=xf_l @ Matrix.Translation((0, 0, lz)))["verts"]
        for f in {f for v in vs_r for f in v.link_faces}:
            f.material_index = 1
    for k in range(4):
        ang = k * math.pi * 0.5 + 0.3
        p0 = xf_l @ Vector((math.cos(ang) * 0.09, math.sin(ang) * 0.09, -0.11))
        p1 = xf_l @ Vector((math.cos(ang) * 0.10, math.sin(ang) * 0.10, +0.11))
        add_beam_between(bm, p0, p1, 0.016, 0.016, mat_idx=1, bevel=0.002)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SM_BrokenLampPost_Ruined")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_SM_BrokenLampPost_Ruined", me)
    bpy.context.collection.objects.link(obj)
    for m in (m_wood, m_iron, m_stone):
        obj.data.materials.append(m)
    apply_box_uv(obj, 0.9)
    bake_bvh_ao([obj], radius_m=0.45, n_rays=16)
    fbx_out = OUT_DIR / "SM_SM_BrokenLampPost_Ruined.fbx"
    export_fbx([obj], fbx_out)
    render_qa([obj], REV_DIR / "05_BrokenLampPost_Ruined.png", (2.4, -3.6, 1.55), (0.34, 0.08, 1.12), lens=36.0)

    colliders = [
        {"center": [22, 6, 112], "size": [48, 42, 224]},
    ]
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"[V6-RUIN] SM_SM_BrokenLampPost_Ruined.fbx tris={tris:,}", flush=True)
    return {
        "name": "SM_SM_BrokenLampPost_Ruined",
        "fbx": str(fbx_out),
        "mat_keys": ["CharredTimber", "ForgedIron", "BasaltMasonry"],
        "nanite": False,
        "colliders": colliders,
        "tris": tris,
    }


def main():
    manifest = [
        build_calcarone_kiln_ruined(),
        build_kiln_charge_bridge_ruined(),
        build_loading_platform_ruined(),
        build_sulfur_debris_heap_ruined(),
        build_broken_lamp_post_ruined(),
    ]
    (OUT_DIR / "ruined_v6_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[V6-RUIN-ALL-DONE] Wrote {OUT_DIR / 'ruined_v6_manifest.json'} ({len(manifest)} bespoke ruined meshes)", flush=True)


if __name__ == "__main__":
    main()
