#include "TemperateForestAuthoringLibrary.h"
#include "TemperateHillsVisibility.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/SceneCaptureComponent2D.h"
#include "ContentStreaming.h"
#include "Engine/NaniteAssemblyData.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "HAL/PlatformProcess.h"
#include "Materials/MaterialExpressionGetMaterialAttributes.h"
#include "Materials/MaterialExpressionSetMaterialAttributes.h"
#include "MeshDescription.h"
#include "NaniteAssemblyDataBuilder.h"
#include "PhysicsEngine/AggregateGeom.h"
#include "PhysicsEngine/BodySetup.h"
#include "RenderGraphBuilder.h"
#include "Rendering/NaniteStreamingManager.h"
#include "RenderingThread.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshCompiler.h"
#include "StaticMeshResources.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#endif

int32 UTemperateForestAuthoringLibrary::AddWindOffsetPin(UObject* Expression)
{
#if WITH_EDITOR
    if(Expression&&(Expression->GetPathName().StartsWith(TEXT("/Game/WorldGeneration/TemperateHills/"))||
        Expression->GetPathName().StartsWith(TEXT("/Game/Items/HarvestTimber/Beech/M_FallingBeech."))))
    {
        if(auto* Attributes=Cast<UMaterialExpressionGetMaterialAttributes>(Expression))
            return Attributes->CreateOrGetOutputAttribute(MP_WorldPositionOffset);
        if(auto* Attributes=Cast<UMaterialExpressionSetMaterialAttributes>(Expression))
            return Attributes->CreateOrGetInputAttribute(MP_WorldPositionOffset);
    }
#endif
    return INDEX_NONE;
}

int32 UTemperateForestAuthoringLibrary::AddVisibilityMaskPin(UObject* Expression)
{
#if WITH_EDITOR
    // The beech harvest wrapper also reads the standing-tree opacity mask.
    // Rejecting it returns INDEX_NONE, which Python can silently use as [-1].
    if(Expression&&(Expression->GetPathName().StartsWith(TEXT("/Game/WorldGeneration/TemperateHills/"))||
        Expression->GetPathName().StartsWith(TEXT("/Game/Items/HarvestTimber/Beech/M_FallingBeech."))))
    {
        if(auto* Attributes=Cast<UMaterialExpressionGetMaterialAttributes>(Expression))
            return Attributes->CreateOrGetOutputAttribute(MP_OpacityMask);
        if(auto* Attributes=Cast<UMaterialExpressionSetMaterialAttributes>(Expression))
            return Attributes->CreateOrGetInputAttribute(MP_OpacityMask);
    }
#endif
    return INDEX_NONE;
}

int32 UTemperateForestAuthoringLibrary::AddSurfaceBlendPin(UObject* Expression,int32 Channel)
{
#if WITH_EDITOR
    const EMaterialProperty Properties[]={MP_BaseColor,MP_Normal,MP_Roughness};
    if(Expression&&Channel>=0&&Channel<3&&Expression->GetPathName().StartsWith(TEXT("/Game/WorldGeneration/TemperateHills/EcologyUpgrade/")))
    {
        if(auto* Attributes=Cast<UMaterialExpressionGetMaterialAttributes>(Expression))return Attributes->CreateOrGetOutputAttribute(Properties[Channel]);
        if(auto* Attributes=Cast<UMaterialExpressionSetMaterialAttributes>(Expression))return Attributes->CreateOrGetInputAttribute(Properties[Channel]);
    }
#endif
    return INDEX_NONE;
}

FVector UTemperateForestAuthoringLibrary::GetVisibilityDistances(int32 Layer)
{
    if(Layer<0||Layer>=UE_ARRAY_COUNT(TemperateHillsVisibility::Layers))return FVector::ZeroVector;
    const auto& Distances=TemperateHillsVisibility::Layers[Layer];
    return FVector(Distances.FadeStart,Distances.VisibleEnd,Distances.GenerateRadius);
}

