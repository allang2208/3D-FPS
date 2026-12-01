#include "ShieldAudioSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"

namespace ShieldAudioPaths
{
    inline constexpr const TCHAR* Attenuation3D = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/ATT_ShieldCombat_3D.ATT_ShieldCombat_3D");
    inline constexpr const TCHAR* Concurrency   = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/CON_ShieldCombat.CON_ShieldCombat");

    inline constexpr const TCHAR* GuardBrace01     = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_Brace_01.S_Shield_Brace_01");
    inline constexpr const TCHAR* ParryTrigger01   = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ParryTrigger_01.S_Shield_ParryTrigger_01");
    inline constexpr const TCHAR* ParryTrigger02   = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ParryTrigger_02.S_Shield_ParryTrigger_02");
    inline constexpr const TCHAR* ParryTrigger03   = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ParryTrigger_03.S_Shield_ParryTrigger_03");
    inline constexpr const TCHAR* GuardBreak01     = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_GuardBreak_01.S_Shield_GuardBreak_01");
    inline constexpr const TCHAR* GuardBreak02     = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_GuardBreak_02.S_Shield_GuardBreak_02");
    inline constexpr const TCHAR* Whoosh01         = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_Whoosh_01.S_Shield_Whoosh_01");
    inline constexpr const TCHAR* BashHit01        = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_BashHit_01.S_Shield_BashHit_01");
    inline constexpr const TCHAR* ChargeLaunch01   = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ChargeLaunch_01.S_Shield_ChargeLaunch_01");
    inline constexpr const TCHAR* ChargeBrake01    = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ChargeBrake_01.S_Shield_ChargeBrake_01");
    inline constexpr const TCHAR* ChargeBrake02    = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ChargeBrake_02.S_Shield_ChargeBrake_02");
    inline constexpr const TCHAR* ChargeImpact01   = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ChargeImpact_01.S_Shield_ChargeImpact_01");
    inline constexpr const TCHAR* ChargeImpact02   = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ChargeImpact_02.S_Shield_ChargeImpact_02");
    inline constexpr const TCHAR* WallBossStop01   = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_WallBossStop_01.S_Shield_WallBossStop_01");
    inline constexpr const TCHAR* Shockwave01      = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_Shockwave_01.S_Shield_Shockwave_01");

    constexpr float PitchJitterFraction = 0.03f;
    constexpr float AntiStackFadeSeconds = 0.04f;
    constexpr float RemoteAudibleCullDistanceCM = 2750.f; // ATT_ShieldCombat_3D falloff (2600 cm) + 150 cm margin
    constexpr int32 ActorStatePruneThreshold = 16;
}

void UShieldAudioSubsystem::GetPathsForCue(EShieldAudioCue Cue, TArray<const TCHAR*, TInlineAllocator<4>>& OutPaths)
{
    OutPaths.Reset();
    switch (Cue)
    {
    case EShieldAudioCue::GuardBrace:
        OutPaths.Add(ShieldAudioPaths::GuardBrace01);
        break;
    case EShieldAudioCue::ParryTrigger:
        OutPaths.Add(ShieldAudioPaths::ParryTrigger01);
        OutPaths.Add(ShieldAudioPaths::ParryTrigger02);
        OutPaths.Add(ShieldAudioPaths::ParryTrigger03);
        break;
    case EShieldAudioCue::GuardBreak:
        OutPaths.Add(ShieldAudioPaths::GuardBreak01);
        OutPaths.Add(ShieldAudioPaths::GuardBreak02);
        break;
    case EShieldAudioCue::Whoosh:
        OutPaths.Add(ShieldAudioPaths::Whoosh01);
        break;
    case EShieldAudioCue::BashHit:
        OutPaths.Add(ShieldAudioPaths::BashHit01);
        break;
    case EShieldAudioCue::ChargeLaunch:
        OutPaths.Add(ShieldAudioPaths::ChargeLaunch01);
        break;
    case EShieldAudioCue::ChargeBrake:
        OutPaths.Add(ShieldAudioPaths::ChargeBrake01);
        OutPaths.Add(ShieldAudioPaths::ChargeBrake02);
        break;
    case EShieldAudioCue::ChargeImpact:
        OutPaths.Add(ShieldAudioPaths::ChargeImpact01);
        OutPaths.Add(ShieldAudioPaths::ChargeImpact02);
        break;
    case EShieldAudioCue::WallBossStop:
        OutPaths.Add(ShieldAudioPaths::WallBossStop01);
        break;
    case EShieldAudioCue::Shockwave:
        OutPaths.Add(ShieldAudioPaths::Shockwave01);
        break;
    default:
        break;
    }
}

