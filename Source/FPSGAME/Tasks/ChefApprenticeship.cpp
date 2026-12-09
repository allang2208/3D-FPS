#include "ChefApprenticeship.h"
#include "../Building/CookingSystem.h"
#include "../Building/CraftingSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Items/FoodSpoilage.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

namespace ChefApprenticeship
{
static const FString SuppliesReceipt = TEXT("village.chef.lesson.materials.v1");
static const FString ManualReceipt   = TEXT("village.chef.lesson.manual.v1");

static FString RefillReceiptKey(int32 Index)
{
    return FString::Printf(TEXT("village.chef.lesson.refill.%d"), Index);
}

static bool InsertFreshItem(UColdSteelStatusModel& Model, FColdSteelProfile& Next,
    const FString& Def, int64 Count, const FFoodClockSample& Clock, FString& OutLabel)
{
    if (Count <= 0) return true;
    FColdSteelItem Item = Model.CreateItem(Def, Count);
    if (Item.Data.IsEmpty()) return false;
    if (ColdSteelFood::LifetimeDays(Item) > 0. && Clock.Id.IsValid())
    {
        ColdSteelFood::Stamp(Item, Clock);
    }
    const FString Name = ColdSteelInventory::Text(Item, TEXT("name"));
    if (!ColdSteelInventory::Insert(Next.Items, MoveTemp(Item))) return false;
    OutLabel = FString::Printf(TEXT("%s × %lld"), *Name, Count);
    return true;
}

static void ComputeRemainingDeficit(const UColdSteelStatusModel* Model, EStage CurrentStage,
    TArray<FColdSteelCraftingInput>& OutDeficit)
{
    OutDeficit.Reset();
    if (!Model || !IsActiveQuest(CurrentStage)) return;
    const auto* World = Model->GetWorld();
    const auto* GI = World ? World->GetGameInstance() : nullptr;
    const auto* Cooking = GI ? GI->GetSubsystem<UColdSteelCookingSystem>() : nullptr;
    if (!Cooking) return;

    TMap<FString, int64> Required;
    auto AccumulateRecipe = [&](FName RecipeId)
    {
        if (const auto* R = Cooking->FindRecipe(RecipeId))
        {
            for (const auto& In : R->Inputs)
            {
                if (!In.Item.IsEmpty() && In.Count > 0)
                {
                    Required.FindOrAdd(In.Item) += In.Count;
                }
            }
        }
    };

    if (!HasCompletedStirFry(CurrentStage)) AccumulateRecipe(StirFryRecipe);
    if (!HasCompletedSimmer(CurrentStage))  AccumulateRecipe(SimmerRecipe);

    for (const auto& Pair : Required)
    {
        // Barnaby's lesson takes place inside the town tavern -> count both backpack and main warehouse!
        const int64 OwnedFresh = Cooking->FreshIngredientCount(Model, Pair.Key, /*bIncludeWarehouse=*/true);
        const int64 Missing = Pair.Value - OwnedFresh;
        if (Missing > 0)
        {
            OutDeficit.Add({Pair.Key, Missing});
        }
    }
}

EStage Stage(const FColdSteelProfile& Profile)
{
    const uint8 Raw = Profile.ChefApprenticeshipStage;
    const EStage Saved = Raw <= uint8(EStage::Complete) ? EStage(Raw) : EStage::NotStarted;
    if (Saved == EStage::Complete || Profile.CampfireWorldReceipts.Contains(ManualReceipt))
    {
        return EStage::Complete;
    }
    if (Saved == EStage::NotStarted && Profile.CampfireWorldReceipts.Contains(SuppliesReceipt))
    {
        return EStage::ActiveBoth;
    }
    return Saved;
}

bool HasLearnedCookingSkill(const FColdSteelProfile& Profile)
{
    if (Stage(Profile) != EStage::NotStarted) return true;
    return ColdSteelSkillTree::IsLearned(Profile, TEXT("cooking"));
}

bool HasCompletedStirFry(EStage Value)
{
    return Value == EStage::StirFryDone || Value == EStage::ReadyToClaim || Value == EStage::Complete;
}

bool HasCompletedSimmer(EStage Value)
{
    return Value == EStage::SimmerDone || Value == EStage::ReadyToClaim || Value == EStage::Complete;
}

bool IsActiveQuest(EStage Value)
{
    return Value == EStage::ActiveBoth || Value == EStage::StirFryDone || Value == EStage::SimmerDone;
}

int32 CompletedDishCount(EStage Value)
{
    if (Value == EStage::ReadyToClaim || Value == EStage::Complete) return 2;
    if (Value == EStage::StirFryDone || Value == EStage::SimmerDone) return 1;
    return 0;
}

int32 RemainingRefills(const FColdSteelProfile& Profile)
{
    int32 Used = 0;
    for (int32 I = 1; I <= MaxFreeRefills; ++I)
    {
        if (Profile.CampfireWorldReceipts.Contains(RefillReceiptKey(I))) ++Used;
    }
    return FMath::Max(0, MaxFreeRefills - Used);
}

bool NeedsRestock(const UColdSteelStatusModel* Model)
{
    if (!Model) return false;
    const auto& Profile = Model->ProfileView();
    const EStage Current = Stage(Profile);
    if (!IsActiveQuest(Current) || RemainingRefills(Profile) <= 0) return false;
    TArray<FColdSteelCraftingInput> Deficit;
    ComputeRemainingDeficit(Model, Current, Deficit);
    return !Deficit.IsEmpty();
}

bool CanInteractAction(const UColdSteelStatusModel* Model)
{
    if (!Model) return false;
    const EStage Current = Stage(Model->ProfileView());
    if (Current == EStage::NotStarted || Current == EStage::ReadyToClaim) return true;
    return NeedsRestock(Model);
}

bool Reset(FColdSteelProfile& Profile)
{
    const bool HadAny = Stage(Profile) != EStage::NotStarted
        || Profile.CampfireWorldReceipts.Contains(SuppliesReceipt)
        || Profile.CampfireWorldReceipts.Contains(ManualReceipt);
    if (!HadAny) return false;
    Profile.ChefApprenticeshipStage = uint8(EStage::NotStarted);
    Profile.CampfireWorldReceipts.Remove(SuppliesReceipt);
    Profile.CampfireWorldReceipts.Remove(ManualReceipt);
    for (int32 I = 1; I <= MaxFreeRefills; ++I)
    {
        Profile.CampfireWorldReceipts.Remove(RefillReceiptKey(I));
    }
    return true;
}

void NormalizeImportedProfile(FColdSteelProfile& Profile)
{
    const EStage Current = Stage(Profile);
    Profile.ChefApprenticeshipStage = uint8(Current);
    if (Current != EStage::NotStarted)
    {
        Profile.LearnedSkills.AddUnique(TEXT("cooking"));
        auto& Prog = Profile.Skills.FindOrAdd(TEXT("cooking"));
        Prog.Level = FMath::Max(1, Prog.Level);
    }
}

void RecordDishCooked(FColdSteelProfile& Profile, ECookingMethod Method, FName /*RecipeId*/)
{
    const EStage Current = Stage(Profile);
    if (!IsActiveQuest(Current)) return;

    const bool bStir = (Method == ECookingMethod::StirFry);
    const bool bSimmer = (Method == ECookingMethod::SimmerStew);

    if (Current == EStage::ActiveBoth)
    {
        if (bStir)        Profile.ChefApprenticeshipStage = uint8(EStage::StirFryDone);
        else if (bSimmer) Profile.ChefApprenticeshipStage = uint8(EStage::SimmerDone);
    }
    else if (Current == EStage::StirFryDone && bSimmer)
    {
        Profile.ChefApprenticeshipStage = uint8(EStage::ReadyToClaim);
    }
    else if (Current == EStage::SimmerDone && bStir)
    {
        Profile.ChefApprenticeshipStage = uint8(EStage::ReadyToClaim);
    }
}

bool Accept(UColdSteelStatusModel* Model, const FString& HostSlot, FString& Message)
{
    const auto* Pawn = Model ? Model->RuntimePawn() : nullptr;
    UWorld* World = Model ? (Model->GetWorld() ? Model->GetWorld() : (Pawn ? Pawn->GetWorld() : nullptr)) : nullptr;
    if (!Pawn || !Pawn->HasAuthority() || !World || World->GetNetMode() == NM_Client
        || Model->IsStagingNetworkContainer())
    {
        UE_LOG(LogTemp, Warning, TEXT("ChefApprenticeship::Accept rejected: model=%d pawn=%d auth=%d world=%d staging=%d"),
            Model != nullptr, Pawn != nullptr, Pawn && Pawn->HasAuthority(), World != nullptr,
            Model && Model->IsStagingNetworkContainer());
        Message = TEXT("角色档案正在同步，请稍后再试。");
        return false;
    }
    if (!HostSlot.IsEmpty() || !Pawn->IsLocallyControlled())
    {
        const auto* Owner = Pawn->GetPlayerState<AColdSteelPlayerState>();
        if (!Owner || Owner->GetShadowModel() != Model || HostSlot.IsEmpty() || Owner->CampfireGuestSlot() != HostSlot)
        {
            UE_LOG(LogTemp, Warning, TEXT("ChefApprenticeship::Accept rejected guest slot mismatch: hostSlot=%s"), *HostSlot);
            Message = TEXT("角色档案正在同步，请稍后再试。");
            return false;
        }
    }

    Model->SettleFoodSpoilage(true);
    Model->SyncRuntime();
    auto Next = Model->Snapshot();
    const EStage CurrentStage = Stage(Next);
    const auto Clock = ColdSteelFood::Clock(Pawn ? static_cast<const UObject*>(Pawn) : static_cast<const UObject*>(Model));

    // 1. Already completed
    if (CurrentStage == EStage::Complete)
    {
        Message = TEXT("你已完成厨艺入门修炼并收下《主厨手记》，灶台随时欢迎你回来练手。");
        return true;
    }

    // 2. Final step: claim 2x2 《主厨手记》 reward!
    if (CurrentStage == EStage::ReadyToClaim)
    {
        FString Label;
        if (!InsertFreshItem(*Model, Next, ManualItemId, 1, Clock, Label))
        {
            Message = TEXT("背包需要 2×2 空位才能收下《主厨手记》，整理背包后再来找我领取吧。");
            return false;
        }
        Next.ChefApprenticeshipStage = uint8(EStage::Complete);
        Next.LearnedSkills.AddUnique(TEXT("cooking"));
        if (!Model->CommitCampfireState(MoveTemp(Next), ManualReceipt, HostSlot))
        {
            Message = Model->ResultMessage().IsEmpty()
                ? TEXT("保存《主厨手记》领取结果失败，请稍后重试。")
                : Model->ResultMessage();
            UE_LOG(LogTemp, Warning, TEXT("ChefApprenticeship::Accept(ReadyToClaim) CommitCampfireState failed: %s"), *Message);
            return false;
        }
        Message = TEXT("干得漂亮！《主厨手记》已放入背包——打开背包右键或双击即可随时翻阅菜谱与火候口诀。");
        return true;
    }

    // 3. Initial apprenticeship acceptance: learn cooking skill + receive 1 full fresh starter kit!
    if (CurrentStage == EStage::NotStarted)
    {
        const TArray<FColdSteelCraftingInput> StarterKit = {
            {TEXT("tomato"),          3},
            {TEXT("egg"),             3},
            {TEXT("raw_large_steak"), 2},
            {TEXT("potato"),          1},
            {TEXT("seasoning_oil"),   1},
            {TEXT("seasoning_salt"),  2}
        };
        TArray<FString> Granted;
        for (const auto& Input : StarterKit)
        {
            FString Label;
            if (!InsertFreshItem(*Model, Next, Input.Item, Input.Count, Clock, Label))
            {
                UE_LOG(LogTemp, Warning, TEXT("ChefApprenticeship::Accept(NotStarted) InsertFreshItem failed: def=%s count=%lld"), *Input.Item, Input.Count);
                Message = TEXT("背包装不下整套练手食材，请腾出一些空格后再来拜师领料。");
                return false;
            }
            if (!Label.IsEmpty()) Granted.Add(Label);
        }
        Next.LearnedSkills.AddUnique(TEXT("cooking"));
        auto& CookProg = Next.Skills.FindOrAdd(TEXT("cooking"));
        CookProg.Level = FMath::Max(1, CookProg.Level);
        Next.ChefApprenticeshipStage = uint8(EStage::ActiveBoth);

        if (!Model->CommitCampfireState(MoveTemp(Next), SuppliesReceipt, HostSlot))
        {
            Message = Model->ResultMessage().IsEmpty()
                ? TEXT("拜师领料未能保存，请确认背包空间与存档状态后重试。")
                : Model->ResultMessage();
            UE_LOG(LogTemp, Warning, TEXT("ChefApprenticeship::Accept(NotStarted) CommitCampfireState failed: %s"), *Message);
            return false;
        }
        Message = TEXT("已习得「生活技能 · 厨艺」！练手食材已放入背包：")
            + FString::Join(Granted, TEXT("、"))
            + TEXT("。快去旁边厨台亲手完成「西红柿炒鸡蛋」与「蔬菜肉汤」吧！");
        return true;
    }

    // 4. Active quest: smart deficit-only restock (capped at MaxFreeRefills to prevent free-food farming)
    TArray<FColdSteelCraftingInput> Deficit;
    ComputeRemainingDeficit(Model, CurrentStage, Deficit);
    if (Deficit.IsEmpty())
    {
        Message = !HasCompletedStirFry(CurrentStage)
            ? TEXT("练手食材已经齐备，去旁边厨台炒一盘「西红柿炒鸡蛋」吧！")
            : TEXT("练手食材已经齐备，去旁边厨台炖一锅「蔬菜肉汤」吧！");
        return true;
    }

    int32 NextRefillIdx = 0;
    for (int32 I = 1; I <= MaxFreeRefills; ++I)
    {
        if (!Next.CampfireWorldReceipts.Contains(RefillReceiptKey(I)))
        {
            NextRefillIdx = I;
            break;
        }
    }
    if (NextRefillIdx <= 0)
    {
        Message = TEXT("免费补领次数已用完，可在我这里购买调料或采集新鲜食材继续完成考核。");
        return false;
    }

    TArray<FString> Granted;
    for (const auto& Input : Deficit)
    {
        FString Label;
        if (!InsertFreshItem(*Model, Next, Input.Item, Input.Count, Clock, Label))
        {
            Message = TEXT("背包空间不足，请先腾出空位再补领缺口食材。");
            return false;
        }
        if (!Label.IsEmpty()) Granted.Add(Label);
    }

    if (!Model->CommitCampfireState(MoveTemp(Next), RefillReceiptKey(NextRefillIdx), HostSlot))
    {
        Message = Model->ResultMessage().IsEmpty()
            ? TEXT("保存补领食材结果失败，请稍后重试。")
            : Model->ResultMessage();
        UE_LOG(LogTemp, Warning, TEXT("ChefApprenticeship::Accept(Restock) CommitCampfireState failed: %s"), *Message);
        return false;
    }
    const int32 Left = MaxFreeRefills - NextRefillIdx;
    Message = TEXT("已补齐当前缺口食材：") + FString::Join(Granted, TEXT("、"))
        + FString::Printf(TEXT("（剩余免费补领 %d 次）。这把火候稳住，回厨台再试！"), Left);
    return true;
}
}

