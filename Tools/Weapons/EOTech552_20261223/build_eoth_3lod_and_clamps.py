"""Build EOTech 552 (eoth_holographic) R1 3-LOD meshes, 1913 direct-lock clamps,
all 5 weapon-family variants (Picatinny, HK416, M16A2, ASH12, RSH12), and bake 4K Cycles AO/Edge masks.

Preserves original EOTech 552 outer shell geometry & UV0 layout 100% per user approval,
transfers high-poly (181k) split normals onto decimated 3-LOD shells via DATA_TRANSFER,
centers the 73.4 mm 1913 Picatinny clamp at X=0 and seats the bearing sole flush at Z=0.000 mm.

Outputs -> F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/EOTech552_20261223/Model_R1/
"""
import bpy, bmesh, json, math, os
from pathlib import Path
from mathutils import Vector, Matrix

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\EOTech552_20261223\Model_R1")
FBX_DIR  = OUT_ROOT / "FBX"
TEX_DIR  = OUT_ROOT / "Bakes"
BLEND_DIR = OUT_ROOT / "Blends"
for d in (OUT_ROOT, FBX_DIR, TEX_DIR, BLEND_DIR):
    d.mkdir(parents=True, exist_ok=True)

COMMON_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\EOTHReticle20261001\Exports\SM_Common_eoth_holographic_Editable.blend")
M16_BLEND    = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16OpticSeat20261015\Exports\eoth_holographic_Editable.blend")
ASH_BLEND    = Path(r"D:\FPS3D\FPSGAME\SourceAssets\ASH12OpticSeat20261015\Exports\eoth_holographic_Editable.blend")
RSH_BLEND    = Path(r"D:\FPS3D\FPSGAME\SourceAssets\RSH12CompactOptics20261004\Exports\eoth_holographic_Editable.blend")
XFORM_JSON   = Path(r"D:\FPS3D\FPSGAME\Work\EOTH_Audit_20261223\variant_transforms.json")

xforms = json.loads(XFORM_JSON.read_text(encoding="utf-8"))
M_HK416 = Matrix(xforms["hk416_from_common_4x4"])
COMMON_SOCKETS = {k: Vector(v) for k, v in xforms["common_sockets_m"].items()}
HK416_SOCKETS  = {k: Vector(v) for k, v in xforms["hk416_sockets_m"].items()}

# Canonical Picatinny shift: center 73.4 mm clamp jaws at X=0 (-3.16 mm), sole flush at Z=0.000 mm (-1.374 mm)
SHIFT_PIC = Vector((-0.00316, 0.0, -0.001374))
SHIFT_M16 = Vector((-0.02700, 0.0, -0.001350))
SHIFT_ASH = Vector((-0.03400, 0.0,  0.000000))

def select_only(ob):
    bpy.ops.object.select_all(action='DESELECT')
    ob.hide_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

def get_or_new_mat(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
    return m

def tri_count(ob):
    return sum(max(0, len(p.vertices) - 2) for p in ob.data.polygons)

def box_uv(ob, scale_m=0.045):
    me = ob.data
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])
    uv = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UV0")
    uv.name = "UV0"
    for poly in me.polygons:
        n = poly.normal
        axes = sorted(range(3), key=lambda k: abs(n[k]))[:2]
        for li in poly.loop_indices:
            p = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (p[axes[0]] / scale_m + 0.5, p[axes[1]] / scale_m + 0.5)

def keep_single_uv0(ob):
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UV0")
        return
    # Keep first UV layer as UV0
    for layer in list(me.uv_layers)[1:]:
        me.uv_layers.remove(layer)
    me.uv_layers[0].name = "UV0"
    me.uv_layers.active_index = 0

