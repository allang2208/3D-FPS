#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "../Movement/EntityBodyContact.h"
#include "BelltailSerpentLord.generated.h"

class AHedgeThornBell;
class UCameraComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class UMonsterCombatComponent;
class UMonsterCorpseRagdollComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;
struct FStreamableHandle;
struct FBelltailAudio;

namespace Belltail
{
	inline constexpr float SweepRate = 1.22f;
}

UENUM()
enum class EBelltailMove : uint8
{
	// The four retired toll states leave gaps so live move numbers stay stable.
	Idle, Slither, Awaken, FangBite, TailHammerSweep,
	Stun = 7, Stun_WeakpointOpen, HitReact, Pushback, Death,
	TailGroundSlam, SonicShriek, CoilLunge, IdleToSlither, SlitherToIdle,
	IdleToStun, StunToIdle, TailDrum = 21, Count
};

namespace Belltail
{
	inline bool IsHeavyStrike(EBelltailMove Move)
	{
		return Move==EBelltailMove::CoilLunge || Move==EBelltailMove::TailHammerSweep ||
			Move==EBelltailMove::TailGroundSlam;
	}
	float Duration(EBelltailMove Move, float Frames);
}

// Confirmed contacts live only for the current attack. Keep the sample index,
// not a client timer or the later server tick that happened to cross the sample.
USTRUCT()
struct FBelltailStrikeSound
{
	GENERATED_BODY()
	UPROPERTY() FVector_NetQuantize At = FVector::ZeroVector;
	UPROPERTY() uint16 Serial = 0;
	UPROPERTY() uint8 Frame = 0;
	UPROPERTY() uint8 Part = 0;
	UPROPERTY() uint8 Cue = 0;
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
	// Reaction cues travel with the action. A delayed bell actor must not
	// select the short exposure or restart the opening transients.
	UPROPERTY() uint8 HurtVoice = 0;
	UPROPERTY() bool bBellBreak = false;
	UPROPERTY() uint16 ExposureFrames = 0;
	UPROPERTY() TArray<FBelltailStrikeSound> Contacts;
};

// Captured once on the server at the end of the inhalation's tracking window.
// Proxies can reconstruct any in-flight front directly, even on late relevance.
USTRUCT()
struct FBelltailRoar
{
	GENERATED_BODY()
	UPROPERTY() FVector_NetQuantize10 Feet = FVector::ZeroVector;
	UPROPERTY() FVector_NetQuantize10 RoomMin = FVector::ZeroVector;
	UPROPERTY() FVector_NetQuantize10 RoomMax = FVector::ZeroVector;
	UPROPERTY() uint16 Yaw = 0;
	UPROPERTY() uint16 Serial = 0;
	UPROPERTY() double Started = -1.;
};

// One stationary strike patch for all ten beats. Each counter is a durable
// bit, so a missed network update cannot revive an already cancelled ring.
USTRUCT()
struct FBelltailDrum
{
	GENERATED_BODY()
	UPROPERTY() FVector_NetQuantize10 Origin = FVector::ZeroVector;
	UPROPERTY() FVector_NetQuantize10 BellCenter = FVector::ZeroVector;
	// The clients do not own the encounter's Arena. Clip the wider wake to the same T4 boundary.
	UPROPERTY() FVector_NetQuantize10 RoomMin = FVector::ZeroVector;
	UPROPERTY() FVector_NetQuantize10 RoomMax = FVector::ZeroVector;
	UPROPERTY() uint16 Serial = 0;
	UPROPERTY() uint16 CounterMask = 0;
	// Only one counter can be audible at a time (250 ms window, 1500 ms spacing).
	UPROPERTY() int16 LastCounterOffsetMs = 0;
	// Set only when the server closes an uncountered window and releases its wave.
	UPROPERTY() uint16 ReleasedMask = 0;
	UPROPERTY() bool bHasBell = false;
	UPROPERTY() TObjectPtr<AHedgeThornBell> TargetBell = nullptr;
	UPROPERTY() double BrokenAt = -1.;
};

