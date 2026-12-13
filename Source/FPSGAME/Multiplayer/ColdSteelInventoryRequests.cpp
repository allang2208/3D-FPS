#include "ColdSteelPlayerState.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../NPC/VillageArtisanMerchant.h"
#include "../NPC/VillageTavernChef.h"
#include "../Tasks/BlacksmithApprenticeship.h"
#include "../Tasks/CarpenterApprenticeship.h"
#include "../Tasks/ChefApprenticeship.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Items/FPSPotionUseComponent.h"
#include "TimerManager.h"
#include "../Building/AlchemySystem.h"
#include "../UI/ColdSteelShopModel.h"
#include "../Dungeons/DungeonRunSubsystem.h"
#include "../Building/WoodworkingSystem.h"
#include "../Building/GunAssemblySystem.h"
#include "../Building/CraftingSystem.h"
#include "../Building/FlourMillingSystem.h"
#include "../Building/ColdSteelPlantingSystem.h"
#include "../Building/VoxelBuildWorld.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "ColdSteelProfileTransfer.h"
#include "ColdSteelSharedInventorySubsystem.h"
#include "../UI/ColdSteelPickup.h"
#include "../UI/ColdSteelWarehouseChest.h"
#include "../Weapons/Bow/BowArrow.h"
#include "../Weapons/Bow/BowWeaponComponent.h"
#include "../Skills/FPSElementalArrowComponent.h"
#include "../Skills/FPSIlluminationArrowComponent.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelIncineratorStorage.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/NetConnection.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Misc/SecureHash.h"

bool AColdSteelPlayerState::RequestArtisanLesson(AActor* Teacher,uint32 ConversationSession)
{
    if(!IsValid(Teacher)||!ConversationSession||GetNetMode()!=NM_Client)return false;
    FColdSteelInventoryRequest Request;
    Request.Action=EColdSteelInventoryAction::ArtisanLesson;
    Request.Target=Teacher;
    Request.ConversationSession=ConversationSession;
    return RequestInventoryAction(Request);
}

bool AColdSteelPlayerState::RequestInventoryAction(EColdSteelInventoryAction Action,const FString& Item,AActor* Target)
{
    FColdSteelInventoryRequest Request;Request.Action=Action;Request.Item=Item;Request.Target=Target;
    if(Action==EColdSteelInventoryAction::Consume && GetPawn())
        if(const auto* Use=GetPawn()->FindComponentByClass<UFPSPotionUseComponent>())Request.ConsumableUseId=Use->GetNetworkUseId();
    return RequestInventoryAction(Request);
}
TArray<uint8> AColdSteelPlayerState::InventoryBaseline(const FColdSteelProfile& Profile)
    {
        auto* Save=NewObject<UColdSteelProfileSave>();
        Save->Profile.Items=Profile.Items;Save->Profile.AmmoPouch=Profile.AmmoPouch;
        for(auto& Item:Save->Profile.Items)Item.Cooldown=0.f;
        Save->Profile.ActiveWeaponSlot=Profile.ActiveWeaponSlot;Save->Profile.ActiveProductionTool=Profile.ActiveProductionTool;
        Save->Profile.CampfireInventoryRevision=Profile.CampfireInventoryRevision;
        TArray<uint8> Blob;ColdSteelProfileTransfer::SaveToBlob(Save,Blob);return Blob;
    }
