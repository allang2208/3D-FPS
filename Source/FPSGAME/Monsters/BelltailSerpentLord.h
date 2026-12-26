#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "../Movement/EntityBodyContact.h"
#include "BelltailSerpentLord.generated.h"

class AHedgeThornBell;
class UCameraComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMonsterCombatComponent;
class UMonsterCorpseRagdollComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;
struct FStreamableHandle;

namespace Belltail
{
	inline constexpr float SweepRate = 1.22f;
}

UENUM()
enum class EBelltailMove : uint8
{
	Idle, Slither, Awaken, FangBite, TailHammerSweep, BellStrike_Whip,
	ResonanceCharge, Stun, Stun_WeakpointOpen, HitReact, Pushback, Death,
	TailGroundSlam, SonicShriek, CoilLunge, IdleToSlither, SlitherToIdle,
	IdleToStun, StunToIdle, IdleToResonanceCharge, ResonanceChargeToIdle, TailDrum, Count
};

USTRUCT()
struct FBelltailMotion
{
	GENERATED_BODY()
	UPROPERTY() EBelltailMove Move = EBelltailMove::Awaken;
	UPROPERTY() double Start = 0.;
	UPROPERTY() uint16 Serial = 0;
	// Sparse distance-phase anchors for simulated proxies, including late joins.
	UPROPERTY() uint16 WaveTick = 0;
	UPROPERTY() uint8 WavePhase = 0;
};

// One stationary strike patch for all ten beats. Each counter is a durable
// bit, so a missed network update cannot revive an already cancelled ring.
USTRUCT()
struct FBelltailDrum
{
	GENERATED_BODY()
	UPROPERTY() FVector_NetQuantize10 Origin = FVector::ZeroVector;
	UPROPERTY() FVector_NetQuantize10 BellCenter = FVector::ZeroVector;
	UPROPERTY() uint16 Serial = 0;
	UPROPERTY() uint16 CounterMask = 0;
	UPROPERTY() bool bHasBell = false;
	UPROPERTY() double BrokenAt = -1.;
};

/** T4 lord. Only the encounter's own bell can grant this instance a toll objective. */
UCLASS()
class FPSGAME_API ABelltailSerpentLord final : public ACharacter, public IMonsterAIContract
{
	GENERATED_BODY()
public:
	ABelltailSerpentLord(const FObjectInitializer& ObjectInitializer);
	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals);
	void ShowShriekImpact(APawn* Victim, double ServerTime);
	UFUNCTION(BlueprintCallable, Category="Belltail|Authoring")
	static bool PrepareBelltailPhysics(USkeletalMesh* InMesh);
	/** Authoring recipe for the bound corpse's three non-Nanite rendering LODs. */
	UFUNCTION(BlueprintCallable, Category="Belltail|Authoring")
	static bool ConfigureCorpseLODs(USkeletalMesh* InMesh);
	void BindBell(AHedgeThornBell* ArenaBell, const FBox& Bounds);
	bool CounterDrum(AHedgeThornBell* Source, APawn* Striker);
	bool IsSlithering() const { return Motion.Move == EBelltailMove::Slither; }
	bool IsWeakpointHit(const FHitResult& Hit) const;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float Dt) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
	virtual bool IsMonsterDead() const override { return Health <= 0.f || Motion.Move == EBelltailMove::Death; }
	virtual bool IsMonsterControlled() const override;
	virtual bool IsMonsterBusy() const override;
	virtual bool OwnsMonsterObjectivePath() const override { return bApproaching; }
	virtual bool GetMonsterVitals(float& HP, float& MaxHP, FText& Name) const override;
	virtual void SetMonsterTarget(APawn* Candidate) override { Target = Candidate; }
	virtual bool CanMonsterAttack(APawn* Candidate) const override;
	virtual bool TryStartMonsterAttack(APawn* Candidate) override;
	virtual bool TryStartMonsterKnockdown(APawn* Attacker, const FVector& Velocity, float Seconds) override;
	virtual void SetMonsterLocomotion(bool bMoving, bool bReturning) override;
	virtual float GetMonsterAggroRange() const override { return 2400.f; }
	virtual float GetMonsterLeashRange() const override { return 4200.f; }
	virtual float GetMonsterStopRange() const override;
	virtual FVector GetMonsterHome() const override { return Home; }
	virtual void OnMonsterReachedHome() override;
	virtual void InterruptMonsterAttack(float Seconds) override;
	virtual void FinishMonsterHitReaction() override;
	virtual void CancelMonsterAttack() override;
	virtual bool HasMonsterCloseSight(APawn* Candidate) const override;
	virtual void FaceMonsterCombatTarget(APawn* Candidate, float Dt) override;

	UPROPERTY(EditAnywhere, Category="Stats") FText DisplayName = FText::FromString(TEXT("钟尾棘蟒"));
	UPROPERTY(EditAnywhere, Category="Stats") int32 Level = 9;
	UPROPERTY(EditAnywhere, Category="Stats") EMonsterRank Rank = EMonsterRank::Lord;
	UPROPERTY(EditAnywhere, Category="Stats", Replicated) float MaxHealth = 2600.f;
	UPROPERTY(VisibleAnywhere, Category="Stats", Replicated) float Health = 2600.f;
	UPROPERTY(EditAnywhere, Category="Stats") int32 PhysicalDefense = 62;
	UPROPERTY(EditAnywhere, Category="Stats") int32 MagicDefense = 48;
	UPROPERTY(EditAnywhere, Category="Stats") int32 CriticalResistance = 28;
	UPROPERTY(EditAnywhere, Category="Stats") float PhysicalAttack = 44.f;
	UPROPERTY(EditAnywhere, Category="Stats") float MagicAttack = 38.f;
	UPROPERTY(EditAnywhere, Category="Stats") int32 ExperienceReward = 1400;
	UPROPERTY(EditAnywhere, Category="Bell", meta=(ClampMin="1")) float BellCooldown = 18.f;
	UPROPERTY(EditAnywhere, Category="Bell", meta=(ClampMin="0")) float BellSlowSeconds = 5.f;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UMonsterCombatComponent> Combat;
