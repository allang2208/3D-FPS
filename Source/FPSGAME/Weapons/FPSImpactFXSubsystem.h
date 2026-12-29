#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ViperImpact.h"
#include "FPSImpactFXSubsystem.generated.h"

class UCameraComponent;
class UInstancedStaticMeshComponent;
class UDecalComponent;
class UAudioComponent;
class UMaterialInterface;
class UStaticMesh;
class USoundBase;
class UPrimitiveComponent;
struct FStreamableHandle;



/** One cosmetic budget per world; hits/damage never depend on FX availability. */
UCLASS()
class FPSGAME_API UFPSImpactFXSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    UFPSImpactFXSubsystem();
    /** True when Hit strikes a water surface or submerged riverbed/basin/puddle (all 5 water layers). */
    bool IsWaterImpact(const FHitResult& Hit);
    /** bPlaySound/bDecal: melee contacts (kukri stab) bring their own hit cue and leave no bullet-hole decal. */
    void SpawnImpact(const FHitResult& Hit, UCameraComponent* ViewCamera, bool bPlaySound = true, bool bDecal = true);
    void SpawnViperImpact(const FHitResult& Hit,UCameraComponent* ViewCamera,const FViperImpact& Contact);
    void SpawnFerroImpact(const FHitResult& Hit,UCameraComponent* ViewCamera,bool bSparksOnly);
    void SpawnBladeContact(const FHitResult& Hit,UCameraComponent* ViewCamera,bool bWorld);
    /** Metal block sparks / golden parry burst; zero per-call allocation (reuses preallocated spark pools). */
    void SpawnGuardClash(const FVector& Point,const FVector& Normal,bool bParried,UCameraComponent* ViewCamera);
    /** Heavy blunt shield-bash impact: delegates to pooled UShieldImpactFXSubsystem (zero allocation). */
    void SpawnShieldBashImpact(const FVector& Point,const FVector& Normal,const FVector& StrikeDir,bool bWorld,UCameraComponent* ViewCamera);
    /** Wide 120-deg frontal fan shockwave burst for Shield Slam: delegates to pooled UShieldImpactFXSubsystem. */
    void SpawnShieldSlamFanWave(const FVector& Origin,const FVector& Forward,float RangeCM,float HalfAngleDeg,UCameraComponent* ViewCamera);
    /** Crisp restrained iron-rim sparks ONLY on verified metal/stone/armored shield strikes (zero air/flesh welding sparks). */
    void SpawnShieldRimSparks(const FVector& Point,const FVector& Normal,int32 Count,UCameraComponent* ViewCamera);
    /** Brief realistic geometric amethyst-violet & champagne-gold crystalline lattice impact sparks (zero allocation). */
    void SpawnAmethystImpactSparks(const FVector& Point,const FVector& Normal,UCameraComponent* ViewCamera);
    /** High-impact 360-deg Avenger's Shield Core A (裁决震环) triple HDR shockwave rings + optical pressure ring + radial spark burst. */
    void SpawnShieldVortexBurst(const FVector& ImpactOrigin,const FVector& GroundPoint,const FVector& GroundNormal,
        float RadiusCM,bool bBankEmpowered,UCameraComponent* ViewCamera);
    void SpawnTorchEmbers(const FVector& Point,const FVector& Normal,UCameraComponent* ViewCamera);
    void ShedTorchEmbers(const FVector& Point,const FVector& Airflow,UCameraComponent* ViewCamera);
    void SpawnBleedingBurst(const FVector& Position,const FVector& Normal,int32 Stacks,AActor* BleedingActor);
    void ClearImpactDecalsForComponent(const UPrimitiveComponent* Component);
    void SpawnPounceLanding(const FHitResult& Ground, const FVector& Forward, float Radius, float Angle, UCameraComponent* ViewCamera, const AActor* Source, bool bPlaySound = true);
    void SpawnSlagSlam(const FHitResult& Ground, const FVector& Forward, float Radius, UCameraComponent* ViewCamera, const AActor* Source);
    void SpawnSacRupture(const FVector& Origin, const FVector& Normal, float Radius, UCameraComponent* ViewCamera);
    void PlaySacImpact(const FVector& Position, bool bBurst);
    USoundBase* SacFlightCue() const { return SacFlightSound.Get(); }
    USoundBase* SacFuseCue() const { return SacFuseSound.Get(); }
    static float SacAudioGain();
    /** Called by entry loading; prepares existing impact pools without spawning a hit. */
    bool PumpRenderPreparation(double Deadline,FString& Error);
    virtual void OnWorldBeginPlay(UWorld& InWorld) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual bool IsTickable() const override { return bReady && ActiveParticles > 0; }
    virtual TStatId GetStatId() const override;
