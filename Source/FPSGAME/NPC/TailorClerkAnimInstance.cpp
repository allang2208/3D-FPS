#include "TailorClerkAnimInstance.h"

#include "ResidentConversation.h"
#include "ResidentGaze.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "TwoBoneIK.h"

namespace
{
struct FTailorFootstep
{
    float Angle = 0.f;
    float Lift = 0.f;

    void Reset()
    {
        Angle = 0.f;
        Lift = 0.f;
    }

    void Swing(float Time, float Begin, float End, float From, float To)
    {
        const float T = FMath::Clamp((Time - Begin) / FMath::Max(End - Begin, SMALL_NUMBER), 0.f, 1.f);
        Angle = FMath::Lerp(From, To, FMath::SmoothStep(0.f, 1.f, T));
        Lift = FMath::Square(FMath::Sin(PI * T)) * FMath::GetMappedRangeValueClamped(
            FVector2D(0., 90.), FVector2D(0., 6.5), FMath::Abs(To - From));
    }
};

void ComputeFootstepSchedule(float TotalAngleDeg, float LinearT, FTailorFootstep OutSteps[2])
{
    const float AbsAngle = FMath::Abs(TotalAngleDeg);
    if (AbsAngle < 3.f || LinearT <= 0.f || LinearT >= 1.f)
    {
        OutSteps[0].Reset();
        OutSteps[1].Reset();
        return;
    }
    const int32 Lead = TotalAngleDeg > 0.f ? 0 : 1; // 0 = right, 1 = left
    if (AbsAngle > 88.f)
    {
        // Graceful 3-contact half-turn so leading boot never crosses over supporting boot
        if (LinearT < 0.5f)
        {
            OutSteps[Lead].Swing(LinearT, 0.f, 0.30f, 0.f, TotalAngleDeg * 0.5f);
        }
        else
        {
            OutSteps[Lead].Swing(LinearT, 0.70f, 1.f, TotalAngleDeg * 0.5f, TotalAngleDeg);
        }
        OutSteps[1 - Lead].Swing(LinearT, 0.30f, 0.70f, 0.f, TotalAngleDeg);
    }
    else
    {
        OutSteps[Lead].Swing(LinearT, 0.f, 0.50f, 0.f, TotalAngleDeg);
        OutSteps[1 - Lead].Swing(LinearT, 0.50f, 1.f, 0.f, TotalAngleDeg);
    }
}

struct FTailorClerkAnimProxy final : public FAnimInstanceProxy
{
    explicit FTailorClerkAnimProxy(UTailorClerkAnimInstance* Owner)
        : FAnimInstanceProxy(Owner)
    {
    }

    static constexpr int32 StateCount = 4;
    static constexpr float GestureFadeInSec = 0.42f;
    static constexpr float GestureFadeOutSec = 0.52f;
    static constexpr float GestureInterruptFadeSec = 0.28f;
    static constexpr float PostConversationReturnDelaySec = 1.9f;

    // Snapshots populated strictly on Game Thread in PreUpdate
    UAnimSequence* Clips[StateCount] = {};
    ETailorClerkAnimState DesiredState = ETailorClerkAnimState::IdlePoise;
    ETailorClerkAnimState StopRestPose = ETailorClerkAnimState::IdlePoise;
    uint32 ArrivalGestureSerial = 0;

    float MoveSpeedCmPerSec = 0.f;
    float FrameWalkDistCm = 0.f;
    float RemainingWalkDistCm = 0.f;
    float SignedTurnSpeedDegPerSec = 0.f;
    float AuthoredWalkLoopDistanceCm = 238.f;
    bool bHasTalker = false;
    bool bWasTalking = false;
    bool bSnapImmediate = false;

    // Base breathing IdlePoise playback
    float PoiseTime = 0.f;

    // Spaced one-shot expressive gesture overlay (IdleWelcome / IdleInspect -> zero robotic endless looping!)
    ETailorClerkAnimState ActiveGesture = ETailorClerkAnimState::IdlePoise;
    ETailorClerkAnimState PendingGesture = ETailorClerkAnimState::IdlePoise;
    float GestureTime = 0.f;
    float GestureAlpha = 0.f;
    float PendingGestureDelaySec = -1.f;
    float RepeatInspectCooldownSec = -1.f;
    uint32 LastConsumedArrivalSerial = 0;

