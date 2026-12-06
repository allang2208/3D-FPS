#include "VillageTailorClerk.h"

#include "ResidentConversation.h"
#include "VillageResidentDetail.h"
#include "../UI/ResidentHighlightSubsystem.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"

void FTailorClerkHemTickFunction::ExecuteTick(
    float DeltaTime,
    ELevelTick TickType,
    ENamedThreads::Type CurrentThread,
    const FGraphEventRef& MyCompletionGraphEvent)
{
    if (Target && IsValid(Target) && TickType != LEVELTICK_ViewportsOnly)
    {
        Target->UpdateHemConform(DeltaTime);
    }
}

namespace
{
const FSoftObjectPath TailorClerkMesh(TEXT("/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/SK_VillageTailorClerk.SK_VillageTailorClerk"));
const FSoftObjectPath TailorClerkIdlePoise(TEXT("/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/Animations/A_TailorClerk_IdlePoise.A_TailorClerk_IdlePoise"));
const FSoftObjectPath TailorClerkIdleInspect(TEXT("/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/Animations/A_TailorClerk_IdleInspect.A_TailorClerk_IdleInspect"));
const FSoftObjectPath TailorClerkIdleWelcome(TEXT("/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/Animations/A_TailorClerk_IdleWelcome.A_TailorClerk_IdleWelcome"));
const FSoftObjectPath TailorClerkWalk(TEXT("/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/Animations/A_TailorClerk_Walk.A_TailorClerk_Walk"));

struct FTailorShopStop
{
    FVector FloorPoint;
    float Facing;
    ETailorClerkAnimState RestPose;
};

// Ground-floor centimetres in Village_08_TailorShop's local frame (front door at (0,0,0),
// interior X in [-415, +415], Y in [0, 880]). Every stop maintains >= 65 cm clearance from
// Counter (X=-3..223, Y=569..651), ArmorStands ((+/-165, 265) r=55), BoltRack (-383, 225),
// GarmentRack (380, 240), StairSupportCol (14..30, 770..786), and SW Workbench (-268, 756).
const FTailorShopStop TailorStops[] = {
    {{ 108., 705., 0.},  -90.f, ETailorClerkAnimState::IdlePoise},    // 0: Counter service position (spawn)
    {{ -65., 700., 0.},  -90.f, ETailorClerkAnimState::IdlePoise},    // 1: Staff aisle west of counter
    {{   0., 445., 0.},  -90.f, ETailorClerkAnimState::IdleWelcome},  // 2: Central showroom greeting spot
    {{-292., 235., 0.},  180.f, ETailorClerkAnimState::IdleInspect},  // 3: West fabric bolt cabinet
    {{-315., 448., 0.},  180.f, ETailorClerkAnimState::IdleInspect},  // 4: West pattern drafting board
    {{ 285., 245., 0.},    0.f, ETailorClerkAnimState::IdleInspect},  // 5: East hung garment rack
    {{-235., 595., 0.},  105.f, ETailorClerkAnimState::IdleInspect},  // 6: SW tailoring workbench aisle
    {{ 108., 492., 0.},   90.f, ETailorClerkAnimState::IdleInspect},  // 7: Front display side of showcase counter
};

constexpr float TailorWalkSpeed = 85.f;
constexpr float TailorWalkLoopStrideCm = 238.f; // 1:1 exact match to A_TailorClerk_Walk 2-cycle L->R->L loop (119 cm/cycle @ 85 cm/s)
constexpr float TailorRampSeconds = 0.46f;      // Smooth C2 zero-jerk S-curve ramp for unhurried organic start & stop!
// Keep Chaos Cloth + LOD0 lock strictly inside/immediately outside the 8.3x9.0m shop (<=13.5m) so cloth suspends
// and releases LOD0 cleanly BEFORE UVillageResidentDetail's 14.0m URO threshold kicks in (zero URO/Cloth conflict!).
constexpr float TailorClothEnableDistCm = 1150.f;
constexpr float TailorClothDisableDistCm = 1350.f;

// C2 smooth-step velocity profile (v(u) = V*(3u^2 - 2u^3), zero jerk at departure, cruise entry & stop!).
double TailorTravel(double Elapsed, double Length, double& Duration)
{
    Duration = 0.;
    if (Length <= UE_SMALL_NUMBER) return 0.;
    const double Acceleration = TailorWalkSpeed / TailorRampSeconds;
    const double Ramp = FMath::Min(double(TailorRampSeconds), FMath::Sqrt(Length / Acceleration));
    const double PeakSpeed = Acceleration * Ramp;
    Duration = Length / PeakSpeed + Ramp;
    if (Elapsed <= 0.) return 0.;
    if (Elapsed >= Duration) return Length;
    if (Elapsed < Ramp)
    {
        const double U = Elapsed / Ramp;
        return PeakSpeed * Ramp * (U * U * U - 0.5 * U * U * U * U);
    }
    const double Remaining = Duration - Elapsed;
    if (Remaining < Ramp)
    {
        const double U = Remaining / Ramp;
        return Length - PeakSpeed * Ramp * (U * U * U - 0.5 * U * U * U * U);
    }
    return PeakSpeed * (Elapsed - 0.5 * Ramp);
}
}

