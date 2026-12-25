#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TemperateHillsRiver.h"
#include "TemperateForestWater.h"
#include "TimerManager.h"
#include "RiverPilotFXSubsystem.generated.h"

class ATemperateHillsWorld;
class AForestVillageRegion;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class UNiagaraComponent;
class UStaticMeshComponent;
class UAudioComponent;
class USoundBase;
class ULevel;
class UDirectionalLightComponent;
class UPostProcessComponent;
struct FStreamableHandle;
struct FWaterImpactFootprint;

struct FRegisteredWaterSurface
{
    TWeakObjectPtr<UStaticMeshComponent> Component;
    TWeakObjectPtr<UMaterialInstanceDynamic> Material;
    const FWaterImpactFootprint* Footprint=nullptr;
    float ImmersionDepthCm=0; // Local-space column cap; zero keeps the candidate's own volume.
    // The cloister font has a water slot inside a solid mesh. Instance outlines
    // are owned by the registration and released together on seed changes.
    TSharedPtr<FWaterImpactFootprint> OwnedShape;
};

struct FFluidWaterContact
{
    FVector Position=FVector::ZeroVector,Normal=FVector::UpVector;
    TWeakObjectPtr<UMaterialInstanceDynamic> Material;
    float Scale=1,Depth=0;
    bool Static=false;
};

/** Water presentation shared by the full river, fountain basins and dungeon puddles.
 * Legacy class/asset names remain for serialized references. No gameplay collision. */
UCLASS()
class FPSGAME_API URiverPilotFXSubsystem : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    void BindRiver(ATemperateHillsWorld* River,TemperateRiver::FPlanPtr Plan,
        UMaterialInterface* Material,UNiagaraSystem* Splash);
    void UnbindRiver(ATemperateHillsWorld* River);
    UMaterialInterface* GetRiverMaterial() const;
    void BindForestWater(ATemperateHillsWorld* River,TemperateForestWater::FPlanPtr Plan,UMaterialInterface* Material);
    UMaterialInterface* GetForestWaterMaterial() const;
    void BindForestRiverLake(ATemperateHillsWorld* River,AForestVillageRegion* Region,UMaterialInterface* Material,UNiagaraSystem* Splash);
    bool TryBulletCrossing(const FVector& Start,const FVector& End,float SpeedCM);
    /** Fallback photorealistic bullet water splash + audio for unregistered SingleLayerWater/tagged water meshes. */
    void EmitBulletSplashFallback(const FVector& Position,const FVector& Normal,const FVector& Incoming,float SpeedCM=35000.f);
    bool FindWaterCrossing(const FVector& Start,const FVector& End,FFluidWaterContact& Contact) const;
    bool SampleWater(const FVector& Feet,float MaxDepth,FFluidWaterContact& Contact) const;
    void CharacterWater(const FFluidWaterContact& Contact,const FVector& Velocity,float LandingSpeed,bool bPlayer);
    bool TryFireCrossing(const FVector& Start,const FVector& End,float Radius,bool bMeteor);
    void UpdateWake(AActor* Owner,const FFluidWaterContact& Contact,const FVector& Velocity,float Width);
    bool BodyWater(const FVector& Previous,const FVector& Position,const FVector& Velocity,const FVector& Extent,float Mass);
    bool IsSubmergedRiverbed(const FHitResult& Hit) const;
    void RegisterWaterSurface(UStaticMeshComponent* Component);
    void UnregisterWaterSurface(UStaticMeshComponent* Component);
    /** True when the component is an active water surface. RegisterWaterSurface returns
     *  void and silently refuses components with no impact footprint, so a caller that
     *  must know whether interaction is live needs to ask. */
    bool IsWaterSurfaceRegistered(const UStaticMeshComponent* Component) const;
    /** Reuse the registered MID: replacing it would disconnect hits and wakes. */
    UMaterialInstanceDynamic* GetWaterSurfaceMaterial(const UStaticMeshComponent* Component) const;
    /** Explicit authored-surface contact, through the same global slots and FX budget. */
    void SubmitSurfaceImpact(UStaticMeshComponent* Component, const FVector& Position, float Strength);
    virtual void OnWorldBeginPlay(UWorld& InWorld) override;
    virtual void Deinitialize() override;
