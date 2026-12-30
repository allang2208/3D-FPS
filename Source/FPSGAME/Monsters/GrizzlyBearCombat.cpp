#include "GrizzlyBearMonster.h"
#include "GrizzlyTravel.h"
#include "MonsterCombatTuning.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterDamageBalance.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "FPSCombatHealthComponent.h"
#include "FleshHandMonster.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Movement/EntityBodyContact.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

namespace GrizzlyStrike
{
    // HitBits is cleared by Enter, including interruptions, stun and death.
    static constexpr uint8 SweepConnected=1u<<3;
    static constexpr float SweepPush=600.f, SweepStun=1.f;
    static constexpr float SweepHitKey=51.f;
    // Wait for the 0.27 s swept push to settle, not the rest of the 145-key clip.
    static constexpr float LinkKey=SweepHitKey+.27f*60.f*GrizzlyTuning::ClawRate;
    static const FName Rush(TEXT("PounceRunIn"));
    static const FName Triple(TEXT("AttackTripleClaw")), Sweep(TEXT("AttackSingleSweep")), Pounce(TEXT("AttackPounce"));
    static float Distance(const APawn* Target,const AActor* From)
    {
        return float(FVector::Dist2D(From->GetActorLocation(),VillageDefenseCombat::Aim(Target,From->GetActorLocation())));
    }
    static float FloorDifference(const ACharacter* Bear,const APawn* Target)
    {
        const APawn* Body=MonsterTargeting::ContactBody(Target);
        if(!Body)return MAX_flt;
        float R=0.f,H=0.f;
        Body->GetSimpleCollisionCylinder(R,H);
        const double Feet=Bear->GetActorLocation().Z-Bear->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        return float(FMath::Abs(Feet-(Body->GetActorLocation().Z-H)));
    }
}

float AGrizzlyBearMonster::Clearance(const APawn* Target) const
{
    float Radius=GrizzlyTuning::PlayerRadius,Height=0.f;
    if(const APawn* Body=MonsterTargeting::ContactBody(Target))Body->GetSimpleCollisionCylinder(Radius,Height);
    return GrizzlyTuning::Guard+FMath::Max(GrizzlyTuning::PlayerRadius,Radius)+GrizzlyTuning::BrakePad;
}

float AGrizzlyBearMonster::Reach(const APawn* Target,bool bContact) const
{
    using namespace GrizzlyTuning;
    const auto* Sub=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    const APawn* Body=MonsterTargeting::ContactBody(Target);
    // A turning bear needs the full forward profile even before it faces the target.
    const float Base=FMath::Max(Entry,Clearance(Target)+ReadMargin-BrakePad);
    const float Start=Sub && Body?Sub->ComputeEnvelopeAwareHitReach(this,Body,Base,ReadMargin):Base;
    return Start+(bContact?HitPadding:0.f);
}

float AGrizzlyBearMonster::GetMonsterStopRange() const
{
    using namespace GrizzlyTuning;
    APawn* Victim=Tracked.Get();
    const auto* Sub=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    const float Minimum=Sub && Sub->IsEntityRegistered(this)?Sub->ComputeMinCombatStopRange(this,BrakePad):StandOff;
    if(Victim && !HasMonsterCloseSight(Victim))return Minimum;
    const float Start=Victim?Reach(Victim,false):Guard+PlayerRadius+ReadMargin;
    return FMath::Max(Minimum,Start-16.f);
}

bool AGrizzlyBearMonster::VisibleFrom(FVector At,const APawn* Target,const FVector& Aim) const
{
    FCollisionQueryParams Q(SCENE_QUERY_STAT(GrizzlyStrikeSight),false,this);
    Q.AddIgnoredActor(Target);
    if(const APawn* Body=MonsterTargeting::ContactBody(Target))Q.AddIgnoredActor(Body);
    FHitResult Block;
    return !MagicOcclusion::TraceBlocker(GetWorld(),At,Aim,Q,Block,this);
}

bool AGrizzlyBearMonster::HasMonsterCloseSight(APawn* Target) const
{
    if(!IsValid(Target))return false;
    const FVector Aim=VillageDefenseCombat::Aim(Target,GetActorLocation());
    return VisibleFrom(GetPawnViewLocation(),Target,Aim+FVector(0,0,19));
}

