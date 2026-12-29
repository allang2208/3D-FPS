#include "FPSBodyRifleMagazineFit.h"
#include "../Weapons/WeaponMagazineDrop.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"

void FFPSBodyRifleMagazineFit::Prepare(USkeletalMeshComponent* WeaponMesh, const TArray<TWeakObjectPtr<UStaticMeshComponent>>& Parts,
    const TArray<FTransform>& FrozenPose, const TArray<FTransform>& FrozenParts,
    const TArray<int32>& HiddenMaterials, const TArray<int32>& IncomingHighMaterials, bool bIsPistol)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(FPSBodyMagazinePrepare);
    Reset();
    if (bIsPistol || !WeaponMesh || !WeaponMesh->GetSkeletalMeshAsset()) return;

    // 1) Static-mesh magazine attachments (drums, ext mags, side mags, SVCH mags, M24 ext10).
    for (int32 P = 0; P < Parts.Num(); ++P)
    {
        const auto* Part = Parts[P].Get();
        if (!Part || !Part->GetStaticMesh() || !FrozenParts.IsValidIndex(P)) continue;
        // An incoming prop must not displace the hand or suppress factory-mag sampling.
        if (Part->ComponentHasTag(WeaponMagazineDrop::AKIncomingBox)) continue;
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
    auto* Weights = WeaponMesh->GetSkinWeightBuffer(0);
    const auto& Ref = Asset->GetRefSkeleton();
    if (!Weights || FrozenPose.Num() != Ref.GetNum()) return;

    TArray<FMatrix44f> RefToLocal;
    WeaponMesh->GetCurrentRefToLocalMatrices(RefToLocal, 0);
    if (RefToLocal.IsEmpty()) return;
#if WITH_EDITOR
    // Opt-in reference pass for verifying the original, whole-mesh skinning
    // against exactly the same LOD, matrix cache, weights and sampled vertices.
    static const bool bVerify = FParse::Param(FCommandLine::Get(), TEXT("FPSVerifyMagazineSkin"));
    TArray<FVector3f> Reference;
    double MaxDeltaCm = 0.0;
    int32 Samples = 0;
    if (bVerify)
    {
        USkinnedMeshComponent::ComputeSkinnedPositions(WeaponMesh, Reference, RefToLocal, LOD, *Weights);
        if (!ensure(Reference.Num() == int32(LOD.GetNumVertices()))) return;
    }
#endif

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
            // Skin only the points consumed by the original LOD0 fit. No
            // decimation or approximation of the magazine contact surface.
            const FVector3f Position = USkinnedMeshComponent::GetSkinnedVertexPosition(
                WeaponMesh, V, LOD, *Weights, RefToLocal);
#if WITH_EDITOR
            if (bVerify)
            {
                ++Samples;
                MaxDeltaCm = FMath::Max(MaxDeltaCm, double((Position - Reference[V]).Size()));
            }
#endif
            const FVector BoneLocal = Rigid(FrozenPose[BestB]).InverseTransformPosition(FVector(Position));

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
#if WITH_EDITOR
    if (bVerify)
    {
        UE_LOG(LogTemp, Display, TEXT("MAG_SKIN_CHECK mesh=%s total=%u sampled=%d volumes=%d maxCm=%.9f"),
            *Asset->GetName(), uint32(LOD.GetNumVertices()), Samples, Volumes.Num(), MaxDeltaCm);
    }
#endif
}