bool AColdSteelPlayerState::RequestInventoryAction(FColdSteelInventoryRequest Request)
{
    auto* PC=Cast<APlayerController>(GetOwner());
    auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    if(GetNetMode()==NM_Standalone||!PC||!PC->IsLocalController()||!PC->GetPawn()||!Model
        ||bInventoryRequestPending||bCampfirePending||(!WeaponLoadoutQueue.IsEmpty()&&Request.Action!=EColdSteelInventoryAction::WeaponLoadout))return false;
    if(TeamTravelId.IsValid()){Model->PostNotice(TEXT("队伍换图"),TEXT("正在保存档案，请稍候"));return false;}
    Request.Sequence=++InventoryRequestSequence;
    if(!Request.Sequence)Request.Sequence=++InventoryRequestSequence;
    Request.Revision=Model->Snapshot().CampfireInventoryRevision;
    Request.Pawn=PC->GetPawn();
    bInventoryRequestPending=true;
    InventoryRequestPawn=PC->GetPawn();
    InventoryReplyIncoming.Reset();InventoryReplyTotal=0;
    PendingInventoryRequest=Request;
    if(HasAuthority()){ServerInventoryAction_Implementation(Request);return true;}
    // Don't allow a pre-transaction snapshot to finish after the item receipt.
    Model->SyncRuntime();
    const auto Baseline=InventoryBaseline(Model->Snapshot());
    const auto Currency=Model->Snapshot();
    const bool TradeReady=Request.Action!=EColdSteelInventoryAction::Shop||(Currency.Souls==ConfirmedSouls&&Currency.ServerSoulCredits==ConfirmedSoulCredits&&Currency.ServerSoulDebits==ConfirmedSoulDebits);
    // Planting consumes the already acknowledged authority inventory. Do not
    // turn this world intent into an owner-provided inventory replacement.
    if(Request.Action==EColdSteelInventoryAction::Planting&&(Baseline.IsEmpty()||Baseline!=AcknowledgedInventoryBaseline))
    {
        bInventoryRequestPending=false;InventoryRequestPawn.Reset();bHasLastSent=false;HeartbeatTimer=0.f;
        Model->PostNotice(TEXT("种植库存正在同步"),TEXT("请等待服务端确认当前库存后重试"));return false;
    }
    const bool AppearanceUploaded=bHasUploadedAppearance&&Currency.PlayerHeadId==UploadedHeadId&&Currency.PlayerHairId==UploadedHairId&&Currency.PlayerFaceCustomization==UploadedFaceCustomization;
    if(TradeReady&&AppearanceUploaded&&!Baseline.IsEmpty()&&Baseline==AcknowledgedInventoryBaseline)
    {
        PendingUpload.Reset();PendingNormBlob.Reset();
        Model->SetCampfireInventoryPending(true);PendingInventoryRequest=Request;
        ServerInventoryAction(Request);return true;
    }
    if(Request.Action==EColdSteelInventoryAction::BowShot)
    {
        bInventoryRequestPending=false;InventoryRequestPawn.Reset();HeartbeatTimer=0.f;
        Model->PostNotice(TEXT("装备正在同步"),TEXT("请稍后重新拉弓"));return false;
    }
    if(!ScratchSave)ScratchSave=NewObject<UColdSteelProfileSave>();
    ScratchSave->Profile=Model->Snapshot();
    PendingUpload.Reset();PendingNormBlob.Reset();
    if(!ColdSteelProfileTransfer::SaveToBlob(ScratchSave,PendingUpload))
    {bInventoryRequestPending=false;InventoryRequestPawn.Reset();return false;}
    PendingUploadHeadId=ScratchSave->Profile.PlayerHeadId;PendingUploadHairId=ScratchSave->Profile.PlayerHairId;PendingUploadFaceCustomization=ScratchSave->Profile.PlayerFaceCustomization;
    PendingUploadGunsmithSequence=LocalGunsmithSequence;
    PendingNormBlob=PendingUpload;PendingUploadId=++UploadCounter;NextChunkIndex=0;
    PendingSuper90Revision=Super90AppliedRevision;PendingUploadPawn=PC->GetPawn();
    PendingPistolAmmoRevision=PistolAppliedAmmoRevision;PendingPistolIntent=PistolControlSequence;
    PendingTotalChunks=FMath::DivideAndRoundUp(PendingUpload.Num(),ProfileChunkSize);
    bInventoryWaitingUpload=true;PendingInventoryRequest=Request;
    Model->SetCampfireInventoryPending(true);
    return true;
}
void AColdSteelPlayerState::SendInventoryBaseline()
{
    if(!ShadowModel)return;
    const auto Blob=InventoryBaseline(ShadowModel->Snapshot());
    FSHAHash Hash;FSHA1::HashBuffer(Blob.GetData(),Blob.Num(),Hash.Hash);
    const auto P=ShadowModel->Snapshot();
    ClientInventoryBaseline(Hash.ToString(),P.Souls,P.ServerSoulCredits,P.ServerSoulDebits);
}
void AColdSteelPlayerState::ClientInventoryBaseline_Implementation(const FString& Digest,int64 Souls,int64 Credits,int64 Debits)
{
    if(bInventoryRequestPending||bCampfirePending)return;
    ConfirmedSouls=Souls;ConfirmedSoulCredits=Credits;ConfirmedSoulDebits=Debits;
    if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
    {
        Model->SyncRuntime();auto Blob=InventoryBaseline(Model->Snapshot());
        FSHAHash Hash;FSHA1::HashBuffer(Blob.GetData(),Blob.Num(),Hash.Hash);
        if(Hash.ToString()==Digest)AcknowledgedInventoryBaseline=MoveTemp(Blob);
    }
}
void AColdSteelPlayerState::DispatchInventoryAfterUpload()
{
    if(!bInventoryWaitingUpload)return;
    bInventoryWaitingUpload=false;
    ServerInventoryAction(PendingInventoryRequest);
}
void AColdSteelPlayerState::ServerWarehouseOpen_Implementation(AColdSteelWarehouseChest* Chest,bool Open)
{
    if(!IsValid(Chest)||Chest->GetWorld()!=GetWorld()||!GetPawn())return;
    if(Open&&!Chest->IsWithinReach(GetPawn()))return;
    Chest->SetOpenFor(GetPawn(),Open);
}

bool AColdSteelPlayerState::HasAuthorityConsumableReservation(const APawn* Pawn) const
{
    const auto* Health=Pawn?Pawn->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
    return HasAuthority()&&Pawn&&Pawn==GetPawn()&&ConsumablePawn.Get()==Pawn&&ConsumableUseId.IsValid()
        &&Health&&!Health->IsDead()&&GetWorld()&&GetWorld()->GetTimeSeconds()<ConsumableExpiresAt;
}

bool AColdSteelPlayerState::CanAuthorityBeginConsumable(const APawn* SourcePawn) const
{
    const auto* Pawn=Cast<AFPSGAMECharacter>(SourcePawn);
    if(!Pawn||Pawn!=GetPawn()||!GetWorld())return false;
    const double Now=GetWorld()->GetTimeSeconds();
    if((GenericLaunchPawn.Get()==Pawn&&Now<GenericLaunchReadyAt)||HasGenericMeleeBusy(Pawn)
        ||(AuthorityShotRecoveryPawn.Get()==Pawn&&Now<AuthorityShotRecoveryUntil))return false;
    // These clocks/receipts exist on authority. Do not consult the remote
    // owner's first-person reload, animation or trigger presentation clocks.
    if(Pawn->IsTraversing()||Pawn->IsDodging()||Pawn->IsSliding()||Pawn->IsSpellGestureBlocking()
        ||IsServerShieldThrowActive(Pawn)
        ||!PendingCastSkill.IsNone()||UppercutActiveSequence||IsQuickCombatExecuting(Pawn)||IsSwordWhirlwindExecuting(Pawn)
        ||(KukriAttack.Pawn.Get()==Pawn&&Now<KukriReadyAt)
        ||(RidgeStrike.Pawn.Get()==Pawn&&Now<RidgeStrike.NextSwingAt)
        ||(Super90Reload.Active&&Super90Reload.Pawn.Get()==Pawn))return false;
    for(const auto& Pair:PistolReloads)if(Pair.Value.Active&&Pair.Value.Pawn.Get()==Pawn)return false;
    return true;
}

