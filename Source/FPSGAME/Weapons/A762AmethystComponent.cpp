#include "A762AmethystComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "A762Amethyst.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

namespace
{
constexpr int32 MaxMistWisps = 6;
constexpr float ConductionWaveDuration = 0.48f;
}

UA762AmethystComponent::UA762AmethystComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UA762AmethystComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UA762AmethystComponent, State);
}

double UA762AmethystComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.);
}

void UA762AmethystComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    Profile = InProfile;
    const FColdSteelItem* Item = InProfile && !InProfile->ActiveProductionTool() ? InProfile->ActiveFirearm() : nullptr;
    const UGunsmithSystem* Gunsmith = InProfile && InProfile->GetGameInstance()
        ? InProfile->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;

    FString NextInstance;
    if (Item && A762Amethyst::InstalledOnItem(*Item, Gunsmith))
        NextInstance = Item->InstanceId;

    const bool bChanged = (NextInstance != EquippedInstance);
    EquippedInstance = MoveTemp(NextInstance);

    if (GetOwner() && GetOwner()->HasAuthority())
    {
        bool bDirty = false;
        const bool bNowEquipped = !EquippedInstance.IsEmpty();
        if (State.bEquipped != bNowEquipped)
        {
            State.bEquipped = bNowEquipped;
            bDirty = true;
        }
        if (bNowEquipped)
        {
            // Equipping a different A762 Amethyst rifle instance starts a clean focus state;
            // re-equipping the SAME rifle instance seamlessly resumes its preserved 600s stacks!
            if (State.Instance != EquippedInstance)
            {
                State.Instance = EquippedInstance;
                State.Stacks = 0;
                State.EndServerTime = 0.;
                bDirty = true;
            }
            if (State.bMagDimmed)
            {
                State.bMagDimmed = false;
                bDirty = true;
            }
        }
        else if (!State.Instance.IsEmpty())
        {
            // Preserve 600s stacks across weapon/tool swaps ONLY while the tracked rifle remains
            // equipped in an equipment slot (Place == 1) with the Amethyst body installed;
            // unequipping the weapon (backpack/compartment/warehouse/drop) clears stacks immediately.
            const FColdSteelItem* Owned = InProfile ? InProfile->FindItem(State.Instance) : nullptr;
            const bool bStillValid = Owned && Owned->Place == 1
                && A762Amethyst::InstalledOnItem(*Owned, Gunsmith) && RemainingSeconds() > 0.f;
            if (!bStillValid)
            {
                State.Instance.Reset();
                State.Stacks = 0;
                State.EndServerTime = 0.;
                bDirty = true;
            }
            if (State.bMagDimmed)
            {
                State.bMagDimmed = false;
                bDirty = true;
            }
        }
        if (bDirty)
        {
            ++State.Revision;
            GetOwner()->ForceNetUpdate();
        }
    }
    else if (const APawn* P = Cast<APawn>(GetOwner()); P && P->IsLocallyControlled())
    {
        // Close the 2s client-profile upload window: if the locally controlled client unequips the
        // tracked A762 (Place != 1 or Amethyst body removed), notify the server immediately so a
        // quick unequip -> re-equip cannot keep stale server stacks.
        if (State.Stacks > 0 && !State.Instance.IsEmpty() && !HasEquippedTrackedWeapon()
            && (LastUnequipReportedInstance != State.Instance || LastUnequipReportedRevision != State.Revision))
        {
            LastUnequipReportedInstance = State.Instance;
            LastUnequipReportedRevision = State.Revision;
            ServerClearStacksOnUnequip(State.Instance);
        }
    }

    if (bChanged)
    {
        FireHeat = 0.f;
        ConductionWaveProgress = -1.f;
        DisplayedMagEnergy = 1.f;
        FirstPersonMIDs = FA762AmethystMeshMIDSet();
        ThirdPersonMIDs.Reset();
        CachedWorldMeshes.Reset();
        bWorldMeshesDirty = true;
        if (EquippedInstance.IsEmpty())
            HideAllMist();
        else
            PrewarmMistPool();
    }

    const bool bShouldTick = !EquippedInstance.IsEmpty() || State.bEquipped || State.Stacks > 0 || ConductionWaveProgress >= 0.f;
    PrimaryComponentTick.TickInterval = (!EquippedInstance.IsEmpty() || State.bEquipped) ? 0.f : 0.25f;
    SetComponentTickEnabled(bShouldTick);
    SyncStatusTile();
}

