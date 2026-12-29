#include "AvengerShieldProjectile.h"
#include "../../Monsters/ShadowPlate.h"
#include "OffhandShieldAssets.h"
#include "ModularShieldVisual.h"
#include "OffhandShieldComponent.h"
#include "ShieldAudioSubsystem.h"
#include "ShieldImpactFXSubsystem.h"
#include "../MeleeGuardComponent.h"
#include "ShieldThrowTargeting.h"
#include "../../FPSGAMECharacter.h"
#include "../../Combat/CombatStatusFormula.h"
#include "../../Dungeons/WardBreakableGlass.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Movement/HorseRiderComponent.h"
#include "../../Movement/StableRidingHorse.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Multiplayer/ColdSteelAuthorityContext.h"
#include "../../Skills/ColdSteelSkillRules.h"
#include "../../Skills/ColdSteelSkillTree.h"
#include "../../Skills/MagicOcclusion.h"
#include "../../Skills/MeleeToughnessTuning.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
constexpr float ShieldSurfaceOffsetCM = 16.f;

float ResolveSurfaceReboundMinDistCM()
{
    if (const auto* Spec = ColdSteelSkillTree::Get().Specs.Find(ShieldThrow::SkillId))
    {
        if (const auto* Node = Spec->Find(TEXT("boomerangDuelistCore")))
        {
            return FMath::Clamp(Node->Param(TEXT("surfaceReboundMinDistanceMeters"), 2.2f) * 100.f, 150.f, 380.f);
        }
    }
    return 220.f;
}

/** Minimal-swing rotation aligning shield local +X (front iron boss) to DesiredBossAxis. */
FQuat AlignShieldBossToAxis(const FQuat& CurrentQuat, const FVector& DesiredBossAxis)
{
    const FVector Target = DesiredBossAxis.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
    const FVector CurBoss = CurrentQuat.RotateVector(FVector::ForwardVector).GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
    return (FQuat::FindBetweenNormals(CurBoss, Target) * CurrentQuat).GetNormalized();
}
}

AAvengerShieldProjectile::AAvengerShieldProjectile()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PrePhysics;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(100.f);
    SetMinNetUpdateFrequency(45.f);
    SetActorEnableCollision(false);
    SetCanBeDamaged(false);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    DiscMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DiscMesh"));
    DiscMesh->SetupAttachment(Root);
    DiscMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    DiscMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
    DiscMesh->SetGenerateOverlapEvents(false);
    DiscMesh->SetCanEverAffectNavigation(false);
    DiscMesh->SetCastShadow(true);
    DiscMesh->bReceivesDecals = false;
    DiscMesh->bVisibleInRayTracing = false;
    DiscMesh->bAffectDistanceFieldLighting = false;
    DiscMesh->bAffectDynamicIndirectLighting = false;
    DiscMesh->LDMaxDrawDistance = 5000.f;
    DiscMesh->SetRelativeScale3D(FVector::OneVector);
}

void AAvengerShieldProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAvengerShieldProjectile, OwnerPawn);
    DOREPLIFETIME(AAvengerShieldProjectile, ReplicatedState);
    DOREPLIFETIME_CONDITION(AAvengerShieldProjectile, ReplicatedShieldDefinition, COND_InitialOnly);
    DOREPLIFETIME_CONDITION(AAvengerShieldProjectile, ReplicatedShieldPartsJson, COND_InitialOnly);
    DOREPLIFETIME_CONDITION(AAvengerShieldProjectile, ReplicatedMeshOverride, COND_InitialOnly);
}

void AAvengerShieldProjectile::OnRep_VisualShield()
{
    bModularVisualApplied = false;
    ConfigureVisualMesh(ReplicatedMeshOverride);
}

void AAvengerShieldProjectile::ConfigureVisualMesh(const FString& MeshPathOverride)
{
    if (!DiscMesh || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;

    if (!ReplicatedShieldDefinition.IsEmpty())
    {
        FColdSteelItem ReplicatedItem;
        ReplicatedItem.Definition = ReplicatedShieldDefinition;
        ReplicatedItem.Data = ReplicatedShieldPartsJson;
        if (!ColdSteelModularShield::Supports(ReplicatedItem))
        {
            bModularVisualApplied = true;
        }
        else if (ColdSteelModularShield::Apply(DiscMesh, ReplicatedItem, nullptr, /*bThrownVariant=*/true))
        {
            bModularVisualApplied = true;
            return;
        }
    }

    UColdSteelStatusModel* VisualProfile = Profile.Get();
    if (!VisualProfile)
    {
        if (AFPSGAMECharacter* Pawn = OwnerPawn.Get())
        {
            VisualProfile = Pawn->GetNetShadowProfile();
            if (!VisualProfile && Pawn->IsLocallyControlled() && Pawn->GetGameInstance())
                VisualProfile = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        }
    }
    if (const FColdSteelItem* ShieldItem = VisualProfile ? VisualProfile->ActiveShield() : nullptr)
    {
        if (!ColdSteelModularShield::Supports(*ShieldItem))
        {
            bModularVisualApplied = true;
        }
        else if (ColdSteelModularShield::Apply(DiscMesh, *ShieldItem, nullptr, /*bThrownVariant=*/true))
        {
            bModularVisualApplied = true;
            return;
        }
    }
    else if (!HasAuthority() && OwnerPawn.IsValid())
    {
        // Initial replicated bunch arrived without a modular shield definition; stop retrying every tick.
        bModularVisualApplied = true;
    }

    if (DiscMesh->GetStaticMesh()) return;
    const FString& UseOverride = !MeshPathOverride.IsEmpty() ? MeshPathOverride : ReplicatedMeshOverride;
    UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, OffhandShieldAssets::BucklerThrownMesh);
    if (!Mesh && !UseOverride.IsEmpty())
        Mesh = LoadObject<UStaticMesh>(nullptr, *UseOverride);
    if (!Mesh)
        Mesh = LoadObject<UStaticMesh>(nullptr, OffhandShieldAssets::BucklerMesh);
    if (Mesh)
        DiscMesh->SetStaticMesh(Mesh);
}

void AAvengerShieldProjectile::InitializeThrow(AFPSGAMECharacter* InOwner, UColdSteelStatusModel* InProfile,
    const FShieldThrowCast& InCast, const FTransform& InSpawnWorldTransform,
    const FVector& InLaunchDirection, const FString& InShieldMeshOverride)
{
    OwnerPawn = InOwner;
    Profile = InProfile;
    CastSnapshot = InCast;
    FlightState = EAvengerShieldFlightState::Outbound;
    ReplicatedState = static_cast<uint8>(FlightState);
    TravelDir = InLaunchDirection.GetSafeNormal(SMALL_NUMBER, InOwner ? InOwner->GetActorForwardVector() : FVector::ForwardVector);
    LastStepSpeed = FMath::Max(800.f, CastSnapshot.FlightSpeedCMPerSec);

    SetOwner(InOwner);
    SetInstigator(InOwner);
    ReplicatedMeshOverride = InShieldMeshOverride;
    ReplicatedShieldDefinition.Reset();
    ReplicatedShieldPartsJson.Reset();
    if (const FColdSteelItem* ShieldItem = InProfile ? InProfile->ActiveShield() : nullptr)
    {
        ReplicatedShieldDefinition = ShieldItem->Definition;
        TSharedPtr<FJsonObject> SrcObj;
        if (!ShieldItem->Data.IsEmpty()
            && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(ShieldItem->Data), SrcObj) && SrcObj)
        {
            auto Compact = MakeShared<FJsonObject>();
            const TSharedPtr<FJsonObject>* PartsObj = nullptr;
            if (SrcObj->TryGetObjectField(TEXT("gunsmith_parts"), PartsObj) && PartsObj && *PartsObj)
                Compact->SetObjectField(TEXT("gunsmith_parts"), *PartsObj);
            FString CatalogStr;
            if (SrcObj->TryGetStringField(TEXT("modular_shield_catalog"), CatalogStr) && !CatalogStr.IsEmpty())
                Compact->SetStringField(TEXT("modular_shield_catalog"), CatalogStr);
            FJsonSerializer::Serialize(Compact,
                TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&ReplicatedShieldPartsJson));
        }
    }
    ConfigureVisualMesh(InShieldMeshOverride);

    LaunchWorldQuat = InSpawnWorldTransform.GetRotation().GetNormalized();
    BaseDiscQuat = LaunchWorldQuat;
    SpinAngleDeg = 0.f;
    FlightElapsed = 0.f;
    RicochetLegElapsed = 0.f;
    ReturnElapsed = 0.f;
    OutboundTraveledCM = 0.f;
    TargetsHit = 0;
    TrainingHits = 0;
    Kills = 0;
    RefluxKillWeight = 0.f;
    EscalateStacks = 0;
    bUsedWallBank = false;
    bOpenedWithWallBank = false;
    bVortexDetonated = false;
    bHasLastSurfaceBounce = false;
    bCatchSignaled = false;
    bReturnCompleted = false;
    SurfaceBounceIndex = 0;
    HitActors.Reset();
    ReturnHitActors.Reset();
    TargetHitCounts.Reset();
    CurrentTarget.Reset();
    LostTarget.Reset();
    LastHitTarget.Reset();
    PingPongTarget.Reset();
    PingPongApex = FVector::ZeroVector;
    SurfaceBounceNormal = FVector::UpVector;
    LastSurfaceBouncePoint = FVector::ZeroVector;
    LastEnemyHitPoint = InSpawnWorldTransform.GetLocation();

    SetActorLocationAndRotation(InSpawnWorldTransform.GetLocation(), LaunchWorldQuat, false, nullptr, ETeleportType::TeleportPhysics);

    // Activate in-flight specialization buffs immediately on authoritative launch!
    if (HasAuthority() && IsValid(InOwner))
    {
        if (CastSnapshot.InFlightDamageReduction > 0.f)
        {
            UCombatStatusFormula::GetOrAdd(InOwner)->AddShieldThrowFlightWard(
                CastSnapshot.InFlightDamageReduction, ShieldThrow::MaxFlightSeconds + 1.f);
        }
        if (CastSnapshot.SynergyActionSpeedBonus > 0.f || CastSnapshot.SynergyRightHandDamageBonus > 0.f)
        {
            UCombatStatusFormula::GetOrAdd(InOwner)->AddShieldThrowSynergy(
                ShieldThrow::MaxFlightSeconds + 1.f,
                CastSnapshot.SynergyActionSpeedBonus,
                CastSnapshot.SynergyRightHandDamageBonus);
        }
    }
}

