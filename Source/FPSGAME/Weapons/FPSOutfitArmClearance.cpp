#include "FPSOutfitArmClearance.h"
#include "ASH12SupportArm.h"
#include "ASH12Eclipse.h"
#include "FPSGunplayAnimInstance.h"
#include "PKMLowpolyWeaponAssets.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "M870ArmOpeningControls.inl"
#include "PKMArmOpeningControls.inl"
#include "MW19DrumArm.inl"
#include "ResonanceGripR2.inl"

namespace
{
// Match the neutral fore-end hold to the two ends of PKM ReloadR6. In a
// blend, even correct keys can pass through the seated box on the idle side.
// Work in cm along WPN_root's axes (the skeleton has a scaled root).
void KeepPKMStockHoldClear(const FReferenceSkeleton& Ref, TArray<FTransform>& Pose,
    int32 Upper, int32 Lower, int32 Hand, const TArray<int32>& UpperChain, const TArray<int32>& LowerChain)
{
    static const FName ReceiverName(TEXT("WPN_root"));
    const int32 Receiver = Ref.FindBoneIndex(ReceiverName);
    if (!Pose.IsValidIndex(Receiver) || !Pose.IsValidIndex(Lower)) return;
    const FTransform& Frame = Pose[Receiver];
    const FVector Wrist = Pose[Hand].GetLocation();
    const FVector Grip = Frame.InverseTransformPositionNoScale(Wrist);
    // Only the factory hold uses this wrist station. Do not steer the hand
    // during lid/belt manipulation or while reaching for another grip.
    const double DistanceSq = FVector::DistSquared(Grip, FVector(3.95, 31.19, .17));
    if (DistanceSq >= 1.0) return;
    const FVector Elbow = Pose[Lower].GetLocation();
    const FVector Forearm = Elbow - Wrist;
    const FVector Local = Frame.GetRotation().UnrotateVector(Forearm);
    constexpr double LimitY = -3.8;
    if (Local.Y >= LimitY || Local.X < 10. || Local.Z > -8.) return;
    const double ReachSq = Forearm.SizeSquared() - LimitY * LimitY;
    if (ReachSq <= UE_SMALL_NUMBER) return;
    const double Weight = 1. - FMath::SmoothStep(.04, 1., DistanceSq);
    const double Scale = FMath::Sqrt(ReachSq / (Local.X * Local.X + Local.Z * Local.Z));
    const FVector Goal = Frame.GetRotation().RotateVector(FVector(Local.X * Scale, LimitY, Local.Z * Scale));
    const FQuat Swing = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(
        Forearm.GetSafeNormal(), Goal.GetSafeNormal()), Weight).GetNormalized();
    const FVector NewElbow = Wrist + Swing.RotateVector(Forearm);
    const FVector Shoulder = Pose[Upper].GetLocation();
    const double Drop = Weight * FMath::Clamp((LimitY - Local.Y) / 6.43, 0., 1.);
    const FQuat Lift = FQuat::FindBetweenNormals((Shoulder - Elbow).GetSafeNormal(),
        (Shoulder - NewElbow + FVector(0., 1.2, -2.6) * Drop).GetSafeNormal());
    const auto MoveSegment = [&](const TArray<int32>& Bones, const FQuat& Delta)
    {
        for (const int32 Bone : Bones)
        {
            FTransform& T = Pose[Bone];
            T.SetLocation(NewElbow + Delta.RotateVector(T.GetLocation() - Elbow));
            T.SetRotation((Delta * T.GetRotation()).GetNormalized());
        }
    };
    MoveSegment(UpperChain, Lift);
    MoveSegment(LowerChain, Swing);
}

