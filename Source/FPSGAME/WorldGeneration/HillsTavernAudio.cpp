#include "HillsTavernAudio.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "HillsTavernInterior.h"
#include "LumberMillWorkerActor.h"
#include "QuarryWorkerActor.h"
#include "TemperateHillsWorld.h"
#include "../Building/BuildingDaylight.h"
#include "../Building/ColdSteelDoubleDoor.h"
#include "../FPSGAMEPlayerController.h"
#include "../FPSUDSBridgeComponent.h"
#include "../FPSWeatherManager.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../NPC/HunterLodgeNpc.h"
#include "../NPC/WitchHutResearcher.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace TavernAudioAssets
{
constexpr const TCHAR* HearthStew    = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_HearthStew_Loop.S_Tavern_HearthStew_Loop");
constexpr const TCHAR* HearthFire    = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_HearthFire_Loop.S_Tavern_HearthFire_Loop");
constexpr const TCHAR* RainWindow    = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_RainWindow_Loop.S_Tavern_RainWindow_Loop");
constexpr const TCHAR* RainRoof      = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_RainRoof_Loop.S_Tavern_RainRoof_Loop");
constexpr const TCHAR* BarMug        = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_BarMug.S_Tavern_BarMug");
constexpr const TCHAR* BarPour       = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_BarPour.S_Tavern_BarPour");
constexpr const TCHAR* BarDish       = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_BarDish.S_Tavern_BarDish");
constexpr const TCHAR* BarStool      = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_BarStool.S_Tavern_BarStool");
constexpr const TCHAR* BarCask       = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_BarCask.S_Tavern_BarCask");
constexpr const TCHAR* PatronMurmurA = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_PatronMurmurA_Loop.S_Tavern_PatronMurmurA_Loop");
constexpr const TCHAR* PatronMurmurB = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_PatronMurmurB_Loop.S_Tavern_PatronMurmurB_Loop");
constexpr const TCHAR* WoodCreakA    = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_WoodCreakA.S_Tavern_WoodCreakA");
constexpr const TCHAR* WoodCreakB    = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_WoodCreakB.S_Tavern_WoodCreakB");
constexpr const TCHAR* WoodCreakC    = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_WoodCreakC.S_Tavern_WoodCreakC");
constexpr const TCHAR* Music01       = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_Music_01.S_Tavern_Music_01");
constexpr const TCHAR* Music02       = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_Music_02.S_Tavern_Music_02");
constexpr const TCHAR* Music03       = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_Music_03.S_Tavern_Music_03");
constexpr const TCHAR* Music04       = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_Music_04.S_Tavern_Music_04");
constexpr const TCHAR* Music05       = TEXT("/Game/WorldGeneration/VillageTavern/Audio/S_Tavern_Music_05.S_Tavern_Music_05");

TAutoConsoleVariable<int32> CVarTavernAudio(
    TEXT("fps.Tavern.Audio"), 1,
    TEXT("1 = enable village tavern ambient & hearth/rain/patron audio (default), 0 = mute all tavern audio."));

TAutoConsoleVariable<int32> CVarTavernMusic(
    TEXT("fps.Tavern.Music"), 1,
    TEXT("1 = enable repaired tavern medieval BGM shuffle playlist & outdoor BGM crossfade (default), 0 = disable tavern BGM."));

constexpr float AudioActiveTickIntervalSec = 0.08f;
constexpr float AudioIdleTickIntervalSec   = 0.50f;
constexpr double AudioPreloadRadiusCm      = 3400.0; // 10 m pre-warm buffer outside 24 m audible zone
constexpr double AudioUnloadRadiusCm       = 4500.0; // Release 68 MB audio cache when well outside tavern
constexpr double AudioUnloadDelaySec       = 20.0;

bool ShouldSkipAudio(const UWorld* World)
{
    if (!World || IsRunningDedicatedServer() || World->GetNetMode() == NM_DedicatedServer)
    {
        return true;
    }
    if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
    {
        return true;
    }
    return false;
}

USoundBase* ResolveLoaded(const TCHAR* AssetPath)
{
    return Cast<USoundBase>(FSoftObjectPath(AssetPath).ResolveObject());
}

UAudioComponent* SpawnTavernVoice(
    AActor* Owner,
    const TCHAR* Name,
    bool bSpatial3D,
    const FVector& LocalOffset = FVector::ZeroVector)
{
    if (!Owner || !Owner->GetRootComponent())
    {
        return nullptr;
    }
    UAudioComponent* Comp = NewObject<UAudioComponent>(Owner, Name);
    if (!Comp)
    {
        return nullptr;
    }
    Comp->bAutoActivate = false;
    Comp->bAutoDestroy = false;
    Comp->bStopWhenOwnerDestroyed = true;
    Comp->bAllowSpatialization = bSpatial3D;
    Comp->bOverrideAttenuation = false;
    Comp->SetupAttachment(Owner->GetRootComponent());
    if (bSpatial3D)
    {
        Comp->SetRelativeLocation(LocalOffset);
    }
    Comp->RegisterComponent();
    return Comp;
}
}

UHillsTavernAudioComponent::UHillsTavernAudioComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickInterval = TavernAudioAssets::AudioIdleTickIntervalSec;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.bAllowTickOnDedicatedServer = false;
}

void UHillsTavernAudioComponent::BeginPlay()
{
    Super::BeginPlay();
    if (TavernAudioAssets::ShouldSkipAudio(GetWorld()))
    {
        SetComponentTickEnabled(false);
        return;
    }
    SetComponentTickEnabled(bRepaired);
}

