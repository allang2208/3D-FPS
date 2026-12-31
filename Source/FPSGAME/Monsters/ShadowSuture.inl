// Included after ShadowSundial.inl. One server clock, one target and a terminal
// stitch phase: no overlap events, delayed timers or cosmetic damage callbacks.
namespace ShadowSutureRuntime
{
using ShadowDial::Stitch;
inline uint8 Phase(Stitch Value){return static_cast<uint8>(Value);}
inline FVector Sole(const APawn* Pawn)
{
    return Pawn->GetActorLocation()-FVector::UpVector*Pawn->GetSimpleCollisionHalfHeight();
}
inline bool Alive(const APawn* Pawn)
{
    return IsValid(Pawn)&&Pawn->IsPlayerControlled()&&MonsterTargeting::IsLivingOpponent(Pawn)
        &&MonsterTargeting::ContactBody(Pawn)==Pawn;
}
inline bool Clear(const AShadowWidowLord* Caster,const APawn* Pawn,const FVector& From)
{
    FCollisionQueryParams Params(SCENE_QUERY_STAT(SutureThread),true,Caster);
    Params.AddIgnoredActor(Pawn);
    FHitResult Block;
    return !MagicOcclusion::TraceBlocker(Caster->GetWorld(),From,Pawn->GetActorLocation(),Params,Block,Caster);
}
}

bool AShadowWidowLord::CanSuture(const APawn* Candidate) const
{
    if(bPlayerAlly||!SutureClip||!HasAuthority()||!ShadowSutureRuntime::Alive(Candidate)
       ||ShadowSundialRuntime::Now(GetWorld())<SutureReady)return false;
    const FVector Offset=Candidate->GetActorLocation()-GetActorLocation();
    const double Range=Offset.Size2D();
    return Range>=(bPreferNeedle?225.:600.)&&Range<=1500.&&FMath::Abs(Offset.Z)<155.;
}

APawn* AShadowWidowLord::PrepareSpell(APawn* Preferred)
{
    if(!HasAuthority()||!IsValid(Preferred)||State==ENurseState::Dead||bPacifiedPeaceful||bSacredFadingOut)return nullptr;
    if(bPlayerAlly&&!IsValidSpellVictim(Preferred))return nullptr;
    const uint16 LastSerial=Dial.Serial;
    Dial=FShadowSundialCue{};
    Dial.Serial=LastSerial;
    if(bPlayerAlly)
    {
        // Ally Priestess alternates Sacred Sundial Sweeps (high boss disruption) and Sacred Cinder Orbs,
        // while pulsing a gentle Sanctuary Calm aura (+8 SAN) for nearby players every 14 seconds!
        TryPulseSanctuaryCalmAuthority();
        if(!bWeaveInBasic && ShadowSundialRuntime::Now(GetWorld())>=SundialReady && PrepareSundial(Preferred))
        {
            AttackClip=SundialClip;
            SundialReady=Dial.Started+4.40;
            bWeaveInBasic=true;
            RecoveryTime=FMath::Max(.55f,3.60f-AttackClip->GetPlayLength());
            return Preferred;
        }
        if(PrepareCinder(Preferred))
        {
            bWeaveInBasic=false;
            return Preferred;
        }
        if(ShadowSundialRuntime::Now(GetWorld())>=SundialReady && PrepareSundial(Preferred))
        {
            AttackClip=SundialClip;
            SundialReady=Dial.Started+4.40;
            bWeaveInBasic=true;
            RecoveryTime=FMath::Max(.55f,3.60f-AttackClip->GetPlayLength());
            return Preferred;
        }
        return nullptr;
    }
    if(PrepareVeil(Preferred)){bWeaveInBasic=true;return Preferred;}
    if(bWeaveInBasic&&PrepareCinder(Preferred))return Preferred;
    APawn* Chosen=nullptr;
    if(CanSuture(Preferred))
    {
        // Preserve the AI's focus unless an eligible different player can take
        // the next mark. Never switch targets after the first cue is sent.
        Chosen=Preferred;
        if(PreviousCaptive.Get()==Preferred)
        {
            double Best=0.;
            for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
            {
                const auto* PC=It->Get();
                APawn* Other=PC?PC->GetPawn():nullptr;
                if(Other==Preferred||!CanSuture(Other))continue;
                const double Range=FVector::Dist2D(Other->GetActorLocation(),GetActorLocation());
                if(Range>Best&&ShadowSutureRuntime::Clear(this,Other,GetActorLocation()+FVector(0,0,40)))
                {
                    Best=Range;Chosen=Other;
                }
            }
        }
    }
    if(!Chosen)
    {
        if(ShadowSundialRuntime::Now(GetWorld())<SundialReady||!PrepareSundial(Preferred))
            return PrepareCinder(Preferred)?Preferred:nullptr;
        AttackClip=SundialClip;
        SundialReady=Dial.Started+4.15;
        bWeaveInBasic=true;
        RecoveryTime=FMath::Max(.6f,4.15f-AttackClip->GetPlayLength());
        bPreferNeedle=true;
        return Preferred;
    }
    bWeaveInBasic=true;
    AttackClip=SutureClip;
    RecoveryTime=1.50f;
    Dial.Started=ShadowSundialRuntime::Now(GetWorld());
    Dial.bSuture=true;
    Dial.Origin=ShadowSutureRuntime::Sole(this);
    Dial.Mark=ShadowSutureRuntime::Sole(Chosen);
    Dial.CutFoot=Dial.Mark;
    Dial.Captive=Chosen;
    ++Dial.Serial;
    PreviousCaptive=Chosen;
    bPreferNeedle=false;
    SutureReady=Dial.Started+9.;
    Swept.Reset();LastContacts.Reset();
    ForceNetUpdate();
    return Chosen;
}

