#include "FullAutoTrigger.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "ASH12Oden.h"
#include "M4A1MW19Assets.h"
#include "AKMMW19Assets.h"
#include "GunsmithSystem.h"
#include "M4EnergyAccelerator.h"
#include "M4EnergyAcceleratorComponent.h"
#include "ASH12EclipseComponent.h"
#include "PistolDualWieldComponent.h"
#include "RifleFireSelectorNode.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Skills/FPSQuickCombatComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundBase.h"

namespace
{
bool IsDedicatedServerAudioDisabled(const AActor* Actor)
{
    if (!Actor || IsRunningDedicatedServer() || Actor->GetNetMode() == NM_DedicatedServer)
        return true;
    const UGameInstance* GI = Actor->GetGameInstance();
    return GI && GI->IsDedicatedServerInstance();
}
}

bool FullAutoTrigger::Supports(const FString& Definition)
{
    // The current catalog's semi-automatic pistols only; revolvers and the
    // native automatic G18 must not acquire this attachment through save data.
    return Definition == TEXT("ue_m1911") || Definition == TEXT("ue_pit_viper2011");
}

bool FullAutoTrigger::Installed(const FString& Definition, const TMap<FString,FString>& Parts)
{
    if (M4EnergyAccelerator::IsInstalledParts(Definition, Parts)) return true;
    if (M4A1MW19Assets::SupportsDefinition(Definition) || AKMMW19Assets::SupportsDefinition(Definition)) return true;
    return Supports(Definition) && Parts.FindRef(TEXT("trigger")) == Part;
}

bool FullAutoTrigger::Automatic(const FColdSteelItem& Item, bool bInstalled)
{
    if (Item.Definition == TEXT("ue_g18")) return true;
    if (Item.Definition == M4EnergyAccelerator::Weapon && bInstalled)
        return M4EnergyAccelerator::IsAutomaticMode(Item);
    if (M4A1MW19Assets::SupportsDefinition(Item.Definition) || AKMMW19Assets::SupportsDefinition(Item.Definition))
    {
        const auto Data = ColdSteelItemData::Read(Item.Data);
        FString Mode;
        if (!Data || !Data->TryGetStringField(ModeKey, Mode)) return true;
        return Mode != TEXT("semi");
    }
    if (!bInstalled || !Supports(Item.Definition)) return false;
    const auto Data = ColdSteelItemData::Read(Item.Data);
    FString Mode;
    // New installations and older installed instances without a saved choice
    // start automatic; an explicitly selected semi mode remains persistent.
    if (!Data || !Data->TryGetStringField(ModeKey, Mode)) return true;
    return Mode == TEXT("auto");
}

FString FullAutoTrigger::Hint(bool bAutomatic, int32 HandIndex)
{
    return FString(bAutomatic ? TEXT("全自动") : TEXT("半自动"))
        + (HandIndex == 1 ? TEXT(" · H") : TEXT(" · V"));
}

FString AFPSGAMECharacter::GetFireModeHint(int32 HandIndex) const
{
    if (HasOffhandPistol())
    {
        if (HandIndex < 0 || HandIndex > 1 || (HandIndex == 0 && !IsDualWieldingPistols())) return {};
        const auto& Hand = DualPistols->Hand(HandIndex);
        return Hand.SelectableAutomatic ? FullAutoTrigger::Hint(Hand.Automatic, HandIndex) : FString();
    }
    if(HandIndex==0 && bInventoryWeaponReady && bUseASH12)
        if(const auto* Solar=FindComponentByClass<UASH12EclipseComponent>(); Solar && Solar->Selected())
            return Solar->Explosive()?TEXT("爆弹 · V"):TEXT("普通 · V");
    if (HandIndex == 0 && bInventoryWeaponReady && bAttachmentLocksSemiAuto) return TEXT("半自动");
    if (HandIndex == 0 && bInventoryWeaponReady && bSelectableAutoTrigger && M4EnergyAccelerator::InstalledOn(AKMViewmodel))
        return M4EnergyAccelerator::FireModeHint(bAutomaticTrigger);
    return HandIndex == 0 && bInventoryWeaponReady && bSelectableAutoTrigger
        ? FullAutoTrigger::Hint(bAutomaticTrigger, 0) : FString();
}

