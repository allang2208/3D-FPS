#include "DungeonRoomSubsystem.h"
#include "AuthoredDungeonGenerator.h"
#include "MineCavernDungeonGenerator.h"
#include "MineCavernProgressionSubsystem.h"
#include "DungeonRunSubsystem.h"
#include "../WorldGeneration/ForestVillageMap.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../SceneTestPortal.h"
#include "Engine/Level.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"

ADungeonRoomState::ADungeonRoomState()
{
    bReplicates=true;bAlwaysRelevant=true;SetNetUpdateFrequency(2.f);
}
void ADungeonRoomState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);DOREPLIFETIME(ADungeonRoomState,Instance);
}
void ADungeonRoomState::OnRep_Instance()
{
    if(auto* Room=UDungeonRoomSubsystem::Get(GetWorld()))Room->ApplyInstance(this);
}
UDungeonRoomSubsystem* UDungeonRoomSubsystem::Get(const UWorld* World)
{
    return Supports(World)?World->GetSubsystem<UDungeonRoomSubsystem>():nullptr;
}
bool UDungeonRoomSubsystem::Supports(const UWorld* World)
{
    if(!World||!World->IsGameWorld()||World->GetNetMode()==NM_Standalone)return false;
    const FString Level=UGameplayStatics::GetCurrentLevelName(World,true);
    return Level==TEXT("DayNight_Lighting")||Level==ForestVillageMap::Name;
}
bool UDungeonRoomSubsystem::IsMineCavernHost(const UWorld* World)
{
    return Supports(World)&&UGameplayStatics::GetCurrentLevelName(World,true)==ForestVillageMap::Name;
}
FString UDungeonRoomSubsystem::HostedDungeonMapPackage(const UWorld* World)
{
    return IsMineCavernHost(World)
        ?TEXT("/Game/GameMaps/Design/L_QuarryCavern_Subject")
        :TEXT("/Game/GameMaps/L_Dungeon_Randomized");
}
FString UDungeonRoomSubsystem::HostedDungeonMapName(const UWorld* World)
{
    return IsMineCavernHost(World)
        ?TEXT("L_QuarryCavern_Subject")
        :TEXT("L_Dungeon_Randomized");
}
FString UDungeonRoomSubsystem::HostReturnLabel(const UWorld* World)
{
    return IsMineCavernHost(World)?TEXT("温带丘陵"):TEXT("主神空间");
}
bool UDungeonRoomSubsystem::IsDungeonPawn(const APawn* Pawn)
{
    if(!Pawn)return false;
    if(Supports(Pawn->GetWorld()))
    {
        const auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>();
        return PS?PS->bInDungeonRoom:IsDungeonActor(Pawn);
    }
    const FString Map=UGameplayStatics::GetCurrentLevelName(Pawn,true);
    return Map==TEXT("L_Dungeon_Randomized")||Map==TEXT("L_QuarryCavern_Subject");
}
bool UDungeonRoomSubsystem::IsDungeonActor(const AActor* Actor)
{
    if(!Actor)return false;
    if(!Supports(Actor->GetWorld()))
    {
        const FString Map=UGameplayStatics::GetCurrentLevelName(Actor,true);
        return Map==TEXT("L_Dungeon_Randomized")||Map==TEXT("L_QuarryCavern_Subject");
    }
    // The package predicate works during streamed actors' BeginPlay, before GetLoadedLevel is published.
    const auto* Level=Actor->GetLevel();
    return Level&&Level!=Actor->GetWorld()->PersistentLevel
        &&Level->GetOutermost()->GetName().Contains(TEXT("SessionDungeon_"));
}
FString UDungeonRoomSubsystem::LogicalMap(const AActor* Actor)
{
    if(!Actor)return FString();
    const bool bInDungeon=Cast<APawn>(Actor)?IsDungeonPawn(Cast<APawn>(Actor)):IsDungeonActor(Actor);
    if(bInDungeon&&Supports(Actor->GetWorld()))return HostedDungeonMapName(Actor->GetWorld());
    return UGameplayStatics::GetCurrentLevelName(Actor,true);
}
FString UDungeonRoomSubsystem::SceneActorKey(const AActor* Actor)
{
    if(!Actor)return FString();
    if(Supports(Actor->GetWorld())&&IsDungeonActor(Actor))
        return UWorld::RemovePIEPrefix(Actor->GetLevel()->GetOutermost()->GetName())+TEXT(":")+Actor->GetName();
    return Actor->GetName();
}
bool UDungeonRoomSubsystem::IsTickable() const
{
    return !IsTemplate()&&Supports(GetWorld())&&Super::IsTickable();
}
TStatId UDungeonRoomSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(DungeonRoom,STATGROUP_Tickables); }
bool UDungeonRoomSubsystem::HasInstance() const { return RoomState&&RoomState->Instance.IsValid(); }
bool UDungeonRoomSubsystem::HasOccupants() const
{
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(const auto* PC=It->Get())if(const auto* PS=PC->GetPlayerState<AColdSteelPlayerState>();PS&&PS->bInDungeonRoom)return true;
    return false;
}
void UDungeonRoomSubsystem::ApplyInstance(ADungeonRoomState* State)
{
    if(!Supports(GetWorld())||!State)return;
    RoomState=State;
    FGuid Desired=State->Instance;
    const bool bClient=GetWorld()->GetNetMode()==NM_Client;
    if(bClient && Desired.IsValid())
    {
        // Replication of the room descriptor and the owner's entry RPC use different actor
        // channels. Reconcile both here, including a restored occupant without a pending RPC.
        bool bWanted=false;
        for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        {
            const auto* PC=It->Get();
            const auto* PS=PC&&PC->IsLocalController()?PC->GetPlayerState<AColdSteelPlayerState>():nullptr;
            if(PS && (PS->bInDungeonRoom || (PS->RoomTransferToken.IsValid() && PS->RoomTransferInstance==Desired)))
            {bWanted=true;break;}
        }
        if(!bWanted)Desired.Invalidate();
    }
    if(LoadedInstance==Desired)return;
    if(Streaming)
    {
        Streaming->SetShouldBeVisible(false);Streaming->SetShouldBeLoaded(false);
        Streaming->SetIsRequestingUnloadAndRemoval(true);Retiring.Add(Streaming);Streaming=nullptr;
    }
    CachedGenerator.Reset();CachedMineGenerator.Reset();ArrivalCells.Reset();InventoryRunId.Reset();Admitted.Reset();
    LoadedInstance.Invalidate();bLoadFailed=false;
    if(bClient && Desired.IsValid())
    {
        Retiring.RemoveAll([](const auto& Level){return !Level.IsValid()||Level->GetLevelStreamingState()==ELevelStreamingState::Removed;});
        // Rapid re-entry can request the identical deterministic package name before its
        // previous streaming object leaves this world. The room tick retries after removal.
        if(!Retiring.IsEmpty())return;
    }
    LoadedInstance=Desired;
    if(!LoadedInstance.IsValid())return;
    bool Loaded=false;
    Streaming=ULevelStreamingDynamic::LoadLevelInstance(this,HostedDungeonMapPackage(GetWorld()),
        DungeonOffset(),FRotator::ZeroRotator,Loaded,TEXT("SessionDungeon_")+LoadedInstance.ToString(EGuidFormats::Digits));
    bLoadFailed=!Loaded||!Streaming;
}
AAuthoredDungeonGenerator* UDungeonRoomSubsystem::Generator() const
{
    if(!Streaming||!Streaming->GetLoadedLevel())return nullptr;
    if(auto* G=CachedGenerator.Get();G&&G->GetLevel()==Streaming->GetLoadedLevel())return G;
    for(AActor* Actor:Streaming->GetLoadedLevel()->Actors)
        if(auto* G=Cast<AAuthoredDungeonGenerator>(Actor)){CachedGenerator=G;return G;}
    return nullptr;
}
AMineCavernDungeonGenerator* UDungeonRoomSubsystem::MineGenerator() const
{
    if(!Streaming||!Streaming->GetLoadedLevel())return nullptr;
    if(auto* G=CachedMineGenerator.Get();G&&G->GetLevel()==Streaming->GetLoadedLevel())return G;
    for(AActor* Actor:Streaming->GetLoadedLevel()->Actors)
        if(auto* G=Cast<AMineCavernDungeonGenerator>(Actor)){CachedMineGenerator=G;return G;}
    return nullptr;
}
bool UDungeonRoomSubsystem::LocalAssemblyReady(FGuid Instance) const
{
    return LocalReadiness(Instance)==EDungeonRoomReadiness::Complete;
}
EDungeonRoomReadiness UDungeonRoomSubsystem::LocalReadiness(FGuid Instance) const
{
    if(!Instance.IsValid()||Instance!=LoadedInstance||!RoomState||Instance!=RoomState->Instance)return EDungeonRoomReadiness::Loading;
    if(bLoadFailed||(Streaming&&Streaming->GetLevelStreamingState()==ELevelStreamingState::FailedToLoad))return EDungeonRoomReadiness::Failed;
    if(!Streaming||!Streaming->IsLevelVisible())return EDungeonRoomReadiness::Loading;
    if(IsMineCavernHost(GetWorld()))
    {
        const auto* MG=MineGenerator();
        if(!MG||!MG->HasActorBegunPlay())return EDungeonRoomReadiness::Loading;
        if(MG->HasCavernAssemblyFailed())return EDungeonRoomReadiness::Failed;
        return MG->IsCavernAssemblyReady()?EDungeonRoomReadiness::Complete:EDungeonRoomReadiness::Loading;
    }
    const auto* G=Generator();
    if(!G||!G->HasActorBegunPlay())return EDungeonRoomReadiness::Loading;
    if(!G->NetworkFailure.IsEmpty()||G->ActorHasTag(TEXT("DungeonAssembly.Failed")))return EDungeonRoomReadiness::Failed;
    const auto* Run=UDungeonRunSubsystem::Get(GetWorld());
    if(!Run||!Run->IsRunActive()||!Run->IsBoundTo(G)||Run->RunId()!=G->NetworkRunId)return EDungeonRoomReadiness::Loading;
    if(G->ActorHasTag(TEXT("DungeonAssembly.Ready")))return EDungeonRoomReadiness::Complete;
    return G->IsFacilityArrivalReady()?EDungeonRoomReadiness::Arrival:EDungeonRoomReadiness::Loading;
}
ULevel* UDungeonRoomSubsystem::ReadyDungeonLevel() const
{
    // MapLevel checks the run's bound generator directly during position sampling.
    return RoomState && LoadedInstance.IsValid() && RoomState->Instance==LoadedInstance && Streaming && Streaming->IsLevelVisible()
        ? Streaming->GetLoadedLevel() : nullptr;
}
bool UDungeonRoomSubsystem::QueueEntry(const TArray<AColdSteelPlayerState*>& Players,FString& Reason)
{
    if(GetWorld()->GetNetMode()==NM_Client||Players.IsEmpty())return false;
    if(HasInstance()&&!HasOccupants()&&Pending.IsEmpty())
    {
        ReleaseInstance();
        if(HasInstance()){Reason=TEXT("上一轮地牢库存清理尚未保存，请稍后重试");return false;}
    }
    Retiring.RemoveAll([](const auto& Level){return !Level.IsValid()||Level->GetLevelStreamingState()==ELevelStreamingState::Removed;});
    if(!Retiring.IsEmpty()){Reason=TEXT("上一轮地牢正在释放，请稍后再次出征");return false;}
    if(!RoomState)
    {
        FActorSpawnParameters Params;Params.OverrideLevel=GetWorld()->PersistentLevel;
        RoomState=GetWorld()->SpawnActor<ADungeonRoomState>(ADungeonRoomState::StaticClass(),FTransform::Identity,Params);
    }
    if(!RoomState){Reason=TEXT("无法建立地牢区域");return false;}
    for(auto* PS:Players)
    {
        if(!PS||!PS->GetPawn()||PS->bInDungeonRoom||PS->RoomTransferToken.IsValid())
        {Reason=TEXT("出征角色已变化，请重新发起");return false;}
    }
    if(!RoomState->Instance.IsValid())RoomState->Instance=FGuid::NewGuid();
    for(auto* PS:Players)
    {
        FEntry Entry;Entry.Player=PS;Entry.Pawn=PS->GetPawn();Entry.Token=FGuid::NewGuid();Entry.Started=GetWorld()->GetRealTimeSeconds();
        Pending.Add(Entry);PS->RoomTransferToken=Entry.Token;
        // A returning guest may have unloaded this same instance while another player stayed.
        PS->LastDungeonLayoutSentRunId.Reset();
        PS->WorldSnapshotAt=0.;
        ReturnPositions.Add(PS,PS->GetPawn()->GetActorTransform());
        PS->ClientBeginRoomEntry(Entry.Token,RoomState->Instance,PS->GetPawn());
    }
    RoomState->ForceNetUpdate();ApplyInstance(RoomState);return true;
}
void UDungeonRoomSubsystem::AcknowledgeEntry(AColdSteelPlayerState* Player,FGuid Token,FGuid Instance,APawn* Pawn,bool bCompletePreload)
{
    if(GetWorld()->GetNetMode()==NM_Client||!RoomState||Instance!=RoomState->Instance)return;
    for(auto& Entry:Pending)
        if(!Entry.Ready&&Entry.Player==Player&&Entry.Token==Token&&Entry.Pawn==Pawn&&Player->GetPawn()==Pawn)
        {Entry.Ready=true;Entry.bCompletePreload=bCompletePreload;return;}
}
void UDungeonRoomSubsystem::FinishClientLoading(AColdSteelPlayerState* Player,FGuid Token,FGuid Instance,bool bSucceeded)
{
    if(GetWorld()->GetNetMode()==NM_Client||!Player||!HasInstance()||Instance!=LoadedInstance||!Token.IsValid())return;
    if(auto* Active=Admitted.Find(Player);Active&&Active->Token==Token)
    {
        if(bSucceeded&&!Active->bReturnRequested)Admitted.Remove(Player);
        else if(!bSucceeded)Active->bReturnRequested=true;
        return;
    }
    if(!bSucceeded)
        for(int32 I=Pending.Num()-1;I>=0;--I)
            if(Pending[I].Player==Player&&Pending[I].Token==Token)
            {FinishEntry(I,FString::Printf(TEXT("本机地牢准备失败，你仍在%s"),*HostReturnLabel(GetWorld())));return;}
}
void UDungeonRoomSubsystem::CancelEntry(AColdSteelPlayerState* Player,FGuid Token)
{
    if(GetWorld()->GetNetMode()==NM_Client)return;
    for(int32 I=Pending.Num()-1;I>=0;--I)if(Pending[I].Player==Player&&Pending[I].Token==Token)
        FinishEntry(I,FString::Printf(TEXT("已取消出征，你仍在%s"),*HostReturnLabel(GetWorld())));
}
bool UDungeonRoomSubsystem::FindSpawn(bool Dungeon,APawn* Pawn,FTransform& Out) const
{
    const ULevel* Expected=Dungeon?ReadyDungeonLevel():GetWorld()->PersistentLevel.Get();
    if(!Expected)return false;
    const auto* Character=Cast<ACharacter>(Pawn);
    for(TActorIterator<APlayerStart> It(GetWorld());It;++It)
    {
        if(Dungeon?It->GetLevel()!=Expected:IsDungeonActor(*It))continue;
        const FVector Start=It->GetActorLocation();const FRotator Facing=It->GetActorRotation();
        if(!Pawn){Out=FTransform(Facing,Start);return true;}
        const int32 Candidates=Character?17:1;
        for(int32 I=0;I<Candidates;++I)
        {
            FVector Point=Start;
            if(I)
            {
                const double Angle=UE_PI*.25*((I-1)%8);
                const double Spacing=(Character->GetCapsuleComponent()->GetScaledCapsuleRadius()*2.+10.)*(1+(I-1)/8);
                Point+=FVector(FMath::Cos(Angle)*Spacing,FMath::Sin(Angle)*Spacing,0.);
            }
            if(!GetWorld()->FindTeleportSpot(Pawn,Point,Facing))continue;
            if((Dungeon||I>0)&&Character)
            {
                const FVector Feet=Point-FVector::UpVector*Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
                const FVector Step=FVector::UpVector*(Character->GetCharacterMovement()->MaxStepHeight+5.);
                FHitResult Hit;
                if(!GetWorld()->LineTraceSingleByChannel(Hit,Feet+Step,Feet-Step,ECC_Pawn,
                    FCollisionQueryParams(SCENE_QUERY_STAT(DungeonRoomEntryFloor),false,Pawn)) ||
                    !Hit.GetActor()||(Dungeon?Hit.GetActor()->GetLevel()!=Expected:IsDungeonActor(Hit.GetActor()))||Cast<APawn>(Hit.GetActor())||
                    !Character->GetCharacterMovement()->IsWalkable(Hit))continue;
            }
            Out=FTransform(Facing,Point);return true;
        }
    }
    if(Dungeon&&IsMineCavernHost(GetWorld()))
    {
        if(const auto* MG=MineGenerator())
        {
            FTransform CampSpawn;
            if(MG->GetCavernCampGoddessRespawnTransform(CampSpawn))
            {
                FVector Point=CampSpawn.GetLocation();
                if(!Pawn||GetWorld()->FindTeleportSpot(Pawn,Point,CampSpawn.Rotator()))
                {
                    Out=FTransform(CampSpawn.Rotator(),Point);
                    return true;
                }
            }
            FVector Fallback=MG->GetMapEntryPosition()+FVector(0.,0.,96.);
            if(!Pawn||GetWorld()->FindTeleportSpot(Pawn,Fallback,FRotator::ZeroRotator))
            {
                Out=FTransform(FRotator::ZeroRotator,Fallback);
                return true;
            }
        }
    }
    return false;
}
bool UDungeonRoomSubsystem::MovePlayer(AColdSteelPlayerState* PS,const FTransform& Destination)
{
    auto* Pawn=PS?PS->GetPawn():nullptr;
    auto* PC=PS?Cast<APlayerController>(PS->GetOwner()):nullptr;
    if(!Pawn||!PC||!Pawn->TeleportTo(Destination.GetLocation(),Destination.Rotator()))return false;
    if(auto* Character=Cast<ACharacter>(Pawn))Character->GetCharacterMovement()->StopMovementImmediately();
    PC->SetControlRotation(Destination.Rotator());PC->ClientSetLocation(Pawn->GetActorLocation(),Destination.Rotator());
    Pawn->ForceNetUpdate();return true;
}
void UDungeonRoomSubsystem::FinishEntry(int32 Index,const FString& Reason)
{
    const FEntry Entry=Pending[Index];Pending.RemoveAt(Index);
    if(auto* PS=Entry.Player.Get())
    {
        PS->RoomTransferToken.Invalidate();
        if(!PS->bInDungeonRoom)ReturnPositions.Remove(PS);
        PS->ClientFinishRoomEntry(Entry.Token,PS->bInDungeonRoom,Reason);
    }
}
bool UDungeonRoomSubsystem::MoveToHub(AColdSteelPlayerState* PS)
{
    APawn* Pawn=PS->GetPawn();
    if(!Pawn)return false;
    if(const auto* Saved=ReturnPositions.Find(PS))
    {
        FVector Point=Saved->GetLocation();
        if(GetWorld()->FindTeleportSpot(Pawn,Point,Saved->Rotator())&&MovePlayer(PS,FTransform(Saved->Rotator(),Point)))return true;
    }
    FTransform Target;
    return FindSpawn(false,Pawn,Target)&&MovePlayer(PS,Target);
}
void UDungeonRoomSubsystem::CacheArrivalCells(const UDungeonRunSubsystem& Run)
{
    if(!ArrivalCells.IsEmpty())return;
    if(Run.StartRoomBounds().IsValid)ArrivalCells.Add(Run.StartRoomBounds());
    for(const auto& Node:Run.AllNodes())
    {
        if(Node.Module!=TEXT("FacilityEntrancePassage")&&Node.Module!=TEXT("FacilityReceptionHall")&&Node.Module!=TEXT("FacilityTransit"))continue;
        if(!Node.Cells.IsEmpty())ArrivalCells.Append(Node.Cells);
        else if(Node.Volume.IsValid)ArrivalCells.Add(Node.Volume);
    }
}
void UDungeonRoomSubsystem::RecoverFailedPlayers(bool bInstanceFailed)
{
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
    {
        auto* PC=It->Get();auto* PS=PC?PC->GetPlayerState<AColdSteelPlayerState>():nullptr;
        if(!PS||!PS->bInDungeonRoom)continue;
        auto* Entry=Admitted.Find(PS);
        APawn* Pawn=PS->GetPawn();
        if(bInstanceFailed||(Entry&&Entry->bReturnRequested))
        {
            // Without a pawn, clearing membership makes the pending respawn use the hub.
            if(Pawn&&!MoveToHub(PS))continue;
            PS->bInDungeonRoom=false;PS->ForceNetUpdate();
            Admitted.Remove(PS);ReturnPositions.Remove(PS);
            PS->ClientRoomRegionChanged(false,FString::Printf(TEXT("地牢装配失败，已返回%s。"),*HostReturnLabel(GetWorld())));
            continue;
        }
        // A fast authority can finish the deep rooms before this particular guest.
        if(!Entry||!Pawn||ArrivalCells.IsEmpty())continue;
        const FVector Here=Pawn->GetActorLocation();
        if(!ArrivalCells.ContainsByPredicate([&Here](const FBox& Box){return Box.ComputeSquaredDistanceToPoint(Here)<=FMath::Square(25.);}))
        {
            if(!MovePlayer(PS,Entry->LastWalkable))
            {
                FTransform Spawn;
                if(FindSpawn(true,Pawn,Spawn))MovePlayer(PS,Spawn);
            }
        }
        else if(const auto* Character=Cast<ACharacter>(Pawn);Character&&Character->GetCharacterMovement()->IsMovingOnGround())
            Entry->LastWalkable=Pawn->GetActorTransform();
    }
}
bool UDungeonRoomSubsystem::ReturnPlayer(AColdSteelPlayerState* PS,AActor* Entrance,bool Confirm,FString& Reason)
{
    auto* Portal=Cast<ASceneTestPortal>(Entrance);
    if(GetWorld()->GetNetMode()==NM_Client||!PS||!PS->bInDungeonRoom||!Portal
        ||!IsDungeonActor(Portal)||!Portal->IsWithinInteractionRange(PS->GetPawn()))
    {Reason=TEXT("请靠近地牢返程入口重试");return false;}
    if(IsMineCavernHost(GetWorld()))
    {
        if(!MoveToHub(PS)){Reason=FString::Printf(TEXT("%s落点暂时被占用，请稍后重试"),*HostReturnLabel(GetWorld()));return false;}
        Admitted.Remove(PS);ReturnPositions.Remove(PS);
        PS->bInDungeonRoom=false;PS->ForceNetUpdate();PS->ClientRoomRegionChanged(false,FString());
        if(!HasOccupants()&&Pending.IsEmpty())ReleaseInstance();
        return true;
    }
    auto* Run=UDungeonRunSubsystem::Get(GetWorld());
    const bool Final=Portal->ActorHasTag(TEXT("DungeonFinalReturn"));
    if(Final&&(!Run||!Run->CanUseFinalReturn())){Reason=TEXT("尚未击败最终首领");return false;}
    if(Final&&!PS->bClaimedFinalDungeonTreasure&&!Confirm){Reason=TEXT("你尚未领取奖励，请确认后离开");return false;}
    auto* Model=ColdSteelAuthority::ForPawn(PS->GetPawn());
    if(!Model){Reason=TEXT("个人档案尚未就绪");return false;}
    const FTransform Previous=PS->GetPawn()->GetActorTransform();
    if(!MoveToHub(PS)){Reason=TEXT("主神空间落点暂时被占用，请稍后重试");return false;}
    const bool WasCompleted=Model->Snapshot().DungeonRun.bCompleted;
    auto* ReturnPC=Cast<APlayerController>(PS->GetOwner());
    if(Final&&(!Run->CompletePlayerReturn(Model)||(!(ReturnPC&&ReturnPC->IsLocalController())&&!PS->SaveShadowToHostDisk())))
    {
        auto Restored=Model->Snapshot();Restored.DungeonRun.bCompleted=WasCompleted;Model->CommitState(MoveTemp(Restored));
        if(ReturnPC&&!ReturnPC->IsLocalController())PS->SaveShadowToHostDisk();
        PS->GetPawn()->TeleportTo(Previous.GetLocation(),Previous.Rotator(),false,true);
        if(ReturnPC)ReturnPC->ClientSetLocation(Previous.GetLocation(),Previous.Rotator());
        Reason=TEXT("个人通关记录保存失败，已保留在地牢");return false;
    }
    Admitted.Remove(PS);ReturnPositions.Remove(PS);
    PS->bInDungeonRoom=false;PS->ForceNetUpdate();PS->ClientRoomRegionChanged(false,FString());
    if(!HasOccupants()&&Pending.IsEmpty())ReleaseInstance();
    return true;
}
void UDungeonRoomSubsystem::ReleaseInstance()
{
    if(!RoomState||!RoomState->Instance.IsValid())return;
    if(GetWorld()->GetRealTimeSeconds()<RetireRetryAt)return;
    RetireRetryAt=GetWorld()->GetRealTimeSeconds()+5.;
    const auto* Run=UDungeonRunSubsystem::Get(GetWorld());
    if(auto* Shared=GetWorld()->GetSubsystem<UColdSteelSharedInventorySubsystem>();
        Shared&&!Shared->RetireDungeonInventory(Run&&Run->IsRunActive()?Run->RunId():InventoryRunId))return;
    RoomState->Instance.Invalidate();RoomState->ForceNetUpdate();ApplyInstance(RoomState);
    ReturnPositions.Reset();
}
void UDungeonRoomSubsystem::Tick(float DeltaTime)
{
    Accumulator+=DeltaTime;if(Accumulator<.1f)return;Accumulator=0.f;
    RefreshPresentation();
    if(GetWorld()->GetNetMode()==NM_Client)
    {
        if(RoomState)ApplyInstance(RoomState);
        return;
    }
    const EDungeonRoomReadiness Local=LocalReadiness(LoadedInstance);
    const bool Failed=Local==EDungeonRoomReadiness::Failed;
    if(Failed||!Admitted.IsEmpty())RecoverFailedPlayers(Failed);
    for(int32 I=Pending.Num()-1;I>=0;--I)
    {
        const FEntry Entry=Pending[I];auto* PS=Entry.Player.Get();auto* Pawn=Entry.Pawn.Get();
        const auto* Health=Pawn?Pawn->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
        if(!PS||!Cast<APlayerController>(PS->GetOwner())||!Pawn||Pawn!=PS->GetPawn()||!Health||Health->IsDead())
        {FinishEntry(I,TEXT("角色已变化或正在重生，出征已取消"));continue;}
        if(Failed||GetWorld()->GetRealTimeSeconds()-Entry.Started>240.)
        {FinishEntry(I,Failed?FString::Printf(TEXT("地牢准备失败，你仍在%s"),*HostReturnLabel(GetWorld())):TEXT("地牢准备超时，请重新出征"));continue;}
        if(!Entry.Ready||(Local!=EDungeonRoomReadiness::Complete&&(Entry.bCompletePreload||Local!=EDungeonRoomReadiness::Arrival)))continue;
        FTransform Spawn;
        if(!FindSpawn(true,Pawn,Spawn)){FinishEntry(I,TEXT("地牢入口暂时没有安全落点"));continue;}
        auto* Model=ColdSteelAuthority::ForPawn(Pawn);
        if(!Model){FinishEntry(I,TEXT("个人档案尚未就绪"));continue;}
        if(PS->InventoryRequestPending())continue;
        if(Model->HasUnconfirmedTransactionSave())
        {FinishEntry(I,TEXT("物品交易保存尚待恢复，出征已取消"));continue;}
        if(IsMineCavernHost(GetWorld()))
        {
            if(!MovePlayer(PS,Spawn)){FinishEntry(I,TEXT("地牢入口被占用，请重新出征"));continue;}
            const auto* MG=MineGenerator();
            PS->bInDungeonRoom=true;
            InventoryRunId=MG?MG->GetMapRunId():FString();
            Admitted.Add(PS,FAdmittedPlayer{Entry.Token,Pawn->GetActorTransform(),false});
            PS->ForceNetUpdate();FinishEntry(I,FString());
            continue;
        }
        auto* Run=UDungeonRunSubsystem::Get(GetWorld());
        if(!Run){FinishEntry(I,TEXT("个人档案尚未就绪"));continue;}
        const FTransform PreviousLocation=Pawn->GetActorTransform();
        if(!MovePlayer(PS,Spawn)){FinishEntry(I,TEXT("地牢入口被占用，请重新出征"));continue;}
        const auto PreviousRun=Model->Snapshot().DungeonRun;
        PS->bInDungeonRoom=true;
        Run->EnsurePlayerRun(Model);
        auto* PC=Cast<APlayerController>(PS->GetOwner());
        if(Model->Snapshot().DungeonRun.RunId!=Run->RunId()||(!(PC&&PC->IsLocalController())&&!PS->SaveShadowToHostDisk()))
        {
            PS->bInDungeonRoom=false;
            auto Restored=Model->Snapshot();Restored.DungeonRun=PreviousRun;
            Model->CommitState(MoveTemp(Restored));
            // The pawn left this exact hub transform earlier in this same game-thread call.
            Pawn->TeleportTo(PreviousLocation.GetLocation(),PreviousLocation.Rotator(),false,true);
            if(PC){PC->SetControlRotation(PreviousLocation.Rotator());PC->ClientSetLocation(Pawn->GetActorLocation(),PreviousLocation.Rotator());}
            FinishEntry(I,TEXT("个人地牢记录保存失败，你仍在主神空间"));continue;
        }
        PS->bClaimedFinalDungeonTreasure=Model->Snapshot().DungeonRun.Claimed.Contains(TEXT("FinalTreasure.Taken"));
        InventoryRunId=Run->RunId();
        CacheArrivalCells(*Run);
        Admitted.Add(PS,FAdmittedPlayer{Entry.Token,Pawn->GetActorTransform(),false});
        PS->ForceNetUpdate();FinishEntry(I,FString());
    }
    if(Pending.IsEmpty()&&!HasOccupants())ReleaseInstance();
}
void UDungeonRoomSubsystem::Deinitialize()
{
    RestoreEnvironment();Pending.Reset();ReturnPositions.Reset();Super::Deinitialize();
}
