#pragma once
#include "CoreMinimal.h"
#include "GameFramework/DamageType.h"
#include "FPSSurvivalTypes.generated.h"

/** Data-driven coexisting buff granted by a Cooking Workbench dish (default 600s, quality-scaled). */
USTRUCT(BlueprintType)
struct FFPSFoodBuffSlot
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") FName BuffId;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") FString DisplayName;
    /** Stat key: maxStaminaPercent, staminaRecoveryPercent, moveSpeedPercent, physicalAttackPercent, physicalDamagePercent, magicDamagePercent, magicCooldownPercent, damageTakenPercent, critPercent, maxHpPercent. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") FName StatKey;
    /** Effective percentage magnitude (already scaled by cooking quality Normal x1.00 / Refined x1.15 / Exquisite x1.30). */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float Magnitude=0.f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float RemainingSeconds=0.f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float DurationSeconds=600.f;
    /** 0 = 普通, 1 = 精制, 2 = 珍馐. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") int32 QualityTier=0;
};

/** All three resources count down from full to empty. Missing legacy save fields stay full. */
USTRUCT(BlueprintType)
struct FFPSSurvivalState
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float Hunger=100.f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float Hydration=100.f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float Sanity=100.f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float MaxHunger=100.f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float MaxHydration=100.f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Survival") float MaxSanity=100.f;
    /** Persist the partial empty-resource second across saves and level travel. */
    UPROPERTY() float DeprivationSeconds=0.f;
    void Normalize();
    bool IsDeprived() const { return Hunger<=0.f || Hydration<=0.f; }
    bool IsSanityDepleted() const { return Sanity<=0.f; }
    float AttributeMultiplier() const { return IsSanityDepleted()?.5f:1.f; }
    static constexpr float FountainBlessingDuration=720.f;
    /** Remaining gameplay seconds; survives travel/save, offline time is not consumed. */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Survival") float FountainBlessingSeconds=0.f;
    // Food buffs and debuffs default to ten gameplay minutes unless explicitly specified.
    static constexpr float DefaultFoodEffectDuration=600.f;
    static constexpr float SausageRecoveryDuration=DefaultFoodEffectDuration;
    static constexpr float SausageRecoveryRateMultiplier=1.05f;
    /** Same lifecycle as fountain blessing: gameplay seconds, saved across travel, reset on respawn. */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Survival") float SausageRecoverySeconds=0.f;
    static constexpr float LargeLambMealDuration=DefaultFoodEffectDuration;
    static constexpr float LargeLambMaximumMultiplier=1.1f;
    static constexpr float LargeLambRecoveryMultiplier=1.05f;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Survival") float LargeLambMealSeconds=0.f;
    static constexpr int32 MaxActiveDishBuffs=8;
    /** Extensible coexisting 600s culinary dish buffs (append-only; legacy saves default to empty). */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Survival") TArray<FFPSFoodBuffSlot> ActiveDishBuffs;
    void ActivateDishBuff(const FFPSFoodBuffSlot& Slot)
    {
        if(Slot.BuffId.IsNone()||Slot.StatKey.IsNone()||!FMath::IsFinite(Slot.Magnitude)||!FMath::IsFinite(Slot.DurationSeconds)||Slot.DurationSeconds<=0.f)return;
        FFPSFoodBuffSlot Clean=Slot;
        Clean.DurationSeconds=FMath::Clamp(Clean.DurationSeconds,1.f,3600.f);
        Clean.RemainingSeconds=FMath::Clamp(Clean.RemainingSeconds>0.f?Clean.RemainingSeconds:Clean.DurationSeconds,0.f,Clean.DurationSeconds);
        Clean.Magnitude=FMath::Clamp(Clean.Magnitude,-90.f,200.f);
        Clean.QualityTier=FMath::Clamp(Clean.QualityTier,0,2);
        for(auto& Existing:ActiveDishBuffs)
        {
            if(Existing.BuffId==Clean.BuffId)
            {
                Existing.DisplayName=Clean.DisplayName;
                Existing.StatKey=Clean.StatKey;
                Existing.DurationSeconds=Clean.DurationSeconds;
                Existing.RemainingSeconds=Clean.RemainingSeconds;
                if(Clean.QualityTier>=Existing.QualityTier||FMath::Abs(Clean.Magnitude)>=FMath::Abs(Existing.Magnitude))
                {
                    Existing.Magnitude=Clean.Magnitude;
                    Existing.QualityTier=Clean.QualityTier;
                }
                return;
            }
        }
        if(ActiveDishBuffs.Num()>=MaxActiveDishBuffs)ActiveDishBuffs.RemoveAt(0);
        ActiveDishBuffs.Add(MoveTemp(Clean));
    }
    float DishStatMultiplier(FName Key) const
    {
        float Factor=1.f;
        for(const auto& Slot:ActiveDishBuffs)
            if(Slot.RemainingSeconds>0.f&&Slot.StatKey==Key&&FMath::IsFinite(Slot.Magnitude))
                Factor*=FMath::Max(0.1f,1.f+Slot.Magnitude*0.01f);
        return Factor;
    }
    float DishStatSum(FName Key) const
    {
        float Total=0.f;
        for(const auto& Slot:ActiveDishBuffs)
            if(Slot.RemainingSeconds>0.f&&Slot.StatKey==Key&&FMath::IsFinite(Slot.Magnitude))
                Total+=Slot.Magnitude;
        return Total;
    }
};

/** Physiological loss uses the existing death/respawn path, bypassing combat avoidance. */
UCLASS()
class FPSGAME_API UFPSSurvivalDamage : public UDamageType
{
    GENERATED_BODY()
};
