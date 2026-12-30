#include "FPSSplitBoltTrailSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"
#include "TimerManager.h"

namespace SplitBoltVFX
{
    static TAutoConsoleVariable<int32> Enabled(TEXT("fps.SplitBoltFX"), 1,
        TEXT("M1911 Split-Bolt electric-blue curved trajectory VFX; cosmetic only."));
    static TAutoConsoleVariable<float> Emission(TEXT("fps.SplitBoltFX.Emission"), 3.4f,
        TEXT("Split-Bolt core blue trail emission."));
    static TAutoConsoleVariable<float> Width(TEXT("fps.SplitBoltFX.WidthCM"), 2.6f,
        TEXT("Split-Bolt base core beam diameter in cm (screen-size floor compensated)."));
    static TAutoConsoleVariable<float> Hold(TEXT("fps.SplitBoltFX.HoldSeconds"), 0.22f,
        TEXT("Stationary curved blue arc hold time after impact."));
    static TAutoConsoleVariable<float> Fade(TEXT("fps.SplitBoltFX.FadeSeconds"), 0.48f,
        TEXT("Curved blue arc tail-to-head fade duration after hold."));

    // Luminous ice-cyan core + deep saturated electric-blue outer halo.
    const FLinearColor CoreBlue(0.16f, 0.72f, 1.0f);
    const FLinearColor HaloBlue(0.03f, 0.30f, 1.0f);
    const FLinearColor SparkBlue(0.10f, 0.62f, 1.0f);
    const FLinearColor FlareBlue(0.12f, 0.66f, 1.0f);
}

bool UFPSSplitBoltTrailSubsystem::DoesSupportWorldType(EWorldType::Type Type) const
{
    return Type == EWorldType::Game || Type == EWorldType::PIE;
}

TStatId UFPSSplitBoltTrailSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(FPSSplitBoltTrailFX, STATGROUP_Tickables);
}

void UFPSSplitBoltTrailSubsystem::OnWorldBeginPlay(UWorld& World)
{
    Super::OnWorldBeginPlay(World);
    if (World.GetNetMode() == NM_DedicatedServer
        || IsRunningDedicatedServer()
        || (World.GetGameInstance() && World.GetGameInstance()->IsDedicatedServerInstance()))
    {
        return;
    }

    const TArray<FSoftObjectPath> Paths = {
        MaterialAsset.ToSoftObjectPath(),
        CrystalAsset.ToSoftObjectPath(),
        CylinderAsset.ToSoftObjectPath(),
        PlaneAsset.ToSoftObjectPath(),
        LaunchSoundLocal0.ToSoftObjectPath(),
        LaunchSoundLocal1.ToSoftObjectPath(),
        LaunchSoundLocal2.ToSoftObjectPath(),
        LaunchSoundWorld0.ToSoftObjectPath(),
        LaunchSoundWorld1.ToSoftObjectPath(),
        LaunchSoundWorld2.ToSoftObjectPath(),
        LaunchAttenuation.ToSoftObjectPath(),
        LaunchLocalConcurrency.ToSoftObjectPath(),
        LaunchWorldConcurrency.ToSoftObjectPath()
    };
    // Keep AssetLoad handle alive until Deinitialize so async-loaded audio soft refs survive GC.
    AssetLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths, FStreamableDelegate::CreateWeakLambda(this, [this]() { Prepare(); }));
}

