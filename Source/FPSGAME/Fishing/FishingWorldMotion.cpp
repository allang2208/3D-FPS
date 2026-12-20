#include "FishingComponent.h"
#include "FishingRodAnimInstance.h"
#include "FishingRodAuthoredGrip.h"
#include "../FPSGAMECharacter.h"
#include "../WorldGeneration/VillageOilArmSolver.h"
#include "Components/LineBatchComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Math/RotationMatrix.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace FishingWorld
{
    static float Ease(float T,float A,float B) { return FMath::SmoothStep(A,B,T); }
    static uint16 Centis(float T) { return uint16(FMath::Clamp(FMath::RoundToInt(T*100.f),0,65535)); }
    static uint8 Circle(float Degrees) { return FRotator::CompressAxisToByte(Degrees); }

    // The short Jason work sleeves expose the wrist. Use the actual resident hand lengths,
    // including half-joint skin correctives. This calibration is local to the pier NPC.
    static const FTransform ResidentRightInRod(
        FQuat(-0.396787363,0.104086359,0.887453194,0.210125311).GetNormalized(),
        FVector(-1.513405653,5.796039476,0.661817189));
    static void WrapCork(const FReferenceSkeleton& Ref,TArray<FTransform>& FingerLocals)
    {
        struct FDigit { FName Joint; FQuat Local; };
        static const FDigit Wrap[]={
            {TEXT("pinky_01_r"),FQuat(-0.058604488,-0.001989514,-0.599381565,0.798312781)},
            {TEXT("pinky_02_r"),FQuat(0.003336593,0.019429709,-0.260523981,0.965266082)},
            {TEXT("pinky_03_r"),FQuat(0.000000154,0.003387638,-0.047633489,0.998859137)},
            {TEXT("pinky_03_half_r"),FQuat(-0.000000052,-0.001694276,0.023823527,0.999714744)},
            {TEXT("pinky_02_half_r"),FQuat(-0.000893568,-0.007862149,0.046506809,0.998886633)},
            {TEXT("pinky_01_half_r"),FQuat(0.011078640,0.016217900,0.250886536,0.967817229)},
            {TEXT("ring_01_r"),FQuat(-0.063726524,-0.022393469,-0.660458552,0.747818136)},
            {TEXT("ring_02_r"),FQuat(0.005669373,-0.000327979,-0.250080285,0.968208449)},
            {TEXT("ring_03_r"),FQuat(-0.000000987,-0.000499814,-0.069754683,0.997564050)},
            {TEXT("ring_03_half_r"),FQuat(0.000000523,0.000250075,0.034898601,0.999390827)},
            {TEXT("ring_02_half_r"),FQuat(-0.001943418,-0.003170266,0.049637848,0.998760360)},
            {TEXT("ring_01_half_r"),FQuat(0.011091871,0.031228957,0.253004014,0.966897457)},
            {TEXT("thumb_01_r"),FQuat(-0.486190354,0.436524881,-0.112579665,0.748592537)},
            {TEXT("thumb_02_r"),FQuat(0.012782453,-0.031775212,-0.507585727,0.860920249)},
            {TEXT("thumb_03_r"),FQuat(-0.000505580,-0.006320189,-0.051499370,0.998652900)},
            {TEXT("thumb_03_half_r"),FQuat(0.000000100,0.001362730,0.021783223,0.999761789)},
            {TEXT("thumb_02_half_r"),FQuat(-0.020009485,0.021560035,0.145165700,0.988970022)},
            {TEXT("middle_01_r"),FQuat(0.004562414,0.089332208,-0.540287531,0.836712809)},
            {TEXT("middle_02_r"),FQuat(-0.017218574,0.023607685,-0.339689466,0.940083648)},
            {TEXT("middle_03_r"),FQuat(-0.010797229,-0.008795774,-0.042614208,0.998994536)},
            {TEXT("middle_03_half_r"),FQuat(0.000000641,-0.000193409,0.034898961,0.999390827)},
            {TEXT("middle_02_half_r"),FQuat(-0.000395563,0.005115485,0.045432617,0.998954229)},
            {TEXT("middle_01_half_r"),FQuat(-0.005357805,-0.020424761,0.198370920,0.979899536)},
            {TEXT("index_01_r"),FQuat(-0.062771192,-0.076279849,-0.468492571,0.877927032)},
            {TEXT("index_02_r"),FQuat(-0.015805448,0.041570995,-0.429049595,0.902185394)},
            {TEXT("index_03_r"),FQuat(-0.011559656,0.007503603,-0.033640790,0.999338965)},
            {TEXT("index_03_half_r"),FQuat(0.000000627,-0.001995793,0.034842382,0.999390827)},
            {TEXT("index_02_half_r"),FQuat(-0.001033741,-0.002318867,0.134365682,0.990928563)},
            {TEXT("index_01_half_r"),FQuat(-0.001884031,0.069169939,0.146092664,0.986847964)},
        };
        for (const FDigit& Digit:Wrap)
        {
            const int32 Bone=Ref.FindBoneIndex(Digit.Joint);
            if (FingerLocals.IsValidIndex(Bone)) FingerLocals[Bone].SetRotation(Digit.Local.GetNormalized());
        }
    }
    // Rotate the entire subtree around its current pivot. No scaling and no dependency on the character's bind yaw.
    static void Follow(TArray<FTransform>& Pose, const FReferenceSkeleton& Ref, FName Name, const FQuat& Delta)
    {
        const int32 Root = Ref.FindBoneIndex(Name);
        if (!Pose.IsValidIndex(Root)) return;
        const FVector Pivot = Pose[Root].GetLocation();
        for (int32 I=Root;I<Pose.Num();++I)
        {
            if (I!=Root && !Ref.BoneIsChildOf(I,Root)) continue;
            Pose[I].SetLocation(Pivot+Delta.RotateVector(Pose[I].GetLocation()-Pivot));
            Pose[I].SetRotation((Delta*Pose[I].GetRotation()).GetNormalized());
        }
    }
}

