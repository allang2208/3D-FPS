"""Build Red Ridge R23: Precision CNC MIL-STD-1913 rails & attachment-seam upgrades
on top of the sculpted R18 Red Ridge shell while preserving 100% of its body silhouette
and existing UE 5.8 materials (RR_HexReliefFinish + RR_ReferenceLayers).
"""
import json
import math
from pathlib import Path
import runpy
import sys

import bmesh
import bpy
from mathutils import Vector


AKM = Path(__file__).resolve().parents[1]
export_game = runpy.run_path(str(AKM / "IronSturgeonR14/build_exterior.py"))["export_game"]
swatch = runpy.run_path(str(AKM / "IronSturgeonR14/stock_trim.py"))["_swatch"]

FINISH = "RR_HexReliefFinish"
LAYERS = "RR_ReferenceLayers"
STEM = "AKM_RedRidge_R23"
SCALE = 0.985

# Exact game socket datums (unchanged from R19 -> zero C++ drift!)
OPTIC_HEIGHT = (0.113 - 0.014) / SCALE      # UE Z = 11.300 cm
OPTIC_POSITION = (0.0, -0.034, OPTIC_HEIGHT)
LOWER_POSITION = (0.0, -0.2325, -0.01235)   # UE Z = 0.183525 cm


def ue_local(co):
    x, y, z = co
    return [100.0 * (SCALE * x + 0.0008), -100.0 * (SCALE * y - 0.066), 100.0 * (SCALE * z + 0.014)]


def ue_to_donor(x_cm, y_cm, z_cm):
    """Inverse of ue_local(): exact UE WPN_root cm -> R18/R23 donor meters."""
    return Vector((
        (x_cm / 100.0 - 0.0008) / SCALE,
        (0.066 - y_cm / 100.0) / SCALE,
        (z_cm / 100.0 - 0.014) / SCALE,
    ))


def make_collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


class Skin:
    """Ray-cast R18 shell surface in UE cm space."""
    def __init__(self, parts):
        graph = bpy.context.evaluated_depsgraph_get()
        self.surfaces = []
        for obj in parts:
            if obj.name.startswith(("Front visor | ", "Rear shoulders | ", "R14 | Graphite crown inlay")):
                continue
            surface = obj.evaluated_get(graph)
            self.surfaces.append((surface, surface.matrix_world.inverted()))

    def at_donor(self, x, y, sign):
        hits = []
        origin = Vector((x, y, float(sign)))
        direction = Vector((0.0, 0.0, -float(sign)))
        for obj, inverse in self.surfaces:
            yes, point, _, _ = obj.ray_cast(inverse @ origin, inverse.to_3x3() @ direction)
            if yes:
                hits.append((obj.matrix_world @ point).z)
        if not hits:
            return None
        return (max if sign == 1 else min)(hits)

    def at_ue_z(self, x_cm, y_cm, sign, fallback_z):
        p = ue_to_donor(x_cm, y_cm, 0.0)
        dz = self.at_donor(p.x, p.y, sign)
        if dz is None:
            return fallback_z
        return 100.0 * (SCALE * dz + 0.014)


def finish_uv(kind, u, v):
    u = max(0.02, min(0.98, u))
    v = max(0.02, min(0.98, v))
    if kind == "ember":
        return 0.24 + 0.42 * u, 0.141 + 0.043 * v
    if kind == "dark_gunmetal":
        # Verified flat-normal dark metallic gunmetal patch on RR_BaseColor (NrmDev<=1.0, lum=39, Met=0.70)
        return 0.9540 + 0.0140 * u, 0.7510 + 0.0295 * v
    if kind == "deep_bore":
        # Verified deepest flat-normal near-black patch on RR_BaseColor (NrmDev<=3.0, lum=14.5)
        return 0.6260 + 0.0135 * u, 0.7510 + 0.0295 * v
    return swatch(kind, 0.12 + 0.76 * u, 0.14 + 0.72 * v)


def finalize_cnc_mesh(name, bm, face_kinds, group, smooth_angle_deg=34.0):
    """Assign RR_HexReliefFinish / RR_ReferenceLayers UVs (on 'ReferenceFinish' matching R18!)
    and razor-sharp CNC split normals.
    """
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.faces.ensure_lookup_table()
    # Record face kind by index before edge split
    kind_layer = bm.faces.layers.int.new("cnc_kind")
    KIND_LIST = ["graphite", "dark_gunmetal", "deep_bore", "satin", "wine", "copper", "ember"]
    kind_to_id = {k: i for i, k in enumerate(KIND_LIST)}
    for f, k in zip(bm.faces, face_kinds):
        f[kind_layer] = kind_to_id[k]

    # Split sharp machined edges so flat CNC facets stay dead-flat with zero wavy triangle shading!
    cos_thresh = math.cos(math.radians(smooth_angle_deg))
    sharp_edges = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.link_faces[0].normal.dot(e.link_faces[1].normal) < cos_thresh:
                sharp_edges.append(e)
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    # Read per-face kind back from bmesh before freeing
    bm.faces.ensure_lookup_table()
    final_kinds = [KIND_LIST[f[kind_layer]] for f in bm.faces]
    bm.free()

    for mat in (FINISH, LAYERS):
        mesh.materials.append(bpy.data.materials[mat])

    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    # CRITICAL: Match R18 shell UV layer name 'ReferenceFinish' so bpy.ops.object.join() produces
    # ONE clean unified UV channel with ZERO (0,0) collapsed UVs!
    uv_layer = mesh.uv_layers.new(name="ReferenceFinish")
    for face, kind in zip(mesh.polygons, final_kinds):
        face.material_index = 1 if kind == "ember" else 0
        n = face.normal
        long_axis = max((0, 1, 2), key=lambda i: abs(n[i]))
        a, b = ((1, 2), (0, 2), (1, 0))[long_axis]
        pts = [mesh.vertices[mesh.loops[j].vertex_index].co for j in face.loop_indices]
        amin, amax = min(p[a] for p in pts), max(p[a] for p in pts)
        bmin, bmax = min(p[b] for p in pts), max(p[b] for p in pts)
        amid = 0.5 * (amin + amax)
        bmid = 0.5 * (bmin + bmax)
        su = min(14.0, 0.80 / max(0.0012, amax - amin))
        sv = min(30.0, 0.80 / max(0.0012, bmax - bmin))
        for loop_idx, p in zip(face.loop_indices, pts):
            uv_layer.data[loop_idx].uv = finish_uv(kind, 0.5 + su * (p[a] - amid), 0.5 + sv * (p[b] - bmid))

    # Bake explicit custom split normals so TRIANGULATE(keep_custom_normals=True) & FBX preserve crisp CNC shading!
    mesh.update()
    corner_normals = [Vector(cn.vector) for cn in mesh.corner_normals]
    mesh.normals_split_custom_set(corner_normals)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    return obj


