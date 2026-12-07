"""FPSGAME Apprentice Staff Modification Icons (2026-12-05) — Blender 5.1 Cycles Grayscale Studio.

Strictly follows skills/_shared/ue5-weapon-workflow/references/attachment-icons.md:
  - Uses our finalized 2026-12-05 upgraded 3D staff meshes (Staff_Upgrade_20261204.blend + Staff_CraftedCrowns.blend)
  - Restores real 2K PBR surface normal/roughness/fissure/lightning detail before grayscale conversion
  - Calls official skills/_shared/ue5-weapon-workflow/scripts/apply_modification_icon_grayscale.py
    (apply_grayscale + neutral_output) so every subject is 100% pure neutral achromatic grayscale
  - Orthographic camera, AgX - Medium High Contrast, 64 samples + Denoise, transparent film
  - Upper-left studio key light matching StandardEmptyFrame.png + crisp silver rim separation
  - Saves editable .blend and 1024x1024 transparent RGBA subjects on F drive:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ApprenticeStaffFramedIcons20261205/
"""
from __future__ import annotations

import json
import math
import runpy
from pathlib import Path
import bpy
from mathutils import Vector, Matrix, Euler

ROOT = Path(r"D:\FPS3D\FPSGAME")
UPG_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Staff_Upgrade_20261204.blend")
HEADS_V3_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\Staff_HeadsV4_Meshy.blend")
STORM_V5_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\Staff_StormCore_V5.blend")
MESHY_EXTRACTED = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\MeshyWeb\Extracted")
UPG_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Export\Textures")
CROWN_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\Staff_Crowns_V8_Meshy.blend")
CROWN_V8_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\ExportV8MeshyCrowns\Textures")
GRAY_HELPER = ROOT / "skills" / "_shared" / "ue5-weapon-workflow" / "scripts" / "apply_modification_icon_grayscale.py"

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffFramedIcons20261205")
RAW_DIR = OUT_ROOT / "RawSubjects"
RAW_DIR.mkdir(parents=True, exist_ok=True)


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpu_found = False
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                    gpu_found = gpu_found or d.use
                if gpu_found:
                    scene.cycles.device = "GPU"
                    print(f"CYCLES_DEVICE=GPU ({dev_type})", flush=True)
                    break
            except Exception:
                continue
        else:
            scene.cycles.device = "CPU"
            print("CYCLES_DEVICE=CPU", flush=True)
    except Exception:
        scene.cycles.device = "CPU"
        print("CYCLES_DEVICE=CPU", flush=True)

    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.25
    scene.view_settings.gamma = 1.0

    # Neutral studio environment world (balanced dark slate-grey ambient so metals catch silver reflections)
    world = bpy.data.worlds.new("IconStudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.32, 0.32, 0.32, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out_w.inputs["Surface"])

    # Camera looking along +Y (object sits at origin, +Z is up, -X is left, +X is right)
    cam_d = bpy.data.cameras.new("IconOrthoCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.0
    cam_d.clip_start = 0.1
    cam_d.clip_end = 500.0
    cam = bpy.data.objects.new("IconOrthoCam", cam_d)
    scene.collection.objects.link(cam)
    cam.location = (0.0, -50.0, 0.0)
    cam.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    scene.camera = cam

    # Cold-Steel 3-point studio lighting (Upper-Left Key matching StandardEmptyFrame.png!)
    lights = [
        ("Key_UpperLeft", (-26.0, -34.0, 32.0), 16500.0, 26.0),
        ("Fill_LowerRight", (28.0, -28.0, -14.0), 5200.0, 24.0),
        ("Rim_TopBack", (12.0, 22.0, 34.0), 14500.0, 22.0),
        ("Rim_LeftEdge", (-32.0, 14.0, 6.0), 7500.0, 18.0),
    ]
    for nm, loc, energy, sz in lights:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = energy
        ld.size = sz
        ld.color = (1.0, 1.0, 1.0)
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return scene, cam


def load_tex(name: str):
    path = UPG_TEX / f"{name}.png"
    if not path.is_file():
        return None
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def build_rich_icon_materials(objs: list[bpy.types.Object]):
    """Restore detailed 2K PBR normal/roughness/crack/crystal shading BEFORE official grayscale conversion."""
    tex_metal_orm = load_tex("T_StaffUpg_Metal_ORM")
    tex_metal_n = load_tex("T_StaffUpg_Metal_Normal")
    tex_cryst_m = load_tex("T_StaffUpg_Crystal_Mask")
    tex_cryst_n = load_tex("T_StaffUpg_Crystal_Normal")
    tex_magma_m = load_tex("T_StaffUpg_Magma_Mask")
    tex_magma_n = load_tex("T_StaffUpg_Magma_Normal")
    tex_wood_m = load_tex("T_StaffUpg_GripWood_Mask")
    tex_wood_n = load_tex("T_StaffUpg_GripWood_Normal")
    tex_meshy_n = bpy.data.images.load(str(MESHY_EXTRACTED / "normal.png"), check_existing=True)
    tex_meshy_n.colorspace_settings.name = "Non-Color"
    tex_c8_bc = bpy.data.images.load(str(CROWN_V8_TEX / "T_StaffCrownV8_Meshy_BC.png"), check_existing=True)
    tex_c8_bc.colorspace_settings.name = "sRGB"
    tex_c8_orm = bpy.data.images.load(str(CROWN_V8_TEX / "T_StaffCrownV8_Meshy_ORM.png"), check_existing=True)
    tex_c8_orm.colorspace_settings.name = "Non-Color"
    tex_c8_n = bpy.data.images.load(str(CROWN_V8_TEX / "T_StaffCrownV8_Meshy_N.png"), check_existing=True)
    tex_c8_n.colorspace_settings.name = "Non-Color"

    def wire_normal(nt, bs, img, strength: float, scale: float = 1.0):
        if img is None:
            return
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale, scale, scale)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = img
        nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = strength
        nt.links.new(ti.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])

    rebuilt = {}
    for o in objs:
        for slot in o.material_slots:
            m = slot.material
            if m is None:
                continue
            key = m.name.split(".")[0]
            if key in rebuilt:
                slot.material = rebuilt[key]
                continue

            nm = bpy.data.materials.new("IconSrc_" + key)
            nm.use_nodes = True
            nt = nm.node_tree
            nt.nodes.clear()
            bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
            out_m = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(bs.outputs["BSDF"], out_m.inputs["Surface"])

            kl = key.lower()
            if "storminner" in kl:
                # Vivid razor-sharp silver-white lightning web inside smoky Storm Core!
                bs.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
                bs.inputs["Roughness"].default_value = 0.10
                bs.inputs["Emission Color"].default_value = (1.0, 1.0, 1.0, 1.0)
                bs.inputs["Emission Strength"].default_value = 7.0
            elif "stormnebula" in kl:
                # Deep dark storm cloud sphere with bright pinpoint ball-lightning heart in pure grayscale!
                bs.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
                bs.inputs["Roughness"].default_value = 0.35
                lw_n = nt.nodes.new("ShaderNodeLayerWeight")
                lw_n.inputs["Blend"].default_value = 0.50
                ramp_n = nt.nodes.new("ShaderNodeValToRGB")
                ramp_n.color_ramp.elements[0].position = 0.0
                ramp_n.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
                ramp_n.color_ramp.elements[1].position = 0.36
                ramp_n.color_ramp.elements[1].color = (0.02, 0.02, 0.02, 1.0)
                nt.links.new(lw_n.outputs["Facing"], ramp_n.inputs["Fac"])
                nt.links.new(ramp_n.outputs["Color"], bs.inputs["Emission Color"])
                bs.inputs["Emission Strength"].default_value = 4.2
            elif "stormcopper" in kl:
                # Bright burnished metallic coils/clamps/electrode pins contrasting cleanly against dark steel claws
                bs.inputs["Base Color"].default_value = (0.64, 0.64, 0.64, 1.0)
                bs.inputs["Metallic"].default_value = 0.90
                bs.inputs["Roughness"].default_value = 0.24
            elif "stormsteel" in kl:
                # Forged dark gunmetal cold-steel containment claws with crisp specular bevels
                bs.inputs["Base Color"].default_value = (0.22, 0.22, 0.22, 1.0)
                bs.inputs["Metallic"].default_value = 0.88
                bs.inputs["Roughness"].default_value = 0.28
            elif "storm_v38" in kl:
                # Crisp dark smoky faceted glass shell: glass-clear center + bright silver Fresnel rim edges!
                bs.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
                bs.inputs["Metallic"].default_value = 0.0
                bs.inputs["Roughness"].default_value = 0.07
                bs.inputs["IOR"].default_value = 1.54
                bs.inputs["Coat Weight"].default_value = 1.0
                bs.inputs["Coat Roughness"].default_value = 0.04
                lw = nt.nodes.new("ShaderNodeLayerWeight")
                lw.inputs["Blend"].default_value = 0.42
                ramp_a = nt.nodes.new("ShaderNodeValToRGB")
                ramp_a.color_ramp.elements[0].position = 0.0
                ramp_a.color_ramp.elements[0].color = (0.20, 0.20, 0.20, 1.0)
                ramp_a.color_ramp.elements[1].position = 0.85
                ramp_a.color_ramp.elements[1].color = (0.88, 0.88, 0.88, 1.0)
                nt.links.new(lw.outputs["Facing"], ramp_a.inputs["Fac"])
                nt.links.new(ramp_a.outputs["Color"], bs.inputs["Alpha"])
                wire_normal(nt, bs, tex_cryst_n, 0.55, 1.5)
            elif "magma" in kl:
                # Pitch-dark jagged volcanic basalt plates split by continuous 3D Voronoi tectonic glowing lava cracks (ZERO speckles!)
                tc = nt.nodes.new("ShaderNodeTexCoord")
                # Gently warp Object coordinates (in cm, sphere diam ~9.6cm) so tectonic fissures look organically fractured
                warp_n = nt.nodes.new("ShaderNodeTexNoise")
                warp_n.inputs["Scale"].default_value = 0.28
                warp_n.inputs["Detail"].default_value = 4.0
                warp_n.inputs["Roughness"].default_value = 0.58
                nt.links.new(tc.outputs["Object"], warp_n.inputs["Vector"])

                mix_v = nt.nodes.new("ShaderNodeMix")
                mix_v.data_type = "VECTOR"
                mix_v.inputs["Factor"].default_value = 0.22
                nt.links.new(tc.outputs["Object"], mix_v.inputs[4])
                # Scale noise [0..1] around center to ~[-3..+3]cm warp
                v_mul = nt.nodes.new("ShaderNodeVectorMath")
                v_mul.operation = "SCALE"
                v_mul.inputs["Scale"].default_value = 6.5
                nt.links.new(warp_n.outputs["Color"], v_mul.inputs[0])
                v_add = nt.nodes.new("ShaderNodeVectorMath")
                v_add.operation = "ADD"
                nt.links.new(tc.outputs["Object"], v_add.inputs[0])
                nt.links.new(v_mul.outputs[0], v_add.inputs[1])
                nt.links.new(v_add.outputs[0], mix_v.inputs[5])

                vor = nt.nodes.new("ShaderNodeTexVoronoi")
                vor.feature = "DISTANCE_TO_EDGE"
                vor.inputs["Scale"].default_value = 0.34
                nt.links.new(mix_v.outputs[1], vor.inputs["Vector"])

                # Continuous razor-sharp glowing lava veins along tectonic cell boundaries!
                ramp_c = nt.nodes.new("ShaderNodeValToRGB")
                ramp_c.color_ramp.elements[0].position = 0.0
                ramp_c.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
                ramp_c.color_ramp.elements[1].position = 0.095
                ramp_c.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
                nt.links.new(vor.outputs["Distance"], ramp_c.inputs["Fac"])

                # Dark volcanic basalt plates (0.002 -> rich charcoal rock) vs bright molten veins (0.98)
                mix_c = nt.nodes.new("ShaderNodeMix")
                mix_c.data_type = "RGBA"
                mix_c.inputs[6].default_value = (0.002, 0.002, 0.002, 1.0)
                mix_c.inputs[7].default_value = (0.98, 0.98, 0.98, 1.0)
                nt.links.new(ramp_c.outputs["Color"], mix_c.inputs[0])
                nt.links.new(mix_c.outputs[2], bs.inputs["Base Color"])

                # Glowing molten fissures ONLY inside continuous Voronoi cracks
                bs.inputs["Emission Color"].default_value = (1.0, 1.0, 1.0, 1.0)
                em_mul = nt.nodes.new("ShaderNodeMath")
                em_mul.operation = "MULTIPLY"
                em_mul.inputs[1].default_value = 4.6
                nt.links.new(ramp_c.outputs["Color"], em_mul.inputs[0])
                nt.links.new(em_mul.outputs[0], bs.inputs["Emission Strength"])

                bs.inputs["Roughness"].default_value = 0.82
                bs.inputs["Metallic"].default_value = 0.06
                wire_normal(nt, bs, tex_magma_n, 1.65, 1.8)
            elif "quartzcore" in kl:
                bs.inputs["Base Color"].default_value = (0.52, 0.52, 0.52, 1.0)
                bs.inputs["Roughness"].default_value = 0.30
                wire_normal(nt, bs, tex_cryst_n, 0.35, 1.5)
            elif "quartzdense" in kl:
                bs.inputs["Base Color"].default_value = (0.82, 0.82, 0.82, 1.0)
                bs.inputs["Roughness"].default_value = 0.12
                bs.inputs["Alpha"].default_value = 0.82
                bs.inputs["Coat Weight"].default_value = 0.90
                bs.inputs["Coat Roughness"].default_value = 0.05
                wire_normal(nt, bs, tex_cryst_n, 0.25, 1.5)
            elif "meshyrock" in kl:
                bs.inputs["Base Color"].default_value = (0.12, 0.12, 0.12, 1.0)
                bs.inputs["Metallic"].default_value = 0.0
                bs.inputs["Roughness"].default_value = 0.78
                wire_normal(nt, bs, tex_meshy_n, 1.25, 1.0)
            elif "jade_v37" in kl:
                # Hybrid V4 Meshy Carved Jade Lotus (bright satin carved jade petals & seed-pod vs dark sculpted bronze calyx!)
                vc = nt.nodes.new("ShaderNodeVertexColor")
                vc.layer_name = "CraftMask"
                vsep = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(vc.outputs["Color"], vsep.inputs["Color"])
                mix_g = nt.nodes.new("ShaderNodeMix")
                mix_g.data_type = "RGBA"
                mix_g.inputs[6].default_value = (0.12, 0.12, 0.12, 1.0)  # dark bronze calyx
                mix_g.inputs[7].default_value = (0.46, 0.46, 0.46, 1.0)  # carved satin jade lotus & seed-pod
                nt.links.new(vsep.outputs["Red"], mix_g.inputs[0])
                nt.links.new(mix_g.outputs[2], bs.inputs["Base Color"])
                inv = nt.nodes.new("ShaderNodeMath")
                inv.operation = "SUBTRACT"
                inv.inputs[0].default_value = 1.0
                nt.links.new(vsep.outputs["Red"], inv.inputs[1])
                mm = nt.nodes.new("ShaderNodeMath")
                mm.operation = "MULTIPLY"
                mm.inputs[1].default_value = 0.85
                nt.links.new(inv.outputs["Value"], mm.inputs[0])
                nt.links.new(mm.outputs["Value"], bs.inputs["Metallic"])
                bs.inputs["Roughness"].default_value = 0.24
                bs.inputs["Coat Weight"].default_value = 0.65
                bs.inputs["Coat Roughness"].default_value = 0.08
                wire_normal(nt, bs, tex_meshy_n, 1.15, 1.0)
            elif "ice_v38" in kl:
                bs.inputs["Base Color"].default_value = (0.52, 0.52, 0.52, 1.0)
                bs.inputs["Metallic"].default_value = 0.14
                bs.inputs["Roughness"].default_value = 0.16
                bs.inputs["Coat Weight"].default_value = 0.88
                bs.inputs["Coat Roughness"].default_value = 0.06
                wire_normal(nt, bs, tex_meshy_n, 1.20, 1.0)
            elif "_element" in kl or "manavein" in kl:
                # Faceted crystalline/gemstone parts (ice cluster, dark satin jade spire, pendant gems, mana core veins)
                is_jade = "jade" in kl or "purification" in kl
                is_flame = "flame" in kl
                is_vein = "manavein" in kl
                is_bell = "thunder_bell" in kl
                # Jade uses richer deep slate base (0.04 -> deeper satin tone) vs icy silver quartz/ice (0.55)
                base_g = 0.04 if is_jade else 0.78 if is_vein else 0.44 if is_bell else 0.55
                bs.inputs["Base Color"].default_value = (base_g, base_g, base_g, 1.0)
                bs.inputs["Metallic"].default_value = 0.78 if is_bell else 0.35 if is_vein else 0.14
                bs.inputs["Roughness"].default_value = 0.24 if is_bell else 0.18 if is_jade else 0.14
                bs.inputs["Coat Weight"].default_value = 0.85
                bs.inputs["Coat Roughness"].default_value = 0.07
                if is_flame or is_vein:
                    bs.inputs["Emission Color"].default_value = (0.92, 0.92, 0.92, 1.0)
                    bs.inputs["Emission Strength"].default_value = 0.85 if is_flame else 2.20
                wire_normal(nt, bs, tex_metal_n if is_bell else tex_cryst_n, 0.65, 1.6)
            elif "granite" in kl or "leather" in kl or "rope" in kl:
                # Dark rocky matrix / oiled leather / tarred hemp lashing contrasting cleanly against bright quartz!
                g_v = 0.08 if "leather" in kl else 0.14 if "granite" in kl else 0.19
                bs.inputs["Base Color"].default_value = (g_v, g_v, g_v, 1.0)
                bs.inputs["Metallic"].default_value = 0.0
                bs.inputs["Roughness"].default_value = 0.78
                wire_normal(nt, bs, tex_wood_n, 0.95, 2.2)
            elif "lotusseedheart" in kl:
                # Bright pale carved celadon lotus seed-pod popping unmistakably inside the darker jade lotus petals!
                bs.inputs["Base Color"].default_value = (0.78, 0.78, 0.78, 1.0)
                bs.inputs["Metallic"].default_value = 0.05
                bs.inputs["Roughness"].default_value = 0.24
                bs.inputs["Coat Weight"].default_value = 0.45
            elif "lotusstamen" in kl:
                bs.inputs["Base Color"].default_value = (0.85, 0.85, 0.85, 1.0)
                bs.inputs["Metallic"].default_value = 0.92
                bs.inputs["Roughness"].default_value = 0.22
            elif "oxidizedbronze" in kl or "frostediron" in kl or "forgediron" in kl:
                is_frost = "frosted" in kl
                g_v = 0.34 if is_frost else 0.24
                bs.inputs["Base Color"].default_value = (g_v, g_v, g_v, 1.0)
                bs.inputs["Metallic"].default_value = 0.88
                bs.inputs["Roughness"].default_value = 0.34
                wire_normal(nt, bs, tex_metal_n, 0.85, 2.2)
            elif "branchwood" in kl:
                bs.inputs["Base Color"].default_value = (0.20, 0.20, 0.20, 1.0)
                bs.inputs["Metallic"].default_value = 0.0
                bs.inputs["Roughness"].default_value = 0.62
                wire_normal(nt, bs, tex_wood_n, 0.85, 2.0)
            elif "staffcrownv8_" in kl:
                # V8 Meshy 4K PBR crowns -> crisp achromatic silver/slate studio grayscale preserving 4K runes, circuits, jade veins & magma troughs!
                t_bc = nt.nodes.new("ShaderNodeTexImage")
                t_bc.image = tex_c8_bc
                bw = nt.nodes.new("ShaderNodeRGBToBW")
                nt.links.new(t_bc.outputs["Color"], bw.inputs["Color"])
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                ramp.color_ramp.elements[0].position = 0.04
                ramp.color_ramp.elements[0].color = (0.10, 0.10, 0.10, 1.0)
                ramp.color_ramp.elements[1].position = 0.68
                ramp.color_ramp.elements[1].color = (0.94, 0.94, 0.94, 1.0)
                nt.links.new(bw.outputs["Val"], ramp.inputs["Fac"])
                nt.links.new(ramp.outputs["Color"], bs.inputs["Base Color"])

                t_orm = nt.nodes.new("ShaderNodeTexImage")
                t_orm.image = tex_c8_orm
                sep_o = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(t_orm.outputs["Color"], sep_o.inputs["Color"])
                r_map = nt.nodes.new("ShaderNodeMapRange")
                r_map.inputs["To Min"].default_value = 0.14
                r_map.inputs["To Max"].default_value = 0.42
                nt.links.new(sep_o.outputs["Green"], r_map.inputs["Value"])
                nt.links.new(r_map.outputs["Result"], bs.inputs["Roughness"])

                m_map = nt.nodes.new("ShaderNodeMapRange")
                m_map.inputs["To Min"].default_value = 0.25 if "wreath" in kl else 0.52
                m_map.inputs["To Max"].default_value = 0.86
                nt.links.new(sep_o.outputs["Blue"], m_map.inputs["Value"])
                nt.links.new(m_map.outputs["Result"], bs.inputs["Metallic"])

                bs.inputs["Coat Weight"].default_value = 0.55
                bs.inputs["Coat Roughness"].default_value = 0.08

                # Flip DirectX -Y green channel back to Blender OpenGL +Y normal
                t_n = nt.nodes.new("ShaderNodeTexImage")
                t_n.image = tex_c8_n
                sep_n = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
                inv_g = nt.nodes.new("ShaderNodeMath")
                inv_g.operation = "SUBTRACT"
                inv_g.inputs[0].default_value = 1.0
                nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
                comb_n = nt.nodes.new("ShaderNodeCombineColor")
                nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
                nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
                nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
                nmap = nt.nodes.new("ShaderNodeNormalMap")
                nmap.inputs["Strength"].default_value = 1.10
                nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
                nt.links.new(nmap.outputs["Normal"], bs.inputs["Normal"])
            elif "crown_electricarc" in kl:
                bs.inputs["Base Color"].default_value = (0.94, 0.94, 0.94, 1.0)
                bs.inputs["Metallic"].default_value = 0.0
                bs.inputs["Roughness"].default_value = 0.12
                bs.inputs["Emission Color"].default_value = (0.96, 0.96, 0.96, 1.0)
                bs.inputs["Emission Strength"].default_value = 1.65
            elif "crown_goldbud" in kl or "crown_electric" in kl:
                bs.inputs["Base Color"].default_value = (0.82, 0.82, 0.82, 1.0)
                bs.inputs["Metallic"].default_value = 0.65
                bs.inputs["Roughness"].default_value = 0.16
                bs.inputs["Coat Weight"].default_value = 0.70
                bs.inputs["Emission Color"].default_value = (0.88, 0.88, 0.88, 1.0)
                bs.inputs["Emission Strength"].default_value = 0.45
            elif "crown_ice" in kl or "crown_leaf" in kl or "crown_heat" in kl:
                # V6 crown accent features (ice crystal blades, carved jade leaves, magma flame troughs)
                is_leaf = "leaf" in kl
                is_heat = "heat" in kl
                g_val = 0.56 if is_leaf else 0.78 if is_heat else 0.72
                bs.inputs["Base Color"].default_value = (g_val, g_val, g_val, 1.0)
                bs.inputs["Metallic"].default_value = 0.12
                bs.inputs["Roughness"].default_value = 0.14
                bs.inputs["Coat Weight"].default_value = 0.85
                bs.inputs["Coat Roughness"].default_value = 0.06
                if is_heat:
                    bs.inputs["Emission Color"].default_value = (0.92, 0.92, 0.92, 1.0)
                    bs.inputs["Emission Strength"].default_value = 0.75
                wire_normal(nt, bs, tex_cryst_n if not is_heat else tex_magma_n, 0.72, 1.8)
            elif "crown_frostfrieze" in kl:
                bs.inputs["Base Color"].default_value = (0.34, 0.34, 0.34, 1.0)
                bs.inputs["Metallic"].default_value = 0.78
                bs.inputs["Roughness"].default_value = 0.28
                bs.inputs["Emission Color"].default_value = (0.85, 0.85, 0.85, 1.0)
                bs.inputs["Emission Strength"].default_value = 0.35
                wire_normal(nt, bs, tex_metal_n, 0.75, 2.4)
            elif "crown_steel" in kl or "crown_volcaniciron" in kl:
                g_v = 0.24 if "steel" in kl else 0.20
                bs.inputs["Base Color"].default_value = (g_v, g_v, g_v, 1.0)
                bs.inputs["Metallic"].default_value = 0.86
                bs.inputs["Roughness"].default_value = 0.30 if "steel" in kl else 0.42
                bs.inputs["Coat Weight"].default_value = 0.25
                wire_normal(nt, bs, tex_metal_n, 0.65, 2.2)
            elif "crown_silver" in kl:
                bs.inputs["Base Color"].default_value = (0.72, 0.72, 0.72, 1.0)
                bs.inputs["Metallic"].default_value = 0.92
                bs.inputs["Roughness"].default_value = 0.16
                bs.inputs["Coat Weight"].default_value = 0.55
                wire_normal(nt, bs, tex_metal_n, 0.40, 2.2)
            elif "crown_bronze" in kl:
                bs.inputs["Base Color"].default_value = (0.44, 0.44, 0.44, 1.0)
                bs.inputs["Metallic"].default_value = 0.86
                bs.inputs["Roughness"].default_value = 0.24
                bs.inputs["Coat Weight"].default_value = 0.45
                wire_normal(nt, bs, tex_metal_n, 0.75, 2.2)
            else:
                # Forged steel/bronze mounts, crown rings, claws, chains, mana conduits
                is_bright = any(k in kl for k in ("silver", "steel", "direct"))
                g_val = 0.52 if is_bright else 0.36
                bs.inputs["Base Color"].default_value = (g_val, g_val, g_val, 1.0)
                bs.inputs["Metallic"].default_value = 0.90
                bs.inputs["Roughness"].default_value = 0.30 if is_bright else 0.36
                wire_normal(nt, bs, tex_metal_n, 0.72, 2.2)

            rebuilt[key] = nm
            slot.material = nm


