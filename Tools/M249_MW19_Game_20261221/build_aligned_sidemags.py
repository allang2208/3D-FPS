"""Rebuild aligned SM_m249_side_mag_30 and SM_m249_side_mag_45 directly in SK_M249_V7's
WPN_SOCKET_Magazine rest frame (L_ref) so they seat straight into the native M249 left-side
STANAG magwell (34.36 deg chute, Y=12.51 cm) with NO SM_M249_SidePort adapter, preserving
all 7 UV layers (UVMap, SeamUV, SeamBasis0..4), custom split normals, and material slot name.

Also renders a 4-panel visual check on UNMODIFIED SK_M249_V7.fbx for both 30-rd and 45-rd."""
from pathlib import Path
import bpy, json, math, sys
import numpy as np
from mathutils import Matrix, Vector

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
sys.path.insert(0, str(PRJ / 'SourceAssets/ExtMagPattern20260919'))
from export_tangents import export as export_fbx_tangents
WORK_DIR = PRJ / 'Work' / TOOL_DIR.name
MAG_OUT = WORK_DIR / 'SideMags'
MAG_OUT.mkdir(parents=True, exist_ok=True)

M249_DIR = PRJ / 'SourceAssets/M249Orpind20261107'
M249_FBX = M249_DIR / 'Exports/SK_M249_V7.fbx'
SRC_30_BLEND = M249_DIR / 'Repair17/Exports/SM_m249_side_mag_30.blend'
SRC_45_BLEND = M249_DIR / 'Repair17/Exports/SM_m249_side_mag_45.blend'
PARTS_META = json.loads((PRJ / 'Work/M249_MW19_GMod_20261221/parts_meta.json').read_text(encoding='utf8'))


