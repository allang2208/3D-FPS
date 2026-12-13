#include "OffhandShieldComponent.h"
#include "OffhandShieldAssets.h"
#include "ModularShieldVisual.h"
#include "OffhandShieldPistolBrace.h"
#include "ShieldAudioSubsystem.h"
#include "../MeleeGuardComponent.h"
#include "../RuneSwordGuardTuning.h"
#include "../ShieldStats.h"
#include "../Kukri/KukriArmsMeshComponent.h"
#include "../Kukri/KukriWeaponComponent.h"
#include "../Kukri/OffhandQuickClearance.h"
#include "../Kukri/OffhandQuickTransition.h"
#include "../Staff/StaffWeaponComponent.h"
#include "../WoodenTorchComponent.h"
#include "../Unarmed/FPSUnarmedIdleComponent.h"
#include "../../FPSGAMECharacter.h"
#include "../../FPSGAMEPlayerController.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "../../UI/ColdSteelInventoryTypes.h"
#include "../../Skills/LightningHasteSpeed.h"
#include "../../Skills/FPSQuickCombatComponent.h"
#include "../../Skills/ShieldSlamTypes.h"
#include "../../Skills/ShieldChargeTypes.h"
#include "Sound/SoundBase.h"
#include "../../Items/FPSPotionUseComponent.h"
#include "../../Characters/FPSModularOutfitComponent.h"
#include "../../Characters/FPSPlayerBodyComponent.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Movement/FPSFurnitureRestComponent.h"
#include "../../Movement/HorseRiderComponent.h"
#include "../../Movement/FPSFootstepAudioComponent.h"
#include "../../Movement/PlayerKnockdownComponent.h"
#include "../../Building/FPSForgeWorkComponent.h"
#include "../../Building/VoxelBuildComponent.h"
#include "../../WorldGeneration/VillageOilCarry.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/LineBatchComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

namespace
{
    const FVector ShieldStowLowerOffset(-7.f, -3.f, -42.f);
    constexpr float YieldEnterRate = 1.15f;
    constexpr float YieldExitRate = 1.10f;
}

UOffhandShieldComponent::UOffhandShieldComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}

UOffhandShieldComponent* UOffhandShieldComponent::Find(const AActor* Owner)
{
    return Owner ? Owner->FindComponentByClass<UOffhandShieldComponent>() : nullptr;
}

bool UOffhandShieldComponent::IsEquippedOn(const AActor* Owner)
{
    const auto* Shield = Find(Owner);
    return Shield && Shield->IsEquipped();
}

bool UOffhandShieldComponent::PresentsLeftHand(const AActor* Owner)
{
    const auto* Shield = Find(Owner);
    return Shield && Shield->OwnsLeftHand();
}

USkeletalMeshComponent* UOffhandShieldComponent::ArmsMesh() const
{
    return Arms.Get();
}

bool UOffhandShieldComponent::IsGuardActive() const
{
    const auto* Guard = UMeleeGuardComponent::Find(GetOwner());
    return Guard && Guard->IsShieldGuard() && Guard->IsGuardPoseActive();
}

void UOffhandShieldComponent::BeginPlay()
{
    Super::BeginPlay();
    InitializeLocalPresentation();
}

void UOffhandShieldComponent::InitializeLocalPresentation()
{
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    const UGameInstance* GI = Pawn ? Pawn->GetGameInstance() : nullptr;
    if (!Pawn || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || (GI && GI->IsDedicatedServerInstance()))
    {
        SetComponentTickEnabled(false);
        return;
    }
    Camera = Pawn->FindComponentByClass<UCameraComponent>();
    if (!Camera.IsValid())
    {
        SetComponentTickEnabled(false);
        return;
    }
    AddTickPrerequisiteActor(Pawn);
    if (auto* Move = Pawn->GetCharacterMovement()) AddTickPrerequisiteComponent(Move);
    if (auto* Kukri = Pawn->FindComponentByClass<UKukriWeaponComponent>()) AddTickPrerequisiteComponent(Kukri);
    if (auto* Staff = Pawn->FindComponentByClass<UStaffWeaponComponent>()) AddTickPrerequisiteComponent(Staff);
    if (Pawn->AKMViewmodel) AddTickPrerequisiteComponent(Pawn->AKMViewmodel);
    Footsteps = Pawn->FindComponentByClass<UFPSFootstepAudioComponent>();
    if (Footsteps.IsValid()) AddTickPrerequisiteComponent(Footsteps.Get());

    Arms = NewObject<UKukriArmsMeshComponent>(Pawn, TEXT("OffhandShieldArms"));
    Pawn->AddInstanceComponent(Arms);
    Arms->SetupAttachment(Camera.Get());
    Arms->SetRelativeRotation(FRotator(0.f, 90.f, 0.f));
    Arms->bLeftHandOnly = true;
    Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Arms->SetCanEverAffectNavigation(false);
    Arms->SetOnlyOwnerSee(true);
    Arms->SetCastShadow(false);
    Arms->bReceivesDecals = false;
    Arms->bVisibleInRayTracing = false;
    Arms->bAffectDistanceFieldLighting = false;
    Arms->bAffectDynamicIndirectLighting = false;
    Arms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Arms->SetBoundsScale(2.f);
    Arms->SetVisibility(false);
    Arms->RegisterComponent();
    Arms->SetComponentTickEnabled(false);

    ShieldMesh = NewObject<UStaticMeshComponent>(Pawn, TEXT("OffhandShieldMesh"));
    Pawn->AddInstanceComponent(ShieldMesh);
    ShieldMesh->SetupAttachment(Camera.Get());
    ShieldMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ShieldMesh->SetCanEverAffectNavigation(false);
    ShieldMesh->SetOnlyOwnerSee(true);
    ShieldMesh->SetCastShadow(false);
    ShieldMesh->bReceivesDecals = false;
    ShieldMesh->bVisibleInRayTracing = false;
    ShieldMesh->bAffectDistanceFieldLighting = false;
    ShieldMesh->bAffectDynamicIndirectLighting = false;
    ShieldMesh->SetVisibility(false);
    ShieldMesh->RegisterComponent();

    if (auto* Outfit = Pawn->FindComponentByClass<UFPSModularOutfitComponent>()) Outfit->AddTickPrerequisiteComponent(this);
    if (auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>()) Body->AddTickPrerequisiteComponent(this);
    if (auto* Potion = Pawn->FindComponentByClass<UFPSPotionUseComponent>()) Potion->AddTickPrerequisiteComponent(this);

    if (Pawn->GetGameInstance())
        Model = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (Model.IsValid())
        EquipmentChanged = Model->OnChanged.AddWeakLambda(this, [this]() { RefreshEquipment(Model.Get()); });

    RefreshEquipment(Model.Get());
}

void UOffhandShieldComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    SetThrowAimPreview(false);
    CancelShieldThrow(true);
    CancelShieldCharge();
    bChargePendingAirEarthshatter = false;
    ChargeAirEarthshatterRemaining = 0.f;
    if (Model.IsValid() && EquipmentChanged.IsValid())
        Model->OnChanged.Remove(EquipmentChanged);
    if (AssetLoad)
    {
        AssetLoad->CancelHandle();
        AssetLoad.Reset();
    }
    if (ThrowAimPreviewLines)
    {
        ThrowAimPreviewLines->DestroyComponent();
        ThrowAimPreviewLines = nullptr;
    }
    if (ShieldMesh)
    {
        ColdSteelModularShield::Clear(ShieldMesh);
        ShieldMesh->DestroyComponent();
    }
    if (Arms) Arms->DestroyComponent();
    Super::EndPlay(Reason);
}

