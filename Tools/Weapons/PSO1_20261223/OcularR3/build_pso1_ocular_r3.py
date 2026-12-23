"""Surgically upgrade the near-eye ocular section (72-segment CNC diopter collar + 72-segment sculpted
vulcanized EPDM rubber accordion eyecup with smooth 180-deg rolled matte lip + wide-bore anti-glare
recessed optical interior + 72-segment true-circle rear optical glass disk) across ALL 7 active PSO-1 assets:
  1) SM_PSO1_AKM
  2) SM_PSO1_A762
  3) SM_PSO1_PKM
  4) SM_AKM_RedRidge_PSO1
  5) SM_RSH12_PSO1
  6) SK_SVD_ModularStock (LIVE SVD factory PSO-1 — preserves 100% of rig/bones/weights/other meshes!)
  7) SK_SVD_Modular      (legacy/preview SVD factory PSO-1)

Zero changes to front/middle legacy PSO-1 geometry, turrets, mount adapters, UVs, sockets, or SVD skeleton!
"""
import bpy, bmesh, math, sys, time
from pathlib import Path
from mathutils import Vector, Matrix

t0 = time.time()
args = sys.argv[sys.argv.index('--') + 1:]
dst_root = Path(args[0]).resolve()   # F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PSO1_20261223\OcularR3
exp_ue   = Path(args[1]).resolve()   # D:\FPS3D\FPSGAME\Work\PSO1_20261223\OcularR3\ExportedUE
fbx_out  = dst_root / 'FBX'
mst_out  = dst_root / 'Master'
fbx_out.mkdir(parents=True, exist_ok=True)
mst_out.mkdir(parents=True, exist_ok=True)

bpy.context.preferences.filepaths.save_version = 0

N_SEG = 72  # 5.0 deg/segment -> mathematically silky-round circle even at 25-deg ADS macro!