def compute_exact_mag_local_align():
    """Load SK_M249_V7.fbx to compute exact T_MAG_M_TO_CM and M_align_in_mag_local."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(M249_FBX))
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    wpn_b = arm.data.bones['WPN_root']
    mag_b = arm.data.bones['WPN_SOCKET_Magazine']

    w0 = arm.matrix_world @ wpn_b.head_local
    T_WORLD_TO_CM = Matrix.Translation(Vector((0.14, 0.0, 0.0))) @ Matrix.Scale(100.0, 4) @ Matrix.Translation(-w0)
    M_mag_world = arm.matrix_world @ mag_b.matrix_local
    T_MAG_M_TO_CM = T_WORLD_TO_CM @ M_mag_world

    # Exact R2 approved alignment matrix in unified cm space
    M_smag_cm = Matrix(PARTS_META['landmarks_cm']['smag_align_matrix_cm'])

    # Map back into WPN_SOCKET_Magazine bone-local meters (same frame as FBX/UE StaticMesh * 0.01!)
    M_mag_local_m = T_MAG_M_TO_CM.inverted() @ M_smag_cm @ T_MAG_M_TO_CM
    # Note: in Blender, when SM_m249_side_mag_{30,45}.blend has scene unit meters or cm, let's check scale!
    return T_WORLD_TO_CM, T_MAG_M_TO_CM, M_smag_cm, M_mag_local_m


def inspect_and_export_mag(src_blend: Path, out_fbx: Path, out_blend: Path, M_mag_local_m: Matrix, T_MAG_M_TO_CM: Matrix, label: str):
    bpy.ops.wm.open_mainfile(filepath=str(src_blend))
    sc = bpy.context.scene
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    print(f'\n=== INSPECT {label} ({src_blend.name}) ===', flush=True)
    print(f'  unit_scale={sc.unit_settings.scale_length} unit={sc.unit_settings.length_unit} meshes={[o.name for o in meshes]}', flush=True)
    assert len(meshes) >= 1
    # Check each mesh object
    for mo in meshes:
        me = mo.data
        uvs = [uv.name for uv in me.uv_layers]
        mats = [m.name if m else None for m in me.materials]
        pts = np.array([tuple(mo.matrix_world @ v.co) for v in me.vertices], dtype=np.float64)
        print(f'  OBJ {mo.name}: verts={len(me.vertices)} polys={len(me.polygons)} uvs={uvs} mats={mats} scale={tuple(round(x,4) for x in mo.scale)} loc={tuple(round(x,4) for x in mo.location)}', flush=True)
        print(f'    world bounds: min={np.round(pts.min(0), 4).tolist()} max={np.round(pts.max(0), 4).tolist()}', flush=True)

    # Pick the primary magazine mesh (exclude helper/reference meshes if any)
    target = meshes[0]
    if len(meshes) > 1:
        # Pick the one matching label or having 7 UVs
        for mo in meshes:
            if len(mo.data.uv_layers) == 7:
                target = mo
                break
        # Delete any non-target meshes so export only contains the clean magazine
        for mo in list(bpy.data.objects):
            if mo != target:
                bpy.data.objects.remove(mo, do_unlink=True)

    # Check whether target world coords are in meters (~0.10..0.25) or cm (~10..25)
    pts_w = np.array([tuple(target.matrix_world @ v.co) for v in target.data.vertices], dtype=np.float64)
    span = float(np.linalg.norm(pts_w.max(0) - pts_w.min(0)))
    in_cm = span > 2.0  # > 2 means coordinates are already in cm (~18-28 cm), < 2 means meters (~0.18-0.28 m)
    print(f'  target={target.name} span={span:.4f} in_cm={in_cm}', flush=True)

    # Build exact transform in target's world unit!
    if in_cm:
        S_cm = Matrix.Scale(100.0, 4)
        S_m = Matrix.Scale(0.01, 4)
        M_apply_world = S_cm @ M_mag_local_m @ S_m
    else:
        M_apply_world = M_mag_local_m

    # Bake object matrix + alignment directly into mesh vertices AND custom split normals (matches Repair17/author_models.py!)
    total_xf = M_apply_world @ target.matrix_world
    target.matrix_world = Matrix.Identity(4)
    me = target.data
    orig_normals = [n.vector.copy() for n in me.corner_normals]
    nmat = total_xf.to_3x3().inverted().transposed()
    for v in me.vertices:
        v.co = total_xf @ v.co
    me.normals_split_custom_set([(nmat @ n).normalized() for n in orig_normals])
    me.update()

    pts_after = np.array([tuple(v.co) for v in target.data.vertices], dtype=np.float64)
    # Also compute unified cm coords to verify against native magwell!
    pts_m = pts_after * (0.01 if in_cm else 1.0)
    pts_cm = np.array([tuple(T_MAG_M_TO_CM @ Vector(p)) for p in pts_m], dtype=np.float64)
    print(f'  AFTER local bounds: min={np.round(pts_after.min(0), 4).tolist()} max={np.round(pts_after.max(0), 4).tolist()}', flush=True)
    print(f'  AFTER unified cm:   min={np.round(pts_cm.min(0), 3).tolist()} max={np.round(pts_cm.max(0), 3).tolist()}', flush=True)

    # Check if Repair17 FBX used unit scale=0.01 or 1.0 by matching UE SM_m249_side_mag_30 origin:
    # From probe: UE origin = (10.876, -0.233, 6.395) cm!
    # So UE_X = Blender_X * 100 (or *1 if cm), UE_Y = -Blender_Y * 100, UE_Z = Blender_Z * 100!
    # Export FBX matching Unreal StaticMesh scale so 100 cm = 1 m (UE imports FBX in cm directly)!
    bpy.ops.object.select_all(action='DESELECT')
    target.select_set(True)
    bpy.context.view_layer.objects.active = target

    # If in_cm is False (meters, unit_scale=1.0), Blender FBX exporter with global_scale=1.0 & apply_unit_scale=True
    # automatically writes 1 m = 100 cm to FBX (so UE imports 0.108m as 10.8cm!).
    # Verify explicitly by checking pre-transform vs UE probe origin!
    orig_ctr = 0.5 * (pts_w.min(0) + pts_w.max(0))
    print(f'  ORIG bbox center={np.round(orig_ctr, 4).tolist()} (UE probe origin 30=[10.876,-0.233,6.395], 45=[15.432,2.503,5.690])', flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True)
    fixed_loops = export_fbx_tangents(target.data, out_fbx)
    print(f'  EXPORTED {out_fbx} ({out_fbx.stat().st_size} bytes, fixed_tangent_loops={fixed_loops})', flush=True)
    return dict(
        label=label,
        verts=len(target.data.vertices),
        polys=len(target.data.polygons),
        uvs=[uv.name for uv in target.data.uv_layers],
        mats=[m.name if m else None for m in target.data.materials],
        in_cm=in_cm,
        orig_ctr=np.round(orig_ctr, 4).tolist(),
        after_local_min=np.round(pts_after.min(0), 4).tolist(),
        after_local_max=np.round(pts_after.max(0), 4).tolist(),
        after_cm_min=np.round(pts_cm.min(0), 3).tolist(),
        after_cm_max=np.round(pts_cm.max(0), 3).tolist(),
    )


def render_unmodified_audit(T_WORLD_TO_CM, T_MAG_M_TO_CM, fbx30: Path, fbx45: Path):
    """Render unmodified SK_M249_V7.fbx + aligned 30-rd and 45-rd FBX to verify ZERO clipping with closed native dust cover!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = 960
    sc.render.resolution_y = 640
    sc.render.image_settings.file_format = 'PNG'
    sc.world = bpy.data.worlds.new('W')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0.14, 0.16, 0.19, 1.0)
    sc.world.node_tree.nodes['Background'].inputs[1].default_value = 1.4

    # Import unmodified SK_M249_V7.fbx into unified cm
    bpy.ops.import_scene.fbx(filepath=str(M249_FBX))
    src_obj = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    src_obj.modifiers.clear()
    src_obj.parent = None
    src_obj.data.transform(T_WORLD_TO_CM @ src_obj.matrix_world)
    src_obj.matrix_world = Matrix.Identity(4)
    bpy.data.objects.remove(arm, do_unlink=True)

    # Remove skin/foregrip/box/belt faces only for clear magwell inspection; keep 100% unmodified receiver & closed dust cover!
    import bmesh
    slot_names = [m.name if m else '' for m in src_obj.data.materials]
    hide_slots = {i for i, n in enumerate(slot_names) if n.startswith('Skin_') or 'Box' in n or 'Belt' in n or n in ('M249_Factory_Foregrip', 'M249_Bipod')}
    bm = bmesh.new(); bm.from_mesh(src_obj.data)
    del_f = [f for f in bm.faces if f.material_index in hide_slots]
    bmesh.ops.delete(bm, geom=del_f, context='FACES')
    bm.to_mesh(src_obj.data); bm.free(); src_obj.data.update()

    # Clean metallic gray material for gun receiver, warm tan/gold for magazine to spot ANY millimeter overlap!
    mat_gun = bpy.data.materials.new('GunGray'); mat_gun.use_nodes = True
    bs_g = mat_gun.node_tree.nodes['Principled BSDF']
    bs_g.inputs['Base Color'].default_value = (0.18, 0.20, 0.22, 1.0); bs_g.inputs['Roughness'].default_value = 0.42; bs_g.inputs['Metallic'].default_value = 0.65
    for i in range(len(src_obj.data.materials)):
        src_obj.data.materials[i] = mat_gun

    mat_mag = bpy.data.materials.new('MagBrass'); mat_mag.use_nodes = True
    bs_m = mat_mag.node_tree.nodes['Principled BSDF']
    bs_m.inputs['Base Color'].default_value = (0.52, 0.40, 0.24, 1.0); bs_m.inputs['Roughness'].default_value = 0.38; bs_m.inputs['Metallic'].default_value = 0.72

    def load_mag(fbx_p, nm):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(fbx_p))
        added = [o for o in bpy.data.objects if o not in before and o.type == 'MESH'][0]
        added.name = nm
        added.data.transform(T_MAG_M_TO_CM @ added.matrix_world)
        added.matrix_world = Matrix.Identity(4)
        added.data.materials.clear(); added.data.materials.append(mat_mag)
        return added

    m30 = load_mag(fbx30, 'Mag30')
    m45 = load_mag(fbx45, 'Mag45')

    # Lights
    for nm, loc, rot, en in [
        ('Key', (-40, 25, 35), (math.radians(52), 0, math.radians(-125)), 12000),
        ('Fill', (-35, -15, -10), (math.radians(110), 0, math.radians(-50)), 5000),
        ('Rim', (25, 45, 25), (math.radians(65), 0, math.radians(145)), 6000),
    ]:
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = en; ld.size = 30.0
        lo = bpy.data.objects.new(nm, ld); lo.location = loc; lo.rotation_euler = rot
        sc.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new('Cam'); cam_d.lens = 55.0; cam_d.clip_start = 0.2; cam_d.clip_end = 500.0
    cam = bpy.data.objects.new('Cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam

    def aim(eye, tgt):
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()

    views = [
        ('30_side',  True,  False, (-32.0, 22.0, 4.0),  (-3.0, 12.5, 2.0)),
        ('30_front', True,  False, (-16.0, 38.0, 8.0),  (-4.0, 12.5, 2.5)),
        ('45_side',  False, True,  (-38.0, 22.0, 2.0),  (-5.0, 12.5, 0.5)),
        ('45_1p',    False, True,  (-6.0, -28.0, 16.0), (-3.0, 14.0, 3.0)),
    ]
    for tag, v30, v45, eye, tgt in views:
        m30.hide_render = not v30
        m45.hide_render = not v45
        aim(eye, tgt)
        sc.render.filepath = str(MAG_OUT / f'audit_{tag}.png')
        bpy.ops.render.render(write_still=True)
    print('RENDERED_UNMODIFIED_SIDEMAG_AUDIT', flush=True)


def main():
    T_WORLD_TO_CM, T_MAG_M_TO_CM, M_smag_cm, M_mag_local_m = compute_exact_mag_local_align()
    info = {}
    info['30'] = inspect_and_export_mag(
        SRC_30_BLEND, MAG_OUT / 'SM_m249_side_mag_30.fbx', MAG_OUT / 'SM_m249_side_mag_30.blend',
        M_mag_local_m, T_MAG_M_TO_CM, 'SM_m249_side_mag_30')
    info['45'] = inspect_and_export_mag(
        SRC_45_BLEND, MAG_OUT / 'SM_m249_side_mag_45.fbx', MAG_OUT / 'SM_m249_side_mag_45.blend',
        M_mag_local_m, T_MAG_M_TO_CM, 'SM_m249_side_mag_45')
    (MAG_OUT / 'sidemag_export_info.json').write_text(json.dumps(info, indent=2), encoding='utf8')
    print('BUILD_ALIGNED_SIDEMAGS_DONE', flush=True)


if __name__ == '__main__':
    main()
