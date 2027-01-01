#include "FPSBlizzardZone.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "FPSFrostSurfaceMesh.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Combat/CombatStatusFormula.h"
#include "BlizzardEnvironment.h"
#include "FireMagicArea.h"
#include "HolyLightTargets.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Components/SceneComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Particles/ParticleSystem.h"
#include "Particles/ParticleSystemComponent.h"
#include "Net/UnrealNetwork.h"
#include "NetCastUtils.h"

namespace
{
constexpr float SpirePlungeSeconds=.22f;
constexpr float SpireHoldSeconds=.20f;
constexpr float SpireFadeSeconds=.36f;
constexpr int32 MaxConcurrentSpires=4;
}

// 组件预热与远端副本自载共用同一张资产清单（顺序固定——InitializeZone 按下标取用）。
const TCHAR* const* AFPSBlizzardZone::ZoneAssetPaths()
{
    // 2026-11-28：升级为 TyphoonV6 旋转台风眼云幕（保持整片圆形区域判定）并追加风眼冰陨巨型冰棱柱复用资产。
    static const TCHAR* Paths[AssetCount]={
        TEXT("/Game/Skills/Blizzard/TyphoonV6/NS_BlizzardTyphoonCloud.NS_BlizzardTyphoonCloud"),
        TEXT("/Game/Skills/Blizzard/IndoorV5/NS_BlizzardPrecipitation.NS_BlizzardPrecipitation"),
        TEXT("/Game/Skills/Blizzard/IndoorV5/NS_BlizzardBoundaryMist.NS_BlizzardBoundaryMist"),
        TEXT("/Game/Skills/Blizzard/ChargedV3/M_BlizzardIceHeart.M_BlizzardIceHeart"),
        TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard"),
        TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_01.SM_IceSpike_01"),
        TEXT("/Game/Skills/Blizzard/ChargedV3/M_BlizzardIceShell.M_BlizzardIceShell"),
        TEXT("/Game/Skills/Blizzard/IndoorV5/M_BlizzardGroundFrost.M_BlizzardGroundFrost"),
        TEXT("/Game/Skills/IceWall/BlockV1/S_IceWallCast.S_IceWallCast"),
        TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact"),
        TEXT("/Game/Skills/Blizzard/StormV2/S_BlizzardIceLanding.S_BlizzardIceLanding"),
        TEXT("/Game/Skills/StormClouds/RollingV1/NS_BlizzardGatherCloud.NS_BlizzardGatherCloud"),
        TEXT("/Game/Skills/Blizzard/IndoorV5/M_BlizzardAimPreview.M_BlizzardAimPreview"),
        TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_02.SM_IceSpike_02"),
        TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_03.SM_IceSpike_03"),
        TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact"),
        FrostSurfaceMesh::SheetMaterialPath,
        TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_01.SM_AZ_GlacierSpire_01"),
        FrostSurfaceMesh::SpireMaterialPath,
        FrostSurfaceMesh::SpireShellMaterialPath,
        FrostSurfaceMesh::ShockRingMaterialPath,
        FrostSurfaceMesh::BurstWavePath,
        TEXT("/Game/Skills/Blizzard/TyphoonV6/M_BlizzardEyeSigil.M_BlizzardEyeSigil"),
        TEXT("/Engine/BasicShapes/Plane.Plane")};
    return Paths;
}
bool AFPSBlizzardZone::HasBasicAssets(const TArray<TObjectPtr<UObject>>& Assets)
{
    return Assets.Num()==AssetCount&&(Cast<UNiagaraSystem>(Assets[1])||Cast<UNiagaraSystem>(Assets[2])||Cast<UMaterialInterface>(Assets[7]));
}

AFPSBlizzardZone::AFPSBlizzardZone()
{
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickGroup=TG_PostUpdateWork;
    // 联机：服务端权威生成与伤害结算；远端副本按 NetCast/NetCenter 自建表现壳。
    bReplicates=true;
    RootComponent=CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}
