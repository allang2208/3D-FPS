#include "ColdSteelPlayerState.h"

#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelQuickEquip.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "GameFramework/PlayerController.h"

int32 AColdSteelPlayerState::RequestedWeaponSlot(int32 ConfirmedSlot) const
{
    if(WeaponLoadoutPawn.Get()==GetPawn())
        for(const auto& Action:WeaponLoadoutQueue)
        {
            if(Action.Slot==6 || Action.Slot==9)ConfirmedSlot=Action.Slot;
            else if(Action.Item.IsEmpty())ConfirmedSlot=ConfirmedSlot==6?9:6;
        }
    return ConfirmedSlot;
}

bool AColdSteelPlayerState::RequestWeaponLoadout(const FString& Item,int32 TargetSlot)
{
    auto* PC=Cast<APlayerController>(GetOwner());
    auto* Pawn=GetPawn();
    if(GetNetMode()!=NM_Client || !PC || !PC->IsLocalController() || !Pawn || PC->GetPawn()!=Pawn
        || TeamTravelId.IsValid() || bCampfirePending
        || (bInventoryRequestPending && (PendingInventoryRequest.Action!=EColdSteelInventoryAction::WeaponLoadout || WeaponLoadoutQueue.IsEmpty() || WeaponLoadoutPawn.Get()!=Pawn)))return false;

    if(WeaponLoadoutPawn.Get()!=Pawn)
    {
        WeaponLoadoutQueue.Reset();
        LoadoutWaitRevision=0;
        WeaponLoadoutPawn=Pawn;
    }
    WeaponLoadoutQueue.Add({Item,TargetSlot});
    TickWeaponLoadout();
    return !WeaponLoadoutQueue.IsEmpty();
}

void AColdSteelPlayerState::TickWeaponLoadout()
{
    if(WeaponLoadoutQueue.IsEmpty())return;
    auto* Pawn=GetPawn();
    auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    const auto* Health=Pawn?Pawn->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
    if(!Pawn || WeaponLoadoutPawn.Get()!=Pawn || !Model || Model->RuntimePawn()!=Pawn
        || (Health && Health->IsDead()) || TeamTravelId.IsValid())
    {
        WeaponLoadoutQueue.Reset();
        LoadoutWaitRevision=0;
        return;
    }
    if(bInventoryRequestPending || bCampfirePending || Model->ProfileView().CampfireInventoryRevision<LoadoutWaitRevision)return;
    LoadoutWaitRevision=0;
    auto& Next=WeaponLoadoutQueue[0];
    // Resolve quick equip only after earlier swaps have returned their displaced items.
    // Once sent, preserve that exact destination through revision reconciliation.
    if(Next.Slot==INDEX_NONE)
    {
        if(Next.Item.IsEmpty())Next.Slot=Model->ProfileView().ActiveWeaponSlot==6?9:6;
        else if(const auto* Item=Model->FindItem(Next.Item))
            Next.Slot=ColdSteelInventory::QuickEquipSlot(*Model,*Item);
        if(!ColdSteelInventory::IsLoadoutSlot(Next.Slot))
        {
            WeaponLoadoutQueue.RemoveAt(0);
            Model->PostNotice(TEXT("换装"),TEXT("物品或装备栏已变化"));
            return;
        }
    }
    FColdSteelInventoryRequest Request;
    Request.Action=EColdSteelInventoryAction::WeaponLoadout;
    Request.Item=Next.Item;
    Request.Cell=Next.Slot;
    if(!RequestInventoryAction(MoveTemp(Request)))
    {
        WeaponLoadoutQueue.RemoveAt(0);
        Model->PostNotice(TEXT("换装"),TEXT("装备请求未发送"));
    }
}

bool AColdSteelPlayerState::CommitWeaponLoadout(const FColdSteelInventoryRequest& Request,
    UColdSteelStatusModel& Model,FString& Reason)
{
    const int32 Slot=Request.Cell;
    auto Next=Model.Snapshot();
    if(Request.Item.IsEmpty())
    {
        if(Slot!=6 && Slot!=9){Reason=TEXT("武器组无效");return false;}
        Next.ActiveWeaponSlot=Slot;
        Next.ActiveProductionTool.Reset();
    }
    else
    {
        const auto* Item=Model.FindItem(Request.Item);
        if(!ColdSteelInventory::IsLoadoutSlot(Slot) || !Item || (Item->Place!=0 && Item->Place!=ColdSteelInventory::ColdSteelCompartment::Place))
        {
            Reason=TEXT("物品或装备栏已变化");
            return false;
        }
        auto Move=Model.ProposeMove(Request.Item,1,Slot);
        if(!Move.bValid){Reason=Move.Reason;return false;}
        Next.Items=MoveTemp(Move.Items);
        if(Move.ActiveWeaponSlot!=INDEX_NONE)
        {
            Next.ActiveWeaponSlot=Move.ActiveWeaponSlot;
            Next.ActiveProductionTool.Reset();
        }
    }

    if(!Model.CommitCampfireState(MoveTemp(Next),TEXT("WeaponLoadout"),CampfireGuestSlot()))
    {
        Reason=Model.ResultMessage();
        return false;
    }
    Reason=Request.Item.IsEmpty()?TEXT("已切换武器组"):TEXT("已装备");
    return true;
}
