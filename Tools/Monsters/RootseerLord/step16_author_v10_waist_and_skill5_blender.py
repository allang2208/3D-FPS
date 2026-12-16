"""Step 16: RootseerLord V10 Complete Root Family Polish (Blender 5.1):
  1) `SM_RootseerLord_AnchoredRoots` (V10 Waist-Seam Clasp Polish):
     - Retains V9.2's deep subterranean plunges (Z=-24..-38 cm) & circular concentric waist bearing socket `(1.0, 0.9)`.
     - Adds 12 feathered upward-clasping crooked waist vines (`Z=112..190 cm`) weaving seamlessly into SK_RootseerLord's
       lower bark valleys (eliminates any horizontal collar edge!) + denser lower-front cross-weave (eliminates front hollow!).
  2) Skill 5 Multi-Variant Crooked Briar Spires (ZERO rigid straight stakes — all Murray's-law crooked Y-forks!):
     - `SM_RootseerLord_EntangleRoot`   (Variant A: Hooked Crooked Briar Talon, H~215 cm, 2-gen Y-fork + 3 ground spurs + serpentine mycelium)
     - `SM_RootseerLord_EntangleRoot_B` (Variant B: Wide Sweeping Low-Mid Arching Snare Claw, H~152 cm, sweeping 95 cm sideways + 3 crooked claws)
     - `SM_RootseerLord_EntangleRoot_C` (Variant C: Twin-Twisted Double-Helix Spiral Fangs, H~192 cm, splitting into opposing Y-forks + base fungi)
  3) NEW `SM_RootseerLord_EntangleGroundWeb` (地上根须缠绕网, R=260 cm, 1 single mesh, baked radial `UV1 GrowUV` 0->1):
     - 18 crooked crawling Y-forking dark-wood surface roots + 10 writhing serpentine pale-lavender mycelium tendrils
       forming a living snarling ground trap across the purple magic circle (creeps outward during lock telegraph -> bursts at eruption!).
  4) `SM_RootseerLord_RootCage` (V10 Crooked Snare Prison, baked bottom-to-top `UV1 GrowUV` 0->1):
     - 8 slender crooked gnarled briar vines (`r=3.4..4.6 cm`) with real crooked elbows, inward/outward Y-fork thorns,
       5 deep-plunging ground anchor claws (`Z=-24 cm`), and 6 silky serpentine pale-lavender mycelium vines.

All 6 meshes share `M_RootseerLord_RootWood` & existing calibrated 2K PBR (`+0 MB` extra texture VRAM!),
each exported with 3 Non-Nanite LODs + UV0 + UV1 GrowUV + 20-ray BVH Vertex AO.
"""
from __future__ import annotations

import importlib.util
import json
import math
import random
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector, noise

# Reuse proven V9.2 sculpting primitives (Catmull-Rom, crooked limb sweeper, shelf fungi, BVH AO, Y-fork generator)
STEP15_PATH = Path(r"d:\FPS3D\FPSGAME\Tools\Monsters\RootseerLord\step15_author_v9_crooked_roots_and_growth_blender.py")
spec = importlib.util.spec_from_file_location("step15_v9", STEP15_PATH)
v9 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v9)

SRC_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord")
EXP_P2_DIR  = SRC_DIR / "Exports" / "Phase2Roots"
BATCH_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/RootseerLord/V10_WaistSyncAndSkill5Briars")
OUT_BLEND   = SRC_DIR / "RootseerLord_V10_WaistSyncAndSkill5Briars_CM.blend"
RECEIPT_OUT = BATCH_DIR / "v10_blender_receipt.json"

for d in (EXP_P2_DIR, BATCH_DIR):
    d.mkdir(parents=True, exist_ok=True)


def finalize_bmesh(name: str, bm: bmesh.types.BMesh, tag_map: dict, ao_dist: float = 85.0) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    v9.bake_bvh_vertex_ao_rgb(bm, tag_map, ray_dist_cm=ao_dist, n_rays=20)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.get("M_RootseerLord_RootWood") or bpy.data.materials.new("M_RootseerLord_RootWood")
    obj.data.materials.append(mat)
    return obj


