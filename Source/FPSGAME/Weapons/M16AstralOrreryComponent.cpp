#include "M16AstralOrreryComponent.h"
#include "M16AstralOrrery.h"
#include "M16AstralCoreSwapPresentation.h"
#include "GunsmithSystem.h"
#include "HK416SilentHunterPulseComponent.h"
#include "WeaponShotNoise.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Props/FPSPracticeTarget.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/ColdSteelSpellFeedback.h"
#include "../Skills/HolyLightTargets.h"
#include "../Skills/LightningDamage.h"
#include "../Skills/MagicOcclusion.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"

namespace
{
    const FName SocketWpnRoot(TEXT("WPN_root"));
    const FName SocketHandL(TEXT("hand_l"));
    const FName TagTransientFX(TEXT("WeaponTransientFX"));

    const FName SlotStarCore(TEXT("M_M16Astral_StarCore"));
    const FName SlotWaveguide(TEXT("M_M16Astral_Waveguide"));
    const FName SlotBarrel(TEXT("MI_M16Astral_Barrel"));
    const FName SlotChassis(TEXT("MI_M16Astral_Chassis"));

    const FName ParamOverdrive(TEXT("Overdrive"));
    const FName ParamChargeAlpha(TEXT("ChargeAlpha"));
    const FName ParamChargeFlicker(TEXT("ChargeFlicker"));
    const FName ParamCoreSpent(TEXT("CoreSpent"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName ParamBarrelChargeGlow(TEXT("BarrelChargeGlow"));
    const FName ParamBurstAlpha(TEXT("BurstAlpha"));
    const FName ParamFlicker(TEXT("Flicker"));
    const FName ParamVentAlpha(TEXT("VentAlpha"));
    const FName ParamBeamAge(TEXT("BeamAge"));
    const FName ParamBeamLengthM(TEXT("BeamLengthM"));
    const FName ParamBlastAge(TEXT("BlastAge"));
    const FName ParamIntensity(TEXT("Intensity"));

    FQuat MakeTiltSpinQuat(float TiltXDeg, float TiltYDeg, float SpinZDeg)
    {
        const FQuat QX(FVector::ForwardVector, FMath::DegreesToRadians(TiltXDeg));
        const FQuat QY(FVector::RightVector,   FMath::DegreesToRadians(TiltYDeg));
        const FQuat QZ(FVector::UpVector,      FMath::DegreesToRadians(SpinZDeg));
        return (QX * QY * QZ).GetNormalized();
    }

    float EaseOutCubic(float X)
    {
        const float T = 1.f - FMath::Clamp(X, 0.f, 1.f);
        return 1.f - T * T * T;
    }

    FTransform ResolveWorldMuzzleTransform(const USkeletalMeshComponent* WorldMesh)
    {
        if (!IsValid(WorldMesh))
            return FTransform::Identity;
        for (const TCHAR* Socket : {TEXT("Muzzle"), TEXT("muzzle"), TEXT("SOCKET_Muzzle"), TEXT("WPN_Muzzle")})
        {
            if (WorldMesh->DoesSocketExist(Socket))
            {
                FTransform Xf = WorldMesh->GetSocketTransform(Socket);
                Xf.AddToTranslation(Xf.GetRotation().GetAxisX() * M16AstralOrrery::MuzzleForwardOffsetCM);
                return Xf;
            }
        }
        if (WorldMesh->DoesSocketExist(SocketWpnRoot))
        {
            const FTransform RootXf = WorldMesh->GetSocketTransform(SocketWpnRoot);
            // WPN_root has 100x scale (+Y forward, +Z up) -> flush square muzzle sits at Y=0.785m, Z=0.093m
            const FVector WorldLoc = RootXf.TransformPosition(FVector(0.f, 0.785f, 0.093f));
            const FVector Fwd = RootXf.GetUnitAxis(EAxis::Y).GetSafeNormal();
            const FVector Up = RootXf.GetUnitAxis(EAxis::Z).GetSafeNormal();
            return FTransform(FRotationMatrix::MakeFromXZ(Fwd, Up).ToQuat(), WorldLoc, FVector::OneVector);
        }
        return WorldMesh->GetComponentTransform();
    }

    UStaticMeshComponent* SpawnAssemblySubMesh(
        AActor* Owner,
        USceneComponent* Parent,
        const USkeletalMeshComponent* Host,
        UStaticMesh* MeshAsset,
        bool bFirstPerson,
        float CullDistCM,
        bool bTagAsDynamicRing = true)
    {
        if (!Owner || !Parent || !Host || !MeshAsset)
            return nullptr;

        auto* Comp = NewObject<UStaticMeshComponent>(Owner);
        if (!Comp)
            return nullptr;

        Comp->SetStaticMesh(MeshAsset);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCastShadow(false);
        Comp->bCastDynamicShadow = false;
        Comp->bCastStaticShadow = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->SetVisibleInRayTracing(false);
        Comp->SetReceivesDecals(false);
        // CRITICAL: Parent is plain USceneComponent CoreAssemblyRoot (zero BoxExtent).
        // bUseAttachParentBound=true inherited (0,0,0) bounds and caused UE 5.8 frustum/screen-size culling of all 3 rings!
        Comp->bUseAttachParentBound = false;
        Comp->SetBoundsScale(14.0f);
        Comp->SetOnlyOwnerSee(bFirstPerson ? Host->bOnlyOwnerSee : false);
        Comp->SetOwnerNoSee(bFirstPerson ? false : Host->bOwnerNoSee);
        Comp->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        if (!bFirstPerson && CullDistCM > 0.f)
            Comp->LDMaxDrawDistance = CullDistCM;

        if (bFirstPerson && bTagAsDynamicRing)
            Comp->ComponentTags.AddUnique(M16AstralOrrery::DynamicRingTag);

        Comp->SetupAttachment(Parent);
        Comp->SetRelativeLocation(FVector::ZeroVector);
        Comp->SetRelativeRotation(FRotator::ZeroRotator);
        Comp->SetRelativeScale3D(FVector::OneVector);
        Comp->RegisterComponent();
        return Comp;
    }

    UStaticMeshComponent* SpawnTransientBlastLayer(
        AActor* Owner,
        USceneComponent* Parent,
        UStaticMesh* MeshAsset,
        const TCHAR* MatPath,
        TObjectPtr<UMaterialInstanceDynamic>& OutMID,
        float CullDistCM)
    {
        if (!Owner || !Parent || !MeshAsset)
            return nullptr;

        auto* Comp = NewObject<UStaticMeshComponent>(Owner);
        if (!Comp)
            return nullptr;

        Comp->ComponentTags.AddUnique(TagTransientFX);
        Comp->SetStaticMesh(MeshAsset);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCastShadow(false);
        Comp->bCastDynamicShadow = false;
        Comp->bCastStaticShadow = false;
        Comp->bReceivesDecals = false;
        Comp->bVisibleInRayTracing = false;
        Comp->bAffectDynamicIndirectLighting = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->SetCullDistance(CullDistCM);
        Comp->SetUsingAbsoluteLocation(true);
        Comp->SetUsingAbsoluteRotation(true);
        Comp->SetUsingAbsoluteScale(true);
        Comp->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::None);
        Comp->SetVisibility(false);
        Comp->SetupAttachment(Parent);
        Comp->RegisterComponent();

        UMaterialInterface* Mat = MatPath ? LoadObject<UMaterialInterface>(nullptr, MatPath) : nullptr;
        if (!Mat)
            Mat = Comp->GetMaterial(0);
        if (Mat)
        {
            OutMID = Comp->CreateDynamicMaterialInstance(0, Mat);
        }
        return Comp;
    }

    int32 FindMaterialSlotIndex(const USkeletalMeshComponent* Host, const FName& SlotName)
    {
        if (!Host || !Host->GetSkeletalMeshAsset())
            return INDEX_NONE;
        const TArray<FSkeletalMaterial>& Mats = Host->GetSkeletalMeshAsset()->GetMaterials();
        for (int32 i = 0; i < Mats.Num(); ++i)
        {
            if (Mats[i].MaterialSlotName == SlotName)
                return i;
        }
        return INDEX_NONE;
    }

    UMaterialInstanceDynamic* FindSlotMID(USkeletalMeshComponent* Host, const FName& SlotName)
    {
        const int32 Idx = FindMaterialSlotIndex(Host, SlotName);
        if (Idx == INDEX_NONE)
            return nullptr;
        if (auto* Existing = Cast<UMaterialInstanceDynamic>(Host->GetMaterial(Idx)))
            return Existing;
        return Host->CreateDynamicMaterialInstance(Idx, Host->GetMaterial(Idx));
    }

    void SetSectionVisibilityAllLODs(USkeletalMeshComponent* Host, int32 MaterialIdx, bool bShow)
    {
        if (!IsValid(Host) || MaterialIdx == INDEX_NONE)
            return;
        const int32 NumLODs = FMath::Max(1, Host->GetNumLODs());
        for (int32 Lod = 0; Lod < NumLODs; ++Lod)
        {
            Host->ShowMaterialSection(MaterialIdx, 0, bShow, Lod);
        }
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// FM16AstralRingRig
// ─────────────────────────────────────────────────────────────────────────────
bool FM16AstralRingRig::IsValidFor(const USkeletalMeshComponent* Mesh) const
{
    return HostMesh.Get() == Mesh
        && IsValid(CoreAssemblyRoot)
        && IsValid(Ring1InnerGold)
        && IsValid(Ring2MidPlatinum)
        && IsValid(Ring3OuterHalo)
        && IsValid(TrailInner)
        && IsValid(TrailMid);
}

void FM16AstralRingRig::RestoreStaticCoreVisibility()
{
    if (bStaticCoreHidden)
    {
        if (USkeletalMeshComponent* Host = HostMesh.Get(); IsValid(Host) && StaticCoreSlotIndex != INDEX_NONE)
        {
            SetSectionVisibilityAllLODs(Host, StaticCoreSlotIndex, true);
        }
        bStaticCoreHidden = false;
    }
    if (IsValid(OrbCore) && OrbCore->IsVisible())
    {
        OrbCore->SetVisibility(false, false);
    }
}

void FM16AstralRingRig::DestroyAll()
{
    RestoreStaticCoreVisibility();

    auto KillMesh = [](TObjectPtr<UStaticMeshComponent>& Comp)
    {
        if (IsValid(Comp))
            Comp->DestroyComponent();
        Comp = nullptr;
    };
    KillMesh(OrbCore);
    KillMesh(Ring1InnerGold);
    KillMesh(Ring2MidPlatinum);
    KillMesh(Ring3OuterHalo);
    KillMesh(TrailInner);
    KillMesh(TrailMid);
    KillMesh(CoreVentPlume);
    if (IsValid(CoreAssemblyRoot))
        CoreAssemblyRoot->DestroyComponent();
    CoreAssemblyRoot = nullptr;

    OrbCoreMID = nullptr;
    TrailInnerMID = nullptr;
    TrailMidMID = nullptr;
    CoreVentPlumeMID = nullptr;
    StarCoreMID = nullptr;
    WaveguideMID = nullptr;
    BarrelMID = nullptr;
    ChassisMID = nullptr;
    HostMesh.Reset();
    bCoreDetachedToHand = false;
    bStaticCoreHidden = false;
    StaticCoreSlotIndex = INDEX_NONE;
    LastOverdrive = -1.f;
    LastCharge = -1.f;
    LastFlicker = -1.f;
    LastSpent = -1.f;
    LastAdsDim = -1.f;
}

// ─────────────────────────────────────────────────────────────────────────────
// FM16AstralPlasmaBlastSlot
// ─────────────────────────────────────────────────────────────────────────────
void FM16AstralPlasmaBlastSlot::HideAll()
{
    bActive = false;
    bHasBlast = false;
    auto Hide = [](auto& Comp)
    {
        if (IsValid(Comp) && Comp->IsVisible())
            Comp->SetVisibility(false, false);
    };
    Hide(BeamMesh);
    Hide(CoreMesh);
    Hide(DomeMesh);
    Hide(RingMesh);
    Hide(ArcsMesh);
    Hide(ScorchMesh);
    if (IsValid(ExplosionNiagara))
    {
        ExplosionNiagara->DeactivateImmediate();
        if (ExplosionNiagara->IsVisible())
            ExplosionNiagara->SetVisibility(false, false);
    }
    if (IsValid(FlashLight))
    {
        FlashLight->SetIntensity(0.f);
        if (FlashLight->IsVisible())
            FlashLight->SetVisibility(false, false);
    }
}

void FM16AstralPlasmaBlastSlot::DestroyAll()
{
    auto Kill = [](auto& Comp)
    {
        if (IsValid(Comp))
            Comp->DestroyComponent();
        Comp = nullptr;
    };
    Kill(BeamMesh);
    Kill(CoreMesh);
    Kill(DomeMesh);
    Kill(RingMesh);
    Kill(ArcsMesh);
    Kill(ScorchMesh);
    Kill(ExplosionNiagara);
    Kill(FlashLight);
    Kill(Root);
    BeamMID = nullptr;
    CoreMID = nullptr;
    DomeMID = nullptr;
    RingMID = nullptr;
    ArcsMID = nullptr;
    ScorchMID = nullptr;
    bActive = false;
    bHasBlast = false;
}

// ─────────────────────────────────────────────────────────────────────────────
// UM16AstralOrreryComponent Lifecycle & Replication
// ─────────────────────────────────────────────────────────────────────────────
UM16AstralOrreryComponent::UM16AstralOrreryComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    // Run AFTER AFPSGAMECharacter::Tick & AKMViewmodel animation pose evaluation so CoreAssemblyRoot
    // stays 0-frame locked to WPN_root / hand_l with zero 1-frame detach/attach stutter!
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
    SetIsReplicatedByDefault(true);
}

void UM16AstralOrreryComponent::BeginPlay()
{
    Super::BeginPlay();
    if (ShouldRunPresentation())
    {
        if (AActor* Owner = GetOwner())
            AddTickPrerequisiteActor(Owner);
    }
}

void UM16AstralOrreryComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UM16AstralOrreryComponent, bChargingPlasma);
}

bool UM16AstralOrreryComponent::ShouldRunPresentation() const
{
    const UWorld* World = GetWorld();
    return World && World->GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer() && FApp::CanEverRender();
}

const UColdSteelStatusModel* UM16AstralOrreryComponent::ResolveModel() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return Profile.Get();
    if (Char->HasAuthority())
    {
        if (const UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(Char))
            return Auth;
        if (const UColdSteelStatusModel* Shadow = Char->GetNetShadowProfile())
            return Shadow;
    }
    if (Profile.IsValid())
        return Profile.Get();
    if (Char->IsLocallyControlled() && Char->GetGameInstance())
        return Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    return nullptr;
}

bool UM16AstralOrreryComponent::IsEquippedOnAuthority() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    const UColdSteelStatusModel* AuthModel = ResolveModel();
    if (!AuthModel || AuthModel->ActiveProductionTool())
        return false;
    const FColdSteelItem* Item = AuthModel->ActiveFirearm();
    const UGunsmithSystem* Gunsmith = Char->GetGameInstance()
        ? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    return Item && M16AstralOrrery::InstalledOnItem(*Item, Gunsmith);
}

void UM16AstralOrreryComponent::WakePresentationTick()
{
    if (!ShouldRunPresentation())
    {
        SetComponentTickEnabled(false);
        return;
    }
    SetComponentTickEnabled(true);
}

void UM16AstralOrreryComponent::OnRep_ChargingPlasma()
{
    if (!ShouldRunPresentation())
        return;

    const UWorld* World = GetWorld();
    const double Now = World ? World->GetTimeSeconds() : 0.0;
    if (bChargingPlasma)
    {
        if (RemoteChargeStartClientTime < 0.0)
            RemoteChargeStartClientTime = Now;
        if (const auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && !Char->IsLocallyControlled() && WorldWeaponRigs.IsEmpty())
            NotifyWorldWeaponChanged();
        WakePresentationTick();
    }
    else
    {
        RemoteChargeStartClientTime = -1.0;
        if (const auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && !Char->IsLocallyControlled())
            StopChargeStageAudio(0.06f);
    }
}

void UM16AstralOrreryComponent::Configure(const UColdSteelStatusModel* InProfile, bool bWeaponSwitched)
{
    Profile = InProfile;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const UGameInstance* GI = Char ? Char->GetGameInstance() : nullptr;
    const UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    const FColdSteelItem* Item = InProfile && !InProfile->ActiveProductionTool() ? InProfile->ActiveFirearm() : nullptr;
    const bool bHasBody = Item && M16AstralOrrery::InstalledOnItem(*Item, Gunsmith);
    const bool bLostBody = !bHasBody && bBodyEquipped;

    if (bWeaponSwitched || !bHasBody || bLostBody)
    {
        CancelAllActions();
    }
    bBodyEquipped = bHasBody;

    if (!ShouldRunPresentation())
    {
        SetComponentTickEnabled(false);
        return;
    }

    NotifyWorldWeaponChanged();
}

void UM16AstralOrreryComponent::HandleOwnerDeath()
{
    CancelAllActions();
    if (ShouldRunPresentation())
    {
        HideTransientVFX();
    }
}

int64 UM16AstralOrreryComponent::CountCarriedAstralCores(const UColdSteelStatusModel* Model)
{
    if (!Model)
        return 0;
    int64 Total = 0;
    for (const FColdSteelItem& Item : Model->Items())
    {
        if (Item.Definition == M16AstralOrrery::CoreAmmoId
            && (Item.Place == 0 || Item.Place == ColdSteelInventory::ColdSteelCompartment::Place)
            && Item.Count > 0)
        {
            Total += Item.Count;
        }
    }
    return Total;
}