FTransform AVillageTailorClerk::GetStandingTransform(const AActor& TailorShopSite)
{
    const FTransform Local(FRotator(0., TailorStops[0].Facing, 0.), TailorStops[0].FloorPoint);
    return Local * TailorShopSite.GetActorTransform();
}

AVillageTailorClerk::AVillageTailorClerk()
{
    bReplicates = true;
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    SetCanBeDamaged(false);
    Tags.Append({TEXT("NPC"), TEXT("Friendly"), TEXT("VillageTailorClerk"), TEXT("VillageResident.NoRayTracing")});

    auto* Feet = CreateDefaultSubobject<USceneComponent>(TEXT("StandingPoint"));
    SetRootComponent(Feet);

    Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("StandingCapsule"));
    Capsule->SetupAttachment(Feet);
    Capsule->InitCapsuleSize(26.f, 84.f);
    Capsule->SetRelativeLocation(FVector(0., 0., 84.));
    Capsule->SetCollisionObjectType(ECC_WorldDynamic);
    Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
    Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Capsule->SetGenerateOverlapEvents(false);
    Capsule->SetCanEverAffectNavigation(false);

    Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("TailorClerkBody"));
    Body->SetupAttachment(Feet);
    Body->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetGenerateOverlapEvents(false);
    Body->SetCanEverAffectNavigation(false);
    Body->bVisibleInRayTracing = false;
    Body->bComponentUseFixedSkelBounds = true;
    Body->SetBoundsScale(1.2f);
    Body->LDMaxDrawDistance = 4200.f;
    Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    Body->ClothBlendWeight = 0.f;
    Body->AddTickPrerequisiteActor(this);
}

void AVillageTailorClerk::BeginPlay()
{
    Super::BeginPlay();
    UResidentHighlightSubsystem::RegisterShopkeeper(*this);

    if (HasAuthority())
    {
        // Recover immutable shop coordinate frame from spawn standing point (Stop 0).
        const FQuat ShopRotation = GetActorQuat() * FRotator(0., -TailorStops[0].Facing, 0.).Quaternion();
        ShopFrame = FTransform(ShopRotation, FRepMovement::RebaseOntoZeroOrigin(GetActorLocation(), this), GetActorScale3D());
        ShopFrame.AddToTranslation(-ShopFrame.TransformVector(TailorStops[0].FloorPoint));
        PublishLeg(GetActorLocation(), GetActorRotation().Yaw, TailorStops[0].RestPose);
        WaitAtStop(FMath::FRandRange(4.5f, 8.5f));
    }
    else if (bHaveRoamLeg)
    {
        SetActorTickEnabled(true);
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        UVillageResidentDetail::Attach(
            *this,
            TArray<FSoftObjectPath>{TailorClerkMesh, TailorClerkIdlePoise, TailorClerkIdleInspect, TailorClerkIdleWelcome, TailorClerkWalk},
            FStreamableDelegate::CreateUObject(this, &AVillageTailorClerk::ApplyAppearance),
            {Body.Get()},
            FSimpleDelegate::CreateWeakLambda(this, [this]
            {
                TeardownHemConform();
                IdlePoiseClip = nullptr;
                IdleInspectClip = nullptr;
                IdleWelcomeClip = nullptr;
                WalkClip = nullptr;
                bWantClothSim = false;
                bClothSimActive = false;
                ClothBlendCurrent = 0.f;
                if (Body) Body->SetForcedLOD(0);
                if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(ClothCheckTimer);
            }));
    }
}