void AAvengerShieldProjectile::CancelSilently()
{
    if (bReturnCompleted) return;
    bReturnCompleted = true;
    if (HasAuthority())
    {
        if (AFPSGAMECharacter* Pawn = OwnerPawn.Get())
        {
            if (auto* Status = Pawn->FindComponentByClass<UCombatStatusFormula>())
            {
                Status->ClearShieldThrowFlightWard();
                if (CastSnapshot.SynergyActionSpeedBonus > 0.f || CastSnapshot.SynergyRightHandDamageBonus > 0.f)
                    Status->AddShieldThrowSynergy(0.f, 0.f, 0.f);
            }
            if (Profile.IsValid() && Profile->RuntimePawn() == Pawn && (TrainingHits > 0 || Kills > 0))
            {
                Profile->TrainShieldThrow(TrainingHits, Kills);
            }
            if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
            {
                PS->NotifyServerShieldThrowEnded(this, true);
            }
        }
    }
    if (!IsActorBeingDestroyed())
    {
        Destroy();
    }
}

void AAvengerShieldProjectile::FellOutOfWorld(const UDamageType& dmgType)
{
    (void)dmgType;
    // Never let KillZ swallow a thrown shield: immediately boomerang back up to the player's hand!
    if (HasAuthority() && !bReturnCompleted)
    {
        if (FlightState != EAvengerShieldFlightState::Returning)
        {
            EnterReturning();
        }
        return;
    }
    Super::FellOutOfWorld(dmgType);
}

void AAvengerShieldProjectile::Destroyed()
{
    if (DiscMesh) ColdSteelModularShield::Clear(DiscMesh);
    // External destruction is a cancellation, not a successful catch.
    if (HasAuthority() && !bReturnCompleted) CancelSilently();
    Super::Destroyed();
}

void AAvengerShieldProjectile::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.25f);
    if (Dt <= KINDA_SMALL_NUMBER) return;

    if (DiscMesh && (!DiscMesh->GetStaticMesh() || !bModularVisualApplied) && GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
    {
        ConfigureVisualMesh(FString());
    }

    if (HasAuthority())
    {
        // Keep the 50 ms sweep budget without making a low-tick server lose time
        // against the PlayerState timeout. Never tick a completed flight again.
        for (float Left = Dt; Left > KINDA_SMALL_NUMBER && !bReturnCompleted && !IsActorBeingDestroyed();)
        {
            const float Step = FMath::Min(Left, 0.05f);
            Left -= Step;
            FlightElapsed += Step;
            TickAuthorityFlight(Step);
        }
    }
    if (!IsActorBeingDestroyed())
    {
        TickVisualSpin(Dt);
    }
}

