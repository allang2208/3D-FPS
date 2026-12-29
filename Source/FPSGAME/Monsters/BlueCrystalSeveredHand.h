#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterContextSteering.h"
#include "MonsterCoreStats.h"
#include "BlueCrystalSeveredHand.generated.h"

class ABlueCrystalKnight;
class UAnimSequence;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UMonsterCombatComponent;
class UPointLightComponent;
class USkeletalMesh;
class USoundAttenuation;
class USoundBase;

UENUM()
enum class ESeveredHandState : uint8
{
    Hover       = 0,
    Punch       = 1,
    HitReaction = 2,
    Staggered   = 3,
    Dead        = 4,
    AirToss     = 5,
};

USTRUCT()
struct FSeveredHandPunchCue
{
    GENERATED_BODY()
    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() double StartServerTime = -1.0;
    UPROPERTY() FVector_NetQuantizeNormal PunchDir = FVector::ForwardVector;
};

/**
 * Phase 2 Boss Companion 「被侵蚀的左手」 (ABlueCrystalSeveredHand):
 * - Spawned when Boss 「侵蚀骑士·Анна」 reaches 50% HP and rips off her heavily crystallized left arm.
 * - Levitates freely in mid-air (hovering around chest/shoulder height, smoothly clearing terrain/obstacles),
 *   chasing players and executing a rocket-lunging floating punch animation (A_SeveredHand_Punch).
 * - Every hit applies +1 stack of Magic Vulnerability (魔力易伤) lasting 5.0s with UNLIMITED STACKING!
 * - Shatters immediately if defeated or when its owner Anna is defeated.
 * - Zero VFX/audio cost on NM_DedicatedServer.
 */
UCLASS(Blueprintable)
class FPSGAME_API ABlueCrystalSeveredHand : public ACharacter
{
    GENERATED_BODY()
public:
    ABlueCrystalSeveredHand();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* Instigator, AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    /** Editor authoring: builds tight anatomical 7-body PhysicsAsset matching the actual 3D crystal arm silhouette. */
    UFUNCTION(BlueprintCallable, Category="SeveredHand|Authoring")
    static bool PrepareHandPhysics(USkeletalMesh* InMesh, bool bApply = true);

    void InitializeFromKnight(ABlueCrystalKnight* InOwnerKnight, APawn* InitialTarget);
    void LaunchFromSkyThrow(const FVector& InTossVelocity, float InArcDuration = 0.72f);
    void ShatterWithOwner();
    void EnterHitReaction();
    void EnterStaggered(float DurationSeconds);
    bool IsDead() const { return State == ESeveredHandState::Dead || Health <= 0.f; }
    bool IsStaggered() const { return State == ESeveredHandState::Staggered; }

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="SeveredHand") TObjectPtr<UMonsterCombatComponent> Combat;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="SeveredHand|VFX") TObjectPtr<UPointLightComponent> HandAuraLight;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="SeveredHand|VFX") TObjectPtr<UInstancedStaticMeshComponent> HandMotesISM;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Stats") int32 Level = 8;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Stats") EMonsterRank Rank = EMonsterRank::Elite;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Stats") float MaxHealth = 900.f;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category="SeveredHand|Stats") float Health = 900.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Stats") int32 ExperienceReward = 85;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_State, Category="SeveredHand|State") ESeveredHandState State = ESeveredHandState::Hover;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float PunchDamage = 28.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float PunchTriggerRange = 290.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float PunchHitRange = 240.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float PunchCooldown = 2.15f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float HoverMoveSpeed = 495.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float HoverHeightAboveGround = 145.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float MagicVulnerabilityDuration = 5.0f;

    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<USkeletalMesh> HandMesh;
    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<UAnimSequence> PunchClip;
    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<UAnimSequence> HitClip;
    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<UAnimSequence> StaggerClip;
    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<UAnimSequence> DeathClip;
    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<USoundBase> PunchSwingSound;
    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<USoundAttenuation> PunchSwingAttenuation;
    UPROPERTY(EditDefaultsOnly, Category="SeveredHand|Assets") TObjectPtr<USoundBase> PunchHitSound;
    UPROPERTY(Transient) TObjectPtr<class UParticleSystem> CachedImpactParticle;
    UPROPERTY(Transient) TObjectPtr<class UStaticMesh> CachedShardMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> CachedCrystalMat;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float HitReactionDuration = 0.50f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float HitReactionCooldown = 0.90f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SeveredHand|Combat") float DefaultStaggerDuration = 1.60f;

private:
    void EnsureAssetsLoaded();
    void PlayHandClip(UAnimSequence* Clip, bool bLoop, float PlayRate = 1.f);
    APawn* ResolveCombatTarget();
    void TickServerAI(float DeltaSeconds);
    void ExecutePunchImpact();
    void EnterDeath();
    void SpawnShatterVFXLocal();
    void InitHandAuraVFXLocal();
    void TickHandAuraVFXLocal(float DeltaSeconds);

    UFUNCTION() void OnRep_State();
    UFUNCTION() void OnRep_PunchCue();
    UFUNCTION() void OnRep_HitReaction();
    UFUNCTION(NetMulticast, Unreliable) void MulticastPunchHitFX(FVector_NetQuantize HitPos, FVector_NetQuantizeNormal HitNormal);
    UFUNCTION(NetMulticast, Unreliable) void MulticastAirIgniteFX(FVector_NetQuantize Pos);
    UFUNCTION(NetMulticast, Reliable) void MulticastShatterDeath(FVector_NetQuantize Pos);

    UPROPERTY(ReplicatedUsing=OnRep_PunchCue) FSeveredHandPunchCue NetPunchCue;
    UPROPERTY(ReplicatedUsing=OnRep_HitReaction) uint8 HitReactionSerial = 0;
    TWeakObjectPtr<ABlueCrystalKnight> OwnerKnight;
    TWeakObjectPtr<APawn> CurrentTarget;
    TWeakObjectPtr<APawn> RecentAttacker;
    FVector StandaloneHome = FVector::ZeroVector;
    double AttackerUntil = -1.;
    double TargetMemoryUntil = -1.;
    TSet<TWeakObjectPtr<AActor>> PunchHitActors;
    FTimerHandle ShatterBurstTimer;
    float PunchCooldownRemaining = 0.65f;
    float PunchElapsed = 0.f;
    float HitReactionRemaining = 0.f;
    float HitReactionCooldownRemaining = 0.f;
    float StaggerRemaining = 0.f;
    float HoverClock = 0.f;
    float LocalPunchAudioElapsed = -1.f;
    bool bLocalPunchAudioPlayed = false;
    FMonsterSteerMemory FlySteerMemory;
    FVector AirTossVelocity = FVector::ZeroVector;
    float AirTossElapsed = 0.f;
    float AirTossDuration = 0.72f;
    uint8 LastSeenPunchSerial = 0;
    uint8 LastSeenHitSerial = 0;
    bool bPunchHitDelivered = false;
    bool bPunchLungeBlocked = false;
    bool bDeathVFXPlayed = false;
    bool bHandAuraInit = false;
    double NextTargetScanAt = -100.0;
};