bool UA762AmethystComponent::IsEquipped() const
{
    const auto* Health = GetOwner() ? GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    if (Health && Health->IsDead())
        return false;
    if (Profile.IsValid())
    {
        if (EquippedInstance.IsEmpty())
            return false;
        const FColdSteelItem* Item = !Profile->ActiveProductionTool() ? Profile->ActiveFirearm() : nullptr;
        return Item && Item->InstanceId == EquippedInstance;
    }
    if (!EquippedInstance.IsEmpty())
        return true;
    return State.bEquipped && !State.Instance.IsEmpty();
}

bool UA762AmethystComponent::IsEquippedFor(const FString& Instance) const
{
    return !Instance.IsEmpty() && IsEquipped() && (EquippedInstance == Instance || State.Instance == Instance);
}

float UA762AmethystComponent::RemainingSeconds() const
{
    if (State.Stacks <= 0 || State.EndServerTime <= 0.)
        return 0.f;
    return static_cast<float>(FMath::Max(0., State.EndServerTime - ServerClock()));
}

bool UA762AmethystComponent::HasEquippedTrackedWeapon() const
{
    if (State.Instance.IsEmpty())
        return false;
    // Remote simulated proxies hold no local profile; trust server-replicated State.
    if (!Profile.IsValid())
        return true;
    const FColdSteelItem* Owned = Profile->FindItem(State.Instance);
    if (!Owned || Owned->Place != 1)
        return false;
    const UGunsmithSystem* Gunsmith = Profile->GetGameInstance()
        ? Profile->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    return A762Amethyst::InstalledOnItem(*Owned, Gunsmith);
}

int32 UA762AmethystComponent::StoredStacks() const
{
    const auto* Health = GetOwner() ? GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    if (Health && Health->IsDead())
        return 0;
    if (Profile.IsValid() && !HasEquippedTrackedWeapon())
        return 0;
    return RemainingSeconds() > 0.f ? FMath::Clamp(State.Stacks, 0, A762Amethyst::MaxStacks) : 0;
}

int32 UA762AmethystComponent::ActiveStacks() const
{
    if (!IsEquipped())
        return 0;
    return StoredStacks();
}

bool UA762AmethystComponent::ShouldDrainMana() const
{
    return IsEquipped() && ActiveStacks() == 0;
}

float UA762AmethystComponent::PhysicalDamageMultiplier() const
{
    return 1.f + A762Amethyst::PhysicalDamagePerStack * static_cast<float>(ActiveStacks());
}

float UA762AmethystComponent::FireRateMultiplier() const
{
    return 1.f + A762Amethyst::FireRatePerStack * static_cast<float>(ActiveStacks());
}

float UA762AmethystComponent::CritRateBonusPercent() const
{
    return ActiveStacks() >= A762Amethyst::CritMilestoneStacks ? A762Amethyst::CritMilestonePercent : 0.f;
}

float UA762AmethystComponent::StabilityBonus() const
{
    return ActiveStacks() >= A762Amethyst::HandlingMilestoneStacks ? A762Amethyst::StabilityMilestoneBonus : 0.f;
}

float UA762AmethystComponent::RecoilMultiplier() const
{
    return ActiveStacks() >= A762Amethyst::HandlingMilestoneStacks ? A762Amethyst::RecoilMilestoneMultiplier : 1.f;
}

float UA762AmethystComponent::ReloadSpeedMultiplier() const
{
    return ActiveStacks() >= A762Amethyst::ReloadMilestoneStacks ? A762Amethyst::ReloadSpeedMilestoneMultiplier : 1.f;
}

float UA762AmethystComponent::MoveSpeedMultiplier() const
{
    return ActiveStacks() >= A762Amethyst::MoveMilestoneStacks ? A762Amethyst::MoveSpeedMilestoneMultiplier : 1.f;
}

const UA762AmethystComponent* UA762AmethystComponent::From(const UColdSteelStatusModel* Model)
{
    const AFPSGAMECharacter* Pawn = Model ? Model->RuntimePawn() : nullptr;
    return Pawn ? Pawn->FindComponentByClass<UA762AmethystComponent>() : nullptr;
}

const UA762AmethystComponent* UA762AmethystComponent::ForItem(const UColdSteelStatusModel* Model, const FColdSteelItem& Item)
{
    const UA762AmethystComponent* Comp = From(Model);
    return Comp && Comp->IsEquippedFor(Item.InstanceId) ? Comp : nullptr;
}