void AAvengerShieldProjectile::TickVisualSpin(float DeltaTime)
{
    const float PitchRad = FMath::DegreesToRadians(ShieldThrow::ProjectileCruisePitchDeg);
    const FVector CruiseBoss = (FVector::UpVector * FMath::Cos(PitchRad) - TravelDir * FMath::Sin(PitchRad)).GetSafeNormal();

    // Update authoritative base flight attitude on BOTH Listen Server and Dedicated Server
    // so replicated movement carries the horizontal disc tilt to all clients.
    if (HasAuthority())
    {
        const FQuat CruiseQuat = AlignShieldBossToAxis(BaseDiscQuat, CruiseBoss);
        const float LevelRate = 1.f - FMath::Exp(-18.f * DeltaTime);
        BaseDiscQuat = FQuat::Slerp(BaseDiscQuat, CruiseQuat, LevelRate).GetNormalized();

        if (FlightState == EAvengerShieldFlightState::Returning)
        {
            const FTransform CatchTf = ResolveOwnerCatchTransform();
            const float DistToCatch = FVector::Dist(GetActorLocation(), CatchTf.GetLocation());
            if (DistToCatch < 140.f)
            {
                const float Alpha = FMath::SmoothStep(140.f, 15.f, DistToCatch);
                BaseDiscQuat = FQuat::Slerp(BaseDiscQuat, CatchTf.GetRotation().GetNormalized(), FMath::Clamp(Alpha * 0.65f + 0.15f, 0.f, 1.f)).GetNormalized();
            }
        }
        SetActorRotation(BaseDiscQuat, ETeleportType::TeleportPhysics);
    }

    if (!DiscMesh || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;

    const EAvengerShieldFlightState VisualState = HasAuthority()
        ? FlightState : static_cast<EAvengerShieldFlightState>(ReplicatedState);
    if (VisualState == EAvengerShieldFlightState::Returning)
    {
        const float DistToCatch = FVector::Dist(GetActorLocation(), ResolveOwnerCatchTransform().GetLocation());
        if (DistToCatch < 95.f)
        {
            const float WrapDeg = FMath::UnwindDegrees(SpinAngleDeg);
            SpinAngleDeg = FMath::FInterpTo(WrapDeg, 0.f, DeltaTime, 24.f);
        }
        else
        {
            SpinAngleDeg = FMath::Fmod(SpinAngleDeg + ShieldThrow::ProjectileSpinDegPerSec * DeltaTime, 360.f);
        }
    }
    else
    {
        SpinAngleDeg = FMath::Fmod(SpinAngleDeg + ShieldThrow::ProjectileSpinDegPerSec * DeltaTime, 360.f);
    }
    DiscMesh->SetRelativeRotation(FQuat(FVector::ForwardVector, FMath::DegreesToRadians(SpinAngleDeg)));
}

FTransform AAvengerShieldProjectile::ResolveOwnerCatchTransform() const
{
    if (AFPSGAMECharacter* Pawn = OwnerPawn.Get())
    {
        if (const auto* Shield = UOffhandShieldComponent::Find(Pawn))
        {
            FTransform CatchTf;
            if (Shield->GetShieldThrowCatchWorldTransform(CatchTf))
                return CatchTf;
        }
        const FVector Eye = Pawn->FirstPersonCamera
            ? Pawn->FirstPersonCamera->GetComponentLocation()
            : (Pawn->GetActorLocation() + FVector(0.f, 0.f, 54.f));
        const FQuat ViewQ = Pawn->FirstPersonCamera
            ? Pawn->FirstPersonCamera->GetComponentQuat()
            : Pawn->GetActorQuat();
        const FVector FallbackLoc = Eye + ViewQ.RotateVector(FVector(50.f, -4.f, -20.f));
        return FTransform(ViewQ, FallbackLoc, FVector::OneVector);
    }
    return GetActorTransform();
}

AActor* AAvengerShieldProjectile::FindNextRicochetTarget(const FVector& SearchOrigin, float SearchRadiusCM,
    const AActor* ExcludeTarget, const AActor* DeferTarget) const
{
    return ShieldThrowTargeting::NextEnemy(GetWorld(), OwnerPawn.Get(), SearchOrigin, SearchRadiusCM,
        HitActors, CastSnapshot.bBoomerangDuelistCore, ExcludeTarget, DeferTarget, LostTarget.Get());
}

void AAvengerShieldProjectile::BeginRicochet(AActor* Target, const FVector& Origin)
{
    CurrentTarget = Target;
    PingPongTarget.Reset();
    RicochetOrigin = Origin;
    RicochetLegElapsed = 0.f;
    FlightState = EAvengerShieldFlightState::Ricochet;
    ReplicatedState = static_cast<uint8>(FlightState);
    TravelDir = (ShieldThrowTargeting::Chest(Target) - Origin).GetSafeNormal(SMALL_NUMBER, TravelDir);
}

bool AAvengerShieldProjectile::FindNearbyHardSurfaceBounce(const FVector& ImpactOrigin, const AActor* LastTarget,
    FVector& OutBouncePoint, FVector& OutBounceNormal) const
{
    UWorld* World = GetWorld();
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    if (!World || !IsValid(Pawn) || !IsValid(LastTarget)) return false;

    const FVector TargetChest = ShieldThrowTargeting::Chest(LastTarget);
    const float TargetRad = ShieldThrowTargeting::Radius(LastTarget);
    float TargetHalfHeight = 88.f;
    if (const auto* Cap = LastTarget->FindComponentByClass<UCapsuleComponent>())
    {
        TargetHalfHeight = FMath::Clamp(Cap->GetScaledCapsuleHalfHeight(), 40.f, 260.f);
    }

    // The radius belongs to the survivor, even if the other target died in flight.
    const FVector ProbeOrigin = TargetChest;
    if (FVector::DistSquared(ImpactOrigin, TargetChest) > FMath::Square(CastSnapshot.RicochetRadiusCM + TargetRad))
        return false;

    const float BaseMinDistCM = ResolveSurfaceReboundMinDistCM();
    const float MinDistCM = FMath::Max(BaseMinDistCM, TargetRad + 170.f);
    const float MinGroundHorizCM = FMath::Max3(200.f, MinDistCM * 0.90f, TargetRad + 165.f);
    const float SearchRadiusCM = FMath::Clamp(
        FMath::Max3(CastSnapshot.LonePingPongDistanceCM, TargetHalfHeight * 1.45f + 220.f, MinDistCM + 160.f),
        MinDistCM + 120.f, 650.f);

    const AActor* RiderMount = UHorseRiderComponent::MountOf(Pawn);
    FCollisionQueryParams SurfaceQuery(SCENE_QUERY_STAT(ShieldThrowSurfaceRebound), true, this);
    SurfaceQuery.AddIgnoredActor(Pawn);
    SurfaceQuery.AddIgnoredActor(LastTarget);
    ShieldThrowTargeting::IgnoreFallen(SurfaceQuery, HitActors, LostTarget.Get());
    if (RiderMount) SurfaceQuery.AddIgnoredActor(RiderMount);

    FCollisionObjectQueryParams SurfaceObj;
    SurfaceObj.AddObjectTypesToQuery(ECC_WorldStatic);
    SurfaceObj.AddObjectTypesToQuery(ECC_WorldDynamic);

    const FVector ToOwner2D = (Pawn->GetActorLocation() - TargetChest).GetSafeNormal2D(SMALL_NUMBER, -TravelDir.GetSafeNormal2D());
    const float BaseYawRad = FMath::Atan2(ToOwner2D.Y, ToOwner2D.X)
        + FMath::DegreesToRadians(35.f + float(SurfaceBounceIndex) * 135.f);

    TArray<FVector, TInlineAllocator<24>> RayDirs;
    auto AddDir = [&RayDirs](float YawRad, float PitchDeg)
    {
        const float PitchRad = FMath::DegreesToRadians(PitchDeg);
        const float CosP = FMath::Cos(PitchRad);
        RayDirs.Add(FVector(FMath::Cos(YawRad) * CosP, FMath::Sin(YawRad) * CosP, FMath::Sin(PitchRad)).GetSafeNormal());
    };

    // Keep the 24-ray budget. Fixed pitches can miss an entire flat floor for short or tall
    // enemies. Aim six rays at a ring outside the feet, accounting for the swept sphere.
    constexpr float ProbeRadiusCM = 8.f;
    const float FloorDrop = TargetHalfHeight * 1.22f - ProbeRadiusCM;
    const float FloorRun = FMath::Max(MinGroundHorizCM + 65.f, 285.f);
    const float FloorPitch = -FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(FloorDrop, FloorRun)), 5.f, 38.f);
    for (int32 i = 0; i < 6; ++i)
    {
        AddDir(BaseYawRad + FMath::DegreesToRadians(float(i) * 60.f), 5.f);
    }
    for (int32 i = 0; i < 6; ++i)
    {
        AddDir(BaseYawRad + FMath::DegreesToRadians(float(i) * 60.f + 20.f), -20.f);
    }
    for (int32 i = 0; i < 6; ++i)
    {
        AddDir(BaseYawRad + FMath::DegreesToRadians(float(i) * 60.f + 40.f), FloorPitch);
    }
    for (int32 i = 0; i < 4; ++i)
    {
        AddDir(BaseYawRad + FMath::DegreesToRadians(float(i) * 90.f + 15.f), -30.f);
    }
    for (int32 i = 0; i < 2; ++i)
    {
        AddDir(BaseYawRad + FMath::DegreesToRadians(float(i) * 180.f + 45.f), 34.f);
    }

    const float IdealDistCM = FMath::Clamp(MinDistCM + 90.f, 280.f, 380.f);
    bool bFound = false;
    float BestScore = -FLT_MAX;
    FVector BestPoint = FVector::ZeroVector;
    FVector BestNormal = FVector::UpVector;

    TArray<FHitResult> Hits;
    Hits.Reserve(8);
    for (const FVector& Dir : RayDirs)
    {
        Hits.Reset();
        World->SweepMultiByObjectType(Hits, ProbeOrigin, ProbeOrigin + Dir * SearchRadiusCM, FQuat::Identity,
            SurfaceObj, FCollisionShape::MakeSphere(ProbeRadiusCM), SurfaceQuery);

        for (const FHitResult& WH : Hits)
        {
            AActor* HitAct = WH.GetActor();
            if (!HitAct || HitAct == Pawn || HitAct == RiderMount || HitAct == LastTarget) continue;
            if (UWardBreakableGlass::IntactPane(HitAct)) continue;
            if (!ShieldThrowTargeting::CanBankOn(WH)) continue;
            if (WH.bStartPenetrating || WH.ImpactPoint.IsNearlyZero()) continue;

            const FVector HitPt(WH.ImpactPoint);
            const float DistFromChest = FVector::Dist(TargetChest, HitPt);
            if (DistFromChest < MinDistCM || DistFromChest > SearchRadiusCM) break;
            if (FVector::DistSquared(ImpactOrigin, HitPt) < FMath::Square(BaseMinDistCM)) break;

            const FVector Normal = WH.ImpactNormal.GetSafeNormal(SMALL_NUMBER, -Dir);
            // Ground / floor anti-pogo gate: never bounce directly under the target's feet.
            if (Normal.Z > 0.55f && FVector::Dist2D(TargetChest, HitPt) < MinGroundHorizCM)
            {
                break;
            }

            const FVector BouncePt = HitPt + Normal * ShieldSurfaceOffsetCM;
            if (bHasLastSurfaceBounce && FVector::DistSquared(HitPt, LastSurfaceBouncePoint) < FMath::Square(220.f))
                break;

            float Score = 300.f - FMath::Abs(DistFromChest - IdealDistCM) * 0.70f;
            if (FMath::Abs(Normal.Z) < 0.65f)
            {
                Score += 110.f; // Prefer dramatic nearby walls & pillars when available; ground still wins in open areas.
            }
            const float OwnerDot = FVector::DotProduct((BouncePt - TargetChest).GetSafeNormal2D(), ToOwner2D);
            Score += OwnerDot * 55.f;

            if (Score > BestScore)
            {
                // Check both actual legs. The shield may be away from the survivor when a
                // locked target dies, and the chest probe alone cannot see that intervening wall.
                FHitResult Block;
                if (MagicOcclusion::TraceBlocker(World, ImpactOrigin, BouncePt, SurfaceQuery, Block, Pawn)
                    || !MagicOcclusion::HasExposure(World, LastTarget, BouncePt, SurfaceQuery, Pawn))
                    break;
                BestScore = Score;
                BestPoint = BouncePt;
                BestNormal = Normal;
                bFound = true;
            }
            break; // Only inspect the first valid blocking hard surface along this ray.
        }
    }

    if (!bFound) return false;
    OutBouncePoint = BestPoint;
    OutBounceNormal = BestNormal;
    return true;
}

