#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "FishingTypes.h"
#include "FishingLocomotion.h"
#include "FishingCastAuthority.h"
#include "FishingComponent.generated.h"

class AFPSGAMECharacter;
class AForestVillageRegion;
class UCameraComponent;
class UFishingRodAnimInstance;
class UVillageOilArmsMeshComponent;
class UFPSModularOutfitComponent;
class UFPSPlayerBodyComponent;
class UFPSTraversalComponent;
class UFPSFootstepAudioComponent;
class UProductionToolComponent;
class UFPSCombatHealthComponent;
class UForestAquaticEcosystemComponent;
class ULineBatchComponent;
class USkeletalMesh;
struct FReferenceSkeleton;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UAnimSequence;
class USoundBase;
class USoundAttenuation;
class USoundConcurrency;
class UAudioComponent;
class SFishingHUDWidget;
class SWidget;

/**
 * Full Scheme-A First-Person Interactive Fishing System (`FishingSystem-R1`).
 *
 * Features:
 *  - 12-bone C2-weighted skeletal bamboo rod (`SK_FC_BambooFishingRod` + `UFishingRodAnimInstance`)
 *    w/ real-time Euler-Bernoulli cantilever bending, tip-whip spring, and 360-deg spinning centerpin spool
 *  - Dynamic 24-segment braided catenary-to-taut 3D fishing line shifting Linen -> Amber -> Crimson w/ tension
 *  - Live ecological hookup to Emerald Lake & East Stream 105-trout Boids ecosystem (`UForestAquaticEcosystemComponent`)
 *  - Seamless 7-animation river trout state machine (`SwimIdle`, `SwimFast`, `BiteNibble`, `HookStruggle`,
 *    `AirLeap`, `TiredFloat`, `LandFlop`)
 *  - Scheme A tactile loop: charge cast -> water preview -> twitch lure -> golden strike window ->
 *    directional mouse/A-D counter-pull + tension management + AirLeap QTE -> catch reveal + trophy card
 *  - Multiplayer & Dedicated-Server safe: replicated compact visual snapshot for 3P observers,
 *    server-authoritative backpack item commit via `ColdSteelAuthority::ForPawn`, zero UI/VFX on DedicatedServer!
 */
