#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProductionBreakEffect.generated.h"

UCLASS(NotBlueprintable)
class AProductionBreakEffect : public AActor
{
    GENERATED_BODY()
public:
    AProductionBreakEffect();
    void Start(bool Wood,uint32 Seed,bool Landing);
    /** Lightweight rock shatter / chip burst (single ISM + analytic ballistic bounce + stone dust, 0 Chaos bodies, 0 TryLoad). */
    void StartRockShatter(uint32 Seed, bool bMinorChip = false);
    /** Lightweight blue magic crystal shatter burst (single LOD-clamped ISM + analytic ballistic bounce + mist + SFX, 0 Chaos bodies, 0 TryLoad). */
    void StartCrystalShatter(uint32 Seed, bool bMinorChip = false);
    virtual void Tick(float Delta) override;
private:
    struct FCrystalShardMotion
    {
        FVector LocalPos = FVector::ZeroVector;
        FVector Velocity = FVector::ZeroVector;
        FRotator Rotation = FRotator::ZeroRotator;
        FRotator SpinDegPerSec = FRotator::ZeroRotator;
        float BaseScale = 1.f;
        float FloorLocalZ = -60.f;
        bool bSettled = false;
    };
    UPROPERTY() TObjectPtr<class UParticleSystemComponent> Dust;
    UPROPERTY() TObjectPtr<class UNiagaraComponent> Leaves;
    UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> CrystalShards;
    UPROPERTY() TArray<TObjectPtr<class UBoxComponent>> Bodies;
    TArray<FCrystalShardMotion> ShardMotions;
    float Age=0;
    float ShardShrinkStartAge=1.30f;
    float ShardLifeSeconds=1.95f;
    bool Stopped=false;
};
