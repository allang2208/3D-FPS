r"""Extract body.npz directly from archived F-drive AKM_Body_Master.blend into Work/AKM_MW19_GMod_20261218/body.npz."""
import json
from pathlib import Path
import bpy
import numpy as np

R1 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKM_MW19_20261218\R1")
WORK = Path(r"D:\FPS3D\FPSGAME\Work\AKM_MW19_GMod_20261218")
WORK.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(R1 / "Model" / "AKM_Body_Master.blend"))
mesh_list = json.loads((R1 / "Source" / "mesh.json").read_text(encoding="utf-8"))

body_npz = {}
for j, (name, bind_bone, atlas) in enumerate(mesh_list):
    o = bpy.data.objects.get(name)
    assert o is not None, f"Missing object {name} in AKM_Body_Master.blend"
    me = o.data
    me.calc_loop_triangles()
    uv_layer = me.uv_layers.active.data if me.uv_layers.active else None
    tris = me.loop_triangles
    buf = np.zeros((len(tris) * 3, 8), dtype=np.float32)
    k = 0
    for lt in tris:
        for li in lt.loops:
            lp = me.loops[li]
            v = me.vertices[lp.vertex_index]
            buf[k, 0:3] = v.co[:]
            buf[k, 3:6] = v.normal[:]
            if uv_layer:
                buf[k, 6:8] = uv_layer[li].uv[:]
            k += 1
    body_npz[str(j)] = buf

np.savez_compressed(WORK / "body.npz", **body_npz)
print(f"EXTRACTED_BODY_NPZ: {len(body_npz)} parts -> {WORK / 'body.npz'}", flush=True)