bool UM16AstralOrreryComponent::HasCoreAvailableForDischarge(const AFPSGAMECharacter* Shooter, const UColdSteelStatusModel* Model) const
{
    (void)Shooter;
    // 星陨核心属于高阶传说特殊核心弹药（不继承基础 5.56mm 靶场无限备弹）：全场景严格校验随身背包 >= 1 枚。
    return CountCarriedAstralCores(Model) > 0;
}

void UM16AstralOrreryComponent::NotifyMissingAstralCoreLocal(AFPSGAMECharacter* Char, double Now)
{
    if (!Char || !Char->IsLocallyControlled() || !ShouldRunPresentation())
        return;
    if ((Now - LastMissingCoreNoticeTime) < 1.5)
        return;
    LastMissingCoreNoticeTime = Now;

    // 缺乏星陨核心仅保留轻脆锁扣空击音与弹药 HUD 计数显示，不在顶部/交互提示栏弹窗。
    if (auto* LatchSfx = LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreEjectSoundPath))
    {
        EnsureVFXAndAudioLoaded();
        UGameplayStatics::PlaySound2D(Char, LatchSfx, 0.34f, 1.45f, 0.0f, PlasmaConcurrency, Char);
    }
}

bool UM16AstralOrreryComponent::ConsumeCarriedAstralCoreAuthority(AFPSGAMECharacter* Shooter, UColdSteelStatusModel* AuthorityModel)
{
    if (!Shooter || !Shooter->HasAuthority() || !AuthorityModel)
        return false;

    AuthorityModel->SyncRuntime();
    FColdSteelProfile Next = AuthorityModel->Snapshot();
    bool bDeducted = false;
    for (int32 TargetPlace : { 0, ColdSteelInventory::ColdSteelCompartment::Place })
    {
        for (int32 Idx = Next.Items.Num() - 1; Idx >= 0; --Idx)
        {
            FColdSteelItem& Item = Next.Items[Idx];
            if (Item.Definition != M16AstralOrrery::CoreAmmoId || Item.Place != TargetPlace || Item.Count <= 0)
                continue;
            --Item.Count;
            if (Item.Count <= 0)
                Next.Items.RemoveAt(Idx);
            bDeducted = true;
            break;
        }
        if (bDeducted)
            break;
    }
    if (!bDeducted)
        return false;
    // CRITICAL MP ANTI-DUPE: Increment CampfireInventoryRevision for remote guest deductions so
    // ColdSteelPlayerProfileAdmission rejects stale 2s TickUpload snapshots and client force-adopts mirror!
    if (!Shooter->IsLocallyControlled() && Next.CampfireInventoryRevision < MAX_int64)
        ++Next.CampfireInventoryRevision;
    if (!AuthorityModel->CommitState(MoveTemp(Next)))
        return false;
    if (!Shooter->IsLocallyControlled())
    {
        if (auto* PS = Shooter->GetPlayerState<AColdSteelPlayerState>())
            PS->NotifyWarehouseUpgradeCommitted();
    }
    return true;
}

// ─────────────────────────────────────────────────────────────────────────────
// Hold-to-Charge State Machine (Tap <0.22s = 5-Round Volley; Hold >=0.14s -> 1.50s = Plasma Cannon)
// ─────────────────────────────────────────────────────────────────────────────
void UM16AstralOrreryComponent::BeginTriggerHold(double Now)
{
    bTriggerHoldPending = true;
    TriggerHoldPressTime = Now;
    bPlasmaDischargedThisHold = false;
}

bool UM16AstralOrreryComponent::HandleTriggerRelease(double Now)
{
    const bool bWasPending = bTriggerHoldPending;
    const bool bAlreadyDischarged = bPlasmaDischargedThisHold;
    const double HoldDuration = (TriggerHoldPressTime >= 0.0) ? FMath::Max(0.0, Now - TriggerHoldPressTime) : 999.0;

    CancelHoldCharge();

    // Quick tap (< 0.22 s) fires the standard 5-round Quincunx Volley!
    return bWasPending && !bAlreadyDischarged && (HoldDuration <= static_cast<double>(M16AstralOrrery::TapVolleyMaxHoldSeconds));
}

bool UM16AstralOrreryComponent::TickHoldCharge(double Now)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !M16AstralOrrery::InstalledOn(Char->AKMViewmodel) || bLocalCoreSwapActive || IsDischargeRecoilActive(Now))
    {
        CancelHoldCharge();
        return false;
    }

    if (bPlasmaDischargedThisHold)
        return false;

    if (!bTriggerHoldPending && !bLocalChargingPlasma)
    {
        bTriggerHoldPending = true;
        TriggerHoldPressTime = Now;
        return false;
    }

    // Hold delay gate (0.14 s) so crisp quick taps never flash charge VFX/audio!
    if (!bLocalChargingPlasma)
    {
        const double HeldFor = FMath::Max(0.0, Now - TriggerHoldPressTime);
        if (HeldFor < static_cast<double>(M16AstralOrrery::ChargeStartDelaySeconds))
            return false;

        if (!HasCoreAvailableForDischarge(Char, ResolveModel()))
        {
            bTriggerHoldPending = false;
            TriggerHoldPressTime = -1.0;
            bPlasmaDischargedThisHold = true;
            NotifyMissingAstralCoreLocal(Char, Now);
            return false;
        }

        bLocalChargingPlasma = true;
        LocalChargeStartTime = Now;
        LocalHoldChargeAlpha = 0.006f;
        if (Char->HasAuthority())
        {
            bChargingPlasma = true;
            ServerChargeStartTime = Now;
            Char->ForceNetUpdate();
        }
        else if (Char->IsLocallyControlled())
        {
            ServerSetAstralCharging(true);
        }
        WakePresentationTick();
        return false;
    }

    if (!HasCoreAvailableForDischarge(Char, ResolveModel()))
    {
        CancelHoldCharge();
        NotifyMissingAstralCoreLocal(Char, Now);
        return false;
    }

    const float Elapsed = static_cast<float>(FMath::Max(0.0, Now - LocalChargeStartTime));
    LocalHoldChargeAlpha = FMath::Clamp(Elapsed / M16AstralOrrery::PlasmaChargeDuration, 0.f, 1.f);
    WakePresentationTick();

    if (Elapsed + 1e-4f >= M16AstralOrrery::PlasmaChargeDuration)
    {
        // Exact 1.50 s full charge achieved -> arm immediate discharge!
        // Note: Do NOT send ServerSetAstralCharging(false) here; ServerFireAstralPlasma validates & clears it!
        bLocalChargingPlasma = false;
        bTriggerHoldPending = false;
        bPlasmaDischargedThisHold = true;
        LocalChargeStartTime = -1.0;
        LocalHoldChargeAlpha = 0.f;
        StopChargeStageAudio(0.025f);
        return true;
    }
    return false;
}

void UM16AstralOrreryComponent::CancelHoldCharge()
{
    const bool bWasLocalCharging = bLocalChargingPlasma;
    bTriggerHoldPending = false;
    TriggerHoldPressTime = -1.0;
    bPlasmaDischargedThisHold = false;
    bLocalChargingPlasma = false;
    LocalChargeStartTime = -1.0;
    LocalHoldChargeAlpha = 0.f;
    StopChargeStageAudio(0.06f);

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->HasAuthority())
    {
        if (bChargingPlasma || ServerChargeStartTime >= 0.0)
        {
            bChargingPlasma = false;
            ServerChargeStartTime = -1.0;
            Char->ForceNetUpdate();
        }
    }
    else if (bWasLocalCharging && Char && Char->IsLocallyControlled())
    {
        ServerSetAstralCharging(false);
    }

    if (bWasLocalCharging && ShouldRunPresentation())
    {
        WakePresentationTick();
    }
}

void UM16AstralOrreryComponent::CancelAllActions()
{
    CancelHoldCharge();
    CancelDischargeRecoil();
    FinishCoreSwapLocal();
    bRemoteCoreSwapActive = false;
    RemoteCoreSwapElapsed = 0.f;
    RemoteCoreSwapStage = 0;
    for (FM16AstralRingRig& Rig : WorldWeaponRigs)
        AttachCoreToWeapon(Rig);
}

float UM16AstralOrreryComponent::GetHoldChargeAlpha() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->IsLocallyControlled())
        return bLocalChargingPlasma ? FMath::Clamp(LocalHoldChargeAlpha, 0.f, 1.f) : 0.f;
    if (bChargingPlasma && RemoteChargeStartClientTime >= 0.0)
    {
        if (const UWorld* World = GetWorld())
        {
            const float Elapsed = static_cast<float>(FMath::Max(0.0, World->GetTimeSeconds() - RemoteChargeStartClientTime));
            return FMath::Clamp(Elapsed / M16AstralOrrery::PlasmaChargeDuration, 0.f, 1.f);
        }
    }
    return 0.f;
}

// ─────────────────────────────────────────────────────────────────────────────
// Empowered Discharge Execution & Server-Authoritative INT/WIS Plasma Explosion
// ─────────────────────────────────────────────────────────────────────────────
void UM16AstralOrreryComponent::ExecuteEmpoweredDischarge(AFPSGAMECharacter* Shooter)
{
    if (!IsValid(Shooter) || !Shooter->FirstPersonCamera)
        return;

    UWorld* World = GetWorld();
    const double Now = World ? World->GetTimeSeconds() : 0.0;

    if (!HasCoreAvailableForDischarge(Shooter, ResolveModel()))
    {
        NotifyMissingAstralCoreLocal(Shooter, Now);
        return;
    }

    // 1. Snapshot exact camera aim & visual 1P muzzle BEFORE applying skyward discharge recoil!
    const FVector AimOrigin = Shooter->FirstPersonCamera->GetComponentLocation();
    const FVector AimDir = Shooter->ComputeShotDirection().GetSafeNormal();
    const FTransform VisualMuzzleXf = Shooter->GetEffectiveMuzzleTransform(true);
    const FVector MuzzleOrigin = VisualMuzzleXf.GetLocation();

    // 2. Break stealth (Silent Hunter etc.) and emit AI hearing noise
    if (auto* SHPulse = Shooter->FindComponentByClass<UHK416SilentHunterPulseComponent>())
        SHPulse->NotifyOffensiveAction();
    WeaponShotNoise::Report(Shooter, M16AstralOrrery::Weapon, FString(), false);

    // 3. Instant local 1P discharge SFX + muzzle burst + heavy skyward recoil -> CoreSwap queue
    if (ShouldRunPresentation())
    {
        EnsureVFXAndAudioLoaded();
        StopChargeStageAudio(0.02f);

        if (auto* FireSfx1P = LoadObject<USoundBase>(nullptr, M16AstralOrrery::DischargeFireSoundPath))
        {
            UGameplayStatics::PlaySound2D(Shooter, FireSfx1P, 0.88f, 1.0f, 0.0f, PlasmaConcurrency, Shooter);
        }

        bMuzzleBurstActive = true;
        MuzzleBurstElapsed = 0.f;
        MuzzleFlashLightAlpha = 1.0f;
        OverdriveAlpha = 1.0f;
        BeginDischargeRecoil(Now);
        WakePresentationTick();
    }

    // 4. Authoritative resolution vs NM_Client instant visual prediction + Reliable Server RPC
    if (Shooter->HasAuthority())
    {
        ResolveAstralPlasmaAuthority(Shooter, AimOrigin, AimDir, MuzzleOrigin);
    }
    else if (Shooter->IsLocallyControlled())
    {
        // Local 0 ms predicted beam & explosion visuals (Multicast skips duplicating on local owner!)
        if (World && ShouldRunPresentation())
        {
            FCollisionQueryParams Params(SCENE_QUERY_STAT(M16AstralPlasmaPredict), true, Shooter);
            Params.AddIgnoredActor(Shooter);
            if (AActor* Mount = Shooter->GetAttachParentActor())
                Params.AddIgnoredActor(Mount);

            FHitResult Hit;
            const FVector TraceEnd = AimOrigin + AimDir * M16AstralOrrery::PlasmaRangeCM;
            const bool bHit = RangedAttackQuery::LineTraceSingle(World, Shooter, Hit, AimOrigin, TraceEnd, ECC_Visibility, Params);
            const FVector ImpactPt = bHit ? Hit.ImpactPoint : (AimOrigin + AimDir * 16000.f);
            const FVector ImpactNrm = (bHit && !Hit.ImpactNormal.IsNearlyZero()) ? Hit.ImpactNormal.GetSafeNormal() : -AimDir;
            const bool bHardSurface = bHit && (!Hit.GetActor() || !Hit.GetActor()->IsA<APawn>());
            SpawnPlasmaBeamAndExplosionClient(MuzzleOrigin, ImpactPt, ImpactNrm, bHit, bHardSurface, true);
        }
        ServerFireAstralPlasma(AimOrigin, AimDir, MuzzleOrigin);
    }
}

void UM16AstralOrreryComponent::ServerSetAstralCharging_Implementation(bool bInCharging)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return;
    const double Now = Char->GetWorld() ? Char->GetWorld()->GetTimeSeconds() : 0.0;
    const bool bAllow = bInCharging && IsEquippedOnAuthority() && HasCoreAvailableForDischarge(Char, ResolveModel());
    if (bAllow)
    {
        if (!bChargingPlasma)
            ServerChargeStartTime = Now;
        bChargingPlasma = true;
    }
    else
    {
        bChargingPlasma = false;
        ServerChargeStartTime = -1.0;
    }
    Char->ForceNetUpdate();
    if (ShouldRunPresentation())
        OnRep_ChargingPlasma();
}

void UM16AstralOrreryComponent::ServerFireAstralPlasma_Implementation(
    FVector_NetQuantize AimOrigin,
    FVector_NetQuantizeNormal AimDir,
    FVector_NetQuantize MuzzleOrigin)
{
    auto* Shooter = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Shooter || !Shooter->HasAuthority())
        return;
    const FVector Origin(AimOrigin);
    const FVector Dir = FVector(AimDir).GetSafeNormal();
    const FVector Muzzle(MuzzleOrigin);
    if (Origin.ContainsNaN() || Dir.ContainsNaN() || Muzzle.ContainsNaN() || Dir.IsNearlyZero())
        return;
    ResolveAstralPlasmaAuthority(Shooter, Origin, Dir, Muzzle);
}