void AFPSGAMECharacter::MainFireModePressed() { ToggleWeaponFireMode(0); }
void AFPSGAMECharacter::OffhandFireModePressed() { ToggleWeaponFireMode(1); }

void AFPSGAMECharacter::ToggleWeaponFireMode(int32 HandIndex)
{
    if (!IsLocallyControlled() || IsTraversing() || IsSwitchingWeapon() || IsChoosingAmmo()
        || AFPSGAMEPlayerController::BlocksOngoingActions(Cast<APlayerController>(GetController()))) return;
    if (const auto* Health = FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return;
    if (QuickCombatPistol && QuickCombatPistol->IsOccupyingLeftHand()) return;
    auto* Profile = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    auto* Gunsmith = GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    if (!Profile || !Gunsmith) return;
    FString Instance;
    const bool bDualController = HasOffhandPistol();
    if(!bDualController && HandIndex==0 && bInventoryWeaponReady && bUseASH12)
        if(auto* Solar=FindComponentByClass<UASH12EclipseComponent>(); Solar && Solar->Selected())
        {
            if(IsWeaponBusy(true) || IsCastBlockingLeftHandAction())return;
            const bool bToNormal=Solar->Explosive();
            if(!Solar->Toggle())return;
            InterruptWeaponInspection();
            bFireHeld=bPistolShotPending=false;
            TriggerRifleFireSelectorPresentation(bToNormal);
            return;
        }
    if (bDualController)
    {
        if (HandIndex < 0 || HandIndex > 1 || (HandIndex == 0 && !IsDualWieldingPistols())) return;
        const auto& Hand = DualPistols->Hand(HandIndex);
        if (!Hand.SelectableAutomatic || Hand.Reloading || DualPistols->IsEquipping()
            || (HandIndex == 1 && IsCastBlockingLeftHandAction())) return;
        Instance = Hand.Item.InstanceId;
    }
    else
    {
        if (HandIndex != 0 || !bInventoryWeaponReady || bAttachmentLocksSemiAuto || !bSelectableAutoTrigger
            || IsWeaponBusy(true) || IsCastBlockingLeftHandAction()) return;
        Instance = ActiveInventoryWeapon;
    }
    Profile->SyncRuntime();
    auto State = Profile->Snapshot();
    auto* Item = State.Items.FindByPredicate([&](const auto& Candidate){ return Candidate.InstanceId == Instance; });
    if (!Item || !FullAutoTrigger::Installed(Item->Definition, Gunsmith->Installed(*Item))) return;
    const bool bIsEnergyAccelerator = M4EnergyAccelerator::IsInstalledParts(Item->Definition, Gunsmith->Installed(*Item));
    TSharedPtr<FJsonObject> Data;
    if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item->Data), Data) || !Data) return;
    const bool bNewAutomatic = !FullAutoTrigger::Automatic(*Item, true);
    Data->SetStringField(FullAutoTrigger::ModeKey, bNewAutomatic ? TEXT("auto") : TEXT("semi"));
    Item->Data.Reset();
    FJsonSerializer::Serialize(Data.ToSharedRef(), TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Item->Data));
    // Existing atomic save/publication path owns mode persistence. The other
    // hand's item and cadence remain untouched; a failed save changes neither.
    if (!Profile->CommitState(MoveTemp(State))) return;
    if (bIsEnergyAccelerator)
        if (auto* Energy = FindComponentByClass<UM4EnergyAcceleratorComponent>())
            Energy->SetFireModeFromOwner(!bNewAutomatic);
    InterruptWeaponInspection();
    // A mode change requires a fresh press, without resetting either cooldown.
    if (bDualController) DualPistols->Trigger(HandIndex, false);
    else { bFireHeld = false; bPistolShotPending = false; }

    // Tactile feedback: rifles get the subtle right-thumb selector flick + micro-tremor + synchronized
    // detent click; pistols play the crisp higher-pitched switch click without altering pistol grips.
    if (!bDualController && !IsPistolWeapon())
    {
        TriggerRifleFireSelectorPresentation(bNewAutomatic);
    }
    else
    {
        PlayFireSelectorSoundLocal(bNewAutomatic, true);
        ServerPlayFireSelectorAudio(bNewAutomatic, true);
    }
}

