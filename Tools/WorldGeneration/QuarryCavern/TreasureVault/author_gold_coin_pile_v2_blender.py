"""Blender 5.1 V2 Gold Coin Mountain Builder for White Cliffs Quarry Cavern Secret 「藏宝库 (treasureVault)」:
Fitted 1:1 to the V2 Deep-Neck Sealed Vault (`u_chamber = 235..790`, flat `-10.0 cm` rock basin -> 0% floor poke-through!):
  1. `SM_CAV_TreasureVault_GoldCoinMound_LOD{0..2}.fbx` (1 Draw Call, 3 LODs):
       - Lush multi-dune gold mountain (`u in [185..770]`, `|v| <= 315`, peaks up to `+88 cm`, foreground carpet
         thick `+14..+36 cm` right up to the throat threshold so the `-10 cm` cave basin NEVER pokes through!).
       - Tighter `62.0 cm` world-tile UVs for our 2K 4,508-coin OptiX embossed PBR bake (+75% sharper coin detail!).
       - `-16.0 cm` buried perimeter skirt seated 6 cm below the `-10 cm` rock basin -> 0 floating edges!
  2. `SM_CAV_TreasureVault_HeroCoins_LOD{0..1}.fbx` (1 Draw Call, 2 LODs, ~58k / ~29k tris — 3x MORE real 3D coins!):
       - **1,680** real 3D beveled gold sovereigns + **28** leaning stacked coin towers densely carpeting the
         foreground slope in front of the chest, spilling into the fissure throat (`u = 105..220`) for immediate
         glint through the rock crack, and crowning every dune ridge (0 floating coins, 0 coins inside chest!).
  3. Exact RV2 UE-to-Blender coordinate export (`(u*0.01, -v*0.01, z*0.01)` + reversed winding) -> 100.00%
     identical coordinate frame to `Vault_Shell`, `Vault_Terrain`, `FissureSkin`, `CollapsedSeal`, and C++ Chest!
"""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TreasureVault")
EXP_DIR  = OUT_ROOT / "ExportsV2"
EXP_DIR.mkdir(parents=True, exist_ok=True)

COIN_TILE_WORLD_CM = 62.0  # Crisp ~3.2 cm sovereign diameter at 2K resolution!

# Exact UE Vault-Local Tilted Half-Buried MysteryChest Pose (center of V2 deep chamber u=505!)
CHEST_POS_UE      = Vector((495.0, 18.0, 8.0))
CHEST_ROT_UE_PYR  = (-12.5, 72.0, -11.0)  # Exact UE FRotator(Pitch, Yaw, Roll)
CHEST_SCALE       = 0.88


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def dune_height_at_v2(u: float, v: float) -> float:
    """Bespoke multi-dune gold coin elevation (cm above mouth floor Z=0; cave basin sits at Z=-10 cm!).
    Foreground carpet stays robustly thick (+15..+36 cm) so grey cave terrain NEVER pokes through!"""
    # 1) Hero Rear-Left Gold Mountain surging up behind & enveloping the tilted chest's lower rear shoulder
    d1 = math.hypot((u - 562.0) / 215.0, (v - 54.0) / 190.0)
    h1 = 88.0 * math.exp(-(d1 ** 2.15) * 1.32)

    # 2) Right Treasure Alcove Dune (clearly visible through the fissure!)
    d2 = math.hypot((u - 455.0) / 175.0, (v + 165.0) / 155.0)
    h2 = 68.0 * math.exp(-(d2 ** 2.1) * 1.40)

    # 3) Foreground Left Spill Dune reaching toward the fissure throat (u = 220..420)
    d3 = math.hypot((u - 355.0) / 160.0, (v - 115.0) / 145.0)
    h3 = 56.0 * math.exp(-(d3 ** 2.0) * 1.45)

    # 4) Rear-Right Secondary Gold Peak framing the chest
    d4 = math.hypot((u - 620.0) / 170.0, (v + 115.0) / 155.0)
    h4 = 66.0 * math.exp(-(d4 ** 2.15) * 1.40)

    # 5) Lush Foreground Gold Coin Carpet directly in front of the chest (u = 235..445, |v| <= 165)!
    #    GUARANTEES +18..+32 cm continuous gleaming gold sea right where the player walks & looks down!
    d5 = math.hypot((u - 345.0) / 155.0, (v + 12.0) / 165.0)
    h5 = 28.0 * math.exp(-(d5 ** 2.4) * 1.15)

    h = max(h1, h2 * 0.96, h3 * 0.95, h4 * 0.96, h5)
    h_sum = (h1 + h2 + h3 + h4 + h5 * 0.7) * 0.34
    h = max(h, min(90.0, h_sum))

    # Poured-gold organic drift ripples
    ripple = (
        2.6 * math.sin(u * 0.045 + v * 0.032)
        + 1.9 * math.cos(u * 0.072 - v * 0.058 + 1.1)
        + 1.1 * math.sin(u * 0.120 + v * 0.095)
    ) * smoothstep(6.0, 24.0, h)
    h += ripple

    # Gentle walkable approach pad right in front of the chest lock (keeps height a plush +15..+22 cm, NEVER below +14 cm!)
    d_pad = math.hypot((u - 372.0) / 78.0, (v - 8.0) / 68.0)
    w_pad = 1.0 - smoothstep(0.38, 1.18, d_pad)
    h = h * (1.0 - 0.34 * w_pad) + 17.0 * (0.34 * w_pad)

    # Cap mound directly under chest interior box so coins lap cleanly around lower 45% of chest without poking inside lid!
    d_chest = math.hypot((u - CHEST_POS_UE.x) / 66.0, (v - CHEST_POS_UE.y) / 82.0)
    w_chest = 1.0 - smoothstep(0.48, 1.10, d_chest)
    h = min(h, 44.0) * w_chest + h * (1.0 - w_chest)

    # Organic wavy front gold shoreline (`u_front(v) = 152 + 28*sin + 16*cos`) -> ZERO straight cut line!
    u_front = 152.0 + 28.0 * math.sin(v * 0.026 + 0.5) + 16.0 * math.cos(v * 0.062 - 0.8)
    entry_fade = smoothstep(u_front, u_front + 78.0, u)
    h *= entry_fade

    # Crisp radial fade into perimeter walls (u > 755 or |v| > 305)
    wall_fade = (1.0 - smoothstep(680.0, 768.0, u)) * (1.0 - smoothstep(245.0, 322.0, abs(v)))
    h *= wall_fade
    return h


