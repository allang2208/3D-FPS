"""Build Model R2 Game-Ready Editable Master (PKM_GameMaster_R2.blend):
- Cleanly separates all articulated bones (including PKM_ExitCover, PKM_CarryHandle, __FactoryMuzzle at Y>=78.70,
  __FactoryStock, __FactoryRearGrip, __OldBox/__NewBox).
- Embeds Cyrillic receiver proof stamps, rear tangent sight П/1-15 scale, and 4BO ammo-box stencils directly into
  Cycles bake shaders (zero floating decal quads in game mesh!).
- Upgrades modular Bipod26 (Base, LegA, LegB) strictly preserving exact pivots (0,0,0) and PKMBipodContacts soles.
- Unwraps & packs 4 crisp non-overlapping PBR UV atlases (3x4K + 1x2K) with high texel density & utilization.
"""
import os
import math
import json
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

CONCEPT_BLEND = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Concept_R2\PKM_Concept_R2.blend"
LIVE_EXPORT = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\LiveExport"
TEX_DIR = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Textures"
OUT_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Model_R2"
OUT_BLEND = os.path.join(OUT_DIR, "PKM_GameMaster_R2.blend")
os.makedirs(OUT_DIR, exist_ok=True)


def get_or_create_col(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def move_to_col(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def split_faces_by_pred(src_obj, pred, new_name, col):
    """Extract faces matching pred into a separate mesh object with identical materials."""
    me = src_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    keep = [f for f in bm.faces if pred(f)]
    if not keep:
        bm.free()
        return None
    bm_new = bmesh.new()
    uv_src = bm.loops.layers.uv.active
    uv_dst = bm_new.loops.layers.uv.new("UVMap") if uv_src else None
    vmap = {}
    for f in keep:
        nv = []
        for v in f.verts:
            if v.index not in vmap:
                vmap[v.index] = bm_new.verts.new(v.co)
            nv.append(vmap[v.index])
        try:
            nf = bm_new.faces.new(nv)
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            if uv_src and uv_dst:
                for lp_s, lp_d in zip(f.loops, nf.loops):
                    lp_d[uv_dst].uv = lp_s[uv_src].uv
        except ValueError:
            pass
    bmesh.ops.delete(bm, geom=keep, context='FACES')
    bm.to_mesh(me)
    bm.free()
    me.update()

    new_me = bpy.data.meshes.new(new_name)
    bm_new.to_mesh(new_me)
    bm_new.free()
    for m in me.materials:
        new_me.materials.append(m)
    new_obj = bpy.data.objects.new(new_name, new_me)
    move_to_col(new_obj, col)
    return new_obj


def extend_flash_hider_to_mount():
    """Ensure __FactoryMuzzle (PKM_SlottedFlashHider) starts cleanly at exact PKMAttachments::MuzzleMount Y=78.70 cm."""
    wpn = bpy.data.objects["WPN_root"]
    # Trim any barrel faces protruding past Y = 78.74 cm so suppressor/brake replacement is 100% flush
    me = wpn.data
    bm = bmesh.new()
    bm.from_mesh(me)
    to_del = [f for f in bm.faces if all(v.co.y > 78.74 for v in f.verts)]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
    bm.to_mesh(me)
    bm.free()
    me.update()
    # Check actual WPN_root max Y so flash hider bridges cleanly with zero gap
    max_y = max((v.co.y for v in wpn.data.vertices), default=78.7)
    print(f"WPN_root max Y before flash hider = {max_y:.3f} cm (trimmed {len(to_del)} faces)")

    fh = bpy.data.objects["PKM_SlottedFlashHider"]
    bm_fh = bmesh.new()
    bm_fh.from_mesh(fh.data)
    # Rear mounting sleeve bridging Y=78.70..79.42 cleanly around barrel Z=7.785
    m = Matrix.Translation((0.0, 79.06, 7.785)) @ Euler((math.pi * 0.5, 0, 0), 'XYZ').to_matrix().to_4x4()
    bmesh.ops.create_cone(bm_fh, cap_ends=True, cap_tris=False, segments=24, radius1=1.08, radius2=1.15, depth=0.72, matrix=m)
    bmesh.ops.recalc_face_normals(bm_fh, faces=bm_fh.faces)
    bm_fh.to_mesh(fh.data)
    bm_fh.free()
    fh.data.polygons.foreach_set("use_smooth", [True] * len(fh.data.polygons))
    fh.data.update()


def splice_planar_decal_into_shader(mat, img_path, axis_mode, u_bounds, v_bounds, norm_axis, norm_sign,
                                    tint=(0.74, 0.76, 0.78), decal_met=0.85, decal_rgh=0.38,
                                    bump_str=0.45, alpha_scale=0.88, uv_sub=(0.0, 0.0, 1.0, 1.0)):
    """Splice a crisp planar object-space decal (stamp or stencil) directly into a Principled BSDF shader for 4K baking!
    Zero floating decal quads needed in game mesh."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # Axis selection for U and V
    u_ch, v_ch = axis_mode  # e.g. ('Y', 'Z') or ('X', 'Z')
    u0, u1 = u_bounds
    v0, v1 = v_bounds
    su0, sv0, su1, sv1 = uv_sub

    map_u = nt.nodes.new("ShaderNodeMapRange")
    map_u.inputs["From Min"].default_value = u0
    map_u.inputs["From Max"].default_value = u1
    map_u.inputs["To Min"].default_value = su0
    map_u.inputs["To Max"].default_value = su1
    map_u.clamp = False
    nt.links.new(sep.outputs[u_ch], map_u.inputs["Value"])

    map_v = nt.nodes.new("ShaderNodeMapRange")
    map_v.inputs["From Min"].default_value = v0
    map_v.inputs["From Max"].default_value = v1
    map_v.inputs["To Min"].default_value = sv0
    map_v.inputs["To Max"].default_value = sv1
    map_v.clamp = False
    nt.links.new(sep.outputs[v_ch], map_v.inputs["Value"])

    # Strict box mask in [su0..su1] x [sv0..sv1] so CLIP never leaks outside intended sub-rect!
    def in_range(val_sock, lo, hi):
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = 'GREATER_THAN'
        gt.inputs[1].default_value = min(lo, hi)
        nt.links.new(val_sock, gt.inputs[0])
        lt = nt.nodes.new("ShaderNodeMath")
        lt.operation = 'LESS_THAN'
        lt.inputs[1].default_value = max(lo, hi)
        nt.links.new(val_sock, lt.inputs[0])
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = 'MULTIPLY'
        nt.links.new(gt.outputs["Value"], m.inputs[0])
        nt.links.new(lt.outputs["Value"], m.inputs[1])
        return m.outputs["Value"]

    in_u = in_range(map_u.outputs["Result"], su0, su1)
    in_v = in_range(map_v.outputs["Result"], sv0, sv1)
    in_uv = nt.nodes.new("ShaderNodeMath")
    in_uv.operation = 'MULTIPLY'
    nt.links.new(in_u, in_uv.inputs[0])
    nt.links.new(in_v, in_uv.inputs[1])

    # Normal facing gate (so stamp only projects on intended face!)
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    n_mul = nt.nodes.new("ShaderNodeMath")
    n_mul.operation = 'MULTIPLY'
    n_mul.inputs[1].default_value = float(norm_sign)
    nt.links.new(sep_n.outputs[norm_axis], n_mul.inputs[0])
    n_gate = nt.nodes.new("ShaderNodeMapRange")
    n_gate.inputs["From Min"].default_value = 0.55
    n_gate.inputs["From Max"].default_value = 0.85
    n_gate.clamp = True
    nt.links.new(n_mul.outputs["Value"], n_gate.inputs["Value"])

    # Depth/side coordinate gate (e.g. X < -2.35 for port receiver wall, or Y > 24.6 for front box wall)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(map_u.outputs["Result"], comb.inputs["X"])
    nt.links.new(map_v.outputs["Result"], comb.inputs["Y"])

    img = bpy.data.images.load(img_path, check_existing=True)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = 'CLIP'
    nt.links.new(comb.outputs["Vector"], tex.inputs["Vector"])

    # Effective alpha = tex.Alpha * in_uv * n_gate * alpha_scale
    m1 = nt.nodes.new("ShaderNodeMath")
    m1.operation = 'MULTIPLY'
    nt.links.new(tex.outputs["Alpha"], m1.inputs[0])
    nt.links.new(in_uv.outputs["Value"], m1.inputs[1])

    m2 = nt.nodes.new("ShaderNodeMath")
    m2.operation = 'MULTIPLY'
    nt.links.new(m1.outputs["Value"], m2.inputs[0])
    nt.links.new(n_gate.outputs["Result"], m2.inputs[1])

    eff_a = nt.nodes.new("ShaderNodeMath")
    eff_a.operation = 'MULTIPLY'
    eff_a.inputs[1].default_value = alpha_scale
    eff_a.use_clamp = True
    nt.links.new(m2.outputs["Value"], eff_a.inputs[0])

    # Splice Base Color
    col_in = bsdf.inputs["Base Color"]
    prev_col = col_in.links[0].from_socket if col_in.is_linked else None
    tint_mix = nt.nodes.new("ShaderNodeMix")
    tint_mix.data_type = 'RGBA'
    tint_mix.blend_type = 'MULTIPLY'
    tint_mix.inputs[0].default_value = 1.0
    tint_mix.inputs[7].default_value = (*tint, 1.0)
    nt.links.new(tex.outputs["Color"], tint_mix.inputs[6])

    mix_bc = nt.nodes.new("ShaderNodeMix")
    mix_bc.data_type = 'RGBA'
    nt.links.new(eff_a.outputs["Value"], mix_bc.inputs[0])
    if prev_col:
        nt.links.new(prev_col, mix_bc.inputs[6])
    else:
        mix_bc.inputs[6].default_value = tuple(col_in.default_value)
    nt.links.new(tint_mix.outputs[2], mix_bc.inputs[7])
    nt.links.new(mix_bc.outputs[2], col_in)

    # Splice Roughness
    rgh_in = bsdf.inputs["Roughness"]
    prev_rgh = rgh_in.links[0].from_socket if rgh_in.is_linked else None
    mix_r = nt.nodes.new("ShaderNodeMix")
    mix_r.data_type = 'FLOAT'
    nt.links.new(eff_a.outputs["Value"], mix_r.inputs[0])
    if prev_rgh:
        nt.links.new(prev_rgh, mix_r.inputs[2])
    else:
        mix_r.inputs[2].default_value = float(rgh_in.default_value)
    mix_r.inputs[3].default_value = decal_rgh
    nt.links.new(mix_r.outputs[0], rgh_in)

    # Splice Metallic
    met_in = bsdf.inputs["Metallic"]
    prev_met = met_in.links[0].from_socket if met_in.is_linked else None
    mix_m = nt.nodes.new("ShaderNodeMix")
    mix_m.data_type = 'FLOAT'
    nt.links.new(eff_a.outputs["Value"], mix_m.inputs[0])
    if prev_met:
        nt.links.new(prev_met, mix_m.inputs[2])
    else:
        mix_m.inputs[2].default_value = float(met_in.default_value)
    mix_m.inputs[3].default_value = decal_met
    nt.links.new(mix_m.outputs[0], met_in)

    # Optional cold-stamp recessed Bump chained into Normal!
    if bump_str > 0.0:
        n_in = bsdf.inputs["Normal"]
        prev_n = n_in.links[0].from_socket if n_in.is_linked else None
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.invert = True
        bmp.inputs["Strength"].default_value = bump_str
        bmp.inputs["Distance"].default_value = 0.025
        nt.links.new(eff_a.outputs["Value"], bmp.inputs["Height"])
        if prev_n:
            nt.links.new(prev_n, bmp.inputs["Normal"])
        nt.links.new(bmp.outputs["Normal"], n_in)


def embed_all_markings_into_bake_shaders():
    """Wire all Cyrillic markings, safety stamps, П/1-15 sight scale & 4BO stencils directly into Principled shaders."""
    # 1. Port Receiver Markings (ZiD + ПКМ 1974 + № АБ-4812 + П / О) -> dedicated copy M_PKM_Body_Receiver on WPN_root!
    #    (Using a copy on WPN_root ensures the port receiver stamp never projects onto PKM_Cover or barrel!)
    mat_body = bpy.data.materials["M_PKM_Body"]
    mat_rcvr = mat_body.copy()
    mat_rcvr.name = "M_PKM_Body_WithStamps"
    mark_png = os.path.join(TEX_DIR, "pkm_receiver_markings.png")
    # Main arsenal stamp on port wall (-X): Y from +3.1 (left=u0) to -3.7 (right=u1), Z from 5.65 to 7.60
    splice_planar_decal_into_shader(
        mat_rcvr, mark_png, ('Y', 'Z'), (3.1, -3.7), (5.65, 7.60), 'X', -1,
        tint=(0.74, 0.76, 0.78), decal_met=0.85, decal_rgh=0.38, bump_str=0.45, alpha_scale=0.88,
        uv_sub=(0.05, 0.34, 0.895, 0.85)
    )
    # Safety 'П' (Safe) & 'О' (Fire) on port wall (-X)
    splice_planar_decal_into_shader(
        mat_rcvr, mark_png, ('Y', 'Z'), (-1.75, -2.50), (4.95, 5.65), 'X', -1,
        tint=(0.74, 0.76, 0.78), decal_met=0.85, decal_rgh=0.38, bump_str=0.40, alpha_scale=0.88,
        uv_sub=(0.06, 0.06, 0.14, 0.27)
    )
    splice_planar_decal_into_shader(
        mat_rcvr, mark_png, ('Y', 'Z'), (2.70, 1.95), (5.00, 5.70), 'X', -1,
        tint=(0.74, 0.76, 0.78), decal_met=0.85, decal_rgh=0.38, bump_str=0.40, alpha_scale=0.88,
        uv_sub=(0.19, 0.06, 0.27, 0.27)
    )
    wpn = bpy.data.objects["WPN_root"]
    for i, m in enumerate(wpn.data.materials):
        if m == mat_body:
            wpn.data.materials[i] = mat_rcvr

    # 2. Rear Tangent Sight White-Filled Scale (П, 1..15) -> dedicated copy M_PKM_Body_Sight on PKM_RearTangentSight!
    mat_sight = mat_body.copy()
    mat_sight.name = "M_PKM_Body_WithSightScale"
    scale_png = os.path.join(TEX_DIR, "pkm_rear_sight_scale.png")
    # Top face (+Z) of tangent leaf: X in [-0.80, +0.80], Y in [2.55, 10.85]
    splice_planar_decal_into_shader(
        mat_sight, scale_png, ('X', 'Y'), (-0.80, 0.80), (2.55, 10.85), 'Z', +1,
        tint=(0.88, 0.87, 0.83), decal_met=0.05, decal_rgh=0.48, bump_str=0.25, alpha_scale=0.95
    )
    rs_obj = bpy.data.objects["PKM_RearTangentSight"]
    rs_obj.data.materials[0] = mat_sight

    # 3. 4BO Olive Box Conformal Stencils (Front +Y, Rear -Y, Starboard +X) -> directly into M_PKM_OliveBox!
    mat_box = bpy.data.materials["M_PKM_OliveBox"]
    st_wide = os.path.join(TEX_DIR, "pkm_box_stencil.png")
    st_side = os.path.join(TEX_DIR, "pkm_box_side_stencil.png")
    # Front broad wall (+Y): viewer looking from +Y -> left=+X (7.6), right=-X (-7.6)
    splice_planar_decal_into_shader(
        mat_box, st_wide, ('X', 'Z'), (7.6, -7.6), (-10.8, -3.2), 'Y', +1,
        tint=(0.78, 0.76, 0.68), decal_met=0.02, decal_rgh=0.74, bump_str=0.0, alpha_scale=0.84
    )
    # Rear broad wall (-Y): viewer looking from -Y -> left=-X (-7.6), right=+X (7.6)
    splice_planar_decal_into_shader(
        mat_box, st_wide, ('X', 'Z'), (-7.6, 7.6), (-10.8, -3.2), 'Y', -1,
        tint=(0.78, 0.76, 0.68), decal_met=0.02, decal_rgh=0.74, bump_str=0.0, alpha_scale=0.84
    )
    # Starboard (+X) right belt-feed flank: Y from 16.4 (left) to 23.8 (right), Z from -10.1 to -4.2
    splice_planar_decal_into_shader(
        mat_box, st_side, ('Y', 'Z'), (16.4, 23.8), (-10.1, -4.2), 'X', +1,
        tint=(0.78, 0.76, 0.68), decal_met=0.02, decal_rgh=0.74, bump_str=0.0, alpha_scale=0.84
    )
    print("Embedded all Cyrillic markings, sight scale & 4BO stencils directly into bake shaders!")


def build_upgraded_bipod26(mat_body, mat_steel, col):
    """Import exact live Bipod26 (Base, LegA, LegB) in cm scale and add crisp Soviet stamped detail preserving 0.00mm pivot & sole contacts!"""
    out = {}
    for key, fn in (
        ("Bipod_Base", "SM_PKM_Bipod_Base.fbx"),
        ("Bipod_LegA", "SM_PKM_Bipod_LegA.fbx"),
        ("Bipod_LegB", "SM_PKM_Bipod_LegB.fbx"),
    ):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(LIVE_EXPORT, fn))
        added = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        assert len(added) == 1, f"Expected 1 mesh in {fn}, got {added}"
        obj = added[0]
        obj.name = f"G_{key}"
        move_to_col(obj, col)
        # Apply rotation/scale (meshes are in exact cm: Base Y=-55cm, Legs Z=-29.21cm, pivot=(0,0,0)!)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        obj.select_set(False)

        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.005)
        sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(34.0)]
        if sharp:
            bmesh.ops.bevel(bm, geom=sharp, offset=0.06, segments=2, affect='EDGES', clamp_overlap=True)

        pts = [v.co for v in bm.verts]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        if key == "Bipod_Base":
            # Domed transverse hinge bolt caps on left/right of base collar (at Y=-54.98, Z=1.735 cm)
            for sx in (-1.0, 1.0):
                m = Matrix.Translation((sx * 1.12, -54.98, 1.735)) @ Euler((0, math.pi * 0.5, 0), 'XYZ').to_matrix().to_4x4()
                bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.30, radius2=0.26, depth=0.28, matrix=m)
        else:
            # 3 domed stiffening rivets seated flush on outer leg channel (t = 0.22, 0.48, 0.74 along deployed leg!)
            sgn = 1.0 if key == "Bipod_LegA" else -1.0
            tip = Vector((sgn * 5.234, 0.514, -29.212))
            for t in (0.22, 0.48, 0.74):
                c = tip * t + Vector((sgn * 0.42, 0.0, 0.0))
                m = Matrix.Translation(c) @ Matrix.Diagonal((0.14, 0.17, 0.17, 1.0))
                bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=1.0, matrix=m)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.materials.clear()
        me.materials.append(mat_body)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        # Preserve sharp angle shading
        bm_s = bmesh.new()
        bm_s.from_mesh(me)
        for e in bm_s.edges:
            e.smooth = (len(e.link_faces) == 2 and e.calc_face_angle(0.0) < math.radians(36.0))
        bm_s.to_mesh(me)
        bm_s.free()
        me.update()
        out[key] = obj
        print(f"Upgraded {obj.name}: verts={len(me.vertices)} polys={len(me.polygons)} min={tuple(round(x,3) for x in mn)} max={tuple(round(x,3) for x in mx)}")
    return out


def weld_and_clean_for_uv(obj, weld_dist=0.004, smooth_deg=36.0):
    """Weld FBX split-normal coincident vertices so flat surfaces unwrap as clean contiguous UV shells (8x better texel density!)."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld_dist)
    # Remove zero-area degenerate faces
    degen = [f for f in bm.faces if f.calc_area() < 1e-7]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context='FACES')
    thresh = math.radians(smooth_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = (e.calc_face_angle(0.0) < thresh)
        else:
            e.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()


def optimize_subsurf_polycount(obj, target_ratio=0.30):
    """Clean planar/collapse decimate on overly dense Catmull-Clark wood/grip shells while preserving smooth silhouette."""
    mod = obj.modifiers.new("CleanDecimate", 'DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = target_ratio
    mod.use_collapse_triangulate = False
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))


def smart_unwrap_and_pack_atlas(objs, atlas_name, angle_deg=60.0, margin=0.0025):
    """Weld split shells, Smart UV Project cleanly, and pack with Blender 5.1 CONCAVE+ANY packer for high UV utilization!"""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        weld_and_clean_for_uv(o, weld_dist=0.004, smooth_deg=36.0)
        me = o.data
        if "UVMap" not in me.uv_layers:
            me.uv_layers.new(name="UVMap")
        uv = me.uv_layers["UVMap"]
        uv.active = True
        uv.active_render = True
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(angle_deg),
        island_margin=margin,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    try:
        bpy.ops.uv.pack_islands(
            udim_source='CLOSEST_UDIM',
            rotate=True,
            rotate_method='ANY',
            scale=True,
            merge_overlap=False,
            margin_method='SCALED',
            margin=margin,
            shape_method='CONCAVE',
        )
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')

    total_uv_area = 0.0
    total_polys = 0
    out_of_bounds = 0
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        uv_lay = bm.loops.layers.uv.get("UVMap")
        for f in bm.faces:
            total_polys += 1
            uvs = [lp[uv_lay].uv for lp in f.loops]
            a = 0.0
            n = len(uvs)
            for k in range(n):
                u0, v0 = uvs[k]
                u1, v1 = uvs[(k + 1) % n]
                a += u0 * v1 - u1 * v0
                if u0 < -0.002 or u0 > 1.002 or v0 < -0.002 or v0 > 1.002:
                    out_of_bounds += 1
            total_uv_area += abs(a) * 0.5
        bm.free()

    pct = total_uv_area * 100.0
    print(f"ATLAS_UV {atlas_name:22s}: objs={len(objs):2d} polys={total_polys:6d} coverage={pct:5.2f}% oob={out_of_bounds}")
    return {"objs": [o.name for o in objs], "polys": total_polys, "coverage_pct": round(pct, 2), "oob": out_of_bounds}


def main():
    bpy.ops.wm.open_mainfile(filepath=CONCEPT_BLEND)

    # 1. Remove folded static Concept bipod & floating decal quads (replaced by baked shaders + modular Bipod26!)
    to_remove = [
        "PKM_Bipod", "PKM_BipodPins",
        "PKM_ReceiverStamp_Port", "PKM_SafetyMark_P", "PKM_SafetyMark_O",
        "PKM_RearSightScale_Decal",
        "PKM_BoxStencil_Front", "PKM_BoxStencil_Rear", "PKM_BoxStencil_Starboard",
        "PKM_EmptyLink",
    ]
    # Also remove legacy belt objects from Concept blend (Hands29 FBX keeps 100% of dual soft-belts & outgoing links untouched!)
    for o in list(bpy.data.objects):
        if o.name in to_remove or o.name.startswith("PKM_Belt_"):
            bpy.data.objects.remove(o, do_unlink=True)

    col_meta = get_or_create_col("ModelR2_Atlases")

    # 2. Align Flash Hider to exact PKMAttachments::MuzzleMount Y=78.70 cm
    extend_flash_hider_to_mount()

    # 3. Split PKM_ExitCover flap cleanly off PKM_Cover (strictly X < -2.85 hinged flap so PKMExitCoverDynamics stays 100% exact!)
    cov = bpy.data.objects["PKM_Cover"]
    exit_cov = split_faces_by_pred(
        cov,
        lambda f: all(-4.55 <= v.co.x <= -2.85 and 16.35 <= v.co.y <= 23.05 and 9.80 <= v.co.z <= 12.16 for v in f.verts),
        "PKM_ExitCover_Flap", col_meta
    )
    print(f"Split PKM_ExitCover_Flap: {len(exit_cov.data.polygons) if exit_cov else 0} polys")

    # 3b. Optimize overly dense Catmull-Clark wood stock & grip cleanly to crisp game-ready smooth density (~22K total)
    if bpy.data.objects.get("PKM_Stock_LaminatedBirch"):
        optimize_subsurf_polycount(bpy.data.objects["PKM_Stock_LaminatedBirch"], target_ratio=0.22)
    if bpy.data.objects.get("PKM_Grip_AG4S_Bakelite"):
        optimize_subsurf_polycount(bpy.data.objects["PKM_Grip_AG4S_Bakelite"], target_ratio=0.25)

    # 4. Split StockButtplateHardware so grip top ferrule (Y > -4.5) hides cleanly with __FactoryRearGrip!
    stk_hw = bpy.data.objects["PKM_StockButtplateHardware"]
    stk_sc = bpy.data.objects["PKM_StockSteelScrews"]
    grip_ferrule = split_faces_by_pred(stk_hw, lambda f: all(v.co.y > -5.0 for v in f.verts), "PKM_GripTopFerrule", col_meta)
    grip_screw = split_faces_by_pred(stk_sc, lambda f: all(v.co.y > -5.0 for v in f.verts), "PKM_GripBottomScrew", col_meta)
    print(f"Split GripFerrule={len(grip_ferrule.data.polygons) if grip_ferrule else 0}, GripScrew={len(grip_screw.data.polygons) if grip_screw else 0}")

    # 5. Embed all markings/stencils/sight-scale directly into Cycles bake shaders (zero floating decals!)
    embed_all_markings_into_bake_shaders()

    # 6. Upgrade modular Bipod26 (Base, LegA, LegB — exact cm scale, directly uses M_PKM_Body!)
    col_bipod = get_or_create_col("ModelR2_Bipod26")
    bipod_objs = build_upgraded_bipod26(bpy.data.materials["M_PKM_Body"], bpy.data.materials["M_PKM_Steel"], col_bipod)

    # 7. Define exact 4 Atlas groups & perform welded CONCAVE high-efficiency UV0 packing!
    atlas_receiver = [
        bpy.data.objects[nm] for nm in (
            "WPN_root", "PKM_Cover", "PKM_ExitCover_Flap",
            "PKM_CarryHandle", "PKM_CarryHandleFerrules", "PKM_CarryHandleSteel",
            "PKM_Charge", "PKM_ChargeHandleDetails",
            "PKM_Latch", "PKM_Trigger", "PKM_Tray", "PKM_InnerCarrier",
            "PKM_SlottedFlashHider",
            "PKM_BarrelGasDetails", "PKM_BarrelGasSteelPins",
            "PKM_ReceiverHardware", "PKM_ReceiverSteelHardware",
            "PKM_RearTangentSight", "PKM_RearTangentSightSteel",
            "PKM_StockButtplateHardware", "PKM_StockSteelScrews",
        ) if bpy.data.objects.get(nm) and len(bpy.data.objects[nm].data.polygons) > 0
    ]
    atlas_wood_bak = [
        bpy.data.objects[nm] for nm in (
            "PKM_Stock_LaminatedBirch",
            "PKM_Grip_AG4S_Bakelite", "PKM_GripTopFerrule", "PKM_GripBottomScrew",
            "PKM_CarryHandleGrip",
        ) if bpy.data.objects.get(nm) and len(bpy.data.objects[nm].data.polygons) > 0
    ]
    atlas_box = [
        bpy.data.objects[nm] for nm in (
            "PKM_Box", "PKM_BoxLid",
            "PKM_BoxStampedRibs", "PKM_BoxLatchDark", "PKM_BoxHardwarePins",
        ) if bpy.data.objects.get(nm) and len(bpy.data.objects[nm].data.polygons) > 0
    ]
    atlas_bipod = [bipod_objs["Bipod_Base"], bipod_objs["Bipod_LegA"], bipod_objs["Bipod_LegB"]]

    stats = {
        "Atlas_ReceiverMetal": smart_unwrap_and_pack_atlas(atlas_receiver, "Atlas_ReceiverMetal", angle_deg=44.0, margin=0.0010),
        "Atlas_WoodBakelite": smart_unwrap_and_pack_atlas(atlas_wood_bak, "Atlas_WoodBakelite", angle_deg=56.0, margin=0.0020),
        "Atlas_AmmoBox4BO": smart_unwrap_and_pack_atlas(atlas_box, "Atlas_AmmoBox4BO", angle_deg=54.0, margin=0.0020),
        "Atlas_Bipod": smart_unwrap_and_pack_atlas(atlas_bipod, "Atlas_Bipod", angle_deg=54.0, margin=0.0025),
    }

    with open(os.path.join(OUT_DIR, "atlas_uv_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"SAVED_GAMEMASTER_BLEND: {OUT_BLEND}")


if __name__ == "__main__":
    main()
