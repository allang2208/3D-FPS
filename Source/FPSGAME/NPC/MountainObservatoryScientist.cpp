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
    const TCHAR* BodySK = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/SK_Obs_Scientist_R6.SK_Obs_Scientist_R6");
    const TCHAR* WalkAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R4_Walk.A_Obs_Scientist_R4_Walk");
    const TCHAR* AscendAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R6_Rise.A_Obs_Scientist_R6_Rise");
    const TCHAR* DescendAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R6_Descent.A_Obs_Scientist_R6_Descent");
    const TCHAR* SeatedWorkAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R6_SeatedWork.A_Obs_Scientist_R6_SeatedWork");
    const TCHAR* StandUpAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R6_StandUp.A_Obs_Scientist_R6_StandUp");
    const TCHAR* SitDownAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R6_SitDown.A_Obs_Scientist_R6_SitDown");
    const TCHAR* IdleAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R4_StandingIdle.A_Obs_Scientist_R4_StandingIdle");
    const TCHAR* StudyNotesAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R4_StudyNotes.A_Obs_Scientist_R4_StudyNotes");
    const TCHAR* WriteCalcAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R4_LogReadings.A_Obs_Scientist_R4_LogReadings");
    const TCHAR* PonderChinAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R6_PonderChin.A_Obs_Scientist_R6_PonderChin");
    const TCHAR* InspectAstrolabeAnim = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/A_Obs_Scientist_R6_ObserveSky.A_Obs_Scientist_R6_ObserveSky");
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
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    bReplicates = true;
    bAlwaysRelevant = false;
    SetNetCullDistanceSquared(FMath::Square(16000.f));
    SetReplicateMovement(true);
    GetReplicatedMovement_Mutable().LocationQuantizationLevel=EVectorQuantization::RoundTwoDecimals;
    GetReplicatedMovement_Mutable().RotationQuantizationLevel=ERotatorQuantization::ShortComponents;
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
    VisualPivot = CreateDefaultSubobject<USceneComponent>(TEXT("VisualPivot"));
    VisualPivot->SetupAttachment(Capsule);
    BodyMesh->SetupAttachment(VisualPivot);
    BodyMesh->AddTickPrerequisiteActor(this);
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
    DOREPLIFETIME(AMountainObservatoryScientist, Playback);
}

// Never delay collision, authority or interactions. Only the remote visual catches up.
void AMountainObservatoryScientist::OnRep_ReplicatedMovement()
{
    const FTransform Before = VisualPivot->GetComponentTransform();
    Super::OnRep_ReplicatedMovement();
    const bool Smooth = HasActorBegunPlay() && bAppearanceApplied && GetNetMode()==NM_Client &&
        GetResearchAnim()!=EScientistResearchAnim::Rest &&
        FVector::DistSquared(Before.GetLocation(),GetActorLocation()) < FMath::Square(65.);
    if(Smooth) VisualPivot->SetWorldTransform(Before);
    else VisualPivot->SetRelativeTransform(FTransform::Identity);
    SetActorTickEnabled(Smooth);
    if (Playback.bSleeping && bAppearanceApplied) PushAnimState(true);
}

void AMountainObservatoryScientist::Tick(float Dt)
{
    Super::Tick(Dt);
    const FVector Offset=FMath::VInterpTo(VisualPivot->GetRelativeLocation(),FVector::ZeroVector,Dt,16.f);
    const FRotator Rotation=FMath::RInterpTo(VisualPivot->GetRelativeRotation(),FRotator::ZeroRotator,Dt,16.f);
    if((Offset.IsNearlyZero(.08) && Rotation.IsNearlyZero(.1)) || GetResearchAnim()==EScientistResearchAnim::Rest)
    {
        VisualPivot->SetRelativeTransform(FTransform::Identity);
        SetActorTickEnabled(false);
        return;
    }
    VisualPivot->SetRelativeLocationAndRotation(Offset,Rotation);
}

