#include "AvengerShieldProjectile.h"
#include "../../Monsters/ShadowPlate.h"
#include "OffhandShieldAssets.h"
#include "ModularShieldVisual.h"
#include "OffhandShieldComponent.h"
#include "ShieldAudioSubsystem.h"
#include "ShieldImpactFXSubsystem.h"
#include "../MeleeGuardComponent.h"
#include "../FPSMeleeLightningComponent.h"
#include "../../FPSGAMECharacter.h"
#include "../../Combat/CombatStatusFormula.h"
#include "../../Dungeons/WardBreakableGlass.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Movement/HorseRiderComponent.h"
#include "../../Movement/StableRidingHorse.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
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
FVector TargetChestPoint(const AActor* Target)
{
    if (!IsValid(Target)) return FVector::ZeroVector;
    FVector Pos = Target->GetActorLocation();
    if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
    {
        Pos.Z += Cap->GetScaledCapsuleHalfHeight() * 0.22f;
    }
    else
    {
        Pos.Z += 35.f;
    }
    return Pos;
}

float TargetHorizontalRadius(const AActor* Target)
{
    if (const auto* Cap = Target ? Target->FindComponentByClass<UCapsuleComponent>() : nullptr)
        return FMath::Clamp(Cap->GetScaledCapsuleRadius(), 24.f, 220.f);
    return 36.f;
}

bool IsValidShieldThrowEnemy(const AActor* Candidate, const AFPSGAMECharacter* Owner)
{
    if (!IsValid(Candidate) || !IsValid(Owner) || Candidate == Owner) return false;
    if (Candidate->ActorHasTag(TEXT("Friendly"))) return false;
    const auto* Combat = Candidate->FindComponentByClass<UMonsterCombatComponent>();
    if (!Combat || Combat->IsDead()) return false;
    return UFPSMeleeLightningComponent::IsEnemy(const_cast<AActor*>(Candidate), const_cast<AFPSGAMECharacter*>(Owner));
}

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
    Kills = 0;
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
            }
            if (Profile.IsValid() && TargetsHit > 0)
            {
                Profile->TrainShieldThrow(TargetsHit, Kills);
            }
            if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
            {
                PS->NotifyServerShieldThrowEnded(this);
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
    // Safety net: if actor is destroyed unexpectedly before notifying return, unlock owner's left hand cleanly.
    if (HasAuthority() && !bReturnCompleted)
    {
        CompleteReturnToHand();
    }
    Super::Destroyed();
}