void AVillageTailorClerk::ApplyAppearance()
{
    if (GetNetMode() == NM_DedicatedServer) return;
    auto* Mesh = Cast<USkeletalMesh>(TailorClerkMesh.ResolveObject());
    IdlePoiseClip = Cast<UAnimSequence>(TailorClerkIdlePoise.ResolveObject());
    IdleInspectClip = Cast<UAnimSequence>(TailorClerkIdleInspect.ResolveObject());
    IdleWelcomeClip = Cast<UAnimSequence>(TailorClerkIdleWelcome.ResolveObject());
    WalkClip = Cast<UAnimSequence>(TailorClerkWalk.ResolveObject());
    if (!Mesh || !IdlePoiseClip)
    {
        UE_LOG(LogTemp, Error, TEXT("Village tailor clerk appearance missing (mesh=%d idlePoise=%d)."),
            Mesh != nullptr, IdlePoiseClip != nullptr);
        return;
    }

    Body->SetSkeletalMeshAsset(Mesh);
    Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    Body->SetAnimInstanceClass(UTailorClerkAnimInstance::StaticClass());
    if (auto* Anim = Cast<UTailorClerkAnimInstance>(Body->GetAnimInstance()))
    {
        Anim->IdlePoiseClip = IdlePoiseClip;
        Anim->IdleInspectClip = IdleInspectClip ? IdleInspectClip : IdlePoiseClip;
        Anim->IdleWelcomeClip = IdleWelcomeClip ? IdleWelcomeClip : IdlePoiseClip;
        Anim->WalkClip = WalkClip;
        Anim->DesiredState = static_cast<ETailorClerkAnimState>(RoamLeg.RestPose);
        Anim->StopRestPose = static_cast<ETailorClerkAnimState>(RoamLeg.RestPose);
        Anim->ArrivalGestureSerial = LocalArrivalGestureSerial;
        Anim->AuthoredWalkLoopDistanceCm = TailorWalkLoopStrideCm;
        Anim->ConversationPlayer = LocalTalker;
        Anim->bSnapImmediate = true;
    }

    // Start cloth suspended & ramp smoothly on first proximity hit (zero startup cloth pop!).
    Body->ClothBlendWeight = 0.f;
    Body->SuspendClothingSimulation();
    Body->SetForcedLOD(0);
    bWantClothSim = false;
    bClothSimActive = false;
    ClothBlendCurrent = 0.f;

    InitializeHemConform();

    if (UWorld* W = GetWorld())
    {
        W->GetTimerManager().SetTimer(ClothCheckTimer, this, &AVillageTailorClerk::UpdateClothHysteresis, 0.25f, true, 0.05f);
    }
    UpdateClothHysteresis();
}

void AVillageTailorClerk::InitializeHemConform()
{
    TeardownHemConform();
    if (GetNetMode() == NM_DedicatedServer || !Body || !Body->GetSkeletalMeshAsset()) return;

    HemEnvelope.Initialize(Body);
    if (!HemEnvelope.bReady) return;

    const auto& Mats = Body->GetSkeletalMeshAsset()->GetMaterials();
    for (int32 SlotIdx = 0; SlotIdx < Mats.Num(); ++SlotIdx)
    {
        if (Mats[SlotIdx].MaterialSlotName != FName(TEXT("TC_DarkTights"))) continue;
        float Supported = 0.f;
        UMaterialInterface* Mat = Body->GetMaterial(SlotIdx);
        if (!Mat || !Mat->GetScalarParameterValue(FMaterialParameterInfo(TEXT("RobeHemStrength")), Supported)) break;

        TightsHemMID = Body->CreateDynamicMaterialInstance(SlotIdx);
        if (!TightsHemMID) break;

        TightsHemMID->InitializeScalarParameterAndGetIndex(TEXT("RobeHemStrength"), 0.f, TightsHemStrengthIndex);
        TightsHemMID->InitializeVectorParameterAndGetIndex(TEXT("RobeHemShape"), FLinearColor(16.f, 2.f, 8.f, 1.f), TightsHemShapeIndex);
        TightsHemPointIndices.Reset(FFPSRobeHemEnvelope::PointCount);
        for (int32 I = 0; I < FFPSRobeHemEnvelope::PointCount; ++I)
        {
            int32 ParamIdx = INDEX_NONE;
            TightsHemMID->InitializeVectorParameterAndGetIndex(
                FName(*FString::Printf(TEXT("RobeHemPoint%d"), I)), FLinearColor::Black, ParamIdx);
            TightsHemPointIndices.Add(ParamIdx);
        }
        TightsHemLastStrength = -1.f;
        break;
    }

    if (!TightsHemMID) return;

    if (ULevel* Level = GetLevel())
    {
        HemTick.Target = this;
        HemTick.bCanEverTick = true;
        HemTick.bStartWithTickEnabled = true;
        HemTick.TickGroup = TG_LastDemotable;
        HemTick.RegisterTickFunction(Level);
        HemTick.AddPrerequisite(Body, Body->PrimaryComponentTick);
        HemTick.AddPrerequisite(Body, Body->ClothTickFunction);
        HemTick.AddPrerequisite(Body, Body->ClothEndTickFunction);
        bHemTickRegistered = true;
    }
    UpdateHemConform(0.f);
}

