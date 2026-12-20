#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "FPSTraversalRules.h"
#include "FPSTraversalComponent.generated.h"

class ACharacter;
class USceneComponent;
class USkeletalMeshComponent;

USTRUCT(BlueprintType)
struct FPSGAME_API FFPSTraversalHandhold
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadOnly) FVector Position = FVector::ZeroVector;
    UPROPERTY(BlueprintReadOnly) FVector Normal = FVector::UpVector;
};

USTRUCT(BlueprintType)
struct FPSGAME_API FFPSTraversalTarget
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadOnly) EFPSTraversalAction Action = EFPSTraversalAction::None;
    UPROPERTY(BlueprintReadOnly) FFPSTraversalProbe Probe;
    UPROPERTY(BlueprintReadOnly) FVector FrontEdge = FVector::ZeroVector;
    UPROPERTY(BlueprintReadOnly) FVector WallNormal = FVector::ForwardVector;
    UPROPERTY(BlueprintReadOnly) FVector Destination = FVector::ZeroVector;
    UPROPERTY(BlueprintReadOnly) FVector RaisedStart = FVector::ZeroVector;
    UPROPERTY(BlueprintReadOnly) FVector RaisedEnd = FVector::ZeroVector;
    UPROPERTY(BlueprintReadOnly) FString Reason;
    UPROPERTY(BlueprintReadOnly) TObjectPtr<UPrimitiveComponent> Obstacle = nullptr;
    UPROPERTY() TArray<TObjectPtr<UPrimitiveComponent>> Supports;
    UPROPERTY(BlueprintReadOnly) TArray<FFPSTraversalHandhold> Handholds;
    // Traversal ends beyond the obstacle; CMC owns the fall and eventual landing.
    // A clear exit does not require ground within the animated landing range.
    UPROPERTY(BlueprintReadOnly) bool bReleaseIntoFall = false;
};