void UHillsTavernAudioComponent::SetContext(ATemperateHillsWorld* InHills, ABuildingDaylight* InInteriorVision, bool bInRepaired)
{
    Hills = InHills;
    InteriorVision = InInteriorVision;
    SetRepaired(bInRepaired);
    if (!TavernAudioAssets::ShouldSkipAudio(GetWorld()))
    {
        SetComponentTickEnabled(bRepaired);
    }
}

void UHillsTavernAudioComponent::SetRepaired(bool bInRepaired)
{
    const bool bSkip = TavernAudioAssets::ShouldSkipAudio(GetWorld());
    if (bRepaired == bInRepaired)
    {
        if (!bSkip)
        {
            SetComponentTickEnabled(bRepaired);
        }
        return;
    }
    bRepaired = bInRepaired;
    if (!bRepaired)
    {
        SmoothInsideAlpha = 0.f;
        SmoothDoorLeakAlpha = 0.f;
        SilenceAllVoices(0.f);
        ReleaseExternalOverrides();
        ReleaseAudioAssets();
        bMusicSessionActive = false;
        CurrentMusicIndex = INDEX_NONE;
        SetComponentTickEnabled(false);
    }
    else if (!bSkip)
    {
        SetComponentTickInterval(TavernAudioAssets::AudioIdleTickIntervalSec);
        SetComponentTickEnabled(true);
    }
}

void UHillsTavernAudioComponent::EnsureInitialized()
{
    if (bAudioInitialized || TavernAudioAssets::ShouldSkipAudio(GetWorld()))
    {
        return;
    }
    AActor* Shell = GetOwner();
    if (!Shell || !Shell->GetRootComponent())
    {
        return;
    }
    bAudioInitialized = true;

    // Hearth firebox recessed west-facing cavity at local (615-52, 79, 39) = (563, 79, 39), matching HillsTavernInterior.cpp
    const FVector HearthLocal(563.f, 79.f, 39.f);
    // Taproom dining center for evening seated patron chatter
    const FVector TaproomLocal(-40.f, -55.f, 130.f);

    HearthStewVoice    = TavernAudioAssets::SpawnTavernVoice(Shell, TEXT("TavernHearthStewVoice"),    true,  HearthLocal);
    HearthFireVoice    = TavernAudioAssets::SpawnTavernVoice(Shell, TEXT("TavernHearthFireVoice"),    true,  HearthLocal);
    PatronMurmurAVoice = TavernAudioAssets::SpawnTavernVoice(Shell, TEXT("TavernPatronMurmurAVoice"), true,  TaproomLocal);
    PatronMurmurBVoice = TavernAudioAssets::SpawnTavernVoice(Shell, TEXT("TavernPatronMurmurBVoice"), true,  TaproomLocal);
    RainWindowVoice    = TavernAudioAssets::SpawnTavernVoice(Shell, TEXT("TavernRainWindowVoice"),    false);
    RainRoofVoice      = TavernAudioAssets::SpawnTavernVoice(Shell, TEXT("TavernRainRoofVoice"),      false);
    TavernMusicVoice   = TavernAudioAssets::SpawnTavernVoice(Shell, TEXT("TavernMusicVoice"),         false);

    CurrentMurmurBlendB = FMath::FRand() < 0.5f ? 0.f : 1.f;
    TargetMurmurBlendB = CurrentMurmurBlendB;
    MurmurRetargetTimer = FMath::FRandRange(22.f, 36.f);
    NextBarFoleyTimer = FMath::FRandRange(6.f, 14.f);
    NextCreakTimer = FMath::FRandRange(14.f, 26.f);
}

bool UHillsTavernAudioComponent::AnyVoicePlaying() const
{
    for (const UAudioComponent* Voice : {
        HearthStewVoice.Get(),
        HearthFireVoice.Get(),
        RainWindowVoice.Get(),
        RainRoofVoice.Get(),
        PatronMurmurAVoice.Get(),
        PatronMurmurBVoice.Get(),
        TavernMusicVoice.Get() })
    {
        if (Voice && Voice->IsPlaying())
        {
            return true;
        }
    }
    return false;
}

void UHillsTavernAudioComponent::ReleaseAudioAssets()
{
    if (PreloadHandle)
    {
        PreloadHandle->CancelHandle();
        PreloadHandle.Reset();
    }
    bPreloadRequested = false;
    for (UAudioComponent* Voice : {
        HearthStewVoice.Get(),
        HearthFireVoice.Get(),
        RainWindowVoice.Get(),
        RainRoofVoice.Get(),
        PatronMurmurAVoice.Get(),
        PatronMurmurBVoice.Get(),
        TavernMusicVoice.Get() })
    {
        if (Voice)
        {
            if (Voice->IsPlaying())
            {
                Voice->Stop();
            }
            Voice->SetSound(nullptr);
        }
    }
    HearthStewSound = nullptr;
    HearthFireSound = nullptr;
    RainWindowSound = nullptr;
    RainRoofSound = nullptr;
    for (TObjectPtr<USoundBase>& S : BarFoleySounds) S = nullptr;
    PatronMurmurASound = nullptr;
    PatronMurmurBSound = nullptr;
    for (TObjectPtr<USoundBase>& S : WoodCreakSounds) S = nullptr;
    for (TObjectPtr<USoundBase>& S : MusicTracks) S = nullptr;
    MusicShuffleBag.Reset();
    CurrentMusicIndex = INDEX_NONE;
    bMusicSessionActive = false;
    MusicGapTimer = 0.f;
}

