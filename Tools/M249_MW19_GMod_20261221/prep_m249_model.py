"""Extract the project's official M249 editable model (SK_M249_V7.fbx),
articulated bipod (BipodPin41 + Repair08 LegA/LegB), and 30-rd side STANAG magazine (Repair17),
with all articulated mechanisms (Cover+Optic, Tray, ChargingHandle, Trigger, CarryHandle,
BipodBase/LegA/LegB, Dual Boxes, Dual 9-station 5.56 Belts, Native Hinged DustCover, Dual SideMags
seated directly in the native M249 receiver STANAG port without any extra SidePort adapter)
and PBR texture maps into unified dead-level cm space (+X right, +Y forward, +Z up, det=+1)."""
from pathlib import Path
import bpy, bmesh, json, math, shutil
import numpy as np
from mathutils import Matrix, Vector, Quaternion

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'
MAPS_DIR = MODEL_DIR / 'Maps'
MAPS_DIR.mkdir(parents=True, exist_ok=True)

M249_DIR = PRJ / 'SourceAssets/M249Orpind20261107'
M249_FBX = M249_DIR / 'Exports/SK_M249_V7.fbx'
BIPOD_BASE_FBX = M249_DIR / 'BipodPin41/Exports/SM_M249_Bipod_Base.fbx'
BIPOD_LEGA_FBX = M249_DIR / 'Repair08/Exports/SM_M249_Bipod_LegA.fbx'
BIPOD_LEGB_FBX = M249_DIR / 'Repair08/Exports/SM_M249_Bipod_LegB.fbx'
SIDE_MAG_FBX = M249_DIR / 'Repair17/Exports/SM_m249_side_mag_30.fbx'

TEX_M249 = M249_DIR / 'Textures'
TEX_BELT = PRJ / 'SourceAssets/PKMLowpoly20260922/Belt08/Textures'
TEX_REF01 = PRJ / 'SourceAssets/PKMLowpoly20260922/Refinement01/Textures'
TEX_SMAG = PRJ / 'SourceAssets/M4HK416Replica20260910/SK_M4_FoldingSights_HK416.fbm'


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