void UA762AmethystComponent::NotifyKill()
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || !IsEquipped())
        return;

    const int32 Base = RemainingSeconds() > 0.f ? FMath::Clamp(State.Stacks, 0, A762Amethyst::MaxStacks) : 0;
    State.Instance = EquippedInstance;
    State.Stacks = FMath::Min(A762Amethyst::MaxStacks, Base + 1);
    State.EndServerTime = ServerClock() + static_cast<double>(A762Amethyst::StackDurationSeconds);
    ++State.Revision;
    GetOwner()->ForceNetUpdate();

    // Also bump resonant energy flash on kill
    FireHeat = FMath::Min(1.f, FireHeat + 0.28f);
    FireHeatCooldown = 0.45f;
    PrimaryComponentTick.TickInterval = 0.f;
    SetComponentTickEnabled(true);

    SyncStatusTile();
    RefreshCharacterStats();
}

void UA762AmethystComponent::NotifyShot()
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
        return;
    FireHeat = FMath::Min(1.f, FireHeat + 0.14f);
    FireHeatCooldown = 0.28f;
    PrimaryComponentTick.TickInterval = 0.f;
    SetComponentTickEnabled(true);
}

void UA762AmethystComponent::NotifyReloadMagOut()
{
    if (!IsEquipped())
        return;
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        State.bMagDimmed = true;
        ++State.Revision;
        GetOwner()->ForceNetUpdate();
    }
    else if (const APawn* P = Cast<APawn>(GetOwner()); P && P->IsLocallyControlled())
    {
        State.bMagDimmed = true;
        ServerReportReloadEvent(true, false);
    }
    PrimaryComponentTick.TickInterval = 0.f;
    SetComponentTickEnabled(true);
}

void UA762AmethystComponent::NotifyReloadMagInsert()
{
    if (!IsEquipped())
        return;
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        State.bMagDimmed = false;
        ++State.ReloadPulseRevision;
        State.LastReloadPulseServerTime = ServerClock();
        ++State.Revision;
        GetOwner()->ForceNetUpdate();
        PresentedReloadPulseRevision = State.ReloadPulseRevision;
        StartLocalConductionWave(true);
    }
    else if (const APawn* P = Cast<APawn>(GetOwner()); P && P->IsLocallyControlled())
    {
        State.bMagDimmed = false;
        StartLocalConductionWave(true);
        ServerReportReloadEvent(false, true);
    }
    PrimaryComponentTick.TickInterval = 0.f;
    SetComponentTickEnabled(true);
}

void UA762AmethystComponent::ServerReportReloadEvent_Implementation(bool bMagDimmed, bool bTriggerPulse)
{
    if (!IsEquipped())
        return;
    State.bMagDimmed = bMagDimmed;
    if (bTriggerPulse)
    {
        ++State.ReloadPulseRevision;
        State.LastReloadPulseServerTime = ServerClock();
    }
    ++State.Revision;
    if (GetOwner())
        GetOwner()->ForceNetUpdate();
}

void UA762AmethystComponent::ServerClearStacksOnUnequip_Implementation(const FString& UnequippedInstance)
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || UnequippedInstance.IsEmpty())
        return;
    if (State.Instance != UnequippedInstance || (State.Stacks <= 0 && State.EndServerTime <= 0.))
        return;
    State.Instance.Reset();
    State.Stacks = 0;
    State.EndServerTime = 0.;
    State.bMagDimmed = false;
    ++State.Revision;
    GetOwner()->ForceNetUpdate();
    SyncStatusTile();
    RefreshCharacterStats();
}

void UA762AmethystComponent::NotifyWorldWeaponChanged()
{
    FirstPersonMIDs = FA762AmethystMeshMIDSet();
    ThirdPersonMIDs.Reset();
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = true;
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocalAmethyst = Char && Char->IsLocallyControlled() && A762Amethyst::InstalledOn(Char->AKMViewmodel);
    if (!bLocalAmethyst && EquippedInstance.IsEmpty() && !State.bEquipped)
        HideAllMist();
    if (bLocalAmethyst || !EquippedInstance.IsEmpty() || State.bEquipped || State.Stacks > 0)
    {
        PrimaryComponentTick.TickInterval = 0.f;
        SetComponentTickEnabled(true);
    }
}

void UA762AmethystComponent::HandleOwnerDeath()
{
    const bool bHad = State.Stacks > 0 || State.EndServerTime > 0. || State.bMagDimmed;
    if (GetOwner() && GetOwner()->HasAuthority() && bHad)
    {
        State.Stacks = 0;
        State.EndServerTime = 0.;
        State.bMagDimmed = false;
        if (!State.bEquipped)
            State.Instance.Reset();
        ++State.Revision;
        GetOwner()->ForceNetUpdate();
    }
    FireHeat = 0.f;
    FireHeatCooldown = 0.f;
    MagSurgeBonus = 0.f;
    ConductionWaveProgress = -1.f;
    HideAllMist();
    SyncStatusTile();
}