void AMountainObservatoryScientist::BeginPlay()
{
    Super::BeginPlay();
    if(!bAppearanceApplied) BodyMesh->SetComponentTickEnabled(false);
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
    Paths.Reserve(12);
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
    AddOptional(ObservatoryScientistAssets::WalkAnim);
    AddOptional(ObservatoryScientistAssets::AscendAnim);
    AddOptional(ObservatoryScientistAssets::DescendAnim);
    AddOptional(ObservatoryScientistAssets::SeatedWorkAnim);
    AddOptional(ObservatoryScientistAssets::StandUpAnim);
    AddOptional(ObservatoryScientistAssets::SitDownAnim);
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
    if (UWorld* World=GetWorld()) World->GetTimerManager().ClearTimer(SleepPoseTimer);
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
    if (!bHasView && !bAppearanceApplied && !LocalConversationViewer.IsValid()) return;
    const FPSWorkerHeadAppearance::EOutpostVisualAction Action = FPSWorkerHeadAppearance::EvaluateOutpostResidency(
        World->GetTimeSeconds(), Dist, bHasView, bAppearanceApplied,
        /*bForceKeep*/ LocalConversationViewer.IsValid(), /*bHiddenResting*/ GetResearchAnim()==EScientistResearchAnim::Rest && Dist>3500., LastVisualNeededAt);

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
    if(NetDormancy>DORM_Awake) SetNetDormancy(DORM_Awake);
    if(!bInRescued) Talkers.Reset();
    bRescued = bInRescued;
    ForceNetUpdate();
}

void AMountainObservatoryScientist::SetStationedInStudy2F(bool bInStudy2F)
{
    if (!HasAuthority()) return;
    if (bStationedInStudy2F == bInStudy2F) return;
    if(NetDormancy>DORM_Awake) SetNetDormancy(DORM_Awake);
    bStationedInStudy2F = bInStudy2F;
    ForceNetUpdate();
}

void AMountainObservatoryScientist::SetResearchAnim(EScientistResearchAnim InAnim, bool bForceNextSeq)
{
    if (!HasAuthority()) return;
    if (!bForceNextSeq && Playback.State()==InAnim) return;
    if (NetDormancy>DORM_Awake) SetNetDormancy(DORM_Awake);
    const bool Moving=InAnim==EScientistResearchAnim::Walk || InAnim==EScientistResearchAnim::SitDown ||
        InAnim==EScientistResearchAnim::StandUp;
    SetNetUpdateFrequency(Moving ? 20.f : 1.f);
    Playback.Set(InAnim,GetWorld()->GetTimeSeconds());
    PushAnimState(false);
    ForceNetUpdate();
    if (Playback.bSleeping && HasActorBegunPlay()) SetNetDormancy(DORM_DormantAll);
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
    if(Playback.bSleeping)
    {
        VisualPivot->SetRelativeTransform(FTransform::Identity);
        SetActorTickEnabled(false);
    }
    if (UObservatoryScientistAnimInstance* Anim = ScientistAnim.Get())
    {
        const bool Resting=Playback.bSleeping;
        BodyMesh->SetComponentTickEnabled(!Resting);
        Anim->ClipStartTime=Playback.StartedAt;
        Anim->SetResearchState(Playback.Pose,Playback.Sequence,bSnapImmediate || Resting);
        auto& Timers=GetWorld()->GetTimerManager();
        Timers.ClearTimer(SleepPoseTimer);
        if (Resting)
        {
            // Wait until all initial movement/role notifications have been applied.
            SleepPoseTimer=Timers.SetTimerForNextTick(this,&AMountainObservatoryScientist::CommitSleepPose);
        }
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
        Anim->WalkClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::WalkAnim);
        Anim->AscendClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::AscendAnim);
        Anim->DescendClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::DescendAnim);
        Anim->SeatedWorkClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::SeatedWorkAnim);
        Anim->StandUpClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::StandUpAnim);
        Anim->SitDownClip = ObservatoryScientistAssets::LoadOptionalAnim(ObservatoryScientistAssets::SitDownAnim);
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

void AMountainObservatoryScientist::SetConversationParticipant(APlayerController* PC,bool bTalking)
{
    if(!HasAuthority() || !PC) return;
    if(bTalking)
    {
        Talkers.Add(PC);
        if(GetResearchAnim()==EScientistResearchAnim::Walk) SetResearchAnim(EScientistResearchAnim::StandingIdle);
    }
    else Talkers.Remove(PC);
}

bool AMountainObservatoryScientist::HasConversation()
{
    for(auto It=Talkers.CreateIterator(); It; ++It)
    {
        const APlayerController* Controller=It->Get();
        if(!Controller || !IsValid(Controller->GetPawn())) It.RemoveCurrent();
    }
    return !Talkers.IsEmpty();
}


void AMountainObservatoryScientist::CommitSleepPose()
{
    if (!Playback.bSleeping || !bAppearanceApplied || !BodyMesh || !BodyMesh->IsRegistered()) return;
    if (BodyMesh->IsRunningParallelEvaluation())
    {
        SleepPoseTimer=GetWorld()->GetTimerManager().SetTimerForNextTick(this,&AMountainObservatoryScientist::CommitSleepPose);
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
}