void UHillsTavernAudioComponent::StartAsyncPreload()
{
    if (bPreloadRequested || !UAssetManager::IsInitialized())
    {
        return;
    }
    bPreloadRequested = true;
    static const TCHAR* const AllPaths[] = {
        TavernAudioAssets::HearthStew,
        TavernAudioAssets::HearthFire,
        TavernAudioAssets::RainWindow,
        TavernAudioAssets::RainRoof,
        TavernAudioAssets::BarMug,
        TavernAudioAssets::BarPour,
        TavernAudioAssets::BarDish,
        TavernAudioAssets::BarStool,
        TavernAudioAssets::BarCask,
        TavernAudioAssets::PatronMurmurA,
        TavernAudioAssets::PatronMurmurB,
        TavernAudioAssets::WoodCreakA,
        TavernAudioAssets::WoodCreakB,
        TavernAudioAssets::WoodCreakC,
        TavernAudioAssets::Music01,
        TavernAudioAssets::Music02,
        TavernAudioAssets::Music03,
        TavernAudioAssets::Music04,
        TavernAudioAssets::Music05,
    };
    TArray<FSoftObjectPath> Paths;
    Paths.Reserve(UE_ARRAY_COUNT(AllPaths));
    for (const TCHAR* Path : AllPaths)
    {
        Paths.Emplace(Path);
    }
    PreloadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            if (IsValid(this) && !IsBeingDestroyed())
            {
                ResolveLoadedSounds();
            }
        }));
    ResolveLoadedSounds();
}

void UHillsTavernAudioComponent::ResolveLoadedSounds()
{
    if (!HearthStewSound)    HearthStewSound    = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::HearthStew);
    if (!HearthFireSound)    HearthFireSound    = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::HearthFire);
    if (!RainWindowSound)    RainWindowSound    = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::RainWindow);
    if (!RainRoofSound)      RainRoofSound      = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::RainRoof);
    if (!BarFoleySounds[0])  BarFoleySounds[0]  = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::BarMug);
    if (!BarFoleySounds[1])  BarFoleySounds[1]  = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::BarPour);
    if (!BarFoleySounds[2])  BarFoleySounds[2]  = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::BarDish);
    if (!BarFoleySounds[3])  BarFoleySounds[3]  = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::BarStool);
    if (!BarFoleySounds[4])  BarFoleySounds[4]  = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::BarCask);
    if (!PatronMurmurASound) PatronMurmurASound = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::PatronMurmurA);
    if (!PatronMurmurBSound) PatronMurmurBSound = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::PatronMurmurB);
    if (!WoodCreakSounds[0]) WoodCreakSounds[0] = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::WoodCreakA);
    if (!WoodCreakSounds[1]) WoodCreakSounds[1] = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::WoodCreakB);
    if (!WoodCreakSounds[2]) WoodCreakSounds[2] = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::WoodCreakC);
    if (!MusicTracks[0])     MusicTracks[0]     = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::Music01);
    if (!MusicTracks[1])     MusicTracks[1]     = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::Music02);
    if (!MusicTracks[2])     MusicTracks[2]     = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::Music03);
    if (!MusicTracks[3])     MusicTracks[3]     = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::Music04);
    if (!MusicTracks[4])     MusicTracks[4]     = TavernAudioAssets::ResolveLoaded(TavernAudioAssets::Music05);
}

void UHillsTavernAudioComponent::UpdateExternalActors(double Now)
{
    if (Now < NextExternalScanAt)
    {
        return;
    }
    NextExternalScanAt = Now + 2.5;
    UWorld* World = GetWorld();
    if (!World)
    {
        return;
    }

    if (!Weather.IsValid())
    {
        for (TActorIterator<AFPSWeatherManager> It(World); It; ++It)
        {
            Weather = *It;
            UDSBridge = Weather->FindComponentByClass<UFPSUDSBridgeComponent>();
            break;
        }
    }
    else if (!UDSBridge.IsValid())
    {
        UDSBridge = Weather->FindComponentByClass<UFPSUDSBridgeComponent>();
    }

    if (!FrontDoor.IsValid())
    {
        const AActor* Shell = GetOwner();
        if (Shell)
        {
            // Tavern street door sits at local (0, -426, 0)
            const FVector ExpectedDoor = Shell->GetActorTransform().TransformPosition(FVector(0.0, -426.0, 0.0));
            AColdSteelDoubleDoor* Best = nullptr;
            double BestDistSq = FMath::Square(260.0);
            for (TActorIterator<AColdSteelDoubleDoor> It(World); It; ++It)
            {
                const double DistSq = FVector::DistSquared2D(It->GetActorLocation(), ExpectedDoor);
                if (DistSq < BestDistSq)
                {
                    BestDistSq = DistSq;
                    Best = *It;
                }
            }
            FrontDoor = Best;
        }
    }
}

int32 UHillsTavernAudioComponent::CountSeatedTaproomPatrons() const
{
    UWorld* World = GetWorld();
    const AActor* Shell = GetOwner();
    if (!World || !Shell)
    {
        return 0;
    }

    const FTransform InvShell = Shell->GetActorTransform().Inverse();
    // Ground-floor taproom dining volume (excludes upstairs & outdoor forecourt)
    const FBox TaproomBox(FVector(-640.0, -420.0, -40.0), FVector(520.0, 620.0, 315.0));

    int32 Count = 0;
    auto CheckInside = [&](const AActor* Actor)
    {
        if (!IsValid(Actor) || Actor->IsHidden())
        {
            return;
        }
        const FVector LocalPos = InvShell.TransformPosition(Actor->GetActorLocation());
        if (TaproomBox.IsInsideOrOn(LocalPos))
        {
            ++Count;
        }
    };

    for (TActorIterator<ALumberMillWorker> It(World); It; ++It)    CheckInside(*It);
    for (TActorIterator<AQuarryWorker> It(World); It; ++It)        CheckInside(*It);
    for (TActorIterator<AWitchHutResearcher> It(World); It; ++It)  CheckInside(*It);
    for (TActorIterator<AHunterLodgeNpc> It(World); It; ++It)      CheckInside(*It);
    return Count;
}

