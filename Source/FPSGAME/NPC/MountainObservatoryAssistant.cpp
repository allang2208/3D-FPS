#include "MountainObservatoryAssistant.h"
#include "../Characters/FPSFaceCustomizationApply.h"
#include "../Characters/FPSFaceCustomizationTypes.h"
#include "../Characters/FPSPlayerHeadAnimInstance.h"
#include "../WorldGeneration/FPSWorkerHeadAppearance.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"

namespace ObservatoryAssistantAssets
{
    const TCHAR* MaleBodySK = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantMale_Body_R7.SK_Obs_AssistantMale_Body_R7");
    const TCHAR* FieldBookPath = TEXT("/Game/Building/PotionWorkbench20261015/ManualV5/Meshes/SM_AlchemyManualOpen.SM_AlchemyManualOpen");
    const TCHAR* MaleIdleAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstMale_R7_Idle.A_Obs_AsstMale_R7_Idle");
    const TCHAR* MaleObserveAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstMale_R7_ObserveSky.A_Obs_AsstMale_R7_ObserveSky");
    const TCHAR* MaleNotesAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstMale_R7_SurveyNotes.A_Obs_AsstMale_R7_SurveyNotes");

    const TCHAR* FemaleBodySK = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body_R8.SK_Obs_AssistantFemale_Body_R8");
    const TCHAR* FemaleIdleAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstFemale_R8_Idle.A_Obs_AsstFemale_R8_Idle");
    const TCHAR* FemaleReadAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstFemale_R8_ReadLedger.A_Obs_AsstFemale_R8_ReadLedger");
    const TCHAR* FemalePonderAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstFemale_R8_PonderStudy.A_Obs_AsstFemale_R8_PonderStudy");

    constexpr float BodyMaxDrawDistCm = 10000.f;
    constexpr float HeadMaxDrawDistCm = 4500.f;
    constexpr float BookMaxDrawDistCm = 3500.f;
    constexpr float GroomMaxDrawDistCm = 3500.f;
    constexpr float NetCullDistCm = 16000.f;

    UAnimSequence* LoadOptionalAnim(const TCHAR* ObjectPath)
    {
        const FString PackagePath = FPackageName::ObjectPathToPackageName(FString(ObjectPath));
        if (!FPackageName::DoesPackageExist(PackagePath))
        {
            return nullptr;
        }
        return LoadObject<UAnimSequence>(nullptr, ObjectPath);
    }

    // Approved Male B (男 B · 天文观象师 · 儒雅学者) modular face specification.
    FFPSFaceCustomization BuildMaleBFaceSpec()
    {
        FFPSFaceCustomization F;
        F.FaceShapeId = 2;
        F.EyeShapeId = 3;
        F.NoseShapeId = 3;
        F.MouthShapeId = 3;
        F.EyebrowStyleId = 3; // slight_arch
        F.BeardStyleId = 1;   // short_stubble
        F.HairColorId = 1;    // 深褐
        F.EyeColorId = 3;     // 冷灰蓝
        F.JawWidth = -8;
        F.ChinShape = -2;
        F.CheekFullness = -12;
        F.BrowDepth = 18;
        F.EyeTilt = 8;
        F.NoseHeight = 14;
        F.NoseWidth = -8;
        F.SkinToneLightness = 12;
        F.SkinToneWarmth = -4;
        F.HairBrightness = -44;
        return F;
    }

    // Approved Female C (女 C · 观星见习生 · 灵动明朗) modular face specification.
    FFPSFaceCustomization BuildFemaleCFaceSpec()
    {
        FFPSFaceCustomization F;
        F.FaceShapeId = 5;
        F.EyeShapeId = 4;
        F.NoseShapeId = 2;
        F.MouthShapeId = 2;
        F.EyebrowStyleId = 1; // slight_arch
        F.BeardStyleId = 1;   // curl eyelashes (mapped onto BeardStyleId for Kaitlin)
        F.HairColorId = 1;    // 深褐 (warm chestnut)
        F.EyeColorId = 5;     // 森林绿
        F.EyeSpacing = -46;
        F.EyeTilt = -32;
        F.JawWidth = -40;
        F.CheekWidth = -30;
        F.ChinLength = -24;
        F.ChinShape = -10;
        F.CheekFullness = 10;
        F.NoseWidth = -12;
        F.MouthWidth = -36;
        F.LipThickness = -32;
        F.SkinToneLightness = 18;
        F.SkinToneWarmth = 0;
        F.HairBrightness = -16;
        return F;
    }

