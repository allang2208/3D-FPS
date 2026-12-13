#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/BoneReference.h"
#include "GameFramework/Character.h"
#include "VillageStablemasterMounted.generated.h"

class AStableRidingHorse;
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

/** Procedural mounted equestrian + Highland Longbow archery AnimInstanceProxy for SK_Stablemaster_Body. */
struct FPerkinsMountedAnimProxy : public FAnimInstanceProxy
{
    FPerkinsMountedAnimProxy() = default;
    explicit FPerkinsMountedAnimProxy(UAnimInstance* InInstance) : FAnimInstanceProxy(InInstance) {}

    FBoneReference Hips, Spine, Spine01, Spine02, Neck, Head;
    FBoneReference LeftUpLeg, LeftLeg, LeftFoot;
    FBoneReference RightUpLeg, RightLeg, RightFoot;
    FBoneReference LeftShoulder, LeftArm, LeftForeArm, LeftHand;
    FBoneReference RightShoulder, RightArm, RightForeArm, RightHand;
    TArray<FBoneReference> HandFingerBones; // 38 grafted MetaHuman hand/finger bones on SK_Stablemaster_Body_R8
    FBoneReference LeftMiddle1, LeftIndex1, LeftPinky1;
    FBoneReference RightMiddle1, RightIndex1, RightPinky1;

    // Component-space goals populated in PreUpdate from AVillageStablemasterMounted
    bool bHasHorseContacts = false;
    FVector SaddleCS = FVector(0.0, 0.0, 96.0);
    FVector StirrupLCS = FVector(26.0, 8.0, 26.0);
    FVector StirrupRCS = FVector(-26.0, 8.0, 26.0);
    float AimYawLocalDeg = 0.f;
    float AimPitchDeg = 0.f;
    float DrawAlpha = 0.f;
    float ReleaseRecoil = 0.f;
    float AimWeight = 0.f;
    float BreathTime = 0.f;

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

    // Anatomical 2-bone arm solver with natural elbow-patch orientation & forearm axial twist distribution
    // (prevents forearm/elbow spiral twist & upside-down elbow patch on SK_Stablemaster_Body_R8's 3-bone arm chain).
    static void SolveArmChainAnatomical(
        FCSPose<FCompactPose>& Pose,
        FCSPose<FCompactPose>& RefCS,
        const FBoneReference& EndBone,
        const FVector& TargetCS,
        const FVector& PoleCS,
        const FQuat& EndRotCS,
        bool bIsLeft);

    // Cached rigid LeftHand -> BowRoot contract from Blender BVHTree zero-clip fit against SM_WoodSteelLongbow_Grip
    bool bHasBowInLeftHand = false;
    FTransform CachedBowInLeftHand = FTransform::Identity;
};

UCLASS()
class FPSGAME_API UVillageStablemasterMountedAnimInstance : public UAnimInstance
{
    GENERATED_BODY()
public:
    UVillageStablemasterMountedAnimInstance() : Proxy(this) {}

    void SetMountedInputs(
        bool bInHasHorseContacts,
        const FVector& InSaddleCS,
        const FVector& InStirrupLCS,
        const FVector& InStirrupRCS,
        float InAimYawLocalDeg,
        float InAimPitchDeg,
        float InDrawAlpha,
        float InReleaseRecoil,
        float InAimWeight);

    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return &Proxy; }
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override {}

private:
    FPerkinsMountedAnimProxy Proxy;

    bool bInputHasHorseContacts = false;
    FVector InputSaddleCS = FVector(0.0, 0.0, 96.0);
    FVector InputStirrupLCS = FVector(26.0, 8.0, 26.0);
    FVector InputStirrupRCS = FVector(-26.0, 8.0, 26.0);
    float InputAimYawLocalDeg = 0.f;
    float InputAimPitchDeg = 0.f;
    float InputDrawAlpha = 0.f;
    float InputReleaseRecoil = 0.f;
    float InputAimWeight = 0.f;

    friend struct FPerkinsMountedAnimProxy;
};

/**
 * Wilderness rescue encounter actor for Stablemaster Perkins ("马厩管理员·珀金斯"):
 *   - Reuses BP_Stablemaster's exact body & LikenessR6 head meshes
 *   - Rides a real immortal AStableRidingHorse with exact saddle/stirrup contact IK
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
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual float TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override { return 0.f; }

    void BindMountedHorse(AStableRidingHorse* InHorse);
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

    float ShotCycleTime = 0.f;
    bool bShotFiredThisCycle = false;
    bool bDrawSoundPlayedThisCycle = false;
    float SmoothedAimWeight = 0.f;
    float SmoothedAimYawLocal = 0.f;
    float SmoothedAimPitch = 0.f;

    AActor* PickActiveTargetAuthority() const;
    void EnsureVisualsLoaded();
    void UpdateMountedPlacement(float DeltaSeconds);
    void TickAuthorityCombat(float DeltaSeconds);
    void TickPresentation(float DeltaSeconds);
    void UpdateBowAndStringPresentation(float DrawAlpha, float AimWeight, bool bShowNockedArrow);
    void SetRodBetween(UStaticMeshComponent* Rod, const FVector& A, const FVector& B, float RadiusCm) const;
    void DeliverNonLethalArrowDamageAuthority(TWeakObjectPtr<AActor> Victim, FVector HitOrigin);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastFireVisualArrow(FVector_NetQuantize StartLoc, FVector_NetQuantize EndLoc);
};