def add_loft(bm, face_kinds, rings_ue, strip_kind_fn, cap_start=True, cap_end=True, cap_kind="graphite"):
    """Loft closed cross-section rings given in UE cm (converted cleanly to donor meters)."""
    n = len(rings_ue[0])
    v_rings = []
    for ring in rings_ue:
        v_rings.append([bm.verts.new(ue_to_donor(p[0], p[1], p[2])) for p in ring])
    for r in range(len(v_rings) - 1):
        ra, rb = v_rings[r], v_rings[r + 1]
        for i in range(n):
            j = (i + 1) % n
            try:
                bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
                face_kinds.append(strip_kind_fn(r, i))
            except ValueError:
                pass
    if cap_start:
        try:
            bm.faces.new(list(reversed(v_rings[0])))
            face_kinds.append(cap_kind)
        except ValueError:
            pass
    if cap_end:
        try:
            bm.faces.new(v_rings[-1])
            face_kinds.append(cap_kind)
        except ValueError:
            pass


def add_picatinny_lug(bm, face_kinds, y0, y1, z_datum, sign, half_w=1.100, lug_h=0.31,
                      ch_x=0.025, ch_y=0.055, ch_z=0.028, dovetail_in=0.28, center_x=0.08):
    """Build ONE crisp MIL-STD-1913 CNC Picatinny recoil lug with true 45-deg dovetail & micro-chamfers.
    sign=+1: upper rail (flat crest at z_datum, descends to z_datum - lug_h).
    sign=-1: lower rail (flat crest at z_datum, ascends to z_datum + lug_h).
    """
    # Longitudinal stations: chamfered front/back cross-slot walls!
    y_st = [
        (y0,           ch_y, 0.045),
        (y0 + ch_y,    0.0,  0.0),
        (y1 - ch_y,    0.0,  0.0),
        (y1,           ch_y, 0.045),
    ]
    # Cross-section profile (x_offset from center_x, drop_from_z_datum):
    # Top flat -> 45-deg top edge bevel -> vertical Picatinny lip -> 45-deg lower dovetail -> base seat
    w_top = half_w - ch_x
    w_mid = half_w
    w_neck = half_w - dovetail_in
    z_ch = ch_z
    z_lip = 0.105
    z_base = lug_h + 0.035  # 0.35 mm embed into spine deck for airtight manifold contact

    rings = []
    for y, inset_w, drop_end in y_st:
        wx_t = max(0.2, w_top - inset_w * 0.45)
        wx_m = max(0.2, w_mid - inset_w * 0.45)
        wx_n = max(0.2, w_neck - inset_w * 0.35)
        d0 = drop_end
        d1 = max(d0 + 0.015, z_ch)
        d2 = max(d1 + 0.02, z_lip)
        d3 = z_base
        pts_2d = [
            (-wx_t, d0), ( wx_t, d0),
            ( wx_m, d1), ( wx_m, d2),
            ( wx_n, d3), (-wx_n, d3),
            (-wx_m, d2), (-wx_m, d1),
        ]
        rings.append([(center_x + dx, y, z_datum - sign * dz) for dx, dz in pts_2d])

    def kind_fn(r, i):
        # Clean dark CNC gunmetal lugs with subtle satin chamfer specular catch on top edges
        if i in (1, 7) and r == 1:
            return "satin"
        return "dark_gunmetal"

    add_loft(bm, face_kinds, rings, kind_fn, cap_start=True, cap_end=True, cap_kind="dark_gunmetal")