protected:
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;
private:
    static constexpr int32 SplashSlots=16;
    static constexpr int32 SplashVoiceSlots=4;
    static constexpr int32 RippleSlots=8;
    struct FRecentWaterHit { FVector Position=FVector::ZeroVector; double Time=-10.; };
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WaterMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ForestWaterMID;
    TemperateForestWater::FPlanPtr ForestWaterPlan;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> SplashPool;
    UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> SplashVoices;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> SplashSounds;
    UPROPERTY() TSoftObjectPtr<USoundBase> SplashSoundTemplates[SplashVoiceSlots] = {
        TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/FreeFootsteps/S_splash1.S_splash1"))),
        TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/FreeFootsteps/S_splash2.S_splash2"))),
        TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/FreeFootsteps/S_splash1_deep.S_splash1_deep"))),
        TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/FreeFootsteps/S_splash2_deep.S_splash2_deep"))),
    };
    TSharedPtr<FStreamableHandle> SplashAudioLoad;
    double SplashVoiceUntil[SplashVoiceSlots]={};
    double LastSplashSoundTime=-10.;
    int32 LastSplashSoundVariant=-1;
    int32 SplashCursor=0;
    FRecentWaterHit RecentWaterHits[12];
    int32 RecentWaterCursor=0;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> SteamPool;
    UPROPERTY() TSoftObjectPtr<UNiagaraSystem> SteamTemplate=TSoftObjectPtr<UNiagaraSystem>(
        FSoftObjectPath(TEXT("/Game/Fluids/FluidInteractions20260924/NS_WaterImpactSteam.NS_WaterImpactSteam")));
    TSharedPtr<FStreamableHandle> SteamLoad;
    TWeakObjectPtr<ATemperateHillsWorld> OwnerRiver;
    TWeakObjectPtr<AForestVillageRegion> ForestRiverLakeRegion;
    TemperateRiver::FPlanPtr RiverPlan;
    UPROPERTY() TSoftObjectPtr<UNiagaraSystem> ImpactTemplate = TSoftObjectPtr<UNiagaraSystem>(
        FSoftObjectPath(TEXT("/Game/Fluids/RiverPilot20260923/NS_RiverBulletSplash.NS_RiverBulletSplash")));
    TSharedPtr<FStreamableHandle> SplashLoad;
    TArray<FRegisteredWaterSurface> StaticSurfaces;
    TWeakObjectPtr<UMaterialInstanceDynamic> RippleOwners[RippleSlots];
    FDelegateHandle LevelAddedHandle;
    struct FWakeSlot { TWeakObjectPtr<AActor> Owner; TWeakObjectPtr<UMaterialInstanceDynamic> Material; double Time=-100; };
    FWakeSlot Wakes[4];
    void RegisterLevelWater(ULevel* Level,UWorld* World);
    void UnregisterLevelWater(ULevel* Level,UWorld* World);
    void PrepareSplashPool(UNiagaraSystem* Splash);
    void PrepareSplashAudio();
    void PlayBulletWaterSound(const FVector& Position,float Strength,float Scale,double Now);
    void PrepareSteamPool();
    void EmitWater(const FFluidWaterContact& Contact,float Strength,const FVector& Flow,bool bImportant,float Spread=1.f,bool bBallistic=false);
    bool FindStaticCrossing(const FVector& Start,const FVector& End,FVector& Position,
        FVector& Normal,UMaterialInstanceDynamic*& Material,float& Scale) const;
    double LastBudgetTime=0;
    float Tokens=6;
    int32 RippleCursor=0;

    // One transient contact patch per world, allocated only for an active sample.
    TSharedPtr<struct FCWContactPatch> LocalPatch;
    double LastWakeImpulse=-1.;
    TWeakObjectPtr<class UMaterialParameterCollection> WaterClimate;
    FLinearColor LastClimate=FLinearColor(-1.f,0.f,0.f,0.f);
    int32 CoverCursor=0;
    void SyncWaterWeather(const FVector& Eye, double Now);
    void ExcitePatch(const FFluidWaterContact& Contact,float Strength,float Radius);
    void StepPatch(const FVector& Eye,float DeltaSeconds);
    void BeginNativeOptics();
    void EndNativeOptics();
    void RegisterNativeWaterLight(AActor* Actor);
    void PrepareNativeUnderwater();
    void UpdateNativeOptics();
    bool FindNativeImmersion(const FVector& View, FFluidWaterContact& Contact) const;
    FTimerHandle NativeOpticsTimer;
    FDelegateHandle NativeLightSpawnHandle;
    TArray<TWeakObjectPtr<UDirectionalLightComponent>> NativeLights;
    TSharedPtr<FStreamableHandle> NativeUnderwaterLoad;
    double LastNativeUpdate=0,NextNativeLightUpdate=0;
    float NativeDaylight=0;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> NativeUnderwaterMID;
    UPROPERTY(Transient) TObjectPtr<UPostProcessComponent> NativeUnderwaterVolume;
    UPROPERTY() TSoftObjectPtr<UMaterialInterface> NativeUnderwaterTemplate=TSoftObjectPtr<UMaterialInterface>(
        FSoftObjectPath(TEXT("/Game/Clearwater/MI_ClearwaterUnderwater.MI_ClearwaterUnderwater")));
};