void UOffhandShieldComponent::RefreshEquipment(UColdSteelStatusModel* Profile)
{
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    UColdSteelStatusModel* ActiveModel = Profile ? Profile : Model.Get();
    if (!ActiveModel && Pawn && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();

    const FColdSteelItem* Shield = nullptr;
    if (ActiveModel && Pawn && Pawn->IsLocallyControlled() && !ActiveModel->ActiveProductionTool())
    {
        Shield = ActiveModel->ActiveShield();
        bEquipmentResolved = true;
    }

    const bool bActive = Shield != nullptr;
    bCachedNotchedRim = bActive && ColdSteelShield::ActiveHasNotchedRim(ActiveModel);
    CachedGuardRaiseSpeedMul = bActive
        ? FMath::Clamp(float(ColdSteelShield::ActiveGuardRaiseSpeedMultiplier(ActiveModel)), 0.75f, 2.20f) : 1.f;
    CachedOffhandReloadLowerSpeedMul = bActive
        ? float(ColdSteelShield::ActiveOffhandReloadLowerSpeedMultiplier(ActiveModel)) : 1.f;
    const FString NextId = Shield ? Shield->InstanceId : FString();
    FString NextMesh = Shield ? ColdSteelInventory::Text(*Shield, TEXT("world_mesh")) : FString();
    if (bActive && NextMesh.IsEmpty())
        NextMesh = OffhandShieldAssets::BucklerMesh;
    const FString NextVisualKey = (Shield && ColdSteelModularShield::Supports(*Shield))
        ? ColdSteelModularShield::Key(*Shield, nullptr, false) : FString();

    if (bActive == bEquipped && ShieldInstance == NextId && ShieldMeshPath == NextMesh && ShieldVisualKey == NextVisualKey)
    {
        UpdateVisibility();
        return;
    }

    if (AssetLoad)
    {
        AssetLoad->CancelHandle();
        AssetLoad.Reset();
    }
    if (auto* Guard = UMeleeGuardComponent::Find(GetOwner()); Guard && Guard->IsShieldGuard())
        Guard->ClearGuard();
    SetThrowAimPreview(false);
    CancelShieldThrow(true);
    CancelShieldCharge();

    bEquipped = bActive;
    ShieldInstance = NextId;
    ShieldMeshPath = NextMesh;
    ShieldVisualKey = NextVisualKey;
    bAssetsReady = false;
    bEquipping = false;
    bAttackYielding = false;
    bWasPresenting = false;
    bGuardPresentation = false;
    bSlamActive = false;
    bSlamSweepFXDone = false;
    bSlamContactDone = false;
    bSlamUsedClientRPC = false;
    bChargeActive = false;
    bChargeUsedClientRPC = false;
    bChargePrepFXDone = false;
    bChargeRushStarted = false;
    bChargeDepenetrated = false;
    bChargeArrested = false;
    bChargeArrestImpact = false;
    ChargeWakeSlot = INDEX_NONE;
    LastClearanceKind = 0;
    SlamFanSlot = INDEX_NONE;
    SlamAge = 0.f;
    SlamImpactAge = -1.f;
    SlamImpactStrength = 0.f;
    SlamHitStopRemaining = 0.f;
    SlamHitStopDuration = 0.f;
    SlamMissApexAge = -1.f;
    ChargeSerial = 0;
    ChargeAge = 0.f;
    ChargeDistanceTarget = 600.f;
    ChargeDistanceMoved = 0.f;
    ChargeHitWidthCM = 115.f;
    ChargeDamageReduction = 0.35f;
    ChargeImpactAge = -1.f;
    ChargeImpactStrength = 0.f;
    ChargeHitStopRemaining = 0.f;
    ChargeHitStopDuration = 0.f;
    ChargeMissBrakeAge = -1.f;
    ChargeBlockRecoilAge = -1.f;
    ChargeHitCount = 0;
    ChargeKillCount = 0;
    ChargeDirection = FVector::ForwardVector;
    ChargePrevLocation = FVector::ZeroVector;
    ChargeHitTargets.Reset();
    CurrentClip = NAME_None;
    CurrentAnimation = nullptr;
    Elapsed = 0.f;
    SwayBlend = 0.f;
    SmoothedOffset = FVector::ZeroVector;
    LastReloadHandoffPhase = 0;
    bReloadLowerWhooshPlayed = false;
    bReloadRaiseBracePlayed = false;
    bEquipWhooshPlayed = false;
    bEquipBracePlayed = false;
    ReloadCancelStartOffset = FVector::ZeroVector;
    ReloadCancelStartRot = FRotator::ZeroRotator;
    bWasBashClearanceActive = false;
    BashClearanceProgress = 0.f;
    BashReturnAge = -1.f;
    BashReturnOffset = FVector::ZeroVector;
    BashReturnAngles = FVector::ZeroVector;
    GuardClearanceWeight = 0.f;
    PistolBraceAlpha = 0.f;
    PistolBraceSettleAge = -1.f;
    PistolRightWeight = 0.f;
    LeftBraceIK = OffhandShieldPistolBrace::FLeftBraceInput();
    if (Arms) Arms->ClearEntry();

    if (!Arms || !ShieldMesh) return;

    if (!bEquipped)
    {
        ColdSteelModularShield::Clear(ShieldMesh);
        Arms->ComponentTags.Remove(TEXT("PreloadModularOutfit"));
        UpdateVisibility();
        return;
    }

    Arms->ComponentTags.AddUnique(TEXT("PreloadModularOutfit"));
    TArray<FSoftObjectPath> CorePaths = {
        FSoftObjectPath(OffhandShieldAssets::ArmsMesh),
        FSoftObjectPath(ShieldMeshPath),
        FSoftObjectPath(OffhandShieldAssets::BucklerThrownMesh),
        FSoftObjectPath(OffhandShieldAssets::EquipClip),
        FSoftObjectPath(OffhandShieldAssets::IdleClip),
        FSoftObjectPath(OffhandShieldAssets::AttackYieldClip),
        FSoftObjectPath(OffhandShieldAssets::GuardClip),
        FSoftObjectPath(OffhandShieldAssets::GuardHitClip),
        FSoftObjectPath(OffhandShieldAssets::GuardBreakClip),
        FSoftObjectPath(OffhandShieldAssets::BashClip),
        FSoftObjectPath(OffhandShieldAssets::SlamClip),
        FSoftObjectPath(OffhandShieldAssets::ChargeClip),
        FSoftObjectPath(OffhandShieldAssets::PistolBraceClip),
        FSoftObjectPath(OffhandShieldAssets::PistolBraceHitClip),
        FSoftObjectPath(OffhandShieldAssets::ThrowClip),
        FSoftObjectPath(OffhandShieldAssets::ThrowCatchClip),
    };
    if (Shield && ColdSteelModularShield::Supports(*Shield))
    {
        ColdSteelModularShield::GatherVisualResources(*Shield, CorePaths, nullptr, false);
        ColdSteelModularShield::GatherVisualResources(*Shield, CorePaths, nullptr, true);
    }
    if (UWorld* World = GetWorld())
    {
        if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
        {
            ShieldAudio->PreloadBank();
        }
    }

    const bool bCoreLoaded = !CorePaths.ContainsByPredicate([](const FSoftObjectPath& P) { return !P.ResolveObject(); });
    if (bCoreLoaded)
    {
        ApplyLoadedAssets();
    }
    else
    {
        // In headless commandlets/reviews, synchronous fallback guarantees immediate animation readiness.
        if (IsRunningCommandlet() || GIsAutomationTesting)
        {
            for (const FSoftObjectPath& P : CorePaths) P.TryLoad();
            ApplyLoadedAssets();
        }
        else
        {
            AssetLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(
                CorePaths, FStreamableDelegate::CreateUObject(this, &UOffhandShieldComponent::ApplyLoadedAssets));
            UpdateVisibility();
        }
    }
}

void UOffhandShieldComponent::ApplyLoadedAssets()
{
    if (!bEquipped || !Arms || !ShieldMesh) return;
    auto* Skin = Cast<USkeletalMesh>(FSoftObjectPath(OffhandShieldAssets::ArmsMesh).ResolveObject());
    auto* Mesh = Cast<UStaticMesh>(FSoftObjectPath(ShieldMeshPath).ResolveObject());
    if (!Skin || !Mesh) return;

    Arms->SetSkeletalMesh(Skin);
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const FColdSteelItem* ActiveShield = ActiveModel ? ActiveModel->ActiveShield() : nullptr;
    if (!(ActiveShield && ColdSteelModularShield::Supports(*ActiveShield)
        && ColdSteelModularShield::Apply(ShieldMesh, *ActiveShield, nullptr, false)))
    {
        ColdSteelModularShield::Clear(ShieldMesh);
        ShieldMesh->SetStaticMesh(Mesh);
    }

    Animations.Reset();
    auto LoadClip = [&](FName Key, const TCHAR* Path)
    {
        if (auto* Seq = Cast<UAnimSequence>(FSoftObjectPath(Path).ResolveObject()))
            Animations.Add(Key, Seq);
    };
    LoadClip(OffhandShieldAssets::ClipEquip, OffhandShieldAssets::EquipClip);
    LoadClip(OffhandShieldAssets::ClipIdle, OffhandShieldAssets::IdleClip);
    LoadClip(OffhandShieldAssets::ClipAttackYield, OffhandShieldAssets::AttackYieldClip);
    LoadClip(OffhandShieldAssets::ClipGuard, OffhandShieldAssets::GuardClip);
    LoadClip(OffhandShieldAssets::ClipGuardHit, OffhandShieldAssets::GuardHitClip);
    LoadClip(OffhandShieldAssets::ClipGuardBreak, OffhandShieldAssets::GuardBreakClip);
    LoadClip(OffhandShieldAssets::ClipBash, OffhandShieldAssets::BashClip);
    LoadClip(OffhandShieldAssets::ClipSlam, OffhandShieldAssets::SlamClip);
    LoadClip(OffhandShieldAssets::ClipCharge, OffhandShieldAssets::ChargeClip);
    LoadClip(OffhandShieldAssets::ClipPistolBrace, OffhandShieldAssets::PistolBraceClip);
    LoadClip(OffhandShieldAssets::ClipPistolBraceHit, OffhandShieldAssets::PistolBraceHitClip);
    LoadClip(OffhandShieldAssets::ClipThrow, OffhandShieldAssets::ThrowClip);
    LoadClip(OffhandShieldAssets::ClipThrowCatch, OffhandShieldAssets::ThrowCatchClip);

    bAssetsReady = Animations.Contains(OffhandShieldAssets::ClipIdle);
    if (bAssetsReady)
    {
        if (Animations.Contains(OffhandShieldAssets::ClipEquip))
        {
            bEquipping = true;
            bEquipWhooshPlayed = false;
            bEquipBracePlayed = false;
            SetClip(OffhandShieldAssets::ClipEquip, false, 0.f);
        }
        else
        {
            bEquipping = false;
            SetClip(OffhandShieldAssets::ClipIdle, true, 0.f);
        }
    }
    UpdateVisibility();
}

bool UOffhandShieldComponent::CanOperateLeftHand() const
{
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!bEquipped || !bAssetsReady || !Pawn || !Pawn->IsLocallyControlled()) return false;
    if (!Arms || !Arms->GetSkeletalMeshAsset() || !ShieldMesh || !ShieldMesh->GetStaticMesh()) return false;
    if (Pawn->HasOffhandPistol() || Pawn->IsTraversing()) return false;
    if (UFPSFurnitureRestComponent::IsResting(Pawn) || UHorseRiderComponent::UsesSaddleHands(Pawn)) return false;
    if (UVillageOilCarry::IsBlockingWeaponActions(Pawn)) return false;
    if (const auto* Forge = Pawn->FindComponentByClass<UFPSForgeWorkComponent>(); Forge && Forge->IsWorking()) return false;
    if (const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return false;

    const auto* PC = Cast<APlayerController>(Pawn->GetController());
    if (!PC) return false;
    if (PC->PlayerCameraManager && PC->GetViewTarget() && PC->GetViewTarget() != Pawn) return false;
    if (const auto* Build = PC->FindComponentByClass<UVoxelBuildComponent>(); Build && Build->IsBuilding() && !Build->IsPanelOpen()) return false;

    // Shared offhand pistol reload handoff: yield left hand during native reload segment & exit transfer.
    if (Pawn->GetOffhandReloadPhase() == EOffhandReloadPhase::Reload || Pawn->IsOffhandReloadArmExiting()) return false;
    if (Pawn->HasInventoryWeapon())
    {
        if (Pawn->IsReloading() && Pawn->GetOffhandReloadPhase() != EOffhandReloadPhase::Raise) return false;
        if (Pawn->GetWeaponState() == EAKMWeaponState::Inspecting || Pawn->GetWeaponState() == EAKMWeaponState::QuickCombat) return false;
    }
    return true;
}

bool UOffhandShieldComponent::OwnsLeftHand() const
{
    if (!CanOperateLeftHand()) return false;
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (const auto* Body = Pawn ? Pawn->FindComponentByClass<UFPSPlayerBodyComponent>() : nullptr; Body && Body->IsThirdPersonViewEnabled())
        return false;
    return true;
}

void UOffhandShieldComponent::SampleBodyShieldState(uint8& OutPose, float& OutProgress) const
{
    OutPose = 0;
    OutProgress = 0.f;
    if (!bEquipped) return;
    if (bChargeActive)
    {
        OutPose = 8;
        OutProgress = FMath::Clamp(ChargeAge / ShieldCharge::LengthSeconds, 0.f, 1.f);
        return;
    }
    if (ThrowPhase == EShieldThrowPhase::Catching)
    {
        OutPose = 11;
        OutProgress = FMath::Clamp(ThrowCatchAge / ShieldThrow::CatchLengthSeconds, 0.f, 1.f);
        return;
    }
    if (ThrowPhase == EShieldThrowPhase::Throwing || ThrowPhase == EShieldThrowPhase::InFlight)
    {
        OutPose = 10;
        OutProgress = ThrowPhase == EShieldThrowPhase::InFlight
            ? 1.f
            : FMath::Clamp(ThrowAge / ShieldThrow::ThrowLengthSeconds, 0.f, 1.f);
        return;
    }
    if (bSlamActive)
    {
        OutPose = 7;
        OutProgress = FMath::Clamp(SlamAge / ShieldSlam::LengthSeconds, 0.f, 1.f);
        return;
    }
    if (const auto* Quick = GetOwner() ? GetOwner()->FindComponentByClass<UFPSQuickCombatComponent>() : nullptr;
        Quick && Quick->GetStyle() == EQuickCombatStyle::ShieldBash && Quick->IsOccupyingLeftHand())
    {
        OutPose = 6;
        OutProgress = FMath::Clamp(Quick->GetActionAge() / FMath::Max(0.01f, Quick->GetSourceLength()), 0.f, 1.f);
        return;
    }
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (const auto* Guard = UMeleeGuardComponent::Find(GetOwner()); Guard && Guard->IsShieldGuard() && Guard->IsGuardPoseActive())
    {
        FName Clip = NAME_None;
        float Seconds = 0.f, Age = 0.f;
        Guard->GetShieldGuardPose(Clip, Seconds, Age);
        if (Guard->IsGuardBreakActive())
        {
            OutPose = 5;
            OutProgress = FMath::Clamp(Age / GuardClipLength(OffhandShieldAssets::ClipGuardBreak, OffhandShieldAssets::GuardBreakSeconds), 0.f, 1.f);
            return;
        }
        if (Guard->IsGuardReacting())
        {
            OutPose = 4;
            OutProgress = FMath::Clamp(Age / GuardClipLength(OffhandShieldAssets::ClipGuardHit, OffhandShieldAssets::GuardHitSeconds), 0.f, 1.f);
            return;
        }
        const float GuardFrac = FMath::Clamp(Guard->PoseTime() / FMath::Max(0.01f, Guard->GuardRaiseSeconds()), 0.f, 1.f);
        if (Guard->IsPistolShieldGuard())
        {
            OutPose = 9;
            OutProgress = Pawn ? FMath::Max(FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f), GuardFrac) : GuardFrac;
            return;
        }
        OutPose = 3;
        OutProgress = GuardFrac;
        return;
    }
    if (Pawn && Pawn->IsPistolShieldBracedADS())
    {
        OutPose = 9;
        OutProgress = FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f);
        return;
    }
    if (bEquipping)
    {
        OutPose = 1;
        OutProgress = FMath::Clamp(Elapsed / GuardClipLength(OffhandShieldAssets::ClipEquip, OffhandShieldAssets::EquipSeconds), 0.f, 1.f);
        return;
    }
    if (bAttackYielding)
    {
        const float YieldIn = FMath::Max(0.01f, OffhandShieldAssets::YieldInSeconds);
        const float HoldEnd = FMath::Max(YieldIn, OffhandShieldAssets::YieldHoldEndSeconds);
        const float YieldLen = FMath::Max(HoldEnd + 0.01f, GuardClipLength(OffhandShieldAssets::ClipAttackYield, OffhandShieldAssets::YieldLengthSeconds));
        OutPose = 2;
        if (Elapsed < YieldIn)
            OutProgress = FMath::Clamp(Elapsed / YieldIn, 0.f, 1.f);
        else if (Elapsed <= HoldEnd)
            OutProgress = 1.f;
        else
            OutProgress = FMath::Clamp(1.f - (Elapsed - HoldEnd) / (YieldLen - HoldEnd), 0.f, 1.f);
        return;
    }
}