void UFishingComponent::WriteWorldClock(FFishingNetState& State) const
{
    State.MotionCentis = FishingWorld::Centis(PhaseElapsed);
    State.CastPower = uint8(FMath::RoundToInt(255.f*FMath::Clamp(
        Phase==EFishingPhase::ChargingCast ? CastCharge01 : CastLaunchCharge01,0.f,1.f)));
    State.RecoveryCentis = uint8(FMath::Min(255,int32(FishingWorld::Centis(RetrieveDuration))));
    State.FishPitchByte=FishingWorld::Circle(FishPitchDeg);
    State.FishRollByte=FishingWorld::Circle(FishRollDeg);
    if (bRetrieveFromEscape) State.Flags |= 16u;
    if (bFishApproachingBobber) State.Flags |= 32u;
    if (TwitchLureTimer>=0.f && TwitchLureTimer<.42f)
        State.FlickCentis = int8((1+FishingWorld::Centis(TwitchLureTimer))*(TwitchLureSign>=0.f ? 1 : -1));
    if (WorldRodMeshComp)
        if (const auto* Rod = Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()))
            State.SpoolPhase = FishingWorld::Circle(Rod->GetSpoolAngleDeg());
}

void UFishingComponent::ResetWorldMotion()
{
    if (WorldDrivenBody.IsValid()) WorldDrivenBody->RemoveTickPrerequisiteComponent(this);
    WorldDrivenBody.Reset();
    bWorldActive=false;
    bRemoteAudioPhaseInitialized=false;
    LastWorldPhase=EFishingPhase::Inactive;
    RemoteMotionLag=WorldSettle=WorldCastWeight=WorldCrankWeight=WorldEase=WorldReaction=0.f;
    if (LineBatchComp) LineBatchComp->Flush();
}

