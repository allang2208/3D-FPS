#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "../Monsters/MonsterAIContract.h"
#include "HedgeWhisperStele.generated.h"

class UAudioComponent;
class UCapsuleComponent;
class UMaterialInstanceDynamic;
class UMonsterCombatComponent;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class EWhisperSteleMistColor : uint8
{
	Green  = 0, // 翠疫雾：每秒回复场地中怪物 1% 最大生命值
	Red    = 1, // 猩红雾：每秒令场地中玩家损失 1% 最大生命值
	Purple = 2, // 紫渊雾：场地中玩家移速 -25%，每秒损失 0.2 SAN
};

UENUM(BlueprintType)
enum class EWhisperStelePhase : uint8
{
	Active           = 0, // 出土缓慢旋转，持续喷吐对应颜色贴地薄雾，可受攻击
	Sinking          = 1, // 生命归零，正在缩入地下
	UndergroundRegen = 2, // 地下蓄能回血（无碰撞、不可攻击、雾气消散）
	Emerging         = 3, // 回血满值，正在重新破土升起
};

USTRUCT()
struct FWhisperSteleTurn
{
	GENERATED_BODY()

	UPROPERTY() double StartTime = 0.;
	UPROPERTY() uint8 FromQuarter = 0;
	UPROPERTY() int8 Direction = 0;
};

/**
 * T5 低语界碑花园可攻击诡雾界碑（AHedgeWhisperStele）
 *
 * - 实现 IMonsterAIContract + 挂载 UMonsterCombatComponent：像怪物一样可被所有枪械、弓箭、近战与法术攻击，
 *   瞄准与命中时自动接入标准顶部怪物血条与飘字（不计经验/击杀奖励/技能练级，免疫控制与击退）。
 * - 默认出土缓慢持续旋转，复用丘陵贴地薄雾管线（/Game/WorldGeneration/TemperateHills/MI_ValleyLowFog + Cube）
 *   在石碑四周与庭院地面铺展绿/红/紫三色高浓度缭绕贴地薄雾，同时从石像口缝喷吐对应颜色烟流。
 * - 生命值归零后缩入地下停止吐雾并恢复生命，回满后重新弹出继续旋转喷吐烟雾。
 * - 专服 0 渲染开销：贴地薄雾体积、Niagara 烟口、光源与摩擦音效均在 DedicatedServer 侧跳过。
 */
UCLASS()
class FPSGAME_API AHedgeWhisperStele final : public AActor, public IMonsterAIContract
{
	GENERATED_BODY()

public:
	AHedgeWhisperStele();

