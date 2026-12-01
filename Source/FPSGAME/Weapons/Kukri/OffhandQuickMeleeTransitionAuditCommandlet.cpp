#include "OffhandQuickMeleeTransitionAuditCommandlet.h"
#include "OffhandKukriComponent.h"
#include "OffhandKukriAuthoredPose.h"
#include "OffhandKukriAuthoredStrike.h"
#include "OffhandKukriAuthoredUppercut.h"
#include "OffhandAxeQuickMotion.h"
#include "OffhandQuickClearance.h"
#include "OffhandQuickTransition.h"
#include "KukriArmsMeshComponent.h"
#include "KukriOffhandDraw.h"
#include "KukriRhythm.h"
#include "HatchetPairRhythm.h"
#include "../Staff/StaffOffhandQuickMotion.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    double AngleDeg(const FQuat& A, const FQuat& B)
    {
        return FMath::RadiansToDegrees(A.GetNormalized().AngularDistance(B.GetNormalized()));
    }

    FTransform SocketInCamera(const USkeletalMeshComponent* Mesh, const UCameraComponent* Cam, FName Socket)
    {
        FTransform T = Mesh->GetSocketTransform(Socket).GetRelativeTransform(Cam->GetComponentTransform());
        T.SetScale3D(FVector::OneVector);
        return T;
    }
}