void UM16AstralOrreryComponent::ResolveAstralPlasmaAuthority(
    AFPSGAMECharacter* Shooter,
    const FVector& AimOrigin,
    const FVector& AimDir,
    const FVector& MuzzleOrigin)
{
    UWorld* World = GetWorld();
    if (!Shooter || !Shooter->HasAuthority() || !World)
        return;

    const double Now = World->GetTimeSeconds();
    const bool bStandalone = (GetNetMode() == NM_Standalone);
    const bool bChargeValid = bStandalone
        || (bChargingPlasma && ServerChargeStartTime >= 0.0
            && (Now - ServerChargeStartTime) >= static_cast<double>(M16AstralOrrery::ServerChargeTolerance));

    bChargingPlasma = false;
    ServerChargeStartTime = -1.0;
    Shooter->ForceNetUpdate();

    if (!IsEquippedOnAuthority() || !bChargeValid)
        return;
    if (!bStandalone && (Now - ServerLastDischargeTime) < static_cast<double>(M16AstralOrrery::ServerMinDischargeGap))
        return;
    if (AimDir.IsNearlyZero())
        return;

    UColdSteelStatusModel* AuthorityModel = ColdSteelAuthority::ForPawn(Shooter);
    if (!AuthorityModel && Shooter->IsLocallyControlled() && Shooter->GetGameInstance())
        AuthorityModel = Shooter->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();

    // Atomically require & consume 1 carried 「星陨核心」 (Place 0/5 only; skipped only under infinite reserve ammo).
    if (!ConsumeCarriedAstralCoreAuthority(Shooter, AuthorityModel))
        return;

    ServerLastDischargeTime = Now;

    // Anti-cheat origin clamp (keep ray origin anchored near pawn eye height on dedicated server)
    FVector SafeOrigin = AimOrigin;
    const FVector PawnEye = Shooter->GetActorLocation() + FVector(0.f, 0.f, Shooter->BaseEyeHeight);
    if (FVector::DistSquared(SafeOrigin, PawnEye) > FMath::Square(260.f))
        SafeOrigin = PawnEye;

    FVector SafeMuzzle = MuzzleOrigin;
    if (FVector::DistSquared(SafeMuzzle, PawnEye) > FMath::Square(280.f))
        SafeMuzzle = PawnEye + AimDir * 55.f;

    // 1. Trace instant ionized plasma ray up to 220 m (hits monsters, practice targets, walls, floors, ceilings, glass!)
    FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(M16AstralPlasmaRay), true, Shooter);
    TraceParams.AddIgnoredActor(Shooter);
    if (AActor* Mount = Shooter->GetAttachParentActor())
        TraceParams.AddIgnoredActor(Mount);

    FHitResult Hit;
    const FVector TraceEnd = SafeOrigin + AimDir * M16AstralOrrery::PlasmaRangeCM;
    const bool bHit = RangedAttackQuery::LineTraceSingle(World, Shooter, Hit, SafeOrigin, TraceEnd, ECC_Visibility, TraceParams);

    const FVector ImpactPoint = bHit ? Hit.ImpactPoint : (SafeOrigin + AimDir * 16000.f);
    const FVector ImpactNormal = (bHit && !Hit.ImpactNormal.IsNearlyZero()) ? Hit.ImpactNormal.GetSafeNormal() : -AimDir;
    const bool bHitHardSurface = bHit && (!Hit.GetActor() || !Hit.GetActor()->IsA<APawn>());

    // 2. If ray struck ANY target OR hard surface, detonate 3.8 m INT(primary)+WIS(secondary) Blue Plasma Explosion!
    if (bHit)
    {
        double Matk = 0.0, IntVal = 0.0, WisVal = 0.0;
        double CritChance = 2.0, CritDamageBonus = 0.5, MagicDamageBonus = 0.0, MagicPen = M16AstralOrrery::PlasmaInnateMagicPen;
        double EnhanceScale = 1.0;
        if (AuthorityModel)
        {
            Matk = AuthorityModel->Derived(TEXT("matk"));
            IntVal = AuthorityModel->Attribute(TEXT("int"));
            WisVal = AuthorityModel->Attribute(TEXT("wis"));
            CritChance = AuthorityModel->Derived(TEXT("crit"));
            CritDamageBonus = AuthorityModel->CriticalStrikeEffect().CriticalDamageBonus;
            MagicDamageBonus = AuthorityModel->SetEffect(TEXT("magicDamage"));
            if (const FColdSteelItem* Item = AuthorityModel->ActiveFirearm())
            {
                const double EnhLevel = FMath::Clamp(ColdSteelInventory::Number(*Item, TEXT("enhanceLevel"), 0.0), 0.0, 15.0);
                EnhanceScale = 1.0 + EnhLevel * M16AstralOrrery::PlasmaEnhanceScalePerLevel;
                if (auto* Enh = Shooter->GetGameInstance() ? Shooter->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>() : nullptr)
                {
                    MagicPen = FMath::Clamp(
                        M16AstralOrrery::PlasmaInnateMagicPen
                        + Enh->CraftEffect(*Item, TEXT("magicPenetrationPercent"))
                        + Enh->Effect(*Item, TEXT("magicPenetrationPercent")),
                        0.0, 0.95);
                }
            }
        }

        const float PeakBaseMagicDamage = FMath::Max(1.f, FMath::FloorToFloat(static_cast<float>(
            (M16AstralOrrery::PlasmaBaseFlatDamage
            + Matk * M16AstralOrrery::PlasmaMatkScale
            + IntVal * M16AstralOrrery::PlasmaIntScale
            + WisVal * M16AstralOrrery::PlasmaWisScale) * EnhanceScale)));

        const float Radius = M16AstralOrrery::PlasmaBlastRadiusCM;
        const FVector BlastCenter = ImpactPoint + ImpactNormal * 6.f;

        ColdSteelAuthority::FScope AuthScope(AuthorityModel);
        UWardBreakableGlass::BreakInRadius(World, BlastCenter, Radius, Shooter);

        FCollisionObjectQueryParams Objects;
        Objects.AddObjectTypesToQuery(ECC_Pawn);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(M16AstralPlasmaBlast), false, Shooter);
        Query.AddIgnoredActor(Shooter);
        if (AActor* Mount = Shooter->GetAttachParentActor())
            Query.AddIgnoredActor(Mount);

        TArray<FOverlapResult> Overlaps;
        World->OverlapMultiByObjectType(Overlaps, BlastCenter, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);

        TSet<AActor*> SeenEnemies;
        auto TryDamageMonster = [&](AActor* Enemy, bool bDirectHit)
        {
            if (!IsValid(Enemy) || Enemy == Shooter || SeenEnemies.Contains(Enemy) || HolyLightTargets::IsFriendly(Enemy))
                return;
            SeenEnemies.Add(Enemy);
            auto* Combat = Enemy->FindComponentByClass<UMonsterCombatComponent>();
            if (!Combat || Combat->IsDead())
                return;

            float DistCM = 0.f;
            if (!bDirectHit)
            {
                if (!MagicOcclusion::BlastExposure(World, Shooter, Enemy, BlastCenter, Radius, Query, DistCM))
                    return;
            }
            const float DistAlpha = bDirectHit ? 0.f : FMath::Clamp(DistCM / FMath::Max(1.f, Radius), 0.f, 1.f);
            const float Falloff = FMath::Lerp(1.0f, M16AstralOrrery::PlasmaOuterSplashRatio, DistAlpha);
            const float FinalBaseDmg = FMath::Max(1.f, FMath::FloorToFloat(PeakBaseMagicDamage * Falloff));

            const bool bWeakpoint = bDirectHit && ColdSteelSkills::IsCriticalHit(Hit);
            bool bCritical = false;
            const CombatFormulaRuntime::MagicHit MagicCtx{ CritChance, CritDamageBonus, MagicPen, MagicDamageBonus, &bCritical, bWeakpoint };
            TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &MagicCtx);

            const FVector VictimPos = Enemy->GetActorLocation();
            const FVector Dir = bDirectHit ? AimDir : (VictimPos - BlastCenter).GetSafeNormal();
            FHitResult DmgHit = bDirectHit
                ? Hit
                : FHitResult(Enemy, Cast<UPrimitiveComponent>(Enemy->GetRootComponent()), VictimPos, -Dir);
            DmgHit.TraceStart = bDirectHit ? SafeOrigin : BlastCenter;
            DmgHit.TraceEnd = bDirectHit ? ImpactPoint : VictimPos;

            const float Applied = UGameplayStatics::ApplyPointDamage(
                Enemy, FinalBaseDmg, Dir, DmgHit, Shooter->GetController(), Shooter, ULightningDamage::StaticClass());
            if (Applied > 0.f)
                ColdSteelSpellFeedback::NotifyHit(Shooter, Enemy, Applied, *Combat, bCritical, true, EStaffSpellElement::Electric);
        };

        // Direct hit target always receives 100% full damage first
        if (AActor* DirectActor = Hit.GetActor(); IsValid(DirectActor))
        {
            if (DirectActor->FindComponentByClass<UMonsterCombatComponent>())
                TryDamageMonster(DirectActor, true);
            else if (auto* Pane = UWardBreakableGlass::IntactPane(DirectActor))
                Pane->BreakAt(ImpactPoint, AimDir);
        }

        // Splash damage to all hostile enemies within 3.8 m radius
        for (const FOverlapResult& Ov : Overlaps)
        {
            AActor* Actor = Ov.GetActor();
            if (!IsValid(Actor) || Actor == Shooter->GetAttachParentActor())
                continue;
            if (auto* Pane = UWardBreakableGlass::IntactPane(Actor))
            {
                Pane->BreakAt(Pane->GetComponentLocation(), Pane->GetComponentLocation() - BlastCenter);
                continue;
            }
            TryDamageMonster(Actor, false);
        }

        // Shooting-range practice targets within 3.8 m also validate INT+WIS damage & weakpoint crit cleanly
        for (TActorIterator<AFPSPracticeTarget> It(World); It; ++It)
        {
            AFPSPracticeTarget* Target = *It;
            if (!IsValid(Target))
                continue;
            const FVector TargetCenter = Target->GetActorLocation() + FVector(0.f, 0.f, 120.f);
            const float Dist = FMath::Min(
                static_cast<float>(FVector::Distance(BlastCenter, TargetCenter)),
                static_cast<float>(FVector::Distance(BlastCenter, Target->GetActorLocation())));
            if (Dist > Radius + 65.f && Hit.GetActor() != Target)
                continue;
            const bool bDirect = (Hit.GetActor() == Target);
            const float Falloff = bDirect ? 1.0f : FMath::Lerp(1.0f, M16AstralOrrery::PlasmaOuterSplashRatio, FMath::Clamp(Dist / Radius, 0.f, 1.f));
            const bool bWeakpoint = bDirect && ColdSteelSkills::IsCriticalHit(Hit);
            const bool bTargetCrit = bWeakpoint || ((FMath::FRand() * 100.0) < FMath::Clamp(CritChance, 0.0, 100.0));
            const float TargetDamage = FMath::Max(1.f, FMath::FloorToFloat(static_cast<float>(
                double(PeakBaseMagicDamage) * double(Falloff) * (1.0 + MagicDamageBonus) * (bTargetCrit ? (1.0 + CritDamageBonus) : 1.0))));
            const FVector Dir = bDirect ? AimDir : (TargetCenter - BlastCenter).GetSafeNormal();
            FHitResult TargetHit = bDirect
                ? Hit
                : FHitResult(Target, Cast<UPrimitiveComponent>(Target->GetRootComponent()), TargetCenter, -Dir);
            TargetHit.TraceStart = BlastCenter;
            TargetHit.TraceEnd = bDirect ? ImpactPoint : TargetCenter;
            UGameplayStatics::ApplyPointDamage(
                Target, TargetDamage, Dir, TargetHit, Shooter->GetController(), Shooter, ULightningDamage::StaticClass());
        }
    }

    // 3. Replicate blazing plasma beam, 7-layer Blue Plasma Energy Explosion, 3D audio & 3P CoreSwap!
    MulticastAstralPlasmaDischarge(SafeMuzzle, ImpactPoint, ImpactNormal, bHit, bHitHardSurface);
}

void UM16AstralOrreryComponent::MulticastAstralPlasmaDischarge_Implementation(
    FVector_NetQuantize BeamStart,
    FVector_NetQuantize ImpactPoint,
    FVector_NetQuantizeNormal ImpactNormal,
    bool bHitSomething,
    bool bHitHardSurface)
{
    if (!ShouldRunPresentation())
        return;

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    const bool bLocalOwner = Char->IsLocallyControlled();

    // Local owner on NM_Client already spawned instant zero-latency predicted beam/blast VFX in ExecuteEmpoweredDischarge!
    // On Standalone / Listen-Server host (HasAuthority && IsLocallyControlled), we spawn here with bFirstPersonOrigin=true.
    if (bLocalOwner)
    {
        if (Char->HasAuthority())
        {
            SpawnPlasmaBeamAndExplosionClient(
                FVector(BeamStart), FVector(ImpactPoint), FVector(ImpactNormal).GetSafeNormal(),
                bHitSomething, bHitHardSurface, true);
        }
        return;
    }

    // Remote 3P peer presentation:
    RemoteChargeStartClientTime = -1.0;
    StopChargeStageAudio(0.02f);
    EnsureVFXAndAudioLoaded();

    // Resolve live 3P world muzzle for exact beam anchor & 3D spatial discharge SFX
    FVector WorldMuzzle = FVector(BeamStart);
    for (const FM16AstralRingRig& Rig : WorldWeaponRigs)
    {
        if (const USkeletalMeshComponent* WM = Rig.HostMesh.Get(); IsValid(WM))
        {
            WorldMuzzle = ResolveWorldMuzzleTransform(WM).GetLocation();
            break;
        }
    }

    if (auto* FireSfx3D = LoadObject<USoundBase>(nullptr, M16AstralOrrery::DischargeFire3DSoundPath))
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, FireSfx3D, WorldMuzzle, 0.86f, 1.0f, 0.0f, PlasmaAttenuation, PlasmaConcurrency);
    }

    bMuzzleBurstActive = true;
    MuzzleBurstElapsed = 0.f;
    MuzzleFlashLightAlpha = 1.0f;
    OverdriveAlpha = 1.0f;

    // Schedule synchronized 3P CoreSwap visual & _3D mechanical foley right after recoil window!
    bRemoteCoreSwapActive = true;
    RemoteCoreSwapElapsed = -M16AstralOrrery::DischargeRecoilDuration;
    RemoteCoreSwapStage = 0;
    bRemoteCoreInsertAudioPlayed = false;

    SpawnPlasmaBeamAndExplosionClient(
        WorldMuzzle, FVector(ImpactPoint), FVector(ImpactNormal).GetSafeNormal(),
        bHitSomething, bHitHardSurface, false);
    WakePresentationTick();
}

// ─────────────────────────────────────────────────────────────────────────────
// Heavy Upward Recoil Envelope (M4-Inspired) & CoreSwap Handoff
// ─────────────────────────────────────────────────────────────────────────────
void UM16AstralOrreryComponent::BeginDischargeRecoil(double Now)
{
    bDischargeRecoilActive = true;
    DischargeRecoilStartTime = Now;
    bPendingCoreSwapAfterRecoil = true;
    WakePresentationTick();
}

void UM16AstralOrreryComponent::CancelDischargeRecoil()
{
    bDischargeRecoilActive = false;
    DischargeRecoilStartTime = -1.0;
    bPendingCoreSwapAfterRecoil = false;
}

bool UM16AstralOrreryComponent::IsDischargeRecoilActive(double Now) const
{
    if (!bDischargeRecoilActive || DischargeRecoilStartTime < 0.0)
        return false;
    const double Elapsed = Now - DischargeRecoilStartTime;
    return Elapsed >= -1e-4 && Elapsed < static_cast<double>(M16AstralOrrery::DischargeRecoilDuration) - 1e-4;
}

bool UM16AstralOrreryComponent::ConsumePendingCoreSwap(double Now)
{
    if (!bDischargeRecoilActive)
        return false;
    const double Elapsed = Now - DischargeRecoilStartTime;
    if (Elapsed + 1e-4 < static_cast<double>(M16AstralOrrery::DischargeRecoilDuration))
        return false;

    const bool bShouldSwap = bPendingCoreSwapAfterRecoil;
    bDischargeRecoilActive = false;
    DischargeRecoilStartTime = -1.0;
    bPendingCoreSwapAfterRecoil = false;
    return bShouldSwap;
}

bool UM16AstralOrreryComponent::StartCoreSwapLocal(UAnimSequence*& OutClip, float& OutDuration)
{
    OutClip = nullptr;
    OutDuration = 0.f;
    if (!ShouldRunPresentation())
        return false;

    EnsureVFXAndAudioLoaded();
    EnsureRingAssetsLoaded();
    if (!CoreSwapAnim)
        return false;

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !M16AstralOrrery::InstalledOn(Char->AKMViewmodel))
        return false;

    EnsureRigBuilt(FirstPersonRig, Char->AKMViewmodel, true);

    bLocalCoreSwapActive = true;
    LocalCoreSwapElapsed = 0.f;
    LocalCoreSwapDuration = FMath::Max(0.5f, CoreSwapAnim->GetPlayLength());
    LocalCoreSwapStage = 0;
    bLocalCoreInsertAudioPlayed = false;
    CoreSeatKickAlpha = 0.f;
    CoreIgniteSurgeAlpha = 0.f;

    // Immediately swap from static slot 5 to modular OrbCore inside CoreAssemblyRoot at frame 0 (0.00 mm pop!)
    if (IsValid(FirstPersonRig.OrbCore) && FirstPersonRig.StaticCoreSlotIndex != INDEX_NONE)
    {
        SetSectionVisibilityAllLODs(FirstPersonRig.HostMesh.Get(), FirstPersonRig.StaticCoreSlotIndex, false);
        FirstPersonRig.bStaticCoreHidden = true;
        FirstPersonRig.OrbCore->SetVisibility(true, false);
    }

    OutClip = CoreSwapAnim;
    OutDuration = LocalCoreSwapDuration;
    WakePresentationTick();
    return true;
}

void UM16AstralOrreryComponent::FinishCoreSwapLocal()
{
    if (!bLocalCoreSwapActive && !FirstPersonRig.bCoreDetachedToHand && !FirstPersonRig.bStaticCoreHidden)
        return;

    bLocalCoreSwapActive = false;
    LocalCoreSwapElapsed = 0.f;
    LocalCoreSwapStage = 0;
    bLocalCoreInsertAudioPlayed = false;
    CoreSeatKickAlpha = 0.f;

    AttachCoreToWeapon(FirstPersonRig);
    FirstPersonRig.RestoreStaticCoreVisibility();
    if (IsValid(FirstPersonRig.CoreVentPlume))
        FirstPersonRig.CoreVentPlume->SetVisibility(false, false);
}

void UM16AstralOrreryComponent::AttachCoreToHand(FM16AstralRingRig& Rig, bool bSnapToReceiptOffset)
{
    USkeletalMeshComponent* Host = Rig.HostMesh.Get();
    if (!IsValid(Host) || !IsValid(Rig.CoreAssemblyRoot) || !Host->DoesSocketExist(SocketHandL))
        return;

    if (!bSnapToReceiptOffset)
    {
        // KeepWorldTransform at exact detach frame guarantees literally 0.000 mm pop!
        Rig.CoreAssemblyRoot->AttachToComponent(Host, FAttachmentTransformRules::KeepWorldTransform, SocketHandL);
        Rig.bCoreDetachedToHand = true;
    }
    else
    {
        // Off-screen below frame at SwapHiddenTime (F068): align fresh Core+Rings to exact authored receipt hand_l offset
        // (matching M16DawnVerdict InvS convention for 100x FBX bone scale vs 1x bone scale) so return seats at 0.002 mm!
        Rig.CoreAssemblyRoot->AttachToComponent(Host, FAttachmentTransformRules::KeepRelativeTransform, SocketHandL);
        const FVector HandCompScale = Host->GetSocketTransform(SocketHandL, RTS_Component).GetScale3D();
        const bool bHundredScale = FMath::Abs(HandCompScale.X) > 10.f;
        const float AttachScale = bHundredScale ? M16AstralOrrery::RingAttachScale : 1.0f;
        const FVector LocalPos = bHundredScale
            ? M16AstralCoreSwapPresentation::GetV3HandLocalPosBoneUnit()
            : M16AstralCoreSwapPresentation::GetV3HandLocalPosCM();
        Rig.CoreAssemblyRoot->SetRelativeLocation(LocalPos);
        Rig.CoreAssemblyRoot->SetRelativeRotation(M16AstralCoreSwapPresentation::GetV3HandLocalQuat().GetNormalized());
        Rig.CoreAssemblyRoot->SetRelativeScale3D(FVector(AttachScale));
        Rig.bCoreDetachedToHand = true;
    }
}

void UM16AstralOrreryComponent::AttachCoreToWeapon(FM16AstralRingRig& Rig)
{
    USkeletalMeshComponent* Host = Rig.HostMesh.Get();
    if (!IsValid(Host) || !IsValid(Rig.CoreAssemblyRoot))
        return;

    if (Rig.bCoreDetachedToHand || Rig.CoreAssemblyRoot->GetAttachSocketName() != SocketWpnRoot)
    {
        Rig.CoreAssemblyRoot->AttachToComponent(Host, FAttachmentTransformRules::SnapToTargetNotIncludingScale, SocketWpnRoot);
        Rig.CoreAssemblyRoot->SetRelativeLocation(M16AstralOrrery::CoreCenterInWpnRoot);
        Rig.CoreAssemblyRoot->SetRelativeRotation(FQuat::Identity);
        Rig.CoreAssemblyRoot->SetRelativeScale3D(FVector(M16AstralOrrery::RingAttachScale));
        Rig.bCoreDetachedToHand = false;
    }
}