double AShadowWidowLord::RitualAge() const
{
    const double Age=ShadowSundialRuntime::Now(GetWorld())-Dial.Started;
    if(HasAuthority()||!Dial.bSuture||StitchViewSerial!=Dial.Serial||StitchViewEpoch<0.)return Age;
    return FMath::Max(Age,double(GetWorld()->GetTimeSeconds())-StitchViewEpoch);
}

void AShadowWidowLord::OnRep_Dial()
{
    NextEffectTime=0.;
    // A freshly connected client can have a stale GameState time delta. A
    // received lock/pin cannot be in its future. Keep this floor moving until
    // the normal server clock catches up. No change to authority or hit windows.
    const bool bStitch=Dial.bSuture&&Dial.Started>=0.;
    if(!bStitch||StitchViewSerial!=Dial.Serial)StitchViewEpoch=-1.;
    if(bStitch)
    {
        StitchViewSerial=Dial.Serial;
        const double Floor=FMath::Max(double(Dial.PhaseAt),Dial.bLocked?ShadowDial::StitchLock:0.);
        const double Epoch=FMath::Max(0.,double(GetWorld()->GetTimeSeconds())-Floor);
        if(StitchViewEpoch<0.||Epoch<StitchViewEpoch)StitchViewEpoch=Epoch;
    }
    // Keep the shootable socket current even on the first frame back in view.
    if(!HasAuthority()&&GetMesh())
        GetMesh()->VisibilityBasedAnimTickOption=bStitch
            ?EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
            :EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    if(Dial.Started<0.){HideSundial();UpdateKnot();UpdateCharge();StopRitualSound();return;}
    UAnimSequence* Desired=Dial.bCinder?CinderClip.Get():(Dial.bVeil?VeilClip.Get():(Dial.bSuture?SutureClip.Get():SundialClip.Get()));
    if(!Desired)return;
    const bool Changed=Desired!=AttackClip;
    AttackClip=Desired;
    // State and the cast record can arrive in either order. A phase delta
    // must never replay a gesture which is already in progress.
    if(State==ENurseState::Attack&&Changed&&!(Knockdown&&Knockdown->IsControlling()))
    {
        StartStateAnimation(Desired,false);
        SetAttackAnimationTime(FMath::Clamp(float(RitualAge()),0.f,Desired->GetPlayLength()));
    }
    UpdateKnot();
}

FVector AShadowWidowLord::KnotWorld() const
{
    return GetMesh()->GetSocketLocation(TEXT("SW_Plumb"))+GetActorForwardVector()*6.8-FVector::UpVector*3.5;
}

