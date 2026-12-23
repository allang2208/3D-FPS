"""QJB-201 V3 AAA Upgrade | Exact Blender MikkTSpace Tangent Frame Extractor for low.npz + uv.npy."""
import sys
from pathlib import Path
import bpy
import numpy as np

sys.dont_write_bytecode = True


def extract_mikk(work_dir):
    work_dir = Path(work_dir)
    d = np.load(work_dir / "low.npz")
    uv = np.load(work_dir / "uv.npy")
    p, f, n = d["p"], d["f"], d["n"]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("_MikkMesh")
    me.from_pydata(p.tolist(), [], f.tolist())
    me.update()
    layer = me.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", np.ascontiguousarray(uv, dtype="f").ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(f), dtype=bool))
    me.normals_split_custom_set(n.reshape(-1, 3).tolist())
    me.update()
    me.calc_tangents(uvmap="UVMap")

    def get(attr, k):
        arr = np.empty(k * len(me.loops), dtype="f")
        me.loops.foreach_get(attr, arr)
        return arr.reshape(-1, 3, k)

    np.savez(
        work_dir / "mikk.npz",
        n=get("normal", 3),
        t=get("tangent", 3),
        s=get("bitangent_sign", 1),
    )
    print(f"MIKK_OK [{work_dir.name}]: loops={len(me.loops):,}", flush=True)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:]
    extract_mikk(argv[0])
