#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "UObject/SoftObjectPath.h"
#include "../Combat/MonsterToughnessTypes.h"
#include "MonsterThreat.h"
#include "MonsterCombatComponent.generated.h"
class UAnimSequence;
class APawn;
class UCombatStatusFormula;
struct FHitResult;
/** Shared execution gate. Decisions belong to the AI tree, damage clocks to each monster. */
UCLASS(ClassGroup=AI, meta=(BlueprintSpawnableComponent))
class FPSGAME_API UMonsterCombatComponent : public UActorComponent
{
 GENERATED_BODY()
public:
 UMonsterCombatComponent();
 // Non-replicated. The authoritative AI publishes only its usual action state.
 FMonsterThreatLedger Threat;
 // One authoritative action window. Only its presentation deadline goes over the wire.
 TWeakObjectPtr<APawn> StrideTarget;
 float StrideClock=-1.f, StrideBegin=-1.f, StrideContact=-1.f, StrideStop=0.f;
 double StrideSampleAt=-1.;
 bool bStridePresented=false;
 UPROPERTY(Replicated) float MeleeStrideUntil=0.f;
 static FSoftObjectPath DefaultStunAnimationPath(const FString& Role);
 virtual void BeginPlay() override;
 virtual void EndPlay(const EEndPlayReason::Type Reason) override;
 virtual void TickComponent(float Dt,ELevelTick Type,FActorComponentTickFunction* Tick) override;
 virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
 UFUNCTION() void OnRep_HitReactions();
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Reaction") TObjectPtr<UAnimSequence> HitClip;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Reaction") float StaggerDuration=.55f;
 /** 反应计数器：远端端 OnRep 依此增量镜像播受击表现（服务端原值++即触发复制）。 */
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Reaction",ReplicatedUsing=OnRep_HitReactions) int32 HitReactions=0;
 /** Explicit skill/parry stun only; toughness stagger and knockdown are separate. */
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Reaction",Replicated) bool bStunned=false;
 /** Recent stun duration retained for compatibility; clients use NetStunEndsAt. */
 UPROPERTY(Replicated) float NetStunSeconds=0.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Reaction|Stun") TObjectPtr<UAnimSequence> DizzyClip;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Reaction|Stun",meta=(ClampMin="0.25",ClampMax="2")) float DizzyPlayRate=1.f;
 bool IsPlayingStunSway() const { return bPlayingSway; }
 float StunSecondsRemaining() const;
 bool IsImmobileReaction() const;

 // ── 韧性系统 ──────────────────────────────────────────────────────────
 // 命中先按「形式 × 对应抗性」折算成韧性伤害并累积；只有累积达到阈值才破韧造成硬直。
 // 未达阈值的命中不打断动作、不进入硬直、不播放受击表现（只累积韧性）。
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Toughness",meta=(ClampMin="0",ToolTip="韧性上限：0 为无韧性保护；正值使用 200/400/600/800/1000 五档。")) float ToughnessThreshold=0.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Toughness",meta=(Units="s",ClampMin="0",ToolTip="破韧硬直时长：韧性被打满后怪物失去控制的时间。")) float ToughnessBreakSeconds=1.2f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Toughness",meta=(ClampMin="0",ClampMax="0.9",ToolTip="锐器抗性：按比例减免刃口切割与突刺（剑刃、斧刃、冰锥）造成的韧性伤害。")) float BladeResistance=0.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Toughness",meta=(ClampMin="0",ClampMax="0.9",ToolTip="钝器抗性：按比例减免锤击、配重与枪托砸击造成的韧性伤害。")) float BluntResistance=0.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Toughness",meta=(ClampMin="0",ClampMax="0.9",ToolTip="冲击抗性：按比例减免爆炸、坍塌、撞击以及未标注形式伤害造成的韧性伤害。")) float ImpactResistance=0.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Toughness",meta=(Units="s",ClampMin="0",ToolTip="脱战恢复：连续该秒数没有受击后清空累积韧性。")) float ToughnessRecoverySeconds=2.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Toughness",meta=(ToolTip="开=未达阈值的命中仍播放 StaggerDuration 短硬直（旧的每击打断手感）；关=完全按阈值闸门。")) bool bAllowSubthresholdStagger=false;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Toughness",meta=(ToolTip="当前累积的韧性伤害。")) float Toughness=0;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Toughness",meta=(ToolTip="最近一次命中实际造成的韧性伤害。")) float LastToughnessDamage=0;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Toughness",meta=(ToolTip="最近一次命中的形式。")) EMonsterAttackForm LastAttackForm=EMonsterAttackForm::Impact;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Toughness",meta=(ToolTip="累计破韧次数。")) int32 Breaks=0;

 bool IsDead() const;
 bool GetVitals(float& Health,float& MaxHealth,FText& Name) const;
 bool GetShield(float& OutShield,float& OutMaxShield) const;
 bool IsBusy() const;
 bool IsControlled() const;
 bool IsKnockedDown() const;
 bool CanAttack(APawn* Target) const;
 bool TryAttack(APawn* Target);
 void SetLocomotion(bool Moving,bool Returning=false);
 void SetTarget(APawn* Target);
 float AggroRange() const;
 float LeashRange() const;
 float StopRange() const;
 FVector Home() const;
 void ReachedHome();
 /** 该命中形式对应的韧性抗性（0..0.9）。 */
 float ToughnessResistance(EMonsterAttackForm Form) const;
 /** 这次伤害在指定形式下会折算出的韧性伤害（只算不改状态），供调参与自检使用。 */
 float ToughnessDamageFor(float Damage,EMonsterAttackForm Form) const;
 /** 韧性进度 0..1。 */
 float ToughnessPercent() const { return ToughnessThreshold>0.f?FMath::Clamp(Toughness/ToughnessThreshold,0.f,1.f):1.f; }
 /** 受击入口：Form 由攻击端标注，决定按哪条抗性折算削韧。 */
 void ReceiveHit(float Damage,APawn* Attacker,EMonsterAttackForm Form=EMonsterAttackForm::Impact);
 // The multiplier is scoped to this target's synchronous hit receipt, never to poison or parries.
 float ApplyHitWithReactionScale(float Multiplier,TFunctionRef<float()> ApplyDamage);
 float ApplyHitWithToughnessScale(float Multiplier,TFunctionRef<float()> ApplyDamage,float FixedBaseDamage=-1.f,float BonusBaseDamage=0.f);
 void ReceiveParry(APawn* Defender,float Seconds,float KnockbackCM);
 /** Unified synchronous attack-interruption dispatch for parry, stun and toughness break across all monster types. */
 void InterruptOwnerAttack(float Seconds,bool bAllowHandBrain=true);
 /** Optional per-monster custom interrupt hook for future species without extending class cast lists. */
 void RegisterInterruptHandler(TFunction<void(float)> Handler) { CustomInterruptHandler=MoveTemp(Handler); }
 void ReceiveMeleeKnockback(APawn* Attacker,float DistanceCM);
 /** Explicit directional knockback (e.g. Shield Charge parting vector); unified terrain-aware cubic impulse push. */
 void ReceiveDirectedKnockback(APawn* Attacker,const FVector& PushDirection,float DistanceCM);
 /** Ground pull with collision, impact resistance and explicit boss immunity. */
 void ReceiveDirectedPull(APawn* Attacker,const FVector& Destination,float MaximumDistanceCM);
 /** Formation release: ordinary ranks or a currently broken bar; no hit required. */
 void ReceiveFormationPull(APawn* Attacker,const FVector& Destination,float MaximumDistanceCM);
 bool ReceiveFalconDraw(APawn* Attacker,const FVector& Destination);
 void ShowFalconTug(FVector TowardPlayer,FVector HitPoint);
 UFUNCTION(BlueprintCallable,Category="Monster|Knockdown")
 bool ReceiveKnockdown(APawn* Attacker,FVector LaunchVelocity,float DownSeconds=.7f);
 /** C++ helper allowing Shield Charge Earthshatter carry to knock down Normal/Minor targets regardless of un-broken bar. */
 bool ReceiveKnockdownEx(APawn* Attacker,FVector LaunchVelocity,float DownSeconds,bool bAllowNormalRank);
 /** Special launch bypasses immunity tags, but still requires zero poise or a broken bar. */
 bool ReceiveForcedLaunch(APawn* Attacker,FVector LaunchVelocity,float ControlSeconds);
 bool ReceiveForcedLaunchEx(APawn* Attacker,FVector LaunchVelocity,float ControlSeconds,bool bAllowNormalRank);
 /** True if this monster is Boss/Lord, knockback/control immune, zero-gravity, or anchored and must arrest Shield Charge. */
 bool IsShieldChargeImmovable() const;
 /** True if this monster is eligible to be staggered and bulldozed by Core A Earthshatter (Normal/Minor or ToughnessBroken & movable). */
 bool CanBeShieldChargeCarried();
 /** Server-authoritative single-frame carry step following a Shield Charge fan slot; returns false if detached (snagged/dead/dropped). */
 bool StepShieldChargeCarry(APawn* Attacker,const FVector& DesiredSlotWorld,const FVector& ChargeDir2D,const TArray<AActor*>& IgnoreActors,float Delta,bool& OutSlammedWall);
 /** Server-authoritative terminal release for a carried Shield Charge victim (forced knockdown + optional wall-slam burst). */
 bool FinishShieldChargeCarryKnockdown(APawn* Attacker,const FVector& ChargeDir2D,float DownSeconds,bool bArrestSlam,bool bCancelled=false);
 /** 技能硬控：打断当前攻击进入眩晕反应，并沿受击方向推退。无招架表现标记。 */
 void ReceiveStun(APawn* Attacker,float Seconds,float KnockbackCM);
 /** Explicit directional stun + knockback (Shield Charge bull-rush / directional shoves). */
 void ReceiveDirectedStun(APawn* Attacker,float Seconds,const FVector& PushDirection,float KnockbackCM);
 /** Server-side wall-slam bonus receipt for Shield Charge (碎甲重震): fires when knockback slams victim into a solid wall. */
 void ArmShieldChargeWallSlam(APawn* Attacker,float BonusDamage,float ExtraStunSeconds);
 /** Shared unified knockback duration scaling with push distance (0.15 s .. 0.30 s). */
 static float ComputeKnockbackDuration(float DistanceCM);
 /** Diagnostic counter: number of unified fallback knockbacks applied to this monster. */
 uint32 GetUnifiedFallbackKnockbackCount() const { return UnifiedFallbackKnockbackCount; }
 /** Cosmetic-only unreliable multicast driving universal body recoil lean & skidding dust / wall-slam FX. */
 UFUNCTION(NetMulticast,Unreliable)
 void MulticastKnockbackFeedback(FVector_NetQuantizeNormal PushDir,float DistanceCM,bool bWallSlam);
 void ShowZhimingCritical(FVector ImpactPoint,float Seconds);
 UFUNCTION(NetMulticast,Reliable) void MulticastZhimingCritical(FVector_NetQuantize ImpactPoint,double ServerAt,float Seconds);
 bool IsParryReaction() const { return bParryReaction; }
 const FVector& GetParryDirection() const { return ParryPushDirection; }
 void BeginReaction(float Duration);
 void FinishReaction();
 /** Force-clears explicit stun, toughness stagger & parry reaction (e.g., Boss phase-transition status immunity). */
 void ForceClearAllReactions();
 void SetReactionLock(bool bLocked);
 /** Cache the owner's UCombatStatusFormula component to eliminate 60 Hz FindComponentByClass scans. */
 void CacheStatusComponent(class UCombatStatusFormula* Status) const;
 const class UCombatStatusFormula* ResolveStatusComponent() const;
 UFUNCTION(BlueprintCallable,Category="MonsterAI|Editor") static bool AuthorHitClip(UAnimSequence* Clip,bool bHandBrain);
