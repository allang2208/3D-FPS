#include "FPSThunderJudgmentZone.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "FPSElectricMagicComponent.h"
#include "FPSFrostSurfaceMesh.h"
#include "FPSLightningArc.h"
#include "ThunderJudgmentDamage.h"
#include "IceWallLandingCameraShake.h"
#include "MagicOcclusion.h"
#include "HolyLightTargets.h"
#include "NetCastUtils.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Production/ThunderHammerThrown.h"
#include "../Production/ThunderHammerPommel.h"
#include "../Production/ThunderHammerRunes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/DecalComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"

namespace
{
constexpr int32 MaxOverloadsPerZone=24;
constexpr float ZoneMaxVerticalGapCM=450.f;
constexpr float DefaultCloudHeightCM=1250.f;
constexpr float MinCloudHeightCM=280.f;
constexpr float PylonBaseHeightCM=485.f; // Matches R2 hero monolith height (4.85m, crystal heart at ~4.26m)
constexpr float GroundDecalHalfHeightCM=260.f; // Vertical +/-260cm decal projection band (stairs/slopes without multi-floor bleed)

int32 RollElectrifyStacks(const FThunderJudgmentCast& Spell,int32 BaseStacks)
{
    if(BaseStacks<=0)return 0;
    return BaseStacks+(Spell.RuneElectrifyChance>0.f&&FMath::FRand()<Spell.RuneElectrifyChance?1:0);
}

/** Heavy tectonic stone deceleration curve (zero cartoonish rubber overshoot!). */
float TectonicRiseEase(float T)
{
    const float U=1.f-FMath::Clamp(T,0.f,1.f);
    return 1.f-U*U*U;
}
}

const TCHAR* const* AFPSThunderJudgmentZone::AssetPaths()
{
    static const TCHAR* Paths[AssetCount]={
        TEXT("/Game/Skills/ElectricMagic/StormDomainV4/NS_StormDomainSmoke.NS_StormDomainSmoke"),           // 0: volumetric rolling storm canopy
        TEXT("/Game/Skills/Lightning/NS_LightningChain.NS_LightningChain"),                                 // 1: lightning arcs (rails/ricochet/barrage/core)
        TEXT("/Game/Skills/ElectricMagic/LanceRay/FX/SM_ThunderLanceRibbon.SM_ThunderLanceRibbon"),         // 2: verdict hyper-column ribbon
        TEXT("/Game/Skills/ElectricMagic/LanceRay/NS_ThunderLanceGather.NS_ThunderLanceGather"),            // 3: caster hand gather FX (IdxHandGatherFX)
        TEXT("/Game/Skills/ElectricMagic/NS_ElectricImpact.NS_ElectricImpact"),                             // 4: bolt impact burst
        TEXT("/Game/Weapons/ThunderGodHammer20261028/JiLeiSeatV1/M_JiLeiAim.M_JiLeiAim"),                   // 5: ground aim decal (IdxAimDecalMat)
        TEXT("/Engine/BasicShapes/Plane.Plane"),                                                            // 6: overhead supercell sky vortex disc
        TEXT("/Game/Skills/ThunderJudgment/SM_TJ_PrisonPylon_01.SM_TJ_PrisonPylon_01"),                     // 7: 8,200-tri hero monolith A
        TEXT("/Game/Skills/ThunderJudgment/SM_TJ_PrisonPylon_02.SM_TJ_PrisonPylon_02"),                     // 8: 8,300-tri hero monolith B
        TEXT("/Game/Skills/ThunderJudgment/SM_TJ_PylonCrownRing.SM_TJ_PylonCrownRing"),                     // 9: 3,240-tri forged gold astrolabe crown ring
        TEXT("/Game/Skills/ThunderJudgment/SM_TJ_SingularityCore.SM_TJ_SingularityCore"),                   // 10: 1,280-tri smooth supercritical singularity sphere
        TEXT("/Game/Skills/ThunderJudgment/SM_TJ_RubbleDebris.SM_TJ_RubbleDebris"),                         // 11: cleaved stone shard debris
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_PylonBasalt.M_TJ_PylonBasalt"),                             // 12: slot 0 4K marble PBR + dissolve
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_PrisonSigil.M_TJ_PrisonSigil"),                             // 13: 2K hex 6-pillar ground seal (SM6-verified)
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_LichtenbergScorch.M_TJ_LichtenbergScorch"),                 // 14: persistent Lichtenberg blast crater (SM6-verified)
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_SkyVortex.M_TJ_SkyVortex"),                                 // 15: swirling supercell sky vortex canopy
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_SingularitySphere.M_TJ_SingularitySphere"),                 // 16: singularity & eternal gravity orb material
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_ShockwaveRing.M_TJ_ShockwaveRing"),                         // 17: 360-deg Mach shockwave ring (SM6-verified)
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_PylonBronze.M_TJ_PylonBronze"),                             // 18: slot 1 4K celestial gold PBR + dissolve
        TEXT("/Game/Skills/ThunderJudgment/NS_TJ_PrisonAtmosphere.NS_TJ_PrisonAtmosphere"),                 // 19: orbiting sparks + stage 3 inhale atmosphere
        TEXT("/Game/Skills/ThunderJudgment/Audio/S_TJ_Stage1_PrisonErupt.S_TJ_Stage1_PrisonErupt"),         // 20: stage 1 tectonic rock+thunder eruption SFX
        TEXT("/Game/Skills/ThunderJudgment/Audio/S_TJ_Stage2_RicochetCrack_01.S_TJ_Stage2_RicochetCrack_01"),// 21: stage 2 close thunderclap A (IdxCastConfirmSfx)
        TEXT("/Game/Skills/ThunderJudgment/Audio/S_TJ_Stage2_RicochetCrack_02.S_TJ_Stage2_RicochetCrack_02"),// 22: stage 2 close thunderclap B
        TEXT("/Game/Skills/ThunderJudgment/Audio/S_TJ_Stage2_RicochetCrack_03.S_TJ_Stage2_RicochetCrack_03"),// 23: stage 2 close thunderclap C
        TEXT("/Game/Skills/ThunderJudgment/Audio/S_TJ_Stage3_VacuumInhale.S_TJ_Stage3_VacuumInhale"),       // 24: stage 3A atmospheric vacuum swell + drop SFX
        TEXT("/Game/Skills/ThunderJudgment/Audio/S_TJ_Stage3_SingularityDetonate.S_TJ_Stage3_SingularityDetonate"), // 25: stage 3B cataclysmic thunder boom SFX
        TEXT("/Game/Skills/ThunderJudgment/Audio/S_TJ_EternalCore_Hum.S_TJ_EternalCore_Hum"),               // 26: eternal core deep HV magnetic hum SFX
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_PylonCrystal.M_TJ_PylonCrystal"),                           // 27: slot 2 faceted internal-crack thunder-quartz core
        TEXT("/Game/Skills/ThunderJudgment/M_TJ_VerdictBeam.M_TJ_VerdictBeam")                              // 28: seamless sky-to-earth Verdict lightning column beam
    };
    return Paths;
}

bool AFPSThunderJudgmentZone::HasBasicAssets(const TArray<TObjectPtr<UObject>>& InAssets)
{
    if(InAssets.Num()!=AssetCount)return false;
    return InAssets[1]&&InAssets[2]&&InAssets[6]&&InAssets[7]&&InAssets[8]&&InAssets[9]&&InAssets[10]
        &&InAssets[12]&&InAssets[13]&&InAssets[14]&&InAssets[15]&&InAssets[16]&&InAssets[17]&&InAssets[18]
        &&InAssets[27]&&InAssets[28];
}

AFPSThunderJudgmentZone::AFPSThunderJudgmentZone()
{
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.TickGroup=TG_PostUpdateWork;
    bReplicates=true;
    SetNetCullDistanceSquared(FMath::Square(18000.f));
    RootComponent=CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    for(int32 I=0;I<PylonCount;++I)
    {
        PylonGroundPos[I]=FVector::ZeroVector;
        PylonHeightScale[I]=1.f;
        PylonBaseYaw[I]=float(I)*60.f+180.f;
        PylonFlash[I]=0.f;
        bPylonLockedImpact[I]=false;
    }
}

void AFPSThunderJudgmentZone::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSThunderJudgmentZone,NetCaster);
    DOREPLIFETIME(AFPSThunderJudgmentZone,NetCast);
    DOREPLIFETIME(AFPSThunderJudgmentZone,NetCenter);
    DOREPLIFETIME(AFPSThunderJudgmentZone,NetNormal);
    DOREPLIFETIME(AFPSThunderJudgmentZone,NetAnchorHammer);
    DOREPLIFETIME(AFPSThunderJudgmentZone,NetStartedAt);
    DOREPLIFETIME(AFPSThunderJudgmentZone,bNetActivated);
}

bool AFPSThunderJudgmentZone::ShouldRenderCosmetics() const
{
    if(GetNetMode()==NM_DedicatedServer)return false;
    if(const UGameInstance* GI=GetGameInstance();GI&&GI->IsDedicatedServerInstance())return false;
    return true;
}

double AFPSThunderJudgmentZone::Clock() const
{
    const auto* GS=GetWorld()?GetWorld()->GetGameState():nullptr;
    return GS?GS->GetServerWorldTimeSeconds():(GetWorld()?GetWorld()->GetTimeSeconds():0.);
}

void AFPSThunderJudgmentZone::LoadAssetsSync()
{
    if(HasBasicAssets(Assets))return;
    Assets.Reset();
    const TCHAR* const* Paths=AssetPaths();
    for(int32 I=0;I<AssetCount;++I)Assets.Add(StaticLoadObject(UObject::StaticClass(),nullptr,Paths[I]));
}

void AFPSThunderJudgmentZone::ProbeCeilingHeight()
{
    SkyZ=float(Center.Z)+DefaultCloudHeightCM;
    UWorld* World=GetWorld();
    if(!World)return;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(ThunderJudgmentCeiling),false,this);
    if(Caster.IsValid())Q.AddIgnoredActor(Caster.Get());
    if(AnchorHammer.IsValid())Q.AddIgnoredActor(AnchorHammer.Get());
    FHitResult Hit;
    if(World->LineTraceSingleByChannel(Hit,Center+FVector(0,0,70.f),FVector(Center.X,Center.Y,Center.Z+DefaultCloudHeightCM),ECC_WorldStatic,Q))
        SkyZ=FMath::Max(float(Center.Z)+MinCloudHeightCM,float(Hit.ImpactPoint.Z)-24.f);
}

bool AFPSThunderJudgmentZone::TraceGroundSurfaceAt(double X,double Y,double RefZ,double UpSpan,double DownSpan,
    FVector& OutPoint,FVector& OutNormal) const
{
    UWorld* World=GetWorld();
    if(!World)return false;

    FCollisionQueryParams Q(SCENE_QUERY_STAT(ThunderJudgmentGroundTrace),false,this);
    if(Caster.IsValid())Q.AddIgnoredActor(Caster.Get());
    if(AnchorHammer.IsValid())Q.AddIgnoredActor(AnchorHammer.Get());

    FCollisionObjectQueryParams ObjQ;
    ObjQ.AddObjectTypesToQuery(ECC_WorldStatic);
    ObjQ.AddObjectTypesToQuery(ECC_WorldDynamic);

    TArray<FHitResult> Hits;
    const FVector Start(X,Y,RefZ+UpSpan);
    const FVector End(X,Y,RefZ-DownSpan);
    if(!World->LineTraceMultiByObjectType(Hits,Start,End,ObjQ,Q))return false;

    bool bFound=false;
    double BestAbsDZ=TNumericLimits<double>::Max();
    for(const FHitResult& H:Hits)
    {
        if(!H.bBlockingHit||H.bStartPenetrating||H.ImpactNormal.Z<=0.25)continue;
        if(const AActor* HitActor=H.GetActor())
        {
            // Keep VillageDefense masonry/stairs (inherits APawn with VillageDefense tag), skip living pawns/monsters.
            if(HitActor->IsA<APawn>()&&!HitActor->ActorHasTag(TEXT("VillageDefense")))continue;
        }
        const double AbsDZ=FMath::Abs(H.ImpactPoint.Z-RefZ);
        if(!bFound||AbsDZ<BestAbsDZ)
        {
            bFound=true;
            BestAbsDZ=AbsDZ;
            OutPoint=H.ImpactPoint;
            OutNormal=H.ImpactNormal.GetSafeNormal();
        }
    }
    return bFound;
}

void AFPSThunderJudgmentZone::ComputePylonAnchors()
{
    const float R=FMath::Max(200.f,CastSnapshot.Radius);

    for(int32 I=0;I<PylonCount;++I)
    {
        const float Ang=float(I)*PI/3.f;
        const float CosA=FMath::Cos(Ang);
        const float SinA=FMath::Sin(Ang);
        FVector BasePos=Center+FVector(CosA*R,SinA*R,0.f);
        FVector HitPt=BasePos;
        FVector HitNorm=FVector::UpVector;
        if(TraceGroundSurfaceAt(BasePos.X,BasePos.Y,Center.Z,double(GroundDecalHalfHeightCM),double(GroundDecalHalfHeightCM)+20.0,HitPt,HitNorm))
        {
            const double ClampedZ=FMath::Clamp(HitPt.Z,Center.Z-double(GroundDecalHalfHeightCM),Center.Z+double(GroundDecalHalfHeightCM));
            // Monolith mesh includes a -65 cm subterranean stone root skirt; embed 4..18 cm by slope angle so plinth corners never float on steep hills/stairs.
            const float SinSlope=FMath::Sqrt(FMath::Max(0.f,1.f-float(HitNorm.Z*HitNorm.Z)));
            const float SlopeEmbedCM=FMath::Lerp(4.f,18.f,FMath::Clamp(SinSlope*1.45f,0.f,1.f));
            BasePos.Z=ClampedZ-double(SlopeEmbedCM);
        }
        PylonGroundPos[I]=BasePos;
        const float AvailH=FMath::Max(210.f,SkyZ-float(BasePos.Z)-60.f);
        PylonHeightScale[I]=FMath::Clamp(AvailH/PylonBaseHeightCM,.48f,1.02f);
        PylonBaseYaw[I]=FMath::RadiansToDegrees(Ang)+180.f;
    }
}

