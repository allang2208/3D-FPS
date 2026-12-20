"""Reusable FPSGAME fish inventory art. Blender 5.1 background, no posing or mutation of the original .blends."""
from pathlib import Path
import os, math
import bpy
from mathutils import Vector
library = Path(os.getenv('FPSGAME_SOURCE_ASSETS', 'F:/FPSGAMEData/ArtProduction/SourceAssets')) / 'WorldGeneration/FishingCabin'
FRESH = library / 'R5_M4Fish_RigAnim_20261218/Blender/SK_FC_RiverTrout_RigAnim_Master.blend'
DRY = library / 'R69_SceneRodHookPolish_20261218/Blender/SM_FC_DriedHangingFish_R69.blend'
FRESHTEX = library / 'R5_M4Fish_RigAnim_20261218/Textures4K'
DRYTEX = library / 'R6_DoorYardFishUpgrade_20261218/FishProps/Textures4K'
layout = (256, 768)
variants = {'fish_stream_trout': (False, (0.85, 1.09, 1.4), 0.34, 0.2), 'fish_lake_trout': (False, (0.66, 1.05, 0.9), 0.33, 0.21), 'fish_king_trout': (False, (1.39, 0.97, 0.47), 0.28, 0.22), 'fish_salted_dried': (True, (1.17, 0.93, 0.76), 0.63, 0.74)}

def add(s, data, n, v, focus):
    o = bpy.data.objects.new(n, data)
    s.collection.objects.link(o)
    o.location = focus + Vector(v)
    o.rotation_euler = (focus - o.location).to_track_quat('-Z', 'Y').to_euler()
    return o

