"""Step 1b (M1911DeadeyeHUD_20261227 — Pure Blender 5.1 Cycles, ZERO PIL imports!):
Render the 4 pixel-aligned orthographic transparent-film Cycles PBR passes:
  1. _pass_unlit_interior.png : Royal blued-steel recessed trough + 18K gold inner bevel rim +
                                7 oxidized antique-bronze .45 ACP CNC-lathed cartridge heads.
  2. _pass_lit_interior.png   : Royal blued-steel recessed trough + 7 24K molten-gold lit .45 ACP
                                cartridge heads with glowing extractor grooves & Round #7 raised star.
  3. _pass_unlit_jewels.png   : 3D sculpted 10-facet bottom Sheriff Star (with finial spheres) +
                                7 upper 18K gold bezel mounts with dark unlit faceted gems.
  4. _pass_lit_jewels.png     : Lit golden bottom Sheriff Star + 7 glowing faceted amber crown gems.
Also saves editable master .blend: M1911_DeadeyeHUD_Master.blend.
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeHUD_20261227")
META = json.loads((PROD / "hud_layout_meta.json").read_text(encoding="utf-8"))

CW, CH = META["canvas"]
CAP_X0, CAP_Y0, CAP_X1, CAP_Y1, CAP_W, CAP_H, CAP_CY = META["cap_px"]
ROUND_XS = META["round_xs"]
ROUND_Y = META["round_y"]
ROUND_R = META["round_r"]
PIP_Y = META["pip_y"]
PIP_R_BEZEL = META["pip_r_bezel"]
PIP_R_GEM = META["pip_r_gem"]
STAR_X = META["star_x"]
STAR_Y = META["star_y"]
STAR_R_OUT = META["star_r_out"]
STAR_R_IN = META["star_r_in"]

BUMP_STD = PROD / "headstamp_std_bump.png"
BUMP_7TH = PROD / "headstamp_7th_bump.png"
PX = 0.001  # 1 px = 1 mm


def px_to_world(x_px: float, y_px: float, z_mm: float = 0.0) -> Vector:
    return Vector(((x_px - CW * 0.5) * PX, (CH * 0.5 - y_px) * PX, z_mm * PX))


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    if any(d.type == "CUDA" for d in prefs.devices):
        for d in prefs.devices:
            d.use = (d.type == "CUDA")
        scene.cycles.device = "GPU"
except Exception:
    pass
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 6
scene.render.film_transparent = True
scene.render.resolution_x = CW
scene.render.resolution_y = CH
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Punchy"
scene.view_settings.exposure = 0.15

cam_data = bpy.data.cameras.new("HUDCam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = CW * PX
cam_data.clip_start = 0.01
cam_data.clip_end = 10.0
cam_obj = bpy.data.objects.new("HUDCam", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = Vector((0.0, 0.0, 2.0))
cam_obj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
scene.camera = cam_obj

world = bpy.data.worlds.new("HUDStudioWorld")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes; wl = world.node_tree.links; wn.clear()
w_out = wn.new("ShaderNodeOutputWorld")
w_bg = wn.new("ShaderNodeBackground")
w_bg.inputs["Color"].default_value = (0.04, 0.05, 0.07, 1.0)
w_bg.inputs["Strength"].default_value = 0.55
wl.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


def add_area_light(name, loc, target, energy, sx, sy, col):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx; ld.size_y = sy
    ld.energy = energy; ld.color = col
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = Vector(loc)
    direction = (Vector(target) - lo.location).normalized()
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lo


add_area_light("KeyTopLeft",   (-0.85,  0.95, 1.25), (0.0, 0.0, 0.0),  95.0, 1.5, 0.70, (1.00, 0.92, 0.78))
add_area_light("RimTopRight",  ( 0.95,  0.80, 0.70), (0.0, 0.0, 0.0),  72.0, 1.3, 0.50, (1.00, 0.88, 0.66))
add_area_light("CoolFillBot",  ( 0.30, -1.05, 0.95), (0.0, 0.0, 0.0),  22.0, 2.0, 0.65, (0.58, 0.72, 0.98))
add_area_light("GrazingSpec",  (-0.40,  0.55, 0.42), (0.0, 0.0, 0.0),  30.0, 2.2, 0.16, (1.00, 0.95, 0.84))


def make_pbr_mat(name, base_col, metallic, rough, coat=0.0, emit_col=None, emit_str=0.0, bump_path=None, bump_str=0.18):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; ns = nt.nodes; ls = nt.links; ns.clear()
    out = ns.new("ShaderNodeOutputMaterial")
    bsdf = ns.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base_col, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emit_col is not None and emit_str > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emit_col, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_str
    if bump_path is not None:
        tex = ns.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(bump_path), check_existing=True)
        tex.image.colorspace_settings.name = "Non-Color"
        bmp = ns.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump_str
        bmp.inputs["Distance"].default_value = 0.0025
        ls.new(tex.outputs["Color"], bmp.inputs["Height"])
        ls.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    ls.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


M_TROUGH         = make_pbr_mat("M_Trough_RoyalBlue", (0.005, 0.015, 0.044), metallic=0.68, rough=0.48, coat=0.10)
M_TROUGH_RIM     = make_pbr_mat("M_Trough_GoldInnerRim", (0.82, 0.56, 0.18), metallic=0.98, rough=0.25)
M_STAR_GOLD      = make_pbr_mat("M_SheriffStar_18K", (0.88, 0.60, 0.17), metallic=1.0, rough=0.27, coat=0.12)
M_STAR_LIT       = make_pbr_mat("M_SheriffStar_Lit", (0.98, 0.72, 0.22), metallic=1.0, rough=0.22, emit_col=(1.0, 0.64, 0.12), emit_str=0.22)
M_BEZEL_GOLD     = make_pbr_mat("M_PipBezel_18K", (0.86, 0.60, 0.20), metallic=0.98, rough=0.24)

M_CASE_UNLIT_STD = make_pbr_mat("M_Case_Unlit_Std", (0.20, 0.150, 0.082), metallic=0.90, rough=0.38, bump_path=BUMP_STD, bump_str=0.42)
M_CASE_UNLIT_7TH = make_pbr_mat("M_Case_Unlit_7th", (0.24, 0.175, 0.095), metallic=0.92, rough=0.35, bump_path=BUMP_7TH, bump_str=0.44)
M_GROOVE_UNLIT   = make_pbr_mat("M_Groove_Unlit",   (0.038, 0.028, 0.016), metallic=0.85, rough=0.52)
M_PRIMER_UNLIT   = make_pbr_mat("M_Primer_Unlit",   (0.26, 0.190, 0.102), metallic=0.92, rough=0.32)

M_CASE_LIT_STD   = make_pbr_mat("M_Case_Lit_Std",   (0.95, 0.66, 0.18), metallic=1.0, rough=0.22, coat=0.18, emit_col=(1.0, 0.60, 0.10), emit_str=0.09, bump_path=BUMP_STD, bump_str=0.50)
M_CASE_LIT_7TH   = make_pbr_mat("M_Case_Lit_7th",   (0.98, 0.72, 0.22), metallic=1.0, rough=0.20, coat=0.22, emit_col=(1.0, 0.66, 0.14), emit_str=0.14, bump_path=BUMP_7TH, bump_str=0.52)
M_GROOVE_LIT     = make_pbr_mat("M_Groove_Lit",     (0.22, 0.095, 0.014), metallic=0.92, rough=0.34, emit_col=(1.0, 0.44, 0.05), emit_str=0.28)
M_PRIMER_LIT     = make_pbr_mat("M_Primer_Lit",     (1.00, 0.80, 0.30), metallic=0.96, rough=0.16, coat=0.32, emit_col=(1.0, 0.72, 0.20), emit_str=0.42)
M_STAR7_LIT      = make_pbr_mat("M_Star7_Lit",      (1.00, 0.86, 0.44), metallic=1.0, rough=0.15, emit_col=(1.0, 0.78, 0.26), emit_str=0.62)
M_STAR7_UNLIT    = make_pbr_mat("M_Star7_Unlit",    (0.45, 0.33, 0.15), metallic=0.95, rough=0.26)

M_GEM_UNLIT      = make_pbr_mat("M_Gem_Unlit",      (0.035, 0.038, 0.050), metallic=0.20, rough=0.14, coat=0.85)
M_GEM_LIT        = make_pbr_mat("M_Gem_Lit",        (1.00, 0.62, 0.10), metallic=0.05, rough=0.10, coat=1.00, emit_col=(1.0, 0.62, 0.10), emit_str=1.85)


def make_pill_pts(w_px, h_px, segs=36):
    r = h_px * 0.5
    half_s = max(0.0, w_px * 0.5 - r)
    pts = []
    for i in range(segs + 1):
        a = -math.pi * 0.5 + math.pi * (i / segs)
        pts.append((half_s + r * math.cos(a), r * math.sin(a)))
    for i in range(segs + 1):
        a = math.pi * 0.5 + math.pi * (i / segs)
        pts.append((-half_s + r * math.cos(a), r * math.sin(a)))
    return pts


def build_royal_blued_trough():
    bm = bmesh.new()
    # Stay strictly nestled inside the Baroque inner gold frame (never poke below bottom rail!)
    pts_rim = make_pill_pts(CAP_W - 6.0,  CAP_H - 12.0, 32)
    pts_mid = make_pill_pts(CAP_W - 18.0, CAP_H - 24.0, 32)
    pts_in  = make_pill_pts(CAP_W - 34.0, CAP_H - 40.0, 32)
    n = len(pts_rim)
    ctr = px_to_world(CW * 0.5, CAP_CY, 0.0)
    vr = [bm.verts.new(ctr + Vector((x * PX, y * PX,  0.003))) for x, y in pts_rim]
    vm = [bm.verts.new(ctr + Vector((x * PX, y * PX,  0.000))) for x, y in pts_mid]
    vi = [bm.verts.new(ctr + Vector((x * PX, y * PX, -0.015))) for x, y in pts_in]
    vc = bm.verts.new(ctr + Vector((0.0, 0.0, -0.017)))
    for i in range(n):
        j = (i + 1) % n
        f0 = bm.faces.new([vr[i], vr[j], vm[j], vm[i]]); f0.smooth = True; f0.material_index = 1
        f1 = bm.faces.new([vm[i], vm[j], vi[j], vi[i]]); f1.smooth = True; f1.material_index = 0
        f2 = bm.faces.new([vi[i], vi[j], vc]);           f2.smooth = True; f2.material_index = 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("HUD_RoyalTrough")
    bm.to_mesh(me); bm.free()
    me.materials.append(M_TROUGH)
    me.materials.append(M_TROUGH_RIM)
    o = bpy.data.objects.new("HUD_RoyalTrough", me)
    bpy.context.collection.objects.link(o)
    return o


def build_3d_sheriff_star(name, cx_px, cy_px, r_out_px, r_in_px, z_base_mm, z_peak_mm, mat, with_finials=True):
    bm = bmesh.new()
    ctr = px_to_world(cx_px, cy_px, z_base_mm)
    v_peak = bm.verts.new(ctr + Vector((0.0, 0.0, (z_peak_mm - z_base_mm) * PX)))
    ring = []
    for k in range(10):
        ang = math.pi * 0.5 + k * math.pi / 5.0
        r = (r_out_px if k % 2 == 0 else r_in_px) * PX
        ring.append(bm.verts.new(ctr + Vector((r * math.cos(ang), r * math.sin(ang), 0.0))))
    for k in range(10):
        kn = (k + 1) % 10
        bm.faces.new([v_peak, ring[k], ring[kn]]).smooth = False
    ring_b = [bm.verts.new(v.co + Vector((0.0, 0.0, -5.0 * PX))) for v in ring]
    for k in range(10):
        kn = (k + 1) % 10
        bm.faces.new([ring[k], ring_b[k], ring_b[kn], ring[kn]]).smooth = False
    if with_finials:
        for k in range(0, 10, 2):
            ang = math.pi * 0.5 + k * math.pi / 5.0
            r = (r_out_px + 2.5) * PX
            pos = ctr + Vector((r * math.cos(ang), r * math.sin(ang), 3.0 * PX))
            ret = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=6.8 * PX, matrix=Matrix.Translation(pos))
            for v in ret["verts"]:
                for f in v.link_faces:
                    f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def build_3d_cartridge_head(idx: int, cx_px: float, cy_px: float, is_7th: bool):
    prof = [
        (1.00, -4.0, 0),
        (1.00,  4.0, 0),
        (0.96,  8.5, 0),
        (0.84,  9.2, 0),
        (0.80,  6.5, 1),
        (0.76,  1.2, 1),
        (0.68,  1.2, 1),
        (0.64,  6.5, 0),
        (0.60,  8.6, 0),
        (0.39,  8.6, 0),
        (0.36,  4.2, 1),
        (0.33,  4.2, 2),
        (0.31,  8.0, 2),
        (0.24, 10.6, 2),
        (0.14, 12.1, 2),
        (0.05, 12.6, 2),
    ]
    segs = 96
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    ctr = px_to_world(cx_px, cy_px, -10.0)
    rings = []
    for rf, zm, mi in prof:
        r = rf * ROUND_R * PX
        ring = [bm.verts.new(ctr + Vector((r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs), zm * PX))) for k in range(segs)]
        rings.append((ring, mi))
    v_tip = bm.verts.new(ctr + Vector((0.0, 0.0, 12.8 * PX)))

    for ri in range(len(rings) - 1):
        r0, _ = rings[ri]
        r1, m1 = rings[ri + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])
            f.material_index = m1
            f.smooth = True
    r_last, _ = rings[-1]
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new([r_last[k], r_last[kn], v_tip])
        f.material_index = 2
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    inv_d = 1.0 / (2.0 * ROUND_R * PX)
    for f in bm.faces:
        for lp in f.loops:
            dv = lp.vert.co - ctr
            lp[uv_lay].uv = (0.5 + dv.x * inv_d, 0.5 + dv.y * inv_d)

    me = bpy.data.meshes.new(f"HUD_Round_{idx}")
    bm.to_mesh(me); bm.free()
    me.materials.append(M_CASE_UNLIT_7TH if is_7th else M_CASE_UNLIT_STD)
    me.materials.append(M_GROOVE_UNLIT)
    me.materials.append(M_PRIMER_UNLIT)
    o = bpy.data.objects.new(f"HUD_Round_{idx}", me)
    bpy.context.collection.objects.link(o)

    star7 = None
    if is_7th:
        star7 = build_3d_sheriff_star(
            "HUD_Round7_MiniStar", cx_px, cy_px,
            r_out_px=21.5, r_in_px=9.0, z_base_mm=2.2, z_peak_mm=5.8,
            mat=M_STAR7_UNLIT, with_finials=False,
        )
    return o, star7


def build_3d_crown_pip(idx: int, cx_px: float, cy_px: float):
    bm_b = bmesh.new()
    segs = 48
    ctr = px_to_world(cx_px, cy_px, 4.0)
    prof_b = [(1.0, -4.0), (1.0, 2.5), (0.86, 6.2), (0.72, 6.2), (0.64, 1.5)]
    rings = []
    for rf, zm in prof_b:
        r = rf * PIP_R_BEZEL * PX
        rings.append([bm_b.verts.new(ctr + Vector((r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs), zm * PX))) for k in range(segs)])
    for ri in range(len(rings) - 1):
        for k in range(segs):
            kn = (k + 1) % segs
            bm_b.faces.new([rings[ri][k], rings[ri][kn], rings[ri + 1][kn], rings[ri + 1][k]]).smooth = True
    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    me_b = bpy.data.meshes.new(f"HUD_PipBezel_{idx}"); bm_b.to_mesh(me_b); bm_b.free()
    me_b.materials.append(M_BEZEL_GOLD)
    ob_b = bpy.data.objects.new(f"HUD_PipBezel_{idx}", me_b)
    bpy.context.collection.objects.link(ob_b)

    bm_g = bmesh.new()
    g_segs = 8
    r_girdle = PIP_R_GEM * PX
    r_table = PIP_R_GEM * 0.56 * PX
    v_girdle = [bm_g.verts.new(ctr + Vector((r_girdle * math.cos(2 * math.pi * k / g_segs + math.pi / 8),
                                             r_girdle * math.sin(2 * math.pi * k / g_segs + math.pi / 8), 2.5 * PX))) for k in range(g_segs)]
    v_table  = [bm_g.verts.new(ctr + Vector((r_table * math.cos(2 * math.pi * k / g_segs + math.pi / 8),
                                             r_table * math.sin(2 * math.pi * k / g_segs + math.pi / 8), 7.8 * PX))) for k in range(g_segs)]
    v_top = bm_g.verts.new(ctr + Vector((0.0, 0.0, 8.6 * PX)))
    for k in range(g_segs):
        kn = (k + 1) % g_segs
        bm_g.faces.new([v_girdle[k], v_girdle[kn], v_table[kn], v_table[k]]).smooth = False
        bm_g.faces.new([v_table[k], v_table[kn], v_top]).smooth = False
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    me_g = bpy.data.meshes.new(f"HUD_PipGem_{idx}"); bm_g.to_mesh(me_g); bm_g.free()
    me_g.materials.append(M_GEM_UNLIT)
    ob_g = bpy.data.objects.new(f"HUD_PipGem_{idx}", me_g)
    bpy.context.collection.objects.link(ob_g)
    return ob_b, ob_g


trough_obj = build_royal_blued_trough()
star_obj = build_3d_sheriff_star("HUD_BottomSheriffStar", STAR_X, STAR_Y, STAR_R_OUT, STAR_R_IN, 4.0, 12.5, M_STAR_GOLD, with_finials=True)

round_objs = []
star7_obj = None
pip_bezel_objs = []
pip_gem_objs = []
for i, rx in enumerate(ROUND_XS):
    ro, s7 = build_3d_cartridge_head(i, rx, ROUND_Y, is_7th=(i == 6))
    round_objs.append(ro)
    if s7:
        star7_obj = s7
    pb, pg = build_3d_crown_pip(i, rx, PIP_Y)
    pip_bezel_objs.append(pb)
    pip_gem_objs.append(pg)

bpy.ops.wm.save_as_mainfile(filepath=str(PROD / "M1911_DeadeyeHUD_Master.blend"))


def render_still(out_path: Path):
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {out_path.name}", flush=True)


# PASS 1: Trough + 7 unlit bullets
star_obj.hide_render = True
for o in pip_bezel_objs + pip_gem_objs:
    o.hide_render = True
render_still(PROD / "_pass_unlit_interior.png")

# PASS 2: Trough + 7 lit molten-gold bullets + lit star7
for i, ro in enumerate(round_objs):
    ro.data.materials[0] = M_CASE_LIT_7TH if i == 6 else M_CASE_LIT_STD
    ro.data.materials[1] = M_GROOVE_LIT
    ro.data.materials[2] = M_PRIMER_LIT
if star7_obj:
    star7_obj.data.materials[0] = M_STAR7_LIT
render_still(PROD / "_pass_lit_interior.png")

# PASS 3: Bottom 3D sheriff star + 7 gold bezels + unlit gems
trough_obj.hide_render = True
for ro in round_objs:
    ro.hide_render = True
if star7_obj:
    star7_obj.hide_render = True
star_obj.hide_render = False
for o in pip_bezel_objs + pip_gem_objs:
    o.hide_render = False
render_still(PROD / "_pass_unlit_jewels.png")

# PASS 4: Lit bottom 3D sheriff star + 7 glowing faceted amber gems
star_obj.data.materials[0] = M_STAR_LIT
for pg in pip_gem_objs:
    pg.data.materials[0] = M_GEM_LIT
render_still(PROD / "_pass_lit_jewels.png")
print("STEP1B_BLENDER_3D_RENDER_COMPLETE", flush=True)
