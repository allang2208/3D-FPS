#include "PriestessGuardLord.h"
#include "PriestessGuardTuning.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

namespace PriestessShotTracks
{
    using M = EPriestessMotion;
    struct FKey { uint16 Frame; int16 Values[6]; int16 Rotation[36]; };
    struct FSpan { const FKey* Keys; int32 Count; };
}
#include "PriestessGuardShotTracks.inl"

namespace PriestessShotTracks
{
    const FSpan& Span(M State)
    {
        if (State==M::StepBack) State=M::Walk;
        return Spans[int32(State)];
    }

    float Duration(M State)
    {
        if (State==M::Dead) return 144.f/60.f;
        const FSpan& S=Span(State);
        return S.Keys[S.Count-1].Frame/60.f;
    }

    float Limit(M State,float Seconds)
    {
        const float Length=Duration(State);
        if (State<=M::Run || State==M::Stun)
            return FMath::Fmod(FMath::Max(0.f,Seconds),Length);
        return FMath::Clamp(Seconds,0.f,Length);
    }

    M Link(M From,M To)
    {
        if (From==M::Walk && To==M::Idle) return M::WalkToIdle;
        if (From==M::Idle && To==M::Walk) return M::IdleToWalk;
        if (From==M::Walk && To==M::Run) return M::WalkToRun;
        if (From==M::Run && To==M::Walk) return M::RunToWalk;
        return To;
    }

    void Sample(M State,float Seconds,FPriestessShotPose& Pose,FQuat (&Chain)[9])
    {
        const FSpan& S=Span(State);
        const float Frame=Seconds*60.f;
        int32 Lo=0,Hi=S.Count-1;
        while (Hi>Lo+1)
        {
            const int32 Mid=(Lo+Hi)/2;
            if (Frame<S.Keys[Mid].Frame) Hi=Mid; else Lo=Mid;
        }
        const auto& A=S.Keys[Lo];
        const auto& B=S.Keys[Hi];
        const float T=FMath::Clamp((Frame-A.Frame)/float(B.Frame-A.Frame),0.f,1.f);
        for (int32 I=0; I<2; ++I)
        {
            const auto At=[&](int32 J){return FMath::Lerp(float(A.Values[J]),float(B.Values[J]),T)*.1f;};
            Pose.Point[3+I]=FVector(At(3*I),At(3*I+1),At(3*I+2));
        }
        const auto Read=[](const int16* Q)
        {
            return FQuat(Q[0]/32767.,Q[1]/32767.,Q[2]/32767.,Q[3]/32767.).GetNormalized();
        };
        for (int32 I=0; I<9; ++I)
            Chain[I]=FQuat::FastLerp(Read(A.Rotation+4*I),Read(B.Rotation+4*I),T).GetNormalized();
    }
}

