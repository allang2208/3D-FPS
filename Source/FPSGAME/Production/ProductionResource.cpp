#include "ProductionResource.h"
#include "../Development/DevelopmentEnvironmentObject.h"
#include "../Dungeons/MineCavernOreCluster.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "EngineUtils.h"

bool FProductionResource::ResolveHit(UWorld* Scene, const FHitResult& Hit, FProductionResource& Out, FString& Reason)
{
    if (const auto* Object = Cast<ADevelopmentEnvironmentObject>(Hit.GetActor())) return Object->Describe(Out);
    if (const auto* Cavern = Cast<AMineCavernOreCluster>(Hit.GetActor())) return Cavern->ResolveNodeHit(Hit.GetComponent(), Out, Reason);
    for (TActorIterator<ATemperateHillsWorld> It(Scene); It; ++It)
        if (It->ResolveProductionResource(Hit, Out, Reason)) return true;
    return false;
}

void FProductionResource::ApplySuccessfulStrike(const FHitResult& Hit, bool bDepleted) const
{
    if (auto* Object = DevelopmentObject.Get()) Object->ApplyStrike(*this, Hit, bDepleted);
    else if (auto* Cavern = CavernCluster.Get())
    {
        if (bDepleted) Cavern->DepleteNode(CavernNodeIndex, Hit.ImpactPoint, Seed);
        else Cavern->NotifyNodeStruck(CavernNodeIndex, Hit.ImpactPoint);
    }
    else if (World.IsValid())
    {
        if (bDepleted) World->CompleteProductionHarvest(*this, Hit, Direction);
        else if (Layer == 1) World->NotifyRockStruck(*this, Hit);
    }
}