void AShadowWidowLord::UpdateKnot()
{
    if(!ThreadKnot)return;
    const bool Active=State==ENurseState::Attack&&Dial.bSuture&&Dial.Started>=0.
        &&Dial.StitchPhase==ShadowSutureRuntime::Phase(ShadowDial::Stitch::Caught)
        &&!(Knockdown&&Knockdown->IsControlling());
    if(Active)ThreadKnot->SetWorldLocation(KnotWorld());
    const ECollisionEnabled::Type Mode=Active?ECollisionEnabled::QueryOnly:ECollisionEnabled::NoCollision;
    if(ThreadKnot->GetCollisionEnabled()!=Mode)ThreadKnot->SetCollisionEnabled(Mode);
}

void AShadowWidowLord::SetStitchPhase(uint8 Phase,float Seconds)
{
    Dial.StitchPhase=Phase;
    Dial.PhaseAt=Seconds;
    if(IsValid(Dial.Captive))Dial.CutFoot=ShadowSutureRuntime::Sole(Dial.Captive);
    NextEffectTime=0.;
    UpdateKnot();
    ForceNetUpdate();
}

float AShadowWidowLord::TakeDamage(float Damage,const FDamageEvent& Event,AController* InstigatorController,AActor* Causer)
{
    if (bPacifiedPeaceful || bSacredFadingOut) return 0.f;
    if (bPlayerAlly)
    {
        // Strict zero friendly-fire immunity against players, player controllers, and fellow allies!
        if ((InstigatorController && InstigatorController->IsPlayerController())
            || RangedAttackQuery::IsFriendlyUnit(this, Causer)
            || (InstigatorController && RangedAttackQuery::IsFriendlyUnit(this, InstigatorController->GetPawn())))
        {
            return 0.f;
        }
        // Sacred sanctuary ward softens incoming boss hits so Priestess reliably holds pressure through the duel.
        Damage *= 0.45f;
    }
    using namespace ShadowSutureRuntime;
    if(HasAuthority()&&Damage>0.f&&Event.IsOfType(FPointDamageEvent::ClassID))
    {
        const auto& Impact=static_cast<const FPointDamageEvent&>(Event).HitInfo;
        if(ThreadKnot&&Impact.GetComponent()==ThreadKnot)
        {
            if(State==ENurseState::Attack&&Dial.bSuture&&Dial.Started>=0.&&Dial.StitchPhase==Phase(Stitch::Caught))
            {
                const double Elapsed=ShadowSundialRuntime::Now(GetWorld())-Dial.Started;
                SetStitchPhase(Phase(Stitch::Severed),float(Elapsed));
            }
            return 0.f;
        }
    }
    return Super::TakeDamage(Damage,Event,InstigatorController,Causer);
}

void AShadowWidowLord::ProcessSuture(float Previous,float Current)
{
    using namespace ShadowSutureRuntime;
    using namespace ShadowDial;
    if(Knockdown&&Knockdown->IsControlling())return;
    if(Dial.StitchPhase!=Phase(Stitch::Aim)&&Dial.StitchPhase!=Phase(Stitch::Caught))return;
    APawn* Victim=Dial.Captive;
    if(!Alive(Victim))
    {
        SetStitchPhase(Phase(Dial.StitchPhase==Phase(Stitch::Caught)?Stitch::Severed:Stitch::Miss),Current);
        return;
    }
    const FVector Feet=Sole(Victim);
    const FVector* Prior=LastContacts.Find(Victim);
    const FVector StartFoot=Prior&&FVector::DistSquared(*Prior,Feet)<FMath::Square(440.)?*Prior:Feet;
    LastContacts.Add(Victim,Feet);
    const auto AtTime=[&](double Age)
    {
        return FMath::Lerp(StartFoot,Feet,ShadowContact::Fraction(Previous,Current,Age));
    };
    if(!Dial.bLocked)
    {
        if(Current<float(StitchLock))return;
        const FVector Locked=AtTime(StitchLock);
        Dial.Mark=Locked;
        Dial.bLocked=true;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(SutureGround),false,this);
        Query.AddIgnoredActor(Victim);
        FHitResult Ground;
        if(!GetWorld()->LineTraceSingleByChannel(Ground,Locked+FVector(0,0,42),Locked-FVector(0,0,250),ECC_Visibility,Query)
            ||Ground.ImpactNormal.Z<.65)
        {
            SetStitchPhase(Phase(Stitch::Miss),Current);
            return;
        }
        Dial.Mark=Ground.ImpactPoint;
        ForceNetUpdate();
    }
    if(double(Current)<PinTime)return;
    const bool Visible=Clear(this,Victim,KnotWorld());
    if(Dial.StitchPhase==Phase(Stitch::Aim))
    {
        const FVector Offset=AtTime(PinTime)-Dial.Mark;
        if(!Visible||!ShadowContact::InEye(Offset.SizeSquared2D(),Offset.Z))
        {
            SetStitchPhase(Phase(Stitch::Miss),Current);
            return;
        }
        SetStitchPhase(Phase(Stitch::Caught),Current);
    }
    if(!Visible)
    {
        SetStitchPhase(Phase(Stitch::Severed),Current);
        return;
    }
    if(!ShadowContact::CanPull(static_cast<Stitch>(Dial.StitchPhase),Visible,Current))return;
    // Set the terminal phase first: a damage callback can interrupt this actor.
    SetStitchPhase(Phase(Stitch::Pulled),Current);
    const FVector Dir=(GetActorLocation()-Victim->GetActorLocation()).GetSafeNormal2D();
    FHitResult Hit(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),Feet+FVector(0,0,23),-Dir);
    const float Accepted=UGameplayStatics::ApplyPointDamage(Victim,FMath::Max(0.f,MagicAttack*SutureDamageMultiplier),Dir,Hit,GetController(),this,UStatusMagicDamage::StaticClass());
    if(Accepted>0.f&&IsValid(this)&&State==ENurseState::Attack&&Alive(Victim)&&
       !CombatControl::IsImmune(Victim)&&!(Knockdown&&Knockdown->IsControlling()))
        PullCaptive(Cast<ACharacter>(Victim));
}