void AFPSThunderJudgmentZone::SpawnGroundCrawlingArc(const FVector& StartPt,const FVector& EndXY,
    float Duration,float Fade,float Width,float Brightness,bool bContactLight)
{
    if(!ShouldRenderCosmetics())return;
    FVector EndPt(EndXY.X,EndXY.Y,Center.Z);
    FVector EndNorm=FVector::UpVector;
    if(TraceGroundSurfaceAt(EndXY.X,EndXY.Y,Center.Z,double(GroundDecalHalfHeightCM),double(GroundDecalHalfHeightCM)+20.0,EndPt,EndNorm))
        EndPt.Z=FMath::Clamp(EndPt.Z,Center.Z-double(GroundDecalHalfHeightCM),Center.Z+double(GroundDecalHalfHeightCM));
    EndPt.Z+=16.0;

    const FVector MidXY=FMath::Lerp(StartPt,EndPt,0.5);
    const double LinearMidZ=0.5*(StartPt.Z+EndPt.Z);
    FVector MidPt=MidXY;
    FVector MidNorm=FVector::UpVector;
    if(TraceGroundSurfaceAt(MidXY.X,MidXY.Y,LinearMidZ,double(GroundDecalHalfHeightCM),double(GroundDecalHalfHeightCM)+20.0,MidPt,MidNorm))
    {
        MidPt.Z=FMath::Clamp(MidPt.Z,Center.Z-double(GroundDecalHalfHeightCM),Center.Z+double(GroundDecalHalfHeightCM))+18.0;
        if(FMath::Abs(MidPt.Z-LinearMidZ)>22.0)
        {
            SpawnCosmeticArc(StartPt,MidPt,Duration,Fade,Width,Brightness,false);
            SpawnCosmeticArc(MidPt,EndPt,Duration,Fade,Width*.92f,Brightness*.95f,bContactLight);
            return;
        }
    }
    SpawnCosmeticArc(StartPt,EndPt,Duration,Fade,Width,Brightness,bContactLight);
}

FVector AFPSThunderJudgmentZone::PylonCrystalHeartPos(int32 Index) const
{
    const int32 SafeIdx=FMath::Clamp(Index,0,PylonCount-1);
    // Suspended faceted thunder-quartz crystal heart sits at Z=426 cm in mesh space!
    return PylonGroundPos[SafeIdx]+FVector(0,0,426.f*PylonHeightScale[SafeIdx]);
}

FVector AFPSThunderJudgmentZone::PylonCollarPos(int32 Index,float HeightFrac) const
{
    const int32 SafeIdx=FMath::Clamp(Index,0,PylonCount-1);
    return PylonGroundPos[SafeIdx]+FVector(0,0,PylonBaseHeightCM*PylonHeightScale[SafeIdx]*HeightFrac);
}

FVector AFPSThunderJudgmentZone::SingularityPosition(bool bEternalMode) const
{
    const float ClearH=FMath::Max(190.f,SkyZ-float(Center.Z));
    const float TargetZ=bEternalMode?FMath::Clamp(165.f,120.f,ClearH*.40f):FMath::Clamp(275.f,165.f,ClearH*.50f);
    return Center+FVector(0,0,TargetZ);
}

bool AFPSThunderJudgmentZone::InitializeZone(APawn* Shooter,const FThunderJudgmentCast& Spell,const FVector& GroundCenter,
    const FVector& GroundNormal,AThunderHammerThrown* InAnchorHammer,const TArray<TObjectPtr<UObject>>& InAssets)
{
    if((HasAuthority()&&!Shooter)||(ShouldRenderCosmetics()&&!HasBasicAssets(InAssets)))return false;
    Assets=InAssets;
    Caster=Shooter;
    CastSnapshot=Spell;
    Center=GroundCenter;
    Normal=GroundNormal.IsNearlyZero()?FVector::UpVector:GroundNormal.GetSafeNormal();
    AnchorHammer=InAnchorHammer;
    SetActorLocation(Center);
    ProbeCeilingHeight();
    ComputePylonAnchors();

    if(HasAuthority())
    {
        RewardModel=NetCast::AuthorityModel(Shooter,GetGameInstance());
        StarMarrow::CaptureSpell(Shooter,CastSnapshot.StarMarrow);
        NetCaster=Shooter;
        NetCast=CastSnapshot;
        NetCenter=Center;
        NetNormal=Normal;
        NetAnchorHammer=InAnchorHammer;
    }
    return true;
}

void AFPSThunderJudgmentZone::ActivateZone()
{
    if(bActivated)return;
    bActivated=true;
    Age=0.f;
    if(HasAuthority())
    {
        NetStartedAt=Clock();
        bNetActivated=true;
        ForceNetUpdate();
    }
    if(ShouldRenderCosmetics())BuildClientVisuals();
}

FLightningCast AFPSThunderJudgmentZone::MakeLightningVisual(float Duration,float Fade,int32 Segments,float Jitter) const
{
    FLightningCast V;
    V.Duration=Duration;
    V.Fade=Fade;
    V.Segments=Segments;
    V.Jitter=Jitter;
    return V;
}

void AFPSThunderJudgmentZone::PlayStageSoundAt(int32 AssetIndex,const FVector& Location,float Volume,float Pitch)
{
    if(!ShouldRenderCosmetics()||!GetWorld()||!Assets.IsValidIndex(AssetIndex))return;
    if(auto* Sfx=Cast<USoundBase>(Assets[AssetIndex].Get()))
        ColdSteelSpatialAudio::PlayAtLocation(this, Sfx, Location, EColdSteelAudioTier::HeavyDefense, Volume, Pitch);
}

void AFPSThunderJudgmentZone::PlayRandomRicochetCrack(const FVector& Location)
{
    if(!ShouldRenderCosmetics())return;
    int32 Pick=FMath::RandRange(0,2);
    if(Pick==LastCrackVariant)Pick=(Pick+1)%3;
    LastCrackVariant=Pick;
    PlayStageSoundAt(21+Pick,Location,1.10f,FMath::FRandRange(.94f,1.06f));
}

void AFPSThunderJudgmentZone::SpawnCosmeticArc(const FVector& Start,const FVector& End,float Duration,float Fade,float Width,float Brightness,bool bContactLight)
{
    if(!ShouldRenderCosmetics()||!GetWorld())return;
    auto* Sys=Cast<UNiagaraSystem>(Assets.IsValidIndex(1)?Assets[1].Get():nullptr);
    if(!Sys)return;
    FActorSpawnParameters P;
    P.Owner=this;
    P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(Start,FRotator::ZeroRotator,P))
    {
        Arc->SetReplicates(false);
        Arc->InitializeArc(Sys,Start,End,MakeLightningVisual(Duration,Fade,11,.082f),Width,bContactLight,Brightness);
        LocalArcs.Add(Arc);
    }
}

void AFPSThunderJudgmentZone::SpawnReplicatedArc(const FVector& Start,const FVector& End,float Duration,float Fade,float Width,float Brightness,bool bContactLight)
{
    if(!HasAuthority()||!GetWorld())return;
    auto* Sys=Cast<UNiagaraSystem>(Assets.IsValidIndex(1)?Assets[1].Get():nullptr);
    FActorSpawnParameters P;
    P.Owner=Caster.Get()?static_cast<AActor*>(Caster.Get()):static_cast<AActor*>(this);
    P.Instigator=Caster.Get();
    P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(Start,FRotator::ZeroRotator,P))
        Arc->InitializeArc(Sys,Start,End,MakeLightningVisual(Duration,Fade,11,.075f),Width,bContactLight,Brightness);
}

void AFPSThunderJudgmentZone::SpawnReplicatedJudgmentColumn(const FVector& Start,const FVector& End,float Duration,float Fade,float WidthScale)
{
    if(!HasAuthority()||!GetWorld())return;
    auto* Ribbon=Cast<UStaticMesh>(Assets.IsValidIndex(2)?Assets[2].Get():nullptr);
    auto* BeamMat=Cast<UMaterialInterface>(Assets.IsValidIndex(28)?Assets[28].Get():nullptr);
    FActorSpawnParameters P;
    P.Owner=Caster.Get()?static_cast<AActor*>(Caster.Get()):static_cast<AActor*>(this);
    P.Instigator=Caster.Get();
    P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Col=GetWorld()->SpawnActor<AFPSLightningArc>(Start,FRotator::ZeroRotator,P))
        Col->InitializeJudgmentColumn(Ribbon,BeamMat,Start,End,MakeLightningVisual(Duration,Fade,10,.04f),WidthScale);
}

void AFPSThunderJudgmentZone::SpawnImpactFX(const FVector& Point,float Scale)
{
    if(!ShouldRenderCosmetics()||!GetWorld())return;
    if(auto* Sys=Cast<UNiagaraSystem>(Assets.IsValidIndex(4)?Assets[4].Get():nullptr))
        UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,Sys,Point+FVector(0,0,18.f),FRotator::ZeroRotator,FVector(Scale),true,true,ENCPoolMethod::AutoRelease);
}

void AFPSThunderJudgmentZone::ShakeNearbyPlayers(float Multiplier) const
{
    UWorld* World=GetWorld();
    if(!World||!ShouldRenderCosmetics())return;
    const auto* Setting=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Camera.Shake"));
    const float CVarScale=Setting?Setting->GetFloat():1.f;
    if(CVarScale<=0.f)return;
    const float MaxDist=FMath::Max(1600.f,CastSnapshot.Radius*2.6f);
    for(FConstPlayerControllerIterator It=World->GetPlayerControllerIterator();It;++It)
    {
        APlayerController* PC=It->Get();
        if(!PC||!PC->IsLocalController()||!PC->PlayerCameraManager)continue;
        const APawn* ViewPawn=PC->GetPawn();
        const FVector ViewLoc=ViewPawn?ViewPawn->GetActorLocation():PC->PlayerCameraManager->GetCameraLocation();
        const float Dist=FVector::Dist(ViewLoc,Center);
        if(Dist>MaxDist)continue;
        const float Scale=FMath::Lerp(1.22f,.26f,FMath::Clamp(Dist/MaxDist,0.f,1.f))*Multiplier*CVarScale;
        if(Scale>0.01f)PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(),Scale);
    }
}

void AFPSThunderJudgmentZone::SpawnCageLightningTiers(float HoldSeconds,bool bIncludeDome)
{
    if(!ShouldRenderCosmetics())return;
    const FVector Zenith(Center.X,Center.Y,SkyZ-34.f);
    for(int32 I=0;I<PylonCount;++I)
    {
        const int32 Next=(I+1)%PylonCount;
        // Multi-tier physical high-voltage perimeter lightning chains (replaces cheap flat neon quads!)
        SpawnCosmeticArc(PylonCollarPos(I,.45f),PylonCollarPos(Next,.45f),HoldSeconds,.22f,.48f,52.f,false);
        SpawnCosmeticArc(PylonCrystalHeartPos(I),PylonCrystalHeartPos(Next),HoldSeconds,.24f,.72f,68.f,false);
        if(bIncludeDome)
            SpawnCosmeticArc(PylonCrystalHeartPos(I),Zenith,HoldSeconds,.26f,.58f,60.f,false);
    }
}

void AFPSThunderJudgmentZone::TriggerDetonationShockwave(float ScaleMultiplier)
{
    ShockwaveStartAge=Age;
    ShockwaveScaleMul=ScaleMultiplier;
    if(ShockwaveMesh)
    {
        ShockwaveMesh->SetVisibility(true);
        ShockwaveMesh->SetWorldScale3D(FVector(.35f,.35f,1.75f));
    }
    if(ShockwaveMID)
    {
        ShockwaveMID->SetScalarParameterValue(TEXT("WaveProgress"),0.f);
        ShockwaveMID->SetScalarParameterValue(TEXT("Intensity"),2.3f);
        ShockwaveMID->SetScalarParameterValue(TEXT("Fade"),1.f);
    }
}

void AFPSThunderJudgmentZone::TriggerRicochetWaveCosmetics(int32 WaveIndex)
{
    if(!ShouldRenderCosmetics())return;
    const int32 P0=(WaveIndex*2)%PylonCount;
    const int32 P1=(P0+3)%PylonCount;
    const int32 P2=(P0+((WaveIndex%2==0)?1:5))%PylonCount;

    const FVector Heart0=PylonCrystalHeartPos(P0);
    const FVector Heart1=PylonCrystalHeartPos(P1);
    const FVector Heart2=PylonCrystalHeartPos(P2);
    const FVector SkyFeed(Heart0.X+FMath::FRandRange(-75.f,75.f),Heart0.Y+FMath::FRandRange(-75.f,75.f),SkyZ);

    // Sky-to-Crystal-Heart feed bolt -> violent cross-cage ricochet between opposite monolith crystals!
    SpawnCosmeticArc(SkyFeed,Heart0,.28f,.20f,1.20f,86.f,false);
    SpawnCosmeticArc(Heart0,Heart1,.26f,.18f,1.02f,90.f,false);
    SpawnCosmeticArc(Heart1,Heart2,.22f,.16f,.76f,74.f,false);

    if(CastSnapshot.bGuanLeiAnchor&&AnchorHammer.IsValid()&&AnchorHammer->IsGrounded())
    {
        const FVector HammerTop=AnchorHammer->GetActorLocation()+FVector(0,0,48.f);
        SpawnCosmeticArc(Heart1,HammerTop,.26f,.18f,1.12f,94.f,true);
    }

    PylonFlash[P0]=2.2f;
    PylonFlash[P1]=1.85f;
    PylonFlash[P2]=1.35f;
    SkyVortexFlash=1.65f;

    if(FlashLight)FlashLight->SetIntensity(FMath::Max(FlashLight->Intensity,4800.f));
    if(CloudFX)
    {
        CloudFX->SetVariablePosition(TEXT("User.FlashPos"),FVector(Heart0.X,Heart0.Y,FMath::Lerp(float(Heart0.Z),SkyZ,.65f)));
        CloudFX->SetVariableFloat(TEXT("User.FlashPulse"),1.45f);
    }
    PlayRandomRicochetCrack(FMath::Lerp(Center,Heart0,.30f));
}

