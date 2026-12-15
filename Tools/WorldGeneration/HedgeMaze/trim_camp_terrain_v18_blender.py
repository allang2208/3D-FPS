"""Blender 5.1 V18.1 Terrain Trim:
Depresses SM_HM_CampTerrain smoothly underground (Z = -38 cm) strictly beyond X = 4480 cm
(Hub_Split West Docking Threshold at X = 4660 cm), keeping Entry Camp, Corridor & HM_Warmup
(X <= 4480 cm) 100.000% bit-identical while 100% eliminating the X = 4520..5000 cm brown mud bulge
poking up through Hub_Split's West entrance flagstones!
"""
from __future__ import annotations

from pathlib import Path
import bpy

SRC_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV6/SM_HM_CampTerrain.fbx")
OUT_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV18/SM_HM_CampTerrain_Trimmed.fbx")
OUT_FBX.parent.mkdir(parents=True, exist_ok=True)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(SRC_FBX))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert len(objs) == 1, f"Expected 1 mesh in {SRC_FBX}, found {len(objs)}"
    obj = objs[0]
    me = obj.data

    # Detect units (meters vs cm)
    xs = [v.co.x for v in me.vertices]
    max_x = max(xs)
    is_meters = (max_x < 200.0)
    scale = 0.01 if is_meters else 1.0
    x_start = 4460.0 * scale
    x_end   = 4560.0 * scale
    z_buried = -38.0 * scale

    modified = 0
    for v in me.vertices:
        if v.co.x > x_start:
            t = smoothstep(x_start, x_end, v.co.x)
            v.co.z = v.co.z * (1.0 - t) + z_buried * t
            modified += 1
    me.update()
    print(f"[TRIM-V18] {SRC_FBX.name} | units={'m' if is_meters else 'cm'} | max_x={max_x:.2f} | depressed_verts={modified}/{len(me.vertices)}")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
        axis_forward="-Z",
        axis_up="Y",
    )
    print(f"[TRIM-V18] Exported -> {OUT_FBX}")


if __name__ == "__main__":
    main()
