#include "MountainObservatoryBell.h"
#include "../FPSGAMEPlayerController.h"
#include "../FPSWeatherManager.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace ObservatoryBellConst
{
    static constexpr double StrikeCooldownSeconds = 0.22;
    static constexpr float GravityMps2 = 9.81f;
    static constexpr float RestAngleThresholdDeg = 0.08f;
    static constexpr float RestVelThresholdDegPerSec = 0.14f;
    static constexpr float ClockPollPeriodSeconds = 1.0f;

    static const TCHAR* DefaultBellMeshPath = TEXT("/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelBell.SM_ChapelBell");
    static const TCHAR* DefaultSoundAPath = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Audio/S_Obs_BellToll_01.S_Obs_BellToll_01");
    static const TCHAR* DefaultSoundBPath = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Audio/S_Obs_BellToll_02.S_Obs_BellToll_02");
    static const TCHAR* DefaultAttenPath  = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Audio/ATT_ObservatoryBell_3D.ATT_ObservatoryBell_3D");
}

AMountainObservatoryBell::AMountainObservatoryBell()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;

    bReplicates = true;
    SetReplicateMovement(false);
    bAlwaysRelevant = false;
    SetNetUpdateFrequency(10.f);
    SetMinNetUpdateFrequency(0.5f);
    SetNetCullDistanceSquared(FMath::Square(42000.0f));
    SetCanBeDamaged(true);

    BeamPivotRoot = CreateDefaultSubobject<USceneComponent>(TEXT("BeamPivotRoot"));
    SetRootComponent(BeamPivotRoot);
    BeamPivotRoot->SetMobility(EComponentMobility::Movable);

    SwingingYoke = CreateDefaultSubobject<USceneComponent>(TEXT("SwingingYoke"));
    SwingingYoke->SetupAttachment(BeamPivotRoot);
    SwingingYoke->SetMobility(EComponentMobility::Movable);

    BellMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BellMesh"));
    BellMesh->SetupAttachment(SwingingYoke);
    BellMesh->SetMobility(EComponentMobility::Movable);
    BellMesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    BellMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    BellMesh->SetCanEverAffectNavigation(false);
    BellMesh->SetCastShadow(true);
    BellMesh->bReceivesDecals = false;
    BellMesh->bVisibleInRayTracing = false;
    BellMesh->bAffectDistanceFieldLighting = false;
    BellMesh->LDMaxDrawDistance = 55000.0f;
    BellMesh->ComponentTags.Add(TEXT("Impact.Metal"));
    BellMesh->ComponentTags.Add(TEXT("Observatory.Bell"));

    BellTollSoundA = TSoftObjectPtr<USoundBase>(FSoftObjectPath(ObservatoryBellConst::DefaultSoundAPath));
    BellTollSoundB = TSoftObjectPtr<USoundBase>(FSoftObjectPath(ObservatoryBellConst::DefaultSoundBPath));
    BellAttenuation = TSoftObjectPtr<USoundAttenuation>(FSoftObjectPath(ObservatoryBellConst::DefaultAttenPath));
}

void AMountainObservatoryBell::ConfigureBellMesh(UStaticMesh* InBellMesh, float TargetHeightCm)
{
    if (!BellMesh || !InBellMesh)
    {
        return;
    }
    BellMesh->SetStaticMesh(InBellMesh);
    const FBox BBox = InBellMesh->GetBoundingBox();
    const float RawHeight = FMath::Max(1.0f, static_cast<float>(BBox.Max.Z - BBox.Min.Z));
    const float Scale = FMath::Clamp(TargetHeightCm / RawHeight, 0.05f, 20.0f);
    BellMesh->SetRelativeScale3D(FVector(Scale));
    // Hang cleanly from BeamPivotRoot (Z=0 at top of bell headstock, extending downward to -TargetHeightCm)
    const FVector CenterXY(-0.5 * (BBox.Min.X + BBox.Max.X) * Scale, -0.5 * (BBox.Min.Y + BBox.Max.Y) * Scale, -BBox.Max.Z * Scale);
    BellMesh->SetRelativeLocation(CenterXY);
    BellMesh->SetRelativeRotation(FRotator::ZeroRotator);
}