void AAvengerShieldProjectile::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.05f);
    if (Dt <= KINDA_SMALL_NUMBER) return;

    if (DiscMesh && (!DiscMesh->GetStaticMesh() || !bModularVisualApplied) && GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
    {
        ConfigureVisualMesh(FString());
    }

    FlightElapsed += Dt;
    if (HasAuthority())
    {
        TickAuthorityFlight(Dt);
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
    UWorld* World = GetWorld();
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    if (!World || !IsValid(Pawn) || SearchRadiusCM <= 10.f) return nullptr;

    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams OverlapQuery(SCENE_QUERY_STAT(ShieldThrowRicochet), false, this);
    OverlapQuery.AddIgnoredActor(Pawn);
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_Pawn);
    ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
    ObjParams.AddObjectTypesToQuery(ECC_PhysicsBody);
    World->OverlapMultiByObjectType(Overlaps, SearchOrigin, FQuat::Identity, ObjParams,
        FCollisionShape::MakeSphere(SearchRadiusCM + 80.f), OverlapQuery);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ShieldThrowRicochetLOS), true, this);
    OcclusionQuery.AddIgnoredActor(Pawn);
    if (const AActor* Mount = UHorseRiderComponent::MountOf(Pawn)) OcclusionQuery.AddIgnoredActor(Mount);

    const float MaxDistSq = FMath::Square(SearchRadiusCM + 80.f);
    AActor* BestFresh = nullptr;
    float BestFreshDistSq = MaxDistSq;
    AActor* BestRepeatOther = nullptr;
    float BestRepeatOtherDistSq = MaxDistSq;
    AActor* BestDeferred = nullptr;
    float BestDeferredDistSq = MaxDistSq;

    TSet<AActor*> Checked;
    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Cand = Ov.GetActor();
        if (!Cand || Checked.Contains(Cand) || Cand == ExcludeTarget) continue;
        Checked.Add(Cand);

        const bool bAlreadyHit = HitActors.Contains(Cand);
        if (bAlreadyHit && !CastSnapshot.bBoomerangDuelistCore) continue;
        if (!IsValidShieldThrowEnemy(Cand, Pawn)) continue;

        const float Radius = TargetHorizontalRadius(Cand);
        const FVector Chest = TargetChestPoint(Cand);
        const float Dist = FVector::Dist(SearchOrigin, Chest);
        if (Dist > SearchRadiusCM + Radius) continue;
        if (!MagicOcclusion::HasExposure(World, Cand, SearchOrigin, OcclusionQuery, Pawn)) continue;

        const float DistSq = FVector::DistSquared(SearchOrigin, Chest);
        if (!bAlreadyHit)
        {
            if (DistSq < BestFreshDistSq)
            {
                BestFreshDistSq = DistSq;
                BestFresh = Cand;
            }
        }
        else if (Cand != DeferTarget)
        {
            if (DistSq < BestRepeatOtherDistSq)
            {
                BestRepeatOtherDistSq = DistSq;
                BestRepeatOther = Cand;
            }
        }
        else if (DistSq < BestDeferredDistSq)
        {
            BestDeferredDistSq = DistSq;
            BestDeferred = Cand;
        }
    }

    if (BestFresh) return BestFresh;
    if (BestRepeatOther) return BestRepeatOther;
    return BestDeferred;
}

