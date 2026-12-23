#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "LoadbearerStoneBody.generated.h"

class ALoadbearerLord;
class UPhysicsConstraintComponent;
class USphereComponent;
class UPrimitiveComponent;

// A single, continuous Chaos body from detachment until despawn. The hand
// is a kinematic boundary, never a desired position/rotation for the stone.
UCLASS(Transient)
class ULoadbearerStoneBody final : public UActorComponent
{
    GENERATED_BODY()
public:
    ULoadbearerStoneBody();
    void FollowGrip(const FTransform& MountPose,const FVector& Grip);
    static FVector Bridle(const FTransform& Load,const FVector& End);
    FVector ChainPoint(int32 I) const { return Chain[I]; }
    void Receive();
    double PresentationTime(double ServerNow) const;
    void QueueContact(const FVector& Point,const FVector& Direction,bool bTrail,double Stamp);
    void LetGo();
    bool IsLive() const {return bFree;}
    virtual void TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* Tick) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    UPROPERTY(Transient) TObjectPtr<USphereComponent> Handle;
    UPROPERTY(Transient) TArray<TObjectPtr<USphereComponent>> Nodes;
    UPROPERTY(Transient) TArray<TObjectPtr<UPhysicsConstraintComponent>> Cables;
    FVector Chain[3]{},ChainFrom[3]{},ChainTo[3]{};
    void Exert(ALoadbearerLord& Lord,const FVector& Grip,double Frame);
    void RaiseStone(ALoadbearerLord& Lord,const FVector& Grip,double Frame);
    uint16 DriveSerial=0;
    bool bCoasting=false;
    double LastDriveTime=-1.;
    FVector SmoothedForce=FVector::ZeroVector;
    UFUNCTION()
    void Contact(UPrimitiveComponent* HitComponent,AActor* OtherActor,UPrimitiveComponent* OtherComp,
                 FVector NormalImpulse,const FHitResult& Hit);
    void Release(ALoadbearerLord& Lord,const FTransform& MountPose,const FVector& Grip,double Now);
    void Publish(ALoadbearerLord& Lord,const FTransform& Current,double Now,bool bForce);
    void Interpolate(ALoadbearerLord& Lord,double Now);

    bool bFree=false,bDetached=false;
    double MountTime=-1.,LastStamp=-1.,BlendStart=0.,BlendPeriod=0.;
    FTransform Mounted=FTransform::Identity,LastPose=FTransform::Identity;
    FTransform From=FTransform::Identity,To=FTransform::Identity;
    double FromStamp=-1.,CueStamp=-1.;
    bool bCueTrail=false;
    FVector CuePoint=FVector::ZeroVector,CueDirection=FVector::ForwardVector;
    uint16 LastSerial=0;
    double LastFrame=0.;
    FVector ContactPoint=FVector::ZeroVector,ContactDir=FVector::ForwardVector;
    double NextStrike=0.,NextScrape=0.,PendingSpeed=0.;
    bool bPendingTrail=false;
    // First descending impact is independent of presentation cue throttling.
    FVector SlamPoint=FVector::ZeroVector;
    double SlamImpulse=0.;
    uint16 SlamSerial=0;
};
