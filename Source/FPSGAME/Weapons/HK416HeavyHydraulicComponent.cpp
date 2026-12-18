#include "HK416HeavyHydraulicComponent.h"
#include "HK416HeavyHydraulic.h"
#include "HK416Attachments.h"
#include "Animation/MorphTarget.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Building/VoxelBuildComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
    // 1.17 seconds at 5 shots/sec needs six live trails. Leave two extra
    // resident and allocate the rest only on a delayed presentation burst.
    constexpr int32 HydraulicWarmSlots=8;
    const FName SlotPressureGauge(TEXT("M_HK416_HeavyHydraulic_Armor"));
    const FName ParamLowerOffset(TEXT("PistonLowerOffset"));
    const FName ParamHydraulicPulse(TEXT("HydraulicPulse"));
    const FName SlotHydraulicPistons(TEXT("M_HK416_HeavyHydraulic_Pistons"));
    const FName SlotThermalBarrel(TEXT("M_HK416_HeavyHydraulic_ThermalBarrel"));
    const FName SlotThermalCore(TEXT("M_HK416_HeavyHydraulic_ThermalCore"));

    const FName ParamPistonWorldOffset(TEXT("PistonWorldOffset"));
    const FName ParamHeatGlow(TEXT("HeatGlow"));
    const FName ParamPierceMode(TEXT("PierceMode"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName ParamWakeSeed(TEXT("WakeSeed"));
    const FName ParamHoldSeconds(TEXT("HoldSeconds"));
    const FName ParamFadeSeconds(TEXT("FadeSeconds"));
    const FName ParamTrailAge(TEXT("TrailAge"));
    const FName ParamTrailLengthM(TEXT("TrailLengthM"));
    const FName ParamStackAlpha(TEXT("StackAlpha"));
    const FName TagTransientFX(TEXT("WeaponTransientFX"));

    bool IsDedicatedServerComp(const UActorComponent* Comp)
    {
        return !Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer();
    }

    int32 FindSlotIndexByName(const USkeletalMeshComponent* Mesh, const FName& SlotName)
    {
        const USkeletalMesh* Skel = Mesh ? Mesh->GetSkeletalMeshAsset() : nullptr;
        if (!Skel)
            return INDEX_NONE;
        const TArray<FSkeletalMaterial>& Mats = Skel->GetMaterials();
        for (int32 i = 0; i < Mats.Num(); ++i)
        {
            if (Mats[i].MaterialSlotName == SlotName)
                return i;
        }
        return INDEX_NONE;
    }

    UMaterialInstanceDynamic* EnsureCachedSlotMID(USkeletalMeshComponent* Mesh, int32 SlotIdx,
                                                  TObjectPtr<UMaterialInstanceDynamic>& CacheMID)
    {
        if (!IsValid(Mesh) || SlotIdx == INDEX_NONE)
            return nullptr;
        UMaterialInterface* Cur = Mesh->GetMaterial(SlotIdx);
        if (IsValid(CacheMID) && Cur == CacheMID)
            return CacheMID;
        if (auto* Existing = Cast<UMaterialInstanceDynamic>(Cur))
        {
            CacheMID = Existing;
            return Existing;
        }
        CacheMID = Mesh->CreateDynamicMaterialInstance(SlotIdx, Cur);
        return CacheMID;
    }

    // The moving islands are authored once, along the actual guide stems in
    // mesh bind space. Only this scalar goes through the animation path.
    constexpr float HydraulicFullStrokeCM = 4.25f;
    bool DriveHydraulicSlide(USkeletalMeshComponent* Mesh, float TravelCM)
    {
        static const FName Key(TEXT("HH_ForeAft"));
        const USkeletalMesh* Asset = Mesh ? Mesh->GetSkeletalMeshAsset() : nullptr;
        if (!Asset) return false;
        int32 Index = INDEX_NONE;
        const UMorphTarget* Shape = Asset->FindMorphTargetAndIndex(Key, Index);
        if (!Shape || Index == INDEX_NONE) return false;
        const float Weight = FMath::Clamp(TravelCM / HydraulicFullStrokeCM, 0.f, 1.f);
        if (Mesh->GetMorphTarget(Key) != Weight)
            Mesh->SetMorphTarget(Key, Weight);

        // The world weapon publishes a manual pose with component ticking off.
        // Mirror just this one curve after pose evaluation, including zero, so
        // both views use this frame's stroke without clearing other morphs.
        if (Mesh->IsRunningParallelEvaluation()) return true;
        const bool bOn = Weight > 0.f;
        const int32* Active = Mesh->ActiveMorphTargets.Find(Shape);
        const bool bChanged = bOn ? (!Active || *Active != Index) : Active != nullptr;
        auto& Weights = Mesh->MorphTargetWeights;
        if (!bChanged && (!bOn || (Weights.IsValidIndex(Index) && Weights[Index] == Weight)))
            return true;
        if (Weights.Num() < Asset->GetMorphTargets().Num())
            Weights.SetNumZeroed(Asset->GetMorphTargets().Num());
        Weights[Index] = Weight;
        if (bChanged)
        {
            if (bOn) Mesh->ActiveMorphTargets.Add(Shape, Index);
            else Mesh->ActiveMorphTargets.Remove(Shape);
            if (Mesh->IsRegistered()) Mesh->UpdateMorphMaterialUsageOnProxy();
        }
        Mesh->MarkRenderDynamicDataDirty();
        return true;
    }

    // A single cycle: draw back, dwell, then return forward. No phase offset
    // between left/right or upper/lower. Speed changes advance the same clock.
    float AxialCycle(float Phase)
    {
        return FMath::SmoothStep(0.f, .42f, Phase) * (1.f - FMath::SmoothStep(.47f, .97f, Phase));
    }

}

UHK416HeavyHydraulicComponent::UHK416HeavyHydraulicComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UHK416HeavyHydraulicComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UHK416HeavyHydraulicComponent, State);
}

double UHK416HeavyHydraulicComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.);
}

const UColdSteelStatusModel* UHK416HeavyHydraulicComponent::ResolveModel() const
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

bool UHK416HeavyHydraulicComponent::NoAbilityCooldown() const
{
    const UColdSteelStatusModel* Model = ResolveModel();
    return Model && Model->HasNoAbilityCooldown();
}

bool UHK416HeavyHydraulicComponent::IsEquippedOnAuthority(FString* OutInstance) const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    const UColdSteelStatusModel* Model = ResolveModel();
    if (!Model || Model->ActiveProductionTool())
        return false;
    const FColdSteelItem* Eq = Model->ActiveFirearm();
    if (!Eq || Eq->Definition != HK416HeavyHydraulic::Weapon)
        return false;
    const UGameInstance* GI = Char->GetGameInstance();
    const UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Gunsmith || !HK416HeavyHydraulic::InstalledOnItem(*Eq, Gunsmith))
        return false;
    if (OutInstance)
        *OutInstance = Eq->InstanceId;
    return true;
}

bool UHK416HeavyHydraulicComponent::IsWeaponActiveForG() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    const UColdSteelStatusModel* Model = ResolveModel();
    if (Model)
    {
        if (Model->ActiveProductionTool())
            return false;
        const FColdSteelItem* Item = Model->ActiveFirearm();
        const UGunsmithSystem* Gunsmith = Char->GetGameInstance()
            ? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
        return Item && HK416HeavyHydraulic::InstalledOnItem(*Item, Gunsmith);
    }
    return bLocalEquipped || State.bEquipped;
}

bool UHK416HeavyHydraulicComponent::IsHeavyPierceActive() const
{
    const double Now = ServerClock();
    if (State.HeavyPierceEndServerTime > Now)
        return true;
    if (LocalPredictedPierceUntil > Now && LocalPredictedPendingUntil > Now)
        return true;
    return false;
}

bool UHK416HeavyHydraulicComponent::IsCooldownActive() const
{
    if (NoAbilityCooldown())
        return false;
    return State.CooldownEndServerTime > ServerClock();
}

