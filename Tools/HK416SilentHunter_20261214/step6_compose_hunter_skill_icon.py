"""HK416 Silent Hunter G-key skill icon ("猎手") V2 AAA generator & Cold Steel HUD preview composer.

Usage:
  1. Render 3D Cycles hero emblem (Blender 5.1):
     "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --factory-startup --python-exit-code 1 --python D:/FPS3D/FPSGAME/Tools/HK416SilentHunter_20261214/step6_compose_hunter_skill_icon.py -- --render
  2. Composite into exact Cold Steel brushed-silver bezel + render HUD QA sheet (Python):
     python D:/FPS3D/FPSGAME/Tools/HK416SilentHunter_20261214/step6_compose_hunter_skill_icon.py --compose
"""

import math
import sys
from pathlib import Path

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HK416SilentHunter_20261214")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HK416SilentHunter_20261214")
SKILLS_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Skills")

REF_RUNE_ICON = SKILLS_DIR / "rune_orb_blades_cold_steel.png"
OUT_SKILL_ICON = SKILLS_DIR / "silent_hunter_stealth_cold_steel.png"
RAW_EMBLEM = PROD_DIR / "HunterSkillIcon_CyclesRaw.png"
RAW_EMISSIVE = PROD_DIR / "HunterSkillIcon_EmissivePass.png"
OUT_REVIEW = REV_DIR / "Sheet7_HunterSkill_Icon_And_HUD_Preview.png"


