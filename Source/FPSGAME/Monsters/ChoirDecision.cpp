#include "ChoirScore.h"
#include "Animation/AnimSequence.h"
#include "Engine/DamageEvents.h"
#include "GameFramework/Controller.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "MonsterSpellAim.h"
#include "../Movement/EntityBodyContact.h"
#include "../Skills/MagicOcclusion.h"

double ADarkHighPriestBoss::Now() const
{
    const auto* GS=GetWorld()->GetGameState();
    return GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
}
bool ADarkHighPriestBoss::IsMonsterKnockedDown() const {return Knockdown&&Knockdown->IsControlling();}
bool ADarkHighPriestBoss::TryStartMonsterAttack(APawn* P){return Combat&&Combat->TryAttack(P);}
bool ADarkHighPriestBoss::GetMonsterVitals(float& HP,float& Max,FText& Name) const
{
    HP=Health;Max=MaxHealth;Name=FText::FromString(TEXT("黑暗大祭司"));return true;
}
bool ADarkHighPriestBoss::WardVitals(float& HP,float& Max) const
{
    if(Shield.Remaining<=0||IsMonsterDead()||Now()>=Shield.Until)return false;
    HP=Shield.Remaining;Max=Shield.Maximum;return true;
}
// The trace still resolves against the existing character. Intersect the incoming
// ray with the visual ellipsoid so a chest hit ripples on its near surface.
static FVector ChoirImpactDirection(const ADarkHighPriestBoss& Owner,const FDamageEvent& Event,
    AController* Shooter,AActor* Source)
{
    const FVector Center=Owner.GetActorLocation()+Choir::WardOffset;
    auto Sphere=[&](FVector P){return (P-Center)/Choir::WardAxes;};
    if(Event.IsOfType(FPointDamageEvent::ClassID))
    {
        const auto& Shot=static_cast<const FPointDamageEvent&>(Event);
        const auto& Hit=Shot.HitInfo;
        const bool HasImpact=Hit.bBlockingHit||!Hit.ImpactPoint.IsNearlyZero();
        const FVector P=HasImpact?Sphere(Hit.ImpactPoint):FVector::ZeroVector;
        FVector Back=Hit.TraceStart-Hit.TraceEnd;
        if(Back.IsNearlyZero())Back=-FVector(Shot.ShotDirection);
        if(!Back.IsNearlyZero())
        {
            const FVector V=(Back/Choir::WardAxes).GetSafeNormal();
            const double B=P.Dot(V),Disc=B*B+1.-P.SizeSquared();
            if(Disc>=0.)
            {
                const FVector Entry=P+V*(FMath::Sqrt(Disc)-B);
                return Entry.GetSafeNormal(UE_SMALL_NUMBER,V);
            }
            return V;
        }
        if(!P.IsNearlyZero())return P.GetSafeNormal();
    }
    if(Event.IsOfType(FRadialDamageEvent::ClassID))
        return Sphere(static_cast<const FRadialDamageEvent&>(Event).Origin).GetSafeNormal(UE_SMALL_NUMBER,Owner.GetActorForwardVector());
    if(IsValid(Shooter)&&IsValid(Shooter->GetPawn()))Source=Shooter->GetPawn();
    if(IsValid(Source)&&Source!=&Owner)
        return Sphere(Source->GetActorLocation()).GetSafeNormal(UE_SMALL_NUMBER,Owner.GetActorForwardVector());
    return Owner.GetActorForwardVector();
}