// Owned by the character. Queries on press and while an airborne jump request is held.
UCLASS(ClassGroup=(Movement), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSTraversalComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSTraversalComponent();
    UFUNCTION(BlueprintCallable, Category="FPS|Traversal")
    FFPSTraversalTarget FindTarget(bool bJumpPressed, bool bAvailable) const;
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="FPS|Traversal")
    FFPSTraversalTarget LastJumpTarget;
    void InspectJump(bool bAvailable);
    // Clients request a server-probed path; host/standalone commit it directly.
    bool TryStart(bool bAvailable, bool bLogRejection=true);
    void SetJumpHeld(bool bHeld);
    static bool IsStableSurface(const UPrimitiveComponent* Surface);
    void Advance(float DeltaSeconds);
    void UpdatePresentation(float DeltaSeconds);
    // World-anchored FPS hands are outside the camera's attachment tree.
    USkeletalMeshComponent* GetFirstPersonArms() const;
    void Cancel();
    UFUNCTION(BlueprintPure, Category="FPS|Traversal") bool IsTraversing() const { return bTraversing||bAwaitingTraversal||bAwaitingTraversalEnd; }
    bool IsExecutingTraversal() const {return bTraversing;}
    float GetProgressRate() const {return Duration>0.f?PlaybackRate/Duration:0.f;}
    UFUNCTION(BlueprintPure, Category="FPS|Traversal") bool IsCameraRecovering() const { return bReturningCamera; }
    bool IsWeaponRecovering() const { return bReturningWeapon; }
    float GetWeaponStowWeight() const { return (bTraversing || bReturningWeapon) ? WeaponStowWeight : 0.f; }
    float GetPresentationProgress() const { return Duration>0.f?FMath::Clamp(Elapsed/Duration,0.f,1.f):0.f; }
    float GetContactFraction() const { return Duration>0.f?Contact/Duration:0.f; }
    float GetReleaseFraction() const { return Duration>0.f?Release/Duration:1.f; }
    // Same support window used by UpdatePresentation; Release is the end of contact.
    float GetHandContactWeight() const
    {
        return bTraversing?FMath::SmoothStep(Contact-.12f,Contact,Elapsed)
            *(1.f-FMath::SmoothStep(Release-.12f,Release,Elapsed)):0.f;
    }
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="FPS|Traversal") bool bLastTraversalSucceeded=false;
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    friend class AVillageNetworkAudit;
    bool BeginTarget(const FFPSTraversalTarget& Target);
    UFUNCTION(Server,Reliable) void ServerRequestTraversal(uint32 Request);
    UFUNCTION(Server,Reliable) void ServerCancelTraversal(uint32 Request);
    UFUNCTION(Client,Reliable) void ClientBeginTraversal(uint32 Request,const FFPSTraversalTarget& Target,FVector Start,FVector Velocity,float StartedAt);
    UFUNCTION(Client,Reliable) void ClientEndTraversal(uint32 Request,bool Success,FVector Location,FVector Velocity,uint8 Mode);
    UFUNCTION(Server,Reliable) void ServerAcknowledgeTraversalEnd(uint32 Request);
    UFUNCTION(Client,Reliable) void ClientRejectTraversal(uint32 Request);
    float NetworkClock() const;
    void RestoreNetworkCorrections();
    uint32 NetworkRequest=0;
    // Server token bucket for reliable traversal requests. The client can send
    // the RPC every frame; probes are expensive and must be bounded.
    float NetworkRequestTokens=3.f;
    double NetworkRequestRefillAt=0.;
    float NetworkRetryAt=0.f;
    bool bAwaitingTraversal=false,bAwaitingTraversalEnd=false,bApplyingNetworkEnd=false;
    bool bNetworkCorrectionsHeld=false,bSavedIgnoreCorrections=false;
    float NetworkCorrectionReleaseAt=0.f;
    void InitializePresentation();
    void SetWeaponHiddenForTraversal(bool bHidden);
    void RunRuntimeAudit();
    void RunVillageAudit();
    void RunAirAudit();
    void RunBoundaryAudit();
    void TryAirCatch();
    void Finish(bool bSuccess);
    bool IsBlockingSupport(const UPrimitiveComponent* Surface) const;
    FVector SweepCamera(FVector From,FVector To) const;
    void UpdateCameraReturn(float DeltaSeconds);
    void ApplyWeaponStow();
    void UpdateWeaponReturn(float DeltaSeconds);
    UPROPERTY(Transient) TObjectPtr<class USkeletalMeshComponent> Arms;
    UPROPERTY(Transient) TObjectPtr<class UAnimSequence> VaultClip;
    UPROPERTY(Transient) TObjectPtr<class UAnimSequence> MantleClip;
    UPROPERTY(Transient) TObjectPtr<class UAnimSequence> ClimbClip;
    UPROPERTY(Transient) TObjectPtr<class UAnimSequence> ActiveClip;
    // Preserve existing hidden flags while traversal temporarily owns the hands.
    TMap<TWeakObjectPtr<USceneComponent>,bool> HiddenWeaponComponents;
    bool bTraversing = false;
    bool bJumpHeld = false;
    bool bJumpRequestConsumed = false;
    bool bSavedControllerYaw = true;
    bool bReturningCamera=false;
    bool bReturningWeapon=false;
    float WeaponStowWeight=0.f,WeaponRaiseElapsed=0.f,WeaponReturnWeight=1.f;
    float CameraReturnSpeed=0.f;
    FVector CameraReturnCapsule=FVector::ZeroVector;
    FVector LastCameraCapsule=FVector::ZeroVector;
    FQuat LastCameraRotation=FQuat::Identity;
    float Elapsed=0.f, Duration=0.f, ClipDuration=0.f, Contact=0.f, Release=0.f;
    float PlaybackRate=1.f;
    FVector EntryVelocity=FVector::ZeroVector;
    float EntryLiftTangent=0.f;
    FRotator EntryView;
    FVector StartLocation, StartCamera, LastCamera, StartFoot, EdgeCorrection;
    FVector CameraLocalOffset;
    FVector LastExitLocation=FVector::ZeroVector;
    FQuat Facing;
    FTransform ObstacleTransform;
    TArray<FTransform> SupportTransforms;
    bool bRuntimeAudit=false;
    int32 AuditCase=0,AuditStage=0,AuditFailures=0,AuditAmmo=0,AuditFrame=0;
    float AuditAt=0,AuditCaptureAt=-1;
    TArray<FTransform> AuditVillageStarts;
    FVector AirAuditPreviousCamera=FVector::ZeroVector;
    float AirAuditMaxCameraStep=0.f;
    FVector AuditPreviousCapsule=FVector::ZeroVector;
    float AuditMaxRecoverySpeed=0.f;
    bool bAirAuditStarted=false;
    UPROPERTY(Transient) TObjectPtr<AActor> AuditWall;
    UPROPERTY(Transient) TObjectPtr<AActor> AirAuditRoof;
    bool bDebugQueries = false;
};
