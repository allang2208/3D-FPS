#include "MountainObservatoryScientist.h"
#include "../WorldGeneration/FPSWorkerHeadAppearance.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"

namespace ObservatoryScientistAssets
{
    const TCHAR* BodySK = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/SK_Obs_Scientist.SK_Obs_Scientist");
    const TCHAR* IdleAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/A_Obs_Scientist_StandingIdle.A_Obs_Scientist_StandingIdle");
    const TCHAR* StudyNotesAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_StudyNotes.A_Obs_Scientist_StudyNotes");
    const TCHAR* WriteCalcAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_WriteCalc.A_Obs_Scientist_WriteCalc");
    const TCHAR* PonderChinAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_PonderChin.A_Obs_Scientist_PonderChin");
    const TCHAR* InspectAstrolabeAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_InspectAstrolabe.A_Obs_Scientist_InspectAstrolabe");
    constexpr float MaxDrawDistCm = 12000.f;

    UAnimSequence* LoadOptionalAnim(const TCHAR* ObjectPath)
    {
        const FString PackagePath = FPackageName::ObjectPathToPackageName(FString(ObjectPath));
        if (!FPackageName::DoesPackageExist(PackagePath))
        {
            return nullptr;
        }
        return LoadObject<UAnimSequence>(nullptr, ObjectPath);
    }
}

AMountainObservatoryScientist::AMountainObservatoryScientist()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = true;
    bAlwaysRelevant = true;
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
    // SK_Obs_Scientist faces +Y in UE asset space -> yaw -90 deg aligns character forward with actor +X!
    BodyMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -CapsuleHalfHeight), FRotator(0.f, -90.f, 0.f));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->SetGenerateOverlapEvents(false);
    BodyMesh->SetReceivesDecals(false);
    BodyMesh->bVisibleInRayTracing = false;
    BodyMesh->SetCastShadow(true);
    BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    BodyMesh->bEnableUpdateRateOptimizations = true;
    BodyMesh->LDMaxDrawDistance = ObservatoryScientistAssets::MaxDrawDistCm;
}

void AMountainObservatoryScientist::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMountainObservatoryScientist, bRescued);
    DOREPLIFETIME(AMountainObservatoryScientist, bStationedInStudy2F);
    DOREPLIFETIME(AMountainObservatoryScientist, ReplicatedResearchAnim);
    DOREPLIFETIME(AMountainObservatoryScientist, ReplicatedAnimSeq);
}

void AMountainObservatoryScientist::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (BodyMesh)
        {
            BodyMesh->SetSkeletalMeshAsset(nullptr);
            BodyMesh->SetVisibility(false);
            BodyMesh->SetComponentTickEnabled(false);
        }
        return;
    }
    UpdateVisualResidency();
    if (UWorld* World = GetWorld(); World && World->IsGameWorld())
    {
        World->GetTimerManager().SetTimer(
            ResidencyTimer, this, &AMountainObservatoryScientist::UpdateVisualResidency, 1.0f, true);
    }
}

void AMountainObservatoryScientist::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(ResidencyTimer);
    }
    ReleaseAppearance();
    Super::EndPlay(EndPlayReason);
}

void AMountainObservatoryScientist::EnsureVisualPreload()
{
    if (GetNetMode() == NM_DedicatedServer || VisualLoadHandle.IsValid()) return;
    TArray<FSoftObjectPath> Paths;
    Paths.Reserve(6);
    Paths.AddUnique(FSoftObjectPath(ObservatoryScientistAssets::BodySK));
    Paths.AddUnique(FSoftObjectPath(ObservatoryScientistAssets::IdleAnim));
    auto AddOptional = [&Paths](const TCHAR* ObjectPath)
    {
        const FString PackagePath = FPackageName::ObjectPathToPackageName(FString(ObjectPath));
        if (FPackageName::DoesPackageExist(PackagePath))
        {
            Paths.AddUnique(FSoftObjectPath(ObjectPath));
        }
    };
    AddOptional(ObservatoryScientistAssets::StudyNotesAnim);
    AddOptional(ObservatoryScientistAssets::WriteCalcAnim);
    AddOptional(ObservatoryScientistAssets::PonderChinAnim);
    AddOptional(ObservatoryScientistAssets::InspectAstrolabeAnim);

    VisualLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            UpdateVisualResidency();
        }));
}

void AMountainObservatoryScientist::ReleaseAppearance()
{
    if (VisualLoadHandle.IsValid())
    {
        VisualLoadHandle->CancelHandle();
        VisualLoadHandle.Reset();
    }
    if (BodyMesh)
    {
        BodyMesh->SetAnimInstanceClass(nullptr);
        BodyMesh->SetSkeletalMeshAsset(nullptr);
        BodyMesh->SetVisibility(false, true);
        BodyMesh->SetComponentTickEnabled(false);
        BodyMesh->MarkRenderStateDirty();
    }
    ScientistAnim.Reset();
    bAppearanceApplied = false;
}

