#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "MonsterRagdollPhysics.h"
#include "LoadbearerLord.generated.h"

class UAnimSequence;
class UPointLightComponent;
class UMaterialInstanceDynamic;
class UMonsterCombatComponent;
class USkeletalMesh;
class UStaticMeshComponent;
class UDecalComponent;
class UMaterialInterface;
class UInstancedStaticMeshComponent;
class UNiagaraSystem;
struct FLoadbearerGroundFX;
struct FLoadbearerAudio;
struct FLoadbearerOpeners;
struct FLoadbearerAxeTail;
struct FLoadbearerTether;
class ULoadbearerStoneBody;
class ALoadbearerResonator;

// World pose of the one loose, authority-simulated stone. Late relevance
// starts here, not at the beginning of the rip or the most recent swing.
USTRUCT()
struct FLoadbearerLoosePose
{
    GENERATED_BODY()
    UPROPERTY() double Stamp=-1.;
    UPROPERTY() FVector_NetQuantize10 Position=FVector::ZeroVector;
    UPROPERTY() FRotator Rotation=FRotator::ZeroRotator;
    // Relative to the stone pivot, sampled at the same physics boundary.
    UPROPERTY() FVector_NetQuantize10 ChainA=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize10 ChainB=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize10 Yoke=FVector::ZeroVector;
};

UENUM()
enum class ELoadbearerPose : uint8 { Idle, Move, Hit, Stun, Push, Death, Slash, Chop, Reach, Backswing, Pullback, Leap, Cast, Sling, Hold, Stride, CastNear, StoneCast, StoneCheck, StoneSweep, StoneReturn, Retrieve, Resonance, StoneBreak };

// Mesh, authored sockets and local collision samples share a single conversion.
// The actor itself stays at unit scale on spawn, replication and ragdoll handoff.
namespace LoadbearerSize
{
    inline constexpr float Scale=1.25f;
    inline constexpr float CapsuleHalf=122.f*Scale;
    inline constexpr float FootOffset=CapsuleHalf+2.15f;
    inline constexpr float LeapRange=1400.f;
}

// One uninterrupted motion, ten contacts, followed by a separate recovery.
// Use integer frame offsets both for the muscle impulses and the game clock.
namespace LoadbearerBeat
{
    inline constexpr int32 Catch=66,LiftOff=72,Apex=103,Drive=106,Plant=121;
    inline constexpr double LiftHeight=114.;
    inline constexpr int32 First=156,Period=60,Count=10;
    inline constexpr int32 End=First+Period*Count;
    inline constexpr double WindowEnd=End/60.;
    inline constexpr double BreakSeconds=3.;
}

// Two slots allow the previous front to finish its 1.42 s lifetime.
USTRUCT()
struct FLoadbearerPulse
{
    GENERATED_BODY()
    UPROPERTY() double Stamp=-1.;
    UPROPERTY() FVector_NetQuantize10 Origin=FVector::ZeroVector;
};

// One committed cast per life. Late observers can recreate both the spin and the planted axe.
USTRUCT()
struct FLoadbearerFlight
{
    GENERATED_BODY()
    UPROPERTY() double Start=-1.;
    UPROPERTY() double Impact=-1.;
    UPROPERTY() float Duration=.3f;
    UPROPERTY() float Yaw=0.f;
    UPROPERTY() float AimYaw=0.f;
    UPROPERTY() bool bShort=false;
    UPROPERTY() FVector Origin=FVector::ZeroVector;
    UPROPERTY() FVector Point=FVector::ZeroVector;
    UPROPERTY() FVector Normal=FVector::UpVector;
    UPROPERTY() bool bGround=false;
};

