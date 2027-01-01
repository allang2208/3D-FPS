#pragma once

#include "CoreMinimal.h"

struct FColdSteelProfile;
class UColdSteelStatusModel;

namespace GunsmithApprenticeship
{
    // Preserve Complete = 5 so existing graduated saves stay Complete; AmmoWheel = 6 is the pre-completion final step.
    enum class EStage : uint8 { NotStarted = 0, Materials = 1, Assembling = 2, Calibrating = 3, Finish = 4, Complete = 5, AmmoWheel = 6 };
    inline constexpr TCHAR TargetRecipe[] = TEXT("assemble_m1911");
    inline constexpr TCHAR TargetWeapon[] = TEXT("ue_m1911");
    inline constexpr TCHAR M1911Plan[] = TEXT("craft_plan_assemble_m1911");
    inline constexpr TCHAR DefaultMetal[] = TEXT("ironIngot");
    inline constexpr TCHAR AmmoRewardId[] = TEXT("ammo_45acp");
    inline constexpr int64 AmmoRewardCount = 40;
    inline constexpr TCHAR AmmoRewardAltId[] = TEXT("ammo_45acp_p");
    inline constexpr int64 AmmoRewardAltCount = 14;

    inline constexpr TCHAR TaskId[] = TEXT("village.gunsmith.apprenticeship");
    bool Reset(FColdSteelProfile& Profile);
    EStage Stage(const FColdSteelProfile& Profile);
    // Presentation only (0=NotStarted, 1=Learn, 2=Materials, 3=Assembling, 4=Calibrating, 5=Finish, 6=AmmoWheel, 7=Complete).
    int32 LessonStep(const FColdSteelProfile& Profile);
    int32 InstalledParts(const FColdSteelProfile& Profile);
    int32 RequiredParts(const FColdSteelProfile& Profile);
    int32 CompletedCalibrationRounds(const FColdSteelProfile& Profile);
    bool HasEquippedM1911(const FColdSteelProfile& Profile);
    bool IsHoldingM1911(const UColdSteelStatusModel* Model);
    bool GuideActive(const UColdSteelStatusModel* Model);
    bool HighlightScroll(const UColdSteelStatusModel* Model);
    bool HighlightEquipM1911(const UColdSteelStatusModel* Model);
    bool IsAmmoWheelStep(const UColdSteelStatusModel* Model);
    bool NeedsSupplies(const FColdSteelProfile& Profile);
    bool NeedsTrialAmmoTopUp(const FColdSteelProfile& Profile);
    void NormalizeImportedProfile(FColdSteelProfile& Profile);
    bool Accept(UColdSteelStatusModel* Model, const FString& HostSlot, FString& Message);

    // Called on the pending profile before the gun assembly bench or reload authority commits.
    void WorkpieceUpdated(FColdSteelProfile& Profile);
    bool WorkpieceRemoved(FColdSteelProfile& Profile, bool bClaimed, const UColdSteelStatusModel* Model, bool* bOutGrantedAmmo = nullptr);
    bool AmmoSwitched(FColdSteelProfile& Profile, const FString& WeaponDefinition);
}
