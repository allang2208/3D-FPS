#include "VillageSiegeRoutes.h"
#include "ForestVillageMap.h"
#include "VillageDefenseCombat.h"
#include "VillageDefenseSection.h"
#include "ChapelShrine.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/WildlifeSubsystem.h"
#include "NavigationData.h"
#include "NavigationSystem.h"
#include "Engine/World.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"

bool UVillageSiegeRoutes::ShouldCreateSubsystem(UObject* Outer) const
{
    const UWorld* World = Cast<UWorld>(Outer);
    return Super::ShouldCreateSubsystem(Outer) && (ForestVillageMap::Is(World) || UWildlifeSubsystem::IsWildlifeMap(World));
}

void UVillageSiegeRoutes::UpdateSection(AVillageDefenseSection& Section, bool bBlocking)
{
    if (bBlocking == BlockingSections.Contains(&Section)) return;
    if (bBlocking) BlockingSections.Add(&Section);
    else BlockingSections.Remove(&Section);
    ++LayoutRevision;
    Groups.Reset();
}

void UVillageSiegeRoutes::Request(AMonsterAIController& AI, AChapelShrine& Shrine)
{
    if (AI.bRaidRouteQueued || !AI.GetPawn()) return;
    AI.bRaidRouteQueued = true;
    FProbe Probe;
    Probe.AI = &AI;
    Probe.Pawn = AI.GetPawn();
    Probe.Shrine = &Shrine;
    Queue.Add(MoveTemp(Probe));
}

UVillageSiegeRoutes::FWallList& UVillageSiegeRoutes::CandidatesFor(
    const ANavigationData& Data, AChapelShrine& Shrine, const FVector& From)
{
    const FIntVector Cell(FMath::FloorToInt(From.X / 800.), FMath::FloorToInt(From.Y / 800.), FMath::FloorToInt(From.Z / 400.));
    const double Now = GetWorld()->GetTimeSeconds();
    Groups.RemoveAllSwap([Now](const FGroup& Group){return Group.ExpiresAt <= Now;}, EAllowShrinking::No);
    for (FGroup& Group : Groups)
        if (Group.Data.Get() == &Data && Group.Shrine.Get() == &Shrine && Group.Cell == Cell) return Group.Candidates;

    TRACE_CPUPROFILER_EVENT_SCOPE(VillageSiege_RankCandidates);
    if (Groups.Num() >= 64) Groups.RemoveAtSwap(0, 1, EAllowShrinking::No);
    FGroup& Group = Groups.AddDefaulted_GetRef();
    Group.Data = &Data;
    Group.Shrine = &Shrine;
    Group.Cell = Cell;
    Group.ExpiresAt = Now + 4.;
    struct FRankedWall { AVillageDefenseSection* Wall; double Cost; };
    TArray<FRankedWall, TInlineAllocator<32>> Ranked;
    const FVector Goal = Shrine.GetNavAgentLocation();
    for (const auto& WeakWall : BlockingSections)
    {
        AVillageDefenseSection* Wall = WeakWall.Get();
        if (!Wall) continue;
        const FVector Position = Wall->GetActorLocation();
        const double Distance = FVector::Dist2D(From, Position);
        if (Distance < 22000.) Ranked.Add({Wall, Distance + .3 * FVector::Dist2D(Goal, Position)});
    }
    Ranked.Sort([](const FRankedWall& A, const FRankedWall& B){ return A.Cost < B.Cost; });
    for (int32 I=0; I<FMath::Min(16, Ranked.Num()); ++I) Group.Candidates.Add(Ranked[I].Wall);
    return Group.Candidates;
}

bool UVillageSiegeRoutes::Step(FProbe& Probe)
{
    auto* AI = Probe.AI.Get();
    auto* Pawn = Probe.Pawn.Get();
    auto* Shrine = Probe.Shrine.Get();
    if (!AI || !Pawn || Pawn != AI->GetPawn() || !Shrine || Shrine != AI->NightRaidObjective.Get()) return true;

    auto Finish = [&](AVillageDefenseSection* Wall, const FVector& Approach)
    {
        AI->bRaidRouteQueued = false;
        AI->RaidBarrier = Wall;
        AI->RaidBarrierApproach = Approach;
        AI->RaidRouteRevision = LayoutRevision;
        AI->NextBarrierSearch = GetWorld()->GetTimeSeconds() + 1.5;
        return true;
    };
    const auto* Combat = AI->Combat();
    if (!Shrine->CanBeSieged() || !AI->bDecisionEnabled || AI->KnownTarget.IsValid() || !Combat || Combat->IsDead())
        return Finish(nullptr, FVector::ZeroVector);

    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    const FVector From = AI->GetNavAgentLocation();
    const auto* Data = Nav ? Nav->GetNavDataForProps(AI->GetNavAgentPropertiesRef(), From) : nullptr;
    if (!Data) return Finish(nullptr, FVector::ZeroVector);
    if (Probe.NextWall == INDEX_NONE || Probe.Revision != LayoutRevision || Probe.Data.Get() != Data)
    {
        const FVector Surface = Shrine->GetRaidTargetPoint(Pawn->GetActorLocation());
        const FVector Goal=Shrine->GetRaidApproach(Surface,Pawn->GetActorLocation(),AI->GetNavAgentPropertiesRef().AgentRadius);
        FPathFindingQuery Query(nullptr, *Data, From, Goal);
        Query.SetAllowPartialPaths(false);
        if (Nav->TestPathSync(Query)) return Finish(nullptr, FVector::ZeroVector);
        Probe.Candidates = CandidatesFor(*Data, *Shrine, From);
        Probe.NextWall = 0;
        Probe.Data = Data;
        Probe.Revision = LayoutRevision;
        if (Probe.Candidates.IsEmpty()) return Finish(nullptr, FVector::ZeroVector);
        return false;
    }

    while (Probe.NextWall < Probe.Candidates.Num())
    {
        auto* Wall = Probe.Candidates[Probe.NextWall++].Get();
        if (!Wall || !Wall->BlocksPassage() || FVector::DistSquared2D(From, Wall->GetActorLocation()) >= FMath::Square(22000.)) continue;
        FVector Approach;
        if (VillageDefenseCombat::TryApproach(*Wall, From, *Nav, *Data, Approach, Pawn))
        {
            // A peer may try this wall first, but must project its own contact and prove its own route.
            FWallList& Group = CandidatesFor(*Data, *Shrine, From);
            const int32 Index = Group.IndexOfByKey(Wall);
            if (Index > 0) Group.Swap(0, Index);
            return Finish(Wall, Approach);
        }
        // One projected candidate / path test per turn, even when a whole row is unreachable.
        break;
    }
    if (Probe.NextWall == Probe.Candidates.Num()) return Finish(nullptr, FVector::ZeroVector);
    return false;
}

TStatId UVillageSiegeRoutes::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UVillageSiegeRoutes, STATGROUP_Tickables);
}

void UVillageSiegeRoutes::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    TRACE_CPUPROFILER_EVENT_SCOPE(VillageSiege_RouteBudget);
    // Each controller owns at most one request. Unfinished searches yield to the other raiders.
    constexpr int32 MaxTestsPerFrame = 2;
    for (int32 Turn = 0; Turn < MaxTestsPerFrame && !Queue.IsEmpty(); ++Turn)
    {
        FProbe Probe = Queue.PopFrontValue();
        if (!Step(Probe)) Queue.Add(MoveTemp(Probe));
    }
}
