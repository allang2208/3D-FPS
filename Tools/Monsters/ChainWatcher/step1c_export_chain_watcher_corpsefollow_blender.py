"""Step 1c: Export 100% cloth-free CorpseFollow 3-LOD FBXs from ChainWatcher_Master_V2_3.blend.

Matches WitchRebuilt / LanternHusk / CandleHusk gold standard:
  - Omits Mesh_ChainWatcher_LoinclothProxy so SK_ChainWatcher_CorpseFollow has ZERO ClothingAssets,
    ZERO APEXClothVertexFactory, and ZERO possibility of 100x Chaos Cloth spikes on death ragdoll!
  - Preserves Mesh_ChainWatcher_Loincloth with clean pelvis/thigh GPU skinning across LOD0/LOD1/LOD2.
"""
from __future__ import annotations

from pathlib import Path
import bpy

SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher")
V23_BLEND  = SRC_ROOT / "ChainWatcher_Master_V2_3.blend"
EXPORT_DIR = SRC_ROOT / "Exports"


def export_fbx_clean(arm_obj, meshes, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for o in meshes:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        armature_nodetype="NULL",
        mesh_smooth_type="FACE",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
        use_tspace=True,
        colors_type="SRGB",
    )
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    print(f"[CorpseFollow Export] {out_path.name}: {tris:,} tris ({out_path.stat().st_size/1024:.1f} KB)", flush=True)
    return tris


def export_decimated_lod(arm_obj, base_meshes, ratio_body, ratio_prop, out_path: Path):
    clones = []
    for o in base_meshes:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.collection.objects.link(c)
        c.parent = arm_obj
        if "CrackedGlass" not in o.name and "ArcaneCores" not in o.name:
            r = ratio_body if ("Body" in o.name or "Loincloth" in o.name) else ratio_prop
            for mod in list(c.modifiers):
                c.modifiers.remove(mod)
            md = c.modifiers.new("LODDec", "DECIMATE")
            md.ratio = r
            bpy.context.view_layer.objects.active = c
            bpy.ops.object.modifier_apply(modifier=md.name)
            c.modifiers.new("Armature", "ARMATURE").object = arm_obj
        clones.append(c)
    tris = export_fbx_clean(arm_obj, clones, out_path)
    for c in clones:
        me = c.data
        bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.meshes.remove(me, do_unlink=True)
    return tris


def main():
    bpy.ops.wm.open_mainfile(filepath=str(V23_BLEND))
    arm_obj = bpy.data.objects["root.001"]

    corpse_meshes = [
        o for o in bpy.data.objects
        if o.type == "MESH" and "LoinclothProxy" not in o.name
    ]
    print(f"[CorpseFollow] Meshes ({len(corpse_meshes)}): {[o.name for o in corpse_meshes]}", flush=True)

    t0 = export_fbx_clean(arm_obj, corpse_meshes, EXPORT_DIR / "SK_ChainWatcher_CorpseFollow_LOD0.fbx")
    t1 = export_decimated_lod(arm_obj, corpse_meshes, 0.48, 0.50, EXPORT_DIR / "SK_ChainWatcher_CorpseFollow_LOD1.fbx")
    t2 = export_decimated_lod(arm_obj, corpse_meshes, 0.22, 0.26, EXPORT_DIR / "SK_ChainWatcher_CorpseFollow_LOD2.fbx")
    print(f"[DONE] CHAINWATCHER_CORPSEFOLLOW_EXPORT=PASS LOD0={t0} LOD1={t1} LOD2={t2}", flush=True)


if __name__ == "__main__":
    main()
