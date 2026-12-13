#include "ShotgunAttachmentAuditCommandlet.h"
#include "FPSGunplayAnimInstance.h"
#include "PistolReloadSkinProbe.h"
#include "M249SideMagazine.h"
#include "Saiga12KMagazineAssets.h"
#include "LMG201WeaponAssets.h"
#include "M24Attachments.h"
#include "M870TubeMagazineAssets.h"
#include "Super90TubeMagazineAssets.h"
#include "Super90SpeedloaderAssets.h"
#include "Super90WeaponAssets.h"
#include "AKMSovietCalibration.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSPlayerBodyAnimInstance.h"
#include "../Characters/FPSBodyWeaponMeshComponent.h"
#include "../Characters/FPSPlayerBodyGrip.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "Animation/AnimSequence.h"
#include "AssetCompilingManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"
#include "RenderingThread.h"
#include "Serialization/JsonSerializer.h"
#include "StaticMeshResources.h"

namespace RifleReload3PAuditHelper
{
struct FTri
{
    FVector A, B, C;
    FBox Bounds;
};

struct FMagMesh
{
    TArray<FTri> Tris;
    FBox Bounds = FBox(ForceInit);
    FString SourceDesc;

    void Reset()
    {
        Tris.Reset();
        Bounds = FBox(ForceInit);
        SourceDesc.Reset();
    }

    void AddTri(const FVector& A, const FVector& B, const FVector& C)
    {
        if (FVector::CrossProduct(B - A, C - A).SizeSquared() < 1e-8) return;
        FTri T;
        T.A = A; T.B = B; T.C = C;
        T.Bounds = FBox(ForceInit);
        T.Bounds += A; T.Bounds += B; T.Bounds += C;
        Bounds += T.Bounds;
        Tris.Add(T);
    }

    void AddStaticMesh(UStaticMeshComponent* Comp, const FTransform& ToTarget)
    {
        if (!Comp || !Comp->GetStaticMesh() || !Comp->IsVisible() || Comp->bHiddenInGame) return;
        const FStaticMeshRenderData* RD = Comp->GetStaticMesh()->GetRenderData();
        if (!RD || RD->LODResources.IsEmpty()) return;
        const FStaticMeshLODResources& LOD = RD->LODResources[0];
        const auto& Pos = LOD.VertexBuffers.PositionVertexBuffer;
        const auto Idx = LOD.IndexBuffer.GetArrayView();
        const FTransform Rel = Comp->GetComponentTransform().GetRelativeTransform(ToTarget);
        const int32 NumIdx = Idx.Num();
        for (int32 I = 0; I + 2 < NumIdx; I += 3)
        {
            const uint32 I0 = Idx[I], I1 = Idx[I + 1], I2 = Idx[I + 2];
            if (I0 >= Pos.GetNumVertices() || I1 >= Pos.GetNumVertices() || I2 >= Pos.GetNumVertices()) continue;
            AddTri(
                Rel.TransformPosition(FVector(Pos.VertexPosition(I0))),
                Rel.TransformPosition(FVector(Pos.VertexPosition(I1))),
                Rel.TransformPosition(FVector(Pos.VertexPosition(I2))));
        }
        if (!SourceDesc.IsEmpty()) SourceDesc += TEXT("+");
        SourceDesc += Comp->GetStaticMesh()->GetName();
    }

    static bool IsMagazineName(const FString& Name)
    {
        const FString L = Name.ToLower();
        return L.Contains(TEXT("mag")) || L.Contains(TEXT("drum")) || L.Contains(TEXT("box"))
            || L.Contains(TEXT("cloth")) || L.Contains(TEXT("belt")) || L.Contains(TEXT("shell"))
            || L.Contains(TEXT("loader")) || L.Contains(TEXT("bullet")) || L.Contains(TEXT("cartridge"))
            || L.Contains(TEXT("clip")) || L.Contains(TEXT("ammo")) || L.Contains(TEXT("ext12"))
            || L.Contains(TEXT("ext_mag")) || L.Contains(TEXT("pouch"));
    }

    void AddSkeletalMagSections(USkeletalMeshComponent* Comp, const FTransform& ToTarget, bool bIncludeAllSections = false)
    {
        if (!Comp || !Comp->GetSkeletalMeshAsset() || !Comp->IsVisible() || Comp->bHiddenInGame) return;
        const USkeletalMesh* Asset = Comp->GetSkeletalMeshAsset();
        const FSkeletalMeshRenderData* RD = Asset->GetResourceForRendering();
        if (!RD || RD->LODRenderData.IsEmpty()) return;
        TArray<FVector3f> Skinned;
        FPistolReloadSkinProbe::Skin(Comp, Skinned);
        const auto& LOD = RD->LODRenderData[0];
        const auto* Indices = LOD.MultiSizeIndexContainer.GetIndexBuffer();
        const auto* Weights = Comp->GetSkinWeightBuffer(0);
        const auto& Ref = Asset->GetRefSkeleton();
        if (!Indices || !Weights) return;

        // Identify bones that belong to magazine / drum / box / ammo / shell / loader.
        TArray<uint8> MagBones;
        MagBones.Init(0, Ref.GetNum());
        for (int32 B = 0; B < Ref.GetNum(); ++B)
        {
            const FString BN = Ref.GetBoneName(B).ToString();
            if (IsMagazineName(BN)) MagBones[B] = 1;
        }
        for (int32 B = 0; B < Ref.GetNum(); ++B)
        {
            if (MagBones[B]) continue;
            for (int32 P = Ref.GetParentIndex(B); P != INDEX_NONE; P = Ref.GetParentIndex(P))
            {
                if (MagBones[P]) { MagBones[B] = 1; break; }
            }
        }

        const FTransform Rel = Comp->GetComponentTransform().GetRelativeTransform(ToTarget);
        const auto& Mats = Asset->GetMaterials();
        int32 Added = 0;
        for (const auto& Sec : LOD.RenderSections)
        {
            if (!Comp->IsMaterialSectionShown(Sec.MaterialIndex, 0)) continue;
            const FString SlotName = Mats.IsValidIndex(Sec.MaterialIndex)
                ? Mats[Sec.MaterialIndex].MaterialSlotName.ToString() : FString();
            const bool bSlotMag = bIncludeAllSections || IsMagazineName(SlotName);

            // Check if any bone in this section's BoneMap is a mag bone
            bool bHasMagBone = false;
            for (FBoneIndexType BM : Sec.BoneMap)
                if (MagBones.IsValidIndex(BM) && MagBones[BM]) { bHasMagBone = true; break; }

            if (!bSlotMag && !bHasMagBone) continue;

            for (uint32 T = 0; T < Sec.NumTriangles; ++T)
            {
                const uint32 Base = Sec.BaseIndex + T * 3;
                const uint32 I0 = Indices->Get(Base), I1 = Indices->Get(Base + 1), I2 = Indices->Get(Base + 2);
                if (!Skinned.IsValidIndex(I0) || !Skinned.IsValidIndex(I1) || !Skinned.IsValidIndex(I2)) continue;
                bool bUseTri = bSlotMag;
                if (!bUseTri)
                {
                    // Require dominant bone of at least 2 vertices to be a magazine bone
                    int32 MagVerts = 0;
                    for (uint32 V : {I0, I1, I2})
                    {
                        uint16 BestW = 0; int32 BestB = INDEX_NONE;
                        for (uint32 J = 0; J < Weights->GetMaxBoneInfluences(); ++J)
                        {
                            const uint16 W = Weights->GetBoneWeight(V, J);
                            if (W > BestW) { BestW = W; BestB = Sec.BoneMap[Weights->GetBoneIndex(V, J)]; }
                        }
                        if (MagBones.IsValidIndex(BestB) && MagBones[BestB]) ++MagVerts;
                    }
                    bUseTri = (MagVerts >= 2);
                }
                if (!bUseTri) continue;
                AddTri(
                    Rel.TransformPosition(FVector(Skinned[I0])),
                    Rel.TransformPosition(FVector(Skinned[I1])),
                    Rel.TransformPosition(FVector(Skinned[I2])));
                ++Added;
            }
        }
        if (Added > 0)
        {
            if (!SourceDesc.IsEmpty()) SourceDesc += TEXT("+");
            SourceDesc += FString::Printf(TEXT("SK:%s(%dtris)"), *Asset->GetName(), Added);
        }
    }

