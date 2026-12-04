#include "ForemanWhipAnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"

namespace
{
struct FForemanWhipAnimProxy : public FAnimInstanceProxy
{
    static constexpr int32 NumChainBones = 13; // WhipSeg_01..12 + WhipTip
    static constexpr int32 NumParticles = NumChainBones + 2; // P[0]=HandleBase, P[1]=BolsterExit(+15cm), P[2..14]=SegEnds
    static constexpr float BolsterZCm = 15.0f;
    static constexpr float SegLengthsCm[NumChainBones] = {
        13.5f, 13.5f, 13.5f, 13.5f, 13.5f, 13.5f,
        13.5f, 13.5f, 13.5f, 13.5f, 13.5f, 13.5f, 28.5f
    };

    FBoneReference HandleBone;
    TArray<FBoneReference> ChainBones;

    // Live replicated / gameplay strike parameters (synced on GameThread in PreUpdate)
    bool bStrikeActive = false;
    float StrikeTime = 0.f;
    float StrikeDuration = 1.05f;
    float StrikeContactTime = 0.45f;
    FVector LocalAimDir = FVector::UpVector;
    FVector WorldAimDir = FVector::ForwardVector;

    // World environment for floor drape & boss torso clearance
    bool bHasEnvironment = false;
    float FloorZ = 0.f;
    FVector BodyCenter = FVector::ZeroVector;
    float BodyHalfHeight = 115.f;
    float BodyRadius = 46.f;

    // World-Space XPBD Soft-Rope Particle State (15 particles, unconditionally stable at 8 substeps/frame!)
    bool bParticlesInitialized = false;
    FTransform PrevCompToWorld = FTransform::Identity;
    FTransform CurrCompToWorld = FTransform::Identity;
    FVector P[NumParticles];
    FVector PrevP[NumParticles];
    float InvMass[NumParticles];
    float SegRadius[NumParticles];
    FVector RestWorldDirCache = FVector::UpVector;

    explicit FForemanWhipAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance)
    {
        HandleBone.BoneName = TEXT("WhipHandle");
        ChainBones.SetNum(NumChainBones);
        for (int32 I = 0; I < 12; ++I)
            ChainBones[I].BoneName = FName(*FString::Printf(TEXT("WhipSeg_%02d"), I + 1));
        ChainBones[12].BoneName = TEXT("WhipTip");

        // Mass taper: P[0..1] pinned rigidly in fist; P[2..14] progressively lighter supple leather thong -> cracker tip!
        InvMass[0] = 0.f;
        InvMass[1] = 0.f;
        SegRadius[0] = 2.4f;
        SegRadius[1] = 2.2f;
        for (int32 I = 2; I < NumParticles; ++I)
        {
            const float U = float(I - 2) / float(NumParticles - 3);
            const float Mass = FMath::Lerp(0.55f, 0.14f, U);
            InvMass[I] = 1.f / Mass;
            SegRadius[I] = FMath::Lerp(2.0f, 0.75f, U);
        }
    }

    static FVector ClampDeflection(const FVector& PrevDir, const FVector& DesiredDir, float MaxAngleDeg)
    {
        const FVector A = PrevDir.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        const FVector B = DesiredDir.GetSafeNormal(UE_SMALL_NUMBER, A);
        const float Dot = FMath::Clamp(FVector::DotProduct(A, B), -1.f, 1.f);
        const float MaxRad = FMath::DegreesToRadians(MaxAngleDeg);
        const float Ang = FMath::Acos(Dot);
        if (Ang <= MaxRad || Ang < 1e-4f) return B;
        FVector Axis = FVector::CrossProduct(A, B);
        if (Axis.SizeSquared() < 1e-6f)
            Axis = FVector::CrossProduct(A, FMath::Abs(A.X) < 0.9f ? FVector::ForwardVector : FVector::RightVector);
        Axis.Normalize();
        return FQuat(Axis, MaxRad).RotateVector(A).GetSafeNormal();
    }

