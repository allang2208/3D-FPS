#include "BriarHoodMonster.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterComboContact.h"
#include "BriarHoodTiming.h"
#include "MonsterCombatComponent.h"
#include "MonsterCharacterMovementComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "FPSCombatHealthComponent.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

bool ABriarHoodMonster::ClearSight(const AActor* Victim) const
{
    if(!IsValid(Victim))return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BriarSight),false,this);
    Query.AddIgnoredActor(Victim);
    if(const auto* Body=MonsterTargeting::ContactBody(Cast<APawn>(Victim)))Query.AddIgnoredActor(Body);
    Victim->ForEachAttachedActors([&Query](AActor* A){if(A)Query.AddIgnoredActor(A);return true;});
    const FVector Origin=GetActorLocation();
    const FVector Aim=VillageDefenseCombat::Aim(Victim,Origin);
    for(float Height:{48.f,76.f})
    {
        if(!RangedAttackQuery::LineTraceTest(GetWorld(),this,Origin+FVector(0,0,Height),Aim,ECC_Visibility,Query))return true;
    }
    return false;
}

float ABriarHoodMonster::GetMonsterStopRange() const
{
    if(Target.IsValid()&&!ClearSight(Target.Get()))return 95.f;
    return BriarTiming::Base-(Clock()>=NextSwing?40.f:35.f);
}

bool ABriarHoodMonster::SelectAttack(APawn* Victim,EBriarAction& Action) const
{
    if(!HasAuthority()||IsMonsterBusy()||!IsValid(Victim)||Clock()<NextSwing||
        !GetCharacterMovement()->IsMovingOnGround())return false;
    const bool bStructure=VillageDefenseCombat::IsRaidTarget(this,Victim)||Victim->IsA<AVillageDefenseSection>();
    if(!bStructure&&!MonsterTargeting::IsLivingOpponent(Victim))return false;
    Action=EBriarAction::AttackClip;
    const FVector Origin=GetActorLocation();
    const FVector Delta=VillageDefenseCombat::Aim(Victim,Origin)-Origin;
    const float Range=Delta.Size2D();
    if(IceWallCombat::BlockingWall(this,Victim,BriarTiming::Start))return true;
    if(auto* Wall=VillageDefenseCombat::Blocking(this,Victim))
    {
        const FVector D=VillageDefenseCombat::Aim(Wall,Origin)-Origin;
        return D.Size2D()<=BriarTiming::Start&&FMath::Abs(D.Z)<=GetMonsterVerticalTolerance()&&ClearSight(Wall);
    }
    if(FMath::Abs(Delta.Z)>GetMonsterVerticalTolerance()||!ClearSight(Victim))return false;
    if(Range<=BriarTiming::Start)
    {
        if(!bStructure&&bPreferFlurry&&Clock()>=NextFlurry)Action=EBriarAction::AttackFlurry;
        return true;
    }
    const auto* Status=Combat->ResolveStatusComponent();
    if(!bStructure&&Range>=345.f&&Range<=BriarTiming::Travel+155.f&&Clock()>=NextRush&&
        FMath::Abs(Delta.Z)<=98.f&&(!Status||!Status->BlocksMovement()))
    {
        Action=EBriarAction::AttackRush;
        return true;
    }
    return false;
}

bool ABriarHoodMonster::CanMonsterAttack(APawn* Pawn) const
{
    EBriarAction Chosen;
    return SelectAttack(Pawn,Chosen);
}
bool ABriarHoodMonster::TryStartMonsterAttack(APawn* Pawn)
{
    EBriarAction Chosen;
    if(!SelectAttack(Pawn,Chosen))return false;
    const double Now=Clock();
    // Reacquiring a target during the walk home must not scale a full rush to walking speed.
    GetCharacterMovement()->MaxWalkSpeed=330.f;
    if(Chosen==EBriarAction::AttackRush)NextRush=Now+7.6;
    if(Chosen==EBriarAction::AttackFlurry)NextFlurry=Now+5.6;
    if(Chosen!=EBriarAction::AttackRush)bPreferFlurry=Chosen==EBriarAction::AttackClip;
    NextSwing=Now+(Chosen==EBriarAction::AttackClip?1.65:(Chosen==EBriarAction::AttackRush?3.10:3.05));
    Target=Pawn;StrikeTarget=Pawn;
    bRushBlocked=false;Steering.Reset();RushHits.Reset();
    Enter(Chosen);
    return true;
}
void ABriarHoodMonster::FaceMonsterCombatTarget(APawn* Pawn,float Dt)
{
    if(!HasAuthority()||IsMonsterControlled()||IsMonsterDead()||!IsValid(Pawn))return;
    const FVector To=VillageDefenseCombat::Aim(Pawn,GetActorLocation())-GetActorLocation();
    if(To.SizeSquared2D()<4.f)return;
    const float Turn=Attacking()?245.f:360.f;
    SetActorRotation(FRotator(0,FMath::FixedTurn(GetActorRotation().Yaw,To.Rotation().Yaw,Turn*Dt),0));
}