    UGroomComponent* SpawnAssistantGroom(
        AActor* Owner,
        USkeletalMeshComponent* HeadMesh,
        const TCHAR* AssetPath,
        const TCHAR* BindingPath,
        UMaterialInterface* HairMat,
        FName RoleTag)
    {
        if (!Owner || !HeadMesh || !AssetPath || !BindingPath) return nullptr;
        auto* Asset = LoadObject<UGroomAsset>(nullptr, AssetPath);
        auto* Binding = LoadObject<UGroomBindingAsset>(nullptr, BindingPath);
        if (!Asset || !Binding)
        {
            UE_LOG(LogTemp, Warning, TEXT("OBS_ASSISTANT missing groom or binding: %s / %s"), AssetPath, BindingPath);
            return nullptr;
        }

        auto* Groom = NewObject<UGroomComponent>(Owner, NAME_None, RF_Transient);
        Owner->AddInstanceComponent(Groom);
        Groom->ComponentTags.Add(RoleTag);
        Groom->SetupAttachment(HeadMesh);
        Groom->SetRelativeTransform(FTransform::Identity);
        Groom->SetGroomAsset(Asset, Binding, false);
        // All 7 referenced customizable/native groom assets already have enable_simulation=False baked in;
        // do NOT set SimulationSettings.bOverrideSettings=true with default SimulationSetup, which offsets bound strands.
        Groom->bUseAttachParentBound = true;
        Groom->SetVisibleInRayTracing(false);
        Groom->bVisibleInRayTracing = false;
        Groom->SetCastShadow(false);
        Groom->bCastDynamicShadow = false;
        Groom->bAffectDistanceFieldLighting = false;
        Groom->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Groom->SetGenerateOverlapEvents(false);
        Groom->SetReceivesDecals(false);
        const bool bIsEyelash = (RoleTag == TEXT("HeadEyelashes"));
        const IConsoleVariable* CapCVar = IConsoleManager::Get().FindConsoleVariable(
            bIsEyelash ? TEXT("fps.Hills.WorkerEyelashMaxDrawDistCm") : TEXT("fps.Hills.WorkerGroomMaxDrawDistCm"));
        const float DefaultCap = bIsEyelash ? 1200.f : 3000.f;
        const float CapDist = CapCVar ? CapCVar->GetFloat() : DefaultCap;
        Groom->LDMaxDrawDistance = (CapDist > 0.f) ? FMath::Min(GroomMaxDrawDistCm, CapDist) : GroomMaxDrawDistCm;
        if (HairMat)
        {
            for (int32 Slot = 0; Slot < Groom->GetNumMaterials(); ++Slot)
            {
                Groom->SetMaterial(Slot, HairMat);
            }
        }
        Groom->PrecachePSOs();
        Groom->RegisterComponent();
        Groom->AddTickPrerequisiteComponent(HeadMesh);
        return Groom;
    }
}

AMountainObservatoryAssistant::AMountainObservatoryAssistant()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = true;
    bAlwaysRelevant = false;
    SetNetCullDistanceSquared(FMath::Square(ObservatoryAssistantAssets::NetCullDistCm));
    SetReplicateMovement(true);
    SetCanBeDamaged(false);
    SetNetUpdateFrequency(1.f);

    Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Capsule"));
    Capsule->InitCapsuleSize(CapsuleRadius, CapsuleHalfHeight);
    Capsule->SetCollisionObjectType(ECC_WorldDynamic);
    Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
    Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    Capsule->SetCanEverAffectNavigation(false);
    Capsule->SetGenerateOverlapEvents(false);
    SetRootComponent(Capsule);

    BodyMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("BodyMesh"));
    BodyMesh->SetupAttachment(Capsule);
    // Assistant meshes face +Y in UE asset space (exact parity with SK_Jason_Base / SK_Kaitlin_Base) -> yaw -90 deg aligns forward with actor +X.
    BodyMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -CapsuleHalfHeight), FRotator(0.f, -90.f, 0.f));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->SetGenerateOverlapEvents(false);
    BodyMesh->SetReceivesDecals(false);
    BodyMesh->bVisibleInRayTracing = false;
    BodyMesh->SetCastShadow(true);
    // Match camp worker HairStrands standard: expanded bounds prevent frustum-cull pop-out on attached HeadMesh/Grooms,
    // and URO is toggled dynamically with HeadMesh LOD0 so CopyPoseFromMesh & HairStrands stay 0-frame-lag locked!
    BodyMesh->SetBoundsScale(1.65f);
    BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    BodyMesh->bEnableUpdateRateOptimizations = false;
    BodyMesh->LDMaxDrawDistance = ObservatoryAssistantAssets::BodyMaxDrawDistCm;

    FieldBook = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FieldBook"));
    FieldBook->SetupAttachment(BodyMesh);
    FieldBook->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FieldBook->SetGenerateOverlapEvents(false);
    FieldBook->SetCanEverAffectNavigation(false);
    FieldBook->SetCastShadow(false);
    FieldBook->LDMaxDrawDistance = ObservatoryAssistantAssets::BookMaxDrawDistCm;
    FieldBook->bAffectDistanceFieldLighting = false;
    FieldBook->bVisibleInRayTracing = false;
    FieldBook->SetVisibility(false);

    HeadMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("HeadMesh"));
    HeadMesh->SetupAttachment(BodyMesh);
    HeadMesh->SetRelativeTransform(FTransform::Identity);
    HeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HeadMesh->SetGenerateOverlapEvents(false);
    HeadMesh->SetReceivesDecals(false);
    HeadMesh->bVisibleInRayTracing = false;
    HeadMesh->SetCastShadow(true);
    HeadMesh->bUseAttachParentBound = true;
    HeadMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    HeadMesh->bEnableUpdateRateOptimizations = false;
    HeadMesh->LDMaxDrawDistance = ObservatoryAssistantAssets::HeadMaxDrawDistCm;
}

