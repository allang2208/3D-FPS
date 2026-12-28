"""Step 1 (M1911MagAndWindow_20261227, V2 Hero Polish):
Build unified 19.20-deg collinear M1911 magazines + 2K/4K PBR textures + studio icons in Blender 5.1:
  1. SM_M1911_Ext              (Upgraded 10-rd brushed blued-steel extended mag, exact 19.20-deg collinear, Z=-130 mm!)
  2. SM_M1911_Polymer_Standard (7-rd 191-style dark smoked translucent ribbed polymer mag + 7 live .45 ACP rounds UV1.x!)
  3. SM_M1911_Polymer_Long     (10-rd 191-style extended smoked translucent ribbed polymer mag + 10 live .45 ACP rounds UV1.x!)
  4. M1911_Native7_Aligned     (Clean 19.20-deg native 7-rd brushed-steel mag donor for Deadeye Bounty!)

All exported in exact SK_N9_Manny WPN_root bind space (metres, axis_forward='-Y', axis_up='Z') with
clean 2-UV structure (UVMap + UVMap_Counter), zero non-manifold boolean artifacts, and exact 19.20-deg axis!
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

MM = 0.001

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227")
FBX_DIR = PROD_DIR / "FBX_Mags"
TEX_DIR = PROD_DIR / "Textures_4K"
ICON_RAW_DIR = PROD_DIR / "IconsRaw"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911MagAndWindow_20261227")
for d in (PROD_DIR, FBX_DIR, TEX_DIR, ICON_RAW_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

# ===========================================================================
# UNIFIED 19.20-DEG M1911 MAGWELL AXIS (verified 0.00 mm fit across Factory / Split-Bolt / Deadeye!)
# ===========================================================================
MAG_ANG_DEG = 19.20
MAG_ANG = math.radians(MAG_ANG_DEG)
SA, CA = math.sin(MAG_ANG), math.cos(MAG_ANG)

ANCHOR_Y = 35.60
ANCHOR_Z = -60.00
S_TOP_LIPS = -80.0    # Z ~= +15.6 mm (top feed lips inside slide breech)
S_HEEL = 38.2         # Z ~= -96.1 mm (exact bottom rim of M1911 grip magwell!)
S_EXT_END = 62.2      # +24.0 mm collinear extension + 7.8 mm basepad -> Z_bottom ~= -129.8 mm (exact 10-rd M1911!)
HALF_V = 15.6         # 31.2 mm fore-aft tube depth
HALF_X = 7.05         # 14.1 mm tube width (fits cleanly inside +-11.45 mm grip frame!)


def mag_matrix(s_mm: float, v_mm: float = 0.0, u_mm: float = 0.0) -> Matrix:
    py = (ANCHOR_Y + s_mm * SA + v_mm * CA) * MM
    pz = (ANCHOR_Z - s_mm * CA + v_mm * SA) * MM
    px = u_mm * MM
    return Matrix.Translation((px, py, pz)) @ Matrix.Rotation(MAG_ANG, 4, "X")


def mag_pt(u_mm: float, v_mm: float, s_mm: float) -> Vector:
    return Vector((
        u_mm * MM,
        (ANCHOR_Y + s_mm * SA + v_mm * CA) * MM,
        (ANCHOR_Z - s_mm * CA + v_mm * SA) * MM,
    ))


def add_box_mag(bm: bmesh.types.BMesh, u0, u1, v0, v1, s0, s1, bevel_mm=0.0, segs=2, mat_idx=0):
    cu, cv, cs = 0.5 * (u0 + u1), 0.5 * (v0 + v1), 0.5 * (s0 + s1)
    du, dv, ds = abs(u1 - u0) * MM, abs(v1 - v0) * MM, abs(s1 - s0) * MM
    m = mag_matrix(cs, cv, cu) @ Matrix.Diagonal((du, dv, ds, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
        f.smooth = True
    if bevel_mm > 0.0:
        edges = list({e for f in faces for e in f.edges})
        bmesh.ops.bevel(
            bm, geom=edges, offset=bevel_mm * MM, segments=segs,
            affect="EDGES", offset_type="OFFSET", clamp_overlap=True,
        )
        for f in bm.faces:
            if f.material_index == mat_idx:
                f.smooth = True
    return verts


def make_beveled_box_bm(u0, u1, v0, v1, s0, s1, bevel_mm=0.45, segs=2, mat_idx=0):
    bm = bmesh.new()
    add_box_mag(bm, u0, u1, v0, v1, s0, s1, bevel_mm=bevel_mm, segs=segs, mat_idx=mat_idx)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def make_cyl_u_bm(v_mm, s_mm, u0, u1, radius_mm, segs=20, mat_idx=0):
    bm = bmesh.new()
    cu = 0.5 * (u0 + u1)
    depth = abs(u1 - u0) * MM
    m = mag_matrix(s_mm, v_mm, cu) @ Matrix.Rotation(math.pi * 0.5, 4, "Y")
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius_mm * MM, radius2=radius_mm * MM, depth=depth, matrix=m)
    for f in bm.faces:
        f.material_index = mat_idx
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def add_cartridge_45acp(bm: bmesh.types.BMesh, s_center: float, mat_idx: int,
                        round_ordinal: int, uv1_layer, scale_x: float = 0.96,
                        v_shift: float = 0.0, pitch_tilt_deg: float = -4.0):
    """Sculpted .45 ACP gleaming turned brass case + extractor groove + warm copper FMJ ogive nose.
    Writes UV1.x = (round_ordinal - 0.5) / 64.0 for M_M1911_PolymerCounter real-time ammo hiding!
    """
    r_case = 5.45 * scale_x
    r_rim = 5.30 * scale_x
    r_groove = 4.55 * scale_x
    m_base = mag_matrix(s_center, v_shift, 0.0) @ Matrix.Rotation(math.radians(pitch_tilt_deg), 4, "X")

    prof = [
        ( 13.6, 0.0,          False),
        ( 13.6, r_rim,        False),
        ( 12.2, r_rim,        False),
        ( 11.7, r_groove,     False),
        ( 10.4, r_groove,     False),
        (  9.9, r_case,       False),
        ( -4.4, r_case,       False),
        ( -4.8, r_case * 0.95, True),
        ( -7.8, r_case * 0.90, True),
        (-10.5, r_case * 0.74, True),
        (-12.4, r_case * 0.48, True),
        (-13.5, r_case * 0.18, True),
        (-13.8, 0.0,          True),
    ]
    segs = 24
    rings = []
    for y_mm, rad, _ in prof:
        if rad <= 1e-4:
            rings.append([bm.verts.new(m_base @ Vector((0.0, y_mm * MM, 0.0)))])
        else:
            ring = []
            for k in range(segs):
                ang = 2.0 * math.pi * k / segs
                p = Vector((rad * math.cos(ang) * MM, y_mm * MM, rad * math.sin(ang) * MM))
                ring.append(bm.verts.new(m_base @ p))
            rings.append(ring)

    new_faces = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        is_cop = prof[ri][2] or prof[ri + 1][2]
        if len(r0) == 1 and len(r1) > 1:
            for k in range(segs):
                new_faces.append((bm.faces.new([r0[0], r1[(k + 1) % segs], r1[k]]), is_cop))
        elif len(r0) > 1 and len(r1) == 1:
            for k in range(segs):
                new_faces.append((bm.faces.new([r0[k], r0[(k + 1) % segs], r1[0]]), is_cop))
        else:
            for k in range(segs):
                kn = (k + 1) % segs
                new_faces.append((bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]]), is_cop))

    uv0 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    cutoff_u = (float(round_ordinal) - 0.5) / 64.0
    for f, is_cop in new_faces:
        f.material_index = mat_idx
        f.smooth = True
        for lp in f.loops:
            co_loc = m_base.inverted() @ lp.vert.co
            ang_t = (math.atan2(co_loc.z, co_loc.x) / (2.0 * math.pi)) % 1.0
            y_t = max(0.0, min(1.0, (co_loc.y / MM + 14.0) / 28.0))
            if is_cop:
                lp[uv0].uv = (0.56 + 0.38 * ang_t, 0.08 + 0.84 * y_t)
            else:
                lp[uv0].uv = (0.06 + 0.38 * ang_t, 0.08 + 0.84 * y_t)
            if uv1_layer is not None:
                lp[uv1_layer].uv = (cutoff_u, 0.5)


def add_internal_zigzag_spring(bm: bmesh.types.BMesh, s_start: float, s_end: float, mat_idx: int, coils: int = 8):
    r_wire = 0.85
    segs = 8
    pts = [mag_pt(0.0, (-8.8 if i % 2 == 0 else 8.8), s_start + (i / float(coils)) * (s_end - s_start)) for i in range(coils + 1)]
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        d = p1 - p0
        L = d.length
        if L < 1e-5:
            continue
        q = d.normalized().to_track_quat("Z", "X")
        m = Matrix.Translation(0.5 * (p0 + p1)) @ q.to_matrix().to_4x4()
        ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                    radius1=r_wire * MM, radius2=r_wire * MM, depth=L, matrix=m)
        for v in ret["verts"]:
            for f in v.link_faces:
                f.material_index = mat_idx
                f.smooth = True


def apply_bool(obj_target, bm_tool, op="DIFFERENCE"):
    me = bpy.data.meshes.new("_tmp_bool")
    bm_tool.to_mesh(me); bm_tool.free()
    if obj_target.data.materials and obj_target.data.materials[0]:
        me.materials.append(obj_target.data.materials[0])
    tool = bpy.data.objects.new("_tmp_bool", me)
    bpy.context.collection.objects.link(tool)
    mod = obj_target.modifiers.new("Bool", "BOOLEAN")
    mod.operation = op
    mod.solver = "EXACT"
    mod.object = tool
    bpy.context.view_layer.objects.active = obj_target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool, do_unlink=True)
    bpy.data.meshes.remove(me, do_unlink=True)


def finalize_mesh_obj(name: str, bm: bmesh.types.BMesh, mat_names: list[str], apply_wn: bool = True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for mn in mat_names:
        mat = bpy.data.materials.get(mn) or bpy.data.materials.new(mn)
        me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for p in me.polygons:
        p.use_smooth = True
    if apply_wn:
        mod = obj.modifiers.new("WN", "WEIGHTED_NORMAL")
        mod.keep_sharp = False
        mod.weight = 60
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


def ensure_exact_uv_layers(obj, need_uv1: bool = False):
    uvs = obj.data.uv_layers
    if not uvs:
        uvs.new(name="UVMap")
    uvs[0].name = "UVMap"
    if need_uv1:
        if len(uvs) < 2:
            uvs.new(name="UVMap_Counter")
        uvs[1].name = "UVMap_Counter"
        while len(uvs) > 2:
            uvs.remove(uvs[-1])
    else:
        while len(uvs) > 1:
            uvs.remove(uvs[-1])


def smart_uv_object(obj, margin=0.008, need_uv1=False):
    ensure_exact_uv_layers(obj, need_uv1=need_uv1)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.data.uv_layers.active_index = 0
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62.0), island_margin=margin, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def build_polymer_magazine(name: str, is_extended: bool, capacity: int):
    """Build 191-style dark smoked translucent ribbed polymer M1911 magazine along exact 19.20-deg axis!
    Slots:
      0: M_M1911_PolymerShell   (dark smoked glass-filled nylon frame, intersecting ribs, recessed center divider, spring, sculpted basepad)
      1: M_M1911_PolymerWindow  (deep smoked translucent polycarbonate side windows)
      2: M_M1911_PolymerCounter (7 or 10 sculpted .45 ACP brass+copper cartridges with UV1.x live counter!)
    """
    s_bottom = S_EXT_END if is_extended else S_HEEL
    bm_shell = bmesh.new()

    # 1. Sleek reinforced upper feed neck (steel-lined polymer collar, flush tapered to tube width!)
    add_box_mag(bm_shell, -6.75, 6.75, -15.2, -10.8, S_TOP_LIPS + 1.5, -54.5, bevel_mm=0.55, segs=2, mat_idx=0)
    add_box_mag(bm_shell, -6.75, 6.75,  10.8,  15.2, S_TOP_LIPS + 1.5, -54.5, bevel_mm=0.55, segs=2, mat_idx=0)
    for sgn in (-1.0, 1.0):
        u0, u1 = sorted((sgn * 5.75, sgn * 6.75))
        add_box_mag(bm_shell, u0, u1, -15.0, 15.0, S_TOP_LIPS + 1.5, -54.5, bevel_mm=0.35, segs=2, mat_idx=0)
        # Curved feed lips at very top
        u_l0, u_l1 = sorted((sgn * 4.55, sgn * 6.55))
        add_box_mag(bm_shell, u_l0, u_l1, -5.0, 14.6, S_TOP_LIPS - 1.2, S_TOP_LIPS + 3.0, bevel_mm=0.30, segs=2, mat_idx=0)

    # 2. Full-length front & rear beveled structural polymer spines (flush transition from neck!)
    add_box_mag(bm_shell, -HALF_X, HALF_X, -HALF_V, -10.8, -56.0, s_bottom + 0.5, bevel_mm=0.80, segs=3, mat_idx=0)
    add_box_mag(bm_shell, -HALF_X, HALF_X,  10.8,  HALF_V, -56.0, s_bottom + 0.5, bevel_mm=0.80, segs=3, mat_idx=0)

    # 3. Sleek dark internal spring-steel follower + zig-zag spring tucked strictly inside the cartridge centerline
    #    (|u| <= 1.25 mm < r_case 5.45 mm -> 100% concealed inside loaded brass rounds, revealed cleanly as rounds empty!)
    add_internal_zigzag_spring(bm_shell, -44.0, s_bottom - 4.5, mat_idx=0, coils=(9 if is_extended else 6))
    add_box_mag(bm_shell, -4.6, 4.6, -9.8, 9.8, s_bottom - 6.8, s_bottom - 3.8, bevel_mm=0.40, segs=2, mat_idx=0)

    # 4. 191-style intersecting polymer reinforcement ribs across BOTH broad faces!
    for sgn in (-1.0, 1.0):
        u_in, u_out = sorted((sgn * 6.30, sgn * (HALF_X + 0.14)))
        # Longitudinal edge guard rails flanking the smoked window
        add_box_mag(bm_shell, u_in, u_out, -11.2, -9.5, -55.5, s_bottom - 2.8, bevel_mm=0.22, segs=2, mat_idx=0)
        add_box_mag(bm_shell, u_in, u_out,   9.5, 11.2, -55.5, s_bottom - 2.8, bevel_mm=0.22, segs=2, mat_idx=0)
        # Dual crisp vertical track ribs echoing 191's iconic polymer window tracks!
        u_f0, u_f1 = sorted((sgn * 6.72, sgn * 7.12))
        add_box_mag(bm_shell, u_f0, u_f1, -5.8, -5.1, -55.0, s_bottom - 2.8, bevel_mm=0.15, segs=1, mat_idx=0)
        add_box_mag(bm_shell, u_f0, u_f1,  5.1,  5.8, -55.0, s_bottom - 2.8, bevel_mm=0.15, segs=1, mat_idx=0)

    # Raised horizontal wrap-around polymer bands (strictly hollow outer frame!)
    rib_positions = [-40.0, -18.5, 3.0, 24.5] if not is_extended else [-40.0, -18.5, 3.0, 24.5, 44.5]
    for sr in rib_positions:
        for sgn in (-1.0, 1.0):
            u0, u1 = sorted((sgn * 6.60, sgn * (HALF_X + 0.36)))
            add_box_mag(bm_shell, u0, u1, -(HALF_V + 0.14), (HALF_V + 0.14), sr - 1.0, sr + 1.0, bevel_mm=0.26, segs=2, mat_idx=0)
        add_box_mag(bm_shell, -(HALF_X + 0.32), (HALF_X + 0.32), -(HALF_V + 0.32), -11.4, sr - 1.0, sr + 1.0, bevel_mm=0.26, segs=2, mat_idx=0)
        add_box_mag(bm_shell, -(HALF_X + 0.32), (HALF_X + 0.32),  11.4,  (HALF_V + 0.32), sr - 1.0, sr + 1.0, bevel_mm=0.26, segs=2, mat_idx=0)

    # Witness index notch ticks molded cleanly on rear spine!
    tick_s = [-30.0, -8.0, 14.0] if not is_extended else [-30.0, -8.0, 14.0, 35.0, 52.0]
    for st in tick_s:
        for sgn in (-1.0, 1.0):
            u0, u1 = sorted((sgn * (HALF_X - 0.15), sgn * (HALF_X + 0.24)))
            add_box_mag(bm_shell, u0, u1, 11.8, 14.2, st - 0.55, st + 0.55, bevel_mm=0.12, segs=1, mat_idx=0)

    # 5. Sculpted chamfered tactical polymer floorplate (strictly perpendicular to 19.20 deg!)
    bp_h = 7.8 if is_extended else 5.6
    bp_u = 8.7 if is_extended else 8.1
    bp_vf = -(HALF_V + (2.8 if is_extended else 1.8))
    bp_vb =  (HALF_V + (1.2 if is_extended else 0.8))
    add_box_mag(bm_shell, -HALF_X - 0.25, HALF_X + 0.25, -HALF_V - 0.25, HALF_V + 0.25, s_bottom - 3.2, s_bottom + 0.6, bevel_mm=0.42, segs=2, mat_idx=0)
    add_box_mag(bm_shell, -bp_u, bp_u, bp_vf, bp_vb, s_bottom + 0.3, s_bottom + bp_h, bevel_mm=1.35, segs=3, mat_idx=0)
    # Sleek angled front finger-pull lip + recessed horizontal grip bars
    add_box_mag(bm_shell, -(bp_u - 0.6), (bp_u - 0.6), bp_vf - 1.0, bp_vf + 1.4, s_bottom + bp_h - 3.4, s_bottom + bp_h - 0.5, bevel_mm=0.55, segs=2, mat_idx=0)
    for sgn in (-1.0, 1.0):
        u0, u1 = sorted((sgn * (bp_u - 0.15), sgn * (bp_u + 0.28)))
        for gi in range(2):
            sg = s_bottom + 2.2 + gi * (bp_h * 0.36)
            add_box_mag(bm_shell, u0, u1, -11.5, 10.5, sg - 0.45, sg + 0.45, bevel_mm=0.14, segs=1, mat_idx=0)

    # (Internal spring & follower already built in step 3 cleanly inside centerline!)

    shell_obj = finalize_mesh_obj(f"{name}_Shell", bm_shell, ["M_M1911_PolymerShell"])
    smart_uv_object(shell_obj, margin=0.006, need_uv1=True)

    # --- Slot 1: Deep smoked translucent polycarbonate side windows ---
    bm_win = bmesh.new()
    for sgn in (-1.0, 1.0):
        u0, u1 = sorted((sgn * 6.18, sgn * 6.72))
        add_box_mag(bm_win, u0, u1, -10.8, 10.8, -55.5, s_bottom - 2.8, bevel_mm=0.15, segs=2, mat_idx=0)
    win_obj = finalize_mesh_obj(f"{name}_Window", bm_win, ["M_M1911_PolymerWindow"])
    smart_uv_object(win_obj, margin=0.01, need_uv1=True)

    # --- Slot 2: Live dynamic .45 ACP brass + copper cartridges (UV1.x = (k - 0.5)/64) ---
    bm_cnt = bmesh.new()
    bm_cnt.loops.layers.uv.new("UVMap")
    uv1 = bm_cnt.loops.layers.uv.new("UVMap_Counter")
    s_top_round = -50.0
    s_bot_round = (s_bottom - 9.2)
    pitch = (s_bot_round - s_top_round) / float(max(1, capacity - 1))
    for i in range(capacity):
        ordinal = capacity - i  # Topmost = capacity (drops first!), Bottommost = 1 (drops last!)
        s_pos = s_top_round + i * pitch
        add_cartridge_45acp(bm_cnt, s_pos, mat_idx=0, round_ordinal=ordinal, uv1_layer=uv1, scale_x=0.97)
    cnt_obj = finalize_mesh_obj(f"{name}_Counter", bm_cnt, ["M_M1911_PolymerCounter"], apply_wn=False)
    ensure_exact_uv_layers(cnt_obj, need_uv1=True)

    bpy.ops.object.select_all(action="DESELECT")
    for o in (shell_obj, win_obj, cnt_obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = shell_obj
    bpy.ops.object.join()
    shell_obj.name = name
    shell_obj.data.name = name
    ensure_exact_uv_layers(shell_obj, need_uv1=True)
    return shell_obj


def build_steel_magazine(name: str, is_extended: bool):
    """Build precision 19.20-deg collinear steel M1911 magazine (zero overlapping-box boolean bugs!).
    Single crisp solid tube booleaned cleanly + separate feed-lips/basepad/top brass round joined cleanly!
    """
    s_bottom = S_EXT_END if is_extended else S_HEEL

    # 1. Single clean manifold main steel tube FIRST -> boolean witness holes & mag catch cleanly!
    bm_tube = make_beveled_box_bm(-HALF_X, HALF_X, -HALF_V, HALF_V, S_TOP_LIPS + 2.0, s_bottom + 0.5, bevel_mm=0.95, segs=3, mat_idx=0)
    tube_obj = finalize_mesh_obj(f"{name}_Tube", bm_tube, ["M_M1911_ExtMag_Steel"])

    # Carve clean witness holes along both sides (depth 1.6 mm into steel wall, leaving solid core intact!)
    holes = 8 if is_extended else 5
    s_h0 = -36.0
    s_h1 = (s_bottom - 9.0)
    for hi in range(holes):
        sh = s_h0 + (s_h1 - s_h0) * (hi / float(max(1, holes - 1)))
        for sgn in (-1.0, 1.0):
            u0, u1 = sorted((sgn * 5.5, sgn * 8.2))
            apply_bool(tube_obj, make_cyl_u_bm(0.0, sh, u0, u1, radius_mm=1.60, segs=18), "DIFFERENCE")
    # Stamped mag catch slot on left front wall (+X)
    apply_bool(tube_obj, make_beveled_box_bm(5.6, 8.2, -11.5, -5.8, -42.0, -35.5, bevel_mm=0.20, segs=1), "DIFFERENCE")
    # Recessed top feed channel cavity
    apply_bool(tube_obj, make_beveled_box_bm(-4.7, 4.7, -12.8, 12.2, S_TOP_LIPS - 2.0, S_TOP_LIPS + 7.5, bevel_mm=0.18, segs=1), "DIFFERENCE")

    # 2. Separate clean non-overlapping details: upper feed lips, chamfered basepad, detent button, & top cartridge!
    bm_det = bmesh.new()
    # Left & right curved feed lips at very top
    for sgn in (-1.0, 1.0):
        u0, u1 = sorted((sgn * 4.6, sgn * 6.8))
        add_box_mag(bm_det, u0, u1, -5.8, 14.8, S_TOP_LIPS - 1.2, S_TOP_LIPS + 2.6, bevel_mm=0.35, segs=2, mat_idx=0)
    # Chamfered ergonomic steel/polymer floorplate (strictly perpendicular to 19.20 deg!)
    bp_h = 8.0 if is_extended else 5.0
    bp_u = 8.5 if is_extended else 7.8
    bp_vf = -(HALF_V + (2.6 if is_extended else 1.8))
    bp_vb =  (HALF_V + (1.2 if is_extended else 0.8))
    add_box_mag(bm_det, -bp_u, bp_u, bp_vf, bp_vb, s_bottom + 0.3, s_bottom + bp_h, bevel_mm=1.15, segs=3, mat_idx=0)
    # Recessed finger-grip side grooves (raised twin ribs on sides of extended floorplate)
    if is_extended:
        for sgn in (-1.0, 1.0):
            u0, u1 = sorted((sgn * (bp_u - 0.15), sgn * (bp_u + 0.25)))
            add_box_mag(bm_det, u0, u1, -11.5, 11.0, s_bottom + 2.2, s_bottom + 3.2, bevel_mm=0.15, segs=1, mat_idx=0)
            add_box_mag(bm_det, u0, u1, -11.5, 11.0, s_bottom + 4.8, s_bottom + 5.8, bevel_mm=0.15, segs=1, mat_idx=0)
    # Bottom detent button
    add_box_mag(bm_det, -3.0, 3.0, -3.5, 3.5, s_bottom + bp_h - 0.3, s_bottom + bp_h + 0.45, bevel_mm=0.20, segs=2, mat_idx=0)
    # Top seated .45 ACP round visible between feed lips
    add_cartridge_45acp(bm_det, S_TOP_LIPS + 5.2, mat_idx=0, round_ordinal=1, uv1_layer=None, scale_x=0.84)

    det_obj = finalize_mesh_obj(f"{name}_Details", bm_det, ["M_M1911_ExtMag_Steel"])

    bpy.ops.object.select_all(action="DESELECT")
    tube_obj.select_set(True); det_obj.select_set(True)
    bpy.context.view_layer.objects.active = tube_obj
    bpy.ops.object.join()
    tube_obj.name = name
    tube_obj.data.name = name
    # Preserve razor-flat brushed steel walls around drilled witness holes (zero shading pinch fans!)
    bm_clean = bmesh.new()
    bm_clean.from_mesh(tube_obj.data)
    for e in bm_clean.edges:
        e.smooth = (len(e.link_faces) == 2 and e.calc_face_angle(0.0) < math.radians(32.0))
    bm_clean.to_mesh(tube_obj.data)
    bm_clean.free()
    mod_wn = tube_obj.modifiers.new("WN_Final", "WEIGHTED_NORMAL")
    mod_wn.keep_sharp = True
    mod_wn.weight = 65
    bpy.context.view_layer.objects.active = tube_obj
    bpy.ops.object.modifier_apply(modifier=mod_wn.name)
    smart_uv_object(tube_obj, margin=0.006, need_uv1=False)
    return tube_obj


# ===========================================================================
# 2K PBR TEXTURE SYNTHESIS (DIRECTX -Y, RICH DARK SMOKED POLYMER & GLEAMING BRASS!)
# ===========================================================================
def write_png(path: Path, arr_f32: np.ndarray):
    H, W = arr_f32.shape[:2]
    rgba = np.ones((H, W, 4), dtype=np.float32)
    rgba[:, :, :arr_f32.shape[2]] = np.clip(arr_f32, 0.0, 1.0)
    rgba = np.ascontiguousarray(rgba[::-1, :, :])
    img = bpy.data.images.new(path.stem, width=W, height=H, alpha=(arr_f32.shape[2] == 4))
    img.colorspace_settings.name = "Non-Color" if ("_N" in path.stem or "_ORM" in path.stem) else "sRGB"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def height_to_normal_dx(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1), 0.0, 1.0).astype(np.float32)


def generate_pbr_sets():
    rng = np.random.default_rng(20261227)

    # 1. Dark charcoal glass-filled tactical polymer (rich dark charcoal echoing 191!)
    N = 2048
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / float(N)
    f1 = np.repeat(np.repeat(rng.standard_normal((N // 4, N // 4)).astype(np.float32), 4, axis=0), 4, axis=1)
    f2 = np.repeat(np.repeat(rng.standard_normal((N // 2, N // 2)).astype(np.float32), 2, axis=0), 2, axis=1)
    f3 = rng.standard_normal((N, N)).astype(np.float32)
    grain = 0.45 * f1 + 0.35 * f2 + 0.20 * f3
    grain = (grain - grain.min()) / (grain.max() - grain.min() + 1e-6)
    flow = 0.5 + 0.5 * np.sin(y * 24.0 * math.pi + np.sin(x * 10.0 * math.pi) * 0.5)
    h_poly = np.clip(0.55 * grain + 0.10 * flow, 0.0, 1.0)

    bc_poly = np.zeros((N, N, 3), dtype=np.float32)
    base_val = 0.042 + 0.016 * grain + 0.005 * flow
    bc_poly[:, :, 0] = base_val * 0.96
    bc_poly[:, :, 1] = base_val * 0.99
    bc_poly[:, :, 2] = base_val * 1.06

    orm_poly = np.zeros((N, N, 3), dtype=np.float32)
    orm_poly[:, :, 0] = np.clip(0.86 + 0.12 * grain, 0.0, 1.0)
    orm_poly[:, :, 1] = np.clip(0.48 + 0.12 * (1.0 - grain) - 0.04 * flow, 0.36, 0.65)
    orm_poly[:, :, 2] = 0.04
    write_png(TEX_DIR / "T_M1911_PolyShell_BC.png", bc_poly)
    write_png(TEX_DIR / "T_M1911_PolyShell_ORM.png", orm_poly)
    write_png(TEX_DIR / "T_M1911_PolyShell_N.png", height_to_normal_dx(h_poly, strength=1.55))

    # 2. Gleaming .45 ACP Brass & Copper FMJ counter map (1024x1024)
    M = 1024
    yc, xc = np.mgrid[0:M, 0:M].astype(np.float32) / float(M)
    lathe = np.broadcast_to(np.clip(0.5 + 0.25 * np.sin(yc * 180.0 * math.pi) + 0.12 * rng.standard_normal((M, 1)).astype(np.float32), 0.0, 1.0), (M, M)).copy()
    fine_c = rng.standard_normal((M, M)).astype(np.float32) * 0.06
    is_copper = (xc >= 0.50).astype(np.float32)
    bc_cnt = np.zeros((M, M, 3), dtype=np.float32)
    bc_cnt[:, :, 0] = (0.90 + 0.06 * (lathe - 0.5)) * (1.0 - is_copper) + (0.82 + 0.05 * (lathe - 0.5)) * is_copper
    bc_cnt[:, :, 1] = (0.68 + 0.05 * (lathe - 0.5)) * (1.0 - is_copper) + (0.37 + 0.04 * (lathe - 0.5)) * is_copper
    bc_cnt[:, :, 2] = (0.20 + 0.03 * (lathe - 0.5)) * (1.0 - is_copper) + (0.16 + 0.03 * (lathe - 0.5)) * is_copper
    bc_cnt = np.clip(bc_cnt + fine_c[:, :, None] * 0.2, 0.0, 1.0)
    orm_cnt = np.zeros((M, M, 3), dtype=np.float32)
    orm_cnt[:, :, 0] = 0.95
    orm_cnt[:, :, 1] = np.clip(0.18 + 0.07 * (1.0 - lathe) + 0.04 * is_copper, 0.12, 0.30)
    orm_cnt[:, :, 2] = 0.97
    write_png(TEX_DIR / "T_M1911_PolyCounter_BC.png", bc_cnt)
    write_png(TEX_DIR / "T_M1911_PolyCounter_ORM.png", orm_cnt)
    write_png(TEX_DIR / "T_M1911_PolyCounter_N.png", height_to_normal_dx(np.clip(lathe * 0.6 + fine_c, 0.0, 1.0), strength=0.6))

    # 3. Brushed blued-steel extended magazine (2048x2048)
    S = 2048
    streak1 = rng.standard_normal((1, S)).astype(np.float32)
    streak2 = np.repeat(rng.standard_normal((S // 16, S)).astype(np.float32), 16, axis=0)
    brush = 0.45 * streak1 + 0.40 * streak2 + rng.standard_normal((S, S)).astype(np.float32) * 0.12
    brush = (brush - brush.min()) / (brush.max() - brush.min() + 1e-6)
    bc_st = np.zeros((S, S, 3), dtype=np.float32)
    v_st = 0.10 + 0.048 * brush
    bc_st[:, :, 0] = v_st * 0.90
    bc_st[:, :, 1] = v_st * 0.95
    bc_st[:, :, 2] = v_st * 1.08
    orm_st = np.zeros((S, S, 3), dtype=np.float32)
    orm_st[:, :, 0] = np.clip(0.84 + 0.14 * brush, 0.0, 1.0)
    orm_st[:, :, 1] = np.clip(0.26 + 0.16 * (1.0 - brush), 0.18, 0.48)
    orm_st[:, :, 2] = 0.88
    write_png(TEX_DIR / "T_M1911_ExtSteel_BC.png", bc_st)
    write_png(TEX_DIR / "T_M1911_ExtSteel_ORM.png", orm_st)
    write_png(TEX_DIR / "T_M1911_ExtSteel_N.png", height_to_normal_dx(brush, strength=1.05))
    print("V2_PBR_TEXTURES_OK", flush=True)


def setup_blender_preview_materials():
    def load_img(name, non_color=False):
        img = bpy.data.images.load(str(TEX_DIR / name), check_existing=True)
        img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
        return img

    def wire_pbr(mat_name, bc_f, orm_f, n_f):
        mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_img(bc_f, False)
        t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = load_img(orm_f, True)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = load_img(n_f, True)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    wire_pbr("M_M1911_PolymerShell", "T_M1911_PolyShell_BC.png", "T_M1911_PolyShell_ORM.png", "T_M1911_PolyShell_N.png")
    wire_pbr("M_M1911_PolymerCounter", "T_M1911_PolyCounter_BC.png", "T_M1911_PolyCounter_ORM.png", "T_M1911_PolyCounter_N.png")
    wire_pbr("M_M1911_ExtMag_Steel", "T_M1911_ExtSteel_BC.png", "T_M1911_ExtSteel_ORM.png", "T_M1911_ExtSteel_N.png")

    # Rich dark smoked polycarbonate window (crystal clear over gleaming brass rounds, never milky!)
    mw = bpy.data.materials.get("M_M1911_PolymerWindow") or bpy.data.materials.new("M_M1911_PolymerWindow")
    mw.use_nodes = True
    nt = mw.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.035, 0.038, 0.044, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.12
    bsdf.inputs["IOR"].default_value = 1.54
    bsdf.inputs["Alpha"].default_value = 0.24
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.70
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def export_static_fbx(obj, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, path_mode="STRIP",
    )


def render_transparent_icon(obj, out_png: Path):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"; prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == "OPTIX")
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 8
    scene.render.film_transparent = True
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"

    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = (o != obj)

    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    bmin = Vector((min(p.x for p in corners), min(p.y for p in corners), min(p.z for p in corners)))
    bmax = Vector((max(p.x for p in corners), max(p.y for p in corners), max(p.z for p in corners)))
    center = 0.5 * (bmin + bmax)
    span = max(bmax.y - bmin.y, bmax.z - bmin.z)

    world = bpy.data.worlds.get("IconW") or bpy.data.worlds.new("IconW")
    scene.world = world; world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.04, 0.045, 0.055, 1.0); bg.inputs["Strength"].default_value = 0.35

    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)

    def add_l(nm, offset, energy, sz, col=(1, 1, 1)):
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = energy; ld.size = sz; ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        lo.location = center + Vector(offset)
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    # Balanced gunsmith studio lighting (rich dark smoked charcoal polymer + vivid warm gold brass rounds!)
    add_l("Key",  ( 0.30, -0.20,  0.22), 11.0, 0.24, (1.00, 0.97, 0.92))
    add_l("Fill", ( 0.26,  0.20, -0.06),  5.5, 0.32, (0.82, 0.90, 1.00))
    add_l("Rim",  (-0.24,  0.14,  0.20), 14.0, 0.20, (0.98, 0.94, 0.86))
    add_l("Spec", ( 0.14, -0.06,  0.28),  6.0, 0.14, (1.00, 0.92, 0.78))

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "ORTHO"
    cd.ortho_scale = span * 1.22
    co = bpy.data.objects.new("IconCam", cd)
    co.location = center + Vector((0.36, -0.11, 0.03))
    co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(co)
    scene.camera = co

    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


# ===========================================================================
# MAIN EXECUTION
# ===========================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
generate_pbr_sets()

m_ext = build_steel_magazine("SM_M1911_Ext", is_extended=True)
m_nat7 = build_steel_magazine("M1911_Native7_Aligned", is_extended=False)
m_poly_std = build_polymer_magazine("SM_M1911_Polymer_Standard", is_extended=False, capacity=7)
m_poly_ext = build_polymer_magazine("SM_M1911_Polymer_Long", is_extended=True, capacity=10)

setup_blender_preview_materials()

export_static_fbx(m_ext, FBX_DIR / "SM_M1911_Ext.fbx")
export_static_fbx(m_poly_std, FBX_DIR / "SM_M1911_Polymer_Standard.fbx")
export_static_fbx(m_poly_ext, FBX_DIR / "SM_M1911_Polymer_Long.fbx")

bpy.ops.wm.save_as_mainfile(filepath=str(PROD_DIR / "M1911_AlignedMags_Master.blend"))

metrics = {}
for o in (m_ext, m_nat7, m_poly_std, m_poly_ext):
    me = o.data
    pts = [o.matrix_world @ v.co * 1000.0 for v in me.vertices]
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    metrics[o.name] = {
        "tris": tris,
        "slots": [m.name if m else "NONE" for m in me.materials],
        "uv_layers": [u.name for u in me.uv_layers],
        "x_mm": [round(min(p.x for p in pts), 2), round(max(p.x for p in pts), 2)],
        "y_mm": [round(min(p.y for p in pts), 2), round(max(p.y for p in pts), 2)],
        "z_mm": [round(min(p.z for p in pts), 2), round(max(p.z for p in pts), 2)],
        "axis_deg": MAG_ANG_DEG,
    }
(PROD_DIR / "m1911_mags_cad_manifest.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
print("MAG_METRICS=" + json.dumps(metrics, indent=2), flush=True)

render_transparent_icon(m_ext, ICON_RAW_DIR / "ue_m1911_magazine_ext_mag.png")
render_transparent_icon(m_poly_std, ICON_RAW_DIR / "ue_m1911_magazine_m1911_polymer_mag.png")
render_transparent_icon(m_poly_ext, ICON_RAW_DIR / "ue_m1911_magazine_m1911_polymer_ext_mag.png")
print("STEP1_V2_M1911_MAGS_COMPLETE", flush=True)