FVector AGrizzlyBearMonster::Predict(const APawn* Target,float Left,bool bDash) const
{
    using namespace GrizzlyTuning;
    const APawn* Body=MonsterTargeting::ContactBody(Target);
    const FVector From=GetActorLocation();
    const FVector Direct=VillageDefenseCombat::Aim(Target,From);
    if(!Body||Left<=.001f)return Direct;
    FVector Ahead;
    if(bDash)
    {
        // Keep a bounded horizontal lead. A long run gets new observations
        // along the way, and the actual flight direction locks at takeoff.
        Ahead=MonsterSpellAim::PredictTargetPosition(this,Body,FMath::Min(.82f,Left),275.f,.82f);
    }
    else Ahead=MonsterSpellAim::PredictTargetPosition(this,Body,FMath::Min(Left,.48f),125.f,.73f);
    for(float Fraction:{1.f,.5f})
    {
        const FVector Test=Direct+(Ahead-Body->GetActorLocation())*Fraction;
        if(VisibleFrom(GetPawnViewLocation(),Target,Test+FVector(0,0,19)))return Test;
    }
    return Direct;
}

void AGrizzlyBearMonster::FaceMonsterCombatTarget(APawn* Target,float Dt)
{
    if(HasAuthority()&&!IsMonsterBusy()&&!IsMonsterControlled()&&IsValid(Target))
        Steer(Target,Dt,0.f,false);
}

void AGrizzlyBearMonster::Steer(APawn* Target,float Dt,float Left,bool bDash)
{
    const FVector Dir=(Predict(Target,Left,bDash)-GetActorLocation()).GetSafeNormal2D();
    if(Dir.IsNearlyZero())return;
    const float Speed=bDash?(Left<.35f?140.f:350.f):305.f;
    const float Yaw=FMath::FixedTurn(float(GetActorRotation().Yaw),float(Dir.Rotation().Yaw),Speed*Dt);
    SetActorRotation(FRotator(0,Yaw,0));
    StrikeDir=GetActorForwardVector();
}

bool AGrizzlyBearMonster::Ground(FVector Test,FHitResult& Result) const
{
    // Use the pawn's walkable collision channel, not WorldDynamic object
    // queries which also hit camera-only shields and equipment.
    const auto* Cap=GetCapsuleComponent();
    const double Foot=Test.Z-Cap->GetScaledCapsuleHalfHeight();
    const FVector Top(Test.X,Test.Y,Foot+93.);
    const FVector Bottom(Test.X,Test.Y,Foot-100.);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(GrizzlyFloor),false,this);
    FCollisionResponseParams Responses(Cap->GetCollisionResponseToChannels());
    Responses.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
    return GetWorld()->LineTraceSingleByChannel(Result,Top,Bottom,Cap->GetCollisionObjectType(),Query,Responses)
        && Result.ImpactNormal.Z>=GetCharacterMovement()->GetWalkableFloorZ()
        && FMath::Abs(Foot-Result.ImpactPoint.Z)<89.;
}

bool AGrizzlyBearMonster::CanPounce(APawn* Target,bool bFollowSweep) const
{
    using namespace GrizzlyTuning;
    const float Range=GrizzlyStrike::Distance(Target,this);
    if(Range<PounceMin || Range>PounceMax || (!bFollowSweep && Now()<NextPounce) || Immobilized())return false;
    const FVector Start=GetActorLocation();
    const FVector Aim=Predict(Target,ImpactSeconds(AirMax),true);
    const FVector Dir=(Aim-Start).GetSafeNormal2D();
    if(Dir.IsNearlyZero() || GrizzlyStrike::FloorDifference(this,Target)>105.f+.20f*Range)return false;
    const float Free=Range-Clearance(Target);
    if(Free<Flight+90.f)return false;
    const float Dist=Free-Recovery;
    if(Range>Dist+PawForward+PounceRadius)return false;
    return OpenLane(Target,Dir,Dist);
}

