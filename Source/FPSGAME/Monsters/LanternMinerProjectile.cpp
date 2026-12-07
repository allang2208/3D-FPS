#include "LanternMinerProjectile.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/FireMagicDamage.h"
#include "../WorldGeneration/VillageHotOil.h"
#include "Components/AudioComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/GameStateBase.h"
#include "GenericTeamAgentInterface.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
double Cross2D(FVector2D A, FVector2D B) { return A.X * B.Y - A.Y * B.X; }

FVector2D ClosestPointOnSegment2D(FVector2D P, FVector2D A, FVector2D B)
{
    const FVector2D E = B - A;
    const double T = FMath::Clamp(FVector2D::DotProduct(P - A, E) / FMath::Max(1.e-8, E.SizeSquared()), 0.0, 1.0);
    return A + E * T;
}

FName FactionOfPawn(const APawn* Pawn)
{
    if (!Pawn) return NAME_None;
    if (Pawn->IsPlayerControlled() || Pawn->ActorHasTag(TEXT("Friendly")) || Pawn->ActorHasTag(TEXT("Player"))) return TEXT("Player");
    if (Pawn->ActorHasTag(TEXT("Enemy")) || Pawn->FindComponentByClass<UMonsterCombatComponent>()) return TEXT("Enemy");
    return NAME_None;
}

uint8 TeamOfPawn(const APawn* Pawn)
{
    if (!Pawn) return FGenericTeamId::NoTeam.GetId();
    if (const auto* Agent = Cast<IGenericTeamAgentInterface>(Pawn->GetController()))
        if (Agent->GetGenericTeamId() != FGenericTeamId::NoTeam) return Agent->GetGenericTeamId().GetId();
    if (const auto* Agent = Cast<IGenericTeamAgentInterface>(Pawn)) return Agent->GetGenericTeamId().GetId();
    return FGenericTeamId::NoTeam.GetId();
}

void ConfigureCaveSafeFireLight(UPointLightComponent* Light, float Intensity, float Radius, float MaxDraw)
{
    if (!Light) return;
    Light->SetMobility(EComponentMobility::Movable);
    Light->SetCastShadows(false);
    Light->SetCastVolumetricShadow(false);
    Light->SetUseInverseSquaredFalloff(false);
    Light->SetIntensityUnits(ELightUnits::Unitless);
    Light->SetLightFalloffExponent(7.5f);
    Light->SetInverseExposureBlend(0.76f);
    Light->SetIntensity(Intensity);
    Light->SetLightColor(FLinearColor(1.0f, 0.50f, 0.16f));
    Light->SetAttenuationRadius(Radius);
    Light->SetSourceRadius(16.f);
    Light->SetSoftSourceRadius(28.f);
    Light->SetSpecularScale(0.20f);
    Light->SetVolumetricScatteringIntensity(0.f);
    Light->SetMaxDrawDistance(MaxDraw);
    Light->SetMaxDistanceFadeRange(750.f);
}

struct FBurnVertex
{
    FVector Ground = FVector::ZeroVector;
    FVector Normal = FVector::UpVector;
    float Coverage = 0.f;
    float Variation = 0.f;
    float Arrival = 0.f;
    bool Valid = false;
};
}

// ============================================================================
// ALanternBurnZone
// ============================================================================
ALanternBurnZone::ALanternBurnZone()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetNetUpdateFrequency(2.f);
    PrimaryActorTick.TickInterval = 0.05f;
    SetCanBeDamaged(false);
    Tags.Add(TEXT("LanternBurnZone"));

    Surface = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("BurnSurface"));
    SetRootComponent(Surface);
    Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Surface->SetGenerateOverlapEvents(false);
    Surface->SetCanEverAffectNavigation(false);
    Surface->SetCastShadow(false);
    Surface->bEnableComplexCollision = false;
    Surface->SetDeferredCollisionUpdatesEnabled(true, false);
    Surface->SetTangentsType(EDynamicMeshComponentTangentsMode::AutoCalculated);

    FireLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("BurnFireLight"));
    FireLight->SetupAttachment(Surface);
    FireLight->SetRelativeLocation(FVector(0.f, 0.f, 45.f));
    ConfigureCaveSafeFireLight(FireLight, 3.25f, 680.f, 3800.f);

    static ConstructorHelpers::FObjectFinder<UMaterialInterface> Mat(TEXT("/Game/Monsters/MineZombies/Materials/M_LanternBurnZone.M_LanternBurnZone"));
    static ConstructorHelpers::FObjectFinder<USoundBase> LoopSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_BurnLoop.S_LanternMiner_BurnLoop"));
    if (Mat.Succeeded()) BurnMaterial = Mat.Object;
    if (LoopSfx.Succeeded()) BurnLoopSound = LoopSfx.Object;
}

