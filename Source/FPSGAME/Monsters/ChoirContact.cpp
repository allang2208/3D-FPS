#include "ChoirScore.h"
#include "MonsterTargeting.h"
#include "MonsterSpellAim.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/DamageType.h"
#include "Engine/World.h"
#include "../Skills/MagicOcclusion.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "ChoirTracks.inl"

FVector ADarkHighPriestBoss::Emitter(float Seconds,int32 Track) const
{
    if(Rite.Move==EChoirMove::None)return GetActorLocation();
    const float Frame=FMath::Clamp(Seconds*60.f,0.f,float(Choir::Note(Rite.Move).Frames));
    const int32 Sample=FMath::FloorToInt(Frame);
    const int32 LastSample=Choir::Note(Rite.Move).Frames;
    const float A=Frame-Sample;
    const auto Point=[&](int32 I)
    {
        auto* V=ChoirSamples::Data[ChoirSamples::First[uint8(Rite.Move)]+I].V+Track*3;
        return FVector(V[0],V[1],V[2])*.1;
    };
    const FVector Anchor=Rite.bLocked?FVector(Rite.Origin):GetActorLocation();
    const float Facing=Rite.bLocked?Rite.Yaw:float(GetActorRotation().Yaw);
    return Anchor+FRotator(0,Facing,0).RotateVector(FMath::Lerp(Point(Sample),Point(FMath::Min(LastSample,Sample+1)),double(A)));
}

FVector ADarkHighPriestBoss::FloorAt(const FVector& P) const
{
    FHitResult Hit;FCollisionQueryParams Q(SCENE_QUERY_STAT(ChoirFloor),false,this);
    if(const APawn* T=RiteTarget.Get())Q.AddIgnoredActor(T);
    const FVector From(P.X,P.Y,Rite.Origin.Z+60.);
    if(GetWorld()->LineTraceSingleByChannel(Hit,From,From-FVector(0,0,530),ECC_WorldStatic,Q)&&Hit.ImpactNormal.Z>.58)
        return Hit.ImpactPoint+FVector(0,0,4);
    return FVector(P.X,P.Y,Rite.Origin.Z-155);
}
void ADarkHighPriestBoss::UpdateAim(APawn* TargetPawn,float Time,float Dt)
{
    using namespace Choir;
    if(Rite.bLocked||Rite.Move==M::None||!IsValid(TargetPawn))return;
    const FNote& Spec=Note(Rite.Move);
    const float Delay=FMath::Max(0.f,Spec.Release/60.f-Time);
    const FVector Pivot=GetActorLocation();
    FVector Predicted=MonsterSpellAim::PredictTargetPosition(this,TargetPawn,Delay,410.f,.86f);
    if(Melee(Rite.Move))
        Predicted=MonsterSpellAim::InterceptPoint2D(this,TargetPawn,Pivot,1700.f,Delay,ArmReach+32,110.f,.76f);
    const FVector Look=Predicted-Pivot;
    if(!Look.IsNearlyZero()&&Dt>0)
    {
        const float NewYaw=FMath::FixedTurn(float(GetActorRotation().Yaw),float(Look.Rotation().Yaw),340.f*Dt);
        SetActorRotation(FRotator(0,NewYaw,0));
    }
    // Publish only the initial cue and the committed aim, never a per-frame stream.
    const bool Commit=Time>=Spec.Lock/60.f;
    if(!Commit && Time>0.f)return;
    Rite.Yaw=GetActorRotation().Yaw;Rite.Origin=Pivot;
    Rite.Aim=FloorAt(Predicted);
    if(Rite.Move==M::Needle)
    {
        Rite.BoltSource=Emitter(Spec.Release/60.f,0);
        const FVector Aim=VillageDefenseCombat::Aim(TargetPawn,Pivot)+(Predicted-TargetPawn->GetActorLocation());
        const FVector Hit=MonsterSpellAim::LaunchAim(this,TargetPawn,Rite.BoltSource,Aim,BoltSpeed,BoltRange);
        Rite.BoltEnd=FVector(Rite.BoltSource)+(Hit-Rite.BoltSource).GetSafeNormal()*BoltRange;
    }
    // Resolve the same wall-clipped segments for the server and every rendering client.
    if(Commit && (Rite.Move==M::Threads || Rite.Move==M::Eclipse))
    {
        const int32 Count=Rite.Move==M::Threads?3:16;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(ChoirBeams),false,this);
        TArray<APawn*> Opponents;
        MonsterTargeting::GatherAreaOpponents(GetWorld(),Pivot,2200,Opponents);
        for(APawn* Other:Opponents){Q.AddIgnoredActor(Other);Q.AddIgnoredActor(MonsterTargeting::ContactBody(Other));}
        TArray<FVector_NetQuantize10> Paths;
        const FVector Ground=Pivot-FVector(0,0,155);
        for(int32 I=0;I<Count;++I)
        {
            FVector End=BeamEnd(I%8,I>=8);
            FHitResult Block;const FVector Lift(0,0,93);
            if(MagicOcclusion::TraceBlocker(GetWorld(),Ground+Lift,End+Lift,Q,Block,this))
                End=Ground+(End-Ground)*FMath::Max(0.f,Block.Time-.004f);
            Paths.Add(FVector_NetQuantize10(End));
        }
        Rite.Marks=MoveTemp(Paths);
    }
    if(Commit && Rite.Move==M::Thorns)
    {
        for(int I=0;I<3;++I)Rite.Marks.Add(FVector_NetQuantize10(FloorAt(Spike(I))));
    }
    Rite.bLocked=Commit;
    if(Commit)ForceNetUpdate();
}

