#pragma once

#include "CoreMinimal.h"
#include "LanternHuskMonster.h"
#include "MonsterContextSteering.h"
#include "CandleHuskMonster.generated.h"

class UAnimSequence;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class UStaticMeshComponent;

/**
 * 持烛魔偶 (ACandleHuskMonster — 树篱迷宫异位面 · Lv5 普通级中距魔导构装体):
 * - 与提灯畸偶 (ALanternHuskMonster) 同源构造（水密流形躯干 + V3.7b 五舌破布长袍 + Plan A 零穿模 Chaos Cloth +
 *   哥特铁笼提灯头模与苍绿断手魔晶 + 缝合苍绿前臂与黑铁腕箍），手持 180 cm 加长双握柄 5 烛哥特锻铁长柄烛台
 *   (SM_CandleHusk_Candelabra / SK_CandleHusk)，前握柄由右手锁握、后螺旋皮革握柄由左手双手协同发力。
 * - 5 处烛芯挂点 (candle_wick_1..5) 严格复用项目认可火焰源 NS_TorchFlame 的蜡烛尺度副本 NS_CandleHusk_CandleFlame（ue5-lighting-workflow §3.6），
 *   配合单盏无影暖金烛光点光 (k=7.5, Unitless, R=260 cm, 13.3 Hz 微曳)；客户端专属渲染、28 m 距离休眠、死亡立即熄灭，
 *   Dedicated Server 零火焰/零点光/零动画开销。
 * - 战斗标准对齐矿工标准攻击距离（MonsterCombatTuning::LongMeleeRange = 190×1.5 = 285 cm，EffectiveReach = 315 cm，
 *   触发 275 cm，停步 245 cm，表面距离扣减 + 双射线胸/眼近战视线 + 冰墙/防线拦截）：
 *     1) 双手腰胸水平冲刺直刺（C3 / C4 随机播放，2.25s @ 60fps）：中距 240..880 cm 触发，权威端 Context Steering 地面防坠冲刺，
 *        冲刺出手全过程拆分为 5 次连续物理判定（0.54 / 0.78 / 1.04 / 1.28 / 1.52 s，4×0.36× + 终结 0.56× 物理伤害与击退，弹反即刻打断）。
 *     2) 双手爆发二连刺（B4 V3.5，1.75s @ 60fps）：近距 <= 275 cm 触发，0.11s 爆发甩刺 + 顿挫定帧，2 次独立物理判定（第一刺 0.82× → 急撤蓄力重定向 → 第二刺深突终结 1.18× + 强击退）。
 *     3) 双手烛台急速横扫（RightHookSlash V3.5，1.15s @ 60fps，0.12s 163° 甩劈 + 重击顿挫）与头部冷蓝能量球（HeadArcaneOrb，远程 5s 减速）。
 */
