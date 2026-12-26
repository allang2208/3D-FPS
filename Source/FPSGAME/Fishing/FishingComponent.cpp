#include "FishingComponent.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../WorldGeneration/VillageOutpostUpgrades.h"
#include "FishingHUDWidget.h"
#include "FishingRodAnimInstance.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../FPSWeatherManager.h"
#include "../Building/VoxelBuildComponent.h"
#include "../Items/FPSPotionUseComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Movement/FPSFurnitureRestComponent.h"
#include "../Movement/FPSTraversalComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Weapons/Throwables/FPSThrowableComponent.h"
#include "../WorldGeneration/VillageOilCarry.h"
#include "../Characters/FPSPlayerBodyPoses.h"
#include "../UI/ColdSteelHUDWidget.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/ForestAquaticEcosystem.h"
#include "../WorldGeneration/ForestVillageRegion.h"
#include "Camera/CameraComponent.h"
#include "Components/LineBatchComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Net/UnrealNetwork.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/SWeakWidget.h"
#include "../WorldGeneration/VillageOilArmsMeshComponent.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Movement/FPSFootstepAudioComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "../UI/ColdSteelUIStyle.h"

namespace
{
    constexpr float kMinCastDistCm   = 460.f;
    constexpr float kMaxCastDistCm   = 2150.f;
    constexpr float kLandDistCm      = 185.f;
    constexpr float kMaxBreakDistCm  = 2950.f;
    constexpr float kGoldenStrikeSec = 0.42f;
    constexpr float kBiteWindowSec   = 1.35f;

    // Handy console commands so the player/designer can test fishing right on Emerald Lake pier immediately!
    FAutoConsoleCommandWithWorldAndArgs CmdFishingTeleport(
        TEXT("fps.FishingTeleport"),
        TEXT("Teleport the local player onto the Emerald Lake Fishing Cabin pier tip and grant the 1x4 fishing rod if missing."),
        FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* World)
        {
            if (UFishingComponent::IsDedicatedServerNoVisuals(World)) return;
            for (auto It = World->GetPlayerControllerIterator(); It; ++It)
            {
                if (APlayerController* PC = It->Get(); PC && PC->IsLocalController())
                {
                    if (APawn* Pawn = PC->GetPawn())
                    {
                        // Fishing Cabin pier T-head overlooking Emerald Lake deep bay
                        for (TActorIterator<AForestVillageRegion> RegIt(World); RegIt; ++RegIt)
                        {
                            const FVector Orig = RegIt->FishingCabinOrigin;
                            constexpr float CabinYawDeg = 116.f;
                            const float YawRad = FMath::DegreesToRadians(CabinYawDeg);
                            const float C = FMath::Cos(YawRad), S = FMath::Sin(YawRad);
                            // Open lake-facing T-head pier front edge (local X=+1665, Y=0, Z=+40 cm above cabin origin!)
                            const FVector PierTip(
                                Orig.X + 1665.f * C,
                                Orig.Y + 1665.f * S,
                                Orig.Z + 40.f);
                            Pawn->SetActorLocation(PierTip, false, nullptr, ETeleportType::TeleportPhysics);
                            PC->SetControlRotation(FRotator(-12.f, CabinYawDeg, 0.f));
                            break;
                        }
                    }
                    if (auto* GI = World->GetGameInstance())
                    {
                        if (auto* Model = GI->GetSubsystem<UColdSteelStatusModel>())
                        {
                            Model->AddItem(TEXT("tool_fishing_rod"), 1);
                            Model->PostBannerNotice(TEXT("已传送至翠影湖钓鱼栈桥 · 装备溪流竹制钓竿即可长按左键抛竿垂钓"), FString(), TEXT("ProductionTools/fishing_rod.png"), 4.2f);
                        }
                    }
                    break;
                }
            }
        }));

    FAutoConsoleCommandWithWorldAndArgs CmdFishingForceBite(
        TEXT("fps.FishingForceBite"),
        TEXT("Immediately trigger a fish bite if currently waiting on a cast bobber."),
        FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* World)
        {
            if (UFishingComponent::IsDedicatedServerNoVisuals(World)) return;
            for (auto It = World->GetPlayerControllerIterator(); It; ++It)
            {
                if (APlayerController* PC = It->Get(); PC && PC->IsLocalController())
                {
                    if (APawn* Pawn = PC->GetPawn())
                    {
                        if (auto* Fish = Pawn->FindComponentByClass<UFishingComponent>())
                        {
                            Fish->ForceImmediateBite();
                        }
                    }
                }
            }
        }));
}

UFishingComponent::UFishingComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
    SetIsReplicatedByDefault(true);
    Rng.Initialize(20261218 ^ GetTypeHash(FGuid::NewGuid()));
}

void UFishingComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME_CONDITION(UFishingComponent, NetSnapshot, COND_SkipOwner);
}

bool UFishingComponent::IsDedicatedServerNoVisuals(const UWorld* World)
{
    if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        return true;
    }
    if (const UGameInstance* GI = World->GetGameInstance())
    {
        if (GI->IsDedicatedServerInstance())
        {
            return true;
        }
    }
    return false;
}

const UFPSPlayerBodyComponent* UFishingComponent::GetCachedBodyComp() const
{
    if (CachedBodyComp.IsValid()) return CachedBodyComp.Get();
    if (const AFPSGAMECharacter* Char = OwnerChar.Get())
    {
        CachedBodyComp = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
    }
    return CachedBodyComp.Get();
}

const UFPSTraversalComponent* UFishingComponent::GetCachedTraversalComp() const
{
    if (CachedTraversalComp.IsValid()) return CachedTraversalComp.Get();
    if (const AFPSGAMECharacter* Char = OwnerChar.Get())
    {
        CachedTraversalComp = Char->FindComponentByClass<UFPSTraversalComponent>();
    }
    return CachedTraversalComp.Get();
}

const UFPSFootstepAudioComponent* UFishingComponent::GetCachedFootstepComp() const
{
    if (CachedFootstepComp.IsValid()) return CachedFootstepComp.Get();
    if (const AFPSGAMECharacter* Char = OwnerChar.Get())
    {
        CachedFootstepComp = Char->FindComponentByClass<UFPSFootstepAudioComponent>();
    }
    return CachedFootstepComp.Get();
}

const UProductionToolComponent* UFishingComponent::GetCachedToolComp() const
{
    if (CachedToolComp.IsValid()) return CachedToolComp.Get();
    if (const AFPSGAMECharacter* Char = OwnerChar.Get())
    {
        CachedToolComp = Char->FindComponentByClass<UProductionToolComponent>();
    }
    return CachedToolComp.Get();
}

const UFPSCombatHealthComponent* UFishingComponent::GetCachedHealthComp() const
{
    if (CachedHealthComp.IsValid()) return CachedHealthComp.Get();
    if (const AFPSGAMECharacter* Char = OwnerChar.Get())
    {
        CachedHealthComp = Char->FindComponentByClass<UFPSCombatHealthComponent>();
    }
    return CachedHealthComp.Get();
}

void UFishingComponent::BeginPlay()
{
    Super::BeginPlay();
    if (IsDedicatedServerNoVisuals(GetWorld())) SetComponentTickEnabled(false);
    OwnerChar = Cast<AFPSGAMECharacter>(GetOwner());
    if (OwnerChar.IsValid())
    {
        OwnerCamera = OwnerChar->FirstPersonCamera
            ? OwnerChar->FirstPersonCamera.Get()
            : OwnerChar->FindComponentByClass<UCameraComponent>();
        CachedBodyComp      = OwnerChar->FindComponentByClass<UFPSPlayerBodyComponent>();
        CachedTraversalComp = OwnerChar->FindComponentByClass<UFPSTraversalComponent>();
        CachedFootstepComp  = OwnerChar->FindComponentByClass<UFPSFootstepAudioComponent>();
        CachedToolComp     = OwnerChar->FindComponentByClass<UProductionToolComponent>();
        CachedHealthComp   = OwnerChar->FindComponentByClass<UFPSCombatHealthComponent>();
        AddTickPrerequisiteActor(OwnerChar.Get());
        if (UCharacterMovementComponent* Move = OwnerChar->GetCharacterMovement())
        {
            AddTickPrerequisiteComponent(Move);
        }
        if (UFPSModularOutfitComponent* Outfit = OwnerChar->FindComponentByClass<UFPSModularOutfitComponent>())
        {
            Outfit->AddTickPrerequisiteComponent(this);
        }
    }
}

void UFishingComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ReleaseClaimedEcosystemFish(false);
    UnmountHUD();
    DestroyVisuals();
    Super::EndPlay(Reason);
}

bool UFishingComponent::IsRodEquipped() const
{
    if (bQAPreviewMode) return true;
    const UProductionToolComponent* Tool = GetCachedToolComp();
    return Tool && Tool->IsFishingRodEquipped();
}

bool UFishingComponent::IsEquipping() const
{
    return !bQAPreviewMode && IsRodEquipped() && EquipRaiseElapsed >= 0.f && EquipRaiseElapsed < kEquipRaiseSeconds;
}

bool UFishingComponent::CanPresentFirstPersonRod() const
{
    if (bQAPreviewMode) return true;
    const AFPSGAMECharacter* Char = OwnerChar.Get();
    if (!Char || !Char->IsLocallyControlled() || !IsRodEquipped()) return false;
    if (const UFPSCombatHealthComponent* Health = GetCachedHealthComp(); Health && Health->IsDead()) return false;
    if (UPlayerKnockdownComponent::IsKnockedDown(Char)) return false;
    if (UHorseRiderComponent::IsSeated(Char) || UHorseRiderComponent::UsesSaddleHands(Char)) return false;
    if (UFPSFurnitureRestComponent::IsResting(Char)) return false;
    if (UVillageOilCarry::IsBlockingWeaponActions(Char)) return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Char)) return false;
    if (const UFPSPlayerBodyComponent* Body = GetCachedBodyComp(); Body && (Body->IsWorkstationIdle() || Body->CurrentBodyState().Action == EFPSBodyAction::Dead)) return false;
    const APlayerController* PC = Cast<APlayerController>(Char->GetController());
    if (!PC) return false;
    if (const UVoxelBuildComponent* Building = PC->FindComponentByClass<UVoxelBuildComponent>(); Building && Building->IsBuilding() && !Building->IsPanelOpen()) return false;
    return true;
}

bool UFishingComponent::CanStartFishingAction() const
{
    if (bQAPreviewMode) return true;
    if (!CanPresentFirstPersonRod() || IsEquipping()) return false;
    const AFPSGAMECharacter* Char = OwnerChar.Get();
    if (!Char) return false;
    const UFPSTraversalComponent* TraversalComp = GetCachedTraversalComp();
    if (Char->IsTraversing() || (TraversalComp && TraversalComp->IsWeaponRecovering())) return false;
    if (Char->IsDodging() || Char->IsSliding() || Char->IsSwitchingWeapon() || Char->IsResolvingActionInterrupt()) return false;
    if (Char->IsCastBlockingLeftHandAction() || Char->IsSpellGestureBlocking() || Char->IsDoorPushActive()) return false;
    if (Char->IsAmmoWheelOpen()) return false;
    if (UFPSPotionUseComponent::BlocksWeaponAttack(Char)) return false;
    if (UFPSThrowableComponent::BlocksWeaponAttack(Char)) return false;
    const APlayerController* PC = Cast<APlayerController>(Char->GetController());
    if (!PC || AFPSGAMEPlayerController::BlocksOngoingActions(PC)) return false;
    if (const UVoxelBuildComponent* Building = PC->FindComponentByClass<UVoxelBuildComponent>(); Building && Building->IsBuilding()) return false;
    return true;
}

bool UFishingComponent::IsWorldRodStowed() const
{
    if (bQAPreviewMode || bDockView) return false;
    const AFPSGAMECharacter* Char = OwnerChar.Get();
    if (!Char) return false;
    if (const UFPSCombatHealthComponent* Health = GetCachedHealthComp(); Health && Health->IsDead()) return true;
    if (Char->IsTraversing()) return true;
    if (UPlayerKnockdownComponent::IsKnockedDown(Char)) return true;
    if (UFPSFurnitureRestComponent::IsResting(Char)) return true;
    if (UHorseRiderComponent::IsSeated(Char) || UHorseRiderComponent::UsesSaddleHands(Char)) return true;
    if (UVillageOilCarry::IsBlockingWeaponActions(Char)) return true;
    if (UFPSThrowableComponent::IsStowingEquipment(Char)) return true;
    if (UBoundCongregateCaptureComponent::IsCaptured(Char)) return true;
    if (const UFPSPlayerBodyComponent* Body = GetCachedBodyComp())
    {
        if (Body->IsWorldBodyPresentationHidden() || Body->IsWorkstationIdle()) return true;
        const FFPSBodyState& BS = Body->CurrentBodyState();
        if (BS.Action == EFPSBodyAction::Dead || FPSBodyPoses::Traversing(BS.Motion)) return true;
        if (BS.Action == EFPSBodyAction::Consume && BS.bConsumeWeaponsHidden) return true;
    }
    if (const UFPSPotionUseComponent* Potion = Char->FindComponentByClass<UFPSPotionUseComponent>();
        Potion && Potion->IsActive() && Potion->IsTwoHanded() && Potion->IsOffhandWeaponHidden())
    {
        return true;
    }
    return false;
}

void UFishingComponent::RefreshEquipmentState()
{
    if (bQAPreviewMode || IsDedicatedServerNoVisuals(GetWorld())) return;
    AFPSGAMECharacter* Char = OwnerChar.Get();
    if (!Char || !Char->IsLocallyControlled()) return;

    const bool bEquipped = IsRodEquipped();
    if (bEquipped == bWasRodEquipped) return;
    bWasRodEquipped = bEquipped;

    if (bEquipped)
    {
        EnsureVisualsInitialized();
        if (ArmsMeshComp)
        {
            // Keep sleeves/gloves resident across traversal's temporary bHiddenInGame window (matches StaffWeaponComponent).
            ArmsMeshComp->ComponentTags.AddUnique(TEXT("PreloadModularOutfit"));
            if (!Char->IsTraversing()) ArmsMeshComp->SetHiddenInGame(false);
        }
        if (RodMeshComp && !Char->IsTraversing())
        {
            RodMeshComp->SetHiddenInGame(false);
        }
        if (CachedOutfit.IsValid())
        {
            CachedOutfit->RefreshSources(false);
        }
        EquipRaiseElapsed = 0.f;
        bWasFirstPersonSuppressed = false;
        bWasArmsHiddenInGame = false;
        MountHUD();
        PlayCastWhooshAudio(1.24f, 0.34f, false);
        PlayReelClickAudio(0.32f, 1.05f, false);
        SetPhase(EFishingPhase::Ready);
    }
    else
    {
        CancelFishing(true);
        StopReelAudio(true);
        SetPhase(EFishingPhase::Inactive);
        UnmountHUD();
        EquipRaiseElapsed = -1.f;
        bWasFirstPersonSuppressed = false;
        bWasArmsHiddenInGame = false;
        if (RodMeshComp) RodMeshComp->SetVisibility(false, true);
        if (WorldRodMeshComp)
        {
            WorldRodMeshComp->SetVisibility(false, true);
            WorldRodMeshComp->SetCastShadow(false);
            WorldRodMeshComp->bCastHiddenShadow = false;
        }
        if (ArmsMeshComp)
        {
            ArmsMeshComp->SetVisibility(false, true);
            ArmsMeshComp->ComponentTags.Remove(TEXT("PreloadModularOutfit"));
            if (CachedOutfit.IsValid()) CachedOutfit->RefreshVisibilityForSource(ArmsMeshComp.Get());
        }
        if (BobberMeshComp) BobberMeshComp->SetVisibility(false, true);
        if (FishMeshComp) FishMeshComp->SetVisibility(false, true);
        if (LineBatchComp) LineBatchComp->Flush();
    }
}

bool UFishingComponent::IsActivelyFishing() const
{
    return Phase == EFishingPhase::ChargingCast ||
           Phase == EFishingPhase::Casting ||
           Phase == EFishingPhase::WaitingBite ||
           Phase == EFishingPhase::BiteWindow ||
           Phase == EFishingPhase::Fighting ||
           Phase == EFishingPhase::CatchReveal;
}

bool UFishingComponent::IsMovementLockedByFishing() const
{
    return Phase == EFishingPhase::ChargingCast ||
           Phase == EFishingPhase::Casting ||
           Phase == EFishingPhase::WaitingBite ||
           Phase == EFishingPhase::BiteWindow ||
           Phase == EFishingPhase::Fighting;
}

void UFishingComponent::SetPhase(EFishingPhase NewPhase)
{
    if (Phase == NewPhase) return;
    Phase = NewPhase;
    PhaseElapsed = 0.f;
    if (NewPhase == EFishingPhase::Inactive || NewPhase == EFishingPhase::Ready || NewPhase == EFishingPhase::WaitingBite)
    {
        StopReelAudio(NewPhase == EFishingPhase::Inactive);
    }
    if (NewPhase == EFishingPhase::Inactive || NewPhase == EFishingPhase::Ready)
    {
        if (!bQAPreviewMode && OwnerChar.IsValid() && OwnerChar->IsLocallyControlled())
            ServerNotifyFishingEnded(NewPhase==EFishingPhase::Ready,++LocalRestGeneration);
        bAirLeapQTEActive = false;
        bAirLeapQTEResolved = false;
        bFishApproachingBobber = false;
        MousePullAccum = 0.f;
        SmoothedPlayerPull = 0.f;
        LateralKeyAxis = 0.f;
    }
    // Send after the new frame is built, not the previous phase's snapshot.
    bForceFishingSnapshot = true;
    if (NewPhase == EFishingPhase::Inactive)
    {
        ResetWorldMotion();
        RepState = FFishingNetState{};
        bForceFishingSnapshot = false;
    }
}