    // Phase-aligned, distance-locked indoor Walk
    float WalkPhase = 0.f;
    float WalkTime = 0.f;
    float WalkWeight = 0.f;
    bool bNextStartRightFoot = false;

    // Smoothed upper-body turn-anticipation lead & subtle accel/decel chest settle
    float SmoothedLeadYawDeg = 0.f;
    float SmoothedSpeedForAccel = 0.f;
    float SmoothedChestPitchDeg = 0.f;

    // Foot-planted Two-Bone IK turn state (Conversation turn OR Patrol in-place pivot!)
    float ConvTurnStartYaw = 0.f;
    float ConvTurnAngle = 0.f;
    float ConvTurnElapsed = 0.f;
    float ConvTurnDuration = 0.f;
    float ConvTurnBodyTravel = 0.f;
    float PostConversationIdleSec = 0.f;

    bool bActiveIKTurn = false;
    float ActiveIKBodyTravel = 0.f;
    float ActiveIKWeight = 0.f;
    FTailorFootstep ActiveSteps[2];

    FResidentGaze Gaze;

    UAnimSequence* ResolveClip(ETailorClerkAnimState State) const
    {
        const int32 Idx = static_cast<int32>(State);
        if (Idx >= 0 && Idx < StateCount && Clips[Idx])
        {
            return Clips[Idx];
        }
        return Clips[static_cast<int32>(ETailorClerkAnimState::IdlePoise)];
    }

    static const APlayerController* FindAmbientGuest(const USkeletalMeshComponent& Body, float RadiusCm)
    {
        const UWorld* World = Body.GetWorld();
        const AActor* Owner = Body.GetOwner();
        if (!World || !Owner) return nullptr;

        const FVector ClerkLoc = Owner->GetActorLocation();
        // Component +Y is the clerk's true visual front (accounts for conversation body yaw as well!)
        const FVector FrontDir = Body.GetComponentTransform().GetUnitAxis(EAxis::Y).GetSafeNormal2D();
        const float RadiusSq = FMath::Square(RadiusCm);

        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            const APlayerController* PC = It->Get();
            if (!IsValid(PC) || !PC->IsLocalController()) continue;
            const APawn* Pawn = PC->GetPawn();
            if (!IsValid(Pawn)) continue;

            const FVector Delta = Pawn->GetActorLocation() - ClerkLoc;
            if (FMath::Abs(Delta.Z) > 155.0) continue;
            const double DistSq2D = Delta.SizeSquared2D();
            if (DistSq2D > RadiusSq || DistSq2D < 144.0) continue;

            const FVector Dir2D = FVector(Delta.X, Delta.Y, 0.0).GetSafeNormal();
            if (FVector::DotProduct(Dir2D, FrontDir) > 0.18)
            {
                return PC;
            }
        }
        return nullptr;
    }

    void BeginConversationFootTurn(const USkeletalMeshComponent& Body, float GoalRelYaw)
    {
        ConvTurnStartYaw = Body.GetRelativeRotation().Yaw;
        ConvTurnAngle = FMath::FindDeltaAngleDegrees(ConvTurnStartYaw, GoalRelYaw);
        if (FMath::Abs(ConvTurnAngle) < 3.5f)
        {
            ConvTurnAngle = 0.f;
            ConvTurnDuration = 0.f;
            return;
        }
        // Unhurried, feminine foot-planted turn timing (0.24 s small turn -> 0.62 s half-turn)
        ConvTurnDuration = FMath::GetMappedRangeValueClamped(FVector2D(0., 180.), FVector2D(0.24, 0.62), FMath::Abs(ConvTurnAngle));
        ConvTurnElapsed = 0.f;
        ConvTurnBodyTravel = 0.f;
    }

