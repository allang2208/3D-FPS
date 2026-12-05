#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ThunderJudgmentTypes.h"
#include "LightningTypes.h"
#include "FPSThunderJudgmentZone.generated.h"

class APawn;
class AThunderHammerThrown;
class AFPSLightningArc;
class UColdSteelStatusModel;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UDynamicMeshComponent;
class UDecalComponent;
class UMaterialInstanceDynamic;
class UNiagaraComponent;
class UPointLightComponent;
class UAudioComponent;

/** Authoritative 3-stage Ultimate Storm Judgment ("天罚神雷 · 天劫雷狱 六柱封魔阵").
 *  R2 Overhaul:
 *   - 3-slot 4K PBR carved obsidian-basalt + aged forged bronze + thunder-quartz crystal hero monoliths (8,200+ tris)
 *   - Dead-vertical monolithic tectonic eruption with hex-ripple stagger (zero wobble / zero rubber bounce / zero flat cheap walls)
 *   - Multi-tier physical 3D high-voltage lightning rails & dome cage arcs between monolith crystal hearts
 *   - Stage 3A: upright immovable monoliths; ornate bronze astrolabe crown rings rise to lock onto the floating supercritical ball-lightning singularity
 *   - Stage 3B: clean top-down BLEND_MASKED ionized fracture disintegration (zero crooked tilting/sinking) + 360-deg Mach shockwave + persistent Lichtenberg scorch crater
 */
UCLASS()
class FPSGAME_API AFPSThunderJudgmentZone : public AActor
{
    GENERATED_BODY()
public:
    static constexpr int32 AssetCount=29;
    static constexpr int32 IdxHandGatherFX=3;
    static constexpr int32 IdxAimDecalMat=5;
    static constexpr int32 IdxCastConfirmSfx=21;
    static constexpr int32 PylonCount=6;
    static constexpr int32 DebrisCount=18;

    static const TCHAR* const* AssetPaths();
    static bool HasBasicAssets(const TArray<TObjectPtr<UObject>>& InAssets);

    AFPSThunderJudgmentZone();
    bool InitializeZone(APawn* Shooter,const FThunderJudgmentCast& Spell,const FVector& GroundCenter,const FVector& GroundNormal,
        AThunderHammerThrown* InAnchorHammer,const TArray<TObjectPtr<UObject>>& InAssets);
    void ActivateZone();
    void FinishForRemoval();
    bool IsGameplayFinished() const { return bFinished; }
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
protected:
    virtual void Tick(float Delta) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
private:
    UPROPERTY(Replicated) TObjectPtr<APawn> NetCaster;
    UPROPERTY(Replicated) FThunderJudgmentCast NetCast;
    UPROPERTY(Replicated) FVector_NetQuantize NetCenter=FVector::ZeroVector;
    UPROPERTY(Replicated) FVector_NetQuantizeNormal NetNormal=FVector::UpVector;
    UPROPERTY(Replicated) TObjectPtr<AThunderHammerThrown> NetAnchorHammer;
    UPROPERTY(Replicated) double NetStartedAt=0.;
    UPROPERTY(Replicated) bool bNetActivated=false;

    TWeakObjectPtr<APawn> Caster;
    TWeakObjectPtr<UColdSteelStatusModel> RewardModel;
    TWeakObjectPtr<AThunderHammerThrown> AnchorHammer;
    FThunderJudgmentCast CastSnapshot;
    FThunderJudgmentRewards Rewards;
    FVector Center=FVector::ZeroVector;
    FVector Normal=FVector::UpVector;
    float SkyZ=1200.f;
    float Age=0.f;
    int32 WavesFired=0;
    int32 ClientWavesPlayed=0;
    int32 LastCrackVariant=-1;
    int32 CoreTicksFired=0;
    int32 OverloadCount=0;
    int32 RefluxUsed=0;
    bool bActivated=false;
    bool bClientInitialized=false;
    bool bFinished=false;
    bool bWebApplied=false;
    bool bInhaleAudioFired=false;
    bool bCollapseVisualFired=false;
    bool bCollapseMidBeamFired=false;
    bool bVerdictFired=false;
    bool bCoreCollapseFired=false;
    bool bVerdictVisualFired=false;
    bool bCoreCollapseVisualFired=false;

