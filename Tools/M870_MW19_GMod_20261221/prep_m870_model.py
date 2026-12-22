"""Extract FPSGAME's official M870 Tactical skeletal mesh (SK_M870_V7.fbx) into articulated
Blender parts (WPN_root, M870_Pump, M870_Bolt, M870_LoadGate, M870_Trigger) plus live & spent
12-gauge Buckshot shells (SM_12G_Buckshot_Shell.fbx) and crisp glTF OpenGL PBR maps into unified
dead-level cm space (+X right, +Y forward, +Z up, origin at WPN_root head)."""
from pathlib import Path
import bpy, bmesh, json, math
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'
MAPS_DIR = MODEL_DIR / 'Maps'
MAPS_DIR.mkdir(parents=True, exist_ok=True)

M870_DIR = PRJ / 'SourceAssets/M870Tactical20261015'
M870_FBX = M870_DIR / 'Exports/SK_M870_V7.fbx'
SRC_TEX = M870_DIR / 'Original/Source/textures'
SHELL_FBX = PRJ / 'SourceAssets/Ammo12Gauge20261012/Models/SM_12G_Buckshot_Shell.fbx'


def _load_rgba(path, target_wh=None):
    im = bpy.data.images.load(str(path), check_existing=False)
    if target_wh is not None and tuple(im.size) != target_wh:
        im.scale(target_wh[0], target_wh[1])
    w, h = im.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(buf)
    bpy.data.images.remove(im)
    return buf.reshape(h, w, 4), (w, h)