	// Legacy quarter-turn hook preserved for compatibility.
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "HedgeMaze")
	void TurnQuarter(bool bClockwise);

	/** Authority configuration called by AHedgeMazeDungeonGenerator when spawning the 4 T5 steles. */
	void ConfigureWhisperSteleAuthority(
		int32 InSteleIndex,
		EWhisperSteleMistColor InitialColor,
		const FVector& InArenaCenter,
		const FVector2D& InArenaHalfExtent = FVector2D(1280.f, 1280.f));

	/** Authority notification when T5 boss 「千唇聆渊者」 is defeated (steles stay fully active, interactive, and mist-emitting). */
	void SetArenaClearedAuthority(bool bCleared);

	/** Authority reset when T5 arena resets after an unattended wipe. */
	void ResetForEncounterAuthority();

	/** Resolves which equal quadrant (0..3) a world point belongs to inside T5:
	 *  bit 1 = (X >= Center.X), bit 0 = (Y >= Center.Y). */
	static int32 ResolveQuadrantIndex(const FVector& WorldPos, const FVector& InArenaCenter);

	/** Picks an independent random mist color (Green / Red / Purple). */
	static EWhisperSteleMistColor PickRandomMistColor(FRandomStream& Stream);

	/** Rolls independent random mist colors for all 4 quadrants (with anti-all-identical guard). */
	static void RollFourQuadrantRandomColors(FRandomStream& Stream, EWhisperSteleMistColor OutColors[4]);

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele")
	int32 GetQuadrantIndex() const { return int32(SteleIndex & 3u); }

	/** Exact 2D world bounds of this stele's 1/4 room quadrant. */
	FBox2D GetQuadrantBounds2D() const;

	/** Exact world-space center of this stele's 1/4 room quadrant. */
	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele")
	FVector GetQuadrantCenterWorld() const;

	/** True iff WorldPos lies strictly inside this stele's assigned 1/4 room quadrant. */
	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele")
	bool IsPointInOwnQuadrant(const FVector& WorldPos) const;

	/** Editor/QA preview helpers for deterministic D3D12 offscreen room captures & state audits. */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|WhisperStele|QA")
	void ConfigureForPreview(int32 InSteleIndex, EWhisperSteleMistColor InitialColor, const FVector& InArenaCenter, const FVector2D& InArenaHalfExtent);

	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|WhisperStele|QA")
	void SetPreviewPhaseAndAge(EWhisperStelePhase InPhase, float PhaseAgeSec, float SpinAgeSec);

	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|WhisperStele|QA")
	void TickPreviewVisuals(float DeltaSeconds);

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele|QA")
	float GetCurrentStoneZ() const { return CurrentStoneZ; }

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele|QA")
	float GetCurrentSpinYaw() const { return CurrentSpinYaw; }

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele|QA")
	float GetCurrentMistWeight() const { return CurrentMistWeight; }

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele")
	EWhisperSteleMistColor GetMistColor() const { return MistColor; }

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele")
	EWhisperStelePhase GetStelePhase() const { return StelePhase; }

	/** True while the stele is emerged and actively emitting colored mist into the T5 garden. */
	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele")
	bool IsMistEmitting() const { return StelePhase == EWhisperStelePhase::Active && Health > 0.f; }

	/** True while the stele can be aimed at & damaged (emerge/active with positive HP). */
	UFUNCTION(BlueprintPure, Category = "HedgeMaze|WhisperStele")
	bool IsCombatTargetable() const
	{
		return Health > 0.f
			&& (StelePhase == EWhisperStelePhase::Active || StelePhase == EWhisperStelePhase::Emerging);
	}

	static FText GetDisplayNameForColor(EWhisperSteleMistColor Color);

	/** Overhead anchor directly above the carved stone obelisk crown (excludes wide ground mist volumes). */
	FVector GetOverheadAnchorWorld() const { return GetActorLocation() + FVector(0.f, 0.f, FMath::Max(120.f, CurrentStoneZ + 345.f)); }

	// ── IMonsterAIContract ────────────────────────────────────────────────
	virtual bool IsMonsterDead() const override { return !IsCombatTargetable(); }
	virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const override;
	virtual bool OwnsMonsterReactionPresentation() const override { return true; }

	// ── Tunable Placeholder Combat & Mist Parameters (后续可直接调参) ─────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele", Replicated)
	float MaxHealth = 600.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|WhisperStele", Replicated)
	float Health = 600.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele")
	int32 Level = 9;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele")
	int32 PhysicalDefense = 32;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele")
	int32 MagicDefense = 32;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele", meta = (Units = "deg/s"))
	float ContinuousSpinDegPerSec = 16.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele", meta = (Units = "s"))
	float SinkDurationSeconds = 1.55f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele", meta = (Units = "s"))
	float UndergroundRegenDurationSeconds = 18.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele", meta = (Units = "s"))
	float EmergeDurationSeconds = 1.75f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele", meta = (Units = "cm"))
	float SinkDepthCm = 365.f;

	/** When true, each re-emergence after underground recovery rolls a fresh random mist color (Green/Red/Purple). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele")
	bool bRandomizeColorOnEmerge = true;

	/** True 3D volumetric ground-hugging mist density (M_WhisperQuadrantVolumeFog, MD_Volume) across the 1/4 quadrant. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele|Mist")
	float FloorMistDensity = 0.74f;

	/** Spawn-rate scale for the lightweight 3D ground-drifting Niagara swirl wisps around the quadrant. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|WhisperStele|Mist")
	float LocalMistDensity = 1.0f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|WhisperStele")
	TObjectPtr<UMonsterCombatComponent> Combat;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	UPROPERTY() TObjectPtr<UCapsuleComponent> ShaftCollision;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Stone;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> MouthBreathVeil;
	UPROPERTY() TObjectPtr<UAudioComponent> Grinding;
	UPROPERTY() TObjectPtr<UNiagaraSystem> Smoke;
	UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> Vents;
	UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> QuadrantSwirlEmitters;
	UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> MouthMistPlume;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> GroundMistMeshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> GroundMistMIDs;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> MistBeaconLight;

	UPROPERTY(ReplicatedUsing = OnRep_Turn) FWhisperSteleTurn Turn;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) EWhisperSteleMistColor MistColor = EWhisperSteleMistColor::Green;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) EWhisperStelePhase StelePhase = EWhisperStelePhase::Active;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) double PhaseStartTime = 0.0;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) float SpinBaseYaw = 0.f;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) float SinkStartZ = 1.f;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) double SpinOriginTime = 0.0;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) uint8 SteleIndex = 0;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) FVector_NetQuantize10 ArenaCenterWorld = FVector::ZeroVector;
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) FVector_NetQuantize10 ArenaHalfExtentWorld = FVector(1280.f, 1280.f, 0.f);
	UPROPERTY(ReplicatedUsing = OnRep_SteleState) bool bArenaCleared = false;
	UPROPERTY(ReplicatedUsing = OnRep_HitSerial) uint16 HitSerial = 0;

	double LocalTurnStartSeconds = 0.0;
	double LocalPhaseStartSeconds = 0.0;
	double LocalSpinOriginSeconds = 0.0;
	float CurrentMistWeight = 0.f;
	float HitFlashAlpha = 0.f;
	float CurrentSpinYaw = 0.f;
	float CurrentStoneZ = 1.f;
	bool bUsePreviewClock = false;
	float PreviewPhaseAgeSeconds = 0.f;
	float PreviewSpinAgeSeconds = 0.f;
	EWhisperStelePhase LastAppliedPhase = EWhisperStelePhase::Active;
	EWhisperSteleMistColor LastAppliedColor = EWhisperSteleMistColor::Green;
	bool bMistColorAppliedOnce = false;
	// RenderThread dirty-cache so steady-state active steles avoid 480+/sec redundant MID/Light/Niagara uniform writes!
	float CachedFogDensity = -1.f;
	float CachedSwirlRate = -1.f;
	float CachedMouthRate = -1.f;
	float CachedMouthScale = -1.f;
	float CachedLightIntensity = -1.f;
	float CachedDustSpeed = -1.f;
	int8 CachedDustTintMode = -1;

	UFUNCTION() void OnRep_Turn();
	UFUNCTION() void OnRep_SteleState();
	UFUNCTION() void OnRep_HitSerial();

	void SetUpBreathVisuals();
	void SetUpHillsGroundMist();
	void RefreshGroundMistPlacement();
	void ApplyMistColorToVisuals(EWhisperSteleMistColor Color);
	void UpdateCollisionAndDamageState();
	void UpdateServerTickPolicy();
	void UpdateSteleVisuals(float DeltaSeconds, double Now);
	void UpdateMouthAndGroundMist(float DeltaSeconds, float TargetWeight);
	double Clock() const;
	float SpinDirectionSign() const { return (SteleIndex & 1) ? -1.f : 1.f; }
	void UpdatePose(double Age);
	void UpdateDust(double Yaw, float Speed, bool bUseMistTint);
};
