"""FL-01 Game R3 | Export the 4 Direct-Fit FL-01 3-LOD FBX variants covering all 23 DirectFit seats
(M4A1 3, HK416 4, QBZ-191 5, A762 5, ASH-12 6) using the exact measured Direct_R3 / ASH12DirectFit datums.
Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/Flashlight_20261220/Game_R3/export_direct_fbx.py -- <model-r2-src> <model-r2-work>
"""
from pathlib import Path
import sys, bpy, json, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
args = sys.argv[sys.argv.index('--') + 1:]
src, work = Path(args[0]).resolve(), Path(args[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Model_R2'))
from fl_tangents import new_mesh

out_dir = src / 'FBX' / 'Direct'
out_dir.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.unit_settings.length_unit = 'MILLIMETERS'

with bpy.data.libraries.load(str(src / 'FL01_Master.blend'), link=False) as (a, b):
    b.materials = ['M_FL01_Housing_4K', 'M_FL01_Optics_4K', 'M_FL01_Lens_AR']
mats_3 = [bpy.data.materials[n] for n in ('M_FL01_Housing_4K', 'M_FL01_Optics_4K', 'M_FL01_Lens_AR')]

# Load stock0..2 in authored gun-space -> convert back to presentation mm (-X forward, -Z down, Y lateral)
CX = 60.50
stock_pres = []
for j in range(3):
    g = dict(np.load(work / f'stock{j}.npz'))
    p = (g['p'] + np.array([CX, 0.0, 0.0], dtype='f')) * np.array([-1.0, 1.0, -1.0], dtype='f')
    n = g['n'] * np.array([-1.0, 1.0, -1.0], dtype='f')
    stock_pres.append((p, g['f'], n, g['uv'], g['s']))

# Exact rigid proper rotation (det = +1 in Blender FBX space!) from FL-01 presentation (x, y, z) to Direct_R3 UE mm:
#   X_ue = datum_x + (z - z_contact)   (+z outward from rail; z_contact = -23.92 puts clamp jaw tips flush on rail crest X=0!)
#   Y_ue = datum_y + (clamp_cx - x)    (-x forward along barrel; clamp_cx = +1.70 centers FL-01 clamp on datum_y)
#   Z_ue = datum_z + y                 (preserves det=+1 in Blender space p_bl=(X_ue,-Y_ue,Z_ue)=(+z,+x,+y), zero mirroring/inversion!)
# Matches fl_fitted.py's verified R=[[0,0,-1],[-1,0,0],[0,1,0]] (det=+1.0) on all 49 fitted seats.
Z_CONTACT = -23.92
CLAMP_CX = 1.70

variants = {
    'Std':        ([24.55, 307.03, 62.006], False),  # M4 (3), HK416 (4), QBZ191 (5), A762 0/2 (3), ASH12 0/1/2_1 (5) = 20 seats
    'A762EM_1':   ([24.55, 307.03, 65.406], False),  # A762 EM Rail slot 1 (+3.4 mm Z)
    'A762EM_2':   ([24.55, 307.03, 58.606], False),  # A762 EM Rail slot 2 (-3.4 mm Z)
    'ASH12Under': ([24.55, 307.03, 62.006], True),   # ASH12 RoseLine slot 2 (baked -90 deg pitch: (X,Y,Z)->(Z,Y,-X), det=+1 in Blender!)
}

def transform_pts_ue(pts_pres, datum, under):
    dx, dy, dz = datum
    x_ue = dx + (pts_pres[:, 2] - Z_CONTACT)
    y_ue = dy + (CLAMP_CX - pts_pres[:, 0])
    z_ue = dz + pts_pres[:, 1]
    if under:
        return np.stack([z_ue, y_ue, -x_ue], axis=-1)
    return np.stack([x_ue, y_ue, z_ue], axis=-1)

def transform_nrm_ue(nrm_pres, under):
    nx = nrm_pres[:, :, 2]
    ny = -nrm_pres[:, :, 0]
    nz = nrm_pres[:, :, 1]
    if under:
        return np.stack([nz, ny, -nx], axis=-1)
    return np.stack([nx, ny, nz], axis=-1)

direct_manifest = {}
for key, (datum, under) in variants.items():
    sub = out_dir / key
    sub.mkdir(exist_ok=True)
    # Sockets in presentation mm: Emitter = (-60.50, 0, 0), AimGuide = (-90.50, 0, 0)
    sock_pres = np.array([[-60.50, 0.0, 0.0], [-90.50, 0.0, 0.0]], dtype='f')
    sock_ue_mm = transform_pts_ue(sock_pres, datum, under)
    sockets_ue_cm = {
        'Emitter': (sock_ue_mm[0] * 0.1).tolist(),
        'AimGuide': (sock_ue_mm[1] * 0.1).tolist(),
    }
    files = []
    for j, (p, f, n, uv, s) in enumerate(stock_pres):
        name = f'SM_FL01_Direct_{key}_LOD{j}'
        p_ue = transform_pts_ue(p, datum, under)
        n_ue = transform_nrm_ue(n, under)
        # Convert UE mm -> Blender m for FBX export (Y flipped, 0.001 scale)
        p_bl = np.stack([p_ue[:, 0], -p_ue[:, 1], p_ue[:, 2]], axis=-1) * 0.001
        n_bl = np.stack([n_ue[:, :, 0], -n_ue[:, :, 1], n_ue[:, :, 2]], axis=-1)
        # Hard guard: verify outward triangle winding matches split normals in Blender right-handed space!
        gn = np.cross(p_bl[f[:, 1]] - p_bl[f[:, 0]], p_bl[f[:, 2]] - p_bl[f[:, 0]])
        aligned = float((np.sum(gn * n_bl.mean(axis=1), axis=1) > 0).mean())
        if aligned < 0.98:
            raise RuntimeError(f'Inverted winding detected on {name}: aligned={aligned:.4f}')
        me = new_mesh(name, p_bl, f, n_bl, uv, s)
        for m in mats_3:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        marks = []
        if j == 0:
            for sname, loc_cm in sockets_ue_cm.items():
                em = bpy.data.objects.new('SOCKET_' + sname, None)
                scene.collection.objects.link(em)
                em.parent = ob
                em.location = Vector((loc_cm[0] * 0.01, -loc_cm[1] * 0.01, loc_cm[2] * 0.01))
                em.select_set(True)
                marks.append(em)
        fpath = sub / (name + '.fbx')
        res = bpy.ops.export_scene.fbx(
            filepath=str(fpath), use_selection=True, object_types={'MESH', 'EMPTY'},
            axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
            mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
        )
        if 'FINISHED' not in res:
            raise RuntimeError(f'FBX export failed: {fpath}')
        files.append({'file': fpath.relative_to(src).as_posix(), 'triangles': int(len(f))})
        for em in marks:
            bpy.data.objects.remove(em, do_unlink=True)
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)

    direct_manifest[key] = {
        'datum_mm': datum,
        'baked_under_pitch': -90 if under else 0,
        'sockets_ue_cm': sockets_ue_cm,
        'files': files,
    }
    print(f'  Direct FBX {key:12s} sockets_cm={np.round(sock_ue_mm*0.1, 3).tolist()} tris={[x["triangles"] for x in files]}', flush=True)

(src / 'FL01_direct_manifest.json').write_text(json.dumps(direct_manifest, indent=2), encoding='utf-8')
print('FL01_DIRECT_FBX_DONE', flush=True)
