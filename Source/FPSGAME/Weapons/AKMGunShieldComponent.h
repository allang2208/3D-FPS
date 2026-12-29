#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AKMGunShieldComponent.generated.h"

class AActor;
class AFPSGAMECharacter;
class AController;
class UColdSteelStatusModel;
class UDamageType;
class UGunsmithSystem;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USkeletalMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
struct FColdSteelItem;
struct FDamageEvent;

namespace AKMGunShield
{
    inline constexpr const TCHAR* FirstPersonShieldMeshPath =
        TEXT("/Game/Weapons/AKMBlackFalcon/R6/GunShield/SM_AKM_GunShield_1P.SM_AKM_GunShield_1P");
    inline constexpr const TCHAR* ShieldMeshPath =
        TEXT("/Game/Weapons/AKMBlackFalcon/R6/GunShield/SM_AKM_GunShield_Arc.SM_AKM_GunShield_Arc");
    inline constexpr const TCHAR* ShieldMaterialPath =
        TEXT("/Game/Weapons/AKMBlackFalcon/R6/GunShield/M_AKM_GunShield_Arc.M_AKM_GunShield_Arc");
    inline constexpr const TCHAR* BlockSoundPath =
        TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
    inline constexpr const TCHAR* DeploySoundPath =
        TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_NeedleCharge.S_CrystalResearcher_NeedleCharge");
    inline constexpr const TCHAR* BreakShatterSoundPath =
        TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_DeathShatter.S_CrystalResearcher_DeathShatter");
    inline constexpr const TCHAR* BreakPulseSoundPath =
        TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");

    // Spirit (精神 / wis) scaling formula:
    //   MaxDurability = floor(50 + Spirit * 6.0)
    //   ShatterDamage = floor(45 + Spirit * 3.5 + MagicAttack * 0.65)
    inline constexpr float BaseDurability = 50.f;
    inline constexpr float SpiritDurabilityScale = 6.0f;

    // Out-of-combat slow recovery & shatter recovery timings
    inline constexpr float RegenDelaySeconds = 4.5f;         // Seconds without shield hit before slow regen starts
    inline constexpr float RegenPercentPerSecond = 0.08f;    // 8% MaxDurability / s while intact & out of combat
    inline constexpr float BreakLockoutSeconds = 6.0f;       // Seconds locked out after full shatter before recharge begins
    inline constexpr float BreakRegenPercentPerSecond = 0.10f; // 10% MaxDurability / s during post-shatter recharge
    inline constexpr float BreakRedeployThreshold = 0.25f;   // Re-unlocks ADS deployment once recovered to >= 25%

    // Shatter shockwave blast (references ABlueCrystalResearcher Resonance Pulse)
    inline constexpr float ShatterBaseDamage = 45.f;
    inline constexpr float ShatterSpiritScale = 3.5f;
    inline constexpr float ShatterMagicAttackScale = 0.65f;
    inline constexpr float ShatterRadiusCM = 440.f;
    inline constexpr float ShatterToughnessDamage = 220.f;
    inline constexpr float ShatterKnockbackSpeed = 500.f;
    inline constexpr float ShatterSlowSeconds = 2.5f;
    inline constexpr float ShatterSlowStrength = 0.40f;

    inline float ComputeMaxDurability(float Spirit)
    {
        return FMath::Max(BaseDurability, FMath::FloorToFloat(BaseDurability + FMath::Max(0.f, Spirit) * SpiritDurabilityScale));
    }

    inline float ComputeShatterDamage(float Spirit, float MagicAttack)
    {
        return FMath::Max(ShatterBaseDamage,
            FMath::FloorToFloat(ShatterBaseDamage + FMath::Max(0.f, Spirit) * ShatterSpiritScale + FMath::Max(0.f, MagicAttack) * ShatterMagicAttackScale));
    }

    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
}