void UM16AstralOrreryComponent::PlayCoreSwapCue(
    AFPSGAMECharacter* Char,
    USoundBase* Sound1P,
    USoundBase* Sound3D,
    bool bLocal,
    float Vol1P,
    float Vol3D)
{
    if (!Char || !ShouldRunPresentation())
        return;
    if (bLocal)
    {
        if (Sound1P)
            UGameplayStatics::PlaySound2D(Char, Sound1P, Vol1P, 1.0f, 0.0f, PlasmaConcurrency, Char);
    }
    else if (Sound3D)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, Sound3D, Char->GetActorLocation() + FVector(0.f, 0.f, 52.f),
            Vol3D, 1.0f, 0.0f, PlasmaAttenuation, PlasmaConcurrency);
    }
}

void UM16AstralOrreryComponent::UpdateLocalCoreSwap(AFPSGAMECharacter* Char, float DeltaTime)
{
    if (!bLocalCoreSwapActive || !Char)
        return;

    // Synchronize CoreSwap elapsed clock with AFPSGAMECharacter::WeaponStateElapsed when playing Inspecting!
    if (Char->WeaponState == EAKMWeaponState::Inspecting)
    {
        LocalCoreSwapElapsed = Char->WeaponStateElapsed;
    }
    else
    {
        LocalCoreSwapElapsed += DeltaTime;
    }

    const float TimeScale = LocalCoreSwapDuration / FMath::Max(0.1f, M16AstralCoreSwapPresentation::V3DurationSec);
    const float TDetach = M16AstralCoreSwapPresentation::V3DetachTimeSec * TimeScale;
    const float TSwap   = M16AstralCoreSwapPresentation::V3HiddenSwapSec * TimeScale;
    const float TAttach = M16AstralCoreSwapPresentation::V3AttachTimeSec * TimeScale;
    const float TIgnite = M16AstralCoreSwapPresentation::V3IgniteTimeSec * TimeScale;

    if (LocalCoreSwapStage < 1 && LocalCoreSwapElapsed >= TDetach)
    {
        LocalCoreSwapStage = 1;
        AttachCoreToHand(FirstPersonRig, false);
        PlayCoreSwapCue(Char,
            LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreEjectSoundPath),
            LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreEject3DSoundPath),
            true, 0.86f, 0.72f);
    }
    if (LocalCoreSwapStage < 2 && LocalCoreSwapElapsed >= TSwap)
    {
        LocalCoreSwapStage = 2;
        if (!M16AstralCoreSwapPresentation::GetV3HandLocalPosCM().IsNearlyZero())
            AttachCoreToHand(FirstPersonRig, true);
    }
    // Lead CoreInsert by 65 ms so its 70 ms heavy titanium-slam peak lands DEAD-ON the TAttach palm-slap impact frame!
    if (!bLocalCoreInsertAudioPlayed && LocalCoreSwapElapsed >= FMath::Max(TSwap, TAttach - 0.065f))
    {
        bLocalCoreInsertAudioPlayed = true;
        PlayCoreSwapCue(Char,
            LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreInsertSoundPath),
            LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreInsert3DSoundPath),
            true, 0.96f, 0.80f);
    }
    if (LocalCoreSwapStage < 3 && LocalCoreSwapElapsed >= TAttach)
    {
        LocalCoreSwapStage = 3;
        AttachCoreToWeapon(FirstPersonRig);
        CoreSeatKickAlpha = 1.0f;
    }
    if (LocalCoreSwapStage < 4 && LocalCoreSwapElapsed >= TIgnite)
    {
        LocalCoreSwapStage = 4;
        OverdriveAlpha = 1.0f;
        CoreIgniteSurgeAlpha = 1.0f;
        PlayCoreSwapCue(Char,
            LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreIgniteSoundPath),
            LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreIgnite3DSoundPath),
            true, 0.88f, 0.72f);
    }

    CoreSeatKickAlpha = FMath::Max(0.f, CoreSeatKickAlpha - DeltaTime * 5.2f);
    CoreIgniteSurgeAlpha = FMath::Max(0.f, CoreIgniteSurgeAlpha - DeltaTime * 2.4f);

    if (LocalCoreSwapElapsed >= LocalCoreSwapDuration + 0.05f)
    {
        FinishCoreSwapLocal();
    }
}

void UM16AstralOrreryComponent::UpdateRemoteCoreSwap(AFPSGAMECharacter* Char, float DeltaTime)
{
    if (!bRemoteCoreSwapActive || !Char)
        return;

    RemoteCoreSwapElapsed += DeltaTime;
    if (RemoteCoreSwapElapsed < 0.f)
        return;

    if (RemoteCoreSwapStage < 1 && RemoteCoreSwapElapsed >= M16AstralCoreSwapPresentation::V3DetachTimeSec)
    {
        RemoteCoreSwapStage = 1;
        PlayCoreSwapCue(Char, nullptr, LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreEject3DSoundPath), false, 0.f, 0.65f);
    }
    if (RemoteCoreSwapStage < 2 && RemoteCoreSwapElapsed >= M16AstralCoreSwapPresentation::V3HiddenSwapSec)
    {
        RemoteCoreSwapStage = 2;
    }
    if (!bRemoteCoreInsertAudioPlayed && RemoteCoreSwapElapsed >= FMath::Max(M16AstralCoreSwapPresentation::V3HiddenSwapSec, M16AstralCoreSwapPresentation::V3AttachTimeSec - 0.065f))
    {
        bRemoteCoreInsertAudioPlayed = true;
        PlayCoreSwapCue(Char, nullptr, LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreInsert3DSoundPath), false, 0.f, 0.76f);
    }
    if (RemoteCoreSwapStage < 3 && RemoteCoreSwapElapsed >= M16AstralCoreSwapPresentation::V3AttachTimeSec)
    {
        RemoteCoreSwapStage = 3;
    }
    if (RemoteCoreSwapStage < 4 && RemoteCoreSwapElapsed >= M16AstralCoreSwapPresentation::V3IgniteTimeSec)
    {
        RemoteCoreSwapStage = 4;
        OverdriveAlpha = 1.0f;
        PlayCoreSwapCue(Char, nullptr, LoadObject<USoundBase>(nullptr, M16AstralOrrery::CoreIgnite3DSoundPath), false, 0.f, 0.68f);
    }

    if (RemoteCoreSwapElapsed >= M16AstralCoreSwapPresentation::V3DurationSec)
    {
        bRemoteCoreSwapActive = false;
        RemoteCoreSwapElapsed = 0.f;
        RemoteCoreSwapStage = 0;
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Pure Cosmetic 1P Charge Vibration & Heavy Skyward Discharge Recoil Curves
// ─────────────────────────────────────────────────────────────────────────────
bool UM16AstralOrreryComponent::EvaluateChargeJitterOffset(float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const
{
    if (!bLocalChargingPlasma || LocalHoldChargeAlpha <= 0.005f)
    {
        OutLocOffset = FVector::ZeroVector;
        OutRotOffset = FQuat::Identity;
        return false;
    }

    const UWorld* World = GetWorld();
    const float T = World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
    const float Hold = FMath::Clamp(LocalHoldChargeAlpha, 0.f, 1.f);
    const float CritBoost = 1.f + 0.58f * FMath::SmoothStep(0.68f, 1.0f, Hold);
    const float Amp = FMath::Pow(Hold, 1.25f) * CritBoost;

    // Strict ADS protection: lateral/vertical/pitch/yaw damp to EXACT 0.0 at full ADS!
    const float AdsClamped = FMath::Clamp(AdsAlpha, 0.f, 1.f);
    const float HipScale = FMath::Square(1.f - AdsClamped);

    const float OscX    = 0.62f * FMath::Sin(T * 68.f) + 0.38f * FMath::Sin(T * 127.f + 1.3f);
    const float OscY    = 0.60f * FMath::Sin(T * 83.f + 0.8f) + 0.40f * FMath::Cos(T * 139.f);
    const float OscZ    = 0.58f * FMath::Cos(T * 94.f + 1.7f) + 0.42f * FMath::Sin(T * 157.f + 0.5f);
    const float OscRoll = 0.64f * FMath::Sin(T * 76.f + 2.1f) + 0.36f * FMath::Cos(T * 131.f);

    const float AxialCm = FMath::Lerp(0.16f, 0.10f, AdsClamped) * Amp;
    const float LatCm   = 0.14f * HipScale * Amp;
    const float VertCm  = 0.11f * HipScale * Amp;
    OutLocOffset = FVector(OscX * AxialCm, OscY * LatCm, OscZ * VertCm);

    const float RollDeg  = FMath::Lerp(0.46f, 0.18f, AdsClamped) * Amp * OscRoll;
    const float PitchDeg = 0.16f * HipScale * Amp * OscZ;
    const float YawDeg   = 0.14f * HipScale * Amp * OscY;
    OutRotOffset = FRotator(PitchDeg, YawDeg, RollDeg).Quaternion();
    return true;
}

bool UM16AstralOrreryComponent::EvaluateDischargeRecoilViewmodel(float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const
{
    OutLocOffset = FVector::ZeroVector;
    OutRotOffset = FQuat::Identity;

    if (!bDischargeRecoilActive || DischargeRecoilStartTime < 0.0)
        return false;
    const UWorld* World = GetWorld();
    if (!World)
        return false;

    const float Elapsed = static_cast<float>(World->GetTimeSeconds() - DischargeRecoilStartTime);
    const float Duration = M16AstralOrrery::DischargeRecoilDuration;
    if (Elapsed < 0.f || Elapsed >= Duration)
        return false;

    const float u = FMath::Clamp(Elapsed / Duration, 0.f, 1.f);
    const float Ads = FMath::Clamp(AdsAlpha, 0.f, 1.f);

    // M4-inspired heavy skyward plasma cannon muzzle jump:
    //   0.00..0.13: Explosive skyward muzzle kick
    //   0.13..0.42: Heavy apex hang with gyro-recoil shudder
    //   0.42..1.00: C2 quintic recovery landing at EXACT 0.000 to hand off smoothly into A_M16_Astral_CoreSwap frame 0!
    float JumpEnv = 0.f;
    if (u < 0.13f)
    {
        const float r = u / 0.13f;
        JumpEnv = 1.f - FMath::Pow(1.f - r, 3.f);
    }
    else if (u < 0.42f)
    {
        const float h = (u - 0.13f) / 0.29f;
        JumpEnv = FMath::Lerp(1.0f, 0.80f, 0.5f - 0.5f * FMath::Cos(h * PI));
    }
    else
    {
        const float rec = (u - 0.42f) / 0.58f;
        const float smoothDown = 1.f - (rec * rec * rec * (rec * (rec * 6.f - 15.f) + 10.f));
        const float catchDip = -0.045f * FMath::Sin(FMath::Pow(rec, 1.35f) * PI) * (1.f - rec) * FMath::SmoothStep(0.35f, 0.72f, rec);
        JumpEnv = 0.80f * smoothDown + catchDip;
    }

    float KickEnv = 0.f;
    if (u < 0.09f)
    {
        const float r = u / 0.09f;
        KickEnv = 1.f - FMath::Pow(1.f - r, 3.f);
    }
    else if (u < 0.94f)
    {
        const float rec = (u - 0.09f) / 0.85f;
        KickEnv = FMath::Pow(1.f - rec, 1.85f);
    }

    const float Shudder = FMath::Sin(u * 48.f) * FMath::Exp(-u * 6.4f)
        * FMath::SmoothStep(0.0f, 0.05f, u) * (1.f - FMath::SmoothStep(0.56f, 0.86f, u));
    const float ShudderAds = FMath::Lerp(1.f, 0.45f, Ads);

    const float PitchUpDeg = FMath::Lerp(27.5f, 16.5f, Ads) * JumpEnv + 0.85f * ShudderAds * Shudder;
    const float YawDeg     = FMath::Lerp(2.6f,  1.1f,  Ads) * JumpEnv + 0.45f * ShudderAds * Shudder;
    const float RollDeg    = FMath::Lerp(-6.8f, -3.5f, Ads) * (0.72f * JumpEnv + 0.28f * KickEnv) + 1.20f * ShudderAds * Shudder;

    const float BackKickCm  = FMath::Lerp(-8.4f, -4.6f, Ads) * KickEnv;
    const float ClimbUpCm   = FMath::Lerp(4.1f,  2.2f,  Ads) * JumpEnv;
    const float SideShiftCm = FMath::Lerp(1.05f, 0.38f, Ads) * JumpEnv;

    OutLocOffset = FVector(BackKickCm, SideShiftCm, ClimbUpCm);
    OutRotOffset = FRotator(PitchUpDeg, YawDeg, RollDeg).Quaternion();
    return true;
}

bool UM16AstralOrreryComponent::EvaluateDischargeRecoilCamera(float AdsAlpha, FVector& OutCamLoc, FRotator& OutCamRot) const
{
    OutCamLoc = FVector::ZeroVector;
    OutCamRot = FRotator::ZeroRotator;

    if (!bDischargeRecoilActive || DischargeRecoilStartTime < 0.0)
        return false;
    const UWorld* World = GetWorld();
    if (!World)
        return false;

    const float Elapsed = static_cast<float>(World->GetTimeSeconds() - DischargeRecoilStartTime);
    const float Duration = M16AstralOrrery::DischargeRecoilDuration;
    if (Elapsed < 0.f || Elapsed >= Duration)
        return false;

    const float u = FMath::Clamp(Elapsed / Duration, 0.f, 1.f);
    const float Ads = FMath::Clamp(AdsAlpha, 0.f, 1.f);

    const float CamKick = (u < 0.11f)
        ? (1.f - FMath::Pow(1.f - u / 0.11f, 3.f))
        : FMath::Pow(FMath::Clamp(1.f - (u - 0.11f) / 0.89f, 0.f, 1.f), 2.15f);
    const float CamShudder = FMath::Sin(u * 54.f) * FMath::Exp(-u * 7.4f) * (1.f - u);

    const float PitchDeg = FMath::Lerp(7.4f,  4.6f,  Ads) * CamKick + 0.40f * CamShudder;
    const float YawDeg   = FMath::Lerp(0.95f, 0.42f, Ads) * CamKick;
    const float RollDeg  = FMath::Lerp(-2.8f, -1.6f, Ads) * CamKick + 0.72f * CamShudder;

    OutCamLoc = FVector(FMath::Lerp(-2.5f, -1.45f, Ads) * CamKick, 0.f, FMath::Lerp(0.65f, 0.34f, Ads) * CamKick);
    OutCamRot = FRotator(PitchDeg, YawDeg, RollDeg);
    return true;
}

bool UM16AstralOrreryComponent::EvaluateCoreSwapViewmodel(
    float ElapsedSec, float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const
{
    if (!bLocalCoreSwapActive)
    {
        OutLocOffset = FVector::ZeroVector;
        OutRotOffset = FQuat::Identity;
        return false;
    }
    return M16AstralCoreSwapPresentation::EvaluateViewmodel(
        ElapsedSec, LocalCoreSwapDuration, AdsAlpha, OutLocOffset, OutRotOffset);
}

bool UM16AstralOrreryComponent::EvaluateCoreSwapCamera(
    float ElapsedSec, float AdsAlpha, FVector& OutCamLoc, FRotator& OutCamRot, float& OutCamFOV) const
{
    if (!bLocalCoreSwapActive)
    {
        OutCamLoc = FVector::ZeroVector;
        OutCamRot = FRotator::ZeroRotator;
        OutCamFOV = 0.0f;
        return false;
    }
    return M16AstralCoreSwapPresentation::EvaluateCamera(
        ElapsedSec, LocalCoreSwapDuration, AdsAlpha, OutCamLoc, OutCamRot, OutCamFOV);
}

// ─────────────────────────────────────────────────────────────────────────────
// Client-Only Asset Loading, Gyro Rig Management & Audio/VFX Pooling
// ─────────────────────────────────────────────────────────────────────────────
void UM16AstralOrreryComponent::EnsureRingAssetsLoaded()
{
    if (bRingAssetsAttempted || !ShouldRunPresentation())
        return;
    bRingAssetsAttempted = true;
    OrbCoreMesh       = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::OrbCoreMeshPath);
    Ring1Mesh         = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::Ring1MeshPath);
    Ring2Mesh         = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::Ring2MeshPath);
    Ring3Mesh         = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::Ring3MeshPath);
    TrailInnerMesh    = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::TrailInnerMeshPath);
    TrailMidMesh      = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::TrailMidMeshPath);
    CoreVentPlumeMesh = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::CoreVentPlumeMeshPath);
}

void UM16AstralOrreryComponent::EnsureVFXAndAudioLoaded()
{
    if (bVfxAudioAssetsAttempted || !ShouldRunPresentation())
        return;
    bVfxAudioAssetsAttempted = true;
    PlasmaBeamMesh    = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::PlasmaBeamMeshPath);
    MuzzleChargeMesh  = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::MuzzleChargeMeshPath);
    BlastCoreMesh     = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::BlastCoreMeshPath);
    BlastDomeMesh     = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::BlastDomeMeshPath);
    BlastRingMesh     = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::BlastRingMeshPath);
    BlastArcsMesh     = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::BlastArcsMeshPath);
    BlastScorchMesh   = LoadObject<UStaticMesh>(nullptr, M16AstralOrrery::BlastScorchMeshPath);
    PlasmaExplosionNiagara = LoadObject<UNiagaraSystem>(nullptr, M16AstralOrrery::PlasmaExplosionNiagaraPath);
    CoreSwapAnim      = LoadObject<UAnimSequence>(nullptr, M16AstralOrrery::CoreSwapAnimPath);
    PlasmaAttenuation = LoadObject<USoundAttenuation>(nullptr, M16AstralOrrery::PlasmaAttenuationPath);
    PlasmaConcurrency = LoadObject<USoundConcurrency>(nullptr, M16AstralOrrery::PlasmaConcurrencyPath);
}

