"""Step 1b: Split exposed wound bare-copper induction coils (part_id == 190) out of
A762EM_Handguard_root into dedicated material slot M_A762_EMRail_Copper (slot 10) while
preserving the exact baked Handguard UV atlas (+0 MB extra VRAM, zero re-bake!).

Result:
  - Slot 1 (M_A762_Handguard) -> MI_A762EM_Handguard (Metallic=0.08, matte 2x2 twill carbon fiber)
  - Slot 10 (M_A762_EMRail_Copper) -> MI_A762EM_Copper (Metallic=0.94, gleaming burnished copper coils)
"""
import json
from pathlib import Path
import bpy
import numpy as np

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762EMRail_20261209")
SRC_BLEND = PROD / "Source" / "A762_EMRail_Master.blend"
EXP_DIR = PROD / "Exports"
FRAMES = json.loads(Path(r"D:\FPS3D\FPSGAME\SourceAssets\A762ReceiverGrip20261001\Input\frames.json").read_text(encoding="utf-8"))

FLIP = np.array([0.01, -0.01, 0.01], dtype=np.float64)
ROOT_REST = np.array(FRAMES["root_rest"], dtype=np.float64)


def export_filtered_bin(me, keep_tri_mask, name, slot_name, bone="WPN_root"):
    me.calc_loop_triangles()
    co = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    nn = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)
    bind = ROOT_REST if bone == "WPN_root" else np.linalg.inv(np.array(FRAMES["bind_to_root"][bone], dtype=np.float64))
    co = co @ bind[:3, :3].T + bind[:3, 3]
    nn = nn @ bind[:3, :3].T
    co = co / FLIP
    nn = nn * np.array([1.0, -1.0, 1.0], dtype=np.float64)
    nn = np.divide(nn, np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-8))

    tris_all = np.array([tuple(f.vertices) for f in me.loop_triangles], dtype=np.int32)
    loops_all = np.array([tuple(f.loops) for f in me.loop_triangles], dtype=np.int32)

    tris = tris_all[keep_tri_mask]
    loops = loops_all[keep_tri_mask]

    # Deduplicate any accidental identical triangles
    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    uniq = counts[inv] == 1
    tris = tris[uniq]
    loops = loops[uniq]

    # Compact vertex buffer so each slot only holds its own used vertices
    used_verts, remap = np.unique(tris, return_inverse=True)
    co_compact = co[used_verts]
    tris_compact = remap.reshape(-1, 3).astype(np.int32)

    uv0_raw = np.array([tuple(u.uv) for u in me.uv_layers[0].data], dtype=np.float32)
    uv0_raw[:, 1] = 1.0 - uv0_raw[:, 1]
    uv0 = uv0_raw[loops]
    channels = [uv0, uv0.copy(), np.zeros_like(uv0), np.zeros_like(uv0)]

    fname = f"{name}.bin"
    head = {
        "name": name,
        "file": fname,
        "slot": slot_name,
        "bone": bone,
        "vertices": int(len(co_compact)),
        "triangles": int(len(tris_compact)),
        "uv_sets": 4,
    }
    with (EXP_DIR / fname).open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        co_compact.astype(np.float32).tofile(f)
        tris_compact.astype(np.int32).tofile(f)
        nn[loops].astype(np.float32).tofile(f)
        for ch in channels:
            ch.astype(np.float32).tofile(f)
    return head


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))
    hg = bpy.data.objects.get("A762EM_Handguard_root")
    if not hg:
        raise RuntimeError("Missing A762EM_Handguard_root in A762_EMRail_Master.blend")
    me = hg.data
    me.calc_loop_triangles()
    pid_attr = me.attributes.get("part_id")
    if not pid_attr:
        raise RuntimeError("Missing part_id attribute on A762EM_Handguard_root")
    pid_loops = np.empty(len(me.loops), dtype=np.float32)
    pid_attr.data.foreach_get("value", pid_loops)
    tri_loop0 = np.array([f.loops[0] for f in me.loop_triangles], dtype=np.int32)
    tri_pid = np.rint(pid_loops[tri_loop0] * 255.0).astype(np.int32)

    is_copper = (tri_pid == 190)
    is_carbon = ~is_copper
    print(f"SPLIT_HANDGUARD: carbon_tris={int(is_carbon.sum())} copper_tris={int(is_copper.sum())}", flush=True)
    if int(is_copper.sum()) == 0 or int(is_carbon.sum()) == 0:
        raise RuntimeError("Unexpected empty carbon or copper triangle split!")

    h_hg = export_filtered_bin(me, is_carbon, "A762EM_Handguard_root", "M_A762_Handguard", "WPN_root")
    h_cu = export_filtered_bin(me, is_copper, "A762EM_Copper_root", "M_A762_EMRail_Copper", "WPN_root")

    manifest_path = EXP_DIR / "manifest.json"
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    new_em = [p for p in m["em_parts"] if p["name"] not in ("A762EM_Handguard_root", "A762EM_Copper_root")]
    new_em.append(h_hg)
    new_em.append(h_cu)
    m["em_parts"] = new_em
    m["em_tris"] = sum(p["triangles"] for p in new_em)
    m["total_gun_tris"] = m["em_tris"] + m["reused_tris"]
    manifest_path.write_text(json.dumps(m, indent=2), encoding="utf-8")
    print(f"SPLIT_COMPLETE: hg={h_hg['triangles']} copper={h_cu['triangles']} total_em={m['em_tris']}", flush=True)


if __name__ == "__main__":
    main()