private:
	using EMove = EBelltailMove;
	UPROPERTY() TObjectPtr<UMonsterCorpseRagdollComponent> Corpse;
	UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
	UPROPERTY(ReplicatedUsing=OnRep_Motion) FBelltailMotion Motion;
	UPROPERTY(Replicated) FBelltailDrum Drum;
	UFUNCTION() void OnRep_Motion();
	TSharedPtr<FStreamableHandle> Loading;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> DrumFront;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> DrumCue;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> DrumFrontMaterial;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> DrumCueMaterial;
	UPROPERTY(Transient) TObjectPtr<USoundBase> DrumSound;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> DrumAttenuation;
	uint16 DrumSoundSerial = 0;
	int32 LastSoundBeat = INDEX_NONE;
	double NextDrum = 0.;
	int32 DrumBeat = 0;
	bool bDrumAddedAnchor = false;
	TWeakObjectPtr<APawn> CounterPlayer;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ShriekSurface;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShriekWave;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShriekImpact;
	struct FShriekView
	{
		TWeakObjectPtr<UCameraComponent> Camera;
		TWeakObjectPtr<UMaterialInstanceDynamic> Layer;
		double Start = 0.;
	};
	TArray<FShriekView> ShriekViews;
	TWeakObjectPtr<APawn> Target;
	TWeakObjectPtr<APawn> AttackTarget;
	TWeakObjectPtr<AHedgeThornBell> Bell;
	FBox Arena = FBox(ForceInit);
	FVector Home = FVector::ZeroVector;
	FVector ApproachDirection = FVector::ZeroVector;
	FVector PushVelocity = FVector::ZeroVector;
	FVector LastTravelLocation = FVector::ZeroVector;
	FEntityBodyProfile ContactProfile;
	float Wave = 0.f;
	float DriveDistance = 0.f;
	bool bDriveStopped = false;
	double NextBodyUpdate = 0.;
	TSet<TWeakObjectPtr<APawn>> HitSet;
	double NextAttack = 0., NextLunge = 0., NextShriek = 0., NextBell = 0.;
	double ApproachDeadline = 0., SwitchSideAt = 0., ControlEnd = 0.;
	float LastFrame = -1.f;
	int32 MeleeIndex = 0;
	uint16 PresentedSerial = 0;
	bool bPresented = false, bReady = false, bWalking = false;
	bool bApproaching = false, bAtEntrance = false, bChangedSide = false;

	void RegisterBody(bool bInitial);
	void AssetsReady();
	static void GatherDrumPaths(TArray<FSoftObjectPath>& Out);
	void PrepareDrum();
	void PresentDrum();
	bool StartDrum(APawn* Candidate);
	void EndDrum();
	void AdvanceDrum(double Age);
	void BreakDrum();
	void SweepDrum(float Previous, float Radius);
	static void GatherShriekPaths(TArray<FSoftObjectPath>& Out);
	void PrepareShriek();
	void PresentShriek(float Frame);
	void UpdateShriekViews(bool bStop);
	double Clock() const;
	float ClipSeconds(float Age) const;
	float TravelTime(float Age, float Length, bool bStart);
	void Enter(EMove Move);
	void Present();
	void UpdateAuthority(float Dt);
	bool HasHardControl() const;
	void StopTravel();
	void SetTravel(bool bMoving, bool bChasing);
	bool IsBellAction() const;
	bool BeginApproach();
	void UpdateApproach(float Dt);
	void AbortBell();
	void StrikeBell();
	bool IsAttack() const;
	EMove ChooseAttack(APawn* Candidate) const;
	float Reach(APawn* Candidate, EMove Attack, bool bTrigger) const;
	void AdvanceStrike(float Frame);
	void ResolveAttack(float Frame);
};
