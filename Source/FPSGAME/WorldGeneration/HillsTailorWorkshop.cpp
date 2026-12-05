#include "HillsTailorWorkshop.h"

#include "TemperateHillsWorld.h"
#include "../Building/VoxelBuildTypes.h"
#include "../Building/VoxelBuildWorld.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "TimerManager.h"

namespace
{
const FSoftObjectPath TailorBenchMeshPath(TEXT("/Game/Building/TailoringWorkbench20261204/Meshes/SM_TailoringWorkbench.SM_TailoringWorkbench"));
}

AHillsTailorWorkshop::AHillsTailorWorkshop()
{
    bAlwaysRelevant = true;
}

FTransform AHillsTailorWorkshop::GetStationTransform(const AActor& TailorShopSite)
{
    // 1F South-West workshop alcove: back shelf hugs solid rear wall (Y=900), open L-bay faces sunlit W1S window & showroom!
    return FTransform(FRotator(0., 180., 0.), FVector(-268., 756., 0.)) * TailorShopSite.GetActorTransform();
}

FIntVector AHillsTailorWorkshop::StationCell() const
{
    const FVector Grid = GetActorLocation() / 20.;
    return FIntVector(FMath::FloorToInt(Grid.X), FMath::FloorToInt(Grid.Y), FMath::FloorToInt(Grid.Z));
}

void AHillsTailorWorkshop::BeginPlay()
{
    Super::BeginPlay();
    BindVillage();
}

void AHillsTailorWorkshop::BindVillage()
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
        GetWorldTimerManager().SetTimer(BindTimer, this, &AHillsTailorWorkshop::BindVillage, 1.f, false);
}

bool AHillsTailorWorkshop::IsSceneStationAvailable() const
{
    return Hills.IsValid() && Hills->IsTailorShopRepaired() && PrefabId() == VoxelTailoringBenchId && !IsFalling();
}

void AHillsTailorWorkshop::RefreshStation()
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

void AHillsTailorWorkshop::ApplyVillageState()
{
    if (HasAuthority() && Hills.IsValid() && GetOwner())
    {
        const bool bRepaired = Hills->IsTailorShopRepaired();
        const FName DesiredId = bRepaired ? VoxelTailoringBenchId : NAME_None;
        const FIntVector WorkbenchCell = StationCell();
        auto* Mesh = Cast<UStaticMesh>(TailorBenchMeshPath.TryLoad());
        if (Mesh && (PrefabId() != DesiredId || AnchorCell() != WorkbenchCell || NetMesh != Mesh))
        {
            Configure(DesiredId, WorkbenchCell, 0, Mesh, nullptr, nullptr);
            ForceNetUpdate();
        }
    }
    RefreshStation();
}

void AHillsTailorWorkshop::OnRep_Configuration()
{
    Super::OnRep_Configuration();
    RefreshStation();
}

void AHillsTailorWorkshop::OnRep_Owner()
{
    Super::OnRep_Owner();
    if (HasActorBegunPlay()) BindVillage();
}

void AHillsTailorWorkshop::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(BindTimer);
    if (auto* Building = Cast<AVoxelBuildWorld>(GetOwner()))
        Building->UnregisterSceneStation(this);
    Super::EndPlay(Reason);
}
