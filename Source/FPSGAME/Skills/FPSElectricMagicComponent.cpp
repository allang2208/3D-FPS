#include "FPSElectricMagicComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "ColdSteelSkillRules.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../Production/ThunderHammerRunes.h"
#include "PlayerSkillPreparation.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "FPSFireballComponent.h"
#include "FPSLightningArc.h"
#include "LightningDamage.h"
#include "MagicOcclusion.h"
#include "HolyLightTargets.h"
#include "IceWallLandingCameraShake.h"
#include "FPSIceWall.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/IConsoleManager.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystemInstanceController.h"
#include "Materials/MaterialInterface.h"
#include "MaterialShared.h"
#include "SceneInterface.h"
#include "Scalability.h"
#include "RHIGlobals.h"
#include "Sound/SoundBase.h"
#include "Net/UnrealNetwork.h"
#include "NetCastUtils.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"

namespace
{
constexpr float StormVolumeBackgroundSimulationSeconds=.25f;
int32 StormVolumeResolutionForQuality(int32 Quality)
{
    static constexpr int32 Resolutions[]={0,64,80,96,96};
    return Resolutions[FMath::Clamp(Quality,0,4)];
}
bool StormVolumeRenderMaterialsReady(UNiagaraComponent* FX)
{
    if(!FX||!FX->GetSceneProxy()||!FX->GetWorld()||!FX->GetWorld()->Scene)return false;
    TArray<UMaterialInterface*> UsedMaterials;FX->GetUsedMaterials(UsedMaterials);
    if(UsedMaterials.IsEmpty())return false;
    for(auto* Material:UsedMaterials)
    {
        const auto* Resource=Material?Material->GetMaterialResource(FX->GetWorld()->Scene->GetShaderPlatform()):nullptr;
        const auto* ShaderMap=Resource?Resource->GetGameThreadShaderMap():nullptr;
        if(!ShaderMap||!ShaderMap->IsValidForRendering())return false;
#if WITH_EDITOR
        if(!Resource->IsCompilationFinished())return false;
#endif
    }
    return !FX->IsPSOPrecaching();
}
}

UFPSElectricMagicComponent::UFPSElectricMagicComponent()
{
    PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
    SetIsReplicatedByDefault(true); // 雷云激活态复制
}
void UFPSElectricMagicComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UFPSElectricMagicComponent,NetDomain);
}
void UFPSElectricMagicComponent::BeginPlay()
{
    Super::BeginPlay();AddTickPrerequisiteActor(GetOwner());
    if(auto* H=Hands())AddTickPrerequisiteComponent(H);
    const TCHAR* Paths[]={TEXT("/Game/Skills/ElectricMagic/StormDomainV4/NS_StormDomainSmoke.NS_StormDomainSmoke"),TEXT("/Game/Skills/Lightning/NS_LightningChain.NS_LightningChain"),
        TEXT("/Game/Skills/ElectricMagic/LanceRay/Materials/M_ThunderLanceBeam.M_ThunderLanceBeam"),TEXT("/Game/Skills/ElectricMagic/NS_ThunderCharge.NS_ThunderCharge"),
        TEXT("/Game/Skills/ElectricMagic/NS_ElectricImpact.NS_ElectricImpact"),TEXT("/Game/Skills/ElectricMagic/S_ElectricCast1.S_ElectricCast1"),TEXT("/Game/Skills/ElectricMagic/S_ElectricCast2.S_ElectricCast2"),
        TEXT("/Game/Skills/ElectricMagic/ThunderLanceV2/M_ThunderLanceCircle.M_ThunderLanceCircle"),TEXT("/Engine/BasicShapes/Plane.Plane"),
        TEXT("/Game/Skills/ElectricMagic/LanceRay/FX/SM_ThunderLanceRibbon.SM_ThunderLanceRibbon"),TEXT("/Game/Skills/ElectricMagic/LanceRay/FX/SM_ThunderLanceIris.SM_ThunderLanceIris"),
        TEXT("/Game/Skills/ElectricMagic/LanceRay/Materials/M_ThunderLanceIris.M_ThunderLanceIris"),TEXT("/Game/Skills/ElectricMagic/LanceRay/NS_ThunderLanceGather.NS_ThunderLanceGather"),
        TEXT("/Game/Skills/ElectricMagic/S_ThunderLanceCharge.S_ThunderLanceCharge"),TEXT("/Game/Skills/ElectricMagic/S_ThunderLanceDischarge.S_ThunderLanceDischarge"),
        TEXT("/Game/Skills/ElectricMagic/NS_ThunderLanceMuzzle.NS_ThunderLanceMuzzle"),TEXT("/Game/Skills/ElectricMagic/StormDomainV3/NS_StormCloudArc.NS_StormCloudArc"),
        TEXT("/Game/Skills/ElectricMagic/StormDomainV4/NS_StormDomainVolume.NS_StormDomainVolume")};
    TArray<FSoftObjectPath> Requests;for(const auto* Path:Paths)Requests.Emplace(Path);
    // Server requests may arrive before this pawn's cosmetic preload finishes.
    Assets.SetNum(Requests.Num());
    const auto Ready=FSimpleDelegate::CreateWeakLambda(this,[this,Requests]()
    {
        bAssetsReady=true;
        for(int32 I=0;I<Requests.Num();++I)
        {
            Assets[I]=Requests[I].ResolveObject();
            // Tier 1 3D volumetric cloud (index 17) is opportunistic; Tier 2 rolling smoke (index 0) never blocks.
            if(I<17)bAssetsReady&=Assets[I]!=nullptr;
        }
#if WITH_EDITOR
        if(Assets.IsValidIndex(17))
            if(auto* VolSys=Cast<UNiagaraSystem>(Assets[17].Get());VolSys&&!VolSys->IsReadyToRun()&&!VolSys->HasOutstandingCompilationRequests(true))
                VolSys->RequestCompile(false);
#endif
        PrepareVolumeCloud();
        if(GetOwner()->HasAuthority())
        {if(bDomainActive&&!bDomainFading&&!CloudFX)SpawnDomainFX();PlayDomainStartSound();}
        else OnRep_Domain();
    });
    PlayerSkillAssets::Defer(GetOwner(),TEXT("stormDomain"),Ready,Requests);
    PlayerSkillAssets::Defer(GetOwner(),TEXT("thunderLance"),Ready,Requests);
}
UColdSteelStatusModel* UFPSElectricMagicComponent::Model() const
{return NetCast::LocalModel(*this);}
UFPSFireballComponent* UFPSElectricMagicComponent::Hands() const{return GetOwner()->FindComponentByClass<UFPSFireballComponent>();}
bool UFPSElectricMagicComponent::Enemy(AActor* Actor) const
{if(UnknownSpell::IsCaster(GetOwner()))return UnknownSpell::IsTarget(GetOwner(),Actor);
 const auto* C=IsValid(Actor)?Actor->FindComponentByClass<UMonsterCombatComponent>():nullptr;return Actor!=GetOwner()&&C&&!C->IsDead()&&!RangedAttackQuery::IsFriendlyUnit(GetOwner(),Actor);}