bool UHK416HeavyHydraulicComponent::CanActivateHeavyPierce() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !IsWeaponActiveForG())
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Char) || Char->IsTraversing() || Char->IsLeftHandHeldForCast())
        return false;
    if (const auto* PC = Cast<APlayerController>(Char->GetController()))
    {
        if (PC->IsLocalController() && AFPSGAMEPlayerController::BlocksOngoingActions(PC))
            return false;
        if (const auto* Build = PC->FindComponentByClass<UVoxelBuildComponent>(); Build && Build->IsBuilding())
            return false;
    }
    if (IsHeavyPierceActive() || IsCooldownActive())
        return false;
    return HK416HeavyHydraulic::HasFullPressure(StabilizeStacks());
}

int32 UHK416HeavyHydraulicComponent::StabilizeStacks() const
{
    if (!IsEquipped())
        return 0;
    const int32 Raw = FMath::Clamp(State.StabilizeStacks, 0, HK416HeavyHydraulic::MaxStabilizeStacks);
    if (Raw <= 0)
        return 0;
    if (IsHeavyPierceActive())
        return Raw;
    const double Now = ServerClock();
    if (State.StabilizeDecayAtServerTime > 0. && Now >= State.StabilizeDecayAtServerTime)
    {
        const int32 Drop = 1 + FMath::FloorToInt(static_cast<float>((Now - State.StabilizeDecayAtServerTime) / HK416HeavyHydraulic::StabilizeDecaySeconds));
        return FMath::Max(0, Raw - Drop);
    }
    return Raw;
}

int32 UHK416HeavyHydraulicComponent::ShotsToNextStack() const
{
    if (StabilizeStacks() >= HK416HeavyHydraulic::MaxStabilizeStacks)
        return 0;
    return FMath::Clamp(HK416HeavyHydraulic::ShotsPerStack - State.ConsecutiveShots, 1, HK416HeavyHydraulic::ShotsPerStack);
}

float UHK416HeavyHydraulicComponent::StabilizeDecayRemainingSeconds() const
{
    const int32 Stacks = StabilizeStacks();
    if (Stacks <= 0)
        return 0.f;
    if (IsHeavyPierceActive())
        return FMath::Clamp(State.FrozenDecayRemaining > 0.f ? State.FrozenDecayRemaining : HK416HeavyHydraulic::StabilizeDecaySeconds,
                            0.f, HK416HeavyHydraulic::StabilizeDecaySeconds);
    if (State.StabilizeDecayAtServerTime <= 0.)
        return HK416HeavyHydraulic::StabilizeDecaySeconds;
    const double Now = ServerClock();
    const double Overdue = Now - State.StabilizeDecayAtServerTime;
    if (Overdue < 0.)
        return static_cast<float>(FMath::Clamp(-Overdue, 0., static_cast<double>(HK416HeavyHydraulic::StabilizeDecaySeconds)));
    const double Next = State.StabilizeDecayAtServerTime + (1 + FMath::FloorToInt(static_cast<float>(Overdue / HK416HeavyHydraulic::StabilizeDecaySeconds))) * HK416HeavyHydraulic::StabilizeDecaySeconds;
    return static_cast<float>(FMath::Clamp(Next - Now, 0., static_cast<double>(HK416HeavyHydraulic::StabilizeDecaySeconds)));
}

float UHK416HeavyHydraulicComponent::HeavyPierceRemainingSeconds() const
{
    const double Now = ServerClock();
    double End = State.HeavyPierceEndServerTime;
    if (LocalPredictedPendingUntil > Now)
        End = FMath::Max(End, LocalPredictedPierceUntil);
    return static_cast<float>(FMath::Max(0., End - Now));
}

float UHK416HeavyHydraulicComponent::CooldownRemainingSeconds() const
{
    if (NoAbilityCooldown())
        return 0.f;
    return static_cast<float>(FMath::Max(0., State.CooldownEndServerTime - ServerClock()));
}

float UHK416HeavyHydraulicComponent::CooldownFraction() const
{
    const float Rem = CooldownRemainingSeconds();
    return Rem > 0.f ? FMath::Clamp(Rem / HK416HeavyHydraulic::HeavyPierceCooldown, 0.f, 1.f) : 0.f;
}

float UHK416HeavyHydraulicComponent::RecoilMultiplier() const
{
    const int32 Stacks = StabilizeStacks();
    return FMath::Clamp(1.f - static_cast<float>(Stacks) * HK416HeavyHydraulic::RecoilReductionPerStack, 0.5f, 1.f);
}

float UHK416HeavyHydraulicComponent::ArmorPenetrationBonus() const
{
    const int32 Stacks = StabilizeStacks();
    return FMath::Clamp(static_cast<float>(Stacks) * HK416HeavyHydraulic::ArmorPenPerStack, 0.f, 0.5f);
}

void UHK416HeavyHydraulicComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    Profile = InProfile;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    FString AuthInstance;
    const bool bAuthHas = Char->HasAuthority() && IsEquippedOnAuthority(&AuthInstance);

    bool bClientHas = false;
    if (const FColdSteelItem* Eq = (InProfile && !InProfile->ActiveProductionTool()) ? InProfile->ActiveFirearm() : nullptr)
    {
        if (const UGameInstance* GI = Char->GetGameInstance())
            if (const UGunsmithSystem* Gunsmith = GI->GetSubsystem<UGunsmithSystem>())
                bClientHas = HK416HeavyHydraulic::InstalledOnItem(*Eq, Gunsmith);
    }

    if (Char->HasAuthority())
    {
        const double Now = ServerClock();
        const bool bChangedEquip = (State.bEquipped != bAuthHas) || (State.EquippedInstance != AuthInstance);
        if (bChangedEquip)
        {
            // Switching away from Heavy Hydraulic ends Heavy Pierce early and starts its 15s cooldown,
            // and clears active hydraulic stabilization stacks.
            if (State.bEquipped && (!bAuthHas || State.EquippedInstance != AuthInstance))
            {
                if (State.HeavyPierceEndServerTime > Now)
                {
                    State.HeavyPierceEndServerTime = 0.;
                    State.CooldownEndServerTime = NoAbilityCooldown() ? 0. : (Now + HK416HeavyHydraulic::HeavyPierceCooldown);
                    State.LastTransitionCue = 2;
                }
                State.StabilizeStacks = 0;
                State.ConsecutiveShots = 0;
                State.StabilizeDecayAtServerTime = 0.;
                State.FrozenDecayRemaining = 0.f;
            }
            State.bEquipped = bAuthHas;
            State.EquippedInstance = bAuthHas ? AuthInstance : FString();
            ++State.Revision;
            Char->ForceNetUpdate();
        }
    }

    bLocalEquipped = Char->HasAuthority() ? bAuthHas : bClientHas;
    if (!bLocalEquipped)
    {
        LocalPredictedPierceUntil = 0.;
        LocalPredictedPendingUntil = 0.;
        ResetHydraulicPresentation();
    }

    bWorldMeshesDirty = true;
    NotifyStatusTilesIfChanged(true);

    if (Char->HasAuthority() && (State.bEquipped || State.HeavyPierceEndServerTime > 0. || State.StabilizeStacks > 0))
        SetComponentTickEnabled(true);
    else if (!IsDedicatedServerComp(this))
        WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::NotifyShotAuthority()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return;

    FString AuthInstance;
    if (!IsEquippedOnAuthority(&AuthInstance))
        return;

    const double Now = ServerClock();
    TickAuthorityState(Now);

    // If the player paused firing for >= 5s while still at 0 stacks, reset partial 5-shot streak.
    if (State.StabilizeStacks == 0 && State.ConsecutiveShots > 0
        && LastAuthorityShotAt > 0. && (Now - LastAuthorityShotAt) >= HK416HeavyHydraulic::StabilizeDecaySeconds)
    {
        State.ConsecutiveShots = 0;
    }
    LastAuthorityShotAt = Now;

    State.bEquipped = true;
    State.EquippedInstance = AuthInstance;

    const bool bFrozen=State.HeavyPierceEndServerTime > Now;
    const bool bRefreshFrozen=bFrozen && State.FrozenDecayRemaining!=HK416HeavyHydraulic::StabilizeDecaySeconds;
    bool bDirty = false;
    if (State.StabilizeStacks < HK416HeavyHydraulic::MaxStabilizeStacks)
    {
        ++State.ConsecutiveShots;
        if (State.ConsecutiveShots >= HK416HeavyHydraulic::ShotsPerStack)
        {
            State.ConsecutiveShots = 0;
            State.StabilizeStacks = FMath::Min(HK416HeavyHydraulic::MaxStabilizeStacks, State.StabilizeStacks + 1);
            bDirty = true;
        }
    }
    else
    {
        State.ConsecutiveShots = 0;
    }

    if (State.StabilizeStacks > 0)
    {
        if (State.HeavyPierceEndServerTime > Now)
        {
            State.FrozenDecayRemaining = HK416HeavyHydraulic::StabilizeDecaySeconds;
            State.StabilizeDecayAtServerTime = 0.;
        }
        else
        {
            State.StabilizeDecayAtServerTime = Now + HK416HeavyHydraulic::StabilizeDecaySeconds;
            State.FrozenDecayRemaining = HK416HeavyHydraulic::StabilizeDecaySeconds;
        }
        // The decay clock is frozen at full pressure throughout the burst. Do
        // not issue another state revision for every identical shot.
        bDirty |= !bFrozen || bRefreshFrozen;
    }

    if (bDirty)
    {
        ++State.Revision;
        Char->ForceNetUpdate();
        NotifyStatusTilesIfChanged();
    }
    SetComponentTickEnabled(true);
}