def _pack_orm_from_rough_metal(rough_path, metal_path, dst_orm, max_dim=2048):
    r_rgba, (w, h) = _load_rgba(rough_path)
    if max(w, h) > max_dim:
        r_rgba, (w, h) = _load_rgba(rough_path, (max_dim, max_dim))
    if metal_path and Path(metal_path).exists():
        m_rgba, _ = _load_rgba(metal_path, (w, h))
        metal = np.clip(m_rgba[:, :, 0], 0.0, 1.0)
    else:
        metal = np.full((h, w), 0.15, dtype=np.float32)
    orm = np.zeros((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0
    orm[:, :, 1] = np.clip(r_rgba[:, :, 0], 0.10, 0.95)
    orm[:, :, 2] = metal
    _save_rgb_png(orm, dst_orm)


def _pack_orm_scalar(rough_path, dst_orm, metal_val=0.0, rough_scale=1.0, rough_bias=0.0, max_dim=1024):
    r_rgba, (w, h) = _load_rgba(rough_path)
    if max(w, h) > max_dim:
        r_rgba, (w, h) = _load_rgba(rough_path, (max_dim, max_dim))
    orm = np.zeros((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0
    orm[:, :, 1] = np.clip(r_rgba[:, :, 0] * rough_scale + rough_bias, 0.08, 0.96)
    orm[:, :, 2] = float(metal_val)
    _save_rgb_png(orm, dst_orm)


def build_pbr_maps():
    # 1. Main M249 4K -> 2K crisp PBR maps (Color, Normal, ORM)
    _copy_or_resize(TEX_M249 / 'T_M249_Color.png', MAPS_DIR / 'T_M249_BaseColor.png', 2048)
    _copy_or_resize(TEX_M249 / 'T_M249_Normal.png', MAPS_DIR / 'T_M249_NormalGL.png', 2048)
    _copy_or_resize(TEX_M249 / 'T_M249_ORM.png', MAPS_DIR / 'T_M249_ORM.png', 2048)

    # 2. Belt Link (dark phosphated steel M27 links)
    shutil.copy2(TEX_BELT / 'T_PKM_Belt08_BaseColor.png', MAPS_DIR / 'T_M249_BeltLink_BaseColor.png')
    shutil.copy2(TEX_BELT / 'T_PKM_Belt08_Normal.png', MAPS_DIR / 'T_M249_BeltLink_NormalGL.png')
    shutil.copy2(TEX_BELT / 'T_PKM_Belt08_ORM.png', MAPS_DIR / 'T_M249_BeltLink_ORM.png')

    # 3. 5.56 Brass Case (warm machined NATO brass derived from CaseLacquer normal/roughness)
    bc_src, (w, h) = _load_rgba(TEX_REF01 / 'PKM_CaseLacquer_BaseColor.png', (1024, 1024))
    lum = 0.2126 * bc_src[:, :, 0] + 0.7152 * bc_src[:, :, 1] + 0.0722 * bc_src[:, :, 2]
    var = np.clip(lum / max(float(lum.mean()), 1e-4), 0.80, 1.18)[..., None]
    brass_srgb = np.clip(np.array([0.82, 0.65, 0.30], dtype=np.float32)[None, None, :] * var, 0.0, 1.0)
    _save_rgb_png(brass_srgb, MAPS_DIR / 'T_M249_CaseBrass_BaseColor.png')
    shutil.copy2(TEX_REF01 / 'PKM_CaseLacquer_Normal.png', MAPS_DIR / 'T_M249_CaseBrass_NormalGL.png')
    _pack_orm_scalar(TEX_REF01 / 'PKM_CaseLacquer_Roughness.png', MAPS_DIR / 'T_M249_CaseBrass_ORM.png',
                     metal_val=0.92, rough_scale=0.55, rough_bias=0.14)

    # 4. Copper FMJ Projectile Tip
    shutil.copy2(TEX_REF01 / 'PKM_CopperJacket_BaseColor.png', MAPS_DIR / 'T_M249_CopperJacket_BaseColor.png')
    shutil.copy2(TEX_REF01 / 'PKM_CopperJacket_Normal.png', MAPS_DIR / 'T_M249_CopperJacket_NormalGL.png')
    _pack_orm_scalar(TEX_REF01 / 'PKM_CopperJacket_Roughness.png', MAPS_DIR / 'T_M249_CopperJacket_ORM.png',
                     metal_val=0.92, rough_scale=0.68, rough_bias=0.06)

    # 5. Side STANAG Magazine (HK416 / M4 STANAG 30-rd steel mag PBR)
    if (TEX_SMAG / 'Magazine Light_BaseColor.png').exists():
        _copy_or_resize(TEX_SMAG / 'Magazine Light_BaseColor.png', MAPS_DIR / 'T_M249_SideMag_BaseColor.png', 1024)
        _copy_or_resize(TEX_SMAG / 'Magazine Light_Normal.png', MAPS_DIR / 'T_M249_SideMag_NormalGL.png', 1024)
        _pack_orm_from_rough_metal(
            TEX_SMAG / 'Magazine Light_Roughness.png',
            TEX_SMAG / 'Magazine Light_Metallic.png',
            MAPS_DIR / 'T_M249_SideMag_ORM.png', 1024)
    else:
        shutil.copy2(MAPS_DIR / 'T_M249_BaseColor.png', MAPS_DIR / 'T_M249_SideMag_BaseColor.png')
        shutil.copy2(MAPS_DIR / 'T_M249_NormalGL.png', MAPS_DIR / 'T_M249_SideMag_NormalGL.png')
        shutil.copy2(MAPS_DIR / 'T_M249_ORM.png', MAPS_DIR / 'T_M249_SideMag_ORM.png')


MAT_SPECS = [
    ('M_M249_Main',         'Main',         ['T_M249_BaseColor.png', 'T_M249_NormalGL.png', 'T_M249_ORM.png']),
    ('M_M249_BeltLink',     'BeltLink',     ['T_M249_BeltLink_BaseColor.png', 'T_M249_BeltLink_NormalGL.png', 'T_M249_BeltLink_ORM.png']),
    ('M_M249_CaseBrass',    'CaseBrass',    ['T_M249_CaseBrass_BaseColor.png', 'T_M249_CaseBrass_NormalGL.png', 'T_M249_CaseBrass_ORM.png']),
    ('M_M249_CopperJacket', 'CopperJacket', ['T_M249_CopperJacket_BaseColor.png', 'T_M249_CopperJacket_NormalGL.png', 'T_M249_CopperJacket_ORM.png']),
    ('M_M249_SideMag',      'SideMag',      ['T_M249_SideMag_BaseColor.png', 'T_M249_SideMag_NormalGL.png', 'T_M249_SideMag_ORM.png']),
    ('M_M249_Glass',        'Glass',        None),
    ('M_M249_Reticle',      'Reticle',      None),
    ('M_M249_DarkSteel',    'DarkSteel',    None),
]
ATLAS_IDX = {short: i for i, (_, short, _) in enumerate(MAT_SPECS)}
SAVED_MAPS = {short: files for _, short, files in MAT_SPECS if files}


def make_material(name, short, files):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()
    bs = nodes.new('ShaderNodeBsdfPrincipled')
    bs.location = (120, 0)
    out = nodes.new('ShaderNodeOutputMaterial')
    out.location = (440, 0)
    links.new(bs.outputs[0], out.inputs['Surface'])

    if short == 'Glass':
        bs.inputs['Base Color'].default_value = (0.72, 0.86, 0.95, 1.0)
        bs.inputs['Roughness'].default_value = 0.05
        bs.inputs['Metallic'].default_value = 0.0
        bs.inputs['Alpha'].default_value = 0.14
        if 'Specular IOR Level' in bs.inputs:
            bs.inputs['Specular IOR Level'].default_value = 0.65
        m.surface_render_method = 'BLENDED' if hasattr(m, 'surface_render_method') else m.blend_method
        return m

    if short == 'Reticle':
        bs.inputs['Base Color'].default_value = (1.0, 0.14, 0.08, 1.0)
        bs.inputs['Roughness'].default_value = 0.2
        if 'Emission Color' in bs.inputs:
            bs.inputs['Emission Color'].default_value = (1.0, 0.16, 0.08, 1.0)
            bs.inputs['Emission Strength'].default_value = 6.5
        return m

    if short == 'DarkSteel':
        bs.inputs['Base Color'].default_value = (0.015, 0.016, 0.018, 1.0)
        bs.inputs['Roughness'].default_value = 0.72
        bs.inputs['Metallic'].default_value = 0.45
        return m

    def load_img(fn, y, srgb=False):
        t = nodes.new('ShaderNodeTexImage')
        t.location = (-680, y)
        t.image = bpy.data.images.load(str(MAPS_DIR / fn), check_existing=False)
        t.image.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
        return t

    t_bc = load_img(files[0], 280, True)
    t_nm = load_img(files[1], -280, False)
    t_orm = load_img(files[2], 0, False)
    sep = nodes.new('ShaderNodeSeparateColor')
    sep.location = (-320, 0)
    nmap = nodes.new('ShaderNodeNormalMap')
    nmap.location = (-320, -280)
    links.new(t_bc.outputs[0], bs.inputs['Base Color'])
    links.new(t_orm.outputs[0], sep.inputs[0])
    links.new(sep.outputs[1], bs.inputs['Roughness'])
    links.new(sep.outputs[2], bs.inputs['Metallic'])
    links.new(t_nm.outputs[0], nmap.inputs['Color'])
    links.new(nmap.outputs[0], bs.inputs['Normal'])
    return m


def classify_slot(slot_name):
    # Skip arms, hidden factory foregrip (default=bare handguard), and static bipod (replaced by articulated bipod)
    if slot_name.startswith('Skin_') or slot_name in ('M249_Factory_Foregrip', 'M249_Bipod'):
        return None
    if 'Copper' in slot_name:
        return 'CopperJacket'
    if 'Case' in slot_name:
        return 'CaseBrass'
    if 'Link' in slot_name:
        return 'BeltLink'
    if slot_name == 'M249_MagnifierGlass':
        return 'Glass'
    if slot_name == 'M249_MagnifierReticle':
        return 'Reticle'
    return 'Main'


def map_part(vg_name, slot_name):
    if slot_name == 'M249_Factory_Carry':
        return 'M249_CarryHandle'
    if slot_name in ('M249_Factory_Cover', 'M249_OpticalHousing', 'M249_MagnifierGlass', 'M249_MagnifierReticle'):
        return 'M249_Cover'
    if slot_name == 'M249_Factory_Tray':
        return 'M249_Tray'
    if slot_name == 'M249_Factory_Handle':
        return 'M249_Charge'
    if slot_name == 'M249_Factory_Trigger':
        return 'M249_Trigger'
    if slot_name == 'M249_Surface__OldBox':
        return 'M249_Box'
    if slot_name == 'M249_Surface__NewBox':
        return 'New_M249_Box'
    if vg_name.startswith('PKM_Belt_Link_'):
        idx = int(vg_name.split('_')[-1])
        return f'M249_Belt_{idx:02d}'
    if vg_name.startswith('PKM_Belt_'):
        idx = int(vg_name.split('_')[-1])
        return f'M249_Belt_{idx:02d}'
    if vg_name.startswith('New_PKM_Belt_Link_'):
        idx = int(vg_name.split('_')[-1])
        return f'New_M249_Belt_{idx:02d}'
    if vg_name.startswith('New_PKM_Belt_'):
        idx = int(vg_name.split('_')[-1])
        return f'New_M249_Belt_{idx:02d}'
    return 'WPN_root'


def import_static_part(fbx_path, xf_mat, target_name, mat_obj):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    added = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in added if o.type == 'MESH']
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new('UVMap')
    for mo in meshes:
        mo.data.transform(xf_mat @ mo.matrix_world)
        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(mo.data)
        uv_src = bm_tmp.loops.layers.uv.active
        vmap = {sv.index: bm.verts.new(sv.co) for sv in bm_tmp.verts}
        for sf in bm_tmp.faces:
            try:
                nf = bm.faces.new([vmap[sv.index] for sv in sf.verts])
                nf.smooth = sf.smooth
                if uv_src is not None:
                    for sl, nl in zip(sf.loops, nf.loops):
                        nl[uv_lay].uv = sl[uv_src].uv
            except ValueError:
                pass
        bm_tmp.free()
    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    me = bpy.data.meshes.new(target_name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_obj)
    me.update()
    obj = bpy.data.objects.new(target_name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj['bind'] = target_name
    return obj


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_pbr_maps()
    bpy.ops.import_scene.fbx(filepath=str(M249_FBX))

    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    src_obj = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    wpn_b = arm.data.bones['WPN_root']
    mag_b = arm.data.bones['WPN_SOCKET_Magazine']

    # In SK_M249_V7.fbx armature world space, the gun is ALREADY dead-level (+X right, +Y forward, +Z up)!
    # Only WPN_root bone itself carried a 180-deg Z + 5-deg X-Z roll cant.
    # So ARM-W0 shifted by (-w0) and scaled x100 is our dead-level unified cm space (plus +0.12 cm X plumb centering)!
    w0 = arm.matrix_world @ wpn_b.head_local
    X_CENTER_SHIFT_CM = 0.14  # centers receiver/trigger/handguard/magnifier reticle symmetrically on X=0.00!
    T_WORLD_TO_CM = Matrix.Translation(Vector((X_CENTER_SHIFT_CM, 0.0, 0.0))) @ Matrix.Scale(100.0, 4) @ Matrix.Translation(-w0)

    # Transform from WPN_root-local meters (used by static attachments SM_M249_Bipod_Base, SidePort) -> unified cm!
    M_wpn_world = arm.matrix_world @ wpn_b.matrix_local
    M_mag_world = arm.matrix_world @ mag_b.matrix_local
    T_WPN_M_TO_CM = T_WORLD_TO_CM @ M_wpn_world
    T_MAG_M_TO_CM = T_WORLD_TO_CM @ M_mag_world

    # Transform SK_M249_V7 mesh into unified cm
    src_mesh = src_obj.data
    src_mesh.transform(T_WORLD_TO_CM @ src_obj.matrix_world)

    vg_names = [vg.name for vg in src_obj.vertex_groups]
    slot_names = [m.name if m else '' for m in src_mesh.materials]
    slot_atlases = [classify_slot(s) for s in slot_names]

    v_vg = ['WPN_root'] * len(src_mesh.vertices)
    for vi, v in enumerate(src_mesh.vertices):
        if v.groups:
            dom = max(v.groups, key=lambda g: g.weight)
            v_vg[vi] = vg_names[dom.group]

    mats = {short: make_material(mname, short, files) for mname, short, files in MAT_SPECS}
    mat_list = [mats[short] for _, short, _ in MAT_SPECS]

    # Group polygons by part_name
    poly_by_part = {}
    for poly in src_mesh.polygons:
        sn = slot_names[poly.material_index]
        at = slot_atlases[poly.material_index]
        if at is None:
            continue
        pname = map_part(v_vg[poly.vertices[0]], sn)
        poly_by_part.setdefault(pname, []).append((poly.index, ATLAS_IDX[at]))

    bm_src = bmesh.new()
    bm_src.from_mesh(src_mesh)
    bm_src.faces.ensure_lookup_table()
    uv_lay_src = bm_src.loops.layers.uv.active

    created_objs = {}
    for pname, face_entries in sorted(poly_by_part.items()):
        bm = bmesh.new()
        uv_lay = bm.loops.layers.uv.new('UVMap')
        vmap = {}
        for fidx, aidx in face_entries:
            sf = bm_src.faces[fidx]
            fverts = []
            for sv in sf.verts:
                nv = vmap.get(sv.index)
                if nv is None:
                    nv = bm.verts.new(sv.co)
                    vmap[sv.index] = nv
                fverts.append(nv)
            try:
                nf = bm.faces.new(fverts)
                nf.smooth = sf.smooth
                nf.material_index = aidx
                if uv_lay_src is not None:
                    for sl, nl in zip(sf.loops, nf.loops):
                        nl[uv_lay].uv = sl[uv_lay_src].uv
            except ValueError:
                pass
        me = bpy.data.meshes.new(pname)
        bm.to_mesh(me)
        bm.free()
        for m in mat_list:
            me.materials.append(m)
        me.update()
        o = bpy.data.objects.new(pname, me)
        bpy.context.scene.collection.objects.link(o)
        o['bind'] = pname
        created_objs[pname] = o
    bm_src.free()

    # Collect landmarks from the unified mesh BEFORE deleting src_obj
    def part_pts(pname):
        o = created_objs[pname]
        arr = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
        o.data.vertices.foreach_get('co', arr)
        return arr.reshape(-1, 3)

    # Also compute Reticle / Magnifier optical center & Trigger & Handguard & Grip landmarks
    ret_pts = []
    hg_pts = []
    rg_pts = []
    for poly in src_mesh.polygons:
        sn = slot_names[poly.material_index]
        if sn == 'M249_MagnifierReticle':
            for vi in poly.vertices:
                ret_pts.append(tuple(src_mesh.vertices[vi].co))
        elif sn == 'M249_Factory_Handguard':
            for vi in poly.vertices:
                hg_pts.append(tuple(src_mesh.vertices[vi].co))
        elif sn == 'M249_Factory_RearGrip':
            for vi in poly.vertices:
                rg_pts.append(tuple(src_mesh.vertices[vi].co))
    ret_arr = np.array(ret_pts, dtype=np.float64)
    hg_arr = np.array(hg_pts, dtype=np.float64)
    rg_arr = np.array(rg_pts, dtype=np.float64)

    # Import articulated Bipod (Base + LegA + LegB)
    # In UE M249Bipod.h: Pivots are in WPN_root cm with UE Y = -Blender_WPN_Y!
    # So Blender WPN_root-local meters = (Px/100, -Py/100, Pz/100)
    bipod_piv_wpn_m = [
        Vector(( 0.501539290 * 0.01, -42.029293060 * 0.01, 0.950084746 * 0.01)),
        Vector((-0.292714447 * 0.01, -42.147075653 * 0.01, 0.891176999 * 0.01)),
    ]
    created_objs['M249_BipodBase'] = import_static_part(
        BIPOD_BASE_FBX, T_WPN_M_TO_CM, 'M249_BipodBase', mats['Main'])
    for nm, fbx, pv in [
        ('M249_BipodLegA', BIPOD_LEGA_FBX, bipod_piv_wpn_m[0]),
        ('M249_BipodLegB', BIPOD_LEGB_FBX, bipod_piv_wpn_m[1]),
    ]:
        xf_leg = T_WPN_M_TO_CM @ Matrix.Translation(pv)
        created_objs[nm] = import_static_part(fbx, xf_leg, nm, mats['Main'])

    # -----------------------------------------------------------------------
    # Native M249 Left-Side STANAG Magwell:
    # 1. Remove extra Repair17 SM_M249_SidePort adapter completely (retain pure native receiver port!)
    # 2. Split the native hinged dust cover flap cleanly off WPN_root -> M249_DustCover
    #    (closed 0 deg on Box clips; flips open -118 deg around its real hinge pin on SideMag clips)
    # 3. Add a deep dark matte interior receiver baffle inside the native magwell (zero sky leak)
    # 4. Align SM_m249_side_mag_30 directly into the native STANAG magwell chute (34.36 deg, scale 0.925)
    # -----------------------------------------------------------------------
    u_in = np.array([0.8254, 0.0, 0.5646], dtype=np.float64)
    u_in /= np.linalg.norm(u_in)
    n_mouth = -u_in
    n_top = np.array([-u_in[2], 0.0, u_in[0]], dtype=np.float64)

    wpn_obj = created_objs['WPN_root']
    bm_wpn = bmesh.new()
    bm_wpn.from_mesh(wpn_obj.data)
    bm_wpn.verts.ensure_lookup_table()
    bm_wpn.faces.ensure_lookup_table()
    uv_wpn = bm_wpn.loops.layers.uv.active

    # Measure exact hinge pin center from upper hinge barrels on native magwell
    hinge_pts = []
    for v in bm_wpn.verts:
        p = np.array(v.co)
        if (9.02 <= p[1] <= 10.52 or 14.36 <= p[1] <= 15.86):
            so = float(p @ n_mouth)
            su = float(p @ n_top)
            if 0.0 <= so <= 0.82 and 6.95 <= su <= 7.78:
                hinge_pts.append(p)
    hinge_ctr = np.array(hinge_pts, dtype=np.float64).mean(0)
    dust_hinge_piv = [round(float(hinge_ctr[0]), 4), 12.51, round(float(hinge_ctr[2]), 4)]

    # Select ONLY faces of the flat hinged dust cover flap (strictly outer mouth region X < -2.6, below hinge pin)
    door_faces = []
    for f in bm_wpn.faces:
        vs_f = np.array([tuple(v.co) for v in f.verts], dtype=np.float64)
        if vs_f[:, 0].max() > -2.65:
            continue
        c = vs_f.mean(0)
        if not (9.22 <= c[1] <= 15.78):
            continue
        so_c = float(c @ n_mouth)
        su_c = float(c @ n_top)
        su_v = vs_f @ n_top
        n_f = np.array(f.normal, dtype=np.float64)
        if 0.05 <= so_c <= 0.82 and 4.68 <= su_c <= 6.95:
            if su_v.max() > 7.05:
                continue
            if abs(float(n_f @ n_top)) > 0.80 and su_c < 4.95:
                continue
            door_faces.append(f)

    bm_dc = bmesh.new()
    uv_dc = bm_dc.loops.layers.uv.new('UVMap')
    vmap_dc = {}
    for f in door_faces:
        fv = []
        for v in f.verts:
            nv = vmap_dc.get(v.index)
            if nv is None:
                nv = bm_dc.verts.new(v.co)
                vmap_dc[v.index] = nv
            fv.append(nv)
        try:
            nf = bm_dc.faces.new(fv)
            nf.smooth = f.smooth
            nf.material_index = f.material_index
            if uv_wpn is not None:
                for sl, nl in zip(f.loops, nf.loops):
                    nl[uv_dc].uv = sl[uv_wpn].uv
        except ValueError:
            pass

    bmesh.ops.delete(bm_wpn, geom=door_faces, context='FACES')

    # Add deep dark matte interior receiver backing baffle inside native magwell (at s_out = -2.12 cm)
    def _chute_pt(so, su, y):
        return Vector(tuple(so * n_mouth + su * n_top + np.array([0.0, y, 0.0])))

    bv = [
        bm_wpn.verts.new(_chute_pt(-2.12, 4.62, 9.05)),
        bm_wpn.verts.new(_chute_pt(-2.12, 4.62, 16.05)),
        bm_wpn.verts.new(_chute_pt(-2.12, 7.62, 16.05)),
        bm_wpn.verts.new(_chute_pt(-2.12, 7.62, 9.05)),
    ]
    bf = bm_wpn.faces.new(bv)
    bf.material_index = ATLAS_IDX['DarkSteel']

    bm_wpn.to_mesh(wpn_obj.data)
    bm_wpn.free()
    wpn_obj.data.update()

    me_dc = bpy.data.meshes.new('M249_DustCover')
    bm_dc.to_mesh(me_dc)
    bm_dc.free()
    for m in mat_list:
        me_dc.materials.append(m)
    me_dc.update()
    dc_obj = bpy.data.objects.new('M249_DustCover', me_dc)
    bpy.context.scene.collection.objects.link(dc_obj)
    dc_obj['bind'] = 'M249_DustCover'
    created_objs['M249_DustCover'] = dc_obj

    # Import 30-rd Side STANAG Magazine (Old + New) and rigidly align into the REAL native M249 STANAG magwell!
    smag_raw = import_static_part(SIDE_MAG_FBX, T_MAG_M_TO_CM, 'M249_SideMag', mats['SideMag'])
    sm_pts = np.array([tuple(v.co) for v in smag_raw.data.vertices], dtype=np.float64)
    _, _, vt_sm = np.linalg.svd(sm_pts - sm_pts.mean(0), full_matrices=False)
    e_long = vt_sm[0] if vt_sm[0, 0] >= 0 else -vt_sm[0]
    proj_l = (sm_pts - sm_pts.mean(0)) @ e_long
    neck_pts = sm_pts[proj_l > proj_l.max() - 4.5]
    _, _, nvt = np.linalg.svd(neck_pts - neck_pts.mean(0), full_matrices=False)
    ax_y = nvt[np.argmax(np.abs(nvt[:, 1]))]
    if ax_y[1] < 0:
        ax_y = -ax_y
    ax_th = nvt[2]
    if ax_th[2] < 0:
        ax_th = -ax_th
    ax_in = np.cross(ax_y, ax_th)
    ax_in /= np.linalg.norm(ax_in)
    if ax_in[0] < 0:
        ax_in = -ax_in
    ax_th = np.cross(ax_in, ax_y)
    ax_th /= np.linalg.norm(ax_th)

    SMAG_FIT_SCALE = 0.925  # exact Mil-Spec STANAG width (6.38 x 2.20 cm) inside native 6.42 x 2.25 cm well!
    R_src_sm = np.column_stack([ax_in, ax_y, ax_th])
    R_dst_sm = np.column_stack([u_in, np.array([0.0, 1.0, 0.0]), n_top])
    R_align_sm = (R_dst_sm @ R_src_sm.T) * SMAG_FIT_SCALE
    full_in = sm_pts @ ax_in
    neck_y = neck_pts @ ax_y
    neck_th = neck_pts @ ax_th
    p_mouth_src = (
        full_in.max() * ax_in
        + 0.5 * (neck_y.min() + neck_y.max()) * ax_y
        + 0.5 * (neck_th.min() + neck_th.max()) * ax_th
    )
    # Seat magazine feed lips 3.0 cm deep inside native magwell (s_out=-1.75, Y=12.51, s_up=6.02)
    p_mouth_dst = (-1.75) * n_mouth + 6.02 * n_top + np.array([0.0, 12.51, 0.0])
    M_smag_align = np.eye(4, dtype=np.float64)
    M_smag_align[:3, :3] = R_align_sm
    M_smag_align[:3, 3] = p_mouth_dst - R_align_sm @ p_mouth_src
    M_smag_bl = Matrix(M_smag_align.tolist())

    smag_raw.data.transform(M_smag_bl)
    smag_raw.data.update()
    created_objs['M249_SideMag'] = smag_raw
    created_objs['New_M249_SideMag'] = import_static_part(
        SIDE_MAG_FBX, M_smag_bl @ T_MAG_M_TO_CM, 'New_M249_SideMag', mats['SideMag'])

    # Record exact physical hinge pivots in unified cm space!
    cov_pts = part_pts('M249_Cover')
    tr_pts = part_pts('M249_Tray')
    ch_pts = part_pts('M249_CarryHandle')
    chg_pts = part_pts('M249_Charge')
    trg_pts = part_pts('M249_Trigger')
    box_pts = part_pts('M249_Box')
    smag_pts = part_pts('M249_SideMag')

    pivots_cm = {
        'WPN_root': [0.0, 0.0, 0.0],
        # Physical cover front hinge pin (measured from M249_Factory_Cover front edge Y=17.35, Z=10.50)
        'M249_Cover': [0.0, 16.85, 10.50],
        # Physical feed tray front hinge pin (directly beneath cover pin Y=16.65, Z=7.55)
        'M249_Tray': [0.0, 16.65, 7.55],
        'M249_Charge': [round(float(chg_pts[:, 0].mean()), 4), round(float(chg_pts[:, 1].max()), 4), round(float(chg_pts[:, 2].mean()), 4)],
        'M249_Trigger': [0.0, round(float(trg_pts[:, 1].mean()), 4), round(float(trg_pts[:, 2].max()), 4)],
        # Physical barrel axis collar pivot for M249_CarryHandle (measured from base collar & barrel at Y=21.40)
        'M249_CarryHandle': [0.0, 21.40, 7.32],
        'M249_Box': [round(float(box_pts[:, 0].mean()), 4), round(float(box_pts[:, 1].mean()), 4), round(float(box_pts[:, 2].max()), 4)],
        'New_M249_Box': [round(float(box_pts[:, 0].mean()), 4), round(float(box_pts[:, 1].mean()), 4), round(float(box_pts[:, 2].max()), 4)],
        'M249_BipodBase': [0.0, 42.0, 1.0],
        'M249_BipodLegA': [round(float(c), 4) for c in (T_WPN_M_TO_CM @ bipod_piv_wpn_m[0])],
        'M249_BipodLegB': [round(float(c), 4) for c in (T_WPN_M_TO_CM @ bipod_piv_wpn_m[1])],
        'M249_DustCover': dust_hinge_piv,
        'M249_SideMag': [round(float(smag_pts[:, 0].mean()), 4), round(float(smag_pts[:, 1].mean()), 4), round(float(smag_pts[:, 2].mean()), 4)],
        'New_M249_SideMag': [round(float(smag_pts[:, 0].mean()), 4), round(float(smag_pts[:, 1].mean()), 4), round(float(smag_pts[:, 2].mean()), 4)],
        # Optical sight axis through factory rear magnifier reticle (dead level at X=0.00, Z=17.65)
        'WPN_RearSight': [round(float(ret_arr[:, 0].mean()), 4), round(float(ret_arr[:, 1].mean()), 4), round(float(ret_arr[:, 2].mean()), 4)],
        'WPN_FrontSight': [round(float(ret_arr[:, 0].mean()), 4), round(float(ret_arr[:, 1].mean() + 30.0), 4), round(float(ret_arr[:, 2].mean()), 4)],
    }

    # Belt station pivots (each station's true 3D centroid!)
    for i in range(9):
        for pref in ('M249_Belt_', 'New_M249_Belt_'):
            pn = f'{pref}{i:02d}'
            bp = part_pts(pn)
            pivots_cm[pn] = [round(float(bp[:, 0].mean()), 4), round(float(bp[:, 1].mean()), 4), round(float(bp[:, 2].mean()), 4)]

    # Compute exact folded rotation for Bipod LegA & LegB matching M249Bipod.h!
    # Convert UE tips & folded tips into Blender WPN_root-local, then into unified cm!
    R_wpn_to_cm = T_WPN_M_TO_CM.to_3x3().normalized()
    ue_tips = [Vector((15.072072983, 0.122409821, -20.265741348)), Vector((-11.324442863, 0.051898956, -22.575149536))]
    ue_fold = [Vector((2.234328985, 25.025917053, -2.567855835)), Vector((-1.754580021, 25.025917053, -2.916841030))]
    bipod_folded_quats = {}
    for idx_leg, nm in enumerate(('M249_BipodLegA', 'M249_BipodLegB')):
        t_bl = R_wpn_to_cm @ Vector((ue_tips[idx_leg].x, -ue_tips[idx_leg].y, ue_tips[idx_leg].z)).normalized()
        f_bl = R_wpn_to_cm @ Vector((ue_fold[idx_leg].x, -ue_fold[idx_leg].y, ue_fold[idx_leg].z)).normalized()
        q = t_bl.rotation_difference(f_bl)  # Blender (w,x,y,z)
        bipod_folded_quats[nm] = [round(float(q.x), 6), round(float(q.y), 6), round(float(q.z), 6), round(float(q.w), 6)]

    # Bounds summary
    bounds = {}
    for pname, o in sorted(created_objs.items()):
        pts = part_pts(pname)
        bounds[pname] = dict(
            tris=sum(max(0, len(p.vertices) - 2) for p in o.data.polygons),
            min=np.round(pts.min(0), 3).tolist(),
            max=np.round(pts.max(0), 3).tolist(),
            ctr=np.round(pts.mean(0), 3).tolist(),
        )
        if not pname.startswith(('M249_Belt_', 'New_M249_Belt_')) or pname.endswith(('_00', '_04', '_08')):
            print(f'PART {pname:20s} tris={bounds[pname]["tris"]:6d} min={bounds[pname]["min"]} max={bounds[pname]["max"]}', flush=True)

    # Carry handle grip bar exact cylinder bounds (Z >= 14.5 cm)
    bar_pts = ch_pts[ch_pts[:, 2] >= 14.5]
    landmarks_cm = dict(
        pistol_grip_min=np.round(rg_arr.min(0), 3).tolist(),
        pistol_grip_max=np.round(rg_arr.max(0), 3).tolist(),
        pistol_grip_ctr=np.round(rg_arr.mean(0), 3).tolist(),
        handguard_min=np.round(hg_arr.min(0), 3).tolist(),
        handguard_max=np.round(hg_arr.max(0), 3).tolist(),
        handguard_ctr=np.round(hg_arr.mean(0), 3).tolist(),
        carry_bar_min=np.round(bar_pts.min(0), 3).tolist(),
        carry_bar_max=np.round(bar_pts.max(0), 3).tolist(),
        carry_bar_ctr=np.round(bar_pts.mean(0), 3).tolist(),
        reticle_ctr=np.round(ret_arr.mean(0), 3).tolist(),
        bipod_folded_quats_xyzw=bipod_folded_quats,
        native_magwell_chute_u_in=np.round(u_in, 6).tolist(),
        native_magwell_mouth_dst_cm=np.round(p_mouth_dst, 4).tolist(),
        smag_fit_scale=SMAG_FIT_SCALE,
        smag_align_matrix_cm=np.round(M_smag_align, 6).tolist(),
        dust_cover_hinge_cm=dust_hinge_piv,
    )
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
        source_fbx=str(M249_FBX),
        pivots_cm=pivots_cm,
        landmarks_cm=landmarks_cm,
        parts=bounds,
        maps=SAVED_MAPS,
        atlases=[s for _, s, _ in MAT_SPECS],
    ), indent=2, ensure_ascii=False), encoding='utf8')

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(MODEL_DIR / 'M249_Body_Master.blend'), compress=True, relative_remap=False)
    print(f'M249_MODEL_READY parts={len(created_objs)} total_tris={sum(b["tris"] for b in bounds.values())}', flush=True)


if __name__ == '__main__':
    main()