void ALanternBurnZone::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME_CONDITION(ALanternBurnZone, Seed, COND_InitialOnly);
    DOREPLIFETIME_CONDITION(ALanternBurnZone, Tuning, COND_InitialOnly);
    DOREPLIFETIME_CONDITION(ALanternBurnZone, NetworkStartTime, COND_InitialOnly);
}

void ALanternBurnZone::InitializeFrom(APawn* Source, const FLanternBurnSettings& Settings)
{
    Tuning = Settings;
    Tuning.Interval = FMath::Max(0.1f, Tuning.Interval);
    Tuning.Duration = FMath::Max(Tuning.Interval, Tuning.Duration);
    Tuning.Radius = FMath::Max(50.f, Tuning.Radius);
    Tuning.SpreadSeconds = FMath::Clamp(Tuning.SpreadSeconds, 0.f, Tuning.Duration);
    Tuning.FadeSeconds = FMath::Max(0.1f, Tuning.FadeSeconds);
    Seed = Tuning.ShapeSeed != 0 ? Tuning.ShapeSeed : FMath::RandRange(1, MAX_int32 - 1);
    SourcePawn = Source;
    NetworkStartTime = GetWorld()->GetTimeSeconds();
    SourceFaction = FactionOfPawn(Source);
    if (Source)
    {
        DamageInstigator = Source->GetController();
        SourceTeam = TeamOfPawn(Source);
        SetOwner(Source->GetOwner());
        if (Source->ActorHasTag(TEXT("DevelopmentSpawned"))) Tags.AddUnique(TEXT("DevelopmentSpawned"));
    }
}

void ALanternBurnZone::BeginPlay()
{
    Super::BeginPlay();
    if (!BurnMaterial || !BuildFootprint())
    {
        Destroy();
        return;
    }
    FlameMat = Surface->CreateDynamicMaterialInstance(0, BurnMaterial);
    const auto* GS = GetWorld()->GetGameState();
    const double Age = HasAuthority() ? 0.0 : FMath::Max(0.0, (GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds()) - NetworkStartTime);
    StartTime = GetWorld()->GetTimeSeconds() - Age;

    if (FlameMat)
    {
        FlameMat->SetScalarParameterValue(TEXT("Spread"), GetSpreadProgress(static_cast<float>(Age)));
        FlameMat->SetScalarParameterValue(TEXT("Fade"), 1.f);
    }

    if (GetNetMode() == NM_DedicatedServer)
    {
        if (FireLight) FireLight->SetVisibility(false);
    }
    else if (BurnLoopSound)
    {
        BurnAudio = NewObject<UAudioComponent>(this, TEXT("BurnLoopAudio"));
        BurnAudio->SetupAttachment(Surface);
        BurnAudio->bAutoActivate = false;
        BurnAudio->bAutoDestroy = false;
        BurnAudio->bStopWhenOwnerDestroyed = true;
        BurnAudio->bOverrideAttenuation = true;
        BurnAudio->AttenuationOverrides.bAttenuate = true;
        BurnAudio->AttenuationOverrides.bSpatialize = true;
        BurnAudio->AttenuationOverrides.FalloffDistance = 1200.f;
        BurnAudio->SetSound(BurnLoopSound);
        BurnAudio->SetRelativeLocation(FVector(0.f, 0.f, 20.f));
        BurnAudio->RegisterComponent();
        BurnAudio->FadeIn(0.15f, 0.85f);
    }

    if (HasAuthority())
    {
        GetWorldTimerManager().SetTimer(DamageTimer, this, &ThisClass::PulseDamage, Tuning.Interval, true, Tuning.Interval);
        SetLifeSpan(Tuning.Duration + Tuning.FadeSeconds + 0.15f);
    }
}