void UHK416HeavyHydraulicComponent::BeginAxialStroke(bool bHeavy)
{
    // Keep the last visible position on interruption instead of teleporting
    // either row to a fixed start or mixing an idle displacement into a shot.
    StartTravelCM = CurrentTravelCM;
    IdleBlend = 0.f;
    StrokeAge = 0.f;
    bHeavyStroke = bHeavy;
}

void UHK416HeavyHydraulicComponent::NotifyShotVisual(bool bHeavyPierceShot)
{
    if (IsDedicatedServerComp(this))
        return;

    BeginAxialStroke(bHeavyPierceShot);
    // Only the actual shot (local or replicated) vents, never the mode-entry cue.
    if (bHeavyPierceShot) VentAge = 0.f;
    ShotHeatKick = FMath::Min(1.f, ShotHeatKick + (bHeavyStroke ? .52f : .14f));
    // World mesh changes already invalidate the cache. Do not rescan the character per shot.
    if (CachedWorldMeshes.IsEmpty())
        NextWorldMeshScanTime = 0.f;
    WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::Trigger()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->IsLocallyControlled())
        return;

    if (!CanActivateHeavyPierce())
        return;

    const double Now = ServerClock();
    if (Char->HasAuthority())
    {
        ActivateHeavyPierceAuthority();
        return;
    }

    if (Now - LastClientTriggerRpcAt < 0.15)
        return;
    LastClientTriggerRpcAt = Now;

    // 0ms client prediction for immediate feel, thermal flare & hydraulic hammer stance
    LocalPredictedPierceUntil = Now + HK416HeavyHydraulic::HeavyPierceDuration;
    LocalPredictedPendingUntil = Now + 1.25;
    ++LocalSlotFlashSerial;

    if (!IsDedicatedServerComp(this))
    {
        if (!SoundHeavyModeCue)
            SoundHeavyModeCue = LoadObject<USoundBase>(nullptr, HK416HeavyHydraulic::HeavyModeCueSoundPath);
        if (SoundHeavyModeCue)
            UGameplayStatics::PlaySound2D(this, SoundHeavyModeCue, 0.92f, 0.76f);
        bLocalPredictedCuePlayed = true;
        BeginAxialStroke(true);
        ShotHeatKick = 1.0f;
        NotifyStatusTilesIfChanged(true);
        WakePresentationTick();
    }

    ServerTriggerHeavyPierce();
}

void UHK416HeavyHydraulicComponent::ServerTriggerHeavyPierce_Implementation()
{
    if (!ActivateHeavyPierceAuthority())
        ClientHeavyPierceRejected();
}

void UHK416HeavyHydraulicComponent::ClientHeavyPierceRejected_Implementation()
{
    LocalPredictedPierceUntil = 0.;
    LocalPredictedPendingUntil = 0.;
    bLocalPredictedCuePlayed = false;
    NotifyStatusTilesIfChanged(true);
}

bool UHK416HeavyHydraulicComponent::ActivateHeavyPierceAuthority()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return false;

    FString AuthInstance;
    if (!IsEquippedOnAuthority(&AuthInstance))
        return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Char) || Char->IsTraversing() || Char->IsLeftHandHeldForCast())
        return false;
    if (const auto* PC=Cast<APlayerController>(Char->GetController()))
        if (const auto* Build=PC->FindComponentByClass<UVoxelBuildComponent>(); Build && Build->IsBuilding())
            return false;

    const double Now = ServerClock();
    TickAuthorityState(Now);
    if (State.HeavyPierceEndServerTime > Now)
        return false;
    if (!NoAbilityCooldown() && State.CooldownEndServerTime > Now)
        return false;

    // Use the post-decay authority value, tied to this equipped instance. The
    // client can predict presentation, but cannot bypass the six-stack gate.
    if (!State.bEquipped || State.EquippedInstance != AuthInstance ||
        !HK416HeavyHydraulic::HasFullPressure(State.StabilizeStacks))
        return false;

    // Entry does not spend stacks. Pause the existing decay clock for this window.
    if (State.StabilizeStacks > 0 && State.StabilizeDecayAtServerTime > Now)
        State.FrozenDecayRemaining = static_cast<float>(FMath::Clamp(State.StabilizeDecayAtServerTime - Now, 0.25, static_cast<double>(HK416HeavyHydraulic::StabilizeDecaySeconds)));
    else if (State.StabilizeStacks > 0)
        State.FrozenDecayRemaining = HK416HeavyHydraulic::StabilizeDecaySeconds;
    else
        State.FrozenDecayRemaining = 0.f;

    State.StabilizeDecayAtServerTime = 0.;
    State.bEquipped = true;
    State.EquippedInstance = AuthInstance;
    State.HeavyPierceEndServerTime = Now + HK416HeavyHydraulic::HeavyPierceDuration;
    State.LastTransitionCue = 1;
    ++State.Revision;
    ++State.SlotFlashSerial;

    LocalPredictedPierceUntil = 0.;
    LocalPredictedPendingUntil = 0.;

    Char->ForceNetUpdate();
    SetComponentTickEnabled(true);

    if (!IsDedicatedServerComp(this))
    {
        bReceivedInitialState = true;
        HandleStateTransitionCues();
        NotifyStatusTilesIfChanged(true);
        WakePresentationTick();
    }
    return true;
}

void UHK416HeavyHydraulicComponent::ReduceCooldown(float Seconds, bool bNotifyReduction)
{
    if (Seconds <= 0.f)
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return;
    const double Now = ServerClock();
    if (State.CooldownEndServerTime <= Now)
        return;

    State.CooldownEndServerTime = FMath::Max(Now, State.CooldownEndServerTime - static_cast<double>(Seconds));
    ++State.Revision;
    if (bNotifyReduction)
        ++State.SlotFlashSerial;
    Char->ForceNetUpdate();
}

USoundAttenuation* UHK416HeavyHydraulicComponent::GetOrCreate3DAttenuation()
{
    if (!IsValid(Cached3DAttenuation))
    {
        Cached3DAttenuation = NewObject<USoundAttenuation>(this, TEXT("HK416HeavyHyd3DAttenuation"));
        Cached3DAttenuation->Attenuation.bAttenuate = true;
        Cached3DAttenuation->Attenuation.bSpatialize = true;
        Cached3DAttenuation->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
        Cached3DAttenuation->Attenuation.AttenuationShapeExtents = FVector(160.f);
        Cached3DAttenuation->Attenuation.FalloffDistance = 2800.f;
    }
    return Cached3DAttenuation;
}