def build_ocular_profile_mm():
    """Return list of (s_mm, r_mm, v_uv) stations along the optical axis:
       s = 0.0 mm is authored rear glass disk; +s = forward toward objective; -s = rearward toward eye.
       Matches T_PSO1_Ocular_{BaseColor,ORM,NormalDX}_2K.png V bands:
         V in [0.00, 0.24]: CNC Hard-Anodized Ocular Bell + 96-Tooth Diopter Knurl + White +|0|- Scale
         V in [0.24, 0.78]: Sleek Authentic Soviet PSO-1 Vulcanized EPDM Accordion + 180-deg Rolled Velvet Lip
         V in [0.78, 1.00]: Wide-Bore Anti-Glare Recessed Interior + CLOSED Matte-Black Optical Baffle Cap (+3.5 mm)
    """
    prof = [
        # Zone 1: CNC Hard-Anodized Ocular Housing & Diopter Ring (joins cleanly onto legacy cast tube at s=+49.4mm, R=15.5mm!)
        ( 50.2, 15.10, 0.000),
        ( 49.5, 16.00, 0.012),
        ( 48.2, 16.30, 0.024),
        ( 46.5, 17.35, 0.046),
        ( 45.6, 17.50, 0.056),
        ( 44.6, 17.28, 0.065),  # Front chamfer groove
        ( 43.8, 17.55, 0.072),  # Start 96-tooth knurled diopter band
        ( 37.8, 17.55, 0.120),
        ( 31.8, 17.55, 0.168),  # End 96-tooth knurled diopter band
        ( 31.0, 17.28, 0.175),  # Rear chamfer groove
        ( 30.2, 17.50, 0.184),  # Diopter witness scale smooth collar (+ | | | 0 | | | -)
        ( 24.8, 17.50, 0.222),
        ( 23.8, 16.75, 0.232),  # Rubber clamping step groove
        ( 20.8, 16.55, 0.240),  # End Zone 1
        # Zone 2: Sleek Authentic Soviet PSO-1 Vulcanized EPDM Rubber Accordion Eyecup
        # Slim waist (16.1..17.9 mm) matching original SVD PSO-1 silhouette, flaring cleanly only in the rear 14 mm!
        ( 21.4, 16.65, 0.242),  # Clamping cuff lip
        ( 20.5, 17.35, 0.252),
        ( 17.5, 17.50, 0.272),  # Clamping band crown
        ( 14.5, 17.15, 0.292),
        ( 10.5, 16.35, 0.314),
        (  7.5, 16.10, 0.330),  # Accordion trough 1
        (  4.5, 16.95, 0.355),
        (  1.0, 17.65, 0.382),
        ( -1.0, 17.85, 0.400),  # Pleat 1 sleek crest
        ( -3.0, 17.55, 0.418),
        ( -6.0, 16.70, 0.445),
        ( -8.5, 16.25, 0.470),  # Accordion trough 2
        (-11.0, 17.05, 0.495),
        (-14.0, 17.90, 0.522),
        (-16.0, 18.15, 0.540),  # Pleat 2 sleek crest
        (-18.0, 17.80, 0.558),
        (-21.0, 17.05, 0.580),
        (-23.5, 16.85, 0.600),  # Accordion trough 3
        (-26.8, 18.10, 0.620),  # Crisp ergonomic bell flare (only last 14 mm!)
        (-30.2, 19.65, 0.642),
        (-33.4, 20.95, 0.665),
        (-35.8, 21.48, 0.682),
    ]
    # 9-ring silky 180-deg half-round rolled matte rubber lip:
    # Outer R = 21.53 mm, Peak s = -38.22 mm (exact legacy mouth!), Inner R = 19.75 mm (Ø39.50 mm, 1.78 mm bezel!)
    for k in range(9):
        phi = k * math.pi / 8.0
        s = -37.33 - 0.89 * math.sin(phi)
        r = 20.64 + 0.89 * math.cos(phi)
        v = 0.690 + (k / 8.0) * 0.090
        prof.append((s, r, v))
    # Zone 3: Wide-Bore Anti-Glare Recessed Retaining Step + CLOSED Matte-Black Optical Baffle Cap (+3.5 mm)
    # R=20.52 mm for 2.75 mm behind ADS glass (s=-36.90 mm -> DepthFade=1.000!), then tapers smoothly into
    # a CLOSED rear-facing dark matte optical light-trap behind the non-ADS glass (s=0.0 mm) so hipfire NEVER sees sky!
    prof.extend([
        (-37.05, 19.75, 0.785),  # Inner edge of rolled lip
        (-36.95, 20.52, 0.798),  # Wide-bore retaining step (hides R=19.97mm ADS glass outer perimeter light-tight!)
        (-34.20, 20.52, 0.835),  # >2.7 mm hollow clearance behind ADS glass (DepthFade = 1.000!)
        (-29.50, 18.55, 0.875),
        (-21.00, 16.20, 0.915),
        ( -8.00, 15.65, 0.950),
        (  1.20, 15.55, 0.975),  # Just behind non-ADS rear lens (s=0.0 mm)
        (  2.60, 13.80, 0.985),  # Recessed anti-glare baffle step 1
        (  3.20,  9.20, 0.992),  # Recessed anti-glare baffle step 2
        (  3.50,  4.20, 0.997),  # Inner baffle ring (closed cleanly to center vertex!)
    ])
    return prof

OCULAR_PROFILE = build_ocular_profile_mm()