void UM16AstralOrreryComponent::EnsureRigBuilt(FM16AstralRingRig& Rig, USkeletalMeshComponent* Host, bool bFirstPerson)
{
    if (!IsValid(Host) || !M16AstralOrrery::InstalledOn(Host))
    {
        Rig.DestroyAll();
        return;
    }

    if (Rig.IsValidFor(Host))
        return;

    Rig.DestroyAll();
    EnsureRingAssetsLoaded();
    AActor* Owner = GetOwner();
    if (!Owner || !Ring1Mesh || !Ring2Mesh || !Ring3Mesh || !TrailInnerMesh || !TrailMidMesh)
        return;

    constexpr float WorldCullCM = 2200.f;
    Rig.HostMesh = Host;
    Rig.bIsFirstPerson = bFirstPerson;
    Rig.StaticCoreSlotIndex = FindMaterialSlotIndex(Host, SlotStarCore);
    if (bFirstPerson)
        AddTickPrerequisiteComponent(Host);

    // Shared detachable Core + 3 Concentric Rings Assembly Root (attached to WPN_root by default, swaps to hand_l during CoreSwap!)
    Rig.CoreAssemblyRoot = NewObject<USceneComponent>(Owner);
    if (bFirstPerson)
        Rig.CoreAssemblyRoot->ComponentTags.AddUnique(M16AstralOrrery::DynamicRingTag);
    Rig.CoreAssemblyRoot->SetupAttachment(Host, SocketWpnRoot);
    Rig.CoreAssemblyRoot->SetRelativeLocation(M16AstralOrrery::CoreCenterInWpnRoot);
    Rig.CoreAssemblyRoot->SetRelativeRotation(FQuat::Identity);
    Rig.CoreAssemblyRoot->SetRelativeScale3D(FVector(M16AstralOrrery::RingAttachScale));
    Rig.CoreAssemblyRoot->RegisterComponent();

    if (OrbCoreMesh)
    {
        Rig.OrbCore = SpawnAssemblySubMesh(Owner, Rig.CoreAssemblyRoot, Host, OrbCoreMesh, bFirstPerson, WorldCullCM);
        if (IsValid(Rig.OrbCore))
        {
            Rig.OrbCore->SetVisibility(false, false); // Hidden during idle while static slot 5 is shown; revealed seamlessly during CoreSwap!
            if (Rig.OrbCore->GetMaterial(0))
                Rig.OrbCoreMID = Rig.OrbCore->CreateDynamicMaterialInstance(0, Rig.OrbCore->GetMaterial(0));
        }
    }

    Rig.Ring1InnerGold   = SpawnAssemblySubMesh(Owner, Rig.CoreAssemblyRoot, Host, Ring1Mesh,      bFirstPerson, WorldCullCM);
    Rig.Ring2MidPlatinum = SpawnAssemblySubMesh(Owner, Rig.CoreAssemblyRoot, Host, Ring2Mesh,      bFirstPerson, WorldCullCM);
    Rig.Ring3OuterHalo   = SpawnAssemblySubMesh(Owner, Rig.CoreAssemblyRoot, Host, Ring3Mesh,      bFirstPerson, WorldCullCM);
    Rig.TrailInner       = SpawnAssemblySubMesh(Owner, Rig.CoreAssemblyRoot, Host, TrailInnerMesh, bFirstPerson, WorldCullCM);
    Rig.TrailMid         = SpawnAssemblySubMesh(Owner, Rig.CoreAssemblyRoot, Host, TrailMidMesh,   bFirstPerson, WorldCullCM);

    if (CoreVentPlumeMesh)
    {
        // Cavity vent plume stays attached to WPN_root inside the diamond cavity when CoreAssemblyRoot is plucked out!
        auto* Vent = NewObject<UStaticMeshComponent>(Owner);
        Vent->SetStaticMesh(CoreVentPlumeMesh);
        Vent->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Vent->SetGenerateOverlapEvents(false);
        Vent->SetCanEverAffectNavigation(false);
        Vent->SetCastShadow(false);
        Vent->bCastDynamicShadow = false;
        Vent->bCastStaticShadow = false;
        Vent->bVisibleInRayTracing = false;
        Vent->bAffectDistanceFieldLighting = false;
        Vent->bAffectDynamicIndirectLighting = false;
        Vent->bReceivesDecals = false;
        Vent->bUseAttachParentBound = false;
        Vent->SetBoundsScale(12.0f);
        Vent->SetOnlyOwnerSee(bFirstPerson ? Host->bOnlyOwnerSee : false);
        Vent->SetOwnerNoSee(bFirstPerson ? false : Host->bOwnerNoSee);
        Vent->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        if (bFirstPerson)
            Vent->ComponentTags.AddUnique(M16AstralOrrery::DynamicRingTag);
        if (!bFirstPerson)
            Vent->LDMaxDrawDistance = WorldCullCM;
        Vent->SetupAttachment(Host, SocketWpnRoot);
        Vent->SetRelativeLocation(M16AstralOrrery::CoreCenterInWpnRoot);
        Vent->SetRelativeRotation(FQuat::Identity);
        Vent->SetRelativeScale3D(FVector(M16AstralOrrery::RingAttachScale));
        Vent->SetVisibility(false, false);
        Vent->RegisterComponent();
        Rig.CoreVentPlume = Vent;
        if (UMaterialInterface* VentMat = LoadObject<UMaterialInterface>(nullptr, M16AstralOrrery::CoreVentPlumeMatPath))
            Rig.CoreVentPlumeMID = Vent->CreateDynamicMaterialInstance(0, VentMat);
        else if (Vent->GetMaterial(0))
            Rig.CoreVentPlumeMID = Vent->CreateDynamicMaterialInstance(0, Vent->GetMaterial(0));
    }

    if (IsValid(Rig.TrailInner) && Rig.TrailInner->GetMaterial(0))
        Rig.TrailInnerMID = Rig.TrailInner->CreateDynamicMaterialInstance(0, Rig.TrailInner->GetMaterial(0));
    if (IsValid(Rig.TrailMid) && Rig.TrailMid->GetMaterial(0))
        Rig.TrailMidMID = Rig.TrailMid->CreateDynamicMaterialInstance(0, Rig.TrailMid->GetMaterial(0));

    Rig.StarCoreMID  = FindSlotMID(Host, SlotStarCore);
    Rig.WaveguideMID = FindSlotMID(Host, SlotWaveguide);
    Rig.BarrelMID    = FindSlotMID(Host, SlotBarrel);
    Rig.ChassisMID   = FindSlotMID(Host, SlotChassis);
    Rig.LastOverdrive = -1.f;
    Rig.LastCharge    = -1.f;
    Rig.LastFlicker   = -1.f;
    Rig.LastSpent     = -1.f;
    Rig.LastAdsDim    = -1.f;
}

void UM16AstralOrreryComponent::ApplyRigPresentation(
    FM16AstralRingRig& Rig,
    float Phase,
    float Overdrive,
    float ChargeAlpha,
    float Flicker,
    float CoreSpent,
    float VentAlpha,
    float AdsDim,
    bool bStallRings,
    bool bHideCoreDuringSwap)
{
    USkeletalMeshComponent* Host = Rig.HostMesh.Get();
    if (!IsValid(Host) || !Rig.IsValidFor(Host))
        return;

    const bool bHostVisible = Host->IsVisible() && !Host->bHiddenInGame;
    const bool bOnlyOwner   = Rig.bIsFirstPerson ? Host->bOnlyOwnerSee : false;
    const bool bOwnerNoSee  = Rig.bIsFirstPerson ? false : Host->bOwnerNoSee;
    const bool bShowAssembly = bHostVisible && !bHideCoreDuringSwap;

    // 2.0 s seamless multi-axis precession (stalls gently to hero posture when detached in hand as spent core!)
    const float ActivePhase = bStallRings ? 0.0f : Phase;
    const float R1TiltX = -28.0f + 180.0f * ActivePhase;
    const float R1TiltY = -58.0f;
    const float R1SpinZ =  14.0f + 360.0f * ActivePhase;

    const float R2TiltX =  16.0f;
    const float R2TiltY =  74.0f - 180.0f * ActivePhase;
    const float R2SpinZ =  22.0f - 180.0f * ActivePhase;

    const float R3TiltX =   8.0f;
    const float R3TiltY =   4.0f + 180.0f * ActivePhase;
    const float R3SpinZ =   0.0f + 180.0f * ActivePhase;

    const float TrailInSpinZ  = 14.0f + 540.0f * ActivePhase;
    const float TrailMidSpinZ = 22.0f - 360.0f * ActivePhase;

    const EFirstPersonPrimitiveType HostFPType = Host->FirstPersonPrimitiveType;
    auto SyncVisAndRot = [&](UStaticMeshComponent* Comp, bool bVis, const FQuat& Rot, bool bApplyRot)
    {
        if (!IsValid(Comp))
            return;
        if (Comp->FirstPersonPrimitiveType != HostFPType)
            Comp->SetFirstPersonPrimitiveType(HostFPType);
        if (Comp->IsVisible() != bVis)
            Comp->SetVisibility(bVis, false);
        if (Comp->bOnlyOwnerSee != bOnlyOwner)
            Comp->SetOnlyOwnerSee(bOnlyOwner);
        if (Comp->bOwnerNoSee != bOwnerNoSee)
            Comp->SetOwnerNoSee(bOwnerNoSee);
        if (bVis && bApplyRot)
            Comp->SetRelativeRotation(Rot, false, nullptr, ETeleportType::TeleportPhysics);
    };

    const bool bShowModularOrb = bShowAssembly && Rig.bStaticCoreHidden;
    SyncVisAndRot(Rig.OrbCore,          bShowModularOrb, FQuat::Identity, false);
    SyncVisAndRot(Rig.Ring1InnerGold,   bShowAssembly,   MakeTiltSpinQuat(R1TiltX, R1TiltY, R1SpinZ), true);
    SyncVisAndRot(Rig.Ring2MidPlatinum, bShowAssembly,   MakeTiltSpinQuat(R2TiltX, R2TiltY, R2SpinZ), true);
    SyncVisAndRot(Rig.Ring3OuterHalo,   bShowAssembly,   MakeTiltSpinQuat(R3TiltX, R3TiltY, R3SpinZ), true);
    const bool bShowTrails = bShowAssembly && (CoreSpent < 0.75f);
    SyncVisAndRot(Rig.TrailInner,       bShowTrails,     MakeTiltSpinQuat(R1TiltX, R1TiltY, TrailInSpinZ), true);
    SyncVisAndRot(Rig.TrailMid,         bShowTrails,     MakeTiltSpinQuat(R2TiltX, R2TiltY, TrailMidSpinZ), true);

    if (IsValid(Rig.CoreVentPlume))
    {
        const bool bShowVent = bHostVisible && (VentAlpha > 0.01f);
        SyncVisAndRot(Rig.CoreVentPlume, bShowVent, FQuat::Identity, false);
        if (bShowVent && IsValid(Rig.CoreVentPlumeMID))
        {
            Rig.CoreVentPlumeMID->SetScalarParameterValue(ParamVentAlpha, VentAlpha);
            Rig.CoreVentPlumeMID->SetScalarParameterValue(ParamCoreSpent, CoreSpent);
        }
    }

    const float EffectiveAds = Rig.bIsFirstPerson ? AdsDim : 1.0f;
    const bool bParamsDirty =
        FMath::Abs(Rig.LastOverdrive - Overdrive) > 0.004f
        || FMath::Abs(Rig.LastCharge - ChargeAlpha) > 0.004f
        || FMath::Abs(Rig.LastFlicker - Flicker) > 0.008f
        || FMath::Abs(Rig.LastSpent - CoreSpent) > 0.004f
        || FMath::Abs(Rig.LastAdsDim - EffectiveAds) > 0.004f;

    if (bParamsDirty)
    {
        Rig.LastOverdrive = Overdrive;
        Rig.LastCharge    = ChargeAlpha;
        Rig.LastFlicker   = Flicker;
        Rig.LastSpent     = CoreSpent;
        Rig.LastAdsDim    = EffectiveAds;

        auto PushCoreParams = [&](UMaterialInstanceDynamic* MID)
        {
            if (!IsValid(MID))
                return;
            MID->SetScalarParameterValue(ParamOverdrive, Overdrive);
            MID->SetScalarParameterValue(ParamChargeAlpha, ChargeAlpha);
            MID->SetScalarParameterValue(ParamChargeFlicker, Flicker);
            MID->SetScalarParameterValue(ParamCoreSpent, CoreSpent);
            MID->SetScalarParameterValue(ParamAdsDim, EffectiveAds);
        };

        PushCoreParams(Rig.StarCoreMID);
        PushCoreParams(Rig.OrbCoreMID);
        PushCoreParams(Rig.WaveguideMID);
        PushCoreParams(Rig.TrailInnerMID);
        PushCoreParams(Rig.TrailMidMID);

        const float BarrelGlow = FMath::Clamp(ChargeAlpha * 1.15f + Overdrive * 0.25f, 0.f, 1.f) * (1.f - CoreSpent * 0.85f);
        if (IsValid(Rig.BarrelMID))
        {
            Rig.BarrelMID->SetScalarParameterValue(ParamBarrelChargeGlow, BarrelGlow);
            Rig.BarrelMID->SetScalarParameterValue(ParamChargeFlicker, Flicker);
        }
        if (IsValid(Rig.ChassisMID))
        {
            Rig.ChassisMID->SetScalarParameterValue(ParamBarrelChargeGlow, BarrelGlow * 0.45f);
            Rig.ChassisMID->SetScalarParameterValue(ParamChargeFlicker, Flicker * 0.65f);
        }
    }
}

void UM16AstralOrreryComponent::EnsureMuzzleVFXComponents(AFPSGAMECharacter* Char)
{
    if (!Char || !ShouldRunPresentation())
        return;

    EnsureVFXAndAudioLoaded();

    if (!IsValid(MuzzleChargeComp) && MuzzleChargeMesh)
    {
        MuzzleChargeComp = NewObject<UStaticMeshComponent>(Char, TEXT("M16AstralMuzzleChargeVFX"));
        MuzzleChargeComp->ComponentTags.AddUnique(TagTransientFX);
        MuzzleChargeComp->SetStaticMesh(MuzzleChargeMesh);
        MuzzleChargeComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        MuzzleChargeComp->SetCastShadow(false);
        MuzzleChargeComp->bReceivesDecals = false;
        MuzzleChargeComp->bVisibleInRayTracing = false;
        MuzzleChargeComp->bAffectDynamicIndirectLighting = false;
        MuzzleChargeComp->bAffectDistanceFieldLighting = false;
        MuzzleChargeComp->SetCullDistance(6500.f);
        MuzzleChargeComp->SetUsingAbsoluteLocation(true);
        MuzzleChargeComp->SetUsingAbsoluteRotation(true);
        MuzzleChargeComp->SetUsingAbsoluteScale(true);
        MuzzleChargeComp->SetVisibility(false);
        MuzzleChargeComp->SetupAttachment(Char->GetRootComponent());
        MuzzleChargeComp->RegisterComponent();

        UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, M16AstralOrrery::MuzzleChargeMatPath);
        if (!Mat)
            Mat = MuzzleChargeComp->GetMaterial(0);
        if (Mat)
            MuzzleChargeMID = MuzzleChargeComp->CreateDynamicMaterialInstance(0, Mat);
    }

    if (!IsValid(ChargeMuzzleLight))
    {
        ChargeMuzzleLight = NewObject<UPointLightComponent>(Char, TEXT("M16AstralChargeMuzzleLight"));
        ChargeMuzzleLight->ComponentTags.AddUnique(TagTransientFX);
        ChargeMuzzleLight->SetCastShadows(false);
        ChargeMuzzleLight->bAffectTranslucentLighting = false;
        ChargeMuzzleLight->SetAffectGlobalIllumination(false);
        ChargeMuzzleLight->SetAffectReflection(false);
        ChargeMuzzleLight->SetVolumetricScatteringIntensity(0.f);
        ChargeMuzzleLight->MaxDrawDistance = 5500.f;
        ChargeMuzzleLight->MaxDistanceFadeRange = 1200.f;
        ChargeMuzzleLight->SetIntensityUnits(ELightUnits::Lumens);
        ChargeMuzzleLight->SetLightColor(FLinearColor(0.08f, 0.68f, 1.0f));
        ChargeMuzzleLight->SetAttenuationRadius(190.f);
        ChargeMuzzleLight->SetSourceRadius(3.5f);
        ChargeMuzzleLight->SetIntensity(0.f);
        ChargeMuzzleLight->SetUsingAbsoluteLocation(true);
        ChargeMuzzleLight->SetVisibility(false);
        ChargeMuzzleLight->SetupAttachment(Char->GetRootComponent());
        ChargeMuzzleLight->RegisterComponent();
    }
}

void UM16AstralOrreryComponent::StopChargeStageAudio(float FadeOutSec)
{
    for (int32 i = 0; i < 3; ++i)
    {
        if (IsValid(ChargeStageAudio[i]) && ChargeStageAudio[i]->IsPlaying())
        {
            if (FadeOutSec > 0.001f)
                ChargeStageAudio[i]->FadeOut(FadeOutSec, 0.0f);
            else
                ChargeStageAudio[i]->Stop();
        }
    }
    ChargeAudioStagePlayed = 0;
}