void UHK416HeavyHydraulicComponent::OnRep_State()
{
    LocalPredictedPierceUntil = 0.;
    LocalPredictedPendingUntil = 0.;
    if (!bReceivedInitialState)
    {
        bReceivedInitialState = true;
        // Late-join / re-relevance snapshot: sync state cleanly without playing stale mode-entry cue!
        if (State.Revision > 0)
        {
            const double Now = ServerClock();
            const double ModeElapsed = (State.HeavyPierceEndServerTime > 0.)
                ? (Now - (State.HeavyPierceEndServerTime - static_cast<double>(HK416HeavyHydraulic::HeavyPierceDuration)))
                : 99.0;
            if (State.LastTransitionCue != 1 || ModeElapsed > 1.0)
            {
                PresentedRevision = State.Revision;
                PresentedPierceEnd = State.HeavyPierceEndServerTime;
            }
        }
    }
    HandleStateTransitionCues();
    NotifyStatusTilesIfChanged(true);
    WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::HandleStateTransitionCues()
{
    if (IsDedicatedServerComp(this) || PresentedRevision == State.Revision)
        return;
    PresentedRevision = State.Revision;

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    const bool bSkipLocalPredictedCue = Char->IsLocallyControlled() && bLocalPredictedCuePlayed;
    bLocalPredictedCuePlayed = false;

    // A stack update also increments Revision, but must not replay the entry cue.
    if (State.LastTransitionCue == 1 && State.HeavyPierceEndServerTime > 0.
        && State.HeavyPierceEndServerTime != PresentedPierceEnd)
    {
        PresentedPierceEnd = State.HeavyPierceEndServerTime;
        if (!bSkipLocalPredictedCue)
        {
            if (!SoundHeavyModeCue)
                SoundHeavyModeCue = LoadObject<USoundBase>(nullptr, HK416HeavyHydraulic::HeavyModeCueSoundPath);
            if (SoundHeavyModeCue)
            {
                if (Char->IsLocallyControlled())
                    UGameplayStatics::PlaySound2D(this, SoundHeavyModeCue, 0.92f, 0.76f);
                else
                    UGameplayStatics::PlaySoundAtLocation(this, SoundHeavyModeCue, Char->GetActorLocation(), 0.80f, 0.76f, 0.f, GetOrCreate3DAttenuation());
            }
            BeginAxialStroke(true);
            ShotHeatKick = 1.0f;
        }
    }
}

void UHK416HeavyHydraulicComponent::NotifyHeavyPierceEnemyHit(const FVector& ImpactPoint)
{
    // Only accepted contacts reach this point. Collapse simultaneous multi-target
    // feedback into one audible confirmation, even when the first target died.
    if (!GetOwner() || !GetOwner()->HasAuthority() || !GetWorld()) return;
    const double Now = GetWorld()->GetTimeSeconds();
    if (Now - LastMeleeHitAudioAt < .032) return;
    LastMeleeHitAudioAt = Now;
    if (GetNetMode() == NM_Standalone)
        MulticastPlayHeavyPierceImpact_Implementation(FVector_NetQuantize(ImpactPoint));
    else
        MulticastPlayHeavyPierceImpact(FVector_NetQuantize(ImpactPoint));
}

void UHK416HeavyHydraulicComponent::MulticastPlayHeavyPierceImpact_Implementation(const FVector_NetQuantize& ImpactPoint)
{
    if (IsDedicatedServerComp(this)) return;
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char) return;
    if (!SoundMeleeHit)
        SoundMeleeHit = LoadObject<USoundBase>(nullptr, HK416HeavyHydraulic::MeleeHitSoundPath);
    if (!SoundMeleeHit) return;
    // Use the same sample, pitch and gain as PlayMeleeHitConfirmation().
    if (Char->IsLocallyControlled())
        UGameplayStatics::PlaySound2D(this, SoundMeleeHit, 1.f, 1.f);
    else
        UGameplayStatics::PlaySoundAtLocation(this, SoundMeleeHit, FVector(ImpactPoint), .94f, 1.f, 0.f, GetOrCreate3DAttenuation());
}

void UHK416HeavyHydraulicComponent::PrepareBeamSlot(int32 SlotIdx)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !CachedBeamMesh || !BeamPool.IsValidIndex(SlotIdx)) return;
    auto& Slot = BeamPool[SlotIdx];
    if (!IsValid(Slot.Mesh))
    {
        const FName CompName(*FString::Printf(TEXT("HK416HeavyPierceBeam_%d"), SlotIdx));
        Slot.Mesh = NewObject<UStaticMeshComponent>(Char, CompName);
        Slot.Mesh->ComponentTags.Add(TagTransientFX);
        Slot.Mesh->SetStaticMesh(CachedBeamMesh);
        Slot.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Slot.Mesh->SetCastShadow(false);
        Slot.Mesh->bReceivesDecals = false;
        Slot.Mesh->bVisibleInRayTracing = false;
        Slot.Mesh->bAffectDynamicIndirectLighting = false;
        Slot.Mesh->bAffectDistanceFieldLighting = false;
        Slot.Mesh->SetCullDistance(18500.f);
        Slot.Mesh->SetBoundsScale(1.35f);
        Slot.Mesh->SetUsingAbsoluteLocation(true);
        Slot.Mesh->SetUsingAbsoluteRotation(true);
        Slot.Mesh->SetUsingAbsoluteScale(true);
        Slot.Mesh->SetupAttachment(Char->GetRootComponent());
        Slot.Mesh->SetVisibility(false);
        Slot.Mesh->RegisterComponent();

        UMaterialInterface* Mat = CachedBeamMat ? CachedBeamMat.Get() : Slot.Mesh->GetMaterial(0);
        if (Mat)
            Slot.MID = Slot.Mesh->CreateDynamicMaterialInstance(0, Mat);
    }

    if (!IsValid(Slot.ImpactLight))
    {
        const FName LightName(*FString::Printf(TEXT("HK416HeavyBeamImpactLight_%d"), SlotIdx));
        Slot.ImpactLight = NewObject<UPointLightComponent>(Char, LightName);
        Slot.ImpactLight->SetCastShadows(false);
        Slot.ImpactLight->bAffectTranslucentLighting = false;
        Slot.ImpactLight->SetAffectGlobalIllumination(false);
        Slot.ImpactLight->SetAffectReflection(false);
        Slot.ImpactLight->SetVolumetricScatteringIntensity(0.f);
        Slot.ImpactLight->SetIntensityUnits(ELightUnits::Lumens);
        Slot.ImpactLight->SetLightColor(FLinearColor(1.f, .66f, .064f));
        Slot.ImpactLight->SetAttenuationRadius(230.f);
        Slot.ImpactLight->SetSourceRadius(5.0f);
        Slot.ImpactLight->MaxDrawDistance = 4500.f;
        Slot.ImpactLight->MaxDistanceFadeRange = 800.f;
        Slot.ImpactLight->SetIntensity(0.f);
        Slot.ImpactLight->SetUsingAbsoluteLocation(true);
        Slot.ImpactLight->SetVisibility(false);
        Slot.ImpactLight->SetupAttachment(Char->GetRootComponent());
        Slot.ImpactLight->RegisterComponent();
    }

}

void UHK416HeavyHydraulicComponent::WarmTrailPool()
{
    // The ownership preloader requests the packages. Resolve resident objects only
    // and register at most one hidden trail per presentation frame.
    static_assert(HydraulicWarmSlots<=BeamPoolSize);
    if (WarmedBeamSlots >= HydraulicWarmSlots) return;
    if (!CachedBeamMesh)
    {
        static const FSoftObjectPath Path(HK416HeavyHydraulic::BeamMeshPath);
        CachedBeamMesh = Cast<UStaticMesh>(Path.ResolveObject());
    }
    if (!CachedBeamMat)
    {
        static const FSoftObjectPath Path(HK416HeavyHydraulic::BeamMatPath);
        CachedBeamMat = Cast<UMaterialInterface>(Path.ResolveObject());
    }
    if (!CachedBeamMesh || !CachedBeamMat) return;
    if (BeamPool.Num() != BeamPoolSize) BeamPool.SetNum(BeamPoolSize);
    PrepareBeamSlot(WarmedBeamSlots++);
}

