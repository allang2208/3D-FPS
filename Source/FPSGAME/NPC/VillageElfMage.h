#pragma once

#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Character.h"
#include "ElfRescueFade.h"
#include "ResidentConversation.h"
#include "../Combat/CoreCombatFormula.h"
#include "../Skills/FireballTypes.h"
#include "../Skills/FireMagicTypes.h"
#include "../Skills/FireTornadoTypes.h"
#include "VillageElfMage.generated.h"

class UAnimSequence;
class UAudioComponent;
class AColdSteelDoubleDoor;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class USkeletalMeshComponent;
class USoundBase;
class UStaticMeshComponent;
struct FStreamableHandle;

/** Replicated combat & balcony-defense state for the Elf Archmage. */
UENUM(BlueprintType)
enum class EElfMageDefenseState : uint8
{
    AtDesk,
    MovingToBalcony,
    BalconyWatch,
    Repositioning,
    CastGatherFast,
    CastReleaseFast,
    CastGatherHeavy,
    CastReleaseHeavy,
    ChannelDragonBreath,
    ReturningToDesk,
};

/** All 5 Fire Magic spells mastered by the Elf Archmage. */
UENUM()
enum class EElfMageFireSpell : uint8
{
    None,
    Fireball,
    FireTornado,
    FlameArmor,
    Meteor,
    DragonBreath,
};

/** Balanced Archmage Lv.12 profile (CoreCombatFormula::Player + skills.json curves + ally fire-support balance). */
namespace ElfMageProfile
{
    inline constexpr int32 ArchmageLevel = 12;
    // 84-pt senior Archmage attribute budget: STR 6, DEX 12, INT 26, CON 14, WIS 16, LUCK 10
    // -> MaxHp 350, MaxMp 510, Base MAtk 47, Def 18, MDef 27, Base Crit 12% (+10% staff = 22%).
    inline constexpr CoreCombatFormula::Attributes BaseAttributes{ 6., 12., 26., 14., 16., 10. };

    // Ally fire-support scaling: keeps authentic Lv.12 Archmage identity without solo-wiping night raids.
    // Calibrated against raid zombies (250..600 HP), Mutant3 (2000 HP), and village archer (~40 DPS).
    inline constexpr float AllySpellDamageScale = 0.30f;       // Direct spell damage scale (~186 Fireball, ~480 Meteor)
    inline constexpr float AllyBurnMagicScale = 0.40f;         // Proportional burn DoT MAtk scale
    inline constexpr float StaffFireDamageBonus = 0.15f;       // Heat Crown (NPC-balanced +15% fire damage)
    inline constexpr float StaffMagicDamageBonus = 0.05f;      // Chain Mana (NPC-balanced +5% magic damage)
    inline constexpr float StaffMagicCritBonus = 10.0f;        // Crit Rune (total 22% crit)
    inline constexpr float StaffMagicPenetration = 0.08f;      // Arcane Mastery penetration (8%)
    inline constexpr float StaffFireballRadiusScale = 1.00f;   // Clean 2.7 m courtyard blast radius
    inline constexpr float StaffPendantBurnMul = 0.22f;        // Flame Pendant burn multiplier
    inline constexpr float StaffPendantBurnSec = 2.5f;

    // Fire Spell Mastery Levels (seasoned village support tier)
    inline constexpr int32 FireballLevel = 6;
    inline constexpr int32 FireTornadoLevel = 6;
    inline constexpr int32 FlameArmorLevel = 6;
    inline constexpr int32 MeteorLevel = 6;
    inline constexpr int32 DragonBreathLevel = 6;

    // Tactical Engagement Ranges (cm)
    inline constexpr float SpellRangeFireballCM = 3400.f;
    inline constexpr float SpellRangeMeteorCM = 3200.f;
    inline constexpr float SpellRangeFireTornadoCM = 2600.f;
    inline constexpr float SpellRangeDragonBreathCM = 1400.f;
    inline constexpr float BreachAlertScanRadiusCM = 16000.f;
    inline constexpr float VillageIntrusionRadiusCM = 5200.f;

    // Per-Spell Cooldowns (s) & Mandatory Inter-Cast Breathing Intervals (s)
    inline constexpr float CooldownFireball = 5.5f;
    inline constexpr float CooldownFireTornado = 34.0f;
    inline constexpr float CooldownFlameArmor = 45.0f;
    inline constexpr float CooldownMeteor = 48.0f;
    inline constexpr float CooldownDragonBreath = 26.0f;

