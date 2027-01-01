#include "FPSFireballProjectile.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Monsters/ShadowPlate.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Monsters/MonsterSpellAim.h"
#include "../Monsters/UnknownHumanoid.h"
#include "../Monsters/ShadowWidowLord.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Weapons/ThermalTargetSubsystem.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "FPSMagicPreview.h"
#include "Components/LineBatchComponent.h"
#include "FPSFireballComponent.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../WorldGeneration/TerrainDestruction.h"
#include "../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/SphereComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundBase.h"
#include "Kismet/GameplayStatics.h"
#include "Perception/AISense_Hearing.h"
#include "UObject/ConstructorHelpers.h"
#include "Net/UnrealNetwork.h"

namespace FireballImpactVisuals
{
    // Fixed asset calibration at the accepted level-one size, not another gameplay
    // growth formula. All spatial impact effects scale from the cast's actual radius.
    constexpr float BaselineRadius=210.375f;
    constexpr float BaselineCombustionScale=.765f;
    constexpr float BaselineLightRadius=360.f;
    constexpr float BaselineLightPeak=14000.f*(127.5f/180.f);
    constexpr float HeatStrength=.06f;
    constexpr float HeatDuration=.36f;
    constexpr float HeatFadeExponent=1.35f;
}

AFPSFireballProjectile::AFPSFireballProjectile()
{
    PrimaryActorTick.bCanEverTick=true;
    // 联机：服务端生成并驱动弹道，远端副本靠复制变换+相位字段演同款表现。
    bReplicates=true;SetReplicateMovement(true);
    Body=CreateDefaultSubobject<USphereComponent>(TEXT("Body"));SetRootComponent(Body);Body->InitSphereRadius(14);Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Core=CreateDefaultSubobject<UNiagaraComponent>(TEXT("Core"));Core->SetupAttachment(Body);Core->SetAutoActivate(false);
    Trail=CreateDefaultSubobject<UNiagaraComponent>(TEXT("Trail"));Trail->SetupAttachment(Body);Trail->SetAutoActivate(false);
    MoltenCoreFX=CreateDefaultSubobject<UNiagaraComponent>(TEXT("MoltenCoreFX"));MoltenCoreFX->SetupAttachment(Body);MoltenCoreFX->SetAutoActivate(false);
    Light=CreateDefaultSubobject<UPointLightComponent>(TEXT("FireLight"));Light->SetupAttachment(Body);Light->SetCastShadows(false);Light->SetLightColor(FLinearColor(1,.23f,.035f));Light->SetAttenuationRadius(240);Light->SetIntensity(0);
}
void AFPSFireballProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSFireballProjectile,Shooter);
    DOREPLIFETIME(AFPSFireballProjectile,NetHoverDuration);
    DOREPLIFETIME(AFPSFireballProjectile,NetSpeed);
    DOREPLIFETIME(AFPSFireballProjectile,NetDropDelay);
    DOREPLIFETIME(AFPSFireballProjectile,NetGravity);
    DOREPLIFETIME(AFPSFireballProjectile,NetRange);
    DOREPLIFETIME(AFPSFireballProjectile,NetRadius);
    DOREPLIFETIME(AFPSFireballProjectile,NetAftershockDelay);
    DOREPLIFETIME(AFPSFireballProjectile,NetAftershockDamage);
    DOREPLIFETIME(AFPSFireballProjectile,bNetMoltenCoreEnabled);
    DOREPLIFETIME(AFPSFireballProjectile,NetMoltenChargeSeconds);
    DOREPLIFETIME(AFPSFireballProjectile,NetExplodePoint);
    DOREPLIFETIME(AFPSFireballProjectile,NetExplodeNormal);
    DOREPLIFETIME(AFPSFireballProjectile,bNetSurfaceHit);
    DOREPLIFETIME(AFPSFireballProjectile,bNetAutonomous);
    DOREPLIFETIME_CONDITION(AFPSFireballProjectile,bImpactOnly,COND_InitialOnly);
    DOREPLIFETIME(AFPSFireballProjectile,bFlying);
    DOREPLIFETIME(AFPSFireballProjectile,bFinished);
    DOREPLIFETIME(AFPSFireballProjectile,bMoltenOvercharged);
    DOREPLIFETIME(AFPSFireballProjectile,bNetAftershockFired);
}
void AFPSFireballProjectile::DetonateAtRest(APawn* Caster,const FFireballCast& Snapshot)
{
    if(!HasAuthority() || !Caster || bFinished)return;
    bImpactOnly=true;
    Shooter=Caster;Cast=Snapshot;
    NetRadius=Cast.Radius;NetAftershockDelay=Cast.AftershockDelay;NetAftershockDamage=Cast.AftershockDamage;
    StarMarrow::CaptureSpell(Caster,Cast.StarMarrow);
    Explode(nullptr);
}
void AFPSFireballProjectile::Prepare(UFPSFireballComponent* Ability,APawn* Caster,const FFireballCast& Snapshot,UNiagaraSystem* CoreFX,UNiagaraSystem* TrailFX,UNiagaraSystem* ImpactFX,UMaterialInterface* WaveMaterial,USoundBase* HitSound)
{
    Source=Ability;Shooter=Caster;Cast=Snapshot;Explosion=ImpactFX;Wave=WaveMaterial;ImpactSound=HitSound;
    NetHoverDuration=Snapshot.HoverDuration;NetSpeed=Snapshot.Speed;NetDropDelay=Snapshot.DropDelay;NetGravity=Snapshot.Gravity;NetRange=Snapshot.Range;NetRadius=Snapshot.Radius;
    NetAftershockDelay=Snapshot.AftershockDelay;NetAftershockDamage=Snapshot.AftershockDamage;
    bNetMoltenCoreEnabled=Snapshot.bMoltenCoreEnabled?1:0;NetMoltenChargeSeconds=Snapshot.MoltenChargeSeconds;
    if(GetNetMode()!=NM_DedicatedServer)
    {
        Core->SetAsset(CoreFX);Core->SetVariableFloat(TEXT("User.Flight"),0.f);Core->SetVariableFloat(TEXT("User.FlightAge"),0.f);
        Core->SetRelativeScale3D(FVector(.01f));Core->Activate(true);Trail->SetAsset(TrailFX);
        Core->AddTickPrerequisiteActor(this);Trail->AddTickPrerequisiteActor(this);MoltenCoreFX->AddTickPrerequisiteActor(this);
    }
    AddTickPrerequisiteActor(Caster);
    if(Ability)AddTickPrerequisiteComponent(Ability);
}
void AFPSFireballProjectile::PrepareAutonomous(APawn* Caster,const FFireballCast& Snapshot,const FVector& SpawnLocation,UNiagaraSystem* CoreFX,UNiagaraSystem* TrailFX,UNiagaraSystem* ImpactFX,UMaterialInterface* WaveMaterial,USoundBase* HitSound)
{
    bNetAutonomous=1;
    SetActorLocation(SpawnLocation,false,nullptr,ETeleportType::TeleportPhysics);
    Prepare(nullptr,Caster,Snapshot,CoreFX,TrailFX,ImpactFX,WaveMaterial,HitSound);
    bAssetsAttached=1;
    if(GetNetMode()!=NM_DedicatedServer)UThermalTargetSubsystem::RegisterFire(Core,FVector(22));
}
void AFPSFireballProjectile::SetMoltenAssets(UNiagaraSystem* UpgradeFX,UNiagaraSystem* MoltenFX,USoundBase* UpgradeSound)
{
    MoltenUpgradeAsset=UpgradeFX;MoltenCoreAsset=MoltenFX;MoltenSound=UpgradeSound;
    if(MoltenCoreFX && MoltenCoreAsset)MoltenCoreFX->SetAsset(MoltenCoreAsset);
    if(bMoltenOvercharged && !bMoltenPresented && !bFinished)PresentMoltenUpgrade();
}
FVector AFPSFireballProjectile::HoverPosition(APawn* Caster)
{
    if(const auto* Ability=Caster->FindComponentByClass<UFPSFireballComponent>())return Ability->HeldOrbPosition();
    const auto* Camera=Caster->FindComponentByClass<UCameraComponent>();
    if(!Camera)return Caster->GetActorLocation()+Caster->GetActorForwardVector()*100;
    return Camera->GetComponentLocation()+Camera->GetForwardVector()*95-Camera->GetRightVector()*40-Camera->GetUpVector()*22;
}
void AFPSFireballProjectile::SetPresentationAssets(UNiagaraSystem* CoreFX,UNiagaraSystem* TrailFX,UNiagaraSystem* ImpactFX,UMaterialInterface* WaveMaterial,USoundBase* HitSound)
{
    if(GetNetMode()==NM_DedicatedServer){bAssetsAttached=1;return;}
    UThermalTargetSubsystem::RegisterFire(Core,FVector(22));
    Explosion=ImpactFX;Wave=WaveMaterial;ImpactSound=HitSound;bAssetsAttached=1;
    if(CoreFX){Core->SetAsset(CoreFX);Core->SetVariableFloat(TEXT("User.Flight"),bFlying?1.f:0.f);Core->SetVariableFloat(TEXT("User.FlightAge"),FlightAge);Core->Activate(true);}
    if(TrailFX)
    {
        Trail->SetAsset(TrailFX);
        if(bFlying)
        {
            const FVector CurPos=GetActorLocation();
            Trail->SetVariablePosition(TEXT("User.PreviousPosition"),CurPos);
            Trail->SetVariablePosition(TEXT("User.CurrentPosition"),CurPos);
            Trail->Activate(true);
        }
    }
}
void AFPSFireballProjectile::ResolveNetState()
{
    Cast.HoverDuration=NetHoverDuration;Cast.Speed=NetSpeed;Cast.DropDelay=NetDropDelay;Cast.Gravity=NetGravity;Cast.Range=NetRange;Cast.Radius=NetRadius;
    Cast.AftershockDelay=NetAftershockDelay;Cast.AftershockDamage=NetAftershockDamage;
    Cast.bMoltenCoreEnabled=bNetMoltenCoreEnabled!=0;Cast.MoltenChargeSeconds=NetMoltenChargeSeconds;
    if(bImpactOnly || !Shooter)return;
    if(!Source.IsValid())Source=Shooter->FindComponentByClass<UFPSFireballComponent>();
    if(!Source.IsValid())
    {
        if(bNetAutonomous && !bAssetsAttached)
        {
            auto* CoreFX=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/Fireball/NS_FireballSlowBurnCore.NS_FireballSlowBurnCore"));
            auto* TrailFX=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/Fireball/NS_FireballVelocityTrail.NS_FireballVelocityTrail"));
            auto* ImpactFX=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic"));
            auto* WaveMat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave.M_FireballHeatShockwave"));
            auto* HitSfx=LoadObject<USoundBase>(nullptr,TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered"));
            SetPresentationAssets(CoreFX,TrailFX,ImpactFX,WaveMat,HitSfx);
        }
        return;
    }
    if(!bAssetsAttached)Source->AttachPresentationAssets(this);
    // 施法者本机：把复制到达的服务端球认领成本地表现态（手势收尾/发射队列/取消都读 Active）。
    if(Shooter->IsPlayerControlled()&&Shooter->IsLocallyControlled())Source->AdoptNetOrb(this);
}
void AFPSFireballProjectile::LaunchAt(const FVector& AimPoint, const APawn* LeadTarget)
{
    if(bFlying||bFinished||!Shooter)return;
    PreviewAimPoint=AimPoint;bPreviewLaunchLocked=true;LaunchFromHover(LeadTarget);
}
void AFPSFireballProjectile::Launch()
{
    LaunchFromHover(nullptr);
}
void AFPSFireballProjectile::LaunchFromHover(const APawn* LeadTarget)
{
    if(bFlying||bFinished||!Shooter)return;
    // Contact is evaluated before this projectile's tick. Catch up to the
    // player's current pose before detaching.
    if(!bNetAutonomous)UpdateHover();
    const bool bUsePreview=bPreviewLaunchLocked;
    const FVector AimPoint = LeadTarget
        ? MonsterSpellAim::LaunchAim(Shooter.Get(), LeadTarget, GetActorLocation(), PreviewAimPoint, Cast.Speed, Cast.Range, Cast.Gravity)
        : (bUsePreview ? PreviewAimPoint : FPSMagicPreview::AimPoint(Shooter.Get(),this));
    SetAimPreviewActive(false);
    // Launch from the actual hovering position;
    // the remote hand gesture does not pull or teleport the orb toward the hand.
    StarMarrow::CaptureSpell(Shooter.Get(),Cast.StarMarrow);
    bFlying=true;FlightAge=0.f;
    LaunchPosition=GetActorLocation();
    LaunchVelocity=FPSMagicPreview::LaunchVelocity(LaunchPosition,AimPoint,Cast.Speed,Shooter->GetActorForwardVector());
    Velocity=LaunchVelocity;
    if(GetNetMode()!=NM_DedicatedServer)
    {
        Core->SetVariableFloat(TEXT("User.Flight"),1.f);
        UpdateFlightFX(GetActorLocation());Trail->Activate(true);
    }
    if(HasAuthority())ForceNetUpdate();
}
void AFPSFireballProjectile::SetAimPreviewActive(bool bActive)
{
    bAimPreview=bActive;
    bPreviewLaunchLocked=false;
    if(bActive)PreviewPoints.Reset();
    // Segments carry a short lifetime, so stopping the refresh is enough to clear them.
    if(!bActive)FPSMagicPreview::Clear(AimPreviewLines);
}
void AFPSFireballProjectile::CommitAimPreview()
{
    if(!bAimPreview||bFlying||bFinished||!IsValid(Shooter.Get()))return;
    // Quick taps can precede the first preview tick. Otherwise preserve the
    // last displayed aim target while the launch origin keeps following.
    if(PreviewPoints.IsEmpty())RefreshAimPreview();
    SetAimPreviewActive(false);
    bPreviewLaunchLocked=true;
}
FVector AFPSFireballProjectile::CommittedAimPoint(APawn* FallbackPawn)
{
    if(bPreviewLaunchLocked)
    {
        const FVector Locked=PreviewAimPoint;
        bPreviewLaunchLocked=false;
        return Locked;
    }
    return FPSMagicPreview::AimPoint(IsValid(Shooter.Get())?Shooter.Get():FallbackPawn,this);
}
void AFPSFireballProjectile::RefreshAimPreview()
{
    if(!IsValid(Shooter.Get()))return;
    // One frame of segments only: the previous frame is dropped here so a fast camera pan
    // cannot leave a trail of stale lines behind the orb.
    FPSMagicPreview::BeginRefresh(AimPreviewLines,this);
    // Same arc Launch() builds: from the hovering orb toward the camera ray's first hit, then
    // dropping under the cast's gravity, so the preview shows where the orb will really land.
    const FVector AimPoint=FPSMagicPreview::AimPoint(Shooter.Get(),this);
    PreviewAimPoint=AimPoint;
    const FVector Start=GetActorLocation();
    LaunchPosition=Start;
    LaunchVelocity=FPSMagicPreview::LaunchVelocity(Start,AimPoint,Cast.Speed,Shooter->GetActorForwardVector());
    FPSMagicPreview::SamplePath(Shooter.Get(),this,Start,LaunchVelocity,Cast.Gravity,
        Cast.Range,14.f,PreviewPoints,false,Cast.DropDelay);
    FPSMagicPreview::DrawPath(AimPreviewLines,PreviewPoints);
}
void AFPSFireballProjectile::UpdateHover()
{
    if(!IsValid(Shooter.Get()))return;
    const FVector Desired=HoverPosition(Shooter.Get());
    // Prepared hover ignores world geometry unconditionally so stairs/railings
    // cannot snag the orb behind the player.
    SetActorLocation(Desired,false,nullptr,ETeleportType::TeleportPhysics);
    Core->SetVisibility(true);
}
void AFPSFireballProjectile::UpdateFlightFX(const FVector& PreviousPosition)
{
    // Core flames use local -X; trail particles keep their world-space birth
    // direction and position, so later actor/camera movement cannot lift them.
    SetActorRotation(Velocity.Rotation());
    if(GetNetMode()==NM_DedicatedServer)return;
    Core->SetVariableFloat(TEXT("User.FlightAge"),FlightAge);
    Trail->SetVariableVec3(TEXT("User.FlightDirection"),Velocity.GetSafeNormal());
    Trail->SetVariableFloat(TEXT("User.FlightSpeed"),Velocity.Size());
    Trail->SetVariablePosition(TEXT("User.PreviousPosition"),PreviousPosition);
    Trail->SetVariablePosition(TEXT("User.CurrentPosition"),GetActorLocation());
}
void AFPSFireballProjectile::UpdateOrbVisuals(float Delta,float Grow)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    const float Glow=.97f+.02f*FMath::Sin(Age*2.3f)+.01f*FMath::Sin(Age*3.7f+1.1f);
    if(bMoltenOvercharged)
    {
        MoltenUpgradeAge=(MoltenUpgradeAge<0.f)?0.f:MoltenUpgradeAge+Delta;
        const float Swell=FMath::Lerp(1.f,1.38f,FMath::Clamp(MoltenUpgradeAge/.28f,0.f,1.f))+.03f*FMath::Sin(Age*6.5f);
        Core->SetRelativeScale3D(FVector(FMath::Max(.01f,Grow*Swell)));
        if(MoltenCoreFX && MoltenCoreFX->IsActive())
        {
            MoltenCoreFX->SetVariableFloat(TEXT("User.Scale"),1.f);
            MoltenCoreFX->SetVariableFloat(TEXT("User.Flight"),bFlying?1.f:0.f);
        }
        Light->SetLightColor(FLinearColor(1.f,.56f,.14f));
        Light->SetAttenuationRadius(360.f);
        const float UpgradeFlash=6500.f*FMath::Exp(-MoltenUpgradeAge*9.5f);
        Light->SetIntensity(2800.f*Grow*Glow+UpgradeFlash);
        return;
    }
    Core->SetRelativeScale3D(FVector(FMath::Max(.01f,Grow)));
    Light->SetIntensity(1250.f*Grow*Glow);
}
void AFPSFireballProjectile::TickFinished(float Delta)
{
    ImpactAge+=Delta;
    const float PrimaryFade=FMath::Exp(-ImpactAge*18.f)*FMath::Clamp((.24f-ImpactAge)/.06f,0.f,1.f);
    float Intensity=ImpactLightPeak*PrimaryFade;
    if(HasAuthority() && Cast.AftershockDamage>0.f && !bNetAftershockFired && ImpactAge>=Cast.AftershockDelay)
    {
        bNetAftershockFired=1;
        PresentAftershock();
        ForceNetUpdate();
        if(IsValid(Shooter.Get()) && !Shooter->IsA<AUnknownHumanoid>())
        {
            const FVector WaveOrigin=NetExplodePoint+(bNetSurfaceHit?NetExplodeNormal*4.f:FVector::ZeroVector);
            if(auto* Profile=ImpactModel())
            {
                ColdSteelAuthority::FScope Scope(Profile);
                Profile->ApplyFireballAftershock(Shooter.Get(),WaveOrigin,Cast);
            }
        }
    }
    if(AftershockLightAge>=0.f)
    {
        AftershockLightAge+=Delta;
        const float AfterFade=FMath::Exp(-AftershockLightAge*15.f)*FMath::Clamp((.28f-AftershockLightAge)/.07f,0.f,1.f);
        Intensity=FMath::Max(Intensity,AftershockLightPeak*AfterFade);
    }
    Light->SetIntensity(Intensity);
    const bool bPrimaryDone=ImpactAge>=.24f;
    const bool bAftershockDone=Cast.AftershockDamage<=0.f || (bAftershockPresented!=0 && AftershockLightAge>=.28f);
    if(bPrimaryDone && bAftershockDone){Light->SetIntensity(0.f);SetActorTickEnabled(false);}
}
void AFPSFireballProjectile::Tick(float Delta)
{
    Super::Tick(Delta);
    // 客户副本：变换由复制驱动，本地只演 FX——不跑弹道模拟，不与复制位置打架。
    if(!HasAuthority())
    {
        ResolveNetState();
        if(bFinished){TickFinished(Delta);return;}
        Age+=Delta;
        // 凝聚成长用本机时钟近似（~0.95s 抬手），复制延迟下比跟随远端手势状态更稳。
        const float GrowT=bFlying?1.f:FMath::Clamp(Age/.95f,0.f,1.f),Grow=GrowT*GrowT*(3-2*GrowT);
        UpdateOrbVisuals(Delta,Grow);
        if(bFlying)
        {
            if(Core && Core->GetAsset())Core->SetVariableFloat(TEXT("User.Flight"),1.f);
            if(Trail && Trail->GetAsset() && !Trail->IsActive())
            {
                const FVector CurPos=GetActorLocation();
                Trail->SetVariablePosition(TEXT("User.PreviousPosition"),ClientPrevPos.IsNearlyZero()?CurPos:ClientPrevPos);
                Trail->SetVariablePosition(TEXT("User.CurrentPosition"),CurPos);
                Trail->Activate(true);
            }
            FlightAge+=Delta;
            const FVector CurPos=GetActorLocation();
            if(ClientPrevPos.IsNearlyZero())ClientPrevPos=CurPos;
            const FVector StepDelta=CurPos-ClientPrevPos;
            if(StepDelta.SizeSquared()>1e-4f)
            {
                Velocity=StepDelta/FMath::Max(Delta,1e-4f);
                UpdateFlightFX(ClientPrevPos);
                ClientPrevPos=CurPos;
            }
            else if(Core && Core->GetAsset())
            {
                Core->SetVariableFloat(TEXT("User.FlightAge"),FlightAge);
            }
        }
        else if(bAimPreview)RefreshAimPreview();
        return;
    }
    if(bFinished){TickFinished(Delta);return;}
    if(!IsValid(Shooter.Get())||(!bNetAutonomous && !Source.IsValid())){Destroy();return;}
    if(const auto* Unknown=::Cast<AUnknownHumanoid>(Shooter.Get());Unknown&&Unknown->Dead()){Destroy();return;}
    if(const auto* Health=Shooter->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead()){Destroy();return;}
    Age+=Delta;
    const float T=bFlying?1.f:(Source.IsValid()?Source->GatherFraction():FMath::Clamp(Age/.35f,0.f,1.f)),Grow=T*T*(3-2*T);
    if(!bFlying && Cast.bMoltenCoreEnabled && !bMoltenOvercharged && Age>=Cast.MoltenChargeSeconds)
    {
        bMoltenOvercharged=1;
        Cast.Damage=FMath::FloorToFloat(Cast.Damage*(1.f+Cast.MoltenDamageBonus));
        Cast.Radius*=(1.f+Cast.MoltenRadiusBonus);
        NetRadius=Cast.Radius;
        if(Cast.AftershockDamage>0.f)
        {
            Cast.AftershockDamage=FMath::FloorToFloat(Cast.AftershockDamage*(1.f+Cast.MoltenDamageBonus));
            NetAftershockDamage=Cast.AftershockDamage;
        }
        PresentMoltenUpgrade();
        ForceNetUpdate();
    }
    UpdateOrbVisuals(Delta,Grow);
    if(!bFlying)
    {
        if(Age>=Cast.HoverDuration){Destroy();return;}
        if(!bNetAutonomous)UpdateHover();
        if(bAimPreview)RefreshAimPreview();
        return;
    }
    Core->SetVisibility(true);FlightAge+=Delta;
    FFPSAttackQuery Query(SCENE_QUERY_STAT(FireballMove),false,Shooter.Get());Query.AddIgnoredActor(this);
    FHitResult Hit;
    const FVector PreviousPosition=GetActorLocation();
    // Ballistic flight: the analytic position keeps the drop frame-rate independent, so the
    // preview line can reproduce the same arc with the same integration.
    // 平直弹道 specialization: gravity starts only after Cast.DropDelay (0 = original arc).
    const FVector Gravity(0,0,-Cast.Gravity);
    const FVector NextPosition=FPSMagicPreview::LimitStep(PreviousPosition,
        FPSMagicPreview::DelayedBallistic(LaunchPosition,LaunchVelocity,Cast.Gravity,FlightAge,Cast.DropDelay),Cast.Range-Distance);
    Velocity=LaunchVelocity+Gravity*FMath::Max(0.f,FlightAge-Cast.DropDelay);
    const auto* WidowShooter = ::Cast<AShadowWidowLord>(Shooter.Get());
    const bool bEnemyTraceToPlayer = Shooter->IsA<AUnknownHumanoid>() || (WidowShooter && !WidowShooter->IsPlayerAlly());
    const bool Blocked = bEnemyTraceToPlayer ? RangedAttackQuery::TraceToPlayer(GetWorld(),Shooter.Get(),Hit,PreviousPosition,NextPosition,14.f,Query) :
        RangedAttackQuery::SweepSingle(GetWorld(), Shooter.Get(), Hit,PreviousPosition,NextPosition,FQuat::Identity,ECC_Visibility,FCollisionShape::MakeSphere(14),Query);
    if(Blocked&&ShadowPlate::Intercept(Hit,Shooter.Get(),Velocity,Cast.Damage*(1.f+Cast.MagicDamageBonus),
        ShadowPlate::EKind::Fireball,Cast.Speed))
    {
        // No original explosion, burn or aftershock. EndPlay releases the source component.
        SetActorLocation(Hit.Location);
        Destroy();
        return;
    }
    SetActorLocation(Blocked?Hit.Location:NextPosition);
    if(!bWaterContact)
        if(auto* Water=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>())
            bWaterContact=Water->TryFireCrossing(PreviousPosition,Blocked?FVector(Hit.ImpactPoint):NextPosition,Cast.Radius,false);
    Distance+=FVector::Distance(PreviousPosition,GetActorLocation());
    UpdateFlightFX(PreviousPosition);
    if(Blocked)Explode(&Hit);else if(Distance>=Cast.Range-UE_KINDA_SMALL_NUMBER)Explode(nullptr);
}
void AFPSFireballProjectile::PresentMoltenUpgrade()
{
    if(bMoltenPresented || bFinished)return;
    if(GetNetMode()==NM_DedicatedServer){bMoltenPresented=1;return;}
    if(!MoltenCoreAsset && !MoltenUpgradeAsset && !MoltenSound)return;
    bMoltenPresented=1;
    MoltenUpgradeAge=0.f;
    if(MoltenUpgradeAsset)
        UNiagaraFunctionLibrary::SpawnSystemAttached(MoltenUpgradeAsset,Body,NAME_None,FVector::ZeroVector,FRotator::ZeroRotator,EAttachLocation::KeepRelativeOffset,true,true,ENCPoolMethod::AutoRelease);
    if(MoltenCoreFX && MoltenCoreAsset)
    {
        MoltenCoreFX->SetAsset(MoltenCoreAsset);
        MoltenCoreFX->SetVariableFloat(TEXT("User.Scale"),1.f);
        MoltenCoreFX->SetVariableFloat(TEXT("User.Flight"),bFlying?1.f:0.f);
        MoltenCoreFX->Activate(true);
    }
    if(MoltenSound)
    {
        if(Shooter && Shooter->IsLocallyControlled())UGameplayStatics::PlaySound2D(this,MoltenSound,.58f,1.22f);
        else ColdSteelSpatialAudio::PlayAtLocation(this, MoltenSound, GetActorLocation(), EColdSteelAudioTier::SkillAndMagic, .52f, 1.22f);
    }
}
void AFPSFireballProjectile::PresentAftershock()
{
    if(bAftershockPresented || !GetWorld())return;
    bAftershockPresented=1;
    if(GetNetMode()==NM_DedicatedServer){AftershockLightAge=1.f;return;}
    SetActorTickEnabled(true);
    const FVector Contact=NetExplodePoint;
    const FVector Normal=NetExplodeNormal.IsNearlyZero()?FVector::UpVector:FVector(NetExplodeNormal).GetSafeNormal();
    const bool bSurfaceHit=bNetSurfaceHit!=0;
    const float EffectScale=(FMath::Max(50.f,Cast.Radius)/FireballImpactVisuals::BaselineRadius)*.88f;
    if(auto* GrassDeform=GetWorld()->GetSubsystem<UGrassDeformSubsystem>())
        GrassDeform->AddImpulse(Contact,Cast.Radius*GrassDeformTuning::FireballRadiusMultiplier*.9f,
            GrassDeformTuning::FireballImpulseStrength*.75f,GrassDeformTuning::FireballImpulseWaveSpeed);
    SpawnImpactEffects(Contact,Normal,bSurfaceHit,true);
    Light->SetWorldLocation(Contact+Normal*24.f);
    Light->SetIntensityUnits(ELightUnits::Lumens);
    Light->SetCastShadows(true);
    Light->SetLightColor(FLinearColor(1.f,.34f,.06f));
    Light->SetAttenuationRadius(FireballImpactVisuals::BaselineLightRadius*EffectScale);
    AftershockLightAge=0.f;
    AftershockLightPeak=11000.f*EffectScale;
    Light->SetIntensity(AftershockLightPeak);
}
void AFPSFireballProjectile::PresentExplosion(const FVector& Contact,const FVector& Normal,bool bSurfaceHit)
{
    Core->DeactivateImmediate();if(MoltenCoreFX)MoltenCoreFX->DeactivateImmediate();Light->SetIntensity(0);Trail->Deactivate();
    if(GetNetMode()==NM_DedicatedServer)return;
    const float EffectScale=Cast.Radius/FireballImpactVisuals::BaselineRadius;
    // Same event, same foot: the grass flatten is stamped on the contact the crater used, so
    // the flattened tufts and the bowl stay concentric. Cast.Radius is the single radius this
    // cast shares between damage and impact presentation, hence a 1.0 multiplier.
    if(auto* GrassDeform=GetWorld()->GetSubsystem<UGrassDeformSubsystem>())
        GrassDeform->AddImpulse(Contact,Cast.Radius*GrassDeformTuning::FireballRadiusMultiplier,
            GrassDeformTuning::FireballImpulseStrength,GrassDeformTuning::FireballImpulseWaveSpeed);
    SpawnImpactEffects(Contact,Normal,bSurfaceHit,false);
    // One short, shadowed warm flash lights the actual contact environment.
    Light->SetWorldLocation(Contact+Normal*22);
    Light->SetIntensityUnits(ELightUnits::Lumens);
    Light->SetCastShadows(true);
    Light->SetLightColor(bMoltenOvercharged?FLinearColor(1.f,.60f,.18f):FLinearColor(1.f,.48f,.13f));
    Light->SetAttenuationRadius(FireballImpactVisuals::BaselineLightRadius*EffectScale);
    ImpactLightPeak=FireballImpactVisuals::BaselineLightPeak*EffectScale*(bMoltenOvercharged?1.25f:1.f);
    Light->SetIntensity(ImpactLightPeak);
}
void AFPSFireballProjectile::SpawnImpactEffects(const FVector& Contact,const FVector& Normal,bool bSurfaceHit,bool bAftershock)
{
    // Capture the impact, not the projectile: a first-time package load may finish
    // after the short-lived replicated actor has left this client's world.
    auto Spawn=[World=GetWorld(),Contact,Normal,bSurfaceHit,bAftershock,Radius=Cast.Radius,
        bMolten=bMoltenOvercharged!=0,bWater=bWaterContact]
        (UNiagaraSystem* Impact,UMaterialInterface* RingMaterial,USoundBase* Sound,UNiagaraSystem* Molten)
    {
        if(World->bIsTearingDown)return;
        const FRotator Rotation=FRotationMatrix::MakeFromZ(Normal).Rotator();
        const float Scale=(bAftershock?FMath::Max(50.f,Radius)*.88f:Radius)/FireballImpactVisuals::BaselineRadius;
        if(Impact)if(auto* FX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(World,Impact,Contact+Normal*8.f,Rotation,
            FVector(Scale*FireballImpactVisuals::BaselineCombustionScale),true,false,ENCPoolMethod::AutoRelease))
        {
            FX->SetVariableFloat(TEXT("User.SurfaceHit"),bSurfaceHit?1.f:0.f);
            UThermalTargetSubsystem::RegisterFire(FX,(bAftershock?FVector(40,40,58):FVector(45,45,65))*Scale,
                FVector(0,0,bAftershock?22:25),bAftershock?.75f:.85f);
            FX->SetVariableVec3(TEXT("User.LocalUp"),Rotation.UnrotateVector(FVector::UpVector));
            FX->SetVariableFloat(TEXT("User.ImpactGrowth"),Scale-1.f);
            if(auto* Budget=World->GetSubsystem<UFluidPresentationSubsystem>())Budget->ConfigureSmoke(FX,bAftershock?7:9,bWater);
            FX->Activate(true);
        }
        if(Molten && (bAftershock || bMolten))
            UNiagaraFunctionLibrary::SpawnSystemAtLocation(World,Molten,Contact+Normal*(bAftershock?6.f:10.f),Rotation,
                FVector(Scale*(bAftershock?.9f:1.45f)),true,true,ENCPoolMethod::AutoRelease);
        const FVector WaveOrigin=Contact+(bSurfaceHit?Normal*4.f:FVector::ZeroVector);
        if(RingMaterial)if(auto* Ring=World->SpawnActor<AFireballShockwave>(WaveOrigin,Rotation))
            Ring->Setup(RingMaterial,Radius*(bAftershock?.95f:1.f),bSurfaceHit);
        if(Sound)
        {
            const float Volume=bAftershock?.62f:(bMolten?.82f:.72f);
            const float Pitch=bAftershock?FMath::FRandRange(.80f,.88f):FMath::FRandRange(.96f,1.04f);
            ColdSteelSpatialAudio::PlayAtLocation(World, Sound, Contact, EColdSteelAudioTier::SkillAndMagic, Volume, Pitch);
        }
    };
    if(!bImpactOnly)
    {
        Spawn(Explosion,Wave,ImpactSound,MoltenUpgradeAsset);
        return;
    }

    // A gun can trigger before fireball is learned/prepared, or be relevant to
    // a spectator before its wielder is mapped. Resolve the same cosmetic assets.
    const auto* Ability=Shooter?Shooter->FindComponentByClass<UFPSFireballComponent>():nullptr;
    if(!Ability)Ability=GetDefault<UFPSFireballComponent>();
    const auto Impact=Ability->ExplosionAsset;
    const auto Ring=Ability->ShockwaveAsset;
    const auto Sound=Ability->ImpactSoundAsset;
    const auto Molten=Ability->MoltenUpgradeAsset;
    auto Play=[Spawn,Impact,Ring,Sound,Molten](){Spawn(Impact.Get(),Ring.Get(),Sound.Get(),Molten.Get());};
    TArray<FSoftObjectPath> Missing;
    auto Request=[&Missing](const auto& Asset)
    {
        if(!Asset.IsNull() && !Asset.IsValid())Missing.Add(Asset.ToSoftObjectPath());
    };
    Request(Impact);Request(Ring);Request(Sound);
    if(bAftershock)Request(Molten);
    if(Missing.IsEmpty())Play();
    else UAssetManager::GetStreamableManager().RequestAsyncLoad(Missing,FStreamableDelegate::CreateWeakLambda(GetWorld(),MoveTemp(Play)));
}
void AFPSFireballProjectile::OnRep_MoltenOvercharged()
{
    ResolveNetState();
    if(bMoltenOvercharged && !bMoltenPresented && !bFinished)PresentMoltenUpgrade();
}
void AFPSFireballProjectile::OnRep_Aftershock()
{
    ResolveNetState();
    if(bNetAftershockFired && !bAftershockPresented)PresentAftershock();
}
void AFPSFireballProjectile::OnRep_Finished()
{
    ResolveNetState();
    if(!bFinished||bExplosionPresented)return;
    bExplosionPresented=1;
    PresentExplosion(NetExplodePoint,NetExplodeNormal,bNetSurfaceHit!=0);
}
UColdSteelStatusModel* AFPSFireballProjectile::ImpactModel() const
{
    if(bImpactOnly)return ColdSteelAuthority::ForPawn(Shooter.Get());
    if(const auto* Char=::Cast<AFPSGAMECharacter>(Shooter.Get()))
        if(auto* Profile=Char->GetNetShadowProfile())return Profile;
    return GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
}
void AFPSFireballProjectile::Explode(const FHitResult* Hit)
{
    if(bFinished)return;bFinished=true;ImpactAge=0;
    const FVector Center=GetActorLocation();
    const FVector Normal=Hit?FVector(Hit->ImpactNormal):(-Velocity).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
    const FVector Contact=Hit?FVector(Hit->ImpactPoint):Center;
    // 复制契约：远端副本靠这组字段在 OnRep_Finished 播同款爆炸表现。
    NetExplodePoint=Contact;NetExplodeNormal=Normal;bNetSurfaceHit=Hit!=nullptr;
    if(!bExplosionPresented){bExplosionPresented=1;PresentExplosion(Contact,Normal,Hit!=nullptr);}
    if(HasAuthority())
    {
        // Terrain damage: the hills heightfield gets a stamped crater. The hub arena is a
        // static floor and stays unchanged. 权威侧刻痕经 NetEdits 确定性下发，远端不重复刻。
        if(!bNetAutonomous)TerrainDestruction::CarveCrater(this,Contact,Normal,Cast.Radius);
        UAISense_Hearing::ReportNoiseEvent(this,Center,1.f,Shooter.Get(),1600,TEXT("Fireball"));
        // Keep the collision bone for direct-hit weakpoints; airbursts have no hit.
        // 联机：客人的球结算到自己的影子档案；主机玩家的球回落本机单例。
        const FVector WaveOrigin=Contact+(Hit?Normal*4:FVector::ZeroVector);
        if(auto* Unknown=::Cast<AUnknownHumanoid>(Shooter.Get()))Unknown->FireballImpact(WaveOrigin,Cast,Hit);
        else if(auto* Widow=::Cast<AShadowWidowLord>(Shooter.Get()))Widow->CinderImpact(WaveOrigin,Cast,Hit);
        else if(auto* Profile=ImpactModel())
        {
            ColdSteelAuthority::FScope Scope(Profile);
            Profile->ApplyFireballExplosion(Shooter.Get(),WaveOrigin,Cast,Hit,bImpactOnly?EFireballOrigin::Weapon:EFireballOrigin::Spell);
        }
    }
    if(Source.IsValid())Source->ProjectileFinished(this);Source.Reset();
    const bool bHasAftershock=Cast.AftershockDamage>0.f;
    SetLifeSpan(bHasAftershock?FMath::Max(1.6f,Cast.AftershockDelay+.85f):1.2f); // Let the world-space trail and optional aftershock finish cleanly.
    if(HasAuthority())ForceNetUpdate();
}
void AFPSFireballProjectile::EndPlay(const EEndPlayReason::Type Reason)
{ if(Source.IsValid())Source->ProjectileFinished(this);Source.Reset();Super::EndPlay(Reason); }