void AFPSGAMECharacter::PreloadFireSelectorAudio()
{
    if (IsDedicatedServerAudioDisabled(this)) return;
    static const TCHAR* Paths[] = {
        RifleFireSelector::AutoSound2DPath,
        RifleFireSelector::SemiSound2DPath,
        RifleFireSelector::AutoSound3DPath,
        RifleFireSelector::SemiSound3DPath,
    };
    TArray<FSoftObjectPath> ToLoad;
    for (const TCHAR* Path : Paths)
    {
        if (!PreloadedMechanicalSounds.Contains(FName(Path)))
            ToLoad.Emplace(Path);
    }
    if (ToLoad.IsEmpty()) return;
    TWeakObjectPtr<AFPSGAMECharacter> WeakSelf(this);
    UAssetManager::GetStreamableManager().RequestAsyncLoad(
        ToLoad,
        FStreamableDelegate::CreateLambda([WeakSelf, ToLoad]()
        {
            AFPSGAMECharacter* Self = WeakSelf.Get();
            if (!Self || IsDedicatedServerAudioDisabled(Self)) return;
            for (const FSoftObjectPath& SoftPath : ToLoad)
            {
                if (USoundBase* Loaded = Cast<USoundBase>(SoftPath.ResolveObject()))
                    Self->PreloadedMechanicalSounds.Add(FName(*SoftPath.ToString()), Loaded);
            }
        }));
}

void AFPSGAMECharacter::TriggerRifleFireSelectorPresentation(bool bToAutomatic)
{
    if (!IsLocallyControlled() || IsDedicatedServerAudioDisabled(this)) return;
    if (UsesMW19RifleMotion())
    {
        CancelRifleFireSelectorPresentation(false);
        PlayFireSelectorSoundLocal(bToAutomatic, false);
        ServerPlayFireSelectorAudio(bToAutomatic, false);
        if (!bIsSprinting && WeaponState == EAKMWeaponState::Idle && !IsWeaponBusy(true))
        {
            UAnimSequence* Clip = UsesMW19AKMMotion()
                ? (bToAutomatic ? MW19SemiOffAnimation.Get() : MW19SemiOnAnimation.Get())
                : (bToAutomatic ? MW19SemiOnAnimation.Get() : MW19SemiOffAnimation.Get());
            if (Clip)
            {
                PlayWeaponAnimation(Clip, false, 1.f);
                bMW19ActiveSemiClip = true;
                MW19SemiClipElapsed = 0.f;
            }
        }
        return;
    }
    // While sprinting or busy with another upper-body pose, skip thumb/cant overlay but still emit the tactile click.
    if (bIsSprinting || WeaponState != EAKMWeaponState::Idle || IsWeaponBusy(true))
    {
        CancelRifleFireSelectorPresentation(false);
        PlayFireSelectorSoundLocal(bToAutomatic, false);
        ServerPlayFireSelectorAudio(bToAutomatic, false);
        return;
    }
    bFireSelectorActive = true;
    bFireSelectorToAutomatic = bToAutomatic;
    bFireSelectorClickPlayed = false;
    FireSelectorElapsed = 0.f;
    FireSelectorThumbWeightCached = 0.f;
    for (int32 I = 0; I < 3; ++I) FireSelectorThumbDeltaCached[I] = FQuat::Identity;
}

void AFPSGAMECharacter::CancelRifleFireSelectorPresentation(bool bEmitPendingClick)
{
    if (bFireSelectorActive && bEmitPendingClick && !bFireSelectorClickPlayed
        && IsLocallyControlled() && !IsDedicatedServerAudioDisabled(this))
    {
        bFireSelectorClickPlayed = true;
        PlayFireSelectorSoundLocal(bFireSelectorToAutomatic, false);
        ServerPlayFireSelectorAudio(bFireSelectorToAutomatic, false);
    }
    bFireSelectorActive = false;
    bFireSelectorClickPlayed = false;
    FireSelectorElapsed = 0.f;
    FireSelectorThumbWeightCached = 0.f;
    for (int32 I = 0; I < 3; ++I) FireSelectorThumbDeltaCached[I] = FQuat::Identity;
    if (bMW19ActiveSemiClip)
    {
        if (ActiveActionAnimation == MW19SemiOnAnimation || ActiveActionAnimation == MW19SemiOffAnimation)
            ActiveActionAnimation = nullptr;
        bMW19ActiveSemiClip = false;
        MW19SemiClipElapsed = 0.f;
    }
}