void ABriarHoodMonster::AdvanceRush(float From,float To)
{
    using namespace BriarTiming;
    if(bRushBlocked)return;
    auto* Move=Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement());
    const auto* Status=Combat->ResolveStatusComponent();
    if(!Move||!Move->IsMovingOnGround()||(Status&&Status->BlocksMovement())){bRushBlocked=true;return;}
    const FVector Facing=GetActorForwardVector().GetSafeNormal2D();
    const FVector Heading=MonsterContextSteering::ComputeGroundSteeringDir(this,Facing,StrikeTarget.Get(),
        Steering,Clock(),155.f,true,true);
    if(FVector::DotProduct(Heading,Facing)<.80f){bRushBlocked=true;return;}
    // Root lock is baked into the UE clip. Consume travel exactly once on the server.
    const float TravelCM=(Distance(To)-Distance(From))*FMath::Clamp(Move->GetMaxSpeed()/330.f,0.f,1.f);
    const float Seconds=(FMath::Min(To,float(Stop))-FMath::Max(From,float(Drive)))/Hz;
    if(Seconds<=0.f||TravelCM<=.001f)return;
    const float Speed=TravelCM/Seconds;
    float Remaining=TravelCM;
    const uint16 Serial=Cue.Serial;
    while(Remaining>.001f&&Attacking())
    {
        const float Requested=FMath::Min(Remaining,34.f);
        float Step=Requested;
        if(const auto* Body=MonsterTargeting::ContactBody(StrikeTarget.Get());IsValid(Body))
        {
            const FVector ToBody=Body->GetActorLocation()-GetActorLocation();
            const float Side=FMath::Abs(float(FVector::CrossProduct(Heading,ToBody).Z));
            // Do not shorten the rush when the player has already sidestepped it.
            if(Side<=GetSimpleCollisionRadius()+Body->GetSimpleCollisionRadius()+16.f)
                if(const auto* Contact=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
                    Step=Contact->ClampMeleeLungeDelta(this,Body,Heading,Requested,8.f);
        }
        if(Step==Requested)
            if(const auto* Contact=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
                Step=Contact->ClampMonsterStepToPlayers(this,Heading,Step,8.f);
        if(Step<=.001f)
        {
            Strike(RushDamageMultiplier,46.f,true,GetActorLocation());
            if(Cue.Serial==Serial)bRushBlocked=true;
            return;
        }
        const FVector Old=GetActorLocation();
        FHitResult Ground;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(BriarRushFloor),false,this);
        if(StrikeTarget.IsValid())Query.AddIgnoredActor(StrikeTarget.Get());
        const FVector Probe=Old+Heading*(Step+22.f);
        if(!GetWorld()->LineTraceSingleByChannel(Ground,Probe,Probe-FVector(0,0,147),ECC_Pawn,Query)||
           !Move->IsWalkable(Ground))
        {
            bRushBlocked=true;
            break;
        }
        Move->MoveAlongFloor(Heading*Speed,Step/Speed);
        Move->bForceNextFloorCheck=true;
        if(!Attacking()||Cue.Serial!=Serial)return;
        const bool Stopped=Step+.001f<Requested||FVector::Dist2D(Old,GetActorLocation())<Step*.32f;
        // Intersect the actual path in bounded swept steps even on a slow server.
        Strike(RushDamageMultiplier,46.f,true,Old);
        if(!Attacking()||Cue.Serial!=Serial)return;
        if(Stopped)bRushBlocked=true;
        Remaining-=Step;
        if(bRushBlocked)break;
    }
}