private:
 bool bReactionLocked=false;
 float IncomingHitReactionMultiplier=1.f;
 float IncomingToughnessDamageMultiplier=1.f;
 float SinceHit=100.f,ReactionTime=0;
 /** 本次硬直时长——复制给远端，客户端镜像走同一套表现时钟。 */
 UPROPERTY(Replicated) float ReactionDuration=0;
 /** 远端镜像：本端正在按复制计数播受击表现（类内 State 不复制，用此旗标替代）。 */
 bool bNetReacting=false;
 void UpdateReactionPresentation();
 void LoadHumanoidStun();
 bool BeginHumanoidStun(float Duration);
 bool UpdateHumanoidStun(float Elapsed,float Remaining);
 void PlayHumanoidStunClip(UAnimSequence* Clip,float BlendSeconds);
 void ClearHumanoidStun();
 bool bSwayArmed=false,bPlayingSway=false,bLeavingSway=false;
 float SwayEntrySeconds=.14f,SwayTime=0.f,SwayBlendTime=0.f;
 TWeakObjectPtr<UCombatStatusFormula> SwayStatus;
 mutable TWeakObjectPtr<UCombatStatusFormula> CachedStatus;
 mutable bool bStatusCacheInitialized=false;
 bool bParryReaction=false;
 void TickParryPush(float Delta);
 bool MoveParryPush(float Distance);
 FVector ParryPushDirection=FVector::ZeroVector;
 float ParryPushDistance=0.f,ParryPushAge=0.f,ParryPushDuration=.16f;
 void TickMeleePush(float Delta);
 void TickForcedLaunch(float Delta);
 float SuspendedLaunchRemaining=0.f;
 uint8 SuspendedMovementMode=0;
 bool MoveMeleePush(float Distance);
 FVector MeleePushDirection=FVector::ZeroVector;
 float MeleePushDistance=0.f,MeleePushAge=0.f,MeleePushDuration=.16f;
 bool AdvanceKnockbackPush(FVector& InOutDir,float& InOutDistance,float& InOutAge,float Duration,float Delta,bool bAllowWallSlam);
 void StartKnockbackLean(const FVector& PushDir,float Strength);
 void TickKnockbackLean(float Delta);
 float KnockbackLeanAge=-1.f,KnockbackLeanDuration=.28f,KnockbackLeanDegrees=0.f;
 FVector KnockbackLeanAxis=FVector::RightVector;
 FQuat KnockbackLeanBase=FQuat::Identity,KnockbackLeanLast=FQuat::Identity;
 // Uses world game time; no extra timer or Tick. Physical reactions cannot extend it.
 double ExplicitStunUntil=0.0;
 void RegisterExplicitStun(float Seconds);
