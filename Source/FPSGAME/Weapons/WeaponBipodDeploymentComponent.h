#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/EngineTypes.h"
#include "WeaponBipodDeploymentComponent.generated.h"

class AFPSGAMECharacter;
class UPKMBipodComponent;
class UPrimitiveComponent; class UFPSGunplayAnimInstance;
struct FWeaponHandling;

UENUM(BlueprintType)
enum class EWeaponBipodDeploymentState : uint8
{
    Unavailable, Available, Deploying, Deployed, Releasing
};

USTRUCT()
struct FWeaponBipodNetState
{
    GENERATED_BODY()
    UPROPERTY() uint16 Sequence=0;
    UPROPERTY() bool bActive=false;
    UPROPERTY() FString WeaponInstance;
    UPROPERTY() FVector_NetQuantize100 FeetA=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize100 FeetB=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize100 Anchor=FVector::ZeroVector;
    UPROPERTY() FRotator Aim=FRotator::ZeroRotator;
    UPROPERTY() double StartedAt=0.;
};

/** Predicted local presentation with server-owned support and movement lock. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UWeaponBipodDeploymentComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UWeaponBipodDeploymentComponent();
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    // Called on entry to ADS, not continuously while the aim input is held.
    UFUNCTION(BlueprintCallable, Category="Weapon|Bipod") bool TryDeployFromADS();
    UFUNCTION(BlueprintCallable, Category="Weapon|Bipod") void Release(bool bImmediate=false);
    UFUNCTION(BlueprintPure, Category="Weapon|Bipod") EWeaponBipodDeploymentState GetDeploymentState() const;
    UFUNCTION(BlueprintPure, Category="Weapon|Bipod") bool IsDeployed() const { return bRequested && HandlingBlend()>=.999f; }
    UFUNCTION(BlueprintPure, Category="Weapon|Bipod") float GetDeploymentBlend() const { return Blend; }
    FString GetHint() const;
    float RecoilMultiplier() const { return FMath::Lerp(1.f,MountedRecoilScale,HandlingBlend()); }
    float SpreadMultiplier() const { return FMath::Lerp(1.f,MountedSpreadScale,HandlingBlend()); }
    float MotionMultiplier() const { return FMath::Lerp(1.f,.16f,PlacementBlend()); }
    float BoltStabilizeWeight() const { return IsM24() && (bRequested || Blend > UE_SMALL_NUMBER) ? PlacementBlend() : 0.f; }
    // Keeps bipod deployed while reloading as long as the player holds aim; releasing aim dismounts cleanly.
    bool KeepsMountDuringReload() const;
    float MountedReloadWeight() const;
    float MountedReloadFramingWeight() const;
    bool IsMountedReloading() const { return MountedReloadWeight() > UE_SMALL_NUMBER; }
    FWeaponHandling ApplyStability(const FWeaponHandling& Base) const;
    bool BlocksFire() const;
    bool IsHandDeploying() const { return HasHandDeployment() && BlocksFire(); }
    float AimPresentationWeight() const;
    void ApplyHandPose(UFPSGunplayAnimInstance& Animation) const;
    bool DeferReload();
    // 架枪锁定：部署请求或解除过渡期间移动/跳跃/冲刺/滑铲输入被忽略（非解除）。
    bool BlocksMovement() const { return bRequested || Blend>UE_SMALL_NUMBER; }

    // Called in character order: before camera, before firing, then after pose.
    void Advance(float DeltaSeconds);
    void RestoreCameraOffset();
    void ApplyPresentation(bool bAfterPose=false);
    virtual void TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* Tick) override;
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
public:
    // Extra vertical travel to lower onto a ledge, or rise from a crouch.
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Placement", meta=(ClampMin="1")) float MaximumHeightSnap=60.f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Placement", meta=(ClampMin="0")) float StanceAdjustment=65.f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Placement", meta=(ClampMin="0")) float ForwardSearch=20.f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Placement", meta=(ClampMin="0",ClampMax="45")) float MaximumSlopeDegrees=24.f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Placement", meta=(ClampMin="1")) float MaximumCameraReach=60.f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Placement") TEnumAsByte<ECollisionChannel> SupportChannel=ECC_Visibility;
    // 2026-09-23 用户要求：架枪视域窗翻倍为偏航±30°、俯仰±12°；镜头仍不允许移出。
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Aim", meta=(ClampMin="1",ClampMax="45")) float YawLimitDegrees=30.f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Aim", meta=(ClampMin="1",ClampMax="20")) float PitchLimitDegrees=12.f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Handling", meta=(ClampMin="0.1",ClampMax="1")) float MountedRecoilScale=.34f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Handling", meta=(ClampMin="1")) float MountedStabilityMultiplier=1.66f;
    UPROPERTY(EditAnywhere, Category="Weapon|Bipod|Handling", meta=(ClampMin="0.1",ClampMax="1")) float MountedSpreadScale=.55f;
private:
    friend struct FM24BipodValidation;
    friend class AWeaponEquipWireController;
    struct FSupport
    {
        FVector Feet[2]={FVector::ZeroVector,FVector::ZeroVector};
        FVector Anchor=FVector::ZeroVector;
        float MountYaw=0.f;
        TWeakObjectPtr<UPrimitiveComponent> Components[2];
        FTransform Transforms[2];
    };
    bool Eligible(bool bContinuing = false) const;
    UPKMBipodComponent* EquippedBipod() const;
    // Coarse HUD hint only. ADS entry always performs FindSupport in full.
    bool HasSupportHint(UPKMBipodComponent& Part) const;
    bool FindSupport(UPKMBipodComponent& Part,FSupport& Out,bool bHintOnly=false) const;
    bool SupportStillValid(bool bProbeSurface) const;
    bool ClearPlacement(const FVector& Eye,const FVector& Delta,const FVector& Hinge,const FVector& Forward,
        bool bCheckWeapon=true) const;
    void ClampAim();
    // 架设两拍反馈：起手播 BeltLift，落位播 BeltSeat 并起枪身衰减抖。
    void FireDeployCue(bool bSeat);
    TWeakObjectPtr<AFPSGAMECharacter> Character;
    TWeakObjectPtr<UPKMBipodComponent> Bipod;
    FSupport Support;
    FVector AppliedCameraOffset=FVector::ZeroVector;
    FVector PawnAnchor=FVector::ZeroVector;
    FRotator InitialAim=FRotator::ZeroRotator;
    float EntryAimPitch=0.f;
    float EntryYawOffset=0.f;
    float Blend=0.f;
    float SettleClock=-1.f;
    bool bSeatFired=false;
    bool bLatchFired=false;
    double NextHintProbe=0.;
    double NextSupportProbe=0.;
    bool bRequested=false;
    bool bCandidate=false;
    float HandlingBlend() const;
    bool IsM24() const;
    bool HasHandDeployment() const;
    float TransitionDuration(bool bDeploy) const;
    float PlacementBlend() const;
    bool AuthorityEligible(bool bContinuing = false) const;
    FString EquippedDefinition() const;
    FString EquippedInstance() const;
    bool ResolveServerSupport(const FWeaponBipodNetState& Proposed,FSupport& Out) const;
    void AdvanceRemoteAuthority(float DeltaSeconds);
    void PublishRelease();
    UFUNCTION(Server,Reliable) void ServerDeploy(uint16 Sequence,const FString& WeaponInstance,FVector_NetQuantize100 FeetA,
        FVector_NetQuantize100 FeetB,FVector_NetQuantize100 Anchor,FRotator Aim);
    UFUNCTION(Server,Reliable) void ServerRelease(uint16 Sequence);
    UFUNCTION(Client,Reliable) void ClientDeploymentResult(const FWeaponBipodNetState& State);
    UFUNCTION() void OnRep_Deployment();
    void ApplyOwnerDeployment(const FWeaponBipodNetState& State);
    UPROPERTY(ReplicatedUsing=OnRep_Deployment) FWeaponBipodNetState NetDeployment;
    // RPCs and property updates can interleave; never use an older property
    // snapshot to revoke the owner's newer confirmed generation.
    FWeaponBipodNetState ConfirmedDeployment;
    uint16 LocalSequence=0;
    bool bApplyingNet=false;
    double LastDeployRequest=-1.;
    FString MountedDefinition;
    // Consume queued actions on actual fold completion, including stalled bolt cycles.
    FString PendingReloadWeapon;
    bool bPendingReaim=false;
};