USTRUCT()
struct FLoadbearerMotion
{
    GENERATED_BODY()
    UPROPERTY() ELoadbearerPose Pose = ELoadbearerPose::Idle;
    UPROPERTY() double Started = 0.;
    UPROPERTY() float Rate = 1.f;
    UPROPERTY() uint16 Serial = 0;
    // Negative until the authority registers actual damage. Stays on this motion for late observers.
    UPROPERTY() float ImpactAge = -1.f;
    UPROPERTY() float LaunchAge = -1.f;
    UPROPERTY() float LandingAge = -1.f;
    UPROPERTY() bool bUnbound=false;
    UPROPERTY() double HeldAt=-1.;
    // Range selects the replicated arm action; the stone stays independent.
    UPROPERTY() float StoneRange=0.f;
    UPROPERTY() bool bFrontCarry=false;
    // Survives clip changes and late relevance. Only the server can latch it.
    UPROPERTY() double LeftSince=-1.;
    // Authority samples the last blow and movement before disabling the capsule.
    UPROPERTY() FVector_NetQuantize10 DeathMomentum=FVector::ZeroVector;
    UPROPERTY() uint8 DeathZone=0;
    bool HasLeftAxe() const {return bUnbound && LeftSince>=0.;}
    static constexpr double ReclaimContact=36./60.;
    static constexpr int32 StoneLock=22;
    static constexpr float StoneMin=335.f,StoneMax=555.f,StoneSplit=445.f;
    static constexpr float SweepMin=230.f;
    static constexpr int32 ReturnDecision=82;
    bool IsChainSweep() const {return Pose==ELoadbearerPose::StoneSweep || Pose==ELoadbearerPose::StoneReturn;}
    bool IsStoneStrike() const {return Pose==ELoadbearerPose::StoneCast || IsChainSweep();}
    bool IsShortStone() const {return StoneRange>0.f && StoneRange<=StoneSplit;}
    static constexpr int32 LeapLock=61, LeapOff=66, LeapTouch=114, LeapStrike=LeapTouch;
    static constexpr float LeapGravity=2.85f;
    static constexpr double ForwardRamp=.22;
    static constexpr double AirSeconds=(LeapTouch-LeapOff)/60.;

    static bool IsAxePose(ELoadbearerPose Value)
    {
        return Value==ELoadbearerPose::Slash || Value==ELoadbearerPose::Chop ||
            Value==ELoadbearerPose::Reach || Value==ELoadbearerPose::Backswing ||
            Value==ELoadbearerPose::Pullback || Value==ELoadbearerPose::Leap || Value==ELoadbearerPose::Sling ||
            Value==ELoadbearerPose::StoneCast || Value==ELoadbearerPose::StoneSweep || Value==ELoadbearerPose::StoneReturn ||
            Value==ELoadbearerPose::Resonance;
    }
    bool IsAttack() const { return IsAxePose(Pose); }
    bool UsesHitStop() const
    {
        return Pose==ELoadbearerPose::Slash || Pose==ELoadbearerPose::Backswing ||
            Pose==ELoadbearerPose::Chop || Pose==ELoadbearerPose::Leap || IsStoneStrike();
    }
    double HitStopSeconds() const;
    double ClipSeconds(double Age) const;
    bool RegisterImpact(int32 SourceFrame);
    double AttackDuration(double Length) const;
    // Both cleaves commit 18 source frames before their first damage sample.
    double AimLock() const
    {
        if(Pose==ELoadbearerPose::Backswing || Pose==ELoadbearerPose::Pullback) return 0.; // Retain committed facing.
        if(Pose==ELoadbearerPose::StoneReturn || Pose==ELoadbearerPose::Resonance)return 0.;
        if(IsStoneStrike()) return StoneLock/60.;
        if(Pose==ELoadbearerPose::Leap) return LeapLock/60.;
        if(Pose==ELoadbearerPose::Reach) return 69./60.;
        return Pose==ELoadbearerPose::Chop ? 67./60. : .56;
    }
};

