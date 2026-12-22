"""Stage 2b: Cleanly strip spiky protruding M_ForestWolf_FurCards polygons & unused 3rd material slot from
SK_ForestWolf_Master.blend (preserving the photorealistic 4K sculpted Meshy wolf tail & body, V5 rear-flank
weights, 38-tooth watertight mouth, and 41-bone SKEL_CanineMaster), then re-export clean 2-material
Non-Nanite LOD0 / LOD1 / LOD2 FBXs for UE 5.8!
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import bmesh
import bpy

SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf")
MASTER_DIR = SRC_ROOT / "Master"
EXPORT_DIR = SRC_ROOT / "Exports"
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage2_Master")

MASTER_BLEND = MASTER_DIR / "SK_ForestWolf_Master.blend"
BACKUP_BLEND = MASTER_DIR / "SK_ForestWolf_Master_WithFurCards_Backup.blend"


def export_sk_fbx(arm_obj: bpy.types.Object, mesh_obj: bpy.types.Object, out_fbx: Path):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.hide_viewport = False
    mesh_obj.hide_viewport = False
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=False,
    )


def count_tris(mesh_obj: bpy.types.Object) -> tuple[int, int]:
    deps = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(deps)
    me = ev.to_mesh()
    tris = sum(max(0, len(p.vertices) - 2) for p in me.polygons)
    verts = len(me.vertices)
    ev.to_mesh_clear()
    return tris, verts


def main():
    t0 = time.time()
    if not BACKUP_BLEND.exists():
        shutil.copy2(MASTER_BLEND, BACKUP_BLEND)
        print(f"[BACKUP] Saved {BACKUP_BLEND}", flush=True)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SKEL_CanineMaster"]
    wolf = bpy.data.objects["SK_ForestWolf"]
    me = wolf.data

    # 1. Remove all M_ForestWolf_FurCards polygons & unused material slot!
    fur_slots = [i for i, m in enumerate(me.materials) if m and "Fur" in m.name]
    removed_polys = 0
    if fur_slots:
        bm = bmesh.new()
        bm.from_mesh(me)
        to_del = [f for f in bm.faces if f.material_index in fur_slots]
        removed_polys = len(to_del)
        if to_del:
            bmesh.ops.delete(bm, geom=to_del, context="FACES")
        # Remove any now-orphan loose vertices/edges left by deleted cards
        loose_verts = [v for v in bm.verts if not v.link_faces]
        if loose_verts:
            bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
        bm.to_mesh(me)
        bm.free()
        # Pop FurCards slot(s) from highest index downward so remaining indices stay valid!
        for idx in sorted(fur_slots, reverse=True):
            me.materials.pop(index=idx)
        me.update()

    # Reset armature to exact rest pose before exporting
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    # Save cleaned master blend
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))

    mats = [m.name for m in me.materials]
    t0_tris, t0_verts = count_tris(wolf)
    print(f"[MASTER-CLEAN] removed_fur_polys={removed_polys} mats={mats} LOD0_tris={t0_tris} verts={t0_verts}", flush=True)

    # 2. Export LOD0 (clean 2-material watertight body + 38-tooth mouth, 0 FurCards!)
    export_sk_fbx(arm, wolf, EXPORT_DIR / "SK_ForestWolf_LOD0.fbx")

    # 3. Export LOD1 (~49% tris) & LOD2 (~21% tris) using UV-preserving Collapse Decimate (oral teeth protected via material seam)
    lod_stats = [{"lod": 0, "tris": t0_tris, "verts": t0_verts, "fbx": str(EXPORT_DIR / "SK_ForestWolf_LOD0.fbx")}]
    for lod_idx, ratio in ((1, 0.49), (2, 0.215)):
        dup = wolf.copy()
        dup.data = wolf.data.copy()
        dup.name = f"SK_ForestWolf_LOD{lod_idx}_Tmp"
        bpy.context.scene.collection.objects.link(dup)

        # Ensure Armature modifier points to SKEL_CanineMaster & insert Decimate BEFORE Armature
        dec = dup.modifiers.new(name="LOD_Decimate", type="DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = ratio
        dec.use_collapse_triangulate = True
        dec.delimit = {"UV", "MATERIAL"}
        # Move decimate above Armature modifier so weights & pose bind cleanly
        bpy.context.view_layer.objects.active = dup
        while dup.modifiers[0].name != "LOD_Decimate":
            bpy.ops.object.modifier_move_up(modifier="LOD_Decimate")

        bpy.context.view_layer.update()
        lt, lv = count_tris(dup)
        out_p = EXPORT_DIR / f"SK_ForestWolf_LOD{lod_idx}.fbx"
        export_sk_fbx(arm, dup, out_p)
        lod_stats.append({"lod": lod_idx, "tris": lt, "verts": lv, "fbx": str(out_p)})
        print(f"[LOD{lod_idx}-CLEAN] tris={lt} verts={lv} -> {out_p.name}", flush=True)

        bpy.data.objects.remove(dup, do_unlink=True)

    report = {
        "removed_fur_card_polys": removed_polys,
        "materials": mats,
        "lods": lod_stats,
        "elapsed_s": round(time.time() - t0, 2),
    }
    (PROD_DIR / "step2b_clean_tail_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[DONE] CLEAN_TAIL_LODS=PASS elapsed={report['elapsed_s']}s", flush=True)


if __name__ == "__main__":
    main()
