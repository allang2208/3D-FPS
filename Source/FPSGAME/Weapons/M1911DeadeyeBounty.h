#pragma once

#include "CoreMinimal.h"

class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
struct FColdSteelItem;

namespace M1911DeadeyeBounty
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_m1911");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("m1911_deadeye_bounty");
    inline constexpr const TCHAR* GripId = TEXT("m1911_deadeye_grip");
    inline constexpr const TCHAR* GripMeshPath =
        TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Meshes/SM_M1911_DeadeyeGrip.SM_M1911_DeadeyeGrip");
    inline constexpr const TCHAR* GripMaterialPath =
        TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Ivory.MI_N9DE_Ivory");

    inline bool IsCompanionPiece(const FString& SlotKey, const FString& Value)
    {
        return SlotKey == TEXT("reargrip") && Value == GripId;
    }

    inline void UnlockCompanions(TMap<FString, TSet<FString>>& Known)
    {
        const auto* Bodies = Known.Find(Slot);
        if (!Bodies || !Bodies->Contains(Id))
            return;
        Known.FindOrAdd(TEXT("reargrip")).Add(GripId);
    }

    inline bool HasGripInstalled(const FString& Definition, const TMap<FString, FString>& Parts)
    {
        return Definition == Weapon && Parts.FindRef(TEXT("reargrip")) == GripId;
    }

    inline constexpr const TCHAR* FactoryMeshPath =
        TEXT("/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny.SK_N9_Manny");
    inline constexpr const TCHAR* MeshPath =
        TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Manny.SK_N9_DeadeyeBounty_Manny");
    inline constexpr const TCHAR* LeftMeshPath =
        TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Left.SK_N9_DeadeyeBounty_Left");
    inline constexpr const TCHAR* DualRightMeshPath =
        TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_r.SK_Dual_N9_DeadeyeBounty_r");
    inline constexpr const TCHAR* DualLeftMeshPath =
        TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_l.SK_Dual_N9_DeadeyeBounty_l");
    inline constexpr const TCHAR* DualMW19RightMeshPath =
        TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_MW19_r.SK_Dual_N9_DeadeyeBounty_MW19_r");
    inline constexpr const TCHAR* DualMW19LeftMeshPath =
        TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_MW19_l.SK_Dual_N9_DeadeyeBounty_MW19_l");

    // Compensator muzzle crown sits at Y=+21.50 cm in UE5 WPN_root space vs factory WPN_SOCKET_Muzzle at Y=+15.59 cm.
    inline constexpr float MuzzleOffsetCM = 5.91f;

    // Coaxial R3b slim iron-sight axis in UE5 WPN_root bone-local metres (WPN_root carries 100x FBX bone scale):
    //   Rear thin-wall ghost ring center:  (0, -0.04120, 0.04520) m -> (0, -4.120, 4.520) cm
    //   Front high-contrast ivory bead:    (0,  0.20378, 0.04520) m -> (0, 20.378, 4.520) cm
    inline const FVector ADSRearRoot(0.0f, -0.04120f, 0.04520f);
    inline const FVector ADSFrontRoot(0.0f, 0.20378f, 0.04520f);
    inline const FVector ADSUpRoot(0.0f, 0.0f, 1.0f);

    inline constexpr const TCHAR* GripSlotName = TEXT("M_N9_Walnut");
    inline constexpr const TCHAR* PipsSlotName = TEXT("M_N9_DeadeyePips");

    inline const TCHAR* DualMeshPath(int32 Side)
    {
        return Side ? DualLeftMeshPath : DualRightMeshPath;
    }

    inline const TCHAR* DualMW19MeshPath(int32 Side)
    {
        return Side ? DualMW19LeftMeshPath : DualMW19RightMeshPath;
    }

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool Matches(const USkeletalMeshComponent* Host);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    void ShowFactoryGrip(USkeletalMeshComponent* Host, bool bVisible);
}