void UHillsTavernAudioComponent::EvaluateListenerState(
    const FVector& CameraWorld,
    bool& bOutNearby,
    float& OutTargetInside,
    float& OutTargetDoorLeak,
    float& OutLocalZ,
    double& OutDistSq) const
{
    bOutNearby = false;
    OutTargetInside = 0.f;
    OutTargetDoorLeak = 0.f;
    OutLocalZ = 0.f;
    OutDistSq = TNumericLimits<double>::Max();

    const AActor* Shell = GetOwner();
    if (!Shell)
    {
        return;
    }

    const FTransform ShellTransform = Shell->GetActorTransform();
    const FVector ShellLocal = ShellTransform.InverseTransformPosition(CameraWorld);
    OutLocalZ = static_cast<float>(ShellLocal.Z);
    OutDistSq = ShellLocal.SizeSquared();

    // Quick distance reject (> 24 m from tavern center)
    if (OutDistSq > FMath::Square(2400.0))
    {
        return;
    }
    bOutNearby = true;

    // 1. Primary exact room containment via VillageTavern.Vision (ABuildingDaylight)
    bool bInsideBox = false;
    float DepthCm = 0.f;
    if (const ABuildingDaylight* Vision = InteriorVision.Get())
    {
        const FTransform VisionXform = Vision->GetActorTransform();
        const FVector LocalEye = VisionXform.InverseTransformPosition(CameraWorld);
        const FBox RoomBox(Vision->RoomMinimum, Vision->RoomMaximum);
        if (RoomBox.IsInsideOrOn(LocalEye))
        {
            bInsideBox = true;
            const FVector Scale = VisionXform.GetScale3D().GetAbs();
            const double Dx = FMath::Min(LocalEye.X - Vision->RoomMinimum.X, Vision->RoomMaximum.X - LocalEye.X) * Scale.X;
            const double Dy = FMath::Min(LocalEye.Y - Vision->RoomMinimum.Y, Vision->RoomMaximum.Y - LocalEye.Y) * Scale.Y;
            DepthCm = static_cast<float>(FMath::Min(Dx, Dy));
        }
    }
    else
    {
        const FBox FallbackBox(FVector(-645.0, -425.0, -15.0), FVector(645.0, 815.0, bRepaired ? 952.0 : 320.0));
        if (FallbackBox.IsInsideOrOn(ShellLocal))
        {
            bInsideBox = true;
            const double Dx = FMath::Min(ShellLocal.X - FallbackBox.Min.X, FallbackBox.Max.X - ShellLocal.X);
            const double Dy = FMath::Min(ShellLocal.Y - FallbackBox.Min.Y, FallbackBox.Max.Y - ShellLocal.Y);
            DepthCm = static_cast<float>(FMath::Min(Dx, Dy));
        }
    }

    if (bInsideBox)
    {
        // Smooth 0.45 -> 1.0 feather across the first 110 cm inside the doorway so entry feels immediate yet silky
        OutTargetInside = FMath::Lerp(0.45f, 1.0f, FMath::SmoothStep(0.f, 110.f, DepthCm));
    }
    else
    {
        // Outside doorway bleed: when street door is open, warm hearth & lute notes gently spill 260 cm into the street
        const bool bDoorOpen = FrontDoor.IsValid() && FrontDoor->IsWindowOpen();
        if (bDoorOpen && ShellLocal.Z >= -40.0 && ShellLocal.Z <= 280.0)
        {
            const float DistToDoor = static_cast<float>(FVector::Dist2D(ShellLocal, FVector(0.0, -426.0, 0.0)));
            if (DistToDoor < 280.f)
            {
                OutTargetDoorLeak = 0.42f * (1.f - FMath::SmoothStep(40.f, 280.f, DistToDoor));
            }
        }
    }
}

void UHillsTavernAudioComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    UWorld* World = GetWorld();
    if (TavernAudioAssets::ShouldSkipAudio(World))
    {
        return;
    }

    if (TavernAudioAssets::CVarTavernAudio.GetValueOnGameThread() == 0 || !bRepaired)
    {
        if (SmoothInsideAlpha > 0.001f || SmoothDoorLeakAlpha > 0.001f || bHasExternalOverride || bMusicSessionActive || bPreloadRequested)
        {
            SmoothInsideAlpha = 0.f;
            SmoothDoorLeakAlpha = 0.f;
            SilenceAllVoices(0.35f);
            ReleaseExternalOverrides();
            bMusicSessionActive = false;
            CurrentMusicIndex = INDEX_NONE;
            if (!bRepaired)
            {
                ReleaseAudioAssets();
                SetComponentTickEnabled(false);
            }
        }
        return;
    }

    APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(World, 0);
    if (!Camera)
    {
        return;
    }

    bool bNearby = false;
    float TargetInside = 0.f;
    float TargetDoorLeak = 0.f;
    float LocalZ = 0.f;
    double DistSq = TNumericLimits<double>::Max();
    EvaluateListenerState(Camera->GetCameraLocation(), bNearby, TargetInside, TargetDoorLeak, LocalZ, DistSq);

    const double Now = World->GetTimeSeconds();
    const bool bInPreloadRange = DistSq <= FMath::Square(TavernAudioAssets::AudioPreloadRadiusCm);
    if (bInPreloadRange)
    {
        LastPreloadNeededAtSec = Now;
        if (!bAudioInitialized)
        {
            EnsureInitialized();
        }
        if (!bPreloadRequested)
        {
            StartAsyncPreload();
        }
    }

    if (!bNearby)
    {
        if (SmoothInsideAlpha > 0.001f || SmoothDoorLeakAlpha > 0.001f || bHasExternalOverride || bMusicSessionActive)
        {
            SmoothInsideAlpha = 0.f;
            SmoothDoorLeakAlpha = 0.f;
            SilenceAllVoices(0.50f);
            ReleaseExternalOverrides();
            bMusicSessionActive = false;
            CurrentMusicIndex = INDEX_NONE;
        }
        const bool bPlaying = AnyVoicePlaying();
        if (bPreloadRequested && !bPlaying
            && DistSq > FMath::Square(TavernAudioAssets::AudioUnloadRadiusCm)
            && (Now - LastPreloadNeededAtSec) >= TavernAudioAssets::AudioUnloadDelaySec)
        {
            ReleaseAudioAssets();
        }
        const float DesiredTick = (bInPreloadRange || bPlaying)
            ? TavernAudioAssets::AudioActiveTickIntervalSec
            : TavernAudioAssets::AudioIdleTickIntervalSec;
        if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, DesiredTick))
        {
            SetComponentTickInterval(DesiredTick);
        }
        return;
    }

    if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, TavernAudioAssets::AudioActiveTickIntervalSec))
    {
        SetComponentTickInterval(TavernAudioAssets::AudioActiveTickIntervalSec);
    }

    UpdateExternalActors(Now);
    ResolveLoadedSounds();

    SmoothInsideAlpha = FMath::FInterpTo(SmoothInsideAlpha, TargetInside, DeltaTime, TargetInside > SmoothInsideAlpha ? 4.2f : 2.8f);
    SmoothDoorLeakAlpha = FMath::FInterpTo(SmoothDoorLeakAlpha, TargetDoorLeak, DeltaTime, 3.5f);
    if (SmoothInsideAlpha < 0.002f && TargetInside == 0.f) SmoothInsideAlpha = 0.f;
    if (SmoothDoorLeakAlpha < 0.002f && TargetDoorLeak == 0.f) SmoothDoorLeakAlpha = 0.f;

    const float Presence = FMath::Max(SmoothInsideAlpha, SmoothDoorLeakAlpha);

    // Check dialogue state & player controller for music slider + dialogue ducking
    AFPSGAMEPlayerController* PC = Cast<AFPSGAMEPlayerController>(UGameplayStatics::GetPlayerController(World, 0));
    const bool bDialogueOpen = PC && PC->GetChapelDialogue() && PC->GetChapelDialogue()->IsOpen();
    SmoothDialogueDuck = FMath::FInterpTo(SmoothDialogueDuck, bDialogueOpen ? 0.45f : 1.0f, DeltaTime, 5.0f);

    if (Now >= NextPatronScanAt)
    {
        NextPatronScanAt = Now + 1.5;
        SeatedPatronCount = CountSeatedTaproomPatrons();
    }

    const float RainIntensity = Weather.IsValid() ? FMath::Clamp(Weather->GetEffectiveRainIntensity(), 0.f, 1.f) : 0.f;
    const float DayHour = Weather.IsValid() ? (FMath::Fmod(Weather->NormalizedDayTime * 24.f, 24.f)) : 12.f;
    const bool bDoorOpen = FrontDoor.IsValid() && FrontDoor->IsWindowOpen();

    UpdateHearthLayer(DeltaTime, Presence, LocalZ, DayHour);
    UpdateRainLayer(DeltaTime, SmoothInsideAlpha, LocalZ, RainIntensity, bDoorOpen);
    UpdateMurmurLayer(DeltaTime, SmoothInsideAlpha, LocalZ, bDialogueOpen);
    UpdateFoleyAndCreaks(DeltaTime, SmoothInsideAlpha, LocalZ, RainIntensity, bDialogueOpen);
    UpdateMusicPlaylist(DeltaTime, SmoothInsideAlpha, SmoothDoorLeakAlpha, LocalZ, bDialogueOpen, PC);
}

void UHillsTavernAudioComponent::UpdateHearthLayer(float DeltaTime, float Presence, float FloorZ, float DayHour)
{
    if (Presence <= 0.01f)
    {
        SetLoopVoiceVolume(HearthStewVoice, HearthStewSound, 0.f);
        SetLoopVoiceVolume(HearthFireVoice, HearthFireSound, 0.f);
        return;
    }

    HearthWaveClock += DeltaTime;
    // Active kitchen hours (07:00-22:00): gently breathe between stew simmer (#1) and pure crackling embers (#3)
    // Late night (22:00-07:00): settle smoothly into pure cozy crackling oak fire (#3)
    const bool bKitchenHours = (DayHour >= 7.0f && DayHour < 22.0f);
    const float TargetStew = bKitchenHours
        ? (0.55f + 0.35f * FMath::Sin(HearthWaveClock * (2.f * PI / 68.f)))
        : 0.0f;
    SmoothStewWeight = FMath::FInterpTo(SmoothStewWeight, TargetStew, DeltaTime, 0.35f);

    // Subtle vertical floor muffling on top of 3D attenuation (1F=1.0, 2F=0.72, 3F=0.45)
    const float FloorMul = FloorZ < 335.f ? 1.0f : (FloorZ < 635.f ? 0.72f : 0.45f);
    const float BaseGain = 0.80f * Presence * FloorMul * FMath::Lerp(0.75f, 1.0f, SmoothDialogueDuck);

    const float StewVol = BaseGain * FMath::Sqrt(FMath::Clamp(SmoothStewWeight, 0.f, 1.f));
    const float FireVol = BaseGain * FMath::Sqrt(FMath::Clamp(1.f - SmoothStewWeight, 0.f, 1.f));
    SetLoopVoiceVolume(HearthStewVoice, HearthStewSound, StewVol, 0.5f);
    SetLoopVoiceVolume(HearthFireVoice, HearthFireSound, FireVol, 0.5f);
}