bool AGrizzlyBearMonster::OpenLane(const APawn* Target,const FVector& Direction,float DistanceCM) const
{
    if(DistanceCM<1.f||Direction.IsNearlyZero())return false;
    const auto* Cap=GetCapsuleComponent();
    FCollisionQueryParams Q(SCENE_QUERY_STAT(GrizzlyCharge),false,this);
    Q.AddIgnoredActor(Target);
    if(const auto* Body=MonsterTargeting::ContactBody(Target))Q.AddIgnoredActor(Body);
    FCollisionResponseParams Responses(Cap->GetCollisionResponseToChannels());
    Responses.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
    const float HH=Cap->GetScaledCapsuleHalfHeight(),R=Cap->GetScaledCapsuleRadius();
    const auto Shape=FCollisionShape::MakeCapsule(R,HH);
    FHitResult Block;
    const FVector Start=GetActorLocation();
    // Walk the support profile instead of checking a horizontal tunnel through
    // a sloping floor. Probe the air arc above the launch lane as well.
    const FVector Lift(0,0,43);
    FVector Prev=Start;
    const int32 Steps=FMath::Max(1,FMath::CeilToInt(DistanceCM/54.f));
    for(int32 I=1;I<=Steps;++I)
    {
        FVector P=Prev+Direction*(DistanceCM/Steps);
        if(!Ground(P,Block))return false;
        const double NextZ=Block.ImpactPoint.Z+HH+2.15;
        if(FMath::Abs(NextZ-Prev.Z)>GetCharacterMovement()->MaxStepHeight+4.)return false;
        P.Z=NextZ;
        if(GetWorld()->SweepSingleByChannel(Block,Prev+Lift,P+Lift,FQuat::Identity,
            Cap->GetCollisionObjectType(),Shape,Q,Responses))return false;
        Prev=P;
    }
    return true;
}

bool AGrizzlyBearMonster::CanMonsterAttack(APawn* Target) const
{
    if(!HasAuthority()||IsMonsterBusy()||IsMonsterControlled()||!IsValid(Target)
        ||!MonsterTargeting::IsLivingOpponent(Target)||Now()<NextAttack||!GetCharacterMovement()->IsMovingOnGround())return false;
    const float Range=GrizzlyStrike::Distance(Target,this);
    if(Range>GrizzlyTuning::PounceMax || !HasMonsterCloseSight(Target))return false;
    if(Range<=Reach(Target,false))return GrizzlyStrike::FloorDifference(this,Target)<=GetMonsterVerticalTolerance();
    return CanPounce(Target);
}

bool AGrizzlyBearMonster::TryStartMonsterAttack(APawn* Target)
{
    using namespace GrizzlyStrike;
    if(!CanMonsterAttack(Target))return false;
    const float Range=Distance(Target,this);
    const bool Dash=Range>Reach(Target,false);
    if(Dash)
    {
        BeginPounce(Target,false);
    }
    else
    {
        StrikeTarget=Target;
        Tracked=Target;
        StrikeDir=GetActorForwardVector();
        NextAttack=Now()+AttackInterval;
        const FName Action=bAlternate&&!Immobilized()?Sweep:Triple;
        bAlternate=Action==Triple;
        Enter(Action,GrizzlyTuning::ClawRate);
    }
    return true;
}

void AGrizzlyBearMonster::BeginPounce(APawn* Target,bool bFollowSweep)
{
    StrikeTarget=Target;
    Tracked=Target;
    StrikeDir=GetActorForwardVector();
    NextAttack=Now()+AttackInterval;
    NextPounce=Now()+FMath::Max(1.f,PounceCooldown);
    if(GrizzlyStrike::Distance(Target,this)>GrizzlyTuning::Handoff)
    {
        Enter(GrizzlyStrike::Rush);
        MulticastBeat(TEXT("Charge"),GetActorLocation(),FVector::UpVector,0.f);
        return;
    }
    // Skip the stationary anticipation on a confirmed follow-up. Use the
    // victim's actual position after contact, never a projected 6 m endpoint.
    StartPounceClip(Target,bFollowSweep);
    if(bFollowSweep)MulticastBeat(TEXT("Charge"),GetActorLocation(),FVector::UpVector,0.f);
}

void AGrizzlyBearMonster::StartPounceClip(APawn* Target,bool bRunning)
{
    using namespace GrizzlyTuning;
    const float Room=GrizzlyStrike::Distance(Target,this)-Clearance(Target);
    const APawn* Body=MonsterTargeting::ContactBody(Target);
    const FVector To=(VillageDefenseCombat::Aim(Target,GetActorLocation())-GetActorLocation()).GetSafeNormal2D();
    const float Radial=Body?float(FVector::DotProduct(To,Body->GetVelocity())):0.f;
    Clock.AirScale=AirScale(Room);
    const float StartKey=bRunning?FirstRunKey:0.f;
    const float Left=ImpactSeconds(Clock.AirScale)-StartKey/(60.f*PounceRate);
    const float Lead=FMath::Clamp(Radial*Left*.82f,0.f,285.f);
    ApproachAdjustment=RunAdjustment(Room+Lead,Clock.AirScale);
    Enter(GrizzlyStrike::Pounce,PounceRate,StartKey);
}

