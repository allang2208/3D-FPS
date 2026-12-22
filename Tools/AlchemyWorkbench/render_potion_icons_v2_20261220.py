"""Formal 512x1024 RGBA Backpack Icon + Track 11 Icon Renderer for Potions V2 (Waist-Band Upgrade).

Renders from the formal V2 Authoring_High bottles in:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PotionTiersV2_20261220/Potion_*_V2_editable.blend
with 2048x512 satin-foil PBR waist-band masters in Textures2K/, outputting directly to:
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/<id>.png (512x1024 RGBA)
  - D:/FPS3D/FPSGAME/Content/ColdSteelUI/OutpostUpgrades/witchhut_elixirs.png (256x256 RGBA)
  - F:/FPSGAMEData/ArtReviews/PotionModelUpgrade20261220/POTION_V2_FINAL_ICONS_QA_20261220.png

Modes:
  blender --background --python render_potion_icons_v2_20261220.py -- --mode render
  python render_potion_icons_v2_20261220.py --mode compose
"""
from __future__ import annotations

import math
import os
import shutil
import sys
from pathlib import Path

SRC_V2_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PotionTiersV2_20261220")
TEX_2K_DIR = SRC_V2_DIR / "Textures2K"
OUT_ICONS = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons")
OUT_TRACK11 = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelUI/OutpostUpgrades/witchhut_elixirs.png")
WORK_RENDERS = Path(r"F:/FPSGAMEData/ArtProduction/PotionModelUpgrade20261220/FinalIconRenders")
QA_DIR = Path(r"F:/FPSGAMEData/ArtReviews/PotionModelUpgrade20261220")

for d in (OUT_ICONS, OUT_TRACK11.parent, WORK_RENDERS, QA_DIR):
    d.mkdir(parents=True, exist_ok=True)

# (item_id, cn_name, v2_blend, trim_rgb, wax_rgb, surf_rgb, abs_rgb, abs_dens, emit_rgb, emit_str)
POTION_SPECS = [
    ("hp_potion",         "初级生命药水", "Potion_Common_V2_editable.blend",  None,               None,
     (0.95, 0.22, 0.20), (0.86, 0.012, 0.015), 6.8, (0.55, 0.010, 0.012), 0.05),
    ("hp_potion_medium",  "中级生命药水", "Potion_Medium_V2_editable.blend",  (0.56, 0.39, 0.21), None,
     (0.96, 0.18, 0.18), (0.90, 0.008, 0.014), 7.8, (0.62, 0.010, 0.014), 0.07),
    ("hp_potion_high",    "高级生命药水", "Potion_High_V2_editable.blend",    None,               None,
     (0.98, 0.16, 0.19), (0.94, 0.006, 0.016), 8.5, (0.72, 0.012, 0.018), 0.09),
    ("hp_potion_special", "特级生命药水", "Potion_Special_V2_editable.blend", None,               (0.48, 0.04, 0.05),
     (1.00, 0.18, 0.22), (0.96, 0.005, 0.020), 9.2, (0.85, 0.018, 0.028), 0.13),

    ("mp_potion",         "初级魔力药水", "Potion_Common_V2_editable.blend",  None,               None,
     (0.24, 0.56, 0.98), (0.010, 0.14, 0.88),  6.8, (0.015, 0.18, 0.72),  0.05),
    ("mp_potion_medium",  "中级魔法药水", "Potion_Medium_V2_editable.blend",  (0.56, 0.39, 0.21), None,
     (0.22, 0.58, 1.00), (0.008, 0.16, 0.92),  7.8, (0.016, 0.22, 0.80),  0.07),
    ("mp_potion_high",    "高级魔法药水", "Potion_High_V2_editable.blend",    None,               None,
     (0.20, 0.62, 1.00), (0.006, 0.18, 0.96),  8.5, (0.020, 0.28, 0.90),  0.09),
    ("mp_potion_special", "特级魔法药水", "Potion_Special_V2_editable.blend", None,               (0.04, 0.14, 0.44),
     (0.24, 0.68, 1.00), (0.008, 0.24, 0.98),  9.0, (0.035, 0.36, 1.00),  0.14),

    ("stamina_elixir",    "活力耐力药剂", "Potion_Medium_V2_editable.blend",  (0.72, 0.43, 0.22), None,
     (0.22, 0.94, 0.34), (0.012, 0.78, 0.06),  7.8, (0.025, 0.62, 0.08),  0.08),
    ("purify_elixir",     "清心解毒合剂", "Potion_Purify_V2_editable.blend",  None,               None,
     (0.22, 0.96, 0.88), (0.010, 0.76, 0.66),  7.6, (0.025, 0.66, 0.58),  0.10),
    ("focus_elixir",      "秘银专注灵药", "Potion_High_V2_editable.blend",    None,               None,
     (0.68, 0.24, 1.00), (0.34,  0.014, 0.90), 8.2, (0.42,  0.035, 0.88),  0.11),
]