void UA762AmethystComponent::ClearStacks(bool bForceReapply)
{
    const bool bHad = State.Stacks > 0 || State.EndServerTime > 0.;
    if (GetOwner() && GetOwner()->HasAuthority() && bHad)
    {
        State.Stacks = 0;
        State.EndServerTime = 0.;
        State.bMagDimmed = false;
        if (!State.bEquipped)
            State.Instance.Reset();
        ++State.Revision;
        GetOwner()->ForceNetUpdate();
    }
    if (bHad || bForceReapply)
    {
        SyncStatusTile();
        RefreshCharacterStats();
    }
}

void UA762AmethystComponent::SyncStatusTile()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;
    // Never mutate local status tiles from a remote teammate's simulated proxy.
    if (!Char->HasAuthority() && !Char->IsLocallyControlled())
        return;
    auto* Display = UStatusEffectsComponent::GetOrCreate(Char);
    if (!Display)
        return;
    const int32 Stacks = StoredStacks();
    const float Rem = RemainingSeconds();
    if (Stacks > 0 && Rem > 0.f)
    {
        Display->SetTimed(A762Amethyst::StatusTileType, Rem, Stacks);
        LastPublishedTileStacks = Stacks;
    }
    else if (LastPublishedTileStacks != 0)
    {
        Display->Remove(A762Amethyst::StatusTileType);
        LastPublishedTileStacks = 0;
    }
}

void UA762AmethystComponent::RefreshCharacterStats()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;
    // Multiplayer guard: on a remote simulated proxy (!HasAuthority && !IsLocallyControlled),
    // NEVER fall back to GameInstance->GetSubsystem<UColdSteelStatusModel>(), which is the
    // local player's profile singleton and would overwrite the remote teammate's pawn!
    UColdSteelStatusModel* Model = const_cast<UColdSteelStatusModel*>(Profile.Get());
    if (!Model && Char->HasAuthority())
        Model = Char->GetNetShadowProfile();
    if (!Model && Char->IsLocallyControlled() && Char->GetGameInstance())
        Model = Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Model)
        return;
    Char->ApplyColdSteelProfile(Model);
    if (Char->IsLocallyControlled())
        Model->OnChanged.Broadcast();
}

void UA762AmethystComponent::StartLocalConductionWave(bool bPlayAudio)
{
    if (GetNetMode() == NM_DedicatedServer)
        return;
    ConductionWaveProgress = 0.f;
    MagSurgeBonus = 0.45f;
    DisplayedMagEnergy = 1.35f;
    FireHeat = FMath::Min(1.f, FireHeat + 0.35f);
    FireHeatCooldown = 0.40f;
    PrimaryComponentTick.TickInterval = 0.f;
    SetComponentTickEnabled(true);

    if (!bPlayAudio || !GetWorld())
        return;
    if (!ReloadChimeSound)
        ReloadChimeSound = Cast<USoundBase>(FSoftObjectPath(A762Amethyst::ReloadChimeSoundPath).ResolveObject());
    if (!ReloadChimeSound)
        ReloadChimeSound = LoadObject<USoundBase>(nullptr, A762Amethyst::ReloadChimeSoundPath);
    if (!ReloadChimeSound)
        return;

    const auto* Pawn = Cast<APawn>(GetOwner());
    if (Pawn && Pawn->IsLocallyControlled())
    {
        UGameplayStatics::PlaySound2D(this, ReloadChimeSound, 0.56f, FMath::FRandRange(0.98f, 1.03f));
    }
    else if (GetOwner())
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, ReloadChimeSound, GetOwner()->GetActorLocation() + FVector(0.f, 0.f, 60.f), EColdSteelAudioTier::SkillAndMagic, 0.48f, FMath::FRandRange(0.97f, 1.03f));
    }
}

void UA762AmethystComponent::OnRep_State()
{
    const bool bStacksChanged = (PresentedStacks != State.Stacks);
    PresentedStacks = State.Stacks;

    // Late-join ghost VFX guard: never replay stale conduction waves older than 1.0s!
    if (State.ReloadPulseRevision != PresentedReloadPulseRevision)
    {
        PresentedReloadPulseRevision = State.ReloadPulseRevision;
        const bool bStale = State.LastReloadPulseServerTime > 0. && (ServerClock() - State.LastReloadPulseServerTime) > 1.0;
        const auto* Pawn = Cast<APawn>(GetOwner());
        if (!bStale && !(Pawn && Pawn->IsLocallyControlled()))
            StartLocalConductionWave(true);
    }

    bWorldMeshesDirty = true;
    const bool bWantTick = !EquippedInstance.IsEmpty() || State.bEquipped || State.Stacks > 0 || ConductionWaveProgress >= 0.f;
    PrimaryComponentTick.TickInterval = (!EquippedInstance.IsEmpty() || State.bEquipped) ? 0.f : 0.25f;
    SetComponentTickEnabled(bWantTick);
    SyncStatusTile();
    if (bStacksChanged)
        RefreshCharacterStats();
}