void UM16AstralOrreryComponent::UpdateChargeStageAudio(
    AFPSGAMECharacter* Char,
    float ChargeAlpha,
    const FVector& MuzzleLoc,
    bool bHaveMuzzle)
{
    if (!Char || !ShouldRunPresentation())
        return;

    const bool bLocal = Char->IsLocallyControlled();
    const bool bActiveCharge = bLocal
        ? (bLocalChargingPlasma && ChargeAlpha >= 0.f)
        : (bChargingPlasma && bHaveMuzzle && ChargeAlpha > 0.001f);

    if (!bActiveCharge)
    {
        if (ChargeAudioStagePlayed > 0)
            StopChargeStageAudio(0.06f);
        return;
    }

    EnsureVFXAndAudioLoaded();
    const float ElapsedSec = FMath::Clamp(ChargeAlpha, 0.f, 1.f) * M16AstralOrrery::PlasmaChargeDuration;

    static const TCHAR* LocalPaths[3] = {
        M16AstralOrrery::ChargeStartSoundPath,
        M16AstralOrrery::ChargeMidSoundPath,
        M16AstralOrrery::ChargeEndSoundPath,
    };
    static const TCHAR* Remote3DPaths[3] = {
        M16AstralOrrery::ChargeStart3DSoundPath,
        M16AstralOrrery::ChargeMid3DSoundPath,
        M16AstralOrrery::ChargeEnd3DSoundPath,
    };
    static constexpr float TriggerSec[3] = {
        0.0f,
        M16AstralOrrery::ChargeMidTriggerSec,
        M16AstralOrrery::ChargeEndTriggerSec,
    };
    static constexpr float LocalVol[3]  = { 0.80f, 0.84f, 0.92f };
    static constexpr float RemoteVol[3] = { 0.70f, 0.74f, 0.82f };

    if (!bLocal && bHaveMuzzle)
    {
        for (int32 i = 0; i < 3; ++i)
        {
            if (IsValid(ChargeStageAudio[i]) && ChargeStageAudio[i]->IsPlaying())
                ChargeStageAudio[i]->SetWorldLocation(MuzzleLoc);
        }
    }

    for (int32 Stage = 0; Stage < 3; ++Stage)
    {
        const uint8 Desired = static_cast<uint8>(Stage + 1);
        if (ChargeAudioStagePlayed >= Desired || ElapsedSec + 1e-4f < TriggerSec[Stage])
            continue;

        auto* StageSound = LoadObject<USoundBase>(nullptr, bLocal ? LocalPaths[Stage] : Remote3DPaths[Stage]);
        if (!StageSound)
        {
            ChargeAudioStagePlayed = Desired;
            continue;
        }

        if (!IsValid(ChargeStageAudio[Stage]))
        {
            const FName CompName(*FString::Printf(TEXT("M16AstralChargeStageAudio_%d"), Stage));
            ChargeStageAudio[Stage] = NewObject<UAudioComponent>(Char, CompName);
            ChargeStageAudio[Stage]->bAutoDestroy = false;
            ChargeStageAudio[Stage]->bAllowSpatialization = !bLocal;
            ChargeStageAudio[Stage]->bIsUISound = bLocal;
            ChargeStageAudio[Stage]->SetUsingAbsoluteLocation(!bLocal);
            if (!bLocal && PlasmaAttenuation)
                ChargeStageAudio[Stage]->AttenuationSettings = PlasmaAttenuation;
            ChargeStageAudio[Stage]->SetupAttachment(Char->GetRootComponent());
            ChargeStageAudio[Stage]->RegisterComponent();
        }
        else if (bChargeAudioWasLocal != bLocal)
        {
            ChargeStageAudio[Stage]->bAllowSpatialization = !bLocal;
            ChargeStageAudio[Stage]->bIsUISound = bLocal;
            ChargeStageAudio[Stage]->SetUsingAbsoluteLocation(!bLocal);
            if (!bLocal && PlasmaAttenuation)
                ChargeStageAudio[Stage]->AttenuationSettings = PlasmaAttenuation;
        }

        UAudioComponent* AC = ChargeStageAudio[Stage];
        if (!bLocal && bHaveMuzzle)
            AC->SetWorldLocation(MuzzleLoc);
        AC->SetSound(StageSound);
        AC->SetVolumeMultiplier(bLocal ? LocalVol[Stage] : RemoteVol[Stage]);
        AC->SetPitchMultiplier(1.0f);
        const float StartOffset = FMath::Max(0.f, ElapsedSec - TriggerSec[Stage]);
        AC->Play(StartOffset < 0.25f ? StartOffset : 0.f);
        ChargeAudioStagePlayed = Desired;
        bChargeAudioWasLocal = bLocal;
    }
}

void UM16AstralOrreryComponent::UpdateMuzzleChargeVFXAndLight(
    AFPSGAMECharacter* Char,
    float DeltaTime,
    float ChargeAlpha,
    float Flicker,
    float AdsAlpha)
{
    if (!Char || !ShouldRunPresentation())
        return;

    const bool bLocal = Char->IsLocallyControlled();
    const bool bActiveHoldAudio = bLocal ? bLocalChargingPlasma : bChargingPlasma;
    const bool bNeedUpdate = bActiveHoldAudio || (ChargeAlpha > 0.005f) || bMuzzleBurstActive || (MuzzleFlashLightAlpha > 0.005f);
    if (!bNeedUpdate)
    {
        if (IsValid(MuzzleChargeComp) && MuzzleChargeComp->IsVisible())
            MuzzleChargeComp->SetVisibility(false, false);
        if (IsValid(ChargeMuzzleLight) && ChargeMuzzleLight->IsVisible())
        {
            ChargeMuzzleLight->SetIntensity(0.f);
            ChargeMuzzleLight->SetVisibility(false, false);
        }
        if (ChargeAudioStagePlayed > 0)
            StopChargeStageAudio(0.06f);
        return;
    }

    EnsureMuzzleVFXComponents(Char);

    FTransform MuzzleXf = FTransform::Identity;
    bool bHaveMuzzle = false;
    EFirstPersonPrimitiveType FPType = EFirstPersonPrimitiveType::None;
    if (bLocal && Char->bInventoryWeaponReady && IsValid(Char->AKMViewmodel) && M16AstralOrrery::InstalledOn(Char->AKMViewmodel))
    {
        MuzzleXf = Char->GetEffectiveMuzzleTransform(true);
        const auto* Body = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
        const bool bLocal3P = Body && Body->IsThirdPersonViewEnabled();
        FPType = bLocal3P ? EFirstPersonPrimitiveType::None : Char->AKMViewmodel->FirstPersonPrimitiveType;
        bHaveMuzzle = true;
    }
    else
    {
        for (const FM16AstralRingRig& Rig : WorldWeaponRigs)
        {
            if (const USkeletalMeshComponent* WM = Rig.HostMesh.Get(); IsValid(WM))
            {
                MuzzleXf = ResolveWorldMuzzleTransform(WM);
                bHaveMuzzle = true;
                break;
            }
        }
    }

    UpdateChargeStageAudio(Char, ChargeAlpha, MuzzleXf.GetLocation(), bHaveMuzzle);

    // Muzzle charge ionization petals & singularity burst flare
    float BurstAlpha = 0.f;
    if (bMuzzleBurstActive)
    {
        MuzzleBurstElapsed += DeltaTime;
        const float P = FMath::Clamp(MuzzleBurstElapsed / M16AstralOrrery::MuzzleBurstDuration, 0.f, 1.f);
        if (MuzzleBurstElapsed >= M16AstralOrrery::MuzzleBurstDuration)
        {
            bMuzzleBurstActive = false;
            BurstAlpha = 0.f;
        }
        else
        {
            BurstAlpha = FMath::Pow(1.f - P, 1.55f);
        }
    }

    if (IsValid(MuzzleChargeComp))
    {
        const bool bShowMuzzleVFX = bHaveMuzzle && (ChargeAlpha > 0.01f || BurstAlpha > 0.01f);
        if (bShowMuzzleVFX)
        {
            const float ScaleBase = bLocal ? FMath::Lerp(1.00f, 0.68f, AdsAlpha) : 1.18f;
            const float ScaleDyn = ScaleBase * (0.85f + 0.25f * ChargeAlpha + 0.45f * BurstAlpha);
            MuzzleChargeComp->SetFirstPersonPrimitiveType(FPType);
            MuzzleChargeComp->SetWorldLocationAndRotation(MuzzleXf.GetLocation(), MuzzleXf.GetRotation());
            MuzzleChargeComp->SetWorldScale3D(FVector(ScaleDyn));
            if (IsValid(MuzzleChargeMID))
            {
                MuzzleChargeMID->SetScalarParameterValue(ParamChargeAlpha, ChargeAlpha);
                MuzzleChargeMID->SetScalarParameterValue(ParamBurstAlpha, BurstAlpha);
                MuzzleChargeMID->SetScalarParameterValue(ParamFlicker, Flicker);
                MuzzleChargeMID->SetScalarParameterValue(ParamAdsDim, bLocal ? FMath::Lerp(1.0f, 0.40f, AdsAlpha) : 1.0f);
            }
            if (!MuzzleChargeComp->IsVisible())
                MuzzleChargeComp->SetVisibility(true, false);
        }
        else if (MuzzleChargeComp->IsVisible())
        {
            MuzzleChargeComp->SetVisibility(false, false);
        }
    }

    // Transient non-shadow-casting sapphire muzzle charge / burst point light (UE lighting k ~ 6.8 tight falloff)
    MuzzleFlashLightAlpha = FMath::Max(0.f, MuzzleFlashLightAlpha - DeltaTime * 5.2f);
    if (IsValid(ChargeMuzzleLight))
    {
        const float FlickerWave = 1.0f + Flicker * 0.48f * FMath::Sin(static_cast<float>(GetWorld()->GetTimeSeconds()) * 58.f);
        const float ChargeLumens = ChargeAlpha > 0.005f ? (38.f * FMath::Pow(ChargeAlpha, 1.35f) * FlickerWave) : 0.f;
        const float BurstLumens  = MuzzleFlashLightAlpha > 0.005f ? (150.f * FMath::Square(MuzzleFlashLightAlpha)) : 0.f;
        const float TotalLumens  = FMath::Max(ChargeLumens, BurstLumens);
        if (bHaveMuzzle && TotalLumens > 0.3f)
        {
            const FVector LightPos = MuzzleXf.GetLocation() + MuzzleXf.GetRotation().GetAxisX() * 9.f;
            ChargeMuzzleLight->SetWorldLocation(LightPos);
            ChargeMuzzleLight->SetIntensity(TotalLumens);
            ChargeMuzzleLight->SetAttenuationRadius(BurstLumens > ChargeLumens ? 260.f : 185.f);
            if (!ChargeMuzzleLight->IsVisible())
                ChargeMuzzleLight->SetVisibility(true, false);
        }
        else if (ChargeMuzzleLight->IsVisible())
        {
            ChargeMuzzleLight->SetIntensity(0.f);
            ChargeMuzzleLight->SetVisibility(false, false);
        }
    }
}