void AVillageTailorClerk::TeardownHemConform()
{
    if (bHemTickRegistered)
    {
        if (Body)
        {
            HemTick.RemovePrerequisite(Body, Body->PrimaryComponentTick);
            HemTick.RemovePrerequisite(Body, Body->ClothTickFunction);
            HemTick.RemovePrerequisite(Body, Body->ClothEndTickFunction);
        }
        HemTick.UnRegisterTickFunction();
        bHemTickRegistered = false;
    }
    HemTick.Target = nullptr;
    TightsHemMID = nullptr;
    TightsHemPointIndices.Reset();
    TightsHemStrengthIndex = INDEX_NONE;
    TightsHemShapeIndex = INDEX_NONE;
    TightsHemLastStrength = -1.f;
    HemEnvelope.bReady = false;
}

void AVillageTailorClerk::UpdateHemConform(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer || !Body || !TightsHemMID || !HemEnvelope.bReady) return;
    // Save sampling cost only when far, cloth suspended, and off-screen; never clear logical coverage on off-screen!
    if (!bClothSimActive && !bWantClothSim && !Body->WasRecentlyRendered(1.f)) return;

    HemEnvelope.Update(false, DeltaSeconds);
    if (HemEnvelope.Strength <= 0.f && TightsHemLastStrength <= 0.f) return;

    if (HemEnvelope.Strength > 0.f)
    {
        for (int32 I = 0; I < TightsHemPointIndices.Num(); ++I)
        {
            const FVector& P = HemEnvelope.Points[I];
            TightsHemMID->SetVectorParameterByIndex(TightsHemPointIndices[I], FLinearColor(P.X, P.Y, P.Z, 1.f));
        }
        TightsHemMID->SetVectorParameterByIndex(
            TightsHemShapeIndex,
            FLinearColor(HemEnvelope.AnkleCut, 1.0f * HemEnvelope.Scale, 6.0f * HemEnvelope.Scale, HemEnvelope.Scale));
    }
    TightsHemMID->SetScalarParameterByIndex(TightsHemStrengthIndex, HemEnvelope.Strength);
    TightsHemLastStrength = HemEnvelope.Strength;
}

void AVillageTailorClerk::UpdateClothHysteresis()
{
    if (GetNetMode() == NM_DedicatedServer || !Body || !Body->GetSkeletalMeshAsset()) return;
    UWorld* W = GetWorld();
    bool bHasViewer = false;
    const double Dist = W ? VillagePresentationView::Distance(*W, GetActorLocation(), 0., &bHasViewer) : double(MAX_flt);
    const double DistSq = bHasViewer ? FMath::Square(Dist) : double(MAX_flt);

    if (!bWantClothSim && DistSq <= FMath::Square(double(TailorClothEnableDistCm)))
    {
        bWantClothSim = true;
        bClothSimActive = true;
        // Lock LOD0 (SetForcedLOD(1)) while Chaos Cloth is active — cloth is bound on LOD0!
        Body->SetForcedLOD(1);
        Body->bEnableUpdateRateOptimizations = false;
        Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        ClothBlendCurrent = 0.f;
        Body->ClothBlendWeight = 0.f;
        Body->ForceClothNextUpdateTeleportAndReset();
        Body->ResumeClothingSimulation();
        SetActorTickEnabled(true);
    }
    else if (bWantClothSim && DistSq >= FMath::Square(double(TailorClothDisableDistCm)))
    {
        // Smoothly ramp ClothBlendWeight to 0 in Tick before suspending & releasing LOD0!
        bWantClothSim = false;
        SetActorTickEnabled(true);
    }
}

double AVillageTailorClerk::ServerNow() const
{
    const auto* State = GetWorld() ? GetWorld()->GetGameState() : nullptr;
    return State ? State->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.);
}

