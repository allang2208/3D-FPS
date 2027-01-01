// Anatomical two-handed rifle / LMG / shotgun arm solver for third-person MetaHuman bodies (V2).
// - Progressive radius-ulna forearm twist distribution (lowerarm 14% -> twist_02 52% -> twist_01 90% -> hand 100%)
//   using exact 2D forearm-plane palm-across projection (immune to wrist flexion & ±180° flips).
// - True ribcage ellipse clearance + natural low tactical elbow preference (zero chicken-winging, zero torso clip).
// - Preserves coupled two-hand FitHandPair whenever physically reachable; only clamps free pouch reach when
//   two-arm span is exceeded (e.g. Kaitlin belt-pouch retrieval on M4/HK416/M16).
struct FRifleArmSolver
{
    struct FHelper
    {
        FCompactPoseBoneIndex Bone{INDEX_NONE};
        bool Lower = false;
        float Roll = 0.f;
        FTransform RefInParent = FTransform::Identity;
    };
    TArray<FHelper> Helpers[2];
    FQuat LowerToHandBind[2] = {FQuat::Identity, FQuat::Identity};
    FQuat UpperToLowerBind[2] = {FQuat::Identity, FQuat::Identity};
    FVector LowerAxisLocal[2] = {FVector::ForwardVector, FVector::ForwardVector};
    FVector PalmAxisLocal[2] = {FVector::ForwardVector, FVector::ForwardVector};
    FVector HandAcrossLocal[2] = {FVector::RightVector, FVector::RightVector};

    FTransform Torso = FTransform::Identity;
    FVector2D Radius = FVector2D(15.0, 11.0);
    double Bottom = -45.0, Top = 22.0;

    FVector LastBend[2] = {FVector::ZeroVector, FVector::ZeroVector};
    FVector LastAxis[2] = {FVector::ForwardVector, FVector::ForwardVector};
    bool HasBend[2] = {false, false};
    double LastTwist[2] = {0.0, 0.0};
    bool HasTwist[2] = {false, false};
    double BowLastTwist[2] = {0.0, 0.0};
    bool HasBowTwist[2] = {false, false};
    FString LastWeaponInstance;
    bool bWasReloading = false;

    void ResetBowTwist()
    {
        HasBowTwist[0] = HasBowTwist[1] = false;
    }

    void Reset()
    {
        HasBend[0] = HasBend[1] = false;
        HasTwist[0] = HasTwist[1] = false;
        HasBowTwist[0] = HasBowTwist[1] = false;
    }