FQuat M870OpeningRetreat(const FTransform& Clavicle,const FTransform& Upper,
    const FVector& Wrist,const FTransform& MeshToCamera,double VerticalTangent)
{
    // Fixed authored rim controls, not a bounding box: the empty box corners
    // would lower the already-safe idle arm by another 7-9 degrees.
    constexpr int32 Count=UE_ARRAY_COUNT(M870ArmOpening::Controls);
    FVector Points[Count];FVector Centre=FVector::ZeroVector;
    const FVector Normal=FVector(VerticalTangent,0.,1.).GetSafeNormal();
    double Maximum=-DBL_MAX,Forward=-DBL_MAX;
    for(int32 I=0;I<Count;++I)
    {
        const auto& Control=M870ArmOpening::Controls[I];
        const FVector Point=FMath::Lerp(Clavicle.TransformPosition(FVector(Control.Clavicle)),
            Upper.TransformPosition(FVector(Control.Upper)),double(Control.UpperWeight));
        Points[I]=MeshToCamera.TransformPosition(Point);Centre+=Points[I];
        Maximum=FMath::Max(Maximum,FVector::DotProduct(Points[I],Normal));
        Forward=FMath::Max(Forward,Points[I].X);
    }
    // One centimetre of advance warning, with zero slope at its entry, keeps
    // the actual lip below the bottom plane through inspection/reload blends.
    const double Distance=FMath::Max(0.,Maximum+1.);
    const double Retreat=Distance*Distance/(Distance+.75);
    if(Forward<0.||Retreat<UE_SMALL_NUMBER)return FQuat::Identity;
    const FVector Pivot=MeshToCamera.TransformPosition(Wrist);
    const FVector Axis=FVector::CrossProduct(Normal,Centre/double(Count)-Pivot).GetSafeNormal();
    if(Axis.IsNearlyZero())return FQuat::Identity;
    double Constant[Count],Cosine[Count],Sine[Count];
    const double NormalAxis=FVector::DotProduct(Normal,Axis);
    const double NormalPivot=FVector::DotProduct(Normal,Pivot);
    for(int32 I=0;I<Count;++I)
    {
        const FVector Reach=Points[I]-Pivot;
        const double Axial=NormalAxis*FVector::DotProduct(Reach,Axis);
        Constant[I]=NormalPivot+Axial;
        Cosine[I]=FVector::DotProduct(Reach,Normal)-Axial;
        Sine[I]=FVector::DotProduct(FVector::CrossProduct(Axis,Reach),Normal);
    }
    // Solve a small rigid rotation of the whole bent arm about its fixed hand.
    // The requested saved poses need at most 12 degrees; retain a bounded limit.
    double Low=0.,High=FMath::DegreesToRadians(35.);
    const double Target=Maximum-Retreat;
    for(int32 Step=0;Step<12;++Step)
    {
        const double Mid=(Low+High)*.5;double Sin,Cos;FMath::SinCos(&Sin,&Cos,Mid);
        double Height=-DBL_MAX;
        for(int32 I=0;I<Count;++I)Height=FMath::Max(Height,Constant[I]+Cosine[I]*Cos+Sine[I]*Sin);
        if(Height>Target)Low=Mid;else High=Mid;
    }
    const FQuat CameraRotation(Axis,High);
    return (MeshToCamera.GetRotation().Inverse()*CameraRotation*MeshToCamera.GetRotation()).GetNormalized();
}