void UHillsTavernAudioComponent::UpdateRainLayer(float DeltaTime, float Inside, float FloorZ, float RainIntensity, bool bDoorOpen)
{
    // Damp outdoor UDW wind/rain while sheltered inside the repaired tavern
    if (UFPSUDSBridgeComponent* Bridge = UDSBridge.Get())
    {
        const float Damping = Inside * (bDoorOpen ? 0.42f : 0.68f);
        Bridge->SetIndoorWeatherAudioDamping(Damping);
        if (Damping > 0.005f)
        {
            bHasExternalOverride = true;
        }
    }

    if (Inside <= 0.01f || RainIntensity <= 0.02f)
    {
        SetLoopVoiceVolume(RainWindowVoice, RainWindowSound, 0.f);
        SetLoopVoiceVolume(RainRoofVoice, RainRoofSound, 0.f);
        return;
    }

    // 1F: warm window rain dominant; 2F: balanced; 3F: attic roof rain right overhead
    const float RoofMix = FMath::Clamp((FloorZ - 180.f) / 520.f, 0.f, 1.f);
    const float WindowGain = 0.52f * Inside * RainIntensity * FMath::Lerp(0.95f, 0.36f, RoofMix);
    const float RoofGain   = 0.58f * Inside * RainIntensity * FMath::Lerp(0.16f, 1.00f, RoofMix);

    SetLoopVoiceVolume(RainWindowVoice, RainWindowSound, WindowGain, 0.6f);
    SetLoopVoiceVolume(RainRoofVoice, RainRoofSound, RoofGain, 0.6f);
}

void UHillsTavernAudioComponent::UpdateMurmurLayer(float DeltaTime, float Inside, float FloorZ, bool bDialogueOpen)
{
    const float TargetPatronPresence = (Inside > 0.02f && SeatedPatronCount > 0)
        ? FMath::Clamp(0.45f + 0.14f * float(SeatedPatronCount - 1), 0.45f, 1.0f)
        : 0.f;
    SmoothPatronWeight = FMath::FInterpTo(SmoothPatronWeight, TargetPatronPresence, DeltaTime, 0.7f);

    if (SmoothPatronWeight <= 0.01f || Inside <= 0.01f)
    {
        SetLoopVoiceVolume(PatronMurmurAVoice, PatronMurmurASound, 0.f);
        SetLoopVoiceVolume(PatronMurmurBVoice, PatronMurmurBSound, 0.f);
        return;
    }

    // Randomly weave/alternate between warm laughing chatter (A) and rugged evening clinking chatter (B)
    MurmurRetargetTimer -= DeltaTime;
    if (MurmurRetargetTimer <= 0.f)
    {
        MurmurRetargetTimer = FMath::FRandRange(26.f, 44.f);
        static const float Targets[3] = { 0.0f, 0.5f, 1.0f };
        float NextTarget = Targets[FMath::RandRange(0, 2)];
        if (FMath::IsNearlyEqual(NextTarget, TargetMurmurBlendB, 0.1f))
        {
            NextTarget = (TargetMurmurBlendB < 0.5f) ? 1.0f : 0.0f;
        }
        TargetMurmurBlendB = NextTarget;
    }
    CurrentMurmurBlendB = FMath::FInterpTo(CurrentMurmurBlendB, TargetMurmurBlendB, DeltaTime, 0.25f);

    // Muffle upstairs (2F/3F) and duck during NPC dialogue
    const float FloorMul = FloorZ < 335.f ? 1.0f : (FloorZ < 635.f ? 0.55f : 0.28f);
    const float TotalGain = 0.54f * Inside * SmoothPatronWeight * FloorMul * SmoothDialogueDuck;

    const float VolA = TotalGain * FMath::Sqrt(FMath::Clamp(1.f - CurrentMurmurBlendB, 0.f, 1.f));
    const float VolB = TotalGain * FMath::Sqrt(FMath::Clamp(CurrentMurmurBlendB, 0.f, 1.f));
    SetLoopVoiceVolume(PatronMurmurAVoice, PatronMurmurASound, VolA, 0.8f);
    SetLoopVoiceVolume(PatronMurmurBVoice, PatronMurmurBSound, VolB, 0.8f);
}