void AAvengerShieldProjectile::RecordContact(bool bTrainingTarget, bool bRepeat, bool bDirectKill)
{
    ++TargetsHit;
    if (!bTrainingTarget) return;
    ++TrainingHits;
    if (bDirectKill)
    {
        ++Kills;
        RefluxKillWeight += bRepeat ? 0.5f : 1.f;
    }
}

bool AAvengerShieldProjectile::ApplyAuthoritativeEnemyHit(AActor* Target, const FVector& HitPoint, const FVector& HitDir,
    float DamageScale, float ToughnessOverride, float StunOverride, bool bAllowRepeatTarget, bool bIsReturnSweep)
{
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    UWorld* World = GetWorld();
    if (!World || !IsValid(Pawn) || !ShieldThrowTargeting::IsEnemy(Target, Pawn))
        return false;

    const bool bWasAlreadyHit = HitActors.Contains(Target);
    if (!bAllowRepeatTarget && bWasAlreadyHit)
        return false;

    auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
    if (!Combat || Combat->IsDead()) return false;
    const int32 PriorHitsOnTarget = bIsReturnSweep ? 0 : TargetHitCounts.FindRef(Target);

    const FVector SafeDir = HitDir.GetSafeNormal(SMALL_NUMBER, TravelDir);
    const FVector PushDir2D = SafeDir.GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());

    FHitResult Hit(Target, Target->FindComponentByClass<UPrimitiveComponent>(), HitPoint, -SafeDir);
    Hit.bBlockingHit = true;
    Hit.Location = HitPoint;
    Hit.ImpactPoint = HitPoint;
    Hit.ImpactNormal = -SafeDir;

    // 核心 B 多重弹射: progressive per-target repeat scaling (1st repeat 55%/120, 2nd repeat 40%/90, 3rd+ 30%/70);
    // explicit overrides (e.g. zero-collision return sweep: 50% / 120 / 0.5s) are preserved untouched.
    const bool bApplyRepeatScaling = bWasAlreadyHit && CastSnapshot.bBoomerangDuelistCore
        && !bIsReturnSweep && ToughnessOverride < 0.f && StunOverride < 0.f;
    float RepeatDamageRatio = CastSnapshot.LonePingPongDamageRatio;
    float RepeatToughness = CastSnapshot.LonePingPongToughness;
    if (bApplyRepeatScaling)
    {
        if (PriorHitsOnTarget >= 3)
        {
            RepeatDamageRatio = CastSnapshot.RepeatHitDamageRatioFloor > 0.f ? CastSnapshot.RepeatHitDamageRatioFloor : 0.30f;
            RepeatToughness = CastSnapshot.RepeatHitToughnessFloor > 0.f ? CastSnapshot.RepeatHitToughnessFloor : 70.f;
        }
        else if (PriorHitsOnTarget == 2)
        {
            RepeatDamageRatio = CastSnapshot.RepeatHitDamageRatio2 > 0.f ? CastSnapshot.RepeatHitDamageRatio2 : 0.40f;
            RepeatToughness = CastSnapshot.RepeatHitToughness2 > 0.f ? CastSnapshot.RepeatHitToughness2 : 90.f;
        }
    }
    const float EffectiveScale = bApplyRepeatScaling
        ? FMath::Max(0.1f, RepeatDamageRatio)
        : FMath::Max(0.1f, DamageScale);

    // 递进震裂 (escalatingImpact):
    //   - Fresh target from 2nd bounce onward grants +1 stack (wall-bank opener already seeds 1 stack).
    //   - Repeat hits on the same target grant +1 stack only on every 2nd repeat hit (PriorHitsOnTarget = 2, 4, ...).
    //   - Return sweep neither increments nor benefits from escalating stacks.
    //   - Strictly capped at CastSnapshot.BounceMaxStacks (default 4 stacks -> +20%/+40%/+60%).
    const int32 MaxEscalate = FMath::Max(1, CastSnapshot.BounceMaxStacks);
    if (!bIsReturnSweep)
    {
        if (PriorHitsOnTarget == 0)
        {
            if (TargetsHit > 0)
                EscalateStacks = FMath::Min(MaxEscalate, EscalateStacks + 1);
        }
        else if ((PriorHitsOnTarget % 2) == 0)
        {
            EscalateStacks = FMath::Min(MaxEscalate, EscalateStacks + 1);
        }
        TargetHitCounts.Add(Target, PriorHitsOnTarget + 1);
        LostTarget.Reset();
        LastHitTarget = Target;
        LastEnemyHitPoint = HitPoint;
    }
    const float EscalateBonus = bIsReturnSweep ? 0.f : (CastSnapshot.BounceDamageBonusPerHit * float(FMath::Clamp(EscalateStacks, 0, MaxEscalate)));
    float EffectiveDamage = CastSnapshot.Damage * EffectiveScale * (1.f + EscalateBonus);

    // 核心 A (judgmentVortexCore): +40% execute damage against already toughness-broken targets.
    if (CastSnapshot.bJudgmentVortexCore && CastSnapshot.BrokenExecuteBonus > 0.f && Combat->IsToughnessBroken())
    {
        EffectiveDamage *= (1.f + CastSnapshot.BrokenExecuteBonus);
    }

    EffectiveDamage = FMath::RoundToFloat(EffectiveDamage);

    const float UseToughness = ToughnessOverride >= 0.f
        ? ToughnessOverride
        : (bApplyRepeatScaling ? RepeatToughness : CastSnapshot.ToughnessDamage);
    const float UseStun = StunOverride >= 0.f
        ? StunOverride
        : (bApplyRepeatScaling ? CastSnapshot.RepeatHitStunSeconds : CastSnapshot.StunSeconds);
    const FColdSteelItem* ShieldItem = Profile.IsValid() ? Profile->ActiveShield() : nullptr;
    const float ToughnessMul = FMath::Max(0.1f, UseToughness / FMath::Max(1.f, MeleeToughness::ShieldThrowBase));

    FColdSteelSkillShot Shot = ColdSteelSkills::Snapshot(Pawn, ShieldItem, false);
    Shot.MasteryId = NAME_None;
    Shot.bRifle = false;
    Shot.bPistol = false;
    Shot.bMelee = true;
    Shot.bMeleeStrike = true;
    Shot.WeakpointPercent = 0.f;
    Shot.AttackForm = EMonsterAttackForm::Blunt;
    Shot.AttackMeta = ShieldThrow::AttackMeta;
    Shot.ToughnessDamageMultiplier = ToughnessMul;

    // Training requires a living enemy. Take this snapshot before a lethal contact.
    const bool bTrainTarget = ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Target);
    HitActors.Add(Target);
    FWeaponDamageResult DamageResult;
    const float Applied = ColdSteelSkills::ApplyHit(Pawn, Hit, EffectiveDamage, PushDir2D, Shot, &DamageResult);
    const bool bKilled = DamageResult.bKilled || (IsValid(Combat) && Combat->IsDead());
    RecordContact(bTrainTarget, bWasAlreadyHit, DamageResult.bKilled);

    if (Applied > 0.f || bKilled)
    {
        Pawn->NotifyConfirmedWeaponHit(Target, Applied, &DamageResult, false);
        if (!bKilled && IsValid(Target) && IsValid(Combat))
        {
            if (CastSnapshot.ModBleedChance > 0.f && CastSnapshot.ModBleedStacks > 0
                && (CastSnapshot.ModBleedChance >= 1.f - KINDA_SMALL_NUMBER || FMath::FRand() < CastSnapshot.ModBleedChance))
            {
                if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
                    TargetStatus->AddBleedingHit(Pawn, CastSnapshot.ModBleedStacks, Hit, CastSnapshot.ModBleedDurationSeconds);
            }
            if (CastSnapshot.ArmorCorrosionStacks > 0 || CastSnapshot.CritVulnerabilityStacks > 0)
            {
                if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
                {
                    // Same-target repeat hits (and return sweep on already-hit targets) apply halved stacks (ceil).
                    if (CastSnapshot.ArmorCorrosionStacks > 0)
                    {
                        const int32 CorrosionAdd = bWasAlreadyHit
                            ? FMath::Max(1, (CastSnapshot.ArmorCorrosionStacks + 1) / 2)
                            : CastSnapshot.ArmorCorrosionStacks;
                        TargetStatus->AddArmorCorrosion(CorrosionAdd);
                    }
                    if (CastSnapshot.CritVulnerabilityStacks > 0)
                    {
                        const int32 CritVulnAdd = bWasAlreadyHit
                            ? FMath::Max(1, (CastSnapshot.CritVulnerabilityStacks + 1) / 2)
                            : CastSnapshot.CritVulnerabilityStacks;
                        TargetStatus->AddCriticalVulnerability(CritVulnAdd);
                    }
                }
            }
            if (UseStun > 0.f)
            {
                Combat->ReceiveDirectedStun(Pawn, UseStun, PushDir2D, CastSnapshot.KnockbackCM);
            }
            else if (CastSnapshot.KnockbackCM > 0.f)
            {
                Combat->ReceiveMeleeKnockback(Pawn, CastSnapshot.KnockbackCM);
            }
        }
    }

    const bool bPlayLocalFX = Pawn->IsLocallyControlled() && GetNetMode() != NM_DedicatedServer;
    if (bPlayLocalFX)
    {
        if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
        {
            ShieldAudio->PlayCue3D(Pawn, EShieldAudioCue::BashHit, HitPoint, 1.0f, 1.04f + 0.04f * FMath::Min(TargetsHit - 1, 4));
        }
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
        {
            ShieldFX->EmitShieldBashImpact(Hit, SafeDir, false, 1.05f, Pawn->FirstPersonCamera);
        }
        if (auto* ShieldComp = UOffhandShieldComponent::Find(Pawn))
        {
            ShieldComp->NotifyShieldThrowRemoteImpact(1.0f);
        }
    }
    else if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
    {
        PS->SendShieldThrowEvent(this, 1, HitPoint, TargetsHit, Kills);
    }
    UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 0, HitPoint, PushDir2D, 1.05f, bPlayLocalFX);
    return true;
}