void UA762AmethystComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    // 1) Server-authoritative expiration, death/unequip clearing & interrupted-reload mag-dim recovery
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        const auto* Health = GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
        if (State.Stacks > 0 && ((Health && Health->IsDead()) || RemainingSeconds() <= 0.f
            || (Profile.IsValid() && !HasEquippedTrackedWeapon())))
            ClearStacks(true);
        if (State.bMagDimmed)
        {
            if (const auto* OwnerChar = Cast<AFPSGAMECharacter>(GetOwner()); OwnerChar && OwnerChar->IsLocallyControlled() && !OwnerChar->IsReloading())
            {
                State.bMagDimmed = false;
                ++State.Revision;
                GetOwner()->ForceNetUpdate();
            }
        }
    }
    else if (State.bMagDimmed)
    {
        if (const auto* OwnerChar = Cast<AFPSGAMECharacter>(GetOwner()); OwnerChar && OwnerChar->IsLocallyControlled() && !OwnerChar->IsReloading())
        {
            State.bMagDimmed = false;
            ServerReportReloadEvent(false, false);
        }
    }

    // 2) Dedicated Server stops here — zero MID / particle / audio overhead!
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        if (State.Stacks <= 0)
            SetComponentTickEnabled(false);
        else
            PrimaryComponentTick.TickInterval = 0.25f;
        return;
    }

    UpdatePresentation(DeltaTime);
}

void UA762AmethystComponent::RefreshCachedWorldMeshes()
{
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = false;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetRootComponent())
        return;
    TArray<USceneComponent*> Children;
    Char->GetRootComponent()->GetChildrenComponents(true, Children);
    for (USceneComponent* Child : Children)
    {
        auto* Skel = Cast<USkeletalMeshComponent>(Child);
        if (Skel && Skel != Char->AKMViewmodel && A762Amethyst::InstalledOn(Skel))
            CachedWorldMeshes.Add(Skel);
    }
    if (const UWorld* W = GetWorld())
        NextWorldMeshScanTime = static_cast<float>(W->GetTimeSeconds()) + 1.0f;
}

void UA762AmethystComponent::PushParametersToMesh(USkeletalMeshComponent* Mesh, FA762AmethystMeshMIDSet& Cache, float Overload, float MagEnergy, float Wave)
{
    if (!IsValid(Mesh) || !A762Amethyst::InstalledOn(Mesh))
        return;
    bool bFreshCache = false;
    const bool bCacheDetached = Cache.Mesh.Get() != Mesh
        || !IsValid(Cache.Body) || Mesh->GetMaterial(0) != Cache.Body
        || !IsValid(Cache.Handguard) || Mesh->GetMaterial(1) != Cache.Handguard
        || !IsValid(Cache.Gold) || Mesh->GetMaterial(9) != Cache.Gold
        || !IsValid(Cache.Crystal) || Mesh->GetMaterial(10) != Cache.Crystal;
    if (bCacheDetached)
    {
        Cache = FA762AmethystMeshMIDSet();
        Cache.Mesh = Mesh;
        auto EnsureMID = [&](int32 SlotIdx) -> UMaterialInstanceDynamic*
        {
            UMaterialInterface* Cur = Mesh->GetMaterial(SlotIdx);
            if (!Cur)
                return nullptr;
            if (auto* Existing = Cast<UMaterialInstanceDynamic>(Cur))
                return Existing;
            return Mesh->CreateDynamicMaterialInstance(SlotIdx, Cur);
        };
        Cache.Body      = EnsureMID(0);
        Cache.Handguard = EnsureMID(1);
        Cache.Gold      = EnsureMID(9);
        Cache.Crystal   = EnsureMID(10);
        bFreshCache = true;
    }
    const bool bOvDirty   = bFreshCache || FMath::Abs(Overload - Cache.LastOverload) > 1e-3f;
    const bool bMagDirty  = bFreshCache || FMath::Abs(MagEnergy - Cache.LastMagEnergy) > 1e-3f;
    const bool bWaveDirty = bFreshCache || FMath::Abs(Wave - Cache.LastWave) > 1e-3f;
    if (!bOvDirty && !bMagDirty && !bWaveDirty)
        return;

    if (Cache.Body)
    {
        if (bOvDirty)   Cache.Body->SetScalarParameterValue(TEXT("OverloadAlpha"), Overload);
        if (bWaveDirty) Cache.Body->SetScalarParameterValue(TEXT("ConductionWave"), Wave);
    }
    if (Cache.Handguard)
    {
        if (bOvDirty)   Cache.Handguard->SetScalarParameterValue(TEXT("OverloadAlpha"), Overload);
        if (bWaveDirty) Cache.Handguard->SetScalarParameterValue(TEXT("ConductionWave"), Wave);
    }
    if (Cache.Gold && bWaveDirty)
    {
        Cache.Gold->SetScalarParameterValue(TEXT("ConductionWave"), Wave);
    }
    if (Cache.Crystal)
    {
        if (bOvDirty)   Cache.Crystal->SetScalarParameterValue(TEXT("OverloadAlpha"), Overload);
        if (bMagDirty)  Cache.Crystal->SetScalarParameterValue(TEXT("MagEnergy"), MagEnergy);
        if (bWaveDirty) Cache.Crystal->SetScalarParameterValue(TEXT("ConductionWave"), Wave);
    }
    Cache.LastOverload  = Overload;
    Cache.LastMagEnergy = MagEnergy;
    Cache.LastWave      = Wave;
}