void UShieldAudioSubsystem::GatherPreloadPaths(TArray<FSoftObjectPath>& OutPaths)
{
    OutPaths.AddUnique(FSoftObjectPath(ShieldAudioPaths::Attenuation3D));
    OutPaths.AddUnique(FSoftObjectPath(ShieldAudioPaths::Concurrency));
    TArray<const TCHAR*, TInlineAllocator<4>> CuePaths;
    for (int32 i = 0; i < static_cast<int32>(EShieldAudioCue::Count); ++i)
    {
        GetPathsForCue(static_cast<EShieldAudioCue>(i), CuePaths);
        for (const TCHAR* P : CuePaths)
        {
            OutPaths.AddUnique(FSoftObjectPath(P));
        }
    }
}

void UShieldAudioSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    if (!IsAudioSuppressed())
    {
        PreloadBank();
    }
}

void UShieldAudioSubsystem::Deinitialize()
{
    if (PreloadHandle)
    {
        PreloadHandle->CancelHandle();
        PreloadHandle.Reset();
    }
    ActorStates.Reset();
    for (int32 i = 0; i < static_cast<int32>(EShieldAudioCue::Count); ++i)
    {
        Bank[i].Reset();
    }
    RetainedSounds.Reset();
    Attenuation3D = nullptr;
    Concurrency = nullptr;
    bPreloadRequested = false;
    Super::Deinitialize();
}

bool UShieldAudioSubsystem::IsAudioSuppressed() const
{
    const UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        return true;
    }
    if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
    {
        return true;
    }
    return false;
}

void UShieldAudioSubsystem::PreloadBank()
{
    if (bPreloadRequested || IsAudioSuppressed())
    {
        return;
    }
    bPreloadRequested = true;

    TArray<FSoftObjectPath> Paths;
    GatherPreloadPaths(Paths);

    const bool bAlreadyLoaded = !Paths.ContainsByPredicate([](const FSoftObjectPath& P) { return !P.ResolveObject(); });
    if (bAlreadyLoaded)
    {
        PopulateResolvedBank();
        return;
    }

    if (IsRunningCommandlet() || GIsAutomationTesting)
    {
        for (const FSoftObjectPath& P : Paths)
        {
            P.TryLoad();
        }
        PopulateResolvedBank();
        return;
    }

    TWeakObjectPtr<UShieldAudioSubsystem> WeakThis(this);
    PreloadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths, FStreamableDelegate::CreateLambda([WeakThis]()
        {
            if (UShieldAudioSubsystem* Self = WeakThis.Get())
            {
                Self->PopulateResolvedBank();
            }
        }));
}

void UShieldAudioSubsystem::PopulateResolvedBank()
{
    Attenuation3D = Cast<USoundAttenuation>(FSoftObjectPath(ShieldAudioPaths::Attenuation3D).ResolveObject());
    Concurrency   = Cast<USoundConcurrency>(FSoftObjectPath(ShieldAudioPaths::Concurrency).ResolveObject());

    RetainedSounds.Reset();
    TArray<const TCHAR*, TInlineAllocator<4>> CuePaths;
    for (int32 i = 0; i < static_cast<int32>(EShieldAudioCue::Count); ++i)
    {
        GetPathsForCue(static_cast<EShieldAudioCue>(i), CuePaths);
        Bank[i].Reset(CuePaths.Num());
        for (const TCHAR* P : CuePaths)
        {
            if (USoundBase* Sound = Cast<USoundBase>(FSoftObjectPath(P).ResolveObject()))
            {
                Bank[i].Add(Sound);
                RetainedSounds.AddUnique(Sound);
            }
        }
    }
}

void UShieldAudioSubsystem::EnsureCueLoaded(EShieldAudioCue Cue)
{
    const int32 Idx = static_cast<int32>(Cue);
    if (Idx < 0 || Idx >= static_cast<int32>(EShieldAudioCue::Count))
    {
        return;
    }
    if (!Attenuation3D)
    {
        Attenuation3D = Cast<USoundAttenuation>(FSoftObjectPath(ShieldAudioPaths::Attenuation3D).TryLoad());
    }
    if (!Concurrency)
    {
        Concurrency = Cast<USoundConcurrency>(FSoftObjectPath(ShieldAudioPaths::Concurrency).TryLoad());
    }
    if (Bank[Idx].Num() > 0)
    {
        return;
    }

    TArray<const TCHAR*, TInlineAllocator<4>> CuePaths;
    GetPathsForCue(Cue, CuePaths);
    for (const TCHAR* P : CuePaths)
    {
        if (USoundBase* Sound = Cast<USoundBase>(FSoftObjectPath(P).TryLoad()))
        {
            Bank[Idx].Add(Sound);
            RetainedSounds.AddUnique(Sound);
        }
    }
}