def _save_rgb_png(arr_f32_rgb, dst_path):
    h, w, _ = arr_f32_rgb.shape
    im = bpy.data.images.new(dst_path.stem, width=w, height=h, alpha=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr_f32_rgb, 0.0, 1.0)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(dst_path)
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def _copy_or_resize(src, dst, max_dim=2048):
    im = bpy.data.images.load(str(src), check_existing=False)
    w, h = im.size
    if max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        im.scale(int(round(w * scale)), int(round(h * scale)))
    im.filepath_raw = str(dst)
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def build_pbr_maps():
    # Use the EXACT official UE texture set from import_m870.py (Original/Source/textures/M870_Tactical_*),
    # NOT Original/Gltf/textures/ (which is V-flipped relative to SK_M870_V7.fbx UVs)!
    _copy_or_resize(SRC_TEX / 'M870_Tactical_Albedo.png', MAPS_DIR / 'T_M870_BaseColor.png', 2048)
    # In import_m870.py, UE sets flip_green_channel=True on M870_Tactical_Normal.png -> source is OpenGL +Y!
    _copy_or_resize(SRC_TEX / 'M870_Tactical_Normal.png', MAPS_DIR / 'T_M870_NormalGL.png', 2048)
    # Pack ORM cleanly (R=1.0 AO, G=Roughness, B=Metallic)
    r_rgba, (w, h) = _load_rgba(SRC_TEX / 'M870_Tactical_Roughness.png', (2048, 2048))
    m_rgba, _ = _load_rgba(SRC_TEX / 'M870_Tactical_Metalic.png', (w, h))
    orm = np.zeros((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0
    orm[:, :, 1] = np.clip(r_rgba[:, :, 0], 0.0, 1.0)
    orm[:, :, 2] = np.clip(m_rgba[:, :, 0], 0.0, 1.0)
    _save_rgb_png(orm, MAPS_DIR / 'T_M870_ORM.png')


def make_m870_main_material():
    m = bpy.data.materials.new('M_M870_Main')
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()
    bs = nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (160, 0)
    out = nodes.new('ShaderNodeOutputMaterial'); out.location = (480, 0)
    links.new(bs.outputs[0], out.inputs['Surface'])

    def load_img(fn, y, srgb=False):
        t = nodes.new('ShaderNodeTexImage')
        t.location = (-680, y)
        t.image = bpy.data.images.load(str(MAPS_DIR / fn), check_existing=False)
        t.image.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
        return t

    t_bc = load_img('T_M870_BaseColor.png', 280, True)
    t_orm = load_img('T_M870_ORM.png', 0, False)
    t_nm = load_img('T_M870_NormalGL.png', -280, False)

    sep = nodes.new('ShaderNodeSeparateColor'); sep.location = (-320, 0)
    mr = nodes.new('ShaderNodeMapRange'); mr.location = (-100, 40)
    mr.inputs['From Min'].default_value = 0.0
    mr.inputs['From Max'].default_value = 1.0
    mr.inputs['To Min'].default_value = 0.36
    mr.inputs['To Max'].default_value = 0.88

    mm = nodes.new('ShaderNodeMapRange'); mm.location = (-100, -140)
    mm.inputs['From Min'].default_value = 0.0
    mm.inputs['From Max'].default_value = 1.0
    mm.inputs['To Min'].default_value = 0.0
    mm.inputs['To Max'].default_value = 0.80

    nmap = nodes.new('ShaderNodeNormalMap'); nmap.location = (-320, -280)
    nmap.inputs['Strength'].default_value = 1.0

    links.new(t_bc.outputs[0], bs.inputs['Base Color'])
    links.new(t_orm.outputs[0], sep.inputs[0])
    links.new(sep.outputs[1], mr.inputs[0])
    links.new(mr.outputs[0], bs.inputs['Roughness'])
    links.new(sep.outputs[2], mm.inputs[0])
    links.new(mm.outputs[0], bs.inputs['Metallic'])
    links.new(t_nm.outputs[0], nmap.inputs['Color'])
    links.new(nmap.outputs[0], bs.inputs['Normal'])
    return m


def make_shell_materials():
    def _pbr(name, color, metal, rough, coat=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bs = m.node_tree.nodes['Principled BSDF']
        bs.inputs['Base Color'].default_value = (*color, 1.0)
        bs.inputs['Metallic'].default_value = metal
        bs.inputs['Roughness'].default_value = rough
        if coat > 0.0 and 'Coat Weight' in bs.inputs:
            bs.inputs['Coat Weight'].default_value = coat
            bs.inputs['Coat Roughness'].default_value = 0.18
        return m

    return {
        'Hull_Buckshot': _pbr('M_12G_Hull_Red',   (0.56, 0.025, 0.025), 0.0,  0.34, coat=0.25),
        'Brass':         _pbr('M_12G_Brass',      (0.86, 0.64,  0.22),  0.96, 0.22),
        'Primer':        _pbr('M_12G_Primer',     (0.76, 0.77,  0.80),  0.95, 0.20),
    }


def import_12g_shell(target_name, shell_mats):
    """Import SM_12G_Buckshot_Shell.fbx into unified cm space centered at [0,0,0],
    pointing along +Y (brass rim at Y=-3.15cm, crimson crimped nose at Y=+3.15cm)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(SHELL_FBX))
    added = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in added if o.type == 'MESH']
    assert len(meshes) == 1, f'Expected 1 shell mesh, got {len(meshes)}'
    mo = meshes[0]
    # Source shell is in meters, Z in [0, 0.063], brass at Z=0, crimped nose at Z=0.063.
    # Rotate -90 deg around X so +Z -> +Y (nose forward along +Y), shift by -0.0315m, scale x100 to cm!
    R_z_to_y = Matrix.Rotation(-math.pi * 0.5, 4, 'X')
    T_sh = Matrix.Scale(100.0, 4) @ Matrix.Translation(Vector((0.0, -0.0315, 0.0))) @ R_z_to_y @ mo.matrix_world
    me = mo.data.copy()
    me.name = target_name
    me.transform(T_sh)
    for si, mat in enumerate(me.materials):
        nm = mat.name if mat else ''
        for k, smat in shell_mats.items():
            if k in nm:
                me.materials[si] = smat
                break
    me.update()
    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    obj = bpy.data.objects.new(target_name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj['bind'] = target_name
    return obj


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_pbr_maps()
    main_mat = make_m870_main_material()
    shell_mats = make_shell_materials()

    bpy.ops.import_scene.fbx(filepath=str(M870_FBX))
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    wpn_b = arm.data.bones['WPN_root']
    w0 = arm.matrix_world @ wpn_b.head_local
    T_WORLD_TO_CM = Matrix.Scale(100.0, 4) @ Matrix.Translation(-w0)

    # Extract exact socket/bone landmarks in unified cm
    def bone_cm(bname):
        b = arm.data.bones[bname]
        p = T_WORLD_TO_CM @ (arm.matrix_world @ b.head_local)
        return [round(float(p.x), 4), round(float(p.y), 4), round(float(p.z), 4)]

    # Map official SK_M870_V7 mesh objects to clean articulated part names
    SRC_TO_PART = {
        'M870_body':         'WPN_root',
        'M870_pump':         'M870_Pump',
        'M870_bolt':         'M870_Bolt',
        'M870_loading_gate': 'M870_LoadGate',
        'M870_trigger':      'M870_Trigger',
    }

    created_objs = {}
    for src_name, pname in SRC_TO_PART.items():
        so = bpy.data.objects[src_name]
        me = so.data.copy()
        me.name = pname
        me.transform(T_WORLD_TO_CM @ so.matrix_world)
        me.materials.clear()
        me.materials.append(main_mat)
        me.update()
        o = bpy.data.objects.new(pname, me)
        bpy.context.scene.collection.objects.link(o)
        o['bind'] = pname
        created_objs[pname] = o

    # Import crisp 12-gauge buckshot shells (live reload shell + spent ejected shell)
    created_objs['M870_Shell'] = import_12g_shell('M870_Shell', shell_mats)
    created_objs['M870_SpentShell'] = import_12g_shell('M870_SpentShell', shell_mats)

    def part_pts(pname):
        o = created_objs[pname]
        arr = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
        o.data.vertices.foreach_get('co', arr)
        return arr.reshape(-1, 3)

    body_pts = part_pts('WPN_root')
    pump_pts = part_pts('M870_Pump')
    bolt_pts = part_pts('M870_Bolt')
    gate_pts = part_pts('M870_LoadGate')
    trig_pts = part_pts('M870_Trigger')

    # Measure exact front sight top bead and rear sight ghost-ring aperture center!
    rs_pts = body_pts[(body_pts[:, 1] >= -12.2) & (body_pts[:, 1] <= -7.0) & (body_pts[:, 2] >= 4.4)]
    fs_pts = body_pts[(body_pts[:, 1] >= 40.5) & (body_pts[:, 1] <= 43.2) & (body_pts[:, 2] >= 4.4)]
    grip_pts = body_pts[(body_pts[:, 1] >= -26.5) & (body_pts[:, 1] <= -16.0) & (body_pts[:, 2] <= -1.5)]
    pump_grip = pump_pts[pump_pts[:, 1] >= 15.0]

    # Exact hinge pivots in unified cm space
    # Note: M870_LoadGate front is at Y=-1.25, rear hinge pin is at Y=-8.05, Z=-1.60 (so +X rotation lifts front UP into receiver!)
    gate_pivot = [0.0, round(float(gate_pts[:, 1].min()), 4), round(float(gate_pts[:, 2].min()), 4)]
    trig_pivot = bone_cm('WPN_Trigger')

    pivots_cm = {
        'WPN_root':           [0.0, 0.0, 0.0],
        'M870_Pump':          [0.0, round(float(pump_grip[:, 1].mean()), 4), round(float(pump_grip[:, 2].mean()), 4)],
        'M870_Bolt':          [round(float(bolt_pts[:, 0].mean()), 4), round(float(bolt_pts[:, 1].mean()), 4), round(float(bolt_pts[:, 2].mean()), 4)],
        'M870_LoadGate':      gate_pivot,
        'M870_Trigger':       trig_pivot,
        'M870_Shell':         [0.0, 0.0, 0.0],
        'M870_SpentShell':    [0.0, 0.0, 0.0],
        'WPN_RearSight':      bone_cm('WPN_RearSight'),
        'WPN_FrontSight':     bone_cm('WPN_FrontSight'),
        'WPN_SOCKET_Muzzle':  bone_cm('WPN_SOCKET_Muzzle'),
        'WPN_SOCKET_Eject':   bone_cm('WPN_SOCKET_Eject'),
        'WPN_SOCKET_Magazine': bone_cm('WPN_SOCKET_Magazine'),
    }

    bounds = {}
    for pname, o in sorted(created_objs.items()):
        pts = part_pts(pname)
        bounds[pname] = dict(
            tris=sum(max(0, len(p.vertices) - 2) for p in o.data.polygons),
            min=np.round(pts.min(0), 3).tolist(),
            max=np.round(pts.max(0), 3).tolist(),
            ctr=np.round(pts.mean(0), 3).tolist(),
        )
        print(f'PART {pname:18s} tris={bounds[pname]["tris"]:6d} min={bounds[pname]["min"]} max={bounds[pname]["max"]}', flush=True)

    landmarks_cm = dict(
        grip_min=np.round(grip_pts.min(0), 3).tolist(),
        grip_max=np.round(grip_pts.max(0), 3).tolist(),
        grip_ctr=np.round(grip_pts.mean(0), 3).tolist(),
        pump_grip_min=np.round(pump_grip.min(0), 3).tolist(),
        pump_grip_max=np.round(pump_grip.max(0), 3).tolist(),
        pump_grip_ctr=np.round(pump_grip.mean(0), 3).tolist(),
        rear_sight_mesh_max_z=round(float(rs_pts[:, 2].max()), 3) if len(rs_pts) else None,
        front_sight_mesh_max_z=round(float(fs_pts[:, 2].max()), 3) if len(fs_pts) else None,
        loading_port_y_range=[round(float(gate_pts[:, 1].min()), 3), round(float(gate_pts[:, 1].max()), 3)],
        loading_port_z=round(float(gate_pts[:, 2].mean()), 3),
    )
    print('PIVOTS:', json.dumps(pivots_cm, indent=2), flush=True)
    print('LANDMARKS:', json.dumps(landmarks_cm, indent=2), flush=True)

    # Clean up imported FBX source objects
    keep = set(created_objs.values())
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    sc = bpy.context.scene
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'

    (WORK / 'parts_meta.json').write_text(json.dumps(dict(
        source_fbx=str(M870_FBX),
        shell_fbx=str(SHELL_FBX),
        pivots_cm=pivots_cm,
        landmarks_cm=landmarks_cm,
        parts=bounds,
    ), indent=2, ensure_ascii=False), encoding='utf8')

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(MODEL_DIR / 'M870_Body_Master.blend'), compress=True, relative_remap=False)
    print(f'M870_MODEL_READY parts={len(created_objs)} total_tris={sum(b["tris"] for b in bounds.values())}', flush=True)


if __name__ == '__main__':
    main()