void AAvengerShieldProjectile::TriggerJudgmentVortex(const FVector& ImpactOrigin)
{
    if (bVortexDetonated || !CastSnapshot.bJudgmentVortexCore || TargetsHit <= 0) return;
    bVortexDetonated = true;

    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    UWorld* World = GetWorld();
    if (!World || !IsValid(Pawn)) return;

    const bool bBankEmpowered = bOpenedWithWallBank;
    const float RadiusCM = bBankEmpowered ? CastSnapshot.BankVortexRadiusCM : CastSnapshot.VortexRadiusCM;
    const float DamageRatio = bBankEmpowered ? CastSnapshot.BankVortexDamageRatio : CastSnapshot.VortexDamageRatio;
    const float Toughness = bBankEmpowered ? CastSnapshot.BankVortexToughness : CastSnapshot.VortexToughness;
    if (RadiusCM <= 10.f || DamageRatio <= 0.f) return;

    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ShieldThrowVortex), false, this);
    Query.AddIgnoredActor(Pawn);
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_Pawn);
    ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
    ObjParams.AddObjectTypesToQuery(ECC_PhysicsBody);
    World->OverlapMultiByObjectType(Overlaps, ImpactOrigin, FQuat::Identity, ObjParams,
        FCollisionShape::MakeSphere(RadiusCM + 80.f), Query);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ShieldThrowVortexLOS), true, this);
    if (LastHitTarget.IsValid()) OcclusionQuery.AddIgnoredActor(LastHitTarget.Get());
    ShieldThrowTargeting::IgnoreFallen(OcclusionQuery, HitActors);
    OcclusionQuery.AddIgnoredActor(Pawn);
    if (const AActor* Mount = UHorseRiderComponent::MountOf(Pawn)) OcclusionQuery.AddIgnoredActor(Mount);

    const FColdSteelItem* ShieldItem = Profile.IsValid() ? Profile->ActiveShield() : nullptr;
    if (!ShieldItem) return;
    // One immutable source for the whole wave. An earlier victim's kill can
    // replace the profile's inventory and invalidate a borrowed item pointer.
    FColdSteelSkillShot Shot = ColdSteelSkills::Snapshot(Pawn, ShieldItem, false);
    Shot.MasteryId = NAME_None;
    Shot.bRifle = false;
    Shot.bPistol = false;
    Shot.bMelee = true;
    Shot.bMeleeStrike = true;
    Shot.WeakpointPercent = 0.f;
    Shot.AttackForm = EMonsterAttackForm::Blunt;
    Shot.AttackMeta = ShieldThrow::AttackMeta;
    Shot.ToughnessDamageMultiplier = FMath::Max(0.1f, Toughness / FMath::Max(1.f, MeleeToughness::ShieldThrowBase));

    TSet<AActor*> Affected;
    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Cand = Ov.GetActor();
        if (!Cand || Affected.Contains(Cand) || !ShieldThrowTargeting::IsEnemy(Cand, Pawn)) continue;
        Affected.Add(Cand);

        const float TargetRad = ShieldThrowTargeting::Radius(Cand);
        const FVector Chest = ShieldThrowTargeting::Chest(Cand);
        if (FVector::Dist(ImpactOrigin, Chest) > RadiusCM + TargetRad) continue;
        if (!MagicOcclusion::HasExposure(World, Cand, ImpactOrigin, OcclusionQuery, Pawn)) continue;

        auto* Combat = Cand->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        const FVector OutDir = (Chest - ImpactOrigin).GetSafeNormal2D(SMALL_NUMBER, TravelDir.GetSafeNormal2D());
        float WaveDmg = CastSnapshot.Damage * DamageRatio;
        if (CastSnapshot.BrokenExecuteBonus > 0.f && Combat->IsToughnessBroken())
            WaveDmg *= (1.f + CastSnapshot.BrokenExecuteBonus);
        WaveDmg = FMath::RoundToFloat(WaveDmg);

        FHitResult Hit(Cand, Cand->FindComponentByClass<UPrimitiveComponent>(), Chest, -OutDir);
        Hit.bBlockingHit = true;
        Hit.Location = Chest;
        Hit.ImpactPoint = Chest;
        Hit.ImpactNormal = -OutDir;

        // The wave runs after the last flight leg. It contributes to catch
        // rewards, but cannot spend a bounce or raise escalating impact.
        const bool bTrainTarget = ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Cand);
        const bool bRepeat = HitActors.Contains(Cand);
        HitActors.Add(Cand);
        FWeaponDamageResult DamageResult;
        const float Applied = ColdSteelSkills::ApplyHit(Pawn, Hit, WaveDmg, OutDir, Shot, &DamageResult);
        const bool bKilled = DamageResult.bKilled || (IsValid(Combat) && Combat->IsDead());
        RecordContact(bTrainTarget, bRepeat, DamageResult.bKilled);
        if (Applied > 0.f || bKilled)
        {
            Pawn->NotifyConfirmedWeaponHit(Cand, Applied, &DamageResult, false);
            if (!bKilled && IsValid(Cand) && IsValid(Combat))
            {
                if (CastSnapshot.VortexWeaknessStacks > 0)
                    if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Cand))
                        TargetStatus->AddWeakness(CastSnapshot.VortexWeaknessStacks);
                if (CastSnapshot.VortexStunSeconds > 0.f)
                    Combat->ReceiveDirectedStun(Pawn, CastSnapshot.VortexStunSeconds, OutDir, 150.f);
            }
        }
    }

    const bool bPlayLocalFX = Pawn->IsLocallyControlled() && GetNetMode() != NM_DedicatedServer;
    if (bPlayLocalFX)
    {
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            ShieldFX->EmitJudgmentVortex(ImpactOrigin, RadiusCM, bBankEmpowered, Pawn->FirstPersonCamera);
        if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
        {
            ShieldAudio->PlayCue3D(Pawn, EShieldAudioCue::Shockwave, ImpactOrigin, bBankEmpowered ? 1.38f : 1.22f, bBankEmpowered ? 0.88f : 0.94f);
            ShieldAudio->PlayCue3D(Pawn, EShieldAudioCue::WallBossStop, ImpactOrigin, bBankEmpowered ? 1.15f : 1.00f, bBankEmpowered ? 0.78f : 0.84f);
            if (bBankEmpowered)
                ShieldAudio->PlayCue3D(Pawn, EShieldAudioCue::ParryTrigger, ImpactOrigin, 0.85f, 0.92f);
        }
        if (auto* ShieldComp = UOffhandShieldComponent::Find(Pawn))
            ShieldComp->NotifyShieldThrowRemoteImpact(bBankEmpowered ? 1.85f : 1.55f);
    }
    else if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
    {
        PS->SendShieldThrowEvent(this, 5, ImpactOrigin, bBankEmpowered ? 1 : 0, 0);
    }
    UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, bBankEmpowered ? 11 : 10, ImpactOrigin, TravelDir, RadiusCM, bPlayLocalFX);
}