void UFishingComponent::PostCallout(const FString& Text, const FLinearColor& Color, float DurationSec)
{
    ActiveCalloutText = Text;
    ActiveCalloutColor = Color;
    CalloutDuration = FMath::Max(0.4f, DurationSec);
    CalloutTimer = CalloutDuration;
}

// =============================================================================
// WATER & ECOSYSTEM QUERIES
// =============================================================================
AForestVillageRegion* UFishingComponent::FindVillageRegion() const
{
    if (CachedRegion.IsValid()) return CachedRegion.Get();
    UWorld* World = GetWorld();
    if (!World) return nullptr;
    for (TActorIterator<AForestVillageRegion> It(World); It; ++It)
    {
        CachedRegion = *It;
        return *It;
    }
    return nullptr;
}

UForestAquaticEcosystemComponent* UFishingComponent::FindAquaticEcosystem() const
{
    if (CachedEcoComp.IsValid()) return CachedEcoComp.Get();
    AForestVillageRegion* Reg = FindVillageRegion();
    if (Reg)
    {
        CachedEcoComp = Reg->FindComponentByClass<UForestAquaticEcosystemComponent>();
    }
    return CachedEcoComp.Get();
}

float UFishingComponent::SampleWeatherRainIntensity() const
{
    UWorld* World = GetWorld();
    if (!World) return 0.f;
    if (UFluidPresentationSubsystem* Air = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        if (const AFPSWeatherManager* Weather = Air->WeatherSource())
        {
            return FMath::Clamp(Weather->GetEffectiveRainIntensity(), 0.f, 1.f);
        }
    }
    return 0.f;
}

bool UFishingComponent::SampleWaterAt(const FVector& WorldXY, FWaterSampleResult& Out) const
{
    Out = FWaterSampleResult{};
    if (AForestVillageRegion* Reg = FindVillageRegion())
    {
        FForestRiverLakeSample S;
        if (Reg->HasRiverLake() && Reg->SampleRiverLake(WorldXY.X, WorldXY.Y, S) && S.bWet && S.DepthCm >= 26.f)
        {
            Out.bValidWater = true;
            Out.SurfacePos = FVector(WorldXY.X, WorldXY.Y, float(S.WaterZCm));
            Out.DepthCm = float(S.DepthCm);
            Out.FlowDir = S.FlowDir.GetSafeNormal();
            Out.SpeedCmS = S.SpeedCmS;
            Out.bEmeraldLake=S.bIsLake;
            if (!S.bIsLake)
            {
                Out.ZoneName = TEXT("东溪清潭");
            }
            else if (S.DepthCm >= 240.f)
            {
                Out.ZoneName = TEXT("翠影湖深水主槽");
            }
            else if (S.DepthCm >= 130.f)
            {
                Out.ZoneName = TEXT("翠影湖中深水区");
            }
            else
            {
                Out.ZoneName = TEXT("翠影湖浅湾");
            }
            return true;
        }
        if (Reg->HasPlainsPonds() && Reg->SamplePlainsPond(WorldXY.X, WorldXY.Y, S) && S.bWet && S.DepthCm >= 26.f)
        {
            Out.bValidWater = true;
            Out.SurfacePos = FVector(WorldXY.X, WorldXY.Y, float(S.WaterZCm));
            Out.DepthCm = float(S.DepthCm);
            Out.FlowDir = FVector2D(1.f, 0.f);
            Out.SpeedCmS = 2.f;
            Out.ZoneName = TEXT("青原池塘");
            return true;
        }
    }
    return false;
}

bool UFishingComponent::TraceAimWaterPoint(float DistanceCm, FWaterSampleResult& Out) const
{
    Out = FWaterSampleResult{};
    const UCameraComponent* Cam = OwnerCamera.Get();
    const APawn* Pawn = OwnerChar.Get();
    if (!Cam || !Pawn) return false;

    const FVector Eye = Cam->GetComponentLocation();
    const FVector Fwd = Cam->GetForwardVector();
    const FVector FlatFwd = FVector(Fwd.X, Fwd.Y, 0.f).GetSafeNormal();
    if (FlatFwd.IsNearlyZero()) return false;

    // 1. Try sampling right at the charged cast distance along player's horizontal aim
    const FVector CandidateXY = Pawn->GetActorLocation() + FlatFwd * DistanceCm;
    if (SampleWaterAt(CandidateXY, Out))
    {
        // Confirm clear line of sight (no cliff/cabin wall blocking cast landing)
        FHitResult Hit;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(FishingCastLOS), false, Pawn);
        const FVector HighApex = FMath::Lerp(Eye, Out.SurfacePos, 0.5f) + FVector(0.f, 0.f, 180.f);
        if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye + FlatFwd * 65.f, HighApex, ECC_Visibility, Params) &&
            !GetWorld()->LineTraceSingleByChannel(Hit, HighApex, Out.SurfacePos + FVector(0.f, 0.f, 22.f), ECC_Visibility, Params))
        {
            return true;
        }
    }

    // 2. Fallback: ray-water intersection along aim direction for natural free-look water probing in Ready phase
    if (AForestVillageRegion* Reg = FindVillageRegion())
    {
        FVector HitPos, HitNrm;
        if (Reg->IntersectRiverLakeSegment(Eye, Eye + Fwd * kMaxCastDistCm, HitPos, HitNrm))
        {
            const float HorzDist = float(FVector::Dist2D(Pawn->GetActorLocation(), HitPos));
            if (HorzDist >= kMinCastDistCm * 0.75f && HorzDist <= kMaxCastDistCm)
            {
                return SampleWaterAt(HitPos, Out);
            }
        }
    }
    return false;
}

// =============================================================================
// INPUT HANDLERS (Scheme A — PC Mouse & Keyboard)
// =============================================================================
bool UFishingComponent::HandlePrimaryPressed()
{
    if (!IsRodEquipped()) return false;

    switch (Phase)
    {
    case EFishingPhase::Ready:
        if (!CanStartFishingAction()) return false;
        bPrimaryHeld = true;
        CastCharge01 = 0.08f;
        CastDistanceCm = FMath::Lerp(kMinCastDistCm, kMaxCastDistCm, CastCharge01);
        PlayReelClickAudio(0.38f, 1.08f, false); // Soft brass bail-release click on cast charge start
        SetPhase(EFishingPhase::ChargingCast);
        return true;

    case EFishingPhase::WaitingBite:
        if (!CanPresentFirstPersonRod() || (OwnerChar.IsValid() && OwnerChar->IsTraversing())) return false;
        bPrimaryHeld = true;
        // Light tap LMB: crisp subtle angler wrist-flick + bamboo tip snap + synchronized bobber ripple!
        if (TwitchLureCooldown <= 0.f)
        {
            TwitchLureCooldown = 1.15f;
            TwitchLureTimer = 0.f;
            TwitchLureSign = -TwitchLureSign;
            bTwitchSplashFired = false;
            PlayCastWhooshAudio(Rng.FRandRange(1.20f, 1.32f), 0.36f, false);
            if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
            {
                RodAnim->AddWhipImpulse(-205.f, 52.f * TwitchLureSign, 170.f, -42.f * TwitchLureSign);
            }
            if (UFishingRodAnimInstance* WorldAnim = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
            {
                WorldAnim->AddWhipImpulse(-205.f, 52.f * TwitchLureSign, 170.f, -42.f * TwitchLureSign);
            }
            WaitTargetDuration = FMath::Max(PhaseElapsed + 1.85f, WaitTargetDuration - 1.25f);
        }
        return true;

    case EFishingPhase::FailRecover:
        // Allow snappy new cast once retrieve settle tuck is nearly complete!
        if (PhaseElapsed >= RetrieveDuration * 0.78f && CanStartFishingAction())
        {
            bPrimaryHeld = true;
            CastCharge01 = 0.08f;
            CastDistanceCm = FMath::Lerp(kMinCastDistCm, kMaxCastDistCm, CastCharge01);
            PlayReelClickAudio(0.38f, 1.08f, false);
            SetPhase(EFishingPhase::ChargingCast);
            return true;
        }
        return false;

    case EFishingPhase::BiteWindow:
        if (!CanPresentFirstPersonRod() || (OwnerChar.IsValid() && OwnerChar->IsTraversing())) return false;
        bPrimaryHeld = true;
        CommitStrikeSuccess(PhaseElapsed <= kGoldenStrikeSec);
        return true;

    case EFishingPhase::Fighting:
        if (!CanPresentFirstPersonRod() || (OwnerChar.IsValid() && OwnerChar->IsTraversing())) return false;
        bPrimaryHeld = true;
        // Reeling in while held; tension rises dynamically in UpdateFighting!
        return true;

    default:
        return false;
    }
}

bool UFishingComponent::HandlePrimaryReleased()
{
    if (!IsRodEquipped()) return false;
    bPrimaryHeld = false;

    if (Phase == EFishingPhase::ChargingCast)
    {
        if (AimWater.bValidWater)
        {
            BeginCastLaunch();
        }
        else
        {
            PostCallout(TEXT("落点未进入有效水域"), ColdSteelUI::Warning, 1.3f);
            SetPhase(EFishingPhase::Ready);
        }
        return true;
    }
    return IsActivelyFishing();
}

bool UFishingComponent::HandleSecondaryPressed()
{
    if (!IsRodEquipped()) return false;
    if (Phase == EFishingPhase::Ready || Phase == EFishingPhase::FailRecover || Phase == EFishingPhase::Inactive)
    {
        return true;
    }
    if (!CanPresentFirstPersonRod() || (OwnerChar.IsValid() && OwnerChar->IsTraversing())) return false;
    bSecondaryHeld = true;

    if (Phase == EFishingPhase::ChargingCast)
    {
        SetPhase(EFishingPhase::Ready);
        return true;
    }
    if (Phase == EFishingPhase::WaitingBite)
    {
        // Active weighted 3-stage angler retrieve (wrist-snap lift -> brisk horizontal-fist crank-in -> tuck settle!)
        BeginWeightedRetrieve(/*bFromEscape=*/false, FString(), ColdSteelUI::TextPrimary);
        return true;
    }
    if (Phase == EFishingPhase::BiteWindow)
    {
        CommitStrikeSuccess(PhaseElapsed <= kGoldenStrikeSec);
        return true;
    }
    if (Phase == EFishingPhase::Fighting)
    {
        if (bAirLeapQTEActive && !bAirLeapQTEResolved)
        {
            // AirLeap QTE suppression success!
            bAirLeapQTEResolved = true;
            bAirLeapQTEActive = false;
            FishStamina = FMath::Max(0.f, FishStamina - FishMaxStamina * 0.24f);
            LineTension01 = FMath::Max(0.18f, LineTension01 - 0.16f);
            auto PushImpulseBoth = [&](float P1, float Y1, float P2, float Y2)
            {
                if (UFishingRodAnimInstance* A = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
                    A->AddWhipImpulse(P1, Y1, P2, Y2);
                if (UFishingRodAnimInstance* W = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
                    W->AddWhipImpulse(P1, Y1, P2, Y2);
            };
            PushImpulseBoth(520.f, 0.f, -380.f, 0.f);
            PlayCastWhooshAudio(1.04f, 0.56f, false);
            PlaySplashAudio(FishWorldPos, true, 0.90f, 0.95f);
            SpawnWaterRipple(FVector(FishWorldPos.X, FishWorldPos.Y, CastWater.SurfacePos.Z), 115.f, 1.1f);
            PostCallout(TEXT("完美压竿 · 鱼体力大幅削减"), ColdSteelUI::Success, 1.45f);
            PickNextFightSegment(true); // Stun fish straight into TiredRest reel window!
            return true;
        }
        // Cut line / abort fight cleanly with weighted active retrieve motion
        BeginWeightedRetrieve(/*bFromEscape=*/false, TEXT("已主动收竿放弃溜鱼"), ColdSteelUI::Warning);
        return true;
    }
    return true;
}

bool UFishingComponent::HandleSecondaryReleased()
{
    bSecondaryHeld = false;
    return IsRodEquipped();
}

bool UFishingComponent::HandleJumpPressed()
{
    if (Phase == EFishingPhase::Fighting && bAirLeapQTEActive && !bAirLeapQTEResolved)
    {
        return HandleSecondaryPressed();
    }
    return IsMovementLockedByFishing();
}

void UFishingComponent::HandleForwardMoveInput(float AxisValue)
{
    ForwardKeyAxis = FMath::Clamp(AxisValue, -1.f, 1.f);
}

void UFishingComponent::HandleLateralMoveInput(float AxisValue)
{
    LateralKeyAxis = FMath::Clamp(AxisValue, -1.f, 1.f);
}

bool UFishingComponent::HandleMouseYawInput(float DeltaYaw)
{
    if (Phase != EFishingPhase::Fighting) return false;
    // Translate horizontal mouse sweep smoothly into 2D directional counter-pull (+X = Right, -X = Left)
    MousePullAccum = FMath::Clamp(MousePullAccum + DeltaYaw * 0.38f, -1.f, 1.f);
    MousePullAccum2D.X = MousePullAccum;
    return true;
}

bool UFishingComponent::HandleMousePitchInput(float DeltaLookUp)
{
    if (Phase != EFishingPhase::Fighting) return false;
    // DefaultInput.ini LookUp has MouseY Scale=-1.0 (moving mouse UP sends DeltaLookUp < 0),
    // so negate here: Mouse UP -> +Y (Lift Rod Up / W), Mouse DOWN -> -Y (Drop Rod Down / S)!
    MousePullAccum2D.Y = FMath::Clamp(MousePullAccum2D.Y - DeltaLookUp * 0.42f, -1.f, 1.f);
    return true;
}

void UFishingComponent::CancelFishing(bool bSilent)
{
    bPrimaryHeld = false;
    bSecondaryHeld = false;
    StopReelAudio(false);
    ReleaseClaimedEcosystemFish(false);
    if (Phase != EFishingPhase::Inactive && Phase != EFishingPhase::Ready)
    {
        SetPhase(IsRodEquipped() ? EFishingPhase::Ready : EFishingPhase::Inactive);
    }
}

bool UFishingComponent::ForceImmediateBite()
{
    if (Phase != EFishingPhase::WaitingBite || GetNetMode()!=NM_Standalone) return false;
    AuthorityCast.EarliestStrike=GetWorld()->GetTimeSeconds();
    EnterBiteWindow();
    return true;
}

// =============================================================================
// MAIN TICK & SCHEME A STATE MACHINE
// =============================================================================
void UFishingComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaTime, TickType, TickFunction);
    const float Dt = FMath::Clamp(DeltaTime, 0.001f, 0.05f);
    TotalClock += Dt;

    if (bQAPreviewMode)
    {
        UpdateRodAndLineVisuals(Dt, RepState, true);
        return;
    }

    AFPSGAMECharacter* Char = OwnerChar.Get();
    if (!Char) return;
    if (IsDedicatedServerNoVisuals(GetWorld()))
    {
        // Dedicated server & DS PIE never tick visuals, HUD, or audio; only handle RPC state validation.
        return;
    }

    if (!Char->IsLocallyControlled())
    {
        TickRemoteObserver(Dt);
        return;
    }

    RefreshEquipmentState();

    if (!IsRodEquipped() && CatchCardTimer <= 0.f && CalloutTimer <= 0.f)
    {
        return;
    }

    TickLocalFishing(Dt);
}

void UFishingComponent::TickLocalFishing(float Dt)
{
    AFPSGAMECharacter* Char = OwnerChar.Get();
    const APlayerController* PC = Char ? Cast<APlayerController>(Char->GetController()) : nullptr;
    const bool bBuilding = PC && PC->FindComponentByClass<UVoxelBuildComponent>() && PC->FindComponentByClass<UVoxelBuildComponent>()->IsBuilding();
    const bool bPresent1P = CanPresentFirstPersonRod();

    if (!bQAPreviewMode && Char)
    {
        if (EquipRaiseElapsed >= 0.f)
        {
            EquipRaiseElapsed += Dt;
            if (EquipRaiseElapsed >= kEquipRaiseSeconds) EquipRaiseElapsed = -1.f;
        }

        const bool bHardInterrupt = !bPresent1P
            || Char->IsTraversing()
            || Char->IsDodging()
            || Char->IsSliding()
            || bBuilding
            || AFPSGAMEPlayerController::BlocksActionContinuation(PC)
            || UFPSPotionUseComponent::BlocksWeaponAttack(Char)
            || UFPSThrowableComponent::BlocksWeaponAttack(Char);
        if (bHardInterrupt && IsActivelyFishing())
        {
            CancelFishing(true);
        }

        if (!bPresent1P)
        {
            bWasFirstPersonSuppressed = true;
        }
        else if (bWasFirstPersonSuppressed)
        {
            bWasFirstPersonSuppressed = false;
            if (EquipRaiseElapsed < 0.f) EquipRaiseElapsed = 0.f;
        }
    }

    PhaseElapsed += Dt;
    if (CalloutTimer > 0.f) CalloutTimer = FMath::Max(0.f, CalloutTimer - Dt);
    if (CatchCardTimer > 0.f) CatchCardTimer = FMath::Max(0.f, CatchCardTimer - Dt);

    if (bPresent1P || bQAPreviewMode)
    {
        switch (Phase)
        {
        case EFishingPhase::Ready:        UpdateReadyAim(Dt); break;
        case EFishingPhase::ChargingCast: UpdateChargingCast(Dt); break;
        case EFishingPhase::Casting:      UpdateCastingFlight(Dt); break;
        case EFishingPhase::WaitingBite:  UpdateWaitingBite(Dt); break;
        case EFishingPhase::BiteWindow:   UpdateBiteWindow(Dt); break;
        case EFishingPhase::Fighting:     UpdateFighting(Dt); break;
        case EFishingPhase::CatchReveal:  UpdateCatchReveal(Dt); break;
        case EFishingPhase::FailRecover:  UpdateFailRecover(Dt); break;
        default: break;
        }
    }

    // Build live visual snapshot & drive 12-bone skeletal rod + catenary 3D line + 7-anim fish!
    FFishingNetState LocalVis;
    LocalVis.Phase = Phase;
    LocalVis.FightBehavior = FightBehavior;
    LocalVis.SpeciesIndex = ActiveSpeciesIdx;
    const bool bCrankActive = (bPrimaryHeld && Phase == EFishingPhase::Fighting) ||
                              (Phase == EFishingPhase::FailRecover && PhaseElapsed >= 0.20f && PhaseElapsed <= 0.84f);
    LocalVis.Flags = (bCrankActive ? 1u : 0u) |
                     (bCounterAligned ? 2u : 0u) |
                     (bPerfectStrike ? 4u : 0u) |
                     (bAirLeapQTEActive ? 8u : 0u);
    LocalVis.BobberPos = BobberWorldPos;
    LocalVis.FishPos = FishWorldPos;
    LocalVis.FishYawDeg = FishYawDeg;
    LocalVis.Tension01 = LineTension01;
    LocalVis.RodBendPitchDeg = SmoothedBendPitch;
    LocalVis.RodBendYawDeg = SmoothedBendYaw;
    LocalVis.ReelSpinRateDegS = SmoothedReelSpin;
    LocalVis.FishScale = ActiveFishScale;
    WriteWorldClock(LocalVis);
    RepState = LocalVis;

    UpdateRodAndLineVisuals(Dt, LocalVis, true);
    SyncNetStateToServer(Dt, bForceFishingSnapshot);
    bForceFishingSnapshot = false;

    // Populate minimalist HUD snapshot
    HudState.Phase = Phase;
    HudState.FightBehavior = FightBehavior;
    HudState.bAimingValidWater = AimWater.bValidWater;
    HudState.AimWaterDepthM = AimWater.DepthCm * 0.01f;
    HudState.WaterZoneName = AimWater.ZoneName;
    HudState.CastCharge01 = CastCharge01;
    HudState.CastRangeM = CastDistanceCm * 0.01f;
    HudState.bFishInvestigating = bFishApproachingBobber;
    HudState.BiteWindowRemaining01 = (Phase == EFishingPhase::BiteWindow) ? FMath::Clamp(1.f - PhaseElapsed / BiteDuration, 0.f, 1.f) : 0.f;
    HudState.bInGoldenStrikeWindow = (Phase == EFishingPhase::BiteWindow && PhaseElapsed <= kGoldenStrikeSec);
    HudState.Tension01 = LineTension01;
    HudState.FishStamina01 = FishMaxStamina > 1.f ? FMath::Clamp(FishStamina / FishMaxStamina, 0.f, 1.f) : 0.f;
    HudState.DistanceToShoreM = FightDistanceCm * 0.01f;
    HudState.InitialDistanceM = FMath::Max(3.f, FightInitialDistCm * 0.01f);
    HudState.FishSwimDirSign = FishSwimSideSign;
    HudState.RecommendedPullSign = (FightBehavior == EFishFightBehavior::BurstRun) ? -FishSwimSideSign : 0.f;
    HudState.PlayerPullInput = SmoothedPlayerPull;
    HudState.FishLungeDir2D = (FightBehavior == EFishFightBehavior::BurstRun) ? FishLungeDir2D : FVector2D::ZeroVector;
    HudState.RecommendedPullDir2D = (FightBehavior == EFishFightBehavior::BurstRun) ? (-FishLungeDir2D) : FVector2D::ZeroVector;
    HudState.PlayerPullInput2D = SmoothedPlayerPull2D;
    HudState.bCounterPullMatched = bCounterAligned;
    HudState.bWrongPullDirection = bWrongPullDirection;
    HudState.bFishRecoveringStamina = bFishRecoveringStamina;
    HudState.WrongPullEscape01 = WrongPullEscape01;
    HudState.TiredWindowRemaining01 = (FightBehavior == EFishFightBehavior::TiredRest)
        ? FMath::Clamp(SegmentTimeRemaining / FMath::Max(0.25f, SegmentInitialDuration), 0.f, 1.f) : 0.f;
    HudState.bReeling = (bPrimaryHeld && Phase == EFishingPhase::Fighting);
    HudState.bAirLeapQTEActive = bAirLeapQTEActive;
    HudState.AirLeapQTERemaining01 = bAirLeapQTEActive ? FMath::Clamp(AirLeapQTETimer / FMath::Max(0.1f, AirLeapQTEDuration), 0.f, 1.f) : 0.f;
    HudState.CalloutText = ActiveCalloutText;
    HudState.CalloutColor = ActiveCalloutColor;
    HudState.CalloutAlpha = (CalloutTimer > 0.f) ? FMath::Clamp(CalloutTimer / FMath::Min(0.45f, CalloutDuration), 0.f, 1.f) : 0.f;
    HudState.bShowCatchCard = (CatchCardTimer > 0.f);
    HudState.CatchCardAlpha = (CatchCardTimer > 0.f) ? FMath::Clamp(FMath::Min(CatchCardTimer / 0.45f, (3.8f - CatchCardTimer) / 0.25f + 0.01f), 0.f, 1.f) : 0.f;

    if (HUDWidget.IsValid())
    {
        const UFPSTraversalComponent* TraversalComp = GetCachedTraversalComp();
        const bool bHideHUD = !bQAPreviewMode && (!bPresent1P
            || (Char && (Char->IsTraversing()
                || (TraversalComp && TraversalComp->IsWeaponRecovering())
                || UFPSPotionUseComponent::BlocksWeaponAttack(Char)
                || UFPSThrowableComponent::IsStowingEquipment(Char)))
            || bBuilding
            || AFPSGAMEPlayerController::BlocksOngoingActions(PC));
        if (bHideHUD != bWasHUDCollapsed)
        {
            bWasHUDCollapsed = bHideHUD;
            HUDWidget->SetVisibility(bHideHUD ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
        }
        if (!bHideHUD)
        {
            HUDWidget->UpdateState(HudState, TotalClock);
        }
    }
}

void UFishingComponent::TickRemoteObserver(float Dt)
{
    if (RepState.Phase != EFishingPhase::Inactive)
    {
        RemoteMotionLag = FMath::Min(.20f,RemoteMotionLag+Dt);
        if (OwnerChar.IsValid() && !OwnerChar->IsLocallyControlled())
        {
            Phase = RepState.Phase;
            bFishApproachingBobber = (RepState.Flags & 32u) != 0;
            FishPitchDeg = FRotator::DecompressAxisFromByte(RepState.FishPitchByte);
            FishRollDeg = FRotator::DecompressAxisFromByte(RepState.FishRollByte);
        }
    }
    if (RepState.Phase == EFishingPhase::Inactive)
    {
        Phase=EFishingPhase::Inactive;
        PrevRemoteAudioPhase = EFishingPhase::Inactive;
        bRemoteAudioPhaseInitialized = false;
        StopReelAudio(true);
        if (bWorldActive)
        {
            ResetWorldMotion();
            if (FishMeshComp) FishMeshComp->SetComponentTickEnabled(false);
        }
        if (RodMeshComp && RodMeshComp->IsVisible()) RodMeshComp->SetVisibility(false, true);
        if (WorldRodMeshComp && WorldRodMeshComp->IsVisible()) WorldRodMeshComp->SetVisibility(false, true);
        if (BobberMeshComp && BobberMeshComp->IsVisible()) BobberMeshComp->SetVisibility(false, true);
        if (FishMeshComp && FishMeshComp->IsVisible()) FishMeshComp->SetVisibility(false, true);
        return;
    }
    EnsureVisualsInitialized();
    // Multiplayer 3P remote audio edge cues (zero double-play & zero late-join/relevancy ghost audio!)
    if (!bRemoteAudioPhaseInitialized)
    {
        PrevRemoteAudioPhase = RepState.Phase;
        bRemoteAudioPhaseInitialized = true;
    }
    else if (RepState.Phase != PrevRemoteAudioPhase)
    {
        if (RepState.Phase == EFishingPhase::Casting)
        {
            PlayCastWhooshAudio(1.0f, 0.72f, /*bForceWorld3D=*/true);
        }
        else if (PrevRemoteAudioPhase == EFishingPhase::Casting && RepState.Phase == EFishingPhase::WaitingBite)
        {
            PlaySplashAudio(RepState.BobberPos, /*bDeep=*/false, 0.78f, Rng.FRandRange(0.96f, 1.06f));
        }
        else if (RepState.Phase == EFishingPhase::BiteWindow ||
                 (PrevRemoteAudioPhase == EFishingPhase::BiteWindow && RepState.Phase == EFishingPhase::Fighting))
        {
            PlaySplashAudio(RepState.BobberPos, /*bDeep=*/true, 0.76f, 1.0f);
        }
        else if (RepState.Phase == EFishingPhase::CatchReveal)
        {
            PlaySplashAudio(RepState.FishPos, /*bDeep=*/true, 0.70f, 1.12f);
            PlayCastWhooshAudio(1.06f, 0.42f, /*bForceWorld3D=*/true);
        }
        else if (RepState.Phase == EFishingPhase::FailRecover)
        {
            PlayCastWhooshAudio(1.16f, 0.44f, /*bForceWorld3D=*/true);
        }
        PrevRemoteAudioPhase = RepState.Phase;
    }
    UpdateRodAndLineVisuals(Dt, RepState, false);
}

void UFishingComponent::UpdateReadyAim(float Dt)
{
    SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, 3.5f + 1.2f * FMath::Sin(TotalClock * 1.9f), Dt, 6.f);
    SmoothedBendYaw = FMath::FInterpTo(SmoothedBendYaw, 0.f, Dt, 6.f);
    SmoothedReelSpin = FMath::FInterpTo(SmoothedReelSpin, 0.f, Dt, 8.f);
    LineTension01 = 0.f;
    TraceAimWaterPoint(1050.f, AimWater);
}

void UFishingComponent::UpdateChargingCast(float Dt)
{
    // Progressive charge ramp 0.08 -> 1.0 over 1.15s with nonlinear wind-up resistance feel!
    CastCharge01 = FMath::Clamp(CastCharge01 + Dt * 0.82f, 0.08f, 1.f);
    const float EasedC = 1.f - FMath::Pow(1.f - CastCharge01, 2.15f);
    CastDistanceCm = FMath::Lerp(kMinCastDistCm, kMaxCastDistCm, CastCharge01);
    TraceAimWaterPoint(CastDistanceCm, AimWater);

    // Deep elastic overhead backcast load (-24 deg -> -74 deg bamboo bow!) storing real whip energy!
    const float LoadTremor = (CastCharge01 > 0.72f) ? (1.4f * FMath::Sin(TotalClock * 26.f) * (CastCharge01 - 0.72f) / 0.28f) : 0.f;
    SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, -24.f - 50.f * EasedC + LoadTremor, Dt, 12.f);
    SmoothedBendYaw   = FMath::FInterpTo(SmoothedBendYaw, -10.f * EasedC, Dt, 10.f);
    SmoothedReelSpin  = 0.f;
}

