#include "ShotgunAttachmentAuditCommandlet.h"
#include "FPSGunplayAnimInstance.h"
#include "PistolReloadSkinProbe.h"
#include "WeaponMagazineDrop.h"
#include "G18WeaponAssets.h"
#include "../Characters/FPSBodySinglePistolSource.h"
#include "PistolFamilyR3.h"
#include "GunsmithSystem.h"
#include "M4EnergyAccelerator.h"
#include "M4FrostArcane.h"
#include "HK416SilentHunter.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSPlayerBodyAnimInstance.h"
#include "../Characters/FPSPlayerBodyMeshComponent.h"
#include "../Characters/FPSBodyWeaponMeshComponent.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Characters/FPSArmJointCorrectiveComponent.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "AssetCompilingManager.h"
#include "Camera/CameraComponent.h"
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

namespace ThirdPersonIdleAndGlovesAuditHelper
{
static void SaveCapturePNG(USceneCaptureComponent2D* Capture, UTextureRenderTarget2D* RT, UWorld* World,
    const FVector& CamLoc, const FVector& LookAt, float FOV, const FString& OutPath)
{
    if (!Capture || !RT || !World) return;
    Capture->FOVAngle = FOV;
    const FRotator Rot = (LookAt - CamLoc).Rotation();
    Capture->SetWorldLocationAndRotation(CamLoc, Rot);
    Capture->UpdateComponentToWorld();
    FlushRenderingCommands();
    Capture->CaptureScene();
    FlushRenderingCommands();
    FTextureRenderTargetResource* Res = RT->GameThread_GetRenderTargetResource();
    if (!Res) return;
    TArray<FColor> Pixels;
    FReadSurfaceDataFlags Flags(RCM_UNorm, CubeFace_MAX);
    Flags.SetLinearToGamma(false);
    if (!Res->ReadPixels(Pixels, Flags)) return;
    for (FColor& C : Pixels) C.A = 255;
    FImageView Img(Pixels.GetData(), RT->SizeX, RT->SizeY);
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(OutPath), true);
    FImageUtils::SaveImageByExtension(*OutPath, Img, 100);
}

static bool SaveCapturePNGWithMetrics(USceneCaptureComponent2D* Capture, UTextureRenderTarget2D* RT, UWorld* World,
    const FVector& CamLoc, const FVector& LookAt, float FOV, const FString& OutPath, int32& OutNonBgPixels)
{
    OutNonBgPixels = 0;
    if (!Capture || !RT || !World) return false;
    Capture->FOVAngle = FOV;
    const FRotator Rot = (LookAt - CamLoc).Rotation();
    Capture->SetWorldLocationAndRotation(CamLoc, Rot);
    Capture->UpdateComponentToWorld();
    FlushRenderingCommands();
    Capture->CaptureScene();
    FlushRenderingCommands();
    FTextureRenderTargetResource* Res = RT->GameThread_GetRenderTargetResource();
    if (!Res) return false;
    TArray<FColor> Pixels;
    FReadSurfaceDataFlags Flags(RCM_UNorm, CubeFace_MAX);
    Flags.SetLinearToGamma(false);
    if (!Res->ReadPixels(Pixels, Flags)) return false;
    for (FColor& C : Pixels)
    {
        if (C.R > 3 || C.G > 3 || C.B > 3) ++OutNonBgPixels;
        C.A = 255;
    }
    if (!OutPath.IsEmpty())
    {
        FImageView Img(Pixels.GetData(), RT->SizeX, RT->SizeY);
        IFileManager::Get().MakeDirectory(*FPaths::GetPath(OutPath), true);
        FImageUtils::SaveImageByExtension(*OutPath, Img, 100);
    }
    return true;
}

static void ComputeBindCS(const FReferenceSkeleton& Ref, TArray<FTransform>& OutCS)
{
    OutCS = Ref.GetRefBonePose();
    for (int32 I = 0; I < OutCS.Num(); ++I)
        if (const int32 P = Ref.GetParentIndex(I); P != INDEX_NONE) OutCS[I] = OutCS[I] * OutCS[P];
}

static double SignedAxialTwistDeg(const FTransform& A, const FTransform& B, const FTransform& ABind, const FTransform& BBind, const FVector& Axis)
{
    const FQuat BindRel = (ABind.GetRotation().Inverse() * BBind.GetRotation()).GetNormalized();
    const FQuat ExpectedB = (A.GetRotation() * BindRel).GetNormalized();
    FQuat Residual = (B.GetRotation() * ExpectedB.Inverse()).GetNormalized();
    if (Residual.W < 0.0) Residual = FQuat(-Residual.X, -Residual.Y, -Residual.Z, -Residual.W);
    return FMath::RadiansToDegrees(2.0 * FMath::Atan2(FVector::DotProduct(FVector(Residual.X, Residual.Y, Residual.Z), Axis), double(Residual.W)));
}

static double WristBendDeg(const FReferenceSkeleton& Ref, const TArray<FTransform>& BindCS, const TArray<FTransform>& LiveCS, const TCHAR* Suffix)
{
    const int32 E = Ref.FindBoneIndex(FName(FString(TEXT("lowerarm")) + Suffix));
    const int32 W = Ref.FindBoneIndex(FName(FString(TEXT("hand")) + Suffix));
    const int32 M1 = Ref.FindBoneIndex(FName(FString(TEXT("middle_01")) + Suffix));
    if (E == INDEX_NONE || W == INDEX_NONE || M1 == INDEX_NONE) return 0.0;
    const FVector PalmLocal = BindCS[W].GetRotation().UnrotateVector((BindCS[M1].GetLocation() - BindCS[W].GetLocation()).GetSafeNormal()).GetSafeNormal();
    const FVector ForearmDir = (LiveCS[W].GetLocation() - LiveCS[E].GetLocation()).GetSafeNormal();
    const FVector PalmDir = LiveCS[W].GetRotation().RotateVector(PalmLocal).GetSafeNormal();
    return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(ForearmDir, PalmDir), -1.0, 1.0)));
}

// Extended arm-vs-body & arm-vs-vest penetration probe (checks distal upperarm + elbow + forearm + hand on BOTH sides!).
struct FFullArmTorsoProbe
{
    struct FTri { FVector A, B, C; };
    struct FArmClip
    {
        int32 UpperVerts = 0; double UpperDepth = 0.0;
        int32 LowerVerts = 0; double LowerDepth = 0.0;
        double MaxDepth() const { return FMath::Max(UpperDepth, LowerDepth); }
        int32 TotalVerts() const { return UpperVerts + LowerVerts; }
    };

    TArray<FVector3f> BodyVerts;
    TArray<uint8> BodyGroups; // 1=torso, 2=distal_upper_r, 3=lower_r, 4=distal_upper_l, 5=lower_l
    TArray<int32> TorsoIndices;
    TArray<FTri> Tris;
    TMap<FIntPoint, TArray<int32>> Grid;

    static FIntPoint Cell(const FVector& P) { return FIntPoint(FMath::FloorToInt(P.X / 4.0), FMath::FloorToInt(P.Z / 4.0)); }

    void InitializeBody(USkeletalMeshComponent* Body)
    {
        BodyGroups.Reset(); TorsoIndices.Reset();
        if (!Body || !Body->GetSkeletalMeshAsset()) return;
        const auto& Ref = Body->GetSkeletalMeshAsset()->GetRefSkeleton();
        const auto& LOD = Body->GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
        const auto* Weights = Body->GetSkinWeightBuffer(0);
        BodyGroups.Init(0, LOD.GetNumVertices());

        TArray<FTransform> BindCS;
        ComputeBindCS(Ref, BindCS);

        const int32 Pelvis = Ref.FindBoneIndex(TEXT("pelvis"));
        const int32 Clav[2] = { Ref.FindBoneIndex(TEXT("clavicle_r")), Ref.FindBoneIndex(TEXT("clavicle_l")) };
        const int32 Upper[2] = { Ref.FindBoneIndex(TEXT("upperarm_r")), Ref.FindBoneIndex(TEXT("upperarm_l")) };
        const int32 Lower[2] = { Ref.FindBoneIndex(TEXT("lowerarm_r")), Ref.FindBoneIndex(TEXT("lowerarm_l")) };
        const int32 Thigh[2] = { Ref.FindBoneIndex(TEXT("thigh_r")), Ref.FindBoneIndex(TEXT("thigh_l")) };
        const int32 Neck = Ref.FindBoneIndex(TEXT("neck_01"));
        const auto Within = [&](int32 B, int32 Root) { return Root != INDEX_NONE && (B == Root || Ref.BoneIsChildOf(B, Root)); };

        FVector ShoulderBind[2] = { FVector::ZeroVector, FVector::ZeroVector };
        FVector ElbowBind[2] = { FVector::ZeroVector, FVector::ZeroVector };
        for (int32 S = 0; S < 2; ++S)
        {
            if (Upper[S] != INDEX_NONE) ShoulderBind[S] = BindCS[Upper[S]].GetLocation();
            if (Lower[S] != INDEX_NONE) ElbowBind[S] = BindCS[Lower[S]].GetLocation();
        }

        for (const auto& Section : LOD.RenderSections)
        {
            for (uint32 V = Section.BaseVertexIndex; V < Section.BaseVertexIndex + Section.NumVertices; ++V)
            {
                int32 Bone = INDEX_NONE; uint16 Highest = 0;
                for (uint32 J = 0; J < Weights->GetMaxBoneInfluences(); ++J)
                {
                    if (const uint16 W = Weights->GetBoneWeight(V, J); W > Highest)
                    {
                        Highest = W;
                        Bone = Section.BoneMap[Weights->GetBoneIndex(V, J)];
                    }
                }
                if (Bone == INDEX_NONE) continue;
                if (Within(Bone, Lower[0])) BodyGroups[V] = 3;
                else if (Within(Bone, Lower[1])) BodyGroups[V] = 5;
                else if (Within(Bone, Upper[0]))
                {
                    // Distal 65% of upperarm (exclude deltoid/armpit seam right at shoulder socket)
                    const FVector P = FVector(LOD.StaticVertexBuffers.PositionVertexBuffer.VertexPosition(V));
                    const FVector Seg = ElbowBind[0] - ShoulderBind[0];
                    const double T = FVector::DotProduct(P - ShoulderBind[0], Seg) / FMath::Max(1.0, Seg.SizeSquared());
                    if (T >= 0.35) BodyGroups[V] = 2;
                }
                else if (Within(Bone, Upper[1]))
                {
                    const FVector P = FVector(LOD.StaticVertexBuffers.PositionVertexBuffer.VertexPosition(V));
                    const FVector Seg = ElbowBind[1] - ShoulderBind[1];
                    const double T = FVector::DotProduct(P - ShoulderBind[1], Seg) / FMath::Max(1.0, Seg.SizeSquared());
                    if (T >= 0.35) BodyGroups[V] = 4;
                }
                else if (Within(Bone, Pelvis) && !Within(Bone, Clav[0]) && !Within(Bone, Clav[1])
                    && !Within(Bone, Thigh[0]) && !Within(Bone, Thigh[1]) && !Within(Bone, Neck))
                {
                    BodyGroups[V] = 1;
                }
            }
        }

        const auto* Indices = LOD.MultiSizeIndexContainer.GetIndexBuffer();
        for (int32 I = 0; I < Indices->Num(); I += 3)
        {
            const int32 A = Indices->Get(I), B = Indices->Get(I + 1), C = Indices->Get(I + 2);
            if (BodyGroups[A] == 1 && BodyGroups[B] == 1 && BodyGroups[C] == 1)
            {
                TorsoIndices.Add(A); TorsoIndices.Add(B); TorsoIndices.Add(C);
            }
        }
    }

    void AddTri(const FVector& A, const FVector& B, const FVector& C)
    {
        const int32 Idx = Tris.Add(FTri{ A, B, C });
        const FIntPoint Lo = Cell(A.ComponentMin(B).ComponentMin(C));
        const FIntPoint Hi = Cell(A.ComponentMax(B).ComponentMax(C));
        for (int32 X = Lo.X; X <= Hi.X; ++X)
            for (int32 Z = Lo.Y; Z <= Hi.Y; ++Z)
                Grid.FindOrAdd(FIntPoint(X, Z)).Add(Idx);
    }