float ALanternBurnZone::GetSpreadProgress(float Age) const
{
    if (Tuning.SpreadSeconds <= 0.f) return 1.f;
    const float T = FMath::Clamp(Age / Tuning.SpreadSeconds, 0.f, 1.f);
    return 0.10f + 0.90f * (1.f - FMath::Square(1.f - T));
}

void ALanternBurnZone::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const float Age = static_cast<float>(GetWorld()->GetTimeSeconds() - StartTime);
    const float Spread = GetSpreadProgress(Age);
    const float FadeOut = FMath::Clamp((Age - Tuning.Duration) / FMath::Max(0.05f, Tuning.FadeSeconds), 0.f, 1.f);
    const float Fade = 1.f - FadeOut;

    if (FlameMat)
    {
        FlameMat->SetScalarParameterValue(TEXT("Spread"), Spread);
        FlameMat->SetScalarParameterValue(TEXT("Fade"), Fade);
    }
    if (GetNetMode() != NM_DedicatedServer)
    {
        if (FireLight)
        {
            const float Flicker = 1.f + 0.12f * FMath::Sin(Age * 13.3f * 2.f * PI) + 0.06f * FMath::Sin(Age * 21.7f + float(Seed % 97));
            FireLight->SetIntensity(3.25f * Flicker * Spread * Fade);
        }
        if (BurnAudio && !bAudioFadingOut && Age >= Tuning.Duration)
        {
            bAudioFadingOut = true;
            BurnAudio->FadeOut(Tuning.FadeSeconds, 0.f);
        }
    }
}

bool ALanternBurnZone::TraceGround(FVector LocalXY, FVector& Ground, FVector& Normal) const
{
    const FVector Probe = GetActorTransform().TransformPosition(FVector(LocalXY.X, LocalXY.Y, 0.f));
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternBurnGround), false, this);
    if (SourcePawn.IsValid()) Query.AddIgnoredActor(SourcePawn.Get());

    TArray<FHitResult> Hits;
    GetWorld()->LineTraceMultiByObjectType(Hits, Probe + FVector(0, 0, 45), Probe - FVector(0, 0, 95), Objects, Query);
    for (const auto& Hit : Hits)
    {
        const auto* Comp = Hit.GetComponent();
        if (!Comp || Cast<APawn>(Hit.GetActor()) || Comp->GetCollisionResponseToChannel(ECC_Pawn) != ECR_Block) continue;
        if (Hit.ImpactNormal.Z < 0.72f || Hit.ImpactPoint.Z > GetActorLocation().Z + 22.f || Hit.ImpactPoint.Z < GetActorLocation().Z - 75.f) return false;
        Ground = GetActorTransform().InverseTransformPosition(Hit.ImpactPoint);
        Normal = GetActorTransform().InverseTransformVectorNoScale(Hit.ImpactNormal).GetSafeNormal();
        return true;
    }
    return false;
}

