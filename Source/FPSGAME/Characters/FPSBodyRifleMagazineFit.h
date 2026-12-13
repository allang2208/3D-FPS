#pragma once
#include "CoreMinimal.h"
#include "ReferenceSkeleton.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"

// Equipment-time geometric magazine proxy + real-time 3P reload hand/finger surface clearance (V2).
// - Uses exact CPU-skinned FrozenPose vertices for skeletal magazines (QBZ191, SVD, LMG201 cloth box,
//   M4/HK416/M16/AKM/Saiga12K) and scaled LOD0 vertices for static-mesh magazines (drums, ext mags, side mags).
// - Anatomically hard-clamps PIP/DIP finger opening so fingers NEVER hyperextend backwards (> 4°);
//   feeds any remaining finger/thumb penetration back into palm clearance so the hand wraps naturally around
//   thin mags, curved ext mags, 60rd drums, and wide LMG cloth boxes with zero clipping and zero distortion.
struct FFPSBodyMagSlab
{
    FBox Box = FBox(ForceInit);
    double MinSum = 0.0, MaxSum = 0.0;
    double MinDiff = 0.0, MaxDiff = 0.0;
    bool bValid = false;
};

struct FFPSBodyMagVolume
{
    static constexpr int32 NumSlabs = 6;
    FBox FullBox = FBox(ForceInit);
    int32 SliceAxis = 2;
    int32 CrossU = 0, CrossV = 1;
    FFPSBodyMagSlab Slabs[NumSlabs];
    int32 PartIndex = INDEX_NONE;
    int32 BoneIndex = INDEX_NONE;
    int32 MaterialSection = INDEX_NONE;
    double BuiltBoneScale = 1.0;
    bool bIsIncomingFeed = false;
    bool bValid = false;

    static double Comp(const FVector& V, int32 Axis) { return Axis == 0 ? V.X : (Axis == 1 ? V.Y : V.Z); }
    static FVector AxisVec(int32 Axis) { return Axis == 0 ? FVector::ForwardVector : (Axis == 1 ? FVector::RightVector : FVector::UpVector); }

    void BuildFromPoints(const TArray<FVector>& Points)
    {
        bValid = false;
        FullBox = FBox(ForceInit);
        for (FFPSBodyMagSlab& S : Slabs) S = FFPSBodyMagSlab();
        if (Points.Num() < 8) return;

        for (const FVector& P : Points) FullBox += P;
        const FVector Size = FullBox.GetSize();
        if (Size.GetMax() < 1.0) return;

        SliceAxis = (Size.X >= Size.Y && Size.X >= Size.Z) ? 0 : (Size.Y >= Size.Z ? 1 : 2);
        CrossU = (SliceAxis + 1) % 3;
        CrossV = (SliceAxis + 2) % 3;

        const double Lo = Comp(FullBox.Min, SliceAxis);
        const double Hi = Comp(FullBox.Max, SliceAxis);
        const double Span = FMath::Max(Hi - Lo, 0.1);
        constexpr double InvSqrt2 = 0.7071067811865475;

        for (const FVector& P : Points)
        {
            const int32 S = FMath::Clamp(int32(((Comp(P, SliceAxis) - Lo) / Span) * NumSlabs), 0, NumSlabs - 1);
            FFPSBodyMagSlab& Slab = Slabs[S];
            const double U = Comp(P, CrossU), V = Comp(P, CrossV);
            const double Sum = (U + V) * InvSqrt2;
            const double Diff = (U - V) * InvSqrt2;
            if (!Slab.bValid)
            {
                Slab.Box = FBox(P, P);
                Slab.MinSum = Slab.MaxSum = Sum;
                Slab.MinDiff = Slab.MaxDiff = Diff;
                Slab.bValid = true;
            }
            else
            {
                Slab.Box += P;
                Slab.MinSum = FMath::Min(Slab.MinSum, Sum);
                Slab.MaxSum = FMath::Max(Slab.MaxSum, Sum);
                Slab.MinDiff = FMath::Min(Slab.MinDiff, Diff);
                Slab.MaxDiff = FMath::Max(Slab.MaxDiff, Diff);
            }
        }
        for (int32 S = 0; S < NumSlabs; ++S)
        {
            if (!Slabs[S].bValid) continue;
            if (S > 0 && Slabs[S - 1].bValid)
            {
                const double Mid = 0.5 * (Comp(Slabs[S - 1].Box.Max, SliceAxis) + Comp(Slabs[S].Box.Min, SliceAxis));
                if (SliceAxis == 0) Slabs[S].Box.Min.X = FMath::Min(Slabs[S].Box.Min.X, Mid - 0.15);
                else if (SliceAxis == 1) Slabs[S].Box.Min.Y = FMath::Min(Slabs[S].Box.Min.Y, Mid - 0.15);
                else Slabs[S].Box.Min.Z = FMath::Min(Slabs[S].Box.Min.Z, Mid - 0.15);
            }
            if (S + 1 < NumSlabs && Slabs[S + 1].bValid)
            {
                const double Mid = 0.5 * (Comp(Slabs[S].Box.Max, SliceAxis) + Comp(Slabs[S + 1].Box.Min, SliceAxis));
                if (SliceAxis == 0) Slabs[S].Box.Max.X = FMath::Max(Slabs[S].Box.Max.X, Mid + 0.15);
                else if (SliceAxis == 1) Slabs[S].Box.Max.Y = FMath::Max(Slabs[S].Box.Max.Y, Mid + 0.15);
                else Slabs[S].Box.Max.Z = FMath::Max(Slabs[S].Box.Max.Z, Mid + 0.15);
            }
        }
        bValid = true;
    }