void AFPSBlizzardZone::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSBlizzardZone,NetCaster);
    DOREPLIFETIME(AFPSBlizzardZone,NetCast);
    DOREPLIFETIME(AFPSBlizzardZone,NetCenter);
    DOREPLIFETIME(AFPSBlizzardZone,NetNormal);
    DOREPLIFETIME(AFPSBlizzardZone,NetAxis);
    DOREPLIFETIME(AFPSBlizzardZone,NetCloudHeight);
    DOREPLIFETIME(AFPSBlizzardZone,NetCloudThickness);
    DOREPLIFETIME(AFPSBlizzardZone,NetRoomCells);
    DOREPLIFETIME(AFPSBlizzardZone,NetSpireStrikes);
    DOREPLIFETIME(AFPSBlizzardZone,NetHailBurst);
    DOREPLIFETIME(AFPSBlizzardZone,NetSigilColorSeed);
    DOREPLIFETIME(AFPSBlizzardZone,NetStartedAt);
    DOREPLIFETIME(AFPSBlizzardZone,bNetFinished);
    DOREPLIFETIME(AFPSBlizzardZone,bNetActivated);
}
bool AFPSBlizzardZone::InitializeZone(APawn* Shooter,const FBlizzardCast& Spell,const FVector& Point,const FVector& Normal,const FVector& LongAxis,const TArray<TObjectPtr<UObject>>& Assets)
{
    if((HasAuthority()&&!Shooter)||!HasBasicAssets(Assets))return false;
    CachedAssets=Assets;
    HitSound=Cast<USoundBase>(Assets[9]);
    LandingSound=Cast<USoundBase>(Assets[10]);
    Caster=Shooter;CastSnapshot=Spell;Center=Point;SurfaceNormal=FVector::UpVector;AxisX=FVector::VectorPlaneProject(LongAxis,SurfaceNormal).GetSafeNormal();AxisY=FVector::CrossProduct(SurfaceNormal,AxisX).GetSafeNormal();
    Random.Initialize(int32(GetUniqueID()));
    NextSpireAt=.70f;
    // 联机：权威侧把表现所需的口径写进复制态。
    if(HasAuthority())
    {
        RewardModel=NetCast::AuthorityModel(Shooter,GetGameInstance());
        NetCaster=Shooter;NetCast=Spell;NetCenter=Center;NetNormal=SurfaceNormal;NetAxis=AxisX;
        NetSigilColorSeed=Random.FRandRange(0.f,97.f);
        UpdateCloudClearance(true);
    }
    else {CloudHeight=NetCloudHeight;CloudThickness=NetCloudThickness;}
    if(NetRoomCells.Num()!=BlizzardEnvironment::VolumeCellCount||NetRoomCells[12].Z<=0)return false;
    if(GetNetMode()==NM_DedicatedServer)return true;
    auto MakeFX=[&](int32 Index)
    {
        if(!Cast<UNiagaraSystem>(Assets[Index]))return static_cast<UNiagaraComponent*>(nullptr);
        auto* FX=UNiagaraFunctionLibrary::SpawnSystemAttached(Cast<UNiagaraSystem>(Assets[Index]),RootComponent,NAME_None,FVector::ZeroVector,FRotator::ZeroRotator,EAttachLocation::KeepRelativeOffset,false,false);
        if(FX)
        {
            FX->SetAbsolute(false,true,true);FX->SetVariablePosition(TEXT("User.CurrentPosition"),Center);
            FX->SetVariableVec3(TEXT("User.Side"),AxisX);FX->SetVariableVec3(TEXT("User.Up"),AxisY);FX->SetVariableVec3(TEXT("User.SurfaceNormal"),SurfaceNormal);
            FX->SetVariableFloat(TEXT("User.RadiusX"),CastSnapshot.RadiusX);FX->SetVariableFloat(TEXT("User.RadiusY"),CastSnapshot.RadiusY);FX->SetVariableFloat(TEXT("User.CloudHeight"),CloudHeight);
            FX->SetVariableFloat(TEXT("User.StormDuration"),FMath::Max(0.f,CastSnapshot.Duration-Age));
            if(Index==0){FX->SetVariableFloat(TEXT("User.StormDuration"),FMath::Max(0.f,CastSnapshot.Duration-Age));FX->SetVariableFloat(TEXT("User.CloudEmission"),1.f);FX->SetVariableFloat(TEXT("User.CloudThickness"),CloudThickness);}
            const float R=FMath::Max(CastSnapshot.RadiusX,CastSnapshot.RadiusY)*(Index==0?1.75f:1.f)+150;
            const float Height=BlizzardEnvironment::VerticalReach(CastSnapshot.RadiusY);
            FX->SetSystemFixedBounds(FBox(FVector(-R,-R,-Height-200),FVector(R,R,Height*2.f+200)));
            FX->AddTickPrerequisiteActor(this);FX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
        }
        return FX;
    };
    VisualLayers.SetNum(BlizzardEnvironment::MaxLayers);
    if(FrostSurface){FrostSurface->DestroyComponent();FrostSurface=nullptr;FrostSurfaceMID=nullptr;}
    if(TyphoonEyeSigil){TyphoonEyeSigil->DestroyComponent();TyphoonEyeSigil=nullptr;TyphoonEyeSigilMID=nullptr;}
    for(auto& Layer:VisualLayers)
    {
        Layer.Cloud=MakeFX(0);Layer.Snow=MakeFX(1);Layer.Mist=MakeFX(2);
        Layer.Frost=NewObject<UDecalComponent>(this);Layer.Frost->SetupAttachment(RootComponent);Layer.Frost->RegisterComponent();
        Layer.Frost->SetWorldLocation(Center+SurfaceNormal*8);Layer.Frost->SetWorldRotation(FRotationMatrix::MakeFromXZ(-SurfaceNormal,AxisY).Rotator());
        Layer.Frost->DecalSize=FVector(BlizzardEnvironment::VerticalReach(CastSnapshot.RadiusY)*2.f+100,CastSnapshot.RadiusX,CastSnapshot.RadiusY);
        Layer.Frost->SetSortOrder(25);
        Layer.Frost->SetDecalMaterial(Cast<UMaterialInterface>(Assets[7]));Layer.FrostMaterial=Layer.Frost->CreateDynamicMaterialInstance();
        Layer.Frost->SetVisibility(false);
    }
    if(Assets.IsValidIndex(16))
        if(auto* SheetMat=Cast<UMaterialInterface>(Assets[16]))
        {
            FrostSurface=FrostSurfaceMesh::BuildConformingDisc(this,RootComponent,Shooter,Center,AxisX,CastSnapshot.RadiusX,CastSnapshot.RadiusY,SheetMat,FrostSurfaceMID,56,14,true,3.8f);
            if(FrostSurfaceMID)
            {
                FrostSurfaceMID->SetScalarParameterValue(TEXT("RevealRadius"),1.25f);
                FrostSurfaceMID->SetScalarParameterValue(TEXT("FrostDensity"),.82f);
                FrostSurfaceMID->SetScalarParameterValue(TEXT("EmissiveBoost"),.08f);
                FrostSurfaceMID->SetScalarParameterValue(TEXT("Fade"),0.f);
            }
            if(FrostSurface)FrostSurface->SetVisibility(false);
        }
    // ArcaneV3 3-layer counter-rotating typhoon-eye magic circle (replaces thin ring on 风眼冰陨 capstone).
    if(CastSnapshot.bEyeOfStormCore&&Assets.IsValidIndex(22)&&Assets.IsValidIndex(23))
        if(auto* SigilMat=Cast<UMaterialInterface>(Assets[22]))
            if(auto* PlaneMesh=Cast<UStaticMesh>(Assets[23]))
            {
                TyphoonEyeSigil=NewObject<UStaticMeshComponent>(this,TEXT("TyphoonEyeSigil"));
                AddInstanceComponent(TyphoonEyeSigil);
                TyphoonEyeSigil->SetupAttachment(RootComponent);
                TyphoonEyeSigil->SetStaticMesh(PlaneMesh);
                TyphoonEyeSigil->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                TyphoonEyeSigil->SetGenerateOverlapEvents(false);
                TyphoonEyeSigil->SetCastShadow(false);
                TyphoonEyeSigil->SetCanEverAffectNavigation(false);
                TyphoonEyeSigil->SetReceivesDecals(false);
                TyphoonEyeSigil->SetTranslucentSortPriority(2);
                TyphoonEyeSigilMID=UMaterialInstanceDynamic::Create(SigilMat,this);
                TyphoonEyeSigil->SetMaterial(0,TyphoonEyeSigilMID?static_cast<UMaterialInterface*>(TyphoonEyeSigilMID):SigilMat);
                // Unit BasicShapes/Plane has half-extent 50 cm; suspend at lower mouth of the typhoon eye (1.02*Thickness below top)
                // so first-person ground view sees the entire glowing rune circle cleanly beneath the storm belly while high view frames the eye.
                const float SigilScale=FMath::Max(1.05f,FMath::Min(CastSnapshot.RadiusX,CastSnapshot.RadiusY)*.62f/50.f);
                const float EyeZ=FMath::Max(160.f,CloudHeight-CloudThickness*1.02f);
                TyphoonEyeSigil->SetWorldLocationAndRotation(Center+SurfaceNormal*EyeZ,FRotator::ZeroRotator);
                TyphoonEyeSigil->SetWorldScale3D(FVector(SigilScale,SigilScale,1.f));
                TyphoonEyeSigil->RegisterComponent();
                TyphoonEyeSigil->SetVisibility(false);
                if(TyphoonEyeSigilMID)
                {
                    TyphoonEyeSigilMID->SetScalarParameterValue(TEXT("Progress"),0.f);
                    TyphoonEyeSigilMID->SetScalarParameterValue(TEXT("Fade"),0.f);
                    TyphoonEyeSigilMID->SetScalarParameterValue(TEXT("SpirePulse"),0.f);
                    TyphoonEyeSigilMID->SetScalarParameterValue(TEXT("ColorSeed"),NetSigilColorSeed);
                }
            }
    auto MakeMesh=[&](const FString& Name,int32 MeshIndex,int32 MaterialIndex,int32 Count)
    {
        auto* Mesh=NewObject<UInstancedStaticMeshComponent>(this,FName(*Name));AddInstanceComponent(Mesh);Mesh->SetupAttachment(RootComponent);Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetGenerateOverlapEvents(false);
        Mesh->SetStaticMesh(Cast<UStaticMesh>(Assets[MeshIndex]));Mesh->SetMaterial(0,Cast<UMaterialInterface>(Assets[MaterialIndex]));Mesh->SetCastShadow(false);Mesh->SetCanEverAffectNavigation(false);Mesh->SetReceivesDecals(false);Mesh->RegisterComponent();
        for(int32 I=0;I<Count;++I)Mesh->AddInstance(FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector));
        return Mesh;
    };
    bHasIce=Assets[3]&&Assets[4]&&Assets[5]&&Assets[6]&&Assets[13]&&Assets[14];
    if(bHasIce)
    {
    Hail=MakeMesh(TEXT("IceFragments"),4,3,24);
    FragmentMeshLength=FMath::Max(1.f,float(Hail->GetStaticMesh()->GetBounds().BoxExtent.GetMax()*2));
    for(int32 V=0;V<3;++V)
    {
        const int32 Index=V==0?5:12+V;
        SpikeHearts.Add(MakeMesh(FString::Printf(TEXT("IceHeart%d"),V),Index,3,8));
        SpikeShells.Add(MakeMesh(FString::Printf(TEXT("IceShell%d"),V),Index,6,8));
    }
    Spikes=SpikeHearts[0];
    }
    if(auto* Template=Cast<UParticleSystem>(Assets[15]))
    {
        // Owned, reusable components: frequent hail impacts never allocate actors
        // or steal a pooled component from another spell's AutoRelease pool.
        for(int32 I=0;I<3;++I)
        {
            auto* FX=NewObject<UParticleSystemComponent>(this);
            AddInstanceComponent(FX);FX->SetupAttachment(RootComponent);
            FX->bAutoActivate=false;FX->bAutoDestroy=false;
            FX->SetTemplate(Template);FX->SetCastShadow(false);
            FX->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            FX->SetCanEverAffectNavigation(false);FX->RegisterComponent();
            ShatterPool.Add(FX);
        }
    }
    return VisualLayers[0].Snow||VisualLayers[0].Mist||VisualLayers[0].FrostMaterial;
}
void AFPSBlizzardZone::ActivateZone()
{
    const auto* GS=GetWorld()->GetGameState();
    NetStartedAt=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
    bActivated=true;bNetActivated=true;UpdatePresentation(0);
    ForceNetUpdate();
    DamageTick();NextDamage=CastSnapshot.TickSeconds;
}
void AFPSBlizzardZone::TryGrantReflux(int32 Count)
{
    if(!HasAuthority()||Count<=0||CastSnapshot.RefluxMaxTriggers<=0)return;
    auto* Model=RewardModel.Get();if(!Model)return;
    const int32 Remaining=FMath::Max(0,CastSnapshot.RefluxMaxTriggers-RefluxTriggeredCount);
    const int32 Grant=FMath::Min(Count,Remaining);
    if(Grant<=0)return;
    RefluxTriggeredCount+=Grant;
    Model->ApplyBlizzardReflux(CastSnapshot.RefluxCooldownSeconds*Grant,CastSnapshot.RefluxManaAmount*Grant);
}
void AFPSBlizzardZone::DamageTick()
{
    if(!HasAuthority())return; // 伤害结算只在权威端
    auto* Shooter=Caster.Get();auto* Model=RewardModel.Get();if(!Shooter||!Model)return;
    FCollisionObjectQueryParams Objects;Objects.AddObjectTypesToQuery(ECC_Pawn);Objects.AddObjectTypesToQuery(ECC_WorldDynamic);Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BlizzardOverlap),false,Shooter);TArray<FOverlapResult> Overlaps;
    const float Height=BlizzardEnvironment::VerticalReach(CastSnapshot.RadiusY);
    const FQuat Orientation=FRotationMatrix::MakeFromX(AxisX).ToQuat();
    GetWorld()->OverlapMultiByObjectType(Overlaps,Center,Orientation,Objects,
        FCollisionShape::MakeBox(FVector(CastSnapshot.RadiusX,CastSnapshot.RadiusY,Height)),Query);
    TArray<FVector,TInlineAllocator<3>> Origins;BlizzardEnvironment::SightOrigins(Shooter,Center,Origins);
    TSet<AActor*> Seen;int32 Hits=0,AudibleHits=0,RefluxTriggers=0;
    for(const auto& Overlap:Overlaps)
    {
        AActor* Target=Overlap.GetActor();if(!IsValid(Target)||Target==Shooter||Seen.Contains(Target))continue;Seen.Add(Target);
        auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();if(UnknownSpell::IsCaster(Shooter)?!UnknownSpell::IsTarget(Shooter,Target):(!Combat||Combat->IsDead()||RangedAttackQuery::IsFriendlyUnit(Shooter,Target)))continue;
        // Full-circle 3D volume judgment (including beneath the typhoon eye).
        if(!BlizzardEnvironment::VolumeExposure(Shooter,Target,Center,AxisX,CastSnapshot.RadiusX,CastSnapshot.RadiusY,Origins))continue;
        const int32 Before=Rewards.Hits;
        bool bCritical=false,bFreezeOrKill=false;
        if(Model->ApplyBlizzardHit(Shooter,Target,CastSnapshot,Rewards,&bCritical,&bFreezeOrKill))
        {
            ++AudibleHits;
            if(bFreezeOrKill)++RefluxTriggers;
            // 重雹砸落: critical hit triggers a local 2.4 m hail burst splash.
            if(bCritical&&CastSnapshot.HailBurstDamageRatio>0.f&&CastSnapshot.HailBurstRadiusCM>0.f)
            {
                const FVector BurstPoint=Target->GetActorLocation();
                int32 BurstReflux=0;
                Model->ApplyBlizzardHailBurst(Shooter,Target,BurstPoint,CastSnapshot,Rewards,BurstReflux);
                RefluxTriggers+=BurstReflux;
                NetHailBurst.Sequence=++HailBurstSequenceCounter;
                NetHailBurst.Point=BurstPoint;
                ForceNetUpdate();
                if(GetNetMode()!=NM_DedicatedServer)PlayHailBurstFX(BurstPoint);
            }
            // 风眼冰陨: gentle centripetal typhoon pull on ordinary & toughness-broken monsters.
            if(CastSnapshot.bEyeOfStormCore&&CastSnapshot.EyePullCM>0.f&&Combat&&!Combat->IsDead())
            {
                const auto* Status=Target->FindComponentByClass<UCombatStatusFormula>();
                if((!Status||!Status->IsImmune())&&FVector::Dist2D(Center,Target->GetActorLocation())>75.f)
                    Combat->ReceiveFormationPull(Shooter,Center,CastSnapshot.EyePullCM);
            }
        }
        Hits+=Rewards.Hits-Before;
    }
    if(RefluxTriggers>0)TryGrantReflux(RefluxTriggers);
    Rewards.bMultiHit|=Hits>=2;
    if(AudibleHits>0&&HitSound)ColdSteelSpatialAudio::PlayAtLocation(this, HitSound, Center, EColdSteelAudioTier::SkillAndMagic, .45f);
}
void AFPSBlizzardZone::SpawnEyeSpireAuthority()
{
    if(!HasAuthority()||bFinished||!CastSnapshot.bEyeOfStormCore)return;
    auto* Shooter=Caster.Get();if(!Shooter)return;
    // Choose highest-priority living exposed target inside the circular storm, or fall back to an eye-region ground point.
    FCollisionObjectQueryParams Objects;Objects.AddObjectTypesToQuery(ECC_Pawn);Objects.AddObjectTypesToQuery(ECC_WorldDynamic);Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BlizzardSpireTarget),false,Shooter);TArray<FOverlapResult> Overlaps;
    const float Height=BlizzardEnvironment::VerticalReach(CastSnapshot.RadiusY);
    const FQuat Orientation=FRotationMatrix::MakeFromX(AxisX).ToQuat();
    GetWorld()->OverlapMultiByObjectType(Overlaps,Center,Orientation,Objects,
        FCollisionShape::MakeBox(FVector(CastSnapshot.RadiusX,CastSnapshot.RadiusY,Height)),Query);
    TArray<FVector,TInlineAllocator<3>> Origins;BlizzardEnvironment::SightOrigins(Shooter,Center,Origins);
    TArray<AActor*> Candidates;TSet<AActor*> Seen;
    for(const auto& O:Overlaps)
    {
        AActor* Target=O.GetActor();if(!IsValid(Target)||Target==Shooter||Seen.Contains(Target))continue;Seen.Add(Target);
        auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead()||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))continue;
        if(!BlizzardEnvironment::VolumeExposure(Shooter,Target,Center,AxisX,CastSnapshot.RadiusX,CastSnapshot.RadiusY,Origins))continue;
        Candidates.Add(Target);
    }

    FVector ImpactPoint=Center;
    bool bFoundGround=false;
    if(Candidates.Num()>0)
    {
        AActor* Pick=Candidates[Random.RandRange(0,Candidates.Num()-1)];
        ImpactPoint=Pick->GetActorLocation();
        FHitResult FloorHit;
        if(BlizzardEnvironment::Floor(Shooter,ImpactPoint,90.f,260.f,FloorHit))
            ImpactPoint=FloorHit.ImpactPoint;
        bFoundGround=true;
    }
    else if(NetRoomCells.Num()==BlizzardEnvironment::VolumeCellCount)
    {
        // Dramatic solo/ambient strike right near the typhoon eye rim (0.12R..0.55R)
        const float Angle=Random.FRandRange(0.f,2.f*PI);
        const float DistFrac=Random.FRandRange(.10f,.52f);
        const FVector Probe=Center+(AxisX*FMath::Cos(Angle)*CastSnapshot.RadiusX+AxisY*FMath::Sin(Angle)*CastSnapshot.RadiusY)*DistFrac;
        FHitResult FloorHit;
        if(BlizzardEnvironment::Floor(Shooter,Probe,140.f,240.f,FloorHit))
            ImpactPoint=FloorHit.ImpactPoint;
        else ImpactPoint=Probe;
        bFoundGround=true;
    }
    if(!bFoundGround)return;

    const float EffectiveCloudZ=Center.Z+FMath::Max(360.f,CloudHeight);
    FHitResult RoofHit;
    float StartZ=EffectiveCloudZ;
    if(BlizzardEnvironment::Trace(Shooter,ImpactPoint+FVector(0,0,20.f),FVector(ImpactPoint.X,ImpactPoint.Y,EffectiveCloudZ),RoofHit,true)&&!RoofHit.bStartPenetrating)
        StartZ=FMath::Max(ImpactPoint.Z+260.f,float(RoofHit.ImpactPoint.Z)-20.f);

    FBlizzardSpireNet Ev;
    Ev.Sequence=++SpireSequenceCounter;
    Ev.ImpactPoint=ImpactPoint;
    Ev.StartZ=StartZ;
    Ev.ImpactAge=Age+SpirePlungeSeconds;
    if(NetSpireStrikes.Num()<MaxConcurrentSpires)NetSpireStrikes.Add(Ev);
    else NetSpireStrikes[(Ev.Sequence-1)%MaxConcurrentSpires]=Ev;
    PendingSpireDamages.Add({ImpactPoint,Ev.ImpactAge});
    ForceNetUpdate();
}
void AFPSBlizzardZone::ProcessPendingSpireDamages()
{
    if(!HasAuthority()||PendingSpireDamages.IsEmpty())return;
    auto* Shooter=Caster.Get();auto* Model=RewardModel.Get();
    for(int32 I=PendingSpireDamages.Num()-1;I>=0;--I)
    {
        if(Age<PendingSpireDamages[I].ImpactAge)continue;
        const FVector Point=PendingSpireDamages[I].ImpactPoint;
        PendingSpireDamages.RemoveAtSwap(I);
        if(Shooter&&Model)
        {
            int32 RefluxCount=0;
            const int32 HitCount=Model->ApplyBlizzardSpireStrike(Shooter,Point,CastSnapshot,Rewards,RefluxCount);
            if(HitCount>=2)Rewards.bMultiHit=true;
            if(RefluxCount>0)TryGrantReflux(RefluxCount);
        }
    }
}
void AFPSBlizzardZone::PlayHailBurstFX(const FVector& Point)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    PlayIceShatter(Point+FVector(0,0,40.f),SurfaceNormal,75.f);
    ScatterFragments(Point+FVector(0,0,24.f),SurfaceNormal,0);
    if(HitSound)ColdSteelSpatialAudio::PlayAtLocation(this, HitSound, Point, EColdSteelAudioTier::SkillAndMagic, .65f, Random.FRandRange(1.05f,1.22f));
}
void AFPSBlizzardZone::SyncSpireVisuals(float Delta)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    // Trigger replicated heavyHail crit burst FX on remote clients too.
    if(NetHailBurst.Sequence>LastRenderedHailBurstSeq)
    {
        LastRenderedHailBurstSeq=NetHailBurst.Sequence;
        if(!HasAuthority())PlayHailBurstFX(NetHailBurst.Point);
    }
    // Spawn newly replicated glacier spire strikes.
    UStaticMesh* SpireMesh=CachedAssets.IsValidIndex(17)?Cast<UStaticMesh>(CachedAssets[17]):nullptr;
    UMaterialInterface* CoreMat=CachedAssets.IsValidIndex(18)?Cast<UMaterialInterface>(CachedAssets[18]):(CachedAssets.IsValidIndex(3)?Cast<UMaterialInterface>(CachedAssets[3]):nullptr);
    UMaterialInterface* ShellMat=CachedAssets.IsValidIndex(19)?Cast<UMaterialInterface>(CachedAssets[19]):(CachedAssets.IsValidIndex(6)?Cast<UMaterialInterface>(CachedAssets[6]):nullptr);
    UMaterialInterface* ShockMat=CachedAssets.IsValidIndex(20)?Cast<UMaterialInterface>(CachedAssets[20]):nullptr;
    for(const FBlizzardSpireNet& Ev:NetSpireStrikes)
    {
        if(Ev.Sequence<=0)continue;
        if(Age>Ev.ImpactAge+SpireHoldSeconds+SpireFadeSeconds+.15f)continue;
        bool bKnown=false;
        for(const FSpireVisual& Existing:ActiveSpires)if(Existing.Sequence==Ev.Sequence){bKnown=true;break;}
        if(bKnown)continue;
        // Allocate or recycle an inactive slot.
        int32 Slot=INDEX_NONE;
        for(int32 I=0;I<ActiveSpires.Num();++I)if(!ActiveSpires[I].bActive){Slot=I;break;}
        if(Slot==INDEX_NONE&&ActiveSpires.Num()<MaxConcurrentSpires){Slot=ActiveSpires.AddDefaulted();}
        if(Slot==INDEX_NONE)continue;
        FSpireVisual& V=ActiveSpires[Slot];
        V.Sequence=Ev.Sequence;
        V.ImpactPoint=Ev.ImpactPoint;
        V.StartZ=Ev.StartZ;
        V.ImpactAge=Ev.ImpactAge;
        V.Yaw=Random.FRandRange(0.f,360.f);
        V.bImpacted=Age>=Ev.ImpactAge+.08f; // Skip late-join impact boom if already long passed
        V.bActive=true;
        if(!V.bImpacted)LastSpirePulseAge=Age;
        if(SpireMesh&&CoreMat&&!V.CoreMesh)
        {
            V.CoreMesh=NewObject<UStaticMeshComponent>(this);AddInstanceComponent(V.CoreMesh);V.CoreMesh->SetupAttachment(RootComponent);
            V.CoreMesh->SetStaticMesh(SpireMesh);V.CoreMesh->SetMaterial(0,CoreMat);
            V.CoreMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);V.CoreMesh->SetGenerateOverlapEvents(false);
            V.CoreMesh->SetCastShadow(false);V.CoreMesh->SetCanEverAffectNavigation(false);V.CoreMesh->SetReceivesDecals(false);
            V.CoreMesh->RegisterComponent();
        }
        if(SpireMesh&&ShellMat&&!V.ShellMesh)
        {
            V.ShellMesh=NewObject<UStaticMeshComponent>(this);AddInstanceComponent(V.ShellMesh);V.ShellMesh->SetupAttachment(RootComponent);
            V.ShellMesh->SetStaticMesh(SpireMesh);V.ShellMesh->SetMaterial(0,ShellMat);
            V.ShellMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);V.ShellMesh->SetGenerateOverlapEvents(false);
            V.ShellMesh->SetCastShadow(false);V.ShellMesh->SetCanEverAffectNavigation(false);V.ShellMesh->SetReceivesDecals(false);
            V.ShellMesh->RegisterComponent();
        }
        if(ShockMat&&!V.ShockRing)
        {
            V.ShockRing=FrostSurfaceMesh::BuildShockRing(this,RootComponent,Ev.ImpactPoint+FVector(0,0,4.f),ShockMat,V.ShockRingMID,48);
            if(V.ShockRing)V.ShockRing->SetVisibility(false);
        }
        if(V.CoreMesh)V.CoreMesh->SetVisibility(true);
        if(V.ShellMesh)V.ShellMesh->SetVisibility(true);
        if(V.ShockRing)V.ShockRing->SetVisibility(false);
    }

    // Update all active giant glacier spires (plunge -> impact shockwave -> shatter dissolve).
    const float TotalPost=SpireHoldSeconds+SpireFadeSeconds;
    for(FSpireVisual& V:ActiveSpires)
    {
        if(!V.bActive)continue;
        const float PostAge=Age-V.ImpactAge;
        if(PostAge>=TotalPost)
        {
            V.bActive=false;
            if(V.CoreMesh)V.CoreMesh->SetVisibility(false);
            if(V.ShellMesh)V.ShellMesh->SetVisibility(false);
            if(V.ShockRing)V.ShockRing->SetVisibility(false);
            continue;
        }
        // SM_AZ_GlacierSpire_01 has base at Z=0 and tip at +Z=100 cm; Roll=180 points tip straight down (-Z).
        const float SpireHeight=235.f;
        const float GroundCrownZ=V.ImpactPoint.Z+SpireHeight-25.f;
        const float StartCrownZ=FMath::Max(GroundCrownZ+240.f,V.StartZ);
        const float PlungeT=FMath::Clamp((Age-(V.ImpactAge-SpirePlungeSeconds))/SpirePlungeSeconds,0.f,1.f);
        const float EasedPlunge=PlungeT*PlungeT;
        float CrownZ=FMath::Lerp(StartCrownZ,GroundCrownZ,EasedPlunge);
        float ScaleXY=.78f,ScaleZ=SpireHeight/100.f;
        if(PostAge>SpireHoldSeconds)
        {
            const float FadeT=FMath::Clamp((PostAge-SpireHoldSeconds)/SpireFadeSeconds,0.f,1.f);
            const float Shrink=1.f-FadeT*FadeT;
            ScaleXY*=.45f+.55f*Shrink;
            ScaleZ*=Shrink;
            CrownZ=FMath::Lerp(GroundCrownZ,V.ImpactPoint.Z+18.f,FadeT);
        }
        const FRotator Rot(0.f,V.Yaw,180.f);
        const FVector Pos(V.ImpactPoint.X,V.ImpactPoint.Y,CrownZ);
        if(V.CoreMesh)
        {
            V.CoreMesh->SetWorldLocationAndRotation(Pos,Rot);
            V.CoreMesh->SetWorldScale3D(FVector(ScaleXY*.95f,ScaleXY*.95f,FMath::Max(.01f,ScaleZ*.97f)));
        }
        if(V.ShellMesh)
        {
            V.ShellMesh->SetWorldLocationAndRotation(Pos,Rot);
            V.ShellMesh->SetWorldScale3D(FVector(ScaleXY*1.04f,ScaleXY*1.04f,FMath::Max(.01f,ScaleZ)));
        }
        if(PostAge>=0.f&&!V.bImpacted)
        {
            V.bImpacted=true;
            if(auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
                Fluid->EmitColdImpact(V.ImpactPoint,SurfaceNormal);
            PlayIceShatter(V.ImpactPoint+FVector(0,0,18.f),SurfaceNormal,105.f);
            ScatterFragments(V.ImpactPoint,SurfaceNormal,0);
            ScatterFragments(V.ImpactPoint+FVector(0,0,36.f),SurfaceNormal,0);
            if(LandingSound)
                ColdSteelSpatialAudio::PlayAtLocation(this, LandingSound, V.ImpactPoint, EColdSteelAudioTier::SkillAndMagic, .95f, Random.FRandRange(.74f,.86f));
            if(CachedAssets.IsValidIndex(21))
                if(auto* BurstSys=Cast<UNiagaraSystem>(CachedAssets[21]))
                    if(auto* BurstFX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,BurstSys,V.ImpactPoint+FVector(0,0,12.f),FRotator::ZeroRotator,FVector::OneVector,true,false,ENCPoolMethod::AutoRelease))
                    {
                        BurstFX->SetCastShadow(false);
                        BurstFX->SetVariableFloat(TEXT("User.Radius"),FMath::Max(160.f,CastSnapshot.SpireRadiusCM));
                        BurstFX->Activate(true);
                    }
        }
        if(V.ShockRing&&V.ShockRingMID)
        {
            const float RingDur=.36f;
            if(PostAge>=0.f&&PostAge<RingDur)
            {
                const float RT=FMath::Clamp(PostAge/RingDur,0.f,1.f);
                const float EasedR=1.f-FMath::Pow(1.f-RT,2.2f);
                const float RingScale=FMath::Lerp(.45f,FMath::Max(1.6f,CastSnapshot.SpireRadiusCM*1.06f/100.f),EasedR);
                V.ShockRing->SetWorldLocation(V.ImpactPoint+FVector(0,0,4.f));
                V.ShockRing->SetWorldScale3D(FVector(RingScale,RingScale,FMath::Lerp(.85f,.35f,RT)));
                V.ShockRing->SetVisibility(true);
                V.ShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"),RT);
                V.ShockRingMID->SetScalarParameterValue(TEXT("Fade"),FMath::Clamp(1.f-RT*RT,0.f,1.f));
                V.ShockRingMID->SetScalarParameterValue(TEXT("Intensity"),FMath::Lerp(2.4f,.5f,RT));
            }
            else V.ShockRing->SetVisibility(false);
        }
    }
}
void AFPSBlizzardZone::Finish()
{
    if(bFinished)return;bFinished=true;
    if(HasAuthority())
    {
        bNetFinished=true;ForceNetUpdate();
        auto Batch=MoveTemp(Rewards);Rewards={};
        auto* Model=RewardModel.Get();RewardModel.Reset();
        const auto* Health=Caster.IsValid()?Caster->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
        if(Model&&(!Health||!Health->IsDead()))Model->FinishBlizzardCast(Batch);
    }
}
void AFPSBlizzardZone::FinishForRemoval()
{
    if(HasAuthority()&&bActivated)Finish();
}
void AFPSBlizzardZone::UpdateCloudClearance(bool bForce)
{
    if(!HasAuthority()||(!bForce&&Age<NextCloudProbe))return;
    NextCloudProbe=Age+.5f;
    auto* Shooter=Caster.Get();if(!Shooter)return;
    BlizzardEnvironment::BuildVolumeCells(Shooter,Center,AxisX,CastSnapshot.RadiusX,CastSnapshot.RadiusY,NetRoomCells);
    CloudHeight=BlizzardEnvironment::VerticalReach(CastSnapshot.RadiusY);
    CloudThickness=FMath::Clamp(CloudHeight*.42f,16.f,240.f);
    NetCloudHeight=CloudHeight;NetCloudThickness=CloudThickness;
    bRoomGridDirty=true;
}
void AFPSBlizzardZone::SpawnChunk()
{
    if(!bHasIce||NetRoomCells.Num()!=BlizzardEnvironment::VolumeCellCount)return;
    for(int32 I=0;I<24;++I)if(!Chunks[I].bActive)
    {
        TArray<int32,TInlineAllocator<BlizzardEnvironment::VolumeCellCount>> ActiveCells;
        for(int32 J=0;J<NetRoomCells.Num();++J)if(NetRoomCells[J].Z>0.f)ActiveCells.Add(J);
        if(ActiveCells.IsEmpty())return;
        const int32 Index=ActiveCells[Random.RandRange(0,ActiveCells.Num()-1)],Cell=Index%BlizzardEnvironment::CellCount;
        FVector Room=NetRoomCells[Index];Room.Y=FMath::Min(Room.Y,double(CloudHeight));
        auto& C=Chunks[I];C.FloorZ=Center.Z+Room.X;C.Layer=Index/BlizzardEnvironment::CellCount;
        C.Size=FMath::Min(Random.FRandRange(38.f,64.f),float(Room.Y)*.22f);
        C.Position=Center+BlizzardEnvironment::CellOffset(Cell,CastSnapshot.RadiusX,CastSnapshot.RadiusY,AxisX)+
            AxisX*Random.FRandRange(-.13f,.13f)*CastSnapshot.RadiusX*Room.Z+AxisY*Random.FRandRange(-.13f,.13f)*CastSnapshot.RadiusY*Room.Z;
        C.Position.Z=C.FloorZ+Room.Y-C.Size*.5f-4;
        C.Velocity=-SurfaceNormal*FMath::Min(Random.FRandRange(360,520),float(Room.Y)*2.f);
        C.Age=0;C.Roll=Random.FRandRange(0.f,2*PI);C.bActive=true;C.bFragment=false;break;
    }
}
void AFPSBlizzardZone::ScatterFragments(const FVector& Point,const FVector& Normal,int32 Layer)
{
    if(!bHasIce)return;
    FVector Tangent,Bitangent;Normal.FindBestAxisVectors(Tangent,Bitangent);
    const int32 Wanted=FMath::Clamp(FMath::RoundToInt(2+3*Detail),2,5);
    int32 Count=0;
    for(int32 I=24;I<48&&Count<Wanted;++I)if(!Chunks[I].bActive)
    {
        auto& C=Chunks[I];C.Size=Random.FRandRange(9,18);C.Roll=Random.FRandRange(0.f,2*PI);
        const FVector Outward=Tangent*FMath::Cos(C.Roll)+Bitangent*FMath::Sin(C.Roll);
        C.Position=Point+Normal*(C.Size*.5f+2)+Outward*3;
        C.Velocity=Normal*Random.FRandRange(135,210)+Outward*Random.FRandRange(90,170);
        C.ImpactPoint=Point;C.ImpactNormal=Normal;C.Spin=Random.FRandRange(7,13)*(Count%2?-1.f:1.f);
        C.FloorZ=Point.Z;C.Layer=Layer;C.Age=0;C.bActive=C.bFragment=true;++Count;
    }
}
void AFPSBlizzardZone::PlayIceShatter(const FVector& Point,const FVector& Normal,float SpikeSize)
{
    if(Age<NextShatter||Detail<=0)return;
    for(UParticleSystemComponent* FX:ShatterPool)if(FX&&!FX->IsActive())
    {
        auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>();
        if(Fluid&&Fluid->AllocateDetail(Point,1)<1)return;
        NextShatter=Age+.14f;
        FX->SetWorldLocationAndRotation(Point+Normal*2,Normal.Rotation());
        FX->SetWorldScale3D(FVector(.7f*FMath::Clamp(SpikeSize/54.f,.65f,1.45f)));
        FX->ActivateSystem(true);
        return;
    }
}
void AFPSBlizzardZone::PlayLandingSound(const FVector& Point,bool bSnowball)
{
    if(!LandingSound||Age<NextLandingSound)return;
    NextLandingSound=Age+.14f;
    ColdSteelSpatialAudio::PlayAtLocation(this, LandingSound, Point, EColdSteelAudioTier::SkillAndMagic, bSnowball?.36f:.58f, Random.FRandRange(bSnowball?.86f:.97f,bSnowball?.98f:1.07f));
}
void AFPSBlizzardZone::UpdatePresentation(float Delta)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(!HasAuthority()){CloudHeight=NetCloudHeight;CloudThickness=NetCloudThickness;}
    if(NetRoomCells.Num()!=BlizzardEnvironment::VolumeCellCount)return;
    if(CloudRoomCells.Num()!=NetRoomCells.Num())CloudRoomCells=NetRoomCells;
    for(int32 L=0;L<VisualLayers.Num();++L)
    {
        auto& Layer=VisualLayers[L];bool Active=false,CloudChanged=bRoomGridDirty;
        TArray<FVector> LocalCells;LocalCells.Reserve(BlizzardEnvironment::CellCount);
        for(int32 I=0;I<BlizzardEnvironment::CellCount;++I)
        {
            const int32 Index=L*BlizzardEnvironment::CellCount+I;
            const FVector Target=NetRoomCells[Index];FVector& Current=CloudRoomCells[Index];
            FVector Next=Current.Z<=0||Target.Z<=0||FMath::Abs(Current.X-Target.X)>180.f?Target:FMath::VInterpTo(Current,Target,Delta,7.f);
            // A newly lowered ceiling clips immediately; easing never raises
            // clouds through a solid roof or carries a cloud into a closed cell.
            Next.Z=Target.Z;
            Next.Y=FMath::Max(0.,FMath::Min(Next.X+Next.Y,Target.X+Target.Y)-Next.X);
            if(!Current.Equals(Next,.05f)){Current=Next;CloudChanged=true;}
            Active|=Target.Z>0.f;
            LocalCells.Add(FVector(Target.X,FMath::Min(Target.Y,double(CloudHeight)),Target.Z));
        }
        if(bRoomGridDirty)
        {
            for(auto* FX:{Layer.Snow.Get(),Layer.Mist.Get()})if(FX)
                for(int32 I=0;I<BlizzardEnvironment::CellCount;++I)FX->SetVariableVec3(BlizzardEnvironment::CellParameter(I,true),LocalCells[I]);
            BlizzardEnvironment::MaterialCells(Layer.FrostMaterial,Center,AxisX,CastSnapshot.RadiusX,CastSnapshot.RadiusY,LocalCells);
            for(auto* FX:{Layer.Cloud.Get(),Layer.Snow.Get()})if(FX)FX->SetVariableFloat(TEXT("User.CloudHeight"),CloudHeight);
            if(Layer.Cloud)Layer.Cloud->SetVariableFloat(TEXT("User.CloudThickness"),CloudThickness);
        }
        if(CloudChanged&&Layer.Cloud)
            for(int32 I=0;I<BlizzardEnvironment::CellCount;++I)Layer.Cloud->SetVariableVec3(BlizzardEnvironment::CellParameter(I,true),CloudRoomCells[L*BlizzardEnvironment::CellCount+I]);
        // Room parameters must exist before a one-shot cloud spawn is activated.
        if(Layer.bActive!=Active)
        {
            Layer.bActive=Active;
            for(auto* FX:{Layer.Cloud.Get(),Layer.Snow.Get(),Layer.Mist.Get()})if(FX)
            {if(Active&&!bFinished)FX->Activate(true);else FX->DeactivateImmediate();}
            if(Layer.Frost)Layer.Frost->SetVisibility(Active&&(L>0||!FrostSurface));
        }
    }
    bRoomGridDirty=false;
    const float Fade=FMath::Min(FMath::Clamp(Age/.25f,0.f,1.f),FMath::Clamp((CastSnapshot.Duration+.6f-Age)/.6f,0.f,1.f));
    CosmeticClock-=Delta;
    auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>();
    if(CosmeticClock<=0)
    {
        CosmeticClock=.2f;Detail=Fluid?float(Fluid->AllocateDetail(Center,16))/16.f:1.f;
        Wind=Fluid?Fluid->WindAt(Center+SurfaceNormal*35):FVector::ZeroVector;
        // The cloud is a local storm; outside weather only adds a small common drift.
        const FVector StormWind=Wind*.22f+AxisX*30;
        for(auto& Layer:VisualLayers)
            for(auto* FX:{Layer.Cloud.Get(),Layer.Snow.Get(),Layer.Mist.Get()})if(FX)
            {FX->SetVariableVec3(TEXT("User.Wind"),StormWind);FX->SetVariableFloat(TEXT("User.DetailReduction"),1-Detail);}
    }
    if(FrostSurface)
    {
        const float SheetFade=Fade*(.96f+.04f*FMath::Sin(Age*2.f));
        if(FrostSurfaceMID)FrostSurfaceMID->SetScalarParameterValue(TEXT("Fade"),SheetFade);
        FrostSurface->SetVisibility(SheetFade>.005f);
    }
    if(TyphoonEyeSigil)
    {
        const float EyeZ=FMath::Max(160.f,CloudHeight-CloudThickness*1.02f);
        const float SigilScale=FMath::Max(1.05f,FMath::Min(CastSnapshot.RadiusX,CastSnapshot.RadiusY)*.62f/50.f);
        const float SigilProg=FMath::Clamp(Age/.55f,0.f,1.f);
        const float SpirePulse=FMath::Clamp(FMath::Exp(-FMath::Max(0.f,Age-LastSpirePulseAge)*3.8f),0.f,1.f);
        if(FMath::Abs(EyeZ-LastSigilEyeZ)>.5f)
        {
            LastSigilEyeZ=EyeZ;
            TyphoonEyeSigil->SetWorldLocation(Center+SurfaceNormal*EyeZ);
        }
        if(FMath::Abs(SigilScale-LastSigilScale)>.005f)
        {
            LastSigilScale=SigilScale;
            TyphoonEyeSigil->SetWorldScale3D(FVector(SigilScale,SigilScale,1.f));
        }
        const float SigilFade=Fade*.95f;
        if(TyphoonEyeSigilMID)
        {
            TyphoonEyeSigilMID->SetScalarParameterValue(TEXT("Progress"),SigilProg);
            TyphoonEyeSigilMID->SetScalarParameterValue(TEXT("Fade"),SigilFade);
            TyphoonEyeSigilMID->SetScalarParameterValue(TEXT("SpirePulse"),SpirePulse);
            TyphoonEyeSigilMID->SetScalarParameterValue(TEXT("ColorSeed"),NetSigilColorSeed);
        }
        TyphoonEyeSigil->SetVisibility(SigilFade>.01f);
    }
    for(auto& Layer:VisualLayers)if(Layer.bActive)
    {
        if(Layer.Cloud){Layer.Cloud->SetVariableFloat(TEXT("User.Strength"),Fade);Layer.Cloud->SetVariableFloat(TEXT("User.CloudEmission"),bFinished?0.f:1.f);}
        for(auto* FX:{Layer.Snow.Get(),Layer.Mist.Get()})if(FX)FX->SetVariableFloat(TEXT("User.Strength"),bFinished?0.f:Fade);
        if(Layer.FrostMaterial)Layer.FrostMaterial->SetScalarParameterValue(TEXT("Fade"),Fade*.45f*(.96f+.04f*FMath::Sin(Age*2)));
    }
    SpawnClock+=Delta;
    if(SpawnClock>=.05f)
    {SpawnClock=FMath::Fmod(SpawnClock,.05f);if(!bFinished&&Random.FRand()<Detail)SpawnChunk();}
    bool DirtyHail=false;bool DirtyVariant[3]={false,false,false};
    for(int32 I=0;I<48;++I)
    {
        auto& C=Chunks[I];if(!C.bActive)continue;
        const FVector Previous=C.Position;C.Age+=Delta;C.Velocity-=SurfaceNormal*(780*Delta);C.Position+=C.Velocity*Delta;
        bool HitSurface=false;FVector Impact,ImpactNormal=SurfaceNormal;
        if(!C.bFragment&&Fluid&&Fluid->ReserveGeometryQueries(1))
        {
            FHitResult Hit;FCollisionQueryParams Query(SCENE_QUERY_STAT(BlizzardHail),false,this);
            // Match the current IceSpike mesh: tip along local +X, 54 cm length.
            const FVector TipOffset=C.Velocity.GetSafeNormal()*(C.Size*.5f);
            if(RangedAttackQuery::LineTraceSingle(GetWorld(), Caster.Get(), Hit,Previous+TipOffset,C.Position+TipOffset,ECC_Visibility,Query))
            {HitSurface=true;Impact=Hit.ImpactPoint;ImpactNormal=Hit.ImpactNormal;}
        }
        const int32 XYCell=BlizzardEnvironment::CellAt(C.Position-Center,CastSnapshot.RadiusX,CastSnapshot.RadiusY,AxisX);
        const int32 Cell=XYCell==INDEX_NONE?INDEX_NONE:C.Layer*BlizzardEnvironment::CellCount+XYCell;
        if(!NetRoomCells.IsValidIndex(Cell)||NetRoomCells[Cell].Z<=0)C.Age=4.f;
        else if(C.Position.Z>Center.Z+NetRoomCells[Cell].X+NetRoomCells[Cell].Y)C.Age=4.f;
        const float Height=C.Position.Z-C.FloorZ;
        if(C.bFragment)
        {
            // Reuse the actual impact plane for chips; no per-chip traces.
            HitSurface=FVector::DotProduct(C.Position-C.ImpactPoint,C.ImpactNormal)<=C.Size*.25f;
        }
        else if(!HitSurface&&Height<=C.Size*.5f){HitSurface=true;Impact=C.Position-SurfaceNormal*Height;}
        if(HitSurface||C.Age>(C.bFragment?.6f:3.f))
        {
            C.bActive=false;
            if(HitSurface&&!C.bFragment&&!bFinished)
            {
                if(Fluid)Fluid->EmitColdImpact(Impact,ImpactNormal);
                PlayIceShatter(Impact,ImpactNormal,C.Size);
                PlayLandingSound(Impact,false);
                ScatterFragments(Impact,ImpactNormal,C.Layer);
            }
        }
        const FVector Direction=C.Velocity.GetSafeNormal();
        const FQuat Rotation=C.bFragment?
            FRotator(FMath::RadiansToDegrees(C.Age*C.Spin),FMath::RadiansToDegrees(C.Roll),FMath::RadiansToDegrees(C.Age*C.Spin*.65f)).Quaternion():
            FRotationMatrix::MakeFromX(Direction.IsNearlyZero()?-SurfaceNormal:Direction).ToQuat()*FQuat(FVector::ForwardVector,C.Roll);
        const float ChipFade=C.bFragment?FMath::Clamp((.6f-C.Age)/.2f,0.f,1.f):1.f;
        const float Scale=C.Size/(C.bFragment?FragmentMeshLength:54.f)*(bFinished?Fade:1.f)*ChipFade;
        const FVector Size=C.bActive?FVector(Scale):FVector::ZeroVector;
        if(I<24)
        {
            const int32 Variant=I%3,Slot=I/3;
            SpikeHearts[Variant]->UpdateInstanceTransform(Slot,FTransform(Rotation,C.Position,Size*FVector(.965f,.78f,.78f)),true,false,true);
            SpikeShells[Variant]->UpdateInstanceTransform(Slot,FTransform(Rotation,C.Position,Size),true,false,true);
            DirtyVariant[Variant]=true;
        }
        else
        {
            Hail->UpdateInstanceTransform(I-24,FTransform(Rotation,C.Position,Size),true,false,true);DirtyHail=true;
        }
    }
    if(DirtyHail)Hail->MarkRenderStateDirty();
    for(int32 V=0;V<3;++V)if(DirtyVariant[V]){SpikeHearts[V]->MarkRenderStateDirty();SpikeShells[V]->MarkRenderStateDirty();}
    SyncSpireVisuals(Delta);
}
void AFPSBlizzardZone::Tick(float Delta)
{
    Super::Tick(Delta);
    // 远端副本：等复制字段就位后自建表现壳；只演风暴，不跑伤害。
    if(!HasAuthority())
    {
        NetInit();
        if(!bNetInit)return;
        if(NetCaster)Caster=NetCaster.Get();
        const auto* State=GetWorld()->GetGameState<AGameStateBase>();
        if(!State)return;
        Age=FMath::Max(Age,float(State->GetServerWorldTimeSeconds()-NetStartedAt));
        if(bNetFinished||Age>=CastSnapshot.Duration)Finish();
        UpdatePresentation(Delta);
        if(Age>=CastSnapshot.Duration+.6f)Destroy();
        return;
    }
    const auto* Shooter=Caster.Get();const auto* Health=Shooter?Shooter->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
    if(!Shooter||(Health&&Health->IsDead())){Destroy();return;}
    if(!bActivated)return;
    const auto* GS=GetWorld()->GetGameState();
    const double ServerNow=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
    Age=FMath::Max(Age,float(ServerNow-NetStartedAt));
    UpdateCloudClearance();
    // Match GroundZone's immediate tick and exclude the exact duration endpoint.
    while(NextDamage<CastSnapshot.Duration-UE_KINDA_SMALL_NUMBER&&NextDamage<=Age&&!bFinished)
    {DamageTick();NextDamage+=CastSnapshot.TickSeconds;}
    // 风眼冰陨: summon falling giant glacier spire every SpireIntervalSeconds.
    if(CastSnapshot.bEyeOfStormCore&&CastSnapshot.SpireIntervalSeconds>0.f&&!bFinished)
    {
        while(NextSpireAt<CastSnapshot.Duration-SpirePlungeSeconds&&NextSpireAt<=Age)
        {
            SpawnEyeSpireAuthority();
            NextSpireAt+=CastSnapshot.SpireIntervalSeconds;
        }
    }
    ProcessPendingSpireDamages();
    if(Age>=CastSnapshot.Duration)Finish();
    UpdatePresentation(Delta);if(Age>=CastSnapshot.Duration+.6f)Destroy();
}
// Remote regions request assets once; cold caches never synchronously load in Tick.
void AFPSBlizzardZone::NetInit()
{
    // Regional FX remain visible even when the caster is outside relevancy.
    if(bNetInit||NetCast.RadiusX<=0||!bNetActivated||NetRoomCells.Num()!=BlizzardEnvironment::VolumeCellCount)return;
    const auto* State=GetWorld()->GetGameState<AGameStateBase>();if(!State)return;
    Age=FMath::Max(0.f,float(State->GetServerWorldTimeSeconds()-NetStartedAt));
    if(Age>=NetCast.Duration+.6f){Destroy();return;}
    if(!bNetAssetsRequested)
    {
        bNetAssetsRequested=true;TArray<FSoftObjectPath> Requests;
        const TCHAR* const* Paths=ZoneAssetPaths();for(int32 I=0;I<AssetCount;++I)Requests.Emplace(Paths[I]);
        NetAssetLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Requests,FStreamableDelegate::CreateWeakLambda(this,[this,Requests]()
        {
            for(const auto& Path:Requests)NetAssets.Add(Path.ResolveObject());
            bNetAssetsReady=HasBasicAssets(NetAssets);
            if(!bNetAssetsReady)Destroy();
        }));
    }
    if(!bNetAssetsReady)return;
    if(!InitializeZone(NetCaster,NetCast,NetCenter,NetNormal,NetAxis,NetAssets)){Destroy();return;}
    bNetInit=true;
    bActivated=true;bFinished=bNetFinished||Age>=CastSnapshot.Duration;UpdatePresentation(0);
}
void AFPSBlizzardZone::EndPlay(EEndPlayReason::Type Reason)
{
    // Disconnect/travel settle before saving; destruction is an idempotent fallback.
    // Finish retains the existing policy of discarding the batch on caster death.
    FinishForRemoval();
    if(FrostSurface){FrostSurface->DestroyComponent();FrostSurface=nullptr;FrostSurfaceMID=nullptr;}
    if(TyphoonEyeSigil){TyphoonEyeSigil->DestroyComponent();TyphoonEyeSigil=nullptr;TyphoonEyeSigilMID=nullptr;}
    for(auto& V:ActiveSpires)
    {
        if(V.CoreMesh)V.CoreMesh->DestroyComponent();
        if(V.ShellMesh)V.ShellMesh->DestroyComponent();
        if(V.ShockRing)V.ShockRing->DestroyComponent();
    }
    ActiveSpires.Reset();
    for(auto& Layer:VisualLayers)
        for(auto* FX:{Layer.Cloud.Get(),Layer.Snow.Get(),Layer.Mist.Get()})if(FX)FX->DestroyComponent();
    for(UParticleSystemComponent* FX:ShatterPool)if(FX)FX->DestroyComponent();
    if(NetAssetLoad)NetAssetLoad->CancelHandle();NetAssetLoad.Reset();NetAssets.Reset();CachedAssets.Reset();
    Super::EndPlay(Reason);
}