def render_all():
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    def ensure_principled(mat):
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out is None:
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return nt, bsdf

    def point_at(obj, target):
        obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()

    def world_bounds(objs):
        pts = [o.matrix_world @ Vector(v) for o in objs for v in o.bound_box]
        lo = Vector([min(v[i] for v in pts) for i in range(3)])
        hi = Vector([max(v[i] for v in pts) for i in range(3)])
        return lo, hi, pts

    def fit_ortho_camera(cam_obj, points, aspect, margin=1.09):
        bpy.context.view_layer.update()
        inv = cam_obj.matrix_world.inverted()
        pts = [inv @ v for v in points]
        lo = Vector((min(v.x for v in pts), min(v.y for v in pts), 0.0))
        hi = Vector((max(v.x for v in pts), max(v.y for v in pts), 0.0))
        centre = (lo + hi) * 0.5
        cam_obj.location += cam_obj.matrix_world.to_3x3() @ centre
        width, height = hi.x - lo.x, hi.y - lo.y
        cam_obj.data.sensor_fit = "VERTICAL"
        cam_obj.data.ortho_scale = max(height, width / aspect) * margin
        bpy.context.view_layer.update()

    def add_area_light(scene, name, pos, energy, shape="DISK", size=2.0, size_y=None, color=(1.0, 1.0, 1.0), target=(0, 0, 0)):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.color = color
        data.shape = shape
        data.size = size
        if shape == "RECTANGLE" and size_y is not None:
            data.size_y = size_y
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = pos
        point_at(obj, target)
        return obj

    def upgrade_glass(mat):
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        lp = nt.nodes.new("ShaderNodeLightPath")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        tr.inputs["Color"].default_value = (0.98, 0.99, 1.0, 1.0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.95, 0.98, 1.0, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.025
        bsdf.inputs["IOR"].default_value = 1.50
        bsdf.inputs["Transmission Weight"].default_value = 1.0
        bsdf.inputs["Coat Weight"].default_value = 0.85
        bsdf.inputs["Coat Roughness"].default_value = 0.015
        nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    def upgrade_liquid(mat, surf, absorb, dens, emit, estr):
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        lp = nt.nodes.new("ShaderNodeLightPath")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        tr.inputs["Color"].default_value = (*surf, 1.0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (*surf, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.03
        bsdf.inputs["IOR"].default_value = 1.35
        bsdf.inputs["Transmission Weight"].default_value = 0.96
        bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
        bsdf.inputs["Emission Strength"].default_value = estr
        vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
        vol.inputs["Color"].default_value = (*absorb, 1.0)
        vol.inputs["Density"].default_value = dens
        nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    def apply_label_pbr(mat, item_id):
        nt, bsdf = ensure_principled(mat)
        for n in list(nt.nodes):
            if n not in (bsdf,) and n.type != "OUTPUT_MATERIAL":
                nt.nodes.remove(n)

        def load_n(sfx, cs):
            n = nt.nodes.new("ShaderNodeTexImage")
            img = bpy.data.images.load(str(TEX_2K_DIR / f"T_WaistV2_{item_id}_{sfx}.png"), check_existing=True)
            img.colorspace_settings.name = cs
            n.image = img
            return n

        n_bc = load_n("BC", "sRGB")
        n_m = load_n("M", "Non-Color")
        n_r = load_n("R", "Non-Color")
        n_b = load_n("B", "Non-Color")
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = 0.24
        bmp.inputs["Distance"].default_value = 0.0008
        nt.links.new(n_bc.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(n_m.outputs["Color"], bsdf.inputs["Metallic"])
        nt.links.new(n_r.outputs["Color"], bsdf.inputs["Roughness"])
        nt.links.new(n_b.outputs["Color"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    def upgrade_twine(mat):
        nt, bsdf = ensure_principled(mat)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 95.0
        ns.inputs["Detail"].default_value = 8.0
        rmp = nt.nodes.new("ShaderNodeValToRGB")
        rmp.color_ramp.elements[0].position = 0.25
        rmp.color_ramp.elements[0].color = (0.20, 0.14, 0.08, 1.0)
        rmp.color_ramp.elements[1].position = 0.78
        rmp.color_ramp.elements[1].color = (0.44, 0.33, 0.20, 1.0)
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = 0.35
        bmp.inputs["Distance"].default_value = 0.001
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
        nt.links.new(ns.outputs["Fac"], rmp.inputs["Fac"])
        nt.links.new(rmp.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = 0.88
        bsdf.inputs["Metallic"].default_value = 0.0

    def setup_cycles(scene, res_x, res_y, samples=160):
        scene.render.engine = "CYCLES"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
        scene.cycles.adaptive_threshold = 0.008
        scene.cycles.max_bounces = 16
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 8
        scene.cycles.transmission_bounces = 12
        scene.cycles.transparent_max_bounces = 16
        scene.cycles.volume_bounces = 2
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False
        scene.cycles.device = "CPU"
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            if any(d.type == "OPTIX" for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == "OPTIX"
                scene.cycles.device = "GPU"
        except Exception:
            pass
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.film_transparent = True
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - High Contrast"
        scene.view_settings.exposure = 0.08

    def setup_studio_lights(scene, target=(0, 0, 0)):
        world = bpy.data.worlds.new("PotionV2StudioWorld")
        nt_w = world.node_tree
        bg = next((n for n in nt_w.nodes if n.type == "BACKGROUND"), None) or nt_w.nodes.new("ShaderNodeBackground")
        wout = next((n for n in nt_w.nodes if n.type == "OUTPUT_WORLD"), None) or nt_w.nodes.new("ShaderNodeOutputWorld")
        nt_w.links.new(bg.outputs["Background"], wout.inputs["Surface"])
        bg.inputs["Color"].default_value = (0.16, 0.19, 0.24, 1.0)
        bg.inputs["Strength"].default_value = 0.28
        scene.world = world
        add_area_light(scene, "KeyTopFront",   (-3.6, -4.6, 5.2), 340.0, "DISK",      1.5,  None, (1.00, 0.97, 0.92), target)
        add_area_light(scene, "LabelSoftFill", ( 1.4, -6.2, -0.4), 155.0, "RECTANGLE", 2.0,  1.2,  (0.99, 0.98, 1.00), target)
        add_area_light(scene, "RimStripLeft",  (-4.2,  0.4, 0.6), 340.0, "RECTANGLE", 0.50, 5.2,  (0.95, 0.98, 1.00), target)
        add_area_light(scene, "RimStripRight", ( 4.4, -0.4, 0.4), 260.0, "RECTANGLE", 0.48, 5.2,  (1.00, 0.94, 0.85), target)
        add_area_light(scene, "CoreBacklight", ( 0.0,  3.6, 0.0), 155.0, "RECTANGLE", 0.65, 2.0,  (1.00, 1.00, 1.00), target)

    # 1. Render all 11 formal 512x1024 RGBA backpack icons
    for spec in POTION_SPECS:
        item_id, cn_name, blend_name, trim_rgb, wax_rgb, surf, absorb, dens, emit, estr = spec
        bpy.ops.wm.open_mainfile(filepath=str(SRC_V2_DIR / blend_name))
        scene = bpy.context.scene
        for col in bpy.data.collections:
            is_hi = col.name == "Authoring_High"
            col.hide_render = not is_hi
            col.hide_viewport = not is_hi
        hi_col = bpy.data.collections["Authoring_High"]
        objs = [o for o in hi_col.objects if o.type == "MESH"]

        bpy.context.view_layer.update()
        lo, hi, _ = world_bounds(objs)
        span = max(hi - lo)
        sc = Matrix.Scale(2.8 / span, 4)
        for o in objs:
            o.matrix_world = sc @ o.matrix_world
        bpy.context.view_layer.update()
        lo, hi, _ = world_bounds(objs)
        off = -(lo + hi) * 0.5
        for o in objs:
            o.matrix_world.translation += off
        bpy.context.view_layer.update()
        _, _, pts = world_bounds(objs)

        if m := bpy.data.materials.get("Glass"):
            upgrade_glass(m)
        if m := bpy.data.materials.get("Liquid"):
            upgrade_liquid(m, surf, absorb, dens, emit, estr)
        if m := bpy.data.materials.get("Label"):
            apply_label_pbr(m, item_id)
        if m := bpy.data.materials.get("Twine"):
            upgrade_twine(m)
        for mname, col_rgb, rgh in [
            ("Silver", (0.82, 0.86, 0.92), 0.14),
            ("Brass",  (0.84, 0.60, 0.19), 0.16),
            ("Pewter", trim_rgb or (0.52, 0.48, 0.42), 0.22),
            ("Trim",   trim_rgb or (0.56, 0.39, 0.21), 0.22),
        ]:
            if m := bpy.data.materials.get(mname):
                _, b = ensure_principled(m)
                b.inputs["Base Color"].default_value = (*col_rgb, 1.0)
                b.inputs["Roughness"].default_value = rgh
                b.inputs["Metallic"].default_value = 1.0
        if wax_rgb and (m := bpy.data.materials.get("Wax")):
            _, b = ensure_principled(m)
            b.inputs["Base Color"].default_value = (*wax_rgb, 1.0)
            b.inputs["Roughness"].default_value = 0.34
            b.inputs["Metallic"].default_value = 0.0

        setup_studio_lights(scene)
        cam_d = bpy.data.cameras.new("IconCam")
        cam_d.type = "ORTHO"
        cam_d.clip_start, cam_d.clip_end = 0.1, 100.0
        cam = bpy.data.objects.new("IconCam", cam_d)
        scene.collection.objects.link(cam)
        cam.location = Vector((1.6, -14.0, 2.8))
        point_at(cam, (0, 0, 0))
        scene.camera = cam
        fit_ortho_camera(cam, pts, aspect=0.5, margin=1.09)

        setup_cycles(scene, 512, 1024, samples=160)
        work_out = WORK_RENDERS / f"{item_id}.png"
        scene.render.filepath = str(work_out)
        bpy.ops.render.render(write_still=True)
        shutil.copy2(work_out, OUT_ICONS / f"{item_id}.png")
        print(f"FINAL_ICON_PUBLISHED {item_id}", flush=True)

    # 2. Re-render Witch Hut Track 11 3D triad icon (512x512 -> downsampled to 256x256 in compose)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    triad_specs = [
        ("stamina_elixir", "Potion_Medium_V2_editable.blend", (-0.088,  0.015, 0.0), 0.96, -0.14),
        ("purify_elixir",  "Potion_Purify_V2_editable.blend", ( 0.000, -0.025, 0.0), 1.06,  0.02),
        ("focus_elixir",   "Potion_High_V2_editable.blend",   ( 0.088,  0.015, 0.0), 0.98,  0.14),
    ]
    spec_by_id = {s[0]: s for s in POTION_SPECS}
    all_objs = []
    for eid, bfile, pos, sc_f, rot_z in triad_specs:
        sp = spec_by_id[eid]
        with bpy.data.libraries.load(str(SRC_V2_DIR / bfile), link=False) as (df, dt):
            dt.collections = ["Authoring_High"]
        col_src = dt.collections[0]
        grp = bpy.data.objects.new(f"Triad_{eid}", None)
        scene.collection.objects.link(grp)
        grp.location = pos
        grp.scale = (sc_f, sc_f, sc_f)
        grp.rotation_euler = (0, 0, rot_z)
        for o in list(col_src.objects):
            if o.type != "MESH":
                continue
            scene.collection.objects.link(o)
            o.parent = grp
            # Make per-bottle materials unique
            for idx, m in enumerate(o.data.materials):
                if m is None:
                    continue
                mc = m.copy()
                mc.name = f"{eid}_{m.name}"
                o.data.materials[idx] = mc
                base_n = m.name.split(".")[0]
                if base_n == "Glass":
                    upgrade_glass(mc)
                elif base_n == "Liquid":
                    upgrade_liquid(mc, sp[5], sp[6], sp[7], sp[8], sp[9])
                elif base_n == "Label":
                    apply_label_pbr(mc, eid)
                elif base_n in ("Pewter", "Trim"):
                    _, b = ensure_principled(mc)
                    b.inputs["Base Color"].default_value = (*(sp[3] or (0.72, 0.43, 0.22)), 1.0)
                    b.inputs["Roughness"].default_value = 0.22
                    b.inputs["Metallic"].default_value = 1.0
                elif base_n == "Silver":
                    _, b = ensure_principled(mc)
                    b.inputs["Base Color"].default_value = (0.82, 0.86, 0.92, 1.0)
                    b.inputs["Roughness"].default_value = 0.14
                    b.inputs["Metallic"].default_value = 1.0
            all_objs.append(o)

    # Hammered antique bronze pedestal tray
    bm_t = bmesh.new()
    bmesh.ops.create_cone(bm_t, cap_ends=True, cap_tris=True, segments=64, radius1=0.142, radius2=0.148, depth=0.011)
    bmesh.ops.transform(bm_t, matrix=Matrix.Translation((0.0, 0.0, -0.0055)), verts=bm_t.verts)
    for f in bm_t.faces:
        f.smooth = True
    mt = bpy.data.meshes.new("Tray_Mesh")
    bm_t.to_mesh(mt)
    bm_t.free()
    tray = bpy.data.objects.new("Bronze_Tray", mt)
    mat_tray = bpy.data.materials.new("Antique_Bronze_Tray")
    _, bt = ensure_principled(mat_tray)
    bt.inputs["Base Color"].default_value = (0.58, 0.42, 0.18, 1.0)
    bt.inputs["Metallic"].default_value = 1.0
    bt.inputs["Roughness"].default_value = 0.26
    tray.data.materials.append(mat_tray)
    scene.collection.objects.link(tray)
    all_objs.append(tray)

    bpy.context.view_layer.update()
    lo, hi, _ = world_bounds(all_objs)
    span = max(hi - lo)
    root_norm = bpy.data.objects.new("Triad_Norm", None)
    scene.collection.objects.link(root_norm)
    for o in list(scene.collection.objects):
        if o.parent is None and o != root_norm:
            o.parent = root_norm
    root_norm.scale = (2.6 / span,) * 3
    bpy.context.view_layer.update()
    lo, hi, _ = world_bounds(all_objs)
    root_norm.location -= (lo + hi) * 0.5
    bpy.context.view_layer.update()
    _, _, pts = world_bounds(all_objs)

    setup_studio_lights(scene)
    cam_d = bpy.data.cameras.new("TriadCam")
    cam_d.type = "ORTHO"
    cam_d.clip_start, cam_d.clip_end = 0.1, 100.0
    cam = bpy.data.objects.new("TriadCam", cam_d)
    scene.collection.objects.link(cam)
    cam.location = Vector((1.2, -14.0, 3.6))
    point_at(cam, (0, 0, 0))
    scene.camera = cam
    fit_ortho_camera(cam, pts, aspect=1.0, margin=1.12)

    setup_cycles(scene, 512, 512, samples=160)
    triad_raw = WORK_RENDERS / "witchhut_elixirs_512.png"
    scene.render.filepath = str(triad_raw)
    bpy.ops.render.render(write_still=True)
    print("FINAL_TRACK11_RENDERED=1", flush=True)


def compose_qa():
    from PIL import Image, ImageDraw, ImageFont

    def get_font(sz, bold=False):
        for p in (r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    # Publish 256x256 Track 11 icon
    triad_512 = Image.open(WORK_RENDERS / "witchhut_elixirs_512.png").convert("RGBA")
    triad_256 = triad_512.resize((256, 256), Image.Resampling.LANCZOS)
    triad_256.save(OUT_TRACK11)

    W, H = 2200, 1520
    sheet = Image.new("RGB", (W, H), (20, 22, 28))
    draw = ImageDraw.Draw(sheet)
    f_t = get_font(34, True)
    f_l = get_font(20, True)
    f_s = get_font(15, False)

    draw.text((40, 26), "FPSGAME V2 正式版 11 款药水 1×2 背包图标（512×1024）+ 女巫小屋 Track 11 图标最终质检板", fill=(244, 224, 174), font=f_t)

    rows = [
        ["hp_potion", "hp_potion_medium", "hp_potion_high", "hp_potion_special", "mp_potion", "mp_potion_medium"],
        ["mp_potion_high", "mp_potion_special", "stamina_elixir", "purify_elixir", "focus_elixir"],
    ]
    cn_map = {s[0]: s[1] for s in POTION_SPECS}
    sw, sh, gap = 316, 540, 40
    y = 92
    for ids in rows:
        for i, pid in enumerate(ids):
            x = 40 + i * (sw + gap)
            draw.rectangle([x, y, x + sw, y + sh], fill=(28, 31, 39), outline=(74, 80, 94), width=2)
            im = Image.open(OUT_ICONS / f"{pid}.png").convert("RGBA").resize((264, 528), Image.Resampling.LANCZOS)
            sheet.paste(im, (x + (sw - 264) // 2, y + 6), im)
            draw.text((x + 6, y + sh + 6), f"{cn_map[pid]} ({pid})", fill=(238, 240, 246), font=f_s)
        y += sh + 46

    # Bottom right: Track 11 icon check (dark + light alpha)
    tx, ty = 40 + 5 * (sw + gap), 92 + sh + 46
    draw.rectangle([tx, ty, tx + sw, ty + sh], fill=(28, 31, 39), outline=(140, 118, 72), width=2)
    draw.rectangle([tx + 30, ty + 20, tx + 286, ty + 276], fill=(22, 24, 30), outline=(92, 98, 112), width=1)
    sheet.paste(triad_256, (tx + 30, ty + 20), triad_256)
    draw.rectangle([tx + 58, ty + 296, tx + 258, ty + 496], fill=(238, 240, 244), outline=(92, 98, 112), width=1)
    t200 = triad_512.resize((200, 200), Image.Resampling.LANCZOS)
    sheet.paste(t200, (tx + 58, ty + 296), t200)
    draw.text((tx + 6, ty + sh + 6), "Track 11: witchhut_elixirs.png (256x256)", fill=(244, 224, 174), font=f_s)

    # Bottom real-size strip
    sy = 1320
    draw.text((40, sy - 30), "实寸 1×2 背包格验收（60×120 px）：", fill=(244, 224, 174), font=f_l)
    sx = 40
    for s in POTION_SPECS:
        pid = s[0]
        draw.rectangle([sx, sy + 6, sx + 64, sy + 134], fill=(22, 25, 32), outline=(92, 98, 112), width=1)
        im = Image.open(OUT_ICONS / f"{pid}.png").convert("RGBA").resize((60, 120), Image.Resampling.LANCZOS)
        sheet.paste(im, (sx + 2, sy + 10), im)
        sx += 80

    out_qa = QA_DIR / "POTION_V2_FINAL_ICONS_QA_20261220.png"
    sheet.save(out_qa)
    print("FINAL_QA_SHEET=", out_qa, flush=True)


def main():
    mode = "all"
    for i, a in enumerate(sys.argv):
        if a == "--mode" and i + 1 < len(sys.argv):
            mode = sys.argv[i + 1]
    if mode in ("all", "render"):
        render_all()
    if mode in ("all", "compose"):
        compose_qa()


if __name__ == "__main__":
    main()