/** F6 Obelisk Court lord. Combat skills and encounters are deliberately separate from the rig. */
UCLASS()
class FPSGAME_API ALoadbearerLord : public ACharacter, public IMonsterAIContract
{
    GENERATED_BODY()
public:
    ALoadbearerLord(const FObjectInitializer& Initializer = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void Tick(float Dt) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Source) override;
    virtual void LaunchCharacter(FVector VelocityToApply, bool bXYOverride, bool bZOverride) override;
    virtual void Landed(const FHitResult& Hit) override;
    virtual bool IsMonsterDead() const override { return Health <= 0.f || Motion.Pose == ELoadbearerPose::Death; }
    virtual bool IsMonsterBusy() const override { return IsMonsterDead() || IsMonsterControlled() || bReclaiming || Motion.Pose==ELoadbearerPose::Retrieve || Motion.IsAttack() || Motion.Pose==ELoadbearerPose::Cast; }
    virtual void SetMonsterTarget(APawn* Target) override;
    virtual bool CanMonsterAttack(APawn* Candidate) const override;
    virtual bool HasMonsterCloseSight(APawn* Target) const override;
    virtual bool TryStartMonsterAttack(APawn* Candidate) override;
    virtual void CancelMonsterAttack() override;
    virtual void FaceMonsterCombatTarget(APawn* Candidate,float Dt) override;
    virtual bool KeepPathOnMonsterAttackHandoff() const override { return false; }
    virtual bool IsMonsterControlled() const override;
    virtual bool GetMonsterVitals(float& OutHealth, float& OutMax, FText& OutName) const override;
    virtual FVector GetMonsterHome() const override { return Home; }
    virtual float GetMonsterAggroRange() const override { return 3600.f; }
    virtual float GetMonsterLeashRange() const override { return 5800.f; }
    virtual float GetMonsterStopRange() const override { return 190.f*LoadbearerSize::Scale; }
    virtual float GetMonsterVerticalTolerance() const override { return 210.f*LoadbearerSize::Scale; }
    virtual void OnMonsterReachedHome() override;
    void ScaleSpawnHealth(float Multiplier);
    virtual void InterruptMonsterAttack(float Seconds) override;
    virtual void FinishMonsterHitReaction() override;
    void GroundedPush();
    bool ResistsStagger() const;
    bool HasStoneGuard() const;
    float ComputeStoneMaxHealth() const;
    bool HasLocalPresentation() const {return bLocalPresentation;}
    bool InTransformation() const { return bChanging || Motion.Pose==ELoadbearerPose::Cast; }
    int32 SimulatedBodyCount() const;
    bool CanReleaseCorpseBudget() const;
    void FreezeForBudget();
    bool BracedAgainstLightPush() const
    {
        return Motion.Pose==ELoadbearerPose::Resonance || Motion.Pose==ELoadbearerPose::StoneBreak;
    }
    // Presentation-only snapshot for the anim proxy. No gameplay state or
    // skeletal mesh pointers are read on the worker thread.
    struct FLoadbearerStepTransition
    {
        float Progress=-1.f;
        bool bPlant=false;
        bool bLeftFirst=true;
    };
    FLoadbearerStepTransition GetStepTransition() const {return StepTransition;}
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bIncludeVisuals=true);
    static constexpr float BodyScale=LoadbearerSize::Scale;
    static constexpr float PursuitSpeed=219.52f; // 1.4 * 156.8 cm/s actual speed on both V45 forms.
    static constexpr float SpawnOffset=LoadbearerSize::FootOffset;
    static constexpr int32 PhysicalDefense=84;
    static constexpr int32 MagicDefense=76;
    static constexpr int32 CriticalResistance=36;
    static constexpr int32 Level=13;
    static constexpr EMonsterRank Rank=EMonsterRank::Boss;
    UFUNCTION(BlueprintCallable, Category="Loadbearer|Authoring")
    static bool PrepareLoadbearerPhysics(USkeletalMesh* AssetMesh);
    UFUNCTION(BlueprintCallable, Category="Loadbearer|Authoring")
    static FString InspectLoadbearer(USkeletalMesh* AssetMesh);
    UFUNCTION(BlueprintCallable, Category="Loadbearer|Authoring")
    static bool BindLoadbearerDrape(USkeletalMesh* BodyMesh,USkeletalMesh* SimulationSource);