bool ALanternBurnZone::BuildFootprint()
{
    using namespace UE::Geometry;
    FRandomStream Random(Seed);
    const float P3 = Random.FRandRange(0.f, 2.f * PI);
    const float P5 = Random.FRandRange(0.f, 2.f * PI);
    const float RX = Tuning.Radius * Random.FRandRange(0.94f, 1.06f);
    const float RY = Tuning.Radius * Random.FRandRange(0.90f, 1.04f);
    auto RadMod = [&](float A) { return 1.f + 0.12f * FMath::Sin(3.f * A + P3) + 0.06f * FMath::Sin(5.f * A + P5); };

    FDynamicMesh3 Mesh;
    Mesh.EnableAttributes();
    Mesh.Attributes()->EnablePrimaryColors();
    auto* Normals = Mesh.Attributes()->PrimaryNormals();
    auto* UVs = Mesh.Attributes()->PrimaryUV();
    auto* Colors = Mesh.Attributes()->PrimaryColors();
    GroundTriangles.Reset();
    QueryRadius = 0.f;

    auto Emit = [&](FBurnVertex A, FBurnVertex B, FBurnVertex C)
    {
        if (!A.Valid || !B.Valid || !C.Valid) return;
        const FVector Cross = FVector::CrossProduct(B.Ground - A.Ground, C.Ground - A.Ground);
        if (Cross.SizeSquared() < 0.001) return;
        const float HRange = FMath::Max3(A.Ground.Z, B.Ground.Z, C.Ground.Z) - FMath::Min3(A.Ground.Z, B.Ground.Z, C.Ground.Z);
        if (HRange > 16.f || FMath::Abs(Cross.GetSafeNormal().Z) < 0.72f) return;
        if (Cross.Z > 0.0) Swap(B, C);
        const int32 Start = Mesh.VertexCount();
        for (const FBurnVertex& V : {A, B, C})
        {
            const FVector Film = V.Ground + V.Normal * 1.2f;
            Mesh.AppendVertex(FVector3d(Film));
            Normals->AppendElement(FVector3f(V.Normal));
            UVs->AppendElement(FVector2f(V.Ground.X / 120.f, V.Ground.Y / 120.f));
            // M_LanternBurnZone expects R=Coverage, G=Variation, B=Arrival!
            Colors->AppendElement(FVector4f(V.Coverage, V.Variation, V.Arrival, 1.f));
            QueryRadius = FMath::Max(QueryRadius, static_cast<float>(V.Ground.Size2D()));
        }
        const int32 TriId = Mesh.AppendTriangle(Start, Start + 1, Start + 2);
        const FIndex3i Idx(Start, Start + 1, Start + 2);
        Normals->SetTriangle(TriId, Idx);
        UVs->SetTriangle(TriId, Idx);
        Colors->SetTriangle(TriId, Idx);
        GroundTriangles.Add({A.Ground, B.Ground, C.Ground, FVector(A.Coverage, B.Coverage, C.Coverage), FVector(A.Arrival, B.Arrival, C.Arrival)});
    };

    const float Var = Random.FRand();
    auto Sample = [&](FVector2D P, float T)
    {
        FBurnVertex V;
        V.Valid = TraceGround(FVector(P.X, P.Y, 0.f), V.Ground, V.Normal);
        V.Coverage = FMath::Clamp((1.f - T) / 0.22f, 0.f, 1.f);
        V.Variation = Var;
        V.Arrival = T;
        return V;
    };

    constexpr int32 Sectors = 48;
    constexpr int32 Rings = 4;
    const FBurnVertex Center = Sample(FVector2D::ZeroVector, 0.f);
    TArray<FBurnVertex> Prev;
    for (int32 R = 1; R <= Rings; ++R)
    {
        TArray<FBurnVertex> Curr;
        Curr.Reserve(Sectors);
        const float T = R / float(Rings);
        for (int32 I = 0; I < Sectors; ++I)
        {
            const float A = 2.f * PI * I / Sectors;
            const float M = RadMod(A);
            Curr.Add(Sample(FVector2D(FMath::Cos(A) * RX * M * T, FMath::Sin(A) * RY * M * T), T));
        }
        for (int32 I = 0; I < Sectors; ++I)
        {
            const int32 Next = (I + 1) % Sectors;
            if (R == 1) Emit(Center, Curr[I], Curr[Next]);
            else { Emit(Prev[I], Curr[I], Curr[Next]); Emit(Prev[I], Curr[Next], Prev[Next]); }
        }
        Prev = MoveTemp(Curr);
    }

    if (GroundTriangles.IsEmpty()) return false;
    Surface->SetMesh(MoveTemp(Mesh));
    return true;
}

