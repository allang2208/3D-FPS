#include "MineMonsterDeathAuditCommandlet.h"

#include "BlueCrystalKnight.h"
#include "BlueCrystalOreSpider.h"
#include "BlueCrystalResearcher.h"
#include "BlueCrystalSeveredHand.h"
#include "BlindSupplicantMonster.h"
#include "BriarHoodMonster.h"
#include "CandleHuskMonster.h"
#include "CrystalCorruptedMiner.h"
#include "DemolisherMinerZombie.h"
#include "DrownedNunLord.h"
#include "FatZombie.h"
#include "FatZombieAnimInstance.h"
#include "ForemanZombie.h"
#include "ForestWolfMonster.h"
#include "FreshlyCorruptedResearcher.h"
#include "GantryWinchJuggernautBoss.h"
#include "HammerMinerZombie.h"
#include "HangingBellM09.h"
#include "HumanoidKnockdownComponent.h"
#include "HundredEyedSlagMonster.h"
#include "LanternHuskMonster.h"
#include "LanternMinerZombie.h"
#include "MagicCrystalConstructBoss.h"
#include "M14SoftBodyDeath.h"
#include "MinerZombie.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterRagdollPhysics.h"
#include "Mutant3.h"
#include "NurseZombie.h"
#include "SteleCantorLord.h"
#include "SupportBeamBrute.h"
#include "WitchRebuiltMonster.h"
#include "../Dungeons/HedgeMazeDungeonGenerator.h"
#include "Animation/AnimInstance.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "StaticMeshCompiler.h"
#endif
#include "Async/TaskGraphInterfaces.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Containers/Ticker.h"
#include "ContentStreaming.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CoreDelegates.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "RenderingThread.h"
#include "Tickable.h"
#include "UObject/UObjectGlobals.h"

namespace
{
struct FBoneProbe
{
    FName Pelvis;
    FName SpineTop;
    FName Head;
    FName FootL;
    FName FootR;
    FName HandR;
};

FBoneProbe ResolveProbe(const USkeletalMeshComponent* M)
{
    if (M && M->GetBoneIndex(TEXT("pelvis")) != INDEX_NONE)
    {
        const FName SpineTop = (M->GetBodyInstance(TEXT("spine_05")) != nullptr) ? FName(TEXT("spine_05"))
            : ((M->GetBoneIndex(TEXT("spine_03")) != INDEX_NONE) ? FName(TEXT("spine_03"))
            : ((M->GetBoneIndex(TEXT("spine_02")) != INDEX_NONE) ? FName(TEXT("spine_02")) : FName(TEXT("spine_01"))));
        const FName Head = (M->GetBoneIndex(TEXT("head")) != INDEX_NONE) ? FName(TEXT("head")) : SpineTop;
        const FName FootL = (M->GetBoneIndex(TEXT("foot_l")) != INDEX_NONE) ? FName(TEXT("foot_l"))
            : ((M->GetBoneIndex(TEXT("rear_toe_l")) != INDEX_NONE) ? FName(TEXT("rear_toe_l")) : FName(TEXT("pelvis")));
        const FName FootR = (M->GetBoneIndex(TEXT("foot_r")) != INDEX_NONE) ? FName(TEXT("foot_r"))
            : ((M->GetBoneIndex(TEXT("rear_toe_r")) != INDEX_NONE) ? FName(TEXT("rear_toe_r")) : FootL);
        const FName HandR = (M->GetBoneIndex(TEXT("hand_r")) != INDEX_NONE) ? FName(TEXT("hand_r")) : SpineTop;
        return { TEXT("pelvis"), SpineTop, Head, FootL, FootR, HandR };
    }
    return { TEXT("Hips"), TEXT("Spine"), TEXT("Head"), TEXT("LeftFoot"), TEXT("RightFoot"), TEXT("RightHand") };
}

void DumpPhysicsAssetForensics(const TCHAR* Label, const TCHAR* SkMeshPath)
{
    USkeletalMesh* SK = LoadObject<USkeletalMesh>(nullptr, SkMeshPath);
    if (!SK)
    {
        UE_LOG(LogTemp, Warning, TEXT("[DeathAudit][PA] %s MISSING SK: %s"), Label, SkMeshPath);
        return;
    }
    const UPhysicsAsset* PA = SK->GetPhysicsAsset();
    if (!PA)
    {
        UE_LOG(LogTemp, Warning, TEXT("[DeathAudit][PA] %s NO PA on %s (cloth=%d)"),
            Label, *SK->GetName(), SK->GetMeshClothingAssets().Num());
        return;
    }

    int32 KinCount = 0, DefCount = 0, SimCount = 0, ZeroShapeCount = 0;
    TArray<FString> KinBones;
    TArray<FString> RootJoints;
    for (const USkeletalBodySetup* B : PA->SkeletalBodySetups)
    {
        if (!B) continue;
        if (B->PhysicsType == PhysType_Kinematic) { ++KinCount; KinBones.Add(B->BoneName.ToString()); }
        else if (B->PhysicsType == PhysType_Simulated) ++SimCount;
        else ++DefCount;
        if (B->AggGeom.GetElementCount() == 0) ++ZeroShapeCount;
    }
    for (const UPhysicsConstraintTemplate* J : PA->ConstraintSetup)
    {
        if (!J) continue;
        const FString B1 = J->DefaultInstance.ConstraintBone1.ToString();
        const FString B2 = J->DefaultInstance.ConstraintBone2.ToString();
        if (B1.ToLower().Contains(TEXT("root")) || B2.ToLower().Contains(TEXT("root")))
        {
            RootJoints.Add(FString::Printf(TEXT("%s<->%s"), *B1, *B2));
        }
    }

    UE_LOG(LogTemp, Display,
        TEXT("[DeathAudit][PA] %s | PA=%s | bones=%d | bodies=%d(def=%d,kin=%d,sim=%d,zeroShape=%d) | joints=%d | cloth=%d | kinBones=[%s] | rootJoints=[%s]"),
        Label, *PA->GetName(), SK->GetRefSkeleton().GetNum(), PA->SkeletalBodySetups.Num(), DefCount, KinCount, SimCount, ZeroShapeCount,
        PA->ConstraintSetup.Num(), SK->GetMeshClothingAssets().Num(),
        *FString::Join(KinBones, TEXT(",")), *FString::Join(RootJoints, TEXT(",")));
}

float ComputeSnapVsRenderErrorCM(USkeletalMeshComponent* M, const FPoseSnapshot& Snap, const FBoneProbe& P)
{
    if (!M || !M->GetSkeletalMeshAsset() || !Snap.bIsValid) return 999.f;
    const FReferenceSkeleton& Ref = M->GetSkeletalMeshAsset()->GetRefSkeleton();
    TArray<FTransform> World;
    World.SetNum(Snap.LocalTransforms.Num());
    for (int32 i = 0; i < Snap.LocalTransforms.Num(); ++i)
    {
        const int32 Par = (i < Ref.GetNum()) ? Ref.GetParentIndex(i) : INDEX_NONE;
        const FTransform ParW = (Par == INDEX_NONE || !World.IsValidIndex(Par)) ? M->GetComponentTransform() : World[Par];
        World[i] = Snap.LocalTransforms[i] * ParW;
    }
    float MaxErr = 0.f;
    for (FName Bone : { P.Pelvis, P.SpineTop, P.Head, P.FootL, P.FootR, P.HandR })
    {
        const int32 Idx = Snap.BoneNames.Find(Bone);
        if (!World.IsValidIndex(Idx)) continue;
        const float Err = static_cast<float>(FVector::Distance(World[Idx].GetLocation(), M->GetSocketLocation(Bone)));
        MaxErr = FMath::Max(MaxErr, Err);
    }
    return MaxErr;
}

struct FAnatomicalMetrics
{
    float SpineBendDeg = 0.f;
    float MaxJointStretchCM = 0.f;
};

FAnatomicalMetrics MeasureAnatomicalMetrics(USkeletalMeshComponent* M)
{
    FAnatomicalMetrics Out;
    if (!M || !M->GetSkeletalMeshAsset()) return Out;
    const FReferenceSkeleton& Ref = M->GetSkeletalMeshAsset()->GetRefSkeleton();
    const FVector Scale = M->GetComponentScale().GetAbs();
    const float ScaleMag = static_cast<float>(Scale.GetMax());

    // 1) Measure max parent-child joint separation vs reference skeleton bone lengths on simulated anatomical bones.
    TArray<FTransform> RefCS = Ref.GetRefBonePose();
    for (int32 i = 0; i < RefCS.Num(); ++i)
        if (Ref.GetParentIndex(i) >= 0) RefCS[i] = RefCS[i] * RefCS[Ref.GetParentIndex(i)];

    if (const UPhysicsAsset* PA = M->GetPhysicsAsset())
    {
        for (const UPhysicsConstraintTemplate* CT : PA->ConstraintSetup)
        {
            if (!CT) continue;
            const FName Child = CT->DefaultInstance.ConstraintBone1;
            const FName Parent = CT->DefaultInstance.ConstraintBone2;
            const FString PLower = Parent.ToString().ToLower();
            if (PLower.Contains(TEXT("root"))) continue;
            const int32 Ci = Ref.FindBoneIndex(Child);
            const int32 Pi = Ref.FindBoneIndex(Parent);
            if (Ci == INDEX_NONE || Pi == INDEX_NONE) continue;
            const float RefDist = static_cast<float>(FVector::Distance(RefCS[Ci].GetLocation(), RefCS[Pi].GetLocation())) * ScaleMag;
            const float CurDist = static_cast<float>(FVector::Distance(
                MonsterRagdollPhysics::BoneWorldTransform(M, Child).GetLocation(),
                MonsterRagdollPhysics::BoneWorldTransform(M, Parent).GetLocation()));
            Out.MaxJointStretchCM = FMath::Max(Out.MaxJointStretchCM, FMath::Abs(CurDist - RefDist));
        }
    }

    // 2) Measure cumulative torso curvature across Hips -> Spine02 -> Spine01 -> Spine (or pelvis -> spine_01..03).
    TArray<FName, TInlineAllocator<5>> SpineChain;
    if (M->GetBoneIndex(TEXT("Hips")) != INDEX_NONE && M->GetBoneIndex(TEXT("Spine02")) != INDEX_NONE)
    {
        for (FName B : { FName(TEXT("Hips")), FName(TEXT("Spine02")), FName(TEXT("Spine01")), FName(TEXT("Spine")), FName(TEXT("neck")) })
            if (M->GetBoneIndex(B) != INDEX_NONE) SpineChain.Add(B);
    }
    else if (M->GetBoneIndex(TEXT("pelvis")) != INDEX_NONE)
    {
        for (FName B : { FName(TEXT("pelvis")), FName(TEXT("spine_01")), FName(TEXT("spine_02")), FName(TEXT("spine_03")), FName(TEXT("neck_01")) })
            if (M->GetBoneIndex(B) != INDEX_NONE) SpineChain.Add(B);
    }
    for (int32 i = 1; i + 1 < SpineChain.Num(); ++i)
    {
        const FVector A = MonsterRagdollPhysics::BoneWorldTransform(M, SpineChain[i - 1]).GetLocation();
        const FVector B = MonsterRagdollPhysics::BoneWorldTransform(M, SpineChain[i]).GetLocation();
        const FVector C = MonsterRagdollPhysics::BoneWorldTransform(M, SpineChain[i + 1]).GetLocation();
        const FVector V1 = (B - A).GetSafeNormal();
        const FVector V2 = (C - B).GetSafeNormal();
        if (!V1.IsNearlyZero() && !V2.IsNearlyZero())
        {
            Out.SpineBendDeg += FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(static_cast<float>(FVector::DotProduct(V1, V2)), -1.f, 1.f)));
        }
    }
    return Out;
}