int32 UOffhandQuickMeleeTransitionAuditCommandlet::Main(const FString& Params)
{
    auto* V7Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7"));
    auto* FrostMesh = LoadObject<USkeletalMesh>(nullptr, KukriRhythm::ArmsMesh);
    auto* DualIdle = LoadObject<UAnimSequence>(nullptr, OffhandAxeQuickMotion::IdlePath);
    auto* AxeChop = LoadObject<UAnimSequence>(nullptr, HatchetPairRhythm::Attack3KHClip);
    if (!V7Mesh || !FrostMesh || !DualIdle || !AxeChop)
    {
        UE_LOG(LogTemp, Error, TEXT("OFFHAND_QUICK_AUDIT missing required assets"));
        return 2;
    }

    const auto Init = UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(false)
        .CreateNavigation(false).CreateAISystem(false).ShouldSimulatePhysics(false);
    auto* World = UWorld::CreateWorld(EWorldType::EditorPreview, false, NAME_None, nullptr, true, ERHIFeatureLevel::Num, &Init);
    auto* Owner = World->SpawnActor<AActor>();
    auto* Camera = NewObject<UCameraComponent>(Owner, TEXT("AuditCamera"));
    Owner->AddInstanceComponent(Camera);
    Owner->SetRootComponent(Camera);
    Camera->RegisterComponent();

    auto* V7Arms = NewObject<UOffhandKukriArmsMeshComponent>(Owner, TEXT("AuditV7Arms"));
    Owner->AddInstanceComponent(V7Arms);
    V7Arms->SetupAttachment(Camera);
    V7Arms->SetSkeletalMesh(V7Mesh);
    V7Arms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    V7Arms->RegisterComponent();
    V7Arms->SetComponentTickEnabled(false);

    auto* AxeArms = NewObject<UPistolHatchetArmsMeshComponent>(Owner, TEXT("AuditAxeArms"));
    Owner->AddInstanceComponent(AxeArms);
    AxeArms->SetupAttachment(Camera);
    AxeArms->SetRelativeRotation(FRotator(0, 90, 0));
    AxeArms->bLeftHandOnly = true;
    AxeArms->SetSkeletalMesh(FrostMesh);
    AxeArms->ConfigureCarry();
    AxeArms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    AxeArms->RegisterComponent();
    AxeArms->SetComponentTickEnabled(false);

    auto* StaffArms = NewObject<UKukriArmsMeshComponent>(Owner, TEXT("AuditStaffArms"));
    Owner->AddInstanceComponent(StaffArms);
    StaffArms->SetupAttachment(Camera);
    StaffArms->SetRelativeTransform(FTransform(FRotator(0, 90, 0), OffhandAxeQuickMotion::StaffOffset));
    StaffArms->bLeftHandOnly = true;
    StaffArms->SetSkeletalMesh(FrostMesh);
    StaffArms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    StaffArms->RegisterComponent();
    StaffArms->SetComponentTickEnabled(false);

    TArray<TSharedPtr<FJsonValue>> Rows;
    int32 Failures = 0;
    const auto Check = [&](const FString& CaseName, bool bPass, double Actual, double Limit, const FString& Note = FString())
    {
        auto Obj = MakeShared<FJsonObject>();
        Obj->SetStringField(TEXT("case"), CaseName);
        Obj->SetBoolField(TEXT("pass"), bPass);
        Obj->SetNumberField(TEXT("actual"), Actual);
        Obj->SetNumberField(TEXT("limit"), Limit);
        if (!Note.IsEmpty()) Obj->SetStringField(TEXT("note"), Note);
        Rows.Add(MakeShared<FJsonValueObject>(Obj));
        if (!bPass) ++Failures;
        UE_LOG(LogTemp, Display, TEXT("OFFHAND_QUICK_AUDIT %s %s actual=%.4f limit=%.4f %s"),
            bPass ? TEXT("PASS") : TEXT("FAIL"), *CaseName, Actual, Limit, *Note);
    };

    const float Dt = 1.f / 60.f;
    const FVector DonorRightHip(21.894, 8.746, -10.291);
    const FVector DonorNative = OffhandKukriStrike::Keys[0].Framing.InverseTransformPosition(DonorRightHip);

    auto SampleV7 = [&](float StrikeT, float AimW, const FVector& RightHandCam, bool bDirect = false,
        const UOffhandKukriArmsMeshComponent::FCameraArmPose& Direct = {})
    {
        V7Arms->bUseDirectPose = bDirect;
        V7Arms->DirectPose = Direct;
        V7Arms->StrikeTime = StrikeT;
        V7Arms->UppercutTime = -1.f;
        V7Arms->ShadowStepTime = -1.f;
        V7Arms->DrawTime = -1.f;
        V7Arms->LowerWeight = 0.f;
        V7Arms->AimWeight = AimW;
        V7Arms->RightHandInCamera = RightHandCam;
        V7Arms->PresentationOffset = FVector::ZeroVector;
        V7Arms->TickAnimation(0.f, false);
        V7Arms->RefreshBoneTransforms();
        return SocketInCamera(V7Arms, Camera, TEXT("hand_l"));
    };

    // =========================================================================
    // 1. PISTOL + OFFHAND KUKRI (Hip Idle -> Strike -> Idle & ADS -> Strike & Cancel)
    // =========================================================================
    {
        V7Arms->ClearPoseBlend();
        const FTransform HipIdle = SampleV7(-1.f, 0.f, DonorRightHip);
        // Compare baseline linear frame-1 rotation kick vs smoothed entry
        FVector LinW, LinS, LinP, SmW, SmS, SmP; FQuat LinH, SmH; FTransform LinF, SmF;
        OffhandKukriStrike::SamplePose(Dt, LinW, LinH, LinS, LinP, LinF);
        OffhandQuickTransition::SampleStrikePose(Dt, SmW, SmH, SmS, SmP, SmF);
        const double LegacyFrame1RotDeg = AngleDeg(OffhandKukriStrike::Keys[0].Hand, LinH);

        V7Arms->BeginPoseBlend(OffhandQuickTransition::PistolKukriEntryBlend);
        FTransform Prev = HipIdle;
        double EntryFrame1Cm = 0., EntryFrame1Deg = 0.;
        double ContactErrCm = 999., ExitFrame1Cm = 0., ExitFrame1Deg = 0.;
        const int32 Steps = FMath::CeilToInt(OffhandKukriStrike::Length / Dt);
        for (int32 F = 1; F <= Steps; ++F)
        {
            const float T = FMath::Min(F * Dt, OffhandKukriStrike::Length);
            V7Arms->AdvancePoseBlend(Dt);
            FVector W, S, P; FQuat H; FTransform Fr;
            OffhandQuickTransition::SampleStrikePose(T, W, H, S, P, Fr);
            const FVector RightRef = Fr.TransformPosition(DonorNative);
            const FTransform Cur = SampleV7(T, 0.f, RightRef);
            if (F == 1)
            {
                EntryFrame1Cm = FVector::Dist(Prev.GetLocation(), Cur.GetLocation());
                EntryFrame1Deg = AngleDeg(Prev.GetRotation(), Cur.GetRotation());
            }
            if (FMath::Abs(T - OffhandKukriStrike::Contacts[0]) <= Dt * 0.51f)
            {
                const FVector ExpectedWrist = OffhandKukriStrike::Keys[8].Framing.TransformPosition(DonorNative) + OffhandKukriStrike::Keys[8].Wrist;
                ContactErrCm = FVector::Dist(Cur.GetLocation(), ExpectedWrist);
            }
            Prev = Cur;
        }
        // Exit to Hip Idle (normal end) with ExitBlend
        V7Arms->BeginPoseBlend(OffhandQuickTransition::PistolKukriExitBlend);
        V7Arms->AdvancePoseBlend(Dt);
        const FTransform AfterExit = SampleV7(-1.f, 0.f, DonorRightHip);
        ExitFrame1Cm = FVector::Dist(Prev.GetLocation(), AfterExit.GetLocation());
        ExitFrame1Deg = AngleDeg(Prev.GetRotation(), AfterExit.GetRotation());

        Check(TEXT("pistol_kukri_hip_entry_step_cm"), EntryFrame1Cm < 2.0, EntryFrame1Cm, 2.0);
        Check(TEXT("pistol_kukri_hip_entry_step_deg"), EntryFrame1Deg < 3.0 && EntryFrame1Deg < LegacyFrame1RotDeg * 0.25, EntryFrame1Deg, 3.0,
            FString::Printf(TEXT("legacy_frame1_deg=%.2f"), LegacyFrame1RotDeg));
        Check(TEXT("pistol_kukri_contact_exact_cm"), ContactErrCm < 1.5, ContactErrCm, 1.5);
        Check(TEXT("pistol_kukri_exit_step_cm"), ExitFrame1Cm < 1.0, ExitFrame1Cm, 1.0);
        Check(TEXT("pistol_kukri_exit_step_deg"), ExitFrame1Deg < 2.0, ExitFrame1Deg, 2.0);

        // ADS -> Quick Melee entry (formerly 7.6 cm / 13 deg wrist snap + 10.8 cm / 20.5 deg pistol framing snap)
        V7Arms->ClearPoseBlend();
        const FTransform AdsIdle = SampleV7(-1.f, 1.f, DonorRightHip + FVector(2.f, -3.f, 4.f));
        V7Arms->BeginPoseBlend(OffhandQuickTransition::PistolKukriEntryBlend);
        V7Arms->AdvancePoseBlend(Dt);
        FVector W, S, P; FQuat H; FTransform Fr;
        OffhandQuickTransition::SampleStrikePose(Dt, W, H, S, P, Fr);
        const FTransform AdsEntry1 = SampleV7(Dt, 0.f, Fr.TransformPosition(DonorNative));
        const double AdsEntryCm = FVector::Dist(AdsIdle.GetLocation(), AdsEntry1.GetLocation());
        const double AdsEntryDeg = AngleDeg(AdsIdle.GetRotation(), AdsEntry1.GetRotation());
        Check(TEXT("pistol_kukri_ads_entry_step_cm"), AdsEntryCm < 2.0, AdsEntryCm, 2.0);
        Check(TEXT("pistol_kukri_ads_entry_step_deg"), AdsEntryDeg < 3.5, AdsEntryDeg, 3.5);

        // Mid-strike Cancel -> Idle recovery (formerly instant ~45 cm teleport)
        V7Arms->ClearPoseBlend();
        OffhandQuickTransition::SampleStrikePose(0.22f, W, H, S, P, Fr);
        const FTransform MidStrike = SampleV7(0.22f, 0.f, Fr.TransformPosition(DonorNative));
        V7Arms->BeginPoseBlend(OffhandQuickTransition::PistolKukriCancelBlend);
        V7Arms->AdvancePoseBlend(Dt);
        const FTransform Cancel1 = SampleV7(-1.f, 0.f, DonorRightHip);
        Check(TEXT("pistol_kukri_cancel_step_cm"), FVector::Dist(MidStrike.GetLocation(), Cancel1.GetLocation()) < 2.0,
            FVector::Dist(MidStrike.GetLocation(), Cancel1.GetLocation()), 2.0);
        Check(TEXT("pistol_kukri_cancel_step_deg"), AngleDeg(MidStrike.GetRotation(), Cancel1.GetRotation()) < 4.0,
            AngleDeg(MidStrike.GetRotation(), Cancel1.GetRotation()), 4.0);
    }

    // =========================================================================
    // 2. PISTOL + OFFHAND HATCHET (Entry, CarryStart threshold, Exit, Cancel)
    // =========================================================================
    {
        auto SampleAxe = [&](float T, bool Striking, float IdleAge)
        {
            auto* Clip = Striking ? AxeChop : DualIdle;
            AxeArms->CarryWeight = Striking ? OffhandAxeQuickMotion::Carry(T) : 1.f;
            AxeArms->bCrossedCarry = AxeArms->CarryWeight > 0.f;
            AxeArms->CarryAnchorInCamera = DonorRightHip;
            AxeArms->AimWeight = 0.f;
            OffhandAxeQuickMotion::Sample(*AxeArms, Clip, Striking ? T * OffhandAxeQuickMotion::ClipRate : IdleAge);
            return SocketInCamera(AxeArms, Camera, TEXT("hand_l"));
        };
        AxeArms->ClearEntry();
        const FTransform AxeIdle0 = SampleAxe(0.f, false, 0.f);
        AxeArms->CaptureLeftEntry(OffhandAxeQuickMotion::Entry);
        FTransform Prev = AxeIdle0;
        double EntryFrame1Cm = 0., EntryFrame1Deg = 0., EntryFrame2Cm = 0.;
        double CarryThresholdCm = 0., CarryThresholdDeg = 0.;
        const int32 Steps = FMath::CeilToInt(OffhandAxeQuickMotion::Length / Dt);
        for (int32 F = 1; F <= Steps; ++F)
        {
            const float T = FMath::Min(F * Dt, OffhandAxeQuickMotion::Length);
            AxeArms->AdvanceEntry(Dt);
            const FTransform Cur = SampleAxe(T, true, T);
            const double StepCm = FVector::Dist(Prev.GetLocation(), Cur.GetLocation());
            const double StepDeg = AngleDeg(Prev.GetRotation(), Cur.GetRotation());
            if (F == 1) { EntryFrame1Cm = StepCm; EntryFrame1Deg = StepDeg; }
            if (F == 2) { EntryFrame2Cm = StepCm; }
            if (T >= OffhandAxeQuickMotion::CarryStart - Dt && T <= OffhandAxeQuickMotion::CarryStart + 2.f * Dt)
            {
                CarryThresholdCm = FMath::Max(CarryThresholdCm, StepCm);
                CarryThresholdDeg = FMath::Max(CarryThresholdDeg, StepDeg);
            }
            Prev = Cur;
        }
        // Normal exit handoff (now uses CaptureLeftEntry instead of ClearEntry!)
        AxeArms->CaptureLeftEntry(OffhandQuickTransition::PistolAxeExitBlend);
        AxeArms->AdvanceEntry(Dt);
        const FTransform AfterExit = SampleAxe(0.f, false, 0.f);
        const double ExitCm = FVector::Dist(Prev.GetLocation(), AfterExit.GetLocation());
        const double ExitDeg = AngleDeg(Prev.GetRotation(), AfterExit.GetRotation());

        Check(TEXT("pistol_hatchet_entry_no_freeze"), EntryFrame1Cm > 0.001 || EntryFrame2Cm > 0.01, EntryFrame2Cm, 0.01);
        Check(TEXT("pistol_hatchet_entry_step_cm"), EntryFrame1Cm < 2.5, EntryFrame1Cm, 2.5);
        Check(TEXT("pistol_hatchet_entry_step_deg"), EntryFrame1Deg < 6.0, EntryFrame1Deg, 6.0);
        Check(TEXT("pistol_hatchet_carry_threshold_cm"), CarryThresholdCm < 4.0, CarryThresholdCm, 4.0);
        Check(TEXT("pistol_hatchet_carry_threshold_deg"), CarryThresholdDeg < 10.0, CarryThresholdDeg, 10.0);
        Check(TEXT("pistol_hatchet_exit_step_cm"), ExitCm < 1.0, ExitCm, 1.0);
        Check(TEXT("pistol_hatchet_exit_step_deg"), ExitDeg < 2.0, ExitDeg, 2.0);
    }

    // =========================================================================
    // 3. STAFF / TORCH + OFFHAND KUKRI (Direct In-Frame DualIdle <-> Strike <-> DualIdle)
    // =========================================================================
    {
        StaffArms->ClearEntry();
        OffhandAxeQuickMotion::Sample(*StaffArms, DualIdle, 0.35f);
        const FTransform IdleHand = SocketInCamera(StaffArms, Camera, TEXT("hand_l"));
        const FTransform IdleBlade = OffhandKukriUpper::KukriInHand * IdleHand;

        auto ReadStaffIdlePose = [&](float AgeSec) -> UOffhandKukriArmsMeshComponent::FCameraArmPose
        {
            OffhandAxeQuickMotion::Sample(*StaffArms, DualIdle, FMath::Fmod(AgeSec, FMath::Max(.01f, DualIdle->GetPlayLength())));
            UOffhandKukriArmsMeshComponent::FCameraArmPose Out;
            Out.Shoulder = StaffArms->GetBoneTransform(StaffArms->GetBoneIndex(TEXT("upperarm_l"))).GetRelativeTransform(Camera->GetComponentTransform()).GetLocation();
            Out.Pole = StaffArms->GetBoneTransform(StaffArms->GetBoneIndex(TEXT("lowerarm_l"))).GetRelativeTransform(Camera->GetComponentTransform()).GetLocation();
            const FTransform HCam = StaffArms->GetBoneTransform(StaffArms->GetBoneIndex(TEXT("hand_l"))).GetRelativeTransform(Camera->GetComponentTransform());
            Out.Wrist = HCam.GetLocation();
            Out.Hand = HCam.GetRotation().GetNormalized();
            Out.Clavicle = 0.f;
            Out.ForwardGripWeight = 1.f;
            Out.bValid = true;
            return Out;
        };

        const auto EntryPose = ReadStaffIdlePose(0.35f);
        auto SampleAuthored = [&](float T) -> UOffhandKukriArmsMeshComponent::FCameraArmPose
        {
            FVector Offset, Shoulder, Pole; FQuat Hand; FTransform Frame;
            const float C = FMath::Clamp(T, 0.f, OffhandKukriStrike::Length);
            OffhandQuickTransition::SampleStrikePose(C, Offset, Hand, Shoulder, Pole, Frame);
            UOffhandKukriArmsMeshComponent::FCameraArmPose P;
            P.Wrist = StaffOffhandQuickMotion::DonorRightHand(C, false) + Offset;
            P.Hand = Hand.GetNormalized();
            P.Shoulder = Shoulder; P.Pole = Pole;
            P.Clavicle = OffhandQuickTransition::SampleStrikeClavicle(C);
            P.ForwardGripWeight = 0.f; P.bValid = true;
            return P;
        };

        V7Arms->ClearPoseBlend();
        const float StartT = -StaffOffhandQuickMotion::Entry;
        const float EndT = OffhandKukriStrike::Length + StaffOffhandQuickMotion::Return;
        const int32 TotalSteps = FMath::CeilToInt((EndT - StartT) / Dt);
        FTransform PrevHand = IdleHand;
        FTransform PrevBlade = IdleBlade;
        double EntryHandoffCm = 0., EntryHandoffDeg = 0., EntryBladeCm = 0.;
        double MaxRightExcursionY = -999., MinZ = 999.;
        double ContactErrCm = 999.;
        double ExitHandoffCm = 0., ExitHandoffDeg = 0., ExitBladeCm = 0.;
        double JoinStepCm = 0., LeaveStepCm = 0.;
        float Age = 0.35f;

        for (int32 F = 0; F <= TotalSteps; ++F)
        {
            const float T = FMath::Min(StartT + F * Dt, EndT);
            if (F > 0) Age += Dt;
            const auto LiveIdle = ReadStaffIdlePose(Age);
            UOffhandKukriArmsMeshComponent::FCameraArmPose Pose;
            if (T < OffhandQuickTransition::StaffKukriJoinAt)
            {
                const float U = FMath::Clamp((T + StaffOffhandQuickMotion::Entry) / (OffhandQuickTransition::StaffKukriJoinAt + StaffOffhandQuickMotion::Entry), 0.f, 1.f);
                const float Alpha = OffhandQuickTransition::Quintic(U);
                const auto Join = SampleAuthored(OffhandQuickTransition::StaffKukriJoinAt);
                Pose.Wrist = FMath::Lerp(EntryPose.Wrist, Join.Wrist, Alpha);
                Pose.Shoulder = FMath::Lerp(EntryPose.Shoulder, Join.Shoulder, Alpha);
                Pose.Pole = FMath::Lerp(EntryPose.Pole, Join.Pole, Alpha);
                FQuat QA = EntryPose.Hand, QB = Join.Hand; if ((QA | QB) < 0.f) QB = QB * -1.f;
                Pose.Hand = FQuat::Slerp(QA, QB, Alpha).GetNormalized();
                Pose.Clavicle = FMath::Lerp(0.f, Join.Clavicle, Alpha);
                Pose.ForwardGripWeight = 1.f - OffhandQuickTransition::QuinticRange(.15f, .85f, U);
                Pose.bValid = true;
            }
            else if (T <= OffhandQuickTransition::StaffKukriLeaveAt)
            {
                Pose = SampleAuthored(T);
            }
            else
            {
                const float Span = EndT - OffhandQuickTransition::StaffKukriLeaveAt;
                const float V = FMath::Clamp((T - OffhandQuickTransition::StaffKukriLeaveAt) / Span, 0.f, 1.f);
                const auto Leave = SampleAuthored(OffhandQuickTransition::StaffKukriLeaveAt);
                const auto PrevS = SampleAuthored(OffhandQuickTransition::StaffKukriLeaveAt - .008f);
                const FVector WVel = ((Leave.Wrist - PrevS.Wrist) / .008f).GetClampedToMaxSize(60.f);
                const FVector SVel = ((Leave.Shoulder - PrevS.Shoulder) / .008f).GetClampedToMaxSize(30.f);
                const FVector PVel = ((Leave.Pole - PrevS.Pole) / .008f).GetClampedToMaxSize(50.f);
                const float EaseV = OffhandQuickTransition::Quintic(V);
                Pose.Wrist = FMath::CubicInterp(Leave.Wrist, WVel * Span, LiveIdle.Wrist, FVector::ZeroVector, V);
                Pose.Shoulder = FMath::CubicInterp(Leave.Shoulder, SVel * Span, LiveIdle.Shoulder, FVector::ZeroVector, V);
                Pose.Pole = FMath::CubicInterp(Leave.Pole, PVel * Span, LiveIdle.Pole, FVector::ZeroVector, V);
                FQuat QA = Leave.Hand, QB = LiveIdle.Hand; if ((QA | QB) < 0.f) QB = QB * -1.f;
                Pose.Hand = FQuat::Slerp(QA, QB, EaseV).GetNormalized();
                Pose.Clavicle = FMath::Lerp(Leave.Clavicle, 0.f, EaseV);
                Pose.ForwardGripWeight = OffhandQuickTransition::QuinticRange(.22f, .78f, V);
                Pose.bValid = true;
            }
            const FTransform CurHand = SampleV7(-1.f, 0.f, FVector::ZeroVector, true, Pose);
            const FTransform CurBlade = OffhandQuickTransition::KukriGripForWeight(Pose.ForwardGripWeight) * CurHand;
            MaxRightExcursionY = FMath::Max(MaxRightExcursionY, double(CurHand.GetLocation().Y));
            MinZ = FMath::Min(MinZ, double(CurHand.GetLocation().Z));

            if (F == 0)
            {
                EntryHandoffCm = FVector::Dist(IdleHand.GetLocation(), CurHand.GetLocation());
                EntryHandoffDeg = AngleDeg(IdleHand.GetRotation(), CurHand.GetRotation());
                EntryBladeCm = FVector::Dist(IdleBlade.TransformPosition(KukriRhythm::BladeTip), CurBlade.TransformPosition(KukriRhythm::BladeTip));
            }
            if (FMath::Abs(T - OffhandQuickTransition::StaffKukriJoinAt) <= Dt)
                JoinStepCm = FMath::Max(JoinStepCm, FVector::Dist(PrevHand.GetLocation(), CurHand.GetLocation()));
            if (FMath::Abs(T - OffhandQuickTransition::StaffKukriLeaveAt) <= Dt)
                LeaveStepCm = FMath::Max(LeaveStepCm, FVector::Dist(PrevHand.GetLocation(), CurHand.GetLocation()));
            if (F == TotalSteps)
            {
                const FTransform EndIdleHand = SocketInCamera(StaffArms, Camera, TEXT("hand_l"));
                const FTransform EndIdleBlade = OffhandKukriUpper::KukriInHand * EndIdleHand;
                ExitHandoffCm = FVector::Dist(CurHand.GetLocation(), EndIdleHand.GetLocation());
                ExitHandoffDeg = AngleDeg(CurHand.GetRotation(), EndIdleHand.GetRotation());
                ExitBladeCm = FVector::Dist(CurBlade.TransformPosition(KukriRhythm::BladeTip), EndIdleBlade.TransformPosition(KukriRhythm::BladeTip));
            }
            PrevHand = CurHand;
            PrevBlade = CurBlade;
        }
        // Sample exact contact frame T = OffhandKukriStrike::Contacts[0] (just as AdvanceQuickCombat clamps to ContactAt).
        {
            const auto ContactPose = SampleAuthored(OffhandKukriStrike::Contacts[0]);
            const FTransform ExactContactHand = SampleV7(-1.f, 0.f, FVector::ZeroVector, true, ContactPose);
            const FVector ExpectedWrist = OffhandKukriStrike::Keys[8].Framing.TransformPosition(DonorNative) + OffhandKukriStrike::Keys[8].Wrist;
            ContactErrCm = FVector::Dist(ExactContactHand.GetLocation(), ExpectedWrist);
        }
        // Verify Staff + Kukri mid-strike interrupt cancel recovery continuity (no -65 cm drop, smooth C2 return).
        {
            const auto MidPose = SampleAuthored(0.22f);
            const FTransform MidHand = SampleV7(-1.f, 0.f, FVector::ZeroVector, true, MidPose);
            const auto LiveIdle = ReadStaffIdlePose(Age);
            const float Alpha1 = OffhandQuickTransition::Quintic(Dt / StaffOffhandQuickMotion::CancelReturn);
            UOffhandKukriArmsMeshComponent::FCameraArmPose CancelPose;
            CancelPose.Wrist = FMath::Lerp(MidPose.Wrist, LiveIdle.Wrist, Alpha1);
            CancelPose.Shoulder = FMath::Lerp(MidPose.Shoulder, LiveIdle.Shoulder, Alpha1);
            CancelPose.Pole = FMath::Lerp(MidPose.Pole, LiveIdle.Pole, Alpha1);
            FQuat QA = MidPose.Hand, QB = LiveIdle.Hand; if ((QA | QB) < 0.f) QB = QB * -1.f;
            CancelPose.Hand = FQuat::Slerp(QA, QB, Alpha1).GetNormalized();
            CancelPose.Clavicle = FMath::Lerp(MidPose.Clavicle, 0.f, Alpha1);
            CancelPose.ForwardGripWeight = Alpha1;
            CancelPose.bValid = true;
            const FTransform CancelHand1 = SampleV7(-1.f, 0.f, FVector::ZeroVector, true, CancelPose);
            Check(TEXT("staff_kukri_cancel_step_cm"), FVector::Dist(MidHand.GetLocation(), CancelHand1.GetLocation()) < 2.0,
                FVector::Dist(MidHand.GetLocation(), CancelHand1.GetLocation()), 2.0);
            Check(TEXT("staff_kukri_cancel_step_deg"), AngleDeg(MidHand.GetRotation(), CancelHand1.GetRotation()) < 3.0,
                AngleDeg(MidHand.GetRotation(), CancelHand1.GetRotation()), 3.0);
        }

        Check(TEXT("staff_kukri_entry_handoff_cm"), EntryHandoffCm < 0.25, EntryHandoffCm, 0.25);
        Check(TEXT("staff_kukri_entry_handoff_deg"), EntryHandoffDeg < 0.5, EntryHandoffDeg, 0.5);
        Check(TEXT("staff_kukri_entry_blade_tip_cm"), EntryBladeCm < 0.5, EntryBladeCm, 0.5);
        Check(TEXT("staff_kukri_no_offscreen_drop_z"), MinZ > -38.0, MinZ, -38.0, TEXT("legacy dropped to ~-80 cm"));
        Check(TEXT("staff_kukri_no_right_pistol_visit_y"), MaxRightExcursionY < 2.0, MaxRightExcursionY, 2.0, TEXT("legacy crossed to +25 cm"));
        Check(TEXT("staff_kukri_contact_exact_cm"), ContactErrCm < 1.5, ContactErrCm, 1.5);
        Check(TEXT("staff_kukri_leave_step_cm"), LeaveStepCm < 4.5, LeaveStepCm, 4.5);
        Check(TEXT("staff_kukri_exit_handoff_cm"), ExitHandoffCm < 0.25, ExitHandoffCm, 0.25);
        Check(TEXT("staff_kukri_exit_handoff_deg"), ExitHandoffDeg < 0.5, ExitHandoffDeg, 0.5);
        Check(TEXT("staff_kukri_exit_blade_tip_cm"), ExitBladeCm < 0.5, ExitBladeCm, 0.5);
    }

    // =========================================================================
    // 4. STAFF / TORCH + OFFHAND HATCHET (Entry, Recovery, Exit, Cancel)
    // =========================================================================
    {
        StaffArms->ClearEntry();
        OffhandAxeQuickMotion::Sample(*StaffArms, DualIdle, 0.35f);
        const FTransform StartHand = SocketInCamera(StaffArms, Camera, TEXT("hand_l"));
        StaffArms->CaptureLeftEntry(OffhandQuickTransition::StaffAxeEntryBlend);
        FTransform Prev = StartHand;
        double Entry1Cm = 0., Entry1Deg = 0., CarryStartCm = 0., CarryEndCm = 0.;
        const int32 Steps = FMath::CeilToInt(OffhandAxeQuickMotion::Length / Dt);
        float Age = 0.35f;
        for (int32 F = 1; F <= Steps; ++F)
        {
            const float T = FMath::Min(F * Dt, OffhandAxeQuickMotion::Length);
            Age = FMath::Fmod(Age + Dt, FMath::Max(.01f, DualIdle->GetPlayLength()));
            StaffArms->AdvanceEntry(Dt);
            if (T >= OffhandAxeQuickMotion::CarryStart)
            {
                StaffArms->ClearEntry();
                if (T < OffhandAxeQuickMotion::CarryEnd)
                {
                    OffhandAxeQuickMotion::Sample(*StaffArms, AxeChop, T * OffhandAxeQuickMotion::ClipRate);
                    StaffArms->CaptureLeftEntry(1.f, (T - OffhandAxeQuickMotion::CarryStart) / (OffhandAxeQuickMotion::CarryEnd - OffhandAxeQuickMotion::CarryStart));
                }
                OffhandAxeQuickMotion::Sample(*StaffArms, DualIdle, Age);
            }
            else OffhandAxeQuickMotion::Sample(*StaffArms, AxeChop, T * OffhandAxeQuickMotion::ClipRate);
            const FTransform Cur = SocketInCamera(StaffArms, Camera, TEXT("hand_l"));
            const double StepCm = FVector::Dist(Prev.GetLocation(), Cur.GetLocation());
            const double StepDeg = AngleDeg(Prev.GetRotation(), Cur.GetRotation());
            if (F == 1) { Entry1Cm = StepCm; Entry1Deg = StepDeg; }
            if (T >= OffhandAxeQuickMotion::CarryStart - Dt && T <= OffhandAxeQuickMotion::CarryStart + 2.f * Dt)
                CarryStartCm = FMath::Max(CarryStartCm, StepCm);
            if (T >= OffhandAxeQuickMotion::CarryEnd - Dt && T <= OffhandAxeQuickMotion::CarryEnd + 2.f * Dt)
                CarryEndCm = FMath::Max(CarryEndCm, StepCm);
            Prev = Cur;
        }
        StaffArms->CaptureLeftEntry(OffhandQuickTransition::StaffAxeExitBlend);
        StaffArms->AdvanceEntry(Dt);
        OffhandAxeQuickMotion::Sample(*StaffArms, DualIdle, Age);
        const FTransform AfterExit = SocketInCamera(StaffArms, Camera, TEXT("hand_l"));
        Check(TEXT("staff_hatchet_entry_step_cm"), Entry1Cm < 2.0, Entry1Cm, 2.0);
        Check(TEXT("staff_hatchet_entry_step_deg"), Entry1Deg < 6.0, Entry1Deg, 6.0);
        Check(TEXT("staff_hatchet_carry_start_cm"), CarryStartCm < 4.5, CarryStartCm, 4.5);
        Check(TEXT("staff_hatchet_carry_end_cm"), CarryEndCm < 2.5, CarryEndCm, 2.5);
        Check(TEXT("staff_hatchet_exit_step_cm"), FVector::Dist(Prev.GetLocation(), AfterExit.GetLocation()) < 0.5,
            FVector::Dist(Prev.GetLocation(), AfterExit.GetLocation()), 0.5);
    }

    // =========================================================================
    // 5. PISTOL FRAMING CONTINUITY FROM FULL ADS (0.00 -> 1.00)
    // =========================================================================
    {
        const float Alpha1 = OffhandQuickTransition::Quintic(Dt / OffhandQuickTransition::PistolFramingBlendIn);
        const FTransform Frame1 = OffhandQuickClearance::PistolFrame(OffhandKukriPose::HipFraming, Dt / OffhandKukriStrike::Length, false);
        const FVector AppliedLoc1 = Frame1.GetLocation() * Alpha1;
        const FQuat AppliedRot1 = FQuat::Slerp(FQuat::Identity, Frame1.GetRotation(), Alpha1);
        const double AdsFramingStepCm = AppliedLoc1.Size();
        const double AdsFramingStepDeg = AngleDeg(FQuat::Identity, AppliedRot1);
        // Legacy snapped full HipFraming (10.79 cm, 20.54 deg) on frame 1!
        Check(TEXT("pistol_ads_framing_entry_step_cm"), AdsFramingStepCm < 0.5, AdsFramingStepCm, 0.5, TEXT("legacy jumped 10.79 cm"));
        Check(TEXT("pistol_ads_framing_entry_step_deg"), AdsFramingStepDeg < 1.0, AdsFramingStepDeg, 1.0, TEXT("legacy jumped 20.54 deg"));
    }

    auto Root = MakeShared<FJsonObject>();
    Root->SetBoolField(TEXT("pass"), Failures == 0);
    Root->SetNumberField(TEXT("cases"), Rows.Num());
    Root->SetNumberField(TEXT("failures"), Failures);
    Root->SetArrayField(TEXT("results"), Rows);
    FString Json;
    const auto Writer = TJsonWriterFactory<>::Create(&Json);
    FJsonSerializer::Serialize(Root, Writer);

    FString Output;
    FParse::Value(*Params, TEXT("Report="), Output);
    if (Output.IsEmpty()) Output = FPaths::ProjectSavedDir() / TEXT("OffhandQuickMeleeTransitionAudit.json");
    FFileHelper::SaveStringToFile(Json, *Output);
    UE_LOG(LogTemp, Display, TEXT("OFFHAND_QUICK_AUDIT_SUMMARY pass=%d cases=%d failures=%d report=%s"),
        Failures == 0 ? 1 : 0, Rows.Num(), Failures, *Output);

    Owner->Destroy();
    World->DestroyWorld(false);
    return Failures == 0 ? 0 : 1;
}