void AVillageTailorClerk::SetLocalConversation(APlayerController* Player)
{
    if (Player && !Player->IsLocalController()) return;
    LocalTalker = Player;
    if (auto* Anim = Body ? Cast<UTailorClerkAnimInstance>(Body->GetAnimInstance()) : nullptr)
    {
        Anim->ConversationPlayer = Player;
        if (Player) Anim->DesiredState = ETailorClerkAnimState::IdleWelcome;
    }
    if (Player) SetActorTickEnabled(true);
}

void AVillageTailorClerk::SetConversationParticipant(APlayerController* Player, bool bTalking)
{
    if (!HasAuthority() || !Player) return;
    if (bTalking)
    {
        Talkers.Add(Player);
        PublishLeg(GetActorLocation(), GetActorRotation().Yaw, ETailorClerkAnimState::IdleWelcome);
        WaitAtStop(1.f);
    }
    else if (Talkers.Remove(Player) && Talkers.IsEmpty())
    {
        WaitAtStop(FMath::FRandRange(3.5f, 6.5f));
    }
}

bool AVillageTailorClerk::CanWalkBetween(const FVector& From, const FVector& To) const
{
    const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
    const float Radius = Capsule->GetScaledCapsuleRadius();
    const FVector Center(0., 0., HalfHeight);
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, FMath::Max(Radius, HalfHeight - 3.f));
    FCollisionQueryParams Query(SCENE_QUERY_STAT(TailorClerkWalk), false, this);
    Query.bFindInitialOverlaps = true;
    const UWorld* World = GetWorld();
    return World
        && !World->SweepTestByChannel(From + Center, To + Center, FQuat::Identity, ECC_Pawn, Shape, Query)
        && !World->SweepTestByObjectType(From + Center, To + Center, FQuat::Identity,
            FCollisionObjectQueryParams(ECC_Pawn), Shape, Query);
}

void AVillageTailorClerk::ChooseNextStop()
{
    for (auto It = Talkers.CreateIterator(); It; ++It)
        if (!It->IsValid() || !It->Get()->GetPawn()) It.RemoveCurrent();
    if (!Talkers.IsEmpty())
    {
        WaitAtStop(1.f);
        return;
    }

    // Pause empty-shop roaming sweeps & replicated RoamLeg traffic when no player is within 60 m.
    const FVector Here = GetActorLocation();
    if (UWorld* World = GetWorld())
    {
        bool bPlayerNearShop = false;
        const double NearSq = FMath::Square(6000.0);
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            const APlayerController* PC = It->Get();
            const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
            if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), Here) <= NearSq)
            {
                bPlayerNearShop = true;
                break;
            }
        }
        if (!bPlayerNearShop)
        {
            WaitAtStop(3.0f);
            return;
        }
    }
    TArray<int32, TInlineAllocator<UE_ARRAY_COUNT(TailorStops)>> Options;
    for (int32 I = 0; I < UE_ARRAY_COUNT(TailorStops); ++I) Options.Add(I);
    for (int32 I = Options.Num() - 1; I > 0; --I) Options.Swap(I, FMath::RandRange(0, I));
    const int32 PrevIdx = Options.Find(PreviousStop);
    if (PrevIdx != INDEX_NONE) Options.Swap(PrevIdx, Options.Num() - 1);

    for (int32 Stop : Options)
    {
        const FVector Point = FRepMovement::RebaseOntoLocalOrigin(ShopFrame.TransformPosition(TailorStops[Stop].FloorPoint), this);
        const double Distance = FVector::Dist2D(Here, Point);
        if (Distance < 12. || Distance > 340. || !CanWalkBetween(Here, Point)) continue;
        TargetStop = Stop;
        PublishLeg(Point, (Point - Here).Rotation().Yaw, TailorStops[Stop].RestPose);
        return;
    }
    WaitAtStop(FMath::FRandRange(1.5f, 3.0f));
}

void AVillageTailorClerk::WaitAtStop(float Delay)
{
    TargetStop = INDEX_NONE;
    if (UWorld* W = GetWorld())
    {
        W->GetTimerManager().SetTimer(NextStopTimer, this, &AVillageTailorClerk::ChooseNextStop, Delay);
    }
}