#if WITH_EDITOR
constexpr int32 RagdollShotW = 960;
constexpr int32 RagdollShotH = 640;

bool CaptureRagdollFrame(USceneCaptureComponent2D* Cam, const FVector& Eye, const FVector& Target, float FOV, const FString& OutPng)
{
    if (!Cam || !Cam->TextureTarget) return false;
    Cam->SetWorldLocationAndRotation(Eye, (Target - Eye).Rotation());
    Cam->FOVAngle = FOV;
    Cam->GetWorld()->SendAllEndOfFrameUpdates();
    Cam->CaptureScene();
    FlushRenderingCommands();
    TArray<FColor> Pixels;
    if (!Cam->TextureTarget->GameThread_GetRenderTargetResource()->ReadPixels(Pixels)) return false;
    for (FColor& Px : Pixels) Px.A = 255;
    TArray64<uint8> PngBytes;
    FImageUtils::PNGCompressImageArray(RagdollShotW, RagdollShotH, Pixels, PngBytes);
    return FFileHelper::SaveArrayToFile(PngBytes, *OutPng);
}

struct FRagdollShowcaseSpec
{
    const TCHAR* Name;
    UClass* MonsterClass;
    int32 MuscleDecayMode; // 0=Legacy Before, 1=Scheme C After
    FName PointHitBone;    // NAME_None = radial/default ApplyDamage
    FVector ShotDir;
    bool bDropHelmetFirst;
    bool bFullSequence;
};