#if WITH_EDITOR
namespace
{
    UStaticMesh* EnsureStaticMeshFromSkeletalPart(USkeletalMesh* PartSK, const FString& OutPkgPath)
    {
        if (!PartSK) return nullptr;
        const FMeshDescription* SrcDesc = PartSK->GetMeshDescription(0);
        if (!SrcDesc) return nullptr;

        UPackage* Pkg = CreatePackage(*OutPkgPath);
        const FName AssetName = FPackageName::GetShortFName(OutPkgPath);
        UStaticMesh* SM = FindObject<UStaticMesh>(Pkg, *AssetName.ToString());
        if (!SM)
        {
            SM = NewObject<UStaticMesh>(Pkg, AssetName, RF_Public | RF_Standalone);
        }
        SM->Modify();
        SM->SetNumSourceModels(1);
        FStaticMeshSourceModel& SrcModel = SM->GetSourceModel(0);
        SrcModel.BuildSettings.bRecomputeNormals = false;
        SrcModel.BuildSettings.bRecomputeTangents = true;

        SM->GetStaticMaterials().Reset();
        for (const FSkeletalMaterial& M : PartSK->GetMaterials())
        {
            SM->GetStaticMaterials().Add(FStaticMaterial(M.MaterialInterface, M.MaterialSlotName, M.ImportedMaterialSlotName));
        }

        FMeshDescription* DstDesc = SM->CreateMeshDescription(0);
        *DstDesc = *SrcDesc;
        FStaticMeshAttributes(*DstDesc).Register();
        SM->CommitMeshDescription(0);

        FMeshNaniteSettings NS = SM->GetNaniteSettings();
        NS.bEnabled = true;
        NS.ShapePreservation = ENaniteShapePreservation::Voxelize;
        SM->SetNaniteSettings(NS);
        SM->Build(false);
        SM->MarkPackageDirty();

        const FString FileName = FPackageName::LongPackageNameToFilename(OutPkgPath, FPackageName::GetAssetPackageExtension());
        FSavePackageArgs SaveArgs;
        SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
        UPackage::SavePackage(Pkg, SM, *FileName, SaveArgs);
        FAssetRegistryModule::AssetCreated(SM);
        return SM;
    }

    UStaticMesh* ResolveStaticPartMesh(const FSoftObjectPath& PartPath)
    {
        const FString PathStr = PartPath.ToString();
        if (PathStr.IsEmpty()) return nullptr;

        if (UStaticMesh* DirectSM = LoadObject<UStaticMesh>(nullptr, *PathStr, nullptr, LOAD_NoWarn | LOAD_Quiet))
        {
            return DirectSM;
        }

        // Try sibling StaticMesh in same folder (Megaplants ship Branch_X alongside SK_Branch_X / SKM_Branch_X)
        const FString PkgPath = FPackageName::ObjectPathToPackageName(PathStr);
        const FString Folder = FPackageName::GetLongPackagePath(PkgPath);
        const FString ShortName = FPackageName::GetShortName(PkgPath);
        TArray<FString> Candidates;
        if (ShortName.StartsWith(TEXT("SKM_")))
        {
            Candidates.Add(ShortName.Mid(4));
        }
        else if (ShortName.StartsWith(TEXT("SK_")))
        {
            Candidates.Add(ShortName.Mid(3));
        }
        Candidates.Add(TEXT("SM_") + ShortName);

        for (const FString& Cand : Candidates)
        {
            const FString CandObj = FString::Printf(TEXT("%s/%s.%s"), *Folder, *Cand, *Cand);
            if (UStaticMesh* SiblingSM = LoadObject<UStaticMesh>(nullptr, *CandObj, nullptr, LOAD_NoWarn | LOAD_Quiet))
            {
                return SiblingSM;
            }
        }

        // Fallback: bake a companion Nanite StaticMesh part from the SkeletalMesh part
        if (USkeletalMesh* PartSK = LoadObject<USkeletalMesh>(nullptr, *PathStr, nullptr, LOAD_NoWarn | LOAD_Quiet))
        {
            const FString OutPkg = FString::Printf(TEXT("%s/SM_%s"), *Folder, *ShortName);
            return EnsureStaticMeshFromSkeletalPart(PartSK, OutPkg);
        }
        return nullptr;
    }
}
#endif