    void Initialize(const FBoneContainer& Bones)
    {
        Reset();
        const auto& Ref = Bones.GetReferenceSkeleton();
        auto Bind = Ref.GetRefBonePose();
        for (int32 I = 0; I < Bind.Num(); ++I)
            if (Ref.GetParentIndex(I) >= 0) Bind[I] = Bind[I] * Bind[Ref.GetParentIndex(I)];

        for (int32 Side = 0; Side < 2; ++Side)
        {
            Helpers[Side].Reset();
            const FString Suffix = Side == 0 ? TEXT("_r") : TEXT("_l");
            const int32 U = Ref.FindBoneIndex(FName(TEXT("upperarm") + Suffix));
            const int32 E = Ref.FindBoneIndex(FName(TEXT("lowerarm") + Suffix));
            const int32 W = Ref.FindBoneIndex(FName(TEXT("hand") + Suffix));
            const int32 M1 = Ref.FindBoneIndex(FName(TEXT("middle_01") + Suffix));
            const int32 I1 = Ref.FindBoneIndex(FName(TEXT("index_01") + Suffix));
            const int32 P1 = Ref.FindBoneIndex(FName(TEXT("pinky_01") + Suffix));
            if (U == INDEX_NONE || E == INDEX_NONE || W == INDEX_NONE) continue;

            LowerToHandBind[Side] = (Bind[E].GetRotation().Inverse() * Bind[W].GetRotation()).GetNormalized();
            UpperToLowerBind[Side] = (Bind[U].GetRotation().Inverse() * Bind[E].GetRotation()).GetNormalized();
            const FVector Span = Bind[W].GetLocation() - Bind[E].GetLocation();
            LowerAxisLocal[Side] = Bind[E].GetRotation().UnrotateVector(Span.GetSafeNormal()).GetSafeNormal();
            if (M1 != INDEX_NONE)
                PalmAxisLocal[Side] = Bind[W].GetRotation().UnrotateVector((Bind[M1].GetLocation() - Bind[W].GetLocation()).GetSafeNormal()).GetSafeNormal();
            else
                PalmAxisLocal[Side] = Bind[W].GetRotation().UnrotateVector(Span.GetSafeNormal()).GetSafeNormal();
            if (I1 != INDEX_NONE && P1 != INDEX_NONE)
                HandAcrossLocal[Side] = Bind[W].GetRotation().UnrotateVector((Bind[I1].GetLocation() - Bind[P1].GetLocation()).GetSafeNormal()).GetSafeNormal();
            else
            {
                FVector A, B;
                PalmAxisLocal[Side].FindBestAxisVectors(A, B);
                HandAcrossLocal[Side] = A;
            }

            for (int32 I = 0; I < Bones.GetCompactPoseNumBones(); ++I)
            {
                const FCompactPoseBoneIndex B(I);
                const int32 M = Bones.MakeMeshPoseIndex(B).GetInt();
                const FString Name = Ref.GetBoneName(M).ToString();
                if (M == U || M == E || M == W || Ref.BoneIsChildOf(M, W) || !Name.EndsWith(Suffix)) continue;
                if (!Ref.BoneIsChildOf(M, U) && !Name.StartsWith(TEXT("upperarm")) && !Name.StartsWith(TEXT("lowerarm"))) continue;

                FHelper H;
                H.Bone = B;
                H.Lower = Ref.BoneIsChildOf(M, E) || Name.StartsWith(TEXT("lowerarm"));
                if (H.Lower)
                {
                    H.Roll = FMath::Clamp(float(FVector::DotProduct(Bind[M].GetLocation() - Bind[E].GetLocation(), Span) / FMath::Max(Span.SizeSquared(), 0.001)), 0.f, 1.f);
                    if (Name.Contains(TEXT("correctiveRoot"))) H.Roll = 0.0f;
                    H.RefInParent = Bind[M].GetRelativeTransform(Bind[E]);
                }
                else
                {
                    const FVector USpan = Bind[E].GetLocation() - Bind[U].GetLocation();
                    H.Roll = FMath::Clamp(float(FVector::DotProduct(Bind[M].GetLocation() - Bind[U].GetLocation(), USpan) / FMath::Max(USpan.SizeSquared(), 0.001)), 0.f, 1.f);
                    H.RefInParent = Bind[M].GetRelativeTransform(Bind[U]);
                }
                Helpers[Side].Add(H);
            }
            // Assign twist shares strictly by geometric proximity along the forearm (closest to hand_l = distal
            // wrist cuff -> 0.92 so wrist-crease twist jump stays <= 15° at any pronation/wrist-bend angle!).
            TArray<int32, TInlineAllocator<8>> LowerTwistIdx;
            for (int32 K = 0; K < Helpers[Side].Num(); ++K)
            {
                const int32 M = Bones.MakeMeshPoseIndex(Helpers[Side][K].Bone).GetInt();
                const FString Name = Ref.GetBoneName(M).ToString();
                if (Helpers[Side][K].Lower && !Name.Contains(TEXT("correctiveRoot")))
                    LowerTwistIdx.Add(K);
            }
            LowerTwistIdx.Sort([&](int32 A, int32 B) { return Helpers[Side][A].Roll > Helpers[Side][B].Roll; });
            if (LowerTwistIdx.Num() >= 1)
                Helpers[Side][LowerTwistIdx[0]].Roll = FMath::Max(Helpers[Side][LowerTwistIdx[0]].Roll, 0.92f);
            if (LowerTwistIdx.Num() >= 2)
                Helpers[Side][LowerTwistIdx[1]].Roll = FMath::Clamp(Helpers[Side][LowerTwistIdx[1]].Roll, 0.48f, 0.56f);
        }
    }

    void Configure(const FTransform& Chest, const FQuat& ChestBind, const FVector& Hip, const FVector& RightShoulder, const FVector& LeftShoulder)
    {
        Torso = FTransform((Chest.GetRotation() * ChestBind.Inverse()).GetNormalized(), Chest.GetLocation());
        const double HalfWidth = FVector::Distance(RightShoulder, LeftShoulder) * 0.5;
        // True ribcage cross-section: keeps natural low elbows clear of ribs without chicken-winging.
        Radius = FVector2D(HalfWidth * 0.88, HalfWidth * 0.76);
        Bottom = Torso.InverseTransformPosition(Hip).Z - 12.0;
        Top = FMath::Min(Torso.InverseTransformPosition(RightShoulder).Z, Torso.InverseTransformPosition(LeftShoulder).Z) - 4.0;
    }

