#include "PistolTacticalSprint.h"
#include "DesertEagleAssets.h"
#include "FPSGunplayAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "PistolTacticalCamera.inl"

FString FPistolTacticalSprint::Asset(const FString& Definition, bool bLeft, bool bEmpty)
{
    if (Definition==DesertEagleAssets::Definition)
    {
        if (bLeft) return {};
        return FString::Printf(TEXT("/Game/Weapons/DesertEagle/TacticalSprint_20261228/Single/Animations/A_DE50_tactical_sprint%s"),
            bEmpty?TEXT("_empty"):TEXT(""));
    }
    if(Definition==TEXT("ue_g18"))
        return FString::Printf(TEXT("/Game/Weapons/G18/X13_R2_20261218/%s/Animations/A_G18_tactical_sprint%s"),
            bLeft?TEXT("Left"):TEXT("Single"),bEmpty?TEXT("_empty"):TEXT(""));
    const bool bViper=Definition==TEXT("ue_pit_viper2011");
    if (!bViper && Definition!=TEXT("ue_m1911")) return {};
    return FString::Printf(TEXT("/Game/Weapons/PistolTactical20261218/%s/%s/A_%s_tactical_sprint%s"),
        bViper?TEXT("PitViper2011"):TEXT("M1911"),bLeft?TEXT("Left"):TEXT("Single"),
        bViper?TEXT("PitViper2011"):TEXT("N9"),bEmpty?TEXT("_empty"):TEXT(""));
}

void UFPSGunplayAnimInstance::BindPistolTactical(const FString& Definition, bool bLeft)
{
    PistolTactical={};
    AirCarry={};
    PistolTactical.bMirrored=bLeft;
    PistolTactical.bCameraBaked=Definition==TEXT("ue_g18");
    PistolTacticalLoaded=nullptr;
    PistolTacticalEmpty=nullptr;
    const FString Filled=FPistolTacticalSprint::Asset(Definition,bLeft,false);
    if (Filled.IsEmpty()) return;
    PistolTacticalLoaded=LoadObject<UAnimSequence>(nullptr,*Filled);
    PistolTacticalEmpty=LoadObject<UAnimSequence>(nullptr,*FPistolTacticalSprint::Asset(Definition,bLeft,true));
}

void FPistolTacticalSprint::Advance(float Delta, bool bEligible, bool bRunning, bool bInterrupted)
{
    if(bMixed)
    {
        const bool Mirror=bMirrored,Baked=bCameraBaked;
        *this=FPistolTacticalSprint{};
        bMirrored=Mirror;
        bCameraBaked=Baked;
    }
    if (!bEligible)
    {
        Phase=EPhase::Rest;
        Time=Weight=PreviousTime=PreviousWeight=Transition=0.f;
        bOwnsChannel=false;
        return;
    }
    bOwnsChannel=true;
    const float Dt=FMath::Max(Delta,0.f);
    const auto CrossTo=[this](float Destination)
    {
        // Retain the departing stride sample. The free arm can be at any
        // point on its swing when the player stops, even mid-cycle.
        PreviousTime=Time;
        PreviousWeight=1.f;
        Transition=.095f;
        Time=Destination;
    };
    if (bRunning && !bInterrupted)
    {
        if (Phase==EPhase::Lower)
        {
            const float ReturnTime=Time-ExitStart;
            if (Transition>0.f && PreviousWeight>.5f)
            {
                // Re-press during a handoff: reverse its weight continuously.
                Swap(PreviousTime,Time);
                Transition=.095f-Transition;
                PreviousWeight=1.f-PreviousWeight;
            }
            else
            {
                CrossTo(.24f*(1.f-FMath::SmoothStep(0.f,.24f,ReturnTime)));
            }
            Phase=Time>=LoopStart?EPhase::Running:EPhase::Lift;
        }
        else if (Phase==EPhase::Rest || Phase==EPhase::Retract)
            Phase=EPhase::Lift;
    }
    else if (Phase==EPhase::Lift || Phase==EPhase::Running)
    {
        if (Time<.21f)
        {
            // A tap released before the pistol rises should not complete
            // the lift or jump to the first fully-extended exit frame.
            Phase=EPhase::Retract;
        }
        else
        {
            CrossTo(ExitStart);
            Phase=EPhase::Lower;
        }
    }
    if (Phase==EPhase::Rest) return;
    const float Step=Dt*(bInterrupted?2.25f:1.f);
    if (Phase==EPhase::Retract)
    {
        Time=FMath::Max(0.f,Time-Step);
        if (Time<=0.f) Phase=EPhase::Rest;
    }
    else if (Phase==EPhase::Lower)
    {
        Time=FMath::Min(End,Time+Step);
        if (Time>=End) Phase=EPhase::Rest;
    }
    else
    {
        Time+=Dt;
        if (Time>=LoopStart) Phase=EPhase::Running;
        if (Time>=ExitStart) Time=LoopStart+FMath::Fmod(Time-LoopStart,ExitStart-LoopStart);
    }
    Transition=FMath::Max(0.f,Transition-Step);
    PreviousWeight=FMath::SmoothStep(0.f,.095f,Transition);
    // Only the ends dissolve into idle. Do not scrub the source with the
    // footstep phase or apply the old sprint-speed interpolation on top.
    if (Phase==EPhase::Rest)
    {
        Time=Weight=PreviousWeight=Transition=0.f;
        return;
    }
    const float Envelope=FMath::SmoothStep(0.f,.05f,Time)*(1.f-FMath::SmoothStep(End-.10f,End,Time));
    if (bInterrupted)
    {
        Weight=FMath::Max(0.f,Weight-Dt/.095f);
        if (Weight<=0.f) { Phase=EPhase::Rest;Time=Transition=PreviousWeight=0.f; }
    }
    else Weight=FMath::Min(FMath::Max(Envelope,PreviousWeight),Weight+Dt/.035f);
}

