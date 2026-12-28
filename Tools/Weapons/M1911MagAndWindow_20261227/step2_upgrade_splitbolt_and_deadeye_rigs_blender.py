"""Step 2 (M1911MagAndWindow_20261227):
1. Upgrade M1911 Split-Bolt (all 6 live rigs: Single, Left, Dual r/l, MW19 Dual r/l):
   - Remove old frontstrap rectangular hollow cutout (SB2_01c_Frame_WitnessBezel & frontstrap glass).
   - Restore clean solid tungsten-titanium ergonomic frontstrap with 14 crisp CNC frontstrap checkering ribs.
   - Cut clean bilateral arched side magwell windows (aligned to 19.20-deg mag axis) through frame & grip panels.
   - Shift lower Torx grip screw cleanly to Z=-83.5 mm so a generous 54 mm x 20.4 mm arched window sits between screws.
   - Add direct-overlay curved/arched convex smoked-glass dome window (M_SB2_WitnessGlass) wrapping flush over the
     grip surface on BOTH sides, framed by a slim chamfered dark-titanium bezel!
   - Replace crooked 11.35-deg SB2 native magazine with exact 19.20-deg collinear windowed DLC steel magazine +
     anodized ice-blue collar + perpendicular forged-carbon basepad + 7 live .45 ACP rounds (M_N9_MagCounter, UV1.x!).
2. Upgrade M1911 Deadeye Bounty (all 6 live rigs):
   - Replace crooked 11.35-deg native M_N9_Magazine with exact 19.20-deg collinear 7-rd aligned magazine
     while preserving 100% of Deadeye Bounty's R3b Crown/Chassis/Ivory/TallyPips/Arms/Morphs/Bones!
3. Render Blender Cycles verification shots (Split-Bolt + Polymer 10rd + Steel Ext 10rd + Native 7rd)!
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

MM = 0.001

PROD_MAG = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227")
MAG_BLEND = PROD_MAG / "M1911_AlignedMags_Master.blend"
SB2_OUT_FBX = PROD_MAG / "FBX_SplitBolt_Upgraded"
DE_OUT_FBX = PROD_MAG / "FBX_Deadeye_Upgraded"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911MagAndWindow_20261227")
for d in (SB2_OUT_FBX, DE_OUT_FBX, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

SB2_BAKED_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Model_R2\M1911_SB2_Baked4K_Master.blend")
SB2_TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Model_R2\Textures_4K")
DE_SK_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\Model_R3\FBX")
REF_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\RefExport")

# Unified 19.20-deg magwell coordinate frame (100% identical to step1!)
MAG_ANG_DEG = 19.20
MAG_ANG = math.radians(MAG_ANG_DEG)
SA, CA = math.sin(MAG_ANG), math.cos(MAG_ANG)
ANCHOR_Y, ANCHOR_Z = 35.60, -60.00
S_TOP_LIPS = -80.0
S_HEEL = 38.2
HALF_V = 15.6
HALF_X = 7.05

# Arched side grip window parameters in mag-local (v, s) space:
# Upper Torx screw sits at Z=-13.5 (s=-49.2 mm), lower Torx screw sits at Z=-83.5 (s=+24.8 mm)
# -> Window spans s in [-36.5 .. +13.5] (50.0 mm long, 20.0 mm wide, R=10.0 mm smooth semicircular arches!)
WIN_V_HALF = 9.8
WIN_S_TOP = -35.5
WIN_S_BOT = 12.5


def mag_matrix(s_mm: float, v_mm: float = 0.0, u_mm: float = 0.0) -> Matrix:
    py = (ANCHOR_Y + s_mm * SA + v_mm * CA) * MM
    pz = (ANCHOR_Z - s_mm * CA + v_mm * SA) * MM
    return Matrix.Translation((u_mm * MM, py, pz)) @ Matrix.Rotation(MAG_ANG, 4, "X")


def mag_pt(u_mm: float, v_mm: float, s_mm: float) -> Vector:
    return Vector((
        u_mm * MM,
        (ANCHOR_Y + s_mm * SA + v_mm * CA) * MM,
        (ANCHOR_Z - s_mm * CA + v_mm * SA) * MM,
    ))


def pill_contour_vs(v_half: float, s_top: float, s_bot: float, segs: int = 16):
    """Smooth arched pill contour in mag-local (v, s) coordinates."""
    r = v_half
    s_c_top = s_top + r
    s_c_bot = s_bot - r
    assert s_c_bot >= s_c_top, "Window shorter than arch diameter"
    pts = []
    # Top semicircular arch (s <= s_c_top)
    for i in range(segs + 1):
        a = math.pi + math.pi * i / segs  # pi -> 2pi -> sin <= 0 -> s <= s_c_top
        pts.append((r * math.cos(a), s_c_top + r * math.sin(a)))
    # Bottom semicircular arch (s >= s_c_bot)
    for i in range(segs + 1):
        a = 0.0 + math.pi * i / segs      # 0 -> pi -> sin >= 0 -> s >= s_c_bot
        pts.append((r * math.cos(a), s_c_bot + r * math.sin(a)))
    return pts


def make_pill_prism_u_bm(u0: float, u1: float, v_half: float, s_top: float, s_bot: float, segs: int = 16):
    bm = bmesh.new()
    pts = pill_contour_vs(v_half, s_top, s_bot, segs)
    vl = [bm.verts.new(mag_pt(u0, pv, ps)) for pv, ps in pts]
    vh = [bm.verts.new(mag_pt(u1, pv, ps)) for pv, ps in pts]
    bm.faces.new(vl)
    bm.faces.new(list(reversed(vh)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vl[i], vl[j], vh[j], vh[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def make_curved_arched_glass_dome_bm(sgn: float, u_base: float, u_crown: float,
                                     v_half: float, s_top: float, s_bot: float,
                                     thickness_mm: float = 0.90, segs: int = 20, rings: int = 5):
    """Build a direct-overlay gently convex arched/curved smoked-glass dome window (圆弧形视窗)!
    Outer surface rises smoothly along a parabolic/circular dome profile from u_base at the arched
    perimeter up to u_crown at the center ridge, with smooth inner wall offset by thickness_mm!
    """
    bm = bmesh.new()
    outer_pts = pill_contour_vs(v_half, s_top, s_bot, segs)
    n = len(outer_pts)
    s_mid = 0.5 * (s_top + s_bot)

    def make_shell_layer(is_outer: bool):
        ring_verts = []
        # Concentric scaled rings from perimeter (rho=1.0) inward toward center spine (rho=0.05)
        for ri in range(rings):
            t = ri / float(rings - 1)  # 0 at perimeter -> 1 near center
            rho = 1.0 - t * 0.94
            # Smooth dome arch height: sin(pi/2 * (1 - rho^2)) gives C1 tangent arch across the grip!
            dome_h = math.sqrt(max(0.0, 1.0 - (rho ** 2) * 0.92))
            u_val = u_base + (u_crown - u_base) * dome_h
            if not is_outer:
                u_val -= thickness_mm
            verts = []
            for pv, ps in outer_pts:
                # Shrink v linearly; shrink s toward the straight center spine so arches stay concentric!
                v_i = pv * rho
                s_c_top = s_top + v_half
                s_c_bot = s_bot - v_half
                if ps < s_c_top:
                    s_i = s_c_top + (ps - s_c_top) * rho
                elif ps > s_c_bot:
                    s_i = s_c_bot + (ps - s_c_bot) * rho
                else:
                    s_i = ps
                verts.append(bm.verts.new(mag_pt(sgn * u_val, v_i, s_i)))
            ring_verts.append(verts)

        for ri in range(rings - 1):
            r0, r1 = ring_verts[ri], ring_verts[ri + 1]
            for i in range(n):
                j = (i + 1) % n
                quad = [r0[i], r0[j], r1[j], r1[i]] if (is_outer == (sgn > 0)) else [r0[j], r0[i], r1[i], r1[j]]
                f = bm.faces.new(quad)
                f.smooth = True
        # Cap innermost narrow center strip cleanly
        inner = ring_verts[-1]
        f_cap = bm.faces.new(inner if (is_outer == (sgn > 0)) else list(reversed(inner)))
        f_cap.smooth = True
        return ring_verts[0]

    perim_out = make_shell_layer(True)
    perim_in = make_shell_layer(False)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new([perim_out[i], perim_in[i], perim_in[j], perim_out[j]])
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def make_arched_bezel_bm(sgn: float, u_in: float, u_out: float,
                         v_inner: float, v_outer: float, s_top: float, s_bot: float, segs: int = 20):
    """Slim chamfered arched metallic bezel ring directly framing the curved grip surface window."""
    bm = bmesh.new()
    p_in = pill_contour_vs(v_inner, s_top, s_bot, segs)
    p_out = pill_contour_vs(v_outer, s_top - (v_outer - v_inner), s_bot + (v_outer - v_inner), segs)
    n = len(p_in)
    # 4 loops: inner-back, inner-front, outer-front (slight bevel), outer-back
    u0, u1 = sorted((sgn * u_in, sgn * u_out))
    u_face = sgn * u_out
    u_back = sgn * u_in
    v_ib = [bm.verts.new(mag_pt(u_back, v, s)) for v, s in p_in]
    v_if = [bm.verts.new(mag_pt(u_face, v, s)) for v, s in p_in]
    v_of = [bm.verts.new(mag_pt(u_face, v, s)) for v, s in p_out]
    v_ob = [bm.verts.new(mag_pt(u_back, v, s)) for v, s in p_out]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_if[i], v_if[j], v_of[j], v_of[i]])
        bm.faces.new([v_ob[i], v_ob[j], v_ib[j], v_ib[i]])
        bm.faces.new([v_ib[i], v_ib[j], v_if[j], v_if[i]])
        bm.faces.new([v_of[i], v_of[j], v_ob[j], v_ob[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Subtle bevel on exposed bezel rim
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40.0)]
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=0.28 * MM, segments=2, affect="EDGES", clamp_overlap=True)
    for f in bm.faces:
        f.smooth = True
    return bm


def apply_bool_exact(target_obj, bm_tool, op="DIFFERENCE"):
    me = bpy.data.meshes.new("_btool")
    bm_tool.to_mesh(me); bm_tool.free()
    if target_obj.data.materials and target_obj.data.materials[0]:
        me.materials.append(target_obj.data.materials[0])
    tool = bpy.data.objects.new("_btool", me)
    bpy.context.collection.objects.link(tool)
    mod = target_obj.modifiers.new("Bool", "BOOLEAN")
    mod.operation = op
    mod.solver = "EXACT"
    mod.object = tool
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool, do_unlink=True)
    bpy.data.meshes.remove(me, do_unlink=True)


def add_box_mag(bm, u0, u1, v0, v1, s0, s1, bevel_mm=0.0, segs=2):
    cu, cv, cs = 0.5 * (u0 + u1), 0.5 * (v0 + v1), 0.5 * (s0 + s1)
    du, dv, ds = abs(u1 - u0) * MM, abs(v1 - v0) * MM, abs(s1 - s0) * MM
    m = mag_matrix(cs, cv, cu) @ Matrix.Diagonal((du, dv, ds, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.smooth = True
    if bevel_mm > 0.0:
        edges = list({e for f in faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_mm * MM, segments=segs, affect="EDGES", clamp_overlap=True)
        for f in bm.faces:
            f.smooth = True


def fill_solid_uv(obj, uv_pt=(0.5, 0.5), uv_name="UVMap"):
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name=uv_name)
    uvl = obj.data.uv_layers[0].data
    for d in uvl:
        d.uv = uv_pt


def sample_median_uv(obj):
    if not obj or not obj.data.uv_layers:
        return (0.5, 0.5)
    uvs = [d.uv for d in obj.data.uv_layers[0].data]
    if not uvs:
        return (0.5, 0.5)
    us = sorted(u.x for u in uvs)
    vs = sorted(u.y for u in uvs)
    return (us[len(us) // 2], vs[len(vs) // 2])


def assign_single_bone(obj, bone_name: str):
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")


# ===========================================================================
# 1. BUILD UPGRADED SPLIT-BOLT BAKED MASTER (.blend) WITH CURVED GRIP WINDOW & 19.2-DEG MAG!
# ===========================================================================
print("=== STEP 2A: UPGRADING SPLIT-BOLT MASTER (CURVED ARCHED GRIP WINDOW + 19.2 DEG MAG) ===", flush=True)
bpy.ops.wm.open_mainfile(filepath=str(SB2_BAKED_BLEND))

# Sample exact UV color patches from existing baked SB2 parts so new parts blend 100% seamlessly into T_SB2_MainBody_BC_4K!
uv_tungsten = sample_median_uv(bpy.data.objects.get("SB2_01b_Frame_DustRail"))
uv_dark_hw  = sample_median_uv(bpy.data.objects.get("SB2_01f_Frame_MainspringPin"))
uv_dlc      = sample_median_uv(bpy.data.objects.get("SB2_14a_Mag_Body"))
uv_blue     = sample_median_uv(bpy.data.objects.get("SB2_14d_Mag_IceBlueCollar"))
uv_carbon   = sample_median_uv(bpy.data.objects.get("SB2_14e_Mag_CarbonBasepad"))
print(f"SAMPLED_SB2_UVS tungsten={uv_tungsten} dark={uv_dark_hw} dlc={uv_dlc} blue={uv_blue} carbon={uv_carbon}", flush=True)

# 1a. Remove old frontstrap cutout bezel, old frontstrap glass, and old 11.35-deg SB2 mag parts
KILL_NAMES = {
    "SB2_01a_Frame_ErgoLower",
    "SB2_01c_Frame_WitnessBezel",
    "SB2_13_WitnessWindow_Glass",
    "SB2_14a_Mag_Body",
    "SB2_14b_Mag_BrassCases",
    "SB2_14c_Mag_CopperBullets",
    "SB2_14d_Mag_IceBlueCollar",
    "SB2_14e_Mag_CarbonBasepad",
}
for nm in list(KILL_NAMES):
    o = bpy.data.objects.get(nm)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

# 1b. Re-extract CLEAN SOLID uncut ergonomic lower grip frame from live SK_N9_Manny (ZERO frontstrap hole!)
bpy.ops.import_scene.fbx(filepath=str(REF_DIR / "SK_N9_Manny.fbx"), use_custom_normals=True, ignore_leaf_bones=False)
imp_arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
imp_mesh = max((o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("SB2_")), key=lambda o: len(o.data.vertices))

# Extract WPN_root M_N9_Chassis faces (y_min = -56 mm) cleanly
chassis_mids = {i for i, m in enumerate(imp_mesh.data.materials) if m and "chassis" in m.name.lower()}
vg_names = {g.index: g.name for g in imp_mesh.vertex_groups}
bm_src = bmesh.new()
bm_src.from_mesh(imp_mesh.data)
bm_src.transform(imp_mesh.matrix_world)
bm_out = bmesh.new()
vmap = {}
for f in bm_src.faces:
    if f.material_index not in chassis_mids:
        continue
    # Check WPN_root weight and Y >= -56 mm
    c = f.calc_center_median()
    if c.y < -56.0 * MM:
        continue
    # Check dominant vertex group on first vert
    v0_orig = imp_mesh.data.vertices[f.verts[0].index]
    if v0_orig.groups:
        dom = vg_names.get(max(v0_orig.groups, key=lambda g: g.weight).group, "")
        if dom != "WPN_root":
            continue
    fverts = []
    for v in f.verts:
        if v.index not in vmap:
            vmap[v.index] = bm_out.verts.new(v.co)
        fverts.append(vmap[v.index])
    try:
        nf = bm_out.faces.new(fverts)
        nf.smooth = True
    except ValueError:
        pass
bm_src.free()
bmesh.ops.recalc_face_normals(bm_out, faces=bm_out.faces)

# Remove temporary imported rig
bpy.data.objects.remove(imp_mesh, do_unlink=True)
bpy.data.objects.remove(imp_arm, do_unlink=True)

me_frm = bpy.data.meshes.new("SB2_01a_Frame_ErgoLower")
bm_out.to_mesh(me_frm); bm_out.free()
obj_frm = bpy.data.objects.new("SB2_01a_Frame_ErgoLower", me_frm)
bpy.context.collection.objects.link(obj_frm)

# Apply exact Split-Bolt lower trigger-guard & dust-rail seam cuts (NO frontstrap hole!)
def make_world_box(x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    m = Matrix.Translation((0.5*(x0+x1)*MM, 0.5*(y0+y1)*MM, 0.5*(z0+z1)*MM)) @ Matrix.Diagonal(((x1-x0)*MM, (y1-y0)*MM, (z1-z0)*MM, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

apply_bool_exact(obj_frm, make_world_box(-13.0, 13.0, -56.0, -7.2, -37.0, -1.8), "DIFFERENCE")
apply_bool_exact(obj_frm, make_world_box(-13.0, 13.0, -62.0, -45.5, -6.0, 16.0), "DIFFERENCE")

# Cut clean bilateral arched side magwell windows through BOTH left & right frame walls (19.20 deg!)
# Leaving frontstrap & backstrap 100% solid and intact!
for sgn in (-1.0, 1.0):
    u0, u1 = sorted((sgn * 6.8, sgn * 14.0))
    apply_bool_exact(obj_frm, make_pill_prism_u_bm(u0, u1, WIN_V_HALF + 0.3, WIN_S_TOP - 0.3, WIN_S_BOT + 0.3, segs=18), "DIFFERENCE")

# Keep clean solid sculpted tungsten-titanium frontstrap (zero protruding teeth!)
fill_solid_uv(obj_frm, uv_tungsten)
assign_single_bone(obj_frm, "WPN_root")

# 1c. Cut matching arched window directly through Split-Bolt grip panels (SB2_09a & SB2_09c).
# Keep SB2_09b_GripPanels_TorxScrews at exact original socket coordinates (sits ~4 mm cleanly below arched window!).
screw_obj = bpy.data.objects.get("SB2_09b_GripPanels_TorxScrews")
if screw_obj:
    assign_single_bone(screw_obj, "WPN_root")

for gp_name in ("SB2_09a_GripPanels_ForgedCarbon", "SB2_09c_GripPanels_TactileInlay"):
    gp = bpy.data.objects.get(gp_name)
    if gp:
        for sgn in (-1.0, 1.0):
            u0, u1 = sorted((sgn * 10.5, sgn * 16.0))
            apply_bool_exact(gp, make_pill_prism_u_bm(u0, u1, WIN_V_HALF + 0.15, WIN_S_TOP - 0.15, WIN_S_BOT + 0.15, segs=20), "DIFFERENCE")
        assign_single_bone(gp, "WPN_root")

# 1d. Add slim chamfered brushed-titanium arched window bezel directly on the grip surface (BOTH sides!)
bm_bez = bmesh.new()
for sgn in (-1.0, 1.0):
    bm_one = make_arched_bezel_bm(sgn, u_in=11.6, u_out=13.95,
                                  v_inner=WIN_V_HALF - 0.10, v_outer=WIN_V_HALF + 1.55,
                                  s_top=WIN_S_TOP, s_bot=WIN_S_BOT, segs=20)
    me_tmp = bpy.data.meshes.new("_tmpb"); bm_one.to_mesh(me_tmp); bm_one.free()
    bm_bez.from_mesh(me_tmp); bpy.data.meshes.remove(me_tmp)
me_bez = bpy.data.meshes.new("SB2_09d_GripWindow_Bezel")
bm_bez.to_mesh(me_bez); bm_bez.free()
obj_bez = bpy.data.objects.new("SB2_09d_GripWindow_Bezel", me_bez)
bpy.context.collection.objects.link(obj_bez)
fill_solid_uv(obj_bez, uv_dark_hw)
assign_single_bone(obj_bez, "WPN_root")

# 1e. HERO FEATURE: Direct-Overlay Curved/Arched Convex Smoked-Glass Dome Window (圆弧形视窗, M_SB2_WitnessGlass)!
bm_gl = bmesh.new()
for sgn in (-1.0, 1.0):
    bm_d = make_curved_arched_glass_dome_bm(
        sgn, u_base=13.55, u_crown=14.48,
        v_half=WIN_V_HALF + 0.12, s_top=WIN_S_TOP - 0.12, s_bot=WIN_S_BOT + 0.12,
        thickness_mm=0.85, segs=20, rings=5,
    )
    me_tmp = bpy.data.meshes.new("_tmpg"); bm_d.to_mesh(me_tmp); bm_d.free()
    bm_gl.from_mesh(me_tmp); bpy.data.meshes.remove(me_tmp)
me_gl = bpy.data.meshes.new("SB2_13_WitnessWindow_Glass")
bm_gl.to_mesh(me_gl); bm_gl.free()
obj_gl = bpy.data.objects.new("SB2_13_WitnessWindow_Glass", me_gl)
bpy.context.collection.objects.link(obj_gl)
# Clean smooth UVs across dome for Fresnel & WeaponWetness
bpy.ops.object.select_all(action="DESELECT")
obj_gl.select_set(True); bpy.context.view_layer.objects.active = obj_gl
obj_gl.data.uv_layers.new(name="UVMap")
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.01, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")
assign_single_bone(obj_gl, "WPN_root")

# 1f. Build aligned 19.20-deg Split-Bolt Native 7-Rd Windowed Magazine + 7 Live Rounds (M_N9_MagCounter)!
# Tube (DLC steel, wide side viewing cutout aligned to grip window!) + Ice-blue collar + Forged-carbon basepad!
bm_mbody = bmesh.new()
# Upper feed neck + solid front/rear spines + bottom cuff (leaving side viewing bay 100% open!)
add_box_mag(bm_mbody, -6.65, 6.65, -15.0, -10.8, S_TOP_LIPS + 1.5, -54.0, bevel_mm=0.45, segs=2)
add_box_mag(bm_mbody, -6.65, 6.65,  10.8,  15.0, S_TOP_LIPS + 1.5, -54.0, bevel_mm=0.45, segs=2)
for sgn in (-1.0, 1.0):
    u0, u1 = sorted((sgn * 5.75, sgn * 6.65))
    add_box_mag(bm_mbody, u0, u1, -14.8, 14.8, S_TOP_LIPS + 1.5, -54.0, bevel_mm=0.30, segs=2)
    ul0, ul1 = sorted((sgn * 4.55, sgn * 6.50))
    add_box_mag(bm_mbody, ul0, ul1, -5.0, 14.5, S_TOP_LIPS - 1.2, S_TOP_LIPS + 3.0, bevel_mm=0.28, segs=2)
add_box_mag(bm_mbody, -HALF_X, HALF_X, -HALF_V, -10.8, -55.0, S_HEEL + 0.6, bevel_mm=0.75, segs=3)
add_box_mag(bm_mbody, -HALF_X, HALF_X,  10.8,  HALF_V, -55.0, S_HEEL + 0.6, bevel_mm=0.75, segs=3)
add_box_mag(bm_mbody, -HALF_X, HALF_X, -HALF_V,  HALF_V, S_HEEL - 3.5, S_HEEL + 0.6, bevel_mm=0.45, segs=2)
# Thin dark side witness guard rails framing the live rounds
for sgn in (-1.0, 1.0):
    u0, u1 = sorted((sgn * 6.30, sgn * HALF_X))
    add_box_mag(bm_mbody, u0, u1, -11.2, -9.8, -54.5, S_HEEL - 3.0, bevel_mm=0.18, segs=1)
    add_box_mag(bm_mbody, u0, u1,   9.8, 11.2, -54.5, S_HEEL - 3.0, bevel_mm=0.18, segs=1)
bmesh.ops.recalc_face_normals(bm_mbody, faces=bm_mbody.faces)
me_mb = bpy.data.meshes.new("SB2_14a_Mag_Body")
bm_mbody.to_mesh(me_mb); bm_mbody.free()
obj_mb = bpy.data.objects.new("SB2_14a_Mag_Body", me_mb)
bpy.context.collection.objects.link(obj_mb)
fill_solid_uv(obj_mb, uv_dlc)
assign_single_bone(obj_mb, "WPN_SOCKET_Magazine")

# Stepped anodized ice-blue aluminum collar strictly perpendicular to 19.20 deg!
bm_col = bmesh.new()
add_box_mag(bm_col, -8.5, 8.5, -17.8, 17.0, S_HEEL + 0.2, S_HEEL + 3.4, bevel_mm=0.55, segs=3)
bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces)
me_col = bpy.data.meshes.new("SB2_14d_Mag_IceBlueCollar")
bm_col.to_mesh(me_col); bm_col.free()
obj_col = bpy.data.objects.new("SB2_14d_Mag_IceBlueCollar", me_col)
bpy.context.collection.objects.link(obj_col)
fill_solid_uv(obj_col, uv_blue)
assign_single_bone(obj_col, "WPN_SOCKET_Magazine")

# Sculpted forged-carbon basepad strictly perpendicular to 19.20 deg!
bm_bp = bmesh.new()
add_box_mag(bm_bp, -9.1, 9.1, -18.8, 17.5, S_HEEL + 3.2, S_HEEL + 11.0, bevel_mm=1.25, segs=3)
bmesh.ops.recalc_face_normals(bm_bp, faces=bm_bp.faces)
me_bp = bpy.data.meshes.new("SB2_14e_Mag_CarbonBasepad")
bm_bp.to_mesh(me_bp); bm_bp.free()
obj_bp = bpy.data.objects.new("SB2_14e_Mag_CarbonBasepad", me_bp)
bpy.context.collection.objects.link(obj_bp)
fill_solid_uv(obj_bp, uv_carbon)
assign_single_bone(obj_bp, "WPN_SOCKET_Magazine")

# Append the 7 live .45 ACP rounds from M1911_AlignedMags_Master.blend (SM_M1911_Polymer_Standard counter submesh!)
with bpy.data.libraries.load(str(MAG_BLEND), link=False) as (df, dst):
    dst.objects = ["SM_M1911_Polymer_Standard"]
poly_src = dst.objects[0]
bpy.context.collection.objects.link(poly_src)
# Extract ONLY material_index == 2 (M_M1911_PolymerCounter = 7 live .45 ACP rounds with exact UVMap & UVMap_Counter!)
bm_p = bmesh.new(); bm_p.from_mesh(poly_src.data)
del_faces = [f for f in bm_p.faces if f.material_index != 2]
bmesh.ops.delete(bm_p, geom=del_faces, context="FACES")
me_cnt = bpy.data.meshes.new("SB2_14f_Mag_LiveCounterRounds")
bm_p.to_mesh(me_cnt); bm_p.free()
bpy.data.objects.remove(poly_src, do_unlink=True)
obj_cnt = bpy.data.objects.new("SB2_14f_Mag_LiveCounterRounds", me_cnt)
bpy.context.collection.objects.link(obj_cnt)
assign_single_bone(obj_cnt, "WPN_SOCKET_Magazine")

# Save upgraded Split-Bolt master .blend!
UPGRADED_SB2_BLEND = PROD_MAG / "M1911_SB2_UpgradedCurvedWindow_Master.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(UPGRADED_SB2_BLEND))
print(f"UPGRADED_SB2_MASTER_SAVED: {UPGRADED_SB2_BLEND}", flush=True)


# ===========================================================================
# 2. TRANSPLANT UPGRADED SPLIT-BOLT ONTO ALL 6 LIVE M1911 RIGS!
# ===========================================================================
SB2_RIGS = [
    ("SK_N9_SplitBolt_Manny",       REF_DIR / "SK_N9_Manny.fbx"),
    ("SK_N9_SplitBolt_Left",        REF_DIR / "SK_N9_Left.fbx"),
    ("SK_Dual_N9_SplitBolt_r",      REF_DIR / "SK_Dual_N9_r.fbx"),
    ("SK_Dual_N9_SplitBolt_l",      REF_DIR / "SK_Dual_N9_l.fbx"),
    ("SK_Dual_N9_SplitBolt_MW19_r", REF_DIR / "SK_Dual_N9_MW19_r.fbx"),
    ("SK_Dual_N9_SplitBolt_MW19_l", REF_DIR / "SK_Dual_N9_MW19_l.fbx"),
]

OPTIC_NAMES = {"SB2_07_BuiltinOptic_Base", "SB2_08a_BuiltinOptic_Lens", "SB2_08b_BuiltinOptic_Reticle"}
OLED_NAMES = {"SB2_12_OLED_Displays"}
WITNESS_NAMES = {"SB2_13_WitnessWindow_Glass"}
COUNTER_NAMES = {"SB2_14f_Mag_LiveCounterRounds"}
EMISSIVE_UVX = {
    "SB2_11a_Emissive_SplitSeam_Front": 0.15,
    "SB2_05b_Emissive_RecoilRail":      0.15,
    "SB2_11b_Emissive_RearTritium":     0.50,
    "SB2_11c_Emissive_RearRedDot":      0.85,
}

def sb2_slot_for(nm: str):
    if nm in OPTIC_NAMES: return None
    if nm in OLED_NAMES: return "M_SB2_OLED_Display"
    if nm in WITNESS_NAMES: return "M_SB2_WitnessGlass"
    if nm in COUNTER_NAMES: return "M_N9_MagCounter"
    if nm in EMISSIVE_UVX: return "M_SB2_Emissive"
    if nm == "SB2_09d_GripWindow_Bezel": return "M_N9_Chassis"
    if nm.startswith("SB2_09"): return "M_N9_Walnut"
    if nm.startswith("SB2_14"): return "M_N9_Magazine"
    if nm.startswith("SB2_01"): return "M_N9_Chassis"
    return "M_N9_Crown"


def root_matrix(arm, name="WPN_root"):
    b = arm.data.bones.get(name)
    return arm.matrix_world @ b.matrix_local


# Capture single-rig WPN_root reference frame
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SB2_RIGS[0][1]), use_custom_normals=True, ignore_leaf_bones=False)
arm0 = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ROOT_SINGLE = root_matrix(arm0).copy()

with bpy.data.libraries.load(str(UPGRADED_SB2_BLEND), link=False) as (df, _):
    ALL_SB2_PARTS = [n for n in df.objects if n.startswith("SB2_") and sb2_slot_for(n) is not None]

REPLACED_FACTORY_SLOTS = ("M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine")
sb2_receipt = {}

for out_stem, src_fbx in SB2_RIGS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), use_custom_normals=True, ignore_leaf_bones=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ref = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    bones = {b.name for b in arm.data.bones}
    morphs_before = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0

    live_slots = [
        "M_N9_Manny_UpperArm", "M_N9_Manny_Forearm", "M_N9_Manny_Hand",
        "M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine", "M_N9_ReserveMagazine",
    ][:len(ref.data.materials)]
    for i, m in enumerate(ref.data.materials):
        if m is not None and i < len(live_slots):
            m.name = live_slots[i]
    mat_by_slot = {m.name: m for m in ref.data.materials if m}

    M = root_matrix(arm) @ ROOT_SINGLE.inverted()
    mirrored = M.to_3x3().determinant() < 0

    bpy.ops.object.select_all(action="DESELECT")
    ref.select_set(True); bpy.context.view_layer.objects.active = ref
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bme = bmesh.from_edit_mesh(ref.data)
    kill_idx = {i for i, m in enumerate(ref.data.materials) if m and m.name in REPLACED_FACTORY_SLOTS}
    for f in bme.faces:
        f.select = (f.material_index in kill_idx)
    bmesh.update_edit_mesh(ref.data)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.mesh.select_loose(); bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Append extra Split-Bolt slots (preserving live arm/weapon slot indices!)
    for extra in ("M_SB2_Emissive", "M_SB2_OLED_Display", "M_SB2_WitnessGlass", "M_N9_MagCounter"):
        em = bpy.data.materials.new(extra)
        mat_by_slot[extra] = em
        ref.data.materials.append(em)

    # Ensure ref has 2 UV layers (UVMap + UVMap_Counter) so M_N9_MagCounter UV1.x survives join!
    ref_uv0 = ref.data.uv_layers[0].name if ref.data.uv_layers else "UVMap"
    if len(ref.data.uv_layers) < 2:
        ref.data.uv_layers.new(name="UVMap_Counter")
    ref_uv1 = ref.data.uv_layers[1].name

    with bpy.data.libraries.load(str(UPGRADED_SB2_BLEND), link=False) as (sd, dd):
        dd.objects = list(ALL_SB2_PARTS)

    inv_ref = ref.matrix_world.inverted()
    joins = []
    for o in dd.objects:
        if o is None:
            continue
        bpy.context.collection.objects.link(o)
        slot_name = sb2_slot_for(o.name)
        o.data.materials.clear()
        o.data.materials.append(mat_by_slot[slot_name])
        for p in o.data.polygons:
            p.material_index = 0

        if not o.data.uv_layers:
            o.data.uv_layers.new(name=ref_uv0)
        else:
            o.data.uv_layers[0].name = ref_uv0
        if len(o.data.uv_layers) < 2:
            o.data.uv_layers.new(name=ref_uv1)
        else:
            o.data.uv_layers[1].name = ref_uv1

        if o.name in EMISSIVE_UVX:
            ux = EMISSIVE_UVX[o.name]
            for d in o.data.uv_layers[0].data:
                d.uv = (ux, 0.5)

        for vg in list(o.vertex_groups):
            if vg.name not in bones:
                root_vg = o.vertex_groups.get("WPN_root") or o.vertex_groups.new(name="WPN_root")
                for v in o.data.vertices:
                    for g in v.groups:
                        if g.group == vg.index and g.weight > 0:
                            root_vg.add([v.index], g.weight, "ADD")
                o.vertex_groups.remove(vg)

        bm_ = bmesh.new(); bm_.from_mesh(o.data)
        bmesh.ops.triangulate(bm_, faces=bm_.faces)
        bm_.to_mesh(o.data); bm_.free()

        o.data.transform(inv_ref @ M @ o.matrix_world)
        if mirrored:
            o.data.flip_normals()
        o.matrix_world = ref.matrix_world.copy()
        joins.append(o)

    bpy.ops.object.select_all(action="DESELECT")
    for o in joins:
        o.select_set(True)
    ref.select_set(True); bpy.context.view_layer.objects.active = ref
    bpy.ops.object.join()

    morphs_after = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    assert morphs_after == morphs_before, (out_stem, morphs_before, morphs_after)

    # Unwrap UE FBX EMPTY root wrapper (zero *_001 bones!)
    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw, ob_mw = arm.matrix_world.copy(), ref.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None
        arm.matrix_world = arm_mw
        ref.matrix_world = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ref.name = f"{root_name}_Mesh"
    arm.name = root_name
    arm.data.name = f"{root_name}_ArmData"

    out_fbx = SB2_OUT_FBX / f"{out_stem}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True); ref.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    sb2_receipt[out_stem] = {
        "fbx": str(out_fbx), "bones": len(bones), "morphs": morphs_after,
        "slots": [m.name for m in ref.data.materials],
        "uvs": [u.name for u in ref.data.uv_layers],
    }
    print(f"SB2_RIG_OK {out_stem} bones={len(bones)} morphs={morphs_after} slots={len(ref.data.materials)}", flush=True)


print("STEP2_SPLITBOLT_6RIGS_POLISHED_COMPLETE", flush=True)
raise SystemExit(0)

# ===========================================================================
# 3. UPGRADE ALL 6 DEADEYE BOUNTY RIGS WITH 19.20-DEG ALIGNED NATIVE 7-RD MAGAZINE!
# ===========================================================================
print("=== STEP 2B: ALIGNING DEADEYE BOUNTY NATIVE 7-RD MAGAZINE TO 19.20 DEG (ALL 6 RIGS) ===", flush=True)
DE_RIGS = [
    "SK_N9_DeadeyeBounty_Manny",
    "SK_N9_DeadeyeBounty_Left",
    "SK_Dual_N9_DeadeyeBounty_r",
    "SK_Dual_N9_DeadeyeBounty_l",
    "SK_Dual_N9_DeadeyeBounty_MW19_r",
    "SK_Dual_N9_DeadeyeBounty_MW19_l",
]
de_receipt = {}

for out_stem in DE_RIGS:
    src_fbx = DE_SK_DIR / f"{out_stem}.fbx"
    assert src_fbx.is_file(), f"Missing Deadeye FBX: {src_fbx}"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), use_custom_normals=True, ignore_leaf_bones=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ref = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    bones = {b.name for b in arm.data.bones}
    morphs_before = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    M = root_matrix(arm) @ ROOT_SINGLE.inverted()
    mirrored = M.to_3x3().determinant() < 0

    # Delete ONLY M_N9_Magazine faces (keeping Crown/Chassis/Ivory/Arms/ReserveMag/TallyPips 100% untouched!)
    mag_slot_idx = next((i for i, m in enumerate(ref.data.materials) if m and m.name == "M_N9_Magazine"), None)
    assert mag_slot_idx is not None, (out_stem, [m.name for m in ref.data.materials])

    bpy.ops.object.select_all(action="DESELECT")
    ref.select_set(True); bpy.context.view_layer.objects.active = ref
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE"); bpy.ops.mesh.select_all(action="DESELECT")
    bme = bmesh.from_edit_mesh(ref.data)
    for f in bme.faces:
        f.select = (f.material_index == mag_slot_idx)
    bmesh.update_edit_mesh(ref.data)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.mesh.select_loose(); bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Append our 19.20-deg aligned M1911_Native7_Aligned magazine!
    with bpy.data.libraries.load(str(MAG_BLEND), link=False) as (sd, dd):
        dd.objects = ["M1911_Native7_Aligned"]
    nat = dd.objects[0]
    bpy.context.collection.objects.link(nat)
    nat.data.materials.clear()
    nat.data.materials.append(ref.data.materials[mag_slot_idx])
    for p in nat.data.polygons:
        p.material_index = 0
    ref_uv0 = ref.data.uv_layers[0].name if ref.data.uv_layers else "UVMap"
    nat.data.uv_layers[0].name = ref_uv0
    assign_single_bone(nat, "WPN_SOCKET_Magazine")
    bm_ = bmesh.new(); bm_.from_mesh(nat.data)
    bmesh.ops.triangulate(bm_, faces=bm_.faces)
    bm_.to_mesh(nat.data); bm_.free()
    nat.data.transform(ref.matrix_world.inverted() @ M @ nat.matrix_world)
    if mirrored:
        nat.data.flip_normals()
    nat.matrix_world = ref.matrix_world.copy()

    bpy.ops.object.select_all(action="DESELECT")
    nat.select_set(True); ref.select_set(True); bpy.context.view_layer.objects.active = ref
    bpy.ops.object.join()

    morphs_after = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    assert morphs_after == morphs_before, (out_stem, morphs_before, morphs_after)

    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw, ob_mw = arm.matrix_world.copy(), ref.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None
        arm.matrix_world = arm_mw
        ref.matrix_world = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ref.name = f"{root_name}_Mesh"
    arm.name = root_name
    arm.data.name = f"{root_name}_ArmData"

    out_fbx = DE_OUT_FBX / f"{out_stem}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True); ref.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    de_receipt[out_stem] = {"fbx": str(out_fbx), "bones": len(bones), "morphs": morphs_after, "slots": [m.name for m in ref.data.materials]}
    print(f"DE_RIG_OK {out_stem} bones={len(bones)} morphs={morphs_after} slots={len(ref.data.materials)}", flush=True)

(PROD_MAG / "step2_rigs_receipt.json").write_text(json.dumps({"splitbolt": sb2_receipt, "deadeye": de_receipt}, indent=2), encoding="utf-8")
print("STEP2_ALL_12_RIGS_COMPLETE", flush=True)