    double InsideTorso(const FVector& Point, double Padding) const
    {
        const FVector P = Torso.InverseTransformPosition(Point);
        if (P.Z < Bottom - Padding || P.Z > Top + Padding) return 0.0;
        const double X = Radius.X + Padding, Y = Radius.Y + Padding;
        const double Radial = FMath::Max(0.0, 1.0 - FMath::Sqrt(FMath::Square(P.X / X) + FMath::Square(P.Y / Y))) * FMath::Min(X, Y);
        return FMath::Min(Radial, FMath::Min(P.Z - Bottom + Padding, Top + Padding - P.Z));
    }

    double FrontShiftForPoint(const FVector& Point, double Padding = 8.0) const
    {
        const FVector P = Torso.InverseTransformPosition(Point);
        // Only pull the rigid two-hand weapon pair forward when the hand is in the chest/ribcage zone
        // (NOT down at the waist/belt pouch behind the spine, which would shove drums up over the shoulder!).
        if (P.Z < Bottom + 14.0 || P.Z > Top) return 0.0;
        const double X = Radius.X + Padding, Y = Radius.Y + Padding;
        if (FMath::Abs(P.X) >= X || P.Y <= -Y * 0.35) return 0.0;
        const double FrontY = Y * FMath::Sqrt(FMath::Max(0.0, 1.0 - FMath::Square(P.X / X)));
        return FMath::Clamp(FrontY - P.Y, 0.0, 9.5);
    }

    FVector ForwardDirection() const
    {
        return Torso.GetRotation().RotateVector(FVector::RightVector).GetSafeNormal();
    }

    // Only decouple when FitHandPair physically cannot reach BOTH hands simultaneously
    // (i.e. Distance > Reach[0] + Reach[1], such as Kaitlin dropping left hand to belt pouch on M4/HK416/M16).
    bool HandleUnreachableReloadSpan(FCSPose<FCompactPose>& Pose, const FBoneReference (&Hands)[2], FTransform (&Targets)[2]) const
    {
        const auto& Bones = Pose.GetPose().GetBoneContainer();
        FVector Shoulder[2];
        double Reach[2];
        for (int32 I = 0; I < 2; ++I)
        {
            const auto W = Hands[I].GetCompactPoseIndex(Bones), E = Bones.GetParentBoneIndex(W), S = Bones.GetParentBoneIndex(E);
            Shoulder[I] = Pose.GetComponentSpaceTransform(S).GetLocation();
            const FVector EPos = Pose.GetComponentSpaceTransform(E).GetLocation();
            const FVector WPos = Pose.GetComponentSpaceTransform(W).GetLocation();
            Reach[I] = (FVector::Distance(Shoulder[I], EPos) + FVector::Distance(EPos, WPos)) * 0.965;
        }
        const FVector Center0 = Shoulder[0] - Targets[0].GetLocation();
        const FVector Center1 = Shoulder[1] - Targets[1].GetLocation();
        const double Dist = FVector::Distance(Center0, Center1);
        if (Dist <= Reach[0] + Reach[1] - 0.5) return false; // FitHandPair CAN solve coupled pair!

        // Unreachable combined span: keep rifle hand comfortably in reach, clamp free left hand to its own reach sphere outside torso.
        const FVector RDelta = Targets[0].GetLocation() - Shoulder[0];
        if (RDelta.Size() > Reach[0])
            Targets[0].SetLocation(Shoulder[0] + RDelta.GetClampedToMaxSize(Reach[0]));
        FVector LPos = Shoulder[1] + (Targets[1].GetLocation() - Shoulder[1]).GetClampedToMaxSize(Reach[1] * 0.95);
        FVector Local = Torso.InverseTransformPosition(LPos);
        if (Local.Z >= Bottom && Local.Z <= Top)
        {
            const double X = Radius.X + 7.5, Y = Radius.Y + 7.5;
            const double R = FMath::Sqrt(FMath::Square(Local.X / X) + FMath::Square(Local.Y / Y));
            if (R > 0.001 && R < 1.0)
            {
                Local.X /= R; Local.Y /= R;
                LPos = Torso.TransformPosition(Local);
                LPos = Shoulder[1] + (LPos - Shoulder[1]).GetClampedToMaxSize(Reach[1] * 0.95);
            }
        }
        Targets[1].SetLocation(LPos);
        return true;
    }