void AVillageTailorClerk::PublishLeg(const FVector& Target, float TargetYaw, ETailorClerkAnimState RestPose)
{
    RoamLeg.Start = FRepMovement::RebaseOntoZeroOrigin(GetActorLocation(), this);
    RoamLeg.End = FRepMovement::RebaseOntoZeroOrigin(Target, this);
    RoamLeg.StartYaw = GetActorRotation().Yaw;
    RoamLeg.EndYaw = TargetYaw;
    RoamLeg.RestPose = static_cast<uint8>(RestPose);
    RoamLeg.ServerTime = ServerNow();
    bHaveRoamLeg = true;
    bArrivalGestureQueuedForLeg = false;
    SetActorTickEnabled(true);
    ForceNetUpdate();
}

void AVillageTailorClerk::OnRep_RoamLeg()
{
    bHaveRoamLeg = true;
    bArrivalGestureQueuedForLeg = false;
    SetActorTickEnabled(true);
}

void AVillageTailorClerk::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AVillageTailorClerk, RoamLeg);
}

void AVillageTailorClerk::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    // Smoothly ramp Chaos Cloth weight after resume & before suspend (zero pop + releases LOD0 when suspended!)
    bool bClothRamping = false;
    if (GetNetMode() != NM_DedicatedServer && Body && (bClothSimActive || bWantClothSim))
    {
        const float TargetCloth = bWantClothSim ? 1.f : 0.f;
        const float Rate = bWantClothSim ? (1.f / 0.40f) : 4.f;
        ClothBlendCurrent = FMath::FInterpConstantTo(ClothBlendCurrent, TargetCloth, FMath::Clamp(DeltaSeconds, 0.f, 0.1f), Rate);
        Body->ClothBlendWeight = ClothBlendCurrent;
        if (!bWantClothSim && ClothBlendCurrent <= 0.f)
        {
            bClothSimActive = false;
            Body->SuspendClothingSimulation();
            Body->SetForcedLOD(0);
            Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        }
        bClothRamping = !FMath::IsNearlyEqual(ClothBlendCurrent, TargetCloth);
    }

    if (!bHaveRoamLeg)
    {
        if (!bClothRamping) SetActorTickEnabled(false);
        return;
    }

    const FVector Start = FRepMovement::RebaseOntoLocalOrigin(RoamLeg.Start, this);
    const FVector End = FRepMovement::RebaseOntoLocalOrigin(RoamLeg.End, this);
    const FVector Path = End - Start;
    const double Length = Path.Size();
    if (!HasAuthority() && LocalTalker.IsValid() && Length > 0.15)
    {
        UpdateAnimation(DeltaSeconds, 0.f, 0.f, 0.f, 0.f, false, 0.f, 0.f, 0.f);
        return;
    }

    const double Elapsed = FMath::Max(0., ServerNow() - RoamLeg.ServerTime);
    const float Turn = FMath::FindDeltaAngleDegrees(RoamLeg.StartYaw, RoamLeg.EndYaw);
    const float AbsTurn = FMath::Abs(Turn);
    // Unhurried, feminine foot-planted pivot duration (0.24 s small turn -> 0.78 s half-turn)
    const double TurnTime = (AbsTurn < 3.f)
        ? 0.
        : double(FMath::GetMappedRangeValueClamped(FVector2D(0., 180.), FVector2D(0.24, 0.78), AbsTurn));
    const double TurnAlpha = TurnTime > UE_SMALL_NUMBER ? FMath::Clamp(Elapsed / TurnTime, 0., 1.) : 1.;
    const float PrevYaw = GetActorRotation().Yaw;
    const float BodyTravelDeg = Turn * static_cast<float>(FMath::SmoothStep(0., 1., TurnAlpha));
    const float Yaw = RoamLeg.StartYaw + BodyTravelDeg;

    // Eliminate sideways crab-walking: pivot cleanly on planted feet until within ~22 deg of travel heading,
    // then flow organically straight into the first forward stride!
    double WalkStartDelay = TurnTime;
    if (Length > 12.)
    {
        WalkStartDelay = (AbsTurn > 24.f) ? (TurnTime * (1.0 - 22.0 / double(AbsTurn))) : 0.0;
    }
    double WalkTime = 0.;
    const double Travel = TailorTravel(Elapsed - WalkStartDelay, Length, WalkTime);
    const FVector Sample = Start + Path.GetSafeNormal() * Travel;
    const FVector Before = GetActorLocation();
    // On multiplayer client late-join or net-relevancy re-entry (>2.4 m stale delta), snap directly to the
    // authoritative sample + reset cloth rather than sliding through solid showroom counters & armor stands.
    const bool bClientSnap = !HasAuthority() && FVector::DistSquared(Before, Sample) > FMath::Square(240.0);
    const FVector Next = (HasAuthority() || bClientSnap)
        ? Sample
        : FMath::VInterpConstantTo(Before, Sample, DeltaSeconds, 2.f * TailorWalkSpeed);
    const bool bAdvancing = !Before.Equals(Next, 0.015f);
    const bool bBlocked = HasAuthority() && bAdvancing && !CanWalkBetween(Before, Next);
    SetActorLocationAndRotation(bBlocked ? Before : Next, FRotator(0., Yaw, 0.));
    if (bClientSnap && bClothSimActive && Body)
    {
        Body->ForceClothNextUpdateTeleportAndReset();
    }

    const float Moved2D = static_cast<float>(FVector::Dist2D(Before, GetActorLocation()));
    const float Speed = DeltaSeconds > UE_SMALL_NUMBER ? Moved2D / DeltaSeconds : 0.f;
    const float SignedTurnSpeed = DeltaSeconds > UE_SMALL_NUMBER
        ? FMath::FindDeltaAngleDegrees(PrevYaw, Yaw) / DeltaSeconds
        : 0.f;
    const float RemainingDist = static_cast<float>(FMath::Max(0., Length - Travel));
    // Engage Two-Bone IK foot-planted stepping during in-place turns (smoothly faded out in anim proxy as WalkWeight rises!)
    const bool bPivotActive = (TurnTime > UE_SMALL_NUMBER) && (TurnAlpha < 0.999);

    const double LegFinishTime = FMath::Max(TurnTime, WalkStartDelay + WalkTime);
    const bool bArrived = Elapsed >= LegFinishTime && GetActorLocation().Equals(End, 0.15f);

    // Queue one-shot arrival gesture ONCE on stationary rest legs after finishing arrival pivot
    if (GetNetMode() != NM_DedicatedServer && Length <= 12. && !bArrivalGestureQueuedForLeg && Elapsed >= TurnTime)
    {
        bArrivalGestureQueuedForLeg = true;
        ++LocalArrivalGestureSerial;
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        UpdateAnimation(DeltaSeconds, Moved2D, Speed, RemainingDist, SignedTurnSpeed,
            bPivotActive, Turn, static_cast<float>(TurnAlpha), BodyTravelDeg);
    }

    if (HasAuthority() && TargetStop != INDEX_NONE && (bBlocked || bArrived))
    {
        float RestYaw = GetActorRotation().Yaw;
        ETailorClerkAnimState RestPose = ETailorClerkAnimState::IdlePoise;
        if (bArrived)
        {
            RestYaw = ShopFrame.Rotator().Yaw + TailorStops[TargetStop].Facing;
            RestPose = TailorStops[TargetStop].RestPose;
        }
        PreviousStop = TargetStop;
        PublishLeg(GetActorLocation(), RestYaw, RestPose);
        WaitAtStop(bBlocked ? FMath::FRandRange(1.5f, 3.0f) : FMath::FRandRange(6.5f, 14.5f));
    }
    else if (bArrived && Elapsed >= LegFinishTime + 0.75 && Speed < 1.f && FMath::Abs(SignedTurnSpeed) < 2.f
             && !bPivotActive && !bClothRamping && !LocalTalker.IsValid())
    {
        SetActorTickEnabled(false);
    }
}

