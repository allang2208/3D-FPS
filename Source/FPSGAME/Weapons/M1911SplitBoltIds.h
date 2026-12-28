#pragma once
#include "CoreMinimal.h"

// Stable catalog identity shared by tier lookup, bundle unlock, optic and grip selectors.
namespace M1911SplitBolt
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_m1911");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("m1911_split_bolt");
    inline constexpr const TCHAR* OpticId = TEXT("m1911_sb2_micro_reflex");
    inline constexpr const TCHAR* GripId = TEXT("m1911_sb2_grip");
    inline constexpr const TCHAR* OpticMeshPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Meshes/SM_SB2_MicroReflex_M1911.SM_SB2_MicroReflex_M1911");
    inline constexpr const TCHAR* GripMeshPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Meshes/SM_M1911_SB2_GripSurface.SM_M1911_SB2_GripSurface");
    inline constexpr const TCHAR* GripMaterialPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Materials/MI_SB2_GripSurface_V2_4K.MI_SB2_GripSurface_V2_4K");

    inline bool IsCompanionPiece(const FString& SlotKey, const FString& Value)
    {
        return (SlotKey == TEXT("optic") && Value == OpticId)
            || (SlotKey == TEXT("reargrip") && Value == GripId);
    }

    inline void UnlockCompanions(TMap<FString, TSet<FString>>& Known)
    {
        const auto* Bodies = Known.Find(Slot);
        if (!Bodies || !Bodies->Contains(Id))
            return;
        Known.FindOrAdd(TEXT("optic")).Add(OpticId);
        Known.FindOrAdd(TEXT("reargrip")).Add(GripId);
    }
}