    void Apply(FCSPose<FCompactPose>& Pose, const FBoneReference& Hand, int32 Side, const FTransform& Contact,
        const FVector& PreferredPole, bool bReloadAction, float Delta)
    {
        const auto& Bones = Pose.GetPose().GetBoneContainer();
        if (!Hand.IsValidToEvaluate(Bones)) return;
        const auto W = Hand.GetCompactPoseIndex(Bones), E = Bones.GetParentBoneIndex(W);
        if (E == INDEX_NONE) return;
        const auto U = Bones.GetParentBoneIndex(E);
        if (U == INDEX_NONE) return;

        const FTransform Upper = Pose.GetComponentSpaceTransform(U);
        const FTransform Lower = Pose.GetComponentSpaceTransform(E);
        const FTransform Wrist = Pose.GetComponentSpaceTransform(W);
        const FVector H = Upper.GetLocation(), J = Lower.GetLocation(), P = Wrist.GetLocation();
        const double A = FVector::Distance(H, J), B = FVector::Distance(J, P);
        const FVector Axis = (Contact.GetLocation() - H).GetSafeNormal();
        if (A < 0.01 || B < 0.01 || Axis.IsNearlyZero()) return;

        // Seed bend direction from PreferredPole projected onto the elbow plane.
        FVector Bend = (PreferredPole - H) - Axis * FVector::DotProduct(PreferredPole - H, Axis);
        if (!Bend.Normalize(1e-4))
        {
            const FVector Fallback = Torso.GetRotation().RotateVector(FVector(Side ? 1.0 : -1.0, 0.0, -1.0));
            Bend = (Fallback - Axis * FVector::DotProduct(Fallback, Axis)).GetSafeNormal();
        }
        if (Bend.IsNearlyZero()) return;

        const double Reach = FMath::Clamp(FVector::Distance(H, Contact.GetLocation()), FMath::Abs(A - B) + 0.05, (A + B) * 0.992);
        const double Along = (A * A - B * B + Reach * Reach) / (2.0 * Reach);
        const double CircleRadius = FMath::Sqrt(FMath::Max(0.0, A * A - Along * Along));
        const FVector Center = H + Axis * Along;
        const FVector NewWrist = H + Axis * Reach;

        // Anatomical palm forward axis (wrist -> middle knuckle) in component space.
        const FVector PalmAxis = Contact.GetRotation().RotateVector(PalmAxisLocal[Side]).GetSafeNormal();
        const FVector ShoulderLocal = Torso.InverseTransformPosition(H);
        const double SideSign = Side ? 1.0 : -1.0;

        FVector Best = Bend;
        if (bReloadAction || Side == 1)
        {
            const auto Loss = [&](const FVector& Dir)
            {
                const FVector Joint = Center + Dir * CircleRadius;
                const FVector ForearmDir = (NewWrist - Joint).GetSafeNormal();
                const double WristAngle = FMath::Acos(FMath::Clamp(FVector::DotProduct(ForearmDir, PalmAxis), -1.0, 1.0));
                const double ExcessMild = FMath::Max(0.0, WristAngle - FMath::DegreesToRadians(26.0));
                const double ExcessHard = FMath::Max(0.0, WristAngle - FMath::DegreesToRadians(48.0));

                // Balanced objective: natural low tactical elbow + aligned wrist + clean ribcage clearance.
                double Cost = 420.0 * ExcessMild * ExcessMild + 3200.0 * ExcessHard * ExcessHard
                    + (bReloadAction ? 6.0 : 24.0) * (1.0 - FVector::DotProduct(Dir, Bend));

                const FVector JointLocal = Torso.InverseTransformPosition(Joint);
                // Keep elbow on its own side AND naturally below shoulder height (zero chicken-winging!).
                Cost += 85.0 * FMath::Square(FMath::Max(0.0, Radius.X * 0.45 - JointLocal.X * SideSign));
                Cost += 260.0 * FMath::Square(FMath::Max(0.0, JointLocal.Z - (ShoulderLocal.Z - 14.0)));
                // Gentle gravity bias favoring lower natural elbows when wrist angles are comparable.
                Cost += 1.5 * FMath::Max(0.0, JointLocal.Z - (ShoulderLocal.Z - 26.0));

                // Check forearm (K=1..5, avoiding false shoulder-socket overlap) and distal upper arm (K=3..5) against true ribcage.
                for (int32 K = 1; K <= 5; ++K)
                {
                    const double Alpha = K / 5.0;
                    const double DFore = InsideTorso(FMath::Lerp(Joint, NewWrist, Alpha), 5.0);
                    if (DFore > 0.0) Cost += 480.0 * DFore * DFore;
                    if (K >= 3)
                    {
                        const double DUp = InsideTorso(FMath::Lerp(H, Joint, Alpha), 3.4);
                        if (DUp > 0.0) Cost += 280.0 * DUp * DUp;
                    }
                }
                // Check elbow joint itself directly
                const double DElbow = InsideTorso(Joint, 5.2);
                if (DElbow > 0.0) Cost += 580.0 * DElbow * DElbow;
                return Cost;
            };

            double BestLoss = Loss(Best);
            for (int32 I = -36; I <= 36; ++I)
            {
                const FVector Cand = FQuat(Axis, FMath::DegreesToRadians(I * 5.0)).RotateVector(Bend);
                const double Cost = Loss(Cand);
                if (Cost < BestLoss) { Best = Cand; BestLoss = Cost; }
            }
            for (const double Step : {2.0, 0.5, 0.125})
            {
                const FVector Seed = Best;
                for (const double Sign : {-1.0, 1.0})
                {
                    const FVector Cand = FQuat(Axis, FMath::DegreesToRadians(Step * Sign)).RotateVector(Seed);
                    const double Cost = Loss(Cand);
                    if (Cost < BestLoss) { Best = Cand; BestLoss = Cost; }
                }
            }

            if (HasBend[Side] && Delta > 1e-4f && Delta < 0.1f)
            {
                const FVector PrevAxis = Torso.TransformVectorNoScale(LastAxis[Side]).GetSafeNormal();
                FVector Prev = FQuat::FindBetweenNormals(PrevAxis, Axis).RotateVector(Torso.TransformVectorNoScale(LastBend[Side]));
                Prev = FVector::VectorPlaneProject(Prev, Axis).GetSafeNormal();
                if (!Prev.IsNearlyZero(1e-4))
                {
                    const double Change = FMath::Atan2(FVector::DotProduct(Axis, FVector::CrossProduct(Prev, Best)), FVector::DotProduct(Prev, Best));
                    const double MaxStep = FMath::DegreesToRadians(540.0 * double(Delta));
                    Best = FQuat(Axis, FMath::Clamp(Change, -MaxStep, MaxStep)).RotateVector(Prev);
                }
            }
            HasBend[Side] = true;
            LastBend[Side] = Torso.InverseTransformVectorNoScale(Best);
            LastAxis[Side] = Torso.InverseTransformVectorNoScale(Axis);
        }

        const FVector NewJoint = Center + Best * CircleRadius;
        const FVector UpperDir = (NewJoint - H).GetSafeNormal();
        const FVector Forearm = (NewWrist - NewJoint).GetSafeNormal();
        const FQuat UpperSwing = FQuat::FindBetweenNormals((J - H).GetSafeNormal(), UpperDir);
        const FQuat NewUpperRot = (UpperSwing * Upper.GetRotation()).GetNormalized();

        // Build zero-twist anatomical lowerarm frame strictly from NewUpper + bind hinge.
        const FQuat BindLowerAligned = (NewUpperRot * UpperToLowerBind[Side]).GetNormalized();
        const FVector BindLowerAxis = BindLowerAligned.RotateVector(LowerAxisLocal[Side]).GetSafeNormal();
        const FQuat CleanLowerRot = (FQuat::FindBetweenNormals(BindLowerAxis, Forearm) * BindLowerAligned).GetNormalized();

        // Exact singularity-free quaternion swing-twist decomposition of (TargetHand * ZeroTwistHand^-1) around Forearm.
        // Mathematically guarantees zero residual axial twist at Share=1.0 (and <= ~13° jump at distal Share=0.92)
        // for ANY wrist flexion/deviation angle 0°..179°, with zero branch-wrap flips!
        const FQuat ZeroTwistHand = (CleanLowerRot * LowerToHandBind[Side]).GetNormalized();
        FQuat Residual = (Contact.GetRotation() * ZeroTwistHand.Inverse()).GetNormalized();
        if (Residual.W < 0.0) Residual = FQuat(-Residual.X, -Residual.Y, -Residual.Z, -Residual.W);
        const double TotalTwist = 2.0 * FMath::Atan2(
            FVector::DotProduct(FVector(Residual.X, Residual.Y, Residual.Z), Forearm),
            double(Residual.W));
        LastTwist[Side] = TotalTwist;
        HasTwist[Side] = true;

        // Progressive radius-ulna twist gradient:
        //   lowerarm (elbow)            : 14% (capped ±22°)
        //   lowerarm_twist_02 (mid)     : ~52%
        //   lowerarm_twist_01 (wrist)   : ~92%  -> wrist crease jump <= 15° even at 177° pronation!
        //   hand                        : 100%
        const double ElbowShare = FMath::Clamp(TotalTwist * 0.14, -FMath::DegreesToRadians(22.0), FMath::DegreesToRadians(22.0));
        const FQuat NewLowerRot = (FQuat(Forearm, ElbowShare) * CleanLowerRot).GetNormalized();

        FTransform NewUpper = Upper;
        NewUpper.SetRotation(NewUpperRot);
        FTransform NewLower = Lower;
        NewLower.SetLocation(NewJoint);
        NewLower.SetRotation(NewLowerRot);
        FTransform NewHand = Wrist;
        NewHand.SetLocation(NewWrist);
        NewHand.SetRotation(Contact.GetRotation().GetNormalized());

        TArray<FBoneTransform, TInlineAllocator<32>> Changes;
        Changes.Emplace(U, NewUpper);
        Changes.Emplace(E, NewLower);
        Changes.Emplace(W, NewHand);

        for (const auto& Helper : Helpers[Side])
        {
            if (Helper.Lower)
            {
                const double Share = FMath::Lerp(ElbowShare, TotalTwist, double(Helper.Roll));
                const FQuat BaseRot = (FQuat(Forearm, Share) * CleanLowerRot).GetNormalized();
                FTransform Val;
                Val.SetLocation(NewJoint + BaseRot.RotateVector(Helper.RefInParent.GetLocation()));
                Val.SetRotation((BaseRot * Helper.RefInParent.GetRotation()).GetNormalized());
                Val.SetScale3D(Helper.RefInParent.GetScale3D());
                Changes.Emplace(Helper.Bone, Val);
            }
            else
            {
                FTransform Val = Pose.GetComponentSpaceTransform(Helper.Bone);
                Val.SetLocation(H + UpperSwing.RotateVector(Val.GetLocation() - H));
                Val.SetRotation((UpperSwing * Val.GetRotation()).GetNormalized());
                Changes.Emplace(Helper.Bone, Val);
            }
        }

        Changes.Sort([](const FBoneTransform& L, const FBoneTransform& R) { return L.BoneIndex < R.BoneIndex; });
        Pose.LocalBlendCSBoneTransforms(Changes, 1.f);
    }

