"""Prism Handstop Concept R1 (PRX-7H) | Blender Cycles Studio Renderer (Hero, Ortho, Legacy Comparison, Macros)."""
from pathlib import Path
import sys
import bpy, bmesh, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True

def aim(cam, loc, tgt, lens=55.0):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 1.0
    cam.data.clip_end = 5000.0

def add_area(sc, name, loc, tgt, energy, sx, sy, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy; ld.shape = 'RECTANGLE'; ld.size = sx; ld.size_y = sy; ld.color = color
    ob = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob

def load_legacy_obj_mm(col, obj_path):
    """Load UE StaticMeshExporterOBJ (x_ue, z_ue, y_ue) in cm -> Blender mm (+X fwd, +Y port, +Z up)."""
    verts, faces = [], []
    with open(obj_path, 'r', encoding='utf-8', errors='ignore') as fh:
        for line in fh:
            if line.startswith('v '):
                p = line.split()
                # UE cm (x, y, z) = (p1, p3, p2) -> Blender mm (x, -y, z) * 10
                verts.append((float(p[1]) * 10.0, -float(p[3]) * 10.0, float(p[2]) * 10.0))
            elif line.startswith('f '):
                idx = [int(q.split('/')[0]) - 1 for q in line.split()[1:]]
                for k in range(1, len(idx) - 1):
                    faces.append((idx[0], idx[k], idx[k + 1]))
    me = bpy.data.meshes.new('Legacy_SM_PrismHandstop')
    me.from_pydata(verts, [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    m = bpy.data.materials.new('M_LegacyClay')
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.14, 0.145, 0.155, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.25
    bsdf.inputs['Roughness'].default_value = 0.58
    me.materials.append(m)
    ob = bpy.data.objects.new('Legacy_SM_PrismHandstop', me)
    col.objects.link(ob)
    return ob

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    blend_path, work_dir = Path(args[0]).resolve(), Path(args[1]).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 64
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.denoising_use_gpu = False
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = 0.45

    w = bpy.data.worlds.new('PRX_Studio')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.048, 0.054, 0.066, 1.0)
    bg.inputs['Strength'].default_value = 0.80
    sc.world = w

    ctr = Vector((0.0, 0.0, -38.2))
    add_area(sc, 'Key',   ( 118,  145,   58), ctr, 195000, 145, 115, (1.0, 0.98, 0.95))
    add_area(sc, 'Fill',  (-122, -138,   42), ctr, 165000, 145, 115, (0.90, 0.95, 1.0))
    add_area(sc, 'RimF',  ( 148,  -48,  -85), ctr, 130000, 125, 105, (0.95, 0.98, 1.0))
    add_area(sc, 'Top',   (  10,   10,  155), ctr, 135000, 135, 135, (1.0, 1.0, 1.0))
    add_area(sc, 'Under', ( -95,  100, -148), ctr, 115000, 125, 105, (0.92, 0.95, 1.0))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.image_settings.file_format = 'PNG'

    def snap(fname, loc, tgt, lens=55.0, rx=1000, ry=800, ortho_scale=None):
        sc.render.resolution_x = rx; sc.render.resolution_y = ry
        cd.type = 'ORTHO' if ortho_scale else 'PERSP'
        if ortho_scale:
            cd.ortho_scale = ortho_scale
        aim(cam, loc, tgt, lens)
        sc.render.filepath = str(work_dir / fname)
        bpy.ops.render.render(write_still=True)

    # Plate 1: Hero Dual-Angle (Port 1P 3/4 + Starboard 3/4)
    snap('p1_hero_port.png', ( 98,  126,  -18), ( 0, 0, -38), 54.0, 1000, 840)
    snap('p1_hero_stbd.png', (-98, -126,  -18), ( 0, 0, -38), 54.0, 1000, 840)

    # Plate 2: 4-View Orthographic Blueprint (Matching Reference 3-View + Port!)
    snap('p2_ortho_stbd.png', (  0, -195,  -38), ( 0, 0, -38), 50.0, 860, 760, ortho_scale=98.0)
    snap('p2_ortho_port.png', (  0,  195,  -38), ( 0, 0, -38), 50.0, 860, 760, ortho_scale=98.0)
    snap('p2_ortho_front.png',(195,    0,  -38), ( 0, 0, -38), 50.0, 860, 760, ortho_scale=98.0)
    snap('p2_ortho_top.png',  (  0,    0,  195), ( 0, 0, -38), 50.0, 860, 760, ortho_scale=84.0)

    # Plate 4: 4 Macro Detail Close-Ups
    snap('p4_mac_port_clamp.png', ( 14,   72,   -7), ( 0,  8,  -8.5), 62.0, 960, 680)
    snap('p4_mac_stbd_clamp.png', (-14,  -72,   -7), ( 0, -8,  -8.5), 62.0, 960, 680)
    snap('p4_mac_stipple.png',    ( 76,   58,  -52), ( 8,  1, -50.0), 60.0, 960, 680)
    snap('p4_mac_rail_spine.png', (-68,   48,   50), (-2,  0, -14.0), 52.0, 960, 680)

    # Plate 3: 1:1 Side-by-Side Comparison with Legacy SM_PrismHandstop (Legacy Left, PRX-7H Right when viewed from +Y!)
    leg_col = bpy.data.collections.new('LegacyCompare')
    sc.collection.children.link(leg_col)
    leg_ob = load_legacy_obj_mm(leg_col, Path(r'D:\FPS3D\FPSGAME\Work\PrismHandstop_20261220\Audit\legacy_M4_prism.obj'))
    new_obs = [o for o in bpy.data.collections['PRX7H_Concept'].objects]
    for o in new_obs:
        o.location.x -= 43.0
    leg_ob.location.x += 43.0
    snap('p3_cmp_side.png',  (  0,  225,  -38), ( 0, 0, -38), 50.0, 1280, 760, ortho_scale=178.0)
    snap('p3_cmp_3qtr.png',  ( 54,  238,   16), ( 0, 0, -38), 50.0, 1280, 760)

    print('PRX7H_RENDER_CONCEPT_DONE', flush=True)