void AGrizzlyBearMonster::UpdateRush(float Dt)
{
    using namespace GrizzlyTuning;
    APawn* Target=StrikeTarget.Get();
    if(!IsValid(Target) || !MonsterTargeting::IsLivingOpponent(Target) || Age()>2.3f ||
        !HasMonsterCloseSight(Target)){CancelMonsterAttack();return;}
    const float Range=GrizzlyStrike::Distance(Target,this);
    Steer(Target,Dt,ImpactSeconds(AirMax),true);
    auto CommitLeap=[&](float CurrentRange)
    {
        const float Room=CurrentRange-Clearance(Target);
        if(Room<Flight+90.f || !OpenLane(Target,StrikeDir,Room-Recovery)){CancelMonsterAttack();return;}
        StartPounceClip(Target,true);
    };
    if(Range<=Handoff){CommitLeap(Range);return;}
    // The run-in shares the swept path and the single cooldown of the
    // pounce. Bound both travel and yaw; a target can break the charge.
    const FVector To=(VillageDefenseCombat::Aim(Target,GetActorLocation())-GetActorLocation()).GetSafeNormal2D();
    if(FVector::DotProduct(StrikeDir,To)<.72f)
    {
        if(Age()>.30f)CancelMonsterAttack();
        return;
    }
    const float Before=MovedCM;
    float Left=FMath::Min(RushSpeed*Dt,Range-Handoff+1.f);
    while(Left>.01f)
    {
        const float Step=FMath::Min(Left,24.f);
        if(!Travel(Step)){CancelMonsterAttack();return;}
        Left-=Step;
    }
    if(FMath::FloorToInt(Before/300.f)!=FMath::FloorToInt(MovedCM/300.f))
        MulticastBeat(TEXT("Step"),GetActorLocation(),FVector::UpVector,0.f);
    // Commit on the same swept step. If we defer until the next tick,
    // even normal backpedalling can move the target back out of the gate.
    const float After=GrizzlyStrike::Distance(Target,this);
    if(After<=Handoff)CommitLeap(After);
}

bool AGrizzlyBearMonster::Advance(const FVector& Direction,float Amount,float& Moved)
{
    Moved=0.f;
    auto* Move=CastChecked<UMonsterCharacterMovementComponent>(GetCharacterMovement());
    const FVector From=GetActorLocation();
    FHitResult Floor;
    if(!Move->IsMovingOnGround() || !Ground(From+Direction*Amount,Floor))return false;
    if(!Move->CurrentFloor.IsWalkableFloor())
        Move->FindFloor(From,Move->CurrentFloor,false);
    if(!Move->CurrentFloor.IsWalkableFloor())return false;
    Move->MoveAlongFloor(Direction*(Amount*60.f),1.f/60.f);
    Move->bForceNextFloorCheck=true;
    Moved=FMath::Clamp(float(FVector::DotProduct(GetActorLocation()-From,Direction)),0.f,Amount);
    return true;
}