UCLASS(ClassGroup=(Fishing), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFishingComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UFishingComponent();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    /** True whenever `tool_fishing_rod` is the player's currently equipped main-hand tool. */
    bool IsRodEquipped() const;

    /** Synchronously updates rod equip/unequip presentation & PreloadModularOutfit retention (called from ApplyColdSteelProfile & Tick). */
    void RefreshEquipmentState();

    /** True during the brief 0.28s 1P equip raise animation after selecting `tool_fishing_rod` (matches Staff/Tool/Bow IsSwitchingWeapon). */
    bool IsEquipping() const;

    /** True when the local player is allowed to initiate a new fishing cast/action (gates traversal, build mode, UI menus, horse, rest, knockdown, oil, potion, throwable, dodge, slide). */
    bool CanStartFishingAction() const;

    /** True when the 1P fishing rod & arms should be rendered (suppressed during build mode, horse riding, furniture rest, knockdown, oil carry, workstation, capture, or death). */
    bool CanPresentFirstPersonRod() const;

    /** True when the 3P / remote world fishing rod & world arms must be stowed (traversal/climb, horse, rest, knockdown, oil carry, workstation, throwable/2H-potion stow, death). */
    bool IsWorldRodStowed() const;

    /** True while actively casting, waiting, biting, fighting, or revealing a caught fish. */
    bool IsActivelyFishing() const;

    /** True while in ChargingCast / Casting / WaitingBite / BiteWindow / Fighting (movement & weapon lock). */
    bool IsMovementLockedByFishing() const;

    // --- Input hooks routed cleanly from AFPSGAMECharacterInput ---
    bool HandlePrimaryPressed();
    bool HandlePrimaryReleased();
    bool HandleSecondaryPressed();
    bool HandleSecondaryReleased();
    bool HandleJumpPressed();
    void HandleForwardMoveInput(float AxisValue);
    void HandleLateralMoveInput(float AxisValue);
    bool HandleMouseYawInput(float DeltaYaw);
    bool HandleMousePitchInput(float DeltaLookUp);

    /** Called when switching away from `tool_fishing_rod`, opening menus, or getting interrupted. */
    void CancelFishing(bool bSilent = false);

    /** Gentle 1P camera offset & fight tension micro-shake fed into AFPSGAMECharacterCamera. */
    void GetCameraMotion(FVector& OutLocOffset, FRotator& OutRotOffset) const;

    /** Triggers an immediate bite while waiting (for quick dev/QA testing via `fps.FishingForceBite`). */
    bool ForceImmediateBite();

    /** Returns the active skeletal fishing rod component (for 1P/3P audits). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    USkeletalMeshComponent* GetRodMeshComponent() const { return RodMeshComp; }

    /** Returns the 3P / remote world skeletal fishing rod component. */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    USkeletalMeshComponent* GetWorldRodMeshComponent() const { return WorldRodMeshComp; }

    /** Headless Stage D3D12 QA helper: poses rod bend, catenary line, bobber & trout for multi-state verification!
     *  Scenario: 0=Ready/Rest, 1=DeepFightBend, 2=AirLeapBreach, 3=CatchReveal,
     *            10=1P_ReadyHold, 11=1P_ChargingCast, 12=1P_FightingReelCrank, 13=1P_CatchReveal,
     *            20=3P_ReadyHold */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    bool RunDeterministicFishingQAPreview(int32 ScenarioMode, const FVector& WaterFocusWorldPos);

    /** Returns the active 1P ModularOutfit-compatible skeletal arms component (`UVillageOilArmsMeshComponent`). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    USkeletalMeshComponent* GetFirstPersonArmsComponent() const;

    /** Returns last solved 1P right-wrist anatomical metrics in degrees: (ForeTwistDeg, WristSwingDeg, Twist01SeamGapDeg). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FVector GetLastRightWristMetricsDeg() const { return LastRightWristMetricsDeg; }

    /** Returns last solved 1P left-wrist anatomical metrics in degrees: (ForeTwistDeg, WristSwingDeg, Twist01SeamGapDeg). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FVector GetLastLeftWristMetricsDeg() const { return LastLeftWristMetricsDeg; }

    /** Returns last solved 1P left-elbow metrics: (ElbowBendDeg, ElbowHeightBelowShoulderCm, CrankGripErrCm). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FVector GetLastLeftElbowMetrics() const { return LastLeftElbowMetrics; }

    /** Returns last solved 1P left horizontal-fist & forearm metrics: (ForearmPronationDeg, ElbowHingeTwistDeg, FistDorsumUpDot). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FVector GetLastLeftFistPronationMetrics() const { return LastLeftFistPronationMetrics; }

    /** Headless D3D12 COD-style locomotion preview stepper (real 2-mode bamboo physics + 1P ModularOutfit arms!).
     *  Mode: 0=Idle, 1=WalkJog(337.5cm/s, 1.24Hz), 2=SprintTier1(525cm/s, 1.50Hz), 3=SprintTier2_HighReady(525cm/s, 1.40Hz),
     *        4=FullTransition(Walk -> Tier1 Sprint -> Tier2 High-Ready -> Decel Stop). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    bool StepDeterministicLocomotionPreview(int32 LocomotionMode, float DeltaSeconds, bool bResetState = false);

    /** Returns synchronized subtle COD camera bob for the last locomotion step: (RightCm, UpCm, RollDeg). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FVector GetLastLocomotionCameraOffset() const { return LastLocomotionCamOffset; }

    /** Returns live bamboo tip deflection & locomotion blends: (TipBendPitchDeg, SprintBlend, SuperSprintBlend). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FVector GetLastLocomotionDebugTelemetry() const { return LastLocomotionTelemetry; }

    /** Headless D3D12 action preview stepper with real 2-mode bamboo physics, bobber, splash ripples & 1P arms:
     *  ActionMode: 0=ActiveVoluntaryRetrieve (RMB in WaitingBite), 1=MissedFishEscapeRetrieve (FailRecover recoil),
     *              2=SubtleLureTwitch (LMB tap wrist-flick x2 in WaitingBite). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    bool StepDeterministicActionPreview(int32 ActionMode, float DeltaSeconds, const FVector& WaterFocusWorldPos, bool bResetState = false);

    /** Headless D3D12 CatchReveal stepper using the EXACT real gameplay same-frame line-lock + `AS_FC_RiverTrout_HookHang` pipeline!
     *  Optional `SimMouseYawDegS` rotates the angler camera mid-reveal to stress-test zero 1-frame line-to-mouth lag. */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    bool StepDeterministicCatchRevealPreview(float DeltaSeconds, const FVector& WaterFocusWorldPos, bool bResetState = false, float SimMouseYawDegS = 0.f);

    /** Returns exact last CatchReveal telemetry: (MouthToLineErrMm, PendulumAngleDeg, MouthLateralJitterMm). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FVector GetLastCatchRevealMetrics() const { return LastCatchRevealMetrics; }

    /** Audits REAL CPU-skinned bare/gloved right-hand vertices of ArmsMeshComp against the real bamboo cork surface:
     *  Returns (MinSignedClearanceMm, PenetratingVertexCount, SnugContactVertsWithin5mm). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FVector AuditRightHandCorkClearance() const;

    /** Renders pixel-exact animated RGBA Slate PNG frames of `SFishingHUDWidget` for GIF preview & QA!
     *  Scenario 0 = BiteWindow animated LMB click prompt; Scenario 1 = 4-Way Counter-Pull + Wrong Recovery + Exhausted Hold-LMB Reel. */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    static bool RenderFishingHUDPreviewFrames(const FString& OutDir, int32 Scenario, int32 NumFrames = 32, int32 Width = 1280, int32 Height = 720);

    /** Runs automated quantitative gameplay self-audit (wait-time distribution, curved 4-way trajectory smoothness, wrong-pull stamina recovery & escape). */
    UFUNCTION(BlueprintCallable, Category="Fishing|Authoring")
    FString RunFishingGameplaySelfAudit(const FVector& WaterFocusWorldPos);

    /** True when the 3P / remote world body should pose its arms onto `WorldRodMeshComp`. */
    bool ShouldPoseWorldArms() const;

    // A cabin resident uses the visual rig only. No input, inventory, fishing RPCs or HUD.
    static void GatherFisherVisuals(TArray<FSoftObjectPath>& Paths);
    void UpdateResidentFishing(USkeletalMeshComponent* Body, float Dt, double ServerElapsed, float RetireAlpha);
    void StopResidentFishing(bool bRelease);

    /** Poses the 3P / remote world body arms & fingers flush onto `WorldRodMeshComp` inside `UFPSPlayerBodyMeshComponent::FinalizeBoneTransform`. */
    void PoseWorldArms(USkeletalMeshComponent& Mesh, TArray<FTransform>& Pose) const;

    /** True on Dedicated Server or Dedicated Server PIE where visuals, HUD, and audio must stay strictly off. */
    static bool IsDedicatedServerNoVisuals(const UWorld* World);

    /** Returns current local HUD state (used by UI and automated verification). */
    const FFishingHUDState& GetHUDState() const { return HudState; }

private:
    struct FWaterSampleResult
    {
        bool bValidWater = false;
        bool bEmeraldLake = false;
        FVector SurfacePos = FVector::ZeroVector;
        float DepthCm = 0.f;
        FVector2D FlowDir = FVector2D(1.f, 0.f);
        float SpeedCmS = 0.f;
        FString ZoneName;
    };

    struct FWaterRippleRing
    {
        FVector Center = FVector::ZeroVector;
        float RadiusCm = 4.f;
        float MaxRadiusCm = 55.f;
        float Age = 0.f;
        float Duration = 0.9f;
        FLinearColor Color = FLinearColor(0.82f, 0.90f, 0.94f, 0.65f);
    };

    // --- Lifecycle & Assets ---
    void EnsureVisualsInitialized();
    void DestroyVisuals();
    void MountHUD();
    void UnmountHUD();
    void SetPhase(EFishingPhase NewPhase);
    const UFPSPlayerBodyComponent* GetCachedBodyComp() const;
    const UFPSTraversalComponent* GetCachedTraversalComp() const;
    const UFPSFootstepAudioComponent* GetCachedFootstepComp() const;
    const UProductionToolComponent* GetCachedToolComp() const;
    const UFPSCombatHealthComponent* GetCachedHealthComp() const;

    // --- Water & Ecology ---
    AForestVillageRegion* FindVillageRegion() const;
    UForestAquaticEcosystemComponent* FindAquaticEcosystem() const;
    bool SampleWaterAt(const FVector& WorldXY, FWaterSampleResult& Out) const;
    bool TraceAimWaterPoint(float DistanceCm, FWaterSampleResult& Out) const;
    float SampleWeatherRainIntensity() const;

    // --- State Machine Updates ---
    void TickLocalFishing(float Dt);
    void TickRemoteObserver(float Dt);
    void UpdateReadyAim(float Dt);
    void UpdateChargingCast(float Dt);
    void UpdateCastingFlight(float Dt);
    void UpdateWaitingBite(float Dt);
    void UpdateBiteWindow(float Dt);
    void UpdateFighting(float Dt);
    void UpdateCatchReveal(float Dt);
    void UpdateFailRecover(float Dt);

    void BeginCastLaunch();
    void EnterBiteWindow();
    void CommitStrikeSuccess(bool bGoldenCrit);
    void CompleteCatchSuccess();
    void BeginWeightedRetrieve(bool bFromEscape, const FString& CalloutText, const FLinearColor& CalloutColor);
    void TriggerFishingFailure(const FString& ReasonText);
    void PickNextFightSegment(bool bForceTired = false);
    void ReleaseClaimedEcosystemFish(bool bWasCaught);
    void PostCallout(const FString& Text, const FLinearColor& Color, float DurationSec = 1.6f);

    // --- Visuals, Rod Pose, 1P ModularOutfit-Safe Skeletal Arms, 3P World Rod, Catenary Line & Audio (`FishingVisuals.cpp`) ---
    void InitFirstPersonArmsRig();
    void PrepareWorldGrip(USkeletalMesh* BodyMesh);
    FTransform WorldRodPoseInActor() const;
    void AdvanceWorldRod(float Dt, const FFishingNetState& State);
    void PrepareWorldCrank(const FReferenceSkeleton& Ref);
    void WriteWorldClock(FFishingNetState& State) const;
    void ResetWorldMotion();
    float WorldCastWeight = 0.f;
    float WorldCrankWeight = 0.f;
    float WorldEase = 0.f;
    float WorldReaction = 0.f;
    float WorldSettle = 0.f;
    float RemoteMotionLag = 0.f;

    bool bForceFishingSnapshot = false;
    bool bDockView = false;
    bool bWorldActive = false;
    EFishingPhase LastWorldPhase = EFishingPhase::Inactive;
    FTransform WorldRodTarget = FTransform::Identity;
    FTransform WorldRodFrom = FTransform::Identity;
    TArray<FTransform> WorldCrankDigits;
    FVector WorldCrankPocket = FVector::ZeroVector;
    FQuat WorldPalmToWrist = FQuat::Identity;
    bool bWorldCrankReady = false;
    TWeakObjectPtr<USkeletalMeshComponent> WorldDrivenBody;
    double LastDockClock = -1.;
    void UpdateFirstPersonArmsIK(float Dt, const FFishingNetState& VisState);
    void UpdateRodAndLineVisuals(float Dt, const FFishingNetState& VisState, bool bIsLocal);
    void UpdateHookedFishVisuals(float Dt, const FFishingNetState& VisState, FVector* OutLiveMouthWorld = nullptr, const FVector* OverrideTipWorld = nullptr);
    void SetFishAnimation(UAnimSequence* Seq, bool bLoop, float PlayRate = 1.f);
    void SpawnWaterRipple(const FVector& Pos, float MaxRadiusCm, float DurationSec, const FLinearColor& Color = FLinearColor(0.84f, 0.92f, 0.96f, 0.72f));
    void DrawDynamicLineAndRipples(float Dt, const FVector& RodTipWorld, const FVector& LineEndWorld, float Tension01, bool bDrawLine, bool bDrawAimPreview);
    void PlaySplashAudio(const FVector& Pos, bool bDeep, float Volume = 0.75f, float Pitch = 1.f);
    void PlayCastWhooshAudio(float Pitch = 1.f, float Volume = 0.85f, bool bForceWorld3D = false);
    void PlayReelClickAudio(float Volume = 0.50f, float Pitch = 1.f, bool bForceWorld3D = false);
    void UpdateReelAudio(float Dt, const FFishingNetState& VisState, bool bIsLocal);
    void StopReelAudio(bool bImmediate = false);
    void SyncNetStateToServer(float Dt, bool bForce = false);

    // --- Multiplayer Replication & Authoritative RPCs ---
    UFUNCTION() void OnRep_NetState();

    UFUNCTION(Server, Unreliable)
    void ServerSyncVisualState(const FFishingNetState& InState, uint16 Generation);

    UFUNCTION(Server, Reliable)
    void ServerBeginFishingCast(uint32 Id, FVector Water);

    UFUNCTION(Client, Reliable)
    void ClientPrepareFishingCast(uint32 Id, uint8 Species, float Length, float Weight, float Scale, float Wait);

    UFUNCTION(Server, Reliable)
    void ServerStrikeFishingCast(uint32 Id);

    UFUNCTION(Server, Reliable)
    void ServerCommitFishingCatch(uint32 Id, bool bInPerfectStrike);

    UFUNCTION(Client, Reliable)
    void ClientFishingRejected(uint32 Id);

    UFUNCTION(Server, Reliable)
    void ServerNotifyFishingEnded(bool bKeepRod, uint16 Generation);

    bool CanFishOnServer() const;
    FFishingCastAuthority AuthorityCast;
    uint32 LocalCastId = 0;
    bool bCatchPrepared = false;
    bool bRemoteHasRod = false;
    uint16 LocalRestGeneration = 0;
    uint16 ServerRestGeneration = 0;

    UFUNCTION(Client, Reliable)
    void ClientNotifyCatchCommitted(bool bAddedToBackpack, uint8 SpeciesIndex, float LengthCm, float WeightKg, bool bInPerfectStrike);

    UPROPERTY(ReplicatedUsing=OnRep_NetState)
    FFishingNetState NetSnapshot;

    // Local IK, rod and camera run every frame. Only the paced snapshot goes on the wire.
    FFishingNetState RepState;

    // --- Cached Assets ---
    UPROPERTY(Transient) TObjectPtr<USkeletalMesh> RodSkelMesh = nullptr;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> BobberStaticMesh = nullptr;
    UPROPERTY(Transient) TObjectPtr<USkeletalMesh> FishSkelMesh = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimFishSwimIdle = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimFishSwimFast = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimFishBiteNibble = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimFishHookStruggle = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimFishAirLeap = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimFishTiredFloat = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimFishLandFlop = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimFishHookHang = nullptr;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SfxSplashLight = nullptr;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SfxSplashDeep = nullptr;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SfxCastWhoosh = nullptr;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> SfxCastWhooshes;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> SfxBaitPlops;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> SfxFishSplashes;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SfxReelSpinLoop = nullptr;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SfxReelDragLoop = nullptr;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> SfxReelClicks;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> AttFishingRod = nullptr;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> AttFishingWater = nullptr;
    UPROPERTY(Transient) TObjectPtr<USoundConcurrency> ConFishingAction = nullptr;

    // --- Runtime Scene Components ---
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> RodMeshComp = nullptr;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> WorldRodMeshComp = nullptr;
    UPROPERTY(Transient) TObjectPtr<UVillageOilArmsMeshComponent> ArmsMeshComp = nullptr;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BobberMeshComp = nullptr;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> FishMeshComp = nullptr;
    UPROPERTY(Transient) TObjectPtr<ULineBatchComponent> LineBatchComp = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ReelSpinAudioComp = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ReelDragAudioComp = nullptr;
    int32 LastWhooshIdx = -1;
    int32 LastBaitPlopIdx = -1;
    int32 LastFishSplashIdx = -1;
    int32 LastReelClickIdx = -1;
    bool bWasReelSpinAudible = false;
    bool bWasReelDragAudible = false;
    float ReelClickCooldown = 0.f;
    EFishingPhase PrevRemoteAudioPhase = EFishingPhase::Inactive;
    bool bRemoteAudioPhaseInitialized = false;
    UPROPERTY(Transient) TWeakObjectPtr<UAnimSequence> CurrentFishAnim;
    UPROPERTY(Transient) TWeakObjectPtr<AFPSGAMECharacter> OwnerChar;
    UPROPERTY(Transient) TWeakObjectPtr<UCameraComponent> OwnerCamera;
    UPROPERTY(Transient) TWeakObjectPtr<UFPSModularOutfitComponent> CachedOutfit;
    UPROPERTY(Transient) mutable TWeakObjectPtr<UFPSPlayerBodyComponent> CachedBodyComp;
    UPROPERTY(Transient) mutable TWeakObjectPtr<UFPSTraversalComponent> CachedTraversalComp;
    UPROPERTY(Transient) mutable TWeakObjectPtr<UFPSFootstepAudioComponent> CachedFootstepComp;
    UPROPERTY(Transient) mutable TWeakObjectPtr<UProductionToolComponent> CachedToolComp;
    UPROPERTY(Transient) mutable TWeakObjectPtr<UFPSCombatHealthComponent> CachedHealthComp;
    UPROPERTY(Transient) mutable TWeakObjectPtr<AForestVillageRegion> CachedRegion;
    UPROPERTY(Transient) mutable TWeakObjectPtr<UForestAquaticEcosystemComponent> CachedEcoComp;

    struct FFishingArmIKHand
    {
        int32 Clavicle = INDEX_NONE;
        int32 Upper    = INDEX_NONE;
        int32 Lower    = INDEX_NONE;
        int32 Hand     = INDEX_NONE;
        TArray<int32> Bones;
        FTransform Grip = FTransform::Identity;
    };
    FFishingArmIKHand ArmHands[2];
    TArray<FTransform> ArmLocalRef;
    TArray<FTransform> ArmBindPose;
    TArray<FTransform> ArmRestPose;
    TArray<FTransform> ArmPose;
    TArray<int32> ArmAllBones;
    TMap<int32, FQuat> ArmFingerCurls;
    TArray<FTransform> ArmLeftCrankFistLocal;
    FVector LeftCrankPinchInHand = FVector::ZeroVector;
    FVector LastRightWristMetricsDeg = FVector::ZeroVector;
    FVector LastLeftWristMetricsDeg = FVector::ZeroVector;
    FVector LastLeftElbowMetrics = FVector::ZeroVector;
    FVector LastLeftFistPronationMetrics = FVector::ZeroVector;
    FFishingLocomotionState LocomotionState;
    FFishingLocomotionSample LastLocomotionSample;
    FVector LastLocomotionCamOffset = FVector::ZeroVector;
    FVector LastLocomotionTelemetry = FVector::ZeroVector;
    float QALocomotionElapsed = 0.f;
    bool bArmsRigReady = false;
    bool bQAForceThirdPerson = false;
    float LeftHandCrankBlend = 0.f;
    float LeftHandCastBlend  = 0.f;
    float CastWhipTimer      = -1.f;
    float StrikeJerkTimer    = -1.f;
    float TwitchLureTimer    = -1.f;
    float TwitchLureSign     = 1.f;
    bool  bTwitchSplashFired = false;
    bool  bRetrieveFromEscape = false;
    FVector RetrieveStartBobberPos = FVector::ZeroVector;
    float RetrieveDuration = 1.12f;
    bool  bRetrieveLiftSplashFired = false;
    bool  bRetrieveSettleImpulseFired = false;
    float QAActionElapsed = 0.f;
    int32 QAActionTwitchCount = 0;

    // 3P / Remote world body grip transfer cache (exact VillageOilCarry / FFPSBodyGripRig pattern)
    UPROPERTY(Transient) TWeakObjectPtr<USkeletalMesh> WorldGripMesh;
    TArray<FTransform> WorldBindPose;
    TArray<FTransform> WorldFingerPose;
    TArray<int32> WorldFingers[2];
    FTransform WorldGripInWrist[2] = { FTransform::Identity, FTransform::Identity };

    TSharedPtr<SFishingHUDWidget> HUDWidget;
    TSharedPtr<SWidget> HUDViewportRoot;
    bool bHUDMounted = false;
    bool bWasHUDCollapsed = false;
    bool bAssetsInitialized = false;
    bool bWasRodEquipped = false;
    bool bWasFirstPersonSuppressed = false;
    bool bWasArmsHiddenInGame = false;
    float EquipRaiseElapsed = -1.f;
    static constexpr float kEquipRaiseSeconds = 0.28f;
    bool bQAPreviewMode = false;
    bool bQAStepReal1PPose = false;

    // --- Local Gameplay State ---
    EFishingPhase Phase = EFishingPhase::Inactive;
    float PhaseElapsed = 0.f;
    float TotalClock = 0.f;
    FRandomStream Rng;

    // Aim & Cast
    FWaterSampleResult AimWater;
    FWaterSampleResult CastWater;
    bool bPrimaryHeld = false;
    bool bSecondaryHeld = false;
    float CastCharge01 = 0.f;
    float CastLaunchCharge01 = 0.f;
    bool  bCastBobberReleased = false;
    bool  bCastWhooshPlayed = false;
    float CastDistanceCm = 1100.f;
    FVector CastStartPos = FVector::ZeroVector;
    FVector CastTargetPos = FVector::ZeroVector;
    float CastFlightDuration = 0.65f;

    // Bobber & Ecosystem Fish Engagement
    FVector BobberWorldPos = FVector::ZeroVector;
    FVector BobberRestAnchor = FVector::ZeroVector;
    float BobberDipOffsetCm = 0.f;
    float BobberDipVelCmS = 0.f;
    float WaitTargetDuration = 16.5f;
    float ApproachStartFrac = 0.52f;
    float TwitchLureCooldown = 0.f;
    int32 EngagedEcoAgentIdx = INDEX_NONE;
    bool bFishApproachingBobber = false;
    float NibbleTimer = 0.f;
    int32 NibblesRemaining = 0;

    // Bite & Strike
    float BiteDuration = 1.25f;
    bool bPerfectStrike = false;

    // Scheme A 4-Way Fight & Smooth Curved Trajectory State
    uint8 ActiveSpeciesIdx = 0;
    float ActiveFishLengthCm = 42.f;
    float ActiveFishWeightKg = 1.2f;
    float ActiveFishScale = 1.f;
    FVector FishWorldPos = FVector::ZeroVector;
    FVector FishSwimDir = FVector::ForwardVector;
    float FishYawDeg = 0.f;
    float FishAirHeightCm = 0.f;
    float FishRollDeg = 0.f;
    float FishPitchDeg = 0.f;

    EFishFightBehavior FightBehavior = EFishFightBehavior::BurstRun;
    float SegmentTimeRemaining = 2.4f;
    float SegmentInitialDuration = 2.4f;
    float FishStamina = 100.f;
    float FishMaxStamina = 100.f;
    float LineTension01 = 0.15f;
    float FightDistanceCm = 1200.f;
    float FightInitialDistCm = 1200.f;
    float FightLateralAngleRad = 0.f; // Angular bearing from angler forward axis
    float FishSwimSideSign = 1.f;     // Horizontal projection sign
    FVector2D FishLungeDir2D = FVector2D(1.f, 0.f);         // Discrete 4-way target (Left/Right/Down/Up)
    FVector2D SmoothedFishLunge2D = FVector2D(1.f, 0.f);    // Smoothly rotated lunge dir (zero 90-deg jumps)
    int32 LastLungeDirIndex = -1;
    float FishHeadingWorldRad = 0.f;  // Continuous curved water swim heading
    float FishSwimSpeedCmS = 140.f;
    float FishSubmergeCurCm = -12.f;
    FVector FightBaseFwd = FVector::ForwardVector;
    float ForwardKeyAxis = 0.f;
    float LateralKeyAxis = 0.f;
    float MousePullAccum = 0.f;
    FVector2D MousePullAccum2D = FVector2D::ZeroVector;
    float SmoothedPlayerPull = 0.f;
    FVector2D SmoothedPlayerPull2D = FVector2D::ZeroVector;
    bool bCounterAligned = false;
    bool bWrongPullDirection = false;
    bool bFishRecoveringStamina = false;
    float WrongPullEscape01 = 0.f;

    // AirLeap QTE
    bool bAirLeapQTEActive = false;
    bool bAirLeapQTEResolved = false;
    float AirLeapQTETimer = 0.f;
    float AirLeapQTEDuration = 0.85f;
    int32 LeapsTriggeredCount = 0;
    float FightSplashCooldown = 0.f;

    // Catch Reveal & Gravity-True 3D Pendulum Suspension + Rod Inertial Tracking
    FVector RevealStartPos = FVector::ZeroVector;
    FVector HangMouthWorldPos = FVector::ZeroVector;
    FVector LastPendulumDown = FVector(0.f, 0.f, -1.f);
    FVector LastCatchRevealMetrics = FVector::ZeroVector;
    FVector PrevPinnedMouthWorld = FVector::ZeroVector;
    bool    bHasPrevPinnedMouth = false;
    FVector PrevRodTipWorldPos = FVector::ZeroVector;
    FVector PrevRodTipVelCmS = FVector::ZeroVector;
    FVector FilteredRodTipAccCmS2 = FVector::ZeroVector;
    bool    bHasPrevRodTip = false;
    FVector2D HangSwingRad = FVector2D::ZeroVector;
    FVector2D HangSwingVelRadS = FVector2D::ZeroVector;
    float   HangLineLengthCm = 104.f;
    float   HangTwistYawDeg = 0.f;
    float   HangTwistVelDegS = 0.f;
    float   CatchStruggleBurst01 = 0.f;
    float   CatchStrugglePlayRate = 0.55f;
    float   CatchBurst1StartSec = 0.65f;
    float   CatchBurst2StartSec = 2.00f;
    float   CatchBurstSign = 1.f;
    bool    bCatchBurst1ImpulseFired = false;
    bool    bCatchBurst2ImpulseFired = false;
    FQuat   PrevRodWorldQuat = FQuat::Identity;
    bool    bHasPrevRodQuat = false;
    FVector SmoothedRodLocOffset = FVector::ZeroVector;
    FRotator SmoothedRodRotOffset = FRotator::ZeroRotator;
    float SmoothedBendPitch = 0.f;
    float SmoothedBendYaw = 0.f;
    float SmoothedReelSpin = 0.f;
    float NetSyncAccum = 0.f;

    // Callout & HUD Cache
    FString ActiveCalloutText;
    FLinearColor ActiveCalloutColor = FLinearColor(0.95f, 0.84f, 0.48f, 1.f);
    float CalloutTimer = 0.f;
    float CalloutDuration = 1.5f;
    float CatchCardTimer = 0.f;
    FFishingHUDState HudState;
    TArray<FWaterRippleRing> Ripples;
};
