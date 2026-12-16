#include "ApprenticeMaterials.h"
#include "../Items/EquipmentFolio.h"
#include "../WorldGeneration/NewPlayerTutorialSubsystem.h"
#include "NewPlayerTutorialTypes.h"
#include "Engine/World.h"
#include "../Building/CraftingSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"

bool ApprenticeMaterials::OffersFolio(const UColdSteelStatusModel& Model)
{
    const auto& Profile=Model.ProfileView();
    if(Profile.CampfireWorldReceipts.Contains(EquipmentFolio::Receipt))return false;
    const auto* World=Model.GetWorld();
    const auto* Tutorial=World?World->GetSubsystem<UNewPlayerTutorialSubsystem>():nullptr;
    const auto Stage=Tutorial?Tutorial->GetCurrentStage():ENewPlayerTutorialStage::Inactive;
    // Guests follow the replicated village tutorial. Inactive legacy worlds retain the chapel milestone.
    const bool Complete=Stage==ENewPlayerTutorialStage::Completed||
        (Stage==ENewPlayerTutorialStage::Inactive&&
         (Profile.NewPlayerTutorialStage==uint8(ENewPlayerTutorialStage::Completed)||Profile.bHeardNunWorldIntro));
    return Complete&&!EquipmentFolio::Owns(Profile.Items);
}

bool ApprenticeMaterials::GrantFolioOnly(UColdSteelStatusModel& Model,const FString& GuestSlot,FString& Message)
{
    Model.SyncRuntime();
    return Grant(Model,Model.Snapshot(),GuestSlot,EquipmentFolio::Receipt,{},Message);
}

bool ApprenticeMaterials::Grant(UColdSteelStatusModel& Model, FColdSteelProfile&& Next, const FString& GuestSlot,
    const FString& Receipt, const TArray<FColdSteelCraftingInput>& Inputs, FString& Message)
{
    auto* Pawn = Model.RuntimePawn();
    if (!Pawn || !Pawn->HasAuthority() || Model.IsStagingNetworkContainer())
    {
        Message = TEXT("工坊材料暂时无法发放，请稍后再试。");
        return false;
    }
    if (!GuestSlot.IsEmpty() || !Pawn->IsLocallyControlled())
    {
        const auto* Owner = Pawn->GetPlayerState<AColdSteelPlayerState>();
        if (!Owner || Owner->GetShadowModel() != &Model || GuestSlot.IsEmpty() || Owner->CampfireGuestSlot() != GuestSlot)
        {
            Message = TEXT("角色档案正在同步，请稍后再试。");
            return false;
        }
    }
    TArray<FString> Granted;
    const bool bGiveFolio=OffersFolio(Model)&&!EquipmentFolio::Owns(Next.Items);
    if(Inputs.IsEmpty()&&(!bGiveFolio||Receipt!=EquipmentFolio::Receipt))
    {
        Message=TEXT("当前没有可补领的图册。");
        return false;
    }
    if(bGiveFolio)
    {
        // Pack the 2x2 book before the smaller materials. Commit the whole kit or none of it.
        const auto Book=Model.CreateItem(EquipmentFolio::Id,1);
        if(Book.Data.IsEmpty()){Message=TEXT("设计图册暂未就绪，请稍后再试。");return false;}
        if(!ColdSteelInventory::Insert(Next.Items,Book))
        {
            Message=TEXT("请在主背包留出 2×2 的连续空位，再来领取设计图册。");
            return false;
        }
        Next.CampfireWorldReceipts.Add(EquipmentFolio::Receipt,Next.CampfireInventoryRevision+1);
        Granted.Add(TEXT("《装备与武器设计图册》 × 1"));
    }
    for (const auto& Input : Inputs)
    {
        const FColdSteelItem Item = Model.CreateItem(Input.Item, Input.Count);
        if (Input.Count <= 0 || Item.Data.IsEmpty())
        {
            Message = TEXT("教学材料资料尚未就绪。");
            return false;
        }
        if (!ColdSteelInventory::Insert(Next.Items, Item))
        {
            Message = TEXT("背包装不下整套材料。腾出空间，再来领取。");
            return false;
        }
        Granted.Add(FString::Printf(TEXT("%s × %lld"), *ColdSteelInventory::Text(Item, TEXT("name")), Input.Count));
    }
    if (!Model.CommitCampfireState(MoveTemp(Next), Receipt, GuestSlot))
    {
        Message = Model.ResultMessage();
        return false;
    }
    Message = TEXT("已放入背包　") + FString::Join(Granted, TEXT("、")) + TEXT("。");
    if(bGiveFolio)Message+=TEXT("右键图册可翻阅，学会的图纸会自动收录。");
    return true;
}