void UOffhandShieldComponent::UpdateVisibility()
{
    if (!Arms || !ShieldMesh) return;
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bShow = OwnsLeftHand();
    const auto* Potion = Pawn ? Pawn->FindComponentByClass<UFPSPotionUseComponent>() : nullptr;
    const bool bShowShield = bShow && !IsShieldAbsentFromHand() && (!Potion || !Potion->IsOffhandWeaponHidden()) && (!Pawn || !Pawn->IsDoorPushActive());
    if (Arms->IsVisible() != bShow) Arms->SetVisibility(bShow);
    if (ShieldMesh->IsVisible() != bShowShield) ShieldMesh->SetVisibility(bShowShield, true);
}

void UOffhandShieldComponent::SetClip(FName Name, bool bLoop, float BlendSeconds)
{
    if (!Arms) return;
    if (BlendSeconds > 0.f && !CurrentClip.IsNone() && Name != CurrentClip)
        Arms->CaptureEntry(BlendSeconds);
    CurrentClip = Name;
    CurrentAnimation = Animations.FindRef(Name);
    Elapsed = 0.f;
    if (!CurrentAnimation) return;
    Arms->PlayAnimation(CurrentAnimation, bLoop);
    Arms->SetPlayRate(0.f);
    SamplePose(0.f);
}

void UOffhandShieldComponent::SamplePose(float Time)
{
    if (!Arms || !CurrentAnimation) return;
    Arms->SetPosition(Time, false);
    Arms->TickAnimation(0.f, false);
    Arms->RefreshBoneTransforms();
    SyncShieldTransform();
}

void UOffhandShieldComponent::SyncShieldTransform()
{
    if (!Arms || !ShieldMesh || !Arms->GetSkeletalMeshAsset()) return;
    FTransform HandFrame = Arms->GetSocketTransform(TEXT("hand_l"), RTS_World);
    HandFrame.SetScale3D(FVector::OneVector);
    ShieldMesh->SetWorldTransform(OffhandShieldAssets::ShieldInHandL() * HandFrame);
}

bool UOffhandShieldComponent::ShouldYieldForMainHandAttack() const
{
    if (IsShieldThrowActive()) return false;
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn) return false;

    if (const auto* Kukri = Pawn->FindComponentByClass<UKukriWeaponComponent>();
        Kukri && Kukri->IsEquipped() && !Kukri->IsLoneOffhand())
    {
        if (Kukri->IsAttacking() || Kukri->IsHeavyCharging() || Kukri->IsHeavyAttackActive()
            || Kukri->IsDashAttackActive() || Kukri->IsQuickCombatActive()
            || Kukri->IsUppercutActive() || Kukri->IsWhirlwindActive() || Kukri->IsShadowStepActive())
            return true;
    }

    if (const auto* Staff = Pawn->FindComponentByClass<UStaffWeaponComponent>();
        Staff && Staff->IsEquipped() && (Staff->IsPrimaryAttacking() || Staff->IsQuickCombatActive()))
    {
        return true;
    }

    if (const auto* Torch = Pawn->FindComponentByClass<UWoodenTorchComponent>(); Torch && Torch->HoldsRight())
    {
        if (const auto* Staff = Pawn->FindComponentByClass<UStaffWeaponComponent>(); Staff && Staff->IsBusy())
            return true;
    }

    if (const auto* Unarmed = Pawn->FindComponentByClass<UFPSUnarmedIdleComponent>();
        Unarmed && Unarmed->IsEquipped() && Unarmed->IsPunching())
    {
        return true;
    }

    // Pistols never sweep a melee blade across the left lane: never trigger AttackYield on pistol fire.
    // Instead, the shield remains at its relaxed ready stance and couples in-place to gunshot recoil tremor.
    return false;
}

void UOffhandShieldComponent::AdvanceEquipOrLocomotion(float Delta)
{
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    const float Speed = LightningHaste::ActionSpeed(GetOwner());
    // Maintain braced shield pose continuously during pistol ADS even while guard re-raise cooldown or 0-stamina is active.
    const FName BraceClip = GuardClipForHost(true, false);
    if (Pawn && Pawn->IsPistolShieldBracedADS() && Animations.Contains(BraceClip))
    {
        bEquipping = false;
        bAttackYielding = false;
        if (CurrentClip != BraceClip)
            SetClip(BraceClip, false, 0.08f);
        Elapsed = OffhandShieldAssets::AdvanceGuardView(CurrentAnimation, Elapsed, Delta, Speed);
        SamplePose(Elapsed);
        return;
    }
    const bool bWantYield = ShouldYieldForMainHandAttack() && Animations.Contains(OffhandShieldAssets::ClipAttackYield);

    if (bEquipping)
    {
        Elapsed += Delta * Speed;
        const float Len = GuardClipLength(OffhandShieldAssets::ClipEquip, OffhandShieldAssets::EquipSeconds);
        const float EquipU = FMath::Clamp(Elapsed / FMath::Max(0.01f, Len), 0.f, 1.f);
        if (GetNetMode() != NM_DedicatedServer)
        {
            if (UWorld* World = GetWorld())
            {
                if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                {
                    const FVector CuePos = GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector;
                    if (!bEquipWhooshPlayed && EquipU >= 0.10f)
                    {
                        bEquipWhooshPlayed = true;
                        ShieldAudio->PlayCue(GetOwner(), EShieldAudioCue::Whoosh, CuePos, true, 0.36f, 1.00f);
                    }
                    if (!bEquipBracePlayed && EquipU >= 0.64f)
                    {
                        bEquipBracePlayed = true;
                        ShieldAudio->PlayCue(GetOwner(), EShieldAudioCue::GuardBrace, CuePos, true, 0.44f, 1.00f);
                    }
                }
            }
        }
        // Allow immediate attack-yield handoff once the buckler is raised past half draw.
        if (bWantYield && Elapsed >= Len * 0.55f)
        {
            bEquipping = false;
            bAttackYielding = true;
            SetClip(OffhandShieldAssets::ClipAttackYield, false, 0.08f);
            return;
        }
        if (Elapsed >= Len)
        {
            bEquipping = false;
            if (bWantYield)
            {
                bAttackYielding = true;
                SetClip(OffhandShieldAssets::ClipAttackYield, false, 0.08f);
            }
            else
            {
                SetClip(OffhandShieldAssets::ClipIdle, true, 0.06f);
            }
            return;
        }
        // Non-linear time warp for A_Shield_Equip: crisp anticipation -> energetic haul -> weighty settle.
        SamplePose(OffhandShieldAssets::EquipClipFraction(EquipU) * Len);
        return;
    }

    if (bAttackYielding)
    {
        const float YieldIn = OffhandShieldAssets::YieldInSeconds;
        const float HoldEnd = OffhandShieldAssets::YieldHoldEndSeconds;
        const float YieldLen = GuardClipLength(OffhandShieldAssets::ClipAttackYield, OffhandShieldAssets::YieldLengthSeconds);

        if (bWantYield)
        {
            if (Elapsed < YieldIn)
            {
                Elapsed = FMath::Min(YieldIn, Elapsed + Delta * Speed * YieldEnterRate);
            }
            else
            {
                // Hold gently inside the authored clearance band [YieldIn, HoldEnd] while main hand keeps attacking.
                const float Span = FMath::Max(0.02f, HoldEnd - YieldIn);
                const float Next = Elapsed + Delta * 0.35f;
                Elapsed = Next > HoldEnd ? YieldIn + FMath::Fmod(Next - YieldIn, Span) : Next;
            }
        }
        else
        {
            if (Elapsed < HoldEnd)
            {
                // Snap cleanly to the release shoulder (identical pose to YieldIn) for crisp return to Idle.
                Elapsed = FMath::Max(Elapsed, HoldEnd);
            }
            Elapsed += Delta * Speed * YieldExitRate;
            if (Elapsed >= YieldLen)
            {
                bAttackYielding = false;
                SetClip(OffhandShieldAssets::ClipIdle, true, 0.08f);
                return;
            }
        }
        SamplePose(Elapsed);
        return;
    }

    if (bWantYield)
    {
        bAttackYielding = true;
        SetClip(OffhandShieldAssets::ClipAttackYield, false, 0.06f);
        return;
    }

    if (CurrentClip != OffhandShieldAssets::ClipIdle)
    {
        SetClip(OffhandShieldAssets::ClipIdle, true, OffhandShieldAssets::EntryBlendSeconds);
        return;
    }

    const float IdleLen = GuardClipLength(OffhandShieldAssets::ClipIdle, OffhandShieldAssets::IdleSeconds);
    Elapsed = FMath::Fmod(Elapsed + Delta, IdleLen);
    SamplePose(Elapsed);
}