def add_lathe_ocular(bm, uv_layer, center_m, fwd_u, right_u, up_u, mat_idx, vgroup_layer=None, vgroup_idx=None):
    """Build 72-segment smooth lathe ocular housing + rolled vulcanized rubber eyecup in `bm`."""
    # Check handedness so normals always face OUTWARD on exterior and INWARD on interior!
    # Our profile walks from front (+s, exterior) -> lip (-s) -> interior (+s).
    # In right-handed basis (right, up, fwd): angle theta from right toward up (counter-clockwise looking from -fwd/eye):
    # Tangent along profile exterior is -fwd; tangent along +theta is (-sin*right + cos*up).
    # Cross(+theta, profile_step) = (+theta) x (-fwd) = +radial OUTWARD!
    # Check: at theta=0 (p = +right): +theta = +up. (+up) x (-fwd) = -(up x fwd) = -(right)? Wait:
    # right = up.cross(fwd) => up x fwd = +right => up x (-fwd) = -right (INWARD)!
    # Therefore (-fwd) x (+theta) = +right (OUTWARD)! We verify explicitly with radial dot product!
    rings = []
    for s_mm, r_mm, v_uv in OCULAR_PROFILE:
        ring = []
        s_m = s_mm * 0.001
        r_m = r_mm * 0.001
        for i in range(N_SEG):
            th = (i / N_SEG) * 2.0 * math.pi
            p = center_m + fwd_u * s_m + right_u * (r_m * math.cos(th)) + up_u * (r_m * math.sin(th))
            v = bm.verts.new(p)
            if vgroup_layer is not None and vgroup_idx is not None:
                v[vgroup_layer][vgroup_idx] = 1.0
            ring.append(v)
        rings.append((ring, v_uv))

    # Determine winding once from first exterior segment (s: +49.5 -> +48.2, exterior faces outward)
    # Test face with ring[a], ring[b]
    p0 = rings[1][0][0].co; p1 = rings[1][0][1].co; p2 = rings[2][0][1].co
    test_n = (p1 - p0).cross(p2 - p0)
    radial0 = (p0 - (center_m + fwd_u * ((p0 - center_m).dot(fwd_u))))
    flip_winding = test_n.dot(radial0) < 0.0

    created_faces = []
    for ri in range(len(rings) - 1):
        r0, v0 = rings[ri]
        r1, v1 = rings[ri + 1]
        for i in range(N_SEG):
            j = (i + 1) % N_SEG
            u0 = i / N_SEG
            u1 = (i + 1) / N_SEG
            if not flip_winding:
                verts = (r0[i], r0[j], r1[j], r1[i])
                uvs   = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            else:
                verts = (r0[i], r1[i], r1[j], r0[j])
                uvs   = ((u0, v0), (u0, v1), (u1, v1), (u1, v0))
            f = bm.faces.new(verts)
            f.material_index = mat_idx
            f.smooth = True
            for lp, uv_val in zip(f.loops, uvs):
                lp[uv_layer].uv = uv_val
            created_faces.append(f)

    # Close the optical light-trap baffle cap at s=+3.65 mm with rear-facing normals (-fwd_u) so UE5 hipfire NEVER sees sky!
    last_ring, _ = rings[-1]
    v_cap = bm.verts.new(center_m + fwd_u * (3.65 * 0.001))
    if vgroup_layer is not None and vgroup_idx is not None:
        v_cap[vgroup_layer][vgroup_idx] = 1.0
    # Verify cap triangle winding faces strictly toward eye (-fwd_u)
    p0 = v_cap.co; p1 = last_ring[0].co; p2 = last_ring[1].co
    cap_flip = (p1 - p0).cross(p2 - p0).dot(-fwd_u) < 0.0
    for i in range(N_SEG):
        j = (i + 1) % N_SEG
        u0 = i / N_SEG
        u1 = (i + 1) / N_SEG
        if not cap_flip:
            f = bm.faces.new((v_cap, last_ring[i], last_ring[j]))
            uvs = ((0.5, 1.0), (u0, 0.997), (u1, 0.997))
        else:
            f = bm.faces.new((v_cap, last_ring[j], last_ring[i]))
            uvs = ((0.5, 1.0), (u1, 0.997), (u0, 0.997))
        f.material_index = mat_idx
        f.smooth = True
        for lp, uv_val in zip(f.loops, uvs):
            lp[uv_layer].uv = uv_val
        created_faces.append(f)
    return created_faces