void UFPSSplitBoltTrailSubsystem::Prepare()
{
    if (bReady || !AssetLoad || !GetWorld() || GetWorld()->bIsTearingDown)
        return;
    if (!MaterialAsset.Get() || !CrystalAsset.Get() || !CylinderAsset.Get() || !PlaneAsset.Get())
    {
        AssetLoad.Reset();
        return;
    }
#if WITH_EDITOR
    if (CrystalAsset->IsCompiling() || CylinderAsset->IsCompiling() || PlaneAsset->IsCompiling())
    {
        GetWorld()->GetTimerManager().SetTimerForNextTick(this, &UFPSSplitBoltTrailSubsystem::Prepare);
        return;
    }
#endif

    Segments.SetNum(SegmentCount);
    Sparks.SetNum(SparkCount);
    Flares.SetNum(FlareCount);
    Replays.SetNum(ReplayCount);
    LiveRecords.SetNum(LiveRecordCount);

    const int32 Counts[GroupCount] = { SegmentCount, SegmentCount, SparkCount, FlareCount };
    const FLinearColor Tints[GroupCount] = {
        SplitBoltVFX::CoreBlue,
        SplitBoltVFX::HaloBlue,
        SplitBoltVFX::SparkBlue,
        SplitBoltVFX::FlareBlue
    };
    const float Emissions[GroupCount] = { 3.4f, 0.92f, 2.3f, 2.6f };

    for (int32 G = 0; G < GroupCount; ++G)
    {
        auto* R = NewObject<UInstancedStaticMeshComponent>(this);
        R->SetMobility(EComponentMobility::Movable);
        R->SetStaticMesh(G == SparkGroup ? CrystalAsset.Get() : (G == FlareGroup ? PlaneAsset.Get() : CylinderAsset.Get()));
        auto* MID = UMaterialInstanceDynamic::Create(MaterialAsset.Get(), this);
        MID->SetScalarParameterValue(TEXT("Layer"), G == SparkGroup ? 3.f : (G == FlareGroup ? 2.f : static_cast<float>(G)));
        MID->SetVectorParameterValue(TEXT("Tint"), Tints[G]);
        MID->SetScalarParameterValue(TEXT("Emission"), Emissions[G]);
        R->SetMaterial(0, MID);
        R->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        R->SetGenerateOverlapEvents(false);
        R->SetCanEverAffectNavigation(false);
        R->SetCastShadow(false);
        R->bReceivesDecals = false;
        R->bAffectDistanceFieldLighting = false;
        R->bAffectDynamicIndirectLighting = false;
        R->SetVisibleInRayTracing(false);
        R->SetCullDistance(9000.f);
        R->SetNumCustomDataFloats(3);
        Transforms[G].Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), Counts[G]);
        R->PreAllocateInstancesMemory(Counts[G]);
        R->AddInstances(Transforms[G], false, true, false);
        R->RegisterComponentWithWorld(GetWorld());
        Renderers.Add(R);
        Materials.Add(MID);
    }

    for (int32 I = 0; I < 2; ++I)
    {
        auto* L = NewObject<UPointLightComponent>(this);
        L->SetMobility(EComponentMobility::Movable);
        L->SetCastShadows(false);
        L->SetLightColor(SplitBoltVFX::CoreBlue);
        L->SetIntensityUnits(ELightUnits::Lumens);
        L->SetAttenuationRadius(190.f);
        L->SetSourceRadius(3.5f);
        L->SetIndirectLightingIntensity(0.f);
        L->SetVolumetricScatteringIntensity(0.f);
        L->SetVisibility(false);
        L->RegisterComponentWithWorld(GetWorld());
        Lights.Add(L);
    }

    // Keep AssetLoad alive until Deinitialize() so audio soft pointers remain GC-rooted.
    bReady = true;
}

void UFPSSplitBoltTrailSubsystem::Write(int32 Group, int32 Index, const FTransform& Transform, float Alpha, float Length, float Age)
{
    Transforms[Group][Index] = Transform;
    Renderers[Group]->SetCustomDataValue(Index, 0, Alpha, false);
    Renderers[Group]->SetCustomDataValue(Index, 1, Length, false);
    Renderers[Group]->SetCustomDataValue(Index, 2, Age, false);
    Dirty[Group] = true;
}

void UFPSSplitBoltTrailSubsystem::Hide(int32 Group, int32 Index)
{
    if (Transforms[Group][Index].GetScale3D().IsZero())
        return;
    Write(Group, Index, FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), 0.f);
}

int32 UFPSSplitBoltTrailSubsystem::AllocSegmentSlot()
{
    for (int32 Step = 0; Step < SegmentCount; ++Step)
    {
        const int32 Idx = (NextSegmentCursor + Step) % SegmentCount;
        if (!Segments[Idx].Active)
        {
            NextSegmentCursor = (Idx + 1) % SegmentCount;
            return Idx;
        }
    }
    const int32 Recycled = NextSegmentCursor;
    NextSegmentCursor = (NextSegmentCursor + 1) % SegmentCount;
    return Recycled;
}

