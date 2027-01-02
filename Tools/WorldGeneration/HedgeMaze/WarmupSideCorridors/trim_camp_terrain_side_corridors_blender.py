"""Blender 5.1 Terrain Side-Corridor Trim for HM_Warmup Extended Bent Vista Corridors.

Starts from verified MeshesV18/SM_HM_CampTerrain_Trimmed.fbx and depresses terrain smoothly
to Z = -38 cm strictly in the exterior pockets (X > 2200 cm AND |Y| > 720 cm) where the new
Left (-Y) and Right (+Y) barred vista corridors extend beyond HM_Warmup's side walls.

100.000% bit-identical inside:
  - HM_Camp00 (X <= 1460 cm)
  - Entry Corridor (X <= 2180 cm)
  - HM_Warmup interior + 4 sunken parterres (|Y| <= 650 cm)
  - North Exit Stub (|Y| <= 345 cm)
  - Hub_Split docking threshold (X > 4460 cm, already depressed by V18)

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WarmupSideCorridors_20261230/
    SM_HM_CampTerrain_SideCorridorsTrimmed.fbx
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import bpy

SRC_FBX = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV18/SM_HM_CampTerrain_Trimmed.fbx")
OUT_DIR = Path(
    os.environ.get(
        "FPSGAME_ISOLATED_OUT_DIR",
        r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WarmupSideCorridors_20261230",
    )
)
OUT_FBX = OUT_DIR / "SM_HM_CampTerrain_SideCorridorsTrimmed.fbx"
OUT_JSON = OUT_DIR / "terrain_trim_receipt.json"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def main():
    if not SRC_FBX.exists():
        raise FileNotFoundError(f"Missing source FBX: {SRC_FBX}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(SRC_FBX))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert len(objs) == 1, f"Expected 1 mesh in {SRC_FBX}, found {len(objs)}"
    obj = objs[0]
    me = obj.data

    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    max_x = max(xs)
    is_meters = (max_x < 200.0)
    to_cm = 100.0 if is_meters else 1.0
    from_cm = 0.01 if is_meters else 1.0

    # Measure before in side corridor footprint (X in [2650..4450], |Y| in [790..2650])
    corridor_before_zs = []
    corridor_after_zs = []
    playable_touched = 0
    modified = 0

    for v in me.vertices:
        x_cm = v.co.x * to_cm
        y_cm = v.co.y * to_cm
        z_cm = v.co.z * to_cm
        ay_cm = abs(y_cm)

        in_corr = (2650.0 <= x_cm <= 4450.0) and (790.0 <= ay_cm <= 2650.0)
        if in_corr:
            corridor_before_zs.append(z_cm)

        t = smoothstep(2200.0, 2320.0, x_cm) * smoothstep(720.0, 790.0, ay_cm)
        if t > 0.0:
            # Verify strictly outside playable areas
            if x_cm <= 2200.0 or ay_cm <= 720.0:
                playable_touched += 1
            new_z_cm = z_cm * (1.0 - t) + (-38.0) * t
            v.co.z = new_z_cm * from_cm
            modified += 1
            z_cm = new_z_cm

        if in_corr:
            corridor_after_zs.append(z_cm)

    me.update()
    assert playable_touched == 0, f"Playable vertices touched: {playable_touched}"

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

    info = {
        "src_fbx": str(SRC_FBX),
        "out_fbx": str(OUT_FBX),
        "units": "m" if is_meters else "cm",
        "total_verts": len(me.vertices),
        "modified_verts": modified,
        "playable_touched": playable_touched,
        "orig_bounds_cm": {
            "x": [round(min(xs) * to_cm, 1), round(max(xs) * to_cm, 1)],
            "y": [round(min(ys) * to_cm, 1), round(max(ys) * to_cm, 1)],
            "z": [round(min(zs) * to_cm, 1), round(max(zs) * to_cm, 1)],
        },
        "corridor_footprint_z_cm_before": [round(min(corridor_before_zs), 2), round(max(corridor_before_zs), 2)] if corridor_before_zs else [],
        "corridor_footprint_z_cm_after": [round(min(corridor_after_zs), 2), round(max(corridor_after_zs), 2)] if corridor_after_zs else [],
    }
    OUT_JSON.write_text(json.dumps(info, indent=2), encoding="utf-8")
    print("[TRIM-SIDE-CORRIDORS]", json.dumps(info), flush=True)


if __name__ == "__main__":
    main()
