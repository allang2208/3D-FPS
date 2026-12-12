// Source/FPSGAME/Monsters/MonsterPreloadRegistry.cpp
// Host SHA-256 (UTF-8, LF) 023a880941e78fb49237ac7496cb49698a5ad73aca842f1df185a994060f1b4f

// L23
#include "MagicCrystalObelisk.h"

// L119-121
    AddUniquePath(Out, TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_LostSpellbook.SM_DungeonEvent_LostSpellbook"));
    if (bIncludeVisuals)
        AddUniquePath(Out, TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_LostSpellbook_Book.SM_DungeonEvent_LostSpellbook_Book"));

// L132
        AddUniquePath(Out, TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_LostSpellbook_Dissolve.M_CAV_LostSpellbook_Dissolve"));

// L172-175
    else if (MonsterClass->IsChildOf(AMagicCrystalObelisk::StaticClass()))
    {
        AMagicCrystalObelisk::GatherAssetPaths(Out, bIncludeVisuals);
    }

// L277-280
    else if (S.Contains(TEXT("BlueCrystalResearcher")) || S.Contains(TEXT("ObeliskResearcher")))
    {
        ABlueCrystalResearcher::GatherAssetPaths(Out, bIncludeVisuals);
    }

// L293-296
    else if (S.Contains(TEXT("MagicCrystalObelisk")))
    {
        AMagicCrystalObelisk::GatherAssetPaths(Out, bIncludeVisuals);
    }