UCLASS(Blueprintable, Placeable)
class FPSGAME_API ACandleHuskMonster : public ALanternHuskMonster
{
	GENERATED_BODY()

public:
	ACandleHuskMonster(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	// ── IMonsterAIContract Overrides (Miner Standard Combat Reach) ────────
	virtual float GetMonsterStopRange() const override;
	virtual float GetMonsterVerticalTolerance() const override { return PolearmVerticalToleranceCM; }

	// ── Miner-Standard Polearm Hitbox Tuning ──────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|Standard", meta = (Units = "cm"))
	float StandardMeleeReachGraceCM = 30.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|Standard", meta = (Units = "cm"))
	float PolearmVerticalToleranceCM = 145.f;

	// ── Attack 1: 5-Hit Continuous Horizontal Charge Thrust (C3 / C4 Random) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|ChargeThrust", meta = (Units = "cm"))
	float ChargeThrustMinRange = 300.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|ChargeThrust", meta = (Units = "cm"))
	float ChargeThrustMaxRange = 980.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|ChargeThrust", meta = (Units = "cm/s"))
	float ChargeThrustSpeedCM = 510.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|ChargeThrust", meta = (Units = "cm"))
	float ChargeThrustCorridorHalfWidthCM = 72.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|ChargeThrust")
	float ChargeThrustTickDamageMultiplier = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|ChargeThrust")
	float ChargeThrustFinisherDamageMultiplier = 0.60f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|ChargeThrust", meta = (Units = "s"))
	float ChargeThrustCooldown = 6.8f;

	// ── Attack 2: B4 2-Hit Escalating Burst Double Thrust ─────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|DoubleThrust", meta = (Units = "cm"))
	float DoubleThrustTriggerRange = 275.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|DoubleThrust", meta = (Units = "cm"))
	float DoubleThrustCorridorHalfWidthCM = 78.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|DoubleThrust")
	float DoubleThrustHit1Multiplier = 0.80f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|DoubleThrust")
	float DoubleThrustHit2Multiplier = 1.20f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Combat|DoubleThrust", meta = (Units = "s"))
	float DoubleThrustCooldown = 4.2f;

	// ── Dedicated 60fps 2-Handed Polearm Thrust Animations ────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Animation")
	TObjectPtr<UAnimSequence> ChargeThrustC3Clip;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Animation")
	TObjectPtr<UAnimSequence> ChargeThrustC4Clip;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CandleHusk|Animation")
	TObjectPtr<UAnimSequence> BurstDoubleThrustClip;

	/** Warm beeswax candlelight attached to central candle wick (client-only, no shadows, k=7.5). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "CandleHusk|Visual")
	TObjectPtr<UPointLightComponent> CandelabraGlowLight;

	/** Reused project-approved flame Niagara system attached onto sockets candle_wick_1..5 (client-only). */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UNiagaraComponent>> CandleFlameComponents;

protected:
	virtual const TCHAR* GetVisualMeshPath() const override;
	virtual const TCHAR* GetCorpseMeshPath() const override;
	virtual void EnsureAssetsLoaded() override;
	virtual void UpdateLanternGlowVisuals(float DeltaSeconds) override;
	virtual bool UseCorpsePresentation() override;
	virtual void ReleaseWeaponsOnDeath(const FVector& HandoffLinearVelocity) override;
	virtual bool SelectAttackFor(APawn* Candidate, ELanternHuskAttackKind& OutKind) const override;
	virtual UAnimSequence* GetClipFor(ELanternHuskAttackKind Kind) const override;
	virtual float GetDurationFor(ELanternHuskAttackKind Kind) const override;
	virtual void StepActiveAttack(float PrevTime, float CurTime, float DeltaSeconds) override;
	virtual void OnAttackStarted(ELanternHuskAttackKind Kind, double Now) override;
	virtual void OnAttackEndedOrInterrupted() override;

private:
	UFUNCTION()
	void OnCandelabraHit(UPrimitiveComponent* Part, AActor* Other, UPrimitiveComponent* OtherPart,
		FVector NormalImpulse, const FHitResult& Hit);

	void SetupCandleFlames();
	void SetCandleFlamesActive(bool bActive);
	void SleepDroppedCandelabra();

	float GetMinerStandardBaseReachCM() const;
	float GetMinerStandardEffectiveReachCM() const;
	float GetTargetBodyRadius(const AActor* Actor) const;
	float GetSurfaceDist2D(const AActor* Actor) const;
	bool HasPolearmMeleeSight(const AActor* Actor) const;
	bool CanStartGroundThrustCharge() const;
	void RestoreChargeWalkSpeed();
	void StepGroundSteeredThrust(float PeakSpeedCM, float EnvAlpha, float YawInterpSpeed, float DeltaSeconds);
	void EvaluatePolearmCorridorHit(
		float EffectiveReachCM,
		float HalfWidthCM,
		float DamageMultiplier,
		float KnockbackSpeed,
		float KnockbackLift,
		bool bResetHitSet);
	void EvaluatePolearmArcHit(
		float EffectiveReachCM,
		float HalfArcDeg,
		float DamageMultiplier,
		float KnockbackSpeed,
		float KnockbackLift);

	double NextChargeThrustAt = 0.0;
	double NextDoubleThrustAt = 0.0;

	uint8 ChargeThrustHitMask = 0;
	bool bDoubleThrustHit2Reset = false;
	bool bChargeSpeedOverrideActive = false;
	FMonsterSteerMemory ChargeSteerMemory;

	mutable TWeakObjectPtr<const AActor> CachedSightTarget;
	mutable double CachedSightAt = -100.0;
	mutable FVector CachedSightMyLoc = FVector::ZeroVector;
	mutable FVector CachedSightTargetLoc = FVector::ZeroVector;
	mutable bool bCachedSightResult = false;

	float CandleFlickerClock = 0.f;
	float CandleFlickerAccumulator = 0.f;
	bool bCandleFlamesWanted = false;
	bool bCandleFlamesExtinguished = false;
	bool bCandelabraDropped = false;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> DroppedCandelabraAsset;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> DroppedCandelabraMesh;

	FTimerHandle CandelabraSleepTimer;
};
