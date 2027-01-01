#include "GunsmithApprenticeship.h"
#include "ApprenticeMaterials.h"
#include "TaskTrackingSubsystem.h"
#include "../Building/GunAssemblyCalibration.h"
#include "../Building/GunAssemblySystem.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

namespace GunsmithApprenticeship
{
static const FString SuppliesReceipt = TEXT("village.gunsmith.lesson.materials.v1");
static const FString AmmoRewardReceipt = TEXT("village.gunsmith.lesson.ammo.v1");

static bool IsLessonWeapon(const FColdSteelGunAssemblyJob& Job)
{
    return !Job.Id.IsEmpty() && Job.Recipe == TargetRecipe && Job.Item.Definition == TargetWeapon;
}

static bool IsPriorWorkpiece(const FColdSteelProfile& Profile, const FString& JobId)
{
    return !JobId.IsEmpty() && Profile.CampfireWorldReceipts.Contains(ApprenticeMaterials::PriorWorkpieceKey(JobId));
}

static int32 CountInstalledParts(const FColdSteelGunAssemblyJob& Job)
{
    int32 Count = 0;
    const int32 Total = FMath::Clamp(Job.PartCount, 0, 30);
    for (int32 Index = 0; Index < Total; ++Index)
    {
        if ((Job.InstalledMask & (1 << Index)) != 0) ++Count;
    }
    return Count;
}

static EStage WorkpieceStage(const FColdSteelProfile& Profile)
{
    const auto& Job = Profile.GunAssemblyJob;
    if (!IsLessonWeapon(Job) || IsPriorWorkpiece(Profile, Job.Id)) return EStage::Materials;
    if (Job.bFinished) return EStage::Finish;
    if (Job.PartCount > 0 && CountInstalledParts(Job) >= Job.PartCount) return EStage::Calibrating;
    return EStage::Assembling;
}

static int32 Owned45AcpVariantCount(const FColdSteelProfile& Profile)
{
    static const TCHAR* const Variants[] = { TEXT("ammo_45acp"), TEXT("ammo_45acp_p"), TEXT("ammo_45acp_ap") };
    int32 Count = 0;
    for (const TCHAR* Id : Variants)
    {
        if (Profile.CarriedAmmo(Id) > 0) ++Count;
    }
    return Count;
}

EStage Stage(const FColdSteelProfile& Profile)
{
    const uint8 Value = Profile.GunsmithApprenticeshipStage;
    const EStage Saved = Value <= uint8(EStage::AmmoWheel) ? EStage(Value) : EStage::NotStarted;
    if (Saved == EStage::Complete || Saved == EStage::AmmoWheel) return Saved;
    const bool bReceivedSupplies = Profile.CampfireWorldReceipts.Contains(SuppliesReceipt);
    if (Saved == EStage::NotStarted && bReceivedSupplies)
        return WorkpieceStage(Profile);
    if (Saved != EStage::NotStarted && !bReceivedSupplies)
        return WorkpieceStage(Profile);
    return Saved;
}

int32 LessonStep(const FColdSteelProfile& Profile)
{
    const EStage Saved = Stage(Profile);
    switch (Saved)
    {
    case EStage::NotStarted:  return 0;
    case EStage::Materials:   return Profile.DesignFolioEntries.Contains(M1911Plan) ? 2 : 1;
    case EStage::Assembling:  return 3;
    case EStage::Calibrating: return 4;
    case EStage::Finish:      return 5;
    case EStage::AmmoWheel:   return 6;
    case EStage::Complete:    return 7;
    default:                  return 0;
    }
}

int32 InstalledParts(const FColdSteelProfile& Profile)
{
    const EStage Saved = Stage(Profile);
    if (Saved == EStage::Calibrating || Saved == EStage::Finish || Saved == EStage::AmmoWheel || Saved == EStage::Complete)
        return RequiredParts(Profile);
    const auto& Job = Profile.GunAssemblyJob;
    if (!IsLessonWeapon(Job) || IsPriorWorkpiece(Profile, Job.Id)) return 0;
    return CountInstalledParts(Job);
}

int32 RequiredParts(const FColdSteelProfile& Profile)
{
    const auto& Job = Profile.GunAssemblyJob;
    if (IsLessonWeapon(Job) && Job.PartCount > 0) return Job.PartCount;
    return 5;
}

int32 CompletedCalibrationRounds(const FColdSteelProfile& Profile)
{
    const EStage Saved = Stage(Profile);
    if (Saved == EStage::Finish || Saved == EStage::AmmoWheel || Saved == EStage::Complete)
        return GunAssemblyCalibration::RoundCount;
    const auto& Job = Profile.GunAssemblyJob;
    if (!IsLessonWeapon(Job) || IsPriorWorkpiece(Profile, Job.Id)) return 0;
    if (Job.bFinished) return GunAssemblyCalibration::RoundCount;
    if (Job.CalibrationVersion >= GunAssemblyCalibration::FirstRoundsVersion)
    {
        int32 Done = 0;
        for (int32 Index = 0; Index < GunAssemblyCalibration::RoundCount; ++Index)
        {
            const float RoundEnd = GunAssemblyCalibration::RoundStart(Index, Job.CalibrationVersion)
                + GunAssemblyCalibration::Preparation(Index, Job.CalibrationVersion)
                + GunAssemblyCalibration::FollowSeconds;
            if (Job.CalibrationTime + 0.01f >= RoundEnd) ++Done;
        }
        return Done;
    }
    const float Ratio = Job.CalibrationSeconds / FMath::Max(0.01f, Job.CalibrationDuration);
    return FMath::Clamp(FMath::FloorToInt(Ratio * GunAssemblyCalibration::RoundCount), 0, GunAssemblyCalibration::RoundCount);
}

bool HasEquippedM1911(const FColdSteelProfile& Profile)
{
    return Profile.Items.ContainsByPredicate([](const FColdSteelItem& Item)
    {
        return Item.Place == 1 && Item.Definition == TargetWeapon;
    });
}

bool IsHoldingM1911(const UColdSteelStatusModel* Model)
{
    if (!Model) return false;
    const auto& Profile = Model->ProfileView();
    const int32 ActiveSlot = Profile.ActiveWeaponSlot == 9 ? 9 : 6;
    const int32 OffSlot = ActiveSlot == 6 ? 8 : 11;
    for (const auto& Item : Profile.Items)
    {
        if (Item.Place == 1 && (Item.Cell == ActiveSlot || Item.Cell == OffSlot) && Item.Definition == TargetWeapon)
            return true;
    }
    return false;
}

bool GuideActive(const UColdSteelStatusModel* Model)
{
    if (!Model || !Model->GetWorld()) return false;
    const auto& Profile = Model->ProfileView();
    const EStage Saved = Stage(Profile);
    if (Saved == EStage::NotStarted || Saved == EStage::Complete) return false;
    auto* Tracking = Model->GetWorld()->GetSubsystem<UTaskTrackingSubsystem>();
    return Tracking && Tracking->SelectedTask() == TaskId;
}

bool HighlightScroll(const UColdSteelStatusModel* Model)
{
    return GuideActive(Model) && LessonStep(Model->ProfileView()) == 1;
}

bool IsAmmoWheelStep(const UColdSteelStatusModel* Model)
{
    return GuideActive(Model) && Stage(Model->ProfileView()) == EStage::AmmoWheel;
}

bool HighlightEquipM1911(const UColdSteelStatusModel* Model)
{
    if (!IsAmmoWheelStep(Model)) return false;
    const auto& Profile = Model->ProfileView();
    if (HasEquippedM1911(Profile)) return false;
    return Profile.Items.ContainsByPredicate([](const FColdSteelItem& Item)
    {
        return (Item.Place == 0 || Item.Place == ColdSteelInventory::ColdSteelCompartment::Place)
            && Item.Definition == TargetWeapon;
    });
}

bool Reset(FColdSteelProfile& Profile)
{
    if (Stage(Profile) == EStage::NotStarted) return false;
    const auto& Job = Profile.GunAssemblyJob;
    if (IsLessonWeapon(Job))
        Profile.CampfireWorldReceipts.Add(ApprenticeMaterials::PriorWorkpieceKey(Job.Id), Profile.CampfireInventoryRevision);
    Profile.GunsmithApprenticeshipStage = uint8(EStage::NotStarted);
    Profile.CampfireWorldReceipts.Remove(SuppliesReceipt);
    Profile.CampfireWorldReceipts.Remove(AmmoRewardReceipt);
    return true;
}

bool NeedsTrialAmmoTopUp(const FColdSteelProfile& Profile)
{
    if (Stage(Profile) != EStage::AmmoWheel) return false;
    return Owned45AcpVariantCount(Profile) < 2;
}

bool NeedsSupplies(const FColdSteelProfile& Profile)
{
    const EStage Current = Stage(Profile);
    if (Current == EStage::Complete) return false;
    if (Current == EStage::AmmoWheel) return NeedsTrialAmmoTopUp(Profile);
    if (Profile.CampfireWorldReceipts.Contains(SuppliesReceipt)) return false;
    return Current == EStage::NotStarted || Current == EStage::Materials;
}

void WorkpieceUpdated(FColdSteelProfile& Profile)
{
    const EStage Current = Stage(Profile);
    if (Current != EStage::NotStarted && Current != EStage::Complete && Current != EStage::AmmoWheel)
        Profile.GunsmithApprenticeshipStage = uint8(WorkpieceStage(Profile));
}

bool WorkpieceRemoved(FColdSteelProfile& Profile, bool bClaimed, const UColdSteelStatusModel* Model, bool* bOutGrantedAmmo)
{
    if (bOutGrantedAmmo) *bOutGrantedAmmo = false;
    const EStage Current = Stage(Profile);
    const bool Earned = bClaimed && WorkpieceStage(Profile) == EStage::Finish;
    Profile.CampfireWorldReceipts.Remove(ApprenticeMaterials::PriorWorkpieceKey(Profile.GunAssemblyJob.Id));
    if (Current == EStage::NotStarted || Current == EStage::Complete || Current == EStage::AmmoWheel) return true;
    if (Earned && Model && !Profile.CampfireWorldReceipts.Contains(AmmoRewardReceipt))
    {
        if (!Model->AddAmmoToState(Profile, AmmoRewardId, AmmoRewardCount) ||
            !Model->AddAmmoToState(Profile, AmmoRewardAltId, AmmoRewardAltCount)) return false;
        Profile.CampfireWorldReceipts.Add(AmmoRewardReceipt, Profile.CampfireInventoryRevision);
        if (bOutGrantedAmmo) *bOutGrantedAmmo = true;
    }
    Profile.GunsmithApprenticeshipStage = uint8(Earned ? EStage::AmmoWheel : EStage::Materials);
    return true;
}

bool AmmoSwitched(FColdSteelProfile& Profile, const FString& WeaponDefinition)
{
    if (Stage(Profile) != EStage::AmmoWheel || WeaponDefinition != TargetWeapon) return false;
    Profile.GunsmithApprenticeshipStage = uint8(EStage::Complete);
    return true;
}

void NormalizeImportedProfile(FColdSteelProfile& Profile)
{
    Profile.GunsmithApprenticeshipStage = uint8(Stage(Profile));
    WorkpieceUpdated(Profile);
}

bool Accept(UColdSteelStatusModel* Model, const FString& HostSlot, FString& Message)
{
    const auto* Pawn = Model ? Model->RuntimePawn() : nullptr;
    if (!Pawn || !Pawn->HasAuthority() || !Model->GetWorld() || Model->GetWorld()->GetNetMode() == NM_Client)
    {
        Message = TEXT("角色档案正在同步，请稍后再试。");
        return false;
    }
    const auto& Current = Model->ProfileView();
    if (NeedsTrialAmmoTopUp(Current))
    {
        Model->SyncRuntime();
        auto Next = Model->Snapshot();
        const bool bNeedFmj = Next.CarriedAmmo(AmmoRewardId) <= 0;
        const bool bNeedPlusP = Next.CarriedAmmo(AmmoRewardAltId) <= 0;
        if ((bNeedFmj && !Model->AddAmmoToState(Next, AmmoRewardId, 14)) ||
            (bNeedPlusP && !Model->AddAmmoToState(Next, AmmoRewardAltId, AmmoRewardAltCount)))
        { Message=TEXT("背包放不下试手弹药，请先腾出横向空位");return false; }
        const bool bAdded=bNeedFmj||bNeedPlusP;
        if (!bAdded || !Model->CommitCampfireState(MoveTemp(Next), TEXT("GunsmithTrialAmmo"), HostSlot))
        {
            Message = Model->ResultMessage().IsEmpty() ? TEXT("补领试手弹药失败，请稍后再试。") : Model->ResultMessage();
            return false;
        }
        Message = TEXT("已补发 .45 ACP 试手弹药并直接存入背包（每堆 999 发，横放占两格）。装备并切出 M1911 后，长按 R 弹出弹药轮盘切换弹种即可出师。");
        return true;
    }
    if (!NeedsSupplies(Current))
    {
        if (Stage(Current) != EStage::NotStarted && ApprenticeMaterials::OffersFolio(*Model))
            return ApprenticeMaterials::GrantFolioOnly(*Model, HostSlot, Message);
        Message = Stage(Current) == EStage::Complete ? TEXT("枪械组装教学已完成。") :
            Stage(Current) == EStage::AmmoWheel ? TEXT("赠弹已存入背包（每堆 999 发，横放占两格）。装备并切出 M1911 后，长按 R 弹出弹药轮盘切换弹种即可出师。") :
            LessonStep(Current) == 1 ? TEXT("请打开背包，右键使用「制作图纸·M1911」。") :
            TEXT("教学材料已经领过。请在枪械工作台完成 M1911 的装配、校准并领取成品。");
        return true;
    }
    const auto* Workstation = Model->GetWorld()->GetGameInstance()->GetSubsystem<UGunAssemblySystem>();
    TArray<FColdSteelCraftingInput> Inputs;
    if (!Workstation || !Workstation->RecipeInputs(TargetRecipe, DefaultMetal, Inputs))
    {
        Message = TEXT("M1911 的教学配方暂未就绪，请稍后再来。");
        return false;
    }
    Model->SyncRuntime();
    auto Next = Model->Snapshot();
    const bool NeedsPlan = !Next.DesignFolioEntries.Contains(M1911Plan);
    const bool HasScroll = Next.Items.ContainsByPredicate([](const FColdSteelItem& I)
    {
        return I.Definition == M1911Plan && I.Count > 0 && !I.bIncineratorAmmo;
    });
    if (NeedsPlan && !HasScroll) Inputs.Add({M1911Plan, 1});
    Next.GunsmithApprenticeshipStage = uint8(WorkpieceStage(Next));
    if (!ApprenticeMaterials::Grant(*Model, MoveTemp(Next), HostSlot, SuppliesReceipt, Inputs, Message)) return false;
    Message += NeedsPlan ? TEXT("请打开背包，右键使用「制作图纸·M1911」。") :
        TEXT("已学会配方，到枪店一楼的枪械工作台开始组装 M1911。");
    return true;
}
}

