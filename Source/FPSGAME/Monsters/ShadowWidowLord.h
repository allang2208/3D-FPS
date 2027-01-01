#pragma once

#include "CoreMinimal.h"
#include "NurseZombie.h"
#include "ShadowPlate.h"
#include "ShadowWidowLord.generated.h"

class UDynamicMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class USphereComponent;
class UBoxComponent;
class UAudioComponent;
class UNiagaraComponent;
class UNiagaraSystem;
class USoundBase;
class USoundAttenuation;
struct FFireballCast;

USTRUCT()
struct FShadowSundialCue
{
    GENERATED_BODY()
    UPROPERTY() FVector_NetQuantize10 Origin = FVector::ZeroVector;
    UPROPERTY() double Started = -1.;
    UPROPERTY() float StartYaw = 0.f;
    UPROPERTY() bool bApparition = false;
    UPROPERTY() uint16 Serial = 0;
    UPROPERTY() bool bSuture = false;
    UPROPERTY() bool bVeil = false;
    UPROPERTY() bool bCinder = false;
    UPROPERTY() bool bLaunched = false;
    UPROPERTY() float LaneCenter = 0.f;
    UPROPERTY() float CoverHalfWidth = 0.f;
    UPROPERTY() float CoverFront = 0.f;
    UPROPERTY() TObjectPtr<APawn> Captive;
    UPROPERTY() FVector_NetQuantize10 Mark = FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize10 CutFoot = FVector::ZeroVector;
    UPROPERTY() uint8 StitchPhase = 0;
    UPROPERTY() float PhaseAt = 0.f;
    UPROPERTY() bool bLocked = false;
};

USTRUCT()
struct FShadowPlateBurst
{
    GENERATED_BODY()
    UPROPERTY() FVector_NetQuantize10 Origin=FVector::ZeroVector;
    UPROPERTY() double Started=-1.;
    UPROPERTY() float Radius=0.f;
    UPROPERTY() float Warning=0.f;
    UPROPERTY() uint16 Serial=0;
    UPROPERTY() bool bFired=false;
};

