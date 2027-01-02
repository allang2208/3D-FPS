#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/BoneReference.h"
#include "GameFramework/Character.h"
#include "VillageStablemasterMounted.generated.h"

class AStableRidingHorse;
class UAnimSequence;
class UBowFlexMeshComponent;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class USoundBase;

UENUM()
enum class EPerkinsEncounterState : uint8
{
    Standby = 0,            // Waiting on hilltop with 3 loose horses before player approaches
    Combat = 1,             // Actively firing Highland Longbow from horseback (low non-lethal damage)
    PostCombatDialogue = 2, // Monsters defeated; bow lowered, facing player for rescue dialogue
    Departing = 3           // Player rescued & talked; about to return to village
};

UENUM()
enum class EPerkinsBowClipSlot : uint8
{
    Carry = 0,
    Ready = 1,
    Draw = 2,
    Hold = 3,
    Release = 4,
    Count = 5
};

/**
 * Mounted equestrian + standalone copied 3P archery AnimInstanceProxy for SK_Stablemaster_Body_R8.
 * - Upper body evaluates Perkins's own standalone A_Perkins_Bow_{Carry,Ready,Draw,Hold,Release} assets
 *   (copied onto SK_Stablemaster_Body_R8_Skeleton; zero cross-reference to player animations).
 * - Lower body (Hips + legs) keeps live saddle seat & stirrup 2-bone IK on AStableRidingHorse.
 */
struct FPerkinsMountedAnimProxy : public FAnimInstanceProxy
{
    FPerkinsMountedAnimProxy() = default;
    explicit FPerkinsMountedAnimProxy(UAnimInstance* InInstance) : FAnimInstanceProxy(InInstance) {}

    FBoneReference Hips, Spine, Spine01, Spine02, Neck, Head;
    FBoneReference LeftUpLeg, LeftLeg, LeftFoot;
    FBoneReference RightUpLeg, RightLeg, RightFoot;

    // Standalone Perkins bow clips copied from AnimInstance in PreUpdate
    TWeakObjectPtr<UAnimSequence> BowClips[static_cast<int32>(EPerkinsBowClipSlot::Count)];

    // Component-space goals populated in PreUpdate from AVillageStablemasterMounted
    bool bHasHorseContacts = false;
    FVector SaddleCS = FVector(0.0, 0.0, 96.0);
    FVector StirrupLCS = FVector(26.0, 8.0, 26.0);
    FVector StirrupRCS = FVector(-26.0, 8.0, 26.0);
    float AimYawLocalDeg = 0.f;
    float AimPitchDeg = 0.f;
    float DrawAlpha = 0.f;
    float ReleasePhase = 0.f;
    float AimWeight = 0.f;
    float BreathTime = 0.f;

    // Smooth clip crossfade state
    EPerkinsBowClipSlot ActiveSlot = EPerkinsBowClipSlot::Carry;
    EPerkinsBowClipSlot PrevSlot = EPerkinsBowClipSlot::Carry;
    float ActiveClipTime = 0.f;
    float PrevClipTime = 0.f;
    float SlotBlendAlpha = 1.f;
    float SlotBlendDuration = 0.18f;

    virtual void Initialize(UAnimInstance* InAnimInstance) override;
    virtual void CacheBones() override;
    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
    virtual bool Evaluate(FPoseContext& Output) override;

private:
    static void SolveChain2Bone(
        FCSPose<FCompactPose>& Pose,
        const FBoneReference& EndBone,
        const FVector& TargetCS,
        const FVector& PoleCS,
        float Weight,
        const FQuat* OptionalEndRotCS = nullptr);

    UAnimSequence* ResolveClip(EPerkinsBowClipSlot Slot) const;
};

UCLASS()
class FPSGAME_API UVillageStablemasterMountedAnimInstance : public UAnimInstance
{
    GENERATED_BODY()
public:
    UVillageStablemasterMountedAnimInstance() : Proxy(this) {}

    void SetBowClips(
        UAnimSequence* InCarry,
        UAnimSequence* InReady,
        UAnimSequence* InDraw,
        UAnimSequence* InHold,
        UAnimSequence* InRelease);

    void SetMountedInputs(
        bool bInHasHorseContacts,
        const FVector& InSaddleCS,
        const FVector& InStirrupLCS,
        const FVector& InStirrupRCS,
        float InAimYawLocalDeg,
        float InAimPitchDeg,
        float InDrawAlpha,
        float InReleasePhase,
        float InAimWeight);

    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return &Proxy; }
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override {}

private:
    FPerkinsMountedAnimProxy Proxy;

    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCarry;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipReady;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipDraw;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipHold;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipRelease;

    bool bInputHasHorseContacts = false;
    FVector InputSaddleCS = FVector(0.0, 0.0, 96.0);
    FVector InputStirrupLCS = FVector(26.0, 8.0, 26.0);
    FVector InputStirrupRCS = FVector(-26.0, 8.0, 26.0);
    float InputAimYawLocalDeg = 0.f;
    float InputAimPitchDeg = 0.f;
    float InputDrawAlpha = 0.f;
    float InputReleasePhase = 0.f;
    float InputAimWeight = 0.f;

    friend struct FPerkinsMountedAnimProxy;
};

