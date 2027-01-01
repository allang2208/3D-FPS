#include "FPSMeteorStrike.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "MeteorAssets.h"
#include "../Weapons/ThermalTargetSubsystem.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "FireMagicArea.h"
#include "FPSFireMagicComponent.h"
#include "FPSFireballProjectile.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/AudioComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "Net/UnrealNetwork.h"
#include "NetCastUtils.h"

namespace
{
// Original level-one radii (cm). Geometry follows the same replicated snapshot
// as damage/preview, so the new 3x range also produces a 3x level-one rock.
float MeteorBodyScale(const FFireMagicCast& Spell){return Spell.Radius/217.5f;}
// Flame sample points are baked from the rock mesh in its normalized local
// space. Keep those roots on the rotating rock while tongues bend up the wake.
void UpdateMeteorFlameSurface(UNiagaraComponent* Flame,const UStaticMeshComponent* Body)
{
    const FQuat Rotation=Body->GetComponentQuat();
    Flame->SetVariableVec3(TEXT("User.RockAxisX"),Rotation.GetAxisX());
    Flame->SetVariableVec3(TEXT("User.RockAxisY"),Rotation.GetAxisY());
    Flame->SetVariableVec3(TEXT("User.RockAxisZ"),Rotation.GetAxisZ());
}
}

