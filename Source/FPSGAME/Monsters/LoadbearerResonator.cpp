#include "LoadbearerResonator.h"
#include "LoadbearerLord.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "../UI/StatusEffectsComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"

ALoadbearerResonator::ALoadbearerResonator()
{
    bReplicates=true;
    bNetUseOwnerRelevancy=true;
    SetReplicateMovement(false);
    SetNetUpdateFrequency(16.f);
    Tags.Add(TEXT("NoSkillTraining"));
    Tags.Add(TEXT("NoKillRewards"));
    Surface=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ResonatingStone"));
    SetRootComponent(Surface);
    Surface->SetMobility(EComponentMobility::Movable);
    Surface->SetCollisionObjectType(ECC_WorldDynamic);
    Surface->SetCollisionResponseToAllChannels(ECR_Ignore);
    Surface->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Surface->SetGenerateOverlapEvents(false);
    Surface->SetCanEverAffectNavigation(false);
    Surface->SetVisibility(false);
    Surface->SetCastShadow(false);
    Surface->SetVisibleInRayTracing(false);
    Surface->bAffectDistanceFieldLighting=false;
    Surface->bReceivesDecals=false;
    SetCanBeDamaged(true);
}

bool ALoadbearerResonator::IsActiveResonator() const
{
    if(IsActorBeingDestroyed() || Health<=0.f || Maximum<=0.f)return false;
    const auto* Lord=Cast<ALoadbearerLord>(GetOwner());
    if(!IsValid(Lord) || Lord->IsMonsterDead() || Lord->Motion.Pose!=ELoadbearerPose::Resonance)return false;
    if(CastId!=Lord->Motion.Serial)return false;
    return Lord->Clock()-Lord->Motion.Started<LoadbearerBeat::WindowEnd;
}

bool ALoadbearerResonator::GetResonatorVitals(float& OutHealth,float& OutMax,FText& OutName) const
{
    OutHealth=FMath::Max(0.f,Health);
    OutMax=FMath::Max(0.f,Maximum);
    OutName=NSLOCTEXT("Monsters","LoadbearerResonator","共鸣石碑");
    return OutMax>0.f;
}

FVector ALoadbearerResonator::GetOverheadAnchorWorld() const
{
    if(const auto* Lord=Cast<ALoadbearerLord>(GetOwner()); IsValid(Lord) && Lord->Stone && Lord->Stone->GetStaticMesh())
    {
        const FBox Box=Lord->Stone->Bounds.GetBox();
        if(Box.IsValid)return FVector(Box.GetCenter().X,Box.GetCenter().Y,Box.Max.Z+26.f);
    }
    if(Surface && Surface->GetStaticMesh())
    {
        const FBox Box=Surface->Bounds.GetBox();
        if(Box.IsValid)return FVector(Box.GetCenter().X,Box.GetCenter().Y,Box.Max.Z+26.f);
    }
    return GetActorLocation()+FVector(0.f,0.f,240.f);
}

void ALoadbearerResonator::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ALoadbearerResonator,Health);
    DOREPLIFETIME(ALoadbearerResonator,Maximum);
    DOREPLIFETIME(ALoadbearerResonator,HitTime);
    DOREPLIFETIME(ALoadbearerResonator,CastId);
}

float ALoadbearerResonator::TakeDamage(float Damage,const FDamageEvent& Event,AController* Source,AActor* Causer)
{
    auto* Lord=Cast<ALoadbearerLord>(GetOwner());
    if(!HasAuthority() || !CanBeDamaged() || !IsValid(Lord) || Lord->Resonator!=this ||
       Lord->Motion.Pose!=ELoadbearerPose::Resonance || CastId!=Lord->Motion.Serial ||
       Lord->IsMonsterDead() || Lord->Clock()-Lord->Motion.Started>=LoadbearerBeat::WindowEnd ||
       !FMath::IsFinite(Damage) || Damage<=0.f || Health<=0.f || Causer==Lord || Causer==this ||
       (Source && Source==Lord->GetController()) || (Causer && Causer->IsOwnedBy(Lord)))return 0.f;
    if(Event.IsOfType(FPointDamageEvent::ClassID))
    {
        const FHitResult& Hit=static_cast<const FPointDamageEvent&>(Event).HitInfo;
        // Remote reports can lack the component. The authority still
        // checks the reported point against this cast's live convex hulls.
        if(Hit.ImpactPoint.ContainsNaN())return 0.f;
        if(Hit.GetComponent()!=Surface)
        {
            FVector Nearest;
            const float Gap=Surface->GetClosestPointOnCollision(Hit.ImpactPoint,Nearest);
            if(Gap<0.f || Gap>18.f)return 0.f;
        }
    }
    const float Applied=FMath::Min(Damage,Health);
    Health=FMath::Max(0.f,Health-Applied);
    // Only the validated resonator health loss counts, not damage to the lord.
    Lord->Combat->Threat.Record(Lord,MonsterTargeting::DamageSourcePawn(Source,Causer),Applied);
    HitTime=Lord->Clock();
    ForceNetUpdate();
    if(Health<=0.f)
    {
        SetCanBeDamaged(false);
        Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Lord->BreakResonance();
    }
    else Super::TakeDamage(Applied,Event,Source,Causer);
    return Applied;
}