void AColdSteelPlayerState::ServerBeginConsumableUse_Implementation(APawn* SourcePawn,FGuid UseId,const FString& Item,FName Definition)
{
    if(!SourcePawn || GetPawn()!=SourcePawn || !UseId.IsValid() || Item.IsEmpty() || Item.Len()>128)return;
    if(!HasAuthority()||UseId==LastConsumableBeginId||HasAuthorityConsumableReservation(SourcePawn)||!CanAuthorityBeginConsumable(SourcePawn))return;
    LastConsumableBeginId=UseId;
    const FString Def=Definition.ToString();
    const auto* Use=SourcePawn->FindComponentByClass<UFPSPotionUseComponent>();
    const auto* Health=SourcePawn->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!Use || !Health || Health->IsDead() || !UFPSPotionUseComponent::IsAnimatedConsumable(Def))return;
    ConsumablePawn=SourcePawn;ConsumableUseId=UseId;ConsumableItem=Item;ConsumableDefinition=Definition;
    ConsumableContactAt=GetWorld()->GetTimeSeconds()+Use->MinimumContactDelay(Def);
    // Bound abandoned intents while allowing profile upload and reliable-channel jitter.
    ConsumableExpiresAt=ConsumableContactAt+60.;
}

void AColdSteelPlayerState::ServerCancelConsumableUse_Implementation(FGuid UseId)
{
    if(UseId==ConsumableUseId)ConsumableUseId.Invalidate();
}

void AColdSteelPlayerState::ServerInventoryAction_Implementation(const FColdSteelInventoryRequest& Request)
{
    auto* PC=Cast<APlayerController>(GetOwner());
    if(!HasAuthority()||!PC||PC->PlayerState!=this||!Request.Sequence
        ||static_cast<int32>(Request.Sequence-LastInventoryRequestSequence)<=0)return;
    LastInventoryRequestSequence=Request.Sequence;
    if(Request.Action==EColdSteelInventoryAction::Consume && Request.ConsumableUseId.IsValid() &&
        Request.ConsumableUseId==ConsumableUseId && ConsumablePawn.Get()==PC->GetPawn() &&
        Request.Pawn==PC->GetPawn() && Request.Item==ConsumableItem)
    {
        const double Remaining=ConsumableContactAt-GetWorld()->GetTimeSeconds();
        if(Remaining>0.)
        {
            // Both RPCs use this PlayerState channel. Network jitter may bunch
            // them together. Settle at the server contact time and recheck state.
            GetWorld()->GetTimerManager().SetTimer(ConsumableContactTimer,
                FTimerDelegate::CreateWeakLambda(this,[this,Request](){ProcessInventoryAction(Request);}),float(Remaining),false);
            return;
        }
    }
    ProcessInventoryAction(Request);
}