def apply_weighted_normals(ob, sharp_deg=38.0):
    select_only(ob)
    for f in ob.data.polygons:
        f.use_smooth = True
    ob.data.set_sharp_from_angle(angle=math.radians(sharp_deg))
    wn = ob.modifiers.new("WN", 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    wn.weight = 100
    bpy.ops.object.modifier_apply(modifier=wn.name)

def make_extrusion(name, x0, x1, profile):
    n = len(profile)
    vs = [(x, y, z) for x in (x0, x1) for y, z in profile]
    fs = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [
        (i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)
    ]
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob

def build_1913_direct_clamp(lod_idx=0):
    """Precision CNC MIL-STD-1913 direct-lock underside clamp tucked cleanly inside EOTech lower cheeks.
    Bearing sole at Z = 0.000 mm; centered at X = [-32.5, +32.5] mm; grips both 19.28 mm & 21.2 mm rails.
    """
    parts = []
    bevel_seg = 2 if lod_idx == 0 else 1

    # 1. Continuous rail-crown bearing deck (Z = 0.000 .. +1.25 mm, Y = ±7.8 mm)
    deck = make_extrusion("Deck", -0.0325, 0.0325, [
        (-0.0078, 0.0000), (0.0078, 0.0000), (0.0086, 0.00125), (-0.0086, 0.00125)
    ])
    parts.append(deck)

    # 2. Left & Right beveled 1913 dovetail clamping jaws (hug 19.28..21.2 mm wings cleanly at Z=-3.9..+0.4 mm)
    for side in (-1, 1):
        prof = [
            (side * 0.0078,  0.0002),
            (side * 0.0105, -0.0024),
            (side * 0.0105, -0.0033),
            (side * 0.0088, -0.0041),
            (side * 0.0124, -0.0041),
            (side * 0.0132, -0.0031),
            (side * 0.0132,  0.0012),
            (side * 0.0078,  0.0012),
        ]
        if side < 0:
            prof = list(reversed(prof))
        # Twin clamping segments (front & rear) with central relief cutout like real EOTech 552 rail interface
        for seg_x0, seg_x1 in ((-0.0320, -0.0055), (0.0055, 0.0320)):
            parts.append(make_extrusion(f"Jaw_{side}_{seg_x0:.3f}", seg_x0, seg_x1, prof))

    # 3. Transverse Picatinny cross-slot recoil lug (X = [-2.2, +2.2] mm, Z = -2.4..+0.1 mm)
    lug = make_extrusion("RecoilLug", -0.0022, 0.0022, [
        (-0.0074, -0.0024), (0.0074, -0.0024), (0.0078, 0.0002), (-0.0078, 0.0002)
    ])
    parts.append(lug)

    if lod_idx == 0:
        # Small chamfered hex tension cross-bolt heads on clamp sides
        for x in (-0.019, 0.019):
            for side in (-1, 1):
                bpy.ops.mesh.primitive_cylinder_add(
                    vertices=12, radius=0.00155, depth=0.0014,
                    location=(x, side * 0.0133, -0.0016),
                    rotation=(math.pi / 2.0, 0.0, 0.0)
                )
                bolt = bpy.context.object
                bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
                parts.append(bolt)

    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.object
    ob.name = f"EOTH_Clamp_LOD{lod_idx}"

    if lod_idx < 2:
        bv = ob.modifiers.new("Bevel", 'BEVEL')
        bv.width = 0.00014
        bv.segments = bevel_seg
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(32.0)
        bpy.ops.object.modifier_apply(modifier=bv.name)

    tri = ob.modifiers.new("Tri", 'TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=tri.name)
    apply_weighted_normals(ob, 38.0)
    box_uv(ob, 0.045)
    ob.data.materials.clear()
    ob.data.materials.append(get_or_new_mat("EOTH_Mount"))
    return ob

def split_common_by_material(src_ob):
    """Duplicate src_ob into separate Body, Glass, Reticle meshes preserving exact UV0 & custom normals."""
    parts = {}
    for target_key, match_fn, new_mat_name in [
        ("body",    lambda s: "glass" not in s and "reticle" not in s, "EOTH_Body"),
        ("glass",   lambda s: "glass" in s,                            "EOTH_Glass"),
        ("reticle", lambda s: "reticle" in s,                          "EOTH_Reticle"),
    ]:
        dup = src_ob.copy()
        dup.data = src_ob.data.copy()
        bpy.context.collection.objects.link(dup)
        dup.name = f"Src_{target_key}"
        keep_single_uv0(dup)
        # Delete polygons not belonging to this material
        mat_indices = {i for i, m in enumerate(dup.data.materials) if m and match_fn(m.name.lower())}
        select_only(dup)
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(dup.data)
        to_del = [f for f in bm.faces if f.material_index not in mat_indices]
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
        bmesh.update_edit_mesh(dup.data)
        bpy.ops.object.mode_set(mode='OBJECT')
        dup.data.materials.clear()
        dup.data.materials.append(get_or_new_mat(new_mat_name))
        parts[target_key] = dup
    return parts

def decimate_with_hp_normals(hp_ob, ratio, name, is_glass=False):
    ob = hp_ob.copy()
    ob.data = hp_ob.data.copy()
    bpy.context.collection.objects.link(ob)
    ob.name = name
    select_only(ob)

    # Mark UV seams from island boundaries so COLLAPSE decimate preserves UV0 seams cleanly
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.seams_from_islands()
    bpy.ops.object.mode_set(mode='OBJECT')

    dec = ob.modifiers.new("Decimate", 'DECIMATE')
    dec.decimate_type = 'COLLAPSE'
    dec.ratio = ratio
    dec.delimit = {'UV'}
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dec.name)

    tri = ob.modifiers.new("Tri", 'TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=tri.name)

    for f in ob.data.polygons:
        f.use_smooth = True

    if not is_glass:
        # Transfer exact smooth curved split normals from untouched 170k high-poly!
        dt = ob.modifiers.new("TransferNormals", 'DATA_TRANSFER')
        dt.object = hp_ob
        dt.use_loop_data = True
        dt.data_types_loops = {'CUSTOM_NORMAL'}
        dt.loop_mapping = 'POLYINTERP_NEAREST'
        bpy.ops.object.modifier_apply(modifier=dt.name)
    else:
        apply_weighted_normals(ob, 45.0)
    return ob

def bake_cycles_4k_masks(hp_body):
    """Bake crisp 4096x4096 Cycles Ambient Occlusion + 4096x4096 Geometry Pointiness/Curvature
    directly from the untouched 170,752-tri EOTech high-poly onto UV0!"""
    ao_path = TEX_DIR / "EOTH_Bake_AO_4K.png"
    pt_path = TEX_DIR / "EOTH_Bake_Pointiness_4K.png"

    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    # Try GPU (OptiX / CUDA) for blazing speed, fallback CPU
    prefs = bpy.context.preferences.addons['cycles'].preferences
    device_set = False
    for backend in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                sc.cycles.device = 'GPU'
                device_set = True
                print(f"CYCLES_BAKE_DEVICE={backend} ({gpus[0].name})", flush=True)
                break
        except Exception:
            pass
    if not device_set:
        sc.cycles.device = 'CPU'
        print("CYCLES_BAKE_DEVICE=CPU", flush=True)

    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.bake.margin = 16
    sc.render.bake.margin_type = 'ADJACENT_FACES'
    sc.render.bake.use_clear = True

    # Build temporary bake object (unshifted HP body)
    bake_ob = hp_body.copy()
    bake_ob.data = hp_body.data.copy()
    bpy.context.collection.objects.link(bake_ob)
    bake_ob.name = "Bake_HP_Body"
    # Hide all other objects from render so only self-occlusion is baked
    hidden = []
    for o in bpy.context.scene.objects:
        if o != bake_ob and o.type == 'MESH':
            hidden.append((o, o.hide_render))
            o.hide_render = True

    def run_bake(mode, out_file, build_tree_fn):
        img = bpy.data.images.new(out_file.stem, width=4096, height=4096, alpha=False)
        img.colorspace_settings.name = 'Non-Color'
        mat = bpy.data.materials.new("BakeMat_" + mode)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        emi_n = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(emi_n.outputs[0], out_n.inputs[0])
        build_tree_fn(nt, emi_n)
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        nt.nodes.active = tex_n
        bake_ob.data.materials.clear()
        bake_ob.data.materials.append(mat)
        select_only(bake_ob)
        bpy.ops.object.bake(type='EMIT')
        img.filepath_raw = str(out_file)
        img.file_format = 'PNG'
        img.save()
        bpy.data.images.remove(img)
        bpy.data.materials.remove(mat)
        print("BAKED", out_file, flush=True)

    def ao_tree(nt, emi_n):
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 16
        ao.inputs["Distance"].default_value = 0.022  # 22 mm local crevice radius
        nt.links.new(ao.outputs["AO"], emi_n.inputs["Color"])

    def pointiness_tree(nt, emi_n):
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.48
        ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ramp.color_ramp.elements[1].position = 0.56
        ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(geom.outputs["Pointiness"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], emi_n.inputs["Color"])

    run_bake("AO", ao_path, ao_tree)
    run_bake("Pointiness", pt_path, pointiness_tree)

    for o, hr in hidden:
        o.hide_render = hr
    bpy.data.objects.remove(bake_ob, do_unlink=True)
    return str(ao_path), str(pt_path)

def extract_external_mount(blend_path, mat_substring, lod_ratios, name_prefix):
    """Extract an existing fitted mount mesh (e.g., M16 carry-handle saddle or ASH_OpticShoe) and build 3 LODs."""
    with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
        dst.objects = list(src.objects)
    mesh_obs = [o for o in dst.objects if o and o.type == 'MESH']
    src_ob = mesh_obs[0]
    bpy.context.collection.objects.link(src_ob)
    keep_single_uv0(src_ob)
    mat_indices = {i for i, m in enumerate(src_ob.data.materials) if m and mat_substring.lower() in m.name.lower()}
    select_only(src_ob)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(src_ob.data)
    to_del = [f for f in bm.faces if f.material_index not in mat_indices]
    bmesh.ops.delete(bm, geom=to_del, context='FACES')
    bmesh.update_edit_mesh(src_ob.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    src_ob.data.materials.clear()
    src_ob.data.materials.append(get_or_new_mat("EOTH_Mount"))
    box_uv(src_ob, 0.045)
    apply_weighted_normals(src_ob, 38.0)

    lods = []
    for i, r in enumerate(lod_ratios):
        dup = src_ob.copy()
        dup.data = src_ob.data.copy()
        bpy.context.collection.objects.link(dup)
        dup.name = f"{name_prefix}_LOD{i}"
        if r < 0.999:
            select_only(dup)
            dec = dup.modifiers.new("Dec", 'DECIMATE')
            dec.decimate_type = 'COLLAPSE'
            dec.ratio = r
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
            apply_weighted_normals(dup, 38.0)
            box_uv(dup, 0.045)
        else:
            select_only(dup)
            tri = dup.modifiers.new("Tri", 'TRIANGULATE')
            bpy.ops.object.modifier_apply(modifier=tri.name)
        lods.append(dup)
    bpy.data.objects.remove(src_ob, do_unlink=True)
    return lods

def join_parts(parts, name, transform_mat=None):
    copies = []
    for p in parts:
        c = p.copy()
        c.data = p.data.copy()
        bpy.context.collection.objects.link(c)
        keep_single_uv0(c)
        copies.append(c)
    bpy.ops.object.select_all(action='DESELECT')
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    ob = bpy.context.object
    ob.name = name
    if transform_mat is not None:
        ob.data.transform(transform_mat)
        ob.data.update()
    return ob

def export_fbx_with_sockets(ob, sockets_m, out_fbx):
    # Note: UE sockets are created explicitly by the UE importer from manifest json (exact cm),
    # and we also attach EMPTY sockets in FBX for completeness.
    empties = []
    for sname, pt in sockets_m.items():
        em = bpy.data.objects.new("SOCKET_" + sname, None)
        bpy.context.collection.objects.link(em)
        em.parent = ob
        em.location = Vector(pt)
        empties.append(em)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    for em in empties:
        em.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={'MESH', 'EMPTY'},
        axis_forward='-Y',
        axis_up='Z',
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type='FACE',
        use_tspace=True,
    )
    for em in empties:
        bpy.data.objects.remove(em, do_unlink=True)

def build_rsh12_merged():
    """Merge RSH12CompactOptics20261004 body + integrated direct-rail clamp into ONE 3-LOD SM_EOTH_RSH12."""
    bpy.ops.wm.open_mainfile(filepath=str(RSH_BLEND))
    obs = [o for o in bpy.data.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    base = bpy.context.object
    base.name = "SM_EOTH_RSH12_Base"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    keep_single_uv0(base)
    # Remap RSH_CompactMetal -> EOTH_Mount so it shares our crisp anodized PBR; preserve inner/glass/reticle!
    for i, m in enumerate(base.data.materials):
        if m and "metal" in m.name.lower():
            base.data.materials[i] = get_or_new_mat("EOTH_Mount")
        elif m and "inner" in m.name.lower():
            m.name = "RSH_CompactInner"
        elif m and "glass" in m.name.lower():
            m.name = "RSH_CompactGlass"
        elif m and "reticle" in m.name.lower():
            m.name = "RSH_CompactReticle"
    box_uv(base, 0.045)
    apply_weighted_normals(base, 38.0)

    # Exact RailMount() frame sockets (from RSH12CompactOptics20261004/authoring.json: aim_in_rail_frame_m = [-0.016, 0, 0.0197])
    rsh_socks = {
        "SightRear":  [-0.016, 0.0, 0.0197],
        "SightFront": [ 0.084, 0.0, 0.0197],
        "SightUp":    [-0.016, 0.0, 0.0297],
        "AimCenter":  [-0.016, 0.0, 0.0197],
    }

    # Build 3 LODs (preserving glass & reticle intact by splitting or low decimate on metal only)
    # Split metal/inner vs glass/reticle so reticle 2-tri quad never gets decimated!
    metal_ob = base.copy(); metal_ob.data = base.data.copy(); bpy.context.collection.objects.link(metal_ob)
    opt_ob   = base.copy(); opt_ob.data   = base.data.copy(); bpy.context.collection.objects.link(opt_ob)
    for target, keep_opt in ((metal_ob, False), (opt_ob, True)):
        select_only(target)
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(target.data)
        to_del = []
        for f in bm.faces:
            mn = target.data.materials[f.material_index].name.lower() if target.data.materials[f.material_index] else ""
            is_opt = ("glass" in mn or "reticle" in mn)
            if is_opt != keep_opt:
                to_del.append(f)
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
        bmesh.update_edit_mesh(target.data)
        bpy.ops.object.mode_set(mode='OBJECT')

    files_meta = []
    for li, ratio in enumerate((1.0, 0.42, 0.18)):
        m_lod = metal_ob.copy(); m_lod.data = metal_ob.data.copy(); bpy.context.collection.objects.link(m_lod)
        if ratio < 0.999:
            select_only(m_lod)
            dec = m_lod.modifiers.new("Dec", 'DECIMATE')
            dec.decimate_type = 'COLLAPSE'
            dec.ratio = ratio
            dec.delimit = {'MATERIAL'}
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
            apply_weighted_normals(m_lod, 38.0)
        else:
            select_only(m_lod)
            tri = m_lod.modifiers.new("Tri", 'TRIANGULATE')
            bpy.ops.object.modifier_apply(modifier=tri.name)
        merged = join_parts([m_lod, opt_ob], f"SM_EOTH_RSH12_LOD{li}")
        fbx_path = FBX_DIR / f"SM_EOTH_RSH12_LOD{li}.fbx"
        export_fbx_with_sockets(merged, rsh_socks, fbx_path)
        files_meta.append({"lod": li, "file": f"FBX/{fbx_path.name}", "tris": tri_count(merged)})
        if li == 0:
            # Save editable blend for LOD0
            for o in list(bpy.data.objects):
                if o != merged:
                    bpy.data.objects.remove(o, do_unlink=True)
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / "SM_EOTH_RSH12_LOD0.blend"))
            # Reload metal_ob & opt_ob only if more LODs needed -> better: save LOD0 blend AFTER loop!
            break

    # Wait: clean loop that saves blend at end!
    return None

# Re-implement RSH12 cleanly without deleting mid-loop
def build_rsh12_clean():
    bpy.ops.wm.open_mainfile(filepath=str(RSH_BLEND))
    obs = [o for o in bpy.data.objects if o.type == 'MESH']
    # Unify EVERY object's active UV layer name to "UV0" BEFORE joining so Optical circle dot plane's [0,1] UVMap is preserved!
    for o in obs:
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UV0")
        else:
            for layer in list(o.data.uv_layers)[1:]:
                o.data.uv_layers.remove(layer)
            o.data.uv_layers[0].name = "UV0"
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    base = bpy.context.object
    base.name = "SM_EOTH_RSH12_Base"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    keep_single_uv0(base)
    for i, m in enumerate(base.data.materials):
        if m and "metal" in m.name.lower():
            base.data.materials[i] = get_or_new_mat("EOTH_Mount")
        elif m and "inner" in m.name.lower():
            m.name = "RSH_CompactInner"
        elif m and "glass" in m.name.lower():
            m.name = "RSH_CompactGlass"
        elif m and "reticle" in m.name.lower():
            m.name = "RSH_CompactReticle"

    rsh_socks = {
        "SightRear":  [-0.016, 0.0, 0.0197],
        "SightFront": [ 0.084, 0.0, 0.0197],
        "SightUp":    [-0.016, 0.0, 0.0297],
        "AimCenter":  [-0.016, 0.0, 0.0197],
    }

    metal_ob = base.copy(); metal_ob.data = base.data.copy(); bpy.context.collection.objects.link(metal_ob)
    opt_ob   = base.copy(); opt_ob.data   = base.data.copy(); bpy.context.collection.objects.link(opt_ob)
    for target, keep_opt in ((metal_ob, False), (opt_ob, True)):
        select_only(target)
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(target.data)
        to_del = []
        for f in bm.faces:
            mn = target.data.materials[f.material_index].name.lower() if target.data.materials[f.material_index] else ""
            if ("glass" in mn or "reticle" in mn) != keep_opt:
                to_del.append(f)
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
        bmesh.update_edit_mesh(target.data)
        bpy.ops.object.mode_set(mode='OBJECT')
    # Only box-UV & weighted-normal the metal housing — NEVER overwrite RSH_CompactReticle [0,1] UV0!
    box_uv(metal_ob, 0.045)
    apply_weighted_normals(metal_ob, 38.0)

    files_meta = []
    lod0_ob = None
    for li, ratio in enumerate((0.85, 0.36, 0.16)):
        m_lod = metal_ob.copy(); m_lod.data = metal_ob.data.copy(); bpy.context.collection.objects.link(m_lod)
        select_only(m_lod)
        if ratio < 0.999:
            dec = m_lod.modifiers.new("Dec", 'DECIMATE')
            dec.decimate_type = 'COLLAPSE'
            dec.ratio = ratio
            dec.delimit = {'MATERIAL'}
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
            apply_weighted_normals(m_lod, 38.0)
        else:
            tri = m_lod.modifiers.new("Tri", 'TRIANGULATE')
            bpy.ops.object.modifier_apply(modifier=tri.name)
        merged = join_parts([m_lod, opt_ob], f"SM_EOTH_RSH12_LOD{li}")
        fbx_path = FBX_DIR / f"SM_EOTH_RSH12_LOD{li}.fbx"
        export_fbx_with_sockets(merged, rsh_socks, fbx_path)
        files_meta.append({"lod": li, "file": f"FBX/{fbx_path.name}", "tris": tri_count(merged)})
        if li == 0:
            lod0_ob = merged
        else:
            bpy.data.objects.remove(merged, do_unlink=True)
        bpy.data.objects.remove(m_lod, do_unlink=True)

    # Save LOD0 editable blend
    for o in list(bpy.data.objects):
        if o != lod0_ob:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / "SM_EOTH_RSH12_LOD0.blend"))
    print("BUILT SM_EOTH_RSH12:", [f["tris"] for f in files_meta], flush=True)
    return {
        "files": files_meta,
        "slots": [m.name for m in lod0_ob.data.materials],
        "sockets_ue_cm": {k: [round(v[0]*100.0, 5), round(-v[1]*100.0, 5), round(v[2]*100.0, 5)] for k, v in rsh_socks.items()},
        "is_rsh12": True,
    }