void AFPSThunderJudgmentZone::BuildClientVisuals()
{
    if(bClientInitialized||!ShouldRenderCosmetics())return;
    LoadAssetsSync();
    ProbeCeilingHeight();
    ComputePylonAnchors();
    bClientInitialized=true;

    const float InitialAge=Age;
    const float R=FMath::Max(200.f,CastSnapshot.Radius);
    const float CloudHeight=FMath::Max(MinCloudHeightCM,SkyZ-float(Center.Z));
    const float GuanLeiVal=CastSnapshot.bGuanLeiAnchor?1.f:0.f;
    const float VerdictAt=CastSnapshot.VerdictTime();
    const float PylonDissolveStart=CastSnapshot.bEternalCore?CastSnapshot.CoreEndTime():VerdictAt;

    // 1) Pixel-accurate Substrate Deferred Decal 2K 6-Pillar Hexagonal Ground Seal (zero floating sheet; hugs stairs/slopes/cobbles!).
    if(auto* SigilMat=Cast<UMaterialInterface>(Assets[13]))
    {
        const float SigilR=R*1.091f;
        GroundSigilDecal=NewObject<UDecalComponent>(this,TEXT("ThunderPrisonSigilDecal"));
        AddInstanceComponent(GroundSigilDecal);
        GroundSigilDecal->SetupAttachment(RootComponent);
        GroundSigilDecal->SetRelativeLocation(FVector::ZeroVector);
        GroundSigilDecal->SetRelativeRotation(FRotator(-90.f,0.f,0.f));
        GroundSigilDecal->DecalSize=FVector(GroundDecalHalfHeightCM+20.f,SigilR*1.03f,SigilR*1.03f);
        GroundSigilDecal->SortOrder=2;
        GroundSigilDecal->SetFadeScreenSize(0.0005f);
        GroundSigilMID=UMaterialInstanceDynamic::Create(SigilMat,GroundSigilDecal);
        if(GroundSigilMID)
        {
            GroundSigilMID->SetVectorParameterValue(TEXT("Center"),FLinearColor(float(Center.X),float(Center.Y),float(Center.Z),1.f));
            GroundSigilMID->SetScalarParameterValue(TEXT("Radius"),SigilR);
            GroundSigilMID->SetScalarParameterValue(TEXT("MaxHeightZ"),GroundDecalHalfHeightCM);
            GroundSigilMID->SetScalarParameterValue(TEXT("Progress"),InitialAge<.1f?.05f:1.f);
            GroundSigilMID->SetScalarParameterValue(TEXT("StageHeat"),.45f);
            GroundSigilMID->SetScalarParameterValue(TEXT("GuanLeiBoost"),GuanLeiVal);
            GroundSigilMID->SetScalarParameterValue(TEXT("Fade"),InitialAge<PylonDissolveStart?1.f:0.f);
            GroundSigilDecal->SetDecalMaterial(GroundSigilMID);
        }
        GroundSigilDecal->SetVisibility(InitialAge<PylonDissolveStart);
        GroundSigilDecal->RegisterComponent();
    }

    // 2) Pre-built hidden Lit PBR Substrate Deferred Decal Lichtenberg Charred Blast Crater (zero hitch on detonation frame!).
    if(auto* ScorchMat=Cast<UMaterialInterface>(Assets[14]))
    {
        const float ScorchR=R*1.05f;
        ScorchCraterDecal=NewObject<UDecalComponent>(this,TEXT("ThunderPrisonScorchDecal"));
        AddInstanceComponent(ScorchCraterDecal);
        ScorchCraterDecal->SetupAttachment(RootComponent);
        ScorchCraterDecal->SetRelativeLocation(FVector::ZeroVector);
        ScorchCraterDecal->SetRelativeRotation(FRotator(-90.f,0.f,0.f));
        ScorchCraterDecal->DecalSize=FVector(GroundDecalHalfHeightCM+20.f,ScorchR*1.03f,ScorchR*1.03f);
        ScorchCraterDecal->SortOrder=3;
        ScorchCraterDecal->SetFadeScreenSize(0.0005f);
        ScorchCraterMID=UMaterialInstanceDynamic::Create(ScorchMat,ScorchCraterDecal);
        if(ScorchCraterMID)
        {
            ScorchCraterMID->SetVectorParameterValue(TEXT("Center"),FLinearColor(float(Center.X),float(Center.Y),float(Center.Z),1.f));
            ScorchCraterMID->SetScalarParameterValue(TEXT("Radius"),ScorchR);
            ScorchCraterMID->SetScalarParameterValue(TEXT("MaxHeightZ"),GroundDecalHalfHeightCM);
            ScorchCraterMID->SetScalarParameterValue(TEXT("Glow"),1.45f);
            ScorchCraterMID->SetScalarParameterValue(TEXT("Fade"),InitialAge>=VerdictAt?1.f:0.f);
            ScorchCraterDecal->SetDecalMaterial(ScorchCraterMID);
        }
        ScorchCraterDecal->SetVisibility(InitialAge>=VerdictAt);
        ScorchCraterDecal->RegisterComponent();
    }

    // 3) Overhead Cyclonic Supercell Sky Vortex Canopy + volumetric dark thunderclouds.
    if(auto* Plane=Cast<UStaticMesh>(Assets[6]);Plane&&Assets[15])
    {
        SkyVortexDisc=NewObject<UStaticMeshComponent>(this,TEXT("ThunderPrisonSkyVortex"));
        AddInstanceComponent(SkyVortexDisc);
        SkyVortexDisc->SetupAttachment(RootComponent);
        SkyVortexDisc->SetStaticMesh(Plane);
        SkyVortexDisc->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        SkyVortexDisc->SetCanEverAffectNavigation(false);
        SkyVortexDisc->SetCastShadow(false);
        SkyVortexDisc->bReceivesDecals=false;
        SkyVortexDisc->SetTranslucentSortPriority(2);
        SkyVortexMID=UMaterialInstanceDynamic::Create(Cast<UMaterialInterface>(Assets[15]),SkyVortexDisc);
        if(SkyVortexMID)
        {
            SkyVortexMID->SetScalarParameterValue(TEXT("SpinSpeed"),1.05f);
            SkyVortexMID->SetScalarParameterValue(TEXT("FlashPulse"),.70f);
            SkyVortexMID->SetScalarParameterValue(TEXT("VerdictEyeGlow"),0.f);
            SkyVortexMID->SetScalarParameterValue(TEXT("Fade"),1.f);
            SkyVortexDisc->SetMaterial(0,SkyVortexMID);
        }
        const float VortexScale=(R*1.58f)/50.f;
        SkyVortexDisc->SetWorldLocationAndRotation(FVector(Center.X,Center.Y,SkyZ-28.f),FRotator::ZeroRotator);
        SkyVortexDisc->SetWorldScale3D(FVector(VortexScale,VortexScale,1.f));
        SkyVortexDisc->RegisterComponent();
    }

    // R10: Keep classic dark-eye SkyVortex silhouette unobstructed (omit oversized SkyFunnelMesh dome that washed out eye contrast);
    // the seamless top merge is carried by M_TJ_SkyVortex's dark-sealed entry core + M_TJ_VerdictBeam's top-only feather + sky-eye feeder arcs.

    if(auto* SmokeSys=Cast<UNiagaraSystem>(Assets[0]))
    {
        CloudFX=UNiagaraFunctionLibrary::SpawnSystemAttached(SmokeSys,RootComponent,NAME_None,FVector::ZeroVector,FRotator::ZeroRotator,EAttachLocation::KeepRelativeOffset,false,false);
        if(CloudFX)
        {
            CloudFX->SetAbsolute(false,true,true);
            CloudFX->SetCastShadow(false);
            const float CloudR=FMath::Clamp(R*.90f,400.f,1020.f);
            const float Thickness=FMath::Clamp(CloudHeight*.22f,50.f,155.f);
            CloudFX->SetVariablePosition(TEXT("User.CurrentPosition"),Center);
            CloudFX->SetVariableVec3(TEXT("User.Side"),FVector::RightVector);
            CloudFX->SetVariableVec3(TEXT("User.Up"),FVector::ForwardVector);
            CloudFX->SetVariableVec3(TEXT("User.SurfaceNormal"),FVector::UpVector);
            CloudFX->SetVariableVec3(TEXT("User.Wind"),FVector(24.f,12.f,0.f));
            CloudFX->SetVariableFloat(TEXT("User.RadiusX"),CloudR);
            CloudFX->SetVariableFloat(TEXT("User.RadiusY"),CloudR*.92f);
            CloudFX->SetVariableFloat(TEXT("User.CloudHeight"),CloudHeight);
            CloudFX->SetVariableFloat(TEXT("User.CloudThickness"),Thickness);
            CloudFX->SetVariableFloat(TEXT("User.StormDuration"),CastSnapshot.CoreEndTime()+3.f);
            CloudFX->SetVariableFloat(TEXT("User.CloudEmission"),1.10f);
            CloudFX->SetVariableFloat(TEXT("User.Strength"),InitialAge<VerdictAt+1.5f?1.f:0.f);
            CloudFX->SetVariableFloat(TEXT("User.DetailReduction"),0.f);
            CloudFX->SetVariableFloat(TEXT("User.WispOnly"),0.f);
            CloudFX->SetVariablePosition(TEXT("User.FlashPos"),Center+FVector(0,0,CloudHeight*.8f));
            CloudFX->SetVariableFloat(TEXT("User.FlashPulse"),.85f);
            CloudFX->SetVariablePosition(TEXT("User.FlashPos2"),Center+FVector(0,0,CloudHeight*.8f));
            CloudFX->SetVariableFloat(TEXT("User.FlashPulse2"),0.f);
            const float Bnd=R+520.f;
            CloudFX->SetSystemFixedBounds(FBox(FVector(-Bnd,-Bnd,-120.f),FVector(Bnd,Bnd,CloudHeight+320.f)));
            CloudFX->Activate(true);
        }
    }

    // 4) 6 High-Poly 3-Slot 4K PBR Monoliths (Marble + Forged Gold + Thunder Crystal) + 6 Ornate Astrolabe Crown Rings.
    auto* PylonMeshA=Cast<UStaticMesh>(Assets[7]);
    auto* PylonMeshB=Cast<UStaticMesh>(Assets[8]);
    auto* CrownMesh=Cast<UStaticMesh>(Assets[9]);
    auto* BasaltMat=Cast<UMaterialInterface>(Assets[12]);
    auto* BronzeMat=Cast<UMaterialInterface>(Assets[18]);
    auto* CrystalMat=Cast<UMaterialInterface>(Assets[27]);

    PylonMeshes.Reserve(PylonCount);
    PylonBasaltMIDs.Reserve(PylonCount);
    PylonBronzeMIDs.Reserve(PylonCount);
    PylonCrystalMIDs.Reserve(PylonCount);
    CrownRingMeshes.Reserve(PylonCount);

    const float Warn=FMath::Max(.15f,CastSnapshot.WarningSeconds);
    const float StaggerStep=FMath::Min(.045f,Warn*.055f);
    const float RiseDur=FMath::Clamp(Warn*.50f,.14f,.44f);

    const bool bPreDissolveEnd=InitialAge<PylonDissolveStart+.68f;
    for(int32 I=0;I<PylonCount;++I)
    {
        auto* UseMesh=(I%2==0)?PylonMeshA:PylonMeshB;
        if(UseMesh&&BasaltMat&&BronzeMat&&CrystalMat)
        {
            auto* PComp=NewObject<UStaticMeshComponent>(this,*FString::Printf(TEXT("ThunderMonolith_%d"),I));
            AddInstanceComponent(PComp);
            PComp->SetupAttachment(RootComponent);
            PComp->SetStaticMesh(UseMesh);
            PComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            PComp->SetCanEverAffectNavigation(false);
            PComp->SetCastShadow(true);
            PComp->bReceivesDecals=false;

            auto* BMID=UMaterialInstanceDynamic::Create(BasaltMat,PComp);
            auto* BrMID=UMaterialInstanceDynamic::Create(BronzeMat,PComp);
            auto* CMID=UMaterialInstanceDynamic::Create(CrystalMat,PComp);
            for(auto* M:{BMID,BrMID,CMID})
            {
                if(!M)continue;
                M->SetScalarParameterValue(TEXT("Charge"),.55f);
                M->SetScalarParameterValue(TEXT("SurgeHeight"),0.f);
                M->SetScalarParameterValue(TEXT("OverloadFlash"),0.f);
                M->SetScalarParameterValue(TEXT("GuanLeiBoost"),GuanLeiVal);
                M->SetScalarParameterValue(TEXT("Dissolve"),0.f);
            }
            if(BMID)PComp->SetMaterial(0,BMID);
            if(BrMID)PComp->SetMaterial(1,BrMID);
            if(CMID)PComp->SetMaterial(2,CMID);

            const float Sc=PylonHeightScale[I];
            const float Stagger=float(I)*StaggerStep;
            const float InitRiseT=FMath::Clamp((InitialAge-Stagger)/RiseDur,0.f,1.f);
            const float InitZOff=(InitRiseT<1.f)?FMath::Lerp(-PylonBaseHeightCM*Sc,0.f,TectonicRiseEase(InitRiseT)):0.f;
            PComp->SetWorldLocationAndRotation(PylonGroundPos[I]+FVector(0,0,InitZOff),FRotator(0.f,PylonBaseYaw[I],0.f));
            PComp->SetWorldScale3D(FVector(FMath::Lerp(.92f,1.06f,Sc),FMath::Lerp(.92f,1.06f,Sc),Sc));
            PComp->SetVisibility((InitialAge>=Stagger)&&bPreDissolveEnd);
            PComp->RegisterComponent();
            PylonMeshes.Add(PComp);
            PylonBasaltMIDs.Add(BMID);
            PylonBronzeMIDs.Add(BrMID);
            PylonCrystalMIDs.Add(CMID);

            if(CrownMesh)
            {
                auto* CComp=NewObject<UStaticMeshComponent>(this,*FString::Printf(TEXT("MonolithCrown_%d"),I));
                AddInstanceComponent(CComp);
                CComp->SetupAttachment(RootComponent);
                CComp->SetStaticMesh(CrownMesh);
                CComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                CComp->SetCanEverAffectNavigation(false);
                CComp->SetCastShadow(false);
                // Slot 0 = Forged Bronze astrolabe rails, Slot 1 = Faceted quartz insulator nodes!
                if(BrMID)CComp->SetMaterial(0,BrMID);
                if(CMID)CComp->SetMaterial(1,CMID);
                const float CrownScale=FMath::Lerp(.92f,1.06f,Sc)*FMath::SmoothStep(.35f,.85f,InitRiseT);
                CComp->SetWorldLocationAndRotation(PylonGroundPos[I]+FVector(0,0,305.f*Sc+InitZOff),FRotator(0.f,PylonBaseYaw[I],0.f));
                CComp->SetWorldScale3D(FVector(FMath::Max(.01f,CrownScale)));
                CComp->SetVisibility((InitRiseT>.35f)&&(InitialAge<PylonDissolveStart+.28f));
                CComp->RegisterComponent();
                CrownRingMeshes.Add(CComp);
            }
        }
    }

    // 5) 18 Cleaved Basalt Stone Rubble Shards via ISM (erupt cleanly -> calm hover -> smooth pull into singularity -> radial blast!).
    if(auto* DebrisMesh=Cast<UStaticMesh>(Assets[11]);DebrisMesh&&BasaltMat)
    {
        RubbleISM=NewObject<UInstancedStaticMeshComponent>(this,TEXT("ThunderPrisonRubbleISM"));
        AddInstanceComponent(RubbleISM);
        RubbleISM->SetupAttachment(RootComponent);
        RubbleISM->SetStaticMesh(DebrisMesh);
        RubbleMID=UMaterialInstanceDynamic::Create(BasaltMat,RubbleISM);
        if(RubbleMID)
        {
            RubbleMID->SetScalarParameterValue(TEXT("Charge"),.10f);
            RubbleMID->SetScalarParameterValue(TEXT("SurgeHeight"),-1.f);
            RubbleMID->SetScalarParameterValue(TEXT("OverloadFlash"),0.f);
            RubbleMID->SetScalarParameterValue(TEXT("GuanLeiBoost"),GuanLeiVal);
            RubbleMID->SetScalarParameterValue(TEXT("Dissolve"),0.f);
            RubbleISM->SetMaterial(0,RubbleMID);
        }
        else
        {
            RubbleISM->SetMaterial(0,BasaltMat);
        }
        RubbleISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        RubbleISM->SetCanEverAffectNavigation(false);
        RubbleISM->SetCastShadow(false);
        RubbleISM->bReceivesDecals=false;
        RubbleISM->RegisterComponent();

        DebrisSeeds.Reset();
        DebrisSeeds.Reserve(DebrisCount);
        FRandomStream Rng(int32(FMath::RoundToInt(Center.X+Center.Y))*31+20261129);
        for(int32 D=0;D<DebrisCount;++D)
        {
            const int32 Host=D%PylonCount;
            const float JAng=Rng.FRandRange(0.f,2.f*PI);
            const float JRad=Rng.FRandRange(65.f,165.f);
            FDebrisSeed S;
            FVector DebrisPos=PylonGroundPos[Host]+FVector(FMath::Cos(JAng)*JRad,FMath::Sin(JAng)*JRad,6.f);
            FVector DebrisHit=DebrisPos;
            FVector DebrisNorm=FVector::UpVector;
            if(TraceGroundSurfaceAt(DebrisPos.X,DebrisPos.Y,PylonGroundPos[Host].Z+12.0,180.0,220.0,DebrisHit,DebrisNorm))
                DebrisPos.Z=FMath::Clamp(DebrisHit.Z,Center.Z-double(GroundDecalHalfHeightCM),Center.Z+double(GroundDecalHalfHeightCM))+6.0;
            S.BasePos=DebrisPos;
            const FVector OutDir=(S.BasePos-Center).GetSafeNormal2D();
            S.OrbitVel=OutDir*Rng.FRandRange(560.f,980.f)+FVector(0,0,Rng.FRandRange(220.f,420.f));
            S.InitRot=FRotator(Rng.FRandRange(0.f,360.f),Rng.FRandRange(0.f,360.f),Rng.FRandRange(0.f,360.f));
            S.SpinAxis=Rng.VRand().GetSafeNormal();
            S.HoverHeight=Rng.FRandRange(45.f,185.f);
            S.Scale=Rng.FRandRange(.70f,1.35f);
            S.Phase=Rng.FRandRange(0.f,2.f*PI);
            S.SpinSpeed=Rng.FRandRange(42.f,105.f);
            DebrisSeeds.Add(S);
            RubbleISM->AddInstance(FTransform(S.InitRot,S.BasePos,FVector(S.Scale)),true);
        }
        RubbleISM->SetVisibility(InitialAge<VerdictAt+.85f);
    }

    // 6) Supercritical Ball-Lightning Singularity Core + 2 Counter-Rotating Magnetic Containment Rings.
    if(auto* CoreMesh=Cast<UStaticMesh>(Assets[10]);CoreMesh&&Assets[16])
    {
        auto* SingMat=Cast<UMaterialInterface>(Assets[16]);
        SingularityMesh=NewObject<UStaticMeshComponent>(this,TEXT("ThunderSingularityCore"));
        AddInstanceComponent(SingularityMesh);
        SingularityMesh->SetupAttachment(RootComponent);
        SingularityMesh->SetStaticMesh(CoreMesh);
        SingularityMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        SingularityMesh->SetCanEverAffectNavigation(false);
        SingularityMesh->SetCastShadow(false);
        SingularityMesh->bReceivesDecals=false;
        SingularityMesh->SetTranslucentSortPriority(7);
        SingularityMID=UMaterialInstanceDynamic::Create(SingMat,SingularityMesh);
        if(SingularityMID)
        {
            SingularityMID->SetScalarParameterValue(TEXT("Intensity"),1.6f);
            SingularityMID->SetScalarParameterValue(TEXT("InhalePulse"),0.f);
            SingularityMID->SetScalarParameterValue(TEXT("EternalMode"),0.f);
            SingularityMID->SetScalarParameterValue(TEXT("Fade"),0.f);
            SingularityMesh->SetMaterial(0,SingularityMID);
        }
        const FVector SPos=SingularityPosition(false);
        SingularityMesh->SetWorldLocation(SPos);
        SingularityMesh->SetWorldScale3D(FVector(.2f));
        SingularityMesh->SetVisibility(false);
        SingularityMesh->RegisterComponent();

        SingularityRingA=FrostSurfaceMesh::BuildLanceHaloRing(this,RootComponent,SingMat,SingularityRingAMID,9.0f,48);
        SingularityRingB=FrostSurfaceMesh::BuildLanceHaloRing(this,RootComponent,SingMat,SingularityRingBMID,7.0f,48);
        for(auto* Ring:{SingularityRingA.Get(),SingularityRingB.Get()})
        {
            if(!Ring)continue;
            Ring->SetWorldLocation(SPos);
            Ring->SetTranslucentSortPriority(8);
            Ring->SetVisibility(false);
        }
    }

    // 7) 360-deg Expanding Ionized Electromagnetic Mach Shockwave Ring (pre-built hidden, DepthFade softened on stairs/slopes!).
    if(auto* ShockMat=Cast<UMaterialInterface>(Assets[17]))
    {
        ShockwaveMesh=FrostSurfaceMesh::BuildShockRing(this,RootComponent,Center+FVector(0,0,12.f),ShockMat,ShockwaveMID,64);
        if(ShockwaveMesh)
        {
            ShockwaveMesh->SetTranslucentSortPriority(6);
            ShockwaveMesh->SetVisibility(false);
        }
    }

    // 8) Prison Atmosphere Niagara (orbiting ozone sparks + Stage 3A inward suction!).
    if(auto* AtmoSys=Cast<UNiagaraSystem>(Assets[19]))
    {
        PrisonAtmoFX=UNiagaraFunctionLibrary::SpawnSystemAttached(AtmoSys,RootComponent,NAME_None,FVector::ZeroVector,FRotator::ZeroRotator,EAttachLocation::KeepRelativeOffset,false,false);
        if(PrisonAtmoFX)
        {
            PrisonAtmoFX->SetAbsolute(false,true,true);
            PrisonAtmoFX->SetCastShadow(false);
            PrisonAtmoFX->SetVariablePosition(TEXT("User.Center"),Center);
            PrisonAtmoFX->SetVariablePosition(TEXT("User.SingularityPos"),SingularityPosition(false));
            PrisonAtmoFX->SetVariableFloat(TEXT("User.Radius"),R);
            PrisonAtmoFX->SetVariableFloat(TEXT("User.Strength"),InitialAge<VerdictAt?1.f:0.f);
            PrisonAtmoFX->SetVariableFloat(TEXT("User.InhaleStrength"),0.f);
            const float Bnd=R+580.f;
            PrisonAtmoFX->SetSystemFixedBounds(FBox(FVector(-Bnd,-Bnd,-180.f),FVector(Bnd,Bnd,CloudHeight+220.f)));
            PrisonAtmoFX->Activate(true);
        }
    }

    // 9) Shadow-free dynamic climax point light (strictly ELightUnits::Lumens — never Unitless nuclear whiteout!).
    FlashLight=NewObject<UPointLightComponent>(this,TEXT("JudgmentFlashLight"));
    AddInstanceComponent(FlashLight);
    FlashLight->SetupAttachment(RootComponent);
    FlashLight->SetWorldLocation(Center+FVector(0,0,280.f));
    FlashLight->SetIntensityUnits(ELightUnits::Lumens);
    FlashLight->SetLightColor(FLinearColor(.56f,.76f,1.f));
    FlashLight->SetAttenuationRadius(FMath::Min(3000.f,R*1.95f));
    FlashLight->SetCastShadows(false);
    FlashLight->SetVolumetricScatteringIntensity(0.f);
    FlashLight->SetIntensity(InitialAge<.3f?3600.f:0.f);
    FlashLight->RegisterComponent();

    // 10) Stage 1 Eruption Audio + Initial Shake (individual pillar lock-in sparks fire as each monolith seats!).
    if(InitialAge<CastSnapshot.WarningSeconds+.10f)
    {
        SkyVortexFlash=1.45f;
        NextCageRailRefreshAge=FMath::Min(.42f,Warn*.42f);
        PlayStageSoundAt(20,Center,1.25f,CastSnapshot.bJiLeiSynergy?1.08f:1.f);
        ShakeNearbyPlayers(.55f);
    }
    else
    {
        for(int32 I=0;I<PylonCount;++I)bPylonLockedImpact[I]=true;
        NextCageRailRefreshAge=InitialAge+.35f;
        ClientWavesPlayed=FMath::Clamp(
            FMath::FloorToInt((InitialAge-CastSnapshot.WarningSeconds)/FMath::Max(.05f,CastSnapshot.WaveIntervalSeconds)),
            0,CastSnapshot.WaveCount);
        if(InitialAge>=CastSnapshot.CollapseStartTime())bInhaleAudioFired=true;
    }
}

