#include "CookingWorldView.h"
#include "CookingTabletopTypes.h"
#include "WorkstationViewRestore.h"
#include "../PostProcessShaderGuardSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "VoxelBuildPrefabActor.h"

namespace
{
const FSoftObjectPath HoverOutlinePath(TEXT("/Game/Building/CookingWorkbench20261207/Materials/M_CookingHoverOutline.M_CookingHoverOutline"));

// Local render-only camera clearance radii around any cooking workbench (Tavern OR player-built!).
constexpr double BenchClearanceRadiusCm = 440.0;
constexpr double SightlineClearanceRadiusCm = 220.0;
constexpr float OcclusionScanIntervalSec = 0.12f;
}

ACookingWorldView::ACookingWorldView()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    SetReplicates(false);
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("CookingViewRoot"));
    Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("CookingTableCamera"));
    Camera->SetupAttachment(RootComponent);
    Camera->FieldOfView = CookingTabletop::FieldOfView;
}

bool ACookingWorldView::Prepare(APlayerController* Player, UStaticMeshComponent* StationMesh)
{
    if (!Player || !Player->IsLocalController() || !StationMesh || GetNetMode() == NM_DedicatedServer)
    {
        return false;
    }
    PC = Player;
    BenchMesh = StationMesh;
    SetOwner(Player);
    SetActorTransform(StationMesh->GetComponentTransform());
    AttachToComponent(StationMesh, FAttachmentTransformRules::KeepWorldTransform);

    const FRotator LookRot = (CookingTabletop::Aim - CookingTabletop::Eye).Rotation();
    Camera->SetRelativeLocationAndRotation(CookingTabletop::Eye, LookRot);
    Camera->FieldOfView = CookingTabletop::FieldOfView;
    bCuttingBoardView = false;
    CuttingViewBlend = 0.f;

    if (auto* Outline = Cast<UMaterialInterface>(HoverOutlinePath.TryLoad()))
    {
        UFPSPostProcessShaderGuardSubsystem::SetCameraBlendable(GetWorld(), Camera, Outline, 1.f);
    }
    return true;
}

void ACookingWorldView::Enter()
{
    if (bEntered || !PC.IsValid()) return;
    PreviousView = PC->GetViewTarget();
    WorkingPawn = PC->GetPawn();
    bEntered = true;
    OcclusionScanAccum = 0.f;

    if (WorkingPawn.IsValid())
    {
        ColdSteelWorkstationView::BeginIdle(this, WorkingPawn.Get());
    }

    // Immediately hide local player pawn + any nearby NPCs/characters from THIS client's camera view only!
    UpdateCameraOcclusionHiding();
    SetActorTickEnabled(true);
    PC->SetViewTargetWithBlend(this, 0.28f, VTBlend_Cubic);
}

void ACookingWorldView::SetCuttingBoardView(bool bEnabled)
{
    bCuttingBoardView = bEnabled;
}

void ACookingWorldView::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    if (!bEntered || !PC.IsValid()) return;

    // Smooth camera transition between Main Stove Tabletop POV and Vertical Overhead Carving-Board Prep POV!
    const float TargetBlend = bCuttingBoardView ? 1.f : 0.f;
    if (!FMath::IsNearlyEqual(CuttingViewBlend, TargetBlend, 1e-4f) && Camera)
    {
        CuttingViewBlend = FMath::FInterpConstantTo(CuttingViewBlend, TargetBlend, FMath::Min(DeltaTime, 0.1f), 4.8f);
        const float E = FMath::SmoothStep(0.f, 1.f, CuttingViewBlend);
        const FVector Pos = FMath::Lerp(CookingTabletop::Eye, CookingTabletop::CuttingBoardEye, E);
        const FQuat MainQ = (CookingTabletop::Aim - CookingTabletop::Eye).Rotation().Quaternion();
        const FQuat CutQ = (CookingTabletop::CuttingBoardAim - CookingTabletop::CuttingBoardEye).Rotation().Quaternion();
        Camera->SetRelativeLocationAndRotation(Pos, FQuat::Slerp(MainQ, CutQ, E));
        Camera->FieldOfView = FMath::Lerp(CookingTabletop::FieldOfView, CookingTabletop::CuttingBoardFieldOfView, E);
    }

    OcclusionScanAccum += DeltaTime;
    if (OcclusionScanAccum >= OcclusionScanIntervalSec)
    {
        OcclusionScanAccum = 0.f;
        UpdateCameraOcclusionHiding();
    }
}

