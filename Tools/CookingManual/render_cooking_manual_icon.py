"""Blender 5.1 Cycles Headless Render — 512x512 RGBA 2x2 Inventory Icon for 《主厨手记》 (cooking_manual).

Loads F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/CookingManual_Master.blend,
wires the exact authored 2K PBR textures (BC/N/ORM) onto SM_CookingManual_Closed, poses it upright at a
classic 3/4 hero book angle matching ue_alchemy_spellbook.png (showing the 5-rib leather spine on the left,
full embossed 24K gold-leaf cover & hammered copper-bronze corners/clasp, and peeking silk bookmark tails),
renders on a transparent Cycles film, and saves to:
  - F:/FPSGAMEData/ArtProduction/CookingManual20261208/Icons/cooking_manual.png
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/cooking_manual.png
  - optional QA preview path passed via -- <qa_path>
"""
from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

SRC_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/CookingManual_Master.blend")
TEX_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures")
OUT_MASTER = Path(r"F:/FPSGAMEData/ArtProduction/CookingManual20261208/Icons/cooking_manual.png")
OUT_GAME   = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/cooking_manual.png")

QA_OUT = None
if "--" in sys.argv:
    idx = sys.argv.index("--")
    if idx + 1 < len(sys.argv):
        QA_OUT = Path(sys.argv[idx + 1])

OUT_MASTER.parent.mkdir(parents=True, exist_ok=True)
OUT_GAME.parent.mkdir(parents=True, exist_ok=True)
if QA_OUT:
    QA_OUT.parent.mkdir(parents=True, exist_ok=True)


