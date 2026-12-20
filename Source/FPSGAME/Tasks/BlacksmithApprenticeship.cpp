#include "BlacksmithApprenticeship.h"
#include "../WorldGeneration/ForestVillageMap.h"
#include "ApprenticeMaterials.h"
#include "TaskTrackingSubsystem.h"
#include "../Items/EquipmentPlans.h"
#include "../Building/ForgingSystem.h"
#include "../Building/SmeltingSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

namespace BlacksmithApprenticeship
{
static const FString LegacyReceipt = TEXT("village.blacksmith.lesson.materials.v1");
static const FString ForgeSuppliesReceipt = TEXT("village.blacksmith.lesson.materials.v2");
static const FString SuppliesReceipt = TEXT("village.blacksmith.lesson.smelting.v3");
static const FString PlanReceipt = TEXT("village.blacksmith.lesson.steel-plan.v1");

static const FString PickReceipt = TEXT("village.blacksmith.lesson.pickaxe.v4");

bool IsMining(EStage Value)
{
    return Value >= EStage::Mining && Value < EStage::ReturnOre;
}

int32 OreCollected(EStage Value)
{
    if (Value == EStage::NotStarted) return 0;
    return IsMining(Value) ? int32(Value)-int32(EStage::Mining) : RequiredOre;
}

bool InsertPickup(FColdSteelProfile& Profile,FColdSteelItem Item)
{
    const bool Fresh = Item.bFreshMinedIron && Item.Definition == TEXT("iron_ore");
    const int64 Quantity = Item.Count;
    Item.bFreshMinedIron = false;
    if (!ColdSteelInventory::Insert(Profile.Items, Item)) return false;
    const auto Current = EStage(Profile.BlacksmithApprenticeshipStage);
    if (Fresh && IsMining(Current))
    {
        const int32 Added = int32(FMath::Clamp<int64>(Quantity, 0, RequiredOre-OreCollected(Current)));
        Profile.BlacksmithApprenticeshipStage += uint8(Added);
    }
    return true;
}

static bool HasScroll(const FColdSteelProfile& Profile)
{
    return Profile.Items.ContainsByPredicate([](const FColdSteelItem& I)
    {return I.Definition==EquipmentPlans::Steel&&I.Count>0&&!I.bIncineratorAmmo;});
}

int32 LessonStep(const FColdSteelProfile& Profile)
{
    const EStage Value=Stage(Profile);
    if (Value == EStage::NotStarted || IsMining(Value) || Value == EStage::ReturnOre) return 0;
    const bool Smelting=Value>=EStage::Smelting&&Value<=EStage::TwoIngots;
    if((Smelting||Value==EStage::Materials)&&!Profile.DesignFolioEntries.Contains(EquipmentPlans::Steel))return 1;
    return Smelting?2:int32(Value)+2;
}

bool GuideActive(const UColdSteelStatusModel* Model)
{
    if(!Model||!Model->GetWorld())return false;
    const auto Current=Stage(Model->ProfileView());
    if(Current==EStage::NotStarted||Current==EStage::Complete)return false;
    auto* Tracking=Model->GetWorld()->GetSubsystem<UTaskTrackingSubsystem>();
    return Tracking&&Tracking->SelectedTask()==TaskId;
}

bool HighlightScroll(const UColdSteelStatusModel* Model)
{
    return GuideActive(Model)&&LessonStep(Model->ProfileView())==1;
}

int32 IngotsCollected(EStage Value)
{
    if (Value == EStage::NotStarted || Value >= EStage::Mining) return 0;
    return Value >= EStage::Smelting ? int32(Value) - int32(EStage::Smelting) : RequiredIngots;
}


static bool IsLessonWeapon(const FColdSteelForgeJob& Job)
{
    return !Job.Id.IsEmpty() && Job.Recipe == TargetRecipe && Job.Item.Definition == TEXT("ue_forged_steel_greatsword");
}

static EStage WorkpieceStage(const FColdSteelProfile& Profile)
{
    const auto& Job = Profile.ForgeJob;
    if (!IsLessonWeapon(Job) || Profile.CampfireWorldReceipts.Contains(ApprenticeMaterials::PriorWorkpieceKey(Job.Id))) return EStage::Materials;
    if (!Job.bFinished) return EStage::Hammering;
    return (Job.bHammeredBlank || Job.Hits > 0) ? EStage::Finish : EStage::Materials;
}

EStage Stage(const FColdSteelProfile& Profile)
{
    const uint8 Value = Profile.BlacksmithApprenticeshipStage;
    const EStage Saved = Value <= uint8(EStage::ReturnOre) ? EStage(Value) : EStage::NotStarted;
    // Legacy mining/pickaxe stages removed: migrate cleanly to NotStarted (or Smelting if supplies already granted).
    if (IsMining(Saved) || Saved == EStage::ReturnOre)
    {
        if (Profile.CampfireWorldReceipts.Contains(SuppliesReceipt))
        {
            const auto Workpiece = WorkpieceStage(Profile);
            return Workpiece == EStage::Materials ? EStage::Smelting : Workpiece;
        }
        return EStage::NotStarted;
    }
    if (Saved == EStage::NotStarted && Profile.CampfireWorldReceipts.Contains(SuppliesReceipt))
    {
        const auto Workpiece = WorkpieceStage(Profile);
        return Workpiece == EStage::Materials ? EStage::Smelting : Workpiece;
    }
    if (Saved == EStage::Complete || Saved >= EStage::Smelting || Profile.CampfireWorldReceipts.Contains(SuppliesReceipt))
        return Saved;
    if (Saved == EStage::NotStarted && !Profile.CampfireWorldReceipts.Contains(ForgeSuppliesReceipt)
        && !Profile.CampfireWorldReceipts.Contains(LegacyReceipt)) return Saved;
    // Honour an existing paid lesson blade. Older apprentices who have not opened a forge learn smelting first.
    const auto Existing = WorkpieceStage(Profile);
    return Existing == EStage::Materials ? EStage::Smelting : Existing;
}

bool Reset(FColdSteelProfile& Profile)
{
    if (Stage(Profile) == EStage::NotStarted) return false;
    const auto& Job = Profile.ForgeJob;
    if (IsLessonWeapon(Job))
        Profile.CampfireWorldReceipts.Add(ApprenticeMaterials::PriorWorkpieceKey(Job.Id), Profile.CampfireInventoryRevision);
    Profile.BlacksmithApprenticeshipStage = uint8(EStage::NotStarted);
    Profile.CampfireWorldReceipts.Remove(PickReceipt);
    Profile.CampfireWorldReceipts.Remove(PlanReceipt);
    Profile.CampfireWorldReceipts.Remove(SuppliesReceipt);
    Profile.CampfireWorldReceipts.Remove(ForgeSuppliesReceipt);
    Profile.CampfireWorldReceipts.Remove(LegacyReceipt);
    return true;
}

bool NeedsPlanOnly(const FColdSteelProfile& Profile)
{
    return Profile.CampfireWorldReceipts.Contains(SuppliesReceipt)
        && !Profile.CampfireWorldReceipts.Contains(PlanReceipt)
        && LessonStep(Profile)==1 && !HasScroll(Profile);
}

bool NeedsSupplies(const FColdSteelProfile& Profile)
{
    const EStage Current = Stage(Profile);
    if (Current == EStage::NotStarted) return true;
    if (NeedsPlanOnly(Profile)) return true;
    return Current >= EStage::Smelting && Current <= EStage::TwoIngots && !Profile.CampfireWorldReceipts.Contains(SuppliesReceipt);
}

void CollectIngots(FColdSteelProfile& Profile, int64 Count)
{
    const EStage Current = Stage(Profile);
    if (Current < EStage::Smelting || Current > EStage::TwoIngots || Count <= 0 || !Profile.CampfireWorldReceipts.Contains(SuppliesReceipt)) return;
    const int32 Total = IngotsCollected(Current) + int32(FMath::Min<int64>(Count, RequiredIngots));
    if (Total >= RequiredIngots && IsLessonWeapon(Profile.ForgeJob))
        Profile.CampfireWorldReceipts.Add(ApprenticeMaterials::PriorWorkpieceKey(Profile.ForgeJob.Id), Profile.CampfireInventoryRevision);
    Profile.BlacksmithApprenticeshipStage = uint8(Total >= RequiredIngots ? EStage::Materials : EStage(int32(EStage::Smelting) + Total));
}

void WorkpieceUpdated(FColdSteelProfile& Profile)
{
    const EStage Current = Stage(Profile);
    if (Current >= EStage::Materials && Current <= EStage::Finish)
        Profile.BlacksmithApprenticeshipStage = uint8(WorkpieceStage(Profile));
}

void WorkpieceRemoved(FColdSteelProfile& Profile, bool bClaimed)
{
    const EStage Current = Stage(Profile);
    const bool Earned = bClaimed && WorkpieceStage(Profile) == EStage::Finish;
    Profile.CampfireWorldReceipts.Remove(ApprenticeMaterials::PriorWorkpieceKey(Profile.ForgeJob.Id));
    if (Current < EStage::Materials || Current > EStage::Finish) return;
    Profile.BlacksmithApprenticeshipStage = uint8(Earned ? EStage::Complete : EStage::Materials);
}

void NormalizeImportedProfile(FColdSteelProfile& Profile)
{
    Profile.BlacksmithApprenticeshipStage = uint8(Stage(Profile));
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
        Message = Stage(Current)==EStage::Complete ? TEXT("打铁修炼已完成。") :
            LessonStep(Current)==1 ? TEXT("请在背包中右键使用「制作图纸·锻钢双手剑」。") :
            TEXT("教学材料已领取。打开任务栏可查看当前步骤。");
        return true;
    }
    Model->SyncRuntime();
    auto Next = Model->Snapshot();
    if(NeedsPlanOnly(Next))
    {
        // Pre-scroll saves keep their ingot count, materials and current workpiece.
        const TArray<FColdSteelCraftingInput> Missing={{EquipmentPlans::Steel,1}};
        if(!ApprenticeMaterials::Grant(*Model,MoveTemp(Next),HostSlot,PlanReceipt,Missing,Message))return false;
        Message+=TEXT("打开背包，右键使用图纸学习配方。原有冶炼进度已保留。");
        return true;
    }
    const auto* Workstation = Model->GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelForgingSystem>();
    TArray<FColdSteelCraftingInput> Inputs;
    if (!Workstation || !Workstation->InputsFor(TargetRecipe, TEXT("ironIngot"), Inputs))
    {
        Message = TEXT("锻钢双手剑的教学配方暂未就绪，请稍后再来。");
        return false;
    }
    // Grant smelting & forging training kit directly (no pickaxe gift or iron ore mining step).
    const bool HadKit = Next.CampfireWorldReceipts.Contains(ForgeSuppliesReceipt) || Next.CampfireWorldReceipts.Contains(LegacyReceipt);
    // A v1/v2 kit already supplied one blank. Issue only the increase to those apprentices.
    if(HadKit)for(auto& Input:Inputs)
        if(Input.Item==TEXT("search_forging_alloy_blank"))--Input.Count;
    Inputs.RemoveAll([](const FColdSteelCraftingInput& Input) {
        return Input.Item == TEXT("ironIngot") || Input.Count<=0;
    });
    const auto* Smelt = Model->GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelSmeltingSystem>();
    const FColdSteelSmeltingRecipe* IronSmelt = Smelt ? Smelt->Find(TEXT("smelt_iron")) : nullptr;
    const int64 OrePerIngot = IronSmelt ? FMath::Max<int64>(1, IronSmelt->InputCount) : 2;
    Inputs.Add({TEXT("iron_ore"), RequiredIngots * OrePerIngot});
    Inputs.Add({TEXT("wood"), 1});
    const bool Learned=Next.DesignFolioEntries.Contains(EquipmentPlans::Steel);
    if(!Learned&&!HasScroll(Next))Inputs.Add({EquipmentPlans::Steel,1});
    // Commit the scroll and supply receipts with the same inventory transaction.
    Next.CampfireWorldReceipts.Add(PlanReceipt,Next.CampfireInventoryRevision+1);
    Next.BlacksmithApprenticeshipStage = uint8(EStage::Smelting);
    if (!ApprenticeMaterials::Grant(*Model, MoveTemp(Next), HostSlot, SuppliesReceipt, Inputs, Message)) return false;
    Message+=Learned?TEXT("你已学会配方，去铁匠铺西侧的高炉冶炼铁锭。"):
        TEXT("请打开背包，右键使用「制作图纸·锻钢双手剑」。");
    return true;
}
}

void AColdSteelPlayerState::ClientBlacksmithLesson_Implementation(FGuid ProfileId,uint8 StageValue)
{
    const auto* PC=Cast<APlayerController>(GetOwner());
    if(GetNetMode()!=NM_Client||!PC||!PC->IsLocalController()||PC->PlayerState!=this)return;
    auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Model||Model->GetWorld()!=GetWorld()||!ProfileId.IsValid()||Model->Current.NetworkProfileId!=ProfileId
        ||StageValue>uint8(BlacksmithApprenticeship::EStage::ReturnOre)||Model->Current.BlacksmithApprenticeshipStage==StageValue)return;
    Model->Current.BlacksmithApprenticeshipStage=StageValue;
    Model->bTrainingDirty=true;
    Model->NotifyChanged();
}