AFireballShockwave::AFireballShockwave()
{
    PrimaryActorTick.bCanEverTick=true;Mesh=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Ring"));SetRootComponent(Mesh);
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));Mesh->SetStaticMesh(Plane.Object);
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));AirShell=Sphere.Object;
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetCastShadow(false);Mesh->SetReceivesDecals(false);
}
void AFireballShockwave::Setup(UMaterialInterface* Material,float Radius,bool bSurfaceHit)
{
    MaxRadius=Radius;
    if(!bSurfaceHit)Mesh->SetStaticMesh(AirShell);
    Dynamic=Mesh->CreateDynamicMaterialInstance(0,Material);
    if(Dynamic)
    {
        Dynamic->SetScalarParameterValue(TEXT("SurfaceHit"),bSurfaceHit?1.f:0.f);
        Dynamic->SetScalarParameterValue(TEXT("Opacity"),1.f);
        Dynamic->SetScalarParameterValue(TEXT("HeatStrength"),FireballImpactVisuals::HeatStrength);
    }
    SetActorScale3D(FVector(FMath::Max(.01f,MaxRadius*.08f/50.f)));
    SetLifeSpan(FireballImpactVisuals::HeatDuration+.04f);
}
void AFireballShockwave::Tick(float Delta)
{
    Super::Tick(Delta);Age+=Delta;const float T=FMath::Clamp(Age/FireballImpactVisuals::HeatDuration,0.f,1.f);
    const float Expansion=.08f+.92f*(1-FMath::Pow(1-T,3.f));
    SetActorScale3D(FVector(FMath::Max(.01f,MaxRadius*2/100*Expansion)));
    if(Dynamic)Dynamic->SetScalarParameterValue(TEXT("Opacity"),FMath::Pow(1-T,FireballImpactVisuals::HeatFadeExponent));
}