void FPistolTacticalSprint::AdvanceMixed(float Delta,bool bUseTake,bool bRunning,bool bInterrupted)
{
    bMixed=true;
    const float Dt=FMath::Max(0.f,Delta);
    const bool Run=bRunning&&!bInterrupted;
    // Exact critically damped response. Retain velocity through a short tap
    // or reversal instead of stepping instantly to the opposite rate.
    const float Goal=Run?1.f:0.f;
    const float Speed=bInterrupted?32.f:Run?13.5f:12.f;
    const float Error=MixedTravel-Goal;
    const float V=MixedVelocity+Speed*Error;
    const float Decay=FMath::Exp(-Speed*Dt);
    MixedTravel=FMath::Clamp(Goal+(Error+V*Dt)*Decay,0.f,1.f);
    MixedVelocity=(MixedVelocity-Speed*V*Dt)*Decay;
    if(FMath::Abs(MixedTravel-Goal)<.0005f&&FMath::Abs(MixedVelocity)<.008f)
    {MixedTravel=Goal;MixedVelocity=0.f;}
    MixedSeconds=MixedTravel>0.f?MixedSeconds+Dt:0.f;

    bOwnsChannel=bUseTake;
    if(!bUseTake)
    {
        Phase=EPhase::Rest;
        Weight=Time=PreviousTime=PreviousWeight=Transition=0.f;
        MixedRate=1.f;
        return;
    }
    constexpr float Join=.14f;
    const auto NextStride=[](float T)
    {
        return T<ExitStart?T:LoopStart+FMath::Fmod(T-LoopStart,ExitStart-LoopStart);
    };
    if(Phase==EPhase::Rest)
    {
        if(!Run)return;
        Phase=EPhase::Lift;
        MixedRate=1.f;
    }
    if(Phase==EPhase::Lower&&Run&&Time>=ExitStart+.31f)
    {
        // The hand is already back at hip by source frame 187. Resume
        // from the start of lift and blend out the remaining tail in motion.
        PreviousTime=Time;
        Transition=Join*Weight;
        Time=0.f;
        Phase=EPhase::Lift;
        MixedRate=1.f;
    }
    if(Phase==EPhase::Lift&&!Run)Phase=EPhase::Retract;
    if(Phase==EPhase::Retract&&Run)Phase=EPhase::Lift;
    if(!Run&&(Phase==EPhase::Running||(Phase==EPhase::Retract&&Time>=.41f&&MixedRate>0.f)))
    {
        PreviousTime=Time;
        Transition=0.f;
        Time=ExitStart;
        Phase=EPhase::Lower;
        MixedRate=1.f;
    }

    const bool Reverse=Phase==EPhase::Retract||(Phase==EPhase::Lower&&Run);
    MixedRate=FMath::FInterpConstantTo(MixedRate,Reverse?-1.f:1.f,Dt,32.f);
    Time+=Dt*MixedRate;
    if(Phase==EPhase::Lower)
    {
        // Keep the departing stride moving. Re-pressing early plays this
        // same handoff backwards, without a lookup jump to another wrist pose.
        PreviousTime=NextStride(PreviousTime+Dt);
        PreviousWeight=1.f-FMath::SmoothStep(ExitStart,ExitStart+Join,Time);
        if(Time<=ExitStart&&Run)
        {
            Time=PreviousTime;
            PreviousWeight=0.f;
            MixedRate=1.f;
            Phase=Time<LoopStart?EPhase::Lift:EPhase::Running;
        }
        else if(Time>=End)Phase=EPhase::Rest;
    }
    else
    {
        if(Transition>0.f)PreviousTime=FMath::Min(End,PreviousTime+Dt);
        Transition=FMath::Max(0.f,Transition-Dt);
        PreviousWeight=FMath::SmoothStep(0.f,Join,Transition);
        if(Time<=0.f&&Phase==EPhase::Retract)Phase=EPhase::Rest;
        Time=NextStride(FMath::Max(0.f,Time));
        if(Time>=LoopStart)Phase=EPhase::Running;
    }
    // R5 frames 188-216 settle around the hip. Dissolve into the live walk
    // there so the moving wrist never has to wait for a static end sample.
    const float Envelope=FMath::SmoothStep(0.f,.095f,Time)*
        (1.f-FMath::SmoothStep(ExitStart+.29f,ExitStart+.58f,Time));
    if(bInterrupted)
    {
        Weight=FMath::Max(0.f,Weight-Dt/.105f);
        if(Weight<=0.f)Phase=EPhase::Rest;
    }
    else Weight=FMath::Min(FMath::Max(Envelope,PreviousWeight),Weight+Dt/.105f);
    if(Phase==EPhase::Rest)
    {
        Weight=Time=PreviousTime=PreviousWeight=Transition=0.f;
        MixedRate=1.f;
    }
}

