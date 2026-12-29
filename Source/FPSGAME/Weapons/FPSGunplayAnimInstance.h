#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "PistolTacticalSprint.h"
#include "PistolAirCarry.h"
#include "GunplayRecoilMotion.h"
#include "FPSGunplayAnimInstance.generated.h"

class UAnimSequence;
class UWeaponGripProfile;

enum class EBipodStabilizeMode : uint8
{
    None = 0,
    M24Bolt,
    M24Reload,
    M24ReloadEmpty,
    PKMReload,
    PKMReloadEmpty,
    M249BoxReload,
    M249BoxReloadEmpty,
    M249SideReload,
    M249SideReloadEmpty,
    LMG201MagReload,
    LMG201MagReloadEmpty,
    LMG201ClothReload,
    LMG201ClothReloadEmpty,
    SVDReload,
    SVDReloadEmpty,
    SVCHReload,
    SVCHReloadEmpty
};

// Local first-person presentation. Gameplay owns the clock; the graph only blends poses.
UCLASS(Transient)
class FPSGAME_API UFPSGunplayAnimInstance : public UAnimInstance
{
    GENERATED_BODY()
public:
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AimClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ActionClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> EmptySlapClip;
    float EmptySlapTime = 0.f;
    float EmptySlapWeight = 0.f;
    FQuat EmptySlapViewInverse = FQuat::Identity;
    // HK416 paired recoil pose only. Both nodes sample the same action clock.
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> HK416OtherShot;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SprintClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SprintLoopClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PistolTacticalLoaded;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PistolTacticalEmpty;
    FPistolTacticalSprint PistolTactical;
    FPistolAirCarry AirCarry;
    GunplayRecoil::FPlayer ShotMotion;
    void BindPistolTactical(const FString& Definition, bool bLeft);
    void ApplyPistolTactical(bool bEmpty);
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AdsTransClip;
    float SprintTime = 0.0f;
    float SprintAlpha = 0.0f;
    float SprintLoopTime = 0.0f;
    float SprintLoopAlpha = 0.0f;
    float AdsTransTime = 0.0f;
    float AdsTransAlpha = 0.0f;
    float BaseTime = 0.0f;
    float AimAlpha = 0.0f;
    float ActionTime = 0.0f;
    float ActionAlpha = 0.0f;
    bool bDesertEagleHandoffs = false;
    float ArmIdleHandoffAlpha = 0.0f;
    // Deployed bipod action stabilization (M24 firing bolt cycle + M24/PKM/LMG201/M249 mounted reloads).
    float M24BipodBoltStabilizeAlpha = 0.0f;
    float M24BipodBoltTime = 0.0f;
    uint8 BipodStabilizeMode = 0;
    float BipodHingeForwardCM = 45.0f;
    bool bRevolver = false;
    bool bDW715IndexedRecoil = false;
    int32 RevolverLiveRounds = 6;
    int32 RevolverCartridges = 6;
    bool bDualPistolAim=false;
    int32 DualPistolSide=0;
    float DualPistolAimAlpha=0.f;
    FVector DualPistolAimTargetWorld=FVector::ZeroVector;
    // Align the evaluated neutral left-hand pose; apply the same rigid delta
    // to the action pose so firing keeps its authored recoil and contacts.
    float LonePistolADSAlpha=0.f;
    float LonePistolEyeDistance=30.f;
    FName LonePistolSightBone;
    FTransform LonePistolOpticMount=FTransform::Identity;
    FVector LonePistolSightRear=FVector::ZeroVector;
    FVector LonePistolSightFront=FVector::ForwardVector;
    FVector LonePistolSightUp=FVector::UpVector;
    // 副手手枪单持：整段姿态绕相机竖直面反射成左手，组件保持正缩放，枪身贴图不翻面。
    bool bMirrorLeftHand=false;
    // 镜面法线在网格物体空间的方向（单位向量）；角色每帧按当前机位/开镜旋转换算。
    FVector LeftHandMirrorPlane=FVector::RightVector;
    // 骨架是否具备镜像条件（有 WPN_root）；否则由角色退回镜像场景节点。
    bool bLeftHandMirrorReady=false;
    // GripLayer56 (GripPoseLayer.h): per-channel grip layer and its reference pairs.
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> GripIdleBase;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> GripIdleFamily;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> GripAimBase;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> GripAimFamily;
    bool bGripIdle=false,bGripAim=false,bGripSprint=false,bGripAction=false,bGripActionAim=false;
    // Explicit ADS-fire origin flag for paired hip/ADS fire crossfades (decoupled from GripLayer aim-ref routing).
    bool bActionIsAimFire=false;
    // Compact authored corrections; one attachment family shared by all source channels.
    UPROPERTY(Transient) TObjectPtr<UWeaponGripProfile> GripProfile;
    // Action-specific registration can retain its contact while idle/ADS use another grip.
    UPROPERTY(Transient) TObjectPtr<UWeaponGripProfile> ActionGripProfile;
    // Native RSh-12 profile reference clip (Upgrade20260914/A_DW715_idle) so BasiliskFullR1 clips adapt cleanly onto RSh-12.
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> RSH12ReferenceIdle;
    // Procedural right-thumb rifle fire-selector flick (0 deg wrist/hand twist).
    float FireSelectorThumbWeight = 0.0f;
    FQuat FireSelectorThumbDelta[3] = { FQuat::Identity, FQuat::Identity, FQuat::Identity };
    // M24 Advanced Action with modular independent-grip stock (Skeleton/Carbon):
    // repositions right hand onto vertical UGR-2 pistol grip via zero-stretch 2-Bone IK.
    bool bM24ModularStock = false;
    UFUNCTION(BlueprintCallable, Category="Gunplay")
    void ConfigurePreviewPose(UAnimSequence* InIdle, UAnimSequence* InAction, float InActionTime, float InActionAlpha, bool bInM24ModularStock);
protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};
