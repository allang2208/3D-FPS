#pragma once
#include "CoreMinimal.h"
#include "FPSViewClothJump.h"

class UMaterialInstanceDynamic;
struct FFPSRobeHemEnvelope;

/** Local visual response sampled after the robe's existing Chaos writeback. */
struct FFPSOwnerRobeDrape
{
    static bool Select(FString& Key,bool bOwnerBody,FName ShirtId,const TSet<FString>& Failed);
    static const FSoftObjectPath& MaterialPath();
    static void Attach(FFPSRobeHemEnvelope& Hem);
    void Update(const FFPSRobeHemEnvelope& Hem,float DeltaSeconds);
private:
    TWeakObjectPtr<UMaterialInstanceDynamic> Material;
    int32 Pelvis=INDEX_NONE,Left=INDEX_NONE,Right=INDEX_NONE;
    FVector PreviousLocation=FVector::ZeroVector;
    FVector PreviousVelocity=FVector::ZeroVector;
    FVector PreviousHeading=FVector::ForwardVector;
    FVector3f Load=FVector3f::ZeroVector;
    FVector3f Speed=FVector3f::ZeroVector;
    FVector3f Motion=FVector3f::ZeroVector;
    FFPSViewClothJump Jump;
    FVector StepVelocity=FVector::ZeroVector;
    FVector3f PreviousPose=FVector3f::ZeroVector,PreviousImpact=FVector3f::ZeroVector;
    FVector3f PriorMotion=FVector3f::ZeroVector,PriorLoad=FVector3f::ZeroVector;
    float Remaining=0.f;
    float Blend=0.f;
    bool bActive=false;
    bool bSmooth=false;
    FLinearColor Last[6]={};
    void Commit(const FLinearColor& Pose,const FLinearColor& Response,const FLinearColor& Heading,bool bReset);
};