bool AAvengerShieldProjectile::FindNearbyHardSurfaceBounce(const FVector& ImpactOrigin, const AActor* LastTarget,
    FVector& OutBouncePoint, FVector& OutBounceNormal) const
{
    UWorld* World = GetWorld();
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    if (!World || !IsValid(Pawn) || !IsValid(LastTarget)) return false;

    const FVector TargetChest = TargetChestPoint(LastTarget);
    const float TargetRad = TargetHorizontalRadius(LastTarget);
    float TargetHalfHeight = 88.f;
    if (const auto* Cap = LastTarget->FindComponentByClass<UCapsuleComponent>())
    {
        TargetHalfHeight = FMath::Clamp(Cap->GetScaledCapsuleHalfHeight(), 40.f, 260.f);
    }

    // Keep probe origin at least at chest height so consecutive ground rebounds never collapse downward toward the target's feet.
    FVector ProbeOrigin = ImpactOrigin;
    ProbeOrigin.Z = FMath::Max(ProbeOrigin.Z, TargetChest.Z);

    const float BaseMinDistCM = ResolveSurfaceReboundMinDistCM();
    const float MinDistCM = FMath::Max(BaseMinDistCM, TargetRad + 170.f);
    const float MinGroundHorizCM = FMath::Max(MinDistCM * 0.90f, TargetRad + 165.f);
    const float SearchRadiusCM = FMath::Clamp(
        FMath::Max3(CastSnapshot.LonePingPongDistanceCM, TargetHalfHeight * 1.45f + 220.f, MinDistCM + 160.f),
        MinDistCM + 120.f, 650.f);

    const AActor* RiderMount = UHorseRiderComponent::MountOf(Pawn);
    FCollisionQueryParams SurfaceQuery(SCENE_QUERY_STAT(ShieldThrowSurfaceRebound), true, this);
    SurfaceQuery.AddIgnoredActor(Pawn);
    SurfaceQuery.AddIgnoredActor(LastTarget);
    if (RiderMount) SurfaceQuery.AddIgnoredActor(RiderMount);

    FCollisionObjectQueryParams SurfaceObj;
    SurfaceObj.AddObjectTypesToQuery(ECC_WorldStatic);
    SurfaceObj.AddObjectTypesToQuery(ECC_WorldDynamic);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ShieldThrowSurfaceReboundLOS), true, this);
    OcclusionQuery.AddIgnoredActor(Pawn);
    if (RiderMount) OcclusionQuery.AddIgnoredActor(RiderMount);

    const FVector ToOwner2D = (Pawn->GetActorLocation() - TargetChest).GetSafeNormal2D(SMALL_NUMBER, -TravelDir.GetSafeNormal2D());
    const float BaseYawRad = FMath::Atan2(ToOwner2D.Y, ToOwner2D.X)
        + FMath::DegreesToRadians(35.f + float(SurfaceBounceIndex) * 135.f);

    TArray<FVector> RayDirs;
    RayDirs.Reserve(24);
    auto AddDir = [&RayDirs](float YawRad, float PitchDeg)
    {
        const float PitchRad = FMath::DegreesToRadians(PitchDeg);
        const float CosP = FMath::Cos(PitchRad);
        RayDirs.Add(FVector(FMath::Cos(YawRad) * CosP, FMath::Sin(YawRad) * CosP, FMath::Sin(PitchRad)).GetSafeNormal());
    };

    // Multi-tier oblique fan (no straight-down or steep pogo rays):
    // 6 horizontal wall/pillar rays, 6 mid-shallow ground rays (-20d), 6 very-shallow ground rays (-12d for short enemies/slopes),
    // 4 moderate ground rays (-30d for tall bosses/uphill slopes), and 2 ceiling/arch rays (+34d).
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
        AddDir(BaseYawRad + FMath::DegreesToRadians(float(i) * 60.f + 40.f), -12.f);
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
            SurfaceObj, FCollisionShape::MakeSphere(8.f), SurfaceQuery);

        for (const FHitResult& WH : Hits)
        {
            AActor* HitAct = WH.GetActor();
            if (!HitAct || HitAct == Pawn || HitAct == RiderMount || HitAct == LastTarget) continue;
            if (UWardBreakableGlass::IntactPane(HitAct)) continue;
            if (IsValidShieldThrowEnemy(HitAct, Pawn) || HitAct->ActorHasTag(TEXT("Friendly"))) continue;
            if (WH.Component.IsValid() && WH.Component->GetCollisionResponseToChannel(ECC_Visibility) == ECR_Ignore) continue;
            if (WH.bStartPenetrating || WH.ImpactPoint.IsNearlyZero()) continue;

            const FVector HitPt(WH.ImpactPoint);
            const float DistFromProbe = FVector::Dist(ProbeOrigin, HitPt);
            if (DistFromProbe > SearchRadiusCM) break;

            const float DistFromChest = FVector::Dist(TargetChest, HitPt);
            const float DistFromImpact = FVector::Dist(ImpactOrigin, HitPt);
            if (DistFromChest < MinDistCM || DistFromImpact < MinDistCM * 0.90f) break;

            const FVector Normal = WH.ImpactNormal.GetSafeNormal(SMALL_NUMBER, -Dir);
            // Ground / floor anti-pogo gate: never bounce directly under the target's feet.
            if (Normal.Z > 0.55f && FVector::Dist2D(TargetChest, HitPt) < MinGroundHorizCM)
            {
                break;
            }

            const FVector BouncePt = HitPt + Normal * 16.f;
            if (!MagicOcclusion::HasExposure(World, const_cast<AActor*>(LastTarget), BouncePt, OcclusionQuery, Pawn))
            {
                break;
            }

            float Score = 300.f - FMath::Abs(DistFromChest - IdealDistCM) * 0.70f;
            if (FMath::Abs(Normal.Z) < 0.65f)
            {
                Score += 110.f; // Prefer dramatic nearby walls & pillars when available; ground still wins in open areas.
            }
            if (bHasLastSurfaceBounce)
            {
                const float DistFromPrev = FVector::Dist(BouncePt, LastSurfaceBouncePoint);
                if (DistFromPrev >= 220.f) Score += 200.f;
                else if (DistFromPrev < 160.f) Score -= 320.f;
            }
            const float OwnerDot = FVector::DotProduct((BouncePt - TargetChest).GetSafeNormal2D(), ToOwner2D);
            Score += OwnerDot * 55.f;

            if (Score > BestScore)
            {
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

bool AAvengerShieldProjectile::ApplyAuthoritativeEnemyHit(AActor* Target, const FVector& HitPoint, const FVector& HitDir,
    float DamageScale, float ToughnessOverride, float StunOverride, bool bAllowRepeatTarget, bool bIsReturnSweep)
{
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    UWorld* World = GetWorld();
    if (!World || !IsValid(Pawn) || !IsValidShieldThrowEnemy(Target, Pawn))
        return false;

    const bool bWasAlreadyHit = HitActors.Contains(Target);
    if (!bAllowRepeatTarget && bWasAlreadyHit)
        return false;

    int32& HitCountOnTarget = TargetHitCounts.FindOrAdd(Target);
    const int32 PriorHitsOnTarget = HitCountOnTarget;

    HitActors.Add(Target);
    LastHitTarget = Target;
    LastEnemyHitPoint = HitPoint;
    auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
    if (!Combat || Combat->IsDead()) return false;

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
        ++HitCountOnTarget;
    }
    const float EscalateBonus = bIsReturnSweep ? 0.f : (CastSnapshot.BounceDamageBonusPerHit * float(FMath::Clamp(EscalateStacks, 0, MaxEscalate)));
    float EffectiveDamage = CastSnapshot.Damage * EffectiveScale * (1.f + EscalateBonus);

    // 核心 A (judgmentVortexCore): +40% execute damage against already toughness-broken targets.
    if (CastSnapshot.bJudgmentVortexCore && CastSnapshot.BrokenExecuteBonus > 0.f && Combat->IsToughnessBroken())
    {
        EffectiveDamage *= (1.f + CastSnapshot.BrokenExecuteBonus);
    }

    // 单手协战 (oneHandSynergy) boosts ONLY right-hand weapons -> divide out owner synergy multiplier on shield hits!
    if (const auto* OwnerStatus = Pawn->FindComponentByClass<UCombatStatusFormula>())
    {
        const float SynergyMul = OwnerStatus->ShieldThrowSynergyDamageMultiplier();
        if (SynergyMul > 1.001f)
            EffectiveDamage /= SynergyMul;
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

    FWeaponDamageResult DamageResult;
    const float Applied = ColdSteelSkills::ApplyHit(Pawn, Hit, EffectiveDamage, PushDir2D, Shot, &DamageResult);
    const bool bKilled = Combat->IsDead();
    const bool bTrainTarget = ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Target);

    ++TargetsHit;
    if (bKilled && bTrainTarget) ++Kills;

    if (Applied > 0.f || bKilled)
    {
        Pawn->NotifyConfirmedWeaponHit(Target, Applied, &DamageResult, false);
        if (!bKilled)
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
        PS->ClientShieldThrowEvent(1, HitPoint, TargetsHit, Kills);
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

    const float SynergyDiv = [&]()
    {
        const auto* S = Pawn->FindComponentByClass<UCombatStatusFormula>();
        return (S && S->ShieldThrowSynergyDamageMultiplier() > 1.001f) ? S->ShieldThrowSynergyDamageMultiplier() : 1.f;
    }();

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
    OcclusionQuery.AddIgnoredActor(Pawn);
    if (const AActor* Mount = UHorseRiderComponent::MountOf(Pawn)) OcclusionQuery.AddIgnoredActor(Mount);

    const FColdSteelItem* ShieldItem = Profile.IsValid() ? Profile->ActiveShield() : nullptr;
    const float ToughnessMul = FMath::Max(0.1f, Toughness / FMath::Max(1.f, MeleeToughness::ShieldThrowBase));

    TSet<AActor*> Affected;
    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Cand = Ov.GetActor();
        if (!Cand || Affected.Contains(Cand) || !IsValidShieldThrowEnemy(Cand, Pawn)) continue;
        Affected.Add(Cand);

        const float TargetRad = TargetHorizontalRadius(Cand);
        const FVector Chest = TargetChestPoint(Cand);
        if (FVector::Dist(ImpactOrigin, Chest) > RadiusCM + TargetRad) continue;
        if (!MagicOcclusion::HasExposure(World, Cand, ImpactOrigin, OcclusionQuery, Pawn)) continue;

        auto* Combat = Cand->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        const FVector OutDir = (Chest - ImpactOrigin).GetSafeNormal2D(SMALL_NUMBER, TravelDir.GetSafeNormal2D());
        float WaveDmg = (CastSnapshot.Damage * DamageRatio) / SynergyDiv;
        if (CastSnapshot.BrokenExecuteBonus > 0.f && Combat->IsToughnessBroken())
            WaveDmg *= (1.f + CastSnapshot.BrokenExecuteBonus);
        WaveDmg = FMath::RoundToFloat(WaveDmg);

        FHitResult Hit(Cand, Cand->FindComponentByClass<UPrimitiveComponent>(), Chest, -OutDir);
        Hit.bBlockingHit = true;
        Hit.Location = Chest;
        Hit.ImpactPoint = Chest;
        Hit.ImpactNormal = -OutDir;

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

        FWeaponDamageResult DamageResult;
        const float Applied = ColdSteelSkills::ApplyHit(Pawn, Hit, WaveDmg, OutDir, Shot, &DamageResult);
        const bool bKilled = Combat->IsDead();
        if (bKilled && ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Cand)) ++Kills;
        if (Applied > 0.f || bKilled)
        {
            Pawn->NotifyConfirmedWeaponHit(Cand, Applied, &DamageResult, false);
            if (!bKilled)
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
        PS->ClientShieldThrowEvent(5, ImpactOrigin, bBankEmpowered ? 1 : 0, 0);
    }
    UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, bBankEmpowered ? 11 : 10, ImpactOrigin, TravelDir, RadiusCM, bPlayLocalFX);
}