    void Update(USkeletalMeshComponent* Body, USkeletalMeshComponent* OptionalVest = nullptr)
    {
        FPistolReloadSkinProbe::Skin(Body, BodyVerts);
        Tris.Reset(); Grid.Reset();
        for (int32 I = 0; I < TorsoIndices.Num(); I += 3)
            AddTri(FVector(BodyVerts[TorsoIndices[I]]), FVector(BodyVerts[TorsoIndices[I + 1]]), FVector(BodyVerts[TorsoIndices[I + 2]]));

        if (OptionalVest && OptionalVest->GetSkeletalMeshAsset() && OptionalVest->IsVisible() && !OptionalVest->bHiddenInGame)
        {
            TArray<FVector3f> VestVerts;
            FPistolReloadSkinProbe::Skin(OptionalVest, VestVerts);
            const auto& VRef = OptionalVest->GetSkeletalMeshAsset()->GetRefSkeleton();
            const auto& VLOD = OptionalVest->GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
            const auto* VWeights = OptionalVest->GetSkinWeightBuffer(0);
            const auto* VIndices = VLOD.MultiSizeIndexContainer.GetIndexBuffer();
            const int32 Pelvis = VRef.FindBoneIndex(TEXT("pelvis"));
            const int32 Clav[2] = { VRef.FindBoneIndex(TEXT("clavicle_r")), VRef.FindBoneIndex(TEXT("clavicle_l")) };
            const int32 Upper[2] = { VRef.FindBoneIndex(TEXT("upperarm_r")), VRef.FindBoneIndex(TEXT("upperarm_l")) };
            const auto Within = [&](int32 B, int32 Root) { return Root != INDEX_NONE && (B == Root || VRef.BoneIsChildOf(B, Root)); };

            TArray<uint8> IsVestTorso;
            IsVestTorso.Init(0, VLOD.GetNumVertices());
            for (const auto& Sec : VLOD.RenderSections)
            {
                if (!OptionalVest->IsMaterialSectionShown(Sec.MaterialIndex, 0)) continue;
                for (uint32 V = Sec.BaseVertexIndex; V < Sec.BaseVertexIndex + Sec.NumVertices; ++V)
                {
                    int32 Bone = INDEX_NONE; uint16 Highest = 0;
                    for (uint32 J = 0; J < VWeights->GetMaxBoneInfluences(); ++J)
                    {
                        if (const uint16 W = VWeights->GetBoneWeight(V, J); W > Highest)
                        {
                            Highest = W;
                            Bone = Sec.BoneMap[VWeights->GetBoneIndex(V, J)];
                        }
                    }
                    if (Bone != INDEX_NONE && Within(Bone, Pelvis) && !Within(Bone, Upper[0]) && !Within(Bone, Upper[1]) && !Within(Bone, Clav[0]) && !Within(Bone, Clav[1]))
                        IsVestTorso[V] = 1;
                }
            }
            const FTransform Rel = OptionalVest->GetComponentTransform().GetRelativeTransform(Body->GetComponentTransform());
            for (int32 I = 0; I < VIndices->Num(); I += 3)
            {
                const int32 A = VIndices->Get(I), B = VIndices->Get(I + 1), C = VIndices->Get(I + 2);
                if (IsVestTorso[A] && IsVestTorso[B] && IsVestTorso[C])
                    AddTri(Rel.TransformPosition(FVector(VestVerts[A])), Rel.TransformPosition(FVector(VestVerts[B])), Rel.TransformPosition(FVector(VestVerts[C])));
            }
        }
    }

    double DepthAt(const FVector& P) const
    {
        const auto* Candidates = Grid.Find(Cell(P));
        if (!Candidates) return 0.0;
        double Front = -DBL_MAX, Back = DBL_MAX;
        for (int32 I : *Candidates)
        {
            const auto& T = Tris[I];
            const FVector AB = T.B - T.A, AC = T.C - T.A, AP = P - T.A;
            const double D = AB.X * AC.Z - AB.Z * AC.X;
            if (FMath::Abs(D) < 1e-8) continue;
            const double U = (AP.X * AC.Z - AP.Z * AC.X) / D;
            const double V = (AB.X * AP.Z - AB.Z * AP.X) / D;
            if (U < 0.0 || V < 0.0 || U + V > 1.0) continue;
            const double Y = T.A.Y + U * AB.Y + V * AC.Y;
            Front = FMath::Max(Front, Y);
            Back = FMath::Min(Back, Y);
        }
        return Front > Back ? FMath::Max(0.0, FMath::Min(Front - P.Y, P.Y - Back)) : 0.0;
    }

    FArmClip MeasureArm(int32 Side) const
    {
        FArmClip R;
        const uint8 UpGrp = Side == 0 ? 2 : 4;
        const uint8 LoGrp = Side == 0 ? 3 : 5;
        for (int32 V = 0; V < BodyVerts.Num(); ++V)
        {
            const uint8 G = BodyGroups[V];
            if (G != UpGrp && G != LoGrp) continue;
            const double D = DepthAt(FVector(BodyVerts[V]));
            if (D <= 0.2) continue;
            if (G == UpGrp) { ++R.UpperVerts; R.UpperDepth = FMath::Max(R.UpperDepth, D); }
            else { ++R.LowerVerts; R.LowerDepth = FMath::Max(R.LowerDepth, D); }
        }
        return R;
    }
};

struct FPartReport
{
    FString MeshName;
    FString MeshPath;
    bool bVisible = false;
    bool bHiddenInGame = false;
    bool bOwnerNoSee = false;
    bool bOnlyOwnerSee = false;
    int32 ForcedLOD = 0;
    int32 NumLODs = 0;
    int32 ShownSectionsLOD0 = 0;
    int32 TotalSectionsLOD0 = 0;
    bool bHasLeader = false;
    int32 SkinnedVerts = 0;
    int32 NaNVerts = 0;
    double MinDistToHandR = 9999.0;
    double MinDistToHandL = 9999.0;
    FVector BBoxMin = FVector::ZeroVector;
    FVector BBoxMax = FVector::ZeroVector;
};

static TArray<FPartReport> InspectModularChildren(USkeletalMeshComponent* Source)
{
    TArray<FPartReport> Out;
    if (!Source) return Out;
    const FVector HandR = Source->DoesSocketExist(TEXT("hand_r")) ? Source->GetSocketLocation(TEXT("hand_r")) : Source->GetComponentLocation();
    const FVector HandL = Source->DoesSocketExist(TEXT("hand_l")) ? Source->GetSocketLocation(TEXT("hand_l")) : Source->GetComponentLocation();

    TArray<USceneComponent*> Children;
    Source->GetChildrenComponents(false, Children);
    for (USceneComponent* Child : Children)
    {
        auto* Skel = Cast<USkeletalMeshComponent>(Child);
        if (!Skel || !Skel->ComponentHasTag(TEXT("ModularOutfit"))) continue;
        FPartReport R;
        auto* Asset = Skel->GetSkeletalMeshAsset();
        R.MeshName = Asset ? Asset->GetName() : TEXT("NULL");
        R.MeshPath = Asset ? Asset->GetPathName() : TEXT("NULL");
        R.bVisible = Skel->IsVisible();
        R.bHiddenInGame = Skel->bHiddenInGame;
        R.bOwnerNoSee = Skel->bOwnerNoSee;
        R.bOnlyOwnerSee = Skel->bOnlyOwnerSee;
        R.ForcedLOD = Skel->GetForcedLOD();
        R.NumLODs = Asset ? Asset->GetLODNum() : 0;
        R.bHasLeader = Skel->LeaderPoseComponent.IsValid();

        if (Asset && Asset->GetResourceForRendering() && !Asset->GetResourceForRendering()->LODRenderData.IsEmpty())
        {
            const auto& LOD0 = Asset->GetResourceForRendering()->LODRenderData[0];
            R.TotalSectionsLOD0 = LOD0.RenderSections.Num();
            for (const auto& Sec : LOD0.RenderSections)
                if (Skel->IsMaterialSectionShown(Sec.MaterialIndex, 0)) ++R.ShownSectionsLOD0;

            TArray<FVector3f> Skinned;
            FPistolReloadSkinProbe::Skin(Skel, Skinned);
            R.SkinnedVerts = Skinned.Num();
            FBox WorldBox(ForceInit);
            const FTransform WXf = Skel->GetComponentTransform();
            for (int32 V = 0; V < Skinned.Num(); V += 4)
            {
                const FVector3f& P = Skinned[V];
                if (!FMath::IsFinite(P.X) || !FMath::IsFinite(P.Y) || !FMath::IsFinite(P.Z)) { ++R.NaNVerts; continue; }
                const FVector WP = WXf.TransformPosition(FVector(P));
                WorldBox += WP;
                R.MinDistToHandR = FMath::Min(R.MinDistToHandR, FVector::Distance(WP, HandR));
                R.MinDistToHandL = FMath::Min(R.MinDistToHandL, FVector::Distance(WP, HandL));
            }
            if (WorldBox.IsValid) { R.BBoxMin = WorldBox.Min; R.BBoxMax = WorldBox.Max; }
        }
        Out.Add(MoveTemp(R));
    }
    return Out;
}

static void RefreshMeshesOnly(AFPSGAMECharacter* Pawn, USkeletalMeshComponent* BodyMesh)
{
    if (Pawn && Pawn->AKMViewmodel && Pawn->AKMViewmodel->GetSkeletalMeshAsset())
    {
        Pawn->AKMViewmodel->TickAnimation(0.f, false);
        Pawn->AKMViewmodel->RefreshBoneTransforms();
        Pawn->AKMViewmodel->UpdateChildTransforms();
    }
    if (BodyMesh && BodyMesh->GetSkeletalMeshAsset())
    {
        BodyMesh->TickAnimation(0.f, false);
        BodyMesh->RefreshBoneTransforms();
        BodyMesh->UpdateChildTransforms();
    }
}
} // namespace ThirdPersonIdleAndGlovesAuditHelper

