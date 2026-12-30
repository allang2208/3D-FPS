#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AKMFireLanceRotorComponent.generated.h"

class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class UStaticMeshComponent;

USTRUCT()
struct FAKMFireLanceRotorRig
{
    GENERATED_BODY()

    TWeakObjectPtr<UStaticMeshComponent> Exterior;
    TWeakObjectPtr<UStaticMeshComponent> Rotor;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> MachCone;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> RefractSheath;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> LanceTipNiagara;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> GunRimLight;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> RotorMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BodyMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MachMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> RefractMID;
    bool bOwnsRotorComponent = false;
    float LastCoreHeat = -1.f;
    float LastMachAlpha = -1.f;
    float LastMachOverload = -1.f;
    float LastMachAdsDim = -1.f;
    float LastSwirlPhase = -1.f;
    float LastSurge01 = -1.f;
    float LastTipIntensity = -1.f;
    float LastTipOverload = -1.f;
    float LastRimLightIntensity = -1.f;

    void DestroyOwnedRotor();
};

/** Client-only high-speed coaxial turbine rotor + incandescent crimson overdrive driver
 *  for AKM Legendary Body "火长矛枪身系统" (iron_sturgeon_red_ridge, V4 Ember Railgun):
 *
 *  - Continuous coaxial idle spin (~320 deg/s around barrel Y axis) + breathing crimson core glow.
 *  - On every local 1P or remote 3P shot (`NotifyShot()`): electromagnetic spin surges up to
 *    2160 deg/s (6 rev/s) while `CoreHeat` drives blazing scarlet-crimson overdrive across the
 *    independent rotor core & railgun barrel heat slits, spooling down smoothly over ~1.35 s.
 *  - Supports 1P viewmodel, 3P world weapon (distance/occlusion gated, 3000 cm cull), and
 *    Gunsmith 3D workbench live preview (`AdvancePreviewSpin`).
 *  - Dedicated Server Safe: ZERO tick, ZERO MIDs, ZERO cosmetic components, ZERO net bandwidth. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UAKMFireLanceRotorComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UAKMFireLanceRotorComponent();

    void Configure(const UColdSteelStatusModel* InProfile, bool bWeaponSwitched = false);
    void NotifyShot();
    void NotifyWorldWeaponChanged();
    void HandleOwnerDeath();

    /** Advance smooth crimson rotor spin inside the Gunsmith / Artisan Refit 3D workbench preview. */
    void AdvancePreviewSpin(float DeltaTime);

    /** Fast check for whether this actor currently carries a Fire Lance exterior on 1P or 3P meshes. */
    static bool HasFireLanceOnActor(const AActor* Actor);

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    bool ShouldRunPresentation() const;
    void RefreshWorldRigs();
    void EnsureRigMIDs(FAKMFireLanceRotorRig& Rig);
    void PushRigPresentation(FAKMFireLanceRotorRig& Rig, float AngleDeg, float CoreHeat, float MachAlpha, float Overload01, float AdsDim, float SwirlPhaseVal, float SwirlDeg, float Surge01Val, bool bSyncVisibilityFromExterior);
    void DestroyWorldRigs();

    float SpinAngleDeg = 0.f;
    float SwirlAngleDeg = 0.f;
    float SwirlPhase = 0.f;
    float SmoothedSpinRate = 320.f;
    float SmoothedHeat = 0.25f;
    float SmoothedMachAlpha = 0.f;
    float SmoothedOverload01 = 0.f;
    float SmoothedSurge01 = 0.f;
    float OverdriveAlpha = 0.f;
    float OverdriveHold = 0.f;
    float PulseClock = 0.f;
    float NextWorldScanTime = 0.f;
    bool bLocalEquipped = false;
    bool bWorldDirty = true;

    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MachConeAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> MachConeMatAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> RefractSheathAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> RefractSheathMatAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> LanceTipNiagaraAsset;
    bool bMachAssetsLoaded = false;

    UPROPERTY(Transient) FAKMFireLanceRotorRig FirstPersonRig;
    UPROPERTY(Transient) TArray<FAKMFireLanceRotorRig> WorldRigs;
    TWeakObjectPtr<class UFPSCombatHealthComponent> CachedHealth;
    TWeakObjectPtr<class UAKMFireLanceKineticComponent> CachedKinetic;
};