USTRUCT()
struct FAKMGunShieldState
{
    GENERATED_BODY()
    UPROPERTY() FString Instance;
    UPROPERTY() float CurrentHP = 0.f;
    UPROPERTY() float MaxHP = 110.f;
    UPROPERTY() bool bEquipped = false;
    // Standalone SD-01 only. A combined shield retains the chassis behavior.
    UPROPERTY() bool bSecondary = false;
    UPROPERTY() bool bDeployed = false;
    UPROPERTY() bool bBroken = false;
    UPROPERTY() bool bRegenerating = false;
    UPROPERTY() double LastHitServerTime = -100.0;
    UPROPERTY() double BreakRecoveryEndTime = 0.0;
    UPROPERTY() uint32 HitFlashRevision = 0;
    UPROPERTY() uint32 BreakBurstRevision = 0;
    // The player may have changed weapons by the time the break reaches a client.
    UPROPERTY() bool bLastBreakHadShockwave = false;
    UPROPERTY() uint8 DangerRedByte = 0;
    UPROPERTY() FVector_NetQuantize LastBreakOrigin = FVector::ZeroVector;
};

USTRUCT()
struct FAKMGunShieldVisualSlot
{
    GENERATED_BODY()
    TWeakObjectPtr<USkeletalMeshComponent> HostMesh;
    TWeakObjectPtr<USceneComponent> VisorParent;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ShieldComp;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShieldMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrystalMID;
    TWeakObjectPtr<UStaticMeshComponent> CrystalExteriorComp;
    TWeakObjectPtr<UStaticMeshComponent> Generator;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> GeneratorMID;
    float LastGeneratorCharge = -1.f;
    float LastGeneratorDanger = -1.f;
    bool bFirstPerson = false;
    float LastAlpha = -1.f;
    float LastIntegrity = -1.f;
    float LastHitFlash = -1.f;
    float LastRegenPulse = -1.f;
    float LastDangerRed = -1.f;
    float LastCrystalCharge = -1.f;
    float LastCrystalDangerRed = -1.f;
};

