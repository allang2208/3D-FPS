#pragma once
#include "CoreMinimal.h"
#include "FPSViewClothJump.h"

class USkeletalMeshComponent;
class UMaterialInstanceDynamic;
class FFPSBlueMageCuff;
struct FFPSRobeCuffStyle;

/** Bounded forearm-orthogonal pendulum, gravity drape and contact-safe cuff inertia shared by outer fabric and lining. */
struct FFPSOutfitSecondaryMotion
{
    void Initialize(USkeletalMeshComponent* InSource,USkeletalMeshComponent* InShirt,bool bSoftRobe=false,
        int32 CuffVersion=0,const FFPSRobeCuffStyle* Cut=nullptr);
    void Tick(float DeltaSeconds);
private:
    struct FHand
    {
        int32 HandBone=INDEX_NONE;
        int32 ElbowBone=INDEX_NONE;
        int32 PalmBone=INDEX_NONE;
        FVector PreviousHandPos=FVector::ZeroVector;
        FVector PreviousAxis=FVector(1.0,0.0,0.0);
        FVector AnchorVelocity=FVector::ZeroVector;
        FVector Offset=FVector::ZeroVector;
        FVector Velocity=FVector::ZeroVector;
        FVector LastTotal=FVector::ZeroVector;
        FVector LastHandPos=FVector::ZeroVector;
        FVector LastAxis=FVector(1.0,0.0,0.0);
        float AxialLag=0.f;
        float AxialVelocity=0.f;
        bool bInitialized=false;
    };
    TWeakObjectPtr<USkeletalMeshComponent> Source,Shirt;
    TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> Materials;
    TSharedPtr<FFPSBlueMageCuff> BlueCuff;
    FHand Hands[2];
    FVector PreviousOwnerPos=FVector::ZeroVector;
    FTransform PreviousGarmentTransform=FTransform::Identity;
    FFPSViewClothJump Jump;
    FVector LastSent[12];
    float LastFold[12]={};
    FLinearColor LastWave[4]={FLinearColor::Transparent,FLinearColor::Transparent,
        FLinearColor::Transparent,FLinearColor::Transparent};
    bool bHasOwnerPos=false;
    bool bActive=false;
    bool bHaveParameters=false;
    bool bRobe=false;
    bool bDrapedSleeve=false;
    bool bBlueR3=false;
    void Push(const FVector (&Values)[12]);
    void Reset();
};
