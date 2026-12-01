#include "OffhandShieldComponent.h"
#include "OffhandShieldAssets.h"
#include "ShieldAudioSubsystem.h"
#include "../MeleeGuardComponent.h"
#include "../RuneSwordGuardTuning.h"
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
#include "../../Building/FPSForgeWorkComponent.h"
#include "../../Building/VoxelBuildComponent.h"
#include "../../WorldGeneration/VillageOilCarry.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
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
    if (Model.IsValid() && EquipmentChanged.IsValid())
        Model->OnChanged.Remove(EquipmentChanged);
    if (AssetLoad)
    {
        AssetLoad->CancelHandle();
        AssetLoad.Reset();
    }
    if (ShieldMesh) ShieldMesh->DestroyComponent();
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
    const FString NextId = Shield ? Shield->InstanceId : FString();
    FString NextMesh = Shield ? ColdSteelInventory::Text(*Shield, TEXT("world_mesh")) : FString();
    if (bActive && NextMesh.IsEmpty())
        NextMesh = OffhandShieldAssets::BucklerMesh;

    if (bActive == bEquipped && ShieldInstance == NextId && ShieldMeshPath == NextMesh)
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

    bEquipped = bActive;
    ShieldInstance = NextId;
    ShieldMeshPath = NextMesh;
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
    bWasBashClearanceActive = false;
    BashClearanceProgress = 0.f;
    BashReturnAge = -1.f;
    BashReturnOffset = FVector::ZeroVector;
    BashReturnAngles = FVector::ZeroVector;
    GuardClearanceWeight = 0.f;
    if (Arms) Arms->ClearEntry();

    if (!Arms || !ShieldMesh) return;

    if (!bEquipped)
    {
        Arms->ComponentTags.Remove(TEXT("PreloadModularOutfit"));
        UpdateVisibility();
        return;
    }

    Arms->ComponentTags.AddUnique(TEXT("PreloadModularOutfit"));
    TArray<FSoftObjectPath> CorePaths = {
        FSoftObjectPath(OffhandShieldAssets::ArmsMesh),
        FSoftObjectPath(ShieldMeshPath),
        FSoftObjectPath(OffhandShieldAssets::EquipClip),
        FSoftObjectPath(OffhandShieldAssets::IdleClip),
        FSoftObjectPath(OffhandShieldAssets::AttackYieldClip),
        FSoftObjectPath(OffhandShieldAssets::GuardClip),
        FSoftObjectPath(OffhandShieldAssets::GuardHitClip),
        FSoftObjectPath(OffhandShieldAssets::GuardBreakClip),
        FSoftObjectPath(OffhandShieldAssets::BashClip),
        FSoftObjectPath(OffhandShieldAssets::SlamClip),
        FSoftObjectPath(OffhandShieldAssets::ChargeClip),
    };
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
    ShieldMesh->SetStaticMesh(Mesh);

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

    bAssetsReady = Animations.Contains(OffhandShieldAssets::ClipIdle);
    if (bAssetsReady)
    {
        if (Animations.Contains(OffhandShieldAssets::ClipEquip))
        {
            bEquipping = true;
            SetClip(OffhandShieldAssets::ClipEquip, false, 0.f);
            if (UWorld* World = GetWorld())
            {
                if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                {
                    ShieldAudio->PlayCue(GetOwner(), EShieldAudioCue::GuardBrace,
                        GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector, true, 0.72f, 0.98f);
                }
            }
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
        OutPose = 3;
        OutProgress = FMath::Clamp(Guard->PoseTime() / FMath::Max(0.01f, Guard->GuardRaiseSeconds()), 0.f, 1.f);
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
    const bool bShowShield = bShow && (!Potion || !Potion->IsOffhandWeaponHidden()) && (!Pawn || !Pawn->IsDoorPushActive());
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

    if (Pawn->HasInventoryWeapon() && Pawn->IsPistolWeapon())
    {
        if (Pawn->IsAiming() || Pawn->IsWeaponFireHeld() || Pawn->GetLastShotAgeSeconds() < 0.22f)
            return true;
    }

    return false;
}

void UOffhandShieldComponent::AdvanceEquipOrLocomotion(float Delta)
{
    const float Speed = LightningHaste::ActionSpeed(GetOwner());
    const bool bWantYield = ShouldYieldForMainHandAttack() && Animations.Contains(OffhandShieldAssets::ClipAttackYield);

    if (bEquipping)
    {
        Elapsed += Delta * Speed;
        const float Len = GuardClipLength(OffhandShieldAssets::ClipEquip, OffhandShieldAssets::EquipSeconds);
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
        SamplePose(Elapsed);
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
    if (!Pawn || !Pawn->IsLocallyControlled()) return;
    if (!bEquipmentResolved) RefreshEquipment(Model.Get());
    if (!bEquipped) return;

    UpdateVisibility();
    const bool bOperating = CanOperateLeftHand();
    if (!bOperating)
    {
        bWasPresenting = false;
        bGuardPresentation = false;
        return;
    }

    if (!bWasPresenting)
    {
        bWasPresenting = true;
        // Re-entering after a non-reload hide triggers a smooth draw raise into Idle.
        if (!Pawn->IsOffhandReloadActive() && Animations.Contains(OffhandShieldAssets::ClipEquip) && !IsGuardActive())
        {
            bEquipping = true;
            bAttackYielding = false;
            Arms->ClearEntry();
            SetClip(OffhandShieldAssets::ClipEquip, false, 0.f);
        }
    }

    // Apply offhand reload / consumable lower stow offset + subtle locomotion carry sway in Idle.
    const auto* Potion = Pawn->FindComponentByClass<UFPSPotionUseComponent>();
    const float Stow = FMath::Max(
        Pawn->GetOffhandReloadLowerWeight(),
        (Potion && Potion->IsStowingOffhand()) ? Potion->OffhandLowerWeight() : 0.f);

    const bool bBashing = IsQuickCombatActive();
    const bool bSlamming = bSlamActive;
    const bool bCharging = bChargeActive;
    const bool bAllowSway = !bBashing && !bSlamming && !bCharging && !bGuardPresentation && !bEquipping && !bAttackYielding && Stow <= UE_SMALL_NUMBER;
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
    const FVector TargetOffset = ShieldStowLowerOffset * Stow + SwayOffset;
    SmoothedOffset = FMath::Lerp(SmoothedOffset, TargetOffset, 1.f - FMath::Exp(-18.f * FMath::Max(0.f, Delta)));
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
    else if (const auto* QuickRecoil = Pawn->FindComponentByClass<UFPSQuickCombatComponent>();
        QuickRecoil && QuickRecoil->GetStyle() == EQuickCombatStyle::ShieldBash && QuickRecoil->IsOccupyingLeftHand())
    {
        BashRecoil = OffhandShieldAssets::BashBodyLungeOffset(QuickRecoil->GetActionAge()) + QuickRecoil->GetShieldBashRecoilOffset();
        BashRecoilRot = QuickRecoil->GetShieldBashRecoilRotation();
    }
    const FQuat BaseArmsRot = FRotator(0.f, 90.f, 0.f).Quaternion();
    const FQuat CamRecoilQ = BashRecoilRot.Quaternion();
    const FVector RecoilPivot(38.f, -4.f, -20.f);
    const FVector PivotComp = BashRecoilRot.IsNearlyZero() ? FVector::ZeroVector : (RecoilPivot - CamRecoilQ.RotateVector(RecoilPivot));
    Arms->SetRelativeLocationAndRotation(SmoothedOffset + BashRecoil + PivotComp, (CamRecoilQ * BaseArmsRot).GetNormalized());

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
bool UOffhandShieldComponent::CanPresentGuard() const
{
    return CanOperateLeftHand();
}

bool UOffhandShieldComponent::CanUseGuardPresentation() const
{
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!CanOperateLeftHand() || !Pawn) return false;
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
    return CanQueueGuard() && !bEquipping && !bSlamActive && !bChargeActive;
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
    const bool bFreshGuardRaise = !bBreak && Clip == OffhandShieldAssets::ClipGuard
        && Age < 0.05f && CurrentClip != OffhandShieldAssets::ClipGuard;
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
    if (!Guard || !Guard->IsShieldGuard()) return 0.f;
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
    AdvanceShieldSlam(Delta);
    AdvanceShieldSlamAftershock(Delta);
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