public:
 /** Positive maxima use a remaining bar; zero means no poise protection. */
 bool UsesToughnessBar() const { return ToughnessState.Phase!=EMonsterToughnessPhase::Legacy; }
 bool IsToughnessBroken() const { return ToughnessState.Phase==EMonsterToughnessPhase::Broken; }
 bool WasBrokenJustNow() const;
 EMonsterToughnessPhase GetToughnessPhase() const { return ToughnessState.Phase; }
 float DisplayToughness() const;
 float ToughnessPhaseSecondsRemaining() const;
 float ToughnessPhaseDuration() const { return ToughnessState.PhaseDuration; }
 void ConfigureToughnessBar(const FMonsterToughnessBarTuning& Tuning);
 void ResetToughnessOnReturnHome();
 bool CanReceiveLaunchOrKnockdown();
private:
 // Appended to preserve the layout of existing native members.
 UPROPERTY(ReplicatedUsing=OnRep_ToughnessState) FMonsterToughnessState ToughnessState;
 UFUNCTION() void OnRep_ToughnessState();
 UPROPERTY(ReplicatedUsing=OnRep_StunEnd) double NetStunEndsAt=0.;
 UFUNCTION() void OnRep_StunEnd();
 FMonsterToughnessBarTuning ToughnessBarTuning;
 double LastToughnessHitAt=0.,LastToughnessUpdateAt=0.,LastBrokenReactionAt=-100.,LastBreakEventAt=-100.;
 double ToughnessReactionUntil=0.;
 bool bApplyingToughnessReaction=false;
 bool bBypassNormalKnockdownGate=false;
 double ToughnessClock() const;
 void PublishToughnessState();
 void AdvanceToughnessBar();
 void ReceiveToughnessBarHit(float Damage,EMonsterAttackForm Form);
 void ApplyToughnessReaction(float Seconds);
 float IncomingToughnessBaseDamage=-1.f;
 float IncomingToughnessBonusBaseDamage=0.f;
 FVector FormationPullCenter=FVector::ZeroVector;
 float FormationPullDistance=0.f,FormationPullAge=0.f;
 float FormationPullSeconds=.4f,FormationPullWindup=0.f;
 bool StartFormationPull(APawn* Attacker,const FVector& Destination,float MaximumDistanceCM,bool bFalcon);
 TFunction<void(float)> CustomInterruptHandler;
 void TickFalconLean(float Delta);
 float FalconLeanAge=-1.f,FalconLeanSide=0.f;
 FVector FalconLeanAxis=FVector::RightVector;
 FQuat FalconLeanBase=FQuat::Identity,FalconLeanLast=FQuat::Identity;
 void TickFormationPull(float Delta);