FString RunD3D12RagdollShowcase(const FRagdollShowcaseSpec& Spec, const FString& OutDir)
{
    if (auto* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Monster.RagdollMuscleDecay")))
        CVar->Set(Spec.MuscleDecayMode, ECVF_SetByCode);

    TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
    GI->InitializeStandalone(Spec.Name);
    UWorld* World = GI->GetWorld();
    if (!World)
    {
        GI->Shutdown();
        return FString();
    }

    World->InitializeActorsForPlay(FURL());
    World->GetWorldSettings()->NotifyBeginPlay();
    World->BeginPlay();

    // Clean studio floor (visible + physical Box collision top at Z=0) + 3-point lighting.
    AActor* Stage = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator);
    UBoxComponent* FloorCol = NewObject<UBoxComponent>(Stage);
    Stage->SetRootComponent(FloorCol);
    Stage->AddInstanceComponent(FloorCol);
    FloorCol->SetMobility(EComponentMobility::Static);
    FloorCol->SetBoxExtent(FVector(2500.f, 2500.f, 50.f));
    FloorCol->SetCollisionProfileName(TEXT("BlockAll"));
    FloorCol->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    FloorCol->SetWorldLocation(FVector(0.f, 0.f, -50.f));
    FloorCol->RegisterComponent();

    if (UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")))
    {
        UStaticMeshComponent* VisFloor = NewObject<UStaticMeshComponent>(Stage);
        Stage->AddInstanceComponent(VisFloor);
        VisFloor->SetMobility(EComponentMobility::Static);
        VisFloor->SetStaticMesh(PlaneMesh);
        VisFloor->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        VisFloor->SetWorldLocation(FVector(0.f, 0.f, 0.f));
        VisFloor->SetWorldScale3D(FVector(25.f, 25.f, 1.f));
        if (UMaterialInterface* FloorMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineMaterials/WorldGridMaterial.WorldGridMaterial")))
            VisFloor->SetMaterial(0, FloorMat);
        VisFloor->RegisterComponent();
    }

    auto* Sky = NewObject<USkyLightComponent>(Stage);
    Stage->AddInstanceComponent(Sky);
    Sky->SetMobility(EComponentMobility::Movable);
    Sky->SourceType = SLS_SpecifiedCubemap;
    if (UTextureCube* Cube = LoadObject<UTextureCube>(nullptr, TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")))
        Sky->SetCubemap(Cube);
    Sky->SetIntensity(0.85f);
    Sky->RegisterComponent();
    USkyLightComponent::UpdateSkyCaptureContents(World);

    auto* Key = NewObject<UDirectionalLightComponent>(Stage);
    Stage->AddInstanceComponent(Key);
    Key->SetMobility(EComponentMobility::Movable);
    Key->SetIntensity(3.2f);
    Key->SetLightColor(FLinearColor(1.f, 0.96f, 0.90f));
    Key->SetWorldRotation(FRotator(-48.f, -130.f, 0.f));
    Key->RegisterComponent();

    auto* Rim = NewObject<UPointLightComponent>(Stage);
    Stage->AddInstanceComponent(Rim);
    Rim->SetMobility(EComponentMobility::Movable);
    Rim->SetCastShadows(false);
    Rim->SetAttenuationRadius(1200.f);
    Rim->SetIntensity(18000.f);
    Rim->SetLightColor(FLinearColor(0.65f, 0.80f, 1.f));
    Rim->SetWorldLocation(FVector(-260.f, 220.f, 240.f));
    Rim->RegisterComponent();

    auto* Cam = NewObject<USceneCaptureComponent2D>(Stage);
    Stage->AddInstanceComponent(Cam);
    Cam->bCaptureEveryFrame = false;
    Cam->bCaptureOnMovement = false;
    Cam->bAlwaysPersistRenderingState = true;
    Cam->CaptureSource = SCS_FinalColorLDR;
    Cam->ShowFlags.SetMotionBlur(false);
    Cam->ShowFlags.SetTemporalAA(false);
    Cam->ShowFlags.SetAtmosphere(false);
    Cam->ShowFlags.SetFog(false);
    Cam->PostProcessSettings.bOverride_AutoExposureMethod = true;
    Cam->PostProcessSettings.AutoExposureMethod = AEM_Manual;
    Cam->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
    Cam->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
    Cam->PostProcessSettings.bOverride_AutoExposureBias = true;
    Cam->PostProcessSettings.AutoExposureBias = 0.0f;
    auto* RT = NewObject<UTextureRenderTarget2D>(Cam);
    RT->InitCustomFormat(RagdollShotW, RagdollShotH, PF_B8G8R8A8, false);
    RT->UpdateResourceImmediate(true);
    Cam->TextureTarget = RT;
    Cam->RegisterComponent();

    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    ACharacter* Mob = World->SpawnActor<ACharacter>(Spec.MonsterClass, FVector(0.f, 0.f, 115.f), FRotator::ZeroRotator, SP);
    if (Mob && !Mob->HasActorBegunPlay()) Mob->DispatchBeginPlay();
    if (auto* Miner = Cast<AMinerZombie>(Mob))
    {
        // Pin DeathVariants to DeathClip[0] so Legacy Before vs Scheme C After are 100% apples-to-apples deterministic!
        if (Miner->DeathClip)
        {
            Miner->DeathVariants.Reset();
            Miner->DeathVariants.Add(Miner->DeathClip);
        }
        if (Spec.bDropHelmetFirst)
            Miner->bHelmetBlocksFirstHeadshot = false;
    }

    USkeletalMeshComponent* M = Mob ? Mob->GetMesh() : nullptr;
    // Flush async shader & material compilation + stream full-res mips so D3D12 showcase frames render crisp PBR materials.
    FAssetCompilingManager::Get().FinishAllCompilation();
    if (M) M->PrestreamTextures(30.f, true);
    IStreamingManager::Get().StreamAllResources(2.0f);
    const float HalfH = (Mob && Mob->GetCapsuleComponent()) ? Mob->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 92.f;
    if (Mob) Mob->SetActorLocation(FVector(0.f, 0.f, HalfH + 2.f), false, nullptr, ETeleportType::TeleportPhysics);

    constexpr float Dt = 1.f / 60.f;
    for (int32 F = 0; F < 35; ++F)
    {
        ++GFrameCounter;
        FlushAsyncLoading();
        FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
        FTSTicker::GetCoreTicker().Tick(Dt);
        FTickableGameObject::TickObjects(World, LEVELTICK_All, false, Dt);
        // Required so FStreamableManager delivers async load completion callbacks (e.g. ADrownedNunLord::AssetsReady).
        FTickableGameObject::TickObjects(nullptr, LEVELTICK_All, false, Dt);
        if (GWorld && GWorld != World) GWorld->GetTimerManager().Tick(Dt);
        World->Tick(LEVELTICK_All, Dt);
        FCoreDelegates::OnEndFrame.Broadcast();
    }
    if (M)
    {
        FAssetCompilingManager::Get().FinishAllCompilation();
        M->PrestreamTextures(30.f, true);
        IStreamingManager::Get().StreamAllResources(2.0f);
    }

    if (Mob)
    {
        if (!Spec.PointHitBone.IsNone())
        {
            FHitResult Hit;
            Hit.BoneName = Spec.PointHitBone;
            Hit.ImpactPoint = M ? M->GetSocketLocation(Spec.PointHitBone) : Mob->GetActorLocation();
            Hit.bBlockingHit = true;
            UGameplayStatics::ApplyPointDamage(Mob, 999999.f, Spec.ShotDir.GetSafeNormal(), Hit, nullptr, nullptr, nullptr);
        }
        else
        {
            UGameplayStatics::ApplyDamage(Mob, 999999.f, nullptr, nullptr, nullptr);
        }
    }

    const FBoneProbe P = ResolveProbe(M);
    const bool bLarge = Spec.MonsterClass == AForemanZombie::StaticClass() || Spec.MonsterClass == ASupportBeamBrute::StaticClass();
    const bool bTallHusk = Spec.MonsterClass && Spec.MonsterClass->IsChildOf<ALanternHuskMonster>();
    const bool bForestWolf = Spec.MonsterClass && Spec.MonsterClass->IsChildOf<AForestWolfMonster>();
    const float CamDist = bLarge ? 320.f : (bTallHusk ? 280.f : (bForestWolf ? 215.f : 235.f));

    TArray<float> CaptureOffsets;
    if (bForestWolf) CaptureOffsets = { 0.02f, 0.35f, 0.85f, 1.50f };
    else if (Spec.bFullSequence) CaptureOffsets = { 0.02f, 0.25f, 0.55f, 1.05f };
    else CaptureOffsets = { 0.30f, 0.75f };
    TArray<bool> CapturedOffset;
    CapturedOffset.Init(false, CaptureOffsets.Num());
    bool bCapturedLeadA = false, bCapturedLeadB = false;

    bool bEverSim = false, bEverFroze = false, bPrevSim = false, bUsedSoftBody = false;
    float SimStartSec = -1.f, FreezeTimeSec = -1.f, MaxFreezeJumpCM = 0.f, MaxSpinePeakDeg = 0.f, MaxStretchPeakCM = 0.f;
    float SoftBoundsMinZ = 999.f, SoftBoundsMaxZ = -999.f;
    FVector PrevPelvis = FVector::ZeroVector, PrevHead = FVector::ZeroVector;
    int32 PostFreezeFrames = 0;

    for (int32 F = 1; F <= 660; ++F)
    {
        ++GFrameCounter;
        FApp::SetDeltaTime(Dt);
        World->Tick(LEVELTICK_All, Dt);
        if (!IsValid(Mob) || !IsValid(M)) break;

        const float ElapsedSec = F * Dt;
        UM14SoftBodyDeathComponent* SoftComp = Mob->FindComponentByClass<UM14SoftBodyDeathComponent>();
        UMonsterCorpsePoseableMeshComponent* SoftDisp = SoftComp ? SoftComp->GetDisplayMesh() : nullptr;

        // Capture ForestWolf rhythmic lead-in beats (0.32s pain gasp, 0.84s gravity crash) before M14SoftBodyDeath takeover!
        if (bForestWolf && (!SoftComp || !SoftComp->IsActive()))
        {
            const FVector LivePel = M->GetSocketLocation(P.Pelvis);
            if (!bCapturedLeadA && ElapsedSec >= 0.32f)
            {
                bCapturedLeadA = true;
                const FVector Focus(LivePel.X + 8.f, LivePel.Y, 44.f);
                CaptureRagdollFrame(Cam, Focus + FVector(CamDist * 0.55f, CamDist * 0.88f, CamDist * 0.38f), Focus, 42.f,
                    OutDir / FString::Printf(TEXT("%s_Lead_032.png"), Spec.Name));
            }
            if (!bCapturedLeadB && ElapsedSec >= 0.84f)
            {
                bCapturedLeadB = true;
                const FVector Focus(LivePel.X + 8.f, LivePel.Y - 12.f, 28.f);
                CaptureRagdollFrame(Cam, Focus + FVector(CamDist * 0.55f, CamDist * 0.88f, CamDist * 0.38f), Focus, 42.f,
                    OutDir / FString::Printf(TEXT("%s_Lead_084.png"), Spec.Name));
            }
        }

        int32 SimBodies = 0;
        for (const FBodyInstance* B : M->Bodies)
            if (B && B->IsValidBodyInstance() && B->IsInstanceSimulatingPhysics()) ++SimBodies;
        const bool bSoftActive = SoftComp && SoftComp->IsActive();
        if (bSoftActive) bUsedSoftBody = true;
        const bool bNowSim = bSoftActive ? (!SoftComp->IsSettled()) : (SimBodies > 0);
        if (bNowSim && !bEverSim) { bEverSim = true; SimStartSec = ElapsedSec; }

        FVector PelvisLoc = bNowSim && !bSoftActive ? MonsterRagdollPhysics::BoneWorldTransform(M, P.Pelvis).GetLocation() : M->GetSocketLocation(P.Pelvis);
        FVector HeadLoc   = bNowSim && !bSoftActive ? MonsterRagdollPhysics::BoneWorldTransform(M, P.Head).GetLocation()   : M->GetSocketLocation(P.Head);
        if (bSoftActive && SoftDisp)
        {
            const FBoxSphereBounds SB = SoftDisp->Bounds;
            PelvisLoc = SB.Origin;
            HeadLoc = FVector(SB.Origin.X + SB.BoxExtent.X * 0.5f, SB.Origin.Y, SB.Origin.Z);
            SoftBoundsMinZ = float(SB.Origin.Z - SB.BoxExtent.Z);
            SoftBoundsMaxZ = float(SB.Origin.Z + SB.BoxExtent.Z);
        }

        if (bNowSim)
        {
            if (!bSoftActive)
            {
                const FAnatomicalMetrics AM = MeasureAnatomicalMetrics(M);
                MaxSpinePeakDeg = FMath::Max(MaxSpinePeakDeg, AM.SpineBendDeg);
                MaxStretchPeakCM = FMath::Max(MaxStretchPeakCM, AM.MaxJointStretchCM);
            }

            const float SinceSim = ElapsedSec - SimStartSec;
            for (int32 idx = 0; idx < CaptureOffsets.Num(); ++idx)
            {
                if (!CapturedOffset[idx] && SinceSim >= CaptureOffsets[idx])
                {
                    CapturedOffset[idx] = true;
                    const FVector Focus = bSoftActive
                        ? FVector(PelvisLoc.X, PelvisLoc.Y, FMath::Max(18.0, PelvisLoc.Z))
                        : FVector(PelvisLoc.X, PelvisLoc.Y, FMath::Max(32.0, PelvisLoc.Z * 0.65 + 18.0));
                    const FVector Eye = Focus + FVector(CamDist * 0.52f, CamDist * 0.90f, CamDist * 0.42f);
                    const FString PngPath = OutDir / FString::Printf(TEXT("%s_t%03d.png"), Spec.Name, FMath::RoundToInt(CaptureOffsets[idx] * 100.f));
                    CaptureRagdollFrame(Cam, Eye, Focus, 42.f, PngPath);
                }
            }
        }

        if (bPrevSim && !bNowSim)
        {
            bEverFroze = true;
            FreezeTimeSec = ElapsedSec;
            MaxFreezeJumpCM = FMath::Max(float(FMath::Abs(PelvisLoc.Z - PrevPelvis.Z)), float(FMath::Abs(HeadLoc.Z - PrevHead.Z)));
        }
        PrevPelvis = PelvisLoc; PrevHead = HeadLoc; bPrevSim = bNowSim;

        if (bEverFroze && ++PostFreezeFrames == (Mob && Mob->IsA<ADrownedNunLord>() ? 105 : 55))
        {
            const FVector Center = (bUsedSoftBody && SoftDisp)
                ? SoftDisp->Bounds.Origin
                : (M->GetSocketLocation(P.Pelvis) + M->GetSocketLocation(P.SpineTop) + M->GetSocketLocation(P.Head)) / 3.0;
            const FVector FocusSide = FVector(Center.X, Center.Y, bUsedSoftBody ? 16.0 : 18.0);
            const float FrozenDist = bTallHusk ? 315.f : CamDist;
            CaptureRagdollFrame(Cam, FocusSide + FVector(FrozenDist * 0.48f, FrozenDist * 0.90f, FrozenDist * 0.36f), FocusSide, 42.f,
                OutDir / FString::Printf(TEXT("%s_Frozen_Side.png"), Spec.Name));
            if (bForestWolf || (Mob && Mob->IsA<ADrownedNunLord>()))
            {
                // Low Z=0 ground-contact close-up from front-right open side!
                CaptureRagdollFrame(Cam, FocusSide + FVector(FrozenDist * 0.68f, FrozenDist * 0.44f, 18.f), FocusSide + FVector(6.f, 0.f, 4.f), 40.f,
                    OutDir / FString::Printf(TEXT("%s_Frozen_Low.png"), Spec.Name));
            }
            if (Mob && Mob->IsA<ADrownedNunLord>())
            {
                // Opposite rear-left 3/4 view to inspect train_03, back skirt, and mantle/veil floor drape!
                CaptureRagdollFrame(Cam, FocusSide + FVector(-FrozenDist * 0.52f, -FrozenDist * 0.85f, FrozenDist * 0.36f), FocusSide, 42.f,
                    OutDir / FString::Printf(TEXT("%s_Frozen_Back.png"), Spec.Name));
            }
            CaptureRagdollFrame(Cam, FocusSide + FVector(0.f, 45.f, FrozenDist * 1.15f), FocusSide, 44.f,
                OutDir / FString::Printf(TEXT("%s_Frozen_Top.png"), Spec.Name));
            if (Mob && Mob->IsA<ADrownedNunLord>() && M)
            {
                UE_LOG(LogTemp, Warning,
                    TEXT("[DeathAudit][DROWNEDNUN_CLOTH] blend=%.2f suspended=%d inst=%d simData=%d forcedLOD=%d predLOD=%d maxDistScale=%.2f meshTick=%d spine3=%.1f skirtL=%.1f skirtR=%.1f train3=%.1f veil3=%.1f mantle2=%.1f sleeveL=%.1f sleeveR=%.1f"),
                    M->ClothBlendWeight, M->IsClothingSimulationSuspended() ? 1 : 0, M->GetClothingSimulationInstances().Num(),
                    M->GetCurrentClothingData_AnyThread().Num(),
                    M->GetForcedLOD(), M->GetPredictedLODLevel(), M->GetClothMaxDistanceScale(), M->IsComponentTickEnabled() ? 1 : 0,
                    M->GetSocketLocation(TEXT("spine_03")).Z,
                    M->GetSocketLocation(TEXT("skirt_02_l")).Z, M->GetSocketLocation(TEXT("skirt_02_r")).Z,
                    M->GetSocketLocation(TEXT("train_03")).Z, M->GetSocketLocation(TEXT("veil_03")).Z,
                    M->GetSocketLocation(TEXT("mantle_02")).Z, M->GetSocketLocation(TEXT("sleeve_03_l")).Z,
                    M->GetSocketLocation(TEXT("sleeve_03_r")).Z);
            }
            if (Mob)
            {
                TArray<UStaticMeshComponent*> Props;
                Mob->GetComponents<UStaticMeshComponent>(Props);
                for (const UStaticMeshComponent* Prop : Props)
                {
                    if (!Prop || !Prop->GetStaticMesh()) continue;
                    const FBoxSphereBounds B = Prop->Bounds;
                    const UBodySetup* BS = Prop->GetStaticMesh()->GetBodySetup();
                    const int32 SimpleCnt = BS ? BS->AggGeom.GetElementCount() : -1;
                    UE_LOG(LogTemp, Warning,
                        TEXT("[DeathAudit][DROP_PROP] %s comp=%s mesh=%s vis=%d reg=%d sim=%d simpleColl=%d loc=(%.1f,%.1f,%.1f) boundsMinZ=%.1f boundsMaxZ=%.1f"),
                        Spec.Name, *Prop->GetName(), *Prop->GetStaticMesh()->GetName(),
                        Prop->IsVisible() ? 1 : 0, Prop->IsRegistered() ? 1 : 0, Prop->IsSimulatingPhysics() ? 1 : 0,
                        SimpleCnt,
                        Prop->GetComponentLocation().X, Prop->GetComponentLocation().Y, Prop->GetComponentLocation().Z,
                        B.Origin.Z - B.BoxExtent.Z, B.Origin.Z + B.BoxExtent.Z);
                }
            }
            break;
        }
    }

    const FAnatomicalMetrics FinalAM = MeasureAnatomicalMetrics(M);
    const float SettleDur = (bEverSim && bEverFroze) ? (FreezeTimeSec - SimStartSec) : -1.f;
    const bool bActorTick = Mob ? Mob->IsActorTickEnabled() : false;
    const bool bMeshTick = M ? M->IsComponentTickEnabled() : false;
    const UMonsterCorpseRagdollComponent* RagComp = Mob ? Mob->FindComponentByClass<UMonsterCorpseRagdollComponent>() : nullptr;
    const bool bRagTick = RagComp ? RagComp->IsComponentTickEnabled() : false;
    const FVector RP = M ? M->GetSocketLocation(P.Pelvis) : FVector::ZeroVector;
    const FVector RH = M ? M->GetSocketLocation(P.Head) : FVector::ZeroVector;

    const FString Summary = FString::Printf(
        TEXT("{\"name\":\"%s\",\"mode\":%d,\"softBody\":%d,\"simStart\":%.2f,\"frozeAt\":%.2f,\"settleSec\":%.2f,\"softMinZ\":%.1f,\"softMaxZ\":%.1f,\"spinePeakDeg\":%.1f,\"spineFinalDeg\":%.1f,\"stretchPeakCm\":%.2f,\"stretchFinalCm\":%.2f,\"freezeJumpCm\":%.2f,\"pelvisZ\":%.1f,\"headZ\":%.1f,\"postFreezeTick\":%d}"),
        Spec.Name, Spec.MuscleDecayMode, bUsedSoftBody ? 1 : 0, SimStartSec, FreezeTimeSec, SettleDur,
        SoftBoundsMinZ, SoftBoundsMaxZ,
        MaxSpinePeakDeg, FinalAM.SpineBendDeg, MaxStretchPeakCM, FinalAM.MaxJointStretchCM,
        MaxFreezeJumpCM, RP.Z, RH.Z, (bActorTick || bMeshTick || bRagTick) ? 1 : 0);
    UE_LOG(LogTemp, Warning, TEXT("[DeathAudit][SHOWCASE] %s"), *Summary);

    FlushRenderingCommands();
    if (IsValid(Mob)) Mob->Destroy();
    if (IsValid(Stage)) Stage->Destroy();
    if (World->HasBegunPlay()) World->EndPlay(EEndPlayReason::Quit);
    FlushRenderingCommands();
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
    GI->Shutdown();
    GI.Reset();
    return Summary;
}
#endif

bool RunLiveDeathCase(
    const TCHAR* CaseName,
    UClass* MonsterClass,
    bool bThinFloor,
    bool bKnightPhase2,
    bool bKnightEnableClothBeforeDeath)
{
    const auto Settings = UWorld::InitializationValues()
        .AllowAudioPlayback(false)
        .CreatePhysicsScene(true)
        .RequiresHitProxies(false)
        .CreateNavigation(false)
        .CreateAISystem(false)
        .ShouldSimulatePhysics(true)
        .SetTransactional(false);

    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, FName(CaseName), nullptr, true, ERHIFeatureLevel::Num, &Settings);
    if (!World)
    {
        UE_LOG(LogTemp, Error, TEXT("[DeathAudit][SIM] %s FAILED CreateWorld"), CaseName);
        return false;
    }

    FWorldContext& Ctx = GEngine->CreateNewWorldContext(EWorldType::Game);
    UGameInstance* GI = NewObject<UGameInstance>(GEngine);
    GI->AddToRoot();
    Ctx.OwningGameInstance = GI;
    World->SetGameInstance(GI);
    Ctx.SetCurrentWorld(World);

    World->InitializeActorsForPlay(FURL());
    World->BeginPlay();

    // Floor with top surface at Z = 0.0 (12 cm thin slab or 100 cm thick slab)
    const float HalfThick = bThinFloor ? 6.f : 50.f;
    AActor* Floor = World->SpawnActor<AActor>(AActor::StaticClass(), FVector(0.f, 0.f, -HalfThick), FRotator::ZeroRotator);
    UBoxComponent* FloorBox = NewObject<UBoxComponent>(Floor);
    Floor->SetRootComponent(FloorBox);
    Floor->AddInstanceComponent(FloorBox);
    FloorBox->SetMobility(EComponentMobility::Static);
    FloorBox->SetBoxExtent(FVector(3000.f, 3000.f, HalfThick));
    FloorBox->SetCollisionProfileName(TEXT("BlockAll"));
    FloorBox->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    FloorBox->SetWorldLocation(FVector(0.f, 0.f, -HalfThick));
    FloorBox->RegisterComponent();

    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    ACharacter* Mob = World->SpawnActor<ACharacter>(MonsterClass, FVector(0.f, 0.f, 115.f), FRotator::ZeroRotator, SP);
    if (Mob && !Mob->HasActorBegunPlay())
    {
        Mob->DispatchBeginPlay();
    }

    if (!Mob || !Mob->GetMesh())
    {
        UE_LOG(LogTemp, Error, TEXT("[DeathAudit][SIM] %s FAILED Spawn"), CaseName);
        if (IsValid(Floor)) Floor->Destroy();
        World->DestroyWorld(false);
        GEngine->DestroyWorldContext(World);
        GI->RemoveFromRoot();
        return false;
    }

    // NOTE: Do NOT override bEnableUpdateRateOptimizations or VisibilityBasedAnimTickOption!
    // Run every monster under its EXACT real gameplay defaults (including URO=true / OnlyTickPoseWhenRendered!).
    USkeletalMeshComponent* M = Mob->GetMesh();
    const float HalfH = Mob->GetCapsuleComponent() ? Mob->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 96.f;
    Mob->SetActorLocation(FVector(0.f, 0.f, HalfH + 2.f), false, nullptr, ETeleportType::TeleportPhysics);

    if (bKnightEnableClothBeforeDeath)
    {
        M->bDisableClothSimulation = false;
        M->SetForcedLOD(1);
        M->ClothBlendWeight = 1.0f;
        M->ResumeClothingSimulation();
        M->ForceClothNextUpdateTeleportAndReset();
    }

    constexpr float Dt = 1.f / 60.f;
    for (int32 F = 0; F < 35; ++F)
    {
        ++GFrameCounter;
        FlushAsyncLoading();
        FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
        FTSTicker::GetCoreTicker().Tick(Dt);
        FTickableGameObject::TickObjects(World, LEVELTICK_All, false, Dt);
        // Required so FStreamableManager delivers async load completion callbacks (e.g. ADrownedNunLord::AssetsReady).
        FTickableGameObject::TickObjects(nullptr, LEVELTICK_All, false, Dt);
        if (GWorld && GWorld != World) GWorld->GetTimerManager().Tick(Dt);
        World->Tick(LEVELTICK_All, Dt);
        FCoreDelegates::OnEndFrame.Broadcast();
    }
    if (M)
    {
        FAssetCompilingManager::Get().FinishAllCompilation();
        M->PrestreamTextures(30.f, true);
        IStreamingManager::Get().StreamAllResources(2.0f);
    }

    if (auto* Knight = Cast<ABlueCrystalKnight>(Mob))
    {
        if (bKnightPhase2)
            Knight->TriggerHybridDeathPhase2Immediate();
        else
            Knight->TriggerHybridDeathRagdollImmediate();
    }
    else if (auto* Jugg = Cast<AGantryWinchJuggernautBoss>(Mob))
    {
        UGameplayStatics::ApplyDamage(Jugg, 999999.f, nullptr, nullptr, nullptr);
    }
    else
    {
        UGameplayStatics::ApplyDamage(Mob, 999999.f, nullptr, nullptr, nullptr);
    }

    const FBoneProbe P = ResolveProbe(M);
    bool bEverSimulated = false;
    bool bEverFroze = false;
    int32 MaxSimBodies = 0;
    float MaxFreezeJumpCM = 0.f;
    float FinalSnapErrCM = 0.f;
    float SimStartSec = -1.f;
    float FreezeTimeSec = -1.f;
    int32 PostFreezeFrames = 0;

    bool bPrevSim = false;
    FVector PrevPelvis = FVector::ZeroVector, PrevSpine = FVector::ZeroVector, PrevHead = FVector::ZeroVector;
    FVector PrevFootL = FVector::ZeroVector, PrevFootR = FVector::ZeroVector, PrevHandR = FVector::ZeroVector;

    // Simulate up to 10.0 seconds (600 frames) so even monsters with multi-second death clips before ragdoll
    // handoff (e.g. BlindSupplicant) complete collapse + freeze, plus 1.0s post-freeze stability check.
    for (int32 F = 1; F <= 600; ++F)
    {
        ++GFrameCounter;
        World->Tick(LEVELTICK_All, Dt);
        if (!IsValid(Mob) || !IsValid(M)) break;

        int32 SimBodies = 0;
        for (const FBodyInstance* B : M->Bodies)
        {
            if (B && B->IsValidBodyInstance() && B->IsInstanceSimulatingPhysics()) ++SimBodies;
        }
        if (SimBodies > 0 && !bEverSimulated)
        {
            bEverSimulated = true;
            SimStartSec = F * Dt;
        }
        MaxSimBodies = FMath::Max(MaxSimBodies, SimBodies);

        const bool bNowSim = (SimBodies > 0);
        const FVector CurPelvis = bNowSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.Pelvis).GetLocation()   : M->GetSocketLocation(P.Pelvis);
        const FVector CurSpine  = bNowSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.SpineTop).GetLocation() : M->GetSocketLocation(P.SpineTop);
        const FVector CurHead   = bNowSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.Head).GetLocation()     : M->GetSocketLocation(P.Head);
        const FVector CurFootL  = bNowSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.FootL).GetLocation()    : M->GetSocketLocation(P.FootL);
        const FVector CurFootR  = bNowSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.FootR).GetLocation()    : M->GetSocketLocation(P.FootR);
        const FVector CurHandR  = bNowSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.HandR).GetLocation()    : M->GetSocketLocation(P.HandR);

        if (bPrevSim && !bNowSim)
        {
            bEverFroze = true;
            FreezeTimeSec = F * Dt;
            MaxFreezeJumpCM = FMath::Max(MaxFreezeJumpCM, float(FMath::Abs(CurPelvis.Z - PrevPelvis.Z)));
            MaxFreezeJumpCM = FMath::Max(MaxFreezeJumpCM, float(FMath::Abs(CurSpine.Z  - PrevSpine.Z)));
            MaxFreezeJumpCM = FMath::Max(MaxFreezeJumpCM, float(FMath::Abs(CurHead.Z   - PrevHead.Z)));
            MaxFreezeJumpCM = FMath::Max(MaxFreezeJumpCM, float(FMath::Abs(CurFootL.Z  - PrevFootL.Z)));
            MaxFreezeJumpCM = FMath::Max(MaxFreezeJumpCM, float(FMath::Abs(CurFootR.Z  - PrevFootR.Z)));
            MaxFreezeJumpCM = FMath::Max(MaxFreezeJumpCM, float(FMath::Abs(CurHandR.Z  - PrevHandR.Z)));

            if (const auto* CorpseAnim = Cast<UMonsterCorpsePoseAnimInstance>(M->GetAnimInstance()))
                FinalSnapErrCM = ComputeSnapVsRenderErrorCM(M, CorpseAnim->FrozenPose, P);
            else if (const auto* FatAnim = Cast<UFatZombieAnimInstance>(M->GetAnimInstance()))
                FinalSnapErrCM = ComputeSnapVsRenderErrorCM(M, FatAnim->PreviousPose, P);
        }

        PrevPelvis = CurPelvis; PrevSpine = CurSpine; PrevHead = CurHead;
        PrevFootL = CurFootL; PrevFootR = CurFootR; PrevHandR = CurHandR;
        bPrevSim = bNowSim;

        if (bEverFroze && ++PostFreezeFrames >= 60)
        {
            break;
        }
    }

    bool bPass = false;
    if (IsValid(Mob) && IsValid(M))
    {
        // Measure ACTUAL RENDERED SpaceBases (GetSocketLocation) — NOT just physics!
        const FVector RenderPelvis = M->GetSocketLocation(P.Pelvis);
        const FVector RenderSpine  = M->GetSocketLocation(P.SpineTop);
        const FVector RenderHead   = M->GetSocketLocation(P.Head);
        const FVector RenderFootL  = M->GetSocketLocation(P.FootL);
        const FVector RenderFootR  = M->GetSocketLocation(P.FootR);
        const FVector RenderHandR  = M->GetSocketLocation(P.HandR);
        const bool bHugeJugg = Mob->IsA<AGantryWinchJuggernautBoss>();
        // For the 3.3m barrel-chested Juggernaut, spine_02 sits atop an ~85cm boiler chest even when lying flat;
        // measure full trunk inclination pelvis -> head (~135cm span) matching AGantryWinchJuggernautBoss::ComputeTorsoVerticality!
        const FVector Axis = ((bHugeJugg ? RenderHead : RenderSpine) - RenderPelvis).GetSafeNormal();
        const float RenderTorsoUp = Axis.IsNearlyZero() ? 0.f : FMath::Abs(float(Axis.Z));
        const float RenderMinFootZ = float(FMath::Min(RenderFootL.Z, RenderFootR.Z));

        // A flat-lying hunched brute (e.g. Mutant3) or 500kg barrel-chested Juggernaut can rest slightly higher on its chest;
        // only flag TorsoUp > 0.45 as vertical if Head or Spine is actually elevated off the floor.
        const float MaxHeadZ = bHugeJugg ? 110.f : 64.f;
        const float MaxPelvisZ = bHugeJugg ? 85.f : 58.f;
        const bool bVerticalBug = (RenderTorsoUp > 0.45f && (RenderHead.Z > (bHugeJugg ? 75.f : 38.f) || RenderSpine.Z > (bHugeJugg ? 75.f : 42.f)))
            || (RenderHead.Z > MaxHeadZ) || (RenderPelvis.Z > MaxPelvisZ);
        const bool bSunkBug = (RenderMinFootZ < -10.f) || (RenderPelvis.Z < -6.f);
        const bool bFreezeJumpBug = (!bEverFroze) || (MaxFreezeJumpCM > 3.5f) || (FinalSnapErrCM > 1.5f);
        bPass = bEverSimulated && !bVerticalBug && !bSunkBug && !bFreezeJumpBug;

        const FAnatomicalMetrics AM = MeasureAnatomicalMetrics(M);
        const float SettleDur = (bEverSimulated && bEverFroze) ? (FreezeTimeSec - SimStartSec) : -1.f;
        const FString AnimCls = M->GetAnimInstance() ? M->GetAnimInstance()->GetClass()->GetName() : TEXT("None");
        UE_LOG(LogTemp, Warning,
            TEXT("[DeathAudit][VERDICT] %-28s | %s | sim=%d/%d start=%.2fs froze=%.2fs (dur=%.2fs) | render(PelvisZ=%.1f SpineZ=%.1f HeadZ=%.1f FootMinZ=%.1f HandRZ=%.1f TorsoUp=%.2f) | spineBend=%.1fdeg stretch=%.2fcm freezeJump=%.2fcm snapErr=%.2fcm URO=%d Anim=%s | vBug=%d sBug=%d fBug=%d"),
            CaseName, bPass ? TEXT("PASS") : TEXT("FAIL"),
            MaxSimBodies, M->Bodies.Num(), SimStartSec, FreezeTimeSec, SettleDur,
            RenderPelvis.Z, RenderSpine.Z, RenderHead.Z, RenderMinFootZ, RenderHandR.Z, RenderTorsoUp,
            AM.SpineBendDeg, AM.MaxJointStretchCM, MaxFreezeJumpCM, FinalSnapErrCM, M->bEnableUpdateRateOptimizations ? 1 : 0, *AnimCls,
            bVerticalBug ? 1 : 0, bSunkBug ? 1 : 0, bFreezeJumpBug ? 1 : 0);
    }

    if (IsValid(Mob)) Mob->Destroy();
    if (IsValid(Floor)) Floor->Destroy();
    World->DestroyWorld(false);
    GEngine->DestroyWorldContext(World);
    GI->RemoveFromRoot();
    return bPass;
}
} // namespace

int32 UMineMonsterDeathAuditCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    FString CaptureDir;
    if (FParse::Value(*Params, TEXT("CaptureDir="), CaptureDir) && !CaptureDir.IsEmpty())
    {
        if (!FApp::CanEverRender())
        {
            UE_LOG(LogTemp, Error, TEXT("[DeathAudit] CaptureDir requires -d3d12 -RenderOffScreen (FApp::CanEverRender=false)"));
            return 2;
        }
        IFileManager::Get().MakeDirectory(*CaptureDir, true);
        const FRagdollShowcaseSpec Specs[] = {
            { TEXT("01_Miner_Legacy_Before"),   AMinerZombie::StaticClass(),       0, NAME_None,      FVector(-1, 0, 0),    false, true  },
            { TEXT("02_Miner_SchemeC_After"),   AMinerZombie::StaticClass(),       1, NAME_None,      FVector(-1, 0, 0),    false, true  },
            { TEXT("03_Miner_SchemeC_Headshot"),AMinerZombie::StaticClass(),       1, TEXT("Head"),   FVector(-1, 0.1f, 0), true,  false },
            { TEXT("04_Miner_SchemeC_Flank"),   AMinerZombie::StaticClass(),       1, TEXT("LeftArm"),FVector(-0.7f,0.7f,0),false, false },
            { TEXT("05_HammerMiner_SchemeC"),   AHammerMinerZombie::StaticClass(), 1, NAME_None,      FVector(-1, 0, 0),    false, false },
            { TEXT("06_ForemanLord_SchemeC"),   AForemanZombie::StaticClass(),     1, NAME_None,      FVector(-1, 0, 0),    false, false },
        };
        TArray<FString> JsonRows;
        for (const FRagdollShowcaseSpec& Spec : Specs)
        {
            const FString Row = RunD3D12RagdollShowcase(Spec, CaptureDir);
            if (!Row.IsEmpty()) JsonRows.Add(Row);
        }
        // Restore default CVar=1 before exit.
        if (auto* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Monster.RagdollMuscleDecay")))
            CVar->Set(1, ECVF_SetByCode);
        const FString JsonDoc = TEXT("[\n  ") + FString::Join(JsonRows, TEXT(",\n  ")) + TEXT("\n]\n");
        FFileHelper::SaveStringToFile(JsonDoc, *(CaptureDir / TEXT("metrics.json")));
        UE_LOG(LogTemp, Warning, TEXT("[DeathAudit] D3D12 Showcase complete: %d scenarios -> %s"), JsonRows.Num(), *CaptureDir);
        return (JsonRows.Num() == UE_ARRAY_COUNT(Specs)) ? 0 : 1;
    }
    FString CaptureHuskDir;
    if (FParse::Value(*Params, TEXT("CaptureHuskDir="), CaptureHuskDir) && !CaptureHuskDir.IsEmpty())
    {
        if (!FApp::CanEverRender())
        {
            UE_LOG(LogTemp, Error, TEXT("[DeathAudit] CaptureHuskDir requires -d3d12 -RenderOffScreen (FApp::CanEverRender=false)"));
            return 2;
        }
        IFileManager::Get().MakeDirectory(*CaptureHuskDir, true);
        const FRagdollShowcaseSpec HuskSpecs[] = {
            { TEXT("01_CandleHusk_Legacy_Before"),    ACandleHuskMonster::StaticClass(),  0, NAME_None,      FVector(-1, 0, 0),    false, true  },
            { TEXT("02_CandleHusk_SchemeC_Body"),     ACandleHuskMonster::StaticClass(),  1, NAME_None,      FVector(-1, 0, 0),    false, true  },
            { TEXT("03_CandleHusk_SchemeC_Headshot"), ACandleHuskMonster::StaticClass(),  1, TEXT("head"),   FVector(-1, 0.1f, 0), true,  false },
            { TEXT("04_LanternHusk_SchemeC_Body"),    ALanternHuskMonster::StaticClass(), 1, NAME_None,      FVector(-1, 0, 0),    false, true  },
        };
        TArray<FString> JsonRows;
        for (const FRagdollShowcaseSpec& Spec : HuskSpecs)
        {
            const FString Row = RunD3D12RagdollShowcase(Spec, CaptureHuskDir);
            if (!Row.IsEmpty()) JsonRows.Add(Row);
        }
        if (auto* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Monster.RagdollMuscleDecay")))
            CVar->Set(1, ECVF_SetByCode);
        const FString JsonDoc = TEXT("[\n  ") + FString::Join(JsonRows, TEXT(",\n  ")) + TEXT("\n]\n");
        FFileHelper::SaveStringToFile(JsonDoc, *(CaptureHuskDir / TEXT("metrics.json")));
        UE_LOG(LogTemp, Warning, TEXT("[DeathAudit] Husk D3D12 Showcase complete: %d scenarios -> %s"), JsonRows.Num(), *CaptureHuskDir);
        return (JsonRows.Num() == UE_ARRAY_COUNT(HuskSpecs)) ? 0 : 1;
    }
    FString CaptureWolfDir;
    if (FParse::Value(*Params, TEXT("CaptureForestWolfDir="), CaptureWolfDir) && !CaptureWolfDir.IsEmpty())
    {
        if (!FApp::CanEverRender())
        {
            UE_LOG(LogTemp, Error, TEXT("[DeathAudit] CaptureForestWolfDir requires -d3d12 -RenderOffScreen (FApp::CanEverRender=false)"));
            return 2;
        }
        IFileManager::Get().MakeDirectory(*CaptureWolfDir, true);
        DumpPhysicsAssetForensics(TEXT("ForestWolf"), TEXT("/Game/Monsters/ForestWolf/SK_ForestWolf.SK_ForestWolf"));
        const FRagdollShowcaseSpec WolfSpecs[] = {
            { TEXT("01_ForestWolf_PoweredV3_BodyShot"),  AForestWolfMonster::StaticClass(), 1, TEXT("chest"),      FVector(-0.95f, 0.31f, 0.f), false, true  },
            { TEXT("02_ForestWolf_PoweredV3_Headshot"),  AForestWolfMonster::StaticClass(), 1, TEXT("head"),       FVector(-0.82f, 0.57f, 0.f), false, true  },
            { TEXT("03_ForestWolf_PoweredV3_FlankShot"), AForestWolfMonster::StaticClass(), 1, TEXT("upperarm_l"), FVector(0.15f, -0.98f, 0.f), false, true  },
        };
        TArray<FString> JsonRows;
        for (const FRagdollShowcaseSpec& Spec : WolfSpecs)
        {
            const FString Row = RunD3D12RagdollShowcase(Spec, CaptureWolfDir);
            if (!Row.IsEmpty()) JsonRows.Add(Row);
        }
        if (auto* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Monster.RagdollMuscleDecay")))
            CVar->Set(1, ECVF_SetByCode);
        const FString JsonDoc = TEXT("[\n  ") + FString::Join(JsonRows, TEXT(",\n  ")) + TEXT("\n]\n");
        FFileHelper::SaveStringToFile(JsonDoc, *(CaptureWolfDir / TEXT("metrics.json")));
        UE_LOG(LogTemp, Warning, TEXT("[DeathAudit] ForestWolf D3D12 Showcase complete: %d scenarios -> %s"), JsonRows.Num(), *CaptureWolfDir);
        return (JsonRows.Num() == UE_ARRAY_COUNT(WolfSpecs)) ? 0 : 1;
    }
    FString CaptureAllDir;
    if (FParse::Value(*Params, TEXT("CapturePoweredV3AllDir="), CaptureAllDir) && !CaptureAllDir.IsEmpty())
    {
        if (!FApp::CanEverRender())
        {
            UE_LOG(LogTemp, Error, TEXT("[DeathAudit] CapturePoweredV3AllDir requires -d3d12 -RenderOffScreen"));
            return 2;
        }
        IFileManager::Get().MakeDirectory(*CaptureAllDir, true);
        const FRagdollShowcaseSpec AllSpecs[] = {
            { TEXT("01_Miner_PoweredV3_Headshot"),   AMinerZombie::StaticClass(),       1, TEXT("Head"),  FVector(-0.95f, 0.25f, 0.f), true,  false },
            { TEXT("02_Foreman_PoweredV3_BodyShot"), AForemanZombie::StaticClass(),     1, NAME_None,     FVector(-1.f, 0.f, 0.f),     false, false },
            { TEXT("03_CandleHusk_PoweredV3"),       ACandleHuskMonster::StaticClass(), 1, TEXT("head"),  FVector(-0.9f, 0.3f, 0.f),   false, false },
            { TEXT("04_BriarHood_PoweredV3"),        ABriarHoodMonster::StaticClass(),  1, NAME_None,     FVector(-1.f, 0.f, 0.f),     false, false },
            { TEXT("05_ForestWolf_PoweredV3_Head"),  AForestWolfMonster::StaticClass(), 1, TEXT("head"),  FVector(-0.82f, 0.57f, 0.f), false, false },
            { TEXT("06_HangingBellM09_PoweredV3"),   AHangingBellM09::StaticClass(),    1, NAME_None,     FVector(-1.f, 0.f, 0.f),     false, false },
        };
        TArray<FString> JsonRows;
        for (const FRagdollShowcaseSpec& Spec : AllSpecs)
        {
            const FString Row = RunD3D12RagdollShowcase(Spec, CaptureAllDir);
            if (!Row.IsEmpty()) JsonRows.Add(Row);
        }
        const FString JsonDoc = TEXT("[\n  ") + FString::Join(JsonRows, TEXT(",\n  ")) + TEXT("\n]\n");
        FFileHelper::SaveStringToFile(JsonDoc, *(CaptureAllDir / TEXT("metrics.json")));
        UE_LOG(LogTemp, Warning, TEXT("[DeathAudit] PoweredV3All D3D12 Showcase complete: %d scenarios -> %s"), JsonRows.Num(), *CaptureAllDir);
        return (JsonRows.Num() == UE_ARRAY_COUNT(AllSpecs)) ? 0 : 1;
    }
    FString CaptureSCDir;
    if (FParse::Value(*Params, TEXT("CaptureSteleCantorDir="), CaptureSCDir) && !CaptureSCDir.IsEmpty())
    {
        if (!FApp::CanEverRender())
        {
            UE_LOG(LogTemp, Error, TEXT("[DeathAudit] CaptureSteleCantorDir requires -d3d12 -RenderOffScreen"));
            return 2;
        }
        IFileManager::Get().MakeDirectory(*CaptureSCDir, true);
        TArray<FSoftObjectPath> SCPaths;
        ASteleCantorLord::GatherAssetPaths(SCPaths, true);
        TSharedPtr<FStreamableHandle> SCPreload = UAssetManager::GetStreamableManager().RequestSyncLoad(SCPaths);
        const FRagdollShowcaseSpec SCSpecs[] = {
            { TEXT("01_SteleCantor_BodyShot"), ASteleCantorLord::StaticClass(), 1, TEXT("spine_02"), FVector(-0.95f, 0.2f, -0.2f), false, true },
            { TEXT("02_SteleCantor_Headshot"), ASteleCantorLord::StaticClass(), 1, TEXT("head"),     FVector(-0.90f, 0.3f, -0.25f), false, true },
        };
        TArray<FString> JsonRows;
        for (const FRagdollShowcaseSpec& Spec : SCSpecs)
        {
            const FString Row = RunD3D12RagdollShowcase(Spec, CaptureSCDir);
            if (!Row.IsEmpty()) JsonRows.Add(Row);
        }
        const FString JsonDoc = TEXT("[\n  ") + FString::Join(JsonRows, TEXT(",\n  ")) + TEXT("\n]\n");
        FFileHelper::SaveStringToFile(JsonDoc, *(CaptureSCDir / TEXT("metrics.json")));
        UE_LOG(LogTemp, Warning, TEXT("[DeathAudit] SteleCantor D3D12 Showcase complete -> %s"), *CaptureSCDir);
        return (JsonRows.Num() == UE_ARRAY_COUNT(SCSpecs)) ? 0 : 1;
    }
    FString CaptureNunDir;
    if (FParse::Value(*Params, TEXT("CaptureDrownedNunDir="), CaptureNunDir) && !CaptureNunDir.IsEmpty())
    {
        if (!FApp::CanEverRender())
        {
            UE_LOG(LogTemp, Error, TEXT("[DeathAudit] CaptureDrownedNunDir requires -d3d12 -RenderOffScreen"));
            return 2;
        }
        IFileManager::Get().MakeDirectory(*CaptureNunDir, true);
        // Synchronously preload DrownedNun assets so BeginPlay's RequestAsyncLoad completes immediately in headless mode.
        TArray<FSoftObjectPath> NunPaths;
        ADrownedNunLord::GatherAssetPaths(NunPaths, true);
        TSharedPtr<FStreamableHandle> PreloadHandle = UAssetManager::GetStreamableManager().RequestSyncLoad(NunPaths);
        const FRagdollShowcaseSpec NunSpec = {
            TEXT("01_DrownedNun_PoweredV3_ClothSafe"), ADrownedNunLord::StaticClass(), 1, NAME_None, FVector(-1.f, 0.f, 0.f), false, true
        };
        const FString Row = RunD3D12RagdollShowcase(NunSpec, CaptureNunDir);
        FFileHelper::SaveStringToFile(TEXT("[\n  ") + Row + TEXT("\n]\n"), *(CaptureNunDir / TEXT("metrics.json")));
        UE_LOG(LogTemp, Warning, TEXT("[DeathAudit] DrownedNun D3D12 Showcase complete -> %s"), *CaptureNunDir);
        return Row.IsEmpty() ? 1 : 0;
    }
#endif
    const bool bSteleCantorOnly = FParse::Param(*Params, TEXT("SteleCantorOnly"));
    if (bSteleCantorOnly)
    {
        UE_LOG(LogTemp, Warning, TEXT("================ STELECANTOR LIVE DEATH + RAGDOLL FORENSIC AUDIT ================"));
        DumpPhysicsAssetForensics(TEXT("SteleCantor"), TEXT("/Game/Monsters/SteleCantor/SK_SteleCantor.SK_SteleCantor"));
        TArray<FSoftObjectPath> SCPaths;
        ASteleCantorLord::GatherAssetPaths(SCPaths, true);
        TSharedPtr<FStreamableHandle> SCPreload = UAssetManager::GetStreamableManager().RequestSyncLoad(SCPaths);

        auto RunSCCase = [&](const TCHAR* Name, int32 FloorMode, FName HitBone, FVector ShotDir, bool bSpamClientOnRep, bool bStartAirborne) -> bool
        {
            const auto Settings = UWorld::InitializationValues()
                .AllowAudioPlayback(false).CreatePhysicsScene(true).RequiresHitProxies(false)
                .CreateNavigation(false).CreateAISystem(false).ShouldSimulatePhysics(true).SetTransactional(false);
            UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, FName(Name), nullptr, true, ERHIFeatureLevel::Num, &Settings);
            if (!World) return false;
            FWorldContext& Ctx = GEngine->CreateNewWorldContext(EWorldType::Game);
            TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
            Ctx.OwningGameInstance = GI.Get();
            World->SetGameInstance(GI.Get());
            Ctx.SetCurrentWorld(World);
            World->InitializeActorsForPlay(FURL());
            World->GetWorldSettings()->NotifyBeginPlay();
            World->BeginPlay();

            AActor* Floor = nullptr;
            FVector SpawnXY(0.0, 0.0, 0.0);
            float FloorExpectedZ = 0.f;

            if (FloorMode == 3 || FloorMode == 4)
            {
                // Real AHedgeMazeDungeonGenerator -> real T5 WhisperGarden room (3=Center Flagstone, 4=Perimeter Nursery Soil Bed!)
                FActorSpawnParameters GenSP;
                GenSP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                AHedgeMazeDungeonGenerator* Gen = World->SpawnActor<AHedgeMazeDungeonGenerator>(
                    AHedgeMazeDungeonGenerator::StaticClass(), FVector(4660.0, 0.0, 0.0), FRotator::ZeroRotator, GenSP);
                Floor = Gen;
                if (!Gen || !Gen->GenerateWithSeed(20261224))
                {
                    UE_LOG(LogTemp, Error, TEXT("[SC_DEATH][%s] Failed to generate HedgeMaze!"), Name);
                    if (World->HasBegunPlay()) World->EndPlay(EEndPlayReason::Quit);
                    GEngine->DestroyWorldContext(World);
                    World->DestroyWorld(false);
                    return false;
                }
                const FMineCavernMapRoom* T5 = Gen->GetMapRooms().FindByPredicate(
                    [](const FMineCavernMapRoom& R) { return R.Code == TEXT("T5"); });
                if (!T5 || !T5->WorldBounds.IsValid)
                {
                    UE_LOG(LogTemp, Error, TEXT("[SC_DEATH][%s] T5 WhisperGarden not found in generated maze!"), Name);
                    if (World->HasBegunPlay()) World->EndPlay(EEndPlayReason::Quit);
                    GEngine->DestroyWorldContext(World);
                    World->DestroyWorld(false);
                    return false;
                }
                if (FloorMode == 3)
                {
                    SpawnXY = T5->InteriorCenter;
                }
                else
                {
                    // Place strictly on outer perimeter Nursery Soil Bed ring of T5 (just inside room bounds, away from portals)
                    SpawnXY = FVector(T5->WorldBounds.Min.X + 160.0, T5->WorldBounds.Min.Y + 480.0, 0.0);
                }
                FHitResult Probe;
                if (MonsterRagdollPhysics::TraceBlockingFloor(World, SpawnXY + FVector(0, 0, 200), SpawnXY - FVector(0, 0, 200), nullptr, Probe, 0.5f))
                {
                    FloorExpectedZ = float(Probe.ImpactPoint.Z);
                }
                UE_LOG(LogTemp, Warning, TEXT("[SC_DEATH][%s] Real T5 room spawnXY=(%.1f,%.1f) probedFloorZ=%.1f hitComp=%s"),
                    Name, SpawnXY.X, SpawnXY.Y, FloorExpectedZ, *GetNameSafe(Probe.GetComponent()));
            }
            else
            {
                Floor = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator);
                if (FloorMode == 1 || FloorMode == 2)
                {
                    USceneComponent* Root = NewObject<USceneComponent>(Floor);
                    Floor->SetRootComponent(Root);
                    Floor->AddInstanceComponent(Root);
                    Root->RegisterComponent();
                    const TCHAR* MeshPath = (FloorMode == 2)
                        ? TEXT("/Game/Dungeons/HedgeMaze/PlanA24/Meshes/SM_HM_A24_Nursery_A.SM_HM_A24_Nursery_A")
                        : TEXT("/Game/Dungeons/HedgeMaze/MeshesV13/SM_HM_V13_FloorTile_Flagstone_320.SM_HM_V13_FloorTile_Flagstone_320");
                    UStaticMesh* TileMesh = LoadObject<UStaticMesh>(nullptr, MeshPath);
                    UStaticMesh* SubMesh = (FloorMode == 2)
                        ? LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Dungeons/HedgeMaze/MeshesV13/SM_HM_V13_FloorTile_GardenMud_320.SM_HM_V13_FloorTile_GardenMud_320"))
                        : nullptr;
#if WITH_EDITOR
                    if (TileMesh && TileMesh->IsCompiling()) FStaticMeshCompilingManager::Get().FinishCompilation({ TileMesh });
                    if (SubMesh && SubMesh->IsCompiling()) FStaticMeshCompilingManager::Get().FinishCompilation({ SubMesh });
#endif
                    auto* Hism = NewObject<UHierarchicalInstancedStaticMeshComponent>(Floor, TEXT("HISM_FloorTest"));
                    Floor->AddInstanceComponent(Hism);
                    Hism->SetupAttachment(Root);
                    Hism->SetStaticMesh(TileMesh);
                    Hism->SetMobility(EComponentMobility::Movable);
                    Hism->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
                    Hism->RegisterComponent();
                    for (int32 gx = -2; gx <= 2; ++gx)
                        for (int32 gy = -2; gy <= 2; ++gy)
                            Hism->AddInstance(FTransform(FVector(gx * 320.0, gy * 320.0, 0.0)), true);
                    Hism->BuildTreeIfOutdated(false, true);

                    if (SubMesh)
                    {
                        auto* Sub = NewObject<UHierarchicalInstancedStaticMeshComponent>(Floor, TEXT("HISM_GardenSoilSubSlab"));
                        Floor->AddInstanceComponent(Sub);
                        Sub->SetupAttachment(Root);
                        Sub->SetStaticMesh(SubMesh);
                        Sub->SetMobility(EComponentMobility::Movable);
                        Sub->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
                        Sub->SetHiddenInGame(true);
                        Sub->SetVisibility(false);
                        Sub->RegisterComponent();
                        for (int32 gx = -2; gx <= 2; ++gx)
                            for (int32 gy = -2; gy <= 2; ++gy)
                                Sub->AddInstance(FTransform(FVector(gx * 320.0, gy * 320.0, 0.0)), true);
                        Sub->BuildTreeIfOutdated(false, true);
                    }
                }
                else
                {
                    UBoxComponent* FloorBox = NewObject<UBoxComponent>(Floor);
                    Floor->SetRootComponent(FloorBox);
                    Floor->AddInstanceComponent(FloorBox);
                    FloorBox->SetMobility(EComponentMobility::Static);
                    FloorBox->SetBoxExtent(FVector(3000.f, 3000.f, 50.f));
                    FloorBox->SetCollisionProfileName(TEXT("BlockAll"));
                    FloorBox->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
                    FloorBox->SetWorldLocation(FVector(0.f, 0.f, -50.f));
                    FloorBox->RegisterComponent();
                }
            }

            FActorSpawnParameters SP;
            SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            const double SpawnZ = double(FloorExpectedZ) + (bStartAirborne ? 280.0 : 132.0);
            ASteleCantorLord* Mob = World->SpawnActor<ASteleCantorLord>(ASteleCantorLord::StaticClass(), FVector(SpawnXY.X, SpawnXY.Y, SpawnZ), FRotator::ZeroRotator, SP);
            if (Mob && !Mob->HasActorBegunPlay()) Mob->DispatchBeginPlay();
            USkeletalMeshComponent* M = Mob ? Mob->GetMesh() : nullptr;

            constexpr float Dt = 1.f / 60.f;
            for (int32 F = 0; F < 30; ++F)
            {
                ++GFrameCounter;
                FCoreDelegates::OnBeginFrame.Broadcast();
                FlushAsyncLoading();
                FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
                FTSTicker::GetCoreTicker().Tick(Dt);
                FTickableGameObject::TickObjects(World, LEVELTICK_All, false, Dt);
                if (GWorld && GWorld != World) GWorld->GetTimerManager().Tick(Dt);
                World->Tick(LEVELTICK_All, Dt);
                FCoreDelegates::OnEndFrame.Broadcast();
                if (M && M->GetSkeletalMeshAsset()) break;
            }
            if (bStartAirborne && Mob && Mob->GetCharacterMovement())
            {
                // Simulate killed mid-PounceFlight (falling rapidly toward floor!)
                Mob->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
                Mob->GetCharacterMovement()->Velocity = FVector(450.f, 0.f, -380.f);
            }
            if (M)
            {
                UE_LOG(LogTemp, Warning, TEXT("[SC_DEATH][%s] PreKill SkelMesh=%s Bodies=%d ActorZ=%.1f"),
                    Name, *GetNameSafe(M->GetSkeletalMeshAsset()), M->Bodies.Num(), Mob->GetActorLocation().Z);
            }

            if (!HitBone.IsNone())
            {
                FHitResult Hit;
                Hit.BoneName = HitBone;
                Hit.ImpactPoint = M ? M->GetSocketLocation(HitBone) : Mob->GetActorLocation();
                Hit.bBlockingHit = true;
                UGameplayStatics::ApplyPointDamage(Mob, 999999.f, ShotDir.GetSafeNormal(), Hit, nullptr, nullptr, nullptr);
            }
            else
            {
                UGameplayStatics::ApplyDamage(Mob, 999999.f, nullptr, nullptr, nullptr);
            }
            const FBoneProbe P = ResolveProbe(M);
            float MinPelvisZ = 1e9f, MinSpineZ = 1e9f, MinHeadZ = 1e9f, MinFootZ = 1e9f;
            bool bEverSim = false, bEverFroze = false;
            bool bPrevSim = false;
            const int32 MaxFrames = bStartAirborne ? 480 : 360;
            for (int32 F = 1; F <= MaxFrames; ++F)
            {
                ++GFrameCounter;
                // Simulate multiplayer client receiving Motion.ElapsedMs replication every 220ms (~13 frames)!
                if (bSpamClientOnRep && Mob && F <= 200 && (F % 13) == 0)
                {
                    Mob->Motion.ElapsedMs = uint32(F * Dt * 1000.f);
                    Mob->OnRep_Motion();
                }
                World->Tick(LEVELTICK_All, Dt);
                if (!IsValid(Mob) || !IsValid(M)) break;
                int32 SimBodies = 0;
                for (const FBodyInstance* B : M->Bodies)
                    if (B && B->IsValidBodyInstance() && B->IsInstanceSimulatingPhysics()) ++SimBodies;
                const bool bSim = (SimBodies > 0);
                if (bSim) bEverSim = true;
                if (bPrevSim && !bSim) bEverFroze = true;
                const FVector Pel = bSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.Pelvis).GetLocation() : M->GetSocketLocation(P.Pelvis);
                const FVector Spi = bSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.SpineTop).GetLocation() : M->GetSocketLocation(P.SpineTop);
                const FVector Hd  = bSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.Head).GetLocation() : M->GetSocketLocation(P.Head);
                const FVector FL  = bSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.FootL).GetLocation() : M->GetSocketLocation(P.FootL);
                const FVector FR  = bSim ? MonsterRagdollPhysics::BoneWorldTransform(M, P.FootR).GetLocation() : M->GetSocketLocation(P.FootR);
                const FVector Rt  = bSim ? MonsterRagdollPhysics::BoneWorldTransform(M, TEXT("root")).GetLocation() : M->GetSocketLocation(TEXT("root"));
                MinPelvisZ = FMath::Min(MinPelvisZ, float(Pel.Z) - FloorExpectedZ);
                MinSpineZ  = FMath::Min(MinSpineZ,  float(Spi.Z) - FloorExpectedZ);
                MinHeadZ   = FMath::Min(MinHeadZ,   float(Hd.Z)  - FloorExpectedZ);
                MinFootZ   = FMath::Min(MinFootZ,   float(FMath::Min(FL.Z, FR.Z)) - FloorExpectedZ);
                if (F == 1 || (F % 30) == 0 || (bSim != bPrevSim))
                {
                    UE_LOG(LogTemp, Warning, TEXT("[SC_DEATH][%s] t=%.2fs sim=%d/%d PelZ=%.1f SpiZ=%.1f HdZ=%.1f FootMinZ=%.1f Col=%d"),
                        Name, F * Dt, SimBodies, M->Bodies.Num(),
                        Pel.Z - FloorExpectedZ, Spi.Z - FloorExpectedZ, Hd.Z - FloorExpectedZ,
                        FMath::Min(FL.Z, FR.Z) - FloorExpectedZ, int32(M->GetCollisionEnabled()));
                }
                bPrevSim = bSim;
            }
            const bool bOk = bEverSim && bEverFroze && MinPelvisZ > -5.f && MinSpineZ > -5.f && MinHeadZ > -5.f && MinFootZ > -10.f;
            UE_LOG(LogTemp, Warning, TEXT("[SC_DEATH][SUMMARY] %s -> %s | everSim=%d everFroze=%d MinPelvisZ=%.1f MinSpineZ=%.1f MinHeadZ=%.1f MinFootZ=%.1f"),
                Name, bOk ? TEXT("PASS") : TEXT("FAIL"), bEverSim ? 1 : 0, bEverFroze ? 1 : 0, MinPelvisZ, MinSpineZ, MinHeadZ, MinFootZ);
            if (IsValid(Mob)) Mob->Destroy();
            if (IsValid(Floor)) Floor->Destroy();
            if (World->HasBegunPlay()) World->EndPlay(EEndPlayReason::Quit);
            GEngine->DestroyWorldContext(World);
            World->DestroyWorld(false);
            GI.Reset();
            return bOk;
        };

        const bool b1 = RunSCCase(TEXT("SC_Flagstone_Headshot"),        1, TEXT("head"),     FVector(-0.7f, 0.2f, -0.7f), false, false);
        const bool b2 = RunSCCase(TEXT("SC_NurseryBed_SubSlab_Drop"),   2, TEXT("spine_02"), FVector(-0.6f, 0.1f, -0.8f), false, false);
        const bool b3 = RunSCCase(TEXT("SC_Client_OnRep_Motion_Spam"),  1, TEXT("head"),     FVector(-0.9f, 0.2f, -0.3f), true,  false);
        const bool b4 = RunSCCase(TEXT("SC_Airborne_PounceFlight_Kill"),2, TEXT("spine_02"), FVector(-0.8f, 0.0f, -0.6f), true,  true);
        const bool b5 = RunSCCase(TEXT("SC_RealT5_Flagstone"),          3, TEXT("head"),     FVector(-0.7f, 0.2f, -0.7f), true,  false);
        const bool b6 = RunSCCase(TEXT("SC_RealT5_NurseryPerimeter"),   4, TEXT("spine_02"), FVector(-0.7f, 0.2f, -0.7f), true,  true);
        return (b1 && b2 && b3 && b4 && b5 && b6) ? 0 : 1;
    }

    const bool bHuskOnly = FParse::Param(*Params, TEXT("HuskOnly"));
    if (bHuskOnly)
    {
        UE_LOG(LogTemp, Display, TEXT("================ HUSK (CANDLEHUSK + LANTERNHUSK) SCHEME C V2 DEATH PHYSICS AUDIT ================"));
        DumpPhysicsAssetForensics(TEXT("LanternHusk_Live"),        TEXT("/Game/Monsters/LanternHusk/SK_LanternHusk.SK_LanternHusk"));
        DumpPhysicsAssetForensics(TEXT("LanternHusk_Corpse"),      TEXT("/Game/Monsters/LanternHusk/CorpseFollow/SK_LanternHusk_CorpseFollow.SK_LanternHusk_CorpseFollow"));
        DumpPhysicsAssetForensics(TEXT("CandleHusk_Live"),         TEXT("/Game/Monsters/CandleHusk/SK_CandleHusk.SK_CandleHusk"));
        DumpPhysicsAssetForensics(TEXT("CandleHusk_Corpse"),       TEXT("/Game/Monsters/CandleHusk/CorpseFollow/SK_CandleHusk_CorpseFollow.SK_CandleHusk_CorpseFollow"));

        int32 PassCount = 0, TotalCount = 0;
        auto Run = [&](const TCHAR* Name, UClass* Cls, bool bThin)
        {
            ++TotalCount;
            if (RunLiveDeathCase(Name, Cls, bThin, false, false)) ++PassCount;
        };
        Run(TEXT("CandleHusk_Thick"),  ACandleHuskMonster::StaticClass(),  false);
        Run(TEXT("CandleHusk_Thin"),   ACandleHuskMonster::StaticClass(),  true);
        Run(TEXT("LanternHusk_Thick"), ALanternHuskMonster::StaticClass(), false);
        Run(TEXT("LanternHusk_Thin"),  ALanternHuskMonster::StaticClass(), true);
        UE_LOG(LogTemp, Warning, TEXT("================ HUSK AUDIT SUMMARY: %d / %d PASSED ================"), PassCount, TotalCount);
        return (PassCount == TotalCount) ? 0 : 1;
    }

    UE_LOG(LogTemp, Display, TEXT("================ MINE MONSTER DEATH PHYSICS REGRESSION AUDIT (20 CASES) ================"));

    // 1. Static PhysicsAsset Forensics (all mine dungeon monsters)
    DumpPhysicsAssetForensics(TEXT("BlueCrystalKnight"),      TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Meshes/SK_BlueCrystalKnight.SK_BlueCrystalKnight"));
    DumpPhysicsAssetForensics(TEXT("BlueCrystalSeveredHand"), TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Meshes/SK_BlueCrystalSeveredHand.SK_BlueCrystalSeveredHand"));
    DumpPhysicsAssetForensics(TEXT("BlueCrystalResearcher"),  TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Meshes/SK_BlueCrystalResearcher.SK_BlueCrystalResearcher"));
    DumpPhysicsAssetForensics(TEXT("BlueCrystalOreSpider"),   TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Meshes/SK_BlueCrystalOreSpider.SK_BlueCrystalOreSpider"));
    DumpPhysicsAssetForensics(TEXT("MagicCrystalConstruct"),  TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Meshes/SK_MagicCrystalConstruct_Phase2.SK_MagicCrystalConstruct_Phase2"));
    DumpPhysicsAssetForensics(TEXT("CrystalCorruptedMiner"),  TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/Meshes/SK_CrystalCorruptedMiner.SK_CrystalCorruptedMiner"));
    DumpPhysicsAssetForensics(TEXT("MinerZombie_Base"),       TEXT("/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base.SK_MinerZombie_Base"));
    DumpPhysicsAssetForensics(TEXT("ForemanZombie"),          TEXT("/Game/Monsters/ForemanZombie/Meshes/SK_ForemanZombie.SK_ForemanZombie"));
    DumpPhysicsAssetForensics(TEXT("SupportBeamBrute"),       TEXT("/Game/Monsters/SupportBeamBrute/Meshes/SK_SupportBeamBrute.SK_SupportBeamBrute"));

    // 2. Full 20-Case Live 7.5s Chaos Physics + Freeze + Rendered SpaceBases Verification
    int32 PassCount = 0, TotalCount = 0;
    auto Run = [&](const TCHAR* Name, UClass* Cls, bool bThin, bool bP2 = false, bool bCloth = false)
    {
        ++TotalCount;
        if (RunLiveDeathCase(Name, Cls, bThin, bP2, bCloth)) ++PassCount;
    };

    Run(TEXT("Knight_P1_ThickFloor"),        ABlueCrystalKnight::StaticClass(),     false, false, false);
    Run(TEXT("Knight_P2_ThickFloor"),        ABlueCrystalKnight::StaticClass(),     false, true,  false);
    Run(TEXT("Knight_P1_ClothOn_ThinFloor"), ABlueCrystalKnight::StaticClass(),     true,  false, true);
    Run(TEXT("Knight_P2_ClothOn_ThinFloor"), ABlueCrystalKnight::StaticClass(),     true,  true,  true);
    Run(TEXT("Researcher_ThickFloor"),       ABlueCrystalResearcher::StaticClass(), false);
    Run(TEXT("Researcher_ThinFloor"),        ABlueCrystalResearcher::StaticClass(), true);
    Run(TEXT("FreshlyCorrupted_Thick"),      AFreshlyCorruptedResearcher::StaticClass(), false);
    Run(TEXT("GantryJuggernaut_Thick"),      AGantryWinchJuggernautBoss::StaticClass(), false);
    Run(TEXT("GantryJuggernaut_Thin"),       AGantryWinchJuggernautBoss::StaticClass(), true);
    Run(TEXT("CrystalCorruptedMiner_Thick"), ACrystalCorruptedMiner::StaticClass(), false);
    Run(TEXT("CrystalCorruptedMiner_Thin"),  ACrystalCorruptedMiner::StaticClass(), true);
    Run(TEXT("MinerZombie_Thick"),           AMinerZombie::StaticClass(),           false);
    Run(TEXT("MinerZombie_Thin"),            AMinerZombie::StaticClass(),           true);
    Run(TEXT("HammerMiner_Thick"),           AHammerMinerZombie::StaticClass(),     false);
    Run(TEXT("LanternMiner_Thick"),          ALanternMinerZombie::StaticClass(),    false);
    Run(TEXT("DemolisherMiner_Thick"),       ADemolisherMinerZombie::StaticClass(), false);
    Run(TEXT("ForemanZombie_Thick"),         AForemanZombie::StaticClass(),         false);
    Run(TEXT("SupportBeamBrute_Thick"),      ASupportBeamBrute::StaticClass(),      false);
    Run(TEXT("SupportBeamBrute_Thin"),       ASupportBeamBrute::StaticClass(),      true);
    Run(TEXT("FatZombie_Thick"),             AFatZombie::StaticClass(),             false);
    Run(TEXT("Mutant3_Thick"),               AMutant3::StaticClass(),               false);
    Run(TEXT("BlindSupplicant_Thick"),       ABlindSupplicantMonster::StaticClass(), false);
    Run(TEXT("WitchRebuilt_Thick"),          AWitchRebuiltMonster::StaticClass(),   false);

    UE_LOG(LogTemp, Warning, TEXT("================ AUDIT SUMMARY: %d / %d PASSED ================"), PassCount, TotalCount);
    return (PassCount == TotalCount) ? 0 : 1;
}
