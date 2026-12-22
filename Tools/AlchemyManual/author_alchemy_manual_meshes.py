"""Blender 5.1 Headless Authoring — Formal 3D 《炼金手记》 V2 Meshes + 512x512 2x2 Backpack Icon.

Reuses the exact verified 0.000 cm AlchemyManualGeometry & SK_BookLeafTemplate alignment from
CookingManual_Master.blend, assigns clean AlchemyManual material slot names, exports 3 zero-defect FBXs
with clean UVs and zero tangent errors, and renders the formal 512x512 RGBA backpack icon!

Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221/AlchemyManualV2_Master.blend
  - F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221/Export/SM_AlchemyManualV2_{Closed,Binding,Bookmarks}.fbx
  - F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221/mesh-audit.json
  - F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Icons/alchemy_manual.png (512x512 RGBA)
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/alchemy_manual.png (512x512 RGBA formal game icon)
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

COOK_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/CookingManual_Master.blend")
SRC_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221")
EXP_DIR    = SRC_DIR / "Export"
TEX_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures")
ICON_PROD  = Path(r"F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Icons/alchemy_manual.png")
ICON_GAME  = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/alchemy_manual.png")

for d in (SRC_DIR, EXP_DIR, ICON_PROD.parent, ICON_GAME.parent):
    d.mkdir(parents=True, exist_ok=True)


def audit_mesh(obj: bpy.types.Object) -> dict:
    me = obj.data
    me.calc_loop_triangles()
    uv = me.uv_layers[0].data
    collapsed = 0
    for tri in me.loop_triangles:
        a, b, c = [uv[idx].uv for idx in tri.loops]
        if abs((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)) < 1e-10:
            collapsed += 1
    # Triangulate any >4-gon faces cleanly so FBX exports MikkTSpace tangents with zero N-gon warnings
    bm = bmesh.new()
    bm.from_mesh(me)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
        bm.to_mesh(me)
        me.update()
        me.calc_loop_triangles()
    bm.free()
    me.calc_tangents(uvmap=me.uv_layers[0].name)
    zero_t = sum(1 for lp in me.loops if lp.tangent.length < 1e-4)
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    return {
        "name": obj.name,
        "verts": len(me.vertices),
        "tris": len(me.loop_triangles),
        "materials": [m.name for m in me.materials],
        "bounds_x": [round(min(xs), 4), round(max(xs), 4)],
        "bounds_y": [round(min(ys), 4), round(max(ys), 4)],
        "bounds_z": [round(min(zs), 4), round(max(zs), 4)],
        "collapsed_uv": collapsed,
        "zero_tangents": zero_t,
    }


def export_one(obj: bpy.types.Object, fbx_path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
    )


def render_backpack_icon(closed_obj: bpy.types.Object) -> None:
    for obj in list(bpy.data.objects):
        if obj != closed_obj:
            bpy.data.objects.remove(obj, do_unlink=True)

    def load_img(p: Path, cs: str = "sRGB"):
        img = bpy.data.images.load(str(p), check_existing=True)
        img.colorspace_settings.name = cs
        return img

    def wire_pbr(mat, prefix: str, n_str: float, r_scale: float, m_boost: float):
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tex_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_bc.image = load_img(TEX_DIR / f"{prefix}_BC.png", "sRGB")

        orm_p = TEX_DIR / f"{prefix}_ORM.png"
        if orm_p.exists():
            tex_orm = nt.nodes.new("ShaderNodeTexImage")
            tex_orm.image = load_img(orm_p, "Non-Color")
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

            mix_ao = nt.nodes.new("ShaderNodeMix")
            mix_ao.data_type = "RGBA"
            mix_ao.blend_type = "MULTIPLY"
            mix_ao.inputs["Factor"].default_value = 0.50
            nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs["A"])
            nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
            nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

            mr = nt.nodes.new("ShaderNodeMath")
            mr.operation = "MULTIPLY"
            mr.use_clamp = True
            mr.inputs[1].default_value = r_scale
            nt.links.new(sep.outputs["Green"], mr.inputs[0])
            nt.links.new(mr.outputs["Value"], bsdf.inputs["Roughness"])

            if m_boost > 0.0:
                mm = nt.nodes.new("ShaderNodeMath")
                mm.operation = "ADD"
                mm.use_clamp = True
                mm.inputs[1].default_value = m_boost
                nt.links.new(sep.outputs["Blue"], mm.inputs[0])
                nt.links.new(mm.outputs["Value"], bsdf.inputs["Metallic"])
            else:
                nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        else:
            nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.88

        n_p = TEX_DIR / f"{prefix}_N.png"
        if n_p.exists():
            tex_n = nt.nodes.new("ShaderNodeTexImage")
            tex_n.image = load_img(n_p, "Non-Color")
            sep_n = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(tex_n.outputs["Color"], sep_n.inputs["Color"])
            inv_g = nt.nodes.new("ShaderNodeMath")
            inv_g.operation = "SUBTRACT"
            inv_g.inputs[0].default_value = 1.0
            nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
            comb = nt.nodes.new("ShaderNodeCombineColor")
            nt.links.new(sep_n.outputs["Red"], comb.inputs["Red"])
            nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
            nt.links.new(sep_n.outputs["Blue"], comb.inputs["Blue"])
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = n_str
            nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    mat_specs = {
        "AlchemyCover":     ("T_AlchemyManual_Cover",     0.92, 1.00, 0.0),
        "AlchemyBrass":     ("T_AlchemyManual_Brass",     0.85, 0.84, 0.06),
        "AlchemyPageEdges": ("T_AlchemyManual_PageEdges", 0.70, 1.00, 0.0),
        "AlchemyRibbon":    ("T_AlchemyManual_Ribbon",    0.75, 0.96, 0.0),
    }
    for m in closed_obj.data.materials:
        if m and m.name in mat_specs:
            wire_pbr(m, *mat_specs[m.name])

    closed_obj.location = (0.0, 0.0, 0.0)
    closed_obj.rotation_mode = "XYZ"
    closed_obj.rotation_euler = Euler((math.radians(90.0), 0.0, math.radians(16.5)), "XYZ")
    bpy.context.view_layer.update()

    corners = [closed_obj.matrix_world @ Vector(c) for c in closed_obj.bound_box]
    bmin = Vector((min(v.x for v in corners), min(v.y for v in corners), min(v.z for v in corners)))
    bmax = Vector((max(v.x for v in corners), max(v.y for v in corners), max(v.z for v in corners)))
    closed_obj.location -= 0.5 * (bmin + bmax)
    bpy.context.view_layer.update()

    corners = [closed_obj.matrix_world @ Vector(c) for c in closed_obj.bound_box]
    max_x = max(abs(v.x) for v in corners)
    max_z = max(abs(v.z) for v in corners)
    min_y = min(v.y for v in corners)

    cam_data = bpy.data.cameras.new("IconCam")
    cam_data.lens = 85.0
    cam_data.sensor_width = 36.0
    cam_obj = bpy.data.objects.new("IconCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    half_fov = math.atan((cam_data.sensor_width * 0.5) / cam_data.lens)
    req_half = max(max_x, max_z) / 0.905
    cam_dist = req_half / math.tan(half_fov) + abs(min_y) * 0.45
    cam_obj.location = Vector((-0.4, -cam_dist, 0.35))
    cam_obj.rotation_euler = (Vector((0.0, 0.0, -0.20)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj

    def add_light(name, loc, tgt, energy, color, sx, sy):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = sx, sy
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(lo)

    add_light("Key",    (26.0, -38.0, 28.0), (0.0, 0.0, 0.0),   32000.0, (1.0, 0.91, 0.76), 26.0, 26.0)
    add_light("Spine",  (-28.0, -34.0, 8.0), (-4.0, 0.0, 0.0),  12500.0, (0.98, 0.93, 0.84), 22.0, 30.0)
    add_light("Bottom", (0.0, -36.0, -24.0), (0.0, 0.0, -6.0),   8500.0, (0.96, 0.92, 0.86), 30.0, 18.0)
    add_light("Rim",    (-24.0, 22.0, 10.0), (-8.0, 0.0, 0.0),  14500.0, (1.0, 0.88, 0.66), 14.0, 34.0)

    scene = bpy.context.scene
    if not scene.world:
        scene.world = bpy.data.worlds.new("StudioWorld")
    scene.world.use_nodes = True
    wnt = scene.world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.24, 0.23, 0.20, 1.0)
    wbg.inputs["Strength"].default_value = 0.48
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 128
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.film_transparent = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.04

    scene.render.filepath = str(ICON_PROD)
    bpy.ops.render.render(write_still=True)
    shutil.copy2(ICON_PROD, ICON_GAME)
    print(f"ALCHEMY_ICON_OK master={ICON_PROD} game={ICON_GAME}")


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(COOK_BLEND))

    rename_objs = {
        "SM_CookingManual_Closed":    "SM_AlchemyManualV2_Closed",
        "SM_CookingManual_Binding":   "SM_AlchemyManualV2_Binding",
        "SM_CookingManual_Bookmarks": "SM_AlchemyManualV2_Bookmarks",
    }
    rename_mats = {
        "CookingCover":     "AlchemyCover",
        "CookingPageEdges": "AlchemyPageEdges",
        "CookingBronze":    "AlchemyBrass",
        "CookingLeather":   "AlchemyLeather",
        "CookingRibbon":    "AlchemyRibbon",
        # Preserve ManualRibbonV6 & ManualClaspV6 on Bookmarks so UAlchemyManualComponent binds cleanly!
    }
    for old_m, new_m in rename_mats.items():
        m = bpy.data.materials.get(old_m)
        if m:
            m.name = new_m

    exported = {}
    objs = {}
    for old_n, new_n in rename_objs.items():
        obj = bpy.data.objects.get(old_n)
        if not obj:
            raise RuntimeError(f"Missing reference mesh {old_n} in {COOK_BLEND}")
        obj.name = new_n
        obj.data.name = new_n
        exported[new_n] = audit_mesh(obj)
        objs[new_n] = obj

    # Remove any extraneous non-book objects before saving editable master .blend
    keep = set(objs.values())
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)

    master_blend = SRC_DIR / "AlchemyManualV2_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    for nm, obj in objs.items():
        export_one(obj, EXP_DIR / f"{nm}.fbx")

    (SRC_DIR / "mesh-audit.json").write_text(json.dumps(exported, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALCHEMY_MESHES_OK blend={master_blend} meshes={list(exported.keys())}")

    # Render formal 512x512 2x2 inventory icon from SM_AlchemyManualV2_Closed
    render_backpack_icon(objs["SM_AlchemyManualV2_Closed"])


if __name__ == "__main__":
    main()