    void AdvanceConversationTurn(USkeletalMeshComponent& Body, const APlayerController* Viewer, bool bMoving, float DeltaSeconds)
    {
        if (bMoving)
        {
            // While walking, gently square local mesh yaw back to RestYaw without snapping
            ConvTurnDuration = 0.f;
            ConvTurnAngle = 0.f;
            PostConversationIdleSec = 0.f;
            const float CurYaw = Body.GetRelativeRotation().Yaw;
            const float Err = FMath::FindDeltaAngleDegrees(CurYaw, FResidentConversationFacing::RestYaw);
            if (FMath::Abs(Err) > 0.25f)
            {
                const float Step = FMath::Clamp(DeltaSeconds, 0.f, 0.1f) * 210.f;
                Body.SetRelativeRotation(FRotator(0., CurYaw + FMath::Clamp(Err, -Step, Step), 0.));
            }
            return;
        }

        const APawn* Guest = (Viewer && Viewer->IsLocalController() && Viewer->GetWorld() == Body.GetWorld())
            ? Viewer->GetPawn() : nullptr;

        if (ConvTurnDuration <= 0.f)
        {
            if (Guest && Body.GetOwner())
            {
                PostConversationIdleSec = 0.f;
                const FVector Towards = Guest->GetActorLocation() - Body.GetComponentLocation();
                if (Towards.SizeSquared2D() > UE_KINDA_SMALL_NUMBER)
                {
                    const FVector ParentDir = Body.GetAttachParent()
                        ? Body.GetAttachParent()->GetSocketTransform(Body.GetAttachSocketName()).InverseTransformVectorNoScale(Towards)
                        : Towards;
                    const float Goal = ParentDir.Rotation().Yaw + FResidentConversationFacing::RestYaw;
                    BeginConversationFootTurn(Body, Goal);
                }
            }
            else
            {
                const float RestErr = FMath::Abs(FMath::FindDeltaAngleDegrees(Body.GetRelativeRotation().Yaw, FResidentConversationFacing::RestYaw));
                if (RestErr >= 3.5f)
                {
                    PostConversationIdleSec += FMath::Max(DeltaSeconds, 0.f);
                    if (PostConversationIdleSec >= PostConversationReturnDelaySec)
                    {
                        BeginConversationFootTurn(Body, FResidentConversationFacing::RestYaw);
                        PostConversationIdleSec = 0.f;
                    }
                }
                else
                {
                    PostConversationIdleSec = 0.f;
                }
            }
            if (ConvTurnDuration <= 0.f) return;
        }

        ConvTurnElapsed += FMath::Max(DeltaSeconds, 0.f);
        const float T = FMath::Min(ConvTurnElapsed / ConvTurnDuration, 1.f);
        ConvTurnBodyTravel = ConvTurnAngle * FMath::SmoothStep(0.f, 1.f, T);
        Body.SetRelativeRotation(FRotator(0., ConvTurnStartYaw + ConvTurnBodyTravel, 0.));
        if (T >= 1.f)
        {
            ConvTurnDuration = 0.f;
            ConvTurnAngle = 0.f;
            ConvTurnBodyTravel = 0.f;
        }
    }