def run_blender_render():
    import bpy
    import bmesh
    from mathutils import Euler, Vector

    PROD_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 10
    scene.cycles.transmission_bounces = 8
    scene.cycles.glossy_bounces = 4
    scene.render.resolution_x = 1254
    scene.render.resolution_y = 1254
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    # Use Standard transform so saturated molten-orange & electric-cyan stay vivid jewel-like (not washed to white!)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.0

    # Deep dark studio environment for crisp dark-DLC metallic edge catchlights
    world = bpy.data.worlds.new("IconWorld")
    scene.world = world
    world.use_nodes = True
    wn = world.node_tree.nodes
    wl = world.node_tree.links
    wn.clear()
    w_bg = wn.new("ShaderNodeBackground")
    w_bg.inputs["Color"].default_value = (0.008, 0.011, 0.016, 1.0)
    w_bg.inputs["Strength"].default_value = 0.35
    w_out = wn.new("ShaderNodeOutputWorld")
    wl.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # ---------------- Materials ----------------
    def make_dlc_armor(name, base=(0.022, 0.025, 0.032, 1.0), rough=0.24, metal=0.88, coat=0.75):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = base
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.10
        tc = nt.nodes.new("ShaderNodeTexCoord")
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "F1"
        vor.inputs["Scale"].default_value = 34.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.20
        ramp.color_ramp.elements[0].color = (base[0] * 0.65, base[1] * 0.65, base[2] * 0.72, 1.0)
        ramp.color_ramp.elements[1].position = 0.85
        ramp.color_ramp.elements[1].color = (base[0] * 1.65, base[1] * 1.70, base[2] * 1.85, 1.0)
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
        nt.links.new(vor.outputs["Color"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        return m

    def make_void_shadow(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.004, 0.005, 0.008, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.10
        bsdf.inputs["Roughness"].default_value = 0.85
        return m

    def make_trim_silver(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.20, 0.24, 0.30, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.96
        bsdf.inputs["Roughness"].default_value = 0.22
        return m

    def make_emissive(name, color, strength):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*color, 1.0)
        em.inputs["Strength"].default_value = strength
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return m

    def make_mimic_crystal(name, base_col=(0.04, 0.42, 0.85), rim_col=(0.10, 0.78, 1.0), opacity=0.46, rim_strength=2.6):
        """Jewel-like electric-cyan Mimic Crystal optical refraction shader (matching Rune Blades richness)."""
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")

        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        transp.inputs["Color"].default_value = (0.65, 0.92, 1.0, 1.0)

        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (*base_col, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.18
        bsdf.inputs["Roughness"].default_value = 0.07
        bsdf.inputs["IOR"].default_value = 1.48
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.82
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.9
            bsdf.inputs["Coat Roughness"].default_value = 0.05

        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.42

        em_rim = nt.nodes.new("ShaderNodeEmission")
        em_rim.inputs["Color"].default_value = (*rim_col, 1.0)
        em_rim.inputs["Strength"].default_value = rim_strength

        mix_rim = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lw.outputs["Fresnel"], mix_rim.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix_rim.inputs[1])
        nt.links.new(em_rim.outputs["Emission"], mix_rim.inputs[2])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.04
        ramp.color_ramp.elements[0].color = (opacity * 0.55, opacity * 0.55, opacity * 0.55, 1.0)
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (0.95, 0.95, 0.95, 1.0)

        mix_a = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], mix_a.inputs["Fac"])
        nt.links.new(transp.outputs["BSDF"], mix_a.inputs[1])
        nt.links.new(mix_rim.outputs["Shader"], mix_a.inputs[2])
        nt.links.new(mix_a.outputs["Shader"], out.inputs["Surface"])
        return m

    def make_gradient_ring_mat(name, strength=2.6):
        """Vivid saturated dual-tone energy ring: Blazing Molten Orange (-X) -> Electric Mimic Cyan (+X)."""
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = -0.78
        mr.inputs["From Max"].default_value = 0.78
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.08
        ramp.color_ramp.elements[0].color = (1.0, 0.24, 0.01, 1.0)
        e_mid = ramp.color_ramp.elements.new(0.40)
        e_mid.color = (1.0, 0.44, 0.04, 1.0)
        e_tr = ramp.color_ramp.elements.new(0.62)
        e_tr.color = (0.12, 0.72, 1.0, 1.0)
        ramp.color_ramp.elements[3].position = 0.90
        ramp.color_ramp.elements[3].color = (0.04, 0.54, 1.0, 1.0)
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = strength
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["X"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return m

    mat_dlc = make_dlc_armor("Mat_DLC_Armor", base=(0.024, 0.027, 0.035, 1.0), rough=0.22, metal=0.90, coat=0.80)
    mat_dlc_mask = make_dlc_armor("Mat_DLC_Mask", base=(0.016, 0.018, 0.024, 1.0), rough=0.28, metal=0.82, coat=0.60)
    mat_void = make_void_shadow("Mat_VoidShadow")
    mat_trim = make_trim_silver("Mat_TrimSilver")
    mat_orange_eye = make_emissive("Mat_OrangeEye", (1.0, 0.36, 0.02), 3.4)
    mat_orange_slash = make_emissive("Mat_OrangeSlash", (1.0, 0.24, 0.01), 2.8)
    mat_cyan_eye = make_emissive("Mat_CyanEye", (0.08, 0.78, 1.0), 3.4)
    mat_cyan_spark = make_emissive("Mat_CyanSpark", (0.12, 0.76, 1.0), 2.8)
    mat_crystal = make_mimic_crystal("Mat_MimicCrystal", (0.03, 0.36, 0.78), (0.12, 0.80, 1.0), opacity=0.48, rim_strength=2.4)
    mat_crystal_ghost = make_mimic_crystal("Mat_MimicCrystalGhost", (0.04, 0.44, 0.88), (0.16, 0.86, 1.0), opacity=0.30, rim_strength=3.1)
    mat_ring = make_gradient_ring_mat("Mat_DualRing", strength=2.6)
    mat_ring_core = make_gradient_ring_mat("Mat_DualRingCore", strength=4.2)

    # ---------------- Geometry Builders ----------------
    def make_faceted_plate(name, pts_2d, y_front, y_back, mat, bevel_w=0.010, rot=(0, 0, 0), loc=(0, 0, 0)):
        bm = bmesh.new()
        n = len(pts_2d)
        back_vs = [bm.verts.new((x, y_back, z)) for (x, z) in pts_2d]
        front_vs = [bm.verts.new((x, y_front, z)) for (x, z) in pts_2d]
        bm.faces.new(back_vs[::-1])
        bm.faces.new(front_vs)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([back_vs[i], back_vs[j], front_vs[j], front_vs[i]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel_w > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.location = loc
        obj.rotation_euler = Euler(rot, "XYZ")
        obj.data.materials.append(mat)
        scene.collection.objects.link(obj)
        return obj

    def make_sculpted_prism(name, verts, faces, mat, bevel_w=0.010):
        bm = bmesh.new()
        vs = [bm.verts.new(v) for v in verts]
        for f in faces:
            try:
                bm.faces.new([vs[i] for i in f])
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel_w > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.data.materials.append(mat)
        scene.collection.objects.link(obj)
        return obj

    # 1. Sleek Segmented Tactical Hunter Optic Arcs (delicate dark metallic brackets framing the silhouette)
    def add_reticle_arc(name, r, ang_start_deg, ang_end_deg, mat, y_pos=0.34, thick=0.011, z_off=0.14):
        bm = bmesh.new()
        segs = 28
        for i in range(segs):
            a0 = math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * (i / segs))
            a1 = math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * ((i + 1) / segs))
            v0 = bm.verts.new(((r - thick) * math.cos(a0), y_pos, z_off + (r - thick) * math.sin(a0)))
            v1 = bm.verts.new(((r + thick) * math.cos(a0), y_pos, z_off + (r + thick) * math.sin(a0)))
            v2 = bm.verts.new(((r + thick) * math.cos(a1), y_pos, z_off + (r + thick) * math.sin(a1)))
            v3 = bm.verts.new(((r - thick) * math.cos(a1), y_pos, z_off + (r - thick) * math.sin(a1)))
            bm.faces.new([v0, v1, v2, v3])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.data.materials.append(mat)
        scene.collection.objects.link(obj)

    # Four subtle segmented stealth optic arcs with clean gaps at cardinal axes
    add_reticle_arc("OpticArc_TL", 0.86, 102, 168, mat_trim)
    add_reticle_arc("OpticArc_BL", 0.86, 192, 238, mat_trim)
    add_reticle_arc("OpticArc_TR", 0.86, 14, 78, mat_crystal_ghost)
    add_reticle_arc("OpticArc_BR", 0.86, 302, 346, mat_crystal_ghost)

    # 2. Deep Jet-Black Shadow Cowl Cavity (gives razor-sharp contrast behind piercing glowing eyes!)
    make_faceted_plate(
        "Cowl_DeepVoid",
        [(-0.38, 0.56), (0.0, 0.78), (0.38, 0.56), (0.42, 0.04), (0.30, -0.36), (0.0, -0.48), (-0.30, -0.36), (-0.42, 0.04)],
        y_front=0.04, y_back=0.26, mat=mat_void, bevel_w=0.008
    )

    # 3. LEFT HALF — Sleek, Razor-Sharp Diamond-Faceted Stealth Assassin Hood & Tactical Collar
    left_cowl_v = [
        ( 0.00, -0.22,  0.90),  # 0 sharp pointed hood apex
        (-0.30, -0.10,  0.66),  # 1 upper-left stealth ridge
        (-0.54,  0.04,  0.22),  # 2 mid-left outer cheek wing
        (-0.62,  0.08, -0.32),  # 3 swept shoulder outer tip
        (-0.42, -0.06, -0.54),  # 4 shoulder lower fold
        (-0.18, -0.14, -0.46),  # 5 collar front join
        (-0.32, -0.18,  0.02),  # 6 inner hood cheek rim
        (-0.26, -0.22,  0.34),  # 7 inner brow overhang
        ( 0.00, -0.26,  0.44),  # 8 sharp center brow beak
        # Back vertices (+0.26 Y)
        ( 0.00,  0.18,  0.88),  # 9
        (-0.32,  0.20,  0.64),  # 10
        (-0.56,  0.24,  0.20),  # 11
        (-0.64,  0.26, -0.34),  # 12
        (-0.44,  0.20, -0.54),  # 13
        (-0.18,  0.16, -0.46),  # 14
        (-0.30,  0.10,  0.02),  # 15
        (-0.24,  0.08,  0.34),  # 16
        ( 0.00,  0.08,  0.44),  # 17
    ]
    left_cowl_f = [
        (0, 1, 7, 8), (1, 2, 6, 7), (2, 3, 4, 6), (4, 5, 6),
        (9, 17, 16, 10), (10, 16, 15, 11), (11, 15, 13, 12), (13, 15, 14),
        (0, 9, 10, 1), (1, 10, 11, 2), (2, 11, 12, 3), (3, 12, 13, 4), (4, 13, 14, 5),
        (0, 8, 17, 9), (8, 7, 16, 17), (7, 6, 15, 16), (6, 5, 14, 15),
    ]
    make_sculpted_prism("Hood_DLC_Left", left_cowl_v, left_cowl_f, mat_dlc, bevel_w=0.011)

    # Left Angular Tactical Stealth Half-Mask (crisp nose ridge + beveled cheek armor)
    left_mask_v = [
        ( 0.00, -0.28,  0.12),  # 0 sharp nose bridge peak
        (-0.25, -0.17,  0.05),  # 1 cheek top
        (-0.29, -0.10, -0.18),  # 2 jaw corner
        (-0.15, -0.18, -0.42),  # 3 chin left
        ( 0.00, -0.26, -0.50),  # 4 sharp chin point
        ( 0.00,  0.05,  0.12),  # 5
        (-0.25,  0.06,  0.05),  # 6
        (-0.29,  0.08, -0.18),  # 7
        (-0.15,  0.06, -0.42),  # 8
        ( 0.00,  0.05, -0.50),  # 9
    ]
    left_mask_f = [
        (0, 1, 2, 3, 4), (5, 9, 8, 7, 6),
        (0, 5, 6, 1), (1, 6, 7, 2), (2, 7, 8, 3), (3, 8, 9, 4), (4, 9, 5, 0)
    ]
    make_sculpted_prism("Mask_DLC_Left", left_mask_v, left_mask_f, mat_dlc_mask, bevel_w=0.010)

    # 4. SIGNATURE BLAZING MOLTEN-ORANGE PLASMA SLASHES (Sharp, Thin, Fiery HK416 Silent Hunter Ribbons!)
    # Left piercing predator eye slash (sharp tapered wing!)
    make_faceted_plate(
        "Eye_Orange_Left",
        [(-0.27, 0.255), (-0.055, 0.165), (-0.075, 0.130), (-0.285, 0.210)],
        y_front=-0.24, y_back=-0.12, mat=mat_orange_eye, bevel_w=0.003
    )
    # Upper-left razor-thin diagonal hood light-ribbon
    make_faceted_plate(
        "Ribbon_Orange_Hood",
        [(-0.41, 0.44), (-0.11, 0.67), (-0.095, 0.642), (-0.39, 0.412)],
        y_front=-0.20, y_back=-0.06, mat=mat_orange_slash, bevel_w=0.0025
    )
    # Mid-left armor crease vent
    make_faceted_plate(
        "Ribbon_Orange_Cheek",
        [(-0.46, 0.08), (-0.35, -0.14), (-0.33, -0.128), (-0.438, 0.092)],
        y_front=-0.16, y_back=-0.04, mat=mat_orange_slash, bevel_w=0.0025
    )
    # Lower-left swept shoulder light-slash
    make_faceted_plate(
        "Ribbon_Orange_Shoulder",
        [(-0.54, -0.34), (-0.31, -0.45), (-0.295, -0.476), (-0.555, -0.365)],
        y_front=-0.15, y_back=-0.04, mat=mat_orange_slash, bevel_w=0.0025
    )
    # Fine respirator jaw vent orange accent
    make_faceted_plate(
        "Ribbon_Orange_Jaw",
        [(-0.21, -0.22), (-0.07, -0.33), (-0.062, -0.352), (-0.222, -0.242)],
        y_front=-0.25, y_back=-0.12, mat=mat_orange_slash, bevel_w=0.002
    )

    # 5. RIGHT HALF — Sleek Jewel-Like Electric-Cyan Mimic Crystal Optical Camouflage + Swept Crystal Shards!
    right_cowl_v = [(-x + 0.012, y, z) for (x, y, z) in left_cowl_v]
    right_cowl_f = [tuple(reversed(f)) for f in left_cowl_f]
    make_sculpted_prism("Hood_Crystal_Right", right_cowl_v, right_cowl_f, mat_crystal, bevel_w=0.011)

    right_mask_v = [(-x + 0.012, y, z) for (x, y, z) in left_mask_v]
    right_mask_f = [tuple(reversed(f)) for f in left_mask_f]
    make_sculpted_prism("Mask_Crystal_Right", right_mask_v, right_mask_f, mat_crystal_ghost, bevel_w=0.010)

    # Right piercing electric-cyan Mimic Crystal optic eye-slash!
    make_faceted_plate(
        "Eye_Cyan_Right",
        [(0.055, 0.165), (0.27, 0.255), (0.285, 0.210), (0.075, 0.130)],
        y_front=-0.24, y_back=-0.12, mat=mat_cyan_eye, bevel_w=0.003
    )

    # Razor-sharp diamond-cut optical-camo crystal splinters gracefully trailing off right/up-right!
    def make_sharp_shard(name, loc, length, width, depth, rot_deg, mat):
        bm = bmesh.new()
        v_top = bm.verts.new((0, 0, length * 0.62))
        v_bot = bm.verts.new((0, 0, -length * 0.38))
        ring = [
            bm.verts.new((width, 0, 0)),
            bm.verts.new((0, depth, 0.04 * length)),
            bm.verts.new((-width, 0, 0)),
            bm.verts.new((0, -depth, 0.04 * length)),
        ]
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new([v_top, ring[i], ring[j]])
            bm.faces.new([v_bot, ring[j], ring[i]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.location = loc
        obj.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        obj.data.materials.append(mat)
        scene.collection.objects.link(obj)

    shards = [
        ((0.52, -0.05,  0.64), 0.26, 0.052, 0.032, (8, 12, -32), mat_crystal),
        ((0.68, -0.02,  0.46), 0.22, 0.042, 0.026, (-10, 18, -46), mat_crystal_ghost),
        ((0.76,  0.02,  0.22), 0.24, 0.044, 0.026, (12, -10, -24), mat_crystal),
        ((0.70, -0.04, -0.06), 0.20, 0.040, 0.024, (6, 20, -54), mat_crystal_ghost),
        ((0.78,  0.04, -0.26), 0.16, 0.032, 0.020, (-12, 10, -38), mat_crystal_ghost),
        ((0.38, -0.08,  0.80), 0.16, 0.032, 0.020, (14, -16, -22), mat_crystal_ghost),
        ((0.86,  0.00,  0.54), 0.12, 0.022, 0.014, (5, 10, -48), mat_cyan_spark),
        ((0.89,  0.02,  0.08), 0.10, 0.018, 0.012, (-8, 12, -36), mat_cyan_spark),
    ]
    for i, (loc, l, w, d, rot, m) in enumerate(shards):
        make_sharp_shard(f"StealthCrystalShard_{i}", loc, l, w, d, rot, m)

    # 6. SIGNATURE BOTTOM LUMINOUS ELLIPTICAL STEALTH RING (Vibrant Molten Orange -> Electric Cyan!)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.86, minor_radius=0.019, major_segments=96, minor_segments=16,
        location=(0.0, 0.04, -0.62), rotation=(math.radians(15), 0, 0)
    )
    ring_main = bpy.context.active_object
    ring_main.name = "Stealth_Halo_Ring"
    ring_main.scale = (1.0, 0.30, 1.0)
    ring_main.data.materials.append(mat_ring_core)

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.96, minor_radius=0.008, major_segments=96, minor_segments=12,
        location=(0.0, 0.08, -0.65), rotation=(math.radians(16), 0, 0)
    )
    ring_sub = bpy.context.active_object
    ring_sub.name = "Stealth_Halo_Ring_Sub"
    ring_sub.scale = (1.0, 0.28, 1.0)
    ring_sub.data.materials.append(mat_ring)

    # Crisp glowing floating energy embers (fiery orange left, icy cyan right)
    sparks = [
        ((-0.74, -0.12, -0.36), 0.022, mat_orange_eye),
        ((-0.66, -0.14,  0.34), 0.018, mat_orange_slash),
        ((-0.80, -0.06, -0.04), 0.014, mat_orange_slash),
        ((-0.44, -0.16, -0.74), 0.016, mat_orange_eye),
        (( 0.64, -0.14, -0.58), 0.022, mat_cyan_eye),
        (( 0.56, -0.12,  0.76), 0.016, mat_cyan_spark),
        (( 0.78, -0.10, -0.34), 0.016, mat_cyan_spark),
        (( 0.34, -0.16, -0.76), 0.015, mat_cyan_eye),
    ]
    for i, (loc, rad, mat) in enumerate(sparks):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rad, segments=12, ring_count=8, location=loc)
        sp = bpy.context.active_object
        sp.name = f"EnergySpark_{i}"
        sp.data.materials.append(mat)

    # ---------------- Dramatic High-Contrast Studio Lighting ----------------
    def add_area_light(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        scene.collection.objects.link(lo)

    # Tight top-center silver rim key (sculpts the sharp hood bevels without washing out the dark DLC plates!)
    add_area_light("Key_TopRim", (-0.8, -1.6, 2.8), (32, 0, -18), 115.0, 1.4, (0.86, 0.92, 1.0))
    # Focused molten-orange back-rim light on left armor bevel edges (keeps forged-carbon faces dark so slashes POP!)
    add_area_light("Rim_OrangeLeft", (-2.6, 0.65, 0.15), (86, 0, -108), 72.0, 1.1, (1.0, 0.26, 0.01))
    # Electric Mimic-Crystal cyan rim light on right crystal wing (balanced to preserve dark crystal interior facets)
    add_area_light("Rim_CyanRight", (2.6, 0.35, 0.5), (80, 0, 96), 145.0, 1.5, (0.08, 0.78, 1.0))
    # Subtle low-energy front specular fill
    add_area_light("Fill_Front", (-0.3, -3.5, -0.4), (96, 0, -6), 28.0, 2.4, (0.65, 0.78, 0.95))

    # ---------------- Orthographic Camera ----------------
    cam_data = bpy.data.cameras.new("IconCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.46
    cam_obj = bpy.data.objects.new("IconCam", cam_data)
    cam_obj.location = (0.0, -4.0, 0.08)
    cam_obj.rotation_euler = Euler((math.radians(90), 0.0, 0.0), "XYZ")
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    scene.render.filepath = str(RAW_EMBLEM)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_HUNTER_ICON_RAW: {RAW_EMBLEM}")


def run_compose():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    assert REF_RUNE_ICON.exists(), f"Missing reference icon: {REF_RUNE_ICON}"
    assert RAW_EMBLEM.exists(), f"Missing Cycles render: {RAW_EMBLEM}"

    REV_DIR.mkdir(parents=True, exist_ok=True)

    ref = Image.open(REF_RUNE_ICON).convert("RGBA")
    W, H = ref.size
    ref_np = np.array(ref, dtype=np.float32)

    # 1. Exact rounded-square inner mask preserving 100% of the brushed satin-silver Cold Steel bezel
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = (W - 1) * 0.5, (H - 1) * 0.5
    inner_half = (W * 0.5) - 96.0
    inner_r = 142.0
    qx = np.abs(xx - cx) - (inner_half - inner_r)
    qy = np.abs(yy - cy) - (inner_half - inner_r)
    sdf_inner = np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2) + np.minimum(np.maximum(qx, qy), 0.0) - inner_r
    art_mask = np.clip((-sdf_inner + 1.5) / 4.5, 0.0, 1.0)

    # 2. Rich obsidian forged-carbon background matching rune_orb_blades_cold_steel.png depth
    dist_norm = np.sqrt(((xx - cx) / (W * 0.44)) ** 2 + ((yy - cy) / (H * 0.44)) ** 2)
    rng = np.random.default_rng(416)
    coarse = rng.normal(0.0, 1.0, (H // 8, W // 8)).astype(np.float32)
    coarse_im = Image.fromarray(np.clip((coarse * 32 + 128), 0, 255).astype(np.uint8)).resize((W, H), Image.Resampling.BILINEAR)
    weave = (np.array(coarse_im, dtype=np.float32) - 128.0) / 128.0
    diag_grain = 0.5 * np.sin((xx + yy) * 0.15) + 0.5 * np.sin((xx - yy) * 0.15)
    carbon = weave * 4.0 + diag_grain * 1.4

    bg_r = np.clip(22.0 - dist_norm * 12.0 + carbon, 5.0, 38.0)
    bg_g = np.clip(23.0 - dist_norm * 13.0 + carbon, 5.0, 40.0)
    bg_b = np.clip(26.0 - dist_norm * 14.0 + carbon * 1.1, 6.0, 46.0)

    # Saturated warm-orange left aura + electric-cyan right aura + bottom dual-tone ring aura
    glow_left = np.exp(-(((xx - (cx - 175)) / 270.0) ** 2 + ((yy - (cy + 15)) / 300.0) ** 2))
    glow_right = np.exp(-(((xx - (cx + 195)) / 300.0) ** 2 + ((yy - (cy - 10)) / 315.0) ** 2))
    glow_ring = np.exp(-(((xx - cx) / 420.0) ** 2 + ((yy - (cy + 295)) / 120.0) ** 2))
    side_l = np.clip((cx + 80 - xx) / 360.0, 0.0, 1.0)
    side_r = np.clip((xx - (cx - 80)) / 360.0, 0.0, 1.0)

    bg_r = np.clip(bg_r + glow_left * 78.0 + glow_ring * 64.0 * side_l, 0, 255)
    bg_g = np.clip(bg_g + glow_left * 24.0 + glow_right * 38.0 + glow_ring * (20.0 * side_l + 38.0 * side_r), 0, 255)
    bg_b = np.clip(bg_b + glow_right * 84.0 + glow_ring * 72.0 * side_r, 0, 255)

    inner_shadow = np.clip(1.0 - np.exp(sdf_inner / 26.0) * 0.68, 0.32, 1.0)
    bg_rgb = np.stack([bg_r, bg_g, bg_b], axis=-1) * inner_shadow[..., None]

    # 3. Composite 3D Cycles emblem + chromatic saturated bloom (keeps molten orange & electric cyan rich!)
    emb = Image.open(RAW_EMBLEM).convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
    emb_np = np.array(emb, dtype=np.float32)
    emb_a = emb_np[..., 3:4] / 255.0
    emb_rgb = emb_np[..., :3]

    # Separate fiery-orange emission mask & electric-cyan emission mask for pure saturated bloom halos!
    orange_score = np.clip((emb_rgb[..., 0] - emb_rgb[..., 2] - 55.0) / 140.0, 0.0, 1.0) * emb_a[..., 0]
    cyan_score = np.clip((emb_rgb[..., 2] - emb_rgb[..., 0] - 45.0) / 140.0, 0.0, 1.0) * emb_a[..., 0]

    orange_src = np.stack([orange_score * 255.0, orange_score * 96.0, orange_score * 8.0], axis=-1)
    cyan_src = np.stack([cyan_score * 16.0, cyan_score * 178.0, cyan_score * 255.0], axis=-1)

    o_im = Image.fromarray(np.clip(orange_src, 0, 255).astype(np.uint8), "RGB")
    c_im = Image.fromarray(np.clip(cyan_src, 0, 255).astype(np.uint8), "RGB")

    bloom_o = (
        np.array(o_im.filter(ImageFilter.GaussianBlur(radius=10)), dtype=np.float32) * 0.62
        + np.array(o_im.filter(ImageFilter.GaussianBlur(radius=30)), dtype=np.float32) * 0.55
    )
    bloom_c = (
        np.array(c_im.filter(ImageFilter.GaussianBlur(radius=10)), dtype=np.float32) * 0.62
        + np.array(c_im.filter(ImageFilter.GaussianBlur(radius=30)), dtype=np.float32) * 0.55
    )

    inner_rgb = bg_rgb * (1.0 - emb_a) + emb_rgb * emb_a
    inner_rgb = np.clip(inner_rgb + bloom_o + bloom_c, 0.0, 255.0)

    # 4. Composite inside pixel-exact Cold Steel silver bezel
    out_rgb = ref_np[..., :3] * (1.0 - art_mask[..., None]) + inner_rgb * art_mask[..., None]
    out_a = ref_np[..., 3:4]
    out_rgba = np.concatenate([np.clip(out_rgb, 0, 255), out_a], axis=-1).astype(np.uint8)
    out_img = Image.fromarray(out_rgba, "RGBA")
    out_img.save(OUT_SKILL_ICON)
    print(f"WROTE_SKILL_ICON: {OUT_SKILL_ICON} ({out_img.size}, {out_img.mode})")

    # 5. Render Art Review & HUD Quickbar State Preview Sheet (Exact Cold Steel §4 & §10 Typography/Colors/Masks!)
    FONTS_DIR = Path(r"D:\FPS3D\FPSGAME\Content\UI\GunsmithWorkbench\Fonts")

    def load_font(size, bold=False):
        order = (
            [FONTS_DIR / "NotoSansSC-Bold.otf", FONTS_DIR / "NotoSansSC-SemiBold.ttf", FONTS_DIR / "NotoSansSC-Regular.otf"]
            if bold else
            [FONTS_DIR / "NotoSansSC-Regular.otf", FONTS_DIR / "NotoSansSC-SemiBold.ttf", FONTS_DIR / "NotoSansSC-Bold.otf"]
        )
        for fp in order:
            if fp.exists():
                return ImageFont.truetype(str(fp), size)
        return ImageFont.load_default()

    # Official Cold Steel sRGB tokens from ColdSteelUIStyle.h
    CS_SUCCESS = (104, 213, 173)      # #68D5AD
    CS_DANGER = (255, 129, 147)       # #FF8193
    CS_GOLD_LIGHT = (232, 211, 154)   # #E8D39A
    CS_TEXT_PRI = (232, 232, 232)     # #E8E8E8
    CS_TEXT_SEC = (183, 183, 183)     # #B7B7B7

    f_title = load_font(20, bold=True)
    f_sub = load_font(16, bold=True)
    f_body = load_font(14, bold=False)
    f_aux = load_font(12, bold=False)

    sheet_w, sheet_h = 1320, 760
    sheet = Image.new("RGB", (sheet_w, sheet_h), (20, 22, 27))
    dr = ImageDraw.Draw(sheet)
    dr.text((28, 18), "HK416 Silent Hunter — G 键技能图标与冷钢 §4/§10 规范 48×48 HUD 四态对照", fill=CS_GOLD_LIGHT, font=f_title)

    card_sz = 360
    for img_src, label, x0 in [
        (ref, "参照母版：rune_orb_blades_cold_steel.png (G · 环绕飞剑)", 40),
        (out_img, "正式产物：silent_hunter_stealth_cold_steel.png (G · 猎手)", 440),
    ]:
        dr.rounded_rectangle([x0, 64, x0 + card_sz, 64 + card_sz], radius=10, fill=(26, 28, 34), outline=(222, 222, 222, 50), width=1)
        rs = img_src.resize((card_sz - 28, card_sz - 28), Image.Resampling.LANCZOS)
        sheet.paste(rs, (x0 + 14, 64 + 14), rs)
        dr.text((x0 + 2, 64 + card_sz + 8), label, fill=CS_TEXT_PRI, font=f_aux)

    rx = 845
    dr.text((rx, 64), "HUD 固定 G 槽（Noto Sans SC 12px · 顶部 65% 黑遮罩）：", fill=CS_GOLD_LIGHT, font=f_sub)

    # Exact §10 states: Dim ONLY when Charges==0 (never double-dim during CD!); top-anchored 65% black mask!
    states = [
        ("1. 未充能（计数 0 红字，图标压暗）", "0", CS_DANGER, "", 0.0, True, False),
        ("2. 就绪可按 G（计数 3 绿字，图标全亮）", "3", CS_SUCCESS, "", 0.0, False, False),
        ("3. 隐身+5s 冷却（顶部 65% 遮罩 + 倒计时 + 金框）", "2", CS_SUCCESS, "3.4", 0.68, False, True),
        ("4. 隐身中（>5s 冷却已毕，2 字「隐身」+ 金框）", "2", CS_SUCCESS, "隐身", 0.0, False, True),
    ]

    def draw_hud_slot(base_img, x, y, sz, count_txt, count_col, state_txt, cd_frac, dim, gold_border):
        d = ImageDraw.Draw(base_img, "RGBA")
        scale = sz / 48.0
        rad = max(5, int(round(7 * scale)))
        d.rounded_rectangle([x, y, x + sz, y + sz], radius=rad, fill=(14, 16, 21, 214), outline=(222, 222, 222, 50), width=1)
        ic = out_img.resize((sz, sz), Image.Resampling.LANCZOS)
        if dim:
            arr = np.array(ic, dtype=np.float32)
            arr[..., :3] *= 0.55
            ic = Image.fromarray(arr.astype(np.uint8), "RGBA")
        base_img.paste(ic, (x, y), ic)
        # §10: Top-anchored 65% black CD mask (alpha 166), shrinking upward as CD completes!
        if cd_frac > 0.001:
            mh = int(round(sz * cd_frac))
            mask_layer = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
            md = ImageDraw.Draw(mask_layer)
            md.rounded_rectangle([0, 0, sz - 1, sz - 1], radius=rad, fill=(0, 0, 0, 166))
            if mh < sz:
                md.rectangle([0, mh, sz, sz], fill=(0, 0, 0, 0))
            base_img.paste(mask_layer, (x, y), mask_layer)
        # Center state text / CD number (12px Noto Sans SC: Bold for numeric CD, Regular for Chinese label)
        if state_txt:
            is_num = state_txt[0].isdigit()
            fs = load_font(int(round(12 * scale)), bold=is_num)
            sb = d.textbbox((0, 0), state_txt, font=fs)
            sw, sh = sb[2] - sb[0], sb[3] - sb[1]
            tx = x + (sz - sw) // 2 - sb[0]
            ty = y + (sz - sh) // 2 - sb[1]
            d.text((tx, ty + max(1, int(round(1 * scale)))), state_txt, fill=(0, 0, 0, 220), font=fs)
            d.text((tx, ty), state_txt, fill=(*CS_TEXT_PRI, 255), font=fs)
        # Count top-center (12px Bold Noto Sans SC, top padding 1px)
        fc = load_font(int(round(12 * scale)), bold=True)
        cb = d.textbbox((0, 0), count_txt, font=fc)
        cw = cb[2] - cb[0]
        cx_t = x + (sz - cw) // 2 - cb[0]
        cy_t = y + int(round(1 * scale)) - cb[1]
        d.text((cx_t, cy_t + max(1, int(round(1 * scale)))), count_txt, fill=(0, 0, 0, 220), font=fc)
        d.text((cx_t, cy_t), count_txt, fill=(*count_col, 255), font=fc)
        # Bottom-right keybind 'G' (12px Regular Noto Sans SC, right 4px, bottom 2px, HUDGoldLight)
        fk = load_font(int(round(12 * scale)), bold=False)
        kb = d.textbbox((0, 0), "G", font=fk)
        kw, kh = kb[2] - kb[0], kb[3] - kb[1]
        kx = x + sz - kw - int(round(4 * scale)) - kb[0]
        ky = y + sz - kh - int(round(2 * scale)) - kb[1]
        d.text((kx, ky + max(1, int(round(1 * scale)))), "G", fill=(0, 0, 0, 220), font=fk)
        d.text((kx, ky), "G", fill=(*CS_GOLD_LIGHT, 255), font=fk)
        # 1.5px Gold active highlight border (NativePaint Layer+1, matches ColdSteelQuickSlot.cpp:758)
        if gold_border:
            d.rounded_rectangle([x, y, x + sz - 1, y + sz - 1], radius=max(4, int(round(6 * scale))), outline=(*CS_GOLD_LIGHT, 255), width=max(2, int(round(1.5 * scale))))

    sy = 104
    for title_s, ctxt, ccol, stxt, cdf, dim, gld in states:
        dr.text((rx, sy), title_s, fill=CS_TEXT_PRI, font=f_aux)
        draw_hud_slot(sheet, rx, sy + 22, 96, ctxt, ccol, stxt, cdf, dim, gld)
        draw_hud_slot(sheet, rx + 116, sy + 46, 48, ctxt, ccol, stxt, cdf, dim, gld)
        dr.text((rx + 174, sy + 62), "← 48×48 实际物理尺寸", fill=CS_TEXT_SEC, font=f_aux)
        sy += 152

    bx, by = 40, 505
    dr.text((bx, by - 28), "1080p 快捷栏实寸排版（48×48px 槽 · 7px 圆角 · 8px 间距 · 12px Noto Sans SC）：", fill=CS_GOLD_LIGHT, font=f_sub)
    dr.rounded_rectangle([bx, by, bx + 448, by + 72], radius=10, fill=(20, 22, 27), outline=(222, 222, 222, 50), width=1)
    for idx, k in enumerate(["8", "9", "0"]):
        sx = bx + 12 + idx * 56
        dr.rounded_rectangle([sx, by + 12, sx + 48, by + 60], radius=7, fill=(14, 16, 21), outline=(222, 222, 222, 50), width=1)
        dr.text((sx + 36, by + 44), k, fill=CS_GOLD_LIGHT, font=load_font(12, bold=False))
    dr.line([(bx + 186, by + 20), (bx + 186, by + 52)], fill=(120, 126, 138), width=1)
    sx_f = bx + 198
    dr.rounded_rectangle([sx_f, by + 12, sx_f + 48, by + 60], radius=7, fill=(14, 16, 21), outline=(222, 222, 222, 50), width=1)
    dr.text((sx_f + 36, by + 44), "F", fill=CS_GOLD_LIGHT, font=load_font(12, bold=False))
    dr.line([(bx + 252, by + 20), (bx + 252, by + 52)], fill=(120, 126, 138), width=1)
    draw_hud_slot(sheet, bx + 260, by + 12, 48, "3", CS_SUCCESS, "", 0.0, False, False)
    dr.text((bx + 324, by + 28), "vs", fill=CS_TEXT_SEC, font=f_body)
    rb48 = ref.resize((48, 48), Image.Resampling.LANCZOS)
    sheet.paste(rb48, (bx + 356, by + 12), rb48)

    sheet.save(OUT_REVIEW)
    print(f"WROTE_REVIEW_SHEET: {OUT_REVIEW}")


if __name__ == "__main__":
    if "--compose" in sys.argv:
        run_compose()
    else:
        run_blender_render()
