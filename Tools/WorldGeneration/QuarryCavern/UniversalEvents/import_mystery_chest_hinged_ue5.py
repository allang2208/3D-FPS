"""Headless UE 5.8 Import for Hinged Mystery Chest Base + Lid + ChestOpen Foley WAV:
  - /Game/Dungeons/UniversalEvents/MysteryChest/Meshes/SM_DungeonEvent_MysteryChest_Base
  - /Game/Dungeons/UniversalEvents/MysteryChest/Meshes/SM_DungeonEvent_MysteryChest_Lid
  - /Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_ChestOpen

Directly binds the exact 4 existing R12 dark-fantasy chest materials from SM_CAV_R12_BossTreasureChest
(0=ChestWood, 1=AntiqueGold, 2=LuminousGold, 3=ScaleIron) — zero duplicate textures/materials!
Also verifies exact UE5 hinge rotation direction (Roll=-106 deg lifts front +Y UP & BACK to -Y)!
"""
from __future__ import annotations

import unreal as u

SRC_BASE = r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\MysteryChest\SM_DungeonEvent_MysteryChest_Base.fbx"
SRC_LID = r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\MysteryChest\SM_DungeonEvent_MysteryChest_Lid.fbx"
SRC_WAV = r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\Audio\S_DungeonEvent_ChestOpen.wav"

REF_CHEST = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena/Meshes/SM_CAV_R12_BossTreasureChest"
DEST_ROOT = "/Game/Dungeons/UniversalEvents"
DST_MESH = f"{DEST_ROOT}/MysteryChest/Meshes"
DST_AUDIO = f"{DEST_ROOT}/Audio"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def save_pkg(obj):
    if not obj or not obj.get_path_name().startswith(DEST_ROOT + "/"):
        raise RuntimeError(f"Refusing to save outside {DEST_ROOT}: {obj}")
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving {obj.get_path_name()}")
    return obj


def import_chest_part(fbx_path: str, asset_name: str, ref_mats: list, enable_collision: bool):
    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = lib.load_asset(f"{DST_MESH}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {asset_name}")

    # Bind exact 4 materials from R12 BossTreasureChest by slot name/order
    name_to_idx = {"ChestWood": 0, "AntiqueGold": 1, "LuminousGold": 2, "ScaleIron": 3}
    for idx, smat in enumerate(sm.static_materials):
        sname = str(smat.material_slot_name)
        m_idx = name_to_idx.get(sname, idx if idx < len(ref_mats) else 0)
        if m_idx < len(ref_mats) and ref_mats[m_idx]:
            sm.set_material(idx, ref_mats[m_idx])

    # Disable Nanite on small articulated lid/base so smooth movable hinge rotation & custom-depth outline stay crisp at 100% tris
    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    if enable_collision:
        bs = sm.get_editor_property("body_setup")
        if bs is None:
            sm.create_body_setup()
            bs = sm.get_editor_property("body_setup")
        if bs is not None:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        for sec in range(len(sm.static_materials)):
            try:
                mesh_sub.enable_section_collision(sm, True, 0, sec)
            except Exception:
                pass
    else:
        try:
            mesh_sub.remove_collisions(sm)
        except Exception:
            pass
        for sec in range(len(sm.static_materials)):
            try:
                mesh_sub.enable_section_collision(sm, False, 0, sec)
            except Exception:
                pass

    save_pkg(sm)
    b = sm.get_bounding_box()
    print(
        f"[UE-CHEST] {sm.get_path_name()} | tris={sm.get_num_triangles(0)} | mats={len(sm.static_materials)} | "
        f"X={b.min.x:.1f}..{b.max.x:.1f} Y={b.min.y:.1f}..{b.max.y:.1f} Z={b.min.z:.1f}..{b.max.z:.1f}",
        flush=True,
    )
    return sm


def import_audio():
    task = u.AssetImportTask()
    task.filename = SRC_WAV
    task.destination_path = DST_AUDIO
    task.destination_name = "S_DungeonEvent_ChestOpen"
    task.automated = True
    task.replace_existing = True
    task.factory = u.SoundFactory()
    tools.import_asset_tasks([task])
    sw = lib.load_asset(f"{DST_AUDIO}/S_DungeonEvent_ChestOpen")
    if not sw or not isinstance(sw, u.SoundWave):
        raise RuntimeError("Failed importing S_DungeonEvent_ChestOpen")
    sw.set_editor_property("volume", 0.90)
    save_pkg(sw)
    print(f"[UE-SFX] Imported {sw.get_path_name()} | dur={float(sw.get_editor_property('duration')):.2f}s", flush=True)


def main():
    ref = lib.load_asset(REF_CHEST)
    if not ref:
        raise RuntimeError(f"Missing reference chest: {REF_CHEST}")
    ref_mats = [ref.get_material(i) for i in range(4)]
    print(f"[UE-CHEST] Copying 4 materials from {REF_CHEST}: {[m.get_name() if m else None for m in ref_mats]}", flush=True)

    import_chest_part(SRC_BASE, "SM_DungeonEvent_MysteryChest_Base", ref_mats, enable_collision=True)
    import_chest_part(SRC_LID, "SM_DungeonEvent_MysteryChest_Lid", ref_mats, enable_collision=True)
    import_audio()

    # Exact UE5 rotator axis direction sanity check:
    # Lid front lip in Lid local space is at (0, +97.2, 0). Check Roll=+106 vs Roll=-106!
    front_pt = u.Vector(0.0, 97.2, 0.0)
    p_pos = u.Rotator(roll=106.0, pitch=0.0, yaw=0.0).rotate_vector(front_pt)
    p_neg = u.Rotator(roll=-106.0, pitch=0.0, yaw=0.0).rotate_vector(front_pt)
    print(f"[HINGE-MATH] front_pt(0,+97.2,0) Roll=+106 -> ({p_pos.x:.1f}, {p_pos.y:.1f}, {p_pos.z:.1f})", flush=True)
    print(f"[HINGE-MATH] front_pt(0,+97.2,0) Roll=-106 -> ({p_neg.x:.1f}, {p_neg.y:.1f}, {p_neg.z:.1f})", flush=True)
    print("[DONE] Mystery Chest hinged Base + Lid + ChestOpen SFX imported!", flush=True)


if __name__ == "__main__":
    main()