/** Obelisk Court lord. F6 uses the same replicated humanoid state clock as combat. */
UCLASS()
class FPSGAME_API AShadowWidowLord : public ANurseZombie
{
    GENERATED_BODY()
public:
    AShadowWidowLord(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void PreInitializeComponents() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void BeginPlay() override;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Widow|Stats")
    float MagicAttack=114.f;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Combat",meta=(ClampMin="0"))
    float SundialDamageMultiplier=1.15f;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Combat",meta=(ClampMin="0"))
    float SutureDamageMultiplier=1.05f;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Combat",meta=(ClampMin="0"))
    float VeilDamageMultiplier=1.35f;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Combat",meta=(ClampMin="0"))
    float CinderDamageMultiplier=0.90f;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Ward",meta=(ClampMin="1",ClampMax="100"))
    int32 BlocksPerBurst=5;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Ward",meta=(ClampMin="50",Units="cm"))
    float BurstRadius=600.f;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Ward",meta=(ClampMin="0"))
    float PlateBurstDamageMultiplier=1.20f;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Ward",meta=(ClampMin="0.15",Units="s"))
    float BurstWarning=.75f;
    UPROPERTY(EditDefaultsOnly, Category="Widow|Ward",meta=(ClampMin="0",ClampMax="1"))
    float ReturnScale=.5f;
    bool CanSuture(const APawn* Candidate) const;
    bool CanCastAt(const APawn* Candidate) const;
    void CinderImpact(const FVector& Center, const FFireballCast& CastData, const FHitResult* Direct);
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    APawn* PrepareSpell(APawn* Preferred);
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
    bool PreparePresentation();

    /** Phase 2 HedgeMaze Storyline: interrupts hostility and switches Shadow Widow (Priestess) into invulnerable peaceful state! */
    void SetPacifiedPeacefulAuthority(bool bPeaceful);
    UFUNCTION(BlueprintPure, Category="Widow|Story")
    bool IsPacifiedPeaceful() const { return bPacifiedPeaceful; }
    UFUNCTION()
    void OnRep_PacifiedPeaceful();

    /** Phase 3C HedgeMaze True Ending: configures Priestess as a Sacred Teal-Cyan PlayerAlly fighting alongside players in HM_Boss! */
    void ConfigureAsTrueBossAllyAuthority(APawn* TargetBoss);
    UFUNCTION(BlueprintPure, Category="Widow|Story")
    bool IsPlayerAlly() const { return bPlayerAlly; }
    APawn* GetAllyBossTarget() const { return AllyBossTarget.Get(); }

    /** Phase 3C Opening Presentation: broadcasts sacred teal-gold obelisk barrier shatter ring at ShatterCenter. */
    void TriggerBarrierShatterCueAuthority(const FVector& ShatterCenter);

    /** Phase 3C Post-Victory Farewell: smooth 2.15s arcane teal-gold dissolution (aligned with MineCavern Anna). */
    UFUNCTION(BlueprintCallable, Category="Widow|Story")
    void BeginSacredFadeOutAuthority(float DurationSec = 2.15f);
    UFUNCTION(BlueprintPure, Category="Widow|Story")
    bool IsSacredFadingOut() const { return bSacredFadingOut; }

    bool IsSacredVisualMode() const { return (bPacifiedPeaceful || bPlayerAlly) && State != ENurseState::Dead && !bSacredFadingOut; }
    bool IsValidSpellVictim(const APawn* Candidate) const;

    UPROPERTY(ReplicatedUsing=OnRep_PacifiedPeaceful)
    bool bPacifiedPeaceful = false;
    UPROPERTY(ReplicatedUsing=OnRep_PlayerAlly)
    bool bPlayerAlly = false;
    UPROPERTY(ReplicatedUsing=OnRep_SacredFade)
    bool bSacredFadingOut = false;
    UPROPERTY(Replicated)
    double SacredFadeStartedAt = -1.0;
    UPROPERTY(Replicated)
    float SacredFadeDuration = 2.15f;
    UPROPERTY(ReplicatedUsing=OnRep_BarrierShatter)
    double BarrierShatterStartedAt = -1.0;
    UPROPERTY(Replicated)
    FVector_NetQuantize10 BarrierShatterOrigin = FVector::ZeroVector;
    UFUNCTION() void OnRep_PlayerAlly();
    UFUNCTION() void OnRep_SacredFade();
    UFUNCTION() void OnRep_BarrierShatter();
protected:
    virtual bool UsesSharedHumanoidAudio() const override { return false; }
    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void SetWalkAnimationRate(float Rate) override;
    virtual void StartDeathPresentation() override;
    virtual void ProcessAttackContact(float Previous, float Current) override;
private:
    friend bool ShadowPlate::Intercept(const FHitResult&,AActor*,FVector,float,ShadowPlate::EKind,float,FVector*);
    friend bool ShadowPlate::ResolveReport(FHitResult&,AActor*,float,double);
    friend bool ShadowPlate::PredictStop(const FHitResult&);
    UPROPERTY(Transient) TArray<TObjectPtr<UBoxComponent>> PlateParts;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> WardGlow;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> WardFire;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> WardLight;
    UPROPERTY(Replicated) FShadowPlateBurst PlateBurst;
    UPROPERTY(Replicated) uint8 PlateCount=0;
    UFUNCTION(NetMulticast,Unreliable)
    void MulticastPlateContact(APawn* FiringPawn,FVector_NetQuantize10 Contact,FVector_NetQuantizeNormal Direction,float Speed,uint8 Kind,double At);
    FName PlateBone;
    FTransform PlateReferenceInverse;
    TArray<ShadowPlate::FSample> PlateHistory;
    int32 PlateWriteIndex=0;
    double LastPlateSample=-1.;
    TArray<ShadowPlate::FReturn> Reflections;
    TArray<ShadowPlate::FFlash> Glints;
    int32 WarningSeen=-1,DetonationSeen=-1;
    TArray<double> WardEdges;
    double NextPlatePaint=0.,LastClangAt=-1.;
    void BindPlate();
    ShadowPlate::FSample PlatePose() const;
    void BlockAt(AActor* Source,const FVector& At,const FVector& Dir,float Power,float Speed,ShadowPlate::EKind Kind);
    void TickPlate(float DeltaSeconds);
    void PaintPlate(double Now);
    void DisablePlate();
    void DetonatePlate();
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> DeathSequence;
    UPROPERTY(ReplicatedUsing=OnRep_Dial) FShadowSundialCue Dial;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SundialClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SutureClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> VeilClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> CinderClip;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> EmberCore;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> EmberTrail;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> EmberBlast;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> EmberWave;
    UPROPERTY(Transient) TObjectPtr<USoundBase> EmberImpactSound;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> PalmCharge;
    UPROPERTY(Transient) TMap<FName,TObjectPtr<USoundBase>> RitualSounds;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> RitualAttenuation;
    TArray<TWeakObjectPtr<UAudioComponent>> RitualVoices;
    TWeakObjectPtr<UAudioComponent> TravelingVoice;
    TWeakObjectPtr<UAudioComponent> TensionVoice;
    int32 AudioSerial = -1;
    uint32 PlayedSounds = 0;
    bool bCinderSpent = false;
    bool bWeaveInBasic = false;
    double CinderReady = 0.;
    double SundialReady = 0.;
    void LoadRitualAssets();
    void UpdateRitualSound();
    void StopRitualSound();
    FVector CastingPalm(bool bLeft) const;
    bool CanCinder(const APawn* Candidate) const;
    bool PrepareCinder(APawn* Candidate);
    void ProcessCinder(float Current);
    void UpdateCharge();
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> Curtain;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> TorchMaterial;
    UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> VeilLights;
    bool PrepareVeil(APawn* Preferred);
    void ProcessVeil(float Previous, float Current);
    double VeilReady = 0.;
    float LastLane = 0.f;
    UPROPERTY(Transient) TObjectPtr<USphereComponent> ThreadKnot;
    UFUNCTION() void OnRep_Dial();
    bool PrepareSundial(APawn* TargetPawn);
    void ProcessSuture(float Previous, float Current);
    void SetStitchPhase(uint8 Phase, float Seconds);
    void UpdateKnot();
    void PullCaptive(ACharacter* Victim);
    FVector KnotWorld() const;
    TWeakObjectPtr<APawn> PreviousCaptive;
    double SutureReady = 0.;
    bool bPreferNeedle = false;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> Threads;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> Shadow;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ThreadMaterial;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShadowMaterial;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> Pulse;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> PlumbLight;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> FingerLight;
    TSet<TWeakObjectPtr<APawn>> Swept;
    TMap<TWeakObjectPtr<APawn>, FVector> LastContacts;
    void UpdateSundial();
    void HideSundial();
    uint16 PresentedSerial = 0;
    FVector LastNeedlePreview=FVector::ZeroVector;
    bool bHaveNeedlePreview=false;
    double NextEffectTime = 0.;
    // A replicated stitch event is a lower bound on the presentation clock.
    double StitchViewEpoch = -1.;
    uint16 StitchViewSerial = 0;
    double RitualAge() const;

    // Phase 3C Sacred Teal-Cyan Ally & True-Ending Presentation state
    TWeakObjectPtr<APawn> AllyBossTarget;
    double SanctuaryPulseReady = 0.0;
    bool bSacredVisualsApplied = false;
    bool bSacredFadeVisualsStarted = false;
    double BarrierShatterAudioPlayedAt = -1.0;
    double NextSacredAuraPaint = 0.0;
    double NextBarrierPaint = 0.0;
    float SacredFadeElapsed = 0.0f;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> SacredOverlayMaterial;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> SacredAuraMesh;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> SacredAuraLight;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> BarrierShatterMesh;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> BarrierShatterLight;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> SacredFadeLight;
    TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> SacredFadeMIDs;
    TMap<int32, TWeakObjectPtr<UMaterialInterface>> SavedCrimsonTearMaterials;
    bool IsWidowDedicatedServer() const;
    void ApplySacredVisualsLocal(bool bEnable);
    void UpdateSacredAuraVisuals(double Now);
    void UpdateBarrierShatterVisuals(double Now);
    void StartSacredFadeVisualsLocal();
    void TickSacredFadeVisuals(float DeltaSeconds);
    void TryPulseSanctuaryCalmAuthority();
    void GatherSpellAreaVictims(const FVector& Center, float Radius, TArray<APawn*>& Out) const;
};