UStaticMesh* UTemperateForestAuthoringLibrary::ConvertMegaplantSkeletalToStaticMesh(
    USkeletalMesh* SourceSK,
    const FString& DestPackagePath,
    float CrownWidthScale,
    float CrownStartZFrac,
    float OuterDroopStrength,
    float TrunkRadiusScale,
    bool bAddTrunkCollision)
{
#if WITH_EDITOR
    if (!SourceSK || DestPackagePath.IsEmpty())
    {
        UE_LOG(LogTemp, Error, TEXT("ConvertMegaplantSkeletalToStaticMesh: invalid inputs."));
        return nullptr;
    }

    const FMeshDescription* SrcDesc = SourceSK->GetMeshDescription(0);
    if (!SrcDesc)
    {
        UE_LOG(LogTemp, Error, TEXT("ConvertMegaplantSkeletalToStaticMesh: missing LOD0 MeshDescription on %s"), *SourceSK->GetPathName());
        return nullptr;
    }

    // 1. Precompute component-space reference skeleton bone poses (in case assembly nodes are BoneRelative)
    const FReferenceSkeleton& RefSkel = SourceSK->GetRefSkeleton();
    const int32 NumBones = RefSkel.GetRawBoneNum();
    TArray<FTransform> BoneCompPose;
    BoneCompPose.SetNum(NumBones);
    const TArray<FTransform>& RawPose = RefSkel.GetRawRefBonePose();
    for (int32 B = 0; B < NumBones; ++B)
    {
        const int32 ParentIdx = RefSkel.GetRawParentIndex(B);
        BoneCompPose[B] = (ParentIdx >= 0 && ParentIdx < B) ? (RawPose[B] * BoneCompPose[ParentIdx]) : RawPose[B];
    }

    // 2. Measure height & horizontal radius across trunk vertices and assembly nodes
    const FMeshNaniteSettings& SrcNanite = SourceSK->GetNaniteSettings();
    const FNaniteAssemblyData& SrcAssembly = SrcNanite.NaniteAssemblyData;

    float MinZ = FLT_MAX;
    float MaxZ = -FLT_MAX;
    float MaxR = 60.f;

    auto ResolveNodeLocalXform = [&](const FNaniteAssemblyNode& Node) -> FTransform3f
    {
        FTransform3f Xf = Node.Transform;
        if (Node.TransformSpace == ENaniteAssemblyNodeTransformSpace::BoneRelative && Node.BoneInfluences.Num() > 0)
        {
            int32 BestBone = Node.BoneInfluences[0].BoneIndex;
            float BestW = Node.BoneInfluences[0].BoneWeight;
            for (const FNaniteAssemblyBoneInfluence& Inf : Node.BoneInfluences)
            {
                if (Inf.BoneWeight > BestW)
                {
                    BestW = Inf.BoneWeight;
                    BestBone = Inf.BoneIndex;
                }
            }
            if (BoneCompPose.IsValidIndex(BestBone))
            {
                Xf = Xf * FTransform3f(BoneCompPose[BestBone]);
            }
        }
        return Xf;
    };

    {
        const TVertexAttributesConstRef<FVector3f> SrcPos = SrcDesc->GetVertexPositions();
        for (const FVertexID Vid : SrcDesc->Vertices().GetElementIDs())
        {
            const FVector3f P = SrcPos[Vid];
            MinZ = FMath::Min(MinZ, P.Z);
            MaxZ = FMath::Max(MaxZ, P.Z);
            MaxR = FMath::Max(MaxR, FMath::Sqrt(P.X * P.X + P.Y * P.Y));
        }
        for (const FNaniteAssemblyNode& Node : SrcAssembly.Nodes)
        {
            const FVector3f P = ResolveNodeLocalXform(Node).GetTranslation();
            MinZ = FMath::Min(MinZ, P.Z);
            MaxZ = FMath::Max(MaxZ, P.Z);
            MaxR = FMath::Max(MaxR, FMath::Sqrt(P.X * P.X + P.Y * P.Y));
        }
    }
    if (MinZ >= MaxZ)
    {
        MinZ = 0.f;
        MaxZ = 100.f;
    }
    const float Height = FMath::Max(100.f, MaxZ - MinZ);
    const float SafeWidth = FMath::Max(0.4f, CrownWidthScale);
    const float SafeTrunk = FMath::Max(0.4f, TrunkRadiusScale);
    const float RefOutR = FMath::Max(120.f, MaxR * SafeWidth);

    auto EvalReshape = [&](const FVector3f& InP, float& OutWT, float& OutDroopMask) -> FVector3f
    {
        const float ZFrac = FMath::Clamp((InP.Z - MinZ) / Height, 0.f, 1.f);
        OutWT = FMath::SmoothStep(CrownStartZFrac, 0.85f, ZFrac);
        const float XYScale = FMath::Lerp(SafeTrunk, SafeWidth, OutWT);
        FVector3f OutP(InP.X * XYScale, InP.Y * XYScale, InP.Z);
        OutDroopMask = 0.f;
        if (OuterDroopStrength > KINDA_SMALL_NUMBER)
        {
            const float RNorm = FMath::Clamp(FMath::Sqrt(OutP.X * OutP.X + OutP.Y * OutP.Y) / RefOutR, 0.f, 1.4f);
            OutDroopMask = FMath::SmoothStep(0.18f, 0.72f, ZFrac) * FMath::Pow(FMath::Max(0.f, RNorm - 0.10f), 1.45f);
            const float FloorZ = MinZ + FMath::Min(80.f, Height * 0.10f);
            OutP.Z = FMath::Max(FloorZ, OutP.Z - Height * OuterDroopStrength * OutDroopMask);
        }
        return OutP;
    };

    // 3. Create / overwrite target UStaticMesh
    UPackage* Pkg = CreatePackage(*DestPackagePath);
    if (Pkg)
    {
        Pkg->FullyLoad();
    }
    const FName AssetName = FPackageName::GetShortFName(DestPackagePath);
    UStaticMesh* TargetSM = FindObject<UStaticMesh>(Pkg, *AssetName.ToString());
    if (!TargetSM)
    {
        TargetSM = NewObject<UStaticMesh>(Pkg, AssetName, RF_Public | RF_Standalone);
    }
    TargetSM->Modify();
    TargetSM->SetNumSourceModels(1);
    FStaticMeshSourceModel& SrcModel = TargetSM->GetSourceModel(0);
    const bool bReshaped = !FMath::IsNearlyEqual(SafeWidth, 1.0f, 1e-3f)
        || !FMath::IsNearlyEqual(SafeTrunk, 1.0f, 1e-3f)
        || (OuterDroopStrength > KINDA_SMALL_NUMBER);
    SrcModel.BuildSettings.bRecomputeNormals = bReshaped;
    SrcModel.BuildSettings.bRecomputeTangents = true;

    TargetSM->GetStaticMaterials().Reset();
    for (const FSkeletalMaterial& M : SourceSK->GetMaterials())
    {
        TargetSM->GetStaticMaterials().Add(FStaticMaterial(M.MaterialInterface, M.MaterialSlotName, M.ImportedMaterialSlotName));
    }

    FMeshDescription* DstDesc = TargetSM->CreateMeshDescription(0);
    *DstDesc = *SrcDesc;
    FStaticMeshAttributes(*DstDesc).Register();

    float TrunkBaseR = 0.f;
    {
        TVertexAttributesRef<FVector3f> DstPos = DstDesc->GetVertexPositions();
        for (const FVertexID Vid : DstDesc->Vertices().GetElementIDs())
        {
            float WT = 0.f, DM = 0.f;
            const FVector3f P = EvalReshape(DstPos[Vid], WT, DM);
            DstPos[Vid] = P;
            if (P.Z >= MinZ + 25.f && P.Z <= MinZ + 260.f)
            {
                TrunkBaseR = FMath::Max(TrunkBaseR, FMath::Sqrt(P.X * P.X + P.Y * P.Y));
            }
        }
    }
    TargetSM->CommitMeshDescription(0);

    // 4. Enable UE 5.8 Nanite Foliage Voxelization
    FMeshNaniteSettings DstNanite = TargetSM->GetNaniteSettings();
    DstNanite.bEnabled = true;
    DstNanite.ShapePreservation = ENaniteShapePreservation::Voxelize;
    TargetSM->SetNaniteSettings(DstNanite);

    // 5. Rebuild NaniteAssemblyData with StaticMesh parts & matched reshaped Local transforms
    if (SrcAssembly.IsValid())
    {
        FNaniteAssemblyDataBuilder Builder;
        for (const FStaticMaterial& M : TargetSM->GetStaticMaterials())
        {
            Builder.AddMaterialSlot(M.MaterialInterface);
        }

        TArray<int32> PartIndexRemap;
        PartIndexRemap.Init(INDEX_NONE, SrcAssembly.Parts.Num());

        for (int32 PIdx = 0; PIdx < SrcAssembly.Parts.Num(); ++PIdx)
        {
            const FNaniteAssemblyPart& SrcPart = SrcAssembly.Parts[PIdx];
            UStaticMesh* PartSM = ResolveStaticPartMesh(SrcPart.MeshObjectPath);
            if (!PartSM)
            {
                UE_LOG(LogTemp, Warning, TEXT("ConvertMegaplantSkeletalToStaticMesh: unresolved part %s"), *SrcPart.MeshObjectPath.ToString());
                continue;
            }
            // Ensure part StaticMesh also has Nanite Voxelized Foliage enabled
            if (!PartSM->GetNaniteSettings().bEnabled || PartSM->GetNaniteSettings().ShapePreservation != ENaniteShapePreservation::Voxelize)
            {
                PartSM->Modify();
                FMeshNaniteSettings PNS = PartSM->GetNaniteSettings();
                PNS.bEnabled = true;
                PNS.ShapePreservation = ENaniteShapePreservation::Voxelize;
                PartSM->SetNaniteSettings(PNS);
                PartSM->Build(false);
                PartSM->MarkPackageDirty();
                const FString PartPkg = PartSM->GetOutermost()->GetName();
                const FString PartFile = FPackageName::LongPackageNameToFilename(PartPkg, FPackageName::GetAssetPackageExtension());
                FSavePackageArgs PartSaveArgs;
                PartSaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
                UPackage::SavePackage(PartSM->GetOutermost(), PartSM, *PartFile, PartSaveArgs);
            }

            const int32 NewPartIdx = Builder.FindOrAddPart(FSoftObjectPath(PartSM));
            PartIndexRemap[PIdx] = NewPartIdx;

            if (SrcPart.MaterialRemap.Num() > 0)
            {
                for (int32 LocalMat = 0; LocalMat < SrcPart.MaterialRemap.Num(); ++LocalMat)
                {
                    const int32 GlobalMat = SrcPart.MaterialRemap[LocalMat];
                    if (GlobalMat >= 0 && GlobalMat < TargetSM->GetStaticMaterials().Num())
                    {
                        Builder.RemapPartMaterial(NewPartIdx, LocalMat, GlobalMat);
                    }
                }
            }
            else
            {
                const TArray<FStaticMaterial>& PartMats = PartSM->GetStaticMaterials();
                for (int32 LocalMat = 0; LocalMat < PartMats.Num(); ++LocalMat)
                {
                    UMaterialInterface* PM = PartMats[LocalMat].MaterialInterface;
                    int32 GlobalMat = INDEX_NONE;
                    const TArray<FNaniteAssemblyDataBuilder::FMaterialSlot>& Slots = Builder.GetMaterialSlots();
                    for (int32 S = 0; S < Slots.Num(); ++S)
                    {
                        if (Slots[S].Material == PM)
                        {
                            GlobalMat = S;
                            break;
                        }
                    }
                    if (GlobalMat == INDEX_NONE)
                    {
                        GlobalMat = Builder.AddMaterialSlot(PM);
                    }
                    Builder.RemapPartMaterial(NewPartIdx, LocalMat, GlobalMat);
                }
            }
        }

        const float CanopyScaleBoost = FMath::Lerp(1.0f, FMath::Sqrt(SafeWidth), 0.75f);
        for (const FNaniteAssemblyNode& SrcNode : SrcAssembly.Nodes)
        {
            if (!PartIndexRemap.IsValidIndex(SrcNode.PartIndex) || PartIndexRemap[SrcNode.PartIndex] == INDEX_NONE)
            {
                continue;
            }
            FTransform3f LocalXf = ResolveNodeLocalXform(SrcNode);
            float WT = 0.f, DM = 0.f;
            const FVector3f NewPos = EvalReshape(LocalXf.GetTranslation(), WT, DM);
            FQuat4f NewRot = LocalXf.GetRotation();
            FVector3f NewScale = LocalXf.GetScale3D() * FMath::Lerp(1.0f, CanopyScaleBoost, WT);

            if (OuterDroopStrength > KINDA_SMALL_NUMBER && DM > 0.01f)
            {
                const FVector3f RadDir = FVector3f(NewPos.X, NewPos.Y, 0.f).GetSafeNormal();
                if (!RadDir.IsNearlyZero())
                {
                    const FVector3f TiltAxis = FVector3f::CrossProduct(FVector3f::UpVector, RadDir).GetSafeNormal();
                    if (!TiltAxis.IsNearlyZero())
                    {
                        // Verify outward-downward tilt sign explicitly so branches always drape downward
                        float AngleRad = FMath::Clamp(0.65f * OuterDroopStrength * DM, 0.f, 0.55f);
                        const FVector3f TestUp = FQuat4f(TiltAxis, AngleRad).RotateVector(FVector3f::UpVector);
                        if (FVector3f::DotProduct(TestUp, RadDir) < 0.f)
                        {
                            AngleRad = -AngleRad;
                        }
                        NewRot = (FQuat4f(TiltAxis, AngleRad) * NewRot).GetNormalized();
                    }
                }
            }

            Builder.AddNode(
                PartIndexRemap[SrcNode.PartIndex],
                FTransform3f(NewRot, NewPos, NewScale),
                ENaniteAssemblyNodeTransformSpace::Local);
        }

        Builder.ApplyToStaticMesh(*TargetSM);
    }

    // 6. Clean trunk-only simple capsule collision (solid trunk blocking, zero leaf snagging)
    TargetSM->CreateBodySetup();
    if (UBodySetup* BS = TargetSM->GetBodySetup())
    {
        BS->Modify();
        BS->AggGeom.EmptyElements();
        if (bAddTrunkCollision)
        {
            FKSphylElem Caps;
            const float CapR = FMath::Clamp(TrunkBaseR > 5.f ? TrunkBaseR * 0.72f : 28.f, 18.f, 68.f);
            const float CapLen = FMath::Clamp(Height * 0.34f, 180.f, 360.f);
            Caps.Center = FVector(0.0, 0.0, double(MinZ) + double(CapLen) * 0.5);
            Caps.Radius = CapR;
            Caps.Length = CapLen;
            BS->AggGeom.SphylElems.Add(Caps);
            BS->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        }
        else
        {
            BS->CollisionTraceFlag = CTF_UseDefault;
        }
        BS->InvalidatePhysicsData();
        BS->CreatePhysicsMeshes();
    }

    TargetSM->Build(false);
    TargetSM->PostEditChange();
    TargetSM->MarkPackageDirty();

    const FString FileName = FPackageName::LongPackageNameToFilename(DestPackagePath, FPackageName::GetAssetPackageExtension());
    FSavePackageArgs SaveArgs;
    SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
    UPackage::SavePackage(Pkg, TargetSM, *FileName, SaveArgs);
    FAssetRegistryModule::AssetCreated(TargetSM);

    UE_LOG(LogTemp, Display, TEXT("ConvertMegaplantSkeletalToStaticMesh: Built %s (parts=%d nodes=%d boundsZ=[%.1f..%.1f] trunkR=%.1f)"),
        *DestPackagePath,
        TargetSM->GetNaniteSettings().NaniteAssemblyData.Parts.Num(),
        TargetSM->GetNaniteSettings().NaniteAssemblyData.Nodes.Num(),
        MinZ, MaxZ, TrunkBaseR);
    return TargetSM;
#else
    return nullptr;
#endif
}

