#pragma once

#include "CoreMinimal.h"
#include "TimerManager.h"
#include "Components/ActorComponent.h"
#include "WeaponTracerStyle.h"
#include "ViperImpact.h"
#include "FPSWeaponFXComponent.generated.h"

class UNiagaraSystem;
class UNiagaraComponent;
class UCameraComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UDynamicMeshComponent;
struct FStreamableHandle;

USTRUCT()
struct FFPSWeaponFXParticle
{
    GENERATED_BODY()
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Material;
    FVector Position = FVector::ZeroVector;
    FVector Velocity = FVector::ZeroVector;
    FVector Acceleration = FVector::ZeroVector;
    FVector Size = FVector::OneVector;
    FRotator Rotation = FRotator::ZeroRotator;
    FRotator Spin = FRotator::ZeroRotator;
    float Age = 0.0f;
    float Lifetime = 0.0f;
    float Opacity = 1.0f;
    float ForwardOffset = 0.0f;
    uint8 Kind = 0;
    bool bActive = false;
    bool bBounced = false;
    bool bReloadDrop = false;
    bool bSettled = false;
    uint64 BirthFrame = 0;
};

/** One flying round's tracer streak.
    The streak owns a primitive for the whole flight and is refreshed in place every
    frame, so the renderer sees a real velocity and a continuous dash instead of a
    one-frame pop. One streak per round id, never a history pile-up. */
USTRUCT()
struct FFPSWeaponFXTracer
{
    GENERATED_BODY()
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Material;
    /** Wider, dimmer second pass over the same material: the streak reads as a glowing beam
        with a soft halo instead of a solid rod. Hidden when fps.Tracer.HaloWidth <= 1. */
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HaloMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> HaloMaterial;
    /** Real-centimetre convergence helix: stable mesh, unit scale, shader reveal. */
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> SpiralMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SpiralMaterial;
    /** 生成当前螺旋管时用的几何参数；控制台改了参数就按这三项判断重建，不在逐帧路径上重建。 */
    float SpiralBuiltTurns=-1.f,SpiralBuiltRadiusCM=0.f,SpiralBuiltThicknessCM=0.f;
    float SpiralBuiltLengthCM=0.f;
    /** 汇聚弹的白色光柱拖尾：出膛点→弹头的整条路径，命中后原地停住再逐步淡出。
        比曳光段本身活得久，所以它有自己的一条淡出时间线（fps.Tracer.Trail.LingerSeconds）。 */
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> TrailMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> TrailMaterial;
    /** 本段是否为整匣聚合弹：加粗、纯白、带螺旋。 */
    bool bConverged=false;
    /** INDEX_NONE: instantaneous (hitscan) flash that only fades, no flight path. */
    int32 RoundId = INDEX_NONE;
    FVector Head = FVector::ZeroVector;
    FVector Direction = FVector::ForwardVector;
    /** Centimetres travelled since launch: the dash may never reach behind the muzzle. */
    float TraveledCM = 0.0f;
    float Length = 0.0f;
    float LastVisibleLength = 0.0f;
    // Snapshot the firing gun's visual profile once. A weapon swap must not change an airborne bolt.
    float PulseCM=0.f, PulseWidthPx=4.f, PulseSpanPx=24.f, PulseGain=1.f;
    float FlashAge = 0.0f;
    /** Age since the owning round ended: the streak then holds still and fades out. */
    float LingerAge = 0.0f;
    // A remote world effect interpolates its local visual segment without spawning a gameplay round.
    float ReplayRemainingCM = 0.f;
    float ReplaySpeedCM = 0.f;
    bool bReplayWaterChecked = false;
    // Only a dry, traced contact can arm a world replay burst. Zero means no hit.
    FVector3f ReplayContactNormal=FVector3f::ZeroVector;
    bool bVenomBody=false;
    bool bFerroPulse=false;
    bool bVenomPulse=false; // Receiver tint stays with the round while it flies or fades.
    bool bTurretSlot = false, bMountedRail = false;
    bool bFlash = false;
    bool bRedRidgeBeam = false;
    bool bEMRailBeam = false;
    bool bAmethystBeam = false;
    bool bActive = false;
    uint64 LastUpdateFrame = 0;
};

