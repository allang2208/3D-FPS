#include "DrownedNunLord.h"
#include "DrownedNunTracks.inl"
#include "DrownedNunTuning.h"
#include "../Movement/EntityBodyContact.h"
#include "FleshHandMonster.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "FPSCombatHealthComponent.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"

namespace DNCombat
{
    constexpr float Durations[]={1.60f,2.40f,4.00f,3.10f};
    constexpr float FlightRange=1240.f;
    constexpr int32 Slot(EDNAction A){return int32(A)-int32(EDNAction::Drive);}
    FVector Aim(const APawn* P)
    {
        const APawn* Body=MonsterTargeting::ContactBody(P);
        return (Body?Body:P)->GetActorLocation()+FVector(0,0,14);
    }
}
FVector ADrownedNunLord::WorldPoint(const FVector& Offset) const
{
    return FVector(Motion.Origin)+FRotator(0,Motion.Yaw,0).RotateVector(Offset);
}
bool ADrownedNunLord::Visible(APawn* Victim,const FVector& From,const FVector& To) const
{
    if(!IsValid(Victim))return false;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(NunCover),false,this);
    Q.AddIgnoredActor(Victim);
    if(const auto* Body=MonsterTargeting::ContactBody(Victim))Q.AddIgnoredActor(Body);
    Victim->ForEachAttachedActors([&Q](AActor* A){Q.AddIgnoredActor(A);return true;});
    return !RangedAttackQuery::LineTraceTest(GetWorld(),this,From,To,ECC_Visibility,Q);
}
bool ADrownedNunLord::HasMonsterCloseSight(APawn* Pawn) const
{
    return IsValid(Pawn)&&Visible(Pawn,GetActorLocation()+FVector(0,0,52),DNCombat::Aim(Pawn));
}
float ADrownedNunLord::DriveReach(APawn* Enemy) const
{
    const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    const auto* Body=MonsterTargeting::ContactBody(Enemy);
    return Contacts ? Contacts->ComputeEnvelopeAwareHitReach(this,Body?Body:Enemy,158.f,42.f) : 158.f;
}
float ADrownedNunLord::GetMonsterStopRange() const
{
    const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    const float Close=Contacts?FMath::Max(109.f,Contacts->ComputeMinCombatStopRange(this,8.f)):109.f;
    EDNAction Choice;
    if(!Target.IsValid()||!Choose(Target.Get(),Choice))return Close;
    return Choice==EDNAction::Volley?835.f:Choice==EDNAction::Votive?720.f:Choice==EDNAction::Crescent?270.f:Close;
}
bool ADrownedNunLord::Choose(APawn* Enemy,EDNAction& Out) const
{
    if(!HasAuthority()||IsMonsterBusy()||!MonsterTargeting::IsLivingOpponent(Enemy))return false;
    const FVector D=DNCombat::Aim(Enemy)-GetActorLocation();
    const double Z=FMath::Abs(D.Z);
    if(Z>GetMonsterVerticalTolerance()||!HasMonsterCloseSight(Enemy))return false;
    const double Range=D.Size2D(),Now=Clock();
    // No shared recovery gate. The actual authored follow-through already owns the cast.
    if(Range<=DriveReach(Enemy)&&Z<108.)Out=EDNAction::Drive;
    else if(Range<=382.&&Z<115.&&Now>=NextArc)Out=EDNAction::Crescent;
    else if(Range>=165.&&Range<=DNBalance::VotiveReach&&Z<124.&&Now>=NextFont)Out=EDNAction::Votive;
    else if(Range<=CastRange)Out=EDNAction::Volley;
    else return false;
    return true;
}
bool ADrownedNunLord::CanMonsterAttack(APawn* P) const
{
    EDNAction A;return Choose(P,A);
}
bool ADrownedNunLord::TryStartMonsterAttack(APawn* P)
{
    EDNAction A;
    if(!Choose(P,A))return false;
    const FVector Heading=(DNCombat::Aim(P)-GetActorLocation()).GetSafeNormal2D();
    if(!Heading.IsNearlyZero())SetActorRotation(Heading.Rotation());
    Locked=P;Target=P;
    if(A==EDNAction::Crescent)NextArc=Clock()+CrescentCooldown;
    if(A==EDNAction::Votive)NextFont=Clock()+VotiveCooldown;
    Enter(A);return true;
}
void ADrownedNunLord::FaceMonsterCombatTarget(APawn* P,float Dt)
{
    if(!HasAuthority()||!IsValid(P)||IsMonsterDead()||IsMonsterControlled()||Casting())return;
    const FVector D=P->GetActorLocation()-GetActorLocation();
    if(D.SizeSquared2D()>1.)SetActorRotation(FRotator(0,FMath::FixedTurn(GetActorRotation().Yaw,D.Rotation().Yaw,300.f*Dt),0));
}
void ADrownedNunLord::CaptureLimits()
{
    if(Motion.Action!=EDNAction::Votive&&Motion.Action!=EDNAction::Crescent)return;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(DNFront),false,this);
    TArray<APawn*> Nearby;MonsterTargeting::GatherAreaOpponents(GetWorld(),GetActorLocation(),DNBalance::VotiveTrace+160.f,Nearby);
    for(APawn* P:Nearby){Q.AddIgnoredActor(P);if(auto* Body=MonsterTargeting::ContactBody(P))Q.AddIgnoredActor(Body);}
    const bool Arc=Motion.Action==EDNAction::Crescent;
    const FVector Start=WorldPoint(FVector(0,0,Arc?108:62));
    for(int32 I=0;I<(Arc?37:1);++I)
    {
        const FVector D=FRotator(0,Motion.Yaw+(Arc?(I-18)*5:0),0).Vector();
        const float Max=Arc?490.f:DNBalance::VotiveTrace;
        FHitResult H;
        const bool Blocked=RangedAttackQuery::LineTraceSingle(GetWorld(),this,H,Start,Start+Max*D,ECC_Visibility,Q);
        float Reach=Blocked?FMath::Max(1.f,H.Distance-5.f):Max;
        if(!Arc)
        {
            // The spring courtyard has real steps, an island and a lowered pool.
            float Previous=0.f;
            for(FVector Station:DNTracks::Wells)
            {
                Station.X=DNBalance::SpringX(Station.X);
                FVector P=WorldPoint(FVector(Station.X,0,Previous));
                FHitResult FloorHit;
                if(Station.X<=Reach)
                {
                    bool Floor=GetWorld()->LineTraceSingleByObjectType(FloorHit,P+FVector(0,0,58),P-FVector(0,0,96),
                        FCollisionObjectQueryParams(ECC_WorldStatic),Q);
                    if(!Floor||FloorHit.ImpactNormal.Z<.55f||FMath::Abs(FloorHit.ImpactPoint.Z-P.Z)>55.)
                        Reach=FMath::Max(1.f,float(Station.X)-18.f);
                    else Previous=FMath::Clamp(float(FloorHit.ImpactPoint.Z-Motion.Origin.Z),-165.f,165.f);
                }
                Motion.Bed.Add(int16(FMath::RoundToInt(Previous)));
            }
        }
        Motion.Limits.Add(uint16(Reach));
    }
}
bool ADrownedNunLord::Hurt(APawn* Victim,float Damage,const FVector& Start,const FVector& Point,bool bMelee,float Push)
{
    if(!HasAuthority()||IsMonsterDead()||!MonsterTargeting::IsLivingOpponent(Victim))return false;
    FVector Dir=(Point-Start).GetSafeNormal(UE_SMALL_NUMBER,GetActorForwardVector());
    FHitResult Hit(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),Point,-Dir);
    Hit.TraceStart=Start;Hit.TraceEnd=Point;
    const auto* HP=Victim->FindComponentByClass<UFPSCombatHealthComponent>();
    const float Before=HP?HP->Health:0.f;
    // The shared player health component consumes this during the accepted damage
    // callback. Its delayed sweep, resistance and owner RPC remain the sole player push.
    TGuardValue<float> PushScope(AuthoredPush,Push);
    const float Applied=UGameplayStatics::ApplyPointDamage(Victim,Damage,Dir,Hit,GetController(),this,
        bMelee?UEnemyMeleeDamage::StaticClass():UStatusMagicDamage::StaticClass());
    const bool Landed=Applied>0.f&&(!IsValid(HP)||HP->Health<Before);