void AMountainObservatoryScientist::UpdateVisualResidency()
{
    if (GetNetMode() == NM_DedicatedServer || !BodyMesh) return;
    UWorld* World = GetWorld();
    if (!World || !World->IsGameWorld()) return;

    bool bHasView = false;
    const double Dist = VillagePresentationView::Distance(*World, GetActorLocation(), 0., &bHasView);
    const FPSWorkerHeadAppearance::EOutpostVisualAction Action = FPSWorkerHeadAppearance::EvaluateOutpostResidency(
        World->GetTimeSeconds(), Dist, bHasView, bAppearanceApplied,
        /*bForceKeep*/ LocalConversationViewer.IsValid(), /*bHiddenResting*/ false, LastVisualNeededAt);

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
        if (!bAppearanceApplied)
        {
            EnsureVisualPreload();
        }
        return;
    }
    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::KeepOrHydrate && !bAppearanceApplied)
    {
        if (!bHasView || LocalConversationViewer.IsValid())
        {
            ApplyAppearance();
        }
        else
        {
            EnsureVisualPreload();
            if (!VisualLoadHandle.IsValid() || VisualLoadHandle->HasLoadCompleted())
            {
                ApplyAppearance();
            }
        }
    }
}

void AMountainObservatoryScientist::SetRescued(bool bInRescued)
{
    if (!HasAuthority()) return;
    if (bRescued == bInRescued) return;
    bRescued = bInRescued;
    ForceNetUpdate();
}

void AMountainObservatoryScientist::SetStationedInStudy2F(bool bInStudy2F)
{
    if (!HasAuthority()) return;
    if (bStationedInStudy2F == bInStudy2F) return;
    bStationedInStudy2F = bInStudy2F;
    ForceNetUpdate();
}

void AMountainObservatoryScientist::SetResearchAnim(EScientistResearchAnim InAnim, bool bForceNextSeq)
{
    if (!HasAuthority()) return;
    const uint8 NextVal = static_cast<uint8>(InAnim);
    if (!bForceNextSeq && ReplicatedResearchAnim == NextVal) return;
    ReplicatedResearchAnim = NextVal;
    ++ReplicatedAnimSeq;
    PushAnimState(false);
    ForceNetUpdate();
}

void AMountainObservatoryScientist::OnRep_ResearchAnim()
{
    PushAnimState(false);
}

void AMountainObservatoryScientist::SetLocalConversation(APlayerController* Viewer)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (Viewer && !Viewer->IsLocalController()) return;
    LocalConversationViewer = Viewer;
    if (Viewer && !bAppearanceApplied)
    {
        UpdateVisualResidency();
    }
    if (UObservatoryScientistAnimInstance* Anim = ScientistAnim.Get())
    {
        Anim->ConversationPlayer = LocalConversationViewer;
    }
}

void AMountainObservatoryScientist::PushAnimState(bool bSnapImmediate)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (UObservatoryScientistAnimInstance* Anim = ScientistAnim.Get())
    {
        const uint8 Clamped = FMath::Min<uint8>(ReplicatedResearchAnim, static_cast<uint8>(EScientistResearchAnim::InspectAstrolabe));
        Anim->SetResearchState(static_cast<EScientistResearchAnim>(Clamped), ReplicatedAnimSeq, bSnapImmediate);
    }
}

void AMountainObservatoryScientist::ApplyAppearance()
{
    if (bAppearanceApplied || GetNetMode() == NM_DedicatedServer || !BodyMesh) return;

    USkeletalMesh* MeshAsset = LoadObject<USkeletalMesh>(nullptr, ObservatoryScientistAssets::BodySK);
    if (!MeshAsset)
    {
        UE_LOG(LogTemp, Error, TEXT("OBSERVATORY_SCIENTIST missing BodySK: %s"), ObservatoryScientistAssets::BodySK);
        return;
    }
    BodyMesh->SetSkeletalMeshAsset(MeshAsset);
    BodyMesh->SetVisibility(true, false);
    BodyMesh->SetComponentTickEnabled(true);
    BodyMesh->bVisibleInRayTracing = false;

    UAnimSequence* IdleClip = LoadObject<UAnimSequence>(nullptr, ObservatoryScientistAssets::IdleAnim);
    if (!IdleClip)
    {
        UE_LOG(LogTemp, Warning, TEXT("OBSERVATORY_SCIENTIST missing IdleAnim: %s"), ObservatoryScientistAssets::IdleAnim);
    }

    BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    BodyMesh->SetAnimInstanceClass(UObservatoryScientistAnimInstance::StaticClass());
    if (auto* Anim = Cast<UObservatoryScientistAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->IdleClip = IdleClip;
        Anim->StudyNotesClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::StudyNotesAnim);
        Anim->WriteCalcClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::WriteCalcAnim);
        Anim->PonderChinClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::PonderChinAnim);
        Anim->InspectAstrolabeClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::InspectAstrolabeAnim);
        Anim->ConversationPlayer = LocalConversationViewer;
        ScientistAnim = Anim;
        PushAnimState(true);
    }
    if (BodyMesh->IsRegistered() && !BodyMesh->IsRunningParallelEvaluation())
    {
        BodyMesh->TickAnimation(0.f, false);
        BodyMesh->RefreshBoneTransforms();
    }
    bAppearanceApplied = true;
}