bool AAvengerShieldProjectile::TryStartSurfaceRebound(AActor* LastTarget, const FVector& ImpactOrigin)
{
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    if (!CastSnapshot.bBoomerangDuelistCore || TargetsHit >= CastSnapshot.MaxTargets)
        return false;
    if (!ShieldThrowTargeting::IsEnemy(LastTarget, Pawn))
        return false;

    FVector BouncePoint = FVector::ZeroVector;
    FVector BounceNormal = FVector::UpVector;
    if (!FindNearbyHardSurfaceBounce(ImpactOrigin, LastTarget, BouncePoint, BounceNormal))
        return false;

    PingPongTarget = LastTarget;
    PingPongApex = BouncePoint;
    SurfaceBounceNormal = BounceNormal;
    LastSurfaceBouncePoint = BouncePoint - BounceNormal * ShieldSurfaceOffsetCM;
    bHasLastSurfaceBounce = true;
    ++SurfaceBounceIndex;

    TravelDir = (PingPongApex - ImpactOrigin).GetSafeNormal(SMALL_NUMBER, -TravelDir);
    RicochetLegElapsed = 0.f;
    FlightState = EAvengerShieldFlightState::PingPongOut;
    ReplicatedState = static_cast<uint8>(FlightState);
    return true;
}

void AAvengerShieldProjectile::AdvanceAfterEnemyHit(AActor* JustHitTarget, const FVector& ImpactOrigin)
{
    if (TargetsHit < CastSnapshot.MaxTargets)
    {
        if (AActor* NextTarget = FindNextRicochetTarget(ImpactOrigin, CastSnapshot.RicochetRadiusCM, JustHitTarget, nullptr))
        {
            BeginRicochet(NextTarget, ImpactOrigin);
            return;
        }
        if (TryStartSurfaceRebound(JustHitTarget, ImpactOrigin))
        {
            return;
        }
    }
    EnterReturning();
}

void AAvengerShieldProjectile::ApplyReturnSweepHits(const FVector& SegStart, const FVector& SegEnd)
{
    if (!CastSnapshot.bBoomerangDuelistCore || CastSnapshot.ReturnSweepDamageRatio <= 0.f) return;
    UWorld* World = GetWorld();
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    if (!World || !IsValid(Pawn)) return;

    TArray<FHitResult> EnemyHits;
    FCollisionQueryParams EnemyQuery(SCENE_QUERY_STAT(ShieldThrowReturnSweep), false, this);
    EnemyQuery.AddIgnoredActor(Pawn);
    FCollisionObjectQueryParams EnemyObj;
    EnemyObj.AddObjectTypesToQuery(ECC_Pawn);
    EnemyObj.AddObjectTypesToQuery(ECC_WorldDynamic);
    EnemyObj.AddObjectTypesToQuery(ECC_PhysicsBody);
    World->SweepMultiByObjectType(EnemyHits, SegStart, SegEnd, FQuat::Identity, EnemyObj,
        FCollisionShape::MakeSphere(ShieldThrow::ProjectileSweepRadiusCM), EnemyQuery);

    for (const FHitResult& EH : EnemyHits)
    {
        AActor* Cand = EH.GetActor();
        if (!Cand || ReturnHitActors.Contains(Cand) || !ShieldThrowTargeting::IsEnemy(Cand, Pawn)) continue;
        ReturnHitActors.Add(Cand);
        const FVector Pt = (EH.bStartPenetrating || EH.ImpactPoint.IsNearlyZero()) ? ShieldThrowTargeting::Chest(Cand) : FVector(EH.ImpactPoint);
        if(ShadowPlate::Intercept(EH,Pawn,TravelDir,0.f,ShadowPlate::EKind::Bounce))continue;
        ApplyAuthoritativeEnemyHit(Cand, Pt, TravelDir,
            CastSnapshot.ReturnSweepDamageRatio,
            CastSnapshot.ReturnSweepToughness,
            CastSnapshot.ReturnSweepStunSeconds,
            true, true);
    }
}

void AAvengerShieldProjectile::HandleHardSurfaceBank(const FHitResult& WallHit, const FVector& InDir)
{
    UWorld* World = GetWorld();
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    bUsedWallBank = true;

    const FVector SafeNormal = WallHit.ImpactNormal.GetSafeNormal(SMALL_NUMBER, -InDir);
    const FVector SafeImpact = (WallHit.bStartPenetrating || WallHit.ImpactPoint.IsNearlyZero())
        ? GetActorLocation() : FVector(WallHit.ImpactPoint);
    const FVector BounceOrigin = SafeImpact + SafeNormal * 16.f;
    SetActorLocation(BounceOrigin, false, nullptr, ETeleportType::TeleportPhysics);

    if (World)
    {
        const bool bPlayLocalFX = Pawn && Pawn->IsLocallyControlled() && GetNetMode() != NM_DedicatedServer;
        if (bPlayLocalFX)
        {
            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
            {
                ShieldAudio->PlayCue3D(Pawn, EShieldAudioCue::WallBossStop, SafeImpact, 0.95f, 1.08f);
            }
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            {
                ShieldFX->EmitShieldBashImpact(WallHit, InDir, true, 0.85f, Pawn->FirstPersonCamera);
                ShieldFX->EmitWallSlamImpact(SafeImpact, SafeNormal, 0.75f);
            }
            if (auto* ShieldComp = UOffhandShieldComponent::Find(Pawn))
            {
                ShieldComp->NotifyShieldThrowRemoteImpact(0.65f);
            }
        }
        else if (Pawn)
        {
            if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
                PS->SendShieldThrowEvent(this, 2, SafeImpact, TargetsHit, Kills);
        }
        if (Pawn)
        {
            UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 2, SafeImpact, InDir, 0.85f, bPlayLocalFX);
        }
    }

    if (AActor* BankTarget = FindNextRicochetTarget(BounceOrigin, CastSnapshot.WallBankSearchRadiusCM))
    {
        bOpenedWithWallBank = true;
        EscalateStacks = FMath::Min(FMath::Max(1, CastSnapshot.BounceMaxStacks), 1);
        BeginRicochet(BankTarget, BounceOrigin);
        return;
    }

    EnterReturning();
}

void AAvengerShieldProjectile::EnterReturning()
{
    if (CastSnapshot.bJudgmentVortexCore && !bVortexDetonated && TargetsHit > 0)
    {
        TriggerJudgmentVortex(LastEnemyHitPoint);
    }
    FlightState = EAvengerShieldFlightState::Returning;
    ReplicatedState = static_cast<uint8>(FlightState);
    ReturnElapsed = 0.f;
    CurrentTarget.Reset();
    LastHitTarget.Reset();
    PingPongTarget.Reset();
    const FVector CatchLoc = ResolveOwnerCatchTransform().GetLocation();
    TravelDir = (CatchLoc - GetActorLocation()).GetSafeNormal(SMALL_NUMBER, -TravelDir);
}