    double SignedDistanceAndNormal(const FVector& P, FVector& OutNormal) const
    {
        if (!bValid) { OutNormal = FVector::UpVector; return 999.0; }
        constexpr double InvSqrt2 = 0.7071067811865475;
        const FVector EU = AxisVec(CrossU), EV = AxisVec(CrossV), ES = AxisVec(SliceAxis);
        const FVector ESum = (EU + EV) * InvSqrt2;
        const FVector EDiff = (EU - EV) * InvSqrt2;
        const double FullLo = Comp(FullBox.Min, SliceAxis), FullHi = Comp(FullBox.Max, SliceAxis);

        double BestDist = DBL_MAX;
        FVector BestNormal = EU;

        for (int32 S = 0; S < NumSlabs; ++S)
        {
            const FFPSBodyMagSlab& Slab = Slabs[S];
            if (!Slab.bValid) continue;

            const double U = Comp(P, CrossU), V = Comp(P, CrossV), W = Comp(P, SliceAxis);
            const double Sum = (U + V) * InvSqrt2, Diff = (U - V) * InvSqrt2;
            const double UMin = Comp(Slab.Box.Min, CrossU), UMax = Comp(Slab.Box.Max, CrossU);
            const double VMin = Comp(Slab.Box.Min, CrossV), VMax = Comp(Slab.Box.Max, CrossV);
            const double WMin = Comp(Slab.Box.Min, SliceAxis), WMax = Comp(Slab.Box.Max, SliceAxis);

            const double Planes[10] = {
                U - UMax, UMin - U,
                V - VMax, VMin - V,
                Sum - Slab.MaxSum, Slab.MinSum - Sum,
                Diff - Slab.MaxDiff, Slab.MinDiff - Diff,
                W - WMax, WMin - W
            };
            const FVector Normals[10] = {
                EU, -EU, EV, -EV, ESum, -ESum, EDiff, -EDiff, ES, -ES
            };

            double MaxPlane = -DBL_MAX;
            int32 MaxIdx = 0;
            for (int32 K = 0; K < 10; ++K)
                if (Planes[K] > MaxPlane) { MaxPlane = Planes[K]; MaxIdx = K; }

            double SlabDist = 0.0;
            FVector SlabNormal = Normals[MaxIdx];
            if (MaxPlane <= 0.0)
            {
                const bool bHasNext = (S + 1 < NumSlabs && Slabs[S + 1].bValid && WMax < FullHi - 0.3);
                const bool bHasPrev = (S > 0 && Slabs[S - 1].bValid && WMin > FullLo + 0.3);
                double ExtMax = -DBL_MAX;
                int32 ExtIdx = 0;
                for (int32 K = 0; K < 10; ++K)
                {
                    if (K == 8 && bHasNext) continue;
                    if (K == 9 && bHasPrev) continue;
                    if (Planes[K] > ExtMax) { ExtMax = Planes[K]; ExtIdx = K; }
                }
                SlabDist = ExtMax;
                SlabNormal = Normals[ExtIdx];
            }
            else
            {
                const double DU = FMath::Max(0.0, FMath::Max(U - UMax, UMin - U));
                const double DV = FMath::Max(0.0, FMath::Max(V - VMax, VMin - V));
                const double DW = FMath::Max(0.0, FMath::Max(W - WMax, WMin - W));
                const double DSum = FMath::Max(0.0, FMath::Max(Sum - Slab.MaxSum, Slab.MinSum - Sum));
                const double DDiff = FMath::Max(0.0, FMath::Max(Diff - Slab.MaxDiff, Slab.MinDiff - Diff));
                const double BoxD = FMath::Sqrt(DU * DU + DV * DV + DW * DW);
                const double BevelD = FMath::Sqrt(FMath::Square(FMath::Max(DSum, DDiff)) + DW * DW);
                SlabDist = FMath::Max(BoxD, BevelD);

                FVector N = FVector::ZeroVector;
                if (U > UMax) N += EU * (U - UMax);
                else if (U < UMin) N -= EU * (UMin - U);
                if (V > VMax) N += EV * (V - VMax);
                else if (V < VMin) N -= EV * (VMin - V);
                if (W > WMax) N += ES * (W - WMax);
                else if (W < WMin) N -= ES * (WMin - W);
                if (Sum > Slab.MaxSum) N += ESum * (Sum - Slab.MaxSum);
                else if (Sum < Slab.MinSum) N -= ESum * (Slab.MinSum - Sum);
                if (Diff > Slab.MaxDiff) N += EDiff * (Diff - Slab.MaxDiff);
                else if (Diff < Slab.MinDiff) N -= EDiff * (Slab.MinDiff - Diff);
                SlabNormal = N.GetSafeNormal();
                if (SlabNormal.IsNearlyZero()) SlabNormal = Normals[MaxIdx];
            }

            if (SlabDist < BestDist)
            {
                BestDist = SlabDist;
                BestNormal = SlabNormal;
            }
        }
        OutNormal = BestNormal;
        return BestDist;
    }
};

struct FFPSBodyRifleMagazineFit
{
    TArray<FFPSBodyMagVolume> Volumes;
    FVector SmoothedPalmPush = FVector::ZeroVector;
    bool bHasPushHistory = false;