void AColdSteelPlayerState::ProcessInventoryAction(const FColdSteelInventoryRequest& Request)
{
    auto* PC=Cast<APlayerController>(GetOwner());
    if(!PC || Request.Sequence!=LastInventoryRequestSequence)return;
    InvalidateTeamTravelReady();
    auto* Pawn=Cast<AFPSGAMECharacter>(PC->GetPawn());
    auto* Model=PC->IsLocalController()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():ShadowModel.Get();
    if(Model)Model->SyncRuntime();
    const auto Before=Model?Model->Snapshot():FColdSteelProfile{};
    FString Reason;bool Success=false;bool RetryLoadout=false;
    const auto* Health=Pawn?Pawn->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
    if(!Pawn||Request.Pawn!=Pawn||!Health||Health->IsDead())Reason=TEXT("角色已变化或无法操作");
    else if(!Model)Reason=TEXT("角色档案正在同步，请稍后重试");
    else if(Model->HasUnconfirmedTransactionSave())Reason=TEXT("交易保存结果待恢复，当前不能继续扣费或领取");
    else if(Request.Revision!=Before.CampfireInventoryRevision)
    {
        RetryLoadout=Request.Action==EColdSteelInventoryAction::WeaponLoadout && Request.Revision<Before.CampfireInventoryRevision;
        Reason=RetryLoadout?TEXT("正在更新库存并继续换装"):TEXT("库存正在更新，请稍后重试");
    }
    else if(Request.Action==EColdSteelInventoryAction::WeaponLoadout)
        Success=CommitWeaponLoadout(Request,*Model,Reason);
    else if(Request.Action==EColdSteelInventoryAction::MountGear)
    {
        if(Request.Mode==TEXT("equip") || Request.Mode==TEXT("remove"))
            Success=Model->ChangeMountGear(Request.MountId,Request.Cell,Request.Item,Request.Mode==TEXT("equip"),Reason);
        else Reason=TEXT("马具操作无效");
    }
    else if(Request.Action==EColdSteelInventoryAction::MountPotion)
        Success=Model->GiveMountPotion(Request.MountId,Request.Item,Reason);
    else if(Request.Action==EColdSteelInventoryAction::MountRelease)
        Success=Model->ReleaseMount(Request.MountId,Reason);
    else if(Request.Action==EColdSteelInventoryAction::Shrine)
    {if(auto* Run=UDungeonRunSubsystem::Get(GetWorld()))Success=Run->ClaimShrine(PC,Request.Target);Reason=Success?TEXT("已获得神像赐福"):TEXT("神龛不可达或已领取");}
    else if(Request.Action==EColdSteelInventoryAction::Shop)
        Success=UColdSteelShopModel::ExecuteNetworkTrade(Model,Request,PC->IsLocalController()?FString():SlotName,Reason);
    else if(Request.Action==EColdSteelInventoryAction::ArtisanLesson)
    {
        const auto* Dialogue=PC->FindComponentByClass<UChapelDialogueComponent>();
        const auto* Chef=Cast<AVillageTavernChef>(Request.Target.Get());
        const auto* Teacher=Cast<AVillageArtisanMerchant>(Request.Target.Get());
        if((!Chef&&!Teacher)||!Dialogue||!Dialogue->CanAcceptArtisanTask(Request.ConversationSession,Request.Target.Get()))
            Reason=TEXT("交谈已结束，请回到师傅身边。");
        else if(!IsGuestInitialized()||SlotName.IsEmpty()||Model->RuntimePawn()!=Pawn)
            Reason=TEXT("角色档案正在同步，请稍后再试。");
        else if(Chef)
            Success=ChefApprenticeship::Accept(Model,SlotName,Reason);
        else
            Success=Teacher->IsCarpenterMerchant()?CarpenterApprenticeship::Accept(Model,SlotName,Reason)
                                               :BlacksmithApprenticeship::Accept(Model,SlotName,Reason);
    }
    else if(Request.Action==EColdSteelInventoryAction::Planting)
    {
        if(auto* Shared=GetWorld()->GetSubsystem<UColdSteelSharedInventorySubsystem>())
            Success=Shared->PlantingAction(Model,PC->IsLocalController()?nullptr:this,Request,Reason);
    }
    else if(Request.Action==EColdSteelInventoryAction::Incinerate)
        Success=ColdSteelIncineratorStorage::ExecuteAuthority(*Model,Request.Target,Request.Item,Request.Mode,
            PC->IsLocalController()?FString():SlotName,Reason);
    else if(Request.Action>=EColdSteelInventoryAction::Harvest)
        Success=ExecuteWorldAction(Request,Model,Reason);
    else if(Request.Action==EColdSteelInventoryAction::Consume)
    {
        const auto* Item=Model->FindItem(Request.Item);
        const bool Animated=Item&&UFPSPotionUseComponent::IsAnimatedConsumable(Item->Definition);
        if(!PC->IsLocalController() && (Animated || Request.ConsumableUseId.IsValid()) &&
            (!Item || !Request.ConsumableUseId.IsValid() || Request.ConsumableUseId!=ConsumableUseId ||
             ConsumablePawn.Get()!=Pawn || ConsumableItem!=Request.Item || ConsumableDefinition!=FName(*Item->Definition) ||
              !HasAuthorityConsumableReservation(Pawn) || !CanAuthorityBeginConsumable(Pawn)))
        {
            Reason=TEXT("使用动作已取消或物品已变化");
        }
        else if(!PC->IsLocalController() && IsServerShieldThrowActive(Pawn))
        {
            Reason=TEXT("盾牌未归手，暂不可使用消耗品");
        }
        else
        {
            Success=Model->UseConsumableAtContact(Request.Item,true);
            Reason=Success?TEXT("已使用物品"):Model->ResultMessage();
        }
    }
    else if(Request.Action==EColdSteelInventoryAction::BowShot)
        Success=ExecuteBowShot(Request,Model,Reason);
    else if(Request.Action==EColdSteelInventoryAction::RecoverArrow)
    {
        if(auto* Arrow=Cast<ABowArrow>(Request.Target))Success=Arrow->TryRecover(Pawn);
        Reason=Success?TEXT("已拾回箭支"):TEXT("箭支不可达或已被拾取");
    }
    else if(Request.Action>=EColdSteelInventoryAction::ContainerOpen&&Request.Action<=EColdSteelInventoryAction::ContainerRetrieveAll)
    {
        if(auto* Shared=GetWorld()->GetSubsystem<UColdSteelSharedInventorySubsystem>())
            Success=Shared->ContainerOperation(Model,PC->IsLocalController()?nullptr:this,Request,Reason);
    }
    else if(Request.Action==EColdSteelInventoryAction::Fountain)
    {
        if(ColdSteelWorldInteraction::IsBlessingFountain(Request.Target)
            &&ColdSteelWorldInteraction::TraceTarget(PC)==Request.Target)
        {
            if(auto* Survival=Pawn->FindComponentByClass<UFPSSurvivalComponent>())
            {
                const auto Previous=Survival->GetState();
                if(Survival->DrinkBlessedWater())
                {
                    Model->SyncRuntime();
                    Success=Model->CommitCampfireState(Model->Snapshot(),TEXT("Inventory"),PC->IsLocalController()?FString():SlotName);
                    if(!Success){Survival->RestoreState(Previous);Model->AdoptNetMirror(Before);}
                }
            }
        }
        Reason=Success?TEXT("清泉赐福：缺水度已补满"):TEXT("泉水不可达或保存失败");
    }
    else if(auto* Shared=GetWorld()->GetSubsystem<UColdSteelSharedInventorySubsystem>())
    {
        auto* Guest=PC->IsLocalController()?nullptr:this;
        switch(Request.Action)
        {
        case EColdSteelInventoryAction::Drop:Success=Shared->Drop(Model,Guest,Request.Item,Reason);break;
        case EColdSteelInventoryAction::Pickup:Success=Shared->Pickup(Model,Guest,Cast<AColdSteelPickup>(Request.Target),false,Reason);break;
        case EColdSteelInventoryAction::PickupNearby:Success=Shared->PickupNearby(Model,Guest,Reason);break;
        default:Reason=TEXT("未知物品操作");break;
        }
    }
    if(!Success&&Request.Action==EColdSteelInventoryAction::BowShot&&Pawn&&Request.Pawn==Pawn)
    {
        // General inventory validation can reject before ExecuteBowShot is reached.
        // Retire the same pawn's preparation and draw on every failed shot.
        if(Request.bIlluminationArrow)if(auto* Light=Pawn->FindComponentByClass<UFPSIlluminationArrowComponent>())Light->ShotCommitted();
        if(Request.ArrowElement!=EArrowElement::None)if(auto* Element=Pawn->FindComponentByClass<UFPSElementalArrowComponent>())Element->ShotRejected();
        if(Request.BowDrawId==BowDrawId)
        {BowDrawStartedAt=-1.;BowDrawPawn.Reset();BowDrawWeapon.Reset();BowDrawId.Invalidate();}
    }
    if(Request.Action==EColdSteelInventoryAction::Consume && Request.ConsumableUseId==ConsumableUseId)ConsumableUseId.Invalidate();
    if(Reason.IsEmpty())Reason=TEXT("物品已变化或当前无法使用");
    const auto After=Model?Model->Snapshot():Before;
    QueueInventoryReply(Request,Success,Reason,Before,After,RetryLoadout);
    if(Success)
    {
        bServerDirty=true;ServerSaveTimer=20.f;
        Pawn->ForceNetUpdate();SendSuper90Ammo();SendPistolAmmo();
    }
    else if(Model){ShadowMirrorTimer=3.f;}
}