    virtual void PreUpdate(UAnimInstance* InInstance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(InInstance, DeltaSeconds);
        auto* Owner = Cast<UTailorClerkAnimInstance>(InInstance);
        if (!Owner) return;

        Clips[static_cast<int32>(ETailorClerkAnimState::IdlePoise)] = Owner->IdlePoiseClip;
        Clips[static_cast<int32>(ETailorClerkAnimState::IdleInspect)] = Owner->IdleInspectClip;
        Clips[static_cast<int32>(ETailorClerkAnimState::IdleWelcome)] = Owner->IdleWelcomeClip;
        Clips[static_cast<int32>(ETailorClerkAnimState::Walk)] = Owner->WalkClip;

        DesiredState = Owner->DesiredState;
        StopRestPose = Owner->StopRestPose;
        ArrivalGestureSerial = Owner->ArrivalGestureSerial;

        MoveSpeedCmPerSec = Owner->MoveSpeedCmPerSec;
        FrameWalkDistCm = Owner->WalkDistanceDeltaCm;
        Owner->WalkDistanceDeltaCm = 0.f;
        RemainingWalkDistCm = Owner->RemainingWalkDistCm;
        SignedTurnSpeedDegPerSec = Owner->SignedTurnSpeedDegPerSec;
        AuthoredWalkLoopDistanceCm = FMath::Max(40.f, Owner->AuthoredWalkLoopDistanceCm);

        const APlayerController* ConvViewer = Owner->ConversationPlayer.Get();
        bHasTalker = (ConvViewer && ConvViewer->IsLocalController() && ConvViewer->GetPawn() != nullptr);
        bSnapImmediate = Owner->bSnapImmediate;
        Owner->bSnapImmediate = false;

        // Snapshot patrol in-place pivot state (no hard Speed cutoff — ActiveIKWeight fades out smoothly as WalkWeight rises!)
        const bool bPatrolPivot = Owner->bPatrolPivotActive && !bHasTalker;
        const float PatrolAngle = Owner->PatrolPivotAngleDeg;
        const float PatrolAlpha = FMath::Clamp(Owner->PatrolPivotAlpha, 0.f, 1.f);
        const float PatrolTravel = Owner->PatrolPivotBodyTravelDeg;

        if (USkeletalMeshComponent* Body = Owner->GetSkelMeshComponent())
        {
            AdvanceConversationTurn(*Body, bHasTalker ? ConvViewer : nullptr, MoveSpeedCmPerSec > 4.f, DeltaSeconds);

            // Decide active foot-planted Two-Bone IK stepping (Conversation turn takes priority over patrol pivot!)
            float TargetIKWeight = 0.f;
            if (ConvTurnDuration > 0.f && FMath::Abs(ConvTurnAngle) >= 3.5f)
            {
                const float T = FMath::Clamp(ConvTurnElapsed / ConvTurnDuration, 0.f, 1.f);
                bActiveIKTurn = true;
                ActiveIKBodyTravel = ConvTurnBodyTravel;
                TargetIKWeight = 1.f;
                ComputeFootstepSchedule(ConvTurnAngle, T, ActiveSteps);
            }
            else if (bPatrolPivot && FMath::Abs(PatrolAngle) >= 5.f && PatrolAlpha > 0.001f && PatrolAlpha < 0.999f)
            {
                bActiveIKTurn = true;
                ActiveIKBodyTravel = PatrolTravel;
                TargetIKWeight = FMath::Clamp(1.f - WalkWeight * 3.0f, 0.f, 1.f);
                ComputeFootstepSchedule(PatrolAngle, PatrolAlpha, ActiveSteps);
            }
            else
            {
                bActiveIKTurn = false;
                TargetIKWeight = 0.f;
            }
            const float SafeDt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
            ActiveIKWeight = FMath::FInterpTo(ActiveIKWeight, TargetIKWeight, SafeDt, 14.f);
            if (!bActiveIKTurn && ActiveIKWeight < 0.01f)
            {
                ActiveIKWeight = 0.f;
                ActiveSteps[0].Reset();
                ActiveSteps[1].Reset();
            }

            // Live Gaze: full tracking during conversation, warm ambient glance at nearby browsing customers!
            const APlayerController* GazeViewer = bHasTalker
                ? ConvViewer
                : FindAmbientGuest(*Body, Owner->AmbientGazeRadiusCm);
            Gaze.UpdateTarget(*Body, GazeViewer, DeltaSeconds);
        }
    }

    virtual void Update(float DeltaSeconds) override
    {
        const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);

        // 1. Always advance calm native 342-bone IdlePoise breathing base loop seamlessly
        if (UAnimSequence* PoiseClip = Clips[static_cast<int32>(ETailorClerkAnimState::IdlePoise)])
        {
            const float Len = FMath::Max(PoiseClip->GetPlayLength(), SMALL_NUMBER);
            PoiseTime = FMath::Fmod(PoiseTime + Dt, Len);
            if (PoiseTime < 0.f) PoiseTime += Len;
        }

        if (bSnapImmediate)
        {
            ActiveGesture = ETailorClerkAnimState::IdlePoise;
            PendingGesture = ETailorClerkAnimState::IdlePoise;
            GestureAlpha = 0.f;
            GestureTime = 0.f;
            PendingGestureDelaySec = -1.f;
            RepeatInspectCooldownSec = -1.f;
            LastConsumedArrivalSerial = ArrivalGestureSerial;
            WalkWeight = 0.f;
            WalkPhase = 0.f;
            bSnapImmediate = false;
        }

        // 2. Smooth Walk weight + phase-aligned neutral passing start + exact 1:1 floor distance lock!
        UAnimSequence* WalkClip = Clips[static_cast<int32>(ETailorClerkAnimState::Walk)];
        if (WalkClip)
        {
            const float WalkLen = FMath::Max(WalkClip->GetPlayLength(), SMALL_NUMBER);
            float TargetWalkWeight = 0.f;
            if (!bHasTalker && MoveSpeedCmPerSec > 2.5f)
            {
                TargetWalkWeight = FMath::Clamp(MoveSpeedCmPerSec / 56.f, 0.f, 1.f);
            }

            // Starting from idle -> snap WalkPhase to neutral passing stance (0.0 or 0.5) so first step is 100% seamless!
            if (WalkWeight < 0.015f && TargetWalkWeight > 0.05f)
            {
                WalkPhase = bNextStartRightFoot ? 0.5f : 0.0f;
                bNextStartRightFoot = !bNextStartRightFoot;
            }

            const float InterpRate = (TargetWalkWeight > WalkWeight) ? 6.8f : 5.2f;
            WalkWeight = FMath::FInterpTo(WalkWeight, TargetWalkWeight, Dt, InterpRate);
            if (WalkWeight < 0.002f && TargetWalkWeight == 0.f)
            {
                WalkWeight = 0.f;
            }

            if (FrameWalkDistCm > SMALL_NUMBER)
            {
                WalkPhase = FMath::Fmod(WalkPhase + FrameWalkDistCm / AuthoredWalkLoopDistanceCm, 1.f);
                if (WalkPhase < 0.f) WalkPhase += 1.f;
            }
            WalkTime = WalkPhase * WalkLen;
        }
        else
        {
            WalkWeight = 0.f;
        }

