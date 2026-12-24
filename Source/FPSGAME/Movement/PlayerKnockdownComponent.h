#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "PlayerKnockdownComponent.generated.h"
class APlayerController;
class UCameraComponent;
class USceneComponent;
class UFPSCombatHealthComponent;
class UFPSPlayerBodyComponent;

/**
 * Pawn-owned player knockdown (2026-11-14): fall on the back, lie, get up (PlayerKnockdownMotion, 2.60 s).
 * The server starts it and replicates the start time; every machine replays the same clock. While it runs,
 * move/look/action input is locked like the guard-break stun, the world body plays the full-body
 * "Knockdown" clip for everyone, the owner's first-person camera follows that body's head and the two-handed
 * sword plays A_RuneSword_Knockdown; every other first-person weapon is knocked down out of the frame and brought
 * back up while standing (PlayerKnockdownMotion::ViewmodelDrop). Without the full-body clip (e.g. a body variant
 * that has none) the owner's legs are hidden and the camera uses the keyed fallback curve.
 * A knockdown while airborne waits for the landing; in water, while flying or resting on furniture it is refused.
 * Dying on the ground keeps the body lying (a death while still rising sinks back down) and the death camera low.
 * The server rejects hit reports, spell casts and quick-combat starts while it runs. Entry: the Y test key only.
 */