void AColdSteelPlayerState::QueueInventoryReply(const FColdSteelInventoryRequest& Request,bool Success,
    const FString& Reason,const FColdSteelProfile& Before,const FColdSteelProfile& After,bool RetryLoadout)
{
    auto* Reply=NewObject<UColdSteelInventoryReply>();
    Reply->Sequence=Request.Sequence;Reply->Revision=After.CampfireInventoryRevision;
    Reply->bRetryLoadoutAfterMirror=RetryLoadout;
    bMirrorAfterLoadoutReply=RetryLoadout;
    Reply->bSuccess=Success;Reply->Message=Reason;Reply->WorldReceipts=After.CampfireWorldReceipts;
    if(Request.Action==EColdSteelInventoryAction::BowShot)
    {
        // A refused shot preserves the last actually earned bonus. The owner
        // receives it explicitly; unchanged replicated bools cannot undo prediction.
        RefreshBowPerfectOwner();Reply->bBowPerfect=bBowPerfectSpeedBonus;
        Reply->bBowPiercing=Success&&bLastBowShotPiercing;
    }
    Reply->FoodClockId=After.FoodClockId;Reply->FoodClockDay=After.FoodClockDay;
    if(Request.Action==EColdSteelInventoryAction::Planting)
        if(auto* Bed=Cast<AVoxelBuildPrefabActor>(Request.Target);Bed&&Bed->GetWorld()==GetWorld())
            if(auto* World=Cast<AVoxelBuildWorld>(Bed->GetOwner()))
                if(auto* Planting=GetGameInstance()->GetSubsystem<UColdSteelPlantingSystem>())
                {Reply->bPlantingView=true;Reply->Planting=Planting->NetworkState(World);}
    if(Request.Action>=EColdSteelInventoryAction::ContainerOpen&&Request.Action<=EColdSteelInventoryAction::ContainerRetrieveAll)
        if(auto* Shared=GetWorld()->GetSubsystem<UColdSteelSharedInventorySubsystem>())
        {
            const auto* OwnerPC=Cast<APlayerController>(GetOwner());
            Shared->FillContainerReply(Request.Target,Reply,OwnerPC?OwnerPC->GetPawn().Get():nullptr);
        }
    Reply->ServerSoulCredits=After.ServerSoulCredits;Reply->ServerSoulDebits=After.ServerSoulDebits;
    Reply->bWorldAction=Request.Action>=EColdSteelInventoryAction::Shrine&&Request.Action<=EColdSteelInventoryAction::Workstation;
    if(Reply->bWorldAction){Reply->DungeonRun=After.DungeonRun;Reply->ForgeJob=After.ForgeJob;Reply->GunAssemblyJob=After.GunAssemblyJob;Reply->WoodworkingJob=After.WoodworkingJob;Reply->AlchemyJob=After.AlchemyJob;Reply->FlourMillJob=After.FlourMillJob;Reply->EnhancementItem=After.EnhancementItem;}
    if(Success)
    {
        for(const auto& Item:After.Items)
        {
            if(Item.Container.StartsWith(TEXT("NetView.")))continue;
            const auto* Old=Before.Items.FindByPredicate([&](const auto& V){return V.InstanceId==Item.InstanceId;});
            if(!Old||!FColdSteelItem::StaticStruct()->CompareScriptStruct(Old,&Item,0))Reply->Changed.Add(Item);
        }
        for(const auto& Item:Before.Items)
            if(!After.Items.ContainsByPredicate([&](const auto& V){return V.InstanceId==Item.InstanceId;}))Reply->Removed.Add(Item.InstanceId);
        for(const auto& Pair:After.AmmoPouch)
        {
            const int64 Delta=Pair.Value-Before.AmmoPouch.FindRef(Pair.Key);
            if(Delta)Reply->PouchDelta.Add(Pair.Key,Delta);
        }
        for(const auto& Pair:Before.AmmoPouch)
            if(!After.AmmoPouch.Contains(Pair.Key)&&Pair.Value)Reply->PouchDelta.Add(Pair.Key,-Pair.Value);
        if(Request.Action==EColdSteelInventoryAction::MountGear || Request.Action==EColdSteelInventoryAction::MountPotion ||
            Request.Action==EColdSteelInventoryAction::MountRelease ||
            (Request.Action==EColdSteelInventoryAction::Shop && Request.Mode==TEXT("stable.buy")))
            Reply->MountPotionRoster=After.MountRoster;
        Reply->bResourcesChanged=Request.Action==EColdSteelInventoryAction::Consume;
        Reply->ManaRestored=FMath::Max(0.f,After.Mana-Before.Mana);
        if(Request.Action==EColdSteelInventoryAction::BowShot)Reply->ElementManaSpent=FMath::Max(0.f,Before.Mana-After.Mana);
        if(Request.Action==EColdSteelInventoryAction::BowShot&&Request.bIlluminationArrow)
        {
            Reply->bIlluminationArrow=true;
            Reply->ElementCooldown=After.IlluminationArrowCooldownDuration;Reply->ElementCooldownEnd=GetWorld()->GetTimeSeconds()+After.IlluminationArrowCooldown;
        }
        if(Request.Action==EColdSteelInventoryAction::BowShot&&ElementalArrow::IsElement(Request.ArrowElement))
        {
            const auto* GS=GetWorld()->GetGameState();
            const double Now=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
            Reply->ArrowElement=Request.ArrowElement;
            Reply->ElementCooldown=Request.ArrowElement==EArrowElement::Fire?After.FireballCooldownDuration:Request.ArrowElement==EArrowElement::Ice?After.IceSpikeCooldownDuration:After.LightningCooldownDuration;
            const float Remaining=Request.ArrowElement==EArrowElement::Fire?After.FireballCooldown:Request.ArrowElement==EArrowElement::Ice?After.IceSpikeCooldown:After.LightningCooldown;
            Reply->ElementCooldownEnd=Now+Remaining;
            const bool bFusedFire=Request.ArrowElement!=EArrowElement::Fire&&After.FireballCooldown>Before.FireballCooldown+KINDA_SMALL_NUMBER;
            const bool bFusedIce=Request.ArrowElement!=EArrowElement::Ice&&After.IceSpikeCooldown>Before.IceSpikeCooldown+KINDA_SMALL_NUMBER;
            const bool bFusedLightning=Request.ArrowElement!=EArrowElement::Lightning&&After.LightningCooldown>Before.LightningCooldown+KINDA_SMALL_NUMBER;
            if(bFusedFire||bFusedIce||bFusedLightning)
            {
                Reply->bTriElementFused=true;
                Reply->FireCooldown=After.FireballCooldownDuration;
                Reply->FireCooldownEnd=Now+After.FireballCooldown;
                Reply->IceCooldown=After.IceSpikeCooldownDuration;
                Reply->IceCooldownEnd=Now+After.IceSpikeCooldown;
                Reply->LightningCooldown=After.LightningCooldownDuration;
                Reply->LightningCooldownEnd=Now+After.LightningCooldown;
            }
        }
        if(Request.Action==EColdSteelInventoryAction::BowShot||Request.Action==EColdSteelInventoryAction::Harvest)Reply->StaminaSpent=FMath::Max(0.f,Before.Stamina-After.Stamina);
        Reply->bEquipmentChanged=Request.Action==EColdSteelInventoryAction::WeaponLoadout||Before.ActiveWeaponSlot!=After.ActiveWeaponSlot||Before.ActiveProductionTool!=After.ActiveProductionTool;
        Reply->ActiveWeaponSlot=After.ActiveWeaponSlot;Reply->ActiveProductionTool=After.ActiveProductionTool;
    }
    InventoryReplyOutgoing.Reset();InventoryReplyChunk=0;ReplySequence=Request.Sequence;
    if(auto* PC=Cast<APlayerController>(GetOwner());PC&&PC->IsLocalController())
    {
        bInventoryRequestPending=false;
        if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
        {Model->ApplyNetworkContainerView(Reply,Request.Target);
         if(!Success||Request.Action!=EColdSteelInventoryAction::ContainerOpen||Request.Count!=-1)
             Model->PostNotice(Request.Action==EColdSteelInventoryAction::Building?TEXT("建造"):TEXT("物品操作"),Reason);}
        if(Request.Mode.StartsWith(TEXT("enhancement.")))GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>()->NetworkFinished(Success,Reason);
        if(Request.Action==EColdSteelInventoryAction::Shop)GetGameInstance()->GetSubsystem<UColdSteelShopModel>()->NetworkTradeFinished(Success,Reason);
        if(Request.Action==EColdSteelInventoryAction::Planting)
            GetGameInstance()->GetSubsystem<UColdSteelPlantingSystem>()->NetworkFinished(Request,Success,Reason,InventoryRequestPawn.Get());
        InventoryRequestPawn.Reset();return;
    }
    if(!ColdSteelProfileTransfer::SaveToBlob(Reply,InventoryReplyOutgoing))
    {
        // An unrepresentable receipt must not strand the owning UI's pending lock.
        Reply->Changed.Reset();Reply->Removed.Reset();Reply->PouchDelta.Reset();Reply->ContainerItems.Reset();Reply->bContainerView=false;
        Reply->Planting={};Reply->bPlantingView=false;
        Reply->bSuccess=false;Reply->bResourcesChanged=false;
        Reply->Message=TEXT("操作结果等待完整档案同步");
        ColdSteelProfileTransfer::SaveToBlob(Reply,InventoryReplyOutgoing);
        ShadowMirrorTimer=3.f;
    }
    TickInventoryReply();
}

