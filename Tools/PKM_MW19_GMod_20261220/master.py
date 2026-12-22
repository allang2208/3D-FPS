"""Assemble a portable single-file Blender 5.1 action library master (`PKM_MW19_V9_R2.blend`)
for FPSGAME PKM (55 articulated mechanical & belt parts incl. PKM_CarryHandle + 8 packed PBR materials incl. OliveBox)
+ true UE5 V9 open-hand bare-arm Armature & skinned mesh + Camera track + all 25 60Hz Actions."""
from pathlib import Path
import sys, json, shutil
import bpy
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
OUT = WORK / 'Animation'
CLIPS_DIR = OUT / 'Poses'

MASTER_DIR = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKM_MW19_GMod_20261220\R2')
MASTER_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(TOOL))
import blender_stage as BS


def build_v9_armature(bind_mats, bone_names, parent_indices):
    arm_d = bpy.data.armatures.new('SK_V9_Arms')
    arm_o = bpy.data.objects.new('V9_Arms_Rig', arm_d)
    bpy.context.scene.collection.objects.link(arm_o)
    bpy.context.view_layer.objects.active = arm_o
    bpy.ops.object.mode_set(mode='EDIT')

    ebones = []
    for i, bn in enumerate(bone_names):
        eb = arm_d.edit_bones.new(bn)
        M = Matrix(bind_mats[i].tolist())
        head = M.translation
        y_ax = Vector((M[0][1], M[1][1], M[2][1])).normalized()
        eb.head = head
        eb.tail = head + y_ax * 3.0
        eb.matrix = M
        eb.length = 3.0
        ebones.append(eb)
    for i, pi in enumerate(parent_indices):
        if pi >= 0:
            ebones[i].parent = ebones[pi]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm_o.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    return arm_o


def attach_skin_weights(hands_obj, arm_o, bind_npz, bone_names):
    wts = bind_npz['weights']
    for bn in bone_names:
        hands_obj.vertex_groups.new(name=bn)
    for vi in range(len(wts)):
        row = wts[vi]
        nz = np.flatnonzero(row > 1e-4)
        for bi in nz:
            hands_obj.vertex_groups[int(bi)].add([vi], float(row[bi]), 'REPLACE')
    hands_obj.parent = arm_o
    mod = hands_obj.modifiers.new('Armature', 'ARMATURE')
    mod.object = arm_o


def main():
    lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
    bind_npz = np.load(OUT / 'Bind.npz')
    cal = lib['calibration']
    mscale = float(cal['model_scale'])

    # Load base target metadata for parent hierarchy
    de50x_art = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216')
    tmeta = json.loads((de50x_art / 'V9_Retarget_Base_A/Target.json').read_text(encoding='utf8'))
    bone_names = lib['tracks']
    bidx = {n: i for i, n in enumerate(bone_names)}
    parent_indices = [bidx[p] if p in bidx else -1 for p in tmeta['parents']]

    ctx = BS.build_pkm_scene(res_x=1152, res_y=648, samples=16, model_scale=mscale)
    sc = ctx['scene']
    sc.render.fps = 60

    # Replace V9 rest positions with true open-bind rest vertices and skin onto V9 Armature
    me = ctx['hands'].data
    me.vertices.foreach_set('co', np.ascontiguousarray(bind_npz['vertices'], dtype=np.float32).ravel())
    me.update()

    arm_o = build_v9_armature(bind_npz['bind'], bone_names, parent_indices)
    attach_skin_weights(ctx['hands'], arm_o, bind_npz, bone_names)

    # Create a weapon control armature driving all 54 PKM parts + Camera cleanly via actions
    wpn_arm_d = bpy.data.armatures.new('SK_PKM_Control')
    wpn_arm_o = bpy.data.objects.new('PKM_Control_Rig', wpn_arm_d)
    sc.collection.objects.link(wpn_arm_o)
    bpy.context.view_layer.objects.active = wpn_arm_o
    bpy.ops.object.mode_set(mode='EDIT')
    for pname in BS.PART_NAMES:
        eb = wpn_arm_d.edit_bones.new(pname)
        eb.head = (0.0, 0.0, 0.0)
        eb.tail = (0.0, 5.0, 0.0)
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in wpn_arm_o.pose.bones:
        pb.rotation_mode = 'QUATERNION'

    # Parent each PKM mesh part & Camera to its bone in PKM_Control_Rig
    for idx, obj in ctx['parts'].items():
        pname = BS.PART_NAMES[idx]
        obj.parent = wpn_arm_o
        obj.parent_type = 'BONE'
        obj.parent_bone = pname
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_basis = Matrix.Identity(4)

    ctx['cam'].parent = wpn_arm_o
    ctx['cam'].parent_type = 'BONE'
    ctx['cam'].parent_bone = 'Camera'
    ctx['cam'].matrix_parent_inverse = Matrix.Identity(4)
    ctx['cam'].matrix_basis = Matrix.Identity(4)

    # Pose frame 0 to idle[0] so opening the .blend immediately shows the crisp PKM idle pose!
    idle_npz = np.load(CLIPS_DIR / 'idle.npz')
    idle_b = idle_npz['bones'][0].astype('d')
    idle_a = idle_npz['actors'][0].astype('d')
    bind_inv = np.linalg.inv(bind_npz['bind'].astype('d'))

    for i, bn in enumerate(bone_names):
        pb = arm_o.pose.bones[bn]
        M_world = Matrix(idle_b[i].tolist())
        pi = parent_indices[i]
        if pi >= 0:
            M_par = Matrix(idle_b[pi].tolist())
            M_rest_rel = Matrix((bind_inv[pi] @ bind_npz['bind'][i]).tolist())
            M_loc = M_rest_rel.inverted() @ (M_par.inverted() @ M_world)
        else:
            M_loc = Matrix(bind_inv[i].tolist()) @ M_world
        pb.matrix_basis = M_loc

    for idx, pname in enumerate(BS.PART_NAMES):
        pb = wpn_arm_o.pose.bones[pname]
        # Account for Blender bone +Y edit axis offset (edit bone tail=(0,5,0) -> bone mat is Identity!)
        pb.matrix_basis = Matrix(idle_a[idx].tolist())
        # Hide NewBox / NewBelt in default idle rest
        if idx in ctx['parts'] and ctx['vis_groups'][idx] in (2, 3):
            ctx['parts'][idx].hide_viewport = True
            ctx['parts'][idx].hide_render = True

    BS.set_fov_4x3(ctx['cam'].data, 78.0)
    sc.frame_start = 0
    sc.frame_end = 144
    sc.frame_set(0)
    bpy.context.view_layer.update()

    # Store full metadata custom properties on scene for full traceability
    sc['pkm_source_model'] = lib['source']
    sc['pkm_source_sha256'] = lib['sha256']
    sc['pkm_clips_count'] = len(lib['library'])

    bpy.ops.file.pack_all()
    out_blend = MASTER_DIR / 'PKM_MW19_V9_R2.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True, relative_remap=False)

    # Copy metadata manifests alongside master
    for src_f in [OUT / 'Library.json', OUT / 'Audio.json', WORK / 'calibration.json', WORK / 'ReadbackAudit.json', WORK / 'parts_meta.json']:
        if src_f.exists():
            shutil.copy2(src_f, MASTER_DIR / src_f.name)

    print(f'MASTER_SAVED {out_blend} size_mb={out_blend.stat().st_size / (1024*1024):.1f}', flush=True)


if __name__ == '__main__':
    main()