FQuat PKMOpeningRetreat(const FTransform& Clavicle, const FTransform& Twist1, const FTransform& Twist2,
    const FVector& Wrist, const FTransform& MeshToCamera, double VerticalTangent, double HorizontalTangent, bool bSleeved)
{
    // Exact SK_PKM_Manny_Modular left-shoulder opening rim (bare) plus modular
    // armored/heavy sleeve proximal envelope (sleeved). Solved in camera space
    // about the fixed hand_l wrist pivot so hand/fingers/elbow/weapon stay untouched.
    constexpr int32 MaxControls = UE_ARRAY_COUNT(PKMArmOpening::Controls);
    const int32 Count = bSleeved ? MaxControls : PKMArmOpening::BareCount;
    FVector Points[MaxControls];
    double Depth[MaxControls];
    double ExcessBot[MaxControls];
    double ExcessLeft[MaxControls];
    const FVector BotNormal = FVector(VerticalTangent, 0., 1.).GetSafeNormal();
    const FVector LeftNormal = FVector(HorizontalTangent, 1., 0.).GetSafeNormal();
    const double WarnBot = bSleeved ? 1.4 : 1.5;
    constexpr double WarnLeft = 1.2;
    constexpr double Soft = 0.75;
    double MaxDepth = 0.;
    for (int32 I = 0; I < Count; ++I)
    {
        const auto& C = PKMArmOpening::Controls[I];
        FVector Local = FVector::ZeroVector;
        if (C.WClavicle > 0.f) Local += Clavicle.TransformPosition(FVector(C.Clavicle)) * double(C.WClavicle);
        if (C.WTwist1 > 0.f) Local += Twist1.TransformPosition(FVector(C.Twist1)) * double(C.WTwist1);
        if (C.WTwist2 > 0.f) Local += Twist2.TransformPosition(FVector(C.Twist2)) * double(C.WTwist2);
        const FVector P = MeshToCamera.TransformPosition(Local);
        Points[I] = P;
        const double Front = FMath::SmoothStep(-2., 4., P.X);
        const double EB = FMath::Max(0., FVector::DotProduct(P, BotNormal) + WarnBot) * Front;
        const double EL = FMath::Max(0., FVector::DotProduct(P, LeftNormal) + WarnLeft) * Front;
        ExcessBot[I] = EB;
        ExcessLeft[I] = EL;
        const double D = (EB > 0. && EL > 0.) ? (EB * EL) / FMath::Sqrt(EB * EB + EL * EL + 1e-8) : 0.;
        Depth[I] = D;
        MaxDepth = FMath::Max(MaxDepth, D);
    }
    if (MaxDepth < 1e-6) return FQuat::Identity;
    const double Retreat = (MaxDepth * MaxDepth) / (MaxDepth + Soft);
    const double TargetDepth = FMath::Max(0., MaxDepth - Retreat);
    double WeightSum = 0., BotBias = 0., LeftBias = 0.;
    FVector Centre = FVector::ZeroVector;
    for (int32 I = 0; I < Count; ++I)
    {
        if (Depth[I] <= 1e-6) continue;
        const double Ratio = Depth[I] / MaxDepth;
        const double W = (Ratio * Ratio) * (Ratio * Ratio) + 1e-6;
        const double A = ExcessBot[I], B = ExcessLeft[I];
        const double S = A * A + B * B + 1e-8;
        const double InvDen = 1. / (S * FMath::Sqrt(S));
        WeightSum += W;
        BotBias += W * (B * B * B * InvDen);
        LeftBias += W * (A * A * A * InvDen);
        Centre += Points[I] * W;
    }
    if (WeightSum <= UE_SMALL_NUMBER) return FQuat::Identity;
    const FVector EscapeNormal = (BotNormal * (BotBias / WeightSum) + LeftNormal * (LeftBias / WeightSum)).GetSafeNormal();
    const FVector Pivot = MeshToCamera.TransformPosition(Wrist);
    const FVector Axis = FVector::CrossProduct(EscapeNormal, Centre / WeightSum - Pivot).GetSafeNormal();
    if (Axis.IsNearlyZero()) return FQuat::Identity;

    FVector Reach[MaxControls];
    FVector AxisReach[MaxControls];
    FVector CrossReach[MaxControls];
    for (int32 I = 0; I < Count; ++I)
    {
        const FVector R = Points[I] - Pivot;
        const FVector Par = Axis * FVector::DotProduct(Axis, R);
        Reach[I] = R - Par;
        AxisReach[I] = Pivot + Par;
        CrossReach[I] = FVector::CrossProduct(Axis, R);
    }
    const auto EvalDepth = [&](double Theta)
    {
        double Sin, Cos;
        FMath::SinCos(&Sin, &Cos, Theta);
        double Peak = 0.;
        for (int32 I = 0; I < Count; ++I)
        {
            const FVector P = AxisReach[I] + Reach[I] * Cos + CrossReach[I] * Sin;
            const double Front = FMath::SmoothStep(-2., 4., P.X);
            if (Front <= 0.) continue;
            const double EB = FMath::Max(0., FVector::DotProduct(P, BotNormal) + WarnBot) * Front;
            if (EB <= 0.) continue;
            const double EL = FMath::Max(0., FVector::DotProduct(P, LeftNormal) + WarnLeft) * Front;
            if (EL <= 0.) continue;
            const double D = (EB * EL) / FMath::Sqrt(EB * EB + EL * EL + 1e-8);
            Peak = FMath::Max(Peak, D);
        }
        return Peak;
    };

    // Monotone-safe bracketed search: stops if depth begins rising, so extreme
    // poses can never saturate to the angle limit or cause wrist snap.
    constexpr int32 CoarseSteps = 12;
    const double MaxRad = FMath::DegreesToRadians(24.);
    double BestTheta = 0., BestDepth = MaxDepth, PrevTheta = 0., PrevDepth = MaxDepth;
    bool bBracketed = false;
    double Low = 0., High = 0.;
    for (int32 K = 1; K <= CoarseSteps; ++K)
    {
        const double Th = MaxRad * (double(K) / double(CoarseSteps));
        const double D = EvalDepth(Th);
        if (D <= TargetDepth)
        {
            Low = PrevTheta;
            High = Th;
            BestTheta = Th;
            BestDepth = D;
            bBracketed = true;
            break;
        }
        if (D < BestDepth)
        {
            BestTheta = Th;
            BestDepth = D;
        }
        else if (D > PrevDepth + 1e-4)
        {
            break;
        }
        PrevTheta = Th;
        PrevDepth = D;
    }
    if (bBracketed)
    {
        for (int32 Step = 0; Step < 7; ++Step)
        {
            const double Mid = (Low + High) * .5;
            if (EvalDepth(Mid) > TargetDepth) Low = Mid;
            else High = Mid;
        }
        BestTheta = High;
    }
    return BestTheta > 1e-5 ? FQuat(Axis, BestTheta) : FQuat::Identity;
}
}