void APriestessGuardLord::UpdatePlayback(float Dt)
{
    using namespace PriestessShotTracks;
    UpdateTravelGait(Dt);
    auto& P=MotionClock;
    const bool Restart=Action.Serial!=P.Serial;
    M Next=Action.Motion;
    float T=Next==M::Idle ? 0.f : ActionTime();
    float Rate=1.f;
    if (Next==M::Idle)
    {
        // Velocity scales a stride, but never selects one. A residual launch or
        // correction on a proxy cannot start a new run after a strike.
        const float Speed=GetVelocity().Size2D();
        const M Desired=Action.Gait;
        const bool Bridge=P.Active>=M::IdleToWalk && P.Active<=M::RunToWalk;
        if (Restart) Next=Desired;
        else if (Desired!=P.Gait) Next=Link(P.Active,Desired);
        else if (Bridge && P.Time+Dt*P.Rate<Duration(P.Active)) Next=P.Active;
        else Next=Desired;
        P.Gait=Desired;
        // The R9 start and brake clips have their own weight transfer at 60 Hz.
        // Only adjust cyclic strides to match measured speed.
        if (Next==M::Walk) Rate=FMath::Clamp(Speed/PriestessGuardTuning::WalkReference,.60f,PriestessGuardTuning::MovementScale);
        if (Next==M::Run) Rate=FMath::Clamp(Speed/PriestessGuardTuning::RunReference,.58f,PriestessGuardTuning::MovementScale);
        if (!Restart && Next==P.Active && (Next==M::Walk || Next==M::Run))
            Rate=FMath::FInterpTo(P.Rate,Rate,Dt,12.f);
        T=Next==P.Active && !Restart ? P.Time+Dt*Rate : 0.f;
    }
    else if (Next==M::StepBack)
    {
        Next=M::Walk;
        Rate=-PriestessGuardTuning::BackSpeed/PriestessGuardTuning::WalkReference;
        T=Duration(Next)-FMath::Fmod(-T*Rate,Duration(Next));
    }
    else if (Next==M::Stun)
    {
        const M Intro=Action.bReactionBridge?M::HitToStun:M::StunIn;
        if (T<Duration(Intro)) Next=Intro;
        else T-=Duration(Intro);
    }
    else if (Next==M::Knockdown && Action.bReactionBridge && T<Duration(M::StunToDown))
        Next=M::StunToDown;

    if (Action.Motion!=M::Idle) P.Gait=M::Idle;
    if (Next!=P.Active || Restart)
    {
        ++P.Revision;
        P.Serial=Action.Serial;
        P.bSnapshot=P.Alpha<.999f;
        if (P.bSnapshot)
        {
            InterruptedShape=CurrentShape;
            for (int32 I=0; I<9; ++I) InterruptedSpine[I]=Spine[I];
        }
        P.From=P.Active;
        P.FromStepCm=P.StepCm;
        P.FromRate=P.Rate;
        P.FromTime=P.Time;
        P.BlendTime=0.f;
        const bool Strike=Next>=M::Thrust && Next<=M::Whirlwind;
        const bool Recover=P.From>=M::Thrust && P.From<=M::Whirlwind;
        P.BlendLength=Strike ? (Next==M::ChargeThrust && P.From==M::Run?.10f:.135f)
            : Next==M::Hit || Next==M::Knockdown || Next==M::Dead ? .10f
            : Recover ? .18f : .15f;
        if (Strike && T>.16f) P.BlendLength=.045f;
        if (Next==M::Dead)
        {
            // Snapshot the actual handoff, including an interrupted strike.
            // A late observer should see the corpse and the prop at the same age.
            const bool Down=P.From==M::Knockdown || P.From==M::GetUp;
            P.BlendLength=Down?.14f:(T>.18f?0.f:.115f);
            P.bSnapshot=P.BlendLength>0.f;
        }
        P.Active=Next;
    }
    P.StepCm=Action.StepCm;
    P.Time=Limit(P.Active,T);
    P.Rate=Rate;
    P.BlendTime+=Dt;
    P.Alpha=P.BlendLength>0 ? FMath::SmoothStep(0.f,P.BlendLength,P.BlendTime):1.f;
    if (P.Active==M::Dead)
    {
        if (GetNetMode()!=NM_DedicatedServer && GetMesh()->GetSkeletalMeshAsset())
        {
            GetMesh()->bEnableUpdateRateOptimizations=P.Time>=144.f/60.f;
            if (Clip(M::Dead)!=Clip(M::Knockdown)) UpdateDeathProp();
        }
        if (GuardAudio) PresentGuardAudio();
        return; // All authority query bodies have been retired.
    }
    if (GuardAudio) PresentGuardAudio();
    Sample(P.Active,P.Time,CurrentShape,Spine);
    const auto CorrectShins=[](FPriestessShotPose& Shape,M State,float Seconds,uint8 Distance)
    {
        if (Distance)
            Shape.Point[4]+=.35*(PriestessGuardTuning::FootOffset(State,Seconds,Distance,false)+
                                 PriestessGuardTuning::FootOffset(State,Seconds,Distance,true));
    };
    CorrectShins(CurrentShape,P.Active,P.Time,P.StepCm);
    if (P.Alpha<1.f)
    {
        FPriestessShotPose Source;
        FQuat Old[9];
        if (P.bSnapshot)
        {
            Source=InterruptedShape;
            for (int32 I=0; I<9; ++I) Old[I]=InterruptedSpine[I];
        }
        else
        {
            P.FromTime=Limit(P.From,P.FromTime+Dt*P.FromRate);
            Sample(P.From,P.FromTime,Source,Old);
            CorrectShins(Source,P.From,P.FromTime,P.FromStepCm);
        }
        for (int32 I=3; I<5; ++I)
            CurrentShape.Point[I]=FMath::Lerp(Source.Point[I],CurrentShape.Point[I],P.Alpha);
        for (int32 I=0; I<9; ++I)
            Spine[I]=FQuat::FastLerp(Old[I],Spine[I],P.Alpha).GetNormalized();
    }
    // Match FTransform::Blend in local space before walking the chain. This
    // also works on a dedicated server with neither a rendered mesh nor cloth.
    FVector Pivot=CurrentShape.Point[3];
    FQuat Orientation=Spine[0];
    for (int32 I=1; I<9; ++I)
    {
        Pivot+=Orientation.RotateVector(Links[I-1]);
        Orientation=Orientation*Spine[I];
        if (I==5) CurrentShape.Point[2]=Pivot;
    }
    for (int32 I=0; I<2; ++I) CurrentShape.Point[I]=Pivot+Orientation.RotateVector(HeadOffsets[I]);
    // For a nearby viewer, don't drop samples during a quick strike or handoff.
    // Dedicated servers use the same small trajectory table without loading the body.
    if (GetNetMode()!=NM_DedicatedServer && GetMesh()->GetSkeletalMeshAsset())
    {
        const bool Fighting=Action.Motion!=M::Idle || P.Active!=M::Idle || P.Alpha<1.f;
        bool Near=false;
        if (Fighting)
        {
            for (auto It=GetWorld()->GetPlayerControllerIterator(); It; ++It)
            {
                const auto* PC=It->Get();
                if (!PC || !PC->IsLocalController()) continue;
                const AActor* View=PC->GetViewTarget();
                if (View && FVector::DistSquared(View->GetActorLocation(),GetActorLocation())<FMath::Square(1800.f))
                { Near=true; break; }
            }
        }
        GetMesh()->bEnableUpdateRateOptimizations=!Near;
    }
}