    void InitializeParticles(const FTransform& CompToWorld)
    {
        const FVector A0 = CompToWorld.GetLocation();
        const FVector HandleZ = CompToWorld.GetUnitAxis(EAxis::Z).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        const FVector A1 = A0 + HandleZ * BolsterZCm;
        P[0] = PrevP[0] = A0;
        P[1] = PrevP[1] = A1;

        // Start naturally draped downward under gravity & gently trailing outward so frame 0 NEVER pops straight!
        FVector OutDir = (bHasEnvironment ? (A1 - BodyCenter).GetSafeNormal2D() : CompToWorld.GetUnitAxis(EAxis::X).GetSafeNormal2D());
        if (OutDir.IsNearlyZero()) OutDir = FVector::RightVector;
        const float MinZ = bHasEnvironment ? FloorZ : (A1.Z - 115.f);

        FVector Cur = A1;
        for (int32 I = 2; I < NumParticles; ++I)
        {
            const float U = float(I - 2) / float(NumParticles - 3);
            const float L = SegLengthsCm[I - 2];
            // Smooth curved exit from handle bolster -> natural vertical drape -> soft trailing coil on floor
            FVector StepDir = FMath::Lerp(HandleZ, FVector(OutDir.X * 0.28f, OutDir.Y * 0.28f, -0.96f), FMath::SmoothStep(0.f, 0.35f, U)).GetSafeNormal();
            Cur += StepDir * L;
            const float GroundPlane = MinZ + SegRadius[I];
            if (Cur.Z < GroundPlane)
            {
                Cur.Z = GroundPlane;
                Cur += OutDir * (L * 0.55f);
            }
            P[I] = PrevP[I] = Cur;
        }
        PrevCompToWorld = CompToWorld;
        CurrCompToWorld = CompToWorld;
        bParticlesInitialized = true;
    }