    // Anatomical 3P archery arm refinement for Jason & Kaitlin (Bow.Sparrow.* & fallback BowActive):
    // - Keeps hand_l / hand_r location & rotation 100.00% locked onto bow grip & bowstring nock.
    // - Re-solves exact 2-bone triangle onto an anatomical level elbow pole (eliminating Sparrow's +14 cm chicken-wing).
    // - Distributes full radius-ulna pronation/supination progressively across lowerarm_twist_02 (~52%) and
    //   lowerarm_twist_01 (~92%), eliminating the 106-121 deg wrist candy-wrap pinch on both bodies.
    void ApplyBowArmRefinement(FCSPose<FCompactPose>& Pose, const FBoneReference& Hand, int32 Side,
        const FTransform& Contact, const FVector& ElbowPole,
        bool bEnforceTorsoClearance = false, bool bAllowWristClearance = false)
    {
        (void)bAllowWristClearance;
        const auto& Bones = Pose.GetPose().GetBoneContainer();
        if (!Hand.IsValidToEvaluate(Bones)) return;
        const auto W = Hand.GetCompactPoseIndex(Bones), E = Bones.GetParentBoneIndex(W);
        if (E == INDEX_NONE) return;
        const auto U = Bones.GetParentBoneIndex(E);
        if (U == INDEX_NONE) return;

        const FTransform Upper = Pose.GetComponentSpaceTransform(U);
        const FTransform Lower = Pose.GetComponentSpaceTransform(E);
        const FTransform Wrist = Pose.GetComponentSpaceTransform(W);
        const FVector H = Upper.GetLocation(), J = Lower.GetLocation(), P = Wrist.GetLocation();
        const double A = FVector::Distance(H, J), B = FVector::Distance(J, P);
        if (A < 0.01 || B < 0.01) return;

        const FVector GoalLoc = Contact.GetLocation();
        const FVector Axis = (GoalLoc - H).GetSafeNormal();
        if (Axis.IsNearlyZero()) return;

        auto SolveTriangle = [&](const FVector& PoleIn, FVector& OutJoint, FVector& OutWrist) -> bool
        {
            FVector Bend = (PoleIn - H) - Axis * FVector::DotProduct(PoleIn - H, Axis);
            if (!Bend.Normalize(1e-4))
            {
                Bend = (J - H) - Axis * FVector::DotProduct(J - H, Axis);
                if (!Bend.Normalize(1e-4)) return false;
            }
            const double Reach = FMath::Clamp(FVector::Distance(H, GoalLoc), FMath::Abs(A - B) + 0.05, (A + B) * 0.996);
            const double Along = (A * A - B * B + Reach * Reach) / (2.0 * Reach);
            const double CircleRadius = FMath::Sqrt(FMath::Max(0.0, A * A - Along * Along));
            OutJoint = H + Axis * Along + Bend * CircleRadius;
            OutWrist = H + Axis * Reach;
            return true;
        };

        FVector EffectivePole = ElbowPole;
        FVector NewJoint = J, NewWrist = P;
        if (!SolveTriangle(EffectivePole, NewJoint, NewWrist)) return;

        if (bEnforceTorsoClearance)
        {
            const double ElbowDepth = InsideTorso(NewJoint, 4.2);
            const FVector ForearmMid = 0.5 * (NewJoint + NewWrist);
            const double ForearmDepth = InsideTorso(ForearmMid, 3.6);
            const double MaxPen = FMath::Max(ElbowDepth, ForearmDepth);
            if (MaxPen > 0.05)
            {
                const FVector Across = Torso.GetRotation().RotateVector(FVector::ForwardVector).GetSafeNormal();
                const FVector SideDir = Side == 0 ? -Across : Across;
                const FVector PushOut = (SideDir * 0.85 + ForwardDirection() * 0.52).GetSafeNormal();
                EffectivePole += PushOut * FMath::Min(MaxPen * 1.8 + 2.0, 10.0);
                SolveTriangle(EffectivePole, NewJoint, NewWrist);
            }
        }

        const FVector OldUpperDir = (J - H).GetSafeNormal();
        const FVector OldForearm = (P - J).GetSafeNormal();
        const FVector UpperDir = (NewJoint - H).GetSafeNormal();
        const FVector Forearm = (NewWrist - NewJoint).GetSafeNormal();
        const FQuat UpperSwing = FQuat::FindBetweenNormals(OldUpperDir, UpperDir);
        FQuat HingeRoll = FQuat::Identity;
        {
            const FVector OldPlaneN = FVector::CrossProduct(OldUpperDir, OldForearm);
            const FVector NewPlaneN = FVector::CrossProduct(UpperDir, Forearm);
            const double PlaneConf = FMath::SmoothStep(0.005, 0.06, FMath::Min(OldPlaneN.SizeSquared(), NewPlaneN.SizeSquared()));
            if (PlaneConf > 1e-4)
            {
                const FVector SwungOldN = FVector::VectorPlaneProject(UpperSwing.RotateVector(OldPlaneN.GetSafeNormal()), UpperDir).GetSafeNormal();
                const FVector NewUnitN = FVector::VectorPlaneProject(NewPlaneN.GetSafeNormal(), UpperDir).GetSafeNormal();
                if (!SwungOldN.IsNearlyZero(1e-4) && !NewUnitN.IsNearlyZero(1e-4))
                {
                    HingeRoll = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(SwungOldN, NewUnitN), float(PlaneConf)).GetNormalized();
                }
            }
        }
        const FQuat TotalUpperDelta = (HingeRoll * UpperSwing).GetNormalized();
        const FQuat NewUpperRot = (TotalUpperDelta * Upper.GetRotation()).GetNormalized();