void AMountainObservatoryBell::BeginPlay()
{
    Super::BeginPlay();

    // Async preload bronze bell audio ONLY on clients/listen-server (dedicated server iron wall!)
    const bool bAudioAllowed = (GetNetMode() != NM_DedicatedServer) && !IsRunningDedicatedServer() && !GUsingNullRHI;
    if (bAudioAllowed)
    {
        TArray<FSoftObjectPath> AssetsToLoad;
        if (!BellTollSoundA.IsNull()) AssetsToLoad.Add(BellTollSoundA.ToSoftObjectPath());
        if (!BellTollSoundB.IsNull()) AssetsToLoad.Add(BellTollSoundB.ToSoftObjectPath());
        if (!BellAttenuation.IsNull()) AssetsToLoad.Add(BellAttenuation.ToSoftObjectPath());
        if (!AssetsToLoad.IsEmpty())
        {
            AudioLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(AssetsToLoad);
        }
    }

    if (HasAuthority() && bEnableHourlyChime && GetWorld())
    {
        if (AFPSWeatherManager* Weather = ResolveWeatherManager())
        {
            const float Hours = FMath::Fmod(Weather->NormalizedDayTime * 24.0f + 24.0f, 24.0f);
            LastTrackedHour = FMath::FloorToInt(Hours) % 24;
        }
        GetWorld()->GetTimerManager().SetTimer(
            ClockPollTimer,
            this,
            &AMountainObservatoryBell::PollWeatherClock,
            ObservatoryBellConst::ClockPollPeriodSeconds,
            true);
    }
}

void AMountainObservatoryBell::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (GetWorld())
    {
        GetWorld()->GetTimerManager().ClearTimer(ClockPollTimer);
    }
    AudioLoadHandle.Reset();
    Super::EndPlay(EndPlayReason);
}

AFPSWeatherManager* AMountainObservatoryBell::ResolveWeatherManager()
{
    if (CachedWeather.IsValid())
    {
        return CachedWeather.Get();
    }
    if (UWorld* World = GetWorld())
    {
        for (TActorIterator<AFPSWeatherManager> It(World); It; ++It)
        {
            if (IsValid(*It))
            {
                CachedWeather = *It;
                return *It;
            }
        }
    }
    return nullptr;
}

void AMountainObservatoryBell::PollWeatherClock()
{
    if (!HasAuthority() || !bEnableHourlyChime)
    {
        return;
    }
    AFPSWeatherManager* Weather = ResolveWeatherManager();
    if (!Weather)
    {
        return;
    }
    const float Hours = FMath::Fmod(Weather->NormalizedDayTime * 24.0f + 24.0f, 24.0f);
    const int32 CurrentHour = FMath::FloorToInt(Hours) % 24;
    if (LastTrackedHour == INDEX_NONE)
    {
        LastTrackedHour = CurrentHour;
        return;
    }
    if (CurrentHour != LastTrackedHour)
    {
        LastTrackedHour = CurrentHour;
        // Classic 12-hour cathedral chime count (1..12 strikes)
        const int32 Hour12 = CurrentHour % 12;
        RemainingHourlyTolls = (Hour12 == 0) ? 12 : Hour12;
        NextHourlyTollCountdown = 0.0f;
        SetActorTickEnabled(true);
    }
}

void AMountainObservatoryBell::DispatchNextHourlyToll()
{
    if (!HasAuthority() || RemainingHourlyTolls <= 0)
    {
        return;
    }
    --RemainingHourlyTolls;
    const FVector PullDir = bHourlySwingSign ? GetActorRightVector() : -GetActorRightVector();
    bHourlySwingSign = !bHourlySwingSign;
    MulticastStrikeBell(PullDir.GetSafeNormal(), 0.92f, true);
    NextHourlyTollCountdown = FMath::Max(0.8f, HourlyTollIntervalSeconds);
}

float AMountainObservatoryBell::TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
    if (DamageAmount <= 0.0f)
    {
        return 0.0f;
    }
    FVector StrikeDir = GetActorForwardVector();
    if (DamageEvent.IsOfType(FPointDamageEvent::ClassID))
    {
        const FPointDamageEvent& Pt = static_cast<const FPointDamageEvent&>(DamageEvent);
        if (!Pt.ShotDirection.IsNearlyZero())
        {
            StrikeDir = Pt.ShotDirection.GetSafeNormal();
        }
    }
    else if (DamageEvent.IsOfType(FRadialDamageEvent::ClassID))
    {
        const FRadialDamageEvent& Rad = static_cast<const FRadialDamageEvent&>(DamageEvent);
        StrikeDir = (GetActorLocation() - Rad.Origin).GetSafeNormal(SMALL_NUMBER, GetActorForwardVector());
    }
    else if (IsValid(DamageCauser))
    {
        StrikeDir = (GetActorLocation() - DamageCauser->GetActorLocation()).GetSafeNormal(SMALL_NUMBER, GetActorForwardVector());
    }

    const float Strength = FMath::Clamp(0.75f + DamageAmount * 0.012f, 0.70f, 1.45f);
    if (HasAuthority())
    {
        ServerStrikeBell(StrikeDir, Strength, false);
    }
    return DamageAmount;
}