AFPSMeteorStrike::AFPSMeteorStrike()
{
    PrimaryActorTick.bCanEverTick=true;
    Root=CreateDefaultSubobject<USceneComponent>(TEXT("Root"));SetRootComponent(Root);
    Rock=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MeteorRock"));Rock->SetupAttachment(Root);Rock->SetCollisionEnabled(ECollisionEnabled::NoCollision);Rock->SetCastShadow(false);
    Mantle=CreateDefaultSubobject<UNiagaraComponent>(TEXT("MeteorFire"));Mantle->SetupAttachment(Rock);Mantle->SetAutoActivate(false);
    Trail=CreateDefaultSubobject<UNiagaraComponent>(TEXT("MeteorTrail"));Trail->SetupAttachment(Root);Trail->SetAutoActivate(false);
    GroundFlames=CreateDefaultSubobject<UNiagaraComponent>(TEXT("LavaField"));GroundFlames->SetupAttachment(Root);GroundFlames->SetAutoActivate(false);
    Glow=CreateDefaultSubobject<UPointLightComponent>(TEXT("Glow"));Glow->SetupAttachment(Rock);Glow->SetCastShadows(false);Glow->SetLightColor(FLinearColor(1,.22f,.035f));
    Glow->SetVisibility(false);
    Burning=CreateDefaultSubobject<UAudioComponent>(TEXT("Burning"));Burning->SetupAttachment(Root);Burning->bAutoActivate=false;
    bReplicates=true; // 联机：服务端权威伤害；远端副本重演坠落/撞击/熔岩表现
}
void AFPSMeteorStrike::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSMeteorStrike,NetCaster);
    DOREPLIFETIME(AFPSMeteorStrike,NetCast);
    DOREPLIFETIME(AFPSMeteorStrike,NetDestination);
    DOREPLIFETIME(AFPSMeteorStrike,NetNormal);
    DOREPLIFETIME(AFPSMeteorStrike,NetStartedAt);
    DOREPLIFETIME(AFPSMeteorStrike,NetStarfallTargets);
}
void AFPSMeteorStrike::OnRep_StarfallTargets()
{
    BuildStarfallShards();
}
double AFPSMeteorStrike::ServerClock() const
{const auto* State=GetWorld()->GetGameState();return State?State->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();}
// Late replicas resume the server timeline; assets never gate damage or restart age.
void AFPSMeteorStrike::NetInit()
{
    if(bNetInit||NetCast.Damage<=0||NetStartedAt<0.||!GetWorld()->GetGameState())return;
    // The impact area can be relevant before (or without) its distant caster.
    // Reconstruct visuals from the replicated snapshot and the server clock.
    const float TotalLifetime=NetCast.FallSeconds+NetCast.Duration+(NetCast.bStarfallCore?NetCast.StarfallExtendDuration:0.f);
    if(ServerClock()-NetStartedAt>=TotalLifetime){Destroy();return;}
    if(InitializeStrike(NetCaster,NetCast,NetDestination,NetNormal))bNetInit=true;
}
bool AFPSMeteorStrike::InitializeStrike(APawn* Caster,const FFireMagicCast& Spell,const FVector& Point,const FVector& SurfaceNormal)
{
    Shooter=Caster;CastSnapshot=Spell;Destination=Point;Normal=SurfaceNormal.GetSafeNormal();NextLavaTick=Spell.TickSeconds;
    if(HasAuthority())
    {
        NetCaster=Caster;NetCast=Spell;NetDestination=Point;NetNormal=Normal;NetStartedAt=ServerClock();
        RewardModel=NetCast::AuthorityModel(Caster,GetGameInstance());
    }
    SetActorLocation(Point);
    // Dramatic ~28-deg celestial slant entry across the sky while preserving
    // exact non-colliding arrival at Destination in CastSnapshot.FallSeconds.
    FVector SkyBack=FVector(-.84f,-.54f,0.f).GetSafeNormal();
    if(Caster)
    {
        const FVector Fwd2D=Caster->GetActorForwardVector().GetSafeNormal2D();
        if(!Fwd2D.IsNearlyZero())
        {
            const FVector Right2D=FVector(-Fwd2D.Y,Fwd2D.X,0.f);
            SkyBack=(-Fwd2D*.88f+Right2D*.47f).GetSafeNormal();
        }
    }
    Start=Point+FVector(0,0,1550.f)+SkyBack*825.f;Rock->SetWorldLocation(Start);
    if(GetNetMode()!=NM_DedicatedServer)
    {
        TArray<FSoftObjectPath> Paths;bool Ready=true;
        for(const TCHAR* Path:MeteorSpellAssets::Visuals){Paths.Add(FSoftObjectPath(Path));Ready&=Paths.Last().ResolveObject()!=nullptr;}
        if(Ready)PrepareVisuals();
        else VisualLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate::CreateWeakLambda(this,[this](){PrepareVisuals();}));
    }
    return true;
}
void AFPSMeteorStrike::PrepareVisuals()
{
    if(IsActorBeingDestroyed()||bVisualsReady)return;
    auto* Mesh=Cast<UStaticMesh>(FSoftObjectPath(MeteorSpellAssets::Rock).ResolveObject());
    auto* Material=Cast<UMaterialInterface>(FSoftObjectPath(MeteorSpellAssets::RockMaterial).ResolveObject());
    auto* Fire=Cast<UNiagaraSystem>(FSoftObjectPath(MeteorSpellAssets::Mantle).ResolveObject());
    auto* Tail=Cast<UNiagaraSystem>(FSoftObjectPath(MeteorSpellAssets::Trail).ResolveObject());
    PreImpactSystem=Cast<UNiagaraSystem>(FSoftObjectPath(MeteorSpellAssets::PreImpact).ResolveObject());
    auto* Ground=Cast<UNiagaraSystem>(FSoftObjectPath(MeteorSpellAssets::GroundFire).ResolveObject());
    ImpactSystem=Cast<UNiagaraSystem>(FSoftObjectPath(MeteorSpellAssets::Impact).ResolveObject());
    LandSound=Cast<USoundBase>(FSoftObjectPath(MeteorSpellAssets::LandSound).ResolveObject());
    Burning->SetSound(Cast<USoundBase>(FSoftObjectPath(MeteorSpellAssets::BurnSound).ResolveObject()));
    HeatMaterial=Cast<UMaterialInterface>(FSoftObjectPath(MeteorSpellAssets::HeatMaterial).ResolveObject());
    ScorchMaterial=Cast<UMaterialInterface>(FSoftObjectPath(MeteorSpellAssets::Scorch).ResolveObject());
    if(!Mesh||!Material||!Fire||!Tail||!Ground||!ImpactSystem)return;
    const auto& Spell=CastSnapshot;
    bVisualsReady=true;
    Glow->SetVisibility(true);
    Glow->SetIntensityUnits(ELightUnits::Lumens);
    Rock->SetStaticMesh(Mesh);
    RockMID=UMaterialInstanceDynamic::Create(Material,this);
    Rock->SetMaterial(0,RockMID?static_cast<UMaterialInterface*>(RockMID):Material);
    const FVector EntryDir=(Destination-Start).GetSafeNormal();
    if(RockMID)
    {
        RockMID->SetScalarParameterValue(TEXT("Heat"),1.f);
        RockMID->SetVectorParameterValue(TEXT("FlightDir"),FLinearColor(EntryDir.X,EntryDir.Y,EntryDir.Z,0.f));
    }
    const float Diameter=FMath::Max(1.f,Mesh->GetBounds().BoxExtent.GetMax()*2);
    const float BodyScale=MeteorBodyScale(Spell);
    Rock->SetRelativeScale3D(FVector(88.f*BodyScale/Diameter));
    InitialRockRotation=FRotator(FMath::FRandRange(-30.f,30.f),FMath::FRandRange(-180.f,180.f),FMath::FRandRange(-25.f,25.f)).Quaternion();
    SpinAxis=FVector(.36f,.77f,.19f).GetSafeNormal();Rock->SetWorldRotation(InitialRockRotation);
    const float Elapsed=FMath::Max(0.f,float(ServerClock()-NetStartedAt));
    const float T=FMath::Clamp(Elapsed/FMath::Max(.05f,Spell.FallSeconds),0.f,1.f);
    Rock->SetWorldLocation(FMath::Lerp(Start,Destination+Normal*(30*BodyScale),.28f*T+.72f*T*T));Mantle->SetAsset(Fire);Mantle->SetAbsolute(false,true,true);Mantle->SetWorldRotation(FRotator::ZeroRotator);Mantle->SetWorldScale3D(FVector(BodyScale));Mantle->SetVariableFloat(TEXT("User.Fade"),1.f);
    UpdateMeteorFlameSurface(Mantle,Rock);
    Mantle->SetVariableVec3(TEXT("User.FlightDirection"),EntryDir);Mantle->SetVariableFloat(TEXT("User.FlightSpeed"),2400.f);Mantle->Activate(true);
    const FVector TrailStart=Rock->GetComponentLocation();
    Trail->SetAsset(Tail);Trail->SetWorldLocation(TrailStart);Trail->SetVariableVec3(TEXT("User.FlightDirection"),EntryDir);Trail->SetVariableFloat(TEXT("User.FlightSpeed"),2400.f);
    // World-space trail particles need an explicit size/width input; component
    // scaling would not scale their world-space births along the swept path.
    Trail->SetVariableFloat(TEXT("User.VisualScale"),BodyScale);
    Trail->SetVariablePosition(TEXT("User.PreviousPosition"),TrailStart);Trail->SetVariablePosition(TEXT("User.CurrentPosition"),TrailStart);Trail->SetVariableFloat(TEXT("User.Fade"),1);Trail->Activate(true);
    if(!bImpacted&&PreImpactSystem&&Elapsed<Spell.FallSeconds*.85f)
    {
        if(auto* PreFX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,PreImpactSystem,Destination+Normal*4.f,FRotationMatrix::MakeFromZ(Normal).Rotator(),FVector::OneVector,true,false,ENCPoolMethod::AutoRelease))
        {
            PreFX->SetVariableFloat(TEXT("User.ImpactRadius"),Spell.Radius);
            PreFX->SetVariableFloat(TEXT("User.FallSeconds"),FMath::Max(.12f,Spell.FallSeconds-Elapsed));
            PreFX->Activate(true);
        }
    }
    PrepareGroundFire(Ground);
    Glow->SetLightColor(FLinearColor(1.f,.42f,.08f));
    Glow->SetAttenuationRadius(900.f*BodyScale);Glow->SetIntensity(5200.f);
    UThermalTargetSubsystem::RegisterFire(Mantle,FVector(58*BodyScale));
    if(bImpacted)PresentImpact(false);
}
void AFPSMeteorStrike::DamageArea(bool bExplosion)
{
    if(!HasAuthority())return; // 伤害只在权威端结算；远端副本只演撞击特效
    APawn* Caster=Shooter.Get();auto* M=RewardModel.Get();if(!M||!Caster)return;
    const float Radius=bExplosion?CastSnapshot.Radius:CastSnapshot.AuraRadius;
    if((bExplosion?CastSnapshot.Damage:CastSnapshot.AuraDamage)>0)
        UWardBreakableGlass::BreakInRadius(GetWorld(),Destination+Normal*5.f,Radius,Caster);
    // Only the impact flattens grass. The burning field re-enters this function every
    // CastSnapshot.TickSeconds while it lives, so hooking the aura branch would stamp a fresh
    // flatten and a fresh wavefront into the render target several times a second for the whole
    // Duration - a permanent scorch ring instead of one shockwave. Anchored on Destination with
    // the same normal the decal, fragments and impact FX use, so grass and fire share a frame.
    if(bExplosion)
        if(auto* GrassDeform=GetWorld()->GetSubsystem<UGrassDeformSubsystem>())
            GrassDeform->AddImpulse(Destination,Radius*GrassDeformTuning::MeteorRadiusMultiplier,
                GrassDeformTuning::MeteorImpulseStrength,GrassDeformTuning::MeteorImpulseWaveSpeed);
    int32 Hits=0;
    for(AActor* Target:FireMagic::GroundTargets(Caster,Destination,Normal,Radius))
    {
        // Use the same ground contact as inclusion/preview. Tall creatures on
        // a slope must not receive extra falloff merely because their torso is high.
        const FVector Offset=FireMagic::GroundPoint(Target)-Destination;
        const float Ratio=FMath::Clamp(FVector::VectorPlaneProject(Offset,Normal).Size()/FMath::Max(1.f,Radius),0.f,1.f);
        const float EdgeMin=FMath::Clamp(CastSnapshot.ImpactEdgeMinRatio,.5f,.95f);
        const float Amount=bExplosion?FMath::FloorToFloat(CastSnapshot.Damage*FMath::Lerp(1.f,EdgeMin,Ratio)):CastSnapshot.AuraDamage;
        const int32 Before=Rewards.Hits;
        if(!M->ApplyFireMagicHit(Caster,Target,CastSnapshot,Amount,Rewards,bExplosion?CastSnapshot.ImpactToughness:0.f))continue;
        Hits+=Rewards.Hits-Before;
        bool bControlled=false;
        if(UnknownSpell::IsTarget(Caster,Target)&&bExplosion)
        {
            UCombatStatusFormula::GetOrAdd(Target)->AddStun(CastSnapshot.StunSeconds);
            bControlled=true;
        }
        if(auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();(Combat&&!Combat->IsDead())||UnknownSpell::IsTarget(Caster,Target))
        {
            auto* Status=UCombatStatusFormula::GetOrAdd(Target);
            if(bExplosion&&Combat)
            {
                const FVector Away=Offset.GetSafeNormal2D();
                const bool bLaunched=Combat->ReceiveKnockdown(Caster,Away*FMath::Lerp(520.f,260.f,Ratio)+
                    FVector(0,0,FMath::Lerp(360.f,220.f,Ratio)),FMath::Max(.8f,CastSnapshot.StunSeconds));
                if(!bLaunched&&CastSnapshot.StunSeconds>0)Combat->ReceiveStun(Caster,CastSnapshot.StunSeconds,0);
                bControlled=bLaunched||Combat->IsToughnessBroken()||Combat->StunSecondsRemaining()>0.f||(Status&&Status->IsStunned());
            }
            if(bExplosion&&bControlled&&Status&&CastSnapshot.FireVulnBonus>0.f&&CastSnapshot.FireVulnSeconds>0.f)
                Status->AddFireVulnerability(CastSnapshot.FireVulnBonus,CastSnapshot.FireVulnSeconds);
            if(!bExplosion&&Status&&CastSnapshot.AuraSlowPercent>0.f&&CastSnapshot.AuraSlowSeconds>0.f)
                Status->AddSlow(CastSnapshot.AuraSlowSeconds,CastSnapshot.AuraSlowPercent);
            const int32 Stacks=bExplosion?CastSnapshot.BurnStacks:CastSnapshot.AuraBurnStacks;
            if(Stacks>0&&Status)Status->AddBurn(Caster,CastSnapshot.MagicAttack,Stacks,bExplosion?CastSnapshot.BurnSeconds:CastSnapshot.AuraBurnSeconds,bExplosion?CastSnapshot.BurnMultiplier:CastSnapshot.AuraBurnMultiplier,CastSnapshot.TickSeconds);
        }
    }
    if(bExplosion&&Hits>0&&Caster->IsPlayerControlled()&&CastSnapshot.RefluxMaxHits>0&&(CastSnapshot.CooldownRefundPerHit>0.f||CastSnapshot.ManaRefundPerHit>0.f))
        M->ApplyMeteorReflux(Hits,CastSnapshot);
    Rewards.bMultiHit|=Hits>=2;
}
void AFPSMeteorStrike::Impact()
{
    if(bImpacted)return;
    bImpacted=true;DamageArea(true);
    if(HasAuthority()&&CastSnapshot.bStarfallCore&&CastSnapshot.StarfallCount>0)PrepareStarfallTargets();
    if(bVisualsReady)PresentImpact(Age-CastSnapshot.FallSeconds<.25f);
}
void AFPSMeteorStrike::PrepareStarfallTargets()
{
    if(!HasAuthority()||!CastSnapshot.bStarfallCore||CastSnapshot.StarfallCount<=0)return;
    NetStarfallTargets.Reset();
    const int32 Count=FMath::Clamp(CastSnapshot.StarfallCount,1,6);
    const float FieldRadius=FMath::Max(180.f,CastSnapshot.AuraRadius);
    TArray<AActor*> Targets;
    if(APawn* Caster=Shooter.Get())
        Targets=FireMagic::GroundTargets(Caster,Destination,Normal,FieldRadius);
    Targets.Sort([this](const AActor& A,const AActor& B)
    {
        return FVector::DistSquared2D(A.GetActorLocation(),Destination)<FVector::DistSquared2D(B.GetActorLocation(),Destination);
    });
    FVector Tangent,Bitangent;Normal.FindBestAxisVectors(Tangent,Bitangent);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MeteorStarfall),false,this);
    if(Shooter.IsValid())Query.AddIgnoredActor(Shooter.Get());
    const FCollisionObjectQueryParams StaticGeometry(FCollisionObjectQueryParams::AllStaticObjects);
    const float SeedAngle=float(FMath::Fmod(FMath::Max(0.,NetStartedAt)*1.73,6.2831853));
    for(int32 I=0;I<Count;++I)
    {
        FVector Desired;
        if(!Targets.IsEmpty())
        {
            const AActor* Pick=Targets[I%Targets.Num()];
            Desired=FireMagic::GroundPoint(Pick);
            if(I>=Targets.Num())
            {
                const float Ang=SeedAngle+I*2.39996323f;
                Desired+=(Tangent*FMath::Cos(Ang)+Bitangent*FMath::Sin(Ang))*85.f;
            }
        }
        else
        {
            const float Ang=SeedAngle+I*2.39996323f;
            const float Dist=FieldRadius*FMath::Lerp(.32f,.66f,Count>1?float(I)/float(Count-1):.5f);
            Desired=Destination+(Tangent*FMath::Cos(Ang)+Bitangent*FMath::Sin(Ang))*Dist;
        }
        FHitResult Hit;
        if(GetWorld()->LineTraceSingleByObjectType(Hit,Desired+FVector(0,0,320.f),Desired-FVector(0,0,420.f),StaticGeometry,Query))
            Desired=Hit.ImpactPoint;
        NetStarfallTargets.Add(Desired);
    }
    BuildStarfallShards();
    ForceNetUpdate();
}
void AFPSMeteorStrike::BuildStarfallShards()
{
    if(!StarfallShards.IsEmpty()||NetStarfallTargets.IsEmpty())return;
    const float Interval=FMath::Max(.15f,CastSnapshot.StarfallInterval);
    const float FallDur=FMath::Clamp(Interval,.24f,.38f);
    FVector SkyBack=(Start-Destination).GetSafeNormal2D();
    if(SkyBack.IsNearlyZero())SkyBack=FVector(-.84f,-.54f,0.f).GetSafeNormal();
    const FVector Side(-SkyBack.Y,SkyBack.X,0.f);
    const float CurLavaAge=FMath::Max(0.f,Age-CastSnapshot.FallSeconds);
    for(int32 I=0;I<NetStarfallTargets.Num();++I)
    {
        FStarfallShard Shard;
        Shard.Target=NetStarfallTargets[I];
        Shard.Normal=Normal;
        Shard.ImpactAt=Interval*float(I+1);
        Shard.FallSeconds=FallDur;
        Shard.LaunchAt=FMath::Max(0.f,Shard.ImpactAt-FallDur);
        const float Fan=float(I)-.5f*float(NetStarfallTargets.Num()-1);
        Shard.Start=Shard.Target+FVector(0,0,1080.f)+SkyBack*575.f+Side*(Fan*165.f);
        if(!HasAuthority()&&CurLavaAge>Shard.ImpactAt+.15f)
            Shard.bLaunched=Shard.bImpacted=true;
        StarfallShards.Add(Shard);
    }
}
void AFPSMeteorStrike::DamageStarfallShard(const FVector& Point,const FVector& SurfaceNormal)
{
    if(!HasAuthority())return;
    APawn* Caster=Shooter.Get();auto* M=RewardModel.Get();if(!M||!Caster)return;
    const float ShardRadius=FMath::Max(120.f,CastSnapshot.Radius*CastSnapshot.StarfallRadiusRatio);
    const float BaseDamage=FMath::FloorToFloat(CastSnapshot.Damage*CastSnapshot.StarfallDamageRatio);
    if(BaseDamage>0.f)UWardBreakableGlass::BreakInRadius(GetWorld(),Point+SurfaceNormal*5.f,ShardRadius,Caster);
    if(auto* GrassDeform=GetWorld()->GetSubsystem<UGrassDeformSubsystem>())
        GrassDeform->AddImpulse(Point,ShardRadius*GrassDeformTuning::MeteorRadiusMultiplier,
            GrassDeformTuning::MeteorImpulseStrength*.55f,GrassDeformTuning::MeteorImpulseWaveSpeed);
    int32 Hits=0;
    const float EdgeMin=FMath::Clamp(CastSnapshot.ImpactEdgeMinRatio,.5f,.95f);
    for(AActor* Target:FireMagic::GroundTargets(Caster,Point,SurfaceNormal,ShardRadius))
    {
        const FVector Offset=FireMagic::GroundPoint(Target)-Point;
        const float Ratio=FMath::Clamp(FVector::VectorPlaneProject(Offset,SurfaceNormal).Size()/FMath::Max(1.f,ShardRadius),0.f,1.f);
        const float Amount=FMath::FloorToFloat(BaseDamage*FMath::Lerp(1.f,EdgeMin,Ratio));
        const int32 Before=Rewards.Hits;
        if(!M->ApplyFireMagicHit(Caster,Target,CastSnapshot,Amount,Rewards,CastSnapshot.StarfallToughness))continue;
        Hits+=Rewards.Hits-Before;
        bool bControlled=false;
        if(UnknownSpell::IsTarget(Caster,Target)&&CastSnapshot.StarfallStunSeconds>0.f)
        {
            UCombatStatusFormula::GetOrAdd(Target)->AddStun(CastSnapshot.StarfallStunSeconds);
            bControlled=true;
        }
        if(auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();(Combat&&!Combat->IsDead())||UnknownSpell::IsTarget(Caster,Target))
        {
            auto* Status=UCombatStatusFormula::GetOrAdd(Target);
            if(Combat&&CastSnapshot.StarfallStunSeconds>0.f)
            {
                Combat->ReceiveStun(Caster,CastSnapshot.StarfallStunSeconds,0.f);
                bControlled=Combat->IsToughnessBroken()||Combat->StunSecondsRemaining()>0.f||(Status&&Status->IsStunned());
            }
            if(bControlled&&Status&&CastSnapshot.FireVulnBonus>0.f&&CastSnapshot.FireVulnSeconds>0.f)
                Status->AddFireVulnerability(CastSnapshot.FireVulnBonus,CastSnapshot.FireVulnSeconds);
            if(CastSnapshot.BurnStacks>0&&Status)
                Status->AddBurn(Caster,CastSnapshot.MagicAttack,CastSnapshot.BurnStacks,CastSnapshot.BurnSeconds,CastSnapshot.BurnMultiplier,CastSnapshot.TickSeconds);
        }
    }
    Rewards.bMultiHit|=Hits>=2;
}
void AFPSMeteorStrike::PresentStarfallImpact(const FVector& Point,const FVector& SurfaceNormal)
{
    if(!bVisualsReady||GetNetMode()==NM_DedicatedServer)return;
    const float ShardRadius=FMath::Max(120.f,CastSnapshot.Radius*CastSnapshot.StarfallRadiusRatio);
    if(LandSound)ColdSteelSpatialAudio::PlayAtLocation(this, LandSound, Point, EColdSteelAudioTier::SiegeArtillery, .62f, 1.18f);
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(auto* PC=It->Get();PC&&PC->IsLocalController())
            if(APawn* LocalPawn=PC->GetPawn())
                if(auto* FireMagic=LocalPawn->FindComponentByClass<UFPSFireMagicComponent>())FireMagic->NotifyMeteorImpact(Point);
    if(HeatMaterial)
        if(auto* Wave=GetWorld()->SpawnActor<AFireballShockwave>(Point+SurfaceNormal*3.f,FRotationMatrix::MakeFromZ(SurfaceNormal).Rotator()))
            Wave->Setup(HeatMaterial,ShardRadius,true);
    if(ImpactSystem)
        if(auto* FX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,ImpactSystem,Point+SurfaceNormal*5.f,FRotationMatrix::MakeFromZ(SurfaceNormal).Rotator(),FVector::OneVector,true,false,ENCPoolMethod::AutoRelease))
        {
            FX->SetVariableFloat(TEXT("User.ImpactRadius"),ShardRadius);
            FX->SetVariableFloat(TEXT("User.SurfaceHit"),1.f);
            FX->SetVariableVec3(TEXT("User.LocalUp"),FX->GetComponentTransform().InverseTransformVectorNoScale(FVector::UpVector));
            if(auto* Budget=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())Budget->ConfigureSmoke(FX,10,bWaterContact);
            FX->Activate(true);
        }
    StarfallGlowPulse=1.f;
}
void AFPSMeteorStrike::UpdateStarfallShards(float Delta)
{
    if(!CastSnapshot.bStarfallCore)return;
    if(StarfallShards.IsEmpty()&&!NetStarfallTargets.IsEmpty())BuildStarfallShards();
    const float ShardBodyScale=MeteorBodyScale(CastSnapshot)*.52f;
    for(FStarfallShard& Shard:StarfallShards)
    {
        if(Shard.bImpacted)continue;
        if(!Shard.bLaunched&&LavaAge>=Shard.LaunchAt)
        {
            Shard.bLaunched=true;
            if(bVisualsReady&&GetNetMode()!=NM_DedicatedServer&&Rock&&Rock->GetStaticMesh())
            {
                const int32 VIdx=StarfallRocks.Num();
                Shard.VisualIndex=VIdx;
                UStaticMesh* Mesh=Rock->GetStaticMesh().Get();
                const float Diameter=FMath::Max(1.f,Mesh->GetBounds().BoxExtent.GetMax()*2.f);
                auto* SRock=NewObject<UStaticMeshComponent>(this);
                SRock->SetupAttachment(Root);
                SRock->SetStaticMesh(Mesh);
                SRock->SetMaterial(0,RockMID?static_cast<UMaterialInterface*>(RockMID):Rock->GetMaterial(0));
                SRock->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                SRock->SetCastShadow(false);
                SRock->SetWorldLocation(Shard.Start);
                SRock->SetWorldScale3D(FVector(88.f*ShardBodyScale/Diameter));
                SRock->RegisterComponent();
                StarfallRocks.Add(SRock);

                UNiagaraComponent* STrail=nullptr;
                if(Trail&&Trail->GetAsset())
                {
                    STrail=NewObject<UNiagaraComponent>(this);
                    STrail->SetupAttachment(Root);
                    STrail->SetAutoActivate(false);
                    STrail->SetAsset(Trail->GetAsset());
                    STrail->SetWorldLocation(Shard.Start);
                    const FVector Dir=(Shard.Target-Shard.Start).GetSafeNormal();
                    STrail->SetVariableVec3(TEXT("User.FlightDirection"),Dir);
                    STrail->SetVariableFloat(TEXT("User.FlightSpeed"),2600.f);
                    STrail->SetVariableFloat(TEXT("User.VisualScale"),ShardBodyScale);
                    STrail->SetVariablePosition(TEXT("User.PreviousPosition"),Shard.Start);
                    STrail->SetVariablePosition(TEXT("User.CurrentPosition"),Shard.Start);
                    STrail->SetVariableFloat(TEXT("User.Fade"),1.f);
                    STrail->RegisterComponent();
                    STrail->Activate(true);
                }
                StarfallTrails.Add(STrail);
            }
        }
        if(!Shard.bLaunched)continue;
        const float T=FMath::Clamp((LavaAge-Shard.LaunchAt)/FMath::Max(.05f,Shard.FallSeconds),0.f,1.f);
        const FVector EndPos=Shard.Target+Shard.Normal*(22.f*ShardBodyScale);
        const FVector NewPos=FMath::Lerp(Shard.Start,EndPos,.28f*T+.72f*T*T);
        if(Shard.VisualIndex!=INDEX_NONE&&StarfallRocks.IsValidIndex(Shard.VisualIndex))
        {
            if(auto* SRock=StarfallRocks[Shard.VisualIndex].Get())
            {
                const FVector PrevPos=SRock->GetComponentLocation();
                SRock->SetWorldLocation(NewPos);
                SRock->AddLocalRotation(FRotator(240.f*Delta,310.f*Delta,180.f*Delta));
                if(StarfallTrails.IsValidIndex(Shard.VisualIndex))
                    if(auto* STrail=StarfallTrails[Shard.VisualIndex].Get())
                    {
                        const FVector Dir=(NewPos-PrevPos).GetSafeNormal();
                        const float Spd=(NewPos-PrevPos).Size()/FMath::Max(.001f,Delta);
                        STrail->SetWorldLocation(NewPos);
                        STrail->SetVariablePosition(TEXT("User.PreviousPosition"),PrevPos);
                        STrail->SetVariablePosition(TEXT("User.CurrentPosition"),NewPos);
                        STrail->SetVariableVec3(TEXT("User.FlightDirection"),Dir.IsNearlyZero()?(Shard.Target-Shard.Start).GetSafeNormal():Dir);
                        STrail->SetVariableFloat(TEXT("User.FlightSpeed"),Spd);
                    }
            }
        }
        if(LavaAge>=Shard.ImpactAt)
        {
            Shard.bImpacted=true;
            if(Shard.VisualIndex!=INDEX_NONE&&StarfallRocks.IsValidIndex(Shard.VisualIndex))
            {
                if(auto* SRock=StarfallRocks[Shard.VisualIndex].Get())SRock->SetVisibility(false);
                if(StarfallTrails.IsValidIndex(Shard.VisualIndex))
                    if(auto* STrail=StarfallTrails[Shard.VisualIndex].Get())STrail->Deactivate();
            }
            if(HasAuthority())DamageStarfallShard(Shard.Target,Shard.Normal);
            PresentStarfallImpact(Shard.Target,Shard.Normal);
        }
    }
}
void AFPSMeteorStrike::PresentImpact(bool Transient)
{
    // Brief contact hold precedes fracture; damage stays on the exact
    // impact frame. The server clock also skips this hold on late presentation.
    bImpactBreakPending=Transient;
    Rock->SetVisibility(Transient);
    Mantle->SetVariableFloat(TEXT("User.Fade"),0.f);Mantle->Deactivate();
    Trail->SetVariableFloat(TEXT("User.Fade"),0.f);Trail->Deactivate();
    PrepareScorch();
    // Late joining/loading restores only the remaining field, never an old hit cue.
    if(Transient)
    {
    ColdSteelSpatialAudio::PlayAtLocation(this, LandSound, Destination, EColdSteelAudioTier::SiegeArtillery);
    // Each replica notifies only its local viewers, including when another
    // player cast the meteor. No camera RPC or duplicate owner notification.
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(auto* PC=It->Get();PC&&PC->IsLocalController())
            if(APawn* LocalPawn=PC->GetPawn())
                if(auto* FireMagic=LocalPawn->FindComponentByClass<UFPSFireMagicComponent>())FireMagic->NotifyMeteorImpact(Destination);
    if(HeatMaterial)
        if(auto* Wave=GetWorld()->SpawnActor<AFireballShockwave>(Destination+Normal*3,FRotationMatrix::MakeFromZ(Normal).Rotator()))Wave->Setup(HeatMaterial,CastSnapshot.Radius,true);
    // V4 owns its horizontal radius in centimetres. Keep component scale at one
    // so larger damage areas do not also stretch blast height and smoke speed.
    if(auto* FX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,ImpactSystem,Destination+Normal*6,FRotationMatrix::MakeFromZ(Normal).Rotator(),FVector::OneVector,true,false,ENCPoolMethod::AutoRelease))
    {
        FX->SetVariableFloat(TEXT("User.ImpactRadius"),CastSnapshot.Radius);
        FX->SetVariableFloat(TEXT("User.SurfaceHit"),1);
        FX->SetVariableVec3(TEXT("User.LocalUp"),FX->GetComponentTransform().InverseTransformVectorNoScale(FVector::UpVector));
        if(auto* Budget=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())Budget->ConfigureSmoke(FX,16,bWaterContact);
        FX->Activate(true);
    }
    }
    UpdateGroundFire(FMath::Max(0.f,Age-CastSnapshot.FallSeconds),0.f);
    GroundFlames->Activate(true);Burning->Play();Glow->SetWorldLocation(Destination+Normal*95.f);Glow->SetAttenuationRadius(CastSnapshot.Radius*2.2f);
}
void AFPSMeteorStrike::Tick(float Delta)
{
    Super::Tick(Delta);
    if(!HasAuthority()){NetInit();if(!bNetInit)return;}
    if(!HasAuthority()&&NetCaster)Shooter=NetCaster.Get();
    if(HasAuthority())
    {
        APawn* Caster=Shooter.Get();const auto* Health=Caster?Caster->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
        if(!Caster||(Health&&Health->IsDead())){Finish();return;}
    }
    const float PreviousAge=Age;Age=FMath::Max(Age,float(ServerClock()-NetStartedAt));
    if(!HasAuthority()&&Age>=CastSnapshot.FallSeconds+EffectiveDuration()){Destroy();return;}
    UpdateGroundFire(FMath::Max(0.f,Age-CastSnapshot.FallSeconds),Delta);
    if(!bImpacted)
    {
        const float T=FMath::Clamp(Age/FMath::Max(.05f,CastSnapshot.FallSeconds),0.f,1.f);
        const FVector Previous=Rock->GetComponentLocation(),Position=FMath::Lerp(Start,Destination+Normal*(30*MeteorBodyScale(CastSnapshot)),.28f*T+.72f*T*T);
        if(!bWaterContact)
            if(auto* Water=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>())
                bWaterContact=Water->TryFireCrossing(Previous,T>=1?Destination:Position,CastSnapshot.Radius,true);
        Rock->SetWorldLocation(Position);Rock->SetWorldRotation(FQuat(SpinAxis,FMath::DegreesToRadians(28*T+17*T*T))*InitialRockRotation);
        UpdateMeteorFlameSurface(Mantle,Rock);
        const float Onset=FMath::Clamp(Age/.075f,0.f,1.f);Mantle->SetVariableFloat(TEXT("User.Fade"),Onset*Onset*(3-2*Onset));
        const FVector FlightDirection=(Position-Previous).GetSafeNormal();
        const float FlightSpeed=(Position-Previous).Size()/FMath::Max(.001f,Delta);
        Mantle->SetVariableVec3(TEXT("User.FlightDirection"),FlightDirection);Mantle->SetVariableFloat(TEXT("User.FlightSpeed"),FlightSpeed);
        if(RockMID)RockMID->SetVectorParameterValue(TEXT("FlightDir"),FLinearColor(FlightDirection.X,FlightDirection.Y,FlightDirection.Z,0.f));
        Glow->SetIntensity(FMath::Lerp(4500.f,14500.f,T)*(.92f+.05f*FMath::Sin(Age*31)+.03f*FMath::Sin(Age*53)));
        Trail->SetWorldLocation(Position);Trail->SetVariablePosition(TEXT("User.PreviousPosition"),Previous);Trail->SetVariablePosition(TEXT("User.CurrentPosition"),Position);
        Trail->SetVariableVec3(TEXT("User.FlightDirection"),FlightDirection);Trail->SetVariableFloat(TEXT("User.FlightSpeed"),FlightSpeed);
        if(T<1)return;Impact();
    }
    // Include the fractional time after impact, without counting falling time.
    const float StepLava=FMath::Max(0.f,Age-FMath::Max(PreviousAge,CastSnapshot.FallSeconds));
    LavaAge+=StepLava;
    const float TotalDuration=EffectiveDuration();
    UpdateImpactPresentation();
    UpdateStarfallShards(FMath::Min(Delta,StepLava));
    AnimateFragments(FMath::Min(Delta,StepLava));
    while(NextLavaTick<=FMath::Min(LavaAge,TotalDuration)+UE_KINDA_SMALL_NUMBER)
    {DamageArea(false);NextLavaTick+=CastSnapshot.TickSeconds;}
    StarfallGlowPulse=FMath::Max(0.f,StarfallGlowPulse-Delta*4.5f);
    const float Fade=FMath::Clamp((TotalDuration-LavaAge)/.55f,0.f,1.f);
    // Calibrated Lumens flash melting smoothly into a vivid flickering molten crater glow.
    const float Flicker=.92f+.05f*FMath::Sin(LavaAge*11.f)+.03f*FMath::Sin(LavaAge*19.f);
    Glow->SetIntensity((6500.f*Flicker+38000.f*FMath::Exp(-LavaAge*14.f)+9500.f*FMath::Exp(-LavaAge*3.2f)+18000.f*StarfallGlowPulse)*Fade);
    Glow->SetLightColor(FMath::Lerp(FLinearColor(1.f,.26f,.035f),FLinearColor(1.f,.74f,.34f),FMath::Max(FMath::Exp(-LavaAge*9.f),StarfallGlowPulse*.8f)));
    Burning->SetVolumeMultiplier(Fade);
    if(LavaAge>=TotalDuration)Finish();
}
void AFPSMeteorStrike::SettleRewards()
{
    if(bSettled)return;bSettled=true;
    auto* M=RewardModel.Get();RewardModel=nullptr;
    const auto Completed=Rewards;Rewards={};
    if(HasAuthority()&&M&&Shooter.IsValid()&&Shooter->IsPlayerControlled())M->FinishFireMagicCast(TEXT("meteor"),Completed);
}
void AFPSMeteorStrike::Finish(){SettleRewards();Destroy();}
void AFPSMeteorStrike::FinishForRemoval(){if(HasAuthority())Finish();}
void AFPSMeteorStrike::EndPlay(EEndPlayReason::Type Reason)
{
    // Death/cleanup can destroy the actor before its normal duration expires.
    // Preserve already-earned training, with the same authority/once guard.
    SettleRewards();
    if(VisualLoad)VisualLoad->CancelHandle();VisualLoad.Reset();Burning->Stop();Super::EndPlay(Reason);
}

