#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "FPSPlayerBodyTypes.h"
#include "FPSBodyReactionState.h"
#include "FPSBodyRifleHold.h"
#include "FPSBodyGunAimTypes.h"
#include "FPSBodySinglePistolContact.h"
#include "FPSPlayerBodyAnimInstance.generated.h"

/** Independent third-person graph. Explicit samples never execute gameplay notifies. */
UCLASS(Transient)
class FPSGAME_API UFPSPlayerBodyAnimInstance : public UAnimInstance
{
    GENERATED_BODY()
public:
    UPROPERTY(Transient) TMap<FName, TObjectPtr<class UAnimSequence>> Clips;
    FFPSBodyState BodyState;
    FFPSBodyState UpperState;
    FFPSBodyState MotionState;
    FFPSBodyReactionState Reactions;
    FTransform LeftGripFromRight = FTransform::Identity;
    bool bHasLeftGrip = false;
    FTransform RightGripFromLeft = FTransform::Identity;
    bool bHasRightGrip = false;
    FFPSBodySinglePistolContact SinglePistolContact;
    FFPSBodyGunAimFrame GunAimFrames[2];
    TArray<FVector> PistolClearanceInHand[2];
    uint8 SeatedG18DrumHands=0;
    bool UsesNativeSinglePistolSource() const;
    FFPSBodyRifleHold RifleHold;
    float Clock = 0.f;
    float Speed = 0.f;
    float Direction = 0.f;
    float VerticalSpeed = 0.f;
    bool bFalling = false;
    float CrouchAlpha = 0.f;
    float UpperAlpha = 0.f;
    float MotionAlpha = 0.f;
    float AimAlpha = 0.f;
    float SprintAlpha = 0.f;
    float AirAlpha = 0.f;
    float AirTime = 0.f;
    float FallTime = 0.f;
    float LandTime = 1.f;
    float AirFallAlpha = 0.f;
    float AirLandAlpha = 0.f;
    float LandDuration = 0.46f;
    float PeakFallSpeed = 0.f;
    bool bPreviouslyFalling = false;
    bool bAirRunJump = false;
    bool bAirWalkedOffLedge = false;
    bool bLandingActive = false;
    FVector PoseScale = FVector::OneVector;
    virtual void NativeUpdateAnimation(float DeltaSeconds) override;
    // Game-thread equipment adapter; the proxy copies these before evaluation.
    TArray<FTransform> EquipmentFingers;
    uint8 EquipmentGripHands = 0;
    /** Bit 0 = right hand holds an attached world weapon, bit 1 = left hand holds one (excludes bare fists/empty support hands). */
    uint8 HeldWeaponHands = 0;
    bool bShieldEquipment = false;
    bool bHasShieldMount = false;
    FTransform ShieldMountInHandL = FTransform::Identity;
    int32 SpellbookEquipmentIndex = INDEX_NONE;
    bool bBowPose = false;
    FTransform BowHands[2];
    FQuat StaffHandRotation=FQuat::Identity;
    TArray<FTransform> ActionFingers;
    FTransform ActionHands[2];
    uint8 ActionFingerMask=0,ActionWristMask=0;
    bool bCoupledActionWrists=false;
    FVector ConsumeMouthInHead=FVector::ZeroVector;
    FVector ConsumePropContact=FVector::ZeroVector;
    TSharedPtr<const struct FPotionUseMotion> CookedFoodTrajectory;
    bool bHasConsumeProp=false;
    FName FurnitureClip;
    float FurnitureSeconds=0.f,FurnitureWeight=0.f,FurnitureFootDrop=0.f;
    bool bFurnitureMirrored=false,bFurnitureRaisedCover=false;
protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};
