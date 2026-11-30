#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "FPSBackpackHangingMotion.h"
#include "FPSBackpackMotionComponent.generated.h"

class USkeletalMeshComponent;
class UStaticMeshComponent;
class FJsonObject;

/** Cosmetic inertial pack motion. The sewn harness is pinned by an authored vertex mask. */
UCLASS()
class FPSGAME_API UFPSBackpackMotionComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSBackpackMotionComponent();
    void Clear();
    void Configure(USkeletalMeshComponent* InBody,USkeletalMeshComponent* InPack,const TSharedPtr<FJsonObject>& Settings,FName Shirt=NAME_None);
    void AttachRigidBody(UStaticMeshComponent* InRigid,const FTransform& ReferencePose);
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;
private:
    friend int32 RunBackpackMotionDiagnostic(const FString& Params);
    friend int32 RunBackpackLifecycleDiagnostic(const FString& Params);
    friend int32 RunBackpackContactDiagnostic(const FString& Params);
    TWeakObjectPtr<USkeletalMeshComponent> Body,Pack;
    TWeakObjectPtr<UStaticMeshComponent> RigidBody;
    FTransform RigidReference=FTransform::Identity;
    int32 Spine=INDEX_NONE;
    FTransform InverseBind=FTransform::Identity;
    FVector Pivot=FVector(0,-15,134),BoundsMin=FVector(-25,-40,95),BoundsMax=FVector(25,-10,155);
    FVector LastPosition=FVector::ZeroVector,LastVelocity=FVector::ZeroVector,SmoothedCarrierVelocity=FVector::ZeroVector;
    FVector LastAnchor=FVector::ZeroVector,AnchorVelocity=FVector::ZeroVector,FrameAngularVelocity=FVector::ZeroVector;
    FQuat LastFrame=FQuat::Identity,LastMotionRot=FQuat::Identity;
    FVector LastMotionTrans=FVector::ZeroVector;
    FVector Angles=FVector::ZeroVector,AngularVelocity=FVector::ZeroVector;
    FVector Offset=FVector::ZeroVector,OffsetVelocity=FVector::ZeroVector;
    float Frequency=2.8f,Damping=.5f,MaxAngle=4.6f,MaxBounce=1.35f,ResponseScale=2.4f,MaxDisplacement=3.6f;
    float GravitySag=.55f,MaxSeparation=.75f,PadCompression=.28f;
    int32 SettledTicks=0;
    bool bInitialized=false,bSent=false,bRigidSent=false,bSleeping=false;
    float PreviousField[15]={},LastSent[30]={};
    FFPSHangingPack Hanging;
    void ConfigureHanging(const TSharedPtr<FJsonObject>& Settings,FName Shirt);
    void UpdateHanging(const FTransform& Frame,const FVector& CarrierVelocityIn,float Delta,float Gain,bool Reset,bool bLowDetail=false,bool bWokeFromSleep=false);
    void ResetMotion();
    void Push(const FTransform& Frame,const FQuat& Rotation,const FVector& Translation,bool bResetPrevious=false);
};
