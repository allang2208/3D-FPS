#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "WeaponReloadCamera.h"
#include "WeaponActionCameraComponent.generated.h"

class UCameraComponent;

enum class EM4CameraAction : uint8
{
    None, Reload, ReloadEmpty, DrumReload, DrumReloadEmpty, EquipCharge,
    Ash12Reload, Ash12ReloadEmpty, PKMReload, PKMReloadEmpty, PKMEquip,
    LMG201ClothReload, LMG201ClothReloadEmpty, RSH12Reload, RSH12ReloadEmpty, RSH12SpeedCOD, RSH12SingleCOD, RSH12ForegripDraw,
    Super90Loader, Super90LoaderEmpty, Super90LoaderCycle,
    M249SideReload, M249SideReloadEmpty
};

// Local presentation driven by the weapon's source-animation clock.
// Owns the FPS camera's additive view offset; never changes the component or aim.
UCLASS(ClassGroup=(FPS), Config=Game, meta=(BlueprintSpawnableComponent))
class FPSGAME_API UWeaponActionCameraComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UWeaponActionCameraComponent();

    UPROPERTY(Config, EditAnywhere, Category="Weapon Camera", meta=(ClampMin="0.0", ClampMax="4.0"))
    float Strength = 2.8f;
    UPROPERTY(Config, EditAnywhere, Category="Weapon Camera", meta=(ClampMin="0.0", ClampMax="2.0"))
    float FollowStrength = 2.f;
    // The contact pulses (magazine out, insert, seat, bolt) are what read as
    // punch; they carry more weight than the smooth follow than before.
    UPROPERTY(Config, EditAnywhere, Category="Weapon Camera", meta=(ClampMin="0.0", ClampMax="4.0"))
    float ImpactStrength = 2.6f;

    // All reloads use semantic contacts and one gain, independently of equip.
    UPROPERTY(Config, EditAnywhere, Category="Weapon Camera|Reload", meta=(ClampMin="0.0", ClampMax="2.0"))
    float ReloadStrength = 1.f;

    UPROPERTY(Config, EditAnywhere, Category="Weapon Camera|Sprint", meta=(ClampMin="0.0", ClampMax="3.0"))
    float SprintStrength = 1.f;
    // Pitch, yaw, roll in degrees, before the character's camera motion scale.
    UPROPERTY(Config, EditAnywhere, Category="Weapon Camera|Sprint")
    FVector SprintAnglesDegrees = FVector(2.4f, .9f, 4.f);
    // Forward, right, up in centimetres.
    UPROPERTY(Config, EditAnywhere, Category="Weapon Camera|Sprint")
    FVector SprintTravelCM = FVector(.4f, 2.2f, 2.6f);

    void UpdateSprint(float DeltaSeconds, bool bEnabled, bool bRequested,
        float StridePhase, float MovementWeight);
    void ResetSprint();
    // Preserve the outgoing equip offset until the next camera composition.
    // Reload has its own return channel; neither channel may be cleared here.
    void BeginEquipTransition() { bEquipTransitionPending = true; }
    float EquipFieldOfView(float CurrentFOV, float TargetFOV, float DeltaSeconds);
    float SprintCameraWeight() const { return SprintBlend * FMath::Clamp(SprintStrength, 0.f, 1.f); }

    void Apply(UCameraComponent& Camera, EM4CameraAction Action, float SourceSeconds,
        float SourceDuration, TConstArrayView<float> ContactSeconds, float CameraMotionWeight,
        TConstArrayView<FWeaponReloadCameraTrack> ReloadTracks={},float DeltaSeconds=0.f);

private:
    static constexpr float EquipReturnSeconds = .14f;
    static constexpr float EquipFOVSeconds = .22f;
    float EquipFOVStart = 0.f, EquipFOVAge = EquipFOVSeconds;
    FVector EquipAngles = FVector::ZeroVector, EquipPosition = FVector::ZeroVector;
    FVector EquipReturnAngles = FVector::ZeroVector, EquipReturnPosition = FVector::ZeroVector;
    float EquipReturnAge = EquipReturnSeconds, PreviousEquipSource = 0.f;
    bool bEquipWasActive = false, bEquipTransitionPending = false;
    float SprintBlend = 0.f;
    float SprintPhase = 0.f;
    FVector ReloadAngles[2]={FVector::ZeroVector,FVector::ZeroVector};
    FVector ReloadPosition[2]={FVector::ZeroVector,FVector::ZeroVector};
    float ReloadReturnAge[2]={WeaponReloadCamera::CancelSeconds,WeaponReloadCamera::CancelSeconds};
    bool bReloadWasActive[2]={false,false};
};