bool ALanternBurnZone::TouchesGround(const APawn* Target, float Spread) const
{
    if (!Target) return false;
    const FVector WorldFeet = Target->GetActorLocation() - FVector(0.f, 0.f, Target->GetSimpleCollisionHalfHeight());
    const FVector Feet = GetActorTransform().InverseTransformPosition(WorldFeet);
    const FVector2D P(Feet.X, Feet.Y);
    const double FootRad = FMath::Max(12.f, Target->GetSimpleCollisionRadius() * 0.75f);

    for (const auto& Tri : GroundTriangles)
    {
        if (Spread < FMath::Min3(Tri.Arrival.X, Tri.Arrival.Y, Tri.Arrival.Z)) continue;
        const FVector2D A(Tri.A.X, Tri.A.Y), B(Tri.B.X, Tri.B.Y), C(Tri.C.X, Tri.C.Y);
        const double Den = Cross2D(B - A, C - A);
        if (FMath::Abs(Den) < 1.e-8) continue;
        FVector2D Contact = P;
        const double WB = Cross2D(P - A, C - A) / Den;
        const double WC = Cross2D(B - A, P - A) / Den;
        if (WB < 0.0 || WC < 0.0 || WB + WC > 1.0)
        {
            const FVector2D AB = ClosestPointOnSegment2D(P, A, B);
            const FVector2D BC = ClosestPointOnSegment2D(P, B, C);
            const FVector2D CA = ClosestPointOnSegment2D(P, C, A);
            Contact = FVector2D::DistSquared(P, AB) < FVector2D::DistSquared(P, BC) ? AB : BC;
            if (FVector2D::DistSquared(P, CA) < FVector2D::DistSquared(P, Contact)) Contact = CA;
            if (FVector2D::DistSquared(P, Contact) > FootRad * FootRad) continue;
        }
        const double V = Cross2D(Contact - A, C - A) / Den;
        const double W = Cross2D(B - A, Contact - A) / Den;
        const double U = 1.0 - V - W;
        const double GZ = Tri.A.Z * U + Tri.B.Z * V + Tri.C.Z * W;
        const double Cov = Tri.Coverage.X * U + Tri.Coverage.Y * V + Tri.Coverage.Z * W;
        if (Cov > 0.12 && FMath::Abs(Feet.Z - GZ) < 28.f) return true;
    }
    return false;
}

bool ALanternBurnZone::IsHostile(const APawn* Target) const
{
    if (!IsValid(Target) || Target == SourcePawn.Get() || !Target->CanBeDamaged() || MonsterTargeting::IsDownedArtisan(Target)) return false;
    if (const auto* HP = Target->FindComponentByClass<UFPSCombatHealthComponent>(); HP && HP->IsDead()) return false;
    if (const auto* C = Target->FindComponentByClass<UMonsterCombatComponent>(); C && C->IsDead()) return false;
    const uint8 OtherTeam = TeamOfPawn(Target);
    if (SourceTeam != 255 && OtherTeam != 255)
        return FGenericTeamId::GetAttitude(FGenericTeamId(SourceTeam), FGenericTeamId(OtherTeam)) == ETeamAttitude::Hostile;
    const FName OtherFaction = FactionOfPawn(Target);
    return !OtherFaction.IsNone() && !SourceFaction.IsNone() && OtherFaction != SourceFaction;
}

void ALanternBurnZone::PulseDamage()
{
    const float Scheduled = (DamagePulses + 1) * Tuning.Interval;
    if (!HasAuthority() || Scheduled > Tuning.Duration + KINDA_SMALL_NUMBER)
    {
        GetWorldTimerManager().ClearTimer(DamageTimer);
        return;
    }
    ++DamagePulses;
    const float Spread = GetSpreadProgress(static_cast<float>(GetWorld()->GetTimeSeconds() - StartTime));
    TArray<FOverlapResult> Contacts;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternBurnTargets), false, this);
    GetWorld()->OverlapMultiByObjectType(Contacts, GetActorLocation() + FVector(0, 0, 55), FQuat::Identity,
        FCollisionObjectQueryParams(ECC_Pawn), FCollisionShape::MakeSphere(QueryRadius + 100.f), Query);
    TSet<APawn*> Visited;
    for (const auto& Contact : Contacts)
    {
        auto* Target = Cast<APawn>(MonsterTargeting::DamageRecipient(Contact.GetActor()));
        if (!Target || Visited.Contains(Target)) continue;
        Visited.Add(Target);
        if (!IsHostile(Target) || !TouchesGround(MonsterTargeting::ContactBody(Target), Spread)) continue;
        UGameplayStatics::ApplyDamage(Target, Tuning.Damage, DamageInstigator.Get(), this, UBurnStatusMagicDamage::StaticClass());
    }
}