void UFishingComponent::BeginCastLaunch()
{
    CastWater = AimWater;
    CastLaunchCharge01 = FMath::Clamp(CastCharge01, 0.12f, 1.f);
    bCastBobberReleased = false;
    bCastWhooshPlayed = false;
    CastStartPos = RodMeshComp
        ? RodMeshComp->GetSocketLocation(TEXT("rod_tip"))
        : (OwnerCamera.IsValid() ? OwnerCamera->GetComponentLocation() + OwnerCamera->GetForwardVector() * 140.f : FVector::ZeroVector);
    CastTargetPos = CastWater.SurfacePos;
    CastFlightDuration = FMath::Clamp(float(FVector::Dist(CastStartPos, CastTargetPos)) / 1850.f, 0.42f, 0.92f);
    BobberWorldPos = CastStartPos + FVector(0.f, 0.f, -18.f);
    BobberRestAnchor = CastTargetPos;
    BobberDipOffsetCm = 0.f;
    BobberDipVelCmS = 0.f;
    CastWhipTimer = 0.f;

    // Initial micro-anticipation back-load impulse (deepens backward bend before the explosive forward snap!)
    const float Power = FMath::Lerp(0.55f, 1.0f, CastLaunchCharge01);
    if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
    {
        RodAnim->AddWhipImpulse(-340.f * Power, 0.f, 260.f * Power, 0.f);
    }
    if (UFishingRodAnimInstance* WorldAnim = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
    {
        WorldAnim->AddWhipImpulse(-340.f * Power, 0.f, 260.f * Power, 0.f);
    }
    SetPhase(EFishingPhase::Casting);
    if (++LocalCastId==0) ++LocalCastId;
    bCatchPrepared=false;
    ServerBeginFishingCast(LocalCastId,CastTargetPos);
}

void UFishingComponent::UpdateCastingFlight(float Dt)
{
    // Sync bobber slingshot launch to the EXACT snap-whip release apex (T = 0.215s) instead of T = 0!
    constexpr float kWhooshSec  = 0.095f;
    constexpr float kReleaseSec = 0.215f;
    const float Power = FMath::Lerp(0.55f, 1.0f, CastLaunchCharge01);

    if (!bCastWhooshPlayed && PhaseElapsed >= kWhooshSec)
    {
        bCastWhooshPlayed = true;
        PlayCastWhooshAudio(
            FMath::Lerp(1.12f, 0.88f, CastLaunchCharge01),
            FMath::Lerp(0.78f, 1.00f, CastLaunchCharge01),
            false);
    }

    if (!bCastBobberReleased)
    {
        // Before snap release: bobber rides beneath the accelerating rod tip while bamboo bends into a deep S-curve!
        const auto* ThirdBody = GetCachedBodyComp();
        const auto* ActiveRod=(ThirdBody && ThirdBody->IsThirdPersonViewEnabled() && WorldRodMeshComp) ? WorldRodMeshComp.Get():RodMeshComp.Get();
        const FVector LiveTip = (ActiveRod && ActiveRod->GetBoneIndex(TEXT("rod_tip")) != INDEX_NONE)
            ? ActiveRod->GetSocketLocation(TEXT("rod_tip"))
            : CastStartPos;
        BobberWorldPos = LiveTip + FVector(0.f, 0.f, -20.f);

        if (PhaseElapsed < 0.085f)
        {
            // Micro-anticipation dip loads bamboo even deeper backward (-82 deg!)
            SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, -34.f - 50.f * Power, Dt, 26.f);
        }
        else
        {
            // Explosive accelerating downstroke: butt snaps forward while upper tip lags in an S-curve then starts unloading!
            const float UDown = FMath::Clamp((PhaseElapsed - 0.085f) / (kReleaseSec - 0.085f), 0.f, 1.f);
            SmoothedBendPitch = FMath::Lerp(-34.f - 50.f * Power, 46.f * Power, FMath::Pow(UDown, 2.2f));
        }
        SmoothedBendYaw = FMath::FInterpTo(SmoothedBendYaw, 0.f, Dt, 16.f);
        SmoothedReelSpin = 0.f;

        if (PhaseElapsed >= kReleaseSec)
        {
            bCastBobberReleased = true;
            CastStartPos = LiveTip;
            CastFlightDuration = FMath::Clamp(float(FVector::Dist(CastStartPos, CastTargetPos)) / 1900.f, 0.40f, 0.92f);
            // Crisp wrist-stop slingshot: unleash stored Mode 1 + Mode 2 elastic whip forward!
            if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
            {
                RodAnim->AddWhipImpulse(920.f * Power, 0.f, -720.f * Power, 0.f);
            }
            if (UFishingRodAnimInstance* WorldAnim = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
            {
                WorldAnim->AddWhipImpulse(920.f * Power, 0.f, -720.f * Power, 0.f);
            }
        }
        return;
    }

    const float FlightTime = FMath::Max(0.f, PhaseElapsed - kReleaseSec);
    const float U = FMath::Clamp(FlightTime / FMath::Max(0.12f, CastFlightDuration), 0.f, 1.f);
    const float ArcPeakCm = FMath::Lerp(105.f, 360.f, CastLaunchCharge01);
    BobberWorldPos = FMath::Lerp(CastStartPos, CastTargetPos, U);
    BobberWorldPos.Z += 4.f * ArcPeakCm * U * (1.f - U);

    // Follow-through unload settles gently into ready water tension while Mode 1/2 springs reverberate naturally!
    SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, FMath::Lerp(34.f * Power, 7.f, FMath::SmoothStep(0.f, 0.65f, U)), Dt, 14.f);
    SmoothedBendYaw = FMath::FInterpTo(SmoothedBendYaw, 0.f, Dt, 12.f);
    SmoothedReelSpin = -740.f * (1.f - U * 0.55f); // Centerpin spool free-spools line out cleanly during cast!

    if (U >= 1.f)
    {
        BobberWorldPos = CastTargetPos;
        SmoothedReelSpin = 0.f; // Stop cast free-spool audio & spool rotation at exact water touch!
        if (!bCatchPrepared) return; // keep the float at the surface until authority confirms the cast
        BobberDipOffsetCm = -6.5f;
        BobberDipVelCmS = 24.f;
        PlaySplashAudio(BobberWorldPos, false, 0.92f, Rng.FRandRange(0.95f, 1.07f));
        SpawnWaterRipple(BobberWorldPos, 68.f, 0.95f);

        ApproachStartFrac  = Rng.FRandRange(0.46f, 0.62f);
        TwitchLureCooldown = 0.f;
        NibblesRemaining   = Rng.RandRange(1, 3);
        NibbleTimer        = Rng.FRandRange(1.4f, 2.8f);

        // Claim a REAL swimming trout from Emerald Lake / East Stream Boids ecosystem if within 6.5 m!
        ReleaseClaimedEcosystemFish(false);
        FVector EcoPos = FVector::ZeroVector;
        float EcoScale = ActiveFishScale;
        if (UForestAquaticEcosystemComponent* Eco = FindAquaticEcosystem())
        {
            EngagedEcoAgentIdx = Eco->EngageNearestFishForBobber(BobberWorldPos, 650.f, EcoPos, EcoScale);
        }
        if (EngagedEcoAgentIdx != INDEX_NONE)
        {
            FishWorldPos = EcoPos;
        }
        else
        {
            // Spawn smoothly submerged 3.4 m outward so the trout visibly swims in to investigate!
            const float RandAng = Rng.FRandRange(0.f, UE_TWO_PI);
            FishWorldPos = BobberWorldPos + FVector(FMath::Cos(RandAng) * 340.f, FMath::Sin(RandAng) * 340.f, -FMath::Min(55.f, CastWater.DepthCm * 0.45f));
        }
        bFishApproachingBobber = false;
        SetPhase(EFishingPhase::WaitingBite);
    }
}

