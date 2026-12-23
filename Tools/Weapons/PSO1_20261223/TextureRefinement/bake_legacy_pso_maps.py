"""Bake exact 4096x4096 3D spatial (XYZ), Normal, Cycles Cavity AO, and Edge Curvature maps
directly from the UNTOUCHED legacy PSO-1 mesh (PSO1_AKM_Editable.blend) in its exact SourceUV (UV0)!
Zero mesh vertices are modified — purely extracts 3D-locked UV guide maps for 4K PBR texture synthesis.

Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/PSO1_20261223/TextureRefinement/bake_legacy_pso_maps.py -- <work-dir>
"""
import bpy, bmesh, math, sys, time
import numpy as np
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
work = Path(args[0]).resolve()
work.mkdir(parents=True, exist_ok=True)
t0 = time.time()

bpy.ops.wm.open_mainfile(filepath=r'D:\FPS3D\FPSGAME\SourceAssets\PSO1Russian20260923\PSO1_AKM_Editable.blend')
scene = bpy.context.scene

# Keep ONLY legacy PSO_ScopeBody + PSO_ScopeMount (zero edits to any vertex or UV!)
keep = {'PSO_ScopeBody', 'PSO_ScopeMount'}
for o in list(bpy.data.objects):
    if o.name not in keep:
        bpy.data.objects.remove(o, do_unlink=True)

# Join copies solely in memory for simultaneous Cycles AO baking (we never save over the source .blend!)
obs = [bpy.data.objects['PSO_ScopeBody'], bpy.data.objects['PSO_ScopeMount']]
for idx, o in enumerate(obs):
    o.hide_viewport = False
    o.hide_render = False
    # Ensure UV0 ('SourceUV') is active!
    o.data.uv_layers.active_index = 0

# 1) Bake 4096x4096 Cycles Raytraced Cavity AO + 3D Position/Normal/PartID via fast rasterization!
RES = 4096
bpy.ops.object.select_all(action='DESELECT')
for o in obs:
    o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]

# Store per-object PartID (0 = Body, 1 = Mount) as vertex color before joining so we know exact body vs mount pixels!
for idx, o in enumerate(obs):
    ca = o.data.color_attributes.new(name='PartMask', type='BYTE_COLOR', domain='CORNER')
    col = (1.0, 0.0, 0.0, 1.0) if idx == 1 else (0.0, 0.0, 0.0, 1.0)
    for d in ca.data:
        d.color = col

bpy.ops.object.join()
merged = bpy.context.view_layer.objects.active
me = merged.data

# Compute smooth vertex convexity (edge sharpness/curvature) directly on the legacy 3D mesh!
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
v_conv = np.zeros(len(bm.verts), dtype='f')
v_conc = np.zeros(len(bm.verts), dtype='f')
mw = merged.matrix_world
for e in bm.edges:
    if len(e.link_faces) == 2:
        f0, f1 = e.link_faces[0], e.link_faces[1]
        n0, n1 = f0.normal, f1.normal
        ang = n0.angle(n1, 0.0)
        if ang > 0.12:
            # Convex if edge midpoint is above face centroid plane along normal
            c_mid = 0.5 * (f0.calc_center_median() + f1.calc_center_median())
            e_mid = 0.5 * (e.verts[0].co + e.verts[1].co)
            n_avg = (n0 + n1)
            sgn = (e_mid - c_mid).dot(n_avg)
            val = min(1.0, ang / 1.45)
            for v in e.verts:
                if sgn > 0:
                    v_conv[v.index] = max(v_conv[v.index], val)
                else:
                    v_conc[v.index] = max(v_conc[v.index], val)
bm.free()

# Triangulate a temporary mesh copy to export exact UV0 triangles + 3D world pos (mm) + normal + PartID + curvature
deps = bpy.context.evaluated_depsgraph_get()
me_tri = me.copy()
bm2 = bmesh.new(); bm2.from_mesh(me_tri)
bmesh.ops.triangulate(bm2, faces=list(bm2.faces))
bm2.to_mesh(me_tri); bm2.free()

uv_layer = me_tri.uv_layers[0].data
pm_layer = me_tri.color_attributes['PartMask'].data
n_tris = len(me_tri.polygons)
tri_uv   = np.zeros((n_tris, 3, 2), dtype='f')
tri_pos  = np.zeros((n_tris, 3, 3), dtype='f')
tri_nrm  = np.zeros((n_tris, 3, 3), dtype='f')
tri_curv = np.zeros((n_tris, 3, 3), dtype='f')  # (convex, concave, is_mount)
mw3 = mw.to_3x3()

# Rebuild v_conv/v_conc safely by vertex index (triangulate keeps original vertex indices!)
for fi, poly in enumerate(me_tri.polygons):
    fn = (mw3 @ poly.normal).normalized()
    for k, li in enumerate(poly.loop_indices):
        vi = me_tri.loops[li].vertex_index
        p = mw @ me_tri.vertices[vi].co
        vn = (mw3 @ me_tri.vertices[vi].normal).normalized()
        uv = uv_layer[li].uv
        tri_uv[fi, k] = (uv.x, uv.y)
        tri_pos[fi, k] = (p.x * 1000.0, p.y * 1000.0, p.z * 1000.0)
        tri_nrm[fi, k] = (vn.x, vn.y, vn.z)
        tri_curv[fi, k] = (v_conv[vi] if vi < len(v_conv) else 0.0,
                           v_conc[vi] if vi < len(v_conc) else 0.0,
                           pm_layer[li].color[0])

np.savez_compressed(work / 'pso_uv_geom.npz', uv=tri_uv, pos=tri_pos, nrm=tri_nrm, curv=tri_curv)
print(f'SAVED pso_uv_geom.npz tris={n_tris} ({time.time()-t0:.1f}s)', flush=True)

# 2) Bake TRUE 4096x4096 Cycles OptiX Ambient Occlusion directly into SourceUV!
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
devs = prefs.get_devices_for_type('OPTIX')
if any(d.type == 'OPTIX' for d in devs):
    for d in devs:
        d.use = (d.type == 'OPTIX')
    scene.cycles.device = 'GPU'
scene.cycles.samples = 48
scene.cycles.use_denoising = False

ao_img = bpy.data.images.new('PSO_Cycles_AO', RES, RES, alpha=False, float_buffer=False)
ao_img.colorspace_settings.name = 'Non-Color'
mat = bpy.data.materials.new('AO_BakeMat')
mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial')
em  = nt.nodes.new('ShaderNodeEmission')
ao  = nt.nodes.new('ShaderNodeAmbientOcclusion')
ao.samples = 16
ao.inputs['Distance'].default_value = 0.045  # 45 mm true contact crevice radius!
nt.links.new(ao.outputs['AO'], em.inputs['Color'])
nt.links.new(em.outputs[0], out.inputs['Surface'])
tex_n = nt.nodes.new('ShaderNodeTexImage')
tex_n.image = ao_img
nt.nodes.active = tex_n

merged.data.materials.clear()
merged.data.materials.append(mat)
scene.render.bake.margin = 16
scene.render.bake.margin_type = 'EXTEND'
bpy.ops.object.bake(type='EMIT')

ao_path = work / 'pso_cycles_ao_4k.png'
ao_img.filepath_raw = str(ao_path)
ao_img.file_format = 'PNG'
ao_img.save()
print(f'BAKED pso_cycles_ao_4k.png ({time.time()-t0:.1f}s)', flush=True)