void FFPSOutfitArmClearance::Cache(USkeletalMeshComponent& Mesh)
{
    CachedMesh = Mesh.GetSkeletalMeshAsset();
    Oden.Reset();
    Resonance.Reset();
    ResetPKM();
    if (ASH12Eclipse::Matches(&Mesh))
    {
        Oden=MakeShared<FASH12SupportArm>();
        Oden->Cache(*CachedMesh.Get());
    }
    Camera = Mesh.GetOwner()->FindComponentByClass<UCameraComponent>();
    Outfit = Mesh.GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>();
    const FReferenceSkeleton& Ref = CachedMesh->GetRefSkeleton();
    for (int32 Side = 0; Side < 2; ++Side)
    {
        FArm& Arm = Arms[Side];
        Arm = FArm();
        const TCHAR* Suffix = Side == 0 ? TEXT("l") : TEXT("r");
        const auto Bone = [&](const TCHAR* Prefix)
        { return Ref.FindBoneIndex(FName(*FString::Printf(TEXT("%s_%s"), Prefix, Suffix))); };
        const int32 Clavicle = Bone(TEXT("clavicle"));
        Arm.Clavicle = Clavicle;
        Arm.Upper = Bone(TEXT("upperarm"));
        Arm.UpperTwist1 = Bone(TEXT("upperarm_twist_01"));
        Arm.UpperTwist2 = Bone(TEXT("upperarm_twist_02"));
        Arm.Lower = Bone(TEXT("lowerarm"));
        Arm.Hand = Bone(TEXT("hand"));
        if (Clavicle == INDEX_NONE || Arm.Upper == INDEX_NONE || Arm.Lower == INDEX_NONE || Arm.Hand == INDEX_NONE)
            continue;
        for (int32 I = 0; I < Ref.GetNum(); ++I)
        {
            if (I == Arm.Hand || Ref.BoneIsChildOf(I, Arm.Hand)) continue;
            if (I == Arm.Lower || Ref.BoneIsChildOf(I, Arm.Lower)) Arm.LowerBones.Add(I);
            else if (I == Clavicle || Ref.BoneIsChildOf(I, Clavicle)) Arm.UpperBones.Add(I);
        }
    }
}