void UFishingComponent::UpdateWaitingBite(float Dt)
{
    // Bobber drifts subtly downstream in East Stream current & bobs gently on damped spring waves
    if (CastWater.SpeedCmS > 4.f)
    {
        const FVector Drift(CastWater.FlowDir.X * CastWater.SpeedCmS * 0.22f * Dt,
                            CastWater.FlowDir.Y * CastWater.SpeedCmS * 0.22f * Dt, 0.f);
        FWaterSampleResult NextW;
        if (SampleWaterAt(BobberRestAnchor + Drift, NextW))
        {
            BobberRestAnchor = NextW.SurfacePos;
            CastWater = NextW;
        }
    }

    // Damped bobber buoyancy spring
    const float BuoyAcc = -92.f * BobberDipOffsetCm - 7.5f * BobberDipVelCmS;
    BobberDipVelCmS += BuoyAcc * Dt;
    BobberDipOffsetCm = FMath::Clamp(BobberDipOffsetCm + BobberDipVelCmS * Dt, -16.f, 8.f);
    const float WaveZ = 1.35f * FMath::Sin(TotalClock * 2.8f) + 0.55f * FMath::Sin(TotalClock * 4.9f + 0.8f);
    BobberWorldPos = BobberRestAnchor + FVector(0.f, 0.f, WaveZ + BobberDipOffsetCm);

    SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, 7.5f + FMath::Max(0.f, -BobberDipOffsetCm) * 0.65f, Dt, 8.f);
    SmoothedBendYaw = FMath::FInterpTo(SmoothedBendYaw, 0.f, Dt, 8.f);
    SmoothedReelSpin = FMath::FInterpTo(SmoothedReelSpin, 0.f, Dt, 10.f);

    if (TwitchLureCooldown > 0.f) TwitchLureCooldown = FMath::Max(0.f, TwitchLureCooldown - Dt);
    if (TwitchLureTimer >= 0.f)
    {
        TwitchLureTimer += Dt;
        // Fire bobber plunge + water ripple right at peak upward wrist snap (T = 0.11s) for razor-tight tactile sync!
        if (!bTwitchSplashFired && TwitchLureTimer >= 0.11f)
        {
            bTwitchSplashFired = true;
            BobberDipVelCmS -= 44.f;
            SpawnWaterRipple(BobberWorldPos, 46.f, 0.76f);
            PlaySplashAudio(BobberWorldPos, false, 0.36f, Rng.FRandRange(1.24f, 1.44f));
        }
        if (TwitchLureTimer >= 0.42f)
        {
            TwitchLureTimer = -1.f;
        }
    }

    // Stage 1 (calm lake soak) -> Stage 2 (real 3D trout glides in on wide organic curve, circles & cautiously nibbles!)
    const float ApproachAt = WaitTargetDuration * FMath::Clamp(ApproachStartFrac, 0.40f, 0.68f);
    if (PhaseElapsed >= ApproachAt)
    {
        bFishApproachingBobber = true;
        const float ApproachSpan = FMath::Max(2.2f, WaitTargetDuration - ApproachAt);
        const float ApproachU = FMath::Clamp((PhaseElapsed - ApproachAt) / ApproachSpan, 0.f, 1.f);
        const float OrbitAng = TotalClock * 0.95f + 0.45f * FMath::Sin(TotalClock * 0.55f);
        const float OrbitR = FMath::Lerp(195.f, 34.f, FMath::SmoothStep(0.f, 0.88f, ApproachU));
        const FVector Goal = BobberRestAnchor + FVector(FMath::Cos(OrbitAng) * OrbitR, FMath::Sin(OrbitAng) * OrbitR, -FMath::Min(30.f, CastWater.DepthCm * 0.35f));
        const FVector ToGoal = Goal - FishWorldPos;
        const float Dist = float(ToGoal.Size());
        const FVector StepDir = Dist > 1.f ? (ToGoal / Dist) : FishSwimDir;
        FishSwimDir = FMath::VInterpNormalRotationTo(FishSwimDir, StepDir, Dt, 2.8f);
        const float CruiseSpeed = FMath::Lerp(110.f, 65.f, ApproachU);
        FishWorldPos += FishSwimDir * FMath::Min(Dist, CruiseSpeed * Dt);
        FishYawDeg = FishSwimDir.Rotation().Yaw;
        FishPitchDeg = FMath::Clamp(FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(FishSwimDir.Z, -0.5f, 0.5f))), -18.f, 18.f);
        FishRollDeg = FMath::FInterpTo(FishRollDeg, 0.f, Dt, 5.f);

        // Curious nibble micro-taps spaced organically before the decisive plunge!
        NibbleTimer -= Dt;
        if (NibbleTimer <= 0.f && NibblesRemaining > 0 && Dist < 95.f && (WaitTargetDuration - PhaseElapsed) > 1.1f)
        {
            --NibblesRemaining;
            NibbleTimer = Rng.FRandRange(1.45f, 2.65f);
            BobberDipVelCmS -= 48.f;
            SpawnWaterRipple(BobberRestAnchor, 48.f, 0.78f);
            PlaySplashAudio(BobberRestAnchor, false, 0.42f, Rng.FRandRange(1.22f, 1.42f));
            if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
            {
                RodAnim->AddWhipImpulse(95.f, Rng.FRandRange(-25.f, 25.f));
            }
        }
    }

    if (PhaseElapsed >= WaitTargetDuration)
    {
        EnterBiteWindow();
    }
}

void UFishingComponent::EnterBiteWindow()
{
    BiteDuration = kBiteWindowSec;
    BobberDipOffsetCm = -15.f;
    BobberDipVelCmS = -60.f;
    FishWorldPos = BobberRestAnchor + FVector(0.f, 0.f, -14.f);
    PlaySplashAudio(BobberRestAnchor, true, 0.92f, 1.08f);
    SpawnWaterRipple(BobberRestAnchor, 96.f, 1.05f, FLinearColor(0.95f, 0.86f, 0.55f, 0.85f));
    if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
    {
        RodAnim->AddWhipImpulse(440.f, Rng.FRandRange(-95.f, 95.f), -320.f, Rng.FRandRange(-70.f, 70.f));
    }
    if (UFishingRodAnimInstance* WorldAnim = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
    {
        WorldAnim->AddWhipImpulse(440.f, Rng.FRandRange(-95.f, 95.f), -320.f, Rng.FRandRange(-70.f, 70.f));
    }
    SetPhase(EFishingPhase::BiteWindow);
}

void UFishingComponent::UpdateBiteWindow(float Dt)
{
    // Bobber stays plunged & thrashing beneath surface!
    BobberWorldPos = BobberRestAnchor + FVector(
        4.5f * FMath::Sin(TotalClock * 26.f),
        4.5f * FMath::Cos(TotalClock * 22.f),
        -15.f + 3.f * FMath::Sin(TotalClock * 30.f));
    FishWorldPos = BobberWorldPos + FVector(0.f, 0.f, -8.f);
    FishYawDeg += 190.f * Dt * FMath::Sin(TotalClock * 16.f);

    SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, 32.f + 7.f * FMath::Sin(TotalClock * 24.f), Dt, 16.f);
    SmoothedBendYaw = FMath::FInterpTo(SmoothedBendYaw, 6.f * FMath::Sin(TotalClock * 20.f), Dt, 16.f);
    SmoothedReelSpin = FMath::FInterpTo(SmoothedReelSpin, -210.f, Dt, 14.f); // Soft brass drag alert while fish pulls bait!

    if (PhaseElapsed >= BiteDuration)
    {
        TriggerFishingFailure(TEXT("错过提竿时机，鱼吐钩逃走了"));
    }
}