void UOffhandShieldComponent::TickComponent(float Delta, ELevelTick Type, FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta, Type, Tick);
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !Pawn->IsLocallyControlled())
    {
        if (bThrowAimPreview) SetThrowAimPreview(false);
        return;
    }
    if (!bEquipmentResolved) RefreshEquipment(Model.Get());
    if (!bEquipped)
    {
        if (bThrowAimPreview) SetThrowAimPreview(false);
        return;
    }

    UpdateVisibility();
    const bool bOperating = CanOperateLeftHand();
    if (!bOperating)
    {
        if (bThrowAimPreview) SetThrowAimPreview(false);
        bWasPresenting = false;
        bGuardPresentation = false;
        PistolBraceAlpha = 0.f;
        PistolBraceSettleAge = -1.f;
        LeftBraceIK.bActive = false;
        return;
    }
    if (bThrowAimPreview)
    {
        RefreshThrowAimPreview();
    }

    if (!bWasPresenting)
    {
        bWasPresenting = true;
        // Re-entering after a non-reload hide triggers a smooth draw raise into Idle.
        if (!Pawn->IsOffhandReloadActive() && Animations.Contains(OffhandShieldAssets::ClipEquip) && !IsGuardActive() && !IsShieldThrowActive())
        {
            bEquipping = true;
            bEquipWhooshPlayed = false;
            bEquipBracePlayed = false;
            bAttackYielding = false;
            Arms->ClearEntry();
            SetClip(OffhandShieldAssets::ClipEquip, false, 0.f);
        }
    }

    // Separate reload sling-back/return (exact non-linear shoulder-pivoted arc) from potion stow.
    const EOffhandReloadPhase ReloadPhase = Pawn->GetOffhandReloadPhase();
    const uint8 ReloadPhaseRaw = static_cast<uint8>(ReloadPhase);
    if (LastReloadHandoffPhase != ReloadPhaseRaw)
    {
        LastReloadHandoffPhase = ReloadPhaseRaw;
        bReloadLowerWhooshPlayed = false;
        bReloadRaiseBracePlayed = false;
    }
    const bool bShieldReloadLower = ReloadPhase == EOffhandReloadPhase::Lower;
    const bool bShieldReloadRaise = ReloadPhase == EOffhandReloadPhase::Raise;
    const bool bShieldReloadMotion = bShieldReloadLower || bShieldReloadRaise;

    const auto* Potion = Pawn->FindComponentByClass<UFPSPotionUseComponent>();
    const float PotionStow = (Potion && Potion->IsStowingOffhand()) ? Potion->OffhandLowerWeight() : 0.f;
    const float Stow = FMath::Max(Pawn->GetOffhandReloadLowerWeight(), PotionStow);

    const bool bBashing = IsQuickCombatActive();
    const bool bSlamming = bSlamActive;
    const bool bCharging = bChargeActive;
    const bool bThrowing = IsShieldThrowActive();
    const auto* BraceGuard = UMeleeGuardComponent::Find(Pawn);
    const bool bGuardBreakingNow = BraceGuard && BraceGuard->IsGuardBreakActive();
    const bool bGuardReactingNow = BraceGuard && BraceGuard->IsGuardReacting();
    const bool bPistolShieldContext = Pawn->HasInventoryWeapon() && Pawn->IsPistolWeapon() && !Pawn->HasOffhandPistol()
        && !bBashing && !bSlamming && !bCharging && !bThrowing && !bGuardBreakingNow && !bShieldReloadMotion && Stow <= UE_SMALL_NUMBER;
    const bool bBracedActive = bPistolShieldContext
        && (Pawn->IsPistolShieldBracedADS()
            || (BraceGuard && BraceGuard->IsPistolShieldGuard()
                && (BraceGuard->IsGuarding() || BraceGuard->IsReturningGuard() || bGuardReactingNow)));
    const bool bPistolIdleRelax = bPistolShieldContext && !bBracedActive && !bGuardPresentation && !bEquipping && !Pawn->IsSprinting();
    UpdatePistolBraceKinematics(Delta, Pawn, bPistolIdleRelax, bBracedActive, bGuardReactingNow);

    const bool bAllowSway = !bBashing && !bSlamming && !bCharging && !bThrowing && !bGuardPresentation && !bBracedActive && !bEquipping && !bAttackYielding && !bShieldReloadMotion && Stow <= UE_SMALL_NUMBER;
    const auto* Move = Pawn->GetCharacterMovement();
    const float Speed2D = Pawn->GetVelocity().Size2D();
    const bool bMoving = bAllowSway && Move && Move->IsMovingOnGround() && !Pawn->IsSliding() && !Pawn->IsDodging() && Speed2D > 20.f;
    const float TargetSway = bMoving ? FMath::Clamp((Speed2D - 20.f) / FMath::Max(1.f, Move->MaxWalkSpeed - 20.f), 0.f, 1.f) : 0.f;
    SwayBlend = FMath::Lerp(SwayBlend, TargetSway, 1.f - FMath::Exp(-10.f * FMath::Max(0.f, Delta)));
    if (bMoving && Footsteps.IsValid())
        GaitPhase = Footsteps->GetStridePhaseRadians();
    else if (bMoving)
        GaitPhase += Delta * (Pawn->IsSprinting() ? 11.5f : 8.f);

    const float SprintScale = Pawn->IsSprinting() ? 1.55f : 1.f;
    const FVector SwayOffset = SwayBlend > UE_SMALL_NUMBER
        ? FVector(
            0.35f * FMath::Sin(GaitPhase * 2.f) * SwayBlend * SprintScale,
            0.75f * FMath::Cos(GaitPhase) * SwayBlend * SprintScale,
            -0.65f * FMath::Abs(FMath::Sin(GaitPhase)) * SwayBlend * SprintScale)
        : FVector::ZeroVector;
    // Potion stow + locomotion sway remain smoothed; Reload sling & Equip sweep evaluate analytically with zero exponential smearing.
    const FVector TargetOffset = ShieldStowLowerOffset * PotionStow + SwayOffset;
    if (bShieldReloadMotion && PotionStow <= UE_SMALL_NUMBER)
    {
        SmoothedOffset = FMath::Lerp(SmoothedOffset, FVector::ZeroVector, 1.f - FMath::Exp(-32.f * FMath::Max(0.f, Delta)));
        if (SmoothedOffset.SizeSquared() < 1e-4f) SmoothedOffset = FVector::ZeroVector;
    }
    else
    {
        SmoothedOffset = FMath::Lerp(SmoothedOffset, TargetOffset, 1.f - FMath::Exp(-18.f * FMath::Max(0.f, Delta)));
    }

    FVector HandoffOffset = FVector::ZeroVector;
    FRotator HandoffRot = FRotator::ZeroRotator;
    if (bShieldReloadLower)
    {
        const float P = Pawn->GetOffhandReloadProgress();
        OffhandShieldAssets::SampleReloadSlingLower(P, HandoffOffset, HandoffRot);
        ReloadCancelStartOffset = HandoffOffset;
        ReloadCancelStartRot = HandoffRot;
        if (!bReloadLowerWhooshPlayed && P >= 0.12f && GetNetMode() != NM_DedicatedServer)
        {
            bReloadLowerWhooshPlayed = true;
            if (UWorld* World = GetWorld())
            {
                if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                {
                    const float Pitch = FMath::Clamp(1.06f * FMath::Sqrt(FMath::Max(0.5f, CachedOffhandReloadLowerSpeedMul)), 1.02f, 1.24f);
                    ShieldAudio->PlayCue(GetOwner(), EShieldAudioCue::Whoosh, Pawn->GetActorLocation(), true, 0.48f, Pitch);
                }
            }
        }
    }
    else if (bShieldReloadRaise)
    {
        const float P = Pawn->GetOffhandReloadProgress();
        if (Pawn->IsOffhandReturningFromReload())
        {
            const float Lift = FMath::Clamp(
                (P - FOffhandReloadHandoff::BodyReturnTransferFraction) / (1.f - FOffhandReloadHandoff::BodyReturnTransferFraction),
                0.f, 1.f);
            const float ReturnW = Pawn->GetOffhandReloadReturnWeight();
            OffhandShieldAssets::SampleReloadSlingRaise(Lift, ReturnW, HandoffOffset, HandoffRot);
            if (!bReloadRaiseBracePlayed && Lift >= 0.62f && ReturnW >= 0.45f && GetNetMode() != NM_DedicatedServer)
            {
                bReloadRaiseBracePlayed = true;
                if (UWorld* World = GetWorld())
                {
                    if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                    {
                        ShieldAudio->PlayCue(GetOwner(), EShieldAudioCue::GuardBrace, Pawn->GetActorLocation(), true, 0.46f, 1.03f);
                    }
                }
            }
        }
        else
        {
            // Early reload cancel mid-lower: unwind smoothly from the exact captured whip pose (zero pop).
            const float D = 1.f - OffhandShieldAssets::Quintic01(P);
            HandoffOffset = ReloadCancelStartOffset * D;
            HandoffRot = ReloadCancelStartRot * D;
        }
    }
    else if (bEquipping && !bChargeActive && !bSlamActive && !bThrowing && !bBashing && !bGuardPresentation && !bBracedActive)
    {
        const float EquipLen = GuardClipLength(OffhandShieldAssets::ClipEquip, OffhandShieldAssets::EquipSeconds);
        const float ProjectedU = FMath::Clamp((Elapsed + Delta * LightningHaste::ActionSpeed(Pawn)) / FMath::Max(0.01f, EquipLen), 0.f, 1.f);
        if (!(ShouldYieldForMainHandAttack() && ProjectedU >= 0.55f))
        {
            OffhandShieldAssets::SampleEquipAccent(ProjectedU, HandoffOffset, HandoffRot);
        }
    }

    FVector BashRecoil = FVector::ZeroVector;
    FRotator BashRecoilRot = FRotator::ZeroRotator;
    if (bChargeActive)
    {
        BashRecoil = ShieldCharge::BodyLungeOffset(ChargeAge)
            + ShieldCharge::RecoilOffset(ChargeImpactAge, ChargeImpactStrength, bChargeArrestImpact, ChargeHitStopDuration, ChargeBlockRecoilAge);
        BashRecoilRot = ShieldCharge::RecoilRotation(ChargeImpactAge, ChargeImpactStrength, bChargeArrestImpact, ChargeHitStopDuration, ChargeBlockRecoilAge);
    }
    else if (bSlamActive)
    {
        BashRecoil = ShieldSlam::BodyLungeOffset(SlamAge) + ShieldSlam::RecoilOffset(SlamImpactAge, SlamImpactStrength, SlamHitStopDuration);
        BashRecoilRot = ShieldSlam::RecoilRotation(SlamImpactAge, SlamImpactStrength, SlamHitStopDuration);
    }
    else if (ThrowPhase == EShieldThrowPhase::Throwing)
    {
        BashRecoil = ShieldThrow::ThrowBodyLungeOffset(ThrowAge);
    }
    else if (ThrowPhase == EShieldThrowPhase::Catching)
    {
        BashRecoil = ShieldThrow::CatchBodyLungeOffset(ThrowCatchAge);
    }
    else if (const auto* QuickRecoil = Pawn->FindComponentByClass<UFPSQuickCombatComponent>();
        QuickRecoil && QuickRecoil->GetStyle() == EQuickCombatStyle::ShieldBash && QuickRecoil->IsOccupyingLeftHand())
    {
        BashRecoil = OffhandShieldAssets::BashBodyLungeOffset(QuickRecoil->GetActionAge()) + QuickRecoil->GetShieldBashRecoilOffset();
        BashRecoilRot = QuickRecoil->GetShieldBashRecoilRotation();
    }
    else if (bPistolIdleRelax && PistolIdleRelaxAlpha > 0.1f)
    {
        // In-place sympathetic gunshot recoil tremor during Pistol Hipfire Idle (never yields away).
        BashRecoilRot = OffhandShieldPistolBrace::ComputeIdleShotRecoilRotation(Pawn->GetLastShotAgeSeconds()) * PistolIdleRelaxAlpha;
    }
    // Pistol-shield braced ADS uses native V2 perpendicular A_Shield_PistolBrace / Hit + anatomical 2-Bone IK
    // in ApplyPistolLeftArm (zero rigid component translation -> left shoulder stays anchored to torso!).
    const FQuat BaseArmsRot = FRotator(0.f, 90.f, 0.f).Quaternion();
    const FQuat CamRecoilQ = BashRecoilRot.Quaternion();
    const FQuat HandoffQ = HandoffRot.Quaternion();
    const FVector RecoilPivot = bPistolIdleRelax ? FVector(34.f, -24.f, -34.f) : FVector(38.f, -4.f, -20.f);
    const FVector PivotComp = BashRecoilRot.IsNearlyZero() ? FVector::ZeroVector : (RecoilPivot - CamRecoilQ.RotateVector(RecoilPivot));
    const FVector HandoffPivotComp = HandoffRot.IsNearlyZero()
        ? FVector::ZeroVector
        : (OffhandShieldAssets::ReloadSlingPivotCam - HandoffQ.RotateVector(OffhandShieldAssets::ReloadSlingPivotCam));
    Arms->SetRelativeLocationAndRotation(
        SmoothedOffset + HandoffOffset + HandoffPivotComp + BashRecoil + PivotComp,
        (HandoffQ * CamRecoilQ * BaseArmsRot).GetNormalized());

    Arms->AdvanceEntry(FMath::Max(0.f, Delta) * LightningHaste::ActionSpeed(Pawn));

    if (bChargeActive && Animations.Contains(OffhandShieldAssets::ClipCharge))
    {
        bEquipping = false;
        bAttackYielding = false;
        bGuardPresentation = false;
        if (CurrentClip != OffhandShieldAssets::ClipCharge)
            SetClip(OffhandShieldAssets::ClipCharge, false, 0.020f);
        const float ChargeLen = GuardClipLength(OffhandShieldAssets::ClipCharge, ShieldCharge::LengthSeconds);
        Elapsed = FMath::Clamp(ChargeAge, 0.f, ChargeLen);
        SamplePose(Elapsed);
        UpdateVisibility();
        return;
    }

    if (bSlamActive && Animations.Contains(OffhandShieldAssets::ClipSlam))
    {
        bEquipping = false;
        bAttackYielding = false;
        bGuardPresentation = false;
        if (CurrentClip != OffhandShieldAssets::ClipSlam)
            SetClip(OffhandShieldAssets::ClipSlam, false, 0.025f);
        const float SlamLen = GuardClipLength(OffhandShieldAssets::ClipSlam, ShieldSlam::LengthSeconds);
        Elapsed = FMath::Clamp(SlamAge, 0.f, SlamLen);
        SamplePose(Elapsed);
        UpdateVisibility();
        return;
    }

    if (ThrowPhase == EShieldThrowPhase::Catching && Animations.Contains(OffhandShieldAssets::ClipThrowCatch))
    {
        bEquipping = false;
        bAttackYielding = false;
        bGuardPresentation = false;
        if (CurrentClip != OffhandShieldAssets::ClipThrowCatch)
            SetClip(OffhandShieldAssets::ClipThrowCatch, false, 0.025f);
        const float CatchLen = GuardClipLength(OffhandShieldAssets::ClipThrowCatch, ShieldThrow::CatchLengthSeconds);
        Elapsed = FMath::Clamp(ThrowCatchAge, 0.f, CatchLen);
        SamplePose(Elapsed);
        UpdateVisibility();
        return;
    }

    if ((ThrowPhase == EShieldThrowPhase::Throwing || ThrowPhase == EShieldThrowPhase::InFlight)
        && Animations.Contains(OffhandShieldAssets::ClipThrow))
    {
        bEquipping = false;
        bAttackYielding = false;
        bGuardPresentation = false;
        if (CurrentClip != OffhandShieldAssets::ClipThrow)
            SetClip(OffhandShieldAssets::ClipThrow, false, 0.030f);
        const float ThrowLen = GuardClipLength(OffhandShieldAssets::ClipThrow, ShieldThrow::ThrowLengthSeconds);
        Elapsed = ThrowPhase == EShieldThrowPhase::InFlight ? ThrowLen : FMath::Clamp(ThrowAge, 0.f, ThrowLen);
        SamplePose(Elapsed);
        UpdateVisibility();
        return;
    }

    if (const auto* Quick = Pawn->FindComponentByClass<UFPSQuickCombatComponent>();
        Quick && Quick->GetStyle() == EQuickCombatStyle::ShieldBash && Quick->IsOccupyingLeftHand() && Animations.Contains(OffhandShieldAssets::ClipBash))
    {
        bEquipping = false;
        bAttackYielding = false;
        bGuardPresentation = false;
        if (CurrentClip != OffhandShieldAssets::ClipBash)
            SetClip(OffhandShieldAssets::ClipBash, false, 0.015f);
        const float BashLen = GuardClipLength(OffhandShieldAssets::ClipBash, OffhandShieldAssets::BashLengthSeconds);
        Elapsed = FMath::Clamp(Quick->GetActionAge(), 0.f, BashLen);
        SamplePose(Elapsed);
        UpdateVisibility();
        return;
    }

    if (auto* Guard = UMeleeGuardComponent::Find(Pawn); Guard && Guard->IsShieldGuard())
    {
        if (Guard->TickShieldGuardBreak(Delta) || Guard->TickShieldGuard(Delta))
        {
            bGuardPresentation = true;
            UpdateVisibility();
            return;
        }
    }

    bGuardPresentation = false;
    AdvanceEquipOrLocomotion(Delta);
    UpdateVisibility();
}