def load_img(path: Path, colorspace: str = "sRGB") -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def build_pbr_material(mat: bpy.types.Material, prefix: str,
                       normal_strength: float = 0.85,
                       roughness_scale: float = 1.0,
                       metallic_boost: float = 0.0,
                       coat_weight: float = 0.0) -> None:
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (250, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Base Color
    bc_path = TEX_DIR / f"{prefix}_BC.png"
    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.location = (-450, 260)
    tex_bc.image = load_img(bc_path, "sRGB")

    # ORM (R=AO, G=Roughness, B=Metallic) — optional (e.g. matte PageEdges has BC+N only)
    orm_path = TEX_DIR / f"{prefix}_ORM.png"
    if orm_path.exists():
        tex_orm = nt.nodes.new("ShaderNodeTexImage")
        tex_orm.location = (-450, -40)
        tex_orm.image = load_img(orm_path, "Non-Color")

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-160, -40)
        nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

        # Multiply BC by gentle AO for crisp embossing depth
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.location = (-20, 220)
        mix_ao.inputs["Factor"].default_value = 0.55
        nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs["A"])
        nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
        nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

        # Roughness
        math_r = nt.nodes.new("ShaderNodeMath")
        math_r.operation = "MULTIPLY"
        math_r.use_clamp = True
        math_r.location = (20, -20)
        math_r.inputs[1].default_value = roughness_scale
        nt.links.new(sep.outputs["Green"], math_r.inputs[0])
        nt.links.new(math_r.outputs["Value"], bsdf.inputs["Roughness"])

        # Metallic
        if metallic_boost > 0.0:
            math_m = nt.nodes.new("ShaderNodeMath")
            math_m.operation = "ADD"
            math_m.use_clamp = True
            math_m.location = (20, -160)
            math_m.inputs[1].default_value = metallic_boost
            nt.links.new(sep.outputs["Blue"], math_m.inputs[0])
            nt.links.new(math_m.outputs["Value"], bsdf.inputs["Metallic"])
        else:
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    else:
        nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.88
        bsdf.inputs["Metallic"].default_value = 0.0

    if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = 0.22

    # Normal (DirectX green-down -> invert G for OpenGL Cycles!)
    n_path = TEX_DIR / f"{prefix}_N.png"
    if n_path.exists():
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.location = (-560, -340)
        tex_n.image = load_img(n_path, "Non-Color")

        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        sep_n.location = (-320, -340)
        nt.links.new(tex_n.outputs["Color"], sep_n.inputs["Color"])

        inv_g = nt.nodes.new("ShaderNodeMath")
        inv_g.operation = "SUBTRACT"
        inv_g.location = (-160, -360)
        inv_g.inputs[0].default_value = 1.0
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])

        comb_n = nt.nodes.new("ShaderNodeCombineColor")
        comb_n.location = (-10, -340)
        nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
        nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (110, -340)
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))

    # Keep ONLY SM_CookingManual_Closed visible
    book = bpy.data.objects.get("SM_CookingManual_Closed")
    if not book:
        raise RuntimeError("SM_CookingManual_Closed not found in CookingManual_Master.blend!")

    for obj in list(bpy.data.objects):
        if obj != book:
            bpy.data.objects.remove(obj, do_unlink=True)

    # Wire full PBR nodes matching UE5 materials
    mat_specs = {
        "CookingCover":     ("T_CookingManual_Cover",     0.95, 0.92, 0.0,  0.14),
        "CookingBronze":    ("T_CookingManual_Bronze",    0.85, 0.86, 0.06, 0.0),
        "CookingPageEdges": ("T_CookingManual_PageEdges", 0.70, 1.00, 0.0,  0.0),
        "CookingRibbon":    ("T_CookingManual_Ribbon",    0.75, 0.96, 0.0,  0.0),
    }
    for m in book.data.materials:
        if m and m.name in mat_specs:
            build_pbr_material(m, *mat_specs[m.name])

    # Pose book dead-upright matching ue_alchemy_spellbook.png:
    # Raw mesh: Front cover faces +Z, top = +Y, spine = -X, clasp = +X, ribbons = -Y.
    # Rotate X = +90 deg -> Front faces -Y, top = +Z, spine = -X!
    # Yaw Z = +16.5 deg -> shows thick 5-rib leather spine on left + crisp front cover + bronze clasp on right!
    book.location = (0.0, 0.0, 0.0)
    book.rotation_mode = "XYZ"
    book.rotation_euler = Euler((math.radians(90.0), 0.0, math.radians(16.5)), "XYZ")
    bpy.context.view_layer.update()

    # Compute world-space bounding box of posed book
    corners = [book.matrix_world @ Vector(c) for c in book.bound_box]
    bmin = Vector((min(v.x for v in corners), min(v.y for v in corners), min(v.z for v in corners)))
    bmax = Vector((max(v.x for v in corners), max(v.y for v in corners), max(v.z for v in corners)))
    center = 0.5 * (bmin + bmax)
    size = bmax - bmin
    print(f"Posed book bbox: min={bmin}, max={bmax}, size={size}, center={center}")

    # Shift book so center sits cleanly at origin
    book.location -= center
    bpy.context.view_layer.update()

    # Recompute exact height/width for tight, balanced 2x2 inventory framing (~90% vertical fill)
    corners = [book.matrix_world @ Vector(c) for c in book.bound_box]
    max_x = max(abs(v.x) for v in corners)
    max_z = max(abs(v.z) for v in corners)
    min_y = min(v.y for v in corners)

    # Studio Camera (85mm crisp telephoto portrait lens — virtually zero keystoning, ultra-sharp icon!)
    cam_data = bpy.data.cameras.new("IconCam")
    cam_data.lens = 85.0
    cam_data.sensor_width = 36.0
    cam_obj = bpy.data.objects.new("IconCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)

    half_fov = math.atan((cam_data.sensor_width * 0.5) / cam_data.lens)
    req_half = max(max_x, max_z) / 0.905  # ~90.5% fill with balanced 4.7% margin all around
    cam_dist = req_half / math.tan(half_fov) + abs(min_y) * 0.45
    cam_obj.location = Vector((-0.4, -cam_dist, 0.35))
    aim_target = Vector((0.0, 0.0, -0.20))
    direction = aim_target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj

    # Rich Warm Museum Studio Lighting (deep oiled caramel leather, burnished 24K gold leaf, zero blown-out spine!)
    def add_area_light(name: str, loc: tuple[float, float, float], target: tuple[float, float, float],
                       energy: float, color: tuple[float, float, float], size_x: float, size_y: float) -> None:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.shape = "RECTANGLE"
        ld.size = size_x
        ld.size_y = size_y
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(lo)

    # Warm key from front-upper-right (grazes leather embossing + hits gold leaf & clasp without bleaching left spine!)
    add_area_light("KeyLight", (24.0, -38.0, 26.0), (0.0, 0.0, 0.0), 34000.0, (1.0, 0.92, 0.78), 28.0, 28.0)
    # Soft warm-amber fill from front-left (illuminates spine ribs richly without grazing specular blowout)
    add_area_light("SpineFill", (-28.0, -34.0, 8.0), (-4.0, 0.0, 0.0), 16500.0, (1.0, 0.90, 0.76), 24.0, 32.0)
    # Subtle lower warm bounce to reveal silk ribbon tails & bottom rivets
    add_area_light("BottomFill", (0.0, -36.0, -24.0), (0.0, 0.0, -6.0), 9000.0, (0.95, 0.90, 0.84), 30.0, 18.0)
    # Crisp subtle rim behind left spine to separate silhouette cleanly against dark inventory cells
    add_area_light("RimSpine", (-24.0, 22.0, 10.0), (-8.0, 0.0, 0.0), 14000.0, (1.0, 0.86, 0.64), 14.0, 34.0)

    # Subtle neutral ambient studio world (transparent background!)
    scene = bpy.context.scene
    if not scene.world:
        scene.world = bpy.data.worlds.new("StudioWorld")
    scene.world.use_nodes = True
    wnt = scene.world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.24, 0.19, 0.15, 1.0)
    wbg.inputs["Strength"].default_value = 0.42
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Cycles CPU high-craft icon settings
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 128
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.film_transparent = True

    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.12

    scene.render.filepath = str(OUT_MASTER)
    bpy.ops.render.render(write_still=True)

    shutil.copy2(OUT_MASTER, OUT_GAME)
    if QA_OUT:
        shutil.copy2(OUT_MASTER, QA_OUT)
    print(f"ICON_OK master={OUT_MASTER} game={OUT_GAME}")


if __name__ == "__main__":
    main()