void UFishingComponent::AdvanceWorldRod(float Dt,const FFishingNetState& State)
{
    using namespace FishingWorld;
    const EFishingPhase Step = State.Phase;
    const bool Local = !bDockView && OwnerChar.IsValid() && OwnerChar->IsLocallyControlled();
    const float Clock = State.MotionCentis*.01f + (bDockView ? 0.f : RemoteMotionLag);
    // Use the live sub-frame clock for the owner. A remote packet stamps the same phase, then advances locally.
    const float T = (Local || bDockView) ? PhaseElapsed : Clock;
    const bool Changed = Step!=LastWorldPhase;
    if (Changed)
    {
        WorldRodFrom=WorldRodTarget;
        WorldSettle=0.f;
        LastWorldPhase=Step;
    }
    const FTransform Ready=WorldRodPoseInActor();
    FVector Pos=Ready.GetLocation();
    FRotator Ang=Ready.Rotator();
    const float Charge=State.CastPower/255.f;
    const float Strain=FMath::Clamp(State.Tension01,0.f,1.f);
    const float Sway=FMath::Sin(T*2.45f);
    const float Blink=FMath::Sin(T*6.2f);
    float Cast=0.f, Crank=0.f, Load=0.f;
    float Handoff=.20f;
    switch (Step)
    {
    case EFishingPhase::ChargingCast:
    {
        const float V=1.f-FMath::Pow(1.f-Charge,2.15f);
        Pos+=FVector(-8.*V,4.*V,23.*V);
        Ang+=FRotator(52.*V,8.*V,-10.*V);
        Cast=bDockView ? Ease(T,0.f,.50f):1.f;
        Load=-V;
        Handoff=.105f;
        break;
    }
    case EFishingPhase::Casting:
    {
        // Match 1P's load, snap, follow-through and recovery. Bobber release is at 215 ms.
        const float Power=FMath::Lerp(.55f,1.f,FMath::Max(.12f,Charge));
        const float V=1.f-FMath::Pow(1.f-Charge,2.15f);
        const float Lift=Ease(T,0.f,.085f);
        const float U=FMath::Clamp((T-.085f)/.15f,0.f,1.f);
        const float Snap=FMath::Clamp(FMath::Pow(U,2.35f)*(2.55f-1.55f*U),0.f,1.f);
        const float Recover=Ease(T,.235f,.78f);
        const float Peak=FMath::Lerp(V,Power,Lift);
        const FVector Back=FVector(-8.,4.,23.)*Peak+FVector(-1.,1.,2.)*Lift*Power;
        const FVector End=bDockView ? FVector(1.,-7.,.5):FVector(10.,-7.,-5.);
        Pos+=FMath::Lerp(FMath::Lerp(Back,End*Power,Snap),FVector(2.,-3.,2.),Recover);
        const double Bend=FMath::Lerp(52.*Peak+10.*Lift*Power,-40.*Power,Snap);
        Ang+=FRotator(FMath::Lerp(Bend,-6.,Recover),FMath::Lerp(8.*Peak,-6.*Power,Snap)*(1.-Recover),
            FMath::Lerp(-10.*Peak,8.*Power,Snap)*(1.-Recover));
        // The line leaves at 215 ms. Keep the butt supported through the snap,
        // then uncurl, clear the cork, and let the elbow settle over the following beat.
        Cast=bDockView ? 1.f-Ease(T,.275f,1.135f):1.f-Ease(T,.24f,.53f);
        Load=FMath::Lerp(-Peak,Power,Snap)*(1.f-Recover);
        Handoff=.055f;
        break;
    }
    case EFishingPhase::WaitingBite:
    {
        const float Age=State.FlickCentis ? (FMath::Abs(int32(State.FlickCentis))-1)*.01f+RemoteMotionLag : 1.f;
        const float Flick=Age<.42f ? FMath::Sin(PI*Age/.42f)*FMath::Sin(PI*(Age-.04f)/.31f):0.f;
        Pos+=FVector(2.-Flick,-3.,1.8+.55*Sway+2.5*Flick);
        Ang+=FRotator(-6.+.86*Sway+9.*Flick,(State.FlickCentis>=0 ? 1.:-1.)*2.5*Flick,1.2*Sway);
        break;
    }
    case EFishingPhase::BiteWindow:
        Pos+=FVector(3.,-4.,-1.+Blink*.6);
        Ang+=FRotator(-11.+Blink*1.3,-4.,-2.);
        Load=.25f;
        Handoff=.095f;
        break;
    case EFishingPhase::Fighting:
    {
        const float Set=Ease(T,0.f,.10f)*(1.-Ease(T,.10f,.39f));
        const float Pull=FMath::Clamp(State.RodBendYawDeg/12.f,-1.f,1.f);
        const float Lift=4.f*Strain+15.f*Set+1.55f*Sway;
        Pos+=FVector(-1.-3.*Set,-9.+3.*Pull,8.+Lift*.56);
        Ang+=FRotator(6.+Lift,-6.+10.*Pull,-6.-3.*Pull);
        // Do not drop and re-grab the knob on each short reversal of the spool.
        Crank=bDockView ? Ease(T,.04f,.435f):((State.Flags&1u) ? 1.f:0.f);
        Load=-(.25f+.54f*Strain+.21f*Set);
        Handoff=.065f;
        break;
    }
    case EFishingPhase::CatchReveal:
        Pos+=FVector(-4.,-5.,17.+.6*Sway);
        Ang+=FRotator(22.+1.1*Sway,-10.,-6.);
        Load=-.46f;
        Handoff=.27f;
        break;
    case EFishingPhase::FailRecover:
    {
        const float Kick=Ease(T,0.f,.24f);
        const float Wind=Ease(T,.24f,.50f);
        const float Release=Ease(T,.84f,FMath::Max(.95f,State.RecoveryCentis*.01f));
        const float V=1.f-Release;
        Pos+=FVector(-3.,-8.,10.)*V*Kick;
        Ang+=FRotator(FMath::Lerp((State.Flags&16u)?32.:25.,10.,Wind),-6.,-4.)*double(V*Kick);
        Crank=(State.Flags&1u) ? 1.f:0.f;
        Load=-Kick*V*.52f;
        Handoff=.13f;
        break;
    }
    default: break;
    }
    if (bDockView)
    {
        // Keep the trailing elbow in front of the apron. Carry the grip across the
        // outside shoulder on follow-through instead of drawing the butt into the ribs.
        const float Sweep=Step==EFishingPhase::Casting ?
            Ease(T,.095f,.235f)*(1.f-Ease(T,.58f,.99f)):0.f;
        const float Gather=Step==EFishingPhase::ChargingCast ? Ease(T,.0f,.29f):
            Step==EFishingPhase::Casting ? 1.f-Ease(T,.08f,.24f):0.f;
        Pos+=FVector(2.6*Gather+7.*Sweep,-6.*Gather-9.*Sweep,4.*Gather+12.5*Sweep);
        Ang+=FRotator(9.*Gather+11.*Sweep,9.*Gather+28.*Sweep,0.);
        // Keep the calibrated hand within the resident's reach throughout the stroke.
        // The complete pole and both grip frames follow the same translation.
        const FVector Shoulder(-2.0+1.9*Sweep,13.45,51.9);
        const FVector Offset=Ang.RotateVector(ResidentRightInRod.GetLocation());
        const FVector Span=Pos+Offset-Shoulder;
        const double Soft=44.+1.3*Sweep, Hard=47.4+.85*Sweep;
        if (Span.SizeSquared()>Soft*Soft)
        {
            const double Range=Span.Size();
            const double Excess=Range-Soft;
            Pos-=Span*((Excess*Excess/(Hard-Soft+Excess))/Range);
        }
    }
    const FTransform Goal(Ang.Quaternion(),Pos);
    if (!bWorldActive)
    {
        WorldRodFrom=Goal;
        WorldSettle=1.f;
        WorldEase=1.f;
        WorldCastWeight=Cast;
        WorldCrankWeight=Crank;
        WorldReaction=Load;
        bWorldActive=true;
    }
    WorldSettle=FMath::Min(1.f,WorldSettle+Dt/Handoff);
    WorldRodTarget.Blend(WorldRodFrom,Goal,Ease(WorldSettle,0.f,1.f));
    WorldCastWeight=bDockView ? Cast:FMath::FInterpConstantTo(WorldCastWeight,Cast,Dt,6.5f);
    WorldCrankWeight=FMath::FInterpConstantTo(WorldCrankWeight,Crank,Dt,bDockView ? 2.65f:7.f);
    WorldReaction=FMath::FInterpTo(WorldReaction,Load,Dt,16.f);
}