bool AMountainObservatoryBell::NotifyWorldImpact(const FHitResult& Hit, const FVector& StrikeDirection, float Strength)
{
    AMountainObservatoryBell* Bell = Cast<AMountainObservatoryBell>(Hit.GetActor());
    if (!IsValid(Bell))
    {
        return false;
    }
    FVector Dir = StrikeDirection;
    if (Dir.IsNearlyZero())
    {
        Dir = -Hit.ImpactNormal;
    }
    Dir = Dir.GetSafeNormal(SMALL_NUMBER, Bell->GetActorRightVector());
    const float ClampedStrength = FMath::Clamp(Strength, 0.55f, 1.45f);

    if (Bell->HasAuthority())
    {
        Bell->ServerStrikeBell(Dir, ClampedStrength, false);
        return true;
    }

    // Remote client hit: route through local PlayerController Server RPC for full multiplayer sync
    if (UWorld* World = Bell->GetWorld())
    {
        if (AFPSGAMEPlayerController* PC = Cast<AFPSGAMEPlayerController>(World->GetFirstPlayerController()))
        {
            PC->ServerStrikeObservatoryBell(Bell, Dir, ClampedStrength);
            return true;
        }
    }
    return false;
}

void AMountainObservatoryBell::ServerStrikeBell(FVector StrikeDirection, float Strength, bool bHourlyToll)
{
    if (!HasAuthority())
    {
        return;
    }
    UWorld* World = GetWorld();
    const double Now = World ? World->GetTimeSeconds() : 0.0;
    if (!bHourlyToll && (Now - LastStrikeWorldTime) < ObservatoryBellConst::StrikeCooldownSeconds)
    {
        return;
    }
    LastStrikeWorldTime = Now;
    const FVector SafeDir = StrikeDirection.GetSafeNormal(SMALL_NUMBER, GetActorRightVector());
    MulticastStrikeBell(SafeDir, FMath::Clamp(Strength, 0.50f, 1.50f), bHourlyToll);
}

void AMountainObservatoryBell::MulticastStrikeBell_Implementation(FVector_NetQuantizeNormal StrikeDirection, float Strength, bool bHourlyToll)
{
    ApplyLocalSwingAndAudio(FVector(StrikeDirection), Strength, bHourlyToll);
}

void AMountainObservatoryBell::ApplyLocalSwingAndAudio(const FVector& StrikeDirection, float Strength, bool bHourlyToll)
{
    // Project horizontal impact vector into BeamPivotRoot local space so the bell swings naturally away from the hit!
    const FVector LocalDir = GetActorTransform().InverseTransformVectorNoScale(StrikeDirection);
    FVector2D Horiz(LocalDir.X, LocalDir.Y);
    if (Horiz.SizeSquared() < 0.04)
    {
        Horiz = FVector2D(0.0, bHourlySwingSign ? 1.0 : -1.0);
    }
    else
    {
        Horiz.Normalize();
    }

    // +X force pushes the hanging bottom (+Z=-118) toward +X -> negative Pitch in UE left-handed frame;
    // +Y force pushes the hanging bottom toward +Y -> positive Roll in UE left-handed frame.
    const float ImpulseDegPerSec = (bHourlyToll ? 62.0f : 78.0f) * FMath::Clamp(Strength, 0.55f, 1.50f);
    SwingVelDegPerSec.X += static_cast<float>(Horiz.Y) * ImpulseDegPerSec;
    SwingVelDegPerSec.Y += static_cast<float>(-Horiz.X) * ImpulseDegPerSec;
    // Cap angular velocity so repeated hits build a grand swing without spinning over the beam
    SwingVelDegPerSec.X = FMath::Clamp(SwingVelDegPerSec.X, -155.0f, 155.0f);
    SwingVelDegPerSec.Y = FMath::Clamp(SwingVelDegPerSec.Y, -155.0f, 155.0f);

    SetActorTickEnabled(true);

    // Play deep resonant 3D bronze tower bell chime (strictly skipped on dedicated servers!)
    const bool bAudioAllowed = (GetNetMode() != NM_DedicatedServer) && !IsRunningDedicatedServer() && !GUsingNullRHI;
    if (!bAudioAllowed || !GetWorld())
    {
        return;
    }
    USoundBase* SoundA = BellTollSoundA.Get();
    USoundBase* SoundB = BellTollSoundB.Get();
    USoundBase* Chosen = ((TollParity++ & 1) == 0) ? (SoundA ? SoundA : SoundB) : (SoundB ? SoundB : SoundA);
    if (!Chosen)
    {
        Chosen = BellTollSoundA.LoadSynchronous();
    }
    if (!Chosen)
    {
        return;
    }
    USoundAttenuation* Atten = BellAttenuation.Get();
    const FVector ChimePos = BellMesh ? BellMesh->GetComponentLocation() : GetActorLocation();
    const float Volume = FMath::Clamp((bHourlyToll ? 0.96f : 0.85f) * FMath::Sqrt(FMath::Clamp(Strength, 0.55f, 1.45f)), 0.55f, 1.15f);
    const float Pitch = bHourlyToll ? FMath::FRandRange(0.992f, 1.008f) : FMath::FRandRange(0.97f, 1.03f);
    UGameplayStatics::PlaySoundAtLocation(this, Chosen, ChimePos, Volume, Pitch, 0.0f, Atten);
}