void AColdSteelPlayerState::ClientChefLesson_Implementation(FGuid ProfileId, uint8 StageValue)
{
    const auto* PC = Cast<APlayerController>(GetOwner());
    if (GetNetMode() != NM_Client || !PC || !PC->IsLocalController() || PC->PlayerState != this) return;
    auto* Model = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Model || Model->GetWorld() != GetWorld() || !ProfileId.IsValid() || Model->Current.NetworkProfileId != ProfileId
        || StageValue > uint8(ChefApprenticeship::EStage::Complete)) return;

    const bool bStageChanged = Model->Current.ChefApprenticeshipStage != StageValue;
    const bool bNeedLearn = StageValue != uint8(ChefApprenticeship::EStage::NotStarted)
        && !Model->Current.LearnedSkills.Contains(TEXT("cooking"));
    if (!bStageChanged && !bNeedLearn) return;

    const auto PrevStage = static_cast<ChefApprenticeship::EStage>(Model->Current.ChefApprenticeshipStage);
    const auto NextStage = static_cast<ChefApprenticeship::EStage>(StageValue);
    Model->Current.ChefApprenticeshipStage = StageValue;
    if (StageValue != uint8(ChefApprenticeship::EStage::NotStarted))
    {
        Model->Current.LearnedSkills.AddUnique(TEXT("cooking"));
        auto& Prog = Model->Current.Skills.FindOrAdd(TEXT("cooking"));
        Prog.Level = FMath::Max(1, Prog.Level);
    }
    Model->bTrainingDirty = true;
    Model->NotifyChanged();
    if (PrevStage == ChefApprenticeship::EStage::NotStarted && NextStage == ChefApprenticeship::EStage::ActiveBoth)
    {
        Model->PostBannerNotice(TEXT("习得生活技能 · 厨艺"),
            TEXT("已接取「炉火初试：爆炒与慢炖」，练手食材已放入背包"),
            TEXT("Skills/cooking_life_cold_steel.png"), 4.2f, EColdSteelNoticeTone::Success);
    }
    else if (PrevStage == ChefApprenticeship::EStage::ReadyToClaim && NextStage == ChefApprenticeship::EStage::Complete)
    {
        Model->PostBannerNotice(TEXT("获得《主厨手记》"),
            TEXT("2×2 精装典籍已放入背包 · 右键或双击即可随时翻阅"),
            TEXT("Icons/cooking_manual.png"), 5.0f, EColdSteelNoticeTone::Success);
    }
}
