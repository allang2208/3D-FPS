"""Render standardized 320x320 4-point rim-lit Shadow Graphite inventory icons for:
  - ue_heavy_tactical_pants.png  (from FieldTrousersR2/Icons/display.json + H1_FT_* textures)
  - ue_heavy_tactical_gloves.png (from CoyoteGlovesR2/Icons/gloves_display.json + H1_CG_* carbon-knuckle textures)
  - ue_heavy_tactical_boots.png  (from RidgeBootsR2/Icons/display.json + H1_RB_* gunmetal-hook textures)
Copies all 5 Shadow Graphite icons (including helmet & vest) into `Content/ColdSteelData/Icons/HeavyTacticalSet20261207/`.
"""
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

P = Path(r"D:\FPS3D\FPSGAME")
MT_SET = P / "SourceAssets/ModernTacticalSet20261113"
OUT = P / "SourceAssets/HeavyTacticalSet20261207"
QA_DIR = P / "Work/HeavyTacticalSet20261207/IconQA"
QA_DIR.mkdir(parents=True, exist_ok=True)


def make_mat(name, tex_dir, prefix):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Specular IOR Level"].default_value = 0.42
    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(str(tex_dir / f"{prefix}_BaseColor.png"), check_existing=True)
    tex_bc.image.colorspace_settings.name = "sRGB"
    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(tex_dir / f"{prefix}_ORM.png"), check_existing=True)
    tex_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    tex_nm = nt.nodes.new("ShaderNodeTexImage")
    tex_nm.image = bpy.data.images.load(str(tex_dir / f"{prefix}_NormalGL.png"), check_existing=True)
    tex_nm.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex_nm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def render_display_icon(item_key, json_fp, tex_dir, cam_dir, exposure=0.22):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    d = json.loads(Path(json_fp).read_bytes())
    pos = np.asarray(d["positions"], dtype=np.float64)
    # Note: display.json is in UE cm (`-X -> +X` camera space or `+Y front`); keep exact UE -> Blender `(x, -y, z) * 0.01`
    pts = [(float(p[0] * 0.01), float(-p[1] * 0.01), float(p[2] * 0.01)) for p in pos]
    tris = [tuple(int(i) for i in t) for t in d["triangles"]]
    me = bpy.data.meshes.new(item_key)
    me.from_pydata(pts, [], tris)
    uv_l = me.uv_layers.new(name="UVMap")
    for slot in d["material_slots"]:
        me.materials.append(make_mat(f"H1_{slot}", tex_dir, f"H1_{slot}"))
    uvs = d["uv"]
    tm = d["triangle_materials"]
    for fi, poly in enumerate(me.polygons):
        poly.use_smooth = True
        poly.material_index = int(tm[fi])
        for ci, li in enumerate(poly.loop_indices):
            uv_l.data[li].uv = (float(uvs[fi][ci][0]), float(1.0 - uvs[fi][ci][1]))
    ob = bpy.data.objects.new(item_key, me)
    bpy.context.collection.objects.link(ob)
    me.update()

    arr_p = np.array(pts)
    mn, mx = arr_p.min(axis=0), arr_p.max(axis=0)
    ctr = Vector(0.5 * (mn + mx))
    rad = float(np.linalg.norm(mx - mn) * 0.5)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = exposure
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512

    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.35, 0.38, 0.42, 1.0)
    bg.inputs["Strength"].default_value = 0.80

    # Camera looking along `cam_dir` toward center
    cdir = Vector(cam_dir).normalized()
    up_v = Vector((0, 0, 1))
    right_v = cdir.cross(up_v).normalized()
    if right_v.length < 0.1:
        right_v = Vector((1, 0, 0))
    true_up = right_v.cross(cdir).normalized()

    # 4-point dual-rim studio lighting relative to camera frame!
    for lname, off_r, off_u, off_f, energy in [
        ("Key",   0.85,  0.80,  1.10, 110.0 * rad * rad),
        ("Fill", -1.00,  0.30,  0.90,  55.0 * rad * rad),
        ("RimL", -1.10,  0.65, -0.85,  95.0 * rad * rad),
        ("RimR",  1.10,  0.55, -0.85,  85.0 * rad * rad),
    ]:
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.size = rad * 1.4
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = ctr + right_v * (off_r * rad * 2.2) + true_up * (off_u * rad * 2.2) + cdir * (off_f * rad * 2.2)
        lo.rotation_euler = (ctr - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = rad * 2.35
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = ctr + cdir * (rad * 4.0)
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()

    raw_fp = QA_DIR / f"icon_{item_key}_raw.png"
    scene.render.filepath = str(raw_fp)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_ICON_RAW {item_key}: {raw_fp} bbox_size={np.round(mx - mn, 3)}", flush=True)


def main():
    # Standard equipment icon camera angles (display.json faces -X or -Y; inspect bbox orientation per piece!)
    # FieldTrousersR2/RidgeBootsR2/CoyoteGlovesR2 display.json face -X in UE -> -X in Blender (camera from -X!)
    render_display_icon("pants",  MT_SET / "FieldTrousersR2/Icons/display.json",      OUT / "Trousers/Textures", (-0.98, -0.18, 0.08), exposure=0.22)
    render_display_icon("gloves", MT_SET / "CoyoteGlovesR2/Icons/gloves_display.json", OUT / "Gloves/Textures",   (-0.92, -0.22, 0.30), exposure=0.25)
    render_display_icon("boots",  MT_SET / "RidgeBootsR2/Icons/display.json",          OUT / "Boots/Textures",    (-0.76, -0.58, 0.30), exposure=0.28)


if __name__ == "__main__":
    main()