// --------------------------------------------------------------------------- Guard Host Interface
FName UOffhandShieldComponent::GuardClipForHost(bool bPistolShield, bool bHit) const
{
    if (bPistolShield)
    {
        const FName Preferred = bHit ? OffhandShieldAssets::ClipPistolBraceHit : OffhandShieldAssets::ClipPistolBrace;
        if (Animations.Contains(Preferred))
            return Preferred;
    }
    return bHit ? OffhandShieldAssets::ClipGuardHit : OffhandShieldAssets::ClipGuard;
}

bool UOffhandShieldComponent::CanPresentGuard() const
{
    return CanOperateLeftHand();
}

bool UOffhandShieldComponent::CanUseGuardPresentation() const
{
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!CanOperateLeftHand() || !Pawn || IsShieldThrowActive()) return false;
    if (Pawn->IsOffhandReloadActive() || Pawn->IsDoorPushActive()) return false;
    if (const auto* Potion = Pawn->FindComponentByClass<UFPSPotionUseComponent>(); Potion && Potion->IsActive()) return false;
    const auto* PC = Cast<APlayerController>(Pawn->GetController());
    if (AFPSGAMEPlayerController::BlocksOngoingActions(PC)) return false;
    return true;
}

bool UOffhandShieldComponent::CanQueueGuard() const
{
    return CanUseGuardPresentation() && Animations.Contains(OffhandShieldAssets::ClipGuard);
}

bool UOffhandShieldComponent::CanStartGuard() const
{
    return CanQueueGuard() && !bEquipping && !bSlamActive && !bChargeActive && !IsShieldThrowActive();
}

void UOffhandShieldComponent::PrepareGuard()
{
    bAttackYielding = false;
}

const UAnimSequence* UOffhandShieldComponent::GuardAnimation(FName Clip) const
{
    return Animations.FindRef(Clip).Get();
}

float UOffhandShieldComponent::GuardClipLength(FName Clip, float Fallback) const
{
    const UAnimSequence* Anim = Animations.FindRef(Clip).Get();
    return Anim ? FMath::Max(0.01f, Anim->GetPlayLength()) : Fallback;
}

void UOffhandShieldComponent::CaptureGuardBlend(float Seconds)
{
    if (Arms && Seconds > 0.f) Arms->CaptureEntry(Seconds);
}

void UOffhandShieldComponent::EnterGuardPresentation(FName Clip, float Age, bool bBreak)
{
    if (!Arms || !Animations.Contains(Clip)) return;
    const bool bIsRaiseClip = (Clip == OffhandShieldAssets::ClipGuard || Clip == OffhandShieldAssets::ClipPistolBrace);
    const bool bFreshGuardRaise = !bBreak && bIsRaiseClip && Age < 0.05f && CurrentClip != Clip;
    bEquipping = false;
    bAttackYielding = false;
    bGuardPresentation = true;
    const float Blend = bBreak ? 0.04f : (CurrentClip == Clip ? 0.f : 0.08f);
    SetClip(Clip, false, Blend);
    Elapsed = FMath::Clamp(Age, 0.f, GuardClipLength(Clip, Age));
    SamplePose(Elapsed);
    if (bFreshGuardRaise)
    {
        if (UWorld* World = GetWorld())
        {
            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
            {
                ShieldAudio->PlayCue(GetOwner(), EShieldAudioCue::GuardBrace,
                    GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector, true, 0.88f, 1.0f);
            }
        }
    }
}

void UOffhandShieldComponent::SampleGuardPresentation(FName Clip, float Age)
{
    if (!Arms) return;
    if (CurrentClip != Clip)
    {
        EnterGuardPresentation(Clip, Age, Clip == OffhandShieldAssets::ClipGuardBreak);
        return;
    }
    Elapsed = FMath::Clamp(Age, 0.f, GuardClipLength(CurrentClip, Age));
    SamplePose(Elapsed);
}

void UOffhandShieldComponent::ExitGuardPresentation(float BlendSeconds)
{
    bGuardPresentation = false;
    if (!bEquipped || !Arms || !Animations.Contains(OffhandShieldAssets::ClipIdle)) return;
    SetClip(OffhandShieldAssets::ClipIdle, true, BlendSeconds >= 0.f ? BlendSeconds : OffhandShieldAssets::EntryBlendSeconds);
}

// --------------------------------------------------------------------------- Forward Shield Bash (Quick Combat)
bool UOffhandShieldComponent::IsQuickCombatActive() const
{
    const auto* Quick = GetOwner() ? GetOwner()->FindComponentByClass<UFPSQuickCombatComponent>() : nullptr;
    return Quick && Quick->GetStyle() == EQuickCombatStyle::ShieldBash && Quick->IsOccupyingLeftHand();
}

bool UOffhandShieldComponent::BeginQuickCombat()
{
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !CanOperateLeftHand() || !Animations.Contains(OffhandShieldAssets::ClipBash)) return false;
    if (IsShieldThrowActive())
    {
        if (UColdSteelStatusModel* ActiveModel = Model.Get() ? Model.Get() : (Pawn->GetGameInstance() ? Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr))
            ActiveModel->PostNotice(TEXT("盾牌未归手"), TEXT("飞盾归手前暂不可盾击"));
        return false;
    }
    if (!Pawn->CanStartQuickCombatPriority()) return false;
    auto* Quick = Pawn->FindComponentByClass<UFPSQuickCombatComponent>();
    if (!Quick) return false;
    Pawn->InterruptActionsForPriority(false);
    bEquipping = false;
    bAttackYielding = false;
    bGuardPresentation = false;
    Quick->ConfigureForShieldBash();
    if (!Quick->BeginAction()) return false;
    SetClip(OffhandShieldAssets::ClipBash, false, 0.015f);
    return true;
}

float UOffhandShieldComponent::EvaluateLiveGuardClearanceWeight() const
{
    if (!bEquipped) return 0.f;
    const auto* Guard = UMeleeGuardComponent::Find(GetOwner());
    // In PistolShield braced ADS, the main-hand pistol must stay centered on its calibrated ADS sightline.
    if (!Guard || !Guard->IsShieldGuard() || Guard->IsPistolShieldGuard()) return 0.f;
    if (Guard->IsGuardBreakActive()) return 0.f;
    if (Guard->IsGuardReacting()) return 1.f;
    if (Guard->IsGuarding() || Guard->IsReturningGuard())
    {
        const float Raise = FMath::Max(0.01f, Guard->GuardRaiseSeconds());
        return OffhandQuickTransition::Quintic(Guard->PoseTime() / Raise);
    }
    return 0.f;
}