# ============================================================================
# 1. UPGRADED V10 `SM_RootseerLord_AnchoredRoots` (Feathered Waist Clasp + Front Braid Closure)
# ============================================================================
def build_v10_anchored_roots() -> bpy.types.Object:
    # Build V9.2 base first, then add 12 upward-clasping feathered waist vines + 6 lower-front cross-braid strands!
    base_obj = v9.build_v9_crooked_anchored_roots()
    bm = bmesh.new()
    bm.from_mesh(base_obj.data)
    uv0_layer = bm.loops.layers.uv["UVMap"]
    uv1_layer = bm.loops.layers.uv["GrowUV"]
    col_lay   = bm.loops.layers.color["Col"]
    bpy.data.objects.remove(base_obj, do_unlink=True)

    # Preserve existing RGB tags from Col on base vertices before adding new clasp vines
    tag_map: dict = {}
    for f in bm.faces:
        for lp in f.loops:
            c = lp[col_lay]
            diff = c[2] - c[1]
            if diff > 0.65:
                tag_map[lp.vert] = 2.0
            elif diff > 0.25:
                tag_map[lp.vert] = 3.0
            elif c[0] < 0.31 and abs(c[0] - c[1]) < 0.02 and lp.vert.co.xy.length < 38.0:
                tag_map[lp.vert] = 0.5
            else:
                tag_map[lp.vert] = 1.0

    rng = random.Random(2026121610)
    PIVOT_X, PIVOT_Y = 1.0, 0.9

    # A) 14 Feathered Waist-Clasp Vines climbing & curling cleanly into SK_RootseerLord's lower waist valleys (Z=100..188 cm!)
    #    Completely breaks up any horizontal "collar line" while staying concentric on (1.0, 0.9) for 360-deg rotation!
    for k in range(14):
        a0 = (math.tau * k) / 14.0 + rng.uniform(-0.14, 0.14)
        tw = 1.0 if (k % 2 == 0) else -1.0
        z_bot = rng.uniform(68.0, 102.0)
        z_top = rng.uniform(160.0, 188.0)
        phase = rng.uniform(0.05, 0.95)
        wp, wr, wg = [], [], []
        for wi in range(7):
            t = wi / 6.0  # 0 = top clinging tip tucked into upper waist bark -> 1 = weaves down into mid-root trunk
            ang = a0 + tw * (0.85 * t + 0.24 * math.sin(t * math.pi * 2.2 + k))
            # Tight concentric hug around waist (R=16..20 cm tucked tip -> 24..31 cm mid-waist -> tucked at bottom!)
            r = (17.5 + 8.5 * math.sin(t * math.pi)) * (0.90 + 0.22 * t) + 2.0 * math.cos(t * math.pi * 2.5 + k)
            z = z_top - (z_top - z_bot) * (t ** 1.04)
            wp.append(Vector((PIVOT_X + math.cos(ang) * r, PIVOT_Y + math.sin(ang) * r, z)))
            # Ultra-clean tapered tips at BOTH ends (0.45 cm clinging tendril) swelling to 3.1 cm mid-waist!
            rad = 0.45 + 2.65 * (math.sin(max(0.015, min(0.985, t)) * math.pi) ** 0.78)
            wr.append(rad)
            wg.append(0.02 + 0.26 * t)

        sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=4, burl_strength=0.10)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
            branch_phase=phase, sides=8, flute_count=2, flute_depth=0.20,
            twist_turns=tw * 0.65, bark_rough_cm=0.32, u_min=0.02, u_max=0.72,
            v_tile=1.8, seed=420.0 + k * 2.1, cap_start=True, cap_end=True,
            tag_val=1.0, vert_tag_map=tag_map,
        )

    # B) 6 Lower Cross-Braided Anchor Struts starting DEEPLY TUCKED inside inner heartwood core (r=11 cm, z=142 cm, rad=0.8 cm!)
    #    so ZERO blunt flat top caps can ever poke out in front of the waist — then swelling & braiding cleanly down to Z=-34 cm!
    for k in range(6):
        a0 = (math.tau * k) / 6.0 + 0.18
        tw = -1.0 if (k % 2 == 0) else 1.0
        phase = rng.uniform(0.10, 0.90)
        wp, wr, wg = [], [], []
        for wi in range(7):
            t = wi / 6.0
            ang = a0 + tw * (1.35 * t + 0.28 * math.sin(t * math.pi * 2.0 + k))
            # Tucked deep inside core at t=0 (r=11 cm, z=142 cm) -> emerges organically at z=96 cm -> plunges to Z=-34 cm!
            r = 11.0 + 22.0 * (t ** 0.95) + 26.0 * (t ** 2.3)
            z = 142.0 * ((1.0 - t) ** 1.15) - 34.0 * (t ** 1.8)
            wp.append(Vector((PIVOT_X + math.cos(ang) * r, PIVOT_Y + math.sin(ang) * r, z)))
            if wi == 0:
                rad = 0.85
            elif wi == 1:
                rad = 3.2
            else:
                rad = max(2.2, 4.3 * (1.0 - 0.42 * t))
            wr.append(rad)
            wg.append(0.06 + 0.40 * t)
        sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=4, burl_strength=0.12)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
            branch_phase=phase, sides=8, flute_count=2, flute_depth=0.22,
            twist_turns=tw * 0.7, bark_rough_cm=0.38, u_min=0.02, u_max=0.72,
            v_tile=2.0, seed=510.0 + k * 2.9, cap_start=True, cap_end=True,
            tag_val=1.0, vert_tag_map=tag_map,
        )

    obj = finalize_bmesh("SM_RootseerLord_AnchoredRoots", bm, tag_map, ao_dist=88.0)
    print(f"[V10-BUILD] SM_RootseerLord_AnchoredRoots: verts={len(obj.data.vertices)} polys={len(obj.data.polygons)} (feathered waist clasps + front braid!)", flush=True)
    return obj


