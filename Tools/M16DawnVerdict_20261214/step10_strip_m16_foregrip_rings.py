"""Strip the two legacy handguard wrap-around barrel-clamp rings from the 5 M16A2 underbarrel foregrip FBXs
while retaining the clean low-profile bottom Picatinny mount block (z <= 5.95 cm) for both Factory M16A2 and
Dawn Verdict bottom rail.

Outputs clean FBXs to:
  F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Exports/M16NoRingForegrips/SM_M16_<key>.fbx
Original source files under D:/FPS3D/FPSGAME/SourceAssets/M16UniversalAttachments20260920/Meshes/ are NEVER overwritten.
"""
import json
from pathlib import Path
import bpy
import bmesh
import numpy as np

SRC_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16UniversalAttachments20260920\Meshes")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214\Exports\M16NoRingForegrips")
OUT_DIR.mkdir(parents=True, exist_ok=True)

KEYS = ["vertical", "tactical_vertical", "canted", "prism", "angled"]
report = {}

for key in KEYS:
    src_fbx = SRC_DIR / f"SM_M16_{key}.fbx"
    out_fbx = OUT_DIR / f"SM_M16_{key}.fbx"
    if not src_fbx.exists():
        raise FileNotFoundError(str(src_fbx))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.import_scene.fbx(filepath=str(src_fbx))

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected 1 mesh in {src_fbx}, found {len(meshes)}")
    ob = meshes[0]
    me = ob.data

    # Identify M16_InterfaceMetal slot index
    mat_names = [m.name if m else "" for m in me.materials]
    iface_idx = None
    for i, nm in enumerate(mat_names):
        if "M16_InterfaceMetal" in nm:
            iface_idx = i
            break
    if iface_idx is None:
        raise RuntimeError(f"No M16_InterfaceMetal slot in {src_fbx}: {mat_names}")

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    # Connected face islands belonging to M16_InterfaceMetal
    f_iface = [f for f in bm.faces if f.material_index == iface_idx]
    visited = set()
    removed_faces = []
    kept_islands = 0
    removed_islands = 0

    for f in f_iface:
        if f.index in visited:
            continue
        stack = [f]
        visited.add(f.index)
        comp = []
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.material_index == iface_idx and nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        pts = np.array([list(ob.matrix_world @ v.co) for cf in comp for v in cf.verts])
        z_max = float(pts[:, 2].max())
        x_span = float(pts[:, 0].max() - pts[:, 0].min())
        # The two handguard wrap-around rings reach z_max ~ 12.8 cm and x_span ~ 7.44 cm;
        # the clean bottom Picatinny adapter sits at z <= 5.95 cm and x_span <= 2.75 cm.
        if z_max > 0.080 or x_span > 0.045:
            removed_faces.extend(comp)
            removed_islands += 1
        else:
            kept_islands += 1

    if removed_islands != 2:
        raise RuntimeError(f"{key}: expected 2 wrap rings to remove, found {removed_islands}!")

    bmesh.ops.delete(bm, geom=removed_faces, context="FACES")
    # Clean up orphan vertices left by deleted rings
    orphan_verts = [v for v in bm.verts if not v.link_faces]
    if orphan_verts:
        bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")

    bm.to_mesh(me)
    bm.free()
    me.update()

    pts_after = np.array([list(ob.matrix_world @ v.co) for v in me.vertices])
    report[key] = {
        "src": str(src_fbx),
        "out": str(out_fbx),
        "removed_ring_islands": removed_islands,
        "kept_rail_islands": kept_islands,
        "removed_faces": len(removed_faces),
        "remaining_polys": len(me.polygons),
        "materials": mat_names,
        "bbox_min_cm": [round(float(v) * 100.0, 3) for v in pts_after.min(axis=0)],
        "bbox_max_cm": [round(float(v) * 100.0, 3) for v in pts_after.max(axis=0)],
    }

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        axis_forward="-Z",
        axis_up="Y",
    )
    print(f"STRIPPED_RINGS[{key}]: removed={removed_islands} rings ({len(removed_faces)} faces) maxZ={report[key]['bbox_max_cm'][2]:.2f}cm -> {out_fbx}", flush=True)

(OUT_DIR / "strip_rings_receipt.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("STEP10_STRIP_M16_FOREGRIP_RINGS_COMPLETE", flush=True)