void AMountainObservatoryAssistant::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMountainObservatoryAssistant, ReplicatedRole);
    DOREPLIFETIME(AMountainObservatoryAssistant, Playback);
}

void AMountainObservatoryAssistant::BeginPlay()
{
    Super::BeginPlay();
    if(!bAppearanceApplied) BodyMesh->SetComponentTickEnabled(false);
    if(!bAppearanceApplied) HeadMesh->SetComponentTickEnabled(false);
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (BodyMesh)
        {
            BodyMesh->SetSkeletalMeshAsset(nullptr);
            BodyMesh->SetVisibility(false);
            BodyMesh->SetComponentTickEnabled(false);
        }
        if (HeadMesh)
        {
            HeadMesh->SetSkeletalMeshAsset(nullptr);
            HeadMesh->SetVisibility(false);
            HeadMesh->SetComponentTickEnabled(false);
        }
        return;
    }
    UpdateHeadDetail();
    if (UWorld* World = GetWorld(); World && World->IsGameWorld())
    {
        World->GetTimerManager().SetTimer(
            HeadDetailTimer, this, &AMountainObservatoryAssistant::UpdateHeadDetail, 1.0f, true);
    }
}

void AMountainObservatoryAssistant::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(HeadDetailTimer);
    }
    ReleaseAppearance();
    Super::EndPlay(EndPlayReason);
}

void AMountainObservatoryAssistant::EnsureVisualPreload()
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (VisualLoadHandle.IsValid() && PreloadedRole == ReplicatedRole) return;
    if (VisualLoadHandle.IsValid())
    {
        VisualLoadHandle->CancelHandle();
        VisualLoadHandle.Reset();
    }

    const bool bFemale = (GetAssistantRole() == EObservatoryAssistantRole::Female2F);
    TArray<FSoftObjectPath> Paths;
    Paths.Reserve(20);
    Paths.AddUnique(FSoftObjectPath(bFemale ? ObservatoryAssistantAssets::FemaleBodySK : ObservatoryAssistantAssets::MaleBodySK));
    auto AddOptional = [&Paths](const TCHAR* ObjectPath)
    {
        const FString PackagePath = FPackageName::ObjectPathToPackageName(FString(ObjectPath));
        if (FPackageName::DoesPackageExist(PackagePath))
        {
            Paths.AddUnique(FSoftObjectPath(ObjectPath));
        }
    };
    AddOptional(ObservatoryAssistantAssets::FieldBookPath);
    AddOptional(bFemale ? ObservatoryAssistantAssets::FemaleIdleAnim : ObservatoryAssistantAssets::MaleIdleAnim);
    AddOptional(bFemale ? ObservatoryAssistantAssets::FemaleReadAnim : ObservatoryAssistantAssets::MaleObserveAnim);
    AddOptional(bFemale ? ObservatoryAssistantAssets::FemalePonderAnim : ObservatoryAssistantAssets::MaleNotesAnim);
    FPSWorkerHeadAppearance::GatherObservatoryAssistantRoleHeadAssetPaths(bFemale, Paths);

    PreloadedRole = ReplicatedRole;
    VisualLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            UpdateHeadDetail();
        }));
}