void AAvengerShieldProjectile::CompleteReturnToHand()
{
    if (bReturnCompleted) return;
    bReturnCompleted = true;

    if (AFPSGAMECharacter* Pawn = OwnerPawn.Get())
    {
        // Enemies hit counts distinct actors. Core B tempo explicitly counts contacts.
        const int32 UniqueHits = HitActors.Num();
        auto* Status = UCombatStatusFormula::GetOrAdd(Pawn);
        if (Status)
        {
            // Clear in-flight ward the instant the shield returns to hand!
            Status->ClearShieldThrowFlightWard();

            // 归盾铁护 grants one contribution per enemy, including new return-sweep victims.
            if (UniqueHits > 0 && CastSnapshot.AegisDefenseMultiplier > 0.f && CastSnapshot.ShieldPhysicalDefense > 0.f && CastSnapshot.AegisSeconds > 0.f)
            {
                const auto* OwnerHP = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
                const float AddAmount = CastSnapshot.ShieldPhysicalDefense * CastSnapshot.AegisDefenseMultiplier * float(UniqueHits);
                const float MaxCap = (OwnerHP && CastSnapshot.AegisMaxHpCapRatio > 0.f)
                    ? (OwnerHP->MaxHealth * CastSnapshot.AegisMaxHpCapRatio) : AddAmount;
                Status->AddShieldSlamAegis(AddAmount, MaxCap, CastSnapshot.AegisSeconds);
            }

            // 单手协战 (oneHandSynergy): extend right-hand synergy for PostCatchSeconds (3.5s) after catching!
            if ((CastSnapshot.SynergyActionSpeedBonus > 0.f || CastSnapshot.SynergyRightHandDamageBonus > 0.f) && CastSnapshot.SynergyPostCatchSeconds > 0.f)
            {
                Status->AddShieldThrowSynergy(CastSnapshot.SynergyPostCatchSeconds,
                    CastSnapshot.SynergyActionSpeedBonus, CastSnapshot.SynergyRightHandDamageBonus);
            }

            // 回旋涌流 requires three distinct enemies for swift stride.
            if (CastSnapshot.SwiftMinHits > 0 && UniqueHits >= CastSnapshot.SwiftMinHits
                && CastSnapshot.SwiftMoveSpeedBonus > 0.f && CastSnapshot.SwiftSeconds > 0.f)
            {
                Status->AddShieldSlamSwiftStride(CastSnapshot.SwiftSeconds, CastSnapshot.SwiftMoveSpeedBonus);
            }

            // 核心 B 多重弹射 (boomerangDuelistCore): >=2 hits grants 5.0 s free next ShieldSlam/ShieldCharge!
            if (CastSnapshot.bBoomerangDuelistCore && CastSnapshot.CatchMinHitsForTempo > 0
                && TargetsHit >= CastSnapshot.CatchMinHitsForTempo && CastSnapshot.FreeShieldSkillSeconds > 0.f)
            {
                Status->AddShieldThrowDuelistTempo(CastSnapshot.FreeShieldSkillSeconds);
            }
        }

        const float ReloadFraction = TargetsHit > 0 ? CastSnapshot.CatchPistolReloadRatio : 0.f;
        if (Profile.IsValid())
        {
            // Aggregate Reflux + Synergy catch stamina + Core B % cooldown refund in one atomic update.
            // Same-target repeat hits count at 0.5 weight toward Cyclone Reflux triggers so lone ping-pong cannot loop 2s CDs.
            const int32 RepeatHits = FMath::Max(0, TargetsHit - UniqueHits);
            const float RefluxTriggers = CastSnapshot.RefluxMaxTriggers > 0
                ? FMath::Min(float(CastSnapshot.RefluxMaxTriggers), float(UniqueHits) + float(RepeatHits) * 0.5f + RefluxKillWeight) : 0.f;
            const float ThrowCdRefund = RefluxTriggers * CastSnapshot.RefluxCooldownRefund;
            const float OtherCdRefund = RefluxTriggers * CastSnapshot.RefluxOtherShieldCdRefund;
            const float StamRefund = RefluxTriggers * CastSnapshot.RefluxStaminaRefund
                + (TargetsHit > 0 ? CastSnapshot.CatchStaminaRestore : 0.f);
            const float PctRefund = (CastSnapshot.bBoomerangDuelistCore && CastSnapshot.CatchMinHitsForTempo > 0
                && TargetsHit >= CastSnapshot.CatchMinHitsForTempo) ? CastSnapshot.CatchCdPercentRefund : 0.f;

            Profile->ApplyShieldThrowReflux(ThrowCdRefund, OtherCdRefund, StamRefund, PctRefund);
            if (Pawn->IsLocallyControlled() && ReloadFraction > 0.f)
            {
                Profile->TopOffShieldThrowPistolMagazine(ReloadFraction);
            }
            Profile->TrainShieldThrow(TrainingHits, Kills);
        }

        if (auto* ShieldComp = UOffhandShieldComponent::Find(Pawn))
        {
            ShieldComp->NotifyShieldThrowProjectileReturned(this, TargetsHit, Kills);
        }
        if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
        {
            if (!Pawn->IsLocallyControlled())
            {
                PS->SyncShieldThrowReturnRewards(ReloadFraction);
                PS->SendShieldThrowEvent(this, 4, GetActorLocation(), TargetsHit, Kills);
            }
            PS->NotifyServerShieldThrowEnded(this);
        }
    }
    Destroy();
}