bool AAvengerShieldProjectile::TryStartSurfaceRebound(AActor* LastTarget, const FVector& ImpactOrigin)
{
    AFPSGAMECharacter* Pawn = OwnerPawn.Get();
    if (!CastSnapshot.bBoomerangDuelistCore || TargetsHit >= CastSnapshot.MaxTargets)
        return false;
    if (!IsValidShieldThrowEnemy(LastTarget, Pawn))
        return false;

    FVector BouncePoint = FVector::ZeroVector;
    FVector BounceNormal = FVector::UpVector;
    if (!FindNearbyHardSurfaceBounce(ImpactOrigin, LastTarget, BouncePoint, BounceNormal))
        return false;

    PingPongTarget = LastTarget;
    PingPongApex = BouncePoint;
    SurfaceBounceNormal = BounceNormal;
    LastSurfaceBouncePoint = BouncePoint;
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
            CurrentTarget = NextTarget;
            PingPongTarget.Reset();
            RicochetLegElapsed = 0.f;
            FlightState = EAvengerShieldFlightState::Ricochet;
            ReplicatedState = static_cast<uint8>(FlightState);
            TravelDir = (TargetChestPoint(NextTarget) - ImpactOrigin).GetSafeNormal(SMALL_NUMBER, TravelDir);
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
        if (!Cand || ReturnHitActors.Contains(Cand) || !IsValidShieldThrowEnemy(Cand, Pawn)) continue;
        ReturnHitActors.Add(Cand);
        const FVector Pt = (EH.bStartPenetrating || EH.ImpactPoint.IsNearlyZero()) ? TargetChestPoint(Cand) : FVector(EH.ImpactPoint);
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
                PS->ClientShieldThrowEvent(2, SafeImpact, TargetsHit, Kills);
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
        CurrentTarget = BankTarget;
        RicochetLegElapsed = 0.f;
        FlightState = EAvengerShieldFlightState::Ricochet;
        ReplicatedState = static_cast<uint8>(FlightState);
        TravelDir = (TargetChestPoint(BankTarget) - BounceOrigin).GetSafeNormal(SMALL_NUMBER, SafeNormal);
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
        auto* Status = UCombatStatusFormula::GetOrAdd(Pawn);
        if (Status)
        {
            // Clear in-flight ward the instant the shield returns to hand!
            Status->ClearShieldThrowFlightWard();

            // 归盾铁护 (returningAegis): convert Hits * ShieldPhysDef * Mul into temporary 磐石钢护 shield!
            if (TargetsHit > 0 && CastSnapshot.AegisDefenseMultiplier > 0.f && CastSnapshot.ShieldPhysicalDefense > 0.f && CastSnapshot.AegisSeconds > 0.f)
            {
                const auto* OwnerHP = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
                const float AddAmount = CastSnapshot.ShieldPhysicalDefense * CastSnapshot.AegisDefenseMultiplier * float(TargetsHit);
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

            // 回旋涌流 (cycloneReflux): >=3 hits grants swift stride movement speed!
            if (CastSnapshot.SwiftMinHits > 0 && TargetsHit >= CastSnapshot.SwiftMinHits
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

        bool bPistolToppedOff = false;
        if (Profile.IsValid())
        {
            // Aggregate Reflux + Synergy catch stamina + Core B % cooldown refund in one atomic update.
            // Same-target repeat hits count at 0.5 weight toward Cyclone Reflux triggers so lone ping-pong cannot loop 2s CDs.
            const int32 UniqueHits = HitActors.Num();
            const int32 RepeatHits = FMath::Max(0, TargetsHit - UniqueHits);
            const float RefluxTriggers = CastSnapshot.RefluxMaxTriggers > 0
                ? FMath::Min(float(CastSnapshot.RefluxMaxTriggers), float(UniqueHits) + float(RepeatHits) * 0.5f + float(Kills)) : 0.f;
            const float ThrowCdRefund = RefluxTriggers * CastSnapshot.RefluxCooldownRefund;
            const float OtherCdRefund = RefluxTriggers * CastSnapshot.RefluxOtherShieldCdRefund;
            const float StamRefund = RefluxTriggers * CastSnapshot.RefluxStaminaRefund
                + (TargetsHit > 0 ? CastSnapshot.CatchStaminaRestore : 0.f);
            const float PctRefund = (CastSnapshot.bBoomerangDuelistCore && CastSnapshot.CatchMinHitsForTempo > 0
                && TargetsHit >= CastSnapshot.CatchMinHitsForTempo) ? CastSnapshot.CatchCdPercentRefund : 0.f;

            Profile->ApplyShieldThrowReflux(ThrowCdRefund, OtherCdRefund, StamRefund, PctRefund);
            if (TargetsHit > 0 && CastSnapshot.CatchPistolReloadRatio > 0.f)
            {
                bPistolToppedOff = Profile->TopOffShieldThrowPistolMagazine(CastSnapshot.CatchPistolReloadRatio) > 0;
            }
            Profile->TrainShieldThrow(TargetsHit, Kills);
        }

        if (auto* ShieldComp = UOffhandShieldComponent::Find(Pawn))
        {
            ShieldComp->NotifyShieldThrowProjectileReturned(this, TargetsHit, Kills);
        }
        if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
        {
            if (!Pawn->IsLocallyControlled())
            {
                PS->SyncShieldThrowReturnRewards(bPistolToppedOff);
                PS->ClientShieldThrowEvent(4, GetActorLocation(), TargetsHit, Kills);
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
    if (!IsValid(Pawn) || (OwnerHP && OwnerHP->IsDead()))
    {
        CancelSilently();
        return;
    }
    if (FlightElapsed >= ShieldThrow::MaxFlightSeconds)
    {
        CompleteReturnToHand();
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
                if (IsValidShieldThrowEnemy(HitAct, Pawn) || HitAct->ActorHasTag(TEXT("Friendly")))
                    continue;
                if (WH.Component.IsValid() && WH.Component->GetCollisionResponseToChannel(ECC_Visibility) == ECR_Ignore)
                    continue;
                WallHit = WH;
                bHitWall = true;
                break;
            }
        }

        AActor* BestEnemy = nullptr;
        FHitResult BestPlateContact;
        FVector BestEnemyPoint = NextPos;
        float BestEnemyDist = bHitWall ? FVector::Dist(CurPos, WallHit.ImpactPoint) : (MoveDist + 1.f);
        if (World)
        {
            TArray<FHitResult> EnemyHits;
            FCollisionQueryParams EnemyQuery(SCENE_QUERY_STAT(ShieldThrowEnemy), false, this);
            EnemyQuery.AddIgnoredActor(Pawn);
            FCollisionObjectQueryParams EnemyObj;
            EnemyObj.AddObjectTypesToQuery(ECC_Pawn);
            EnemyObj.AddObjectTypesToQuery(ECC_WorldDynamic);
            EnemyObj.AddObjectTypesToQuery(ECC_PhysicsBody);
            World->SweepMultiByObjectType(EnemyHits, CurPos, NextPos, FQuat::Identity, EnemyObj,
                FCollisionShape::MakeSphere(ShieldThrow::ProjectileSweepRadiusCM), EnemyQuery);
            for (const FHitResult& EH : EnemyHits)
            {
                AActor* Cand = EH.GetActor();
                if (!Cand || HitActors.Contains(Cand) || !IsValidShieldThrowEnemy(Cand, Pawn)) continue;
                const FVector Pt = (EH.bStartPenetrating || EH.ImpactPoint.IsNearlyZero()) ? TargetChestPoint(Cand) : FVector(EH.ImpactPoint);
                const float D = FVector::Dist(CurPos, Pt);
                if (D <= BestEnemyDist)
                {
                    BestEnemyDist = D;
                    BestEnemy = Cand;
                    BestEnemyPoint = Pt;
                    BestPlateContact = EH;
                }
            }
        }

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
        const bool bTargetInvalid = !IsValidShieldThrowEnemy(Target, Pawn)
            || (!CastSnapshot.bBoomerangDuelistCore && HitActors.Contains(Target));
        if (bLegExpired || bTargetInvalid)
        {
            if (!bLegExpired && TargetsHit < CastSnapshot.MaxTargets)
            {
                Target = FindNextRicochetTarget(CurPos, CastSnapshot.RicochetRadiusCM, LastHitTarget.Get(), nullptr);
                if (!Target && CastSnapshot.bBoomerangDuelistCore && IsValidShieldThrowEnemy(LastHitTarget.Get(), Pawn))
                {
                    if (FVector::Dist(CurPos, TargetChestPoint(LastHitTarget.Get())) >= ResolveSurfaceReboundMinDistCM())
                    {
                        Target = FindNextRicochetTarget(CurPos, CastSnapshot.RicochetRadiusCM, nullptr, LastHitTarget.Get());
                    }
                    else if (TryStartSurfaceRebound(LastHitTarget.Get(), CurPos))
                    {
                        return;
                    }
                }
                CurrentTarget = Target;
                RicochetLegElapsed = 0.f;
            }
            else
            {
                Target = nullptr;
            }
            if (!IsValidShieldThrowEnemy(Target, Pawn))
            {
                EnterReturning();
                return;
            }
        }

        const FVector AimPt = TargetChestPoint(Target);
        const FVector ToTarget = AimPt - CurPos;
        const float Dist = ToTarget.Size();
        const float HitRadius = TargetHorizontalRadius(Target) + 22.f;
        TravelDir = Dist > 1.f ? (ToTarget / Dist) : TravelDir;

        if (Dist <= HitRadius || StepDist >= Dist)
        {
            const FVector ImpactPt = Dist > 1.f ? (AimPt - TravelDir * FMath::Min(Dist, TargetHorizontalRadius(Target) * 0.6f)) : AimPt;
            SetActorLocation(ImpactPt, false, nullptr, ETeleportType::TeleportPhysics);
            FHitResult BankHit;
            FCollisionQueryParams BankQuery(SCENE_QUERY_STAT(ShieldThrowPlate),false,this);
            BankQuery.AddIgnoredActor(Pawn);
            if(GetWorld()->LineTraceSingleByChannel(BankHit,CurPos,AimPt,ECC_Visibility,BankQuery)&&BankHit.GetActor()==Target&&
               ShadowPlate::Intercept(BankHit,Pawn,TravelDir,0.f,ShadowPlate::EKind::Bounce))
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
        if (Dist <= StepDist || RicochetLegElapsed >= 0.65f)
        {
            SetActorLocation(PingPongApex, false, nullptr, ETeleportType::TeleportPhysics);

            const FVector SurfaceImpactPt = PingPongApex - SurfaceBounceNormal * 14.f;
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
                    PS->ClientShieldThrowEvent(2, SurfaceImpactPt, TargetsHit, Kills);
                }
                UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 2, SurfaceImpactPt, IncomingDir, 0.72f, bPlayLocalFX);
            }

            // Re-scan after hard-surface rebound: any newly entered / other enemy takes priority over PingPongTarget!
            LastHitTarget.Reset();
            AActor* ReboundTarget = (TargetsHit < CastSnapshot.MaxTargets)
                ? FindNextRicochetTarget(PingPongApex, CastSnapshot.RicochetRadiusCM, nullptr, PingPongTarget.Get())
                : nullptr;
            if (IsValidShieldThrowEnemy(ReboundTarget, Pawn))
            {
                CurrentTarget = ReboundTarget;
                PingPongTarget.Reset();
                RicochetLegElapsed = 0.f;
                FlightState = EAvengerShieldFlightState::Ricochet;
                ReplicatedState = static_cast<uint8>(FlightState);
                TravelDir = (TargetChestPoint(ReboundTarget) - PingPongApex).GetSafeNormal(SMALL_NUMBER, SurfaceBounceNormal);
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
        if (TargetsHit < CastSnapshot.MaxTargets && IsValidShieldThrowEnemy(PingPongTarget.Get(), Pawn))
        {
            CurrentTarget = PingPongTarget;
            PingPongTarget.Reset();
            RicochetLegElapsed = 0.f;
            FlightState = EAvengerShieldFlightState::Ricochet;
            ReplicatedState = static_cast<uint8>(FlightState);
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
        CompleteReturnToHand();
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
                PS->ClientShieldThrowEvent(3, CatchLoc, TargetsHit, Kills);
            }
        }
    }

    const FVector NextPos = CurPos + TravelDir * ReturnStepDist;
    // 核心 B 多重弹射 (boomerangDuelistCore): slice through enemies on the return pass without ever slowing or blocking return!
    if (CastSnapshot.bBoomerangDuelistCore)
    {
        ApplyReturnSweepHits(CurPos, NextPos);
    }

    const float SegDistToCatch = FMath::PointDistToSegment(CatchLoc, CurPos, NextPos);
    if (Dist <= FMath::Max(28.f, ReturnStepDist) || SegDistToCatch <= 28.f || (bCatchSignaled && DistToBody <= 62.f))
    {
        SetActorLocationAndRotation(CatchLoc, CatchTf.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
        CompleteReturnToHand();
        return;
    }

    SetActorLocation(NextPos, false, nullptr, ETeleportType::TeleportPhysics);
}
