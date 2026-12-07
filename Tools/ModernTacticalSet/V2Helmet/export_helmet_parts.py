"""Export object-tagged UE component-space (cm) mesh data from TS01_Helmet_{Jason,Kaitlin}_V2_GAME.blend
so `helmet_v2_skeletal_bake.py` can perform exact BVH neutral de-penetration, rigid-buckle preservation,
face-morph projection, and head/neck_02 skinning using NumPy + SciPy."""
import json
from pathlib import Path
import bpy
import numpy as np

OUT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\ModernTacticalSet20261113\HelmetV2_20261206")
MAT_ORDER = [
    "Composite",
    "MeshCover",
    "Cordura",
    "DarkPolymer",
    "Gunmetal",
    "Webbing",
    "Rubber",
    "LoopPile",
    "PadMesh",
    "Lens",
    "Label",
]


def dump_rig(rig):
    blend_fp = OUT / "Models" / f"TS01_Helmet_{rig}_V2_GAME.blend"
    bpy.ops.wm.open_mainfile(filepath=str(blend_fp))

    objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("REFERENCE_ONLY")]
    objs.sort(key=lambda o: o.name)

    positions = []
    vert_obj_ids = []
    obj_names = []
    triangles = []
    tri_mats = []
    uvs = []
    normals = []

    for oid, ob in enumerate(objs):
        obj_names.append(ob.name)
        me = ob.data
        me.calc_loop_triangles()
        uv = me.uv_layers.active
        if uv is None:
            raise RuntimeError(f"Missing UV on {ob.name}")
        slot_name = ob.data.materials[0].name.removeprefix("V2_").split(".")[0]
        slot = MAT_ORDER.index(slot_name)
        mw = ob.matrix_world
        n_mat = mw.to_3x3().inverted().transposed()
        v_off = len(positions)
        for v in me.vertices:
            wp = mw @ v.co
            # Exact Blender meters (-Y front) -> UE component cm (+Y front)
            positions.append([float(wp.x * 100.0), float(-wp.y * 100.0), float(wp.z * 100.0)])
            vert_obj_ids.append(oid)
        for t in me.loop_triangles:
            triangles.append([v_off + int(i) for i in t.vertices])
            tri_mats.append(slot)
            uvs.append([[float(uv.data[li].uv.x), float(1.0 - uv.data[li].uv.y)] for li in t.loops])
            tns = []
            for li in t.loops:
                nv = (n_mat @ me.corner_normals[li].vector).normalized()
                tns.append([float(nv.x), float(-nv.y), float(nv.z)])
            normals.append(tns)

    npz_fp = OUT / "Authored" / f"helmet_{rig}_parts_ue.npz"
    np.savez_compressed(
        npz_fp,
        positions=np.asarray(positions, dtype=np.float32),
        vert_obj_ids=np.asarray(vert_obj_ids, dtype=np.int32),
        triangles=np.asarray(triangles, dtype=np.int32),
        tri_mats=np.asarray(tri_mats, dtype=np.int32),
        uvs=np.asarray(uvs, dtype=np.float32),
        normals=np.asarray(normals, dtype=np.float32),
    )
    meta_fp = OUT / "Authored" / f"helmet_{rig}_parts_meta.json"
    meta_fp.write_text(
        json.dumps({"rig": rig, "obj_names": obj_names, "material_slots": ["V2_" + s for s in MAT_ORDER]}, indent=2),
        encoding="utf-8",
    )
    print(f"DUMPED {rig}: verts={len(positions)} tris={len(triangles)} objs={len(obj_names)} -> {npz_fp}", flush=True)


def main():
    for rig in ("Jason", "Kaitlin"):
        dump_rig(rig)


if __name__ == "__main__":
    main()