    const FReferenceSkeleton* CachedRef = nullptr;
    int32 HandIdx = INDEX_NONE;
    FVector PalmInHandL = FVector(0.0, 0.0, -1.0);
    FVector PalmFwdHandL = FVector::ForwardVector;
    FVector HandAcrossHandL = FVector::RightVector; // right-hand curl axis: +theta curls PalmFwd toward PalmIn
    struct FPalmProbe { FVector PosInHandL; double Radius; double Weight; };
    TArray<FPalmProbe> PalmProbes;
    struct FDigitCache
    {
        int32 Bones[3] = {INDEX_NONE, INDEX_NONE, INDEX_NONE};
        int32 ParentOfRoot = INDEX_NONE;
        int32 HalfBones[3] = {INDEX_NONE, INDEX_NONE, INDEX_NONE};
        FVector AxisLocal[3] = {FVector::ForwardVector, FVector::ForwardVector, FVector::ForwardVector};
        FVector TipDirLocal = FVector::ForwardVector;
        double TipLen = 1.9;
    };
    FDigitCache Digits[5];
    bool bHandCacheValid = false;

    static bool IsMagazineName(const FString& Name)
    {
        const FString L = Name.ToLower();
        return L.Contains(TEXT("mag")) || L.Contains(TEXT("drum")) || L.Contains(TEXT("ext12"))
            || L.Contains(TEXT("ext_mag")) || L.Contains(TEXT("cloth33")) || L.Contains(TEXT("box"))
            || L.Contains(TEXT("ammo")) || L.Contains(TEXT("pouch"));
    }

    static FTransform Rigid(FTransform T) { T.SetScale3D(FVector::OneVector); return T; }

    void Reset()
    {
        Volumes.Reset();
        SmoothedPalmPush = FVector::ZeroVector;
        bHasPushHistory = false;
    }