/** Local cosmetic weapon feedback. No damage, replicated state or physical viewmodel collision. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSWeaponFXComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSWeaponFXComponent();
    UFUNCTION(BlueprintCallable, Category="Weapon FX")
    void Initialize(USkeletalMeshComponent* InWeaponMesh, UCameraComponent* InCamera);
    /** World-space tracers for NPCs that have no first-person weapon or camera. */
    void InitializeWorldTracers(bool bMountedPlayerLook=false);
    void PrepareMountedTracerStyle(EWeaponTracerStyle Style);
    void PlayWorldTracer(const FVector& Start,const FVector& End,float VisualSpeedCM,bool bConverged,float ShotAge=0.f,
        bool bFerroSingle=false,const FHitResult* Contact=nullptr,bool bMountedVenom=false,bool bMountedBody=false);
    void SetIndependentPistol(bool Revolver,bool Suppressed,class USceneComponent* Exit);
    void SetWorldGunSuppressed(bool Suppressed){bWorldGun=true;bWorldGunSuppressed=Suppressed;bUseCharacterMuzzle=false;}
    void SetWorldMuzzle(UStaticMeshComponent* Part,FVector Tip,FVector Axis);
    void SetWorldGunType(FName Definition,bool Pistol,bool Revolver,const FTransform& MuzzleInRoot)
    { WorldGunDefinition=Definition;bWorldPistol=Pistol;bWorldRevolver=Revolver;WorldMuzzleInRoot=MuzzleInRoot; }
    FName WorldGunDefinition;
    USceneComponent* GetIndependentMuzzle() const { return IndependentExit; }
    bool bWorldPistol=false,bWorldRevolver=false;
    bool bHostileFerroSingle=false;
    FTransform WorldMuzzleInRoot=FTransform::Identity;
    bool bWorldGun=false,bWorldGunSuppressed=false;
    TWeakObjectPtr<class APlayerCameraManager> WorldViewCamera;
    TWeakObjectPtr<UStaticMeshComponent> WorldMuzzlePart;
    FVector WorldMuzzleTip=FVector::ZeroVector,WorldMuzzleAxis=FVector::ForwardVector;
    /** 持有附魔手枪时显示持续金色脉冲；不用命中或赌注层数驱动外观。 */
    void SetBigBlindEnabled(bool Enabled);
    FTransform ShotTransform() const { return MuzzleTransform(); }
    FVector ShotOrigin() const { return MuzzleLocation(); }
    FVector ShotForward() const { return MuzzleForward(); }
    bool IndependentSuppressed=false;
    bool bUseCharacterMuzzle=true;
    UFUNCTION(BlueprintCallable, Category="Weapon FX") void OnShot(bool bADS);
    /** The trigger captures this frame before restarting fire animation/recoil. */
    void OnShotAtMuzzle(bool bADS,const FTransform& ShotMuzzle,float AcceptedPumpRate=0.f,float ShotAge=0.f,const FVector* RedRidgeEnd=nullptr,
        EWeaponTracerStyle Style=EWeaponTracerStyle::Standard,bool bAllowFlash=true,bool bAllowSmoke=true);
    void OnReplicatedShot(bool bADS,float PumpRate,float ShotAge,const FVector* RedRidgeEnd=nullptr,
        EWeaponTracerStyle Style=EWeaponTracerStyle::Standard);
    bool PausePumpEjection();
    void EjectPumpCasing();
    float MuzzleFlashVisualScale() const;
    /** Detached reload geometry; Frame uses centimetres and unit mesh scale. */
    void OnReloadCartridge(UStaticMesh* Geometry,const FTransform& Frame,const FVector& Velocity,float InitialAge);
    UFUNCTION(BlueprintCallable, Category="Weapon FX") void OnImpact(const FHitResult& Hit);
    void OnRoundImpact(const FHitResult& Hit,bool bFerroSingle,bool bSparksOnly=false,const FViperImpact* Venom=nullptr);
    void OnTracerSegment(const FVector& Start,const FVector& End,bool bConverged=false,bool bFerroSingle=false,bool bVenomBite=false);
    /** Flying round: refreshes (or opens) the streak owned by RoundId. */
    bool OnTracerSegment(int32 RoundId,const FVector& Start,const FVector& End,bool bConverged=false,
        const FVector* VisualMuzzle=nullptr,float SpeedCM=0.f,const FString* FiredGun=nullptr,bool bFerroSingle=false,bool bVenomBite=false);
    int32 TracerSegments=0;
    /** 汇聚段的诊断计数：开了几条段、重建过几次螺旋管几何（逐帧重建会让后者暴涨）。 */
    int32 ConvergedTracerSegments=0;
    int32 SpiralMeshBuilds=0;
    int32 GetActiveTracerCount() const;
    int32 ExpiredTracerSegments=0;
    int32 EpicMuzzleBursts=0, EpicSmokeBursts=0;
    int32 GetActiveEpicFXCount() const;
    bool HasEpicGunFX() const { return EpicMuzzleSystem && EpicSmokeSystem; }
    FVector LastTracerEnd=FVector::ZeroVector;
    UFUNCTION(BlueprintCallable, Category="Weapon FX") void StopEmission();
    void StopAmethystFlash();
    void PrewarmShotFX();
    UFUNCTION(BlueprintPure, Category="Weapon FX") int32 GetActiveParticleCount() const;
    UFUNCTION(BlueprintPure, Category="Weapon FX") bool IsReady() const { return bReady; }

    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

    UPROPERTY(EditAnywhere, Category="Weapon FX|Sockets") FName MuzzleSocket = TEXT("WPN_SOCKET_Muzzle");
    UPROPERTY(EditAnywhere, Category="Weapon FX|Sockets") FName EjectSocket = TEXT("WPN_SOCKET_Eject");
    UPROPERTY(EditAnywhere, Category="Weapon FX", meta=(ClampMin="0.0", ClampMax="2.0")) float FlashScale = 1.0f;
    UPROPERTY(EditAnywhere, Category="Weapon FX", meta=(ClampMin="0.0", ClampMax="1.0")) float PistolFlashScale = 0.45f;
    UPROPERTY(EditAnywhere, Category="Weapon FX", meta=(ClampMin="0.0", ClampMax="1.0")) float SmokeOpacity = 0.55f;
    UPROPERTY(EditAnywhere, Category="Weapon FX|Smoke", meta=(ClampMin="1.0", ClampMax="2.5")) float SmokeSpreadScale = 1.6f;