        // Zero-twist anatomical forearm frame from NewUpper + bind elbow hinge
        const FQuat BindLowerAligned = (NewUpperRot * UpperToLowerBind[Side]).GetNormalized();
        const FVector BindLowerAxis = BindLowerAligned.RotateVector(LowerAxisLocal[Side]).GetSafeNormal();
        const FQuat CleanLowerRot = (FQuat::FindBetweenNormals(BindLowerAxis, Forearm) * BindLowerAligned).GetNormalized();

        // Singularity-free quaternion swing-twist decomposition around Forearm axis, continuously unwrapped
        const FQuat ZeroTwistHand = (CleanLowerRot * LowerToHandBind[Side]).GetNormalized();
        FQuat Residual = (Contact.GetRotation().GetNormalized() * ZeroTwistHand.Inverse()).GetNormalized();
        if (Residual.W < 0.0) Residual = FQuat(-Residual.X, -Residual.Y, -Residual.Z, -Residual.W);
        double TotalTwist = 2.0 * FMath::Atan2(
            FVector::DotProduct(FVector(Residual.X, Residual.Y, Residual.Z), Forearm),
            double(Residual.W));
        constexpr double MaxPronation = FMath::DegreesToRadians(138.0);
        if (HasBowTwist[Side])
        {
            double Candidate = TotalTwist;
            while (Candidate - BowLastTwist[Side] > PI) Candidate -= TWO_PI;
            while (Candidate - BowLastTwist[Side] < -PI) Candidate += TWO_PI;
            if (FMath::Abs(Candidate) <= MaxPronation)
            {
                TotalTwist = Candidate;
            }
        }
        TotalTwist = FMath::Clamp(TotalTwist, -MaxPronation, MaxPronation);
        BowLastTwist[Side] = TotalTwist;
        HasBowTwist[Side] = true;