/** T4 lord. The encounter's bronze bell lets players counter the tail drum. */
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
	// Both V5 travel clips share a single distance cursor and one replicated move.
	UAnimSequence* PursuitLayer(float& Weight) const;
	bool IsWeakpointHit(const FHitResult& Hit) const;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float Dt) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
	virtual bool IsMonsterDead() const override { return Health <= 0.f || Motion.Move == EBelltailMove::Death; }
	virtual bool IsMonsterControlled() const override;
	virtual bool IsMonsterBusy() const override;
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
	UPROPERTY(EditAnywhere, Category="Stats") int32 Level = 12;
	UPROPERTY(EditAnywhere, Category="Stats") EMonsterRank Rank = EMonsterRank::Lord;
	UPROPERTY(EditAnywhere, Category="Stats", Replicated) float MaxHealth = 5800.f;
	UPROPERTY(VisibleAnywhere, Category="Stats", Replicated) float Health = 5800.f;
	UPROPERTY(EditAnywhere, Category="Stats") int32 PhysicalDefense = 80;
	UPROPERTY(EditAnywhere, Category="Stats") int32 MagicDefense = 66;
	UPROPERTY(EditAnywhere, Category="Stats") int32 CriticalResistance = 32;
	UPROPERTY(EditAnywhere, Category="Stats") float PhysicalAttack = 92.f;
	UPROPERTY(EditAnywhere, Category="Stats") float MagicAttack = 86.f;
	UPROPERTY(EditAnywhere, Category="Stats") float DrumDamageMultiplier = 0.90f;
	UPROPERTY(EditAnywhere, Category="Stats") int32 ExperienceReward = 1040;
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
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BellDial;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> DrumSeal;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> DrumPlume;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> HammerMotes;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> HammerMoteMaterial;
	TArray<FTransform> MotePoses;
	void PresentGoldCharge(float Phase, int32 Beat);
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> DialMaterial;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SealMaterial;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BronzeMaterial;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PlumeMaterial;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> BellGlow;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> HammerGlow;
	TWeakObjectPtr<AHedgeThornBell> LitBell;
	bool bShowingDrum = false;
	UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> SerpentSounds;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> SerpentAttenuation;
	TSharedPtr<FBelltailAudio> SerpentAudio;
	uint8 SoundedContacts = 0;
	uint8 HurtAlternator = 0;
	bool bPendingCorpse = false;
	double NextHurtVoice = 0.;
	static void GatherSerpentSounds(TArray<FSoftObjectPath>& Out);
	void PrepareSerpentAudio();
	void StopSerpentAudio();
	void PresentSerpentAudio(float Age, float Time);
	void PresentHammerAudio(double Now);
	void BeginDeathAudio();
	void ListenForCorpseImpacts();
	void OnBodyImpact(const FVector& Location, float Speed);
	void OnHammerImpact(const FVector& Location, float Speed);
	void EmitPartImpact(int32 Part, int32 Frame, bool bDrop, const FVector& At);
	void EmitHurt();
	void PlaySerpentAt(uint8 Id, const FVector& At, float Gain, float Offset = 0.f);
	void PlayShriekContact(double ServerTime);
	UFUNCTION(NetMulticast, Unreliable)
	void MulticastSerpentAudio(uint8 Id, FVector_NetQuantize At, double ServerTime);
	double NextDrum = 0.;
	int32 DrumBeat = 0;
	bool bDrumAddedAnchor = false;
	TWeakObjectPtr<APawn> CounterPlayer;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ShriekSurface;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShriekWave;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShriekImpact;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> RoarFronts;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> RoarMaterials;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> ThroatLight;
	bool bShowingRoar = false;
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
	FVector PushVelocity = FVector::ZeroVector;
	FVector LastTravelLocation = FVector::ZeroVector;
	FEntityBodyProfile ContactProfile;
	float Wave = 0.f;
	float GaitMix = 0.f;
	float VisualAge = 0.f;
	float ExposureCursor = 0.f;
	double BrakeAfter = -1., LastWaveAt = -1.;
	float DriveDistance = 0.f;
	bool bDriveStopped = false;
	double NextBodyUpdate = 0.;
	TSet<TWeakObjectPtr<APawn>> HitSet;
	double NextAttack = 0., NextLunge = 0., NextShriek = 0., ControlEnd = 0.;
	float LastFrame = -1.f;
	int32 MeleeIndex = 0;
	EMove LastMelee = EMove::Count;
	uint16 PresentedSerial = 0;
	bool bPresented = false, bReady = false, bWalking = false;

	void RegisterBody(bool bInitial);
	void AssetsReady();
	static void GatherDrumPaths(TArray<FSoftObjectPath>& Out);
	void PrepareDrum();
	void PresentDrum();
	void HideDrum();
	void IlluminateBell(AHedgeThornBell* NewBell);
	bool StartDrum(APawn* Candidate);
	void EndDrum();
	void AdvanceDrum(double Age);
	void BreakDrum();
	struct FDrumSample
	{
		TWeakObjectPtr<APawn> Player;
		TWeakObjectPtr<const APawn> Body;
		FVector Point;
		float HalfHeight;
	};
	// Local to the authority. Never interpolate a player across mounts or casts.
	TArray<FDrumSample,TInlineAllocator<4>> DrumSamples;
	void SampleDrumPlayers();
	void SweepDrum(float Previous, float Radius, float Frame);
	void ApplyGroundStun(APawn* Victim, float Seconds, float Damage, int32 Beat);
	static void GatherShriekPaths(TArray<FSoftObjectPath>& Out);
	void PrepareShriek();
	void PresentShriek(float Frame);
	void HideShriek();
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
	bool IsAttack() const;
	EMove ChooseAttack(APawn* Candidate) const;
	float Reach(APawn* Candidate, EMove Attack, bool bTrigger) const;
	void AdvanceStrike(float Frame);
	void ResolveAttack(float Frame);
};