    // Global cadence & heavy-AoE lockout so the Archmage paces & repositions naturally instead of chaining spells
    inline constexpr float BalconyArriveCastDelay = 0.9f;
    inline constexpr float GlobalCastGapBuffMin = 2.4f;
    inline constexpr float GlobalCastGapBuffMax = 3.2f;
    inline constexpr float GlobalCastGapFastMin = 3.2f;
    inline constexpr float GlobalCastGapFastMax = 4.4f;
    inline constexpr float GlobalCastGapHeavyMin = 5.2f;
    inline constexpr float GlobalCastGapHeavyMax = 6.8f;
    inline constexpr float HeavySpellShareGap = 15.0f;

    inline constexpr float FlameArmorDuration = 20.0f;
    inline constexpr float FlameArmorDamageReduction = 0.25f;
    inline constexpr float DragonBreathDuration = 2.4f;
    inline constexpr float RetreatRecoverySeconds = 15.0f;
    inline constexpr float PostClearWatchSeconds = 8.0f;
    inline constexpr float WalkSpeedCM = 205.f;
    inline constexpr float BalconyStrideSpeedCM = 270.f;
    inline constexpr float JogSpeedCM = 345.f;
}

/**
 * Elf Archmage NPC (SK_ElfMage + A_ElfMage_Idle + native Kaitlin player Staff/Cast/Locomotion animations).
 * Dual-mode:
 *  - Captive inside the hilltop Witch's Hut arcane cage during the "Rescue the Mage" quest.
 *  - Permanent Magic Supplies Shop owner at her 2F Executive Office who responds to village wall breaches
 *    or monster intrusions by moving out onto the 2F wrap-around L-balcony and casting all 5 Fire Magic spells.
 */
UCLASS()
class FPSGAME_API AVillageElfMage : public ACharacter
{
    GENERATED_BODY()

public:
    AVillageElfMage();
    static constexpr float CapsuleHalfHeight = 86.f;
    static constexpr float CapsuleRadius = 32.f;

    static FTransform GetStandingTransform(const AActor& MagicShopSite);
    void SetCaptiveMode(bool bInCaptive);
    bool IsCaptive() const { return bCaptive; }
    bool IsFadingOut() const { return bRescueFadingOut; }
    bool IsDefending() const { return !bCaptive && DefenseState != EElfMageDefenseState::AtDesk; }
    bool IsCastingSpell() const;
    EElfMageDefenseState GetDefenseState() const { return DefenseState; }
    EElfMageFireSpell GetActiveSpell() const { return ActiveSpell; }
    float GetHealth() const { return Health; }
    float GetMaxHealth() const { return MaxHealth; }

    void BeginRescueFadeOut(float DurationSec = 1.85f);
    bool CanServe(const APawn* Pawn) const;
    void SetLocalConversation(APlayerController* Player);

