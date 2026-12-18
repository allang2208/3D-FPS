"""Export M4A1, HK416, and QBZ191 runtime-framed FBXs from DrumV2_MW19_Master.blend."""
import bpy
import json
import numpy as np
from pathlib import Path
from mathutils import Matrix

ROOT = Path(r'd:\FPS3D\FPSGAME')
SRC_UPGRADE = ROOT / 'SourceAssets' / 'LargeDrumUpgrade20260920'
V2_DIR = ROOT / 'Work' / 'M4A1_MW19_Game_20261218' / 'DrumV2_MW19'
FBX_DIR = V2_DIR / 'Export'
FBX_DIR.mkdir(parents=True, exist_ok=True)

FRAMES = json.loads((SRC_UPGRADE / 'Reference' / 'author_frames.json').read_text(encoding='utf-8'))


def set_active(ob):
    bpy.ops.object.select_all(action='DESELECT')
    ob.hide_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def export_variant(src_ob, obj_name, mat4, fbx_path):
    ob = src_ob.copy()
    ob.data = src_ob.data.copy()
    ob.name = obj_name
    bpy.context.collection.objects.link(ob)
    ob.data.transform(mat4)
    # Ensure UV0 is active and cleanly named
    if ob.data.uv_layers:
        ob.data.uv_layers[0].name = 'DrumV2_UV0'
        ob.data.uv_layers.active = ob.data.uv_layers[0]
    set_active(ob)
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={'MESH'},
        axis_forward='-Y',
        axis_up='Z',
        bake_anim=False,
        mesh_smooth_type='FACE',
        use_tspace=True,
    )
    pts = np.array([list(v.co) for v in ob.data.vertices])
    info = {
        'fbx': str(fbx_path),
        'tris': len(ob.data.polygons),
        'verts': len(ob.data.vertices),
        'min_m': pts.min(axis=0).round(4).tolist(),
        'max_m': pts.max(axis=0).round(4).tolist(),
        'slots': [m.name for m in ob.data.materials],
    }
    bpy.data.objects.remove(ob, do_unlink=True)
    print(f'EXPORTED {obj_name}: tris={info["tris"]} slots={info["slots"]} -> {fbx_path}', flush=True)
    return info


def main():
    bpy.ops.wm.open_mainfile(filepath=str(V2_DIR / 'DrumV2_MW19_Master.blend'))
    canon = bpy.data.objects['SM_DrumV2_MW19_Canonical']
    m_m4 = Matrix(FRAMES['M4']['canonical_to_source'])
    m_qbz = Matrix(FRAMES['QBZ191']['canonical_to_source'])

    exports = {
        'M4A1':   export_variant(canon, 'SM_M4_LargeDrum',      m_m4,  FBX_DIR / 'SM_M4_LargeDrum.fbx'),
        'HK416':  export_variant(canon, 'SM_HK416_large_drum',  m_m4,  FBX_DIR / 'SM_HK416_large_drum.fbx'),
        'QBZ191': export_variant(canon, 'SM_QBZ191_drum',       m_qbz, FBX_DIR / 'SM_QBZ191_drum.fbx'),
    }
    (V2_DIR / 'drum_v2_export_receipt.json').write_text(json.dumps(exports, indent=2), encoding='utf-8')
    print('DRUM_V2_FBX_EXPORT_ALL_DONE', flush=True)


if __name__ == '__main__':
    main()