namespace PriestessShotTracks
{
    // These proxies block weapon traces only. Neither navigation nor player separation uses them.
    struct FZone
    {
        int32 Start,End;
        float Radius,HalfHeight;
    };
    constexpr FZone Zones[]={{0,1,11.f,15.5f},{3,2,21.f,43.f},{4,3,22.f,50.f}};
    void Segment(const FPriestessShotPose& Pose,const FZone& Zone,FVector& A,FVector& B)
    {
        const FVector P=Pose.Point[Zone.Start],Q=Pose.Point[Zone.End];
        const FVector Axis=(Q-P).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector)*(Zone.HalfHeight-Zone.Radius);
        A=(P+Q)*.5-Axis;
        B=(P+Q)*.5+Axis;
    }
}

void APriestessGuardLord::InitShotVolumes()
{
    HelmetQuery=CreateDefaultSubobject<UCapsuleComponent>(TEXT("PG_Helmet"));
    CuirassQuery=CreateDefaultSubobject<UCapsuleComponent>(TEXT("PG_Cuirass"));
    LowerQuery=CreateDefaultSubobject<UCapsuleComponent>(TEXT("PG_LowerArmor"));
    int32 Index=0;
    for (UCapsuleComponent* Part:{HelmetQuery.Get(),CuirassQuery.Get(),LowerQuery.Get()})
    {
        const auto& Zone=PriestessShotTracks::Zones[Index++];
        Part->SetupAttachment(GetMesh());
        Part->InitCapsuleSize(Zone.Radius,Zone.HalfHeight);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->CanCharacterStepUpOn=ECB_No;
        Part->SetCollisionObjectType(ECC_PhysicsBody);
        Part->SetCollisionResponseToAllChannels(ECR_Ignore);
        Part->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
        Part->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    }
}

void APriestessGuardLord::UpdateShotVolumes()
{
    using namespace PriestessShotTracks;
    if (IsMonsterDead()) return;
    int32 Index=0;
    for (UCapsuleComponent* Part:{HelmetQuery.Get(),CuirassQuery.Get(),LowerQuery.Get()})
    {
        FVector A,B;
        Segment(CurrentShape,Zones[Index++],A,B);
        Part->SetRelativeLocationAndRotation((A+B)*.5, FQuat::FindBetweenNormals(FVector::UpVector,(B-A).GetSafeNormal()));
    }
    if (!HasAuthority() || GetNetMode()==NM_Standalone) return;
    const double Now=Clock();
    if (!ShotHistory.IsEmpty() && Now-ShotHistory.Last().At<1./45.) return;
    if (ShotHistory.Num()>=48) ShotHistory.RemoveAt(0,1,EAllowShrinking::No);
    auto& Snapshot=ShotHistory.AddDefaulted_GetRef();
    Snapshot.At=Now;
    const FTransform& ToWorld=GetMesh()->GetComponentTransform();
    for (int32 I=0; I<5; ++I) Snapshot.Point[I]=ToWorld.TransformPosition(CurrentShape.Point[I]);
}