void AColdSteelPlayerState::ClientGunsmithLesson_Implementation(FGuid ProfileId, uint8 StageValue)
{
    const auto* PC = Cast<APlayerController>(GetOwner());
    if (GetNetMode() != NM_Client || !PC || !PC->IsLocalController() || PC->PlayerState != this) return;
    auto* Model = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Model || Model->GetWorld() != GetWorld() || !ProfileId.IsValid() || Model->Current.NetworkProfileId != ProfileId
        || StageValue > uint8(GunsmithApprenticeship::EStage::AmmoWheel) || Model->Current.GunsmithApprenticeshipStage == StageValue) return;
    const uint8 PrevStage = Model->Current.GunsmithApprenticeshipStage;
    Model->Current.GunsmithApprenticeshipStage = StageValue;
    Model->bTrainingDirty = true;
    Model->NotifyChanged();
    const FString Icon = ColdSteelInventory::Text(Model->CreateItem(GunsmithApprenticeship::TargetWeapon), TEXT("ue_icon"));
    if (PrevStage != uint8(GunsmithApprenticeship::EStage::NotStarted)
        && PrevStage != uint8(GunsmithApprenticeship::EStage::AmmoWheel)
        && StageValue == uint8(GunsmithApprenticeship::EStage::AmmoWheel))
    {
        Model->PostBannerNotice(
            TEXT("M1911 已入包 · 赠弹存入背包"),
            TEXT("获赠 .45 ACP FMJ × 40 与 +P × 14（背包分堆存放）· 装备后长按 [R] 体验弹药轮盘"),
            Icon, 5.2f, EColdSteelNoticeTone::Success);
    }
    else if (PrevStage != uint8(GunsmithApprenticeship::EStage::NotStarted)
        && PrevStage != uint8(GunsmithApprenticeship::EStage::Complete)
        && StageValue == uint8(GunsmithApprenticeship::EStage::Complete))
    {
        Model->PostBannerNotice(
            TEXT("出师 · 枪械组装"),
            TEXT("已掌握 M1911 组装、背包备弹与长按 [R] 弹药轮盘切换！"),
            Icon, 5.2f, EColdSteelNoticeTone::Success);
    }
}
