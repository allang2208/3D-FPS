#include "EquipmentPlans.h"
#include "TacticalPlans.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "../Dungeons/MineCavernProgressionSubsystem.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelInventoryRequestTypes.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Engine/World.h"
#include "Dom/JsonObject.h"

namespace EquipmentPlans
{
bool IsDeferred(const FJsonObject& Row)
{
    bool Deferred=false;
    return Row.TryGetBoolField(TEXT("craft_deferred"),Deferred)&&Deferred;
}

bool Knows(const UColdSteelStatusModel* Model,FName Recipe)
{
    if(!Model||Recipe.IsNone())return false;
    if(const auto* Group=TacticalPlans::Catalog().ForRecipe(Recipe))
        return Model->ItemDefinitions().Contains(Group->Plan)&&
            (UDevelopmentTuningSubsystem::AreAllPlansUnlocked(Model)||TacticalPlans::Learned(Model->ProfileView(),*Group));
    const FString Id=Key(Recipe);
    const FString* Definition=Model->ItemDefinitions().Find(Id);
    if(!Definition||(!UDevelopmentTuningSubsystem::AreAllPlansUnlocked(Model)&&
        !Model->ProfileView().DesignFolioEntries.Contains(Id)))return false;
    if(!Definition->Contains(TEXT("\"craft_deferred\""),ESearchCase::CaseSensitive))return true;
    const auto Data=ColdSteelItemData::Read(*Definition);
    return Data&&!IsDeferred(*Data);
}

int32 PickerRevision(const UColdSteelStatusModel* Model)
{
    if(!Model)return INDEX_NONE;
    return 2*Model->ProfileView().DesignFolioEntries.Num()+
        int32(UDevelopmentTuningSubsystem::AreAllPlansUnlocked(Model));
}

bool WorkbenchVisible(const UColdSteelStatusModel* Model,FName Recipe,const FString& Output)
{
    // The ordinary workbench makes plain cores and basic materials (excluding tailoring fabrics), which stay public.
    if(!Model||Output.StartsWith(TEXT("tailor_fabric_"),ESearchCase::IgnoreCase))return false;
    const FString* Def=Model->ItemDefinitions().Find(Output);
    if(!Def)return false;
    auto Row=ColdSteelItemData::Read(*Def);
    FString Category;
    if(!Row || !Row->TryGetStringField(TEXT("category"),Category))return false;
    return Category==TEXT("material") || Knows(Model,Recipe);
}

void Notify(UColdSteelStatusModel* Model,const FString& Text)
{
    if(Model)Model->PostBannerNotice(Text,FString(),ScrollIcon,3.8f);
}

void NotifyUnlocked(UColdSteelStatusModel* Model,const FString& PlanId,const FString& Text)
{
    if(!Model)return;
    const auto* Group=TacticalPlans::Catalog().ForPlan(PlanId);
    const FString& KeyId=Group?Group->Plan:PlanId;
    const FString* Json=Model->ItemDefinitions().Find(KeyId);
    const auto Row=Json?ColdSteelItemData::Read(*Json):nullptr;
    FString Output,Station;
    if(Row)
    {
        Row->TryGetStringField(TEXT("craft_output"),Output);
        Row->TryGetStringField(TEXT("craft_station"),Station);
    }
    const bool bIsSet=Group&&Group->IsSet();
    FString Name;
    if(bIsSet) Name=Group->Name;
    else if(!Output.IsEmpty()&&Model->ItemDefinitions().Contains(Output)) Name=ColdSteelInventory::Text(Model->CreateItem(Output),TEXT("name"));
    if(Name.IsEmpty()&&Row) Row->TryGetStringField(TEXT("name"),Name);
    if(Name.IsEmpty()) Name=Text;

    FColdSteelToastCard Card;
    Card.Category=EColdSteelToastCategory::RecipeUnlock;
    Card.TagText=TEXT("解锁配方");
    Card.MetaText=Station.IsEmpty()?TEXT("制作工作台"):Station;
    Card.BadgeText=bIsSet?FString::Printf(TEXT("✦ 全套 %d 件"),Group->Pieces.Num()):TEXT("装备图纸");
    Card.Title=Name;
    Card.Highlight=bIsSet
        ?FString::Printf(TEXT("裁缝工作台已解锁全套 %d 件"),Group->Pieces.Num())
        :FString::Printf(TEXT("%s已解锁制作"),Station.IsEmpty()?TEXT("工作台"):*Station);
    Card.Footer=TEXT("图册已收录 · 可随时前往工作台制作");
    Card.IconPath=ScrollIcon;
    Card.Duration=4.2f;
    Model->PostToastCard(Card);
}

bool CanLearn(const UColdSteelStatusModel* Model,const FColdSteelItem& Scroll,FString& Reason)
{
    if(!Model || !IsPlan(Scroll.Definition) || Scroll.Count<1 || Scroll.bIncineratorAmmo ||
        (Scroll.Place!=0 && Scroll.Place!=ColdSteelInventory::ColdSteelCompartment::Place))
    {Reason=TEXT("请从背包或夹层使用制作图纸");return false;}
    // Only trusted catalog rows can nominate a recipe. Never grant a recipe from the item's saved payload.
    const auto* Group=TacticalPlans::Catalog().ForPlan(Scroll.Definition);
    const FString& PlanId=Group?Group->Plan:Scroll.Definition;
    const FString* Json=Model->ItemDefinitions().Find(PlanId);
    const auto Row=Json?ColdSteelItemData::Read(*Json):nullptr;
    if(Row&&IsDeferred(*Row))
    {Reason=TEXT("这张图纸暂未开放制作，已为你保留");return false;}
    FString Recipe,Output,Station;
    if(!Row || !Row->TryGetStringField(TEXT("craft_recipe"),Recipe) || Recipe.IsEmpty() ||
        PlanId!=Key(FName(*Recipe)) || !Row->TryGetStringField(TEXT("craft_output"),Output) ||
        !Model->ItemDefinitions().Contains(Output) || !Row->TryGetStringField(TEXT("craft_station"),Station))
    {Reason=TEXT("图纸对应的配方尚未登记");return false;}
    const auto Item=Model->CreateItem(Output);
    const bool IsSet=Group&&Group->IsSet();
    const FString Name=IsSet?Group->Name:ColdSteelInventory::Text(Item,TEXT("name"));
    if(Group?TacticalPlans::Learned(Model->ProfileView(),*Group):Model->ProfileView().DesignFolioEntries.Contains(PlanId))
    {Reason=FString::Printf(TEXT("已经学习「%s」的配方，图纸可在任意商店出售"),*Name);return false;}
    if(UDevelopmentTuningSubsystem::AreAllPlansUnlocked(Model))
    {Reason=TEXT("F6 已临时解锁全部配方。图纸已保留，关闭开关后可正式学习。");return false;}
    Reason=IsSet?FString::Printf(TEXT("已学会「%s」　·　裁缝工作台已解锁全套 %d 件"),*Name,Group->Pieces.Num()):
        FString::Printf(TEXT("已学会「%s」　·　%s已解锁该配方"),*Name,*Station);
    return true;
}

bool Execute(UColdSteelStatusModel* Model,APlayerController* PC,const FString& Instance,
             bool Chest,const FString& GuestSlot,FString& Reason,FString& LearnedId)
{
    LearnedId.Reset();
    if(!Model||!PC||!PC->HasAuthority()||!PC->GetPawn()||PC->GetPawn()!=Model->RuntimePawn())
    {Reason=TEXT("角色暂不可操作");return false;}
    if(const auto* Health=PC->GetPawn()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())
    {Reason=TEXT("角色暂不可操作");return false;}
    Model->SyncRuntime();
    auto Next=Model->Snapshot();
    FString Acquired;
    if(Chest)
    {
        // R12 is a static mesh component, not a normal shared dungeon loot container.
        // Re-trace on authority; a room actor or an arbitrary chest is not sufficient.
        const auto* Progress=UMineCavernProgressionSubsystem::Get(PC->GetWorld());
        if(!Progress || !Progress->IsThemeRoomCleared(TEXT("R12")) ||
            !ColdSteelWorldInteraction::TraceUseTargets(PC).bMinePlanChest)
        {Reason=TEXT("击败矿洞首领后，靠近最终宝箱领取");return false;}
        if(Next.CampfireWorldReceipts.Contains(MineReceipt))
        {Reason=TEXT("本角色已领取矿洞首通图纸");return false;}
        auto Scroll=Model->CreateItem(Crystal,1);
        if(Scroll.Data.IsEmpty()||!ColdSteelInventory::Insert(Next.Items,Scroll))
        {Reason=TEXT("请留出 1×2 背包空间，再次打开最终宝箱");return false;}
        Reason=Next.DesignFolioEntries.Contains(Crystal)?
            TEXT("获得魔晶双手剑制作图纸 · 已经学习，可在任意商店出售"):
            TEXT("矿洞首通 · 获得魔晶双手剑制作图纸");
    }
    else
    {
        const int32 Index=Next.Items.IndexOfByPredicate([&](const auto& I){return I.InstanceId==Instance;});
        if(Index==INDEX_NONE){Reason=TEXT("图纸已不在背包中");return false;}
        auto& Scroll=Next.Items[Index];
        if(!CanLearn(Model,Scroll,Reason))return false;
        const auto* Group=TacticalPlans::Catalog().ForPlan(Scroll.Definition);
        Acquired=Group?Group->Plan:Scroll.Definition;
        Next.DesignFolioEntries.AddUnique(Acquired);
        if(--Scroll.Count==0)Next.Items.RemoveAt(Index);
    }
    // Assignment and the unique receipt are committed in the same inventory revision.
    const FString SuccessMessage=Reason;
    if(!Model->CommitCampfireState(MoveTemp(Next),Chest?MineReceipt:TEXT("CraftPlan.Learn"),GuestSlot))
    {Reason=Model->ResultMessage();return false;}
    Reason=SuccessMessage;
    LearnedId=Acquired;
    return true;
}

bool Use(UColdSteelStatusModel* Model,const FString& Instance,FString& Reason)
{
    auto* Pawn=Model?Model->RuntimePawn():nullptr;
    auto* PC=Pawn?Cast<APlayerController>(Pawn->GetController()):nullptr;
    const auto* Scroll=Model?Model->FindItem(Instance):nullptr;
    if(!PC||!Scroll)return false;
    if(!CanLearn(Model,*Scroll,Reason)){Notify(Model,Reason);return false;}
    if(PC->GetNetMode()!=NM_Standalone)
    {
        auto* PS=PC->GetPlayerState<AColdSteelPlayerState>();
        const bool Sent=PS&&PS->RequestInventoryAction(EColdSteelInventoryAction::LearnCraftPlan,Instance);
        Reason=Sent?TEXT("正在同步制作图纸"):TEXT("物品正在同步，请稍候");
        return Sent;
    }
    FString Learned;
    const bool Ok=Execute(Model,PC,Instance,false,FString(),Reason,Learned);
    if(Ok&&!Learned.IsEmpty())NotifyUnlocked(Model,Learned,Reason);
    else Notify(Model,Reason);
    return Ok;
}

void Claim(APlayerController* PC,UColdSteelStatusModel* Model)
{
    if(!PC||!Model)return;
    if(PC->GetNetMode()!=NM_Standalone)
    {
        auto* PS=PC->GetPlayerState<AColdSteelPlayerState>();
        if(!PS||!PS->RequestInventoryAction(EColdSteelInventoryAction::MinePlanChest))
            Notify(Model,TEXT("物品正在同步，请稍候"));
        return;
    }
    FString Reason,Unused;
    Execute(Model,PC,FString(),true,FString(),Reason,Unused);
    Notify(Model,Reason);
}
}