void UHillsTavernAudioComponent::UpdateFoleyAndCreaks(float DeltaTime, float Inside, float FloorZ, float RainIntensity, bool bDialogueOpen)
{
    AActor* Shell = GetOwner();
    if (!Shell || Inside < 0.45f)
    {
        return;
    }

    // 1. Sparse Bar & Kitchen 3D Foley (paused during Keeper dialogue; only audible on 1F/lower 2F)
    if (!bDialogueOpen && FloorZ < 520.f)
    {
        NextBarFoleyTimer -= DeltaTime;
        if (NextBarFoleyTimer <= 0.f)
        {
            const float MinWait = SeatedPatronCount > 0 ? 9.f : 13.f;
            const float MaxWait = SeatedPatronCount > 0 ? 17.f : 24.f;
            NextBarFoleyTimer = FMath::FRandRange(MinWait, MaxWait);

            // Exclude BarStool (index 3) when taproom has zero seated patrons so empty stools never scrape themselves
            TArray<int32, TInlineAllocator<5>> Pool;
            for (int32 i = 0; i < 5; ++i)
            {
                if (i == 3 && SeatedPatronCount == 0) continue;
                if (BarFoleySounds[i]) Pool.Add(i);
            }
            if (!Pool.IsEmpty())
            {
                int32 Pick = Pool[FMath::RandRange(0, Pool.Num() - 1)];
                if (Pick == LastBarFoleyIndex && Pool.Num() > 1)
                {
                    const int32 Pos = Pool.Find(Pick);
                    Pick = Pool[(Pos + 1 + FMath::RandRange(0, Pool.Num() - 2)) % Pool.Num()];
                }
                LastBarFoleyIndex = Pick;

                const bool bRefit = Shell->ActorHasTag(TEXT("VillageTavern.HallRoadR3"));
                FVector LocalAt(0.f, 0.f, 108.f);
                if (Pick == 0 || Pick == 1) // Mug / Ale Pour at counter
                {
                    LocalAt = bRefit ? FVector(-90.f, 458.f, 108.f) : FVector(-120.f, 182.f, 108.f);
                }
                else if (Pick == 2) // Stoneware dishes at kitchen pass-through
                {
                    LocalAt = bRefit ? FVector(280.f, 340.f, 106.f) : FVector(320.f, -34.f, 106.f);
                }
                else if (Pick == 3) // Stool shift at one of the dining tables
                {
                    static const FVector Tables[3] = {
                        FVector(-302.f, -202.f, 18.f),
                        FVector(367.f, -251.f, 18.f),
                        FVector(124.f, 102.f, 18.f)
                    };
                    LocalAt = Tables[FMath::RandRange(0, 2)];
                }
                else // Oak cask knock behind bar
                {
                    LocalAt = bRefit ? FVector(62.f, 742.f, 45.f) : FVector(62.f, 344.f, 45.f);
                }

                const FVector WorldAt = Shell->GetActorTransform().TransformPosition(LocalAt);
                const float Vol = FMath::FRandRange(0.52f, 0.68f) * Inside;
                const float Pitch = FMath::FRandRange(0.95f, 1.05f);
                ColdSteelSpatialAudio::PlayAtLocation(this, BarFoleySounds[Pick], WorldAt, EColdSteelAudioTier::IntimateFoley, Vol, Pitch);
            }
        }
    }

    // 2. Sparse Old Oak Timber & Floorboard Creaks (slightly more frequent upstairs or in rain/wind)
    NextCreakTimer -= DeltaTime;
    if (NextCreakTimer <= 0.f)
    {
        const bool bUpstairs = FloorZ >= 320.f;
        const bool bWindyOrWet = RainIntensity > 0.15f;
        const float MinGap = (bUpstairs || bWindyOrWet) ? 17.f : 25.f;
        const float MaxGap = (bUpstairs || bWindyOrWet) ? 31.f : 44.f;
        NextCreakTimer = FMath::FRandRange(MinGap, MaxGap);

        TArray<int32, TInlineAllocator<3>> Pool;
        for (int32 i = 0; i < 3; ++i)
        {
            if (WoodCreakSounds[i]) Pool.Add(i);
        }
        if (!Pool.IsEmpty())
        {
            int32 Pick = Pool[FMath::RandRange(0, Pool.Num() - 1)];
            if (Pick == LastCreakIndex && Pool.Num() > 1)
            {
                const int32 Pos = Pool.Find(Pick);
                Pick = Pool[(Pos + 1 + FMath::RandRange(0, Pool.Num() - 2)) % Pool.Num()];
            }
            LastCreakIndex = Pick;

            const float FloorBaseZ = FloorZ < 335.f ? 290.f : (FloorZ < 635.f ? 355.f : 655.f);
            const FVector LocalAt(FMath::FRandRange(-320.f, 320.f), FMath::FRandRange(-240.f, 360.f), FloorBaseZ);
            const FVector WorldAt = Shell->GetActorTransform().TransformPosition(LocalAt);
            const float Vol = FMath::FRandRange(0.40f, 0.56f) * Inside;
            const float Pitch = FMath::FRandRange(0.94f, 1.04f);
            ColdSteelSpatialAudio::PlayAtLocation(this, WoodCreakSounds[Pick], WorldAt, EColdSteelAudioTier::IntimateFoley, Vol, Pitch);
        }
    }
}

void UHillsTavernAudioComponent::RefillMusicShuffleBag()
{
    MusicShuffleBag.Reset();
    for (int32 i = 0; i < 5; ++i)
    {
        if (MusicTracks[i])
        {
            MusicShuffleBag.Add(i);
        }
    }
    for (int32 i = MusicShuffleBag.Num() - 1; i > 0; --i)
    {
        const int32 j = FMath::RandRange(0, i);
        MusicShuffleBag.Swap(i, j);
    }
    // Never play the same track back-to-back across shuffle bag boundaries
    if (MusicShuffleBag.Num() > 1 && MusicShuffleBag[0] == LastMusicIndex)
    {
        MusicShuffleBag.Swap(0, FMath::RandRange(1, MusicShuffleBag.Num() - 1));
    }
}

