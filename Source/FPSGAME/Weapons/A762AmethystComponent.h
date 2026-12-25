#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "A762AmethystComponent.generated.h"

class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInterface;
class USoundBase;
struct FColdSteelItem;

USTRUCT()
struct FA762AmethystState
{
    GENERATED_BODY()
    UPROPERTY() FString Instance;
    UPROPERTY() int32 Stacks = 0;
    UPROPERTY() double EndServerTime = 0.;
    UPROPERTY() uint32 Revision = 0;
    UPROPERTY() uint32 ReloadPulseRevision = 0;
    UPROPERTY() double LastReloadPulseServerTime = 0.;
    UPROPERTY() bool bEquipped = false;
    UPROPERTY() bool bMagDimmed = false;
};

USTRUCT()
struct FA762AmethystMeshMIDSet
{
    GENERATED_BODY()
    TWeakObjectPtr<USkeletalMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Body;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Handguard;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Gold;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Crystal;
    float LastOverload = -1.f;
    float LastMagEnergy = -1.f;
    float LastWave = -99.f;
};

USTRUCT()
struct FA762AmethystMistWisp
{
    GENERATED_BODY()
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MID;
    FVector Position = FVector::ZeroVector;
    FVector Velocity = FVector::ZeroVector;
    float Age = 0.f;
    float Lifetime = 0.f;
    float StartScale = 1.f;
    float Roll = 0.f;
    bool bActive = false;
};

/** Server-authoritative state + realistic 1P/3P/MP VFX driver for A762 "魔力紫水晶能量系统".
 *  Dedicated Server runs zero MID/mist/audio work while maintaining exact stack, mana-drain, and milestone parity. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UA762AmethystComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UA762AmethystComponent();

    void Configure(const UColdSteelStatusModel* InProfile);
    bool IsEquipped() const;
    bool IsEquippedFor(const FString& Instance) const;
    int32 ActiveStacks() const;
    /** Stacks currently stored on the player's equipped A762 Amethyst (preserved across weapon swaps while equipped; cleared immediately on unequip). */
    int32 StoredStacks() const;
    float RemainingSeconds() const;
    bool ShouldDrainMana() const;

    float PhysicalDamageMultiplier() const;
    float FireRateMultiplier() const;
    float CritRateBonusPercent() const;
    float StabilityBonus() const;
    float RecoilMultiplier() const;
    float ReloadSpeedMultiplier() const;
    float MoveSpeedMultiplier() const;

    /** Server-authoritative kill stack gain (+1 up to 20, refreshes 600s). */
    void NotifyKill();
    /** Local + cosmetic shot impulse (bumps sustained-fire overload resonance). */
    void NotifyShot();
    /** Reload events: MagOut dims translucent mag crystal; MagInsert triggers upward gold-rim conduction wave + crystal chime. */
    void NotifyReloadMagOut();
    void NotifyReloadMagInsert();
    void NotifyWorldWeaponChanged();
    /** Immediate death cleanup (authority clears replicated stacks; client hides VFX/HUD without reapplying profile). */
    void HandleOwnerDeath();
    void ClearStacks(bool bForceReapply);

    static const UA762AmethystComponent* From(const UColdSteelStatusModel* Model);
    static const UA762AmethystComponent* ForItem(const UColdSteelStatusModel* Model, const FColdSteelItem& Item);

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(ReplicatedUsing=OnRep_State) FA762AmethystState State;
    UFUNCTION() void OnRep_State();

    UFUNCTION(Server, Unreliable) void ServerReportReloadEvent(bool bMagDimmed, bool bTriggerPulse);
    UFUNCTION(Server, Reliable) void ServerClearStacksOnUnequip(const FString& UnequippedInstance);

    double ServerClock() const;
    bool HasEquippedTrackedWeapon() const;
    void SyncStatusTile();
    void RefreshCharacterStats();
    void StartLocalConductionWave(bool bPlayAudio);
    void UpdatePresentation(float DeltaTime);
    void RefreshCachedWorldMeshes();
    void PushParametersToMesh(USkeletalMeshComponent* Mesh, FA762AmethystMeshMIDSet& Cache, float Overload, float MagEnergy, float Wave);
    void PrewarmMistPool();
    void SpawnVentMistWisp(USkeletalMeshComponent* HostMesh, bool bFirstPerson, float Overload);
    void TickVentMist(float DeltaTime, bool bVisible);
    void HideAllMist();

    TWeakObjectPtr<const UColdSteelStatusModel> Profile;
    FString EquippedInstance;

    // Client presentation states (never replicated)
    float FireHeat = 0.f;
    float FireHeatCooldown = 0.f;
    float DisplayedMagEnergy = 1.f;
    float MagSurgeBonus = 0.f;
    float ConductionWaveProgress = -1.f;
    float MistSpawnAccum = 0.f;
    int32 LastPublishedTileStacks = -1;
    uint32 PresentedReloadPulseRevision = 0;
    uint32 LastUnequipReportedRevision = 0;
    FString LastUnequipReportedInstance;
    int32 PresentedStacks = 0;
    bool bWorldMeshesDirty = true;
    float NextWorldMeshScanTime = 0.f;

    UPROPERTY(Transient) FA762AmethystMeshMIDSet FirstPersonMIDs;
    UPROPERTY(Transient) TArray<FA762AmethystMeshMIDSet> ThirdPersonMIDs;
    TArray<TWeakObjectPtr<USkeletalMeshComponent>> CachedWorldMeshes;
    UPROPERTY(Transient) TArray<FA762AmethystMistWisp> MistPool;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MistPlaneMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> MistBaseMaterial;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ReloadChimeSound;
};