    // 6-pillar ground anchors & animation state (monoliths remain strictly vertical & rock-solid!)
    FVector PylonGroundPos[PylonCount];
    float PylonHeightScale[PylonCount]={1.f,1.f,1.f,1.f,1.f,1.f};
    float PylonBaseYaw[PylonCount]={0.f,60.f,120.f,180.f,240.f,300.f};
    float PylonFlash[PylonCount]={0.f,0.f,0.f,0.f,0.f,0.f};
    bool bPylonLockedImpact[PylonCount]={false,false,false,false,false,false};
    float NextCageRailRefreshAge=0.f;
    float NextCoreTetherAge=0.f;
    int32 CoreTetherPair=0;
    float SkyVortexFlash=0.f;
    float ShockwaveStartAge=-10.f;
    float ShockwaveScaleMul=1.f;
    float CrownSpinAngle=0.f;
    float RingSpinAngle=0.f;

    struct FDebrisSeed
    {
        FVector BasePos=FVector::ZeroVector;
        FVector OrbitVel=FVector::ZeroVector;
        FRotator InitRot=FRotator::ZeroRotator;
        FVector SpinAxis=FVector::UpVector;
        float HoverHeight=90.f;
        float Scale=1.f;
        float Phase=0.f;
        float SpinSpeed=70.f;
    };
    TArray<FDebrisSeed> DebrisSeeds;

    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> Assets;

    // Stage 1-3 Six-Pillar Thunder Prison Visual Components
    UPROPERTY(Transient) TObjectPtr<UDecalComponent> GroundSigilDecal;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> GroundSigilMID;
    UPROPERTY(Transient) TObjectPtr<UDecalComponent> ScorchCraterDecal;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ScorchCraterMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> SkyVortexDisc;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SkyVortexMID;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> PylonMeshes;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> PylonBasaltMIDs;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> PylonBronzeMIDs;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> PylonCrystalMIDs;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> CrownRingMeshes;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> RubbleISM;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> RubbleMID;

    // Supercritical Singularity Core + Counter-Rotating Magnetic Rings + 360 Shockwave
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> SingularityMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SingularityMID;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> SingularityRingA;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SingularityRingAMID;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> SingularityRingB;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SingularityRingBMID;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> ShockwaveMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShockwaveMID;

    // Atmospheric Niagara, Dynamic Lighting & Looping Eternal Core Audio
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> CloudFX;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> PrisonAtmoFX;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> FlashLight;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> EternalCoreHumAudio;
    TArray<TWeakObjectPtr<AFPSLightningArc>> LocalArcs;

    bool ShouldRenderCosmetics() const;
    double Clock() const;
    void LoadAssetsSync();
    void ProbeCeilingHeight();
    bool TraceGroundSurfaceAt(double X,double Y,double RefZ,double UpSpan,double DownSpan,FVector& OutPoint,FVector& OutNormal) const;
    void ComputePylonAnchors();
    void SpawnGroundCrawlingArc(const FVector& StartPt,const FVector& EndXY,float Duration,float Fade,float Width,float Brightness,bool bContactLight);
    FVector PylonCrystalHeartPos(int32 Index) const;
    FVector PylonCollarPos(int32 Index,float HeightFrac) const;
    FVector SingularityPosition(bool bEternalMode) const;
    void BuildClientVisuals();
    void UpdateClientVisuals(float Delta);
    void SpawnCageLightningTiers(float HoldSeconds,bool bIncludeDome);
    void TriggerRicochetWaveCosmetics(int32 WaveIndex);
    void TriggerDetonationShockwave(float ScaleMultiplier);
    void PlayStageSoundAt(int32 AssetIndex,const FVector& Location,float Volume=1.f,float Pitch=1.f);
    void PlayRandomRicochetCrack(const FVector& Location);
    void SpawnCosmeticArc(const FVector& Start,const FVector& End,float Duration,float Fade,float Width,float Brightness=55.f,bool bContactLight=false);
    void SpawnReplicatedArc(const FVector& Start,const FVector& End,float Duration,float Fade,float Width,float Brightness=65.f,bool bContactLight=true);
    void SpawnReplicatedJudgmentColumn(const FVector& Start,const FVector& End,float Duration,float Fade,float WidthScale);
    void SpawnImpactFX(const FVector& Point,float Scale=1.f);
    void ShakeNearbyPlayers(float Multiplier=1.f) const;
    FLightningCast MakeLightningVisual(float Duration,float Fade,int32 Segments=10,float Jitter=.08f) const;

    TArray<AActor*> GatherEnemiesInZone(float SearchRadius) const;
    bool IsValidEnemy(AActor* Target) const;
    void TryGrantReflux(int32 Count);
    void TriggerOverload(AActor* Origin,UColdSteelStatusModel* Model);

    void StepWebAuthority();
    void StepBarrageWaveAuthority(int32 WaveIndex);
    void StepVerdictAuthority();
    void StepCoreTickAuthority(int32 TickIndex);
    void StepCoreCollapseAuthority();
    void Finish();
};
