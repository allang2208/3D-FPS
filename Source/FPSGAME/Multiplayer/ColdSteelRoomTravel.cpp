#include "ColdSteelPlayerState.h"
#include "ColdSteelAuthorityContext.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../UI/TransitLoadingSubsystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../FPSGAMEPlayerController.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"

void AColdSteelPlayerState::ClientBeginRoomEntry_Implementation(FGuid Token,FGuid Instance,APawn* Pawn)
{
    if(!Token.IsValid()||!Instance.IsValid())return;
    RoomTransferToken=Token;RoomTransferInstance=Instance;RoomTransferPawn=Pawn;bRoomEntryAckSent=false;
    bRoomFailureSent=false;AdmittedRoomToken.Invalidate();AdmittedRoomInstance.Invalidate();NextRoomReadinessAt=0.;
    if(auto* PC=Cast<AFPSGAMEPlayerController>(GetOwner())){PC->CloseExpedition();PC->CloseWoodworking();}
    if(auto* Loading=GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>())
        Loading->BeginRoomTransition(
            FSimpleDelegate::CreateWeakLambda(this,[this,Token](){ServerCancelRoomEntry(Token);}),
            UDungeonRoomSubsystem::HostedDungeonMapName(GetWorld()));
}
void AColdSteelPlayerState::TickRoomEntry()
{
    auto* PC=Cast<APlayerController>(GetOwner());
    if(!PC||!PC->IsLocalController()||(!RoomTransferToken.IsValid()&&!AdmittedRoomToken.IsValid()))return;
    const double Now=GetWorld()->GetRealTimeSeconds();
    if(Now<NextRoomReadinessAt)return;
    NextRoomReadinessAt=Now+.1;
    auto* Room=UDungeonRoomSubsystem::Get(GetWorld());
    if(!Room)return;
    const bool bAdmitted=AdmittedRoomToken.IsValid();
    const FGuid Token=bAdmitted?AdmittedRoomToken:RoomTransferToken;
    const FGuid Instance=bAdmitted?AdmittedRoomInstance:RoomTransferInstance;
    const auto State=Room->LocalReadiness(Instance);
    if(State==EDungeonRoomReadiness::Failed)
    {
        if(!bRoomFailureSent){bRoomFailureSent=true;ServerFinishRoomLoading(Token,Instance,false);}
        return;
    }
    if(bAdmitted)
    {
        if(State==EDungeonRoomReadiness::Complete)
        {
            AdmittedRoomToken.Invalidate();AdmittedRoomInstance.Invalidate();
            ServerFinishRoomLoading(Token,Instance,true);
        }
        return;
    }
    if(bRoomEntryAckSent)return;
    if(!RoomTransferPawn.IsValid()||RoomTransferPawn.Get()!=GetPawn())
    {bRoomEntryAckSent=true;ServerCancelRoomEntry(RoomTransferToken);return;}
    const auto* Loading=GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();
    const bool bFull=Loading&&Loading->IsCompletePreloadSelected();
    if(State==EDungeonRoomReadiness::Complete||(!bFull&&State==EDungeonRoomReadiness::Arrival))
    {bRoomEntryAckSent=true;ServerRoomEntryReady(Token,Instance,GetPawn(),bFull);}
}
void AColdSteelPlayerState::ServerRoomEntryReady_Implementation(FGuid Token,FGuid Instance,APawn* Pawn,bool bCompletePreload)
{
    if(auto* Room=UDungeonRoomSubsystem::Get(GetWorld()))Room->AcknowledgeEntry(this,Token,Instance,Pawn,bCompletePreload);
}
void AColdSteelPlayerState::ServerFinishRoomLoading_Implementation(FGuid Token,FGuid Instance,bool bSucceeded)
{
    if(auto* Room=UDungeonRoomSubsystem::Get(GetWorld()))Room->FinishClientLoading(this,Token,Instance,bSucceeded);
}
void AColdSteelPlayerState::ServerCancelRoomEntry_Implementation(FGuid Token)
{
    if(auto* Room=UDungeonRoomSubsystem::Get(GetWorld()))Room->CancelEntry(this,Token);
}
void AColdSteelPlayerState::ClientFinishRoomEntry_Implementation(FGuid Token,bool Dungeon,const FString& Reason)
{
    // Listen authority clears its pending token before dispatching this local RPC.
    if(RoomTransferToken.IsValid()&&Token!=RoomTransferToken)return;
    if(Dungeon&&Reason.IsEmpty())
    {
        AdmittedRoomToken=Token;AdmittedRoomInstance=RoomTransferInstance;NextRoomReadinessAt=0.;
    }
    RoomTransferToken.Invalidate();RoomTransferInstance.Invalidate();RoomTransferPawn.Reset();bRoomEntryAckSent=false;
    bInDungeonRoom=Dungeon;
    if(auto* Loading=GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>())
    {if(Reason.IsEmpty())Loading->FinishRoomTransition();else Loading->CancelTransition();}
    if(auto* Room=UDungeonRoomSubsystem::Get(GetWorld()))Room->RefreshPresentation();
    if(!Reason.IsEmpty())if(auto* M=ColdSteelAuthority::Model(this))M->PostNotice(TEXT("出征未完成"),Reason);
}
void AColdSteelPlayerState::ClientRoomRegionChanged_Implementation(bool Dungeon,const FString& Reason)
{
    AdmittedRoomToken.Invalidate();AdmittedRoomInstance.Invalidate();bRoomFailureSent=false;
    bInDungeonRoom=Dungeon;
    if(auto* Room=UDungeonRoomSubsystem::Get(GetWorld()))Room->RefreshPresentation();
    if(!Reason.IsEmpty())
    {
        if(auto* PC=Cast<AFPSGAMEPlayerController>(GetOwner()))PC->CloseGameMenu();
        if(auto* M=ColdSteelAuthority::Model(this))M->PostNotice(TEXT("地牢返程"),Reason);
    }
}
void AColdSteelPlayerState::ClientTeamTravelFinished_Implementation(FGuid TravelId)
{
    if(TeamTravelId.IsValid()&&TeamTravelId!=TravelId)return;
    TeamTravelId.Invalidate();TeamDestination.Reset();TeamOptions.Reset();TeamTravelEntrance.Reset();
    bTravelFlush=bTravelReady=bTravelNeedsFreshUpload=false;
    bTeamReturnUnclaimedConfirmed=bTeamReturnCompletionStaged=false;
}
void AColdSteelPlayerState::FinishTravelBatch(FGuid Id)
{
    if(!HasAuthority())return;
    for(TActorIterator<AColdSteelPlayerState> It(GetWorld());It;++It)if(It->TeamTravelId==Id)
    {
        It->ClientTeamTravelFinished(Id);
        It->TeamTravelId.Invalidate();It->TeamDestination.Reset();It->TeamOptions.Reset();It->TeamTravelEntrance.Reset();
        It->bTravelFlush=It->bTravelReady=It->bTravelNeedsFreshUpload=false;
        It->bTeamReturnUnclaimedConfirmed=It->bTeamReturnCompletionStaged=false;
    }
}
