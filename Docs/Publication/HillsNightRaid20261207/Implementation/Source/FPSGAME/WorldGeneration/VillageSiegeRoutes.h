#pragma once

#include "CoreMinimal.h"
#include "Containers/RingBuffer.h"
#include "Subsystems/WorldSubsystem.h"
#include "VillageSiegeRoutes.generated.h"

class AChapelShrine;
class AMonsterAIController;
class ANavigationData;
class AVillageDefenseSection;
class APawn;

/** Authority-side route selection for raiders already in the world. */
UCLASS()
class UVillageSiegeRoutes : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    void UpdateSection(AVillageDefenseSection& Section, bool bBlocking);
    void Request(AMonsterAIController& AI, AChapelShrine& Shrine);
    uint32 GetLayoutRevision() const { return LayoutRevision; }
    virtual bool IsTickable() const override { return !Queue.IsEmpty(); }
    virtual TStatId GetStatId() const override;
    virtual void Tick(float DeltaSeconds) override;

private:
    using FWallList = TArray<TWeakObjectPtr<AVillageDefenseSection>, TInlineAllocator<16>>;
    struct FProbe
    {
        TWeakObjectPtr<AMonsterAIController> AI;
        TWeakObjectPtr<APawn> Pawn;
        TWeakObjectPtr<AChapelShrine> Shrine;
        TWeakObjectPtr<const ANavigationData> Data;
        FWallList Candidates;
        int32 NextWall = INDEX_NONE;
        uint32 Revision = 0;
    };
    struct FGroup
    {
        TWeakObjectPtr<const ANavigationData> Data;
        TWeakObjectPtr<AChapelShrine> Shrine;
        FIntVector Cell;
        double ExpiresAt = 0.;
        FWallList Candidates;
    };
    FWallList& CandidatesFor(const ANavigationData& Data, AChapelShrine& Shrine, const FVector& From);
    bool Step(FProbe& Probe);

    TRingBuffer<FProbe> Queue;
    TSet<TWeakObjectPtr<AVillageDefenseSection>> BlockingSections;
    TArray<FGroup> Groups;
    uint32 LayoutRevision = 1;
};