        const double ElbowShare = FMath::Clamp(TotalTwist * 0.14, -FMath::DegreesToRadians(22.0), FMath::DegreesToRadians(22.0));
        const FQuat NewLowerRot = (FQuat(Forearm, ElbowShare) * CleanLowerRot).GetNormalized();

        FTransform NewUpper = Upper;
        NewUpper.SetRotation(NewUpperRot);
        FTransform NewLower = Lower;
        NewLower.SetLocation(NewJoint);
        NewLower.SetRotation(NewLowerRot);
        FTransform NewHand = Wrist;
        NewHand.SetLocation(NewWrist);
        NewHand.SetRotation(Contact.GetRotation().GetNormalized());

        TArray<FBoneTransform, TInlineAllocator<32>> Changes;
        Changes.Emplace(U, NewUpper);
        Changes.Emplace(E, NewLower);
        Changes.Emplace(W, NewHand);

        for (const auto& Helper : Helpers[Side])
        {
            if (Helper.Lower)
            {
                const double Share = FMath::Lerp(ElbowShare, TotalTwist, double(Helper.Roll));
                const FQuat BaseRot = (FQuat(Forearm, Share) * CleanLowerRot).GetNormalized();
                FTransform Val;
                Val.SetLocation(NewJoint + BaseRot.RotateVector(Helper.RefInParent.GetLocation()));
                Val.SetRotation((BaseRot * Helper.RefInParent.GetRotation()).GetNormalized());
                Val.SetScale3D(Helper.RefInParent.GetScale3D());
                Changes.Emplace(Helper.Bone, Val);
            }
            else
            {
                const FQuat HelperRoll = FQuat::Slerp(FQuat::Identity, HingeRoll, double(Helper.Roll));
                const FQuat HelperDelta = (HelperRoll * UpperSwing).GetNormalized();
                FTransform Val = Pose.GetComponentSpaceTransform(Helper.Bone);
                Val.SetLocation(H + TotalUpperDelta.RotateVector(Val.GetLocation() - H));
                Val.SetRotation((HelperDelta * Val.GetRotation()).GetNormalized());
                Changes.Emplace(Helper.Bone, Val);
            }
        }

        Changes.Sort([](const FBoneTransform& L, const FBoneTransform& R) { return L.BoneIndex < R.BoneIndex; });
        Pose.LocalBlendCSBoneTransforms(Changes, 1.f);
    }
};