float ALoadbearerLord::ComputeStoneMaxHealth() const
{
    return FMath::Max(1.f,FMath::RoundToFloat(MaxHealth*FMath::Clamp(StoneHealthRatio,0.01f,1.f)));
}

bool ALoadbearerLord::HasStoneGuard() const
{
    if(Motion.Pose!=ELoadbearerPose::Resonance || IsMonsterDead() || !GetWorld())return false;
    // A proxy can receive the cast before the separate target actor. It must
    // not wait for that NetGUID to resolve to play the control protection.
    if(HasAuthority() && (!IsValid(Resonator) || Resonator->CastId!=Motion.Serial || Resonator->Health<=0.f))
        return false;
    return Clock()<Motion.Started+LoadbearerBeat::WindowEnd;
}

void ALoadbearerLord::SyncControlTags(bool bProtected)
{
    if(bControlTagsActive==bProtected)return;
    bControlTagsActive=bProtected;
    static const FName Keys[]={TEXT("ControlImmune"),TEXT("KnockbackImmune"),TEXT("ParryImmune")};
    for(int32 I=0;I<UE_ARRAY_COUNT(Keys);++I)
    {
        const uint8 Bit=uint8(1u<<I);
        if(bProtected)
        {
            if(!Tags.Contains(Keys[I])){Tags.Add(Keys[I]);GrantedControlTags|=Bit;}
        }
        else if((GrantedControlTags&Bit)!=0)Tags.Remove(Keys[I]);
    }
    if(!bProtected)GrantedControlTags=0;
}

void ALoadbearerLord::PublishStoneGuard(bool bEnabled)
{
    if(!HasAuthority() || bStoneGuardDisplayed==bEnabled)return;
    bStoneGuardDisplayed=bEnabled;
    SyncControlTags(bEnabled);
    static const FName Guard(TEXT("loadbearerStoneGuard"));
    if(bEnabled)
    {
        const float Remaining=float(FMath::Max(0.,Motion.Started+LoadbearerBeat::WindowEnd-Clock()));
        UStatusEffectsComponent::GetOrCreate(this)->SetTimed(Guard,Remaining);
    }
    else if(auto* Effects=FindComponentByClass<UStatusEffectsComponent>())Effects->Remove(Guard);
    FlushStatusChanges();
}

void ALoadbearerLord::StartResonance()
{
    using namespace LoadbearerBeat;
    BeatsReleased=0;
    Pulse=Echo=FLoadbearerPulse{};
    for(auto& W:Waves)W.Reset();
    FActorSpawnParameters Params;
    Params.Owner=this;
    Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Resonator=GetWorld()->SpawnActor<ALoadbearerResonator>(Stone->GetComponentLocation(),Stone->GetComponentRotation(),Params);
    if(!Resonator)
    {
        NextResonanceAt=Clock()+4.;
        CancelMonsterAttack();
        return;
    }
    Resonator->CastId=Motion.Serial;
    Resonator->Health=Resonator->Maximum=ComputeStoneMaxHealth();
    // Backstop if a world transition destroys the owner first.
    Resonator->SetLifeSpan(float(WindowEnd+2.));
    NextResonanceAt=Motion.Started+WindowEnd+14.;
    PublishStoneGuard(true);
    SyncResonator();
    ForceNetUpdate();
}

void ALoadbearerLord::OnRep_Resonator(ALoadbearerResonator* Previous)
{
    // The target and its owner travel on different actor channels. Remove
    // stale query collision even if the old target's destroy bunch is late.
    if(IsValid(Previous) && Previous!=Resonator.Get() && Previous->Surface)
        Previous->Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if(HasActorBegunPlay())SyncResonator();
}