UCLASS(ClassGroup=(Combat),meta=(BlueprintSpawnableComponent))
class FPSGAME_API UPlayerKnockdownComponent : public UActorComponent
{
    GENERATED_BODY()
    friend class UPlayerKnockdown1PAuditCommandlet;
public:
    UPlayerKnockdownComponent();
    static UPlayerKnockdownComponent* GetOrCreate(AActor* Owner);
    /** Hash lookup (no component scan); every knockdown component registers itself with its owner. */
    static UPlayerKnockdownComponent* Find(const AActor* Owner);
    static bool IsKnockedDown(const AActor* Owner);
    static bool IsKnockedDownOrPending(const AActor* Owner)
    {
        const auto* Found = Find(Owner);
        return Found && (Found->bActive || Found->bPendingLanding || Found->bBuckOffAirborne || Found->bPinnedActive);
    }
    /** Reference frame for camera-space first-person arm solvers: ViewmodelDropRoot while reparented, else FallbackCamera. */
    static const USceneComponent* ViewmodelFrame(const AActor* Owner,const USceneComponent* FallbackCamera,const USceneComponent* Component=nullptr);
    /** Attach parent for first-person viewmodels that maintain their own camera attachment (e.g. mirrored pistol). */
    static USceneComponent* MutableViewmodelFrame(const AActor* Owner,USceneComponent* FallbackCamera);
    /** The owner's first-person legs are hidden only when no full-body knockdown is available for this body. */
    static bool HidesOwnerLowerBody(const AActor* Owner);
    /** Death camera while the body is held on the ground (see Death* in PlayerKnockdownMotion). */
    static bool GetDeathHoldView(const AActor* Owner,FVector& Eye,FRotator& Rotation);
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;
    /** Authority only. Ignored while a knockdown runs or waits, while dead, in water, flying or resting. The body
     *  clip falls on the back, away from the current facing; a hit from another side needs its own clip first. */
    bool Apply();
    /** Authority: starts airborne buck-off / throw back-fall immediately, seamlessly continuing into ground impact & 1P/3P get-up on touchdown.
     *  @param bAutoCommitLandingOnAuthority  When true (e.g. Boss grab throw with no HorseRiderComponent), authority automatically
     *         commits landing impact & full 0.58s->2.60s get-up animation the tick the pawn lands on the ground! */
    bool BeginBuckOff(const FVector& FallDirection, bool bAutoCommitLandingOnAuthority = false);
    /** Authority: commits ground impact timing (0.58s -> 0.62s back slam) and wall clearance when a bucked rider touches down. */
    void CommitBuckOffLanding();
    /** Local/remote immediate airborne visual lead-in driven from replicated ThrowVelocity before/alongside component replication. */
    void StartBuckOffAirborneLocal(const FVector& FallDirection, float InitialAirAge = 0.f);
    /** Authority: knocks player down and holds them pinned on their back under full control lock for up to HoldSeconds
     *  (e.g. Boss MimicSprite 3s pounce stab pin). While pinned, 1P/3P camera smoothly locks straight onto InCaptor's
     *  steady Actor-space aim point (modeled after USymbioticHeartGrabVictimComponent). Calling EndPinnedKnockdown
     *  (or automatic timeout) seamlessly chains into the native 1P+3P player stand-up animation (1.05s -> 2.60s). */
    bool BeginPinnedKnockdown(AActor* InCaptor, float HoldSeconds = 3.0f, const FVector& InCaptorAimOffsetLocal = FVector(12.f, 0.f, 92.f));
    /** Authority: releases an active pinned knockdown (matching InCaptor, or any captor if nullptr) and seamlessly plays the native stand-up animation. */
    void EndPinnedKnockdown(AActor* InCaptor = nullptr);
    bool IsPinned() const { return bPinnedActive; }
    static bool IsPinned(const AActor* Owner);
    AActor* GetPinCaptor() const { return PinCaptor.Get(); }
    bool IsRunning() const { return bActive; }
    /** Seconds since the knockdown started, on the shared clock. */
    float Age() const;
    /** World body: clip time and full-body blend weight (0 when neither running nor holding a death). */
    void BodyAnimationSample(float& Seconds,float& Weight) const;
    /** This body has the "Knockdown" clip and its authored eye track. */
    bool HasFullBody() const;
    /** Owner camera: undo last frame's fall before the camera layers run ... */
    void RestoreCamera(UCameraComponent& Camera);
    /** ... and put this frame's fall on top of them (the viewmodel is attached to this camera). */
    void ApplyCamera(UCameraComponent& Camera);
protected:
    virtual void OnRegister() override;
    virtual void OnUnregister() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    void Begin(float InitialAge);
    void Release();
    bool IsOwnerDead() const;
    /** Latch the moment of a death that happens during the knockdown (called from every reader). */
    void UpdateDeathLatch() const;
    /** Clip time to hold after a death on the ground; < 0 when the normal death plays. */
    float DeathHoldTime() const;
    bool DeathHoldView(FVector& Eye,FRotator& Rotation) const;
    /** Generic weapon drop: reparent the camera's first-person children (except a weapon with its own clip)
     *  under one root for the knockdown, drive that root, and put them back unchanged at the end. */
    void BeginViewmodelDrop();
    void SyncViewmodelDrop();
    void EndViewmodelDrop();
    UPROPERTY(Transient) TObjectPtr<USceneComponent> ViewmodelDropRoot;
    TArray<TWeakObjectPtr<USceneComponent>> DroppedViewmodels;
    UFUNCTION() void OnRep_StartedAt();
    UFUNCTION() void OnRep_BuckOffStartedAt();
    UFUNCTION() void OnRep_PinState();
    void BeginPinLocal(float InitialElapsed);
    void ClearPinCollisionIgnore();
    FVector ComputeSteadyPinCaptorAimWorld() const;
    void OnPinFailsafeExpired();
    void PushClearOfBackWall();
    /** Server world time of the last knockdown start; < 0 before the first one. */
    UPROPERTY(ReplicatedUsing=OnRep_StartedAt) double StartedAt=-1.;
    UPROPERTY(ReplicatedUsing=OnRep_BuckOffStartedAt) double BuckOffStartedAt=-1.;
    UPROPERTY(Replicated) FVector_NetQuantizeNormal BuckOffDirection=FVector::ZeroVector;
    UPROPERTY(ReplicatedUsing=OnRep_PinState) double PinStartedAt=-1.;
    UPROPERTY(ReplicatedUsing=OnRep_PinState) double PinEndsAt=-1.;
    UPROPERTY(Replicated) TWeakObjectPtr<AActor> PinCaptor;
    UPROPERTY(Replicated) FVector_NetQuantize10 PinAimOffsetLocal=FVector(8.f,0.f,84.f);
    UPROPERTY(Replicated) float PinBodyYaw=0.f;
    double LocalStartedAt=0.;
    double LocalPinStartedAt=0.;
    double BuckOffAirLocalStart=0.;
    float BuckOffStartYaw=0.f, BuckOffTargetYaw=0.f;
    bool bActive=false;
    bool bPinnedActive=false;
    bool bBuckOffAirborne=false;
    bool bBuckOffAutoCommitAuthority=false;
    bool bPinIgnoredCaptor=false;
    bool bPinOverrodePawnCollision=false;
    bool bPinSavedControllerYaw=false;
    bool bPinOrigControllerYaw=true;
    bool bPinLockedMovement=false;
    bool bHasPinnedCameraBlend=false;
    bool bPinLatchedTorsoZ=false;
    ECollisionResponse SavedPinPawnCollision=ECR_Block;
    float PinLockedBodyYaw=0.f;
    float PinInitialPitch=0.f;
    float PinLatchedTorsoMaxZ=-1e9f;
    FRotator LastPinnedCameraRot=FRotator::ZeroRotator;
    double PinEndedLocalAt=-10.;
    TWeakObjectPtr<AActor> IgnoredPinCaptor;
    FTimerHandle PinFailsafeTimer;
    /** Server: knocked down in the air; starts on landing (or gives up after PlayerKnockdownMotion::LandingWait). */
    bool bPendingLanding=false;
    double PendingSince=0.;
    mutable bool bDeathLatched=false;
    mutable float DeathAge=0.f;
    mutable double DeathAt=0.;
    bool bCameraApplied=false;
    FVector CameraBaseRelative=FVector::ZeroVector;
    /** Last first-person knockdown view, for the death camera once the character stops ticking. */
    FVector LastEye=FVector::ZeroVector;
    float LastBaseEyeCm=170.f,LastBasePitch=0.f,LastYaw=0.f,LastRoll=0.f;
    bool bHasLastView=false;
    TWeakObjectPtr<APlayerController> LockedController;
    TWeakObjectPtr<UFPSCombatHealthComponent> CachedHealth;
    TWeakObjectPtr<UFPSPlayerBodyComponent> CachedBody;
    FTimerHandle Timer;
};