void ABriarHoodMonster::Strike(float Scale,float HalfWidth,bool bRush,const FVector& PrevOrigin,uint8 Beat)
{
    if(!HasAuthority()||!Attacking())return;
    const uint16 Serial=Cue.Serial;
    const FVector Origin=GetActorLocation();
    const FVector Forward=GetActorForwardVector().GetSafeNormal2D();
    const float Reach=bRush?BriarTiming::RushReach:BriarTiming::Reach;
    const float Damage=FMath::Max(0.f,AttackDamage*Scale);
    const FVector Travel=Origin-PrevOrigin;
    TSet<TWeakObjectPtr<AActor>> SingleHit;
    auto& Seen=bRush?RushHits:SingleHit;
    auto Within=[&](const FVector& Aim,float Radius)
    {
        const FVector Offset=Aim-Origin;
        if(FMath::Abs(Offset.Z)>GetMonsterVerticalTolerance())return false;
        const double Along=Offset.Dot(Forward);
        const double Across=FMath::Abs(Offset.Dot(GetActorRightVector()));
        if(Along<-(bRush?Travel.Size2D():0.)||Across>HalfWidth+Radius)return false;
        if(bRush)return Along<=Reach+Radius;
        return Offset.Size2D()<=Reach && (Offset.IsNearlyZero()||Offset.GetSafeNormal2D().Dot(Forward)>=.48);
    };
    APawn* Primary=StrikeTarget.Get();
    if(IsValid(Primary))
    {
        if(auto* Ice=IceWallCombat::BlockingWall(this,Primary,Reach,.48f))
        {
            if(!Seen.Contains(Ice))
            {
                Seen.Add(Ice);
                IceWallCombat::ApplyMelee(this,Primary,Reach,Damage,.48f);
            }
            if(bRush)bRushBlocked=true;
            return;
        }
        AActor* Structure=VillageDefenseCombat::Blocking(this,Primary);
        if(!Structure&&(Primary->IsA<AVillageDefenseSection>()||VillageDefenseCombat::IsRaidTarget(this,Primary)))Structure=Primary;
        if(IsValid(Structure))
        {
            const FVector Aim=VillageDefenseCombat::Aim(Structure,Origin);
            if(!Seen.Contains(Structure)&&Within(Aim,0.f)&&ClearSight(Structure))
            {
                Seen.Add(Structure);
                UGameplayStatics::ApplyDamage(Structure,Damage,GetController(),this,UEnemyMeleeDamage::StaticClass());
                if(bRush)bRushBlocked=true;
            }
            return;
        }
    }
    TArray<APawn*> Candidates;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,Reach+125.f+Travel.Size2D(),Candidates);
    for(APawn* Candidate:Candidates)
    {
        APawn* Victim=Cast<APawn>(MonsterTargeting::DamageRecipient(Candidate));
        if(!MonsterTargeting::IsLivingOpponent(Victim)||Seen.Contains(Victim))continue;
        const APawn* Body=MonsterTargeting::ContactBody(Victim);
        if(!IsValid(Body))Body=Victim;
        const float Radius=FMath::Clamp(Body->GetSimpleCollisionRadius(),0.f,95.f);
        const FVector Aim=VillageDefenseCombat::Aim(Victim,Origin);
        if(!Within(Aim,Radius)||!ClearSight(Victim))continue;
        // An evaded or parried thrust cannot keep sampling the same player until it sticks.
        Seen.Add(Victim);
        const FVector Dir=(Aim-Origin).GetSafeNormal2D(UE_SMALL_NUMBER,Forward);
        const FVector Contact=Aim-Dir*Radius+FVector(0,0,18.f);
        FHitResult Hit(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),Contact,-Dir);
        Hit.TraceStart=Origin+FVector(0,0,22);Hit.TraceEnd=Contact;
        const auto* Vitals=Victim->FindComponentByClass<UFPSCombatHealthComponent>();
        const float Before=Vitals?Vitals->Health:0.f;
        const bool Link=Cue.Action==EBriarAction::AttackFlurry && Beat+1<UE_ARRAY_COUNT(BriarTiming::Cuts);
        const float Applied=UGameplayStatics::ApplyPointDamage(Victim,Damage,Dir,Hit,GetController(),this,
            Link?UMonsterComboContact::StaticClass():UEnemyMeleeDamage::StaticClass());