void AFPSThunderJudgmentZone::UpdateClientVisuals(float Delta)
{
    if(!ShouldRenderCosmetics())return;
    const float R=FMath::Max(200.f,CastSnapshot.Radius);
    const float Warn=FMath::Max(.15f,CastSnapshot.WarningSeconds);
    const float CollapseStart=CastSnapshot.CollapseStartTime();
    const float VerdictAt=CastSnapshot.VerdictTime();
    const float CoreEnd=CastSnapshot.CoreEndTime();
    const float TotalLife=CastSnapshot.TotalLifeTime();
    const float GuanLeiVal=CastSnapshot.bGuanLeiAnchor?1.f:0.f;

    // ── A. Continuous Multi-Tier Physical High-Voltage Lightning Cage Rails (Stage 1 Lock-In through Stage 2!) ──
    if(Age>=NextCageRailRefreshAge&&Age<CollapseStart-.10f)
    {
        const bool bFirstCage=NextCageRailRefreshAge<.50f;
        SpawnCageLightningTiers(.62f,bFirstCage||Age>Warn+.45f);
        NextCageRailRefreshAge=Age+.56f;
    }

    // ── B. Stage 2 Client-Side Ricochet Choreography (Synchronized Across Standalone, Listen Host & Clients!) ──
    while(ClientWavesPlayed<CastSnapshot.WaveCount)
    {
        const float WaveAt=CastSnapshot.WarningSeconds+float(ClientWavesPlayed)*CastSnapshot.WaveIntervalSeconds;
        if(Age<WaveAt)break;
        TriggerRicochetWaveCosmetics(ClientWavesPlayed);
        ++ClientWavesPlayed;
    }

    // ── C. Stage 3A Atmospheric Vacuum-Inhale Audio Beat (fires cleanly at CollapseStart so 0.80s swell -> 0.15s eerie silence -> BOOM!) ──
    if(!bInhaleAudioFired&&Age>=CollapseStart&&Age<VerdictAt)
    {
        bInhaleAudioFired=true;
        PlayStageSoundAt(24,SingularityPosition(false),1.25f,1.f);
    }

    // ── D. Stage 3A Six-Monolith Crystal-Heart Convergence Beams & Vacuum Suction ──
    if(!bCollapseVisualFired&&Age>=CollapseStart)
    {
        bCollapseVisualFired=true;
        const FVector SPos=SingularityPosition(false);
        const float Hold=FMath::Clamp((VerdictAt-CollapseStart)*.58f,.24f,.58f);
        for(int32 I=0;I<PylonCount;++I)
        {
            SpawnCosmeticArc(PylonCrystalHeartPos(I),SPos,Hold,.18f,1.22f,94.f,false);
            PylonFlash[I]=2.2f;
        }
        SpawnCosmeticArc(FVector(Center.X,Center.Y,SkyZ),SPos,Hold+.20f,.18f,1.45f,98.f,false);
        if(CastSnapshot.bGuanLeiAnchor&&AnchorHammer.IsValid()&&AnchorHammer->IsGrounded())
        {
            const FVector HammerTop=AnchorHammer->GetActorLocation()+FVector(0,0,48.f);
            SpawnCosmeticArc(HammerTop,SPos,Hold+.22f,.18f,1.55f,102.f,true);
            SpawnImpactFX(HammerTop,1.55f);
        }
        SkyVortexFlash=1.85f;
        if(PrisonAtmoFX)
        {
            PrisonAtmoFX->SetVariablePosition(TEXT("User.SingularityPos"),SPos);
            PrisonAtmoFX->SetVariableFloat(TEXT("User.InhaleStrength"),1.f);
        }
    }
    // Second intense convergence pulse halfway through the 0.95s buildup!
    const float CollapseMidAt=FMath::Lerp(CollapseStart,VerdictAt,.48f);
    if(!bCollapseMidBeamFired&&Age>=CollapseMidAt&&Age<VerdictAt-.12f)
    {
        bCollapseMidBeamFired=true;
        const FVector SPos=SingularityPosition(false);
        const float Hold=FMath::Max(.14f,(VerdictAt-CollapseMidAt)-.11f);
        for(int32 I=0;I<PylonCount;++I)
        {
            SpawnCosmeticArc(PylonCrystalHeartPos(I),SPos,Hold,.12f,1.48f,100.f,false);
            PylonFlash[I]=2.5f;
        }
        if(CastSnapshot.bGuanLeiAnchor&&AnchorHammer.IsValid()&&AnchorHammer->IsGrounded())
            SpawnCosmeticArc(AnchorHammer->GetActorLocation()+FVector(0,0,48.f),SPos,Hold,.12f,1.65f,106.f,true);
        SkyVortexFlash=2.0f;
        ShakeNearbyPlayers(.32f);
    }

    // ── E. Stage 3B Cataclysmic Supercritical Singularity Detonation ──
    if(!bVerdictVisualFired&&Age>=VerdictAt)
    {
        bVerdictVisualFired=true;
        const FVector SPos=SingularityPosition(false);

        TriggerDetonationShockwave(1.22f);

        // Center detonation punch relies on pure electric arcs, Mach shockwave, and Lichtenberg crater
        // without the lingering post-detonation smoke plume (NS_TJ_DetonationBurst).
        SpawnImpactFX(Center,3.4f);
        SpawnImpactFX(SPos,2.6f);
        // Without Eternal Core, all 6 monoliths fracture & dissolve now; with Eternal Core, they stay standing to contain the core!
        if(!CastSnapshot.bEternalCore)
        {
            for(int32 I=0;I<PylonCount;++I)SpawnImpactFX(PylonCrystalHeartPos(I),1.35f);
        }
        else
        {
            for(int32 I=0;I<PylonCount;++I)PylonFlash[I]=2.4f;
            NextCoreTetherAge=Age+.18f;
            CoreTetherPair=0;
        }

        // 10 radial ground-crawling Lichtenberg lightning fissures racing outward across real slope/stair elevations!
        for(int32 L=0;L<10;++L)
        {
            const float Ang=float(L)*(2.f*PI/10.f)+FMath::FRandRange(-.15f,.15f);
            const float Dist=R*FMath::FRandRange(.80f,1.10f);
            const FVector EndXY=Center+FVector(FMath::Cos(Ang)*Dist,FMath::Sin(Ang)*Dist,0.f);
            SpawnGroundCrawlingArc(Center+FVector(0,0,24.f),EndXY,.42f,.28f,.98f,88.f,L%3==0);
        }

        // 6 tight high-voltage sky-eye feeder arcs branching from the bolt entry neck into the dark storm-eye rim!
        for(int32 S=0;S<6;++S)
        {
            const float Ang=float(S)*(2.f*PI/6.f)+FMath::FRandRange(-.22f,.22f);
            const float InR=FMath::FRandRange(34.f,68.f);
            const float OutR=R*FMath::FRandRange(.34f,.64f);
            const FVector RootStart(Center.X+FMath::Cos(Ang)*InR,Center.Y+FMath::Sin(Ang)*InR,SkyZ-54.f+FMath::FRandRange(-18.f,12.f));
            const float OutAng=Ang+FMath::FRandRange(-.22f,.22f);
            const FVector RootEnd(Center.X+FMath::Cos(OutAng)*OutR,Center.Y+FMath::Sin(OutAng)*OutR,SkyZ-30.f+FMath::FRandRange(-10.f,8.f));
            SpawnCosmeticArc(RootStart,RootEnd,FMath::FRandRange(.48f,.60f),.36f,FMath::FRandRange(.68f,.95f),FMath::FRandRange(84.f,98.f),false);
        }

        if(ScorchCraterDecal)ScorchCraterDecal->SetVisibility(true);
        if(ScorchCraterMID)
        {
            ScorchCraterMID->SetScalarParameterValue(TEXT("Glow"),1.50f);
            ScorchCraterMID->SetScalarParameterValue(TEXT("Fade"),1.f);
        }

        if(PrisonAtmoFX)
        {
            PrisonAtmoFX->SetVariableFloat(TEXT("User.Strength"),0.f);
            PrisonAtmoFX->SetVariableFloat(TEXT("User.InhaleStrength"),0.f);
            PrisonAtmoFX->Deactivate();
        }
        if(FlashLight)
        {
            FlashLight->SetLightColor(FLinearColor(.74f,.88f,1.f));
            FlashLight->SetIntensity(18000.f);
        }
        SkyVortexFlash=2.4f;
        if(CloudFX)
        {
            CloudFX->SetVariablePosition(TEXT("User.FlashPos"),Center+FVector(0,0,FMath::Max(220.f,(SkyZ-float(Center.Z))*.72f)));
            CloudFX->SetVariableFloat(TEXT("User.FlashPulse"),2.2f);
        }
        PlayStageSoundAt(25,Center,1.35f,.98f);
        ShakeNearbyPlayers(1.45f);

        if(CastSnapshot.bEternalCore)
        {
            if(auto* Hum=Cast<USoundBase>(Assets[26]))
            {
                EternalCoreHumAudio=UGameplayStatics::SpawnSoundAttached(Hum, RootComponent, NAME_None, FVector(0,0,165.f), EAttachLocation::KeepRelativeOffset, true, 1.1f, 1.f, 0.f, ColdSteelSpatialAudio::ResolveAttenuation(RootComponent, Hum, EColdSteelAudioTier::HeavyDefense), ColdSteelSpatialAudio::ResolveConcurrency(RootComponent, Hum, EColdSteelAudioTier::HeavyDefense), false);
                if(EternalCoreHumAudio)EternalCoreHumAudio->FadeIn(.28f,1.05f);
            }
        }
    }

    // ── F. Eternal Core Magnetic Containment Tethers & Secondary Collapse Climax ──
    if(CastSnapshot.bEternalCore&&Age>=VerdictAt&&Age<CoreEnd-.10f&&Age>=NextCoreTetherAge)
    {
        const FVector CorePos=SingularityPosition(true);
        const int32 P0=CoreTetherPair%PylonCount;
        const int32 P1=(P0+3)%PylonCount;
        SpawnCosmeticArc(PylonCrystalHeartPos(P0),CorePos,.42f,.20f,.84f,82.f,false);
        SpawnCosmeticArc(PylonCrystalHeartPos(P1),CorePos,.42f,.20f,.84f,82.f,false);
        PylonFlash[P0]=FMath::Max(PylonFlash[P0],1.45f);
        PylonFlash[P1]=FMath::Max(PylonFlash[P1],1.45f);
        ++CoreTetherPair;
        NextCoreTetherAge=Age+.52f;
    }

    if(CastSnapshot.bEternalCore&&!bCoreCollapseVisualFired&&Age>=CoreEnd)
    {
        bCoreCollapseVisualFired=true;
        if(EternalCoreHumAudio)
        {
            EternalCoreHumAudio->FadeOut(.30f,0.f);
            EternalCoreHumAudio=nullptr;
        }
        TriggerDetonationShockwave(.92f);
        SpawnImpactFX(Center+FVector(0,0,100.f),2.8f);
        // Now all 6 standing marble-gold monoliths fracture together with the collapsing Eternal Core!
        for(int32 I=0;I<PylonCount;++I)SpawnImpactFX(PylonCrystalHeartPos(I),1.35f);
        for(int32 L=0;L<6;++L)
        {
            const float Ang=float(L)*(PI/3.f)+.25f;
            FVector EndPt=Center+FVector(FMath::Cos(Ang)*R*.88f,FMath::Sin(Ang)*R*.88f,0.f);
            FVector EndNorm=FVector::UpVector;
            if(TraceGroundSurfaceAt(EndPt.X,EndPt.Y,Center.Z,double(GroundDecalHalfHeightCM),double(GroundDecalHalfHeightCM)+20.0,EndPt,EndNorm))
                EndPt.Z=FMath::Clamp(EndPt.Z,Center.Z-double(GroundDecalHalfHeightCM),Center.Z+double(GroundDecalHalfHeightCM));
            EndPt.Z+=18.0;
            SpawnCosmeticArc(SingularityPosition(true),EndPt,.34f,.24f,.88f,86.f,false);
        }
        PlayStageSoundAt(25,Center,1.10f,1.10f);
        if(FlashLight)FlashLight->SetIntensity(9500.f);
        if(ScorchCraterMID)ScorchCraterMID->SetScalarParameterValue(TEXT("Glow"),1.30f);
        ShakeNearbyPlayers(.95f);
    }

    // ── G. Monolithic Dead-Vertical 6-Pillar Animation + Clean Top-Down BLEND_MASKED Dissolve (Held Upright During Eternal Core!) ──
    const float PylonDissolveStart=CastSnapshot.bEternalCore?CoreEnd:VerdictAt;
    const bool bInEternalHold=CastSnapshot.bEternalCore&&Age>=VerdictAt&&Age<CoreEnd;
    const float DissolveAlpha=(Age>=PylonDissolveStart)?FMath::Clamp((Age-PylonDissolveStart)/.62f,0.f,1.f):0.f;
    const float CollapseT=(Age>=CollapseStart&&Age<VerdictAt)
        ?FMath::Clamp((Age-CollapseStart)/FMath::Max(.08f,VerdictAt-CollapseStart),0.f,1.f):0.f;
    const float CrownRate=bInEternalHold?175.f:((Age>=CollapseStart)?480.f:((Age>=Warn)?195.f:85.f));
    CrownSpinAngle=FMath::Fmod(CrownSpinAngle+CrownRate*Delta,360.f);

    const float SurgeH=FMath::Clamp(Age/Warn,0.f,1.25f);
    const float PylonCharge=(Age<Warn)?FMath::Lerp(.35f,.85f,Age/Warn)
        :(Age<VerdictAt?1.f:(bInEternalHold?(.80f+.14f*FMath::Sin(Age*6.5f)):0.f));
    const FVector SingPos=SingularityPosition(false);
    const FVector EternalPos=SingularityPosition(true);
    const bool bGroundedGuanLei=CastSnapshot.bGuanLeiAnchor&&AnchorHammer.IsValid()&&AnchorHammer->IsGrounded();
    const FVector GuanLeiHammerTop=bGroundedGuanLei?(AnchorHammer->GetActorLocation()+FVector(0,0,48.f)):FVector::ZeroVector;

    const float StaggerStep=FMath::Min(.045f,Warn*.055f);
    const float RiseDur=FMath::Clamp(Warn*.50f,.14f,.44f);
    for(int32 I=0;I<PylonCount;++I)
    {
        PylonFlash[I]*=FMath::Exp(-Delta*6.0f);

        // Staggered heavy tectonic emergence around the hexagon (scaled to WarningSeconds so stacked Haste+JiLei+Swift never desyncs!)
        const float Stagger=float(I)*StaggerStep;
        const float RiseT=FMath::Clamp((Age-Stagger)/RiseDur,0.f,1.f);
        const float RiseEase=TectonicRiseEase(RiseT);

        // Fire one-shot base spark + sky lightning lock-in (+ GuanLei hammer tether when anchored!) as each monolith seats!
        if(!bPylonLockedImpact[I]&&RiseT>=.92f&&Age<VerdictAt)
        {
            bPylonLockedImpact[I]=true;
            SpawnImpactFX(PylonGroundPos[I],1.15f);
            const FVector Heart=PylonCrystalHeartPos(I);
            SpawnCosmeticArc(FVector(Heart.X,Heart.Y,SkyZ),Heart,.30f,.22f,.95f,78.f,true);
            if(bGroundedGuanLei)
                SpawnCosmeticArc(Heart,GuanLeiHammerTop,.38f,.22f,.92f,92.f,I%2==0);
            PylonFlash[I]=bGroundedGuanLei?2.2f:1.8f;
        }

        if(PylonMeshes.IsValidIndex(I)&&PylonMeshes[I])
        {
            const bool bShowPylon=(Age>=Stagger)&&(Age<PylonDissolveStart+.66f);
            PylonMeshes[I]->SetVisibility(bShowPylon);
            if(bShowPylon)
            {
                const float Sc=PylonHeightScale[I];
                const float ZOff=(RiseT<1.f)?FMath::Lerp(-PylonBaseHeightCM*Sc,0.f,RiseEase):0.f;
                const float XYScale=FMath::Lerp(.92f,1.06f,Sc);
                // STRICTLY DEAD-VERTICAL (Pitch=0, Roll=0): immovable ancient monolithic stone, zero crooked tilt/shrink!
                PylonMeshes[I]->SetWorldLocationAndRotation(PylonGroundPos[I]+FVector(0,0,ZOff),FRotator(0.f,PylonBaseYaw[I],0.f));
                PylonMeshes[I]->SetWorldScale3D(FVector(XYScale,XYScale,Sc));

                auto UpdateSlotMID=[&](const TArray<TObjectPtr<UMaterialInstanceDynamic>>& Arr)
                {
                    if(Arr.IsValidIndex(I)&&Arr[I])
                    {
                        Arr[I]->SetScalarParameterValue(TEXT("Charge"),PylonCharge);
                        Arr[I]->SetScalarParameterValue(TEXT("SurgeHeight"),SurgeH);
                        Arr[I]->SetScalarParameterValue(TEXT("OverloadFlash"),PylonFlash[I]);
                        Arr[I]->SetScalarParameterValue(TEXT("GuanLeiBoost"),GuanLeiVal);
                        Arr[I]->SetScalarParameterValue(TEXT("Dissolve"),DissolveAlpha);
                    }
                };
                UpdateSlotMID(PylonBasaltMIDs);
                UpdateSlotMID(PylonBronzeMIDs);
                UpdateSlotMID(PylonCrystalMIDs);
            }
        }

        // Sleek 22k Gold Astrolabe Crown Rings: orbit upper shaft in Stage 1/2, rise & lock onto Singularity in Stage 3A,
        // and settle into steady magnetic-containment orbit around the Eternal Core if bEternalCore is active!
        if(CrownRingMeshes.IsValidIndex(I)&&CrownRingMeshes[I])
        {
            const bool bShowCrown=(RiseT>.35f)&&(Age<PylonDissolveStart+.28f);
            CrownRingMeshes[I]->SetVisibility(bShowCrown);
            if(bShowCrown)
            {
                const float Sc=PylonHeightScale[I];
                const float ZOff=(RiseT<1.f)?FMath::Lerp(-PylonBaseHeightCM*Sc,0.f,RiseEase):0.f;
                const float BaseRingZ=305.f*Sc;
                const float ApexRingZ=448.f*Sc;
                const float CoreHoldRingZ=345.f*Sc;
                const float SmoothCol=FMath::SmoothStep(0.f,1.f,CollapseT);
                float RingZ=FMath::Lerp(BaseRingZ,ApexRingZ,SmoothCol);
                float AimWeight=SmoothCol*.65f;
                FVector AimTarget=SingPos;
                if(bInEternalHold||Age>=VerdictAt)
                {
                    const float SettleT=FMath::SmoothStep(0.f,1.f,FMath::Clamp((Age-VerdictAt)/.42f,0.f,1.f));
                    RingZ=FMath::Lerp(ApexRingZ,CoreHoldRingZ,SettleT);
                    AimWeight=FMath::Lerp(.65f,.36f,SettleT);
                    AimTarget=EternalPos;
                }
                RingZ+=FMath::Sin(Age*4.2f+float(I))*6.f;
                const FVector CrownPos=PylonGroundPos[I]+FVector(0,0,RingZ+ZOff);
                const float CrownScale=FMath::Lerp(.92f,1.06f,Sc)*FMath::SmoothStep(.35f,.85f,RiseT);
                const float Dir=(I%2==0)?1.f:-1.f;
                const FQuat SpinQ=FRotator(0.f,PylonBaseYaw[I]+CrownSpinAngle*Dir,0.f).Quaternion();
                if(AimWeight>.01f)
                {
                    const FVector ToTarget=(AimTarget-CrownPos).GetSafeNormal();
                    const FQuat AimQ=FRotationMatrix::MakeFromZ(FMath::Lerp(FVector::UpVector,ToTarget,AimWeight).GetSafeNormal()).ToQuat();
                    const FQuat LocalSpin=FQuat(FVector::UpVector,FMath::DegreesToRadians(CrownSpinAngle*Dir));
                    CrownRingMeshes[I]->SetWorldLocationAndRotation(CrownPos,(AimQ*LocalSpin).Rotator());
                }
                else
                {
                    CrownRingMeshes[I]->SetWorldLocationAndRotation(CrownPos,SpinQ.Rotator());
                }
                CrownRingMeshes[I]->SetWorldScale3D(FVector(FMath::Max(.01f,CrownScale)));
            }
        }
    }

    // ── H. 18 Cleaved Basalt Rubble Shards (Calm Tectonic Lift -> Smooth Singularity Inhale -> Radial Blast!) ──
    if(RubbleISM&&DebrisSeeds.Num()==DebrisCount)
    {
        const bool bShowDebris=Age<VerdictAt+.90f;
        RubbleISM->SetVisibility(bShowDebris);
        if(bShowDebris)
        {
            const float PostT=FMath::Max(0.f,Age-VerdictAt);
            const float SmoothInhale=FMath::SmoothStep(0.f,1.f,CollapseT);
            for(int32 D=0;D<DebrisCount;++D)
            {
                const FDebrisSeed& S=DebrisSeeds[D];
                const float Lift=TectonicRiseEase(FMath::Clamp(Age/FMath::Min(.55f,Warn*.65f),0.f,1.f));
                const float Bob=FMath::Sin(Age*2.2f+S.Phase)*12.f;
                FVector Pos=S.BasePos+FVector(0,0,S.HoverHeight*Lift+Bob);
                float CurScale=S.Scale;
                if(Age>=VerdictAt)
                {
                    const FVector StartP=FMath::Lerp(Pos,SingPos,.85f);
                    Pos=StartP+S.OrbitVel*PostT+FVector(0,0,-520.f*PostT*PostT);
                    CurScale=S.Scale*FMath::Clamp(1.f-PostT/.85f,0.f,1.f);
                }
                else if(SmoothInhale>0.f)
                {
                    Pos=FMath::Lerp(Pos,SingPos,SmoothInhale*SmoothInhale*.85f);
                }
                const FQuat Spin=FQuat(S.SpinAxis,FMath::DegreesToRadians(Age*S.SpinSpeed*(1.f+SmoothInhale*2.8f)));
                RubbleISM->UpdateInstanceTransform(D,FTransform(Spin*S.InitRot.Quaternion(),Pos,FVector(CurScale)),true,D==DebrisCount-1,true);
            }
        }
    }

    // ── I. Supercritical Singularity Core & 2 Counter-Rotating Magnetic Containment Rings ──
    const float NucleateAt=FMath::Max(Warn,CollapseStart-.45f);
    const bool bSingPreVerdict=Age>=NucleateAt&&Age<VerdictAt;
    const bool bSingEternal=CastSnapshot.bEternalCore&&Age>=VerdictAt&&Age<CoreEnd+.24f;
    const bool bShowSing=bSingPreVerdict||bSingEternal;
    if(SingularityMesh&&SingularityMID)
    {
        SingularityMesh->SetVisibility(bShowSing);
        if(SingularityRingA)SingularityRingA->SetVisibility(bShowSing);
        if(SingularityRingB)SingularityRingB->SetVisibility(bShowSing);

        if(bShowSing)
        {
            const float RingRate=bSingEternal?185.f:(Age>=CollapseStart?560.f:260.f);
            RingSpinAngle=FMath::Fmod(RingSpinAngle+RingRate*Delta,360.f);
            FVector SPos=SingularityPosition(bSingEternal);
            float OrbScale=.25f;
            float OrbFade=1.f;
            float OrbIntensity=1.7f;
            float InhalePulse=0.f;

            if(bSingPreVerdict)
            {
                if(Age<CollapseStart)
                {
                    const float SeedT=FMath::Clamp((Age-NucleateAt)/FMath::Max(.10f,CollapseStart-NucleateAt),0.f,1.f);
                    OrbScale=FMath::Lerp(.16f,.48f,SeedT);
                    OrbFade=FMath::Clamp(SeedT*1.6f,0.f,1.f);
                    OrbIntensity=FMath::Lerp(1.1f,1.8f,SeedT);
                }
                else
                {
                    // Full 0.95s dramatic supercritical growth -> crisp 0.13s eerie implosion pinch & silence drop before Verdict!
                    const float TimeLeft=VerdictAt-Age;
                    const float Pinch=(TimeLeft<.13f)?FMath::Lerp(.48f,1.f,FMath::Clamp(TimeLeft/.13f,0.f,1.f)):1.f;
                    OrbScale=FMath::Lerp(.48f,1.28f,FMath::Pow(CollapseT,.72f))*Pinch;
                    OrbIntensity=FMath::Lerp(1.8f,3.4f,CollapseT);
                    InhalePulse=CollapseT;
                    if(TimeLeft<.13f&&FlashLight)FlashLight->SetIntensity(0.f);
                }
                SingularityMID->SetScalarParameterValue(TEXT("EternalMode"),0.f);
            }
            else
            {
                const float CoreFade=(Age>CoreEnd)?FMath::Clamp(1.f-(Age-CoreEnd)/.24f,0.f,1.f):1.f;
                const float Pulse=1.f+.06f*FMath::Sin(Age*9.5f);
                OrbScale=.72f*Pulse*CoreFade;
                OrbFade=CoreFade;
                OrbIntensity=2.2f;
                SPos.Z+=FMath::Sin(Age*3.0f)*10.f;
                SingularityMID->SetScalarParameterValue(TEXT("EternalMode"),1.f);
            }

            SingularityMesh->SetWorldLocation(SPos);
            SingularityMesh->SetWorldScale3D(FVector(OrbScale));
            SingularityMID->SetScalarParameterValue(TEXT("Intensity"),OrbIntensity);
            SingularityMID->SetScalarParameterValue(TEXT("InhalePulse"),InhalePulse);
            SingularityMID->SetScalarParameterValue(TEXT("Fade"),OrbFade);

            const float RingScaleA=OrbScale*1.58f;
            const float RingScaleB=OrbScale*1.94f;
            if(SingularityRingA&&SingularityRingAMID)
            {
                SingularityRingA->SetWorldLocationAndRotation(SPos,FRotator(34.f,RingSpinAngle,18.f));
                SingularityRingA->SetWorldScale3D(FVector(RingScaleA));
                SingularityRingAMID->SetScalarParameterValue(TEXT("EternalMode"),bSingEternal?1.f:0.f);
                SingularityRingAMID->SetScalarParameterValue(TEXT("Intensity"),OrbIntensity*1.1f);
                SingularityRingAMID->SetScalarParameterValue(TEXT("Fade"),OrbFade);
            }
            if(SingularityRingB&&SingularityRingBMID)
            {
                SingularityRingB->SetWorldLocationAndRotation(SPos,FRotator(-38.f,-RingSpinAngle*1.25f,-24.f));
                SingularityRingB->SetWorldScale3D(FVector(RingScaleB));
                SingularityRingBMID->SetScalarParameterValue(TEXT("EternalMode"),bSingEternal?1.f:0.f);
                SingularityRingBMID->SetScalarParameterValue(TEXT("Intensity"),OrbIntensity*.95f);
                SingularityRingBMID->SetScalarParameterValue(TEXT("Fade"),OrbFade);
            }
        }
    }

    // ── J. 360-deg Ionized Electromagnetic Shockwave Ring Expansion ──
    if(ShockwaveMesh&&ShockwaveMID&&ShockwaveStartAge>=0.f)
    {
        const float WaveAge=Age-ShockwaveStartAge;
        const float WaveDur=.54f;
        if(WaveAge>=0.f&&WaveAge<=WaveDur)
        {
            const float Wp=WaveAge/WaveDur;
            const float EaseW=1.f-FMath::Pow(1.f-Wp,2.4f);
            const float MaxScale=(R*ShockwaveScaleMul)/100.f;
            const float CurXY=FMath::Lerp(.38f,MaxScale,EaseW);
            const float CurZ=FMath::Lerp(1.95f,.76f,Wp);
            const float Fade=FMath::Clamp(1.f-FMath::Pow(Wp,1.8f),0.f,1.f);
            ShockwaveMesh->SetVisibility(true);
            ShockwaveMesh->SetWorldScale3D(FVector(CurXY,CurXY,CurZ));
            ShockwaveMID->SetScalarParameterValue(TEXT("WaveProgress"),Wp);
            ShockwaveMID->SetScalarParameterValue(TEXT("Fade"),Fade);
        }
        else
        {
            ShockwaveMesh->SetVisibility(false);
        }
    }

    // ── K. Ground Seal Decal Fade & Persistent Lichtenberg Blast Crater Decal Cooling ──
    if(GroundSigilDecal&&GroundSigilMID)
    {
        const float SigilProg=FMath::Clamp(Age/.55f,0.f,1.f);
        float Heat=.55f;
        float SigilFade=1.f;
        if(Age<Warn)Heat=FMath::Lerp(.30f,.78f,Age/Warn);
        else if(Age<CollapseStart)Heat=.85f+.16f*FMath::Sin(Age*12.f);
        else if(Age<VerdictAt)Heat=FMath::Lerp(1.0f,1.75f,CollapseT);
        else if(CastSnapshot.bEternalCore&&Age<CoreEnd){Heat=.90f;SigilFade=.68f;}
        else SigilFade=FMath::Clamp(1.f-(Age-CoreEnd)/.65f,0.f,1.f);
        GroundSigilMID->SetScalarParameterValue(TEXT("Progress"),SigilProg);
        GroundSigilMID->SetScalarParameterValue(TEXT("StageHeat"),Heat);
        GroundSigilMID->SetScalarParameterValue(TEXT("Fade"),SigilFade);
        GroundSigilDecal->SetVisibility(SigilFade>.015f);
    }

    if(ScorchCraterDecal&&ScorchCraterMID&&Age>=VerdictAt)
    {
        const float ScorchAge=Age-VerdictAt;
        const float CoolingGlow=1.50f*FMath::Exp(-ScorchAge*.58f)+.06f;
        const float TailStart=FMath::Max(VerdictAt+3.8f,CoreEnd+3.4f);
        const float CraterFade=(Age<TailStart)?1.f:FMath::Clamp(1.f-(Age-TailStart)/FMath::Max(.5f,TotalLife-TailStart),0.f,1.f);
        ScorchCraterMID->SetScalarParameterValue(TEXT("Glow"),CoolingGlow);
        ScorchCraterMID->SetScalarParameterValue(TEXT("Fade"),CraterFade);
        ScorchCraterDecal->SetVisibility(CraterFade>.015f);
    }

    // ── L. Sky Vortex Canopy, 3D Sky-Eye Funnel, Storm Clouds & Dynamic Flash Light Decay ──
    SkyVortexFlash*=FMath::Exp(-Delta*5.2f);
    const float SkyFadeIn=FMath::Clamp(Age/.45f,0.f,1.f);
    const float SkyFadeOut=(Age>CoreEnd+.6f)?FMath::Clamp(1.f-(Age-(CoreEnd+.6f))/2.8f,0.f,1.f):1.f;
    const float SkyFade=SkyFadeIn*SkyFadeOut;
    const float SkySpin=(Age>=CollapseStart&&Age<VerdictAt)?2.3f:(Age>=Warn?1.35f:1.0f);
    float VerdictEyeGlow=0.f;
    if(Age>=CollapseStart&&Age<VerdictAt)
    {
        VerdictEyeGlow=FMath::SmoothStep(.15f,1.f,CollapseT)*.36f;
    }
    else if(Age>=VerdictAt)
    {
        const float PostVerdict=Age-VerdictAt;
        const float Attack=FMath::Clamp(PostVerdict/.055f,0.f,1.f);
        const float DecayT=FMath::Clamp((PostVerdict-.58f)/.66f,0.f,1.f);
        VerdictEyeGlow=Attack*FMath::Pow(1.f-DecayT,1.55f);
    }
    if(SkyVortexDisc&&SkyVortexMID)
    {
        SkyVortexMID->SetScalarParameterValue(TEXT("SpinSpeed"),SkySpin);
        SkyVortexMID->SetScalarParameterValue(TEXT("FlashPulse"),.22f+SkyVortexFlash);
        SkyVortexMID->SetScalarParameterValue(TEXT("VerdictEyeGlow"),VerdictEyeGlow);
        SkyVortexMID->SetScalarParameterValue(TEXT("Fade"),SkyFade);
        SkyVortexDisc->SetVisibility(SkyFade>.015f);
    }

    if(CloudFX)
    {
        const float CloudTail=(Age>CoreEnd+.3f)?FMath::Clamp(1.f-(Age-(CoreEnd+.3f))/2.2f,0.f,1.f):1.f;
        CloudFX->SetVariableFloat(TEXT("User.Strength"),CloudTail);
        CloudFX->SetVariableFloat(TEXT("User.FlashPulse"),(.2f+SkyVortexFlash*.8f)*CloudTail);
    }

    if(FlashLight)
    {
        const float Cur=FlashLight->Intensity;
        if(Cur>25.f)FlashLight->SetIntensity(Cur*FMath::Exp(-Delta*9.0f));
        else if(Cur>0.f)FlashLight->SetIntensity(0.f);
    }

    LocalArcs.RemoveAll([](const auto& A){return !A.IsValid();});
}