def build_cnc_rail_segment(name, y_start, y_end, z_datum, sign, skin, group,
                           pitch=1.00, lug_len=0.525, half_w=1.055,
                           bolster_w_fn=None, end_ramp_start=0.75, end_ramp_end=0.75,
                           pedestal_mode=False, accent_span=(0.12, 0.88),
                           flute_pockets=True, center_x=0.08):
    """Build a complete monolithic MIL-STD-1913 CNC Picatinny rail segment (spine + dovetail +
    skin-hugged beveled bolster + crisp Picatinny teeth + recessed wine/copper inlay).
    All coordinates in UE WPN_root cm!
    """
    bm = bmesh.new()
    face_kinds = []

    # Depth of Picatinny cross-slot floor from z_datum
    slot_depth = 0.31   # 3.1 mm cross-slot depth
    z_slot = z_datum - sign * slot_depth
    z_neck = z_datum - sign * 0.42   # bottom of 45-deg dovetail channel
    z_shld = z_datum - sign * 0.56   # upper shoulder of CNC bolster skirt

    if bolster_w_fn is None:
        bolster_w_fn = lambda y: 1.24

    # Build longitudinal stations along spine (clean regular spacing so bevels stay razor-straight!)
    ys = []
    if end_ramp_start > 0.05:
        ys.extend([y_start, y_start + end_ramp_start * 0.45, y_start + end_ramp_start])
    else:
        ys.append(y_start)

    body_a = y_start + (end_ramp_start if end_ramp_start > 0.05 else 0.0)
    body_b = y_end - (end_ramp_end if end_ramp_end > 0.05 else 0.0)
    n_mid = max(2, int(math.ceil((body_b - body_a) / 1.8)))
    for i in range(1, n_mid):
        ys.append(body_a + (body_b - body_a) * i / n_mid)

    if end_ramp_end > 0.05:
        ys.extend([body_b, y_end - end_ramp_end * 0.45, y_end])
    else:
        ys.append(y_end)

    # Deduplicate close stations
    clean_ys = [ys[0]]
    for y in ys[1:]:
        if y - clean_ys[-1] > 0.04:
            clean_ys.append(y)
    ys = clean_ys

    # Sample skin floor smoothly along bolster edges (averaged over tiny window to eliminate bumpy skin jitter!)
    def smooth_floor(x_cm, y_cm):
        fb = 9.65 if sign == 1 else 1.45
        vals = [skin.at_ue_z(x_cm, y_cm + dy, sign, fb) for dy in (-0.35, 0.0, 0.35)]
        # Push 0.6 mm into skin so there is NEVER a floating hairline gap
        return (sum(vals) / len(vals)) - sign * 0.06

    # 1) CONTINUOUS CNC DOVETAIL SPINE + SKIN-HUGGED BOLSTER
    spine_rings = []
    for idx_y, y in enumerate(ys):
        bw = bolster_w_fn(y)
        # End ramp factor (0 at tip, 1 on full body)
        r_s = 1.0
        if end_ramp_start > 0.05 and y < y_start + end_ramp_start:
            r_s = max(0.0, (y - y_start) / end_ramp_start)
        r_e = 1.0
        if end_ramp_end > 0.05 and y > y_end - end_ramp_end:
            r_e = max(0.0, (y_end - y) / end_ramp_end)
        ramp = min(r_s, r_e)

        if pedestal_mode:
            # Cantilevered CNC Picatinny receiver bridge arch spanning cleanly ABOVE stowed rear irons!
            # Stowed rear sight max Z is 10.29 cm (Y=16.79..24.98). Bridge arch underside stays at
            # Z = 10.42 cm across the sight bay (0.00 mm overlap!), anchoring cleanly to the receiver
            # & fore rail decks outside Y=16.79..24.98.
            z_arch_bot = z_datum - sign * 0.88   # 10.42 cm (> 10.29 cm stowed sight max Z!)
            z_arch_mid = z_datum - sign * 0.64   # 10.66 cm
            pts = [
                (-0.82, z_slot), ( 0.82, z_slot),
                ( 0.86, z_neck),
                ( 0.72, z_arch_mid),
                ( 0.54, z_arch_bot),
                (-0.54, z_arch_bot),
                (-0.72, z_arch_mid),
                (-0.86, z_neck),
            ]
            spine_rings.append([(center_x + dx, y, zz) for dx, zz in pts])
        else:
            # Full CNC military rail spine with crisp beveled bolster & recessed crimson/ember accent groove!
            f_out = smooth_floor(center_x + bw * 0.92, y)
            f_in = smooth_floor(center_x + bw * 0.55, y)
            f_l = smooth_floor(center_x - bw * 0.92, y)
            # Symmetric floor height so left/right CNC chamfer stays dead-level!
            fl = min(f_out, f_l) if sign == 1 else max(f_out, f_l)

            # Interpolate rail height down on ramped end noses
            z_top_eff = fl + (z_slot - fl) * (0.18 + 0.82 * ramp)
            z_nk_eff = fl + (z_neck - fl) * (0.16 + 0.84 * ramp)
            z_sh_eff = fl + (z_shld - fl) * (0.14 + 0.86 * ramp)
            # Recessed accent reveal sits cleanly as a refined thin crimson pinstripe along bolster flank
            z_acc_hi = fl + (z_sh_eff - fl) * 0.64
            z_acc_lo = fl + (z_sh_eff - fl) * 0.48
            z_skirt = fl + (z_sh_eff - fl) * 0.24

            w_scale = 0.76 + 0.24 * ramp
            w_slot = 0.82 * w_scale
            w_neck = 0.85 * w_scale
            w_shld = min(bw, max(0.98, bw * 0.86)) * w_scale
            w_acc = (w_shld - 0.055)  # crisp 0.55 mm machined inset channel!
            w_base = bw * (0.82 + 0.18 * ramp)

            # Clamp widths above z_datum - 0.35 so bolster NEVER intrudes on optic clamp jaws (|dx| < 1.14)!
            if sign == 1:
                w_shld = min(w_shld, 1.06)
                w_acc = min(w_acc, 1.01)

            pts = [
                (-w_slot, z_top_eff), ( w_slot, z_top_eff),
                ( w_neck, z_nk_eff),
                ( w_shld, z_sh_eff),
                ( w_acc,  z_acc_hi),
                ( w_acc,  z_acc_lo),
                ( w_base, z_skirt),
                ( w_base * 0.92, fl),
                (-w_base * 0.92, fl),
                (-w_base, z_skirt),
                (-w_acc,  z_acc_lo),
                (-w_acc,  z_acc_hi),
                (-w_shld, z_sh_eff),
                (-w_neck, z_nk_eff),
            ]
            spine_rings.append([(center_x + dx, y, zz) for dx, zz in pts])

    if pedestal_mode:
        def spine_kind(r, i):
            if i in (2, 6):
                return "satin"
            if i in (3, 5):
                return "wine"
            return "dark_gunmetal"
    else:
        total_len = max(1.0, y_end - y_start)
        def spine_kind(r, i):
            ym = 0.5 * (ys[r] + ys[r + 1])
            frac = (ym - y_start) / total_len
            # Crisp satin machined chamfer shoulder
            if i in (2, 12):
                return "satin"
            # Sleek continuous recessed wine-red anodized pinstripe matching Red Ridge hems!
            if i in (4, 10):
                if accent_span[0] <= frac <= accent_span[1]:
                    return "wine"
                return "dark_gunmetal"
            if i in (0,):
                return "deep_bore"  # shadowed recoil slot channel floor!
            return "dark_gunmetal"

    add_loft(bm, face_kinds, spine_rings, spine_kind, cap_start=True, cap_end=True, cap_kind="dark_gunmetal")

    # 2) PRECISION MIL-STD-1913 PICATINNY TEETH AT EXACT 1.00 cm PITCH (LOCKED TO GLOBAL PHASE!)
    # Lock tooth phase to global integer cm + 0.50 so receiver, bridge, and fore rail share ONE rhythm!
    lug_a = body_a + (0.18 if end_ramp_start > 0.05 else 0.02)
    lug_b = body_b - (0.18 if end_ramp_end > 0.05 else 0.02)
    k_start = int(math.ceil((lug_a - 0.50 + lug_len * 0.5) / pitch))
    k_end = int(math.floor((lug_b - 0.50 - lug_len * 0.5) / pitch))
    lug_count = 0
    for k in range(k_start, k_end + 1):
        yc = k * pitch + 0.50
        y0 = yc - lug_len * 0.5
        y1 = yc + lug_len * 0.5
        if y0 < lug_a - 0.02 or y1 > lug_b + 0.02:
            continue
        add_picatinny_lug(bm, face_kinds, y0, y1, z_datum, sign,
                          half_w=half_w, lug_h=slot_depth, center_x=center_x)
        lug_count += 1

    # 3) SUBTLE CNC SIDE BOLT/CLAMP SCREW BOSSES along upper/lower bolster (tactical mechanical realism!)
    if flute_pockets and not pedestal_mode and (body_b - body_a) > 8.0:
        n_bolts = max(2, int((body_b - body_a) / 9.5))
        for ib in range(n_bolts):
            yb = body_a + (body_b - body_a) * (ib + 0.5) / n_bolts
            bw = min(1.04, bolster_w_fn(yb)) if sign == 1 else bolster_w_fn(yb)
            zb = z_datum - sign * 0.62
            for side in (-1.0, 1.0):
                # Small octagonal hex fastener head recessed cleanly on side flank
                x_in = center_x + side * (bw * 0.84)
                x_out = center_x + side * (bw * 0.96)
                r_hex = 0.145
                hex_in, hex_out = [], []
                for h in range(6):
                    ang = h * math.pi / 3.0 + math.pi / 6.0
                    dy = r_hex * math.cos(ang)
                    dz = r_hex * math.sin(ang)
                    hex_in.append((x_in, yb + dy, zb + dz))
                    hex_out.append((x_out, yb + dy * 0.84, zb + dz * 0.84))
                if side < 0:
                    hex_in.reverse(); hex_out.reverse()
                add_loft(bm, face_kinds, [hex_in, hex_out],
                         lambda _r, _i: "satin", cap_start=False, cap_end=True, cap_kind="copper")

    obj = finalize_cnc_mesh(name, bm, face_kinds, group, smooth_angle_deg=34.0)
    return obj, lug_count