void UOffhandShieldComponent::AdvanceActionBeforeCamera(float Delta)
{
    AdvanceShieldCharge(Delta);
    AdvanceShieldChargePendingEarthshatter(Delta);
    AdvanceShieldSlam(Delta);
    AdvanceShieldSlamAftershock(Delta);
    AdvanceShieldThrow(Delta);
    if (const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()))
    {
        const auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
        const auto* Potion = Pawn->FindComponentByClass<UFPSPotionUseComponent>();
        const bool bPistolBaseReady = bEquipped && Pawn->IsLocallyControlled() && Pawn->HasInventoryWeapon()
            && Pawn->IsPistolWeapon() && !Pawn->HasOffhandPistol() && !Pawn->IsSwitchingWeapon()
            && !Pawn->IsTraversing() && !Pawn->IsDoorPushActive()
            && !(Body && Body->IsThirdPersonViewEnabled())
            && !(Potion && Potion->IsActive())
            && !Pawn->IsSprinting()
            && !bChargeActive && !bSlamActive && !IsQuickCombatActive();
        const float BaseRate = 1.f / FMath::Max(0.05f, OffhandShieldPistolBrace::RightBlendSeconds);
        float TargetRightWeight = 0.f;
        float TrackRate = BaseRate;
        if (bPistolBaseReady)
        {
            if (Pawn->IsOffhandReloadActive())
            {
                const EOffhandReloadPhase Phase = Pawn->GetOffhandReloadPhase();
                const float P = Pawn->GetOffhandReloadProgress();
                const float PRate = Pawn->GetOffhandReloadProgressRate();
                if (Phase == EOffhandReloadPhase::Lower)
                {
                    // Glide main-hand pistol smoothly from single-hand pocket to centered reload lane in lockstep with shield whip-back.
                    TargetRightWeight = 1.f - OffhandShieldAssets::Smooth01(P);
                    TrackRate = FMath::Max(BaseRate, 2.0f * PRate);
                }
                else if (Phase == EOffhandReloadPhase::Raise)
                {
                    if (Pawn->IsOffhandReturningFromReload())
                    {
                        const float Lift = FMath::Clamp(
                            (P - FOffhandReloadHandoff::BodyReturnTransferFraction) / (1.f - FOffhandReloadHandoff::BodyReturnTransferFraction),
                            0.f, 1.f);
                        // Seat right pistol back into single-hand pocket as the buckler finishes sweeping up (zero two-stage delay).
                        TargetRightWeight = OffhandShieldAssets::Smooth01(FMath::Clamp((Lift - 0.22f) / 0.78f, 0.f, 1.f));
                        TrackRate = FMath::Max(BaseRate, 3.2f * PRate);
                    }
                    else if (Pawn->GetWeaponState() == EAKMWeaponState::Idle)
                    {
                        TargetRightWeight = OffhandShieldAssets::Smooth01(P);
                        TrackRate = FMath::Max(BaseRate, 2.0f * PRate);
                    }
                }
            }
            else if (Pawn->GetWeaponState() == EAKMWeaponState::Idle)
            {
                TargetRightWeight = 1.f;
            }
        }
        PistolRightWeight = FMath::FInterpConstantTo(PistolRightWeight, TargetRightWeight, FMath::Max(0.f, Delta), TrackRate);
    }
    else
    {
        PistolRightWeight = 0.f;
    }
    auto* Quick = GetOwner() ? GetOwner()->FindComponentByClass<UFPSQuickCombatComponent>() : nullptr;
    if (Quick && Quick->GetStyle() == EQuickCombatStyle::ShieldBash)
    {
        Quick->AdvanceAction(Delta);
    }

    // Track Shield Guard main-hand clearance every frame (zero lag on raise/lower; smooth ease-out on GuardBreak/cancel).
    const float SafeSpeedDelta = FMath::Max(0.f, Delta) * LightningHaste::ActionSpeed(GetOwner());
    const float TargetGuardWeight = EvaluateLiveGuardClearanceWeight();
    if (const auto* Guard = UMeleeGuardComponent::Find(GetOwner());
        Guard && Guard->IsShieldGuard() && !Guard->IsGuardBreakActive()
        && (Guard->IsGuarding() || Guard->IsReturningGuard() || Guard->IsGuardReacting()))
    {
        GuardClearanceWeight = TargetGuardWeight;
    }
    else
    {
        GuardClearanceWeight = FMath::Lerp(GuardClearanceWeight, TargetGuardWeight, 1.f - FMath::Exp(-16.f * SafeSpeedDelta));
        if (GuardClearanceWeight < 1e-3f && TargetGuardWeight <= 0.f)
            GuardClearanceWeight = 0.f;
    }

    const bool bChargeNow = bEquipped && bChargeActive;
    const bool bSlamNow = !bChargeNow && bEquipped && bSlamActive;
    const bool bBashNow = !bChargeNow && !bSlamNow && bEquipped && Quick
        && Quick->GetStyle() == EQuickCombatStyle::ShieldBash
        && Quick->IsOccupyingLeftHand();
    const bool bActiveNow = bChargeNow || bSlamNow || bBashNow;
    if (bActiveNow)
    {
        if (!bWasBashClearanceActive && BashReturnAge < 0.f)
        {
            BashReturnOffset = FVector::ZeroVector;
            BashReturnAngles = FVector::ZeroVector;
        }
        LastClearanceKind = bChargeNow ? 3 : (bSlamNow ? 2 : 1);
        BashClearanceProgress = bChargeNow
            ? FMath::Clamp(ChargeAge / ShieldCharge::LengthSeconds, 0.f, 1.f)
            : (bSlamNow
                ? FMath::Clamp(SlamAge / ShieldSlam::LengthSeconds, 0.f, 1.f)
                : FMath::Clamp(Quick->GetActionAge() / FMath::Max(0.01f, Quick->GetSourceLength()), 0.f, 1.f));
        bWasBashClearanceActive = true;
        if (BashReturnAge >= 0.f && BashClearanceProgress >= 0.12f)
        {
            BashReturnAge = -1.f;
            BashReturnOffset = FVector::ZeroVector;
            BashReturnAngles = FVector::ZeroVector;
        }
        return;
    }

    if (bWasBashClearanceActive)
    {
        bWasBashClearanceActive = false;
        if (bEquipped && BashClearanceProgress < 0.98f)
        {
            const auto Snap = LastClearanceKind == 3
                ? OffhandQuickClearance::SampleShieldCharge(BashClearanceProgress)
                : (LastClearanceKind == 2
                    ? OffhandQuickClearance::SampleShieldSlam(BashClearanceProgress)
                    : OffhandQuickClearance::SampleShieldBash(BashClearanceProgress));
            if (!Snap.Offset.IsNearlyZero(1e-2f) || !Snap.Angles.IsNearlyZero(1e-2f))
            {
                BashReturnOffset = Snap.Offset;
                BashReturnAngles = Snap.Angles;
                BashReturnAge = 0.f;
            }
            else
            {
                BashReturnAge = -1.f;
            }
        }
        else
        {
            BashReturnAge = -1.f;
        }
        BashClearanceProgress = 0.f;
        LastClearanceKind = 0;
        return;
    }

    if (BashReturnAge >= 0.f)
    {
        BashReturnAge += FMath::Max(0.f, Delta) * LightningHaste::ActionSpeed(GetOwner());
        if (BashReturnAge >= OffhandQuickTransition::PistolReturnBlend)
        {
            BashReturnAge = -1.f;
            BashReturnOffset = FVector::ZeroVector;
            BashReturnAngles = FVector::ZeroVector;
        }
    }
}

bool UOffhandShieldComponent::HasMainHandBashClearance() const
{
    if (!bEquipped) return false;
    float EffectiveGuardW = GuardClearanceWeight;
    if (const auto* Guard = UMeleeGuardComponent::Find(GetOwner());
        Guard && Guard->IsShieldGuard() && !Guard->IsGuardBreakActive()
        && (Guard->IsGuarding() || Guard->IsReturningGuard() || Guard->IsGuardReacting()))
    {
        EffectiveGuardW = EvaluateLiveGuardClearanceWeight();
    }
    return bChargeActive || bSlamActive || IsQuickCombatActive() || bWasBashClearanceActive || BashReturnAge >= 0.f || EffectiveGuardW > 1e-3f;
}

bool UOffhandShieldComponent::SampleBaseBashClearance(FVector& OutOffset, FVector& OutAngles) const
{
    OutOffset = FVector::ZeroVector;
    OutAngles = FVector::ZeroVector;
    if (!bEquipped) return false;

    bool bHasAction = false;
    if (bChargeActive)
    {
        const float Progress = FMath::Clamp(ChargeAge / ShieldCharge::LengthSeconds, 0.f, 1.f);
        const auto Pose = OffhandQuickClearance::SampleShieldCharge(Progress);
        if (BashReturnAge >= 0.f)
        {
            const float PrevFade = 1.f - OffhandQuickTransition::Quintic(BashReturnAge / OffhandQuickTransition::PistolReturnBlend);
            const float InAlpha = OffhandQuickTransition::Quintic(Progress / 0.12f);
            OutOffset = FMath::Lerp(BashReturnOffset * PrevFade, Pose.Offset, InAlpha);
            OutAngles = FMath::Lerp(BashReturnAngles * PrevFade, Pose.Angles, InAlpha);
        }
        else
        {
            OutOffset = Pose.Offset;
            OutAngles = Pose.Angles;
        }
        bHasAction = !OutOffset.IsNearlyZero(1e-3f) || !OutAngles.IsNearlyZero(1e-3f);
    }
    else if (bSlamActive)
    {
        const float Progress = FMath::Clamp(SlamAge / ShieldSlam::LengthSeconds, 0.f, 1.f);
        const auto Pose = OffhandQuickClearance::SampleShieldSlam(Progress);
        if (BashReturnAge >= 0.f)
        {
            const float PrevFade = 1.f - OffhandQuickTransition::Quintic(BashReturnAge / OffhandQuickTransition::PistolReturnBlend);
            const float InAlpha = OffhandQuickTransition::Quintic(Progress / 0.12f);
            OutOffset = FMath::Lerp(BashReturnOffset * PrevFade, Pose.Offset, InAlpha);
            OutAngles = FMath::Lerp(BashReturnAngles * PrevFade, Pose.Angles, InAlpha);
        }
        else
        {
            OutOffset = Pose.Offset;
            OutAngles = Pose.Angles;
        }
        bHasAction = !OutOffset.IsNearlyZero(1e-3f) || !OutAngles.IsNearlyZero(1e-3f);
    }
    else if (const auto* Quick = GetOwner() ? GetOwner()->FindComponentByClass<UFPSQuickCombatComponent>() : nullptr;
        Quick && Quick->GetStyle() == EQuickCombatStyle::ShieldBash && Quick->IsOccupyingLeftHand())
    {
        const float Progress = FMath::Clamp(Quick->GetActionAge() / FMath::Max(0.01f, Quick->GetSourceLength()), 0.f, 1.f);
        const auto Pose = OffhandQuickClearance::SampleShieldBash(Progress);
        if (BashReturnAge >= 0.f)
        {
            const float PrevFade = 1.f - OffhandQuickTransition::Quintic(BashReturnAge / OffhandQuickTransition::PistolReturnBlend);
            const float InAlpha = OffhandQuickTransition::Quintic(Progress / 0.12f);
            OutOffset = FMath::Lerp(BashReturnOffset * PrevFade, Pose.Offset, InAlpha);
            OutAngles = FMath::Lerp(BashReturnAngles * PrevFade, Pose.Angles, InAlpha);
        }
        else
        {
            OutOffset = Pose.Offset;
            OutAngles = Pose.Angles;
        }
        bHasAction = !OutOffset.IsNearlyZero(1e-3f) || !OutAngles.IsNearlyZero(1e-3f);
    }
    else if (bWasBashClearanceActive)
    {
        // Cancelled mid-frame before next AdvanceActionBeforeCamera: preserve exact last displaced pose (no 1-frame snap).
        const auto Pose = LastClearanceKind == 3
            ? OffhandQuickClearance::SampleShieldCharge(BashClearanceProgress)
            : (LastClearanceKind == 2
                ? OffhandQuickClearance::SampleShieldSlam(BashClearanceProgress)
                : OffhandQuickClearance::SampleShieldBash(BashClearanceProgress));
        OutOffset = Pose.Offset;
        OutAngles = Pose.Angles;
        bHasAction = !OutOffset.IsNearlyZero(1e-3f) || !OutAngles.IsNearlyZero(1e-3f);
    }
    else if (BashReturnAge >= 0.f)
    {
        const float Fade = 1.f - OffhandQuickTransition::Quintic(BashReturnAge / OffhandQuickTransition::PistolReturnBlend);
        if (Fade > UE_SMALL_NUMBER)
        {
            OutOffset = BashReturnOffset * Fade;
            OutAngles = BashReturnAngles * Fade;
            bHasAction = !OutOffset.IsNearlyZero(1e-3f) || !OutAngles.IsNearlyZero(1e-3f);
        }
    }

    // Merge Shield Guard main-hand clearance cleanly via sign-consistent envelope (zero pop across Guard <-> Bash/Slam/Charge).
    float EffectiveGuardW = GuardClearanceWeight;
    if (const auto* Guard = UMeleeGuardComponent::Find(GetOwner());
        Guard && Guard->IsShieldGuard() && !Guard->IsGuardBreakActive()
        && (Guard->IsGuarding() || Guard->IsReturningGuard() || Guard->IsGuardReacting()))
    {
        EffectiveGuardW = EvaluateLiveGuardClearanceWeight();
    }
    if (EffectiveGuardW > 1e-3f)
    {
        const auto GuardPose = OffhandQuickClearance::SampleShieldGuard(EffectiveGuardW);
        if (bHasAction)
        {
            OutOffset.X = FMath::Min(OutOffset.X, GuardPose.Offset.X);
            OutOffset.Y = FMath::Max(OutOffset.Y, GuardPose.Offset.Y);
            OutOffset.Z = FMath::Min(OutOffset.Z, GuardPose.Offset.Z);
            OutAngles.X = FMath::Min(OutAngles.X, GuardPose.Angles.X);
            OutAngles.Y = FMath::Max(OutAngles.Y, GuardPose.Angles.Y);
            OutAngles.Z = FMath::Max(OutAngles.Z, GuardPose.Angles.Z);
        }
        else
        {
            OutOffset = GuardPose.Offset;
            OutAngles = GuardPose.Angles;
        }
        bHasAction = true;
    }

    return bHasAction && (!OutOffset.IsNearlyZero(1e-3f) || !OutAngles.IsNearlyZero(1e-3f));
}