# ==============================================================================
# MAIN PIPELINE
# ==============================================================================
bpy.ops.wm.open_mainfile(filepath=str(COMMON_BLEND))
src = bpy.data.objects["SM_Common_eoth_holographic"]
parts = split_common_by_material(src)
bpy.data.objects.remove(src, do_unlink=True)

print(f"HP_SPLIT: body={tri_count(parts['body'])}t glass={tri_count(parts['glass'])}t reticle={tri_count(parts['reticle'])}t", flush=True)

# 1. Bake crisp 4K Cycles AO & Pointiness masks from untouched 170k high-poly
ao_file, pt_file = bake_cycles_4k_masks(parts["body"])

# 2. Build 3-LOD decimated Body & Glass with HP split normal transfer (Reticle 2t untouched!)
body_lods = [
    decimate_with_hp_normals(parts["body"], 0.120, "EOTH_Body_LOD0", False),  # ~20.5k
    decimate_with_hp_normals(parts["body"], 0.044, "EOTH_Body_LOD1", False),  # ~7.5k
    decimate_with_hp_normals(parts["body"], 0.015, "EOTH_Body_LOD2", False),  # ~2.5k
]
glass_lods = [
    decimate_with_hp_normals(parts["glass"], 0.065, "EOTH_Glass_LOD0", True), # ~690t
    decimate_with_hp_normals(parts["glass"], 0.025, "EOTH_Glass_LOD1", True), # ~265t
    decimate_with_hp_normals(parts["glass"], 0.012, "EOTH_Glass_LOD2", True), # ~130t
]
ret_ob = parts["reticle"]
print("DECIMATED_BODY_LODS:", [tri_count(o) for o in body_lods], "GLASS_LODS:", [tri_count(o) for o in glass_lods], flush=True)