void UM16AstralOrreryComponent::HideTransientVFX()
{
    bMuzzleBurstActive = false;
    MuzzleBurstElapsed = 0.f;
    MuzzleFlashLightAlpha = 0.f;
    StopChargeStageAudio(0.0f);
    if (IsValid(MuzzleChargeComp))
        MuzzleChargeComp->SetVisibility(false, false);
    if (IsValid(ChargeMuzzleLight))
    {
        ChargeMuzzleLight->SetIntensity(0.f);
        ChargeMuzzleLight->SetVisibility(false, false);
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Pooled 7-Layer 3A Blue Plasma Beam & Energy Explosion VFX
// ─────────────────────────────────────────────────────────────────────────────
void UM16AstralOrreryComponent::SpawnPlasmaBeamAndExplosionClient(
    FVector BeamStart,
    const FVector& ImpactPoint,
    const FVector& ImpactNormal,
    bool bHasBlast,
    bool bHitHardSurface,
    bool bFirstPersonOrigin)
{
    if (!ShouldRunPresentation())
        return;

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    UWorld* World = GetWorld();
    if (!Char || !Char->GetRootComponent() || !World)
        return;

    EnsureVFXAndAudioLoaded();

    // 1P viewmodel projection alignment so the plasma beam exits the rendered 1P square muzzle dead-on!
    if (bFirstPersonOrigin)
    {
        const auto* PC = Cast<APlayerController>(Char->GetController());
        const auto* Viewer = PC ? PC->PlayerCameraManager.Get() : nullptr;
        const auto* Body = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
        if (Viewer && IsValid(Char->AKMViewmodel)
            && Char->AKMViewmodel->FirstPersonPrimitiveType == EFirstPersonPrimitiveType::FirstPerson
            && !(Body && Body->IsThirdPersonViewEnabled()))
        {
            const auto& View = Viewer->GetCameraCacheView();
            if (View.bUseFirstPersonParameters)
                BeamStart = View.TransformWorldToFirstPerson(BeamStart, true);
        }
    }

    const FVector Span = ImpactPoint - BeamStart;
    const double RawLenCM = Span.Size();
    const bool bValidBeam = FMath::IsFinite(RawLenCM) && RawLenCM >= 12.0;
    const float ClampedLenCM = bValidBeam ? static_cast<float>(FMath::Min(RawLenCM, 22000.0)) : 100.f;
    const FVector BeamDir = bValidBeam ? (Span / RawLenCM) : Char->GetActorForwardVector();
    const FVector SafeNormal = ImpactNormal.IsNearlyZero() ? -BeamDir : ImpactNormal.GetSafeNormal();

    // Acquire bounded pool slot (3 max simultaneous detonations, zero GC churn)
    int32 SlotIdx = INDEX_NONE;
    for (int32 i = 0; i < PlasmaBlastPool.Num(); ++i)
    {
        if (!PlasmaBlastPool[i].bActive)
        {
            SlotIdx = i;
            break;
        }
    }
    if (SlotIdx == INDEX_NONE && PlasmaBlastPool.Num() < MaxPlasmaBlastSlots)
        SlotIdx = PlasmaBlastPool.AddDefaulted();
    if (SlotIdx == INDEX_NONE)
    {
        float Oldest = -1.f;
        for (int32 i = 0; i < PlasmaBlastPool.Num(); ++i)
        {
            if (PlasmaBlastPool[i].Age > Oldest)
            {
                Oldest = PlasmaBlastPool[i].Age;
                SlotIdx = i;
            }
        }
    }
    if (SlotIdx == INDEX_NONE)
        return;

    FM16AstralPlasmaBlastSlot& Slot = PlasmaBlastPool[SlotIdx];
    if (!IsValid(Slot.Root))
    {
        Slot.Root = NewObject<USceneComponent>(Char);
        Slot.Root->ComponentTags.AddUnique(TagTransientFX);
        Slot.Root->SetupAttachment(Char->GetRootComponent());
        Slot.Root->RegisterComponent();

        constexpr float BeamCullCM = 20000.f;
        constexpr float BlastCullCM = 14000.f;
        Slot.BeamMesh   = SpawnTransientBlastLayer(Char, Slot.Root, PlasmaBeamMesh,  M16AstralOrrery::PlasmaBeamMatPath,  Slot.BeamMID,   BeamCullCM);
        Slot.CoreMesh   = SpawnTransientBlastLayer(Char, Slot.Root, BlastCoreMesh,   M16AstralOrrery::BlastCoreMatPath,   Slot.CoreMID,   BlastCullCM);
        Slot.DomeMesh   = SpawnTransientBlastLayer(Char, Slot.Root, BlastDomeMesh,   M16AstralOrrery::BlastDomeMatPath,   Slot.DomeMID,   BlastCullCM);
        Slot.RingMesh   = SpawnTransientBlastLayer(Char, Slot.Root, BlastRingMesh,   M16AstralOrrery::BlastRingMatPath,   Slot.RingMID,   BlastCullCM);
        Slot.ArcsMesh   = SpawnTransientBlastLayer(Char, Slot.Root, BlastArcsMesh,   M16AstralOrrery::BlastArcsMatPath,   Slot.ArcsMID,   BlastCullCM);
        Slot.ScorchMesh = SpawnTransientBlastLayer(Char, Slot.Root, BlastScorchMesh, M16AstralOrrery::BlastScorchMatPath, Slot.ScorchMID, BlastCullCM);

        if (PlasmaExplosionNiagara)
        {
            Slot.ExplosionNiagara = NewObject<UNiagaraComponent>(Char);
            Slot.ExplosionNiagara->ComponentTags.AddUnique(TagTransientFX);
            Slot.ExplosionNiagara->SetAsset(PlasmaExplosionNiagara);
            Slot.ExplosionNiagara->SetAutoActivate(false);
            Slot.ExplosionNiagara->SetAutoDestroy(false);
            Slot.ExplosionNiagara->SetCastShadow(false);
            Slot.ExplosionNiagara->bCastDynamicShadow = false;
            Slot.ExplosionNiagara->bCastStaticShadow = false;
            Slot.ExplosionNiagara->bVisibleInRayTracing = false;
            Slot.ExplosionNiagara->SetCullDistance(BlastCullCM);
            Slot.ExplosionNiagara->SetUsingAbsoluteLocation(true);
            Slot.ExplosionNiagara->SetUsingAbsoluteRotation(true);
            Slot.ExplosionNiagara->SetUsingAbsoluteScale(true);
            Slot.ExplosionNiagara->SetVisibility(false, false);
            Slot.ExplosionNiagara->SetupAttachment(Slot.Root);
            Slot.ExplosionNiagara->RegisterComponent();
        }

        Slot.FlashLight = NewObject<UPointLightComponent>(Char);
        Slot.FlashLight->ComponentTags.AddUnique(TagTransientFX);
        Slot.FlashLight->SetCastShadows(false);
        Slot.FlashLight->bAffectTranslucentLighting = false;
        Slot.FlashLight->SetAffectGlobalIllumination(false);
        Slot.FlashLight->SetAffectReflection(false);
        Slot.FlashLight->SetVolumetricScatteringIntensity(0.f);
        Slot.FlashLight->MaxDrawDistance = 14000.f;
        Slot.FlashLight->MaxDistanceFadeRange = 2000.f;
        Slot.FlashLight->SetIntensityUnits(ELightUnits::Lumens);
        Slot.FlashLight->SetLightColor(FLinearColor(0.08f, 0.72f, 1.0f));
        Slot.FlashLight->SetAttenuationRadius(640.f);
        Slot.FlashLight->SetSourceRadius(12.f);
        Slot.FlashLight->SetIntensity(0.f);
        Slot.FlashLight->SetUsingAbsoluteLocation(true);
        Slot.FlashLight->SetVisibility(false);
        Slot.FlashLight->SetupAttachment(Slot.Root);
        Slot.FlashLight->RegisterComponent();
    }

    Slot.bActive = true;
    Slot.bHasBlast = bHasBlast;
    Slot.bFirstPersonOrigin = bFirstPersonOrigin;
    Slot.Age = 0.f;
    Slot.BeamLengthM = FMath::Max(0.35f, ClampedLenCM * 0.01f);

    const float AdsAlpha = (bFirstPersonOrigin && Char->IsLocallyControlled())
        ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f)
        : 0.f;

    // Layer 1: Coaxial + Helical Sapphire Plasma Cannon Beam
    if (IsValid(Slot.BeamMesh) && bValidBeam)
    {
        const FQuat BeamRot = FRotationMatrix::MakeFromX(BeamDir).ToQuat();
        Slot.BeamMesh->SetWorldLocationAndRotation(BeamStart, BeamRot);
        Slot.BeamMesh->SetWorldScale3D(FVector(ClampedLenCM * 0.01f, 1.10f, 1.10f));
        Slot.BeamMesh->SetVisibility(true, false);
        if (IsValid(Slot.BeamMID))
        {
            Slot.BeamMID->SetScalarParameterValue(ParamBeamAge, 0.f);
            Slot.BeamMID->SetScalarParameterValue(ParamBeamLengthM, Slot.BeamLengthM);
            Slot.BeamMID->SetScalarParameterValue(ParamAdsDim, bFirstPersonOrigin ? FMath::Lerp(1.0f, 0.72f, AdsAlpha) : 1.0f);
        }
    }

    // Layers 2-8: V2 True 3A Physical/Volumetric Blue Plasma Detonation (Dark Implosion -> Pyroclastic Dark-Obsidian Smoke + Sapphire Veins + Niagara Sparks/Shards/Smoke + Refractive Wave + Charred Crater!)
    if (bHasBlast)
    {
        const FVector BlastCenter = ImpactPoint + SafeNormal * 12.f;
        const float RandYaw = FMath::FRandRange(0.f, 360.f);
        const FQuat NormalAlign = FRotationMatrix::MakeFromZ(SafeNormal).ToQuat()
            * FQuat(FVector::UpVector, FMath::DegreesToRadians(RandYaw));
        const FQuat Rand3DRot = FRotator(FMath::FRandRange(-18.f, 18.f), RandYaw, FMath::FRandRange(-18.f, 18.f)).Quaternion();

        Slot.BlastOrigin = BlastCenter;
        Slot.BlastNormal = SafeNormal;
        Slot.BlastYawDeg = RandYaw;

        if (IsValid(Slot.CoreMesh))
        {
            Slot.CoreMesh->SetWorldLocationAndRotation(BlastCenter, Rand3DRot);
            Slot.CoreMesh->SetWorldScale3D(FVector(1.55f));
            Slot.CoreMesh->SetVisibility(true, false);
        }
        if (IsValid(Slot.DomeMesh))
        {
            // Volumetric Multi-Lobe Pyroclastic Cloud Cluster aligned to impact normal (erupts after 55ms implosion beat!)
            Slot.DomeMesh->SetWorldLocationAndRotation(ImpactPoint + SafeNormal * 8.f, NormalAlign);
            Slot.DomeMesh->SetWorldScale3D(FVector(0.45f));
            Slot.DomeMesh->SetVisibility(false, false);
        }
        if (IsValid(Slot.RingMesh))
        {
            // Supersonic Refractive Air-Compression Shockwave Shell (whips outward right after 55ms implosion!)
            Slot.RingMesh->SetWorldLocationAndRotation(ImpactPoint + SafeNormal * 6.f, NormalAlign);
            Slot.RingMesh->SetWorldScale3D(FVector(0.42f));
            Slot.RingMesh->SetVisibility(false, false);
        }
        if (IsValid(Slot.ArcsMesh))
        {
            Slot.ArcsMesh->SetWorldLocationAndRotation(BlastCenter, Rand3DRot);
            Slot.ArcsMesh->SetWorldScale3D(FVector(0.60f));
            Slot.ArcsMesh->SetVisibility(false, false);
        }

        // Physical Dark Charred Burn Crater + Cooling Molten Sapphire Fractures
        if (IsValid(Slot.ScorchMesh))
        {
            FVector ScorchPos = ImpactPoint + SafeNormal * 1.6f;
            FQuat ScorchRot = NormalAlign;
            bool bPlaceScorch = bHitHardSurface;
            if (!bHitHardSurface)
            {
                FHitResult FloorHit;
                FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(M16AstralBlastScorchFloor), false, Char);
                if (World->LineTraceSingleByChannel(FloorHit, ImpactPoint + FVector(0.f, 0.f, 24.f), ImpactPoint - FVector(0.f, 0.f, 240.f), ECC_WorldStatic, FloorQ))
                {
                    ScorchPos = FloorHit.ImpactPoint + FloorHit.ImpactNormal * 2.0f;
                    ScorchRot = FRotationMatrix::MakeFromZ(FloorHit.ImpactNormal.GetSafeNormal()).ToQuat()
                        * FQuat(FVector::UpVector, FMath::DegreesToRadians(RandYaw));
                    bPlaceScorch = true;
                }
            }
            if (bPlaceScorch)
            {
                Slot.ScorchMesh->SetWorldLocationAndRotation(ScorchPos, ScorchRot);
                Slot.ScorchMesh->SetWorldScale3D(FVector(0.75f));
                Slot.ScorchMesh->SetVisibility(true, false);
            }
            else
            {
                Slot.ScorchMesh->SetVisibility(false, false);
            }
        }

        // Trigger Pooled 4-Emitter UE 5.8 Niagara System (Dark Pyroclastic Smoke + Ballistic Ion Sparks + Plasma Shards + Ground Shock Dust!)
        if (!IsValid(Slot.ExplosionNiagara) && PlasmaExplosionNiagara)
        {
            Slot.ExplosionNiagara = NewObject<UNiagaraComponent>(Char);
            Slot.ExplosionNiagara->ComponentTags.AddUnique(TagTransientFX);
            Slot.ExplosionNiagara->SetAsset(PlasmaExplosionNiagara);
            Slot.ExplosionNiagara->SetAutoActivate(false);
            Slot.ExplosionNiagara->SetAutoDestroy(false);
            Slot.ExplosionNiagara->SetCastShadow(false);
            Slot.ExplosionNiagara->bVisibleInRayTracing = false;
            Slot.ExplosionNiagara->SetCullDistance(14000.f);
            Slot.ExplosionNiagara->SetUsingAbsoluteLocation(true);
            Slot.ExplosionNiagara->SetUsingAbsoluteRotation(true);
            Slot.ExplosionNiagara->SetUsingAbsoluteScale(true);
            Slot.ExplosionNiagara->SetupAttachment(Slot.Root);
            Slot.ExplosionNiagara->RegisterComponent();
        }
        if (IsValid(Slot.ExplosionNiagara))
        {
            Slot.ExplosionNiagara->SetWorldLocationAndRotation(ImpactPoint + SafeNormal * 10.f, NormalAlign);
            Slot.ExplosionNiagara->SetWorldScale3D(FVector::OneVector);
            Slot.ExplosionNiagara->SetVisibility(true, false);
            Slot.ExplosionNiagara->ReinitializeSystem();
            Slot.ExplosionNiagara->Activate(true);
        }

        if (IsValid(Slot.FlashLight))
        {
            Slot.FlashLight->SetWorldLocation(ImpactPoint + SafeNormal * 38.f);
            Slot.FlashLight->SetIntensity(35.f);
            Slot.FlashLight->SetVisibility(true, false);
        }

        // Spatial 3D Seismic Plasma Explosion SFX at impact point (plus subtle 2D confirmation tail for long-range local shots!)
        if (auto* Blast3D = LoadObject<USoundBase>(nullptr, M16AstralOrrery::PlasmaBlast3DSoundPath))
        {
            UGameplayStatics::PlaySoundAtLocation(
                this, Blast3D, BlastCenter, 0.98f, FMath::FRandRange(0.97f, 1.03f), 0.0f, PlasmaAttenuation, PlasmaConcurrency);
        }
        if (bFirstPersonOrigin && ClampedLenCM > 2200.f)
        {
            if (auto* Blast2D = LoadObject<USoundBase>(nullptr, M16AstralOrrery::PlasmaBlastSoundPath))
            {
                UGameplayStatics::PlaySound2D(Char, Blast2D, 0.28f, 1.0f, 0.0f, PlasmaConcurrency, Char);
            }
        }
    }
    else
    {
        if (IsValid(Slot.CoreMesh))   Slot.CoreMesh->SetVisibility(false, false);
        if (IsValid(Slot.DomeMesh))   Slot.DomeMesh->SetVisibility(false, false);
        if (IsValid(Slot.RingMesh))   Slot.RingMesh->SetVisibility(false, false);
        if (IsValid(Slot.ArcsMesh))   Slot.ArcsMesh->SetVisibility(false, false);
        if (IsValid(Slot.ScorchMesh)) Slot.ScorchMesh->SetVisibility(false, false);
        if (IsValid(Slot.ExplosionNiagara))
        {
            Slot.ExplosionNiagara->DeactivateImmediate();
            Slot.ExplosionNiagara->SetVisibility(false, false);
        }
        if (IsValid(Slot.FlashLight))
        {
            Slot.FlashLight->SetIntensity(0.f);
            Slot.FlashLight->SetVisibility(false, false);
        }
    }

    UpdatePlasmaBlasts(0.f, AdsAlpha);
    WakePresentationTick();
}

void UM16AstralOrreryComponent::UpdatePlasmaBlasts(float DeltaTime, float AdsAlpha)
{
    for (FM16AstralPlasmaBlastSlot& Slot : PlasmaBlastPool)
    {
        if (!Slot.bActive)
            continue;

        Slot.Age += DeltaTime;
        const float MaxDur = Slot.bHasBlast ? M16AstralOrrery::PlasmaBlastTotalDuration : M16AstralOrrery::PlasmaBeamTotalDuration;
        if (Slot.Age >= MaxDur)
        {
            Slot.HideAll();
            continue;
        }

        // Layer 1: Beam dissipation over 1.25 s
        if (IsValid(Slot.BeamMesh))
        {
            const float BeamU = FMath::Clamp(Slot.Age / M16AstralOrrery::PlasmaBeamTotalDuration, 0.f, 1.f);
            if (BeamU >= 1.f)
            {
                if (Slot.BeamMesh->IsVisible())
                    Slot.BeamMesh->SetVisibility(false, false);
            }
            else if (IsValid(Slot.BeamMID))
            {
                Slot.BeamMID->SetScalarParameterValue(ParamBeamAge, BeamU);
                Slot.BeamMID->SetScalarParameterValue(ParamAdsDim, Slot.bFirstPersonOrigin ? FMath::Lerp(1.0f, 0.72f, AdsAlpha) : 1.0f);
            }
        }

        if (!Slot.bHasBlast)
            continue;

        const float BlastU = FMath::Clamp(Slot.Age / M16AstralOrrery::PlasmaBlastTotalDuration, 0.f, 1.f);
        const float BlastRScale = M16AstralOrrery::PlasmaBlastRadiusCM * 0.01f; // 3.80 for 3.8 m radius (meshes authored R=100 cm)
        constexpr float ImplosionEndSec = 0.065f; // 65 ms dark singularity collapse before explosive eruption!

        // Layer 2: Phase-0 Dark Singularity Implosion (0..65ms) -> Displaced Jagged Inner Plasma Fireball (65..620ms)
        if (IsValid(Slot.CoreMesh))
        {
            const float CoreU = FMath::Clamp(Slot.Age / 0.62f, 0.f, 1.f);
            if (CoreU >= 1.f)
            {
                if (Slot.CoreMesh->IsVisible())
                    Slot.CoreMesh->SetVisibility(false, false);
            }
            else
            {
                if (!Slot.CoreMesh->IsVisible())
                    Slot.CoreMesh->SetVisibility(true, false);
                float S = 0.30f;
                if (Slot.Age < ImplosionEndSec)
                {
                    const float ImpU = FMath::Clamp(Slot.Age / ImplosionEndSec, 0.f, 1.f);
                    // Rapid gravitic collapse inward (1.45 -> 0.28) creating dramatic dark-to-bright punch!
                    S = FMath::Lerp(1.45f, 0.28f, ImpU * ImpU);
                }
                else
                {
                    const float BurstU = FMath::Clamp((Slot.Age - ImplosionEndSec) / (0.62f - ImplosionEndSec), 0.f, 1.f);
                    S = FMath::Lerp(0.32f, BlastRScale * 0.56f, EaseOutCubic(BurstU));
                }
                Slot.CoreMesh->SetWorldScale3D(FVector(S));
                if (IsValid(Slot.CoreMID))
                {
                    Slot.CoreMID->SetScalarParameterValue(ParamBlastAge, CoreU);
                    Slot.CoreMID->SetScalarParameterValue(ParamIntensity, 1.10f);
                }
            }
        }

        // Layer 3: Sculpted Multi-Lobe Dark Obsidian-Indigo Pyroclastic Smoke + Internal Sapphire Plasma Veins
        if (IsValid(Slot.DomeMesh))
        {
            const float SmokeAge = Slot.Age - (ImplosionEndSec - 0.010f);
            const float SmokeDur = 1.65f;
            if (SmokeAge < 0.f || SmokeAge >= SmokeDur)
            {
                if (Slot.DomeMesh->IsVisible())
                    Slot.DomeMesh->SetVisibility(false, false);
            }
            else
            {
                if (!Slot.DomeMesh->IsVisible())
                    Slot.DomeMesh->SetVisibility(true, false);
                const float DomeU = FMath::Clamp(SmokeAge / SmokeDur, 0.f, 1.f);
                const float Grow = FMath::Pow(EaseOutCubic(DomeU), 0.68f);
                const float SXY = FMath::Lerp(0.45f, BlastRScale * 0.94f, Grow);
                const float SZ  = FMath::Lerp(0.42f, BlastRScale * 0.88f, Grow) * (1.f + 0.20f * DomeU);
                // Subtle convective upward drift along surface normal / world up as dark plasma smoke billows!
                const FVector RiseVec = (Slot.BlastNormal * 0.60f + FVector::UpVector * 0.40f).GetSafeNormal();
                const FVector Pos = Slot.BlastOrigin + RiseVec * (72.f * DomeU);
                const FQuat Rot = FRotationMatrix::MakeFromZ(Slot.BlastNormal).ToQuat()
                    * FQuat(FVector::UpVector, FMath::DegreesToRadians(Slot.BlastYawDeg + 22.f * DomeU));
                Slot.DomeMesh->SetWorldLocationAndRotation(Pos, Rot);
                Slot.DomeMesh->SetWorldScale3D(FVector(SXY, SXY, SZ));
                if (IsValid(Slot.DomeMID))
                {
                    Slot.DomeMID->SetScalarParameterValue(ParamBlastAge, DomeU);
                    Slot.DomeMID->SetScalarParameterValue(ParamIntensity, 1.05f);
                }
            }
        }

        // Layer 4: Supersonic Refractive Air-Compression Distortion Shockwave (fast 0.30s optical warp!)
        if (IsValid(Slot.RingMesh))
        {
            const float WaveAge = Slot.Age - ImplosionEndSec;
            const float WaveDur = 0.30f;
            if (WaveAge < 0.f || WaveAge >= WaveDur)
            {
                if (Slot.RingMesh->IsVisible())
                    Slot.RingMesh->SetVisibility(false, false);
            }
            else
            {
                if (!Slot.RingMesh->IsVisible())
                    Slot.RingMesh->SetVisibility(true, false);
                const float RingU = FMath::Clamp(WaveAge / WaveDur, 0.f, 1.f);
                const float SXY = FMath::Lerp(0.42f, BlastRScale * 1.24f, EaseOutCubic(RingU));
                const float SZ  = FMath::Lerp(0.45f, BlastRScale * 1.12f, EaseOutCubic(RingU));
                Slot.RingMesh->SetWorldScale3D(FVector(SXY, SXY, SZ));
                if (IsValid(Slot.RingMID))
                {
                    Slot.RingMID->SetScalarParameterValue(ParamBlastAge, RingU);
                    Slot.RingMID->SetScalarParameterValue(ParamIntensity, 1.0f);
                }
            }
        }

        // Layer 5: 28 Razor-Thin Asymmetric 3D High-Voltage Lightning Bolts crackling outside the dark smoke!
        if (IsValid(Slot.ArcsMesh))
        {
            const float ArcAge = Slot.Age - (ImplosionEndSec - 0.012f);
            const float ArcDur = 0.56f;
            if (ArcAge < 0.f || ArcAge >= ArcDur)
            {
                if (Slot.ArcsMesh->IsVisible())
                    Slot.ArcsMesh->SetVisibility(false, false);
            }
            else
            {
                if (!Slot.ArcsMesh->IsVisible())
                    Slot.ArcsMesh->SetVisibility(true, false);
                const float ArcsU = FMath::Clamp(ArcAge / ArcDur, 0.f, 1.f);
                const float S = FMath::Lerp(0.72f, BlastRScale * 1.04f, EaseOutCubic(ArcsU));
                Slot.ArcsMesh->SetWorldScale3D(FVector(S));
                if (IsValid(Slot.ArcsMID))
                {
                    Slot.ArcsMID->SetScalarParameterValue(ParamBlastAge, ArcsU);
                    Slot.ArcsMID->SetScalarParameterValue(ParamIntensity, 1.10f);
                }
            }
        }

        // Layer 6: Physical Dark Charred Carbon Blast Crater + Cooling Molten Sapphire Cracks
        if (IsValid(Slot.ScorchMesh) && Slot.ScorchMesh->IsVisible())
        {
            const float ScorchGrow = EaseOutCubic(FMath::Clamp((Slot.Age - 0.04f) / 0.18f, 0.f, 1.f));
            const float S = FMath::Lerp(0.55f, BlastRScale * 0.92f, ScorchGrow);
            Slot.ScorchMesh->SetWorldScale3D(FVector(S, S, 1.0f));
            if (IsValid(Slot.ScorchMID))
            {
                Slot.ScorchMID->SetScalarParameterValue(ParamBlastAge, BlastU);
                Slot.ScorchMID->SetScalarParameterValue(ParamIntensity, 1.0f);
            }
        }

        // Layer 7: Unshadowed Dynamic Sapphire Flash Light (dips during 65ms implosion -> violent flash on detonation!)
        if (IsValid(Slot.FlashLight))
        {
            float Lumens = 0.f;
            if (Slot.Age < ImplosionEndSec)
            {
                Lumens = 28.f * (1.f - Slot.Age / ImplosionEndSec);
            }
            else
            {
                const float PostAge = Slot.Age - ImplosionEndSec;
                const float FlashPeak = 460.f * FMath::Exp(-PostAge * 8.2f);
                const float Afterglow = 36.f * (1.f - FMath::SmoothStep(0.32f, 1.35f, PostAge));
                Lumens = FlashPeak + Afterglow;
            }
            if (Lumens > 0.5f)
            {
                Slot.FlashLight->SetIntensity(Lumens);
                if (!Slot.FlashLight->IsVisible())
                    Slot.FlashLight->SetVisibility(true, false);
            }
            else if (Slot.FlashLight->IsVisible())
            {
                Slot.FlashLight->SetIntensity(0.f);
                Slot.FlashLight->SetVisibility(false, false);
            }
        }
    }
}