bool APriestessGuardLord::IsHelmetHit(const FHitResult& Hit) const
{
    // A raw bone name or a high point on the locomotion capsule is never proof of a headshot.
    return Hit.bBlockingHit && Hit.GetActor()==this && Hit.GetComponent()==HelmetQuery.Get();
}

bool APriestessGuardLord::ResolveGunHit(FHitResult& Hit,double At) const
{
    using namespace PriestessShotTracks;
    if (!HasAuthority() || IsMonsterDead() || Hit.GetActor()!=this || !Hit.bBlockingHit ||
        Hit.ImpactPoint.ContainsNaN() || Hit.TraceStart.ContainsNaN() || !FMath::IsFinite(At)) return false;
    Hit.BoneName=NAME_None;
    Hit.Component=nullptr;
    const double Now=Clock();
    if (At<=0.) At=Now;
    if (At<Now-.90 || At>Now+.10) return false;
    FPriestessShotPose Pose;
    if (ShotHistory.IsEmpty() || At>=ShotHistory.Last().At)
    {
        const FTransform& T=GetMesh()->GetComponentTransform();
        for (int32 J=0; J<5; ++J) Pose.Point[J]=T.TransformPosition(CurrentShape.Point[J]);
    }
    else
    {
        if (At<ShotHistory[0].At-.04) return false;
        int32 Upper=0;
        while (Upper+1<ShotHistory.Num() && ShotHistory[Upper].At<At) ++Upper;
        const auto& A=ShotHistory[FMath::Max(0,Upper-1)];
        const auto& B=ShotHistory[Upper];
        const double Frac=B.At>A.At ? FMath::Clamp((At-A.At)/(B.At-A.At),0.,1.) : 1.;
        for (int32 J=0; J<5; ++J) Pose.Point[J]=FMath::Lerp(A.Point[J],B.Point[J],Frac);
    }

    // The common gun path has already checked trajectory, cover and payment. Classify
    // the first surface of that ray. Report.BoneName and Report.HitComponent are not used.
    const FVector Ray=Hit.ImpactPoint-Hit.TraceStart;
    const double Length=Ray.Size();
    if (Length<1.) return false;
    const FVector Dir=Ray/Length;
    const FVector End=Hit.ImpactPoint+Dir*12.;
    double First=DBL_MAX;
    int32 ZoneHit=INDEX_NONE;
    for (int32 I=0; I<UE_ARRAY_COUNT(Zones); ++I)
    {
        FVector A,B,OnRay,OnAxis;
        Segment(Pose,Zones[I],A,B);
        FMath::SegmentDistToSegmentSafe(Hit.TraceStart,End,A,B,OnRay,OnAxis);
        const double Radius=Zones[I].Radius + (I==0 ? 1.25 : 2.);
        if (FVector::DistSquared(OnRay,OnAxis)>Radius*Radius) continue;
        double Hi=(OnRay-Hit.TraceStart)|Dir;
        double Lo=FMath::Max(0.,Hi-2.*Zones[I].HalfHeight-5.);
        for (int32 Pass=0; Pass<11; ++Pass)
        {
            const double Mid=(Lo+Hi)*.5;
            if (FMath::PointDistToSegmentSquared(Hit.TraceStart+Dir*Mid,A,B)<=Radius*Radius) Hi=Mid;
            else Lo=Mid;
        }
        if (Hi<First) { First=Hi; ZoneHit=I; }
    }
    if (ZoneHit==INDEX_NONE || FMath::Abs(Length-First)>32.) return false;
    const bool Head=ZoneHit==0 && FMath::Abs(Length-First)<=12.;
    Hit.Component=Head ? HelmetQuery.Get() : ZoneHit==2 ? LowerQuery.Get() : CuirassQuery.Get();
    Hit.BoneName=Head ? TEXT("head") : ZoneHit==2 ? TEXT("pelvis") : TEXT("spine_03");
    return true;
}