TArray<AActor*> UFPSElectricMagicComponent::Nearby(const FVector& Center,float Radius) const
{
    TArray<FOverlapResult> Hits;TArray<AActor*> Result;
    FCollisionObjectQueryParams Objects;Objects.AddObjectTypesToQuery(ECC_Pawn);Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(ElectricCandidates),false,GetOwner());
    GetWorld()->OverlapMultiByObjectType(Hits,Center,FQuat::Identity,Objects,FCollisionShape::MakeSphere(Radius),Q);
    for(const auto& H:Hits)if(Enemy(H.GetActor()))Result.AddUnique(H.GetActor());return Result;
}
bool UFPSElectricMagicComponent::Visible(AActor* Origin,AActor* Target,const FVector& Start) const
{
    FCollisionQueryParams Q(SCENE_QUERY_STAT(ElectricSight),false,Origin);Q.AddIgnoredActor(GetOwner());Q.AddIgnoredActor(Target);
    return MagicOcclusion::HasExposure(GetWorld(),Target,Start,Q,GetOwner());
}
FVector UFPSElectricMagicComponent::CastOrigin() const
{
    const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();
    FVector P=Camera?Camera->GetComponentLocation()+Camera->GetForwardVector()*45-Camera->GetRightVector()*22-Camera->GetUpVector()*20:GetOwner()->GetActorLocation();
    if(Hands()&&Hands()->TryStaffCastOrigin(P))return P;
    TArray<USkeletalMeshComponent*> Meshes;GetOwner()->GetComponents(Meshes);
    for(const auto* Mesh:Meshes)if(Mesh&&Mesh->IsVisible()&&Mesh->DoesSocketExist(TEXT("hand_l")))return Mesh->GetSocketLocation(TEXT("hand_l"));return P;
}
FVector2D UFPSElectricMagicComponent::LanceCrosshairExtent(FVector2D LocalSize) const
{
    const auto* Pawn=Cast<APawn>(GetOwner());const auto* PC=Pawn?Cast<APlayerController>(Pawn->GetController()):nullptr;
    const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();
    if(!PC||!Camera)return FVector2D::ZeroVector;
    int32 Width=0,Height=0;PC->GetViewportSize(Width,Height);if(Width<=0||Height<=0)return FVector2D::ZeroVector;
    const FVector Center=Camera->GetComponentLocation()+Camera->GetForwardVector()*1000.f;
    const float Spread=LanceSpreadTangent()*1000.f;FVector2D C,R,U;
    if(!PC->ProjectWorldLocationToScreen(Center,C,true)||!PC->ProjectWorldLocationToScreen(Center+Camera->GetRightVector()*Spread,R,true)
        ||!PC->ProjectWorldLocationToScreen(Center+Camera->GetUpVector()*Spread,U,true))return FVector2D::ZeroVector;
    return FVector2D(FMath::Abs(R.X-C.X)*LocalSize.X/Width,FMath::Abs(U.Y-C.Y)*LocalSize.Y/Height);
}
void UFPSElectricMagicComponent::UpdateChargeVisual()
{
    const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();if(!Camera)return;
    const FVector Origin=CastOrigin();const FVector Fwd=Camera->GetForwardVector();
    const FVector Right=Camera->GetRightVector(),Up=Camera->GetUpVector();
    const FRotator Facing=FRotationMatrix::MakeFromZX(Fwd,Right).Rotator();
    const float Charge=LanceChargeFraction();
    const float Overcharge=LanceOverchargeFraction();
    // Enlarged aim-centered arcane aperture: frames the outer viewport (83-91% height) while keeping
    // the central r < 0.60 crosshair corridor 100% glass-clear for crisp aiming.
    const FVector CircleCenter=Camera->GetComponentLocation()+Fwd*66.f;
    const float CircleScale=FMath::Lerp(.70f,.78f,Charge)+Overcharge*.08f;
    if(ChargeFX){ChargeFX->SetWorldLocationAndRotation(Origin,Facing);ChargeFX->SetVariableFloat(TEXT("User.Charge"),Charge+Overcharge*.4f);}
    if(ChargeCircle)
    {
        ChargeCircle->SetWorldLocationAndRotation(CircleCenter,Facing);
        ChargeCircle->SetWorldScale3D(FVector(CircleScale));
    }
    if(ChargeCircleMaterial)
    {
        ChargeCircleMaterial->SetScalarParameterValue(TEXT("Charge"),Charge+Overcharge*.35f);
        ChargeCircleMaterial->SetScalarParameterValue(TEXT("ColorSeed"),ChargeColorSeed);
    }
    // Peripheral gathering particles aligned around the outer aperture ring (leaving center aim clear).
    if(GatherFX)
    {
        GatherFX->SetWorldLocationAndRotation(CircleCenter,FRotationMatrix::MakeFromX(Fwd).Rotator());
        GatherFX->SetVariableFloat(TEXT("User.Charge"),Charge+Overcharge*.5f);
    }
    // Secondary receding 3D holographic parallax seal (+16 cm deeper along Fwd, 1.07x angular framing so its
    // r < 0.562 clean aperture stays strictly outside the primary aiming corridor while adding true 3D depth).
    if(ChargeIris)
    {
        const float IrisRadius=FMath::Lerp(46.5f,52.f,Charge)+Overcharge*5.f;
        ChargeIris->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(-Fwd).ToQuat(),CircleCenter+Fwd*16.f,FVector(IrisRadius)));
        if(ChargeIrisMID)
        {
            ChargeIrisMID->SetScalarParameterValue(TEXT("Strength"),.22f+.26f*Charge+.36f*Overcharge);
            ChargeIrisMID->SetScalarParameterValue(TEXT("Clock"),ChargeAge);
            ChargeIrisMID->SetScalarParameterValue(TEXT("FirePower"),Charge*.65f+Overcharge*.75f);
            ChargeIrisMID->SetScalarParameterValue(TEXT("ColorSeed"),ChargeColorSeed);
        }
    }
    // Tangential rim lightning arcs jump along the outer rune ring (r ~ 0.84) — never crossing the clean crosshair center.
    const float Now=float(GetWorld()->GetTimeSeconds());
    if(Charge>=.08f&&Now>=NextChargeArc)
    {
        NextChargeArc=Now+FMath::Lerp(.18f,.09f,Overcharge);
        const float RimR=CircleScale*50.f*.84f;
        const float A1=FMath::FRandRange(0.f,2.f*PI);
        const float A2=A1+(FMath::RandBool()?1.f:-1.f)*FMath::FRandRange(.42f,.82f);
        const FVector From=CircleCenter+(Right*FMath::Cos(A1)+Up*FMath::Sin(A1))*RimR;
        const FVector To=CircleCenter+(Right*FMath::Cos(A2)+Up*FMath::Sin(A2))*RimR;
        FLightningCast Tendril;Tendril.Duration=.09f;Tendril.Fade=.16f;Tendril.Segments=6;Tendril.Jitter=.14f;
        SpawnArc(From,To,Tendril,false,1.f,.28f+Overcharge*.22f,false,14.f+Overcharge*20.f);
    }
}
float UFPSElectricMagicComponent::LanceChargeMoveSpeedMultiplier() const
{
    if(IsCharging()&&PendingCast.bMobileOverchargeCore)return FMath::Clamp(PendingCast.MobileMoveSpeedScale,.25f,1.f);
    if(bServerLanceCharging&&bServerLanceMobile)return FMath::Clamp(ServerLanceMoveScale,.25f,1.f);
    return 1.f;
}
float UFPSElectricMagicComponent::LanceChargeDamageTakenMultiplier() const
{
    if(IsCharging()&&PendingCast.bMobileOverchargeCore&&PendingCast.ChargeDamageReduction>0.f)
        return FMath::Clamp(1.f-PendingCast.ChargeDamageReduction,.25f,1.f);
    if(bServerLanceCharging&&bServerLanceMobile&&ServerLanceDamageReduction>0.f)
        return FMath::Clamp(1.f-ServerLanceDamageReduction,.25f,1.f);
    return 1.f;
}
float UFPSElectricMagicComponent::StormStrideMoveSpeedMultiplier() const
{
    return IsDomainActive()?FMath::Clamp(ActiveDomainMoveScale,1.f,2.f):1.f;
}
float UFPSElectricMagicComponent::StormStrideDamageTakenMultiplier() const
{
    return (IsDomainActive()&&DomainCast.DomainDamageReduction>0.f)
        ?FMath::Clamp(1.f-DomainCast.DomainDamageReduction,.25f,1.f):1.f;
}
float UFPSElectricMagicComponent::StormResonanceCritChanceBonus() const
{
    return (IsDomainActive()&&DomainCast.bConduitResonanceCore)
        ?FMath::Clamp(DomainCast.ResonanceCritChanceBonus,0.f,100.f):0.f;
}
FVector UFPSElectricMagicComponent::DomainOrigin() const
{
    if(bDomainActive&&bDomainAnchored)return DomainAnchorLocation;
    return GetOwner()?GetOwner()->GetActorLocation():FVector::ZeroVector;
}
void UFPSElectricMagicComponent::GrantDomainReflux(int32 Count)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||Count<=0||DomainCast.DomainRefluxMaxTriggers<=0)return;
    const int32 Grant=FMath::Min(Count,FMath::Max(0,DomainCast.DomainRefluxMaxTriggers-DomainRefluxUsed));
    if(Grant<=0)return;
    DomainRefluxUsed+=Grant;
    if(auto* M=DomainRewardModel.Get())
    {
        ColdSteelAuthority::FScope Scope(M);
        M->ApplyStormDomainReflux(DomainCast.DomainRefluxCooldownRefund*float(Grant),DomainCast.DomainRefluxManaRefund*float(Grant));
    }
}
void UFPSElectricMagicComponent::TryTriggerStormResonance(AActor* Target)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!bDomainActive||bDomainFading||!DomainCast.bConduitResonanceCore||bInResonanceStrike||!Enemy(Target))return;
    // Enforce domain radius so long-range Thunder Lance snipes outside the storm cannot trigger resonance.
    if(FVector::DistSquared2D(DomainOrigin(),Target->GetActorLocation())>FMath::Square(DomainCast.Radius+100.f))return;
    const double Now=DomainClock();
    if(Now<NextResonanceAt)return;
    auto* P=Cast<APawn>(GetOwner());auto* M=DomainRewardModel.Get();
    if(!P||!M)return;
    NextResonanceAt=Now+FMath::Max(.1f,DomainCast.ResonanceCooldown);
    TGuardValue<bool> ResonanceGuard(bInResonanceStrike,true);
    ColdSteelAuthority::FScope Scope(M);

    const FVector Start=DomainStrikeOrigin(Target);
    const FVector End=UWardBreakableGlass::TargetPoint(Target);
    FLightningCast ResArc=DomainCast.Hit;
    ResArc.Duration=.34f;ResArc.Fade=.24f;ResArc.Segments=10;ResArc.Jitter=.085f;
    SpawnBurst(Start,.40f);
    SpawnArc(Start,End,ResArc,false,1.f,1.25f,true,78.f);
    SpawnBurst(End,.85f);
    MulticastDomainStrikeSound(End);

    const float ResDamage=FMath::FloorToFloat(DomainCast.Hit.Damage*DomainCast.ResonanceDamageRatio);
    bool bKilled=false;
    if(M->ApplyLightningHit(P,Target,Start,DomainCast.Hit,ResDamage,DomainRewards.Hit,true,nullptr,nullptr,DomainCast.DomainToughness,&bKilled))
    {
        if(bKilled)GrantDomainReflux(1);
        else
        {
            FLightningCast ResStatus=DomainCast.Hit;
            ResStatus.ElectrifyStacks=DomainCast.ResonanceElectrifyStacks;
            int32 Overloads=0;
            ApplyStatus(Target,ResStatus,DomainRewards,&Overloads);
            GrantDomainReflux(Overloads);
        }
    }

    ++ResonanceTriggerCount;
    if(DomainCast.ResonanceExtendEvery>0&&(ResonanceTriggerCount%DomainCast.ResonanceExtendEvery)==0&&DomainCast.ResonanceExtendSeconds>0.f)
    {
        const float RemainingCap=FMath::Max(0.f,DomainCast.ResonanceMaxExtendSeconds-ResonanceExtendedTotal);
        const float AddSec=FMath::Min(RemainingCap,DomainCast.ResonanceExtendSeconds);
        if(AddSec>0.f)
        {
            ResonanceExtendedTotal+=AddSec;
            DomainCast.Duration+=AddSec;
            NetDomain.Cast.Duration=DomainCast.Duration;
            GetOwner()->ForceNetUpdate();
        }
    }
}
void UFPSElectricMagicComponent::AnchorActiveDomain()
{
    if(!bDomainActive||bDomainFading||!bActiveDomainBeaconCore||bDomainAnchored||!GetOwner())return;
    if(GetNetMode()==NM_Client)
    {
        bDomainAnchored=true;
        DomainAnchorLocation=GetOwner()->GetActorLocation();
        ClearCloudArcs();
        UpdateDomainCloud(0.f,true);
        SpawnBurst(DomainAnchorLocation,1.2f);
        if(Assets.IsValidIndex(5)&&Assets[5])ColdSteelSpatialAudio::PlayAtLocation(this, Cast<USoundBase>(Assets[5]), DomainAnchorLocation, EColdSteelAudioTier::SkillAndMagic, .65f);
        Feedback(TEXT("stormDomain"),TEXT("信标已锚定"));
        ServerAnchorStormDomain(DomainCastId);
        return;
    }
    ApplyBeaconAnchorAuthority(DomainCastId);
}
void UFPSElectricMagicComponent::ServerAnchorStormDomain_Implementation(uint32 CastId)
{
    ApplyBeaconAnchorAuthority(CastId);
}
void UFPSElectricMagicComponent::ApplyBeaconAnchorAuthority(uint32 ExpectedCastId)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!bDomainActive||bDomainFading||!DomainCast.bStormBeaconCore||bDomainAnchored)return;
    if(ExpectedCastId!=0&&ExpectedCastId!=DomainCastId)return;
    if(const auto* H=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();H&&H->IsDead())return;

    bDomainAnchored=true;
    DomainAnchorLocation=GetOwner()->GetActorLocation();
    DomainCast.Duration+=DomainCast.BeaconExtendSeconds;
    DomainCast.Radius*=1.f+DomainCast.BeaconRadiusBonus;
    DomainCast.StrikeSeconds=FMath::Max(.18f,DomainCast.StrikeSeconds/FMath::Max(1.f,1.f+DomainCast.BeaconStrikeRateBonus));
    NextStrike=FMath::Min(NextStrike,DomainAge+DomainCast.StrikeSeconds);

    NetDomain.bAnchored=true;
    NetDomain.AnchorLocation=DomainAnchorLocation;
    NetDomain.Cast.Duration=DomainCast.Duration;
    NetDomain.Cast.Radius=DomainCast.Radius;
    NetDomain.Cast.StrikeSeconds=DomainCast.StrikeSeconds;
    GetOwner()->ForceNetUpdate();

    ClearCloudArcs();
    UpdateDomainCloud(0.f,true);
    const FVector CloudPos=DomainAnchorLocation+FVector(0,0,CloudTop-CloudThickness*.55f);
    FLightningCast AnchorArc=DomainCast.Hit;
    AnchorArc.Duration=.35f;AnchorArc.Fade=.25f;AnchorArc.Segments=10;AnchorArc.Jitter=.07f;
    SpawnArc(CloudPos,DomainAnchorLocation,AnchorArc,false,1.f,1.35f,true,78.f);
    SpawnBurst(DomainAnchorLocation,1.35f);
    MulticastDomainStrikeSound(DomainAnchorLocation);
    if(const auto* Pawn=Cast<APawn>(GetOwner());Pawn&&Pawn->IsLocallyControlled())
        Feedback(TEXT("stormDomain"),TEXT("信标已锚定"));
}
void UFPSElectricMagicComponent::TriggerBeaconFinale()
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!bDomainAnchored||!DomainCast.bStormBeaconCore||bBeaconFinaleTriggered)return;
    bBeaconFinaleTriggered=true;
    auto* P=Cast<APawn>(GetOwner());auto* M=DomainRewardModel.Get();
    if(!P||!M)return;
    ColdSteelAuthority::FScope Scope(M);

    const FVector Center=DomainOrigin();
    const FVector CloudPos=Center+FVector(0,0,CloudTop-CloudThickness*.55f);
    FLightningCast CoreBolt=DomainCast.Hit;
    CoreBolt.Duration=.55f;CoreBolt.Fade=.32f;CoreBolt.Segments=12;CoreBolt.Jitter=.065f;
    SpawnArc(CloudPos,Center,CoreBolt,false,1.f,2.0f,true,95.f);
    for(int32 I=0;I<6;++I)
    {
        const float Ang=float(I)*PI/3.f;
        const FVector Rim=Center+FVector(FMath::Cos(Ang)*DomainCast.BeaconFinaleRadiusCM*.65f,FMath::Sin(Ang)*DomainCast.BeaconFinaleRadiusCM*.65f,12.f);
        SpawnArc(CloudPos,Rim,CoreBolt,false,1.f,1.15f,I==0,74.f);
    }
    SpawnBurst(Center,2.5f);
    MulticastDomainStrikeSound(Center);
    UWardBreakableGlass::BreakInRadius(GetWorld(),Center,DomainCast.BeaconFinaleRadiusCM,P);

    const float FinaleDamage=FMath::FloorToFloat(DomainCast.Hit.Damage*DomainCast.BeaconFinaleDamageRatio);
    int32 FinaleHits=0;
    for(auto* Target:Nearby(Center,DomainCast.BeaconFinaleRadiusCM))
    {
        if(!Enemy(Target)||!Visible(P,Target,Center+FVector(0,0,40.f)))continue;
        const FVector End=UWardBreakableGlass::TargetPoint(Target);
        SpawnBurst(End,.9f);
        bool bKilled=false;
        if(M->ApplyLightningHit(P,Target,Center,DomainCast.Hit,FinaleDamage,DomainRewards.Hit,true,nullptr,nullptr,DomainCast.BeaconFinaleToughness,&bKilled))
        {
            ++FinaleHits;
            if(bKilled)GrantDomainReflux(1);
            else
            {
                if(DomainCast.BeaconFinaleStunSeconds>0.f&&!CombatControl::IsImmune(Target))
                {
                    if(auto* C=Target->FindComponentByClass<UMonsterCombatComponent>())
                        C->ReceiveStun(P,DomainCast.BeaconFinaleStunSeconds,0.f);
                    if(auto* S=UCombatStatusFormula::GetOrAdd(Target);S&&!S->IsImmune())
                        S->AddStunWithExtension(DomainCast.BeaconFinaleStunSeconds,DomainCast.Hit.StunExtensionSeconds);
                }
                int32 Overloads=0;
                ApplyStatus(Target,DomainCast.Hit,DomainRewards,&Overloads);
                GrantDomainReflux(Overloads);
            }
        }
    }
    DomainRewards.bMultiHit|=FinaleHits>=2;
}
void UFPSElectricMagicComponent::NetBeginLanceCharge(const FElectricMagicCast& Spell)
{
    bServerLanceCharging=true;
    bServerLanceMobile=Spell.bMobileOverchargeCore;
    ServerLanceMoveScale=Spell.MobileMoveSpeedScale;
    ServerLanceDamageReduction=Spell.ChargeDamageReduction;
}
void UFPSElectricMagicComponent::NetEndLanceCharge()
{
    bServerLanceCharging=false;
    bServerLanceMobile=false;
    ServerLanceMoveScale=1.f;
    ServerLanceDamageReduction=0.f;
}
void UFPSElectricMagicComponent::DestroyChargeVisual()
{
    if(ChargeFX){ChargeFX->DestroyComponent();ChargeFX=nullptr;}
    if(GatherFX){GatherFX->DestroyComponent();GatherFX=nullptr;}
    if(ChargeIris){ChargeIris->DestroyComponent();ChargeIris=nullptr;}ChargeIrisMID=nullptr;
    if(ChargeCircle){ChargeCircle->DestroyComponent();ChargeCircle=nullptr;}ChargeCircleMaterial=nullptr;
}
void UFPSElectricMagicComponent::Feedback(FName Skill,const FString& Text){MessageSkill=Skill;Message=Text;MessageUntil=GetWorld()->GetTimeSeconds()+2;}
bool UFPSElectricMagicComponent::IsHandOccupiedNotice(FName Skill) const
{const auto* P=Cast<AFPSGAMECharacter>(GetOwner());return NoticeSkill==Skill&&P&&P->IsSpellHandHeld()&&HandNotice.Active(GetWorld()->GetTimeSeconds());}
float UFPSElectricMagicComponent::HandNoticeAlpha() const{return HandNotice.Alpha(GetWorld()->GetTimeSeconds());}
float UFPSElectricMagicComponent::HandNoticeRise() const{return HandNotice.Rise(GetWorld()->GetTimeSeconds());}
float UFPSElectricMagicComponent::CooldownFraction(FName Skill) const
{const auto* M=Model();return M?FMath::Clamp(M->ElectricMagicCooldown(Skill)/FMath::Max(.1f,M->ElectricMagicCooldownDuration(Skill)),0.f,1.f):0;}
FString UFPSElectricMagicComponent::StatusText(FName Skill) const
{
    if(IsHandOccupiedNotice(Skill))return TEXT("左手占用");
    if(MessageSkill==Skill&&GetWorld()->GetTimeSeconds()<MessageUntil)return Message;
    if(QueuedSkill==Skill)return TEXT("等待施法");
    if(CommittedSkill==Skill)
    {
        if(!IsCharging())return TEXT("施法");
        const float Over=LanceOverchargeFraction();
        if(Over>0.f)
        {
            const int32 Pct=FMath::RoundToInt((1.f+Over*PendingCast.OverchargeDamageBonus)*100.f);
            return Over>=1.f?FString::Printf(TEXT("过充完毕 %d%%"),Pct):FString::Printf(TEXT("过充 %d%%"),Pct);
        }
        return LanceChargeFraction()>=1.f?TEXT("已充能完毕"):FString::Printf(TEXT("充能 %d%%"),FMath::FloorToInt(LanceChargeFraction()*100.f));
    }
    if(Skill==TEXT("stormDomain")&&bDomainActive)
    {
        const float Left=FMath::Max(0.f,DomainCast.Duration-DomainAge);
        if(bDomainAnchored)return FString::Printf(TEXT("信标 %.1f"),Left);
        if(bActiveDomainBeaconCore)return FString::Printf(TEXT("雷云 %.1f·可锚"),Left);
        return FString::Printf(TEXT("雷云 %.1f"),Left);
    }
    const auto* M=Model();return M&&M->ElectricMagicCooldown(Skill)>0?FString::Printf(TEXT("%.1f"),M->ElectricMagicCooldown(Skill)):TEXT("");
}
void UFPSElectricMagicComponent::Trigger(FName Skill)
{
    if(UBoundCongregateCaptureComponent::IsCaptured(GetOwner()))return;
    auto* P=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();
    if(!ElectricMagic::IsSkill(Skill)||!P||!M||!P->IsLocallyControlled())return;
    if(CommittedSkill==TEXT("thunderLance")&&Skill==CommittedSkill){ReleaseLance();return;}
    if(!CommittedSkill.IsNone())return;
    if(const auto* H=P->FindComponentByClass<UFPSCombatHealthComponent>();H&&H->IsDead())return;
    if(Skill==TEXT("stormDomain")&&bDomainActive&&!bDomainFading&&bActiveDomainBeaconCore&&!bDomainAnchored)
    {
        AnchorActiveDomain();
        return;
    }
    if(M->ElectricMagicDefinition(Skill).ElectricMagic.bRequiresStaff&&!M->HasEquippedStaff())
    {QueuedSkill=NAME_None;Feedback(Skill,TEXT("需要法杖"));return;}
    if(const auto* H=Hands();H&&H->HasOtherPreparedSpell(this))
    {QueuedSkill=NAME_None;Feedback(Skill,TEXT("先释放已积蓄魔法"));return;}
    if(P->IsSpellHandHeld()){NoticeSkill=Skill;HandNotice.Show(GetWorld()->GetTimeSeconds());return;}
    if(M->ElectricMagicCooldown(Skill)>0){Feedback(Skill,TEXT("冷却"));return;}
    if(!bAssetsReady){Feedback(Skill,TEXT("素材准备中"));return;}
    if(!M->CanSpendMana(M->ElectricMagicStats(Skill).Hit.ManaCost)){Feedback(Skill,TEXT("缺蓝"));return;}
    if(auto* Sword=P->FindComponentByClass<URuneSwordComponent>();Sword&&Sword->IsGuarding())Sword->ReleaseGuard();
    QueuedSkill=Skill;MessageUntil=0;ServiceQueue();
}
void UFPSElectricMagicComponent::ServiceQueue()
{
    if(QueuedSkill.IsNone())return;
    auto* P=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();auto* H=Hands();if(!P||!M||!H)return;
    if(H->HasOtherPreparedSpell(this))
    {Feedback(QueuedSkill,TEXT("先释放已积蓄魔法"));QueuedSkill=NAME_None;return;}
    const auto* PC=Cast<APlayerController>(P->GetController());
    if(P->IsSpellHandHeld()){NoticeSkill=QueuedSkill;HandNotice.Show(GetWorld()->GetTimeSeconds());QueuedSkill=NAME_None;return;}
    if(!PC||PC->bShowMouseCursor||PC->IsLookInputIgnored()||PC->IsMoveInputIgnored()||AFPSGAMEPlayerController::BlocksOngoingActions(PC)){QueuedSkill=NAME_None;return;}
    if(P->IsTraversing()||P->IsDodging()||P->IsSpellHandBusy()||H->BlocksNewLeftHandAction())return;
    const auto C=M->ElectricMagicStats(QueuedSkill);
    if(M->ElectricMagicCooldown(QueuedSkill)>0||!M->CanSpendMana(C.Hit.ManaCost)){Feedback(QueuedSkill,TEXT("未就绪"));QueuedSkill=NAME_None;return;}
    if(C.bRequiresStaff&&!M->HasEquippedStaff()){Feedback(QueuedSkill,TEXT("需要法杖"));QueuedSkill=NAME_None;return;}
    if(!H->TryBeginSpellGesture(this,true,C.Hit.CastSpeed,FSimpleDelegate::CreateUObject(this,&ThisClass::AtContact)))return;
    const float Before=M->Snapshot().Mana;
    if(!M->BeginElectricMagicCast(QueuedSkill,C)){H->CancelSpellGesture(this);QueuedSkill=NAME_None;return;}
    H->RecordGesturePayment(Before,M->Snapshot().Mana,true);
    CommittedSkill=QueuedSkill;QueuedSkill=NAME_None;PendingCast=C;bChargeAtContact=false;ChargeAge=0;
    if(auto* S=P->FindComponentByClass<UCombatStatusFormula>())S->ConsumeChainSpell();
    if(IsCharging())
    {
        if(!PendingCast.bMobileOverchargeCore)P->StopMovementForMeleeSkill();
        else P->ExitSprintForWeapon();
    }
    // 联机客人：凝聚扣账上报；雷云域/雷枪结算由服务端在释放相位执行。
    if(GetWorld()->GetNetMode()==NM_Client)
    {
        bNetPaid=true;const uint32 Id=NetCast::Send(P,CommittedSkill,0);
        if(CommittedSkill==TEXT("stormDomain"))
        {DomainLocalCastId=Id;if(!Id){CancelPending();Feedback(TEXT("stormDomain"),TEXT("联机施法未就绪"));}}
    }
}
void UFPSElectricMagicComponent::GrantCastBuffs(const FLightningCast& C)
{if(auto* S=UCombatStatusFormula::GetOrAdd(GetOwner())){if(C.bGrantChain)S->AddChainSpell();if(C.CastHasteStacks>0)S->AddHaste(C.CastHasteStacks,C.CastHasteDuration);}}
void UFPSElectricMagicComponent::AtContact()
{
    if(CommittedSkill.IsNone())return;auto* M=Model();if(!M)return;
    if(PendingCast.bRequiresStaff&&!M->HasEquippedStaff())
    {const FName Skill=CommittedSkill;CancelPending();Feedback(Skill,TEXT("需要法杖"));return;}
    if(IsCharging())
    {
        bChargeAtContact=true;ChargeAge=0;ChargeColorSeed=FMath::FRandRange(0.f,97.f);
        if(Hands())Hands()->ContinueSpellRelease(this,PendingCast.MaxCharge+.05f,false);
        ChargeFX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(),Cast<UNiagaraSystem>(Assets[3]),CastOrigin(),FRotator::ZeroRotator,FVector(1),true,false);
        // Enlarged outer-rim gathering halo framing the clean center aperture.
        if(Assets.IsValidIndex(12)&&Assets[12])GatherFX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(),Cast<UNiagaraSystem>(Assets[12]),CastOrigin(),FRotator::ZeroRotator,FVector(1.f),true,false);
        if(Assets.IsValidIndex(11)&&Assets.IsValidIndex(10)&&Assets[11]&&Assets[10])
        {
            ChargeIris=NewObject<UStaticMeshComponent>(GetOwner());GetOwner()->AddInstanceComponent(ChargeIris);
            ChargeIris->SetupAttachment(GetOwner()->GetRootComponent());ChargeIris->SetAbsolute(true,true,true);
            ChargeIris->SetStaticMesh(Cast<UStaticMesh>(Assets[10]));ChargeIris->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            ChargeIris->SetCanEverAffectNavigation(false);ChargeIris->SetCastShadow(false);ChargeIris->SetOnlyOwnerSee(true);ChargeIris->SetReceivesDecals(false);
            ChargeIrisMID=UMaterialInstanceDynamic::Create(Cast<UMaterialInterface>(Assets[11]),this);
            ChargeIris->SetMaterial(0,ChargeIrisMID);ChargeIris->RegisterComponent();
        }
        NextChargeArc=0;
        ChargeCircle=NewObject<UStaticMeshComponent>(GetOwner());
        GetOwner()->AddInstanceComponent(ChargeCircle);
        ChargeCircle->SetupAttachment(GetOwner()->FindComponentByClass<UCameraComponent>());
        ChargeCircle->SetStaticMesh(Cast<UStaticMesh>(Assets[8]));ChargeCircle->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ChargeCircle->SetCanEverAffectNavigation(false);ChargeCircle->SetCastShadow(false);ChargeCircle->SetOnlyOwnerSee(true);
        ChargeCircle->SetReceivesDecals(false);ChargeCircle->SetWorldScale3D(FVector(.70f));
        ChargeCircleMaterial=UMaterialInstanceDynamic::Create(Cast<UMaterialInterface>(Assets[7]),this);
        ChargeCircle->SetMaterial(0,ChargeCircleMaterial);ChargeCircle->RegisterComponent();
        UpdateChargeVisual();if(ChargeFX)ChargeFX->Activate(true);
        ColdSteelSpatialAudio::PlayAtLocation(this, Cast<USoundBase>(Assets[6]), GetOwner()->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic, .55f);
        // Rising electrical crackle bed under the gather particles.
        if(Assets.IsValidIndex(13)&&Assets[13])ColdSteelSpatialAudio::PlayAtLocation(this, Cast<USoundBase>(Assets[13]), CastOrigin(), EColdSteelAudioTier::SkillAndMagic, .9f);
        return;
    }
    const bool Client=GetNetMode()==NM_Client;
    if(Client?!M->Snapshot().ElectricReservedMana.Contains(CommittedSkill):!M->CommitElectricMagicRelease(CommittedSkill))
    {CancelPending();return;}
    const FName ActivatedSkill=CommittedSkill;
    StartDomain(PendingCast,Client?DomainLocalCastId:0,Client?nullptr:M);
    GrantCastBuffs(PendingCast.Hit);if(Hands())Hands()->TakeGesturePayment();CommittedSkill=NAME_None;
    // 联机：服务端激活时把雷云态写进复制字段（远端 OnRep 重演云）；客人则上报服务端激活权威域。
    if(Client)NetCast::Send(GetOwner(),ActivatedSkill,1,FVector::ZeroVector,FVector::UpVector,0,nullptr,0,FVector::ForwardVector,DomainLocalCastId);
    bNetPaid=false;
}
bool UFPSElectricMagicComponent::ShouldUseVolumeCloud() const
{
    if(GetNetMode()==NM_DedicatedServer||GUsingNullRHI)return false;
    const auto* Pawn=Cast<APawn>(GetOwner());
    if(!Pawn||!Pawn->IsLocallyControlled())return false;
    return StormVolumeResolutionForQuality(Scalability::GetQualityLevels().EffectsQuality)>0;
}
bool UFPSElectricMagicComponent::IsVolumeCloudReady() const
{
    if(!ShouldUseVolumeCloud()||!VolumeCloudFX||!VolumeCloudFX->IsActive()||VolumeCloudFX->IsPSOPrecaching())return false;
    const auto* VolSys=Assets.IsValidIndex(17)?Cast<UNiagaraSystem>(Assets[17].Get()):nullptr;
    if(!VolSys||!VolSys->IsReadyToRun())return false;
    const auto Instance=VolumeCloudFX->GetSystemInstanceController();
    return Instance&&Instance->GetAreDataInterfacesInitialized()&&!Instance->IsPendingSpawn()
        &&(VolumeCloudFX->IsPaused()||bVolumeCloudRunning||bVolumeCloudWarmed);
}
void UFPSElectricMagicComponent::ConfigureVolumeCloud(UNiagaraComponent* FX,float BaseVisualRadius,int32 Resolution) const
{
    if(!FX)return;
    const float RX=FMath::Clamp(BaseVisualRadius,180.f,340.f);
    const float RY=RX*.83f;
    const FVector Domain(RX*2.50f,RY*2.50f,190.f);
    const FVector Base=DomainOrigin();
    const auto* Capsule=GetOwner()?GetOwner()->FindComponentByClass<UCapsuleComponent>():nullptr;
    const float Head=Capsule?Capsule->GetScaledCapsuleHalfHeight():96.f;
    const float CenterZ=Head+24.f+48.f;
    FX->SetWorldLocationAndRotation(Base+FVector(0,0,CenterZ),FRotator::ZeroRotator);
    FX->SetVariableVec3(TEXT("User.WorldSpaceSize"),Domain);
    FX->SetVariableInt(TEXT("User.ResolutionMaxAxis"),Resolution);
    FX->SetVariableFloat(TEXT("User.CellSize"),float(Domain.GetMax())/FMath::Max(1,Resolution));
    FX->SetVariableBool(TEXT("User.DrawBounds"),false);
    FX->SetVariablePosition(TEXT("User.CurrentPosition"),Base);
    FX->SetVariableFloat(TEXT("User.RadiusX"),RX);
    FX->SetVariableFloat(TEXT("User.RadiusY"),RY);
    FX->SetVariableFloat(TEXT("User.CloudHeight"),Head+24.f+96.f);
    FX->SetVariableFloat(TEXT("User.CloudThickness"),96.f);
    FX->SetVariableVec3(TEXT("User.Wind"),FVector(10,4,0));
    FX->SetVariablePosition(TEXT("User.FlashPos"),Base+FVector(0,0,CenterZ));
    FX->SetVariableFloat(TEXT("User.FlashPulse"),0.f);
    FX->SetVariablePosition(TEXT("User.FlashPos2"),Base+FVector(0,0,CenterZ));
    FX->SetVariableFloat(TEXT("User.FlashPulse2"),0.f);
    const FVector HalfBounds=Domain*.5f+FVector(72.f);
    FX->SetSystemFixedBounds(FBox(-HalfBounds,HalfBounds));
}
void UFPSElectricMagicComponent::ReleaseVolumeCloud(bool bDestroy)
{
    bVolumeCloudRunning=false;
    if(!VolumeCloudFX)return;
    if(bDestroy)
    {
        VolumeCloudFX->DestroyComponent();VolumeCloudFX=nullptr;
        VolumeCloudResolution=0;bVolumeCloudWarmed=false;
        return;
    }
    VolumeCloudFX->SetVariableFloat(TEXT("User.Strength"),0.f);
    VolumeCloudFX->SetVariableFloat(TEXT("User.EmissionScale"),0.f);
    VolumeCloudFX->SetVariableFloat(TEXT("User.FlashPulse"),0.f);
    VolumeCloudFX->SetVariableFloat(TEXT("User.FlashPulse2"),0.f);
    VolumeCloudFX->SetVisibility(false);
    VolumeCloudFX->SetAllowScalability(false);
    // Clear old density/flash heat without destroying GPU fluid interfaces; PrepareVolumeCloud re-pauses it cleanly.
    VolumeCloudFX->ResetSystem();
}
void UFPSElectricMagicComponent::PrepareVolumeCloud()
{
    if(!GetOwner()||GetOwner()->IsActorBeingDestroyed()||!GetWorld()||GetWorld()->IsPaused())return;
    const int32 DesiredRes=ShouldUseVolumeCloud()?StormVolumeResolutionForQuality(Scalability::GetQualityLevels().EffectsQuality):0;
    if(DesiredRes<=0)
    {
        if(VolumeCloudFX&&!bVolumeCloudRunning)ReleaseVolumeCloud(true);
        return;
    }
    if(bVolumeCloudRunning)return;
    if(VolumeCloudFX&&VolumeCloudFX->IsActive()&&VolumeCloudFX->IsPaused())
    {
        if(VolumeCloudResolution==DesiredRes)return;
        ReleaseVolumeCloud(true);
    }
    if(!bDomainActive&&!VolumeCloudFX)
    {
        const auto* Profile=Model();
        if(!Profile||Profile->ElectricMagicProgress(TEXT("stormDomain")).Level<=0)return;
    }
    auto* VolSys=Assets.IsValidIndex(17)?Cast<UNiagaraSystem>(Assets[17].Get()):nullptr;
    if(!VolSys)return;
#if WITH_EDITOR
    VolSys->PollForCompilationComplete(true);
    if(VolSys->HasOutstandingCompilationRequests(true))return;
#endif
    if(!VolSys->IsReadyToRun())return;
    if(!VolumeCloudFX)
    {
        VolumeCloudFX=NewObject<UNiagaraComponent>(GetOwner());
        GetOwner()->AddInstanceComponent(VolumeCloudFX);
        VolumeCloudFX->SetAutoActivate(false);VolumeCloudFX->SetAutoDestroy(false);
        VolumeCloudFX->SetAsset(VolSys);
        VolumeCloudFX->SetVariableFloat(TEXT("User.Strength"),0.f);
        VolumeCloudFX->SetVisibility(true);
        VolumeCloudFX->SetCastShadow(false);VolumeCloudFX->SetCanEverAffectNavigation(false);
        VolumeCloudFX->SetAllowScalability(false);
        VolumeCloudFX->RegisterComponent();
        VolumeCloudFX->AddTickPrerequisiteComponent(this);
        VolumeCloudFX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
        VolumeCloudFX->PrecachePSOs();
        VolumeCloudResolution=DesiredRes;bVolumeCloudWarmed=false;
        return;
    }
    if(VolumeCloudFX->IsPSOPrecaching()||VolumeCloudFX->IsPaused())return;
    if(!VolumeCloudFX->IsActive())
    {
        float BaseVisualRadius=240.f;
        if(bDomainActive)BaseVisualRadius=FMath::Clamp(DomainCast.Radius*.36f,180.f,340.f);
        else if(const auto* Profile=Model())BaseVisualRadius=FMath::Clamp(Profile->ElectricMagicStats(TEXT("stormDomain")).Radius*.36f,180.f,340.f);
        VolumeCloudResolution=DesiredRes;
        ConfigureVolumeCloud(VolumeCloudFX,BaseVisualRadius,DesiredRes);
        VolumeCloudFX->SetVariableFloat(TEXT("User.Strength"),0.f);
        VolumeCloudFX->SetVariableFloat(TEXT("User.EmissionScale"),.1f);
        VolumeCloudFX->SetAllowScalability(false);VolumeCloudFX->SetVisibility(true);
        VolumeCloudFX->Activate(false);
        return;
    }
    if(!VolumeCloudFX->IsVisible())VolumeCloudFX->SetVisibility(true);
    const auto Instance=VolumeCloudFX->GetSystemInstanceController();
    if(!Instance||Instance->IsPendingSpawn()||!Instance->GetAreDataInterfacesInitialized()
        ||Instance->GetAge()<StormVolumeBackgroundSimulationSeconds)return;
    bool bHasEmission=false;
    if(VolumeCloudFX->GetVariableFloat(TEXT("User.EmissionScale"),bHasEmission)>0.f&&bHasEmission)
    {
        VolumeCloudFX->SetVariableFloat(TEXT("User.EmissionScale"),0.f);
        VolumeCloudFX->ResetSystem();
        return;
    }
    if(!StormVolumeRenderMaterialsReady(VolumeCloudFX))return;
    VolumeCloudFX->SetPaused(true);
    VolumeCloudFX->SetVisibility(false);
    bVolumeCloudWarmed=true;
}
void UFPSElectricMagicComponent::PulseCloudFlash(const FVector& WorldPos,float Intensity)
{
    const int32 Slot=NextCloudFlashSlot&1;
    NextCloudFlashSlot=(Slot+1)&1;
    CloudFlashPos[Slot]=WorldPos;
    CloudFlashPulse[Slot]=FMath::Max(CloudFlashPulse[Slot],FMath::Clamp(Intensity,0.f,1.25f));
}
// 雷云 FX——Scheme C 顶配分级：本地中高画质就绪时启用 3D 体积流体云芯 + 云缘烟缕；低画质/远端/预热期无缝运行 Mantaflow 翻滚烟雾。
void UFPSElectricMagicComponent::SpawnDomainFX()
{
    if(CloudFX||GetNetMode()==NM_DedicatedServer||!bDomainActive||bDomainFading||!Assets.IsValidIndex(0)||!Assets[0])return;
    const float BaseVisualRadius=FMath::Clamp(DomainCast.Radius*.36f,180.f,340.f);
    CloudTop=220.f;CloudThickness=96.f;CloudRadiusX=BaseVisualRadius;CloudRadiusY=BaseVisualRadius*.83f;NextCloudArc=DomainVisualAge;
    CloudCeilingZ=TNumericLimits<double>::Max();
    CloudFlashPulse[0]=CloudFlashPulse[1]=0.f;
    const FVector Base=DomainOrigin();
    CloudFlashPos[0]=CloudFlashPos[1]=Base+FVector(0,0,CloudTop-CloudThickness*.5f);

    const bool bUseVol=IsVolumeCloudReady();
    if(bUseVol&&VolumeCloudFX)
    {
        if(bVolumeCloudRunning)VolumeCloudFX->ResetSystem();
        const int32 DesiredRes=FMath::Max(64,VolumeCloudResolution);
        ConfigureVolumeCloud(VolumeCloudFX,BaseVisualRadius,DesiredRes);
        VolumeCloudFX->SetVariableFloat(TEXT("User.Strength"),.25f);
        VolumeCloudFX->SetVariableFloat(TEXT("User.EmissionScale"),1.f);
        VolumeCloudFX->SetVisibility(true);
        VolumeCloudFX->SetAllowScalability(true);
        if(const auto Instance=VolumeCloudFX->GetSystemInstanceController())Instance->SetLastRenderTime(GetWorld()->GetTimeSeconds());
        VolumeCloudFX->SetPaused(false);
        bVolumeCloudRunning=true;
    }

    CloudFX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(),Cast<UNiagaraSystem>(Assets[0]),Base,FRotator::ZeroRotator,FVector(1),true,false);
    if(CloudFX)
    {
        CloudFX->AddTickPrerequisiteComponent(this);CloudFX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
        CloudFX->SetVariablePosition(TEXT("User.CurrentPosition"),Base);
        CloudFX->SetVariableVec3(TEXT("User.Side"),FVector::ForwardVector);CloudFX->SetVariableVec3(TEXT("User.Up"),FVector::RightVector);
        CloudFX->SetVariableVec3(TEXT("User.SurfaceNormal"),FVector::UpVector);CloudFX->SetVariableVec3(TEXT("User.Wind"),FVector(10,4,0));
        CloudFX->SetVariableFloat(TEXT("User.StormDuration"),DomainCast.Duration);
        CloudFX->SetVariableFloat(TEXT("User.CloudEmission"),1);CloudFX->SetVariableFloat(TEXT("User.Strength"),1);
        CloudFX->SetVariableFloat(TEXT("User.DetailReduction"),0);
        CloudFX->SetVariableFloat(TEXT("User.WispOnly"),bUseVol?1.f:0.f);
        CloudFX->SetVariablePosition(TEXT("User.FlashPos"),CloudFlashPos[0]);
        CloudFX->SetVariableFloat(TEXT("User.FlashPulse"),0.f);
        CloudFX->SetVariablePosition(TEXT("User.FlashPos2"),CloudFlashPos[1]);
        CloudFX->SetVariableFloat(TEXT("User.FlashPulse2"),0.f);
    }
    UpdateDomainCloud(0.f,true);
    if(CloudFX)CloudFX->Activate(true);
}
void UFPSElectricMagicComponent::UpdateDomainCloud(float Delta,bool bForce)
{
    const FVector Base=DomainOrigin();
    const auto* Capsule=GetOwner()->FindComponentByClass<UCapsuleComponent>();
    const float Head=Capsule?Capsule->GetScaledCapsuleHalfHeight():96.f;
    constexpr float HeadGap=24.f,MaxThickness=96.f;
    // A bounded environment sample, independent of the authoritative damage radius.
    // Recheck immediately after a large movement; otherwise at ~8 Hz while active.
    if(bForce||DomainVisualAge>=NextCloudProbe||FVector::DistSquared(Base,CloudProbePosition)>FMath::Square(60.f)||
        FMath::Abs(Base.Z-CloudProbePosition.Z)>8.f)
    {
        NextCloudProbe=DomainVisualAge+.12f;CloudProbePosition=Base;
        const float ProbeHeight=Head+4.f;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(StormCloudClearance),false,GetOwner());
        const FCollisionShape Probe=FCollisionShape::MakeSphere(8.f);
        const FVector ProbeStart=Base+FVector(0,0,ProbeHeight);
        // Decouple compact overhead visual cloud footprint from the wide combat strike radius.
        const float BaseVisualRadius=FMath::Clamp(DomainCast.Radius*.36f,180.f,340.f);
        float RadiusX=BaseVisualRadius,RadiusY=BaseVisualRadius*.83f;
        for(int32 Axis=0;Axis<2;++Axis)
        {
            float& Radius=Axis==0?RadiusX:RadiusY;
            for(float Sign:{-1.f,1.f})
            {
                const FVector Direction=Axis==0?FVector(Sign,0,0):FVector(0,Sign,0);
                FHitResult Wall;
                if(RangedAttackQuery::SweepSingle(GetWorld(), GetOwner(), Wall,ProbeStart,ProbeStart+Direction*Radius,FQuat::Identity,ECC_Visibility,Probe,Q))
                    Radius=FMath::Min(Radius,FMath::Max(24.f,Wall.Distance-16.f));
            }
        }
        CloudCeilingZ=TNumericLimits<double>::Max();
        for(int32 Sample=0;Sample<9;++Sample)
        {
            const float Angle=float(Sample-1)*PI*.25f;
            const FVector Offset=Sample==0?FVector::ZeroVector:FVector(FMath::Cos(Angle)*RadiusX*.85f,FMath::Sin(Angle)*RadiusY*.85f,0);
            const FVector Start=ProbeStart+Offset;
            FHitResult Wall,Ceiling;
            // A lower stair landing or a room across a wall is not this head's roof.
            if(Sample>0&&RangedAttackQuery::LineTraceSingle(GetWorld(), GetOwner(), Wall,ProbeStart,Start,ECC_Visibility,Q))continue;
            if(RangedAttackQuery::SweepSingle(GetWorld(), GetOwner(), Ceiling,Start,Base+Offset+FVector(0,0,Head+HeadGap+MaxThickness),FQuat::Identity,ECC_Visibility,Probe,Q)&&
                !Ceiling.bStartPenetrating&&Ceiling.Location.Z>Base.Z+Head+8.f)
                CloudCeilingZ=FMath::Min(CloudCeilingZ,Ceiling.Location.Z-8.);
        }
        // Only the visual footprint is smoothed here; head translation is never delayed.
        const float Step=bForce?0.f:FMath::Max(.12f,Delta);
        CloudRadiusX=bForce||RadiusX<CloudRadiusX?RadiusX:FMath::FInterpTo(CloudRadiusX,RadiusX,Step,5.f);
        CloudRadiusY=bForce||RadiusY<CloudRadiusY?RadiusY:FMath::FInterpTo(CloudRadiusY,RadiusY,Step,5.f);
    }
    // Anchor the bottom above the CURRENT head every frame. The old roof-clamped
    // top allowed the cloud to stay at the same world Z while the player climbed
    // into it. Ceilings now compress its thickness, never lower it into the body.
    const double Headroom=CloudCeilingZ-(Base.Z+Head);
    const float Gap=float(FMath::Clamp(Headroom*.25,4.,double(HeadGap)));
    const float Bottom=Head+Gap;
    const float Thickness=float(FMath::Clamp(CloudCeilingZ-(Base.Z+Bottom),6.,double(MaxThickness)));
    CloudThickness=bForce||Thickness<CloudThickness?Thickness:FMath::FInterpTo(CloudThickness,Thickness,Delta,5.f);
    CloudTop=Bottom+CloudThickness;
    const float FlashDecay=Delta>0.f?FMath::Exp(-Delta/.085f):1.f;
    for(int32 I=0;I<2;++I)
    {
        CloudFlashPulse[I]*=FlashDecay;
        if(CloudFlashPulse[I]<.002f)CloudFlashPulse[I]=0.f;
    }
    if(CloudFX)
    {
        CloudFX->SetWorldLocation(Base);CloudFX->SetVariablePosition(TEXT("User.CurrentPosition"),Base);
        CloudFX->SetVariableFloat(TEXT("User.RadiusX"),CloudRadiusX);CloudFX->SetVariableFloat(TEXT("User.RadiusY"),CloudRadiusY);
        CloudFX->SetVariableFloat(TEXT("User.CloudHeight"),CloudTop);CloudFX->SetVariableFloat(TEXT("User.CloudThickness"),CloudThickness);
        CloudFX->SetVariablePosition(TEXT("User.FlashPos"),CloudFlashPos[0]);CloudFX->SetVariableFloat(TEXT("User.FlashPulse"),CloudFlashPulse[0]);
        CloudFX->SetVariablePosition(TEXT("User.FlashPos2"),CloudFlashPos[1]);CloudFX->SetVariableFloat(TEXT("User.FlashPulse2"),CloudFlashPulse[1]);
    }
    if(bVolumeCloudRunning&&VolumeCloudFX)
    {
        VolumeCloudFX->SetWorldLocationAndRotation(Base+FVector(0,0,CloudTop-CloudThickness*.5f),FRotator::ZeroRotator);
        VolumeCloudFX->SetVariablePosition(TEXT("User.CurrentPosition"),Base);
        VolumeCloudFX->SetVariableFloat(TEXT("User.RadiusX"),CloudRadiusX);VolumeCloudFX->SetVariableFloat(TEXT("User.RadiusY"),CloudRadiusY);
        VolumeCloudFX->SetVariableFloat(TEXT("User.CloudHeight"),CloudTop);VolumeCloudFX->SetVariableFloat(TEXT("User.CloudThickness"),CloudThickness);
        VolumeCloudFX->SetVariablePosition(TEXT("User.FlashPos"),CloudFlashPos[0]);VolumeCloudFX->SetVariableFloat(TEXT("User.FlashPulse"),CloudFlashPulse[0]);
        VolumeCloudFX->SetVariablePosition(TEXT("User.FlashPos2"),CloudFlashPos[1]);VolumeCloudFX->SetVariableFloat(TEXT("User.FlashPulse2"),CloudFlashPulse[1]);
        if(!bDomainFading)VolumeCloudFX->SetVariableFloat(TEXT("User.Strength"),FMath::Clamp(.25f+DomainVisualAge/.22f,0.f,1.f));
    }
}
void UFPSElectricMagicComponent::ClearCloudArcs()
{
    for(auto& A:CloudArcs)if(A.IsValid())A->Destroy();
    CloudArcs.Reset();
}
void UFPSElectricMagicComponent::UpdateDomainCloudArcs()
{
    if(GetNetMode()==NM_DedicatedServer||!CloudFX||DomainVisualAge<NextCloudArc)return;
    auto* ArcSystem=Assets.IsValidIndex(16)&&Assets[16]?Cast<UNiagaraSystem>(Assets[16]):
        (Assets.IsValidIndex(1)?Cast<UNiagaraSystem>(Assets[1]):nullptr);
    USceneComponent* Anchor=bDomainAnchored?static_cast<USceneComponent*>(CloudFX.Get()):(GetOwner()?GetOwner()->GetRootComponent():nullptr);
    if(!ArcSystem||!Anchor)return;
    const FVector Origin=DomainOrigin();
    NextCloudArc=DomainVisualAge+FMath::FRandRange(.055f,.115f);
    CloudArcs.RemoveAll([](const auto& A){return !A.IsValid();});
    constexpr int32 MaxCloudArcs=16;
    if(CloudArcs.Num()>=MaxCloudArcs)return;
    const auto* Capsule=GetOwner()->FindComponentByClass<UCapsuleComponent>();
    const float Head=Capsule?Capsule->GetScaledCapsuleHalfHeight():96.f;
    const float Bottom=FMath::Max(Head+8.f,CloudTop-CloudThickness);
    const float Band=FMath::Max(4.f,CloudTop-Bottom);
    const float RX=FMath::Max(48.f,CloudRadiusX),RY=FMath::Max(48.f,CloudRadiusY);
    const float MinR=FMath::Min(RX,RY);
    auto SamplePoint=[&](float MinFrac,float MaxFrac,float MinZFrac,float MaxZFrac,float Angle)
    {
        const float R=FMath::Lerp(MinFrac,MaxFrac,FMath::Sqrt(FMath::FRand()));
        return FVector(FMath::Cos(Angle)*RX*R,FMath::Sin(Angle)*RY*R,Bottom+Band*FMath::FRandRange(MinZFrac,MaxZFrac));
    };
    auto SpawnCloudBolt=[&](const FVector& Start,const FVector& End,float Hold,float Fade,int32 Segments,float Jitter,float Width,float Brightness,bool bDetail,float DownBow)
    {
        if(CloudArcs.Num()>=MaxCloudArcs||FVector::DistSquared(Start,End)<FMath::Square(28.f))return;
        const FTransform SpawnXform(Origin);
        if(auto* Arc=GetWorld()->SpawnActorDeferred<AFPSLightningArc>(AFPSLightningArc::StaticClass(),SpawnXform,GetOwner(),Cast<APawn>(GetOwner()),ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
        {
            Arc->SetReplicates(false);
            Arc->FinishSpawning(SpawnXform);
            FLightningCast Visual;Visual.Duration=Hold;Visual.Fade=Fade;Visual.Segments=Segments;Visual.Jitter=Jitter;
            Arc->InitializeCloudArc(ArcSystem,Anchor,Start,End,Visual,Width,Brightness,bDetail,DownBow);
            CloudArcs.Add(Arc);
        }
    };
    // 1. Primary cloud-belly or rim bolt spanning visible dark storm underside.
    const bool bRim=FMath::FRand()<.35f;
    const float A0=FMath::FRandRange(0.f,2.f*PI);
    const float Sweep=(FMath::RandBool()?1.f:-1.f)*FMath::FRandRange(bRim?.55f:1.25f,bRim?1.45f:2.55f);
    const FVector P0=bRim?SamplePoint(.42f,.84f,.06f,.42f,A0):SamplePoint(.04f,.54f,.04f,.34f,A0);
    const FVector P1=bRim?SamplePoint(.45f,.86f,.18f,.68f,A0+Sweep):SamplePoint(.32f,.86f,.06f,.44f,A0+Sweep);
    const float MainHold=FMath::FRandRange(.08f,.15f),MainFade=FMath::FRandRange(.11f,.18f);
    SpawnCloudBolt(P0,P1,MainHold,MainFade,FMath::RandRange(9,13),FMath::FRandRange(.14f,.19f),
        FMath::FRandRange(.48f,.80f),FMath::FRandRange(44.f,64.f),true,bRim?0.f:Band*.08f);
    PulseCloudFlash(Origin+(P0+P1)*.5f,1.f);
    // 2. Branching fork sprouting from an interior point of the primary bolt (70% chance).
    if(CloudArcs.Num()<MaxCloudArcs&&FMath::FRand()<.70f)
    {
        const float T=FMath::FRandRange(.25f,.72f);
        const FVector ForkStart=FMath::Lerp(P0,P1,T);
        const float BaseAngle=FMath::Atan2(P1.Y-P0.Y,P1.X-P0.X);
        const float ForkAngle=BaseAngle+(FMath::RandBool()?1.f:-1.f)*FMath::FRandRange(.55f,1.35f);
        const float ForkLen=MinR*FMath::FRandRange(.36f,.72f);
        FVector ForkEnd=ForkStart+FVector(FMath::Cos(ForkAngle)*ForkLen,FMath::Sin(ForkAngle)*ForkLen,Band*FMath::FRandRange(-.10f,.20f));
        ForkEnd.X=FMath::Clamp(ForkEnd.X,-RX*.88f,RX*.88f);
        ForkEnd.Y=FMath::Clamp(ForkEnd.Y,-RY*.88f,RY*.88f);
        ForkEnd.Z=FMath::Clamp(ForkEnd.Z,Bottom+Band*.04f,Bottom+Band*.64f);
        SpawnCloudBolt(ForkStart,ForkEnd,FMath::FRandRange(.06f,.11f),FMath::FRandRange(.10f,.14f),
            FMath::RandRange(7,9),.17f,FMath::FRandRange(.30f,.48f),FMath::FRandRange(36.f,52.f),false,Band*.04f);
    }
    // 3. Simultaneous opposite-quadrant crackle (45% chance) to keep dense storm activity across the canopy.
    if(CloudArcs.Num()<MaxCloudArcs&&FMath::FRand()<.45f)
    {
        const float B0=A0+PI+FMath::FRandRange(-.65f,.65f);
        const float BSweep=(FMath::RandBool()?1.f:-1.f)*FMath::FRandRange(.85f,1.85f);
        const FVector Q0=SamplePoint(.08f,.62f,.05f,.36f,B0);
        const FVector Q1=SamplePoint(.36f,.86f,.08f,.54f,B0+BSweep);
        SpawnCloudBolt(Q0,Q1,FMath::FRandRange(.07f,.12f),FMath::FRandRange(.10f,.15f),
            FMath::RandRange(8,11),.16f,FMath::FRandRange(.36f,.62f),FMath::FRandRange(38.f,56.f),true,Band*.05f);
        PulseCloudFlash(Origin+(Q0+Q1)*.5f,.85f);
    }
}
FVector UFPSElectricMagicComponent::DomainStrikeOrigin(AActor* Target) const
{
    const FVector End=UWardBreakableGlass::TargetPoint(Target);
    const FVector Base=DomainOrigin();
    const FVector Cloud=Base+FVector(0,0,CloudTop-CloudThickness*.55f);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(StormStrikeClearance),false,GetOwner());Q.AddIgnoredActor(Target);
    const FCollisionShape Clearance=FCollisionShape::MakeSphere(8.f);
    FHitResult Block;
    if(!RangedAttackQuery::SweepSingle(GetWorld(), GetOwner(), Block,End,Cloud,FQuat::Identity,ECC_Visibility,Clearance,Q))return Cloud;
    // A beam/roof may hide the main cloud without hiding the enemy from the caster.
    // Form a short discharge in the target's own room, below its actual ceiling.
    const FVector Above=End+FVector(0,0,FMath::Clamp(float(Cloud.Z-End.Z),65.f,240.f));
    if(!RangedAttackQuery::SweepSingle(GetWorld(), GetOwner(), Block,End,Above,FQuat::Identity,ECC_Visibility,Clearance,Q))return Above;
    if(!Block.bStartPenetrating&&Block.Distance>20.f)return Block.Location-FVector(0,0,10.f);
    // Virtually no headroom: use the same body-height route used to select this target.
    return Base;
}
void UFPSElectricMagicComponent::SpawnArc(const FVector& Start,const FVector& End,const FLightningCast& Spell,bool bBeam,float ChargeRatio,float Width,bool bContactLight,float Brightness)
{
    Arcs.RemoveAll([](const auto& A){return !A.IsValid();});if(Arcs.Num()>=48)return;
    FActorSpawnParameters P;P.Owner=GetOwner();P.Instigator=Cast<APawn>(GetOwner());P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* A=GetWorld()->SpawnActor<AFPSLightningArc>(Start,FRotator::ZeroRotator,P))
    {
        if(bBeam)A->InitializeColumn(Cast<UStaticMesh>(Assets[9]),Cast<UStaticMesh>(Assets[10]),Cast<UMaterialInterface>(Assets[2]),Cast<UMaterialInterface>(Assets[11]),Start,End,Spell,ChargeRatio,Width);
        else A->InitializeArc(Cast<UNiagaraSystem>(Assets[1]),Start,End,Spell,Width,bContactLight,Brightness);
        Arcs.Add(A);
    }
}
void UFPSElectricMagicComponent::SpawnBurst(const FVector& Point,float Size,const FRotator& Rotation,UObject* System)
{
    Bursts.RemoveAll([](const auto& B){return !B.IsValid();});if(Bursts.Num()>=24)return;
    UObject* Asset=System?System:(Assets.IsValidIndex(4)?Assets[4].Get():nullptr);
    if(auto* B=UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(),Cast<UNiagaraSystem>(Asset),Point,Rotation,FVector(Size)))Bursts.Add(B);
}
void UFPSElectricMagicComponent::MuzzleFlashFX(const FVector& Start,const FVector& Dir,float Visual)
{
    // Oriented shock plate + forward-cone burst. Not replicated; the client's
    // own release path calls this too so the flash has no server round-trip.
    if(MuzzleIris){MuzzleIris->DestroyComponent();MuzzleIris=nullptr;MuzzleIrisMID=nullptr;}
    if(Assets.IsValidIndex(11)&&Assets.IsValidIndex(10)&&Assets[11]&&Assets[10])
    {
        MuzzleIris=NewObject<UStaticMeshComponent>(GetOwner());GetOwner()->AddInstanceComponent(MuzzleIris);
        MuzzleIris->SetupAttachment(GetOwner()->GetRootComponent());MuzzleIris->SetAbsolute(true,true,true);
        MuzzleIris->SetStaticMesh(Cast<UStaticMesh>(Assets[10]));MuzzleIris->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        MuzzleIris->SetCanEverAffectNavigation(false);MuzzleIris->SetCastShadow(false);MuzzleIris->SetReceivesDecals(false);
        MuzzleIrisMID=UMaterialInstanceDynamic::Create(Cast<UMaterialInterface>(Assets[11]),this);
        if(MuzzleIrisMID)MuzzleIrisMID->SetScalarParameterValue(TEXT("ColorSeed"),ChargeColorSeed);
        MuzzleIris->SetMaterial(0,MuzzleIrisMID);
        MuzzleIris->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(-Dir).ToQuat(),Start+Dir*6.f,FVector(FVector::OneVector*26.f)));
        MuzzleIris->RegisterComponent();MuzzleFlashAge=0;MuzzleFlashScale=Visual;
    }
    if(Assets.IsValidIndex(15))SpawnBurst(Start,1.15f*Visual,FRotationMatrix::MakeFromX(Dir).Rotator(),Assets[15]);
    else SpawnBurst(Start,1.2f*Visual);
}
void UFPSElectricMagicComponent::Overload(AActor* Origin,const FLightningCast& Spell,FElectricMagicRewards& Rewards,int32* OutOverloads)
{
    auto* P=Cast<APawn>(GetOwner());
    const bool bIsDomain=&Rewards==&DomainRewards;
    auto* M=bIsDomain?DomainRewardModel.Get():NetCast::AuthorityModel(P,GetWorld()?GetWorld()->GetGameInstance():nullptr);
    if(!M||!P||!IsValid(Origin)||!P->HasAuthority())return;
    int32 LocalOverloads=0;
    if(!OutOverloads)OutOverloads=&LocalOverloads;
    if(*OutOverloads>=12)return;
    ++(*OutOverloads);
    // The overloaded victim is stunned; the discharge damages nearby enemies.
    if(auto* S=UCombatStatusFormula::GetOrAdd(Origin);!S->IsImmune())
    {
        S->AddStun(Spell.OverloadStun);
        if(auto* C=Origin->FindComponentByClass<UMonsterCombatComponent>())C->ReceiveStun(P,Spell.OverloadStun,0);
        if(bIsDomain&&DomainCast.DomainOverloadShredRatio>0.f&&DomainCast.DomainOverloadShredSeconds>0.f)
            S->AddMagicResistanceShred(DomainCast.DomainOverloadShredRatio,DomainCast.DomainOverloadShredSeconds);
    }
    const FVector Discharge=UWardBreakableGlass::TargetPoint(Origin);
    if(GetNetMode()!=NM_DedicatedServer)
    {
        SpawnBurst(Discharge,.8f);
        if(Assets.IsValidIndex(5))ColdSteelSpatialAudio::PlayAtLocation(this, Cast<USoundBase>(Assets[5]), Discharge, EColdSteelAudioTier::SkillAndMagic, .4f);
    }
    if(Spell.OverloadDamage>0)UWardBreakableGlass::BreakInRadius(GetWorld(),Discharge,Spell.OverloadRange,P);
    for(auto* Target:Nearby(Discharge,Spell.OverloadRange))
        if(Target!=Origin&&Enemy(Target)&&Visible(IsValid(Origin)?Origin:nullptr,Target,Discharge))
        {
            SpawnArc(Discharge,UWardBreakableGlass::TargetPoint(Target),Spell);
            bool bSplashKilled=false;
            if(M->ApplyLightningHit(P,Target,Discharge,Spell,Spell.OverloadDamage,Rewards.Hit,false,nullptr,nullptr,0.f,&bSplashKilled))
            {
                if(bSplashKilled)
                {
                    if(bIsDomain)GrantDomainReflux(1);
                    else if(OutOverloads)++(*OutOverloads);
                }
                else
                {
                    if(bIsDomain&&DomainCast.DomainOverloadShredRatio>0.f&&DomainCast.DomainOverloadShredSeconds>0.f)
                        if(auto* TS=UCombatStatusFormula::GetOrAdd(Target);TS&&!TS->IsImmune())
                            TS->AddMagicResistanceShred(DomainCast.DomainOverloadShredRatio,DomainCast.DomainOverloadShredSeconds);
                    // Align overload splash cascade (+1 Electrified, capped at 12 overloads/cast) with Lightning Strike.
                    if(*OutOverloads<12)
                        if(auto* TS=UCombatStatusFormula::GetOrAdd(Target);TS&&!TS->IsImmune())
                            if(TS->AddElectrified(1,Spell.ElectrifyDuration,Spell.OverloadStacks,Spell.ElectricBonusPerStack,Spell.OverloadRetainedStacks))
                                Overload(Target,Spell,Rewards,OutOverloads);
                }
            }
        }
}
void UFPSElectricMagicComponent::ApplyStatus(AActor* Target,const FLightningCast& Spell,FElectricMagicRewards& Rewards,int32* OutOverloads)
{
    auto* C=Target->FindComponentByClass<UMonsterCombatComponent>();if((!C||C->IsDead())&&!UnknownSpell::IsTarget(GetOwner(),Target))return;
    auto* S=UCombatStatusFormula::GetOrAdd(Target);if(S->IsImmune())return;
    // Native stun and bell extension are shared by all electric damage hits.
    if(S->AddElectrified(ThunderHammerRunes::Stacks(Spell,Spell.ElectrifyStacks),Spell.ElectrifyDuration,Spell.OverloadStacks,Spell.ElectricBonusPerStack,Spell.OverloadRetainedStacks))Overload(Target,Spell,Rewards,OutOverloads);
}
void UFPSElectricMagicComponent::Strike()
{
    // 权威端结算；客户端 bDomainActive 仅驱动云层与倒计时——电弧经复制到达。
    if(!GetOwner()->HasAuthority())return;
    auto* P=Cast<APawn>(GetOwner());auto* M=DomainRewardModel.Get();if(!M||!P)return;
    const FVector Origin=DomainOrigin();
    TArray<AActor*> Candidates=Nearby(Origin,DomainCast.Radius);
    Candidates.RemoveAll([&](AActor* T){return !Enemy(T)||!Visible(P,T,Origin);});
    Candidates.Sort([&](const AActor& A,const AActor& B)
    {return FVector::DistSquared(Origin,A.GetActorLocation())<FVector::DistSquared(Origin,B.GetActorLocation());});
    if(Candidates.IsEmpty())return;

    const int32 BoltCount=1+FMath::Clamp(DomainCast.DomainExtraBolts,0,4);
    TSet<AActor*> UsedPrimaries;
    int32 Hits=0;
    FVector LastSoundPoint=Origin;

    for(int32 Bolt=0;Bolt<BoltCount;++Bolt)
    {
        AActor* Primary=nullptr;
        for(auto* Cand:Candidates)if(!UsedPrimaries.Contains(Cand)&&Enemy(Cand)){Primary=Cand;break;}
        if(!Primary)break;
        UsedPrimaries.Add(Primary);

        // An overload can kill the preselected next enemy. Acquire each leg only
        // after the previous leg settles, from its actual position before damage.
        TSet<AActor*> Chain;
        FFPSAttackQuery ChainSight(SCENE_QUERY_STAT(StormDomainChain),true,P);
        const float BoltScale=Bolt==0?1.f:DomainCast.DomainSubBoltDamageRatio;
        const float PrimaryToughness=Bolt==0?DomainCast.DomainToughness:0.f;
        FVector Start=DomainStrikeOrigin(Primary);
        for(int32 I=0;I<FMath::Max(1,DomainCast.Hit.Count);++I)
        {
            AActor* Target=I==0?Primary:nullptr;
            if(I>0)
            {
                const float Radius=DomainCast.Hit.ChainRange;
                double BestDistance=FMath::Square(Radius);
                for(auto* T:Nearby(Start,Radius))
                {
                    if(Chain.Contains(T))continue;
                    const double D=FVector::DistSquared(Start,T->GetActorLocation());
                    if(D<=BestDistance&&MagicOcclusion::HasExposure(GetWorld(),T,Start,ChainSight,P))
                    {Target=T;BestDistance=D;}
                }
            }
            if(!Target||!Enemy(Target))break;
            Chain.Add(Target);
            ChainSight.AddIgnoredActor(Target);
            const auto End=UWardBreakableGlass::TargetPoint(Target);
            if(I==0)SpawnBurst(Start,Bolt==0?.32f:.24f);
            SpawnArc(Start,End,DomainCast.Hit,false,1.f,Bolt==0?1.f:.82f);
            SpawnBurst(End,Bolt==0?.6f:.48f);
            const float Dmg=FMath::FloorToFloat(DomainCast.Hit.Damage*BoltScale*FMath::Pow(1.f-DomainCast.Hit.ChainDecay,I));
            bool bKilled=false;
            if(M->ApplyLightningHit(P,Target,Start,DomainCast.Hit,Dmg,DomainRewards.Hit,true,nullptr,nullptr,I==0?PrimaryToughness:0.f,&bKilled))
            {
                ++Hits;LastSoundPoint=End;
                if(bKilled)GrantDomainReflux(1);
                else
                {
                    int32 Overloads=0;
                    ApplyStatus(Target,DomainCast.Hit,DomainRewards,&Overloads);
                    GrantDomainReflux(Overloads);
                }
            }
            Start=End;
        }
    }
    DomainRewards.bMultiHit|=Hits>=2;
    if(Hits>0)MulticastDomainStrikeSound(LastSoundPoint);
}
void UFPSElectricMagicComponent::FireLance()
{
    auto* P=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();
    if(!P||!M||!Camera||!M->CommitElectricMagicRelease(TEXT("thunderLance"))){CancelPending();return;}
    const auto Spell=PendingCast;
    const float Ratio=FMath::Clamp(ChargeAge/FMath::Max(.01f,Spell.MaxCharge),.2f,1.f);
    const float Overcharge=(Spell.bMobileOverchargeCore&&Spell.OverchargeSeconds>0.f)
        ?FMath::Clamp((ChargeAge-Spell.MaxCharge)/Spell.OverchargeSeconds,0.f,1.f):0.f;
    // Uniform disk sampling matches the actual projected crosshair boundary.
    const float Radius=FMath::Sqrt(FMath::FRand())*LanceSpreadTangent(),Angle=FMath::FRand()*2.f*PI;
    const FVector Eye=Camera->GetComponentLocation(),Dir=(Camera->GetForwardVector()+Camera->GetRightVector()*Radius*FMath::Cos(Angle)
        +Camera->GetUpVector()*Radius*FMath::Sin(Angle)).GetSafeNormal();
    // 联机客人：充能量与视线方向上行，服务端权威重算命中链；本地收尾预扣账。
    if(GetWorld()->GetNetMode()==NM_Client)
    {
        NetCast::Send(P,TEXT("thunderLance"),1,Eye,Dir,0,nullptr,ChargeAge);
        M->FinishElectricMagicCast(TEXT("thunderLance"),FElectricMagicRewards());
        // Local release crack — the server-side discharge sound does not reach clients.
        if(Assets.IsValidIndex(14)&&Assets[14])ColdSteelSpatialAudio::PlayAtLocation(this, Cast<USoundBase>(Assets[14]), CastOrigin(), EColdSteelAudioTier::SkillAndMagic, 1.f);
        MuzzleFlashFX(CastOrigin(),Dir,FMath::Lerp(.55f,1.f,Ratio)*(1.f+Overcharge*.35f));
        bNetPaid=false;
        DestroyChargeVisual();if(Hands()){Hands()->TakeGesturePayment();Hands()->CancelSpellGesture(this);}
        CommittedSkill=NAME_None;bChargeAtContact=false;ChargeAge=0;
        if(auto* S=UCombatStatusFormula::GetOrAdd(P))if(Spell.Hit.CastHasteStacks>0)S->AddHaste(Spell.Hit.CastHasteStacks,Spell.Hit.CastHasteDuration);
        return;
    }
    FireLanceBody(P,M,Eye,Dir,Ratio,Overcharge,Spell);
    DestroyChargeVisual();if(Hands()){Hands()->TakeGesturePayment();Hands()->CancelSpellGesture(this);}
    CommittedSkill=NAME_None;bChargeAtContact=false;ChargeAge=0;
}
// 雷枪命中结算主体——本地/服务端共用；表现特效（柱/侧弧/爆点）经 AFPSLightningArc 复制到各端。
void UFPSElectricMagicComponent::FireLanceBody(APawn* P,UColdSteelStatusModel* M,const FVector& Eye,const FVector& Dir,float Ratio,float Overcharge,const FElectricMagicCast& Spell)
{
    const bool bOvercharged=Spell.bMobileOverchargeCore&&Overcharge>0.f;
    const float OverchargeMul=1.f+Overcharge*Spell.OverchargeDamageBonus;
    const float Visual=FMath::Lerp(.55f,1.f,Ratio)*(bOvercharged?FMath::Lerp(1.1f,1.45f,Overcharge):1.f);
    const float BeamWidthScale=FMath::Max(.5f,Spell.BeamVisualWidthScale)*(bOvercharged?FMath::Lerp(1.15f,Spell.OverchargeBeamWidthScale,Overcharge):1.f);
    const FVector Start=CastOrigin();
    const auto Targets=Nearby(Eye+Dir*Spell.Hit.Range*.5f,Spell.Hit.Range*.5f+Spell.HalfWidth+140.f);
    FFPSAttackQuery Walls(SCENE_QUERY_STAT(ThunderLanceWalls),true,P);for(auto* T:Targets)Walls.AddIgnoredActor(T);

    // Trace beam segments: when Overcharged, punch cleanly through up to 2.0 m of cover / thin walls / IceWalls.
    TArray<TPair<float,FVector>> Segments;
    Segments.Emplace(0.f,Eye);
    FHitResult EndHit;
    bool Blocked=false;
    FVector CurStart=Eye;
    FVector End=Eye+Dir*Spell.Hit.Range;
    float RemainingPierceCM=bOvercharged?Spell.OverchargeWallPierceCM:0.f;
    const FCollisionShape PierceProbe=FCollisionShape::MakeSphere(2.f);
    for(int32 Step=0;Step<3;++Step)
    {
        FHitResult Hit;
        if(!MagicOcclusion::TraceBlocker(GetWorld(),CurStart,Eye+Dir*Spell.Hit.Range,Walls,Hit,P))
        {
            Blocked=false;
            End=Eye+Dir*Spell.Hit.Range;
            break;
        }
        EndHit=Hit;
        End=Hit.ImpactPoint;
        Blocked=true;
        if(!bOvercharged)break;
        if(auto* Pane=Cast<UWardBreakableGlass>(Hit.GetComponent()))
        {
            Pane->BreakAt(Hit.ImpactPoint,Dir);
            SpawnBurst(Hit.ImpactPoint,.85f,Dir.Rotation());
            CurStart=Hit.ImpactPoint+Dir*6.f;
            if(FVector::DotProduct(CurStart-Eye,Dir)>=Spell.Hit.Range-10.f)break;
            continue;
        }
        if(RemainingPierceCM<=8.f)break;
        bool bFoundExit=false;
        FVector ExitPoint=FVector::ZeroVector;
        float UsedDepth=0.f;
        for(float Depth=12.f;Depth<=RemainingPierceCM;Depth+=8.f)
        {
            const FVector Probe=Hit.ImpactPoint+Dir*Depth;
            if(FVector::DotProduct(Probe-Eye,Dir)>=Spell.Hit.Range-8.f)break;
            if(!GetWorld()->OverlapBlockingTestByChannel(Probe,FQuat::Identity,ECC_Visibility,PierceProbe,Walls))
            {
                bFoundExit=true;
                ExitPoint=Probe;
                UsedDepth=Depth;
                break;
            }
        }
        if(!bFoundExit)break;
        if(Cast<AFPSIceWall>(Hit.GetActor()))
            UGameplayStatics::ApplyPointDamage(Hit.GetActor(),Spell.Hit.Damage*Ratio*Spell.ChargeBonus*OverchargeMul,Dir,Hit,P->GetController(),P,ULightningDamage::StaticClass());
        SpawnBurst(Hit.ImpactPoint,.95f,(-Dir).Rotation());
        SpawnBurst(ExitPoint,1.15f,Dir.Rotation());
        RemainingPierceCM-=UsedDepth;
        CurStart=ExitPoint;
        Segments.Emplace(FVector::DotProduct(ExitPoint-Eye,Dir),ExitPoint);
        Blocked=false;
    }

    const float Reach=FVector::DotProduct(End-Eye,Dir);
    SpawnArc(Start,End,Spell.Hit,true,Ratio,BeamWidthScale);MuzzleFlashFX(Start,Dir,Visual);FElectricMagicRewards Rewards;
    int32 RefluxTriggers=0;
    auto AddReflux=[&](int32 Count)
    {
        if(Count<=0||Spell.RefluxMaxTriggers<=0)return;
        RefluxTriggers=FMath::Min(Spell.RefluxMaxTriggers,RefluxTriggers+Count);
    };
    // Radial lightning fan in the plane perpendicular to the launch axis —
    // the same real-arc language as the beam coils, not sprite shrapnel.
    {
        FLightningCast Fan=Spell.Hit;Fan.Duration=.09f;Fan.Fade=.2f;Fan.Segments=5;Fan.Jitter=.3f;
        FVector T1,T2;Dir.FindBestAxisVectors(T1,T2);
        for(int32 I=0;I<6;++I)
        {
            const float A=float(I)*1.0472f+FMath::FRandRange(-.35f,.35f);
            const FVector Out=(T1*FMath::Cos(A)+T2*FMath::Sin(A)).GetSafeNormal();
            SpawnArc(Start+Dir*8.f,Start+Dir*8.f+Out*FMath::FRandRange(150.f,260.f)*Visual,Fan,false,1.f,.85f*BeamWidthScale,false,42.f);
        }
    }
    // Discharge crack at the muzzle; the existing tail plays at the endpoint below.
    if(Assets.IsValidIndex(14)&&Assets[14])ColdSteelSpatialAudio::PlayAtLocation(this, Cast<USoundBase>(Assets[14]), Start, EColdSteelAudioTier::SkillAndMagic, bOvercharged?1.2f:1.f);
    // Real lightning bolts coiling the column: the same chain-arc renderer as
    // target-contact arcs, with a tight jitter envelope hugging the beam.
    {
        FLightningCast Wrap=Spell.Hit;Wrap.Duration=Spell.Hit.Duration+.1f;Wrap.Fade=FMath::Max(Spell.Hit.Fade,.5f);
        Wrap.Segments=26;Wrap.Jitter=.042f;
        const int32 CoilCount=bOvercharged?6:4;
        for(int32 I=0;I<CoilCount;++I)SpawnArc(Start,End,Wrap,false,1.f,1.2f*BeamWidthScale,false,bOvercharged?68.f:52.f);
    }
    auto SegmentOriginFor=[&](float Along)
    {
        FVector Origin=Eye;
        for(const auto& Seg:Segments)if(Seg.Key<=Along)Origin=Seg.Value;else break;
        return Origin;
    };
    TArray<TPair<float,AActor*>> Ordered;
    for(auto* T:Targets)
    {
        const FVector Offset=UWardBreakableGlass::TargetPoint(T)-Eye;const float Along=FVector::DotProduct(Offset,Dir);
        FVector BoundsOrigin,Extent;T->GetActorBounds(true,BoundsOrigin,Extent);
        const float BodyRadius=FMath::Min(Extent.X,Extent.Y)*.6f;
        const FVector SegOrigin=SegmentOriginFor(Along);
        if(Along>0&&Along<=Reach&&(Offset-Dir*Along).Size()<=Spell.HalfWidth+BodyRadius&&MagicOcclusion::HasExposure(GetWorld(),T,SegOrigin,Walls,P))Ordered.Emplace(Along,T);
    }
    Ordered.Sort([](const auto& A,const auto& B){return A.Key<B.Key;});
    int32 PierceIndex=0;
    for(const auto& Entry:Ordered)
    {
        auto* T=Entry.Value;if(!Enemy(T))continue;
        const auto* Status=T->FindComponentByClass<UCombatStatusFormula>();
        const int32 RawStacks=Status?Status->ElectrifiedCount():0;
        const int32 EffectiveStacks=Spell.MaxElectrifyBonusStacks>0?FMath::Min(RawStacks,Spell.MaxElectrifyBonusStacks):RawStacks;
        const FVector SegOrigin=SegmentOriginFor(Entry.Key);
        FFPSAttackQuery Direct(SCENE_QUERY_STAT(ThunderLanceWeakpoint),true,P);for(auto* Other:Targets)if(Other!=T)Direct.AddIgnoredActor(Other);
        FHitResult BoneHit;const bool DirectContact=RangedAttackQuery::LineTraceSingle(GetWorld(), GetOwner(), BoneHit,SegOrigin,End,ECC_Visibility,Direct)&&BoneHit.GetActor()==T;
        const bool bHeadshot=DirectContact&&ColdSteelSkills::IsCriticalHit(BoneHit);
        const float PierceMul=1.f+float(FMath::Min(PierceIndex,Spell.PierceRampMaxStacks))*Spell.PierceRampPerTarget;
        const float EffectiveChargeMul=FMath::Min(1.45f,Spell.ChargeBonus*OverchargeMul);
        const float Damage=FMath::FloorToFloat(Spell.Hit.Damage*Ratio*EffectiveChargeMul*PierceMul*(1.f+EffectiveStacks*Spell.StackDamage));
        FLightningCast HitSpell=Spell.Hit;
        if(bHeadshot&&Spell.HeadshotCritDamageBonus>0.f)HitSpell.CriticalDamageBonus+=Spell.HeadshotCritDamageBonus;
        bool bKilled=false;
        if(M->ApplyLightningHit(P,T,SegOrigin,HitSpell,Damage,Rewards.Hit,true,DirectContact?&BoneHit:nullptr,nullptr,Spell.LanceToughness,&bKilled))
        {
            ++PierceIndex;
            const FVector HitPoint=UWardBreakableGlass::TargetPoint(T);
            // A short snapped bolt ties the beam to each pierced target.
            FLightningCast Side=Spell.Hit;Side.Duration=.10f;Side.Fade=.25f;Side.Segments=5;Side.Jitter=.22f;
            SpawnArc(Eye+Dir*Entry.Key,HitPoint,Side,false,1.f,1.1f*BeamWidthScale,false,40.f);
            SpawnBurst(HitPoint,(1+FMath::Min(5,RawStacks)*.08f)*Visual);
            if(bHeadshot)AddReflux(1);
            if(bKilled)AddReflux(1);
            if(!bKilled)
            {
                if(auto* C=T->FindComponentByClass<UMonsterCombatComponent>();C&&!C->IsDead())
                {
                    C->ReceiveMeleeKnockback(P,Spell.Knockback);
                    if(bOvercharged&&Spell.OverchargeStunSeconds>0.f&&!CombatControl::IsImmune(T))C->ReceiveStun(P,Spell.OverchargeStunSeconds,0.f);
                }
                if(UnknownSpell::IsTarget(P,T))
                    if(auto* Character=Cast<ACharacter>(T))Character->LaunchCharacter(Dir*Spell.Knockback,false,false);
                if(auto* S=UCombatStatusFormula::GetOrAdd(T);S&&!S->IsImmune())
                {
                    if(bOvercharged&&Spell.OverchargeStunSeconds>0.f)
                        S->AddStunWithExtension(Spell.OverchargeStunSeconds,Spell.Hit.StunExtensionSeconds);
                    if(Spell.MagicShredRatio>0.f&&Spell.MagicShredSeconds>0.f&&(Ratio>=.99f||RawStacks>=Spell.MagicShredMinElectrify))
                        S->AddMagicResistanceShred(Spell.MagicShredRatio,Spell.MagicShredSeconds);
                }
                int32 Overloads=0;
                ApplyStatus(T,Spell.Hit,Rewards,&Overloads);
                AddReflux(Overloads);
                TryTriggerStormResonance(T);
            }
        }
    }
    if(Blocked)
    {
        if(auto* Pane=Cast<UWardBreakableGlass>(EndHit.GetComponent()))Pane->BreakAt(EndHit.ImpactPoint,Dir);
        else if(Cast<AFPSIceWall>(EndHit.GetActor()))UGameplayStatics::ApplyPointDamage(EndHit.GetActor(),Spell.Hit.Damage*Ratio*Spell.ChargeBonus*OverchargeMul,Dir,EndHit,P->GetController(),P,ULightningDamage::StaticClass());
    }
    const FVector ExitDir=Blocked?EndHit.ImpactNormal:-Dir;
    const float VisualEndRadius=FMath::Max(Spell.EndRadius,Spell.EndBlastRadiusCM);
    SpawnBurst(End,VisualEndRadius/135.f*1.875f*Visual,ExitDir.Rotation());
    // Endpoint electromagnetic shock detonation (pierceSurge specialization).
    if(Spell.EndBlastRadiusCM>0.f&&Spell.EndBlastDamageRatio>0.f)
    {
        UWardBreakableGlass::BreakInRadius(GetWorld(),End,Spell.EndBlastRadiusCM,P);
        const FVector BlastOrigin=End+ExitDir*14.f;
        const float BlastDamage=FMath::FloorToFloat(Spell.Hit.Damage*Ratio*Spell.ChargeBonus*OverchargeMul*Spell.EndBlastDamageRatio);
        FLightningCast BlastStatus=Spell.Hit;
        BlastStatus.ElectrifyStacks=Spell.EndBlastElectrifyStacks;
        FCollisionQueryParams BlastQ(SCENE_QUERY_STAT(ThunderLanceEndBlast),false,P);
        for(auto* Target:Nearby(End,Spell.EndBlastRadiusCM))
        {
            if(!Enemy(Target)||!MagicOcclusion::HasExposure(GetWorld(),Target,BlastOrigin,BlastQ,P))continue;
            const FVector TargetPt=UWardBreakableGlass::TargetPoint(Target);
            FLightningCast BlastArc=Spell.Hit;BlastArc.Duration=.14f;BlastArc.Fade=.28f;BlastArc.Segments=6;BlastArc.Jitter=.26f;
            SpawnArc(End,TargetPt,BlastArc,false,1.f,1.05f,true,58.f);
            bool bBlastKilled=false;
            if(M->ApplyLightningHit(P,Target,BlastOrigin,Spell.Hit,BlastDamage,Rewards.Hit,true,nullptr,nullptr,Spell.LanceToughness*.5f,&bBlastKilled))
            {
                if(bBlastKilled)AddReflux(1);
                else if(Spell.EndBlastElectrifyStacks>0)
                {
                    int32 Overloads=0;
                    ApplyStatus(Target,BlastStatus,Rewards,&Overloads);
                    AddReflux(Overloads);
                }
            }
        }
    }
    Rewards.bMultiHit=Rewards.Hit.Hits>=2;
    // Residual discharge arcs scatter off the endpoint: along the wall on a
    // block, or sprayed back down the flight cone on an air end.
    {
        FLightningCast Res=Spell.Hit;Res.Duration=.12f;Res.Fade=.3f;Res.Segments=4;Res.Jitter=.3f;
        FVector T1,T2;ExitDir.FindBestAxisVectors(T1,T2);
        for(int32 I=0;I<(Blocked?3:2);++I)
        {
            const FVector Scatter=(T1*FMath::FRandRange(-1.f,1.f)+T2*FMath::FRandRange(-1.f,1.f)+ExitDir*FMath::FRandRange(.15f,.6f)).GetSafeNormal();
            SpawnArc(End,End+Scatter*FMath::FRandRange(160.f,320.f),Res,false,1.f,.8f,false,35.f);
        }
    }
    ColdSteelSpatialAudio::PlayAtLocation(this, Cast<USoundBase>(Assets[5]), End, EColdSteelAudioTier::SkillAndMagic, .8f);
    if(auto* PC=Cast<APlayerController>(P->GetController());PC&&PC->PlayerCameraManager)
    {const auto* Setting=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Camera.Shake"));const float Scale=Setting?Setting->GetFloat():1.f;if(Scale>0)PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(),(bOvercharged?1.05f:.7f)*Scale);}
    Rewards.RefluxCooldownRefund=Spell.RefluxCooldownRefund*float(RefluxTriggers);
    Rewards.RefluxManaRefund=Spell.RefluxManaRefund*float(RefluxTriggers);
    GrantCastBuffs(Spell.Hit);M->FinishElectricMagicCast(TEXT("thunderLance"),Rewards);
}
void UFPSElectricMagicComponent::ReleaseLance()
{
    if(QueuedSkill==TEXT("thunderLance")){QueuedSkill=NAME_None;return;}
    if(!IsCharging())return;
    if(PendingCast.bRequiresStaff)if(auto* M=Model();M&&!M->HasEquippedStaff()){CancelPending();Feedback(TEXT("thunderLance"),TEXT("需要法杖"));return;}
    if(bChargeAtContact&&ChargeAge>=PendingCast.MinCharge)FireLance();
    else{CancelPending();Feedback(TEXT("thunderLance"),FString::Printf(TEXT("蓄力不足 %.2f 秒"),PendingCast.MinCharge));}
}
void UFPSElectricMagicComponent::CancelPending(bool bRefund)
{
    const FName Skill=CommittedSkill;QueuedSkill=CommittedSkill=NAME_None;bChargeAtContact=false;ChargeAge=0;
    DestroyChargeVisual();
    if(MuzzleIris){MuzzleIris->DestroyComponent();MuzzleIris=nullptr;MuzzleIrisMID=nullptr;}
    if(bRefund&&!Skill.IsNone())if(auto* M=Model())M->RefundUnreleasedCast(Hands()?Hands()->TakeGesturePayment():0.f,Skill);
    // 联机客人：凝聚/充能期取消——上报服务端退预留。
    if(bRefund&&!Skill.IsNone()&&GetWorld()&&GetWorld()->GetNetMode()==NM_Client&&bNetPaid)
    {
        if(Skill==TEXT("stormDomain"))DomainCancelledCastId=DomainLocalCastId;
        NetCast::Send(GetOwner(),Skill,2,FVector::ZeroVector,FVector::UpVector,0,nullptr,0,FVector::ForwardVector,
            Skill==TEXT("stormDomain")?DomainLocalCastId:0);
    }
    bNetPaid=false;
    if(Hands())Hands()->CancelSpellGesture(this);
}
// ── 联机服务端入口：风暴域权威激活 / 雷枪充能射线重算 ──
bool UFPSElectricMagicComponent::NetRelease(APawn* Caster,const FColdSteelNetCastRequest& Req,UColdSteelStatusModel* Shadow,const FElectricMagicCast& Spell)
{
    if(!Caster||!Caster->HasAuthority()||!Shadow)return false;
    if(Spell.bRequiresStaff&&!Shadow->HasEquippedStaff())return false;
    if(Req.SkillId==TEXT("stormDomain"))
    {
        if(!Req.CastId||(!UnknownSpell::IsCaster(Caster)&&!Shadow->CommitElectricMagicRelease(Req.SkillId)))return false;
        PendingCast=Spell;StartDomain(Spell,Req.CastId,Shadow);
        GrantCastBuffs(Spell.Hit);
        return true;
    }
    // thunderLance：客人上报充能量+视线方向，服务端重算命中链。
    NetEndLanceCharge();
    if((GetNetMode()!=NM_DedicatedServer&&!bAssetsReady)||(!UnknownSpell::IsCaster(Caster)&&!Shadow->CommitElectricMagicRelease(Req.SkillId)))return false;
    const float MaxHold=Spell.MaxCharge+(Spell.bMobileOverchargeCore?Spell.OverchargeSeconds:0.f);
    const float Charge=FMath::Clamp(Req.Charge,0.f,MaxHold);
    const float Ratio=FMath::Clamp(Charge/FMath::Max(.01f,Spell.MaxCharge),.2f,1.f);
    const float Overcharge=(Spell.bMobileOverchargeCore&&Spell.OverchargeSeconds>0.f)
        ?FMath::Clamp((Charge-Spell.MaxCharge)/Spell.OverchargeSeconds,0.f,1.f):0.f;
    const FVector Eye=Caster->GetPawnViewLocation();
    const FVector Dir=Req.AimNormal.IsNearlyZero()?Caster->GetViewRotation().Vector():Req.AimNormal.GetSafeNormal();
    PendingCast=Spell;
    FireLanceBody(Caster,Shadow,Eye,Dir,Ratio,Overcharge,Spell);
    return true;
}
void UFPSElectricMagicComponent::NetCastRejected(uint8 /*Phase*/,uint8 /*Code*/)
{
    bNetPaid=false;
    if(!CommittedSkill.IsNone())
    {
        if(auto* M=Model())M->RefundUnreleasedCast(Hands()?Hands()->TakeGesturePayment():0.f,CommittedSkill);
        Feedback(CommittedSkill,TEXT("施法失败"));
    }
    QueuedSkill=NAME_None;CommittedSkill=NAME_None;bChargeAtContact=false;DestroyChargeVisual();
    if(auto* H=Hands())H->CancelSpellGesture(this);
}
void UFPSElectricMagicComponent::NetCastCancelled(uint8 /*Phase*/)
{
    bNetPaid=false;
}
void UFPSElectricMagicComponent::ClearEffects()
{
    NetEndLanceCharge();
    CancelPending();FinishDomain(false);ClearCloudArcs();ReleaseVolumeCloud(true);
    for(auto& A:Arcs)if(A.IsValid())A->Destroy();Arcs.Reset();
    for(auto& B:Bursts)if(B.IsValid())B->DestroyComponent();Bursts.Reset();
}
void UFPSElectricMagicComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(const auto* H=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();H&&H->IsDead()){ClearEffects();return;}
    PrepareVolumeCloud();
    const auto* PC=Cast<APlayerController>(Cast<APawn>(GetOwner())->GetController());const auto* S=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
    if(!CommittedSkill.IsNone()&&((S&&(S->IsStunned()||S->IsFrozen()||S->IsPetrified()))||!Hands()||!Hands()->IsSpellGesture(this)||AFPSGAMEPlayerController::BlocksActionContinuation(PC)))CancelPending();
    // 蓄力/手势期间切走法杖：未释放取消并按原路退蓝清冷却（与冰墙一致）。
    if(!CommittedSkill.IsNone()&&PendingCast.bRequiresStaff)
        if(const auto* M=Model();M&&!M->HasEquippedStaff()){const FName Skill=CommittedSkill;CancelPending();Feedback(Skill,TEXT("需要法杖"));}
    ServiceQueue();
    // Muzzle shock plate: ~160ms expand+fade along the launch axis.
    if(MuzzleIris)
    {
        MuzzleFlashAge+=Delta;const float FT=MuzzleFlashAge/.16f;
        if(FT>=1.f){MuzzleIris->DestroyComponent();MuzzleIris=nullptr;MuzzleIrisMID=nullptr;}
        else
        {
            const float Ease=1-FMath::Pow(1-FT,2.2f);
            MuzzleIris->SetWorldScale3D(FVector(FVector::OneVector*FMath::Lerp(26.f,230.f*MuzzleFlashScale,Ease)));
            if(MuzzleIrisMID){MuzzleIrisMID->SetScalarParameterValue(TEXT("Strength"),(1-FT)*1.7f);MuzzleIrisMID->SetScalarParameterValue(TEXT("Clock"),MuzzleFlashAge);MuzzleIrisMID->SetScalarParameterValue(TEXT("FirePower"),1.f-FT*.5f);}
        }
    }
    if(IsCharging()&&bChargeAtContact)
    {
        const float MaxHold=PendingCast.MaxCharge+(PendingCast.bMobileOverchargeCore?PendingCast.OverchargeSeconds:0.f);
        ChargeAge=FMath::Min(ChargeAge+Delta,MaxHold);
        // Refresh the existing gesture endpoint hold; full charge / overcharge waits for release.
        if(Hands())Hands()->ContinueSpellRelease(this,.75f,false);
        UpdateChargeVisual();
    }
    if(bDomainActive)
    {
        DomainAge=FMath::Max(0.f,float(DomainClock()-DomainStartedAt));DomainVisualAge+=Delta;
        if(!bDomainFading&&!CloudFX)SpawnDomainFX();
        PlayDomainStartSound();
        UpdateDomainCloud(Delta);
        if(!bDomainFading)UpdateDomainCloudArcs();
        if(!bDomainFading&&DomainAge>=DomainCast.Duration)
            FadeDomain();
        if(bDomainFading)
        {
            const float FadeAge=float(DomainClock()-DomainEndedAt);
            const float FadeStrength=FMath::Clamp(1-FadeAge/.6f,0.f,1.f);
            if(CloudFX)CloudFX->SetVariableFloat(TEXT("User.Strength"),FadeStrength);
            if(bVolumeCloudRunning&&VolumeCloudFX)VolumeCloudFX->SetVariableFloat(TEXT("User.Strength"),FadeStrength);
            if(FadeAge>=.6f)FinishDomain(false);
        }
        else if(DomainAge>=NextStrike){Strike();NextStrike=DomainAge+DomainCast.StrikeSeconds;}
    }
}
void UFPSElectricMagicComponent::EndPlay(EEndPlayReason::Type Reason)
{FinishDomainForRemoval();if(AssetLoad)AssetLoad->CancelHandle();ClearEffects();Super::EndPlay(Reason);}