void AShadowWidowLord::PullCaptive(ACharacter* Victim)
{
    if(!Victim)return;
    auto* Move=Victim->GetCharacterMovement();
    if(!Move||!Move->IsMovingOnGround())return;
    const FVector Start=Victim->GetActorLocation();
    const FVector Delta=GetActorLocation()-Start;
    const FVector Dir=Delta.GetSafeNormal2D();
    const auto* Capsule=Victim->GetCapsuleComponent();
    const double Half=Capsule->GetScaledCapsuleHalfHeight();
    const double Radius=Capsule->GetScaledCapsuleRadius();
    const double Want=FMath::Min(240.,Delta.Size2D()-150.);
    if(Want<=2.)return;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(SutureTravel),false,Victim);
    Query.AddIgnoredActor(this);
    const auto Shape=FCollisionShape::MakeCapsule(float(Radius),float(Half-2.));
    FVector Last=Start;
    double Safe=0.;
    const int32 Steps=FMath::CeilToInt(Want/16.);
    for(int32 I=1;I<=Steps;++I)
    {
        const double Distance=Want*I/Steps;
        const FVector Test=Start+Dir*Distance;
        FVector Ground(Test.X,Test.Y,Last.Z-Half);
        FHitResult FloorHit,WallHit;
        if(!GetWorld()->LineTraceSingleByChannel(FloorHit,Ground+FVector(0,0,32),Ground-FVector(0,0,28),ECC_Pawn,Query)
           ||!Move->IsWalkable(FloorHit)||Cast<APawn>(FloorHit.GetActor()))break;
        const FVector Next=FloorHit.ImpactPoint+FVector(0,0,Half+2.);
        if(GetWorld()->SweepSingleByChannel(WallHit,Last,Next,FQuat::Identity,ECC_Pawn,Shape,Query))break;
        Safe=Distance;
        Last=Next;
    }
    if(Safe<2.)return;
    // Only command horizontal velocity. CharacterMovement still sweeps the
    // capsule, handles slopes and replicates the finite root motion source.
    auto Pull=MakeShared<FRootMotionSource_ConstantForce>();
    Pull->InstanceName=TEXT("ShadowWidowSuture");
    Pull->Priority=1800;
    Pull->AccumulateMode=ERootMotionAccumulateMode::Override;
    Pull->Duration=float(ShadowDial::PullDuration);
    Pull->Force=Dir*(Safe/ShadowDial::PullDuration);
    Pull->Settings.SetFlag(ERootMotionSourceSettingsFlags::IgnoreZAccumulate);
    Pull->FinishVelocityParams.Mode=ERootMotionFinishVelocityMode::SetVelocity;
    Pull->FinishVelocityParams.SetVelocity=FVector::ZeroVector;
    Move->ApplyRootMotionSource(Pull);
}