    static bool RayHitsTri(const FVector& Origin, const FVector& Dir, const FTri& T, double& OutT)
    {
        const FVector E1 = T.B - T.A, E2 = T.C - T.A;
        const FVector H = FVector::CrossProduct(Dir, E2);
        const double A = FVector::DotProduct(E1, H);
        if (FMath::Abs(A) < 1e-9) return false;
        const double F = 1.0 / A;
        const FVector S = Origin - T.A;
        const double U = F * FVector::DotProduct(S, H);
        if (U < 0.0 || U > 1.0) return false;
        const FVector Q = FVector::CrossProduct(S, E1);
        const double V = F * FVector::DotProduct(Dir, Q);
        if (V < 0.0 || U + V > 1.0) return false;
        const double Dist = F * FVector::DotProduct(E2, Q);
        if (Dist > 1e-5) { OutT = Dist; return true; }
        return false;
    }

    static double PointToTriDistSq(const FVector& P, const FTri& T)
    {
        const FVector Closest = FMath::ClosestPointOnTriangleToPoint(P, T.A, T.B, T.C);
        return FVector::DistSquared(P, Closest);
    }

    bool IsInside(const FVector& P, double& OutDepth) const
    {
        OutDepth = 0.0;
        if (!Bounds.IsValid || !Bounds.IsInsideOrOn(P)) return false;
        // 3 orthogonal-skewed rays majority vote for watertight/near-watertight solid test.
        static const FVector Dirs[3] = {
            FVector(0.9998477, 0.0123456, 0.0123457).GetSafeNormal(),
            FVector(0.0131234, 0.9997891, 0.0156789).GetSafeNormal(),
            FVector(0.0145678, 0.0112345, 0.9998308).GetSafeNormal()
        };
        int32 Votes = 0;
        for (int32 R = 0; R < 3; ++R)
        {
            int32 Hits = 0;
            for (const FTri& T : Tris)
            {
                if (R == 0 && (P.Y < T.Bounds.Min.Y - 0.5 || P.Y > T.Bounds.Max.Y + 0.5 || P.Z < T.Bounds.Min.Z - 0.5 || P.Z > T.Bounds.Max.Z + 0.5 || T.Bounds.Max.X < P.X)) continue;
                if (R == 1 && (P.X < T.Bounds.Min.X - 0.5 || P.X > T.Bounds.Max.X + 0.5 || P.Z < T.Bounds.Min.Z - 0.5 || P.Z > T.Bounds.Max.Z + 0.5 || T.Bounds.Max.Y < P.Y)) continue;
                if (R == 2 && (P.X < T.Bounds.Min.X - 0.5 || P.X > T.Bounds.Max.X + 0.5 || P.Y < T.Bounds.Min.Y - 0.5 || P.Y > T.Bounds.Max.Y + 0.5 || T.Bounds.Max.Z < P.Z)) continue;
                double HitT = 0.0;
                if (RayHitsTri(P, Dirs[R], T, HitT)) ++Hits;
            }
            if ((Hits & 1) != 0) ++Votes;
        }
        if (Votes < 2) return false;
        double BestSq = DBL_MAX;
        for (const FTri& T : Tris)
        {
            const double D = PointToTriDistSq(P, T);
            if (D < BestSq) BestSq = D;
        }
        OutDepth = FMath::Sqrt(BestSq);
        return true;
    }

    double MinDistToPoint(const FVector& P) const
    {
        if (Tris.IsEmpty()) return 999.0;
        double BestSq = DBL_MAX;
        for (const FTri& T : Tris)
        {
            const double D = PointToTriDistSq(P, T);
            if (D < BestSq) BestSq = D;
        }
        return FMath::Sqrt(BestSq);
    }
};

struct FHandVerts
{
    struct FItem { int32 Vert; uint8 Zone; }; // 0=palm, 1=thumb, 2=index, 3=middle, 4=ring, 5=pinky
    TArray<FItem> Items;

    void Initialize(USkeletalMeshComponent* Mesh, FName HandName = TEXT("hand_l"))
    {
        Items.Reset();
        if (!Mesh || !Mesh->GetSkeletalMeshAsset()) return;
        const auto& Ref = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
        const int32 HandIdx = Ref.FindBoneIndex(HandName);
        if (HandIdx == INDEX_NONE) return;
        const auto* RD = Mesh->GetSkeletalMeshAsset()->GetResourceForRendering();
        if (!RD || RD->LODRenderData.IsEmpty()) return;
        const auto& LOD = RD->LODRenderData[0];
        const auto* Weights = Mesh->GetSkinWeightBuffer(0);
        if (!Weights) return;

        TArray<int8> BoneZone;
        BoneZone.Init(-1, Ref.GetNum());
        for (int32 B = 0; B < Ref.GetNum(); ++B)
        {
            if (B != HandIdx && !Ref.BoneIsChildOf(B, HandIdx)) continue;
            const FString N = Ref.GetBoneName(B).ToString().ToLower();
            if (N.StartsWith(TEXT("thumb"))) BoneZone[B] = 1;
            else if (N.StartsWith(TEXT("index_0"))) BoneZone[B] = 2;
            else if (N.StartsWith(TEXT("middle_0"))) BoneZone[B] = 3;
            else if (N.StartsWith(TEXT("ring_0"))) BoneZone[B] = 4;
            else if (N.StartsWith(TEXT("pinky_0"))) BoneZone[B] = 5;
            else BoneZone[B] = 0; // hand_l, metacarpals, palm pads
        }

        for (const auto& Sec : LOD.RenderSections)
        {
            for (uint32 V = Sec.BaseVertexIndex; V < Sec.BaseVertexIndex + Sec.NumVertices; ++V)
            {
                uint16 BestW = 0; int32 BestB = INDEX_NONE;
                for (uint32 J = 0; J < Weights->GetMaxBoneInfluences(); ++J)
                {
                    const uint16 W = Weights->GetBoneWeight(V, J);
                    if (W > BestW) { BestW = W; BestB = Sec.BoneMap[Weights->GetBoneIndex(V, J)]; }
                }
                if (BestB != INDEX_NONE && BoneZone[BestB] >= 0)
                {
                    // Subsample dense MetaHuman meshes by 2x for fast exact scanning while keeping <1.5mm spatial density
                    if ((V & 1u) == 0u) Items.Add({static_cast<int32>(V), static_cast<uint8>(BoneZone[BestB])});
                }
            }
        }
    }
};

static const TCHAR* ZoneName(uint8 Z)
{
    static const TCHAR* Names[] = {TEXT("palm"), TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")};
    return Z < 6 ? Names[Z] : TEXT("none");
}

static double SignedAxialTwistDeg(const FTransform& ParentCS, const FTransform& ChildCS, const FTransform& ParentBindCS, const FTransform& ChildBindCS, const FVector& AxisCS)
{
    const FQuat BindRel = ParentBindCS.GetRotation().Inverse() * ChildBindCS.GetRotation();
    const FQuat CurRel = ParentCS.GetRotation().Inverse() * ChildCS.GetRotation();
    FQuat Delta = CurRel * BindRel.Inverse();
    Delta.Normalize();
    if (Delta.W < 0.0) Delta = FQuat(-Delta.X, -Delta.Y, -Delta.Z, -Delta.W);
    const FVector LocalAxis = ParentCS.GetRotation().UnrotateVector(AxisCS).GetSafeNormal();
    const FVector V(Delta.X, Delta.Y, Delta.Z);
    const double Rad = 2.0 * FMath::Atan2(FVector::DotProduct(V, LocalAxis), double(Delta.W));
    return FMath::RadiansToDegrees(Rad);
}

static double WristBendDeg(const FReferenceSkeleton& Ref, const TArray<FTransform>& BindCS, const TArray<FTransform>& PoseCS, FName HandName)
{
    const int32 W = Ref.FindBoneIndex(HandName);
    if (W == INDEX_NONE) return 0.0;
    const int32 E = Ref.GetParentIndex(W);
    const int32 M = Ref.FindBoneIndex(HandName == TEXT("hand_l") ? TEXT("middle_01_l") : TEXT("middle_01_r"));
    if (E == INDEX_NONE || M == INDEX_NONE || !PoseCS.IsValidIndex(W) || !PoseCS.IsValidIndex(E) || !PoseCS.IsValidIndex(M)) return 0.0;
    const FVector Forearm = (PoseCS[W].GetLocation() - PoseCS[E].GetLocation()).GetSafeNormal();
    const FVector Palm = (PoseCS[M].GetLocation() - PoseCS[W].GetLocation()).GetSafeNormal();
    const FVector BindForearm = (BindCS[W].GetLocation() - BindCS[E].GetLocation()).GetSafeNormal();
    const FVector BindPalm = (BindCS[M].GetLocation() - BindCS[W].GetLocation()).GetSafeNormal();
    const double AngleNow = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Forearm, Palm), -1.0, 1.0)));
    const double AngleRest = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(BindForearm, BindPalm), -1.0, 1.0)));
    return FMath::Abs(AngleNow - AngleRest);
}