void AMountainObservatoryBell::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (HasAuthority() && RemainingHourlyTolls > 0)
    {
        NextHourlyTollCountdown -= DeltaSeconds;
        if (NextHourlyTollCountdown <= 0.0f)
        {
            DispatchNextHourlyToll();
        }
    }

    // Substepped 2-axis damped nonlinear pendulum integration (zero jitter at any frame rate)
    const float OmegaSq = ObservatoryBellConst::GravityMps2 / FMath::Max(0.25f, EffectivePendulumLengthM);
    float Remaining = FMath::Min(DeltaSeconds, 0.1f);
    constexpr float MaxStep = 0.016f;
    while (Remaining > KINDA_SMALL_NUMBER)
    {
        const float Dt = FMath::Min(Remaining, MaxStep);
        Remaining -= Dt;

        const double RadX = FMath::DegreesToRadians(SwingAngleDeg.X);
        const double RadY = FMath::DegreesToRadians(SwingAngleDeg.Y);
        const double AccX = -FMath::RadiansToDegrees(static_cast<double>(OmegaSq) * FMath::Sin(RadX)) - SwingDamping * SwingVelDegPerSec.X;
        const double AccY = -FMath::RadiansToDegrees(static_cast<double>(OmegaSq) * FMath::Sin(RadY)) - SwingDamping * SwingVelDegPerSec.Y;

        SwingVelDegPerSec.X += static_cast<float>(AccX * Dt);
        SwingVelDegPerSec.Y += static_cast<float>(AccY * Dt);
        SwingAngleDeg.X += SwingVelDegPerSec.X * Dt;
        SwingAngleDeg.Y += SwingVelDegPerSec.Y * Dt;

        // Soft beam-stop clamp so the swinging bronze skirt never clips the belfry rafters
        if (FMath::Abs(SwingAngleDeg.X) > MaxSwingAngleDeg)
        {
            SwingAngleDeg.X = FMath::Sign(SwingAngleDeg.X) * MaxSwingAngleDeg;
            SwingVelDegPerSec.X *= -0.35f;
        }
        if (FMath::Abs(SwingAngleDeg.Y) > MaxSwingAngleDeg)
        {
            SwingAngleDeg.Y = FMath::Sign(SwingAngleDeg.Y) * MaxSwingAngleDeg;
            SwingVelDegPerSec.Y *= -0.35f;
        }
    }

    if (SwingingYoke)
    {
        SwingingYoke->SetRelativeRotation(FRotator(SwingAngleDeg.Y, 0.0f, SwingAngleDeg.X));
    }

    // Auto-sleep to ZERO idle Tick cost once settled and hourly chimes finished!
    const bool bSettled = (SwingAngleDeg.SizeSquared() < FMath::Square(ObservatoryBellConst::RestAngleThresholdDeg))
        && (SwingVelDegPerSec.SizeSquared() < FMath::Square(ObservatoryBellConst::RestVelThresholdDegPerSec));
    if (bSettled && RemainingHourlyTolls <= 0)
    {
        SwingAngleDeg = FVector2D::ZeroVector;
        SwingVelDegPerSec = FVector2D::ZeroVector;
        if (SwingingYoke)
        {
            SwingingYoke->SetRelativeRotation(FRotator::ZeroRotator);
        }
        SetActorTickEnabled(false);
    }
}