USoundBase* UShieldAudioSubsystem::ResolveCueSound(EShieldAudioCue Cue, const AActor* Instigator)
{
    if (IsAudioSuppressed())
    {
        return nullptr;
    }
    const int32 Idx = static_cast<int32>(Cue);
    if (Idx < 0 || Idx >= static_cast<int32>(EShieldAudioCue::Count))
    {
        return nullptr;
    }
    EnsureCueLoaded(Cue);
    const TArray<TObjectPtr<USoundBase>>& Variants = Bank[Idx];
    if (Variants.Num() == 0)
    {
        return nullptr;
    }
    if (Variants.Num() == 1)
    {
        return Variants[0].Get();
    }

    const FObjectKey ActorKey(Instigator);
    FActorAudioState& State = ActorStates.FindOrAdd(ActorKey);
    int8& LastIdx = State.LastVariant[Idx];
    int32 Pick = FMath::RandRange(0, Variants.Num() - 1);
    if (Pick == static_cast<int32>(LastIdx))
    {
        Pick = (Pick + 1 + FMath::RandRange(0, Variants.Num() - 2)) % Variants.Num();
    }
    LastIdx = static_cast<int8>(Pick);
    return Variants[Pick].Get();
}

UShieldAudioSubsystem::EVoiceChannel UShieldAudioSubsystem::ChannelForCue(EShieldAudioCue Cue)
{
    switch (Cue)
    {
    case EShieldAudioCue::Shockwave:
        return EVoiceChannel::Shockwave;
    case EShieldAudioCue::ParryTrigger:
    case EShieldAudioCue::GuardBreak:
    case EShieldAudioCue::BashHit:
    case EShieldAudioCue::ChargeImpact:
    case EShieldAudioCue::WallBossStop:
        return EVoiceChannel::Impact;
    default:
        return EVoiceChannel::StanceOrMotion;
    }
}

void UShieldAudioSubsystem::PruneStaleActorStates()
{
    if (ActorStates.Num() <= ShieldAudioPaths::ActorStatePruneThreshold)
    {
        return;
    }
    for (auto It = ActorStates.CreateIterator(); It; ++It)
    {
        if (!It.Key().ResolveObjectPtr())
        {
            It.RemoveCurrent();
        }
    }
}

bool UShieldAudioSubsystem::IsWithinRemoteAudibleRange(const FVector& WorldLocation) const
{
    if (WorldLocation.IsNearlyZero())
    {
        return true;
    }
    const UWorld* World = GetWorld();
    if (!World)
    {
        return false;
    }
    FVector ListenerLoc = FVector::ZeroVector;
    bool bHasListener = false;
    if (const APlayerCameraManager* CamMgr = UGameplayStatics::GetPlayerCameraManager(World, 0))
    {
        ListenerLoc = CamMgr->GetCameraLocation();
        bHasListener = true;
    }
    else if (const APlayerController* PC = World->GetFirstPlayerController())
    {
        if (const APawn* ViewPawn = PC->GetPawn())
        {
            ListenerLoc = ViewPawn->GetActorLocation();
            bHasListener = true;
        }
    }
    if (!bHasListener)
    {
        return true;
    }
    return FVector::DistSquared(ListenerLoc, WorldLocation) <= FMath::Square(ShieldAudioPaths::RemoteAudibleCullDistanceCM);
}

void UShieldAudioSubsystem::TrackActorVoice(const AActor* Instigator, EVoiceChannel Channel, UAudioComponent* Comp)
{
    if (!Instigator || !Comp)
    {
        return;
    }
    PruneStaleActorStates();
    const int32 ChanIdx = static_cast<int32>(Channel);
    if (ChanIdx < 0 || ChanIdx >= 3)
    {
        return;
    }
    FActorAudioState& State = ActorStates.FindOrAdd(FObjectKey(Instigator));
    TWeakObjectPtr<UAudioComponent>& Slot = State.ActiveVoices[ChanIdx];
    if (UAudioComponent* Prev = Slot.Get(); Prev && Prev != Comp && Prev->IsPlaying())
    {
        Prev->FadeOut(ShieldAudioPaths::AntiStackFadeSeconds, 0.f);
    }
    Slot = Comp;
}