# ============================================================================
# 2. SKILL 5 VARIANT A: `SM_RootseerLord_EntangleRoot` (Crooked Hooked Briar Talon!)
# ============================================================================
def build_v10_entangle_spire_a() -> bpy.types.Object:
    bm = bmesh.new()
    uv0_layer = bm.loops.layers.uv.new("UVMap")
    uv1_layer = bm.loops.layers.uv.new("GrowUV")
    tag_map: dict = {}
    rng = random.Random(1001)

    # Crooked hooked gnarled dead-oak claw talon (NOT a straight vertical stake! Curves sharply like a grabbing finger!)
    wp = [
        Vector((  0.0,   0.0, -28.0)),
        Vector(( 14.0,  -8.0,  26.0)),
        Vector((-12.0,  16.0,  82.0)),
        Vector(( 22.0,  -6.0, 142.0)),
        Vector(( 46.0,  14.0, 188.0)),
        Vector(( 28.0,  28.0, 218.0)),  # Hooks sharply back inward like a monstrous briar talon!
    ]
    wr = [9.2, 8.2, 6.4, 4.6, 2.5, 0.55]
    wg = [0.0, 0.20, 0.42, 0.65, 0.85, 1.0]
    sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=5, burl_strength=0.16)
    v9.add_crooked_limb(
        bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
        branch_phase=0.25, sides=11, flute_count=3, flute_depth=0.26,
        twist_turns=0.95, bark_rough_cm=0.58, u_min=0.02, u_max=0.72,
        v_tile=2.4, seed=11.0, cap_start=True, cap_end=True, tag_val=1.0, vert_tag_map=tag_map,
    )

    # 3 Crooked Ground-Tearing Base Anchor Spurs plunging deep below Z=-26 cm
    for bi in range(3):
        ang = (math.tau * bi) / 3.0 + 0.4
        sp = [
            wp[1],
            wp[1] + Vector((math.cos(ang) * 18.0, math.sin(ang) * 18.0, -8.0)),
            wp[1] + Vector((math.cos(ang + 0.42) * 34.0, math.sin(ang + 0.42) * 34.0, -26.0)),
            wp[1] + Vector((math.cos(ang + 0.18) * 42.0, math.sin(ang + 0.18) * 42.0, -48.0)),
        ]
        sr = [5.4, 4.2, 2.6, 1.2]
        sg = [0.15, 0.35, 0.60, 0.85]
        s_p, s_r, s_g = v9.catmull_rom_subdivide(sp, sr, sg, sub_per_seg=4, burl_strength=0.12)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, s_p, s_r, s_g,
            branch_phase=0.15 + bi * 0.2, sides=8, flute_count=2, flute_depth=0.20,
            twist_turns=0.45, bark_rough_cm=0.35, u_min=0.02, u_max=0.72,
            v_tile=1.4, seed=21.0 + bi * 3.1, cap_start=True, cap_end=True, tag_val=1.0, vert_tag_map=tag_map,
        )

    # 3 True Crooked Murray's-Law Y-Forked Briar Claws + 2nd-level Sub-Barbs!
    fork_defs = (
        (2, +0.95, 72.0, 56.0, 4.4),
        (3, -1.10, 62.0, 48.0, 3.4),
        (4, +0.75, 44.0, 34.0, 2.1),
    )
    for fi, (widx, yaw_off, dz, rout, r0) in enumerate(fork_defs):
        st = wp[widx]
        fp = [
            st,
            st + Vector((math.cos(yaw_off) * rout * 0.45, math.sin(yaw_off) * rout * 0.45, dz * 0.38)),
            st + Vector((math.cos(yaw_off + 0.65) * rout * 0.92, math.sin(yaw_off + 0.65) * rout * 0.92, dz * 0.76)),
            st + Vector((math.cos(yaw_off + 0.15) * rout * 0.78, math.sin(yaw_off + 0.15) * rout * 0.78, dz)),
        ]
        fr = [r0, r0 * 0.72, r0 * 0.42, 0.42]
        fg = [wg[widx], min(1.0, wg[widx] + 0.12), min(1.0, wg[widx] + 0.24), min(1.0, wg[widx] + 0.34)]
        f_p, f_r, f_g = v9.catmull_rom_subdivide(fp, fr, fg, sub_per_seg=4, burl_strength=0.14)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, f_p, f_r, f_g,
            branch_phase=0.35 + fi * 0.2, sides=8, flute_count=2, flute_depth=0.20,
            twist_turns=0.6 * (1 if fi % 2 == 0 else -1), bark_rough_cm=0.30,
            u_min=0.02, u_max=0.72, v_tile=1.4, seed=40.0 + fi * 4.3, tag_val=1.0, vert_tag_map=tag_map,
        )
        # Secondary wicked Y-barb splitting off the mid-elbow!
        if fi < 2:
            bp0 = fp[2]
            ba = yaw_off - 0.85 if fi == 0 else yaw_off + 1.15
            bp = [bp0, bp0 + Vector((math.cos(ba) * 20.0, math.sin(ba) * 20.0, 18.0)), bp0 + Vector((math.cos(ba + 0.45) * 30.0, math.sin(ba + 0.45) * 30.0, 34.0))]
            b_p, b_r, b_g = v9.catmull_rom_subdivide(bp, [r0 * 0.42, r0 * 0.26, 0.34], [fg[2], min(1.0, fg[2] + 0.08), 1.0], sub_per_seg=3, burl_strength=0.08)
            v9.add_crooked_limb(
                bm, uv0_layer, uv1_layer, b_p, b_r, b_g,
                branch_phase=0.55 + fi * 0.18, sides=6, flute_count=2, flute_depth=0.14,
                twist_turns=0.35, bark_rough_cm=0.16, u_min=0.02, u_max=0.72,
                v_tile=1.0, seed=65.0 + fi * 3.1, tag_val=1.0, vert_tag_map=tag_map,
            )

    # 1 Silky Serpentine Pale-Lavender Mycelium Vine coiling tightly along the hooked talon!
    vp, vr, vg = [], [], []
    for s in range(len(sm_p)):
        t = s / float(len(sm_p) - 1)
        hp, hr = sm_p[s], sm_r[s]
        ang = t * math.tau * 1.75 + 0.6
        lift = math.sin(max(0.02, min(0.98, t)) * math.pi) ** 0.55
        off = hr * (0.65 + 0.50 * lift) + 0.7 * lift
        vp.append(hp + Vector((math.cos(ang) * off, math.sin(ang) * off, 0.0)))
        vr.append(max(0.22, 0.85 * lift))
        vg.append(sm_g[s])
    v9.add_crooked_limb(
        bm, uv0_layer, uv1_layer, vp, vr, vg,
        branch_phase=0.45, sides=6, flute_count=2, flute_depth=0.04, twist_turns=0.25,
        bark_rough_cm=0.04, u_min=0.68, u_max=0.84, v_tile=2.0, seed=88.0, tag_val=1.0, vert_tag_map=tag_map,
    )

    obj = finalize_bmesh("SM_RootseerLord_EntangleRoot", bm, tag_map, ao_dist=72.0)
    print(f"[V10-BUILD] SM_RootseerLord_EntangleRoot (Variant A Hooked Talon): verts={len(obj.data.vertices)} polys={len(obj.data.polygons)}", flush=True)
    return obj