float ADarkHighPriestBoss::AbsorbMitigated(float Amount,const FDamageEvent& Event,
    AController* InstigatorController,AActor* SourceActor)
{
    if(!HasAuthority()||Amount<=0||Shield.Remaining<=0||Now()>=Shield.Until)return 0.f;
    const float Absorb=FMath::Min(Amount,Shield.Remaining);
    Shield.Remaining-=Absorb;Shield.Hit=Now();
    Shield.bShattered=Shield.Remaining<=0.f;
    // Retain the four material ripple slots across one net update. State replication
    // also handles a break that arrives in the same update as the last impact.
    if(Shield.Contacts.Num()>=4)Shield.Contacts.RemoveAt(0,1,EAllowShrinking::No);
    FChoirGlassHit& Pulse=Shield.Contacts.AddDefaulted_GetRef();
    Pulse.At=Shield.Hit;Pulse.Id=++GlassSequence;
    Pulse.Direction=ChoirImpactDirection(*this,Event,InstigatorController,SourceActor);
    Pulse.Strength=uint8(FMath::Clamp(FMath::RoundToInt(Absorb*100.f/FMath::Max(1.f,.12f*Shield.Maximum)),55,145));
    ForceNetUpdate();
    return Absorb;
}
void ADarkHighPriestBoss::CancelMonsterAttack()
{
    if(!HasAuthority())return;
    if(State==ENurseState::Attack)CancelAttackForLocomotion();
    ClearRite();
}
void ADarkHighPriestBoss::InterruptAttack(float Seconds)
{
    Super::InterruptAttack(Seconds);
    if(HasAuthority())ClearRite();
}
void ADarkHighPriestBoss::OnMonsterReachedHome()
{
    if(!HasAuthority()||IsMonsterDead())return;
    CancelMonsterAttack();
    Shield=FChoirWard();for(double& CD:Next)CD=0.;
    NextBasic=NextSpecial=0.;Last=EChoirMove::None;BasicCount=MeleeCount=SpecialCount=0;
    ForceNetUpdate();
}
void ADarkHighPriestBoss::ClearRite()
{
    RiteTarget.Reset();
    StopRiteSound();
    Hits.Reset();FxTime=-1.f;
    if(HasAuthority()&&Rite.Move!=EChoirMove::None){Rite.Move=EChoirMove::None;ForceNetUpdate();}
}
void ADarkHighPriestBoss::OnRep_Rite()
{
    if(Rite.Move==EChoirMove::None)
    {
        StopRiteSound();
        if(HasActorBegunPlay()&&State==ENurseState::Attack&&FxTime>=0.f&&!IsMonsterControlled())
            StartStateAnimation(IdleClip,true);
        FxTime=-1.f;return;
    }
    if(HasActorBegunPlay()&&!HasAuthority())PresentRemoteRite();
}
bool ADarkHighPriestBoss::HasMonsterCloseSight(APawn* P) const
{
    if(!MonsterTargeting::IsLivingOpponent(P))return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ChoirSight),false,this);
    return MagicOcclusion::HasExposure(GetWorld(),P,GetActorLocation()+FVector(0,0,48),Query,this);
}
void ADarkHighPriestBoss::FaceMonsterCombatTarget(APawn* P,float Dt)
{
    if(!IsValid(P)||State==ENurseState::Attack||IsMonsterControlled())return;
    const float Angle=(P->GetActorLocation()-GetActorLocation()).Rotation().Yaw;
    SetActorRotation(FRotator(0,FMath::FixedTurn(GetActorRotation().Yaw,Angle,220.f*Dt),0));
}
float ADarkHighPriestBoss::GetMonsterStopRange() const
{
    const auto* P=CombatTarget();
    if(!P)return 145.f;
    const float D=FVector::Dist2D(GetActorLocation(),P->GetActorLocation());
    // Close the distance between volleys and never hold beyond an available attack.
    if(D>Choir::ArmReach && Last!=EChoirMove::Needle && Now()>=Next[2] && Now()>=NextBasic)return 750.f;
    return 151.f;
}
EChoirMove ADarkHighPriestBoss::Pick(const APawn* P) const
{
    using namespace Choir;
    if(!IsValid(P)||IsMonsterDead()||IsMonsterBusy()||IsMonsterControlled()||!AttackCooldownReady())return M::None;
    const double Time=Now();
    const FVector Delta=P->GetActorLocation()-GetActorLocation();
    if(FMath::Abs(Delta.Z)>GetMonsterVerticalTolerance())return M::None;
    const float D=Delta.Size2D();
    if(D>1850.f)return M::None;
    auto Ready=[&](M Id){return Moves.IsValidIndex(uint8(Id))&&Moves[uint8(Id)]&&Time>=Next[uint8(Id)];};
#if WITH_EDITOR
    if(ReviewMove!=M::None)return Ready(ReviewMove)?ReviewMove:M::None;
#endif
    if(Time>=NextSpecial)
    {
        if(Ready(M::Eclipse)&&Health<=.52f*MaxHealth&&D<=SunRadius)return M::Eclipse;
        if(Ready(M::Ward)&&Health<=.78f*MaxHealth&&Shield.Remaining<=0)return M::Ward;
        if(BasicCount>=2 || (Last==M::Needle&&D>ArmReach))
        {
            for(int32 I=0;I<3;++I)
            {
                M Id=M(3+(I+SpecialCount)%3);
                if(Ready(Id)&&D<=(Id==M::Chorus?WaveRange-50:Id==M::Threads?1470.f:1670.f))return Id;
            }
        }
    }
    if(Time<NextBasic)return M::None;
    float Reach=ArmReach;
    if(auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>();Contacts&&Contacts->IsEntityRegistered(this))
        Reach=FMath::Min(ArmReach+8.f,Contacts->ComputeEnvelopeAwareHitReach(this,P,ArmReach,72.f));
    if(D<=Reach)
    {
        M First=(MeleeCount%2)?M::Sunder:M::Rake;
        if(Ready(First))return First;
        M Other=First==M::Rake?M::Sunder:M::Rake;
        if(Ready(Other))return Other;
    }
    return Ready(M::Needle)&&D>ArmReach-10?M::Needle:M::None;
}
bool ADarkHighPriestBoss::CanSingAt(const APawn* P) const
{
    return Pick(P)!=EChoirMove::None&&HasMonsterCloseSight(const_cast<APawn*>(P));
}
bool ADarkHighPriestBoss::PrepareRite(APawn* Victim)
{
    const EChoirMove Move=Pick(Victim);
    return Move!=EChoirMove::None && BeginRite(Move,Victim);
}
bool ADarkHighPriestBoss::BeginRite(EChoirMove Move,APawn* Victim)
{
    using namespace Choir;
    if(!HasAuthority()||!IsValid(Victim)||Move==M::None||IsMonsterBusy()||!Moves.IsValidIndex(uint8(Move))||!Moves[uint8(Move)])return false;
    const double Time=Now();
    const uint16 Sequence=Rite.Serial+1;
    Hits.Reset();
    RiteTarget=Victim;
    Rite=FChoirCast();Rite.Move=Move;Rite.Started=Time;Rite.Serial=Sequence;
    Rite.Origin=GetActorLocation();Rite.Yaw=GetActorRotation().Yaw;
    AttackClip=Moves[uint8(Move)];
    RecoveryTime=Melee(Move)?.43f:Basic(Move)?.60f:Move==M::Eclipse?1.6f:.86f;
    Next[uint8(Move)]=Time+Note(Move).Cooldown;
    if(Basic(Move))
    {
        NextBasic=Time+1.65; ++BasicCount;
        if(Melee(Move))++MeleeCount;
    }
    else
    {
        NextSpecial=Time+3.;BasicCount=0;
        if(Move>=M::Chorus&&Move<=M::Threads)SpecialCount=(uint8(Move)-2)%3;
    }
    Last=Move;UpdateAim(Victim,0.f,0.f);
    ForceNetUpdate();
    return true;
}