UAudioComponent* UShieldAudioSubsystem::PlayCue(const AActor* Instigator, EShieldAudioCue Cue, const FVector& WorldLocation,
    bool bAttachToActor, float VolumeScale, float PitchCenter)
{
    if (IsAudioSuppressed())
    {
        return nullptr;
    }
    UWorld* World = GetWorld();
    if (!World)
    {
        return nullptr;
    }

    const APawn* Pawn = Cast<APawn>(Instigator);
    const bool bLocalOwner = Pawn && Pawn->IsLocallyControlled();
    const FVector PlayLoc = !WorldLocation.IsNearlyZero() ? WorldLocation : (Instigator ? Instigator->GetActorLocation() : FVector::ZeroVector);
    if (!bLocalOwner && !IsWithinRemoteAudibleRange(PlayLoc))
    {
        return nullptr;
    }

    USoundBase* Sound = ResolveCueSound(Cue, Instigator);
    if (!Sound)
    {
        return nullptr;
    }

    const float ClampedVol = FMath::Clamp(VolumeScale, 0.05f, 1.35f);
    const float Pitch = FMath::Clamp(PitchCenter, 0.82f, 1.15f)
        * FMath::FRandRange(1.f - ShieldAudioPaths::PitchJitterFraction, 1.f + ShieldAudioPaths::PitchJitterFraction);

    UAudioComponent* Comp = nullptr;
    if (bLocalOwner)
    {
        // Local 1P owner audio is already capped to <=3 crisp voices by our per-actor 3-channel anti-stacker;
        // do not share the remote 3D global concurrency pool so teammates can never evict the local protagonist.
        Comp = UGameplayStatics::SpawnSound2D(World, Sound, ClampedVol, Pitch, 0.f, nullptr, false, true);
    }
    else if (bAttachToActor && Instigator && Instigator->GetRootComponent())
    {
        Comp = UGameplayStatics::SpawnSoundAttached(
            Sound, Instigator->GetRootComponent(), NAME_None,
            FVector(0.f, 0.f, 48.f), FRotator::ZeroRotator,
            EAttachLocation::KeepRelativeOffset, true,
            ClampedVol, Pitch, 0.f, Attenuation3D.Get(), Concurrency.Get(), true);
    }
    else
    {
        Comp = UGameplayStatics::SpawnSoundAtLocation(
            World, Sound, PlayLoc, FRotator::ZeroRotator,
            ClampedVol, Pitch, 0.f, Attenuation3D.Get(), Concurrency.Get(), true);
    }

    TrackActorVoice(Instigator, ChannelForCue(Cue), Comp);
    return Comp;
}

UAudioComponent* UShieldAudioSubsystem::PlayCue3D(const AActor* Instigator, EShieldAudioCue Cue, const FVector& WorldLocation,
    float VolumeScale, float PitchCenter)
{
    if (IsAudioSuppressed())
    {
        return nullptr;
    }
    UWorld* World = GetWorld();
    if (!World)
    {
        return nullptr;
    }
    const FVector PlayLoc = !WorldLocation.IsNearlyZero() ? WorldLocation : (Instigator ? Instigator->GetActorLocation() : FVector::ZeroVector);
    if (!IsWithinRemoteAudibleRange(PlayLoc))
    {
        return nullptr;
    }
    USoundBase* Sound = ResolveCueSound(Cue, Instigator);
    if (!Sound)
    {
        return nullptr;
    }

    const float ClampedVol = FMath::Clamp(VolumeScale, 0.05f, 1.35f);
    const float Pitch = FMath::Clamp(PitchCenter, 0.82f, 1.15f)
        * FMath::FRandRange(1.f - ShieldAudioPaths::PitchJitterFraction, 1.f + ShieldAudioPaths::PitchJitterFraction);

    UAudioComponent* Comp = UGameplayStatics::SpawnSoundAtLocation(
        World, Sound, PlayLoc, FRotator::ZeroRotator,
        ClampedVol, Pitch, 0.f, Attenuation3D.Get(), Concurrency.Get(), true);
    TrackActorVoice(Instigator, ChannelForCue(Cue), Comp);
    return Comp;
}