void AMountainObservatoryAssistant::ReleaseAppearance()
{
    if (UWorld* World=GetWorld()) World->GetTimerManager().ClearTimer(SleepPoseTimer);
    bBookInRange = false;
    if (BookPoseHandle.IsValid())
    {
        BodyMesh->UnregisterOnBoneTransformsFinalizedDelegate(BookPoseHandle);
        BookPoseHandle.Reset();
    }
    FieldBook->SetVisibility(false);
    FieldBook->SetStaticMesh(nullptr);
    if (VisualLoadHandle.IsValid())
    {
        VisualLoadHandle->CancelHandle();
        VisualLoadHandle.Reset();
    }
    PreloadedRole = 0xFF;

    FPSWorkerHeadAppearance::ReleaseWorkerHead(HeadMesh, HeadGrooms);
    if (HeadMesh)
    {
        HeadMesh->SetVisibility(false, true);
        HeadMesh->SetComponentTickEnabled(false);
    }
    if (BodyMesh)
    {
        BodyMesh->SetAnimInstanceClass(nullptr);
        BodyMesh->SetSkeletalMeshAsset(nullptr);
        BodyMesh->SetVisibility(false, true);
        BodyMesh->SetComponentTickEnabled(false);
        BodyMesh->MarkRenderStateDirty();
    }
    AssistantAnim.Reset();
    bAppearanceApplied = false;
    AppliedRole = 0xFF;
}

void AMountainObservatoryAssistant::UpdateHeadDetail()
{
    if (GetNetMode() == NM_DedicatedServer || !BodyMesh || !HeadMesh) return;
    UWorld* World = GetWorld();
    if (!World || !World->IsGameWorld()) return;

    bool bHasView = false;
    const double Dist = VillagePresentationView::Distance(*World, GetActorLocation(), 0., &bHasView);
    if(bAppearanceApplied && AppliedRole!=ReplicatedRole) ReleaseAppearance();
    // Reuse the local view poll. Another player working in the dome must not
    // keep updating the book on peers too far away to see either hand.
    const bool bNearBook=bHasView && Dist<=ObservatoryAssistantAssets::BookMaxDrawDistCm;
    if(bNearBook!=bBookInRange)
    {
        bBookInRange=bNearBook;
        UpdateBookBinding();
    }
    // A missing local camera during startup must not force synchronous face/groom loads.
    if (!bHasView && !bAppearanceApplied) return;
    const bool bMatchesRole = bAppearanceApplied && (AppliedRole == ReplicatedRole);
    const FPSWorkerHeadAppearance::EOutpostVisualAction Action = FPSWorkerHeadAppearance::EvaluateOutpostResidency(
        World->GetTimeSeconds(), Dist, bHasView, bMatchesRole,
        /*bForceKeep*/ false, /*bHiddenResting*/ GetResearchAnim()==EScientistResearchAnim::Rest && Dist>3500., LastVisualNeededAt);

    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::Release)
    {
        if (bAppearanceApplied || VisualLoadHandle.IsValid())
        {
            ReleaseAppearance();
        }
        return;
    }
    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::PreloadOnly)
    {
        if (!bMatchesRole)
        {
            EnsureVisualPreload();
        }
        return;
    }
    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::KeepOrHydrate && !bMatchesRole)
    {
        EnsureVisualPreload();
        if (!VisualLoadHandle.IsValid() || VisualLoadHandle->HasLoadCompleted()) ApplyAppearance();
    }

    if (!bAppearanceApplied || !HeadMesh->GetSkeletalMeshAsset() || !bHasView) return;
    FPSWorkerHeadAppearance::UpdateWorkerHeadDetail(HeadMesh, HeadGrooms, static_cast<float>(Dist), bHasView, !IsHidden());
    if (Playback.bSleeping)
        for (auto& Groom : HeadGrooms) if (IsValid(Groom) && Groom->IsComponentTickEnabled()) Groom->SetComponentTickEnabled(false);
    // Keep URO disabled on HeadMesh (and on BodyMesh while LOD0 Head/Grooms are active) so CopyPoseFromMesh & HairStrands never drift!
    const bool bNearDetail = (HeadMesh && HeadMesh->GetForcedLOD() == 1);
    if (BodyMesh && BodyMesh->bEnableUpdateRateOptimizations != !bNearDetail)
    {
        BodyMesh->bEnableUpdateRateOptimizations = !bNearDetail;
    }
    if (HeadMesh && HeadMesh->bEnableUpdateRateOptimizations)
    {
        HeadMesh->bEnableUpdateRateOptimizations = false;
    }
}

void AMountainObservatoryAssistant::SetAssistantRole(EObservatoryAssistantRole InRole)
{
    if (!HasAuthority()) return;
    const uint8 NextRole = static_cast<uint8>(InRole);
    if (ReplicatedRole == NextRole) return;
    if(NetDormancy>DORM_Awake) SetNetDormancy(DORM_Awake);
    ReplicatedRole = NextRole;
    if (HasActorBegunPlay() && GetNetMode() != NM_DedicatedServer)
    {
        UpdateHeadDetail();
    }
    ForceNetUpdate();
}

