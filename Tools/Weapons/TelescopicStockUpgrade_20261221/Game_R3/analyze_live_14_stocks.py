"""Inspect all 14 exported live tactical_telescopic FBXs in Blender 5.1:
Per-material-slot vertex/poly counts and bounding boxes (in UE cm AND Blender m),
plus check whether each stock matches M4 body scale/axes."""
import json
from pathlib import Path
import bpy
import numpy as np

LIVE_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3\LiveExports")
AUDIT = json.loads((LIVE_DIR / "live_14_audit.json").read_text(encoding="utf-8"))

report = {}
for key, meta in AUDIT.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fbx_path = Path(meta["fbx"])
    bpy.ops.import_scene.fbx(filepath=str(fbx_path), use_custom_normals=True)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    objs_info = []
    for o in meshes:
        me = o.data
        mw = o.matrix_world
        # Compute per-material-index bounds in world space (Blender meters -> *100 = cm)
        verts_w = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64)
        slot_polys = {}
        slot_vids = {}
        for p in me.polygons:
            mi = p.material_index
            slot_polys[mi] = slot_polys.get(mi, 0) + 1
            s = slot_vids.setdefault(mi, set())
            for vi in p.vertices:
                s.add(vi)
        slot_stats = []
        for mi in sorted(slot_polys.keys()):
            vids = np.array(sorted(slot_vids[mi]), dtype=np.int64)
            pts = verts_w[vids] * 100.0  # cm
            mname = me.materials[mi].name if mi < len(me.materials) and me.materials[mi] else f"Slot_{mi}"
            slot_stats.append({
                "slot_idx": mi,
                "mat_name": mname,
                "polys": slot_polys[mi],
                "verts": int(len(vids)),
                "min_cm": [round(float(x), 3) for x in pts.min(axis=0)],
                "max_cm": [round(float(x), 3) for x in pts.max(axis=0)],
                "size_cm": [round(float(x), 3) for x in (pts.max(axis=0) - pts.min(axis=0))],
            })
        all_cm = verts_w * 100.0
        objs_info.append({
            "obj_name": o.name,
            "total_verts": len(me.vertices),
            "total_polys": len(me.polygons),
            "all_min_cm": [round(float(x), 3) for x in all_cm.min(axis=0)],
            "all_max_cm": [round(float(x), 3) for x in all_cm.max(axis=0)],
            "all_size_cm": [round(float(x), 3) for x in (all_cm.max(axis=0) - all_cm.min(axis=0))],
            "slots": slot_stats,
        })
    report[key] = {
        "ue_min_cm": meta["min_cm"],
        "ue_max_cm": meta["max_cm"],
        "ue_slots": meta["slots"],
        "fbx_objs": objs_info,
    }
    o0 = objs_info[0]
    print(f"[{key:14s}] objs={len(objs_info)} polys={o0['total_polys']:6d} "
          f"all_cm=[{o0['all_min_cm'][0]:.2f}..{o0['all_max_cm'][0]:.2f}, "
          f"{o0['all_min_cm'][1]:.2f}..{o0['all_max_cm'][1]:.2f}, "
          f"{o0['all_min_cm'][2]:.2f}..{o0['all_max_cm'][2]:.2f}]")
    for s in o0["slots"]:
        print(f"   slot {s['slot_idx']} ({s['mat_name']:32s}): polys={s['polys']:6d} "
              f"X=[{s['min_cm'][0]:7.2f},{s['max_cm'][0]:7.2f}] "
              f"Y=[{s['min_cm'][1]:7.2f},{s['max_cm'][1]:7.2f}] "
              f"Z=[{s['min_cm'][2]:7.2f},{s['max_cm'][2]:7.2f}]")

out_json = LIVE_DIR / "live_14_geometry_analysis.json"
out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print("WROTE:", out_json)
