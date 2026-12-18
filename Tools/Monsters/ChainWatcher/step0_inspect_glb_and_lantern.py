import os
import json
import math
import bpy
import bmesh
from mathutils import Vector

RAW_GLB = r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/Raw/Meshy_AI_The_Watcher_of_Chains_20261216_texture_remesh_quad.glb"
LANTERN_BLEND = r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V3_ScratchRobe/LanternHusk_Master_V3.blend"
OUT_DIR = r"F:/FPSGAMEData/ArtReviews/ChainWatcher/V1_RawInspect"
TEX_OUT = r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/Raw/ExtractedTextures"
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(TEX_OUT, exist_ok=True)

report = {"lantern_husk": {}, "raw_glb": {}}

# -------------------------------------------------------------------------
# 1. Inspect LanternHusk_Master_V3.blend
# -------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=LANTERN_BLEND)
lh_objs = []
for obj in bpy.data.objects:
    info = {"name": obj.name, "type": obj.type}
    if obj.type == "MESH":
        me = obj.data
        bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        xs = [v.x for v in bb]; ys = [v.y for v in bb]; zs = [v.z for v in bb]
        info.update({
            "verts": len(me.vertices),
            "faces": len(me.polygons),
            "mats": [m.name if m else None for m in me.materials],
            "bbox_min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
            "bbox_max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
            "size": [round(max(xs)-min(xs), 4), round(max(ys)-min(ys), 4), round(max(zs)-min(zs), 4)],
            "vgroups": [vg.name for vg in obj.vertex_groups][:25],
        })
    elif obj.type == "ARMATURE":
        info["bones"] = [b.name for b in obj.data.bones]
        info["bone_count"] = len(obj.data.bones)
        info["unit_scale"] = bpy.context.scene.unit_settings.scale_length
    lh_objs.append(info)
report["lantern_husk"]["objects"] = lh_objs
report["lantern_husk"]["unit_scale"] = bpy.context.scene.unit_settings.scale_length

# -------------------------------------------------------------------------
# 2. Inspect Raw Meshy GLB
# -------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=RAW_GLB)

glb_meshes = []
all_bb = []
for obj in bpy.data.objects:
    if obj.type == "MESH":
        bpy.context.view_layer.update()
        me = obj.data
        bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        all_bb.extend(bb)
        xs = [v.x for v in bb]; ys = [v.y for v in bb]; zs = [v.z for v in bb]

        # Connected components count
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        visited = set()
        islands = []
        for v in bm.verts:
            if v.index in visited:
                continue
            stack = [v]
            visited.add(v.index)
            comp = []
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for e in cur.link_edges:
                    ov = e.other_vert(cur)
                    if ov.index not in visited:
                        visited.add(ov.index)
                        stack.append(ov)
            wpos = [obj.matrix_world @ c.co for c in comp]
            ixs = [p.x for p in wpos]; iys = [p.y for p in wpos]; izs = [p.z for p in wpos]
            islands.append({
                "verts": len(comp),
                "min": [round(min(ixs), 4), round(min(iys), 4), round(min(izs), 4)],
                "max": [round(max(ixs), 4), round(max(iys), 4), round(max(izs), 4)],
            })
        islands.sort(key=lambda d: d["verts"], reverse=True)
        bm.free()

        glb_meshes.append({
            "name": obj.name,
            "verts": len(me.vertices),
            "faces": len(me.polygons),
            "uv_layers": [u.name for u in me.uv_layers],
            "mats": [m.name if m else None for m in me.materials],
            "bbox_min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
            "bbox_max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
            "size": [round(max(xs)-min(xs), 4), round(max(ys)-min(ys), 4), round(max(zs)-min(zs), 4)],
            "island_count": len(islands),
            "top_islands": islands[:15],
        })

# Save embedded images
img_list = []
for img in bpy.data.images:
    if img.size[0] > 0:
        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in img.name)
        if not safe.lower().endswith(".png"):
            safe += ".png"
        out_p = os.path.join(TEX_OUT, safe)
        img.filepath_raw = out_p
        img.file_format = "PNG"
        try:
            img.save()
            img_list.append({"name": img.name, "size": list(img.size), "colorspace": img.colorspace_settings.name, "saved": out_p})
        except Exception as e:
            img_list.append({"name": img.name, "size": list(img.size), "err": str(e)})

report["raw_glb"]["meshes"] = glb_meshes
report["raw_glb"]["images"] = img_list