AFireballWildfireBurst::AFireballWildfireBurst()
{
    PrimaryActorTick.bCanEverTick=true;
    bReplicates=true;
    Light=CreateDefaultSubobject<UPointLightComponent>(TEXT("WildfireLight"));
    SetRootComponent(Light);
    Light->SetCastShadows(false);
    Light->SetIntensityUnits(ELightUnits::Lumens);
    Light->SetLightColor(FLinearColor(1.f,.42f,.08f));
    Light->SetIntensity(0.f);
}
void AFireballWildfireBurst::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFireballWildfireBurst,NetRadius);
}
void AFireballWildfireBurst::Setup(float RadiusCM)
{
    NetRadius=FMath::Max(120.f,RadiusCM);
    Present();
    SetLifeSpan(.95f);
    ForceNetUpdate();
}
void AFireballWildfireBurst::BeginPlay()
{
    Super::BeginPlay();
    if(!HasAuthority() && NetRadius>0.f)Present();
}
void AFireballWildfireBurst::OnRep_Radius()
{
    Present();
}
void AFireballWildfireBurst::Present()
{
    if(bPresented || NetRadius<=0.f || !GetWorld())return;
    bPresented=1;
    if(GetNetMode()==NM_DedicatedServer){SetActorTickEnabled(false);return;}
    const auto* Comp=GetOwner()?GetOwner()->FindComponentByClass<UFPSFireballComponent>():nullptr;
    UNiagaraSystem* ExplosionFX=Comp?Comp->GetExplosionFX():nullptr;
    UMaterialInterface* WaveMat=Comp?Comp->GetShockwaveMaterial():nullptr;
    USoundBase* Sound=Comp?Comp->GetImpactSound():nullptr;
    const float Scale=FMath::Clamp(NetRadius/FireballImpactVisuals::BaselineRadius,.35f,1.5f)*.44f;
    if(ExplosionFX)if(auto* FX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,ExplosionFX,GetActorLocation(),FRotator::ZeroRotator,FVector(Scale*FireballImpactVisuals::BaselineCombustionScale),true,false,ENCPoolMethod::AutoRelease))
    {
        FX->SetVariableFloat(TEXT("User.SurfaceHit"),0.f);
        UThermalTargetSubsystem::RegisterFire(FX,FVector(32,32,42)*Scale,FVector(0,0,15),.55f);
        FX->SetVariableVec3(TEXT("User.LocalUp"),FVector::UpVector);
        FX->SetVariableFloat(TEXT("User.ImpactGrowth"),Scale-1.f);
        if(auto* Budget=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())Budget->ConfigureSmoke(FX,5,false);
        FX->Activate(true);
    }
    if(WaveMat)if(auto* Ring=GetWorld()->SpawnActor<AFireballShockwave>(GetActorLocation(),FRotator::ZeroRotator))
        Ring->Setup(WaveMat,NetRadius*.52f,false);
    Light->SetAttenuationRadius(NetRadius*.9f);
    LightPeak=5500.f*FMath::Clamp(Scale*1.4f,.6f,1.4f);
    Light->SetIntensity(LightPeak);
    if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound, GetActorLocation(), EColdSteelAudioTier::SkillAndMagic, .42f, FMath::FRandRange(1.22f,1.32f));
}
void AFireballWildfireBurst::Tick(float Delta)
{
    Super::Tick(Delta);
    if(!bPresented)return;
    Age+=Delta;
    const float Fade=FMath::Exp(-Age*16.f)*FMath::Clamp((.20f-Age)/.05f,0.f,1.f);
    Light->SetIntensity(LightPeak*Fade);
    if(Age>=.20f){Light->SetIntensity(0.f);SetActorTickEnabled(false);}
}