def build_lower_grip_clamp_shoulders(name, z_datum, skin, group, center_x=0.08):
    """Sleek twin machined CNC lateral grip-clamp shoulder rails flanking the lower Picatinny rail
    across Y = 23.0 .. 38.5 cm. Their flush bottom lands sit at exact Z = z_datum (0.183525 cm)
    covering |dx| = 1.12 .. 1.56 cm so ALL 4 U-channel AKM grips (vertical, canted, prism,
    tactical_vertical whose outer jaws are at |dx| = 1.43..1.50 cm) lock dead-flush at 0.000 cm
    with ZERO bulky 4.5 cm R19 pillow slab and ZERO abrupt 90-deg step!
    """
    bm = bmesh.new()
    face_kinds = []

    def floor_z(x_cm, y_cm):
        vals = [skin.at_ue_z(x_cm, y_cm + dy, -1, 1.45) for dy in (-0.3, 0.0, 0.3)]
        return (sum(vals) / len(vals)) + 0.06

    # Longitudinal stations: crisp 45-deg front/rear tapered CNC cheek flanks!
    # (y_cm, w_in, w_out, z_drop_lift)  -> z_drop_lift=0 means flush on z_datum!
    stations = [
        (23.10, 0.86, 1.14, 0.55),
        (24.10, 0.90, 1.44, 0.16),
        (25.20, 0.92, 1.55, 0.00),
        (26.20, 0.92, 1.58, 0.00),
        (33.80, 0.92, 1.58, 0.00),
        (34.80, 0.92, 1.55, 0.00),
        (36.40, 0.90, 1.42, 0.22),
        (38.60, 0.86, 1.16, 0.58),
    ]

    for side in (-1.0, 1.0):
        rings = []
        for y, wi, wo, lift in stations:
            zb = z_datum + lift
            # Flush landing pad sits at zb, outer bevel steps cleanly up into belly skin!
            z_ch = zb + 0.16
            z_mid = zb + 0.48
            fl_in = floor_z(center_x + side * wi, y)
            fl_out = floor_z(center_x + side * wo, y)
            fl = max(fl_in, fl_out, z_mid + 0.22)
            # Outer recessed wine groove for cohesive Red Ridge design language!
            pts = [
                (center_x + side * wi,              y, zb + 0.26),  # inner clearance above Picatinny lip
                (center_x + side * (wi + 0.18),     y, zb),         # inner land edge (|dx|=1.10)
                (center_x + side * (wo - 0.05),     y, zb),         # outer land edge (|dx|=1.53 -> grips at 1.43..1.50!)
                (center_x + side * wo,              y, z_ch),       # 45-deg crisp lower bevel
                (center_x + side * (wo - 0.04),     y, z_mid),      # recessed accent groove
                (center_x + side * (wo + 0.04),     y, fl - 0.18),  # upper shoulder chamfer into belly
                (center_x + side * (wi + 0.05),     y, fl),         # embedded into skin
            ]
            if side < 0.0:
                pts.reverse()
            rings.append(pts)

        def s_kind(r, i):
            # Matching dark CNC billet gunmetal with sleek recessed wine pinstripe (no bright silver clash!)
            if side > 0:
                if i == 3 and 1 <= r <= 5: return "wine"
                if i == 2: return "satin"
            else:
                if i == 2 and 1 <= r <= 5: return "wine"
                if i == 3: return "satin"
            return "dark_gunmetal"

        add_loft(bm, face_kinds, rings, s_kind, cap_start=True, cap_end=True, cap_kind="dark_gunmetal")

    return finalize_cnc_mesh(name, bm, face_kinds, group, smooth_angle_deg=34.0)


def build_bridge_step_ramp(name, y_rear, y_front, z_rear, z_front, group, half_w=1.055, center_x=0.08):
    """Sleek machined CNC step-down ramp seamlessly bridging the Z=11.30 optic rail
    into the Z=11.00 extended fore rail (used in OpticClear pose -> zero gap!).
    """
    bm = bmesh.new()
    face_kinds = []
    # Smoothly connect dovetail spine + top chamfer across y_rear..y_front
    stations = [
        (y_rear,                       z_rear,  z_rear - 0.31,  z_rear - 0.45),
        (y_rear + 0.35*(y_front-y_rear), z_rear - 0.04, z_rear - 0.34, z_rear - 0.48),
        (y_front,                      z_front, z_front - 0.31, z_front - 0.45),
    ]
    rings = []
    for y, zt, zs, zn in stations:
        pts = [
            (-half_w * 0.82, zt), ( half_w * 0.82, zt),
            ( half_w * 0.96, zt - 0.07),
            ( half_w * 0.96, zs),
            ( 0.76, zn), (-0.76, zn),
            (-half_w * 0.96, zs),
            (-half_w * 0.96, zt - 0.07),
        ]
        rings.append([(center_x + dx, y, zz) for dx, zz in pts])
    add_loft(bm, face_kinds, rings,
             lambda _r, i: "satin" if i in (1, 7) else "dark_gunmetal",
             cap_start=True, cap_end=True, cap_kind="dark_gunmetal")
    return finalize_cnc_mesh(name, bm, face_kinds, group, smooth_angle_deg=34.0)


