#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FireballTypes.h"
#include "FPSFireballProjectile.generated.h"
class APawn;
class UFPSFireballComponent;
class UColdSteelStatusModel;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USphereComponent;
class USoundBase;
class UMaterialInterface;
class UStaticMeshComponent;
class UStaticMesh;
class UMaterialInstanceDynamic;

UCLASS()
class FPSGAME_API AFPSFireballProjectile : public AActor
{
    GENERATED_BODY()
    friend class UFPSFireballComponent;
public:
    AFPSFireballProjectile();
    /** An equipment-triggered blast starts at impact, independently of the player's prepared spell. */
    void DetonateAtRest(APawn* Caster, const FFireballCast& Snapshot);
    void Prepare(UFPSFireballComponent* Ability,APawn* Caster,const FFireballCast& Snapshot,UNiagaraSystem* CoreFX,UNiagaraSystem* TrailFX,UNiagaraSystem* ImpactFX,UMaterialInterface* WaveMaterial,USoundBase* HitSound);
    /** Autonomous NPC cast (e.g., Village Elf Archmage): no player UFPSFireballComponent required; self-loads presentation assets on clients. */
    void PrepareAutonomous(APawn* Caster,const FFireballCast& Snapshot,const FVector& SpawnLocation,UNiagaraSystem* CoreFX,UNiagaraSystem* TrailFX,UNiagaraSystem* ImpactFX,UMaterialInterface* WaveMaterial,USoundBase* HitSound);
    void SetMoltenAssets(UNiagaraSystem* UpgradeFX,UNiagaraSystem* MoltenFX,USoundBase* UpgradeSound);
    void Launch();
    /** 联机服务端入口：按客户端上报的瞄准点直接发射（等价锁定预览后 Launch）。 */
    void LaunchAt(const FVector& AimPoint, const APawn* LeadTarget = nullptr);
    bool IsFlying() const { return bFlying; }
    bool IsMoltenOvercharged() const { return bMoltenOvercharged!=0; }
    const FFireballCast& Snapshot() const {return Cast;}
    /** Hold-to-preview: red segment from the hovering orb to its predicted contact. */
    void SetAimPreviewActive(bool bActive);
    /** Key release commits the aim target; the orb follows until gesture contact. */
    void CommitAimPreview();
    FVector CommittedAimPoint(APawn* FallbackPawn);
    bool IsAimPreviewActive() const {return bAimPreview;}
    static FVector HoverPosition(APawn* Caster);
    virtual void Tick(float Delta) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
protected:
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    UFUNCTION() void OnRep_Finished();
    UFUNCTION() void OnRep_MoltenOvercharged();
    UFUNCTION() void OnRep_Aftershock();
private:
    void LaunchFromHover(const APawn* LeadTarget);
    UPROPERTY(VisibleAnywhere) TObjectPtr<USphereComponent> Body;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UNiagaraComponent> Core;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UNiagaraComponent> Trail;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UNiagaraComponent> MoltenCoreFX;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UPointLightComponent> Light;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> Explosion;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> Wave;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSound;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> MoltenUpgradeAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> MoltenCoreAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> MoltenSound;
    TWeakObjectPtr<UFPSFireballComponent> Source;
    /** 联机：射手随 actor 复制；远端副本据此懒解析 Source 组件与施法者归属。 */
    UPROPERTY(Replicated) TObjectPtr<APawn> Shooter;
    FFireballCast Cast;
    /** 联机：FFireballCast 非 USTRUCT，客户副本只需表现/弹道相关的这几个字段。 */
    UPROPERTY(Replicated) float NetHoverDuration=30.f;
    UPROPERTY(Replicated) float NetSpeed=1600.f;
    UPROPERTY(Replicated) float NetDropDelay=0.f;
    UPROPERTY(Replicated) float NetGravity=400.f;
    UPROPERTY(Replicated) float NetRange=1800.f;
    UPROPERTY(Replicated) float NetRadius=200.f;
    UPROPERTY(Replicated) float NetAftershockDelay=.6f;
    UPROPERTY(Replicated) float NetAftershockDamage=0.f;
    UPROPERTY(Replicated) uint8 bNetMoltenCoreEnabled=0;
    UPROPERTY(Replicated) float NetMoltenChargeSeconds=3.f;
    /** 爆炸事件复制：位置/法线先于标志位落定，远端 OnRep 直接播同款表现。 */
    UPROPERTY(Replicated) FVector_NetQuantize NetExplodePoint=FVector::ZeroVector;
    UPROPERTY(Replicated) FVector_NetQuantize NetExplodeNormal=FVector::UpVector;
    UPROPERTY(Replicated) uint8 bNetSurfaceHit=0;
    UPROPERTY(Replicated) uint8 bNetAutonomous=0;
    UPROPERTY(Replicated) bool bImpactOnly=false;
    FVector Velocity=FVector::ZeroVector;
    /** Ballistic launch state: the flight and the preview share this integration exactly. */
    FVector LaunchPosition=FVector::ZeroVector,LaunchVelocity=FVector::ZeroVector;
    TArray<FVector> PreviewPoints;
    UPROPERTY(Transient) FVector PreviewAimPoint=FVector::ZeroVector;
    bool bWaterContact=false;
    float Age=0,Distance=0,FlightAge=0,ImpactAge=0,ImpactLightPeak=0;
    float MoltenUpgradeAge=-1.f,AftershockLightAge=-1.f,AftershockLightPeak=0.f;
    /** 联机：飞行/爆散相位随 actor 复制，远端副本据此演同一条表现链。 */
    UPROPERTY(Replicated) bool bFlying=false;
    UPROPERTY(ReplicatedUsing=OnRep_Finished) bool bFinished=false;
    UPROPERTY(ReplicatedUsing=OnRep_MoltenOvercharged) uint8 bMoltenOvercharged=0;
    UPROPERTY(ReplicatedUsing=OnRep_Aftershock) uint8 bNetAftershockFired=0;
    bool bAimPreview=false;
    bool bPreviewLaunchLocked=false;
    UPROPERTY(Transient) TObjectPtr<class ULineBatchComponent> AimPreviewLines;
    /** 爆炸表现是否已在本地播过（服务端 Explode 与远端 OnRep 共用一条表现路径）。 */
    uint8 bExplosionPresented=0;
    uint8 bMoltenPresented=0;
    uint8 bAftershockPresented=0;
    void UpdateHover();
    void UpdateFlightFX(const FVector& PreviousPosition);
    void UpdateOrbVisuals(float Delta,float Grow);
    void TickFinished(float Delta);
    void RefreshAimPreview();
    void Explode(const FHitResult* Hit);
    UColdSteelStatusModel* ImpactModel() const;
    /** 爆炸表现：FX/声音/草压/冲击环——服务端与远端副本共用，不含结算。 */
    void PresentExplosion(const FVector& Contact,const FVector& Normal,bool bSurfaceHit);
    void PresentMoltenUpgrade();
    void PresentAftershock();
    void SpawnImpactEffects(const FVector& Contact,const FVector& Normal,bool bSurfaceHit,bool bAftershock);
    /** 客户副本的施法者侧字段回填（NetXxx→Cast），并懒绑 Source/Active。 */
    void ResolveNetState();
    /** 远端副本不跑 Prepare：FX 资产经 Source 组件侧装载好后回填。 */
    void SetPresentationAssets(UNiagaraSystem* CoreFX,UNiagaraSystem* TrailFX,UNiagaraSystem* ImpactFX,UMaterialInterface* WaveMaterial,USoundBase* HitSound);
    uint8 bAssetsAttached=0;
    FVector ClientPrevPos=FVector::ZeroVector;
};

/** Short, world-depth-tested shockwave. Its visual lifetime is independent of damage. */
UCLASS()
class FPSGAME_API AFireballShockwave : public AActor
{
    GENERATED_BODY()
public:
    AFireballShockwave();
    void Setup(UMaterialInterface* Material,float Radius,bool bSurfaceHit);
    virtual void Tick(float Delta) override;
private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Dynamic;
    UPROPERTY() TObjectPtr<UStaticMesh> AirShell;
    float Age=0,MaxRadius=100;
};

/** Replicated lightweight flare for Fireball's Wildfire (烈焰蔓延) death-spread splash. */
UCLASS()
class FPSGAME_API AFireballWildfireBurst : public AActor
{
    GENERATED_BODY()
public:
    AFireballWildfireBurst();
    void Setup(float RadiusCM);
    virtual void BeginPlay() override;
    virtual void Tick(float Delta) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
protected:
    UFUNCTION() void OnRep_Radius();
private:
    void Present();
    UPROPERTY(VisibleAnywhere) TObjectPtr<UPointLightComponent> Light;
    UPROPERTY(ReplicatedUsing=OnRep_Radius) float NetRadius=0.f;
    uint8 bPresented=0;
    float Age=0.f,LightPeak=0.f;
};