void AVillageTailorClerk::UpdateAnimation(
    float DeltaSeconds,
    float MovedDistCm,
    float SpeedCmPerSec,
    float RemainingDistCm,
    float SignedTurnSpeedDegPerSec,
    bool bPivotActive,
    float PivotAngleDeg,
    float PivotAlpha,
    float PivotBodyTravelDeg)
{
    auto* Anim = Body ? Cast<UTailorClerkAnimInstance>(Body->GetAnimInstance()) : nullptr;
    if (!Anim) return;

    Anim->ConversationPlayer = LocalTalker;
    Anim->AuthoredWalkLoopDistanceCm = TailorWalkLoopStrideCm;
    Anim->MoveSpeedCmPerSec = SpeedCmPerSec;
    Anim->WalkDistanceDeltaCm += MovedDistCm;
    Anim->RemainingWalkDistCm = RemainingDistCm;
    Anim->SignedTurnSpeedDegPerSec = SignedTurnSpeedDegPerSec;
    Anim->bPatrolPivotActive = bPivotActive;
    Anim->PatrolPivotAngleDeg = PivotAngleDeg;
    Anim->PatrolPivotAlpha = PivotAlpha;
    Anim->PatrolPivotBodyTravelDeg = PivotBodyTravelDeg;
    Anim->ArrivalGestureSerial = LocalArrivalGestureSerial;

    const uint8 Raw = FMath::Min<uint8>(RoamLeg.RestPose, static_cast<uint8>(ETailorClerkAnimState::IdleWelcome));
    Anim->StopRestPose = static_cast<ETailorClerkAnimState>(Raw);

    if (LocalTalker.IsValid())
    {
        Anim->DesiredState = ETailorClerkAnimState::IdleWelcome;
    }
    else if (WalkClip && SpeedCmPerSec > 3.f)
    {
        Anim->DesiredState = ETailorClerkAnimState::Walk;
    }
    else
    {
        Anim->DesiredState = Anim->StopRestPose;
    }
}