void ACookingWorldView::UpdateCameraOcclusionHiding()
{
    APlayerController* Player = PC.Get();
    UWorld* World = GetWorld();
    if (!Player || !World || GetNetMode() == NM_DedicatedServer) return;

    const FVector BenchWorld = BenchMesh.IsValid() ? BenchMesh->GetComponentLocation() : GetActorLocation();
    const FVector EyeWorld = Camera ? Camera->GetComponentLocation() : GetActorLocation();
    const FVector AimWorld = BenchMesh.IsValid()
        ? BenchMesh->GetComponentTransform().TransformPosition(CookingTabletop::Aim)
        : BenchWorld;
    const double BenchRadiusSq = BenchClearanceRadiusCm * BenchClearanceRadiusCm;
    const double SightRadiusSq = SightlineClearanceRadiusCm * SightlineClearanceRadiusCm;

    TSet<TWeakObjectPtr<AActor>> DesiredHidden;
    auto CollectWithAttachments = [&DesiredHidden](AActor* Target)
    {
        if (!IsValid(Target)) return;
        DesiredHidden.Add(Target);
        TArray<AActor*> Attached;
        Target->GetAttachedActors(Attached, true, true);
        for (AActor* Child : Attached)
        {
            if (IsValid(Child)) DesiredHidden.Add(Child);
        }
    };

    // 1. Always suppress our own pawn locally via PC->HiddenActors (matching WoodworkingWorldView standard)
    if (WorkingPawn.IsValid())
    {
        CollectWithAttachments(WorkingPawn.Get());
    }

    // 2. Suppress any nearby NPC (AActor or ACharacter w/ SkeletalMeshComponent: Chef Barnaby, villagers, workers,
    //    bards, innkeepers, mounts, teammates, etc.) within workbench/sightline clearance.
    //    Purely local FSceneView render exclusion via PC->HiddenActors: NEVER alters bHidden, collision, AI, patrol,
    //    or other multiplayer clients' ability to see & interact with the NPC!
    const AActor* BenchOwner = BenchMesh.IsValid() ? BenchMesh->GetOwner() : nullptr;
    for (TActorIterator<AActor> It(World); It; ++It)
    {
        AActor* Candidate = *It;
        if (!IsValid(Candidate) || Candidate == this || Candidate == BenchOwner || Candidate == WorkingPawn.Get())
            continue;
        if (Candidate->GetAttachParentActor() != nullptr) continue; // Attached children follow parent collection
        if (Candidate->IsA<AVoxelBuildPrefabActor>()) continue;
        const bool bIsNpcOrCharacter = Candidate->IsA<APawn>() || (Candidate->FindComponentByClass<USkeletalMeshComponent>() != nullptr);
        if (!bIsNpcOrCharacter) continue;

        const FVector Loc = Candidate->GetActorLocation();
        const bool bNearBench = FVector::DistSquared(Loc, BenchWorld) <= BenchRadiusSq;
        const FVector ClosestOnSight = FMath::ClosestPointOnSegment(Loc, EyeWorld, AimWorld);
        const bool bBlockingSight = FVector::DistSquared(Loc, ClosestOnSight) <= SightRadiusSq;
        if (bNearBench || bBlockingSight)
        {
            CollectWithAttachments(Candidate);
        }
    }

    // Remove actors that walked safely away from the workbench/sightline
    for (auto It = LocallyHiddenActors.CreateIterator(); It; ++It)
    {
        AActor* Existing = It->Get();
        if (!Existing || !DesiredHidden.Contains(*It))
        {
            if (Existing)
            {
                Player->HiddenActors.Remove(Existing);
            }
            It.RemoveCurrent();
        }
    }

    // Add newly-entering actors ONLY if not already in HiddenActors (so we never clobber another system's entries!)
    for (const TWeakObjectPtr<AActor>& WeakActor : DesiredHidden)
    {
        AActor* Target = WeakActor.Get();
        if (!Target || LocallyHiddenActors.Contains(WeakActor)) continue;
        if (!Player->HiddenActors.Contains(Target))
        {
            Player->HiddenActors.Add(Target);
            LocallyHiddenActors.Add(WeakActor);
        }
    }
}

void ACookingWorldView::ClearCameraOcclusionHiding()
{
    if (APlayerController* Player = PC.Get())
    {
        for (const TWeakObjectPtr<AActor>& WeakActor : LocallyHiddenActors)
        {
            if (AActor* Target = WeakActor.Get())
            {
                Player->HiddenActors.Remove(Target);
            }
        }
    }
    LocallyHiddenActors.Reset();
}

void ACookingWorldView::Leave()
{
    RestorePlayer();
}

void ACookingWorldView::RestorePlayer()
{
    if (!bEntered) return;
    bEntered = false;
    bCuttingBoardView = false;
    CuttingViewBlend = 0.f;
    SetActorTickEnabled(false);
    ClearCameraOcclusionHiding();
    UFPSPostProcessShaderGuardSubsystem::ClearCameraBlendables(GetWorld(), Camera);
    ColdSteelWorkstationView::Restore(PC.Get(), this, WorkingPawn.Get(), PreviousView.Get(), 0.22f);
    PreviousView.Reset();
    WorkingPawn.Reset();
    BenchMesh.Reset();
}

void ACookingWorldView::EndPlay(const EEndPlayReason::Type Reason)
{
    RestorePlayer();
    Super::EndPlay(Reason);
}