void AMountainObservatoryAssistant::SetResearchAnim(EScientistResearchAnim InAnim, bool bForceNextSeq)
{
    if (!HasAuthority()) return;
    if (InAnim!=EScientistResearchAnim::Rest && InAnim>EScientistResearchAnim::WriteCalc)
        InAnim=EScientistResearchAnim::StandingIdle;
    if (!bForceNextSeq && Playback.State()==InAnim) return;
    if (NetDormancy>DORM_Awake) SetNetDormancy(DORM_Awake);
    Playback.Set(InAnim,GetWorld()->GetTimeSeconds());
    PushAnimState(false);
    ForceNetUpdate();
    if (Playback.bSleeping && HasActorBegunPlay()) SetNetDormancy(DORM_DormantAll);
}

void AMountainObservatoryAssistant::OnRep_AssistantRole()
{
    if (GetNetMode() != NM_DedicatedServer && HasActorBegunPlay())
    {
        UpdateHeadDetail();
    }
}

void AMountainObservatoryAssistant::OnRep_ResearchAnim()
{
    PushAnimState(false);
}

void AMountainObservatoryAssistant::ClearHeadGrooms()
{
    for (TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
    {
        if (IsValid(Groom))
        {
            Groom->DestroyComponent();
        }
    }
    HeadGrooms.Reset();
}

void AMountainObservatoryAssistant::UpdateBookBinding()
{
    const bool Reading=bBookInRange && GetResearchAnim()==(GetAssistantRole()==EObservatoryAssistantRole::Male3F ?
        EScientistResearchAnim::WriteCalc : EScientistResearchAnim::StudyNotes);
    if(Reading && !BookPoseHandle.IsValid() && FieldBook->GetStaticMesh())
        BookPoseHandle=BodyMesh->RegisterOnBoneTransformsFinalizedDelegate(
            FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this,&AMountainObservatoryAssistant::UpdateBookPose));
    if(!Reading && BookPoseHandle.IsValid())
    {
        BodyMesh->UnregisterOnBoneTransformsFinalizedDelegate(BookPoseHandle);
        BookPoseHandle.Reset();
        FieldBook->SetVisibility(false);
    }
}

void AMountainObservatoryAssistant::PushAnimState(bool bSnapImmediate)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (UObservatoryScientistAnimInstance* Anim = AssistantAnim.Get())
    {
        const bool Resting=Playback.bSleeping;
        BodyMesh->SetComponentTickEnabled(!Resting);
        if (HeadMesh) HeadMesh->SetComponentTickEnabled(!Resting);
        for (auto& Groom : HeadGrooms)
            if (IsValid(Groom)) Groom->SetComponentTickEnabled(!Resting && Groom->IsVisible() && !Groom->bHiddenInGame);
        UpdateBookBinding();
        Anim->ClipStartTime=Playback.StartedAt;
        Anim->SetResearchState(Playback.Pose,Playback.Sequence,bSnapImmediate || Resting);
        auto& Timers=GetWorld()->GetTimerManager();
        Timers.ClearTimer(SleepPoseTimer);
        if (Resting)
        {
            // Wait until all initial movement/role notifications have been applied.
            SleepPoseTimer=Timers.SetTimerForNextTick(this,&AMountainObservatoryAssistant::CommitSleepPose);
        }
    }
}