def finish(obj, dry, tint, rough, key):
    texbase = DRYTEX if dry else FRESHTEX
    prefix = 'T_FC_RiverTrout_Dried' if dry else 'T_FC_RiverTrout'
    mat = bpy.data.materials.new('Cuiying_Flank')
    mat.use_nodes = True
    if not obj.data.materials:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat
    g = mat.node_tree

    def node(n):
        return g.nodes.new('ShaderNode' + n)

    def tex(code, space):
        t = node('TexImage')
        t.image = bpy.data.images.load(str(texbase / (prefix + '_' + code + '.png')), check_existing=True)
        t.image.colorspace_settings.name = space
        return t.outputs['Color']
    bs = g.nodes.get('Principled BSDF')
    blend = node('MixRGB')
    blend.blend_type = 'MULTIPLY'
    blend.inputs[0].default_value = 1.0
    blend.inputs[2].default_value = (*tint, 1.0)
    g.links.new(tex('BC', 'sRGB'), blend.inputs[1])
    color = blend.outputs[0]
    if not dry:
        source = node('TexCoord').outputs['Generated']
        separate = node('SeparateXYZ')
        g.links.new(source, separate.inputs[0])
        grad = node('ValToRGB')
        r = grad.color_ramp
        r.elements[0].position = 0.26
        r.elements[0].color = (1.16, 1.12, 1.04, 1)
        r.elements[1].position = 0.77
        r.elements[1].color = {'fish_stream_trout': (0.145, 0.255, 0.36, 1), 'fish_lake_trout': (0.025, 0.28, 0.265, 1), 'fish_king_trout': (0.54, 0.19, 0.042, 1)}[key]
        r.elements.new(0.51).color = {'fish_stream_trout': (0.94, 1.0, 1.08, 1), 'fish_lake_trout': (0.51, 0.92, 0.87, 1), 'fish_king_trout': (1.25, 0.97, 0.46, 1)}[key]
        g.links.new(separate.outputs[2], grad.inputs[0])
        lum = node('MixRGB')
        lum.blend_type = 'MULTIPLY'
        lum.inputs[0].default_value = 1
        g.links.new(color, lum.inputs[1])
        g.links.new(grad.outputs[0], lum.inputs[2])
        dots = node('TexVoronoi')
        dots.voronoi_dimensions = '2D'
        xy = node('CombineXYZ')
        g.links.new(separate.outputs[0], xy.inputs[0])
        scale = node('Math')
        scale.operation = 'MULTIPLY'
        scale.inputs[1].default_value = 0.345
        g.links.new(separate.outputs[2], scale.inputs[0])
        g.links.new(scale.outputs[0], xy.inputs[1])
        g.links.new(xy.outputs[0], dots.inputs['Vector'])
        dots.inputs['Scale'].default_value = {'fish_stream_trout': 39, 'fish_lake_trout': 32, 'fish_king_trout': 30}[key]
        dots.inputs['Randomness'].default_value = 1.0
        edge = node('ValToRGB')
        edge.color_ramp.elements[0].position = 0.075
        edge.color_ramp.elements[1].position = 0.15 if 'king' not in key else 0.19
        edge.color_ramp.elements[0].color = (1, 1, 1, 1)
        edge.color_ramp.elements[1].color = (0, 0, 0, 1)
        g.links.new(dots.outputs['Distance'], edge.inputs[0])
        mask = node('MapRange')
        mask.inputs[1].default_value = 0.42
        mask.inputs[2].default_value = 0.6
        g.links.new(separate.outputs[2], mask.inputs[0])
        density = node('Math')
        density.operation = 'MULTIPLY'
        g.links.new(edge.outputs[0], density.inputs[0])
        g.links.new(mask.outputs[0], density.inputs[1])
        axial = node('ValToRGB')
        axial.color_ramp.elements[0].position = 0.12
        axial.color_ramp.elements[1].position = 0.22
        axial.color_ramp.elements.new(0.7).color = (1, 1, 1, 1)
        axial.color_ramp.elements.new(0.77).color = (0, 0, 0, 1)
        g.links.new(separate.outputs[0], axial.inputs[0])
        intensity = node('Math')
        intensity.operation = 'MULTIPLY'
        g.links.new(density.outputs[0], intensity.inputs[0])
        g.links.new(axial.outputs[0], intensity.inputs[1])
        markings = node('MixRGB')
        markings.inputs[2].default_value = {'fish_stream_trout': (0.021, 0.027, 0.041, 1), 'fish_lake_trout': (0.185, 0.27, 0.15, 1), 'fish_king_trout': (0.18, 0.04, 0.008, 1)}[key]
        g.links.new(intensity.outputs[0], markings.inputs[0])
        g.links.new(lum.outputs[0], markings.inputs[1])
        color = markings.outputs[0]
    g.links.new(color, bs.inputs['Base Color'])
    normal = node('NormalMap')
    normal.inputs[0].default_value = 0.9 if dry else 0.78
    g.links.new(tex('N_GL', 'Non-Color'), normal.inputs['Color'])
    g.links.new(normal.outputs[0], bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = 0.04 if dry else 0.16
    bs.inputs['Coat Weight'].default_value = 0 if dry else 0.19
    if dry:
        h = obj.data.materials[1]
        h.use_nodes = True
        hg = h.node_tree
        hb = hg.nodes.get('Principled BSDF')
        hb.inputs['Base Color'].default_value = (0.31, 0.158, 0.063, 1.0)
        hb.inputs['Roughness'].default_value = 0.85
        n = hg.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = 230.0
        bump = hg.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.38
        bump.inputs['Distance'].default_value = 0.0004
        hg.links.new(n.outputs[0], bump.inputs['Height'])
        hg.links.new(bump.outputs[0], hb.inputs['Normal'])

def author(out, selection=None):
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    paths = {}
    for key, (dry, tint, rough, exposure) in variants.items():
        if selection and key not in selection:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        s = bpy.context.scene
        with bpy.data.libraries.load(str(DRY if dry else FRESH), link=False) as (src, dst):
            dst.objects = list(src.objects)
        obj = next((o for o in dst.objects if o and o.type == 'MESH' and ('Fish' in o.name or 'RiverTrout' in o.name)))
        obj.parent = None
        obj.modifiers.clear()
        obj.animation_data_clear()
        obj.location = (0, 0, 0)
        obj.scale = (1, 1, 1)
        obj.rotation_mode = 'XYZ'
        # Both source meshes use the same side view. Fresh snout is +X, cured snout is -Z.
        obj.rotation_euler = (0.0, math.pi if dry else -math.pi / 2, 0.0)
        obj.hide_render = False
        s.collection.objects.link(obj)
        finish(obj, dry, tint, rough, key)
        bpy.context.view_layer.update()
        verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
        # Align the snout to the middle of the tail fork, excluding the rope.
        body = {j for face in obj.data.polygons if face.material_index == 0 for j in face.vertices}
        zmin = min((verts[j].z for j in body))
        zmax = max((verts[j].z for j in body))

        def midline(jaw):
            band = [verts[j].x for j in body if (zmax - verts[j].z if jaw else verts[j].z - zmin) < (zmax - zmin) * 0.057]
            return (min(band) + max(band)) * 0.5
        obj.rotation_euler.y -= math.atan2(midline(True) - midline(False), 0.943 * (zmax - zmin))
        bpy.context.view_layer.update()
        verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
        lo = Vector([min((p[i] for p in verts)) for i in range(3)])
        hi = Vector([max((p[i] for p in verts)) for i in range(3)])
        mid = (lo + hi) / 2
        span = hi - lo
        cam = bpy.data.cameras.new('Orthographic inventory 1x3')
        cam.type = 'ORTHO'
        # Uniform fit, including every fin and the optional dried-fish cord.
        cam.ortho_scale = max(span.z / 0.905, span.x * 3 / 0.885)
        s.camera = add(s, cam, 'Flank', (0.0, -2.0, 0.0), mid)
        s.world = bpy.data.worlds.new('Studio')
        s.world.color = (0.21, 0.22, 0.23)
        for label, v, E, sz, col in [('Softbox', (-0.45, -0.47, 0.51), 7.9, 0.41, (1.0, 0.95, 0.85)), ('Belly', (0.47, -0.34, 0.08), 3.3, 0.38, (0.84, 0.94, 1.0)), ('Back edge', (-0.24, 0.24, 0.46), 13.0, 0.28, (1.0, 0.94, 0.8)), ('Tail', (0.13, -0.14, -0.51), 1.6, 0.25, (0.88, 0.91, 1.0))]:
            light = bpy.data.lights.new(label, 'AREA')
            light.energy = E
            light.size = sz
            light.color = col
            add(s, light, label, v, mid)
        s.render.engine = 'CYCLES'
        s.cycles.samples = 32
        s.cycles.max_bounces = 4
        s.cycles.use_denoising = True
        s.render.resolution_x, s.render.resolution_y = layout
        s.render.resolution_percentage = 100
        s.render.pixel_aspect_x = s.render.pixel_aspect_y = 1
        s.render.threads_mode = 'FIXED'
        s.render.threads = 4
        s.render.film_transparent = True
        s.render.image_settings.file_format = 'PNG'
        s.render.image_settings.color_mode = 'RGBA'
        s.render.image_settings.color_depth = '8'
        s.view_settings.view_transform = 'AgX'
        s.view_settings.look = 'AgX - Medium High Contrast'
        s.view_settings.exposure = exposure
        s.render.filepath = str(out / (key + '.png'))
        bpy.ops.render.render(write_still=True)
        paths[key + '.png'] = s.render.filepath
        print('FISHGRID', key, obj.name, 'bounds', tuple(span), 'orthographic', cam.ortho_scale, flush=True)
    return paths
if __name__ == '__main__':
    import sys
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if not args:
        raise SystemExit("Pass -- <absolute output folder under the current work batch>")
    author(Path(args[0]).resolve())