void UA762AmethystComponent::PrewarmMistPool()
{
    if (GetNetMode() == NM_DedicatedServer || !GetOwner() || MistPool.Num() >= MaxMistWisps)
        return;
    if (!MistPlaneMesh)
        MistPlaneMesh = Cast<UStaticMesh>(FSoftObjectPath(TEXT("/Engine/BasicShapes/Plane.Plane")).ResolveObject());
    if (!MistPlaneMesh)
        MistPlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
    if (!MistBaseMaterial)
        MistBaseMaterial = Cast<UMaterialInterface>(FSoftObjectPath(A762Amethyst::VentMistMaterialPath).ResolveObject());
    if (!MistBaseMaterial)
        MistBaseMaterial = LoadObject<UMaterialInterface>(nullptr, A762Amethyst::VentMistMaterialPath);
    if (!MistBaseMaterial)
        MistBaseMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Weapons/GunplayFX/M_GunSmoke.M_GunSmoke"));
    if (!MistPlaneMesh || !MistBaseMaterial)
        return;

    MistPool.Reserve(MaxMistWisps);
    while (MistPool.Num() < MaxMistWisps)
    {
        FA762AmethystMistWisp& Slot = MistPool.AddDefaulted_GetRef();
        Slot.Mesh = NewObject<UStaticMeshComponent>(GetOwner());
        GetOwner()->AddInstanceComponent(Slot.Mesh);
        Slot.Mesh->SetMobility(EComponentMobility::Movable);
        Slot.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Slot.Mesh->SetGenerateOverlapEvents(false);
        Slot.Mesh->SetCastShadow(false);
        Slot.Mesh->bReceivesDecals = false;
        Slot.Mesh->bVisibleInRayTracing = false;
        Slot.Mesh->bAffectDynamicIndirectLighting = false;
        Slot.Mesh->bAffectDistanceFieldLighting = false;
        Slot.Mesh->SetCanEverAffectNavigation(false);
        Slot.Mesh->SetCullDistance(2400.f);
        Slot.Mesh->SetStaticMesh(MistPlaneMesh);
        Slot.Mesh->SetVisibility(false);
        Slot.Mesh->RegisterComponent();
        Slot.MID = UMaterialInstanceDynamic::Create(MistBaseMaterial, Slot.Mesh);
        Slot.Mesh->SetMaterial(0, Slot.MID);
    }
}