bool UOffhandShieldComponent::EvaluateKukriBashClearance(FTransform& OutTransform) const
{
    OutTransform = FTransform::Identity;
    FVector Offset, Angles;
    if (!SampleBaseBashClearance(Offset, Angles)) return false;
    const auto Pose = OffhandQuickClearance::ShieldBashKukri({ Offset, Angles });
    OutTransform = OffhandQuickClearance::PivotTransform(Pose, OffhandQuickClearance::ShieldBashKukriPivot);
    return true;
}

bool UOffhandShieldComponent::GetStaffBashClearance(FVector& OutOffset, FQuat& OutRotation) const
{
    OutOffset = FVector::ZeroVector;
    OutRotation = FQuat::Identity;
    FVector Offset, Angles;
    if (!SampleBaseBashClearance(Offset, Angles)) return false;
    const auto Pose = OffhandQuickClearance::ShieldBashStaff({ Offset, Angles });
    OutOffset = Pose.Offset;
    OutRotation = FRotator(Pose.Angles.X, Pose.Angles.Y, Pose.Angles.Z).Quaternion();
    return true;
}

bool UOffhandShieldComponent::EvaluatePistolBashClearance(float WeaponADSFactor, FVector& InOutLocation, FQuat& InOutRotation) const
{
    FVector Offset, Angles;
    if (!SampleBaseBashClearance(Offset, Angles)) return false;
    auto Pose = OffhandQuickClearance::ShieldBashPistol({ Offset, Angles });
    // If transitioning directly out of centered ADS (Y=0), add gentle extra lateral clearance as ADS unwinds.
    const float AdsExtra = 1.f + 0.25f * FMath::Clamp(WeaponADSFactor, 0.f, 1.f);
    Pose.Offset.Y *= AdsExtra;
    const FTransform Delta = OffhandQuickClearance::PivotTransform(Pose, OffhandQuickClearance::ShieldBashPistolPivot);
    InOutLocation = Delta.GetRotation().RotateVector(InOutLocation) + Delta.GetLocation();
    InOutRotation = (Delta.GetRotation() * InOutRotation).GetNormalized();
    return true;
}

void UOffhandShieldComponent::GetShieldHandoffCameraMotion(FVector& OutLoc, FRotator& OutRot) const
{
    OutLoc = FVector::ZeroVector;
    OutRot = FRotator::ZeroRotator;
    if (!bEquipped) return;
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !Pawn->IsLocallyControlled()) return;
    if (const auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>(); Body && Body->IsThirdPersonViewEnabled())
        return;

    if (Pawn->IsOffhandReloadActive())
    {
        OffhandShieldAssets::SampleReloadHandoffCamera(
            Pawn->GetOffhandReloadPhase(),
            Pawn->GetOffhandReloadProgress(),
            Pawn->IsOffhandReturningFromReload(),
            Pawn->GetOffhandReloadReturnWeight(),
            OutLoc,
            OutRot);
        return;
    }

    if (bEquipping && OwnsLeftHand() && !bChargeActive && !bSlamActive && !IsShieldThrowActive() && !IsQuickCombatActive() && !bGuardPresentation)
    {
        const float EquipLen = GuardClipLength(OffhandShieldAssets::ClipEquip, OffhandShieldAssets::EquipSeconds);
        const float U = FMath::Clamp(Elapsed / FMath::Max(0.01f, EquipLen), 0.f, 1.f);
        OffhandShieldAssets::SampleEquipCamera(U, OutLoc, OutRot);
    }
}

bool UOffhandShieldComponent::EvaluatePistolReloadAccent(FVector& OutOffset, FRotator& OutRot) const
{
    OutOffset = FVector::ZeroVector;
    OutRot = FRotator::ZeroRotator;
    if (!bEquipped) return false;
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !Pawn->IsLocallyControlled() || !Pawn->IsOffhandReloadActive()) return false;
    if (Pawn->HasOffhandPistol() || !Pawn->IsPistolWeapon()) return false;

    const float HipScale = 1.f - FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f);
    if (HipScale <= UE_SMALL_NUMBER) return false;

    OffhandShieldAssets::SamplePistolReloadAccent(
        Pawn->GetOffhandReloadPhase(),
        Pawn->GetOffhandReloadProgress(),
        Pawn->IsOffhandReturningFromReload(),
        Pawn->GetOffhandReloadReturnWeight(),
        OutOffset,
        OutRot);
    OutOffset *= HipScale;
    OutRot *= HipScale;
    return !OutOffset.IsNearlyZero(1e-4f) || !OutRot.IsNearlyZero(1e-4f);
}

bool UOffhandShieldComponent::GetSpellbookBashClearance(FVector& OutOffset, FQuat& OutRotation, FVector& OutPivot) const
{
    OutOffset = FVector::ZeroVector;
    OutRotation = FQuat::Identity;
    OutPivot = OffhandQuickClearance::ShieldBashSpellbookPivot;
    FVector Offset, Angles;
    if (!SampleBaseBashClearance(Offset, Angles)) return false;
    const auto Pose = OffhandQuickClearance::ShieldBashSpellbook({ Offset, Angles });
    OutOffset = Pose.Offset;
    OutRotation = FRotator(Pose.Angles.X, Pose.Angles.Y, Pose.Angles.Z).Quaternion();
    return true;
}

bool UOffhandShieldComponent::GetUnarmedBashClearance(FVector& OutOffset, FQuat& OutRotation, FVector& OutPivot) const
{
    OutOffset = FVector::ZeroVector;
    OutRotation = FQuat::Identity;
    OutPivot = OffhandQuickClearance::ShieldBashUnarmedPivot;
    FVector Offset, Angles;
    if (!SampleBaseBashClearance(Offset, Angles)) return false;
    const auto Pose = OffhandQuickClearance::ShieldBashUnarmed({ Offset, Angles });
    OutOffset = Pose.Offset;
    OutRotation = FRotator(Pose.Angles.X, Pose.Angles.Y, Pose.Angles.Z).Quaternion();
    return true;
}

bool UOffhandShieldComponent::GetQuickCombatStrikeProbe(FVector& Origin)
{
    if (!IsQuickCombatActive() || !CanOperateLeftHand()) return false;
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (OwnsLeftHand() && Arms && ShieldMesh && Animations.Contains(OffhandShieldAssets::ClipBash))
    {
        if (CurrentClip != OffhandShieldAssets::ClipBash)
            SetClip(OffhandShieldAssets::ClipBash, false, 0.f);
        const float ContactAge = FMath::Clamp(OffhandShieldAssets::BashContactSeconds, 0.f,
            GuardClipLength(OffhandShieldAssets::ClipBash, OffhandShieldAssets::BashLengthSeconds));
        SamplePose(ContactAge);
        Origin = ShieldMesh->DoesSocketExist(TEXT("BossFront"))
            ? ShieldMesh->GetSocketLocation(TEXT("BossFront"))
            : ShieldMesh->GetComponentLocation();
        return true;
    }
    // Third-person (F6) fallback: probe cleanly from the front-center buckler bash arc in melee aim frame.
    if (Pawn)
    {
        const FTransform Aim = Pawn->GetMeleeAimTransform();
        Origin = Aim.GetLocation() + Aim.GetUnitAxis(EAxis::X) * 52.f - FVector(0.f, 0.f, 8.f);
        return true;
    }
    return false;
}

// --------------------------------------------------------------------------- 1P Pistol + Shield V2 Kinematics (Relaxed Idle + Perpendicular ADS)
float UOffhandShieldComponent::PistolFramingWeight() const
{
    return bEquipped ? OffhandQuickTransition::Quintic(FMath::Clamp(PistolRightWeight, 0.f, 1.f)) : 0.f;
}