void AGrizzlyBearMonster::YieldSpace(APawn* Target,float Dt)
{
    if(!IsValid(Target)||!MonsterTargeting::IsLivingOpponent(Target)||Dt<=0.f)return;
    const FVector Here=GetActorLocation(),Forward=GetActorForwardVector().GetSafeNormal2D();
    const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    FVector Away=FVector::ZeroVector;
    float Missing=.5f;
    auto Consider=[&](APawn* P)
    {
        if(!IsValid(P) || FVector::DistSquared2D(Here,P->GetActorLocation())>FMath::Square(600.) ||
           !MonsterTargeting::IsLivingOpponent(P) || (Contacts && Contacts->AreMutuallyPassthrough(this,P)))return;
        const FVector Gap=VillageDefenseCombat::Aim(P,Here)-Here;
        const FVector Dir=Gap.GetSafeNormal2D();
        const double Facing=FVector::DotProduct(Dir,Forward);
        if(Facing<.1 || GrizzlyStrike::FloorDifference(this,P)>GetMonsterVerticalTolerance())return;
        // Cover a head turning toward a second player without moving the
        // selected attack target, or treating the bear's flank like its nose.
        const float Limit=P->IsPlayerControlled() ?
            GrizzlyTuning::BodyFront+P->GetSimpleCollisionRadius()+13.f : Clearance(P);
        const float Need=Limit-float(Gap.Size2D())-
            GrizzlyTuning::ForeOffset*float(FMath::Max(0.,.85-Facing));
        if(Need>Missing){Missing=Need;Away=-Dir;}
    };
    Consider(Target);
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
    {
        const auto* PC=It->Get();
        if(APawn* P=PC?PC->GetPawn().Get():nullptr; P && P!=Target)Consider(P);
    }
    if(Away.IsNearlyZero())return;
    float Step=FMath::Min3(Missing,380.f*Dt,22.f);
    if(Contacts)Step=Contacts->ClampMonsterStepToPlayers(this,Away,Step,8.f);
    if(Step<.1f)return;
    float Moved;
    Advance(Away,Step,Moved);
}

bool AGrizzlyBearMonster::Travel(float Amount)
{
    // The first non-zero pounce key is 0.0495 cm. Do not turn a sub-frame
    // fraction of that key into a permanent block for the entire action.
    TravelRemainder+=FMath::Max(0.f,Amount);
    if(TravelRemainder<.5f)return true;
    const float Want=TravelRemainder;
    TravelRemainder=0.f;
    if(Immobilized())return false;
    const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    float Allowed=Want;
    const FVector Start=GetActorLocation();
    auto Limit=[&](const APawn* Pawn)
    {
        if(!IsValid(Pawn)||!MonsterTargeting::IsLivingOpponent(Pawn))return;
        const APawn* Body=MonsterTargeting::ContactBody(Pawn);
        if(!Body)return;
        const FVector To=(Body->GetActorLocation()-Start).GetSafeNormal2D();
        if(FVector::DotProduct(StrikeDir,To)<=0.f)return;
        const FVector Gap=Body->GetActorLocation()-Start;
        if(FMath::Abs(Gap.Z)>GetMonsterVerticalTolerance()+65.f)return;
        const float Forward=float(FVector::DotProduct(Gap,StrikeDir));
        const float SideSq=FMath::Max(0.f,float(Gap.SizeSquared2D())-Forward*Forward);
        const float Desired=Clearance(Pawn);
        if(SideSq>=Desired*Desired)return;
        const float Safe=FMath::Max(0.f,Forward-FMath::Sqrt(Desired*Desired-SideSq));
        Allowed=FMath::Min(Allowed,Safe);
        if(Contacts && SideSq<FMath::Square(90.f))
            Allowed=Contacts->ClampMeleeLungeDelta(this,Body,StrikeDir,Allowed,GrizzlyTuning::BrakePad);
    };
    Limit(StrikeTarget.Get());
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
    {
        const auto* PC=It->Get();
        const APawn* Player=PC?PC->GetPawn():nullptr;
        if(Player!=StrikeTarget.Get())Limit(Player);
    }
    float Moved=0.f;
    if(Allowed>=.25f && !Advance(StrikeDir,Allowed,Moved))return false;
    MovedCM+=Moved;
    // Never repay rejected distance. One noisy floor step is not a wall.
    LostTravel=Moved<Want*.5f?LostTravel+Want-Moved:0.f;
    return LostTravel<12.f;
}