void UTemperateForestAuthoringLibrary::PumpNaniteStreamingAndCapture(
    USceneCaptureComponent2D* CaptureComp,
    const TArray<UStaticMesh*>& PrefetchMeshes,
    int32 NumFrames)
{
#if WITH_EDITOR
    if (!CaptureComp || GUsingNullRHI)
    {
        return;
    }

    const int32 SafeFrames = FMath::Clamp(NumFrames, 2, 48);
    TArray<const Nanite::FResources*> ResourcesToPrefetch;
    TArray<FString> ResourceNames;
    ResourcesToPrefetch.Reserve(PrefetchMeshes.Num());
    for (UStaticMesh* SM : PrefetchMeshes)
    {
        if (SM && SM->GetRenderData() && SM->GetRenderData()->NaniteResourcesPtr.IsValid())
        {
            const Nanite::FResources* Res = SM->GetRenderData()->NaniteResourcesPtr.Get();
            if (Res && Res->NumRootPages > 0)
            {
                ResourcesToPrefetch.Add(Res);
                ResourceNames.Add(SM->GetName());
            }
        }
    }

    if (UWorld* World = CaptureComp->GetWorld())
    {
        const FVector Eye = CaptureComp->GetComponentLocation();
        IStreamingManager::Get().AddViewInformation(Eye, 1280.f, 1280.f, 1.f, true, 0.f, nullptr, World);
        IStreamingManager::Get().UpdateResourceStreaming(0.f, true);
        IStreamingManager::Get().BlockTillAllRequestsFinished();
        World->SendAllEndOfFrameUpdates();
    }

    // Build explicit page-request stream for all streaming pages of target Nanite meshes (commandlet SceneCapture2D
    // views do not emit GPU streaming feedback requests by default, leaving meshes on Page 0 coarse voxels).
    TMap<uint64, uint32> ExplicitPages;
    for (const Nanite::FResources* Res : ResourcesToPrefetch)
    {
        if (Res->PersistentHash != NANITE_INVALID_PERSISTENT_HASH)
        {
            const int32 NumPages = Res->PageStreamingStates.Num();
            for (int32 PageIdx = (int32)Res->NumRootPages; PageIdx < NumPages; ++PageIdx)
            {
                const uint64 PageKey = (uint64(Res->PersistentHash) << 32) | uint64(PageIdx);
                ExplicitPages.Add(PageKey, 0x7F000000u);
            }
        }
    }

    for (int32 Frame = 0; Frame < SafeFrames; ++Frame)
    {
        ++GFrameCounter;
        ++GFrameNumber;
        ENQUEUE_RENDER_COMMAND(PumpNaniteStreamingFrame)(
            [ResourcesToPrefetch, ResourceNames, ExplicitPages, Frame, SafeFrames](FRHICommandListImmediate& RHICmdList)
            {
                ++GFrameCounterRenderThread;
                ++GFrameNumberRenderThread;
                if (Frame == 0)
                {
                    for (int32 i = 0; i < ResourcesToPrefetch.Num(); ++i)
                    {
                        const Nanite::FResources* R = ResourcesToPrefetch[i];
                        UE_LOG(LogTemp, Display, TEXT("[NANITE-PUMP-PRE] %s | resClusters=%u/%u rootPages=%u totalPages=%d rtId=%u hash=0x%08x bulkBytes=%lld"),
                            *ResourceNames[i], R->NumResidentClusters, R->NumClusters, R->NumRootPages,
                            R->PageStreamingStates.Num(), R->RuntimeResourceID, R->PersistentHash, (long long)R->StreamablePages.GetBulkDataSize());
                    }
                }
                if (ExplicitPages.Num() > 0)
                {
                    TArray<uint32> RequestStream;
                    Nanite::FStreamingManager::PackRequestsToStream(ExplicitPages, RequestStream);
                    if (RequestStream.Num() > 0)
                    {
                        Nanite::GStreamingManager.RequestNanitePages(MoveTemp(RequestStream));
                    }
                }
                for (const Nanite::FResources* Res : ResourcesToPrefetch)
                {
                    if (Res->RuntimeResourceID != MAX_uint32)
                    {
                        Nanite::GStreamingManager.PrefetchResource(Res, 1);
                    }
                }
                FRDGBuilder GraphBuilder(RHICmdList);
                Nanite::GStreamingManager.BeginAsyncUpdate(GraphBuilder);
                Nanite::GStreamingManager.EndAsyncUpdate(GraphBuilder);
                GraphBuilder.Execute();
                RHICmdList.SubmitAndBlockUntilGPUIdle();
                if (Frame + 1 == SafeFrames)
                {
                    for (int32 i = 0; i < ResourcesToPrefetch.Num(); ++i)
                    {
                        const Nanite::FResources* R = ResourcesToPrefetch[i];
                        UE_LOG(LogTemp, Display, TEXT("[NANITE-PUMP-POST] %s | resClusters=%u/%u rootPages=%u totalPages=%d"),
                            *ResourceNames[i], R->NumResidentClusters, R->NumClusters, R->NumRootPages, R->PageStreamingStates.Num());
                    }
                }
            });
        FlushRenderingCommands();
        CaptureComp->CaptureScene();
        FlushRenderingCommands();
        if (Frame + 1 < SafeFrames)
        {
            FPlatformProcess::Sleep(0.03f);
        }
    }
#endif
}