void FFPSOutfitArmClearance::Apply(USkeletalMeshComponent& Mesh, TArray<FTransform>& Pose, bool bLeftOverridden)
{
    // Operate on the evaluated firearm leader, once, before followers receive it.
    // No animation loads, mesh readback, new tick or view-dependent mesh hiding.
    const auto* Asset = Mesh.GetSkeletalMeshAsset();
    if (!IsValid(Mesh.GetOwner()) || !IsValid(Asset) || Mesh.GetNetMode() == NM_DedicatedServer
        || !Mesh.bOnlyOwnerSee || Mesh.bOwnerNoSee || !Mesh.IsVisible() || Mesh.bHiddenInGame
        || !Cast<UFPSGunplayAnimInstance>(Mesh.GetAnimInstance()) || Pose.IsEmpty()
        || Pose.Num() != Asset->GetRefSkeleton().GetNum())
    {
        ResetPKM();
        return;
    }
    // Cached index lists are built in ascending skeleton order. An in-place
    // reimport can shorten the same mesh without changing its UObject address.
    const auto Stale = [&Pose](const FArm& Arm)
    {
        return (!Arm.UpperBones.IsEmpty() && !Pose.IsValidIndex(Arm.UpperBones.Last()))
            || (!Arm.LowerBones.IsEmpty() && !Pose.IsValidIndex(Arm.LowerBones.Last()));
    };
    if (CachedMesh.Get() != Asset || Stale(Arms[0]) || Stale(Arms[1])) Cache(Mesh);
    const auto* Equipment = Outfit.Get();
    const auto* View = Camera.Get();
    static const FName M870Viewmodel(TEXT("SK_M870_V7"));
    const bool bM870=CachedMesh->GetFName()==M870Viewmodel;
    const bool bChainmail=Equipment&&Equipment->IsChainmailEquipped();
    const bool bOden=Oden.IsValid() && Oden->Body!=INDEX_NONE && !bLeftOverridden;
    const bool bPKM=!bLeftOverridden && PKMLowpolyWeaponAssets::Matches(&Mesh);
    const AFPSGAMECharacter* Owner=Cast<AFPSGAMECharacter>(Mesh.GetOwner());
    if (!bLeftOverridden && Owner && Owner->AKMViewmodel.Get()==&Mesh && Owner->IsReloading())
    {
        const auto& Arm=Arms[0];
        MW19DrumArm::Join(Asset->GetRefSkeleton(),Pose,*CastChecked<UFPSGunplayAnimInstance>(Mesh.GetAnimInstance()),
            Arm.Upper,Arm.Lower,Arm.Hand,Arm.UpperBones,Arm.LowerBones);
    }
    const bool bResonance=!bLeftOverridden && Owner && Owner->AKMViewmodel.Get()==&Mesh && Owner->HasAngledForegrip();
    if(!bResonance && Resonance)Resonance->Reset();
    if (!View || (!bChainmail&&!bM870&&!bOden&&!bResonance&&!bPKM))
    {
        ResetPKM();
        return;
    }
    const USceneComponent* Frame = UPlayerKnockdownComponent::ViewmodelFrame(Mesh.GetOwner(), View, &Mesh);
    if (!IsValid(Frame)) { ResetPKM(); return; }
    const FTransform MeshToCamera = Mesh.GetComponentTransform().GetRelativeTransform(Frame->GetComponentTransform());
    if (bOden)
    {
        const double Tangent=FMath::Tan(FMath::DegreesToRadians(double(View->FieldOfView)*.5))
            /FMath::Max(.1,double(View->AspectRatio));
        Oden->Solve(Pose,MeshToCamera,Tangent,FASH12SupportArm::Equipped(Mesh),bChainmail,Oden->ReleaseTravel(Mesh));
    }
    bool bR2Solved=false;
    if(bResonance)
    {
        if(!Resonance)Resonance=MakeShared<FResonanceSupport>();
        const double VerticalFovTangent=FMath::Tan(FMath::DegreesToRadians(double(View->FieldOfView)*.5))
            /FMath::Max(.1,double(View->AspectRatio));
        bR2Solved=Resonance->Apply(Mesh,Pose,MeshToCamera,*CastChecked<UFPSGunplayAnimInstance>(Mesh.GetAnimInstance()),
            VerticalFovTangent,bChainmail);
    }
    const bool bPKMClearance = bPKM && !bR2Solved;
    if (!bPKMClearance) ResetPKM();
    for (int32 Side = (bOden||bR2Solved||bPKMClearance) ? 1 : 0; bChainmail&&Side < 2; ++Side)
    {
        const FArm& Arm = Arms[Side];
        if (!Pose.IsValidIndex(Arm.Upper) || !Pose.IsValidIndex(Arm.Lower) || !Pose.IsValidIndex(Arm.Hand)
            || Arm.UpperBones.IsEmpty()) continue;
        const FTransform OldUpper = Pose[Arm.Upper], OldLower = Pose[Arm.Lower];
        const FVector Shoulder = MeshToCamera.TransformPosition(OldUpper.GetLocation());
        const FVector Elbow = MeshToCamera.TransformPosition(OldLower.GetLocation());
        const FVector Hand = MeshToCamera.TransformPosition(Pose[Arm.Hand].GetLocation());
        // Thick sleeves and the forward-framed pistol/book pair can bring the
        // shoulder opening close to the eye. Continuous weights include ADS
        // transitions and reloads; no guessed clip time or optic-specific offset.
        // Start near the camera plane. The old X=-18 cm threshold also moved
        // shoulders behind the view during equip, melee and early reload.
        // Low shoulders remain part of the authored reload support.
        const double Weight = FMath::SmoothStep(-4., 4., Shoulder.X)
            * FMath::SmoothStep(-12., -4., Shoulder.Z)
            * (1. - FMath::SmoothStep(24., 40., FMath::Abs(Shoulder.Y)));
        if (Weight <= UE_SMALL_NUMBER) continue;
        const double UpperLength = FVector::Distance(Shoulder, Elbow);
        const double LowerLength = FVector::Distance(Elbow, Hand);
        if (UpperLength < 1. || LowerLength < 1.) continue;
        const double SideSign = Side == 0 ? -1. : 1.;
        FVector Target(FMath::Min(Shoulder.X, -10.),
            SideSign * FMath::Max(SideSign * Shoulder.Y, 18.), FMath::Min(Shoulder.Z, -18.));
        Target = FMath::Lerp(Shoulder, Target, Weight);
        // Rotate the authored shoulder/elbow chain as one shape about the
        // fixed wrist. Re-solving the elbow, even with a reach cap, changes
        // flexion and stretches skin/sleeve vertices weighted across the joint.
        const FVector AuthoredReach = Shoulder - Hand;
        const FVector DesiredReach = Target - Hand;
        if (AuthoredReach.IsNearlyZero() || DesiredReach.IsNearlyZero()) continue;
        const FQuat ReachRotation = FQuat::FindBetweenNormals(
            AuthoredReach.GetSafeNormal(), DesiredReach.GetSafeNormal());
        const FVector Wrist = Pose[Arm.Hand].GetLocation();
        const FQuat MeshReachRotation = (MeshToCamera.GetRotation().Inverse()
            * ReachRotation * MeshToCamera.GetRotation()).GetNormalized();
        FTransform NewUpper = OldUpper;
        NewUpper.SetLocation(Wrist + MeshReachRotation.RotateVector(OldUpper.GetLocation() - Wrist));
        NewUpper.SetRotation((MeshReachRotation * OldUpper.GetRotation()).GetNormalized());
        // Apply ONE rigid delta to both segments and all twist helpers. Their
        // relative transforms, scale and elbow shape remain authored. Hand,
        // finger and weapon transforms stay fixed; followers share this pose.
        for (int32 I : Arm.UpperBones) Pose[I] = Pose[I].GetRelativeTransform(OldUpper) * NewUpper;
        for (int32 I : Arm.LowerBones) Pose[I] = Pose[I].GetRelativeTransform(OldUpper) * NewUpper;
    }
    if(bM870)
    {
        const FArm& Arm=Arms[0];
        if(Arm.UpperBones.IsEmpty()||!Pose.IsValidIndex(Arm.Upper)||!Pose.IsValidIndex(Arm.Hand))return;
        // Reference skeleton parents precede children: the first cached upper
        // bone is the clavicle. Reuse the existing cache without changing layout.
        const int32 Clavicle=Arm.UpperBones[0];
        const double VerticalTangent=FMath::Tan(FMath::DegreesToRadians(double(View->FieldOfView)*.5))
            /FMath::Max(.1,double(View->AspectRatio));
        const FVector Wrist=Pose[Arm.Hand].GetLocation();
        const FQuat Rotation=M870OpeningRetreat(Pose[Clavicle],Pose[Arm.Upper],Wrist,MeshToCamera,VerticalTangent);
        if(Rotation.IsIdentity())return;
        const FTransform OldUpper=Pose[Arm.Upper];FTransform NewUpper=OldUpper;
        NewUpper.SetLocation(Wrist+Rotation.RotateVector(OldUpper.GetLocation()-Wrist));
        NewUpper.SetRotation((Rotation*OldUpper.GetRotation()).GetNormalized());
        for(int32 I:Arm.UpperBones)Pose[I]=Pose[I].GetRelativeTransform(OldUpper)*NewUpper;
        for(int32 I:Arm.LowerBones)Pose[I]=Pose[I].GetRelativeTransform(OldUpper)*NewUpper;
    }
    if (bPKMClearance)
    {
        const FArm& Arm = Arms[0];
        if (Arm.UpperBones.IsEmpty() || !Pose.IsValidIndex(Arm.Clavicle) || !Pose.IsValidIndex(Arm.Upper) || !Pose.IsValidIndex(Arm.Hand))
        {
            ResetPKM();
            return;
        }
        if (Owner && PKMLowpolyWeaponAssets::Matches(&Mesh) && Owner->AKMViewmodel.Get() == &Mesh)
            KeepPKMStockHoldClear(Asset->GetRefSkeleton(), Pose, Arm.Upper, Arm.Lower, Arm.Hand,
                Arm.UpperBones, Arm.LowerBones);
        double Aspect = FMath::Max(.1, double(View->AspectRatio));
        const double VerticalTangent = FMath::Tan(FMath::DegreesToRadians(double(View->FieldOfView) * .5)) / Aspect;
        const UWorld* World = Mesh.GetWorld();
        if (World)
        {
            if (const UGameViewportClient* Viewport = World->GetGameViewport())
            {
                FVector2D ViewportSize(0., 0.);
                Viewport->GetViewportSize(ViewportSize);
                if (ViewportSize.X > 1. && ViewportSize.Y > 1.)
                    Aspect = FMath::Max(Aspect, double(ViewportSize.X) / double(ViewportSize.Y));
            }
        }
        const double HorizontalTangent = VerticalTangent * Aspect;
        const bool bSleeved = bChainmail || (Equipment && !Equipment->EquippedOutfit(7).IsNone());
        const FTransform& Twist1 = Pose.IsValidIndex(Arm.UpperTwist1) ? Pose[Arm.UpperTwist1] : Pose[Arm.Upper];
        const FTransform& Twist2 = Pose.IsValidIndex(Arm.UpperTwist2) ? Pose[Arm.UpperTwist2] : Twist1;
        const FVector Wrist = Pose[Arm.Hand].GetLocation();
        const FQuat TargetCamRot = PKMOpeningRetreat(Pose[Arm.Clavicle], Twist1, Twist2, Wrist, MeshToCamera,
            VerticalTangent, HorizontalTangent, bSleeved);

        const auto QuatAngle = [](const FQuat& Q) { return 2. * FMath::Acos(FMath::Clamp(FMath::Abs(Q.W), 0., 1.)); };
        const double Now = World ? World->GetTimeSeconds() : -1.;
        if (Now < 0. || PKMLastTime < 0. || Now < PKMLastTime - UE_SMALL_NUMBER || (Now - PKMLastTime) > 0.25)
        {
            PKMCamRetreat = TargetCamRot;
        }
        else
        {
            const double TargetAngle = QuatAngle(TargetCamRot);
            const double CurrentAngle = QuatAngle(PKMCamRetreat);
            if (TargetAngle >= CurrentAngle - 1e-4)
            {
                PKMCamRetreat = TargetCamRot;
            }
            else if (const double DT = Now - PKMLastTime; DT > UE_SMALL_NUMBER)
            {
                const double Alpha = 1. - FMath::Exp(-14. * DT);
                PKMCamRetreat = FQuat::Slerp(PKMCamRetreat, TargetCamRot, Alpha).GetNormalized();
                if (TargetAngle <= 1e-5 && QuatAngle(PKMCamRetreat) < 1e-4)
                    PKMCamRetreat = FQuat::Identity;
            }
        }
        PKMLastTime = Now;

        if (QuatAngle(PKMCamRetreat) <= 1e-5) return;
        const FQuat Rotation = (MeshToCamera.GetRotation().Inverse() * PKMCamRetreat * MeshToCamera.GetRotation()).GetNormalized();
        const FTransform OldUpper = Pose[Arm.Upper];
        FTransform NewUpper = OldUpper;
        NewUpper.SetLocation(Wrist + Rotation.RotateVector(OldUpper.GetLocation() - Wrist));
        NewUpper.SetRotation((Rotation * OldUpper.GetRotation()).GetNormalized());
        for (int32 I : Arm.UpperBones) Pose[I] = Pose[I].GetRelativeTransform(OldUpper) * NewUpper;
        for (int32 I : Arm.LowerBones) Pose[I] = Pose[I].GetRelativeTransform(OldUpper) * NewUpper;
    }
}