        // 3. Spaced One-Shot Expressive Gesture State Machine (eliminates endless 4s robotic looping!)
        const bool bTalkJustStarted = bHasTalker && !bWasTalking;
        bWasTalking = bHasTalker;

        if (bTalkJustStarted)
        {
            // Play ONE warm hospitality welcome wave on greeting, then settle into attentive listening poise!
            ActiveGesture = ETailorClerkAnimState::IdleWelcome;
            GestureTime = 0.f;
            PendingGesture = ETailorClerkAnimState::IdlePoise;
            PendingGestureDelaySec = -1.f;
            RepeatInspectCooldownSec = -1.f;
        }
        else if (!bHasTalker && ArrivalGestureSerial != LastConsumedArrivalSerial)
        {
            LastConsumedArrivalSerial = ArrivalGestureSerial;
            if (StopRestPose == ETailorClerkAnimState::IdleWelcome || StopRestPose == ETailorClerkAnimState::IdleInspect)
            {
                PendingGesture = StopRestPose;
                // Natural breath/settle pause before lifting hand to welcome or inspect fabric
                PendingGestureDelaySec = (StopRestPose == ETailorClerkAnimState::IdleWelcome) ? 0.35f : 0.65f;
                RepeatInspectCooldownSec = -1.f;
            }
            else
            {
                PendingGesture = ETailorClerkAnimState::IdlePoise;
                PendingGestureDelaySec = -1.f;
                RepeatInspectCooldownSec = -1.f;
            }
        }

        // Cancel or fade gestures softly when walking or executing a large turn
        const bool bBusyMoving = (WalkWeight > 0.10f) || (MoveSpeedCmPerSec > 6.f);
        if (bBusyMoving)
        {
            PendingGesture = ETailorClerkAnimState::IdlePoise;
            PendingGestureDelaySec = -1.f;
            RepeatInspectCooldownSec = -1.f;
            GestureAlpha = FMath::FInterpConstantTo(GestureAlpha, 0.f, Dt, 1.f / GestureInterruptFadeSec);
            if (GestureAlpha <= KINDA_SMALL_NUMBER)
            {
                ActiveGesture = ETailorClerkAnimState::IdlePoise;
                GestureTime = 0.f;
            }
        }
        else
        {
            // Trigger delayed arrival gesture once she has settled facing the display
            if (PendingGesture != ETailorClerkAnimState::IdlePoise && PendingGestureDelaySec >= 0.f)
            {
                if (!bActiveIKTurn)
                {
                    PendingGestureDelaySec -= Dt;
                    if (PendingGestureDelaySec <= 0.f && GestureAlpha <= 0.05f)
                    {
                        ActiveGesture = PendingGesture;
                        GestureTime = 0.f;
                        PendingGesture = ETailorClerkAnimState::IdlePoise;
                        PendingGestureDelaySec = -1.f;
                    }
                }
            }
            else if (!bHasTalker && ActiveGesture == ETailorClerkAnimState::IdlePoise
                     && StopRestPose == ETailorClerkAnimState::IdleInspect && RepeatInspectCooldownSec > 0.f)
            {
                // Spaced natural re-inspection only after 5.5 s of calm breathing poise
                RepeatInspectCooldownSec -= Dt;
                if (RepeatInspectCooldownSec <= 0.f && !bActiveIKTurn)
                {
                    ActiveGesture = ETailorClerkAnimState::IdleInspect;
                    GestureTime = 0.f;
                    RepeatInspectCooldownSec = -1.f;
                }
            }

            if (ActiveGesture != ETailorClerkAnimState::IdlePoise)
            {
                if (UAnimSequence* GClip = ResolveClip(ActiveGesture))
                {
                    const float GLen = FMath::Max(GClip->GetPlayLength(), 0.25f);
                    GestureTime += Dt;
                    if (GestureTime >= GLen)
                    {
                        // One-shot finished cleanly -> rest in calm IdlePoise!
                        const ETailorClerkAnimState Finished = ActiveGesture;
                        ActiveGesture = ETailorClerkAnimState::IdlePoise;
                        GestureTime = 0.f;
                        GestureAlpha = 0.f;
                        if (Finished == ETailorClerkAnimState::IdleInspect && !bHasTalker)
                        {
                            RepeatInspectCooldownSec = 5.5f;
                        }
                    }
                    else
                    {
                        const float InW = FMath::Clamp(GestureTime / GestureFadeInSec, 0.f, 1.f);
                        const float OutW = FMath::Clamp((GLen - GestureTime) / GestureFadeOutSec, 0.f, 1.f);
                        const float DesiredGAlpha = FMath::Min(InW, OutW);
                        GestureAlpha = FMath::FInterpConstantTo(GestureAlpha, DesiredGAlpha, Dt, 1.f / GestureInterruptFadeSec);
                    }
                }
            }
            else
            {
                GestureAlpha = FMath::FInterpConstantTo(GestureAlpha, 0.f, Dt, 1.f / GestureInterruptFadeSec);
            }
        }