#if WITH_EDITOR
    static const bool AuditDamage=FParse::Param(FCommandLine::Get(),TEXT("NunWire"));
    if(AuditDamage&&Landed)
        UE_LOG(LogTemp,Display,TEXT("DN_TAKEN serial=%u action=%d t=%.4f accepted=%.3f push=%.1f"),Motion.Serial,
            int32(Motion.Action),Clock()-Motion.Start,IsValid(HP)?Before-HP->Health:Applied,Push);
#endif
    if(Landed&&!IsValid(HP)&&IsValid(Victim)&&!Victim->ActorHasTag(TEXT("KnockbackImmune")))
        UFleshHandPushComponent::Apply(Cast<ACharacter>(Victim),Dir,Push);
    return Landed;
}
void ADrownedNunLord::ResolveArea(float From,float To)
{
    const bool Drive=Motion.Action==EDNAction::Drive,Arc=Motion.Action==EDNAction::Crescent;
    const int32 First=Drive?34:Arc?46:114,Last=Drive?39:Arc?92:201;
    const int32 Lo=FMath::Max(First,FMath::FloorToInt(From*60.f)+1);
    const int32 Hi=FMath::Min(Last,FMath::FloorToInt(To*60.f));
    if(Lo>Hi)return;
    TArray<APawn*> Near;MonsterTargeting::GatherAreaOpponents(GetWorld(),Motion.Origin,Drive?300.f:Arc?530.f:DNBalance::VotiveTrace+160.f,Near);
    const FRotator R(0,Motion.Yaw,0);
    const uint16 Serial=Motion.Serial;
    for(auto* P:Near)
    {
        APawn* Victim=Cast<APawn>(MonsterTargeting::DamageRecipient(P));
        if(!MonsterTargeting::IsLivingOpponent(Victim)||HitSet.Contains(Victim))continue;
        const auto* Body=MonsterTargeting::ContactBody(Victim);if(!IsValid(Body))Body=Victim;
        const FVector B=Body->GetActorLocation();
        const float Radius=FMath::Clamp(Body->GetSimpleCollisionRadius(),10.f,90.f);
        const float Half=FMath::Clamp(Body->GetSimpleCollisionHalfHeight(),Radius,155.f);
        const FVector V=R.UnrotateVector(B-FVector(Motion.Origin));
        bool bIn=false;FVector LocalHit=V;
        for(int32 I=Lo;I<=Hi&&!bIn;++I)
        {
            if(Drive||Arc)
            {
                const int32 Row=Arc?I/3-14:I-32,Stride=Arc?29:3;
                auto Sample=[&](int32 J)->FVector
                {
                    const int32 Id=Row*Stride+J;
                    if(!Arc)return DNTracks::Rim[Id];
                    return FMath::Lerp(DNTracks::Arc[Id],DNTracks::Arc[Id+Stride],(I%3)/3.);
                };
                FVector A=Sample(0);
                for(int32 J=1;J<Stride;++J)
                {
                    const FVector C=Sample(J);FVector L,T;
                    const FVector Z(0,0,Half-Radius);
                    FMath::SegmentDistToSegmentSafe(A,C,V-Z,V+Z,L,T);
                    A=C;
                    if(Arc&&(L.Z<5.||L.Size2D()>384.||L.X<-1.))continue;
                    const double Width=Arc?FMath::Clamp(13.+L.Size2D()*.053,17.,34.):
                        FMath::Max(27.,double(DriveReach(Victim))-108.-Radius);
                    if(FVector::DistSquared(L,T)<=FMath::Square(Width+Radius)){bIn=true;LocalHit=L;break;}
                }
            }
            else for(int32 J=0;J<9;++J)
            {
                int32 T=I-DNTracks::Rise[J];if(T<0||T>23)continue;
                FVector S=DNTracks::Wells[J];S.X=DNBalance::SpringX(S.X);
                if(Motion.Limits.Num()&&S.X>Motion.Limits[0])continue;
                const double Growth=FMath::SmoothStep(-1.,14.,double(T));
                const double Width=DNTracks::Radius[J]*(.51+.49*Growth);
                const float Ground=Motion.Bed.IsValidIndex(J)?Motion.Bed[J]:0.f;
                if(V.Z-Half>Ground+S.Z*Growth+10.||V.Z+Half<Ground)continue;
                const double Stretch=(V.X>=DNBalance::Inlet)?DNBalance::RiseStretch:1.;
                if(FMath::Square((V.X-S.X)/(.792*Width*Stretch+Radius))+FMath::Square(V.Y/(Width+Radius))<=1.)
                {bIn=true;LocalHit=FVector(S.X,0,Ground+FMath::Min(S.Z,85.));break;}
            }
        }
        if(!bIn)continue;
        const FVector Start=WorldPoint(FVector(0,0,Drive?131:Arc?110:62));
        const FVector End=B+FVector(0.,0.,FMath::Clamp(LocalHit.Z-V.Z,-.45*Half,.45*Half));
        if(!Visible(Victim,Start,End))continue;
        if(!Drive&&!Arc&&!Visible(Victim,Start,WorldPoint(FVector(LocalHit.X,0,62))))continue;
        HitSet.Add(Victim);
        const float RawDamage=Drive?(PhysicalAttack*DriveDamageMultiplier):Arc?(MagicAttack*CrescentDamageMultiplier):(MagicAttack*VotiveDamageMultiplier);
        const bool Applied=Hurt(Victim,FMath::Max(0.f,RawDamage),Start,End,Drive,Drive?115.f:Arc?88.f:100.f);
        if(!IsValid(this)||IsMonsterDead()||Motion.Serial!=Serial)return;
        if(Applied&&!bContact){bContact=true;MulticastContact(End,true);}
    }
}
void ADrownedNunLord::Shoot(int32 I)
{
    const FVector Origin=WorldPoint(DNTracks::Launch[I]);
    FVector Aim=WorldPoint(FVector(CastRange,0,115));
    if(auto* Enemy=Locked.Get();MonsterTargeting::IsLivingOpponent(Enemy))
    {
        const FVector Goal=DNCombat::Aim(Enemy);
        if((Goal-Origin).GetSafeNormal2D().Dot(GetActorForwardVector())>.45)Aim=Goal;
    }
    FDNFlight& Flight=Flights.AddDefaulted_GetRef();
    Flight.Serial=Motion.Serial;Flight.Shot=uint8(I);Travelled[I]=0.f;
    Flight.At=Motion.Start+DNTracks::Time[I];Flight.Origin=Origin;
    Flight.Direction=(Aim-Origin).GetSafeNormal(UE_SMALL_NUMBER,GetActorForwardVector());
    Flight.EndDistance=DNCombat::FlightRange;
    FHitResult Wall;
    const FVector From=WorldPoint(FVector(0,0,154));
    FCollisionQueryParams Q(SCENE_QUERY_STAT(DNLaunch),false,this);
    if(RangedAttackQuery::TraceToPlayer(GetWorld(),this,Wall,From,Origin,7.f,Q))
    {
        Flight.Origin=From;Flight.Direction=(Origin-From).GetSafeNormal();
        Flight.EndDistance=float((Origin-From).Size());Flight.At-=.075;
    }
    else
    {
        if(Locked.IsValid())Q.AddIgnoredActor(Locked.Get());
        if(RangedAttackQuery::LineTraceSingle(GetWorld(),this,Wall,Origin,Origin+FVector(Flight.Direction)*Flight.EndDistance,ECC_Visibility,Q))
            Flight.EndDistance=FMath::Max(Wall.Distance,1.f);
    }
    ForceNetUpdate();
}
void ADrownedNunLord::StepFlights()
{
    for(int32 N=0;N<Flights.Num();++N)
    {
        auto& F=Flights[N];if(F.bStopped)continue;
        const int32 I=F.Shot;
        if(I>=int32(UE_ARRAY_COUNT(DNTracks::Speed))){F.bStopped=true;continue;}
        const float T=FMath::Max(0.f,float(Clock()-F.At));
        const float D=FMath::Min(F.EndDistance,DNTracks::Speed[I]*T);
        if(D<=Travelled[I])continue;
        const FVector Dir=F.Direction;
        const FVector Start=F.Origin+Dir*Travelled[I],End=F.Origin+Dir*D;
        FHitResult Hit;FCollisionQueryParams Q(SCENE_QUERY_STAT(DNShot),false,this);
        const bool bHit=RangedAttackQuery::TraceToPlayer(GetWorld(),this,Hit,Start,End,I==2?10.f:8.f,Q);
        Travelled[I]=D;
        if(!bHit&&D<F.EndDistance)continue;
        F.bStopped=true;F.EndDistance=bHit?float(FVector::Distance(Hit.Location,F.Origin)):D;
        ForceNetUpdate();
        if(!bHit)continue;
        APawn* Recipient=Cast<APawn>(MonsterTargeting::DamageRecipient(Hit.GetActor()));
        const FVector Source=F.Origin;
        const float LanceRaw=FMath::Max(0.f,MagicAttack*(I==2?LanceFinisherDamageMultiplier:LanceDamageMultiplier));
        const bool Flesh=Hurt(Recipient,LanceRaw,Source,Hit.ImpactPoint,false,I==2?68.f:45.f);
        if(!IsValid(this)||IsMonsterDead())return;
        MulticastContact(Hit.ImpactPoint,Flesh);
    }
    Flights.RemoveAll([](const FDNFlight& F){return F.bStopped;});
}
void ADrownedNunLord::StepAttack(float From,float To)
{
    const EDNAction A=Motion.Action;
    const uint16 Seq=Motion.Serial;
    if(A==EDNAction::Volley)
    {
        for(int32 I=0;I<3;++I)
            if(From<DNTracks::Time[I]&&To>=DNTracks::Time[I])Shoot(I);
    }
    else ResolveArea(From,To);
    if(Seq==Motion.Serial&&To>=DNCombat::Durations[DNCombat::Slot(A)])Enter(EDNAction::Idle);
}