private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UMonsterCombatComponent> Combat;
    friend struct FLoadbearerAudio;
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Audio",meta=(ClampMin="0",ClampMax="3"))
    float ActionVolume=1.585f; // +4 dB before the user's sound mix and spatial attenuation.
    TSharedPtr<FLoadbearerAudio> Audio;
    static void GatherSoundAssets(TArray<FSoftObjectPath>& Out);
    void StartAudio();
    void StopAudio();
    void PresentAudio(double Now,float Time,float Length);
    void PresentFlightAudio(double Now);
    void PlantAudio(const FVector& Point);
    void GroundAudio(const FVector& Point,bool bTrail,bool bThrown,bool bStoneHit);
    void PulseAudio(int32 Slot,const FLoadbearerPulse& State,double T,double Charge);
    void CorpseAudio(float Dt,bool bSettled=false);
    void RecordStrikeSound(const FVector& Point,uint16 StrikeSerial);
    // Separate from hit-stop. Reach, pullback and sling can deal damage without a hold.
    UPROPERTY(Replicated) FLoadbearerPulse AcceptedStrike;
    UPROPERTY(Replicated) FLoadbearerPulse StoneLanding;
    uint16 SoundStrikeSerial=0;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Axe;
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Stats",meta=(ClampMin="0"))
    float PhysicalAttack=184.f;
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Stats",meta=(ClampMin="0"))
    float MagicAttack=138.f;
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Combat",meta=(ClampMin="0"))
    float AxeSlashDamageMultiplier=1.15f;
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Combat",meta=(ClampMin="0"))
    float AxeThrowDamageMultiplier=1.45f;
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Combat",meta=(ClampMin="0"))
    float StoneSweepDamageMultiplier=1.65f;
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Combat",meta=(ClampMin="0"))
    float StoneShockwaveDamageMultiplier=1.25f;
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Combat",meta=(ClampMin="0"))
    float ResonancePulseDamageMultiplier=1.25f;
    static const TCHAR* LooseIronPath() { return TEXT("/Game/Monsters/Loadbearer/IronV15/M_LB_LooseIron.M_LB_LooseIron"); }
    void EquipAxe(const FSoftObjectPath& MeshPath);
    void ReleaseAxe();
    void FinalizeAxePose();
    TSharedPtr<FLoadbearerAxeTail> AxeTail;
    void UpdateDrape(float Delta);
    bool bLocalPresentation=false;
    bool bHasDrape=false;
    bool bDrapeVisible=false;
    float DrapeProbe=0.f;
    static void GatherGroundAssets(TArray<FSoftObjectPath>& Out);
    void PrepareGroundFX();
    void PresentGroundContacts(double SourceFrame,double Age);
    void EmitAxeContact(FVector Edge,FVector Travel,bool bTrail,int32 Ordinal,float Late,bool bThrown=false,bool bStoneHit=false);
    void UpdateGroundFX();
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> AxeSparkBurst;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> StoneFragments;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> MineralSmoke;
    TSharedPtr<FLoadbearerGroundFX> GroundFX;
    int32 GroundSerial=INDEX_NONE;
    int32 NextGroundCue=0;
    void UpdateDrag();
    void ResetDrag();
    void DrawGroove(const FVector& Start,const FVector& End,const FVector& Normal,double Time);
    void HideGrooves();
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ScoreMaterial;
    UPROPERTY(Transient) TArray<TObjectPtr<UDecalComponent>> Grooves;
    FTimerHandle HideGroovesTimer;
    FDelegateHandle DragPoseHandle;
    FQuat RestAttachment=FQuat::Identity;
    FVector LastContact=FVector::ZeroVector, GrooveStart=FVector::ZeroVector;
    FVector PreviousOrigin=FVector::ZeroVector, LastNormal=FVector::UpVector;
    int32 GrooveIndex=0;
    double NextGroundAt=0.,LastContactAt=-1.;
    float SparkTravel=0.;
    bool bTilted=false;
    friend class ULoadbearerAIAuditCommandlet;
    bool BuildOpeners(APawn* Target,FLoadbearerOpeners& Out) const;
    struct FReadiness
    {
        TWeakObjectPtr<APawn> Target;
        TWeakObjectPtr<const APawn> Body;
        FVector Origin=FVector::ZeroVector,Destination=FVector::ZeroVector;
        double Until=-1.;
        float Yaw=0.f;
        uint16 Serial=0;
        bool bReady=false;
    };
    mutable FReadiness Readiness;
    TWeakObjectPtr<const APawn> LungeBody;
    void AdvanceReclaim();
    bool StartReclaim();
    void PresentReclaim(double Now);
    void SyncLeftAxe();
    void CancelReclaim();
    UAnimSequence* ActiveSequence(ELoadbearerPose Pose) const;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> DualClips;
    TWeakObjectPtr<APawn> CombatTarget,PickupOpponent;
    bool bDrawingAxe=false;
    float ReclaimYaw=0.f,ReclaimTurn=0.f;
    double NextPickupProbe=0.;
    bool bReclaiming=false,bDualReady=false,bLeftDropped=false;
    FQuat LeftRest=FQuat::Identity;
    ELoadbearerPose LastOpening=ELoadbearerPose::Idle;
    FTransform RigFrame() const {return FTransform(GetActorQuat(),GetActorLocation(),FVector(BodyScale));}
    void SetChangeProtection(bool bEnable);
    bool bOwnChangeImmunity=false;
    FVector PredictLeapAim(const APawn* Body,double Windup) const;
    bool PlanLeap(const APawn* Candidate,FVector& OutVelocity) const;
    bool SolveLeap(const APawn* Body,const FVector& Aim,FVector& OutVelocity) const;
    bool AdvanceLeap(double Age,float Dt);
    void SyncLeapGravity();
    FVector LeapSampleOffset(int32 SourceFrame) const;
    // Authority only. Interpolate the actual final approach even on a slow server tick.
    TArray<TPair<double,FVector>> LeapOrigins;
    float SavedLeapGravity=1.f;
    bool bLeapGravityActive=false;
    double NextLeapAt=0.;
    FVector LeapVelocity=FVector::ZeroVector;
    bool bLeapLocked=false;
    void AdvanceAxeAttack(float Dt);
    bool HasFollowupTarget(ELoadbearerPose Followup) const;
    bool AxeSampleTouches(const FVector* Now,const FVector* Previous,const APawn* Candidate) const;
    bool ApplyAxeSample(const FVector* Now,const FVector* Previous,APawn* Candidate);
    bool HasAxeSight(const APawn* Victim,const FVector& Point) const;
    void EquipFetters();
    friend class ULoadbearerStoneBody;
    void UpdateFetters();
    void PoseFetterLinks(float Elapsed);
    void SweepStone(const FTransform& Previous,const FTransform& Current,float Seconds,uint16 Serial,double StartFrame,double EndFrame);
    UFUNCTION(NetMulticast, Unreliable)
    void MulticastStoneContact(FVector_NetQuantize10 Point,FVector_NetQuantizeNormal Direction,bool bTrail,double Stamp);
    UFUNCTION() void OnRep_LoosePose();
    UPROPERTY(ReplicatedUsing=OnRep_LoosePose) FLoadbearerLoosePose LoosePose;
    UPROPERTY(Transient) TObjectPtr<ULoadbearerStoneBody> StoneBody;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> FrontHold;
    void ApplyUnboundBody();
    void AdvanceChange(float Dt);
    void BeginCastFlight();
    void LandCast();
    void PresentFlight();
    void AdvanceSling(double ClipTime);
    static void GatherResonanceAssets(TArray<FSoftObjectPath>& Out);
    bool CanRaiseStone(const APawn* Candidate,FVector& Foot) const;
    void AdvanceResonance(double ClipTime);
    void TickResonance(double Now);
    void SweepPulse(int32 Slot,float Previous,float Radius);
    void StartResonance();
    void PublishStoneGuard(bool bEnabled);
    void SyncControlTags(bool bProtected);
    void FlushStatusChanges();
    uint8 GrantedControlTags=0;
    bool bControlTagsActive=false;
    bool bStoneGuardDisplayed=false;
    void StopResonance();
    void SyncResonator();
    void BreakResonance();
    void StepBack(double Now);
    friend class ALoadbearerResonator;
    // Resonator monolith HP scales proportionally to the lord's live MaxHealth (handles base HP, HealthMultiplier & ScaleSpawnHealth).
    UPROPERTY(EditDefaultsOnly,Category="Loadbearer|Resonance",meta=(ClampMin="0.01",ClampMax="1.0"))
    float StoneHealthRatio=0.22f;
    UFUNCTION() void OnRep_Resonator(ALoadbearerResonator* Previous);
    UPROPERTY(ReplicatedUsing=OnRep_Resonator) TObjectPtr<ALoadbearerResonator> Resonator;
    double BreakUntil=0.;
    FVector RecoilAxis=FVector::ZeroVector;
    double RecoilDistance=0.;
    bool bRecoilBlocked=false;
    void PrepareResonanceFX();
    void ShowPulse(int32 Slot,double Age);
    void ShowStoneCharge(double Age);
    // Physical opening slam is a separate presentation event, not an eleventh wave.
    UPROPERTY(Replicated) FLoadbearerPulse PlantImpact;
    double LastPlantShown=-1.;
    double ShownFront[2]={-1.,-1.};
    UPROPERTY(Replicated) FLoadbearerPulse Pulse;
    UPROPERTY(Replicated) FLoadbearerPulse Echo;
    struct FWaveState
    {
        double LastSample=-1.;
        float Radius=0.f;
        TArray<TWeakObjectPtr<APawn>> Contacts;
        void Reset() { LastSample=-1.; Radius=0.f; Contacts.Reset(); }
    };
    FWaveState Waves[2];
    int32 BeatsReleased=0;
    bool bShowingResonance=false;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> PulseShell[2];
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> PulseSkin;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> PulseFlash;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PulseSkinMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PulseShellMID[2];
    FVector ResonanceFoot=FVector::ZeroVector;
    FVector LiftPalm=FVector::ZeroVector;
    double NextResonanceAt=0.;
    uint8 OpenersSincePulse=0;
    void AdvanceStoneCast(double ClipTime);
    void AdvanceStoneSweep(double ClipTime);
    bool HasStoneReturnTarget() const;
    bool DealStoneHit(APawn* Pawn,uint16 Serial,double Frame,float Multiplier);
    void LandStoneSlam(const FVector& Center,uint16 Serial,double Frame);
    bool bStoneSlamResolved=false;
    TArray<TWeakObjectPtr<APawn>> StoneDamaged;
    bool CommitStoneStep();
    FVector PredictStoneAim(const APawn* Body) const;
    bool CanStepWithStone(const APawn* Target,FVector& Landing,float& Range,FVector& StepEnd,
                          const FVector* Intercept=nullptr) const;
    // Authority only. Never updated from a moving victim after commit.
    FVector StoneStrikePoint=FVector::ZeroVector;

    FVector StoneStepStart=FVector::ZeroVector,StoneStepEnd=FVector::ZeroVector;
    double StoneStepProgress=0.;
    static void GatherFetterAssets(TArray<FSoftObjectPath>& Out,bool bVisuals);
    UFUNCTION() void OnRep_Flight();
    UPROPERTY(ReplicatedUsing=OnRep_Flight) FLoadbearerFlight Flight;
    UPROPERTY(Transient) TObjectPtr<USkeletalMesh> UnboundBody;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Stone;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ChainHaft;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> FetterLinks;
    TSharedPtr<FLoadbearerTether> Tether;
    FTimerHandle LandTimer;
    TWeakObjectPtr<APawn> PhaseTarget;
    FVector CastGoal=FVector::ZeroVector;
    bool bChanging=false,bAimCommitted=false,bPlanted=false,bBodyChanged=false;
    TWeakObjectPtr<APawn> AimPawn;
    // Damage windows are per swing, not per weapon, tick or combo.
    TArray<TWeakObjectPtr<APawn>> OpeningContacts,ReturnContacts;
    TArray<TWeakObjectPtr<APawn>>& StrikeContacts()
    {
        return Motion.Pose==ELoadbearerPose::Backswing || Motion.Pose==ELoadbearerPose::Pullback ||
               Motion.Pose==ELoadbearerPose::StoneReturn ? ReturnContacts : OpeningContacts;
    }
    double AxeReadyAt=0.;
    int32 NextSample=0;
    // Only the server requests attacks. Clients always follow Motion.Pose.
    ELoadbearerPose SwingPose=ELoadbearerPose::Idle;
    bool bStepClamped=false;
    bool bFollowupConsidered=false;
    UPROPERTY(Replicated) float MaxHealth = 28000.f;
    UPROPERTY(Replicated) float Health = 28000.f;
    UPROPERTY(ReplicatedUsing=OnRep_Motion) FLoadbearerMotion Motion;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
    UFUNCTION() void OnRep_Motion();
    double Clock() const;
    void ChooseMotion(bool bRestart=false);
    void Present(double Now);
    void StartCorpse(UAnimSequence* Clip,float At);
    void SettleAnimatedCorpse();
    void FreezeCorpse();
    void UpdateCorpse(float Dt);
    void ReleaseBudget();
    FVector Home=FVector::ZeroVector;
    double PushUntil=0., HitUntil=0.;
    float HitRate=1.f;
    int32 LastSerial=INDEX_NONE;
    float LastStrikeTime=0.f;
    FLoadbearerStepTransition StepTransition;
    double StepBlendStart=0.,StepBlendDuration=0.;
    FVector LastStepOrigin=FVector::ZeroVector;
    double StrideSeconds=0.,StrideAnchor=0.;
    float RemoteStride=0.f;
    double LastStridePresentation=-1.;
    bool bDeathStarted=false, bTriedPhysics=false, bSimulating=false, bBudget=false;
    bool bCorpseFrozen=false;
    float SimSeconds=0.f,StableSeconds=0.f;
    FMonsterRagdollHandoff Handoff;
    FMonsterMuscleDecayState Decay;
};