void AColdSteelPlayerState::TickInventoryReply()
{
    if(InventoryReplyOutgoing.IsEmpty())return;
    auto* PC=Cast<APlayerController>(GetOwner());
    UNetConnection* Connection=PC?PC->GetNetConnection():nullptr;
    if(!Connection||!Connection->IsNetReady())return;
    const double Now=GetWorld()->GetRealTimeSeconds();
    const double Rate=FMath::Min(16.*1024.,double(Connection->CurrentNetSpeed)*.2);
    if(Rate<=0.||Now-LastInventoryReplyAt<(ProfileChunkSize+256.)/Rate)return;
    const int32 Total=FMath::DivideAndRoundUp(InventoryReplyOutgoing.Num(),ProfileChunkSize);
    const int32 Start=InventoryReplyChunk*ProfileChunkSize;
    TArray<uint8> Chunk;
    Chunk.Append(InventoryReplyOutgoing.GetData()+Start,FMath::Min(ProfileChunkSize,InventoryReplyOutgoing.Num()-Start));
    ClientInventoryReplyChunk(ReplySequence,InventoryReplyChunk,Total,Chunk);
    LastInventoryReplyAt=Now;
    if(++InventoryReplyChunk==Total)
    {
        InventoryReplyOutgoing.Reset();
        if(bMirrorAfterLoadoutReply)
        {
            // Both messages use the same reliable actor channel. Release the owner inventory
            // lock with the rejection before transmitting the baseline for its retry.
            bMirrorAfterLoadoutReply=false;
            bForceOwnerMirror=true;
            ShadowMirrorTimer=3.f;
        }
    }
}