def add_round_glass_disk(bm, uv_layer, center_m, fwd_u, right_u, up_u, radius_mm, mat_idx, vgroup_layer=None, vgroup_idx=None):
    """Build 72-segment concentric-ring true-circle rear optical glass disk at s=0.0 mm facing eye (-fwd_u)."""
    r_fracs = (0.35, 0.72, 1.00)
    v_ctr = bm.verts.new(center_m)
    if vgroup_layer is not None and vgroup_idx is not None:
        v_ctr[vgroup_layer][vgroup_idx] = 1.0

    rings = []
    for rf in r_fracs:
        rm = (radius_mm * rf) * 0.001
        ring = []
        for i in range(N_SEG):
            th = (i / N_SEG) * 2.0 * math.pi
            p = center_m + right_u * (rm * math.cos(th)) + up_u * (rm * math.sin(th))
            v = bm.verts.new(p)
            if vgroup_layer is not None and vgroup_idx is not None:
                v[vgroup_layer][vgroup_idx] = 1.0
            ring.append((v, 0.5 + 0.5 * rf * math.cos(th), 0.5 + 0.5 * rf * math.sin(th)))
        rings.append(ring)

    # Check winding so face normal points toward eye (-fwd_u)
    p0 = v_ctr.co; p1 = rings[0][0][0].co; p2 = rings[0][1][0].co
    flip = (p1 - p0).cross(p2 - p0).dot(-fwd_u) < 0.0

    # Inner triangle fan
    for i in range(N_SEG):
        j = (i + 1) % N_SEG
        v1, u1, w1 = rings[0][i]
        v2, u2, w2 = rings[0][j]
        if not flip:
            f = bm.faces.new((v_ctr, v1, v2))
            uvs = ((0.5, 0.5), (u1, w1), (u2, w2))
        else:
            f = bm.faces.new((v_ctr, v2, v1))
            uvs = ((0.5, 0.5), (u2, w2), (u1, w1))
        f.material_index = mat_idx
        f.smooth = True
        for lp, uv_val in zip(f.loops, uvs):
            lp[uv_layer].uv = uv_val

    # Concentric quad rings
    for ri in range(len(rings) - 1):
        for i in range(N_SEG):
            j = (i + 1) % N_SEG
            a0, ua0, wa0 = rings[ri][i]
            a1, ua1, wa1 = rings[ri][j]
            b0, ub0, wb0 = rings[ri + 1][i]
            b1, ub1, wb1 = rings[ri + 1][j]
            if not flip:
                f = bm.faces.new((a0, b0, b1, a1))
                uvs = ((ua0, wa0), (ub0, wb0), (ub1, wb1), (ua1, wa1))
            else:
                f = bm.faces.new((a0, a1, b1, b0))
                uvs = ((ua0, wa0), (ua1, wa1), (ub1, wb1), (ub0, wb0))
            f.material_index = mat_idx
            f.smooth = True
            for lp, uv_val in zip(f.loops, uvs):
                lp[uv_layer].uv = uv_val

def ensure_mat(name):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    return m