static void ComputeBindCS(const FReferenceSkeleton& Ref, TArray<FTransform>& Out)
{
    Out = Ref.GetRefBonePose();
    for (int32 I = 0; I < Out.Num(); ++I)
        if (const int32 P = Ref.GetParentIndex(I); P != INDEX_NONE)
            Out[I] = Out[I] * Out[P];
}

static void MeasureFingerDistortion(const FReferenceSkeleton& Ref, const TArray<FTransform>& BindCS, const TArray<FTransform>& PoseCS,
    double& OutMaxTwistDeg, double& OutMaxHyperExtDeg, FString& OutWorstFinger)
{
    OutMaxTwistDeg = 0.0; OutMaxHyperExtDeg = 0.0; OutWorstFinger = TEXT("none");
    const int32 HandIdx = Ref.FindBoneIndex(TEXT("hand_l"));
    const int32 Idx1 = Ref.FindBoneIndex(TEXT("index_01_l"));
    const int32 Pnk1 = Ref.FindBoneIndex(TEXT("pinky_01_l"));
    const int32 Mid1 = Ref.FindBoneIndex(TEXT("middle_01_l"));
    if (HandIdx == INDEX_NONE || Idx1 == INDEX_NONE || Pnk1 == INDEX_NONE || Mid1 == INDEX_NONE) return;

    // Palm inward (curl) normal on MetaHuman hand_l in hand_l local space
    const FVector BindFwd = (BindCS[Mid1].GetLocation() - BindCS[HandIdx].GetLocation()).GetSafeNormal();
    const FVector BindAcross = (BindCS[Idx1].GetLocation() - BindCS[Pnk1].GetLocation()).GetSafeNormal();
    // Determine curl sign by checking thumb_01 location relative to palm plane
    const int32 Thumb1 = Ref.FindBoneIndex(TEXT("thumb_01_l"));
    FVector BindPalmIn = FVector::CrossProduct(BindFwd, BindAcross).GetSafeNormal();
    if (Thumb1 != INDEX_NONE)
    {
        const FVector ToThumb = BindCS[Thumb1].GetLocation() - BindCS[HandIdx].GetLocation();
        if (FVector::DotProduct(BindPalmIn, ToThumb) < 0.0) BindPalmIn = -BindPalmIn;
    }
    const FVector PalmInLocal = BindCS[HandIdx].GetRotation().UnrotateVector(BindPalmIn);

    const TCHAR* Digits[] = {TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")};
    for (int32 D = 0; D < 5; ++D)
    {
        int32 B[3];
        for (int32 J = 0; J < 3; ++J)
            B[J] = Ref.FindBoneIndex(*FString::Printf(TEXT("%s_%02d_l"), Digits[D], J + 1));
        if (B[0] == INDEX_NONE || B[1] == INDEX_NONE || B[2] == INDEX_NONE) continue;
        for (int32 J = 0; J < 3; ++J)
        {
            const int32 P = Ref.GetParentIndex(B[J]);
            if (P == INDEX_NONE || !PoseCS.IsValidIndex(B[J]) || !PoseCS.IsValidIndex(P)) continue;
            const int32 Next = J < 2 ? B[J + 1] : B[2];
            const int32 Prev = J < 2 ? B[J] : B[1];
            const FVector BoneAxis = (PoseCS[Next].GetLocation() - PoseCS[Prev].GetLocation()).GetSafeNormal();
            const double Twist = FMath::Abs(SignedAxialTwistDeg(PoseCS[P], PoseCS[B[J]], BindCS[P], BindCS[B[J]], BoneAxis));
            // Ignore thumb_01 base opposition roll (anatomically thumb CMC rolls ~40-50 deg)
            const bool bThumbBase = (D == 0 && J == 0);
            if (!bThumbBase && Twist > OutMaxTwistDeg)
            {
                OutMaxTwistDeg = Twist;
                OutWorstFinger = FString::Printf(TEXT("%s_%02d(twist=%.1f)"), Digits[D], J + 1, Twist);
            }
        }
        // Check finger hyperextension on fingers 1..4 (curling BACKWARDS away from palm)
        if (D > 0)
        {
            const FVector CurPalmIn = PoseCS[HandIdx].GetRotation().RotateVector(PalmInLocal);
            const FVector S0 = (PoseCS[B[1]].GetLocation() - PoseCS[B[0]].GetLocation()).GetSafeNormal();
            const FVector S1 = (PoseCS[B[2]].GetLocation() - PoseCS[B[1]].GetLocation()).GetSafeNormal();
            const double BendDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(S0, S1), -1.0, 1.0)));
            const FVector Delta = S1 - S0 * FVector::DotProduct(S1, S0);
            if (FVector::DotProduct(Delta, CurPalmIn) < 0.0 && BendDeg > OutMaxHyperExtDeg)
            {
                OutMaxHyperExtDeg = BendDeg;
            }
        }
    }
}

static bool SaveCapturePNG(USceneCaptureComponent2D* Capture, UTextureRenderTarget2D* RT, UWorld* World,
    const FVector& CamLoc, const FVector& LookAt, float FOV, const FString& FilePath)
{
    if (!Capture || !RT || !World) return false;
    Capture->FOVAngle = FOV;
    Capture->SetWorldLocationAndRotation(CamLoc, (LookAt - CamLoc).Rotation());
    World->SendAllEndOfFrameUpdates();
    FlushRenderingCommands();
    Capture->CaptureScene();
    FlushRenderingCommands();
    TArray<FColor> Pixels;
    FReadSurfaceDataFlags Flags(RCM_UNorm);
    Flags.SetLinearToGamma(false);
    if (!RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels, Flags)) return false;
    for (FColor& C : Pixels) C.A = 255;
    TArray64<uint8> PNG;
    FImageUtils::PNGCompressImageArray(RT->SizeX, RT->SizeY, Pixels, PNG);
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(FilePath), true);
    return FFileHelper::SaveArrayToFile(PNG, *FilePath);
}
}

