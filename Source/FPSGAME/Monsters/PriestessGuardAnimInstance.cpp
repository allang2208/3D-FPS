#include "PriestessGuardAnimInstance.h"
#include "PriestessGuardLord.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "BoneContainer.h"

struct FPriestessGuardProxy final : FAnimInstanceProxy
{
    using EMotion = EPriestessMotion;
    explicit FPriestessGuardProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

    EMotion Active = EMotion::Idle;
    EMotion Gait = EMotion::Idle;
    uint16 Serial = 0;
    UAnimSequence* Current = nullptr; // Held by the guard's Clips array.
    float Time = 0.f, BlendTime = 0.f, BlendLength = 0.f;
    bool bCapture = false;
    TArray<FTransform> VisiblePose, FromPose;
    uint32 BoneSerial = 0;

    static EMotion Link(EMotion From, EMotion To)
    {
        if (From == EMotion::Walk && To == EMotion::Idle) return EMotion::WalkToIdle;
        if (From == EMotion::Idle && To == EMotion::Walk) return EMotion::IdleToWalk;
        if (From == EMotion::Walk && To == EMotion::Run) return EMotion::WalkToRun;
        if (From == EMotion::Run && To == EMotion::Walk) return EMotion::RunToWalk;
        return To;
    }

    virtual void PreUpdate(UAnimInstance* Instance, float Dt) override
    {
        FAnimInstanceProxy::PreUpdate(Instance, Dt);
        auto* Guard = Cast<APriestessGuardLord>(Instance->TryGetPawnOwner());
        if (!Guard) { Current = nullptr; return; }
        const FPriestessAction& Action = Guard->CurrentAction();
        const bool Restart = Action.Serial != Serial;
        Serial = Action.Serial;
        EMotion Next = Action.Motion;
        float T = Guard->ActionTime();
        const float Speed = Guard->GetVelocity().Size2D();

        if (Next == EMotion::Idle)
        {
            // A change of intent cancels a gait bridge immediately, even halfway through it.
            const EMotion Desired = Speed < (Gait == EMotion::Idle ? 18.f : 8.f) ? EMotion::Idle :
                Speed > (Gait == EMotion::Run ? 215.f : 275.f) ? EMotion::Run : EMotion::Walk;
            const bool Bridge = Active >= EMotion::IdleToWalk && Active <= EMotion::RunToWalk;
            if (Desired != Gait || Restart)
                Next = Link(Active, Desired);
            else if (Bridge && Current && Time + Dt * 1.75f < Current->GetPlayLength())
                Next = Active;
            else
                Next = Desired;
            Gait = Desired;
            const float Rate = Next == EMotion::Walk ? FMath::Clamp(Speed / 103.33f, .55f, 1.55f) :
                Next == EMotion::Run ? FMath::Clamp(Speed / 540.79f, .60f, 1.2f) :
                Next == EMotion::Idle ? 1.f : 1.75f;
            T = (Next == Active && !Restart) ? Time + Dt * Rate : 0.f;
        }
        else if (Next == EMotion::Stun)
        {
            const bool FromHit = Action.bReactionBridge;
            const float In = (FromHit ? 20.f : 14.f) / 60.f;
            if (T < In) Next = FromHit ? EMotion::HitToStun : EMotion::StunIn;
            else T -= In;
        }
        else if (Next == EMotion::Knockdown && Action.bReactionBridge && T < 14.f / 60.f)
            Next = EMotion::StunToDown;

        if (Next != Active || Restart)
        {
            // Capture the *evaluated* pose, including any prior blend. No restart at a nominal guard pose.
            bCapture = true;
            BlendTime = 0.f;
            const bool Attack = Next >= EMotion::Thrust && Next <= EMotion::Whirlwind;
            BlendLength = Attack ? (Next == EMotion::ChargeThrust && Active == EMotion::Run ? .085f : .12f) :
                Active >= EMotion::Thrust && Active <= EMotion::Whirlwind ? .15f : .105f;
            if (Attack && T > .16f) BlendLength = .045f; // late relevancy
            Active = Next;
        }
        BlendTime += Dt;
        Current = Guard->Clip(Active);
        const float End = Current ? FMath::Max(.001f, Current->GetPlayLength()) : .001f;
        const bool Loop = Active <= EMotion::Run || Active == EMotion::Stun;
        Time = Loop ? FMath::Fmod(T, End) : FMath::Min(T, End);
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        if (!Current) { Output.ResetToRefPose(); return true; }
        FAnimationPoseData Data(Output);
        Current->GetAnimationPose(Data, FAnimExtractContext(double(Time), false));
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        const int32 Count = Output.Pose.GetNumBones();
        if (!Count) return true;
        if (Active == EMotion::ChargeThrust || Active == EMotion::Whirlwind)
        {
            // Only translation belongs to the swept capsule. The pelvis carries both turns.
            const FCompactPoseBoneIndex Root(0);
            Output.Pose[Root].SetTranslation(Bones.GetRefPoseTransform(Root).GetTranslation());
        }
        if (BoneSerial != Bones.GetSerialNumber() || VisiblePose.Num() != Count)
        {
            BoneSerial = Bones.GetSerialNumber();
            VisiblePose.SetNum(Count);
            FromPose.Reset();
        }
        else if (bCapture)
            FromPose = VisiblePose;
        bCapture = false;
        const float Alpha = BlendLength > 0.f ? FMath::SmoothStep(0.f, BlendLength, BlendTime) : 1.f;
        const bool Mix = Alpha < 1.f && FromPose.Num() == Count;
        for (int32 I = 0; I < Count; ++I)
        {
            FTransform& Dest = Output.Pose[FCompactPoseBoneIndex(I)];
            if (Mix)
            {
                VisiblePose[I].Blend(FromPose[I], Dest, Alpha);
                Dest = VisiblePose[I];
            }
            else VisiblePose[I] = Dest;
        }
        return true;
    }
};

FAnimInstanceProxy* UPriestessGuardAnimInstance::CreateAnimInstanceProxy() { return new FPriestessGuardProxy(this); }
void UPriestessGuardAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) { delete Proxy; }