void UA762AmethystComponent::SpawnVentMistWisp(USkeletalMeshComponent* HostMesh, bool bFirstPerson, float Overload)
{
    if (!IsValid(HostMesh) || !GetWorld() || !HostMesh->DoesSocketExist(TEXT("WPN_root")))
        return;
    if (MistPool.Num() < MaxMistWisps)
        PrewarmMistPool();

    FA762AmethystMistWisp* Slot = nullptr;
    for (FA762AmethystMistWisp& W : MistPool)
        if (!W.bActive && W.Mesh) { Slot = &W; break; }
    if (!Slot)
        return;

    // V4.4 Exact 5 slanted upper receiver cooling vent slots (WPN_root local metres: X = ±0.020, Y = -0.062..-0.028, Z = +0.069)
    const float SideSign = FMath::RandBool() ? -1.f : 1.f;
    const int32 VentIdx = FMath::RandHelper(5);
    const FTransform RootTM = HostMesh->GetSocketTransform(TEXT("WPN_root"));
    const FVector VentLocal(0.00056f + SideSign * 0.020f, -0.062f + static_cast<float>(VentIdx) * 0.0085f + FMath::FRandRange(-0.0015f, 0.0015f), 0.0695f);
    Slot->Position = RootTM.TransformPosition(VentLocal);
    Slot->Velocity = FVector::UpVector * FMath::FRandRange(16.f, 28.f)
        + RootTM.GetRotation().GetAxisX() * (SideSign * FMath::FRandRange(3.5f, 8.5f))
        + FMath::VRand() * 2.5f;
    if (GetOwner())
        Slot->Velocity += GetOwner()->GetVelocity() * 0.35f;
    Slot->Age = 0.f;
    Slot->Lifetime = FMath::FRandRange(0.36f, 0.58f);
    // Slender realistic vapor tendril emerging directly from each cooling louver (NOT a puffy purple cloud!)
    Slot->StartScale = FMath::FRandRange(0.95f, 1.45f) * (0.85f + 0.38f * Overload);
    Slot->Roll = FMath::FRandRange(-24.f, 24.f);
    Slot->bActive = true;
    const EFirstPersonPrimitiveType DesiredFP = bFirstPerson ? EFirstPersonPrimitiveType::FirstPerson : EFirstPersonPrimitiveType::None;
    if (Slot->Mesh->FirstPersonPrimitiveType != DesiredFP)
        Slot->Mesh->SetFirstPersonPrimitiveType(DesiredFP);
    if (!Slot->Mesh->IsVisible())
        Slot->Mesh->SetVisibility(true);
    if (Slot->MID)
    {
        Slot->MID->SetVectorParameterValue(TEXT("Tint"), FLinearColor(0.58f, 0.16f, 1.0f));
        Slot->MID->SetScalarParameterValue(TEXT("Seed"), FMath::FRandRange(0.2f, 12.f));
        Slot->MID->SetScalarParameterValue(TEXT("Emission"), 1.35f + 1.55f * Overload);
        Slot->MID->SetScalarParameterValue(TEXT("Opacity"), 0.16f);
    }
}

void UA762AmethystComponent::TickVentMist(float DeltaTime, bool bVisible)
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const float AdsDim = (Char && Char->IsLocallyControlled() && Char->IsAiming()) ? 0.22f : 1.f;
    FVector CamLoc = FVector::ZeroVector;
    if (Char && Char->IsLocallyControlled() && Char->FirstPersonCamera)
        CamLoc = Char->FirstPersonCamera->GetComponentLocation();
    else if (const APlayerCameraManager* CM = UGameplayStatics::GetPlayerCameraManager(this, 0))
        CamLoc = CM->GetCameraLocation();

    for (FA762AmethystMistWisp& W : MistPool)
    {
        if (!W.bActive || !W.Mesh)
            continue;
        W.Age += DeltaTime;
        if (!bVisible || W.Age >= W.Lifetime)
        {
            W.bActive = false;
            W.Mesh->SetVisibility(false);
            continue;
        }
        const float T = FMath::Clamp(W.Age / W.Lifetime, 0.f, 1.f);
        W.Position += W.Velocity * DeltaTime;
        W.Velocity *= FMath::Exp(-2.2f * DeltaTime);
        const float Sz = W.StartScale * (0.60f + T * 1.35f) / 100.f;
        const float Alpha = 0.16f * AdsDim * FMath::Min(1.f, T * 7.f) * (1.f - T) * (1.f - T);
        FRotator Rot = FRotationMatrix::MakeFromZ(CamLoc - W.Position).Rotator();
        Rot = (Rot.Quaternion() * FQuat(FVector::UpVector, FMath::DegreesToRadians(W.Roll))).Rotator();
        W.Mesh->SetWorldLocationAndRotation(W.Position, Rot);
        W.Mesh->SetWorldScale3D(FVector(Sz));
        if (W.MID)
            W.MID->SetScalarParameterValue(TEXT("Opacity"), Alpha);
    }
}

void UA762AmethystComponent::HideAllMist()
{
    for (FA762AmethystMistWisp& W : MistPool)
    {
        W.bActive = false;
        if (W.Mesh)
            W.Mesh->SetVisibility(false);
    }
}