void ALoadbearerLord::SyncResonator()
{
    if(!IsValid(Resonator))return;
    auto* Shape=Resonator->Surface.Get();
    if(!Stone || Motion.Pose!=ELoadbearerPose::Resonance || IsMonsterDead() ||
       Resonator->CastId!=Motion.Serial || Resonator->Health<=0.f ||
       Clock()-Motion.Started>=LoadbearerBeat::WindowEnd)
    {
        if(Shape->GetCollisionEnabled()!=ECollisionEnabled::NoCollision)
            Shape->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        return;
    }
    if(!Shape->GetStaticMesh())Shape->SetStaticMesh(Stone->GetStaticMesh());
    // Use the existing server physics transform and the interpolated
    // client transform. No second movement stream or pawn blocker.
    const FTransform& Pose=Stone->GetComponentTransform();
    if(!Shape->GetComponentTransform().Equals(Pose,.0001))
        Shape->SetWorldTransform(Pose,false,nullptr,ETeleportType::TeleportPhysics);
    if(Shape->GetCollisionEnabled()!=ECollisionEnabled::QueryOnly)
        Shape->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
}

void ALoadbearerLord::StopResonance()
{
    if(!HasAuthority())return;
    // Truncating a long channel must not keep the ordinary attacks locked
    // until the old clip's end. The break has its own, longer lockout.
    if(!IsActorBeingDestroyed() && !IsMonsterDead())
    {
        const double Now=Clock();
        if(BreakUntil<=Now)AxeReadyAt=FMath::Min(AxeReadyAt,Now+.93);
    }
    auto* Old=Resonator.Get();
    Resonator=nullptr;
    PublishStoneGuard(false);
    if(IsValid(Old))
    {
        Old->SetCanBeDamaged(false);
        Old->SetActorEnableCollision(false);
        if(IsActorBeingDestroyed())Old->Destroy();
        else Old->SetLifeSpan(.12f);
    }
    Pulse=Echo=FLoadbearerPulse{};
    for(auto& W:Waves)W.Reset();
    if(!IsActorBeingDestroyed())ForceNetUpdate();
}

void ALoadbearerLord::BreakResonance()
{
    if(!HasAuthority() || Motion.Pose!=ELoadbearerPose::Resonance || IsMonsterDead())return;
    const double Now=Clock();
    BreakUntil=Now+LoadbearerBeat::BreakSeconds;
    RecoilAxis=-GetActorForwardVector().GetSafeNormal2D();
    RecoilDistance=0.;
    bRecoilBlocked=false;
    HitUntil=PushUntil=0.;
    SwingPose=ELoadbearerPose::Idle;
    AxeReadyAt=BreakUntil+.3;
    NextResonanceAt=Now+14.;
    GetCharacterMovement()->StopMovementImmediately();
    if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->StopMovement();
    // Change pose first. All further contact callbacks fail the serial gate.
    ChooseMotion(true);
    if(Stone && Stone->IsSimulatingPhysics())
        Stone->AddAngularImpulseInRadians(GetActorRightVector()*2.9,NAME_None,true);
}

void ALoadbearerLord::StepBack(double Now)
{
    if(bRecoilBlocked || IsMonsterDead() || !GetCharacterMovement()->IsMovingOnGround())
    {
        bRecoilBlocked=true;
        return;
    }
    const double F=(Now-Motion.Started)*60.;
    const double Desired=BodyScale*(72.*FMath::SmoothStep(4.,29.,F)+82.*FMath::SmoothStep(21.,53.,F)+
        46.*FMath::SmoothStep(46.,78.,F));
    const auto* Capsule=GetCapsuleComponent();
    const double Height=Capsule->GetScaledCapsuleHalfHeight()+2.15;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerRecoilFloor),false,this);
    // Sweep the capsule with bounded substeps, checking for a floor at
    // every step. Even if backed into a wall the full stagger plays.
    while(Desired-RecoilDistance>.01)
    {
        const double Advance=FMath::Min(18.,Desired-RecoilDistance);
        const FVector Next=GetActorLocation()+RecoilAxis*Advance;
        const FVector Base=Next-FVector::UpVector*Height;
        FHitResult Floor;
        if(!GetWorld()->LineTraceSingleByChannel(Floor,Base+FVector::UpVector*22.,
            Base-FVector::UpVector*26.,ECC_Visibility,Q) || !GetCharacterMovement()->IsWalkable(Floor) ||
            Cast<APawn>(Floor.GetActor()) || Floor.bStartPenetrating)
        {
            bRecoilBlocked=true;
            break;
        }
        FHitResult Block;
        SetActorLocation(Floor.ImpactPoint+FVector::UpVector*Height,true,&Block);
        RecoilDistance+=Advance;
        if(Block.bStartPenetrating || Block.IsValidBlockingHit() || Motion.Pose!=ELoadbearerPose::StoneBreak)
        {
            bRecoilBlocked=true;
            break;
        }
    }
}