void UFishingComponent::CommitStrikeSuccess(bool bGoldenCrit)
{
    if (LocalCastId && !bQAPreviewMode)
    {
        ServerStrikeFishingCast(LocalCastId);
        if (Phase!=EFishingPhase::BiteWindow) return;
    }
    bPerfectStrike = bGoldenCrit;
    const FFishSpeciesSpec& Spec = FishingCatalog::GetSpecies(ActiveSpeciesIdx);
    FishMaxStamina = Spec.BaseStamina * FMath::Lerp(0.88f, 1.24f, FMath::Clamp((ActiveFishScale - 0.78f) / 0.74f, 0.f, 1.f));
    FishStamina = bGoldenCrit ? (FishMaxStamina * 0.80f) : FishMaxStamina;
    LineTension01 = 0.32f;
    LeapsTriggeredCount = 0;

    const APawn* Pawn = OwnerChar.Get();
    const FVector PawnPos = Pawn ? Pawn->GetActorLocation() : BobberRestAnchor;
    FVector ToBobber = BobberRestAnchor - PawnPos;
    FightDistanceCm = FMath::Clamp(float(ToBobber.Size2D()), kMinCastDistCm, kMaxCastDistCm);
    FightInitialDistCm = FightDistanceCm;
    FightLateralAngleRad = 0.f;
    FishAirHeightCm = 0.f;
    FishWorldPos = BobberRestAnchor + FVector(0.f, 0.f, -12.f);
    FishSubmergeCurCm = -12.f;
    ToBobber.Z = 0.f;
    FightBaseFwd = ToBobber.Normalize() ? ToBobber : FVector::ForwardVector;
    FishHeadingWorldRad = FMath::Atan2(float(FightBaseFwd.Y), float(FightBaseFwd.X));
    FishSwimSpeedCmS = 145.f;
    LastLungeDirIndex = -1;
    FishLungeDir2D = FVector2D(1.f, 0.f);
    SmoothedFishLunge2D = FishLungeDir2D;
    MousePullAccum = 0.f;
    MousePullAccum2D = FVector2D::ZeroVector;
    SmoothedPlayerPull = 0.f;
    SmoothedPlayerPull2D = FVector2D::ZeroVector;
    bCounterAligned = false;
    bWrongPullDirection = false;
    bFishRecoveringStamina = false;
    WrongPullEscape01 = 0.f;
    StrikeJerkTimer = 0.f;

    if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
    {
        RodAnim->AddWhipImpulse(-540.f, 0.f, 420.f, 0.f);
    }
    if (UFishingRodAnimInstance* WorldAnim = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
    {
        WorldAnim->AddWhipImpulse(-540.f, 0.f, 420.f, 0.f);
    }
    PlayCastWhooshAudio(bGoldenCrit ? 1.16f : 1.08f, 0.56f, false);
    PlayReelClickAudio(0.42f, 1.04f, false);
    PlaySplashAudio(FishWorldPos, true, 1.0f, 0.92f);
    SpawnWaterRipple(BobberRestAnchor, 120.f, 1.15f);
    PostCallout(
        bGoldenCrit ? TEXT("完美刺鱼 · 鱼体力 -20%") : TEXT("刺鱼成功 · 观察方向反向拉扯"),
        bGoldenCrit ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary,
        1.45f);

    SetPhase(EFishingPhase::Fighting);
    PickNextFightSegment(false);
}

void UFishingComponent::PickNextFightSegment(bool bForceTired)
{
    const FFishSpeciesSpec& Spec = FishingCatalog::GetSpecies(ActiveSpeciesIdx);
    const float StamFrac = FishStamina / FMath::Max(1.f, FishMaxStamina);

    // Check dramatic mid-air breach leap opportunity (for energetic fish around 72% or 35% stamina!)
    const bool bWantLeap = !bForceTired && LeapsTriggeredCount < 2 &&
        ((LeapsTriggeredCount == 0 && StamFrac < 0.78f && StamFrac > 0.35f) ||
         (LeapsTriggeredCount == 1 && StamFrac < 0.36f && StamFrac > 0.08f)) &&
        (Rng.FRand() <= Spec.LeapChance) &&
        FightDistanceCm > 420.f;

    if (bWantLeap)
    {
        FightBehavior = EFishFightBehavior::AirLeap;
        ++LeapsTriggeredCount;
        SegmentInitialDuration = 0.96f;
        SegmentTimeRemaining = SegmentInitialDuration;
        bAirLeapQTEActive = true;
        bAirLeapQTEResolved = false;
        AirLeapQTEDuration = 0.86f;
        AirLeapQTETimer = AirLeapQTEDuration;
        PlaySplashAudio(FishWorldPos, true, 1.0f, 0.82f);
        SpawnWaterRipple(FVector(FishWorldPos.X, FishWorldPos.Y, CastWater.SurfacePos.Z), 135.f, 1.25f, FLinearColor(0.98f, 0.86f, 0.48f, 0.90f));
        return;
    }

    bAirLeapQTEActive = false;
    bAirLeapQTEResolved = false;

    if (bForceTired || StamFrac <= 0.03f || (FightBehavior == EFishFightBehavior::BurstRun && StamFrac < 0.65f && Rng.FRand() < 0.52f))
    {
        FightBehavior = EFishFightBehavior::TiredRest;
        SegmentInitialDuration = (StamFrac <= 0.05f) ? 4.8f : Rng.FRandRange(2.8f, 3.8f);
        SegmentTimeRemaining = SegmentInitialDuration;
        FishSwimSideSign = 0.f;
        FishLungeDir2D = FVector2D::ZeroVector;
    }
    else
    {
        // Full 4-Direction Fish Lunge System (never repeats the exact same direction twice in a row!):
        //   0 = Left (-1, 0)       -> Counter-pull Right (D / Mouse Right)
        //   1 = Right (+1, 0)      -> Counter-pull Left  (A / Mouse Left)
        //   2 = Deep Dive (0, -1)  -> Counter-pull Up    (W / Mouse Up)
        //   3 = Surface Surge (0,+1)-> Counter-pull Down (S / Mouse Down)
        static const FVector2D kDirs[4] = {
            FVector2D(-1.f,  0.f),
            FVector2D( 1.f,  0.f),
            FVector2D( 0.f, -1.f),
            FVector2D( 0.f,  1.f),
        };
        int32 NextIdx = Rng.RandRange(0, 3);
        if (NextIdx == LastLungeDirIndex)
        {
            NextIdx = (NextIdx + Rng.RandRange(1, 3)) % 4;
        }
        LastLungeDirIndex = NextIdx;
        FightBehavior = EFishFightBehavior::BurstRun;
        SegmentInitialDuration = Rng.FRandRange(2.4f, 3.5f);
        SegmentTimeRemaining = SegmentInitialDuration;
        FishLungeDir2D = kDirs[NextIdx];
        FishSwimSideSign = float(FishLungeDir2D.X);
        if (SmoothedFishLunge2D.IsNearlyZero())
        {
            SmoothedFishLunge2D = FishLungeDir2D;
        }
    }
}

void UFishingComponent::UpdateFighting(float Dt)
{
    const FFishSpeciesSpec& Spec = FishingCatalog::GetSpecies(ActiveSpeciesIdx);
    const APawn* Pawn = OwnerChar.Get();
    const UCameraComponent* Cam = OwnerCamera.Get();
    const FVector AnglerPos = Pawn ? Pawn->GetActorLocation() : (CastTargetPos - FightBaseFwd * FightDistanceCm);

    // 1. Blend 2D Mouse Sweep + W/A/S/D Keys into responsive 4-way counter-pull vector [-1..+1]^2
    MousePullAccum2D = FMath::Vector2DInterpTo(MousePullAccum2D, FVector2D::ZeroVector, Dt, 2.8f);
    MousePullAccum   = float(MousePullAccum2D.X);
    FVector2D RawPull2D(
        FMath::Clamp(LateralKeyAxis * 0.96f + float(MousePullAccum2D.X) * 1.18f, -1.f, 1.f),
        FMath::Clamp(ForwardKeyAxis * 0.96f + float(MousePullAccum2D.Y) * 1.18f, -1.f, 1.f));
    if (RawPull2D.SizeSquared() > 1.f) RawPull2D.Normalize();
    SmoothedPlayerPull2D = FMath::Vector2DInterpTo(SmoothedPlayerPull2D, RawPull2D, Dt, 11.f);
    SmoothedPlayerPull   = float(SmoothedPlayerPull2D.X);

    // 2. Segment Timer & AirLeap QTE Countdown
    SegmentTimeRemaining -= Dt;
    if (FightBehavior == EFishFightBehavior::AirLeap)
    {
        const float LeapU = FMath::Clamp(1.f - SegmentTimeRemaining / 0.96f, 0.f, 1.f);
        FishAirHeightCm = 105.f * FMath::Sin(LeapU * PI);
        FishPitchDeg = -36.f * FMath::Cos(LeapU * PI);
        FishRollDeg = 30.f * FMath::Sin(LeapU * UE_TWO_PI);

        if (bAirLeapQTEActive && !bAirLeapQTEResolved)
        {
            AirLeapQTETimer -= Dt;
            if (AirLeapQTETimer <= 0.f)
            {
                bAirLeapQTEActive = false;
                bAirLeapQTEResolved = true;
                FightDistanceCm = FMath::Min(kMaxBreakDistCm - 150.f, FightDistanceCm + 220.f);
                LineTension01 = FMath::Min(0.95f, LineTension01 + 0.24f);
                PostCallout(TEXT("未能压住跃水 · 鱼线剧烈受力"), ColdSteelUI::Danger, 1.35f);
            }
        }
        if (SegmentTimeRemaining <= 0.f)
        {
            FishAirHeightCm = 0.f;
            PlaySplashAudio(FishWorldPos, true, 0.85f, 1.0f);
            SpawnWaterRipple(FVector(FishWorldPos.X, FishWorldPos.Y, CastWater.SurfacePos.Z), 120.f, 1.15f);
            PickNextFightSegment(false);
        }
    }
    else
    {
        FishAirHeightCm = FMath::FInterpTo(FishAirHeightCm, 0.f, Dt, 12.f);
        if (SegmentTimeRemaining <= 0.f)
        {
            PickNextFightSegment(false);
        }
    }

    // 3. Full 4-Direction Counter-Steer Alignment, Stamina Recovery Penalty & Tension Dynamics
    const FVector2D DesiredPull2D = (FightBehavior == EFishFightBehavior::BurstRun) ? (-FishLungeDir2D) : FVector2D::ZeroVector;
    const float PullMag = float(SmoothedPlayerPull2D.Size());
    const float AlignDot = (PullMag > 0.01f && !DesiredPull2D.IsNearlyZero())
        ? float(FVector2D::DotProduct(SmoothedPlayerPull2D / PullMag, DesiredPull2D))
        : 0.f;

    bCounterAligned     = (FightBehavior == EFishFightBehavior::BurstRun) && (PullMag >= 0.22f) && (AlignDot >= 0.40f);
    bWrongPullDirection = (FightBehavior == EFishFightBehavior::BurstRun) && (PullMag >= 0.22f) && (AlignDot < 0.15f);

    const bool bReeling = bPrimaryHeld;
    const float StamFrac = FishStamina / FMath::Max(1.f, FishMaxStamina);

    float TensionDelta = 0.f;
    float StaminaDelta = 0.f; // Negative = drains fish stamina; Positive = fish RECOVERS stamina!
    float DistDeltaCmS = 0.f;
    bFishRecoveringStamina = false;

    if (FightBehavior == EFishFightBehavior::BurstRun)
    {
        const float PullBoost = Spec.PullStrength * (0.68f + 0.44f * StamFrac);
        if (bCounterAligned)
        {
            // CORRECT opposite pull: exhausts fish rapidly, stabilizes line tension, decays escape progress!
            StaminaDelta = -(28.f + (bReeling ? 7.f : 0.f));
            WrongPullEscape01 = FMath::Max(0.f, WrongPullEscape01 - 0.42f * Dt);
            if (bReeling)
            {
                TensionDelta = 0.28f * PullBoost;
                DistDeltaCmS = -70.f;
            }
            else
            {
                TensionDelta = -0.20f;
                DistDeltaCmS = 22.f;
            }
        }
        else if (bWrongPullDirection)
        {
            // WRONG pull direction: fish RECOVERS stamina rapidly, surges farther away, and builds escape meter!
            StaminaDelta = 18.5f * Spec.PullStrength;
            bFishRecoveringStamina = true;
            const float EscapeRate = (StamFrac >= 0.85f) ? 0.40f : 0.27f;
            WrongPullEscape01 = FMath::Clamp(WrongPullEscape01 + EscapeRate * Dt, 0.f, 1.f);
            TensionDelta = (bReeling ? 0.62f : 0.16f) * PullBoost;
            DistDeltaCmS = (bReeling ? 135.f : 205.f) * PullBoost;
        }
        else
        {
            // Neutral (no counter-pull input): fish catches breath slowly and steadily pulls line out
            StaminaDelta = 4.5f;
            bFishRecoveringStamina = (FishStamina < FishMaxStamina - 0.5f);
            WrongPullEscape01 = FMath::Clamp(WrongPullEscape01 + 0.06f * Dt, 0.f, 1.f);
            TensionDelta = (bReeling ? 0.50f : 0.08f) * PullBoost;
            DistDeltaCmS = (bReeling ? 35.f : 110.f) * PullBoost;
        }
    }
    else if (FightBehavior == EFishFightBehavior::TiredRest)
    {
        // Exhausted prime reeling window! Holding LMB reels fish rapidly in at safe emerald tension!
        WrongPullEscape01 = FMath::Max(0.f, WrongPullEscape01 - 0.55f * Dt);
        if (bReeling)
        {
            StaminaDelta = -6.f;
            TensionDelta = (0.34f - LineTension01) * 2.4f;
            DistDeltaCmS = -275.f * (1.18f - 0.32f * StamFrac);
        }
        else
        {
            // Not holding LMB while fish is exhausted lets it catch a little breath before next surge!
            StaminaDelta = 7.5f;
            bFishRecoveringStamina = (FishStamina < FishMaxStamina - 0.5f);
            TensionDelta = -0.35f;
            DistDeltaCmS = 14.f;
        }
    }
    else // AirLeap
    {
        TensionDelta = bReeling ? 0.42f : -0.10f;
        DistDeltaCmS = bReeling ? -40.f : 30.f;
    }

    FishStamina = FMath::Clamp(FishStamina + StaminaDelta * Dt, 0.f, FishMaxStamina);
    LineTension01 = FMath::Clamp(LineTension01 + TensionDelta * Dt, 0.06f, 1.02f);
    FightDistanceCm = FMath::Clamp(FightDistanceCm + DistDeltaCmS * Dt, 120.f, kMaxBreakDistCm + 50.f);

    // Reward player immediately when fish stamina hits zero during BurstRun -> enter TiredRest "长按左键收线"!
    if (FightBehavior == EFishFightBehavior::BurstRun && FishStamina <= 0.01f)
    {
        PickNextFightSegment(true);
    }

    // 4. Smooth Curved Organic 3D Swim Trajectory (Bounded Turn Rate <= 125 deg/s -> ZERO 90-deg Right-Angle Snaps!)
    if (!FishLungeDir2D.IsNearlyZero())
    {
        const float CurLungeAng = FMath::RadiansToDegrees(FMath::Atan2(float(SmoothedFishLunge2D.Y), float(SmoothedFishLunge2D.X)));
        const float TgtLungeAng = FMath::RadiansToDegrees(FMath::Atan2(float(FishLungeDir2D.Y), float(FishLungeDir2D.X)));
        const float NewLungeRad = FMath::DegreesToRadians(FMath::FixedTurn(CurLungeAng, TgtLungeAng, 130.f * Dt));
        SmoothedFishLunge2D = FVector2D(FMath::Cos(NewLungeRad), FMath::Sin(NewLungeRad));
    }

    FVector RadialOut = FishWorldPos - AnglerPos;
    RadialOut.Z = 0.f;
    float CurDistCm = float(RadialOut.Size());
    if (CurDistCm < 10.f) { RadialOut = FightBaseFwd; CurDistCm = FightDistanceCm; }
    else { RadialOut /= CurDistCm; }
    const FVector TangentRight(-RadialOut.Y, RadialOut.X, 0.f); // UE Left-Handed: Up x RadialOut = Right
    const FVector BaseRight(-FightBaseFwd.Y, FightBaseFwd.X, 0.f);

    FVector DesiredSwim2D = RadialOut;
    float TargetSpeedCmS = 140.f;
    float TargetSubmergeCm = -12.f;
    float TargetPitchDeg = -4.f;

    if (FightBehavior == EFishFightBehavior::BurstRun)
    {
        const float Lx = float(SmoothedFishLunge2D.X);
        const float Ly = float(SmoothedFishLunge2D.Y);
        const float SegElapsed = FMath::Max(0.f, SegmentInitialDuration - SegmentTimeRemaining);
        const float SpeedEase = FMath::SmoothStep(0.f, 0.42f, SegElapsed); // Smooth rounded acceleration into each curve!
        const float WeaveRad = FMath::DegreesToRadians(14.f * FMath::Sin(TotalClock * 2.5f));

        // Compose sweeping curved direction in open water (horizontal runs sweep arcs; DeepDive/SurfaceRush carve broad S-curves!)
        const float LatCurve = (FMath::Abs(Ly) > 0.35f)
            ? (Ly < 0.f ? 0.60f * FMath::Sin(TotalClock * 1.45f) : 0.48f * FMath::Cos(TotalClock * 1.80f))
            : 0.f;
        const float RadialBias = (Ly > 0.1f) ? (0.76f * Ly) : (Ly < -0.1f ? (0.48f * (-Ly)) : 0.24f);
        DesiredSwim2D = TangentRight * (Lx + LatCurve) + RadialOut * RadialBias;
        if (!DesiredSwim2D.Normalize()) DesiredSwim2D = TangentRight;
        DesiredSwim2D = DesiredSwim2D.RotateAngleAxis(FMath::RadiansToDegrees(WeaveRad), FVector::UpVector);

        // Soft bearing-cone boundary steering: gracefully bends fish back into bay well before hitting angle limits!
        const float BearingRad = FMath::Atan2(float(FVector::DotProduct(RadialOut, BaseRight)), float(FVector::DotProduct(RadialOut, FightBaseFwd)));
        FightLateralAngleRad = BearingRad;
        if (BearingRad > 0.56f && FVector::DotProduct(DesiredSwim2D, BaseRight) > 0.f)
        {
            DesiredSwim2D = (DesiredSwim2D - BaseRight * 1.35f).GetSafeNormal();
        }
        else if (BearingRad < -0.56f && FVector::DotProduct(DesiredSwim2D, BaseRight) < 0.f)
        {
            DesiredSwim2D = (DesiredSwim2D + BaseRight * 1.35f).GetSafeNormal();
        }

        const float SpeedScale = bCounterAligned ? 0.72f : (bWrongPullDirection ? 1.28f : 1.0f);
        TargetSpeedCmS = FMath::Lerp(115.f, 225.f * Spec.PullStrength, SpeedEase) * SpeedScale;
        // Distinct 3D depth silhouette for Up (Surface Rush) vs Down (Deep Dive)!
        if (Ly < -0.25f)
        {
            TargetSubmergeCm = -34.f + 4.f * FMath::Sin(TotalClock * 5.f);
            TargetPitchDeg   = -22.f;
        }
        else if (Ly > 0.25f)
        {
            TargetSubmergeCm = -4.f + 3.5f * FMath::Sin(TotalClock * 11.f);
            TargetPitchDeg   = 9.f;
        }
        else
        {
            TargetSubmergeCm = -11.f + 4.5f * FMath::Sin(TotalClock * 9.f);
            TargetPitchDeg   = -4.f;
        }
    }
    else if (FightBehavior == EFishFightBehavior::TiredRest)
    {
        // Exhausted fish glides gently toward angler along a soft meandering curve!
        DesiredSwim2D = (-RadialOut + TangentRight * (0.28f * FMath::Sin(TotalClock * 1.8f))).GetSafeNormal();
        TargetSpeedCmS = bReeling ? 190.f : 42.f;
        TargetSubmergeCm = -5.5f;
        TargetPitchDeg = -2.f;
    }
    else // AirLeap
    {
        DesiredSwim2D = (RadialOut * 0.65f + TangentRight * (0.55f * FMath::Sin(TotalClock * 2.2f))).GetSafeNormal();
        TargetSpeedCmS = 145.f;
        TargetSubmergeCm = FishAirHeightCm;
    }

    // Shoreline repulsion look-ahead (140 cm ahead) so fish organically steers around banks/piers
    const FVector LookAheadPos = FishWorldPos + FVector(FMath::Cos(FishHeadingWorldRad), FMath::Sin(FishHeadingWorldRad), 0.f) * 140.f;
    FWaterSampleResult AheadWater;
    if (GetWorld() && (!SampleWaterAt(LookAheadPos, AheadWater) || AheadWater.DepthCm < 35.f))
    {
        DesiredSwim2D = (FightBaseFwd * 0.75f - TangentRight * FMath::Sign(FightLateralAngleRad) * 0.65f).GetSafeNormal();
    }

    // Bounded smooth heading integration (Max 122 deg/s -> GUARANTEED smooth curves, ZERO right-angle snaps!)
    const float PrevHeadingDeg = FMath::RadiansToDegrees(FishHeadingWorldRad);
    const float DesiredHeadingDeg = FMath::RadiansToDegrees(FMath::Atan2(float(DesiredSwim2D.Y), float(DesiredSwim2D.X)));
    const float MaxTurnDegS = (FightBehavior == EFishFightBehavior::TiredRest) ? 95.f : 122.f;
    const float NewHeadingDeg = FMath::FixedTurn(PrevHeadingDeg, DesiredHeadingDeg, MaxTurnDegS * Dt);
    const float SignedTurnDegS = FMath::FindDeltaAngleDegrees(PrevHeadingDeg, NewHeadingDeg) / FMath::Max(0.001f, Dt);
    FishHeadingWorldRad = FMath::DegreesToRadians(NewHeadingDeg);
    FishSwimSpeedCmS = FMath::FInterpTo(FishSwimSpeedCmS, TargetSpeedCmS, Dt, 5.5f);

    const FVector HeadingVec(FMath::Cos(FishHeadingWorldRad), FMath::Sin(FishHeadingWorldRad), 0.f);
    FVector NextXY = FVector(FishWorldPos.X, FishWorldPos.Y, 0.f) + HeadingVec * (FishSwimSpeedCmS * Dt);

    // Gently tether radial distance toward FightDistanceCm so reeling pulls smoothly along the curved path!
    FVector NextFromAngler = NextXY - FVector(AnglerPos.X, AnglerPos.Y, 0.f);
    const float NextDist = FMath::Max(10.f, float(NextFromAngler.Size()));
    const float BlendedDist = FMath::FInterpTo(NextDist, FightDistanceCm, Dt, 4.8f);
    NextXY = FVector(AnglerPos.X, AnglerPos.Y, 0.f) + (NextFromAngler / NextDist) * BlendedDist;

    FWaterSampleResult FishWater;
    float SurfaceZ = CastWater.SurfacePos.Z;
    if (GetWorld() && SampleWaterAt(NextXY, FishWater))
    {
        SurfaceZ = FishWater.SurfacePos.Z;
        CastWater = FishWater;
    }
    FishSubmergeCurCm = (FightBehavior == EFishFightBehavior::AirLeap)
        ? FishAirHeightCm
        : FMath::FInterpTo(FishSubmergeCurCm, TargetSubmergeCm, Dt, 5.f);

    FishWorldPos = FVector(NextXY.X, NextXY.Y, SurfaceZ + FishSubmergeCurCm);
    FishYawDeg   = FMath::FixedTurn(FishYawDeg, NewHeadingDeg, 220.f * Dt);
    if (FightBehavior != EFishFightBehavior::AirLeap)
    {
        const float TargetRoll = (FightBehavior == EFishFightBehavior::TiredRest)
            ? 24.f
            : FMath::Clamp(SignedTurnDegS * 0.24f, -30.f, 30.f);
        FishRollDeg  = FMath::FInterpTo(FishRollDeg, TargetRoll, Dt, 6.f);
        FishPitchDeg = FMath::FInterpTo(FishPitchDeg, TargetPitchDeg, Dt, 6.f);
    }

    BobberWorldPos = FMath::Lerp(FishWorldPos + FVector(0.f, 0.f, 14.f), AnglerPos, 0.08f);
    BobberWorldPos.Z = FMath::Min(SurfaceZ + 8.f, BobberWorldPos.Z);

    // Periodic dramatic surface splashes & rings during BurstRun!
    FightSplashCooldown -= Dt;
    if (FightSplashCooldown <= 0.f && FightBehavior == EFishFightBehavior::BurstRun)
    {
        FightSplashCooldown = Rng.FRandRange(0.28f, 0.55f);
        SpawnWaterRipple(FVector(FishWorldPos.X, FishWorldPos.Y, SurfaceZ), 88.f, 0.92f);
        PlaySplashAudio(FishWorldPos, true, 0.48f, Rng.FRandRange(1.12f, 1.28f));
    }

    // 5. Drive 16-bone Skeletal Bamboo Rod Curvature from TRUE 3D Line-Pull Vector + 4-Way Counter-Pull!
    float PullPitchBias = 0.f;
    float PullYawBias = 0.f;
    if (RodMeshComp)
    {
        const FTransform RodXf = RodMeshComp->GetComponentTransform();
        const FVector TipWorld = (RodMeshComp->GetBoneIndex(TEXT("rod_tip")) != INDEX_NONE)
            ? RodMeshComp->GetSocketLocation(TEXT("rod_tip"))
            : (RodXf.GetLocation() + RodXf.GetUnitAxis(EAxis::Z) * 168.f);
        const FVector PullLocal = RodXf.InverseTransformVectorNoScale((FishWorldPos - TipWorld).GetSafeNormal());
        PullPitchBias = FMath::Clamp(float(PullLocal.X) * 20.f, -12.f, 22.f);
        PullYawBias   = FMath::Clamp(float(PullLocal.Y) * 28.f, -24.f, 24.f);
    }
    const float DepthPullBias = (FightBehavior == EFishFightBehavior::BurstRun && FishLungeDir2D.Y < -0.25f) ? 18.f : 0.f;
    const float VertPullBias  = -float(SmoothedPlayerPull2D.Y) * 16.f;
    const float TargetPitch = FMath::Clamp(
        FMath::Lerp(28.f, 114.f, FMath::Clamp(LineTension01, 0.f, 1.f)) + PullPitchBias * (0.40f + 0.60f * LineTension01) + DepthPullBias + VertPullBias,
        18.f, 132.f);
    const float TargetYaw = FMath::Clamp(PullYawBias * (0.50f + 0.50f * LineTension01) - float(SmoothedPlayerPull2D.X) * 38.f, -74.f, 74.f);
    SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, TargetPitch, Dt, 12.f);
    SmoothedBendYaw   = FMath::FInterpTo(SmoothedBendYaw, TargetYaw, Dt, 10.f);
    // Load-responsive nonlinear human torque cranking:
    //   - Peaks during bottom-back bicep/lat power pull (~120 deg), labors over top-dead-center (~300 deg)!
    //   - Slows visibly under heavy BurstRun tension so every revolution carries unmistakable weight & resistance!
    float LiveSpoolDeg = FMath::Fmod(TotalClock * 360.f, 360.f);
    if (const UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
    {
        LiveSpoolDeg = RodAnim->GetSpoolAngleDeg();
    }
    const float PowerPullWave = FMath::Sin(FMath::DegreesToRadians(LiveSpoolDeg) - 0.55f);
    const float SafeTension01 = FMath::Clamp(LineTension01, 0.f, 1.f);
    if (bReeling && DistDeltaCmS < -10.f)
    {
        float TargetSpin = 0.f;
        if (FightBehavior == EFishFightBehavior::TiredRest)
        {
            const float BaseSpin = FMath::Lerp(515.f, 435.f, SafeTension01);
            TargetSpin = BaseSpin * (1.0f + 0.16f * PowerPullWave);
        }
        else
        {
            const float BaseSpin = FMath::Lerp(410.f, 265.f, SafeTension01);
            const float TorqueAmp = 0.22f + 0.14f * SafeTension01;
            TargetSpin = BaseSpin * (1.0f + TorqueAmp * PowerPullWave);
        }
        SmoothedReelSpin = FMath::FInterpTo(SmoothedReelSpin, TargetSpin, Dt, 14.f);
    }
    else if (bReeling && DistDeltaCmS <= 25.f)
    {
        // High-tension stalemate: slow straining torque grind against line drag
        const float GrindSpin = 115.f * (1.0f + 0.32f * PowerPullWave);
        SmoothedReelSpin = FMath::FInterpTo(SmoothedReelSpin, GrindSpin, Dt, 12.f);
    }
    else if (DistDeltaCmS > 25.f)
    {
        SmoothedReelSpin = FMath::FInterpTo(SmoothedReelSpin, -460.f * Spec.PullStrength, Dt, 12.f);
    }
    else
    {
        SmoothedReelSpin = FMath::FInterpTo(SmoothedReelSpin, 0.f, Dt, 10.f);
    }

    // 6. Check Win / Escape / Line Snap Conditions!
    if (WrongPullEscape01 >= 1.f)
    {
        if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
        {
            RodAnim->AddWhipImpulse(-420.f, Rng.FRandRange(-130.f, 130.f));
        }
        TriggerFishingFailure(TEXT("拉扯方向错误 · 鱼恢复体力挣脱逃走了！"));
        return;
    }
    if (LineTension01 >= 1.f)
    {
        if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
        {
            RodAnim->AddWhipImpulse(-520.f, Rng.FRandRange(-160.f, 160.f));
        }
        TriggerFishingFailure(TEXT("鱼线张力过载崩断 · 大鱼挣脱逃走！"));
        return;
    }
    if (FightDistanceCm >= kMaxBreakDistCm)
    {
        TriggerFishingFailure(TEXT("放线过远脱钩 · 鱼游入深水逃逸"));
        return;
    }
    if (FightDistanceCm <= kLandDistCm)
    {
        CompleteCatchSuccess();
    }
}

void UFishingComponent::CompleteCatchSuccess()
{
    RevealStartPos = FishWorldPos;
    ReleaseClaimedEcosystemFish(true);
    SmoothedReelSpin = 0.f;
    StopReelAudio(false);
    PlayCastWhooshAudio(1.06f, 0.46f, false);
    PlaySplashAudio(FishWorldPos, true, 0.88f, 1.15f);
    SpawnWaterRipple(FVector(FishWorldPos.X, FishWorldPos.Y, CastWater.SurfacePos.Z), 105.f, 1.1f);

    if (UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
    {
        RodAnim->AddWhipImpulse(-115.f, 0.f, 80.f, 0.f);
    }
    if (UFishingRodAnimInstance* WorldAnim = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
    {
        WorldAnim->AddWhipImpulse(-115.f, 0.f, 80.f, 0.f);
    }

    // Initialize heavy, grounded, critically-damped 3D gravity pendulum hanging straight down from rod_tip!
    // Small initial hoist tilt (~3.8 deg) + high mass damping keeps the fish weighty, serene, and 100% jitter-free!
    bHasPrevRodTip = false;
    bHasPrevPinnedMouth = false;
    PrevRodTipVelCmS = FVector::ZeroVector;
    FilteredRodTipAccCmS2 = FVector::ZeroVector;
    LastPendulumDown = FVector(0.f, 0.f, -1.f);
    const FVector CamFwd2D = OwnerCamera.IsValid()
        ? FVector(OwnerCamera->GetForwardVector().X, OwnerCamera->GetForwardVector().Y, 0.f).GetSafeNormal()
        : (GetOwner() ? FVector(GetOwner()->GetActorForwardVector().X, GetOwner()->GetActorForwardVector().Y, 0.f).GetSafeNormal() : FVector::ForwardVector);
    const float WeightMass = FMath::Clamp(ActiveFishWeightKg / 1.8f, 0.75f, 1.85f);
    const float InitTilt = 0.066f / FMath::Sqrt(WeightMass);
    HangSwingRad     = FVector2D(float(CamFwd2D.X) * InitTilt, float(CamFwd2D.Y) * InitTilt);
    HangSwingVelRadS = FVector2D(float(-CamFwd2D.X) * 0.14f, float(-CamFwd2D.Y) * 0.14f) / FMath::Sqrt(WeightMass);
    HangLineLengthCm = 112.f;
    HangTwistYawDeg  = OwnerCamera.IsValid() ? (OwnerCamera->GetComponentRotation().Yaw + 108.f) : 108.f;
    HangTwistVelDegS = 0.f;
    HangMouthWorldPos = RevealStartPos;

    // Steady natural 1.0x play-rate for dedicated head-pinned `AS_FC_RiverTrout_HookHang` loop (ZERO head-thrash!)
    CatchStruggleBurst01 = 0.f;
    CatchStrugglePlayRate = 1.0f;
    CatchBurst1StartSec = 0.95f;
    CatchBurst2StartSec = 2.15f;
    CatchBurstSign = (Rng.FRand() < 0.5f) ? -1.f : 1.f;
    bCatchBurst1ImpulseFired = true;
    bCatchBurst2ImpulseFired = true;

    // Populate immediate trophy card preview while server authoritatively commits backpack inventory!
    const FFishSpeciesSpec& Spec = FishingCatalog::GetSpecies(ActiveSpeciesIdx);
    HudState.CaughtName = Spec.DisplayName;
    HudState.CaughtHabitat = CastWater.ZoneName.IsEmpty() ? Spec.HabitatLabel : CastWater.ZoneName;
    HudState.CaughtIconRelPath = Spec.IconRelPath;
    HudState.CaughtRarity = Spec.Rarity;
    HudState.CaughtLengthCm = ActiveFishLengthCm;
    HudState.CaughtWeightKg = ActiveFishWeightKg;
    HudState.CaughtGridW = Spec.GridW;
    HudState.CaughtGridH = Spec.GridH;
    HudState.bPerfectStrikeBonus = bPerfectStrike;
    HudState.bAddedToBackpack = true;
    CatchCardTimer = 0.f;
    SetPhase(EFishingPhase::CatchReveal);
    if (LocalCastId && !bQAPreviewMode) ServerCommitFishingCatch(LocalCastId,bPerfectStrike);
}

void UFishingComponent::UpdateCatchReveal(float Dt)
{
    const UCameraComponent* Cam = bQAPreviewMode ? nullptr : OwnerCamera.Get();
    const FVector RefEyePos = Cam
        ? Cam->GetComponentLocation()
        : (GetOwner() ? (bQAPreviewMode ? GetOwner()->GetActorLocation() : GetOwner()->GetActorLocation() + FVector(0.f, 0.f, 70.f)) : FVector::ZeroVector);
    const FRotator RefEyeRot = Cam ? Cam->GetComponentRotation() : (GetOwner() ? GetOwner()->GetActorRotation() : FRotator::ZeroRotator);

    // 1. Live rod tip pivot (fish hangs directly beneath the flexed bamboo tip under TRUE gravity!)
    const UFPSPlayerBodyComponent* Body = GetCachedBodyComp();
    USkeletalMeshComponent* ActiveRod = (Body && Body->IsThirdPersonViewEnabled() && WorldRodMeshComp)
        ? WorldRodMeshComp.Get()
        : (RodMeshComp ? RodMeshComp.Get() : WorldRodMeshComp.Get());

    FVector TipWorld = RefEyePos + RefEyeRot.Vector() * 142.f - FRotationMatrix(RefEyeRot).GetUnitAxis(EAxis::Y) * 24.f + FVector(0.f, 0.f, 114.f);
    if (ActiveRod && ActiveRod->GetBoneIndex(TEXT("rod_tip")) != INDEX_NONE)
    {
        TipWorld = ActiveRod->GetSocketLocation(TEXT("rod_tip"));
    }

    // Heavier mass = slower, denser pendulum inertia + stronger bamboo tip load!
    const float WeightMass = FMath::Clamp(ActiveFishWeightKg / 1.8f, 0.75f, 1.85f);

    // Heavily low-pass-filtered rod-tip acceleration (suppressed during hoist-in so camera/rod bounce NEVER flings the fish wildly!)
    const float AccGate = FMath::SmoothStep(0.45f, 0.88f, PhaseElapsed);
    if (bHasPrevRodTip && Dt > SMALL_NUMBER)
    {
        const FVector InstVel = (TipWorld - PrevRodTipWorldPos) / Dt;
        const FVector SmoothedVel = FMath::VInterpTo(PrevRodTipVelCmS, InstVel, Dt, 7.5f);
        FVector RawAcc = (SmoothedVel - PrevRodTipVelCmS) / Dt;
        RawAcc.X = FMath::Clamp(RawAcc.X, -280.f, 280.f);
        RawAcc.Y = FMath::Clamp(RawAcc.Y, -280.f, 280.f);
        RawAcc.Z = FMath::Clamp(RawAcc.Z, -220.f, 220.f);
        FilteredRodTipAccCmS2 = FMath::VInterpTo(FilteredRodTipAccCmS2, RawAcc * AccGate, Dt, 6.f);
        PrevRodTipVelCmS = SmoothedVel;
    }
    else
    {
        PrevRodTipVelCmS = FVector::ZeroVector;
        FilteredRodTipAccCmS2 = FVector::ZeroVector;
        bHasPrevRodTip = true;
    }
    PrevRodTipWorldPos = TipWorld;

    // 2. Serene Hanging Envelope synchronized with `AS_FC_RiverTrout_HookHang` (2.80s head-pinned loop):
    //    NO violent 145 deg/s whip impulses or 13 rad/s torsional twitch! Only a gentle mid-cycle tail-flick
    //    micro-sway (~0.06 rad/s^2) so the heavy wet trout hangs calmly and organically in front of the player!
    const float LoopU = FMath::Fmod(PhaseElapsed, 2.80f) / 2.80f;
    float FlickEnv = 0.f;
    if (LoopU > 0.34f && LoopU < 0.66f)
    {
        const float S = FMath::Sin(((LoopU - 0.34f) / 0.32f) * PI);
        FlickEnv = S * S;
    }
    CatchStruggleBurst01 = FlickEnv;
    CatchStrugglePlayRate = 1.0f;

    // 3. Heavy, Critically-Damped Small-Amplitude 3D Gravity Pendulum (max swing <= 4.8 deg -> rock-solid weight!)
    // Suspend hooked upper lip right near gentle eye level (EyeZ + 4 cm) so bobber, mouth, line & full trout stay framed in 1P!
    const float DesiredDropZ = FMath::Clamp(float(TipWorld.Z - (RefEyePos.Z + 4.f)), 70.f, 138.f);
    HangLineLengthCm = FMath::FInterpTo(HangLineLengthCm, DesiredDropZ, Dt, 6.f);

    const float L = FMath::Max(60.f, HangLineLengthCm);
    const float GOverL = 980.f / L;
    const float Omega0 = FMath::Sqrt(GOverL);
    // High viscous damping (zeta 0.62..0.76) prevents oscillatory flailing and settles gracefully like wet dead-weight!
    const float Zeta = FMath::Lerp(0.62f, 0.76f, FMath::Clamp((WeightMass - 0.75f) / 1.1f, 0.f, 1.f));
    const float Damp = 2.f * Zeta * Omega0;

    // Very subtle low-frequency recoil from the soft tail flick (NEVER shakes the head!)
    const float SoftTailX = FMath::Sin(TotalClock * 4.5f) * CatchBurstSign;
    const float SoftTailY = FMath::Cos(TotalClock * 4.2f + 0.5f);
    const float RecoilAmp = (0.065f / FMath::Sqrt(WeightMass)) * CatchStruggleBurst01;
    const float TipCouple = 0.10f / WeightMass;

    const float AccX = -GOverL * FMath::Sin(HangSwingRad.X) - Damp * HangSwingVelRadS.X - float(FilteredRodTipAccCmS2.X) * TipCouple / L + RecoilAmp * SoftTailX;
    const float AccY = -GOverL * FMath::Sin(HangSwingRad.Y) - Damp * HangSwingVelRadS.Y - float(FilteredRodTipAccCmS2.Y) * TipCouple / L + RecoilAmp * SoftTailY;
    HangSwingVelRadS.X = FMath::Clamp(HangSwingVelRadS.X + AccX * Dt, -0.45f, 0.45f);
    HangSwingVelRadS.Y = FMath::Clamp(HangSwingVelRadS.Y + AccY * Dt, -0.45f, 0.45f);
    // Tight heavy-weight swing cap (±0.085 rad ≈ ±4.87 deg) guarantees calm grounded presentation even when turning camera!
    HangSwingRad.X     = FMath::Clamp(HangSwingRad.X + HangSwingVelRadS.X * Dt, -0.085f, 0.085f);
    HangSwingRad.Y     = FMath::Clamp(HangSwingRad.Y + HangSwingVelRadS.Y * Dt, -0.085f, 0.085f);

    // Calm slow broadside showcase drift facing the angler (ZERO high-frequency yaw shake!)
    const float TargetTwistYaw = RefEyeRot.Yaw + 108.f + 5.5f * FMath::Sin(TotalClock * 1.35f);
    const float TwistErr = FMath::FindDeltaAngleDegrees(HangTwistYawDeg, TargetTwistYaw);
    HangTwistVelDegS += (TwistErr * 3.2f - HangTwistVelDegS * 3.8f) * Dt;
    HangTwistVelDegS = FMath::Clamp(HangTwistVelDegS, -38.f, 38.f);
    HangTwistYawDeg += HangTwistVelDegS * Dt;

    // Unit vector pointing DOWN from rod_tip along the physical pendulum string (cached for same-frame re-anchor in UpdateRodAndLineVisuals!)
    const float Sx = FMath::Sin(HangSwingRad.X);
    const float Sy = FMath::Sin(HangSwingRad.Y);
    const float SqZ = FMath::Max(0.95f, 1.f - FMath::Clamp(Sx * Sx + Sy * Sy, 0.f, 0.05f));
    const FVector PendulumDown = FVector(Sx, Sy, -FMath::Sqrt(SqZ)).GetSafeNormal();
    LastPendulumDown = PendulumDown;
    const FVector TargetMouthPos = TipWorld + PendulumDown * L;

    // 4. Smooth heavy hoist out of Emerald Lake water -> straight into the grounded gravity pendulum!
    const float U = FMath::Clamp(PhaseElapsed / 0.58f, 0.f, 1.f);
    const float Ease = 1.f - FMath::Pow(1.f - U, 3.f);
    HangMouthWorldPos = FMath::Lerp(RevealStartPos, TargetMouthPos, Ease);
    HangMouthWorldPos.Z += 18.f * U * (1.f - U);

    const FVector LineUp = (TipWorld - HangMouthWorldPos).GetSafeNormal();
    const FVector SafeUp = LineUp.IsNearlyZero() ? FVector::UpVector : LineUp;

    const float Sc = FMath::Clamp(ActiveFishScale, 0.65f, 1.65f);
    FishWorldPos = HangMouthWorldPos - SafeUp * (22.4f * Sc);
    FishYawDeg   = HangTwistYawDeg;
    FishPitchDeg = 84.f;
    FishRollDeg  = 0.f;

    // Clip bobber cleanly ON the taut vertical fishing line 25 cm above the hooked mouth!
    BobberWorldPos = HangMouthWorldPos + SafeUp * 25.f;

    // Steady heavy bamboo dead-weight bow + gentle subtle weight-shift on tail flick (NO violent whip feedback!)
    const float WeightFactor = FMath::Clamp(ActiveFishWeightKg / 2.0f, 0.72f, 1.65f);
    const float SoftFlickPitch = 2.4f * CatchStruggleBurst01;
    const float SoftFlickYaw   = 1.2f * SoftTailY * CatchStruggleBurst01;
    SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, 42.f * WeightFactor + SoftFlickPitch, Dt, 8.f);
    SmoothedBendYaw   = FMath::FInterpTo(SmoothedBendYaw, -5.f + SoftFlickYaw, Dt, 8.f);
    SmoothedReelSpin  = FMath::FInterpTo(SmoothedReelSpin, 0.f, Dt, 12.f);
    LineTension01 = 0.28f;

    if (PhaseElapsed >= 3.45f)
    {
        SetPhase(EFishingPhase::Ready);
    }
}

void UFishingComponent::BeginWeightedRetrieve(bool bFromEscape, const FString& CalloutText, const FLinearColor& CalloutColor)
{
    ReleaseClaimedEcosystemFish(false);
    TwitchLureTimer = -1.f;
    bRetrieveFromEscape = bFromEscape;
    RetrieveStartBobberPos = BobberWorldPos;
    RetrieveDuration = bFromEscape ? 1.18f : 1.12f;
    bRetrieveLiftSplashFired = false;
    bRetrieveSettleImpulseFired = false;
    LineTension01 = 0.f;

    if (!CalloutText.IsEmpty())
    {
        PostCallout(CalloutText, CalloutColor, 1.75f);
    }

    auto PushBoth = [&](float P1, float Y1, float P2, float Y2)
    {
        if (UFishingRodAnimInstance* A = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
            A->AddWhipImpulse(P1, Y1, P2, Y2);
        if (UFishingRodAnimInstance* W = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
            W->AddWhipImpulse(P1, Y1, P2, Y2);
    };

    if (bFromEscape)
    {
        // Sudden loss of line load (fish spat hook / line snapped): crisp unloaded spring snap-back!
        PlayCastWhooshAudio(1.26f, 0.52f, false);
        const float YawKick = Rng.FRandRange(-120.f, 120.f);
        PushBoth(-520.f, YawKick, 390.f, -0.72f * YawKick);
    }
    else
    {
        // Purposeful voluntary retrieve: subtle initial water-drag load before snapping bobber cleanly free!
        PlayCastWhooshAudio(1.12f, 0.50f, false);
        PushBoth(220.f, 0.f, -170.f, 0.f);
    }

    if (!bQAPreviewMode && OwnerChar.IsValid() && OwnerChar->IsLocallyControlled())
        ServerNotifyFishingEnded(true,++LocalRestGeneration);
    SetPhase(EFishingPhase::FailRecover);
}

void UFishingComponent::TriggerFishingFailure(const FString& ReasonText)
{
    BeginWeightedRetrieve(/*bFromEscape=*/true, ReasonText, ColdSteelUI::Danger);
}

void UFishingComponent::UpdateFailRecover(float Dt)
{
    const float T = PhaseElapsed;
    const UFPSPlayerBodyComponent* Body = GetCachedBodyComp();
    USkeletalMeshComponent* ActiveRod = (Body && Body->IsThirdPersonViewEnabled() && WorldRodMeshComp)
        ? WorldRodMeshComp.Get()
        : (RodMeshComp ? RodMeshComp.Get() : WorldRodMeshComp.Get());
    const FVector TipWorld = (ActiveRod && ActiveRod->GetBoneIndex(TEXT("rod_tip")) != INDEX_NONE)
        ? ActiveRod->GetSocketLocation(TEXT("rod_tip"))
        : (OwnerCamera.IsValid()
            ? OwnerCamera->GetComponentLocation() + OwnerCamera->GetForwardVector() * 140.f + FVector(0.f, 0.f, 80.f)
            : RetrieveStartBobberPos);
    const FVector TipHangPos = TipWorld + FVector(0.f, 0.f, -22.f);

    // Stage A (0.00..0.24s): Break bobber cleanly out of lake surface with splash & bamboo elastic unload!
    if (!bRetrieveLiftSplashFired && T >= 0.11f)
    {
        bRetrieveLiftSplashFired = true;
        SpawnWaterRipple(RetrieveStartBobberPos, bRetrieveFromEscape ? 78.f : 62.f, 0.86f);
        PlaySplashAudio(RetrieveStartBobberPos, false, bRetrieveFromEscape ? 0.65f : 0.50f, bRetrieveFromEscape ? 1.15f : 1.28f);
        if (!bRetrieveFromEscape)
        {
            if (UFishingRodAnimInstance* A = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
                A->AddWhipImpulse(-340.f, 0.f, 250.f, 0.f);
            if (UFishingRodAnimInstance* W = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
                W->AddWhipImpulse(-340.f, 0.f, 250.f, 0.f);
        }
    }

    // Bobber trajectory: breaks free of water on Stage A -> zips cleanly back to rod_tip during Stage B -> hangs softly in Stage C!
    if (T < 0.24f)
    {
        const float ULift = FMath::SmoothStep(0.06f, 0.24f, T);
        BobberWorldPos = FMath::Lerp(RetrieveStartBobberPos, TipHangPos, ULift * 0.20f);
        BobberWorldPos.Z += 46.f * ULift;
        const float TargetPitch = bRetrieveFromEscape ? -24.f : FMath::Lerp(24.f, -15.f, ULift);
        SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, TargetPitch, Dt, 18.f);
        SmoothedBendYaw   = FMath::FInterpTo(SmoothedBendYaw, 0.f, Dt, 12.f);
        SmoothedReelSpin  = FMath::FInterpTo(SmoothedReelSpin, (T >= 0.18f) ? 320.f : 0.f, Dt, 14.f);
        LineTension01 = bRetrieveFromEscape ? 0.05f : FMath::Lerp(0.32f, 0.14f, ULift);
    }
    else if (T < 0.84f)
    {
        // Stage B: Brisk unloaded horizontal-fist reel-in (~740 deg/s with organic human torque rhythm!)
        const float UZip = FMath::SmoothStep(0.24f, 0.82f, T);
        const float ZipPath = FMath::Lerp(0.20f, 1.00f, UZip);
        BobberWorldPos = FMath::Lerp(RetrieveStartBobberPos, TipHangPos, ZipPath);
        BobberWorldPos.Z += 46.f * (1.f - UZip) + 32.f * FMath::Sin(UZip * PI);

        float LiveSpoolDeg = FMath::Fmod(TotalClock * 720.f, 360.f);
        if (const UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
        {
            LiveSpoolDeg = RodAnim->GetSpoolAngleDeg();
        }
        const float CadenceWave = FMath::Sin(FMath::DegreesToRadians(LiveSpoolDeg) - 0.55f);
        const float FastSpin = 740.f * (1.0f + 0.14f * CadenceWave);
        SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, FMath::Lerp(15.f, 7.f, UZip) + 1.4f * CadenceWave, Dt, 14.f);
        SmoothedBendYaw   = FMath::FInterpTo(SmoothedBendYaw, 0.f, Dt, 12.f);
        SmoothedReelSpin  = FMath::FInterpTo(SmoothedReelSpin, FastSpin, Dt, 16.f);
        LineTension01 = 0.22f;
    }
    else
    {
        // Stage C: Smooth tuck-settle back into Ready with subtle physical tip rebound nod!
        if (!bRetrieveSettleImpulseFired && T >= 0.86f)
        {
            bRetrieveSettleImpulseFired = true;
            if (UFishingRodAnimInstance* A = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
                A->AddWhipImpulse(145.f, 0.f, -110.f, 0.f);
            if (UFishingRodAnimInstance* W = WorldRodMeshComp ? Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()) : nullptr)
                W->AddWhipImpulse(145.f, 0.f, -110.f, 0.f);
        }
        const float USettle = FMath::Clamp((T - 0.84f) / FMath::Max(0.15f, RetrieveDuration - 0.84f), 0.f, 1.f);
        const float Sway = FMath::Exp(-5.f * USettle) * FMath::Sin(USettle * 11.f) * 4.5f;
        BobberWorldPos = TipHangPos + FVector(Sway, 0.5f * Sway, 0.f);
        SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, 4.f, Dt, 12.f);
        SmoothedBendYaw   = FMath::FInterpTo(SmoothedBendYaw, 0.f, Dt, 12.f);
        SmoothedReelSpin  = FMath::FInterpTo(SmoothedReelSpin, 0.f, Dt, 16.f);
        LineTension01 = 0.08f;
    }

    if (PhaseElapsed >= RetrieveDuration)
    {
        SetPhase(EFishingPhase::Ready);
    }
}

void UFishingComponent::ReleaseClaimedEcosystemFish(bool bWasCaught)
{
    if (EngagedEcoAgentIdx == INDEX_NONE) return;
    if (UForestAquaticEcosystemComponent* Eco = FindAquaticEcosystem())
    {
        Eco->ReleaseEngagedFish(EngagedEcoAgentIdx, bWasCaught, FishWorldPos);
    }
    EngagedEcoAgentIdx = INDEX_NONE;
}

// =============================================================================
// MULTIPLAYER AUTHORITY & REPLICATION
// =============================================================================
void UFishingComponent::OnRep_NetState()
{
    RepState=NetSnapshot;
    RemoteMotionLag = 0.f;

}

void UFishingComponent::SyncNetStateToServer(float Dt, bool bForce)
{
    AFPSGAMECharacter* Char = OwnerChar.Get();
    if (!Char || !Char->IsLocallyControlled()) return;
    // The listen host uses the same cadence as clients. Rest transitions are reliable.
    if (GetNetMode()==NM_Standalone || Phase<=EFishingPhase::Ready) return;

    NetSyncAccum += Dt;
    if (!bForce && NetSyncAccum < 0.08f) return; // 12.5 Hz smooth cosmetic sync for remote observers
    NetSyncAccum = 0.f;
    if (Char->HasAuthority()) NetSnapshot=RepState;
    else ServerSyncVisualState(RepState,LocalRestGeneration);
}

void UFishingComponent::ServerSyncVisualState_Implementation(const FFishingNetState& InState, uint16 Generation)
{
    // Rest and stow are reliable. A delayed cosmetic packet cannot bring a stowed rod back.
    auto* Char=OwnerChar.Get();
    if (!Char || !bRemoteHasRod || Generation!=ServerRestGeneration ||
        InState.Phase<=EFishingPhase::Ready || InState.Phase>EFishingPhase::FailRecover ||
        InState.FightBehavior>EFishFightBehavior::AirLeap || !FishingCatalog::AllSpecies().IsValidIndex(InState.SpeciesIndex) ||
        InState.BobberPos.ContainsNaN() || InState.FishPos.ContainsNaN() ||
        !FMath::IsFinite(InState.FishYawDeg) || !FMath::IsFinite(InState.Tension01) ||
        !FMath::IsFinite(InState.RodBendPitchDeg) || !FMath::IsFinite(InState.RodBendYawDeg) ||
        !FMath::IsFinite(InState.ReelSpinRateDegS) || !FMath::IsFinite(InState.FishScale)) return;
    RepState = InState;
    const FVector Origin=Char->GetActorLocation();
    for (auto* Point : {&RepState.BobberPos,&RepState.FishPos})
        if (FVector::DistSquared(*Point,Origin)>FMath::Square(6000.)) *Point=FVector_NetQuantize10(Origin);
    RepState.FishYawDeg=FRotator::NormalizeAxis(RepState.FishYawDeg);
    RepState.Tension01=FMath::Clamp(RepState.Tension01,0.f,1.f);
    RepState.RodBendPitchDeg=FMath::Clamp(RepState.RodBendPitchDeg,-180.f,180.f);
    RepState.RodBendYawDeg=FMath::Clamp(RepState.RodBendYawDeg,-180.f,180.f);
    RepState.ReelSpinRateDegS=FMath::Clamp(RepState.ReelSpinRateDegS,-5000.f,5000.f);
    RepState.FishScale=FMath::Clamp(RepState.FishScale,.1f,4.f);
    NetSnapshot=RepState;
    RemoteMotionLag = 0.f;
}

void UFishingComponent::ServerNotifyFishingEnded_Implementation(bool bKeepRod, uint16 Generation)
{
    AuthorityCast.bOpen=false;
    ServerRestGeneration=Generation;
    bRemoteHasRod=bKeepRod;
    RepState=FFishingNetState{};
    if (bKeepRod) RepState.Phase=EFishingPhase::Ready;
    NetSnapshot=RepState;
    if (GetOwner()) GetOwner()->ForceNetUpdate();
}

bool UFishingComponent::CanFishOnServer() const
{
    auto* Char=OwnerChar.Get();
    if (!Char || !Char->HasAuthority() || !Char->IsPlayerControlled() || Char->IsTraversing()) return false;
    if (Char->IsDodging() || Char->IsSliding()) return false;
    if (UPlayerKnockdownComponent::IsKnockedDown(Char)) return false;
    if (UFPSFurnitureRestComponent::IsResting(Char)) return false;
    if (UHorseRiderComponent::IsSeated(Char) || UHorseRiderComponent::UsesSaddleHands(Char)) return false;
    if (UVillageOilCarry::IsBlockingWeaponActions(Char)) return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Char)) return false;
    const auto* Health = GetCachedHealthComp();
    if (Health && Health->IsDead()) return false;
    const auto* Body = GetCachedBodyComp();
    if (Body && (Body->IsWorkstationIdle() || Body->CurrentBodyState().Action == EFPSBodyAction::Dead)) return false;
    const auto* Model=ColdSteelAuthority::ForPawn(Char);
    const auto* Rod=Model ? Model->ActiveProductionTool() : nullptr;
    return Rod && Rod->Definition==TEXT("tool_fishing_rod");
}

void UFishingComponent::ServerBeginFishingCast_Implementation(uint32 Id, FVector Water)
{
    const double Now=GetWorld()->GetTimeSeconds();
    FWaterSampleResult Sample;
    if (!Id || Id==AuthorityCast.Serial || Now<AuthorityCast.Opened+.25 || Water.ContainsNaN() || !CanFishOnServer() ||
        !FMath::IsWithinInclusive(FVector::Dist2D(OwnerChar->GetActorLocation(),Water),double(kMinCastDistCm*.75f-100.f),double(kMaxCastDistCm+180.f)) ||
        !SampleWaterAt(Water,Sample) || FMath::Abs(Water.Z-Sample.SurfacePos.Z)>75.)
    {
        ClientFishingRejected(Id);
        return;
    }
    // Server water, weather and cabin upgrades determine the roll once. Visual snapshots never grant loot.
    // Natural 3-tier random wait time distribution (8.0s ~ 34.0s, NEVER instant bite on splashdown!)
    // 22% active cruising bite (8.0-13.5s) | 53% calm lake soak (14.0-23.0s) | 25% patient trophy wait (24.0-34.0s)
    const float Rain = SampleWeatherRainIntensity();
    float ChartBonus=0.f;
    // Resolve the replicated shared rank once per splash, never per aim trace or from the resident's visual loop.
    if (Sample.bEmeraldLake && Sample.DepthCm>=240.f)
        for (TActorIterator<ATemperateHillsWorld> It(GetWorld());It;++It)
            if (It->IsForestVillage())
            {
                if (It->IsFishingCabinRepaired())
                    ChartBonus=VillageOutpostUpgrades::FishingKingBonus(It->GetOutpostUpgradeRanksExt());
                break;
            }
    const uint8 Species = FishingCatalog::RollSpeciesIndex(Sample.DepthCm, Sample.SpeedCmS, Rain, Rng, ChartBonus);
    const FFishSpeciesSpec& Spec = FishingCatalog::GetSpecies(Species);
    const float Length = Rng.FRandRange(Spec.MinLengthCm, Spec.MaxLengthCm);
    const float LenFrac = (Length - Spec.MinLengthCm) / FMath::Max(1.f, Spec.MaxLengthCm - Spec.MinLengthCm);
    const float Weight = FMath::Lerp(Spec.MinWeightKg, Spec.MaxWeightKg, FMath::Pow(LenFrac, 1.25f));
    const float Scale = FMath::Lerp(Spec.MeshScaleMin, Spec.MeshScaleMax, LenFrac);

    const float TierRoll = Rng.FRand();
    float BaseWaitSec = 16.5f;
    if (TierRoll < 0.22f)      BaseWaitSec = Rng.FRandRange(8.0f, 13.5f);
    else if (TierRoll < 0.75f) BaseWaitSec = Rng.FRandRange(14.0f, 23.0f);
    else                       BaseWaitSec = Rng.FRandRange(24.0f, 34.0f);
    const float Wait = FMath::Max(7.5f, BaseWaitSec * (1.f - Rain * 0.18f));
    bRemoteHasRod=true;
    AuthorityCast.Begin(Id,Now,Sample.SurfacePos,Wait);
    AuthorityCast.Species=Species;
    AuthorityCast.Length=Length;
    AuthorityCast.Weight=Weight;
    ClientPrepareFishingCast(Id,Species,Length,Weight,Scale,Wait);
}

void UFishingComponent::ClientPrepareFishingCast_Implementation(uint32 Id,uint8 Species,float Length,float Weight,float Scale,float Wait)
{
    if (Id!=LocalCastId || Phase!=EFishingPhase::Casting) return;
    ActiveSpeciesIdx=Species;
    ActiveFishLengthCm=Length;
    ActiveFishWeightKg=Weight;
    ActiveFishScale=Scale;
    WaitTargetDuration=Wait;
    bCatchPrepared=true;
}

void UFishingComponent::ServerStrikeFishingCast_Implementation(uint32 Id)
{
    if (!CanFishOnServer() || !AuthorityCast.Strike(Id,GetWorld()->GetTimeSeconds()))
    {
        if (Id==AuthorityCast.Serial) AuthorityCast.bOpen=false;
        ClientFishingRejected(Id);
    }
}

void UFishingComponent::ClientFishingRejected_Implementation(uint32 Id)
{
    if (Id!=LocalCastId) return;
    CancelFishing(true);
    CatchCardTimer=0.f;
    PostCallout(TEXT("本次垂钓未结算，请确认装备和水域后重试"),FLinearColor(1.f,.6f,.2f),3.f);
}

void UFishingComponent::ServerCommitFishingCatch_Implementation(uint32 Id,bool bPerfectStrikeBonus)
{
    if (!AuthorityCast.bOpen || Id!=AuthorityCast.Serial) return;
    AFPSGAMECharacter* Char=OwnerChar.Get();
    FWaterSampleResult Water;
    if (!AuthorityCast.Consume(Id,GetWorld()->GetTimeSeconds()) || !CanFishOnServer() ||
        FVector::DistSquared2D(Char->GetActorLocation(),AuthorityCast.Water)>FMath::Square(kMaxCastDistCm+1200.) ||
        !SampleWaterAt(AuthorityCast.Water,Water))
    {
        ClientFishingRejected(Id);
        return;
    }
    const auto& Spec=FishingCatalog::GetSpecies(AuthorityCast.Species);
    auto* Model=ColdSteelAuthority::ForPawn(Char);
    auto* Guest=Model->IsNetShadowProfile() ? Char->GetPlayerState<AColdSteelPlayerState>():nullptr;
    Model->SyncRuntime();
    auto Count=[&](){
        int64 N=0;
        for (const auto& I:Model->ProfileView().Items)
            if (I.Place!=2 && I.Definition==Spec.ItemDefinition) N+=I.Count;
        return N;
    };
    const int64 Before=Count();
    const TArray<TPair<FString,int64>> Loot={{Spec.ItemDefinition,1}};
    // The unclaimed event path atomically persists the guest revision or a shared ground drop.
    const FVector Feet=Char->GetActorLocation()+Char->GetActorForwardVector()*65.f;
    if (!Model->CommitDungeonEvent(Model->Snapshot(),NAME_None,Loot,Feet,Guest))
    {
        ClientFishingRejected(Id);
        return;
    }
    if (Guest) Guest->NotifyWarehouseUpgradeCommitted();
    ClientNotifyCatchCommitted(Count()>Before,AuthorityCast.Species,AuthorityCast.Length,AuthorityCast.Weight,bPerfectStrikeBonus);
}

void UFishingComponent::ClientNotifyCatchCommitted_Implementation(
    bool bAddedToBackpack, uint8 SpeciesIndex, float LengthCm, float WeightKg, bool bPerfectStrikeBonus)
{
    const FFishSpeciesSpec& Spec = FishingCatalog::GetSpecies(SpeciesIndex);
    // Keep SFishingHUDWidget Section 6 active only during QA preview captures; live catches route through the unified bottom-right Notification Rail.
    CatchCardTimer = bQAPreviewMode ? 4.2f : 0.f;
    HudState.bAddedToBackpack = bAddedToBackpack;
    HudState.CaughtName = Spec.DisplayName;
    HudState.CaughtLengthCm = LengthCm;
    HudState.CaughtWeightKg = WeightKg;
    HudState.bPerfectStrikeBonus = bPerfectStrikeBonus;

    if (!bQAPreviewMode)
    {
        if (UGameInstance* GI = GetWorld() ? GetWorld()->GetGameInstance() : nullptr)
        {
            if (auto* Model = GI->GetSubsystem<UColdSteelStatusModel>())
            {
                const FString RarityKey = (Spec.Rarity == EFishRarity::Trophy)
                    ? TEXT("mythic")
                    : ((Spec.Rarity == EFishRarity::Fine) ? TEXT("rare") : TEXT("common"));
                FColdSteelToastCard Card;
                Card.Category = EColdSteelToastCategory::Fishing;
                Card.TagText = (Spec.Rarity == EFishRarity::Trophy)
                    ? TEXT("鱼王")
                    : ((Spec.Rarity == EFishRarity::Fine) ? TEXT("珍稀") : TEXT("普通"));
                Card.MetaText = FString::Printf(TEXT("%d×%d"), FMath::Max(1, Spec.GridW), FMath::Max(1, Spec.GridH));
                Card.BadgeText = bPerfectStrikeBonus ? TEXT("★ 完美刺鱼") : FString();
                Card.Title = Spec.DisplayName;
                Card.Highlight = FString::Printf(TEXT("%.1f cm  ·  %.2f kg"), LengthCm, WeightKg);
                Card.Footer = FString::Printf(TEXT("%s  ·  %s"),
                    *Spec.HabitatLabel, bAddedToBackpack ? TEXT("已收入背包") : TEXT("落于脚边"));
                Card.IconPath = Spec.IconRelPath;
                Card.IconAspect = FVector2D(FMath::Max(1, Spec.GridW), FMath::Max(1, Spec.GridH));
                Card.AccentColor = ColdSteelUI::RarityColor(RarityKey);
                Card.Duration = (Spec.Rarity == EFishRarity::Trophy) ? 5.0f : 4.2f;
                Model->PostToastCard(Card);
            }
        }
    }
}

void UFishingComponent::MountHUD()
{
    if (bHUDMounted || IsDedicatedServerNoVisuals(GetWorld()) || !GEngine || !GEngine->GameViewport) return;
    if (!HUDWidget.IsValid())
    {
        HUDWidget = SNew(SFishingHUDWidget);
    }
    // Cancel UE viewport DPI scale via live SDPIScaler (identical to UColdSteelPhysicalScaleHost!),
    // guaranteeing exact 1:1 physical pixels & official ColdSteel 24/20/16/14/12px font tiers across DPI/F11!
    TWeakObjectPtr<const UFishingComponent> WeakThis(this);
    HUDViewportRoot = SNew(SDPIScaler)
        .DPIScale_Lambda([WeakThis]() -> float
        {
            if (const UFishingComponent* Self = WeakThis.Get())
            {
                if (const UWorld* World = Self->GetWorld(); World && World->GetGameViewport())
                {
                    const float LiveScale = UWidgetLayoutLibrary::GetViewportScale(World);
                    if (LiveScale > 0.05f) return 1.f / LiveScale;
                }
            }
            return 1.f;
        })
        [
            SNew(SWeakWidget).PossiblyNullContent(HUDWidget.ToSharedRef())
        ];
    GEngine->GameViewport->AddViewportWidgetContent(HUDViewportRoot.ToSharedRef(), 18);
    bHUDMounted = true;
    bWasHUDCollapsed = false;
    if (HUDWidget.IsValid()) HUDWidget->SetVisibility(EVisibility::HitTestInvisible);
}

void UFishingComponent::UnmountHUD()
{
    if (!bHUDMounted) return;
    if (GEngine && GEngine->GameViewport && HUDViewportRoot.IsValid())
    {
        GEngine->GameViewport->RemoveViewportWidgetContent(HUDViewportRoot.ToSharedRef());
    }
    HUDViewportRoot.Reset();
    bHUDMounted = false;
    bWasHUDCollapsed = false;
}

void UFishingComponent::GetCameraMotion(FVector& OutLocOffset, FRotator& OutRotOffset) const
{
    OutLocOffset = FVector::ZeroVector;
    OutRotOffset = FRotator::ZeroRotator;
    if (Phase == EFishingPhase::Fighting)
    {
        // Tactile tension camera micro-shudder + gentle 4-way follow + subtle crank-effort body rhythm!
        const float Shake = FMath::Max(0.f, LineTension01 - 0.55f) * 1.45f;
        float CrankPitchPulse = 0.f;
        float CrankRollPulse  = 0.f;
        if (bPrimaryHeld)
        {
            float LiveSpoolDeg = 0.f;
            if (const UFishingRodAnimInstance* RodAnim = RodMeshComp ? Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()) : nullptr)
            {
                LiveSpoolDeg = RodAnim->GetSpoolAngleDeg();
            }
            const float Effort = 0.35f + 0.65f * FMath::Clamp(LineTension01, 0.f, 1.f);
            const float PullWave = FMath::Sin(FMath::DegreesToRadians(LiveSpoolDeg) - 0.55f);
            CrankPitchPulse = -0.22f * Effort * PullWave;
            CrankRollPulse  =  0.26f * Effort * PullWave;
        }
        OutRotOffset.Pitch = float(SmoothedPlayerPull2D.Y) * 1.6f + Shake * FMath::Sin(TotalClock * 31.f) + CrankPitchPulse;
        OutRotOffset.Roll  = float(SmoothedPlayerPull2D.X) * 2.4f + Shake * 0.8f * FMath::Cos(TotalClock * 27.f) + CrankRollPulse;
        OutRotOffset.Yaw   = float(SmoothedPlayerPull2D.X) * 1.8f;
    }
    else if (Phase == EFishingPhase::ChargingCast)
    {
        OutRotOffset.Pitch = 2.8f * CastCharge01;
        OutRotOffset.Roll  = -1.5f * CastCharge01;
    }
}

FString UFishingComponent::RunFishingGameplaySelfAudit(const FVector& WaterFocusWorldPos)
{
    // 1. Audit 200 natural wait-time rolls (min / median / p90 / max)
    FRandomStream AuditRng(20261220);
    TArray<float> Waits;
    Waits.Reserve(200);
    for (int32 i = 0; i < 200; ++i)
    {
        const float R = AuditRng.FRand();
        float W = 16.5f;
        if (R < 0.22f)      W = AuditRng.FRandRange(8.0f, 13.5f);
        else if (R < 0.75f) W = AuditRng.FRandRange(14.0f, 23.0f);
        else                W = AuditRng.FRandRange(24.0f, 34.0f);
        Waits.Add(FMath::Max(7.5f, W));
    }
    Waits.Sort();
    const float WaitMin = Waits[0];
    const float WaitMed = Waits[100];
    const float WaitP90 = Waits[180];
    const float WaitMax = Waits.Last();

    // 2. Audit 4-direction curved trajectory smoothness (16s across forced all 4 directions at 20Hz!)
    const FVector Origin = GetOwner() ? GetOwner()->GetActorLocation() : (WaterFocusWorldPos - FVector(1100.f, 0.f, -150.f));
    CastTargetPos = WaterFocusWorldPos;
    BobberRestAnchor = WaterFocusWorldPos;
    CastWater.bValidWater = true;
    CastWater.SurfacePos = WaterFocusWorldPos;
    CastWater.DepthCm = 240.f;
    ActiveSpeciesIdx = 1;
    ActiveFishScale = 1.1f;
    CommitStrikeSuccess(false);

    static const FVector2D kFourDirs[4] = {
        FVector2D(-1.f, 0.f), FVector2D(1.f, 0.f), FVector2D(0.f, -1.f), FVector2D(0.f, 1.f)
    };
    float MaxTurnStepDeg = 0.f;
    int32 DirVisitedMask = 0;
    TArray<FVector> TrajPts;
    float PrevHeading = FMath::RadiansToDegrees(FishHeadingWorldRad);
    for (int32 Step = 0; Step < 240; ++Step)
    {
        const float T = Step * 0.05f;
        TotalClock = T;
        // Cycle cleanly through all 4 cardinal directions (Left -> Right -> DeepDive -> SurfaceRush) every 3.0s!
        const int32 DirIdx = (Step / 60) % 4;
        DirVisitedMask |= (1 << DirIdx);
        FightBehavior = EFishFightBehavior::BurstRun;
        FishLungeDir2D = kFourDirs[DirIdx];
        SegmentTimeRemaining = 2.0f;
        SegmentInitialDuration = 3.0f;
        // Simulate player pulling correct opposite direction so trajectory runs uninterrupted
        LateralKeyAxis = float(-FishLungeDir2D.X);
        ForwardKeyAxis = float(-FishLungeDir2D.Y);
        bPrimaryHeld = false;
        FishStamina = FMath::Max(35.f, FishStamina);
        FightDistanceCm = FMath::Clamp(FightDistanceCm, 650.f, 1600.f);
        UpdateFighting(0.05f);
        const float CurHeading = FMath::RadiansToDegrees(FishHeadingWorldRad);
        const float DeltaH = FMath::Abs(FMath::FindDeltaAngleDegrees(PrevHeading, CurHeading));
        MaxTurnStepDeg = FMath::Max(MaxTurnStepDeg, DeltaH);
        PrevHeading = CurHeading;
        TrajPts.Add(FishWorldPos);
    }

    // 3. Audit WRONG-DIRECTION stamina recovery + break-free escape!
    CommitStrikeSuccess(false);
    FightBehavior = EFishFightBehavior::BurstRun;
    FishLungeDir2D = FVector2D(-1.f, 0.f); // Fish darts Left -> requires Right (+1,0)
    FishStamina = FishMaxStamina * 0.45f;
    const float StamBeforeWrong = FishStamina;
    float PeakStamDuringWrong = FishStamina;
    bool bEscapedOnWrong = false;
    float EscapeTimeSec = 0.f;
    for (int32 Step = 0; Step < 140; ++Step)
    {
        TotalClock += 0.05f;
        SegmentTimeRemaining = 2.5f;
        // Player deliberately pulls WRONG direction (Left = same as fish!)
        LateralKeyAxis = -1.f;
        ForwardKeyAxis = 0.f;
        bPrimaryHeld = false;
        UpdateFighting(0.05f);
        PeakStamDuringWrong = FMath::Max(PeakStamDuringWrong, FishStamina);
        if (Phase == EFishingPhase::FailRecover)
        {
            bEscapedOnWrong = true;
            EscapeTimeSec = (Step + 1) * 0.05f;
            break;
        }
    }

    // 4. Audit CORRECT counter-pull -> TiredRest -> Hold LMB reel -> CatchReveal!
    CommitStrikeSuccess(true);
    FightBehavior = EFishFightBehavior::BurstRun;
    FishLungeDir2D = FVector2D(0.f, -1.f); // Deep dive -> requires Pull Up (W = +1)
    bool bReachedTired = false;
    bool bReachedCatch = false;
    for (int32 Step = 0; Step < 260; ++Step)
    {
        TotalClock += 0.05f;
        if (FightBehavior == EFishFightBehavior::BurstRun)
        {
            LateralKeyAxis = float(-FishLungeDir2D.X);
            ForwardKeyAxis = float(-FishLungeDir2D.Y);
            bPrimaryHeld = false;
        }
        else if (FightBehavior == EFishFightBehavior::TiredRest)
        {
            bReachedTired = true;
            LateralKeyAxis = 0.f;
            ForwardKeyAxis = 0.f;
            bPrimaryHeld = true;
        }
        UpdateFighting(0.05f);
        if (Phase == EFishingPhase::CatchReveal)
        {
            bReachedCatch = true;
            break;
        }
    }

    // 5. Audit Heavy Catch Pendulum Stability & Natural 2-Burst Struggle (3.4s simulation!)
    float CatchMaxSwingDeg = 0.f;
    float CatchRestSwingDeg = 0.f;
    float CatchMinPlayRate = 99.f;
    float CatchMaxPlayRate = 0.f;
    int32 CatchBurstImpulses = 0;
    if (bReachedCatch)
    {
        ActiveFishWeightKg = 2.6f;
        PhaseElapsed = 0.f;
        for (int32 Step = 0; Step < 68; ++Step)
        {
            PhaseElapsed += 0.05f;
            TotalClock += 0.05f;
            UpdateCatchReveal(0.05f);
            const float SwingDeg = FMath::RadiansToDegrees(float(HangSwingRad.Size()));
            CatchMaxSwingDeg = FMath::Max(CatchMaxSwingDeg, SwingDeg);
            if (Step >= 52) CatchRestSwingDeg = FMath::Max(CatchRestSwingDeg, SwingDeg);
            CatchMinPlayRate = FMath::Min(CatchMinPlayRate, CatchStrugglePlayRate);
            CatchMaxPlayRate = FMath::Max(CatchMaxPlayRate, CatchStrugglePlayRate);
            if (Phase != EFishingPhase::CatchReveal) break;
        }
        CatchBurstImpulses = (bCatchBurst1ImpulseFired ? 1 : 0) + (bCatchBurst2ImpulseFired ? 1 : 0);
    }

    // Cleanly reset back to Inactive so QA actor stays pristine
    SetPhase(EFishingPhase::Inactive);
    bPrimaryHeld = false;
    LateralKeyAxis = 0.f;
    ForwardKeyAxis = 0.f;

    return FString::Printf(
        TEXT("{\"wait_min_s\":%.2f,\"wait_median_s\":%.2f,\"wait_p90_s\":%.2f,\"wait_max_s\":%.2f,"
             "\"all_4_dirs_tested\":%s,\"max_turn_step_deg\":%.2f,\"traj_points\":%d,"
             "\"wrong_stam_before\":%.1f,\"wrong_stam_peak\":%.1f,\"wrong_stamina_recovered\":%s,"
             "\"wrong_escaped\":%s,\"wrong_escape_sec\":%.2f,"
             "\"correct_reached_tired\":%s,\"correct_reached_catch\":%s,"
             "\"catch_max_swing_deg\":%.2f,\"catch_rest_swing_deg\":%.2f,"
             "\"catch_playrate_min\":%.2f,\"catch_playrate_max\":%.2f,\"catch_burst_impulses\":%d}"),
        WaitMin, WaitMed, WaitP90, WaitMax,
        (DirVisitedMask == 15) ? TEXT("true") : TEXT("false"),
        MaxTurnStepDeg, TrajPts.Num(),
        StamBeforeWrong, PeakStamDuringWrong,
        (PeakStamDuringWrong > StamBeforeWrong + 15.f) ? TEXT("true") : TEXT("false"),
        bEscapedOnWrong ? TEXT("true") : TEXT("false"),
        EscapeTimeSec,
        bReachedTired ? TEXT("true") : TEXT("false"),
        bReachedCatch ? TEXT("true") : TEXT("false"),
        CatchMaxSwingDeg, CatchRestSwingDeg,
        CatchMinPlayRate, CatchMaxPlayRate, CatchBurstImpulses);
}
