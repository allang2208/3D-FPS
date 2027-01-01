#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "../Skills/LightningTypes.h"
#include "FPSMeleeLightningComponent.generated.h"

class AFPSLightningArc;
class AController;
class APawn;
class UColdSteelStatusModel;
class UNiagaraSystem;
class UNiagaraComponent;
class USplineComponent;
class UKukriWeaponComponent;
struct FBladeSurfaceState;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInterface;
class UPointLightComponent;
class USceneComponent;
struct FStreamableHandle;

/** Item-owned melee proc; independent of the active lightning cast/cooldown. */
UCLASS(ClassGroup=(Weapons),meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSMeleeLightningComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSMeleeLightningComponent();
    void ConfigureLocalProfile(UColdSteelStatusModel* LocalProfile);
    static bool IsEnemy(AActor* Target,AActor* Owner);
    void QueueDischarge(const FHitResult& Hit,float RadiusCM,int32 MinimumLevel,const FLightningCast& RuneSource);
    void QueueRandomLightning(const FVector& Center,float RadiusCM,const FLightningCast& Spell,int32 Bolts);
    /** Refreshes local 1P/3P and remote multiplayer A762 EM-Rail barrel lightning anchor. */
    void NotifyWorldWeaponChanged();
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;
private:
    friend class UWarhammerNetworkAuditCommandlet;
    struct FChain
    {
        FLightningCast Spell;
        float Radius=500.f;
        bool bSkillChain=false;
        TSet<TWeakObjectPtr<AActor>> Visited;
    };
    struct FWave
    {
        TSharedPtr<FChain> Chain;
        TWeakObjectPtr<AActor> Origin;
        FVector Start=FVector::ZeroVector;
        int32 Depth=0;
        bool bRandomFirst=false;
        bool bOverload=false;
        double Due=0.;
    };
    UPROPERTY(EditDefaultsOnly,Category="Enchantment") TSoftObjectPtr<UNiagaraSystem> ChainAsset;
    UPROPERTY(EditDefaultsOnly,Category="Enchantment") TSoftObjectPtr<UNiagaraSystem> BladeAsset;
    UPROPERTY(Transient) TSoftObjectPtr<UNiagaraSystem> MeleeBladeAsset;
    UPROPERTY(EditDefaultsOnly,Category="Enchantment") TSoftObjectPtr<UStaticMesh> OrbitMeshAsset;
    UPROPERTY(EditDefaultsOnly,Category="Enchantment") TSoftObjectPtr<UMaterialInterface> OrbitMaterialAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ChainSystem;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> BladeSystem;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> MeleeBladeSystem;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> OrbitMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> OrbitMaterial;
    UPROPERTY(Transient) TObjectPtr<USceneComponent> BladeAnchor;
    TWeakObjectPtr<UStaticMesh> AnchoredBladeMesh;
    TSharedPtr<FBladeSurfaceState> SurfaceDischarge;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> BladeLight;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> BladeRings;
    UPROPERTY(Transient) TArray<TObjectPtr<USplineComponent>> OrbitPaths;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> OrbitBolts;
    TArray<int32> OrbitCycles;
    FLinearColor CachedBladeLightColor=FLinearColor(-1.f,-1.f,-1.f,1.f);
    float CachedBladeLightRadius=-1.f;
    float CachedBladeLightLength=-1.f;
    float CachedBladeLightLumens=-1.f;
    TWeakObjectPtr<class UFPSCombatHealthComponent> CachedHealth;
    TWeakObjectPtr<class URuneSwordComponent> CachedSword;
    TWeakObjectPtr<UKukriWeaponComponent> CachedKnife;
    TWeakObjectPtr<class UProductionToolComponent> CachedTool;
    TSharedPtr<FStreamableHandle> LoadHandle;
    TSharedPtr<FStreamableHandle> MeleeLoadHandle;
    TSharedPtr<FStreamableHandle> FragmentLoadHandle;
    double NextBladeLoadAttempt=0.;
    double NextFragmentLoadAttempt=0.;
    TWeakObjectPtr<UColdSteelStatusModel> Profile;
    FDelegateHandle ProfileChanged;
    TArray<FWave> Waves;
    TArray<TWeakObjectPtr<AFPSLightningArc>> WorldArcs;
    TArray<TWeakObjectPtr<AFPSLightningArc>> BladeArcs;
    FRandomStream CosmeticRandom;
    FString VisualItem;
    uint32 VisualDataHash=0;
    bool bBladeEnabled=false;
    bool bShortBlade=false;
    bool bEMRailBarrelEnabled=false;
    bool bBladeOwnerOnly=true;
    float BladeCountdown=0.f;
    float BladeAge=0.f;
    void EnsureVisualAssetsLoaded();
    void RequestBladeVisuals();
    UFUNCTION() void PossessionChanged(APawn* Pawn,AController* OldController,AController* NewController);
    void RefreshEquipment();
    void TickBlade(float Delta);
    void UpdateSpellOrbits(float Length);
    void UpdateFragments(float Length,float Radius,bool bOwnerOnly);
    void ClearFreeArcs();
    void ClearBlade();
    void ProcessWave(const FWave& Wave);
    void Gather(const FWave& Wave,TArray<AActor*>& Out) const;
    void ShowArc(const FVector& Start,const FVector& End,const FLightningCast& Spell,bool bOverload);
};