void UFPSSplitBoltTrailSubsystem::RecordLiveTrail(UObject* Source, int32 TrailId, double Now)
{
    for (auto& Rec : LiveRecords)
    {
        if (Rec.TrailId == TrailId && Rec.Source.Get() == Source && Now - Rec.RecordedAt < 4.0)
            return;
    }
    auto& Slot = LiveRecords[NextLiveRecord];
    NextLiveRecord = (NextLiveRecord + 1) % LiveRecordCount;
    Slot.Source = Source;
    Slot.TrailId = TrailId;
    Slot.RecordedAt = Now;
}

bool UFPSSplitBoltTrailSubsystem::WasRenderedLive(UObject* Source, int32 TrailId, double Now) const
{
    for (const auto& Rec : LiveRecords)
    {
        if (Rec.TrailId == TrailId && Rec.Source.Get() == Source && Now - Rec.RecordedAt < 4.0)
            return true;
    }
    return false;
}

int32 UFPSSplitBoltTrailSubsystem::MoteSlot(const FMote* Pool, int32 Count) const
{
    int32 Oldest = 0;
    for (int32 I = 0; I < Count; ++I)
    {
        if (!Pool[I].Active)
            return I;
        if (Pool[I].Born < Pool[Oldest].Born)
            Oldest = I;
    }
    return Oldest;
}

void UFPSSplitBoltTrailSubsystem::SpawnMote(bool bSpark, const FVector& Point, const FVector& Velocity,
    float Scale, float Life, float Strength)
{
    if (!GetWorld() || Sparks.Num() < SparkCount || Flares.Num() < FlareCount)
        return;
    FMote* Pool = bSpark ? Sparks.GetData() : Flares.GetData();
    auto& P = Pool[MoteSlot(Pool, bSpark ? SparkCount : FlareCount)];
    P.Origin = Point;
    P.Velocity = Velocity;
    P.Born = GetWorld()->GetTimeSeconds();
    P.Life = Life;
    P.Strength = Strength;
    P.Active = true;
    P.Rotation = bSpark ? FRotationMatrix::MakeFromZ(Velocity.GetSafeNormal(SMALL_NUMBER, FVector::UpVector)).Rotator() : FRotator::ZeroRotator;
    P.Spin = FRotator(Random.FRandRange(-520.f, 520.f), Random.FRandRange(-720.f, 720.f), Random.FRandRange(-520.f, 520.f));
    P.Size = bSpark
        ? FVector(Random.FRandRange(1.4f, 2.6f), Random.FRandRange(1.6f, 3.0f), Random.FRandRange(7.f, 16.f)) * Scale
        : FVector(Scale, Scale, Scale);
}