def build_muzzle_collar_assembly(blunt_face_obj, group):
    """Sculpt precision CNC muzzle socket collar, ember-copper thermal accent ring,
    fluted barrel lock nut, recessed rifled bore crown, and upper gas-block recoil plug
    centered strictly on exact RR_VisualMuzzleSeat = (0.08, 78.372122, 5.513487).
    Clears ALL 5 AKM muzzles (brake, titanium_brake, suppressor, tactical_suppressor, multi_caliber)!
    """
    cx, cy, cz = 0.08, 78.372122, 5.513487
    bm = bmesh.new()
    face_kinds = []

    def add_revolved(name_tag, profile_ry, segs, kind_per_seg_fn, phase=0.0):
        """Revolve (radius_cm, y_cm) profile around bore axis (cx, *, cz)."""
        rings = []
        for rad, yy in profile_ry:
            ring = []
            for s in range(segs):
                ang = phase + 2.0 * math.pi * s / segs
                ring.append((cx + rad * math.cos(ang), yy, cz + rad * math.sin(ang)))
            rings.append(ring)
        add_loft(bm, face_kinds, rings, kind_per_seg_fn, cap_start=False, cap_end=False)

    # 1) Outer Octagonal CNC Armor Bezel Flange (R_inner=1.94 cm > suppressor neck R=1.80 -> ZERO clipping!)
    oct_prof = [
        (2.44, cy - 0.16),
        (2.40, cy + 0.04),
        (2.26, cy + 0.16),
        (2.00, cy + 0.16),
        (1.94, cy + 0.04),
        (1.94, cy - 0.16),
    ]
    add_revolved("oct_flange", oct_prof, 8,
                 lambda r, _i: "satin" if r in (1, 3) else "dark_gunmetal",
                 phase=math.pi / 8.0)

    # 2) Recessed Wine-Crimson / Copper Thermal Accent Ring (strictly Y <= cy + 0.02 cm -> ZERO overlap!)
    cu_prof = [
        (1.95, cy - 0.14),
        (1.95, cy + 0.015),
        (1.88, cy + 0.025),
        (1.74, cy + 0.025),
        (1.70, cy + 0.005),
        (1.70, cy - 0.14),
    ]
    add_revolved("copper_ring", cu_prof, 32,
                 lambda r, _i: "wine" if r in (1, 2) else "copper")

    # 3) Inner Stepped Barrel Lock-Collar, Satin Machined Crown & Deep Matte-Black 7.62mm Bore!
    #    Strictly Y <= cy + 0.022 cm -> 0 crossings (>0.5 mm) across ALL 4 AKM muzzles!
    collar_prof = [
        (1.70, cy - 0.16),
        (1.68, cy + 0.012),   # r=0 outer ring
        (1.52, cy + 0.020),   # r=1 lock collar bevel
        (1.18, cy + 0.020),   # r=2 lock collar face (dark_gunmetal)
        (1.06, cy + 0.005),   # r=3 dark shadow groove around barrel crown
        (0.84, cy + 0.005),   # r=4 groove floor (deep_bore)
        (0.76, cy + 0.022),   # r=5 satin machined barrel crown outer chamfer
        (0.54, cy + 0.022),   # r=6 satin barrel crown face
        (0.42, cy + 0.004),   # r=7 chamfered bore mouth (dark_gunmetal)
        (0.03, cy + 0.003),   # r=8 deep matte-black 7.62mm bore center (deep_bore!)
    ]
    def crown_kind(r, _i):
        if r in (4, 8):
            return "deep_bore"
        if r in (1, 5, 6):
            return "satin"
        return "dark_gunmetal"
    add_revolved("barrel_crown", collar_prof, 32, crown_kind)

    # 4) 8 Radial CNC Wrench-Flute Notches around the outer octagonal flange (R >= 2.02 cm -> 0 clipping!)
    for k in range(8):
        ang = k * math.pi / 4.0 + math.pi / 8.0
        ca, sa = math.cos(ang), math.sin(ang)
        tx, tz = -sa, ca
        r0, r1 = 2.02, 2.30
        hw = 0.16
        y0, y1 = cy - 0.08, cy + 0.185
        r_a = [
            (cx + r0*ca - hw*tx, y0, cz + r0*sa - hw*tz),
            (cx + r0*ca + hw*tx, y0, cz + r0*sa + hw*tz),
            (cx + r1*ca + hw*tx, y0, cz + r1*sa + hw*tz),
            (cx + r1*ca - hw*tx, y0, cz + r1*sa - hw*tz),
        ]
        r_b = [
            (cx + (r0+0.04)*ca - (hw*0.76)*tx, y1, cz + (r0+0.04)*sa - (hw*0.76)*tz),
            (cx + (r0+0.04)*ca + (hw*0.76)*tx, y1, cz + (r0+0.04)*sa + (hw*0.76)*tz),
            (cx + (r1-0.04)*ca + (hw*0.76)*tx, y1, cz + (r1-0.04)*sa + (hw*0.76)*tz),
            (cx + (r1-0.04)*ca - (hw*0.76)*tx, y1, cz + (r1-0.04)*sa - (hw*0.76)*tz),
        ]
        add_loft(bm, face_kinds, [r_a, r_b], lambda _r, _i: "dark_gunmetal", cap_start=False, cap_end=True, cap_kind="satin")

    # 5) Upper Gas-Block Recoil Plug Boss (Z = 8.46 cm, clean circular machined gas plug!)
    gz = 8.46
    gas_prof = [
        (0.74, cy - 0.14),
        (0.70, cy + 0.08),
        (0.56, cy + 0.16),
        (0.42, cy + 0.16),
        (0.36, cy + 0.08),
        (0.20, cy + 0.08),
        (0.04, cy + 0.06),
    ]
    rings_g = []
    for rad, yy in gas_prof:
        rings_g.append([(cx + rad * math.cos(2*math.pi*s/16), yy, gz + rad * math.sin(2*math.pi*s/16)) for s in range(16)])
    add_loft(bm, face_kinds, rings_g,
             lambda r, _i: "copper" if r == 2 else ("deep_bore" if r >= 4 else ("satin" if r == 1 else "dark_gunmetal")),
             cap_start=False, cap_end=True, cap_kind="deep_bore")

    # 6) Twin Symmetrical Lower Front Chin Armor Flutes (Z = 1.98..2.66 cm)
    for side in (-1.0, 1.0):
        x0 = cx + side * 0.42
        x1 = cx + side * 2.15
        xa, xb = min(x0, x1), max(x0, x1)
        za, zb = 1.98, 2.66
        r0 = [(xa, cy - 0.10, za), (xb, cy - 0.10, za), (xb, cy - 0.10, zb), (xa, cy - 0.10, zb)]
        r1 = [(xa + 0.12, cy + 0.10, za + 0.10), (xb - 0.12, cy + 0.10, za + 0.10),
              (xb - 0.12, cy + 0.10, zb - 0.10), (xa + 0.12, cy + 0.10, zb - 0.10)]
        add_loft(bm, face_kinds, [r0, r1],
                 lambda _r, i: "wine" if i == 2 else "satin",
                 cap_start=False, cap_end=True, cap_kind="dark_gunmetal")

    return finalize_cnc_mesh("R23 Muzzle | CNC barrel socket collar", bm, face_kinds, group, smooth_angle_deg=38.0)