    virtual float TakeDamage(float Amount, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
    virtual FVector GetPawnViewLocation() const override;
    virtual FRotator GetBaseAimRotation() const override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void OnRep_ReplicatedMovement() override;

protected:
    virtual void BeginPlay() override;

private:
    // --- Replicated Identity & Vitals ---
    UPROPERTY(ReplicatedUsing=OnRep_Captive) bool bCaptive = false;
    UPROPERTY(ReplicatedUsing=OnRep_RescueFadingOut) bool bRescueFadingOut = false;
    UPROPERTY(Replicated) float Health = 350.f;
    UPROPERTY(Replicated) float MaxHealth = 350.f;

    // --- Replicated Defense & Spell Presentation State ---
    UPROPERTY(ReplicatedUsing=OnRep_DefenseState) EElfMageDefenseState DefenseState = EElfMageDefenseState::AtDesk;
    UPROPERTY(ReplicatedUsing=OnRep_DefenseState) EElfMageFireSpell ActiveSpell = EElfMageFireSpell::None;
    UPROPERTY(ReplicatedUsing=OnRep_DefenseState) double DefenseStateStartedAt = 0.0;
    UPROPERTY(Replicated) float DefenseStateDuration = 0.5f;
    UPROPERTY(Replicated) float RepMoveSpeed = 0.f;
    UPROPERTY(Replicated) float RepAimPitchDeg = 0.f;
    UPROPERTY(ReplicatedUsing=OnRep_FlameArmor) bool bFlameArmorActive = false;
    UPROPERTY(ReplicatedUsing=OnRep_DragonBreath) bool bDragonBreathActive = false;
    UPROPERTY(Replicated) FRotator DragonAimRotation = FRotator::ZeroRotator;

    UFUNCTION() void OnRep_Captive();
    UFUNCTION() void OnRep_RescueFadingOut();
    UFUNCTION() void OnRep_DefenseState();
    UFUNCTION() void OnRep_FlameArmor();
    UFUNCTION() void OnRep_DragonBreath();
    UFUNCTION(NetMulticast, Unreliable) void MulticastPlaySpellCastSfx(FVector_NetQuantize Origin, float Volume, float Pitch);
    UFUNCTION(NetMulticast, Unreliable) void MulticastSpawnArmorSpark(FVector_NetQuantize Location);

    // --- Appearance, Conversation, Client Smoothing & Rescue Fade ---
    FResidentConversationFacing Facing;
    FElfRescueFadeController RescueFade;
    FVector ClientRepTargetLoc = FVector::ZeroVector;
    FRotator ClientRepTargetRot = FRotator::ZeroRotator;
    bool bHasClientRepTarget = false;
    bool bAppearanceReady = false;
    bool bDefenseAssetsReady = false;
    bool bUsingDefenseAnim = false;
    TArray<FTransform> CachedStaffFingerLocals;

    void ApplyAppearance();
    void ReleaseAppearance();
    void UpdateTickAndNetCadence();
    void RequestDefenseAssets();
    void OnDefenseAssetsLoaded();
    void EnsureFireStaffAttached();
    void RefreshDefensePresentation(bool bForceSnap = false);
    void UpdateAnimInstanceMotion(float DeltaSeconds, bool bSnapImmediate = false);
    FVector GetStaffCrystalTipWorld() const;

    // --- Modular Masterwork Fire Staff + Player Animation Clips ---
    TSharedPtr<FStreamableHandle> DefenseAssetHandle;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> StaffRoot;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> StaffParts;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipIdle;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipWalk;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipJog;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipStaffCarry;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCastGatherFast;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCastReleaseFast;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCastGatherHeavy;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCastReleaseHeavy;

    // --- Fire Spell Presentation Assets (Loaded Asynchronously, Shared Across All 5 Spells) ---
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> FireballCoreFX;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> FireballTrailFX;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> FireballImpactFX;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> FireballWaveMat;
    UPROPERTY(Transient) TObjectPtr<USoundBase> FireballImpactSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> FireCastSound;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> FlameArmorBodyFX;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> FlameArmorWeaponFX;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> FireSparksFX;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> DragonVolumeFX;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DragonStartSfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DragonLoopSfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DragonStopSfx;
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> FireTornadoAssets;

    // --- Live Local VFX/Audio Instances (Flame Armor + Dragon Breath) ---
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ActiveArmorBodyFX;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ActiveArmorStaffFX;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ActiveDragonFX;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ActiveDragonLoopAudio;
    float DragonOcclusionTimer = 0.f;
    bool bDragonWasPresented = false;

    void SyncFlameArmorVisuals(float DeltaSeconds);
    void SyncDragonBreathVisuals(float DeltaSeconds);
    void StopDragonBreathVisuals();
    void CleanupSpellVisuals();

    // --- Server-Authoritative Balcony Defense AI (Office <-> Continuous 12.16 m L-Balcony) ---
    TWeakObjectPtr<AActor> MagicShopSite;
    TWeakObjectPtr<AColdSteelDoubleDoor> BalconyDoor;
    TWeakObjectPtr<AActor> CurrentTarget;

    // Hybrid Office Waypoints (0=Desk, 1=OfficeAisle, 2=DoorInside, 3=DoorThresh, 4=BalconyDoorS)
    // + Continuous 1D L-Balcony spline parameter S in [0..1216 cm] (North Wing 0..298 -> NW Corner -> West Wing 298..1216)!
    int32 OfficeNodeIndex = 0;       // 0..4 when indoors / crossing doorway
    TArray<int32> OfficePath;
    int32 OfficePathCursor = 0;
    bool bOnBalcony = false;
    float CurrentBalconyS = 764.f;   // 764 cm = exact W2M French balcony doorway!
    float GoalBalconyS = 764.f;
    float LastCastBalconyS = -1000.f;
    int32 CastsSinceReposition = 0;
    float CurrentMoveSpeedCM = 0.f;
    double NextPatrolShiftAt = 0.0;
    bool bBalconyDoorOpenedByMage = false;

    double NextSituationScanAt = 0.0;
    double NextCombatDecisionAt = 0.0;
    double LastThreatSeenAt = -100.0;
    double RecoverUntil = 0.0;
    double StateTimer = 0.0;
    double FlameArmorExpiresAt = 0.0;
    float FlameArmorAuraClock = 0.f;
    double DragonExpiresAt = 0.0;
    float DragonDamageClock = 0.f;
    TMap<TWeakObjectPtr<AActor>, int32> DragonTargetHitCounts;

    // Per-Spell & Global-Cadence Next-Ready Timestamps (Server Clock)
    double NextGlobalCastAt = 0.0;
    double NextHeavySpellAt = 0.0;
    double NextFireballAt = 0.0;
    double NextFireTornadoAt = 0.0;
    double NextFlameArmorAt = 0.0;
    double NextMeteorAt = 0.0;
    double NextDragonBreathAt = 0.0;

    // Committed Cast Target Context (Contact-synchronized release!)
    EElfMageFireSpell PendingSpell = EElfMageFireSpell::None;
    FVector PendingTargetPoint = FVector::ZeroVector;
    FVector PendingTargetNormal = FVector::UpVector;
    TWeakObjectPtr<AActor> PendingTargetActor;
    float PendingGatherDuration = 0.45f;
    float PendingReleaseDuration = 0.72f;
    float PendingContactDelay = 0.18f;
    bool bPendingSpellReleased = false;

    // AI Helpers (implemented in VillageElfMageDefense.cpp)
    void ResolveShopContext();
    FVector OfficeNodeWorldLocation(int32 NodeIdx) const;
    FVector BalconyLocalFeetAtS(float S) const;
    FVector BalconyWorldAtS(float S) const;
    FVector BalconyOutwardNormalAtS(float S) const;
    float ComputeAimPitchToward(const FVector& TargetWorldPos) const;
    void StartMoveToBalconyS(float TargetS, EElfMageDefenseState MoveState);
    void StartReturnToDesk();
    bool StepMovement(float DeltaSeconds, float MaxSpeedCM);
    void TurnSmoothlyToward(const FVector& TargetWorldPos, float DeltaSeconds, float TurnRateDeg = 360.f);
    void SetBalconyDoorOpen(bool bOpen);
    bool IsBalconyDoorClear() const;
    void SetDefenseState(EElfMageDefenseState NewState, EElfMageFireSpell Spell = EElfMageFireSpell::None, float DurationSec = 0.5f);

    void TickAuthorityDefense(float DeltaSeconds);
    bool EvaluateDefenseAlert(TArray<AActor*>& OutHostiles, bool& bOutWallBreached) const;
    bool HasLineOfSightFrom(const FVector& EyePos, AActor* Target) const;
    float ChooseBestBalconyS(const TArray<AActor*>& Hostiles, bool bPreferFreshAngle) const;
    AActor* SelectPrimaryTarget(const TArray<AActor*>& Hostiles, int32& OutClusterCount, FVector& OutClusterCenter) const;
    bool TryChooseAndBeginSpell(const TArray<AActor*>& Hostiles, double Now);
    void ReleasePendingSpell(double Now);

    // 5 Fire Spell Builders & Executors
    FFireballCast BuildFireballSnapshot() const;
    FFireTornadoCast BuildFireTornadoSnapshot() const;
    FFireMagicCast BuildMeteorSnapshot() const;
    FFireMagicCast BuildDragonBreathSnapshot() const;
    FFireMagicCast BuildFlameArmorSnapshot() const;

    void ExecuteFireball(AActor* Target, const FVector& AimPoint);
    bool ExecuteFireTornado(AActor* Target, const FVector& TargetPoint);
    bool ExecuteMeteor(AActor* Target, const FVector& GroundPoint, const FVector& Normal);
    void ActivateFlameArmor(double Now);
    void TickAuthorityFlameArmor(float DeltaSeconds, double Now);
    void BeginDragonBreathChannel(AActor* Target, double Now);
    void TickAuthorityDragonBreath(float DeltaSeconds, double Now);
    void EndDragonBreathChannel();
    bool FindGroundBelow(const FVector& QueryPoint, FVector& OutPoint, FVector& OutNormal) const;
};