bool AFPSThunderJudgmentZone::IsValidEnemy(AActor* Target) const
{
    APawn* Shooter=Caster.Get();
    if(!IsValid(Target)||!Shooter||Target==Shooter)return false;
    const auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
    return Combat&&!Combat->IsDead()&&!HolyLightTargets::IsFriendly(Target)&&!RangedAttackQuery::IsFriendlyUnit(Shooter,Target);
}

TArray<AActor*> AFPSThunderJudgmentZone::GatherEnemiesInZone(float SearchRadius) const
{
    TArray<AActor*> Result;
    UWorld* World=GetWorld();
    APawn* Shooter=Caster.Get();
    if(!World||!Shooter)return Result;

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ThunderJudgmentSweep),false,this);
    Query.AddIgnoredActor(Shooter);
    if(AnchorHammer.IsValid())Query.AddIgnoredActor(AnchorHammer.Get());

    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,Center+FVector(0,0,80.f),FQuat::Identity,Objects,FCollisionShape::MakeSphere(SearchRadius),Query);
    TSet<AActor*> Seen;
    for(const auto& Ov:Overlaps)
    {
        AActor* Target=Ov.GetActor();
        if(!Target||Seen.Contains(Target)||!IsValidEnemy(Target))continue;
        Seen.Add(Target);
        if(FMath::Abs(Target->GetActorLocation().Z-Center.Z)>ZoneMaxVerticalGapCM)continue;
        if(FVector::Dist2D(Center,Target->GetActorLocation())>SearchRadius+40.f)continue;
        float Dist=0.f;
        if(!MagicOcclusion::BlastExposure(World,Shooter,Target,Center+FVector(0,0,90.f),SearchRadius+65.f,Query,Dist))continue;
        Result.Add(Target);
    }
    return Result;
}