def frame_and_render(
    scene,
    cam,
    obj: bpy.types.Object,
    yaw_deg: float,
    pitch_deg: float,
    roll_deg: float,
    out_path: Path,
    fill: float = 0.84,
    hero_focus: tuple[float, float, float, float] | None = None,
):
    """Orient object in 3D and render.
    - Default (hero_focus=None): tightly fit orthographic camera to full projected bounding circle.
    - hero_focus=(fx, fy, fz, ortho_cm): focus tightly on a real 3D feature center (local mesh coords before rotation)
      with exact ortho_scale so hanging tail-charm pendants & mana-line conduits read boldly & unmistakably at 42-48px!
    """
    rot_m = (
        Matrix.Rotation(math.radians(roll_deg), 4, "Y")
        @ Matrix.Rotation(math.radians(pitch_deg), 4, "X")
        @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    )
    obj.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()

    if hero_focus is not None:
        fx, fy, fz, ortho_cm = hero_focus
        focus_rot = rot_m @ Vector((fx, fy, fz))
        obj.matrix_world = Matrix.Translation(-focus_rot) @ rot_m
        bpy.context.view_layer.update()
        cam.data.ortho_scale = ortho_cm
        cam.location = (0.0, -50.0, 0.0)
        scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)
        print(f"ICON_RAW_RENDERED {out_path.name} mode=HERO_FOCUS ortho={ortho_cm:.2f}cm", flush=True)
        return

    # Compute tight 2D orthographic projection bounds (X, Z) after 3D rotation
    pts = [rot_m @ v.co for v in obj.data.vertices]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    cz = 0.5 * (min(zs) + max(zs))

    # Center at origin
    obj.matrix_world = Matrix.Translation(Vector((-cx, -cy, -cz))) @ rot_m
    bpy.context.view_layer.update()

    # Exact bounding circle radius in camera XZ plane so it fits cleanly inside circular inner ring!
    pts2 = [obj.matrix_world @ v.co for v in obj.data.vertices]
    max_r = max(math.hypot(p.x, p.z) for p in pts2)
    cam.data.ortho_scale = max(1.0, (2.0 * max_r) / fill)
    cam.location = (0.0, -50.0, 0.0)

    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"ICON_RAW_RENDERED {out_path.name} max_r={max_r:.2f}cm ortho={cam.data.ortho_scale:.2f}cm", flush=True)