void ALanternBurnZone::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(DamageTimer);
    if (BurnAudio) { BurnAudio->Stop(); BurnAudio = nullptr; }
    Super::EndPlay(Reason);
}

// ============================================================================
// ALanternMinerProjectile
// ============================================================================
ALanternMinerProjectile::ALanternMinerProjectile()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(40.f);
    SetCanBeDamaged(false);

    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("LanternRoot"));
    LanternMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LanternMesh"));
    LanternMesh->SetupAttachment(RootComponent);
    LanternMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    LanternMesh->SetGenerateOverlapEvents(false);
    LanternMesh->SetCanEverAffectNavigation(false);
    LanternMesh->SetCastShadow(false);

    FlightLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("LanternFlightLight"));
    FlightLight->SetupAttachment(LanternMesh);
    ConfigureCaveSafeFireLight(FlightLight, 2.45f, 520.f, 3600.f);

    static ConstructorHelpers::FObjectFinder<UStaticMesh> MeshAsset(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerLantern_Projectile.SM_MinerLantern_Projectile"));
    static ConstructorHelpers::FObjectFinder<USoundBase> BreakSfx(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Slam.S_LanternMiner_Slam"));
    if (MeshAsset.Succeeded()) LanternMesh->SetStaticMesh(MeshAsset.Object);
    if (BreakSfx.Succeeded()) ShatterSound = BreakSfx.Object;
}

void ALanternMinerProjectile::Launch(APawn* Source, const FVector& Destination, float InBurnDamage, float InBurnRadius, float InBurnDuration)
{
    Shooter = Source;
    Origin = GetActorLocation();
    Goal = Destination;
    BurnDamage = InBurnDamage;
    BurnRadius = InBurnRadius;
    BurnDuration = InBurnDuration;
    InitialRotation = GetActorQuat();
    bLaunched = true;

    if (Source && Source->ActorHasTag(TEXT("DevelopmentSpawned"))) Tags.AddUnique(TEXT("DevelopmentSpawned"));
    if (GetNetMode() == NM_DedicatedServer && FlightLight) FlightLight->SetVisibility(false);

    FHitResult Ground;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternGoalSnap), false, this);
    if (Source) Query.AddIgnoredActor(Source);
    for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
        if (const auto* PC = It->Get()) if (const APawn* P = PC->GetPawn()) Query.AddIgnoredActor(P);
    if (RangedAttackQuery::LineTraceSingle(GetWorld(), Source, Ground, Goal + FVector(0, 0, 120), Goal - FVector(0, 0, 500), ECC_Visibility, Query))
        Goal = Ground.ImpactPoint;

    const float Dist2D = FVector::Dist2D(Origin, Goal);
    FlightSeconds = FMath::Clamp(Dist2D / 880.f, 0.42f, 1.65f);
    ArcHeight = FMath::Clamp(Dist2D * 0.22f, 65.f, 280.f);

    const FVector Dir = (Goal - Origin).GetSafeNormal2D();
    SpinAxis = Dir.IsNearlyZero() ? FVector::RightVector : FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();
    SetLifeSpan(FlightSeconds + 2.5f);
}

