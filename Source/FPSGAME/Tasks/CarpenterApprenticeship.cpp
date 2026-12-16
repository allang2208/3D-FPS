#include "CarpenterApprenticeship.h"
#include "ApprenticeMaterials.h"
#include "TaskTrackingSubsystem.h"
#include "../Building/WoodworkingSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

namespace CarpenterApprenticeship
{
static const FString OriginalReceipt = TEXT("village.carpenter.lesson.materials.v1");
static const FString SuppliesReceipt = TEXT("village.carpenter.lesson.materials.v2");

static bool IsLessonWeapon(const FColdSteelWoodworkingJob& Job)
{
    return !Job.Id.IsEmpty() && Job.Recipe == TargetRecipe && Job.Item.Definition == TEXT("ue_apprentice_staff");
}

static EStage WorkpieceStage(const FColdSteelProfile& Profile)
{
    const auto& Job = Profile.WoodworkingJob;
    if (!IsLessonWeapon(Job) || Profile.CampfireWorldReceipts.Contains(ApprenticeMaterials::PriorWorkpieceKey(Job.Id))) return EStage::Materials;
    if (!Job.bFinished) return EStage::Working;
    return Job.bPassed ? EStage::Finish : EStage::Materials;
}

EStage Stage(const FColdSteelProfile& Profile)
{
    const uint8 Value = Profile.CarpenterApprenticeshipStage;
    const EStage Saved = Value <= uint8(EStage::Complete) ? EStage(Value) : EStage::NotStarted;
    const bool bReceivedSupplies = Profile.CampfireWorldReceipts.Contains(SuppliesReceipt)
        || Profile.CampfireWorldReceipts.Contains(OriginalReceipt);
    if (Saved == EStage::NotStarted && bReceivedSupplies)
        return WorkpieceStage(Profile);
    // Old active saves could track a different recipe, or treat a discard as progress.
    if (Saved != EStage::NotStarted && Saved != EStage::Complete && !bReceivedSupplies)
        return WorkpieceStage(Profile);
    return Saved;
}

int32 LessonStep(const FColdSteelProfile& Profile)
{
    const EStage Saved=Stage(Profile);
    if(Saved==EStage::NotStarted)return 0;
    if(Saved==EStage::Materials&&!Profile.DesignFolioEntries.Contains(StaffPlan))return 1;
    return int32(Saved)+1;
}

bool GuideActive(const UColdSteelStatusModel* Model)
{
    if(!Model||!Model->GetWorld())return false;
    const auto& Profile=Model->ProfileView();
    const EStage Saved=Stage(Profile);
    if(Saved==EStage::NotStarted||Saved==EStage::Complete)return false;
    auto* Tracking=Model->GetWorld()->GetSubsystem<UTaskTrackingSubsystem>();
    return Tracking&&Tracking->SelectedTask()==TaskId;
}

bool HighlightScroll(const UColdSteelStatusModel* Model)
{
    return GuideActive(Model)&&LessonStep(Model->ProfileView())==1;
}

bool Reset(FColdSteelProfile& Profile)
{
    if (Stage(Profile) == EStage::NotStarted) return false;
    const auto& Job = Profile.WoodworkingJob;
    if (IsLessonWeapon(Job))
        Profile.CampfireWorldReceipts.Add(ApprenticeMaterials::PriorWorkpieceKey(Job.Id), Profile.CampfireInventoryRevision);
    Profile.CarpenterApprenticeshipStage = uint8(EStage::NotStarted);
    Profile.CampfireWorldReceipts.Remove(SuppliesReceipt);
    Profile.CampfireWorldReceipts.Remove(OriginalReceipt);
    return true;
}

bool IsTopUp(const FColdSteelProfile& Profile)
{
    return Profile.CampfireWorldReceipts.Contains(OriginalReceipt)
        && !Profile.CampfireWorldReceipts.Contains(SuppliesReceipt)
        && Stage(Profile)==EStage::Materials && !IsLessonWeapon(Profile.WoodworkingJob);
}

bool NeedsSupplies(const FColdSteelProfile& Profile)
{
    if(Profile.CampfireWorldReceipts.Contains(SuppliesReceipt)||Stage(Profile)==EStage::Complete)return false;
    if(Profile.CampfireWorldReceipts.Contains(OriginalReceipt))return IsTopUp(Profile);
    return Stage(Profile)==EStage::NotStarted||Stage(Profile)==EStage::Materials;
}

void WorkpieceUpdated(FColdSteelProfile& Profile)
{
    const EStage Current = Stage(Profile);
    if (Current != EStage::NotStarted && Current != EStage::Complete)
        Profile.CarpenterApprenticeshipStage = uint8(WorkpieceStage(Profile));
}

void WorkpieceRemoved(FColdSteelProfile& Profile, bool bClaimed)
{
    const EStage Current = Stage(Profile);
    const bool Earned = bClaimed && WorkpieceStage(Profile) == EStage::Finish;
    Profile.CampfireWorldReceipts.Remove(ApprenticeMaterials::PriorWorkpieceKey(Profile.WoodworkingJob.Id));
    if (Current == EStage::NotStarted || Current == EStage::Complete) return;
    Profile.CarpenterApprenticeshipStage = uint8(Earned ? EStage::Complete : EStage::Materials);
}

void NormalizeImportedProfile(FColdSteelProfile& Profile)
{
    Profile.CarpenterApprenticeshipStage = uint8(Stage(Profile));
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
    if (!NeedsSupplies(Current))
    {
        if(Stage(Current)!=EStage::NotStarted&&ApprenticeMaterials::OffersFolio(*Model))
            return ApprenticeMaterials::GrantFolioOnly(*Model,HostSlot,Message);
        Message = Stage(Current) == EStage::Complete ? TEXT("木工修炼已完成。") :
            LessonStep(Current)==1 ? TEXT("请打开背包，右键使用「制作图纸·学徒长杖」。") :
            TEXT("教学材料已经领过。请在一楼木工台完成加工并领取学徒长杖。");
        return true;
    }
    const auto* Workstation = Model->GetWorld()->GetGameInstance()->GetSubsystem<UWoodworkingSystem>();
    TArray<FColdSteelCraftingInput> Inputs;
    if (!Workstation || !Workstation->RecipeInputs(TargetRecipe, TEXT("wood_core_plain"), Inputs))
    {
        Message = TEXT("学徒长杖的教学配方暂未就绪，请稍后再来。");
        return false;
    }
    Model->SyncRuntime();
    auto Next = Model->Snapshot();
    if(IsTopUp(Next))
    {
        // v1 already issued two wood and one plain core. Only pay the difference once.
        Inputs.RemoveAll([](const auto& Input){return Input.Item!=TEXT("wood");});
        for(auto& Input:Inputs)Input.Count-=2;
    }
    const bool NeedsPlan=!Next.DesignFolioEntries.Contains(StaffPlan);
    const bool HasScroll=Next.Items.ContainsByPredicate([](const FColdSteelItem& I)
    {
        return I.Definition==StaffPlan && I.Count>0 && !I.bIncineratorAmmo;
    });
    // Give a real scroll in the same transaction. Only EquipmentPlans::Use can learn it.
    if(NeedsPlan&&!HasScroll)Inputs.Add({StaffPlan,1});
    Next.CarpenterApprenticeshipStage = uint8(WorkpieceStage(Next));
    if (!ApprenticeMaterials::Grant(*Model, MoveTemp(Next), HostSlot, SuppliesReceipt, Inputs, Message)) return false;
    Message += NeedsPlan ? TEXT("请打开背包，右键使用「制作图纸·学徒长杖」。") :
        TEXT("已学会配方，去工坊一楼的木工台开始加工。");
    return true;
}
}

void AColdSteelPlayerState::ClientCarpenterLesson_Implementation(FGuid ProfileId, uint8 StageValue)
{
    const auto* PC = Cast<APlayerController>(GetOwner());
    if (GetNetMode() != NM_Client || !PC || !PC->IsLocalController() || PC->PlayerState != this) return;
    auto* Model = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Model || Model->GetWorld() != GetWorld() || !ProfileId.IsValid() || Model->Current.NetworkProfileId != ProfileId
        || StageValue > uint8(CarpenterApprenticeship::EStage::Complete) || Model->Current.CarpenterApprenticeshipStage == StageValue) return;
    Model->Current.CarpenterApprenticeshipStage = StageValue;
    Model->bTrainingDirty = true;
    Model->NotifyChanged();
}
