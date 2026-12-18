#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "M4TacticalSprintComponent.generated.h"

class UAnimSequence;
class UFPSGunplayAnimInstance;

enum class EM4SprintGrip : uint8 { Base, Drum, Angled, Vertical, Canted, Prism };
enum class ERifleSprintWeapon : uint8 { None, M4, AKM, QBZ191, ASH12, M16, PKM, SVD, Super90, M870, M24, M249 };

// Presentation only: the character retains ownership of speed and fire timing.
UCLASS()
class FPSGAME_API UM4TacticalSprintComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UM4TacticalSprintComponent();
    void Configure(ERifleSprintWeapon Weapon);
    void Reset();
    void Advance(float DeltaSeconds, bool bWeaponReady, bool bSprintRequested,
        EM4SprintGrip Grip, float StridePhase, float GroundWeight, bool bWeaponActionExit = false);
    void PrepareMW19EntryFromLocomotion(UAnimSequence* PrevClip, float PrevTime, float PrevWeight);
    void Apply(UFPSGunplayAnimInstance& Animation) const;
    bool OwnsPose() const;
    float PoseProgress() const { return Progress; }
    bool IsSuperSprinting() const { return bMW19SuperSprint; }
    // Continuous stride-locked camera bob phase for MW19 dual-tier sprint (matches slower weighted cadence).
    float GetMW19CameraSprintPhase(float FallbackPhase) const;
    float GetMW19CameraSprintAmplitudeScale() const;

private:
    enum class EMW19SprintState : uint8
    {
        Inactive = 0,
        SprintIn,
        SprintLoop,
        SuperRaise,
        SuperLoop,
        SprintOut,
        SuperOut,
    };
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> SuperSprintClips;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19FromClip;
    UAnimSequence* Clip(int32 Kind) const;
    EM4SprintGrip CurrentGrip = EM4SprintGrip::Base;
    ERifleSprintWeapon CurrentWeapon = ERifleSprintWeapon::None;
    bool bEnabled = false;
    bool bEntering = false;
    bool bMW19DualTier = false;
    bool bMW19SuperSprint = false;
    EMW19SprintState MW19State = EMW19SprintState::Inactive;
    float Progress = 0.f;
    float Phase = 0.f;
    float StrideWeight = 0.f;
    float SustainedSprintSeconds = 0.f;
    float SuperBlend = 0.f;
    float MW19StateTime = 0.f;
    float MW19LoopTime = 0.f;
    float MW19SuperLoopTime = 0.f;
    float MW19FromTime = 0.f;
    float MW19CrossfadeAge = 0.f;
    float MW19CrossfadeDur = 0.f;
    float MW19ExitRate = 1.f;
    float MW19CamPhase = 0.f;
    bool bMW19CamPhaseValid = false;
};