/**
 * Replicated ADS Magic-Crystal Gun Shield for AKM Legendary Body ("魔晶护盾系统" / black_falcon_chassis).
 * - Automatically deploys a soft curved sapphire energy arc in front of the rifle on ADS (1P + 3P MP synced).
 * - Server-authoritative front 180-degree full attack block (melee, ranged, monster spells/AoEs).
 * - Chassis durability is floor(50 + Spirit * 6). An SD-01 adds half that capacity once.
 * - Slowly regenerates after a delay without taking hits.
 * - Only the native AKM shield emits a shockwave. SD-01 retains the shatter cue and recharges at 75% speed.
 * - Zero VFX/MID/audio allocations on NM_DedicatedServer.
 */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UAKMGunShieldComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAKMGunShieldComponent();

    void Configure(const UColdSteelStatusModel* InProfile);
    void NotifyWorldWeaponChanged();
    void HandleOwnerDeath();

    /** Server-authoritative front-180° damage interception called from AFPSGAMECharacter::TakeDamage.
     *  Returns leftover damage after Gun Shield absorption (0 when fully blocked). */
    float AbsorbFrontAttack(float IncomingDamage, const FDamageEvent& DamageEvent,
        AController* EventInstigator, AActor* DamageCauser, const UDamageType* Type);

    // HUD & Gameplay Readouts
    bool IsEquipped() const { return State.bEquipped; }
    bool IsDeployed() const { return bLocalPredictedDeploy || State.bDeployed; }
    bool IsBroken() const { return State.bBroken; }
    bool IsRegenerating() const { return State.bRegenerating; }
    float GetCurrentHP() const { return State.CurrentHP; }
    float GetMaxHP() const { return FMath::Max(1.f, State.MaxHP); }
    float GetDurabilityRatio() const { return FMath::Clamp(State.CurrentHP / FMath::Max(1.f, State.MaxHP), 0.f, 1.f); }
    float GetBreakLockoutRemaining() const;
    float GetBreakLockoutFraction() const;
    float GetHitFlashAlpha() const { return HitFlashAlpha; }
    float GetDangerRedAlpha() const { return bAuditForceDeploy ? AuditDangerRed : DisplayedDangerRed; }
    bool IsCriticalRed() const { return GetDangerRedAlpha() >= 0.42f || State.bBroken; }

    /** Force-preview deploy override for headless D3D12 QA verification only. */
    void SetAuditForceDeploy(bool bEnable, float InIntegrity = 1.f, float InHitFlash = 0.f, float InDangerRed = 0.f);

    static const UAKMGunShieldComponent* From(const UColdSteelStatusModel* Model);

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(ReplicatedUsing=OnRep_State) FAKMGunShieldState State;
    UFUNCTION() void OnRep_State();

    UFUNCTION(Server, Reliable) void ServerSetADSState(const FString& Instance, bool bInWantsDeploy);

    double ServerClock() const;
    const UColdSteelStatusModel* ResolveAuthorityProfile() const;
    void RefreshMaxDurabilityFromSpirit(bool bForceFillIfFresh);
    bool ComputeLocalWantsDeploy() const;
    void TickAuthority(float DeltaTime);
    bool UpdateAuthorityDangerRed(float DeltaTime, bool bSnapUp);
    void HandleShieldBreak();
    void TriggerBreakShockwave(AFPSGAMECharacter* Character, const FVector& GroundOrigin);
    void PlayLocalBreakFX(const FVector& Origin);
    void PlayLocalHitFX();
    void UpdatePresentation(float DeltaTime);
    void EnsureFirstPersonVisor(class AFPSGAMECharacter* Character);
    void UpdateFirstPersonCrystalSlot(USkeletalMeshComponent* ViewMesh, float CrystalCharge, float DangerRed);
    void EnsureVisualForHost(USkeletalMeshComponent* Host, bool bFirstPerson, FAKMGunShieldVisualSlot& Slot);
    void PushVisualParameters(FAKMGunShieldVisualSlot& Slot, float Alpha, float Integrity, float HitFlash, float RegenPulse, float DangerRed, float CrystalCharge);
    void HideAllVisuals();
    void DestroyAllVisuals();
    void RefreshCachedWorldMeshes();
    void LazyLoadAssets();

    TWeakObjectPtr<const UColdSteelStatusModel> Profile;
    FString EquippedInstance;
    // Authority only. Swapping between two generators must not refill either one.
    TMap<FString, TPair<double, FAKMGunShieldState>> StowedShields;

    // Server ADS & sustained-hit stress state
    bool bServerADSHeld = false;
    bool bLastSentADS = false;
    // Server-only equipment contribution. CurrentHP and MaxHP replicate in State.
    float AuthorityDurabilityScale = 1.f;
    float SpiritRefreshAccum = 0.f;
    float NetRegenSyncAccum = 0.f;
    float HitStress = 0.f;
    float AuthorityDangerRed = 0.f;

    // Client presentation state (non-replicated)
    bool bLocalPredictedDeploy = false;
    bool bWasDeployedAudio = false;
    float DeployAlpha = 0.f;
    float HitFlashAlpha = 0.f;
    float RegenGlowAlpha = 0.f;
    float DisplayedDangerRed = 0.f;
    uint32 PresentedHitRevision = 0;
    uint32 PresentedBreakRevision = 0;
    bool bLastRepEquipped = false;
    bool bWorldMeshesDirty = true;
    float NextWorldMeshScanTime = 0.f;
    bool bAssetsLoaded = false;
    bool bSecondaryVisual = false;

    // Headless QA audit override
    bool bAuditForceDeploy = false;
    float AuditIntegrity = 1.f;
    float AuditHitFlash = 0.f;
    float AuditDangerRed = 0.f;

    UPROPERTY(Transient) FAKMGunShieldVisualSlot FirstPersonVisual;
    UPROPERTY(Transient) TArray<FAKMGunShieldVisualSlot> ThirdPersonVisuals;
    TArray<TWeakObjectPtr<USkeletalMeshComponent>> CachedWorldMeshes;

    UPROPERTY(Transient) TObjectPtr<UStaticMesh> FirstPersonShieldMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> ShieldMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShieldMaterialAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BlockSoundAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DeploySoundAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BreakShatterSoundAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BreakPulseSoundAsset;
};