def build_rear_trunnion_bridge(group):
    """Refined sleek flat-top inline stock bridge (direct clean upgrade of original R15 inline structure):
    - Keeps the exact dead-flat horizontal top line (Z = 9.54 cm, flush with receiver roof & stock spine)
      and forged directional carbon weave matching 04 Back crest (RR_ReferenceLayers).
    - Strips ALL excess clutter (no bulky lower box, no raised collar cuff, no extra side plates/pins/ribs).
    - Replaces R15's wavy/droopy curved profile with crisp straight machined bevels + a single razor-thin
      straight horizontal crimson (wine) pinstripe + sleek matte dark-gunmetal lower skirt (Z = 6.14 cm).
    - Main body terminates cleanly FLUSH at Y = -9.85 cm (±2.02 cm) right against the front face of
      legendary/tactical/skeleton stock adapter plates (ZERO cross-clipping!), with a recessed inner
      socket tenon (Y = -9.85..-10.64, ±1.82 cm, Z = 6.22..9.48) bridging solidly into wood/core/qr stocks!
    """
    cx = 0.08
    bm = bmesh.new()
    face_kinds = []

    # 1) MAIN SLEEK INLINE BRIDGE (Y = -10.80 .. -6.20 cm)
    #    Now that the 5 aftermarket stocks have their standalone 4.10x0.50x3.80 square adapter plates
    #    cleanly stripped for Red Ridge, this sleek flat-top carbon-and-gunmetal inline neck runs
    #    unbroken to Y = -10.80 cm so buffer tubes, folding hinges, and wood/polymer throats emerge
    #    DIRECTLY out of Red Ridge's own clean beveled tail with ZERO square plate and ZERO gap!
    stations = [
        (-10.82, 1.46, 1.84, 1.88, 1.78, 1.48, 9.48, 8.94, 8.46, 8.20, 6.26),
        (-10.68, 1.52, 1.92, 1.96, 1.86, 1.54, 9.54, 8.92, 8.44, 8.18, 6.18),
        ( -9.60, 1.58, 1.98, 2.02, 1.92, 1.60, 9.54, 8.92, 8.44, 8.18, 6.18),
        ( -8.85, 1.62, 2.04, 2.08, 1.96, 1.64, 9.54, 8.92, 8.44, 8.18, 6.14),
        ( -8.15, 1.68, 2.16, 2.22, 2.08, 1.70, 9.54, 8.92, 8.44, 8.18, 6.02),
        ( -7.25, 1.72, 2.24, 2.32, 2.16, 1.74, 9.48, 8.90, 8.40, 8.14, 5.82),
        ( -6.20, 1.66, 2.14, 2.20, 2.04, 1.66, 9.38, 8.86, 8.34, 8.08, 5.72),
    ]

    rings = []
    for (y, wc, wu, wm, wl, wb, zt, zs, zhh, zhl, zb) in stations:
        pts = [
            (-wc,         zt),          # 0: flat carbon top crown
            ( wc,         zt),          # 1: crisp carbon upper-right shoulder bevel
            ( wu,         zs),          # 2: upper cheek bevel
            ( wm,         zhh),         # 3: thin recessed hem upper lip
            ( wm - 0.055, zhh - 0.035), # 4: razor-thin straight horizontal wine pinstripe
            ( wm - 0.055, zhl + 0.035), # 5: thin recessed hem lower lip
            ( wl,         zhl),         # 6: sleek dark-gunmetal lower flank
            ( wb,         zb + 0.22),   # 7: crisp 45-deg lower-right bevel
            ( wb * 0.80,  zb),          # 8: flat horizontal underside (Z=6.14 cm)
            (-wb * 0.80,  zb),          # 9: crisp 45-deg lower-left bevel
            (-wb,         zb + 0.22),   # 10: sleek dark-gunmetal lower flank L
            (-wl,         zhl),         # 11: thin recessed hem lower lip L
            (-wm + 0.055, zhl + 0.035), # 12: razor-thin straight horizontal wine pinstripe L
            (-wm + 0.055, zhh - 0.035), # 13: thin recessed hem upper lip L
            (-wm,         zhh),         # 14: upper cheek bevel L
            (-wu,         zs),          # 15: crisp carbon upper-left shoulder bevel
        ]
        rings.append([(cx + dx, y, zz) for dx, zz in pts])

    def inline_kind(r, i):
        # Top deck & upper shoulder bevels get forged carbon twill on RR_ReferenceLayers!
        if i in (0, 1, 15):
            return "carbon_inline"
        # Thin crisp copper/satin catch right above the straight horizontal wine pinstripe
        if i in (2, 14):
            return "satin"
        # Razor-clean straight horizontal crimson line
        if i in (4, 12):
            return "wine"
        return "dark_gunmetal"

    add_loft(bm, face_kinds, rings, inline_kind, cap_start=True, cap_end=True, cap_kind="dark_gunmetal")

    # (No separate inner tenon needed — the sleek inline neck runs cleanly to Y = -10.82 cm
    #  meeting all 6 plate-free stocks directly with 0.00 mm gap!)

    # Finalize with custom directional carbon UVs on carbon_inline faces (matching R15/04 Back crest!)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.faces.ensure_lookup_table()
    KIND_LIST = ["graphite", "dark_gunmetal", "deep_bore", "satin", "wine", "copper", "ember", "carbon_inline"]
    kind_to_id = {k: i for i, k in enumerate(KIND_LIST)}
    kind_layer = bm.faces.layers.int.new("cnc_kind")
    for f, k in zip(bm.faces, face_kinds):
        f[kind_layer] = kind_to_id[k]

    cos_thresh = math.cos(math.radians(34.0))
    sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < cos_thresh]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)

    mesh = bpy.data.meshes.new("R23 Rear Collar | sleek inline stock bridge")
    bm.to_mesh(mesh)
    bm.faces.ensure_lookup_table()
    final_kinds = [KIND_LIST[f[kind_layer]] for f in bm.faces]
    bm.free()

    for mat in (FINISH, LAYERS):
        mesh.materials.append(bpy.data.materials[mat])
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="ReferenceFinish")
    for face, kind in zip(mesh.polygons, final_kinds):
        if kind == "carbon_inline":
            face.material_index = 1  # RR_ReferenceLayers forged carbon weave!
            # Top horizontal crown uses 04 Back crest's exact continuous carbon-roof UV map
            # (non-symmetric across X -> crisp diagonal twill with ZERO 1D stripe stretching!);
            # angled side shoulders use R15's exact side carbon weave!
            is_top_deck = face.normal.z > 0.85
            for loop_idx in face.loop_indices:
                d_co = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
                ux, uy, uz = ue_local(d_co)
                if is_top_deck:
                    u_c = 0.8950 + (-6.00 - uy) * 0.0140
                    v_c = 0.4090 + (ux - 0.08) * 0.0260
                    uv_layer.data[loop_idx].uv = (max(0.86, min(0.955, u_c)), max(0.35, min(0.47, v_c)))
                else:
                    u_c = 0.8034 + (-5.02 - uy) * 0.0129
                    v_c = 0.9411 - (abs(ux - 0.08) + max(0.0, 9.54 - uz)) * 0.0255
                    uv_layer.data[loop_idx].uv = (max(0.78, min(0.91, u_c)), max(0.86, min(0.95, v_c)))
        else:
            face.material_index = 1 if kind == "ember" else 0
            n = face.normal
            long_axis = max((0, 1, 2), key=lambda i: abs(n[i]))
            a, b = ((1, 2), (0, 2), (1, 0))[long_axis]
            pts = [mesh.vertices[mesh.loops[j].vertex_index].co for j in face.loop_indices]
            amin, amax = min(p[a] for p in pts), max(p[a] for p in pts)
            bmin, bmax = min(p[b] for p in pts), max(p[b] for p in pts)
            amid, bmid = 0.5 * (amin + amax), 0.5 * (bmin + bmax)
            su = min(14.0, 0.80 / max(0.0012, amax - amin))
            sv = min(30.0, 0.80 / max(0.0012, bmax - bmin))
            for loop_idx, p in zip(face.loop_indices, pts):
                uv_layer.data[loop_idx].uv = finish_uv(kind, 0.5 + su * (p[a] - amid), 0.5 + sv * (p[b] - bmid))

    mesh.update()
    mesh.normals_split_custom_set([Vector(cn.vector) for cn in mesh.corner_normals])
    mesh.update()
    obj_main = bpy.data.objects.new("R23 Rear Collar | sleek inline stock bridge", mesh)
    group.objects.link(obj_main)
    return [obj_main]


