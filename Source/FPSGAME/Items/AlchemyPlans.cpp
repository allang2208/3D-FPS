#include "AlchemyPlans.h"
#include "../FPSGAMECharacter.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelInventoryRequestTypes.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Dom/JsonObject.h"

namespace AlchemyPlans
{
bool Knows(const UColdSteelStatusModel* Model, FName Recipe)
{
    if (!Model || Recipe.IsNone()) return false;
    if (UDevelopmentTuningSubsystem::AreAllPlansUnlocked(Model)) return true;
    const FString Id = Key(Recipe);
    return Model->ProfileView().DesignFolioEntries.Contains(Id);
}

int32 PickerRevision(const UColdSteelStatusModel* Model)
{
    if (!Model) return INDEX_NONE;
    return 2 * Model->ProfileView().DesignFolioEntries.Num()
        + int32(UDevelopmentTuningSubsystem::AreAllPlansUnlocked(Model));
}

void Notify(UColdSteelStatusModel* Model, const FString& Text)
{
    if (Model)
    {
        Model->PostBannerNotice(Text, FString(), ScrollIcon, 3.8f);
    }
}

void NotifyUnlocked(UColdSteelStatusModel* Model, const FString& PlanId, const FString& Text)
{
    if (!Model) return;
    const FString* Json = Model->ItemDefinitions().Find(PlanId);
    const auto Row = Json ? ColdSteelItemData::Read(*Json) : nullptr;
    FString Output, OutputName, Station;
    if (Row)
    {
        Row->TryGetStringField(TEXT("alchemy_output"), Output);
        Row->TryGetStringField(TEXT("alchemy_output_name"), OutputName);
        Row->TryGetStringField(TEXT("alchemy_station"), Station);
    }
    if (Station.IsEmpty()) Station = TEXT("制药台");
    if (OutputName.IsEmpty() && !Output.IsEmpty() && Model->ItemDefinitions().Contains(Output))
    {
        OutputName = ColdSteelInventory::Text(Model->CreateItem(Output), TEXT("name"));
    }
    if (OutputName.IsEmpty() && Row) Row->TryGetStringField(TEXT("name"), OutputName);
    if (OutputName.IsEmpty()) OutputName = Text;

    FColdSteelToastCard Card;
    Card.Category = EColdSteelToastCategory::RecipeUnlock;
    Card.TagText = TEXT("解锁配方");
    Card.MetaText = Station;
    Card.BadgeText = TEXT("炼金配方");
    Card.Title = OutputName;
    Card.Highlight = FString::Printf(TEXT("%s已解锁调配"), *Station);
    Card.Footer = TEXT("图册已收录 · 可前往制药台炼制");
    Card.IconPath = ScrollIcon;
    Card.AccentColor = FLinearColor::FromSRGBColor(FColor(96, 214, 166, 255));
    Card.Duration = 4.2f;
    Model->PostToastCard(Card);
}

bool CanLearn(const UColdSteelStatusModel* Model, const FColdSteelItem& Scroll, FString& Reason)
{
    if (!Model || !IsPlan(Scroll.Definition) || Scroll.Count < 1 || Scroll.bIncineratorAmmo ||
        (Scroll.Place != 0 && Scroll.Place != ColdSteelInventory::ColdSteelCompartment::Place))
    {
        Reason = TEXT("请从背包或夹层使用药品设计图");
        return false;
    }

    // Only trusted catalog rows can nominate an alchemy unlock. Never trust saved item payloads.
    const FString* Json = Model->ItemDefinitions().Find(Scroll.Definition);
    const auto Row = Json ? ColdSteelItemData::Read(*Json) : nullptr;
    FString Recipe, Output, OutputName, Station;
    if (!Row || !Row->TryGetStringField(TEXT("alchemy_recipe"), Recipe) || Recipe.IsEmpty() ||
        Scroll.Definition != Key(FName(*Recipe)))
    {
        Reason = TEXT("药品设计图对应的配方尚未登记");
        return false;
    }

    Row->TryGetStringField(TEXT("alchemy_output"), Output);
    Row->TryGetStringField(TEXT("alchemy_output_name"), OutputName);
    Row->TryGetStringField(TEXT("alchemy_station"), Station);
    if (Station.IsEmpty()) Station = TEXT("制药台");
    if (OutputName.IsEmpty() && !Output.IsEmpty() && Model->ItemDefinitions().Contains(Output))
    {
        OutputName = ColdSteelInventory::Text(Model->CreateItem(Output), TEXT("name"));
    }
    if (OutputName.IsEmpty())
    {
        Row->TryGetStringField(TEXT("name"), OutputName);
    }
    if (OutputName.IsEmpty()) OutputName = Recipe;

    if (Model->ProfileView().DesignFolioEntries.Contains(Scroll.Definition))
    {
        Reason = FString::Printf(TEXT("已经学习「%s」的炼金配方，设计图可在任意商店出售"), *OutputName);
        return false;
    }
    if (UDevelopmentTuningSubsystem::AreAllPlansUnlocked(Model))
    {
        Reason = TEXT("F6 已临时解锁全部配方。设计图已保留，关闭开关后可正式学习。");
        return false;
    }

    Reason = FString::Printf(TEXT("已学会「%s」　·　%s已解锁该配方"), *OutputName, *Station);
    return true;
}

bool Execute(UColdSteelStatusModel* Model, APlayerController* PC, const FString& Instance,
    const FString& GuestSlot, FString& Reason, FString& LearnedId)
{
    LearnedId.Reset();
    if (!Model || !PC || !PC->HasAuthority() || !PC->GetPawn() || PC->GetPawn() != Model->RuntimePawn())
    {
        Reason = TEXT("角色暂不可操作");
        return false;
    }
    if (const auto* Health = PC->GetPawn()->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
    {
        Reason = TEXT("角色暂不可操作");
        return false;
    }
    Model->SyncRuntime();
    auto Next = Model->Snapshot();
    const int32 Index = Next.Items.IndexOfByPredicate([&](const auto& I) { return I.InstanceId == Instance; });
    if (Index == INDEX_NONE)
    {
        Reason = TEXT("设计图已不在背包中");
        return false;
    }
    auto& Scroll = Next.Items[Index];
    if (!CanLearn(Model, Scroll, Reason))
    {
        return false;
    }
    const FString Acquired = Scroll.Definition;
    Next.DesignFolioEntries.AddUnique(Acquired);
    if (--Scroll.Count == 0)
    {
        Next.Items.RemoveAt(Index);
    }
    const FString SuccessMessage = Reason;
    if (!Model->CommitCampfireState(MoveTemp(Next), TEXT("AlchemyPlan.Learn"), GuestSlot))
    {
        Reason = Model->ResultMessage();
        return false;
    }
    Reason = SuccessMessage;
    LearnedId = Acquired;
    return true;
}

bool Use(UColdSteelStatusModel* Model, const FString& Instance, FString& Reason)
{
    auto* Pawn = Model ? Model->RuntimePawn() : nullptr;
    auto* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
    const auto* Scroll = Model ? Model->FindItem(Instance) : nullptr;
    if (!PC || !Scroll) return false;
    if (!CanLearn(Model, *Scroll, Reason))
    {
        Notify(Model, Reason);
        return false;
    }
    if (PC->GetNetMode() != NM_Standalone)
    {
        auto* PS = PC->GetPlayerState<AColdSteelPlayerState>();
        const bool Sent = PS && PS->RequestInventoryAction(EColdSteelInventoryAction::LearnCraftPlan, Instance);
        Reason = Sent ? TEXT("正在同步药品设计图") : TEXT("物品正在同步，请稍候");
        return Sent;
    }
    FString Learned;
    const bool Ok = Execute(Model, PC, Instance, FString(), Reason, Learned);
    if (Ok && !Learned.IsEmpty()) NotifyUnlocked(Model, Learned, Reason);
    else Notify(Model, Reason);
    return Ok;
}
}