        // 4. Organic upper-body turn-anticipation lead & subtle accel/decel chest momentum
        float TurnRateForLead = SignedTurnSpeedDegPerSec;
        if (ConvTurnDuration > 0.f)
        {
            const float T = FMath::Clamp(ConvTurnElapsed / ConvTurnDuration, 0.f, 1.f);
            // SmoothStep derivative 6*t*(1-t) peaks mid-turn, tapers softly to 0 at start & end
            TurnRateForLead = (ConvTurnAngle / ConvTurnDuration) * (6.f * T * (1.f - T));
        }
        const float TargetLeadYaw = FMath::Clamp(TurnRateForLead * 0.085f, -13.f, 13.f);
        SmoothedLeadYawDeg = FMath::FInterpTo(SmoothedLeadYawDeg, TargetLeadYaw, Dt, 7.5f);

        const float Accel = (Dt > SMALL_NUMBER) ? (MoveSpeedCmPerSec - SmoothedSpeedForAccel) / Dt : 0.f;
        SmoothedSpeedForAccel = FMath::FInterpTo(SmoothedSpeedForAccel, MoveSpeedCmPerSec, Dt, 8.f);
        // Gentle forward lean when accelerating into a stroll, subtle poised upright settle on stop!
        const float TargetChestPitch = FMath::Clamp(Accel * 0.016f, -2.2f, 2.6f);
        SmoothedChestPitchDeg = FMath::FInterpTo(SmoothedChestPitchDeg, TargetChestPitch, Dt, 6.5f);
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        UAnimSequence* PoiseClip = Clips[static_cast<int32>(ETailorClerkAnimState::IdlePoise)];
        UAnimSequence* WalkClip = Clips[static_cast<int32>(ETailorClerkAnimState::Walk)];
        if (!PoiseClip)
        {
            Output.ResetToRefPose();
            return true;
        }

        const float SmoothWalk = FMath::SmoothStep(0.f, 1.f, WalkWeight);
        FAnimationPoseData ResultData(Output);

        if (WalkClip && SmoothWalk >= 0.999f)
        {
            WalkClip->GetAnimationPose(ResultData, FAnimExtractContext(double(WalkTime), false, {}, true));
        }
        else
        {
            // 1. Calm native 342-bone IdlePoise base
            PoiseClip->GetAnimationPose(ResultData, FAnimExtractContext(double(PoiseTime), false, {}, true));

            // 2. Smooth one-shot expressive gesture overlay (Welcome / Inspect)
            if (ActiveGesture != ETailorClerkAnimState::IdlePoise && GestureAlpha > ZERO_ANIMWEIGHT_THRESH)
            {
                if (UAnimSequence* GClip = ResolveClip(ActiveGesture))
                {
                    const float SmoothG = FMath::SmoothStep(0.f, 1.f, GestureAlpha);
                    if (SmoothG >= 1.f - ZERO_ANIMWEIGHT_THRESH)
                    {
                        GClip->GetAnimationPose(ResultData, FAnimExtractContext(double(GestureTime), false, {}, false));
                    }
                    else
                    {
                        FPoseContext GCtx(Output);
                        FAnimationPoseData GData(GCtx);
                        GClip->GetAnimationPose(GData, FAnimExtractContext(double(GestureTime), false, {}, false));
                        FAnimationRuntime::BlendTwoPosesTogetherInPlace(ResultData, GData, 1.f - SmoothG);
                    }
                }
            }

            // 3. Smooth phase-aligned Walk cross-fade
            if (WalkClip && SmoothWalk > 0.001f)
            {
                FPoseContext WalkCtx(Output);
                FAnimationPoseData WalkData(WalkCtx);
                WalkClip->GetAnimationPose(WalkData, FAnimExtractContext(double(WalkTime), false, {}, true));
                FAnimationRuntime::BlendTwoPosesTogetherInPlace(ResultData, WalkData, 1.f - SmoothWalk);
            }
        }