void AGrizzlyBearMonster::Hit(int32 Beat,const FVector& Center,bool bArea)
{
    const uint32 Serial=Clock.Serial;
    const bool Sweep=Clock.Action==GrizzlyStrike::Sweep;
    TWeakObjectPtr<APawn> FollowTarget;
    float BestFacing=-2.f;
    const float Scale=bArea?PounceDamageScale:(Sweep?1.02f:(Beat==2?1.22f:.68f));
    const float Damage=MonsterDamageBalance::Limit(PhysicalAttack*Scale,88.f);
    TArray<APawn*> Victims;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Center,bArea?PounceRadius+200.f:GrizzlyTuning::Entry+275.f,Victims);
    if(StrikeTarget.IsValid())Victims.AddUnique(StrikeTarget.Get());
    TSet<APawn*> Seen;
    for(APawn* Victim:Victims)
    {
        if(!IsValid(Victim)||Seen.Contains(Victim)||!MonsterTargeting::IsLivingOpponent(Victim))continue;
        Seen.Add(Victim);
        const FVector Point=VillageDefenseCombat::Aim(Victim,Center);
        const FVector Gap=Point-Center;
        const FVector Dir=Gap.GetSafeNormal2D();
        const APawn* Body=MonsterTargeting::ContactBody(Victim);
        float R=0.f,HH=0.f;
        if(Body)Body->GetSimpleCollisionCylinder(R,HH);
        if(bArea)
        {
#if WITH_EDITOR
            if(IsRunningCommandlet() && Victim->CanBeDamaged())
                UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE landing victim=%s planar=%.2f feetDz=%.2f"),*GetNameSafe(Victim),Gap.Size2D(),Gap.Z-HH);
#endif
            if(Gap.SizeSquared2D()>FMath::Square(PounceRadius+R) || FMath::Abs(Gap.Z-HH)>95.f)continue;
            if(!VisibleFrom(Center+FVector(0,0,35),Victim,Point+FVector(0,0,8)))continue;
        }
        else
        {
            if(Gap.Size2D()>Reach(Victim,true) || GrizzlyStrike::FloorDifference(this,Victim)>GetMonsterVerticalTolerance())continue;
            if(!Dir.IsNearlyZero() && FVector::DotProduct(StrikeDir,Dir)<(Sweep?.05f:(Beat==2?.48f:.32f)))continue;
            if(!HasMonsterCloseSight(Victim))continue;
        }
        const FVector Push=Dir.IsNearlyZero()?StrikeDir:Dir;
        const FVector At=Point-Push*FMath::Min(27.f,R*.58f);
        FHitResult Contact(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),At,-Push);
        Contact.TraceStart=bArea?Center:GetPawnViewLocation();
        Contact.TraceEnd=At;
        const auto* Vitals=Victim->FindComponentByClass<UFPSCombatHealthComponent>();
        const float HP=Vitals?Vitals->Health:0.f;
        const float Applied=UGameplayStatics::ApplyPointDamage(Victim,Damage,Push,Contact,GetController(),this,UEnemyMeleeDamage::StaticClass());
#if WITH_EDITOR
        if(IsRunningCommandlet() && bArea)
            UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE accepted=%.2f raw=%.2f initialHP=%.2f"),Applied,Damage,HP);
#endif
        if(Clock.Serial!=Serial||IsMonsterDead())return; // synchronous parry or retaliation
        if(!IsValid(Victim)||(!bArea && !Sweep) || !MonsterTargeting::IsLivingOpponent(Victim))continue;
        const bool Landed=Vitals?(IsValid(Vitals)&&!Vitals->IsDead()&&Vitals->Health<HP):Applied>0.f;
        if(!Landed || CombatControl::IsImmune(Victim) || MonsterTargeting::IsDownedArtisan(Victim))continue;
        if(Sweep)
        {
            // Stun cancels ordinary input/velocity. Install the authoritative
            // swept push afterwards; a wall stops it without a second wall stun.
            if(auto* Status=UCombatStatusFormula::GetOrAdd(Victim))Status->AddStun(GrizzlyStrike::SweepStun);
            if(Clock.Serial!=Serial || IsMonsterDead())return;
            if(!IsValid(Victim) || Victim->ActorHasTag(TEXT("KnockbackImmune")))continue;
            if(auto* Move=Victim->FindComponentByClass<UFPSCharacterMovementComponent>())
                Move->ApplyImpactPush(Push,GrizzlyStrike::SweepPush,false);
            else if(auto* Character=Cast<ACharacter>(Victim))
                UFleshHandPushComponent::Apply(Character,Push,GrizzlyStrike::SweepPush);
            else continue;
            // Everyone struck receives the effect, but only one follow-up
            // can be armed. Keep the original opponent ahead of bystanders.
            const float Facing=Victim==StrikeTarget.Get()?2.f:float(FVector::DotProduct(StrikeDir,Push));
            if(Facing>BestFacing){BestFacing=Facing;FollowTarget=Victim;}
            continue;
        }
        if(auto* Player=Cast<AFPSGAMECharacter>(Victim))
        {
            if(auto* Knock=UPlayerKnockdownComponent::GetOrCreate(Player))Knock->Apply();
        }
        else if(auto* Other=Victim->FindComponentByClass<UMonsterCombatComponent>())
            Other->ReceiveKnockdownEx(this,Push*205.f+FVector(0,0,105),1.15f,true);
    }
    if(Sweep && FollowTarget.IsValid() && Serial==Clock.Serial && !IsMonsterDead())
    {
        StrikeTarget=FollowTarget;
        HitBits|=GrizzlyStrike::SweepConnected;
        TravelRemainder=0.f;
    }
}