void AMountainObservatoryAssistant::ApplyAppearance()
{
    if (GetNetMode() == NM_DedicatedServer || !BodyMesh || !HeadMesh) return;
    if (bAppearanceApplied && AppliedRole == ReplicatedRole) return;

    ClearHeadGrooms();

    const bool bFemale = (GetAssistantRole() == EObservatoryAssistantRole::Female2F);
    const TCHAR* BodyPath = bFemale ? ObservatoryAssistantAssets::FemaleBodySK : ObservatoryAssistantAssets::MaleBodySK;
    USkeletalMesh* BodySK = LoadObject<USkeletalMesh>(nullptr, BodyPath);
    if (!BodySK)
    {
        UE_LOG(LogTemp, Error, TEXT("OBS_ASSISTANT missing BodySK: %s"), BodyPath);
        return;
    }

    FieldBook->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,ObservatoryAssistantAssets::FieldBookPath));
    BodyMesh->SetSkeletalMeshAsset(BodySK);
    BodyMesh->SetVisibility(true, false);
    BodyMesh->SetComponentTickEnabled(true);
    BodyMesh->bVisibleInRayTracing = false;
    BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    BodyMesh->SetAnimInstanceClass(UObservatoryScientistAnimInstance::StaticClass());
    if (auto* Anim = Cast<UObservatoryScientistAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->IdleClip = ObservatoryAssistantAssets::LoadOptionalAnim(
            bFemale ? ObservatoryAssistantAssets::FemaleIdleAnim : ObservatoryAssistantAssets::MaleIdleAnim);
        Anim->StudyNotesClip = ObservatoryAssistantAssets::LoadOptionalAnim(
            bFemale ? ObservatoryAssistantAssets::FemaleReadAnim : ObservatoryAssistantAssets::MaleObserveAnim);
        Anim->WriteCalcClip = ObservatoryAssistantAssets::LoadOptionalAnim(
            bFemale ? ObservatoryAssistantAssets::FemalePonderAnim : ObservatoryAssistantAssets::MaleNotesAnim);
        Anim->PonderChinClip = nullptr;
        Anim->InspectAstrolabeClip = nullptr;
        Anim->ConversationPlayer = nullptr;
        AssistantAnim = Anim;
        PushAnimState(true);
    }
    if (BodyMesh->IsRegistered() && !BodyMesh->IsRunningParallelEvaluation())
    {
        BodyMesh->RefreshBoneTransforms();
    }

    // Bind real modular customizable head via UFPSPlayerHeadAnimInstance (CopyPoseFromMesh over exact 342-bone rest parity).
    const TCHAR* HeadPath = FPSFaceCatalog::CustomizableHeadMeshPathFor(bFemale);
    USkeletalMesh* HeadSK = LoadObject<USkeletalMesh>(nullptr, HeadPath);
    if (!HeadSK)
    {
        UE_LOG(LogTemp, Error, TEXT("OBS_ASSISTANT missing customizable head mesh: %s"), HeadPath);
        bAppearanceApplied = true;
        AppliedRole = ReplicatedRole;
        return;
    }

    // CRITICAL (R8 Worker Hair Standard): Enable SkinCacheUsage BEFORE SetSkeletalMeshAsset and mark render state dirty
    // so FGPUSkinCache feeds CopyPoseFromMesh + MFC_* morph deformations directly to bound HairStrands Grooms from frame 0!
    HeadMesh->SetLeaderPoseComponent(nullptr);
    HeadMesh->SetupAttachment(BodyMesh);
    HeadMesh->SetRelativeTransform(FTransform::Identity);
    HeadMesh->SkinCacheUsage.Init(ESkinCacheUsage::Enabled, FMath::Max(1, HeadSK->GetLODNum()));
    HeadMesh->SetSkeletalMeshAsset(HeadSK);
    HeadMesh->SetVisibility(true, false);
    HeadMesh->SetForcedLOD(1); // Keep LOD0 active while Groom is visible so 40 MFC_* morphs & HairStrands never pop/offset
    HeadMesh->SetDisablePostProcessBlueprint(true);
    HeadMesh->bUseAttachParentBound = true;
    HeadMesh->bEnableUpdateRateOptimizations = false;
    HeadMesh->bVisibleInRayTracing = false;
    HeadMesh->MarkRenderStateDirty();

    if (bFemale)
    {
        if (auto* EyeL = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::FemaleEyeLMaterialPath))
        {
            HeadMesh->SetMaterialByName(TEXT("eyeLeft_shader_shader"), EyeL);
        }
        if (auto* EyeR = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::FemaleEyeRMaterialPath))
        {
            HeadMesh->SetMaterialByName(TEXT("eyeRight_shader_shader"), EyeR);
        }
    }
    else
    {
        if (auto* FaceMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::FaceMaterialPath))
        {
            HeadMesh->SetMaterialByName(TEXT("lambert1"), FaceMat);
        }
        if (auto* EyeMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::EyeMaterialPath))
        {
            HeadMesh->SetMaterialByName(TEXT("mat_eye"), EyeMat);
        }
    }

    HeadMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    HeadMesh->SetAnimInstanceClass(UFPSPlayerHeadAnimInstance::StaticClass());
    HeadMesh->InitAnim(true);
    HeadMesh->SetComponentTickEnabled(GetResearchAnim()!=EScientistResearchAnim::Rest);
    HeadMesh->AddTickPrerequisiteComponent(BodyMesh);

    const FFPSFaceCustomization FaceSpec = bFemale
        ? ObservatoryAssistantAssets::BuildFemaleCFaceSpec()
        : ObservatoryAssistantAssets::BuildMaleBFaceSpec();
    UMaterialInterface* HairMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::HairMaterialPathFor(bFemale));

    if (bFemale)
    {
        // Female C: curl lashes + slight_arch brows + bob_curly chestnut hair
        const auto& LashOpt = FPSFaceCatalog::FemaleEyelashStyles[FMath::Min<uint8>(FaceSpec.BeardStyleId, FPSFaceCatalog::BeardStyleCount - 1)];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, LashOpt.GroomAssetPath, LashOpt.BindingAssetPath, HairMat, TEXT("HeadEyelashes")))
        {
            HeadGrooms.Add(G);
        }
        const auto& BrowOpt = FPSFaceCatalog::FemaleEyebrowStyles[FMath::Min<uint8>(FaceSpec.EyebrowStyleId, FPSFaceCatalog::EyebrowStyleCount - 1)];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, BrowOpt.GroomAssetPath, BrowOpt.BindingAssetPath, HairMat, TEXT("HeadEyebrows")))
        {
            HeadGrooms.Add(G);
        }
        const int32 HairIdx = FPSFaceCatalog::FindHairIndex(FName(TEXT("bob_curly")), true);
        const auto& HairOpt = FPSFaceCatalog::FemaleHairStyles[FMath::Clamp(HairIdx,0,int32(UE_ARRAY_COUNT(FPSFaceCatalog::FemaleHairStyles))-1)];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, HairOpt.GroomAssetPath, HairOpt.BindingAssetPath, HairMat, TEXT("HeadScalpHair")))
        {
            HeadGrooms.Add(G);
        }
    }
    else
    {
        // Male B: default sparse lashes + slight_arch brows + short_stubble beard + swept_up dark-brown hair
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, FPSFaceCatalog::EyelashGroomPath, FPSFaceCatalog::EyelashBindingPath, HairMat, TEXT("HeadEyelashes")))
        {
            HeadGrooms.Add(G);
        }
        const auto& BrowOpt = FPSFaceCatalog::EyebrowStyles[FMath::Min<uint8>(FaceSpec.EyebrowStyleId, FPSFaceCatalog::EyebrowStyleCount - 1)];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, BrowOpt.GroomAssetPath, BrowOpt.BindingAssetPath, HairMat, TEXT("HeadEyebrows")))
        {
            HeadGrooms.Add(G);
        }
        const auto& BeardOpt = FPSFaceCatalog::BeardStyles[FMath::Min<uint8>(FaceSpec.BeardStyleId, FPSFaceCatalog::BeardStyleCount - 1)];
        if (BeardOpt.GroomAssetPath && BeardOpt.BindingAssetPath)
        {
            if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, BeardOpt.GroomAssetPath, BeardOpt.BindingAssetPath, HairMat, TEXT("HeadBeard")))
            {
                HeadGrooms.Add(G);
            }
        }
        const int32 HairIdx = FPSFaceCatalog::FindHairIndex(FName(TEXT("swept_up")), false);
        const auto& HairOpt = FPSFaceCatalog::HairStyles[FMath::Clamp(HairIdx,0,int32(UE_ARRAY_COUNT(FPSFaceCatalog::HairStyles))-1)];
        if (UGroomComponent* G = ObservatoryAssistantAssets::SpawnAssistantGroom(this, HeadMesh, HairOpt.GroomAssetPath, HairOpt.BindingAssetPath, HairMat, TEXT("HeadScalpHair")))
        {
            HeadGrooms.Add(G);
        }
    }

    // Apply all modular morph targets, iris eye tint, skin tone, and calibrated hair/brow/beard color.
    FPSFaceCustomizationApply::ApplyAll(HeadMesh, BodyMesh, HeadGrooms, FaceSpec);
    if (!bFemale)
    {
        // Tuck upper-chest/clavicle head skirt cleanly inside Male Option 1 stand collar.
        HeadMesh->SetMorphTarget(TEXT("MFC_WorkerCollarTuck"), 1.0f);
    }
    if (HeadMesh->IsRegistered() && !HeadMesh->IsRunningParallelEvaluation())
    {
        HeadMesh->RefreshBoneTransforms();
    }
    HeadMesh->MarkRenderStateDirty();
    HeadMesh->MarkRenderDynamicDataDirty();
    for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
    {
        if (IsValid(Groom))
        {
            Groom->MarkRenderStateDirty();
        }
    }

    bAppearanceApplied = true;
    AppliedRole = ReplicatedRole;
}