void UHK416HeavyHydraulicComponent::SpawnHeavyPierceBeam(const FVector& Start, const FVector& End, float InitialAge, bool bFirstPersonOrigin)
{
    if (IsDedicatedServerComp(this))
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetWorld())
        return;

    if (InitialAge >= HK416HeavyHydraulic::BeamTrailTotalDuration || Start.ContainsNaN() || End.ContainsNaN()) return;
    const FVector Delta = End - Start;
    const float DistCM = Delta.Size();
    if (DistCM < 12.f)
        return;

    const float ClampedDistCM = FMath::Min(DistCM, 18000.f);
    const FVector Dir = Delta / DistCM;
    const FVector ClampedEnd = Start + Dir * ClampedDistCM;

    if (!CachedBeamMesh)
        CachedBeamMesh = LoadObject<UStaticMesh>(nullptr, HK416HeavyHydraulic::BeamMeshPath);
    if (!CachedBeamMat)
        CachedBeamMat = LoadObject<UMaterialInterface>(nullptr, HK416HeavyHydraulic::BeamMatPath);
    if (!CachedBeamMesh)
        return;

    if (BeamPool.Num() < BeamPoolSize)
        BeamPool.SetNum(BeamPoolSize);

    // Use a free slot first; never clip the oldest live path just because another
    // slot got a shot with a late network timestamp.
    int32 SlotIdx = NextBeamSlot;
    int32 ColdSlot = INDEX_NONE;
    for (int32 i=0; i<BeamPoolSize; ++i)
    {
        const int32 Candidate = (NextBeamSlot + i) % BeamPoolSize;
        const auto& Entry=BeamPool[Candidate];
        if (!Entry.bActive)
        {
            if (IsValid(Entry.Mesh)) { SlotIdx=Candidate; ColdSlot=INDEX_NONE; break; }
            if (ColdSlot==INDEX_NONE) ColdSlot=Candidate;
        }
        else if (Entry.Age > BeamPool[SlotIdx].Age) SlotIdx=Candidate;
    }
    if(ColdSlot!=INDEX_NONE)SlotIdx=ColdSlot;
    NextBeamSlot = (SlotIdx + 1) % HydraulicWarmSlots;
    FHK416HeavyBeamSlot& Slot = BeamPool[SlotIdx];

    PrepareBeamSlot(SlotIdx);
    if (!IsValid(Slot.Mesh) || !IsValid(Slot.MID)) return;

    const float StkAlpha = static_cast<float>(StabilizeStacks()) / static_cast<float>(HK416HeavyHydraulic::MaxStabilizeStacks);
    Slot.bActive = true;
    Slot.bFirstPersonOrigin = bFirstPersonOrigin;
    Slot.Age = FMath::Max(0.f, InitialAge);
    Slot.LengthM = ClampedDistCM * .01f;
    Slot.StackAlpha = StkAlpha;

    // Sleek high-kinetic molten armor-piercing tracer profile (slightly tighter in 1P ADS to keep optic clear)
    const float RadiusScale = bFirstPersonOrigin
        ? FMath::Lerp(1.03f, 1.30f, StkAlpha)
        : FMath::Lerp(1.12f, 1.38f, StkAlpha);
    const FQuat BeamRot = FRotationMatrix::MakeFromX(Dir).ToQuat();
    Slot.Mesh->SetWorldLocationAndRotation(Start, BeamRot);
    Slot.Mesh->SetWorldScale3D(FVector(Slot.LengthM, RadiusScale, RadiusScale));
    Slot.Mesh->SetVisibility(true);

    const float AdsAlpha = (bFirstPersonOrigin && Char->IsLocallyControlled())
        ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f)
        : 0.f;
    if (IsValid(Slot.MID))
    {
        Slot.MID->SetScalarParameterValue(ParamTrailAge, Slot.Age);
        Slot.MID->SetScalarParameterValue(ParamTrailLengthM, Slot.LengthM);
        Slot.MID->SetScalarParameterValue(ParamStackAlpha, Slot.StackAlpha);
        Slot.MID->SetScalarParameterValue(ParamWakeSeed, float(++WakeSerial % 127u) / 127.f);
        Slot.MID->SetScalarParameterValue(ParamHoldSeconds, HK416HeavyHydraulic::BeamHoldSeconds);
        Slot.MID->SetScalarParameterValue(ParamFadeSeconds, HK416HeavyHydraulic::BeamReleaseSeconds);
        Slot.LastAdsDim = bFirstPersonOrigin ? FMath::Lerp(1.f, .63f, AdsAlpha) : 1.f;
        Slot.MID->SetScalarParameterValue(ParamAdsDim, Slot.LastAdsDim);
    }

    if (IsValid(Slot.ImpactLight))
    {
        const FVector LightPos = ClampedEnd - Dir * FMath::Min(14.f, ClampedDistCM * 0.25f);
        Slot.ImpactLight->SetWorldLocation(LightPos);
        const float Flash = FMath::Exp(-Slot.Age * 14.f) * 140.f;
        Slot.ImpactLight->SetIntensity(Flash);
        Slot.ImpactLight->SetVisibility(Flash > 0.5f);
    }

    WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::UpdateBeams(float DeltaTime, float AdsAlpha)
{
    for (FHK416HeavyBeamSlot& Slot : BeamPool)
    {
        if (!Slot.bActive)
            continue;
        Slot.Age += DeltaTime;
        if (Slot.Age >= HK416HeavyHydraulic::BeamTrailTotalDuration || !IsValid(Slot.Mesh))
        {
            Slot.bActive = false;
            if (IsValid(Slot.Mesh) && Slot.Mesh->IsVisible())
                Slot.Mesh->SetVisibility(false);
            if (IsValid(Slot.ImpactLight) && Slot.ImpactLight->IsVisible())
            {
                Slot.ImpactLight->SetIntensity(0.f);
                Slot.ImpactLight->SetVisibility(false);
            }
            continue;
        }
        if (IsValid(Slot.MID))
        {
            Slot.MID->SetScalarParameterValue(ParamTrailAge, Slot.Age);
            const float Dim = Slot.bFirstPersonOrigin ? FMath::Lerp(1.f, .63f, AdsAlpha) : 1.f;
            if (!FMath::IsNearlyEqual(Slot.LastAdsDim,Dim,.004f))
            {
                Slot.MID->SetScalarParameterValue(ParamAdsDim, Dim);
                Slot.LastAdsDim = Dim;
            }
        }
        if (IsValid(Slot.ImpactLight) && Slot.ImpactLight->IsVisible())
        {
            const float Flash = FMath::Exp(-Slot.Age * 14.f) * 140.f;
            Slot.ImpactLight->SetIntensity(Flash);
            Slot.ImpactLight->SetVisibility(Flash > 0.5f);
        }
    }
}

void UHK416HeavyHydraulicComponent::HideAllBeams()
{
    for (FHK416HeavyBeamSlot& Slot : BeamPool)
    {
        Slot.bActive = false;
        if (IsValid(Slot.Mesh))
            Slot.Mesh->SetVisibility(false);
        if (IsValid(Slot.ImpactLight))
        {
            Slot.ImpactLight->SetIntensity(0.f);
            Slot.ImpactLight->SetVisibility(false);
        }
    }
}

bool UHK416HeavyHydraulicComponent::HasActiveBeams() const
{
    for (const FHK416HeavyBeamSlot& Slot : BeamPool)
        if (Slot.bActive)
            return true;
    return false;
}