void AGrizzlyBearMonster::Impact(bool bPounce)
{
    // Sampled midpoints of the planted R6 foretoes at frame 140 / 161.
    // Reconstruct from the actual swept actor, never the predicted victim.
    const FVector Base=GetActorLocation();
    const FVector Offset=(GetActorForwardVector()*(bPounce?87.f:52.f)-GetActorRightVector()*.9f)*GrizzlyTuning::Size;
    FHitResult Floor,Wall;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(GrizzlyPawLand),false,this);
    if(StrikeTarget.IsValid())Query.AddIgnoredActor(StrikeTarget.Get());
    FVector Candidate=Base+Offset;
    if(MagicOcclusion::TraceBlocker(GetWorld(),Base, Candidate,Query,Wall,this))
        Candidate=Base+Offset*FMath::Max(0.f,Wall.Time-.12f);
    if(!Ground(Candidate,Floor)&&!Ground(Base,Floor))return;
    MulticastBeat(bPounce?TEXT("Land"):TEXT("Slam"),Floor.ImpactPoint,Floor.ImpactNormal,bPounce?PounceRadius:138.f*GrizzlyTuning::Size);
    if(bPounce)Hit(0,Floor.ImpactPoint,true);
}

void AGrizzlyBearMonster::UpdateAttack(float Dt,float EndFrame)
{
    using namespace GrizzlyStrike;
    const FName Type=Clock.Action;
    const bool Dash=Type==Pounce, Combo=Type==Triple;
    const float Length=Dash?206.f:(Combo?202.f:145.f);
    const uint32 Serial=Clock.Serial;
    const float Last=LastFrame;
    APawn* Target=StrikeTarget.Get();
    const bool Valid=IsValid(Target)&&MonsterTargeting::IsLivingOpponent(Target);
    if(!Valid && Last<(Dash?112.f:(Combo?36.f:47.f))){CancelMonsterAttack();return;}
    if(Type==Sweep && (HitBits&SweepConnected))
    {
        if(!Valid || IsMonsterControlled() || Immobilized() || !GetCharacterMovement()->IsMovingOnGround() ||
            MonsterTargeting::IsDownedArtisan(Target) || !HasMonsterCloseSight(Target))
        {
            HitBits&=~SweepConnected;
        }
        else
        {
            Steer(Target,Dt,0.f,false);
            if(EndFrame>=LinkKey)
            {
                const auto* Move=Target->FindComponentByClass<UFPSCharacterMovementComponent>();
                const bool Settling=Move && Move->HasImpactPush() && EndFrame<LinkKey+6.f;
                if(!Settling)
                {
                    HitBits&=~SweepConnected;
                    if(CanPounce(Target,true))
                    {
                        BeginPounce(Target,true);
                        return;
                    }
                }
            }
        }
    }
    // Corrections stop before each swing. Mid-air and impact direction are locked.
    const float Next=Dash?140.f:(!Combo?51.f:(Last<46?40.f:(Last<92?86.f:155.f)));
    const float Lock=Dash?112.f:Next-6.f;
    const bool Sight=Valid && Last<Lock && HasMonsterCloseSight(Target);
    if(Sight && EndFrame<Lock)
    {
        const float AirTime=Dash?(GrizzlyTuning::ImpactKey-GrizzlyTuning::Takeoff)*(Clock.AirScale-1.f):0.f;
        Steer(Target,Dt,(Next-EndFrame+AirTime)/(60.f*Clock.Rate),Dash);
    }
    // Only spend an actual gap, along the facing direction of this strike.
    // Armour, dodge, contact distance and per-claw hit angles are still
    // resolved independently at the original contact keys.
    float Follow=0.f;
    if(!Dash && Sight && !Immobilized() && GrizzlyStrike::FloorDifference(this,Target)<=GetMonsterVerticalTolerance())
    {
        const FVector Gap=VillageDefenseCombat::Aim(Target,GetActorLocation())-GetActorLocation();
        const float Range=float(Gap.Size2D());
        if(Range<=Clearance(Target)+305.f && FVector::DotProduct(StrikeDir,Gap.GetSafeNormal2D())>.84f)
            Follow=FMath::Max(0.f,Range-Clearance(Target));
    }
    auto TravelAt=[&](float Frame)
    {
        return Dash?GrizzlyTuning::PounceAt(Frame,ApproachAdjustment,Clock.AirScale):
            (Combo?0.f:GrizzlyTuning::Size*GrizzlyTuning::Sample(GrizzlyTravel::Sweep,Frame));
    };
    // Split large deltas at the hit and landing keys. Each interval is crossed once.
    const float Finish=FMath::Min(Length,EndFrame);
    float Cursor=Last;
    while(Cursor<Finish)
    {
        const float K=FMath::Min(Finish,float(FMath::FloorToInt(Cursor)+1));
        if(Dash && Cursor<112.f && K>=112.f)
        {
            // A charging player can spend the reserved launch room. Abort
            // rather than animate an airborne attack in the same spot.
            if(MovedCM<65.f || !Valid || !HasMonsterCloseSight(Target)
                || Distance(Target,this)<Clearance(Target)+95.f
                || !OpenLane(Target,StrikeDir,GrizzlyTuning::Flight*Clock.AirScale))
            {
                CancelMonsterAttack();
                return;
            }
        }
        // Do not chase the victim with the residual sweep displacement while
        // the hit is opening the space needed to launch.
        float Delta=Type==Sweep && (HitBits&SweepConnected)?0.f:TravelAt(K)-TravelAt(Cursor);
        if(Follow>0.f)
        {
            const float Step=GrizzlyTuning::PursuitSpeed((Cursor+K)*.5f,Combo)*(K-Cursor)/(60.f*Clock.Rate);
            Delta=FMath::Max(Delta,FMath::Min(Follow,Step));
            Follow=FMath::Max(0.f,Follow-Delta);
        }
        if(Delta>0.f && !Travel(Delta) && Dash && K<140.f)
        {
            if(K<112.f || MovedCM<65.f)
            {
                CancelMonsterAttack();
                return;
            }
            // The lane closed after launch. Land at the actual swept pose,
            // synchronize all peers and consume the impact exactly once.
            Clock.Start=Now()-GrizzlyTuning::ImpactSeconds(Clock.AirScale);
            LastFrame=140.f;
            ForceNetUpdate();
            Impact(true);
            return;
        }
        if(Clock.Serial!=Serial)return;
        auto Cross=[&](float Mark){return Cursor<Mark && K>=Mark;};
        auto Sound=[&](FName Name){MulticastBeat(Name,GetActorLocation()+StrikeDir*(72.f*GrizzlyTuning::Size),FVector::UpVector,0.f);};
        auto Claw=[&](int32 Beat)
        {
            if(HitBits & (1<<Beat))return;
            HitBits|=1<<Beat;
            Hit(Beat,GetActorLocation(),false);
        };
        if(Combo)
        {
            if(Cross(29))Sound(TEXT("Left"));
            if(Cross(40))Claw(0);
            if(Cross(75))Sound(TEXT("Right"));
            if(Cross(86))Claw(1);
            if(Cross(117))Sound(TEXT("Roar"));
            if(Cross(155))Claw(2);
            if(Cross(161))Impact(false);
        }
        else if(Dash)
        {
            if(Cross(20))Sound(TEXT("Charge"));
            if(Cross(60)||Cross(84))Sound(TEXT("Step"));
            if(Cross(101))Sound(TEXT("Leap"));
            if(Cross(140))Impact(true);
        }
        else
        {
            if(Cross(19))Sound(TEXT("Growl"));
            if(Cross(41))Sound(TEXT("Sweep"));
            if(Cross(SweepHitKey))Claw(0);
            if(Cross(81))Sound(TEXT("Step"));
        }
        if(Serial!=Clock.Serial)return;
        Cursor=K;
    }
    LastFrame=Finish;
    if(EndFrame>=Length)
    {
        NextAttack=Now()+AttackInterval;
        Resume();
    }
}