// Cosmetic only. Updated with the evaluated pose, including client URO, never by RPC.
void AMountainObservatoryAssistant::UpdateBookPose()
{
    const UStaticMesh* Mesh=FieldBook->GetStaticMesh();
    if(!Mesh) return;
    const FVector L=BodyMesh->GetSocketTransform(TEXT("hand_l"),RTS_Component).GetLocation();
    const FVector R=BodyMesh->GetSocketTransform(TEXT("hand_r"),RTS_Component).GetLocation();
    if(GetAssistantRole()==EObservatoryAssistantRole::Male3F)
    {
        // R7: the left palm carries the cover. The right hand may stop the
        // reveal if it is too low, but its writing strokes never move the page.
        const FQuat Page(FVector::ForwardVector,FMath::DegreesToRadians(16.));
        const double ClearHeight=Page.UnrotateVector(R-L).Z;
        const double Open=FMath::SmoothStep(0.,6.,22.-L.X) *
            FMath::SmoothStep(29.,36.,L.Y) * FMath::SmoothStep(13.,16.,ClearHeight);
        FieldBook->SetVisibility(Open>.02);
        if(Open<=.02) return;
        const FBoxSphereBounds Box=Mesh->GetBounds();
        const double Size=26./FMath::Max(1.,2.*Box.BoxExtent.X);
        const FVector Scale(Size*Open,Size,Size);
        // Unfold away from the grip, leaving the spine edge and thickness fixed.
        const FVector Support=L+Page.RotateVector(FVector(-2.75-13.*Open,6.,5.30));
        const FVector Origin=Support-Page.RotateVector(Box.Origin*Scale);
        FieldBook->SetRelativeTransform(FTransform(Page,Origin,Scale));
        return;
    }
    // R8 ledger: both palms support the cover. During a late join or an
    // interrupted chin gesture, wait for both wrists to meet in the grip plane.
    const FVector Mid=(L+R)*.5;
    const double Open=FMath::SmoothStep(0.,6.4,37.-(L.X-R.X)) *
        FMath::SmoothStep(23.,28.,FMath::Min(L.Y,R.Y)) *
        (1.-FMath::SmoothStep(.24,.56,FMath::Abs(L.Z-R.Z))) *
        (1.-FMath::SmoothStep(.68,1.08,FMath::Abs(L.Y-R.Y)));
    FieldBook->SetVisibility(Open>.02);
    if(Open<=.02) return;

    const double Raise=FMath::Clamp((Mid.Z-107.)/7.6,0.,1.);
    const FQuat Pitch(FVector::ForwardVector,FMath::DegreesToRadians(5.+15.*Raise));
    const FQuat Tilt=Pitch*FQuat(FVector::RightVector,FMath::DegreesToRadians(.68));
    const auto Box=Mesh->GetBounds();
    const double Size=23.4/FMath::Max(1.,2.*Box.BoxExtent.X);
    const FVector Scale(Size,Size*Open,Size);
    // Rest the cover on the higher palm, even in the last blended frames.
    const double PalmLift=.5*FMath::Abs(Pitch.UnrotateVector(L-R).Z);
    const FVector Center=Mid+Tilt.RotateVector(FVector(0.,6.3,5.985+PalmLift));
    FieldBook->SetRelativeTransform(FTransform(Tilt,Center-Tilt.RotateVector(Box.Origin*Scale),Scale));
}