void UFishingComponent::PoseWorldArms(USkeletalMeshComponent& Mesh,TArray<FTransform>& Pose) const
{
    if (!ShouldPoseWorldArms() || !GetOwner() || !Mesh.GetSkeletalMeshAsset() ||
        WorldGripMesh.Get()!=Mesh.GetSkeletalMeshAsset() || WorldFingers[0].IsEmpty()) return;
    const FReferenceSkeleton& Ref=Mesh.GetSkeletalMeshAsset()->GetRefSkeleton();
    if (Pose.Num()!=WorldBindPose.Num() || Pose.Num()!=Ref.GetNum()) return;
    const FTransform ActorToMesh=GetOwner()->GetActorTransform().GetRelativeTransform(Mesh.GetComponentTransform());
    const FTransform Rod=WorldRodMeshComp->GetComponentTransform().GetRelativeTransform(Mesh.GetComponentTransform());
    const FVector Up=ActorToMesh.GetUnitAxis(EAxis::Z);
    const FVector SideAxis=ActorToMesh.GetUnitAxis(EAxis::Y);
    const float Strength=bWorldActive ? WorldEase:1.f;
    const float Load=Strength*WorldReaction;
    if (FMath::Abs(Load)>.002f)
    {
        const FQuat Torso=FQuat(Up,FMath::DegreesToRadians(Load*9.0))*FQuat(SideAxis,FMath::DegreesToRadians(Load*(bDockView && Load>0.f ? 2.8:6.0)));
        FishingWorld::Follow(Pose,Ref,TEXT("spine_03"),Torso);
        FishingWorld::Follow(Pose,Ref,TEXT("neck_01"),FQuat::Slerp(FQuat::Identity,Torso.Inverse(),.66));
    }
    const float Cast=WorldCastWeight;
    const float Reel=WorldCrankWeight*(1.f-Cast);
    for (int32 I=0;I<2;++I)
    {
        const bool Left=I==1;
        const float Weight=Left ? Strength*FMath::Clamp(Cast+Reel,0.f,1.f):Strength;
        if (Weight<.0005f || WorldFingers[I].IsEmpty()) continue;
        const int32 Hand=Ref.FindBoneIndex(Left ? TEXT("hand_l") : TEXT("hand_r"));
        const int32 Upper=Ref.FindBoneIndex(Left ? TEXT("upperarm_l") : TEXT("upperarm_r"));
        const int32 Lower=Ref.FindBoneIndex(Left ? TEXT("lowerarm_l") : TEXT("lowerarm_r"));
        if (Hand<0 || Lower<0 || Upper<0) continue;
        const FVector Root=Pose[Upper].GetLocation();
        const FVector RestUpper=WorldBindPose[Lower].GetLocation()-WorldBindPose[Upper].GetLocation();
        const FVector RestLower=WorldBindPose[Hand].GetLocation()-WorldBindPose[Lower].GetLocation();
        const float ForwardArc=bDockView && LastWorldPhase==EFishingPhase::Casting ?
            FishingWorld::Ease(PhaseElapsed,.105f,.225f)*(1.f-FishingWorld::Ease(PhaseElapsed,.70f,1.05f)):0.f;
        const FVector SupportPole=bDockView ? FMath::Lerp(FVector(25.5+4.*Cast,-40.,8.8),FVector(33.,-45.,26.),ForwardArc) : FVector(7.,-38.,-2.);
        const FVector Pole=ActorToMesh.TransformPosition(Left ? SupportPole : FVector(9.,35.,2.));
        FTransform Grip=Rod;
        Grip.SetLocation(Rod.TransformPosition(FVector(0,0,Left ? -20.5 : FishingRodAuthoredGrip::kRightGripZInRodCm)));
        FTransform Goal=WorldGripInWrist[I].Inverse()*Grip;
        if (bDockView)
        {
            // Corrections in pole space, fitted to the two different radii of the cork.
            // The player's camera-space hands and other body types keep their own calibration.
            const FTransform ButtFit(FQuat(.007982,.1454392,.6251385,.7668022).GetNormalized(),FVector(3.500089,3.435186,.673325));
            Goal=Left ? Goal.GetRelativeTransform(Rod)*ButtFit*Rod : FishingWorld::ResidentRightInRod*Rod;
        }
        const float Crank=Left && bWorldCrankReady ? Reel/FMath::Max(.0001f,Cast+Reel):0.f;
        if (Crank>.001f)
        {
            const FTransform Knob=WorldRodMeshComp->GetSocketTransform(TEXT("rod_reel_crank"),RTS_Component);
            const FTransform Wheel=WorldRodMeshComp->GetSocketTransform(TEXT("rod_reel_spool"),RTS_Component);
            FVector Axle=Wheel.GetUnitAxis(EAxis::Y);
            if (FVector::DotProduct(Axle,Knob.GetLocation()-Wheel.GetLocation())<0.) Axle*=-1.;
            const FVector Center=Rod.TransformPosition(Knob.GetLocation()+Axle*.65);
            const FVector Thumb=-Rod.TransformVectorNoScale(Axle)+.18*Up;
            // Preview the hinge first, then close the fist around the ivory knob, not the spindle root.
            auto Hold=[&](FVector Elbow)
            {
                const FQuat Q=(FRotationMatrix::MakeFromXZ(Center-Elbow,Thumb).ToQuat()*WorldPalmToWrist).GetNormalized();
                return FTransform(Q,Center-Q.RotateVector(WorldCrankPocket));
            };
            const FTransform First=Hold(Pole);
            FVector Joint,Wrist;
            AnimationCore::SolveTwoBoneIK(Root,Root+RestUpper,Root+RestUpper+RestLower,Pole,First.GetLocation(),
                Joint,Wrist,RestUpper.Size(),RestLower.Size(),false,1.,1.);
            const FTransform Butt=Goal;
            Goal.Blend(Butt,Hold(Joint),Crank);
            if (bDockView)
                Goal.AddToTranslation(Goal.TransformVectorNoScale(FVector(-.7888,-.785,.2868))+Rod.TransformVectorNoScale(FVector(-.1204,-1.435,.0137)));
        }
        const FTransform Start=Pose[Hand];
        FTransform Desired;
        const bool Support=bDockView && Left;
        // Separate hand opening from arm motion. Clear the shaft laterally before
        // swinging down. The wrist lags the palm slightly on the return to idle.
        const float Arm=Support ? FMath::SmoothStep(.055f,Crank>.01f ? .80f:.90f,Weight):Weight;
        const float Curl=Support ? (Crank>.01f ? FMath::SmoothStep(.55f,.865f,Weight):
            FMath::SmoothStep(.84f,1.f,Weight)):Weight;
        const float Turn=Support ? FMath::SmoothStep(.015f,Crank>.01f ? .80f:.92f,Weight):Weight;
        Desired.Blend(Start,Goal,Turn);
        Desired.SetLocation(FMath::Lerp(Start.GetLocation(),Goal.GetLocation(),Arm));
        const double Arc=4.*Arm*(1.-Arm);
        if (Support)
        {
            const float Clear=FMath::SmoothStep(.015f,.18f,1.f-Weight)*FMath::SmoothStep(.0f,.57f,Weight);
            // Slide toward the end cap while opening. Pulling straight across
            // takes the index finger through the reel flange on the follow-through.
            const float Slip=Crank>.01f ? 0.f :
                FMath::SmoothStep(.002f,.165f,1.f-Weight)*FMath::SmoothStep(.24f,.65f,Weight);
            Desired.AddToTranslation(Rod.TransformVectorNoScale(FVector(-.14*Slip,-5.2*Clear-.74*Slip,-5.55*Slip)));
            Desired.AddToTranslation(ActorToMesh.TransformVectorNoScale(FVector(10.*Arc,-3.8*Arc,4.5*Arc*Arm)));
        }
        else Desired.AddToTranslation(ActorToMesh.TransformVectorNoScale(FVector(9.,Left ? -11.:6.,5.))*Arc);
        const FVector Reach=Desired.GetLocation()-Root;
        const double MaxReach=(RestUpper.Size()+RestLower.Size())*.945+1.25;
        Desired.SetLocation(Root+Reach.GetClampedToMaxSize(MaxReach));
        const float Follow=Support ? FMath::SmoothStep(.0f,.28f,Weight):1.f;
        TArray<FTransform,TInlineAllocator<96>> Original;
        const int32 Collar=Ref.FindBoneIndex(Left ? TEXT("clavicle_l"):TEXT("clavicle_r"));
        if (Follow<.99999f && Collar>0)
            for (int32 K=Collar;K<Pose.Num();++K)
                if (K==Collar || Ref.BoneIsChildOf(K,Collar))
                    Original.Add(Pose[K].GetRelativeTransform(Pose[Ref.GetParentIndex(K)]));
        TArray<FTransform,TInlineAllocator<48>> Fingers;
        if (Curl < .9999f)
            for (int32 K : WorldFingers[I])
                Fingers.Add(Pose[K].GetRelativeTransform(Pose[Ref.GetParentIndex(K)]));
        VillageOilArmSolver::SolveErgonomicArm(Ref,WorldBindPose,Pose,I,Desired.GetLocation(),Pole,Desired.GetRotation(),0.,0.,0.);
        int32 Index=0;
        for (int32 K : WorldFingers[I])
        {
            FTransform Tip=WorldFingerPose[K];
            if (Crank>.001f) Tip.Blend(WorldFingerPose[K],WorldCrankDigits[K],Crank);
            FTransform Local=Tip;
            if (!Fingers.IsEmpty())
            {
                FTransform Loose=Fingers[Index++];
                if (Support && Crank<.01f)
                {
                    const float Unroll=FMath::SmoothStep(.4f,.89f,Weight);
                    Loose.SetRotation(FQuat::Slerp(Loose.GetRotation(),Ref.GetRefBonePose()[K].GetRotation(),Unroll).GetNormalized());
                }
                Local.Blend(Loose,Tip,Curl);
            }
            Pose[K]=Local*Pose[Ref.GetParentIndex(K)];
        }
        if (!Original.IsEmpty())
        {
            // Fade the whole local chain, including twists, so the elbow pole cannot snap
            // when control returns to the breathing idle. Never interpolate bone lengths in world space.
            int32 N=Original.Num();
            for (int32 K=Pose.Num()-1;K>=Collar;--K)
                if (K==Collar || Ref.BoneIsChildOf(K,Collar))
                {
                    const FTransform Local=Pose[K].GetRelativeTransform(Pose[Ref.GetParentIndex(K)]);
                    Pose[K].Blend(Original[--N],Local,Follow);
                }
            for (int32 K=Collar;K<Pose.Num();++K)
                if (K==Collar || Ref.BoneIsChildOf(K,Collar)) Pose[K]*=Pose[Ref.GetParentIndex(K)];
        }
    }
}