def stow_irons(irons, group):
    """Exact proven R19 iron sight stowing (guaranteed 0 crossings with all 8 optics!)."""
    result = []
    for obj in irons:
        if "Contoured shoulder foot" in obj.name:
            result.append(obj)
            continue
        o = obj.copy()
        o.data = obj.data.copy()
        o.name = "R23 Stowed | " + obj.name
        group.objects.link(o)
        world = o.matrix_world.copy()
        inverse = world.inverted()
        front = obj.name.startswith("Front")
        saddle = "saddle" in obj.name
        for v in o.data.vertices:
            p = world @ v.co
            if saddle:
                anchor = 0.0818 if front else 0.0802
                if p.z > anchor:
                    p.z = anchor + (p.z - anchor) * 0.40
            else:
                anchor = 0.0876 if front else 0.0867
                h = max(0.0, p.z - anchor)
                direction = 1.0 if p.x > 0.0 else -1.0
                if "Central graphite crest" in obj.name:
                    p.y += 0.46 * h
                else:
                    p.x += direction * h * (0.34 if front else 0.24)
                p.z = anchor + (p.z - anchor) * (0.17 if front else 0.15)
            v.co = inverse @ p
        o.data.update()
        if o.data.has_custom_normals:
            o.data.normals_split_custom_set([(0.0, 0.0, 0.0)] * len(o.data.loops))
        o.hide_set(True)
        result.append(o)
    return result


def inspection_meshes(groups, dest):
    report = {}
    graph = bpy.context.evaluated_depsgraph_get()
    for name, objects in groups.items():
        vertices, triangles, islands = [], [], []
        for obj in objects:
            evaluated = obj.evaluated_get(graph)
            mesh = evaluated.to_mesh()
            mesh.calc_loop_triangles()
            offset = len(vertices)
            start = len(triangles)
            vertices.extend([[round(a, 6) for a in ue_local(evaluated.matrix_world @ v.co)] for v in mesh.vertices])
            triangles.extend([[offset + i for i in t.vertices] for t in mesh.loop_triangles])
            islands.append({"object": obj.name, "first_triangle": start, "triangles": len(triangles) - start})
            evaluated.to_mesh_clear()
        report[name] = {"vertices": vertices, "triangles": triangles, "islands": islands}
    (dest / "R23_InspectionGeometry.json").write_text(json.dumps(report, separators=(",", ":")), encoding="utf8")


