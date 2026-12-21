#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "VexHeavySuppressorComponent.generated.h"

class UColdSteelStatusModel;

USTRUCT()
struct FVexHeavySuppressorState
{
    GENERATED_BODY()

    // Supports single-wield weapons plus independent left/right dual-wield pistols.
    UPROPERTY() FString ArmedInstanceA;
    UPROPERTY() FString ArmedInstanceB;
    UPROPERTY() uint32 Revision = 0;
};

/**
 * Server-authoritative Legendary passive driver for "重型VEX消音器" (VEX-30M Heavy, `vex_30m_heavy`):
 *  - Killing a target arms the weapon instance's next fired shot as an Empowered Round.
 *  - The next fired shot consumes the charge once at launch (shared across all pellets of that shot)
 *    and guarantees a Critical Hit on ANY body part hit with +50% bonus Critical Damage.
 *  - Replicates cleanly to the owning client for zero-latency HUD feedback; zero Tick overhead and
 *    100% dedicated-server safe.
 */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UVexHeavySuppressorComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UVexHeavySuppressorComponent();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    /** Server-authoritative: arm next shot for a specific weapon instance after a confirmed kill. */
    void ArmOnKillAuthority(const FString& WeaponInstance, AActor* Victim = nullptr);

    /** Server-authoritative fallback for indirect/DoT kills while actively holding a VEX-30M Heavy weapon. */
    void NotifyKillAuthority(AActor* Victim);

    /** Server-authoritative: atomically consume an armed empowered round at shot launch. */
    bool ConsumeEmpoweredShotAuthority(const FString& WeaponInstance);

    /** Client-side HUD prediction: clears the displayed armed badge immediately when firing. */
    void PredictConsumeLocal(const FString& WeaponInstance);

    /** Clears all armed charges on owner death. */
    void HandleOwnerDeath();

    /** Prunes charges for weapons that are no longer owned or no longer equip `vex_30m_heavy`. */
    void Configure(const UColdSteelStatusModel* InProfile);

    /** True if the given weapon instance currently has an empowered guaranteed-crit shot ready. */
    bool IsArmed(const FString& WeaponInstance) const;

    static bool IsValidKillVictim(const AActor* Victim, const AActor* Owner);

private:
    UPROPERTY(ReplicatedUsing=OnRep_State) FVexHeavySuppressorState State;
    UFUNCTION() void OnRep_State();

    // Transient owning-client prediction state (never authoritative).
    FString LocalConsumedInstanceA;
    FString LocalConsumedInstanceB;
    uint32 LocalConsumedRevision = 0;

    bool HasStoredInstance(const FString& WeaponInstance) const;
    bool RemoveStoredInstance(const FString& WeaponInstance);
};