void UHK416HeavyHydraulicComponent::TickAuthorityState(double Now)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return;

    bool bDirty = false;

    // 1) Expire 15s Heavy Pierce Mode -> start 15s Cooldown & resume frozen hydraulic stabilize decay!
    if (State.HeavyPierceEndServerTime > 0. && Now >= State.HeavyPierceEndServerTime)
    {
        State.HeavyPierceEndServerTime = 0.;
        State.CooldownEndServerTime = NoAbilityCooldown() ? 0. : (Now + HK416HeavyHydraulic::HeavyPierceCooldown);
        State.LastTransitionCue = 2;
        if (State.StabilizeStacks > 0)
        {
            const float ResumeSec = State.FrozenDecayRemaining > 0.f
                ? FMath::Clamp(State.FrozenDecayRemaining, 0.25f, HK416HeavyHydraulic::StabilizeDecaySeconds)
                : HK416HeavyHydraulic::StabilizeDecaySeconds;
            State.StabilizeDecayAtServerTime = Now + static_cast<double>(ResumeSec);
        }
        bDirty = true;
    }

    // 2) Stack-by-stack decay every 5s when NOT in Heavy Pierce Mode
    if (State.HeavyPierceEndServerTime <= Now && State.StabilizeStacks > 0
        && State.StabilizeDecayAtServerTime > 0. && Now >= State.StabilizeDecayAtServerTime)
    {
        const double Overdue = Now - State.StabilizeDecayAtServerTime;
        const int32 Drop = 1 + FMath::FloorToInt(static_cast<float>(Overdue / HK416HeavyHydraulic::StabilizeDecaySeconds));
        State.StabilizeStacks = FMath::Max(0, State.StabilizeStacks - Drop);
        if (State.StabilizeStacks > 0)
            State.StabilizeDecayAtServerTime += static_cast<double>(Drop) * HK416HeavyHydraulic::StabilizeDecaySeconds;
        else
        {
            State.StabilizeDecayAtServerTime = 0.;
            State.FrozenDecayRemaining = 0.f;
            State.ConsecutiveShots = 0;
        }
        bDirty = true;
    }

    if (bDirty)
    {
        ++State.Revision;
        Char->ForceNetUpdate();
        NotifyStatusTilesIfChanged();
    }
}

void UHK416HeavyHydraulicComponent::NotifyStatusTilesIfChanged(bool bForce)
{
    if (IsDedicatedServerComp(this))
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->IsLocallyControlled())
        return;

    const int32 CurStacks = StabilizeStacks();
    const bool bCurPierce = IsHeavyPierceActive();
    if (bForce || CurStacks != LastNotifiedStacks || bCurPierce != bLastNotifiedPierce)
    {
        LastNotifiedStacks = CurStacks;
        bLastNotifiedPierce = bCurPierce;
        UStatusEffectsComponent::Notify(Char);
    }
}

void UHK416HeavyHydraulicComponent::WakePresentationTick()
{
    if (IsDedicatedServerComp(this))
        return;
    SetComponentTickEnabled(true);
}

void UHK416HeavyHydraulicComponent::NotifyWorldWeaponChanged()
{
    if (IsDedicatedServerComp(this))
        return;
    bWorldMeshesDirty = true;
    RefreshCachedWorldMeshes();
    WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::RefreshCachedWorldMeshes()
{
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = false;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    TInlineComponentArray<USkeletalMeshComponent*> Skels(Char);
    for (USkeletalMeshComponent* Skel : Skels)
    {
        if (Skel && Skel != Char->AKMViewmodel && HK416HeavyHydraulic::InstalledOn(Skel))
            CachedWorldMeshes.Add(Skel);
    }
}

void UHK416HeavyHydraulicComponent::StopSteam()
{
    for (const auto& Vent : SteamVents)
    {
        if (!IsValid(Vent)) continue;
        Vent->SetVariableFloat(TEXT("User.SpawnRate"), 0.f);
        Vent->DeactivateImmediate();
    }
    SteamHost.Reset();
    bSteamEmitting = false;
    VentAge = SteamWindowSeconds;
}

void UHK416HeavyHydraulicComponent::UpdateSteam(float DeltaTime, float AdsAlpha, bool bPierce)
{
    // Predictive mode entry loads only the private derivative, without spawning any particles.
    constexpr float EmitFor = .125f;
    if (VentAge >= SteamWindowSeconds && !bPierce && !bSteamEmitting) return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || IsDedicatedServerComp(this)) return;
    if (!bRequestedSteam)
    {
        bRequestedSteam = true;
        SteamSystem = LoadObject<UNiagaraSystem>(nullptr,HK416HeavyHydraulic::SteamSystemPath);
    }
    if (!SteamSystem || VentAge >= SteamWindowSeconds)
    {
        if (bSteamEmitting || VentAge < SteamWindowSeconds) StopSteam();
        return;
    }
    const float Age = VentAge;
    VentAge += DeltaTime;
    if (VentAge >= SteamWindowSeconds)
    {
        StopSteam();
        return;
    }
    if (Age >= EmitFor)
    {
        // Finish particles in world space without cutting off their flipbooks.
        if (bSteamEmitting)
        {
            for (auto& V : SteamVents)
                if (IsValid(V)) V->SetVariableFloat(TEXT("User.SpawnRate"),0.f);
            bSteamEmitting = false;
        }
        return;
    }
    USkeletalMeshComponent* Host = nullptr;
    bool bFirst = false;
    if (Char->IsLocallyControlled() && Char->bInventoryWeaponReady
        && HK416HeavyHydraulic::InstalledOn(Char->AKMViewmodel)
        && Char->AKMViewmodel->IsVisible() && !Char->AKMViewmodel->bHiddenInGame)
    {
        const auto* Body = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
        if (!Body || !Body->IsThirdPersonViewEnabled())
        {
            Host = Char->AKMViewmodel;
            bFirst = true;
        }
    }
    if (!Host)
    {
        for (const auto& Mesh : CachedWorldMeshes)
            if (auto* WM = Mesh.Get(); WM && WM->IsVisible() && !WM->bHiddenInGame && HK416HeavyHydraulic::InstalledOn(WM))
            {
                Host = WM;
                break;
            }
    }
    if (!Host)
    {
        if (SteamHost.IsValid()) StopSteam();
        return;
    }
    float Fade = 1.f;
    if (!bFirst)
    {
        if (const auto* Cam = UGameplayStatics::GetPlayerCameraManager(this,0))
            Fade = 1.f - FMath::SmoothStep(1000.f,2000.f,float(FVector::Distance(Cam->GetCameraLocation(),Host->GetComponentLocation())));
        if (Fade <= .01f) { StopSteam(); return; }
    }
    const int32 Count = bFirst ? 4 : 2;
    if (SteamHost.Get() != Host)
    {
        if (SteamHost.IsValid() || !SteamVents.IsEmpty())
        {
            const float SavedAge = VentAge;
            StopSteam();
            VentAge = SavedAge;
        }
        SteamHost = Host;
    }
    if (SteamVents.Num()<Count) SteamVents.SetNum(Count);
    // Side window centres in the V12 viewmodel bind pose, converted from the Blender
    // authoring transform. Follow the animated root, independent of camera orientation.
    static const FVector Anchors[] = {
        {3.1794,-58.509,-3.1429}, {7.1641,-58.509,-2.7943},
        {3.2528,-53.209,-2.8353}, {7.0384,-53.209,-2.5041}};
    static const FName RootBone(TEXT("WPN_root"));
    const FTransform World = HK416Attachments::ReferenceMount(Host,RootBone) * Host->GetSocketTransform(RootBone);
    const float Strength = 1.f-FMath::SmoothStep(.025f,EmitFor,Age);
    const float Aim = bFirst ? AdsAlpha : 0.f;
    const FVector Carry = Char->GetVelocity().GetClampedToMaxSize(420.f)*.36f;
    for (int32 I=0; I<Count; ++I)
    {
        UNiagaraComponent* V = SteamVents[I];
        if (!IsValid(V))
        {
            V = NewObject<UNiagaraComponent>(Char);
            Char->AddInstanceComponent(V);
            V->SetAutoActivate(false);
            V->SetAutoDestroy(false);
            V->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
            V->SetAsset(SteamSystem);
            V->SetCastShadow(false);
            V->bReceivesDecals = false;
            V->bVisibleInRayTracing = false;
            V->SetCanEverAffectNavigation(false);
            V->SetCullDistance(2200.f);
            V->ComponentTags.AddUnique(TagTransientFX);
            V->RegisterComponent();
            SteamVents[I] = V;
        }
        const auto FP = bFirst ? EFirstPersonPrimitiveType::FirstPerson : EFirstPersonPrimitiveType::None;
        if (V->FirstPersonPrimitiveType != FP) V->SetFirstPersonPrimitiveType(FP);
        V->SetOnlyOwnerSee(bFirst);
        const float Sign = (I & 1) ? 1.f : -1.f;
        const FVector Dir = World.TransformVectorNoScale(FVector(Sign*.87f, -.29f, -.46f));
        V->SetWorldLocationAndRotation(World.TransformPosition(Anchors[I]),Dir.Rotation());
        V->SetVariableFloat(TEXT("User.SmokeScale"),(bFirst ? .20f : .28f) * (1.f-.22f*Aim));
        V->SetVariableFloat(TEXT("User.SmokeForwardSpeed"),38.f+54.f*Strength);
        V->SetVariableFloat(TEXT("User.SmokeSpreadScale"),2.10f);
        V->SetVariableFloat(TEXT("User.SmokeTailBlend"),.15f);
        V->SetVariableFloat(TEXT("User.SightProtection"),FMath::Lerp(.32f,.96f,Aim));
        V->SetVariableVec3(TEXT("User.SmokeDrift"),Carry + FVector(0.,0.,9.));
        V->SetVariableLinearColor(TEXT("User.Smoke Color"), FLinearColor(1.f,1.f,1.f,.38f*Fade*(1.f-.60f*Aim)));
        // Sampled by InitializeParticle only. Restarting the jet never brightens
        // an existing wisp or extends its lifetime through the next five seconds.
        V->SetVariableFloat(TEXT("User.HHSteamSecondsLeft"),SteamWindowSeconds-Age);
        V->SetVariableFloat(TEXT("User.SpawnRate"),(bFirst ? 42.f : 30.f) * Strength * Fade);
        if (!V->IsActive()) V->Activate(false);
    }
    bSteamEmitting = true;
}