        // 4. Real Two-Bone IK Foot-Planted Stepping during conversation & patrol in-place turns!
        if (ActiveIKWeight > 0.02f)
        {
            ApplyFootsteps(Output, ActiveIKWeight);
        }

        // 5. Subtle organic upper-body turn lead & acceleration poise (breaks mechanical rigidity!)
        if (FMath::Abs(SmoothedLeadYawDeg) > 0.15f || FMath::Abs(SmoothedChestPitchDeg) > 0.08f)
        {
            ApplyUpperBodyDynamics(Output);
        }

        // 6. Live Head/Neck Gaze (always active — even smoothly attenuated during walking, zero snap!)
        if (Gaze.IsActive())
        {
            Gaze.Apply(Output, false);
        }
        return true;
    }

    void ApplyUpperBodyDynamics(FPoseContext& Output) const
    {
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        const auto Compact = [&Bones](FName Name)
        {
            const int32 Idx = Bones.GetPoseBoneIndexForBoneName(Name);
            return Idx == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Idx));
        };

        struct FBoneShare { FName Name; float YawShare; float PitchShare; };
        static const FBoneShare Shares[] = {
            {TEXT("spine_02"), 0.18f, 0.35f},
            {TEXT("spine_03"), 0.24f, 0.40f},
            {TEXT("spine_04"), 0.22f, 0.25f},
            {TEXT("neck_01"),  0.18f, 0.00f},
            {TEXT("head"),     0.18f, 0.00f},
        };

        FCSPose<FCompactPose> Pose;
        Pose.InitPose(Output.Pose);
        for (const FBoneShare& S : Shares)
        {
            const FCompactPoseBoneIndex Idx = Compact(S.Name);
            if (Idx == INDEX_NONE) continue;
            const float YawRad = FMath::DegreesToRadians(SmoothedLeadYawDeg * S.YawShare);
            // In component space (+Y forward, +X right/left, +Z up), pitch forward rotates around +X
            const float PitchRad = FMath::DegreesToRadians(SmoothedChestPitchDeg * S.PitchShare);
            const FQuat Delta = FQuat(FVector::UpVector, YawRad) * FQuat(FVector::ForwardVector, -PitchRad);
            FTransform T = Pose.GetComponentSpaceTransform(Idx);
            T.SetRotation((Delta * T.GetRotation()).GetNormalized());
            TArray<FBoneTransform, TInlineAllocator<1>> Change;
            Change.Emplace(Idx, T);
            Pose.LocalBlendCSBoneTransforms(Change, 1.f);
        }
        FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Pose, Output.Pose);
    }

    void ApplyFootsteps(FPoseContext& Output, float BlendAlpha) const
    {
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        const auto Compact = [&Bones](FName Name)
        {
            const int32 Idx = Bones.GetPoseBoneIndexForBoneName(Name);
            return Idx == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Idx));
        };
        static const FName PelvisName(TEXT("pelvis")), RightFoot(TEXT("foot_r")), LeftFoot(TEXT("foot_l"));
        const FCompactPoseBoneIndex Pelvis = Compact(PelvisName);
        const FCompactPoseBoneIndex Feet[] = { Compact(RightFoot), Compact(LeftFoot) };
        if (Pelvis == INDEX_NONE || Feet[0] == INDEX_NONE || Feet[1] == INDEX_NONE) return;

        FCSPose<FCompactPose> Pose;
        Pose.InitPose(Output.Pose);
        FTransform Target[2];
        FVector KneeDirection[2];
        FCompactPoseBoneIndex Thigh[2], Calf[2];

        for (int32 I = 0; I < 2; ++I)
        {
            Calf[I] = Bones.GetParentBoneIndex(Feet[I]);
            if (Calf[I] == INDEX_NONE) return;
            Thigh[I] = Bones.GetParentBoneIndex(Calf[I]);
            if (Thigh[I] == INDEX_NONE) return;

            const FTransform& Ankle = Pose.GetComponentSpaceTransform(Feet[I]);
            const FVector Hip = Pose.GetComponentSpaceTransform(Thigh[I]).GetLocation();
            const FVector Knee = Pose.GetComponentSpaceTransform(Calf[I]).GetLocation();
            const FVector Axis = (Ankle.GetLocation() - Hip).GetSafeNormal();
            const float LocalYaw = (ActiveSteps[I].Angle - ActiveIKBodyTravel) * BlendAlpha;
            const FQuat FootTurn(FVector::UpVector, FMath::DegreesToRadians(LocalYaw));
            Target[I] = Ankle;
            Target[I].SetRotation((FootTurn * Ankle.GetRotation()).GetNormalized());
            Target[I].SetLocation(FootTurn.RotateVector(Ankle.GetLocation()) + FVector(0., 0., ActiveSteps[I].Lift * BlendAlpha));
            FVector Bend = FVector::VectorPlaneProject(Knee - Hip, Axis);
            if (!Bend.Normalize()) Bend = FVector::RightVector;
            KneeDirection[I] = FQuat(FVector::UpVector, FMath::DegreesToRadians(0.4f * LocalYaw)).RotateVector(Bend);
        }

        const int32 Planted = ActiveSteps[0].Lift > ActiveSteps[1].Lift ? 1 : 0;
        const float Weight = (FMath::Max(ActiveSteps[0].Lift, ActiveSteps[1].Lift) / 6.5f) * BlendAlpha;
        FTransform Hips = Pose.GetComponentSpaceTransform(Pelvis);
        const FVector ToSupport = (Target[Planted].GetLocation() - Hips.GetLocation()).GetSafeNormal2D();
        FVector Shift = Weight * (1.8f * ToSupport - FVector(0., 0., 0.9f));

        for (int32 I = 0; I < 2; ++I)
        {
            const FVector H = Pose.GetComponentSpaceTransform(Thigh[I]).GetLocation();
            const FVector K = Pose.GetComponentSpaceTransform(Calf[I]).GetLocation();
            const FVector F = Pose.GetComponentSpaceTransform(Feet[I]).GetLocation();
            const double Reach = FMath::Max(FVector::Distance(H, F), 0.994 * (FVector::Distance(H, K) + FVector::Distance(K, F)));
            const FVector Span = H + Shift - Target[I].GetLocation();
            const double Height = FMath::Sqrt(FMath::Max(0., Reach * Reach - Span.SizeSquared2D()));
            Shift.Z -= FMath::Max(0., Span.Z - Height);
        }
        Hips.AddToTranslation(Shift);
        TArray<FBoneTransform, TInlineAllocator<1>> PelvicChange;
        PelvicChange.Emplace(Pelvis, Hips);
        Pose.LocalBlendCSBoneTransforms(PelvicChange, 1.f);

        for (int32 I = 0; I < 2; ++I)
        {
            FTransform Hip = Pose.GetComponentSpaceTransform(Thigh[I]);
            FTransform Knee = Pose.GetComponentSpaceTransform(Calf[I]);
            FTransform Ankle = Pose.GetComponentSpaceTransform(Feet[I]);
            const FVector Pole = Hip.GetLocation() + KneeDirection[I] * 80.;
            AnimationCore::SolveTwoBoneIK(Hip, Knee, Ankle, Pole, Target[I].GetLocation(), false, 1., 1.);
            Ankle.SetRotation(Target[I].GetRotation());
            TArray<FBoneTransform, TInlineAllocator<3>> Leg;
            Leg.Emplace(Thigh[I], Hip);
            Leg.Emplace(Calf[I], Knee);
            Leg.Emplace(Feet[I], Ankle);
            Pose.LocalBlendCSBoneTransforms(Leg, 1.f);
        }
        FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Pose, Output.Pose);
    }
};
}

FAnimInstanceProxy* UTailorClerkAnimInstance::CreateAnimInstanceProxy()
{
    return new FTailorClerkAnimProxy(this);
}
