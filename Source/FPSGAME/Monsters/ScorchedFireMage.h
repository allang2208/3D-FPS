#pragma once

#include "CoreMinimal.h"
#include "UnknownHumanoid.h"
#include "MonsterCoreStats.h"
#include "ScorchedFireMage.generated.h"

class USkeletalMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USoundBase;
class UStaticMesh;
class UFPSFireMagicComponent;
class UFPSFireTornadoComponent;

/**
 * Boss 「侵蚀魔法师·Павел」 (`AScorchedFireMage : public AUnknownHumanoid`):
 *  - Body & Scale: Male player body (`SK_Jason_Base`) uniformly scaled **1.25x (+25%)** matching
 *    `BlueCrystalKnight` Boss stature (~226 cm tall, capsule R=44 / HH=102 cm matching HandBrain NavMesh).
 *  - Custom Repaired Head: `/Game/Monsters/ScorchedFireMage/Meshes/SK_ScorchedFireMage_Head` (V4 scale-matched,
 *    0 back-of-head holes via watertight parametric dark hair core, synced zero-lag via `SetLeaderPoseComponent`).
 *  - Equipment: Observatory Scholar Set (`观星秘学者套装`: Robe [Plan A Chaos Cloth], Gloves, Pants, Boots) +
 *    5-Slot Modified Fire Apprentice Staff (`magma_core` + `heat_crown` + `crit_rune` + `flame_pendant` + `chain_mana`).
 *  - Boss Magic Crystal Shield (exact `BlueCrystalKnight` shield system):
 *      * 840 MaxShield displayed on Monster Shield Bar UI (`+N 盾`), regens after 6.5s non-hit window (14s after break).
 *      * Shattering shield triggers 360° R=550 cm Magic AoE + 5.0s Slow (`ABlueCrystalPulseBurstVFX` + audio).
 *  - Full Combat Arsenal (Dragon Breath explicitly disabled; ALL 6 active attacks equipped with `MonsterSpellAim` lead prediction!):
 *      1) 火球术 (`fireball`, CD 3.0s) — Default normal attack with ballistic intercept lead.
 *      2) 陨星术 (`meteor`, CD 12.0s) — Wall-clamped fall-time predictive ground strike.
 *      3) 火龙卷 (`fireTornado`, CD 15.0s) — Moving-vortex intercept lead corridor launch.
 *      4) 烈焰护甲 (`flameArmor`) — Predictive close-approach flame aura ignition.
 *      5) 地面突起魔晶锥 (`AConstructGlacialDomainAttack`, CD 45.0s) — Predictive 1.15s ground crystal cone eruption (reused SFX).
 *      6) 近身左手重拳 (`PavelLeftPunch` / `PavelLeftPunchCharge`, 50/50 Colab #1/#4 random draw, 0.55s raised-fist windup +
 *         76-filament 1-draw-call converging blue lines VFX) — Physical damage + 5.0 m (`500 cm`) knockback + 1.5s stun!
 *  - Biomechanical 60fps Animations (`A_Pavel_CastGather`, `A_Pavel_CastRelease`, `A_Pavel_LeftPunch`, `A_Pavel_LeftPunch_Charge`)
 *    with V3 zero-flip 1-DOF elbow hinge, V9 upperarm/forearm twist distribution, and 19-bone MetaHuman boxer fist.
 */
UCLASS(Blueprintable)
class FPSGAME_API AScorchedFireMage : public AUnknownHumanoid
{
	GENERATED_BODY()

public:
	AScorchedFireMage();

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	virtual FText GetDisplayNameText() const override { return FText::FromString(TEXT("侵蚀魔法师·Павел")); }
	virtual void CoreStats(FMonsterCoreStats& Out) const override;
	virtual FVector AimOrigin() const override;
	virtual bool CanAttack(APawn* Target) const override;
	virtual bool StartAttack(APawn* Target) override;
	virtual float TakeDamage(float Amount, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// ── Core Boss Stats (Lv.8 Mine Cavern Final Boss parity with BlueCrystalKnight) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Stats")
	int32 BossLevel = 8;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Stats")
	EMonsterRank BossRank = EMonsterRank::Boss;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Stats")
	float BossMaxHealth = 3600.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Stats")
	int32 BossExperienceReward = 320;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Appearance")
	float ModelScale = 1.25f;

	// ── Magic Crystal Shield (BlueCrystalKnight Parity) ──────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Shield")
	float MaxShield = 840.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category="ScorchedFireMage|Shield")
	float CurrentShield = 840.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Shield", meta=(Units="s"))
	float ShieldRegenDelay = 6.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Shield", meta=(Units="s"))
	float ShieldBreakRebuildDelay = 14.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Shield")
	float ShieldRegenPerSecond = 84.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Shield")
	float ShieldBreakDamage = 88.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Shield", meta=(Units="cm"))
	float ShieldBreakRadius = 550.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Shield", meta=(Units="s"))
	float ShieldBreakSlowSeconds = 5.0f;