void UHillsTavernAudioComponent::AdvanceNextMusicTrack()
{
    if (!TavernMusicVoice)
    {
        return;
    }
    if (MusicShuffleBag.IsEmpty())
    {
        RefillMusicShuffleBag();
    }
    if (MusicShuffleBag.IsEmpty())
    {
        return;
    }

    const int32 NextIdx = MusicShuffleBag[0];
    MusicShuffleBag.RemoveAt(0);
    USoundBase* Track = MusicTracks[NextIdx].Get();
    if (!Track)
    {
        return;
    }

    CurrentMusicIndex = NextIdx;
    LastMusicIndex = NextIdx;
    TavernMusicVoice->SetSound(Track);
    TavernMusicVoice->FadeIn(1.2f, 1.0f);
}

void UHillsTavernAudioComponent::UpdateMusicPlaylist(
    float DeltaTime,
    float Inside,
    float DoorLeak,
    float FloorZ,
    bool bDialogueOpen,
    AFPSGAMEPlayerController* PC)
{
    const bool bMusicAllowed = TavernAudioAssets::CVarTavernMusic.GetValueOnGameThread() != 0;
    const float MusicPresence = bMusicAllowed ? FMath::Max(Inside, DoorLeak * 0.55f) : 0.f;

    // Crossfade outdoor S_HillsDesert down to 0 as player enters the repaired tavern
    if (PC)
    {
        DuckedController = PC;
        const float OutdoorMul = bMusicAllowed ? (1.f - Inside) : 1.f;
        PC->SetRegionMusicDuckMultiplier(OutdoorMul);
        if (OutdoorMul < 0.999f)
        {
            bHasExternalOverride = true;
        }
    }

    if (!TavernMusicVoice)
    {
        return;
    }

    if (MusicPresence <= 0.01f)
    {
        if (bMusicSessionActive || TavernMusicVoice->IsPlaying())
        {
            TavernMusicVoice->FadeOut(1.2f, 0.f);
            bMusicSessionActive = false;
            CurrentMusicIndex = INDEX_NONE;
            MusicGapTimer = 0.f;
        }
        return;
    }

    const float UserMusicVol = PC ? PC->GetHubMusicUserVolume() : 1.f;
    const float FloorScale = FloorZ < 335.f ? 1.0f : (FloorZ < 635.f ? 0.78f : 0.58f);
    const float TargetVol = 0.56f * UserMusicVol * FloorScale * SmoothDialogueDuck * MusicPresence;

    if (!bMusicSessionActive)
    {
        bMusicSessionActive = true;
        MusicGapTimer = 0.f;
        TavernMusicVoice->SetVolumeMultiplier(TargetVol);
        AdvanceNextMusicTrack();
        return;
    }

    TavernMusicVoice->SetVolumeMultiplier(TargetVol);

    if (!TavernMusicVoice->IsPlaying())
    {
        if (CurrentMusicIndex == INDEX_NONE)
        {
            AdvanceNextMusicTrack();
        }
        else if (MusicGapTimer <= 0.f)
        {
            // Cozy natural breath between songs so hearth fire sparkles through
            MusicGapTimer = FMath::FRandRange(1.6f, 3.2f);
        }
        else
        {
            MusicGapTimer -= DeltaTime;
            if (MusicGapTimer <= 0.f)
            {
                AdvanceNextMusicTrack();
            }
        }
    }
}

void UHillsTavernAudioComponent::SetLoopVoiceVolume(UAudioComponent* Voice, USoundBase* Sound, float TargetVolume, float FadeInSec)
{
    if (!Voice)
    {
        return;
    }
    if (TargetVolume <= 0.004f || !Sound)
    {
        if (Voice->IsPlaying())
        {
            Voice->FadeOut(0.40f, 0.f);
        }
        return;
    }
    if (!Voice->IsPlaying() || Voice->Sound != Sound)
    {
        Voice->SetSound(Sound);
        Voice->SetVolumeMultiplier(TargetVolume);
        Voice->FadeIn(FadeInSec, 1.0f);
    }
    else if (!FMath::IsNearlyEqual(Voice->VolumeMultiplier, TargetVolume, 0.005f))
    {
        Voice->SetVolumeMultiplier(TargetVolume);
    }
}

void UHillsTavernAudioComponent::SilenceAllVoices(float FadeOutSec)
{
    for (UAudioComponent* Voice : {
        HearthStewVoice.Get(),
        HearthFireVoice.Get(),
        RainWindowVoice.Get(),
        RainRoofVoice.Get(),
        PatronMurmurAVoice.Get(),
        PatronMurmurBVoice.Get(),
        TavernMusicVoice.Get() })
    {
        if (Voice && Voice->IsPlaying())
        {
            if (FadeOutSec > 0.f) Voice->FadeOut(FadeOutSec, 0.f);
            else Voice->Stop();
        }
    }
}

void UHillsTavernAudioComponent::ReleaseExternalOverrides()
{
    if (AFPSGAMEPlayerController* PC = DuckedController.Get())
    {
        PC->SetRegionMusicDuckMultiplier(1.f);
    }
    DuckedController.Reset();

    if (UFPSUDSBridgeComponent* Bridge = UDSBridge.Get())
    {
        Bridge->SetIndoorWeatherAudioDamping(0.f);
    }
    bHasExternalOverride = false;
}

void UHillsTavernAudioComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    SilenceAllVoices(0.f);
    ReleaseExternalOverrides();
    ReleaseAudioAssets();
    Super::EndPlay(Reason);
}