void AFPSThunderJudgmentZone::TryGrantReflux(int32 Count)
{
    if(!HasAuthority()||Count<=0||CastSnapshot.RefluxMaxTriggers<=0)return;
    auto* Model=RewardModel.Get();
    if(!Model)return;
    const int32 Remaining=FMath::Max(0,CastSnapshot.RefluxMaxTriggers-RefluxUsed);
    const int32 Grant=FMath::Min(Count,Remaining);
    if(Grant<=0)return;
    RefluxUsed+=Grant;
    ColdSteelAuthority::FScope Scope(Model);
    Model->ApplyThunderJudgmentReflux(CastSnapshot.RefluxCooldownRefund*Grant,CastSnapshot.RefluxManaRefund*Grant);
}

void AFPSThunderJudgmentZone::TriggerOverload(AActor* Origin,UColdSteelStatusModel* Model)
{
    if(!HasAuthority()||!IsValid(Origin)||!Model||OverloadCount>=MaxOverloadsPerZone)return;
    APawn* Shooter=Caster.Get();
    UWorld* World=GetWorld();
    if(!Shooter||!World)return;
    ++OverloadCount;
    TryGrantReflux(1);

    if(!CombatControl::IsImmune(Origin))
    {
        if(auto* C=Origin->FindComponentByClass<UMonsterCombatComponent>())
            C->ReceiveStun(Shooter,CastSnapshot.OverloadStun,0.f);
        if(auto* S=UCombatStatusFormula::GetOrAdd(Origin))
            S->AddStunWithExtension(CastSnapshot.OverloadStun,CastSnapshot.StunExtensionSeconds);
    }

    const FVector Start=Origin->GetActorLocation();
    if(CastSnapshot.OverloadDamage>0.f)UWardBreakableGlass::BreakInRadius(World,Start,CastSnapshot.OverloadRange,Shooter);

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ThunderJudgmentOverload),false,Origin);
    Query.AddIgnoredActor(Shooter);
    Query.AddIgnoredActor(this);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,Start,FQuat::Identity,Objects,FCollisionShape::MakeSphere(CastSnapshot.OverloadRange),Query);
    TSet<AActor*> Seen;
    for(const auto& Ov:Overlaps)
    {
        AActor* Target=Ov.GetActor();
        if(!Target||Target==Origin||Seen.Contains(Target)||!IsValidEnemy(Target))continue;
        Seen.Add(Target);
        const FVector End=Target->GetActorLocation();
        if(!MagicOcclusion::HasExposure(World,Target,Start,Query,Shooter))continue;
        SpawnReplicatedArc(Start,End,.36f,.20f,.52f,60.f,true);
        bool bKilled=false;
        if(Model->ApplyThunderJudgmentHit(Shooter,Target,Start,CastSnapshot,CastSnapshot.OverloadDamage,0.f,CastSnapshot.CriticalChance,CastSnapshot.MagicPenetration,Rewards,false,&bKilled))
        {
            if(bKilled)TryGrantReflux(1);
            if(!bKilled)
            {
                if(auto* S=UCombatStatusFormula::GetOrAdd(Target);S&&!S->IsImmune())
                {
                    if(CastSnapshot.bHammerConductionRune)S->AddRuneMagicVulnerability(.10f,10.f);
                    if(S->AddElectrified(RollElectrifyStacks(CastSnapshot,1),CastSnapshot.ElectrifyDuration,CastSnapshot.OverloadStacks,
                        CastSnapshot.ElectricBonusPerStack,CastSnapshot.OverloadRetainedStacks))
                        TriggerOverload(Target,Model);
                }
            }
        }
    }
}