void UOffhandShieldComponent::UpdatePistolBraceKinematics(float Delta, const AFPSGAMECharacter* Pawn, bool bPistolIdleRelax, bool bBracedActive, bool bGuardReactingNow)
{
    LeftBraceIK = OffhandShieldPistolBrace::FLeftBraceInput();
    if (!Pawn || !Camera.IsValid())
    {
        PistolBraceAlpha = 0.f;
        PistolIdleRelaxAlpha = 0.f;
        PistolBraceSettleAge = -1.f;
        return;
    }

    const auto* BraceGuard = UMeleeGuardComponent::Find(Pawn);
    float TargetBraceAlpha = 0.f;
    if (bBracedActive)
    {
        const float GuardFrac = (BraceGuard && BraceGuard->IsPistolShieldGuard())
            ? FMath::Clamp(BraceGuard->PoseTime() / FMath::Max(0.01f, BraceGuard->GuardRaiseSeconds()), 0.f, 1.f)
            : 0.f;
        TargetBraceAlpha = FMath::Max(FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f), GuardFrac);
    }

    const float RaiseSpeedMul = CachedGuardRaiseSpeedMul;
    const float BraceTrackRate = Pawn->IsOffhandReloadActive()
        ? 36.f
        : (bBracedActive ? 22.f * RaiseSpeedMul : 22.f);
    PistolBraceAlpha = FMath::Lerp(PistolBraceAlpha, TargetBraceAlpha, 1.f - FMath::Exp(-BraceTrackRate * FMath::Max(0.f, Delta)));
    if (PistolBraceAlpha < 1e-3f && TargetBraceAlpha <= 0.f) PistolBraceAlpha = 0.f;

    const float TargetIdleRelax = bPistolIdleRelax ? 1.f : 0.f;
    PistolIdleRelaxAlpha = FMath::Lerp(PistolIdleRelaxAlpha, TargetIdleRelax, 1.f - FMath::Exp(-14.f * FMath::Max(0.f, Delta)));
    if (PistolIdleRelaxAlpha < 1e-3f && TargetIdleRelax <= 0.f) PistolIdleRelaxAlpha = 0.f;

    if (bBracedActive && PistolBraceAlpha > 0.72f && PistolBraceSettleAge < 0.f)
        PistolBraceSettleAge = 0.f;
    else if (!bBracedActive && PistolBraceAlpha < 0.15f)
        PistolBraceSettleAge = -1.f;

    float BraceSettlePulse = 0.f;
    if (PistolBraceSettleAge >= 0.f && PistolBraceSettleAge < 0.24f)
    {
        PistolBraceSettleAge += FMath::Max(0.f, Delta);
        BraceSettlePulse = FMath::Sin(PI * FMath::Clamp(PistolBraceSettleAge / 0.11f, 0.f, 1.f))
            * FMath::Exp(-11.f * PistolBraceSettleAge);
    }

    const float BraceW = OffhandQuickTransition::Quintic(PistolBraceAlpha);
    const float IKWeight = FMath::SmoothStep(0.32f, 1.0f, BraceW);

    // When not braced in ADS, relax the left shield slightly wider/lower via 2-Bone IK (0.00 cm strap drift,
    // anchored shoulder) and couple in-place gunshot recoil tremor directly onto the wrist (zero AttackYield!).
    if (IKWeight <= UE_SMALL_NUMBER)
    {
        const float RelaxW = OffhandQuickTransition::Quintic(PistolIdleRelaxAlpha) * (1.f - BraceW);
        if (RelaxW > UE_SMALL_NUMBER)
        {
            const FVector ShotRecoil = OffhandShieldPistolBrace::ComputeIdleShotRecoilOffset(Pawn->GetLastShotAgeSeconds());
            LeftBraceIK.bActive = true;
            LeftBraceIK.bIdleRelaxMode = true;
            LeftBraceIK.Weight = RelaxW;
            LeftBraceIK.IdleWristDeltaCam = OffhandShieldPistolBrace::IdleLeftRelaxOffsetCM + ShotRecoil;
        }
        return;
    }

    const auto* Gun = Pawn->AKMViewmodel.Get();
    if (!Gun || !Gun->GetSkeletalMeshAsset() || !Gun->IsVisible())
        return;

    const FTransform CamWorld = UPlayerKnockdownComponent::ViewmodelFrame(GetOwner(), Camera.Get(), Gun)->GetComponentTransform();
    const bool bHasWpn = Gun->DoesSocketExist(TEXT("WPN_root"));
    const bool bHasHandR = Gun->DoesSocketExist(TEXT("hand_r"));
    const bool bHasLowerR = Gun->DoesSocketExist(TEXT("lowerarm_r"));
    if (!bHasWpn || !bHasHandR) return;

    // Strip any FBX 0.01 bone scale so measured centimetre anchors transform cleanly into world/camera space.
    const FTransform WpnWorldRaw = Gun->GetSocketTransform(TEXT("WPN_root"), RTS_World);
    const FTransform WpnRigid(WpnWorldRaw.GetRotation(), WpnWorldRaw.GetLocation(), FVector::OneVector);
    const auto Anchors = OffhandShieldPistolBrace::AnchorsForDefinition(Pawn->ActiveInventoryWeaponDefinition);

    FVector SupportCam = CamWorld.InverseTransformPosition(WpnRigid.TransformPosition(Anchors.SupportInWpnRoot));
    const FVector TriggerFrontCam = CamWorld.InverseTransformPosition(WpnRigid.TransformPosition(Anchors.TriggerFrontInWpnRoot));
    FVector MuzzleBotCam = CamWorld.InverseTransformPosition(WpnRigid.TransformPosition(Anchors.MuzzleBotInWpnRoot));
    const FVector RightHandCam = CamWorld.InverseTransformPosition(Gun->GetSocketLocation(TEXT("hand_r")));
    const FVector RightLowerCam = bHasLowerR
        ? CamWorld.InverseTransformPosition(Gun->GetSocketLocation(TEXT("lowerarm_r")))
        : (RightHandCam + FVector(-22.f, 10.f, -8.f));
    const FVector WpnCam = CamWorld.InverseTransformPosition(WpnWorldRaw.GetLocation());

    // Automatically accommodate any under-barrel tactical attachment (flashlight, laser, foregrip)
    // by lowering SupportCam.Z to the lowest visible child static-mesh corner inside the forward dust-cover band.
    for (USceneComponent* Child : Gun->GetAttachChildren())
    {
        const auto* Part = Cast<UStaticMeshComponent>(Child);
        if (!Part || !Part->IsVisible() || !Part->GetStaticMesh()) continue;
        const FBoxSphereBounds WorldBounds = Part->Bounds;
        const FVector CenterCam = CamWorld.InverseTransformPosition(WorldBounds.Origin);
        // Ignore top-mounted optics/rails (above WPN_root) and rear magazines/drums (behind X=36 cm).
        if (CenterCam.Z >= WpnCam.Z + 1.0f || CenterCam.X < 36.f || FMath::Abs(CenterCam.Y) > 6.f) continue;
        const FBox LocalBox = Part->GetStaticMesh()->GetBoundingBox();
        const FTransform PartWorld = Part->GetComponentTransform();
        const FVector Corners[8] = {
            FVector(LocalBox.Min.X, LocalBox.Min.Y, LocalBox.Min.Z), FVector(LocalBox.Max.X, LocalBox.Min.Y, LocalBox.Min.Z),
            FVector(LocalBox.Min.X, LocalBox.Max.Y, LocalBox.Min.Z), FVector(LocalBox.Max.X, LocalBox.Max.Y, LocalBox.Min.Z),
            FVector(LocalBox.Min.X, LocalBox.Min.Y, LocalBox.Max.Z), FVector(LocalBox.Max.X, LocalBox.Min.Y, LocalBox.Max.Z),
            FVector(LocalBox.Min.X, LocalBox.Max.Y, LocalBox.Max.Z), FVector(LocalBox.Max.X, LocalBox.Max.Y, LocalBox.Max.Z),
        };
        for (const FVector& C : Corners)
        {
            const FVector P = CamWorld.InverseTransformPosition(PartWorld.TransformPosition(C));
            if (P.X >= 36.f && P.X <= 56.f && FMath::Abs(P.Y) <= 5.f)
            {
                SupportCam.Z = FMath::Min(SupportCam.Z, P.Z);
                MuzzleBotCam.Z = FMath::Min(MuzzleBotCam.Z, P.Z);
            }
        }
    }

    // Keep perpendicular buckler top rim cleanly below sightline even during high-recoil revolver muzzle flip.
    SupportCam.Z = FMath::Min(SupportCam.Z, -5.6);
    MuzzleBotCam.Z = FMath::Min(MuzzleBotCam.Z, -3.5);

    // Shot-coupled tactile fulcrum absorption (subtle downward/rearward cushion dip on firing, zero clipping).
    FVector ShotOffset = FVector(0.f, 0.f, -0.45f * BraceSettlePulse);
    if (BraceW > 0.25f)
    {
        const float ShotAge = Pawn->GetLastShotAgeSeconds();
        if (ShotAge >= 0.f && ShotAge < 0.18f)
        {
            const float Onset = 1.f - FMath::Exp(-ShotAge / 0.012f);
            const float Decay = FMath::Exp(-20.f * ShotAge) * (1.f - FMath::SmoothStep(0.11f, 0.18f, ShotAge));
            const float Kick = Onset * Decay * BraceW;
            ShotOffset += FVector(-0.55f * Kick, -0.15f * Kick, -0.90f * Kick);
        }
    }

    LeftBraceIK.bActive = true;
    LeftBraceIK.bIdleRelaxMode = false;
    LeftBraceIK.bGuardHitReacting = bGuardReactingNow;
    LeftBraceIK.bNotchedRim = bCachedNotchedRim;
    LeftBraceIK.Weight = IKWeight;
    LeftBraceIK.SupportCam = SupportCam;
    LeftBraceIK.TriggerFrontCam = TriggerFrontCam;
    LeftBraceIK.MuzzleBotCam = MuzzleBotCam;
    LeftBraceIK.RightHandCam = RightHandCam;
    LeftBraceIK.RightForearmMidCam = 0.5f * (RightHandCam + RightLowerCam);
    LeftBraceIK.ShotFulcrumOffsetCam = ShotOffset;
    LeftBraceIK.MinHandXCM = Anchors.MinHandXCM;
}

void UOffhandShieldComponent::ApplyPistolLeftArm(USkeletalMeshComponent& ShieldArms, const TArray<int32>& LeftChain, TArray<FTransform>& Pose)
{
    if (!LeftBraceIK.bActive || LeftBraceIK.Weight <= UE_SMALL_NUMBER || !Camera.IsValid() || !ShieldArms.GetSkeletalMeshAsset())
        return;
    const FTransform FrameWorld = UPlayerKnockdownComponent::ViewmodelFrame(GetOwner(), Camera.Get(), &ShieldArms)->GetComponentTransform();
    const FTransform ToCamera = ShieldArms.GetComponentTransform().GetRelativeTransform(FrameWorld);
    const FTransform ToMesh = FrameWorld.GetRelativeTransform(ShieldArms.GetComponentTransform());
    OffhandShieldPistolBrace::SolveLeftArmBraceIK(
        ShieldArms.GetSkeletalMeshAsset()->GetRefSkeleton(),
        LeftChain,
        ToCamera,
        ToMesh,
        LeftBraceIK,
        Pose);
}

void UOffhandShieldComponent::CachePistolRightGun(USkeletalMeshComponent& Gun)
{
    PistolRightGunMesh = Gun.GetSkeletalMeshAsset();
    PistolRightClavicle = PistolRightUpper = PistolRightLower = PistolRightHand = PistolRightTwist01 = PistolRightTwist02 = INDEX_NONE;
    PistolRightBones.Reset();
    PistolRightReference.Reset();
    PistolRightSource.Reset();
    PistolRightTarget.Reset();
    if (!PistolRightGunMesh.IsValid()) return;

    const FReferenceSkeleton& Ref = PistolRightGunMesh->GetRefSkeleton();
    PistolRightClavicle = Ref.FindBoneIndex(TEXT("clavicle_r"));
    PistolRightUpper = Ref.FindBoneIndex(TEXT("upperarm_r"));
    PistolRightLower = Ref.FindBoneIndex(TEXT("lowerarm_r"));
    PistolRightHand = Ref.FindBoneIndex(TEXT("hand_r"));
    PistolRightTwist01 = Ref.FindBoneIndex(TEXT("lowerarm_twist_01_r"));
    PistolRightTwist02 = Ref.FindBoneIndex(TEXT("lowerarm_twist_02_r"));
    PistolRightReference = Ref.GetRefBonePose();
    for (int32 I = 0; I < Ref.GetNum(); ++I)
    {
        if (const int32 P = Ref.GetParentIndex(I); P >= 0)
            PistolRightReference[I] *= PistolRightReference[P];
        if (PistolRightClavicle >= 0 && (I == PistolRightClavicle || Ref.BoneIsChildOf(I, PistolRightClavicle)))
            PistolRightBones.Add(I);
    }
    PistolRightSource = PistolRightReference;
    PistolRightTarget = PistolRightReference;
}

void UOffhandShieldComponent::ApplyPistolRightArm(USkeletalMeshComponent& Gun, TArray<FTransform>& Pose)
{
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!bEquipped || PistolRightWeight <= UE_SMALL_NUMBER || !Pawn || Pawn->AKMViewmodel.Get() != &Gun
        || !Pawn->FirstPersonCamera || !Gun.GetSkeletalMeshAsset())
        return;

    if (PistolRightGunMesh.Get() != Gun.GetSkeletalMeshAsset())
        CachePistolRightGun(Gun);
    if (PistolRightClavicle < 0 || PistolRightUpper < 0 || PistolRightLower < 0 || PistolRightHand < 0
        || Pose.Num() != PistolRightReference.Num())
        return;

    const float Weight = OffhandQuickTransition::Quintic(FMath::Clamp(PistolRightWeight, 0.f, 1.f));
    const float AimW = OffhandQuickTransition::Quintic(FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f));
    const FTransform FrameWorld = UPlayerKnockdownComponent::ViewmodelFrame(GetOwner(), Pawn->FirstPersonCamera, &Gun)->GetComponentTransform();
    const FTransform ToCamera = Gun.GetComponentTransform().GetRelativeTransform(FrameWorld);
    const FTransform ToMesh = FrameWorld.GetRelativeTransform(Gun.GetComponentTransform());
    for (int32 I = 0; I < Pose.Num(); ++I)
        PistolRightSource[I] = Pose[I] * ToCamera;

    const FReferenceSkeleton& Ref = Gun.GetSkeletalMeshAsset()->GetRefSkeleton();
    OffhandShieldPistolBrace::SolveRightArmPistolIK(
        Ref, PistolRightBones, PistolRightSource, AimW, Weight, PistolRightTarget);

    for (const int32 I : PistolRightBones)
    {
        // Keep hand_r, fingers, and WPN_root 100% untouched (zero sightline drift, exact authored grip).
        if (I == PistolRightHand || Ref.BoneIsChildOf(I, PistolRightHand)) continue;
        Pose[I] = PistolRightTarget[I] * ToMesh;
        Pose[I].NormalizeRotation();
    }
}
