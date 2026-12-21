"""Inspect M249 skeletal mesh FBX: material slots, UV layers, weapon bones, vertex weights,
connected islands of M249_OpticalHousing / charging handle / front & rear iron sights."""
import json
from pathlib import Path
import bpy
import numpy as np

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit")
OUT_DIR.mkdir(parents=True, exist_ok=True)

import sys
fbx_path = Path(sys.argv[-1]) if sys.argv[-1].endswith(".fbx") else Path(r"D:\FPS3D\FPSGAME\SourceAssets\M249Orpind20261107\Exports\SK_M249_V7.fbx")
print("INSPECTING:", fbx_path, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(fbx_path), use_custom_normals=True)

report = {"fbx": str(fbx_path), "meshes": [], "bones": {}}
for o in bpy.context.scene.objects:
    if o.type == "ARMATURE":
        for b in o.data.bones:
            if any(k in b.name for k in ("WPN", "PKM", "M249", "Charge", "Bolt", "Cover", "Tray", "Sight", "Trigger", "Bipod", "Box", "Belt")):
                p = b.parent.name if b.parent else None
                h = [round(float(x) * 100.0, 3) for x in b.head_local]
                t = [round(float(x) * 100.0, 3) for x in b.tail_local]
                report["bones"][b.name] = {"parent": p, "head_cm": h, "tail_cm": t}
                print(f"  BONE {b.name:26s} parent={str(p):16s} head_cm={h}", flush=True)
    elif o.type == "MESH":
        me = o.data
        mw = o.matrix_world
        verts_w = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64) * 100.0
        counts = {}
        vids_by_slot = {}
        for poly in me.polygons:
            mi = poly.material_index
            counts[mi] = counts.get(mi, 0) + 1
            s = vids_by_slot.setdefault(mi, set())
            for vi in poly.vertices:
                s.add(vi)
        slots = []
        for i, m in enumerate(me.materials):
            mname = m.name if m else "None"
            vids = sorted(vids_by_slot.get(i, []))
            if vids:
                pts = verts_w[vids]
                bmin = [round(float(x), 2) for x in pts.min(axis=0)]
                bmax = [round(float(x), 2) for x in pts.max(axis=0)]
            else:
                bmin = bmax = []
            slots.append({"idx": i, "name": mname, "polys": counts.get(i, 0), "verts": len(vids), "min_cm": bmin, "max_cm": bmax})
            print(f"  SLOT[{i:2d}] {mname:32s} polys={counts.get(i,0):6d} min={bmin} max={bmax}", flush=True)

        vg_counts = {}
        idx_to_name = {vg.index: vg.name for vg in o.vertex_groups}
        for v in me.vertices:
            for g in v.groups:
                if g.weight > 0.01:
                    nm = idx_to_name[g.group]
                    if any(k in nm for k in ("WPN", "PKM", "M249", "Charge", "Bolt", "Cover", "Tray", "Sight", "Trigger", "Bipod", "Box", "Belt")):
                        vg_counts[nm] = vg_counts.get(nm, 0) + 1
        print("  WEAPON VERTEX GROUPS:", flush=True)
        for nm, cnt in sorted(vg_counts.items()):
            print(f"    {nm:28s}: {cnt:6d} verts", flush=True)
        report["meshes"].append({
            "name": o.name,
            "verts": len(me.vertices),
            "polys": len(me.polygons),
            "uvs": [u.name for u in me.uv_layers],
            "slots": slots,
            "weapon_vgs": vg_counts,
        })

(OUT_DIR / "sk_m249_fbx_inspect.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("WROTE sk_m249_fbx_inspect.json", flush=True)