int32 UShotgunAttachmentAuditCommandlet::RunRifleReload3PAudit(const FString& Params)
{
    using namespace RifleReload3PAuditHelper;
    const FString Original = FCommandLine::Get();
    FCommandLine::Set(*(Original + TEXT(" -ShotgunAttachmentAudit -ColdSteelProfile=RifleReload3PAudit_") + FGuid::NewGuid().ToString(EGuidFormats::Digits)));

    FString OutDir;
    if (!FParse::Value(*Params, TEXT("OutDir="), OutDir) || OutDir.IsEmpty())
        OutDir = TEXT("F:/FPSGAMEData/ArtReviews/RifleReloadHandFix3P20261209/Before");
    FString BodyParam = TEXT("jason");
    FParse::Value(*Params, TEXT("Body="), BodyParam);
    FString CaseFilter;
    FParse::Value(*Params, TEXT("CaseFilter="), CaseFilter);
    const bool bRenderShots = !FParse::Param(*Params, TEXT("NoRender"));
    const bool bIncludeEmpty = FParse::Param(*Params, TEXT("IncludeEmpty"));
    const int32 ImageRes = 640;

    IFileManager::Get().MakeDirectory(*OutDir, true);
    auto* GI = NewObject<UGameInstance>(GEngine); GI->AddToRoot();
    GI->InitializeStandalone(TEXT("RifleReload3PAuditWorld"));
    auto* World = GI->GetWorld();
    auto* Model = GI->GetSubsystem<UColdSteelStatusModel>();
    if (!World || !Model || !Model->IsAudit()) return 2;

    // Clean studio lights so D3D12 renders show crisp palm/finger/magazine detail
    if (bRenderShots)
    {
        auto* Key = World->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-32.f, -35.f, 0.f));
        if (Key && Key->GetLightComponent())
        {
            Key->GetLightComponent()->SetIntensity(4.0f);
            Key->GetLightComponent()->SetLightColor(FLinearColor(1.0f, 0.98f, 0.95f));
            Key->GetLightComponent()->SetCastShadows(false);
        }
        auto* Fill = World->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(15.f, 140.f, 0.f));
        if (Fill && Fill->GetLightComponent())
        {
            Fill->GetLightComponent()->SetIntensity(2.2f);
            Fill->GetLightComponent()->SetLightColor(FLinearColor(0.85f, 0.92f, 1.0f));
            Fill->GetLightComponent()->SetCastShadows(false);
        }
        auto* Sky = World->SpawnActor<ASkyLight>(FVector(0, 0, 800), FRotator::ZeroRotator);
        if (Sky && Sky->GetLightComponent())
        {
            Sky->GetLightComponent()->SourceType = ESkyLightSourceType::SLS_SpecifiedCubemap;
            Sky->GetLightComponent()->SetIntensity(1.5f);
            Sky->GetLightComponent()->SetLightColor(FLinearColor(0.75f, 0.80f, 0.90f));
            Sky->GetLightComponent()->RecaptureSky();
        }
    }

    auto* CameraActor = bRenderShots ? World->SpawnActor<ASceneCapture2D>() : nullptr;
    USceneCaptureComponent2D* Capture = CameraActor ? CameraActor->GetCaptureComponent2D() : nullptr;
    UTextureRenderTarget2D* RT = nullptr;
    if (Capture)
    {
        RT = NewObject<UTextureRenderTarget2D>(CameraActor);
        RT->RenderTargetFormat = RTF_RGBA8;
        RT->InitAutoFormat(ImageRes, ImageRes);
        RT->UpdateResourceImmediate(true);
        Capture->TextureTarget = RT;
        Capture->CaptureSource = SCS_FinalColorLDR;
        Capture->bCaptureEveryFrame = false;
        Capture->bCaptureOnMovement = false;
        Capture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
        Capture->ShowFlags.SetAtmosphere(false);
        Capture->ShowFlags.SetFog(false);
        Capture->ShowFlags.SetVolumetricFog(false);
        Capture->ShowFlags.SetBloom(false);
        Capture->ShowFlags.SetMotionBlur(false);
        Capture->PostProcessSettings.bOverride_AutoExposureMethod = true;
        Capture->PostProcessSettings.AutoExposureMethod = AEM_Manual;
        Capture->PostProcessSettings.bOverride_AutoExposureBias = true;
        Capture->PostProcessSettings.AutoExposureBias = 1.0f;
    }

    auto Seed = Model->Snapshot();
    Seed.Items.Reset(); Seed.ActiveWeaponSlot = 6; Seed.ActiveProductionTool.Reset(); Seed.DungeonRun = {};
    Seed.AmmoPouch.Add(TEXT("ammo_556"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_762"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_12g"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_127"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_338"), 200);
    Model->Current = Seed;

    auto* PC = World->SpawnActor<APlayerController>(); PC->SetAsLocalPlayerController();
    PC->SetPlayerState(World->SpawnActor<AColdSteelPlayerState>());
    auto* Pawn = World->SpawnActor<AFPSGAMECharacter>(FVector(0, 0, 500), FRotator::ZeroRotator); PC->Possess(Pawn);
    Pawn->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Pawn->DispatchBeginPlay();
    Model->CurrentPawn = Pawn;
    auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
    if (!Body || !Body->BodyAnimation || !Body->GetBodyMesh()) return 2;
    Pawn->SetActorTickEnabled(false);
    Body->SetComponentTickEnabled(false);

    if (auto* Tuning = GI->GetSubsystem<UDevelopmentTuningSubsystem>())
        Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, true, PC);

    // Wait out async appearance or clear initial pending flag so body renders visibly.
    if (Body->AppearanceLoad.IsValid()) Body->AppearanceLoad->WaitUntilComplete(30.f);
    FlushAsyncLoading();
    Body->bInitialAppearancePending = false;
    Body->ApplyWorldBodyVisibility();

    TArray<FName> Bodies;
    if (BodyParam.Equals(TEXT("both"), ESearchCase::IgnoreCase)) { Bodies.Add(TEXT("jason")); Bodies.Add(TEXT("kaitlin")); }
    else Bodies.Add(FName(*BodyParam.ToLower()));

    struct FCaseDef { const TCHAR* Weapon; const TCHAR* Mag; const TCHAR* ReloadDev; const TCHAR* Category; };
    const FCaseDef Cases[] = {
        // Rifles / DMRs / Sniper
        {TEXT("ue_m4a1"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_m4a1"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_m4a1"), TEXT("large_drum"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_akm"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_akm"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_akm"), TEXT("large_drum"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_qbz191"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_qbz191"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_qbz191"), TEXT("large_drum"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_hk416"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_hk416"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_hk416"), TEXT("large_drum"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_m16a2"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_m16a2"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_m16a2"), TEXT("large_drum"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_a762"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_a762"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_a762"), TEXT("large_drum"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_ash12"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_ash12"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_svd"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_svd"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_svch"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_svch"), TEXT("ext_mag"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_m24"), TEXT("false"), TEXT(""), TEXT("Rifle")},
        {TEXT("ue_m24"), TEXT("m24_extended_mag_10"), TEXT(""), TEXT("Rifle")},
        // Machine Guns (LMGs)
        {TEXT("ue_m249"), TEXT("false"), TEXT(""), TEXT("LMG")},
        {TEXT("ue_m249"), TEXT("m249_side_mag_30"), TEXT(""), TEXT("LMG")},
        {TEXT("ue_m249"), TEXT("m249_side_mag_45"), TEXT(""), TEXT("LMG")},
        {TEXT("ue_pkm_lowpoly"), TEXT("false"), TEXT(""), TEXT("LMG")},
        {TEXT("ue_lmg201"), TEXT("false"), TEXT(""), TEXT("LMG")},
        {TEXT("ue_lmg201"), TEXT("lmg201_cloth_box"), TEXT(""), TEXT("LMG")},
        {TEXT("ue_lmg201"), TEXT("large_drum"), TEXT(""), TEXT("LMG")},
        // Shotguns
        {TEXT("ue_saiga12k"), TEXT("false"), TEXT(""), TEXT("Shotgun")},
        {TEXT("ue_saiga12k"), TEXT("saiga12k_ext12"), TEXT(""), TEXT("Shotgun")},
        {TEXT("ue_saiga12k"), TEXT("saiga12k_drum20"), TEXT(""), TEXT("Shotgun")},
        {TEXT("ue_super90"), TEXT("false"), TEXT(""), TEXT("Shotgun")},
        {TEXT("ue_super90"), TEXT("super90_extended_tube"), TEXT(""), TEXT("Shotgun")},
        {TEXT("ue_super90"), TEXT("false"), TEXT("super90_speedloader"), TEXT("Shotgun")},
        {TEXT("ue_m870"), TEXT("false"), TEXT(""), TEXT("Shotgun")},
        {TEXT("ue_m870"), TEXT("m870_tube_extension"), TEXT(""), TEXT("Shotgun")},
    };

    const auto TickPose = [](USkeletalMeshComponent* Mesh, float Delta = 0.f)
    {
        ++GFrameCounter;
        Mesh->TickAnimation(Delta, false);
        Mesh->RefreshBoneTransforms();
        Mesh->UpdateChildTransforms();
    };

    TArray<TSharedPtr<FJsonValue>> SummaryRows;
    for (FName BodyId : Bodies)
    {
        if (const auto* Cfg = Body->BodyConfigurations.Find(BodyId))
        {
            Body->Configuration = *Cfg;
            Body->InitializeBody(false);
            Body->bInitialAppearancePending = false;
            Body->ApplyWorldBodyVisibility();
        }
        auto* BodyMesh = Body->GetBodyMesh();
        if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) continue;
        BodyMesh->SetOwnerNoSee(false);
        BodyMesh->SetVisibility(true);
        BodyMesh->SetHiddenInGame(false);
        BodyMesh->SetForcedLOD(1);

        const auto& BodyRef = BodyMesh->GetSkeletalMeshAsset()->GetRefSkeleton();
        TArray<FTransform> BodyBindCS;
        ComputeBindCS(BodyRef, BodyBindCS);
        const int32 LowerIdx = BodyRef.FindBoneIndex(TEXT("lowerarm_l"));
        const int32 Twist1Idx = BodyRef.FindBoneIndex(TEXT("lowerarm_twist_01_l"));
        const int32 Twist2Idx = BodyRef.FindBoneIndex(TEXT("lowerarm_twist_02_l"));
        const int32 HandLIdx = BodyRef.FindBoneIndex(TEXT("hand_l"));
        const int32 HandRIdx = BodyRef.FindBoneIndex(TEXT("hand_r"));

        FHandVerts BodyHandVerts;
        BodyHandVerts.Initialize(BodyMesh, TEXT("hand_l"));
        FPistolReloadSkinProbe TorsoProbe;
        TorsoProbe.Initialize(BodyMesh);

        for (const auto& C : Cases)
        {
            const FString MagLabel = FCString::Strlen(C.ReloadDev) > 0 ? FString(C.ReloadDev) : FString(C.Mag);
            const FString Key = FString::Printf(TEXT("%s__%s__%s"), *BodyId.ToString(), C.Weapon, *MagLabel);
            if (!CaseFilter.IsEmpty() && !Key.Contains(CaseFilter)) continue;

            auto Item = Model->CreateItem(C.Weapon);
            Item.Place = 1; Item.Cell = 6; Item.Magazine = 3;
            {
                TSharedPtr<FJsonObject> Data;
                FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Data);
                if (!Data) Data = MakeShared<FJsonObject>();
                auto Parts = MakeShared<FJsonObject>();
                Parts->SetStringField(TEXT("magazine"), C.Mag);
                if (FCString::Strlen(C.ReloadDev) > 0) Parts->SetStringField(TEXT("reload_device"), C.ReloadDev);
                Data->SetObjectField(TEXT("gunsmith_parts"), Parts);
                Data->SetNumberField(TEXT("gunsmith_version"), 1);
                Item.Data.Reset();
                FJsonSerializer::Serialize(Data.ToSharedRef(), TJsonWriterFactory<>::Create(&Item.Data));
            }
            Model->Current = Seed;
            Model->Current.Items = {Item};
            Pawn->ApplyColdSteelProfile(Model);
            Pawn->WeaponState = EAKMWeaponState::Idle;
            Pawn->ActiveActionAnimation = nullptr;
            Pawn->bInventoryWeaponReady = true;
            Pawn->bIsAiming = false; Pawn->WeaponADSFactor = 0.f;
            Pawn->UpdateActionPose(0.f);
            FlushAsyncLoading();
            auto* Source = Pawn->AKMViewmodel.Get();
            if (!Source || !Source->GetSkeletalMeshAsset()) continue;
            TickPose(Source, 0.f);
            Body->DisplayState = Body->SampleLocalState();
            Body->CaptureEquipment();
            if (Body->MotionBindings.IsEmpty() || !Body->MotionBindings[0].Mesh.IsValid()) continue;

            // Ensure world body & weapon are visible to SceneCapture2D
            BodyMesh->SetOwnerNoSee(false); BodyMesh->SetVisibility(true); BodyMesh->SetHiddenInGame(false);
            auto* WorldWeapon = Body->MotionBindings[0].Mesh.Get();
            WorldWeapon->SetOwnerNoSee(false); WorldWeapon->SetVisibility(true); WorldWeapon->SetHiddenInGame(false);
            for (const auto& P : Body->MotionBindings[0].Parts)
                if (auto* Comp = P.Get()) Comp->SetOwnerNoSee(false);
            if (auto* RP = Body->MotionBindings[0].ReloadProp.Get()) RP->SetOwnerNoSee(false);

            const auto& SrcRef = Source->GetSkeletalMeshAsset()->GetRefSkeleton();
            TArray<FTransform> SrcBindCS;
            ComputeBindCS(SrcRef, SrcBindCS);
            const int32 SrcLowerIdx = SrcRef.FindBoneIndex(TEXT("lowerarm_l"));
            const int32 SrcHandLIdx = SrcRef.FindBoneIndex(TEXT("hand_l"));
            FHandVerts SrcHandVerts;
            SrcHandVerts.Initialize(Source, TEXT("hand_l"));

            const TArray<bool> ReloadModes = bIncludeEmpty ? TArray<bool>{false, true} : TArray<bool>{false};
            for (bool bEmpty : ReloadModes)
            {
                // Exact runtime reload clip selection matching FPSGAMECharacterReloadInput.cpp & Super90.cpp
                UAnimSequence* Clip = bEmpty ? Pawn->ReloadEmptyAnimation.Get() : Pawn->ReloadAnimation.Get();
                if (Pawn->HasM249SideMagazine())
                    Clip = LoadObject<UAnimSequence>(nullptr, *M249SideMagazine::AnimationPath(bEmpty));
                if (Pawn->bDrumInstalled)
                    Clip = bEmpty ? Pawn->DrumReloadEmptyAnimation.Get() : Pawn->DrumReloadAnimation.Get();
                if (Pawn->HasLMG201ClothBox())
                    Clip = bEmpty ? Pawn->LMG201ClothReloadEmptyAnimation.Get() : Pawn->LMG201ClothReloadAnimation.Get();
                if (FString(C.Weapon) == TEXT("ue_m4a1") && !Pawn->bDrumInstalled && (FString(C.Mag) == TEXT("false") || FString(C.Mag) == TEXT("ext_mag")))
                {
                    if (auto* Ext = LoadObject<UAnimSequence>(nullptr, bEmpty ? TEXT("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload_empty") : TEXT("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload")))
                        if (Ext->GetSkeleton() == Source->GetSkeletalMeshAsset()->GetSkeleton()) Clip = Ext;
                }
                else if (FString(C.Weapon) == TEXT("ue_akm") && FString(C.Mag) == TEXT("ext_mag") && AKMSoviet::Matches(Source))
                {
                    if (auto* Ext = LoadObject<UAnimSequence>(nullptr, bEmpty ? TEXT("/Game/Weapons/ExtMagContact20260919/A_AKM_ExtContact_reload_empty") : TEXT("/Game/Weapons/ExtMagContact20260919/A_AKM_ExtContact_reload")))
                        if (Ext->GetSkeleton() == Source->GetSkeletalMeshAsset()->GetSkeleton()) Clip = Ext;
                }
                if (FCString::Strlen(C.ReloadDev) > 0)
                {
                    Pawn->bSuper90SpeedReload = true;
                    Pawn->Super90ReloadCount = 4;
                    const auto& Clips = bEmpty ? Pawn->Super90LoaderEmpty : Pawn->Super90LoaderNormal;
                    if (Clips.IsValidIndex(4) && Clips[4]) Clip = Clips[4].Get();
                }
                else Pawn->bSuper90SpeedReload = false;

                if (!Clip)
                {
                    UE_LOG(LogTemp, Warning, TEXT("RELOAD3P_SKIP %s empty=%d no clip"), *Key, bEmpty ? 1 : 0);
                    continue;
                }

                // Settle ready pose first so RifleRestHand & RifleHold are clean
                Pawn->WeaponState = EAKMWeaponState::Idle;
                Pawn->ActiveActionAnimation = nullptr;
                Pawn->UpdateActionPose(0.f);
                TickPose(Source, 0.f);
                {
                    auto IdleState = Body->SampleLocalState();
                    Body->CaptureMotion(IdleState);
                    Body->DisplayState = IdleState;
                    Body->ApplyMotion(1.f);
                    auto* Anim = Body->BodyAnimation.Get();
                    Anim->BodyState = Anim->UpperState = Anim->MotionState = IdleState;
                    Anim->UpperAlpha = 0.f; Anim->CrouchAlpha = 0.f; Anim->AimAlpha = 0.f; Anim->Speed = 0.f;
                    for (int32 S = 0; S < 6; ++S) TickPose(BodyMesh, 1.f / 60.f);
                }

                double PeakWristTwistJump = 0.0, PeakLowerToHandTwist = 0.0, PeakWristBend = 0.0;
                double PeakSrcWristBend = 0.0, PeakSrcWristTwist = 0.0;
                double PeakFingerTwist = 0.0, PeakFingerHyperExt = 0.0, PeakTorsoClip = 0.0, PeakHandErr = 0.0;
                double PeakMagClipCm = 0.0, PeakSrcMagClipCm = 0.0;
                int32 PeakMagClipVerts = 0, PeakSrcMagClipVerts = 0;
                FString PeakMagClipZone = TEXT("none"), PeakWorstFinger = TEXT("none"), MagSourceDesc;
                float BestShotPhase = 0.45f;
                double BestShotScore = -1.0;

                const float ClipLen = FMath::Max(0.05f, Clip->GetPlayLength());
                TArray<TSharedPtr<FJsonValue>> PhaseSamples;

                for (int32 Step = 1; Step <= 19; ++Step)
                {
                    const float Phase = Step * 0.05f;
                    Pawn->WeaponState = bEmpty ? EAKMWeaponState::ReloadingEmpty : EAKMWeaponState::Reloading;
                    Pawn->bPendingEmptyReload = bEmpty;
                    Pawn->ActiveActionAnimation = Clip;
                    Pawn->ActionPlayRate = 1.f;
                    Pawn->ActionStartPosition = 0.f;
                    Pawn->WeaponStateDuration = Pawn->ActionDuration = ClipLen;
                    Pawn->WeaponStateElapsed = Pawn->ActionElapsed = Phase * ClipLen;
                    Pawn->UpdateActionPose(0.f);
                    if (Pawn->GunplayAnimation)
                    {
                        Pawn->GunplayAnimation->ActionClip = Clip;
                        Pawn->GunplayAnimation->ActionTime = Phase * ClipLen;
                        Pawn->GunplayAnimation->ActionAlpha = 1.f;
                    }
                    TickPose(Source, 0.f);

                    auto State = Body->SampleLocalState();
                    State.Action = bEmpty ? EFPSBodyAction::ReloadEmpty : EFPSBodyAction::Reload;
                    State.ActionDuration = ClipLen;
                    State.ActionStartedAt = 1.0f;
                    Body->CaptureMotion(State);
                    Body->DisplayState = State;
                    Body->ApplyMotion(1.f); // instant alpha=1 local
                    auto* Anim = Body->BodyAnimation.Get();
                    Anim->BodyState = Anim->UpperState = Anim->MotionState = State;
                    Anim->Clock = 1.0f + Phase * ClipLen;
                    Anim->UpperAlpha = 1.f; Anim->CrouchAlpha = 0.f; Anim->AimAlpha = 0.f; Anim->Speed = 0.f;
                    // Tick 12 frames so HandBlendAge settles completely to Blend=1.0
                    for (int32 S = 0; S < 12; ++S)
                    {
                        Body->ApplyMotion(1.f / 60.f);
                        TickPose(BodyMesh, 1.f / 60.f);
                    }
                    WorldWeapon->UpdateComponentToWorld();
                    WorldWeapon->UpdateChildTransforms();

                    const auto& BodyCS = BodyMesh->GetComponentSpaceTransforms();
                    const auto& SrcCS = Source->GetComponentSpaceTransforms();
                    const FVector ForearmAxis = (BodyCS[HandLIdx].GetLocation() - BodyCS[LowerIdx].GetLocation()).GetSafeNormal();
                    const double LowerToHandTwist = FMath::Abs(SignedAxialTwistDeg(BodyCS[LowerIdx], BodyCS[HandLIdx], BodyBindCS[LowerIdx], BodyBindCS[HandLIdx], ForearmAxis));
                    int32 DistalTwistIdx = LowerIdx;
                    if (Twist1Idx != INDEX_NONE && Twist2Idx != INDEX_NONE)
                    {
                        const double D1 = FVector::Distance(BodyBindCS[Twist1Idx].GetLocation(), BodyBindCS[HandLIdx].GetLocation());
                        const double D2 = FVector::Distance(BodyBindCS[Twist2Idx].GetLocation(), BodyBindCS[HandLIdx].GetLocation());
                        DistalTwistIdx = (D1 <= D2) ? Twist1Idx : Twist2Idx;
                    }
                    else if (Twist1Idx != INDEX_NONE) DistalTwistIdx = Twist1Idx;
                    else if (Twist2Idx != INDEX_NONE) DistalTwistIdx = Twist2Idx;
                    const double WristTwistJump = FMath::Abs(SignedAxialTwistDeg(BodyCS[DistalTwistIdx], BodyCS[HandLIdx], BodyBindCS[DistalTwistIdx], BodyBindCS[HandLIdx], ForearmAxis));
                    const double WristBend = WristBendDeg(BodyRef, BodyBindCS, BodyCS, TEXT("hand_l"));

                    double SrcBend = 0.0, SrcTwist = 0.0;
                    if (SrcLowerIdx != INDEX_NONE && SrcHandLIdx != INDEX_NONE)
                    {
                        const FVector SrcFA = (SrcCS[SrcHandLIdx].GetLocation() - SrcCS[SrcLowerIdx].GetLocation()).GetSafeNormal();
                        SrcTwist = FMath::Abs(SignedAxialTwistDeg(SrcCS[SrcLowerIdx], SrcCS[SrcHandLIdx], SrcBindCS[SrcLowerIdx], SrcBindCS[SrcHandLIdx], SrcFA));
                        SrcBend = WristBendDeg(SrcRef, SrcBindCS, SrcCS, TEXT("hand_l"));
                    }

                    // Target reach error on hand_l
                    double HandErr = 0.0;
                    if (Body->DisplayState.Contacts.HasSupportGrip && HandRIdx != INDEX_NONE)
                    {
                        const FTransform ExpectedL = Anim->LeftGripFromRight * BodyCS[HandRIdx];
                        HandErr = FVector::Distance(ExpectedL.GetLocation(), BodyCS[HandLIdx].GetLocation());
                    }

                    // Finger distortion
                    double FTwist = 0.0, FHyper = 0.0; FString WorstF;
                    MeasureFingerDistortion(BodyRef, BodyBindCS, BodyCS, FTwist, FHyper, WorstF);

                    // Torso clip
                    TorsoProbe.Update(BodyMesh);
                    const double TorsoDepth = TorsoProbe.Arm(1).Depth;

                    // Build 3P magazine mesh in Body component space
                    FMagMesh Mag3P;
                    const FTransform BodyWorld = BodyMesh->GetComponentTransform();
                    bool bFoundStaticMag = false;
                    for (const auto& WeakPart : Body->MotionBindings[0].Parts)
                    {
                        auto* Part = WeakPart.Get();
                        if (!Part || !Part->GetStaticMesh() || !Part->IsVisible() || Part->bHiddenInGame) continue;
                        const FString MName = Part->GetStaticMesh()->GetName();
                        if (FMagMesh::IsMagazineName(MName))
                        {
                            Mag3P.AddStaticMesh(Part, BodyWorld);
                            bFoundStaticMag = true;
                        }
                    }
                    if (!bFoundStaticMag)
                        Mag3P.AddSkeletalMagSections(WorldWeapon, BodyWorld, false);
                    if (auto* RP = Body->MotionBindings[0].ReloadProp.Get(); RP && RP->IsVisible() && !RP->bHiddenInGame)
                        Mag3P.AddSkeletalMagSections(RP, BodyWorld, true);

                    if (MagSourceDesc.IsEmpty() && !Mag3P.SourceDesc.IsEmpty()) MagSourceDesc = Mag3P.SourceDesc;

                    // Measure 3P hand_l penetration into Mag3P
                    int32 ClipVerts3P = 0; double MaxClip3P = 0.0; uint8 DeepZone = 0;
                    double MinHandMagDist = 999.0;
                    if (!Mag3P.Tris.IsEmpty() && Mag3P.Bounds.IsValid)
                    {
                        const FBox Padded = Mag3P.Bounds.ExpandBy(0.5);
                        MinHandMagDist = Mag3P.MinDistToPoint(BodyCS[HandLIdx].GetLocation());
                        for (const auto& ItemV : BodyHandVerts.Items)
                        {
                            const FVector P = FVector(TorsoProbe.Vertices[ItemV.Vert]);
                            if (!Padded.IsInsideOrOn(P)) continue;
                            double D = 0.0;
                            if (Mag3P.IsInside(P, D) && D > 0.15)
                            {
                                ++ClipVerts3P;
                                if (D > MaxClip3P) { MaxClip3P = D; DeepZone = ItemV.Zone; }
                            }
                        }
                    }

                    // Measure 1P Source hand_l penetration into 1P magazine for direct comparison
                    int32 ClipVerts1P = 0; double MaxClip1P = 0.0;
                    {
                        FMagMesh Mag1P;
                        const FTransform SrcWorld = Source->GetComponentTransform();
                        bool bSrcStatic = false;
                        for (const auto& WeakPart : Body->MotionBindings[0].Definition.SourceParts)
                        {
                            auto* Part = WeakPart.Get();
                            if (!Part || !Part->GetStaticMesh() || !Part->IsVisible() || Part->bHiddenInGame) continue;
                            if (FMagMesh::IsMagazineName(Part->GetStaticMesh()->GetName()))
                            {
                                Mag1P.AddStaticMesh(Part, SrcWorld);
                                bSrcStatic = true;
                            }
                        }
                        if (!bSrcStatic) Mag1P.AddSkeletalMagSections(Source, SrcWorld, false);
                        if (auto* RP = Body->MotionBindings[0].Definition.ReloadPropSource.Get(); RP && RP->IsVisible() && !RP->bHiddenInGame)
                            Mag1P.AddSkeletalMagSections(RP, SrcWorld, true);
                        if (!Mag1P.Tris.IsEmpty() && Mag1P.Bounds.IsValid)
                        {
                            TArray<FVector3f> SrcSkinned;
                            FPistolReloadSkinProbe::Skin(Source, SrcSkinned);
                            const FBox Padded1P = Mag1P.Bounds.ExpandBy(0.5);
                            for (const auto& ItemV : SrcHandVerts.Items)
                            {
                                if (!SrcSkinned.IsValidIndex(ItemV.Vert)) continue;
                                const FVector P = FVector(SrcSkinned[ItemV.Vert]);
                                if (!Padded1P.IsInsideOrOn(P)) continue;
                                double D = 0.0;
                                if (Mag1P.IsInside(P, D) && D > 0.15)
                                {
                                    ++ClipVerts1P;
                                    if (D > MaxClip1P) MaxClip1P = D;
                                }
                            }
                        }
                    }

                    PeakWristTwistJump = FMath::Max(PeakWristTwistJump, WristTwistJump);
                    PeakLowerToHandTwist = FMath::Max(PeakLowerToHandTwist, LowerToHandTwist);
                    PeakWristBend = FMath::Max(PeakWristBend, WristBend);
                    PeakSrcWristBend = FMath::Max(PeakSrcWristBend, SrcBend);
                    PeakSrcWristTwist = FMath::Max(PeakSrcWristTwist, SrcTwist);
                    if (FTwist > PeakFingerTwist) { PeakFingerTwist = FTwist; PeakWorstFinger = WorstF; }
                    PeakFingerHyperExt = FMath::Max(PeakFingerHyperExt, FHyper);
                    PeakTorsoClip = FMath::Max(PeakTorsoClip, TorsoDepth);
                    PeakHandErr = FMath::Max(PeakHandErr, HandErr);
                    if (MaxClip3P > PeakMagClipCm)
                    {
                        PeakMagClipCm = MaxClip3P;
                        PeakMagClipVerts = ClipVerts3P;
                        PeakMagClipZone = ZoneName(DeepZone);
                    }
                    if (MaxClip1P > PeakSrcMagClipCm) { PeakSrcMagClipCm = MaxClip1P; PeakSrcMagClipVerts = ClipVerts1P; }

                    // Pick the most informative magazine-contact beat (in active reload window 0.15..0.80) for D3D12 macro photo
                    if (Phase >= 0.15f && Phase <= 0.80f)
                    {
                        const double ProximityBonus = FMath::Clamp(15.0 - MinHandMagDist, 0.0, 15.0);
                        const double Score = MaxClip3P * 10.0 + (WristTwistJump > 40.0 ? WristTwistJump * 0.05 : 0.0) + ProximityBonus;
                        if (Score > BestShotScore) { BestShotScore = Score; BestShotPhase = Phase; }
                    }

                    auto PObj = MakeShared<FJsonObject>();
                    PObj->SetNumberField(TEXT("phase"), Phase);
                    PObj->SetNumberField(TEXT("wrist_twist_jump_deg"), WristTwistJump);
                    PObj->SetNumberField(TEXT("lowerarm_hand_twist_deg"), LowerToHandTwist);
                    PObj->SetNumberField(TEXT("wrist_bend_deg"), WristBend);
                    PObj->SetNumberField(TEXT("src_wrist_bend_deg"), SrcBend);
                    PObj->SetNumberField(TEXT("src_wrist_twist_deg"), SrcTwist);
                    PObj->SetNumberField(TEXT("finger_twist_deg"), FTwist);
                    PObj->SetNumberField(TEXT("finger_hyperext_deg"), FHyper);
                    PObj->SetNumberField(TEXT("hand_err_cm"), HandErr);
                    PObj->SetNumberField(TEXT("torso_clip_cm"), TorsoDepth);
                    PObj->SetNumberField(TEXT("mag_dist_cm"), MinHandMagDist);
                    PObj->SetNumberField(TEXT("mag_clip_verts"), ClipVerts3P);
                    PObj->SetNumberField(TEXT("mag_clip_cm"), MaxClip3P);
                    PObj->SetStringField(TEXT("mag_clip_zone"), ClipVerts3P > 0 ? ZoneName(DeepZone) : TEXT("none"));
                    PObj->SetNumberField(TEXT("src_mag_clip_verts"), ClipVerts1P);
                    PObj->SetNumberField(TEXT("src_mag_clip_cm"), MaxClip1P);
                    PhaseSamples.Add(MakeShared<FJsonValueObject>(PObj));
                }

                // Render D3D12 MACRO + ARM close-up at BestShotPhase
                FString ShotMacroRel, ShotArmRel;
                if (bRenderShots && Capture && RT)
                {
                    Pawn->WeaponState = bEmpty ? EAKMWeaponState::ReloadingEmpty : EAKMWeaponState::Reloading;
                    Pawn->bPendingEmptyReload = bEmpty;
                    Pawn->ActiveActionAnimation = Clip;
                    Pawn->WeaponStateDuration = Pawn->ActionDuration = ClipLen;
                    Pawn->WeaponStateElapsed = Pawn->ActionElapsed = BestShotPhase * ClipLen;
                    Pawn->UpdateActionPose(0.f);
                    if (Pawn->GunplayAnimation)
                    {
                        Pawn->GunplayAnimation->ActionClip = Clip;
                        Pawn->GunplayAnimation->ActionTime = BestShotPhase * ClipLen;
                        Pawn->GunplayAnimation->ActionAlpha = 1.f;
                    }
                    TickPose(Source, 0.f);
                    auto State = Body->SampleLocalState();
                    State.Action = bEmpty ? EFPSBodyAction::ReloadEmpty : EFPSBodyAction::Reload;
                    State.ActionDuration = ClipLen;
                    State.ActionStartedAt = 1.0f;
                    Body->CaptureMotion(State);
                    Body->DisplayState = State;
                    auto* Anim = Body->BodyAnimation.Get();
                    Anim->BodyState = Anim->UpperState = Anim->MotionState = State;
                    Anim->Clock = 1.0f + BestShotPhase * ClipLen;
                    Anim->UpperAlpha = 1.f;
                    for (int32 S = 0; S < 12; ++S)
                    {
                        Body->ApplyMotion(1.f / 60.f);
                        TickPose(BodyMesh, 1.f / 60.f);
                    }
                    WorldWeapon->UpdateComponentToWorld();
                    WorldWeapon->UpdateChildTransforms();

                    Capture->ClearShowOnlyComponents();
                    Capture->ShowOnlyComponent(BodyMesh);
                    Capture->ShowOnlyComponent(WorldWeapon);
                    for (const auto& P : Body->MotionBindings[0].Parts)
                        if (auto* Comp = P.Get(); Comp && Comp->IsVisible() && !Comp->bHiddenInGame) Capture->ShowOnlyComponent(Comp);
                    if (auto* RP = Body->MotionBindings[0].ReloadProp.Get(); RP && RP->IsVisible() && !RP->bHiddenInGame)
                        Capture->ShowOnlyComponent(RP);
                    if (Body->HeadMesh) Capture->ShowOnlyComponent(Body->HeadMesh);

                    const FVector HandLWorld = BodyMesh->GetSocketLocation(TEXT("hand_l"));
                    const FVector ElbowLWorld = BodyMesh->GetSocketLocation(TEXT("lowerarm_l"));
                    const FVector Fwd = Pawn->GetActorForwardVector();
                    const FVector Right = Pawn->GetActorRightVector();
                    const FVector Up = FVector::UpVector;

                    const FString BaseName = FString::Printf(TEXT("%s_%s_p%02d"), *Key, bEmpty ? TEXT("empty") : TEXT("tac"), FMath::RoundToInt(BestShotPhase * 100.f));
                    ShotMacroRel = BaseName + TEXT("_macro.png");
                    ShotArmRel = BaseName + TEXT("_arm.png");

                    // Macro shot: front-left-slightly-low close-up on hand_l & magazine
                    const FVector MacroCam = HandLWorld + Fwd * 22.f - Right * 28.f - Up * 6.f;
                    SaveCapturePNG(Capture, RT, World, MacroCam, HandLWorld, 36.f, OutDir / TEXT("Shots") / ShotMacroRel);

                    // Arm shot: left-front-3/4 medium shot showing elbow, forearm twist, wrist, mag, and torso
                    const FVector ArmFocus = FMath::Lerp(HandLWorld, ElbowLWorld, 0.35f);
                    const FVector ArmCam = ArmFocus + Fwd * 42.f - Right * 58.f + Up * 10.f;
                    SaveCapturePNG(Capture, RT, World, ArmCam, ArmFocus, 42.f, OutDir / TEXT("Shots") / ShotArmRel);
                }

                auto Row = MakeShared<FJsonObject>();
                Row->SetStringField(TEXT("key"), Key);
                Row->SetStringField(TEXT("body"), BodyId.ToString());
                Row->SetStringField(TEXT("category"), C.Category);
                Row->SetStringField(TEXT("weapon"), C.Weapon);
                Row->SetStringField(TEXT("magazine"), MagLabel);
                Row->SetBoolField(TEXT("empty_reload"), bEmpty);
                Row->SetStringField(TEXT("clip"), Clip->GetName());
                Row->SetStringField(TEXT("mag_source"), MagSourceDesc);
                Row->SetNumberField(TEXT("peak_wrist_twist_jump_deg"), PeakWristTwistJump);
                Row->SetNumberField(TEXT("peak_lowerarm_hand_twist_deg"), PeakLowerToHandTwist);
                Row->SetNumberField(TEXT("peak_wrist_bend_deg"), PeakWristBend);
                Row->SetNumberField(TEXT("peak_src_wrist_bend_deg"), PeakSrcWristBend);
                Row->SetNumberField(TEXT("peak_src_wrist_twist_deg"), PeakSrcWristTwist);
                Row->SetNumberField(TEXT("peak_finger_twist_deg"), PeakFingerTwist);
                Row->SetStringField(TEXT("worst_finger"), PeakWorstFinger);
                Row->SetNumberField(TEXT("peak_finger_hyperext_deg"), PeakFingerHyperExt);
                Row->SetNumberField(TEXT("peak_hand_err_cm"), PeakHandErr);
                Row->SetNumberField(TEXT("peak_torso_clip_cm"), PeakTorsoClip);
                Row->SetNumberField(TEXT("peak_mag_clip_verts"), PeakMagClipVerts);
                Row->SetNumberField(TEXT("peak_mag_clip_cm"), PeakMagClipCm);
                Row->SetStringField(TEXT("peak_mag_clip_zone"), PeakMagClipZone);
                Row->SetNumberField(TEXT("peak_src_mag_clip_verts"), PeakSrcMagClipVerts);
                Row->SetNumberField(TEXT("peak_src_mag_clip_cm"), PeakSrcMagClipCm);
                Row->SetNumberField(TEXT("shot_phase"), BestShotPhase);
                Row->SetStringField(TEXT("shot_macro"), ShotMacroRel);
                Row->SetStringField(TEXT("shot_arm"), ShotArmRel);
                Row->SetArrayField(TEXT("phases"), PhaseSamples);
                SummaryRows.Add(MakeShared<FJsonValueObject>(Row));

                UE_LOG(LogTemp, Display,
                    TEXT("RELOAD3P [%s] mag=%s empty=%d | twistJump=%.1fdeg lowerTwist=%.1fdeg bend=%.1f(src=%.1f) | fTwist=%.1f(%s) fHyp=%.1f | magClip=%.2fcm(%dv,%s) srcMagClip=%.2fcm(%dv) | torso=%.2fcm err=%.2fcm"),
                    *Key, *MagSourceDesc, bEmpty ? 1 : 0,
                    PeakWristTwistJump, PeakLowerToHandTwist, PeakWristBend, PeakSrcWristBend,
                    PeakFingerTwist, *PeakWorstFinger, PeakFingerHyperExt,
                    PeakMagClipCm, PeakMagClipVerts, *PeakMagClipZone,
                    PeakSrcMagClipCm, PeakSrcMagClipVerts, PeakTorsoClip, PeakHandErr);
            }
        }
    }

    auto Report = MakeShared<FJsonObject>();
    Report->SetStringField(TEXT("body_filter"), BodyParam);
    Report->SetNumberField(TEXT("total_cases"), SummaryRows.Num());
    Report->SetArrayField(TEXT("cases"), SummaryRows);
    FString Json;
    FJsonSerializer::Serialize(Report, TJsonWriterFactory<>::Create(&Json));
    const FString ReportPath = OutDir / TEXT("rifle_reload_3p_audit.json");
    FFileHelper::SaveStringToFile(Json, *ReportPath);
    UE_LOG(LogTemp, Display, TEXT("RELOAD3P_DONE count=%d report=%s"), SummaryRows.Num(), *ReportPath);

    Model->CurrentPawn.Reset();
    for (TActorIterator<AActor> It(World); It; ++It)
    {
        if (It->HasActorBegunPlay())
        {
            It->RouteEndPlay(EEndPlayReason::Quit);
            TInlineComponentArray<UActorComponent*> Comps;
            It->GetComponents(Comps);
            for (auto* Comp : Comps) if (Comp->HasBegunPlay()) Comp->EndPlay(EEndPlayReason::Quit);
        }
    }
    GI->Shutdown();
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
    GI->RemoveFromRoot();
    FCommandLine::Set(*Original);
    return 0;
}