# ============================================================================
# 3. SKILL 5 VARIANT B: `SM_RootseerLord_EntangleRoot_B` (Wide Sweeping Arching Snare Claw!)
# ============================================================================
def build_v10_entangle_spire_b() -> bpy.types.Object:
    bm = bmesh.new()
    uv0_layer = bm.loops.layers.uv.new("UVMap")
    uv1_layer = bm.loops.layers.uv.new("GrowUV")
    tag_map: dict = {}

    # Wide dramatic sweeping low-mid snare claw arching horizontally like a grasping root-arm (breaks vertical uniformity!)
    wp = [
        Vector((  0.0,   0.0, -28.0)),
        Vector(( 16.0,  -6.0,  34.0)),
        Vector(( 46.0,  18.0,  86.0)),
        Vector(( 82.0, -14.0, 128.0)),
        Vector(( 96.0,  22.0, 152.0)),
        Vector(( 68.0,  46.0, 140.0)),  # Swoops wickedly inward & hooks horizontally to snare target!
    ]
    wr = [8.6, 7.4, 5.8, 4.4, 2.6, 0.55]
    wg = [0.0, 0.20, 0.42, 0.65, 0.85, 1.0]
    sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=5, burl_strength=0.16)
    v9.add_crooked_limb(
        bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
        branch_phase=0.35, sides=10, flute_count=3, flute_depth=0.25,
        twist_turns=-0.90, bark_rough_cm=0.52, u_min=0.02, u_max=0.72,
        v_tile=2.2, seed=111.0, tag_val=1.0, vert_tag_map=tag_map,
    )

    # 2 Sweeping Ground-Gripper Anchors (1 plunging deep underground behind, 1 creeping forward & plunging!)
    for bi, pts_g in enumerate((
        [wp[1], Vector((-22.0, 18.0, 16.0)), Vector((-48.0, 6.0, -8.0)), Vector((-58.0, 16.0, -34.0))],
        [wp[1], Vector((34.0, -30.0, 20.0)), Vector((66.0, -22.0, 4.0)), Vector((80.0, -38.0, -26.0))],
    )):
        g_p, g_r, g_g = v9.catmull_rom_subdivide(pts_g, [5.2, 4.0, 2.8, 1.4], [0.15, 0.38, 0.68, 0.92], sub_per_seg=4, burl_strength=0.12)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, g_p, g_r, g_g,
            branch_phase=0.2 + bi * 0.25, sides=8, flute_count=2, flute_depth=0.20,
            twist_turns=0.45, bark_rough_cm=0.35, u_min=0.02, u_max=0.72,
            v_tile=1.5, seed=125.0 + bi * 4.7, tag_val=1.0, vert_tag_map=tag_map,
        )

    # 3 Crooked Grasping Finger-Claws branching off the arched arm!
    for fi, (widx, offs, r0) in enumerate((
        (2, [Vector((18, -28, 30)), Vector((48, -46, 56)), Vector((38, -24, 78))], 4.0),
        (3, [Vector((24, 28, 22)), Vector((44, 52, 42)), Vector((24, 62, 58))], 3.2),
        (4, [Vector((22, -16, 16)), Vector((40, -10, 26)), Vector((48, 8, 12))], 2.0),
    )):
        st = wp[widx]
        fp = [st] + [st + o for o in offs]
        f_p, f_r, f_g = v9.catmull_rom_subdivide(fp, [r0, r0 * 0.72, r0 * 0.42, 0.38], [wg[widx], min(1.0, wg[widx] + 0.14), min(1.0, wg[widx] + 0.26), 1.0], sub_per_seg=4, burl_strength=0.13)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, f_p, f_r, f_g,
            branch_phase=0.45 + fi * 0.18, sides=7, flute_count=2, flute_depth=0.18,
            twist_turns=0.5, bark_rough_cm=0.26, u_min=0.02, u_max=0.72,
            v_tile=1.3, seed=150.0 + fi * 3.9, tag_val=1.0, vert_tag_map=tag_map,
        )

    # 2 Writhing Serpentine Lavender Mycelium Tendrils trailing along the arched snare!
    for mi in range(2):
        vp, vr, vg = [], [], []
        for s in range(len(sm_p)):
            t = s / float(len(sm_p) - 1)
            hp, hr = sm_p[s], sm_r[s]
            ang = t * math.tau * (1.5 + 0.5 * mi) * (1 if mi == 0 else -1) + mi * 2.2
            lift = math.sin(max(0.02, min(0.98, t)) * math.pi) ** 0.55
            off = hr * (0.65 + 0.52 * lift) + 0.8 * lift
            vp.append(hp + Vector((math.cos(ang) * off, math.sin(ang) * off, math.sin(ang) * off * 0.5)))
            vr.append(max(0.20, 0.78 * lift))
            vg.append(sm_g[s])
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, vp, vr, vg,
            branch_phase=0.5 + mi * 0.2, sides=6, flute_count=2, flute_depth=0.04, twist_turns=0.2,
            bark_rough_cm=0.04, u_min=0.68, u_max=0.84, v_tile=2.0, seed=180.0 + mi * 7.0, tag_val=1.0, vert_tag_map=tag_map,
        )

    obj = finalize_bmesh("SM_RootseerLord_EntangleRoot_B", bm, tag_map, ao_dist=72.0)
    print(f"[V10-BUILD] SM_RootseerLord_EntangleRoot_B (Variant B Sweeping Claw): verts={len(obj.data.vertices)} polys={len(obj.data.polygons)}", flush=True)
    return obj