	// ── Special Attack Tuning ────────────────────────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float FireballCooldownSeconds = 3.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float MeteorCooldownSeconds = 12.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float FireTornadoCooldownSeconds = 15.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float DragonBreathCooldownSeconds = 30.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float CrystalDomainCooldownSeconds = 45.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="cm"))
	float CrystalDomainCastRange = 1650.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="cm"))
	float CrystalDomainRadius = 560.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float CrystalDomainWindup = 1.15f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat")
	float CrystalDomainDamage = 78.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="cm"))
	float LeftPunchTriggerRange = 290.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="cm"))
	float LeftPunchHitReach = 335.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float LeftPunchWindupSeconds = 0.55f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float LeftPunchCooldownSeconds = 6.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat")
	float LeftPunchPhysicalDamage = 68.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="cm"))
	float LeftPunchKnockbackCM = 500.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ScorchedFireMage|Combat", meta=(Units="s"))
	float LeftPunchStunSeconds = 1.5f;

protected:
	virtual void BeginPlay() override;
	virtual bool ShouldAutoConfigureOnBeginPlay() const override { return false; }
	virtual bool ShouldUseCustomPresentation() const override { return true; }
	virtual void RefreshCustomPresentation() override;
	virtual bool ShouldAllowBowBackupSwap() const override { return false; }
	virtual void OnStatsCached() override;
	virtual void ReleaseAttack() override;
	virtual int32 GetKillExperienceReward() const override { return BossExperienceReward; }

private:
	bool ConfigureScorchedMageAuthority();
	bool CanStartLeftPunch(APawn* Target) const;
	bool CanStartCrystalDomain(APawn* Target) const;
	void ExecuteCrystalDomainCast(APawn* Target);
	void ExecuteLeftPunchImpact(APawn* Target);
	void TickShieldRegeneration(float DeltaSeconds);
	void TriggerShieldBreakExplosion();
	void StartLeftPunchChargeVFXLocal(float DurationSeconds, float InitialElapsedSeconds, bool bPlaySwingAudio);
	void UpdateLeftPunchChargeVFX(float DeltaSeconds);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastShieldBreakFX(FVector_NetQuantize Origin);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastLeftPunchChargeFX(float DurationSeconds);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastLeftPunchImpactFX(FVector_NetQuantize FistLocation);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastCrystalDomainCue(FVector_NetQuantize Location, bool bRelease);

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> CustomHeadMesh;

	UPROPERTY()
	TObjectPtr<UFPSFireMagicComponent> FireMagicComp;

	UPROPERTY()
	TObjectPtr<UFPSFireTornadoComponent> FireTornadoComp;

	// Client-only 1-draw-call converging blue energy lines ISM for the 0.55s Left Punch windup (zero Dedicated Server cost)
	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> LeftPunchLinesISM;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> LeftPunchLineMID;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> EnergyLineMesh;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> EnergyLineMaterial;

	UPROPERTY(Transient)
	TObjectPtr<USoundBase> ShieldBreakSound;

	UPROPERTY(Transient)
	TObjectPtr<USoundBase> CrystalCastSound;

	UPROPERTY(Transient)
	TObjectPtr<class USoundAttenuation> CrystalSpellAtten;

	UPROPERTY(Transient)
	TObjectPtr<USoundBase> LeftPunchImpactSound;

	UPROPERTY(Transient)
	TObjectPtr<USoundBase> LeftPunchSwingSound;

	float LastStaffChargeVisual = -1.f;
	double LastShieldDamagedTime = -100.0;
	float ShieldBreakCooldownRemaining = 0.f;
	double NextCrystalDomainAt = 0.0;
	double NextLeftPunchAt = 0.0;

	// Client-only Left Punch converging line animation clock (with Late-Join / packet-loss fallback via Motion.Started)
	bool bLeftPunchVFXActive = false;
	float LeftPunchVFXElapsed = 0.f;
	float LeftPunchVFXDuration = 0.55f;
	double LastLeftPunchVFXStarted = -1.0;

	// Authority-only synced world-space forward lunge for Colab full-body punch variants (#1 & #4)
	FVector LeftPunchLungeDir = FVector::ForwardVector;
	float LeftPunchLungeTotalCM = 0.f;
	float LeftPunchLungeMovedCM = 0.f;
};