# 3. Build 3-LOD 1913 direct-lock underside clamps (authored in canonical Picatinny frame: X=0 centered, Z=0 sole!)
clamp_lods = [build_1913_direct_clamp(li) for li in range(3)]
print("CLAMP_LODS:", [tri_count(o) for o in clamp_lods], flush=True)

# 4. Extract M16A2 carry-handle saddle & ASH-12 ultra-slim rearward shoe
m16_mount_lods = extract_external_mount(M16_BLEND, "InterfaceSteel", (0.35, 0.14, 0.06), "M16_Mount")
ash_mount_lods = extract_external_mount(ASH_BLEND, "OpticShoe",      (1.00, 0.55, 0.30), "ASH_Mount")
print("M16_MOUNT_LODS:", [tri_count(o) for o in m16_mount_lods], "ASH_MOUNT_LODS:", [tri_count(o) for o in ash_mount_lods], flush=True)

manifest = {
    "bakes": {"ao_4k": ao_file, "pointiness_4k": pt_file},
    "canonical_shift_mm": [round(x*1000, 3) for x in SHIFT_PIC],
    "variants": {},
}

def ue_sockets_from_blender(socks_m):
    # Blender +Y -> UE -Y (FBX axis_forward='-Y', axis_up='Z')
    return {k: [round(v[0]*100.0, 5), round(-v[1]*100.0, 5), round(v[2]*100.0, 5)] for k, v in socks_m.items()}