void AFPSMeteorStrike::BreakRock()
{
    UMaterialInterface* BaseRockMat=RockMID?RockMID->Parent.Get():Rock->GetMaterial(0);
    FragmentMaterial=UMaterialInstanceDynamic::Create(BaseRockMat,this);
    if(FragmentMaterial)
    {
        FragmentMaterial->SetScalarParameterValue(TEXT("Heat"),1.f);
        FragmentMaterial->SetVectorParameterValue(TEXT("FlightDir"),FLinearColor(0.f,0.f,0.f,0.f));
    }
    const float Diameter=FMath::Max(1.f,Rock->GetStaticMesh()->GetBounds().BoxExtent.GetMax()*2);
    const float SizeScale=FMath::Clamp(FMath::Sqrt(MeteorBodyScale(CastSnapshot)/3.f),.95f,1.35f);
    FRandomStream Random(GetTypeHash(NetStartedAt)); // Cosmetic stream, shared replicated seed.
    FVector Tangent,Bitangent;Normal.FindBestAxisVectors(Tangent,Bitangent);
    for(int32 I=0;I<18;++I)
    {
        const bool Heavy=I<3,Medium=I>=3&&I<9;
        const float Angle=I*2.39996323f+Random.FRandRange(-.42f,.42f);
        const FVector Side=Tangent*FMath::Cos(Angle)+Bitangent*FMath::Sin(Angle);
        auto* Piece=NewObject<UStaticMeshComponent>(this);Piece->SetupAttachment(Root);
        Piece->SetStaticMesh(Rock->GetStaticMesh());Piece->SetMaterial(0,FragmentMaterial);
        Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);Piece->SetCastShadow(false);Piece->RegisterComponent();
        const float Cm=(Heavy?Random.FRandRange(32.f,48.f):Medium?Random.FRandRange(16.f,27.f):Random.FRandRange(7.f,14.f))*SizeScale;
        FFragmentMotion Motion;
        Motion.Radius=Cm*.48f;
        Motion.TraceFrom=Destination+Normal*(Motion.Radius+22.f)+Side*Random.FRandRange(16.f,68.f);
        Motion.Scale=FVector(Random.FRandRange(.55f,.95f),1.f,Random.FRandRange(.55f,.95f))*(Cm/Diameter);
        const float Speed=Heavy?Random.FRandRange(180.f,290.f):Medium?Random.FRandRange(290.f,480.f):Random.FRandRange(440.f,720.f);
        const float Lift=Heavy?Random.FRandRange(110.f,180.f):Medium?Random.FRandRange(170.f,280.f):Random.FRandRange(220.f,390.f);
        Motion.Velocity=Side*Speed+Normal*Lift;
        const float Spin=Heavy?95.f:Medium?230.f:440.f;
        Motion.Spin=FRotator(Random.FRandRange(-Spin,Spin),Random.FRandRange(-Spin,Spin),Random.FRandRange(-Spin,Spin));
        Motion.Lifetime=(Heavy?3.2f:Medium?2.4f:1.6f)+Random.FRandRange(0.f,.5f);
        Motion.Bounce=Heavy?.10f:Medium?.16f:.24f;Motion.Retain=Heavy?.36f:Medium?.50f:.62f;
        Piece->SetWorldLocation(Motion.TraceFrom);
        Piece->SetWorldRotation(FRotator(Random.FRandRange(-180.f,180.f),Angle*180/PI,Random.FRandRange(-180.f,180.f)));
        Piece->SetWorldScale3D(Motion.Scale);Fragments.Add(Piece);FragmentMotion.Add(Motion);
    }
}
void AFPSMeteorStrike::AnimateFragments(float Delta)
{
    if(Fragments.IsEmpty())return;
    if(FragmentMaterial)FragmentMaterial->SetScalarParameterValue(TEXT("Heat"),FMath::Exp(-LavaAge*.65f));
    auto* Budget=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>();
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MeteorDebris),false,this);Query.AddIgnoredActor(Shooter.Get());
    const FCollisionObjectQueryParams StaticGeometry(FCollisionObjectQueryParams::AllStaticObjects);
    for(int32 I=0;I<Fragments.Num();++I)
    {
        auto* Piece=Fragments[I].Get();if(!Piece)continue;
        FFragmentMotion& Motion=FragmentMotion[I];Motion.Age+=Delta;
        const float Shrink=FMath::Clamp((Motion.Lifetime-Motion.Age)/.35f,0.f,1.f);
        if(Shrink<=0){Piece->DestroyComponent();Fragments[I]=nullptr;continue;}
        if(!Motion.bSettled)
        {
            FVector Position=Piece->GetComponentLocation()+Motion.Velocity*Delta+FVector(0,0,-490.f*Delta*Delta);
            Motion.Velocity.Z-=980.f*Delta;Motion.TraceAge+=Delta;
            // Smooth visual integration every frame; bounded static-geometry
            // contact sweeps at about 20 Hz, using the shared decoration budget.
            if(Motion.TraceAge>=.05f&&(!Budget||Budget->ReserveGeometryQueries(1,false)))
            {
                FHitResult Hit;
                if(GetWorld()->SweepSingleByObjectType(Hit,Motion.TraceFrom,Position,FQuat::Identity,StaticGeometry,
                    FCollisionShape::MakeSphere(Motion.Radius),Query))
                {
                    const FVector HitNormal=Hit.ImpactNormal.GetSafeNormal();
                    Position=Hit.Location+HitNormal*(Hit.bStartPenetrating?Hit.PenetrationDepth+1.f:1.f);
                    Motion.Velocity=FVector::VectorPlaneProject(Motion.Velocity,HitNormal)*Motion.Retain
                        +HitNormal*FMath::Abs(FVector::DotProduct(Motion.Velocity,HitNormal))*Motion.Bounce;
                    Motion.Spin*=.4f;
                    Motion.bSettled=HitNormal.Z>.45f&&Motion.Velocity.SizeSquared()<FMath::Square(60.f);
                }
                Motion.TraceFrom=Position;Motion.TraceAge=0.f;
            }
            Piece->SetWorldLocation(Position);Piece->AddLocalRotation(Motion.Spin*Delta);
        }
        Piece->SetWorldScale3D(Motion.Scale*Shrink);
    }
}