bool UTemperateForestAuthoringLibrary::BuildFoliageStaticMeshLODs(
    UStaticMesh* Mesh,
    const TArray<float>& PercentTriangles,
    const TArray<float>& ScreenSizes,
    FVector BoundsExtension)
{
#if WITH_EDITOR
    if (!Mesh || PercentTriangles.Num() < 1 || PercentTriangles.Num() != ScreenSizes.Num())
    {
        return false;
    }
    const int32 NumLODs = FMath::Clamp(PercentTriangles.Num(), 1, 8);
    Mesh->Modify();
    Mesh->SetNumSourceModels(NumLODs);
    Mesh->SetAutoComputeLODScreenSize(false);
    for (int32 i = 0; i < NumLODs; ++i)
    {
        FStaticMeshSourceModel& Model = Mesh->GetSourceModel(i);
        Model.ScreenSize.Default = FMath::Clamp(ScreenSizes[i], 0.01f, 2.0f);
        Model.ReductionSettings.BaseLODModel = 0;
        Model.ReductionSettings.PercentTriangles = FMath::Clamp(PercentTriangles[i], 0.01f, 1.0f);
        Model.ReductionSettings.PercentVertices = 1.0f;
        Model.ReductionSettings.SilhouetteImportance = EMeshFeatureImportance::High;
        Model.ReductionSettings.TextureImportance = EMeshFeatureImportance::High;
        Model.ReductionSettings.ShadingImportance = EMeshFeatureImportance::Normal;
        Model.ReductionSettings.bKeepSymmetry = false;
        Model.ReductionSettings.bRecalculateNormals = false;
    }
    Mesh->SetPositiveBoundsExtension(BoundsExtension);
    Mesh->SetNegativeBoundsExtension(BoundsExtension);
    Mesh->Build(false);
    FStaticMeshCompilingManager::Get().FinishCompilation({ Mesh });
    Mesh->MarkPackageDirty();
    return Mesh->GetNumLODs() == NumLODs;
#else
    return false;
#endif
}