#if WITH_EDITOR
        static const bool bWire=FParse::Param(FCommandLine::Get(),TEXT("BriarWire"));
        if(bWire)UE_LOG(LogTemp,Display,TEXT("BH_DAMAGE seq=%u beat=%u remote=%d at=%.4f applied=%.3f"),
            Serial,Beat,int32(!Victim->IsLocallyControlled()),Clock()-Cue.Start,Applied);
#endif
        if(!IsValid(this)||Cue.Serial!=Serial||IsMonsterDead())return;
        if(!IsValid(Victim)||Applied<=0.f||(IsValid(Vitals)&&Vitals->Health>=Before))continue;
        if(!(ConfirmedMask&(1u<<Beat)))
        {
            ConfirmedMask|=1u<<Beat;
            const double At=Clock();
            Cue.LastBeatPlusOne=Beat+1;
            Cue.ContactMs=uint16(FMath::RoundToInt((At-Cue.Start)*1000.));
            Cue.ContactPoint=Contact;
            Cue.SampleMs=Cue.ContactMs;
            ForceNetUpdate();
            MulticastContact(Serial,Beat,At,Contact);
        }
        if(MonsterTargeting::IsLivingOpponent(Victim))
            if(auto* Effect=UCombatStatusFormula::GetOrAdd(Victim))Effect->AddIndependentBleedingHit(this,Hit,5.f);
    }
}

void ABriarHoodMonster::StepAttack(float From,float To,float Dt)
{
    using namespace BriarTiming;
    const float A=From*Hz,B=To*Hz;
    const uint16 Serial=Cue.Serial;
    auto Crossed=[&](int32 Frame){return A<Frame&&B>=Frame;};
    const bool bRush=Cue.Action==EBriarAction::AttackRush;
    const bool bCombo=Cue.Action==EBriarAction::AttackFlurry;
    bool bTrack=B<(bRush?29.f:18.f);
    if(bCombo)for(int32 Cut:Cuts)bTrack|=(B>Cut-11&&B<Cut-4);
    if(bTrack)FaceMonsterCombatTarget(StrikeTarget.Get(),Dt);
    if(!bRush && !bCombo)
        MonsterMeleeSpacing::Beat(this, StrikeTarget.Get(), From, To, float(Clip)/Hz, MonsterMeleeSpacing::EStep::Weapon);
    if(bCombo)
    {
        for(int32 I=0;I<UE_ARRAY_COUNT(Cuts);++I)
        {
            const float Open=I?float(Cuts[I-1]+2)/Hz:0.f;
            MonsterMeleeSpacing::Beat(this, StrikeTarget.Get(), From, To, float(Cuts[I])/Hz, MonsterMeleeSpacing::EStep::Claw, Open);
        }
    }
    if(bRush&&A<Stop&&B>=Drive&&!bRushBlocked)
    {
        AdvanceRush(A,B);
        if(Serial==Cue.Serial&&bRushBlocked)
        {
            Cue.RushStoppedAt=To;
            ForceNetUpdate();
        }
    }
    else if(bCombo)
    {
        for(uint8 I=0;I<UE_ARRAY_COUNT(Cuts);++I)
        {
            if(Crossed(Cuts[I]))Strike(I==4?FlurryFinisherDamageMultiplier:FlurryTickDamageMultiplier,54.f,false,GetActorLocation(),I);
            if(Cue.Serial!=Serial)return;
        }
    }
    else if(!bRush&&Crossed(Clip))Strike(ClipDamageMultiplier,58.f,false,GetActorLocation());
    const float EndFrame=bRush?RushSample(To,Cue.RushStoppedAt)*Hz:B;
    if(Serial==Cue.Serial&&EndFrame>=(bRush?144.f:(bCombo?128.f:64.f)))Enter(EBriarAction::Idle);
}
