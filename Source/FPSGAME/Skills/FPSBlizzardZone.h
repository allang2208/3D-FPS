#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BlizzardTypes.h"
#include "FPSBlizzardZone.generated.h"
class UNiagaraComponent;
class UDecalComponent;
class UDynamicMeshComponent;
class UMaterialInstanceDynamic;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;
class USoundBase;
class UParticleSystemComponent;
class UColdSteelStatusModel;
struct FStreamableHandle;

USTRUCT()
struct FBlizzardVisualLayer
{
    GENERATED_BODY()
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> Cloud;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> Snow;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> Mist;
    UPROPERTY(Transient) TObjectPtr<UDecalComponent> Frost;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FrostMaterial;
    bool bActive=false;
};

USTRUCT()
struct FBlizzardSpireNet
{
    GENERATED_BODY()
    UPROPERTY() int32 Sequence=0;
    UPROPERTY() FVector_NetQuantize ImpactPoint=FVector::ZeroVector;
    UPROPERTY() float StartZ=0.f;
    UPROPERTY() float ImpactAge=0.f;
};

USTRUCT()
struct FBlizzardHailBurstNet
{
    GENERATED_BODY()
    UPROPERTY() int32 Sequence=0;
    UPROPERTY() FVector_NetQuantize Point=FVector::ZeroVector;
};

UCLASS()
class FPSGAME_API AFPSBlizzardZone : public AActor
{
    GENERATED_BODY()
public:
    AFPSBlizzardZone();
    bool InitializeZone(APawn* Shooter,const FBlizzardCast& Spell,const FVector& Point,const FVector& Normal,const FVector& LongAxis,const TArray<TObjectPtr<UObject>>& Assets);
    void ActivateZone();
    void FinishForRemoval();
    /** 组件预热、技能预载与远端副本共用同一张清单。 */
    static constexpr int32 AssetCount=24;
    static const TCHAR* const* ZoneAssetPaths();
    static bool HasBasicAssets(const TArray<TObjectPtr<UObject>>& Assets);
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
protected:
    virtual void Tick(float Delta) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
private:
    UPROPERTY(Transient) TArray<FBlizzardVisualLayer> VisualLayers;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> FrostSurface;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FrostSurfaceMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> TyphoonEyeSigil;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> TyphoonEyeSigilMID;
    TArray<FVector> CloudRoomCells;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Hail;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Spikes;
    struct FChunk
    {
        FVector Position=FVector::ZeroVector,Velocity=FVector::ZeroVector;
        FVector ImpactPoint=FVector::ZeroVector,ImpactNormal=FVector::UpVector;
        float Age=0,Size=0,FloorZ=0,Roll=0,Spin=0;
        int32 Layer=0;
        bool bActive=false,bFragment=false;
    };
    FChunk Chunks[48];
    struct FSpireVisual
    {
        int32 Sequence=0;
        FVector ImpactPoint=FVector::ZeroVector;
        float StartZ=0.f,ImpactAge=0.f,Yaw=0.f;
        bool bImpacted=false,bActive=false;
        TObjectPtr<UStaticMeshComponent> CoreMesh;
        TObjectPtr<UStaticMeshComponent> ShellMesh;
        TObjectPtr<UDynamicMeshComponent> ShockRing;
        TObjectPtr<UMaterialInstanceDynamic> ShockRingMID;
    };
    TArray<FSpireVisual> ActiveSpires;
    struct FPendingSpireDamage
    {
        FVector ImpactPoint=FVector::ZeroVector;
        float ImpactAge=0.f;
    };
    TArray<FPendingSpireDamage> PendingSpireDamages;
    TWeakObjectPtr<APawn> Caster;
    TWeakObjectPtr<UColdSteelStatusModel> RewardModel;
    FBlizzardCast CastSnapshot;
    FBlizzardRewards Rewards;
    FVector Center=FVector::ZeroVector,SurfaceNormal=FVector::UpVector,AxisX=FVector::ForwardVector,AxisY=FVector::RightVector,Wind=FVector::ZeroVector;
    FRandomStream Random;
    float Age=0,NextDamage=0,NextSpireAt=.70f,CloudHeight=0,CloudThickness=0,NextCloudProbe=0,CosmeticClock=0,SpawnClock=0,Detail=1,NextLandingSound=0,LastSpirePulseAge=-10.f,LastSigilEyeZ=-1.f,LastSigilScale=-1.f;
    int32 RefluxTriggeredCount=0,SpireSequenceCounter=0,HailBurstSequenceCounter=0,LastRenderedHailBurstSeq=0;
    bool bActivated=false,bFinished=false,bRoomGridDirty=true,bHasIce=false;
    void DamageTick();
    void TryGrantReflux(int32 Count);
    void SpawnEyeSpireAuthority();
    void ProcessPendingSpireDamages();
    void SyncSpireVisuals(float Delta);
    void PlayHailBurstFX(const FVector& Point);
    void Finish();
    void UpdatePresentation(float Delta);
    void UpdateCloudClearance(bool bForce=false);
    void SpawnChunk();
    void ScatterFragments(const FVector& Point,const FVector& Normal,int32 Layer);
    void PlayIceShatter(const FVector& Point,const FVector& Normal,float SpikeSize);
    UPROPERTY(Transient) TArray<TObjectPtr<UParticleSystemComponent>> ShatterPool;
    float NextShatter=0,FragmentMeshLength=100;
    UPROPERTY(Transient) TObjectPtr<USoundBase> HitSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> LandingSound;
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> CachedAssets;
    void PlayLandingSound(const FVector& Point,bool bSnowball);
    UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> SpikeHearts;
    UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> SpikeShells;
    // ── 联机复制态：服务端权威结算伤害；远端副本只演风暴表现 ──
    UPROPERTY(Replicated) TObjectPtr<APawn> NetCaster;
    UPROPERTY(Replicated) FBlizzardCast NetCast;
    UPROPERTY(Replicated) FVector_NetQuantize NetCenter;
    UPROPERTY(Replicated) FVector_NetQuantizeNormal NetNormal;
    UPROPERTY(Replicated) FVector_NetQuantizeNormal NetAxis;
    UPROPERTY(Replicated) float NetCloudHeight=0;
    UPROPERTY(Replicated) float NetCloudThickness=0;
    UPROPERTY(ReplicatedUsing=OnRep_RoomCells) TArray<FVector> NetRoomCells;
    UFUNCTION() void OnRep_RoomCells(){bRoomGridDirty=true;}
    UPROPERTY(Replicated) TArray<FBlizzardSpireNet> NetSpireStrikes;
    UPROPERTY(Replicated) FBlizzardHailBurstNet NetHailBurst;
    UPROPERTY(Replicated) float NetSigilColorSeed=0.f;
    UPROPERTY(Replicated) double NetStartedAt=0;
    UPROPERTY(Replicated) bool bNetFinished=false;
    UPROPERTY(Replicated) bool bNetActivated=false;
    bool bNetInit=false;
    bool bNetAssetsRequested=false,bNetAssetsReady=false;
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> NetAssets;
    TSharedPtr<FStreamableHandle> NetAssetLoad;
    void NetInit();
};