def main():
    print("=== Apprentice Staff Standard Framed Icons — Blender 5.1 Cycles Studio START ===", flush=True)
    scene, cam = setup_scene()

    # 1. Load 8 retained upgraded meshes from Staff_Upgrade_20261204.blend + 3 NEW photoreal V3 heads from Staff_HeadsV3_Photoreal.blend!
    v3_head_names = [
        "SM_Staff_head_crystal_false",
        "SM_Staff_head_crystal_frozen_crystal",
        "SM_Staff_head_crystal_jade_spirit_crystal",
    ]
    upg_names = [
        "SM_Staff_head_crystal_magma_core",
        "SM_Staff_tail_charm_ice_soul_pendant",
        "SM_Staff_tail_charm_thunder_bell",
        "SM_Staff_tail_charm_purification_vine",
        "SM_Staff_tail_charm_flame_pendant",
        "SM_Staff_mana_line_chain_mana",
        "SM_Staff_mana_line_direct_mana",
    ]
    with bpy.data.libraries.load(str(UPG_BLEND), link=False) as (src, dst):
        dst.objects = [n for n in upg_names if n in src.objects]
    loaded = {o.name: o for o in dst.objects}

    with bpy.data.libraries.load(str(HEADS_V3_BLEND), link=False) as (src, dst):
        dst.objects = [n for n in v3_head_names if n in src.objects]
    for o in dst.objects:
        loaded[o.name] = o

    if STORM_V5_BLEND.is_file():
        with bpy.data.libraries.load(str(STORM_V5_BLEND), link=False) as (src, dst):
            dst.objects = [n for n in ("SM_Staff_head_crystal_storm_core",) if n in src.objects]
        for o in dst.objects:
            loaded[o.name] = o

    # 2. Load 4 crafted crowns from Staff_CraftedCrowns.blend
    crown_names = [
        "SM_Staff_crown_spike_crown",
        "SM_Staff_crown_current_crown",
        "SM_Staff_crown_wreath_crown",
        "SM_Staff_crown_heat_crown",
    ]
    with bpy.data.libraries.load(str(CROWN_BLEND), link=False) as (src, dst):
        dst.objects = [n for n in crown_names if n in src.objects]
    for o in dst.objects:
        loaded[o.name] = o

    missing = [n for n in (v3_head_names + upg_names + crown_names) if n not in loaded]
    if missing:
        raise RuntimeError(f"Missing staff objects for icon studio: {missing}")

    objs = list(loaded.values())
    for o in objs:
        scene.collection.objects.link(o)
        o.hide_set(True)
        o.hide_render = True

    # 3. Restore detailed 2K PBR maps & apply official neutral grayscale helper!
    build_rich_icon_materials(objs)
    gray_mod = runpy.run_path(str(GRAY_HELPER))
    gray_mod["apply_grayscale"](objs)
    gray_mod["neutral_output"](scene)

    # 4. Render specs: (mesh_name, output_stem, yaw, pitch, roll, fill, hero_focus)
    #    - Head crystals: heroic upright with dramatic facet/fissure/lightning relief
    #    - Crowns: elevated 25° pitch 3/4 view so band + spikes/coils/leaves/flames all pop!
    #    - Tail charms: HERO_FOCUS tightly centered on the sculpted 3D pendant + hanging chain (chain cleanly exits top inner ring!)
    #    - Mana lines: HERO_FOCUS bold diagonal macro showing ornate top anchor collar + ~18cm thick braided double-helix / twin rails!
    specs = [
        ("SM_Staff_head_crystal_false",               "head_crystal_false",               18.0,  -6.0,   0.0, 0.86, None),
        ("SM_Staff_head_crystal_frozen_crystal",      "head_crystal_frozen_crystal",      12.0, -10.0,   0.0, 0.86, None),
        ("SM_Staff_head_crystal_magma_core",          "head_crystal_magma_core",          32.0, -10.0,   0.0, 0.86, None),
        ("SM_Staff_head_crystal_jade_spirit_crystal", "head_crystal_jade_spirit_crystal", 15.0,  30.0,   0.0, 0.86, None),
        ("SM_Staff_head_crystal_storm_core",          "head_crystal_storm_core",          20.0,  -6.0,   0.0, 0.88, None),
        ("SM_Staff_crown_spike_crown",                "crown_spike_crown",                30.0, 16.0,  -4.0, 0.88, None),
        ("SM_Staff_crown_current_crown",              "crown_current_crown",              30.0, 14.0,  -4.0, 0.88, None),
        ("SM_Staff_crown_wreath_crown",               "crown_wreath_crown",               30.0, 18.0,  -4.0, 0.88, None),
        ("SM_Staff_crown_heat_crown",                 "crown_heat_crown",                 30.0, 16.0,  -4.0, 0.88, None),
        # Tail charms: real 3D pendant (X~5.2, Z~-75.0) centered boldly inside circular medallion, chain suspending straight from top rim!
        ("SM_Staff_tail_charm_ice_soul_pendant",      "tail_charm_ice_soul_pendant",     -16.0,  4.0,   0.0, 0.85, (5.20, 0.0, -74.55, 7.20)),
        ("SM_Staff_tail_charm_thunder_bell",          "tail_charm_thunder_bell",         -18.0,  8.0,   0.0, 0.85, (5.20, 0.0, -74.25, 7.20)),
        ("SM_Staff_tail_charm_purification_vine",     "tail_charm_purification_vine",     -6.0,  4.0,   0.0, 0.85, (5.20, 0.0, -74.30, 7.20)),
        ("SM_Staff_tail_charm_flame_pendant",         "tail_charm_flame_pendant",        -14.0,  4.0,   0.0, 0.85, (5.20, 0.0, -74.55, 7.20)),
        # Mana lines: bold diagonal architectural close-up (upper anchor ring + thick double-helix lattice vs thick twin parallel conduit rails!)
        ("SM_Staff_mana_line_chain_mana",             "mana_line_chain_mana",             28.0, 22.0,  36.0, 0.85, (0.0,  0.0,  48.50, 18.80)),
        ("SM_Staff_mana_line_direct_mana",            "mana_line_direct_mana",            38.0, 22.0,  36.0, 0.85, (0.0,  0.0,  49.20, 17.50)),
    ]

    manifest = {"studio_blend": str(OUT_ROOT / "Staff_FramedIcons_Studio.blend"), "subjects": []}
    for mesh_name, stem, yaw, pitch, roll, fill, hero_focus in specs:
        obj = loaded[mesh_name]
        for other in objs:
            other.hide_set(other != obj)
            other.hide_render = (other != obj)
        out_p = RAW_DIR / f"{stem}.png"
        frame_and_render(scene, cam, obj, yaw, pitch, roll, out_p, fill=fill, hero_focus=hero_focus)
        manifest["subjects"].append({
            "stem": stem,
            "mesh": mesh_name,
            "raw_png": str(out_p),
            "angles_deg": [yaw, pitch, roll],
            "hero_focus": list(hero_focus) if hero_focus else None,
        })

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_ROOT / "Staff_FramedIcons_Studio.blend"))
    (OUT_ROOT / "raw_render_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STAFF_FRAMED_ICONS_BLENDER_DONE count={len(specs)}", flush=True)


if __name__ == "__main__":
    main()