void UHK416HeavyHydraulicComponent::ResetHydraulicPresentation()
{
    StopSteam();
    CurrentHeatGlow = ShotHeatKick = 0.f;
    IdlePhase = IdleBlend = 0.f;
    StartTravelCM = CurrentTravelCM = 0.f;
    StrokeAge = 1.f;
    bHeavyStroke = false;
    // Clear existing instances before dropping references. Never create one just for cleanup.
    auto ResetCache = [](FHK416HeavyHydraulicMIDCache& Cache)
    {
        if (auto* Mesh = Cache.Mesh.Get(); Mesh && !Mesh->IsBeingDestroyed())
            DriveHydraulicSlide(Mesh, 0.f);
        if (IsValid(Cache.PistonMID))
        {
            Cache.PistonMID->SetVectorParameterValue(ParamPistonWorldOffset, FLinearColor::Black);
            Cache.PistonMID->SetVectorParameterValue(ParamLowerOffset, FLinearColor::Black);
        }
        for (auto* Mid : {Cache.GaugeMID.Get(), Cache.PistonMID.Get(), Cache.ThermalCoreMID.Get()})
            if (IsValid(Mid))
                Mid->SetVectorParameterValue(ParamHydraulicPulse, FLinearColor::Black);
        for (auto* Mid : {Cache.ThermalBarrelMID.Get(), Cache.ThermalCoreMID.Get()})
        {
            if (!IsValid(Mid)) continue;
            Mid->SetScalarParameterValue(ParamHeatGlow, 0.f);
            Mid->SetScalarParameterValue(ParamPierceMode, 0.f);
            Mid->SetScalarParameterValue(ParamAdsDim, 1.f);
        }
        Cache = FHK416HeavyHydraulicMIDCache();
    };
    ResetCache(FirstPersonCache);
    for (auto& Cache : ThirdPersonCaches)
        ResetCache(Cache);
}

void UHK416HeavyHydraulicComponent::PushParametersToMesh(USkeletalMeshComponent* Mesh, FHK416HeavyHydraulicMIDCache& Cache,
    float HeatGlow, float PierceMode, const FLinearColor& Pulse, float TravelCM)
{
    if (Cache.Mesh.Get() != Mesh)
    {
        Cache = FHK416HeavyHydraulicMIDCache();
        Cache.Mesh = Mesh;
        Cache.GaugeSlotIdx = FindSlotIndexByName(Mesh, SlotPressureGauge);
        Cache.PistonSlotIdx = FindSlotIndexByName(Mesh, SlotHydraulicPistons);
        Cache.ThermalBarrelSlotIdx = FindSlotIndexByName(Mesh, SlotThermalBarrel);
        Cache.ThermalCoreSlotIdx = FindSlotIndexByName(Mesh, SlotThermalCore);
    }

    // Rebind after a viewmodel or outfit material refresh, even on a steady stack.
    const auto* OldPiston = Cache.PistonMID.Get();
    const auto* OldGauge = Cache.GaugeMID.Get();
    const auto* OldCore = Cache.ThermalCoreMID.Get();
    const auto* OldBarrel = Cache.ThermalBarrelMID.Get();
    auto* Piston = EnsureCachedSlotMID(Mesh, Cache.PistonSlotIdx, Cache.PistonMID);
    auto* Gauge = EnsureCachedSlotMID(Mesh, Cache.GaugeSlotIdx, Cache.GaugeMID);
    auto* Core = EnsureCachedSlotMID(Mesh, Cache.ThermalCoreSlotIdx, Cache.ThermalCoreMID);
    auto* Barrel = EnsureCachedSlotMID(Mesh, Cache.ThermalBarrelSlotIdx, Cache.ThermalBarrelMID);

    const bool bHasSlide = DriveHydraulicSlide(Mesh, TravelCM);
    if (Piston && !bHasSlide)
    {
        // Legacy assets only. Convert a bind-space displacement through the same
        // reference mount as the rigid geometry. Never add WPO on top of a morph.
        static const FName RootBone(TEXT("WPN_root"));
        const FTransform BindToWorld = HK416Attachments::ReferenceMount(Mesh,RootBone) * Mesh->GetSocketTransform(RootBone);
        const FVector Offset = BindToWorld.TransformVector(FVector(0., TravelCM, 0.));
        if (OldPiston != Piston || !Offset.Equals(Cache.LastPistonOffset, .0001f)
            || (TravelCM == 0.f && !Cache.LastPistonOffset.IsZero()))
        {
            const FLinearColor Axial(Offset.X, Offset.Y, Offset.Z, 0.f);
            Piston->SetVectorParameterValue(ParamPistonWorldOffset, Axial);
            Piston->SetVectorParameterValue(ParamLowerOffset, Axial);
            Cache.LastPistonOffset = Offset;
        }
    }
    if (OldPiston != Piston || OldGauge != Gauge || OldCore != Core || !Cache.LastPulse.Equals(Pulse, .001f))
    {
        for (auto* Mid : {Piston, Gauge, Core})
            if (Mid)
                Mid->SetVectorParameterValue(ParamHydraulicPulse, Pulse);
        Cache.LastPulse = Pulse;
    }

    if (OldBarrel != Barrel || OldCore != Core || FMath::Abs(HeatGlow - Cache.LastHeatGlow) > .006f
        || (HeatGlow == 0.f && Cache.LastHeatGlow != 0.f)
        || PierceMode != Cache.LastPierceMode || FMath::Abs(Pulse.A - Cache.LastAdsDim) > .015f)
    {
        for (auto* Mid : {Barrel, Core})
        {
            if (!Mid) continue;
            Mid->SetScalarParameterValue(ParamHeatGlow, HeatGlow);
            Mid->SetScalarParameterValue(ParamPierceMode, PierceMode);
            Mid->SetScalarParameterValue(ParamAdsDim, Pulse.A);
        }
        Cache.LastHeatGlow = HeatGlow;
        Cache.LastPierceMode = PierceMode;
        Cache.LastAdsDim = Pulse.A;
    }
}

