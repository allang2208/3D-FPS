#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BlueCrystalKnightAttacks.generated.h"

class AController;
class APawn;
class UMaterialInterface;
class UParticleSystem;
class USceneComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Boss 「侵蚀骑士·Анна」 Skill 3 — 魔晶锥 (Magic Crystal Volley):
 * - Mirrors player's AFPSIceSpikeVolley overhead crown architecture, replacing ice spikes
 *   with deep midnight-sapphire Magic Crystals (SM_IceSpike_01..03 overridden with
 *   M_BlueCrystalSpider_Crystal).
 * - Distributes 7 (Phase 1) or 9 (Phase 2) faceted crystals in an overhead halo above Anna
 *   during her spell-cast gather, then launches ALL crystals simultaneously (一齐发射!) at the target.
 * - Deals Magic Damage (UStatusMagicDamage, amplified by 「被侵蚀的左手」's uncapped Magic Vulnerability),
 *   shattering on impact with P_IceSpikeImpact + sapphire AFPSIceSpikeFragments + S_IceImpact.
 * - Server-authoritative simulation; zero VFX/audio/mesh cost on NM_DedicatedServer.
 */
UCLASS()
class FPSGAME_API ABlueCrystalVolleyAttack : public AActor
{
    GENERATED_BODY()
public:
    ABlueCrystalVolleyAttack();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void ConfigureAndStart(
        APawn* InCaster,
        AActor* InTarget,
        int32 InCrystalCount,
        float InDamagePerCrystal,
        float InGatherSeconds,
        float InFlightSpeed = 2200.f);

private:
    struct FCrystalFlight
    {
        FVector Position = FVector::ZeroVector;
        FVector Direction = FVector::ForwardVector;
        FVector Velocity = FVector::ZeroVector;
        float RemainingRange = 2800.f;
        float NoiseSeed = 0.f;
        bool bAlive = true;
    };

    void EnsureVisualMeshes();
    void UpdateHoverFormation(float DeltaSeconds);
    void LaunchAllSimultaneously();
    void StepFlights(float DeltaSeconds);
    void EmitCrystalImpactLocal(const FVector& Pos, const FVector& Normal);
    FVector ComputeTargetAimPoint() const;

    UFUNCTION() void OnRep_Launched();
    UFUNCTION(NetMulticast, Unreliable) void MulticastCrystalImpact(int32 CrystalIndex, FVector_NetQuantize Pos, FVector_NetQuantizeNormal Normal);

    UPROPERTY() TObjectPtr<USceneComponent> Root;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> CrystalMeshes;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMesh>> SpikeMeshVariants;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> ShardMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> CrystalMaterial;
    UPROPERTY(Transient) TObjectPtr<UParticleSystem> ImpactParticles;
    UPROPERTY(Transient) TObjectPtr<USoundBase> CastSound;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> CastAttenuation;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSound;

    UPROPERTY(Replicated) TWeakObjectPtr<APawn> Caster;
    UPROPERTY(Replicated) TWeakObjectPtr<AActor> TargetActor;
    UPROPERTY(Replicated) int32 CrystalCount = 7;
    UPROPERTY(Replicated) float GatherDuration = 0.92f;
    UPROPERTY(Replicated) float FlightSpeed = 2200.f;
    UPROPERTY(ReplicatedUsing=OnRep_Launched) bool bLaunched = false;
    UPROPERTY(Replicated) FVector_NetQuantize ReplicatedAimPoint = FVector::ZeroVector;

    TArray<FCrystalFlight> Flights;
    TWeakObjectPtr<AController> CasterController;
    float DamagePerCrystal = 26.f;
    float Age = 0.f;
    float PostLaunchAge = 0.f;
    bool bClientVisualsBuilt = false;
    bool bCastSoundPlayed = false;
};

/**
 * Client-only unconstrained Chaos physics rigid-body sapphire crystal chunk spawned
 * when Boss 「侵蚀骑士·Анна」 dies (铠甲躯干软塌 + 爆裂蓝晶刚体飞散).
 * Bounces realistically across cavern floors & walls, fades/destroys cleanly after lifetime.
 * Never spawned on NM_DedicatedServer.
 */
UCLASS(Transient, NotBlueprintable)
class FPSGAME_API ABlueCrystalDeathShard : public AActor
{
    GENERATED_BODY()
public:
    ABlueCrystalDeathShard();
    virtual void Tick(float DeltaSeconds) override;
    void LaunchRigidChunk(
        UStaticMesh* MeshAsset,
        UMaterialInterface* CrystalMat,
        const FVector& WorldPos,
        const FRotator& WorldRot,
        const FVector& Scale3D,
        const FVector& LinearImpulse,
        const FVector& AngularVelDeg,
        float LifeSeconds = 12.f);

private:
    UPROPERTY() TObjectPtr<UStaticMeshComponent> ChunkMesh;
    FVector PendingLinearVel = FVector::ZeroVector;
    FVector PendingAngularVelDeg = FVector::ZeroVector;
    bool bHasPendingLaunch = false;
};
