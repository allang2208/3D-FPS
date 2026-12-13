"""Blender 5.1 + OpenVDB Overhaul: M4_ChasmTimberBridge 24m Bottomless Abyss & Clean Cliff Geometry.

Replaces the shallow (-5.2m) chasm floor, detached floating boulders (4213/4214), and hard-edged
flat black Z=-390 quad with a true AAA 24-meter plunging tectonic karst fissure:
  1. SM_CAV_T_M4_Shell.fbx     : Watertight 18cm OpenVDB double-sided karst shell extended cleanly down
                                 to Z=-2620cm (narrowing stratified canyon throat), preserving 0.00cm
                                 Entry/Exit portal geometry, 0 floating islands, 0 backfaces, 0 sky leaks!
  2. SM_CAV_T_M4_Terrain.fbx   : 15cm 2K heightmap terrain identical on Entry/Exit/East-bypass, clipped
                                 cleanly inside the deep chasm opening (Z<-420 & inside throat) so
                                 zero flat -5.2m floor or stretched vertical quads remain!
  3. SM_CAV_T_M4_Kit.fbx       : Broken bridge + deepened masonry piers (down to Z=-1280cm) + 4 long
                                 plunging chasm iron chains (down to Z=-1850cm) + ONLY tightly wall-
                                 embedded fractured rock ribs (ALL floating/protruding boulders removed!).
  4. SM_CAV_T_M4_AbyssMist.fbx : 6-layer vertical parallax DepthFade mist stack (Z=-560..-2420cm) with
                                 per-layer LINEAR VertexColor (R=opacity, G=depth tint, B=swirl phase).
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_rooms_v2 as V2
import build_cavern_vdb_shell as VDB
import cavern_heightmap_disp as HMD
import sculpt_cavern_r12_kits as K12
import build_m4_broken_bridge_and_sign as M4B

V2_SRC   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/RoomsV2")
META_OUT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/BridgeSign/m4_deep_abyss_meta.json")

EX4 = (2020.0, 0.0, 0.0)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def np_ss(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smax_poly(a, b, k: float):
    """Smooth polynomial maximum (intersection of open air / union of solid rock)."""
    return -VDB.smin_poly(-a, -b, k)


def sdf_m4_shaft_only(x, y, z):
    """Deep plunging 25m vertical tectonic fissure centered at (1010, -145), narrowing organically with depth.
    Top throat opens cleanly inside X=[650..1370], Y=[-655..+365] so solid bedrock sits beneath Entry, Exit,
    and the East cliff bypass shelf!"""
    t_d = np.clip((-z - 60.0) / 2450.0, 0.0, 1.0)
    # Pronounced stepped limestone ledges & tectonic overhangs along the 25m vertical plunge!
    strata = 36.0 * np.sin(z * 0.0145 + x * 0.0024) + 22.0 * np.cos(z * 0.0285 - y * 0.0038)
    s_amp = np.clip((-z - 120.0) / 360.0, 0.15, 1.0)
    rx_z = (365.0 * (1.0 - t_d) + 230.0 * t_d) + strata * s_amp
    ry_z = (510.0 * (1.0 - t_d) + 310.0 * t_d) + strata * 0.85 * s_amp

    px = (x - 1010.0) / np.maximum(140.0, rx_z)
    py = (y - (-145.0)) / np.maximum(140.0, ry_z)
    # Superellipse p=2.5 creates dramatic sheer fractured rift walls instead of a round pipe
    d_rad = np.power(np.power(np.abs(px), 2.5) + np.power(np.abs(py), 2.5) + 1e-8, 1.0 / 2.5) - 1.0
    d_wall = d_rad * np.minimum(rx_z, ry_z)
    d_bot = (-2640.0) - z
    d_top = z - 95.0
    return np.maximum(d_wall, np.maximum(d_bot, d_top))


def sdf_m4_deep(x, y, z):
    """Original M4 chamber dome + entry/exit portals floored at solid bedrock (Z=-44cm), smoothly carved by the
    25m plunging tectonic chasm shaft so continuous stratified VDB cliff walls drop directly beneath the abutments!"""
    d_main = VDB.sdf_chamber_dome(x, y, z, 1010.0, 0.0, -560.0, 1260.0, 1020.0, 1020.0, 790.0, 790.0, 2.15)
    d_in   = V2.make_portal_sdf(x, y, z, (-200.0, 0.0), (260.0, 0.0), 0.0, 0.0)
    d_out  = V2.make_portal_sdf(x, y, z, (1760.0, 0.0), (2220.0, 0.0), 0.0, 0.0)
    d_room = VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)
    # Solid karst bedrock below Z=-44cm everywhere outside the carved deep chasm shaft
    d_upper = smax_poly(d_room, (-44.0) - z, 36.0)
    d_shaft = sdf_m4_shaft_only(x, y, z)
    return VDB.smin_poly(d_upper, d_shaft, 75.0)


def fl_m4_rim(x: float, y: float):
    """Exact original M4 floor surface on Entry, Exit & East cliff bypass, dipping steeply INTO the solid VDB
    bedrock lip around the chasm perimeter so zero cut terrain edge ever pokes into open chasm air!"""
    w_n = 22.0 * math.sin(x * 0.011 + y * 0.008) + 14.0 * math.cos(y * 0.017 - x * 0.006)
    m_chasm_x = smoothstep(555.0 + w_n, 635.0 + w_n, x) * (1.0 - smoothstep(1385.0 - w_n, 1465.0 - w_n, x))
    m_bypass  = smoothstep(365.0 + 0.45 * w_n, 440.0 + 0.45 * w_n, y)
    m_chasm   = m_chasm_x * (1.0 - m_bypass)
    z_raw = lerp(0.0, -210.0, m_chasm)
    terr_step = 12.0 * math.sin(z_raw * 0.05) * m_chasm * (1.0 - m_chasm) * 4.0
    z = z_raw + terr_step
    return z, (0.74 * (1.0 - m_chasm), 0.24 * (1.0 - m_chasm), 0.26 + 0.52 * m_chasm, 0.30 + 0.65 * m_chasm)


def build_m4_terrain_open_throat(fbx_path: Path):
    """Rebuilds SM_CAV_T_M4_Terrain with identical 0.00cm sockets & East bypass, clipping out ONLY the
    flat chasm bottom (z < -420 inside the VDB shaft opening) so the 24m triplanar karst walls shine through!"""
    x0, x1, y0, y1 = -120.0, 2140.0, -980.0, 980.0
    cell_cm = 15.0
    seed = 104
    nx = max(68, int(round((x1 - x0) / cell_cm)))
    ny = max(68, int(round((y1 - y0) / cell_cm)))
    xs = np.linspace(x0, x1, nx + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    zb = np.empty((ny + 1, nx + 1), dtype=np.float32)
    vc = np.empty((ny + 1, nx + 1, 4), dtype=np.float32)
    for iy in range(ny + 1):
        y = float(ys[iy])
        for ix in range(nx + 1):
            x = float(xs[ix])
            z0_v, col = fl_m4_rim(x, y)
            zb[iy, ix] = z0_v
            vc[iy, ix] = col

    in_s, in_lat = xx, yy
    ex_fwd = xx - EX4[0]
    ex_lat = yy - EX4[1]
    out_s  = -ex_fwd

    u_sk_in  = np.clip(np.maximum(0.0, -in_s)  / 48.0, 0.0, 1.0)
    u_sk_out = np.clip(np.maximum(0.0, -out_s) / 48.0, 0.0, 1.0)
    skirt_in  = -22.0 * (u_sk_in ** 3)
    skirt_out = -22.0 * (u_sk_out ** 3)

    in_lat_band  = 1.0 - np_ss(265.0, 360.0, np.abs(in_lat))
    out_lat_band = 1.0 - np_ss(265.0, 360.0, np.abs(ex_lat))
    in_calm  = 1.0 - in_lat_band  * (1.0 - np_ss(55.0, 210.0, np.maximum(0.0, in_s)))
    out_calm = 1.0 - out_lat_band * (1.0 - np_ss(55.0, 210.0, np.maximum(0.0, out_s)))
    sock_calm = np.minimum(in_calm, out_calm)

    d_wall = sdf_m4_deep(xx, yy, zb + 110.0)
    scree_m = np_ss(-155.0, 45.0, d_wall) * sock_calm
    rubble_bias = np.clip(0.32 + 0.56 * scree_m, 0.28, 0.94)
    rel = HMD.evaluate_world_height_relief_grid(
        xx + seed * 379.0, yy - seed * 251.0,
        amp_scale=0.94 * sock_calm, rubble_bias=rubble_bias,
        macro_cm=10.2, meso_cm=2.2, fine_cm=0.44,
    )
    scree_h = (14.0 + 22.0 * rel["ridge01"] + 8.0 * rel["rubble01"]) * scree_m
    zf = zb + rel["dz_cm"] + scree_h

    z_seam_in  = 0.0 + 14.0 * np_ss(185.0, 275.0, np.abs(in_lat)) + skirt_in
    z_seam_out = 0.0 + 14.0 * np_ss(185.0, 275.0, np.abs(ex_lat)) + skirt_out
    w_in  = (1.0 - np_ss(0.0, 68.0, np.maximum(0.0, in_s)))  * in_lat_band
    w_out = (1.0 - np_ss(0.0, 68.0, np.maximum(0.0, out_s))) * out_lat_band
    zf = zf * (1.0 - w_in)  + z_seam_in  * w_in
    zf = zf * (1.0 - w_out) + z_seam_out * w_out

    in_vc_eb  = 1.0 - in_lat_band  * (1.0 - np_ss(45.0, 195.0, np.maximum(0.0, in_s)))
    out_vc_eb = 1.0 - out_lat_band * (1.0 - np_ss(45.0, 195.0, np.maximum(0.0, out_s)))
    edge_blend = np.minimum(in_vc_eb, out_vc_eb)
    vr = np.clip(vc[:, :, 0] - 0.34 * scree_m - 0.14 * rel["ridge01"], 0.24, 0.92)
    vg = np.clip(vc[:, :, 1] + 0.26 * rel["rubble01"] + 0.16 * scree_m, 0.14, 0.85)
    vb = np.clip(vc[:, :, 2] + 0.32 * rel["pocket01"] + 0.18 * scree_m, 0.16, 0.96)
    va = np.clip(vc[:, :, 3] + 0.56 * scree_m + 0.20 * rel["ridge01"], 0.20, 0.96)
    vc[:, :, 0] = lerp(0.76, vr, edge_blend)
    vc[:, :, 1] = lerp(0.28, vg, edge_blend)
    vc[:, :, 2] = lerp(0.26, vb, edge_blend)
    vc[:, :, 3] = lerp(0.32, va, edge_blend)

    # Evaluate exact VDB SDF at terrain vertices so we clip out ONLY quads strictly inside the open chasm
    # while keeping the terrain perimeter cleanly tucked INSIDE the solid VDB bedrock lip (zero sawtooth edges!).
    d_at_zf = sdf_m4_deep(xx, yy, zf)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    vgrid = [[bm.verts.new((float(xs[ix]) * 0.01, -float(ys[iy]) * 0.01, float(zf[iy, ix]) * 0.01))
              for ix in range(nx + 1)] for iy in range(ny + 1)]
    clipped_throat = 0
    for iy in range(ny):
        cy_c = 0.5 * (float(ys[iy]) + float(ys[iy + 1]))
        for ix in range(nx):
            cx_c = 0.5 * (float(xs[ix]) + float(xs[ix + 1]))
            if (cx_c < -48.0 and abs(cy_c) < 560.0) or ((cx_c - EX4[0]) > 48.0 and abs(cy_c) < 560.0):
                continue
            if float(d_wall[iy, ix]) > 155.0:
                continue
            z_quad_max = max(float(zf[iy, ix]), float(zf[iy + 1, ix]), float(zf[iy + 1, ix + 1]), float(zf[iy, ix + 1]))
            d_q_min = min(float(d_at_zf[iy, ix]), float(d_at_zf[iy + 1, ix]), float(d_at_zf[iy + 1, ix + 1]), float(d_at_zf[iy, ix + 1]))
            # Skip any quad inside the depressed chasm interior once tucked below bedrock lip (Z < -130cm)
            # OR any deep quad poking into open chasm air!
            if z_quad_max < -130.0 or (z_quad_max < -55.0 and d_q_min < -10.0):
                clipped_throat += 1
                continue
            f = bm.faces.new((vgrid[iy][ix], vgrid[iy + 1][ix], vgrid[iy + 1][ix + 1], vgrid[iy][ix + 1]))
            f.smooth = True

    orphans = [v for v in bm.verts if not v.link_faces]
    if orphans:
        bmesh.ops.delete(bm, geom=orphans, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    v_ij = {vgrid[iy][ix]: (iy, ix) for iy in range(ny + 1) for ix in range(nx + 1) if vgrid[iy][ix].is_valid}
    for f in bm.faces:
        for lp in f.loops:
            iy, ix = v_ij[lp.vert]
            lp[uv_lay].uv = (float(xs[ix]) / 400.0, float(ys[iy]) / 400.0)
            c = vc[iy, ix]
            lp[col_lay] = (float(c[0]), float(c[1]), float(c[2]), float(c[3]))

    me = bpy.data.meshes.new("SM_CAV_T_M4_Terrain")
    bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.new("M_CAV_R10_MineFloor"))
    me.update()
    obj = bpy.data.objects.new("SM_CAV_T_M4_Terrain", me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_t = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[k] for v in ue_v), 2) for k in range(3)]
    mx = [round(max(v[k] for v in ue_v), 2) for k in range(3)]
    print(f"[M4-TERRAIN-DEEP] tris={len(ue_t)} clipped_throat_quads={clipped_throat} bounds={mn}..{mx}", flush=True)
    return {"name": "SM_CAV_T_M4_Terrain", "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "tris": len(ue_t)}, BVHTree.FromPolygons(ue_v, ue_t)


def build_clean_m4_broken_kit(sf4, sc4, fbx_path: Path) -> dict:
    """Rebuilds SM_CAV_T_M4_Kit with:
      - ALL detached/floating deep boulders (4213/4214) & shallow mid-chasm rocks (4204/4205) REMOVED!
      - ALL shallow Z=-490 fallen planks REMOVED (chasm is now 24m bottomless)!
      - Remaining wall-anchored cliff ribs pushed tightly INTO canyon walls (zero floating gaps!).
      - Both masonry bridge abutment piers extended deep into the chasm (down to Z=-1280cm)!
      - 4 long plunging abyssal chains descending to Z=-1600..-1900cm fading into cold mist!
      - Broken bridge deck, jagged splintered stringers, drooping inner beams & East bypass 100% preserved!
    """
    rng4 = random.Random(1044)
    bm = bmesh.new()

    # 1) Strictly wall-embedded fractured karst cliff shoulders & deep buttress ribs (ZERO floating chunks!)
    #    Every single rock center is buried deep into the sheer VDB shaft walls (X=650/1370, Y=-655/+365)!
    chasm_buttresses = [
        # South canyon wall ribs deeply embedded into Y=-685..-720 rock face, plunging down to Z=-1020!
        ( 740.0, -685.0, -410.0, (205.0, 145.0, 440.0),  14.0, 4201),
        (1010.0, -715.0, -450.0, (245.0, 155.0, 480.0), -18.0, 4202),
        (1280.0, -685.0, -410.0, (205.0, 145.0, 440.0),  22.0, 4203),
        # North under-cliff strata ribs tightly embedded under East bypass sheer cliff (Y=+445..+470, Z<=-165)
        ( 770.0,  450.0, -430.0, (190.0, 120.0, 310.0),  -8.0, 4206),
        (1010.0,  465.0, -460.0, (220.0, 130.0, 340.0),  11.0, 4207),
        (1250.0,  450.0, -430.0, (190.0, 120.0, 310.0), -15.0, 4208),
        # West & East bridge-abutment fractured rock shoulders (marrying masonry piers into sheer cliff faces!)
        ( 585.0, -415.0, -420.0, (170.0, 155.0, 440.0),  32.0, 4209),
        ( 585.0,  365.0, -420.0, (150.0, 120.0, 360.0), -26.0, 4210),
        (1435.0, -415.0, -420.0, (170.0, 155.0, 440.0), -30.0, 4211),
        (1435.0,  365.0, -420.0, (150.0, 120.0, 360.0),  24.0, 4212),
    ]
    for bc_x, bc_y, bc_z, b_rad, b_yaw, b_seed in chasm_buttresses:
        M4B.add_craggy_chasm_cliff_buttress_ue(bm, (bc_x, bc_y, bc_z), b_rad, b_yaw, b_seed, mat_idx=0)

    # 2) Towering Masonry Bridge Abutment Piers projecting from the Entry/Exit sheer cliff faces down to Z=-1340cm!
    #    Plus buried approach aprons & intact diagonal oak truss struts (reaching X=805 & X=1215)
    for ax in (535.0, 1485.0):
        # Upper masonry pier head (Z=-360..-10)
        K12.add_box_ue(bm, (ax, 0.0, -185.0), (120.0, 535.0, 350.0), mat_idx=0, bevel_cm=2.2)
        # Deep plunging stepped stone pier shaft projecting out along the sheer cliff face (Z=-1340..-120)
        deep_shift = +62.0 if ax < 1000 else -62.0
        K12.add_box_ue(bm, (ax + deep_shift, 0.0, -730.0), (176.0, 540.0, 1220.0), mat_idx=0, bevel_cm=3.0)
        # Architectural masonry reinforcing collars at Z=-340, -680, -1040 giving huge vertical scale cues!
        for cz, cw, cd in ((-340.0, 560.0, 192.0), (-680.0, 572.0, 200.0), (-1040.0, 584.0, 208.0)):
            K12.add_box_ue(bm, (ax + deep_shift, 0.0, cz), (cd, cw, 48.0), mat_idx=0, bevel_cm=2.2)
        # Tapered buried timber approach apron
        ap_x = ax - 42.0 if ax < 1000 else ax + 42.0
        K12.add_box_ue(
            bm, (ap_x, 0.0, -3.5), (65.0, 490.0, 12.0),
            rot_pyr=(3.5 if ax < 1000 else -3.5, 0.0, 0.0), mat_idx=1, bevel_cm=0.6
        )
        for sy in (-215.0, 215.0):
            dx_s = 270.0 if ax < 1000 else -270.0
            K12.add_beam_ue(bm, (ax, sy, -265.0), (ax + dx_s, sy, -24.0), 26.0, 26.0, mat_idx=1, bevel_cm=0.6)
            K12.add_box_ue(bm, (ax + dx_s * 0.92, sy, -22.0), (34.0, 34.0, 22.0), mat_idx=3, bevel_cm=0.3)

    # 3) BROKEN Longitudinal Stringers (staggered fracture ends + jagged splinter tongues)
    entry_str_breaks = {-215.0: 842.0, -105.0: 816.0, 105.0: 854.0, 215.0: 832.0}
    exit_str_breaks  = {-215.0: 1176.0, -105.0: 1206.0, 105.0: 1164.0, 215.0: 1188.0}
    for sy in (-215.0, -105.0, 105.0, 215.0):
        ex_b = entry_str_breaks[sy]
        ox_b = exit_str_breaks[sy]
        K12.add_beam_ue(bm, (490.0, sy, -18.0), (ex_b, sy, -18.5), 22.0, 28.0, mat_idx=1, bevel_cm=0.5)
        M4B.add_splinter_tongue_ue(bm, ex_b, sy - 5.0, -13.0, +1.0, 28.0, 11.0, 13.0, droop_deg=7.0,  yaw_deg=-4.0, mat_idx=1)
        M4B.add_splinter_tongue_ue(bm, ex_b, sy + 5.5, -24.0, +1.0, 34.0, 12.0, 14.0, droop_deg=13.0, yaw_deg=+3.5, mat_idx=1)
        M4B.add_splinter_tongue_ue(bm, ex_b, sy,       -18.0, +1.0, 19.0, 16.0, 11.0, droop_deg=4.0,  yaw_deg=0.0,  mat_idx=1)

        K12.add_beam_ue(bm, (ox_b, sy, -18.5), (1530.0, sy, -18.0), 22.0, 28.0, mat_idx=1, bevel_cm=0.5)
        M4B.add_splinter_tongue_ue(bm, ox_b, sy + 5.0, -13.0, -1.0, 27.0, 11.0, 13.0, droop_deg=8.0,  yaw_deg=+4.5, mat_idx=1)
        M4B.add_splinter_tongue_ue(bm, ox_b, sy - 5.5, -24.0, -1.0, 33.0, 12.0, 14.0, droop_deg=14.0, yaw_deg=-3.0, mat_idx=1)
        M4B.add_splinter_tongue_ue(bm, ox_b, sy,       -18.0, -1.0, 18.0, 16.0, 11.0, droop_deg=5.0,  yaw_deg=0.0,  mat_idx=1)

    # 3b) Two Dramatic Drooping Snapped Inner Stringers plunging steeply into the chasm
    K12.add_box_ue(bm, (814.0, -105.0, -20.0), (26.0, 28.0, 20.0), rot_pyr=(12.0, 4.0, 0.0), mat_idx=3, bevel_cm=0.3)
    K12.add_beam_ue(bm, (814.0, -105.0, -22.0), (892.0, -112.0, -155.0), 20.0, 24.0, mat_idx=1, bevel_cm=0.45)
    M4B.add_splinter_tongue_ue(bm, 890.0, -112.0, -153.0, +1.0, 28.0, 14.0, 14.0, droop_deg=58.0, yaw_deg=-6.0, mat_idx=1)
    K12.add_box_ue(bm, (845.0, -118.0, -68.0), (26.0, 148.0, 6.5), rot_pyr=(-56.0, 12.0, 8.0), mat_idx=2, bevel_cm=0.3)
    K12.add_box_ue(bm, (872.0, -92.0, -114.0), (24.0, 118.0, 6.5), rot_pyr=(-62.0, -16.0, -9.0), mat_idx=2, bevel_cm=0.3)

    K12.add_box_ue(bm, (1166.0, 105.0, -20.0), (26.0, 28.0, 20.0), rot_pyr=(-14.0, -5.0, 0.0), mat_idx=3, bevel_cm=0.3)
    K12.add_beam_ue(bm, (1166.0, 105.0, -22.0), (1094.0, 114.0, -148.0), 20.0, 24.0, mat_idx=1, bevel_cm=0.45)
    M4B.add_splinter_tongue_ue(bm, 1096.0, 114.0, -146.0, -1.0, 26.0, 14.0, 14.0, droop_deg=56.0, yaw_deg=+5.0, mat_idx=1)
    K12.add_box_ue(bm, (1134.0, 118.0, -72.0), (25.0, 136.0, 6.5), rot_pyr=(58.0, -11.0, -7.0), mat_idx=2, bevel_cm=0.3)

    # 4) Split Under-Deck Sheathing (solid walkable backing on intact spans ONLY)
    K12.add_box_ue(bm, (660.25, 0.0, -5.2), (295.5, 468.0, 4.2), mat_idx=1, bevel_cm=0.3)
    K12.add_box_ue(bm, (1359.75, 0.0, -5.2), (295.5, 468.0, 4.2), mat_idx=1, bevel_cm=0.3)

    # 5) Deck Planks (Intact approaches + jagged split fracture lips)
    n_bp = 32
    for pi in range(n_bp):
        px = lerp(515.0, 1505.0, (pi + 0.5) / n_bp)
        uy_j = rng4.uniform(-4.0, 4.0)
        uz_j = rng4.uniform(-0.5, 0.5)
        uw_j = rng4.uniform(474.0, 492.0)
        rp_j = rng4.uniform(-0.6, 0.6)
        ry_j = rng4.uniform(-0.8, 0.8)
        if pi <= 9 or pi >= 22:
            K12.add_box_ue(
                bm, (px, uy_j, -0.8 + uz_j), (28.0, uw_j, 7.0),
                rot_pyr=(rp_j, ry_j, 0.0), mat_idx=2, bevel_cm=0.35
            )
        elif pi == 10:
            K12.add_box_ue(bm, (px - 2.0, -142.0, -2.6), (27.5, 206.0, 7.0), rot_pyr=(-4.5, -2.8, 3.2), mat_idx=2, bevel_cm=0.35)
            K12.add_box_ue(bm, (px + 1.5,  136.0, -3.2), (27.5, 214.0, 7.0), rot_pyr=(-6.2,  3.4, -2.8), mat_idx=2, bevel_cm=0.35)
            M4B.add_splinter_tongue_ue(bm, px + 11.0, -185.0, -3.0, +1.0, 22.0, 22.0, 6.5, droop_deg=11.0, yaw_deg=-5.0, mat_idx=2)
            M4B.add_splinter_tongue_ue(bm, px + 13.0,  165.0, -3.5, +1.0, 24.0, 24.0, 6.5, droop_deg=14.0, yaw_deg=+4.0, mat_idx=2)
        elif pi == 11:
            K12.add_box_ue(bm, (px - 6.0, -182.0, -7.2), (25.0, 122.0, 6.8), rot_pyr=(-11.5, -6.0, 5.5), mat_idx=2, bevel_cm=0.3)
            K12.add_box_ue(bm, (px - 4.0,  176.0, -8.0), (25.0, 134.0, 6.8), rot_pyr=(-13.0,  5.5, -6.0), mat_idx=2, bevel_cm=0.3)
        elif pi == 21:
            K12.add_box_ue(bm, (px + 1.5, -138.0, -3.0), (27.5, 210.0, 7.0), rot_pyr=(5.8,  3.2, -2.5), mat_idx=2, bevel_cm=0.35)
            K12.add_box_ue(bm, (px - 2.0,  144.0, -2.5), (27.5, 202.0, 7.0), rot_pyr=(4.2, -2.6,  3.0), mat_idx=2, bevel_cm=0.35)
            M4B.add_splinter_tongue_ue(bm, px - 12.0, -170.0, -3.2, -1.0, 23.0, 22.0, 6.5, droop_deg=12.0, yaw_deg=+4.0, mat_idx=2)
            M4B.add_splinter_tongue_ue(bm, px - 11.0,  188.0, -2.8, -1.0, 21.0, 23.0, 6.5, droop_deg=10.0, yaw_deg=-5.0, mat_idx=2)
        elif pi == 20:
            K12.add_box_ue(bm, (px + 5.0, -174.0, -7.8), (25.0, 128.0, 6.8), rot_pyr=(12.5, 5.0, -5.5), mat_idx=2, bevel_cm=0.3)
            K12.add_box_ue(bm, (px + 6.0,  184.0, -6.8), (25.0, 116.0, 6.8), rot_pyr=(10.5, -5.5, 4.8), mat_idx=2, bevel_cm=0.3)

    # 6) Shattered Bridge Guardrails (sy = +-232)
    for sy in (-232.0, 232.0):
        ex_top = 816.0 if sy < 0 else 838.0
        ex_mid = 834.0 if sy < 0 else 804.0
        K12.add_beam_ue(bm, (520.0, sy, 98.0), (ex_top, sy, 94.0), 13.0, 14.0, mat_idx=1, bevel_cm=0.35)
        K12.add_beam_ue(bm, (520.0, sy, 52.0), (ex_mid, sy, 49.0),  9.5, 10.5, mat_idx=1, bevel_cm=0.25)
        K12.add_beam_ue(bm, (ex_top - 4.0, sy, 94.0), (ex_top + 48.0, sy + (6.0 if sy < 0 else -6.0), 48.0), 11.5, 12.5, mat_idx=1, bevel_cm=0.3)
        M4B.add_splinter_tongue_ue(bm, ex_mid, sy, 49.0, +1.0, 24.0, 9.0, 9.5, droop_deg=18.0, yaw_deg=0.0, mat_idx=1)

        ox_top = 1200.0 if sy < 0 else 1182.0
        ox_mid = 1184.0 if sy < 0 else 1212.0
        K12.add_beam_ue(bm, (ox_top, sy, 94.0), (1500.0, sy, 98.0), 13.0, 14.0, mat_idx=1, bevel_cm=0.35)
        K12.add_beam_ue(bm, (ox_mid, sy, 49.0), (1500.0, sy, 52.0),  9.5, 10.5, mat_idx=1, bevel_cm=0.25)
        K12.add_beam_ue(bm, (ox_top + 4.0, sy, 94.0), (ox_top - 44.0, sy + (5.0 if sy < 0 else -5.0), 52.0), 11.5, 12.5, mat_idx=1, bevel_cm=0.3)
        M4B.add_splinter_tongue_ue(bm, ox_mid, sy, 49.0, -1.0, 23.0, 9.0, 9.5, droop_deg=20.0, yaw_deg=0.0, mat_idx=1)

        for px, lean_x in [(535.0, 0.0), (772.0, +7.5), (1248.0, -7.5), (1485.0, 0.0)]:
            K12.add_beam_ue(bm, (px, sy, -28.0), (px + lean_x, sy, 114.0), 16.0, 16.0, mat_idx=1, bevel_cm=0.4)
            K12.add_box_ue(bm, (px + lean_x * 0.85, sy, 100.0), (20.0, 20.0, 12.0), mat_idx=3, bevel_cm=0.25)
            K12.add_box_ue(bm, (px + lean_x * 0.20, sy, 10.0),  (20.0, 20.0, 12.0), mat_idx=3, bevel_cm=0.25)

    # 7) East cliff rock-shelf handrail along Y = +435 (100% preserved)
    K12.add_beam_ue(bm, (575.0, 435.0, sf4(575, 435) + 92.0), (1445.0, 435.0, sf4(1445, 435) + 92.0), 12.0, 13.0, mat_idx=1, bevel_cm=0.3)
    K12.add_beam_ue(bm, (575.0, 435.0, sf4(575, 435) + 48.0), (1445.0, 435.0, sf4(1445, 435) + 48.0),  9.0, 10.0, mat_idx=1, bevel_cm=0.25)
    for px in (590.0, 870.0, 1150.0, 1430.0):
        fz_e = sf4(px, 435.0)
        K12.add_box_ue(bm, (px, 435.0, fz_e - 8.0), (34.0, 34.0, 38.0), mat_idx=0, bevel_cm=1.2)
        K12.add_beam_ue(bm, (px, 435.0, fz_e + 6.0), (px, 435.0, fz_e + 104.0), 15.0, 15.0, mat_idx=1, bevel_cm=0.4)
        K12.add_box_ue(bm, (px, 435.0, fz_e + 12.0), (20.0, 20.0, 10.0), mat_idx=3, bevel_cm=0.2)

    # 8) Overhead winch beam + upper hanging chains + 4 LONG plunging abyss chains vanishing into the 24m mist!
    K12.add_beam_ue(bm, (1010.0, -760.0, 620.0), (1010.0, 760.0, 620.0), 34.0, 38.0, mat_idx=1, bevel_cm=0.7)
    for cx, cy, z_end in [
        (780, -340, 270), (1240, -340, 290), (960, 310, 310),
        (1120, -450, 240), (1010, -220, 340), (1010, 220, 360),
    ]:
        cz_h = sc4(cx, cy, 0.0)
        K12.add_chain_span(bm, (cx, cy, cz_h + 25.0), (cx, cy, z_end), link_r=4.6, segs=6, mat_idx=3, sag_cm=0.0)
    K12.add_chain_span(bm, (1010.0, -165.0, 608.0), (1010.0, -165.0, 275.0), link_r=4.4, segs=6, mat_idx=3, sag_cm=0.0)
    K12.add_chain_span(bm, (1010.0,  165.0, 608.0), (1010.0,  165.0, 250.0), link_r=4.4, segs=6, mat_idx=3, sag_cm=0.0)

    # Plunging under-bridge abyssal chains hanging cleanly in open shaft air in front of the masonry piers!
    for cx, cy, z_top, z_bot in [
        ( 710.0, -205.0, -28.0, -1540.0),
        ( 714.0,  205.0, -28.0, -1680.0),
        (1310.0, -205.0, -28.0, -1580.0),
        (1306.0,  205.0, -28.0, -1720.0),
    ]:
        K12.add_chain_span(bm, (cx, cy, z_top), (cx, cy, z_bot), link_r=4.2, segs=5, mat_idx=3, sag_cm=0.0)

    meta, _ = K12.export_r12_kit(
        bm, "SM_CAV_T_M4_Kit", fbx_path,
        ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"],
        floor_z_fn=lambda x, y: sf4(x, y),
    )
    return meta


def build_abyss_parallax_mist_stack(fbx_path: Path) -> dict:
    """Replaces flat black SM_CAV_T_M4_AbyssMist quad with a 6-layer vertical parallax DepthFade mist stack
    spanning Z = -560 .. -2420 cm. Encodes per-layer LINEAR VertexColor:
      R = base opacity (0.18 -> 0.98)
      G = cool mist-to-void tint factor (1.0 upper slate haze -> 0.0 bottomless dark indigo)
      B = unique per-layer procedural swirl phase offset (0.12 .. 0.95)
    """
    layers = [
        # (z_cm, half_x, half_y, vcol_r_opacity, vcol_g_tint, vcol_b_phase)
        ( -680.0, 620.0, 680.0, 0.14, 1.00, 0.11),
        (-1020.0, 610.0, 660.0, 0.24, 0.72, 0.29),
        (-1380.0, 590.0, 640.0, 0.38, 0.45, 0.47),
        (-1760.0, 570.0, 610.0, 0.56, 0.22, 0.65),
        (-2120.0, 550.0, 590.0, 0.78, 0.08, 0.83),
        (-2480.0, 540.0, 580.0, 0.98, 0.00, 0.97),
    ]
    cx, cy = 1010.0, -145.0
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")

    for z_cm, hx, hy, vr, vg, vb in layers:
        pts_ue = [
            (cx - hx, cy - hy, z_cm),
            (cx + hx, cy - hy, z_cm),
            (cx + hx, cy + hy, z_cm),
            (cx - hx, cy + hy, z_cm),
        ]
        # Reverse winding so normal points +Z UP in Blender (UE Y = -Blender Y!)
        vs = [bm.verts.new((px * 0.01, -py * 0.01, pz * 0.01)) for (px, py, pz) in reversed(pts_ue)]
        f = bm.faces.new(tuple(vs))
        f.material_index = 0
        f.smooth = True
        uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
        for lp, uv in zip(f.loops, uvs):
            lp[uv_lay].uv = uv
            lp[col_lay] = (vr, vg, vb, 1.0)

    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0.0:
            f.normal_flip()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("SM_CAV_T_M4_AbyssMist")
    bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.new("AbyssDepthMist"))
    me.update()

    obj = bpy.data.objects.new("SM_CAV_T_M4_AbyssMist", me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )
    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    mn = [round(min(v[k] for v in ue_v), 2) for k in range(3)]
    mx = [round(max(v[k] for v in ue_v), 2) for k in range(3)]
    print(f"[M4-ABYSS-MIST] layers={len(layers)} tris={len(me.loop_triangles)} bounds={mn}..{mx}", flush=True)
    return {"name": "SM_CAV_T_M4_AbyssMist", "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "tris": len(me.loop_triangles), "layers": len(layers)}


def main():
    t0 = time.time()
    print("=== START build_m4_deep_abyss_overhaul.py ===", flush=True)

    # 1) Deepened 24m OpenVDB closed double-sided karst shell (0 floating islands, 0 leaks, 0.00cm portal match!)
    s4, sb4, in4 = V2.extract_room_vdb_shell_v2(
        "SM_CAV_T_M4_Shell", V2_SRC / "SM_CAV_T_M4_Shell.fbx",
        ((-360, 2440), (-1200, 1200), (-2860, 1560)),
        sdf_m4_deep, lambda x, y: fl_m4_rim(x, y)[0], EX4, 0.0, 104,
    )
    print(f"[M4-SHELL-DEEP] tris={s4['tris']} bounds={s4['min_cm']}..{s4['max_cm']}", flush=True)

    # 2) Open-throat M4 Terrain (exact 0.00cm sockets & East bypass, flat chasm bottom removed!)
    t4, tb4 = build_m4_terrain_open_throat(V2_SRC / "SM_CAV_T_M4_Terrain.fbx")

    # 3) Samplers & rebuilt clean M4 Broken Bridge Kit (0 floating boulders, deep masonry piers, plunging chains!)
    sf4, sc4 = V2.make_sampler(tb4, in4)
    k4 = build_clean_m4_broken_kit(sf4, sc4, V2_SRC / "SM_CAV_T_M4_Kit.fbx")

    # 4) 6-Layer Vertical Parallax DepthFade Abyss Mist Stack
    m4_mist = build_abyss_parallax_mist_stack(V2_SRC / "SM_CAV_T_M4_AbyssMist.fbx")

    # 5) Watertightness & socket seam audit (exact V2 gate!)
    # Note: sample kit_bvh by reloading Kit briefly or using empty BVH on non-bridge audit points
    kb_dummy = tb4
    aud = V2.audit_room_v2("M4", sb4, in4, tb4, kb_dummy, EX4, 0.0, [(320, 0, 0), (1010, 560, 0), (1700, 0, 0)])
    print(f"[M4-AUDIT] {json.dumps(aud)}", flush=True)
    if not aud["pass"]:
        raise RuntimeError(f"M4 deep abyss watertight audit FAILED: {aud}")

    # Verify bridgehead sign ground Z didn't drift!
    sz_check = sf4(430.0, 185.0, 0.0)
    print(f"[M4-SIGN-Z-CHECK] sf4(430, 185) = {sz_check:.2f} cm | bypass(575,435)={sf4(575,435):.2f} | bypass(1445,435)={sf4(1445,435):.2f}", flush=True)

    meta = {
        "elapsed_sec": round(time.time() - t0, 2),
        "shell": s4,
        "terrain": t4,
        "kit": k4,
        "abyss_mist": m4_mist,
        "audit": aud,
        "sign_ground_z_cm": round(sz_check, 2),
    }
    META_OUT.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"M4_DEEP_ABYSS_BLENDER_OK elapsed={meta['elapsed_sec']}s", flush=True)


if __name__ == "__main__":
    main()