# ============================================================================
# 4. SKILL 5 VARIANT C: `SM_RootseerLord_EntangleRoot_C` (Twin-Twisted Spiral Briar Fangs!)
# ============================================================================
def build_v10_entangle_spire_c() -> bpy.types.Object:
    bm = bmesh.new()
    uv0_layer = bm.loops.layers.uv.new("UVMap")
    uv1_layer = bm.loops.layers.uv.new("GrowUV")
    tag_map: dict = {}

    # Twin counter-coiling gnarled fangs spiraling up together then ripping apart into opposing Y-forks!
    for ti, sgn in enumerate((-1.0, +1.0)):
        wp, wr, wg = [], [], []
        top_h = 194.0 if ti == 0 else 166.0
        for wi in range(6):
            t = wi / 5.0
            ang = ti * math.pi + t * math.tau * 0.92 + 0.35 * math.sin(t * math.pi * 2.4)
            # Tightly twisted core -> flares violently apart at upper fork (t > 0.65)!
            r = 8.5 + 4.0 * math.sin(t * math.pi * 1.8) + (28.0 if t > 0.60 else 0.0) * ((max(0.0, t - 0.60) / 0.40) ** 1.3)
            z = -28.0 + (top_h + 28.0) * (t ** 0.94)
            wp.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            wr.append(max(0.50, (6.4 if ti == 0 else 5.4) * ((1.0 - 0.88 * t) ** 1.05)))
            wg.append(t)
        sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=5, burl_strength=0.14)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
            branch_phase=0.25 + ti * 0.25, sides=9, flute_count=2, flute_depth=0.24,
            twist_turns=0.85 * sgn, bark_rough_cm=0.45, u_min=0.02, u_max=0.72,
            v_tile=2.2, seed=210.0 + ti * 13.0, tag_val=1.0, vert_tag_map=tag_map,
        )

        # Opposing crooked Y-fork spur off each spiral fang
        st = wp[3]
        fa = math.atan2(st.y, st.x) + sgn * 0.72
        fp = [
            st,
            st + Vector((math.cos(fa) * 20.0, math.sin(fa) * 20.0, 26.0)),
            st + Vector((math.cos(fa - sgn * 0.55) * 38.0, math.sin(fa - sgn * 0.55) * 38.0, 56.0)),
        ]
        f_p, f_r, f_g = v9.catmull_rom_subdivide(fp, [3.2, 2.0, 0.40], [0.60, 0.80, 1.0], sub_per_seg=4, burl_strength=0.10)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, f_p, f_r, f_g,
            branch_phase=0.6 + ti * 0.2, sides=7, flute_count=2, flute_depth=0.16,
            twist_turns=0.4, bark_rough_cm=0.22, u_min=0.02, u_max=0.72,
            v_tile=1.1, seed=235.0 + ti * 7.0, tag_val=1.0, vert_tag_map=tag_map,
        )

    # Small authentic muted silver-lavender shelf-mushroom bracket tucked near the twisted base (`Z = 34 cm`)!
    v9.add_shelf_mushroom_bracket(
        bm, uv0_layer, uv1_layer,
        Vector((11.0, 3.0, 34.0)), Vector((1.0, 0.25, 0.0)).normalized(),
        width_cm=11.0, depth_cm=8.2, thick_cm=1.3, grow_t=0.35, branch_phase=0.5, seed=260.0, vert_tag_map=tag_map,
    )
    v9.add_shelf_mushroom_bracket(
        bm, uv0_layer, uv1_layer,
        Vector((11.5, 5.5, 40.5)), Vector((0.92, 0.55, 0.0)).normalized(),
        width_cm=8.2, depth_cm=6.2, thick_cm=1.05, grow_t=0.40, branch_phase=0.55, seed=264.0, vert_tag_map=tag_map,
    )

    # 1 Coiling Lavender Mycelium Tendril lacing between the twin spiral fangs
    vp, vr, vg = [], [], []
    for s in range(32):
        t = s / 31.0
        ang = t * math.tau * 2.1 + 1.2
        r = 12.0 + 3.0 * math.sin(t * math.pi * 2.0)
        z = -12.0 + 168.0 * t
        lift = math.sin(max(0.02, min(0.98, t)) * math.pi) ** 0.55
        vp.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
        vr.append(max(0.22, 0.80 * lift))
        vg.append(t)
    v9.add_crooked_limb(
        bm, uv0_layer, uv1_layer, vp, vr, vg,
        branch_phase=0.4, sides=6, flute_count=2, flute_depth=0.04, twist_turns=0.25,
        bark_rough_cm=0.04, u_min=0.68, u_max=0.84, v_tile=2.2, seed=275.0, tag_val=1.0, vert_tag_map=tag_map,
    )

    obj = finalize_bmesh("SM_RootseerLord_EntangleRoot_C", bm, tag_map, ao_dist=72.0)
    print(f"[V10-BUILD] SM_RootseerLord_EntangleRoot_C (Variant C Twin Spiral Fangs): verts={len(obj.data.vertices)} polys={len(obj.data.polygons)}", flush=True)
    return obj


