"""Extract the project's official PKM editable model (SK_PKM_Manny_Modular.fbx),
all 12 articulated mechanical assemblies + 2x21 articulated ammo-belt stations,
and 8 PBR texture atlases (including AmmoBox30 military olive-green box paint)
into unified cm space (+X right, +Y forward, +Z up, det=+1) for ModernGL review & Blender 5.1 master."""
from pathlib import Path
import bpy, bmesh, json, math, shutil
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'
MAPS_DIR = MODEL_DIR / 'Maps'
MAPS_DIR.mkdir(parents=True, exist_ok=True)

PKM_FBX = PRJ / 'SourceAssets/PKMLowpoly20260922/Accessories14/Exports/SK_PKM_Manny_Modular.fbx'
TEX_BIPOD = PRJ / 'SourceAssets/PKMLowpoly20260922/Bipod07/Textures'
TEX_BELT = PRJ / 'SourceAssets/PKMLowpoly20260922/Belt08/Textures'
TEX_REF01 = PRJ / 'SourceAssets/PKMLowpoly20260922/Refinement01/Textures'
TEX_WOOD = PRJ / 'SourceAssets/AKMIntegration20260910/Redwood/Wood051'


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


def _pack_orm(rough_path, dst_orm, metal_val=0.0, rough_scale=1.0, rough_bias=0.0, max_dim=2048):
    r_rgba, (w, h) = _load_rgba(rough_path)
    if max(w, h) > max_dim:
        im = bpy.data.images.load(str(rough_path), check_existing=False)
        im.scale(max_dim, max_dim)
        buf = np.empty(max_dim * max_dim * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        bpy.data.images.remove(im)
        r_rgba = buf.reshape(max_dim, max_dim, 4)
        h, w = max_dim, max_dim
    rough = np.clip(r_rgba[:, :, 0] * rough_scale + rough_bias, 0.08, 0.96)
    orm = np.zeros((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0
    orm[:, :, 1] = rough
    orm[:, :, 2] = float(metal_val)
    _save_rgb_png(orm, dst_orm)


def build_pbr_maps():
    # 1. Body (4K -> keep 2K for fast review & crisp detail)
    shutil.copy2(TEX_BIPOD / 'T_PKM_QBZ_Body_BaseColor.png', MAPS_DIR / 'T_PKM_Body_BaseColor.png')
    shutil.copy2(TEX_BIPOD / 'T_PKM_QBZ_Body_Normal.png', MAPS_DIR / 'T_PKM_Body_NormalGL.png')
    shutil.copy2(TEX_BIPOD / 'T_PKM_QBZ_Body_ORM.png', MAPS_DIR / 'T_PKM_Body_ORM.png')

    # 2. OliveBox (exact AmmoBox30 OlivePaint.hlsl linear olive (.047, .065, .025) + metallic=0 + subtle matte coating)
    bc_srgb, (w, h) = _load_rgba(TEX_BIPOD / 'T_PKM_QBZ_Body_BaseColor.png', (2048, 2048))
    orm_src, _ = _load_rgba(TEX_BIPOD / 'T_PKM_QBZ_Body_ORM.png', (2048, 2048))
    bc_lin = np.power(np.clip(bc_srgb[:, :, :3], 0.0, 1.0), 2.2)
    lum = 0.2126 * bc_lin[:, :, 0] + 0.7152 * bc_lin[:, :, 1] + 0.0722 * bc_lin[:, :, 2]
    var = np.clip(lum / 0.028, 0.85, 1.12)[..., None]
    olive_lin = np.array([0.047, 0.065, 0.025], dtype=np.float32)[None, None, :] * var
    # Subtle steel-wear highlight where source ORM roughness is very low (edge scratches)
    wear = np.clip((0.36 - orm_src[:, :, 1]) * 3.5, 0.0, 0.35)[..., None]
    box_lin = olive_lin * (1.0 - wear * 0.45) + wear * np.array([0.065, 0.068, 0.070], dtype=np.float32)
    box_srgb = np.power(np.clip(box_lin, 0.0, 1.0), 1.0 / 2.2)
    _save_rgb_png(box_srgb, MAPS_DIR / 'T_PKM_OliveBox_BaseColor.png')
    shutil.copy2(TEX_BIPOD / 'T_PKM_QBZ_Body_Normal.png', MAPS_DIR / 'T_PKM_OliveBox_NormalGL.png')
    box_orm = orm_src[:, :, :3].copy()
    box_orm[:, :, 1] = np.clip(box_orm[:, :, 1] * 0.78 + 0.24, 0.44, 0.84)  # matte military paint
    box_orm[:, :, 2] = np.clip(wear[:, :, 0] * 0.85, 0.0, 0.30)            # paint metallic=0, subtle worn edge
    _save_rgb_png(box_orm, MAPS_DIR / 'T_PKM_OliveBox_ORM.png')

    # 3. Steel
    shutil.copy2(TEX_BIPOD / 'T_PKM_QBZ_Steel_BaseColor.png', MAPS_DIR / 'T_PKM_Steel_BaseColor.png')
    shutil.copy2(TEX_BIPOD / 'T_PKM_QBZ_Steel_Normal.png', MAPS_DIR / 'T_PKM_Steel_NormalGL.png')
    shutil.copy2(TEX_BIPOD / 'T_PKM_QBZ_Steel_ORM.png', MAPS_DIR / 'T_PKM_Steel_ORM.png')

    # 4. WoodStock (laminated redwood stock)
    shutil.copy2(TEX_WOOD / 'Wood051_2K-JPG_Color.jpg', MAPS_DIR / 'T_PKM_WoodStock_BaseColor.jpg')
    shutil.copy2(TEX_WOOD / 'Wood051_2K-JPG_NormalGL.jpg', MAPS_DIR / 'T_PKM_WoodStock_NormalGL.jpg')
    _pack_orm(TEX_WOOD / 'Wood051_2K-JPG_Roughness.jpg', MAPS_DIR / 'T_PKM_WoodStock_ORM.png', metal_val=0.0, rough_scale=0.82, rough_bias=0.08)

    # 5. WoodGrip (bakelite/wood pistol grip)
    shutil.copy2(TEX_BIPOD / 'PKM_WoodGripPanel_BaseColor.png', MAPS_DIR / 'T_PKM_WoodGrip_BaseColor.png')
    shutil.copy2(TEX_BIPOD / 'PKM_WoodGripPanel_Normal.png', MAPS_DIR / 'T_PKM_WoodGrip_NormalGL.png')
    _pack_orm(TEX_BIPOD / 'PKM_WoodGripPanel_Roughness.png', MAPS_DIR / 'T_PKM_WoodGrip_ORM.png', metal_val=0.0, rough_scale=0.88, rough_bias=0.06)

    # 6. BeltLink (dark phosphated steel belt links)
    shutil.copy2(TEX_BELT / 'T_PKM_Belt08_BaseColor.png', MAPS_DIR / 'T_PKM_BeltLink_BaseColor.png')
    shutil.copy2(TEX_BELT / 'T_PKM_Belt08_Normal.png', MAPS_DIR / 'T_PKM_BeltLink_NormalGL.png')
    shutil.copy2(TEX_BELT / 'T_PKM_Belt08_ORM.png', MAPS_DIR / 'T_PKM_BeltLink_ORM.png')

    # 7. CaseLacquer (7.62x54R lacquered steel cartridge case)
    shutil.copy2(TEX_REF01 / 'PKM_CaseLacquer_BaseColor.png', MAPS_DIR / 'T_PKM_CaseLacquer_BaseColor.png')
    shutil.copy2(TEX_REF01 / 'PKM_CaseLacquer_Normal.png', MAPS_DIR / 'T_PKM_CaseLacquer_NormalGL.png')
    _pack_orm(TEX_REF01 / 'PKM_CaseLacquer_Roughness.png', MAPS_DIR / 'T_PKM_CaseLacquer_ORM.png', metal_val=0.72, rough_scale=0.75, rough_bias=0.08)

    # 8. CopperJacket (copper FMJ projectile tip)
    shutil.copy2(TEX_REF01 / 'PKM_CopperJacket_BaseColor.png', MAPS_DIR / 'T_PKM_CopperJacket_BaseColor.png')
    shutil.copy2(TEX_REF01 / 'PKM_CopperJacket_Normal.png', MAPS_DIR / 'T_PKM_CopperJacket_NormalGL.png')
    _pack_orm(TEX_REF01 / 'PKM_CopperJacket_Roughness.png', MAPS_DIR / 'T_PKM_CopperJacket_ORM.png', metal_val=0.92, rough_scale=0.68, rough_bias=0.06)


MAT_SPECS = [
    ('M_PKM_Body', 'Body', ['T_PKM_Body_BaseColor.png', 'T_PKM_Body_NormalGL.png', 'T_PKM_Body_ORM.png']),
    ('M_PKM_OliveBox', 'OliveBox', ['T_PKM_OliveBox_BaseColor.png', 'T_PKM_OliveBox_NormalGL.png', 'T_PKM_OliveBox_ORM.png']),
    ('M_PKM_Steel', 'Steel', ['T_PKM_Steel_BaseColor.png', 'T_PKM_Steel_NormalGL.png', 'T_PKM_Steel_ORM.png']),
    ('M_PKM_WoodStock', 'WoodStock', ['T_PKM_WoodStock_BaseColor.jpg', 'T_PKM_WoodStock_NormalGL.jpg', 'T_PKM_WoodStock_ORM.png']),
    ('M_PKM_WoodGrip', 'WoodGrip', ['T_PKM_WoodGrip_BaseColor.png', 'T_PKM_WoodGrip_NormalGL.png', 'T_PKM_WoodGrip_ORM.png']),
    ('M_PKM_BeltLink', 'BeltLink', ['T_PKM_BeltLink_BaseColor.png', 'T_PKM_BeltLink_NormalGL.png', 'T_PKM_BeltLink_ORM.png']),
    ('M_PKM_CaseLacquer', 'CaseLacquer', ['T_PKM_CaseLacquer_BaseColor.png', 'T_PKM_CaseLacquer_NormalGL.png', 'T_PKM_CaseLacquer_ORM.png']),
    ('M_PKM_CopperJacket', 'CopperJacket', ['T_PKM_CopperJacket_BaseColor.png', 'T_PKM_CopperJacket_NormalGL.png', 'T_PKM_CopperJacket_ORM.png']),
]
ATLAS_IDX = {short: i for i, (_, short, _) in enumerate(MAT_SPECS)}
SAVED_MAPS = {short: files for _, short, files in MAT_SPECS}


def classify_slot(slot_name):
    if slot_name.startswith('MI_Manny'):
        return None
    if '__OldBox' in slot_name or '__NewBox' in slot_name:
        return 'OliveBox'
    if 'CopperJacket' in slot_name:
        return 'CopperJacket'
    if 'CaseLacquer' in slot_name:
        return 'CaseLacquer'
    if 'BeltLinkSteel' in slot_name:
        return 'BeltLink'
    if 'WoodGripPanel' in slot_name:
        return 'WoodGrip'
    if 'LaminatedWood' in slot_name:
        return 'WoodStock'
    if 'QBZ_Steel' in slot_name:
        return 'Steel'
    return 'Body'


def map_vg_to_part(vg_name):
    if vg_name.startswith('PKM_Belt_Link_'):
        idx = int(vg_name.split('_')[-1])
        return f'PKM_Belt_{idx:02d}'
    if vg_name.startswith('New_PKM_Belt_Link_'):
        idx = int(vg_name.split('_')[-1])
        return f'New_PKM_Belt_{idx:02d}'
    if vg_name in (
        'WPN_root', 'PKM_Cover', 'PKM_Tray', 'PKM_Latch', 'PKM_Charge',
        'PKM_InnerCarrier', 'PKM_Trigger', 'PKM_Box', 'PKM_BoxLid',
        'PKM_EmptyLink', 'New_PKM_Box', 'New_PKM_BoxLid',
    ):
        return vg_name
    if vg_name.startswith('PKM_Belt_') or vg_name.startswith('New_PKM_Belt_'):
        return vg_name
    return 'WPN_root'


def make_pbr_mat(name, files):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()
    bs = nodes.new('ShaderNodeBsdfPrincipled')
    bs.location = (100, 0)
    out = nodes.new('ShaderNodeOutputMaterial')
    out.location = (420, 0)
    links.new(bs.outputs[0], out.inputs['Surface'])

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


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_pbr_maps()
    bpy.ops.import_scene.fbx(filepath=str(PKM_FBX))

    arm = bpy.data.objects['PKM_Manny_Rig']
    src_obj = bpy.data.objects['PKM08_ExportAssembly']
    wpn_b = arm.data.bones['WPN_root']
    M_wpn = arm.matrix_world @ wpn_b.matrix_local
    M_wpn_inv = M_wpn.inverted()
    TO_CM = Matrix.Diagonal((-100.0, -100.0, 100.0, 1.0))
    XF = TO_CM @ M_wpn_inv @ src_obj.matrix_world

    # Record all key pivots in unified cm (+X right, +Y forward, +Z up)
    pivots_cm = {}
    for b in arm.data.bones:
        if b.name.startswith(('WPN_', 'PKM_', 'New_PKM_')):
            p_cm = TO_CM @ (M_wpn_inv @ (arm.matrix_world @ b.head_local))
            pivots_cm[b.name] = [round(float(p_cm.x), 4), round(float(p_cm.y), 4), round(float(p_cm.z), 4)]

    # Transform source mesh vertices once into unified cm
    src_mesh = src_obj.data
    src_mesh.transform(XF)
    src_mesh.calc_loop_triangles()

    # Classify each vertex to its articulated PKM part
    vg_names = [vg.name for vg in src_obj.vertex_groups]
    v_part = ['WPN_root'] * len(src_mesh.vertices)
    for vi, v in enumerate(src_mesh.vertices):
        if v.groups:
            dom = max(v.groups, key=lambda g: g.weight)
            v_part[vi] = map_vg_to_part(vg_names[dom.group])

    slot_atlases = [classify_slot(m.name if m else '') for m in src_mesh.materials]
    uv_data = src_mesh.uv_layers.active.data if src_mesh.uv_layers.active else None

    # Pre-read vertex coords & normals for blazing-fast numpy slicing
    n_v = len(src_mesh.vertices)
    v_co = np.empty(n_v * 3, dtype=np.float32)
    src_mesh.vertices.foreach_get('co', v_co)
    v_co = v_co.reshape(n_v, 3)

    # Separate the discrete barrel carry handle assembly (wood grip + rivets + stamped arm + collar clasp)
    # from WPN_root onto its own articulated part `PKM_CarryHandle` (pivots around barrel axis [0.0, 33.15, 7.785]).
    from collections import deque
    wpn_adj = {}
    v_atlases = [set() for _ in range(n_v)]
    for poly in src_mesh.polygons:
        at = slot_atlases[poly.material_index]
        if at is None:
            continue
        pverts = poly.vertices[:]
        if v_part[pverts[0]] != 'WPN_root':
            continue
        for a in pverts:
            v_atlases[a].add(at)
            wpn_adj.setdefault(a, set())
        for k in range(len(pverts)):
            a, b = pverts[k], pverts[(k + 1) % len(pverts)]
            wpn_adj[a].add(b)
            wpn_adj[b].add(a)

    visited = set()
    ch_verts = set()
    for start_v in wpn_adj:
        if start_v in visited:
            continue
        q = deque([start_v])
        visited.add(start_v)
        comp = []
        comp_ats = set()
        while q:
            cur = q.popleft()
            comp.append(cur)
            comp_ats.update(v_atlases[cur])
            for nb in wpn_adj[cur]:
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        pts_c = v_co[comp]
        mn, mx = pts_c.min(0), pts_c.max(0)
        is_wood_ch = ('WoodStock' in comp_ats) and (mn[1] > 15.0)
        is_metal_ch = (
            ('Body' in comp_ats) and (mn[1] >= 20.0) and (mx[1] <= 34.65)
            and (mn[2] >= 8.00) and (mx[0] <= -0.40)
            and not (abs(float(mx[0] - mn[0])) < 0.05 and mn[1] < 27.0)
        )
        if is_wood_ch or is_metal_ch:
            ch_verts.update(comp)
    for vi in ch_verts:
        v_part[vi] = 'PKM_CarryHandle'
    pivots_cm['PKM_CarryHandle'] = [0.0, 33.15, 7.785]
    print(f'SEPARATED PKM_CarryHandle: verts={len(ch_verts)} pivot=[0.0, 33.15, 7.785]', flush=True)

    v_no = np.empty(n_v * 3, dtype=np.float32)
    src_mesh.vertices.foreach_get('normal', v_no)
    v_no = v_no.reshape(n_v, 3)

    # Group triangles by (part_name, atlas_short)
    tri_buckets = {}
    poly_part_atlas = {}
    for lt in src_mesh.loop_triangles:
        atlas_short = slot_atlases[lt.material_index]
        if atlas_short is None:
            continue  # Skip Manny arm geometry
        v0, v1, v2 = lt.vertices[0], lt.vertices[1], lt.vertices[2]
        # Dominant part across triangle vertices (all 3 share the same rigid bone on PKM)
        p0 = v_part[v0]
        key = (p0, atlas_short)
        tri_buckets.setdefault(key, []).append(lt.loops[:])

    # Also build clean Blender PBR materials and split objects for PKM_Body_Master.blend
    mats = {short: make_pbr_mat(mname, files) for mname, short, files in MAT_SPECS}

    # Build ModernGL buffers + bounds
    mesh_records = []
    body_npz = {}
    bounds = {}
    loop_vi = np.empty(len(src_mesh.loops), dtype=np.int32)
    src_mesh.loops.foreach_get('vertex_index', loop_vi)
    if uv_data:
        loop_uv = np.empty(len(src_mesh.loops) * 2, dtype=np.float32)
        uv_data.foreach_get('uv', loop_uv)
        loop_uv = loop_uv.reshape(-1, 2)
    else:
        loop_uv = np.zeros((len(src_mesh.loops), 2), dtype=np.float32)

    # Compute overall bounds per part (merged across atlases) + per-bucket vertex buffers
    part_pts_all = {}
    for j, ((part_name, atlas_short), loop_trips) in enumerate(sorted(tri_buckets.items())):
        loops_arr = np.array(loop_trips, dtype=np.int32).ravel()
        vids = loop_vi[loops_arr]
        co = v_co[vids]
        no = v_no[vids]
        uv = loop_uv[loops_arr]
        buf = np.concatenate([co, no, uv], axis=1).astype(np.float32)
        body_npz[str(j)] = buf
        mesh_records.append([f'{part_name}__{atlas_short}', part_name, ATLAS_IDX[atlas_short]])
        part_pts_all.setdefault(part_name, []).append(co)

    for pname, chunks in sorted(part_pts_all.items()):
        pts = np.vstack(chunks)
        bounds[pname] = dict(
            tris=len(pts) // 3,
            min=np.round(pts.min(0), 3).tolist(),
            max=np.round(pts.max(0), 3).tolist(),
            ctr=np.round(pts.mean(0), 3).tolist(),
        )
        if not pname.startswith(('PKM_Belt_', 'New_PKM_Belt_')) or pname.endswith(('_00', '_06', '_12', '_20')):
            print(f'PART {pname:22s} tris={bounds[pname]["tris"]:6d} min={bounds[pname]["min"]} max={bounds[pname]["max"]}', flush=True)

    # Extract pistol grip & receiver wood/metal landmarks for tight-grip calibration
    grip_pts = []
    for lt in src_mesh.loop_triangles:
        if slot_atlases[lt.material_index] == 'WoodGrip':
            for vi in lt.vertices:
                grip_pts.append(v_co[vi])
    grip_arr = np.array(grip_pts, dtype=np.float32)
    landmarks_cm = dict(
        pistol_grip_min=np.round(grip_arr.min(0), 3).tolist(),
        pistol_grip_max=np.round(grip_arr.max(0), 3).tolist(),
        pistol_grip_ctr=np.round(grip_arr.mean(0), 3).tolist(),
    )
    print(f'PISTOL_GRIP_CM: min={landmarks_cm["pistol_grip_min"]} max={landmarks_cm["pistol_grip_max"]} ctr={landmarks_cm["pistol_grip_ctr"]}', flush=True)

    # Build clean Blender objects (one per rigid part, with per-face material indices!) for PKM_Body_Master.blend
    # Group polygons by part_name
    poly_by_part = {}
    for poly in src_mesh.polygons:
        atlas_short = slot_atlases[poly.material_index]
        if atlas_short is None:
            continue
        p0 = v_part[poly.vertices[0]]
        poly_by_part.setdefault(p0, []).append((poly.index, ATLAS_IDX[atlas_short]))

    mat_list = [mats[short] for _, short, _ in MAT_SPECS]
    bm_src = bmesh.new()
    bm_src.from_mesh(src_mesh)
    bm_src.faces.ensure_lookup_table()
    uv_lay_src = bm_src.loops.layers.uv.active

    created_objs = []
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
        created_objs.append(o)

    bm_src.free()

    # Clean up imported FBX source objects
    keep = set(created_objs)
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    sc = bpy.context.scene
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'

    np.savez_compressed(WORK / 'body.npz', **body_npz)
    (WORK / 'mesh.json').write_text(json.dumps(mesh_records, indent=2), encoding='utf8')
    (WORK / 'parts_meta.json').write_text(json.dumps(dict(
        source_fbx=str(PKM_FBX),
        pivots_cm=pivots_cm,
        landmarks_cm=landmarks_cm,
        parts=bounds,
        maps=SAVED_MAPS,
        atlases=[s for _, s, _ in MAT_SPECS],
    ), indent=2, ensure_ascii=False), encoding='utf8')

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(MODEL_DIR / 'PKM_Body_Master.blend'), compress=True, relative_remap=False)
    print(f'PKM_MODEL_READY parts={len(created_objs)} buckets={len(mesh_records)} total_tris={sum(b["tris"] for b in bounds.values())}', flush=True)


if __name__ == '__main__':
    main()