protected:
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;
private:
    TSharedPtr<FStreamableHandle> ChainImpactLoad;
    static constexpr int32 SparkSlots = 48;
    static constexpr int32 DustSlots = 24;
    static constexpr int32 ChipSlots = 32;
    static constexpr int32 BloodMistSlots = 24;
    static constexpr int32 BloodDropSlots = 96;
    static constexpr int32 GroundWaveSlots = 4;
    static constexpr int32 PressureWaveSlots = 4;
    static constexpr int32 BleedMistSlots = 32;
    static constexpr int32 BleedDropSlots = 160;
    static constexpr int32 MaxActiveParticles = 480;
    static constexpr int32 TorchSparkSlots=192;
    static constexpr int32 ParticleSlots = SparkSlots + DustSlots + ChipSlots + BloodMistSlots + BloodDropSlots + GroundWaveSlots + PressureWaveSlots + BleedMistSlots + BleedDropSlots + TorchSparkSlots;
    static constexpr int32 ParticleGroups = 10;
    static constexpr int32 DecalSlots = 24;
    static constexpr int32 BloodDecalSlots = 48;
    static constexpr int32 VoiceSlots = 6;
    struct FParticle
    {
        FVector Position = FVector::ZeroVector, Velocity = FVector::ZeroVector;
        FVector Size = FVector::OneVector;
        FRotator Rotation = FRotator::ZeroRotator, Spin = FRotator::ZeroRotator;
        FLinearColor Color = FLinearColor::White;
        double Born = 0.;
        float Life = 0.f, Gravity = 0.f, Opacity = 0.f, Variation = 0.f;
        float EmberDrag = 0.f;
        FVector EmberDrift=FVector::ZeroVector;
        FVector LandingPoint = FVector::ZeroVector, LandingNormal = FVector::UpVector;
        bool bHasLandingPlane = false;
        bool bVelocityStretch = false;
    };
    struct FRecentHit
    {
        TWeakObjectPtr<UPrimitiveComponent> Component;
        FVector Position = FVector::ZeroVector;
        double Time = -10.;
    };
    enum class EContactKind : uint8 { Standard, BladeBody, BladeScenery, Torch, Ferro, FerroReplay };
    friend struct FViperImpact;
    void RenderContact(const FHitResult& Hit,UCameraComponent* ViewCamera,bool bPlaySound,bool bDecal,EContactKind Kind,const FViperImpact* Venom=nullptr);
    bool IsWaterHit(const FHitResult& Hit) const;
    EFPSImpactSurface ResolveSurface(const FHitResult& Hit,bool bBodyContact);
    EFPSImpactSurface SurfaceForObject(const UObject* Object);
    void AddParticle(int32 Group, const FVector& Position, const FVector& Normal,
        EFPSImpactSurface Surface, float DetailScale);
    void AddHardSurfaceSparks(const FVector& Position, const FVector& Normal, const FVector& Incoming,
        EFPSImpactSurface Surface, bool bFull, bool bFar, bool bMelee, bool bFerro=false);
    enum class ETorchDebris : uint8 { Spark, Streak, Char };
    bool AddTorchDebris(ETorchDebris Type,const FVector& Point,const FVector& Axis,const FVector& Drift,const FVector& SurfaceNormal);
    int32 TorchSparkCursor=0;
    void AddFleshBurst(const FHitResult& Hit,const FVector& Normal,const FVector& Axis,bool bCut,bool Full,bool Far,const FHitResult* Ground);
    bool FindBloodLanding(const FHitResult& Hit, UCameraComponent* ViewCamera, double Now, FHitResult& Ground);
    void AddBloodWall(const FHitResult& Hit,const FVector& Axis,UCameraComponent* View,double Now);
    void AddBloodStain(const FHitResult& Ground, const FVector& Origin, double Now);
    void AddDecal(const FHitResult& Hit, EFPSImpactSurface Surface, double Now);
    void PlayImpactSound(const FVector& Position, EFPSImpactSurface Surface, float Distance, double Now);

    UPROPERTY() TObjectPtr<UStaticMesh> PlaneMesh;
    UPROPERTY() TObjectPtr<UStaticMesh> ChipMesh;
    UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> ParticleMaterials;
    UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> DecalMaterials;
    UPROPERTY() TObjectPtr<UMaterialInterface> BloodStainMaterial;
UPROPERTY() TArray<TObjectPtr<USoundBase>> Sounds;
/** Gun-hit cue used instead of the generic flesh bank when a round lands on a body. */
    UPROPERTY() TObjectPtr<USoundBase> GunHitSound;
    UPROPERTY() TObjectPtr<USoundBase> PounceImpactSound;
    UPROPERTY() TObjectPtr<USoundBase> SacFlightSound;
    UPROPERTY() TObjectPtr<USoundBase> SacFuseSound;
    UPROPERTY() TObjectPtr<USoundBase> SacRuptureSound;
    UPROPERTY() TObjectPtr<USoundBase> SacContactSound;
    UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> SacVoices;
    double SacVoiceUntil[6] = {};
    UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Renderers;
    UPROPERTY(Transient) TArray<TObjectPtr<UDecalComponent>> Decals;
    UPROPERTY(Transient) TArray<TObjectPtr<UDecalComponent>> BloodDecals;
    UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> Voices;
    UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> PounceVoices;
    TWeakObjectPtr<UCameraComponent> Camera;
    TMap<TWeakObjectPtr<const UObject>, EFPSImpactSurface> SurfaceCache;
    EFPSImpactSurface SurfaceTypes[SurfaceType_Max] = {};
    FParticle Particles[ParticleSlots];
    TArray<FTransform> Transforms[ParticleGroups];
    FRecentHit RecentHits[16];
    double VoiceUntil[VoiceSlots] = {};
    double DecalUntil[DecalSlots] = {};
    double BloodDecalUntil[BloodDecalSlots] = {};
    double LastBudgetTime = 0., LastSoundTime = -10.;
    double LastBloodStainTime = -10., LastBloodWallTime = -10.;
    FRandomStream BloodRandom{24092026};
    FHitResult LastBloodLanding;
    FVector LastBloodOrigin = FVector::ZeroVector;
    TWeakObjectPtr<AActor> LastBloodVictim;
    double LastBloodLandingTime = -10.;
    uint64 BudgetFrame = 0;
    int32 FrameBursts = 0, RecentCursor = 0, DecalCursor = 0, ActiveParticles = 0;
    int32 BloodDecalCursor = 0;
    int32 LastSoundVariant[6] = {-1,-1,-1,-1,-1,-1};
    float BurstTokens = 8.f;
    bool bReady = false;
    int32 PreparationCursor = 0;
    double PreparationWaitStarted = 0.;
    bool bPreparationSubmitted = false, bRenderPreparationReady = false;
};