void UHK416HeavyHydraulicComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetWorld())
    {
        SetComponentTickEnabled(false);
        return;
    }
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
    {
        HandleOwnerDeath();
        return;
    }

    const double Now = ServerClock();
    if (Char->HasAuthority())
        TickAuthorityState(Now);

    if (IsDedicatedServerComp(this))
    {
        const bool bNeedAuthTick = State.HeavyPierceEndServerTime > Now || State.StabilizeStacks > 0;
        if (!bNeedAuthTick)
            SetComponentTickEnabled(false);
        return;
    }

    // Expire unconfirmed local prediction cleanly
    if (LocalPredictedPendingUntil > 0. && Now >= LocalPredictedPendingUntil)
    {
        LocalPredictedPierceUntil = 0.;
        LocalPredictedPendingUntil = 0.;
    }

    NotifyStatusTilesIfChanged();

    const float WorldTime = Char->GetWorld()->GetTimeSeconds();
    if (bWorldMeshesDirty || WorldTime >= NextWorldMeshScanTime)
    {
        RefreshCachedWorldMeshes();
        NextWorldMeshScanTime = WorldTime + 1.5f;
    }

    const bool bPierce = IsHeavyPierceActive();
    const float StackNorm = static_cast<float>(StabilizeStacks()) / static_cast<float>(HK416HeavyHydraulic::MaxStabilizeStacks);
    ShotHeatKick = FMath::Max(0.f, ShotHeatKick - DeltaTime * 1.45f);
    const float TargetHeat = FMath::Clamp(FMath::Max(StackNorm * 0.85f, bPierce ? 1.0f : 0.f) + ShotHeatKick * 0.25f, 0.f, 1.f);
    CurrentHeatGlow = FMath::FInterpTo(CurrentHeatGlow, TargetHeat, DeltaTime, bPierce ? 8.0f : 4.5f);

    if (TargetHeat == 0.f && CurrentHeatGlow < .005f)
        CurrentHeatGlow = 0.f;

    const float Drive = bHeavyStroke ? FMath::Lerp(.042f, .028f, StackNorm) : FMath::Lerp(.028f, .018f, StackNorm);
    const float Hold = bHeavyStroke ? FMath::Lerp(.033f, .024f, StackNorm) : FMath::Lerp(.014f, .009f, StackNorm);
    const float Return = bHeavyStroke ? FMath::Lerp(.107f, .080f, StackNorm) : FMath::Lerp(.054f, .035f, StackNorm);
    const float Duration = Drive + Hold + Return;
    const float Rest = bPierce ? .42f : 0.f;
    const float Peak = bHeavyStroke ? FMath::Lerp(3.15f, HydraulicFullStrokeCM, StackNorm) : FMath::Lerp(2.4f, 3.9f, StackNorm);
    const float Age = FMath::Min(1.f, StrokeAge + DeltaTime);
    // If a long frame crosses the drive endpoint, show that endpoint once.
    const float MotionAge = StrokeAge < Drive && Age >= Drive ? Drive : Age;
    StrokeAge = Age;

    const bool bIdleEnabled = IsEquipped();
    const float AdsAlpha = Char->IsLocallyControlled() ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f) : 0.f;
    const float CyclesPerSec = 1.f + 1.14f * StackNorm + (bPierce ? .25f : 0.f);
    IdlePhase = FMath::Frac(IdlePhase + DeltaTime * CyclesPerSec);
    const float ResumeAt = FMath::Max(.16f, Duration + .01f);
    IdleBlend = bIdleEnabled ? FMath::SmoothStep(ResumeAt, ResumeAt + .33f, Age) : 0.f;
    const float IdleRange = FMath::Lerp(1.75f, 3.40f, StackNorm) * FMath::Lerp(1.f, .86f, AdsAlpha);
    if (MotionAge < Drive)
        CurrentTravelCM = FMath::Lerp(StartTravelCM, Peak, FMath::SmoothStep(0.f, Drive, MotionAge));
    else if (MotionAge < Duration)
        CurrentTravelCM = FMath::Lerp(Peak, Rest, FMath::SmoothStep(Drive + Hold, Duration, MotionAge));
    else
        CurrentTravelCM = Rest + IdleBlend * IdleRange * AxialCycle(IdlePhase);

    const float Phase = FMath::Min(1.f, Age / Duration);
    const float Flash = (1.f - FMath::SmoothStep(.67f, 1.f, Phase))
        * (bHeavyStroke ? 1.f : FMath::Lerp(.32f, .82f, StackNorm));

    const float PierceParam = bPierce ? 1.0f : 0.0f;
    const float AdsDim1P = FMath::Lerp(1.0f, 0.62f, AdsAlpha);

    bool bAnyVisual = false;
    if (Char->IsLocallyControlled() && Char->bInventoryWeaponReady && HK416HeavyHydraulic::InstalledOn(Char->AKMViewmodel))
    {
        PushParametersToMesh(Char->AKMViewmodel, FirstPersonCache, CurrentHeatGlow, PierceParam,
                             FLinearColor(StackNorm, Phase, Flash, AdsDim1P), CurrentTravelCM);
        bAnyVisual = true;
    }

    if (ThirdPersonCaches.Num() != CachedWorldMeshes.Num())
        ThirdPersonCaches.SetNum(CachedWorldMeshes.Num());
    for (int32 i = 0; i < CachedWorldMeshes.Num(); ++i)
    {
        USkeletalMeshComponent* WM = CachedWorldMeshes[i].Get();
        if (IsValid(WM) && HK416HeavyHydraulic::InstalledOn(WM))
        {
            PushParametersToMesh(WM, ThirdPersonCaches[i], CurrentHeatGlow, PierceParam,
                                 FLinearColor(StackNorm, Phase, Flash, 1.f), CurrentTravelCM);
            bAnyVisual = true;
        }
    }

    if (bIdleEnabled && bAnyVisual && (StackNorm>0.f || bPierce)) WarmTrailPool();
    UpdateSteam(DeltaTime, AdsAlpha, bPierce);
    UpdateBeams(DeltaTime, AdsAlpha);

    const bool bNeedAuthTick = Char->HasAuthority() && (State.HeavyPierceEndServerTime > Now || State.StabilizeStacks > 0);
    const bool bTransient = bPierce || CurrentHeatGlow > 0.005f || ShotHeatKick > 0.005f
        || Age < .19f || VentAge < SteamWindowSeconds || bSteamEmitting || HasActiveBeams();
    // Keep the existing presentation tick alive at zero stacks, but only as
    // long as an equipped mesh needs it. No idle work on the dedicated server.
    if (!bNeedAuthTick && !bTransient && !(bAnyVisual && bIdleEnabled))
        SetComponentTickEnabled(false);
}

void UHK416HeavyHydraulicComponent::HandleOwnerDeath()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    LocalPredictedPierceUntil = 0.;
    LocalPredictedPendingUntil = 0.;
    bLocalPredictedCuePlayed = false;
    ResetHydraulicPresentation();

    if (Char && Char->HasAuthority())
    {
        const bool bChanged = State.StabilizeStacks != 0 || State.HeavyPierceEndServerTime > 0. || State.CooldownEndServerTime > 0.;
        State.StabilizeStacks = 0;
        State.ConsecutiveShots = 0;
        State.StabilizeDecayAtServerTime = 0.;
        State.FrozenDecayRemaining = 0.f;
        State.HeavyPierceEndServerTime = 0.;
        State.CooldownEndServerTime = 0.;
        State.LastTransitionCue = 0;
        if (bChanged)
        {
            ++State.Revision;
            Char->ForceNetUpdate();
        }
    }

    HideAllBeams();
    ThirdPersonCaches.Reset();
    CachedWorldMeshes.Reset();
    NotifyStatusTilesIfChanged(true);
    SetComponentTickEnabled(false);
}

void UHK416HeavyHydraulicComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ResetHydraulicPresentation();
    HideAllBeams();
    for (const auto& Vent : SteamVents)
        if (IsValid(Vent)) Vent->DestroyComponent();
    SteamVents.Reset();
    Super::EndPlay(EndPlayReason);
}

// Static accessors
const UHK416HeavyHydraulicComponent* UHK416HeavyHydraulicComponent::From(const UColdSteelStatusModel* Model)
{
    const AActor* Pawn = Model ? Model->RuntimePawn() : nullptr;
    return Pawn ? Pawn->FindComponentByClass<UHK416HeavyHydraulicComponent>() : nullptr;
}

const UHK416HeavyHydraulicComponent* UHK416HeavyHydraulicComponent::FromActor(const AActor* Actor)
{
    return Actor ? Actor->FindComponentByClass<UHK416HeavyHydraulicComponent>() : nullptr;
}

bool UHK416HeavyHydraulicComponent::IsHeavyPierceActiveFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp && Comp->IsHeavyPierceActive();
}

float UHK416HeavyHydraulicComponent::RecoilMultiplierFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp ? Comp->RecoilMultiplier() : 1.f;
}

float UHK416HeavyHydraulicComponent::ArmorPenetrationBonusFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp ? Comp->ArmorPenetrationBonus() : 0.f;
}
