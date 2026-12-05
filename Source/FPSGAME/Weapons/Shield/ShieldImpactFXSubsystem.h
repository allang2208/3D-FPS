#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ShieldImpactFXSubsystem.generated.h"

class UCameraComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UStaticMeshComponent;
struct FStreamableHandle;

/**
 * Dedicated zero-allocation pooled VFX subsystem for Shield Bash (快速盾击) and Shield Slam (盾牌猛击).
 * Grounded optical air-refraction + cool silver-gray wind-shear crest + ground-skimming dust wake
 * + surface-authentic debris + enemy knockback skidding dust.
 *
 * Hard performance contract:
 *  - Idle CPU = 0.000 ms (IsTickable() returns false whenever ActiveCount == 0).
 *  - Zero per-cast NewObject / SpawnActor / heap allocations / dynamic lights / shadows / particle physics.
 *  - At most 2-3 Draw Calls per Shield Slam (< 450 tris) and 1-2 Draw Calls per Shield Bash (< 180 tris).
 *  - Dedicated servers early-return with zero asset loads or allocations.
 */
UCLASS()
class FPSGAME_API UShieldImpactFXSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual void OnWorldBeginPlay(UWorld& World) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual bool IsTickable() const override { return bPoolsReady && ActiveCount > 0; }
    virtual TStatId GetStatId() const override;

    /** Background PSO warmup hook invoked by FPlayerSkillPreparation (zero hitch on first shield slam/bash). */
    bool PrepareBackground();
    bool IsPrepared() const { return bPoolsReady; }
    int32 ActiveEffectCount() const { return ActiveCount; }

    /**
     * Triggered right as Shield Slam starts its explosive outward-left whip (t = 72 ms, or on remote 3P Mode 7 edge):
     * sweeps the 120-deg curved 3D air-plow arc right -> center -> outer-left in sync with the buckler motion,
     * followed by staggered ground-skimming wind-wake dust (at most 1 floor trace total).
     * Returns slot index (or INDEX_NONE if culled/unprepared) so NotifyShieldSlamImpact can boost it on hitstop.
     */
    int32 EmitShieldSlamSweep(const FVector& Origin, const FVector& Forward, float RangeCM, float HalfAngleDeg,
        UCameraComponent* ViewCamera, bool bLocalFirstPerson);

    /** Escalates the active swept fan-arc refraction & wind-shear crest right on hitstop contact with enemies. */
    void NotifyShieldSlamImpact(int32 SlotIndex, int32 HitCount);

    /** Directional 3D concussive shock-dome + surface-authentic contact micro-debris/sparks (zero welding sparks in air or on unarmored flesh). */
    void EmitShieldBashImpact(const FHitResult& Hit, const FVector& StrikeDir, bool bWorld, float Scale,
        UCameraComponent* ViewCamera);

    /** Lightweight ground-skidding boot dust & torso shock puff for enemies blasted backward by Shield Slam/Bash/all heavy knockbacks (zero raycasts). */
    void EmitKnockbackWake(AActor* Victim, const FVector& PushDir, float KnockbackCM, UCameraComponent* ViewCamera);

    /** Grounded dust + micro-debris burst when any knocked-back monster slams forcefully into a solid wall (zero extra draw calls). */
    void EmitWallSlamImpact(const FVector& Point, const FVector& WallNormal, float Strength = 1.f);

    /** Grounded low rear-boot foot-plant scuff during the 0.00-0.20s Shield Charge guard-brace prep stage. */
    void EmitShieldChargePrep(const FVector& Origin, const FVector& Forward, float FloorZ, UCameraComponent* ViewCamera);

    /**
     * Begins a live, actor-following sculpted aerodynamic bow-shroud (SM_ShieldCharge_Wake) + rear-boot launch traction dust
     * & micro-gravel at the exact 0.20s acceleration launch edge (replaces the old detached floating circular ring!).
     * Intensity, shroud length, slipstream scroll rate, and live boot-kick dust scale smoothly with real velocity.
     */
    int32 BeginShieldChargeWake(AActor* Charger, const FVector& Forward, float FloorOffsetZ,
        UCameraComponent* ViewCamera, bool bLocalFirstPerson);

    /** Updates live linear-acceleration speed ratio [0..1] for an active tracked Shield Charge wake slot. */
    void UpdateShieldChargeWake(int32 SlotIndex, float SpeedAlpha);

    /** Triggers crisp aerodynamic tear-off dissipation and (when unobstructed) forward boot-plant skid-brake dust. */
    void EndShieldChargeWake(int32 SlotIndex, bool bHardArrest);

    /** Standalone launch traction dust + compact aerodynamic wake pulse (backward-compatible entry). */
    void EmitShieldChargeBurst(const FVector& Origin, const FVector& Forward, float FloorZ,
        UCameraComponent* ViewCamera, bool bLocalFirstPerson);

    /** 360-deg Earthshatter Finisher (撼地终结) ground-slam shockwave dome + radial dust wave + stone chips (zero allocs). */
    void EmitShieldChargeEarthshatter(const FVector& Origin, float FloorZ, float RadiusCM, bool bArrestUpgraded,
        UCameraComponent* ViewCamera);

    /** Radial counter-shockwave pulse when blocking incoming fire mid-charge (逆势蓄震). */
    void EmitShieldChargeCounterShock(const FVector& Origin, float RadiusCM, UCameraComponent* ViewCamera);

    /**
     * High-impact Avenger's Shield Core A (裁决震环) 360-deg shockwave detonation:
     * Ground-traced sculpted 3D shock crest (SM_LeapGroundWave) + dual full-radius air-refraction domes
     * + triple HDR glowing 360-deg shock rings & radial kinetic sparks + pooled zero-shadow flash light + shock dust/debris.
     */
    void EmitJudgmentVortex(const FVector& Origin, float RadiusCM, bool bBankEmpowered, UCameraComponent* ViewCamera);