void AFPSGAMECharacter::PlayFireSelectorSoundLocal(bool bAutomatic, bool bPistol)
{
    if (IsDedicatedServerAudioDisabled(this) || (!IsLocallyControlled() && GetNetMode() != NM_Standalone))
        return;
    const FString Path = (!bPistol && UsesOdenMotion())
        ? ASH12Oden::Sound(bAutomatic ? TEXT("selector_on") : TEXT("selector_off"))
        : (!bPistol && UsesMW19AKMMotion())
        ? AKMMW19Assets::SoundPath(bAutomatic ? TEXT("weap_akilo47_selector_off") : TEXT("weap_akilo47_selector_on"))
        : (!bPistol && UsesMW19RifleMotion())
        ? M4A1MW19Assets::SoundPath(bAutomatic ? TEXT("weap_ar_mike4_selector_on") : TEXT("weap_ar_mike4_selector_off"))
        : (bAutomatic ? FString(RifleFireSelector::AutoSound2DPath) : FString(RifleFireSelector::SemiSound2DPath));
    USoundBase* Sound = GetCachedMechanicalSound(Path);
    if (!Sound) return;
    if (UAudioComponent* Prev = ActiveFireSelectorAudio.Get(); Prev && Prev->IsPlaying())
        Prev->FadeOut(0.02f, 0.f);
    const float Volume = bPistol ? 0.68f : ((!bPistol && UsesMW19RifleMotion()) ? 0.85f : 0.78f);
    const float Pitch = bPistol ? FMath::FRandRange(1.10f, 1.15f) : FMath::FRandRange(0.985f, 1.015f);
    ActiveFireSelectorAudio = UGameplayStatics::SpawnSound2D(this, Sound, Volume, Pitch, 0.f, nullptr, false, true);
}

void AFPSGAMECharacter::ServerPlayFireSelectorAudio_Implementation(bool bAutomatic, bool bPistol)
{
    if (!HasAuthority()) return;
    const UWorld* World = GetWorld();
    const double Now = World ? World->GetTimeSeconds() : 0.0;
    if (Now - LastFireSelectorServerRpcTime < 0.06) return;
    if (!bSelectableAutoTrigger && !HasOffhandPistol())
    {
        const auto* Solar=FindComponentByClass<UASH12EclipseComponent>();
        if(!Solar || !Solar->Selected() || bPistol)return;
    }
    if (const auto* Health = FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return;
    LastFireSelectorServerRpcTime = Now;
    MulticastPlayFireSelectorAudio(bAutomatic, bPistol);
}

void AFPSGAMECharacter::MulticastPlayFireSelectorAudio_Implementation(bool bAutomatic, bool bPistol)
{
    if (IsDedicatedServerAudioDisabled(this) || IsLocallyControlled()) return;
    const FString Path = bAutomatic ? FString(RifleFireSelector::AutoSound3DPath) : FString(RifleFireSelector::SemiSound3DPath);
    USoundBase* Sound3D = GetCachedMechanicalSound(Path);
    if (!Sound3D) return;
    USceneComponent* AttachComp = GetMesh() ? static_cast<USceneComponent*>(GetMesh()) : GetRootComponent();
    if (!AttachComp) return;
    const float Volume = bPistol ? 0.65f : 0.75f;
    const float Pitch = bPistol ? FMath::FRandRange(1.10f, 1.15f) : FMath::FRandRange(0.985f, 1.015f);
    ColdSteelSpatialAudio::SpawnAttached(Sound3D, AttachComp, EColdSteelAudioTier::Gunfire, NAME_None, FVector(0.f, 0.f, 45.f), EAttachLocation::KeepRelativeOffset, true, Volume, Pitch);
}