/**
 * Wilderness rescue encounter actor for Stablemaster Perkins ("马厩管理员·珀金斯"):
 *   - Uses SK_Stablemaster_Body_R8 + LikenessR6 head meshes
 *   - Rides a real immortal AStableRidingHorse with exact saddle/stirrup contact IK
 *   - Evaluates Perkins's own standalone copied A_Perkins_Bow_* animations (zero player cross-reference)
 *   - Equips Highland Longbow (SK_WoodSteelLongbow_Original) & fires low-damage non-lethal arrows
 *   - Supports forced post-combat dialogue and multiplayer replication (0 dedicated-server visual cost)
 */
UCLASS()
class FPSGAME_API AVillageStablemasterMounted : public ACharacter
{
    GENERATED_BODY()
public:
    AVillageStablemasterMounted(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

    virtual void BeginPlay() override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual float TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override { return 0.f; }

    void BindMountedHorse(AStableRidingHorse* InHorse);
    void UpdateMountedPlacement(float DeltaSeconds);
    void SetEncounterStateAuthority(EPerkinsEncounterState NextState);
    void SetCombatTargetsAuthority(AActor* InWitch, AActor* InFleshHand);
    EPerkinsEncounterState GetEncounterState() const { return EncounterState; }
    AStableRidingHorse* GetMountedHorse() const { return MountedHorse.Get(); }

    /** Editor/QA helper: loads visuals, seats Perkins on InHorse, evaluates one mounted archery frame & updates flexed bow/string. */
    UFUNCTION(BlueprintCallable, Category="Perkins")
    void ApplyEditorPreviewPose(AStableRidingHorse* InHorse, float InDrawAlpha, float InAimYawWorld, float InAimPitchDeg, float InAimWeight);

    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

private:
    UPROPERTY(VisibleAnywhere, Category="Perkins") TObjectPtr<USkeletalMeshComponent> HeadMesh;
    UPROPERTY(VisibleAnywhere, Category="Perkins") TObjectPtr<USceneComponent> BowRoot;
    UPROPERTY(VisibleAnywhere, Category="Perkins") TObjectPtr<UBowFlexMeshComponent> BowMesh;
    UPROPERTY(VisibleAnywhere, Category="Perkins") TObjectPtr<UStaticMeshComponent> BowGripMesh;
    UPROPERTY(VisibleAnywhere, Category="Perkins") TObjectPtr<UStaticMeshComponent> BowRestMesh;
    UPROPERTY(VisibleAnywhere, Category="Perkins") TObjectPtr<UStaticMeshComponent> BowStringUpper;
    UPROPERTY(VisibleAnywhere, Category="Perkins") TObjectPtr<UStaticMeshComponent> BowStringLower;
    UPROPERTY(VisibleAnywhere, Category="Perkins") TObjectPtr<UStaticMeshComponent> NockedArrowMesh;

    /** Computes exact rigid LeftHand -> BowRoot transform from SK_Stablemaster_Body_R8 ref-pose hand basis. */
    FTransform ComputeBowInLeftHandTransform() const;

    bool bVisualsLoaded = false;
    bool bLocalPresentation = false;
    bool bEncounterObserved = true;
    bool bPosePreview = false;
    double NextPresenceAt = -1.;
    double LastVisualUse = -100.;
    TSharedPtr<struct FStreamableHandle> VisualPreload;
    void UpdateEncounterBudget();
    void ReleaseEncounterArt();
    bool bCachedBowInLeftHand = false;
    FTransform CachedBowInLeftHand = FTransform::Identity;

    UPROPERTY(Replicated) TObjectPtr<AStableRidingHorse> MountedHorse;
    UPROPERTY(Replicated) EPerkinsEncounterState EncounterState = EPerkinsEncounterState::Standby;
    UPROPERTY(Replicated) float ReplicatedAimYawWorld = 0.f;
    UPROPERTY(Replicated) float ReplicatedAimPitchDeg = 0.f;
    UPROPERTY(Replicated) float ReplicatedCyclePhase = 0.f;

    TWeakObjectPtr<AActor> TargetWitch;
    TWeakObjectPtr<AActor> TargetFleshHand;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BowDrawSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BowReleaseSound;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimBowCarry;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimBowReady;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimBowDraw;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimBowHold;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimBowRelease;

    float ShotCycleTime = 0.f;
    bool bShotFiredThisCycle = false;
    bool bDrawSoundPlayedThisCycle = false;
    float SmoothedAimWeight = 0.f;
    float SmoothedAimYawLocal = 0.f;
    float SmoothedAimPitch = 0.f;

    AActor* PickActiveTargetAuthority() const;
    void SyncPlayerAllyRegistrationAuthority();
    void EnsureVisualsLoaded();
    void PushClipsToAnimInstance();
    void TickAuthorityCombat(float DeltaSeconds);
    void TickPresentation(float DeltaSeconds);
    void UpdateBowAndStringPresentation(float DrawAlpha, float AimWeight, bool bStringHooked, bool bShowNockedArrow);
    void SetRodBetween(UStaticMeshComponent* Rod, const FVector& A, const FVector& B, float RadiusCm) const;
    void DeliverNonLethalArrowDamageAuthority(TWeakObjectPtr<AActor> Victim, FVector HitOrigin);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastFireVisualArrow(FVector_NetQuantize StartLoc, FVector_NetQuantize EndLoc);
};
