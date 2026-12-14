#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "M4FrostArcaneComponent.generated.h"

class UColdSteelStatusModel;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class USkeletalMeshComponent;
class UStaticMesh;

USTRUCT()
struct FM4FrostMeshMIDSet
{
    GENERATED_BODY()
    TWeakObjectPtr<USkeletalMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Handguard;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Body;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Crystal;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Emissive;
    float LastSurge = -1.f;
};

struct FM4FrostFluidWisp
{
    FVector Position = FVector::ZeroVector;
    FVector Velocity = FVector::ZeroVector;
    FVector VentOrigin = FVector::ZeroVector;
    float Age = 0.f;
    float Lifetime = 1.f;
    float StartScale = 1.f;
    float EndScale = 1.f;
    float Roll = 0.f;
    float RollSpeed = 0.f;
    float PhaseAndFlip = 0.f;
    float PeakOpacity = 0.65f;
    bool bActive = false;
};

/** Client-only high-performance presentation driver for M4A1 Legendary "霜穹秘仪枪身系统" (Frost Arcane V4):
 *  - Single-draw-call UInstancedStaticMeshComponent (16 preallocated instances on tight 6-tri octagonal card
 *    SM_M4Frost_MistCard, -93.8% draw calls, -93.8% MIDs, -28% corner overdraw vs per-wisp StaticMeshComponents).
 *  - Drives 64-frame Mantaflow 6-Way Lit + Optical Flow liquid-nitrogen vapor via PerInstanceCustomData[0..3]:
 *      [0]=Age01, [1]=Opacity, [2]=CoreGlow (bottom cryo-core blue scatter near vents -> cold-white vapor), [3]=Phase/Flip.
 *  - Physical dry-ice / liquid-nitrogen aerodynamics: brief pressurized vent escape -> gentle negative-buoyancy sink,
 *    turbulent curl drift, and real rifle-velocity inertia drag; auto-dimmed to 18% in ADS.
 *  - Adaptive 3P performance gating: 1P 16 wisps @ 60Hz; 3P <10m 8 wisps @ 30Hz; 10-20m 4 wisps @ 15Hz;
 *    >20m or off-screen auto-paused (0 CPU/GPU cost). Dedicated Server runs ZERO tick, ISM, MID, or asset loads. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UM4FrostArcaneComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UM4FrostArcaneComponent();

    void Configure(const UColdSteelStatusModel* InProfile);
    void NotifyShot();
    void NotifyWorldWeaponChanged();
    void HandleOwnerDeath();

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    void RefreshCachedWorldMeshes();
    void PushParametersToMesh(USkeletalMeshComponent* Mesh, FM4FrostMeshMIDSet& Cache, float Surge);
    void PrewarmCryoSmokeNiagara();
    void TickCryoSmokeNiagara(USkeletalMeshComponent* HostMesh, bool bVisible, bool bFirstPerson, float DistanceFade);
    void HideCryoSmokeNiagara();
    void PrewarmMistISM();
    void SpawnVentMistWisp(USkeletalMeshComponent* HostMesh, bool bFirstPerson, float Surge, int32 ActiveBudget);
    void TickVentMist(float DeltaTime, bool bVisible, bool bFirstPerson, float DistanceFade);
    void HideAllMist();

    // True = active reused Muzzle-Smoke V15 Niagara cryo vapor (extended linger + glacial tint + natural diffusion).
    // False = preserved 6-Way Mantaflow Fluid Mist ISM (kept hidden & saved on disk, never deleted!).
    bool bUseMuzzleSmokeCryoVFX = true;

    float FrostSurge = 0.f;
    float SurgeCooldown = 0.f;
    float MistSpawnAccum = 0.f;
    bool bWorldMeshesDirty = true;
    bool bLocalEquipped = false;
    bool bMistVisible = false;
    bool bCryoSmokeActive = false;
    bool bHasLastVentRoot = false;
    float NextWorldMeshScanTime = 0.f;
    float LastPublishedMistSurge = -1.f;
    FVector LastVentRootPos = FVector::ZeroVector;
    FVector SmoothedRifleVel = FVector::ZeroVector;

    UPROPERTY(Transient) FM4FrostMeshMIDSet FirstPersonMIDs;
    UPROPERTY(Transient) TArray<FM4FrostMeshMIDSet> ThirdPersonMIDs;
    TArray<TWeakObjectPtr<USkeletalMeshComponent>> CachedWorldMeshes;
    TWeakObjectPtr<class UFPSCombatHealthComponent> CachedHealth;
    TWeakObjectPtr<class UFPSPlayerBodyComponent> CachedBody;

    // Reused Muzzle-Smoke V15 Cryo Vent Emitters (2 lightweight prewarmed Niagara vents: front & mid handguard louvers)
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> CryoSmokeSystem;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> CryoSmokeVents;

    // Preserved 6-Way Fluid Mist ISM (hidden & saved when bUseMuzzleSmokeCryoVFX == true)
    TArray<FM4FrostFluidWisp> MistWisps;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> MistISM;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MistSharedMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MistCardMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> MistBaseMaterial;
};