# ============================================================================
# 5. NEW `SM_RootseerLord_EntangleGroundWeb` (地上根须缠绕网, R=260 cm, UV1 GrowUV 0->1!)
# ============================================================================
def build_v10_entangle_ground_web() -> bpy.types.Object:
    """Living snarling ground-creeping crooked dark-wood & serpentine mycelium root web spanning R=260 cm!
    Grows radially from inner snare center (`UV1.x = 0.0`) out across the purple magic circle (`UV1.x = 1.0`),
    weaving vaulted low crawling arches, crooked Y-forks, subterranean earth-dives, & hooked ankle-snares!
    """
    bm = bmesh.new()
    uv0_layer = bm.loops.layers.uv.new("UVMap")
    uv1_layer = bm.loops.layers.uv.new("GrowUV")
    tag_map: dict = {}
    rng = random.Random(2026121699)

    # 16 Primary Crooked Crawling Surface Roots erupting from central ground cracks (R=6..26 cm) & weaving out to R=255 cm!
    # Staggered start radii + buried start/end plunges ensure organic radial tendril emergence during Lock telegraph (`0.0->0.28`)!
    n_rad = 16
    for k in range(n_rad):
        a0 = (math.tau * k) / n_rad + rng.uniform(-0.14, 0.14)
        tw = 1.0 if (k % 2 == 0) else -1.0
        phase = rng.uniform(0.05, 0.95)
        r_start = rng.uniform(6.0, 26.0)
        r_mid = rng.uniform(118.0, 156.0)
        g_start = rng.uniform(0.00, 0.08)
        wp, wr, wg = [], [], []
        for wi in range(6):
            t = wi / 5.0
            # Violent serpentine crawling sweep across the flagstones (zero straight radial spokes!)
            ang = a0 + tw * (0.62 * t + 0.34 * math.sin(t * math.pi * 2.3 + k * 1.1))
            r = r_start + (r_mid - r_start) * t
            # Erupts smoothly from underground (-14 cm) -> vaulted low crawling knuckles (Z=7..24 cm) -> grips floor (5..13 cm)
            if wi == 0:
                z = -14.0
            elif wi == 1:
                z = rng.uniform(5.0, 13.0)
            elif wi == 2:
                z = rng.uniform(13.0, 24.0)  # Vaulted low snare arch clearly above Z=2.2 cm sigil!
            elif wi == 3:
                z = rng.uniform(6.0, 15.0)
            elif wi == 4:
                z = rng.uniform(4.0, 10.0)
            else:
                z = rng.uniform(6.0, 14.0)
            wp.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            wr.append(max(2.3, (4.3 + 1.1 * (k % 3) * 0.5) * (1.0 - 0.34 * t)))
            wg.append(g_start + 0.44 * t)

        sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=4, burl_strength=0.14)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
            branch_phase=phase, sides=8, flute_count=2, flute_depth=0.22,
            twist_turns=tw * 0.75, bark_rough_cm=0.36, u_min=0.02, u_max=0.72,
            v_tile=2.2, seed=310.0 + k * 2.9, cap_start=True, cap_end=False,
            tag_val=1.0, vert_tag_map=tag_map,
        )

        # TRUE Y-BIFURCATION crawling out to circle perimeter (`R=245..265 cm`), plunging tips cleanly underground!
        fd = (wp[-1] - wp[-2]).normalized()
        cp = wp[-1] - fd * 1.8
        for side_s, rm in ((-1.0, 0.74), (+1.0, 0.64)):
            cd = v9.rotate_vec_z(fd, math.radians(side_s * rng.uniform(30.0, 52.0)))
            cd.z = rng.uniform(-0.18, 0.12)
            cd.normalize()
            v9.grow_crooked_y_branch(
                bm, uv0_layer, uv1_layer, tag_map, rng,
                start_pos=cp, start_dir=cd, start_rad=wr[-1] * rm, start_grow=wg[-1],
                gen=2, max_gen=3, branch_phase=min(1.0, max(0.0, phase + side_s * 0.06)),
                is_mycelium=False,
            )

    # 8 Circumferential Snaring Cross-Briars looping TANGENTIALLY around R=78..195 cm (ties the web into a true snare net!)
    for k in range(8):
        a0 = (math.tau * k) / 8.0 + 0.25
        tw = 1.0 if (k % 2 == 0) else -1.0
        r_ring = 78.0 + 108.0 * (k % 3) * 0.5
        phase = rng.uniform(0.15, 0.90)
        wp, wr, wg = [], [], []
        for wi in range(10):
            t = wi / 9.0
            ang = a0 + tw * (1.35 * t)
            rr = r_ring + 22.0 * math.sin(t * math.pi * 2.2 + k)
            z = -16.0 if (wi == 0 or wi == 9) else (rng.uniform(8.0, 21.0) * math.sin(t * math.pi))
            wp.append(Vector((math.cos(ang) * rr, math.sin(ang) * rr, z)))
            wr.append(max(1.2, 3.6 * (math.sin(max(0.04, min(0.96, t)) * math.pi) ** 0.55)))
            wg.append(0.32 + 0.58 * t)
        sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=3, burl_strength=0.11)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
            branch_phase=phase, sides=7, flute_count=2, flute_depth=0.20,
            twist_turns=tw * 0.6, bark_rough_cm=0.28, u_min=0.02, u_max=0.72,
            v_tile=2.0, seed=410.0 + k * 3.7, tag_val=1.0, vert_tag_map=tag_map,
        )

    # 10 High-Resolution Silky Serpentine Dark-Violet Mycelium Tendrils (22 smooth samples -> ZERO angular kinks!)
    for k in range(10):
        a0 = (math.tau * k) / 10.0 + rng.uniform(-0.15, 0.15)
        tw = 1.0 if (k % 2 == 0) else -1.0
        phase = rng.uniform(0.04, 0.94)
        r_max = rng.uniform(195.0, 248.0)
        wp, wr, wg = [], [], []
        for wi in range(22):
            t = wi / 21.0
            ang = a0 + tw * (0.78 * t) + math.sin(t * math.pi * 3.6 + k * 1.4) * 0.34
            r = 8.0 + r_max * (t ** 0.96)
            z = -12.0 if (wi == 0 or wi == 21) else (4.2 + 9.5 * (math.sin(t * math.pi * 2.5 + k) ** 2) * math.sin(t * math.pi))
            wp.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            wr.append(max(0.28, 1.35 * (math.sin(max(0.02, min(0.98, t)) * math.pi) ** 0.52)))
            wg.append(0.03 + 0.90 * t)
        sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=2, burl_strength=0.02)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
            branch_phase=phase, sides=6, flute_count=2, flute_depth=0.05, twist_turns=tw * 0.4,
            bark_rough_cm=0.05, u_min=0.68, u_max=0.84, v_tile=2.6, seed=490.0 + k * 2.3,
            tag_val=1.0, vert_tag_map=tag_map,
        )

    obj = finalize_bmesh("SM_RootseerLord_EntangleGroundWeb", bm, tag_map, ao_dist=68.0)
    print(f"[V10-BUILD] SM_RootseerLord_EntangleGroundWeb (Ground Briar Web R=260cm): verts={len(obj.data.vertices)} polys={len(obj.data.polygons)}", flush=True)
    return obj


