#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/NetSerialization.h"
#include "AstralCrystalMarkComponent.generated.h"

class UStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class USoundBase;
class UColdSteelStatusModel;
struct FColdSteelSkillShot;
struct FStreamableHandle;

/** Replicated target-attached Crystal Dagger "星蚀·月晶纹" mark, shatter burst, refraction & reflux VFX. */
UCLASS(ClassGroup=(Combat))
class FPSGAME_API UAstralCrystalMarkComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAstralCrystalMarkComponent();

    static UAstralCrystalMarkComponent* GetOrAdd(AActor* Target);
    static float ToughnessMultiplier(const AActor* Victim);
    static bool IsDetonatingMeta(uint8 AttackMeta);

    /** Authoritative entry called after direct Astral Eclipse crystal dagger contact settles. */
    static void OnAstralHit(AActor* Victim,AActor* Shooter,UColdSteelStatusModel* ShooterModel,
        const FColdSteelSkillShot& Shot,const FHitResult& Hit,bool bCritical,const FVector& Direction);

    /** Non-recursive mark stack implant used by 6-stack Prism Refraction. Never triggers detonation. */
    void AddRefractedStacks(int32 Count);

    /** Authoritative cleanse / death / clear reset. */
    void Clear();

    uint8 StackCount() const;
    float Remaining() const;
    float GetLastDetonationDamage() const { return LastDetonationDamage; }

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;

protected:
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Function) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    UFUNCTION() void OnRep_State();
    double Clock() const;
    bool ShouldTickVisuals() const;
    void RequestVisuals();
    void EnsureVisuals();
    void SpawnBurstFX();
    void UpdatePersistentVisuals(float Left);
    void UpdateBurstFX(float Delta);
    void HidePersistentVisuals();
    void ClearBurstFX();

    bool IsDuplicateAttack(uint32 Serial,const FString& Instance) const;
    void RecordAttack(uint32 Serial,const FString& Instance);

    struct FSeenAttack { uint32 Serial=0; FString Instance; };
    TArray<FSeenAttack> SeenAttacks;
    double LastDetonationAt=-100.;
    float LastDetonationDamage=0.f;

    UPROPERTY(ReplicatedUsing=OnRep_State) uint8 Stacks=0;
    UPROPERTY(ReplicatedUsing=OnRep_State) double ExpiresAt=0.;
    UPROPERTY(Replicated) FVector_NetQuantize10 LocalAnchor=FVector::ZeroVector;
    UPROPERTY(ReplicatedUsing=OnRep_State) uint16 DetonationRevision=0;
    UPROPERTY(Replicated) double LastDetonationServerTime=-100.;
    UPROPERTY(Replicated) uint8 LastDetonationStacks=0;
    UPROPERTY(Replicated) TArray<FVector_NetQuantize10> LastRefractTargets;
    UPROPERTY(Replicated) TObjectPtr<AActor> LastDetonationAttacker;

    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ClusterVisual;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ClusterMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> CrescentRingVisual;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrescentRingMID;

    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BurstWaveVisual;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BurstWaveMID;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> BurstShards;
    TArray<FVector> BurstShardDirs;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> BurstBeams;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BurstBeamMID;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> RefluxWisps;
    TArray<FVector> RefluxWispStarts;

    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshClusterS;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshClusterM;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshCrownL;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshCrescentRing;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshShardNeedle;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshShockRing;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> MatCrystalMark;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> MatCrescentRing;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> MatShatterWave;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> MatPrismNeedle;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ShatterSound;

    TSharedPtr<FStreamableHandle> AssetLoad;
    FTimerHandle ExpireTimer;
    uint16 ShownDetonationRevision=0;
    uint8 VisualTier=0;
    float BurstAge=-1.f;
    bool bAssetsRequested=false,bAssetsReady=false;
};
