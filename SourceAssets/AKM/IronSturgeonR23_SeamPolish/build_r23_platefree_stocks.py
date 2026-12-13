"""Export clean plate-free AKM stock FBXs dedicated to Red Ridge / Fire Lance (R23)
by stripping ONLY the standalone 4.10 x 0.50 x 3.80 cm factory-receiver square adapter plate
island from each of the 5 aftermarket AKM stocks. Leaves the shared factory AKM / Black Falcon
stock assets 100% untouched!
"""
import json
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


SOURCE = Path(r"d:\FPS3D\FPSGAME\SourceAssets")
OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\R23_RailSeamPolish\Stocks")
OUT.mkdir(parents=True, exist_ok=True)

STOCKS = {
    "skeleton": ("ReferenceStock5080_20260912/DetailRefine/akm/SM_SkeletonStock.fbx", True, "SM_AKM_RR_SkeletonStock.fbx"),
    "core_stock": ("CoreStock20260914/Meshy0914005605/AKM/SM_CoreStock.fbx", True, "SM_AKM_RR_CoreStock.fbx"),
    "qr_performance": ("MeshyPerformanceStock20260913/AKM/SM_PerformanceStock.fbx", True, "SM_AKM_RR_PerformanceStock.fbx"),
    "tactical_telescopic": ("TelescopicAllGunsRepair20261015/Final/AKM/SM_AKM_Telescopic_Matched.fbx", True, "SM_AKM_RR_TacticalTelescopicStock.fbx"),
    "legendary_tactical": ("LegendaryStock20261006/Integration/Exports/SM_TacticalStock_AKM.fbx", False, "SM_AKM_RR_LegendaryTacticalStock.fbx"),
}


def strip_square_plate(key, rel, rot_m90, out_name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(SOURCE / rel))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    removed_verts = 0
    for o in meshes:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        visited = set()
        to_delete = []
        for v in bm.verts:
            if v.index in visited:
                continue
            st = [v]
            comp = []
            visited.add(v.index)
            while st:
                cur = st.pop()
                comp.append(cur)
                for e in cur.link_edges:
                    nb = e.other_vert(cur)
                    if nb.index not in visited:
                        visited.add(nb.index)
                        st.append(nb)
            pts = []
            for cv in comp:
                p = o.matrix_world @ cv.co
                x, y, z = 100.0 * p.x, -100.0 * p.y, 100.0 * p.z
                pts.append(Vector((y, -x, z)) if rot_m90 else Vector((x, y, z)))
            dx = max(p.x for p in pts) - min(p.x for p in pts)
            dy = max(p.y for p in pts) - min(p.y for p in pts)
            dz = max(p.z for p in pts) - min(p.z for p in pts)
            # Match ONLY the exact 4.10 x 0.50 x 3.80 cm square factory-receiver adapter plate!
            if 3.95 <= dx <= 4.25 and 0.35 <= dy <= 0.65 and 3.65 <= dz <= 3.95:
                to_delete.extend(comp)
        if to_delete:
            removed_verts += len(to_delete)
            bmesh.ops.delete(bm, geom=to_delete, context="VERTS")
            bm.to_mesh(o.data)
            o.data.update()
        bm.free()

    if removed_verts == 0:
        raise RuntimeError(f"Did not find square plate island on {key}!")

    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    out_fbx = OUT / out_name
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        path_mode="RELATIVE",
    )
    # Compute new front Y_max in UE cm
    pts_after = []
    for o in meshes:
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            x, y, z = 100.0 * p.x, -100.0 * p.y, 100.0 * p.z
            pts_after.append(Vector((y, -x, z)) if rot_m90 else Vector((x, y, z)))
    ymax_local = max(p.y for p in pts_after)
    print(f"STRIPPED {key:22s} removed_verts={removed_verts:4d} -> {out_name} (new local Ymax={ymax_local:.2f} cm)")
    return {"source": rel, "fbx": out_name, "removed_plate_verts": removed_verts, "new_local_ymax_cm": round(ymax_local, 3)}


def main():
    manifest = {}
    for key, (rel, rot_m90, out_name) in STOCKS.items():
        manifest[key] = strip_square_plate(key, rel, rot_m90, out_name)
    (OUT / "platefree_stocks.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    print("R23_PLATEFREE_STOCKS_OK")


if __name__ == "__main__":
    main()