# ============================================================================
# 6. UPGRADED V10 `SM_RootseerLord_RootCage` (Crooked Y-Fork Briar Snare + UV1 Growth!)
# ============================================================================
def build_v10_root_cage() -> bpy.types.Object:
    bm = bmesh.new()
    uv0_layer = bm.loops.layers.uv.new("UVMap")
    uv1_layer = bm.loops.layers.uv.new("GrowUV")
    tag_map: dict = {}
    rng = random.Random(2026121677)

    # 8 High-Res Crooked Gnarled Briar Vines spiraling tightly around bound victim (inner clear R >= 38 cm, H <= 134 cm)
    # Uses 16 control samples per helix so curves stay silky cylindrical around the victim while keeping organic wood knuckles!
    for k in range(8):
        a0 = (math.tau * k) / 8.0 + rng.uniform(-0.12, 0.12)
        sdir = 1.0 if (k % 2 == 0) else -1.0
        top_h = rng.uniform(108.0, 136.0)
        phase = rng.uniform(0.06, 0.94)
        base_r = rng.uniform(3.8, 4.9)
        wp, wr, wg = [], [], []
        for wi in range(16):
            t = wi / 15.0
            ang = a0 + sdir * (t * math.tau * 0.88 + 0.22 * math.sin(t * math.pi * 3.0 + k))
            r = 55.0 - 10.5 * math.sin(t * math.pi * 0.88) + 3.8 * math.sin(t * math.pi * 4.5 + k * 1.7) * math.sin(t * math.pi)
            z = -24.0 + (top_h + 24.0) * (t ** 0.96) + 3.5 * math.cos(t * math.pi * 3.5 + k) * math.sin(t * math.pi)
            wp.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            wr.append(max(0.45, base_r * ((1.0 - 0.88 * t) ** 1.05)))
            wg.append(t)

        sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(wp, wr, wg, sub_per_seg=3, burl_strength=0.13)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
            branch_phase=phase, sides=8, flute_count=2, flute_depth=0.22,
            twist_turns=0.75 * sdir, bark_rough_cm=0.36, u_min=0.02, u_max=0.72,
            v_tile=2.2, seed=600.0 + k * 3.1, tag_val=1.0, vert_tag_map=tag_map,
        )

        # 2 Crooked Y-Forked Briar Thorns peeling off elbows
        for ti, widx in enumerate((5, 10)):
            st = wp[widx]
            ao = math.atan2(st.y, st.x) + sdir * (0.42 if ti == 0 else -0.38)
            fp = [
                st,
                st + Vector((math.cos(ao) * 16.0, math.sin(ao) * 16.0, 14.0)),
                st + Vector((math.cos(ao + sdir * 0.55) * 30.0, math.sin(ao + sdir * 0.55) * 30.0, 30.0)),
            ]
            f_p, f_r, f_g = v9.catmull_rom_subdivide(fp, [2.6 - ti * 0.5, 1.5, 0.36], [wg[widx], min(1.0, wg[widx] + 0.14), 1.0], sub_per_seg=3, burl_strength=0.10)
            v9.add_crooked_limb(
                bm, uv0_layer, uv1_layer, f_p, f_r, f_g,
                branch_phase=min(1.0, phase + 0.1), sides=6, flute_count=2, flute_depth=0.16,
                twist_turns=0.35, bark_rough_cm=0.20, u_min=0.02, u_max=0.72,
                v_tile=1.0, seed=650.0 + k * 2 + ti, tag_val=1.0, vert_tag_map=tag_map,
            )

    # 5 Crooked Deep-Plunging Ground Anchor Claws (`Z = -26 cm`) pinning the snare cage into the earth
    for k in range(5):
        a0 = (math.tau * k) / 5.0 + 0.32
        cp = [
            Vector((math.cos(a0) * 46.0, math.sin(a0) * 46.0, 24.0)),
            Vector((math.cos(a0 + 0.24) * 72.0, math.sin(a0 + 0.24) * 72.0, 26.0)),
            Vector((math.cos(a0 - 0.18) * 94.0, math.sin(a0 - 0.18) * 94.0, 6.0)),
            Vector((math.cos(a0 + 0.06) * 106.0, math.sin(a0 + 0.06) * 106.0, -26.0)),
        ]
        c_p, c_r, c_g = v9.catmull_rom_subdivide(cp, [5.4, 4.1, 2.8, 1.4], [0.05, 0.30, 0.62, 0.90], sub_per_seg=4, burl_strength=0.14)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, c_p, c_r, c_g,
            branch_phase=0.1 + k * 0.16, sides=8, flute_count=2, flute_depth=0.22,
            twist_turns=0.45, bark_rough_cm=0.35, u_min=0.02, u_max=0.72,
            v_tile=1.5, seed=710.0 + k * 2.7, tag_val=1.0, vert_tag_map=tag_map,
        )

    # 5 Silky High-Res Serpentine Dark-Violet Mycelium Vines (24 smooth helix points -> ZERO polygonal chord cuts!)
    for k in range(5):
        a0 = (math.tau * k) / 5.0 + 0.55
        sdir = 1.0 if (k % 2 == 0) else -1.0
        mp, mr, mg = [], [], []
        for wi in range(24):
            t = wi / 23.0
            ang = a0 + sdir * (t * math.tau * 1.15) + 0.20 * math.sin(t * math.pi * 4.0 + k)
            r = 57.5 - 7.5 * math.sin(t * math.pi)
            z = -14.0 + 126.0 * t + 2.8 * math.sin(t * math.pi * 5.0 + k) * math.sin(t * math.pi)
            mp.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            mr.append(max(0.28, 1.15 * (math.sin(max(0.02, min(0.98, t)) * math.pi) ** 0.52)))
            mg.append(t)
        sm_p, sm_r, sm_g = v9.catmull_rom_subdivide(mp, mr, mg, sub_per_seg=2, burl_strength=0.02)
        v9.add_crooked_limb(
            bm, uv0_layer, uv1_layer, sm_p, sm_r, sm_g,
            branch_phase=0.2 + k * 0.15, sides=6, flute_count=2, flute_depth=0.05,
            twist_turns=0.25, bark_rough_cm=0.05, u_min=0.68, u_max=0.84,
            v_tile=2.2, seed=760.0 + k * 3.1, tag_val=1.0, vert_tag_map=tag_map,
        )

    obj = finalize_bmesh("SM_RootseerLord_RootCage", bm, tag_map, ao_dist=68.0)
    print(f"[V10-BUILD] SM_RootseerLord_RootCage (Crooked Briar Prison + UV1 Grow): verts={len(obj.data.vertices)} polys={len(obj.data.polygons)}", flush=True)
    return obj


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    objs = [
        build_v10_anchored_roots(),
        build_v10_entangle_spire_a(),
        build_v10_entangle_spire_b(),
        build_v10_entangle_spire_c(),
        build_v10_entangle_ground_web(),
        build_v10_root_cage(),
    ]

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[SAVED-BLEND-V10] {OUT_BLEND}", flush=True)

    exports = {}
    for obj in objs:
        lods = []
        for li, ratio in ((0, None), (1, 0.42), (2, 0.18)):
            fpath, tris = v9.export_lod_fbx(obj, EXP_P2_DIR, li, ratio)
            lods.append({"lod": li, "fbx": fpath, "tris": tris})
            print(f"[EXPORT-V10] {obj.name:34s} LOD{li}: {tris:6d} tris", flush=True)
        exports[obj.name] = lods

    receipt = {
        "batch": "RootseerLord_V10_WaistSyncAndSkill5Briars_20261216",
        "elapsed_s": round(time.time() - t0, 2),
        "blend": str(OUT_BLEND),
        "exports": exports,
    }
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[V10-BLENDER-DONE] Exported ALL 6 V10 Root Family Meshes (18 LOD FBXs) in {receipt['elapsed_s']}s -> {RECEIPT_OUT}", flush=True)


if __name__ == "__main__":
    main()