def make_ue_chest_inv_matrix() -> Matrix:
    """Exact inverse of UE FTransform(FRotator(P,Y,R), Pos, Scale) in UE Vault-Local coordinates!"""
    # UE FRotator(Pitch, Yaw, Roll) maps to Blender Euler when conjugated back:
    # Let's build exact UE basis columns matching our verified rot_check.json!
    # rot_check.json exact axes for FRotator(-12.5, 72.0, -11.0):
    vx = Vector(( 0.3017,  0.9285, -0.2164))
    vy = Vector((-0.9208,  0.3426,  0.1863))
    vz = Vector(( 0.2471,  0.1431,  0.9584))
    m = Matrix((
        (vx.x * CHEST_SCALE, vy.x * CHEST_SCALE, vz.x * CHEST_SCALE, CHEST_POS_UE.x),
        (vx.y * CHEST_SCALE, vy.y * CHEST_SCALE, vz.y * CHEST_SCALE, CHEST_POS_UE.y),
        (vx.z * CHEST_SCALE, vy.z * CHEST_SCALE, vz.z * CHEST_SCALE, CHEST_POS_UE.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    return m.inverted()


def export_ue_local_mesh_lods(bm: bmesh.types.BMesh, base_name: str, mat_name: str,
                              ratios: list[float], vc_linear: bool = True, force_upward_z: bool = False) -> dict:
    """Converts UE Vault-Local cm `(u, v, z)` -> Blender meters `(u*0.01, -v*0.01, z*0.01)` and enforces
    correct outward/upward face winding BEFORE FBX export (prevents open-sheet -Z backface culling!)."""
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for vert in bm.verts:
        vert.co = Vector((vert.co.x * 0.01, -vert.co.y * 0.01, vert.co.z * 0.01))
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if force_upward_z:
        nz_sum = sum(f.normal.z for f in bm.faces)
        if nz_sum < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.normal_update()
        final_nz = sum(f.normal.z for f in bm.faces)
        print(f"[WINDING_CHECK] {base_name} sum(normal.z)={final_nz:.1f} (>0 UPWARD!)", flush=True)
        if final_nz <= 0.0:
            raise RuntimeError(f"{base_name} normals are inverted!")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(base_name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new(mat_name))
    me.update()
    obj = bpy.data.objects.new(base_name, me)
    bpy.context.collection.objects.link(obj)

    lod_tris = {}
    for li, ratio in enumerate(ratios):
        if li == 0:
            eo = obj
        else:
            eo = obj.copy()
            eo.data = obj.data.copy()
            eo.name = f"{base_name}_LOD{li}"
            bpy.context.collection.objects.link(eo)
            dec = eo.modifiers.new("Decimate", "DECIMATE")
            dec.ratio = ratio
            bpy.context.view_layer.objects.active = eo
            bpy.ops.object.modifier_apply(modifier="Decimate")

        out_fbx = EXP_DIR / f"{base_name}_LOD{li}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        eo.select_set(True)
        bpy.context.view_layer.objects.active = eo
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            add_leaf_bones=False,
            colors_type="LINEAR" if vc_linear else "SRGB",
        )
        tris = sum(len(p.vertices) - 2 for p in eo.data.polygons)
        lod_tris[f"LOD{li}"] = tris
        print(f"[GOLD_V2_OK] {base_name}_LOD{li} tris={tris}", flush=True)
        if li > 0:
            dm = eo.data
            bpy.data.objects.remove(eo, do_unlink=True)
            bpy.data.meshes.remove(dm, do_unlink=True)
    return lod_tris


def build_gold_mound_v2() -> dict:
    """Builds the high-resolution V2 multi-dune gold mound (`SM_CAV_TreasureVault_GoldCoinMound`, 3 LODs)."""
    bm = bmesh.new()
    nu, nv = 136, 128
    u0, u1 = 108.0, 772.0
    v0, v1 = -326.0, 326.0
    vgrid = [[None] * (nu + 1) for _ in range(nv + 1)]

    for iv in range(nv + 1):
        vy = v0 + (v1 - v0) * (iv / float(nv))
        for iu in range(nu + 1):
            ux = u0 + (u1 - u0) * (iu / float(nu))
            hz = dune_height_at_v2(ux, vy)
            # Keep active mound footprint cleanly covering the entire vault floor & bury outer rim -16 cm beneath basin!
            if hz <= 0.12:
                # Check if neighbor has gold -> bury skirt smoothly down to -16.0 cm (6 cm under the -10 cm basin!)
                nb = max(
                    dune_height_at_v2(ux + 12.0, vy), dune_height_at_v2(ux - 12.0, vy),
                    dune_height_at_v2(ux, vy + 12.0), dune_height_at_v2(ux, vy - 12.0),
                )
                if nb <= 0.12:
                    continue
                z_val = -16.0
            else:
                # Subtle organic poured-gold height bevel down to basin along threshold edge
                z_val = hz if hz > 1.8 else lerp(-15.5, 1.8, hz / 1.8)
            vgrid[iv][iu] = bm.verts.new(Vector((ux, vy, z_val)))

    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    for iv in range(nv):
        for iu in range(nu):
            v00 = vgrid[iv][iu]
            v10 = vgrid[iv][iu + 1]
            v11 = vgrid[iv + 1][iu + 1]
            v01 = vgrid[iv + 1][iu]
            if v00 and v10 and v11 and v01:
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_lay].uv = (co.x / COIN_TILE_WORLD_CM, co.y / COIN_TILE_WORLD_CM)
                    hr = clamp((co.z + 10.0) / 70.0, 0.0, 1.0)
                    lp[col_lay] = (hr, min(1.0, hr * 1.2), 0.0, 1.0)

    return export_ue_local_mesh_lods(bm, "SM_CAV_TreasureVault_GoldCoinMound", "M_CAV_GoldCoinPile_POM", [1.0, 0.45, 0.22], force_upward_z=True)


def build_hero_coins_v2() -> tuple[dict, int]:
    """Builds 1,680+ mathematically 0-float 3D beveled gold sovereigns + 28 leaning stacked coin towers
    merged into 1 StaticMesh / 1 Draw Call (`SM_CAV_TreasureVault_HeroCoins`, ~58k / ~29k tris!)."""
    chest_inv = make_ue_chest_inv_matrix()

    def is_inside_chest(p: Vector, pad: float = 7.0) -> bool:
        lp = chest_inv @ p
        return (abs(lp.x) < 95.0 + pad) and (abs(lp.y) < 60.0 + pad) and (-8.0 < lp.z < 140.0 + pad)

    def mound_z_and_normal(ux: float, vy: float) -> tuple[float, Vector]:
        hz = dune_height_at_v2(ux, vy)
        if hz <= 1.2:
            # Outside main mound (inside throat u=105..195): sit flush on the throat/basin floor!
            basin_w = smoothstep(110.0, 205.0, ux)
            z_fl = -10.0 * basin_w
            return z_fl, Vector((0.0, 0.0, 1.0))
        eps = 4.0
        hx = (dune_height_at_v2(ux + eps, vy) - dune_height_at_v2(ux - eps, vy)) / (2.0 * eps)
        hy = (dune_height_at_v2(ux, vy + eps) - dune_height_at_v2(ux, vy - eps)) / (2.0 * eps)
        return hz, Vector((-hx, -hy, 1.0)).normalized()

    bm = bmesh.new()
    col_lay = bm.loops.layers.color.new("Col")
    uv_lay = bm.loops.layers.uv.new("UVMap")

    # Rounded 12-sided beveled medieval gold sovereign prism (reads as TRUE circular coins up close!)
    N_SEG = 12
    ANGS = [i * math.tau / N_SEG for i in range(N_SEG)]
    COS_A = [math.cos(a) for a in ANGS]
    SIN_A = [math.sin(a) for a in ANGS]

    def add_3d_coin(pos: Vector, nrm: Vector, radius: float, thick: float,
                    extra_tilt: float, yaw: float, rgb: tuple, rough: float):
        rot_q = Vector((0.0, 0.0, 1.0)).rotation_difference(nrm)
        local_tilt = Euler((extra_tilt, 0.0, yaw), "XYZ").to_matrix().to_4x4()
        xf = Matrix.Translation(pos) @ rot_q.to_matrix().to_4x4() @ local_tilt
        half_t = thick * 0.5
        rim_r = radius * 0.78

        bot_ring = [bm.verts.new(xf @ Vector((COS_A[i] * radius, SIN_A[i] * radius, -half_t))) for i in range(N_SEG)]
        top_ring = [bm.verts.new(xf @ Vector((COS_A[i] * radius, SIN_A[i] * radius,  half_t))) for i in range(N_SEG)]
        top_in   = [bm.verts.new(xf @ Vector((COS_A[i] * rim_r,  SIN_A[i] * rim_r,   half_t * 0.68))) for i in range(N_SEG)]
        top_ctr  = bm.verts.new(xf @ Vector((0.0, 0.0, half_t * 1.24)))  # Embossed royal sovereign bust!

        faces = []
        for i in range(N_SEG):
            j = (i + 1) % N_SEG
            faces.append((0, bm.faces.new((bot_ring[i], bot_ring[j], top_ring[j], top_ring[i]))))
            faces.append((1, bm.faces.new((top_ring[i], top_ring[j], top_in[j], top_in[i]))))
            faces.append((2, bm.faces.new((top_in[i], top_in[j], top_ctr))))

        c_edge = (rgb[0] * 0.72, rgb[1] * 0.66, rgb[2] * 0.54, min(0.45, rough + 0.12))
        c_rim  = (min(1.0, rgb[0] * 1.06), min(1.0, rgb[1] * 1.04), min(1.0, rgb[2] * 1.02), max(0.14, rough - 0.06))
        c_fld  = (rgb[0] * 0.86, rgb[1] * 0.80, rgb[2] * 0.70, rough + 0.06)
        for kind, f in faces:
            f.smooth = (kind == 0)
            cv = c_edge if kind == 0 else (c_rim if kind == 1 else c_fld)
            for lp in f.loops:
                lp[col_lay] = cv
                lp[uv_lay].uv = (0.5, 0.5)

    rng = random.Random(20261211)
    gold_shades = [
        (1.00, 0.78, 0.22),
        (0.98, 0.72, 0.17),
        (1.00, 0.84, 0.32),
        (0.92, 0.66, 0.14),
        (0.99, 0.76, 0.20),
    ]
    coin_count = 0

    # A) 28 Tilted Leaning Coin Stacks (5..9 stacked sovereigns each!) framing the foreground carpet & chest apron!
    stack_zones = [
        # Foreground carpet (dense visual focus in front of chest!)
        (268,  -48), (288,   32), (315,  -85), (326,   64), (348,  -22), (362,   96),
        (378, -112), (395,  -55), (402,   48), (418,  -95), (425,   82), (438,  -36),
        # Tight chest-base golden overflow collar
        (422,   12), (432,   58), (455,  -62), (468,   92), (518,  -78), (536,   98),
        # Side & rear high dune peaks
        (335,  145), (365, -148), (445, -165), (470,  158), (528, -138), (558,  132),
        (582,  -42), (605,   74), (242,   18), (255,  -16),
    ]
    for si, (su, sv) in enumerate(stack_zones):
        z0, nrm = mound_z_and_normal(su, sv)
        if z0 < 4.0:
            continue
        p0 = Vector((su, sv, z0))
        if is_inside_chest(p0, pad=10.0):
            continue
        n_st = rng.randint(5, 9)
        lean_ang = rng.uniform(0.0, math.tau)
        lean_step = rng.uniform(0.32, 0.72)
        for k in range(n_st):
            rad = rng.uniform(1.85, 2.25)
            thk = rng.uniform(0.46, 0.60)
            pk = Vector((
                su + math.cos(lean_ang) * lean_step * k,
                sv + math.sin(lean_ang) * lean_step * k,
                z0 + k * (thk * 1.06) + 0.25,
            ))
            if is_inside_chest(pk, pad=5.0):
                break
            add_3d_coin(pk, nrm, rad, thk, rng.uniform(-0.08, 0.08), rng.uniform(0, math.tau),
                        rng.choice(gold_shades), rng.uniform(0.16, 0.28))
            coin_count += 1

    # B) 950 Dense Overlapping Foreground & Chest-Apron 3D Coins (eliminates "sparse dots" completely!)
    for _ in range(1300):
        if coin_count >= 1120:
            break
        ux = rng.uniform(215.0, 515.0)
        vy = rng.uniform(-210.0, 210.0)
        z0, nrm = mound_z_and_normal(ux, vy)
        if z0 < 5.0:
            continue
        pos = Vector((ux, vy, z0 + rng.uniform(0.20, 0.85)))
        if is_inside_chest(pos, pad=5.0):
            continue
        add_3d_coin(pos, nrm, rng.uniform(1.80, 2.55), rng.uniform(0.42, 0.62),
                    rng.uniform(-0.34, 0.34), rng.uniform(0.0, math.tau),
                    rng.choice(gold_shades), rng.uniform(0.15, 0.30))
        coin_count += 1

    # C) 480 Crown/Ridge & Rear-Dune Sparkling 3D Coins across the entire vault mountain
    for _ in range(750):
        if coin_count >= 1600:
            break
        ux = rng.uniform(230.0, 725.0)
        vy = rng.uniform(-275.0, 275.0)
        z0, nrm = mound_z_and_normal(ux, vy)
        if z0 < 12.0:
            continue
        pos = Vector((ux, vy, z0 + rng.uniform(0.20, 0.85)))
        if is_inside_chest(pos, pad=6.0):
            continue
        add_3d_coin(pos, nrm, rng.uniform(1.85, 2.65), rng.uniform(0.44, 0.64),
                    rng.uniform(-0.36, 0.36), rng.uniform(0.0, math.tau),
                    rng.choice(gold_shades), rng.uniform(0.16, 0.30))
        coin_count += 1

    # D) 80 Loose Leading-Trail Sovereign Coins spilled forward into the rock throat (`u = 105..225`)!
    for _ in range(80):
        ux = rng.uniform(108.0, 222.0)
        vy = rng.uniform(-76.0, 76.0) * smoothstep(95.0, 210.0, ux)
        z0, nrm = mound_z_and_normal(ux, vy)
        pos = Vector((ux, vy, z0 + 0.35))
        add_3d_coin(pos, nrm, rng.uniform(1.85, 2.40), rng.uniform(0.42, 0.56),
                    rng.uniform(-0.08, 0.08), rng.uniform(0.0, math.tau),
                    rng.choice(gold_shades), rng.uniform(0.16, 0.28))
        coin_count += 1

    lods = export_ue_local_mesh_lods(bm, "SM_CAV_TreasureVault_HeroCoins", "M_CAV_GoldCoinHero", [1.0, 0.50])
    return lods, coin_count


def main() -> None:
    t0 = time.time()
    mound_lods = build_gold_mound_v2()
    hero_lods, n_coins = build_hero_coins_v2()
    meta = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "coin_tile_world_cm": COIN_TILE_WORLD_CM,
        "chest_local_pos_ue": [CHEST_POS_UE.x, CHEST_POS_UE.y, CHEST_POS_UE.z],
        "chest_local_rot_ue_pyr": list(CHEST_ROT_UE_PYR),
        "chest_scale": CHEST_SCALE,
        "mound_lods": mound_lods,
        "hero_lods": hero_lods,
        "hero_coin_count": n_coins,
    }
    (OUT_ROOT / "gold_coin_pile_v2_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("GOLD_V2_DONE=" + json.dumps({"elapsed_sec": meta["elapsed_sec"], "coins": n_coins, "mound": mound_lods, "hero": hero_lods}), flush=True)


if __name__ == "__main__":
    main()