void AFPSThunderJudgmentZone::StepWebAuthority()
{
    if(!HasAuthority()||bWebApplied)return;
    bWebApplied=true;
    APawn* Shooter=Caster.Get();
    UColdSteelStatusModel* Model=RewardModel.Get();
    if(!Shooter||!Model)return;
    ColdSteelAuthority::FScope Scope(Model);

    TArray<AActor*> Enemies=GatherEnemiesInZone(CastSnapshot.Radius);
    if(Enemies.Num()>=2)Rewards.bMultiHit=true;
    const float WebSparkDamage=FMath::Max(1.f,FMath::FloorToFloat(CastSnapshot.BarrageDamage*.15f));
    for(AActor* Target:Enemies)
    {
        bool bKilled=false;
        if(Model->ApplyThunderJudgmentHit(Shooter,Target,Center+FVector(0,0,120.f),CastSnapshot,WebSparkDamage,CastSnapshot.WebToughness,CastSnapshot.CriticalChance,CastSnapshot.MagicPenetration,Rewards,true,&bKilled))
        {
            if(bKilled){TryGrantReflux(1);continue;}
            if(auto* S=UCombatStatusFormula::GetOrAdd(Target);S&&!S->IsImmune())
            {
                S->AddSlow(CastSnapshot.WebSlowSeconds,CastSnapshot.WebSlowPercent);
                if(CastSnapshot.bHammerConductionRune)S->AddRuneMagicVulnerability(.10f,10.f);
                if(S->AddElectrified(RollElectrifyStacks(CastSnapshot,CastSnapshot.WebElectrifyStacks),CastSnapshot.ElectrifyDuration,
                    CastSnapshot.OverloadStacks,CastSnapshot.ElectricBonusPerStack,CastSnapshot.OverloadRetainedStacks))
                    TriggerOverload(Target,Model);
            }
            if(auto* Electric=Shooter->FindComponentByClass<UFPSElectricMagicComponent>())
                Electric->TryTriggerStormResonance(Target);
        }
    }
}

void AFPSThunderJudgmentZone::StepBarrageWaveAuthority(int32 WaveIndex)
{
    if(!HasAuthority())return;
    APawn* Shooter=Caster.Get();
    UColdSteelStatusModel* Model=RewardModel.Get();
    UWorld* World=GetWorld();
    if(!Shooter||!Model||!World)return;
    ColdSteelAuthority::FScope Scope(Model);

    TArray<AActor*> Enemies=GatherEnemiesInZone(CastSnapshot.Radius);
    Enemies.Sort([this](const AActor& A,const AActor& B)
    {
        const auto* SA=A.FindComponentByClass<UCombatStatusFormula>();
        const auto* SB=B.FindComponentByClass<UCombatStatusFormula>();
        const int32 EA=SA?SA->ElectrifiedCount():0;
        const int32 EB=SB?SB->ElectrifiedCount():0;
        if(EA!=EB)return EA>EB;
        const auto* CA=A.FindComponentByClass<UMonsterCombatComponent>();
        const auto* CB=B.FindComponentByClass<UMonsterCombatComponent>();
        const float TA=CA?CA->ToughnessThreshold:0.f;
        const float TB=CB?CB->ToughnessThreshold:0.f;
        if(!FMath::IsNearlyEqual(TA,TB))return TA>TB;
        return FVector::DistSquared2D(Center,A.GetActorLocation())<FVector::DistSquared2D(Center,B.GetActorLocation());
    });

    const int32 BoltCount=FMath::Clamp(CastSnapshot.BoltsPerWave,1,10);
    TArray<FVector> StrikePoints;
    StrikePoints.Reserve(BoltCount);
    for(int32 I=0;I<BoltCount;++I)
    {
        if(Enemies.IsValidIndex(I))
        {
            StrikePoints.Add(Enemies[I]->GetActorLocation());
        }
        else
        {
            const float Ang=FMath::FRandRange(0.f,2.f*PI);
            const float Dist=CastSnapshot.Radius*FMath::Sqrt(FMath::FRandRange(.06f,.78f));
            StrikePoints.Add(Center+FVector(FMath::Cos(Ang)*Dist,FMath::Sin(Ang)*Dist,0.f));
        }
    }

    const bool bHammerRefract=CastSnapshot.bGuanLeiAnchor&&AnchorHammer.IsValid()&&AnchorHammer->IsGrounded();
    const FVector HammerPos=bHammerRefract?(AnchorHammer->GetActorLocation()+FVector(0,0,38.f)):FVector::ZeroVector;
    const int32 LeadPylon=(WaveIndex*2+3)%PylonCount;

    TSet<AActor*> WaveDamaged;
    for(int32 B=0;B<StrikePoints.Num();++B)
    {
        const FVector Impact=StrikePoints[B];
        const FVector PylonOrigin=PylonCrystalHeartPos((LeadPylon+B)%PylonCount);
        if(bHammerRefract&&B==0)
        {
            SpawnReplicatedArc(PylonOrigin,HammerPos,.32f,.22f,1.25f,84.f,true);
            SpawnReplicatedArc(HammerPos,Impact+FVector(0,0,36.f),.32f,.22f,1.10f,82.f,true);
        }
        else
        {
            SpawnReplicatedArc(PylonOrigin,Impact+FVector(0,0,14.f),.30f,.20f,1.06f,78.f,true);
        }
        SpawnImpactFX(Impact,1.40f);

        UWardBreakableGlass::BreakInRadius(World,Impact,CastSnapshot.BarrageSplashRadius,Shooter);

        for(AActor* Target:Enemies)
        {
            if(!IsValidEnemy(Target)||WaveDamaged.Contains(Target))continue;
            if(FVector::Dist2D(Impact,Target->GetActorLocation())>CastSnapshot.BarrageSplashRadius)continue;
            WaveDamaged.Add(Target);
            bool bKilled=false;
            if(Model->ApplyThunderJudgmentHit(Shooter,Target,PylonOrigin,CastSnapshot,CastSnapshot.BarrageDamage,CastSnapshot.BarrageToughness,
                CastSnapshot.CriticalChance,CastSnapshot.MagicPenetration,Rewards,true,&bKilled))
            {
                if(bKilled){TryGrantReflux(1);continue;}
                if(auto* S=UCombatStatusFormula::GetOrAdd(Target);S&&!S->IsImmune())
                {
                    if(CastSnapshot.bHammerConductionRune)S->AddRuneMagicVulnerability(.10f,10.f);
                    if(S->AddElectrified(RollElectrifyStacks(CastSnapshot,CastSnapshot.BarrageElectrifyStacks),CastSnapshot.ElectrifyDuration,
                        CastSnapshot.OverloadStacks,CastSnapshot.ElectricBonusPerStack,CastSnapshot.OverloadRetainedStacks))
                        TriggerOverload(Target,Model);
                }
                if(auto* Electric=Shooter->FindComponentByClass<UFPSElectricMagicComponent>())
                    Electric->TryTriggerStormResonance(Target);
            }
        }
    }
    if(WaveDamaged.Num()>=2)Rewards.bMultiHit=true;
}