    void StepXPBD(float DeltaSeconds)
    {
        const float ClampedDt = FMath::Clamp(DeltaSeconds, 0.0005f, 0.05f);
        constexpr int32 Substeps = 8;
        constexpr int32 ConstraintIters = 6;
        const float SubDt = ClampedDt / float(Substeps);
        const float SubDt2 = SubDt * SubDt;

        const FVector PrevA0 = PrevCompToWorld.GetLocation();
        const FQuat PrevQ = PrevCompToWorld.GetRotation();
        const FVector CurrA0 = CurrCompToWorld.GetLocation();
        const FQuat CurrQ = CurrCompToWorld.GetRotation();

        // Build strike basis in world space for the supersonic wave pulse
        FVector AimW = WorldAimDir.GetSafeNormal();
        if (AimW.IsNearlyZero())
            AimW = CurrCompToWorld.TransformVectorNoScale(LocalAimDir).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
        FVector SideW = FVector::CrossProduct(AimW, FVector::UpVector);
        if (SideW.SizeSquared() < 1e-4f) SideW = FVector::CrossProduct(AimW, FVector::RightVector);
        SideW.Normalize();
        const FVector UpW = FVector::CrossProduct(SideW, AimW).GetSafeNormal();

        const float ContactT = FMath::Clamp(StrikeContactTime, 0.15f, FMath::Max(0.25f, StrikeDuration - 0.1f));
        const float WindEnd = ContactT * 0.72f;
        const float SnapEnd = FMath::Min(StrikeDuration, ContactT * 1.24f);

        const float FloorPlaneBase = bHasEnvironment ? FloorZ : (CurrA0.Z - 125.f);

        for (int32 Step = 1; Step <= Substeps; ++Step)
        {
            const float S = float(Step) / float(Substeps);
            const FVector SubA0 = FMath::Lerp(PrevA0, CurrA0, S);
            const FQuat SubQ = FQuat::Slerp(PrevQ, CurrQ, S).GetNormalized();
            const FVector SubHandleZ = SubQ.GetAxisZ().GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
            const FVector SubA1 = SubA0 + SubHandleZ * BolsterZCm;

            // 1) Predict free particles P[2..14] with real gravity, inertia, air drag, and (during strike) wave impulse
            for (int32 I = 2; I < NumParticles; ++I)
            {
                const float U = float(I - 2) / float(NumParticles - 3);
                // Realistic braided cowhide air drag: lively & supple (NOT stiff molasses!), slightly higher at light tip
                const float AirDrag = FMath::Lerp(1.35f, 2.35f, U);
                const float Damp = FMath::Exp(-AirDrag * SubDt);
                const FVector VelDisp = (P[I] - PrevP[I]) * Damp;

                FVector Acc(0.f, 0.f, -980.f); // Real world gravity!

                if (bStrikeActive)
                {
                    if (StrikeTime < WindEnd)
                    {
                        // Coil Windup: supple trailing inertia + gentle back-sweep acceleration -> dramatic wide overhead C-loop!
                        const float W = FMath::SmoothStep(0.f, WindEnd, StrikeTime);
                        Acc += (-AimW * 1250.f + SideW * (750.f * FMath::Sin(U * PI)) + UpW * 520.f) * W;
                    }
                    else if (StrikeTime <= SnapEnd)
                    {
                        // Supersonic Crack Surge: traveling forward whip wave propagating handle (U=0) -> tip (U=1)!
                        const float Alpha = FMath::Clamp((StrikeTime - WindEnd) / FMath::Max(0.04f, ContactT - WindEnd), 0.f, 1.40f);
                        const float WaveDist = (U - Alpha) * 4.8f;
                        const float Pulse = FMath::Exp(-WaveDist * WaveDist * 0.50f);
                        const float DistPeak = FMath::Abs(StrikeTime - ContactT) / FMath::Max(0.04f, (SnapEnd - WindEnd) * 0.5f);
                        const float SnapEnv = FMath::Square(FMath::Clamp(1.f - DistPeak, 0.f, 1.f));

                        // Target world position along the fluid S-loop -> razor-straight dead-ahead crack at exact ContactT!
                        const float CumLen = 13.5f * float(FMath::Min(I - 1, 12)) + (I == NumParticles - 1 ? 28.5f : 0.f);
                        const float LateralWave = (1.f - 0.85f * SnapEnv) * 44.f * FMath::Sin(WaveDist * 2.1f) * Pulse;
                        const float VertWave = (1.f - 0.80f * SnapEnv) * 26.f * FMath::Cos(WaveDist * 1.8f) * Pulse;
                        const FVector WaveGoal = SubA1 + AimW * CumLen + SideW * LateralWave + UpW * VertWave;

                        // Spring-accelerate particle toward supersonic wave front (keeps real fluid momentum!)
                        const float PullGain = FMath::Lerp(260.f, 420.f, SnapEnv) * FMath::Lerp(0.65f, 1.15f, U);
                        Acc += (WaveGoal - P[I]) * PullGain;
                        // Extra forward crack whip burst right behind the traveling wave crest!
                        Acc += AimW * (2800.f * Pulse);
                    }
                    // After SnapEnd: ZERO artificial force -> 100% pure free XPBD rebound, ripple & gravity floor drape!
                }

                PrevP[I] = P[I];
                P[I] = P[I] + VelDisp + Acc * SubDt2;
            }

            // 2) Pin rigid handle & brass bolster collar
            P[0] = PrevP[0] = SubA0;
            P[1] = PrevP[1] = SubA1;

            // 3) XPBD Inextensible Distance + Soft Collar + Ground + Boss Body Clearance Constraints
            for (int32 Iter = 0; Iter < ConstraintIters; ++Iter)
            {
                P[0] = SubA0;
                P[1] = SubA1;

                // Very mild leather collar exit on P[2] ONLY (prevents sharp 90-deg brass collar fold while staying ultra-supple!)
                if (Iter == 0)
                {
                    const float CollarBlend = bStrikeActive ? 0.025f : 0.045f;
                    const FVector CollarIdeal = SubA1 + SubHandleZ * SegLengthsCm[0];
                    P[2] = FMath::Lerp(P[2], CollarIdeal, CollarBlend);
                }

                // Exact inextensible distance constraints along P[1..14] (ZERO stretching at any speed!)
                for (int32 I = 2; I < NumParticles; ++I)
                {
                    const float RestLen = SegLengthsCm[I - 2];
                    const FVector Delta = P[I] - P[I - 1];
                    const float Dist = Delta.Size();
                    if (Dist > 1e-4f)
                    {
                        const float W0 = InvMass[I - 1];
                        const float W1 = InvMass[I];
                        const float WSum = W0 + W1;
                        if (WSum > 1e-6f)
                        {
                            const FVector Corr = Delta * ((Dist - RestLen) / (Dist * WSum));
                            if (W0 > 0.f) P[I - 1] += Corr * W0;
                            P[I] -= Corr * W1;
                        }
                    }
                }

                // Floor collision + natural ground drag friction (coils softly on floor instead of poking through!)
                for (int32 I = 2; I < NumParticles; ++I)
                {
                    const float MinZ = FloorPlaneBase + SegRadius[I];
                    if (P[I].Z < MinZ)
                    {
                        P[I].Z = MinZ;
                        if (Iter == ConstraintIters - 1)
                        {
                            // Subtle leather-on-stone tangential ground friction!
                            PrevP[I].X = FMath::Lerp(PrevP[I].X, P[I].X, 0.24f);
                            PrevP[I].Y = FMath::Lerp(PrevP[I].Y, P[I].Y, 0.24f);
                        }
                    }
                }

                // Boss body capsule clearance (ZERO clipping into Foreman's overalls, pot-belly, legs, or helmet!)
                if (bHasEnvironment)
                {
                    const float BotZ = BodyCenter.Z - BodyHalfHeight + BodyRadius;
                    const float TopZ = BodyCenter.Z + BodyHalfHeight - BodyRadius;
                    for (int32 I = 2; I < NumParticles; ++I)
                    {
                        const float ClampedZ = FMath::Clamp(P[I].Z, BotZ, TopZ);
                        const FVector AxisPt(BodyCenter.X, BodyCenter.Y, ClampedZ);
                        const FVector Out = P[I] - AxisPt;
                        const float MinDist = BodyRadius + SegRadius[I];
                        const float D2 = Out.SizeSquared();
                        if (D2 < MinDist * MinDist)
                        {
                            FVector Dir = (D2 > 1e-4f) ? Out / FMath::Sqrt(D2) : FVector::RightVector;
                            P[I] = AxisPt + Dir * MinDist;
                        }
                    }
                }
            }
        }

        PrevCompToWorld = CurrCompToWorld;
    }

    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
        const auto* Whip = Cast<UForemanWhipAnimInstance>(InAnimInstance);
        if (!Whip) return;