private:
    friend class UShotgunAttachmentAuditCommandlet;
    void SchedulePumpEjection(float Rate,float ShotAge);
    bool bIndependentPistol=false, bIndependentRevolver=false;
    UPROPERTY(Transient) TObjectPtr<class USceneComponent> IndependentExit;
    FTimerHandle PumpEjectTimer;
    void SpawnCasing();
    bool ShouldHideCasings() const;
    bool SpawnEpicFX(FVector Position, FVector Forward, float Scale);
    void SpawnSmokeImpulse(bool bADS);
    void UpdateSmokeStream(float DeltaTime);
    void ResolveCasingAsset(bool bRifle, bool bSuper90, UStaticMesh*& OutMesh, UMaterialInterface*& OutMaterial) const;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UNiagaraSystem> EpicMuzzleSystem;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UNiagaraSystem> EpicSmokeSystem;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UNiagaraSystem> SmokeImpulseSystem;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> EpicFXPool;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> SmokeStream;
    FLinearColor CachedSourceFlashColor = FLinearColor(1.f, 0.72f, 0.35f, 1.f);
    bool bSourceFlashColorCached = false;
    int32 EpicMuzzleCursor = 0;
    FFPSWeaponFXParticle* Acquire(uint8 Kind, UStaticMesh* Geometry, UMaterialInterface* Material);
    void Release(FFPSWeaponFXParticle& Particle);
    void SpawnSmoke(bool bImmediate, float InitialAge, const FVector& BirthPosition,
        const FVector& BirthForward, float HeatAtBirth);
    void AdvanceParticle(FFPSWeaponFXParticle& Particle, float DeltaTime);
    FVector MuzzleLocation() const;
    FVector MuzzleForward() const;
    FTransform MuzzleTransform() const;
    FTransform PresentationFrame(const FTransform& NativeFrame,const class USceneComponent* Anchor=nullptr) const;
    FTransform MuzzleSnapshot=FTransform::Identity;
    bool bUseMuzzleSnapshot=false;
    void ApplyParticleTransform(FFPSWeaponFXParticle& Particle);
    // Tracer streaks live in their own pool: a streak's primitive must keep a continuous
    // transform history (motion vectors) and must never be taken over by a casing or smoke puff.
    FFPSWeaponFXTracer* AcquireTracer(int32 RoundId, bool bBeamMode = false,
        UStaticMesh* SpecialMesh=nullptr,UMaterialInterface* SpecialMaterial=nullptr);
    void SpawnRedRidgeBeam(FVector Start,const FVector& End,float ShotAge,EWeaponTracerStyle Style);
    void ReleaseTracer(FFPSWeaponFXTracer& Tracer);
    void ApplyTracerTransform(FFPSWeaponFXTracer& Tracer);
    void TickTracers(float DeltaTime);
    bool bTracersOnly=false;
    bool bMountedTracers=false;
    uint64 PulseViewFrame=MAX_uint64;
    int32 PulseViewWidth=1920;
    bool UsesFineTracer(const FFPSWeaponFXTracer& T) const;
    bool UsesCapsuleTracer(const FFPSWeaponFXTracer& T) const;
    void FinishImpactReplay(FFPSWeaponFXTracer& T);
    void SetPulseProfile(FFPSWeaponFXTracer& T,float SpeedCM,const FString* FiredGun=nullptr) const;
    float TracerFadeTime(const FFPSWeaponFXTracer& T) const;
    /** 汇聚段第一次用到时创建螺旋管组件，并在几何参数变化时重建（几何只生成，不在逐帧里重建）。 */
    void EnsureSpiral(FFPSWeaponFXTracer& Tracer,float Turns,float CoilRadiusCM,float ThicknessCM);
    /** 汇聚段第一次用到光柱拖尾时创建它的组件；普通曳光从不创建。 */
    void EnsureTrail(FFPSWeaponFXTracer& Tracer);
    float TracerBaseLengthCM(bool bCapsule = false) const;
    float TracerMaxLengthCM(bool bCapsule = false) const;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> WeaponMesh;
    UPROPERTY(Transient) TObjectPtr<UCameraComponent> Camera;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> FlashLight;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UStaticMesh> CardMesh;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UStaticMesh> CylinderMesh;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UStaticMesh> CapsuleTracerMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> Super90CasingMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> Super90CasingMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UStaticMesh> RifleCasingMesh;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UMaterialInterface> RifleCasingMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UMaterialInterface> FlashMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UMaterialInterface> SmokeMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UMaterialInterface> BrassMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UMaterialInterface> TracerMaterial;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> FineTracerMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UMaterialInterface> CapsuleTracerMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UMaterialInterface> CapsuleHaloMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets") TObjectPtr<UMaterialInterface> ConvergedMaterial;
    UPROPERTY(Transient) TArray<FFPSWeaponFXParticle> Particles;
    static constexpr int32 MaxParticles = 64;
    UPROPERTY(Transient) TArray<FFPSWeaponFXTracer> Tracers;
    // Sustained auto fire can keep a dozen rounds in flight; one streak each.
    static constexpr int32 MaxTracers = 32;
    /** Travelling lights for the two streaks closest to the muzzle: the beam spills light on
        the world around it. Fixed count, so cost does not follow the fire rate. */
    UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> TracerLights;
    FLinearColor CachedTracerLightColor[2] = { FLinearColor(-1.f, -1.f, -1.f, 1.f), FLinearColor(-1.f, -1.f, -1.f, 1.f) };
    float CachedTracerLightRadius[2] = { -1.f, -1.f };
    UPointLightComponent* EnsureTracerLight(int32 Index);
    void UpdateTracerLights();
    float BarrelHeat = 0.0f;
    // Shots arrive at the current game time, after the interval represented by this Tick.
    float PendingHeat = 0.0f;
    double SmokeClock = 0.0;
    double LastFXShotTime = -10.0;
    double LastSmokeImpulseTime = -10.0;
    double SmokeFeedUntil = -10.0;
    double SmokeTailUntil = -10.0;
    float SmokeHeatAtLastShot = 0.0f;
    double LastSmokeFeedTime = -10.0;
    float SmokeEmissionRate = 0.0f;
    FVector PreviousMuzzlePosition = FVector::ZeroVector;
    FVector PreviousMuzzleForward = FVector::ForwardVector;
    float FlashTime = 0.0f;
    float FlashDuration = 0.045f;
    float FlashPeakLumens = 350.0f;
    FLinearColor CachedFlashLightColor = FLinearColor(-1.f, -1.f, -1.f, 1.f);
    uint64 FlashBirthFrame = 0;
    float LastADSMultiplier = 1.0f;
    float LastWeaponFlashMultiplier = 1.0f;
    float LastSuppression = 1.0f;
    // Physical gun frame and measured receiver/slide port, cached per mesh.
    FQuat CasingFrameInRoot = FQuat::Identity;
    FName CasingAnchorSocket = TEXT("WPN_SOCKET_Eject");
    FVector CasingPortInAnchor = FVector::ZeroVector;
    float CasingOutwardSide = 1.0f;
    bool bReady = false;
    void CreateBigBlindGlow(UMaterialInterface* Material);
    void UpdateBigBlindGlow();
    bool bBigBlindEnabled=false;
    UPROPERTY(EditDefaultsOnly, Category="Weapon FX|Assets")
    TSoftObjectPtr<UMaterialInterface> BigBlindMaterial = TSoftObjectPtr<UMaterialInterface>(
        FSoftObjectPath(TEXT("/Game/Weapons/BigBlind20261002/M_BigBlindMuzzlePulse.M_BigBlindMuzzlePulse")));
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BigBlindGlow;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BigBlindMID;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> BigBlindLight;
    TSharedPtr<FStreamableHandle> BigBlindLoad;
    /** Realistic angular violet + champagne-gold crystalline muzzle flash for A762 Amethyst Energy System. */
    void EnsureAmethystFlashComponent();
    void SpawnAmethystMuzzleFlash(float Scale, float Suppression, bool bADS);
    void UpdateAmethystMuzzleFlash(float DeltaTime);
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> AmethystFlashComp;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> AmethystFlashMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> AmethystFlashMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> AmethystFlashMaterial;
    TSharedPtr<FStreamableHandle> MountedFlashAssets;
    TSharedPtr<FStreamableHandle> MountedRailAssets;
    FTransform MountedFlashTransform=FTransform::Identity;
    float AmethystFlashAge = -1.f;
    float AmethystFlashDuration = 0.055f;
    float AmethystFlashScale = 1.f;
    float AmethystFlashRoll = 0.f;
    float AmethystFlashOpacity = 1.f;
};