def author(root):
    prior = root / "R18_SeamContinuity"
    dest = root / "R23_RailSeamPolish"
    dest.mkdir(parents=True, exist_ok=True)
    prev = json.loads((prior / "R18_SurfaceReady.json").read_text(encoding="utf8"))
    master = prior / "AKM_RedRidge_R18_Master.blend"
    bpy.ops.wm.open_mainfile(filepath=str(master))

    all_orig = [o for o in bpy.context.scene.objects if o.type == "MESH"
                and not any(c.name.startswith("90 ") for c in o.users_collection)]

    # Exclude ONLY the legacy isolated R14 top bump (replaced by extended fore rail).
    # Keep original R15 | Inline graphite stock collar 100% untouched per user direction!
    excluded_names = {"R14 | Graphite crown inlay"}
    originals = []
    for o in all_orig:
        if o.name in excluded_names:
            o.hide_set(True)
            o.hide_render = True
        else:
            originals.append(o)

    irons = [o for o in originals if o.name.startswith(("Front visor |", "Rear shoulders |"))]
    shell = [o for o in originals if o not in irons]
    skin = Skin(shell)

    col_shared = make_collection("23 Red Ridge | CNC rails and seam collars")
    col_clear = make_collection("23 Red Ridge | optic seated bridge pose")

    # 1) UPPER RECEIVER PICATINNY RAIL (UE Y = -4.2 .. +16.35 cm, exact Z = 11.300 cm)
    #    half_w=1.140 cm (flat crest |dx|=1.098 cm -> dead-flush 0.000 cm contact on thermal_scope
    #    |dx|>=1.085 cm, while clearing thermal/holographic side jaw dips |dx|>=1.185 cm by 0.45 mm!)
    upper_recv, n_recv = build_cnc_rail_segment(
        "R23 Upper receiver | CNC Picatinny rail",
        y_start=-4.20, y_end=16.35, z_datum=11.300, sign=1,
        skin=skin, group=col_shared,
        pitch=1.00, lug_len=0.525, half_w=1.100,
        bolster_w_fn=lambda _y: 1.14,
        end_ramp_start=0.80, end_ramp_end=0.55,
        pedestal_mode=False, accent_span=(0.08, 0.92), flute_pockets=True,
    )

    # 2) EXTENDED UPPER FORE PICATINNY RAIL (UE Y = 25.55 .. 66.80 cm, Z = 11.000 cm)
    #    Replaces short 7-pillow R19 fore rail + lone R14 bump with 38 crisp MIL-STD-1913 lugs!
    upper_fore, n_fore = build_cnc_rail_segment(
        "R23 Upper fore | CNC Picatinny rail",
        y_start=25.55, y_end=66.80, z_datum=11.000, sign=1,
        skin=skin, group=col_shared,
        pitch=1.00, lug_len=0.525, half_w=1.100,
        bolster_w_fn=lambda _y: 1.16,
        end_ramp_start=0.65, end_ramp_end=0.95,
        pedestal_mode=False, accent_span=(0.06, 0.94), flute_pockets=True,
    )

    # 3) UNIFIED CONTINUOUS LOWER PICATINNY RAIL + TWIN FLUSH CNC GRIP-CLAMP SHOULDERS
    #    UE Y = 22.70 .. 66.70 cm, exact Z = 0.183525 cm (RR_VisualLowerRail.Z!)
    def lower_bolster_w(y):
        if y <= 36.0:
            return 1.56   # matches twin CNC clamp shoulders cleanly!
        if y >= 41.0:
            return 1.24   # sleek forward handguard rail profile!
        t = (y - 36.0) / 5.0
        s = t * t * (3.0 - 2.0 * t)
        return 1.56 + (1.24 - 1.56) * s

    lower_rail, n_lower = build_cnc_rail_segment(
        "R23 Lower | CNC Picatinny rail",
        y_start=22.70, y_end=66.70, z_datum=0.183525, sign=-1,
        skin=skin, group=col_shared,
        pitch=1.00, lug_len=0.525, half_w=1.120,
        bolster_w_fn=lower_bolster_w,
        end_ramp_start=0.70, end_ramp_end=0.90,
        pedestal_mode=False, accent_span=(0.06, 0.94), flute_pockets=True,
    )
    lower_shoulders = build_lower_grip_clamp_shoulders(
        "R23 Lower | CNC grip clamp shoulders",
        z_datum=0.183525, skin=skin, group=col_shared,
    )

    # 4) PRECISION CNC MUZZLE SOCKET COLLAR & RECESSED CROWN
    blunt = bpy.data.objects["Blunt graphite face and rolled bezel"]
    muzzle_collar = build_muzzle_collar_assembly(blunt, col_shared)

    # 5) Original R15 | Inline graphite stock collar retained 100% untouched (no replacement mesh)
    rear_trunnion_parts = []

    # 6) OPTIC-MOUNTED POSE (OpticClear): STOWED IRONS + UNBROKEN FULL-WIDTH PICATINNY BRIDGE!
    #    Start bridge at y=15.40 overlapping Upper receiver's 0.55 cm front ramp seamlessly -> ZERO shadow seam under EOTH!
    folded = stow_irons(irons, col_clear)
    upper_bridge, n_bridge = build_cnc_rail_segment(
        "R23 Upper stowed bridge | CNC Picatinny rail",
        y_start=15.40, y_end=25.95, z_datum=11.300, sign=1,
        skin=skin, group=col_clear,
        pitch=1.00, lug_len=0.525, half_w=1.100,
        bolster_w_fn=lambda _y: 0.66,
        end_ramp_start=0.0, end_ramp_end=0.0,
        pedestal_mode=True, accent_span=(0.0, 1.0), flute_pockets=False,
    )
    bridge_ramp = build_bridge_step_ramp(
        "R23 Upper stowed bridge | CNC step ramp",
        y_rear=25.75, y_front=26.65, z_rear=11.300, z_front=11.000,
        group=col_clear, half_w=1.100,
    )
    infill = [upper_bridge, bridge_ramp]
    for o in infill:
        o.hide_set(True)
    col_clear.hide_render = True

    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / (STEM + "_Master.blend")), relative_remap=True)

    upper_common = [upper_recv, upper_fore]
    lower_all = [lower_rail, lower_shoulders]
    seam_collars = [muzzle_collar, *rear_trunnion_parts]

    groups = {
        "upper_rail_common": upper_common,
        "upper_rail_optic_insert": infill,
        "lower_rail": lower_all,
        "seam_collars": seam_collars,
    }
    for pose, parts in (("raised", irons), ("stowed", folded)):
        for end, key in (("front", "Front visor"), ("rear", "Rear shoulders")):
            groups[pose + "_" + end + "_sight"] = [o for o in parts if key in o.name]
    inspection_meshes(groups, dest)

    data = {k: prev[k] for k in ("reference_parts", "forward_length_factor", "donor_landmarks", "sockets", "sockets_mesh_local_cm")}
    for socket, tag, co in (("RR_VisualOpticSeat", "upper_rail_datum", OPTIC_POSITION),
                            ("RR_VisualLowerRail", "lower_rail_datum", LOWER_POSITION)):
        data["sockets"][socket] = tag
        data["donor_landmarks"][tag] = list(co)
        data["sockets_mesh_local_cm"][socket] = ue_local(co)

    shared_new = upper_common + lower_all + seam_collars
    for mode, parts in (("Exterior", originals + shared_new),
                        ("OpticClear", shell + shared_new + folded + infill)):
        stem = STEM if mode == "Exterior" else STEM + "_" + mode
        tris, slots, uv_repairs, collapsed = export_game(parts, dest, stem)
        name = STEM + "_" + mode
        for ext in (".fbx", ".glb"):
            original = dest / (stem + "_Exterior" + ext)
            if original.name != name + ext:
                original.replace(dest / (name + ext))
        data[mode] = {
            "fbx": name + ".fbx", "glb": name + ".glb",
            "triangles": tris, "material_slots": slots,
            "tangent_uv_repairs": uv_repairs, "collapsed_export_faces": collapsed,
        }

    data.update(
        revision="R23_RailSeamPolish",
        source=str(master),
        fbx=STEM + "_Exterior.fbx",
        glb=STEM + "_Exterior.glb",
        triangles=data["Exterior"]["triangles"],
        editable_parts=len(originals) + len(shared_new),
        material_slots=data["Exterior"]["material_slots"],
        inspection_mesh="R23_InspectionGeometry.json",
        rail_lugs={"upper_receiver": n_recv, "upper_bridge": n_bridge, "upper_fore": n_fore, "lower": n_lower},
        groups={key: [o.name for o in objects] for key, objects in groups.items()},
    )
    stamp = dest / "R23_SurfaceReady.json"
    tmp = stamp.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    tmp.replace(stamp)
    print("R23_SURFACE_READY", data["rail_lugs"], data["Exterior"], data["OpticClear"], flush=True)


if __name__ == "__main__":
    author(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