public:
 void InitializeNetworkHitHistory();
 void CaptureNetworkHitPose();
 bool ResolveNetworkHit(FHitResult& Hit,double At) const;
private:
 TSharedPtr<class FMonsterNetworkHitHistory> NetworkHitHistory;
 FDelegateHandle NetworkHitPoseHandle;
 // Client presentation ceiling, keyed by the replicated server deadline.
 double ObservedStunServerEnd=0.;
 // Server-only Shield Charge (碎甲重震) wall-slam bonus receipt (1.0 s expiry).
 TWeakObjectPtr<APawn> ShieldChargeWallAttacker;
 float ShieldChargeWallBonusDamage=0.f;
 float ShieldChargeWallBonusStun=0.f;
 double ShieldChargeWallExpiresAt=0.;
 // Unified fallback knockback (skips automatically whenever explicit knockback/knockdown/parry/pull fired on this hit).
 uint32 ExplicitKnockbackSerial=0;
 uint32 UnifiedFallbackKnockbackCount=0;
 double LastUnifiedMonsterKnockbackAt=-10.;
 struct FPendingMonsterUnifiedKnockback
 {
  bool bPending=false;
  TWeakObjectPtr<APawn> Attacker;
  FVector Direction=FVector::ZeroVector;
  EMonsterAttackForm Form=EMonsterAttackForm::Impact;
  uint32 PreExplicitSerial=0;
 };
 FPendingMonsterUnifiedKnockback PendingUnifiedKnockback;
 void FlushPendingUnifiedKnockback();
};