void AColdSteelPlayerState::ClientInventoryReplyChunk_Implementation(uint32 Sequence,int32 Index,int32 Total,const TArray<uint8>& Chunk)
{
    if(!bInventoryRequestPending||Sequence!=InventoryRequestSequence||Total<=0||Total>ColdSteelProfileTransfer::MaxChunks
        ||Index<0||Index>=Total||Chunk.IsEmpty()||Chunk.Num()>ProfileChunkSize)return;
    if(Index==0){InventoryReplyIncoming.Reset();InventoryReplyTotal=Total;}
    if(Total!=InventoryReplyTotal||Index*ProfileChunkSize!=InventoryReplyIncoming.Num())return;
    InventoryReplyIncoming.Append(Chunk);
    if(Index+1!=Total)return;
    auto* Reply=NewObject<UColdSteelInventoryReply>();
    const bool Decoded=ColdSteelProfileTransfer::BlobToSaveObject(InventoryReplyIncoming,Reply)&&Reply->Sequence==Sequence;
    InventoryReplyIncoming.Reset();bInventoryRequestPending=bInventoryWaitingUpload=false;
    if(PendingInventoryRequest.Action==EColdSteelInventoryAction::WeaponLoadout && !WeaponLoadoutQueue.IsEmpty()
        && WeaponLoadoutPawn.IsValid() && WeaponLoadoutPawn==InventoryRequestPawn)
    {
        if(Decoded && Reply->bRetryLoadoutAfterMirror)
            LoadoutWaitRevision=Reply->Revision;
        else
            WeaponLoadoutQueue.RemoveAt(0);
    }
    bool OwnerAppliedReceipt=false;
    if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
    {
        Model->SetCampfireInventoryPending(false);
        const bool Applied=Decoded&&(!Reply->bSuccess||Model->ApplyNetworkInventoryReply(Reply,InventoryRequestPawn.Get()));
        OwnerAppliedReceipt=Applied&&Reply->bSuccess;
        if(PendingInventoryRequest.Action==EColdSteelInventoryAction::ArtisanLesson)
            if(auto* PC=Cast<APlayerController>(GetOwner()))
                if(auto* Dialogue=PC->FindComponentByClass<UChapelDialogueComponent>())
                    Dialogue->FinishArtisanInventoryRequest(PendingInventoryRequest.ConversationSession,OwnerAppliedReceipt,
                        Applied?Reply->Message:TEXT("材料正在与主机同步，请稍后查看背包。"));
        if(PendingInventoryRequest.Action==EColdSteelInventoryAction::Consume && InventoryRequestPawn.IsValid() &&
            InventoryRequestPawn.Get()==GetPawn())
            if(auto* Use=InventoryRequestPawn->FindComponentByClass<UFPSPotionUseComponent>())
                Use->ReceiveContactResult(PendingInventoryRequest.ConsumableUseId,Decoded&&Reply->bSuccess);
        if(Decoded&&Reply->bPlantingView)
            GetGameInstance()->GetSubsystem<UColdSteelPlantingSystem>()->ApplyNetworkState(GetWorld(),Reply->Planting);
        if(PendingInventoryRequest.Action==EColdSteelInventoryAction::Planting)
            GetGameInstance()->GetSubsystem<UColdSteelPlantingSystem>()->NetworkFinished(PendingInventoryRequest,Decoded&&Reply->bSuccess&&Applied,
                Decoded&&Applied?Reply->Message:TEXT("种植结果正在重新同步"),InventoryRequestPawn.Get());
        if(PendingInventoryRequest.Mode.StartsWith(TEXT("alchemy.")))
            GetGameInstance()->GetSubsystem<UColdSteelAlchemySystem>()->NetworkFinished(PendingInventoryRequest.Mode,Decoded&&Reply->bSuccess&&Applied,
                Decoded&&Applied?Reply->Message:TEXT("炼药结果正在重新同步"));
        if(PendingInventoryRequest.Mode.StartsWith(TEXT("wood.")))
            GetGameInstance()->GetSubsystem<UWoodworkingSystem>()->NetworkTransactionFinished(PendingInventoryRequest.Mode,Decoded&&Reply->bSuccess&&Applied,
                Decoded&&Applied?Reply->Message:TEXT("工件结算正在重新同步"),InventoryRequestPawn.IsValid()&&InventoryRequestPawn.Get()==GetPawn());
        if(InventoryRequestPawn.IsValid()&&InventoryRequestPawn.Get()==GetPawn())
        {
            const bool Confirmed=Decoded&&Reply->bSuccess&&Applied;
            const FString Result=Decoded&&Applied?Reply->Message:TEXT("制作结果正在重新同步，请稍候");
            if(PendingInventoryRequest.Mode.StartsWith(TEXT("assembly.")))
                GetGameInstance()->GetSubsystem<UGunAssemblySystem>()->OnNetworkResult.Broadcast(PendingInventoryRequest.Mode,Confirmed,Result);
            if(PendingInventoryRequest.Mode.StartsWith(TEXT("enhancement.")))
                GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>()->NetworkFinished(Confirmed,Result);
            if(PendingInventoryRequest.Mode==TEXT("craft"))
                GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>()->OnNetworkResult.Broadcast(PendingInventoryRequest.Definition,Confirmed,Result);
            if(PendingInventoryRequest.Mode.StartsWith(TEXT("mill.")))
                if(auto* Mill=GetGameInstance()->GetSubsystem<UFlourMillingSystem>())
                    Mill->OnNetworkResult.Broadcast(PendingInventoryRequest.Mode,Confirmed,Result);
        }
        if(PendingInventoryRequest.Action==EColdSteelInventoryAction::Shop)
            GetGameInstance()->GetSubsystem<UColdSteelShopModel>()->NetworkTradeFinished(OwnerAppliedReceipt,
                Decoded&&Applied?Reply->Message:TEXT("交易结果等待档案同步"));
        if(Applied&&Reply->bSuccess)AcknowledgedInventoryBaseline=InventoryBaseline(Model->Snapshot());
        else AcknowledgedInventoryBaseline.Reset();
        const bool InitialOpen=PendingInventoryRequest.Action==EColdSteelInventoryAction::ContainerOpen&&PendingInventoryRequest.Count==0;
        if(Decoded&&InventoryRequestPawn.Get()==GetPawn()&&(InitialOpen||Model->bWarehouseOpen))
            Model->ApplyNetworkContainerView(Reply,PendingInventoryRequest.Target);
        const bool QuietSwitch=PendingInventoryRequest.Action==EColdSteelInventoryAction::WeaponLoadout && PendingInventoryRequest.Item.IsEmpty();
        if(PendingInventoryRequest.Action==EColdSteelInventoryAction::Shrine && Applied && Reply->bSuccess)
        {
            if(const auto* Run=UDungeonRunSubsystem::Get(GetWorld()); Run && !Run->GetShrineName().IsEmpty())
            {
                const FString NoticeTitle=Run->GetShrineBlessingName().IsEmpty()
                    ? Run->GetShrineName()
                    : FString::Printf(TEXT("%s · %s"),*Run->GetShrineName(),*Run->GetShrineBlessingName());
                Model->PostNotice(NoticeTitle,Run->GetShrineDescription(),TEXT("✦"),3.6f,EColdSteelNoticeTone::Success);
            }
            else
            {
                Model->PostNotice(TEXT("神像赐福"),Reply->Message,TEXT("✦"),3.6f,EColdSteelNoticeTone::Success);
            }
        }
        else if(!Applied||!Reply->bSuccess||(!QuietSwitch&&(PendingInventoryRequest.Action!=EColdSteelInventoryAction::ContainerOpen||PendingInventoryRequest.Count!=-1)))
            Model->PostNotice(PendingInventoryRequest.Action==EColdSteelInventoryAction::Building?TEXT("建造"):TEXT("联机物品操作"),
                Applied?Reply->Message:TEXT("结果正在重新同步"));
    }
    if(OwnerAppliedReceipt)AcknowledgeInventoryProfile();else {bHasLastSent=false;HeartbeatTimer=0.f;}
    if(PendingInventoryRequest.Action==EColdSteelInventoryAction::BowShot)
        if(auto* ShotPawn=InventoryRequestPawn.Get())
        {
            if(Decoded&&ShotPawn==GetPawn())if(auto* Bow=ShotPawn->FindComponentByClass<UBowWeaponComponent>())
                Bow->ConfirmNetworkRelease(PendingInventoryRequest.Item,PendingInventoryRequest.BowDrawId,
                    Reply->bSuccess,Reply->bBowPerfect,Reply->bBowPiercing);
            if(PendingInventoryRequest.bIlluminationArrow)if(auto* Light=ShotPawn->FindComponentByClass<UFPSIlluminationArrowComponent>())Light->ResolveShotReply();
            if(PendingInventoryRequest.ArrowElement!=EArrowElement::None)if(auto* Element=ShotPawn->FindComponentByClass<UFPSElementalArrowComponent>())Element->ResolveShotReply();
        }
    InventoryRequestPawn.Reset();
}
void AColdSteelPlayerState::ClientContainerInvalidated_Implementation(AActor* Target)
{
    if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
        if(Model->NetworkContainerAnchor.Get()==Target&&Model->bWarehouseOpen)bContainerNeedsRefresh=true;
}
void AColdSteelPlayerState::TickContainerRefresh()
{
    if(!bContainerNeedsRefresh||bInventoryRequestPending||bCampfirePending)return;
    auto* PC=Cast<APlayerController>(GetOwner());
    auto* Model=PC&&PC->IsLocalController()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    if(!Model||!Model->bWarehouseOpen){bContainerNeedsRefresh=false;return;}
    if(Model->RequestContainerOperation(uint8(EColdSteelInventoryAction::ContainerOpen)))bContainerNeedsRefresh=false;
}