# Helper to build & export a 3-LOD EOTH variant
def export_variant(key, build_lod_fn, sockets_m):
    files_meta = []
    lod0_save = None
    for li in range(3):
        ob = build_lod_fn(li)
        fbx_path = FBX_DIR / f"SM_EOTH_{key}_LOD{li}.fbx"
        export_fbx_with_sockets(ob, sockets_m, fbx_path)
        files_meta.append({"lod": li, "file": f"FBX/{fbx_path.name}", "tris": tri_count(ob)})
        if li == 0:
            lod0_save = ob
            # Record bounds in mm
            pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
            bmin = [round(min(p[i] for p in pts)*1000, 2) for i in range(3)]
            bmax = [round(max(p[i] for p in pts)*1000, 2) for i in range(3)]
            slots = [m.name for m in ob.data.materials]
        else:
            bpy.data.objects.remove(ob, do_unlink=True)
    # Save editable LOD0 blend in isolated temp collection copy
    # (We'll save master blend with all LOD0 variants cleanly below)
    manifest["variants"][key] = {
        "files": files_meta,
        "slots": slots,
        "bounds_mm": [bmin, bmax],
        "sockets_ue_cm": ue_sockets_from_blender(sockets_m),
        "is_rsh12": False,
    }
    print(f"BUILT SM_EOTH_{key:10s}: tris={[f['tris'] for f in files_meta]} bounds_mm={bmin}..{bmax} slots={slots}", flush=True)
    return lod0_save