void AAvengerShieldProjectile::TickAuthorityFlight(float DeltaTime)
{
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    const auto* OwnerHP = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    auto* Model = Profile.Get();
    const auto* PSOwner = Pawn ? Pawn->GetPlayerState<AColdSteelPlayerState>() : nullptr;
    if (!IsValid(Pawn) || !Model || (OwnerHP && OwnerHP->IsDead())
        || Model->RuntimePawn() != Pawn || ColdSteelAuthority::ForPawn(Pawn) != Model
        || (!Pawn->IsLocallyControlled() && (!PSOwner || !PSOwner->OwnsServerShieldThrow(this, Pawn)
            || Pawn->GetNetShadowProfile() != Model)))
    {
        CancelSilently();
        return;
    }
    ColdSteelAuthority::FScope ActingProfile(Model);
    if (FlightElapsed >= ShieldThrow::MaxFlightSeconds)
    {
        CancelSilently();
        return;
    }

    const float Speed = FMath::Max(800.f, CastSnapshot.FlightSpeedCMPerSec);
    LastStepSpeed = Speed;
    const float StepDist = Speed * DeltaTime;
    const FVector CurPos = GetActorLocation();

    if (FlightState == EAvengerShieldFlightState::Outbound)
    {
        const float RemainingRange = FMath::Max(0.f, CastSnapshot.RangeCM - OutboundTraveledCM);
        const float MoveDist = FMath::Min(StepDist, RemainingRange);
        const FVector NextPos = CurPos + TravelDir * MoveDist;
        UWorld* World = GetWorld();

        const AActor* RiderMount = UHorseRiderComponent::MountOf(Pawn);
        FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(ShieldThrowWall), true, this);
        WallQuery.AddIgnoredActor(Pawn);
        if (RiderMount) WallQuery.AddIgnoredActor(RiderMount);
        FCollisionObjectQueryParams WallObj;
        WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
        WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);

        FHitResult WallHit;
        bool bHitWall = false;
        if (World)
        {
            TArray<FHitResult> WallHits;
            World->SweepMultiByObjectType(WallHits, CurPos, NextPos, FQuat::Identity, WallObj,
                FCollisionShape::MakeSphere(10.f), WallQuery);
            for (const FHitResult& WH : WallHits)
            {
                AActor* HitAct = WH.GetActor();
                if (!HitAct || HitAct == Pawn || HitAct == RiderMount) continue;
                if (UWardBreakableGlass* Pane = UWardBreakableGlass::IntactPane(HitAct))
                {
                    Pane->BreakAt(WH.ImpactPoint, TravelDir);
                    continue;
                }
                if (!ShieldThrowTargeting::CanBankOn(WH)) continue;
                WallHit = WH;
                bHitWall = true;
                break;
            }
        }

        FHitResult BestPlateContact;
        FVector BestEnemyPoint = NextPos;
        AActor* BestEnemy = ShieldThrowTargeting::FirstEnemy(World, Pawn, CurPos, NextPos,
            bHitWall ? &WallHit : nullptr, BestPlateContact, BestEnemyPoint);

        if (BestEnemy)
        {
            SetActorLocation(BestEnemyPoint, false, nullptr, ETeleportType::TeleportPhysics);
            bUsedWallBank = true;
            if(ShadowPlate::Intercept(BestPlateContact,Pawn,TravelDir,0.f,ShadowPlate::EKind::Bounce))
            {
                EnterReturning();
                ReturnHitActors.Add(BestEnemy);
                return;
            }
            ApplyAuthoritativeEnemyHit(BestEnemy, BestEnemyPoint, TravelDir);
            AdvanceAfterEnemyHit(BestEnemy, BestEnemyPoint);
            return;
        }

        if (bHitWall)
        {
            HandleHardSurfaceBank(WallHit, TravelDir);
            return;
        }

        SetActorLocation(NextPos, false, nullptr, ETeleportType::TeleportPhysics);
        OutboundTraveledCM += MoveDist;
        if (OutboundTraveledCM >= CastSnapshot.RangeCM - 1.f)
        {
            EnterReturning();
        }
        return;
    }

    if (FlightState == EAvengerShieldFlightState::Ricochet)
    {
        RicochetLegElapsed += DeltaTime;
        AActor* Target = CurrentTarget.Get();
        const bool bLegExpired = RicochetLegElapsed >= ShieldThrow::RicochetLegMaxSeconds;
        if (bLegExpired || TargetsHit >= CastSnapshot.MaxTargets)
        {
            EnterReturning();
            return;
        }
        if (!ShieldThrowTargeting::IsEnemy(Target, Pawn)
            || (!CastSnapshot.bBoomerangDuelistCore && HitActors.Contains(Target)))
        {
            // Losing an intended victim is not an impact. First try another enemy, then
            // use a real bank for a surviving prior victim, never a U-turn in empty air.
            // A victim killed by another attack is absent from HitActors. Keep its body
            // excluded through both acquisition and the resulting leg's contact check.
            LostTarget = Target;
            AActor* Previous = LastHitTarget.Get();
            Target = FindNextRicochetTarget(CurPos, CastSnapshot.RicochetRadiusCM, Previous);
            if (!Target)
            {
                if (!TryStartSurfaceRebound(Previous, CurPos)) EnterReturning();
                return;
            }
            BeginRicochet(Target, CurPos);
        }

        const FVector AimPt = ShieldThrowTargeting::Chest(Target);
        const FVector ToTarget = AimPt - CurPos;
        const float Dist = ToTarget.Size();
        const float TargetRadius = ShieldThrowTargeting::Radius(Target);
        const float HitRadius = TargetRadius + 22.f;
        TravelDir = Dist > 1.f ? (ToTarget / Dist) : TravelDir;

        if (Dist <= HitRadius || StepDist >= Dist)
        {
            // A target can step behind solid cover after acquisition. Recheck once at
            // contact from the start of the leg, not from a point already beyond the wall.
            FCollisionQueryParams BankQuery(SCENE_QUERY_STAT(ShieldThrowPlate), false, this);
            BankQuery.AddIgnoredActor(Pawn);
            if (LastHitTarget.IsValid()) BankQuery.AddIgnoredActor(LastHitTarget.Get());
            if (const AActor* Mount = UHorseRiderComponent::MountOf(Pawn)) BankQuery.AddIgnoredActor(Mount);
            ShieldThrowTargeting::IgnoreFallen(BankQuery, HitActors, LostTarget.Get());
            if (!MagicOcclusion::HasExposure(GetWorld(), Target, RicochetOrigin, BankQuery, Pawn))
            {
                EnterReturning();
                ReturnHitActors.Add(Target);
                return;
            }
            const FVector ImpactPt = Dist > 1.f ? (AimPt - TravelDir * FMath::Min(Dist, TargetRadius * 0.6f)) : AimPt;
            SetActorLocation(ImpactPt, false, nullptr, ETeleportType::TeleportPhysics);
            FHitResult BankHit;
            if (GetWorld()->LineTraceSingleByChannel(BankHit, CurPos, AimPt, ECC_Visibility, BankQuery)
                && BankHit.GetActor() == Target && ShadowPlate::Intercept(BankHit, Pawn, TravelDir, 0.f, ShadowPlate::EKind::Bounce))
            {
                EnterReturning();
                ReturnHitActors.Add(Target);
                return;
            }
            ApplyAuthoritativeEnemyHit(Target, ImpactPt, TravelDir, 1.f, -1.f, -1.f, CastSnapshot.bBoomerangDuelistCore);
            AdvanceAfterEnemyHit(Target, ImpactPt);
            return;
        }

        SetActorLocation(CurPos + TravelDir * StepDist, false, nullptr, ETeleportType::TeleportPhysics);
        return;
    }

    if (FlightState == EAvengerShieldFlightState::PingPongOut)
    {
        RicochetLegElapsed += DeltaTime;
        const FVector ToApex = PingPongApex - CurPos;
        const float Dist = ToApex.Size();
        const FVector IncomingDir = Dist > 1.f ? (ToApex / Dist) : TravelDir;
        TravelDir = IncomingDir;
        if (RicochetLegElapsed >= ShieldThrow::RicochetLegMaxSeconds)
        {
            EnterReturning();
            return;
        }
        if (Dist <= StepDist)
        {
            SetActorLocation(PingPongApex, false, nullptr, ETeleportType::TeleportPhysics);

            const FVector SurfaceImpactPt = LastSurfaceBouncePoint;
            if (UWorld* World = GetWorld())
            {
                const bool bPlayLocalFX = Pawn->IsLocallyControlled() && GetNetMode() != NM_DedicatedServer;
                if (bPlayLocalFX)
                {
                    if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                    {
                        ShieldAudio->PlayCue3D(Pawn, EShieldAudioCue::WallBossStop, SurfaceImpactPt,
                            0.88f, 1.06f + 0.04f * FMath::Min(SurfaceBounceIndex, 4));
                    }
                    if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                    {
                        FHitResult SurfaceHit;
                        SurfaceHit.bBlockingHit = true;
                        SurfaceHit.Location = SurfaceImpactPt;
                        SurfaceHit.ImpactPoint = SurfaceImpactPt;
                        SurfaceHit.ImpactNormal = SurfaceBounceNormal;
                        ShieldFX->EmitShieldBashImpact(SurfaceHit, IncomingDir, true, 0.72f, Pawn->FirstPersonCamera);
                        ShieldFX->EmitWallSlamImpact(SurfaceImpactPt, SurfaceBounceNormal, 0.68f);
                    }
                    if (auto* ShieldComp = UOffhandShieldComponent::Find(Pawn))
                    {
                        ShieldComp->NotifyShieldThrowRemoteImpact(0.45f);
                    }
                }
                else if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
                {
                    PS->SendShieldThrowEvent(this, 2, SurfaceImpactPt, TargetsHit, Kills);
                }
                UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 2, SurfaceImpactPt, IncomingDir, 0.72f, bPlayLocalFX);
            }

            // Re-scan after hard-surface rebound: any newly entered / other enemy takes priority over PingPongTarget!
            LastHitTarget.Reset();
            AActor* ReboundTarget = (TargetsHit < CastSnapshot.MaxTargets)
                ? FindNextRicochetTarget(PingPongApex, CastSnapshot.RicochetRadiusCM, nullptr, PingPongTarget.Get())
                : nullptr;
            if (ShieldThrowTargeting::IsEnemy(ReboundTarget, Pawn))
            {
                BeginRicochet(ReboundTarget, PingPongApex);
            }
            else
            {
                EnterReturning();
            }
            return;
        }
        SetActorLocation(CurPos + TravelDir * StepDist, false, nullptr, ETeleportType::TeleportPhysics);
        return;
    }

    if (FlightState == EAvengerShieldFlightState::PingPongReturn)
    {
        // Legacy state fallback: immediately route into unified Ricochet or Returning.
        if (TargetsHit < CastSnapshot.MaxTargets && ShieldThrowTargeting::IsEnemy(PingPongTarget.Get(), Pawn))
        {
            BeginRicochet(PingPongTarget.Get(), CurPos);
        }
        else
        {
            EnterReturning();
        }
        return;
    }

    // Returning: 100% collision-free boomerang straight home to owner's live left hand (zero wall/volume blocking).
    ReturnElapsed += DeltaTime;
    const FTransform CatchTf = ResolveOwnerCatchTransform();
    const FVector CatchLoc = CatchTf.GetLocation();
    if (CurPos.ContainsNaN() || CatchLoc.ContainsNaN())
    {
        CancelSilently();
        return;
    }

    const FVector OwnerChest = Pawn->GetActorLocation() + FVector(0.f, 0.f, 48.f);
    const FVector ToHand = CatchLoc - CurPos;
    const float Dist = ToHand.Size();
    const float DistToBody = FVector::Dist(CurPos, OwnerChest);
    TravelDir = Dist > 1.f ? (ToHand / Dist) : TravelDir;

    float ReturnSpeed = Speed;
    if (const AActor* Mount = UHorseRiderComponent::MountOf(Pawn))
    {
        ReturnSpeed += FMath::Max(0.f, static_cast<float>(Mount->GetVelocity().Size()) * 0.85f);
    }
    if (Dist > ShieldThrow::ReturnTeleportBoostDistCM || ReturnElapsed > ShieldThrow::ReturnMaxConstantSeconds)
    {
        ReturnSpeed = FMath::Max(Speed, Dist / 0.30f);
    }
    LastStepSpeed = ReturnSpeed;
    const float ReturnStepDist = ReturnSpeed * DeltaTime;

    const float EtaSeconds = FMath::Min(Dist, DistToBody) / ReturnSpeed;
    if (!bCatchSignaled && EtaSeconds <= ShieldThrow::CatchContactSeconds + 0.012f)
    {
        bCatchSignaled = true;
        if (auto* ShieldComp = UOffhandShieldComponent::Find(Pawn))
        {
            ShieldComp->BeginShieldThrowCatchFromProjectile(this);
        }
        if (!Pawn->IsLocallyControlled())
        {
            if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
            {
                PS->SendShieldThrowEvent(this, 3, CatchLoc, TargetsHit, Kills);
            }
        }
    }

    const bool bCatchNow = Dist <= ReturnStepDist + 28.f || (bCatchSignaled && DistToBody <= 62.f);
    const FVector NextPos = bCatchNow ? CatchLoc : CurPos + TravelDir * ReturnStepDist;
    // 核心 B 多重弹射 (boomerangDuelistCore): slice through enemies on the return pass without ever slowing or blocking return!
    if (CastSnapshot.bBoomerangDuelistCore)
    {
        ApplyReturnSweepHits(CurPos, NextPos);
    }

    if (bCatchNow)
    {
        SetActorLocationAndRotation(CatchLoc, CatchTf.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
        CompleteReturnToHand();
        return;
    }

    SetActorLocation(NextPos, false, nullptr, ETeleportType::TeleportPhysics);
}