void ALanternMinerProjectile::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!HasAuthority() || !bLaunched) return;

    const FVector Start = GetActorLocation();
    Age += DeltaSeconds;
    const float Phase = FMath::Clamp(Age / FMath::Max(0.1f, FlightSeconds), 0.f, 1.f);
    FVector End = FMath::Lerp(Origin, Goal, Phase) + FVector(0.f, 0.f, 4.f * ArcHeight * Phase * (1.f - Phase));
    if (Age > FlightSeconds)
    {
        const float FallT = Age - FlightSeconds;
        const FVector EndVel = (Goal - Origin - FVector(0.f, 0.f, 4.f * ArcHeight)) / FMath::Max(0.1f, FlightSeconds);
        End += EndVel * FallT + FVector(0.f, 0.f, 0.5f * GetWorld()->GetGravityZ() * FMath::Square(FallT));
    }

    FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternFlightSweep), false, this);
    if (Shooter.IsValid()) Query.AddIgnoredActor(Shooter.Get());
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_Pawn);

    TArray<FHitResult> Contacts;
    RangedAttackQuery::SweepObjects(GetWorld(), Shooter.Get(), Contacts, Start, End, FQuat::Identity, Objects, FCollisionShape::MakeSphere(10.f), Query);
    const FHitResult* First = nullptr;
    for (const auto& Hit : Contacts)
    {
        const auto* Part = Hit.GetComponent();
        const auto* Pawn = Cast<APawn>(Hit.GetActor());
        const bool bHostilePawn = Pawn && MonsterTargeting::IsOpponentPawn(Pawn) && Part == Pawn->GetRootComponent();
        if (Part && (bHostilePawn || Part->GetCollisionResponseToChannel(ECC_Visibility) == ECR_Block) &&
            (!First || Hit.Time < First->Time))
        {
            First = &Hit;
        }
    }

    if (First)
    {
        if (auto* Wall = Cast<AFPSIceWall>(First->GetActor()))
            UGameplayStatics::ApplyDamage(Wall, BurnDamage * 1.5f, Shooter.IsValid() ? Shooter->GetController() : nullptr, this, UFireMagicDamage::StaticClass());
        FVector LandPt = First->ImpactPoint;
        FVector LandN = First->ImpactNormal.GetSafeNormal();
        if (Cast<APawn>(First->GetActor()) || LandN.Z < 0.65f)
        {
            FHitResult Down;
            auto DownQ = Query;
            if (First->GetActor()) DownQ.AddIgnoredActor(First->GetActor());
            if (RangedAttackQuery::LineTraceSingle(GetWorld(), Shooter.Get(), Down, LandPt + FVector(0, 0, 20), LandPt - FVector(0, 0, 350), ECC_Visibility, DownQ))
            {
                LandPt = Down.ImpactPoint;
                LandN = Down.ImpactNormal.GetSafeNormal();
            }
        }
        ExplodeAt(LandPt, LandN);
        Destroy();
        return;
    }

    SetActorLocation(End);
    SetActorRotation(FQuat(SpinAxis, FMath::DegreesToRadians(Age * 420.f)) * InitialRotation);
}

void ALanternMinerProjectile::ExplodeAt(const FVector& GroundPoint, const FVector& GroundNormal)
{
    MulticastShatter(GroundPoint);
    // Directly reuse Village Defense Hot Oil ground spill (M_OilFilm + M_OilBubble splash + FVillageOilSpread + NS_OilSeaOfFire flames + ignite/fire audio)!
    const FTransform SpawnT(FRotator::ZeroRotator, GroundPoint);
    if (auto* OilField = GetWorld()->SpawnActorDeferred<AVillageOilField>(AVillageOilField::StaticClass(),
        SpawnT, Shooter.IsValid() ? Shooter->GetOwner() : GetOwner(), Shooter.Get(), ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
    {
        OilField->ConfigureMonsterLanternSplash(Origin, BurnRadius, BurnDuration, BurnDamage, 0.5f, Shooter.Get());
        if (Shooter.IsValid() && Shooter->ActorHasTag(TEXT("DevelopmentSpawned")))
            OilField->Tags.AddUnique(TEXT("DevelopmentSpawned"));
        UGameplayStatics::FinishSpawningActor(OilField, SpawnT);
    }
}

void ALanternMinerProjectile::MulticastShatter_Implementation(FVector_NetQuantize Point)
{
    if (GetNetMode() == NM_DedicatedServer || !ShatterSound) return;
    auto* Atten = NewObject<USoundAttenuation>(this);
    Atten->Attenuation.bAttenuate = true;
    Atten->Attenuation.bSpatialize = true;
    Atten->Attenuation.FalloffDistance = 1600.f;
    UGameplayStatics::PlaySoundAtLocation(this, ShatterSound, Point, 0.9f, 1.15f, 0.f, Atten);
}