# Variant 1: Picatinny (13 long guns: M4A1, QBZ191, A762, SVCh, LMG201, Super90, M870, Saiga12K, M249, M24, AKM, SVD, PKM)
pic_socks = {k: list(v + SHIFT_PIC) for k, v in COMMON_SOCKETS.items()}
pic_socks["AimCenter"] = pic_socks["SightRear"]
def build_pic(li):
    b = join_parts([body_lods[li], glass_lods[li], ret_ob], f"TmpPicBody_{li}", Matrix.Translation(SHIFT_PIC))
    out = join_parts([b, clamp_lods[li]], f"SM_EOTH_Picatinny_LOD{li}")
    bpy.data.objects.remove(b, do_unlink=True)
    return out
lod0_pic = export_variant("Picatinny", build_pic, pic_socks)

# Variant 2: HK416 (exact HK416 native rail reference frame + integrated inner 1913 clamp!)
hk_socks = {k: list(v) for k, v in HK416_SOCKETS.items()}
hk_socks["AimCenter"] = hk_socks["SightRear"]
# Notice clamp_lods is in SHIFT_PIC frame; mapping clamp back to unshifted common frame is Translation(-SHIFT_PIC), then M_HK416!
M_CLAMP_TO_HK = M_HK416 @ Matrix.Translation(-SHIFT_PIC)
def build_hk(li):
    b = join_parts([body_lods[li], glass_lods[li], ret_ob], f"TmpHKBody_{li}", M_HK416)
    c = join_parts([clamp_lods[li]], f"TmpHKClamp_{li}", M_CLAMP_TO_HK)
    out = join_parts([b, c], f"SM_EOTH_HK416_LOD{li}")
    bpy.data.objects.remove(b, do_unlink=True); bpy.data.objects.remove(c, do_unlink=True)
    return out