void UFishingComponent::StopResidentFishing(bool bRelease)
{
    if (!bDockView) return;
    if (bWorldActive || LastDockClock>=0.)
    {
        StopReelAudio(true);
        RepState=FFishingNetState{};
        Phase=EFishingPhase::Inactive;
        UpdateRodAndLineVisuals(0.f,RepState,false);
        if (FishMeshComp) {FishMeshComp->SetVisibility(false,true);FishMeshComp->SetComponentTickEnabled(false);}
        if (BobberMeshComp) BobberMeshComp->SetVisibility(false,true);
        Ripples.Reset();
        LastDockClock=-1.;
        ResetWorldMotion();
    }
    if (bRelease && bAssetsInitialized)
    {
        DestroyVisuals();
        CurrentFishAnim.Reset();
        RodSkelMesh=nullptr;
        BobberStaticMesh=nullptr;
        FishSkelMesh=nullptr;
        AnimFishSwimIdle=nullptr;
        AnimFishSwimFast=nullptr;
        AnimFishBiteNibble=nullptr;
        AnimFishHookStruggle=nullptr;
        AnimFishAirLeap=nullptr;
        AnimFishTiredFloat=nullptr;
        AnimFishLandFlop=nullptr;
        AnimFishHookHang=nullptr;
        SfxSplashLight=nullptr;
        SfxSplashDeep=nullptr;
        SfxCastWhoosh=nullptr;
        SfxCastWhooshes.Reset();
        SfxBaitPlops.Reset();
        SfxFishSplashes.Reset();
        SfxReelClicks.Reset();
        SfxReelSpinLoop=nullptr;
        SfxReelDragLoop=nullptr;
        AttFishingRod=nullptr;
        AttFishingWater=nullptr;
        ConFishingAction=nullptr;
        WorldGripMesh.Reset();
        WorldBindPose.Reset();
        WorldFingerPose.Reset();
        WorldCrankDigits.Reset();
    }
}