    void EnsureHandCache(const FReferenceSkeleton& Ref)
    {
        if (CachedRef == &Ref && bHandCacheValid) return;
        CachedRef = &Ref;
        bHandCacheValid = false;
        PalmProbes.Reset();
        HandIdx = Ref.FindBoneIndex(TEXT("hand_l"));
        if (HandIdx == INDEX_NONE) return;

        auto Bind = Ref.GetRefBonePose();
        for (int32 I = 0; I < Bind.Num(); ++I)
            if (Ref.GetParentIndex(I) >= 0) Bind[I] = Bind[I] * Bind[Ref.GetParentIndex(I)];

        const TCHAR* Names[5] = {TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")};
        for (int32 D = 0; D < 5; ++D)
        {
            Digits[D] = FDigitCache();
            for (int32 J = 0; J < 3; ++J)
            {
                const int32 B = Ref.FindBoneIndex(*FString::Printf(TEXT("%s_%02d_l"), Names[D], J + 1));
                if (B == INDEX_NONE) return;
                Digits[D].Bones[J] = B;
                for (int32 C = B + 1; C < Ref.GetNum(); ++C)
                    if (Ref.GetParentIndex(C) == B && Ref.GetBoneName(C).ToString().Contains(TEXT("_half_")))
                    { Digits[D].HalfBones[J] = C; break; }
            }
            Digits[D].ParentOfRoot = Ref.GetParentIndex(Digits[D].Bones[0]);
            for (int32 J = 0; J < 3; ++J)
            {
                const int32 AIdx = J < 2 ? J : 1, BIdx = J < 2 ? J + 1 : 2;
                const FVector Span = (Bind[Digits[D].Bones[BIdx]].GetLocation() - Bind[Digits[D].Bones[AIdx]].GetLocation()).GetSafeNormal();
                Digits[D].AxisLocal[J] = Bind[Digits[D].Bones[J]].GetRotation().UnrotateVector(Span).GetSafeNormal();
            }
            const FVector LastSpan = Bind[Digits[D].Bones[2]].GetLocation() - Bind[Digits[D].Bones[1]].GetLocation();
            Digits[D].TipDirLocal = Digits[D].AxisLocal[2];
            Digits[D].TipLen = FMath::Clamp(LastSpan.Size() * 0.88, 1.35, 2.25);
        }

        const FTransform HandBind = Rigid(Bind[HandIdx]);
        const auto InHand = [&](int32 B) { return HandBind.InverseTransformPosition(Bind[B].GetLocation()); };
        const FVector Thumb1 = InHand(Digits[0].Bones[0]), Thumb2 = InHand(Digits[0].Bones[1]);
        const FVector Idx1 = InHand(Digits[1].Bones[0]), Mid1 = InHand(Digits[2].Bones[0]);
        const FVector Rng1 = InHand(Digits[3].Bones[0]), Pnk1 = InHand(Digits[4].Bones[0]);

        FVector In = FVector::CrossProduct(Mid1.GetSafeNormal(), (Idx1 - Pnk1).GetSafeNormal()).GetSafeNormal();
        if (FVector::DotProduct(In, Thumb1) < 0.0) In = -In;
        PalmInHandL = In;
        PalmFwdHandL = Mid1.GetSafeNormal();
        HandAcrossHandL = FVector::CrossProduct(PalmFwdHandL, PalmInHandL).GetSafeNormal();

        const double HandScale = FMath::Clamp(Mid1.Size() / 9.0, 0.80, 1.15);
        PalmProbes.Add({FVector::ZeroVector + In * (0.78 * HandScale), 1.78 * HandScale, 1.0});
        PalmProbes.Add({Mid1 * 0.45 + In * (0.88 * HandScale), 1.74 * HandScale, 1.2});
        PalmProbes.Add({Mid1 * 0.72 + In * (0.68 * HandScale), 1.64 * HandScale, 1.2});
        PalmProbes.Add({0.5 * (Thumb1 + Thumb2) + In * (0.38 * HandScale), 1.56 * HandScale, 1.0});
        PalmProbes.Add({Idx1 + In * (0.38 * HandScale), 1.38 * HandScale, 1.0});
        PalmProbes.Add({Mid1 + In * (0.38 * HandScale), 1.38 * HandScale, 1.0});
        PalmProbes.Add({Rng1 + In * (0.38 * HandScale), 1.34 * HandScale, 1.0});
        PalmProbes.Add({Pnk1 + In * (0.38 * HandScale), 1.28 * HandScale, 1.0});
        bHandCacheValid = true;
    }

    // Runs ONCE per weapon equip/rebuild (non-dedicated-server only).
    void Prepare(USkeletalMeshComponent* WeaponMesh, const TArray<TWeakObjectPtr<UStaticMeshComponent>>& Parts,
        const TArray<FTransform>& FrozenPose, const TArray<FTransform>& FrozenParts,
        const TArray<int32>& HiddenMaterials, const TArray<int32>& IncomingHighMaterials, bool bIsPistol)
    {
        Reset();
        if (bIsPistol || !WeaponMesh || !WeaponMesh->GetSkeletalMeshAsset()) return;

        // 1) Static-mesh magazine attachments (drums, ext mags, side mags, SVCH mags, M24 ext10).
        for (int32 P = 0; P < Parts.Num(); ++P)
        {
            const auto* Part = Parts[P].Get();
            if (!Part || !Part->GetStaticMesh() || !FrozenParts.IsValidIndex(P)) continue;
            const FString MName = Part->GetStaticMesh()->GetName();
            if (!IsMagazineName(MName)) continue;
            const FStaticMeshRenderData* RD = Part->GetStaticMesh()->GetRenderData();
            if (!RD || RD->LODResources.IsEmpty()) continue;
            const auto& Pos = RD->LODResources[0].VertexBuffers.PositionVertexBuffer;
            const uint32 NumV = Pos.GetNumVertices();
            if (NumV < 8) continue;

            const FVector Scale = FrozenParts[P].GetScale3D();
            if (Scale.GetAbsMin() < 1e-5) continue;
            const uint32 Stride = FMath::Max<uint32>(1u, NumV / 4096u);
            TArray<FVector> Pts;
            Pts.Reserve(FMath::Min<int32>(NumV, 4200));
            for (uint32 V = 0; V < NumV; V += Stride)
                Pts.Add(FVector(Pos.VertexPosition(V)) * Scale);

            FFPSBodyMagVolume Vol;
            Vol.BuildFromPoints(Pts);
            if (Vol.bValid)
            {
                Vol.PartIndex = P;
                Volumes.Add(MoveTemp(Vol));
            }
        }
        if (!Volumes.IsEmpty()) return;

        // 2) Skeletal factory magazines & cloth ammo boxes: use exact CPU-skinned FrozenPose vertices
        // transformed into Rigid(FrozenPose[Bone]) local space so scale-100 / rebased skeletons match to 0.0 mm!
        const USkeletalMesh* Asset = WeaponMesh->GetSkeletalMeshAsset();
        const FSkeletalMeshRenderData* RD = Asset->GetResourceForRendering();
        if (!RD || RD->LODRenderData.IsEmpty()) return;
        const auto& LOD = RD->LODRenderData[0];
        const auto* Weights = WeaponMesh->GetSkinWeightBuffer(0);
        const auto& Ref = Asset->GetRefSkeleton();
        if (!Weights || FrozenPose.Num() != Ref.GetNum()) return;

        TArray<FMatrix44f> RefToLocal;
        WeaponMesh->GetCurrentRefToLocalMatrices(RefToLocal, 0);
        TArray<FVector3f> Skinned;
        USkinnedMeshComponent::ComputeSkinnedPositions(WeaponMesh, Skinned, RefToLocal, LOD, *Weights);
        if (Skinned.Num() != int32(LOD.GetNumVertices())) return;

        const auto& Mats = Asset->GetMaterials();
        TArray<uint8> MagBones;
        MagBones.Init(0, Ref.GetNum());
        for (int32 B = 0; B < Ref.GetNum(); ++B)
            if (IsMagazineName(Ref.GetBoneName(B).ToString())) MagBones[B] = 1;
        for (int32 B = 0; B < Ref.GetNum(); ++B)
        {
            if (MagBones[B]) continue;
            for (int32 Par = Ref.GetParentIndex(B); Par != INDEX_NONE; Par = Ref.GetParentIndex(Par))
                if (MagBones[Par]) { MagBones[B] = 1; break; }
        }

        struct FGroupKey
        {
            int32 Bone = INDEX_NONE;
            int32 MatIdx = INDEX_NONE;
            bool bIncoming = false;
            TArray<FVector> Pts;
        };
        TArray<FGroupKey> Groups;

        for (const auto& Sec : LOD.RenderSections)
        {
            const int32 MatIdx = Sec.MaterialIndex;
            if (HiddenMaterials.Contains(MatIdx)) continue;
            const FString SlotStr = Mats.IsValidIndex(MatIdx) ? Mats[MatIdx].MaterialSlotName.ToString() : FString();
            const bool bIncomingHigh = IncomingHighMaterials.Contains(MatIdx);
            const bool bSlotMag = IsMagazineName(SlotStr);
            if (SlotStr.Contains(TEXT("Belt")) || SlotStr.Contains(TEXT("belt"))) continue;

            bool bHasMagBone = false;
            for (FBoneIndexType BM : Sec.BoneMap)
                if (MagBones.IsValidIndex(BM) && MagBones[BM]) { bHasMagBone = true; break; }
            if (!bSlotMag && !bHasMagBone) continue;

            const uint32 Stride = FMath::Max<uint32>(1u, Sec.NumVertices / 2048u);
            for (uint32 V = Sec.BaseVertexIndex; V < Sec.BaseVertexIndex + Sec.NumVertices; V += Stride)
            {
                uint16 BestW = 0; int32 BestB = INDEX_NONE;
                for (uint32 J = 0; J < Weights->GetMaxBoneInfluences(); ++J)
                {
                    const uint16 W = Weights->GetBoneWeight(V, J);
                    if (W > BestW) { BestW = W; BestB = Sec.BoneMap[Weights->GetBoneIndex(V, J)]; }
                }
                if (BestB == INDEX_NONE || (!bSlotMag && !MagBones[BestB])) continue;
                if (FrozenPose[BestB].GetScale3D().GetAbsMin() < 1e-4) continue;
                const FVector BoneLocal = Rigid(FrozenPose[BestB]).InverseTransformPosition(FVector(Skinned[V]));

                FGroupKey* G = Groups.FindByPredicate([&](const FGroupKey& E) { return E.Bone == BestB && E.bIncoming == bIncomingHigh; });
                if (!G)
                {
                    G = &Groups.AddDefaulted_GetRef();
                    G->Bone = BestB;
                    G->MatIdx = MatIdx;
                    G->bIncoming = bIncomingHigh;
                }
                G->Pts.Add(BoneLocal);
            }
        }

        Groups.Sort([](const FGroupKey& A, const FGroupKey& B) { return A.Pts.Num() > B.Pts.Num(); });
        for (int32 I = 0; I < FMath::Min(Groups.Num(), 6); ++I)
        {
            FFPSBodyMagVolume Vol;
            Vol.BuildFromPoints(Groups[I].Pts);
            if (Vol.bValid)
            {
                Vol.BoneIndex = Groups[I].Bone;
                Vol.MaterialSection = Groups[I].MatIdx;
                Vol.BuiltBoneScale = FMath::Max(1e-4, FrozenPose[Groups[I].Bone].GetScale3D().GetAbsMin());
                Vol.bIsIncomingFeed = Groups[I].bIncoming;
                Volumes.Add(MoveTemp(Vol));
            }
        }
    }

    void Apply(const FReferenceSkeleton& BodyRef, const FTransform& SmoothRoot,
        const TArray<FTransform>& WeaponPose, const TArray<FTransform>& PartPoses, const TArray<uint8>& VisibleParts,
        uint32 Sections, bool bShowHighIncoming,
        FTransform& SupportGripInOut, TArray<FTransform>& ActionFingersInOut,
        const FTransform& ActionHandR, FTransform& ActionHandLInOut, float Delta)
    {
        if (Volumes.IsEmpty() || ActionFingersInOut.Num() != BodyRef.GetNum())
        {
            SmoothedPalmPush = FVector::ZeroVector;
            bHasPushHistory = false;
            return;
        }
        EnsureHandCache(BodyRef);
        if (!bHandCacheValid) return;

        struct FLiveVol
        {
            const FFPSBodyMagVolume* Vol = nullptr;
            FTransform MagToHandR = FTransform::Identity;
            FTransform HandRToMag = FTransform::Identity;
        };
        TArray<FLiveVol, TInlineAllocator<4>> Live;
        const FTransform RootRigid = Rigid(SmoothRoot);

        for (const FFPSBodyMagVolume& Vol : Volumes)
        {
            FTransform T = FTransform::Identity;
            bool bActive = false;
            if (Vol.PartIndex != INDEX_NONE)
            {
                if (PartPoses.IsValidIndex(Vol.PartIndex) && VisibleParts.IsValidIndex(Vol.PartIndex)
                    && VisibleParts[Vol.PartIndex] != 0 && PartPoses[Vol.PartIndex].GetScale3D().GetAbsMin() > 1e-5)
                {
                    T = Rigid(PartPoses[Vol.PartIndex]) * RootRigid;
                    bActive = true;
                }
            }
            else if (Vol.BoneIndex != INDEX_NONE && WeaponPose.IsValidIndex(Vol.BoneIndex))
            {
                const bool bSecVis = Vol.MaterialSection == INDEX_NONE
                    || (Vol.MaterialSection >= 32 ? (!Vol.bIsIncomingFeed || bShowHighIncoming) : ((Sections & (1u << Vol.MaterialSection)) != 0));
                const double LiveScale = WeaponPose[Vol.BoneIndex].GetScale3D().GetAbsMin();
                if (bSecVis && LiveScale > Vol.BuiltBoneScale * 0.25)
                {
                    T = Rigid(WeaponPose[Vol.BoneIndex]) * RootRigid;
                    bActive = true;
                }
            }
            if (!bActive) continue;
            FLiveVol L;
            L.Vol = &Vol;
            L.MagToHandR = T;
            L.HandRToMag = T.Inverse();
            Live.Add(L);
        }

        if (Live.IsEmpty())
        {
            SmoothedPalmPush = FVector::ZeroVector;
            bHasPushHistory = false;
            return;
        }

        const auto QueryMag = [&](const FVector& PtInHandR, FVector& OutNormalInHandR) -> double
        {
            double BestD = DBL_MAX;
            FVector BestN = FVector::UpVector;
            for (const FLiveVol& L : Live)
            {
                const FVector Local = L.HandRToMag.TransformPosition(PtInHandR);
                if (L.Vol->FullBox.ComputeSquaredDistanceToPoint(Local) > 256.0) continue;
                FVector NLocal;
                const double D = L.Vol->SignedDistanceAndNormal(Local, NLocal);
                if (D < BestD)
                {
                    BestD = D;
                    BestN = L.MagToHandR.TransformVectorNoScale(NLocal).GetSafeNormal();
                }
            }
            OutNormalInHandR = BestN;
            return BestD;
        };

        const FTransform OrigHandL = Rigid(SupportGripInOut);
        {
            FVector DummyN;
            if (QueryMag(OrigHandL.TransformPosition(PalmProbes[1].PosInHandL), DummyN) > 14.0)
            {
                const float Decay = bHasPushHistory ? FMath::Clamp(Delta * 18.f, 0.f, 1.f) : 1.f;
                SmoothedPalmPush = FMath::Lerp(SmoothedPalmPush, FVector::ZeroVector, Decay);
                if (SmoothedPalmPush.SizeSquared() < 1e-4) bHasPushHistory = false;
                else
                {
                    SupportGripInOut.AddToTranslation(SmoothedPalmPush);
                    ActionHandLInOut = SupportGripInOut * ActionHandR;
                }
                return;
            }
        }

        static constexpr double FingerRadii[5][3] = {
            {1.36, 1.22, 1.08}, // thumb
            {1.16, 1.06, 0.96}, // index
            {1.16, 1.06, 0.96}, // middle
            {1.12, 1.02, 0.92}, // ring
            {1.08, 0.98, 0.88}  // pinky
        };

        // Keep original finger pose so if Pass 2 backs the palm out further, fingers re-wrap cleanly from original curl!
        const TArray<FTransform> OrigFingers = ActionFingersInOut;

        // Helper: Stage 1 iterative palm/knuckle clearance starting from a seed push.
        const auto SolvePalmPush = [&](FVector Push) -> FVector
        {
            for (int32 Iter = 0; Iter < 4; ++Iter)
            {
                FTransform CurHandL = OrigHandL;
                CurHandL.AddToTranslation(Push);
                FVector StepPush = FVector::ZeroVector;
                double MaxPen = 0.0;
                for (const FPalmProbe& Probe : PalmProbes)
                {
                    const FVector Pt = CurHandL.TransformPosition(Probe.PosInHandL);
                    FVector N;
                    const double Pen = Probe.Radius - QueryMag(Pt, N);
                    if (Pen > 0.0)
                    {
                        if (Pen > MaxPen) MaxPen = Pen;
                        StepPush += N * (Pen * Probe.Weight);
                    }
                }
                if (MaxPen <= 0.02 || StepPush.IsNearlyZero(1e-4)) break;
                Push += StepPush.GetSafeNormal() * FMath::Min(MaxPen * 0.90, 2.4);
                if (Push.Size() > 6.5) { Push = Push.GetClampedToMaxSize(6.5); break; }
            }
            return Push;
        };

        // Helper: Stage 2 anatomically-clamped finger wrap! Returns worst remaining finger/thumb penetration + outward normal.
        const auto SolveFingerWrap = [&](const FTransform& HandLInHandR, TArray<FTransform>& Fingers, double& OutResidPen, FVector& OutResidNormal)
        {
            OutResidPen = 0.0;
            OutResidNormal = FVector::ZeroVector;
            const FVector PalmInHandR = HandLInHandR.TransformVectorNoScale(PalmInHandL).GetSafeNormal();

            for (int32 D = 0; D < 5; ++D)
            {
                const FDigitCache& Dig = Digits[D];
                FTransform RootParent = HandLInHandR;
                {
                    TArray<int32, TInlineAllocator<4>> MetaPath;
                    for (int32 B = Dig.ParentOfRoot; B != INDEX_NONE && B != HandIdx; B = BodyRef.GetParentIndex(B))
                        MetaPath.Add(B);
                    for (int32 I = MetaPath.Num() - 1; I >= 0; --I) RootParent = Fingers[MetaPath[I]] * RootParent;
                }

                const auto MeasureDigit = [&](int32 FromJ, const FQuat& OverrideLocalJ, FVector& OutDeepN) -> double
                {
                    FTransform Chain[3];
                    FTransform Cur = RootParent;
                    for (int32 K = 0; K < 3; ++K)
                    {
                        FTransform L = Fingers[Dig.Bones[K]];
                        if (K == FromJ) L.SetRotation(OverrideLocalJ);
                        Cur = L * Cur;
                        Chain[K] = Cur;
                    }
                    const FVector Tip = Chain[2].TransformPosition(Dig.TipDirLocal * Dig.TipLen);
                    const FVector Ends[4] = {Chain[0].GetLocation(), Chain[1].GetLocation(), Chain[2].GetLocation(), Tip};
                    double Worst = 0.0;
                    OutDeepN = -PalmInHandR;
                    for (int32 K = FromJ; K < 3; ++K)
                    {
                        const double R = FingerRadii[D][K];
                        for (double T : {0.0, 0.36, 0.70, 1.0})
                        {
                            const FVector Pt = FMath::Lerp(Ends[K], Ends[K + 1], T);
                            FVector N;
                            const double Pen = R - QueryMag(Pt, N);
                            if (Pen > Worst) { Worst = Pen; OutDeepN = N; }
                        }
                    }
                    return Worst;
                };

                for (int32 J = 0; J < 3; ++J)
                {
                    const int32 Bone = Dig.Bones[J];
                    const FQuat OrigLocal = Fingers[Bone].GetRotation();
                    FVector DeepN;
                    const double BasePen = MeasureDigit(J, OrigLocal, DeepN);
                    if (BasePen <= 0.02) continue;

                    FTransform ParentInHandR = RootParent;
                    for (int32 K = 0; K < J; ++K) ParentInHandR = Fingers[Dig.Bones[K]] * ParentInHandR;
                    const FTransform JointInHandR = Fingers[Bone] * ParentInHandR;
                    const FTransform NextInHandR = (J < 2) ? (Fingers[Dig.Bones[J + 1]] * JointInHandR)
                        : FTransform(JointInHandR.GetRotation(), JointInHandR.TransformPosition(Dig.TipDirLocal * Dig.TipLen));
                    const FVector SegDir = (NextInHandR.GetLocation() - JointInHandR.GetLocation()).GetSafeNormal();

                    // Use the true anatomical finger flexion/extension hinge (HandAcrossHandL) for fingers 1..4!
                    // Positive rotation around HandAcrossHandL curls inward toward palm; negative rotation extends outward.
                    // Exact signed curl via Atan2 around HingeHandR works cleanly from -180° to +180° (even when MCP/PIP
                    // are curled > 90° like SVD!), adds ZERO axial finger twist, and mathematically prevents hyperextension.
                    const FVector AnatHingeHandR = HandLInHandR.TransformVectorNoScale(HandAcrossHandL).GetSafeNormal();
                    FVector HingeHandR = AnatHingeHandR;
                    double MaxOpenDeg = 55.0;
                    double DirSign = -1.0;

                    if (D > 0)
                    {
                        const FVector ParentDir = (J == 0)
                            ? HandLInHandR.TransformVectorNoScale(PalmFwdHandL).GetSafeNormal()
                            : ParentInHandR.TransformVectorNoScale(Dig.AxisLocal[J - 1]).GetSafeNormal();
                        const FVector PProj = (ParentDir - AnatHingeHandR * FVector::DotProduct(ParentDir, AnatHingeHandR)).GetSafeNormal();
                        const FVector SProj = (SegDir - AnatHingeHandR * FVector::DotProduct(SegDir, AnatHingeHandR)).GetSafeNormal();
                        double SignedCurlDeg = 0.0;
                        if (!PProj.IsNearlyZero(1e-4) && !SProj.IsNearlyZero(1e-4))
                        {
                            SignedCurlDeg = FMath::RadiansToDegrees(FMath::Atan2(
                                FVector::DotProduct(AnatHingeHandR, FVector::CrossProduct(PProj, SProj)),
                                FVector::DotProduct(PProj, SProj)));
                        }
                        if (J == 0) MaxOpenDeg = FMath::Clamp(SignedCurlDeg + 8.0, 0.0, 95.0);
                        else MaxOpenDeg = FMath::Clamp(SignedCurlDeg + 2.0, 0.0, 105.0); // PIP/DIP hard-stop at straight (<= 2° back)!
                        DirSign = -1.0; // -theta around HandAcrossHandL strictly opens/extends the finger
                    }
                    else
                    {
                        // Thumb: allow natural opposition abduction/opening away from the magazine surface along DeepN
                        MaxOpenDeg = (J == 0) ? 62.0 : (J == 1 ? 54.0 : 42.0);
                        HingeHandR = FVector::CrossProduct(SegDir, DeepN).GetSafeNormal();
                        if (HingeHandR.IsNearlyZero(1e-4))
                            HingeHandR = FVector::CrossProduct(SegDir, -PalmInHandR).GetSafeNormal();
                        if (HingeHandR.IsNearlyZero(1e-4)) continue;
                        const FVector TestDir = (FQuat(HingeHandR, FMath::DegreesToRadians(8.0))).RotateVector(SegDir);
                        DirSign = (FVector::DotProduct(TestDir - SegDir, DeepN) >= 0.0) ? 1.0 : -1.0;
                    }
                    if (MaxOpenDeg < 1.5 || HingeHandR.IsNearlyZero(1e-4)) continue;

                    const FVector HingeParent = ParentInHandR.GetRotation().UnrotateVector(HingeHandR).GetSafeNormal();
                    const auto RotatedAt = [&](double Deg) -> FQuat
                    {
                        return (FQuat(HingeParent, FMath::DegreesToRadians(Deg)) * OrigLocal).GetNormalized();
                    };

                    double BestAngle = 0.0, BestPen = BasePen;
                    bool bCleared = false;
                    FVector TmpN;
                    const double StepDeg = 5.0;
                    for (double Ang = StepDeg; Ang <= MaxOpenDeg + 0.01; Ang += StepDeg)
                    {
                        const double ClampedAng = FMath::Min(Ang, MaxOpenDeg);
                        const double P = MeasureDigit(J, RotatedAt(DirSign * ClampedAng), TmpN);
                        if (P < BestPen) { BestPen = P; BestAngle = ClampedAng; }
                        if (P <= 0.02)
                        {
                            double LoA = FMath::Max(0.0, ClampedAng - StepDeg), HiA = ClampedAng;
                            for (int32 Bis = 0; Bis < 4; ++Bis)
                            {
                                const double MidA = 0.5 * (LoA + HiA);
                                if (MeasureDigit(J, RotatedAt(DirSign * MidA), TmpN) <= 0.02) HiA = MidA;
                                else LoA = MidA;
                            }
                            BestAngle = HiA;
                            bCleared = true;
                            break;
                        }
                    }

                    if (BestAngle > 0.1)
                    {
                        Fingers[Bone].SetRotation(RotatedAt(DirSign * BestAngle));
                        if (Dig.HalfBones[J] != INDEX_NONE)
                        {
                            const int32 HB = Dig.HalfBones[J];
                            const FQuat Change = BodyRef.GetRefBonePose()[Bone].GetRotation().Inverse() * Fingers[Bone].GetRotation();
                            Fingers[HB].SetRotation((FQuat::Slerp(FQuat::Identity, Change.Inverse(), 0.5f) * BodyRef.GetRefBonePose()[HB].GetRotation()).GetNormalized());
                        }
                    }
                    if (bCleared) break;
                }

                // Measure any residual penetration on this digit after anatomically-clamped wrap
                FVector FinalN;
                const double FinalPen = MeasureDigit(0, Fingers[Dig.Bones[0]].GetRotation(), FinalN);
                if (FinalPen > OutResidPen)
                {
                    OutResidPen = FinalPen;
                    OutResidNormal = FinalN;
                }
            }
        };

        // Pass 1: Palm clearance + anatomically-clamped finger wrap
        FVector TotalPush = SolvePalmPush(FVector::ZeroVector);
        FTransform TrialHandL = OrigHandL;
        TrialHandL.AddToTranslation(TotalPush);
        double ResidPen = 0.0;
        FVector ResidN = FVector::ZeroVector;
        SolveFingerWrap(TrialHandL, ActionFingersInOut, ResidPen, ResidN);

        // Pass 2 (Feedback): If anatomically-clamped fingers or thumb STILL penetrate the magazine
        // (because the hand is too close to the magazine wall/drum rim), back the palm out away from
        // the magazine surface (never pulling the palm INTO a thin magazine when a fingertip crosses its midplane!)
        // and re-wrap cleanly from original curls.
        for (int32 Feedback = 0; Feedback < 3 && ResidPen > 0.06 && !ResidN.IsNearlyZero(1e-4); ++Feedback)
        {
            FVector PushDir = ResidN;
            const FVector PalmCenter = TrialHandL.TransformPosition(PalmProbes[1].PosInHandL);
            const FVector PalmOut = (-TrialHandL.TransformVectorNoScale(PalmInHandL)).GetSafeNormal();
            // Find nearest active magazine center to ensure PushDir moves the palm AWAY from the magazine.
            FVector NearestCenter = PalmCenter - PalmOut * 5.0;
            double BestCenterSq = DBL_MAX;
            for (const FLiveVol& L : Live)
            {
                const FVector C = L.MagToHandR.TransformPosition(L.Vol->FullBox.GetCenter());
                const double D2 = FVector::DistSquared(PalmCenter, C);
                if (D2 < BestCenterSq) { BestCenterSq = D2; NearestCenter = C; }
            }
            const FVector Away = (PalmCenter - NearestCenter).GetSafeNormal();
            if (!Away.IsNearlyZero(1e-4) && FVector::DotProduct(PushDir, Away) < 0.0)
                PushDir = (FVector::DotProduct(PalmOut, Away) > 0.15) ? PalmOut : Away;

            TotalPush = (TotalPush + PushDir * FMath::Min(ResidPen + 0.20, 2.8)).GetClampedToMaxSize(7.6);
            TotalPush = SolvePalmPush(TotalPush);
            TrialHandL = OrigHandL;
            TrialHandL.AddToTranslation(TotalPush);
            ActionFingersInOut = OrigFingers;
            SolveFingerWrap(TrialHandL, ActionFingersInOut, ResidPen, ResidN);
        }

        const float SmoothAlpha = (!bHasPushHistory || Delta >= 0.05f) ? 1.f : FMath::Clamp(Delta * 26.f, 0.f, 1.f);
        SmoothedPalmPush = FMath::Lerp(SmoothedPalmPush, TotalPush, SmoothAlpha);
        bHasPushHistory = true;

        // If temporal smoothing changed the push slightly, re-run finger wrap at the exact smoothed wrist
        if (!SmoothedPalmPush.Equals(TotalPush, 0.05))
        {
            TrialHandL = OrigHandL;
            TrialHandL.AddToTranslation(SmoothedPalmPush);
            ActionFingersInOut = OrigFingers;
            SolveFingerWrap(TrialHandL, ActionFingersInOut, ResidPen, ResidN);
        }

        SupportGripInOut.AddToTranslation(SmoothedPalmPush);
        ActionHandLInOut = SupportGripInOut * ActionHandR;
    }
};
