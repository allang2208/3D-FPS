#pragma once
#include "CoreMinimal.h"

class USkeletalMeshComponent;

/** One hanging leather case, solved after the wearer's pose. All distances in centimetres. */
struct FAfternoonCarry
{
    void Bind(USkeletalMeshComponent& Mesh);
    void Advance(USkeletalMeshComponent& Mesh,float Dt);
    // R15 leather frame in pelvis space. Snapshot only on the game thread.
    bool GetSupportFrame(FTransform& OutFrame) const;
    float Draw=0.f;
    float Gap=0.f;
    float Travel=0.f;
    float Angle=0.f;
    float Slack[2]={};
    FVector Shift=FVector::ZeroVector;
    FVector Lean=FVector::ZeroVector;
private:
    static constexpr int32 Count=6;
    int32 Joints[Count]={};
    FTransform InverseBind[Count];
    FTransform LastHip=FTransform::Identity;
    double Length[2]={};
    FVector LastMount[2]={}, LastSurface[3]={};
    FVector Centre=FVector::ZeroVector;
    FVector Linear=FVector::ZeroVector;
    FVector Angular=FVector::ZeroVector;
    FQuat Rotation=FQuat::Identity;
    uint64 LastFrame=0;
    bool bBound=false,bActive=false;
    float LastField[15]={};
};