void UFishingComponent::UpdateResidentFishing(USkeletalMeshComponent* Body,float Dt,double ServerElapsed,float RetireAlpha)
{
    using namespace FishingWorld;
    if (!Body || !Body->GetSkeletalMeshAsset() || IsDedicatedServerNoVisuals(GetWorld()) || !GetOwner()) return;
    bDockView=true;
    EnsureVisualsInitialized();
    if (!bAssetsInitialized || !WorldRodMeshComp) return;
    if (WorldGripMesh.Get()!=Body->GetSkeletalMeshAsset())
    {
        PrepareWorldGrip(Body->GetSkeletalMeshAsset());
        if (WorldGripMesh.IsValid()) WrapCork(Body->GetSkeletalMeshAsset()->GetRefSkeleton(),WorldFingerPose);
    }

    // This loop has no gameplay input or catch rewards. All observers sample the same cast.
    const double Age=FMath::Max(0.,ServerElapsed);
    const int32 Cycle=FMath::FloorToInt(Age/32.);
    const float T=float(FMath::Fmod(Age,32.));
    const bool Escape=Cycle%4==3;
    const float Power=.65f+.075f*(Cycle%4);
    const float Flight=1.19f+.13f*Power;
    const float Launch=2.55f;
    const float Release=Launch+.215f;
    const float Splash=Release+Flight;
    const float Bite=15.1f+float(Cycle%3);
    const float Fight=Bite+.68f;
    const float Finish=Fight+9.25f;
    const float End=Finish+(Escape ? 1.12f:3.25f);
    auto CrossedAt=[&](float Point)
    {
        const double Time=Cycle*32.+Point;
        return LastDockClock>=0. && Age-LastDockClock<.25 && LastDockClock<Time && Age>=Time;
    };
    const FTransform Frame=GetOwner()->GetActorTransform();
    auto Local=[&](double X,double Y,double Z){return Frame.TransformPosition(FVector(X,Y,Z));};
    // Pier deck datum is -675 cm. The lake is -760 cm. Actor origin is the capsule centre.
    const FVector Target=Local(790.+Power*410.,45.*FMath::Sin(Cycle*1.7f),-173.);
    const FVector Start=Local(166.,5.,118.);
    const float Tween=FMath::Clamp((T-Release)/Flight,0.f,1.f);
    const float Water=T-Splash;
    const float Reel=T-Fight;
    const float Land=T-Finish;
    const float Line=Ease(Reel,0.f,9.25f);
    const float Wave=FMath::Sin(T*2.6f);
    const float Pull=FMath::Sin(Reel*2.22f);
    const FVector Surface=Target+FVector(0.,0.,1.6*Wave);
    const FVector Near=Local(163.,-10.,-173.);
    const FVector Raised=Local(128.+5.*Wave,-18.+8.*FMath::Sin(T*4.4f),21.+4.*Wave);
    FFishingNetState V;
    V.FishScale=.82f+.045f*(Cycle%3);
    V.FishYawDeg=Frame.Rotator().Yaw+180.f;
    V.CastPower=uint8(Power*255.f);
    V.BobberPos=Surface;
    V.FishPos=Surface-FVector(0.,0.,17.);
    float PhaseT=0.f;
    bFishApproachingBobber=false;
    FishPitchDeg=FishRollDeg=0.f;
    if (T<1.35f || T>=End)
    {
        V.Phase=EFishingPhase::Ready;
        PhaseT=T<1.35f ? T:T-End;
    }
    else if (T<Launch)
    {
        V.Phase=EFishingPhase::ChargingCast;
        PhaseT=T-1.35f;
        V.CastPower=uint8(Power*255.f*Ease(PhaseT,0.f,1.2f));
        V.RodBendPitchDeg=2.3f*PhaseT;
    }
    else if (T<Splash)
    {
        V.Phase=EFishingPhase::Casting;
        PhaseT=T-Launch;
        V.BobberPos=FMath::Lerp(Start,Target,Tween)+FVector(0.,0.,510.*Tween*(1.-Tween));
        const float Force=FMath::Lerp(.55f,1.f,Power);
        const float U=FMath::Clamp((PhaseT-.085f)/.130f,0.f,1.f);
        const float Lag=FMath::Lerp(-34.f-50.f*Force,46.f*Force,FMath::Pow(U,2.2f));
        V.RodBendPitchDeg=PhaseT<.215f ? Lag : FMath::Lerp(46.f*Force,7.f,Ease(PhaseT,.215f,.86f));
    }
    else if (T<Bite)
    {
        V.Phase=EFishingPhase::WaitingBite;
        PhaseT=Water;
        const float Flick=T-Splash-4.65f;
        if (Flick>=0.f && Flick<.42f) V.FlickCentis=int8((Cycle%2 ? -1:1)*(1+Centis(Flick)));
        bFishApproachingBobber=T>Bite-2.25f;
        V.FishPos=Surface+Frame.TransformVectorNoScale(FVector(150.*Ease(Bite-T,0.f,2.25f),12.*Wave,-18.));
    }
    else if (T<Fight)
    {
        V.Phase=EFishingPhase::BiteWindow;
        PhaseT=T-Bite;
        V.BobberPos=Surface-FVector(0.,0.,9.*Ease(PhaseT,0.f,.12f));
        V.RodBendPitchDeg=6.f*Ease(PhaseT,0.f,.15f);
    }
    else if (T<Finish)
    {
        V.Phase=EFishingPhase::Fighting;
        PhaseT=Reel;
        const float Jump=FMath::Clamp((Reel-3.23f)/.8f,0.f,1.f);
        const bool Air=Jump>0.f && Jump<1.f;
        const bool Wind=!Air && Reel>.43f && (Pull<.6f || Reel>6.f);
        V.FightBehavior=Air ? EFishFightBehavior::AirLeap:Wind ? EFishFightBehavior::TiredRest:EFishFightBehavior::BurstRun;
        const FVector P=FMath::Lerp(Target,Near,Line)+Frame.TransformVectorNoScale(
            FVector(0.,68.*Pull*FMath::Sin(PI*Line),255.*Jump*(1.-Jump)));
        V.FishPos=P-FVector(0.,0.,16.);
        V.BobberPos=P-FVector(0.,0.,8.);
        V.Flags=Wind ? 3:Air ? 8:0;
        V.Tension01=FMath::Clamp(.54f+.26f*Pull+(Air?.11f:0.f),.1f,.94f);
        V.RodBendPitchDeg=7.f+V.Tension01*17.f;
        V.RodBendYawDeg=Pull*8.5f;
        V.ReelSpinRateDegS=Wind ? 385.f:-48.f;
        FishPitchDeg=Air ? 42.f*(1.f-Jump*2.f):5.f*Wave;
    }
    else if (Escape)
    {
        V.Phase=EFishingPhase::FailRecover;
        PhaseT=Land;
        V.Flags=Land>.2f && Land<.84f ? 17:16;
        V.ReelSpinRateDegS=(V.Flags&1u) ? 485.f:0.f;
        V.BobberPos=FMath::Lerp(Near,Local(203.,-4.,78.),Ease(Land,0.f,1.1f));
        V.RodBendPitchDeg=9.f*FMath::Exp(-4.f*Land)*FMath::Cos(Land*16.f);
    }
    else
    {
        V.Phase=EFishingPhase::CatchReveal;
        PhaseT=Land;
        const FVector Fish=FMath::Lerp(Near-FVector(0.,0.,16.),Raised,Ease(Land,0.f,.86f));
        V.FishPos=Fish;
        V.BobberPos=Fish+FVector(0.,0.,25.+22.*V.FishScale);
        V.RodBendPitchDeg=6.f+1.5f*Wave;
    }
    V.MotionCentis=Centis(PhaseT);
    // Integrate the same analytic spool schedule for a new observer, including reverse drag.
    auto ReelingSeconds=[](float R)
    {
        auto Primitive=[](float S)
        {
            constexpr float Speed=2.22f;
            const float Theta=Speed*S;
            const float Window=FMath::Asin(.6f);
            const float X=FMath::Fmod(Theta,2.f*PI);
            return (FMath::FloorToFloat(Theta/(2.f*PI))*(PI+2.f*Window)+X-
                FMath::Clamp(X-Window,0.f,PI-2.f*Window))/Speed;
        };
        auto Part=[&](float A,float B){return Primitive(FMath::Clamp(R,A,B))-Primitive(A);};
        return Part(.43f,3.23f)+Part(4.03f,6.f)+FMath::Max(0.f,R-6.f);
    };
    const float Run=FMath::Clamp(Reel,0.f,9.25f);
    V.SpoolPhase=Circle(433.f*ReelingSeconds(Run)-48.f*Run+
        (Escape ? 485.f*FMath::Clamp(Land-.2f,0.f,.64f):0.f));
    if (CrossedAt(Launch+.095f))
        PlayCastWhooshAudio(1.0f, .48f, /*bForceWorld3D=*/true);
    if (CrossedAt(Splash)) { PlaySplashAudio(Target,false,.44f,1.f); SpawnWaterRipple(Target,43.f,.65f,FLinearColor::White); }
    if (CrossedAt(Bite) || CrossedAt(Fight+4.03f)) PlaySplashAudio(V.BobberPos,true,.34f,.96f);
    LastDockClock=Age;
    Phase=V.Phase;
    PhaseElapsed=PhaseT;
    TotalClock=T;
    RepState=V;
    UpdateRodAndLineVisuals(Dt,V,false);
    WorldEase=Ease(float(FMath::Min(Age,1.)),0.f,.32f)*(1.f-Ease(RetireAlpha,0.f,1.f));
    if (WorldRodMeshComp) WorldRodMeshComp->SetVisibility(WorldEase>.965f,true);
}