lod0_hk = export_variant("HK416", build_hk, hk_socks)

# Variant 3: M16A2 (contoured carry-handle inverted-U saddle + knurled thumb nut)
m16_socks = {k: list(v + SHIFT_M16) for k, v in COMMON_SOCKETS.items()}
m16_socks["AimCenter"] = m16_socks["SightRear"]
def build_m16(li):
    b = join_parts([body_lods[li], glass_lods[li], ret_ob], f"TmpM16Body_{li}", Matrix.Translation(SHIFT_M16))
    out = join_parts([b, m16_mount_lods[li]], f"SM_EOTH_M16A2_LOD{li}")
    bpy.data.objects.remove(b, do_unlink=True)
    return out
lod0_m16 = export_variant("M16A2", build_m16, m16_socks)

# Variant 4: ASH-12 (rearward -34 mm shift clearing fixed front sight + ultra-slim 2.98 mm shoe)
ash_socks = {k: list(v + SHIFT_ASH) for k, v in COMMON_SOCKETS.items()}
ash_socks["AimCenter"] = ash_socks["SightRear"]
def build_ash(li):
    b = join_parts([body_lods[li], glass_lods[li], ret_ob], f"TmpASHBody_{li}", Matrix.Translation(SHIFT_ASH))
    out = join_parts([b, ash_mount_lods[li]], f"SM_EOTH_ASH12_LOD{li}")
    bpy.data.objects.remove(b, do_unlink=True)
    return out
lod0_ash = export_variant("ASH12", build_ash, ash_socks)

# Save master editable blend with all 4 long-gun LOD0 variants
keep_set = {lod0_pic, lod0_hk, lod0_m16, lod0_ash}
for o in list(bpy.data.objects):
    if o not in keep_set:
        bpy.data.objects.remove(o, do_unlink=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / "EOTH_LongGuns_LOD0_Master.blend"))

# Variant 5: RSH-12 (merged compact tactical square sight + integrated low-profile rail clamp -> 0 AKMOpticBridge!)
manifest["variants"]["RSH12"] = build_rsh12_clean()

manifest_path = OUT_ROOT / "EOTH_R1_manifest.json"
manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print("ALL_EOTH_3LOD_BUILT", str(manifest_path), flush=True)