void AMountainObservatoryAssistant::CommitSleepPose()
{
    if (!Playback.bSleeping || !bAppearanceApplied || !BodyMesh || !BodyMesh->IsRegistered()) return;
    if (BodyMesh->IsRunningParallelEvaluation() || (HeadMesh && HeadMesh->IsRunningParallelEvaluation()))
    {
        SleepPoseTimer=GetWorld()->GetTimerManager().SetTimerForNextTick(this,&AMountainObservatoryAssistant::CommitSleepPose);
        return;
    }
    // Initializing the mesh can consume the snap before the proxy is allowed
    // to update again. Reapply it for this single offscreen evaluation.
    if(auto* Anim=Cast<UObservatoryScientistAnimInstance>(BodyMesh->GetAnimInstance()))
        Anim->SetResearchState(Playback.Pose,Playback.Sequence,true);
    const bool UseURO=BodyMesh->bEnableUpdateRateOptimizations;
    BodyMesh->bEnableUpdateRateOptimizations=false;
    BodyMesh->TickAnimation(0.001f,false);
    BodyMesh->RefreshBoneTransforms();
    BodyMesh->bEnableUpdateRateOptimizations=UseURO;
    BodyMesh->SetComponentTickEnabled(false);
    if(HeadMesh && HeadMesh->IsRegistered() && HeadMesh->GetSkeletalMeshAsset())
    {
        HeadMesh->TickAnimation(0.f,false);
        HeadMesh->RefreshBoneTransforms();
        HeadMesh->SetComponentTickEnabled(false);
    }
    for (auto& Groom : HeadGrooms) if(IsValid(Groom)) Groom->SetComponentTickEnabled(false);
}