def surgical_upgrade_sm(tag, src_fbx, slot_names_remap=None):
    """Surgically replace ONLY the rear ocular section (s < +49.0mm, r < 24mm) and rear glass disk
    on a PSO-1 StaticMesh, preserving 100% of front/middle body, turrets, mounts & UV0!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx))
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    if not meshes:
        raise RuntimeError(f'No mesh in {src_fbx}')
    # Join if multi-object (e.g., RSH12 source FBX)
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = tag
    # Apply object transform to mesh data so world == local
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Rename material slots to exact UE slot names if provided
    if slot_names_remap:
        for i, m in enumerate(ob.data.materials):
            if m and m.name in slot_names_remap:
                m.name = slot_names_remap[m.name]

    mats = [m.name if m else '' for m in ob.data.materials]
    glass_idx = next(i for i, mn in enumerate(mats) if 'glass' in mn.lower() or 'lens' in mn.lower())

    # Measure exact legacy rear glass center & optical axis (+X forward, +Z up, Right = +Y in Blender? Wait: check!)
    g_pts = []
    for p in ob.data.polygons:
        if p.material_index == glass_idx:
            for vi in p.vertices:
                g_pts.append(ob.data.vertices[vi].co.copy())
    # Rear glass on SM_PSO1_* is the exact minimum-X cluster (all at identical X!)
    min_gx = min(p.x for p in g_pts)
    rear_pts = [p for p in g_pts if abs(p.x - min_gx) < 0.005]
    cx = sum(p.x for p in rear_pts) / len(rear_pts)
    cy = 0.5 * (min(p.y for p in rear_pts) + max(p.y for p in rear_pts))
    cz = 0.5 * (min(p.z for p in rear_pts) + max(p.z for p in rear_pts))
    center_m = Vector((cx, cy, cz))

    # Determine forward direction: scope body extends primarily toward +X (or -X?) from rear glass!
    all_x = [v.co.x for v in ob.data.vertices]
    fwd_sign = 1.0 if (max(all_x) - cx) > (cx - min(all_x)) else -1.0
    fwd_u = Vector((fwd_sign, 0.0, 0.0))
    up_u  = Vector((0.0, 0.0, 1.0))
    right_u = up_u.cross(fwd_u).normalized()  # If fwd=+X, up=+Z -> right=+Y (wait: +Z x +X = +Y! In Blender +Y is left/starboard; check!)
    # Note: U=0.25 (angle=+pi/2) always aligns to +up_u (12 o'clock top!), regardless of right_u sign!

    # Append new dedicated material slot 'PSO1_OcularEyepiece'
    oc_mat = ensure_mat('PSO1_OcularEyepiece')
    ob.data.materials.append(oc_mat)
    oc_idx = len(ob.data.materials) - 1

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')

    # Surgically delete ONLY:
    #  (1) Legacy rear glass faces (mat == glass_idx and |s| < 5mm) + stray inner glass rings (s < 48mm)
    #  (2) Legacy 18-gon rubber eyecup & rear ocular collar faces (centroid s < +49.0mm AND r < 24.5mm)
    del_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        rel = c - center_m
        s_mm = rel.dot(fwd_u) * 1000.0
        r_mm = (rel - fwd_u * rel.dot(fwd_u)).length * 1000.0
        if f.material_index == glass_idx and s_mm < 56.0:
            del_faces.append(f)
        elif s_mm < 49.0 and r_mm < 24.5:
            del_faces.append(f)
    bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    # Clean any orphaned loose verts
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='VERTS')

    # Splice in 72-segment CNC Ocular Housing + Sculpted Rolled Rubber Eyecup + 72-segment Round Rear Glass!
    add_lathe_ocular(bm, uv_layer, center_m, fwd_u, right_u, up_u, oc_idx)
    add_round_glass_disk(bm, uv_layer, center_m, fwd_u, right_u, up_u, 15.60, glass_idx)

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Export clean FBX (matching UE exported FBX axis convention: X forward, Z up -> standard Blender FBX!)
    out_fbx = fbx_out / f'{tag}.fbx'
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={'MESH'},
        axis_forward='-Y',
        axis_up='Z',
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type='FACE',
        use_tspace=False,
    )
    if tag == 'SM_PSO1_AKM':
        bpy.ops.wm.save_as_mainfile(filepath=str(mst_out / 'SM_PSO1_AKM_OcularR3.blend'))
    print(f'UPGRADED_SM {tag}: center=({cx:.4f},{cy:.4f},{cz:.4f}) fwd={fwd_sign:+.0f}X del_faces={len(del_faces)} final_verts={len(ob.data.vertices)} mats={[m.name for m in ob.data.materials]}', flush=True)

def surgical_upgrade_svd_sk(tag, src_blend_or_fbx, is_blend=True):
    """Surgically upgrade ONLY SM_SVD_ScopeBody & SM_SVD_ScopeLens inside SK_SVD_ModularStock / SK_SVD_Modular,
    keeping 100% of every other mesh, armature, bone, skin weight, custom normal & UV untouched!"""
    if is_blend:
        bpy.ops.wm.open_mainfile(filepath=str(src_blend_or_fbx))
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(src_blend_or_fbx))

    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    if rig:
        rig.data.pose_position = 'REST'
        bpy.context.view_layer.update()

    body_o = bpy.data.objects['SM_SVD_ScopeBody']
    lens_o = bpy.data.objects['SM_SVD_ScopeLens']
    mw_b = body_o.matrix_world
    mw_b_inv = mw_b.inverted()
    mw_l = lens_o.matrix_world
    mw_l_inv = mw_l.inverted()

    # Measure exact rear optical glass disk center in WORLD space from SM_SVD_ScopeLens!
    lens_mats = [m.name if m else '' for m in lens_o.data.materials]
    g_idx = next(i for i, mn in enumerate(lens_mats) if 'lens' in mn.lower())
    g_pts_w = []
    for p in lens_o.data.polygons:
        if p.material_index == g_idx:
            for vi in p.vertices:
                g_pts_w.append(mw_l @ lens_o.data.vertices[vi].co)
    # Check forward axis on SVD ScopeBody (in world space, scope runs along Y; find longer direction from rear lens!)
    # Earlier we saw SM_SVD_ScopeBody Y=[0.0125, 0.3194] and rear lens Y=0.0507!
    # Wait: let's verify exact Y cluster of rear glass disk (small cluster near Y ~ 0.0507 vs objective at Y ~ 0.3194)!
    y_vals = [p.y for p in g_pts_w]
    if max(y_vals) - min(y_vals) < 0.01:
        rear_pts = g_pts_w
    else:
        # Rear glass is at Y ≈ 0.0507 (between 0.04 and 0.07)
        rear_pts = [p for p in g_pts_w if 0.035 < p.y < 0.075]
        if not rear_pts:
            # Fallback: minimum Y cluster above eyecup mouth
            ymin = min(y_vals)
            rear_pts = [p for p in g_pts_w if abs(p.y - ymin) < 0.01]
    cx = 0.5 * (min(p.x for p in rear_pts) + max(p.x for p in rear_pts))
    cy = sum(p.y for p in rear_pts) / len(rear_pts)
    cz = 0.5 * (min(p.z for p in rear_pts) + max(p.z for p in rear_pts))
    center_w = Vector((cx, cy, cz))

    # Forward direction in world space: +Y if body max Y > cy + 0.10 else -Y!
    b_ys = [(mw_b @ v.co).y for v in body_o.data.vertices]
    fwd_sign = 1.0 if (max(b_ys) - cy) > (cy - min(b_ys)) else -1.0
    fwd_w = Vector((0.0, fwd_sign, 0.0))
    up_w  = Vector((0.0, 0.0, 1.0))
    right_w = up_w.cross(fwd_w).normalized()

    # 1) Surgically upgrade SM_SVD_ScopeBody (delete ONLY ocular rear section s < +49.0mm, r < 24.5mm, add 72-seg ocular!)
    # CRITICAL: Slot name MUST contain 'Scope' ('SM_SVD_ScopeOcular_001') so SVDAttachments::FactorySections(TEXT("Scope"), !Modern)
    # hides it automatically on ALL non-PSO optics (2x Prism, Holographic, LPVO, Thermal, etc.) across 1P/3P/Workbench/Icons!
    oc_mat = ensure_mat('SM_SVD_ScopeOcular_001')
    body_o.data.materials.append(oc_mat)
    oc_idx = len(body_o.data.materials) - 1

    # Ensure WPN_root vertex group index
    vg_b = body_o.vertex_groups.get('WPN_root') or body_o.vertex_groups[0]
    bm = bmesh.new()
    bm.from_mesh(body_o.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_b = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    dvert_b = bm.verts.layers.deform.verify()

    del_b = []
    for f in bm.faces:
        cw = mw_b @ f.calc_center_median()
        rel = cw - center_w
        s_mm = rel.dot(fwd_w) * 1000.0
        r_mm = (rel - fwd_w * rel.dot(fwd_w)).length * 1000.0
        if s_mm < 49.0 and r_mm < 24.5:
            del_b.append(f)
    bmesh.ops.delete(bm, geom=del_b, context='FACES')
    loose_b = [v for v in bm.verts if not v.link_faces]
    if loose_b:
        bmesh.ops.delete(bm, geom=loose_b, context='VERTS')

    # Transform center & basis into body_o LOCAL space (exact scale/rotation safe!)
    c_loc_b = mw_b_inv @ center_w
    m3_b = mw_b_inv.to_3x3()
    add_lathe_ocular(bm, uv_b, c_loc_b, m3_b @ fwd_w, m3_b @ right_w, m3_b @ up_w, oc_idx, dvert_b, vg_b.index)
    bm.to_mesh(body_o.data)
    bm.free()
    body_o.data.update()

    # 2) Surgically upgrade SM_SVD_ScopeLens (delete ALL rear glass & leftover inner-tube rings s < 56.0mm, add 72-seg round glass!)
    vg_l = lens_o.vertex_groups.get('WPN_root') or lens_o.vertex_groups[0]
    bm_l = bmesh.new()
    bm_l.from_mesh(lens_o.data)
    bm_l.verts.ensure_lookup_table()
    bm_l.faces.ensure_lookup_table()
    uv_l = bm_l.loops.layers.uv.active or bm_l.loops.layers.uv.new('UVMap')
    dvert_l = bm_l.verts.layers.deform.verify()

    del_l = []
    for f in bm_l.faces:
        cw = mw_l @ f.calc_center_median()
        rel = cw - center_w
        s_mm = rel.dot(fwd_w) * 1000.0
        if s_mm < 56.0:
            del_l.append(f)
    bmesh.ops.delete(bm_l, geom=del_l, context='FACES')
    loose_l = [v for v in bm_l.verts if not v.link_faces]
    if loose_l:
        bmesh.ops.delete(bm_l, geom=loose_l, context='VERTS')

    c_loc_l = mw_l_inv @ center_w
    m3_l = mw_l_inv.to_3x3()
    add_round_glass_disk(bm_l, uv_l, c_loc_l, m3_l @ fwd_w, m3_l @ right_w, m3_l @ up_w, 15.60, g_idx, dvert_l, vg_l.index)
    bm_l.to_mesh(lens_o.data)
    bm_l.free()
    lens_o.data.update()

    # Export exact SVD skeletal mesh FBX using identical SVDStockAdapter20260923/author_geometry.py export contract!
    parts = [o for o in bpy.context.scene.objects if o.type == 'MESH' and (o.name.startswith('SM_SVD_') or o.name == 'SK_Manny_Arms_Export')]
    if not parts:
        parts = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts + ([rig] if rig else []):
        o.hide_set(False)
        o.select_set(True)
    if rig:
        bpy.context.view_layer.objects.active = rig
    out_fbx = fbx_out / f'{tag}.fbx'
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={'MESH', 'ARMATURE'} if rig else {'MESH'},
        axis_forward='-Y',
        axis_up='Z',
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type='FACE',
        use_tspace=False,
    )
    if tag == 'SK_SVD_ModularStock':
        bpy.ops.wm.save_as_mainfile(filepath=str(mst_out / 'SK_SVD_ModularStock_OcularR3.blend'))
    print(f'UPGRADED_SK {tag}: center_w=({cx:.4f},{cy:.4f},{cz:.4f}) fwd={fwd_sign:+.0f}Y del_body={len(del_b)} del_lens={len(del_l)} parts={len(parts)}', flush=True)

# Run all 5 StaticMeshes!
surgical_upgrade_sm('SM_PSO1_AKM',          exp_ue / 'SM_PSO1_AKM.fbx',
                    {'MI_AKM_R01_mount_d85776a7cd': 'PSO1_AKM_Adapter', 'M_PSO1_Refined_Shell': 'PSO1_AKM_Shell', 'M_SVD_OpticalGlass': 'PSO1_OpticalGlass'})
surgical_upgrade_sm('SM_PSO1_A762',         exp_ue / 'SM_PSO1_A762.fbx',
                    {'M_PSO1_A762_Adapter': 'PSO1_A762_Adapter', 'M_PSO1_Refined_Shell': 'PSO1_A762_Shell', 'M_SVD_OpticalGlass': 'PSO1_OpticalGlass'})
surgical_upgrade_sm('SM_PSO1_PKM',          exp_ue / 'SM_PSO1_PKM.fbx',
                    {'M_PSO1_PKM_Adapter': 'PSO1_PKM_Adapter', 'M_PSO1_Refined_Shell': 'PSO1_PKM_Shell', 'M_SVD_OpticalGlass': 'PSO1_OpticalGlass'})
surgical_upgrade_sm('SM_AKM_RedRidge_PSO1', exp_ue / 'SM_AKM_RedRidge_PSO1.fbx',
                    {'M_PSO1_PKM_Adapter': 'PSO1_PKM_Adapter', 'M_PSO1_Refined_Shell': 'PSO1_PKM_Shell', 'M_SVD_OpticalGlass': 'PSO1_OpticalGlass'})
surgical_upgrade_sm('SM_RSH12_PSO1',        Path(r'D:\FPS3D\FPSGAME\SourceAssets\RSH12OpticsRefit20261004\Exports\SM_RSH12_PSO1.fbx'),
                    {'PSO1_RSH_Shell': 'PSO1_PKM_Shell', 'PSO1_OpticalGlass': 'PSO1_OpticalGlass'})

# Run BOTH SVD SkeletalMeshes (LIVE SK_SVD_ModularStock + SK_SVD_Modular)!
surgical_upgrade_svd_sk('SK_SVD_ModularStock', Path(r'D:\FPS3D\FPSGAME\SourceAssets\SVDStockAdapter20260923\SVD_StockModular_Editable.blend'), is_blend=True)
surgical_upgrade_svd_sk('SK_SVD_Modular',      Path(r'D:\FPS3D\FPSGAME\SourceAssets\SVDAttachments20260923\Exports\SK_SVD_Modular.fbx'), is_blend=False)

print(f'ALL_7_PSO1_OCULAR_R3_DONE ({time.time()-t0:.1f}s) -> {fbx_out}', flush=True)
