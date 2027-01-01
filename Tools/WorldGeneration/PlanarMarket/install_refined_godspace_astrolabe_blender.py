"""Reuses & refines FPSGAME's existing GodSpaceCore_Starfield_V4 (主神空间宇宙球体)
as the Central Celestial Astrolabe inside the 48x64m PlanarMarket V3.5 Sanctum!

Refinements applied (zero mutation to original GodSpaceCoreStarfield20261005!):
  1. Appends all 35 authored meshes (3m Starfield Sphere + Engraved Gold OrbitBand A/B + 16 Bezels & Sapphires)
     and scales cleanly by 1.28x (Cosmic Core Ø3.84m, Orbit Rings Ø5.58m / Ø5.93m) centered at (0, 32.0, Z=+3.95m).
  2. Upgrades the Cosmic Starfield shader with genuine T_CoreStarfield_BaseColor + T_CoreNebula_Detail +
     T_CoreStars_Emissive + subtle indigo Fresnel cosmic aura + glossy clearcoat glass depth!
  3. Builds a sculpted 3-Tier Octagonal Dark-Marble & Engraved-Gold Cathedral Pedestal Cradle (Z=-0.60 -> +1.05m)
     + 210-degree Meridian Cradle Arc + 2 Counter-Tilted Outer Engraved-Gold Ecliptic Armillary Rings (Ø6.8m & Ø7.5m)
     studded with 16 faceted sapphires in gold bezels, textured with the same T_CoreGold_* astronomical tick-mark PBR!
  4. Saves PM_Sanctum_V35_WithAstrolabe_Master.blend, exports standalone SM_PM_CentralAstrolabe_Refined.fbx,
     and renders 3 Cycles OptiX beauty views verifying integration into the 48x64m Pure Shell!
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

GODSPACE_DIR   = Path(r"D:\FPS3D\FPSGAME\SourceAssets\GodSpaceCoreStarfield20261005\DetailV4\Authored")
GODSPACE_BLEND = GODSPACE_DIR / "GodSpaceCore_Starfield_V4_Editable.blend"
GODSPACE_TEX   = GODSPACE_DIR / "Textures"

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32")
ARCH_DIR   = SRC_ROOT / "04_Architecture"
FBX_DIR    = ARCH_DIR / "FBX_UE5"
IN_BLEND   = ARCH_DIR / "PM_Sanctum_V35_PureShell_48x64m_Master.blend"
OUT_BLEND  = ARCH_DIR / "PM_Sanctum_V35_WithAstrolabe_Master.blend"
REV_DIR    = Path("F:/FPSGAMEData/ArtReviews/WorldGeneration/PlanarMarket_Astrolabe_20261231")
ART_DIR    = Path(r"C:\Users\allan\.gemini\antigravity\brain\22c19259-6558-46fe-ae09-7d15043f3b40")

REV_DIR.mkdir(parents=True, exist_ok=True)


def build_refined_starfield_material() -> bpy.types.Material:
    """Deep obsidian-velvet Hubble cosmos crystal sphere using genuine GodSpace V4 textures:
    - T_CoreStarfield_BaseColor: Milky Way galactic band (deep obsidian + indigo/cobalt/violet nebula)
    - T_CoreNebula_Detail (Non-Color R/G masks!): modulates Milky Way luminosity for volumetric depth (NEVER raw RGB!)
    - T_CoreStars_Emissive: crisp starfield + diffraction spikes (boosted as blazing pinprick stars)
    - Tight rim^4 sapphire atmospheric edge aura + polished crystal glass Clearcoat!
    """
    mat = bpy.data.materials.new("MI_PM_Astrolabe_Starfield_Refined")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    # 1) Genuine Milky Way BaseColor
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(GODSPACE_TEX / "T_CoreStarfield_BaseColor.png"), check_existing=True)
    nt.links.new(tc.outputs["UV"], t_bc.inputs["Vector"])

    # 2) Non-Color 3-channel detail noise mask (tiled 2.5x) -> extracts Red channel to sculpt wispy nebula clouds!
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.5, 2.5, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    t_neb = nt.nodes.new("ShaderNodeTexImage")
    t_neb.image = bpy.data.images.load(str(GODSPACE_TEX / "T_CoreNebula_Detail.png"), check_existing=True)
    t_neb.image.colorspace_settings.name = "Non-Color"
    nt.links.new(mp.outputs["Vector"], t_neb.inputs["Vector"])
    sep_neb = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_neb.outputs["Color"], sep_neb.inputs["Color"])

    # Remap Red mask [0..1] -> [0.55..1.65] multiplier for rich internal Milky Way cloud contrast
    mr_neb = nt.nodes.new("ShaderNodeMapRange")
    mr_neb.inputs["From Min"].default_value = 0.0
    mr_neb.inputs["From Max"].default_value = 1.0
    mr_neb.inputs["To Min"].default_value = 0.55
    mr_neb.inputs["To Max"].default_value = 1.75
    nt.links.new(sep_neb.outputs["Red"], mr_neb.inputs["Value"])

    # Sculpted deep-space Milky Way band
    neb_mul = nt.nodes.new("ShaderNodeVectorMath")
    neb_mul.operation = "SCALE"
    nt.links.new(t_bc.outputs["Color"], neb_mul.inputs[0])
    nt.links.new(mr_neb.outputs["Result"], neb_mul.inputs["Scale"])

    # Deep obsidian-indigo crystal base (almost black so cathedral ambient light never washes out space!)
    bsdf.inputs["Base Color"].default_value = (0.004, 0.006, 0.016, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.06
    bsdf.inputs["IOR"].default_value = 1.56
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.45
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
        bsdf.inputs["Coat Roughness"].default_value = 0.035

    # 3) Blazing pinprick stars (T_CoreStars_Emissive scaled 6.5x for brilliant pinpoint sparkle!)
    t_em = nt.nodes.new("ShaderNodeTexImage")
    t_em.image = bpy.data.images.load(str(GODSPACE_TEX / "T_CoreStars_Emissive.png"), check_existing=True)
    nt.links.new(tc.outputs["UV"], t_em.inputs["Vector"])

    star_boost = nt.nodes.new("ShaderNodeVectorMath")
    star_boost.operation = "SCALE"
    star_boost.inputs["Scale"].default_value = 6.5
    nt.links.new(t_em.outputs["Color"], star_boost.inputs[0])

    # Boost Milky Way band glow (2.6x) while keeping empty deep space pitch obsidian!
    mw_boost = nt.nodes.new("ShaderNodeVectorMath")
    mw_boost.operation = "SCALE"
    mw_boost.inputs["Scale"].default_value = 2.8
    nt.links.new(neb_mul.outputs["Vector"], mw_boost.inputs[0])

    # Tight outer rim^4 deep cosmic sapphire edge halo (ONLY at extreme grazing edge, never milky in center!)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.42
    rim_pow = nt.nodes.new("ShaderNodeMath")
    rim_pow.operation = "POWER"
    rim_pow.inputs[1].default_value = 4.2
    nt.links.new(lw.outputs["Facing"], rim_pow.inputs[0])

    rim_vec = nt.nodes.new("ShaderNodeVectorMath")
    rim_vec.operation = "SCALE"
    rim_vec.inputs[0].default_value = (0.04, 0.22, 0.95)
    nt.links.new(rim_pow.outputs["Value"], rim_vec.inputs["Scale"])

    # Sum = Sculpted Milky Way + Blazing Pinprick Stars + Razor-Thin Sapphire Atmospheric Rim
    add1 = nt.nodes.new("ShaderNodeVectorMath")
    add1.operation = "ADD"
    nt.links.new(mw_boost.outputs["Vector"], add1.inputs[0])
    nt.links.new(star_boost.outputs["Vector"], add1.inputs[1])

    add2 = nt.nodes.new("ShaderNodeVectorMath")
    add2.operation = "ADD"
    nt.links.new(add1.outputs["Vector"], add2.inputs[0])
    nt.links.new(rim_vec.outputs["Vector"], add2.inputs[1])

    nt.links.new(add2.outputs["Vector"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    if hasattr(mat, "cycles"):
        mat.cycles.emission_sampling = "NONE"
    return mat


def build_engraved_gold_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("MI_PM_Astrolabe_EngravedGold")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(GODSPACE_TEX / "T_CoreGold_BaseColor.png"), check_existing=True)
    nt.links.new(tc.outputs["UV"], t_bc.inputs["Vector"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(GODSPACE_TEX / "T_CoreGold_ORM.png"), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tc.outputs["UV"], t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.96

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(GODSPACE_TEX / "T_CoreGold_Normal.png"), check_existing=True)
    t_n.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tc.outputs["UV"], t_n.inputs["Vector"])
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.25
    nt.links.new(t_n.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_sapphire_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("MI_PM_Astrolabe_Sapphire")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (0.01, 0.07, 0.58, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["IOR"].default_value = 1.77
    bsdf.inputs["Emission Color"].default_value = (0.02, 0.16, 0.95, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.88
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.02
    if hasattr(mat, "cycles"):
        mat.cycles.emission_sampling = "NONE"
    return mat


def sweep_ring_band(bm, uv_lay, center: Vector, radius: float, width: float, thick: float, rot_euler, mat_gold: int, mat_sapphire: int, n_seg: int = 96, n_gems: int = 8, arc_deg: float = 360.0, start_deg: float = 0.0):
    """Sweeps a refined chamfered astronomical degree-ring band (with UV matching T_CoreGold_* tick marks!) + inset sapphire cabochons."""
    rm = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    hw = width * 0.5
    ht = thick * 0.5
    ch = min(hw, ht) * 0.28
    # Octagonal chamfered rectangular band cross-section in (radial, axial)
    prof = [
        (-ht + ch, -hw), ( ht - ch, -hw),
        ( ht, -hw + ch), ( ht,  hw - ch),
        ( ht - ch,  hw), (-ht + ch,  hw),
        (-ht,  hw - ch), (-ht, -hw + ch),
    ]
    n_p = len(prof)
    closed = (arc_deg >= 359.5)
    steps = n_seg if closed else (n_seg + 1)
    rings = []
    for i in range(steps):
        ang = math.radians(start_deg + arc_deg * (i / float(n_seg)))
        ca, sa = math.cos(ang), math.sin(ang)
        r_dir = Vector((ca, sa, 0.0))
        z_dir = Vector((0.0, 0.0, 1.0))
        p_c = r_dir * radius
        ring = []
        for dr, dz in prof:
            local_p = p_c + r_dir * dr + z_dir * dz
            ring.append(bm.verts.new(center + (rm @ local_p)))
        rings.append(ring)

    n_pairs = n_seg if closed else (steps - 1)
    for i in range(n_pairs):
        r0 = rings[i]
        r1 = rings[(i + 1) % steps]
        u0 = (i / float(n_seg)) * 8.0
        u1 = ((i + 1) / float(n_seg)) * 8.0
        for j in range(n_p):
            jn = (j + 1) % n_p
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mat_gold
            f.smooth = True
            v0, v1 = j / float(n_p), (j + 1) / float(n_p)
            for lp, uv in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                lp[uv_lay].uv = uv

    if not closed:
        # Cap both open ends cleanly BEFORE bmesh.ops; add sleek Gimbal Trunnion Collar bearings locking into the equatorial ring!
        bm.faces.new(list(reversed(rings[0]))).material_index = mat_gold
        bm.faces.new(rings[-1]).material_index = mat_gold
        for end_ang in (math.radians(start_deg), math.radians(start_deg + arc_deg)):
            ca, sa = math.cos(end_ang), math.sin(end_ang)
            pos_tip = center + (rm @ Vector((ca * radius, sa * radius, 0.0)))
            # Sleek cylindrical gimbal trunnion collar oriented radially
            t_rot = rm @ Euler((0.0, math.radians(90.0), end_ang), "XYZ").to_matrix().to_4x4()
            ret_t = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16,
                                          radius1=width * 0.62, radius2=width * 0.56, depth=thick * 2.2,
                                          matrix=Matrix.Translation(pos_tip) @ t_rot)
            for v in ret_t["verts"]:
                for f in v.link_faces:
                    f.material_index = mat_gold
                    f.smooth = True

    # Sleek low-profile octagonal gold bezel mounts + glowing deep royal sapphire cabochons!
    if n_gems > 0:
        for gi in range(n_gems):
            ang = math.radians(start_deg + arc_deg * ((gi + 0.5) / float(n_gems)))
            ca, sa = math.cos(ang), math.sin(ang)
            r_out = radius + ht + 0.008
            pos_local = Vector((ca * r_out, sa * r_out, 0.0))
            pos_world = center + (rm @ pos_local)
            # Align local Z axis radially outward along (ca, sa, 0)
            rad_rot = rm @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Rotation(math.radians(90.0), 4, "Y")
            # Low-profile chamfered octagonal gold bezel frame
            ret_b = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8,
                                          radius1=width * 0.44, radius2=width * 0.36, depth=0.055,
                                          matrix=Matrix.Translation(pos_world) @ rad_rot)
            for v in ret_b["verts"]:
                for f in v.link_faces:
                    f.material_index = mat_gold
                    f.smooth = False
            # Crisp faceted sapphire crystal proudly seated in the bezel
            pos_gem = center + (rm @ Vector((ca * (r_out + 0.028), sa * (r_out + 0.028), 0.0)))
            ret_g = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8,
                                          radius1=width * 0.30, radius2=width * 0.18, depth=0.045,
                                          matrix=Matrix.Translation(pos_gem) @ rad_rot)
            for v in ret_g["verts"]:
                for f in v.link_faces:
                    f.material_index = mat_sapphire
                    f.smooth = False


def build_astrolabe_cradle_and_rings(orb_center: Vector, pit_z: float, m_marble, m_gold, m_sapphire) -> bpy.types.Object:
    """Builds the sculpted 3-tier octagonal dark-marble pedestal + meridian cradle arc + 2 outer ecliptic engraved rings
    anchoring the reused GodSpace cosmic sphere seamlessly into the Sanctum's Ø10.0m sunken pit!"""
    me = bpy.data.meshes.new("SM_PM_Astrolabe_Cradle_Mesh")
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    # Material slots: 0=m_marble, 1=m_gold, 2=m_sapphire

    cx, cy = orb_center.x, orb_center.y

    # 1) 3-Tier Octagonal Dark-Veined-Marble & Gold Pedestal (pit_z = -0.60 -> +0.90m, clear of rings!)
    tiers = [
        (2.65, 2.50, pit_z,        pit_z + 0.38, 0),
        (2.54, 2.54, pit_z + 0.38, pit_z + 0.45, 1),  # Gold fillet ring
        (2.02, 1.86, pit_z + 0.45, pit_z + 0.92, 0),
        (1.90, 1.90, pit_z + 0.92, pit_z + 0.99, 1),  # Gold fillet ring
        (1.38, 1.18, pit_z + 0.99, pit_z + 1.42, 0),
        (1.24, 1.24, pit_z + 1.42, pit_z + 1.50, 1),  # Gold crown collar (top = +0.90m)
    ]
    for r1, r2, z0, z1, mi in tiers:
        ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=r1, radius2=r2, depth=z1 - z0,
                                    matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))))
        for v in ret["verts"]:
            for f in v.link_faces:
                f.normal_update()
                f.material_index = mi
                f.smooth = (mi == 1)
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_lay].uv = (co.x / 4.0, co.y / 4.0) if abs(f.normal.z) > 0.5 else (math.atan2(co.y - cy, co.x - cx) * r1 / 3.0, co.z / 2.4)

    # 2) Central Sculpted Brass Spindle Pier + Nadir Saddle supporting the Meridian Cradle Arc (Z = +0.86 -> +1.25m)
    z_cradle_bot = orb_center.z - 3.28
    ret_sp = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=0.52, radius2=0.34, depth=max(0.24, (z_cradle_bot + 0.06) - (pit_z + 1.42)),
                                   matrix=Matrix.Translation((cx, cy, 0.5 * (pit_z + 1.42 + z_cradle_bot + 0.06))))
    for v in ret_sp["verts"]:
        for f in v.link_faces:
            f.normal_update()
            f.material_index = 1
            f.smooth = abs(f.normal.z) < 0.7
            for lp in f.loops:
                lp[uv_lay].uv = (lp.vert.co.x / 2.0, lp.vert.co.y / 2.0) if abs(f.normal.z) > 0.5 else (math.atan2(lp.vert.co.y - cy, lp.vert.co.x - cx), lp.vert.co.z)
    # Sculpted Nadir Cradle Boss Collar embracing the meridian ring intersection
    ret_nb = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.40, radius2=0.30, depth=0.32,
                                   matrix=Matrix.Translation((cx, cy, z_cradle_bot)))
    for v in ret_nb["verts"]:
        for f in v.link_faces:
            f.normal_update()
            f.material_index = 1
            f.smooth = abs(f.normal.z) < 0.7

    # 8 Tapered Sculpted Gothic Buttress Ribs radiating down the pedestal tiers (zero boxy edges!)
    for k in range(8):
        ang = math.radians(k * 45.0 + 22.5)
        rm = Matrix.Translation((cx, cy, pit_z)) @ Matrix.Rotation(ang, 4, "Z")
        pts_2d = [(1.10, 1.40), (1.42, 1.36), (2.05, 0.88), (2.68, 0.32), (2.68, 0.0), (1.10, 0.0)]
        vf = [bm.verts.new(rm @ Vector((px, -0.09, pz))) for px, pz in pts_2d]
        vb = [bm.verts.new(rm @ Vector((px,  0.09, pz))) for px, pz in pts_2d]
        mi_fin = 1 if (k % 2 == 0) else 0
        f_front = bm.faces.new(vf); f_front.material_index = mi_fin
        f_back  = bm.faces.new(list(reversed(vb))); f_back.material_index = mi_fin
        for i_e in range(len(pts_2d)):
            in_e = (i_e + 1) % len(pts_2d)
            fs = bm.faces.new((vf[i_e], vb[i_e], vb[in_e], vf[in_e]))
            fs.material_index = mi_fin

    # 3) Articulated Cathedral Meridian Cradle Semi-Arcs (exact 180-deg arcs terminating in Gimbal Trunnions at the Horizontal Horizon Ring!)
    sweep_ring_band(bm, uv_lay, orb_center, radius=3.28, width=0.26, thick=0.14,
                    rot_euler=(math.radians(90.0), 0.0, math.radians(0.0)),
                    mat_gold=1, mat_sapphire=2, n_seg=64, n_gems=6, arc_deg=180.0, start_deg=-180.0)
    sweep_ring_band(bm, uv_lay, orb_center, radius=3.28, width=0.22, thick=0.12,
                    rot_euler=(math.radians(90.0), 0.0, math.radians(90.0)),
                    mat_gold=1, mat_sapphire=2, n_seg=64, n_gems=6, arc_deg=180.0, start_deg=-180.0)

    # 4) TWO Monumental Outer Engraved-Gold Ecliptic Armillary Rings framing the GodSpace Sphere (Ø6.66m & Ø7.56m!)
    # Ring 1: True Level Horizontal Equatorial Horizon Ring locked directly onto the 4 Gimbal Trunnions!
    sweep_ring_band(bm, uv_lay, orb_center, radius=3.33, width=0.26, thick=0.10,
                    rot_euler=(0.0, 0.0, 0.0),
                    mat_gold=1, mat_sapphire=2, n_seg=96, n_gems=12, arc_deg=360.0)
    # Ring 2: Dramatic Counter-Tilted Outer Celestial Ecliptic Band (Ø 7.56m, width 0.22m, 8 deep sapphires!)
    sweep_ring_band(bm, uv_lay, orb_center, radius=3.78, width=0.22, thick=0.09,
                    rot_euler=(math.radians(52.0), math.radians(22.0), math.radians(-18.0)),
                    mat_gold=1, mat_sapphire=2, n_seg=96, n_gems=8, arc_deg=360.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in (m_marble, m_gold, m_sapphire):
        me.materials.append(m)
    return bpy.data.objects.new("SM_PM_Astrolabe_PedestalAndCradle", me)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(IN_BLEND))
    scene = bpy.context.scene

    # Ensure GPU OptiX active
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dev_type
                cp.get_devices()
                gpus = [d for d in cp.devices if d.type == dev_type]
                if gpus:
                    for d in cp.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    break
            except Exception:
                pass

    # Create dedicated refined astrolabe collection
    c_astro = bpy.data.collections.new("07_CENTRAL_ASTROLABE_GODSPACE_REFINED")
    scene.collection.children.link(c_astro)

    # Build upgraded PBR materials using genuine GodSpace V4 textures!
    m_star = build_refined_starfield_material()
    m_gold = build_engraved_gold_material()
    m_sapp = build_sapphire_material()
    m_marble = bpy.data.materials.get("MI_PM_V32_Floor_Marble") or m_gold

    # Append all 35 authored mesh objects from GodSpaceCore_Starfield_V4_Editable.blend (non-destructive!)
    with bpy.data.libraries.load(str(GODSPACE_BLEND), link=False) as (data_from, data_to):
        data_to.objects = [n for n in data_from.objects if n not in ("Cool edge", "Warm key", "Low-angle game-distance camera")]

    # CRITICAL FIX: All 35 GodSpace V4 meshes were authored around ORIG_CENTER=(0.0, 28.6, 5.0)!
    # Recenter every mesh's vertices cleanly around local (0,0,0) before parenting to ROOT_CentralAstrolabe_GodSpace!
    orig_godspace_center = Vector((0.0, 28.6, 5.0))
    orb_center = Vector((0.0, 32.0, 4.45))
    orb_scale = 1.28  # 3.0m -> 3.84m cosmic sphere, inner engraved rings -> Ø5.58m / Ø5.93m!

    parent_empty = bpy.data.objects.new("ROOT_CentralAstrolabe_GodSpace", None)
    parent_empty.location = orb_center
    parent_empty.rotation_euler = Euler((0.0, 0.0, math.radians(22.0)), "XYZ")
    parent_empty.scale = Vector((orb_scale, orb_scale, orb_scale))
    c_astro.objects.link(parent_empty)

    appended_meshes = []
    for obj in data_to.objects:
        if obj is None or obj.type != "MESH":
            continue
        c_astro.objects.link(obj)
        appended_meshes.append(obj)

    # CRITICAL: Update depsgraph AFTER linking so obj.matrix_world reflects true authored locations!
    bpy.context.view_layer.update()

    for obj in appended_meshes:
        mw = obj.matrix_world.copy()
        shift = Matrix.Translation(-orig_godspace_center) @ mw
        obj.data.transform(shift)
        obj.matrix_world = Matrix.Identity(4)
        obj.location = Vector((0.0, 0.0, 0.0))
        obj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        obj.scale = Vector((1.0, 1.0, 1.0))
        obj.parent = parent_empty
        # Remap materials cleanly to our refined Cycles shaders using the exact V4 textures!
        for i, slot in enumerate(obj.data.materials):
            if slot is None:
                continue
            nm = slot.name.lower()
            if "starfield" in nm:
                obj.data.materials[i] = m_star
            elif "gold" in nm:
                obj.data.materials[i] = m_gold
            elif "sapphire" in nm:
                obj.data.materials[i] = m_sapp

    bpy.context.view_layer.update()
    core_sphere = bpy.data.objects.get("Core_StarfieldSphere_3m")
    if core_sphere:
        c_w = sum((core_sphere.matrix_world @ Vector(c) for c in core_sphere.bound_box), Vector()) / 8.0
        print(f"[ASTROLABE] Verified Core_StarfieldSphere_3m World Center = ({c_w.x:.2f}, {c_w.y:.2f}, {c_w.z:.2f}), Dim = ({core_sphere.dimensions.x:.2f}, {core_sphere.dimensions.y:.2f}, {core_sphere.dimensions.z:.2f})", flush=True)
        assert (c_w - orb_center).length < 0.05, f"Sphere off-center: {c_w} vs {orb_center}"

    print(f"[ASTROLABE] Appended {len(appended_meshes)} genuine GodSpace V4 mesh parts into Sanctum!", flush=True)

    # Add sculpted cathedral marble/gold pedestal cradle + 2 outer engraved armillary rings
    cradle_obj = build_astrolabe_cradle_and_rings(orb_center, pit_z=-0.60, m_marble=m_marble, m_gold=m_gold, m_sapphire=m_sapp)
    c_astro.objects.link(cradle_obj)

    # Add a soft sapphire-indigo bounce glow light strictly inside the astrolabe pit (non-shadow) for dramatic reflections!
    l_fill = bpy.data.objects.get("Fill_AstrolabePit")
    if l_fill and l_fill.type == "LIGHT":
        l_fill.location = Vector((0.0, 32.0, 4.45))
        l_fill.data.energy = 4200
        l_fill.data.color = (0.36, 0.66, 1.0)
        l_fill.data.shadow_soft_size = 2.0

    # Save master blend with refined GodSpace astrolabe!
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[ASTROLABE] Saved Master Blend -> {OUT_BLEND}", flush=True)

    # Export standalone SM_PM_CentralAstrolabe_Refined.fbx (centered at world pit origin (0, 32, 0) -> offset to (0,0,0) on export!)
    bpy.ops.object.select_all(action="DESELECT")
    # Temporarily move astrolabe to origin for clean standalone FBX export, then restore!
    old_p_loc = parent_empty.location.copy()
    old_c_loc = cradle_obj.location.copy()
    parent_empty.location = Vector((0.0, 0.0, 4.45))
    cradle_obj.location = Vector((0.0, -32.0, 0.0))
    for o in [parent_empty, cradle_obj] + appended_meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = cradle_obj
    out_fbx = FBX_DIR / "SM_PM_CentralAstrolabe_Refined.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )
    print(f"[ASTROLABE] Exported standalone FBX -> {out_fbx.name} ({out_fbx.stat().st_size // 1024} KB)", flush=True)
    # Restore world position inside the Sanctum pit!
    parent_empty.location = old_p_loc
    cradle_obj.location = old_c_loc
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Render 3 High-Res Cycles OptiX Beauty Shots showcasing the Refined GodSpace Cosmic Astrolabe!
    scene.render.engine = "CYCLES"
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPTIX"
    except Exception:
        pass
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.018
    scene.cycles.use_light_tree = False
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.cycles.samples = 96

    cam_obj = scene.camera
    if cam_obj is None or cam_obj.type != "CAMERA":
        cam_data = bpy.data.cameras.new("Cam_Astrolabe_QA")
        cam_data.clip_start = 0.1
        cam_data.clip_end = 300.0
        cam_data.sensor_width = 36.0
        cam_obj = bpy.data.objects.new("Cam_Astrolabe_QA", cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj
    else:
        cam_data = cam_obj.data
        cam_data.clip_end = 300.0

    shots = [
        ("QA36_01_Entry_GrandVista_Astrolabe",   (0.0,  1.2, 4.65), (0.0, 34.0, 6.2), 22.0),
        ("QA36_02_Astrolabe_Hero_Closeup",       (-6.2, 22.6, 2.55), (0.0, 32.0, 4.10), 32.0),
        ("QA36_03_2F_Balcony_Astrolabe_View",    (-9.8, 25.2, 8.10), (1.5, 34.0, 4.20), 24.0),
    ]
    for sname, loc, tgt, lens in shots:
        cam_obj.location = Vector(loc)
        cam_data.lens = lens
        cam_obj.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        out_png = REV_DIR / f"{sname}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        shutil.copy2(out_png, ART_DIR / f"{sname}.png")
        print(f"[ASTROLABE] Rendered {sname} -> {out_png}", flush=True)

    print("ASTROLABE_REFINED_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