void AVillageTailorClerk::EndPlay(EEndPlayReason::Type Reason)
{
    TeardownHemConform();
    if (UWorld* W = GetWorld())
    {
        W->GetTimerManager().ClearTimer(NextStopTimer);
        W->GetTimerManager().ClearTimer(ClothCheckTimer);
    }
    Talkers.Reset();
    Super::EndPlay(Reason);
}

#if WITH_EDITOR
bool AVillageTailorClerk::EvaluatePreviewAnimationAndCloth(
    USkeletalMeshComponent* MeshComp,
    UAnimSequence* Sequence,
    float TimeSec,
    float PlayRate,
    int32 SimSteps)
{
    if (!MeshComp || !Sequence) return false;
    MeshComp->SetUpdateAnimationInEditor(true);
    MeshComp->SetUpdateClothInEditor(true);
    MeshComp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    MeshComp->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    MeshComp->PlayAnimation(Sequence, true);
    MeshComp->SetPlayRate(PlayRate);
    MeshComp->SetPosition(TimeSec, false);
    MeshComp->TickAnimation(0.f, false);
    MeshComp->RefreshBoneTransforms();
    MeshComp->UpdateChildTransforms();
    MeshComp->ForceClothNextUpdateTeleportAndReset();
    const int32 Steps = FMath::Clamp(SimSteps, 1, 60);
    for (int32 I = 0; I < Steps; ++I)
    {
        if (PlayRate <= UE_SMALL_NUMBER)
        {
            MeshComp->SetPosition(TimeSec, false);
        }
        MeshComp->TickComponent(1.f / 60.f, LEVELTICK_All, nullptr);
    }
    MeshComp->RefreshBoneTransforms();

    // Sync the exact same-frame RobeHemEnvelope onto M_TC_DarkTights so headless D3D12 QA matches live PIE 1:1!
    if (const USkeletalMesh* Asset = MeshComp->GetSkeletalMeshAsset())
    {
        FFPSRobeHemEnvelope PreviewHem;
        PreviewHem.Initialize(MeshComp);
        if (PreviewHem.bReady)
        {
            PreviewHem.Update(false, 1.f / 60.f);
            const auto& Mats = Asset->GetMaterials();
            for (int32 SlotIdx = 0; SlotIdx < Mats.Num(); ++SlotIdx)
            {
                if (Mats[SlotIdx].MaterialSlotName != FName(TEXT("TC_DarkTights"))) continue;
                float Supported = 0.f;
                UMaterialInterface* Mat = MeshComp->GetMaterial(SlotIdx);
                if (!Mat || !Mat->GetScalarParameterValue(FMaterialParameterInfo(TEXT("RobeHemStrength")), Supported)) break;
                UMaterialInstanceDynamic* MID = Cast<UMaterialInstanceDynamic>(Mat);
                if (!MID) MID = MeshComp->CreateDynamicMaterialInstance(SlotIdx);
                if (!MID) break;
                for (int32 I = 0; I < FFPSRobeHemEnvelope::PointCount; ++I)
                {
                    const FVector& P = PreviewHem.Points[I];
                    MID->SetVectorParameterValue(FName(*FString::Printf(TEXT("RobeHemPoint%d"), I)), FLinearColor(P.X, P.Y, P.Z, 1.f));
                }
                MID->SetVectorParameterValue(
                    TEXT("RobeHemShape"),
                    FLinearColor(PreviewHem.AnkleCut, 1.0f * PreviewHem.Scale, 6.0f * PreviewHem.Scale, PreviewHem.Scale));
                MID->SetScalarParameterValue(TEXT("RobeHemStrength"), PreviewHem.Strength);
                break;
            }
        }
    }

    MeshComp->MarkRenderDynamicDataDirty();
    return true;
}
#endif
