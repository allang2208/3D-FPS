#pragma once

#include "CoreMinimal.h"

class UGunsmithSystem;
class USkeletalMesh;
class USkinnedMeshComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
struct FColdSteelItem;
struct FGunsmithStats;

namespace DesertEagleFerro
{
    inline constexpr auto Weapon = TEXT("ue_desert_eagle");
    inline constexpr auto Slot = TEXT("body");
    inline constexpr auto Id = TEXT("de50_ferro_mkiv");
    inline constexpr auto GripId = TEXT("de50_red_spine");
    inline constexpr auto GripSlot = TEXT("reargrip");
    inline constexpr auto BodyPlan = TEXT("mod_plan_ue_desert_eagle_body_de50_ferro_mkiv");
    inline bool IsGrip(const FString& Definition, const FString& SlotKey, const FString& Option)
    {
        return Definition == Weapon && SlotKey == GripSlot && Option == GripId;
    }
    inline void UnlockGrip(TMap<FString,TSet<FString>>& Known)
    {
        const auto* Bodies=Known.Find(Slot);
        if (Bodies && Bodies->Contains(Id)) Known.FindOrAdd(GripSlot).Add(GripId);
    }
    inline constexpr auto BaseGrip = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/Materials/MI_DE50_Ferro_Plain.MI_DE50_Ferro_Plain");
    inline constexpr auto Inset = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/Materials/MI_DE50_Ferro_RedSpine.MI_DE50_Ferro_RedSpine");
    inline constexpr auto StockGrip = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SM_DE50_RedSpine_Stock.SM_DE50_RedSpine_Stock");
    inline constexpr auto PyreGrip = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SM_DE50_RedSpine_Pyre.SM_DE50_RedSpine_Pyre");
    inline constexpr auto StockFinish = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/Materials/MI_DE50_RedSpine_Stock.MI_DE50_RedSpine_Stock");
    inline constexpr auto PyreFinish = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/Materials/MI_DE50_RedSpine_Pyre.MI_DE50_RedSpine_Pyre");
    template<class F> void VisitGripAssets(const FString& Body, const FString& Grip, F Emit)
    {
        if (Body == Id)
        {
            if (Grip == GripId) Emit(Inset);
            else if (Grip.IsEmpty() || Grip == TEXT("false")) Emit(BaseGrip);
        }
        else if (Grip == GripId)
        {
            const bool bGold = Body == TEXT("de50_sovereign_pyre");
            Emit(bGold ? PyreGrip : StockGrip);
            Emit(bGold ? PyreFinish : StockFinish);
        }
    }

    inline constexpr int32 PelletCount = 6;
    inline constexpr float DamagePerPellet = .40f;
    inline constexpr auto ModeKey = TEXT("de50_ferro_single");
    inline constexpr float SingleDamage = 2.f;
    inline constexpr double SingleInterval = 1.5;
    inline constexpr double SingleRange = 3.;
    inline constexpr double SingleRecoil = 1.25;
    bool SingleSelected(const FColdSteelItem& Item);
    bool SetSingle(FColdSteelItem& Item, bool bSingle);
    void ApplySingleStats(FGunsmithStats& Stats);
    FString ModeHint(bool bSingle, int32 HandIndex, bool bSelectable, bool bAuto);
    inline bool IsInstalledParts(const FString& Definition, const TMap<FString,FString>& Parts)
    {
        return Definition == Weapon && Parts.FindRef(Slot) == Id;
    }
    inline constexpr auto MeshPath = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SK_DE50_Ferro_Manny.SK_DE50_Ferro_Manny");
    inline constexpr auto DualRightMeshPath = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SK_Dual_DE50_Ferro_r.SK_Dual_DE50_Ferro_r");
    inline constexpr auto DualLeftMeshPath = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SK_Dual_DE50_Ferro_l.SK_Dual_DE50_Ferro_l");
    inline constexpr auto ExtendedMag = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/SM_Ferro_ExtMag.SM_Ferro_ExtMag");
    inline constexpr auto Diamond = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/Materials/MI_DE50_Ferro_Diamond.MI_DE50_Ferro_Diamond");
    inline constexpr auto QuickDot = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/Materials/MI_DE50_Ferro_QuickDot.MI_DE50_Ferro_QuickDot");
    inline constexpr auto SaddleSlot = TEXT("M_DE50_RearSaddle");
    inline constexpr auto SaddleFactory = TEXT("/Game/Weapons/DesertEagle/Gunsmith20261227/RearOptic_20261230/Materials/MI_DE50_RearSaddle_Factory.MI_DE50_RearSaddle_Factory");
    inline constexpr auto SaddlePyre = TEXT("/Game/Weapons/DesertEagle/Gunsmith20261227/RearOptic_20261230/Materials/MI_DE50_RearSaddle_Pyre.MI_DE50_RearSaddle_Pyre");
    inline constexpr auto SaddleFerro = TEXT("/Game/Weapons/DesertEagle/Gunsmith20261227/RearOptic_20261230/Materials/MI_DE50_RearSaddle_Ferro.MI_DE50_RearSaddle_Ferro");
    inline const TCHAR* SaddlePathForBody(const FString& Body)
    {
        if (Body == Id) return SaddleFerro;
        if (Body == TEXT("de50_sovereign_pyre")) return SaddlePyre;
        return SaddleFactory;
    }
    inline const TCHAR* DualMeshPath(int32 Side) { return Side ? DualLeftMeshPath : DualRightMeshPath; }

    bool IsMesh(const USkeletalMesh* Mesh);
    bool HasSeats(const USkeletalMesh* Mesh);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    void SetOpticSeat(USkeletalMeshComponent* Host, bool bActive);
    void ApplyOpticSaddleFinish(UStaticMeshComponent* Optic, const USkeletalMeshComponent* Host);
    void ApplyFit(USkeletalMeshComponent* Host, const TMap<FString,FString>& Parts);
    uint8 SeatMask(const USkeletalMeshComponent* Source);
    void ApplySeatMask(USkinnedMeshComponent* Target, uint8 Mask);
    void CopyFit(const USkeletalMeshComponent* Source, USkinnedMeshComponent* Target);
    void ResetSeats(USkeletalMeshComponent* Host);
}