void UA762AmethystComponent::UpdatePresentation(float DeltaTime)
{
    // Decay sustained-fire heat
    if (FireHeatCooldown > 0.f)
        FireHeatCooldown = FMath::Max(0.f, FireHeatCooldown - DeltaTime);
    else
        FireHeat = FMath::Max(0.f, FireHeat - DeltaTime * 0.38f);

    // Advance reload conduction wave (-0.05 -> 1.40 over 0.48s)
    if (ConductionWaveProgress >= 0.f)
    {
        ConductionWaveProgress += DeltaTime / ConductionWaveDuration;
        if (ConductionWaveProgress > 1.45f)
            ConductionWaveProgress = -1.f;
    }

    // Smooth translucent mag energy dim / surge
    MagSurgeBonus = FMath::Max(0.f, MagSurgeBonus - DeltaTime * 1.4f);
    const float TargetMag = State.bMagDimmed ? 0.12f : (1.0f + MagSurgeBonus);
    DisplayedMagEnergy = FMath::FInterpTo(DisplayedMagEnergy, TargetMag, DeltaTime, 12.f);

    const float StackAlpha = static_cast<float>(ActiveStacks()) / static_cast<float>(A762Amethyst::MaxStacks);
    const float Overload = FMath::Clamp(StackAlpha * 0.78f + FireHeat * 0.55f, 0.f, 1.f);
    const float WaveParam = ConductionWaveProgress >= 0.f ? ConductionWaveProgress : -1.f;

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    USkeletalMeshComponent* MistHost = nullptr;
    bool bMist1P = false;
    bool bAnyVisible = false;

    if (Char && Char->IsLocallyControlled() && Char->bInventoryWeaponReady && A762Amethyst::InstalledOn(Char->AKMViewmodel))
    {
        PushParametersToMesh(Char->AKMViewmodel, FirstPersonMIDs, Overload, DisplayedMagEnergy, WaveParam);
        const auto* Body = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
        if (Char->AKMViewmodel->IsVisible() && !(Body && Body->IsThirdPersonViewEnabled()))
        {
            MistHost = Char->AKMViewmodel;
            bMist1P = true;
            bAnyVisible = true;
        }
    }
    else if (FirstPersonMIDs.Mesh.IsValid())
    {
        FirstPersonMIDs = FA762AmethystMeshMIDSet();
    }

    if (Char && (bWorldMeshesDirty || (CachedWorldMeshes.IsEmpty() && IsEquipped() && GetWorld() && GetWorld()->GetTimeSeconds() >= NextWorldMeshScanTime)))
    {
        RefreshCachedWorldMeshes();
    }

    if (Char && !CachedWorldMeshes.IsEmpty())
    {
        if (ThirdPersonMIDs.Num() < CachedWorldMeshes.Num())
            ThirdPersonMIDs.SetNum(CachedWorldMeshes.Num());
        for (int32 I = 0; I < CachedWorldMeshes.Num(); ++I)
        {
            USkeletalMeshComponent* WorldMesh = CachedWorldMeshes[I].Get();
            if (!IsValid(WorldMesh) || !A762Amethyst::InstalledOn(WorldMesh))
            {
                bWorldMeshesDirty = true;
                continue;
            }
            PushParametersToMesh(WorldMesh, ThirdPersonMIDs[I], Overload, DisplayedMagEnergy, WaveParam);
            if (!MistHost && WorldMesh->IsVisible())
            {
                MistHost = WorldMesh;
                bMist1P = false;
                bAnyVisible = true;
            }
        }
    }

    // Emit restrained slender violet cold vapor tendrils from upper receiver cooling vents when overloaded!
    if (bAnyVisible && MistHost && Overload > 0.22f)
    {
        MistSpawnAccum += DeltaTime * FMath::Lerp(2.6f, 8.8f, Overload);
        while (MistSpawnAccum >= 1.f)
        {
            MistSpawnAccum -= 1.f;
            SpawnVentMistWisp(MistHost, bMist1P, Overload);
        }
    }
    TickVentMist(DeltaTime, bAnyVisible);

    // Dynamically throttle or park tick when idle (zero wasted 120Hz CPU overhead!)
    bool bAnyMist = false;
    for (const FA762AmethystMistWisp& W : MistPool) if (W.bActive) { bAnyMist = true; break; }
    const bool bAnimating = FireHeat > 1e-3f || ConductionWaveProgress >= 0.f || MagSurgeBonus > 1e-3f
        || FMath::Abs(DisplayedMagEnergy - TargetMag) > 2e-3f || bAnyMist || (bAnyVisible && Overload > 0.22f);
    if (!IsEquipped() && State.Stacks <= 0 && !bAnimating)
    {
        SetComponentTickEnabled(false);
    }
    else
    {
        PrimaryComponentTick.TickInterval = bAnimating ? 0.f : 0.20f;
    }
}

void UA762AmethystComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    for (FA762AmethystMistWisp& W : MistPool)
        if (W.Mesh) W.Mesh->DestroyComponent();
    MistPool.Reset();
    Super::EndPlay(EndPlayReason);
}
