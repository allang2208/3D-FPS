"""Imports Blender LOD1/LOD2 FBX into the eerieGlowDeadTree swaying chain & bell parts (Non-Nanite small movers)."""
import unreal as u

EAL = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
ROOT = "/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes/"
EXP = "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EerieGlowDeadTree/Export_V2/"
mat = u.load_asset("/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Materials/M_HM_EGT_HollowTree")
for name in ("SM_HM_EGT_ChainL", "SM_HM_EGT_ChainR", "SM_HM_EGT_BellBig", "SM_HM_EGT_BellSmallL", "SM_HM_EGT_BellSmallR"):
    sm = u.load_asset(ROOT + name)
    for lod in (1, 2):
        r = SM_SUB.import_lod(sm, lod, EXP + f"{name}_LOD{lod}.fbx")
        if r < 0:
            raise RuntimeError(f"import_lod failed {name} LOD{lod}")
    for i in range(len(sm.get_editor_property("static_materials"))):
        sm.set_material(i, mat)
    sm.modify()
    EAL.save_loaded_asset(sm, False)
    print(f"[LOD] {name} lods={int(sm.get_num_lods())} tris={[int(sm.get_num_triangles(i)) for i in range(int(sm.get_num_lods()))]}")
print("EGT_PART_LODS_DONE")