int32 UShotgunAttachmentAuditCommandlet::RunThirdPersonIdleAndGlovesAudit(const FString& Params)
{
    using namespace ThirdPersonIdleAndGlovesAuditHelper;

    const FString Original = FCommandLine::Get();
    const FString Slot = TEXT("TPIdleGloves_") + FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FCommandLine::Set(*(Original + TEXT(" -ThirdPersonIdleAndGloves -ColdSteelProfile=") + Slot));

    FString OutDir = FPaths::ProjectDir() / TEXT("Work/ThirdPersonAndGlovesFix_20261214/AuditRun");
    FParse::Value(*Params, TEXT("OutDir="), OutDir);
    FString ModeParam = TEXT("all");
    FParse::Value(*Params, TEXT("Mode="), ModeParam); // all | gloves | idle
    FString BodyParam = TEXT("both");
    FParse::Value(*Params, TEXT("Body="), BodyParam); // jason | kaitlin | both
    const bool bRenderShots = FParse::Param(*Params, TEXT("RenderShots"));
    const bool bPistolHands=FParse::Param(*Params,TEXT("PistolHands"));
    const bool bViperHands = bPistolHands || FParse::Param(*Params, TEXT("ViperHands"));
    if(bPistolHands)
    {
        for(bool Left:{false,true})for(bool Empty:{false,true})
        {
            FFPSBodyState S;
            S.Weapon=TEXT("ue_g18");
            S.Family=Left?TEXT("Unarmed"):TEXT("Pistol");
            S.bOffhandPistol=Left;
            S.Action=Left?EFPSBodyAction::None:(Empty?EFPSBodyAction::ReloadEmpty:EFPSBodyAction::Reload);
            FFPSBodyHandState& H=Left?S.LeftHand:S.RightHand;
            H.bReloading=true;H.ReloadStart=Empty?0:4;
            for(const TCHAR* Option:{TEXT(""),TEXT("ext_mag"),TEXT("g18_drum_50")})
            {
                H.ReloadSourceLength=G18WeaponAssets::SourceLength(Empty,Option);
                const auto T=FPSBodyPistolMagazineTiming::X13(Empty,H.ReloadSourceLength);
                const auto Native=G18WeaponAssets::Contacts(Empty,H.ReloadSourceLength);
                S.ActionProgress=H.Progress=T.SeatTime/H.ReloadSourceLength;
                const auto Pose=FPSBodySinglePistolSource::Reload(S);
                if(T.ReleaseTime!=Native.Out || T.SeatTime!=Native.Stages.Insert ||
                   !(T.WithdrawTime<T.ReleaseTime && T.ReleaseTime<T.AppearTime && T.AppearTime<T.SeatTime) ||
                   !Pose.Active || Pose.Phase!=TEXT("Reload.End"))return 11;
            }
            S.Weapon=TEXT("ue_pit_viper2011");
            H.ReloadSourceLength=Empty?178.f/60.f:142.f/60.f;
            S.ActionProgress=H.Progress=(Empty?88.f:94.f)/60.f/H.ReloadSourceLength;
            if(FPSBodySinglePistolSource::Reload(S).Phase!=TEXT("Reload.End"))return 12;
            for(const TCHAR* Option:{TEXT(""),TEXT("ext_mag")})
                for(bool Independent:{false,true})
                {
                    const auto Drop=WeaponMagazineDrop::ResolveProfile(TEXT("ue_pit_viper2011"),Option,
                        Empty,false,false,false,false,false,H.ReloadSourceLength,Independent,Left?1:0);
                    if(Drop.bSupported!=Independent)return 13;
                }
            S.Weapon=TEXT("ue_desert_eagle");
            if(FPSBodyPistolMotion::IsRightSingle(S)==Left)return 14;
        }
        UE_LOG(LogTemp,Display,TEXT("PISTOL_TIMING G18=12 VIPER_SEAT=4 VIPER_DROP=16 DE50_RIGHT=4"));
    }
    const int32 ImageRes = 640;

    IFileManager::Get().MakeDirectory(*OutDir, true);
    auto* GI = NewObject<UGameInstance>(GEngine); GI->AddToRoot();
    GI->InitializeStandalone(TEXT("ThirdPersonIdleAndGlovesAuditWorld"));
    auto* World = GI->GetWorld();
    auto* Model = GI->GetSubsystem<UColdSteelStatusModel>();
    if (!World || !Model || !Model->IsAudit()) return 2;

    if (bRenderShots)
    {
        auto* Key = World->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-32.f, -35.f, 0.f));
        if (Key && Key->GetLightComponent())
        {
            Key->GetLightComponent()->SetIntensity(7.5f);
            Key->GetLightComponent()->SetLightColor(FLinearColor(1.0f, 0.98f, 0.95f));
            Key->GetLightComponent()->SetCastShadows(false);
        }
        auto* Fill = World->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(15.f, 140.f, 0.f));
        if (Fill && Fill->GetLightComponent())
        {
            Fill->GetLightComponent()->SetIntensity(5.0f);
            Fill->GetLightComponent()->SetLightColor(FLinearColor(0.88f, 0.94f, 1.0f));
            Fill->GetLightComponent()->SetCastShadows(false);
        }
        auto* Sky = World->SpawnActor<ASkyLight>(FVector(0, 0, 800), FRotator::ZeroRotator);
        if (Sky && Sky->GetLightComponent())
        {
            Sky->GetLightComponent()->SourceType = ESkyLightSourceType::SLS_SpecifiedCubemap;
            Sky->GetLightComponent()->SetIntensity(3.0f);
            Sky->GetLightComponent()->SetLightColor(FLinearColor(0.85f, 0.90f, 0.98f));
            Sky->GetLightComponent()->RecaptureSky();
        }
    }

    USceneCaptureComponent2D* Capture = nullptr;
    UTextureRenderTarget2D* RT = nullptr;

    auto Seed = Model->Snapshot();
    Seed.Items.Reset(); Seed.ActiveWeaponSlot = 6; Seed.ActiveProductionTool.Reset(); Seed.DungeonRun = {};
    Seed.AmmoPouch.Add(TEXT("ammo_556"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_762"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_12g"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_127"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_338"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_45acp"), 200);
    Seed.AmmoPouch.Add(TEXT("ammo_9mm"), 200);
    Model->Current = Seed;

    auto* PC = World->SpawnActor<APlayerController>(); PC->SetAsLocalPlayerController();
    PC->SetPlayerState(World->SpawnActor<AColdSteelPlayerState>());
    auto* Pawn = World->SpawnActor<AFPSGAMECharacter>(FVector(0, 0, 500), FRotator::ZeroRotator); PC->Possess(Pawn);
    Pawn->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Pawn->DispatchBeginPlay();
    Model->CurrentPawn = Pawn;
    auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
    auto* Outfit = Pawn->FindComponentByClass<UFPSModularOutfitComponent>();
    if (!Body || !Body->BodyAnimation || !Body->GetBodyMesh() || !Outfit) return 2;
    Pawn->SetActorTickEnabled(false);
    Body->SetComponentTickEnabled(false);
    Outfit->SetComponentTickEnabled(false);

    if (bRenderShots)
    {
        // Attach Capture directly to Pawn so GetViewOwner() == Pawn (tests REAL bOnlyOwnerSee / bOwnerNoSee visibility!)
        Capture = NewObject<USceneCaptureComponent2D>(Pawn, NAME_None, RF_Transient);
        Pawn->AddInstanceComponent(Capture);
        Capture->SetUsingAbsoluteLocation(true);
        Capture->SetUsingAbsoluteRotation(true);
        Capture->SetupAttachment(Pawn->GetRootComponent());
        RT = NewObject<UTextureRenderTarget2D>(Pawn);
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
        Capture->PostProcessSettings.AutoExposureBias = 2.4f;
        Capture->RegisterComponent();
    }

    if (Body->AppearanceLoad.IsValid()) Body->AppearanceLoad->WaitUntilComplete(30.f);
    FlushAsyncLoading();
    Body->bInitialAppearancePending = false;
    Body->ApplyWorldBodyVisibility();

    auto* Tuning = GI->GetSubsystem<UDevelopmentTuningSubsystem>();

    auto MakeEquipItem = [&](const TCHAR* Def, int32 Cell) -> FColdSteelItem
    {
        auto It = Model->CreateItem(Def);
        It.Place = 1; It.Cell = Cell;
        return It;
    };

    auto MakeGunItem = [&](const TCHAR* WeaponDef, const TCHAR* BodyPart = TEXT("")) -> FColdSteelItem
    {
        auto It = Model->CreateItem(WeaponDef);
        It.Place = 1; It.Cell = 6; It.Magazine = 30;
        if (FCString::Strlen(BodyPart) > 0)
        {
            TSharedPtr<FJsonObject> Data;
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(It.Data), Data);
            if (!Data) Data = MakeShared<FJsonObject>();
            auto Parts = MakeShared<FJsonObject>();
            Parts->SetStringField(TEXT("body"), BodyPart);
            if (FString(BodyPart) == M4EnergyAccelerator::Id)
            {
                Parts->SetStringField(TEXT("stock"), M4EnergyAccelerator::StockId);
                Parts->SetStringField(TEXT("magazine"), M4EnergyAccelerator::MagazineId);
            }
            Data->SetObjectField(TEXT("gunsmith_parts"), Parts);
            Data->SetNumberField(TEXT("gunsmith_version"), 1);
            It.Data.Reset();
            FJsonSerializer::Serialize(Data.ToSharedRef(), TJsonWriterFactory<>::Create(&It.Data));
        }
        return It;
    };

    TArray<FName> Bodies;
    if (BodyParam.Equals(TEXT("both"), ESearchCase::IgnoreCase)) { Bodies.Add(TEXT("jason")); Bodies.Add(TEXT("kaitlin")); }
    else Bodies.Add(FName(*BodyParam.ToLower()));

    const auto SettleModularOutfit = [&](AFPSGAMECharacter* InPawn, UFPSModularOutfitComponent* InOutfit, UFPSPlayerBodyComponent* InBody, UWorld* /*InWorld*/)
    {
        if (!InPawn || !InOutfit || !InBody) return;
        InOutfit->RefreshInventory();
        InOutfit->RefreshSources(true);
        for (int32 Iter = 0; Iter < 6; ++Iter)
        {
            FlushAsyncLoading();
            FAssetCompilingManager::Get().FinishAllCompilation();
            InOutfit->TickComponent(0.15f, LEVELTICK_All, nullptr);
            InBody->CaptureEquipment();
            InBody->UpdateOwnerVisibility();
            RefreshMeshesOnly(InPawn, InBody->GetBodyMesh());
        }
    };

    const auto TickPose = [](USkeletalMeshComponent* Mesh, float Delta = 0.f)
    {
        ++GFrameCounter;
        Mesh->TickAnimation(Delta, false);
        Mesh->RefreshBoneTransforms();
        Mesh->UpdateChildTransforms();
    };

    TArray<TSharedPtr<FJsonValue>> GloveRows;
    TArray<TSharedPtr<FJsonValue>> GloveAnomalies;
    TArray<TSharedPtr<FJsonValue>> IdleRows;

    // =========================================================================
    // PART A: LIVE GLOVE VISIBILITY & SKINNING AUDIT (ALL 13 GLOVES x FIREARMS)
    // =========================================================================
    if (ModeParam.Equals(TEXT("all"), ESearchCase::IgnoreCase) || ModeParam.Equals(TEXT("gloves"), ESearchCase::IgnoreCase))
    {
        struct FGloveSet { const TCHAR* Gloves; const TCHAR* Shirt; const TCHAR* Label; };
        const FGloveSet GloveSets[] = {
            {TEXT("ue_heavy_tactical_gloves"), TEXT("ue_heavy_tactical_vest"), TEXT("HeavyTactical_Full")},
            {TEXT("ue_heavy_tactical_gloves"), TEXT(""), TEXT("HeavyTactical_GlovesOnly")},
            {TEXT("ue_modern_tactical_gloves"), TEXT("ue_modern_kevlar_vest"), TEXT("ModernTactical")},
            {TEXT("ue_hardknuckle_gloves"), TEXT("ue_st6_sleeves"), TEXT("ST6_Hardknuckle")},
            {TEXT("ue_bandit_gloves"), TEXT("ue_bandit_tunic"), TEXT("Bandit")},
            {TEXT("ue_knight_plate_gauntlets"), TEXT("ue_knight_plate_cuirass"), TEXT("KnightPlate")},
            {TEXT("ue_arcane_templar_gauntlets"), TEXT("ue_arcane_templar_cuirass"), TEXT("ArcaneTemplar")},
            {TEXT("ue_steel_gauntlets"), TEXT("ue_chainmail_shirt"), TEXT("SteelChainmail")},
            {TEXT("ue_archmage_gloves"), TEXT("ue_archmage_robe"), TEXT("Archmage")},
            {TEXT("ue_observatory_scholar_gloves"), TEXT("ue_observatory_scholar_robe"), TEXT("ObsScholar")},
            {TEXT("ue_blue_mage_gloves"), TEXT("ue_blue_mage_robe"), TEXT("BlueMage")},
            {TEXT("ue_field_gloves"), TEXT("ue_field_sweater"), TEXT("FieldFingerless")},
            {TEXT("ue_field_gloves_black"), TEXT("ue_field_sweater_charcoal"), TEXT("FieldBlack")},
            {TEXT("ue_original_gloves"), TEXT("ue_work_jacket"), TEXT("OriginalGloves")},
            {TEXT(""), TEXT("ue_heavy_tactical_vest"), TEXT("HeavyVest_NoGloves")},
        };
        struct FGunTest { const TCHAR* Def; const TCHAR* BodyPart; const TCHAR* Tag; };
        const FGunTest Guns[] = {
            {TEXT("ue_m4a1"), M4EnergyAccelerator::Id, TEXT("M4_EnergyAccel")},
            {TEXT("ue_m4a1"), TEXT(""), TEXT("M4_Factory")},
            {TEXT("ue_m4a1"), M4FrostArcane::Id, TEXT("M4_FrostArcane")},
            {TEXT("ue_hk416"), TEXT(""), TEXT("HK416")},
            {TEXT("ue_akm"), TEXT(""), TEXT("AKM")},
            {TEXT("ue_a762"), TEXT(""), TEXT("A762")},
            {TEXT("ue_qbz191"), TEXT(""), TEXT("QBZ191")},
            {TEXT("ue_ash12"), TEXT(""), TEXT("ASH12")},
            {TEXT("ue_m16a2"), TEXT(""), TEXT("M16A2")},
            {TEXT("ue_svd"), TEXT(""), TEXT("SVD")},
            {TEXT("ue_svch"), TEXT(""), TEXT("SVCH")},
            {TEXT("ue_m24"), TEXT(""), TEXT("M24")},
            {TEXT("ue_super90"), TEXT(""), TEXT("Super90")},
            {TEXT("ue_m870"), TEXT(""), TEXT("M870")},
            {TEXT("ue_saiga12k"), TEXT(""), TEXT("Saiga12K")},
            {TEXT("ue_pkm_lowpoly"), TEXT(""), TEXT("PKM")},
            {TEXT("ue_m249"), TEXT(""), TEXT("M249")},
            {TEXT("ue_lmg201"), TEXT(""), TEXT("LMG201")},
            {TEXT("ue_m1911"), TEXT(""), TEXT("M1911")},
            {TEXT("ue_g18"), TEXT(""), TEXT("G18")},
            {TEXT("ue_pit_viper2011"), TEXT(""), TEXT("PitViper")},
            {TEXT("ue_dan_wesson715"), TEXT(""), TEXT("DW715")},
            {TEXT("ue_rsh12"), TEXT(""), TEXT("RSH12")},
            {TEXT("ue_desert_eagle"), TEXT(""), TEXT("DE50")},
        };

        for (FName BodyId : Bodies)
        {
            if (const auto* Cfg = Body->BodyConfigurations.Find(BodyId))
            {
                Body->Configuration = *Cfg;
                Body->InitializeBody(false);
                Body->bInitialAppearancePending = false;
                Body->ApplyWorldBodyVisibility();
                Outfit->SetBodyType(BodyId);
            }

            // Test ALL 15 glove/outfit configs on key guns, PLUS HeavyTactical_Full & HeavyTactical_GlovesOnly on ALL 23 guns!
            for (int32 GI_Idx = 0; GI_Idx < UE_ARRAY_COUNT(GloveSets); ++GI_Idx)
            {
                const auto& GS = GloveSets[GI_Idx];
                if (bViperHands && GI_Idx > 1) continue;
                const bool bAllGuns = (GI_Idx <= 1) || (GI_Idx == 3) || (GI_Idx == 11);
                for (int32 WIdx = 0; WIdx < UE_ARRAY_COUNT(Guns); ++WIdx)
                {
                    if (!bAllGuns && WIdx > 5 && WIdx != 11 && WIdx != 12 && WIdx != 15 && WIdx != 17 && WIdx != 18) continue;
                    const auto& GDef = Guns[WIdx];
                    if (bPistolHands)
                    {
                        if(!PistolFamilyR3::SupportsPair(FName(GDef.Def)))continue;
                        UE_LOG(LogTemp,Display,TEXT("PISTOL_VIEW %s %s %s"),*BodyId.ToString(),GS.Label,GDef.Tag);
                    }
                    else if ((bViperHands && FCString::Strcmp(GDef.Def,TEXT("ue_pit_viper2011"))!=0) ||
                             FCString::Strcmp(GDef.Def,TEXT("ue_desert_eagle"))==0)continue;
                    const auto DescribeView=[&](const TCHAR* Phase)
                    {
                        if(!bViperHands)return;
                        TInlineComponentArray<USkeletalMeshComponent*> Components(Pawn);
                        for(auto* Component:Components)
                        {
                            auto* Asset=Component->GetSkeletalMeshAsset();
                            if(!Asset || (!Component->ComponentHasTag(TEXT("ModularOutfit")) &&
                                Component!=Body->GetBodyMesh() && Component!=Pawn->AKMViewmodel.Get() &&
                                Component!=Body->GetFirstPersonLowerBodyMesh()))continue;
                            FString Slots;
                            if(const auto* Data=Asset->GetResourceForRendering())
                                for(int32 L=0;L<Data->LODRenderData.Num();++L)
                                {
                                    Slots+=TEXT("|");
                                    for(const auto& Section:Data->LODRenderData[L].RenderSections)
                                        if(Component->IsMaterialSectionShown(Section.MaterialIndex,L))
                                            Slots+=FString::FromInt(Section.MaterialIndex)+TEXT(",");
                                }
                            UE_LOG(LogTemp,Display,TEXT("VIP_HANDS %s %s %s on %s visible=%d hidden=%d ownerNoSee=%d onlyOwner=%d LOD=%d sections=%s"),
                                GS.Label,Phase,*Asset->GetName(),*GetNameSafe(Component->GetAttachParent()),
                                Component->IsVisible(),Component->bHiddenInGame,Component->bOwnerNoSee,
                                Component->bOnlyOwnerSee,Component->GetForcedLOD(),*Slots);
                        }
                    };

                    // Step 1: Test 1P mode (ThirdPersonView = false)
                    if (Tuning) Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, false, PC);
                    Model->Current = Seed;
                    Model->Current.Items.Reset();
                    Model->Current.Items.Add(MakeGunItem(GDef.Def, GDef.BodyPart));
                    if (FCString::Strlen(GS.Gloves) > 0) Model->Current.Items.Add(MakeEquipItem(GS.Gloves, 3));
                    if (FCString::Strlen(GS.Shirt) > 0) Model->Current.Items.Add(MakeEquipItem(GS.Shirt, 7));
                    Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_pants"), 15));
                    Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_boots"), 13));
                    Model->Current.Items.Add(MakeEquipItem(TEXT("ue_tactical_magazine_belt"), 10));
                    Model->OnChanged.Broadcast();
                    Pawn->ApplyColdSteelProfile(Model);
                    Pawn->WeaponState = EAKMWeaponState::Idle;
                    Pawn->ActiveActionAnimation = nullptr;
                    Pawn->bInventoryWeaponReady = true;
                    Pawn->bIsAiming = false; Pawn->WeaponADSFactor = 0.f;
                    Pawn->UpdateViewmodel(0.016f);
                    SettleModularOutfit(Pawn, Outfit, Body, World);

                    auto Parts1P = InspectModularChildren(Pawn->AKMViewmodel.Get());
                    DescribeView(TEXT("1P"));

                    // Step 2: Test 3P mode (ThirdPersonView = true)
                    if (Tuning) Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, true, PC);
                    if(bViperHands)
                    {
                        Body->RefreshViewMode();
                        DescribeView(TEXT("Enter3P"));
                    }
                    SettleModularOutfit(Pawn, Outfit, Body, World);
                    auto Parts3P = InspectModularChildren(Body->GetBodyMesh());
                    DescribeView(TEXT("3P"));
                    if(bViperHands && Tuning)
                    {
                        Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView,false,PC);
                        Body->RefreshViewMode();
                        DescribeView(TEXT("BackTo1P"));
                        Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView,true,PC);
                        Body->RefreshViewMode();
                        DescribeView(TEXT("BackTo3P"));
                    }

                    // Check anomalies in BOTH 1P and 3P!
                    const bool bExpectGlove = (FCString::Strlen(GS.Gloves) > 0);
                    const bool bFingerless = FString(GS.Gloves) == TEXT("ue_field_gloves");

                    auto EvaluateParts = [&](const TArray<FPartReport>& Parts, const TCHAR* ViewLabel, bool bIs3P) -> FString
                    {
                        if (Parts.IsEmpty()) return FString::Printf(TEXT("%s:NO_MODULAR_PARTS"), ViewLabel);
                        bool bFoundGlovePart = false;
                        for (int32 PartIdx = 0; PartIdx < Parts.Num(); ++PartIdx)
                        {
                            const auto& P = Parts[PartIdx];
                            const bool bIsGlove = (PartIdx > 0) && (P.MeshName.Contains(TEXT("Glove")) || P.MeshName.Contains(TEXT("Gauntlet"))
                                || P.MeshName.Contains(TEXT("glove")) || P.MeshName.Contains(TEXT("BlackLeatherDetail")) || P.MeshName.Contains(TEXT("Tactical_Detail")));
                            if (bIsGlove)
                            {
                                bFoundGlovePart = true;
                                if (!P.bVisible || P.bHiddenInGame)
                                    return FString::Printf(TEXT("%s:GLOVE_HIDDEN(%s vis=%d hid=%d)"), ViewLabel, *P.MeshName, P.bVisible, P.bHiddenInGame);
                                if (bIs3P && P.bOwnerNoSee)
                                    return FString::Printf(TEXT("%s:GLOVE_OWNER_NO_SEE_IN_3P(%s)"), ViewLabel, *P.MeshName);
                                if (!bIs3P && P.bOwnerNoSee)
                                    return FString::Printf(TEXT("%s:GLOVE_OWNER_NO_SEE_IN_1P(%s)"), ViewLabel, *P.MeshName);
                                if (P.ShownSectionsLOD0 <= 0)
                                    return FString::Printf(TEXT("%s:GLOVE_0_SECTIONS(%s)"), ViewLabel, *P.MeshName);
                                if (P.SkinnedVerts <= 0 || P.NaNVerts > 0)
                                    return FString::Printf(TEXT("%s:GLOVE_BAD_VERTS(%s v=%d nan=%d)"), ViewLabel, *P.MeshName, P.SkinnedVerts, P.NaNVerts);
                                if (P.MinDistToHandR > 25.0 && P.MinDistToHandL > 25.0)
                                    return FString::Printf(TEXT("%s:GLOVE_FAR_FROM_HANDS(%s dR=%.1f dL=%.1f)"), ViewLabel, *P.MeshName, P.MinDistToHandR, P.MinDistToHandL);
                            }
                        }
                        if (bExpectGlove && !(bFingerless && !bIs3P) && !bFoundGlovePart)
                            return FString::Printf(TEXT("%s:GLOVE_PART_MISSING(parts=%d base=%s)"), ViewLabel, Parts.Num(), *Parts[0].MeshName);
                        // Also check Base part when wearing fingerless in 1P or no gloves
                        const auto& Base = Parts[0];
                        if (!Base.bVisible || Base.bHiddenInGame || Base.SkinnedVerts <= 0)
                            return FString::Printf(TEXT("%s:BASE_HIDDEN(%s)"), ViewLabel, *Base.MeshName);
                        return FString();
                    };

                    const FString Err1P = EvaluateParts(Parts1P, TEXT("1P"), false);
                    const FString Err3P = EvaluateParts(Parts3P, TEXT("3P"), true);

                    auto Row = MakeShared<FJsonObject>();
                    Row->SetStringField(TEXT("body"), BodyId.ToString());
                    Row->SetStringField(TEXT("outfit"), GS.Label);
                    Row->SetStringField(TEXT("gloves"), GS.Gloves);
                    Row->SetStringField(TEXT("shirt"), GS.Shirt);
                    Row->SetStringField(TEXT("weapon"), GDef.Tag);
                    Row->SetNumberField(TEXT("parts_1p"), Parts1P.Num());
                    Row->SetNumberField(TEXT("parts_3p"), Parts3P.Num());
                    Row->SetStringField(TEXT("err_1p"), Err1P);
                    Row->SetStringField(TEXT("err_3p"), Err3P);
                    if (!Parts1P.IsEmpty())
                    {
                        FString List1P;
                        for (const auto& P : Parts1P)
                            List1P += FString::Printf(TEXT("%s[vis=%d,hid=%d,ons=%d,oos=%d,lod=%d,sec=%d/%d,dR=%.1f,dL=%.1f]; "),
                                *P.MeshName, P.bVisible, P.bHiddenInGame, P.bOwnerNoSee, P.bOnlyOwnerSee, P.ForcedLOD,
                                P.ShownSectionsLOD0, P.TotalSectionsLOD0, P.MinDistToHandR, P.MinDistToHandL);
                        Row->SetStringField(TEXT("detail_1p"), List1P);
                    }
                    if (!Parts3P.IsEmpty())
                    {
                        FString List3P;
                        for (const auto& P : Parts3P)
                            List3P += FString::Printf(TEXT("%s[vis=%d,hid=%d,ons=%d,oos=%d,lod=%d,sec=%d/%d,dR=%.1f,dL=%.1f]; "),
                                *P.MeshName, P.bVisible, P.bHiddenInGame, P.bOwnerNoSee, P.bOnlyOwnerSee, P.ForcedLOD,
                                P.ShownSectionsLOD0, P.TotalSectionsLOD0, P.MinDistToHandR, P.MinDistToHandL);
                        Row->SetStringField(TEXT("detail_3p"), List3P);
                    }
                    GloveRows.Add(MakeShared<FJsonValueObject>(Row));
                    if (!Err1P.IsEmpty() || !Err3P.IsEmpty())
                    {
                        GloveAnomalies.Add(MakeShared<FJsonValueObject>(Row));
                        UE_LOG(LogTemp, Warning, TEXT("GLOVE_ANOMALY [%s|%s|%s] 1P=%s | 3P=%s"), *BodyId.ToString(), GS.Label, GDef.Tag, *Err1P, *Err3P);
                    }

                    // Render D3D12 shots for ALL 15 glove/outfit configs on M4_EnergyAccel + HeavyTactical_Full on key guns (1P + 3P + GloveOnly pixel check!)
                    const bool bShotGlove = (BodyId == TEXT("jason")) && (WIdx == 0 || (GI_Idx == 0 && (WIdx == 1 || WIdx == 3 || WIdx == 4 || WIdx == 11 || WIdx == 12 || WIdx == 15 || WIdx == 16 || WIdx == 17 || WIdx == 18 || WIdx == 21)) || !Err1P.IsEmpty() || !Err3P.IsEmpty());
                    if (bRenderShots && Capture && RT && bShotGlove)
                    {
                        auto IsGloveComp = [](USkeletalMeshComponent* Sk) -> bool
                        {
                            if (!Sk || !Sk->GetSkeletalMeshAsset() || !Sk->ComponentHasTag(TEXT("ModularOutfit"))) return false;
                            const FString N = Sk->GetSkeletalMeshAsset()->GetName();
                            return N.Contains(TEXT("Glove")) || N.Contains(TEXT("Gauntlet")) || N.Contains(TEXT("glove"))
                                || N.Contains(TEXT("BlackLeatherDetail")) || N.Contains(TEXT("Tactical_Detail"));
                        };

                        // 1P camera capture of AKMViewmodel + its ModularOutfit children
                        if (Tuning) Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, false, PC);
                        SettleModularOutfit(Pawn, Outfit, Body, World);
                        if (auto* ArmCorr = Pawn->FindComponentByClass<UFPSArmJointCorrectiveComponent>())
                        {
                            ArmCorr->TickComponent(0.30f, LEVELTICK_All, nullptr);
                            ArmCorr->TickComponent(0.016f, LEVELTICK_All, nullptr);
                        }
                        if (auto* VM = Pawn->AKMViewmodel.Get(); VM && Pawn->FirstPersonCamera)
                        {
                            VM->TickAnimation(0.016f, false);
                            VM->RefreshBoneTransforms();
                            VM->UpdateChildTransforms();
                            TArray<UPrimitiveComponent*> Show1P;
                            TArray<bool> SavedOnlyOwner;
                            auto Add1PPrim = [&](UPrimitiveComponent* Prim)
                            {
                                if (!Prim || !Prim->IsVisible() || Prim->bHiddenInGame || Prim->bOwnerNoSee) return;
                                Show1P.Add(Prim);
                                SavedOnlyOwner.Add(Prim->bOnlyOwnerSee);
                                if (Prim->bOnlyOwnerSee) Prim->SetOnlyOwnerSee(false);
                            };
                            Add1PPrim(VM);
                            USkeletalMeshComponent* Glove1P = nullptr;
                            TArray<USceneComponent*> Kids; VM->GetChildrenComponents(true, Kids);
                            for (auto* K : Kids)
                            {
                                Add1PPrim(Cast<UPrimitiveComponent>(K));
                                if (auto* Sk = Cast<USkeletalMeshComponent>(K); IsGloveComp(Sk))
                                    Glove1P = Sk;
                            }
                            if (Glove1P && Glove1P->GetSkeletalMeshAsset())
                            {
                                const int32 Morphs = Glove1P->GetSkeletalMeshAsset()->GetMorphTargets().Num();
                                int32 NoMorphMat = 0, NoSkelMat = 0;
                                for (int32 M = 0; M < Glove1P->GetNumMaterials(); ++M)
                                {
                                    if (auto* MI = Glove1P->GetMaterial(M))
                                        if (const UMaterial* BaseM = MI->GetMaterial())
                                        {
                                            if (!BaseM->GetUsageByFlag(MATUSAGE_MorphTargets)) ++NoMorphMat;
                                            if (!BaseM->GetUsageByFlag(MATUSAGE_SkeletalMesh)) ++NoSkelMat;
                                        }
                                }
                                if (Morphs > 0 && NoMorphMat > 0)
                                {
                                    UE_LOG(LogTemp, Warning, TEXT("GLOVE_MORPH_USAGE_MISMATCH [%s|%s] mesh=%s morphs=%d mats_no_morph_usage=%d no_skel=%d"),
                                        GS.Label, GDef.Tag, *Glove1P->GetSkeletalMeshAsset()->GetName(), Morphs, NoMorphMat, NoSkelMat);
                                }
                                else if (WIdx == 0)
                                {
                                    UE_LOG(LogTemp, Display, TEXT("GLOVE_MORPH_INFO [%s|%s] mesh=%s morphs=%d mats_no_morph=%d no_skel=%d"),
                                        GS.Label, GDef.Tag, *Glove1P->GetSkeletalMeshAsset()->GetName(), Morphs, NoMorphMat, NoSkelMat);
                                }
                            }
                            Capture->ClearShowOnlyComponents();
                            for (auto* P : Show1P) Capture->ShowOnlyComponent(P);
                            const FVector CamLoc = Pawn->FirstPersonCamera->GetComponentLocation();
                            const FVector LookAt = CamLoc + Pawn->FirstPersonCamera->GetForwardVector() * 100.f;
                            int32 NonBg1P = 0, GloveOnly1P = -1;
                            SaveCapturePNGWithMetrics(Capture, RT, World, CamLoc, LookAt, 75.f,
                                OutDir / TEXT("GloveShots") / FString::Printf(TEXT("1P_%s_%s.png"), GS.Label, GDef.Tag), NonBg1P);
                            if (Glove1P)
                            {
                                Capture->ClearShowOnlyComponents();
                                Capture->ShowOnlyComponent(Glove1P);
                                SaveCapturePNGWithMetrics(Capture, RT, World, CamLoc, LookAt, 75.f, TEXT(""), GloveOnly1P);
                            }
                            for (int32 KIdx = 0; KIdx < Show1P.Num(); ++KIdx)
                                if (Show1P[KIdx]->bOnlyOwnerSee != SavedOnlyOwner[KIdx])
                                    Show1P[KIdx]->SetOnlyOwnerSee(SavedOnlyOwner[KIdx]);
                            // 3P hand close-up capture of Body + its ModularOutfit children + WorldWeapon
                            if (Tuning) Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, true, PC);
                            SettleModularOutfit(Pawn, Outfit, Body, World);
                            auto* BM = Body->GetBodyMesh();
                            int32 NonBg3P = 0, GloveOnly3P = -1;
                            if (BM && !Body->MotionBindings.IsEmpty() && Body->MotionBindings[0].Mesh.IsValid())
                            {
                                // Tick a pose so 3P body is actually holding the rifle!
                                auto State = Body->SampleLocalState();
                                State.Action = EFPSBodyAction::None;
                                Body->CaptureMotion(State);
                                Body->DisplayState = State;
                                if (auto* Anim = Body->BodyAnimation.Get())
                                {
                                    Anim->BodyState = Anim->UpperState = Anim->MotionState = State;
                                    Anim->AimAlpha = 0.f; Anim->CrouchAlpha = 0.f; Anim->UpperAlpha = 0.f; Anim->SprintAlpha = 0.f; Anim->Speed = 0.f; Anim->Clock = 2.f;
                                }
                                for (int32 St = 0; St < 12; ++St) { Body->ApplyMotion(1.f / 60.f); TickPose(BM, 1.f / 60.f); }
                                Body->MotionBindings[0].Mesh->UpdateComponentToWorld();

                                Capture->ClearShowOnlyComponents();
                                if (!Cast<UFPSPlayerBodyMeshComponent>(BM) || !Cast<UFPSPlayerBodyMeshComponent>(BM)->IsModularPoseOnly())
                                    Capture->ShowOnlyComponent(BM);
                                USkeletalMeshComponent* Glove3P = nullptr;
                                TArray<USceneComponent*> BKids; BM->GetChildrenComponents(false, BKids);
                                for (auto* K : BKids)
                                {
                                    if (auto* Prim = Cast<UPrimitiveComponent>(K); Prim && Prim->ComponentHasTag(TEXT("ModularOutfit")) && Prim->IsVisible() && !Prim->bHiddenInGame)
                                        Capture->ShowOnlyComponent(Prim);
                                    if (auto* Sk = Cast<USkeletalMeshComponent>(K); IsGloveComp(Sk))
                                        Glove3P = Sk;
                                }
                                Capture->ShowOnlyComponent(Body->MotionBindings[0].Mesh.Get());
                                for (const auto& WP : Body->MotionBindings[0].Parts) if (WP.IsValid() && WP->IsVisible() && !WP->bHiddenInGame) Capture->ShowOnlyComponent(WP.Get());
                                const FVector Focus = 0.5f * (BM->GetSocketLocation(TEXT("hand_r")) + BM->GetSocketLocation(TEXT("hand_l")));
                                const FVector Fwd = Pawn->GetActorForwardVector(), Right = Pawn->GetActorRightVector();
                                const FVector Cam3P = Focus + Fwd * 55.f - Right * 28.f + FVector(0, 0, 10.f);
                                SaveCapturePNGWithMetrics(Capture, RT, World, Cam3P, Focus, 44.f,
                                    OutDir / TEXT("GloveShots") / FString::Printf(TEXT("3P_%s_%s.png"), GS.Label, GDef.Tag), NonBg3P);
                                if (Glove3P)
                                {
                                    Capture->ClearShowOnlyComponents();
                                    Capture->ShowOnlyComponent(Glove3P);
                                    SaveCapturePNGWithMetrics(Capture, RT, World, Cam3P, Focus, 44.f, TEXT(""), GloveOnly3P);
                                }
                            }
                            UE_LOG(LogTemp, Display, TEXT("GLOVE_D3D12_PX [%s|%s] 1P_all=%d 1P_glove=%d | 3P_all=%d 3P_glove=%d"),
                                GS.Label, GDef.Tag, NonBg1P, GloveOnly1P, NonBg3P, GloveOnly3P);
                            if ((bExpectGlove && !bFingerless && GloveOnly1P == 0) || (bExpectGlove && GloveOnly3P == 0))
                            {
                                UE_LOG(LogTemp, Error, TEXT("GLOVE_INVISIBLE_IN_D3D12 [%s|%s] 1P_glove=%d 3P_glove=%d"),
                                    GS.Label, GDef.Tag, GloveOnly1P, GloveOnly3P);
                            }
                        }
                    }
                }
            }
        }
        // Live gameplay transition regression test (WITHOUT SettleModularOutfit) on BOTH jason & kaitlin:
        // 1) M4_Factory -> M4_EnergyAccel body-mod swap while wearing HeavyTactical gloves+vest
        // 2) Switch live across HK416_SilentHunter -> RSH12 -> PitViper -> M4_EnergyAccel -> glove visible on every gun
        // 3) Unequip gloves+vest while holding M4_EnergyAccel -> Jason native bare arms (slots 6,7) shown; Kaitlin bare skin part shown!
        if(!bViperHands)for (const FName LiveBody : Bodies)
        {
            if (Tuning) Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, false, PC);
            Body->SetBodyType(LiveBody);
            Outfit->SetBodyType(LiveBody);
            auto RunTickOnce = [&]()
            {
                FlushAsyncLoading();
                FAssetCompilingManager::Get().FinishAllCompilation();
                Outfit->TickComponent(0.016f, LEVELTICK_All, nullptr);
                Body->UpdateOwnerVisibility();
            };
            auto HasVisibleGlove = [&]() -> bool
            {
                for (const auto& P : InspectModularChildren(Pawn->AKMViewmodel.Get()))
                    if (P.MeshName.Contains(TEXT("Glove")) && P.bVisible && !P.bHiddenInGame && P.ShownSectionsLOD0 > 0)
                        return true;
                return false;
            };
            // Step 1: M4_Factory with HeavyTactical full
            Model->Current = Seed;
            Model->Current.Items.Reset();
            Model->Current.Items.Add(MakeGunItem(TEXT("ue_m4a1"), TEXT("")));
            Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_gloves"), 3));
            Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_vest"), 7));
            Model->OnChanged.Broadcast();
            Pawn->ApplyColdSteelProfile(Model);
            RunTickOnce(); RunTickOnce();
            // Step 2: Swap body mod to M4_EnergyAccel (same gun family -> M4FrostArcane::Apply!)
            Model->Current.Items.Reset();
            Model->Current.Items.Add(MakeGunItem(TEXT("ue_m4a1"), M4EnergyAccelerator::Id));
            Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_gloves"), 3));
            Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_vest"), 7));
            Model->OnChanged.Broadcast();
            Pawn->ApplyColdSteelProfile(Model);
            RunTickOnce(); RunTickOnce();
            const bool bHasGloveAfterSwap = HasVisibleGlove();
            // Step 2b: Live weapon switches (HK416 SilentHunter -> RSH12 -> PitViper -> M4_EnergyAccel)
            bool bAllSwapsGloved = bHasGloveAfterSwap;
            for (const TPair<const TCHAR*, const TCHAR*>& Sw : TArray<TPair<const TCHAR*, const TCHAR*>>{
                {TEXT("ue_hk416"), HK416SilentHunter::Id},
                {TEXT("ue_rsh12"), TEXT("")},
                {TEXT("ue_pit_viper2011"), TEXT("")},
                {TEXT("ue_m4a1"), M4EnergyAccelerator::Id}})
            {
                Model->Current.Items.Reset();
                Model->Current.Items.Add(MakeGunItem(Sw.Key, Sw.Value));
                Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_gloves"), 3));
                Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_vest"), 7));
                Model->OnChanged.Broadcast();
                Pawn->ApplyColdSteelProfile(Model);
                RunTickOnce(); RunTickOnce();
                bAllSwapsGloved &= HasVisibleGlove();
            }
            // Step 3: Unequip gloves & vest -> bare hands MUST be visible!
            Model->Current.Items.Reset();
            Model->Current.Items.Add(MakeGunItem(TEXT("ue_m4a1"), M4EnergyAccelerator::Id));
            Model->OnChanged.Broadcast();
            Pawn->ApplyColdSteelProfile(Model);
            RunTickOnce(); RunTickOnce();
            bool bBareOk = false;
            if (LiveBody == TEXT("jason"))
            {
                const bool bBare6 = Pawn->AKMViewmodel && Pawn->AKMViewmodel->IsMaterialSectionShown(6, 0);
                const bool bBare7 = Pawn->AKMViewmodel && Pawn->AKMViewmodel->IsMaterialSectionShown(7, 0);
                bBareOk = bBare6 && bBare7;
                UE_LOG(LogTemp, Display, TEXT("LIVE_SWAP_CHECK [jason] glove_energy=%d all_swaps=%d bare_slots=(%d,%d)"),
                    bHasGloveAfterSwap ? 1 : 0, bAllSwapsGloved ? 1 : 0, bBare6 ? 1 : 0, bBare7 ? 1 : 0);
            }
            else
            {
                for (const auto& P : InspectModularChildren(Pawn->AKMViewmodel.Get()))
                    if (P.bVisible && !P.bHiddenInGame && P.ShownSectionsLOD0 > 0 && P.SkinnedVerts > 0)
                        bBareOk = true;
                UE_LOG(LogTemp, Display, TEXT("LIVE_SWAP_CHECK [%s] glove_energy=%d all_swaps=%d bare_overlay=%d"),
                    *LiveBody.ToString(), bHasGloveAfterSwap ? 1 : 0, bAllSwapsGloved ? 1 : 0, bBareOk ? 1 : 0);
            }
            if (!bAllSwapsGloved || !bBareOk)
                UE_LOG(LogTemp, Error, TEXT("LIVE_SWAP_REGRESSION [%s] glove_energy=%d all_swaps=%d bare_ok=%d"),
                    *LiveBody.ToString(), bHasGloveAfterSwap ? 1 : 0, bAllSwapsGloved ? 1 : 0, bBareOk ? 1 : 0);
        }
        UE_LOG(LogTemp, Display, TEXT("GLOVE_AUDIT_SUMMARY checked=%d anomalies=%d"), GloveRows.Num(), GloveAnomalies.Num());
    }

    // =========================================================================
    // PART B: 3P TWO-HANDED FIREARM IDLE ARM-BODY & ARM-VEST CLIPPING AUDIT
    // =========================================================================
    if (ModeParam.Equals(TEXT("all"), ESearchCase::IgnoreCase) || ModeParam.Equals(TEXT("idle"), ESearchCase::IgnoreCase))
    {
        if (Tuning) Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, true, PC);
        struct FIdleWeapon { const TCHAR* Def; const TCHAR* BodyPart; const TCHAR* Tag; };
        const FIdleWeapon IdleWeapons[] = {
            {TEXT("ue_m4a1"), M4EnergyAccelerator::Id, TEXT("M4_EnergyAccel")},
            {TEXT("ue_m4a1"), TEXT(""), TEXT("M4_Factory")},
            {TEXT("ue_hk416"), TEXT(""), TEXT("HK416")},
            {TEXT("ue_akm"), TEXT(""), TEXT("AKM")},
            {TEXT("ue_a762"), TEXT(""), TEXT("A762")},
            {TEXT("ue_qbz191"), TEXT(""), TEXT("QBZ191")},
            {TEXT("ue_ash12"), TEXT(""), TEXT("ASH12")},
            {TEXT("ue_m16a2"), TEXT(""), TEXT("M16A2")},
            {TEXT("ue_svd"), TEXT(""), TEXT("SVD")},
            {TEXT("ue_svch"), TEXT(""), TEXT("SVCH")},
            {TEXT("ue_m24"), TEXT(""), TEXT("M24")},
            {TEXT("ue_super90"), TEXT(""), TEXT("Super90")},
            {TEXT("ue_m870"), TEXT(""), TEXT("M870")},
            {TEXT("ue_saiga12k"), TEXT(""), TEXT("Saiga12K")},
            {TEXT("ue_pkm_lowpoly"), TEXT(""), TEXT("PKM")},
            {TEXT("ue_m249"), TEXT(""), TEXT("M249")},
            {TEXT("ue_lmg201"), TEXT(""), TEXT("LMG201")},
        };
        struct FStance { const TCHAR* Name; bool bAim; bool bCrouch; float Pitch; };
        const FStance Stances[] = {
            {TEXT("HipIdle"), false, false, 0.f},
            {TEXT("ADSIdle"), true, false, 0.f},
            {TEXT("CrouchIdle"), false, true, 0.f},
            {TEXT("LookDown30"), false, false, -30.f},
            {TEXT("LookUp30"), false, false, 30.f},
        };

        for (FName BodyId : Bodies)
        {
            if (const auto* Cfg = Body->BodyConfigurations.Find(BodyId))
            {
                Body->Configuration = *Cfg;
                Body->InitializeBody(false);
                Body->bInitialAppearancePending = false;
                Body->ApplyWorldBodyVisibility();
                Outfit->SetBodyType(BodyId);
            }
            auto* BodyMesh = Body->GetBodyMesh();
            if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) continue;
            BodyMesh->SetForcedLOD(1);

            const auto& BodyRef = BodyMesh->GetSkeletalMeshAsset()->GetRefSkeleton();
            TArray<FTransform> BodyBindCS;
            ComputeBindCS(BodyRef, BodyBindCS);
            const int32 ShR = BodyRef.FindBoneIndex(TEXT("upperarm_r"));
            const int32 ElR = BodyRef.FindBoneIndex(TEXT("lowerarm_r"));
            const int32 HdR = BodyRef.FindBoneIndex(TEXT("hand_r"));
            const int32 TwR1 = BodyRef.FindBoneIndex(TEXT("lowerarm_twist_01_r"));
            const int32 ShL = BodyRef.FindBoneIndex(TEXT("upperarm_l"));
            const int32 ElL = BodyRef.FindBoneIndex(TEXT("lowerarm_l"));
            const int32 HdL = BodyRef.FindBoneIndex(TEXT("hand_l"));
            const int32 TwL1 = BodyRef.FindBoneIndex(TEXT("lowerarm_twist_01_l"));

            FFullArmTorsoProbe Probe;
            Probe.InitializeBody(BodyMesh);

            for (bool bArmored : { false, true })
            {
                for (int32 WIdx = 0; WIdx < UE_ARRAY_COUNT(IdleWeapons); ++WIdx)
                {
                    const auto& IW = IdleWeapons[WIdx];
                    Model->Current = Seed;
                    Model->Current.Items.Reset();
                    Model->Current.Items.Add(MakeGunItem(IW.Def, IW.BodyPart));
                    if (bArmored)
                    {
                        Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_helmet"), 1));
                        Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_gloves"), 3));
                        Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_vest"), 7));
                        Model->Current.Items.Add(MakeEquipItem(TEXT("ue_tactical_magazine_belt"), 10));
                        Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_boots"), 13));
                        Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_pants"), 15));
                    }
                    Model->OnChanged.Broadcast();
                    Pawn->ApplyColdSteelProfile(Model);
                    Pawn->WeaponState = EAKMWeaponState::Idle;
                    Pawn->ActiveActionAnimation = nullptr;
                    Pawn->bInventoryWeaponReady = true;
                    Pawn->bIsAiming = false; Pawn->WeaponADSFactor = 0.f;
                    Pawn->UpdateActionPose(0.f);
                    SettleModularOutfit(Pawn, Outfit, Body, World);

                    if (Body->MotionBindings.IsEmpty() || !Body->MotionBindings[0].Mesh.IsValid()) continue;
                    auto* WorldWeapon = Body->MotionBindings[0].Mesh.Get();

                    // Locate HeavyVest modular child if armored
                    USkeletalMeshComponent* VestComp = nullptr;
                    if (bArmored)
                    {
                        TArray<USceneComponent*> Kids; BodyMesh->GetChildrenComponents(false, Kids);
                        for (auto* K : Kids)
                            if (auto* Sk = Cast<USkeletalMeshComponent>(K); Sk && Sk->GetSkeletalMeshAsset() && Sk->GetSkeletalMeshAsset()->GetName().Contains(TEXT("HeavyVest")))
                            { VestComp = Sk; break; }
                    }

                    for (int32 SIdx = 0; SIdx < UE_ARRAY_COUNT(Stances); ++SIdx)
                    {
                        // For armored mode test all stances on first 5 guns + HipIdle/ADSIdle on all 17!
                        if (bArmored && WIdx >= 5 && SIdx >= 2) continue;
                        const auto& St = Stances[SIdx];

                        Pawn->bIsAiming = St.bAim;
                        Pawn->WeaponADSFactor = St.bAim ? 1.f : 0.f;
                        Pawn->UpdateActionPose(0.f);
                        if (Pawn->AKMViewmodel) TickPose(Pawn->AKMViewmodel.Get(), 0.f);

                        auto State = Body->SampleLocalState();
                        State.Action = EFPSBodyAction::None;
                        State.bAiming = St.bAim;
                        State.bCrouched = St.bCrouch;
                        State.AimPitch = St.Pitch;
                        State.AimYaw = 0.f;
                        Body->CaptureMotion(State);
                        Body->DisplayState = State;
                        auto* Anim = Body->BodyAnimation.Get();
                        Anim->BodyState = Anim->UpperState = Anim->MotionState = State;
                        Anim->AimAlpha = St.bAim ? 1.f : 0.f;
                        Anim->CrouchAlpha = St.bCrouch ? 1.f : 0.f;
                        Anim->UpperAlpha = 0.f;
                        Anim->SprintAlpha = 0.f;
                        Anim->Speed = 0.f;
                        Anim->Clock = 2.0f;
                        for (int32 Step = 0; Step < 20; ++Step)
                        {
                            Body->ApplyMotion(1.f / 60.f);
                            TickPose(BodyMesh, 1.f / 60.f);
                        }
                        WorldWeapon->UpdateComponentToWorld();
                        WorldWeapon->UpdateChildTransforms();

                        Probe.Update(BodyMesh, bArmored ? VestComp : nullptr);
                        const auto ClipR = Probe.MeasureArm(0);
                        const auto ClipL = Probe.MeasureArm(1);

                        const auto& CS = BodyMesh->GetComponentSpaceTransforms();
                        const double ElbowRZRel = (ElR != INDEX_NONE && ShR != INDEX_NONE) ? (CS[ElR].GetLocation().Z - CS[ShR].GetLocation().Z) : 0.0;
                        const double ElbowLZRel = (ElL != INDEX_NONE && ShL != INDEX_NONE) ? (CS[ElL].GetLocation().Z - CS[ShL].GetLocation().Z) : 0.0;
                        const double BendR = WristBendDeg(BodyRef, BodyBindCS, CS, TEXT("_r"));
                        const double BendL = WristBendDeg(BodyRef, BodyBindCS, CS, TEXT("_l"));
                        double TwistR = 0.0, TwistL = 0.0;
                        if (TwR1 != INDEX_NONE && HdR != INDEX_NONE && ElR != INDEX_NONE)
                            TwistR = FMath::Abs(SignedAxialTwistDeg(CS[TwR1], CS[HdR], BodyBindCS[TwR1], BodyBindCS[HdR], (CS[HdR].GetLocation() - CS[ElR].GetLocation()).GetSafeNormal()));
                        if (TwL1 != INDEX_NONE && HdL != INDEX_NONE && ElL != INDEX_NONE)
                            TwistL = FMath::Abs(SignedAxialTwistDeg(CS[TwL1], CS[HdL], BodyBindCS[TwL1], BodyBindCS[HdL], (CS[HdL].GetLocation() - CS[ElL].GetLocation()).GetSafeNormal()));

                        double HandLErr = 0.0;
                        if (Anim->bHasLeftGrip && HdR != INDEX_NONE && HdL != INDEX_NONE)
                            HandLErr = FVector::Distance((Anim->LeftGripFromRight * CS[HdR]).GetLocation(), CS[HdL].GetLocation());

                        auto Row = MakeShared<FJsonObject>();
                        Row->SetStringField(TEXT("body"), BodyId.ToString());
                        Row->SetBoolField(TEXT("armored"), bArmored);
                        Row->SetStringField(TEXT("weapon"), IW.Tag);
                        Row->SetStringField(TEXT("stance"), St.Name);
                        Row->SetBoolField(TEXT("rifle_hold_valid"), Anim->RifleHold.bValid);
                        Row->SetNumberField(TEXT("clip_r_max_cm"), ClipR.MaxDepth());
                        Row->SetNumberField(TEXT("clip_r_upper_cm"), ClipR.UpperDepth);
                        Row->SetNumberField(TEXT("clip_r_lower_cm"), ClipR.LowerDepth);
                        Row->SetNumberField(TEXT("clip_r_verts"), ClipR.TotalVerts());
                        Row->SetNumberField(TEXT("clip_l_max_cm"), ClipL.MaxDepth());
                        Row->SetNumberField(TEXT("clip_l_upper_cm"), ClipL.UpperDepth);
                        Row->SetNumberField(TEXT("clip_l_lower_cm"), ClipL.LowerDepth);
                        Row->SetNumberField(TEXT("clip_l_verts"), ClipL.TotalVerts());
                        Row->SetNumberField(TEXT("elbow_r_z_rel_sh"), ElbowRZRel);
                        Row->SetNumberField(TEXT("elbow_l_z_rel_sh"), ElbowLZRel);
                        Row->SetNumberField(TEXT("wrist_bend_r"), BendR);
                        Row->SetNumberField(TEXT("wrist_bend_l"), BendL);
                        Row->SetNumberField(TEXT("wrist_twist_r"), TwistR);
                        Row->SetNumberField(TEXT("wrist_twist_l"), TwistL);
                        Row->SetNumberField(TEXT("hand_l_err_cm"), HandLErr);
                        IdleRows.Add(MakeShared<FJsonValueObject>(Row));

                        if (SIdx == 0 || ClipR.MaxDepth() > 0.3 || ClipL.MaxDepth() > 0.3)
                        {
                            UE_LOG(LogTemp, Display,
                                TEXT("IDLE3P [%s|%s|%s|%s] hold=%d | R=%.2fcm(u=%.2f,l=%.2f,%dv) L=%.2fcm(u=%.2f,l=%.2f,%dv) | elZ=(%.1f,%.1f) errL=%.2f"),
                                *BodyId.ToString(), bArmored ? TEXT("Armored") : TEXT("Bare"), IW.Tag, St.Name,
                                Anim->RifleHold.bValid ? 1 : 0,
                                ClipR.MaxDepth(), ClipR.UpperDepth, ClipR.LowerDepth, ClipR.TotalVerts(),
                                ClipL.MaxDepth(), ClipL.UpperDepth, ClipL.LowerDepth, ClipL.TotalVerts(),
                                ElbowRZRel, ElbowLZRel, HandLErr);
                        }

                        // Capture 3 angles (Front, Left-3/4, Right-3/4) for key showcase guns in HipIdle (and ADSIdle for M4)
                        const bool bShotGun = (WIdx == 0 || WIdx == 2 || WIdx == 3 || WIdx == 10 || WIdx == 11 || WIdx == 14 || WIdx == 16);
                        if (bRenderShots && Capture && RT && bShotGun && (SIdx == 0 || (WIdx == 0 && SIdx <= 2)))
                        {
                            Capture->ClearShowOnlyComponents();
                            auto* Driver = Cast<UFPSPlayerBodyMeshComponent>(BodyMesh);
                            if (!Driver || !Driver->IsModularPoseOnly()) Capture->ShowOnlyComponent(BodyMesh);
                            TArray<USceneComponent*> Kids; BodyMesh->GetChildrenComponents(false, Kids);
                            for (auto* K : Kids)
                                if (auto* Prim = Cast<UPrimitiveComponent>(K); Prim && Prim->ComponentHasTag(TEXT("ModularOutfit")) && Prim->IsVisible() && !Prim->bHiddenInGame)
                                    Capture->ShowOnlyComponent(Prim);
                            if (Body->HeadMesh) Capture->ShowOnlyComponent(Body->HeadMesh);
                            if (Body->HeadEquipment) Capture->ShowOnlyComponent(Body->HeadEquipment);
                            Capture->ShowOnlyComponent(WorldWeapon);
                            for (const auto& WP : Body->MotionBindings[0].Parts)
                                if (WP.IsValid() && WP->IsVisible() && !WP->bHiddenInGame) Capture->ShowOnlyComponent(WP.Get());

                            const FVector Chest = BodyMesh->GetSocketLocation(TEXT("spine_03"));
                            const FVector Fwd = Pawn->GetActorForwardVector();
                            const FVector Right = Pawn->GetActorRightVector();
                            const FVector Up = FVector::UpVector;
                            const FString Prefix = FString::Printf(TEXT("%s_%s_%s_%s"), *BodyId.ToString(), bArmored ? TEXT("Armored") : TEXT("Bare"), IW.Tag, St.Name);
                            SaveCapturePNG(Capture, RT, World, Chest + Fwd * 135.f + Up * 12.f, Chest, 40.f, OutDir / TEXT("IdleShots") / (Prefix + TEXT("_front.png")));
                            SaveCapturePNG(Capture, RT, World, Chest + Fwd * 95.f - Right * 105.f + Up * 14.f, Chest, 40.f, OutDir / TEXT("IdleShots") / (Prefix + TEXT("_left34.png")));
                            SaveCapturePNG(Capture, RT, World, Chest + Fwd * 95.f + Right * 105.f + Up * 14.f, Chest, 40.f, OutDir / TEXT("IdleShots") / (Prefix + TEXT("_right34.png")));
                        }
                    }
                }
            }
        }
    }

    // =========================================================================
    // PART C: 3P IDLE <-> RELOAD TRANSITION CONTINUITY & M4/HK416 MATCH AUDIT
    // =========================================================================
    TArray<TSharedPtr<FJsonValue>> ReloadMatchRows;
    if (ModeParam.Equals(TEXT("reload_match"), ESearchCase::IgnoreCase))
    {
        if (Tuning) Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, true, PC);
        struct FReloadCase { const TCHAR* Def; const TCHAR* BodyPart; bool bEmpty; const TCHAR* Tag; bool bShot; };
        const FReloadCase RCases[] = {
            {TEXT("ue_m4a1"),  M4EnergyAccelerator::Id, false, TEXT("M4_EnergyAccel_Tac"),   true},
            {TEXT("ue_m4a1"),  M4EnergyAccelerator::Id, true,  TEXT("M4_EnergyAccel_Empty"), true},
            {TEXT("ue_hk416"), HK416SilentHunter::Id,   false, TEXT("HK416_SH_Tac"),         false},
            {TEXT("ue_hk416"), HK416SilentHunter::Id,   true,  TEXT("HK416_SH_Empty"),       true},
            {TEXT("ue_hk416"), TEXT(""),                true,  TEXT("HK416_Factory_Empty"),  false},
            {TEXT("ue_akm"),   TEXT(""),                false, TEXT("AKM_Tac"),              false},
            {TEXT("ue_super90"),TEXT(""),               false, TEXT("Super90_Tac"),          false},
            {TEXT("ue_pkm_lowpoly"),TEXT(""),           false, TEXT("PKM_Tac"),              false},
        };

        for (const FName BodyId : Bodies)
        {
            if (const auto* Cfg = Body->BodyConfigurations.Find(BodyId))
            {
                Body->Configuration = *Cfg;
                Body->InitializeBody(false);
                Body->bInitialAppearancePending = false;
                Body->ApplyWorldBodyVisibility();
                Outfit->SetBodyType(BodyId);
            }
            auto* BodyMesh = Body->GetBodyMesh();
            if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) continue;
            BodyMesh->SetForcedLOD(1);
            const auto& BodyRef = BodyMesh->GetSkeletalMeshAsset()->GetRefSkeleton();
            TArray<FTransform> BodyBindCS;
            ComputeBindCS(BodyRef, BodyBindCS);
            const int32 HdR = BodyRef.FindBoneIndex(TEXT("hand_r"));
            const int32 HdL = BodyRef.FindBoneIndex(TEXT("hand_l"));
            const int32 ElR = BodyRef.FindBoneIndex(TEXT("lowerarm_r"));
            const int32 ElL = BodyRef.FindBoneIndex(TEXT("lowerarm_l"));
            const int32 TwR1 = BodyRef.FindBoneIndex(TEXT("lowerarm_twist_01_r"));
            const int32 TwL1 = BodyRef.FindBoneIndex(TEXT("lowerarm_twist_01_l"));
            FFullArmTorsoProbe Probe;
            Probe.InitializeBody(BodyMesh);

            for (bool bArmored : {false, true})
            {
                for (const auto& RC : RCases)
                {
                    Model->Current = Seed;
                    Model->Current.Items.Reset();
                    Model->Current.Items.Add(MakeGunItem(RC.Def, RC.BodyPart));
                    if (bArmored)
                    {
                        Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_gloves"), 3));
                        Model->Current.Items.Add(MakeEquipItem(TEXT("ue_heavy_tactical_vest"), 7));
                    }
                    Model->OnChanged.Broadcast();
                    Pawn->ApplyColdSteelProfile(Model);
                    Pawn->WeaponState = EAKMWeaponState::Idle;
                    Pawn->ActiveActionAnimation = nullptr;
                    Pawn->bInventoryWeaponReady = true;
                    Pawn->bIsAiming = false; Pawn->WeaponADSFactor = 0.f;
                    Pawn->UpdateActionPose(0.f);
                    SettleModularOutfit(Pawn, Outfit, Body, World);

                    auto* Source = Pawn->AKMViewmodel.Get();
                    if (!Source || !Source->GetSkeletalMeshAsset()) continue;
                    TickPose(Source, 0.f);
                    Body->DisplayState = Body->SampleLocalState();
                    Body->CaptureEquipment();
                    if (Body->MotionBindings.IsEmpty() || !Body->MotionBindings[0].Mesh.IsValid()) continue;
                    auto* WorldWeapon = Body->MotionBindings[0].Mesh.Get();
                    auto* Anim = Body->BodyAnimation.Get();
                    if (!Anim) continue;

                    BodyMesh->SetOwnerNoSee(false); BodyMesh->SetVisibility(true); BodyMesh->SetHiddenInGame(false);
                    WorldWeapon->SetOwnerNoSee(false); WorldWeapon->SetVisibility(true); WorldWeapon->SetHiddenInGame(false);
                    for (const auto& P : Body->MotionBindings[0].Parts) if (P.IsValid()) P->SetOwnerNoSee(false);

                    USkeletalMeshComponent* VestComp = nullptr;
                    if (bArmored)
                    {
                        TArray<USceneComponent*> BKids; BodyMesh->GetChildrenComponents(false, BKids);
                        for (auto* K : BKids)
                            if (auto* Sk = Cast<USkeletalMeshComponent>(K); Sk && Sk->ComponentHasTag(TEXT("ModularOutfit")) && Sk->GetSkeletalMeshAsset() && Sk->GetSkeletalMeshAsset()->GetName().Contains(TEXT("Vest")))
                            { VestComp = Sk; break; }
                    }

                    // Select exact runtime reload clip matching FPSGAMECharacterReloadInput
                    UAnimSequence* Clip = RC.bEmpty ? Pawn->ReloadEmptyAnimation.Get() : Pawn->ReloadAnimation.Get();
                    if (FString(RC.Def) == TEXT("ue_m4a1") && !Pawn->bDrumInstalled)
                    {
                        if (auto* Ext = LoadObject<UAnimSequence>(nullptr, RC.bEmpty ? TEXT("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload_empty") : TEXT("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload")))
                            if (Ext->GetSkeleton() == Source->GetSkeletalMeshAsset()->GetSkeleton()) Clip = Ext;
                    }
                    if (!Clip) continue;
                    const float ClipLen = FMath::Max(0.1f, Clip->GetPlayLength());
                    const float Dt = 1.f / 60.f;
                    const int32 PreIdleFrames = 24;
                    const int32 ReloadFrames = FMath::Max(12, FMath::RoundToInt(ClipLen * 60.f));
                    const int32 PostIdleFrames = 24;
                    const int32 TotalFrames = PreIdleFrames + ReloadFrames + PostIdleFrames;

                    auto CaptureShot = [&](const FString& Label)
                    {
                        if (!bRenderShots || !Capture || !RT || !RC.bShot) return;
                        if (!bArmored && BodyId != TEXT("jason")) return;
                        Capture->ClearShowOnlyComponents();
                        auto* Driver = Cast<UFPSPlayerBodyMeshComponent>(BodyMesh);
                        if (!Driver || !Driver->IsModularPoseOnly()) Capture->ShowOnlyComponent(BodyMesh);
                        TArray<USceneComponent*> Kids; BodyMesh->GetChildrenComponents(false, Kids);
                        for (auto* K : Kids)
                            if (auto* Prim = Cast<UPrimitiveComponent>(K); Prim && Prim->ComponentHasTag(TEXT("ModularOutfit")) && Prim->IsVisible() && !Prim->bHiddenInGame)
                                Capture->ShowOnlyComponent(Prim);
                        if (Body->HeadMesh) Capture->ShowOnlyComponent(Body->HeadMesh);
                        if (Body->HeadEquipment) Capture->ShowOnlyComponent(Body->HeadEquipment);
                        Capture->ShowOnlyComponent(WorldWeapon);
                        for (const auto& WP : Body->MotionBindings[0].Parts)
                            if (WP.IsValid() && WP->IsVisible() && !WP->bHiddenInGame) Capture->ShowOnlyComponent(WP.Get());
                        const FVector Chest = BodyMesh->GetSocketLocation(TEXT("spine_03"));
                        const FVector Fwd = Pawn->GetActorForwardVector();
                        const FVector Right = Pawn->GetActorRightVector();
                        const FVector CamLoc = Chest + Fwd * 92.f - Right * 76.f + FVector(0, 0, 12.f);
                        const FVector LookAt = Chest + Fwd * 16.f + FVector(0, 0, 4.f);
                        const FString Fn = FString::Printf(TEXT("%s_%s_%s_%s.png"), *BodyId.ToString(), bArmored ? TEXT("Armored") : TEXT("Bare"), RC.Tag, *Label);
                        SaveCapturePNG(Capture, RT, World, CamLoc, LookAt, 40.f, OutDir / TEXT("ReloadMatchShots") / Fn);
                    };

                    FVector PrevHR = FVector::ZeroVector, PrevHL = FVector::ZeroVector, PrevER = FVector::ZeroVector, PrevEL = FVector::ZeroVector;
                    FVector PrevWpnFwd = FVector::ForwardVector;
                    bool bHasPrev = false;

                    double EntryMaxHR = 0.0, EntryMaxHL = 0.0, EntryMaxER = 0.0, EntryMaxEL = 0.0, EntryMaxWpnDeg = 0.0;
                    double ExitMaxHR = 0.0, ExitMaxHL = 0.0, ExitMaxER = 0.0, ExitMaxEL = 0.0, ExitMaxWpnDeg = 0.0;
                    double SlapMaxHL = 0.0, SlapMaxEL = 0.0, SlapMaxWpnDeg = 0.0;
                    double PeakClipR = 0.0, PeakClipL = 0.0, PeakTwR = 0.0, PeakTwL = 0.0, PeakHandLErr = 0.0;
                    int32 ShotMask = 0;

                    for (int32 F = 0; F < TotalFrames; ++F)
                    {
                        const bool bInReload = (F >= PreIdleFrames && F < PreIdleFrames + ReloadFrames);
                        const float RelPhase = bInReload ? FMath::Clamp(float(F - PreIdleFrames) / float(FMath::Max(1, ReloadFrames - 1)), 0.f, 1.f) : 0.f;
                        if (bInReload)
                        {
                            Pawn->WeaponState = RC.bEmpty ? EAKMWeaponState::ReloadingEmpty : EAKMWeaponState::Reloading;
                            Pawn->bPendingEmptyReload = RC.bEmpty;
                            Pawn->ActiveActionAnimation = Clip;
                            Pawn->ActionPlayRate = 1.f;
                            Pawn->ActionStartPosition = 0.f;
                            Pawn->WeaponStateDuration = Pawn->ActionDuration = ClipLen;
                            Pawn->WeaponStateElapsed = Pawn->ActionElapsed = RelPhase * ClipLen;
                            Pawn->UpdateActionPose(0.f);
                            if (Pawn->GunplayAnimation)
                            {
                                Pawn->GunplayAnimation->ActionClip = Clip;
                                Pawn->GunplayAnimation->ActionTime = RelPhase * ClipLen;
                                Pawn->GunplayAnimation->ActionAlpha = 1.f;
                            }
                        }
                        else
                        {
                            Pawn->WeaponState = EAKMWeaponState::Idle;
                            Pawn->ActiveActionAnimation = nullptr;
                            Pawn->UpdateActionPose(0.f);
                            if (Pawn->GunplayAnimation)
                            {
                                Pawn->GunplayAnimation->ActionClip = nullptr;
                                Pawn->GunplayAnimation->ActionAlpha = 0.f;
                            }
                        }
                        TickPose(Source, 0.f);

                        auto State = Body->SampleLocalState();
                        State.Action = bInReload ? (RC.bEmpty ? EFPSBodyAction::ReloadEmpty : EFPSBodyAction::Reload) : EFPSBodyAction::None;
                        State.bHasActionProgress = bInReload;
                        State.ActionDuration = bInReload ? ClipLen : 0.f;
                        State.ActionProgress = bInReload ? RelPhase : 0.f;
                        Body->CaptureMotion(State);
                        Body->DisplayState = State;
                        Anim->BodyState = Anim->UpperState = Anim->MotionState = State;
                        Anim->AimAlpha = 0.f; Anim->CrouchAlpha = 0.f; Anim->UpperAlpha = bInReload ? 1.f : 0.f;
                        Anim->SprintAlpha = 0.f; Anim->Speed = 0.f; Anim->Clock = 2.f + F * Dt;
                        Body->ApplyMotion(Dt);
                        TickPose(BodyMesh, Dt);
                        WorldWeapon->UpdateComponentToWorld();

                        const auto& CS = BodyMesh->GetComponentSpaceTransforms();
                        const FVector CurHR = CS[HdR].GetLocation();
                        const FVector CurHL = CS[HdL].GetLocation();
                        const FVector CurER = CS[ElR].GetLocation();
                        const FVector CurEL = CS[ElL].GetLocation();
                        const FVector CurWpnFwd = WorldWeapon->GetComponentQuat().GetForwardVector();

                        if (bHasPrev)
                        {
                            const double dHR = FVector::Distance(CurHR, PrevHR);
                            const double dHL = FVector::Distance(CurHL, PrevHL);
                            const double dER = FVector::Distance(CurER, PrevER);
                            const double dEL = FVector::Distance(CurEL, PrevEL);
                            const double dWpn = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(CurWpnFwd, PrevWpnFwd), -1.0, 1.0)));

                            // Entry window: transition frame PreIdleFrames-1 -> PreIdleFrames+12
                            if (F >= PreIdleFrames && F <= PreIdleFrames + 12)
                            {
                                EntryMaxHR = FMath::Max(EntryMaxHR, dHR);
                                EntryMaxHL = FMath::Max(EntryMaxHL, dHL);
                                EntryMaxER = FMath::Max(EntryMaxER, dER);
                                EntryMaxEL = FMath::Max(EntryMaxEL, dEL);
                                EntryMaxWpnDeg = FMath::Max(EntryMaxWpnDeg, dWpn);
                            }
                            // Mid-reload bolt-slap window (f115..f155 @ 60Hz)
                            const int32 RelFrame = F - PreIdleFrames;
                            if (bInReload && RC.bEmpty && RelFrame >= 115 && RelFrame <= 155)
                            {
                                SlapMaxHL = FMath::Max(SlapMaxHL, dHL);
                                SlapMaxEL = FMath::Max(SlapMaxEL, dEL);
                                SlapMaxWpnDeg = FMath::Max(SlapMaxWpnDeg, dWpn);
                            }
                            // Exit window: transition frame ReloadEnd -> ReloadEnd+12
                            const int32 ReloadEnd = PreIdleFrames + ReloadFrames;
                            if (F >= ReloadEnd && F <= ReloadEnd + 12)
                            {
                                ExitMaxHR = FMath::Max(ExitMaxHR, dHR);
                                ExitMaxHL = FMath::Max(ExitMaxHL, dHL);
                                ExitMaxER = FMath::Max(ExitMaxER, dER);
                                ExitMaxEL = FMath::Max(ExitMaxEL, dEL);
                                ExitMaxWpnDeg = FMath::Max(ExitMaxWpnDeg, dWpn);
                            }
                            if ((dHR > 3.5 || dHL > 5.0 || dWpn > 5.0) &&
                                ((F >= PreIdleFrames && F <= PreIdleFrames + 12) || (F >= ReloadEnd - 2 && F <= ReloadEnd + 12)))
                            {
                                UE_LOG(LogTemp, Display,
                                    TEXT("  JUMP_TRACE [%s|%s|%s] F=%d (pre=%d end=%d rel=%d p=%.3f mask=%d) dHR=%.2f dHL=%.2f dER=%.2f dEL=%.2f dWpn=%.1f | HR=(%.1f,%.1f,%.1f) HL=(%.1f,%.1f,%.1f)"),
                                    *BodyId.ToString(), bArmored ? TEXT("Armored") : TEXT("Bare"), RC.Tag,
                                    F, PreIdleFrames, ReloadEnd, bInReload ? 1 : 0, RelPhase, int32(Anim->ActionWristMask),
                                    dHR, dHL, dER, dEL, dWpn,
                                    CurHR.X, CurHR.Y, CurHR.Z, CurHL.X, CurHL.Y, CurHL.Z);
                            }
                        }
                        PrevHR = CurHR; PrevHL = CurHL; PrevER = CurER; PrevEL = CurEL; PrevWpnFwd = CurWpnFwd; bHasPrev = true;

                        // Sample skinning & wrist metrics every 4th frame during reload
                        if (bInReload && ((F - PreIdleFrames) % 4 == 0))
                        {
                            Probe.Update(BodyMesh, VestComp);
                            const auto ClipR = Probe.MeasureArm(0);
                            const auto ClipL = Probe.MeasureArm(1);
                            PeakClipR = FMath::Max(PeakClipR, ClipR.MaxDepth());
                            PeakClipL = FMath::Max(PeakClipL, ClipL.MaxDepth());
                            if (TwR1 != INDEX_NONE)
                                PeakTwR = FMath::Max(PeakTwR, FMath::Abs(SignedAxialTwistDeg(CS[TwR1], CS[HdR], BodyBindCS[TwR1], BodyBindCS[HdR], (CurHR - CurER).GetSafeNormal())));
                            if (TwL1 != INDEX_NONE)
                                PeakTwL = FMath::Max(PeakTwL, FMath::Abs(SignedAxialTwistDeg(CS[TwL1], CS[HdL], BodyBindCS[TwL1], BodyBindCS[HdL], (CurHL - CurEL).GetSafeNormal())));
                        }

                        // Capture 8 D3D12 filmstrip keyframes
                        if (F == PreIdleFrames - 1 && !(ShotMask & 1)) { CaptureShot(TEXT("0_Idle")); ShotMask |= 1; }
                        if (F == PreIdleFrames + 3 && !(ShotMask & 2)) { CaptureShot(TEXT("1_Entry_f3")); ShotMask |= 2; }
                        if (bInReload && RelPhase >= 0.18f && !(ShotMask & 4))
                        {
                            const int32 ShRIdx = BodyRef.FindBoneIndex(TEXT("upperarm_r"));
                            const int32 ShLIdx = BodyRef.FindBoneIndex(TEXT("upperarm_l"));
                            const double ShRZ = ShRIdx != INDEX_NONE ? CS[ShRIdx].GetLocation().Z : 0.0;
                            const double ShLZ = ShLIdx != INDEX_NONE ? CS[ShLIdx].GetLocation().Z : 0.0;
                            UE_LOG(LogTemp, Display, TEXT("  MAGGRAB_POSE [%s|%s|%s] p=%.3f HR=(%.1f,%.1f,%.1f) HL=(%.1f,%.1f,%.1f) ShZ=(%.1f,%.1f)"),
                                *BodyId.ToString(), bArmored ? TEXT("Armored") : TEXT("Bare"), RC.Tag, RelPhase,
                                CurHR.X, CurHR.Y, CurHR.Z, CurHL.X, CurHL.Y, CurHL.Z, ShRZ, ShLZ);
                            CaptureShot(TEXT("2_MagGrab")); ShotMask |= 4;
                        }
                        if (bInReload && RelPhase >= 0.34f && !(ShotMask & 8)) { CaptureShot(TEXT("3_MagOut")); ShotMask |= 8; }
                        if (bInReload && RelPhase >= 0.60f && !(ShotMask & 16)) { CaptureShot(TEXT("4_MagIn")); ShotMask |= 16; }
                        if (bInReload && RelPhase >= (RC.bEmpty ? 0.78f : 0.76f) && !(ShotMask & 32)) { CaptureShot(RC.bEmpty ? TEXT("5_Slap") : TEXT("5_Return")); ShotMask |= 32; }
                        // Dense 3P D3D12 slap sequence (f116..f156) for Jason on M4/HK416 empty reloads
                        const int32 RelF = F - PreIdleFrames;
                        if (bRenderShots && Capture && RT && RC.bEmpty && RC.bShot && BodyId == TEXT("jason") && bInReload
                            && RelF >= 116 && RelF <= 156 && ((RelF >= 124 && RelF <= 138) || (RelF % 2 == 0)))
                        {
                            Capture->ClearShowOnlyComponents();
                            auto* Driver = Cast<UFPSPlayerBodyMeshComponent>(BodyMesh);
                            if (!Driver || !Driver->IsModularPoseOnly()) Capture->ShowOnlyComponent(BodyMesh);
                            TArray<USceneComponent*> Kids; BodyMesh->GetChildrenComponents(false, Kids);
                            for (auto* K : Kids)
                                if (auto* Prim = Cast<UPrimitiveComponent>(K); Prim && Prim->ComponentHasTag(TEXT("ModularOutfit")) && Prim->IsVisible() && !Prim->bHiddenInGame)
                                    Capture->ShowOnlyComponent(Prim);
                            if (Body->HeadMesh) Capture->ShowOnlyComponent(Body->HeadMesh);
                            if (Body->HeadEquipment) Capture->ShowOnlyComponent(Body->HeadEquipment);
                            Capture->ShowOnlyComponent(WorldWeapon);
                            for (const auto& WP : Body->MotionBindings[0].Parts)
                                if (WP.IsValid() && WP->IsVisible() && !WP->bHiddenInGame) Capture->ShowOnlyComponent(WP.Get());
                            const FVector Chest = BodyMesh->GetSocketLocation(TEXT("spine_03"));
                            const FVector Fwd = Pawn->GetActorForwardVector();
                            const FVector Right = Pawn->GetActorRightVector();
                            const FVector CamLoc = Chest + Fwd * 92.f - Right * 76.f + FVector(0, 0, 12.f);
                            const FVector LookAt = Chest + Fwd * 16.f + FVector(0, 0, 4.f);
                            const FString Fn = FString::Printf(TEXT("%s_%s_%s_f%03d.png"), *BodyId.ToString(), bArmored ? TEXT("Armored") : TEXT("Bare"), RC.Tag, RelF);
                            SaveCapturePNG(Capture, RT, World, CamLoc, LookAt, 40.f, OutDir / TEXT("Slap3PSeq") / Fn);
                        }
                        if (F == PreIdleFrames + ReloadFrames + 3 && !(ShotMask & 64)) { CaptureShot(TEXT("6_Exit_f3")); ShotMask |= 64; }
                        if (F == TotalFrames - 1 && !(ShotMask & 128)) { CaptureShot(TEXT("7_IdleBack")); ShotMask |= 128; }
                    }

                    auto Row = MakeShared<FJsonObject>();
                    Row->SetStringField(TEXT("body"), BodyId.ToString());
                    Row->SetBoolField(TEXT("armored"), bArmored);
                    Row->SetStringField(TEXT("case"), RC.Tag);
                    Row->SetStringField(TEXT("clip"), Clip->GetName());
                    Row->SetNumberField(TEXT("entry_max_hr_cm"), EntryMaxHR);
                    Row->SetNumberField(TEXT("entry_max_hl_cm"), EntryMaxHL);
                    Row->SetNumberField(TEXT("entry_max_er_cm"), EntryMaxER);
                    Row->SetNumberField(TEXT("entry_max_el_cm"), EntryMaxEL);
                    Row->SetNumberField(TEXT("entry_max_wpn_deg"), EntryMaxWpnDeg);
                    Row->SetNumberField(TEXT("exit_max_hr_cm"), ExitMaxHR);
                    Row->SetNumberField(TEXT("exit_max_hl_cm"), ExitMaxHL);
                    Row->SetNumberField(TEXT("exit_max_er_cm"), ExitMaxER);
                    Row->SetNumberField(TEXT("exit_max_el_cm"), ExitMaxEL);
                    Row->SetNumberField(TEXT("exit_max_wpn_deg"), ExitMaxWpnDeg);
                    Row->SetNumberField(TEXT("slap_max_hl_cm"), SlapMaxHL);
                    Row->SetNumberField(TEXT("slap_max_el_cm"), SlapMaxEL);
                    Row->SetNumberField(TEXT("slap_max_wpn_deg"), SlapMaxWpnDeg);
                    Row->SetNumberField(TEXT("reload_clip_r_cm"), PeakClipR);
                    Row->SetNumberField(TEXT("reload_clip_l_cm"), PeakClipL);
                    Row->SetNumberField(TEXT("reload_tw_r_deg"), PeakTwR);
                    Row->SetNumberField(TEXT("reload_tw_l_deg"), PeakTwL);
                    ReloadMatchRows.Add(MakeShared<FJsonValueObject>(Row));

                    UE_LOG(LogTemp, Display,
                        TEXT("RELOAD_MATCH [%s|%s|%s] clip=%s | Entry(hR=%.2f hL=%.2f eR=%.2f eL=%.2f wpn=%.1fd) | Exit(hR=%.2f hL=%.2f eR=%.2f eL=%.2f wpn=%.1fd) | Clip(R=%.2f L=%.2f) Tw=(%.1f,%.1f)"),
                        *BodyId.ToString(), bArmored ? TEXT("Armored") : TEXT("Bare"), RC.Tag, *Clip->GetName(),
                        EntryMaxHR, EntryMaxHL, EntryMaxER, EntryMaxEL, EntryMaxWpnDeg,
                        ExitMaxHR, ExitMaxHL, ExitMaxER, ExitMaxEL, ExitMaxWpnDeg,
                        PeakClipR, PeakClipL, PeakTwR, PeakTwL);
                }
            }
        }
    }

    auto Report = MakeShared<FJsonObject>();
    Report->SetNumberField(TEXT("glove_cases"), GloveRows.Num());
    Report->SetNumberField(TEXT("glove_anomalies"), GloveAnomalies.Num());
    Report->SetArrayField(TEXT("gloves"), GloveRows);
    Report->SetArrayField(TEXT("glove_anomaly_list"), GloveAnomalies);
    Report->SetNumberField(TEXT("idle_cases"), IdleRows.Num());
    Report->SetArrayField(TEXT("idle"), IdleRows);
    Report->SetNumberField(TEXT("reload_match_cases"), ReloadMatchRows.Num());
    Report->SetArrayField(TEXT("reload_match"), ReloadMatchRows);
    FString Json;
    FJsonSerializer::Serialize(Report, TJsonWriterFactory<>::Create(&Json));
    const FString ReportPath = OutDir / TEXT("audit_report.json");
    FFileHelper::SaveStringToFile(Json, *ReportPath);
    UE_LOG(LogTemp, Display, TEXT("TP_IDLE_AND_GLOVES_AUDIT_DONE gloves=%d anomalies=%d idle=%d reload_match=%d report=%s"),
        GloveRows.Num(), GloveAnomalies.Num(), IdleRows.Num(), ReloadMatchRows.Num(), *ReportPath);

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
