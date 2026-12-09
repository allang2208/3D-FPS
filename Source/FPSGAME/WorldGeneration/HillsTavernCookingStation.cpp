#include "HillsTavernCookingStation.h"

#include "TemperateHillsWorld.h"
#include "../Building/VoxelBuildTypes.h"
#include "../Building/VoxelBuildWorld.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "TimerManager.h"

namespace
{
const FSoftObjectPath CookingBenchMeshPath(TEXT("/Game/Building/CookingWorkbench20261207/Meshes/SM_CookingWorkbench_V2.SM_CookingWorkbench_V2"));
}

AHillsTavernCookingStation::AHillsTavernCookingStation()
{
    bAlwaysRelevant = true;
}

void AHillsTavernCookingStation::AddAssetPaths(TArray<FSoftObjectPath>& Out)
{
    Out.AddUnique(CookingBenchMeshPath);
}

FTransform AHillsTavernCookingStation::GetStationTransform(const AActor& TavernShell)
{
    // HallRoadR3: placed flush against the East stone pier (X=509.5..609.1, Y=345.2..565.5, clear of both East windows & FirewoodRack),
    // front working side (-Y local) facing West (-X) into the open kitchen floor (yaw=-90 deg).
    const bool bRefit = TavernShell.ActorHasTag(TEXT("VillageTavern.HallRoadR3"));
    const FVector LocalPos = bRefit ? FVector(561., 455., -2.0) : FVector(337., 335., -1.3);
    const FRotator LocalRot = bRefit ? FRotator(0., -90., 0.) : FRotator(0., 0., 0.);
    return FTransform(LocalRot, LocalPos) * TavernShell.GetActorTransform();
}

FIntVector AHillsTavernCookingStation::StationCell() const
{
    const FVector Grid = GetActorLocation() / 20.;
    return FIntVector(FMath::FloorToInt(Grid.X), FMath::FloorToInt(Grid.Y), FMath::FloorToInt(Grid.Z));
}

void AHillsTavernCookingStation::BeginPlay()
{
    Super::BeginPlay();
    BindVillage();
}

void AHillsTavernCookingStation::BindVillage()
{
    if (!Hills.IsValid())
    {
        for (TActorIterator<ATemperateHillsWorld> It(GetWorld()); It; ++It)
        {
            Hills = *It;
            break;
        }
    }
    if (HasAuthority() && !Cast<AVoxelBuildWorld>(GetOwner()))
    {
        for (TActorIterator<AVoxelBuildWorld> It(GetWorld()); It; ++It)
        {
            if (It->IsReady())
            {
                SetOwner(*It);
                break;
            }
        }
    }
    ApplyVillageState();
    if (Hills.IsValid() && Cast<AVoxelBuildWorld>(GetOwner()))
        GetWorldTimerManager().ClearTimer(BindTimer);
    else
        GetWorldTimerManager().SetTimer(BindTimer, this, &AHillsTavernCookingStation::BindVillage, 1.f, false);
}

bool AHillsTavernCookingStation::IsSceneStationAvailable() const
{
    return Hills.IsValid() && Hills->IsTavernRepaired() && PrefabId() == VoxelCookingBenchId && !IsFalling();
}

void AHillsTavernCookingStation::RefreshStation()
{
    const bool bAvailable = IsSceneStationAvailable();
    SetActorHiddenInGame(!bAvailable);
    SetActorEnableCollision(bAvailable);
    if (auto* Building = Cast<AVoxelBuildWorld>(GetOwner()))
    {
        if (bAvailable) Building->RegisterSceneStation(this);
        else Building->UnregisterSceneStation(this);
    }
}

void AHillsTavernCookingStation::ApplyVillageState()
{
    if (HasAuthority() && Hills.IsValid() && GetOwner())
    {
        const bool bRepaired = Hills->IsTavernRepaired();
        const FName DesiredId = bRepaired ? VoxelCookingBenchId : NAME_None;
        const FIntVector WorkbenchCell = StationCell();
        auto* Mesh = Cast<UStaticMesh>(CookingBenchMeshPath.TryLoad());
        if (Mesh && (PrefabId() != DesiredId || AnchorCell() != WorkbenchCell || NetMesh != Mesh))
        {
            Configure(DesiredId, WorkbenchCell, 0, Mesh, nullptr, nullptr);
            ForceNetUpdate();
        }
    }
    RefreshStation();
}

void AHillsTavernCookingStation::OnRep_Configuration()
{
    Super::OnRep_Configuration();
    RefreshStation();
}

void AHillsTavernCookingStation::OnRep_Owner()
{
    Super::OnRep_Owner();
    if (HasActorBegunPlay()) BindVillage();
}

void AHillsTavernCookingStation::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(BindTimer);
    if (auto* Building = Cast<AVoxelBuildWorld>(GetOwner()))
        Building->UnregisterSceneStation(this);
    Super::EndPlay(Reason);
}