void UFPSSplitBoltTrailSubsystem::PlayLaunchAudio(const FVector& Muzzle, AActor* Shooter)
{
    UWorld* World = GetWorld();
    if (!World || !AssetLoad || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
        return;
    if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
        return;

    // Anti-fatigue variant pick (never repeats the same variant twice in a row) + subtle +/-1.5% pitch micro-shift.
    int32 Idx = Random.RandHelper(3);
    if (Idx == LastLaunchVariant)
        Idx = (Idx + 1 + Random.RandHelper(2)) % 3;
    LastLaunchVariant = Idx;
    const float Pitch = Random.FRandRange(0.985f, 1.015f);

    const APawn* PawnShooter = Cast<APawn>(Shooter);
    const bool bLocalShooter = IsValid(PawnShooter) && PawnShooter->IsLocallyControlled();

    if (bLocalShooter)
    {
        USoundBase* const LocalBank[3] = { LaunchSoundLocal0.Get(), LaunchSoundLocal1.Get(), LaunchSoundLocal2.Get() };
        USoundBase* Sound = LocalBank[Idx] ? LocalBank[Idx] : LocalBank[0];
        if (Sound)
            UGameplayStatics::PlaySound2D(this, Sound, 0.88f, Pitch, 0.f, LaunchLocalConcurrency.Get(), PawnShooter, false);
        return;
    }

    if (!UGameplayStatics::AreAnyListenersWithinRange(this, Muzzle, 2700.f))
        return;

    USoundBase* const WorldBank[3] = { LaunchSoundWorld0.Get(), LaunchSoundWorld1.Get(), LaunchSoundWorld2.Get() };
    USoundBase* Sound = WorldBank[Idx] ? WorldBank[Idx] : WorldBank[0];
    if (Sound)
        UGameplayStatics::PlaySoundAtLocation(this, Sound, Muzzle, 0.82f, Pitch, 0.f, LaunchAttenuation.Get(), LaunchWorldConcurrency.Get());
}

void UFPSSplitBoltTrailSubsystem::SpawnLaunchFlash(const FVector& Muzzle, const FVector& Direction, AActor* Shooter)
{
    PlayLaunchAudio(Muzzle, Shooter);
    if (!bReady || !GetWorld() || SplitBoltVFX::Enabled.GetValueOnGameThread() == 0)
        return;
    const FVector SafeDir = Direction.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
    SpawnMote(false, Muzzle + SafeDir * 4.f, SafeDir * 35.f, 28.f, 0.12f, 0.92f);
    for (int32 I = 0; I < 3; ++I)
    {
        const FVector Vel = (SafeDir * 0.65f + Random.VRand() * 0.55f).GetSafeNormal() * Random.FRandRange(90.f, 210.f);
        SpawnMote(true, Muzzle, Vel, 0.55f, Random.FRandRange(0.16f, 0.28f), 0.8f);
    }
    const int32 LightIdx = Pulses[0].Born < Pulses[1].Born ? 0 : 1;
    Pulses[LightIdx] = { Muzzle + SafeDir * 8.f, GetWorld()->GetTimeSeconds(), 0.72f };
    bActive = true;
}

void UFPSSplitBoltTrailSubsystem::SpawnBurst(const FVector& Point, const FVector& Normal, bool bHitTarget)
{
    if (!bReady || !GetWorld() || SplitBoltVFX::Enabled.GetValueOnGameThread() == 0)
        return;
    const FVector Facing = Normal.IsNearlyZero() ? FVector::UpVector : Normal.GetSafeNormal();
    const FVector Origin = Point + Facing * 2.5f;
    const float Scale = bHitTarget ? 0.95f : 0.68f;
    const int32 Count = bHitTarget ? 12 : 7;

    SpawnMote(false, Origin, FVector::ZeroVector, 56.f * Scale, 0.16f, 1.0f);
    for (int32 I = 0; I < Count; ++I)
    {
        const FVector Vel = (Random.VRand() + Facing * 0.35f + FVector::UpVector * 0.14f).GetSafeNormal()
            * Random.FRandRange(120.f, 340.f) * Scale;
        SpawnMote(true, Origin, Vel, Scale * 0.85f, Random.FRandRange(0.22f, 0.38f), Random.FRandRange(0.7f, 1.0f));
    }
    for (int32 I = 0; I < (bHitTarget ? 4 : 2); ++I)
    {
        SpawnMote(false, Origin, Random.VRand() * Random.FRandRange(45.f, 130.f) * Scale,
            Random.FRandRange(3.5f, 7.f) * Scale, 0.30f, 0.65f);
    }
    const int32 LightIdx = Pulses[0].Born < Pulses[1].Born ? 0 : 1;
    Pulses[LightIdx] = { Origin, GetWorld()->GetTimeSeconds(), Scale };
    bActive = true;
}

void UFPSSplitBoltTrailSubsystem::AddInternalSegment(UObject* Source, int32 TrailId,
    const FVector& Start, const FVector& End, float SeqFraction, double Now)
{
    if (FVector::DistSquared(Start, End) < 0.25f)
        return;
    const int32 Slot = AllocSegmentSlot();
    auto& S = Segments[Slot];
    S.Source = Source;
    S.TrailId = TrailId;
    S.Start = Start;
    S.End = End;
    S.Born = Now;
    S.Ended = Now;
    S.SeqFraction = SeqFraction;
    S.Active = true;
    S.Finished = false;
    S.bPulse = false;
    bActive = true;
}

bool UFPSSplitBoltTrailSubsystem::CanDrawPulse() const
{
    return bReady && GetWorld() && SplitBoltVFX::Enabled.GetValueOnGameThread()!=0;
}
void UFPSSplitBoltTrailSubsystem::EndPulse(UObject* Source,int32 TrailId)
{
    if(bReady && GetWorld())MarkTrailFinished(Source,TrailId,GetWorld()->GetTimeSeconds(),true);
}
void UFPSSplitBoltTrailSubsystem::MarkTrailFinished(UObject* Source, int32 TrailId, double Now, bool bPulse)
{
    TArray<int32, TInlineAllocator<32>> Indices;
    for (int32 I = 0; I < SegmentCount; ++I)
    {
        if (Segments[I].Active && Segments[I].TrailId == TrailId && Segments[I].Source.Get() == Source)
            Indices.Add(I);
    }
    if (Indices.IsEmpty())
        return;
    Indices.Sort([this](int32 A, int32 B) { return Segments[A].Born < Segments[B].Born; });
    const float Denom = static_cast<float>(FMath::Max(1, Indices.Num() - 1));
    for (int32 K = 0; K < Indices.Num(); ++K)
    {
        auto& S = Segments[Indices[K]];
        S.Finished = true;
        S.Ended = Now;
        S.bPulse = bPulse;
        S.SeqFraction = static_cast<float>(K) / Denom;
    }
}

void UFPSSplitBoltTrailSubsystem::PushLiveSegment(UObject* Source, int32 TrailId, const FVector& Start, const FVector& End)
{
    if (!bReady || !Source || !GetWorld() || SplitBoltVFX::Enabled.GetValueOnGameThread() == 0)
        return;
    const double Now = GetWorld()->GetTimeSeconds();
    RecordLiveTrail(Source, TrailId, Now);
    AddInternalSegment(Source, TrailId, Start, End, 0.5f, Now);
}

void UFPSSplitBoltTrailSubsystem::FinishLiveTrail(UObject* Source, int32 TrailId,
    const FVector& ImpactPoint, const FVector& ImpactNormal, bool bHitTarget)
{
    if (!bReady || !Source || !GetWorld())
        return;
    const double Now = GetWorld()->GetTimeSeconds();
    RecordLiveTrail(Source, TrailId, Now);
    MarkTrailFinished(Source, TrailId, Now);
    SpawnBurst(ImpactPoint, ImpactNormal, bHitTarget);
}

void UFPSSplitBoltTrailSubsystem::PlayReplicatedArc(UObject* Source, int32 TrailId,
    const TArray<FVector>& Points, const FVector& ImpactNormal, bool bHitTarget, float FlightSpeedCM)
{
    if (!bReady || !Source || !GetWorld() || Points.Num() < 2 || SplitBoltVFX::Enabled.GetValueOnGameThread() == 0)
        return;
    const double Now = GetWorld()->GetTimeSeconds();
    if (WasRenderedLive(Source, TrailId, Now))
        return;

    float TotalLen = 0.f;
    for (int32 I = 1; I < Points.Num(); ++I)
        TotalLen += FVector::Dist(Points[I - 1], Points[I]);
    if (TotalLen < 1.f)
        return;

    int32 Slot = 0;
    for (int32 I = 0; I < ReplayCount; ++I)
    {
        if (!Replays[I].Active)
        {
            Slot = I;
            break;
        }
        if (Replays[I].StartTime < Replays[Slot].StartTime)
            Slot = I;
    }

    auto& Rep = Replays[Slot];
    Rep.Source = Source;
    Rep.TrailId = TrailId;
    Rep.Points = Points;
    Rep.ImpactNormal = ImpactNormal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
    Rep.StartTime = Now;
    Rep.Duration = FMath::Clamp(TotalLen / FMath::Max(FlightSpeedCM * 1.35f, 4000.f), 0.04f, 0.16f);
    Rep.NextSegment = 0;
    Rep.bHitTarget = bHitTarget;
    Rep.Active = true;
    bActive = true;
}

void UFPSSplitBoltTrailSubsystem::Tick(float DeltaTime)
{
    UWorld* World = GetWorld();
    if (!World)
        return;

    const double Now = World->GetTimeSeconds();
    const bool bEnabled = SplitBoltVFX::Enabled.GetValueOnGameThread() != 0;

    // Advance smooth remote-client curved polyline replays.
    for (int32 R = 0; R < ReplayCount; ++R)
    {
        auto& Rep = Replays[R];
        if (!Rep.Active)
            continue;
        if (!bEnabled || Rep.Points.Num() < 2 || !Rep.Source.IsValid())
        {
            Rep.Active = false;
            continue;
        }
        const int32 TotalSegs = Rep.Points.Num() - 1;
        const float Progress = FMath::Clamp(static_cast<float>((Now - Rep.StartTime) / FMath::Max(Rep.Duration, 0.01f)), 0.f, 1.f);
        const int32 TargetSeg = FMath::Clamp(FMath::CeilToInt(Progress * TotalSegs), 1, TotalSegs);
        while (Rep.NextSegment < TargetSeg)
        {
            const float Frac = static_cast<float>(Rep.NextSegment) / static_cast<float>(FMath::Max(1, TotalSegs - 1));
            AddInternalSegment(Rep.Source.Get(), Rep.TrailId,
                Rep.Points[Rep.NextSegment], Rep.Points[Rep.NextSegment + 1], Frac, Now);
            ++Rep.NextSegment;
        }
        if (Rep.NextSegment >= TotalSegs)
        {
            MarkTrailFinished(Rep.Source.Get(), Rep.TrailId, Now);
            SpawnBurst(Rep.Points.Last(), Rep.ImpactNormal, Rep.bHitTarget);
            Rep.Active = false;
        }
    }

    // Multiplayer-safe local controller camera lookup (never bare GetFirstPlayerController).
    FVector Eye = FVector::ZeroVector;
    FRotator View = FRotator::ZeroRotator;
    float FOV = 90.f;
    int32 Width = 1920, Height = 1080;
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (APlayerController* PC = It->Get(); PC && PC->IsLocalController())
        {
            PC->GetPlayerViewPoint(Eye, View);
            PC->GetViewportSize(Width, Height);
            if (PC->PlayerCameraManager)
                FOV = PC->PlayerCameraManager->GetFOVAngle();
            break;
        }
    }

    const float CMPerDepthPixel = 2.f * FMath::Tan(FMath::DegreesToRadians(FOV * 0.5f)) / FMath::Max(1, Width);
    const float HoldSec = FMath::Clamp(SplitBoltVFX::Hold.GetValueOnGameThread(), 0.02f, 0.8f);
    const float FadeSec = FMath::Clamp(SplitBoltVFX::Fade.GetValueOnGameThread(), 0.05f, 1.5f);
    const float BaseWidthCM = FMath::Clamp(SplitBoltVFX::Width.GetValueOnGameThread(), 0.8f, 8.f);
    const float CoreEmission = FMath::Clamp(SplitBoltVFX::Emission.GetValueOnGameThread(), 0.2f, 8.f);
    float PrevCoreEmission = -1.f;
    if (!Materials[CoreGroup]->GetScalarParameterValue(TEXT("Emission"), PrevCoreEmission)
        || !FMath::IsNearlyEqual(PrevCoreEmission, CoreEmission, 1e-3f))
    {
        Materials[CoreGroup]->SetScalarParameterValue(TEXT("Emission"), CoreEmission);
    }

    bActive = false;
    for (int32 R = 0; R < ReplayCount; ++R)
    {
        if (Replays[R].Active)
        {
            bActive = true;
            break;
        }
    }

    for (int32 I = 0; I < SegmentCount; ++I)
    {
        auto& S = Segments[I];
        if (!S.Active)
            continue;
        // Safety expiry for unfinished orphaned segments (e.g. actor destroyed mid-flight).
        if (!S.Finished && (!S.Source.IsValid() || Now - S.Born > 1.8))
        {
            S.Finished = true;
            S.Ended = Now;
        }
        // Subtle tail-to-head fade stagger so the glowing blue arc gracefully vanishes from muzzle -> target.
        const float Hold=S.bPulse?FMath::Min(HoldSec,.095f):HoldSec;
        const float Fade=S.bPulse?FMath::Min(FadeSec,.24f):FadeSec;
        const float TailBias=S.Finished?(1.f-S.SeqFraction)*(Hold*.45f):0.f;
        const float Age=S.Finished?FMath::Max(0.f,float(Now-S.Ended)+TailBias):0.f;
        if(!bEnabled || (S.Finished && Age>=Hold+Fade))
        {
            S.Active=false;
            Hide(CoreGroup,I);
            Hide(HaloGroup,I);
            continue;
        }
        const float Alpha=(S.bPulse?.72f:1.f)*(Age<=Hold?1.f:
            FMath::Pow(FMath::Clamp(1.f-(Age-Hold)/Fade,0.f,1.f),1.55f));
        const FVector Span = S.End - S.Start;
        const float RawLength = Span.Size();
        if (RawLength < 0.2f)
        {
            S.Active = false;
            Hide(CoreGroup, I);
            Hide(HaloGroup, I);
            continue;
        }
        const FVector Center = (S.Start + S.End) * 0.5f;
        const float Depth = FMath::Max(1.f, static_cast<float>(FVector::DotProduct(Center - Eye, View.Vector())));
        const float Diameter = FMath::Clamp(FMath::Max(BaseWidthCM, Depth * CMPerDepthPixel * 1.9f), 1.0f, 7.5f);
        // Overlap curved polyline joints slightly so segments fuse into a continuous glowing curve.
        const float JointOverlap = FMath::Min(Diameter * 0.55f, 3.2f);
        const float Length = RawLength + JointOverlap;
        const FQuat Rotation = FRotationMatrix::MakeFromZ(Span).ToQuat();

        Write(CoreGroup, I, FTransform(Rotation, Center, FVector(Diameter, Diameter, Length) / 100.f), Alpha, Length, Age);
        Write(HaloGroup, I, FTransform(Rotation, Center, FVector(Diameter * 3.4f, Diameter * 3.4f, Length) / 100.f), Alpha * 0.44f, Length, Age);
        bActive = true;
    }

    for (int32 G = SparkGroup; G <= FlareGroup; ++G)
    {
        FMote* Pool = (G == SparkGroup) ? Sparks.GetData() : Flares.GetData();
        const int32 Count = (G == SparkGroup) ? SparkCount : FlareCount;
        for (int32 I = 0; I < Count; ++I)
        {
            auto& P = Pool[I];
            if (!P.Active)
                continue;
            const float Age = FMath::Max(0.f, static_cast<float>(Now - P.Born));
            if (!bEnabled || Age >= P.Life)
            {
                P.Active = false;
                Hide(G, I);
                continue;
            }
            const float T = Age / FMath::Max(P.Life, 0.001f);
            const FVector At = P.Origin + P.Velocity * ((1.f - FMath::Exp(-4.2f * Age)) / 4.2f) - FVector(0.f, 0.f, 52.f * Age * Age);
            const bool bSpark = (G == SparkGroup);
            const FQuat Rotation = bSpark
                ? (P.Rotation + P.Spin * Age).Quaternion()
                : FRotationMatrix::MakeFromZ((Eye - At).GetSafeNormal(SMALL_NUMBER, FVector::UpVector)).ToQuat();
            const float Growth = bSpark ? 1.f : (1.f + Age * 2.1f);
            const float Alpha = P.Strength * (bSpark ? FMath::Pow(1.f - T, 1.45f) : FMath::Pow(1.f - T, 2.1f));
            Write(G, I, FTransform(Rotation, At, P.Size * (Growth / 100.f)), Alpha, 0.f, Age);
            bActive = true;
        }
    }

    for (int32 I = 0; I < 2; ++I)
    {
        const float Age = static_cast<float>(Now - Pulses[I].Born);
        const bool bLit = bEnabled && Pulses[I].Strength > 0.f && Age >= 0.f && Age < 0.14f;
        Lights[I]->SetVisibility(bLit);
        if (bLit)
        {
            Lights[I]->SetWorldLocation(Pulses[I].Position);
            Lights[I]->SetIntensity(75.f * Pulses[I].Strength * FMath::Exp(-Age * 26.f));
            bActive = true;
        }
    }

    for (int32 G = 0; G < GroupCount; ++G)
    {
        if (Dirty[G])
        {
            Renderers[G]->BatchUpdateInstancesTransforms(0, Transforms[G], true, true, true);
            Dirty[G] = false;
        }
    }
}

void UFPSSplitBoltTrailSubsystem::Deinitialize()
{
    bReady = false;
    bActive = false;
    if (AssetLoad)
    {
        AssetLoad->CancelHandle();
        AssetLoad.Reset();
    }
    for (const auto& R : Renderers)
    {
        if (IsValid(R))
            R->DestroyComponent();
    }
    for (const auto& L : Lights)
    {
        if (IsValid(L))
            L->DestroyComponent();
    }
    Renderers.Reset();
    Materials.Reset();
    Lights.Reset();
    Super::Deinitialize();
}