# Compute combined bounds
gxs = [v.x for v in all_bb]; gys = [v.y for v in all_bb]; gzs = [v.z for v in all_bb]
gmin = Vector((min(gxs), min(gys), min(gzs)))
gmax = Vector((max(gxs), max(gys), max(gzs)))
gsize = gmax - gmin
gcenter = (gmin + gmax) * 0.5
report["raw_glb"]["combined_min"] = [round(gmin.x, 4), round(gmin.y, 4), round(gmin.z, 4)]
report["raw_glb"]["combined_max"] = [round(gmax.x, 4), round(gmax.y, 4), round(gmax.z, 4)]
report["raw_glb"]["combined_size"] = [round(gsize.x, 4), round(gsize.y, 4), round(gsize.z, 4)]

with open(os.path.join(OUT_DIR, "step0_inspect_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

# -------------------------------------------------------------------------
# 3. Render 6 inspection views (EEVEE Next / Cycles CPU fast)
# -------------------------------------------------------------------------
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 900
scene.render.resolution_y = 900
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"

world = bpy.data.worlds.new("InspectWorld")
scene.world = world
world.use_nodes = True
bg_node = world.node_tree.nodes.get("Background")
if bg_node:
    bg_node.inputs[0].default_value = (0.08, 0.09, 0.11, 1.0)
    bg_node.inputs[1].default_value = 0.8

# Studio 3-point lights
def add_light(name, ltype, loc, rot_target, energy, size=2.0, color=(1,1,1)):
    ld = bpy.data.lights.new(name, ltype)
    ld.energy = energy
    ld.color = color
    if ltype == "AREA":
        ld.size = size
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    direction = Vector(rot_target) - Vector(loc)
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

H = max(gsize.z, 1.0)
add_light("Key", "AREA", (gcenter.x + H*1.2, gcenter.y - H*1.6, gcenter.z + H*0.8), gcenter, 180 * H*H, H*0.9, (1.0, 0.98, 0.95))
add_light("Fill", "AREA", (gcenter.x - H*1.5, gcenter.y - H*1.0, gcenter.z + H*0.3), gcenter, 70 * H*H, H*1.1, (0.82, 0.90, 1.0))
add_light("Rim", "AREA", (gcenter.x, gcenter.y + H*1.8, gcenter.z + H*0.9), gcenter, 140 * H*H, H*0.8, (0.95, 0.97, 1.0))
add_light("BackKey", "AREA", (gcenter.x - H*0.8, gcenter.y + H*1.5, gcenter.z + H*0.4), gcenter, 90 * H*H, H*0.9, (1.0, 0.97, 0.94))

# Ground plane
bpy.ops.mesh.primitive_plane_add(size=H*6, location=(gcenter.x, gcenter.y, gmin.z))
fl = bpy.context.active_object
fmat = bpy.data.materials.new("FloorMat")
fmat.use_nodes = True
fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.14, 0.15, 0.17, 1.0)
fmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.75
fl.data.materials.append(fmat)

cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 50
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

def render_shot(fname, loc, target, lens=50):
    cam_data.lens = lens
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(OUT_DIR, fname)
    bpy.ops.render.render(write_still=True)

# Note: glTF typically imports facing -Y (front is -Y, character's right hand is -X).
# Render Front (-Y), 3/4 Front-Right (-X,-Y), Back (+Y), Right Side (-X), Head closeup, Right-Hand/Lantern closeup
render_shot("01_front_negY.png", (gcenter.x, gcenter.y - H*2.15, gcenter.z), gcenter, 50)
render_shot("02_front34_negXnegY.png", (gcenter.x - H*1.45, gcenter.y - H*1.65, gcenter.z + H*0.05), gcenter, 50)
render_shot("03_back_posY.png", (gcenter.x, gcenter.y + H*2.15, gcenter.z), gcenter, 50)
render_shot("04_side_negX.png", (gcenter.x - H*2.15, gcenter.y, gcenter.z), gcenter, 50)

# Head macro
head_tgt = Vector((gcenter.x, gcenter.y, gmin.z + H*0.86))
render_shot("05_head_macro.png", (gcenter.x - H*0.25, gcenter.y - H*0.75, head_tgt.z + H*0.03), head_tgt, 65)

# Lower-right hand & lantern blob macro (character right side = -X in -Y facing, also render +X just in case)
hand_tgt_negX = Vector((gmin.x + gsize.x*0.22, gcenter.y, gmin.z + H*0.30))
render_shot("06_hand_lantern_negX.png", (hand_tgt_negX.x - H*0.55, hand_tgt_negX.y - H*0.95, hand_tgt_negX.z + H*0.08), hand_tgt_negX, 55)

print("STEP0_INSPECT_DONE")
