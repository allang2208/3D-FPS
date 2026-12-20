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
    /** Local shard simulation. A finishing hit is based at ground level, a single chip at contact. */
    void StartRockShatter(uint32 Seed, bool bMinorChip = false, FVector ContactOffset=FVector::ZeroVector, float RadiusCm=75.f);
#if WITH_EDITOR
    /** Advance the actual gameplay presentation in the offline capture world. */
    UFUNCTION(BlueprintCallable, Category="Production|Authoring",meta=(DevelopmentOnly))
    void StepStoneCapture(int32 Seed,bool bChip,FVector Offset,float Radius,FVector Eye,float Seconds);
#endif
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
        FVector Shape=FVector::OneVector;
        float FloorLocalZ = -60.f;
        bool bSettled = false;
    };
    UPROPERTY() TObjectPtr<class UParticleSystemComponent> Dust;
    UPROPERTY() TObjectPtr<class UNiagaraComponent> Leaves;
    UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> CrystalShards;
    struct FPowderPuff
    {
        FVector Start,Travel;
        float Delay,Life,Width,Height,Opacity,Seed;
    };
    UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> Powder;
    TArray<FPowderPuff> Puffs;
    void StartPowder(uint32 Seed,bool bChip,FVector Offset,float RadiusCm);
    void UpdatePowder(FVector Eye);
    void AdvanceBreak(float Delta,FVector Eye);
    UPROPERTY() TArray<TObjectPtr<class UBoxComponent>> Bodies;
    TArray<FCrystalShardMotion> ShardMotions;
    float Age=0;
    float ShardShrinkStartAge=1.30f;
    float ShardLifeSeconds=1.95f;
    bool Stopped=false;
};