void UFPSGunplayAnimInstance::ApplyPistolTactical(bool bEmpty)
{
    const auto& Take=PistolTactical;
    if(Take.bMixed&&!Take.bOwnsChannel&&SprintClip)
    {
        // A DE loop has 60 intervals per second. A stride is not a clip:
        // running faster must never scrub the whole take in one footstep.
        const float Duration=FMath::Max(.001f,SprintClip->GetPlayLength());
        const float Seam=FMath::Min(.055f,Duration*.12f);
        const float Period=Duration-Seam;
        SprintTime=Take.MixedSeconds<Duration?Take.MixedSeconds:
            Seam+FMath::Fmod(Take.MixedSeconds-Duration,Period);
        SprintAlpha=Take.MixedWeight();
        if(SprintTime>Period)
        {
            SprintLoopClip=SprintClip;
            SprintLoopTime=SprintTime-Period;
            SprintLoopAlpha=FMath::SmoothStep(Period,Duration,SprintTime);
        }
        return;
    }
    if (!Take.bOwnsChannel) return;
    auto* Clip=bEmpty?PistolTacticalEmpty.Get():PistolTacticalLoaded.Get();
    if (!Clip) return;
    SprintClip=Clip;
    SprintTime=Take.Time;
    SprintAlpha=Take.Weight;
    SprintLoopClip=Take.PreviousWeight>UE_SMALL_NUMBER?Clip:nullptr;
    SprintLoopTime=Take.PreviousTime;
    SprintLoopAlpha=Take.PreviousWeight;
}

FQuat FPistolTacticalSprint::Camera(float Gain) const
{
    if (bCameraBaked || !bOwnsChannel || Weight<=UE_SMALL_NUMBER) return FQuat::Identity;
    using namespace PistolTacticalCamera;
    static_assert(UE_ARRAY_COUNT(Keys)==217);
    const auto Sample=[](float Seconds)
    {
        const float F=FMath::Clamp(Seconds*Hz,0.f,float(UE_ARRAY_COUNT(Keys)-1));
        const int32 I=FMath::Min(FMath::FloorToInt(F),int32(UE_ARRAY_COUNT(Keys))-2);
        const auto Decode=[](const PistolTacticalCamera::FKey& K)
        {
            const FVector Q=FVector(K.X,K.Y,K.Z)/32767.;
            return FQuat(Q.X,Q.Y,Q.Z,FMath::Sqrt(FMath::Max(0.,1.-Q.SizeSquared())));
        };
        return FQuat::Slerp(Decode(Keys[I]),Decode(Keys[I+1]),F-I);
    };
    FQuat CameraPose=FQuat::Slerp(Sample(Time),Sample(PreviousTime),PreviousWeight);
    if(bMirrored){CameraPose.X=-CameraPose.X;CameraPose.Z=-CameraPose.Z;}
    return FQuat::Slerp(FQuat::Identity,CameraPose,Weight*FMath::Clamp(Gain,0.f,2.f));
}