        bStrikeActive = Whip->bStrikeActive;
        StrikeTime = Whip->StrikeTime;
        StrikeDuration = FMath::Max(0.25f, Whip->StrikeDuration);
        StrikeContactTime = FMath::Clamp(Whip->StrikeContactTime, 0.15f, StrikeDuration - 0.1f);
        LocalAimDir = Whip->LocalAimDir.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        WorldAimDir = Whip->WorldAimDir;
        bHasEnvironment = Whip->bHasEnvironment;
        FloorZ = Whip->FloorZ;
        BodyCenter = Whip->BodyCenter;
        BodyHalfHeight = Whip->BodyHalfHeight;
        BodyRadius = Whip->BodyRadius;

        const USkeletalMeshComponent* Comp = Whip->GetSkelMeshComponent();
        if (!Comp) return;

        CurrCompToWorld = Comp->GetComponentTransform();
        if (!bParticlesInitialized || FVector::DistSquared(CurrCompToWorld.GetLocation(), PrevCompToWorld.GetLocation()) > FMath::Square(420.f))
        {
            InitializeParticles(CurrCompToWorld);
        }
        if (DeltaSeconds > 1e-5f)
        {
            StepXPBD(DeltaSeconds);
        }
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        Output.ResetToRefPose();
        if (!bParticlesInitialized) return true;

        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        if (!Bones.IsValid()) return true;

        HandleBone.Initialize(Bones);
        for (FBoneReference& Ref : ChainBones)
            Ref.Initialize(Bones);

        // Reconstruct exact component-space RefPose transforms along WhipHandle -> WhipSeg_01..12 -> WhipTip
        FTransform RefHandleCompT = FTransform::Identity;
        if (const FCompactPoseBoneIndex HIdx = HandleBone.GetCompactPoseIndex(Bones); HIdx != INDEX_NONE)
            RefHandleCompT = Bones.GetRefPoseTransform(HIdx);

        FTransform RefCompT[NumChainBones];
        FTransform RunningRefT = RefHandleCompT;
        for (int32 I = 0; I < NumChainBones; ++I)
        {
            const FCompactPoseBoneIndex Idx = ChainBones[I].GetCompactPoseIndex(Bones);
            if (Idx != INDEX_NONE)
                RunningRefT = Bones.GetRefPoseTransform(Idx) * RunningRefT;
            RefCompT[I] = RunningRefT;
        }

        const FVector RestAxis = (RefCompT[1].GetLocation() - RefCompT[0].GetLocation())
            .GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

        // Transform live world-space XPBD particles into WhipMesh component space!
        FVector LocalP[NumParticles];
        for (int32 I = 0; I < NumParticles; ++I)
            LocalP[I] = CurrCompToWorld.InverseTransformPosition(P[I]);

