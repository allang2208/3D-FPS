#pragma once
#include "CoreMinimal.h"

class USkeletalMeshComponent;
class UStaticMeshComponent;
class UAnimSequence;
class UFPSGunplayAnimInstance;

namespace ResonanceGrip
{
    FString MeshPath(const FString& Definition, const FString& Body);
    void Seat(UStaticMeshComponent* Grip, const FString& Definition, const USkeletalMeshComponent* Host);
}

struct FResonanceSupport
{
    bool Apply(USkeletalMeshComponent& Mesh, TArray<FTransform>& Pose, const FTransform& ToView,
        const UFPSGunplayAnimInstance& Animation, double VerticalTangent, bool bMail);
    void Reset();
private:
    enum EArm { Collar, Upper, UpperA, UpperB, Elbow, RollA, RollB, Aux, Hand, Count };
    int32 Arm[Count] = {}, Fingers[19] = {}, Parents[19] = {};
    int32 FrameBone = INDEX_NONE;
    FTransform Bind[Count];
    FVector PalmNeutral, BindPlane, RestUpper, RestFore;
    double A=0., B=0.;
    int32 Station=INDEX_NONE;
    bool bReady=false;
    TWeakObjectPtr<UStaticMeshComponent> Mounted;
    double Release=0., LastTime=-1.;
    FVector LastFreeLocation=FVector::ZeroVector;
    FQuat LastFreeOrientation=FQuat::Identity;
    FQuat LastFreeDigits[19];
    bool bHaveFree=false;
    bool Cache(USkeletalMeshComponent& Mesh, int32 Index);
    void Support(TArray<FTransform>& Pose, const FTransform& ToView, const FVector& Mid,
        double Tangent,bool bMail,double Weight) const;
};