bool UM16AstralOrreryComponent::HasActivePlasmaBlasts() const
{
    for (const FM16AstralPlasmaBlastSlot& Slot : PlasmaBlastPool)
        if (Slot.bActive)
            return true;
    return false;
}

void UM16AstralOrreryComponent::DestroyAllPlasmaBlasts()
{
    for (FM16AstralPlasmaBlastSlot& Slot : PlasmaBlastPool)
        Slot.DestroyAll();
    PlasmaBlastPool.Reset();
}

// ─────────────────────────────────────────────────────────────────────────────
// World Weapon Sync, Preview Hooks & Main Presentation Tick
// ─────────────────────────────────────────────────────────────────────────────
void UM16AstralOrreryComponent::RefreshWorldWeaponRigs()
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    TArray<USkeletalMeshComponent*> FoundWorldMeshes;
    TInlineComponentArray<USkeletalMeshComponent*> Skels(Char);
    for (USkeletalMeshComponent* Skel : Skels)
    {
        if (IsValid(Skel) && Skel != Char->AKMViewmodel && M16AstralOrrery::InstalledOn(Skel))
            FoundWorldMeshes.Add(Skel);
    }

    for (int32 i = WorldWeaponRigs.Num() - 1; i >= 0; --i)
    {
        USkeletalMeshComponent* Host = WorldWeaponRigs[i].HostMesh.Get();
        if (!Host || !FoundWorldMeshes.Contains(Host))
        {
            WorldWeaponRigs[i].DestroyAll();
            WorldWeaponRigs.RemoveAtSwap(i);
        }
    }

    for (USkeletalMeshComponent* Host : FoundWorldMeshes)
    {
        bool bExists = false;
        for (FM16AstralRingRig& Rig : WorldWeaponRigs)
        {
            if (Rig.HostMesh.Get() == Host)
            {
                EnsureRigBuilt(Rig, Host, false);
                bExists = true;
                break;
            }
        }
        if (!bExists)
        {
            FM16AstralRingRig& NewRig = WorldWeaponRigs.AddDefaulted_GetRef();
            EnsureRigBuilt(NewRig, Host, false);
        }
    }
}

void UM16AstralOrreryComponent::DestroyAllRigs()
{
    FirstPersonRig.DestroyAll();
    for (FM16AstralRingRig& Rig : WorldWeaponRigs)
        Rig.DestroyAll();
    WorldWeaponRigs.Reset();
}

void UM16AstralOrreryComponent::NotifyWorldWeaponChanged()
{
    if (!ShouldRunPresentation())
    {
        DestroyAllRigs();
        SetComponentTickEnabled(false);
        return;
    }

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
    {
        DestroyAllRigs();
        SetComponentTickEnabled(false);
        return;
    }

    const bool bHas1P = Char->IsLocallyControlled() && M16AstralOrrery::InstalledOn(Char->AKMViewmodel);
    if (bHas1P)
    {
        EnsureRigBuilt(FirstPersonRig, Char->AKMViewmodel, true);
    }
    else
    {
        FinishCoreSwapLocal();
        FirstPersonRig.DestroyAll();
    }

    RefreshWorldWeaponRigs();

    const bool bAnyActive = FirstPersonRig.HostMesh.IsValid() || !WorldWeaponRigs.IsEmpty()
        || HasActivePlasmaBlasts() || bMuzzleBurstActive || bDischargeRecoilActive || bRemoteCoreSwapActive;
    SetComponentTickEnabled(bAnyActive);

    if (bAnyActive)
    {
        const float AdsAlpha = Char->IsLocallyControlled() ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f) : 0.f;
        const float AdsDim = FMath::Lerp(1.0f, 0.45f, AdsAlpha);
        if (FirstPersonRig.HostMesh.IsValid())
            ApplyRigPresentation(FirstPersonRig, SpinPhaseSeconds, OverdriveAlpha, 0.f, 0.f, 0.f, 0.f, AdsDim, false, false);
        for (FM16AstralRingRig& Rig : WorldWeaponRigs)
            ApplyRigPresentation(Rig, SpinPhaseSeconds, OverdriveAlpha, 0.f, 0.f, 0.f, 0.f, 1.0f, false, false);
    }
}

void UM16AstralOrreryComponent::NotifyShot()
{
    if (!ShouldRunPresentation())
        return;
    OverdriveAlpha = 1.0f;
    if (!IsComponentTickEnabled())
        NotifyWorldWeaponChanged();
}

void UM16AstralOrreryComponent::SyncPreviewRings(bool bVisible, float PhaseSeconds)
{
    if (!ShouldRunPresentation())
        return;
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !bVisible || !M16AstralOrrery::InstalledOn(Char->AKMViewmodel))
    {
        FirstPersonRig.DestroyAll();
        return;
    }
    SpinPhaseSeconds = PhaseSeconds;
    EnsureRigBuilt(FirstPersonRig, Char->AKMViewmodel, true);
    ApplyRigPresentation(FirstPersonRig, SpinPhaseSeconds, 0.25f, 0.f, 0.f, 0.f, 0.f, 1.0f, false, false);
    if (Char->AKMViewmodel)
        Char->AKMViewmodel->UpdateChildTransforms();
}

void UM16AstralOrreryComponent::AdvancePreviewSpin(float DeltaTime)
{
    if (!ShouldRunPresentation())
        return;
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !M16AstralOrrery::InstalledOn(Char->AKMViewmodel))
    {
        if (FirstPersonRig.HostMesh.IsValid())
            FirstPersonRig.DestroyAll();
        return;
    }
    EnsureRigBuilt(FirstPersonRig, Char->AKMViewmodel, true);
    SpinPhaseSeconds = FMath::Fmod(SpinPhaseSeconds + FMath::Clamp(DeltaTime, 0.f, 0.1f) * 0.65f, 4096.f);
    ApplyRigPresentation(FirstPersonRig, SpinPhaseSeconds, 0.22f, 0.f, 0.f, 0.f, 0.f, 1.0f, false, false);
    if (Char->AKMViewmodel)
        Char->AKMViewmodel->UpdateChildTransforms();
}

void UM16AstralOrreryComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (!ShouldRunPresentation())
    {
        DestroyAllRigs();
        DestroyAllPlasmaBlasts();
        HideTransientVFX();
        SetComponentTickEnabled(false);
        return;
    }

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
    {
        DestroyAllRigs();
        DestroyAllPlasmaBlasts();
        HideTransientVFX();
        SetComponentTickEnabled(false);
        return;
    }

    const float ClampedDt = FMath::Clamp(DeltaTime, 0.f, 0.1f);
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;

    // Validate 1P host still carries Astral Orrery
    const bool bHas1P = Char->IsLocallyControlled() && M16AstralOrrery::InstalledOn(Char->AKMViewmodel);
    if (bHas1P)
    {
        if (!FirstPersonRig.IsValidFor(Char->AKMViewmodel))
            EnsureRigBuilt(FirstPersonRig, Char->AKMViewmodel, true);
    }
    else if (FirstPersonRig.HostMesh.IsValid())
    {
        FinishCoreSwapLocal();
        FirstPersonRig.DestroyAll();
    }

    // Prune stale 3P rigs if mesh swapped away
    for (int32 i = WorldWeaponRigs.Num() - 1; i >= 0; --i)
    {
        USkeletalMeshComponent* Host = WorldWeaponRigs[i].HostMesh.Get();
        if (!IsValid(Host) || !M16AstralOrrery::InstalledOn(Host))
        {
            WorldWeaponRigs[i].DestroyAll();
            WorldWeaponRigs.RemoveAtSwap(i);
        }
    }

    const float AdsAlpha = Char->IsLocallyControlled() ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f) : 0.f;
    const float AdsDim   = FMath::Lerp(1.0f, 0.45f, AdsAlpha);

    // Advance pooled plasma beams & explosions even if player swapped weapons mid-flight
    UpdatePlasmaBlasts(ClampedDt, AdsAlpha);

    if (bLocalCoreSwapActive)
        UpdateLocalCoreSwap(Char, ClampedDt);
    if (bRemoteCoreSwapActive)
        UpdateRemoteCoreSwap(Char, ClampedDt);

    const bool bAnyWork = FirstPersonRig.HostMesh.IsValid() || !WorldWeaponRigs.IsEmpty()
        || HasActivePlasmaBlasts() || bMuzzleBurstActive || bDischargeRecoilActive || bRemoteCoreSwapActive;
    if (!bAnyWork)
    {
        HideTransientVFX();
        SetComponentTickEnabled(false);
        return;
    }

    // Compute live ChargeAlpha & fierce strobe ChargeFlicker during 1.50 s charge!
    const float ChargeAlpha = GetHoldChargeAlpha();
    float Flicker = 0.f;
    if (ChargeAlpha > 0.01f)
    {
        const float Ramp = FMath::SmoothStep(0.18f, 1.0f, ChargeAlpha);
        const float HiPulse = 0.5f + 0.5f * FMath::Sin(static_cast<float>(Now) * (34.f + ChargeAlpha * 46.f));
        const float Crackle = 0.5f + 0.5f * FMath::Cos(static_cast<float>(Now) * (63.f + ChargeAlpha * 38.f) + 1.1f);
        Flicker = FMath::Clamp(Ramp * (0.45f + 0.55f * (HiPulse * 0.65f + Crackle * 0.35f)), 0.f, 1.f);
    }

    // Gyro ring rotational acceleration: 1.0x idle -> up to ~15.5x roaring turbine speed at full charge!
    const bool b1PSpentOrDetached = bLocalCoreSwapActive && (LocalCoreSwapStage < 2);
    const float RecoilPostCool = IsDischargeRecoilActive(Now) ? 0.55f : 0.f;
    float SpeedMult = 1.0f + 2.8f * OverdriveAlpha + 14.5f * FMath::Pow(ChargeAlpha, 1.45f);
    if (bLocalCoreSwapActive)
    {
        if (LocalCoreSwapStage < 3)
            SpeedMult = 0.08f; // Stalled while overheated core is plucked & swapped!
        else if (LocalCoreSwapStage == 3)
            SpeedMult = 0.65f; // Locking in...
        else
            SpeedMult = 1.0f + 5.5f * CoreIgniteSurgeAlpha; // Spooling up brightly on magnetic ignition!
    }
    SpinPhaseSeconds = FMath::Fmod(SpinPhaseSeconds + ClampedDt * SpeedMult, 4096.f);

    if (OverdriveAlpha > 0.f)
        OverdriveAlpha = FMath::Max(0.f, OverdriveAlpha - ClampedDt * 1.35f);

    // Update muzzle charge corona, dynamic blue light & 3-stage cosmic charge audio
    UpdateMuzzleChargeVFXAndLight(Char, ClampedDt, ChargeAlpha, Flicker, AdsAlpha);

    // Compute 1P CoreSpent & Empty-Cavity VentAlpha
    float CoreSpent1P = 0.f;
    float VentAlpha1P = 0.f;
    bool bStall1P = false;
    if (bLocalCoreSwapActive)
    {
        CoreSpent1P = (LocalCoreSwapStage < 2) ? 1.0f : 0.0f;
        bStall1P = (LocalCoreSwapStage >= 1 && LocalCoreSwapStage < 3);
        if (LocalCoreSwapStage == 0)
            VentAlpha1P = 0.45f; // Overheated cavity steaming right before pluck
        else if (LocalCoreSwapStage == 1 || LocalCoreSwapStage == 2)
            VentAlpha1P = 1.00f; // Empty cavity venting dramatic cooling sapphire/ember wisps!
        else
            VentAlpha1P = FMath::Clamp(1.0f - (LocalCoreSwapElapsed - M16AstralCoreSwapPresentation::V3AttachTimeSec) * 3.5f, 0.f, 0.55f);
    }
    else if (RecoilPostCool > 0.f)
    {
        CoreSpent1P = RecoilPostCool;
        VentAlpha1P = 0.35f;
    }

    if (FirstPersonRig.HostMesh.IsValid())
    {
        ApplyRigPresentation(
            FirstPersonRig, SpinPhaseSeconds, OverdriveAlpha, ChargeAlpha, Flicker,
            CoreSpent1P, VentAlpha1P, AdsDim, bStall1P, false);
    }

    // Compute 3P World Weapon presentation (shows remote charging blaze + remote spent/empty cavity during CoreSwap!)
    float CoreSpent3P = 0.f;
    float VentAlpha3P = 0.f;
    bool bHide3PCore = false;
    if (bRemoteCoreSwapActive && RemoteCoreSwapElapsed >= 0.f)
    {
        CoreSpent3P = (RemoteCoreSwapStage < 2) ? 1.0f : 0.0f;
        bHide3PCore = (RemoteCoreSwapStage == 1 || RemoteCoreSwapStage == 2);
        VentAlpha3P = bHide3PCore ? 0.95f : (RemoteCoreSwapStage == 0 ? 0.40f : 0.f);
    }
    for (FM16AstralRingRig& Rig : WorldWeaponRigs)
    {
        ApplyRigPresentation(
            Rig, SpinPhaseSeconds, OverdriveAlpha, ChargeAlpha, Flicker,
            CoreSpent3P, VentAlpha3P, 1.0f, bHide3PCore, bHide3PCore);
    }
}

void UM16AstralOrreryComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    CancelAllActions();
    HideTransientVFX();
    DestroyAllPlasmaBlasts();
    DestroyAllRigs();
    for (int32 i = 0; i < 3; ++i)
    {
        if (IsValid(ChargeStageAudio[i]))
            ChargeStageAudio[i]->DestroyComponent();
        ChargeStageAudio[i] = nullptr;
    }
    if (IsValid(MuzzleChargeComp))
    {
        MuzzleChargeComp->DestroyComponent();
        MuzzleChargeComp = nullptr;
    }
    if (IsValid(ChargeMuzzleLight))
    {
        ChargeMuzzleLight->DestroyComponent();
        ChargeMuzzleLight = nullptr;
    }
    Super::EndPlay(EndPlayReason);
}

static FAutoConsoleCommandWithWorldAndArgs CmdM16AstralGiveCore(
    TEXT("fps.M16Astral.GiveCore"),
    TEXT("Grant 「星陨核心 (astral_orrery_core)」 into the local player's 1x1 backpack (optional count, default 10, max 100)."),
    FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World)
    {
        if (!World)
            return;
        const int64 Count = (Args.Num() > 0) ? FMath::Clamp<int64>(FCString::Atoi64(*Args[0]), 1, 100) : 10;
        APawn* Pawn = World->GetFirstPlayerController() ? World->GetFirstPlayerController()->GetPawn() : nullptr;
        UColdSteelStatusModel* Model = Pawn ? ColdSteelAuthority::ForPawn(Pawn) : ColdSteelAuthority::Model(World);
        if (!Model && World->GetGameInstance())
            Model = World->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        if (!Model)
            return;
        if (Model->AddItem(M16AstralOrrery::CoreAmmoId, Count))
        {
            Model->PostNotice(
                TEXT("已发放星陨核心"),
                FString::Printf(TEXT("星陨核心 ×%lld 已存入随身背包"), Count),
                TEXT("Icons/astral_orrery_core.png"),
                2.5f,
                EColdSteelNoticeTone::Success);
        }
        else
        {
            Model->PostNotice(TEXT("发放星陨核心失败"), TEXT("随身背包已满"), FString(), 2.5f, EColdSteelNoticeTone::Warning);
        }
    }));