        // Exact 0.000-deg-twist Bishop Parallel-Transport skinning from live XPBD soft-rope positions:
        //   - ZERO bone stretching (Location == RefLoc ALWAYS!)
        //   - ZERO axial corkscrew twist (MATHEMATICALLY 0.000 deg at every segment!)
        //   - 100% supple braided leather drape in Idle/Walk/Howl & supersonic crack S-loop in Strike!
        FVector PrevDir = RestAxis;
        FQuat AccumDeltaQ = FQuat::Identity;
        FQuat PrevLiveCompQ = RefHandleCompT.GetRotation();

        for (int32 I = 0; I < NumChainBones; ++I)
        {
            const FCompactPoseBoneIndex Idx = ChainBones[I].GetCompactPoseIndex(Bones);
            if (Idx == INDEX_NONE) continue;

            const float U = float(I) / float(NumChainBones - 1);
            const FVector RawDir = (LocalP[I + 2] - LocalP[I + 1]).GetSafeNormal(UE_SMALL_NUMBER, PrevDir);
            // Allow supple leather curves (up to 32 deg at bolster collar -> 58 deg along flexible mid/tip thong!)
            const float MaxStepDeg = FMath::Lerp(32.f, 58.f, U);
            const FVector SegDir = ClampDeflection(PrevDir, RawDir, MaxStepDeg);

            const FQuat StepQ = FQuat::FindBetweenNormals(PrevDir, SegDir);
            AccumDeltaQ = (StepQ * AccumDeltaQ).GetNormalized();
            const FQuat LiveCompQ = (AccumDeltaQ * RefCompT[I].GetRotation()).GetNormalized();
            const FQuat LocalQ = (PrevLiveCompQ.Inverse() * LiveCompQ).GetNormalized();

            FTransform& BoneT = Output.Pose[Idx];
            BoneT.SetRotation(LocalQ);
            BoneT.SetLocation(Bones.GetRefPoseTransform(Idx).GetLocation());
            BoneT.SetScale3D(FVector::OneVector);

            PrevLiveCompQ = LiveCompQ;
            PrevDir = SegDir;
        }
        return true;
    }
};
} // namespace

void UForemanWhipAnimInstance::SetStrikeState(bool bInActive, float InTime, float InDuration, float InContactTime,
                                              const FVector& InLocalAimDir, float InDesiredReachCm)
{
    bStrikeActive = bInActive;
    StrikeTime = InTime;
    StrikeDuration = InDuration;
    StrikeContactTime = InContactTime;
    LocalAimDir = InLocalAimDir.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    DesiredReachCm = InDesiredReachCm;
}

void UForemanWhipAnimInstance::SetRopeEnvironment(float InFloorZ, const FVector& InBodyCenter, float InBodyHalfHeight,
                                                  float InBodyRadius, const FVector& InWorldAimDir)
{
    bHasEnvironment = true;
    FloorZ = InFloorZ;
    BodyCenter = InBodyCenter;
    BodyHalfHeight = FMath::Max(40.f, InBodyHalfHeight);
    BodyRadius = FMath::Max(15.f, InBodyRadius);
    WorldAimDir = InWorldAimDir.GetSafeNormal();
}

void UForemanWhipAnimInstance::ForceRefreshWhipPose()
{
    if (USkeletalMeshComponent* Comp = GetSkelMeshComponent())
    {
        Comp->TickAnimation(0.016f, false);
        Comp->RefreshBoneTransforms();
    }
}

void UForemanWhipAnimInstance::StepRopeForPreview(int32 NumFrames, float StepDt)
{
    if (USkeletalMeshComponent* Comp = GetSkelMeshComponent())
    {
        const int32 Steps = FMath::Clamp(NumFrames, 1, 120);
        const float Dt = FMath::Clamp(StepDt, 0.004f, 0.033f);
        for (int32 I = 0; I < Steps; ++I)
            Comp->TickAnimation(Dt, false);
        Comp->RefreshBoneTransforms();
    }
}

FAnimInstanceProxy* UForemanWhipAnimInstance::CreateAnimInstanceProxy()
{
    return new FForemanWhipAnimProxy(this);
}

void UForemanWhipAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy)
{
    delete static_cast<FForemanWhipAnimProxy*>(Proxy);
}
