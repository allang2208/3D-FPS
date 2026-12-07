#include "FacilityQuickEntry.h"
#include "AuthoredDungeonGenerator.h"
#include "DungeonRoomGate.h"
#include "DungeonRoomSubsystem.h"
#include "DungeonRunSubsystem.h"
#include "DungeonStorageCabinet.h"
#include "../UI/TransitLoadingSubsystem.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/Level.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"

namespace FacilityQuickEntry
{
namespace
{
TAutoConsoleVariable<int32> ProgressiveEntry(TEXT("fps.Dungeon.ProgressiveEntry"),1,
    TEXT("Allow the fixed workshop entrance to open during the first standalone quick facility build."));
const FName FixedRevision(TEXT("original_workshop_shrine_entry_20261008"));

bool HasBlockingMesh(const UStaticMeshComponent* Mesh,ECollisionChannel Channel)
{
    return Mesh && Mesh->GetStaticMesh() && Mesh->IsRegistered() && Mesh->IsVisible() &&
        !Mesh->bHiddenInGame && Mesh->IsPhysicsStateCreated() && Mesh->IsQueryCollisionEnabled() &&
        Mesh->GetCollisionResponseToChannel(Channel)==ECR_Block;
}

bool FixedShellReady(const ULevel& Level,FName ConnectorPackage)
{
    static const FName Surfaces[]={
        TEXT("SourceLabel:DGN_AV2_MainCorridor_Floor"), TEXT("SourceLabel:DGN_AV2_Workshop_Floor"),
        TEXT("SourceLabel:DGN_AV2_Dogleg_Floor"), TEXT("SourceLabel:DGN_AV2_EndStairs"),
        TEXT("SourceLabel:DGN_AV2_EndLanding_Floor"), TEXT("SourceLabel:DGN_AV2_Corridor_North"),
        TEXT("SourceLabel:DGN_AV2_Corridor_South")};
    uint32 Found=0;
    bool bCabinet=false,bConnector=false;
    for(const AActor* Actor:Level.Actors)
    {
        if(!IsValid(Actor)||Actor->IsHidden()||!Actor->GetActorEnableCollision()||!Actor->ActorHasTag(FixedRevision))continue;
        if(const auto* Cabinet=Cast<ADungeonStorageCabinet>(Actor))
        {
            bCabinet|=Cabinet->ActorHasTag(TEXT("DungeonStart.Warehouse")) && Cabinet->IsActionable() &&
                HasBlockingMesh(Cabinet->CabinetMesh,ECC_Visibility);
            continue;
        }
        const auto* Structure=Cast<AStaticMeshActor>(Actor);
        const auto* Mesh=Structure?Structure->GetStaticMeshComponent():nullptr;
        if(!HasBlockingMesh(Mesh,ECC_Pawn))continue;
        bConnector|=Mesh->GetStaticMesh()->GetOutermost()->GetFName()==ConnectorPackage;
        for(int32 I=0;I<UE_ARRAY_COUNT(Surfaces);++I)
            if(Actor->ActorHasTag(Surfaces[I]))Found|=1u<<I;
    }
    return bCabinet && bConnector && Found==((1u<<UE_ARRAY_COUNT(Surfaces))-1);
}

bool HasFixedFloor(ACharacter& Pawn)
{
    const auto* Movement=Pawn.GetCharacterMovement();
    const auto* Capsule=Pawn.GetCapsuleComponent();
    if(!Movement||!Capsule||!Capsule->IsRegistered()||!Capsule->IsQueryCollisionEnabled())return false;
    const FVector Foot=Pawn.GetActorLocation()-FVector::UpVector*Capsule->GetScaledCapsuleHalfHeight();
    FHitResult Hit;
    const FCollisionQueryParams Params(SCENE_QUERY_STAT(FacilityFixedFloor),false,&Pawn);
    return Pawn.GetWorld()->LineTraceSingleByChannel(Hit,Foot+FVector::UpVector*Movement->MaxStepHeight,
        Foot-FVector::UpVector*(Movement->MaxStepHeight+5.),ECC_Pawn,Params) &&
        Hit.GetActor() && Hit.GetActor()->ActorHasTag(FixedRevision) && Movement->IsWalkable(Hit);
}
}

bool IsSelected(const AAuthoredDungeonGenerator* Generator)
{
    const UWorld* World=Generator?Generator->GetWorld():nullptr;
    if(!World||!World->IsGameWorld()||IsRunningCommandlet()||World->GetNetMode()!=NM_Standalone||
        Generator->GetLevel()!=World->PersistentLevel||ProgressiveEntry.GetValueOnGameThread()==0)return false;
    const auto* Instance=World->GetGameInstance();
    const auto* Loading=Instance?Instance->GetSubsystem<UTransitLoadingSubsystem>():nullptr;
    return Loading && !Loading->IsCompletePreloadSelected() && Instance->GetNumLocalPlayers()==1 &&
        UGameplayStatics::GetCurrentLevelName(World,true)==TEXT("L_Dungeon_Randomized");
}

bool WantsRegionalAssembly(const AAuthoredDungeonGenerator* Generator)
{
    if(!Generator || IsRunningCommandlet() || ProgressiveEntry.GetValueOnGameThread()==0)return false;
    const UWorld* World=Generator->GetWorld();
    if(!World || !World->IsGameWorld() || !UDungeonRoomSubsystem::IsDungeonActor(Generator))return false;
    const UGameInstance* Instance=World->GetGameInstance();
    const auto* Loading=Instance?Instance->GetSubsystem<UTransitLoadingSubsystem>():nullptr;
    if(World->GetNetMode()==NM_DedicatedServer)return true;
    // A room host prepares the region for other players even if its own player chose full loading.
    if(World->GetNetMode()==NM_ListenServer && UDungeonRoomSubsystem::Supports(World))return true;
    return Loading && !Loading->IsCompletePreloadSelected();
}

bool FEntrance::TryOpen(AAuthoredDungeonGenerator& Generator,UTransitLoadingSubsystem& Loading)
{
    const double Now=FPlatformTime::Seconds();
    if(!bEnabled || Now<NextAttempt)return false;
    NextAttempt=Now+.25;
    Status=TEXT("waiting_for_input_handoff");
    if(!Loading.CanReleaseFixedDungeonEntrance())return false;
    UWorld* World=Generator.GetWorld();
    auto* Pawn=UGameplayStatics::GetPlayerCharacter(World,0);
    const auto* Run=UDungeonRunSubsystem::Get(World);
    Status=TEXT("waiting_for_fixed_spawn");
    if(!Pawn || !Pawn->HasActorBegunPlay() || !IsSelected(&Generator) || !Run || Run->IsRunActive() ||
        !Bounds.IsInsideOrOn(Pawn->GetActorLocation()) ||
        FVector::DotProduct(Pawn->GetActorLocation()-Socket,Outward)>=-Pawn->GetCapsuleComponent()->GetScaledCapsuleRadius() ||
        !HasFixedFloor(*Pawn))return false;
    if(!Gate.IsValid())
    {
        Status=TEXT("waiting_for_fixed_shell_and_storage");
        if(!FixedShellReady(*Generator.GetLevel(),ConnectorPackage))return false;
        // Reuse the cooked combat grille only when its native kit is already resident.
        Status=TEXT("waiting_for_grille");
        if(!ADungeonRoomGate::StaticClass()->GetDefaultObject(false))return false;
        FActorSpawnParameters Spawn;Spawn.Owner=&Generator;Spawn.OverrideLevel=Generator.GetLevel();
        Spawn.ObjectFlags|=RF_Transient;Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        auto* Barrier=World->SpawnActor<ADungeonRoomGate>(ADungeonRoomGate::StaticClass(),Socket,Outward.Rotation(),Spawn);
        if(!Barrier)return false;
        FDungeonRunDoor Door;Door.FloorCenter=Socket;Door.OutwardNormal=Outward;
        Door.Width=Opening.X;Door.Height=Opening.Y;
        Gate=Barrier;
        if(!Barrier->Configure(Door) || Barrier->IsSweepOccupied(Pawn)){Close();return false;}
        Barrier->SetOpenFraction(0.f);Barrier->SetEncounterLocked(true);
    }
    // Body registration can span frames. Keep the same gate until the physics scene sees it.
    Status=TEXT("waiting_for_grille_collision");
    const FVector Waist=Socket+FVector::UpVector*(Opening.Y*.45);
    FHitResult Hit;
    if(!World->LineTraceSingleByChannel(Hit,Waist-Outward*100.,Waist+Outward*100.,ECC_Pawn) || Hit.GetActor()!=Gate.Get())
        return false;
    Occupant=Pawn;LastFloorLocation=Pawn->GetActorLocation();
    bOpen=true;OpenedAt=Now;Status=TEXT("playable");
    Loading.ReleaseFixedDungeonEntrance();
    return true;
}

bool FEntrance::Maintain(AAuthoredDungeonGenerator& Generator)
{
    ACharacter* Pawn=Occupant.Get();
    if(!Pawn || !Gate.IsValid() || UGameplayStatics::GetPlayerCharacter(Generator.GetWorld(),0)!=Pawn)return false;
    const FVector Here=Pawn->GetActorLocation();
    const double FromDoor=FVector::DotProduct(Here-Socket,Outward);
    if(!Bounds.IsInsideOrOn(Here) || FromDoor>0.)
    {
        Pawn->GetCharacterMovement()->StopMovementImmediately();
        return Pawn->TeleportTo(LastFloorLocation,Pawn->GetActorRotation()) &&
            Bounds.IsInsideOrOn(Pawn->GetActorLocation()) &&
            FVector::DotProduct(Pawn->GetActorLocation()-Socket,Outward)<=0.;
    }
    const auto& Floor=Pawn->GetCharacterMovement()->CurrentFloor;
    const auto* Support=Floor.HitResult.GetActor();
    if(FromDoor<-Pawn->GetCapsuleComponent()->GetScaledCapsuleRadius() && Pawn->GetCharacterMovement()->IsMovingOnGround() && Floor.IsWalkableFloor() &&
        Support && Support->ActorHasTag(FixedRevision))LastFloorLocation=Here;
    return true;
}

void FEntrance::Close()
{
    if(auto* Barrier=Gate.Get())Barrier->Destroy();
    Gate.Reset();Occupant.Reset();bOpen=false;bEnabled=false;
}
}