protected:
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;

private:
    static constexpr int32 FanArcCapacity = 2;
    static constexpr int32 DomeCapacity = 6;
    static constexpr int32 ChargeWakeCapacity = 2;
    static constexpr int32 VortexWaveCapacity = 2;
    static constexpr int32 DustCapacity = 56;
    static constexpr int32 DebrisCapacity = 36;

    struct FFanArcSlot
    {
        bool bActive = false;
        float Age = 0.f;
        float Duration = 0.28f;
        float RangeCM = 300.f;
        float HalfAngleDeg = 60.f;
        float BaseRefraction = 0.068f;
        float BaseEdge = 0.56f;
        float ImpactBoost = 0.f;
        float Seed = 0.f;
        bool bLocalFirstPerson = false;
        FVector Origin = FVector::ZeroVector;
        FVector Forward = FVector::ForwardVector;
    };

    struct FDomeSlot
    {
        bool bActive = false;
        float Age = 0.f;
        float Duration = 0.16f;
        float MaxRadiusCM = 68.f;
        float TravelCM = 22.f;
        float Refraction = 0.058f;
        float Edge = 0.52f;
        float Seed = 0.f;
        FVector Origin = FVector::ZeroVector;
        FVector Axis = FVector::ForwardVector;
    };

    struct FChargeWakeSlot
    {
        bool bActive = false;
        bool bEnding = false;
        bool bTrackedActor = false;
        bool bLocalFirstPerson = false;
        float Age = 0.f;
        float EndAge = 0.f;
        float EndDuration = 0.16f;
        float MaxLife = 1.65f;
        float SpeedAlpha = 0.14f;
        float TargetSpeedAlpha = 0.14f;
        float FlowPhase = 0.f;
        float FloorOffsetZ = 88.f;
        float DistanceSinceDust = 0.f;
        float Seed = 0.f;
        int32 StepSign = 1;
        TWeakObjectPtr<AActor> Charger;
        FVector Origin = FVector::ZeroVector;
        FVector LastLoc = FVector::ZeroVector;
        FVector Forward = FVector::ForwardVector;
    };

    struct FDustParticle
    {
        bool bActive = false;
        float Age = 0.f;
        float Delay = 0.f;
        float Life = 0.55f;
        float StartSize = 36.f;
        float EndSize = 86.f;
        float VerticalAspect = 0.62f;
        float Opacity = 0.38f;
        float Seed = 0.f;
        float Drag = 4.2f;
        FVector Position = FVector::ZeroVector;
        FVector Velocity = FVector::ZeroVector;
    };

    struct FDebrisParticle
    {
        bool bActive = false;
        float Age = 0.f;
        float Life = 0.55f;
        float FloorZ = 0.f;
        float Size = 1.8f;
        float SpinSpeed = 7.f;
        FVector Position = FVector::ZeroVector;
        FVector Velocity = FVector::ZeroVector;
        FVector SpinAxis = FVector::UpVector;
        FQuat BaseRotation = FQuat::Identity;
    };

    struct FVortexWaveSlot
    {
        bool bActive = false;
        float Age = 0.f;
        float Duration = 0.38f;
        float MaxRadiusCM = 380.f;
        float ZScale = 1.45f;
        FVector Origin = FVector::ZeroVector;
        FQuat Rotation = FQuat::Identity;
    };

    struct FVortexFlashState
    {
        bool bActive = false;
        float Age = 0.f;
        float Duration = 0.24f;
        float PeakIntensity = 24000.f;
    };

    bool EnsurePoolsReady();
    void SpawnDustPuff(const FVector& Pos, const FVector& Vel, float Delay, float Life,
        float StartSize, float EndSize, float VerticalAspect, float Opacity);
    void SpawnDebrisChunk(const FVector& Pos, const FVector& Vel, float FloorZ, float Size, float Life);
    void RefreshActiveCount();

    TSharedPtr<FStreamableHandle> AssetLoad;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> FanArcMeshes;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> FanArcMaterials;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> DomeMeshes;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> DomeMaterials;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> ChargeWakeMeshes;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> ChargeWakeMaterials;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> VortexWaveMeshes;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> VortexWaveMaterials;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> VortexFlashLight;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> DustISM;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> DebrisISM;

    FFanArcSlot FanArcs[FanArcCapacity];
    FDomeSlot Domes[DomeCapacity];
    FChargeWakeSlot ChargeWakes[ChargeWakeCapacity];
    FVortexWaveSlot VortexWaves[VortexWaveCapacity];
    FVortexFlashState VortexFlash;
    FDustParticle DustParticles[DustCapacity];
    FDebrisParticle DebrisParticles[DebrisCapacity];
    TArray<FTransform> DustTransforms;
    TArray<FTransform> DebrisTransforms;

    TWeakObjectPtr<UCameraComponent> LastCamera;
    FRandomStream Random{20261130};
    int32 FanArcCursor = 0;
    int32 DomeCursor = 0;
    int32 ChargeWakeCursor = 0;
    int32 VortexWaveCursor = 0;
    int32 DustCursor = 0;
    int32 DebrisCursor = 0;
    int32 ActiveCount = 0;
    bool bPoolsReady = false;
};