void AFPSThunderJudgmentZone::StepVerdictAuthority()
{
    if(!HasAuthority()||bVerdictFired)return;
    bVerdictFired=true;
    APawn* Shooter=Caster.Get();
    UColdSteelStatusModel* Model=RewardModel.Get();
    UWorld* World=GetWorld();
    if(!Shooter||!Model||!World)return;
    ColdSteelAuthority::FScope Scope(Model);

    const FVector Zenith(Center.X,Center.Y,SkyZ);
    // Start Verdict column right inside the sealed dark storm-eye core (M_TJ_VerdictBeam feathers top 4..24% cleanly!)
    const FVector ColumnTop(Center.X,Center.Y,SkyZ-12.f);
    SpawnReplicatedJudgmentColumn(ColumnTop,Center+FVector(0,0,8.f),.62f,.52f,2.75f);
    for(int32 I=0;I<4;++I)
    {
        const float A0=float(I)*HALF_PI;
        const float A1=A0+PI*.65f;
        const FVector TopOff(FMath::Cos(A0)*92.f,FMath::Sin(A0)*92.f,-32.f);
        const FVector BotOff(FMath::Cos(A1)*135.f,FMath::Sin(A1)*135.f,10.f);
        SpawnReplicatedArc(Zenith+TopOff,Center+BotOff,.58f,.40f,1.50f,94.f,I==0);
    }
    UWardBreakableGlass::BreakInRadius(World,Center,CastSnapshot.Radius,Shooter);

    TArray<AActor*> Enemies=GatherEnemiesInZone(CastSnapshot.Radius);
    if(Enemies.Num()>=2)Rewards.bMultiHit=true;
    const float TotalMagicPen=FMath::Clamp(CastSnapshot.MagicPenetration+CastSnapshot.VerdictMagicPenetration,0.f,.95f);

    for(AActor* Target:Enemies)
    {
        const float Dist2D=FVector::Dist2D(Center,Target->GetActorLocation());
        const bool bInner=Dist2D<=CastSnapshot.InnerRadius;
        auto* Status=UCombatStatusFormula::GetOrAdd(Target);
        const int32 PriorStacks=Status?Status->ElectrifiedCount():0;
        const int32 CappedStacks=FMath::Min(PriorStacks,CastSnapshot.DetonationMaxStacks);
        const float DetonationMul=1.f+float(CappedStacks)*CastSnapshot.DetonationBonusPerStack;
        const float ZoneRatio=bInner?1.f:CastSnapshot.OuterDamageRatio;
        const float RawDamage=FMath::FloorToFloat(CastSnapshot.VerdictDamage*ZoneRatio*DetonationMul);
        const float Toughness=bInner?CastSnapshot.VerdictToughness:(CastSnapshot.VerdictToughness*.65f);

        bool bKilled=false;
        if(Model->ApplyThunderJudgmentHit(Shooter,Target,Zenith,CastSnapshot,RawDamage,Toughness,
            CastSnapshot.VerdictCriticalChance,TotalMagicPen,Rewards,true,&bKilled))
        {
            if(PriorStacks>0)++Rewards.DetonationTriggers;
            if(bKilled)
            {
                TryGrantReflux(1);
                continue;
            }
            if(bInner&&CastSnapshot.VerdictStunSeconds>0.f&&!CombatControl::IsImmune(Target))
            {
                if(auto* C=Target->FindComponentByClass<UMonsterCombatComponent>())
                    C->ReceiveStun(Shooter,CastSnapshot.VerdictStunSeconds,0.f);
                if(Status)Status->AddStunWithExtension(CastSnapshot.VerdictStunSeconds,CastSnapshot.StunExtensionSeconds);
            }
            if(Status&&!Status->IsImmune())
            {
                if(CastSnapshot.VerdictShredRatio>0.f&&CastSnapshot.VerdictShredSeconds>0.f)
                    Status->AddMagicResistanceShred(CastSnapshot.VerdictShredRatio,CastSnapshot.VerdictShredSeconds);
                if(CastSnapshot.bHammerConductionRune)
                    Status->AddRuneMagicVulnerability(.10f,10.f);
                if(PriorStacks>0)
                {
                    Status->ConsumeElectrified(CastSnapshot.OverloadRetainedStacks);
                    if(PriorStacks>=CastSnapshot.DetonationOverloadThreshold)
                        TriggerOverload(Target,Model);
                }
            }
            if(auto* Electric=Shooter->FindComponentByClass<UFPSElectricMagicComponent>())
                Electric->TryTriggerStormResonance(Target);
        }
    }

    if(CastSnapshot.bGuanLeiAnchor&&AnchorHammer.IsValid()&&AnchorHammer->IsGrounded())
    {
        AnchorHammer->EmpowerByJudgment(
            CastSnapshot.GuanLeiShockwaveRadius,
            CastSnapshot.GuanLeiShockwaveMultiplier,
            CastSnapshot.GuanLeiShockwaveToughness,
            CastSnapshot.GuanLeiEmpowerSeconds,
            CastSnapshot.GuanLeiRecallMultiplier,
            CastSnapshot.GuanLeiRecallElectrifyStacks,
            CastSnapshot.GuanLeiFreeHeavySeconds);
    }
}

void AFPSThunderJudgmentZone::StepCoreTickAuthority(int32 TickIndex)
{
    if(!HasAuthority()||!CastSnapshot.bEternalCore)return;
    APawn* Shooter=Caster.Get();
    UColdSteelStatusModel* Model=RewardModel.Get();
    if(!Shooter||!Model)return;
    ColdSteelAuthority::FScope Scope(Model);

    TArray<AActor*> Enemies=GatherEnemiesInZone(CastSnapshot.Radius);
    if(Enemies.IsEmpty())return;

    if(CastSnapshot.CorePullCM>0.f)
    {
        for(AActor* Target:Enemies)
        {
            const auto* S=Target->FindComponentByClass<UCombatStatusFormula>();
            if(S&&S->IsImmune())continue;
            if(FVector::Dist2D(Center,Target->GetActorLocation())<=95.f)continue;
            if(auto* C=Target->FindComponentByClass<UMonsterCombatComponent>())
                C->ReceiveFormationPull(Shooter,Center,CastSnapshot.CorePullCM);
        }
    }

    Enemies.Sort([this](const AActor& A,const AActor& B)
    {return FVector::DistSquared2D(Center,A.GetActorLocation())<FVector::DistSquared2D(Center,B.GetActorLocation());});

    const FVector CorePos=SingularityPosition(true);
    const int32 ArcCount=FMath::Min(CastSnapshot.CoreMaxArcTargets,Enemies.Num());
    const float ArcDamage=FMath::FloorToFloat(CastSnapshot.BarrageDamage*CastSnapshot.CoreArcBarrageRatio);
    for(int32 I=0;I<ArcCount;++I)
    {
        AActor* Target=Enemies[I];
        SpawnReplicatedArc(CorePos,Target->GetActorLocation()+FVector(0,0,50.f),.24f,.18f,.74f,72.f,true);
        bool bKilled=false;
        if(Model->ApplyThunderJudgmentHit(Shooter,Target,CorePos,CastSnapshot,ArcDamage,0.f,
            CastSnapshot.CriticalChance,CastSnapshot.MagicPenetration,Rewards,true,&bKilled))
        {
            if(bKilled){TryGrantReflux(1);continue;}
            if(auto* S=UCombatStatusFormula::GetOrAdd(Target);S&&!S->IsImmune()&&CastSnapshot.CoreArcElectrifyStacks>0)
            {
                if(S->AddElectrified(RollElectrifyStacks(CastSnapshot,CastSnapshot.CoreArcElectrifyStacks),CastSnapshot.ElectrifyDuration,
                    CastSnapshot.OverloadStacks,CastSnapshot.ElectricBonusPerStack,CastSnapshot.OverloadRetainedStacks))
                    TriggerOverload(Target,Model);
            }
            if(auto* Electric=Shooter->FindComponentByClass<UFPSElectricMagicComponent>())
                Electric->TryTriggerStormResonance(Target);
        }
    }
    if(ArcCount>=2)Rewards.bMultiHit=true;
    (void)TickIndex;
}

void AFPSThunderJudgmentZone::StepCoreCollapseAuthority()
{
    if(!HasAuthority()||bCoreCollapseFired||!CastSnapshot.bEternalCore)return;
    bCoreCollapseFired=true;
    APawn* Shooter=Caster.Get();
    UColdSteelStatusModel* Model=RewardModel.Get();
    if(!Shooter||!Model)return;
    ColdSteelAuthority::FScope Scope(Model);

    const FVector CorePos=SingularityPosition(true);
    SpawnReplicatedJudgmentColumn(FVector(Center.X,Center.Y,SkyZ),Center+FVector(0,0,8.f),.38f,.35f,1.85f);

    TArray<AActor*> Enemies=GatherEnemiesInZone(CastSnapshot.Radius);
    if(Enemies.Num()>=2)Rewards.bMultiHit=true;
    const float TotalMagicPen=FMath::Clamp(CastSnapshot.MagicPenetration+CastSnapshot.VerdictMagicPenetration,0.f,.95f);
    const float CollapseInnerR=FMath::Min(CastSnapshot.Radius,CastSnapshot.InnerRadius*1.10f);
    for(AActor* Target:Enemies)
    {
        const bool bInner=FVector::Dist2D(Center,Target->GetActorLocation())<=CollapseInnerR;
        const float RawDamage=FMath::FloorToFloat(CastSnapshot.VerdictDamage*CastSnapshot.CoreCollapseVerdictRatio*(bInner?1.f:CastSnapshot.OuterDamageRatio));
        bool bKilled=false;
        if(Model->ApplyThunderJudgmentHit(Shooter,Target,CorePos,CastSnapshot,RawDamage,CastSnapshot.CoreCollapseToughness,
            CastSnapshot.VerdictCriticalChance,TotalMagicPen,Rewards,true,&bKilled))
        {
            if(bKilled){TryGrantReflux(1);continue;}
            if(CastSnapshot.bHammerConductionRune)
                if(auto* S=UCombatStatusFormula::GetOrAdd(Target);S&&!S->IsImmune())
                    S->AddRuneMagicVulnerability(.10f,10.f);
            if(auto* Electric=Shooter->FindComponentByClass<UFPSElectricMagicComponent>())
                Electric->TryTriggerStormResonance(Target);
        }
    }
}

void AFPSThunderJudgmentZone::Tick(float Delta)
{
    Super::Tick(Delta);
    if(!HasAuthority()&&bNetActivated&&!bActivated)
    {
        Caster=NetCaster;
        CastSnapshot=NetCast;
        Center=NetCenter;
        Normal=NetNormal;
        AnchorHammer=NetAnchorHammer;
        SetActorLocation(Center);
        bActivated=true;
        Age=FMath::Max(0.f,float(Clock()-NetStartedAt));
        BuildClientVisuals();
    }
    if(!bActivated)return;

    Age=HasAuthority()?(Age+Delta):FMath::Max(Age+Delta,float(Clock()-NetStartedAt));

    if(HasAuthority())
    {
        if(!bWebApplied&&Age>=.04f)StepWebAuthority();

        while(WavesFired<CastSnapshot.WaveCount)
        {
            const float WaveAt=CastSnapshot.WarningSeconds+float(WavesFired)*CastSnapshot.WaveIntervalSeconds;
            if(Age<WaveAt)break;
            StepBarrageWaveAuthority(WavesFired);
            ++WavesFired;
        }

        const float VerdictAt=CastSnapshot.VerdictTime();
        if(!bVerdictFired&&Age>=VerdictAt)StepVerdictAuthority();

        if(CastSnapshot.bEternalCore&&bVerdictFired&&!bCoreCollapseFired)
        {
            const float CoreEnd=CastSnapshot.CoreEndTime();
            const float TickStep=FMath::Max(.25f,CastSnapshot.CoreTickSeconds);
            const int32 MaxTicks=FMath::Max(1,FMath::FloorToInt(CastSnapshot.CoreDuration/TickStep));
            while(CoreTicksFired<MaxTicks)
            {
                const float TickAt=VerdictAt+float(CoreTicksFired+1)*TickStep;
                if(TickAt>CoreEnd+KINDA_SMALL_NUMBER||Age<TickAt)break;
                StepCoreTickAuthority(CoreTicksFired);
                ++CoreTicksFired;
            }
            if(Age>=CoreEnd)StepCoreCollapseAuthority();
        }

        if(!bFinished&&Age>=CastSnapshot.GameplayEndTime())Finish();
    }

    UpdateClientVisuals(Delta);

    if(Age>=CastSnapshot.TotalLifeTime())
    {
        Finish();
        if(HasAuthority())Destroy();
    }
}

void AFPSThunderJudgmentZone::Finish()
{
    if(bFinished)return;
    bFinished=true;
    if(HasAuthority())
    {
        auto Batch=MoveTemp(Rewards);Rewards={};
        auto* Model=RewardModel.Get();RewardModel.Reset();
        const auto* Health=Caster.IsValid()?Caster->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
        if(Model&&(!Health||!Health->IsDead()))
        {
            ColdSteelAuthority::FScope Scope(Model);
            Model->FinishThunderJudgmentCast(Batch);
        }
    }
}

void AFPSThunderJudgmentZone::FinishForRemoval()
{
    if(HasAuthority()&&bActivated)Finish();
}

void AFPSThunderJudgmentZone::EndPlay(EEndPlayReason::Type Reason)
{
    Finish();
    if(EternalCoreHumAudio)
    {
        EternalCoreHumAudio->Stop();
        EternalCoreHumAudio->DestroyComponent();
        EternalCoreHumAudio=nullptr;
    }
    for(auto& Arc:LocalArcs)if(Arc.IsValid())Arc->Destroy();
    LocalArcs.Reset();
    if(CloudFX){CloudFX->DestroyComponent();CloudFX=nullptr;}
    if(PrisonAtmoFX){PrisonAtmoFX->DestroyComponent();PrisonAtmoFX=nullptr;}
    if(GroundSigilDecal){GroundSigilDecal->DestroyComponent();GroundSigilDecal=nullptr;GroundSigilMID=nullptr;}
    if(ScorchCraterDecal){ScorchCraterDecal->DestroyComponent();ScorchCraterDecal=nullptr;ScorchCraterMID=nullptr;}
    if(SkyVortexDisc){SkyVortexDisc->DestroyComponent();SkyVortexDisc=nullptr;SkyVortexMID=nullptr;}
    for(auto& C:PylonMeshes)if(C)C->DestroyComponent();
    PylonMeshes.Reset();
    PylonBasaltMIDs.Reset();
    PylonBronzeMIDs.Reset();
    PylonCrystalMIDs.Reset();
    for(auto& C:CrownRingMeshes)if(C)C->DestroyComponent();
    CrownRingMeshes.Reset();
    if(RubbleISM){RubbleISM->DestroyComponent();RubbleISM=nullptr;RubbleMID=nullptr;}
    if(SingularityMesh){SingularityMesh->DestroyComponent();SingularityMesh=nullptr;SingularityMID=nullptr;}
    if(SingularityRingA){SingularityRingA->DestroyComponent();SingularityRingA=nullptr;SingularityRingAMID=nullptr;}
    if(SingularityRingB){SingularityRingB->DestroyComponent();SingularityRingB=nullptr;SingularityRingBMID=nullptr;}
    if(ShockwaveMesh){ShockwaveMesh->DestroyComponent();ShockwaveMesh=nullptr;ShockwaveMID=nullptr;}
    if(FlashLight){FlashLight->DestroyComponent();FlashLight=nullptr;}
    Super::EndPlay(Reason);
}