FVector ADarkHighPriestBoss::Spike(int32 Index) const
{
    if(Rite.Marks.IsValidIndex(Index))return Rite.Marks[Index];
    return FVector(Rite.Aim)+Choir::Dir(Rite.Yaw+90.f)*(Index==0?0.:Index==1?-174.:174.);
}
FVector ADarkHighPriestBoss::BeamEnd(int32 Index,bool Second) const
{
    const int32 PathIndex=Index+(Second?8:0);
    if(Rite.Marks.IsValidIndex(PathIndex))return Rite.Marks[PathIndex];
    const bool Sun=Rite.Move==EChoirMove::Eclipse;
    return FVector(Rite.Origin)-FVector(0,0,155)+Choir::Dir(Rite.Yaw+(Sun?Index*45.f+(Second?22.5f:0.f):(Index-1)*22.f))*(Sun?Choir::SunRadius:1610.f);
}

void ADarkHighPriestBoss::ProcessAttackContact(float Prev,float Time)
{
    using namespace Choir;
    if(!HasAuthority()||Rite.Move==M::None||State!=ENurseState::Attack)return;
    const M Move=Rite.Move;
    const FNote& S=Note(Move);
    const float Release=S.Release/60.f;
    APawn* Victim=RiteTarget.Get();
    if(!Rite.bLocked)
    {
        if(!MonsterTargeting::IsLivingOpponent(Victim)){CancelMonsterAttack();return;}
        UpdateAim(Victim,Time,Time-Prev);
    }
    const auto Cross=[&](float T){return Prev<T&&Time>=T;};
    if(Move==M::Ward)
    {
        if(Cross(Release)&&!HasActiveWard()&&Now()>=Next[uint8(Move)])
        {
            Shield.Maximum=Shield.Remaining=FMath::RoundToFloat(.16f*MaxHealth);
            Shield.RaisedAt=Now();Shield.Hit=-100.;Shield.bShattered=false;
            Shield.Contacts.Reset();ForceNetUpdate();
        }
        return;
    }
    if(!Rite.bLocked||Time<(Melee(Move)?Release-.001f:Release))return;

    const FVector Origin=Rite.Origin;
    const float MoveDamage=FMath::Max(0.f,(Melee(Move)?AttackDamage:MagicAttack)*S.DamageMultiplier);
    const auto Grant=[&](APawn* P,float Amount,int32 Event,bool Physical=false)
    {
        if(State!=ENurseState::Attack||Rite.Move!=Move||!MonsterTargeting::IsLivingOpponent(P))return;
        uint16& Mask=Hits.FindOrAdd(P);
        const uint16 Bit=uint16(1u<<Event);
        if(Mask&Bit)return;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ChoirDamage),false,this);
        if(!MagicOcclusion::HasExposure(GetWorld(),P,Origin,Query,this))return;
        Mask|=Bit;
        UGameplayStatics::ApplyDamage(P,Amount,GetController(),this,Physical?UEnemyMeleeDamage::StaticClass():UStatusMagicDamage::StaticClass());
    };
    if(Move==M::Needle)
    {
        if(Rite.Stopped>=0.f||Prev>=Release+BoltRange/BoltSpeed)return;
        auto Position=[&](float T){return FMath::Lerp(FVector(Rite.BoltSource),FVector(Rite.BoltEnd),double(FMath::Clamp((T-Release)*BoltSpeed/BoltRange,0.f,1.f)));};
        const FVector A=Position(Prev),B=Position(Time);
        FCollisionQueryParams Q(SCENE_QUERY_STAT(ChoirNeedle),false,this);
        FHitResult Hit;
        bool Found=RangedAttackQuery::TraceToPlayer(GetWorld(),this,Hit,A,B,13.f,Q);
        // PlayerAlly actors (notably the freed priestess) may ignore Visibility and
        // have no player controller. Keep the first contact, including intervening stone.
        TArray<FHitResult> Others;
        GetWorld()->SweepMultiByObjectType(Others,A,B,FQuat::Identity,FCollisionObjectQueryParams(ECC_Pawn),
            FCollisionShape::MakeSphere(13.f),Q);
        for(const FHitResult& Candidate:Others)
        {
            APawn* Other=Cast<APawn>(MonsterTargeting::DamageRecipient(Candidate.GetActor()));
            if(!MonsterTargeting::IsLivingOpponent(Other))continue;
            if(!Found || Candidate.Time<Hit.Time){Hit=Candidate;Found=true;}
        }
        if(Found)
        {
            Rite.Stopped=Release+float(FVector::Distance(Hit.Location,Rite.BoltSource))/BoltSpeed;
            Rite.BoltEnd=Hit.Location;ForceNetUpdate();
            Grant(Cast<APawn>(MonsterTargeting::DamageRecipient(Hit.GetActor())),MoveDamage,0);
        }
        return;
    }
    const bool MeleeAttack=Melee(Move);
    const bool Sun=Move==M::Eclipse;
    const float WaveStart=Sun?LastWave:Release;
    const bool Wave=(Sun||Move==M::Chorus)&&Time>=WaveStart&&Prev<WaveStart+WaveRange/WaveSpeed;
    if(MeleeAttack&&Prev>(Move==M::Rake?50.f:72.f)/60.f)return;
    if(!MeleeAttack&&!Wave&&!Cross(Release)&&!(Sun&&Cross(Volley2))&&
       !(Move==M::Thorns&&(Cross(104.f/60.f)||Cross(126.f/60.f))))return;
    TArray<APawn*> Opponents;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,MeleeAttack?365.f:2180.f,Opponents);
    for(APawn* P:Opponents)
    {
        if(State!=ENurseState::Attack||Rite.Move!=Move)return;
        if(!MonsterTargeting::IsLivingOpponent(P))continue;
        const APawn* Body=MonsterTargeting::ContactBody(P);
        if(!Body)continue;
        float Rad=0,Half=0;Body->GetSimpleCollisionCylinder(Rad,Half);
        const FVector X=Body->GetActorLocation();
        if(FMath::Abs(X.Z-Origin.Z)>Half+143.f)continue;
        if(MeleeAttack)
        {
            const float Until=FMath::Min(Time,(Move==M::Rake?50.f:72.f)/60.f);
            const int32 Hand=Move==M::Rake?1:0;
            const FVector Axis(0,0,FMath::Max(0.f,Half-Rad));
            // Sample the travelled arc rather than a single point, including skipped contact frames.
            float Start=FMath::Max(Prev,Release);
            for(int32 K=0;Start<=Until && K<18;++K)
            {
                const float End=FMath::Min(Start+1.f/60.f,Until);
                FVector HandPoint,BodyPoint;
                FMath::SegmentDistToSegmentSafe(Emitter(Start,Hand),Emitter(End,Hand),X-Axis,X+Axis,HandPoint,BodyPoint);
                const float Width=Hand==1?49.f:53.f;
                if(FVector::DistSquared(HandPoint,BodyPoint)<=FMath::Square(Rad+Width))
                {
                    Grant(P,MoveDamage,0,true);break;
                }
                if(End>=Until)break;
                Start=End;
            }
            continue;
        }
        if(Move==M::Thorns)
        {
            for(int32 K=0;K<3;++K)
            {
                if(!Cross((82.f+22.f*K)/60.f))continue;
                const FVector Mark=Spike(K);
                if(FVector::DistSquared2D(X,Mark)<=FMath::Square(ThornRadius+Rad*.45f)&&FMath::Abs(X.Z-Mark.Z)<=Half+195.f)
                    Grant(P,MoveDamage,K);
            }
            continue;
        }
        if((Sun||Move==M::Threads)&&(Cross(Release)||(Sun&&Cross(Volley2))))
        {
            for(int32 Pass=0;Pass<(Sun?2:1);++Pass)
            {
                if(!Cross(Pass?Volley2:Release))continue;
                for(int32 K=0;K<(Sun?8:3);++K)
                {
                    FVector End=BeamEnd(K,Pass!=0);End.Z=X.Z;
                    if(FMath::PointDistToSegment(X,FVector(Origin.X,Origin.Y,X.Z),End)<=(Sun?RayWidth:ThreadWidth)+Rad*.4f)
                    {
                        Grant(P,MoveDamage,Pass);break;
                    }
                }
            }
        }
        if(Wave)
        {
            const float D=FVector::Dist2D(X,Origin);
            const float From=FMath::Max(0.f,Prev-WaveStart)*WaveSpeed;
            const float To=FMath::Min(WaveRange,(Time-WaveStart)*WaveSpeed);
            const float Foot=X.Z-Half-(Origin.Z-160.f);
            if(D>=From-26&&D<=To+26&&Foot<65.f&&Foot>-98.f)Grant(P,MoveDamage,2);
        }
    }
}
