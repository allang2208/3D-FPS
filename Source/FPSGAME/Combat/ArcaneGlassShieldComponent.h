#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ArcaneGlassShieldComponent.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT(BlueprintType)
struct FArcaneGlassShieldConfig
{
    GENERATED_BODY()

    /** Ellipsoid semi-axes in cm (Sphere mesh native radius = 50 cm -> Scale = Axes / 50). */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ArcaneShield")
    FVector EllipsoidAxesCM = FVector(108.f, 108.f, 134.f);

    /** Relative offset from Owner root component (cm). */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ArcaneShield")
    FVector RelativeOffsetCM = FVector(0.f, 0.f, 14.f);

    /** Material or MaterialInstance asset path (defaults to shared M_ArcaneGlassShield). */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ArcaneShield")
    FSoftObjectPath ShieldMaterialPath = FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/SharedVFX/M_ArcaneGlassShield.M_ArcaneGlassShield"));

    /** Optional crystal shard mesh for impact spatter & break shell-peel burst (1-draw-call ISM). */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ArcaneShield")
    FSoftObjectPath ShardMeshPath = FSoftObjectPath(TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard"));

    /** Optional material override for flying crystal shell shards. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ArcaneShield")
    FSoftObjectPath ShardMaterialPath = FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal.M_BlueCrystalKnight_Crystal"));

    /** Optional soft crystalline glass ping played on shielded impacts (throttled client-side). */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ArcaneShield")
    FSoftObjectPath ImpactSoundPath = FSoftObjectPath(TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact"));

    /** Cull distance for the translucent shield dome (cm). */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ArcaneShield")
    float CullDistanceCM = 4800.f;

    /** Translucent sort priority so the shield renders cleanly over armor & subtle motes. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ArcaneShield")
    int32 TranslucentSortPriority = 2;
};

/**
 * Reusable refractive glass-energy shield presentation component (zero Dedicated Server cost).
 * Drives M_ArcaneGlassShield (Video 1 R: Liquid Glass + Caustic Web + Sweeping Back Curtain;
 * Video 2 #4: Multi-thickness Branching/Hairline Cracks + Snell Glass-Thickness Parallax +
 * Individually Glowing Fractured Facets) plus a pooled 1-draw-call shell-peel shard ISM.
 */
UCLASS(ClassGroup=(Combat), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UArcaneGlassShieldComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UArcaneGlassShieldComponent();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

    /** Register shared + instance visual asset paths into an owner's preload/cook GatherAssetPaths list. */
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, const FArcaneGlassShieldConfig& InConfig);

    /** Apply owner-specific dimensions, material instance, shard mesh, and sound before/at BeginPlay. */
    void Configure(const FArcaneGlassShieldConfig& InConfig);

    /** Convert a world-space hit point (or attacker position) into this shield's unit-sphere hit direction. */
    FVector ComputeImpactLocalUnitDir(const FVector& WorldImpactPoint) const;

    /** Feed current shield vitals (safe to call every TickPresentation / OnRep_Vitals). */
    void SetShieldState(float CurrentShield, float MaxShield, bool bOwnerActive);

    /** Trigger a directional impact ripple, sweeping curtain, localized crack bloom, and crystal spatter (client-only). */
    void NotifyShieldImpact(const FVector& LocalUnitDir, float Intensity = 1.f);

    /** Trigger violent fracture-facet glare, rapid dome expansion, and 32-shard shell-peel burst (client-only). */
    void NotifyShieldBreak(const FVector& LastHitLocalDir = FVector::ForwardVector);

    /** Sync dissolve/fade alpha with owner's fade-out (e.g. Anna's BeginArcaneFadeOut). */
    void SetArcaneFadeAlpha(float Alpha);

    /** Optional emissive multiplier boost (e.g. Boss Phase 2 intensity lift). */
    void SetPhaseBoost(float Boost);

    /** Immediately hide dome and reset all flying shards (death / despawn / reset). */
    void ClearImmediately();

    /** World center of the ellipsoid dome. */
    FVector GetShieldWorldCenter() const;

    /** Returns true if Mesh belongs to this shield component (so owner dissolve/fade passes skip overwriting its MID). */
    bool OwnsMeshComponent(const UPrimitiveComponent* Comp) const;

private:
    struct FShellShard
    {
        FVector WorldPos = FVector::ZeroVector;
        FVector Vel = FVector::ZeroVector;
        FRotator Rot = FRotator::ZeroRotator;
        FRotator AngVel = FRotator::ZeroRotator;
        FVector BaseScale = FVector::OneVector;
        float Age = 0.f;
        float Life = 0.7f;
        bool bBounced = false;
        bool bActive = false;
    };

    bool IsDedicatedServerRuntime() const;
    void EnsureVisualsBuilt();
    void ApplyPresetOverrides(int32 PresetIndex);
    void SpawnImpactShards(const FVector& LocalUnitDir, int32 Count, float SpeedScale);
    void SpawnBreakShellShards(const FVector& LastHitLocalDir);
    void TickShards(float DeltaTime);
    void ClearShards();
    void UpdateDomeTransform(float ScaleMultiplier);

    UPROPERTY(EditAnywhere, Category="ArcaneShield")
    FArcaneGlassShieldConfig Config;

    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ShieldDomeMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShieldMID;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> ShardsISM;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSoundAsset;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> ImpactSoundAttenuation;

    static constexpr int32 MaxShardPool = 40;
    TArray<FShellShard> ShardPool;
    int32 NextShardSlot = 0;
    int32 ActiveShardCount = 0;

    float ShieldTime = 0.f;
    float TargetRatio = 0.f;
    float SmoothedRatio = 0.f;
    float PrevReportedShield = -1.f;
    float RegenPulse = 0.f;
    float BreakBurstRemaining = 0.f;
    float BreakBurstDuration = 0.28f;
    float FadeAlpha = 0.f;
    float PhaseBoost = 1.f;
    float LastImpactSoundTime = -10.f;
    float LastAppliedScaleMult = -1.f;
    float LastAppliedShieldRatio = -1.f;
    float LastAppliedDamageRatio = -1.f;
    float LastAppliedRegenPulse = -1.f;
    float LastAppliedBreakFlash = -1.f;
    float LastAppliedFadeAlpha = -1.f;
    float LastAppliedEmissiveScale = -1.f;
    int32 HitRingSlot = 0;
    int32 LastAppliedPreset = -1;
    bool bOwnerActiveFlag = true;
    bool bVisualsBuilt = false;
    bool bHasInitializedRatio = false;
    FVector LastImpactLocalDir = FVector::ForwardVector;
};
